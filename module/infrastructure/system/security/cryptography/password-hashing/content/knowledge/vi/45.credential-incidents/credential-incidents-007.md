# Thông báo người dùng khi xảy ra sự cố credential

Khi thông tin xác thực có nguy cơ bị lộ, người dùng cần được thông báo đủ sớm để tự bảo vệ tài khoản và nhận biết những hoạt động bất thường. Một thông báo tốt giúp người nhận hiểu điều gì đã xảy ra, tài khoản hoặc dữ liệu nào có thể bị ảnh hưởng, họ cần làm gì và nơi nào là kênh hỗ trợ chính thức. Thông báo thiếu căn cứ có thể gây hoang mang; thông báo quá muộn có thể khiến kẻ tấn công tiếp tục sử dụng mật khẩu, session hoặc token đã đánh cắp.

Trong hệ thống password hashing, cần giải thích chính xác loại dữ liệu bị ảnh hưởng. Password hash là kết quả của hàm băm mật khẩu có salt và chi phí tính toán; đó không phải mật khẩu có thể giải mã trực tiếp như dữ liệu mã hóa. Tuy nhiên, nếu hash bị lấy cắp, kẻ tấn công có thể thử đoán mật khẩu ngoại tuyến. Vì vậy, không nên khẳng định rằng mật khẩu chắc chắn an toàn chỉ vì hệ thống lưu hash. Mức độ rủi ro phụ thuộc thuật toán, tham số, salt, pepper nếu có, độ mạnh của mật khẩu và bằng chứng điều tra.

## 1. Xác định ai cần được thông báo và vì sao

Trước khi soạn thông điệp, nhóm ứng phó sự cố cần thống nhất những gì đã được xác minh, điều gì vẫn chưa rõ và nhóm người dùng nào có khả năng bị ảnh hưởng. Không gửi cùng một nội dung cho tất cả mọi người nếu phạm vi và hành động cần thiết khác nhau.

| Đối tượng | Khi nào cần thông báo | Nội dung trọng tâm |
|---|---|---|
| Người dùng có tài khoản bị ảnh hưởng | Có bằng chứng hoặc nguy cơ đáng tin cậy tài khoản, mật khẩu, hash, session hoặc token của họ liên quan sự cố | Loại thông tin bị ảnh hưởng, hành động cần thực hiện, thời điểm và hỗ trợ |
| Người dùng có thể bị ảnh hưởng gián tiếp | Sự cố liên quan một nhóm tài khoản, hệ thống dùng chung hoặc thông tin có thể được tái sử dụng | Phạm vi đã xác định, dấu hiệu cần kiểm tra và cách bảo vệ tài khoản |
| Quản trị viên và chủ sở hữu tổ chức | Tài khoản thành viên hoặc hệ thống quản trị thuộc tổ chức bị ảnh hưởng | Phạm vi tổ chức, hành động quản trị, đầu mối phối hợp và cập nhật tiếp theo |
| Bộ phận hỗ trợ khách hàng | Trước hoặc cùng thời điểm gửi thông báo ra ngoài | Kịch bản trả lời, câu hỏi thường gặp, quy trình xác minh và đường chuyển cấp |
| Người dùng nói chung | Sự cố ảnh hưởng diện rộng hoặc cần cảnh báo về hành vi giả mạo đang diễn ra | Thông tin chung, kênh chính thức và cách nhận biết thông báo thật |

Phân biệt ba trạng thái trong quá trình điều tra:

- **Đã xác nhận:** có bằng chứng đủ tin cậy về loại dữ liệu, hệ thống hoặc tài khoản bị ảnh hưởng.
- **Đang điều tra:** có tín hiệu đáng tin cậy nhưng chưa xác định được đầy đủ phạm vi hoặc nguyên nhân.
- **Chưa có bằng chứng:** hiện chưa tìm thấy dấu hiệu ảnh hưởng trong phạm vi đã kiểm tra. Trạng thái này không đồng nghĩa chứng minh rằng sự cố không thể xảy ra.

Thông điệp phải dùng đúng trạng thái tương ứng. Nếu chưa biết dữ liệu nào bị truy cập, hãy nói rõ phạm vi đang được điều tra và cam kết thời điểm cập nhật tiếp theo khi đã xác định được. Không suy đoán số lượng người bị ảnh hưởng hoặc tuyên bố dữ liệu không bị lấy cắp khi chưa có bằng chứng.

## 2. Phân loại sự cố để chọn hành động phù hợp

