# Giới hạn câu hỏi bảo mật, email và SMS khi khôi phục MFA

## 1. Khi đường khôi phục trở thành đường vòng vượt MFA

Lan dùng khóa bảo mật FIDO2 để đăng nhập tài khoản quản trị. Khi mất khóa, hệ thống hỗ trợ cho phép đặt lại MFA chỉ bằng cách trả lời **“Tên trường tiểu học của bạn?”** và nhận một mã qua **SMS**. Một người khác biết thông tin cá nhân của Lan, hoặc chiếm được số điện thoại của Lan, có thể lợi dụng quy trình này để đăng ký authenticator mới. Dù luồng đăng nhập chính chống phishing rất tốt, **đường khôi phục yếu có thể làm mất tác dụng của biện pháp bảo vệ đó**.

Bài học thuộc chương **Khôi phục quyền truy cập** trong lĩnh vực xác thực đa yếu tố (MFA). Nội dung giải thích **bảo mật chung**, không phụ thuộc ngôn ngữ lập trình hoặc nhà cung cấp dịch vụ.

Sau bài, bạn sẽ biết cách:

1. Phân biệt khôi phục tài khoản, đặt lại mật khẩu và thay/đăng ký authenticator.
2. Giải thích vì sao **câu hỏi bảo mật (KBA)**, **email** và **SMS** không mặc nhiên chứng minh người yêu cầu khôi phục là chủ tài khoản.
3. Đánh giá **điểm lỗi chung** giữa các kênh khôi phục và đường đăng nhập chính.
4. Ưu tiên **authenticator dự phòng, mã khôi phục được cấp trước** và quy trình xác minh tương xứng rủi ro.
5. Thiết kế một luồng recovery có hạn mức thử, chống phát lại, cảnh báo, ghi dấu vết và thu hồi credential cũ.

**Thông điệp cốt lõi:** Khôi phục MFA không đơn thuần là “gửi lại mã đăng nhập”. Nó có thể **thay đổi ai được phép chứng minh danh tính trong tương lai**, nên phải được coi là thao tác nhạy cảm như việc thêm, thay hoặc gỡ authenticator.

## 2. Xác định đúng thao tác cần khôi phục

| Tình huống | Bản chất | Vì sao khác nhau? |
|---|---|---|
| **Quên mật khẩu** nhưng còn passkey/khóa bảo mật hợp lệ | Đặt lại một credential kiến thức | Có thể dùng authenticator còn hợp lệ để xác minh quyền thay mật khẩu |
| **Mất điện thoại TOTP** nhưng còn khóa bảo mật dự phòng | Thay thế một authenticator đã mất | Có thể xác thực bằng phương tiện dự phòng đã đăng ký rồi cấp phương tiện mới |
| **Mất mọi authenticator** và không còn mã khôi phục | Khôi phục tài khoản đầy đủ | Không còn bằng chứng xác thực thông thường; cần quy trình recovery riêng |
| **Thay số điện thoại/email liên hệ** | Thay kênh liên lạc/khôi phục | Người kiểm soát kênh mới không tự là chủ tài khoản |
| **Có phiên trình duyệt còn mở** sau khi mất thiết bị | Phiên đã cấp vẫn hoạt động | Cookie không tự chứng minh người đang thao tác là chủ tài khoản hoặc vừa MFA |
| **Phương tiện bị nghi sao chép/chiếm** | Ứng phó sự cố credential | Cần thu hồi quyền cũ, đánh giá session/token và bảo vệ account trước khi cấp mới |

**Đăng ký thêm authenticator khi còn phương tiện hợp lệ** nên yêu cầu mức xác thực và độ mới thích hợp; đó là luồng *binding bình thường*. **Recovery** chỉ dùng khi chủ tài khoản không thể hoàn tất luồng thông thường, hoặc theo thủ tục đặc biệt đã được tổ chức phê duyệt. Không biến nút “Quên MFA” thành đường thay đổi bảo mật với ít kiểm tra hơn mà không đánh giá rủi ro.

### 2.1. Khả năng nhận thông điệp không bằng bảo đảm danh tính

Ba kết luận cần tách biệt:

- **Địa chỉ email/số điện thoại tồn tại và nhận được tin:** một thông tin về kênh liên lạc.
- **Ai đó hiện đọc được email/SMS:** bằng chứng kiểm soát kênh tại thời điểm đó.
- **Người ấy được phép gỡ yếu tố xác thực hiện tại và thêm yếu tố mới:** quyết định quyền rất nhạy cảm, đòi bằng chứng và chính sách **mạnh hơn việc đọc một tin nhắn đơn lẻ** trong nhiều tình huống.

Một recovery token hợp lệ có thể chứng minh người gửi **có token**, không chứng minh token không bị chuyển tiếp, kênh không bị chiếm hoặc người ấy là chủ tài khoản ban đầu.

## 3. Mô hình đe dọa đối với đường khôi phục

```mermaid
flowchart TD
    A[Người yêu cầu khôi phục] --> B{Có authenticator hoặc mã dự phòng đã đăng ký?}
    B -- Có --> C[Xác minh phương tiện dự phòng]
    B -- Không --> D[Quy trình recovery theo mức rủi ro]
    D --> E[Câu hỏi bảo mật / Email / SMS]
    E --> F{Có chứng minh độc lập và đủ mức?}
    F -- Không --> G[Không cho thay MFA chỉ từ một tín hiệu yếu]
    F -- Đủ theo policy --> H[Xác minh danh tính và quyền thay đổi]
    C --> H
    H --> I[Đăng ký + kiểm chứng authenticator mới]
    I --> J[Thu hồi phương tiện cũ cần thu hồi]
    J --> K[Thông báo, audit, giám sát phiên]
```

Sơ đồ nhấn mạnh **điểm kiểm soát**; nó không khẳng định email, SMS hay câu hỏi bảo mật có thể tự đạt mức recovery cao. Trong nhiều hệ thống có mức bảo đảm cao, những tín hiệu này chỉ nên **bổ trợ, thông báo hoặc khởi tạo yêu cầu**, không đủ làm căn cứ duy nhất.

