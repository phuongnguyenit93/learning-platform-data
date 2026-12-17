# Khóa thẻ, khóa một chức năng và mở lại thẻ

Khóa thẻ là biện pháp ngân hàng áp dụng để ngăn thẻ tiếp tục được sử dụng theo phạm vi và thời hạn xác định. Khách hàng có thể yêu cầu khóa tạm thời khi chưa tìm thấy thẻ; ngân hàng có thể chủ động khóa khi phát hiện rủi ro gian lận, thông tin thẻ bị lộ hoặc có căn cứ kiểm soát khác. Khách hàng cũng có thể chỉ khóa một chức năng, chẳng hạn rút tiền ATM, thanh toán trực tuyến, thanh toán quốc tế hoặc giao dịch không tiếp xúc, trong khi các chức năng còn lại vẫn hoạt động.

Mở lại thẻ là việc khôi phục quyền sử dụng sau khi lý do khóa đã được giải quyết và người yêu cầu có đủ thẩm quyền. Không phải mọi trạng thái khóa đều được phép mở lại. Thẻ báo mất, bị đánh cắp, lộ thông tin hoặc đã bị đưa vào danh sách chặn vĩnh viễn thường phải được thay thế; ngân hàng không mở lại thẻ cũ chỉ vì khách hàng tìm thấy thẻ.

Trong phân tích nghiệp vụ, cần phân biệt **trạng thái của thẻ**, **trạng thái của từng chức năng**, **trạng thái tài khoản liên kết** và **trạng thái giao dịch đang xử lý**. Khóa thẻ không mặc nhiên khóa tài khoản tiền gửi hoặc khoản vay; mở lại thẻ cũng không tự giải phóng khoản giữ, hoàn tác giao dịch đã được cấp phép hoặc xóa nghĩa vụ thanh toán đã phát sinh.

## 1. Phân biệt các phạm vi khóa

| Phạm vi | Đối tượng bị hạn chế | Ví dụ | Tác động chính |
|---|---|---|---|
| Khóa toàn bộ thẻ (card-level block) | Mọi giao dịch mới được phép thực hiện bằng thẻ theo phạm vi khóa. | Chủ thẻ báo mất thẻ; ngân hàng nghi ngờ thẻ bị sao chép. | Ngăn cấp phép giao dịch mới trên thẻ; xử lý giao dịch đang chờ theo quy tắc riêng. |
| Khóa một chức năng (function/channel restriction) | Một nhóm giao dịch hoặc kênh cụ thể. | Tắt rút tiền ATM, thanh toán online, thanh toán quốc tế hoặc contactless. | Các chức năng khác vẫn có thể hoạt động nếu thẻ và tài khoản còn hợp lệ. |
| Khóa tài khoản thẻ/tài khoản liên kết | Quan hệ tài khoản hoặc nguồn tiền phía sau thẻ. | Tài khoản thanh toán bị phong tỏa; tài khoản thẻ tín dụng bị hạn chế theo hợp đồng. | Có thể ảnh hưởng đến nhiều thẻ hoặc giao dịch ngoài kênh thẻ; thẩm quyền và căn cứ khác với khóa thẻ. |
| Khóa PIN | Khả năng xác thực bằng PIN. | Nhập sai PIN quá số lần cho phép. | Có thể chặn giao dịch yêu cầu PIN; không nhất thiết khóa mọi giao dịch thẻ. |
| Khóa token/thẻ số | Một thông tin xác thực được cấp cho ví điện tử/thiết bị cụ thể. | Tạm ngừng token trên một thiết bị bị mất. | Token đó không được dùng; thẻ vật lý hoặc token khác có thể vẫn hoạt động tùy chính sách. |
| Chặn vĩnh viễn (hotlist/permanent block) | Thẻ cụ thể không còn được phép sử dụng. | Thẻ mất, bị đánh cắp, lộ dữ liệu hoặc thay thế do gian lận. | Không mở lại thẻ cũ; phát hành thẻ thay thế theo quy trình. |

Không dùng một trạng thái chung “đã khóa” cho tất cả trường hợp. Hồ sơ phải cho biết khóa ở cấp nào, lý do, phạm vi chức năng, thời điểm hiệu lực, người thực hiện và điều kiện mở lại.

## 2. Trạng thái thẻ và ý nghĩa nghiệp vụ

| Trạng thái | Ý nghĩa | Có thể mở lại không? |
|---|---|---|
| Chờ phát hành/chưa kích hoạt | Thẻ chưa được phép giao dịch do chưa hoàn tất phát hành hoặc kích hoạt. | Có thể kích hoạt sau khi đủ điều kiện; đây không phải mở khóa thẻ đã hoạt động. |
| Hoạt động (active) | Thẻ hợp lệ và không có hạn chế chặn giao dịch mới. | Không cần mở lại. |
| Khóa tạm thời (temporarily locked) | Thẻ bị khóa theo yêu cầu tạm thời của khách hàng hoặc quyết định có thời hạn. | Có, nếu lý do được giải quyết và không có lệnh chặn khác. |
| Hạn chế chức năng (restricted) | Một hoặc nhiều chức năng bị tắt; phần còn lại có thể hoạt động. | Có thể bật lại từng chức năng theo quyền và điều kiện. |
| Khóa do ngân hàng (issuer blocked) | Ngân hàng khóa vì rủi ro, xác minh hoặc nghĩa vụ hợp đồng. | Chỉ mở khi bộ phận có thẩm quyền xác nhận đủ điều kiện. |
| Chặn vĩnh viễn (hotlisted) | Thẻ không còn được sử dụng, thường do mất, trộm, lộ thông tin hoặc thay thế. | Không; cần cấp thẻ mới nếu khách hàng đủ điều kiện. |
| Hết hạn (expired) | Thẻ đã qua ngày hết hiệu lực. | Không mở lại thẻ hết hạn; xử lý gia hạn/phát hành thẻ mới. |
| Đã hủy (cancelled) | Quan hệ sử dụng thẻ đã kết thúc theo yêu cầu hoặc quyết định hợp lệ. | Thông thường không; cần phát hành lại nếu sản phẩm cho phép. |

Một thẻ có thể đồng thời có trạng thái tổng thể và trạng thái từng chức năng. Ví dụ thẻ vẫn active nhưng chức năng thanh toán online bị khóa. Ngược lại, thẻ bị khóa toàn bộ thì việc bật riêng chức năng ATM không làm thẻ hoạt động trở lại.

## 3. Lý do khóa và căn cứ xử lý

Ngân hàng cần phân loại lý do vì điều kiện khóa, mở lại, trách nhiệm và phí có thể khác nhau.