Thông báo cần gắn với loại credential thực sự có rủi ro. Mật khẩu, password hash, session cookie, access token và refresh token không có cùng cách xử lý.

| Loại sự cố | Điều cần giải thích | Hành động người dùng có thể cần thực hiện |
|---|---|---|
| Mật khẩu rõ hoặc nguồn nhập mật khẩu bị lộ | Mật khẩu có thể bị người khác biết và dùng trực tiếp | Đổi mật khẩu ngay qua trang hoặc ứng dụng chính thức; đổi ở dịch vụ khác nếu đã tái sử dụng cùng mật khẩu |
| Cơ sở dữ liệu password hash bị truy cập | Hash có thể bị dùng để đoán mật khẩu ngoại tuyến; rủi ro tùy cấu hình KDF và mật khẩu | Đổi mật khẩu nếu đánh giá rủi ro yêu cầu; chọn mật khẩu mới, riêng biệt; theo dõi đăng nhập bất thường |
| Session cookie hoặc access token bị lộ | Người khác có thể sử dụng phiên đã đăng nhập mà không cần biết mật khẩu | Đăng xuất các thiết bị/phiên khác hoặc chờ hệ thống thu hồi toàn bộ phiên; xác thực lại qua kênh chính thức |
| Refresh token bị lộ | Token có thể được dùng để cấp access token mới | Thu hồi token family; người dùng đăng nhập lại và kiểm tra thiết bị đang hoạt động |
| Tài khoản có dấu hiệu bị chiếm quyền | Kẻ tấn công có thể đã thay đổi cài đặt, thông tin khôi phục hoặc yếu tố xác thực | Kiểm tra thông tin tài khoản, MFA, email/số điện thoại khôi phục, thiết bị và hoạt động gần đây |
| API key hoặc token tích hợp bị lộ | Ứng dụng hoặc bên thứ ba có thể truy cập tài nguyên bằng quyền đã cấp | Chủ sở hữu tích hợp tạo key mới theo hướng dẫn, cập nhật ứng dụng và thu hồi key cũ |

Không yêu cầu tất cả người dùng đổi mật khẩu trong mọi tình huống. Ví dụ, nếu chỉ có session token bị lộ và hệ thống đã thu hồi token, hành động quan trọng có thể là đăng nhập lại và kiểm tra hoạt động. Ngược lại, nếu password hash bị lộ, việc chỉ thu hồi session không xử lý nguy cơ đoán mật khẩu ngoại tuyến.

Khi cần đổi mật khẩu, giải thích lý do ở mức người dùng hiểu được. Nếu hash bị lộ, có thể nói rằng kẻ tấn công có thể thử đoán mật khẩu từ dữ liệu hash đã lấy được. Không cần đưa tham số nội bộ, cấu trúc cơ sở dữ liệu, tên bảng hoặc chi tiết có thể giúp kẻ tấn công nhắm mục tiêu vào hệ thống.

## 3. Chuẩn bị thông tin đã xác minh trước khi gửi

Trước khi phát hành, người phụ trách sự cố nên có một bản tóm tắt sự kiện đã được nhóm kỹ thuật và chủ sở hữu truyền thông xác nhận. Tối thiểu cần trả lời:

1. Sự cố được phát hiện khi nào và khoảng thời gian có thể bị ảnh hưởng là bao lâu?
2. Hệ thống, loại thông tin xác thực và nhóm tài khoản nào liên quan?
3. Dữ liệu nào đã được xác nhận bị truy cập, dữ liệu nào mới chỉ có nguy cơ?
4. Hành động kỹ thuật nào đã hoàn thành, ví dụ thu hồi session, khóa token, cô lập hệ thống hoặc buộc đặt lại mật khẩu?
5. Người dùng cần làm gì ngay bây giờ và việc nào đã được hệ thống tự thực hiện?
6. Người dùng có thể liên hệ ở đâu và khi nào sẽ nhận được cập nhật tiếp theo?

Ghi rõ mốc thời gian và múi giờ. Nếu chưa xác định được thời điểm bắt đầu, không tự tạo một khoảng thời gian chính xác; hãy mô tả giới hạn của dữ liệu điều tra. Tránh dùng các từ như “mọi dữ liệu”, “toàn bộ mật khẩu” hoặc “không có rủi ro” nếu bằng chứng không hỗ trợ kết luận đó.

