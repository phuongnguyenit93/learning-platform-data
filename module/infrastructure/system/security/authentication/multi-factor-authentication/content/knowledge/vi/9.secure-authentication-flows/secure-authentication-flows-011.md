# Phản hồi lỗi an toàn, tránh tiết lộ tài khoản và nguyên nhân nội bộ

## 1. Một thông báo lỗi có thể tiết lộ nhiều hơn dự định

Giả sử một người thử đăng nhập vào dịch vụ bằng địa chỉ email của người khác. Họ nhìn thấy hai thông báo khác nhau:

- “Tài khoản không tồn tại” nếu email chưa được đăng ký.
- “Sai mật khẩu” nếu email đã tồn tại.

Chỉ bằng cách gửi nhiều yêu cầu, người đó có thể **xác định danh sách tài khoản hợp lệ** mà chưa cần biết mật khẩu. Sau đó họ tập trung phishing, credential stuffing hoặc thử chiếm quyền vào những tài khoản đã xác định. Đây là **account enumeration** (dò tìm sự tồn tại của tài khoản).

Trong hệ thống xác thực đa yếu tố (MFA), thông tin rò rỉ còn có thể gồm:

- Một người có bật MFA hay chưa.
- Tài khoản dùng **SMS, email, TOTP, push, khóa FIDO2** hay phương thức nào.
- Số điện thoại/email khôi phục, thiết bị hoặc vị trí gần đây.
- Authenticator đã bị thu hồi, hết hạn hoặc đang bị tạm khóa.
- Nhà cung cấp danh tính, hệ thống gửi OTP hoặc dịch vụ nội bộ nào đang gặp lỗi.

Những chi tiết này có thể hữu ích cho kẻ tấn công trong khi **không cần thiết** để người dùng hoàn thành tác vụ.

Bài học thuộc chương **Thiết kế luồng xác thực an toàn** của kiến thức bảo mật MFA tổng quát, không phụ thuộc ngôn ngữ lập trình hay nhà cung cấp cụ thể.

**Sau bài học, bạn có thể:**

1. Nhận biết các dạng rò rỉ danh tính và trạng thái xác thực qua nội dung, mã HTTP, thời gian, chuyển hướng và kênh phụ.
2. Thiết kế thông báo lỗi **đủ hữu ích cho người dùng nhưng không xác nhận thông tin nhạy cảm cho người chưa xác thực**.
3. Phân biệt lỗi nghiệp vụ, lỗi xác thực, giới hạn chống lạm dụng và sự cố hệ thống.
4. Xử lý an toàn các luồng đăng nhập, OTP/MFA, đặt lại mật khẩu, khôi phục tài khoản và SSO.
5. Ghi log, trả mã tham chiếu và hỗ trợ điều tra mà không làm lộ bí mật hoặc kiến trúc nội bộ.
6. Xây dựng ma trận kiểm thử chống account enumeration và các kiểu side-channel phổ biến.

> **Nguyên tắc:** đối tượng chưa chứng minh quyền kiểm soát danh tính không nên được cấp thông tin chi tiết về **tài khoản có tồn tại hay không, trạng thái tài khoản, các phương tiện xác thực đã đăng ký hoặc nguyên nhân kiểm tra nội bộ thất bại**.

## 2. Xác định thông tin nào được phép tiết lộ ở mỗi giai đoạn

Không phải mọi thông báo lỗi đều cần giống nhau. Cần xem **người yêu cầu đã được xác minh đến mức nào** và thông tin đó có thực sự cần cho tác vụ hiện tại không.

| Giai đoạn | Hệ thống đã biết gì? | Mức thông tin nên hiển thị |
| --- | --- | --- |
| **Chưa xác thực** | Chỉ có một tên đăng nhập/email người dùng tự khai. | Phản hồi chung cho trường hợp định danh không tồn tại, bí mật sai hoặc trạng thái không thể xác thực. |
| **Đã qua yếu tố thứ nhất, đang chờ MFA** | Đã có một bằng chứng hợp lệ nhưng **chưa hoàn tất xác thực**. | Hiển thị hướng dẫn phù hợp với challenge vừa được cấp; hạn chế tiết lộ danh sách phương tiện, số liên lạc và lý do nội bộ. |
| **Đã xác thực theo chính sách** | Người dùng có phiên đã đạt mức bảo đảm cần cho thao tác. | Có thể đưa hướng dẫn cụ thể hơn, ví dụ quản lý phương tiện hoặc lý do một thao tác thay đổi không được phép. |
| **Thực hiện thao tác nhạy cảm** | Có thể cần xác thực lại/step-up. | Chỉ tiết lộ chi tiết sau khi đáp ứng bảo đảm và kiểm tra quyền cho thao tác đó. |
| **Nhân viên hỗ trợ/đội vận hành** | Có vai trò riêng và quyền tra cứu được phê duyệt. | Truy cập chi tiết qua công cụ nội bộ có kiểm toán, không qua màn hình đăng nhập công khai. |

**Vượt qua mật khẩu không đồng nghĩa đã đăng nhập hoàn chỉnh.** Một bước MFA chưa hoàn tất vẫn có thể bị một kẻ tấn công điều khiển nếu họ đã biết mật khẩu từ vụ rò rỉ. Do đó không nên lộ toàn bộ danh sách authenticator hoặc dữ liệu khôi phục chỉ vì mật khẩu đã đúng.

### 2.1. Ba lớp phản hồi cần tách

- **Lớp hiển thị:** thông báo dễ hiểu, không xác nhận dữ liệu nhạy cảm.
- **Lớp giao thức/API:** status và cấu trúc phản hồi hỗ trợ client hoạt động đúng, nhưng không tạo side-channel cho trạng thái tài khoản.
- **Lớp chẩn đoán nội bộ:** mã lỗi chi tiết, truy vết, sự kiện kiểm toán, phân quyền và thời hạn lưu phù hợp.

Ví dụ hệ thống có thể ghi nội bộ `AUTH_ACCOUNT_NOT_FOUND` hoặc `AUTH_PASSWORD_MISMATCH`, trong khi cả hai được ánh xạ sang cùng một thông báo công khai: **“Không thể xác minh thông tin đăng nhập. Hãy kiểm tra và thử lại.”**

Điều quan trọng là **toàn bộ dấu hiệu quan sát được từ bên ngoài** phải được đánh giá, không chỉ chuỗi chữ hiển thị.

## 3. Các loại lỗi nên được phân biệt trong thiết kế

Một hệ thống thường có ít nhất các nhóm lỗi sau:

| Nhóm | Ví dụ nguyên nhân nội bộ | Phản hồi công khai phù hợp về nguyên tắc |
| --- | --- | --- |
| **Thông tin đăng nhập không được xác minh** | Không có tài khoản, mật khẩu sai, tài khoản không đủ điều kiện xác thực. | Thông báo chung, không xác nhận email có tồn tại. |
| **Thử thách MFA không đạt** | OTP sai, hết hạn, đã dùng, challenge bị hủy hoặc thuộc phiên khác. | “Không xác minh được mã hoặc yêu cầu này. Hãy thử lại theo hướng dẫn.” |
| **Bằng chứng hoặc quyền chưa đủ** | Thiếu yếu tố bắt buộc, cần step-up, phiên chưa đạt chính sách. | “Cần xác minh thêm để tiếp tục” nếu ngữ cảnh cho phép; không tiết lộ danh sách yếu tố bí mật. |
| **Thao tác không được phép** | Tài khoản đã xác thực nhưng không có quyền thực hiện tác vụ. | Từ chối quyền, không giải thích dữ liệu nội bộ nhạy cảm. |
| **Giới hạn chống lạm dụng** | Quá nhiều lần thử, gửi lại mã quá thường xuyên, tín hiệu rủi ro cao. | Thông báo thử lại theo chính sách, không nêu chi tiết giúp đoán khóa chống lạm dụng. |
| **Sự cố phụ thuộc** | Dịch vụ danh tính, SMS, email, push hoặc kho trạng thái lỗi. | “Tạm thời không thể hoàn tất xác minh. Vui lòng thử lại hoặc dùng phương thức dự phòng được cho phép.” |
| **Lỗi vận hành không mong đợi** | Timeout, lỗi cấu hình, exception. | Thông báo chung kèm mã tham chiếu; không trả stack trace, hostname hay thông tin secret. |

**Cùng thông báo công khai** không đồng nghĩa **cùng hành động xử lý nội bộ**. Hệ thống cần vẫn phát hiện tài khoản bị tấn công, ghi nhận sự cố OTP hết hạn, ngăn replay, hỗ trợ khôi phục và điều tra outage.

Ngược lại, **không nên che giấu mọi lỗi kỹ thuật thành “sai mật khẩu”**. Khi toàn bộ dịch vụ MFA gặp outage, hiển thị “mật khẩu sai” có thể khiến người dùng đổi mật khẩu không cần thiết và làm hệ thống hỗ trợ quá tải. Thông điệp về sự cố **toàn cục**, không tiết lộ thông tin một tài khoản cụ thể, thường an toàn và hữu ích hơn.

## 4. Account enumeration xảy ra ở những luồng nào?

Một ứng dụng có thể đã làm đúng ở màn hình login nhưng vẫn lộ sự tồn tại của tài khoản ở một màn hình phụ.

| Điểm vào | Cách rò rỉ thường gặp | Định hướng phòng vệ |
| --- | --- | --- |
| **Đăng nhập** | “Email không tồn tại” khác “Sai mật khẩu”. | Phản hồi tương đương cho những thất bại không xác minh được danh tính. |
| **Quên mật khẩu** | “Chúng tôi đã gửi email” chỉ khi account tồn tại; “Không tìm thấy người dùng” ở trường hợp khác. | Thông báo chung về việc **sẽ gửi hướng dẫn nếu tài khoản hợp lệ**. |
| **Đăng ký tài khoản** | “Email đã được sử dụng” ở một ứng dụng không cần tiết lộ danh sách thành viên. | Thiết kế thông báo và quy trình xác nhận phù hợp bối cảnh, chống dò hàng loạt. |
| **Gửi lại mã/khôi phục MFA** | Nút hoặc API chỉ trả thành công khi có số/thiết bị được đăng ký. | Dùng luồng có trạng thái thử thách và phản hồi không tiết lộ thông tin cho người chưa đủ bảo đảm. |
| **Kích hoạt hoặc vô hiệu tài khoản** | “Tài khoản này bị khóa” chỉ xuất hiện nếu username tồn tại. | Phản hồi chung khi chưa đủ tin cậy, thông báo chi tiết qua kênh phù hợp. |
| **Mời người dùng vào tổ chức** | “Nhân viên này chưa có tài khoản” hoặc khác biệt về redirect. | Kiểm tra quyền người mời, hạn chế suy đoán số lượng thành viên. |
| **Trang SSO/discovery** | Chuyển hướng sang IdP khác dựa trên email nội bộ. | Đánh giá thông tin nào là công khai, áp giới hạn và chính sách discovery. |
| **API/mobile app** | JSON `errorCode` khác, HTTP status khác hoặc trường `accountExists`. | Kiểm tra cả response máy đọc và giao diện, không chỉ UI web. |
| **Công cụ hỗ trợ/chatbot** | Trả lời “không có hồ sơ” cho người chưa được xác minh. | Chỉ tra cứu/tiết lộ sau kiểm tra quyền và xác thực phù hợp. |

### 4.1. Không phải mọi sự tồn tại của tài khoản đều là bí mật tuyệt đối

Trong một dịch vụ mạng xã hội có hồ sơ công khai, người dùng có thể được phép tìm kiếm tên thành viên. Điều đó **không có nghĩa** màn hình đăng nhập nên tiết lộ mật khẩu sai, phương thức MFA hay trạng thái bị khóa.

Trong dịch vụ nhân sự, y tế, tài chính hoặc quản trị doanh nghiệp, bản thân việc một địa chỉ có tài khoản có thể đã là thông tin nhạy cảm. Chính sách phải dựa trên **mô hình đe dọa, quyền riêng tư và mục đích dịch vụ**, không áp một câu chữ cho mọi sản phẩm.

## 5. So sánh phản hồi không an toàn và phản hồi an toàn hơn

| Tình huống | Phản hồi dễ rò rỉ | Phản hồi công khai nên cân nhắc |
| --- | --- | --- |
| Đăng nhập thất bại | “Tài khoản này không tồn tại.” | “Không thể xác minh thông tin đăng nhập. Hãy kiểm tra và thử lại.” |
| Mật khẩu sai | “Mật khẩu sai của tài khoản đã đăng ký.” | Dùng **cùng** thông báo với trường hợp không có tài khoản. |
| Tài khoản bị vô hiệu trước xác thực | “Nhân viên này đã nghỉ việc.” | Phản hồi không xác nhận danh tính; hỗ trợ qua kênh được kiểm soát. |
| Yêu cầu quên mật khẩu | “Không có email này trong hệ thống.” | “Nếu có tài khoản phù hợp, chúng tôi sẽ gửi hướng dẫn qua kênh đã đăng ký.” |
| Yêu cầu khôi phục MFA chưa được xác minh | “Bạn có khóa A và số điện thoại 09…”. | “Hãy hoàn tất bước xác minh để tiếp tục quy trình khôi phục.” |
| Mã OTP không được chấp nhận | “Mã đúng nhưng đã dùng từ IP khác tại 10:30.” | “Không thể xác minh mã này. Hãy dùng mã hợp lệ của yêu cầu hiện tại.” |
| Thông báo push không tới | “Push provider X trả lỗi token Y của thiết bị Z.” | “Hiện chưa thể hoàn tất yêu cầu xác minh. Hãy thử lại theo hướng dẫn.” |
| Lỗi server | “SQLException at auth-db-02, table credential…” | “Tạm thời không thể xử lý yêu cầu. Mã tham chiếu: …” |

**Thông điệp an toàn không phải lời khẳng định sai sự thật.** “Nếu có tài khoản phù hợp…” là cách diễn đạt có điều kiện; đừng nói “đã gửi email thành công” trong khi chưa có thông điệp nào được gửi.

### 5.1. Cẩn thận với thông báo đa ngôn ngữ

Cùng một trạng thái bảo mật phải nhất quán ở các ngôn ngữ/giao diện. Nếu bản tiếng Việt nói “Không thể xác minh”, nhưng bản tiếng Anh hoặc ứng dụng di động nói “User not found”, người kiểm thử vẫn có thể dò tài khoản qua client còn sót.