| Nhóm lý do | Ví dụ | Cách xử lý nghiệp vụ |
|---|---|---|
| Yêu cầu của chủ thẻ | Chưa tìm thấy thẻ, muốn tạm ngừng sử dụng, đi du lịch không cần giao dịch quốc tế. | Xác thực chủ thẻ, xác nhận phạm vi khóa và thông báo tác động. |
| Mất/thất lạc/đánh cắp | Chủ thẻ xác nhận thẻ không còn kiểm soát được. | Khóa ngay theo quy trình khẩn cấp; nếu xác nhận mất/trộm thì chặn vĩnh viễn và xem xét phát hành lại. |
| Nghi ngờ gian lận | Giao dịch lạ, thông tin thẻ bị lộ, thiết bị có dấu hiệu bị chiếm quyền. | Ngân hàng chủ động khóa/hạn chế, liên hệ xác minh và mở hồ sơ điều tra khi cần. |
| Sai PIN | Nhập PIN sai vượt ngưỡng cho phép. | Khóa PIN hoặc phương thức xác thực tương ứng; hướng dẫn mở PIN/đặt lại theo quy trình. |
| Vi phạm điều kiện sản phẩm | Thẻ tín dụng quá hạn, vượt hạn mức hoặc không đáp ứng điều khoản. | Áp dụng hạn chế theo hợp đồng, thông báo lý do và điều kiện khôi phục. |
| Yêu cầu pháp lý/kiểm soát | Có quyết định hoặc căn cứ hạn chế theo quy định. | Thực hiện đúng phạm vi và thẩm quyền; không tự mở lại khi chưa có căn cứ giải tỏa. |
| Quản trị chức năng | Chủ thẻ tắt ATM, online, contactless hoặc giao dịch quốc tế. | Chỉ cập nhật chức năng được yêu cầu; không khóa các kênh khác nếu không cần thiết. |

Hồ sơ khóa cần ghi nhận người yêu cầu, phương thức xác thực, lý do, thẻ/tài khoản liên quan, phạm vi khóa, thời điểm tiếp nhận, thời điểm hiệu lực, người xử lý và nội dung đã thông báo. Nếu ngân hàng chủ động khóa, cần lưu căn cứ cảnh báo, quy tắc hoặc quyết định của cấp có thẩm quyền.

## 4. Quy trình khóa toàn bộ thẻ theo yêu cầu chủ thẻ

Quy trình tham khảo:

1. Tiếp nhận yêu cầu từ quầy, tổng đài, ứng dụng hoặc kênh được phép.
2. Xác thực chủ thẻ/người đại diện theo phương thức phù hợp với mức độ rủi ro.
3. Xác định đúng thẻ cần khóa, kể cả khi khách hàng có nhiều thẻ chính, thẻ phụ hoặc thẻ số.
4. Xác nhận khách hàng muốn khóa tạm thời hay báo mất/đánh cắp để chặn vĩnh viễn.
5. Thông báo phạm vi tác động: giao dịch mới, giao dịch định kỳ, token/ví điện tử, khoản giữ và giao dịch đã được cấp phép.
6. Ghi nhận yêu cầu, lý do, thời điểm và người thực hiện.
7. Cập nhật trạng thái thẻ và truyền trạng thái chặn đến các kênh/đơn vị chấp nhận theo quy trình của ngân hàng và tổ chức thẻ.
8. Trả kết quả cho khách hàng, bao gồm mã yêu cầu và thời điểm khóa có hiệu lực.

Nếu khách hàng báo mất hoặc bị đánh cắp, nhân viên cần xác nhận đây là yêu cầu chặn thẻ để bảo vệ tài sản, không chọn khóa tạm thời có thể mở lại nếu quy trình yêu cầu chặn vĩnh viễn. Nếu khách hàng chỉ tạm thời không muốn dùng thẻ và vẫn kiểm soát thẻ, có thể chọn khóa tạm thời.

## 5. Khóa một chức năng của thẻ

Khóa chức năng cho phép khách hàng giảm rủi ro mà vẫn duy trì những hoạt động cần thiết. Phạm vi chức năng cần được định nghĩa cụ thể theo sản phẩm và khả năng của mạng lưới chấp nhận thẻ.

| Chức năng | Giao dịch bị hạn chế | Các giao dịch khác có thể vẫn hoạt động |
|---|---|---|
| Rút tiền ATM | Rút tiền mặt tại ATM; có thể gồm giao dịch ứng tiền mặt tùy sản phẩm. | POS, online hoặc giao dịch khác nếu không bị khóa riêng. |
| Thanh toán tại POS | Thanh toán tại thiết bị chấp nhận thẻ trực tiếp. | ATM, online hoặc các chức năng khác nếu được bật. |
| Thanh toán trực tuyến/e-commerce | Giao dịch không hiện diện thẻ trên website/ứng dụng. | ATM, POS trực tiếp nếu vẫn được phép. |
| Contactless | Giao dịch chạm thẻ/thiết bị tại POS. | Giao dịch chip tiếp xúc hoặc kênh khác nếu được phép. |
| Giao dịch quốc tế | Giao dịch tại quốc gia/vùng lãnh thổ ngoài phạm vi được phép. | Giao dịch trong nước nếu không bị hạn chế. |
| Giao dịch nội địa | Giao dịch trong phạm vi quốc gia theo định nghĩa sản phẩm. | Giao dịch quốc tế nếu được bật và thỏa điều kiện. |
| Ứng tiền mặt thẻ tín dụng | Rút tiền mặt từ hạn mức ứng tiền. | Thanh toán hàng hóa/dịch vụ nếu còn được phép. |
| Giao dịch qua token/ví điện tử | Giao dịch từ token hoặc thiết bị cụ thể. | Thẻ vật lý hoặc token khác có thể vẫn hoạt động. |

Tên chức năng và cách phân loại có thể khác giữa sản phẩm. Một số giao dịch được phân loại theo kênh, một số theo loại giao dịch hoặc vị trí địa lý. Ngân hàng phải công bố rõ lựa chọn mà khách hàng đang bật/tắt và kiểm tra kết quả ở các kênh tương ứng.

### 5.1. Quy tắc kết hợp khóa

- Khóa toàn bộ thẻ có hiệu lực cao hơn trạng thái bật của từng chức năng.
- Bật lại một chức năng không được gỡ khóa toàn bộ thẻ.
- Nếu thẻ đang bị ngân hàng chặn do gian lận, khách hàng không thể tự bật chức năng để vượt qua chặn.
- Nếu tài khoản nguồn bị phong tỏa hoặc thẻ tín dụng bị hạn chế theo hợp đồng, mở chức năng thẻ không làm mất hạn chế ở cấp tài khoản/hợp đồng.
- Nếu token bị khóa riêng, việc mở thẻ vật lý không mặc nhiên kích hoạt lại token.

### 5.2. Ví dụ khóa riêng chức năng online

Khách hàng có thẻ ghi nợ active, vẫn muốn rút tiền ATM và thanh toán tại cửa hàng nhưng không muốn giao dịch trực tuyến. Ngân hàng tắt chức năng e-commerce. Kết quả mong đợi là giao dịch online mới bị từ chối theo mã lý do phù hợp; giao dịch ATM/POS vẫn được xử lý nếu các điều kiện khác đạt. Số dư tài khoản không thay đổi chỉ vì khách hàng bật/tắt chức năng.

## 6. Mở lại thẻ hoặc bật lại chức năng

Mở lại chỉ được thực hiện khi trạng thái hiện tại cho phép và lý do khóa đã được giải quyết. Trước khi mở, ngân hàng cần:

