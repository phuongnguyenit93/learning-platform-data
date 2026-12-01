# Ràng buộc thử thách với tài khoản, phiên và mục đích xác thực

Một người dùng nhập đúng mã OTP nhưng ứng dụng vẫn phải từ chối nếu mã đó thuộc yêu cầu đăng nhập khác. Một người quản trị vừa xác nhận MFA để xem trang thông tin không vì thế được tự động phép đổi khóa khôi phục hoặc tạo tài khoản quản trị mới. Tương tự, một phản hồi WebAuthn có chữ ký đúng có thể **không hợp lệ cho giao dịch hiện tại** nếu challenge, tài khoản hoặc dịch vụ không khớp.

Điểm chung là **ràng buộc thử thách xác thực (authentication challenge binding)**: bên xác minh phải biết *ai* đang được xác thực, *cho lần tương tác nào*, *để làm gì*, *bằng phương thức nào*, *trong thời hạn nào* và *kết quả có được dùng lại hay không*. Việc chỉ kiểm tra “mã đúng” hoặc “chữ ký hợp lệ” là chưa đủ.

Bài thuộc chương **Thiết kế luồng xác thực an toàn** của mô-đun `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`. Mục tiêu là hiểu bản chất MFA và các yếu tố liên quan theo góc nhìn bảo mật tổng quát, **không phụ thuộc ngôn ngữ lập trình, framework hoặc nhà cung cấp**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **challenge**, **bằng chứng trả lời**, **yêu cầu xác thực** và **phiên đã được xác thực**.
2. Xây dựng hợp đồng ràng buộc một thử thách với tài khoản, phiên đang chờ, loại thao tác, mức bảo đảm và hạn dùng.
3. Nhận diện lỗi trộn thử thách giữa tài khoản, phiên, thiết bị, tab hoặc quy trình đăng nhập/đăng ký/khôi phục.
4. Đánh giá khác biệt của challenge trong **OTP, push, WebAuthn, đăng nhập liên kết và step-up**.
5. Thiết kế quy tắc chống replay, hết hạn, giới hạn thử, hủy yêu cầu cũ và cập nhật trạng thái nguyên tử.
6. Kiểm tra việc xác thực lại có thực sự ràng buộc với hành động nhạy cảm, thay vì chỉ xác minh người dùng chung chung.

## 1. Challenge không chỉ là một mã hiển thị

Trong bảo mật, **thử thách (challenge)** là một yêu cầu mà bên xác minh gửi hoặc khởi tạo để bên muốn xác thực cung cấp **bằng chứng phù hợp**. Challenge có thể là một chuỗi byte ngẫu nhiên cần ký, một yêu cầu nhập OTP, hoặc một yêu cầu phê duyệt trên trình xác thực đã đăng ký.

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| **Authentication request** | “Xác thực tài khoản A để đăng nhập phiên P” | Chứa ngữ cảnh mà hệ thống phải giữ |
| **Challenge** | Nonce ngẫu nhiên WebAuthn, mã OTP được cấp hoặc yêu cầu push | Khởi tạo việc chứng minh quyền kiểm soát yếu tố |
| **Response/proof** | Chữ ký WebAuthn, OTP người dùng nhập, phê duyệt push hợp lệ | Bằng chứng cần kiểm tra theo giao thức |
| **Verification result** | Thành công hoặc thất bại, loại yếu tố và thời gian | Chỉ có giá trị trong phạm vi được phép |
| **Authenticated session** | Cookie phiên, token hoặc trạng thái đăng nhập | Quyền được thiết lập sau khi toàn bộ chính sách đạt |

**Không phải challenge nào cũng là nonce mật mã được ký trực tiếp.** Với WebAuthn, challenge mới là một phần dữ liệu được ký theo giao thức. Với TOTP, mã được tính từ thời gian và bí mật đã đăng ký, **không ký một nonce do trang đăng nhập phát ra**. Vì vậy hệ thống phải ràng buộc **việc xác minh mã** với đúng yêu cầu/phiên ở phía máy chủ; mức chống phishing không tự tăng thành WebAuthn chỉ nhờ thêm ID thử thách.

### Ba câu hỏi khác nhau

- **Bằng chứng có đúng không?** Chữ ký hợp lệ, OTP hợp lệ, phản hồi từ trình xác thực đã đăng ký?
- **Bằng chứng có thuộc đúng yêu cầu không?** Đúng tài khoản, challenge, phiên, mục đích và thời hạn?
- **Kết quả có đủ để cấp quyền không?** Đã đạt số loại yếu tố, độ mới xác thực, chính sách chống phishing và phân quyền chưa?

Một kết quả “đúng” ở câu thứ nhất **không tự trả lời** hai câu còn lại.

## 2. Những đối tượng phải được liên kết

Một yêu cầu MFA có thể được mô tả dưới dạng bản ghi logic:

| Trường ngữ cảnh | Điều cần ràng buộc | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| `challenge_id` / nonce | Định danh ngẫu nhiên, khó đoán cho đúng một yêu cầu | Khó phân biệt phản hồi cũ và mới |
| `subject_account_id` | Tài khoản **đích** được xác thực, do máy chủ xác lập | Mã của tài khoản A bị áp sang tài khoản B |
| `pre_auth_session_id` | Phiên hoặc transaction đăng nhập đang chờ | Phản hồi ở tab/thiết bị khác hoàn tất nhầm phiên |
| `purpose` / `operation` | `login`, `enroll_factor`, `change_recovery`, `step_up`, ... | Bằng chứng đăng nhập dùng cho thao tác nhạy cảm khác |
| `target_resource` / `action_digest` | Đối tượng, quyền hoặc thông số giao dịch quan trọng | Xác thực một yêu cầu nhưng thực hiện hành động khác |
| `authenticator_id` / allowed methods | Trình xác thực đã đăng ký và phương thức được phép | Chấp nhận phản hồi từ yếu tố chưa đăng ký hoặc không đủ mạnh |
| `issued_at` / `expires_at` | Cửa sổ hiệu lực phía xác minh | Yêu cầu cũ có thể được sử dụng về sau |
| `attempts` / `status` | Số lần thử, pending/consumed/expired/cancelled | Dò mã vô hạn, tái sử dụng yêu cầu |
| `required_assurance` | Mức/thuộc tính xác thực phải đạt, ví dụ phishing-resistant | Thao tác đặc quyền được duyệt bằng yếu tố yếu |

Không phải hệ thống nào cũng cần tất cả những trường này trong **một** hàng cơ sở dữ liệu. Quan trọng là bên xác minh có thể **khôi phục và kiểm tra được các quan hệ ấy từ trạng thái đáng tin cậy**, thay vì để client tự chọn lại chúng ở bước cuối.

### Bản ghi minh họa

