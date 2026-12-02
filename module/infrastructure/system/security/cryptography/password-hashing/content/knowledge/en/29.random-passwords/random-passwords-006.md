# Initial credential

**Initial credential** là thông tin xác thực được cấp hoặc thiết lập **lần đầu** để một người dùng bắt đầu sử dụng tài khoản, trước khi họ có mật khẩu cá nhân hoặc phương thức đăng nhập lâu dài. Ví dụ: quản trị viên tạo sẵn tài khoản cho nhân viên mới; hệ thống gửi lời mời thiết lập mật khẩu; hoặc một thiết bị/dịch vụ cần quy trình khởi tạo quyền truy cập ban đầu.

Đây là thời điểm đặc biệt nhạy cảm. Hệ thống phải trả lời đồng thời hai câu hỏi: **Ai được phép kích hoạt tài khoản này?** và **Bí mật khởi tạo sẽ được sinh, trao, xác minh, tiêu thụ và thay thế như thế nào?** Một mật khẩu ban đầu rất ngẫu nhiên vẫn có thể gây mất an toàn nếu gửi qua kênh dễ bị xem trộm, dùng chung cho nhiều tài khoản hoặc được phép đăng nhập mãi mãi.

Bài **“Initial credential”** thuộc chương **Mật khẩu ngẫu nhiên** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Chúng ta sẽ thiết kế vòng đời của mật khẩu tạm, lời mời đặt mật khẩu và bằng chứng kích hoạt; thực hành dùng CSPRNG, salt, Argon2id và cập nhật nhất quán trong database; đồng thời so sánh với bcrypt, scrypt, PBKDF2 và bảo vệ đăng nhập trước dò đoán trực tuyến lẫn ngoại tuyến.

> **Nguyên tắc thiết kế:** Ưu tiên **lời mời thiết lập bí mật riêng** hoặc xác thực qua nhà cung cấp danh tính thay vì phát một **mật khẩu mặc định dùng chung**. Nếu phải cấp mật khẩu tạm, nó phải **ngẫu nhiên riêng cho từng tài khoản**, chỉ có hiệu lực hạn chế, không cấp quyền quá mức, được thay thế an toàn sau bước xác minh đầu tiên và không bao giờ được lưu bản rõ trong database/log.

## 1. Initial credential là gì và không phải là gì?

Từ “credential” có thể chỉ nhiều loại bằng chứng xác thực. Trong quy trình khởi tạo cần phân biệt:

| Loại | Chức năng | Hình thức lưu và quản lý | Có phải mật khẩu lâu dài? |
| --- | --- | --- | --- |
| **Mật khẩu tạm ngẫu nhiên** | Cho phép người được cấp đi vào bước thiết lập tài khoản | Lưu bằng password KDF với salt; TTL, trạng thái tạm, kiểm soát phiên | **Không** |
| **Invitation / activation token** | Chứng minh quyền sử dụng **một lời mời** hoặc hoàn tất bước khởi tạo cụ thể | Token CSPRNG dài, lưu digest/HMAC, ràng buộc account/purpose/TTL/single-use | **Không** |
| **Mật khẩu tự chọn** | Đăng nhập về sau | Argon2id/scrypt/bcrypt/PBKDF2 với salt riêng, cost và metadata | **Có**, cho tới khi đổi/reset |
| **Passkey hoặc credential từ IdP** | Xác thực theo cơ chế bất đối xứng hoặc SSO | Khóa công khai/định danh liên kết và metadata; bí mật riêng quản lý ở thiết bị/IdP | Không phải mật khẩu nội bộ |
| **Mã OTP ngắn** | Xác minh một bước cụ thể, ví dụ email hoặc MFA | Thời hạn ngắn, giới hạn số lần thử, scope, bảo vệ giá trị được lưu | **Không** |
| **Mật khẩu mặc định giống nhau cho mọi account** | “Tiện” khi provisioning hàng loạt | Tạo bí mật dùng chung, khó thu hồi theo từng người | **Không nên sử dụng** |

Một URL chứa token kích hoạt **không phải** mật khẩu đăng nhập thông thường, dù cả hai đều là *bearer secret* trong một số bước. Hệ thống không được đưa token kích hoạt vào endpoint đăng nhập rồi coi nó là mật khẩu hiện hành, hoặc sử dụng một mã OTP ngắn như mật khẩu vĩnh viễn.

### 1.1. Các tình huống sử dụng thực tế

1. **Nhân viên mới:** bộ phận nhân sự đã xác minh nhân viên và tạo account; nhân viên cần cách thiết lập mật khẩu hoặc SSO mà quản trị viên không biết bí mật cuối cùng.
2. **Khách hàng được mời:** một chủ tổ chức mời người khác vào workspace; email nhận link kích hoạt, nhưng hệ thống cần kiểm soát ai được cấp quyền và khi nào.
3. **Tài khoản tạo bằng API quản trị:** một integration tạo hàng loạt account nhưng không nên có quyền đọc mọi mật khẩu người dùng.
4. **Khôi phục sau khi cấp sai credential:** lời mời hoặc mật khẩu tạm bị lộ và phải thu hồi/cấp lại.
5. **Chuyển đổi từ hệ thống legacy:** trước đây có mật khẩu mặc định hoặc mật khẩu tạm không hết hạn; hệ thống mới cần buộc thiết lập bí mật riêng và chấm dứt cơ chế cũ.

Không phải mọi hệ thống đều cần một mật khẩu ban đầu. Với SSO hoặc passkey, việc buộc tạo mật khẩu nội bộ có thể làm **tăng** bề mặt tấn công mà không mang lại lợi ích.

## 2. Vấn đề an ninh: “bootstrap trust”

Khi người dùng đã có một mật khẩu hợp lệ, server xác minh nó bằng hash đã lưu. Nhưng lúc account **chưa có mật khẩu cá nhân**, server phải dựa vào một bằng chứng khác để xác định ai được quyền đặt bí mật đầu tiên.

```text
Tài khoản chưa kích hoạt
        |
        v
  Chứng minh quyền nhận lời mời / bằng chứng ban đầu
        |
        v
  Đặt mật khẩu riêng hoặc gắn passkey/IdP
        |
        v
  Bảo vệ phiên, MFA và xác thực những lần sau
```

Điểm đáng lưu ý: **kênh nhận lời mời không tự động chứng minh mọi thuộc tính danh tính**. Nhận được email có thể chứng minh quyền kiểm soát hộp thư tại thời điểm đó, nhưng không luôn chứng minh đó là nhân viên đúng tên, chủ thiết bị hay người được tổ chức cho phép. Với tài khoản có quyền cao, cần quy trình **identity proofing** hoặc xác minh qua một kênh độc lập phù hợp.

### 2.1. Mô hình đe dọa

| Đối thủ/điều kiện | Nguy cơ | Kiểm soát chính |
| --- | --- | --- |
| Biết mật khẩu mặc định chung | Vào được nhiều tài khoản chưa đổi mật khẩu | Không dùng bí mật chung; cấp riêng cho mỗi account |
| Đánh cắp email hoặc link mời | Dùng token trước người nhận thực | TTL ngắn, one-time, xác minh bổ sung khi rủi ro cao |
| Quản trị viên biết mật khẩu tạm | Có thể đăng nhập thay người dùng nếu không có kiểm soát | Ưu tiên invitation token/SSO, audit và giới hạn quyền khởi tạo |
| Đoán mật khẩu tạm qua API | Brute force online, nhất là nếu mật khẩu ngắn | CSPRNG, rate limiting, MFA/step-up, backoff |
| Lấy cắp bảng hash | Đoán mật khẩu offline | Password KDF, salt riêng và cost hợp lý |
| Hai request kích hoạt cùng lúc | Cả hai cùng tìm cách chiếm quyền đặt mật khẩu | Atomic consume/CAS, transaction, credential version |
| Log chứa token/mật khẩu khởi tạo | Bí mật bị sao chép vào hạ tầng quan sát | Redaction, không log request/URL/token |
| Email scanner mở link | Token bị tiêu thụ trước người dùng | **GET không tự kích hoạt hoặc consume** |
| Account pending có sẵn quyền rộng | Đối thủ tận dụng lời mời chưa hoàn tất để truy cập | Trạng thái pending không có phiên đầy đủ |

## 3. Chọn mô hình cấp ban đầu

Ba mô hình thường gặp không có mức bảo đảm tương đương.

### 3.1. Mô hình A: Invitation để người dùng tự đặt mật khẩu

