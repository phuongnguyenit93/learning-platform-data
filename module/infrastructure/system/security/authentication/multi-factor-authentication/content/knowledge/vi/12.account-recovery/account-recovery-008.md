# Phương tiện dự phòng độc lập và nguy cơ khôi phục qua kênh đã bị chiếm

> **Chương:** Khôi phục quyền truy cập  
> **Phạm vi:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — hiểu bản chất xác thực đa yếu tố (MFA), các yếu tố liên quan và mức bảo đảm của việc chứng minh quyền kiểm soát tài khoản. Nội dung là **kiến thức bảo mật chung**, không phụ thuộc ngôn ngữ lập trình, hệ điều hành hoặc nhà cung cấp danh tính.

## 1. Tại sao phương án dự phòng đôi khi trở thành điểm yếu nhất?

Một tài khoản được bảo vệ bằng mật khẩu và khóa bảo mật FIDO2. Chủ tài khoản mất khóa. Ứng dụng hiển thị lựa chọn **“Không còn khóa? Nhận liên kết khôi phục qua email.”** Nếu kẻ tấn công đã kiểm soát hộp thư, họ có thể dùng chính luồng khôi phục để liên kết authenticator của mình, dù không có khóa FIDO2 của chủ tài khoản.

Trong tình huống khác, người dùng có hai cách nhận mã: SMS và ứng dụng tạo TOTP. Cả hai đều nằm trên **một điện thoại** đã bị đánh cắp. Khi chủ tài khoản mất máy, hai nút MFA khác nhau không tạo thành hai phương án dự phòng độc lập.

Vì vậy, câu hỏi thiết kế không phải chỉ là **“Có nút Quên MFA không?”** mà là:

> **Khi phương thức chính không còn sử dụng được, con đường dự phòng có thật sự độc lập với nguyên nhân gây mất quyền truy cập và có ngăn kẻ đang kiểm soát một kênh yếu chiếm luôn tài khoản không?**

Mục tiêu của bài là thiết kế dự phòng giúp **người dùng hợp lệ phục hồi được quyền truy cập**, nhưng không biến khôi phục thành **đường đăng nhập yếu hơn mặc định**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **authenticator dự phòng đã liên kết**, **mã khôi phục**, **địa chỉ nhận mã khôi phục**, **liên hệ khôi phục**, **thông báo bảo mật** và **khôi phục danh tính**.
2. Đánh giá tính độc lập theo thiết bị, tài khoản, nhà cung cấp, kênh liên lạc, vị trí cất giữ và quy trình hỗ trợ.
3. Phân tích vì sao email, số điện thoại, tài khoản đồng bộ hoặc helpdesk bị chiếm có thể làm vô hiệu MFA mạnh.
4. Áp dụng đúng những nguyên tắc chính của **NIST SP 800-63B-4 (ấn bản 2025)** cho phương thức recovery và các trường hợp AAL.
5. Thiết kế quy trình khôi phục có chứng cứ phù hợp, không chấp nhận mã từ điểm nhận do kẻ tấn công vừa thay đổi.
6. Kiểm soát liên kết authenticator mới, thu hồi cái cũ, phiên/token đã cấp và thông báo độc lập sau recovery.
7. Viết kịch bản kiểm thử để tìm các đường đi vòng và lỗi phụ thuộc chung.
8. Cân bằng bảo mật, quyền riêng tư, khả năng tiếp cận và vận hành trong lúc người dùng mất thiết bị.

## 2. Năm đối tượng dễ bị nhầm lẫn

| Đối tượng | Vai trò | Ví dụ | Không được suy ra |
|---|---|---|---|
| **Authenticator dự phòng đã liên kết** | Dùng trong một lần **xác thực thông thường** khi phương thức chính không sẵn có | Khóa bảo mật thứ hai; passkey ở thiết bị độc lập | Cứ có hai mục đăng ký là hai điểm lỗi độc lập |
| **Saved recovery code** | Bí mật được cấp **từ trước**, người dùng cất giữ để tham gia quy trình recovery | Mã in và cất riêng | Một mã bất kỳ luôn đủ khôi phục tài khoản AAL2 |
| **Issued recovery code** | Mã được cấp **khi cần recovery** qua địa chỉ khôi phục đã thiết lập | Mã gửi email, SMS, thoại hoặc thư bưu chính | Hộp thư hoặc số nhận mã chắc chắn thuộc người hợp lệ |
| **Recovery contact** | Người liên hệ tin cậy nhận mã/phối hợp quy trình recovery | Người thân hoặc người hỗ trợ đã đăng ký | Người này được phép tùy ý bỏ MFA hoặc tự chứng minh danh tính chủ tài khoản |
| **Notification address** | Nơi gửi thông báo để chủ tài khoản phát hiện thay đổi đáng ngờ | Email thứ hai, số khác, địa chỉ bưu chính | Nhận thông báo đồng nghĩa đã chứng minh quyền khôi phục |

Ngoài năm đối tượng trên, **lặp lại identity proofing** là một con đường khôi phục cho những tài khoản đã được kiểm chứng danh tính trong phạm vi tiêu chuẩn, khác với việc nhập OTP.

### 2.1. Authentication khác account recovery

Theo NIST SP 800-63B-4, **account recovery** xảy ra khi chủ tài khoản không còn kiểm soát những authenticator cần thiết để xác thực ở **AAL mong muốn**. Sau khi đáp ứng quy trình recovery, họ có thể **liên kết authenticator mới**.

Ngược lại, nếu chủ tài khoản quên mật khẩu nhưng vẫn dùng được một hoặc nhiều authenticator khác để xác thực phù hợp, thao tác thay mật khẩu có thể là **binding authenticator mới**, không phải recovery theo định nghĩa NIST.

Khôi phục tài khoản thường hiếm khi dùng, có thể tốn thời gian và đòi nhiều kiểm tra hơn login thông thường. **Không vì muốn giảm số cuộc gọi hỗ trợ mà gộp nó thành nút “bỏ qua MFA”.**

### 2.2. Một mã khôi phục có phải yếu tố MFA không?

Mã khôi phục là **bằng chứng trong một quy trình phục hồi** được quy định riêng. Nó không tự mang toàn bộ mức AAL của phương thức MFA bị mất; cũng không được xem là **TOTP, passkey hoặc một lần xác thực đa yếu tố bình thường** chỉ vì nó có một chuỗi ký tự dài.

Một hệ thống có thể dùng recovery code để hỗ trợ người dùng liên kết khóa mới rồi xác thực trở lại. Nhưng việc cho người chỉ có **một mã recovery** truy cập toàn bộ dữ liệu nhạy cảm mà không kiểm tra thêm có thể không đáp ứng quy trình khôi phục AAL2 và chính sách của tổ chức.

## 3. “Độc lập” phải xét theo điểm lỗi, không theo số lượng nút đăng nhập

Có hai ý khác nhau:

- **Độc lập về loại yếu tố:** mật khẩu là điều biết; khóa bảo mật là vật sở hữu. Hai mật khẩu vẫn chỉ thuộc một loại yếu tố.
- **Độc lập về đường phục hồi:** khi yếu tố chính bị mất hoặc bị chiếm, backup có bị mất/chiếm vì **cùng nguyên nhân** không?