Nội dung nên được rà soát bởi người phụ trách ứng phó sự cố, bảo mật, quyền riêng tư/pháp chế và truyền thông theo quy trình của tổ chức. Nghĩa vụ thông báo, thời hạn và cơ quan cần liên hệ phụ thuộc luật áp dụng, loại dữ liệu, vị trí người dùng và vai trò của tổ chức. Không lấy một mẫu thông báo chung làm căn cứ kết luận về nghĩa vụ pháp lý; cần chuyển người có trách nhiệm đánh giá yêu cầu cụ thể.

## 4. Cấu trúc một thông báo rõ ràng

Một thông báo gửi người dùng thường nên có các phần sau, theo thứ tự ưu tiên:

- **Tiêu đề trực tiếp:** nêu rằng đây là thông báo bảo mật hoặc sự cố tài khoản, tránh tiêu đề mơ hồ khiến người dùng bỏ qua.
- **Điều đã xảy ra:** mô tả ngắn gọn sự kiện bằng ngôn ngữ dễ hiểu và ghi thời điểm phát hiện.
- **Thông tin có thể bị ảnh hưởng:** nêu đúng loại dữ liệu và phân biệt điều đã xác nhận với điều đang điều tra.
- **Ảnh hưởng có thể có:** giải thích kịch bản thực tế như thử đoán mật khẩu, sử dụng session hoặc truy cập tài khoản.
- **Hành động đã thực hiện:** cho biết tổ chức đã thu hồi session, vô hiệu hóa token, chặn truy cập hoặc triển khai biện pháp nào.
- **Việc người dùng cần làm:** đưa ra hành động cụ thể, thứ tự ưu tiên và đường dẫn chính thức.
- **Hỗ trợ và cập nhật:** cung cấp kênh liên hệ, mã sự cố nếu có và thời điểm dự kiến cập nhật.

Đặt hành động khẩn cấp ở gần đầu thông báo. Người đọc có thể chỉ xem vài dòng đầu trên điện thoại, vì vậy không nên chôn yêu cầu đổi mật khẩu hoặc kiểm tra tài khoản ở cuối một đoạn dài.

## 5. Thời điểm và kênh thông báo

Thời điểm gửi phụ thuộc vào mức độ rủi ro, độ tin cậy của thông tin và nghĩa vụ áp dụng. Khi người dùng có thể ngăn thiệt hại bằng một hành động ngay lập tức, việc thông báo cần được ưu tiên sau khi đã xác định đủ thông tin tối thiểu để hướng dẫn đúng. Nếu điều tra còn tiếp tục, có thể gửi thông báo ban đầu nêu rõ những gì đã biết và bổ sung thông tin sau.

| Kênh | Khi phù hợp | Lưu ý vận hành |
|---|---|---|
| Email đã xác minh | Cần gửi thông tin chi tiết và hướng dẫn cho từng tài khoản | Không đặt bí mật hoặc token trong email; dùng liên kết tới tên miền chính thức |
| Thông báo trong ứng dụng | Người dùng có thể xem khi đăng nhập hoặc mở ứng dụng | Hiển thị cả với người chưa đăng nhập nếu cần hướng dẫn khôi phục; bảo đảm không phụ thuộc session đang bị thu hồi |
| Trang trạng thái chính thức | Sự cố ảnh hưởng nhiều người hoặc làm gián đoạn dịch vụ | Cập nhật diễn biến và tình trạng khắc phục; không công bố dữ liệu cá nhân |
| SMS hoặc cuộc gọi | Cần cảnh báo khẩn và người dùng đã đăng ký kênh này | Nội dung ngắn, không yêu cầu đọc mã OTP hoặc cung cấp mật khẩu |
| Cổng quản trị tổ chức | Tổ chức có quản trị viên cần xử lý tài khoản thành viên | Cung cấp phạm vi tổ chức và hành động quản trị có thể thực hiện |

Kênh gửi phải được chọn dựa trên thông tin liên hệ đáng tin cậy đã có trước sự cố. Nếu email chính của tài khoản có thể đã bị chiếm quyền, không dùng duy nhất email đó để hướng dẫn khôi phục; cần phương thức xác minh thay thế theo quy trình an toàn.

Thông báo qua nhiều kênh cần nhất quán về sự kiện, phạm vi, hành động và thời gian. Email có thể chứa giải thích đầy đủ, còn SMS chỉ nên hướng dẫn người dùng mở ứng dụng hoặc trang web chính thức để đọc chi tiết. Không gửi đường dẫn rút gọn hoặc tên miền gần giống tên miền thật.

## 6. Bảo vệ người dùng khỏi thông báo giả mạo