Máy chủ tạo account **chưa kích hoạt**, phát hành token ngẫu nhiên khó đoán và gửi lời mời đến kênh đã được phê duyệt. Người nhận mở trang kích hoạt, xác nhận bằng chứng theo chính sách, nhập **mật khẩu mới của riêng mình**, rồi server tiêu thụ token **trong cùng transaction** với việc lưu hash mới và chuyển trạng thái account.

```mermaid
flowchart TD
    A[Quản trị viên tạo account pending] --> B[Sinh invitation token bằng CSPRNG]
    B --> C[Lưu digest, account, purpose, expiry]
    C --> D[Phát lời mời qua kênh được phép]
    D --> E[GET mở trang: không consume]
    E --> F[POST token + mật khẩu mới]
    F --> G{Bằng chứng và policy đạt?}
    G -->|Không| H[Từ chối an toàn; không ghi credential]
    G -->|Có| I[Hash mật khẩu mới bằng Argon2id + salt mới]
    I --> J[Transaction claim token + CAS credential]
    J -->|Commit| K[Active theo chính sách, thu hồi link cũ]
    J -->|Fail| L[Rollback/đối soát; không tự cấp phiên]
```

**Lợi ích:** người tạo account và người chuyển thư mời không cần biết mật khẩu lâu dài. Token chỉ được dùng cho **mục đích kích hoạt**, có TTL và one-time semantics. Đây thường là một lựa chọn sạch hơn việc gửi mật khẩu tạm bằng email.

**Giới hạn:** ai chiếm được token trước khi nó được dùng có thể thử kích hoạt thay người nhận. Vì vậy lời mời phải gắn đúng account, mục đích, kênh gửi và biện pháp kiểm tra bổ sung tương xứng quyền hạn. Không có nghĩa cứ dùng invitation link thì đã giải quyết hoàn toàn danh tính người nhận.

### 3.2. Mô hình B: Mật khẩu tạm ngẫu nhiên, buộc đổi khi dùng lần đầu

Một số hệ thống không thể hỗ trợ invitation link ngay, hoặc cần nhập credential trên một giao diện cũ. Khi đó có thể dùng **mật khẩu tạm riêng biệt**:

1. Sinh mật khẩu đủ ngẫu nhiên từ **CSPRNG**, riêng cho từng account.
2. Chuyển đến người được cấp qua **kênh bảo mật đã đánh giá**, hạn chế lưu giữ.
3. Chỉ lưu **encoded password hash** trong DB, không lưu bản rõ để người quản trị xem lại.
4. Gắn account/credential state là `TEMPORARY`, có `expires_at` và giới hạn số lần thử.
5. Khi nhập đúng mật khẩu tạm, chỉ cấp **trạng thái xác thực hạn chế** để đặt mật khẩu mới, không cấp phiên có mọi quyền.
6. Hash mật khẩu mới với salt mới, cập nhật có điều kiện và vô hiệu hóa credential tạm.
7. Áp dụng MFA/step-up và chính sách phiên trước khi kích hoạt quyền đầy đủ.

**Lưu ý:** nếu mật khẩu tạm cho phép vào giao diện ứng dụng đầy đủ trước khi được đổi, cơ chế “force change at next login” dễ trở thành **cờ giao diện** thay vì một ranh giới bảo mật thật. Phải chặn quyền tại **server**, không chỉ chuyển hướng frontend sang trang đổi mật khẩu.

### 3.3. Mô hình C: SSO/passkey không phát mật khẩu nội bộ

Nếu danh tính được quản lý bởi IdP hoặc người dùng có passkey, hệ thống có thể khởi tạo account rồi yêu cầu xác thực tại IdP hoặc hoàn tất đăng ký passkey. Không có lý do mặc định phải tạo thêm một mật khẩu dùng chung. Cần ràng buộc external subject với account nội bộ một cách an toàn; kiểm soát khi người dùng đổi email, rời tổ chức hoặc mất thiết bị.

### 3.4. So sánh quyết định

| Tiêu chí | Invitation token | Mật khẩu tạm ngẫu nhiên | SSO/passkey |
| --- | --- | --- | --- |
| Người vận hành biết mật khẩu lâu dài? | Không | Không, nếu buộc thiết lập mật khẩu riêng | Không có mật khẩu nội bộ |
| Bí mật khởi tạo | Token ngẫu nhiên, scoped, one-time | Mật khẩu ngẫu nhiên, temporary state | Bằng chứng IdP/passkey |
| Cần lưu hash mật khẩu lúc tạo account? | Chưa cần | **Có** |
| Cơ chế chống replay | Consume token nguyên tử | Vô hiệu hash tạm bằng CAS/version và hạn chế phiên | Theo giao thức IdP/passkey |
| Độ phức tạp tích hợp | Cần endpoint invitation/activation | Cần state machine và first-use flow | Phụ thuộc IdP/device |
| Rủi ro kênh trao ban đầu | Link có thể bị lộ | Mật khẩu tạm có thể bị lộ khi trao | Phishing/định danh liên kết/thiết bị tùy cơ chế |

## 4. Sinh credential ban đầu: bắt buộc dùng CSPRNG

Không sinh bí mật khởi tạo bằng:

- `random.random()` hoặc bộ sinh số ngẫu nhiên không được thiết kế cho mật mã;
- timestamp, email, số nhân viên, `username + năm`;
- một mẫu `Welcome2026!` dùng chung;
- chuỗi dự đoán được từ ID tự tăng;
- password hash hoặc token phiên đem tái sử dụng làm mật khẩu tạm.

**CSPRNG** cung cấp các byte khó dự đoán. Trong Python, thư viện `secrets` phù hợp để sinh các giá trị ngẫu nhiên mật mã ở mức ứng dụng.

### 4.1. Sinh mật khẩu tạm ngẫu nhiên bằng `secrets.choice`

Nếu giao diện cũ yêu cầu mật khẩu nhập bằng tay, có thể dùng alphabet dễ phân biệt để tránh nhầm giữa `0/O` hoặc `1/l/I`. Ví dụ:

```python
import secrets

HUMAN_FRIENDLY_ALPHABET = (
    "ABCDEFGHJKLMNPQRSTUVWXYZ"
    "abcdefghijkmnpqrstuvwxyz"
    "23456789"
)


def generate_temporary_password(length: int = 24) -> str:
    if not 20 <= length <= 64:
        raise ValueError("Unsupported temporary password length")
    return "".join(
        secrets.choice(HUMAN_FRIENDLY_ALPHABET)
        for _ in range(length)
    )


temporary_password = generate_temporary_password()
# Chỉ trả qua kênh cấp phát được bảo vệ. Không print/log giá trị thật.
assert len(temporary_password) == 24
```

**`secrets.choice` không dùng phép modulo tùy tiện tự viết**, giảm nguy cơ thiên lệch khi chọn ký tự. Alphabet trên có 24 chữ cái hoa + 24 chữ cái thường + 8 chữ số, tức **56 lựa chọn** mỗi vị trí. Với 24 vị trí được sinh độc lập, entropy danh nghĩa là:

\[
H=24\log_2(56)\approx139.4\text{ bit}.
\]

Đây là tính toán **cho bộ sinh ngẫu nhiên thực sự**, không phải ước lượng cho mật khẩu do con người tự nghĩ ra. Số lượng ký tự và alphabet có thể thay đổi theo giao diện, nhưng phải giữ đủ không gian ngẫu nhiên và không ép quy tắc tạo chuỗi dễ đoán.

### 4.2. Sinh invitation token dưới dạng Base64url

Khi người dùng chỉ cần bấm một link, sử dụng token ngẫu nhiên dài có thể đơn giản hơn:

```python
import secrets


def generate_invitation_token() -> str:
    # 32 byte ngẫu nhiên => 256 bit entropy danh nghĩa.
    # token_urlsafe biểu diễn bằng Base64url, không bảo vệ token bằng mã hóa.
    return secrets.token_urlsafe(32)


invitation_token = generate_invitation_token()
assert len(invitation_token) == 43  # 32 byte Base64url bỏ padding
```

**Entropy của token** bắt nguồn từ 32 byte ngẫu nhiên, không phải độ dài 43 ký tự sau mã hóa. Base64url chỉ giúp đưa bí mật vào văn bản/URL. Ai có bản sao token trước khi nó hết hạn hoặc đã được tiêu thụ có thể thử sử dụng nó.

### 4.3. Không nhầm token khởi tạo với mật khẩu người dùng