Hai yếu tố khác nhóm có thể tạo MFA, nhưng phương án dự phòng vẫn chịu **lỗi chung**. Ví dụ, mật khẩu tài khoản và seed TOTP đều được lưu trong cùng password manager; chiếm tài khoản manager có thể ảnh hưởng cả hai.

### 3.1. Ma trận đánh giá tính độc lập

| Trục | Câu hỏi cần trả lời | Hai phương án tưởng độc lập nhưng không độc lập |
|---|---|---|
| **Thiết bị vật lý** | Có mất cùng lúc khi một máy hỏng/bị lấy trộm? | Passkey và TOTP chỉ trên một điện thoại |
| **Bí mật/credential** | Có cùng seed, khóa hoặc kho bí mật? | Hai app TOTP import **cùng seed** |
| **Tài khoản khôi phục** | Có dùng chung một email, Apple/Google account hoặc password manager? | Passkey sync và recovery code lưu trong cùng kho đang bị chiếm |
| **Kênh liên lạc** | Có cùng số, SIM, email forwarding hoặc thiết bị nhận? | SMS và voice tới cùng số bị SIM swap |
| **Hạ tầng xác minh** | Verifier/IdP vẫn hoạt động nếu provider lỗi? | TOTP và push đều cần cùng IdP đang sập |
| **Vị trí lưu giữ** | Có mất đồng thời do trộm, cháy, ngập, thất lạc hành lý? | Hai khóa bảo mật trong cùng ví |
| **Con người/quy trình** | Có cùng người hỗ trợ có thể reset cả hai? | Helpdesk có thể gỡ mọi MFA chỉ bằng thông tin cá nhân |
| **Quyền thay đổi** | Một kênh bị chiếm có thể tự đổi recovery address khác? | Email bị chiếm được dùng để xác nhận đổi số sang SIM của kẻ gian |

**Không cần đạt “độc lập tuyệt đối”.** Mục tiêu là loại bỏ những **common-mode failures** có tác động lớn trong mô hình đe dọa, và tài liệu hóa rủi ro còn lại.

### 3.2. Thử phép “mất một thành phần”

Hãy đặt từng giả định, rồi kiểm tra còn đường hợp lệ nào:

- Mất điện thoại: có một khóa bảo mật được giữ nơi khác không?
- Không vào email chính: recovery có phụ thuộc **chính email đó** không?
- SIM bị chuyển số: hệ thống có còn dùng SMS để xác minh yêu cầu đổi authenticator không?
- Tài khoản đồng bộ passkey bị chiếm: có đường khôi phục độc lập ngoài nhà cung cấp sync không?
- Nhà cung cấp MFA gặp outage: verifier có xác minh đường dự phòng khi IdP không hoạt động không?
- Nhân viên hỗ trợ bị lừa: chính sách có ngăn việc dùng một cuộc gọi để gỡ tất cả yếu tố không?

Nếu câu trả lời là “mọi đường đều đi qua cùng thành phần đang mất hoặc bị chiếm”, kế hoạch chưa phải phương án dự phòng có ý nghĩa.

### 3.3. Sơ đồ đường phụ thuộc chung

~~~mermaid
flowchart TB
    U["Người dùng"] --> P["Khóa/passkey chính trên điện thoại"]
    U --> T["Ứng dụng TOTP dự phòng trên cùng điện thoại"]
    U --> E["Email khôi phục đang đăng nhập trên điện thoại"]
    P --> D["Điện thoại bị mất/chiếm"]
    T --> D
    E --> D
    D --> R["Không còn đường độc lập; có thể mất cả mã và kênh recovery"]
    U --> K["Khóa dự phòng riêng, cất nơi khác"]
    U --> C["Saved recovery code lưu offline tách biệt"]
    K --> S["Đường dự phòng khác điểm lỗi"]
    C --> S
~~~

Sơ đồ **không khẳng định** cứ dùng điện thoại cho nhiều mục đích là sai. Nó cho thấy phải đánh giá hậu quả khi **một thiết bị hoặc tài khoản** bị mất/chiếm và xác minh backup vẫn còn thực sự dùng được.

## 4. Đường tấn công: khôi phục qua kênh đã bị chiếm

### 4.1. Hộp thư khôi phục bị chiếm

~~~text
Tài khoản dịch vụ:
  Đăng nhập chính: mật khẩu + khóa FIDO2
  Recovery: liên kết một lần qua email

Giả định:
  Kẻ tấn công đã chiếm email khôi phục.

Rủi ro:
  Kẻ tấn công yêu cầu recovery;
  nhận liên kết ở email đã chiếm;
  thay hoặc thêm authenticator của chính mình.

Điểm thất bại:
  Đường recovery dựa trên một kênh yếu hơn đăng nhập chính.
~~~

Đây là **mô hình rủi ro**, không phải hướng dẫn tấn công. Email bị chiếm có thể vì mật khẩu bị lộ, phiên mail vẫn hoạt động trên thiết bị mất, quyền tự động chuyển tiếp hoặc cơ chế recovery của chính email bị chiếm.

**Không coi “đã gửi tới email đã xác minh từ lâu” là bằng chứng người hợp lệ đang nhận.** Địa chỉ có thể còn đúng cú pháp nhưng quyền kiểm soát đã đổi. Với luồng recovery cần mức cao, **một email code không tự đáp ứng toàn bộ yêu cầu**.

### 4.2. SIM swap hoặc chuyển số trái phép

Kẻ gian kiểm soát số nhận SMS/voice OTP qua việc chuyển SIM, eSIM hoặc quyền thuê bao. Khi hệ thống cho khôi phục chỉ bằng **mã gửi tới số cũ đã bị chuyển**, mã có thể được tạo hoàn toàn đúng và chỉ dùng một lần nhưng vẫn tới người không hợp lệ.

Biện pháp trọng tâm:

- Xem số PSTN là điểm nhận **có thể đổi chủ/quyền kiểm soát**.
- Đánh giá các tín hiệu SIM change, number porting, thiết bị lạ và rủi ro tài khoản.
- Không tự đổi authenticator sang một số mới chỉ vì người yêu cầu chứng minh nhận được mã ở số đó.
- Cung cấp đường recovery khác không phụ thuộc số đang có nguy cơ.
- Nếu nghi SIM đã bị chiếm, **đừng tiếp tục gửi thêm mã recovery vào chính số ấy** như biện pháp xác minh duy nhất.

### 4.3. Tài khoản đồng bộ hoặc password manager bị chiếm

Một người dùng có passkey đồng bộ giữa thiết bị, mã TOTP và mã recovery đều lưu trong **một kho tài khoản cloud**. Sự thuận tiện giúp giảm rủi ro mất thiết bị đơn lẻ, nhưng có thể tạo **điểm phụ thuộc chung ở tài khoản sync và quy trình khôi phục của nó**.

Cần hỏi:

1. Ai có thể phục hồi kho trên thiết bị mới?
2. Khóa được mã hóa và quản lý thế nào trong hệ thống sync?
3. Có bản sao recovery code/seed ở nơi độc lập không?
4. Nếu tài khoản sync bị chiếm, người dùng có thể thu hồi credential tại dịch vụ gốc không?
5. Backup offline có tồn tại và có thể được dùng mà không cần đăng nhập kho cloud đang bị chiếm không?