Sự cố credential thường kéo theo nguy cơ phishing. Kẻ tấn công có thể giả danh đội bảo mật để gửi email yêu cầu “xác minh lại mật khẩu”, cung cấp OTP hoặc mở tệp đính kèm. Vì vậy, thông báo chính thức cần chỉ rõ cách xác minh nguồn gửi.

Các nguyên tắc cần áp dụng:

- Không bao giờ yêu cầu người dùng trả lời email bằng mật khẩu, OTP, recovery code hoặc bearer token.
- Không yêu cầu người dùng gửi password hash, cookie, ảnh chụp màn hình có chứa mã bí mật hoặc tệp cấu hình xác thực.
- Dùng tên miền và ứng dụng chính thức đã được công bố; hướng dẫn người dùng tự nhập địa chỉ trang web nếu họ không chắc liên kết có đáng tin cậy.
- Không đính kèm tệp thực thi, macro hoặc công cụ “quét thiết bị” trong thông báo sự cố.
- Nêu rõ nhân viên hỗ trợ sẽ không hỏi mật khẩu hoặc mã xác thực dùng một lần.
- Cung cấp cách báo cáo email/tin nhắn giả mạo qua kênh hỗ trợ đã xác minh.

Nếu gửi liên kết đặt lại mật khẩu, liên kết phải dùng HTTPS trên đúng tên miền, có thời hạn ngắn, dùng một lần và được bảo vệ khỏi việc lộ qua log hoặc referrer. Không đưa mật khẩu mới vào URL. Hệ thống nên hiển thị trang xác nhận chính thức trước khi người dùng nhập thông tin mới.

## 7. Hướng dẫn người dùng thực hiện hành động

Hướng dẫn nên dùng động từ cụ thể, theo thứ tự dễ thực hiện. Tùy loại sự cố, có thể yêu cầu:

1. Mở ứng dụng hoặc tự nhập địa chỉ trang web chính thức.
2. Đổi mật khẩu nếu thông báo yêu cầu; chọn mật khẩu dài, khó đoán và chỉ dùng cho tài khoản này. Trình quản lý mật khẩu có thể giúp tạo và lưu mật khẩu riêng biệt.
3. Nếu đã dùng cùng mật khẩu ở dịch vụ khác, đổi mật khẩu tại những dịch vụ đó qua trang chính thức của từng dịch vụ.
4. Bật MFA nếu chưa bật; ưu tiên phương thức chống phishing khi hệ thống hỗ trợ.
5. Kiểm tra danh sách thiết bị, session và hoạt động đăng nhập gần đây; báo cáo hoạt động không nhận ra.
6. Xác nhận email/số điện thoại khôi phục vẫn thuộc quyền kiểm soát của mình; kiểm tra MFA và recovery code.
7. Nếu đã nhận thông báo thu hồi session, đăng nhập lại qua ứng dụng chính thức và không dùng cookie hoặc liên kết cũ.

Không yêu cầu người dùng đổi mật khẩu bằng cách gửi mật khẩu mới cho bộ phận hỗ trợ. Nhân viên hỗ trợ cũng không nên đặt hoặc biết mật khẩu của người dùng. Với tài khoản bị khóa hoặc mất quyền truy cập, dùng quy trình xác minh danh tính và khôi phục tài khoản đã được phê duyệt.

## 8. Mẫu thông báo theo tình huống

Các mẫu dưới đây là khung nội dung. Thay phần trong ngoặc vuông bằng thông tin đã xác minh và loại bỏ câu không phù hợp. Không gửi mẫu có placeholder chưa được điền.

### Mẫu A: Password hash có thể đã bị truy cập

```text
Tiêu đề: Thông báo bảo mật về tài khoản của bạn

Chúng tôi phát hiện một sự cố bảo mật liên quan đến hệ thống lưu trữ
thông tin tài khoản vào [thời điểm phát hiện, múi giờ]. Qua điều tra
hiện tại, dữ liệu password hash của một nhóm tài khoản có thể đã bị
truy cập. Chúng tôi chưa có bằng chứng cho thấy mật khẩu rõ đã bị lấy
đi, nhưng dữ liệu hash có thể bị dùng để thử đoán mật khẩu ngoại tuyến.

Tài khoản của bạn nằm trong nhóm có thể bị ảnh hưởng. Chúng tôi đã
[biện pháp đã xác nhận]. Để bảo vệ tài khoản, vui lòng đổi mật khẩu
qua [tên miền/ứng dụng chính thức] và bật MFA nếu chưa bật.

Nếu bạn đã sử dụng mật khẩu này ở dịch vụ khác, hãy đổi mật khẩu ở
các dịch vụ đó bằng trang chính thức của từng dịch vụ. Không gửi mật
khẩu hoặc mã xác thực cho bất kỳ ai, kể cả người tự xưng là nhân viên
hỗ trợ.

Thông tin cập nhật: [trang trạng thái hoặc kênh chính thức].
Hỗ trợ: [kênh liên hệ đã xác minh].
Chúng tôi sẽ cập nhật tiếp vào [thời điểm dự kiến hoặc điều kiện cập nhật].
```