Đối với một **mật khẩu do người dùng chọn**, đầu vào thường có entropy thấp, cần password KDF chuyên dụng. Với một **invitation token CSPRNG 256 bit**, database có thể lưu **SHA-256 digest** của token để lookup thay vì lưu token bản rõ, vì tiền ảnh từ không gian ngẫu nhiên rất lớn. Đây là hai mô hình đe dọa khác nhau:

| Dữ liệu | Cách lưu được cân nhắc | Vì sao |
| --- | --- | --- |
| Mật khẩu người dùng | Argon2id/scrypt/bcrypt/PBKDF2 + salt và work factor | Giảm hiệu quả đoán ngoại tuyến đối với bí mật dễ đoán |
| Mật khẩu tạm được dùng qua verifier mật khẩu | Password KDF + salt, phiên bản scheme và trạng thái TEMPORARY | Dùng chung đường xác minh có kiểm soát, tránh kho mật khẩu bản rõ |
| Invitation token 32 byte ngẫu nhiên | SHA-256 digest hoặc HMAC với khóa quản lý phù hợp | Tra cứu nhanh bằng digest; giá trị gốc vẫn phải giữ kín |
| OTP 6 chữ số | Cơ chế lưu có bảo vệ, giới hạn số lần thử, TTL và scope; cân nhắc HMAC | Không gian chỉ một triệu giá trị, hash nhanh không salt không đủ nếu DB lộ |

**Không lấy `SHA256(password)` làm password storage** chỉ vì thấy SHA-256 dùng để lưu invitation token.

## 5. Trao credential ban đầu an toàn

Đây thường là phần yếu nhất của quy trình. Tạo chuỗi ngẫu nhiên 256 bit sẽ không giúp ích nếu backend gửi chuỗi đó tới nhầm người hoặc ghi vào log.

### 5.1. Kênh chuyển giao và mức bảo đảm

| Kênh/biện pháp | Đánh giá rủi ro | Ghi chú |
| --- | --- | --- |
| Invitation link đến email đã xác minh thuộc quy trình tổ chức | Dùng được cho nhiều hệ thống thông thường | Hộp thư có thể bị chiếm; thêm bước proofing khi tài khoản nhạy cảm |
| Mật khẩu tạm gửi bằng email thông thường | Rủi ro vì bí mật được lưu và chuyển tiếp trong thư | **Không ưu tiên**; nếu bắt buộc phải đánh giá, giới hạn TTL và chỉ cấp quyền tạm |
| Mật khẩu tạm chuyển qua một kênh bảo mật được quản lý | Có thể giảm rủi ro | Xác minh đúng người nhận và không lưu plaintext lâu dài |
| Gửi username và mật khẩu tạm cùng một tin nhắn không bảo vệ | Dễ bị dùng nếu tin nhắn lộ | Tránh |
| SSO/passkey tại IdP hoặc thiết bị tin cậy | Có thể bỏ hẳn mật khẩu tạm | Cần quy trình liên kết account và xử lý mất thiết bị |
| Mật khẩu ban đầu được ghi vào ticket, chat công khai hoặc bảng tính | Tạo nhiều bản sao bí mật khó thu hồi | Tránh |

Một kênh chuyển giao “ngoài băng” chỉ tăng an toàn nếu **độc lập và được kiểm soát thực sự**. Gửi hai nửa bí mật qua hai kênh nhưng cả hai đều thuộc cùng hộp thư đã bị chiếm không tạo ra hai yếu tố độc lập.

### 5.2. Link kích hoạt và browser/email scanner

Email security scanner, hệ thống tạo preview hoặc trình duyệt có thể **GET** lời mời trước người dùng. Vì vậy:

- **GET** chỉ mở trang hoặc kiểm tra sơ bộ, **không được consume token** hoặc tự kích hoạt account.
- Chỉ **POST có hành động xác nhận** sau khi qua các chính sách mới được thay credential.
- Token không được rò qua `Referer`, third-party analytics, access log của reverse proxy hay trace URL đầy đủ.
- Dùng HTTPS, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` cho nội dung nhạy cảm và hạn chế script bên thứ ba.
- Có thể xóa token khỏi URL hiển thị sau khi tiếp nhận theo thiết kế an toàn, nhưng không chuyển sang lưu trong `localStorage` hoặc telemetry không được bảo vệ.

Một lời mời chỉ nên thể hiện **một mục đích**: tạo credential ban đầu cho account cụ thể. Không dùng chung nó làm reset token, email verification token và session token.

## 6. Trạng thái tài khoản và vòng đời initial credential

Không nên chỉ dùng một cột `password_hash` mà không biết bản ghi đang là **tạm** hay **đã kích hoạt**. Hệ thống cần mô hình trạng thái có thể kiểm toán.

```mermaid
flowchart TD
    A[PROVISIONED / chưa kích hoạt] --> B{Mô hình onboarding}
    B -->|Invitation| C[INVITED / token còn hiệu lực]
    B -->|Mật khẩu tạm| D[TEMPORARY_CREDENTIAL]
    C --> E[Chứng minh lời mời và chọn mật khẩu mới]
    D --> F[Verify mật khẩu tạm, session hạn chế]
    F --> E
    E --> G[Transaction commit credential mới]
    G --> H[ACTIVE sau các chính sách/MFA cần thiết]
    C --> I[EXPIRED hoặc REVOKED]
    D --> I
    I --> J[Cấp lại qua quy trình có proofing]
```

Trạng thái account và trạng thái credential có thể là **hai thuộc tính độc lập**; ví dụ account `PENDING_ACTIVATION` nhưng invitation đã hết hạn. Đừng suy rằng account `ACTIVE` chỉ vì lời mời đã được mở hoặc mật khẩu tạm đã nhập đúng.

### 6.1. Những bất biến quan trọng

\[
\begin{aligned}
\text{Initial credential hết hạn/đã dùng}&\Rightarrow\text{không thể kích hoạt lần nữa},\\
\text{Chưa hoàn tất onboarding}&\Rightarrow\text{không có phiên đầy đủ},\\
\text{Credential mới được lưu}&\Rightarrow\text{hash + salt mới + cost phù hợp},\\
\text{Hai yêu cầu dùng cùng bằng chứng}&\Rightarrow\text{tối đa một lần commit},\\
\text{Không xác nhận được DB commit}&\Rightarrow\text{không tự tuyên bố thành công}.
\end{aligned}
\]

Các bất biến này phải được thực thi ở **server, database và session layer**, không phải chỉ bằng nút “Tiếp tục” hoặc màn hình buộc đổi mật khẩu của frontend.

### 6.2. First-use khác với “đổi mật khẩu bình thường”

Trong đổi mật khẩu khi account đang ACTIVE, người dùng chứng minh **mật khẩu hiện tại** rồi chọn mật khẩu mới. Trong first-use:

- Với invitation token, họ **chưa có mật khẩu hiện tại**; không được yêu cầu một mật khẩu không tồn tại.
- Với mật khẩu tạm, server **verify mật khẩu tạm** nhưng chỉ dùng kết quả cho **quyền thiết lập mật khẩu mới**, không mặc định coi đó là phiên đăng nhập thông thường.
- Với passwordless/SSO, bằng chứng là phương thức tương ứng; không giả vờ token mời là một mật khẩu nội bộ.

## 7. Lưu password hash và metadata khởi tạo

Đối với một **mật khẩu tạm**, hệ thống vẫn nên lưu một password hash tự mô tả như Argon2id PHC string:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

Chuỗi trên chỉ minh họa **cấu trúc**, không phải một bản ghi dùng được. Hash chứa scheme, phiên bản, tham số, salt và digest; nó **không tự chứa** trạng thái `TEMPORARY`, hết hạn hoặc quyền phiên. Các thuộc tính đó phải nằm trong metadata được server quản lý.

### 7.1. Một mô hình bảng tối giản

```sql
-- Pseudocode gần với PostgreSQL để minh họa ràng buộc.
CREATE TABLE account_credentials (
    account_id          UUID PRIMARY KEY,
    password_hash       TEXT,
    credential_version  BIGINT NOT NULL DEFAULT 0,
    credential_state    TEXT NOT NULL
                        CHECK (credential_state IN (
                            'NONE', 'TEMPORARY', 'ACTIVE'
                        )),
    temporary_expires_at TIMESTAMPTZ,
    changed_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT credential_state_consistency CHECK (
        (credential_state = 'NONE'
            AND password_hash IS NULL
            AND temporary_expires_at IS NULL)
        OR (credential_state = 'TEMPORARY'
            AND password_hash IS NOT NULL
            AND temporary_expires_at IS NOT NULL)
        OR (credential_state = 'ACTIVE'
            AND password_hash IS NOT NULL
            AND temporary_expires_at IS NULL)
    )
);