1. Xác thực đúng chủ thẻ/người đại diện có quyền yêu cầu.
2. Tra cứu trạng thái thẻ, tài khoản liên kết, token và các hạn chế đang có.
3. Xác định lý do khóa ban đầu và điều kiện giải tỏa.
4. Kiểm tra có cảnh báo gian lận, quyết định phong tỏa hoặc yêu cầu pháp lý còn hiệu lực không.
5. Xác định phạm vi khách hàng muốn mở: toàn bộ thẻ hay một chức năng.
6. Kiểm tra thẻ còn hiệu lực, chưa bị chặn vĩnh viễn, chưa bị hủy và thông tin thẻ chưa bị lộ.
7. Nếu cần, xác minh lại PIN/3-D Secure/token hoặc yêu cầu đặt lại thông tin xác thực theo quy trình.
8. Cập nhật trạng thái, thời điểm hiệu lực và người phê duyệt; gửi thông báo cho khách hàng.

### 6.1. Trường hợp có thể mở lại

- Khách hàng khóa tạm thời vì chưa tìm thấy thẻ, sau đó tìm lại và xác nhận vẫn kiểm soát thẻ.
- Khách hàng tự khóa chức năng ATM/online/quốc tế và muốn bật lại.
- Ngân hàng khóa để xác minh giao dịch đáng ngờ; kết quả xác minh cho thấy có thể khôi phục và cấp có thẩm quyền chấp thuận.
- PIN bị khóa do nhập sai và khách hàng hoàn tất quy trình xác minh/đặt lại PIN.

### 6.2. Trường hợp không được mở lại thẻ cũ

- Thẻ đã báo mất/đánh cắp và được chặn vĩnh viễn.
- Thông tin thẻ bị lộ hoặc có bằng chứng bị sao chép; ngân hàng đã quyết định thay thế.
- Thẻ hết hạn, đã hủy hoặc đã được thay bằng thẻ mới.
- Có quyết định phong tỏa/hạn chế còn hiệu lực.
- Tài khoản/hợp đồng không còn đủ điều kiện phát hành hoặc sử dụng thẻ.

Nếu khách hàng tìm lại thẻ đã bị chặn vĩnh viễn, ngân hàng giải thích thẻ cũ không thể sử dụng lại và hướng dẫn xử lý/tiêu hủy theo quy định. Không chuyển trạng thái thẻ cũ về active chỉ để tránh phát hành thẻ thay thế.

## 7. Khác biệt giữa thẻ ghi nợ và thẻ tín dụng

Khóa thẻ có tác động khác nhau tùy sản phẩm:

| Nội dung | Thẻ ghi nợ | Thẻ tín dụng |
|---|---|---|
| Nguồn tiền | Tài khoản thanh toán liên kết. | Hạn mức tín dụng theo hợp đồng. |
| Giao dịch mới | Có thể bị từ chối khi thẻ bị khóa; số dư tài khoản vẫn có thể dùng qua kênh khác nếu tài khoản không bị khóa. | Có thể bị từ chối; nghĩa vụ dư nợ hiện tại vẫn tồn tại. |
| Khoản giữ/cấp phép | Làm giảm số dư khả dụng của tài khoản; có thể còn tồn tại sau khi khóa thẻ. | Làm giảm hạn mức khả dụng; có thể còn tồn tại đến khi quyết toán/giải phóng. |
| Thanh toán dư nợ | Không áp dụng như nghĩa vụ thẻ tín dụng; các giao dịch đã phát sinh vẫn được hạch toán vào tài khoản. | Khóa thẻ không xóa dư nợ, lãi, phí hoặc số tiền tối thiểu phải trả. |
| Ghi Có/hoàn tiền | Khoản hoàn có thể được ghi Có tài khoản liên kết theo quy tắc dù thẻ đã khóa. | Khoản hoàn thường làm giảm dư nợ hoặc tạo số dư có theo quy tắc sản phẩm. |
| Mở lại | Phụ thuộc trạng thái thẻ, tài khoản và lý do khóa. | Ngoài trạng thái thẻ, còn phải kiểm tra điều kiện tín dụng/hợp đồng. |

Khóa thẻ ghi nợ không đồng nghĩa phong tỏa tài khoản tiền gửi. Khách hàng có thể vẫn nhận lương, nộp tiền hoặc chuyển khoản qua kênh khác nếu tài khoản không bị hạn chế. Khóa thẻ tín dụng cũng không dừng nghĩa vụ trả nợ hoặc lịch sao kê.

## 8. Tác động đến số dư, khoản giữ và hạn mức

Khóa thẻ chủ yếu ngăn giao dịch mới được cấp phép theo phạm vi khóa. Nó không tự xóa các giao dịch đã được cấp phép trước đó.

### 8.1. Thẻ ghi nợ

Ví dụ tài khoản có số dư sổ cái 10.000.000 đồng, có khoản giữ giao dịch POS 1.500.000 đồng và chưa có giao dịch khác:

| Thành phần | Trước khi khóa thẻ | Sau khi khóa thẻ |
|---|---:|---:|
| Số dư sổ cái | 10.000.000 | 10.000.000 |
| Khoản giữ giao dịch POS | 1.500.000 | 1.500.000 |
| Số dư khả dụng | 8.500.000 | 8.500.000 |
| Khả năng cấp phép giao dịch mới bằng thẻ | Theo hạn mức và điều kiện thẻ | Bị chặn theo phạm vi khóa |

Khi giao dịch POS đã được cấp phép trước lúc khóa được quyết toán, ngân hàng vẫn có thể ghi Nợ số tiền thực tế theo dữ liệu clearing. Khóa thẻ không tự giải phóng khoản giữ và không bảo đảm giao dịch đã được cấp phép sẽ bị hủy.

### 8.2. Thẻ tín dụng

Ví dụ hạn mức thẻ 50.000.000 đồng, dư nợ đã hạch toán 20.000.000 đồng và có khoản cấp phép đang chờ 3.000.000 đồng:

| Thành phần | Trước khi khóa thẻ | Sau khi khóa thẻ |
|---|---:|---:|
| Hạn mức tổng | 50.000.000 | 50.000.000 |
| Dư nợ đã hạch toán | 20.000.000 | 20.000.000 |
| Khoản cấp phép đang chờ | 3.000.000 | 3.000.000 |
| Hạn mức khả dụng (minh họa) | 27.000.000 | 27.000.000 |
| Khả năng cấp phép giao dịch mới | Theo điều kiện thẻ | Bị chặn theo phạm vi khóa |

Khóa thẻ không tự giảm dư nợ, không xóa khoản cấp phép đang chờ và không tăng hạn mức khả dụng. Khi giao dịch được quyết toán, dư nợ tăng theo số tiền clearing; khi khoản giữ được giải phóng, hạn mức khả dụng cập nhật theo quy tắc.

### 8.3. Phí và lãi

Phí thường niên, phí quản lý, lãi và khoản thanh toán đến hạn được xử lý theo hợp đồng/sản phẩm. Khóa thẻ không mặc nhiên miễn phí hoặc dừng lãi. Nếu thẻ được hủy/đóng hoàn toàn, cần tính các khoản còn phải thu và thông báo cho khách hàng theo điều khoản.