```yaml
# Mô hình dữ liệu minh họa, KHÔNG phải schema chuẩn của nhà cung cấp
challenge_id: "req-demo-742"
subject_account_id: "account-A"
pre_auth_session_id: "pending-session-P"
purpose: "login"
target_resource: "customer-portal"
allowed_authenticators:
  - "registered-key-01"
required_assurance:
  phishing_resistant: true
issued_at: "example-timestamp"
expires_at: "example-expiry"
status: "PENDING"
attempts: 0
```

Các giá trị trên chỉ minh họa quan hệ dữ liệu: **không phải token hay challenge thật**, không được dùng `req-demo-742` làm nonce production. ID/challenge cần được sinh bằng nguồn ngẫu nhiên mật mã khi có yêu cầu không đoán được; thời gian phải được máy chủ ghi và kiểm tra.

## 3. Ranh giới tin cậy: ai được chọn tài khoản và mục đích?

Giả sử một trang hiển thị ô nhập mã cho tài khoản A, nhưng request xác minh có tham số:

```text
challenge_id = X
account_id   = B
purpose      = change_password
otp          = ...
```

Nếu phía máy chủ dùng `account_id` và `purpose` **do client tự khai báo** để quyết định mã thuộc về ai và được làm gì, có thể phát sinh lỗi **trộn ngữ cảnh xác thực**. Client được phép hiển thị và gửi dữ liệu, nhưng **không có quyền đơn phương thay đổi** tài khoản/mục đích đã ràng buộc với challenge.

```mermaid
flowchart LR
    A["Người dùng khởi tạo hành động"] --> B["Máy chủ chọn account + purpose + policy"]
    B --> C["Tạo request/challenge và lưu ngữ cảnh"]
    C --> D["Client chuyển phản hồi"]
    D --> E["Máy chủ tra ngữ cảnh theo ID đáng tin"]
    E --> F{"Account, session, purpose, proof đều khớp?"}
    F -->|Có| G["Tiêu thụ challenge, tiếp tục đúng hành động"]
    F -->|Không| H["Từ chối, ghi sự kiện phù hợp"]
```

Các nguyên tắc nền tảng:

1. **Chọn account ở phía tin cậy:** account ID phải liên kết với bước định danh trước đó hoặc được xác minh qua credential; không nhận nó nguyên xi từ tham số có thể sửa.
2. **Chọn purpose từ hành động được phép:** một yêu cầu mở trang không được biến thành yêu cầu đổi yếu tố MFA chỉ vì client đổi chuỗi `purpose`.
3. **Giữ phiên đang chờ riêng với phiên đăng nhập đầy đủ:** chưa hoàn tất MFA không được cấp quyền tương tự phiên đã xác thực.
4. **Chỉ hoàn tất request đã khởi tạo:** không chấp nhận proof “trôi nổi” ngoài một yêu cầu hợp lệ khi giao thức/chính sách đòi ràng buộc.
5. **Kiểm tra chính sách ngay tại điểm cấp quyền:** xác minh MFA thành công không thay thế kiểm tra authorization cho thao tác.

## 4. Luồng đăng nhập có ràng buộc đầy đủ

Ví dụ tài khoản A đăng nhập qua mật khẩu và một phương thức MFA đã đăng ký.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Client/trình duyệt
    participant V as Dịch vụ xác minh
    participant R as Kho trạng thái yêu cầu
    U->>C: Bắt đầu đăng nhập
    C->>V: Bằng chứng bước đầu
    V->>V: Xác định tài khoản A và yêu cầu MFA
    V->>R: Lưu request X, account A, session P, purpose login
    V-->>C: Challenge X / hướng dẫn phương thức hợp lệ
    U->>C: Thực hiện MFA
    C->>V: Phản hồi + tham chiếu X trong phiên P
    V->>R: Tra request và kiểm tra trạng thái/thời hạn
    V->>V: Kiểm tra proof theo đúng authenticator của A
    V->>R: Tiêu thụ X nguyên tử
    V-->>C: Tạo phiên đăng nhập mới khi mọi điều kiện đạt
