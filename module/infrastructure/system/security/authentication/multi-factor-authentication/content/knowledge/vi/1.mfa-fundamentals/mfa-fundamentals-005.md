# MFA, xác thực không mật khẩu và giới hạn bảo vệ

Một mật khẩu mạnh vẫn có thể bị đánh cắp qua trang đăng nhập giả mạo, mã độc, rò rỉ dữ liệu hoặc việc người dùng tái sử dụng mật khẩu. **Xác thực đa yếu tố (Multi-Factor Authentication – MFA)** bổ sung một hoặc nhiều bằng chứng xác thực thuộc các loại khác nhau, giúp giảm khả năng kẻ tấn công chiếm tài khoản chỉ bằng một thông tin đã lộ. Tuy nhiên, MFA không phải “lá chắn tuyệt đối”: một số phương thức vẫn có thể bị lừa lấy mã, bị ép chấp thuận hoặc bị vượt qua qua phiên đăng nhập và kênh khôi phục.

Ở chiều khác, **xác thực không mật khẩu (passwordless authentication)** loại bỏ yêu cầu người dùng nhập mật khẩu trong một luồng đăng nhập cụ thể. Passwordless không tự đồng nghĩa với MFA, và MFA không nhất thiết là passwordless. Hai khái niệm giải quyết những vấn đề liên quan nhưng **không trùng nhau**.

Bài này thuộc chương **Nền tảng xác thực đa yếu tố** trong nội dung bảo mật hệ thống nói chung. Nội dung độc lập với ngôn ngữ lập trình, sản phẩm hay nhà cung cấp: người học có thể dùng các nguyên lý ở đây khi đánh giá tài khoản cá nhân, hệ thống doanh nghiệp, cổng quản trị, thiết bị di động và dịch vụ trực tuyến.

> **Thông điệp chính:** Hãy đánh giá một cơ chế xác thực bằng **các yếu tố thực sự tham gia**, **khả năng chống giả mạo/phishing**, **cách quản lý phiên đăng nhập**, và **độ an toàn của đăng ký – khôi phục – thu hồi**, chứ không chỉ bằng nhãn “MFA” hay “passwordless”.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích khác nhau giữa **xác định danh tính, xác thực, phân quyền và phiên đăng nhập**.
- Nhận diện các nhóm yếu tố xác thực: **điều biết, điều sở hữu và đặc điểm vốn có**.
- Phân biệt MFA, 2FA, xác minh hai bước, passwordless và phishing-resistant MFA.
- Đánh giá ưu nhược điểm của SMS OTP, email OTP, TOTP, push, khóa bảo mật và passkeys.
- Hiểu nguyên tắc nền tảng của FIDO2/WebAuthn: khóa bất đối xứng, thử thách, ràng buộc với dịch vụ và xác minh người dùng tại thiết bị.
- Giải thích tại sao **passkey có thể là passwordless và đồng thời cung cấp nhiều yếu tố**, nhưng không phải mọi phương thức passwordless đều đáp ứng MFA.
- Nhận biết giới hạn khi đối mặt với phishing thời gian thực, chiếm phiên, mã độc trên thiết bị, lừa bộ phận hỗ trợ và quy trình khôi phục yếu.
- Thiết kế các nguyên tắc tối thiểu cho đăng ký MFA, thiết bị dự phòng, khôi phục, chuyển thiết bị, giám sát và thu hồi quyền.
- Chọn phương thức phù hợp cho từng mức rủi ro mà không coi một giải pháp là tối ưu cho mọi đối tượng.

## 2. Trước MFA: bốn khái niệm thường bị trộn lẫn

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Identification – khai báo định danh** | “Bạn tuyên bố mình là ai?” | Nhập tên tài khoản hoặc địa chỉ email |
| **Authentication – xác thực** | “Bạn chứng minh được quyền kiểm soát danh tính đó không?” | Mật khẩu, TOTP, passkey |
| **Authorization – phân quyền** | “Sau khi xác thực, bạn được phép làm gì?” | Xem hóa đơn, quản lý người dùng, thay cấu hình |
| **Session management – quản lý phiên** | “Hệ thống duy trì trạng thái đã xác thực thế nào?” | Session cookie, token, thời hạn và khả năng thu hồi |

Một dịch vụ có thể dùng MFA rất tốt nhưng vẫn có lỗ hổng **phân quyền**: người đăng nhập hợp lệ vẫn đọc được dữ liệu của tài khoản khác do kiểm soát truy cập sai. Ngược lại, một token phiên bị đánh cắp có thể cho phép truy cập mà kẻ tấn công **không cần thực hiện lại MFA** nếu hệ thống chấp nhận token đó.

```mermaid
flowchart LR
    A["Khai báo danh tính"] --> B["Xác thực<br/>password/MFA/passkey"]
    B --> C["Tạo phiên đăng nhập"]
    C --> D["Kiểm tra quyền<br/>trên từng tài nguyên"]
    D --> E["Thao tác được phép"]
```

**MFA bảo vệ chủ yếu tại điểm xác thực và một số thời điểm xác thực lại**. Nó không thay thế kiểm tra quyền tại mỗi yêu cầu, bảo vệ phiên, an toàn thiết bị hay quy trình ứng cứu sự cố.

## 3. “Yếu tố” trong MFA là gì?

Yếu tố xác thực là **loại bằng chứng** cho thấy người đang đăng nhập có quyền đối với một danh tính.

| Nhóm yếu tố | Tên thường dùng | Ví dụ | Rủi ro đáng chú ý |
| --- | --- | --- | --- |
| **Điều bạn biết** | Knowledge | Mật khẩu, PIN, câu trả lời bí mật | Bị đoán, lộ, ghi lại hoặc lừa cung cấp |
| **Điều bạn sở hữu/kiểm soát** | Possession | Khóa bảo mật vật lý, ứng dụng chứa khóa OTP, thiết bị có private key | Mất thiết bị, chiếm quyền, sao chép hoặc chuyển quyền sở hữu |
| **Đặc điểm của bạn** | Inherence | Dấu vân tay, khuôn mặt, đặc điểm sinh trắc học phù hợp | Giả mạo cảm biến, sai số, khó thay thế nếu dữ liệu sinh trắc lộ |

**Một số điểm phải nhớ:**

1. **Hai mật khẩu** vẫn là hai bằng chứng thuộc nhóm *điều biết*, không tự thành MFA.
2. **Mật khẩu + câu hỏi bí mật** cũng thường là hai yếu tố cùng loại, không đủ để gọi là MFA chỉ vì có hai màn hình.
3. **Mật khẩu + mã từ ứng dụng TOTP trên thiết bị** là mô hình MFA phổ biến: điều biết kết hợp với quyền kiểm soát một thiết bị/bí mật OTP.
4. **Mật khẩu + mã gửi qua SMS** thường được xem là dạng MFA phổ biến, nhưng yếu hơn những phương thức có ràng buộc mật mã với dịch vụ; khả năng kiểm soát số điện thoại có nhiều rủi ro.
5. **Vân tay dùng để mở khóa điện thoại** không tự chứng minh website đã thực hiện MFA. Cần xem điện thoại có thực sự chứng minh một khóa xác thực với dịch vụ hay chỉ mở một phiên đã tồn tại.

Sinh trắc học có một tính chất đặc biệt: bạn không dễ “đổi” vân tay như đổi mật khẩu. Trong hệ thống dùng passkey, cảm biến vân tay/khuôn mặt thường **xác minh người dùng ở thiết bị** rồi cho phép thiết bị sử dụng khóa mật mã; dịch vụ thường **không nhận ảnh khuôn mặt hay mẫu vân tay thô** qua giao thức WebAuthn. Điều này khác với các hệ thống sinh trắc học tập trung tự thu thập và xử lý ảnh/dữ liệu sinh trắc.

### Yếu tố phải đủ độc lập về mặt rủi ro

MFA chỉ có giá trị khi kẻ tấn công không dễ đánh bại tất cả các yếu tố bằng **cùng một sự kiện**. Ví dụ, nếu cả mật khẩu lẫn mã xác thực đều được ghi vào một tệp không mã hóa, đánh cắp tệp ấy có thể làm cả hai mất ý nghĩa. Nếu một thiết bị đã bị mã độc kiểm soát hoàn toàn, việc “hai yếu tố đều nằm trên thiết bị” cần được đánh giá theo cơ chế bảo vệ khóa và phạm vi tấn công, chứ không chỉ đếm số bước nhập.

**Một thiết bị không nhất thiết bằng một yếu tố.** Thiết bị có thể chứa khóa mật mã và yêu cầu người dùng nhập PIN hoặc xác minh sinh trắc tại chỗ để dùng khóa; một authenticator như vậy có thể đáp ứng mô hình đa yếu tố ngay trong một thao tác.

## 4. MFA, 2FA và xác minh hai bước