### 8.4. Bút toán và khoản theo dõi khi khóa thẻ

Thao tác khóa/mở thẻ hoặc bật/tắt một chức năng tự nó không tạo bút toán ghi Nợ/Ghi Có vào tài khoản khách hàng. Ngân hàng cập nhật trạng thái thẻ và phạm vi giao dịch được phép. Khoản giữ/cấp phép đang chờ tiếp tục được theo dõi theo vòng đời giao dịch.

Ví dụ thẻ ghi nợ có giao dịch POS 1.500.000 đồng đã được cấp phép:

| Sự kiện | Ghi nhận nghiệp vụ/kế toán minh họa | Tác động số dư |
|---|---|---|
| Cấp phép giao dịch | Ghi nhận khoản giữ/theo dõi ngoại bảng 1.500.000 đồng; chưa ghi bút toán tài chính cuối cùng. | Số dư sổ cái không đổi; số dư khả dụng giảm 1.500.000 đồng. |
| Khóa thẻ sau cấp phép | Cập nhật trạng thái thẻ; không đảo khoản giữ và không ghi Nợ tài khoản. | Số dư sổ cái và khoản giữ không đổi. |
| Clearing hợp lệ đến | Nợ tiền gửi phải trả khách hàng 1.500.000 đồng; Có phải trả tổ chức thẻ/ngân hàng thanh toán 1.500.000 đồng. | Số dư sổ cái giảm; khoản giữ được chuyển đổi/giải phóng theo quy tắc. |
| Quyết toán với tổ chức thẻ | Nợ phải trả tổ chức thẻ; Có Nostro/tiền gửi thanh toán. | Tất toán nghĩa vụ thanh toán của ngân hàng. |

Với thẻ tín dụng, giao dịch mua hàng sau clearing có thể được ghi nhận minh họa: Nợ phải thu chủ thẻ, Có phải trả tổ chức thẻ. Khoản cấp phép trước clearing làm giảm hạn mức khả dụng nhưng chưa nhất thiết làm tăng dư nợ đã hạch toán. Khi chủ thẻ thanh toán dư nợ từ tài khoản tiền gửi, ngân hàng ghi Nợ tiền gửi phải trả khách hàng và ghi Có phải thu chủ thẻ theo số tiền nhận.

Khoản hoàn tiền cũng được ghi nhận theo giao dịch riêng: với thẻ ghi nợ, khoản hoàn hợp lệ làm tăng số dư tài khoản liên kết; với thẻ tín dụng, khoản hoàn thường làm giảm phải thu chủ thẻ hoặc tạo số dư có theo quy tắc sản phẩm. Thẻ đang bị khóa không phải lý do để xóa hoặc bỏ qua khoản hoàn của giao dịch cũ.

Tên tài khoản và thời điểm ghi nhận thực tế phụ thuộc mô hình kế toán, quy tắc tổ chức thẻ và quy trình quyết toán. Điểm kiểm soát là không tạo bút toán chỉ vì đổi trạng thái thẻ, không giải phóng khoản giữ chỉ vì khóa thẻ, và chỉ ghi sổ giao dịch khi có dữ liệu clearing/quyết toán hợp lệ.

## 9. Giao dịch đang xử lý tại thời điểm khóa

Thời điểm khóa phải được xác định rõ so với vòng đời giao dịch thẻ. Giao dịch thẻ có thể trải qua cấp phép, giữ tiền, clearing, quyết toán và hoàn/đảo. Một số giao dịch có thể được chấp nhận offline hoặc gửi đến muộn theo quy tắc của tổ chức thẻ/đơn vị chấp nhận.

| Tình huống tại thời điểm khóa | Cách xử lý nghiệp vụ |
|---|---|
| Chưa có yêu cầu cấp phép | Từ thời điểm khóa có hiệu lực, giao dịch mới thuộc phạm vi khóa phải bị từ chối. |
| Yêu cầu cấp phép đã được chấp thuận | Giữ nguyên kết quả cấp phép; giao dịch có thể được clearing sau đó. Không tự đảo chỉ vì thẻ được khóa sau cấp phép. |
| Đã giữ tiền, chưa clearing | Khoản giữ tiếp tục tồn tại cho đến khi được quyết toán, đảo hoặc hết hạn theo quy tắc. |
| Clearing đến sau khi khóa | Đối chiếu với mã cấp phép và quy tắc mạng lưới; không mặc nhiên từ chối clearing hợp lệ chỉ vì trạng thái thẻ đã đổi. |
| Giao dịch offline/không yêu cầu cấp phép trực tuyến | Có thể được gửi đến sau thời điểm khóa; xử lý theo quy tắc rủi ro và trách nhiệm của tổ chức thẻ/đơn vị chấp nhận. |
| Giao dịch định kỳ/recurring đã được đăng ký | Có thể tiếp tục hoặc bị từ chối tùy loại token, chỉ thị và quy tắc sản phẩm; phải thông báo phạm vi cho khách hàng. |
| Hoàn tiền cho giao dịch cũ | Có thể vẫn ghi Có dù thẻ bị khóa, nếu tài khoản/hợp đồng đích còn hợp lệ. |
| Tra soát/chargeback giao dịch cũ | Tiếp tục xử lý theo hồ sơ giao dịch; trạng thái khóa thẻ không làm mất quyền tra soát. |

Nếu khách hàng báo mất thẻ, ngân hàng cần xử lý cả giao dịch nghi ngờ đã phát sinh trước thời điểm báo mất. Việc khóa chỉ ngăn rủi ro mới trong phạm vi có thể kiểm soát; các giao dịch trước đó cần được tra soát riêng.

## 10. Khóa thẻ, token và thẻ phụ

Một khách hàng có thể sử dụng thẻ vật lý, thẻ số, token trên ví điện tử và thẻ phụ. Ngân hàng phải xác định chính xác đối tượng khóa.

| Đối tượng | Ví dụ yêu cầu | Quy tắc xử lý |
|---|---|---|
| Thẻ vật lý chính | Khóa thẻ chính bị mất. | Khóa/chặn đúng thẻ vật lý; xác định token liên quan có cần vô hiệu hóa hay không. |
| Thẻ phụ | Khóa thẻ phụ của người được ủy quyền. | Không mặc nhiên khóa thẻ chính hoặc thẻ phụ khác nếu không có căn cứ. |
| Token trên thiết bị | Điện thoại bị mất nhưng thẻ vật lý vẫn do chủ thẻ kiểm soát. | Có thể khóa token/thiết bị cụ thể; đánh giá rủi ro trước khi giữ thẻ vật lý active. |
| Tất cả token của thẻ | Chủ thẻ muốn dừng thanh toán qua ví điện tử. | Vô hiệu hóa các token trong phạm vi đã xác nhận; không tự khóa ATM/POS vật lý nếu không yêu cầu. |
| Tài khoản liên kết nhiều thẻ | Một tài khoản thanh toán có nhiều thẻ ghi nợ. | Khóa một thẻ không khóa các thẻ khác; phong tỏa tài khoản là quyết định riêng. |

