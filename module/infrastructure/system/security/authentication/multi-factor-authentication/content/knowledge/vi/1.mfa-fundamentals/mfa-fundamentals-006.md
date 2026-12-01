# Vì sao mật khẩu bị lộ, bị dùng lại và bị dò khiến cần có MFA

> **Chương:** Nền tảng xác thực đa yếu tố  
> **Phạm vi:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — hiểu bản chất xác thực đa yếu tố (Multi-Factor Authentication, MFA) và các yếu tố liên quan. Đây là kiến thức **bảo mật chung** áp dụng cho tài khoản cá nhân, dịch vụ trực tuyến, hệ thống doanh nghiệp và hoạt động số; **không gắn với một ngôn ngữ lập trình hay nền tảng công nghệ cụ thể**.

## 1. Vấn đề cốt lõi: một mật khẩu đúng chưa chứng minh đúng người

Hãy xét tình huống: An dùng một địa chỉ email để đăng nhập vào cửa hàng trực tuyến, diễn đàn và ứng dụng làm việc. Mật khẩu ở ba nơi giống nhau. Một diễn đàn bị xâm nhập; dữ liệu xác thực bị lấy cắp. Sau một thời gian, kẻ tấn công biết được cặp email–mật khẩu của An và thử đăng nhập vào ứng dụng làm việc.

Ở hệ thống **chỉ có mật khẩu**, nếu cặp thông tin ấy còn hợp lệ và không có kiểm soát khác chặn lại, kẻ tấn công có thể đăng nhập dù **không phải An**. Máy chủ chỉ xác minh rằng người gửi biết một bí mật; nó không biết bí mật đó đã bị lộ hoặc đang bị người khác sử dụng.

Nếu hệ thống yêu cầu thêm một yếu tố xác thực **độc lập**, ví dụ sử dụng khóa bảo mật hoặc passkey gắn với người dùng, việc biết mật khẩu **không còn đủ** để hoàn tất lần đăng nhập. Đây là động lực quan trọng của MFA.

Tuy nhiên, MFA không phải lá chắn tuyệt đối: loại MFA được chọn, cách đăng ký/khôi phục, cách quản lý phiên và hành vi người dùng sẽ quyết định mức độ bảo vệ thực tế.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích các con đường mật khẩu bị lộ mà không nhất thiết do chủ tài khoản cố tình tiết lộ.
2. Phân biệt **lộ mật khẩu**, **dùng lại mật khẩu**, **đoán/dò mật khẩu**, **credential stuffing** và **password spraying**.
3. Hiểu vì sao một yếu tố “người dùng biết” không còn đủ khi kẻ tấn công cũng biết nó.
4. Phân biệt những loại yếu tố xác thực và nhận diện tình huống nhiều bước nhưng **không thực sự đa yếu tố**.
5. Nêu tác dụng của MFA đối với mật khẩu bị lộ và giới hạn của từng phương thức.
6. Giải thích vì sao khóa bảo mật/passkey chuẩn FIDO2/WebAuthn có khả năng chống phishing tốt hơn OTP nhập tay.
7. Đề xuất biện pháp bảo vệ nhiều lớp: mật khẩu riêng biệt, trình quản lý mật khẩu, rate limiting, MFA, quản lý phiên và khôi phục tài khoản an toàn.
8. Phân tích tình huống bị tấn công và lập quy trình xử lý khi nghi ngờ thông tin đăng nhập bị lộ.

## 2. Những khái niệm phải tách biệt

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Định danh (identification)** | Người dùng tự khai mình là ai? | Nhập email/tên tài khoản |
| **Xác thực (authentication)** | Có bằng chứng đủ tin cậy rằng họ là chủ thể đã khai không? | Mật khẩu, authenticator, passkey |
| **Phân quyền (authorization)** | Sau khi xác thực, chủ thể được làm gì? | Chỉ được xem hồ sơ, không được đổi quyền quản trị |
| **Phiên đăng nhập (session)** | Sau lần xác thực, hệ thống ghi nhớ truy cập bằng cách nào? | Session cookie/token có thời hạn |
| **Yếu tố xác thực (factor)** | Bằng chứng thuộc nhóm nào? | Biết, sở hữu, đặc điểm sinh trắc |
| **MFA** | Có phối hợp ít nhất hai **loại yếu tố khác nhau** không? | Mật khẩu + OTP từ ứng dụng xác thực |

Một tài khoản có thể có **mật khẩu rất mạnh** nhưng vẫn bị xâm nhập nếu mật khẩu bị đánh cắp. Một tài khoản có **MFA** nhưng vẫn chịu rủi ro nếu quy trình khôi phục cho phép vượt qua yếu tố thứ hai quá dễ, hoặc kẻ tấn công đã chiếm được phiên đăng nhập hợp lệ.

### 2.1. Đâu là bằng chứng, đâu chỉ là thông tin nhận dạng?

Email, username, mã nhân viên và số điện thoại thường là **định danh**, không phải bí mật có thể bảo vệ tài khoản. Không nên coi việc biết địa chỉ email của người dùng là một yếu tố xác thực.

Câu hỏi bảo mật kiểu “Tên trường tiểu học của bạn là gì?” cũng chỉ là dạng **thông tin người dùng biết**; nhiều câu trả lời có thể đoán hoặc tìm qua mạng xã hội. Nó không trở thành yếu tố sở hữu hoặc sinh trắc chỉ vì được hỏi ở bước thứ hai.

### 2.2. “Hai bước” chưa chắc là “hai yếu tố”

- Nhập **mật khẩu + PIN khác**: cả hai đều thuộc nhóm *thứ người dùng biết*; không phải MFA thực sự chỉ vì có hai ô nhập.
- Nhập **mật khẩu rồi trả lời câu hỏi bảo mật**: vẫn là hai bí mật thuộc cùng nhóm.
- Nhập **mật khẩu + mã TOTP từ một ứng dụng xác thực riêng**: thường là hai loại yếu tố khác nhau, nếu hệ thống triển khai và bảo vệ authenticator phù hợp.
- Sử dụng **khóa bảo mật FIDO2 với thao tác chạm/PIN hoặc xác minh sinh trắc cục bộ**: có thể là authenticator đa yếu tố theo cách thiết kế; không nhất thiết phải hiện hai trang nhập liệu.
- **Passkey** có thể cho trải nghiệm không cần mật khẩu nhưng vẫn cung cấp cơ chế xác thực mạnh bằng khóa mật mã và xác minh người dùng tại thiết bị.

Đếm số màn hình hoặc số mã đã nhập **không phải** cách xác định MFA. Cần xét **loại bằng chứng và tính độc lập** của chúng.

## 3. Con đường thứ nhất: mật khẩu bị lộ

Mật khẩu là bí mật dạng **có thể sao chép**. Khi nó đã xuất hiện ở nơi không được phép, người khác có thể nhập chính chuỗi ấy tại hệ thống đăng nhập mà không cần sở hữu thiết bị hoặc danh tính thật.

### 3.1. Lừa đảo giả mạo (phishing)

