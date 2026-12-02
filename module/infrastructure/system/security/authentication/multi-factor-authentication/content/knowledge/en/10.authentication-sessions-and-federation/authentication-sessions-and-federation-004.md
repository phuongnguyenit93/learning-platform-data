# Đổi định danh phiên sau khi hoàn thành MFA hoặc nâng mức xác thực

Một người mở trang đăng nhập và được cấp một **phiên tạm** trước khi nhập mật khẩu. Sau khi mật khẩu đúng, họ vẫn phải xác minh yếu tố thứ hai. Khi MFA hoàn tất, hệ thống có thể **nâng phiên lên trạng thái đã xác thực đầy đủ**. Nếu vẫn giữ nguyên **định danh phiên (session ID)** đã tồn tại trước khi xác thực, một kẻ tấn công từng biết hoặc cố định ID đó có thể có cơ hội sử dụng trạng thái xác thực mới của nạn nhân.

Biện pháp trọng tâm là **đổi định danh phiên khi ranh giới tin cậy thay đổi** (*session ID regeneration/rotation on authentication or privilege elevation*): phát hành một định danh mới, gắn mức xác thực đã được kiểm chứng với phiên mới và khiến định danh cũ **không còn sử dụng được để hưởng quyền mới**. Cần thực hiện việc này khi hoàn tất đăng nhập MFA và khi một phiên được **nâng mức xác thực (step-up)**, chứ không chỉ tạo lại cookie một cách hình thức.

Bài thuộc chương **Phiên xác thực và liên kết định danh** của module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION** với mục tiêu *hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan*. Kiến thức là **an toàn thông tin tổng quát**, không phụ thuộc ngôn ngữ lập trình, framework, máy chủ web hay nền tảng đăng nhập cụ thể.

**Sau bài học, bạn có thể:**

1. Phân biệt **session ID**, trạng thái phiên và bằng chứng MFA.
2. Giải thích cơ chế **session fixation**, vì sao xác thực thành công không tự loại bỏ nguy cơ đó.
3. Thiết kế luồng **trước xác thực → chờ MFA → đã MFA → step-up** với định danh và quyền tương ứng.
4. Xác định cách **tạo phiên mới, vô hiệu phiên cũ, chuyển trạng thái hợp lệ** và xử lý các yêu cầu đồng thời.
5. Phân biệt luân chuyển **cookie phiên**, **access token**, **refresh token**, và phiên riêng của **Identity Provider (IdP)** với **Relying Party/Service Provider (RP/SP)**.
6. Viết checklist kiểm thử bảo đảm rằng ID cũ không thể tiếp tục sử dụng sau khi hoàn tất MFA hoặc nâng mức xác thực.

## 1. Session ID là gì và khác gì với kết quả MFA?

**Session (phiên)** là ngữ cảnh do dịch vụ quản lý để liên kết các yêu cầu liên tiếp với một chủ thể, tình trạng xác thực và quyền truy cập. Một trình duyệt có thể giữ cookie chứa **session ID**, còn server dùng ID đó để truy xuất dữ liệu phiên.

Ví dụ cấu trúc khái niệm:

~~~text
Cookie của trình duyệt:
  __Host-session=<GIÁ_TRỊ_NGẪU_NHIÊN_KHÔNG_PHẢI_VÍ_DỤ_THẬT>

Dữ liệu phiên trên server:
  session_id: <định danh bí mật, không hiển thị/log>
  account_id: user-example
  auth_state: primary_verified
  assurance: chưa hoàn tất yêu cầu MFA
  authenticated_at: <thời điểm, nếu có>
  expires_at: <mốc hết hạn>
~~~

**Session ID là một bearer secret trong nhiều kiến trúc:** ai nắm được giá trị hợp lệ có thể gửi yêu cầu gắn với phiên đó, trừ khi có các lớp ràng buộc hoặc bảo vệ bổ sung. Vì vậy ID phải **khó đoán, không bị lộ, được truyền và lưu an toàn**.

**MFA success** lại là **một sự kiện/bằng chứng** cho biết các yêu cầu xác thực đã được đáp ứng. Kết quả này không tự động thay thế ID đang giữ trong cookie hoặc token. Ứng dụng phải **cập nhật ranh giới phiên đúng cách**.

### Ba loại dữ liệu không được đánh đồng

| Thành phần | Chức năng | Sai lầm thường gặp |
| --- | --- | --- |
| **Session ID** | Chỉ tới một phiên hoặc đại diện quyền sử dụng phiên | Dùng nguyên ID trước và sau khi nâng quyền |
| **Trạng thái xác thực** | Cho biết đã kiểm chứng những yếu tố nào, khi nào, mức bảo đảm gì | Tin cờ **mfa=true** do client gửi |
| **Bằng chứng MFA** | OTP hợp lệ, assertion WebAuthn, kết quả xác thực qua IdP... | Xem bằng chứng một lần như quyền vĩnh viễn hoặc dùng cho phiên khác |

Việc đổi session ID giải quyết **một nguy cơ về tiếp quản phiên khi thay đổi quyền**; nó không thay thế việc **kiểm chính xác bằng chứng MFA**.

## 2. Vì sao cần đổi ID: cơ chế session fixation

**Session fixation** xảy ra khi kẻ tấn công khiến nạn nhân sử dụng một session ID mà kẻ tấn công **đã biết hoặc kiểm soát được trước khi nạn nhân xác thực**. Nếu dịch vụ tiếp tục dùng ID đó sau khi đăng nhập thành công, kẻ tấn công có thể gửi lại ID và hưởng trạng thái đăng nhập của nạn nhân.

~~~mermaid
sequenceDiagram
    participant T as Kẻ tấn công
    participant U as Nạn nhân
    participant S as Dịch vụ
    T->>S: Có/biết một session ID trước xác thực
    T-->>U: Khiến trình duyệt dùng ID đã biết
    U->>S: Nhập thông tin đăng nhập và hoàn tất MFA
    alt Dịch vụ KHÔNG đổi ID
        S->>S: Nâng quyền ngay trên ID cũ
        T->>S: Gửi lại ID đã biết
        S-->>T: Có nguy cơ truy cập như nạn nhân
    else Dịch vụ đổi ID đúng cách
        S->>S: Phát hành ID mới, vô hiệu ID cũ
        S-->>U: Cookie phiên mới
        T->>S: Thử lại ID cũ
        S-->>T: Từ chối
    end
~~~

Điểm quan trọng: kẻ tấn công trong mô hình này **không cần tự vượt qua MFA** nếu dịch vụ biến **ID đã biết từ trước** thành chìa khóa truy cập phiên đã được MFA của nạn nhân.

### Fixation khác hijacking

- **Session fixation:** kẻ tấn công biết/đặt được ID **trước khi** người dùng đăng nhập hoặc nâng quyền; dịch vụ giữ nguyên ID ở ranh giới bảo mật.
- **Session hijacking:** kẻ tấn công đánh cắp hoặc lạm dụng một **ID/token đã xác thực** qua XSS, thiết bị bị chiếm, log, proxy hoặc đường khác.

**Đổi ID sau MFA giúp chống fixation nhưng không ngăn mọi dạng hijacking.** Nếu ID mới tiếp tục bị lộ, vẫn cần cookie security, phòng chống XSS, bảo vệ thiết bị, giới hạn phiên và thu hồi token.