| Đường tấn công | Điều kẻ tấn công lợi dụng | Hậu quả nếu recovery yếu |
|---|---|---|
| **Thông tin cá nhân công khai** | Câu trả lời KBA có thể tìm thấy hoặc đoán được | Đặt lại MFA bằng hiểu biết không phải bí mật |
| **Rò rỉ dữ liệu cũ** | Câu hỏi, đáp án, email, số điện thoại đã từng bị lộ | Vượt qua nhiều bước dựa vào cùng nguồn dữ liệu |
| **Chiếm email** | Password/email session lộ, forwarding, delegate | Nhận link reset hoặc mã xác nhận |
| **Chiếm số điện thoại** | SIM swap, chuyển mạng giữ số, quyền truy cập thiết bị | Nhận SMS OTP thay cho chủ tài khoản |
| **Phishing/relay** | Người dùng bị dụ chia sẻ link hoặc OTP còn hạn | Dùng token trước khi chủ tài khoản kịp phản ứng |
| **Dùng lại cùng thiết bị/phiên** | Malware hoặc người cầm máy đang mở sẵn hộp thư | Đọc được cả yêu cầu recovery và mã xác nhận |
| **Lạm dụng hỗ trợ khách hàng** | Mạo danh, thúc ép ngoại lệ, lạm quyền | Nhân viên gỡ MFA hoặc thêm phương tiện trái phép |
| **Đổi kênh khôi phục trước** | Email/số nhận mã bị thay trong một phiên yếu | Mã được gửi thẳng tới người chiếm tài khoản |

Khi phân tích, hãy hỏi: **nếu đối thủ chỉ chiếm một thứ (email, SIM, phiên, thiết bị hoặc dữ liệu cá nhân), họ có thể hoàn tất toàn bộ recovery không?** Nếu có, đường khôi phục có **điểm lỗi chung** cần giảm thiểu.

## 4. Giới hạn của câu hỏi bảo mật và KBA

**Knowledge-Based Authentication (KBA)** hỏi những điều được giả định chỉ chủ tài khoản biết, ví dụ tên thú cưng đầu tiên, quê quán, ngày sinh hoặc địa chỉ cũ. Trong thực tế, rất nhiều câu trả lời:

- Đã xuất hiện trên mạng xã hội, hồ sơ công khai, giao dịch, cơ sở dữ liệu bị lộ hoặc các cuộc trò chuyện.
- Dễ suy đoán hoặc có số lượng khả năng nhỏ; một người quen có thể biết.
- Khó nhớ nhất quán nếu người dùng đã trả lời từ lâu hoặc dùng cách viết khác.
- Có thể bị tiết lộ một lần rồi dùng lại; không dễ “thay” như khóa mật mã.

**Ví dụ:** “Tên trường tiểu học” là thông tin tiểu sử, không phải một authenticator gắn với người dùng được bảo vệ bằng cơ chế mật mã. Việc trả lời đúng không chứng minh người trả lời đang sở hữu thiết bị hoặc vừa hoàn tất một yếu tố độc lập.

### 4.1. “Câu hỏi do người dùng tự đặt” có an toàn hơn?

Nếu người dùng tự tạo **một chuỗi ngẫu nhiên, dài, bí mật và không tái sử dụng** làm câu trả lời, giá trị đó gần với **một mật khẩu bổ sung** hơn là kiến thức tiểu sử. Nó vẫn là **yếu tố kiến thức**; việc hỏi hai chuỗi người dùng biết không tự tạo MFA. Nếu chuỗi có thể bị lấy từ cùng trình quản lý mật khẩu hoặc cùng thiết bị bị chiếm, độ độc lập còn giảm.

Vì vậy, không nên cố “cứu” KBA bằng cách tăng số câu hỏi rồi tuyên bố đạt hai yếu tố. Tăng từ ba lên năm câu hỏi có thể làm trải nghiệm khó khăn hơn, nhưng không xử lý gốc rễ: **đáp án không phải bằng chứng sở hữu một authenticator đã đăng ký**.

### 4.2. KBA có thể dùng ở đâu, nếu hệ thống cũ chưa bỏ được?

Tốt nhất **không dùng câu hỏi bảo mật làm điều kiện duy nhất** để gỡ MFA, đặt lại yếu tố mạnh hay khôi phục tài khoản đặc quyền. Trong hệ thống kế thừa, KBA có thể được xem là **tín hiệu phụ có độ tin cậy thấp** trong một quy trình xác minh khác, với giới hạn thử, giám sát và kế hoạch loại bỏ.

Không đưa câu trả lời KBA nguyên văn vào logs, ticket hoặc trao đổi hỗ trợ. **Băm câu trả lời** có thể giảm một số rủi ro lưu trữ, nhưng không khắc phục đáp án dễ đoán hoặc bị biết bởi người khác. Không tái sử dụng KBA như **“yếu tố MFA thứ hai”**.

## 5. Giới hạn khi dùng email để khôi phục MFA

Email rất hữu ích để **thông báo thay đổi tài khoản**, xác minh một địa chỉ liên hệ và chuyển đường dẫn khởi tạo quy trình hỗ trợ. Tuy nhiên, khả năng đọc được thư **không tự chứng minh danh tính gốc** hoặc bảo đảm người yêu cầu được phép thay authenticator.

### 5.1. Các phụ thuộc dễ bị bỏ qua

1. **Hộp thư có thể đã bị chiếm:** mật khẩu email bị lộ, phiên mail bị lấy cắp, phần mềm độc hại hoặc ứng dụng bên thứ ba có quyền đọc thư.
2. **Mailbox chia sẻ hoặc chuyển tiếp:** nhiều người có thể đọc thông điệp gửi đến cùng địa chỉ, kể cả khi người nhận chính vẫn kiểm soát tài khoản.
3. **Cùng một điểm lỗi:** nếu email và ứng dụng dùng chung password, IdP hoặc thiết bị bị xâm nhập, đường khôi phục **không độc lập** với đường đăng nhập.
4. **Thay địa chỉ trước recovery:** đối thủ có thể đổi email khôi phục trong một phiên bị chiếm, rồi nhận toàn bộ link tiếp theo.
5. **Email cũ không còn kiểm soát:** hộp thư cơ quan có thể bị thu hồi khi nghỉ việc, hoặc tên miền/hộp thư được tái cấp cho người khác.

**Trường hợp minh họa:** Tài khoản tài chính bắt buộc passkey, nhưng tính năng “Quên passkey” chỉ gửi link tới email đăng ký. Người chiếm mailbox có thể nhấp link để **gỡ passkey hiện có** và thêm authenticator của mình. Đây là một đường vòng làm giảm assurance của toàn tài khoản.

