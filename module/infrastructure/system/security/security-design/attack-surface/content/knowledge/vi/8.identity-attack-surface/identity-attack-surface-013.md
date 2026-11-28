# User enumeration

User enumeration là việc suy ra một tài khoản, tên đăng nhập, địa chỉ email hoặc danh tính có tồn tại trong hệ thống hay không dựa trên phản hồi của ứng dụng. Một chức năng đăng nhập có thể trả thông báo khác nhau cho tài khoản không tồn tại và mật khẩu sai. Trang khôi phục mật khẩu có thể xác nhận email đã đăng ký. API tìm kiếm người dùng có thể để lộ mã định danh hoặc trạng thái tài khoản. Mỗi khác biệt như vậy đều có thể giúp người ngoài lập danh sách danh tính hợp lệ.

Thông tin tài khoản thường là bước đầu của nhiều đường tấn công. Kẻ xấu có thể dùng danh sách đã xác minh để nhắm mục tiêu phishing, credential stuffing, password spraying, lừa đảo hỗ trợ khách hàng hoặc khai thác quy trình khôi phục tài khoản. Trong môi trường nhiều tenant, việc biết một email thuộc tenant nào cũng có thể tiết lộ quan hệ khách hàng, nhân viên hoặc đối tác.

Trong bài học này, người học sẽ:

- Nhận diện user enumeration trên các điểm tiếp xúc của bề mặt danh tính.
- Phân biệt tín hiệu rò rỉ tài khoản với lỗi xác thực và hành vi tấn công khác.
- Kiểm thử có kiểm soát bằng tài khoản thử nghiệm, dữ liệu giả lập và phạm vi được duyệt.
- Đánh giá tác động theo độ nhạy cảm của danh tính, khả năng mở rộng và đường tấn công tiếp theo.
- Thiết kế phản hồi nhất quán, giới hạn lạm dụng và giám sát dấu hiệu dò tìm tài khoản.
- Ghi nhận bằng chứng, khắc phục và kiểm thử lại mà không gây gián đoạn người dùng thật.

## 1. User enumeration là gì?

User enumeration xảy ra khi một bên có thể phân biệt danh tính hợp lệ và không hợp lệ bằng một hoặc nhiều tín hiệu quan sát được. Tín hiệu có thể nằm trong nội dung trả về, mã HTTP, chuyển hướng, thời gian phản hồi, cookie, header, hành vi giới hạn tốc độ hoặc tác động phụ như email và SMS được gửi.

Ví dụ, một biểu mẫu đăng nhập có thể hiển thị “Không tìm thấy tài khoản” khi email chưa đăng ký và “Mật khẩu không đúng” khi email đã tồn tại. Ngay cả khi cả hai trường hợp đều trả mã HTTP 200, nội dung khác nhau vẫn đủ để xác nhận tài khoản.

Enumeration cũng có thể xảy ra ở những nơi không mang tên “đăng nhập”. Các quy trình đăng ký, mời thành viên, quên mật khẩu, khôi phục MFA, tra cứu hồ sơ, đồng bộ danh bạ, API quản trị hoặc đăng nhập liên kết đều có thể vô tình tiết lộ trạng thái danh tính.

| Khái niệm | Ý nghĩa | Điểm phân biệt |
|---|---|---|
| User enumeration | Xác định danh tính có tồn tại hay không | Không cần biết mật khẩu |
| Credential stuffing | Thử cặp tên đăng nhập/mật khẩu bị lộ từ nơi khác | Mục tiêu là xác thực bằng thông tin đã biết |
| Password spraying | Thử một số ít mật khẩu phổ biến trên nhiều tài khoản | Có thể dùng danh sách tài khoản đã enumeration |
| Brute force | Thử nhiều giá trị bí mật cho một tài khoản hoặc mục tiêu | Tập trung đoán thông tin xác thực |
| Account takeover | Chiếm quyền kiểm soát tài khoản | Có thể là hậu quả của nhiều bước, trong đó enumeration chỉ là bước hỗ trợ |

Enumeration không chứng minh rằng tài khoản đã bị xâm nhập. Tuy nhiên, một danh sách tài khoản chính xác có thể làm giảm chi phí của các cuộc tấn công tiếp theo và làm tăng khả năng nhắm mục tiêu.

## 2. Vì sao đây là vấn đề của bề mặt tấn công danh tính?

Bề mặt danh tính gồm mọi điểm mà hệ thống tiếp nhận, xác minh, khôi phục, quản lý hoặc công bố thông tin về người dùng và tài khoản dịch vụ. User enumeration xuất hiện khi một điểm trong bề mặt này tiết lộ nhiều thông tin hơn mức cần thiết cho chức năng.

Các loại danh tính thường gặp:

- Tài khoản khách hàng, nhân viên, quản trị viên và nhà cung cấp.
- Tài khoản theo tenant, tổ chức, nhóm hoặc workspace.
- Danh tính liên kết qua SSO, SAML, OpenID Connect hoặc OAuth.
- Tài khoản dịch vụ, workload identity và API client.
- Tài khoản đã khóa, tạm ngưng, chưa kích hoạt hoặc đang chờ xác minh.
- Tài khoản đã xóa nhưng còn tham chiếu trong hệ thống lưu trữ hoặc tích hợp.

Không phải mọi trạng thái tài khoản đều cần được công bố cho người gọi. Chẳng hạn, một hệ thống có thể cần thông báo chung rằng yêu cầu khôi phục đã được tiếp nhận, trong khi chỉ gửi email tới địa chỉ đã đăng ký. Người gửi không cần biết địa chỉ đó có tồn tại hay không để hoàn tất thao tác ban đầu.

Rủi ro tăng khi danh tính có quyền cao, gắn với dữ liệu nhạy cảm, dùng chung giữa nhiều dịch vụ hoặc được liên kết với quy trình hỗ trợ và khôi phục. Việc xác nhận một email quản trị tồn tại có thể giúp kẻ tấn công tập trung phishing vào nhóm có quyền cao.

## 3. Các điểm thường làm lộ sự tồn tại của tài khoản