```

### Những hậu điều kiện phải đúng

- Phản hồi được xử lý cho **A**, không phải tài khoản mà client tự đổi ở request sau.
- Phiên đang chờ `P` phải khớp với phiên hoặc transaction được chính sách chấp nhận; **không** tự cho một challenge từ tab khác hoàn tất mọi phiên.
- `X` còn hiệu lực và chưa bị dùng/hủy.
- Phương thức/phản hồi được xác minh bằng bản ghi **trình xác thực đã đăng ký của A**.
- Mức bảo đảm của đăng nhập thực sự đã đạt; nếu yêu cầu phishing-resistant, TOTP hợp lệ **không thay thế** WebAuthn theo chính sách.
- Máy chủ tạo hoặc nâng cấp **phiên mới** theo quản lý session an toàn, tránh giữ nguyên session ID có rủi ro fixation.

**Không chấp nhận mã MFA chỉ vì có một account ID và mã hợp lệ**, nếu hệ thống đã thiết kế chính sách bắt buộc challenge/phiên trước đó. Ngược lại, một phương thức mật mã có giao thức riêng vẫn cần được kiểm tra theo đặc tả, không chỉ gắn thêm transaction ID mang tính hình thức.

## 5. Chống đổi chéo tài khoản và phiên

### 5.1. Trộn tài khoản

Người dùng có quyền đăng nhập tài khoản A, còn hệ thống đang chờ MFA cho tài khoản B. Nếu backend tìm thấy một mã hợp lệ của A nhưng lại hoàn tất phiên của B, đó là **lỗi ánh xạ chủ thể**, không phải OTP bị đoán trúng.

Để tránh:

- Ràng buộc request với **account ID bất biến phía máy chủ**.
- Tra danh sách authenticator thuộc chính account đó.
- Không dùng một secret hoặc credential chung giữa những tài khoản khi chính sách yêu cầu tách biệt.
- Kiểm tra kết quả **đúng subject** trước khi cấp phiên/quyền.

### 5.2. Trộn phiên giữa hai tab hoặc hai thiết bị

Một người mở tab A đăng nhập tài khoản A và tab B đăng nhập tài khoản B. Nếu cả hai dùng chung một biến `current_pending_challenge` toàn cục hoặc cùng một trạng thái ghi đè không phân biệt request, phản hồi có thể bị gắn sai.

Thiết kế tốt gắn mỗi lần xác thực với một **transaction riêng**, có trạng thái và thời hạn riêng. Nếu chính sách chỉ cho một request đang chờ trên một phiên, request mới cần **hủy request cũ một cách xác định**, không để hai bản ghi hoạt động mơ hồ.

### 5.3. Session fixation và login CSRF

Phiên trước xác thực và phiên sau xác thực có mức quyền khác nhau. Khi hoàn tất MFA, nên **tạo/rotate session ID** theo kiến trúc để tránh cố định một ID do chủ thể khác có thể đã biết.

Một số luồng đăng nhập liên kết còn có nguy cơ **login CSRF**: trình duyệt bị liên kết nhầm với một danh tính mà người dùng không định đăng nhập. Cần ràng buộc response với **giao dịch đăng nhập do chính client khởi tạo** bằng cơ chế phù hợp (ví dụ `state` trong OAuth/OIDC), không chỉ kiểm tra một token danh tính hợp lệ.

## 6. Ràng buộc với mục đích: login khác enroll, reset và step-up

Một bằng chứng đúng cho **một** mục đích không mặc nhiên được dùng cho **mọi** mục đích.

| Purpose | Đầu vào ngữ cảnh | Hậu điều kiện được phép | Điều phải ngăn |
| --- | --- | --- | --- |
| `login` | Account, pre-auth transaction, phương thức được phép | Tạo phiên đăng nhập đúng account | Dùng proof để xóa MFA hoặc đổi email |
| `enroll_factor` | Account đã được xác thực lại, yếu tố muốn thêm, credential mới | Thêm đúng trình xác thực sau kiểm chứng đăng ký | Kẻ chiếm phiên cũ thêm khóa của họ |
| `remove_factor` | Authenticator ID cụ thể, chính sách dự phòng | Thu hồi đúng credential được duyệt | Gỡ tất cả yếu tố chỉ bằng proof không thuộc thao tác |
| `reset_password` | Account, yêu cầu khôi phục đã kiểm chứng | Đổi mật khẩu theo chính sách | Dùng link/mã để thay yếu tố MFA hoặc đăng nhập dài hạn ngoài phạm vi |
| `change_recovery` | Địa chỉ/kênh mới đã xác định, mức xác thực đủ mới | Thay đúng kênh khôi phục | Sử dụng phê duyệt cho kênh X để đặt kênh Y |
| `step_up` | Hành động/đích, phiên hiện tại, mức/độ mới yêu cầu | Cho phép tiếp tục hành động đã gắn | Dùng “đã xác thực lại” làm vé toàn quyền vô thời hạn |
| `transaction_approval` | Loại giao dịch, dữ liệu quan trọng được hiển thị | Phê duyệt đúng giao dịch | Thay số tiền/người nhận sau khi được phê duyệt |

**Ví dụ lỗi:** người dùng hoàn thành MFA để thêm khóa bảo mật, nhưng backend trả về một cờ `mfa_passed=true` có thể dùng để xóa toàn bộ khóa cũ trong 30 phút. Khi đó proof bị **nới phạm vi mục đích** ngoài yêu cầu ban đầu.

### Phân biệt xác thực người dùng với xác nhận ý định giao dịch

MFA cho biết bằng chứng xác thực hợp lệ. Với giao dịch rủi ro cao, dịch vụ còn có thể cần xác nhận **người dùng đang chấp thuận chính hành động cụ thể**.

Ví dụ một giao dịch tài chính:

```text
Account:           A
Action:            approve_transfer
Recipient:         beneficiary-17
Amount:            8 000 000 VND
Currency:          VND
Transfer request:  T-904
Expires:           thời hạn ngắn do dịch vụ đặt
```

Các chi tiết quan trọng cần được **đóng băng hoặc biểu diễn thành dữ liệu chuẩn hóa được ràng buộc với yêu cầu xác nhận**. Nếu số tiền hoặc người nhận thay đổi, **phải tạo yêu cầu phê duyệt mới**.

**Lưu ý:** việc hiển thị số tiền/người nhận ở trang web không tự chứng minh trình xác thực đã ký/kiểm chứng chính các dữ liệu đó. Nếu hệ thống yêu cầu **cryptographic transaction binding**, giao thức xác nhận phải được thiết kế thật sự ký hoặc bảo vệ các chi tiết giao dịch theo hợp đồng, và phải tin cậy được đường hiển thị/đồng ý. Một WebAuthn assertion ký challenge chung không tự mang ý nghĩa “người dùng đã duyệt số tiền này”, trừ khi RP thiết kế và kiểm chứng ràng buộc bổ sung thích hợp.

## 7. Tính mới và chống replay

Một challenge an toàn cần có **tính mới**, **thời hạn**, **trạng thái tiêu thụ** và **cơ chế chống dùng lại** theo yêu cầu giao thức.

### 7.1. Tạo challenge

- Dùng nguồn sinh số ngẫu nhiên mật mã khi cần nonce khó dự đoán.
- Không tái sử dụng nonce giữa những yêu cầu mà giao thức yêu cầu tính duy nhất.
- Không xây challenge chỉ bằng timestamp hoặc ID tài khoản dễ đoán.
- Ràng buộc challenge với request trước khi giao cho client.
- Không đưa bí mật xác thực hoặc thông tin nhạy cảm không cần thiết vào challenge/client payload.

### 7.2. Hết hạn và hủy

Một request có thể hết hạn hoặc bị hủy khi:

- Đã hết cửa sổ thời gian chấp nhận.
- Người dùng đã hoàn tất yêu cầu.
- Người dùng tạo yêu cầu mới khiến bản cũ bị vô hiệu theo chính sách.
- Phiên đang chờ bị đóng, đăng xuất hoặc có thay đổi rủi ro.
- Tài khoản/trình xác thực bị khóa, thu hồi hoặc không còn đủ điều kiện.

**Challenge chưa hết hạn không đồng nghĩa chắc chắn được phép dùng.** Nếu account hoặc phương thức bị thu hồi giữa chừng, request cũ phải bị đánh giá lại.

### 7.3. Cập nhật trạng thái nguyên tử

Ví dụ hai request đồng thời gửi cùng proof; nếu cả hai đọc `PENDING` và đều trả thành công trước khi cập nhật, hệ thống có thể cho dùng một challenge **hai lần**.

Một quy tắc trạng thái:

```text
Tạo request:
    status = PENDING

Khi nhận proof:
    kiểm tra account + session + purpose + expiry + status
    xác minh proof và chính sách
    nếu hợp lệ, chuyển PENDING -> CONSUMED theo cập nhật nguyên tử
    chỉ bên thực hiện chuyển trạng thái thành công mới hoàn tất action

Nếu CONSUMED / EXPIRED / CANCELLED:
    từ chối tiếp tục yêu cầu