**Không mặc định mọi syncable passkey đều dễ bị đánh cắp**; cần xem mô hình bảo vệ thực tế. Nhưng cũng không được gọi hai phương tiện “độc lập” khi chúng chỉ là **hai mục trong cùng kho đang bị mất quyền kiểm soát**.

### 4.4. Helpdesk và người liên hệ tin cậy bị lừa

Một cuộc gọi giả mạo chủ tài khoản hoặc người quản lý có thể gây áp lực: “Tôi mất cả điện thoại lẫn email, hãy tắt MFA ngay”. Nếu helpdesk chỉ hỏi tên, ngày sinh, phòng ban hoặc câu hỏi bí mật, dữ liệu có thể đã công khai hoặc bị lộ.

**Recovery contact** cũng có thể mất tài khoản email/điện thoại, bị lừa chuyển mã hoặc có xung đột quyền lợi. Nên có quy trình đã đăng ký từ trước, giới hạn quyền của contact, giám sát và phương án nếu chính contact cũng bị chiếm.

### 4.5. Thông báo khôi phục gửi về chính kênh đang bị chiếm

Giả sử recovery code được gửi tới email bị chiếm; sau khi thành công, hệ thống cũng chỉ gửi thông báo “đã đổi MFA” tới **chính email ấy**. Kẻ tấn công có thể xóa thông báo và người chủ thật không biết.

**Kênh gửi bằng chứng recovery** và **kênh thông báo phát hiện gian lận** cần được xem là hai chức năng riêng, ưu tiên đường độc lập khi khả thi. Gửi thông báo tới số/email **mới do người yêu cầu vừa nhập** không phải bằng chứng đã thông báo cho chủ tài khoản trước đó.

## 5. Authenticator dự phòng đã liên kết: phòng ngừa trước khi phải recovery

NIST SP 800-63B-4 khuyến khích người dùng duy trì **ít nhất hai cách xác thực khác nhau** và yêu cầu CSP cho phép liên kết nhiều authenticator với tài khoản. Đây là biện pháp giảm số lần cần account recovery thực sự.

### 5.1. Ví dụ lựa chọn

| Phương thức chính | Dự phòng gợi ý | Độc lập ở đâu? | Giới hạn cần kiểm tra |
|---|---|---|---|
| Passkey trên điện thoại | Khóa FIDO2 riêng được lưu ở nơi an toàn | Khác thiết bị, có thể khác tài khoản sync | Cả hai có thể vẫn cần cùng RP/IdP để xác minh |
| Khóa bảo mật trên móc chìa khóa | Khóa bảo mật thứ hai ở vị trí khác | Khác vật lý và nơi cất | Cùng dòng firmware/lỗi sản phẩm có thể là phụ thuộc chung |
| Mật khẩu + TOTP trên máy A | Authenticator mật mã độc lập trên thiết bị B | Khác thiết bị/secret | Phải đáp ứng AAL/phishing resistance của hành động |
| Push MFA trên điện thoại | TOTP/khóa đã liên kết trước, verifier còn hoạt động | Có thể không phụ thuộc push gateway | Nếu IdP/verification API sập, fallback có thể không hoạt động |
| Passkey đồng bộ | Khóa bảo mật độc lập và cất riêng | Không phụ thuộc hoàn toàn recovery của cloud sync | Cần xác minh khả năng đăng nhập thực tế và policy |
| Không sở hữu smartphone | Khóa vật lý/token phù hợp và phương thức dự phòng khác | Không phụ thuộc số điện thoại cá nhân | Phải hỗ trợ accessibility và chi phí cấp phát |

### 5.2. Khi nào nên liên kết dự phòng?

**Trước khi xảy ra sự cố**, khi người dùng còn authenticator hợp lệ. Thêm authenticator là thao tác bảo mật nhạy cảm, không thể cho phép người chỉ biết mật khẩu đăng ký một thiết bị mới chỉ vì họ nhấn “Tôi mất MFA”.

Theo NIST, khi thêm authenticator sau enrollment, CSP phải yêu cầu xác thực ở mức **thấp hơn trong hai mức**: AAL cao nhất tài khoản hiện có và AAL cao nhất authenticator mới dự kiến được dùng. CSP phải gửi thông báo độc lập với giao dịch liên kết.

Một trình tự an toàn:

1. Người dùng xác thực đủ mức để **thêm authenticator mới**.
2. Hệ thống kiểm tra loại/phạm vi sử dụng và quyền của người yêu cầu.
3. Credential mới được tạo/đăng ký qua kênh được bảo vệ.
4. Người dùng **thử xác thực với authenticator mới**.
5. Hệ thống ghi binding, gửi thông báo và cho người dùng xem danh sách phương tiện.
6. Người dùng cất phương tiện dự phòng tại **vị trí khác điểm lỗi chính**.
7. Có quy trình thu hồi nhanh nếu backup bị mất hoặc đã bị người khác dùng.

### 5.3. Hai bản sao không tự là hai authenticator độc lập

Hai điện thoại cùng import một **TOTP seed** tạo mã giống nhau. Mất/ lộ seed là nguy cơ chung. Hai ứng dụng lấy cùng credential từ một kho cloud cũng không tự tạo hai đường bảo vệ độc lập ở lớp bí mật.

Trong khi đó hai khóa bảo mật có **private key/credential độc lập** có thể cung cấp dự phòng tốt hơn cho việc mất một khóa, nếu được đăng ký và lưu riêng. Mức độ độc lập còn phụ thuộc nhà sản xuất, firmware và hạ tầng xác minh.

**Đăng ký nhiều phương tiện không tự làm tăng AAL**. AAL của phiên vẫn phụ thuộc bằng chứng thực tế được sử dụng trong lần xác thực đó.

## 6. Saved recovery code: một bí mật dự phòng cần được giữ riêng

**Saved recovery code** được CSP cấp trước, nhằm được người dùng giữ an toàn và trình ra khi cần recovery. Đây **không phải TOTP sáu chữ số đang đổi liên tục**.

Theo NIST SP 800-63B-4:

- Mã phải chứa ít nhất **64 bit ngẫu nhiên** từ bộ sinh được phê duyệt.
- Mã nên được giữ **offline**, ví dụ in ra hoặc viết ra và cất an toàn.
- CSP phải lưu mã ở dạng **hash bằng hàm một chiều được phê duyệt**, không lưu bản rõ như dữ liệu hiển thị lại.
- Verifier phải **giới hạn thử sai** theo điều khoản liên quan.
- Khi đã sử dụng, mã phải bị **vô hiệu hóa**, đồng thời CSP phải **cấp mã saved recovery mới**.
- Việc cấp mã thay thế cũng phát sinh yêu cầu **thông báo recovery** theo tiêu chuẩn.

### 6.1. Cách giữ mã thực sự độc lập

**Mẫu tốt:** tài khoản chính dùng passkey trên điện thoại, còn recovery code được in và cất trong nơi bảo vệ khác. Nếu điện thoại bị mất, bản mã không mất cùng nó.

**Mẫu có điểm lỗi chung:** recovery code được chụp ảnh rồi chỉ lưu trong thư viện ảnh của chính điện thoại; hoặc lưu trong password manager có tài khoản recovery **phụ thuộc cùng email đang bị chiếm**.