CREATE TABLE onboarding_invitations (
    invitation_id          UUID PRIMARY KEY,
    account_id             UUID NOT NULL
                           REFERENCES account_credentials(account_id),
    token_digest           BYTEA NOT NULL UNIQUE,
    issued_version         BIGINT NOT NULL,
    purpose                TEXT NOT NULL DEFAULT 'initial_setup'
                           CHECK (purpose = 'initial_setup'),
    issued_at              TIMESTAMPTZ NOT NULL,
    expires_at             TIMESTAMPTZ NOT NULL,
    consumed_at            TIMESTAMPTZ,
    revoked_at             TIMESTAMPTZ,
    CONSTRAINT invitation_expiry_valid
        CHECK (expires_at > issued_at)
);
```

**Đây là schema minh họa**, chưa gồm bảng accounts, các ràng buộc onboarding doanh nghiệp, outbox, rate limiting, session, quản lý tổ chức/quyền hay toàn bộ chính sách audit. Với account chỉ có invitation, `password_hash` ban đầu là `NULL` trong trạng thái `NONE`; như vậy không cần tạo một **mật khẩu giả** hoặc hash của chuỗi rỗng.

### 7.2. Những trường cần được kiểm soát

| Metadata | Tại sao cần? |
| --- | --- |
| `credential_state` | Phân biệt account chưa đặt mật khẩu, đang có password tạm và đã kích hoạt |
| `credential_version` | Chặn request đồng thời ghi đè credential vừa được thiết lập |
| `temporary_expires_at` | Chặn sử dụng mật khẩu tạm sau hạn, không phụ thuộc job cleanup |
| `token_digest` | Tra cứu invitation mà không lưu token bản rõ |
| `purpose` | Không để token tạo password dùng sang API khác |
| `consumed_at` / `revoked_at` | Chống replay và thực thi trạng thái single-use/revocation |
| `issued_version` | Lời mời không còn hợp lệ nếu credential đã đổi sau khi phát hành |

**Encoded hash** phải được lưu nguyên vẹn; đừng dùng cột `VARCHAR(60)` của bcrypt cũ rồi cắt Argon2id PHC string. Hash mới dùng salt ngẫu nhiên riêng; đối với pepper/HMAC bổ sung, khóa cần được quản lý riêng khỏi DB và có chính sách rotation.

## 8. Ví dụ Python: phát hành mật khẩu tạm với Argon2id

Ví dụ dùng `argon2-cffi` (`python -m pip install argon2-cffi`). Các tham số minh họa cần được **benchmark trên môi trường triển khai thực**, cân bằng RAM/CPU, độ trễ và số phép KDF đồng thời. Đoạn code chỉ tạo credential ở tầng dịch vụ; không chứa phần gửi hoặc ghi DB.

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.low_level import Type


password_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: 64 MiB; chỉ minh họa
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


@dataclass(frozen=True)
class NewTemporaryCredential:
    secret_for_one_time_delivery: str
    encoded_hash_for_database: str
    expires_at: datetime


def issue_temporary_credential(
    now: datetime,
) -> NewTemporaryCredential:
    if now.tzinfo is None:
        raise ValueError("Expected timezone-aware datetime")

    secret = generate_temporary_password(length=24)
    encoded_hash = password_hasher.hash(secret)
    return NewTemporaryCredential(
        secret_for_one_time_delivery=secret,
        encoded_hash_for_database=encoded_hash,
        expires_at=now + timedelta(minutes=20),
    )


example = issue_temporary_credential(datetime.now(timezone.utc))
# secret_for_one_time_delivery chỉ tồn tại ngắn trong bộ nhớ
# để chuyển qua kênh được kiểm soát; KHÔNG log/print/ghi DB.
assert example.encoded_hash_for_database.startswith("$argon2id$")
```

**Quan trọng:** DTO minh họa tạm chứa plaintext vì hệ thống còn phải **chuyển giao một lần**. Trong ứng dụng thật, hạn chế vòng đời và quyền truy cập biến này; tránh serialize toàn DTO vào log, message queue, event bus hoặc error report. Không tái hiện lại mật khẩu tạm từ hash nếu người dùng báo mất; phải **thu hồi và cấp mới** qua quy trình đã xác minh.

### 8.1. Xác minh mật khẩu tạm

```python
from enum import Enum, auto

from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class TemporaryVerifyResult(Enum):
    MATCH = auto()
    MISMATCH = auto()
    UNAVAILABLE = auto()


def verify_temporary_password(
    supplied_password: str,
    *,
    encoded_hash: str,
    expires_at: datetime,
    credential_state: str,
    now: datetime,
) -> TemporaryVerifyResult:
    if credential_state != "TEMPORARY" or now >= expires_at:
        return TemporaryVerifyResult.UNAVAILABLE

    if not encoded_hash.startswith("$argon2id$"):
        return TemporaryVerifyResult.UNAVAILABLE

    try:
        password_hasher.verify(encoded_hash, supplied_password)
        return TemporaryVerifyResult.MATCH
    except VerifyMismatchError:
        return TemporaryVerifyResult.MISMATCH
    except (InvalidHashError, VerificationError, MemoryError, OSError):
        return TemporaryVerifyResult.UNAVAILABLE
```

Trong những phiên bản phổ biến của `argon2-cffi`, `VerifyMismatchError` là một nhánh của `VerificationError`. Vì vậy cần bắt **mismatch trước** lỗi xác minh tổng quát. `UNAVAILABLE` ở ví dụ gộp expired/state-invalid/hash-invalid/KDF failure để nhấn mạnh **không cấp quyền**; production phải phân loại chính xác nguyên nhân **nội bộ**, không đánh đồng tất cả với mật khẩu sai hoặc tăng bộ đếm mismatch.

**Đây chưa phải endpoint production:** còn phải có giới hạn kích thước input trước KDF, parser/allowlist của hash metadata, rate limiting, chống enumeration, kiểm tra phiên/tài khoản và cập nhật trạng thái **nguyên tử trong DB**. Việc kiểm tra `now <expires_at` trong code ứng dụng không thay thế predicate thời hạn tại thời điểm ghi.

### 8.2. Vì sao vẫn dùng Argon2id cho mật khẩu tạm rất ngẫu nhiên?

Mật khẩu tạm có thể có entropy cao, nhưng nó được xử lý như một **mật khẩu xác minh qua API**; dùng chung chuẩn password hashing giúp duy trì thiết kế, quyền truy cập DB và logic migration nhất quán. Không vì mật khẩu tạm ngẫu nhiên mà tạo một nhánh **lưu plaintext** hoặc dùng SHA-256 thuần cho mọi password.

Với invitation token random 256 bit chỉ cần lookup, digest SHA-256 có thể phù hợp như đã phân biệt ở mục 4. **Đừng lấy khác biệt này làm lý do trộn hai loại secret vào cùng một bảng và cùng verifier mà không có scheme/version.**

## 9. Invitation token: lưu digest và consume một lần

Ví dụ tạo digest cho token ngẫu nhiên:

```python
import hashlib
import secrets


def create_invitation_material() -> tuple[str, bytes]:
    token = secrets.token_urlsafe(32)
    digest = hashlib.sha256(token.encode("ascii")).digest()
    return token, digest


delivered_token, stored_digest = create_invitation_material()
assert len(stored_digest) == 32
# Chỉ stored_digest được đưa vào DB; delivered_token chỉ chuyển giao.
```

Token phải gắn với **đúng account, đúng purpose, TTL, trạng thái và credential version**. Dù digest không cho phép khôi phục token 256-bit ngẫu nhiên, **giá trị token gốc** trong URL/email vẫn là bí mật cần bảo vệ trước khi tiêu thụ.

### 9.1. Atomic claim trong transaction

Không thực hiện:

```text
SELECT invitation WHERE consumed_at IS NULL
UPDATE credential SET password_hash = new_hash
UPDATE invitation SET consumed_at = now
```

Nếu các lệnh không cùng transaction với predicate cập nhật nguyên tử, hai request có thể đều thấy lời mời chưa dùng rồi cố đặt mật khẩu riêng. Pseudocode SQL:

```sql
BEGIN;

-- 1. Giành quyền sử dụng token chỉ khi nó còn hợp lệ.
UPDATE onboarding_invitations
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_digest = :token_digest
  AND purpose = 'initial_setup'
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
RETURNING invitation_id, account_id, issued_version;

-- Nếu không có đúng một hàng: ROLLBACK, không tạo credential.

-- 2. Dùng account_id/issued_version do DB trả về, không tin
--    account_id do client gửi.
UPDATE account_credentials
SET password_hash = :new_encoded_hash,
    credential_state = 'ACTIVE',
    temporary_expires_at = NULL,
    credential_version = credential_version + 1,
    changed_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :issued_version
  AND credential_state = 'NONE'
RETURNING credential_version;

-- Nếu không có đúng một hàng: ROLLBACK cả claim ở bước 1.
-- Thu hồi các invitation khác và ghi audit/outbox nếu chính sách yêu cầu.

COMMIT;
```

Đây là **pseudocode nhiều câu lệnh**; ứng dụng phải xử lý kết quả `RETURNING` và rollback nếu điều kiện không đạt. Không chạy rời rạc các câu lệnh rồi tin rằng chúng đã tạo một transaction. Các quyền account/role thực tế có thể cần bước xác minh bổ sung trước khi chuyển sang `ACTIVE`, thay vì lập tức bật toàn bộ quyền như ví dụ.

### 9.2. Mật khẩu mới phải được tạo như thế nào?

Quy trình activation cần:

1. Kiểm tra chính sách mật khẩu mới: độ dài, không cắt ngắn, Unicode nhất quán, danh sách mật khẩu phổ biến/đã lộ.
2. Tạo **Argon2id encoded hash** với **salt mới** và cost đã benchmark; hoặc KDF khác được chính sách phê duyệt.
3. Claim token còn hợp lệ và cập nhật credential theo version **trong cùng transaction**.
4. Sau commit, thu hồi các invitation còn lại, áp dụng quản lý session/MFA, phát thông báo an toàn.

Nếu mật khẩu mới bị từ chối vì quá ngắn hoặc đã lộ, **không tiêu thụ** lời mời như một lần thiết lập credential thành công. Nếu transaction thất bại trước commit, rollback cả token và password update.

## 10. First-use mật khẩu tạm: chặn replay và quyền quá rộng

Mật khẩu tạm có thể được dùng trong endpoint riêng, ví dụ `POST /auth/temporary-credential`. Sau khi verifier báo khớp, server chưa nên trả full access token. Nó có thể tạo một **limited onboarding session** ràng buộc với:

- account và phiên bản credential hiện tại;
- mục đích duy nhất là thiết lập mật khẩu mới/bước MFA bắt buộc;
- thời hạn rất ngắn;
- số lần thử và hành vi được phép;
- trạng thái `TEMPORARY` vẫn cần được kiểm tra khi hoàn tất.

```text
TEMPORARY hash + TTL
        |
        v
verify mật khẩu tạm thành công
        |
        v
ONBOARDING-ONLY context (không có quyền ứng dụng thông thường)
        |
        v
nhập mật khẩu cá nhân mới + policy + MFA nếu cần
        |
        v
Argon2id hash mới + salt mới
        |
        v
CAS UPDATE theo version/state/TTL
        |
        v
vô hiệu hóa mật khẩu tạm, tăng credential_version,
thu hồi các onboarding sessions cũ và hoàn tất kích hoạt
```

### 10.1. CAS đổi từ TEMPORARY sang ACTIVE

```sql
UPDATE account_credentials
SET password_hash = :new_encoded_hash,
    credential_state = 'ACTIVE',
    temporary_expires_at = NULL,
    credential_version = credential_version + 1,
    changed_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_state = 'TEMPORARY'
  AND temporary_expires_at > CURRENT_TIMESTAMP
  AND credential_version = :expected_version
  AND password_hash = :expected_temporary_hash
RETURNING credential_version;
```

Nếu số hàng cập nhật là **0**, account có thể đã được kích hoạt, bị hủy, hết hạn hoặc bị thay credential bởi request khác. **Không bỏ predicate version** để “thử lại cho thành công”; phải đánh giá trạng thái hiện tại và yêu cầu xác thực lại nếu cần.

**Tính one-time:** sau commit, hash tạm bị **thay bằng hash mật khẩu cá nhân mới** và state không còn `TEMPORARY`. Request dùng mật khẩu tạm lần nữa không được vào luồng active. Nếu một limited session đã được tạo trước commit, nó không thể tự trở thành phiên đầy đủ nếu chưa có kiểm tra trạng thái/credential version phù hợp.

### 10.2. Có nên cho phép đăng nhập bình thường bằng mật khẩu tạm?

Không nên. Nếu buộc phải hỗ trợ vì lý do tương thích, phải giới hạn quyền ở **server authorization**, có TTL, MFA/step-up phù hợp và chặn các endpoint nhạy cảm cho tới khi đổi mật khẩu. Một flag “phải đổi” chỉ nằm trong giao diện và không được API khác kiểm tra sẽ không đủ.

## 11. Hạn dùng, thu hồi, cấp lại và khôi phục

### 11.1. TTL là điều kiện sử dụng, không phải chỉ là job dọn dẹp

Lưu `expires_at` trong DB nhưng không kiểm tra khi sử dụng là một lỗi. Job xóa token hết hạn có thể chạy chậm, worker chết hoặc hàng vẫn tồn tại trong cache; **server phải kiểm tra hạn tại thời điểm claim/verify**.

Thời hạn cụ thể tùy kênh gửi, độ nhạy account và UX. Ví dụ mật khẩu tạm có TTL vài chục phút là một **cấu hình minh họa**, không có một thời hạn chung đúng cho mọi tổ chức. Với lời mời cần thời gian dài hơn, cân nhắc bước proofing/step-up và quyền tối thiểu trong trạng thái pending.

### 11.2. Cấp lại không đồng nghĩa cho xem lại

Do database chỉ lưu hash hoặc digest, bộ phận hỗ trợ không thể **đọc lại** mật khẩu tạm/token cũ. Khi cần cấp lại:

1. Xác minh người yêu cầu theo quy trình độc lập, đúng mức quyền.
2. Thu hồi credential/invitation còn hoạt động theo chính sách.
3. Sinh **giá trị mới bằng CSPRNG** và lưu hash/digest mới.
4. Tăng credential version hoặc dùng cơ chế hủy hiệu lực cũ.
5. Chuyển giao qua kênh được phép; ghi audit không có bản rõ.
6. Rate limit số lần yêu cầu cấp lại để chống spam và làm phiền nạn nhân.

Không cho người không xác thực liên tục gửi lại invitation để **vô hiệu hóa vô hạn** lời mời hợp lệ của người dùng khác. Phản hồi cho email không tồn tại và đang pending cần được thiết kế chống account enumeration.

### 11.3. Sau kích hoạt: credential tạm phải biến mất về mặt hiệu lực

Xóa file/memo chứa mật khẩu tạm chỉ là một phần. Hệ thống phải đảm bảo mật khẩu tạm **không còn xác minh thành công cho quyền truy cập**, session onboarding đã thu hồi, token mời khác không thể dùng để ghi đè mật khẩu hiện tại và audit có bằng chứng thay đổi.

Không giữ password tạm dưới dạng `backup_password`, `emergency_password` hoặc một hash phụ không có thời hạn vì nó trở thành đường đăng nhập thay thế khó quản lý.

## 12. Tại sao không dùng password tạm như một reset token?

Hai cơ chế có thể đều giúp người dùng đến trang tạo password nhưng **hợp đồng** khác nhau:

| Đặc tính | Temporary password | Invitation/reset token |
| --- | --- | --- |
| Người dùng phải nhập qua form password? | Thường có | Thường trong link hoặc mã riêng |
| Cách xác minh | Password KDF verify với hash đã lưu | Digest lookup/claim theo token ngẫu nhiên |
| Rate limit theo lần thử | Cần vì có endpoint đoán mật khẩu | Cần chống đoán token, spam và DoS |
| Scope | Chỉ onboarding/first use, không full session | Chỉ thiết lập/đặt lại credential theo purpose |
| Nguyên tử khi hoàn tất | CAS thay hash và state/version | Consume token + thay credential trong transaction |
| Được dùng lại sau hoàn tất? | **Không** | **Không** |

Đừng thiết kế endpoint “nếu login password sai, thử coi chuỗi này có phải reset token không”. Việc pha trộn nhiều loại secret trong một bộ xác minh tạo nguy cơ **downgrade, logic bypass và khó kiểm toán**.