Nếu thẻ bị mất, ngân hàng cần đánh giá liệu chỉ khóa PAN vật lý có đủ hay phải vô hiệu hóa token liên quan. Nếu thiết bị bị mất nhưng thẻ vật lý còn an toàn, có thể chỉ khóa token thiết bị đó theo chính sách. Không được mặc định mở token mới khi chưa xác thực thiết bị và chủ thẻ.

## 11. Phát hành lại và thay thế thẻ

Thẻ bị chặn vĩnh viễn hoặc hết hạn cần được thay thế theo quy trình phát hành lại. Ngân hàng cần xác định:

- Lý do thay thế: mất, trộm, lộ dữ liệu, hư hỏng, hết hạn hoặc thay đổi sản phẩm.
- Thẻ cũ đã bị khóa/chặn vĩnh viễn chưa và thời điểm hiệu lực.
- Số thẻ mới/PAN, ngày hết hạn, mã bảo mật và phương thức giao nhận.
- PIN mới hoặc quy trình giữ/đặt lại PIN.
- Token trên ví điện tử có được cấp mới, chuyển tiếp hay phải đăng ký lại.
- Thẻ phụ và quyền sử dụng có cần cập nhật không.
- Phí phát hành lại/giao nhận và bên chịu phí.
- Giao dịch định kỳ, khoản giữ, hoàn tiền và tranh chấp gắn với thẻ cũ được xử lý thế nào.

Không tái sử dụng số thẻ cũ hoặc mở lại thẻ cũ khi lý do thay thế là lộ thông tin/gian lận. Thẻ mới phải có trạng thái và vòng đời riêng; lịch sử giao dịch của thẻ cũ vẫn cần tra cứu được.

## 12. Quyền yêu cầu và quyền phê duyệt

| Chủ thể | Quyền có thể có | Kiểm soát |
|---|---|---|
| Chủ thẻ chính | Khóa tạm thời, khóa chức năng, báo mất, yêu cầu thay thế, mở lại nếu đủ điều kiện. | Xác thực danh tính và quyền trên thẻ. |
| Chủ thẻ phụ | Yêu cầu khóa thẻ phụ của mình theo chính sách. | Không mặc nhiên được thay đổi thẻ chính hoặc hạn mức tổng. |
| Người đại diện hợp pháp | Thực hiện yêu cầu trong phạm vi ủy quyền/quyền đại diện. | Kiểm tra hiệu lực và phạm vi đại diện. |
| Nhân viên chăm sóc khách hàng | Tiếp nhận và thực hiện thao tác được phân quyền. | Ghi nhận người thao tác; trường hợp rủi ro/ngoại lệ cần cấp duyệt. |
| Bộ phận quản trị rủi ro/gian lận | Chủ động khóa/hạn chế khi có căn cứ. | Lưu cảnh báo, lý do, phạm vi và người phê duyệt theo chính sách. |
| Bộ phận tuân thủ/pháp chế | Đề nghị hoặc thực hiện hạn chế theo căn cứ pháp lý. | Chỉ giải tỏa khi có quyết định/căn cứ hợp lệ. |

Mở lại thẻ có thể yêu cầu phê duyệt cao hơn thao tác khóa, đặc biệt khi ngân hàng chủ động khóa do gian lận hoặc rủi ro. Nhân viên không được tự mở thẻ để xử lý yêu cầu khách hàng nếu cảnh báo hoặc quyết định chặn vẫn còn hiệu lực.

## 13. Thông báo và chứng từ

Thông báo khóa/mở thẻ cần giúp khách hàng biết chính xác phạm vi và thời điểm hiệu lực. Nội dung nên gồm:

- Mã yêu cầu và mã thẻ đã che/mask.
- Thời điểm tiếp nhận và thời điểm khóa/mở có hiệu lực.
- Trạng thái trước và sau khi xử lý.
- Phạm vi: toàn bộ thẻ, chức năng cụ thể, token hay PIN.
- Lý do theo mức thông tin được phép cung cấp.
- Tác động đến giao dịch mới, giao dịch đang chờ, thanh toán định kỳ và khoản giữ.
- Điều kiện mở lại hoặc hướng dẫn phát hành thẻ thay thế.
- Phí có thể phát sinh theo biểu phí/hợp đồng.
- Kênh liên hệ khi phát hiện giao dịch không do chủ thẻ thực hiện.

Với thẻ bị khóa do cảnh báo rủi ro, ngân hàng có thể giới hạn thông tin chi tiết để bảo vệ kiểm soát nội bộ; tuy nhiên vẫn cần thông báo đủ để khách hàng hiểu thẻ đang bị hạn chế và cách xác minh/giải quyết.

Mọi thao tác cần lưu nhật ký: ai yêu cầu, ai xác thực, ai thực hiện, ai phê duyệt, lý do, phạm vi, thời gian, kết quả và mã tham chiếu. Nhật ký phải đủ để điều tra tranh chấp về giao dịch phát sinh trước/sau thời điểm khóa.

## 14. Phân biệt retry yêu cầu khóa/mở với hai yêu cầu hợp lệ

Khách hàng có thể nhấn “Khóa thẻ” nhiều lần vì ứng dụng chưa phản hồi. Đây là retry của cùng yêu cầu nếu cùng mã yêu cầu/khóa nhận diện và cùng nội dung. Ngân hàng chỉ thực hiện một lần chuyển trạng thái và trả cùng mã yêu cầu/trạng thái; không tạo nhiều hồ sơ hoặc nhiều khoản phí.

Hai yêu cầu độc lập có thể cùng tác động đến một thẻ nhưng là các thao tác riêng. Ví dụ khách hàng khóa thẻ tạm thời rồi gửi một yêu cầu khác để khóa riêng thanh toán online; hoặc khóa thẻ chính và khóa thẻ phụ theo hai chỉ thị riêng. Ngân hàng phải xử lý theo thứ tự và phạm vi, không gộp các thao tác khác nhau chỉ vì cùng khách hàng.

| Tình huống | Phân loại | Kết quả |
|---|---|---|
| Cùng khóa yêu cầu, cùng nội dung khóa toàn bộ thẻ được gửi lại 3 lần. | Retry cùng yêu cầu. | Một thao tác khóa, một mã hồ sơ; các lần gửi lại nhận cùng trạng thái. |
| Khách hàng khóa toàn bộ thẻ, sau đó yêu cầu khóa thêm riêng chức năng online. | Hai yêu cầu độc lập. | Ghi nhận cả hai; trạng thái khóa toàn thẻ vẫn có hiệu lực và cấu hình chức năng được lưu riêng. |
| Khách hàng khóa thẻ chính và thẻ phụ bằng hai yêu cầu khác nhau. | Hai yêu cầu độc lập. | Cập nhật đúng từng thẻ; không khóa nhầm thẻ khác. |
| Cùng khóa nhưng lần gửi sau đổi từ khóa tạm thời sang báo mất/chặn vĩnh viễn. | Xung đột nội dung. | Không âm thầm sửa yêu cầu cũ; xác nhận lại ý chí khách hàng và tạo yêu cầu mới theo quy trình. |
| Cùng yêu cầu mở lại thẻ được gửi lại sau timeout. | Retry cùng yêu cầu. | Trả trạng thái hiện có; không tạo nhiều lần mở hoặc bỏ qua điều kiện kiểm soát. |