Cần quản lý tập thông điệp theo **mã phản hồi công khai ổn định**, bản dịch và kiểm thử tự động. Không dùng trực tiếp `exception.message` hoặc thông báo database để làm nội dung hiển thị.

## 6. Cùng một câu chữ vẫn có thể lộ qua HTTP và cấu trúc phản hồi

Giả sử hai yêu cầu login đều hiển thị “Thông tin đăng nhập không hợp lệ”, nhưng:

- Tài khoản không tồn tại → HTTP `404`.
- Mật khẩu sai → HTTP `401`.
- Tài khoản bị khóa → HTTP `403` và trường `lockReason`.

Kẻ tấn công có thể tự gọi API, không cần nhìn giao diện. Account enumeration vẫn xảy ra qua **mã HTTP hoặc payload**.

### 6.1. Không có một HTTP status bắt buộc cho mọi thất bại

Thông thường:

- `401 Unauthorized` liên quan tới yêu cầu xác thực chưa được đáp ứng trong ngữ cảnh giao thức.
- `403 Forbidden` dùng khi quyền truy cập không được cho phép, dù có thể đã xác thực.
- `429 Too Many Requests` phản ánh giới hạn tốc độ nếu thích hợp.
- `5xx` phản ánh sự cố dịch vụ/phụ thuộc, tùy cách hệ thống xử lý.

Cần sử dụng đúng ngữ nghĩa của giao thức/ứng dụng, nhưng **trong cùng một lớp thất bại nhạy cảm**, các khác biệt có thể quan sát phải được đánh giá và giảm thiểu. Không nên ép mọi endpoint trả `200 OK` khi lỗi, vì điều đó có thể làm hỏng client, cơ chế cache/giám sát và xử lý retry.

**Ví dụ:** hai trường hợp “không tồn tại” và “sai mật khẩu” có thể cùng trả một kiểu từ chối xác thực ở endpoint login. Trái lại, một người dùng **đã xác thực** nhưng không có quyền mở tài nguyên có thể nhận `403`, miễn là phản hồi không làm lộ nội dung bí mật của tài nguyên.

### 6.2. Các trường và dấu hiệu cần kiểm tra

- `status` và mã lỗi máy đọc như `USER_UNKNOWN`, `PASSWORD_WRONG`.
- Tên thuộc tính trong JSON: `accountExists`, `mfaMethods`, `phoneNumber`, `disabledReason`.
- Header: `Location`, `WWW-Authenticate`, retry header, cache header và header do framework tự sinh.
- Cookie được tạo hoặc xóa khác nhau theo trạng thái tài khoản.
- Kích thước phản hồi, template, asset, hình ảnh hoặc link riêng.
- Chuyển hướng hoặc URL chứa tham số mã hóa trạng thái tài khoản.
- Sự khác biệt giữa website, mobile API, giao thức SSO và endpoint cũ.

Đối với token/session, không trả về thông tin nội bộ có thể giúp kẻ tấn công xác định phiên nào đã bị thu hồi, tài khoản đang bị theo dõi hoặc phương thức nào có thể bypass MFA.

## 7. Thời gian phản hồi là một kênh phụ

Một endpoint có thể trả cùng status, cùng thông báo nhưng **mất thời gian khác nhau**:

- Account không tồn tại: tra cứu rồi trả lỗi ngay.
- Account tồn tại: chạy hàm kiểm tra mật khẩu tốn tài nguyên, gọi hệ thống rủi ro rồi trả lỗi.

Nếu chênh lệch đủ ổn định sau nhiều phép đo, kẻ tấn công có thể phân biệt hai trường hợp.

### 7.1. Hạn chế rò rỉ thời gian hợp lý

Khi thiết kế xác minh mật khẩu:

1. Tránh **thoát quá sớm** theo cách tạo khác biệt rõ ràng giữa account không tồn tại và mật khẩu sai.
2. Dùng phép kiểm tra mật khẩu an toàn và, khi thích hợp, **dummy password hash verification** với tham số tương đương cho tài khoản không tồn tại.
3. Dùng cơ chế **so sánh bí mật an toàn về thời gian** trong phạm vi phù hợp; không dùng phép so sánh từng ký tự dừng ở ký tự sai đầu tiên.
4. Đảm bảo các nhánh thất bại có chi phí xử lý tương đối đồng đều khi khả thi.
5. Giới hạn tần suất và giám sát những yêu cầu lặp lại nhiều lần để giảm khả năng đo đạc.
6. Thử phân bố độ trễ nhiều lần, không kết luận chỉ từ một request.

**Không có bảo đảm mọi đường chạy sẽ có thời gian giống hệt nhau** trong môi trường mạng phân tán. Cache, mạng, hệ điều hành và cấu hình đồng thời tạo nhiễu. Mục tiêu là giảm tín hiệu có thể khai thác; không dùng “thêm random delay” như biện pháp duy nhất. Chậm ngẫu nhiên không sửa lỗi **một nhánh bỏ qua hash**, và có thể làm tăng tải hoặc cho phép gây từ chối dịch vụ.

### 7.2. Đừng tạo side-channel mới khi đồng nhất thời gian

Chạy phép băm giả lập hoặc truy vấn bổ sung cần được thiết kế **không làm lộ chi tiết khác**, chẳng hạn kích thước response, số lần gọi nhà cung cấp OTP, ghi log hoặc resource consumption không kiểm soát.

Không cần gửi SMS, email hoặc push thật tới một tài khoản giả chỉ để “tạo độ trễ giống nhau”. Điều đó có thể gây rò rỉ khác, phát sinh chi phí và tạo công cụ spam. Phản hồi bên ngoài tương đương có thể được kết hợp với **hàng đợi/bộ điều phối có chính sách an toàn** bên trong.

## 8. Lỗi MFA: biết tới đâu, nói tới đó

Phản hồi của bước MFA phức tạp hơn login ban đầu vì nhiều lý do có thể dẫn tới cùng kết quả từ chối:

| Nguyên nhân nội bộ | Vấn đề nếu lộ trực tiếp | Hướng phản hồi |
| --- | --- | --- |
| OTP sai | Giúp đối tượng thử phân biệt mã gần đúng hoặc phương thức đúng. | “Không thể xác minh mã này.” |
| OTP hết hạn | Có thể giúp tính thời hạn chính xác và tăng hiệu quả thử mã. | “Không thể xác minh mã này. Hãy yêu cầu mã mới nếu cần.” |
| OTP đã được sử dụng | Có thể tiết lộ hoạt động của người dùng hoặc người khác trong tài khoản. | Từ chối replay; không công bố lịch sử sử dụng cụ thể. |
| Credential bị thu hồi | Tiết lộ trạng thái phòng thủ/tài khoản. | Hướng dẫn dùng phương thức được phép hoặc hỗ trợ phù hợp, tùy mức xác thực đã đạt. |
| Challenge thuộc phiên khác | Dễ bị khai thác để đoán cấu trúc phiên. | Phản hồi chung, log vi phạm ràng buộc phiên. |
| Thiết bị push offline | Có thể tiết lộ thiết bị, nhà cung cấp và địa chỉ. | “Chưa thể hoàn tất xác minh”; cung cấp lựa chọn dự phòng an toàn nếu có. |
| Chính sách yêu cầu mức mạnh hơn | Có thể tiết lộ loại quyền/tác vụ và các phương thức đã đăng ký. | Nếu đã có quyền xem thao tác, yêu cầu **xác thực mạnh hơn** nhưng không lộ chi tiết không cần thiết. |
| Quá nhiều lần thử | Có thể làm lộ ngưỡng kiểm soát cụ thể. | Thông báo tạm dừng theo chính sách và cách tiếp tục an toàn. |