Kẻ tấn công dựng trang đăng nhập trông giống dịch vụ thật hoặc gửi tin nhắn giả danh bộ phận hỗ trợ. Người dùng tưởng đang xác thực cho dịch vụ quen thuộc và nhập mật khẩu. Thông tin được chuyển tới kẻ tấn công.

Những dấu hiệu thường thấy:

- Email báo “tài khoản sẽ bị khóa trong 10 phút” và thúc ép hành động.
- Trang web có tên miền **gần giống** tên miền chính thức.
- Tin nhắn yêu cầu “xác minh tài khoản” bằng liên kết không khởi phát từ ứng dụng gốc.
- Người gọi tự xưng nhân viên hỗ trợ và đề nghị đọc mật khẩu hoặc mã xác thực.

Không có quy tắc đơn giản rằng trang có HTTPS là thật: kẻ tấn công cũng có thể bật TLS cho tên miền giả. Hãy dùng địa chỉ đã lưu, ứng dụng chính thức hoặc kênh hỗ trợ được xác minh độc lập.

### 3.2. Dịch vụ lưu trữ thông tin đăng nhập bị xâm nhập

Một dịch vụ có thể bị khai thác và làm lộ cơ sở dữ liệu tài khoản. Dữ liệu bị lộ có thể gồm địa chỉ email, tên người dùng và:

- Mật khẩu **bản rõ** nếu dịch vụ xử lý cực kỳ yếu.
- Mật khẩu được mã hóa theo cách không phù hợp hoặc khóa giải mã cũng bị lộ.
- **Password hash**: không phải mật khẩu bản rõ, nhưng kẻ tấn công có thể thử đoán ngoại tuyến để tìm chuỗi khớp.

**Hash không đồng nghĩa mật khẩu đã bị giải mã.** Dịch vụ được thiết kế đúng sẽ dùng hàm băm mật khẩu chuyên dụng, có salt riêng và thông số chi phí đủ cao. Điều này giúp làm chậm việc đoán ngoại tuyến. Nhưng mật khẩu yếu hoặc được dùng lại vẫn tạo nguy cơ khi dữ liệu xác thực bị lấy cắp.

### 3.3. Phần mềm độc hại và thiết bị bị chiếm quyền

Một chương trình đánh cắp thông tin (*infostealer*) có thể thu dữ liệu trình duyệt, clipboard, thông tin phiên hoặc thông tin người dùng nhập. Một máy bị kiểm soát từ xa cũng có thể làm mất lợi thế của nhiều phương thức MFA, đặc biệt khi kẻ tấn công chiếm được phiên đã xác thực.

Vì vậy, bảo vệ thiết bị, cập nhật phần mềm và chống phần mềm độc hại **bổ trợ** cho MFA chứ không được thay thế bởi MFA.

### 3.4. Rò rỉ trong nội bộ và quy trình vận hành

Mật khẩu có thể vô tình xuất hiện trong:

- File tài liệu, bảng tính hoặc ghi chú chia sẻ rộng.
- Ảnh chụp màn hình, lịch sử chat/ticket hỗ trợ.
- File sao lưu, log ứng dụng, thông điệp chẩn đoán.
- Email có mật khẩu khởi tạo hoặc đường dẫn đổi mật khẩu thiếu an toàn.
- Thiết bị dùng chung, trình duyệt/tiện ích mở rộng không đáng tin.

Thực hành đúng là **không thu hoặc ghi mật khẩu khi không cần thiết**, dùng cơ chế quản lý bí mật phù hợp và hạn chế quyền truy cập tới dữ liệu xác thực.

### 3.5. Nhìn trộm, ghi chép và kỹ thuật xã hội

Mật khẩu có thể bị quan sát lúc nhập, bị chụp qua camera hoặc bị lừa tiết lộ qua cuộc gọi. Kẻ tấn công không cần vượt qua hệ thống mã hóa nếu có thể khiến chính người dùng chia sẻ bí mật.

**Kết luận của nhóm rủi ro này:** việc yêu cầu người dùng “đặt mật khẩu mạnh” là cần thiết nhưng không đủ; mật khẩu mạnh vẫn có thể **bị đánh cắp nguyên vẹn**.

## 4. Con đường thứ hai: dùng lại mật khẩu tạo hiệu ứng dây chuyền

### 4.1. Tái sử dụng mật khẩu là gì?

Người dùng có thể dùng **cùng một chuỗi mật khẩu** cho nhiều tài khoản. Khi một dịch vụ kém an toàn bị lộ, cùng chuỗi đó có thể mở tài khoản ở một dịch vụ quan trọng hơn.

Biến thể gần giống như `Company2025!`, `Company2026!` cũng rủi ro vì mẫu cấu trúc dễ suy ra, đặc biệt khi kẻ tấn công đã biết một biến thể.

Ví dụ:

| Dịch vụ | Mức độ quan trọng | Mật khẩu người dùng chọn |
|---|---|---|
| Diễn đàn cũ | Thấp | `MauXanh-Example-01` |
| Email chính | Cao | `MauXanh-Example-01` |
| Dịch vụ thanh toán | Rất cao | `MauXanh-Example-01` |

Chuỗi trên là **giá trị giả chỉ để giải thích**, không phải gợi ý đặt mật khẩu. Nếu một nơi bị lộ, tài khoản email và thanh toán cùng bị đặt vào rủi ro. Email đặc biệt quan trọng vì thường là kênh nhận thông báo và khôi phục các tài khoản khác.

### 4.2. Credential stuffing: thử lại cặp thông tin đã bị lộ

**Credential stuffing** là kiểu tấn công tự động thử các **cặp username/email + password có sẵn** từ một vụ rò rỉ trên những dịch vụ khác.

~~~mermaid
flowchart TD
    A["Dịch vụ A rò rỉ cặp email–mật khẩu"] --> B["Kẻ tấn công có thông tin đăng nhập hợp lệ ở A"]
    B --> C["Thử cùng cặp tại dịch vụ B"]
    C --> D{"Mật khẩu có được dùng lại?"}
    D -->|Không| E["Không đăng nhập được bằng cặp này"]
    D -->|Có| F{"B có kiểm soát bổ sung?"}
    F -->|Không đủ| G["Có nguy cơ chiếm tài khoản"]
    F -->|MFA phù hợp| H["Cần vượt thêm yếu tố xác thực"]
~~~

MFA có thể ngăn việc **dùng riêng cặp thông tin đã lộ** để hoàn tất đăng nhập, dù không thể ngăn kẻ tấn công thử mật khẩu. Những vụ chiếm tài khoản vẫn có thể xảy ra nếu MFA bị lừa, bị reset hoặc session đã bị chiếm.

### 4.3. Vì sao đặt lại một mật khẩu chưa giải quyết hết?

Nếu cùng một mật khẩu đã được dùng ở năm nơi, đổi mật khẩu **chỉ tại một dịch vụ** không giải quyết rủi ro ở bốn nơi còn lại. Khi nghi ngờ bị lộ, cần rà soát tất cả tài khoản dùng chung hoặc gần giống mật khẩu cũ.