Không có nghĩa lưu trong password manager luôn sai; phải đánh giá cách mã hóa, tài khoản quản lý, thiết bị và khả năng phục hồi. Điều quan trọng là **đường lấy mã vẫn hoạt động và còn đáng tin khi kênh chính mất hoặc bị chiếm**.

**Không gửi saved recovery code thật qua chat/ticket**, không sao chép vào ảnh minh họa hoặc log. Người dùng có thể cần hướng dẫn về nơi cất, cách tìm khi mất thiết bị và cách tiêu hủy mã cũ sau khi dùng.

### 6.2. Mã recovery không tự đủ cho AAL2

Ví dụ một người có **một saved recovery code** và không còn authenticator khác. Với tài khoản có mức xác thực cao nhất AAL2, NIST yêu cầu một **tổ hợp recovery được cho phép**, không phải cứ một mã saved code là khôi phục đầy đủ. Phần 9 sẽ nêu điều kiện chính xác.

## 7. Issued recovery code: kênh nhận mã có thể đã đổi chủ

**Issued recovery code** được phát khi người dùng yêu cầu phục hồi, tới **địa chỉ recovery đã đăng ký và xác minh theo quy trình**. Địa chỉ có thể là email, số nhận SMS/thoại hoặc địa chỉ bưu chính.

NIST SP 800-63B-4 yêu cầu:

- Mã có ít nhất **sáu chữ số thập phân ngẫu nhiên** hoặc tương đương, do nguồn ngẫu nhiên được phê duyệt tạo.
- Verifier phải áp dụng **throttling**.
- Mã có hạn tối đa theo phương thức chuyển phát: **10 phút với SMS/voice**, **24 giờ với email**; thư bưu chính có thời hạn riêng dài hơn theo địa lý và điều khoản của tiêu chuẩn.
- Một địa chỉ recovery mới chưa được chứng thực qua identity proofing phải được **xác minh trước khi thiết lập**.
- CSP phải cho phép người dùng có **ít nhất hai địa chỉ recovery**.

**Lưu ý quan trọng:** NIST **không cho dùng email làm out-of-band authenticator cho đăng nhập**; nhưng email có thể được dùng để **chuyển issued recovery code** trong quy trình account recovery. Hai mục đích khác nhau và không thể hoán đổi.

### 7.1. Kênh nhận mã không phải bằng chứng duy nhất về quyền sở hữu tài khoản

Một mã tới email bị chiếm hoặc SIM đã chuyển số có thể được nhập đúng trước khi hết hạn. Điều đó chỉ chứng minh bên nhập có **quyền nhận mã qua kênh ấy**, không chắc là chủ tài khoản đã đăng ký.

Khi thiết kế recovery:

- Chỉ dùng **địa chỉ đã thiết lập và được xác minh** theo chính sách; không nhận một địa chỉ mới tùy ý trong bước đầu rồi gửi mã tới đó để “chứng minh chủ tài khoản”.
- Kiểm tra những dấu hiệu quyền kiểm soát địa chỉ có thể đã thay đổi.
- Xem xét **bằng chứng thứ hai thuộc phương thức recovery khác** hoặc authenticator khác đã liên kết theo mức yêu cầu.
- Không để một kênh bị chiếm vừa **phát mã**, vừa **cho đổi địa chỉ khác**, vừa **nhận thông báo duy nhất** mà không có kiểm soát độc lập.
- Áp giới hạn thử/gửi mã, hạn dùng, chống phát lại và audit.

### 7.2. “Hai mã gửi hai nơi” có thực sự độc lập theo NIST?

Giả sử AAL2 yêu cầu **hai recovery codes từ hai phương thức khác nhau**. Người dùng nhận:

- Mã thứ nhất qua email chính.
- Mã thứ hai qua SMS.

Cả hai đều là **issued recovery codes**. Dù khác kênh chuyển phát, chúng **không phải hai phương thức khác nhau trong bộ phân loại NIST** (saved, issued, recovery contact).

Một tổ hợp đúng theo lựa chọn này có thể là **saved code + issued code**, hoặc **issued code + code qua recovery contact**, nếu tất cả điều kiện khác đáp ứng. Còn lựa chọn recovery khác của NIST là **một recovery code + một single-factor authenticator đã liên kết**.

Đây là khác biệt quan trọng giữa **tách biệt về kỹ thuật** và **đáp ứng định nghĩa phương thức recovery chuẩn tắc**. Cần cả hai, không chỉ đếm tổng số tin nhắn.

## 8. Recovery contact và lặp lại kiểm chứng danh tính

### 8.1. Recovery contact là người hỗ trợ, không phải “quản trị viên tài khoản”

NIST nhận diện **recovery contacts** là một nhóm phương thức. CSP có thể cho người dùng đăng ký một hoặc nhiều địa chỉ của người liên hệ tin cậy để họ nhận issued recovery code và giúp chuyển mã cho người dùng.

Những điểm cần kiểm tra:

1. Contact đã được **người dùng liên kết trước** theo quy trình phù hợp, không phải người gọi tới tự nhận quen biết.
2. Người liên hệ có **phương thức liên lạc đáng tin**, không phụ thuộc hoàn toàn vào tài khoản bị mất.
3. CSP cho người dùng **xem và quản lý danh sách contact**.
4. Việc thay contact là thao tác nhạy cảm, không thể được phê duyệt chỉ bằng cùng contact mới do kẻ tấn công thêm.
5. Contact không có quyền tự đổi mật khẩu, thêm authenticator hoặc chuyển tài sản chỉ vì được liệt kê.
6. Có lối xử lý khi contact không phản hồi, mất khả năng liên lạc hoặc chính contact bị chiếm tài khoản.

NIST cho phép thời hạn mã gửi qua recovery contact được kéo dài thêm theo điều kiện riêng để người này chuyển mã tới subscriber. **Không coi thời hạn dài hơn là lý do bỏ giới hạn thử hoặc gửi mã hàng loạt.**

### 8.2. Repeated identity proofing

Với tài khoản đã trải qua identity proofing ở mức phù hợp, một đường recovery có thể là **thực hiện lại các bước kiểm chứng danh tính** cần thiết và xác nhận người yêu cầu tương ứng với danh tính đã thiết lập trước.

Điều này khác với:

- Hỏi ngày sinh, tên mẹ hoặc địa chỉ có thể tìm trên mạng.
- Nhờ đồng nghiệp nói “tôi biết người này”.
- Gửi mã tới hộp thư mới do người yêu cầu vừa nhập.

Để dùng identity reproofing cần có **dữ liệu/chu trình đã được thiết lập**, đối chiếu chuẩn mực về IAL, quyền riêng tư, lưu giữ tài liệu và xác minh bằng chứng. **Không thể “reproof” một tài khoản chưa từng có identity proofing** bằng cách tự bịa hồ sơ giấy tờ sau sự cố.

### 8.3. Kiểm soát helpdesk

Nếu tổ chức hỗ trợ qua nhân viên:

- Dùng **quy trình được mô tả và kiểm toán**, không tự quyết định theo cảm tính.
- Không dùng thông tin cá nhân dễ biết như ngày sinh hoặc mã nhân viên làm bằng chứng duy nhất.
- Giới hạn ai được mở recovery, phê duyệt theo rủi ro và phân tách trách nhiệm khi phù hợp.
- Không để support đọc hoặc xuất seed TOTP, private key và recovery codes đang còn hiệu lực.
- Ghi case ID, các điều kiện đã đáp ứng, ai quyết định, authenticator nào được thêm/thu hồi.
- Gửi thông báo qua các địa chỉ đã liên kết độc lập theo tiêu chuẩn.
- Với tài khoản đặc quyền, xem xét kiểm tra tăng cường, khoảng chờ và giám sát giao dịch sau phục hồi.

Đây là **kiểm soát quản trị khôi phục**, không phải khuyến nghị dùng một cuộc gọi điện thoại thay cho MFA.

## 9. Điều kiện recovery theo NIST SP 800-63B-4

NIST SP 800-63B-4 (tháng 7/2025) đưa ra yêu cầu dựa trên **IAL** và **AAL cao nhất mà tài khoản có thể sử dụng**. Bảng dưới đây tóm tắt để giải thích chính sách, **không thay thế nguyên văn tiêu chuẩn**.

| Trường hợp | Yêu cầu/điều kiện recovery chính |
|---|---|
| **Tài khoản chưa identity-proofed** | Dùng saved recovery code, issued recovery code hoặc recovery contact theo chính sách; **không dùng reproofing** nếu chưa hề proofing |
| **Tài khoản tối đa AAL2** | Một trong ba: **(1)** hai recovery codes thuộc **hai phương thức khác nhau** trong saved/issued/recovery contacts; **(2)** một recovery code thuộc tập đó **cộng** xác thực bằng một single-factor authenticator đã liên kết; **(3)** lặp lại identity proofing nếu tài khoản đã proofed |
| **Tài khoản có AAL3, đã proofed IAL1 hoặc IAL2** | Yêu cầu recovery **như AAL2** theo điều khoản tương ứng |
| **Tài khoản có AAL3, đã proofed IAL3** | Phải thực hiện **biometric comparison** với đặc điểm sinh trắc thu trong buổi proofing ban đầu **on-site attended** theo NIST SP 800-63A; có thể còn yêu cầu trình bằng chứng gốc |

**Không được rút gọn thành “AAL3 chỉ cần hai mã”**: điều kiện còn phụ thuộc **IAL đã proofing**. Ngược lại, không nên tuyên bố mọi tài khoản AAL3 đều phải dùng quy trình IAL3 nếu chúng không được proofed ở IAL3.

### 9.1. Recovery được hoàn tất có nghĩa gì?

Một recovery thành công là cơ sở để **liên kết authenticator mới** với tài khoản. Sau đó mới có thể thực hiện **xác thực thường ngày** theo AAL mục tiêu.

Không nên nâng một phiên vốn chỉ dùng password lên AAL2/AAL3 chỉ vì có sự kiện recovery. Cần theo dõi:

- Trạng thái/quyết định recovery.
- Credential mới được liên kết và kiểm chứng.
- Những authenticator cũ nào đã bị thu hồi.
- Phiên nào được phát hành sau **lần xác thực thực tế**.
- Những giới hạn sau phục hồi theo chính sách rủi ro.

### 9.2. Reporting compromise có thể đơn giản hơn recovery — nhưng không cấp quyền đăng nhập

NIST cho phép cung cấp phương thức để chủ tài khoản **báo mất hoặc nghi lộ authenticator**, trong đó việc dùng một backup password/physical authenticator có thể đủ cho mục đích **báo cáo** theo quy định. Đây **không đồng nghĩa** đủ bằng chứng để cấp lại toàn bộ quyền truy cập AAL2.

Phải tách rõ chức năng **“Báo mất để đình chỉ yếu tố”** và **“Chứng minh quyền khôi phục để liên kết yếu tố mới/đăng nhập”**. Có thể áp dụng biện pháp phòng vệ nhanh khi nghi lộ mà vẫn không tự cho người báo quyền thay authenticator.

## 10. Quy trình recovery an toàn khi một kênh đã bị chiếm

Một quy trình khả thi cần có **hai nhánh**: người dùng còn phương tiện khác đủ điều kiện và người dùng đã mất toàn bộ phương tiện cần thiết.

~~~mermaid
flowchart TD
    A["Người dùng yêu cầu hỗ trợ vì mất MFA"] --> B["Xác định loại sự cố: mất / hỏng / nghi bị chiếm"]
    B --> C{"Có authenticator đã liên kết khác đủ điều kiện?"}
    C -->|Có| D["Xác thực bằng backup; bảo vệ thao tác binding"]
    C -->|Không| E["Vào account recovery theo IAL/AAL"]
    E --> F["Lập bản đồ kênh/secret có thể đã bị chiếm"]
    F --> G{"Có đủ bằng chứng recovery từ đường còn tin cậy?"}
    G -->|Không| H["Từ chối cấp quyền; điều tra / hỗ trợ có giám sát"]
    G -->|Có| I["Kiểm tra rủi ro và xác nhận recovery hợp lệ"]
    D --> J["Liên kết authenticator mới, thử hoạt động"]
    I --> J
    J --> K["Thu hồi yếu tố mất/bị chiếm, rà soát phiên/token"]
    K --> L["Thông báo độc lập qua địa chỉ đã có"]
    L --> M["Audit, theo dõi bất thường và hoàn tất"]
~~~

### 10.1. Các bất biến phải giữ

1. **Kênh nghi bị chiếm không được là bằng chứng duy nhất** cho hành động cấp quyền lại khi chính sách yêu cầu nhiều chứng cứ.
2. **Địa chỉ vừa được người yêu cầu thêm** không tự đủ để xác minh quyền recovery của tài khoản cũ.
3. **Một request recovery có định danh, thời hạn, trạng thái, số lần thử và người chịu trách nhiệm.**
4. **Không sử dụng lại mã recovery** sau khi đã được chấp nhận; chống replay và race condition nhiều node.
5. **Không reset bộ đếm thử sai** tùy tiện bằng resend, đổi kênh hoặc mở tab khác.
6. **Không bỏ qua chính sách binding** chỉ vì recovery đã mở; phải xác minh credential mới đủ điều kiện.
7. **Không nâng mức AAL của phiên** chỉ từ trạng thái recovery thành công.
8. **Không giữ yếu tố bị chiếm hoạt động lâu hơn cần thiết** chỉ để tránh làm khó người dùng.
9. **Không xem thông báo đã gửi là thông báo được chủ tài khoản thật đọc**.
10. **Không giả định thu hồi authenticator tự thu hồi các session/access tokens** đã cấp trước đó.

### 10.2. Ba kết quả khác nhau cần hiển thị cho người vận hành

~~~text
RECOVERY_VERIFIED:
  Đã đủ bằng chứng recovery theo chính sách.
  Chưa mặc nhiên có một phiên đạt AAL mục tiêu.

RECOVERY_REJECTED:
  Bằng chứng không đạt, hết hạn, không đúng phương thức hoặc rủi ro không chấp nhận.

RECOVERY_PENDING_REVIEW:
  Chưa thể kết luận đáng tin; cần đối chiếu bổ sung hoặc hỗ trợ được phê duyệt.
  KHÔNG chuyển trạng thái này thành "đã xác thực".
~~~