| Điểm tiếp xúc | Dấu hiệu rò rỉ thường gặp | Điều cần xem xét |
|---|---|---|
| Đăng nhập | “Người dùng không tồn tại” khác “Mật khẩu sai” | Nội dung, status code, redirect, thời gian và cookie |
| Quên mật khẩu | Chỉ báo email đã đăng ký hoặc chưa đăng ký | Thông báo, thời gian xử lý, mã phản hồi và việc gửi thư |
| Đăng ký | Báo địa chỉ đã được sử dụng | Cách xử lý tài khoản trùng, địa chỉ đã xác minh và địa chỉ chờ xác minh |
| Mời thành viên | Cho biết email đã là thành viên của tổ chức khác | Trạng thái tồn tại trong tenant và khả năng phát hiện quan hệ tổ chức |
| Khôi phục MFA | Cho biết tài khoản có bật MFA hoặc loại yếu tố đang dùng | Thông báo, lựa chọn khôi phục và trạng thái thiết bị |
| Tra cứu hồ sơ | Trả về tên, avatar, mã người dùng hoặc trạng thái tài khoản | Quyền xem hồ sơ, khả năng tìm kiếm hàng loạt và phân tách tenant |
| API và GraphQL | Khác biệt giữa user ID hợp lệ và không hợp lệ | Mã lỗi, cấu trúc JSON, trường dữ liệu và quyền truy cập đối tượng |
| SSO/federation | Lỗi khác nhau theo danh tính có trong IdP | Error code, error description, redirect và thông tin tenant |
| Hỗ trợ khách hàng | Quy trình tra cứu xác nhận email hoặc số điện thoại | Kịch bản tổng đài, chat, ticket và xác minh người yêu cầu |
| Đồng bộ danh bạ | Cho biết liên hệ nào đang dùng dịch vụ | Quyền truy cập danh bạ, đồng bộ theo lô và phản hồi từng phần tử |
| Webhook/invitation | Phản hồi khác nhau theo người nhận | Trạng thái xử lý, callback và sự kiện phát sinh |

Một hệ thống có thể che thông tin ở trang đăng nhập nhưng vẫn để lộ trạng thái tài khoản qua API khôi phục hoặc trang mời thành viên. Vì vậy, đánh giá phải bao phủ các quy trình cùng sử dụng danh tính và cùng kho tài khoản.

## 4. Các loại tín hiệu enumeration

### 4.1. Nội dung và cấu trúc phản hồi

Những khác biệt dễ nhận thấy gồm câu thông báo, tiêu đề trang, mã lỗi ứng dụng, JSON field, độ dài nội dung, liên kết trợ giúp và tên bước tiếp theo. Chỉ thay câu chữ nhưng vẫn trả về một trường như `user_exists: true` thì vẫn rò rỉ.

Ví dụ về hai phản hồi không an toàn:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"error":"account_not_found"}
```

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_password"}
```

Người gọi có thể phân biệt trạng thái tài khoản mà không cần đoán mật khẩu. Với giao diện web, cùng vấn đề có thể xuất hiện qua thông báo, trạng thái nút, form hoặc đường dẫn được chuyển tới.

### 4.2. Mã trạng thái, redirect và header

Phản hồi có thể cùng nội dung nhìn thấy nhưng khác status code, redirect, `Location`, `Set-Cookie`, header tùy chỉnh hoặc cache behavior. Ví dụ, tài khoản có tồn tại được chuyển tới trang nhập MFA, còn tài khoản không tồn tại quay lại trang đăng nhập. Sự khác biệt trong redirect đã tiết lộ thông tin.

Khi kiểm tra, hãy xem toàn bộ chuỗi phản hồi và redirect, không chỉ nội dung cuối cùng trong trình duyệt. Kiểm tra cả response header, cookie và cache control. Thông tin danh tính không nên bị lưu trong cache công khai hoặc được chia sẻ giữa các phiên.

### 4.3. Thời gian phản hồi

Một hệ thống có thể trả cùng câu thông báo nhưng xử lý hai trường hợp theo hai đường mã khác nhau. Với tài khoản tồn tại, hệ thống có thể truy vấn kho dữ liệu, kiểm tra trạng thái, băm mật khẩu hoặc tạo phiên; với tài khoản không tồn tại, hệ thống trả về ngay. Chênh lệch thời gian lặp lại có thể trở thành tín hiệu.

Đo thời gian cần thận trọng vì mạng, tải hệ thống, cache và vị trí kiểm thử tạo nhiễu. Không kết luận từ một mẫu đơn lẻ. Trong môi trường thử nghiệm được phép, so sánh nhiều lần với số lượng nhỏ, cùng điều kiện và cùng đường mạng; dùng trung vị và phân bố thay vì chỉ so sánh một giá trị trung bình.

### 4.4. Tác động phụ và thông báo ngoài băng

Một yêu cầu có thể trả phản hồi giống nhau nhưng tạo tác động khác nhau. Ví dụ, email chỉ được gửi khi tài khoản tồn tại; một webhook chỉ phát sinh với người dùng hợp lệ; hoặc một bản ghi audit chỉ được tạo trong một nhánh xử lý. Người kiểm thử có thể quan sát tác động đó nếu có quyền truy cập vào hộp thư hoặc log thử nghiệm.

Trong môi trường thật, việc thử có thể gửi email/SMS tới người dùng không liên quan, gây nhầm lẫn hoặc làm lộ rằng họ có tài khoản. Hãy dùng hộp thư và số điện thoại thử nghiệm do tổ chức kiểm soát, tắt gửi ra ngoài khi có thể, và ghi rõ mọi tác động phụ được cho phép.

## 5. Mô hình đe dọa và tác động

Một đường tấn công điển hình có thể diễn ra như sau:

1. Kẻ tấn công thu thập một tập email hoặc tên đăng nhập từ nguồn công khai.
2. Một điểm đăng nhập hoặc khôi phục tiết lộ tài khoản nào đang tồn tại.
3. Danh sách được làm sạch, phân nhóm theo tổ chức, vai trò hoặc miền email.
4. Danh sách được sử dụng cho phishing, credential stuffing, password spraying hoặc lừa đảo hỗ trợ.
5. Nếu một tài khoản bị chiếm, quyền và quan hệ phụ thuộc của tài khoản có thể mở đường tới dữ liệu hoặc hệ thống khác.