Không dùng riêng số thẻ và thời điểm để kết luận retry. Cần dựa trên mã yêu cầu, người yêu cầu đã xác thực, nội dung thao tác và lịch sử trạng thái. Với thao tác khóa/mở, việc nhận lệnh trùng không được làm phát sinh tác động tài chính lặp.

### 14.1. Phân biệt retry giao dịch mua thẻ với hai lần mua hợp lệ

Nguyên tắc nhận diện retry cũng áp dụng cho giao dịch thẻ. Nếu cùng một giao dịch mua hàng được gửi lại do POS/ứng dụng mất kết nối và có cùng mã giao dịch gốc/tham chiếu của đơn vị chấp nhận thẻ, ngân hàng phát hành phải tra cứu kết quả cấp phép cũ. Không tạo thêm khoản giữ, không ghi Nợ hoặc tăng dư nợ lần hai chỉ vì nhận lại cùng thông điệp.

Hai lần mua riêng tại cùng cửa hàng, cùng số tiền và cùng thẻ có thể là hai giao dịch hợp lệ nếu khách hàng thực hiện hai lần riêng biệt và mỗi giao dịch có mã tham chiếu/cấp phép riêng. Ngân hàng không được tự gộp hai giao dịch chỉ vì nội dung giống nhau; cần đối chiếu mã giao dịch, thời điểm, thông tin đơn vị chấp nhận và bằng chứng cấp phép.

| Tình huống | Phân loại | Tác động số dư/hạn mức |
|---|---|---|
| Một giao dịch 500.000 đồng bị POS gửi lại cùng tham chiếu do timeout. | Retry cùng giao dịch. | Một khoản giữ và một lần ghi Nợ/dư nợ sau clearing. |
| Khách hàng mua hai lần riêng, mỗi lần 500.000 đồng tại cùng cửa hàng. | Hai giao dịch độc lập nếu có hai tham chiếu/cấp phép riêng. | Hai khoản giữ hoặc hai lần ghi nhận theo từng giao dịch; tổng tác động 1.000.000 đồng. |
| Cùng tham chiếu nhưng số tiền/thông tin giao dịch thay đổi bất thường. | Xung đột hoặc thông điệp điều chỉnh cần kiểm tra. | Không tự tạo giao dịch thứ hai; xử lý theo quy tắc điều chỉnh/hoàn tất của tổ chức thẻ. |

## 15. Đối soát trạng thái thẻ và giao dịch

Ngân hàng cần đối chiếu yêu cầu khóa/mở với trạng thái thẻ, trạng thái chức năng, token và giao dịch thẻ đang xử lý.

| Nhóm dữ liệu | Nội dung cần khớp |
|---|---|
| Yêu cầu khách hàng | Mã yêu cầu, chủ thẻ, kênh, thời điểm, lý do và phạm vi thao tác. |
| Hồ sơ thẻ | Mã thẻ, trạng thái tổng thể, ngày hiệu lực/hết hạn và quan hệ thẻ chính/phụ. |
| Cấu hình chức năng | ATM, POS, online, contactless, quốc tế, ứng tiền mặt và token. |
| Quyền/phê duyệt | Người xác thực, người thao tác, người duyệt và căn cứ khóa/mở. |
| Hệ thống cấp phép | Thời điểm trạng thái khóa có hiệu lực, kết quả giao dịch mới và mã từ chối. |
| Giao dịch đang chờ | Mã cấp phép, khoản giữ, clearing đến muộn, giao dịch định kỳ và giao dịch offline. |
| Tài khoản/hạn mức | Số dư sổ cái/khả dụng, dư nợ, hạn mức tổng/khả dụng và khoản cấp phép đang chờ. |
| Token/thẻ số | Token nào bị khóa, thiết bị nào bị vô hiệu hóa và trạng thái cấp mới. |
| Thông báo | Nội dung và thời điểm thông báo cho khách hàng. |

Các sai lệch thường gặp:

- Khách hàng yêu cầu khóa nhưng trạng thái thẻ vẫn active: kiểm tra thời điểm tiếp nhận, thời điểm hiệu lực và kết quả truyền trạng thái đến hệ thống cấp phép.
- Thẻ đã khóa nhưng giao dịch mới vẫn được cấp phép: xác định giao dịch đến trước hay sau thời điểm hiệu lực, chức năng có nằm trong phạm vi khóa không và có ngoại lệ offline không.
- Khóa online nhưng ATM cũng bị từ chối: kiểm tra cấu hình chức năng có bị áp dụng quá phạm vi không.
- Khóa toàn bộ thẻ nhưng token vẫn hoạt động: kiểm tra quan hệ token và phạm vi chặn cần áp dụng.
- Mở lại chức năng nhưng thẻ tổng thể vẫn bị khóa: trả đúng trạng thái; không tuyên bố chức năng đã sử dụng được.
- Giao dịch đã được cấp phép trước khi khóa nhưng clearing đến sau: đối chiếu mã cấp phép, số tiền và quy tắc mạng lưới; không tự coi là giao dịch mới trái phép.
- Số dư khả dụng không tăng sau khi khóa: kiểm tra khoản giữ còn hiệu lực; khóa thẻ không tự giải phóng hold.
- Thẻ bị chặn vĩnh viễn nhưng được mở lại: kiểm tra sai thẩm quyền/trạng thái; thực hiện khôi phục kiểm soát và phát hành thẻ thay thế nếu cần.
- Một yêu cầu khóa bị xử lý nhiều lần: đối chiếu mã yêu cầu và nhật ký; không tạo nhiều hồ sơ/phí.

Mỗi sai lệch phải có mã thẻ đã che, mã yêu cầu, thời điểm, chức năng, mã giao dịch, trạng thái trước/sau, số tiền/hạn mức bị ảnh hưởng và người phụ trách.

## 16. Yêu cầu khi tải giao dịch cao

Trong thời điểm có nhiều yêu cầu khóa thẻ do sự cố bảo mật hoặc nhiều giao dịch cấp phép đồng thời, ngân hàng phải bảo đảm trạng thái khóa có hiệu lực đúng phạm vi và số dư không bị cập nhật sai.

**Độ trễ khóa khẩn cấp:** đo thời gian từ lúc ngân hàng xác nhận tiếp nhận yêu cầu báo mất đến lúc trạng thái chặn có hiệu lực ở hệ thống cấp phép/kênh liên quan. Có thể đặt mục tiêu tham khảo p95 trong 10 giây và p99 trong 30 giây cho khóa khẩn cấp ở tải thiết kế; mục tiêu chính thức phải theo cam kết sản phẩm, tổ chức thẻ và năng lực vận hành. Khách hàng cần được thông báo thời điểm hiệu lực, không chỉ thời điểm nhấn nút.