Chỉ dùng câu “tài khoản của bạn nằm trong nhóm” nếu hệ thống thực sự xác định được tài khoản đó thuộc phạm vi ảnh hưởng. Nếu chỉ có nguy cơ ở cấp hệ thống mà chưa xác định từng tài khoản, phải nói rõ đây là thông báo phòng ngừa và giải thích tiêu chí chọn người nhận.

### Mẫu B: Session hoặc refresh token có thể đã bị lộ

```text
Tiêu đề: Chúng tôi đã đăng xuất các phiên của tài khoản bạn

Chúng tôi phát hiện dấu hiệu cho thấy một số thông tin phiên đăng nhập
có thể đã bị truy cập trái phép. Để ngăn việc tiếp tục sử dụng các
thông tin này, chúng tôi đã thu hồi [phạm vi session/token đã xác nhận].

Bạn sẽ cần đăng nhập lại trên các thiết bị. Sau khi đăng nhập, vui lòng
kiểm tra hoạt động gần đây, thiết bị đang kết nối và thông tin khôi phục.
Nếu thấy hoạt động không nhận ra, hãy liên hệ với chúng tôi qua
[kênh hỗ trợ chính thức].

Chúng tôi không yêu cầu bạn gửi mật khẩu, OTP hoặc mã khôi phục qua
email hay tin nhắn.
```

### Mẫu C: Đang điều tra, chưa xác định phạm vi

```text
Tiêu đề: Cập nhật về việc điều tra sự cố bảo mật

Chúng tôi đang điều tra hoạt động bất thường liên quan đến [hệ thống
hoặc chức năng đã xác minh]. Hiện tại, chúng tôi chưa xác định đầy đủ
loại dữ liệu và số tài khoản có thể bị ảnh hưởng.

Chúng tôi đã [biện pháp đã thực hiện] và đang kiểm tra thêm. Trong
thời gian này, hãy truy cập tài khoản qua ứng dụng hoặc tên miền
chính thức. Không cung cấp mật khẩu, OTP hoặc mã khôi phục cho bất kỳ ai.

Chúng tôi sẽ cập nhật khi có thông tin đã được xác minh tại
[kênh chính thức]. Nếu nhận thấy hoạt động bất thường, hãy liên hệ
[kênh hỗ trợ].
```

Mẫu C không được dùng để trì hoãn hành động bảo vệ đã rõ ràng. Nếu đã có bằng chứng token đang bị lạm dụng, phải thực hiện thu hồi và hướng dẫn người dùng tương ứng ngay cả khi nguyên nhân ban đầu vẫn đang được điều tra.

## 9. Chuẩn bị hỗ trợ khách hàng và câu trả lời thường gặp

Đội hỗ trợ cần nhận thông tin trước hoặc đồng thời với thông báo người dùng để tránh trả lời trái ngược. Bộ tài liệu hỗ trợ nên có bản tóm tắt sự cố, nhóm người dùng liên quan, câu trả lời đã được duyệt, quy trình xác minh danh tính, cách chuyển cấp và những thông tin tuyệt đối không được yêu cầu.

| Câu hỏi của người dùng | Cách trả lời nên có |
|---|---|
| Mật khẩu của tôi có bị lộ không? | Nêu chính xác trạng thái: mật khẩu rõ, password hash hay chưa xác định; giải thích hash có thể bị thử đoán ngoại tuyến nếu phù hợp |
| Vì sao tôi phải đổi mật khẩu? | Giải thích hành động dựa trên loại dữ liệu và mức rủi ro; không nói rằng mật khẩu đã bị giải mã nếu chưa có bằng chứng |
| Vì sao tôi bị đăng xuất? | Cho biết session hoặc token đã bị thu hồi để ngăn truy cập tiếp diễn; hướng dẫn đăng nhập lại chính thức |
| Tôi có cần đổi mật khẩu ở nơi khác không? | Chỉ khuyên đổi ở dịch vụ khác nếu đã tái sử dụng cùng mật khẩu; không yêu cầu cung cấp danh sách dịch vụ hoặc mật khẩu |
| Tôi có thể gửi mã OTP cho hỗ trợ không? | Khẳng định nhân viên không cần và không được yêu cầu OTP, mật khẩu hoặc recovery code |
| Khi nào có thêm thông tin? | Đưa ra thời điểm cập nhật dự kiến hoặc điều kiện sẽ phát hành cập nhật tiếp theo |