## 13. Password KDF vẫn bảo vệ được gì khi initial credential rất ngẫu nhiên?

Hệ thống lưu hash phải giả định có thể bị đánh cắp database. Khi đó đối thủ có **hash, salt và metadata**, có thể thử ứng viên offline mà không chịu limiter của API.

| Thuật toán | Điểm chính | Vai trò trong initial credential |
| --- | --- | --- |
| **Argon2id** | `m/t/p`, memory-hard; thường là lựa chọn phù hợp cho password storage mới | Hash cả mật khẩu tạm và mật khẩu lâu dài với salt riêng, cost đã benchmark |
| **scrypt** | Tham số `N/r/p`, memory-hard | Lựa chọn được phê duyệt trong hệ thống thích hợp, lưu đầy đủ metadata |
| **bcrypt** | Cost và salt trong format; lưu ý nhiều triển khai có giới hạn hiệu lực khoảng 72 byte | Có thể xử lý account legacy, cần ngăn truncation/kiểm soát byte |
| **PBKDF2-HMAC** | PRF, iterations và salt; chi phí chủ yếu CPU | Sử dụng trong môi trường/chính sách thích hợp, thông số đủ mạnh |
| **MD5/SHA-1/SHA-256 thuần** | Hàm băm nhanh không thiết kế làm password KDF | **Không dùng lưu mật khẩu**, kể cả mật khẩu tạm |

**Salt** ngẫu nhiên riêng cho mỗi lần tạo hash khiến hai account dùng cùng password có hash khác nhau, giảm tái sử dụng tính trước. **Work factor** tăng chi phí thử một ứng viên. **Random initial password** giảm khả năng đối thủ chọn trúng ứng viên ngay từ đầu. Ba yếu tố giải quyết **các vấn đề khác nhau**.

### 13.1. Hash mới khi người dùng hoàn tất first use

Sau khi người dùng tạo mật khẩu cá nhân:

- Sinh **salt mới**, không tái dùng salt của mật khẩu tạm.
- Dùng **current password hashing policy**, không mặc định bê nguyên scheme/cost của account legacy.
- Lưu encoded hash tự mô tả và metadata Unicode/input profile theo chính sách.
- Tăng credential version, cập nhật state bằng CAS, áp dụng session revocation.
- Không cho phép mật khẩu cá nhân mới chỉ vì nó dài; kiểm tra breached-password list hoặc chính sách phù hợp.

### 13.2. Work factor và nguy cơ DoS lúc onboarding

Ví dụ Argon2id cấu hình `memory_cost=65536 KiB` tương đương **64 MiB** RAM làm việc theo tham số cho một phép KDF. Với 16 phép verify/hash đồng thời, phần RAM theo tham số gần:

\[
16\times64\text{ MiB}=1024\text{ MiB}=1\text{ GiB}.
\]

Chưa kể runtime, buffer và các worker khác. Đây là **ước lượng để học**, không phải cấu hình được khuyến nghị chung. Các endpoint invitation/temporary login cần **giới hạn kích thước input, rate limiting, concurrency/admission control**, không mở vô hạn phép hash mới chỉ vì account chưa kích hoạt.

Không giải quyết quá tải bằng cách **giảm work factor tự động**, lưu mật khẩu mới thành SHA-256 thuần hoặc chấp nhận plaintext tạm. Khi không thể hash/verify đáng tin cậy, phải **fail closed** và trả lỗi dịch vụ an toàn.

## 14. Lỗi thường gặp trong quy trình cấp lần đầu

| Lỗi thiết kế | Hậu quả | Cách sửa |
| --- | --- | --- |
| Mọi account có mật khẩu `Welcome2026!` | Một bí mật bị lộ mở nhiều account | CSPRNG và bí mật riêng; tốt hơn là invitation/SSO |
| Sinh secret từ timestamp/user ID hoặc `random.random()` | Có thể đoán được | `secrets` hoặc CSPRNG đáng tin |
| Gửi mật khẩu tạm bằng email thông thường mà không đánh giá | Bản rõ tồn tại trong hộp thư và các bản sao | Ưu tiên invitation, kênh bảo mật và thời hạn ngắn |
| Lưu mật khẩu tạm bản rõ để admin xem lại | Lộ DB/support tool kéo theo credential trực tiếp | Lưu Argon2id/salt; cấp mới khi mất |
| Không có TTL/one-time | Secret tạm trở thành cửa hậu đăng nhập | Expiry, revoke, CAS và state machine |
| GET invitation kích hoạt ngay | Scanner/preview có thể kích hoạt nhầm | GET không consume; POST xác nhận |
| Cho temporary password vào mọi API | Người cầm bí mật tạm được toàn quyền | Limited onboarding authorization server-side |
| Chỉ chuyển hướng UI sang trang đổi password | Có thể gọi API khác bỏ qua hạn chế | Kiểm tra account/credential state ở backend |
| Dùng SHA-256 thuần để lưu password do con người chọn | Dò đoán offline nhanh khi DB lộ | Password KDF với salt/work factor |
| Dùng Argon2id cho từng lần lookup token dài rồi không giới hạn request | Tốn RAM/CPU không cần thiết, tăng DoS | Digest lookup cho token entropy cao và limiter |
| Claim token và ghi hash ở hai transaction | Token mất dù credential chưa đổi hoặc race | Atomic transaction + rollback |
| Không kiểm tra version khi first-use | Request đồng thời ghi đè mật khẩu mới | CAS trên state/version/hash hoặc token |
| Invitation phát hành trước lần đổi password vẫn hợp lệ | Link cũ có thể đổi lại credential mới | Invalidate theo credential version và thu hồi |
| Redis/DB outage được coi là secret sai | Gây khóa account sai và mất tín hiệu vận hành | Tách mismatch với lỗi hạ tầng |
| Log token, password hay encoded hash | Tạo kho bí mật thứ hai không kiểm soát | Redaction ở nguồn, quyền truy cập tối thiểu |
| Cấp session đầy đủ khi chưa hoàn tất MFA | Bỏ qua điều kiện xác thực của sản phẩm | Step-up/MFA và session policy sau activation |

## 15. Phản hồi an toàn và khả năng liệt kê tài khoản

Đối thủ có thể thử email/username để hỏi “tài khoản này đang chờ kích hoạt không?”. Nếu endpoint trả “đã được mời”, “đã có mật khẩu tạm” hoặc “email chưa tồn tại” khác nhau, nó có thể lộ trạng thái người dùng.

Với yêu cầu gửi lại lời mời hoặc khởi tạo khôi phục, phản hồi công khai có thể là:

> “Nếu tài khoản đủ điều kiện, hướng dẫn tiếp theo sẽ được gửi qua kênh đã đăng ký.”

Trong hệ thống vận hành, vẫn phân biệt `ACCOUNT_NOT_FOUND`, `INVITATION_ACTIVE`, `INVITATION_EXPIRED`, `TEMP_PASSWORD_MISMATCH`, `HASH_INVALID`, `KDF_FAILURE` và `CREDENTIAL_STORE_UNAVAILABLE`. Không dùng một `False` chung rồi ghi tất cả lỗi thành “mật khẩu sai”.

### 15.1. Không chỉ thống nhất thông điệp

Account enumeration còn có thể lộ qua:

- **HTTP status**: 404/409/429 chỉ cho account có thật.
- **Thời gian phản hồi**: account thật phải verify KDF, account giả trả ngay.
- **Email/tin nhắn tự động**: gửi quá nhiều lời mời cho account có thật.
- **Rate-limit threshold**: account thật bị chặn theo trạng thái khác account chưa tồn tại.
- **Redirect/headers**: URL hoặc response code hé lộ `pending`, `temporary`, `active`.

Hãy đánh giá toàn bộ hành vi ứng dụng; nếu dùng một phép verify giả để cân bằng timing, nó cũng tốn RAM/CPU và phải được bảo vệ khỏi DoS.

### 15.2. Thông điệp khi credential đã hết hạn

Có thể hướng người dùng qua **luồng cấp lại hoặc hỗ trợ** mà không xác nhận công khai account có tồn tại hay trạng thái cụ thể. Đừng tiết lộ hash scheme, TTL chính xác theo account, tên bảng, thông tin IdP hay lỗi DB trong response. Với người đã chứng minh quyền kiểm soát tài khoản, trải nghiệm có thể chi tiết hơn theo chính sách.