Thứ tự thường ưu tiên:

1. Tài khoản email và danh tính dùng để khôi phục các tài khoản khác.
2. Tài khoản công việc hoặc có quyền quản trị.
3. Tài khoản ngân hàng, thanh toán hoặc chứa dữ liệu nhạy cảm.
4. Những dịch vụ còn lại có dùng cùng hoặc biến thể mật khẩu.

Không cần dùng lại mật khẩu cũ để “kiểm tra nó có bị lộ không”. Hãy đổi sang mật khẩu **dài, duy nhất** và bật MFA phù hợp.

## 5. Con đường thứ ba: mật khẩu bị đoán hoặc bị dò

Không phải mọi vụ đăng nhập trái phép đều bắt đầu từ một vụ lộ dữ liệu. Kẻ tấn công có thể **suy đoán** dựa trên mật khẩu phổ biến, thông tin công khai hoặc thử nhiều khả năng.

### 5.1. Online password guessing và brute force

Khi thử đăng nhập trực tiếp qua một dịch vụ, kẻ tấn công bị ràng buộc bởi:

- Số lượt có thể gửi và độ trễ mỗi lượt.
- Rate limiting, độ trễ tăng dần và phát hiện hành vi bất thường.
- Khả năng xác minh danh tính của hệ thống.
- MFA ở bước tiếp theo nếu mật khẩu bị đoán đúng.

**Brute force** theo nghĩa rộng là thử nhiều ứng viên. Trong thực tế, kẻ tấn công thường ưu tiên danh sách mật khẩu phổ biến, biến thể theo tên tổ chức hoặc thông tin đã biết thay vì liệt kê mọi chuỗi khả dĩ.

Một mật khẩu dài, ngẫu nhiên và duy nhất làm việc đoán khó hơn. MFA bổ sung lớp kiểm soát khi mật khẩu vẫn bị đoán đúng.

### 5.2. Password spraying: một vài mật khẩu trên rất nhiều tài khoản

**Password spraying** khác với việc thử hàng nghìn mật khẩu cho **một** tài khoản: kẻ tấn công thử **một số ít mật khẩu phổ biến trên nhiều tài khoản** để né một số cơ chế khóa theo tài khoản.

Ví dụ ở mức khái niệm: một tổ chức có nhiều người dùng và một số người vẫn chọn mật khẩu yếu. Kẻ tấn công không nhất thiết phải tấn công một tài khoản đến mức bị khóa; họ tìm tài khoản yếu nhất trong cả tập.

Biện pháp phòng vệ gồm:

- Không cho dùng mật khẩu phổ biến hoặc đã bị rò rỉ.
- Rate limiting và phát hiện hành vi ở nhiều chiều, không chỉ một username.
- MFA cho tất cả tài khoản, đặc biệt tài khoản quan trọng.
- Giám sát mẫu đăng nhập thất bại phân tán giữa nhiều user.
- Bảo vệ luồng reset hoặc khôi phục, không để kẻ tấn công chuyển hướng sang đường yếu hơn.

### 5.3. Offline password cracking sau khi hash bị lộ

Khi lấy được password hashes, kẻ tấn công có thể thử ứng viên **ngoài dịch vụ đăng nhập**. Rate limiting ở website không ngăn được quá trình ngoại tuyến đó.

Do vậy phía dịch vụ cần sử dụng cơ chế lưu mật khẩu **salted, chuyên dụng và có chi phí tính toán thích hợp**, cùng với bảo vệ database, sao lưu và quyền truy cập. Người dùng vẫn cần mật khẩu mạnh, duy nhất. MFA ở bước đăng nhập trực tuyến có thể giảm tác động của việc mật khẩu gốc bị tìm ra, nhưng không xóa hậu quả của vụ xâm nhập cơ sở dữ liệu.

### 5.4. Tấn công quy trình khôi phục thay vì dò mật khẩu

Khi tài khoản khó đoán mật khẩu, kẻ tấn công có thể chuyển sang:

- Lừa bộ phận hỗ trợ đặt lại mật khẩu.
- Chiếm quyền số điện thoại hoặc email nhận mã khôi phục.
- Lạm dụng recovery link hoặc recovery code bị lộ.
- Đăng ký thêm yếu tố xác thực trên tài khoản đã bị chiếm một phần.

Vì vậy mức bảo vệ của hệ thống **không thể cao hơn đường khôi phục yếu nhất**. MFA phải đi cùng quản lý vòng đời authenticator và quy trình khôi phục an toàn.

## 6. Ba con đường tấn công: khác nhau ở đầu vào nhưng gặp nhau tại mật khẩu

| Con đường | Kẻ tấn công có gì? | Vì sao mật khẩu đơn lẻ dễ thất bại? | Biện pháp có hiệu lực |
|---|---|---|---|
| **Lộ bí mật** | Mật khẩu bị lấy qua phishing, malware hoặc log | Bí mật có thể bị sao chép và gửi lại | MFA, chống phishing, bảo vệ thiết bị và bí mật |
| **Dùng lại** | Cặp email–mật khẩu từ dịch vụ khác | Mật khẩu của hệ thống mới giống dịch vụ đã lộ | Mật khẩu duy nhất, kiểm tra compromised passwords, MFA |
| **Dò online** | Danh sách mật khẩu phổ biến, thông tin tài khoản | Hệ thống có thể chấp nhận một ứng viên đoán đúng | Mật khẩu mạnh, throttling/rate limiting, MFA |
| **Password spraying** | Một số mật khẩu yếu, danh sách nhiều tài khoản | Chỉ một tài khoản yếu có thể đủ bị chiếm | Password blocklist, phát hiện liên tài khoản, MFA |
| **Dò offline** | Dữ liệu hash bị đánh cắp | Kẻ tấn công thử ứng viên không qua login endpoint | Salt + password hash KDF an toàn, mật khẩu mạnh, MFA cho login |
| **Khôi phục bị lạm dụng** | Khả năng thuyết phục helpdesk hoặc kiểm soát kênh recovery | Hệ thống cấp lại quyền truy cập mà không xác minh đủ | Recovery có mức bảo đảm tương đương, giám sát và thông báo |

MFA đặc biệt hữu ích khi **mật khẩu không còn bí mật**. Nhưng việc chọn phương thức MFA quyết định mức kháng cự trước phishing, chiếm số điện thoại và tấn công phiên.

## 7. MFA hoạt động như thế nào?

### 7.1. Ba nhóm yếu tố phổ biến

| Nhóm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Something you know** — thứ bạn biết | Bí mật hoặc kiến thức được yêu cầu | Mật khẩu, PIN |
| **Something you have** — thứ bạn sở hữu | Authenticator/thiết bị hoặc khóa mật mã do bạn kiểm soát | Khóa bảo mật FIDO2, thiết bị tạo TOTP, một số phần cứng OTP |
| **Something you are** — đặc điểm của bạn | Đặc điểm sinh trắc được sử dụng trong quá trình xác minh | Vân tay, khuôn mặt qua cơ chế xác minh phù hợp |