Đây là **đặc tả trạng thái minh họa**, không phải API tiêu chuẩn của NIST.

### 10.3. Nếu kênh nhận đang bị chiếm thật

Ví dụ email recovery đã bị attacker kiểm soát:

- Đưa email ấy vào danh sách **nghi bị chiếm**; không dùng như bằng chứng độc lập duy nhất.
- Kiểm tra các authenticator còn dùng được, saved codes offline, contacts khác và identity reproofing (nếu áp dụng).
- Yêu cầu bằng chứng phù hợp với AAL/IAL và rủi ro của tài khoản.
- Nếu không đủ, **không cấp credential mới**, chuyển quy trình hỗ trợ có giám sát.
- Sau khi người dùng hợp lệ được xác minh, bảo vệ/đổi kênh email, liên kết authenticator mới và thu hồi những phương tiện kẻ gian có thể đang dùng.
- Rà soát **các phiên, refresh tokens, access tokens, recovery addresses, forwarding rules và thay đổi quyền** trong khoảng nghi bị chiếm.

Việc khôi phục hộp thư thuộc trách nhiệm của nhà cung cấp email; CSP của dịch vụ phải **không giả định** hộp thư tự trở lại đáng tin chỉ vì chủ tài khoản đổi mật khẩu email.

## 11. Thông báo bảo mật: không gửi về một điểm lỗi duy nhất

NIST SP 800-63B-4 yêu cầu account recovery **phát sinh thông báo** tới subscriber hoặc người được chỉ định. Với việc thêm authenticator, thông báo phải **độc lập với giao dịch binding**.

Các yêu cầu về địa chỉ thông báo bao gồm:

- CSP phải hỗ trợ **ít nhất hai địa chỉ thông báo** trên mỗi tài khoản.
- Các loại địa chỉ có thể là email, SMS/voice, push, bưu chính.
- Thông báo được gửi tới các địa chỉ theo quy định NIST; có **điều kiện đặc biệt về bưu chính**, nhất là recovery của tài khoản AAL3 hoặc khi kênh còn lại trùng địa chỉ đã nhận issued recovery code.
- Thông báo cần nêu cách người nhận **phản đối/báo giao dịch không do mình thực hiện**.

### 11.1. Thông báo hữu ích nên chứa gì?

~~~text
[SERVICE] Có yêu cầu khôi phục quyền truy cập tài khoản của bạn.
Thời điểm: [thời gian].
Hành động: thêm phương thức xác thực mới sau quy trình recovery.

Nếu bạn không thực hiện yêu cầu này:
  - Truy cập ứng dụng/website chính thức theo địa chỉ bạn đã biết.
  - Dùng chức năng báo sự cố hoặc liên hệ kênh hỗ trợ chính thức.
  - Không chia sẻ mã xác thực hoặc mã khôi phục cho người tự xưng hỗ trợ.

Không có seed, recovery code, private key hoặc liên kết bí mật trong thông báo.
~~~

**Không thay thông báo độc lập bằng một email chỉ tới địa chỉ mới do người đang yêu cầu recovery vừa nhập.** Điều đó cho kẻ gian cơ hội vừa tạo chứng cứ, vừa tiếp nhận cảnh báo.

### 11.2. Thông báo không phải bước kiểm chứng quyền khôi phục

Thông báo giúp phát hiện gian lận, không chứng minh chủ tài khoản đã thực hiện hành động. Một email được ghi trạng thái `delivered` không có nghĩa người hợp lệ đã đọc. Cần thực hiện các **kiểm tra recovery trước** khi cấp binding mới, đồng thời có kênh xử lý phản đối.

## 12. Thu hồi yếu tố, phiên và quyền sau recovery

Khi recovery thành công hoặc phát hiện bị chiếm, cần phân biệt ba đối tượng:

| Hành động | Tác động | Việc nó **không tự làm** |
|---|---|---|
| **Revoke authenticator** | Seed, passkey/khóa hoặc số nhận OTP cũ không được dùng cho **lần xác thực mới** | Không mặc định hủy session cookie/token đã cấp |
| **Revoke session** | Ngừng chấp nhận session được chọn | Không tự xóa seed TOTP bị lộ |
| **Revoke refresh/access token hoặc grant** | Ngăn/giới hạn quyền API theo cơ chế token | Không tự thay binding authenticator |
| **Đổi recovery address** | Thay nơi nhận mã/thông báo tương lai theo chính sách | Không mặc nhiên làm kênh cũ hết truy cập dữ liệu đã nhận |
| **Khóa tạm tài khoản** | Giảm hành động rủi ro khi chưa rõ ai là chủ thật | Không thay quá trình xác minh và phục hồi có kiểm soát |

Ví dụ: điện thoại bị lấy cắp có passkey, TOTP và session ứng dụng. Chỉ xóa passkey khỏi tài khoản có thể ngăn login mới bằng khóa đó, nhưng session/refresh token trên máy vẫn cần được xem xét thu hồi. Chỉ logout session có thể ngăn phiên cũ nhưng kẻ gian vẫn còn seed TOTP để thử xác thực sau này.

### 12.1. Khi nào nên thu hồi rộng?

- Có bằng chứng **session hijacking hoặc authenticator compromise**: xem xét thu hồi phiên/token liên quan, hạn chế hành động nhạy cảm và liên kết lại phương thức.
- Chỉ mất một khóa vật lý còn được PIN bảo vệ và không có dấu hiệu dùng trái phép: vẫn phải thu hồi khóa mất, nhưng phạm vi thu hồi phiên có thể được quyết định theo rủi ro.
- **SIM swap**: ngừng tin kênh số đã bị chiếm, rà soát các lần OTP và giao dịch liên quan.
- **Recovery bị lợi dụng**: thu hồi credential kẻ gian vừa thêm, khóa những phiên/tokens có liên quan, điều tra thay đổi email/số/contact.

Không có một lệnh “xóa mọi thứ” thay thế được việc xác định **đường nào kẻ tấn công còn kiểm soát**.

## 13. Chính sách theo mức rủi ro và khả năng tiếp cận

Các ví dụ sau là **ma trận gợi ý thiết kế**, không phải nghĩa vụ NIST áp cho tất cả lĩnh vực.

| Tài khoản/tình huống | Dự phòng nên chuẩn bị | Quy trình khi mất toàn bộ yếu tố | Chú ý đặc biệt |
|---|---|---|---|
| Tài khoản cá nhân thông thường | Authenticator thứ hai và saved codes lưu tách biệt | Recovery theo AAL/IAL thực tế | Không khóa mọi người vào một smartphone/số |
| Có dữ liệu cá nhân nhạy cảm | Ưu tiên phương thức chống phishing và backup khác điểm lỗi | Bằng chứng recovery đủ mức, kiểm tra kênh bị chiếm | Bảo vệ phiên và thông báo |
| Quản trị viên IAM/IdP | Nhiều khóa vật lý độc lập, phân tách nơi giữ | Quy trình nghiêm ngặt, giám sát và phê duyệt phù hợp | Không dùng helpdesk password-only để thay khóa |
| Người dùng không có smartphone | Khóa/token tương thích hoặc giải pháp đủ mức | Recovery accessible đã chuẩn bị | Không bắt buộc SMS/biometrics làm lựa chọn duy nhất |
| Mất thiết bị trong chuyến đi | Backup khác vị trí hoặc mã offline được giữ hợp lý | Không tin mặc định email/SIM trên cùng máy mất | Xác minh điểm lỗi chung |
| Kênh recovery nghi đã bị chiếm | Kênh và phương thức độc lập từ trước | Đình chỉ sử dụng kênh nghi vấn, dùng bằng chứng khác | Không gửi mã tới địa chỉ mới tùy ý |
| Tổ chức bị outage IdP/MFA | Đường quản trị khẩn cấp có phụ thuộc khác | Runbook khôi phục hạ tầng riêng | Backup authenticator vẫn cần verifier/IdP hoạt động |