## 16. Transaction, race condition và commit chưa rõ

**Race** thường xuất hiện khi hai trình duyệt cùng mở invitation hoặc người dùng nhấn gửi form nhiều lần:

```text
Request A                       Request B
---------                       ---------
Đọc invitation còn hiệu lực
                                Đọc invitation còn hiệu lực
Chuẩn bị hash mật khẩu P1
                                Chuẩn bị hash mật khẩu P2
Ghi password_hash(P1)
                                Ghi password_hash(P2)
Đánh dấu invitation đã dùng
                                Đánh dấu invitation đã dùng
```

Nếu chỉ kiểm tra trước rồi ghi tách rời, cả hai có thể nghĩ mình thành công. **Atomic claim + CAS** trong cùng transaction làm **tối đa một request** được quyền hoàn tất credential setup. Với mật khẩu tạm, compare-and-swap theo `credential_state`, `credential_version` và hash cũ ngăn request đến sau ghi đè.

### 16.1. Timeout quanh COMMIT

Ứng dụng gửi `COMMIT`, DB có thể đã ghi thành công nhưng kết nối đứt trước ACK. Khi đó:

- Không khẳng định “kích hoạt đã thành công” nếu chưa có bằng chứng.
- Không tự khẳng định “chưa thay mật khẩu” rồi retry với token/credential mới một cách mù quáng.
- Dùng một **operation ID/idempotency record** hoặc cơ chế đối soát đã được thiết kế để xác định trạng thái.
- Không cho cùng token thực hiện **lần thay đổi thứ hai** chỉ vì client chưa nhận được response đầu tiên.
- Không phát session đầy đủ trên một trạng thái commit còn mơ hồ.

**Lặp lại phản hồi an toàn** cho cùng operation sau đối soát không đồng nghĩa **lặp lại side effect**. Đây là điểm quan trọng của one-time semantics.

### 16.2. Email và outbox

Nếu gửi thông báo “đã kích hoạt” **trước khi DB commit**, người dùng có thể nhận email dù transaction sau đó rollback. Một thiết kế thường dùng **transactional outbox**: ghi account state, credential và event trong cùng transaction; worker xử lý email sau commit và có retry/idempotency phù hợp. Outbox không tự bảo đảm gửi email chính xác một lần, nên nội dung thông báo không được giả định đồng nhất với số lần thay credential.

## 17. Quan sát và xử lý sự cố

Một hệ thống onboarding cần quan sát **bao nhiêu account thực sự hoàn tất** và **vì sao không thể hoàn tất**, nhưng không thu thập bí mật.

### 17.1. Metric nên có

| Nhóm | Ví dụ | Dùng để làm gì? |
| --- | --- | --- |
| Cấp initial credential | Số invitation/temporary password đã phát hành | Kiểm soát tần suất, phát hiện lạm dụng |
| Hoàn tất onboarding | Tỉ lệ từ pending sang active, độ trễ hoàn tất | Đánh giá hiệu quả trải nghiệm |
| TTL và thu hồi | Token expired/revoked/consumed, số lần reissue | Tìm sự cố chuyển giao hoặc spam |
| Bảo mật | Mismatch tạm, replay token, concurrency conflict | Phát hiện brute force/chiếm quyền |
| Hashing | Latency Argon2id, KDF OOM, concurrency, memory use | Bảo vệ tải và đánh giá cost |
| Hạ tầng | DB commit unknown, deadlock, outbox backlog | Khắc phục sự cố vận hành |
| Chất lượng dữ liệu | Unsupported hash format, profile mismatch | Bảo đảm migration đúng |

**Không** dùng email, username, mật khẩu hoặc token làm label metric có cardinality cao. Nếu cần liên hệ sự kiện tới account, dùng ID nội bộ hạn chế quyền hoặc pseudonymous identifier theo chính sách.

### 17.2. Ví dụ log sự kiện an toàn

```json
{
  "event": "initial_credential_setup",
  "outcome": "ACTIVATION_CONFLICT",
  "credential_kind": "INVITATION_TOKEN",
  "reason_code": "VERSION_CHANGED",
  "correlation_id": "example-request-81",
  "latency_ms": 173
}
```

Dữ liệu trên là **giả**. Không ghi `temporary_password`, `invitation_token`, `token_digest`, password hash, salt, pepper, session cookie, request body hoặc URL chứa token vào log, trace hay crash report. Cần kiểm tra cả middleware/SDK/APM, không chỉ code `logger.info` tự viết.

### 17.3. Ứng phó khi initial credential bị lộ

Nếu có bằng chứng mật khẩu tạm hoặc lời mời đã bị lộ:

1. **Thu hồi credential/invitation còn hiệu lực** bằng version/state/revocation, không chỉ xóa email.
2. Kiểm tra account đã được kích hoạt hoặc phiên nào được tạo trong khoảng nghi vấn.
3. Thu hồi session/refresh token theo chính sách; yêu cầu xác thực lại và MFA/step-up nếu cần.
4. Cấp một lời mời mới **qua kênh và quy trình proofing an toàn**, không phục hồi lại bí mật cũ.
5. Điều tra đường rò: email, URL/referrer, log, support ticket, thiết bị, IdP.
6. Thông báo chủ tài khoản/đơn vị liên quan theo mức độ ảnh hưởng; không đưa bí mật mới vào thông báo.

Nếu bảng password hash của chính hệ thống bị lộ, kẻ tấn công có thể **dò ngoại tuyến** dù login API có rate limiting. Cần đánh giá KDF, salt/cost, phạm vi bí mật bị lộ và yêu cầu reset; chỉ tăng work factor cho hash mới **không thu hồi bản hash cũ** mà đối thủ đã giữ.

## 18. Bài tập tình huống

### Tình huống A: tài khoản khởi tạo với mật khẩu chung

Một ứng dụng cấp 200 tài khoản nhân viên mới với cùng mật khẩu `Welcome2026!`, buộc đổi ở lần đăng nhập đầu. Tài khoản chưa được người dùng mở vẫn có quyền truy cập vào các API thông thường.

**Phân tích:** Bí mật chung mở khả năng truy cập nhiều account và dấu “phải đổi” ở frontend không ngăn API khác. Thay bằng invitation/SSO hoặc mật khẩu tạm **riêng cho mỗi account**, giới hạn TTL/attempts, và chặn toàn bộ quyền thường ở **server** trước khi kích hoạt.

### Tình huống B: mật khẩu tạm sinh bằng thời gian

Một lập trình viên tạo password ban đầu bằng `email + current_timestamp` rồi chuyển thành chuỗi hex.

**Phân tích:** Đầu vào có thể đoán, encoding hex không tạo thêm entropy. Cần `secrets`/CSPRNG và độ dài thích hợp; không trộn thông tin có thể đoán làm nguồn bí mật.

### Tình huống C: reset token bị dùng như password

Ứng dụng chấp nhận một invitation token tại endpoint `/login` như mật khẩu, sau đó tạo session đầy đủ mà chưa thiết lập mật khẩu cá nhân.

**Phân tích:** Vi phạm scope của token và ranh giới quyền onboarding. Token chỉ nên dùng tại endpoint khởi tạo, gắn account/purpose/TTL/one-time và **không cấp full session**.

### Tình huống D: GET kích hoạt từ email scanner

Một hệ thống đánh dấu invitation “used” ngay khi URL được mở. Dịch vụ bảo vệ email tự kiểm tra link trước nhân viên.

**Phân tích:** Người dùng không còn kích hoạt được dù chưa đặt mật khẩu. GET không consume; chỉ POST xác nhận sau khi qua policy mới được claim token và commit credential.

### Tình huống E: hai trình duyệt cùng gửi form thiết lập

Hai request sử dụng cùng token, cùng thấy chưa dùng; request A ghi hash của mật khẩu P1, request B ghi P2, cả hai trả success.

**Phân tích:** Kiểm tra `used_at` trước rồi update tách rời không bảo vệ race. Dùng atomic `UPDATE ... WHERE unused ... RETURNING` và CAS credential version trong **một transaction**. Chỉ một commit được phép.

### Tình huống F: mật khẩu tạm hết hạn nhưng người dùng vẫn login

Server chỉ xóa các password tạm qua job chạy mỗi đêm. Hash tạm chưa bị xóa khi TTL đã qua nên verifier vẫn chấp nhận.

**Phân tích:** Job cleanup không thay thế kiểm tra `expires_at > now`. Gate và predicate DB khi first-use phải từ chối sau hạn, dù bản ghi vẫn còn trong DB.