**Sinh trắc học không phải mật khẩu có thể thay mới.** Một cảm biến sinh trắc không nên được xem là yếu tố đủ dùng một mình trong mọi mô hình; trong các hệ thống passkey phổ biến, vân tay/khuôn mặt thường **mở khóa authenticator cục bộ**, còn máy chủ xác minh chữ ký từ khóa mật mã, không nhận trực tiếp ảnh vân tay hay khuôn mặt.

### 7.2. Tính độc lập quan trọng hơn số lượng thao tác

Ví dụ mật khẩu và câu hỏi “Tên thú cưng?” đều thuộc nhóm *biết*. Nếu kẻ tấn công thu được toàn bộ thông tin từ cùng một vụ phishing hoặc từ hồ sơ công khai, hai bước đó không tạo sự độc lập như kỳ vọng.

Ngược lại, mật khẩu + authenticator sở hữu riêng buộc kẻ tấn công vượt thêm một rào cản. Sự độc lập cũng **không tuyệt đối**: một thiết bị bị kiểm soát có thể làm lộ mật khẩu, OTP và session nếu người dùng thao tác tất cả trên thiết bị ấy.

### 7.3. Một luồng xác thực điển hình

~~~mermaid
flowchart TD
    A["Người dùng mở dịch vụ thật"] --> B["Nhập định danh và mật khẩu"]
    B --> C{"Mật khẩu hợp lệ?"}
    C -->|Không| X["Từ chối, ghi nhận và giới hạn thử"]
    C -->|Có| D["Yêu cầu yếu tố bổ sung"]
    D --> E{"Authenticator chứng minh được quyền kiểm soát?"}
    E -->|Không| X
    E -->|Có| F["Kiểm tra chính sách/rủi ro bổ sung"]
    F --> G["Tạo session theo quyền và thời hạn thích hợp"]
~~~

Trong một số mô hình **passwordless**, bước mật khẩu được thay bằng cơ chế chứng minh sở hữu khóa mật mã kết hợp xác minh người dùng cục bộ. **MFA không đồng nghĩa bắt buộc luôn có mật khẩu rồi mới có mã OTP.**

### 7.4. Tác dụng trong kịch bản mật khẩu bị lộ

Kẻ tấn công có thể biết mật khẩu đúng, nhưng server vẫn từ chối hoàn tất đăng nhập nếu không có yếu tố bổ sung thỏa chính sách. Đây là lý do MFA làm giảm đáng kể rủi ro từ credential stuffing hoặc password guessing.

Không nên dùng một phép tính xác suất đơn giản kiểu “xác suất lộ mật khẩu × xác suất lộ thiết bị” nếu **các sự kiện không độc lập** hoặc đường bypass tồn tại. Đánh giá rủi ro cần xem thêm phishing, chiếm phiên, reset MFA và việc đăng ký authenticator mới.

## 8. Các phương thức MFA không bảo vệ ngang nhau

| Phương thức | Cách người dùng thực hiện | Điểm mạnh | Hạn chế đáng chú ý |
|---|---|---|---|
| **SMS OTP** | Nhận mã qua SMS và nhập | Phổ biến, dễ bắt đầu | SIM swap, chuyển hướng số, phishing và nhập mã vào trang giả |
| **Email OTP** | Nhận mã qua email | Dễ triển khai cho một số kịch bản | Phụ thuộc an toàn email; nếu email bị chiếm có thể mất tính độc lập |
| **TOTP app** | Nhập mã thay đổi theo thời gian từ app | Không phụ thuộc SMS và sóng di động | Mã vẫn có thể bị phishing/relay trong thời gian hiệu lực |
| **Push approval** | Chấp nhận yêu cầu trên thiết bị | Tiện lợi, nhanh | MFA fatigue/push bombing và chấp thuận nhầm |
| **Push có number matching/bối cảnh** | Đối chiếu số và thông tin lượt đăng nhập | Giảm phê duyệt vô thức | Không phải mặc nhiên chống phishing; người dùng vẫn có thể bị lừa |
| **Hardware OTP token** | Nhập mã từ thiết bị phần cứng | Không cần smartphone | Mã nhập tay vẫn có thể bị relay/phishing |
| **FIDO2/WebAuthn security key** | Sử dụng khóa mật mã đăng ký với dịch vụ | Chống phishing tốt nhờ ràng buộc nguồn gốc (origin) | Cần hỗ trợ dịch vụ, quy trình backup/recovery |
| **Passkey** | Dùng authenticator/thiết bị và xác minh cục bộ | Đăng nhập mạnh, tiện và có khả năng chống phishing | Phụ thuộc bảo vệ thiết bị hoặc hệ sinh thái đồng bộ, khôi phục và chính sách |
| **Sinh trắc trên thiết bị** | Vân tay/khuôn mặt mở khóa authenticator | Tiện lợi, khó chia sẻ trực tiếp | Chất lượng cảm biến, thiết bị và quy trình fallback; không phải bí mật có thể đổi |

**Lựa chọn tốt không chỉ dựa vào “có MFA hay chưa” mà còn vào loại phương thức, mức rủi ro và kênh khôi phục.** Tài khoản quản trị và hệ thống giá trị cao nên ưu tiên phương thức **chống phishing**, như FIDO2/WebAuthn, khi được hỗ trợ.

### 8.1. Vì sao OTP không nhất thiết chống phishing?

Khi người dùng nhập mã TOTP hoặc SMS vào một trang giả, kẻ tấn công có thể chuyển mã ngay đến dịch vụ thật trong khoảng hiệu lực. MFA có OTP vẫn tốt hơn **chỉ mật khẩu** trước nhiều rủi ro, nhưng không ngăn được mọi cuộc tấn công lừa đảo có khả năng chuyển tiếp mã.

Không nên dùng thuật ngữ “phishing-resistant” cho mọi phương thức MFA. **TOTP, SMS OTP và phê duyệt push thông thường không mặc nhiên phishing-resistant.**

### 8.2. Vì sao FIDO2/WebAuthn khó bị chuyển tiếp như OTP?

Trong xác thực dựa trên khóa công khai:

1. Authenticator tạo/giữ khóa riêng và đăng ký khóa công khai với dịch vụ.
2. Khi đăng nhập, dịch vụ gửi một thử thách (challenge).
3. Authenticator ký thử thách trong ngữ cảnh ứng dụng/tên miền đã đăng ký.
4. Dịch vụ kiểm tra chữ ký bằng khóa công khai và các ràng buộc của giao thức.

Tên miền/nguồn gốc (*origin*) được kiểm tra giúp ngăn một trang giả ở tên miền khác sử dụng chứng thực như thể nó thuộc dịch vụ thật. Khóa riêng **không được gửi tới dịch vụ** như mật khẩu. Đây là khác biệt cốt lõi so với “nhập một mã mà bên kia có thể sao chép”.

Điều đó **không** bảo đảm toàn bộ tài khoản bất khả xâm phạm. Mã độc trên thiết bị, session token đã bị chiếm, thủ tục recovery yếu và quản lý authenticator sai vẫn có thể tạo rủi ro.