## 3. Những thời điểm tạo ranh giới tin cậy mới

Không chỉ khi đăng nhập lần đầu, **mọi thay đổi quan trọng về mức xác thực hoặc quyền** đều đáng được đánh giá để thay session ID.

| Chuyển trạng thái | Ví dụ | Yêu cầu quản lý phiên |
| --- | --- | --- |
| Chưa đăng nhập → đã đăng nhập | Đăng nhập hoàn chỉnh một bước | Phát hành ID mới thay vì nâng ID khách |
| Đã qua mật khẩu → hoàn tất MFA | Mật khẩu đúng, sau đó TOTP hoặc FIDO | Phát hành ID phiên MFA mới; ID chờ MFA không được dùng quyền cao |
| Phiên thường → đã step-up | Xác minh thêm khi mở bảng quản trị | Luân chuyển ID hoặc tạo phiên/quyền tăng cường riêng có ràng buộc chặt |
| Đổi vai trò/đặc quyền | Trở thành quản trị viên, truy cập tài nguyên nhạy cảm | Cập nhật phiên và đổi ID khi mức quyền thay đổi; kiểm authorization |
| Khôi phục tài khoản | Hoàn tất quy trình recovery | Thu hồi/luân chuyển phiên theo chính sách, kiểm các phiên cũ |
| Đổi thông tin xác thực | Đổi mật khẩu, thêm/xóa MFA | Đánh giá thu hồi các phiên liên quan; bảo vệ lần xác thực tiếp theo |
| Tái xác thực sau rủi ro | Phiên cũ bị nghi ngờ, người dùng chứng minh lại | Không tiếp tục tin ID/ngữ cảnh cũ vô điều kiện |

**Khác biệt cần giữ:** sau khi người dùng hoàn tất **MFA để đăng nhập**, thông thường phải cắt ranh giới giữa **phiên chưa đầy đủ xác thực** và **phiên đầy đủ**. Với **step-up**, có thể tạo phiên mới mang mức bảo đảm cao hơn hoặc dùng **bằng chứng/phạm vi tăng cường riêng được gắn chặt với phiên/hành động**; không được để **ID cũ đã biết** tự kế thừa quyền cao.

## 4. Mô hình trạng thái phiên nhiều bước

Một luồng đăng nhập nhiều bước nên quản lý trạng thái tường minh:

~~~mermaid
flowchart TD
    A[anonymous / pre-auth] --> B{Yếu tố ban đầu hợp lệ?}
    B -- Không --> X[Giữ trạng thái thấp hoặc từ chối]
    B -- Có --> C[primary_verified / mfa_pending]
    C --> D{MFA hợp lệ, đúng challenge?}
    D -- Không --> Y[Không cấp quyền đầy đủ]
    D -- Có --> E[Đổi session ID, kết thúc ID trước MFA]
    E --> F[authenticated / mfa_completed]
    F --> G{Hành động đòi mức cao hơn?}
    G -- Không --> H[Truy cập theo quyền hiện có]
    G -- Có --> I[Step-up challenge]
    I --> J{Đủ mức bảo đảm mới?}
    J -- Không --> H
    J -- Có --> K[Luân chuyển ranh giới phiên và quyền]
    K --> L[elevated / scoped and time-limited]
~~~

### Trạng thái thấp không đồng nghĩa phiên tự do

Ở trạng thái **mfa_pending**, ứng dụng có thể cần lưu ID tạm để:

- Biết tài khoản đang hoàn tất xác minh.
- Gắn challenge MFA với đúng lần đăng nhập.
- Đếm số lần thử, timeout và xử lý hủy.
- Hỗ trợ người dùng chọn phương thức MFA đã đăng ký.

Nhưng nó **không được**:

- Truy cập dữ liệu chỉ dành cho tài khoản đã xác thực đầy đủ.
- Thay yếu tố bảo mật hoặc số/email khôi phục theo đường tắt.
- Phát token API có quyền đầy đủ.
- Tự đặt **mfa_completed** từ một tham số do trình duyệt gửi.

**Chính server** xác minh các điều kiện và quyết định trạng thái. Nếu MFA thất bại/hết hạn, không có sự kiện nào được phép tự nâng quyền.

## 5. Quy trình luân chuyển ID đúng ở thời điểm MFA thành công

Một thiết kế server-side có thể triển khai các bước sau:

1. **Đọc và xác minh phiên trước MFA:** ID hiện tại tồn tại, chưa bị thu hồi, thuộc đúng ngữ cảnh đăng nhập và chỉ có quyền phù hợp.
2. **Xác minh challenge MFA:** đúng tài khoản, phương thức đã đăng ký, còn thời hạn, đúng phiên/mục đích và chưa dùng lại.
3. **Tạo ID mới:** sử dụng bộ sinh ngẫu nhiên an toàn mật mã, đủ entropy và không tái sử dụng ID cũ.
4. **Tạo phiên sau MFA:** gắn đúng tài khoản, thời điểm xác thực, phương thức/mức bảo đảm và chính sách phiên.
5. **Vô hiệu ID cũ:** chuyển phiên cũ sang **revoked/consumed** hoặc xóa hiệu lực của nó để không thể sử dụng sau điểm cắt quyền.
6. **Hoàn tất chuyển trạng thái nhất quán:** chống yêu cầu đồng thời khiến cả ID cũ và mới được nâng quyền ngoài ý muốn.
7. **Gửi cookie/token mới qua kênh bảo vệ:** chỉ sau khi server có trạng thái phiên tương ứng.
8. **Kiểm quyền từng yêu cầu:** không mặc định có cookie là được mọi quyền; tài nguyên phải đánh giá mức xác thực và authorization.

~~~mermaid
sequenceDiagram
    participant U as Trình duyệt
    participant S as Dịch vụ
    participant DB as Kho phiên
    U->>S: Nộp bằng chứng MFA với ID cũ
    S->>DB: Đọc trạng thái pre-MFA và challenge
    S->>S: Xác minh bằng chứng đúng tài khoản/phiên
    S->>S: Sinh ID mới khó đoán
    S->>DB: Tạo phiên MFA mới và vô hiệu ID cũ
    DB-->>S: Xác nhận trạng thái nhất quán
    S-->>U: Set-Cookie chứa ID mới
    U->>S: Yêu cầu tiếp theo dùng ID mới
    S-->>U: Quyền theo trạng thái MFA và policy
~~~

**Ràng buộc cốt lõi:** sau điểm thành công, một request dùng **ID cũ** phải **không thể nhận mức MFA mới**. Đổi giá trị cookie trong trình duyệt mà vẫn giữ **ID cũ hợp lệ với quyền nâng cao** ở server là **không đạt mục tiêu**.

### Mẫu logic ở mức thuật toán

~~~text
verifyMfaAndRotate(oldSessionId, mfaResponse):
    old = loadSession(oldSessionId)
    require old is valid and old.authState == MFA_PENDING
    require old.mfaChallenge matches this request and is not expired
    require verifyAuthenticator(old.accountId, mfaResponse) == SUCCESS

    newSessionId = secureRandomSessionId()
    newSession = createSession(
        id = newSessionId,
        account = old.accountId,
        authState = MFA_COMPLETED,
        assurance = verifiedAssurance,
        authTime = currentTime,
        policyVersion = currentPolicy
    )

    atomically:
        require old is still valid and challenge is unused
        consume old.mfaChallenge
        persist newSession
        revoke oldSessionId

    setSecureSessionCookie(newSessionId)
    return success