### 5.2. Email link/token vẫn phải được bảo vệ kỹ thuật

Ngay cả khi email chỉ đóng vai trò **một bước phụ** hoặc phục vụ tài khoản rủi ro thấp, token cần:

- Được tạo bằng nguồn ngẫu nhiên an toàn, đủ khó đoán; **gắn với đúng account, đúng mục đích và đúng yêu cầu**.
- Có thời hạn ngắn tương xứng rủi ro; **chỉ dùng một lần**, cập nhật trạng thái dùng token theo cách nguyên tử.
- Không được thay cho một bước xác minh mạnh hơn chỉ vì người dùng đã mở link.
- Được xử lý ở **tên miền chính thức**, không dùng open redirect, không rò qua referrer, analytics, logs hoặc ticket.
- Có giới hạn tần suất gửi, chống dò tài khoản và kiểm soát thử lại; thông báo lỗi không tiết lộ người dùng nào có tài khoản.

**Đặc điểm của magic link:** Công cụ lọc email có thể tự truy cập URL để kiểm tra. Không để một request `GET` của trình quét tự **gỡ MFA hoặc đổi credential**. Nên yêu cầu người dùng xác nhận chủ động trong ngữ cảnh được bảo vệ, và chỉ thực thi thao tác sau khi kiểm tra đầy đủ mọi điều kiện.

Nếu dùng đường dẫn recovery trong email, người dùng nên truy cập trực tiếp **website đã biết** để kiểm tra tiến trình, thay vì được yêu cầu gửi token/link cho nhân viên hỗ trợ. Token recovery là một **credential tạm thời**, cần bảo vệ như bí mật.

### 5.3. Email thông báo khác email phê duyệt

Một thông báo tới **địa chỉ đã đăng ký trước khi thay đổi** có thể giúp phát hiện việc gỡ MFA trái phép. Nhưng email “Nếu đây là bạn, nhấp chấp nhận” không tự trở thành bằng chứng mạnh để **phê duyệt thay authenticator**. Khả năng phát hiện và khả năng chứng minh quyền là **hai chức năng khác nhau**.

## 6. Giới hạn khi dùng SMS để khôi phục MFA

SMS chứng minh rằng một bên có thể đọc được tin gửi tới **số điện thoại tại thời điểm đó**, không bảo đảm bên nhận là chủ tài khoản đã đăng ký trước đây hoặc có quyền thay MFA.

### 6.1. Những rủi ro chính

| Rủi ro | Ý nghĩa đối với recovery |
|---|---|
| **SIM swap / chuyển quyền kiểm soát SIM** | Kẻ tấn công lừa hoặc lợi dụng quy trình nhà mạng để nhận SMS của số đã đăng ký |
| **Chuyển mạng giữ số (port-out) trái phép** | Tin nhắn có thể chuyển đến SIM của người khác |
| **Số điện thoại bị tái cấp** | Người dùng cũ không còn sở hữu số nhưng account vẫn dùng số đó |
| **Máy bị mất, mở khóa hoặc có malware** | Người khác có thể đọc notification/SMS trên thiết bị |
| **Đường truyền và thiết bị nhận** | SMS không cung cấp bảo đảm mật mã đầu cuối cho đúng người nhận như một authenticator chống phishing |
| **Phishing thời gian thực** | Người dùng có thể bị dụ đọc mã; kẻ tấn công chuyển tiếp khi mã còn hiệu lực |

**Ví dụ:** Một nhân viên mất quyền kiểm soát số điện thoại vì SIM swap. Nếu hệ thống cho phép “nhận SMS → gỡ passkey → thêm passkey mới”, quyền truy cập có thể bị chiếm mặc dù passkey ban đầu không hề bị phá.

### 6.2. SMS OTP có ngắn hạn thì đã đủ an toàn chưa?

Không. Mã ngắn hạn và dùng một lần giúp hạn chế việc đoán/phát lại **về sau**, nhưng vẫn có thể bị sử dụng **ngay trong khoảng còn hiệu lực**. Cần sinh mã an toàn, giới hạn lần thử/gửi lại, ràng buộc account/mục đích và chặn sử dụng lại. Tuy nhiên **kỹ thuật xử lý OTP tốt không loại bỏ rủi ro SIM swap hoặc chuyển tiếp mã**.

NIST SP 800-63B đặt các yêu cầu/hạn chế riêng đối với phương thức qua mạng điện thoại; khi áp tiêu chuẩn phải kiểm tra **phiên bản và mức bảo đảm cụ thể**. Không coi SMS là tương đương phương thức MFA chống phishing, và đặc biệt không dùng SMS **đơn lẻ** để thay thế authenticator cấp cao cho tài khoản đặc quyền.

### 6.3. Khi thay số liên hệ

Thay số điện thoại là **thay kênh recovery** chứ không chỉ sửa hồ sơ cá nhân. Với tài khoản quan trọng, dịch vụ cần đánh giá xác thực lại, kiểm tra người dùng kiểm soát **số mới**, cảnh báo **số cũ nếu còn khả thi**, ghi audit và xem xét hạn chế thời gian/đường rủi ro khi có dấu hiệu đáng ngờ.

Nếu số cũ bị chiếm, không nên yêu cầu gửi OTP tới số cũ làm **con đường duy nhất**, vì điều đó có thể hỗ trợ đối thủ hoặc khóa chủ tài khoản thật. Thay vào đó dùng **phương tiện dự phòng hoặc recovery đã được xác minh bằng đường khác**.

## 7. So sánh mức độ phù hợp của các lựa chọn khôi phục