- **MFA (Multi-Factor Authentication):** sử dụng bằng chứng từ **ít nhất hai loại yếu tố** theo yêu cầu của cơ chế xác thực.
- **2FA (Two-Factor Authentication):** trường hợp MFA gồm **hai yếu tố**.
- **Two-step verification – xác minh hai bước:** mô tả **số bước trong giao diện**. Hai bước không nhất thiết tương ứng hai loại yếu tố.
- **Step-up authentication – xác thực tăng cường:** yêu cầu xác thực mạnh hơn khi thực hiện thao tác rủi ro cao hoặc khi điều kiện thay đổi.

Ví dụ một website yêu cầu nhập mật khẩu rồi hỏi câu trả lời bí mật. Đó là **hai bước**, nhưng về bản chất có thể vẫn là **một loại yếu tố**. Một website khác dùng passkey: người dùng chỉ thực hiện một nghi thức đăng nhập, thiết bị kiểm tra PIN/vân tay và ký thử thách. Về bảo đảm kỹ thuật, đây có thể là **nhiều yếu tố trong một luồng xác thực**.

Đừng chỉ hỏi “người dùng phải bấm mấy lần?” Hãy hỏi **server đã nhận những bằng chứng nào và mỗi bằng chứng chống lại kiểu tấn công nào**.

## 5. Passwordless và MFA là hai trục độc lập

**Passwordless** mô tả việc đăng nhập **không đòi nhập mật khẩu tài khoản truyền thống** trong luồng đó. **MFA** mô tả số loại yếu tố và bằng chứng bảo vệ. Một hệ thống có thể thuộc bất kỳ ô nào trong ma trận:

|  | **Không đáp ứng MFA** | **Có MFA** |
| --- | --- | --- |
| **Có mật khẩu** | Mật khẩu duy nhất | Mật khẩu + ứng dụng TOTP; mật khẩu + khóa FIDO |
| **Không mật khẩu** | Magic link gửi email, một khóa mật mã chỉ yêu cầu hiện diện mà không xác minh người dùng, tùy thiết kế | Passkey có user verification bắt buộc bằng PIN/sinh trắc và bảo vệ khóa sở hữu phù hợp; một cơ chế passwordless đa yếu tố khác |

Đọc ma trận:

- **Mật khẩu + TOTP:** có MFA nhưng vẫn yêu cầu mật khẩu; OTP có thể bị lừa nhập vào trang giả.
- **Mật khẩu + FIDO/WebAuthn:** có MFA và có thể chống phishing tốt hơn vì bằng chứng mật mã gắn với dịch vụ thực.
- **Passkey có user verification (UV):** có thể vừa passwordless vừa đáp ứng xác thực đa yếu tố thông qua **quyền kiểm soát khóa + PIN/sinh trắc tại thiết bị**. Khả năng đáp ứng các mức bảo đảm cụ thể còn phụ thuộc chính sách, authenticator và thuộc tính khóa.
- **Magic link chỉ qua email:** passwordless ở website đích, nhưng không mặc nhiên là MFA hoặc chống phishing. Bảo đảm của nó còn phụ thuộc việc bảo vệ hộp thư và thiết kế liên kết.

**Không phải mọi đăng nhập bằng passkey đều giống nhau.** Nếu một khóa chỉ cần chạm/hiện diện mà **không có yêu cầu user verification**, luồng này có thể chỉ chứng minh **quyền sở hữu khóa**. Khi đánh giá yêu cầu MFA, phải kiểm tra cờ/thuộc tính user verification và chính sách của hệ thống.

## 6. So sánh các phương thức xác thực thường gặp

| Phương thức | Có thể dùng như thế nào? | Chống phishing tại trang giả? | Hạn chế chính |
| --- | --- | --- | --- |
| **Mật khẩu** | Một yếu tố “điều biết” | Không | Rò rỉ, đoán, tái sử dụng, trang giả |
| **SMS OTP** | Bổ sung cho mật khẩu | Không | SIM swap, chiếm số, chuyển hướng tin nhắn, nhập mã vào trang giả |
| **Email OTP/magic link** | Kênh đăng nhập hoặc khôi phục | Không mặc định | Hộp thư bị chiếm, link bị chuyển tiếp, phishing, email không nhất thiết là yếu tố độc lập |
| **TOTP trong authenticator app** | Bổ sung cho mật khẩu | Không | Mã ngắn có thể bị lừa và dùng ngay, seed có thể bị sao chép |
| **HOTP** | Mã OTP theo bộ đếm | Không | Đồng bộ bộ đếm, mã bị lừa, bảo vệ secret |
| **Push approve/deny** | Bổ sung cho mật khẩu | Không mặc định | MFA fatigue, phê duyệt nhầm, tấn công theo ngữ cảnh |
| **Push có number matching** | Yêu cầu đối chiếu số từ yêu cầu đăng nhập | Không tương đương FIDO | Giảm nhấp bừa nhưng vẫn có thể bị lừa trong một luồng phishing tinh vi |
| **Khóa FIDO2/WebAuthn** | Bổ sung mật khẩu hoặc passwordless | **Có** khi xác minh origin/RP đúng | Mất thiết bị, fallback yếu, malware/phiên, cấu hình UV |
| **Passkey đồng bộ** | Passwordless, có thể hỗ trợ nhiều yếu tố | **Có** theo WebAuthn | Tài khoản đồng bộ và khôi phục, chính sách thiết bị, khóa có thể sao chép theo cơ chế nền tảng |
| **Passkey gắn thiết bị** | Passwordless với khóa không xuất sang thiết bị khác | **Có** theo WebAuthn | Mất thiết bị, cần phương án dự phòng, chi phí vận hành |
| **Smart card/chứng thư phù hợp** | Xác thực bằng chứng thư/khóa mật mã | Có thể, tùy giao thức và cách ràng buộc verifier | Quản lý PKI, PIN, thiết bị đọc thẻ, vòng đời chứng thư |
| **Sinh trắc học riêng lẻ** | Xác minh tại thiết bị hoặc hệ thống sinh trắc | Không mặc định | Độ chính xác, giả mạo, privacy và cơ chế chứng minh với dịch vụ |

**Cột chống phishing** nói về việc một bằng chứng đăng nhập có bị tái sử dụng bởi trang giả mạo hay không. Nó **không nói hệ thống không thể bị tấn công qua mọi con đường**. Ngay cả với passkey chống phishing, một session cookie bị đánh cắp hoặc thiết bị đang nhiễm mã độc vẫn là rủi ro khác.

## 7. Luồng MFA truyền thống với mật khẩu và OTP

Ví dụ dịch vụ yêu cầu mật khẩu cộng TOTP:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant S as Dịch vụ
    participant A as Ứng dụng OTP
    U->>S: Nhập tài khoản và mật khẩu
    S-->>U: Yêu cầu mã OTP
    U->>A: Xem mã TOTP hiện tại
    A-->>U: Hiển thị mã dùng một lần
    U->>S: Nhập mã
    S->>S: Kiểm tra mã, hạn và giới hạn thử
    S-->>U: Tạo phiên nếu hợp lệ