### 8.1. Không gửi chi tiết phương tiện trước khi đủ quyền

Ví dụ, sau khi người lạ nhập một email, API không nên trả:

```json
{
  "accountExists": true,
  "mfaEnabled": true,
  "factors": ["totp", "sms", "security_key"],
  "phone": "+84...1234",
  "lastLoginCity": "..."
}
```

Các trường trên là **ví dụ phản hồi nên tránh**, không phải mẫu API được khuyến nghị. Chúng cho biết account tồn tại, phương thức hiện có, kênh nhắm mục tiêu và lịch sử.

Chỉ sau khi đạt **điều kiện xác thực/ủy quyền phù hợp**, giao diện có thể đưa thông tin cần thiết cho người dùng quản lý tài khoản, ví dụ danh sách khóa đã đăng ký. Ngay cả khi đã xác thực, vẫn nên che bớt đích liên lạc, không đưa seed, mã recovery hay private key ra response.

### 8.2. “Sai mã” và “mất kết nối” không cùng cách khắc phục

Có thể dùng **cùng một thông điệp từ chối không tiết lộ lý do nhạy cảm** với các loại OTP thất bại tương tự, nhưng khi có lỗi hệ thống xác minh trên diện rộng, hiển thị lời hướng dẫn phù hợp hơn: “Tạm thời không thể hoàn tất xác minh; hãy thử lại hoặc dùng phương thức dự phòng được phép”.

Quan trọng là dù thông điệp nào xuất hiện, verifier **không được chấp nhận MFA khi chưa có bằng chứng hợp lệ**, kể cả nhà cung cấp SMS/push hoặc kho trạng thái gặp sự cố.

## 9. Quên mật khẩu và khôi phục: trả lời chung nhưng xử lý thật

Luồng **“Quên mật khẩu”** là một điểm kiểm tra account enumeration quan trọng. Nếu người dùng chưa đăng nhập chỉ cần nhập email để nhận câu trả lời “Email chưa có tài khoản”, hệ thống đã trở thành công cụ tra cứu thành viên.

Một thông báo công khai hữu ích:

> “Nếu thông tin bạn nhập khớp với tài khoản hợp lệ, chúng tôi sẽ gửi hướng dẫn qua kênh đã đăng ký. Vui lòng kiểm tra hộp thư và thử lại sau nếu cần.”

Thông báo này không xác nhận tài khoản tồn tại và không cam kết rằng dịch vụ **thực sự đã gửi** thông điệp cho mọi input.

### 9.1. Luồng xử lý an toàn về nguyên tắc

```mermaid
sequenceDiagram
    participant U as Người yêu cầu
    participant W as Website / API
    participant A as Dịch vụ danh tính
    participant N as Hệ thống gửi thông báo
    U->>W: Nhập địa chỉ cần khôi phục
    W->>A: Yêu cầu recovery với giới hạn tốc độ
    A->>A: Kiểm tra trạng thái và quyền gửi nội bộ
    alt Tài khoản hợp lệ và đủ điều kiện
        A->>N: Tạo/gửi hướng dẫn có thời hạn đến kênh đã đăng ký
    else Không đủ điều kiện hoặc không có tài khoản
        A->>A: Không tiết lộ kết quả qua phản hồi công khai
    end
    A-->>W: Kết quả công khai không cho dò account
    W-->>U: Nếu phù hợp, hướng dẫn sẽ được gửi
```

**Không vì phản hồi chung mà bỏ các kiểm tra nội bộ:** rate limiting, chống spam, bảo vệ token recovery, thời hạn hiệu lực, kiểm tra kênh và ghi nhận sự kiện đều phải hoạt động.

### 9.2. Các bẫy cần kiểm tra

- **Số lần gửi:** tài khoản tồn tại thì trả “Hãy thử sau 60 giây”, account không tồn tại lại trả ngay “Yêu cầu đã nhận” → có thể bị phân biệt.
- **Độ trễ:** chỉ thực hiện một chuỗi xử lý dài ở trường hợp tồn tại → rò qua timing.
- **Chuyển hướng:** tài khoản tồn tại đi sang `/check-email`, tài khoản không tồn tại quay về `/forgot-password`.
- **Chi tiết người nhận:** chỉ tài khoản tồn tại mới hiển thị “Đã gửi tới `a***@example.com`”.
- **Thư gửi đi:** người kiểm soát một địa chỉ email có thể nhận thông điệp hợp lệ. Điều đó không cấp quyền tra cứu tài khoản khác; vẫn phải bảo vệ nội dung, chống lạm dụng và giải thích mục đích.
- **Email bị chiếm:** recovery qua email có thể yếu hơn mức xác thực bảo vệ tài nguyên; không mặc nhiên dùng email để gỡ mọi yếu tố MFA của tài khoản đặc quyền.

**Đối với đăng ký tài khoản**, có thể cần xử lý email trùng để phục vụ người dùng. Tuy vậy, nơi mà sự tồn tại của tài khoản là riêng tư, nên cân nhắc thông điệp trung tính, xác minh sở hữu email qua kênh được bảo vệ và chính sách chống dò hàng loạt. Không thể dùng cùng chiến lược cho một diễn đàn công khai và một hệ thống y tế mà không xem yêu cầu nghiệp vụ.

### 9.3. Thay đổi MFA là bước riêng, không phải chỉ một trang email link

Một mã hoặc đường link khôi phục **không tự động** chứng minh người dùng đáp ứng yêu cầu chống phishing hay mức bảo đảm đã đặt cho tài khoản. Khi mất tất cả phương tiện, cần quy trình **account recovery** có bảo vệ tương xứng; chỉ sau khi điều kiện đạt mới liên kết authenticator mới và thu hồi phương tiện cũ.

Thông báo lỗi trong recovery không nên tiết lộ “tài khoản này có ba khóa FIDO2, một ứng dụng TOTP và số điện thoại X” cho người chưa được xác minh. Với người đã được xác minh đủ mạnh, hệ thống có thể hiển thị hướng dẫn cụ thể hơn.

## 10. Giới hạn tốc độ và chống lạm dụng cũng có thể làm lộ trạng thái tài khoản

**Rate limiting, chống brute force và kiểm soát gửi OTP** là bắt buộc về mặt thiết kế an toàn, nhưng nếu áp không nhất quán, chúng có thể vô tình trở thành một kênh dò tài khoản.

Ví dụ:

- Tài khoản tồn tại: sau ba lần nhập sai hệ thống trả `429` và “Tài khoản đã bị khóa”.
- Tài khoản không tồn tại: gửi hàng trăm lần vẫn chỉ trả lỗi chung.

Kẻ tấn công đo được khác biệt mà không cần biết mật khẩu.

### 10.1. Nguyên tắc kiểm soát