| Phương án | Điều chứng minh | Khi nào phù hợp hơn? | Giới hạn |
|---|---|---|---|
| **Câu hỏi bảo mật/KBA** | Biết một thông tin/câu trả lời | Chỉ làm tín hiệu phụ trong hệ thống kế thừa, nếu được phép | Có thể tra cứu, suy đoán, lộ trước; không phải MFA |
| **Email link/OTP** | Có quyền truy cập thông điệp/token | Xác minh liên hệ, cảnh báo, hỗ trợ quy trình ít rủi ro | Hộp thư/phiên/forwarding bị chiếm; không tự độc lập |
| **SMS OTP** | Đọc được tin ở số đang dùng | Thông báo hoặc kiểm tra kênh khi chính sách cho phép | SIM swap, số tái cấp, phishing; không chống phishing |
| **Authenticator dự phòng đã đăng ký** | Quyền kiểm soát bằng chứng đã liên kết với account | Ưu tiên khi mất thiết bị chính | Phải bảo vệ phương tiện dự phòng và kiểm tra đúng policy |
| **Recovery code phát trước, dùng một lần** | Giữ bí mật dự phòng được cấp khi còn kiểm soát account | Phục hồi theo chính sách đã định | Mất/lộ mã thì bị lạm dụng; mức bảo đảm phụ thuộc thiết kế |
| **Quy trình khôi phục danh tính có kiểm soát** | Bằng chứng xác minh qua quy trình chính thức phù hợp rủi ro | Khi không còn phương tiện dự phòng | Tốn nguồn lực, chịu rủi ro giả mạo và sai sót của nhân sự |
| **Khôi phục passkey đồng bộ** | Kiểm soát tài khoản/thiết bị trong hệ sinh thái đồng bộ theo chính sách | Khi nhà cung cấp hỗ trợ và mô hình rủi ro chấp nhận | Đường recovery của tài khoản đồng bộ cũng phải được bảo vệ |

Không xếp hạng tuyệt đối mọi lựa chọn: ví dụ một recovery code để trong cùng laptop bị nhiễm malware có thể không bảo vệ tốt như dự định; một authenticator dự phòng chỉ chạm không có UV có thể không đạt mọi mức bảo đảm. **Chính sách phải đánh giá phương thức thực tế, cách lưu giữ, ràng buộc với tài khoản và đường thu hồi.**

### 7.1. Phân biệt “kênh trợ giúp” và “căn cứ cấp authenticator”

Email/SMS có thể hữu ích để **gửi cảnh báo, liên hệ chủ tài khoản, tạo yêu cầu hỗ trợ hoặc cung cấp thông tin tiến trình**. Những vai trò đó không đòi tuyên bố rằng chúng là **đủ bằng chứng để bỏ toàn bộ MFA**. Thiết kế tốt giữ hai quyết định tách biệt:

1. **Ai có thể bắt đầu quá trình hỗ trợ?** Có thể là bất kỳ người nào cung cấp định danh tài khoản, với phản hồi chống lộ thông tin.
2. **Ai được quyền thay authenticator?** Chỉ người đã vượt qua kiểm tra recovery tương xứng mức rủi ro và chính sách.

## 8. Thiết kế chính sách recovery theo mức rủi ro

Hệ thống cần tuyên bố rõ **mục tiêu bảo đảm** trước khi quyết định cho phép một đường recovery. Các loại tài khoản khác nhau có giá trị và tác động khác nhau.

| Nhóm tài khoản/hành động | Hướng chính sách hợp lý | Điều nên tránh |
|---|---|---|
| Tài khoản ít nhạy cảm, không có dữ liệu quan trọng | Có thể cân nhắc luồng email đơn giản hơn nếu mức assurance mục tiêu cho phép và rủi ro được chấp nhận | Tuyên bố đã duy trì cùng mức MFA mạnh dù chỉ xác minh email |
| Tài khoản có dữ liệu cá nhân, hộp thư chính, giao dịch tài chính | Ưu tiên phương tiện dự phòng/mã khôi phục đã cấp, xác minh thêm và giám sát theo rủi ro | Gỡ toàn bộ MFA từ một link email hoặc một SMS |
| Quản trị viên, hệ thống đặc quyền, thay chính sách định danh | Ưu tiên authenticator dự phòng được phê duyệt; nếu không còn thì recovery có xác minh chặt, kiểm soát người hỗ trợ và audit | Cho nhân viên hỗ trợ tự bỏ MFA chỉ dựa KBA hoặc cuộc gọi |
| Tài khoản có dấu hiệu bị chiếm | Cô lập/thu hồi phiên, bảo vệ account trước khi khôi phục; kiểm chứng quyền thật sự | Cấp credential mới cho phía đang kiểm soát email/phiên đáng nghi |

**Đây là ví dụ quyết định theo rủi ro, không phải quy định cứng của một tiêu chuẩn.** Tổ chức cần đối chiếu NIST/tiêu chuẩn ngành, pháp luật, khả năng của nhà cung cấp và mức bảo đảm đã cam kết. Nếu không có đường recovery đủ mạnh, **từ chối tạm thời hoặc chuyển sang quy trình xác minh chuyên trách** có thể an toàn hơn tự động bỏ MFA.

### 8.1. Bốn nguyên tắc để ngăn hạ mức bảo vệ

1. **Lên kế hoạch từ trước:** mời người dùng đăng ký authenticator dự phòng và lưu recovery codes an toàn **trước khi** mất thiết bị.
2. **Không để một đường yếu đánh bại đường mạnh:** nếu đăng nhập chính yêu cầu khóa chống phishing, việc gỡ khóa không nên dựa **chỉ** vào một tín hiệu email, SMS hoặc KBA dễ chiếm.
3. **Đánh giá toàn bộ trạng thái account:** quyền hiện tại, thay đổi phương tiện gần đây, sự kiện bất thường, các phiên đã cấp và người nhận thông báo.
4. **Giữ đường hỗ trợ hợp lệ:** người dùng mất tất cả yếu tố vẫn cần một cách phục hồi được kiểm soát; quy trình không nên ép họ tiết lộ mật khẩu/OTP/seed cho nhân viên.

### 8.2. Thời gian chờ và thông báo chỉ là các lớp bổ sung

Với tài khoản đặc quyền hoặc yêu cầu bất thường, dịch vụ có thể áp dụng **khoảng chờ**, hạn chế quyền tạm thời, cảnh báo qua kênh đã có trước đó, hoặc yêu cầu phê duyệt độc lập. Các lớp này giúp phát hiện và giảm tác động, **không tự thay thế bằng chứng danh tính**.

Không công bố một thời gian chờ cố định như “24 giờ luôn an toàn”: mức độ cần thiết phụ thuộc rủi ro và quy trình. Nếu tài khoản đang bị chiếm, kéo dài khoảng chờ mà **vẫn để kẻ tấn công dùng phiên cũ** không giải quyết đúng vấn đề.

## 9. Quy trình khôi phục an toàn: một mô hình tham khảo