### 8.3. Passkey đồng bộ và passkey gắn thiết bị

Passkey có thể được **đồng bộ** qua hệ sinh thái do nhà cung cấp quản lý hoặc **gắn với thiết bị/khóa phần cứng**. Cả hai có thể cung cấp đặc tính chống phishing theo chuẩn giao thức, nhưng mô hình rủi ro khác nhau:

- Đồng bộ hỗ trợ sử dụng trên nhiều thiết bị và phục hồi thuận tiện hơn; cần bảo vệ tài khoản đồng bộ, thiết bị và kênh khôi phục.
- Device-bound giới hạn cách di chuyển credential; có thể phù hợp môi trường yêu cầu mức kiểm soát chặt hơn, nhưng cần backup authenticator hoặc quy trình khôi phục.

Đừng kết luận một phương thức đạt mức bảo đảm cụ thể chỉ vì mang tên “passkey”. Cần kiểm tra cách triển khai, xác minh người dùng, quản lý thiết bị và tiêu chuẩn bảo đảm áp dụng.

## 9. MFA giảm rủi ro nào, nhưng không giải quyết rủi ro nào?

### 9.1. Đánh giá theo đường tấn công

| Tình huống | MFA thường giúp thế nào? | Rủi ro còn lại |
|---|---|---|
| Mật khẩu bị lộ từ diễn đàn khác | Chặn dùng riêng mật khẩu để đăng nhập | Kẻ tấn công có thể tìm cách lừa lấy mã/thay yếu tố |
| Kẻ tấn công đoán được mật khẩu | Yêu cầu thêm bằng chứng | Rate limiting và bảo vệ recovery vẫn bắt buộc |
| Người dùng truy cập trang giả | Phương thức chống phishing có thể từ chối origin sai | OTP có thể bị relay; người dùng có thể bị lừa qua quy trình khác |
| Kẻ tấn công kiểm soát số điện thoại | SMS OTP có thể không còn đáng tin | Cần phương thức mạnh hơn và bảo vệ chuyển số |
| Người dùng nhận nhiều push liên tục | Yêu cầu vẫn bị chặn nếu không được duyệt | MFA fatigue nếu người dùng bấm đồng ý để thoát thông báo |
| Browser session cookie bị đánh cắp | MFA đã diễn ra trước đó | Kẻ tấn công có thể lợi dụng session còn hợp lệ |
| Helpdesk đặt lại MFA thiếu xác minh | Không bảo đảm | Kẻ tấn công lợi dụng đường khôi phục yếu |
| Thiết bị chứa passkey bị đánh cắp | Xác minh người dùng cục bộ tăng cản trở | Tùy khóa thiết bị/PIN, trạng thái phiên và năng lực phục hồi |
| Người dùng cấp quyền OAuth/app giả | MFA khi login có thể không ngăn cấp quyền nguy hiểm | Phải kiểm soát consent, scopes và revoke access |

### 9.2. Chiếm phiên đăng nhập là lớp rủi ro riêng

Sau khi một phiên đăng nhập hợp lệ được tạo, hệ thống có thể dùng cookie hoặc token để nhận biết người dùng. Nếu token phiên bị lấy cắp, kẻ tấn công có thể tìm cách dùng nó mà không cần nhập lại mật khẩu hoặc OTP ở mỗi request.

Biện pháp cần có ngoài MFA:

- Session token khó đoán, truyền qua HTTPS và cookie được cấu hình an toàn.
- Thời hạn phiên hợp lý, idle timeout hoặc absolute timeout theo rủi ro.
- Có thể xem và thu hồi phiên trên các thiết bị.
- Yêu cầu **step-up authentication** cho hành động nhạy cảm như đổi MFA, chuyển tiền hoặc thay phương thức khôi phục.
- Phát hiện và đánh giá đăng nhập bất thường; không dựa duy nhất vào địa chỉ IP.
- Bảo vệ thiết bị và hạn chế script/tiện ích mở rộng không tin cậy.

### 9.3. MFA fatigue và yêu cầu xác thực bất ngờ

Kẻ tấn công biết mật khẩu có thể kích hoạt nhiều yêu cầu push. Người dùng mệt mỏi và chọn “Approve” để dừng thông báo, hoặc bị gọi điện lừa rằng phải xác nhận.

Nguyên tắc cho người dùng:

- **Không phê duyệt bất kỳ thông báo nào mà bạn không vừa chủ động bắt đầu.**
- Khi có yêu cầu bất ngờ, từ chối và báo cáo theo kênh chính thức.
- Kiểm tra lịch sử truy cập, đổi mật khẩu nếu nghi bị lộ và thu hồi phiên đáng ngờ.
- Với tổ chức, ưu tiên number matching/bối cảnh hoặc MFA chống phishing thay vì push một chạm khi rủi ro cao.

Một thông báo MFA bất ngờ có thể là dấu hiệu mật khẩu đã bị lộ, nhưng **không tự chứng minh** đã có đăng nhập thành công.

## 10. Quy trình đăng ký và khôi phục quyết định chất lượng MFA

### 10.1. Đăng ký yếu tố: giai đoạn nhạy cảm

Khi thêm một authenticator, dịch vụ nên có cơ chế bảo đảm người yêu cầu thực sự là chủ tài khoản. Nếu kẻ tấn công chiếm một session tạm thời và có thể thêm authenticator mới không cần xác minh mạnh, MFA có thể bị chuyển từ bảo vệ sang công cụ duy trì quyền truy cập trái phép.

Các kiểm soát thường có ích:

1. Yêu cầu xác thực lại hoặc step-up khi thêm, xóa hay thay yếu tố.
2. Gửi thông báo qua kênh độc lập về việc thay đổi yếu tố.
3. Có giới hạn số lần thay đổi, ghi audit event và phát hiện rủi ro bất thường.
4. Bảo vệ hoặc trì hoãn có điều kiện các thay đổi nguy hiểm theo chính sách.
5. Quản lý yếu tố dự phòng ngay từ lúc đăng ký ban đầu để không phải dùng recovery yếu sau này.

### 10.2. Mất điện thoại hoặc khóa bảo mật thì sao?

Một hệ thống an toàn **không nên biến mất thiết bị thành mất tài khoản vĩnh viễn**, nhưng cũng không nên cho bất kỳ ai chỉ biết email gọi hỗ trợ để xóa MFA.

Quy trình phục hồi có thể kết hợp:

- Authenticator dự phòng đã đăng ký từ trước.
- Recovery codes ngẫu nhiên, dùng một lần, được lưu ngoại tuyến/an toàn.
- Xác minh danh tính/khôi phục ở mức bảo đảm phù hợp với tài khoản.
- Thông báo thay đổi tới các kênh liên hệ đã xác minh.
- Thời gian chờ/đánh giá thủ công cho tài khoản có rủi ro cao.

Không nên gửi recovery code cho người gọi tự xưng “hỗ trợ kỹ thuật”. Không lưu ảnh chụp recovery codes ở thư mục chia sẻ công khai.

### 10.3. Các đường bypass nguy hiểm