```

Với hệ thống phân tán, cần đảm bảo tính nhất quán phù hợp khi tiêu thụ request, tránh cache hoặc bản sao dữ liệu khiến một challenge đã dùng vẫn được chấp nhận. Nếu xác minh mật mã tốn thời gian, thiết kế có thể dùng khóa hoặc cơ chế cập nhật điều kiện, nhưng **không được có hai bên cùng tiêu thụ thành công**.

### 7.4. Mã OTP “dùng một lần” không tự ngăn replay

Với TOTP, cùng một mã có thể được tính trong một bước thời gian. Dịch vụ cần quy tắc **không chấp nhận lại giá trị/bước thời gian đã tiêu thụ cho authenticator theo chính sách**, nhất là trong xử lý đồng thời. Với HOTP, bộ đếm đã được chấp nhận phải được cập nhật nguyên tử để mã cũ không còn hợp lệ.

Không nhầm **mã có thời hạn ngắn** với **mã được tiêu thụ đúng một lần**: phải thực thi cả hai khi phương thức/chính sách yêu cầu.

## 8. Ràng buộc trong từng loại phương thức MFA

### 8.1. Mã OTP do dịch vụ phát qua SMS/email

Nếu dịch vụ tự sinh mã ngẫu nhiên và gửi qua kênh đã đăng ký, một bản ghi xác minh nên gắn với:

```text
request_id, account_id, pre_auth_session,
purpose, delivery_channel, issued_at, expires_at,
attempts, consumed_state, verifier_secret_reference
```

Khi nhận mã, verifier tìm **request đang chờ đáng tin cậy** và kiểm tra theo ngữ cảnh của request ấy; không duyệt một mã chỉ vì nó trùng với bất kỳ mã đang sống của cùng người dùng.

Các kiểm soát cơ bản:

- Mã được sinh bằng nguồn ngẫu nhiên phù hợp; không sinh từ ID/timestamp dễ đoán.
- Giới hạn thử, giới hạn resend và thời gian hiệu lực theo mức rủi ro.
- Không lưu hoặc in nguyên mã vào log, analytics hay ticket; có thể dùng lưu trữ dẫn xuất được bảo vệ theo thiết kế.
- Thông báo mã đã được yêu cầu cho **mục đích nào**, tránh làm người dùng nhầm với thao tác khác.
- Nếu resend, định nghĩa rõ **hủy mã cũ hay giữ mã trong phạm vi nào**; không để nhiều mã cùng hợp lệ vô hạn.

**Cảnh báo về tính độc lập:** mã email chỉ chứng minh khả năng tiếp cận hộp thư/kênh email; nó **không tự chứng minh một yếu tố sở hữu độc lập** với mật khẩu tài khoản đang bảo vệ. SMS chịu nguy cơ SIM swap và mã vẫn có thể bị phishing. Ràng buộc request phía máy chủ **không biến** các kênh này thành phương thức chống phishing.

### 8.2. TOTP và HOTP từ ứng dụng/token

TOTP/HOTP không mặc nhiên được tạo từ nonce của trang đăng nhập. Bằng chứng là mã tính từ **seed đã đăng ký + thời gian hoặc bộ đếm**.

Vì vậy bên xác minh phải:

1. Xác định account của request từ trạng thái đáng tin.
2. Chỉ tra **authenticator/seed đã đăng ký cho account ấy**.
3. Kiểm tra mã theo thuật toán/cửa sổ cho phép, giới hạn thử và chống replay.
4. Gắn **kết quả xác minh** với request đăng nhập/step-up chính xác.
5. Cập nhật bộ đếm/bước OTP và trạng thái request nhất quán trước khi cấp quyền.

Không dùng mã TOTP của account A để hoàn tất một request account B chỉ vì client đã gửi cùng một trường `otp`. Cũng không cho mã hợp lệ của `login` tự hoàn tất `remove_factor` chỉ bằng đổi mục đích ở request sau.

**Giới hạn:** một mã TOTP hợp lệ vẫn có thể bị chuyển tiếp trong phishing thời gian thực. Bind phía server giúp tránh trộn request và replay, nhưng không thay thế khả năng ràng buộc nguồn gốc của WebAuthn.

### 8.3. Push MFA

Với push, verifier tạo một yêu cầu cho **tài khoản và trình xác thực push đã đăng ký**, gắn với request đang chờ và mục đích. Phản hồi chấp thuận phải được xác minh từ đúng bản ghi thiết bị/trình xác thực, không chỉ là client gửi `approved=true`.

Các biện pháp hỗ trợ:

- Hiển thị **dịch vụ/mục đích**, thông tin ngữ cảnh không nhạy cảm và chỉ báo để người dùng xác nhận yêu cầu do chính họ khởi tạo.
- Dùng number matching hoặc cơ chế tương quan phù hợp để giảm chấp thuận nhầm; số hiển thị **không nên bị coi là bí mật xác thực dài hạn**.
- Chỉ chấp nhận một quyết định hợp lệ cho request còn sống; ngăn approval cũ được dùng lại.
- Chống **push fatigue** bằng giới hạn tần suất, từ chối/cảnh báo hành vi bất thường.
- Khi request bị hủy, không cho một thao tác duyệt trễ tự hoàn tất phiên đã khác.

**Number matching không tự đồng nghĩa ký giao dịch.** Nó hỗ trợ người dùng liên kết thông báo với phiên đang thấy, nhưng nếu cần ràng buộc số tiền/người nhận, những chi tiết đó cũng phải được xử lý theo cơ chế tin cậy.

### 8.4. WebAuthn/FIDO2 và passkey

WebAuthn tạo bằng chứng mật mã có ràng buộc challenge và nguồn gốc dịch vụ. Một lượt xác thực điển hình:

1. RP sinh **challenge mới** cho đúng account/luồng hoặc một luồng discoverable cần gắn account sau khi xác minh credential.
2. Client/trình duyệt đảm bảo ngữ cảnh origin/RP ID theo WebAuthn.
3. Authenticator dùng khóa riêng đã đăng ký để ký dữ liệu xác thực gồm các thành phần do chuẩn quy định.
4. RP kiểm tra `clientDataJSON.type`, `challenge`, `origin`, `rpIdHash`, chữ ký, trạng thái credential và cờ **UP/UV** theo chính sách.
5. RP ánh xạ credential ID/user handle về đúng account rồi **tiêu thụ request**.

**Một chữ ký hợp lệ bằng một public key nào đó chưa đủ.** Nó phải khớp credential của **account được chấp nhận cho request ấy**, cùng challenge/origin/RP ID và chính sách xác thực.

Passkey discoverable có thể giúp người dùng chọn account mà không nhập tên từ đầu. Trong trường hợp này, RP xác định account từ **credential đã kiểm chứng và ánh xạ tài khoản đáng tin**, thay vì chấp nhận một account ID client tùy ý sau khi chữ ký được tạo.

WebAuthn giúp chống phishing nhờ ràng buộc origin/RP ID khi triển khai đúng, nhưng **không tự quản lý phiên đăng nhập, quyền truy cập hoặc xác nhận mọi chi tiết giao dịch** sau bước xác thực.

## 9. Xác thực liên kết và những giá trị dễ nhầm

Trong OAuth 2.0/OpenID Connect (OIDC), có nhiều giá trị liên kết phiên giao dịch nhưng **khác vai trò**, không phải tất cả đều là “MFA challenge”.

| Giá trị | Mục đích chính | Lỗi thường gặp |
| --- | --- | --- |
| **`state`** trong authorization request | Liên kết authorization response với giao dịch client đã khởi tạo, hỗ trợ chống CSRF/login confusion theo thiết kế | Chấp nhận response không khớp state hoặc để state không gắn với phiên |
| **OIDC `nonce`** | Liên kết ID token với yêu cầu xác thực đã khởi tạo; giúp chống replay/token substitution trong mô hình tương ứng | Không kiểm tra nonce của ID token khi luồng/chính sách yêu cầu |
| **PKCE `code_verifier` / `code_challenge`** | Ràng buộc việc đổi authorization code với client khởi tạo và giữ verifier; chống chặn/đánh cắp code theo mô hình tương ứng | Không xác minh PKCE hoặc dùng verifier không đủ ngẫu nhiên |
| **WebAuthn challenge** | Dữ liệu mới được đưa vào bằng chứng chữ ký WebAuthn | Dùng lại challenge, bỏ qua origin/RP ID/credential mapping |
| **App MFA request ID** | Liên kết kết quả MFA với account, pre-auth session và purpose | Dùng ID chung cho các yêu cầu hoặc tin thông số do client đổi |

**`state`, `nonce` và PKCE không thay thế lẫn nhau.** Một authorization code flow có thể cần state và PKCE; OIDC nonce có ý nghĩa riêng tùy luồng và chính sách. Các giao thức phải được áp dụng đúng đặc tả và cách triển khai của nhà cung cấp.

### Ví dụ đăng nhập liên kết

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant RP as Ứng dụng (RP/OIDC client)
    participant IDP as Nhà cung cấp danh tính
    B->>RP: Bắt đầu đăng nhập
    RP->>RP: Tạo transaction, state, PKCE và nonce nếu cần
    RP-->>B: Redirect tới IdP
    B->>IDP: Yêu cầu xác thực được chuyển tiếp
    IDP->>IDP: MFA theo chính sách
    IDP-->>B: Authorization response
    B->>RP: Callback kèm state và code
    RP->>RP: Kiểm tra state thuộc đúng transaction
    RP->>IDP: Đổi code bằng PKCE verifier
    IDP-->>RP: Token response
    RP->>RP: Xác minh token, issuer, audience, nonce nếu áp dụng
    RP->>RP: Liên kết subject và tạo phiên ứng dụng
```