### Tình huống G: bộ phận hỗ trợ muốn “xem lại” mật khẩu tạm

Người dùng làm mất mật khẩu tạm. Bộ phận hỗ trợ đề xuất lưu `temporary_password_plaintext` trong DB để hiển thị lại.

**Phân tích:** Không được tạo kho plaintext. Hash là một chiều; xử lý bằng quy trình xác minh người yêu cầu, **thu hồi giá trị cũ và cấp mới**, rồi chuyển qua kênh bảo vệ.

### Tình huống H: Argon2id quá tải khi tạo hàng nghìn account

Một batch provisioning tạo hàng nghìn mật khẩu tạm và hash Argon2id song song không giới hạn, làm cạn RAM hệ thống.

**Phân tích:** Cần queue/admission, giới hạn KDF concurrency, benchmark RAM/CPU và xử lý lỗi; có thể dùng invitation chỉ cần token digest để tránh tạo mật khẩu tạm không cần thiết. Không hạ work factor hoặc lưu SHA-256 mật khẩu người dùng chỉ để vượt tải.

### Tình huống I: nhân viên đã hoàn tất kích hoạt nhưng link cũ vẫn hoạt động

Sau khi account ACTIVE và có mật khẩu riêng, một invitation cũ chưa hết hạn vẫn cho người khác đặt lại hash vì API không kiểm tra `credential_version`.

**Phân tích:** Token khởi tạo không được trở thành cửa sau reset password. Gắn version lúc phát hành, chỉ cho cập nhật credential trạng thái `NONE`/pending và **thu hồi các lời mời cũ** khi kích hoạt; nếu không có bằng chứng phù hợp phải dùng luồng recovery riêng.

## 19. Ma trận kiểm thử Initial credential

| Kịch bản | Kỳ vọng |
| --- | --- |
| Sinh hai mật khẩu tạm cho hai account | Giá trị riêng, từ CSPRNG; không dựa vào username/time |
| Sinh invitation token 32 byte ngẫu nhiên | 43 ký tự Base64url; digest SHA-256 32 byte được lưu |
| Account chưa kích hoạt | Không truy cập được quyền ACTIVE chỉ nhờ trạng thái pending |
| Mật khẩu tạm đúng, chưa hết hạn | Chỉ nhận quyền onboarding/đặt password, chưa có full session |
| Mật khẩu tạm sai | Từ chối, tăng limiter phù hợp, không đổi credential |
| Mật khẩu tạm quá hạn | Từ chối cả khi hàng hash chưa được cleanup |
| Hash malformed hoặc KDF OOM | Fail closed; phân loại lỗi vận hành, không ghi mismatch giả |
| GET lời mời từ email scanner | Không tiêu thụ token hoặc tạo account ACTIVE |
| POST lời mời hợp lệ, password mới mạnh | Token consumed, hash mới có salt riêng, CAS update và commit |
| Password mới nằm trong breached list | Từ chối, invitation chưa được tiêu thụ thành công |
| Hai POST cùng một lời mời | Chỉ một commit; request còn lại không ghi đè |
| Hai phiên dùng cùng mật khẩu tạm | Credential version/CAS ngăn kích hoạt hai lần |
| Invitation token bị revoke hoặc version đã đổi | Không được dùng để thiết lập lại password |
| Mất ACK sau COMMIT | Trạng thái chưa chắc chắn; đối soát, không lặp side effect |
| Resend invitation từ người không xác thực | Rate limit/anti-enumeration và proofing phù hợp |
| Account SSO/passkey | Không buộc tạo password nội bộ vô ích |
| Mật khẩu/tokens xuất hiện trong log/metrics | **Phải thất bại kiểm thử bảo vệ dữ liệu**; loại bỏ thu thập bí mật |
| DB chỉ lưu encoded hash/digest | Không có plaintext credential, salt/params đúng format |

### 19.1. Pseudocode kiểm thử race

```text
GIVEN account A chưa có password và invitation R đang ACTIVE
AND issued_version = 0
WHEN hai request cùng POST R với password P1 và P2
THEN chỉ một transaction claim R được commit
AND credential_version của A tăng đúng một lần
AND account credential được lưu bằng hash của đúng một password
AND R là CONSUMED và các link cũ không còn hiệu lực
AND request thất bại không được cấp session hoặc trả kết quả thành công
```

### 19.2. Pseudocode kiểm thử temporary credential

```text
GIVEN account A ở TEMPORARY, expires_at còn hiệu lực
WHEN người dùng verify đúng temporary password
THEN chỉ nhận onboarding context có thời hạn và quyền hạn chế

GIVEN cùng context và password mới hợp lệ
WHEN DB CAS thay hash và state sang ACTIVE thành công
THEN temporary password không còn được xác minh cho quyền first-use
AND session/token trước khi kích hoạt được xử lý theo policy
```

Integration test cần mô phỏng cả DB rollback, timeout, concurrent update và worker email retry; dùng dữ liệu giả, không sử dụng account hay mật khẩu production để kiểm tra.

## 20. Checklist triển khai

- [ ] Xác định rõ người dùng có thực sự cần **mật khẩu tạm** hay có thể dùng **invitation/SSO/passkey** an toàn hơn.
- [ ] Không phát mật khẩu mặc định **dùng chung**; secret khởi tạo sinh ngẫu nhiên riêng bằng **CSPRNG**.
- [ ] Định nghĩa rõ quyền, scope, tài khoản, purpose và thời hạn của từng loại initial credential.
- [ ] Ưu tiên để **người dùng tự chọn mật khẩu lâu dài**; người quản trị không biết bí mật cuối.
- [ ] Không gửi password/token bản rõ qua kênh không được đánh giá; không lưu trong spreadsheet/ticket/log/APM.
- [ ] Nếu dùng mật khẩu tạm, lưu **Argon2id/scrypt/bcrypt/PBKDF2** với salt và work factor phù hợp; không giữ plaintext.
- [ ] Nếu dùng invitation token dài ngẫu nhiên, lưu **digest/HMAC phù hợp**, TTL và trạng thái one-time, không nhầm với password KDF.
- [ ] **GET không consume** invitation; chỉ POST hợp lệ mới thực hiện thay đổi credential.
- [ ] Mật khẩu mới được kiểm tra độ dài, Unicode, danh sách đã lộ và tạo hash **salt mới** trước commit.
- [ ] Temporary credential chỉ cho phép **onboarding session**, không cấp full access trước hoàn tất chính sách/MFA.
- [ ] Token claim + cập nhật hash + credential version/state được **đồng bộ nguyên tử** bằng transaction/CAS.
- [ ] Sau khi kích hoạt, mật khẩu tạm và invitation cũ không còn hiệu lực; session/refresh token được xử lý theo policy.
- [ ] Khi cần cấp lại, xác minh người yêu cầu, thu hồi secret cũ và phát sinh secret mới; không “xem lại” plaintext.
- [ ] Có rate limiting, backoff, input-size limits và KDF concurrency control để chống brute force/DoS.
- [ ] Phản hồi công khai không để lộ account tồn tại hoặc đang pending, nhưng log/metric **nội bộ** vẫn phân loại đúng sự cố.
- [ ] Có đường xử lý khi DB/KDF lỗi, commit không rõ, email/outbox lỗi và worker retry mà **không cấp quyền sai**.
- [ ] Lưu hash/metadata đúng định dạng, không cắt PHC string hoặc thay đổi cost bằng cách sửa text.
- [ ] Có test single-use, TTL, replay, hai request song song, account activation, KDF error, log redaction và session revocation.

**Kết luận:** **Initial credential** là bước thiết lập **niềm tin ban đầu** giữa người được cấp tài khoản và hệ thống. Một bí mật ngẫu nhiên mạnh chỉ phát huy tác dụng nếu được **trao đúng người, giới hạn mục đích/quyền và thời hạn, tiêu thụ hoặc thay thế đúng một lần**. Ưu tiên invitation/SSO khi phù hợp; nếu phải dùng mật khẩu tạm, sinh riêng bằng CSPRNG, lưu dưới **password hash có salt và work factor**, không cấp phiên đầy đủ cho tới khi người dùng thiết lập credential lâu dài. Kết hợp transaction/CAS, chống replay, rate limiting, MFA, quản lý phiên và giám sát không rò bí mật để bảo vệ toàn bộ vòng đời từ tài khoản chưa kích hoạt đến đăng nhập an toàn.