- “Nếu quên OTP, chỉ cần trả lời tên thú cưng” — đường yếu hơn MFA.
- Helpdesk được phép tắt MFA chỉ dựa vào cuộc gọi không xác minh.
- Thay số điện thoại xác thực mà không có kiểm tra lại.
- Tự động tin thiết bị vĩnh viễn không đánh giá thay đổi bối cảnh.
- Cho phép tài khoản quản trị dùng phương thức yếu trong khi các tài khoản thường dùng khóa mạnh.
- Không thu hồi các session cũ sau khi thay đổi yếu tố trong tình huống rủi ro.

**Mức an toàn của tài khoản phụ thuộc cả đường đăng nhập chính lẫn đường thay thế và khôi phục.**

## 11. Các lớp phòng vệ cần triển khai bên cạnh MFA

MFA không thay thế các kiểm soát nền tảng đối với mật khẩu và tài khoản.

### 11.1. Đối với người dùng

- Dùng **mật khẩu dài, khó đoán, duy nhất cho từng dịch vụ**; trình quản lý mật khẩu có thể giúp tạo và lưu trữ.
- Ưu tiên **passkey hoặc khóa bảo mật chống phishing** ở nơi dịch vụ hỗ trợ, đặc biệt email và tài khoản có quyền cao.
- Khi chưa có phương thức mạnh, dùng **ứng dụng xác thực TOTP** hoặc phương án tốt nhất mà dịch vụ cung cấp; SMS vẫn có thể tăng bảo vệ so với chỉ mật khẩu trong nhiều trường hợp nhưng không nên là lựa chọn mạnh nhất cho tài khoản rủi ro cao.
- Bảo vệ chính email và tài khoản đồng bộ authenticator vì chúng là điểm khôi phục quan trọng.
- Đăng ký phương thức dự phòng và cất recovery codes theo cách an toàn.
- Không phê duyệt push hoặc cung cấp OTP/recovery code cho người khác.
- Cập nhật thiết bị, hệ điều hành và trình duyệt; khóa màn hình và báo mất thiết bị nhanh chóng.

### 11.2. Đối với tổ chức/cung cấp dịch vụ

| Lớp bảo vệ | Hướng thực hiện | Vì sao cần dù đã có MFA? |
|---|---|---|
| **Mật khẩu đầu vào** | Kiểm tra danh sách mật khẩu phổ biến/đã lộ, khuyến khích độ dài | Giảm guessing và reuse |
| **Lưu mật khẩu** | Hàm băm mật khẩu có salt riêng, chi phí thích hợp | Giảm nguy cơ khi database bị đánh cắp |
| **Rate limiting** | Throttling đa chiều, phát hiện thử bất thường | Giảm online guessing/spraying |
| **MFA/Passkeys** | Mặc định cho nhóm quan trọng, ưu tiên phishing-resistant | Thêm bằng chứng không dựa riêng vào mật khẩu |
| **Enrollment & reset** | Step-up, audit, xác minh mạnh khi thay yếu tố | Ngăn MFA bypass qua helpdesk/recovery |
| **Session security** | Thời hạn phiên, revoke, anomaly detection | Xử lý session hijacking sau login |
| **Phân quyền** | Least privilege, tách tài khoản quản trị | Giảm hậu quả khi một tài khoản bị chiếm |
| **Monitoring** | Theo dõi login failure, MFA denial, reset, token/session changes | Phát hiện sớm credential stuffing và tấn công có chủ đích |
| **Thông báo an toàn** | Báo hoạt động bất thường không lộ secret | Giúp người dùng phản ứng |
| **Hướng dẫn sử dụng** | Diễn tập phishing và xử lý MFA prompt bất ngờ | Giảm chấp thuận nhầm |
| **Bảo vệ thiết bị** | Cập nhật, chống malware, khóa thiết bị | Giảm rủi ro chiếm phiên và authenticator |

### 11.3. Có nên bắt đổi mật khẩu định kỳ?

Không nên coi việc bắt người dùng đổi mật khẩu theo lịch quá thường xuyên là giải pháp chính: nó có thể dẫn tới biến thể dễ đoán. Các hướng dẫn hiện đại thường ưu tiên **mật khẩu dài, duy nhất**, kiểm tra compromised password và **yêu cầu đổi khi có bằng chứng bị lộ hoặc có rủi ro**.

Chính sách tổ chức có thể có yêu cầu tuân thủ riêng; cần điều chỉnh theo mức bảo đảm, tiêu chuẩn hiện hành và rủi ro thực tế.

### 11.4. Rate limiting không nên thành công cụ khóa tài khoản hàng loạt

Giới hạn thử là cần thiết, nhưng khóa cứng tài khoản chỉ vì một số lần sai có thể bị lợi dụng để gây từ chối dịch vụ. Thiết kế nên cân bằng: tăng độ trễ, xác minh rủi ro, phát hiện phân tán, ngăn bot và không để thông báo lỗi làm lộ tài khoản tồn tại hay không.

Cơ chế CAPTCHA có thể hỗ trợ trong một số trường hợp, nhưng **không thay thế rate limiting hoặc MFA**.

## 12. So sánh ba kịch bản bằng một ma trận rủi ro

### Kịch bản A — Mật khẩu diễn đàn bị lộ và được dùng lại

**Quan sát:** dịch vụ giải trí từng bị xâm nhập; người dùng dùng cùng mật khẩu tại email cá nhân.

**Nếu không có MFA:** cặp email–mật khẩu có thể đủ để đăng nhập email nếu chưa đổi, gây thêm nguy cơ reset các tài khoản khác.

**Nếu email có TOTP:** kẻ tấn công cần thêm mã/khả năng vượt kiểm soát khác; credential stuffing đơn thuần không đủ, nhưng phishing mã vẫn là rủi ro.

**Nếu email có passkey chống phishing và recovery an toàn:** việc dùng lại mật khẩu kém hữu ích hơn đối với luồng đăng nhập sử dụng passkey, nhưng vẫn cần bảo vệ các đường đăng nhập khác, tài khoản đồng bộ và session.

**Hành động:** đổi mật khẩu dùng lại ở mọi nơi, ưu tiên email; kích hoạt MFA mạnh, kiểm tra phiên và kênh khôi phục.

### Kịch bản B — Một mật khẩu phổ biến được thử trên nhiều tài khoản

**Quan sát:** hệ thống có nhiều lần đăng nhập sai phân tán trên nhiều user từ các nguồn mạng đa dạng.

**Dấu hiệu:** có thể phù hợp kiểu password spraying, không nhất thiết một tài khoản bị thử quá nhiều lần.

**Biện pháp:** password blocklist, phát hiện mẫu đăng nhập liên tài khoản, throttling/risk controls, MFA và bảo vệ thông báo đăng nhập. Không dựa riêng vào khóa từng user khi số lần sai vượt ngưỡng nhỏ.

**Hành động nếu nghi tài khoản đã bị dùng:** xem audit logs, session, yếu tố đã đăng ký, thao tác nhạy cảm và thay credential theo đánh giá.

### Kịch bản C — Người dùng nhận push liên tục sau giờ làm