**Độ trễ thao tác chức năng:** đo riêng thời gian bật/tắt ATM, POS, online, contactless, quốc tế và token. Có thể đặt mục tiêu tham khảo p95 trong 5 giây và p99 trong 15 giây sau xác nhận; ngưỡng chính thức cần được ngân hàng thống nhất và kiểm thử ở các kênh.

**Tính đúng số dư và hạn mức:** khóa/mở không tạo bút toán ghi Nợ/Ghi Có và không tự giải phóng khoản giữ. Giao dịch đã cấp phép trước thời điểm khóa tiếp tục được xử lý theo clearing; giao dịch mới sau thời điểm hiệu lực phải tuân theo phạm vi khóa. Hạn mức khả dụng chỉ thay đổi khi có giao dịch, giải phóng khoản giữ hoặc điều chỉnh hợp lệ.

**Tính đúng trạng thái:** nếu retry cùng yêu cầu, chỉ một lần chuyển trạng thái được ghi nhận; trả cùng mã yêu cầu/trạng thái. Nếu khách hàng gửi hai thao tác khác nhau, lưu riêng và áp dụng thứ tự hợp lệ. Mở lại không được ghi đè khóa do gian lận hoặc quyết định pháp lý.

**Giao dịch chưa rõ kết quả:** khi timeout sau khi khách hàng gửi yêu cầu khóa/mở, tra cứu mã yêu cầu và trạng thái thẻ trước khi gửi lại. Khi timeout trong giao dịch mua hàng, tra cứu mã cấp phép/clearing trước khi kết luận giao dịch thất bại. Không hoàn tiền hoặc giải phóng hold chỉ vì thẻ đã bị khóa.

**Đối soát sau cao điểm:** tổng hợp thẻ đã yêu cầu khóa nhưng chưa có hiệu lực, thẻ bị khóa sai phạm vi, giao dịch được cấp phép sau thời điểm khóa, khoản giữ tồn đọng, token chưa vô hiệu hóa và yêu cầu mở lại đang chờ duyệt. Mỗi ngoại lệ có tuổi tồn, người phụ trách và thời hạn.

## 17. Ví dụ tổng hợp: khóa chức năng online và báo mất thẻ

Khách hàng A có thẻ ghi nợ liên kết tài khoản VND. A đang có số dư sổ cái 10.000.000 đồng và một giao dịch POS 1.500.000 đồng đã được cấp phép, đang giữ tiền. A không thấy thẻ trong ví nhưng chưa xác định là mất; A muốn tắt thanh toán online trong lúc tìm thẻ.

1. **Khóa chức năng online:** A xác thực trên ứng dụng và yêu cầu tắt e-commerce. Ngân hàng ghi nhận mã yêu cầu, cập nhật đúng chức năng online và thông báo thời điểm hiệu lực.
2. **Kiểm tra tác động:** giao dịch online mới bị từ chối sau thời điểm hiệu lực; ATM/POS vẫn có thể hoạt động nếu thẻ tổng thể active và các điều kiện khác đạt.
3. **Khoản POS đang chờ:** khoản giữ 1.500.000 đồng tiếp tục tồn tại; số dư khả dụng vẫn là 8.500.000 đồng. Việc khóa online không giải phóng khoản giữ POS.
4. **A tìm thấy thẻ:** nếu A xác nhận vẫn kiểm soát thẻ và không có cảnh báo rủi ro, A có thể yêu cầu bật lại chức năng online theo quy trình xác thực.
5. **Trường hợp A xác nhận bị mất:** nếu A xác nhận thẻ đã mất, ngân hàng chuyển sang quy trình chặn toàn bộ/thẻ vĩnh viễn và phát hành thẻ thay thế; không mở lại thẻ cũ.
6. **Giao dịch đã cấp phép:** giao dịch POS 1.500.000 đồng có thể được clearing sau khi thẻ bị chặn; ngân hàng đối chiếu mã cấp phép và xử lý theo quy tắc, không tự động coi đó là giao dịch mới.
7. **Đối soát:** kiểm tra trạng thái thẻ, chức năng online, token liên quan, khoản giữ POS, số dư tài khoản và thông báo gửi A.

Nếu A gửi lại cùng yêu cầu khóa online do ứng dụng timeout, ngân hàng trả cùng mã yêu cầu và trạng thái; không tạo hồ sơ khóa mới. Nếu A sau đó chủ động báo mất và yêu cầu chặn vĩnh viễn, đây là chỉ thị mới có phạm vi khác, phải được xác nhận riêng.