1. Giới hạn **theo nhiều chiều** phù hợp: tài khoản/định danh, IP, thiết bị, phiên, tuyến API hoặc các tín hiệu rủi ro khác.
2. Tránh để một chính sách giới hạn duy nhất phụ thuộc trực tiếp vào “account tồn tại hay không” khiến người ngoài dễ quan sát.
3. Không tiết lộ **số lần thử còn lại chính xác, bộ đếm nội bộ, quy tắc mở khóa hoặc mức ưu tiên bảo mật** nếu không cần.
4. Áp cooldown, backoff hoặc challenge bổ sung theo mức rủi ro; đảm bảo đường resend OTP không bypass giới hạn.
5. Phân biệt chống lạm dụng với hành vi **khóa tài khoản vĩnh viễn**, bởi kẻ tấn công có thể cố gây từ chối dịch vụ cho người dùng hợp lệ.
6. Có cơ chế hỗ trợ/khôi phục được kiểm soát cho người bị chặn nhầm, không lộ thông tin định danh cho người chưa xác thực.

Nếu trả `429` và header `Retry-After`, hãy kiểm tra xem **cách áp dụng và giá trị của nó** có tạo tín hiệu dễ dùng để suy ra trạng thái tài khoản không. Việc sử dụng `429` là hợp lý khi thật sự vượt giới hạn; vấn đề là **khác biệt có tương quan với sự tồn tại của tài khoản**.

### 10.2. Không dùng CAPTCHA như biện pháp duy nhất

CAPTCHA hoặc yêu cầu xác minh bổ sung có thể giúp giảm tốc độ tự động hóa nhưng không sửa được phản hồi “User not found” hoặc khác biệt HTTP. Nó còn có thể gây khó khăn cho người dùng khuyết tật.

Cần xem CAPTCHA, chống bot, giới hạn tốc độ, phản hồi chung và kiểm tra timing như **các lớp bảo vệ bổ sung**, không phải phương án thay thế lẫn nhau.

## 11. Xử lý sự cố hệ thống mà không tiết lộ chi tiết nội bộ

Một ứng dụng có thể gặp lỗi ở nhiều tầng:

- Kết nối cơ sở dữ liệu danh tính thất bại.
- Nhà cung cấp gửi SMS/push từ chối yêu cầu.
- Dịch vụ khóa mật mã, verifier hoặc kho trạng thái challenge không khả dụng.
- IdP/SSO đang bảo trì.
- Cấu hình chứng thư, CA hoặc hệ thống kiểm tra thu hồi bị lỗi.

Thông điệp công khai nên nói **người dùng có thể làm gì**, không mô tả chi tiết kiến trúc. Ví dụ:

- “Tạm thời không thể xử lý yêu cầu xác minh. Vui lòng thử lại sau.”
- “Hiện không thể hoàn tất bước xác thực này. Nếu đã đăng ký phương thức dự phòng, bạn có thể chọn phương thức được cho phép.”
- “Không thể tiếp tục thao tác lúc này. Vui lòng liên hệ hỗ trợ và cung cấp mã tham chiếu.”

Không hiển thị:

- Stack trace, đường dẫn thư mục/mã nguồn, tên cơ sở dữ liệu hoặc câu truy vấn.
- Hostname, địa chỉ mạng nội bộ, phiên bản thư viện hoặc tên nhà cung cấp đã lỗi nếu không cần công bố.
- Tên policy/rule rủi ro bí mật, danh sách yếu tố của tài khoản, trạng thái khóa/mở chính xác.
- Seed, OTP, khóa riêng, token, cookie hoặc thông tin nhận dạng nhạy cảm.
- Nội dung raw exception từ SDK hoặc lỗi JSON của nhà cung cấp.

### 11.1. Khi MFA không khả dụng phải làm gì?

**Không được coi “provider không phản hồi” là “người dùng đã qua MFA”.** Hệ thống phải giữ ngưỡng xác thực yêu cầu: không cấp phiên đặc quyền chỉ vì không gửi được OTP hoặc chưa kiểm tra được trạng thái khóa.

Có thể:

- Yêu cầu người dùng thử lại sau.
- Cung cấp **authenticator dự phòng đã đăng ký** và đáp ứng cùng chính sách.
- Cho phép tác vụ ở **mức quyền thấp hơn** khi có bằng chứng đủ cho mức đó, tuyệt đối không gắn nhãn là đã qua MFA mạnh.
- Chuyển sang account recovery có kiểm soát nếu mất toàn bộ phương tiện.
- Kích hoạt runbook vận hành cho sự cố diện rộng.

Một lỗi hệ thống **trên diện rộng** có thể được thông báo công khai ở mức phù hợp (ví dụ tình trạng dịch vụ) mà không làm lộ việc **một tài khoản cụ thể** có tồn tại hay bị khóa.

### 11.2. Mã tham chiếu an toàn

Một mã tham chiếu hữu ích cho hỗ trợ:

- Được tạo **ngẫu nhiên hoặc không dễ đoán**, không chứa tên tài khoản, số điện thoại, thời gian bí mật hay định danh hạ tầng.
- Dùng để **tra cứu log nội bộ** dưới quyền truy cập phù hợp.
- Không cấp khả năng truy cập tài khoản, reset mật khẩu hoặc vượt xác thực.
- Có thời hạn lưu, cơ chế tránh lạm dụng và mức độ chi tiết nội bộ tương xứng.

Ví dụ thông điệp: “Không thể hoàn tất yêu cầu. Hãy thử lại sau. Mã hỗ trợ: `R7Q9-N2K4`.” Mã này chỉ là **ví dụ minh họa**, không phải một secret hay token xác thực.

## 12. Tách mã lỗi nội bộ, mã lỗi công khai và hướng dẫn người dùng

Một cách thiết kế thực dụng là định nghĩa **bảng ánh xạ lỗi**.

| Internal reason (chỉ log có quyền) | Public error class | Nội dung người dùng | Hành động hệ thống |
| --- | --- | --- | --- |
| `ACCOUNT_NOT_FOUND` | `AUTH_NOT_VERIFIED` | Không thể xác minh đăng nhập. | Ghi nhận thử thất bại; áp giới hạn phù hợp. |
| `PASSWORD_MISMATCH` | `AUTH_NOT_VERIFIED` | **Cùng thông điệp** như trên. | Ghi nhận thất bại, không trả chi tiết. |
| `ACCOUNT_DISABLED` trước khi xác minh | `AUTH_NOT_VERIFIED` | Phản hồi chung theo chính sách. | Không cấp phiên, xử lý account lifecycle. |
| `OTP_MISMATCH` | `CHALLENGE_NOT_VERIFIED` | Không thể xác minh mã. | Giới hạn thử, kiểm tra challenge. |
| `OTP_EXPIRED` | `CHALLENGE_NOT_VERIFIED` | Cùng thông điệp, hướng dẫn yêu cầu mã mới. | Không chấp nhận mã cũ. |
| `OTP_REPLAY` | `CHALLENGE_NOT_VERIFIED` | Cùng thông điệp, không nói ai đã dùng. | Chống dùng lại và cảnh báo khi phù hợp. |
| `AUTHENTICATOR_REVOKED` | `CHALLENGE_NOT_VERIFIED` hoặc luồng hỗ trợ đã xác thực | Không thể hoàn tất xác minh. | Từ chối credential cũ, không tự cho đăng ký lại. |
| `RATE_LIMIT` | `RETRY_LATER` | Yêu cầu tạm thời bị giới hạn. | Áp cooldown theo chính sách. |
| `MFA_PROVIDER_TIMEOUT` | `TEMPORARILY_UNAVAILABLE` | Tạm thời chưa thể xác minh. | Giữ fail-closed; thử phương thức dự phòng được phép. |
| `UNEXPECTED_EXCEPTION` | `TEMPORARILY_UNAVAILABLE` | Lỗi tạm thời, kèm mã tham chiếu. | Cảnh báo, log đã che secret, không cấp phiên. |