**Quan sát:** không có lần đăng nhập hợp lệ do người dùng chủ động bắt đầu, nhưng thiết bị nhận yêu cầu xác thực.

**Rủi ro:** mật khẩu có thể đã bị lộ hoặc kẻ tấn công đang thử chuỗi đăng nhập; người dùng có thể bấm Approve nhầm.

**Hành động:** từ chối, báo cáo, kiểm tra thiết bị và tài khoản qua địa chỉ chính thức, đổi mật khẩu nếu cần; tổ chức đánh giá bật number matching hoặc chuyển sang phishing-resistant MFA.

**Không kết luận:** “Đã có prompt thì tài khoản chắc chắn đã bị chiếm”. Cần kiểm tra kết quả đăng nhập và session thực tế.

## 13. Người dùng nên làm gì khi nghi mật khẩu bị lộ?

### 13.1. Quy trình phản ứng theo mức độ ưu tiên

1. **Dừng tương tác với liên kết hoặc bên yêu cầu đáng ngờ.** Mở dịch vụ qua ứng dụng chính thức hoặc địa chỉ đã xác minh.
2. **Đổi mật khẩu trên thiết bị đáng tin cậy.** Dùng mật khẩu mới dài và duy nhất; nếu nghi thiết bị có malware, xử lý thiết bị trước hoặc dùng thiết bị sạch.
3. **Bật/củng cố MFA**; ưu tiên passkey/khóa bảo mật khi được hỗ trợ.
4. **Kiểm tra và thu hồi session đáng ngờ**, nếu dịch vụ cung cấp chức năng này.
5. **Rà soát yếu tố và phương thức recovery** đã đăng ký: số điện thoại, email dự phòng, passkey, khóa bảo mật.
6. **Kiểm tra hoạt động sau đăng nhập**: email forwarding rules, giao dịch, quyền app đã cấp, thay đổi profile hoặc API tokens.
7. **Đổi mật khẩu ở các dịch vụ có reuse/biến thể giống nhau**.
8. **Báo cáo cho tổ chức hoặc nhà cung cấp** nếu liên quan công việc, tài chính hoặc có dấu hiệu tài khoản đã bị chiếm.

Nếu thông báo yêu cầu nhập mã MFA xuất hiện **ngoài quy trình đăng nhập do bạn chủ động bắt đầu**, không chia sẻ mã đó qua điện thoại/chat và không bấm xác nhận.

### 13.2. Nếu tài khoản công việc bị nghi xâm nhập

Nhóm vận hành cần phối hợp với bộ phận ứng phó sự cố để:

- Giới hạn quyền hoặc khóa tạm tài khoản theo mức độ ảnh hưởng.
- Thu hồi token/session, reset hoặc vô hiệu hóa credential có rủi ro.
- Kiểm tra lịch sử đăng nhập, thay đổi MFA/recovery, truy cập tài nguyên và phân quyền.
- Bảo tồn bằng chứng theo quy trình; không gửi log chứa bí mật lên kênh rộng.
- Xác định con đường đầu tiên: phish, reuse, guessing, recovery hay chiếm phiên.
- Khôi phục dịch vụ và theo dõi đăng nhập bất thường sau khi xử lý.

Không chỉ thay password rồi đóng sự cố nếu kẻ tấn công đã có session/token hoặc đã đăng ký thêm authenticator.

## 14. Hướng dẫn chọn MFA theo mức rủi ro

| Loại tài khoản | Mức tác động nếu bị chiếm | Lựa chọn ưu tiên | Điểm cần kiểm soát thêm |
|---|---|---|---|
| Diễn đàn/giải trí | Thường thấp, vẫn có dữ liệu cá nhân | Mật khẩu duy nhất + MFA sẵn có | Không tái sử dụng mật khẩu |
| Email chính | Cao vì là kênh reset | Passkey/khóa bảo mật nếu hỗ trợ | Recovery, forwarding rules, backup authenticator |
| Tài khoản doanh nghiệp thường | Trung bình đến cao | MFA rộng rãi, ưu tiên chống phishing | Conditional access, quản lý thiết bị, session |
| Tài khoản quản trị | Rất cao | Authenticator chống phishing, chính sách mạnh | Tách account, least privilege, step-up, audit |
| Tài khoản tài chính/thanh toán | Cao | Phương thức mạnh theo khả năng dịch vụ | Phê duyệt giao dịch riêng, cảnh báo và hạn mức |
| Tài khoản đồng bộ passkey/password manager | Rất cao | MFA mạnh, bảo vệ thiết bị và recovery | Mất/chuyển thiết bị, backup và nhà cung cấp sync |

Một tổ chức có thể triển khai theo giai đoạn: bảo vệ tài khoản quản trị và khôi phục trước, triển khai MFA cho người dùng còn lại, nâng dần lên chống phishing, sau đó theo dõi đăng ký/recovery và mức độ sử dụng thực tế.

### 14.1. Chỉ số theo dõi có ý nghĩa

- Tỷ lệ tài khoản **đã đăng ký** MFA và tỷ lệ thực sự **phải dùng MFA** khi đăng nhập.
- Tỷ lệ dùng phương thức chống phishing so với OTP/SMS.
- Số tài khoản quan trọng chỉ có một authenticator, không có phương án dự phòng.
- Số lần thay/yêu cầu reset MFA và kết quả kiểm tra rủi ro.
- Số lần người dùng từ chối push bất ngờ và báo cáo phishing.
- Số vụ đăng nhập trái phép thành công sau khi có MFA.
- Tuổi phiên và tỷ lệ session/token bị thu hồi đúng khi có sự cố.

**Không chỉ đo “100% tài khoản bật MFA”.** Tỷ lệ ấy không nói rõ phương thức yếu hay mạnh, liệu có đường bypass, hoặc một tài khoản dùng session tồn tại lâu không được yêu cầu xác thực lại.

## 15. Bài tập thực hành: phân tích và thiết kế kiểm soát mà không cần phần mềm riêng

Bài tập dùng tình huống giả định. **Không cần thử đăng nhập tài khoản thật của người khác, không thu thập mật khẩu và không yêu cầu người học chia sẻ OTP/recovery code.**

### Bài 1 — Phân loại sự cố mật khẩu

Phân loại từng tình huống thành *lộ*, *dùng lại*, *dò online*, *spraying*, *dò offline* hoặc *khôi phục bị lạm dụng*. Một tình huống có thể thuộc nhiều nhóm.

| Tình huống | Câu trả lời của người học |
|---|---|
| Một người nhập mật khẩu vào website giả mạo | … |
| Mật khẩu từ dịch vụ A được thử ở dịch vụ B | … |
| Nhiều user nhận thông báo sai mật khẩu với một vài ứng viên phổ biến | … |
| Database password hashes bị trộm; kẻ tấn công thử đoán ngoài hệ thống | … |
| Helpdesk bỏ MFA sau cuộc gọi chưa xác minh | … |
| Mật khẩu nằm trong bản chụp màn hình ticket | … |