```mermaid
flowchart TD
    A[Yêu cầu recovery] --> B[Phản hồi thống nhất, tạo case có hạn]
    B --> C[Đánh giá account/rủi ro, bảo vệ phiên]
    C --> D{Còn authenticator hoặc recovery code hợp lệ?}
    D -- Có --> E[Xác minh đúng phương tiện/mã và policy]
    D -- Không --> F[Recovery danh tính do tổ chức phê duyệt]
    F --> G{Đủ bằng chứng và quyền phê duyệt?}
    E --> G
    G -- Không --> H[Không cấp phương tiện mới; báo hướng xử lý]
    G -- Có --> I[Tạo yêu cầu đăng ký phương tiện mới pending]
    I --> J[Kiểm chứng phương tiện mới]
    J --> K[Thu hồi credential cũ cần thu hồi + kiểm tra phiên]
    K --> L[Thông báo, audit, giám sát, xác nhận hoàn tất]
```

### Giai đoạn 1 — Nhận yêu cầu và bảo vệ thông tin

- Nhận yêu cầu từ **đường hỗ trợ chính thức** và tạo case ID để theo dõi, không trả về thông tin đủ xác định một email/số điện thoại có tài khoản hay không.
- Giới hạn số lần yêu cầu, gửi lại, thử mã và thao tác hỗ trợ; tránh vừa cho brute force vừa gây từ chối dịch vụ hàng loạt.
- Không gửi trực tiếp **seed TOTP, private key, mật khẩu hiện tại hoặc mã OTP đang có hiệu lực** cho người yêu cầu hay nhân viên hỗ trợ.
- Ghi dấu hiệu rủi ro cần thiết (thay email/số gần đây, đăng nhập lạ, thiết bị bị báo mất, yêu cầu lặp), không dựa duy nhất vào IP.

### Giai đoạn 2 — Xác minh quyền khôi phục

**Ưu tiên đường đã đăng ký từ trước:** authenticator dự phòng còn hợp lệ, recovery code chưa dùng, hoặc phương thức được chính sách chấp nhận. Khi không còn, chuyển sang quy trình **xác minh danh tính/ủy quyền** phù hợp với rủi ro và mức assurance cần duy trì.

Đối với quy trình có nhân viên hỗ trợ, phải kiểm soát **ai được thực hiện**, mức xác minh, quyền gỡ yếu tố, trường hợp cần phê duyệt thứ hai, và cách ghi audit. Nhân viên không nên **đọc mã bí mật giúp người dùng**, yêu cầu chia sẻ cookie/seed, hoặc mở ngoại lệ chỉ vì người gọi thúc ép.

### Giai đoạn 3 — Ràng buộc authenticator mới

Sau khi quyền khôi phục được chấp thuận:

1. Tạo **giao dịch đăng ký mới** gắn đúng account ID, loại phương tiện, thời hạn và người/quy trình phê duyệt.
2. Yêu cầu người dùng chứng minh đã thiết lập **phương tiện mới**: ví dụ kiểm tra WebAuthn registration theo giao thức hoặc mã TOTP đầu tiên từ seed pending.
3. Chỉ kích hoạt khi kiểm chứng hoàn tất; không cho client tự gửi `confirmed=true` để quyết định.
4. Thu hồi authenticator cũ khi bị mất/chiếm hoặc theo chính sách thay thế; cập nhật **recovery codes**, kênh khôi phục và danh sách thiết bị khi cần.
5. Rà soát/thu hồi **session, refresh token hoặc credential khác** nếu có nghi vấn tài khoản đã bị xâm nhập.

Với quy trình đổi thiết bị bình thường, tổ chức có thể cho phép khoảng chồng lấn được kiểm soát. Nhưng khi có nghi vấn authenticator bị chiếm, **không duy trì phương tiện cũ chỉ để tiện đăng nhập**.

### Giai đoạn 4 — Thông báo, audit và khôi phục hoạt động

Thông báo tới các **kênh liên hệ đã đăng ký trước thay đổi** khi khả thi, mô tả loại phương tiện vừa thêm/gỡ, thời điểm và kênh báo sự cố chính thức. Không đính kèm mã phục hồi hoặc URL tự động gỡ MFA.

Audit cần liên kết **người yêu cầu, phương pháp xác minh, người/nhóm phê duyệt, authenticator được thay, thời điểm, phiên bị thu hồi và kết quả**. Tránh lưu ảnh giấy tờ hoặc dữ liệu cá nhân nhạy cảm lâu hơn thời gian cần thiết theo quy định.

## 10. Mã khôi phục và authenticator dự phòng: chuẩn bị trước sự cố

### 10.1. Recovery codes dùng một lần

Recovery code là **bí mật dự phòng được cấp trước**, thường hiển thị một lần để người dùng lưu an toàn. Hệ thống cần:

- Sinh từ nguồn ngẫu nhiên an toàn với entropy phù hợp; không dùng mã đơn giản, dễ đoán.
- Ràng buộc với **đúng account**, mục đích recovery và trạng thái còn hiệu lực.
- Giới hạn lần thử; khi thành công, **đánh dấu đã dùng theo cách nguyên tử** để chặn phát lại.
- Có thể thu hồi/phát lại bộ mới, đồng thời vô hiệu hóa bộ cũ theo chính sách.
- Bảo vệ khi lưu bằng cơ chế kiểm tra bí mật phù hợp, chẳng hạn **hash có muối/khóa** và quản lý bí mật phía server theo đặc tính độ dài mã.

Người dùng nên giữ mã dự phòng ở nơi **riêng** với thiết bị chính, chẳng hạn kho bí mật an toàn hoặc bản in được cất giữ thích hợp; tránh ảnh chụp trong album đồng bộ công khai, email gửi cho chính mình hoặc giấy dán ở màn hình.

**Giới hạn:** Recovery codes vẫn là những **bearer secrets**. Nếu bị sao chép, người khác có thể dùng trước chủ tài khoản. Mã khôi phục giúp phục hồi theo policy, **không tự chứng minh danh tính pháp lý hoặc mọi mức AAL**.

### 10.2. Authenticator dự phòng

Ví dụ, một quản trị viên đăng ký **hai khóa bảo mật khác nhau** ở hai nơi cất giữ an toàn. Nếu khóa thứ nhất bị hỏng, khóa thứ hai cho phép xác thực và thực hiện thay thế trong quy trình chính thức. Đây thường là lựa chọn dễ kiểm soát hơn việc gỡ toàn bộ MFA bằng SMS.