Tác động của enumeration phụ thuộc vào chất lượng dữ liệu lộ ra và các bước tiếp theo có thể thực hiện. Các yếu tố cần đánh giá:

- Danh tính là tài khoản khách hàng, nhân viên, quản trị viên hay tài khoản dịch vụ.
- Thông tin bị tiết lộ chỉ là tồn tại hay còn bao gồm tenant, trạng thái, vai trò và phương thức MFA.
- Có thể dò tìm ở quy mô lớn hay bị giới hạn bởi xác thực, tốc độ và kiểm soát chống bot.
- Dữ liệu có thể liên kết với thông tin cá nhân, dữ liệu công khai hoặc thông tin từ vi phạm trước đó không.
- Tài khoản có quyền truy cập hệ thống quan trọng, dữ liệu nhạy cảm hoặc chức năng khôi phục tài khoản khác không.
- Kẻ tấn công có thể lặp lại hành vi qua nhiều IP, thiết bị, tenant hoặc API hay không.

| Mức tham khảo | Điều kiện điển hình | Ưu tiên xử lý |
|---|---|---|
| Nghiêm trọng | Có thể xác nhận hàng loạt tài khoản đặc quyền hoặc nhân viên; thông tin lộ hỗ trợ đường chiếm tài khoản trọng yếu; có dấu hiệu khai thác tiếp diễn | Xử lý khẩn, bảo vệ danh tính ưu tiên cao, điều tra hành vi tiếp theo và đánh giá tác động dữ liệu |
| Cao | Có thể enumeration quy mô lớn trên tài khoản khách hàng/nhân viên; tiết lộ tenant, trạng thái hoặc yếu tố khôi phục | Sửa luồng rò rỉ, giới hạn lạm dụng, rà soát danh tính bị nhắm mục tiêu và tăng giám sát |
| Trung bình | Có khác biệt phản hồi nhưng cần điều kiện hạn chế hoặc quyền truy cập nhất định | Khắc phục theo thời hạn, kiểm tra các endpoint tương tự và xác minh lại |
| Thấp | Tín hiệu chỉ xuất hiện trong môi trường hạn chế, dữ liệu thử nghiệm hoặc có thể quan sát bởi người đã được xác thực với quyền phù hợp | Ghi nhận, xác nhận thiết kế và theo dõi thay đổi |

Đây là khung tham khảo. Mức độ cuối cùng phải dựa trên chính sách phân loại rủi ro, phạm vi dữ liệu và khả năng khai thác thực tế của tổ chức.

## 6. Chuẩn bị kiểm thử an toàn

User enumeration là chủ đề cần kiểm thử có kiểm soát vì ngay cả một yêu cầu đăng nhập hoặc khôi phục cũng có thể tác động tới người dùng thật. Trước khi bắt đầu, xác nhận:

- Có phê duyệt kiểm thử và phạm vi endpoint, tenant, môi trường rõ ràng.
- Có ít nhất một tài khoản thử nghiệm hợp lệ và một định danh thử nghiệm chắc chắn không tồn tại.
- Cả hai định danh đều do nhóm kiểm thử kiểm soát; không sử dụng email hoặc số điện thoại của người thật không liên quan.
- Tài khoản thử nghiệm có trạng thái phù hợp, ví dụ active, locked hoặc pending, nếu cần kiểm tra từng trạng thái.
- Hộp thư/SMS nhận thông báo thuộc môi trường kiểm thử; mọi gửi ra ngoài được kiểm soát.
- Có giới hạn số lần thử, tốc độ, thời gian và đầu mối dừng khẩn cấp.
- Có cách ghi nhận response, header, thời gian và tác động phụ mà không lưu mật khẩu hoặc token thật.

Nên tạo ma trận định danh thử nghiệm gồm các trường hợp: tài khoản tồn tại và hoạt động; tài khoản không tồn tại; tài khoản chờ kích hoạt; tài khoản tạm khóa; tài khoản bị vô hiệu hóa; tài khoản thuộc tenant khác; và định danh có cách viết hoa/thường hoặc chuẩn hóa khác nhau nếu hệ thống hỗ trợ các trường hợp đó.

Không dùng danh sách email thật để thử hàng loạt. Không thử mật khẩu phổ biến hoặc mật khẩu bị rò rỉ để “xác nhận” tài khoản. Mục tiêu là kiểm tra khả năng phân biệt trạng thái qua phản hồi, không phải xác thực vào tài khoản của người khác.

## 7. Quy trình kiểm tra user enumeration

### Bước 1: Lập bản đồ điểm tiếp xúc

Liệt kê các luồng có nhận hoặc tra cứu định danh: đăng nhập, đăng ký, quên mật khẩu, mời thành viên, khôi phục MFA, tìm kiếm hồ sơ, API, SSO và hỗ trợ khách hàng. Với mỗi luồng, ghi URL/route, phương thức HTTP, trường định danh, yêu cầu xác thực, tenant context và nhóm người dùng được phép sử dụng.

### Bước 2: Chọn cặp định danh thử nghiệm

Chọn một định danh thử nghiệm tồn tại và một định danh thử nghiệm không tồn tại. Giữ nguyên các điều kiện khác: endpoint, phương thức, payload, header, session, tenant, thiết bị và thời điểm kiểm tra. Chỉ thay đổi trường định danh cần đánh giá.

### Bước 3: Thu thập phản hồi

Ghi lại status code, body, độ dài body, header, redirect, cookie, thời gian phản hồi và mọi thông báo ngoài băng. Nếu hệ thống có CAPTCHA hoặc rate limit, ghi trạng thái của chúng và không cố vượt qua. Không tiếp tục tăng số lượng yêu cầu khi đã có bằng chứng rõ hoặc xuất hiện tác động không mong muốn.

### Bước 4: So sánh có kiểm soát