~~~

Đây là **pseudocode ngôn ngữ trung lập**, không phải ví dụ mã chạy được. Trong kiến trúc thực, cách bảo đảm tính nhất quán phụ thuộc session store, transaction, locking và hạ tầng phân tán. Cần xử lý **lỗi hoặc retry** để không cấp quyền cao khi bước chuyển trạng thái chưa hoàn tất.

## 6. Không “nâng cấp tại chỗ” một ID đã có quyền sử dụng từ trước

Một anti-pattern phổ biến:

~~~text
Trước MFA:
    session_id = SID_A
    authenticated = false
    mfa_pending = true

Sau MFA:
    session_id = SID_A     <-- ID không thay đổi
    authenticated = true
    mfa_completed = true
~~~

Nếu **SID_A** đã bị kẻ tấn công biết hoặc cố định, họ có thể dùng nó sau khi nạn nhân hoàn tất MFA. Điểm nguy hiểm không nằm ở việc server lưu boolean; nó nằm ở **định danh mang quyền mới vẫn giống định danh trước ranh giới xác thực**.

Cách đúng về nguyên tắc:

~~~text
Trước MFA:
    SID_A -> session mức thấp

Sau MFA thành công:
    SID_B -> session đã đáp ứng MFA
    SID_A -> revoked / không còn quyền sử dụng

Các yêu cầu mới:
    chỉ SID_B có trạng thái MFA mới
~~~

**Không sửa ID bằng quy luật dự đoán được**, ví dụ nối thêm chữ **mfa** vào ID cũ. ID mới phải là giá trị ngẫu nhiên độc lập, đủ khó đoán.

### Đổi ID vào thời điểm nào?

- Nếu luồng có **mật khẩu → MFA**, có thể đổi ID khi vượt ranh giới đầu tiên và **đổi tiếp khi MFA hoàn tất**; không nên để ID tiền xác thực trở thành ID có quyền đầy đủ.
- Nếu luồng dùng **passkey xác minh đầy đủ ngay ở bước đăng nhập**, tạo phiên đã xác thực với ID mới sau khi WebAuthn được kiểm chứng.
- Nếu ứng dụng đăng nhập qua IdP, phiên ứng dụng **vẫn cần được phát hành/đổi tại chính ứng dụng** sau khi kiểm chứng kết quả liên kết định danh.

Mốc chính là **thay đổi quyền hoặc mức bảo đảm**, không phải số màn hình người dùng đã nhìn thấy.

## 7. Step-up: nâng mức bảo đảm trong một phiên đã đăng nhập

**Step-up authentication** khác đăng nhập ban đầu. Ví dụ: người dùng có phiên thường để xem hồ sơ, nhưng mở trang quản trị hoặc đổi MFA đòi xác thực mới/mạnh hơn.

Hai cách quản lý phổ biến:

**Phương án A — Luân chuyển phiên hiện tại:** sau step-up thành công, phát hành **ID mới**, vô hiệu ID cũ và lưu mức bảo đảm cao hơn với thời hạn/phạm vi cụ thể.

**Phương án B — Giữ phiên nền nhưng tạo một bằng chứng/quyền tăng cường riêng:** quyền tăng cường được ràng buộc với **tài khoản, phiên hiện hành, hành động, thời hạn và yêu cầu xác thực** bằng cơ chế server kiểm soát; session ID cũ không tự được nâng quyền. Phương án này thường phức tạp hơn và phải kiểm soát nguy cơ chia sẻ/chiếm bằng chứng quyền mới.

Trong bài này, nếu hệ thống **chọn nâng chính session** thì nguyên tắc quan trọng là **luân chuyển định danh khi nâng mức xác thực**.

| Thuộc tính | Phiên thường | Phiên/khả năng sau step-up |
| --- | --- | --- |
| Danh tính | Đã xác minh đủ cho thao tác thường | Cùng danh tính, **mức bảo đảm mới** |
| Session ID | ID mức thường | ID mới nếu nâng session |
| Phạm vi | Tài nguyên thông thường | Chỉ thao tác/nhóm quyền được phê duyệt |
| Thời hạn | Theo chính sách session bình thường | Có thể ngắn hơn và yêu cầu chứng minh mới |
| Bằng chứng | Thời điểm và phương thức đăng nhập ban đầu | Thêm **auth_time, phương thức, assurance, purpose** phù hợp |
| Khi hết step-up | Quyền nâng cao hết hiệu lực | Cần **hạ cấp/đổi trạng thái an toàn**, có thể luân chuyển lại |

### Đừng duy trì quyền tăng cường mãi mãi

Nếu một phiên có thời hạn đăng nhập kéo dài, không nên để **step-up một lần** tự mở mọi hành động nhạy cảm về sau. Cần tính tới **độ mới**, phạm vi, hành động và biến động rủi ro. Nếu quyền giảm sau khi step-up hết hạn, phải chắc chắn client không còn dùng ID/token cũ để lấy quyền cao.

**Một bước step-up bằng MFA không tự đồng nghĩa người dùng đã phê duyệt một giao dịch cụ thể.** Thay người nhận, chuyển tiền hoặc cấp quyền cần **authorization và transaction binding** riêng khi chính sách yêu cầu.

## 8. Tạo session ID an toàn

Dù luân chuyển đúng thời điểm, ID mới vẫn phải khó đoán.

Các yêu cầu:

- Sinh bằng **cryptographically secure random number generator (CSPRNG)**.
- Có entropy đủ lớn; thực hành phổ biến là **ít nhất 128 bit ngẫu nhiên chất lượng cao** cho ID dạng bearer, với mức cụ thể theo kiến trúc/chính sách.
- Không chứa mật khẩu, OTP, email, user ID, vai trò, thời gian hoặc giá trị có thể suy ra.
- Không tái sử dụng ID của phiên trước đó.
- Không truyền ID trong URL/query string vì dễ rò qua history, referrer và log.
- Không ghi **giá trị session ID/token thô** vào application logs, tracing, ticket hoặc analytics.
- Hỗ trợ thu hồi và hết hạn phía server; bảo vệ session store khỏi truy cập trái phép.

**Session ID không nên mang thông tin cần giải mã để xác định quyền.** Kiến trúc dùng JWT hoặc token có chữ ký có các quy tắc riêng về xác minh, hiệu lực và thu hồi; **chữ ký của token không thay thế việc luân chuyển quyền khi tăng mức xác thực**.

### ID mới không cần liên quan hình thức tới ID cũ

Tránh kiểu:

~~~text
SID_A + "-mfa"
hash(SID_A)
SID_A + timestamp
base64(userId + authLevel)
~~~

Các cách này dễ tạo quan hệ dự đoán hoặc lộ thông tin. Cần một **định danh mới độc lập** được server kiểm soát.

## 9. Bảo vệ cookie phiên sau khi luân chuyển

Trong hệ thống web dùng cookie, ID mới nên được cấp qua **Set-Cookie** với các thuộc tính bảo vệ phù hợp.

Ví dụ về cấu hình khái niệm:

~~~http
Set-Cookie: __Host-session=<SESSION_ID_MỚI>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Những thuộc tính thường quan trọng:

| Thuộc tính/biện pháp | Mục đích |
| --- | --- |
| **Secure** | Chỉ gửi cookie qua kết nối HTTPS phù hợp |
| **HttpOnly** | Hạn chế JavaScript đọc cookie qua giao diện thông thường |
| **SameSite** | Giảm một số tình huống gửi cookie xuyên site |
| **Path** | Xác định phạm vi path; với tiền tố **__Host-** phải là **/** |
| **Không đặt Domain** với tiền tố **__Host-** | Ràng buộc cookie vào host hiện tại theo quy tắc prefix |
| **Max-Age/Expires** | Hỗ trợ thời hạn cookie; **không thay** thời hạn session phía server |
| **CSRF protection** | Chống yêu cầu thay đổi trạng thái không mong muốn |
| **HTTPS/HSTS và chính sách nội dung** | Giảm nguy cơ lộ/chiếm phiên qua kênh và ứng dụng |

**SameSite không tự giải quyết mọi CSRF**. Nên dùng biện pháp CSRF phù hợp như token chống CSRF, kiểm tra nguồn yêu cầu, ràng buộc thao tác và chính sách endpoint. **HttpOnly cũng không loại bỏ XSS**: mã độc chạy trên origin hợp lệ có thể gửi các yêu cầu với cookie của người dùng dù không trực tiếp đọc được ID.

### Đồng bộ cookie và CSRF sau khi đổi ID

Nếu token CSRF hoặc các giá trị bảo vệ khác có liên kết với phiên cũ, chúng cần được **cấp mới hoặc cập nhật an toàn** sau khi luân chuyển. Nếu không, trình duyệt có thể gặp lỗi không mong đợi hoặc hệ thống có thể giữ liên kết bảo mật cũ theo cách không phù hợp.

Không được khắc phục lỗi CSRF sau rotation bằng cách **tạm tắt kiểm tra CSRF** cho các endpoint nhạy cảm.

## 10. Cắt quyền ID cũ phải có hiệu lực ở server

Việc gửi **cookie mới** không tự làm ID cũ mất hiệu lực. Nếu kho phiên vẫn nhận ID cũ và trả **trạng thái mới đã nâng quyền**, session fixation vẫn tồn tại.

Phải xác định **điểm cắt chuyển (cutover)**:

- ID cũ bị thu hồi hoặc bị giới hạn **không thể truy cập tài nguyên sau xác thực**.
- ID mới có dữ liệu xác thực/assurance tương ứng.
- Bằng chứng MFA/challenge không thể được tái sử dụng.
- Hệ thống phân tán không được để các node khác nhau chấp nhận hai trạng thái mâu thuẫn.
- Khi cutover lỗi, không được xuất hiện trạng thái **“cả ID cũ và mới đều có quyền nâng cao”**.

### Xử lý nhiều request chạy song song

Trong lúc người dùng xác thực, trình duyệt có thể vẫn có:

- Một tab gửi request bằng ID cũ.
- Một request nền đang đợi xử lý.
- Một thao tác MFA được gửi lặp do mạng lỗi.
- Một tab khác vẫn giữ giao diện pre-MFA.

Các yêu cầu này **không được tự thừa kế mức MFA mới** chỉ vì chúng tới sau về thời gian. Mỗi request phải được đánh giá theo **ID và trạng thái hợp lệ tại lúc kiểm tra quyền**, và hành động nhạy cảm cần **kiểm lại trước khi commit**.

Một số request cũ có thể trả **401/403 hoặc yêu cầu tải lại trang** sau rotation. Đây thường là hành vi chấp nhận được, miễn ứng dụng không tạo vòng lặp đăng nhập vô tận hoặc làm mất dữ liệu người dùng không cần thiết.

### Không xoay ID trong mỗi request

Luân chuyển trên **ranh giới bảo mật** khác với liên tục đổi ID cho mọi thao tác. Đổi quá thường xuyên có thể gây **race condition, hỏng nhiều tab và lỗi phiên** mà không mang lại lợi ích tương xứng. Cần có chính sách rõ cho **login, step-up, renewal và revocation**.

## 11. Chuyển dữ liệu phiên: giữ gì, bỏ gì?

Một phiên pre-auth đôi khi chứa dữ liệu tiện ích như ngôn ngữ, giỏ hàng hoặc thông báo điều hướng. Không nên **sao chép toàn bộ object phiên cũ** sang phiên đã xác thực nếu trong đó có trạng thái không đáng tin.

| Loại dữ liệu | Hướng xử lý khi đổi ID |
| --- | --- |
| Tùy chọn giao diện hợp lệ | Có thể chuyển bằng danh sách cho phép |
| Giỏ hàng/nháp thông thường | Chuyển khi được kiểm tra quyền và tính toàn vẹn |
| Challenge MFA cũ | **Không chuyển thành quyền hoặc challenge còn dùng** |
| Trạng thái **mfa_pending** | Thay bằng kết quả xác thực đã kiểm chứng |
| Cờ **isAdmin** do client cung cấp | **Không tin/không sao chép** |
| Dữ liệu tài khoản đã xác minh | Lấy từ nguồn tin cậy, ràng buộc vào đúng principal |
| Token CSRF liên kết phiên cũ | Cấp mới hoặc làm mới theo thiết kế |
| Pending action nhạy cảm | Giữ liên kết có kiểm tra; không tự động thực thi |
| Dữ liệu bị nghi thao túng | Loại bỏ hoặc kiểm chứng lại |

**Quyền sau MFA phải được xây từ kết quả xác minh phía server và chính sách hiện tại**, không phải từ các trường ngẫu nhiên người dùng đã có trong phiên thấp.

### Không tự gắn thao tác nhạy cảm vào đăng nhập mới

Một pending transaction có thể tồn tại trong tab trước xác thực. Sau MFA thành công, vẫn cần **xác nhận đúng nội dung và phân quyền** trước khi thực thi; không được xem việc hoàn tất đăng nhập là đồng ý ngầm với thao tác đó.

## 12. Xử lý lỗi giữa lúc luân chuyển

Có nhiều lỗi thực tế:

- MFA thành công nhưng lưu phiên mới thất bại.
- Server lưu phiên mới nhưng phản hồi Set-Cookie không tới trình duyệt.
- Một yêu cầu retry dùng lại challenge đã tiêu thụ.
- Một node ứng dụng chưa nhận trạng thái thu hồi của phiên cũ.
- Trình duyệt chặn cookie do cấu hình SameSite/Domain/Path không phù hợp.

### Chính sách xử lý nên an toàn theo mặc định

- **Không nâng quyền ID cũ để “giúp đăng nhập khỏi lỗi”.**
- Nếu không thể phát hành phiên mới nhất quán, **không cấp quyền cao**; có thể yêu cầu người dùng bắt đầu xác thực lại.
- Nếu cookie mới thất lạc, ứng dụng có thể phải đăng nhập lại. Đây là bất tiện nhưng an toàn hơn cho phép ID cũ thành phiên đã MFA.
- Khi retry, không tạo hàng loạt phiên cao quyền không quản lý; dùng trạng thái challenge và giao dịch an toàn để phân biệt hoàn tất và dùng lại trái phép.
- Không vô hiệu hóa CSRF hoặc MFA chỉ để tránh lỗi sau rotation.
- Có thông báo lỗi có ý nghĩa mà **không làm lộ session ID/challenge/secret**.

### Cân bằng tính sẵn sàng với tính an toàn

Không phải mọi hệ thống có một giao dịch database bao phủ cookie và session store. Vì vậy thiết kế cần xử lý khả năng **server đã commit nhưng client không nhận được cookie**. Cách phục hồi phải dựa trên **xác thực lại hoặc cơ chế khôi phục được kiểm chứng**, không “mở lại” quyền của ID cũ đã bị lộ.

## 13. Session cookie, access token và refresh token là các lớp khác nhau

Không phải hệ thống nào cũng dùng session store kèm cookie opaque. Một số API dùng **access token** hoặc **JWT**, đồng thời có **refresh token**.

| Loại | Đặc điểm | Khi MFA/step-up thành công |
| --- | --- | --- |
| **Opaque server-side session ID** | ID tra cứu dữ liệu ở server | Tạo ID mới; thu hồi ID cũ và chuyển assurance an toàn |
| **Access token có trạng thái** | Có thể tra cứu/introspect hoặc thu hồi | Cấp token mới với quyền/mức bảo đảm được xác minh; vô hiệu token cũ khi cần |
| **Self-contained JWT access token** | Chứa claims được ký, có thể được resource server chấp nhận độc lập | Cấp token mới; cần thiết kế riêng để token cũ **không thể sử dụng quyền mới** và xử lý thu hồi/độ trễ hiệu lực |
| **Refresh token** | Dùng để xin access token mới | Cân nhắc rotation, token family, revocation và binding theo chính sách |
| **OIDC ID token** | Chứng minh một sự kiện xác thực cho client theo giao thức | **Không phải** access token để gọi API hay cookie phiên ứng dụng |

### Điểm khó của JWT tự chứa

Nếu một access token cũ còn hạn và resource server chấp nhận nó **không cần tra trạng thái**, việc đổi token ở client **không thu hồi được token cũ ngay lập tức**. Cần lựa chọn phù hợp như:

- Thời hạn access token ngắn.
- Denylist hoặc kiểm trạng thái/session version cho tài nguyên quan trọng.
- Token introspection/kiến trúc có trạng thái.
- Thu hồi refresh token và token family.
- Phân biệt rõ **scope/assurance cũ** và **scope/assurance sau step-up** ở mỗi resource server.

**Không chỉ sửa claim trong một JWT đã phát hành**; phải tạo token mới được ký đúng và điều chỉnh chính sách chấp nhận token cũ. Trong mọi trường hợp, **token trước step-up không được tự trở thành token sau step-up**.

### Tránh đánh đồng token rotation với phishing resistance

Luân chuyển token và session ID giúp quản lý **vòng đời quyền truy cập**. Nó không biến một phương thức OTP nhập tay thành **phishing-resistant MFA**, và cũng không giải quyết hoàn toàn việc chiếm token mới sau khi được cấp.

## 14. SSO/federation: phiên của IdP khác phiên của ứng dụng

Trong đăng nhập liên kết định danh (*federation*), người dùng có thể xác thực tại **Identity Provider (IdP)** rồi truy cập nhiều ứng dụng (**Relying Parties/Service Providers**). Cần phân biệt **ít nhất hai ranh giới phiên**:

~~~mermaid
flowchart LR
    U[Trình duyệt người dùng] --> IDP[Identity Provider]
    IDP -->|Kết quả xác thực được kiểm chứng| RP1[Ứng dụng RP A]
    IDP -->|Kết quả xác thực được kiểm chứng| RP2[Ứng dụng RP B]
    RP1 --> S1[Phiên ứng dụng A]
    RP2 --> S2[Phiên ứng dụng B]
~~~

- **Phiên IdP:** quyết định khi nào người dùng cần xác thực lại tại nhà cung cấp danh tính.
- **Phiên RP/SP:** quyết định người dùng đang có quyền sử dụng ứng dụng cụ thể nào, dựa trên kết quả liên kết định danh được kiểm chứng.

**IdP đã đổi session ID không có nghĩa cookie ứng dụng RP cũng được đổi.** Khi RP nhận kết quả MFA/step-up đạt chính sách, RP vẫn phải **tự phát hành/luân chuyển ranh giới phiên của mình** nếu quyền phiên tăng.

### Ví dụ SSO

1. Người dùng vào ứng dụng quản trị **RP A** với phiên mức thường.
2. RP A yêu cầu step-up tại IdP.
3. IdP xác minh người dùng bằng phương thức phù hợp và gửi kết quả qua giao thức liên kết định danh.
4. RP A **kiểm chứng kết quả, độ mới và mức bảo đảm**.
5. RP A phát hành **session ID mới** hoặc khả năng tăng cường được ràng buộc chặt; ID ứng dụng mức thường không được nhận quyền mới.
6. RP A tiếp tục kiểm authorization và thời hạn step-up theo tài nguyên của nó.

**Đi qua trang IdP hoặc thấy màn hình MFA không phải bằng chứng server-side.** RP phải xác minh **response/token hợp lệ và đáp ứng đúng yêu cầu**.

## 15. Với OpenID Connect, kiểm độ mới và mức xác thực thế nào?

Trong **OpenID Connect (OIDC)**, RP có thể yêu cầu xác thực lại hoặc mức xác thực phù hợp thông qua những tham số/chính sách như:

- **max_age:** yêu cầu giới hạn tuổi của lần xác thực trước; khi dùng cần kiểm **auth_time** theo quy tắc OIDC.
- **prompt=login:** yêu cầu IdP thực hiện xác thực lại tương tác, không có nghĩa tự bảo đảm một phương thức MFA cụ thể.
- **acr_values:** các giá trị mức xác thực được yêu cầu, **phụ thuộc hợp đồng và cấu hình giữa RP–IdP**.
- **acr:** thông tin ngữ cảnh/mức xác thực theo ý nghĩa IdP và chính sách.
- **amr:** các phương thức xác thực được sử dụng, khi có; không tự suy ra mọi yêu cầu bảo đảm chỉ từ một chuỗi claim.
- **auth_time:** thời điểm IdP xác thực người dùng theo giao thức.

### Những kiểm tra RP không được bỏ qua

1. Kiểm **ID token** hợp lệ: chữ ký, issuer, audience, thời hạn và những quy tắc giao thức liên quan.
2. Kiểm **state/nonce** và **PKCE** theo loại luồng và vai trò tương ứng, để giảm nhầm luồng, CSRF và lạm dụng mã ủy quyền.
3. Kiểm **auth_time** thực sự đáp ứng độ mới RP yêu cầu, không chỉ tin **“đã quay lại từ trang IdP”**.
4. Kiểm **acr/amr** theo **ngữ nghĩa, cấu hình và cam kết** của IdP, không tự coi mọi giá trị là mức MFA tương đương.
5. Ánh xạ kết quả vào **assurance của phiên RP** theo chính sách server.
6. **Luân chuyển session ID của RP** khi nâng mức và thu hồi quyền sử dụng ID cũ theo thiết kế.

**acr_values là yêu cầu hoặc ưu tiên được gửi đi, không tự chứng minh IdP đã thực hiện đúng.** RP phải kiểm kết quả thực nhận và thỏa thuận mức bảo đảm. Một phiên SSO còn hoạt động ở IdP cũng không đồng nghĩa vừa có MFA đủ mới cho thao tác nhạy cảm tại RP.

### Không dùng ID token như access token

ID token phục vụ **đăng nhập/định danh client theo OIDC**; access token có audience, scope và quy tắc sử dụng khác. Cần quản lý riêng access token, refresh token và phiên nội bộ RP. Một ID token mới không tự thu hồi mọi cookie/token cũ của ứng dụng.

## 16. Với SAML, kiểm kết quả xác thực và phiên SP

Trong mô hình **SAML**, Service Provider (SP) có thể yêu cầu IdP xác thực và nhận **SAML Response/Assertion** đã được kiểm chứng.

Những kiểm soát liên quan:

- Kiểm chữ ký và **issuer** theo cấu hình tin cậy.
- Kiểm **audience, recipient/destination, thời hạn** và các điều kiện assertion.
- Kiểm **InResponseTo** hoặc ràng buộc yêu cầu khi phù hợp luồng.
- Kiểm **AuthnContext** (ví dụ AuthnContextClassRef) theo ngữ nghĩa/chính sách IdP–SP để đánh giá mức xác thực.
- Xử lý **SessionIndex/SessionNotOnOrAfter** và cơ chế logout theo thiết kế, **không đánh đồng** chúng với vòng đời cookie nội bộ SP.
- Sau khi chấp nhận kết quả đúng, **SP quản lý lại session ID riêng** theo ranh giới bảo mật mới.

**SAML assertion thành công không đồng nghĩa ứng dụng đã luân chuyển session cookie.** SP phải tự thực thi chính sách nâng mức và thu hồi ID cũ.

### Liên kết định danh cần đúng chủ thể

Nếu một response hợp lệ của tài khoản X bị ghép nhầm với session của tài khoản Y, hệ thống có thể tạo **session confusion/account switching**. RP/SP phải ràng buộc kết quả federated login với **đúng yêu cầu, đúng tài khoản và đúng phiên**, không chỉ kiểm chữ ký rồi ghi đè danh tính tùy tiện.

## 17. Logout và thu hồi phiên trong hệ sinh thái SSO

Một người dùng có thể đăng xuất khỏi ứng dụng A, trong khi phiên IdP vẫn còn, hoặc đăng xuất khỏi IdP nhưng một ứng dụng RP đã cấp phiên riêng vẫn chưa kết thúc. Điều này phụ thuộc giao thức, cấu hình và khả năng **single logout/back-channel logout** của từng hệ thống.

Vì vậy:

- Đổi session ID sau MFA của **một ứng dụng** không tự cập nhật tất cả ứng dụng khác.
- Thu hồi phiên ứng dụng **không tự thu hồi** access token do IdP/authorization server khác đã cấp, trừ khi có cơ chế phối hợp.
- Thu hồi phiên IdP **không mặc nhiên vô hiệu** mọi session RP đang sống nếu chưa có giao thức/chính sách liên kết.
- Khi có sự cố, cần xác định **toàn bộ session và token liên quan** cần thu hồi, không chỉ xóa một cookie trên trình duyệt.
- Kiểm tra hiện thực logout theo cách nó **thực sự hoạt động**, không chỉ dựa vào nút “Đăng xuất khỏi tất cả”.

**Rotation và revocation là biện pháp tại từng ranh giới tin cậy.** Federation bổ sung nhiều ranh giới, không thay thế trách nhiệm quản lý phiên của ứng dụng.

## 18. Logging và giám sát quá trình đổi phiên

Nhật ký cần chứng minh **lần nâng mức xác thực đã tạo ranh giới phiên mới**, nhưng không được biến log thành nguồn lộ session ID.

### Dữ liệu nên có

- **event_id/correlation_id** độc lập, không phải bearer session ID.
- Tài khoản và ứng dụng được bảo vệ theo quyền riêng tư.
- **Loại sự kiện:** login_completed, mfa_completed, step_up_completed, session_rotated, old_session_revoked.
- Mức/phương thức xác thực được kiểm chứng và thời điểm.
- Kết quả **rotation/revocation** cùng mã lý do không nhạy cảm.
- Session generation/version hoặc **định danh kiểm toán không dùng làm credential**, được kiểm soát truy cập.
- Trạng thái bất thường: thử dùng ID cũ sau rotation, challenge lặp, lỗi chuyển trạng thái.

### Tuyệt đối không ghi

- Session ID hoặc cookie thô.
- Access token, refresh token, ID token nguyên bản.
- Mật khẩu, OTP, seed TOTP, private key, recovery code.
- Dữ liệu xác thực bí mật trong URL, exception hoặc HTTP header.
- Toàn bộ payload SSO nếu không có lý do và biện pháp bảo vệ tương xứng.

### Tín hiệu cần theo dõi

| Tín hiệu | Ý nghĩa |
| --- | --- |
| ID cũ còn truy cập tài nguyên sau MFA | **Lỗi nghiêm trọng** về ranh giới phiên hoặc revocation |
| Nhiều phiên cao quyền xuất hiện từ một challenge | Race condition hoặc lạm dụng retry |
| Session rotation thất bại nhưng API vẫn trả thành công | Không nhất quán quyền |
| Step-up của tài khoản A dùng cho phiên B | Nhầm chủ thể/phiên |
| Mức assurance do client tự nâng | Lỗi tin dữ liệu phía client |
| IdP báo xác thực cũ nhưng RP vẫn nâng quyền | Sai kiểm độ mới/claims |
| Nhiều lần dùng ID đã revoked | Có thể do tab cũ hoặc hành vi tấn công, cần điều tra ngữ cảnh |
| Tỷ lệ lỗi cookie sau rotation tăng | Vấn đề thuộc tính cookie, CORS/redirect hoặc race |

**Không xem mọi yêu cầu cũ sau rotation là gian lận:** tab và request chạy dở có thể gây thử lại hợp lệ. Nhưng **không vì vậy mà tái cấp quyền cao cho ID cũ**.

## 19. Ma trận kiểm thử: trọng tâm là ID cũ phải hết giá trị

Kiểm thử bằng **tài khoản và môi trường được phép**. Không thử chiếm phiên của người dùng thật hoặc công khai giá trị session token.

| Test case | Kết quả bắt buộc |
| --- | --- |
| Phiên khách trước đăng nhập, sau đăng nhập hoàn chỉnh | ID mới khác ID trước xác thực |
| Mật khẩu đúng nhưng chưa MFA | Không có quyền MFA hoàn chỉnh |
| MFA thất bại | Không cấp quyền cao, không có ID MFA hợp lệ |
| MFA thành công | Phát hành ID mới có assurance phù hợp |
| ID pre-MFA được dùng sau MFA thành công | **Không truy cập được tài nguyên sau MFA** |
| ID đã revoked được gửi trong request khác | Bị từ chối/giới hạn theo chính sách |
| Đưa cookie pre-auth cố định vào trình duyệt thử | Không thể thừa hưởng phiên sau MFA của nạn nhân thử nghiệm |
| Hai lần submit cùng challenge MFA | Không tạo hai phiên quyền cao trái chính sách |
| Challenge MFA thuộc phiên A dùng ở phiên B | Từ chối |
| Step-up từ phiên thường | Quyền tăng cường chỉ dùng với ID mới hoặc cơ chế scoped được ràng buộc |
| ID cũ trước step-up gọi API quyền cao | Từ chối |
| Step-up hết hạn | Quyền cao hết hiệu lực; không dùng ID/claim cũ vượt chính sách |
| Nhiều tab còn giữ request cũ | Không nâng quyền request cũ; UX có xử lý reload phù hợp |
| Cookie mới không được client nhận | Không tự nâng quyền ID cũ để khôi phục tiện lợi |
| Phiên mới được lưu nhưng phiên cũ chưa bị thu hồi | Test FAIL; cần thiết kế cutover nhất quán |
| Cập nhật cookie nhưng token API cũ còn hạn | Token cũ không nhận quyền mới; chính sách thu hồi rõ |
| OIDC step-up trả kết quả auth_time quá cũ | RP không tăng assurance |
| OIDC/SAML response cho tài khoản khác | Không ghép nhầm danh tính/session |
| IdP có MFA nhưng RP không đổi ID khi nâng phiên | Test FAIL nếu RP đang nâng quyền cùng ID |
| ID token được đưa vào API như access token | Không được chấp nhận sai mục đích |
| CSRF token cũ sau session rotation | Không được phá chính sách CSRF; cơ chế renewal hoạt động |
| Log/trace chứa session ID hoặc bearer token thô | Test bảo mật FAIL |
| Logout/revoke sau khi nghi chiếm phiên | Các ID/token thuộc phạm vi yêu cầu không còn hiệu lực |

**Kiểm thử server-side thay vì chỉ quan sát giao diện.** Chụp hai ID dưới dạng **biến của môi trường test**, không đưa ra log, và gọi endpoint thử nghiệm để chứng minh ID cũ **bị từ chối thật**.

### Một tiêu chí kết luận quan trọng

Đừng chỉ chứng minh **SID_A khác SID_B**. Phải chứng minh thêm:

1. **SID_A không còn quyền sử dụng ranh giới mới.**
2. **SID_B chỉ được cấp sau khi xác minh đúng MFA/step-up.**
3. **SID_B có mức bảo đảm, principal và thời hạn đúng chính sách.**
4. **Không có đường fallback/token khác biến SID_A thành phiên cao quyền.**

## 20. Các tình huống phân tích thực tế

### Tình huống A — Cookie trước đăng nhập không đổi sau MFA

Trang đăng nhập cấp cookie **SID_A**. Người dùng nhập mật khẩu và mã OTP đúng, nhưng server chỉ sửa **mfa_completed=true** trên cùng ID.

**Phân tích:** nguy cơ session fixation nếu ID đã bị biết hoặc cố định từ trước. Cần phát hành ID mới, vô hiệu ID cũ và kiểm server thực sự từ chối cookie cũ.

### Tình huống B — Step-up vào trang quản trị nhưng giữ quyền trên ID cũ

Người dùng có phiên thường; sau khi xác minh thêm khóa FIDO, hệ thống gán **isAdmin=true** cho object phiên đang dùng.

**Phân tích:** đổi ID tại ranh giới nâng mức hoặc dùng scoped elevated capability được ràng buộc chặt; luôn kiểm authorization. Xác thực mạnh **không tự trao vai trò quản trị**, chỉ làm mới/nâng mức bằng chứng về người dùng.

### Tình huống C — Hai tab cùng mở

Tab A vừa hoàn tất MFA và nhận cookie mới. Tab B đã gửi một request bằng cookie cũ.

**Phân tích:** request cũ có thể thất bại hợp lệ. Server không cấp quyền MFA cho nó; client có thể tải lại hoặc gửi lại thao tác thông thường dưới ID mới sau khi kiểm CSRF và tránh thực thi lặp.

### Tình huống D — Session ID mới nhưng ID cũ vẫn tồn tại

Dịch vụ sinh **SID_B** và đưa vào trình duyệt, nhưng kho phiên vẫn chấp nhận **SID_A** với quyền sau MFA.

**Phân tích:** chỉ đổi cookie không đủ. Cần thu hồi ID cũ, kiểm nhất quán ở các node và xác minh request từ ID cũ thật sự bị giới hạn.

### Tình huống E — Access token JWT cũ vẫn còn hạn

Sau step-up, RP cấp JWT mới có claim mức bảo đảm cao. JWT cũ vẫn được một API chấp nhận.

**Phân tích:** token cũ **không được hưởng quyền cao** chỉ vì cùng user; cần kiểm claims/authorization và cân nhắc revocation/expiration thích hợp. Nếu policy yêu cầu thu hồi tức thì, JWT độc lập không tra trạng thái có thể không đáp ứng nếu thiếu lớp kiểm soát bổ sung.

### Tình huống F — IdP xác minh MFA nhưng RP vẫn nâng cùng cookie

Ứng dụng quản trị chuyển người dùng tới IdP. IdP hoàn tất MFA rồi đưa người dùng về ứng dụng, nhưng RP chỉ thay cờ phiên thành **assurance=high**.

**Phân tích:** RP phải kiểm kết quả federation và phát hành ranh giới phiên mới của chính nó. IdP không tự xử lý session fixation trong RP.

### Tình huống G — MFA thành công nhưng cookie mới thất lạc

Server thu hồi phiên cũ, lưu phiên mới và trả Set-Cookie, nhưng kết nối bị ngắt.

**Phân tích:** có thể cần người dùng xác thực lại. Không mở lại ID cũ với quyền cao để chữa lỗi; xử lý theo recovery/session renewal an toàn.

### Tình huống H — Log chẩn đoán có nguyên token

Trong quá trình điều tra lỗi rotation, nhóm vận hành bật ghi toàn bộ HTTP Cookie và Authorization header.

**Phân tích:** đây là nguy cơ lộ phiên đang hoạt động. Cần loại bearer secrets khỏi log ở nơi thu thập, giới hạn truy cập và xử lý các token bị lộ theo quy trình ứng phó.

## 21. Bài tập tự đánh giá

**Bài 1.** Vì sao một trang web phải đổi session ID khi người dùng từ trạng thái **mfa_pending** chuyển sang **mfa_completed**? So sánh session fixation và session hijacking.

**Bài 2.** Server đã gửi cookie SID_B sau MFA nhưng SID_A vẫn tra được session **mfa_completed**. Thiết kế có đạt không? Vì sao?

**Bài 3.** Hãy viết sơ đồ trạng thái cho **anonymous → password_verified → mfa_pending → fully_authenticated** và xác định thời điểm đổi ID.

**Bài 4.** Một challenge OTP của phiên A được gửi kèm ID phiên B. Server phải kiểm ràng buộc nào và trả kết quả gì?

**Bài 5.** Phiên thường được step-up để sửa thông tin bảo mật. Hãy xác định các trường **account, assurance, auth_time, purpose, expiry** cần lưu ở trạng thái mới.

**Bài 6.** Sau đổi ID, một tab cũ trả 401. Có nên tự cho phép lại ID cũ để tránh người dùng khó chịu không? Đề xuất cách xử lý nhiều tab.

**Bài 7.** Giải thích vì sao thuộc tính **HttpOnly** không đủ chống mọi XSS, và vì sao **SameSite** không thay thế CSRF protection.

**Bài 8.** Một ứng dụng dùng JWT tự chứa, access token cũ còn hạn 30 phút. Những giới hạn nào cản trở thu hồi ngay lập tức? Hãy đề xuất lớp giải pháp.

**Bài 9.** Ứng dụng dùng OIDC: IdP cho biết **auth_time** cũ hơn mức RP yêu cầu. RP có được tăng assurance chỉ vì đã nhận ID token hợp lệ không?

**Bài 10.** Phân biệt **phiên IdP**, **phiên RP** và **SAML/OIDC assertion/token**. Cơ quan nào chịu trách nhiệm đổi session cookie của ứng dụng khi nó nâng mức quyền?

**Bài 11.** Một lớp debug log đầy đủ request header sau MFA. Nó có thể vô hiệu hóa lợi ích rotation theo cách nào và cần khắc phục ở đâu?

**Bài 12.** Thiết kế ma trận kiểm thử có **ID trước MFA, ID sau MFA, ID trước step-up, ID sau step-up**. Nêu những API mà ID cũ không bao giờ được phép truy cập sau khi quyền tăng.

### Định hướng đáp án

- Session fixation là **lạm dụng một ID đã biết từ trước khi chủ tài khoản xác thực**. Đổi ID tại ranh giới bảo mật làm ID đó không còn được hưởng quyền mới.
- **Đổi cookie mà không vô hiệu ID cũ phía server** là chưa đủ.
- Trạng thái MFA/assurance phải do **server kiểm chứng**; không nhận cờ client tự gửi.
- Luân chuyển session khi step-up cần xét **thời hạn, phạm vi, tài khoản và các yêu cầu đồng thời**.
- Trong federation, **RP tự quản lý phiên RP** dù IdP đã xác thực mạnh.
- JWT hoặc access token cũ chỉ mất quyền theo **thời hạn, trạng thái thu hồi và chính sách resource server**, không tự vì cookie RP mới được phát hành.

## 22. Checklist kiểm tra luân chuyển phiên khi MFA/step-up

- [ ] Session ID trước xác thực, sau xác thực và sau step-up được quản lý theo **ranh giới quyền** rõ ràng.
- [ ] Không giữ nguyên ID pre-auth khi nó trở thành phiên đã xác thực đầy đủ.
- [ ] Khi MFA hoàn tất, server **phát hành ID mới ngẫu nhiên, độc lập**, đủ entropy.
- [ ] ID trước MFA bị **thu hồi hoặc tuyệt đối không được dùng quyền sau MFA**.
- [ ] Khi nâng mức xác thực của chính phiên, ID được đổi hoặc dùng scoped capability an toàn không làm ID cũ hưởng quyền.
- [ ] MFA challenge được gắn đúng tài khoản, phiên, mục đích và chỉ được sử dụng hợp lệ một lần.
- [ ] Trạng thái assurance/phương thức/auth_time được kiểm và lưu **phía server**.
- [ ] Không chấp nhận **mfa=true** hoặc **isAdmin=true** từ client như bằng chứng.
- [ ] Chuyển trạng thái phiên nhất quán; không tồn tại hai ID cùng quyền cao ngoài chính sách.
- [ ] Request chạy dở, nhiều tab và retries không làm ID cũ được nâng quyền.
- [ ] Session cookie được bảo vệ bằng HTTPS/Secure/HttpOnly/SameSite và cấu hình phạm vi phù hợp.
- [ ] Token CSRF được làm mới hoặc chuyển đổi an toàn; không tắt CSRF sau rotation.
- [ ] Không đặt session ID trong URL, query string, local log, ticket hay analytics.
- [ ] Không tự động sao chép cờ quyền hoặc dữ liệu pre-auth không đáng tin sang phiên mới.
- [ ] Có hạn sử dụng, inactivity timeout và **độ mới của step-up** theo policy.
- [ ] Có khả năng hạ cấp hoặc thu hồi quyền cao khi step-up hết hiệu lực.
- [ ] Nếu dùng access/refresh tokens hoặc JWT, xác định rõ vòng đời và khả năng thu hồi token cũ.
- [ ] Nếu dùng OIDC/SAML, RP/SP kiểm response/claims và **luân chuyển phiên ứng dụng của chính mình**.
- [ ] Có xử lý lỗi Set-Cookie, session store, cache phân tán và nhiều node an toàn.
- [ ] Kiểm thử **ID cũ thực sự bị từ chối**, không chỉ kiểm hai ID khác nhau.
- [ ] Log sự kiện rotation/revocation đủ điều tra nhưng không lưu bearer tokens thô.
- [ ] Không xem rotation là biện pháp thay thế MFA chống phishing, XSS protection, quản lý token hoặc authorization.

## 23. Tổng kết

**Khi hoàn thành MFA hoặc nâng mức xác thực, ranh giới tin cậy của phiên thay đổi.** Nếu vẫn dùng một session ID được phát hành trước ranh giới đó, ứng dụng có thể để ID đã bị kẻ tấn công biết từ trước **thừa hưởng quyền sau xác thực**. Luân chuyển định danh phiên là biện pháp quan trọng để ngăn **session fixation**.

Một thiết kế đạt yêu cầu phải thực hiện **cả hai việc**:

1. **Phát hành một ID mới độc lập**, lưu mức bảo đảm đã xác minh đúng tài khoản và phiên.
2. **Vô hiệu hoặc loại bỏ quyền của ID cũ** theo cách server thật sự cưỡng chế, kể cả trong các yêu cầu chạy đồng thời.

Ở hệ thống nhiều bước, bước **chờ MFA** không bao giờ được xem là hoàn tất đăng nhập. Ở luồng **step-up**, quyền tăng cường phải có phạm vi và thời hạn. Trong **SSO/federation**, xác thực mạnh của IdP không tự xoay cookie ở RP; mỗi ứng dụng phải quản lý ranh giới phiên của mình.

**Thông điệp cần nhớ:** *Đổi session ID không chỉ là đổi giá trị cookie. Đó là một cuộc chuyển giao quyền được xác minh, có điểm cắt rõ ràng: ID cũ không còn mở được cửa của mức xác thực mới.*

### Tài liệu định hướng đọc thêm

- **OWASP Session Management Cheat Sheet:** quản lý session ID, chống session fixation, renewal và thuộc tính cookie.
- **OWASP Authentication Cheat Sheet:** reauthentication, MFA và xử lý sự kiện có rủi ro.
- **NIST Digital Identity Guidelines (SP 800-63B):** authentication assurance, session management, thời hạn và tái xác thực.
- **OpenID Connect Core:** ID token, auth_time, acr/amr, max_age, prompt và xác minh kết quả xác thực.
- **OASIS SAML 2.0:** Assertion, AuthnContext, SessionIndex và liên kết phiên ứng dụng.

Khi triển khai vào hệ thống thật, cần đối chiếu **phiên bản tiêu chuẩn hiện hành, kiến trúc session/token cụ thể và yêu cầu bảo đảm của tổ chức**. Bài học cung cấp nguyên tắc và kiểm thử tham khảo, không phải một cấu hình có thể áp dụng nguyên vẹn cho mọi dịch vụ.