Tuy nhiên, **hai khóa đã đăng ký không đồng nghĩa cả hai được sử dụng trong một lần đăng nhập**. Khóa dự phòng giúp tăng khả năng phục hồi; mức MFA mỗi lần vẫn phụ thuộc authenticator được dùng và policy xác minh người dùng. Định kỳ kiểm tra khóa dự phòng còn hoạt động và biết cách thu hồi **đúng credential** khi mất một khóa.

## 11. Kết hợp câu hỏi bảo mật + email + SMS có thành MFA mạnh không?

**Không mặc nhiên.** Ba bước kiểm tra có thể cùng phụ thuộc một thiết bị, một hộp thư hoặc thông tin đã rò rỉ. Ví dụ người dùng có email mở sẵn trên điện thoại, nhận SMS trên cùng điện thoại và trả lời câu hỏi có đáp án trên hồ sơ mạng xã hội. Người kiểm soát thiết bị đó có thể vượt qua cả ba bước.

**Đếm số bước không đồng nghĩa đếm các yếu tố độc lập.** Một quy trình có ba OTP qua email/SMS vẫn có thể không đạt chính sách khôi phục một authenticator chống phishing. Thêm một mã SMS vào email không giải quyết **điểm lỗi chung** nếu email và số điện thoại đều được khôi phục bằng cùng tài khoản hoặc thiết bị đã bị chiếm.

Đánh giá bất kỳ tổ hợp nào theo các câu hỏi:

1. Từng kênh **thực sự chứng minh điều gì**, và có được công nhận theo mức bảo đảm cần áp dụng không?
2. Các kênh có thể bị chiếm qua **một sự cố duy nhất** không (thiết bị, SIM, email, IdP, nhân viên hỗ trợ)?
3. Khi người dùng khai báo mất một kênh, hệ thống có **hạ điều kiện** và cho phép bỏ những kênh còn lại không?
4. Quy trình có cho phép **thay tất cả authenticator** hoặc thay recovery contact chỉ sau chuỗi tín hiệu yếu này không?
5. Có cách nào bảo vệ chủ tài khoản thật khi cần hồi phục mà **không trao luôn quyền cho người chiếm kênh liên lạc**?

**Chính sách tốt** nêu rõ mỗi bằng chứng được dùng để *nhận yêu cầu, cảnh báo, hỗ trợ xác minh hay phê duyệt thay authenticator*. Không lấy một tập tín hiệu yếu rồi mặc định suy ra mức bảo đảm cao.

## 12. Đường hỗ trợ con người: tránh social engineering và lạm quyền

Khi người dùng mất mọi phương tiện và không có recovery codes, tổ chức có thể cần quy trình hỗ trợ có xác minh. Đây là **đường đặc quyền**, vì nhân viên hỗ trợ có thể thay đổi khả năng đăng nhập của một người.

### 12.1. Biện pháp quản trị thiết yếu

| Kiểm soát | Mục tiêu |
|---|---|
| **Quy trình được phê duyệt và viết rõ** | Tránh mỗi nhân viên tự tạo “ngoại lệ cho khách hàng thân quen” |
| **Xác minh theo mức rủi ro** | Bằng chứng phải phù hợp loại tài khoản, không chỉ câu hỏi cá nhân hoặc cuộc gọi |
| **Tách vai trò/phê duyệt bổ sung khi cần** | Giảm khả năng một nhân viên đơn lẻ tự gỡ MFA tài khoản đặc quyền |
| **Quyền tối thiểu của support** | Không cho xem seed TOTP, private key, mã OTP/recovery còn hiệu lực |
| **Thông báo tới kênh đã có trước** | Giúp chủ tài khoản phát hiện khi recovery bị khởi tạo trái phép |
| **Audit và kiểm tra định kỳ** | Phân biệt ai xác minh, ai phê duyệt, credential nào đã thay |
| **Xử lý hồ sơ riêng tư** | Giới hạn dữ liệu cá nhân thu thập, quyền truy cập và thời gian lưu |

**Tình huống:** Người gọi tự nhận là giám đốc, yêu cầu nhân viên gỡ khóa bảo mật ngay để “xử lý giao dịch khẩn”. Danh tiếng, cấp bậc hoặc áp lực thời gian **không phải bằng chứng xác thực**. Nhân viên phải làm đúng quy trình và chuyển cấp nếu rủi ro cao, không yêu cầu người gọi đọc OTP hoặc recovery code để “xác minh nhanh”.

### 12.2. Không dùng cuộc gọi/tin nhắn ngoài luồng làm căn cứ duy nhất

Số điện thoại hiển thị có thể bị giả mạo; email người gửi có thể bị chiếm. Vì vậy một yêu cầu qua điện thoại/email chỉ nên được coi là **khởi đầu case hỗ trợ**, chưa phải quyền thay credential. Nếu có thể, liên hệ lại qua **kênh đã được thiết lập tin cậy từ trước** và kết hợp quy trình xác minh khác theo policy. Việc người dùng trả lời đúng **thông tin có trong hồ sơ** không tự chứng minh họ đang sở hữu authenticator.

## 13. Tình huống thực tế và cách ra quyết định

### Tình huống A — Quản trị viên mất khóa bảo mật

**Bối cảnh:** Quản trị viên có hai khóa FIDO2, khóa thường dùng bị mất. Người đó còn khóa dự phòng.

**Xử lý:** Dùng khóa dự phòng để xác thực theo policy và thực hiện luồng **thay/gỡ credential** với yêu cầu xác thực lại phù hợp. Đăng ký khóa mới, kiểm tra sử dụng, thu hồi **đúng credential của khóa bị mất**, rồi rà soát phiên nếu có nghi vấn thiết bị hay khóa đã bị người khác dùng.

**Bài học:** Không cần hạ xuống KBA/SMS chỉ vì một khóa bị mất; đã có phương tiện dự phòng đáng tin.

### Tình huống B — Email bị chiếm, yêu cầu “Quên MFA”

**Bối cảnh:** Một đối thủ có quyền truy cập hộp thư của chủ tài khoản, bắt đầu reset MFA bằng liên kết email.

**Xử lý:** Nếu tài khoản yêu cầu MFA mạnh, email link **không đủ** để kích hoạt authenticator mới. Cần yêu cầu bằng chứng dự phòng hoặc quy trình recovery có kiểm soát, giới hạn yêu cầu, ghi audit và gửi cảnh báo qua kênh phù hợp. Khi xác định mailbox bị chiếm, phải bảo vệ email và rà soát mọi phiên/tài khoản phụ thuộc vào nó.