So sánh phản hồi của hai định danh. Chuẩn hóa các giá trị biến đổi như request ID, timestamp, nonce và CSRF token trước khi so sánh nội dung. Xác định khác biệt có ý nghĩa về tài khoản, tenant, MFA, trạng thái kích hoạt hoặc quy trình tiếp theo.

### Bước 5: Kiểm tra tính lặp lại

Nếu chỉ có tín hiệu thời gian hoặc một khác biệt nhỏ, lặp lại một số lượng giới hạn trong điều kiện tương đương. Đánh giá độ ổn định của khác biệt và xem xét nhiễu từ cache, tải máy chủ, kết nối mạng hoặc cơ chế chống bot. Không tạo tải lớn để tăng độ tin cậy thống kê.

### Bước 6: Đánh giá phạm vi ảnh hưởng

Kiểm tra các luồng cùng dùng dịch vụ danh tính hoặc cùng API gateway. Xác định liệu một endpoint đã che thông tin nhưng endpoint khác vẫn để lộ. Chỉ mở rộng trong phạm vi được phê duyệt và sử dụng danh tính thử nghiệm tương ứng.

### Bước 7: Ghi nhận và bàn giao

Lưu request/response đã loại bỏ bí mật, bằng chứng thời gian, kết quả so sánh, điều kiện kiểm thử và đề xuất khắc phục. Gắn mức độ tin cậy và phân biệt rõ quan sát trực tiếp với suy luận về khả năng khai thác.

## 8. Kiểm tra các kênh cụ thể

### 8.1. Đăng nhập

Kiểm tra cách ứng dụng phản hồi khi gửi cùng một yêu cầu đăng nhập với định danh thử nghiệm hợp lệ và không hợp lệ. Có thể dùng cùng một mật khẩu giả không có khả năng đăng nhập cho cả hai trường hợp. Không cần thử mật khẩu thật.

Quan sát:

- Thông báo có khác nhau giữa “không tìm thấy tài khoản” và “mật khẩu sai” không?
- Status code, redirect, header hoặc cookie có khác nhau không?
- Tài khoản tồn tại có chuyển sang bước MFA hoặc bước xác minh khác không?
- Thời gian phản hồi có khác biệt ổn định sau khi tính đến nhiễu không?
- Rate limit có áp dụng đồng nhất theo chính sách cho các trường hợp không?

Thiết kế an toàn thường trả thông báo chung như “Thông tin đăng nhập không hợp lệ”. Bên trong, hệ thống vẫn ghi nhận nguyên nhân cụ thể vào log bảo mật có kiểm soát để hỗ trợ điều tra.

### 8.2. Quên mật khẩu và khôi phục tài khoản

Đây là điểm rò rỉ phổ biến vì dịch vụ cần quyết định có gửi liên kết hoặc mã khôi phục hay không. Phản hồi công khai nên xác nhận yêu cầu đã được tiếp nhận mà không tiết lộ người nhận có tài khoản hay không.

Ví dụ thông báo phù hợp: “Nếu địa chỉ này liên kết với tài khoản, hướng dẫn khôi phục sẽ được gửi theo phương thức đã đăng ký.” Câu trả lời cần nhất quán với cả định danh tồn tại, không tồn tại, bị khóa hoặc chưa kích hoạt, trừ khi có yêu cầu nghiệp vụ và đánh giá quyền riêng tư cho phép thông báo khác.

Kiểm tra thêm:

- Có khác biệt trong status code, nội dung, redirect hoặc response time không?
- Mã phản hồi có chứa `user_id`, trạng thái hoặc lý do không gửi thư không?
- Người gọi có thể suy ra tài khoản qua việc có/không có email hoặc SMS hay không?
- Endpoint kiểm tra mã khôi phục có tiết lộ trạng thái tài khoản trước khi xác minh người dùng không?
- Liên kết khôi phục có hết hạn, dùng một lần và gắn với đúng tài khoản không?

### 8.3. Đăng ký và mời thành viên

Biểu mẫu đăng ký có thể tiết lộ email đã tồn tại. Luồng mời thành viên có thể tiết lộ một địa chỉ đã thuộc tenant hoặc một tổ chức khác. Cần kiểm tra phản hồi cho địa chỉ mới, địa chỉ đã đăng ký, địa chỉ đang chờ xác minh và địa chỉ đã được mời.

Một thiết kế có thể trả thông báo chung “Nếu có thể gửi lời mời, người nhận sẽ nhận được hướng dẫn”. Sau đó hệ thống xử lý trùng lặp và quyền tenant ở phía máy chủ, đồng thời cung cấp đường đi an toàn để người dùng đăng nhập hoặc yêu cầu hỗ trợ khi phù hợp.

Không được làm suy yếu quy tắc duy nhất của tài khoản, quyền sở hữu email hoặc kiểm tra tenant chỉ để tạo phản hồi chung. Phản hồi trung lập cần đi cùng xử lý nghiệp vụ chính xác ở phía máy chủ.

### 8.4. MFA và khôi phục yếu tố xác thực

Luồng khôi phục có thể tiết lộ tài khoản có bật MFA, dùng SMS hay ứng dụng xác thực, có số điện thoại đã đăng ký hoặc có khóa bảo mật hay không. Thông tin này có thể giúp kẻ tấn công chọn phương pháp lừa đảo phù hợp.

Trước khi xác minh danh tính, giao diện nên hạn chế thông tin về yếu tố đã đăng ký. Sau khi người dùng chứng minh quyền kiểm soát tài khoản theo quy trình, hệ thống có thể hiển thị lựa chọn khôi phục đã che một phần và phù hợp với chính sách. Mọi thay đổi MFA cần có xác minh bổ sung, thông báo bảo mật và log kiểm toán.

### 8.5. API, GraphQL và tra cứu hồ sơ

API có thể tiết lộ sự tồn tại của người dùng qua mã lỗi, trường JSON hoặc thời gian xử lý. Ví dụ, `GET /users/{id}` có thể trả 404 cho ID không tồn tại nhưng 403 cho ID tồn tại mà người gọi không có quyền. Điều này tạo ra một oracle để dò ID.

Hãy đánh giá:

- API có cần công bố sự khác biệt giữa không tồn tại và không được phép hay không.
- Có kiểm tra quyền ở cấp đối tượng, tenant và trường dữ liệu không.
- Endpoint tìm kiếm có giới hạn kết quả, phân trang, tốc độ và trường được trả về không.
- GraphQL có thể dùng truy vấn hoặc lỗi để xác nhận user, membership hay email không.
- API có phản hồi đồng nhất khi đối tượng nằm ngoài tenant không.

Thông báo lỗi nên cung cấp đủ thông tin cho người dùng hợp lệ nhưng không tạo khả năng tra cứu tài khoản cho người không có quyền. Với endpoint quản trị, có thể hiển thị trạng thái chi tiết cho người đã được xác thực và được cấp quyền phù hợp.

### 8.6. SSO, federation và tenant discovery

Trang chọn nhà cung cấp danh tính, tenant discovery và endpoint federation có thể tiết lộ tổ chức hoặc domain email đang dùng dịch vụ. Các lỗi OIDC/SAML hoặc thông báo từ IdP cũng có thể xác nhận một danh tính đã được provision.

Kiểm tra các trường `error`, `error_description`, redirect URI, login hint và thông tin tenant trong phản hồi. Tránh đưa lý do nội bộ hoặc trạng thái provisioning nhạy cảm vào thông báo dành cho người chưa xác thực. Luồng SSO phải giữ nguyên xác minh issuer, audience, chữ ký, state, nonce và chính sách liên kết tài khoản; xử lý enumeration không được làm suy yếu các kiểm tra giao thức.

### 8.7. Hỗ trợ khách hàng và kênh ngoài ứng dụng

Nhân viên hỗ trợ có thể vô tình xác nhận tài khoản qua email, số điện thoại, ticket, chat hoặc câu hỏi “địa chỉ này có đăng ký không?”. Cần có kịch bản hỗ trợ thống nhất, xác minh danh tính người yêu cầu trước khi tiết lộ trạng thái và giới hạn thông tin hiển thị theo vai trò.

Đánh giá cả tài liệu nội bộ, công cụ CRM và quyền tìm kiếm của nhân viên. Log truy cập hồ sơ cần cho phép truy vết việc tra cứu bất thường. Không hiển thị danh sách người dùng hoặc kết quả tìm kiếm rộng cho vai trò chỉ cần xử lý một trường hợp hỗ trợ.

## 9. Thiết kế phản hồi chống enumeration

Mục tiêu là giảm thông tin mà người gọi không có quyền có thể suy ra, trong khi vẫn giữ trải nghiệm hợp lý và hỗ trợ vận hành.

### 9.1. Phản hồi công khai nhất quán

Với các trạng thái tài khoản không cần tiết lộ, dùng cùng kiểu thông báo, cấu trúc body, status code và luồng điều hướng. Không để một nhánh trả `404`, nhánh khác trả `200` hoặc một trường JSON chỉ xuất hiện khi tài khoản tồn tại.

Nhất quán không chỉ là thay câu chữ. Cần xem xét cả header, cookie, redirect, kích thước phản hồi, metadata, cache và các thông báo ngoài băng.

### 9.2. Xử lý thời gian cẩn thận

Thiết kế đường xử lý có chi phí tương đương cho trường hợp có và không có tài khoản. Ví dụ, có thể thực hiện thao tác băm giả với cấu hình tương đương khi tài khoản không tồn tại, hoặc đưa yêu cầu vào một quy trình xử lý bất đồng bộ có phản hồi ban đầu thống nhất.

Không dựa hoàn toàn vào việc thêm độ trễ cố định. Độ trễ có thể bị đo trung bình, làm giảm hiệu năng hoặc bị vượt qua bởi số mẫu đủ lớn. Cần kiểm tra khác biệt từ toàn bộ đường xử lý, bao gồm cache, truy vấn cơ sở dữ liệu và dịch vụ bên ngoài.

### 9.3. Tách phản hồi công khai khỏi chi tiết nội bộ

Phản hồi cho người gọi nên trung lập; log nội bộ có thể ghi nguyên nhân cụ thể như `unknown_principal`, `invalid_secret`, `account_locked` hoặc `mfa_required`. Log cần có quyền truy cập hạn chế, thời gian lưu phù hợp và không ghi mật khẩu, token hoặc mã khôi phục.

Không trả các mã lỗi nội bộ hoặc thông báo từ thư viện xác thực trực tiếp cho người dùng. Ánh xạ lỗi qua lớp ứng dụng để kiểm soát thông tin công bố.

### 9.4. Giữ an toàn cho quy trình khôi phục

Thông báo chung không được làm mất khả năng khôi phục của người dùng hợp lệ. Cung cấp hướng dẫn rõ ràng về thời gian chờ, kiểm tra thư rác, phương thức hỗ trợ và cách xác minh danh tính khi không còn truy cập email. Bảo vệ quy trình hỗ trợ bằng xác minh bổ sung để tránh biến tổng đài thành kênh enumeration hoặc account takeover.

## 10. Giới hạn lạm dụng và bảo vệ dịch vụ

Rate limiting là một lớp giảm thiểu quan trọng nhưng cần thiết kế nhiều chiều. Chỉ giới hạn theo IP có thể không đủ khi lưu lượng đến từ nhiều địa chỉ; chỉ giới hạn theo tài khoản có thể bị lợi dụng để khóa tài khoản của nạn nhân.

Các tín hiệu có thể dùng để áp dụng kiểm soát thích hợp:

- Số yêu cầu theo IP, subnet, thiết bị, session, tenant và endpoint.
- Số định danh duy nhất được thử trong một cửa sổ thời gian.
- Tỷ lệ định danh không tồn tại hoặc yêu cầu khôi phục bất thường.
- Hành vi phân tán: nhiều nguồn cùng thử một tập tài khoản hoặc một nguồn thử nhiều tenant.
- Tốc độ tạo tài khoản, gửi lời mời, yêu cầu email/SMS hoặc tra cứu hồ sơ.
- Dấu hiệu tự động hóa và mức rủi ro của thiết bị hoặc phiên.