**Bảng minh họa, không phải yêu cầu mỗi hệ thống phải dùng chính xác các mã trên.** Điều cần bảo đảm là một lớp lỗi công khai không làm lộ khác biệt nhạy cảm mà lớp chẩn đoán nội bộ vẫn đủ rõ để vận hành.

### 12.1. Logic quyết định trung lập với ngôn ngữ

```text
Khi nhận yêu cầu đăng nhập:
  kiểm tra định dạng yêu cầu và giới hạn chống lạm dụng
  thực hiện xác minh bằng quy trình phù hợp

  nếu danh tính không được xác minh:
      ghi lý do chi tiết vào log bảo mật có phân quyền
      trả lớp AUTH_NOT_VERIFIED với thông điệp chung
      không trả trạng thái account, factor hoặc metadata nội bộ

  nếu cần MFA:
      chỉ tạo challenge phù hợp với danh tính và ngữ cảnh
      không cấp phiên đầy đủ khi challenge chưa được xác minh

Khi xác minh MFA:
  kiểm tra challenge, phương tiện, thời hạn, replay và chính sách
  nếu không đạt:
      ghi lý do nội bộ có kiểm soát
      trả lớp CHALLENGE_NOT_VERIFIED hoặc TEMPORARILY_UNAVAILABLE
      không tiết lộ seed, OTP kỳ vọng hoặc nguyên nhân chi tiết

Khi xảy ra lỗi không mong đợi:
  không mặc định xác thực thành công
  tạo mã tham chiếu không nhạy cảm
  ghi log và cảnh báo qua kênh vận hành
  trả thông điệp an toàn, có hướng xử lý
```

Các chi tiết như HTTP status, phiên giao thức SSO và cách kiểm tra timing phải được đặc tả riêng cho từng endpoint. **Không sao chép ví dụ logic này thành mã production mà bỏ qua threat modeling và kiểm thử.**

## 13. Log bảo mật: ghi đủ để điều tra, không biến log thành kho bí mật

Lớp thông điệp công khai nên hạn chế chi tiết, nhưng đội vận hành vẫn cần biết hệ thống đã từ chối vì lý do gì.

**Một bản ghi phù hợp có thể gồm:**

- Event ID, thời gian từ nguồn đáng tin, dịch vụ/endpoint và correlation ID.
- Loại sự kiện: đăng nhập thất bại, MFA mismatch, rate limit, challenge expired, session revoked.
- Lý do nội bộ theo taxonomy ổn định.
- Định danh tài khoản **đã được xử lý phù hợp**, ví dụ ID nội bộ có phân quyền hoặc giá trị giả danh; không cần đưa email plaintext vào mọi log.
- Metadata kỹ thuật tối thiểu cần thiết để điều tra, với thời hạn lưu và phân quyền.
- Kết quả chính sách, nhưng không ghi đầy đủ nội dung quy tắc bí mật ra kênh không được bảo vệ.

**Không ghi:**

- Mật khẩu, PIN, seed TOTP, QR enrollment, OTP nhập vào hoặc OTP kỳ vọng.
- Access token, refresh token, session cookie, private key, recovery code.
- Toàn bộ HTTP body chứa thông tin xác thực, header `Authorization` hoặc `Cookie`.
- Dữ liệu cá nhân vượt quá nhu cầu điều tra, ví dụ số điện thoại đầy đủ khi chỉ cần một ID tham chiếu.

### 13.1. Phân quyền theo vai trò

Một nhân viên hỗ trợ tuyến đầu có thể cần biết “yêu cầu bị từ chối do vấn đề xác thực, chuyển sang quy trình recovery”, nhưng **không nhất thiết có quyền đọc raw security log, danh sách thiết bị, IP chi tiết hoặc cài đặt rủi ro**.

Cần thiết kế **mức hiển thị nội bộ** theo nhiệm vụ: hỗ trợ người dùng, vận hành dịch vụ, điều tra an ninh. Tất cả truy cập dữ liệu nhạy cảm cần được kiểm toán.

### 13.2. Theo dõi dấu hiệu enumeration

Các tín hiệu có thể hữu ích:

- Nhiều yêu cầu login/reset từ cùng một nguồn với nhiều tên người dùng khác nhau.
- Tỷ lệ account-miss cao bất thường.
- Nhiều lần yêu cầu gửi lại mã, thiếu tương ứng với lần xác thực thành công.
- Cố thử các endpoint phụ để tra trạng thái account/MFA.
- Phân bố request theo IP, ASN, device fingerprint hoặc tài khoản có hành vi bất thường.

**Không tự coi tất cả người dùng nhập sai là kẻ tấn công.** Tín hiệu cần được đối chiếu, bảo vệ quyền riêng tư và tránh khóa nhầm người dùng hợp lệ.

## 14. Thông báo rõ ràng mà không xác nhận dữ liệu nhạy cảm

Thông báo chung không nên trở thành thông báo mơ hồ đến mức người dùng hợp lệ không biết xử lý thế nào. Có thể thiết kế **hướng dẫn hành động** thay vì tiết lộ **nguyên nhân nội bộ**.

| Luồng | Thông báo có thể dùng | Hướng tiếp theo |
| --- | --- | --- |
| Đăng nhập thất bại | “Không thể xác minh thông tin đăng nhập.” | Kiểm tra thông tin, dùng chức năng khôi phục chính thức nếu cần. |
| OTP không được chấp nhận | “Không thể xác minh mã cho yêu cầu hiện tại.” | Kiểm tra đúng yêu cầu; nếu đã hết thời gian, yêu cầu mã mới theo giới hạn. |
| Yêu cầu bị giới hạn | “Có quá nhiều yêu cầu trong thời gian ngắn.” | Thử lại theo thời gian/điều kiện được phép, liên hệ hỗ trợ nếu cần. |
| Quên mật khẩu | “Nếu có tài khoản phù hợp, hướng dẫn sẽ được gửi.” | Kiểm tra kênh đã đăng ký; không khẳng định có account. |
| Phương thức chính không khả dụng | “Tạm thời không thể hoàn tất xác minh.” | Chọn phương thức dự phòng đủ mạnh đã đăng ký, hoặc thử lại sau. |
| Thao tác nhạy cảm cần xác thực lại | “Cần xác minh lại trước khi tiếp tục.” | Thực hiện step-up theo chính sách; không tự giảm quyền bảo vệ. |
| Lỗi không mong đợi | “Tạm thời không thể xử lý yêu cầu. Mã tham chiếu: …” | Thử lại hoặc cung cấp mã tham chiếu khi liên hệ hỗ trợ. |

Thông báo nên **đúng ngữ cảnh, dễ đọc và có thể tiếp cận**: văn bản rõ, không chỉ dùng màu sắc để biểu thị lỗi, có trạng thái để công nghệ hỗ trợ nhận biết, và hướng dẫn tương đương trên thiết bị di động.