MFA được IdP thực hiện **không tự chứng minh RP đã bảo vệ luồng callback**. RP vẫn phải kiểm tra giao dịch, token và account mapping. Không dùng claims như `amr`, `acr` hoặc `auth_time` do client tự tạo để tuyên bố step-up đã đạt; phải kiểm tra nguồn phát hành và ý nghĩa được thỏa thuận.

## 10. Step-up: ràng buộc xác thực lại với quyền và hành động

Một người dùng đã đăng nhập có thể yêu cầu thay email khôi phục hoặc tạo API key đặc quyền. Hệ thống có thể cần **xác thực lại (reauthentication)** hoặc **step-up** khi mức/độ mới của phiên không đủ.

Thực hành tốt là tạo request gồm:

```text
subject:        account-A
session:        authenticated-session-S
purpose:        step_up
action:         create_privileged_api_key
target:         application-X
required_level: phishing_resistant
expires_at:     limited-window
request_state:  PENDING
```

Sau xác thực, kết quả chỉ cho phép **hoàn tất action đã gắn** nếu phiên vẫn hợp lệ và account vẫn đủ quyền. Nếu người dùng đổi sang action khác, target khác hoặc giá trị quan trọng khác, **phải đánh giá lại điều kiện và có thể yêu cầu xác thực mới**.

### Phân biệt “fresh MFA” và “action-bound authorization”

Một hệ thống có thể chọn chính sách cho phép mọi thao tác nhạy cảm trong một khoảng thời gian sau xác thực lại. Đây là **cửa sổ xác thực mới**; nó giảm phiền cho người dùng nhưng tạo phạm vi quyền rộng hơn một approval chỉ dùng một lần.

| Cách thiết kế | Phù hợp khi | Đánh đổi |
| --- | --- | --- |
| **Fresh MFA window** | Nhiều thao tác cùng mức rủi ro, cần trải nghiệm liên tục | Một lần xác thực có thể mở quyền cho nhiều action trong cửa sổ |
| **Action-bound request** | Thay đổi quyền, gỡ MFA, cấp credential, giao dịch rủi ro cao | Cần định danh chính xác hành động, đối tượng và trạng thái dùng một lần |
| **Transaction confirmation** | Cần thể hiện người dùng chấp thuận dữ liệu giao dịch cụ thể | Phải bảo vệ cả dữ liệu hiển thị, dữ liệu được xác nhận và cách ràng buộc mật mã/chính sách |

Không nên gọi cả ba là “MFA đã xong” rồi cấp cùng quyền. **Mức bảo đảm là một thuộc tính của quyết định và ngữ cảnh**, không đơn giản là một biến boolean toàn cục.

## 11. Resend, retry, nhiều tab và thay đổi trạng thái

Những tình huống vận hành thông thường dễ phá hỏng thiết kế nếu không có quy tắc nhất quán.

### 11.1. Người dùng xin gửi lại mã

Cần xác định rõ:

- Yêu cầu mới có tạo **challenge/request ID mới** không?
- Mã cũ có bị vô hiệu ngay không, hay giữ một số mã trong phạm vi được xác định?
- Giới hạn resend/attempt theo account và kênh ra sao?
- Nếu mã cũ tới sau, hệ thống từ chối hay ghép nhầm vào yêu cầu mới?

Lựa chọn đơn giản thường là **vô hiệu request/mã cũ và phát request mới**; nếu cần hỗ trợ việc SMS/email đến trễ, phải mô tả giới hạn chấp nhận rõ ràng và vẫn chống replay. Không để hai request cùng hợp lệ không giới hạn vì “người dùng bấm gửi lại”.

### 11.2. Người dùng đăng nhập ở hai tab

Mỗi transaction có thể có `request_id` riêng; không nên để kết quả của tab A hoàn tất tab B. Nếu chỉ hỗ trợ một transaction trên mỗi phiên, backend phải **hủy transaction cũ** theo quy tắc rõ. Nếu hỗ trợ nhiều transaction, mỗi response phải được ánh xạ chính xác.

### 11.3. Trình xác thực phê duyệt muộn

Một push approval được gửi từ điện thoại sau khi người dùng hủy đăng nhập **không được** tạo phiên mới. Xác minh phải kiểm tra request còn `PENDING`, phiên phù hợp, chưa hết hạn và không bị hủy.