### 13.1. Không đánh đổi accessibility bằng bypass mặc định

Người không thể dùng sinh trắc, không có điện thoại, khiếm thị hoặc khó tiếp cận mạng cần phương thức khác đủ mức bảo đảm. Đối với dịch vụ công cộng, không nên bắt người dùng giữ một thiết bị đắt tiền như điều kiện duy nhất để không mất tài khoản.

Nhưng **không giải quyết khó khăn sử dụng bằng một câu hỏi bí mật dễ đoán**. Cần thiết kế recovery sớm, có hỗ trợ, giải thích rõ thời gian chờ và cách kiểm tra tình trạng mà không tiết lộ thông tin nhạy cảm.

## 14. Bộ kiểm thử nghiệm thu: tìm lối đi qua kênh đã bị chiếm

Toàn bộ thử nghiệm phải dùng tài khoản/địa chỉ/thiết bị **được cho phép** và bí mật giả trong môi trường thử. Không chiếm hộp thư, SIM hay tài khoản thực của người khác.

| Mã | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T01 | Mất điện thoại chính, còn khóa bảo mật đã liên kết khác | Đăng nhập được khi đủ AAL; không cần recovery nếu phương thức còn phù hợp |
| T02 | Hai ứng dụng TOTP import cùng seed | Nhận diện là **cùng bí mật**, không phải hai đường recovery độc lập |
| T03 | Backup key được cất chung ví với key chính | Ghi nhận lỗi chung trong đánh giá rủi ro |
| T04 | Recovery code chỉ lưu trên điện thoại vừa mất | Phát hiện phương án dự phòng không còn sử dụng được |
| T05 | Saved recovery code được dùng hợp lệ | Mã bị vô hiệu một lần; cấp mã saved mới theo NIST |
| T06 | Gửi lại saved code đã tiêu thụ | Bị từ chối, kể cả trên node khác |
| T07 | Đoán nhiều saved/issued codes | Throttling theo tài khoản và policy |
| T08 | Issued code gửi email đã đăng ký nhưng bị đánh dấu compromised | Không tự chấp nhận đây là bằng chứng duy nhất đủ recovery |
| T09 | Issued code gửi tới **địa chỉ mới vừa nhập** | Không mặc định thiết lập/chấp nhận địa chỉ recovery nếu chưa xác minh theo quy trình |
| T10 | SMS recovery code hết quá 10 phút | Từ chối theo NIST |
| T11 | Email recovery code hết quá 24 giờ | Từ chối theo NIST |
| T12 | Hai issued codes khác kênh (SMS và email) cho tài khoản AAL2 | Không được tính thành **hai phương thức recovery khác loại** theo lựa chọn hai mã của NIST |
| T13 | Saved code + issued code với các điều kiện liên quan | Có thể đủ lựa chọn hai phương thức recovery ở AAL2 |
| T14 | Một recovery code + một single-factor authenticator đã liên kết | Có thể đủ theo lựa chọn AAL2, sau khi xác minh từng chứng cứ |
| T15 | Tài khoản chưa identity-proofed yêu cầu reproofing | Không coi đây là lựa chọn recovery theo NIST cho tài khoản chưa proofed |
| T16 | Tài khoản AAL3 đã proofed IAL3 | Thực hiện yêu cầu biometric comparison đặc thù trước recovery |
| T17 | Kẻ giữ email khôi phục thử thay số và recovery contact mới | Không cho thay các kênh đó chỉ từ email đã có nguy cơ |
| T18 | Helpdesk chỉ được cung cấp tên/ngày sinh | Không cho gỡ MFA và bind khóa mới |
| T19 | Recovery contact bị xóa/thay trái phép | Yêu cầu xác thực đủ mức, audit và notification |
| T20 | Recovery thành công và thêm authenticator mới | Credential mới được kiểm chứng; binding mới ghi nhận |
| T21 | Authenticator cũ đã thu hồi sau sự cố | Không còn dùng cho login mới |
| T22 | Session/token cũ còn trên thiết bị mất | Kiểm tra phạm vi revoke riêng, không coi gỡ authenticator là đủ |
| T23 | Thông báo chỉ gửi về email đang bị chiếm | **Fail thiết kế kênh cảnh báo độc lập**; áp đường thông báo khác theo policy |
| T24 | Người dùng báo “Tôi không thực hiện recovery” | Có quy trình chặn, điều tra, phục hồi và lưu chứng cứ |
| T25 | Hai request recovery đồng thời dùng cùng một mã | Chỉ một request có thể tiêu thụ mã thành công |
| T26 | Resend mã recovery sau nhiều lần nhập sai | Ngân sách thử không được reset trái chính sách |
| T27 | Người dùng hợp lệ không có smartphone/sinh trắc | Có phương án recovery phù hợp, đủ bảo đảm và tiếp cận được |
| T28 | Đăng nhập ở AAL1 sau recovery rồi truy cập thao tác AAL2 | Không tự nâng mức; cần sự kiện xác thực đạt chính sách |
| T29 | Provider MFA/IdP không khả dụng | Không thể dùng recovery code như “phiên đăng nhập ngoại tuyến” nếu không có verifier hoạt động |
| T30 | Rà soát log và ticket | Không có recovery code nguyên văn, seed, private key, token hay dữ liệu dư thừa |

### 14.1. Kiểm thử đường phụ thuộc chung

Ngoài test mã hợp lệ, nhóm kiểm thử cần cố ý **loại bỏ một điểm phụ thuộc** trong môi trường mô phỏng:

~~~text
Thử nghiệm R1 — Mất cùng một điện thoại:
  Primary: passkey thiết bị.
  Backup: TOTP app trong cùng điện thoại.
  Mong đợi: ghi nhận mất cả hai; còn phương án độc lập mới là backup thật.

Thử nghiệm R2 — Email recovery không đáng tin:
  Đánh dấu email đã bị chiếm.
  Mong đợi: không cấp quyền chỉ từ code/link email ấy.

Thử nghiệm R3 — Hai yêu cầu recovery song song:
  Cùng saved code, hai verifier instances.
  Mong đợi: thao tác tiêu thụ mã nguyên tử; không có hai recovery thành công.

Thử nghiệm R4 — Notification và recovery dùng cùng kênh:
  Mã được gửi qua SMS vừa bị SIM swap.
  Mong đợi: không xem thông báo SMS gửi tới số đó là phát hiện gian lận đáng tin.

Thử nghiệm R5 — Thu hồi credential sau compromise:
  Seed TOTP cũ bị revoke, nhưng session cũ vẫn tồn tại.
  Mong đợi: phát hiện và xử lý session/token riêng theo mức rủi ro.