### 14.1. Khi nào có thể nói cụ thể hơn?

Sau khi người dùng **đã xác thực với mức bảo đảm phù hợp**, chẳng hạn vào khu vực quản lý bảo mật tài khoản, có thể hiển thị:

- “Khóa bảo mật này đã được thu hồi. Hãy dùng phương thức còn hiệu lực.”
- “Bạn không thể xóa phương tiện cuối cùng trước khi đăng ký phương tiện thay thế.”
- “Phiên của thiết bị đã chọn đã được đăng xuất.”

Tuy nhiên vẫn không nên lộ **seed, khóa riêng, mã khôi phục nguyên văn hoặc chi tiết rủi ro bí mật**. Mức thông tin cho phép còn phụ thuộc vào **authorization** cho đúng tài nguyên, không chỉ việc có một session.

### 14.2. Tôn trọng quyền riêng tư và tránh xác nhận qua thông báo phụ

Ngay cả khi trang web trả lời chung, một email cảnh báo đến hộp thư hợp lệ có thể cho người thực sự kiểm soát hộp thư biết có yêu cầu. Đây có thể là chủ đích phục vụ an toàn, **không phải bằng chứng được phép công bố cho người gửi yêu cầu trên trang web**.

Không đặt thông tin nhạy cảm vào subject, URL query, push notification trên màn hình khóa hoặc trang preview nếu không cần. Đặc biệt, một thông báo gửi tới kênh khôi phục **không tự làm người nhận đạt mức xác thực cần cho thao tác**.

## 15. Kiểm thử chống rò rỉ tài khoản và nguyên nhân lỗi

Kiểm thử cần so sánh những trạng thái **khác nhau về nội bộ nhưng nên tương đương khi quan sát từ bên ngoài**. Thực hiện trong môi trường được cấp phép, với tài khoản giả lập; không dò tài khoản người thật.

| Kịch bản | Hai nhánh đem so | Điều kiện nghiệm thu |
| --- | --- | --- |
| **Login không có account / sai mật khẩu** | Tên chưa đăng ký và mật khẩu sai của tài khoản test. | Không phân biệt qua thông điệp, payload, status, redirect và dấu hiệu phụ có thể khai thác. |
| **Account bị vô hiệu** | Credential không được phép so với trạng thái login failure tương ứng. | Không tự tiết lộ lý do bị khóa hoặc tình trạng nhân sự cho người chưa xác thực. |
| **Forgot password** | Email có account test và email không có account. | Phản hồi công khai không xác nhận tồn tại; gửi thông điệp theo policy nội bộ. |
| **Resend OTP** | Challenge hợp lệ, hết hạn, không tồn tại hoặc đã bị hủy. | Không tiết lộ kênh/thiết bị hoặc trạng thái account trái chính sách. |
| **Sai/hết hạn/đã dùng OTP** | Các trạng thái bị từ chối. | Không đưa OTP kỳ vọng, counter, người dùng trước hoặc trạng thái nội bộ ra response. |
| **MFA chưa đủ bảo đảm** | Phiên chỉ qua yếu tố đầu, phiên đã qua MFA. | Không cấp quyền trước xác minh; chi tiết chỉ hiển thị khi đã được phép. |
| **Authenticator bị thu hồi** | Khóa hợp lệ và khóa đã bị thu hồi. | Credential cũ không xác thực được, không công bố metadata nhạy cảm. |
| **Rate limit** | Tên account test tồn tại và không tồn tại khi bị giới hạn. | Khác biệt giới hạn không tạo công cụ dò account đáng tin cậy. |
| **Timing** | Account tồn tại và không tồn tại với thông tin sai. | Không có chênh lệch hệ thống dễ khai thác, xét nhiều phép đo và nhiễu mạng. |
| **API vs giao diện** | Web, mobile, endpoint trực tiếp, giao thức cũ. | Không có một client trả `USER_EXISTS` khi client khác đã che. |
| **HTTP/headers** | Các nhánh thất bại tương đương. | Không lộ qua status, `Location`, header, cookie hoặc `Retry-After` khác biệt nhạy cảm. |
| **SSO/discovery** | Định danh giả lập thuộc/không thuộc một IdP. | Hành vi phản hồi đáp ứng chính sách công bố danh tính và chống dò. |
| **Lỗi OTP provider** | Provider không phản hồi hoặc timeout. | Không tiết lộ hostname, key, stack trace; không tự vượt MFA. |
| **Exception nội bộ** | Lỗi cơ sở dữ liệu hoặc component bảo mật. | Có mã tham chiếu, thông điệp an toàn, log nội bộ được phân quyền. |
| **Đa ngôn ngữ** | UI tiếng Việt/Anh và các thông điệp mobile. | Không khác biệt mức thông tin tiết lộ khi chuyển ngôn ngữ. |
| **Khôi phục bằng helpdesk** | Người gọi có/không có bằng chứng danh tính thích hợp. | Không cho nhân viên xác nhận chi tiết hoặc reset khi chưa đạt chính sách. |

### 15.1. Kiểm tra các side-channel ít được chú ý

Đừng chỉ so `message` trong JSON. Kiểm tra:

1. **Kích thước phản hồi** và thời gian phản hồi ở nhiều lượt.
2. Các **HTTP status/redirect** và trường có thể bị cache.
3. Cookie hoặc token tạm được tạo khác nhau dù thông báo giống nhau.
4. Kênh thông báo phụ hoặc callback có sự kiện theo trạng thái tài khoản.
5. Kết quả CAPTCHA, challenge rủi ro hoặc rate limiting có tiết lộ ngầm.
6. Hành vi của ứng dụng đã cài cũ, mobile client hoặc API chưa được cập nhật.

Đo timing phải có **mẫu thử đủ lớn và điều kiện kiểm soát phù hợp**. Kết quả không chứng minh hệ thống “không thể dò” tuyệt đối; mục tiêu là nhận diện tín hiệu thực tế có thể khai thác và xử lý theo mức rủi ro.

### 15.2. Kiểm tra cả đường lỗi an toàn lẫn trải nghiệm đúng

Một hệ thống có thể che mọi nguyên nhân nhưng trở nên khó sử dụng. Bài nghiệm thu cần đảm bảo:

- Người nhập sai vẫn có **hướng khôi phục chính thức**.
- Người nhập OTP sát hết hạn nhận được hướng dẫn rõ mà không lộ thông tin nội bộ.
- Lỗi nhà cung cấp không được hiểu nhầm thành mật khẩu sai.
- Người dùng có phương tiện dự phòng được phép vẫn sử dụng được phương tiện đó.
- Người dùng khuyết tật có thể đọc, nghe hoặc điều hướng thông báo an toàn.
- Đội hỗ trợ có mã tham chiếu và log đủ để xử lý mà không yêu cầu người dùng đưa mã OTP/secret.

## 16. Ba tình huống phân tích

### Tình huống A – Thông báo giống nhau nhưng HTTP status khác nhau

Hai email giả lập được thử với cùng một mật khẩu sai. UI luôn hiển thị “Không thể xác minh”. Tuy nhiên API trả `404` cho email chưa đăng ký và `401` cho email đã có tài khoản.

**Câu hỏi:** kẻ tấn công có còn dò được tài khoản không? Cần kiểm tra những gì ngoài nội dung text? Có phải đổi tất cả response thành HTTP `200` mới sửa được không?