### 11.4. Account hoặc yếu tố bị thu hồi trong lúc chờ

Challenge được tạo khi thiết bị còn hợp lệ, nhưng sau đó thiết bị bị báo mất. Bên xác minh cần kiểm tra **trạng thái hiện tại** của account/trình xác thực trước khi cấp phiên, không chỉ tin bản snapshot tại thời điểm tạo request.

### 11.5. Tấn công gây khóa tài khoản

Giới hạn attempts bảo vệ mã ngắn, nhưng khóa toàn bộ tài khoản quá dễ cũng có thể tạo **từ chối dịch vụ** do người ngoài cố tình thử sai. Cần phối hợp giới hạn theo account, request, trình xác thực, thiết bị/ngữ cảnh và đường recovery đủ an toàn. Không có một ngưỡng cố định phù hợp mọi hệ thống.

## 12. Dữ liệu challenge: lưu thế nào để không tạo rò rỉ?

Một bản ghi server-side có thể giữ `request_id`, account, purpose, thời gian, số lần thử và trạng thái. Với OTP do máy chủ sinh, cần bảo vệ dữ liệu xác minh mã theo mô hình rủi ro; **không ghi mã plaintext** vào logs, traces hoặc ticket.

### Những dữ liệu không nên đưa vào log

- Raw OTP, seed TOTP/HOTP hoặc QR đăng ký.
- Private key, recovery codes, cookies, access/refresh tokens.
- Nội dung nhạy cảm của giao dịch nếu không cần để audit.
- Đầy đủ URL chứa credential, tham số khôi phục hoặc bí mật.

Nên giữ **ID sự kiện không phải bí mật**, tài khoản theo chính sách riêng tư, mục đích, phương thức, thời điểm, kết quả, lý do từ chối đã được làm sạch và trạng thái tiêu thụ.

### Stateful và stateless challenge

| Cách quản lý | Lợi ích | Thách thức |
| --- | --- | --- |
| **Stateful**: lưu ngữ cảnh request ở máy chủ | Dễ kiểm tra `PENDING`, tiêu thụ, hủy và thay đổi account/credential | Cần kho trạng thái nhất quán, sẵn sàng và chống race |
| **Stateless**: thông tin ngữ cảnh được bảo vệ bằng chữ ký/MAC hoặc cơ chế tương đương | Có thể giảm phụ thuộc lưu một phần ngữ cảnh | Chữ ký hợp lệ không tự đảm bảo **chưa dùng lại**; vẫn cần anti-replay, expiry và revocation phù hợp |

Một token request có chữ ký nhưng được phép gửi đi gửi lại có thể vẫn mắc lỗi replay. Với action quan trọng, **tính dùng một lần và khả năng hủy** thường đòi trạng thái kiểm tra hoặc cơ chế tương đương. Không suy ra stateless là “không cần trạng thái bảo mật”.

## 13. Ma trận mối đe dọa và biện pháp

| Mối đe dọa | Dấu hiệu lỗi | Kiểm soát then chốt |
| --- | --- | --- |
| Trộn account A và B | OTP/credential của A hoàn tất phiên B | Ràng buộc account phía server, credential mapping |
| Trộn tab hoặc thiết bị | Phản hồi X hoàn tất request Y | ID request riêng và liên kết pre-auth transaction |
| Trộn purpose | MFA cho login được dùng để xóa MFA | Purpose/action binding và quyền hạn hậu xác thực |
| Replay proof | Phản hồi cũ được chấp nhận lại | Nonce mới, expiry, trạng thái tiêu thụ nguyên tử |
| Resend không kiểm soát | Mã cũ và mới cùng sống không giới hạn | Quy tắc thay thế request, rate limiting |
| Push approval muộn | Request hủy rồi vẫn được duyệt | Kiểm tra trạng thái hiện tại trước khi cấp phiên |
| Credential bị thu hồi | Challenge cũ vẫn cho đăng nhập | Xác minh trạng thái account/trình xác thực tại thời điểm hoàn tất |
| Session fixation | Session ID trước xác thực được giữ sau MFA | Rotate session theo chính sách và kiểm soát pre-auth session |
| Phishing relay OTP | Kẻ tấn công chuyển tiếp mã hợp lệ | Phishing-resistant MFA cho ngữ cảnh rủi ro cao |
| Step-up không gắn action | Một xác thực mới mở mọi quyền | Hạn chế action/target/TTL, kiểm tra backend |
| Thay nội dung giao dịch | Xác nhận X nhưng thực hiện Y | Đóng băng/ràng buộc dữ liệu quan trọng, xác nhận lại khi đổi |
| Login CSRF/OIDC mix-up | Callback cho transaction sai | `state`, PKCE, nonce và token validation theo giao thức |
| Rò rỉ bí mật qua log | OTP/token xuất hiện trong telemetry | Lược bỏ dữ liệu nhạy cảm, quyền và retention |

**Không có một biện pháp đơn lẻ bao phủ mọi hàng.** Ví dụ `SameSite` có thể giảm một số rủi ro cross-site nhưng không thay ràng buộc request; chữ ký WebAuthn không thay bảo vệ phiên đăng nhập sau đó.

## 14. Kiểm thử phòng thủ bằng tài khoản thử

Những phép kiểm dưới đây nên thực hiện trên **môi trường hoặc tài khoản được cấp phép**, bằng challenge và credential thử. Không cần thu thập mã hay phiên của người khác.

| Kịch bản kiểm thử | Kết quả kỳ vọng |
| --- | --- |
| Tạo challenge cho A, thay `account_id` thành B khi submit | Không xác thực B |
| Tạo hai transaction A/B song song rồi gửi chéo response | Không hoàn tất transaction sai |
| Dùng mã/response của `login` cho `remove_factor` | Bị từ chối vì purpose/action không khớp |
| Gửi cùng proof hai lần gần như đồng thời | Tối đa một lượt tiêu thụ request thành công |
| Gửi response sau expiry/cancel | Bị từ chối, không tự gia hạn |
| Resend OTP rồi gửi lại mã/request cũ | Tuân đúng chính sách hủy/thay thế, không chấp nhận ngoài phạm vi |
| Thu hồi authenticator khi challenge còn chờ | Response mới từ yếu tố bị thu hồi không được chấp nhận |
| Hoàn thành login MFA nhưng chưa step-up | Không được tự thêm/gỡ yếu tố nếu hành động yêu cầu xác thực lại |
| Step-up cho target X rồi đổi sang Y | Không dùng approval X để thực hiện Y |
| Sử dụng WebAuthn assertion có challenge hợp lệ nhưng origin/RP ID sai | Bị từ chối |
| WebAuthn yêu cầu UV nhưng kết quả không có UV | Bị từ chối |
| Callback OIDC có `state` không khớp transaction | Bị từ chối |
| IdP trả ID token sai issuer/audience/nonce khi nonce áp dụng | Không tạo phiên ứng dụng |
| Người dùng hủy push nhưng duyệt thông báo trễ | Không tạo hoặc nâng quyền phiên |
| Xác thực thành công khi phiên cũ chưa được rotate theo yêu cầu | Kiểm tra và sửa session fixation |
| Gửi nhiều mã sai | Bị giới hạn thử nhưng không tạo khóa tài khoản dễ bị lạm dụng |