```

TOTP phổ biến vì không cần sóng di động hay SMS ở thời điểm sinh mã. Ứng dụng và server chia sẻ một **bí mật được cấp lúc đăng ký** và dùng thời gian để tạo mã thay đổi theo chu kỳ. Tuy nhiên:

1. Mã được nhập vào **giao diện đăng nhập**; người dùng có thể bị lừa nhập vào một trang giống hệt.
2. Nếu kẻ tấn công điều khiển một trang phishing chuyển tiếp thông tin đến dịch vụ thật **ngay lúc đó**, nó có thể sử dụng mã trong cửa sổ hợp lệ.
3. Nếu secret TOTP bị sao chép hoặc rò rỉ, một thiết bị khác có thể tạo mã tương tự.
4. Nếu ứng dụng cho phép nhiều lần thử mã không giới hạn, cơ chế OTP yếu đi đáng kể.

Vì vậy, **TOTP là MFA có giá trị nhưng không phải phishing-resistant MFA**. Nó tăng rào cản so với chỉ mật khẩu, nhưng không tạo ràng buộc mật mã giữa bằng chứng và tên miền của dịch vụ đang đăng nhập.

## 8. Hiểu đúng OTP: mã một lần không có nghĩa không thể bị đánh cắp

### TOTP – Time-based One-Time Password

- Hai phía dùng một secret chung đã đăng ký và tham số thuật toán tương ứng.
- Mã thay đổi theo **bước thời gian** (thường gặp chu kỳ khoảng 30 giây nhưng không phải luật bắt buộc).
- Verifier phải xử lý lệch đồng hồ hợp lý, giới hạn số lần thử và **ngăn dùng lại một OTP đã chấp nhận** trong thời hạn có hiệu lực khi yêu cầu chính sách áp dụng.
- Nếu một tài khoản có nhiều authenticator, phải quản lý secret và vòng đời của từng cái riêng biệt.

### HOTP – HMAC-based One-Time Password

- Dùng **bộ đếm** thay cho đồng hồ.
- Hai phía cần cơ chế đồng bộ hoặc tái đồng bộ bộ đếm phù hợp.
- Là OTP nhưng vẫn có thể bị phishing và dùng lại kịp thời nếu verifier không bảo vệ đúng.

### “Một lần” là thuộc tính kiểm tra ở server

Một mã có thời hạn ngắn nhưng server **cho phép lặp lại nhiều lần sau khi đã chấp nhận** có thể làm giảm bảo đảm an toàn. Tương tự, việc gửi quá nhiều OTP liên tục có thể khiến người dùng nhầm mã hoặc mở thêm đường tấn công khi hệ thống không giới hạn thử và gửi lại.

**Không dùng OTP làm định danh dài hạn hay khóa truy cập tài nguyên.** OTP chỉ phục vụ một nghi thức xác thực được xác định; sau đó việc bảo vệ quyền truy cập thuộc về cơ chế phiên/token và kiểm tra phân quyền.

## 9. SMS, email và push: vì sao phổ biến nhưng không đồng đều về bảo vệ?

### SMS OTP

Ưu điểm là dễ tiếp cận với nhiều người dùng, không đòi cài authenticator app. Điểm yếu là **số điện thoại không phải bằng chứng chắc chắn rằng đúng người đang kiểm soát số**. Một vụ đổi SIM trái phép, chuyển số, lừa nhà mạng hoặc mất thiết bị có thể làm mất quyền kiểm soát OTP. Hệ thống còn phụ thuộc vào viễn thông, chuyển vùng và khả năng nhận tin.

SMS có thể là phương án chuyển tiếp khi chưa triển khai được cách tốt hơn, nhưng **không nên là phương án mạnh nhất duy nhất** cho tài khoản quản trị hoặc tài nguyên rủi ro cao. Khi thêm số điện thoại mới hoặc đổi số, cần cơ chế xác minh và thời gian/thông báo bảo vệ phù hợp.

### Email OTP hoặc magic link

Email có lợi thế là gần như người dùng nào cũng có. Nhưng nếu người dùng bị chiếm hộp thư, kẻ tấn công có thể vừa nhận thông báo vừa nhận link khôi phục. Email cũng dễ bị phishing và link có thể bị chuyển tiếp.

**Email OTP không mặc nhiên là một yếu tố độc lập** với mật khẩu của dịch vụ; nó phụ thuộc vào cách hộp thư được bảo vệ, thiết bị và session email. Trong nhiều thiết kế, email phù hợp hơn như kênh thông báo/khôi phục được tăng cường kiểm soát, không phải bằng chứng MFA mạnh.

### Push notification

Người dùng nhận yêu cầu “Cho phép/Từ chối”. Nếu kẻ tấn công đã biết mật khẩu và liên tục kích hoạt yêu cầu, người dùng có thể mệt mỏi và chấp thuận nhầm (**MFA fatigue/push bombing**).

Các cách giảm nguy cơ gồm:

- Hiển thị **địa điểm và thông tin thiết bị** mang tính hỗ trợ, không coi định vị IP là bằng chứng tuyệt đối.
- Dùng **number matching**, buộc người dùng đối chiếu số hiển thị ở luồng đăng nhập mà họ thực sự khởi xướng.
- Giới hạn yêu cầu lặp, cảnh báo hoạt động đáng ngờ và cho phép người dùng báo “Tôi không yêu cầu”.
- Huấn luyện người dùng **từ chối yêu cầu không do mình khởi tạo**, kể cả khi có vẻ đến từ ứng dụng hợp lệ.

Number matching **giảm** xác suất người dùng chạm nhầm, nhưng **không tạo khả năng chống phishing dựa trên origin** như WebAuthn. Người dùng có thể vẫn bị lừa đọc/nhập số trên một trang giả đang chuyển tiếp quá trình đăng nhập.

## 10. Phishing-resistant MFA nghĩa là gì?

**Phishing-resistant authentication** được thiết kế để một trang hoặc dịch vụ giả mạo **không thể lấy một bằng chứng do người dùng cung cấp rồi sử dụng nó để xác thực với dịch vụ thật** chỉ bằng cách chuyển tiếp các giá trị thường gặp như mật khẩu/OTP.

Một đặc điểm quan trọng là **verifier name binding**: bằng chứng mật mã ràng buộc với định danh của bên xác minh đúng, như relying party ID/tên miền trong WebAuthn hoặc một cơ chế xác thực bằng chứng thư phù hợp. Giao diện đăng nhập giả trên tên miền khác không được quyền yêu cầu cùng chữ ký xác thực cho dịch vụ thật theo cách thông thường.

```text
Mật khẩu + OTP:
  Người dùng có thể gõ secret/mã vào trang giả
  → mã có thể bị kẻ tấn công chuyển tiếp tới trang thật.

FIDO2/WebAuthn được xác minh đúng:
  Trình duyệt/thiết bị gắn yêu cầu với origin + RP ID
  → một trang giả không nhận được chữ ký hợp lệ cho RP thật.
```

**Giới hạn quan trọng:** “Chống phishing” ở đây là bảo vệ **nghi thức xác thực**, không có nghĩa kẻ tấn công không thể chiếm thiết bị, trộm phiên đăng nhập sau khi đã xác thực, lạm dụng OAuth consent, thao túng người dùng trên ứng dụng thật hoặc lợi dụng khôi phục tài khoản yếu.

## 11. FIDO2, WebAuthn và CTAP: vai trò khác nhau

Các thuật ngữ thường gặp:

| Thuật ngữ | Vai trò |
| --- | --- |
| **FIDO2** | Hệ sinh thái các tiêu chuẩn cho xác thực mật mã hiện đại, thường gồm WebAuthn và CTAP |
| **WebAuthn** | API/chuẩn để dịch vụ (relying party) và trình duyệt/client thực hiện đăng ký và xác thực bằng khóa công khai |
| **CTAP** | Giao thức client giao tiếp với authenticator bên ngoài như khóa USB/NFC/Bluetooth, theo phương thức được hỗ trợ |
| **Authenticator** | Thành phần giữ khóa riêng và tạo chữ ký khi các điều kiện xác thực được đáp ứng |
| **Relying Party (RP)** | Website/dịch vụ cần xác minh người dùng |
| **RP ID** | Định danh dịch vụ dùng cho việc ràng buộc khóa, thường liên quan đến tên miền |
| **User Presence (UP)** | Có hành động hiện diện/tương tác như chạm khóa |
| **User Verification (UV)** | Authenticator xác minh người dùng, ví dụ qua PIN hoặc sinh trắc |

**User presence không giống user verification.** Chạm vào khóa chứng minh có tương tác với khóa tại thời điểm đó; nó không nhất thiết cho biết người dùng đã nhập PIN hoặc vượt qua bước kiểm tra sinh trắc. Khi hệ thống yêu cầu MFA hoặc mức bảo đảm cao, chính sách user verification phải được cấu hình và **thực sự được kiểm tra ở phía verifier**.

## 12. Passkey hoạt động thế nào?

Passkey thường là một thông tin xác thực WebAuthn/FIDO dùng cặp khóa bất đối xứng, với khóa riêng được authenticator bảo vệ và khóa công khai đăng ký ở dịch vụ.

### Bước A — Đăng ký

1. Người dùng đã có một ngữ cảnh đăng ký đủ tin cậy và yêu cầu tạo passkey cho tài khoản.
2. Dịch vụ gửi thử thách cùng thông tin RP cho client.
3. Authenticator tạo hoặc cấp một credential dùng cặp khóa cho RP phù hợp.
4. Thiết bị thực hiện bước xác minh người dùng nếu chính sách yêu cầu (PIN/sinh trắc).
5. Dịch vụ nhận **khóa công khai, credential ID và metadata liên quan**, sau đó lưu để xác thực ở các lần sau.

### Bước B — Đăng nhập

1. Người dùng tới **đúng dịch vụ**, chẳng hạn `https://accounts.example.org` (tên miền minh họa).
2. Dịch vụ phát thử thách mới và yêu cầu credential đã đăng ký.
3. Trình duyệt/thiết bị ràng buộc yêu cầu với **origin và RP ID**.
4. Authenticator thực hiện user presence/user verification theo yêu cầu rồi **ký dữ liệu xác thực** bằng khóa riêng.
5. Dịch vụ xác minh chữ ký bằng **khóa công khai đã lưu**, cùng thử thách, origin, RP ID và các flags/chính sách liên quan.
6. Nếu hợp lệ, dịch vụ tạo phiên với phạm vi và thời hạn được phép.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Trình duyệt / Client
    participant K as Authenticator / Passkey
    participant R as Dịch vụ (RP)
    U->>B: Mở đúng tên miền đăng nhập
    B->>R: Bắt đầu xác thực
    R-->>B: Challenge mới + RP context
    B->>K: Yêu cầu xác thực cho RP này
    K->>U: PIN / sinh trắc nếu UV bắt buộc
    U-->>K: Xác minh tại thiết bị
    K-->>B: Chữ ký và dữ liệu authenticator
    B->>R: Kết quả WebAuthn
    R->>R: Kiểm tra chữ ký, challenge, RP ID, origin, UV
    R-->>B: Phiên đăng nhập khi hợp lệ