**Hướng phân tích:** status vẫn là tín hiệu rò rỉ; cần thống nhất các biểu hiện có thể quan sát trong nhóm thất bại tương đương, đồng thời giữ ngữ nghĩa giao thức hợp lý. Không bắt buộc mọi lỗi đều trả `200`.

### Tình huống B – Recovery thông báo chung nhưng thời gian khác nhau

Luồng “Quên mật khẩu” có cùng câu trả lời cho mọi email. Tuy nhiên account tồn tại phải đợi gửi email đồng bộ nên mất trung bình nhiều giây; account không tồn tại trả gần như ngay lập tức.

**Câu hỏi:** thông tin nào có thể bị suy ra qua timing? Có nên gửi email giả cho account không tồn tại để tạo độ trễ không? Các lựa chọn nào cân bằng tính riêng tư và vận hành?

**Hướng phân tích:** nên đánh giá xử lý bất đồng bộ, các nhánh có chi phí tương đối đồng đều, rate limiting, đo đạc thực tế và chống spam. Không gửi thông điệp vô nghĩa tới bên thứ ba chỉ để che thời gian.

### Tình huống C – MFA provider gặp sự cố

Dịch vụ push đang lỗi. Trong phiên người dùng đã nhập đúng mật khẩu, hệ thống hiển thị nguyên văn: “Provider push P lỗi: token thiết bị `abc123`, host `push-node-07`”. Một phiên bản client khác lại tự cho phép đăng nhập để “tránh gián đoạn”.

**Câu hỏi:** có mấy lỗi bảo mật khác nhau? Phản hồi nào hợp lý hơn? Khi nào được chuyển sang authenticator dự phòng?

**Hướng phân tích:** lỗi thứ nhất là **lộ hạ tầng và dữ liệu nội bộ**, lỗi thứ hai là **bypass MFA/fail-open**. Cần phản hồi an toàn và chỉ cho phép phương thức khác nếu nó đã được đăng ký và **đáp ứng mức bảo đảm của tài nguyên**.

### Bài thực hành thiết kế

Chọn **một hệ thống giả định**, tạo ma trận gồm các endpoint `/login`, `/forgot-password`, `/verify-mfa` và `/recover-account`. Với mỗi endpoint ghi:

- Những trạng thái nội bộ cần phân biệt trong log.
- Các trạng thái nào phải cho phản hồi công khai tương đương.
- HTTP status, kích thước/định dạng và timing cần kiểm tra.
- Có thể hướng dẫn người dùng làm gì tiếp theo mà không lộ dữ liệu.
- Chính sách chống lạm dụng và xử lý lỗi provider.
- Một phép thử chứng minh hệ thống không tự bypass MFA.

Không dùng tài khoản thật, không gửi yêu cầu dò tên đăng nhập ngoài môi trường thử nghiệm được cấp phép và không thu thập bí mật đăng nhập của người khác.

## 17. Checklist nghiệm thu luồng phản hồi lỗi

- [ ] Không xác nhận sự tồn tại của tài khoản cho người chưa có đủ quyền thông qua login, reset, recovery hoặc MFA discovery.
- [ ] Phản hồi cho các thất bại tương đương không phân biệt được qua thông điệp, status, payload, redirect, header hoặc cookie.
- [ ] Đã đánh giá khác biệt thời gian và nhánh bỏ qua kiểm tra mật khẩu.
- [ ] Không trả danh sách authenticator, số liên lạc, trạng thái khóa hoặc thời gian đăng nhập gần nhất trước khi đủ điều kiện.
- [ ] OTP sai, hết hạn, đã dùng hoặc thuộc phiên khác không làm lộ seed/counter/OTP kỳ vọng.
- [ ] Giới hạn tốc độ, cooldown và CAPTCHA không tạo kênh enumeration mới dễ khai thác.
- [ ] Quên mật khẩu có thông báo có điều kiện, không khẳng định đã gửi tới email không tồn tại.
- [ ] Lỗi hệ thống trả hướng dẫn an toàn, có mã tham chiếu, không chứa stack trace hay hạ tầng nội bộ.
- [ ] Khi MFA provider hoặc verifier lỗi, hệ thống **không fail-open**.
- [ ] Đường dự phòng/recovery chỉ cấp quyền theo mức bảo đảm được phép.
- [ ] Mã lỗi nội bộ và log có phân quyền, được kiểm toán, che toàn bộ mật khẩu/OTP/PIN/token/seed.
- [ ] API, web, mobile, SSO, client cũ và các bản dịch được kiểm tra cùng mức rò rỉ.
- [ ] Đội hỗ trợ có công cụ truy vết mà không yêu cầu người dùng cung cấp thông tin xác thực.
- [ ] Phản hồi vẫn dễ hiểu, dễ tiếp cận và đưa ra hành động tiếp theo phù hợp.
- [ ] Có giám sát enumeration, password spraying, OTP abuse và sự cố hàng loạt mà không kết luận sai mọi người dùng nhập lỗi là tấn công.

## 18. Tài liệu tham khảo và kết luận

Các nguồn sau cung cấp những nguyên tắc cần đối chiếu khi xây dựng chính sách xác thực thật:

- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): phản hồi xác thực chung, chống account enumeration, thời gian xử lý, chống thử đoán và xác thực lại.
- [OWASP – Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): phản hồi nhất quán, recovery token, giới hạn yêu cầu và bảo vệ tài khoản trong luồng quên mật khẩu.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA challenge, thay yếu tố, khôi phục và rủi ro lừa đảo.
- [OWASP – Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html): phân biệt thông điệp công khai và chẩn đoán nội bộ, không làm lộ exception hoặc dữ liệu nhạy cảm.
- [OWASP – Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): ghi log bảo mật có cấu trúc, phân quyền và tránh ghi dữ liệu xác thực.
- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): quản lý authenticator, xác minh, giới hạn số lần thử, vòng đời và mức bảo đảm.
- [IETF RFC 9110 – HTTP Semantics](https://datatracker.ietf.org/doc/html/rfc9110): ngữ nghĩa HTTP status và hành vi của client.
- [IETF RFC 9457 – Problem Details for HTTP APIs](https://datatracker.ietf.org/doc/html/rfc9457): cấu trúc mô tả lỗi API; khi sử dụng vẫn phải tránh đưa nguyên nhân nội bộ hoặc trạng thái account nhạy cảm vào chi tiết công khai.

**Kết luận:** phản hồi lỗi an toàn trong MFA không chỉ là thay câu “tài khoản không tồn tại” bằng “thông tin đăng nhập không hợp lệ”. Cần **đồng nhất những tín hiệu có thể quan sát** của các thất bại nhạy cảm, bao gồm API/HTTP, thời gian, redirect và kênh phụ, đồng thời giữ log nội bộ đủ rõ để điều tra và vận hành.

Mục tiêu là hai yêu cầu cùng lúc: **không giúp người chưa được xác thực khám phá tài khoản hoặc cơ chế bảo vệ**, và **không khiến người dùng hợp lệ mất khả năng xử lý sự cố**. Khi thiếu bằng chứng xác thực bắt buộc, hệ thống phải từ chối hoặc hướng dẫn khôi phục đúng quy trình, **không bao giờ tự cấp quyền chỉ vì một thành phần xác thực bị lỗi**.