## 18. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| CARD-LC-006-01 | Chủ thẻ yêu cầu khóa tạm thời toàn bộ thẻ. | Xác thực đúng chủ thẻ, khóa đúng thẻ, lưu lý do/thời điểm và trả mã yêu cầu. |
| CARD-LC-006-02 | Chủ thẻ báo mất/đánh cắp và yêu cầu chặn vĩnh viễn. | Chặn thẻ theo quy trình; không cho phép mở lại thẻ cũ; hướng dẫn phát hành thay thế. |
| CARD-LC-006-03 | Chủ thẻ chỉ khóa chức năng thanh toán online. | Chặn giao dịch e-commerce mới sau thời điểm hiệu lực; ATM/POS khác vẫn hoạt động nếu được bật. |
| CARD-LC-006-04 | Chủ thẻ chỉ khóa rút tiền ATM. | Giao dịch rút tiền ATM bị từ chối; các chức năng khác không bị khóa ngoài phạm vi. |
| CARD-LC-006-05 | Chủ thẻ khóa giao dịch quốc tế. | Giao dịch thuộc phạm vi quốc tế bị chặn theo quy tắc; giao dịch nội địa vẫn được phép nếu không có hạn chế khác. |
| CARD-LC-006-06 | Chủ thẻ khóa contactless. | Giao dịch chạm bị hạn chế; giao dịch chip tiếp xúc được xử lý theo trạng thái còn lại. |
| CARD-LC-006-07 | Khách hàng yêu cầu khóa token trên một thiết bị. | Token/thiết bị đúng bị vô hiệu hóa; không khóa nhầm thẻ vật lý hoặc token khác. |
| CARD-LC-006-08 | Thẻ bị khóa toàn bộ nhưng một chức năng đang bật. | Không cho phép chức năng đó hoạt động; trạng thái khóa toàn thẻ có ưu tiên cao hơn. |
| CARD-LC-006-09 | Khách hàng yêu cầu mở lại thẻ khóa tạm thời. | Chỉ mở khi xác thực đúng, thẻ còn hiệu lực và không có lệnh chặn/rủi ro khác. |
| CARD-LC-006-10 | Khách hàng yêu cầu mở lại thẻ đã hotlist do mất/trộm. | Từ chối mở thẻ cũ; hướng dẫn quy trình cấp thẻ thay thế. |
| CARD-LC-006-11 | Ngân hàng khóa thẻ do cảnh báo gian lận. | Chỉ mở sau khi xác minh và có phê duyệt đúng thẩm quyền; lưu căn cứ. |
| CARD-LC-006-12 | Khách hàng bật lại chức năng online trong khi thẻ tổng thể vẫn bị khóa. | Không cho phép giao dịch online; trả trạng thái bị chặn bởi khóa toàn thẻ. |
| CARD-LC-006-13 | Tài khoản thanh toán liên kết vẫn hoạt động nhưng thẻ ghi nợ bị khóa. | Không phong tỏa tài khoản chỉ vì khóa thẻ; giao dịch qua kênh khác theo quyền tài khoản vẫn được xử lý. |
| CARD-LC-006-14 | Thẻ tín dụng bị khóa nhưng còn dư nợ và kỳ thanh toán. | Dư nợ, lãi, phí và nghĩa vụ thanh toán tiếp tục được theo dõi; khóa thẻ không xóa nghĩa vụ. |
| CARD-LC-006-15 | Giao dịch đã được cấp phép trước thời điểm khóa và clearing đến sau. | Đối chiếu mã cấp phép và xử lý clearing theo quy tắc; không tự động đảo hoặc từ chối chỉ vì thẻ đã khóa. |
| CARD-LC-006-16 | Có khoản giữ trên thẻ ghi nợ/thẻ tín dụng khi khóa. | Khoản giữ tiếp tục theo quy tắc; khóa thẻ không tự giải phóng hoặc ghi bút toán hoàn. |
| CARD-LC-006-17 | Hoàn tiền cho giao dịch cũ khi thẻ đã khóa. | Xử lý khoản ghi Có theo tài khoản/hợp đồng đích hợp lệ; không yêu cầu mở thẻ chỉ để nhận hoàn tiền nếu chính sách cho phép. |
| CARD-LC-006-18 | Cùng yêu cầu khóa/mở được gửi lại nhiều lần do timeout. | Trả cùng mã yêu cầu/trạng thái; chỉ một lần chuyển trạng thái; không tạo hồ sơ/phí trùng. |
| CARD-LC-006-19 | Khách hàng gửi hai yêu cầu độc lập: khóa online rồi khóa toàn thẻ. | Lưu hai yêu cầu riêng; áp dụng phạm vi và thứ tự đúng; không gộp hoặc làm mất lịch sử. |
| CARD-LC-006-20 | Khách hàng gửi cùng mã yêu cầu nhưng đổi từ khóa tạm thời sang báo mất/chặn vĩnh viễn. | Phát hiện xung đột nội dung; yêu cầu xác nhận/chỉ thị mới; không tự sửa lệnh đã tiếp nhận. |
| CARD-LC-006-21 | Nhiều yêu cầu khóa khẩn cấp đến đồng thời ở tải cao. | Đạt SLA p95/p99 đã thống nhất; trạng thái chặn có hiệu lực đúng phạm vi; không bỏ sót thẻ. |
| CARD-LC-006-22 | Tra cứu sau timeout của yêu cầu khóa. | Trả đúng trạng thái thẻ, thời điểm hiệu lực và mã yêu cầu; không tạo lệnh mới. |
| CARD-LC-006-23 | Đối soát giao dịch được cấp phép sau thời điểm khóa. | Có thời điểm khóa, thời điểm cấp phép, kênh/chức năng và mã giao dịch để xác định nguyên nhân. |
| CARD-LC-006-24 | Đối soát cuối ngày trạng thái thẻ, token, khoản giữ và hạn mức. | Dữ liệu thẻ, chức năng, token, sổ phụ, số dư khả dụng/dư nợ và thông báo khớp; ngoại lệ có người xử lý. |
| CARD-LC-006-25 | Khóa/mở thẻ hoặc bật/tắt chức năng khi đang có khoản giữ. | Không tạo bút toán tài chính chỉ vì đổi trạng thái; số dư sổ cái giữ nguyên, khoản giữ tiếp tục theo vòng đời giao dịch và giao dịch clearing hợp lệ được hạch toán một lần. |
| CARD-LC-006-26 | Cùng giao dịch mua thẻ được gửi lại do timeout; hoặc khách hàng mua hai lần riêng cùng số tiền/cửa hàng. | Retry cùng tham chiếu chỉ tạo một khoản giữ/ghi nhận; hai giao dịch có tham chiếu riêng được xử lý độc lập, không gộp chỉ vì giống số tiền và cửa hàng. |

Khi nghiệm thu, cần kiểm tra riêng khóa toàn bộ thẻ, khóa từng chức năng, khóa PIN/token, khóa do ngân hàng, chặn vĩnh viễn, mở lại và phát hành thay thế. Đồng thời phải kiểm tra giao dịch được cấp phép trước/sau thời điểm khóa, khoản giữ, clearing đến muộn, hoàn tiền và nghĩa vụ dư nợ. Chỉ kiểm tra trạng thái hiển thị trên ứng dụng chưa đủ; cần chứng minh phạm vi chặn thực tế và số dư/hạn mức không bị thay đổi sai.

## 19. Thuật ngữ nghiệp vụ

- **Khóa thẻ (card block):** hạn chế toàn bộ hoặc một phạm vi sử dụng thẻ theo quyết định/yêu cầu hợp lệ.
- **Khóa chức năng (function restriction):** tắt một nhóm giao dịch như ATM, POS, online, contactless hoặc quốc tế.
- **Khóa tạm thời:** trạng thái chặn có thể mở lại nếu lý do được giải quyết và thẻ còn đủ điều kiện.
- **Chặn vĩnh viễn/hotlist:** trạng thái thẻ không còn được phép sử dụng; thường cần phát hành thẻ thay thế.
- **Mở lại (unblock):** khôi phục trạng thái hoặc chức năng sau khi đáp ứng điều kiện và thẩm quyền.
- **Token:** thông tin định danh thanh toán được cấp cho ví điện tử/thiết bị thay cho việc dùng trực tiếp dữ liệu thẻ.
- **Cấp phép (authorization):** bước kiểm tra và chấp thuận/từ chối giao dịch thẻ, có thể tạo khoản giữ.
- **Clearing:** bước gửi/đối chiếu dữ liệu giao dịch để xác định số tiền quyết toán.
- **Khoản giữ (hold):** số tiền/hạn mức dành cho giao dịch đã được cấp phép nhưng chưa quyết toán cuối cùng.
- **Hotlist:** danh sách thẻ bị chặn sử dụng theo quy tắc của ngân hàng/tổ chức thẻ.
- **Thẻ chính/thẻ phụ:** thẻ gắn với chủ thẻ chính và thẻ cấp cho người dùng phụ theo quyền được ủy quyền.
- **Chargeback:** quy trình tranh chấp/đòi hoàn giao dịch thẻ theo quy tắc tổ chức thẻ.

Phạm vi chức năng, thời điểm hiệu lực, quyền khóa/mở, thời hạn xử lý giao dịch chờ, phí và điều kiện phát hành thay thế phải theo hợp đồng, quy tắc tổ chức thẻ, quy định và chính sách ngân hàng đang có hiệu lực. Nguyên tắc xuyên suốt là khóa đúng đối tượng và phạm vi, không mở lại thẻ đã bị chặn vĩnh viễn, không nhầm khóa thẻ với phong tỏa tài khoản, và giữ chính xác số dư/hạn mức đối với các giao dịch đã được cấp phép hoặc đang quyết toán.