```

**Không có mật khẩu tài khoản được nhập hoặc gửi lên dịch vụ trong luồng passwordless đúng nghĩa.** Khóa riêng thông thường không được xuất ra cho RP; dịch vụ dùng khóa công khai để xác minh chữ ký. Bản thân WebAuthn là một giao thức xác thực, **không thay thế quản lý phiên hoặc phân quyền sau đăng nhập**.

### Vì sao passkey chống phishing tốt hơn OTP?

Ở luồng OTP, người dùng có thể đọc mã và nhập nó vào trang giả. Trong WebAuthn, **client/authenticator gắn việc ký với RP**, nên một trang giả trên tên miền khác không thể chỉ nói “hãy ký cho dịch vụ thật” rồi nhận kết quả mà dịch vụ thật chấp nhận, nếu client và verifier tuân thủ đúng quy tắc WebAuthn.

Hiệu quả này phụ thuộc việc dịch vụ **kiểm tra challenge, origin, RP ID, chữ ký, UV/UP theo chính sách** và không mở lối đăng nhập dự phòng yếu cho cùng tài khoản.

## 13. Passkey đồng bộ và passkey gắn thiết bị

Passkeys thường được phân loại theo cách bảo quản và di chuyển khóa:

| Đặc điểm | **Passkey đồng bộ (syncable)** | **Passkey gắn thiết bị (device-bound)** |
| --- | --- | --- |
| Vị trí khóa | Có thể đồng bộ qua hệ sinh thái quản lý credential được hỗ trợ | Giữ trên authenticator/thiết bị được chỉ định, thường không xuất khóa |
| Khôi phục khi đổi thiết bị | Thuận tiện hơn nếu tài khoản đồng bộ được khôi phục an toàn | Cần thiết bị dự phòng hoặc quy trình đăng ký lại có kiểm soát |
| Trải nghiệm | Thuận tiện với cá nhân, nhiều thiết bị | Phù hợp yêu cầu kiểm soát phần cứng chặt chẽ hơn |
| Rủi ro chính | Tài khoản đồng bộ, quy trình khôi phục và sự phụ thuộc nhà cung cấp | Mất/hỏng thiết bị hoặc thiếu thiết bị dự phòng |
| Chứng minh tính không xuất khóa | Không thể mặc định coi khóa không xuất được | Có thể đáp ứng yêu cầu đó nếu authenticator/chính sách thật sự hỗ trợ |

**Cả hai loại đều có thể chống phishing** khi dùng đúng WebAuthn; khác biệt chính không nằm ở chỗ ký có ràng buộc RP hay không, mà ở **vòng đời và khả năng xuất/đồng bộ của khóa**.

Một passkey đồng bộ vẫn cần đánh giá chính sách bảo vệ tài khoản cloud, xác minh người dùng, chuyển thiết bị và khôi phục. Với yêu cầu bảo đảm rất cao, tổ chức có thể yêu cầu **credential gắn thiết bị trên phần cứng bảo vệ khóa**, thậm chí yêu cầu thiết bị đã được quản lý/attest theo quy định.

### Passkey trên điện thoại và đăng nhập ở máy khác

Một số hệ sinh thái cho phép dùng passkey trên điện thoại để xác thực đăng nhập ở máy tính khác thông qua một luồng kết nối gần, quét mã hoặc cơ chế được nền tảng hỗ trợ. **Quét QR không phải tự thân là một yếu tố xác thực**; bảo đảm đến từ quy trình xác thực bằng khóa, xác minh người dùng và ràng buộc với dịch vụ đích. Cần cảnh giác các QR giả và các luồng chuyển hướng không rõ nguồn.

## 14. Khi nào một passkey được coi là MFA?

Phải xem passkey đang chứng minh những gì:

- **Quyền kiểm soát private key:** yếu tố thuộc nhóm sở hữu/kiểm soát authenticator.
- **PIN hoặc sinh trắc tại authenticator:** bước user verification có thể bổ sung yếu tố biết hoặc đặc điểm vốn có.
- **Verifier kiểm tra UV:** dịch vụ phải yêu cầu và kiểm tra bằng chứng user verification, không chỉ hiển thị yêu cầu trên giao diện.

Khi một authenticator chứng minh quyền kiểm soát khóa mật mã và yêu cầu PIN/sinh trắc tại thiết bị, nó có thể hoạt động như **multi-factor cryptographic authenticator** theo khuôn khổ đánh giá phù hợp. Dù vậy, **không nên suy từ chữ “passkey” rằng mọi lần đăng nhập đều mặc nhiên đạt mức bảo đảm cụ thể**.

Một số trường hợp cần tách:

1. **Passkey + UV được yêu cầu và xác minh:** passwordless, có thể đáp ứng mô hình đa yếu tố.
2. **Khóa bảo mật chỉ chạm (UP), không UV, không mật khẩu bổ sung:** có thể chỉ là xác thực một yếu tố sở hữu.
3. **Mật khẩu + khóa bảo mật chỉ chạm:** hai nhóm bằng chứng (mật khẩu + khóa), có thể đáp ứng MFA dù thao tác trên khóa không có PIN.
4. **Passkey được đồng bộ nhưng chính sách đòi khóa không thể xuất:** trải nghiệm passwordless/phishing resistant vẫn chưa đủ để đáp ứng một yêu cầu phần cứng cụ thể.

**Mức bảo đảm không phải tính từ số lần người dùng bấm.** Tính chất của authenticator, cơ chế lưu khóa, UV, chính sách đăng ký/khôi phục và verifier phải được đánh giá cùng nhau.

## 15. Phân biệt “chống phishing” với “chống mọi kiểu chiếm tài khoản”

Một cơ chế có thể mạnh đối với **phishing lấy thông tin đăng nhập** nhưng vẫn yếu ở khâu khác.

| Mối đe dọa | Mật khẩu + TOTP | Passkey/WebAuthn đúng chuẩn | Kiểm soát bổ sung |
| --- | --- | --- | --- |
| Trang giả lấy mật khẩu | Giảm rủi ro so với chỉ mật khẩu, nhưng có thể bị lấy cả OTP | Chống tái sử dụng chữ ký ở origin khác | Chặn trang giả, cảnh báo phishing |
| Phishing chuyển tiếp thời gian thực | OTP có thể bị dùng ngay | Ràng buộc RP làm khó kiểu chuyển tiếp chứng thực WebAuthn thông thường | Bảo vệ phiên và luồng OAuth |
| Tấn công đoán mật khẩu | Thêm rào cản OTP | Không có mật khẩu tài khoản trong luồng passkey | Rate limiting, phát hiện bất thường |
| Đánh cắp session cookie | Có thể bị vượt qua sau login | **Vẫn có thể bị vượt qua sau login** | Cookie/session hardening, reauth, phát hiện chiếm phiên |
| Mã độc có quyền trên thiết bị | Có thể lấy mã/phiên | Có thể lạm dụng phiên hoặc hành động khi người dùng hiện diện | Bảo mật endpoint, cập nhật, cô lập |
| Help desk bị lừa reset MFA | Đường khôi phục yếu có thể bỏ qua MFA | Cũng có thể bị bypass qua recovery yếu | Xác minh phục hồi độc lập, audit |
| Mất điện thoại/khóa | Nguy cơ mất quyền hoặc bị lạm dụng | Nguy cơ mất quyền; PIN/UV và revoke giảm ảnh hưởng | Authenticator dự phòng, revoke |
| Quản trị viên cấp sai quyền | MFA không trực tiếp ngăn | Passkey không trực tiếp ngăn | Authorization, RBAC, review |
| Lỗ hổng ứng dụng sau login | MFA không trực tiếp sửa | Passkey không trực tiếp sửa | Secure development, kiểm tra truy cập |

**Không tồn tại “MFA bật rồi thì hết bị hack”.** MFA là một lớp trong chiến lược bảo vệ danh tính, phiên, thiết bị, dữ liệu và quy trình vận hành.

## 16. Chiếm phiên: giới hạn dễ bị bỏ qua của MFA

Sau khi người dùng xác thực thành công, dịch vụ thường phát **session cookie hoặc token**. Những giá trị này là bằng chứng phiên: chúng giúp dịch vụ nhận biết một loạt yêu cầu tiếp theo mà không buộc người dùng thực hiện MFA mỗi lần bấm.

Nếu kẻ tấn công lấy được cookie/token phiên hợp lệ và dịch vụ chấp nhận nó, **yêu cầu tiếp theo có thể không đi qua MFA**. Đây là một giới hạn cơ bản, kể cả với passkey.

### Các cơ chế phòng vệ ở lớp phiên

- Dùng kết nối HTTPS/TLS đúng chuẩn để bảo vệ dữ liệu khi truyền.
- Cấu hình cookie an toàn (ví dụ `Secure`, `HttpOnly`, `SameSite` khi thích hợp) và kiểm soát XSS/CSRF.
- Có thời hạn phiên và timeout không hoạt động phù hợp với rủi ro.
- Cho phép **đăng xuất khỏi tất cả thiết bị** và thu hồi phiên/token khi có nghi ngờ.
- Theo dõi thay đổi bất thường về thiết bị, hành vi và địa điểm ở mức hỗ trợ quyết định rủi ro.
- Yêu cầu **reauthentication/step-up** khi thêm authenticator, đổi kênh khôi phục, rút tài sản lớn hoặc làm thao tác quản trị nhạy cảm.
- Khi khả thi, sử dụng cơ chế **ràng buộc token/phiên với thiết bị hoặc chứng minh quyền sở hữu khóa**, thay vì chỉ dựa trên bearer token dễ dùng lại.

**Cookie flags không thay thế xử lý lỗ hổng ứng dụng.** `HttpOnly` giảm khả năng script đọc cookie, nhưng nếu trang bị XSS, mã độc có thể vẫn hành động trong phiên hợp lệ. Tương tự, ràng buộc phiên và phát hiện thiết bị bất thường không tự ngăn mọi hành vi lạm dụng.

## 17. Mã độc trên thiết bị và sự khác nhau giữa xác thực với hành động

Một máy bị mã độc kiểm soát có thể:

1. Đọc thông tin người dùng đang xem hoặc nhập.
2. Gây ra thao tác trong một phiên đã được xác thực.
3. Tác động đến trình duyệt hoặc ứng dụng đang đăng nhập.
4. Lạm dụng quyền mà người dùng thật đang có.

Ngay cả khi private key của passkey không thể xuất khỏi phần cứng, kẻ tấn công trên thiết bị vẫn có thể cố lợi dụng **phiên đã mở** hoặc khiến người dùng phê duyệt thao tác không mong muốn. Khả năng đánh cắp private key và khả năng **lạm dụng phiên hợp lệ** là hai chuyện khác nhau.

Với các thao tác có giá trị cao, nên cân nhắc **xác nhận giao dịch có ngữ cảnh**: hiển thị rõ tài khoản đích, số tiền hoặc quyền sắp cấp, buộc người dùng xem lại và xác minh theo chính sách. Một thao tác “Approve” chung chung không đủ để chứng minh người dùng đã đồng ý với nội dung giao dịch nếu giao diện/thiết bị không đáng tin.

## 18. Khôi phục tài khoản là đường vòng của MFA

Một hệ thống yêu cầu khóa FIDO2 cho đăng nhập nhưng lại cho phép **“Quên khóa? Chỉ cần mã email”** để thay thế hoàn toàn yếu tố mạnh có thể có bảo đảm thấp hơn nhiều so với giao diện đăng nhập chính.

Các đường vòng thường gặp:

- Đặt lại mật khẩu bằng email nhưng **tự bỏ MFA** ngay sau reset.
- Bộ phận hỗ trợ xóa MFA chỉ dựa vào tên, ngày sinh hoặc thông tin công khai.
- Cho phép thêm số điện thoại mới mà không xác thực lại hoặc thông báo tới kênh độc lập.
- Cho phép tạo thêm passkey/thiết bị tin cậy bằng một phiên cũ bị đánh cắp.
- Mã khôi phục được lưu cùng mật khẩu hoặc tự động gửi đến kênh đã bị chiếm.
- Không thu hồi authenticator cũ sau khi thay thiết bị hoặc chấm dứt sử dụng tài khoản.

**Đường khôi phục mạnh đến đâu là một phần của bảo đảm xác thực.** Nếu mọi tài khoản có thể dễ dàng hạ cấp về SMS/email, khả năng chống phishing của passkey có thể bị suy yếu nghiêm trọng ở cấp **toàn bộ vòng đời tài khoản**.

### Một quy trình khôi phục tốt cần gì?

1. Phương thức dự phòng được đăng ký trước, chẳng hạn **khóa bảo mật thứ hai hoặc passkey dự phòng được phép**.
2. Xác minh sở hữu tài khoản theo mức rủi ro, không chỉ dựa vào thông tin dễ tìm hoặc kênh đang bị nghi ngờ.
3. Thời gian chờ, bước phê duyệt bổ sung hoặc kiểm tra nhân viên đối với tài khoản rủi ro cao khi chính sách yêu cầu.
4. Thông báo qua **kênh độc lập** khi khôi phục hoặc thay đổi MFA.
5. Tạm hạn chế thao tác nhạy cảm sau khôi phục nếu phù hợp.
6. Ghi log ai yêu cầu, ai phê duyệt, phương thức cũ/mới và thiết bị được thêm/bỏ.
7. Thu hồi phiên và authenticator không còn tin cậy.

Không biến khôi phục thành một chuỗi quá khó khiến người dùng buộc phải tìm đường tắt không an toàn; cần thiết kế quy trình **vừa chắc chắn vừa có khả năng hỗ trợ thực tế**.

## 19. Đăng ký MFA/passkey đúng cách

**Enrollment (đăng ký authenticator)** là bước gắn một yếu tố mới vào tài khoản. Đây có thể là lúc kẻ tấn công tìm cách chiếm quyền lâu dài nếu đã vào được phiên đăng nhập tạm thời.

Một luồng đăng ký đáng tin nên:

| Bước | Mục đích bảo vệ |
| --- | --- |
| Xác định người dùng đã xác thực đủ mạnh | Tránh người lạ tự gắn thiết bị vào tài khoản |
| Yêu cầu step-up trước khi thêm yếu tố mới | Hạn chế phiên bị đánh cắp tự chiếm tài khoản |
| Tạo challenge mới, có hạn và gắn với tài khoản/luồng | Ngăn việc tái sử dụng chứng thực từ lần khác |
| Xác minh authenticator hoạt động | Tránh lưu yếu tố dự phòng chưa kiểm tra |
| Ghi rõ thiết bị/phương thức và thời điểm | Hỗ trợ rà soát/thu hồi |
| Gửi thông báo đăng ký qua kênh hiện hữu | Phát hiện đăng ký trái phép |
| Cho phép hủy/thu hồi yếu tố vừa thêm | Có cách khắc phục khi đăng ký sai |

Với TOTP, mã/QR chứa secret cấp ban đầu phải được xử lý như **bí mật nhạy cảm**: không in vào log, không gửi qua kênh công khai, không lưu lâu trong nơi chia sẻ. Với WebAuthn, cần kiểm tra các thuộc tính của credential được đăng ký, chính sách user verification và xử lý phù hợp khi authenticator thay đổi.

## 20. Thiết bị dự phòng, đổi máy và ngừng sử dụng

MFA mạnh mà không có phương án mất thiết bị có thể khiến chủ tài khoản bị khóa vĩnh viễn. Ngược lại, phương án dự phòng quá yếu sẽ thành đường tấn công mới.

**Đối với cá nhân:**

- Đăng ký ít nhất một cách dự phòng phù hợp với dịch vụ và mức rủi ro, nếu dịch vụ cho phép.
- Lưu mã khôi phục tại nơi riêng, được bảo vệ, không chung với mật khẩu/thiết bị đang cần khôi phục.
- Kiểm tra khả năng khôi phục trước khi đổi hoặc bán thiết bị.
- Khi mất thiết bị: đăng nhập từ phương thức còn tin cậy, thu hồi authenticator/phiên cũ và rà soát hoạt động.

**Đối với tổ chức:**

- Có quy trình cấp, thay, chuyển và thu hồi khóa cho nhân viên.
- Duy trì phương thức dự phòng phù hợp cho tài khoản quản trị quan trọng, tránh một điểm lỗi duy nhất.
- Khi nhân sự rời tổ chức, thu hồi các authenticator, session, API tokens và quyền truy cập có liên quan.
- Rà soát passkey được đồng bộ vào tài khoản cá nhân hay tài khoản do tổ chức quản lý theo chính sách.
- Có cơ chế khôi phục khẩn cấp được bảo vệ chặt, phân quyền và kiểm toán, không dùng tài khoản “cửa sau” không được kiểm soát.

**Xóa một khóa khỏi giao diện tài khoản thường có nghĩa dịch vụ không chấp nhận credential đó nữa.** Việc xóa trên server khác với xóa bản sao trên thiết bị hoặc tài khoản đồng bộ; cần hiểu cả hai phía của vòng đời.

## 21. Step-up authentication và MFA theo rủi ro

Không phải mọi thao tác đều cần cùng mức bảo đảm. Một dịch vụ có thể cho phép xem thông tin ít nhạy cảm trong một phiên hiện có, nhưng yêu cầu xác thực lại trước khi:

- Chuyển tiền hoặc thêm người thụ hưởng.
- Đổi email/số điện thoại khôi phục.
- Tắt MFA, xóa passkey hoặc thêm authenticator mới.
- Cấp quyền quản trị, xuất dữ liệu nhạy cảm hoặc đổi chính sách bảo mật.
- Đăng nhập từ thiết bị hoặc ngữ cảnh bất thường.

```mermaid
flowchart TD
    A["Yêu cầu đăng nhập / thao tác"] --> B{"Đánh giá rủi ro"}
    B -->|"Thông thường"| C["Xác thực theo chính sách cơ bản"]
    B -->|"Cao / hành động nhạy cảm"| D["Step-up: bằng chứng mạnh hơn"]
    C --> E["Phiên có quyền phù hợp"]
    D --> F{"Xác thực lại thành công?"}
    F -->|Có| G["Cho phép thao tác trong phạm vi đã xác minh"]
    F -->|Không| H["Từ chối / báo cáo / hỗ trợ khôi phục"]