Biện pháp có thể gồm quota, throttling tăng dần, CAPTCHA thích ứng, xác minh bổ sung, giới hạn kết quả tìm kiếm, phát hiện bot và chặn tạm thời theo rủi ro. CAPTCHA không nên là kiểm soát duy nhất vì có thể ảnh hưởng khả năng tiếp cận và không ngăn được mọi hình thức tự động hóa.

Tránh dùng khóa tài khoản ngay sau một số lần đăng nhập sai làm biện pháp duy nhất. Kẻ tấn công có thể cố tình khóa tài khoản của người khác. Có thể áp dụng giới hạn thử theo nhiều chiều, backoff, xác minh tăng cường và thông báo cho chủ tài khoản khi phát hiện rủi ro.

## 11. Giám sát và phát hiện hành vi enumeration

Giám sát nên tập trung vào hành vi và mối tương quan giữa các endpoint. Một yêu cầu đơn lẻ tới trang đăng nhập thường không đủ để kết luận. Một chuỗi hoạt động thử nhiều định danh khác nhau, sau đó chuyển sang khôi phục mật khẩu hoặc SSO, có thể đáng chú ý hơn.

Các dấu hiệu nên theo dõi:

- Một nguồn gửi yêu cầu với nhiều username/email khác nhau trong thời gian ngắn.
- Nhiều nguồn phân tán cùng thử một nhóm định danh.
- Tỷ lệ cao giữa tài khoản không tồn tại và tổng yêu cầu.
- Nhiều lần gọi login, registration, password reset hoặc MFA recovery theo một chuỗi có hệ thống.
- Số lượng email/SMS được yêu cầu bất thường hoặc tăng nhanh theo tenant.
- Truy vấn API tìm kiếm người dùng hoặc profile với ID tăng tuần tự.
- Thay đổi đột ngột về user-agent, thiết bị, ASN hoặc vị trí mạng so với hành vi bình thường.
- Nhiều lỗi xác thực trước một lần đăng nhập thành công hoặc một yêu cầu đổi yếu tố MFA.

Log bảo mật nên lưu endpoint, thời gian, kết quả tổng quát, nguồn yêu cầu, request ID và tín hiệu rủi ro. Không lưu mật khẩu, bearer token, mã OTP, recovery code hoặc nội dung bí mật. Với username/email, áp dụng masking, hashing có kiểm soát hoặc tokenization theo nhu cầu điều tra và chính sách lưu giữ.

Phân tích theo tenant và loại tài khoản giúp tránh nhầm lẫn giữa hoạt động hỗ trợ hợp lệ với enumeration. Cảnh báo cần có ngưỡng, ngữ cảnh và bước xác minh để giảm false positive.

## 12. Ví dụ thiết kế API phản hồi trung lập

Một endpoint khôi phục có thể nhận địa chỉ email. Thiết kế không an toàn trả trạng thái tài khoản trực tiếp:

```json
{
  "status": "account_not_found",
  "message": "Email chưa được đăng ký"
}
```

Phản hồi trung lập có thể có dạng:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "Nếu địa chỉ này liên kết với tài khoản, hướng dẫn sẽ được gửi theo phương thức đã đăng ký."
}
```

Phía máy chủ xử lý theo quy trình riêng:

```text
receive recovery request
validate request shape and abuse limits
enqueue recovery task
return the same public response

worker:
    locate account using canonical identity rules
    if account is eligible:
        create single-use, short-lived recovery token
        deliver through the verified channel
    record a protected audit event