**Đáp án định hướng:** phishing = lộ; thử mật khẩu A tại B = dùng lại + credential stuffing; thử ít mật khẩu trên nhiều tài khoản = password spraying; thử trên hash bị đánh cắp = dò offline; reset helpdesk thiếu kiểm soát = recovery bypass; ảnh chụp ticket = lộ bí mật qua quy trình vận hành.

### Bài 2 — Hai bước hay đa yếu tố?

Xác định yếu tố và mức độ bảo vệ của từng phương án:

1. Mật khẩu + câu hỏi “Bạn sinh ở đâu?”.
2. Mật khẩu + mã TOTP từ ứng dụng xác thực.
3. Mật khẩu + mã OTP nhận qua email mà tài khoản email dùng cùng mật khẩu.
4. Dùng passkey với khóa riêng và xác minh PIN/sinh trắc trên thiết bị.
5. Một mã SMS dùng để khôi phục tài khoản quản trị mà không kiểm tra thêm.

**Gợi ý:** (1) hai bước cùng loại “biết”; (2) thường là MFA; (3) tính độc lập yếu nếu email cũng bị chiếm; (4) có thể là cơ chế passwordless mạnh, kiểm tra chuẩn và user verification; (5) là đường recovery yếu, không thể lấy sự hiện diện của mã SMS làm bằng chứng đủ bảo vệ tài khoản quản trị.

### Bài 3 — Mô hình đe dọa theo lớp

Tạo sơ đồ cho một tài khoản email giả định. Đánh dấu:

- Nơi người dùng nhập hoặc tạo mật khẩu.
- Nơi dịch vụ xác minh mật khẩu.
- Nơi authenticator thứ hai được đăng ký và chứng minh.
- Lúc hệ thống phát hành session.
- Đường thay authenticator, reset password và khôi phục tài khoản.
- Log và thông báo gửi khi có sự kiện rủi ro.

Sau đó chỉ ra **ít nhất ba con đường** kẻ tấn công có thể cố đi vòng qua MFA, cùng biện pháp làm giảm từng rủi ro: phishing OTP, chiếm session, social engineering helpdesk, SIM swap hoặc malware.

### Bài 4 — Thiết kế chính sách bảo vệ một tổ chức nhỏ

Giả định tổ chức có 60 nhân viên, 4 quản trị viên, email doanh nghiệp, dịch vụ lưu trữ và ứng dụng công việc:

1. Xác định hệ thống có tác động cao và tài khoản quản trị.
2. Đề xuất phương thức MFA ưu tiên cho quản trị viên, phương thức cho người dùng phổ thông và đường nâng cấp theo giai đoạn.
3. Thiết kế quy trình thêm authenticator, mất thiết bị và khôi phục không phụ thuộc duy nhất vào cuộc gọi.
4. Xác định ba chỉ số đo hiệu quả và hai sự kiện cần cảnh báo.
5. Viết hướng dẫn một trang cho nhân viên khi thấy push bất ngờ hoặc email yêu cầu mã OTP.
6. Phân tích rủi ro của việc cho phép “Remember this device” vô thời hạn.
7. Nêu cách rà soát phiên đăng nhập và ứng dụng bên thứ ba khi mật khẩu bị lộ.

### Bài 5 — Quyết định kiểm soát theo tình huống

| Dấu hiệu | Quyết định nên cân nhắc | Vì sao? |
|---|---|---|
| Mật khẩu bị lộ trong một vụ breach | Đổi mật khẩu dùng lại; rà soát session; bật MFA | Cắt đường reuse và login chỉ bằng mật khẩu |
| Có nhiều login failure trên nhiều tài khoản | Giám sát spraying; tăng throttling theo rủi ro | Khóa theo từng tài khoản có thể chưa đủ |
| Người dùng nhận push ngoài ý muốn | Từ chối, báo cáo, kiểm tra phiên/credential | Tránh MFA fatigue |
| Tài khoản email chính chỉ dùng SMS OTP | Nâng lên passkey/security key nếu được hỗ trợ | Giảm rủi ro SIM swap và phishing |
| Helpdesk có thể tắt MFA chỉ qua điện thoại | Thiết kế lại xác minh khôi phục và audit | Đường bypass có thể phủ định MFA |
| Session bị chiếm | Revoke session/token, điều tra thiết bị và quyền | Đổi password/MFA thôi có thể chưa đủ |

**Tiêu chí đạt:** giải thích đúng cả ba nhóm nguyên nhân mật khẩu mất an toàn; phân biệt hai bước với đa yếu tố; chỉ ra được MFA giảm rủi ro login nhưng không chống mọi cuộc tấn công; đề xuất được phương thức chống phishing, recovery an toàn và bảo vệ phiên theo mức rủi ro.

## 16. Tổng kết và nguồn tham khảo

Mật khẩu có ba nhược điểm lớn: **có thể bị sao chép khi lộ**, **có thể tạo hiệu ứng dây chuyền khi dùng lại**, và **có thể bị đoán khi yếu hoặc bị thử có hệ thống**. Cả ba nhóm nguy cơ đều chỉ ra rằng một chuỗi bí mật do người dùng biết **không phải bằng chứng đủ mạnh trong mọi hoàn cảnh**.

**MFA bổ sung một bằng chứng xác thực thuộc loại khác hoặc một authenticator đa yếu tố**, làm cho việc biết mật khẩu thôi chưa đủ để chiếm tài khoản. Nhưng không phải mọi MFA ngang nhau: OTP và push thông thường vẫn có thể bị phishing, còn FIDO2/WebAuthn/passkeys được thiết kế để chống phishing nhờ ràng buộc tên miền và mật mã khóa công khai.

Để bảo vệ tài khoản thực sự, hãy kết hợp **mật khẩu duy nhất, phương thức MFA thích hợp, bảo vệ thiết bị, giới hạn dò, bảo mật phiên, khôi phục an toàn và giám sát sự kiện**. Cách tiếp cận nhiều lớp đó áp dụng cho mọi môi trường số, không phụ thuộc ngôn ngữ lập trình hoặc hệ thống cụ thể.

### Tài liệu tham khảo đáng tin cậy

- [NIST SP 800-63B — Digital Identity Guidelines: Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): nguyên tắc xác thực, authenticator, các mức bảo đảm và quản lý vòng đời.
- [CISA — More than a Password / Turn On MFA](https://www.cisa.gov/secure-our-world/turn-mfa): lợi ích của MFA, lựa chọn phương thức và bảo vệ người dùng.
- [CISA — Implementing Phishing-Resistant MFA](https://www.cisa.gov/resources-tools/resources/implementing-phishing-resistant-mfa): định hướng ưu tiên xác thực chống phishing.
- [OWASP Cheat Sheet — Multifactor Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): lựa chọn yếu tố, threat model, reset và recovery.
- [OWASP Cheat Sheet — Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): mật khẩu, credential attacks, login throttling và kiểm soát đăng nhập.
- [OWASP Cheat Sheet — Credential Stuffing Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): phân biệt credential stuffing, spraying và cách phòng vệ.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): nguyên lý passkeys, trải nghiệm người dùng và hệ sinh thái FIDO.