~~~

Mục tiêu là chứng minh **đường dự phòng thực sự tồn tại khi đường chính mất**, đồng thời **không cho kẻ nắm một kênh bị chiếm tự vượt qua các kiểm soát còn lại**.

## 15. Tình huống thực hành và câu hỏi tự kiểm tra

### Tình huống A — Khóa chính mất, recovery code nằm trong cùng túi

Nhân viên có hai khóa bảo mật và một bản saved recovery code in giấy. Cả ba được cất trong một túi laptop bị mất.

**Nhận định:** có ba vật nhưng chỉ **một điểm lỗi vật lý**. Cần chuẩn bị một phương tiện dự phòng độc lập được lưu ở nơi khác có kiểm soát. Nếu nghi thiết bị bị đánh cắp, thu hồi credential mất và đánh giá phiên/token đã có.

### Tình huống B — Email bị chiếm, nhưng chủ tài khoản còn khóa dự phòng

Người dùng nghi hộp thư đã bị chiếm, mất điện thoại chính nhưng còn khóa bảo mật dự phòng đã liên kết với tài khoản dịch vụ.

**Nhận định:** ưu tiên dùng **authenticator đã liên kết độc lập** để xác thực và bảo vệ tài khoản. Đồng thời xử lý email, các recovery addresses, thông báo và những phiên khả nghi. Không chọn recovery qua chính email bị chiếm nếu có đường an toàn hơn.

### Tình huống C — Hai mã được gửi qua email và SMS

Một đội phát triển tuyên bố “hai mã = hai yếu tố recovery”. Hai mã đều được tạo và gửi theo phương thức **issued recovery code**.

**Nhận định:** xét kỹ thuật, email/SMS có thể có rủi ro khác nhau, nhưng theo **cách NIST phân loại recovery AAL2**, hai mã này **không thuộc hai phương thức recovery khác nhau**. Phải chọn tổ hợp đủ điều kiện hoặc đường reproofing thích hợp.

### Tình huống D — Khách hàng bị SIM swap rồi gọi hỗ trợ đổi số

Người tự xưng chủ tài khoản nói rằng không còn nhận SMS ở số cũ và yêu cầu gửi mã tới số mới. Họ biết mật khẩu và nhiều dữ liệu cá nhân.

**Nhận định:** số mới cần được xác minh nếu được thiết lập, nhưng việc nhận mã ở số mới **không tự xác minh quyền đổi authenticator**. Nếu SMS cũ đang bị chiếm, phải áp recovery độc lập theo chính sách, không cho helpdesk bỏ qua vì người gọi “có vẻ nắm đủ thông tin”.

### Tình huống E — Mất passkey nhưng giữ phiên đã đăng nhập

Người dùng mất thiết bị giữ passkey nhưng vẫn có một phiên web đang đăng nhập trên máy khác. Ứng dụng cho phép thêm passkey mới ngay, chỉ dựa trên cookie đó.

**Nhận định:** session có thể đã bị đánh cắp; thêm authenticator là hành động nhạy cảm. Cần **xác thực lại hoặc quy trình recovery phù hợp** trước binding, không xem một cookie còn sống là bằng chứng duy nhất rằng chủ tài khoản hợp lệ đang yêu cầu thay khóa.

### Bài tập áp dụng

Một dịch vụ có ba nhóm: khách hàng, nhân viên hỗ trợ và quản trị viên danh tính. Hệ thống hỗ trợ passkey, TOTP, SMS/voice, saved recovery codes, issued recovery codes, recovery contact và helpdesk. Hãy thực hiện:

1. Lập bảng các phương thức **login** và các phương thức **recovery**, không trộn hai nhóm.
2. Vẽ đồ thị phụ thuộc của từng phương thức theo thiết bị, email, SIM, cloud sync, verifier/IdP, người hỗ trợ và nơi lưu mã.
3. Chọn ít nhất một backup authenticator độc lập cho nhóm quản trị viên.
4. Đề xuất cách phát mã saved code và hướng dẫn cất offline an toàn.
5. Thiết kế quy trình khi **email và số điện thoại đều nghi bị chiếm**.
6. Tạo chính sách khôi phục AAL2 tuân thủ các lựa chọn chứng cứ của NIST.
7. Trình bày thay đổi cần có khi tài khoản AAL3 được identity-proofed ở IAL3.
8. Mô tả ai được quyền thay recovery addresses/contacts, và yêu cầu xác thực trước khi thay.
9. Viết mẫu thông báo phục hồi được gửi độc lập với giao dịch.
10. Chỉ ra cách ngăn một recovery code dùng thành công trên hai node đồng thời.
11. Lập phương án thu hồi authenticator, phiên và token khi phát hiện recovery trái phép.
12. Thử một trường hợp người dùng không có smartphone vẫn có con đường hợp lệ mà không cần tắt MFA.

**Tiêu chí đạt:** giải thích được “độc lập theo điểm lỗi”, không nhầm mã recovery với authenticator đang dùng, biết phát hiện kênh đã bị chiếm, phân biệt tổ hợp recovery theo AAL/IAL và chứng minh việc thông báo, binding, thu hồi, kiểm thử không tạo đường tắt cho kẻ tấn công.

## 16. Tổng kết và nguồn tham khảo

Một phương án dự phòng tốt cần vừa **sẵn sàng khi thiết bị chính mất** vừa **không bị chiếm bởi cùng đường tấn công đã làm kênh chính mất tin cậy**. Vì vậy không thể đánh giá chỉ bằng số lượng phương thức hiển thị trên màn hình.

Bốn điều cần ghi nhớ:

1. **Tách login và recovery.** Backup authenticator đã liên kết có thể dùng để xác thực; mã/contact/reproofing thuộc quy trình account recovery riêng.
2. **Đánh giá điểm lỗi chung.** Hai phương tiện trong cùng thiết bị, cùng seed hoặc cùng tài khoản cloud không tự là hai đường độc lập.
3. **Không tin một kênh đã bị chiếm.** Email, số điện thoại, cloud sync hoặc helpdesk bị lừa không được tự trở thành bằng chứng đủ để thay toàn bộ MFA.
4. **Khôi phục xong chưa phải kết thúc.** Phải liên kết và thử authenticator mới, thu hồi yếu tố bị mất, đánh giá phiên/token, gửi thông báo độc lập và giám sát hành vi bất thường.

**Tài liệu tham khảo chính thức:**

- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): backup authenticators, recovery codes, recovery contacts, chứng cứ AAL/IAL, binding, invalidation và thông báo.
- [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): OTP, OOB, hạn dùng, throttling và giới hạn PSTN/email.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): mức AAL và yêu cầu bằng chứng xác thực.
- [NIST SP 800-63A-4 — Identity Proofing and Enrollment](https://pages.nist.gov/800-63-4/sp800-63a.html): các mức IAL và những yêu cầu proofing dùng trong quy trình phục hồi phù hợp.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): phương thức dự phòng, chống hạ cấp khi đổi yếu tố và rủi ro khôi phục.
- [OWASP — Web Security Testing Guide: Multi-Factor Authentication](https://wstg.owasp.org/latest/08-Authentication/10-Multi-Factor_Authentication/): kiểm thử recovery codes, chống dùng lại và quy trình reset MFA.