```

Đây là mô hình minh họa, không phải mã triển khai hoàn chỉnh. Hệ thống thực tế cần chống gửi trùng, bảo vệ hàng đợi, giới hạn tốc độ, bảo vệ token, kiểm soát lỗi nhà cung cấp và bảo đảm không tạo side channel qua thời gian xử lý hoặc trạng thái tác vụ.

## 13. Chuẩn hóa định danh và tránh khác biệt ngoài ý muốn

Email, username và số điện thoại có thể có quy tắc chuẩn hóa khác nhau. Nếu endpoint đăng nhập coi email không phân biệt chữ hoa/thường nhưng endpoint khôi phục lại phân biệt, người dùng có thể nhận kết quả khác nhau và tạo tín hiệu enumeration.

Các khía cạnh cần xem xét:

- Quy tắc chữ hoa/thường và chuẩn hóa Unicode.
- Khoảng trắng ở đầu/cuối, ký tự không hợp lệ và cách xử lý dấu phân cách.
- Domain email quốc tế hóa và chuyển đổi IDN.
- Quy tắc alias email do nhà cung cấp hỗ trợ; không tự suy luận rằng mọi dấu `+` hoặc dấu chấm đều tương đương.
- Chuẩn hóa số điện thoại theo mã quốc gia và định dạng E.164.
- Tên đăng nhập cũ, bí danh và danh tính liên kết.
- Trạng thái tài khoản trùng, hợp nhất hoặc chuyển tenant.

Quy tắc canonicalization phải nhất quán giữa đăng ký, đăng nhập, khôi phục, provisioning và API. Không tự ý thay đổi cách chuẩn hóa đang dùng trong sản xuất vì có thể làm hai tài khoản khác nhau bị nhập làm một hoặc khiến người dùng mất quyền truy cập. Thay đổi cần được thiết kế, di trú và kiểm thử theo quy trình quản lý thay đổi.

## 14. Tình huống thực hành: endpoint khôi phục tiết lộ email

Một ứng dụng SaaS cung cấp trang “Quên mật khẩu”. Nhóm kiểm thử được giao hai địa chỉ thử nghiệm: một email thuộc tài khoản lab đang hoạt động và một email giả lập chưa được đăng ký. Phạm vi cho phép kiểm tra giao diện và API trong môi trường staging; mọi email được chuyển vào mail sink của nhóm.

### Bước 1: Ghi nhận phản hồi ban đầu

Với email đã đăng ký, endpoint trả HTTP 200 và thông báo “Hướng dẫn đã được gửi”. Với email không tồn tại, endpoint trả HTTP 404 và thông báo “Không tìm thấy tài khoản”. Phần body còn chứa hai mã lỗi khác nhau. Đây là bằng chứng trực tiếp về user enumeration.

### Bước 2: Xem xét tác động phụ

Mail sink nhận thư chỉ với địa chỉ đã đăng ký. Nhóm ghi nhận tác động này trong phạm vi staging. Họ không thử địa chỉ của nhân viên hoặc khách hàng thật. Nhóm cũng kiểm tra header và thời gian phản hồi; chênh lệch thời gian không ổn định nên không được dùng làm bằng chứng chính.

### Bước 3: Xác định phạm vi liên quan

Nhóm rà soát các endpoint login, registration và MFA recovery trong cùng ứng dụng. Login đã dùng thông báo chung, nhưng registration trả “Email đã được sử dụng”. MFA recovery cũng trả loại yếu tố đang bật trước khi người dùng chứng minh quyền kiểm soát tài khoản. Nhóm ghi nhận ba điểm cần xử lý, phân biệt mức độ tác động và chủ sở hữu.

### Bước 4: Khắc phục

Nhóm phát triển chuẩn hóa phản hồi công khai của recovery thành HTTP 202 với cùng cấu trúc body và `Cache-Control: no-store`. Công việc gửi thư được chuyển sang worker bất đồng bộ. Registration hiển thị hướng dẫn trung lập và cung cấp liên kết đăng nhập/khôi phục. MFA recovery chỉ hiển thị lựa chọn đã che sau khi người dùng hoàn tất bước xác minh phù hợp.

Nhóm bổ sung rate limit theo IP, session và tenant, đồng thời phát hiện yêu cầu gửi tới nhiều định danh khác nhau. Họ bảo đảm giới hạn không khóa tài khoản nạn nhân chỉ vì người khác gửi yêu cầu khôi phục.

### Bước 5: Kiểm thử lại

Nhóm dùng cùng cặp định danh thử nghiệm, cùng endpoint và điều kiện. Status code, body, header và luồng điều hướng công khai đã nhất quán. Mail sink chỉ nhận thư với tài khoản hợp lệ; người gọi vẫn nhận phản hồi giống nhau. Log nội bộ ghi kết quả xử lý chi tiết mà không chứa token hoặc mã khôi phục.

Kết quả được ghi là đã khắc phục cho các kịch bản thử nghiệm. Nhóm vẫn theo dõi cảnh báo trong staging và lên lịch kiểm tra lại sau khi phát hành.

## 15. Đánh giá bằng chứng và viết phát hiện

Một phát hiện tốt cần cho người đọc biết điều gì được quan sát, điều gì có thể suy ra và điều gì chưa được xác nhận. Hồ sơ nên có:

- Tên ứng dụng, môi trường, tenant và endpoint.
- Phiên bản hoặc build được kiểm tra, thời gian và múi giờ.
- Quy tắc thực hiện và tài khoản thử nghiệm đã dùng.
- Hai định danh thử nghiệm với dữ liệu giả lập hoặc đã được kiểm soát.
- Request/response đã che bí mật, status code, body, header và redirect.
- Kết quả đo thời gian cùng điều kiện và số mẫu nếu thời gian là tín hiệu.
- Tác động phụ như email/SMS hoặc event đã được kiểm soát.
- Bước tái hiện tối thiểu và kết quả lặp lại.
- Tác động, điều kiện khai thác, giới hạn và mức độ tin cậy.
- Đề xuất khắc phục và tiêu chí kiểm thử lại.

Không đưa địa chỉ email thật, mã OTP, recovery token, cookie phiên hoặc dữ liệu cá nhân vào báo cáo không được bảo vệ. Dùng bí danh thử nghiệm và che định danh trong ảnh chụp hoặc log chia sẻ.

Ví dụ mô tả phát hiện:

> Endpoint khôi phục mật khẩu tại môi trường staging trả HTTP 200 với `account_exists` cho định danh đã đăng ký và HTTP 404 với `account_not_found` cho định danh thử nghiệm không tồn tại. Hai phản hồi có thể phân biệt trực tiếp trạng thái tài khoản. Kiểm thử sử dụng hai địa chỉ do nhóm kiểm thử kiểm soát; không gửi yêu cầu tới người dùng thật. Đề xuất trả phản hồi công khai nhất quán, xử lý gửi thư bất đồng bộ và giám sát yêu cầu khôi phục bất thường.

## 16. Khắc phục và kiểm thử lại

Khắc phục cần bao phủ nguyên nhân chung và tất cả điểm tiếp xúc bị ảnh hưởng. Nếu login đã được sửa nhưng registration hoặc API vẫn tiết lộ trạng thái, rủi ro vẫn còn.

Kế hoạch xử lý có thể gồm:

1. Chuẩn hóa phản hồi công khai cho login, registration, recovery, invitation và MFA recovery.
2. Loại bỏ trường dữ liệu, error code, redirect hoặc header tiết lộ trạng thái tài khoản.
3. Làm cho đường xử lý có chi phí tương đương và kiểm tra timing side channel.
4. Chuyển các tác động gửi thư hoặc SMS sang xử lý bất đồng bộ, có quota và chống gửi trùng.
5. Áp dụng rate limit đa chiều và cơ chế phát hiện hành vi phân tán.
6. Rà soát API, GraphQL, SSO, tenant discovery, CRM và công cụ hỗ trợ.
7. Chuẩn hóa định danh nhất quán giữa các luồng, có kế hoạch di trú an toàn.
8. Cập nhật log, cảnh báo, runbook và hướng dẫn hỗ trợ khách hàng.

Kiểm thử lại cần dùng cùng cặp định danh và thêm các trạng thái thử nghiệm có liên quan. Xác minh nội dung, status code, header, redirect, cookie, response time và tác động ngoài băng. Kiểm tra cả người dùng chưa xác thực và người dùng đã xác thực với các vai trò khác nhau. Xác nhận rằng người dùng hợp lệ vẫn có thể đăng nhập và khôi phục tài khoản.

## 17. Chỉ số theo dõi

Các chỉ số có thể giúp đánh giá chất lượng kiểm soát:

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Tỷ lệ endpoint có phản hồi trung lập | Mức bao phủ của kiểm soát chống enumeration | Theo dõi theo luồng danh tính và ứng dụng |
| Số endpoint còn phân biệt trạng thái | Phạm vi tồn đọng cần khắc phục | Phân loại theo độ nhạy cảm và khả năng khai thác |
| Tỷ lệ yêu cầu định danh không tồn tại | Tín hiệu bất thường hoặc thay đổi hành vi | Phân tích theo IP, tenant, endpoint và thời gian |
| Số định danh duy nhất trên mỗi nguồn | Phát hiện dò nhiều tài khoản | Kết hợp với tần suất và loại endpoint |
| Tỷ lệ yêu cầu recovery bất thường | Phát hiện lạm dụng luồng khôi phục | Theo dõi email/SMS, tenant và thiết bị |
| Thời gian phát hiện và xử lý | Hiệu quả giám sát và ứng phó | Đối chiếu với SLA nội bộ |
| Tỷ lệ false positive của cảnh báo | Chất lượng phát hiện | Điều chỉnh ngưỡng và ngữ cảnh |

Không dùng một ngưỡng duy nhất cho mọi tenant và mọi loại tài khoản. Cần hiểu hành vi bình thường, mùa vụ, chiến dịch onboarding và quy trình hỗ trợ trước khi kết luận có tấn công.

## 18. Sai lầm thường gặp

- **Chỉ đổi câu thông báo:** status code, header, redirect hoặc JSON field vẫn có thể tiết lộ tài khoản. Hãy so sánh toàn bộ phản hồi.
- **Bỏ qua timing side channel:** hai câu trả lời giống nhau vẫn có thể khác thời gian ổn định. Hãy kiểm tra đường xử lý và dữ liệu đo có kiểm soát.
- **Chỉ kiểm tra trang đăng nhập:** recovery, registration, MFA, API, SSO và hỗ trợ có thể tạo oracle khác. Hãy lập bản đồ toàn bộ luồng danh tính.
- **Gửi thử tới email thật:** có thể làm phiền người dùng hoặc tiết lộ thông tin của họ. Hãy dùng dữ liệu thử nghiệm và mail sink.
- **Khóa tài khoản để chống dò tìm:** có thể bị lợi dụng gây từ chối dịch vụ cho nạn nhân. Hãy giới hạn theo nhiều chiều và tăng cường xác minh theo rủi ro.
- **Ghi log quá nhiều:** log chứa email, token hoặc mã khôi phục trở thành nguồn rò rỉ mới. Hãy giảm thiểu, che và giới hạn quyền truy cập.
- **Làm phản hồi chung nhưng bỏ quên UX:** người dùng hợp lệ không biết cách khôi phục. Hãy cung cấp hướng dẫn an toàn và hỗ trợ xác minh danh tính.
- **Không xem xét tenant:** phản hồi có thể tiết lộ người dùng thuộc tổ chức nào. Hãy kiểm tra quyền và thông tin membership.
- **Sửa một endpoint rồi dừng:** các luồng khác có thể dùng cùng kho danh tính nhưng có cách phản hồi khác. Hãy kiểm thử lại toàn bộ điểm tiếp xúc.
- **Coi enumeration là bằng chứng account takeover:** phát hiện chỉ xác nhận rò rỉ trạng thái. Hãy tách dữ kiện khỏi giả thuyết về xâm nhập tiếp theo.

## 19. Checklist kiểm tra và phòng vệ

### Phạm vi và chuẩn bị

- [ ] Có phê duyệt và phạm vi endpoint, tenant, môi trường rõ ràng.
- [ ] Có tài khoản thử nghiệm tồn tại và định danh thử nghiệm không tồn tại.
- [ ] Dữ liệu thử nghiệm do nhóm kiểm soát; email/SMS đi vào môi trường nhận thử.
- [ ] Có giới hạn số lần thử, tốc độ, thời gian và quy trình dừng.

### Kiểm tra

- [ ] Đã lập bản đồ login, registration, recovery, MFA, invitation, API, SSO và hỗ trợ.
- [ ] Đã so sánh body, status code, header, redirect, cookie và response time.
- [ ] Đã kiểm tra tác động phụ và thông báo ngoài băng trong môi trường thử nghiệm.
- [ ] Đã xem xét khác biệt theo tenant, trạng thái tài khoản và chuẩn hóa định danh.
- [ ] Đã tách bằng chứng trực tiếp khỏi giả thuyết về tấn công tiếp theo.

### Khắc phục và vận hành

- [ ] Phản hồi công khai nhất quán ở tất cả luồng liên quan.
- [ ] Chi tiết lỗi được giữ trong log nội bộ có kiểm soát.
- [ ] Timing và side channel đã được đánh giá.
- [ ] Rate limit đa chiều và chống lạm dụng được cấu hình phù hợp.
- [ ] Quy trình hỗ trợ, khôi phục và MFA không tiết lộ thông tin trước xác minh.
- [ ] Log không chứa mật khẩu, token, OTP hoặc recovery code.
- [ ] Kiểm thử lại với cùng cặp định danh và các trạng thái liên quan đã PASS.
- [ ] Có chủ sở hữu, thời hạn và chỉ số theo dõi cho rủi ro còn lại.

## 20. Kết luận

User enumeration là rò rỉ thông tin danh tính qua những khác biệt nhỏ trong phản hồi của ứng dụng. Đánh giá đầy đủ cần xem toàn bộ bề mặt danh tính: đăng nhập, đăng ký, khôi phục, MFA, lời mời, API, SSO và hỗ trợ khách hàng. Kiểm thử bằng định danh thử nghiệm được kiểm soát, so sánh cả nội dung lẫn tín hiệu phụ, sau đó khắc phục bằng phản hồi nhất quán, xử lý an toàn, giới hạn lạm dụng và giám sát phù hợp. Khi triển khai, cần bảo đảm người dùng hợp lệ vẫn có thể sử dụng và khôi phục tài khoản mà không để lộ trạng thái cho người không có quyền.