### Kiểm tra tính đúng ở hệ thống phân tán

Nếu dịch vụ có nhiều nút, cache hoặc hàng đợi, cần kiểm tra thêm:

1. Hai nút cùng nhận phản hồi cho một request không cùng trả về thành công.
2. Việc thu hồi challenge/account/credential lan tới các điểm xác minh theo yêu cầu nhất quán.
3. Callback hoặc push đến muộn sau restart không tự làm sống lại request đã hủy.
4. Lỗi mạng hoặc timeout không dẫn tới việc client nghĩ “thất bại” nhưng backend thực hiện action **hai lần** khi retry.
5. Audit có thể liên kết được request, quyết định xác thực và hành động mà không lưu proof thô.

Với hành động thay đổi trạng thái, cần thêm cơ chế **idempotency/transaction control** riêng để xử lý retry tác vụ, không coi việc challenge tiêu thụ một lần là đủ cho mọi nghiệp vụ.

## 15. Runbook điều tra khi thấy MFA thành công sai ngữ cảnh

Giả sử nhật ký cho biết một challenge được hoàn tất, nhưng người dùng phản ánh chưa từng chấp thuận thao tác tương ứng.

1. **Bảo toàn bằng chứng tối thiểu:** request ID, account, purpose, session reference, mốc thời gian, authenticator type và quyết định chính sách; không in OTP/seed/token.
2. **Đánh giá phạm vi:** có bị trộn account, tab, phiên, purpose hoặc sử dụng lại response không?
3. **Xác định hành động thực tế:** đăng nhập mới, thêm credential, đổi kênh khôi phục hay xuất dữ liệu?
4. **Giảm thiểu theo rủi ro:** hủy request đang chờ, thu hồi phiên/token liên quan hoặc credential mới thêm trái phép; không tự xóa mọi yếu tố khi thiếu lý do.
5. **Kiểm tra nguồn:** lỗi phiên, trạng thái cache, mã OTP dùng lại, push phê duyệt nhầm, webhook/callback đến trễ hoặc giao thức xác minh sai.
6. **Sửa kiểm soát:** account/session/purpose binding, atomic consume, rate-limit, xác minh lại đúng thao tác.
7. **Kiểm thử hồi quy:** chạy những kịch bản dùng chéo, replay, resend và concurrent attempts đã nêu; ghi kết quả thực.
8. **Thông báo và kết thúc:** rà soát hậu quả, các quyền/phiên còn sống và quy trình hỗ trợ người dùng.

Đừng vội kết luận “MFA đã bị phá” khi mới thấy một challenge thành công: phải xác định **bằng chứng có thật sự sai, hay có bằng chứng đúng được áp dụng cho sai ngữ cảnh**.

## 16. Những hiểu lầm và lỗi thiết kế thường gặp

| Nhận định hoặc lỗi | Cách hiểu đúng |
| --- | --- |
| “Mã OTP đúng là đủ đăng nhập” | Phải đúng account, request, phương thức và trạng thái chính sách |
| “Challenge ID có thể là account ID” | Request cần định danh riêng khó đoán khi cần chống đoán và phân biệt giao dịch |
| “Client gửi `purpose=reset` thì backend tin” | Purpose được xác lập ở phía tin cậy và gắn với request |
| “TOTP ký challenge của trình duyệt” | TOTP dùng seed và bước thời gian; ràng buộc request được thực hiện khi xác minh phía server |
| “Nếu mã còn trong thời hạn thì có thể dùng lại” | Cần chính sách chống replay và tiêu thụ phù hợp |
| “Ký một JSON request là không cần trạng thái” | Vẫn cần chống dùng lại, hủy, hết hạn và kiểm tra quyền hiện tại |
| “Hai tab có thể dùng một pending request toàn cục” | Phải phân biệt transaction và hành vi hủy/chuyển rõ ràng |
| “Push được duyệt thì bất kỳ phiên nào của account cũng hoàn tất” | Quyết định phải ràng buộc đúng phiên và request |
| “WebAuthn có chữ ký đúng thì không cần kiểm tra origin” | RP phải kiểm tra challenge/origin/RP ID/flags/credential mapping |
| “Passkey discoverable cho phép client tự chọn account bất kỳ” | Tài khoản phải ánh xạ từ credential đã kiểm chứng |
| “Đã MFA login thì được gỡ MFA không cần kiểm tra thêm” | Hành động nhạy cảm có yêu cầu mức/độ mới riêng |
| “Hiển thị số tiền trong UI nghĩa là chữ ký đã gắn số tiền” | Transaction binding cần cơ chế xác nhận dữ liệu cụ thể và tin cậy |
| “State, nonce và PKCE là cùng một thứ” | Mỗi giá trị bảo vệ một phần khác nhau của luồng liên kết |
| “Đổi mật khẩu sẽ hủy mọi challenge/phiên đã cấp” | Phải xác định và thực thi thu hồi các yêu cầu/token liên quan |

## 17. Bài tập tình huống

**Câu 1 — Đúng mã, sai tài khoản.** Challenge tạo cho A, nhưng request cuối gửi `account_id=B` và mã TOTP hợp lệ của A. Hệ thống có được đăng nhập B không?

**Gợi ý:** Không. Phải tra account được ràng buộc với transaction và authenticator thuộc account ấy.

**Câu 2 — Hai tab đăng nhập.** Tab 1 đăng nhập A, tab 2 đăng nhập B; push của A được duyệt khi tab 2 đang chờ. Có thể cho tab 2 hoàn tất không?

**Gợi ý:** Không. Approval phải khớp challenge/request và pre-auth session tương ứng.

**Câu 3 — Mã OTP gửi lại.** Người dùng bấm resend ba lần. Nếu cả ba mã vẫn còn hiệu lực, rủi ro là gì?

**Gợi ý:** Tăng số ứng viên mã và gây nhầm request. Cần chính sách thay thế/hạn dùng/giới hạn thử rõ ràng.

**Câu 4 — Dùng lại TOTP.** Hai request gần như đồng thời gửi cùng mã hợp lệ trong một bước thời gian; cả hai được chấp nhận.

**Gợi ý:** Cần kiểm soát replay và tiêu thụ trạng thái nguyên tử ở bên xác minh.

**Câu 5 — Đăng nhập xong rồi gỡ khóa.** Người dùng MFA để vào trang hồ sơ, sau đó gọi API gỡ khóa bảo mật bằng cùng cờ `mfa_passed=true`.