```

Một bộ máy **risk-based/adaptive authentication** có thể xem tín hiệu thiết bị, vị trí gần đúng, hành vi, IP reputation hoặc lịch sử phiên. Những tín hiệu này chỉ là **đầu vào đánh giá rủi ro**, không tự trở thành yếu tố xác thực độc lập. Kẻ tấn công có thể giả tín hiệu, dùng thiết bị quen thuộc hoặc chiếm một phiên hợp lệ.

**Step-up nên xác thực lại cho đúng tác vụ cần bảo vệ**, nhất là khi người dùng đang chuẩn bị thay đổi MFA, thêm thiết bị hoặc thực hiện giao dịch có giá trị.

## 22. Đánh giá mức bảo đảm: đừng đồng nhất “bật MFA” với một chứng nhận

NIST SP 800-63B mô tả các **Authenticator Assurance Levels (AAL)** nhằm phân loại mức bảo đảm của quá trình xác thực trong những ngữ cảnh áp dụng. Khi sử dụng các mức này, cần đọc **phiên bản tiêu chuẩn và yêu cầu chính xác của lĩnh vực/tổ chức**, không tự gắn nhãn:

| Khái niệm | Ý nghĩa tổng quát |
| --- | --- |
| **AAL1** | Mức bảo đảm thấp hơn, có thể dựa trên một yếu tố theo yêu cầu tiêu chuẩn |
| **AAL2** | Đòi hỏi xác thực đa yếu tố và các kiểm soát được quy định |
| **AAL3** | Mức bảo đảm cao hơn, yêu cầu cụ thể nghiêm ngặt về authenticator mật mã, bảo vệ khóa và các thuộc tính liên quan |

**Không thể kết luận “có passkey = AAL3”.** Một passkey đồng bộ có thể phù hợp với nhiều mục đích bảo vệ, nhưng **khóa có thể xuất/đồng bộ** không tự đáp ứng yêu cầu không xuất khóa của những mức bảo đảm cao. Cũng không thể kết luận “có TOTP = luôn đạt AAL2” mà không xem toàn bộ nghi thức xác thực, quản lý khóa, giới hạn thử, lifecycle và các điều kiện bổ sung.

Đối với hệ thống chịu chuẩn ngành hoặc quy định riêng, hãy đánh giá phương thức xác thực cùng **đăng ký danh tính, phục hồi, phiên, logging, authenticator lifecycle và các yêu cầu thiết bị**. Một nhãn marketing “MFA-enabled” không phải hồ sơ tuân thủ.

## 23. Chọn phương thức cho từng bối cảnh

Không có một phương thức duy nhất phù hợp cho mọi người và mọi tài nguyên. Bảng sau là **gợi ý đánh giá rủi ro**, không thay chính sách ngành hoặc yêu cầu pháp lý.

| Bối cảnh | Phương án nên ưu tiên khi khả thi | Điều cần lưu ý |
| --- | --- | --- |
| Tài khoản email cá nhân quan trọng | Passkey với UV hoặc khóa FIDO2; có dự phòng | Email thường là kênh khôi phục của nhiều tài khoản khác |
| Cổng quản trị hệ thống | Phishing-resistant MFA, ưu tiên khóa được quản lý và quy trình recovery chặt | Session, quyền quản trị, thiết bị và logging quan trọng ngang xác thực |
| Nhân viên sử dụng dịch vụ doanh nghiệp | Passwordless passkey/khóa phù hợp hệ sinh thái thiết bị | MDM, onboarding, offboarding, hỗ trợ mất thiết bị |
| Dịch vụ đại chúng chưa hỗ trợ FIDO | TOTP hoặc push có biện pháp chống mệt mỏi thay vì chỉ mật khẩu | Phải nhận thức rủi ro phishing, thúc đẩy nâng cấp phương thức |
| Người dùng không có smartphone | Khóa bảo mật, smart card hoặc phương án phù hợp khả năng sử dụng | Khả năng tiếp cận, thiết bị dự phòng và chi phí |
| Môi trường có nhiều thiết bị dùng chung | Credential gắn người và cơ chế đăng xuất/thu hồi theo phiên | Không chia sẻ PIN/thiết bị/credential bừa bãi |
| Tài khoản dịch vụ không có người trực tiếp đăng nhập | Chứng thực máy/chứng thư/khóa workload được quản lý | “MFA cho người dùng” không thay cho bảo vệ non-human identity |
| Hệ thống phải hoạt động trong điều kiện hạn chế mạng | Khóa mật mã hoặc TOTP phù hợp thiết kế offline | Đảm bảo đồng bộ thời gian, quy trình dự phòng và khả năng kết nối verifier |

**Đối với tài khoản người dùng có quyền cao**, ưu tiên phương thức chống phishing thay cho OTP có thể bị chuyển tiếp. Nhưng lựa chọn cuối cùng còn phải xét nguồn lực, thiết bị được hỗ trợ, khả năng khôi phục và mức bảo đảm cần đáp ứng.

## 24. Những tình huống minh họa thực tế

### Tình huống A — Tài khoản có mật khẩu và SMS OTP

Một người dùng đã bật SMS OTP nên nghĩ rằng dù nhập mật khẩu vào website giả thì tài khoản sẽ an toàn. Kẻ tấn công đưa ra màn hình yêu cầu mã OTP và chuyển mã tới website thật ngay sau khi người dùng nhập.

**Phân tích:** Đây vẫn là MFA thông thường, nhưng **không chống phishing**. Người dùng cần tránh nhập thông tin tại origin lạ; dịch vụ nên ưu tiên phương thức FIDO/WebAuthn nếu được hỗ trợ, đồng thời giám sát phiên bất thường.

### Tình huống B — Passkey được bật nhưng recovery chỉ dùng email

Một doanh nghiệp yêu cầu passkey để đăng nhập nhưng bộ phận hỗ trợ có thể xóa passkey khi người gọi đọc đúng vài thông tin nhân sự dễ tìm.

**Phân tích:** Bảo vệ đăng nhập chính mạnh, nhưng **quy trình khôi phục có thể tạo đường vòng yếu**. Cần xác minh độc lập hơn, chính sách hỗ trợ, dấu vết phê duyệt và thông báo thay đổi MFA.

### Tình huống C — Nhân viên đã đăng nhập bằng khóa FIDO nhưng máy có mã độc

Kẻ tấn công không có private key, nhưng thiết bị bị điều khiển và kẻ tấn công thao tác trong phiên trình duyệt.

**Phân tích:** Phishing resistance không tự ngăn **session abuse**. Cần bảo vệ endpoint, ràng buộc/thu hồi phiên, phân quyền và xác minh lại đối với thao tác quan trọng.

### Tình huống D — Người dùng chỉ dùng passkey đồng bộ

Người dùng đổi điện thoại và lấy lại passkeys thông qua tài khoản đồng bộ. Họ không phải đặt lại mật khẩu ở từng website.

**Phân tích:** Đây là lợi ích trải nghiệm của passkey đồng bộ. Rủi ro chuyển sang bảo vệ tài khoản đồng bộ và quy trình khôi phục thiết bị. Với vai trò yêu cầu khóa không xuất được, cần xem xét device-bound credential.

### Tình huống E — Đăng nhập bằng QR trên thiết bị công cộng

Người dùng thấy mã QR được trình bày là “đăng nhập bằng passkey” nhưng mã đến từ một thông báo không tin cậy.

**Phân tích:** Không mặc định quét bất kỳ mã QR nào cũng an toàn. Cần xác định **luồng đăng nhập do chính người dùng khởi tạo**, dịch vụ đang đăng nhập và các thông tin xác minh. QR là phương tiện khởi tạo/chuyển thiết bị, không phải bằng chứng bảo mật độc lập.

## 25. Thiết kế trải nghiệm người dùng và khả năng tiếp cận

Một hệ thống xác thực mạnh nhưng khiến người dùng không thể đăng nhập sẽ khuyến khích hành vi né tránh chính sách. Cần tính đến:

- Người không có smartphone, thiết bị tương thích hoặc mạng di động ổn định.
- Người dùng có hạn chế vận động, thị giác, khả năng dùng sinh trắc hoặc không muốn cung cấp sinh trắc.
- Trường hợp đeo găng, chấn thương, không thể dùng vân tay, thiết bị bị hỏng cảm biến.
- Nhân viên đi công tác, chuyển vùng quốc tế, thay số điện thoại.
- Tổ chức có máy dùng chung, tài khoản dùng theo ca hoặc thiết bị khóa kết nối.
- Tài khoản của người cao tuổi hoặc người cần hỗ trợ.

**Sinh trắc không nên là phương thức duy nhất nếu người dùng không thể hoặc không muốn sử dụng.** Một passkey authenticator có thể hỗ trợ **PIN** thay cho sinh trắc, tùy thiết bị. Nên cung cấp phương án hợp lệ khác mà **không làm hạ thấp toàn bộ bảo đảm bảo mật của tài khoản**.

Khi người dùng nhận thông báo MFA không phải do mình tạo, UI nên có đường **từ chối, báo cáo sự cố và kiểm tra hoạt động tài khoản** dễ tìm; không gây áp lực “hãy chấp thuận để hoàn tất đăng nhập” khi ngữ cảnh không rõ.

## 26. Quyền riêng tư và dữ liệu cần bảo vệ

Xác thực liên quan tới nhiều loại dữ liệu nhạy cảm:

| Dữ liệu | Rủi ro | Nguyên tắc xử lý |
| --- | --- | --- |
| Mật khẩu | Lộ và tái sử dụng ở nơi khác | Không lưu mật khẩu dạng rõ; dùng bộ băm mật khẩu phù hợp và chống đoán |
| Seed TOTP/HOTP | Sao chép seed để tạo mã tương lai | Bảo vệ bí mật, kiểm soát truy cập và vòng đời |
| Khóa riêng FIDO/WebAuthn | Mất quyền kiểm soát khóa | Giữ trong authenticator/cơ chế bảo vệ được hỗ trợ; không chuyển cho RP |
| Khóa công khai/credential ID | Liên kết tài khoản/credential | Lưu đúng mục đích, áp dụng bảo vệ và quyền truy cập phù hợp |
| Mẫu sinh trắc | Dữ liệu cá nhân khó thay đổi | Ưu tiên xác minh tại thiết bị; không thu dữ liệu thô nếu không cần |
| Số điện thoại/email khôi phục | Lộ thông tin và bị lợi dụng thay đổi kênh | Hạn chế hiển thị, xác minh khi thay đổi |
| Session token/cookie | Chiếm phiên | Bảo vệ truyền/lưu, thời hạn và thu hồi |
| Log xác thực | Có thể tiết lộ IP, vị trí, danh tính, thiết bị | Giảm thu thập dư, phân quyền, retention và kiểm toán |

Trong WebAuthn thông thường, **dịch vụ xác minh chữ ký bằng public key** và không cần thu hình ảnh vân tay/khuôn mặt để xác thực. Tuy vậy, dịch vụ vẫn cần quản lý credential metadata, logs và quyền riêng tư phù hợp.

Không đưa OTP, seed, recovery code, session token hoặc private key vào email báo lỗi, ticket hỗ trợ, màn hình chia sẻ hoặc hệ thống log không được phép.

## 27. Kiểm tra MFA bằng các ca thử được ủy quyền

Khi đánh giá một dịch vụ do mình quản lý, hãy kiểm thử trên **môi trường được phép** với tài khoản test. Không dùng tài khoản của người khác hay thử nghiệm trên hệ thống không có thẩm quyền.

| Ca thử | Kết quả mong đợi |
| --- | --- |
| Mật khẩu đúng, yếu tố thứ hai sai | Không tạo phiên với mức xác thực yêu cầu |
| OTP đã hết hạn | Bị từ chối |
| OTP đã dùng thành công trong cửa sổ cũ | Không được tái sử dụng nếu chính sách yêu cầu one-time verifier |
| Thử OTP liên tục | Bị giới hạn theo account, ngữ cảnh và chính sách phù hợp |
| Push không do người dùng khởi tạo | Người dùng từ chối, hệ thống có đường báo cáo |
| WebAuthn response cho RP/origin khác | Bị verifier từ chối |
| Challenge WebAuthn cũ | Bị từ chối |
| WebAuthn cần UV nhưng kết quả không xác minh người dùng | Bị từ chối |
| Login thành công bằng passkey | Chỉ nhận quyền và phiên đúng chính sách |
| Dùng session đã thu hồi | Không còn được chấp nhận |
| Thêm yếu tố mới khi phiên chỉ có bảo đảm thấp | Yêu cầu step-up hoặc xác minh bổ sung |
| Xóa yếu tố cuối cùng | Không tạo tài khoản không có phương án xác thực hợp lệ |
| Đổi số điện thoại/email khôi phục | Có xác minh, cảnh báo và log phù hợp |
| Mất thiết bị | Có quy trình dự phòng an toàn và đã được kiểm tra |
| Hỗ trợ nhân viên reset MFA | Có kiểm tra danh tính, phê duyệt và log |

**Không dùng tỷ lệ “bao nhiêu người bật MFA” làm thước đo an toàn duy nhất.** Tổ chức cần xem thêm tỷ lệ áp dụng **phishing-resistant MFA**, kênh fallback, tấn công bị chặn, yêu cầu reset, sự cố phiên và các ngoại lệ.

## 28. Tình trạng triển khai và các số đo hữu ích

Để biết chính sách MFA có thực sự tăng an toàn hay không, có thể theo dõi:

- Tỷ lệ tài khoản đã bật một cơ chế đa yếu tố phù hợp.
- Tỷ lệ tài khoản quản trị dùng phương thức chống phishing.
- Tỷ lệ đăng nhập hoặc thao tác nhạy cảm được xác thực lại đúng mức.
- Số lần người dùng nhận yêu cầu push không chủ động tạo.
- Số yêu cầu khôi phục MFA, thời gian xử lý và tỷ lệ phải escalated.
- Số tài khoản chỉ còn một authenticator và chưa có phương án dự phòng.
- Tỷ lệ tài khoản không còn sử dụng nhưng vẫn có phiên/token/khóa hoạt động.
- Sự cố do phishing, chiếm phiên, SIM swap và reset lừa đảo.
- Trải nghiệm: tỷ lệ đăng nhập thất bại hợp lệ, tỷ lệ người dùng không tiếp cận được phương thức.

Các số đo phải được **giải thích trong ngữ cảnh**: tỷ lệ MFA cao không đồng nghĩa rủi ro thấp nếu mọi người dùng đều có SMS fallback dễ bị chiếm hoặc help desk có thể bỏ MFA không kiểm soát. Cần đảm bảo việc thu thập số liệu phù hợp quyền riêng tư và không biến dữ liệu hành vi thành giám sát quá mức.

## 29. Các ngộ nhận cần sửa ngay

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “MFA là nhập hai mật khẩu.” | Hai bằng chứng cùng nhóm không tự tạo MFA. |
| “Hai bước trên giao diện luôn là 2FA.” | Số bước và loại yếu tố là hai khái niệm khác nhau. |
| “Passwordless chắc chắn mạnh hơn MFA.” | Passwordless chỉ nói không dùng mật khẩu; độ mạnh tùy phương thức. |
| “Bật TOTP là chống được mọi phishing.” | TOTP bị lừa nhập/chuyển tiếp thời gian thực. |
| “Number matching là phishing-resistant MFA.” | Nó giảm push fatigue nhưng không tạo ràng buộc mật mã với RP. |
| “Passkey luôn chỉ là một yếu tố.” | Passkey có UV có thể là authenticator đa yếu tố. |
| “Passkey nào cũng đáp ứng chuẩn AAL3.” | Cần đáp ứng các yêu cầu cụ thể, đặc biệt về bảo vệ và khả năng xuất khóa. |
| “Quét QR tức là đã xác thực.” | QR là một phần luồng; bảo đảm đến từ authenticator, UV và RP binding. |
| “Vân tay được gửi lên website mỗi lần đăng nhập.” | Với WebAuthn thông thường, sinh trắc được xử lý tại authenticator/thiết bị. |
| “Bảo vệ private key là đủ chống mã độc.” | Malware vẫn có thể lạm dụng phiên đã xác thực hoặc thao tác hợp lệ. |
| “Đổi mật khẩu là vô hiệu hóa mọi session.” | Session/token và authenticator phải được thu hồi theo chính sách riêng. |
| “MFA không còn giá trị vì vẫn có tấn công qua phiên.” | MFA giảm mạnh một nhóm rủi ro quan trọng; cần thêm bảo vệ phiên và endpoint. |
| “Khôi phục tài khoản chỉ là vấn đề hỗ trợ người dùng.” | Recovery là một phần quyết định bảo đảm an toàn của cả tài khoản. |
| “Một phương thức tốt là đủ cho toàn bộ người dùng.” | Cần xét rủi ro, thiết bị, khả năng tiếp cận và quy định áp dụng. |

## 30. Bài tập tình huống có đáp án

### Bài tập A — Phân loại một luồng đăng nhập

Dịch vụ yêu cầu người dùng nhập mật khẩu rồi mã từ ứng dụng TOTP.

**Câu hỏi:** Có passwordless không? Có MFA không? Có chống phishing không?

**Đáp án:** Không passwordless; có MFA nếu mật khẩu và TOTP được kiểm tra đúng; **không** phishing-resistant do mã có thể bị người dùng nhập vào trang giả rồi chuyển tiếp.

### Bài tập B — Một passkey với PIN

Người dùng đăng nhập không cần mật khẩu tài khoản. Authenticator giữ khóa riêng, yêu cầu PIN tại thiết bị, và dịch vụ kiểm tra WebAuthn response với UV flag theo chính sách.

**Câu hỏi:** Đây là passwordless hay MFA?

**Đáp án:** Đây là **passwordless** và **có thể đáp ứng đa yếu tố** thông qua quyền kiểm soát khóa cùng PIN tại authenticator. Để khẳng định đạt một mức bảo đảm cụ thể cần kiểm tra thêm yêu cầu tiêu chuẩn, bảo vệ khóa, đăng ký và khôi phục.

### Bài tập C — Khóa chỉ yêu cầu chạm

Một dịch vụ cho đăng nhập bằng khóa mật mã chỉ yêu cầu chạm, không PIN/sinh trắc và không có mật khẩu bước trước.

**Câu hỏi:** Có thể tuyên bố hệ thống đã dùng MFA chưa?

**Đáp án:** Không nên mặc nhiên tuyên bố. Luồng có thể chỉ chứng minh **sở hữu/hiện diện với khóa**. Nếu cần MFA, hệ thống phải có yếu tố bổ sung hoặc authenticator được xác minh là đa yếu tố theo chính sách.

### Bài tập D — Lộ cookie phiên

Một tài khoản dùng passkey rất mạnh nhưng kẻ tấn công có token phiên hợp lệ.

**Câu hỏi:** Vì sao kẻ tấn công có thể truy cập mà không cần passkey?

**Đáp án:** Vì xác thực đã diễn ra ở thời điểm tạo phiên. Nếu dịch vụ chấp nhận bearer token mà không yêu cầu xác minh lại, kẻ tấn công có thể lạm dụng phiên. Cần bảo vệ và thu hồi phiên, kiểm soát thiết bị và step-up cho thao tác nhạy cảm.

### Bài tập E — Bộ phận hỗ trợ reset MFA

Tài khoản quản trị yêu cầu khóa FIDO2 nhưng nhân viên hỗ trợ có thể xóa khóa khi người gọi nêu đúng số điện thoại và phòng ban.

**Câu hỏi:** Điểm yếu nằm ở đâu?

**Đáp án:** **Quy trình khôi phục/reset**. Thông tin dễ biết không tương đương bằng chứng danh tính đủ mạnh. Cần xác minh độc lập, quy trình phê duyệt, nhật ký và thông báo thay đổi.

### Bài tập F — Mất thiết bị duy nhất

Người dùng chỉ có một passkey gắn thiết bị; thiết bị mất hoặc hỏng.

**Câu hỏi:** Cần chuẩn bị gì trước sự cố?

**Đáp án:** Đăng ký phương thức dự phòng phù hợp, quản lý mã khôi phục an toàn nếu hệ thống hỗ trợ và hiểu quy trình khôi phục tài khoản. Với tổ chức, có thể cấp hai khóa hoặc có quy trình phục hồi danh tính chặt chẽ.

## 31. Checklist đánh giá một hệ thống MFA hoặc passwordless

- [ ] Đã phân biệt định danh, xác thực, phân quyền và session management.
- [ ] Đã xác định rõ **những yếu tố nào thực sự được kiểm tra**, không chỉ đếm số màn hình.
- [ ] Đã phân loại luồng là **có mật khẩu/không mật khẩu** và **một yếu tố/đa yếu tố** một cách độc lập.
- [ ] Đã đánh giá phương thức có chống phishing bằng **ràng buộc mật mã với dịch vụ** hay không.
- [ ] Nếu dùng WebAuthn, verifier xác minh challenge, origin, RP ID, chữ ký và UP/UV theo chính sách.
- [ ] Đã phân biệt passkey đồng bộ với credential gắn thiết bị và xem yêu cầu phần cứng.
- [ ] Nếu dùng OTP, đã có giới hạn thử, thời hạn, chống replay và bảo vệ secret phù hợp.
- [ ] Nếu dùng push, đã có kiểm soát MFA fatigue, yêu cầu lặp và đường báo cáo yêu cầu lạ.
- [ ] Đã đánh giá rủi ro của số điện thoại và email như kênh xác thực/khôi phục.
- [ ] Các thao tác thêm/xóa authenticator và đổi kênh khôi phục yêu cầu step-up thích hợp.
- [ ] Có ít nhất một phương án mất thiết bị được kiểm soát mà không tạo đường bypass yếu.
- [ ] Có thể thu hồi passkey/khóa cũ, phiên đăng nhập và các token khi phát hiện rủi ro.
- [ ] Có kiểm tra phân quyền riêng, không coi MFA là bảo vệ mọi tài nguyên sau login.
- [ ] Cookie/token phiên được bảo vệ, có timeout và thu hồi phù hợp.
- [ ] Có chính sách cho thiết bị nhiễm mã độc, hỗ trợ người dùng và xác thực giao dịch nhạy cảm.
- [ ] Đã tính đến người không dùng được sinh trắc, người không có smartphone và hoàn cảnh offline.
- [ ] Không lưu OTP, seed, recovery code, private key hoặc session token vào log không được phép.
- [ ] Có quy trình audit, cảnh báo đăng ký/khôi phục và kiểm thử trong phạm vi được ủy quyền.
- [ ] Với yêu cầu tuân thủ, đã đối chiếu tiêu chuẩn/phiên bản và mức bảo đảm thực tế, không chỉ nhãn marketing.

## Ghi nhớ

- **MFA là kết hợp các loại yếu tố; passwordless là không nhập mật khẩu tài khoản trong luồng đăng nhập.** Đây là hai chiều khác nhau.
- **OTP và push thường cải thiện đáng kể so với chỉ mật khẩu, nhưng không mặc nhiên chống phishing.**
- **FIDO2/WebAuthn/passkeys** dùng chữ ký khóa công khai và ràng buộc với dịch vụ để chống tái sử dụng bằng chứng trên trang giả.
- **Passkey có user verification** có thể đồng thời là passwordless và đa yếu tố; cần kiểm tra cơ chế, cờ UV, chính sách và mức bảo đảm yêu cầu.
- **Passkey đồng bộ và gắn thiết bị khác nhau ở vòng đời/quản lý khóa**, không phải nguyên tắc chống phishing của WebAuthn.
- **MFA không tự chống chiếm phiên, mã độc, phân quyền sai hoặc đường khôi phục yếu.**
- **Bảo mật danh tính là một vòng đời:** đăng ký → sử dụng → xác thực lại → dự phòng → khôi phục → thu hồi → kiểm toán.

### Thuật ngữ cần nhớ

| Thuật ngữ | Giải thích ngắn |
| --- | --- |
| **Authenticator** | Thiết bị hoặc thành phần tạo bằng chứng xác thực |
| **Verifier** | Thành phần kiểm tra bằng chứng xác thực |
| **Relying Party (RP)** | Dịch vụ dựa vào kết quả xác thực để chấp nhận danh tính |
| **Challenge** | Dữ liệu thử thách mới dùng trong một lần xác thực mật mã |
| **RP ID / origin** | Ngữ cảnh định danh dịch vụ và nguồn ứng dụng được WebAuthn kiểm tra |
| **UP / UV** | User Presence / User Verification |
| **TOTP / HOTP** | Mã một lần dựa trên thời gian / bộ đếm |
| **Passkey** | Credential mật mã dựa trên các tiêu chuẩn FIDO dùng cho đăng nhập tiện lợi |
| **Device-bound** | Khóa gắn với authenticator/thiết bị theo cơ chế quản lý cụ thể |
| **Syncable** | Khóa có thể được đồng bộ qua hệ sinh thái quản lý credential tương ứng |
| **Step-up** | Yêu cầu xác thực mạnh hơn tại thời điểm rủi ro cao |
| **AAL** | Authenticator Assurance Level – mức bảo đảm theo khuôn khổ tiêu chuẩn liên quan |
| **Session hijacking** | Chiếm hoặc lạm dụng phiên đã được xác thực |

### Tài liệu tham khảo

- [NIST Digital Identity Guidelines – Authentication and Authenticator Management (SP 800-63B)](https://pages.nist.gov/800-63-4/sp800-63b.html): định nghĩa yếu tố, mức bảo đảm, authenticator mật mã, phishing resistance và vòng đời xác thực; tham chiếu phiên bản áp dụng trong tổ chức.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): khái niệm passkey, triển khai cho người dùng và hệ sinh thái FIDO.
- [W3C – Web Authentication: WebAuthn](https://www.w3.org/TR/webauthn-3/): nghi thức WebAuthn, credential, RP ID, origin, thử thách và user verification.
- [IETF RFC 6238 – TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238): nguyên lý TOTP.
- [IETF RFC 4226 – HOTP: HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226): nguyên lý HOTP.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): lựa chọn phương thức, rủi ro MFA, enrollment và recovery.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): an toàn cookie/session, thời hạn và thu hồi phiên.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại, hạn chế thử và bảo vệ luồng đăng nhập.

> **Lưu ý sử dụng:** Các khuyến nghị trong bài là kiến thức nền tảng để đánh giá bảo mật xác thực. Khi thiết kế một hệ thống có yêu cầu pháp lý hoặc mức bảo đảm định danh cụ thể, phải đối chiếu **phiên bản tiêu chuẩn còn hiệu lực** và chính sách của tổ chức trước khi xác nhận tuân thủ.