Nếu người dùng báo mất quyền kiểm soát email hoặc số điện thoại khôi phục, chuyển sang quy trình khôi phục tài khoản có xác minh bổ sung. Không xác nhận thông tin nhạy cảm về tài khoản cho người chưa được xác thực. Không hứa bồi thường, kết luận pháp lý hoặc phạm vi thiệt hại nếu người trả lời không có thẩm quyền và dữ liệu xác nhận.

## 10. Theo dõi sau khi gửi thông báo

Gửi thông báo không kết thúc công việc. Đội ngũ cần biết người dùng có nhận được thông tin và có thể hoàn thành hành động bảo vệ hay không.

Theo dõi các chỉ số tổng hợp như:

- Tỷ lệ email gửi thành công, bị trả lại và không thể phân phối.
- Tỷ lệ người dùng mở hướng dẫn hoặc hoàn tất đổi mật khẩu khi việc đổi mật khẩu được yêu cầu.
- Số session/token tiếp tục bị sử dụng sau khi thu hồi và độ trễ từ lúc yêu cầu revoke đến lúc tất cả verifier từ chối token cũ.
- Số yêu cầu hỗ trợ, chủ đề câu hỏi lặp lại và thời gian xử lý.
- Số báo cáo phishing giả mạo thông báo sự cố.
- Số tài khoản có hoạt động bất thường sau khi người dùng khôi phục truy cập.

Các số liệu này cần được tổng hợp, giới hạn quyền truy cập và không tạo metric nhãn chứa email, account ID hoặc token. Dùng chúng để điều chỉnh nội dung, kênh và hướng dẫn. Nếu nhiều người dùng không hiểu họ cần làm gì, hãy sửa thông báo và FAQ thay vì chỉ gửi lại cùng một nội dung.

Nếu có thông tin mới làm thay đổi đánh giá ban đầu, phát hành cập nhật nêu rõ điều gì thay đổi, vì sao thông tin trước đó cần được bổ sung và người dùng cần thực hiện hành động nào. Giữ lịch sử các phiên bản thông báo và thời điểm phát hành để phục vụ điều tra, kiểm toán và trả lời thắc mắc.

## 11. Tiêu chí kiểm tra trước khi phát hành

Trước khi gửi, người phụ trách cần xác nhận:

- Đối tượng nhận đã được chọn theo phạm vi và mức độ tin cậy của dữ liệu.
- Mỗi phát biểu về sự cố, dữ liệu bị ảnh hưởng và hành động kỹ thuật đều có người chịu trách nhiệm xác nhận.
- Thông báo phân biệt rõ điều đã xác nhận, điều đang điều tra và điều chưa có bằng chứng.
- Hành động người dùng cần làm phù hợp với loại credential: hash, mật khẩu rõ, session, access token hay refresh token.
- Các biện pháp đã thực hiện được mô tả đúng; không tuyên bố thu hồi toàn bộ nếu chỉ mới xử lý một phần.
- Liên kết, tên miền, số điện thoại và kênh hỗ trợ là chính thức, hoạt động được và không dẫn tới trang giả mạo.
- Không có yêu cầu gửi mật khẩu, OTP, recovery code, cookie, token hoặc dữ liệu bí mật qua email/tin nhắn.
- Bộ phận hỗ trợ đã có FAQ, kịch bản xác minh và đường chuyển cấp.
- Có kế hoạch cập nhật tiếp theo, theo dõi tỷ lệ gửi và tiếp nhận phản hồi.
- Yêu cầu pháp lý, quyền riêng tư và hợp đồng đã được người có trách nhiệm đánh giá theo phạm vi áp dụng.

Thông báo người dùng là một phần của kiểm soát sự cố credential. Khi thông tin được xác minh, hành động được diễn đạt rõ và kênh liên hệ đáng tin cậy, người dùng có thể bảo vệ tài khoản kịp thời trong khi đội ngũ kỹ thuật tiếp tục điều tra và khắc phục nguyên nhân gốc.