**Bài học:** Email verification không tương đương quyền thay gốc tin cậy của tài khoản.

### Tình huống C — Người dùng đổi số điện thoại

**Bối cảnh:** Số cũ đã bị nhà mạng tái cấp, chủ tài khoản muốn nhận mã khôi phục ở số mới.

**Xử lý:** Không gửi SMS đến số cũ rồi coi phản hồi là bằng chứng danh tính; người đang giữ số cũ có thể là người khác. Chuyển sang authenticator dự phòng hoặc recovery được duyệt để **thay kênh liên hệ**, rồi xác minh số mới và thông báo theo chính sách.

**Bài học:** Quyền kiểm soát số điện thoại là một trạng thái **có thể thay đổi**, không phải định danh bất biến.

### Tình huống D — Mất điện thoại nhưng trình duyệt vẫn đăng nhập

**Bối cảnh:** Người dùng còn một session cũ trong laptop, không còn phương tiện MFA. Ứng dụng đề xuất gỡ TOTP ngay vì cookie vẫn còn hạn.

**Xử lý:** Đánh giá mức xác thực và độ mới của session, rủi ro chiếm phiên, phương tiện dự phòng đã đăng ký và policy recovery. Với tài khoản quan trọng, **không cho gỡ MFA chỉ dựa vào session cũ**; khi không thể reauthenticate thì chuyển sang recovery chính thức.

**Bài học:** Một phiên có thể duy trì quyền thao tác thường ngày nhưng **không đủ căn cứ để thay các phương tiện xác thực**.

## 14. Bài tập tình huống có lời giải

### Bài 1 — Ba câu hỏi bảo mật

**Đề:** Dịch vụ cho gỡ mọi yếu tố MFA sau khi trả lời đúng ba câu hỏi về tên trường, nơi sinh và thú cưng.

**Đáp án:** Không nên. Câu trả lời có thể bị tìm thấy/đoán và vẫn thuộc nhóm kiến thức. Chuyển sang authenticator dự phòng, recovery codes hoặc quy trình recovery tương xứng rủi ro; không coi ba câu hỏi là ba yếu tố.

### Bài 2 — Email và SMS trên một máy

**Đề:** Người dùng đọc email và SMS trên cùng điện thoại bị mất. Dịch vụ yêu cầu cả email OTP lẫn SMS OTP rồi tuyên bố an toàn.

**Đáp án:** Cùng thiết bị có thể là **điểm lỗi chung**. Hai mã không tự chứng minh hai yếu tố độc lập, và cả hai có thể bị phishing. Cần đánh giá đường recovery thực tế, không chỉ số lượng mã.

### Bài 3 — Link email đã hết hạn nhưng phiên đã cấp

**Đề:** Token email recovery hết hạn sau 10 phút, nhưng việc sử dụng nó trước đó đã gỡ MFA và cấp một phiên dài hạn.

**Đáp án:** Hết hạn token **không tự thu hồi phiên hoặc authenticator mới đã cấp**. Khi nghi lạm dụng, cần thu hồi phiên/token, credential thêm trái phép và điều tra luồng recovery.

### Bài 4 — Recovery code dùng hai lần

**Đề:** Hai request đồng thời dùng cùng một recovery code và đều được chấp nhận.

**Đáp án:** Phải tiêu thụ mã **một lần, nguyên tử** trong kho dữ liệu tin cậy, có giới hạn thử và liên kết đúng tài khoản. Một mã đã dùng không được khôi phục lại hiệu lực nhờ race condition.

### Bài 5 — Support nhận cuộc gọi “khẩn cấp”

**Đề:** Người gọi đọc đúng ngày sinh và địa chỉ, muốn nhân viên hỗ trợ gỡ khóa bảo mật của tài khoản quản trị.

**Đáp án:** Không đủ. Những thông tin đó có thể công khai hoặc đã lộ. Hỗ trợ phải tuân thủ quy trình xác minh tương xứng, có phê duyệt độc lập khi chính sách yêu cầu, ghi audit và không bỏ qua điều kiện vì sức ép thời gian.

### Bài 6 — Chuyển sang authenticator mới

**Đề:** Sau khi hoàn tất recovery, ứng dụng hiển thị QR TOTP mới và lập tức đánh dấu `active` mà không kiểm tra mã đầu tiên.

**Đáp án:** Phải dùng trạng thái `pending`, xác minh mã TOTP đầu tiên và điều kiện giao dịch trước khi kích hoạt. Hiển thị QR không chứng minh người dùng đã ràng buộc đúng ứng dụng xác thực; cần giữ bí mật seed và hủy seed pending nếu bị lộ.

### Bài 7 — Quy trình khôi phục có thời gian chờ

**Đề:** Hệ thống đặt thời gian chờ 24 giờ nhưng vẫn cho một phiên bị nghi đánh cắp cấp quyền quản trị trong thời gian đó.

**Đáp án:** Khoảng chờ **không thay thế cô lập phiên và kiểm soát quyền**. Nếu có nghi vấn chiếm phiên, cần áp dụng biện pháp ngăn lạm dụng kịp thời, đồng thời điều tra và xác minh recovery.

## 15. Bảng kiểm thử âm cho quy trình khôi phục

Thử trên **môi trường lab/tài khoản được phép** với dữ liệu và số liên hệ giả lập. Không thử chiếm số điện thoại, tài khoản email hoặc OTP của người khác.