**Gợi ý:** Đây là lỗi scope/purpose. Thao tác gỡ yếu tố cần quyền và xác thực lại/step-up theo chính sách.

**Câu 6 — WebAuthn có chữ ký nhưng sai challenge.** RP tìm đúng public key nhưng `clientDataJSON.challenge` không phải challenge đang chờ.

**Gợi ý:** Từ chối. Chữ ký đúng không đủ nếu response không thuộc request.

**Câu 7 — Approval cho giao dịch khác.** Người dùng xác nhận chuyển tiền đến X, nhưng backend thực hiện chuyển đến Y.

**Gợi ý:** Phải ràng buộc action details và kiểm tra lại khi thay đổi; hiển thị thông tin trên UI không tự đủ.

**Câu 8 — Push tới sau khi hủy.** Người dùng đóng trang đăng nhập rồi chạm Approve từ thông báo cũ.

**Gợi ý:** Request đã hủy/expired không được tạo phiên mới.

**Câu 9 — Callback liên kết.** Ứng dụng nhận ID token hợp lệ của một yêu cầu khác nhưng không kiểm tra `state` hoặc nonce theo giao thức.

**Gợi ý:** Nguy cơ session/login mix-up hoặc replay. Phải gắn response với transaction đã khởi tạo, kiểm chứng token và các tham số tương ứng.

**Câu 10 — Thu hồi trong lúc chờ.** Khóa bảo mật bị thu hồi sau khi challenge đã phát nhưng trước khi assertion tới.

**Gợi ý:** Từ chối khi credential đã bị thu hồi; không tin snapshot trạng thái cũ.

**Câu 11 — Stateless challenge.** Backend ký request có expiry nhưng không ghi trạng thái đã tiêu thụ. Client gửi lại cùng request và action thực hiện hai lần.

**Gợi ý:** Chữ ký không tự chống replay. Cần cơ chế tiêu thụ một lần hoặc idempotency/transaction control phù hợp.

**Câu 12 — Xác thực lại không đúng mức.** Chính sách tạo API key đặc quyền yêu cầu phishing-resistant MFA; hệ thống cho phép hoàn tất bằng mã email đã gửi.

**Gợi ý:** Phải kiểm tra thuộc tính/mức bảo đảm của phương thức, không chỉ có một bước xác minh bổ sung.

## 18. Checklist thiết kế và triển khai

| Kiểm tra | Tiêu chí đạt |
| --- | --- |
| **Account** | Account được xác lập, ánh xạ từ ngữ cảnh/credential đáng tin; không nhận account tùy ý ở bước cuối |
| **Transaction/session** | Mỗi yêu cầu có ID riêng, ràng buộc với pre-auth session/luồng hợp lệ |
| **Purpose** | Login, enrollment, reset, step-up và phê duyệt giao dịch không dùng lẫn proof |
| **Challenge** | Ngẫu nhiên, mới, có thời hạn và bị chống dùng lại theo yêu cầu giao thức |
| **Authenticator** | Chỉ yếu tố đã đăng ký, còn hoạt động và đáp ứng chính sách được chấp nhận |
| **OTP** | Kiểm tra đúng account/seed và request, giới hạn thử, chống replay |
| **Push** | Gắn approval với request còn sống, chống phê duyệt nhầm và push fatigue |
| **WebAuthn** | Kiểm tra challenge, origin, RP ID, signature, UP/UV, credential/account mapping |
| **SSO** | Xác minh `state`, PKCE, OIDC nonce khi áp dụng và token validation đầy đủ |
| **Sensitive actions** | Yêu cầu độ mới/mức xác thực, target/action binding khi cần |
| **Resend/multi-tab** | Có hành vi thay thế, hủy, hết hạn rõ ràng; không trộn request |
| **Atomicity** | Cùng challenge/proof không thể hoàn tất hai lần do race |
| **Revocation** | Request cũ không vượt qua trạng thái account/credential đã thu hồi |
| **Session** | Nâng quyền/tạo phiên đúng lúc, quản lý session fixation và TTL |
| **Logs** | Có audit tối thiểu, không ghi OTP, seed hoặc session token |
| **Kiểm thử** | Có kịch bản chéo tài khoản, chéo phiên, chéo purpose, replay, concurrency và callback sai |

## 19. Ghi nhớ

1. **Xác thực không chỉ là “mã đúng”.** Bằng chứng phải đúng **tài khoản, yêu cầu, phiên, mục đích và chính sách**.
2. **Ngữ cảnh được chọn bởi phía đáng tin**, không được thay tùy ý qua tham số client.
3. **WebAuthn ràng buộc mật mã challenge và nguồn gốc dịch vụ**; OTP từ ứng dụng thường cần liên kết **kết quả xác minh** với transaction ở server, và vẫn có thể bị phishing.
4. **Challenge có vòng đời:** phát hành, chờ, hết hạn/hủy, tiêu thụ một lần; xử lý cạnh tranh phải nhất quán.
5. **Đăng nhập, thêm/gỡ MFA, recovery và step-up là các mục đích khác nhau**, không dùng chung một kết quả “đã MFA” không giới hạn.
6. **Phê duyệt hành động nhạy cảm cần đúng action/target**, không chỉ dựa vào một lần xác thực danh tính chung.
7. **Trong OAuth/OIDC, state, nonce và PKCE bảo vệ các khía cạnh riêng**, không nên dùng thay nhau.
8. **Thu hồi, resend và nhiều tab** đều có thể làm thay đổi ngữ cảnh; bên xác minh phải kiểm tra trạng thái hiện tại trước khi cấp quyền.

### Tài liệu tham khảo

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): kiểm tra trình xác thực, xác thực lại, replay resistance và vòng đời phiên.
- [W3C Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): yêu cầu và kiểm tra challenge, origin, RP ID, user verification.
- [RFC 4226 — HOTP](https://www.rfc-editor.org/rfc/rfc4226): mã OTP dựa trên bộ đếm, trạng thái và giới hạn thử.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): OTP theo thời gian, cửa sổ và xác minh dùng một lần.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): bảo vệ authorization flow và token.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, nonce, thông tin xác thực và kiểm chứng.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại, quy trình nhạy cảm và phòng lạm dụng.
- [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): xác nhận ý định giao dịch, dữ liệu được phê duyệt và những lỗi thiết kế thường gặp.

Khi triển khai, phải đối chiếu **giao thức thực dùng, loại trình xác thực, phiên bản tiêu chuẩn và mức rủi ro**. Một nonce, một chữ ký hoặc một mã OTP hợp lệ chỉ là một phần của quyết định bảo mật; **quyền được cấp phải luôn đúng ngữ cảnh của yêu cầu đã được kiểm chứng**.