| Ca thử | Điều kiện đầu vào | Kết quả mong đợi |
|---|---|---|
| 1. KBA đúng, không có bằng chứng khác | Trả lời đúng thông tin cá nhân có thể biết | Không gỡ MFA của tài khoản yêu cầu assurance mạnh |
| 2. Email link hợp lệ nhưng phương thức quá yếu | Token email đúng, thiếu recovery proof theo policy | Chặn thay authenticator; giữ nguyên mức bảo vệ |
| 3. SMS từ số cũ đã thay | Tin nhắn tới số không còn thuộc chủ tài khoản | Không dùng để tự động phê duyệt recovery |
| 4. Link đã được sử dụng | Gửi lại token sau khi dùng | Từ chối phát lại |
| 5. Hai request dùng cùng recovery code | Đồng thời gửi một mã hợp lệ | Chỉ một lần được chấp nhận |
| 6. Token sai account/mục đích | Dùng token xác minh email làm token gỡ MFA | Từ chối vì sai binding |
| 7. Scanner tự mở link | Request GET từ trình quét thư | Không tự động thay credential hoặc tiêu thụ bất hợp lý một token nhạy cảm |
| 8. Tài khoản đặc quyền có tín hiệu bị chiếm | Phiên lạ + yêu cầu reset MFA | Ngăn thay đổi không đủ chứng minh; kích hoạt kiểm tra/cô lập theo chính sách |
| 9. Recovery có xác minh nhưng enrollment thất bại | Authenticator mới chưa chứng minh quyền kiểm soát | Không kích hoạt credential mới |
| 10. Gỡ credential khi chưa có đường thay thế | Người dùng yêu cầu xóa phương tiện duy nhất | Cảnh báo/ràng buộc quy trình để tránh khóa người dùng, trừ khi cần cô lập khẩn cấp |
| 11. Nhân viên hỗ trợ ngoài quyền hạn | Support không được phân quyền cố thay MFA | Từ chối, audit và cảnh báo khi phù hợp |
| 12. Đổi email/số rồi reset ngay | Kênh recovery mới được thay trong phiên rủi ro | Áp chính sách xác minh lại, cảnh báo và giới hạn phù hợp |

**Tiêu chí nghiệm thu:** Không có đường recovery nào cấp **authenticator mới hoặc phiên có quyền cao hơn** chỉ nhờ một dữ kiện yếu khi chính sách yêu cầu bằng chứng mạnh. Mọi lần thay đổi phải truy vết được, có khả năng thu hồi và không tạo ngoại lệ vĩnh viễn.

## 16. Checklist thiết kế và vận hành

**Đối với đội phát triển/bảo mật**

- [ ] Phân biệt **quên password**, **thay authenticator khi còn phương tiện**, và **recovery khi mất mọi yếu tố**.
- [ ] Chính sách recovery được phân theo **rủi ro, quyền và mức bảo đảm**, không chỉ theo loại tài khoản hiển thị.
- [ ] **Không dùng KBA/câu hỏi cá nhân làm căn cứ duy nhất** để gỡ MFA, đặc biệt với tài khoản nhạy cảm.
- [ ] Email/SMS được xem là **kênh liên lạc hoặc tín hiệu bổ trợ** trừ khi chính sách đã chứng minh cách dùng cụ thể đáp ứng yêu cầu.
- [ ] Kiểm tra điểm lỗi chung giữa email, SMS, mật khẩu, IdP, thiết bị và kênh khôi phục.
- [ ] Ưu tiên **authenticator dự phòng/recovery code cấp trước**; có cơ chế hỗ trợ khi không còn các bằng chứng này.
- [ ] Đường hỗ trợ xác minh danh tính có quy trình, phân quyền, phê duyệt khi cần và audit đầy đủ.
- [ ] Recovery token ngẫu nhiên, đúng account/mục đích, hết hạn, dùng một lần và có giới hạn thử.
- [ ] Link reset không bị lộ qua log/referrer/open redirect; không kích hoạt đổi bảo mật chỉ bằng một lần GET.
- [ ] Có kiểm soát chống dò tài khoản, spam OTP, thay đổi kênh recovery hàng loạt và CSRF cho thao tác thay đổi trạng thái.
- [ ] Authenticator mới phải **chứng minh quyền kiểm soát** trước khi được kích hoạt.
- [ ] Credential cũ bị mất/chiếm được thu hồi; các **session/token** liên quan được xử lý theo phạm vi sự cố.
- [ ] Thông báo tới kênh **đã tồn tại trước thay đổi** khi khả thi, không đính kèm bí mật.
- [ ] Có khả năng phát hiện và xử lý việc hỗ trợ tự ý gỡ MFA, reset lặp lại hoặc thay kênh bất thường.
- [ ] Đã thử các trường hợp âm trong bảng ở mục 15, kể cả yêu cầu đồng thời.

**Đối với người dùng**

- [ ] Đăng ký phương tiện dự phòng khi còn kiểm soát tài khoản; kiểm tra định kỳ phương tiện đó có hoạt động.
- [ ] Cất recovery codes **riêng và an toàn**, không gửi qua chat/email hoặc chia sẻ cho người hỗ trợ.
- [ ] Bảo vệ hộp thư, số điện thoại và tài khoản đồng bộ passkey, vì chúng có thể ảnh hưởng recovery.
- [ ] Không cung cấp OTP, link reset, mã khôi phục hoặc mật khẩu cho người tự xưng là hỗ trợ.
- [ ] Khi mất thiết bị hoặc nghi chiếm tài khoản, báo qua **kênh chính thức**, kiểm tra phiên và phương tiện đã đăng ký.
- [ ] Sau recovery, rà soát danh sách authenticator, kênh khôi phục, phiên còn mở và cảnh báo bảo mật.

## 17. Tài liệu tham khảo và tổng kết

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator, binding, recovery, quản lý phiên và mức bảo đảm xác thực. Khi áp dụng yêu cầu cụ thể cần đối chiếu **đúng phiên bản tiêu chuẩn**.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): phương thức MFA, thay yếu tố, recovery, bảo vệ khỏi account takeover.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): token đặt lại, thời hạn, giới hạn thử, chống enumeration và tính nhất quán của luồng.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực, xác minh lại và xử lý các thao tác nhạy cảm.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): giới hạn phiên, cookie và thu hồi khi có sự cố.
- [CISA — Phishing-Resistant MFA](https://www.cisa.gov/resources-tools/resources/phishing-resistant-mfa): cơ sở ưu tiên xác thực chống phishing cho tài khoản có giá trị cao.

**Kết luận:** **Câu hỏi bảo mật** dễ bị biết trước hoặc đoán được; **email** chỉ chứng minh khả năng truy cập hộp thư; **SMS** chỉ phản ánh khả năng đọc tin ở số hiện tại và có rủi ro SIM swap/số tái cấp. Chúng có thể hỗ trợ liên lạc và một số quy trình được đánh giá rủi ro, nhưng **không tự là bằng chứng đủ mạnh để gỡ hoặc thay mọi authenticator MFA**. Muốn recovery vừa khả dụng vừa an toàn, cần chuẩn bị **phương tiện dự phòng**, kiểm tra quyền khôi phục theo policy, ràng buộc và xác minh authenticator mới, thu hồi credential/phiên cũ khi cần, cùng thông báo và audit đáng tin.
