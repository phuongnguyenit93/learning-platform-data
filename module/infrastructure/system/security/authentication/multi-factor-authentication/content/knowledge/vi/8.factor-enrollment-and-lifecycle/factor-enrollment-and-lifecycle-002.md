# Ràng buộc đăng ký yếu tố với tài khoản và phiên hợp lệ

Một người dùng đã đăng nhập muốn thêm passkey, khóa bảo mật, ứng dụng tạo mã hoặc số điện thoại nhận mã vào tài khoản. Nếu hệ thống chỉ hỏi “phương tiện mới có tạo được mã hợp lệ không?”, nó mới kiểm tra **phương tiện** chứ chưa chứng minh **ai được quyền đăng ký phương tiện ấy cho tài khoản nào**.

Đây là điểm then chốt của vòng đời MFA: **đăng ký yếu tố (factor enrollment)** không chỉ là tạo một bí mật hay ghi nhận một thiết bị. Đó là một quyết định cấp quyền đăng nhập trong tương lai. Nếu kẻ tấn công gắn được phương tiện của mình vào tài khoản nạn nhân, các lần đăng nhập sau có thể đi qua giao thức xác thực đúng kỹ thuật nhưng vẫn là chiếm tài khoản.

Bài học thuộc chương **Đăng ký và vòng đời yếu tố** của học phần xác thực đa yếu tố (Multi-Factor Authentication, MFA). Nội dung tập trung vào cách ràng buộc một yêu cầu đăng ký với **đúng danh tính tài khoản, đúng phiên hợp lệ, đúng thao tác được cho phép và đúng phương tiện được kiểm chứng**. Đây là những nguyên tắc bảo mật tổng quát, không phụ thuộc ngôn ngữ lập trình hoặc nền tảng cụ thể.

**Mục tiêu học tập:**

- Hiểu sự khác nhau giữa xác thực tài khoản, chứng minh quyền kiểm soát phương tiện mới và cấp quyền sử dụng phương tiện đó.
- Xác định yêu cầu tối thiểu của phiên được phép thêm, đổi hoặc xóa yếu tố.
- Thiết kế một challenge đăng ký được ràng buộc với tài khoản, phiên, mục đích và thời hạn.
- Phân tích các lỗi gắn nhầm yếu tố, giả mạo yêu cầu, chiếm phiên, phát lại và cạnh tranh đồng thời.
- So sánh cách xác minh phương tiện mới đối với WebAuthn/passkey, TOTP và số điện thoại.
- Kiểm tra quy trình đăng ký, cảnh báo, audit, thu hồi và khôi phục thông qua tình huống thực hành.

## 1. Đăng ký yếu tố là thao tác nhạy cảm

Hãy xét hai hoạt động:

1. Người dùng truy cập một tài liệu bằng phiên đã đăng nhập.
2. Người dùng thêm một phương tiện mới có thể dùng để đăng nhập vào tài khoản đó trong tương lai.

Hoạt động thứ hai thường có **tác động kéo dài** hơn. Nó thay đổi tập hợp phương tiện mà hệ thống tin tưởng. Vì vậy, phiên đủ quyền xem tài liệu **không nhất thiết** đủ điều kiện để quản lý authenticator.

| Hành động | Tác động | Câu hỏi bảo mật chính |
| --- | --- | --- |
| Đọc dữ liệu theo quyền hiện có | Truy cập một tài nguyên | Phiên và quyền truy cập hợp lệ không? |
| Thêm yếu tố MFA | Cấp một đường xác thực mới | Chủ tài khoản có thực sự cho phép gắn phương tiện này không? |
| Thay yếu tố MFA | Cấp đường mới, có thể thu hồi đường cũ | Có duy trì quyền cho chủ thật và không cho kẻ khác chiếm không? |
| Xóa yếu tố | Giảm hoặc thay đổi lớp bảo vệ tài khoản | Có cho phép xóa mà không xác thực đủ mạnh không? |
| Đặt lại MFA khi mất toàn bộ yếu tố | Cấp lại khả năng truy cập qua ngoại lệ | Ai đủ quyền phê duyệt recovery và dựa trên bằng chứng gì? |

**Nguyên tắc:** đăng ký phương tiện thành công chỉ khi hệ thống chứng minh được **quyền yêu cầu đăng ký** và **quyền kiểm soát phương tiện mới**. Hai việc này là hai điều kiện khác nhau.

## 2. Năm đối tượng phải được phân biệt

Một luồng đăng ký có thể liên quan tới năm đối tượng:

| Đối tượng | Chức năng | Sai lầm thường gặp |
| --- | --- | --- |
| **Account (tài khoản)** | Danh tính mà yếu tố sẽ được gắn vào | Tin `account_id` do client tự gửi mà không kiểm tra quyền |
| **Authenticated session (phiên đăng nhập)** | Chứng minh chủ thể hiện đang có trạng thái xác thực hợp lệ | Coi mọi phiên còn cookie đều đủ điều kiện quản lý MFA |
| **Enrollment request/challenge** | Thể hiện một ý định đăng ký cụ thể, có hạn và trạng thái | Dùng một challenge chung cho nhiều tài khoản/phiên |
| **New authenticator (phương tiện mới)** | Tạo bằng chứng cho việc đăng ký/sử dụng về sau | Đánh dấu ACTIVE trước khi kiểm chứng người dùng kiểm soát nó |
| **Enrollment policy (chính sách)** | Quy định điều kiện cho hành động thêm/thay/xóa | Chỉ kiểm tra ở giao diện mà không thực thi phía dịch vụ |

Đặt câu hỏi theo đúng thứ tự:

- **Ai?** Tài khoản hoặc chủ thể nào đang được xác thực?
- **Trong phiên nào?** Phiên đó còn hiệu lực, được tạo khi nào và đạt mức bảo đảm nào?
- **Đang làm gì?** Đăng ký lần đầu, thêm yếu tố, thay yếu tố hay khôi phục?
- **Đăng ký cái gì?** Credential/secret/kênh mới có thuộc quyền kiểm soát của người đăng ký không?
- **Ai quyết định?** Thành phần dịch vụ nào xác minh và lưu sự liên kết đó?

Không lấy một mã người dùng hoặc email làm bằng chứng để nhảy qua các câu hỏi còn lại.

## 3. “Ràng buộc” nghĩa là những điều kiện nào?

Một luồng đăng ký được ràng buộc tốt cần đồng thời bảo đảm:

1. **Account binding:** phương tiện chỉ được gắn với tài khoản mà chủ thể đã được phép quản lý.
2. **Session binding:** challenge đăng ký được tạo và hoàn tất trong một ngữ cảnh phiên đã xác thực, hợp lệ theo chính sách.
3. **Purpose binding:** bằng chứng dùng cho thao tác đăng ký yếu tố không tự được dùng cho đăng nhập, đặt lại mật khẩu hoặc phê duyệt giao dịch khác.
4. **Authenticator binding:** dịch vụ kiểm chứng phương tiện cụ thể được đăng ký thực sự đáp ứng yêu cầu của loại authenticator đó.
5. **Lifecycle binding:** trạng thái từ chờ xác minh đến hoạt động, thu hồi và audit phải nhất quán, không để đường vòng kích hoạt yếu tố chưa được kiểm chứng.

```mermaid
flowchart TD
    A["Phiên đã xác thực"] --> B{"Phiên còn hợp lệ và đủ mức bảo đảm?"}
    B -- "Không" --> X["Yêu cầu xác thực lại / từ chối"]
    B -- "Có" --> C["Tạo enrollment challenge"]
    C --> D["Gắn account + session + purpose + expiry"]
    D --> E["Yêu cầu bằng chứng từ phương tiện mới"]
    E --> F{"Kiểm chứng đúng challenge và phương tiện?"}
    F -- "Không" --> Y["Từ chối / giữ trạng thái chưa kích hoạt"]
    F -- "Có" --> G["Kiểm tra lại phiên, chính sách, trạng thái"]
    G --> H["Kích hoạt credential bằng cập nhật nguyên tử"]
    H --> I["Thông báo và ghi audit"]
```

Sơ đồ là **mô hình logic**. Tùy phương thức, challenge mật mã có thể khác OTP gửi tới kênh mới. Điểm chung là kết quả phải gắn với **ngữ cảnh đăng ký đã được dịch vụ kiểm chứng**, không phải chỉ với dữ liệu mà client tự khai.

## 4. Hai tình huống không được nhập làm một

### 4.1. Đăng ký yếu tố đầu tiên

Khi người dùng chưa có bất kỳ authenticator nào để xác thực lại, hệ thống phải dựa vào **quy trình khởi tạo tài khoản** đã được bảo vệ: tài khoản được tạo bởi ai, chủ thể được xác minh ra sao, kênh mời/khởi tạo có đáng tin không, token khởi tạo có được ràng buộc và dùng một lần không.

Ví dụ tổ chức vừa cấp tài khoản cho nhân viên mới:

1. Tổ chức tạo một tài khoản nội bộ.
2. Nhân viên hoàn tất quy trình nhận tài khoản/kiểm tra danh tính theo chính sách.
3. Dịch vụ cấp một **ngữ cảnh kích hoạt được giới hạn** cho đúng tài khoản.
4. Nhân viên đăng ký authenticator đầu tiên và chứng minh kiểm soát nó.
5. Dịch vụ kích hoạt credential rồi kết thúc quyền kích hoạt ban đầu.

**Không được coi username, mã nhân viên hoặc ngày sinh là bí mật đủ để đăng ký MFA lần đầu.** Kẻ tấn công biết các thông tin ấy có thể tranh quyền đăng ký phương tiện trước chủ thật.

### 4.2. Thêm yếu tố vào tài khoản đã dùng

Khi tài khoản đã có một phương tiện tin cậy, thao tác thêm yếu tố mới thường phải được **xác thực lại (reauthentication/step-up)** bằng phương tiện đã được chấp nhận trước đó, theo mức rủi ro.

Ví dụ người dùng đã có khóa bảo mật FIDO2 và muốn thêm một passkey khác. Một phiên web đăng nhập từ nhiều giờ trước có thể đủ để đọc trang cá nhân, nhưng **chưa đủ để thêm credential** nếu chính sách yêu cầu xác thực gần đây.

Không thể lấy cơ chế đăng ký ban đầu hoặc mã mời cũ ra làm đường thêm yếu tố không giới hạn trong tương lai.

### 4.3. Trường hợp mất tất cả phương tiện

Khi không còn khả năng sử dụng yếu tố hiện có, không thể đơn giản yêu cầu người dùng xác thực lại bằng chính yếu tố đã mất. Đây là **account recovery** riêng, cần bằng chứng và thủ tục tương xứng mức rủi ro.

Một luồng “khôi phục” cho phép chỉ nhập email hoặc thông tin cá nhân dễ biết rồi đăng ký một yếu tố mới có thể biến recovery thành **đường yếu nhất của toàn hệ thống MFA**.

## 5. Phiên “hợp lệ” gồm những thuộc tính gì?

Một cookie/session token tồn tại không tự động đủ điều kiện để đăng ký authenticator. Cần đánh giá tối thiểu:

| Điều kiện | Câu hỏi kiểm chứng |
| --- | --- |
| **Đã xác thực** | Phiên có thực sự thuộc chủ thể đã hoàn tất cơ chế xác thực được chấp nhận không? |
| **Còn hiệu lực** | Có hết hạn, bị đăng xuất, bị thu hồi hoặc khóa bởi chính sách không? |
| **Đúng tài khoản** | Phiên đại diện cho tài khoản nào? Có khác tài khoản đang định thêm yếu tố không? |
| **Độ mới xác thực** | Việc xác thực lần gần nhất cách đây bao lâu? |
| **Mức bảo đảm** | Phương thức vừa dùng có đáp ứng yêu cầu cho thao tác quản lý yếu tố không? |
| **Trạng thái rủi ro** | Có sự kiện bất thường, mất thiết bị, thay credential hoặc nghi chiếm tài khoản không? |
| **Quyền thực hiện** | Người này có quyền tự quản lý yếu tố hay phải đi theo quy trình được ủy quyền? |

Một phiên có thể hợp lệ cho **đọc dữ liệu** nhưng **không đạt chính sách thao tác nhạy cảm**. Khi đó hành động phù hợp là yêu cầu step-up, không mặc định xóa phiên của người dùng hoặc coi tài khoản gian lận.

### Khi nào nên yêu cầu xác thực lại?

Những tín hiệu thường gặp:

- Phiên được tạo từ lâu, không có bằng chứng xác thực đủ mới.
- Người dùng vừa đổi mật khẩu hoặc khôi phục tài khoản.
- Thiết bị hoặc môi trường truy cập có dấu hiệu bất thường.
- Sắp thêm một phương tiện có thể đăng nhập không cần yếu tố hiện tại.
- Người dùng yêu cầu xóa **phương tiện mạnh cuối cùng**.
- Tài khoản có quyền đặc biệt hoặc đang thực hiện thao tác tài chính nhạy cảm.

**Không có một ngưỡng “5 phút” hay “15 phút” phù hợp mọi hệ thống.** Ngưỡng và phương thức step-up cần được lựa chọn theo rủi ro và mức bảo đảm mong muốn.

## 6. Xác thực lại phải thật sự độc lập với phương tiện mới

Ví dụ người dùng khai một số điện thoại mới để nhận OTP:

- Gửi mã đến số **mới** giúp kiểm chứng người yêu cầu **nhận được mã trên số mới**.
- Nó **không chứng minh** người yêu cầu được quyền gắn số đó vào tài khoản hiện có.

Nếu dịch vụ chỉ gửi OTP đến số mới rồi coi mã đúng là đủ để thay số recovery, đối thủ có thể gắn số của mình vào tài khoản có phiên bị chiếm.

Cần tách hai bước:

1. **Quyền thay đổi tài khoản:** xác thực lại/chứng minh quyền quản lý bằng nguồn đã được tin trước.
2. **Quyền kiểm soát kênh mới:** xác minh số hoặc authenticator mới qua cơ chế tương ứng.

Tương tự, quét một QR TOTP mới và nhập mã đúng chứng minh có người đang giữ secret mới. **Nó không tự chứng minh người đó là chủ tài khoản** nếu bước tạo QR đã được cấp cho sai người.

### Step-up cũng có giới hạn

Yêu cầu một OTP bổ sung có thể không chặn được đối thủ nếu chính họ đã chiếm cả mật khẩu, OTP hoặc thiết bị. Các chính sách cho tài khoản có rủi ro cao nên cân nhắc phương thức **chống phishing** và bảo vệ thiết bị/phiên, cùng giám sát và thông báo.

Điểm mấu chốt là **mức bảo đảm của bước thêm phương tiện không được thấp hơn mức mà tài khoản cần duy trì một cách không kiểm soát**.

## 7. Thiết kế một enrollment challenge có ngữ cảnh bất biến

Mỗi yêu cầu đăng ký nên có một định danh/challenge đủ khó đoán và được sinh bằng nguồn ngẫu nhiên mật mã phù hợp. Dịch vụ quản lý **trạng thái phía server**, không chỉ gửi thông tin xuống giao diện.

Ví dụ bản ghi logic:

```yaml
# Minh họa dữ liệu nội bộ, không phải schema chuẩn của sản phẩm.
enrollment_ref: "enr-example-2048"
account_ref: "acct-042"
session_ref: "sess-017"
purpose: "ADD_AUTHENTICATOR"
factor_type: "webauthn"
status: "PENDING"
created_at: "2026-01-01T10:00:00Z"
expires_at: "2026-01-01T10:05:00Z"
reauthentication_satisfied: true
proof_verified: false
```

Các tham chiếu trong ví dụ **chỉ để mô tả quan hệ**. Trong hệ thống thật, challenge bí mật/ngẫu nhiên phải được tạo an toàn; `enrollment_ref` công khai không nên bị coi là đủ để hoàn tất đăng ký.

Một yêu cầu đăng ký cần được kiểm chứng cùng lúc với:

- **account_ref:** do dịch vụ xác định từ ngữ cảnh xác thực đáng tin, không mặc định theo trường người dùng gửi.
- **session_ref:** liên kết với phiên hợp lệ hoặc bằng chứng reauthentication cụ thể.
- **purpose:** chỉ dùng cho hành động thêm yếu tố được cấp phép; không tái sử dụng cho hành động khác.
- **factor_type:** loại authenticator dự định đăng ký để chọn giao thức kiểm chứng đúng.
- **created_at/expires_at:** giới hạn thời gian, không phụ thuộc đồng hồ trên trình duyệt.
- **status:** trạng thái chưa dùng, đã hoàn tất, hủy hoặc hết hạn.
- **policy context:** mức xác thực và quyền đã được dịch vụ xác minh.
- **proof state:** phương tiện mới đã chứng minh kiểm soát đúng cách chưa.

Nếu giao diện cho phép chuyển từ tài khoản A sang B giữa lúc đăng ký, dịch vụ phải **hủy hoặc xác minh lại** ngữ cảnh; không đem một challenge của A hoàn tất cho B.

### Không chỉ dựa vào việc có token chống CSRF

Token chống giả mạo yêu cầu chéo (CSRF) có giá trị quan trọng, nhưng **không thay thế account/session binding, xác thực lại hoặc proof-of-possession**. Một yêu cầu có CSRF token hợp lệ vẫn có thể bị lạm dụng nếu phiên đã bị chiếm hoặc backend tin `account_id` tùy ý.

Ngược lại, challenge mật mã đúng cũng không tự giải quyết mọi rủi ro CSRF nếu giao diện cho phép bắt đầu/sửa trạng thái tài khoản qua yêu cầu ngoài ý muốn. Hai lớp kiểm soát cần phối hợp.

## 8. Quy trình đăng ký an toàn từng bước

Có thể chia thành **khởi tạo → kiểm chứng → kích hoạt**, không đánh dấu yếu tố hoạt động ngay khi người dùng bấm “Thêm”.

```mermaid
sequenceDiagram
    participant U as Chủ tài khoản
    participant C as Trình duyệt / ứng dụng
    participant S as Dịch vụ tài khoản
    participant A as Authenticator mới
    U->>C: Chọn thêm phương tiện
    C->>S: Yêu cầu bắt đầu đăng ký
    S->>S: Kiểm phiên, account, quyền và độ mới
    alt Cần reauthentication
        S-->>C: Yêu cầu xác thực lại
        U->>C: Hoàn tất bằng phương tiện đang được tin
        C->>S: Bằng chứng xác thực lại
        S->>S: Kiểm chứng và cập nhật ngữ cảnh
    end
    S->>S: Tạo challenge gắn account/session/purpose
    S-->>C: Thông số đăng ký cho đúng ngữ cảnh
    C->>A: Yêu cầu tạo bằng chứng trên phương tiện mới
    A-->>C: Bằng chứng đăng ký
    C->>S: Hoàn tất đăng ký cho challenge
    S->>S: Kiểm bằng chứng + chính sách + trạng thái
    S->>S: Kích hoạt credential nguyên tử
    S-->>C: Xác nhận thành công
    S-->>U: Thông báo qua kênh tin cậy đã đăng ký
```

### Bước 1 — Bắt đầu trong phiên đáng tin

Dịch vụ xác định tài khoản từ **phiên đã được xác thực**. Nếu ứng dụng hỗ trợ chuyển tài khoản, mỗi yêu cầu phải chỉ rõ ngữ cảnh hiện tại một cách được server xác minh.

Nếu nhân viên hỗ trợ được phép đăng ký thay cho người khác, đó là **quy trình quản trị được ủy quyền** với quyền, phê duyệt và audit riêng; không được trộn với thao tác “người dùng tự thêm yếu tố”.

### Bước 2 — Thực hiện step-up nếu chính sách yêu cầu

Kiểm tra thời điểm và độ mạnh của lần xác thực gần nhất; nếu chưa đủ thì yêu cầu xác thực lại bằng phương thức được tin trước, không tự nâng độ bảo đảm chỉ vì người dùng có session.

### Bước 3 — Tạo yêu cầu có hạn

Dịch vụ phát một challenge mới, không thể đoán, có thời hạn và liên kết với tài khoản/phiên/mục đích. Khi hủy phiên, đổi tài khoản hoặc hết hạn thì yêu cầu phải mất hiệu lực.

### Bước 4 — Chứng minh quyền kiểm soát phương tiện mới

Đây là bước riêng theo từng loại: chữ ký/attestation-registration data ở WebAuthn, mã TOTP sinh từ secret mới, hoặc mã xác nhận gửi tới số điện thoại được khai.

### Bước 5 — Kiểm chứng và ghi trạng thái

Dịch vụ kiểm **lại** phiên, challenge, quyền, trạng thái tài khoản và bằng chứng; chỉ sau đó mới chuyển phương tiện sang `ACTIVE`.

### Bước 6 — Cảnh báo và quản lý vòng đời

Ghi sự kiện audit, thông báo trên kênh đã tin trước và cung cấp khả năng xem/thu hồi phương tiện. Nếu phát hiện đăng ký trái phép, cần đánh giá cả các phiên hiện có.

## 9. Cơ chế kiểm chứng theo từng loại phương tiện

Không có một bước “kiểm tra OTP” chung cho mọi authenticator. Mỗi loại cần giao thức và bằng chứng tương ứng.

### 9.1. WebAuthn / passkey / khóa bảo mật

Trong đăng ký WebAuthn, dịch vụ tạo các tùy chọn đăng ký cho **đúng relying party (RP) và tài khoản**. Authenticator tạo credential mới và trả dữ liệu đăng ký; dịch vụ kiểm tra các thuộc tính theo yêu cầu của giao thức và chính sách.

Những kiểm tra quan trọng có thể bao gồm:

- `clientDataJSON.type` là hành động đăng ký thích hợp (ví dụ `webauthn.create`).
- Challenge phản hồi trùng challenge do dịch vụ phát hành cho **ngữ cảnh đang chờ**.
- Origin và RP ID phù hợp cấu hình relying party; giá trị hash/thuộc tính liên quan được kiểm tra đúng.
- Dữ liệu authenticator/credential và khóa công khai hợp lệ, thuật toán được chấp nhận.
- User presence/user verification đáp ứng chính sách **khi được yêu cầu**.
- Attestation/metadata được xử lý theo chính sách, **không mặc định bắt buộc hoặc chứng minh thiết bị thuộc doanh nghiệp**.
- Credential ID không bị gắn nhầm, trùng lặp ngoài chính sách hoặc thuộc một tài khoản khác mà không có quy trình được thiết kế rõ.

**Lưu ý:** tham số `user.id` và tên hiển thị được cung cấp trong tùy chọn đăng ký không thể tự mình là bằng chứng về quyền quản lý tài khoản. **Tài khoản được gắn credential phải do server quyết định từ enrollment context hợp lệ**.

Một thông điệp WebAuthn hợp lệ về chữ ký/giao thức chưa chắc chứng minh chủ tài khoản đã **cố ý** thêm phương tiện trong trường hợp phiên bị chiếm. Vì vậy WebAuthn registration vẫn cần xác thực lại và quản trị vòng đời.

### 9.2. Ứng dụng TOTP

Thông thường dịch vụ sinh một secret mới và cung cấp cho authenticator qua quá trình cấp phát được bảo vệ (có thể ở dạng QR). Sau khi người dùng nhập mã hợp lệ từ ứng dụng:

1. Dịch vụ xác minh mã bằng **secret đang chờ**.
2. Đối chiếu challenge và phiên, không dùng secret đang chờ của tài khoản khác.
3. Bảo đảm lần xác nhận chỉ có hiệu lực cho yêu cầu chưa hết hạn.
4. Chuyển credential từ `PENDING` sang `ACTIVE`; không kích hoạt từ lúc mới tạo QR.
5. Không cho dùng lại cùng bằng chứng theo chính sách một lần, đồng thời giới hạn thử.
6. Xóa/thu hồi secret chưa hoàn tất khi hết hạn hoặc bị hủy.

**QR TOTP chứa bí mật cấp phát**, không phải một hình ảnh hướng dẫn vô hại. Không lưu ảnh QR/secret trong log, ticket hỗ trợ hoặc telemetry, và không gắn cùng secret cho mọi người dùng.

### 9.3. Số điện thoại nhận mã

Người dùng khai một số mới; dịch vụ gửi mã đến số ấy. Khi mã đúng, dịch vụ có bằng chứng rằng người đăng ký **nhận được thông điệp qua số được khai tại thời điểm kiểm tra**, trong giới hạn của kênh.

Nó **không chứng minh**:

- Chủ tài khoản hiện tại là người đã yêu cầu thêm số.
- Số không bị SIM swap hoặc chuyển tiếp.
- Người nhận tin có danh tính pháp lý như chủ tài khoản.
- SMS đã trở thành phương thức chống phishing.

Vì thế phải kiểm tra quyền quản lý tài khoản **trước và độc lập với** xác nhận số mới. Cần giới hạn thời hạn, lượt thử, gửi lại và bảo vệ thao tác đổi số phục hồi.

### 9.4. Phương thức push

Đăng ký ứng dụng push thường phải tạo **liên kết giữa tài khoản và một ứng dụng/thiết bị cụ thể**, sử dụng credential hoặc cơ chế phản hồi được bảo vệ. Chỉ biết push token hoặc nhận được một thông báo không nhất thiết là bằng chứng đủ mạnh về quyền kiểm soát thiết bị.

Cần xác minh **phương tiện phản hồi chính là phương tiện đang được đăng ký**, bảo vệ luồng ghép cặp, chống phát lại và kiểm soát rủi ro khi có thiết bị bị mất.

## 10. Trạng thái của quá trình đăng ký và credential

Nên tách **trạng thái một yêu cầu đăng ký** khỏi **trạng thái một credential**.

### Trạng thái yêu cầu đăng ký

| Trạng thái | Ý nghĩa | Có thể dùng để đăng nhập không? |
| --- | --- | --- |
| `PENDING` | Đã bắt đầu, chờ bằng chứng | Chưa |
| `PROOF_VERIFIED` | Bằng chứng từ phương tiện mới đạt, chưa hoàn tất mọi điều kiện | Chưa |
| `COMPLETED` | Đã kiểm tra chính sách và hoàn tất liên kết | Chỉ nếu credential đã ACTIVE |
| `EXPIRED` | Quá thời hạn | Không |
| `CANCELLED` | Người dùng/dịch vụ hủy | Không |
| `REJECTED` | Không đáp ứng điều kiện | Không |

### Trạng thái credential

| Trạng thái | Ý nghĩa |
| --- | --- |
| `PENDING` | Chưa được phép dùng như authenticator đăng nhập |
| `ACTIVE` | Được dịch vụ chấp nhận theo chính sách hiện hành |
| `SUSPENDED` | Bị tạm dừng khi cần xác minh hoặc điều tra |
| `REVOKED` | Không còn được verifier chấp nhận |
| `REPLACED` | Đã được thay thế theo quy trình, không tự vẫn còn quyền |

Việc tách hai tập trạng thái tránh sai lầm “đã nhận phản hồi đăng ký = authenticator đang hoạt động”. Một yêu cầu có thể xác minh được phương tiện nhưng **thất bại khi tái kiểm tra phiên hoặc quyền**; trong trường hợp đó không được kích hoạt credential.

### Vì sao cần cập nhật nguyên tử?

Hai yêu cầu hoàn tất đồng thời có thể cùng dùng một challenge, hoặc một request thu hồi chạy đúng lúc request kích hoạt. Hệ thống cần bảo đảm:

- Challenge chỉ được hoàn tất **một lần**.
- Credential không bị gắn với hai tài khoản ngoài mô hình hỗ trợ rõ ràng.
- Hành động thu hồi/khóa không bị một request đăng ký cũ vô tình ghi đè.
- Giao diện chỉ báo thành công sau khi trạng thái quan trọng đã được lưu chắc chắn.

Các kiểm soát này thường đòi hỏi transaction, compare-and-swap hoặc điều kiện cập nhật dữ liệu tương đương ở phía dịch vụ, chứ không chỉ thêm một cờ frontend.

## 11. Một chính sách minh họa có thể đọc và kiểm tra

Ví dụ mô hình chính sách cho **tự thêm yếu tố vào tài khoản đã tồn tại**:

```yaml
# Dữ liệu minh họa; KHÔNG phải cú pháp cấu hình chuẩn của nhà cung cấp.
operation: add_authenticator
requester:
  authenticated_session_required: true
  account_must_match_session: true
  recent_reauthentication_required: true
  accepted_assurance: "per-account-risk-policy"
enrollment:
  challenge_bound_to:
    - account
    - session
    - operation
    - factor_type
  challenge_lifetime_seconds: 300
  proof_of_new_authenticator_required: true
  single_use_completion: true
  atomic_activation: true
controls:
  verify_session_again_at_completion: true
  throttle_start_and_verify_attempts: true
  invalidate_on_logout_or_account_switch: true
  notify_preexisting_trusted_channel: true
  audit_enrollment_outcome: true
```

**`challenge_lifetime_seconds: 300` chỉ là ví dụ thiết kế**, không phải mức TTL bắt buộc theo chuẩn cho mọi authenticator. Hệ thống thực tế cần chọn hạn và phương thức reauthentication theo rủi ro, giao thức, khả năng tiếp cận và chính sách nội bộ.

Bảng này cũng **không thể thay thế mã kiểm chứng giao thức**: WebAuthn, TOTP và số điện thoại đều phải được xác minh bằng cơ chế riêng.

## 12. Pseudocode cho dịch vụ quản lý đăng ký

Mục đích của pseudocode là làm rõ thứ tự điều kiện bảo mật, không cung cấp một sản phẩm hoàn chỉnh:

```text
BẮT ĐẦU_ĐĂNG_KÝ(session, requested_factor_type):
    context = VERIFY_SESSION_ON_SERVER(session)
    REQUIRE context.authenticated
    REQUIRE context.account.active
    REQUIRE POLICY_ALLOWS(context.account, "ADD_AUTHENTICATOR")
    REQUIRE RECENT_ASSURANCE_SATISFIED(context, requested_factor_type)

    enrollment = CREATE_PENDING_ENROLLMENT(
        account_id = context.account.id,
        session_binding = context.session_id,
        purpose = "ADD_AUTHENTICATOR",
        factor_type = requested_factor_type,
        expiry = SERVER_DEFINED_DEADLINE,
        challenge = SECURE_RANDOM_CHALLENGE
    )

    RETURN ONLY_THE_REGISTRATION_OPTIONS_NEEDED(enrollment)


HOÀN_TẤT_ĐĂNG_KÝ(session, enrollment_ref, proof):
    context = VERIFY_SESSION_ON_SERVER(session)
    REQUIRE context.authenticated

    ATOMICALLY:
        enrollment = LOAD_AND_LOCK(enrollment_ref)
        REQUIRE enrollment.status == PENDING
        REQUIRE SERVER_NOW < enrollment.expiry
        REQUIRE enrollment.account_id == context.account.id
        REQUIRE enrollment.session_binding IS VALID_FOR(context)
        REQUIRE enrollment.purpose == "ADD_AUTHENTICATOR"
        REQUIRE POLICY_AND_RECENT_ASSURANCE_STILL_SATISFIED(context)
        REQUIRE VERIFY_NEW_AUTHENTICATOR_PROOF(enrollment, proof)
        REQUIRE CREDENTIAL_NOT_CONFLICTING_WITH_POLICY(proof)

        ACTIVATE_CREDENTIAL_FOR(enrollment.account_id)
        MARK_ENROLLMENT_COMPLETED(enrollment)

    RECORD_AUDIT_WITHOUT_SECRETS()
    NOTIFY_PREVIOUSLY_TRUSTED_CHANNEL()
    RETURN RESULT
```

**Không dùng `account_id` trong request body để thay thế `context.account.id`.** Nếu API phục vụ quản trị viên đăng ký thay cho người khác, nó phải có **một nhánh ủy quyền riêng** và kiểm tra người thao tác lẫn tài khoản đích.

Trong triển khai thật, việc xác minh bằng chứng có thể diễn ra trước transaction, nhưng **phải tái kiểm tra các điều kiện trạng thái liên quan tại thời điểm commit** để ngăn race. Không đưa thao tác mạng lâu dài vào transaction một cách tùy tiện; thiết kế cần phù hợp kho dữ liệu và giao thức.

## 13. Những đường tấn công cần kiểm soát

### 13.1. Gắn nhầm yếu tố giữa hai tài khoản (*account mix-up*)

Kịch bản:

1. Người dùng đang đăng nhập tài khoản A và bắt đầu đăng ký.
2. Trình duyệt chuyển sang tài khoản B, hoặc có hai tab dùng hai tài khoản.
3. Client hoàn tất challenge của A nhưng gửi `account_id=B`.
4. Nếu server tin trường B thay vì enrollment context, credential có thể bị gắn nhầm.

**Kiểm soát:** account binding xác lập ở phía server, challenge không dùng chéo tài khoản, xác minh lại phiên lúc hoàn tất và vô hiệu hóa yêu cầu khi ngữ cảnh tài khoản thay đổi.

### 13.2. Chiếm phiên (*session hijacking*)

Một cookie/token phiên bị đánh cắp có thể giúp kẻ tấn công truy cập giao diện quản lý MFA. Chỉ yêu cầu “đã đăng nhập” không đủ nếu hành động thêm yếu tố được bảo vệ ở mức cao hơn.

**Kiểm soát:** reauthentication/step-up, bảo vệ session cookie/token, giới hạn rủi ro phiên, cảnh báo độc lập và thu hồi khi phát hiện bất thường.

**Giới hạn:** step-up không giải quyết triệt để khi đối thủ còn kiểm soát cả authenticator hoặc thiết bị; cần phòng thủ nhiều lớp.

### 13.3. Cố định phiên và liên kết sai phiên (*session fixation/binding failure*)

Nếu một định danh phiên không được thay đổi, bảo vệ hoặc quản lý đúng tại mốc đăng nhập/nâng cấp xác thực, kẻ tấn công có thể lợi dụng phiên được biết trước hoặc kết quả step-up bị gắn sai ngữ cảnh.

**Kiểm soát:** quản lý vòng đời session an toàn (bao gồm xoay session ID ở mốc nhạy cảm khi phù hợp), ràng buộc thông tin xác thực lại đúng phiên và không để challenge cũ tự áp dụng cho phiên mới.

### 13.4. CSRF và khởi tạo ngoài ý muốn

Một website khác có thể tìm cách khiến trình duyệt của người dùng đã đăng nhập gửi yêu cầu thay đổi thông tin tài khoản.

**Kiểm soát:** bảo vệ CSRF phù hợp, cookie attributes, kiểm tra nguồn yêu cầu theo kiến trúc và **step-up cho hành động thêm yếu tố**. CSRF token đơn lẻ không đủ khi phiên hoặc ứng dụng đã bị chiếm.

### 13.5. Phát lại challenge hoặc phản hồi

Một kết quả đăng ký từng hợp lệ bị gửi lại sau khi challenge đã hoàn tất, hết hạn hoặc hủy.

**Kiểm soát:** challenge mới đủ ngẫu nhiên, có hạn, gắn phiên/mục đích, **dùng một lần**, cập nhật trạng thái nhất quán. Với WebAuthn phải kiểm tra challenge/origin/RP đúng giao thức.

### 13.6. Kích hoạt yếu tố chưa chứng minh kiểm soát

Hệ thống lưu TOTP secret hoặc số điện thoại là `ACTIVE` ngay khi người dùng bấm “Thêm”, chưa nhận mã xác nhận hợp lệ.

**Kiểm soát:** tách `PENDING` khỏi `ACTIVE`, buộc kiểm chứng phương tiện mới và tự động dọn bản ghi chờ đã hết hạn.

### 13.7. Đường khôi phục vượt qua yêu cầu phiên hợp lệ

Người gọi hỗ trợ chỉ cung cấp tên, ngày sinh và yêu cầu xóa tất cả MFA rồi thêm phương tiện mới.

**Kiểm soát:** quy trình account recovery được ủy quyền, xác minh danh tính phù hợp mức rủi ro, phân quyền nhân viên, phê duyệt bổ sung khi cần, thông báo và audit; không lấy thông tin công khai làm bằng chứng duy nhất.

## 14. Khi có nhiều tab, nhiều thiết bị hoặc nhiều lần gửi yêu cầu

Trường hợp thực tế:

- Tab 1 bắt đầu đăng ký passkey trên tài khoản A.
- Tab 2 bắt đầu đăng ký một phương tiện khác.
- Tab 1 hết hạn hoặc bị hủy sau khi người dùng đổi tài khoản.
- Một notification hoặc kết quả từ authenticator tới muộn.
- Người dùng bấm nút hoàn tất nhiều lần vì mạng chậm.

Chính sách nên định nghĩa rõ:

1. Một tài khoản có thể có bao nhiêu yêu cầu đăng ký đang chờ?
2. Các yêu cầu đồng thời có độc lập hay yêu cầu mới hủy yêu cầu cũ?
3. Khi nào một phiên đổi tài khoản làm mất hiệu lực challenge?
4. Retry cùng yêu cầu có **idempotent** không, và trả cùng kết quả an toàn hay từ chối?
5. Lúc hoàn tất, quyền và trạng thái tài khoản có được kiểm tra lại không?
6. Nếu cùng credential ID xuất hiện ở hai yêu cầu, dịch vụ xử lý theo chính sách nào?

Không có một con số “tối đa một challenge toàn hệ thống” phù hợp mọi sản phẩm. Nhưng **ngữ cảnh không được mơ hồ**: kết quả từ yêu cầu A không được vô tình kích hoạt yếu tố của yêu cầu B.

### Bảo vệ chống đăng ký nhầm qua mã QR

QR TOTP có thể được sao chụp và xem trên nhiều thiết bị. Chỉ người giữ secret mới có thể tạo mã, nhưng dịch vụ phải bảo đảm **đúng yêu cầu chờ** được xác nhận. Sau khi đăng ký xong, QR chứa secret không nên tiếp tục xuất hiện trong lịch sử truy cập hoặc log.

Đối với WebAuthn, credential được tạo qua nghi thức đăng ký cho RP; vẫn cần kiểm tra **challenge của đúng enrollment** và trạng thái tài khoản ở thời điểm nhận kết quả.

## 15. Đăng nhập liên kết và nhiều hệ thống tài khoản

Một ứng dụng doanh nghiệp có thể dùng **Identity Provider (IdP)** để xác thực, nhưng lưu cài đặt yếu tố tại dịch vụ riêng. Khi đó cần xác định:

- **Ai sở hữu đăng ký authenticator?** IdP, dịch vụ ứng dụng hay một nền tảng IAM tập trung?
- **Danh tính ổn định là gì?** Sử dụng tham chiếu tài khoản được bảo đảm như subject ID kết hợp issuer phù hợp, không tùy tiện dùng email hiển thị.
- **Ứng dụng có đủ thông tin về xác thực gần đây không?** Phiên ứng dụng còn hiệu lực không đồng nghĩa IdP vừa xác thực lại.
- **Yêu cầu thêm yếu tố được khởi tạo và hoàn tất ở đâu?** Không chuyển tiếp một lời khẳng định chưa được kiểm tra thành quyền ghi credential.
- **Khi tài khoản bị vô hiệu hóa ở IdP**, dịch vụ quản lý yếu tố có ngừng chấp nhận thay đổi không?
- **Quản trị viên của tenant A** có thể vô tình ghi credential vào tenant B nếu thiếu phạm vi phân quyền không?

Ví dụ cùng email `user@example.test` có thể xuất hiện trong hai tenant hoặc hai nhà cung cấp danh tính. **Email không đủ để thay thế định danh tài khoản đã được xác minh trong ngữ cảnh federation**.

Nếu dùng OIDC hoặc giao thức liên kết khác, dịch vụ phải xác minh token/assertion đúng cách theo giao thức: issuer, audience, thời hạn, tính toàn vẹn, và các điều kiện phù hợp. Sau đó vẫn cần **đánh giá chính sách enrollment**, không tự tin rằng “IdP đã đăng nhập” là quyền thêm yếu tố.

## 16. Thông báo, audit và khả năng thu hồi

Một khi credential mới được kích hoạt, người dùng nên có cách kiểm tra **những phương tiện nào đang gắn với tài khoản** và hành động khi có thay đổi không mong đợi.

### Cảnh báo qua kênh đã có từ trước

Có thể thông báo:

- Loại sự kiện: thêm passkey, đăng ký TOTP, thay số phục hồi.
- Thời điểm và ngữ cảnh vừa đủ để nhận ra hành động.
- Cách kiểm tra trên ứng dụng/kênh chính thức nếu người dùng **không thực hiện**.
- Hướng xử lý nhanh để khóa tài khoản hoặc báo cáo phương tiện lạ.

**Không chỉ gửi thông báo đến kênh mới vừa thêm**: nếu kênh đó thuộc về đối thủ, chủ tài khoản thật có thể không được biết. Kênh đã tin trước cũng có thể bị chiếm, nên cảnh báo là một **lớp phát hiện**, không phải bằng chứng xác thực duy nhất.

### Audit tối thiểu

| Sự kiện | Dữ liệu cần thiết ở mức tối thiểu |
| --- | --- |
| Bắt đầu đăng ký | Account reference, session/challenge reference, loại phương tiện, thời điểm |
| Reauthentication | Kết quả, độ mới/mức xác thực phù hợp, không lưu secret |
| Kiểm chứng phương tiện mới | Loại bằng chứng đã kiểm, kết quả, nguyên nhân từ chối ở mức an toàn |
| Kích hoạt credential | Credential reference, tài khoản đích, thời điểm, nguồn thao tác |
| Hết hạn/hủy | Lý do trạng thái và challenge reference |
| Thu hồi/thay thế | Credential reference, người/luồng thực hiện và phê duyệt nếu có |
| Khôi phục | Kênh/procedure, quyết định, chủ thể phê duyệt và sự kiện liên quan |

**Không lưu** mã OTP còn hiệu lực, TOTP seed, URI/QR có secret, khóa riêng, cookie phiên nguyên văn, recovery code hoặc dữ liệu sinh trắc học thô trong log.

Với WebAuthn, credential ID/khóa công khai có thể cần lưu cho xác minh; đó không phải khóa riêng. Tuy vậy metadata này vẫn liên quan tài khoản và cần kiểm soát quyền truy cập thích hợp.

## 17. Ma trận kiểm thử chức năng và an ninh

Các ca kiểm thử chỉ áp dụng cho **tài khoản và môi trường được phép**, dùng phương tiện thử nghiệm; không thu thập OTP hoặc mã phục hồi của người khác.

| Ca | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Phiên hợp lệ, vừa xác thực lại, phương tiện mới hợp lệ | Đăng ký thành công cho đúng tài khoản |
| T02 | Không có phiên đăng nhập | Không được bắt đầu hay hoàn tất self-enrollment |
| T03 | Phiên hết hạn hoặc bị thu hồi | Không được kích hoạt credential |
| T04 | Phiên đúng nhưng độ mới xác thực không đạt | Yêu cầu reauthentication/step-up |
| T05 | Client tự thay `account_id` sang tài khoản khác | Không gắn yếu tố cho tài khoản khác |
| T06 | Hoàn tất challenge của tài khoản A trong phiên B | Bị từ chối |
| T07 | Challenge dùng cho thêm yếu tố được gửi vào thao tác khác | Bị từ chối sai mục đích |
| T08 | Challenge hết hạn | Không còn khả năng kích hoạt |
| T09 | Phản hồi đăng ký được gửi lại sau khi hoàn tất | Không tạo credential thứ hai hoặc kích hoạt lần nữa |
| T10 | Hai request hoàn tất đồng thời | Chỉ một lần commit hợp lệ, trạng thái nhất quán |
| T11 | Đăng ký TOTP nhưng chưa nhập mã xác nhận | Secret ở trạng thái chờ, chưa được phép đăng nhập |
| T12 | TOTP mã sai nhiều lần | Bị giới hạn thử, không tự bật ACTIVE |
| T13 | Số điện thoại mới nhận đúng OTP nhưng phiên không có quyền | Không gắn số vào tài khoản |
| T14 | WebAuthn phản hồi có challenge khác | Từ chối theo giao thức |
| T15 | WebAuthn phản hồi không đúng RP/origin | Từ chối theo giao thức |
| T16 | Chính sách yêu cầu UV nhưng phản hồi không đạt | Không chấp nhận đăng ký theo chính sách |
| T17 | Người dùng đổi tài khoản khi đang đăng ký | Challenge cũ không áp dụng sang tài khoản mới |
| T18 | Người dùng đăng xuất rồi trình duyệt gửi kết quả muộn | Không kích hoạt credential |
| T19 | Thêm authenticator thành công | Có audit và thông báo tới kênh tin cậy hiện có |
| T20 | Thu hồi authenticator đã mất | Verifier không tiếp tục chấp nhận credential đó |
| T21 | Helpdesk thử reset không đủ quyền/phê duyệt | Từ chối và lưu dấu vết kiểm toán |
| T22 | Tài khoản bị khóa trong khi đăng ký | Không cho phép commit kích hoạt |
| T23 | Hai tenant có cùng email hiển thị | Credential được ràng buộc đúng identity/tenant |
| T24 | Recovery hợp lệ khi mất toàn bộ yếu tố | Chuyển qua thủ tục riêng, không bỏ qua tự phát chính sách |

**Cách kiểm chứng:** đọc trạng thái credential và kết quả dịch vụ xác minh sau thao tác, không chỉ nhìn thông báo “đã thêm” trên giao diện. Cần thử cả các yêu cầu chạy trễ, bị lặp, bị thay đổi ngữ cảnh và trường hợp chưa hoàn tất proof-of-possession.

## 18. Tình huống thực tế: phát hiện một yếu tố bị gắn trái phép

Một nhân viên nhận được thông báo “Passkey mới đã được thêm”, nhưng không đăng ký thiết bị nào.

**Phân tích sơ bộ:**

1. Có thật một credential mới `ACTIVE`, hay chỉ là yêu cầu `PENDING`?
2. Yêu cầu được khởi tạo từ phiên nào và trạng thái phiên hiện nay ra sao?
3. Bước reauthentication đã được thực hiện bằng phương thức gì, tại thời điểm nào?
4. Challenge đã được gắn với đúng tài khoản và loại phương tiện chưa?
5. Có thay đổi đồng thời về email, số điện thoại, mật khẩu hoặc kênh recovery không?
6. Có session/token khác hoặc hành động nghiệp vụ bất thường sau khi thêm yếu tố không?

**Phản ứng theo nguyên tắc:**

- Dùng kênh liên hệ chính thức; không yêu cầu người dùng gửi OTP hay QR chứa secret.
- Hạn chế truy cập hoặc thao tác rủi ro khi có căn cứ.
- Thu hồi **credential lạ ở verifier**, không chỉ xóa tên hiển thị.
- Xem xét thu hồi các phiên/token đang bị nghi chiếm.
- Kiểm tra kênh recovery và những quyền/tài nguyên đã bị sử dụng.
- Khôi phục quyền cho chủ tài khoản thật qua quy trình xác minh phù hợp.
- Giữ bằng chứng audit theo chính sách và sửa đúng lỗ hổng enrollment đã bị khai thác.

**Chỉ đổi mật khẩu có thể không đủ** nếu credential lạ vẫn được hệ thống xác minh chấp nhận.

## 19. Checklist thiết kế trước khi triển khai

- [ ] Định nghĩa rõ ai được **tự đăng ký** và ai được **đăng ký thay** theo quyền được ủy quyền.
- [ ] Phân biệt rõ **đăng ký đầu tiên, thêm phương tiện và account recovery**.
- [ ] Dịch vụ xác định account từ ngữ cảnh đáng tin, không từ account ID client tự chọn.
- [ ] Kiểm phiên còn hiệu lực và mức bảo đảm/độ mới phù hợp hành động.
- [ ] Có reauthentication/step-up trước khi thêm hoặc thay yếu tố theo rủi ro.
- [ ] Challenge mới, có hạn, dùng một lần, gắn **account, session, purpose, factor type**.
- [ ] Chuyển tài khoản, đăng xuất, hủy hoặc hết hạn làm mất hiệu lực ngữ cảnh thích hợp.
- [ ] Phương tiện mới phải chứng minh quyền kiểm soát bằng **giao thức của chính loại đó**.
- [ ] Credential luôn `PENDING` cho đến khi cả proof và policy đạt yêu cầu.
- [ ] Kích hoạt credential và tiêu thụ challenge có kiểm soát đồng thời/nguyên tử.
- [ ] Có CSRF defense, session lifecycle, giới hạn thử và chống replay.
- [ ] WebAuthn kiểm challenge, RP/origin, credential và UV theo chính sách.
- [ ] TOTP seed/QR được bảo vệ, không kích hoạt trước xác nhận và không ghi secret ra log.
- [ ] Số điện thoại mới được xác minh riêng nhưng **không dùng chính mã gửi tới số mới làm quyền quản lý tài khoản**.
- [ ] Thông báo tới kênh đã tin trước, có audit và cách thu hồi nhanh khi phát hiện lạ.
- [ ] Đường recovery/helpdesk không cho phép bỏ qua quy trình self-enrollment.
- [ ] Test trường hợp cross-account, cross-session, race, hết hạn, replay, logout và đổi tenant.
- [ ] Khi tài khoản bị vô hiệu hóa, credential bị thu hồi hoặc phiên bị khóa, yêu cầu cũ không tự hồi sinh.

## 20. Bài tập áp dụng

**Bài 1 — Vẽ trust boundary.** Vẽ sơ đồ có người dùng, phiên web, dịch vụ quản lý tài khoản, authenticator mới và kho credential. Đánh dấu nơi client có thể giả mạo dữ liệu và nơi server phải quyết định tài khoản đích.

**Bài 2 — Account mix-up.** Tab A đăng nhập tài khoản cá nhân, tab B đăng nhập tài khoản công việc. Một phản hồi đăng ký của tab A được gửi trong ngữ cảnh tab B. Hãy nêu dữ liệu server cần ràng buộc và kết quả mong đợi.

**Bài 3 — Session cũ.** Một phiên đã đăng nhập từ lâu vẫn đọc được tài liệu. Người dùng muốn thêm passkey. Hãy mô tả tiêu chí quyết định có cần step-up và vì sao phiên đọc tài liệu không tự đủ quyền thêm authenticator.

**Bài 4 — TOTP.** Giả sử hệ thống tạo QR TOTP, lập tức đánh dấu yếu tố ACTIVE nhưng người dùng chưa quét QR. Hãy sửa mô hình trạng thái và thiết kế bước chứng minh quyền kiểm soát phương tiện.

**Bài 5 — Thay số điện thoại.** Một người có phiên bị đánh cắp muốn gắn số của mình vào tài khoản. Mã gửi tới số mới hợp lệ. Hãy giải thích vì sao vẫn phải từ chối và đề xuất cách xác minh quyền quản lý tài khoản.

**Bài 6 — WebAuthn.** Liệt kê những thuộc tính quan trọng mà dịch vụ kiểm tra khi nhận phản hồi đăng ký; giải thích tại sao `user.id` trong tùy chọn không được dùng để thay thế quyền account binding.

**Bài 7 — Recovery.** Người dùng mất toàn bộ khóa bảo mật. Thiết kế luồng cấp lại khả năng đăng ký có phê duyệt, giới hạn thời gian, audit và thông báo; không đòi người dùng phải xuất trình chiếc khóa đã mất.

**Bài 8 — Race condition.** Hai request hoàn tất cùng một challenge đến hai node khác nhau. Nêu cách hệ thống bảo đảm chỉ một lần kích hoạt hợp lệ và trạng thái không bị ghi đè.

**Bài 9 — Incident response.** Một authenticator lạ đã ACTIVE. Viết checklist điều tra gồm credential, phiên, kênh recovery, audit và hành động nghiệp vụ xảy ra sau thời điểm đăng ký.

**Bài 10 — Kiểm thử.** Chọn ít nhất tám ca từ mục 17, ghi điều kiện ban đầu, hành động kiểm thử, trạng thái server mong đợi và loại bằng chứng không nhạy cảm cần lưu.

### Câu hỏi tự đánh giá

1. Vì sao thêm yếu tố MFA là thao tác cấp quyền truy cập tương lai?
2. Quyền kiểm soát phương tiện mới khác quyền quản lý tài khoản ở đâu?
3. Một phiên còn cookie có tự đủ điều kiện đăng ký authenticator không?
4. Initial enrollment khác additional enrollment và recovery như thế nào?
5. Vì sao account ID phải được xác định từ ngữ cảnh đáng tin của server?
6. Những thuộc tính nào cần gắn với enrollment challenge?
7. Vì sao challenge có hạn và dùng một lần?
8. Xác thực lại bằng mã gửi tới chính số điện thoại mới có thể tạo rủi ro gì?
9. Khi nào TOTP credential được chuyển từ PENDING sang ACTIVE?
10. Phản hồi WebAuthn đúng challenge nhưng sai RP/origin có được chấp nhận không?
11. Vì sao user verification của authenticator mới chưa tự chứng minh chủ tài khoản có quyền đăng ký?
12. CSRF token và account/session binding có thay thế nhau không?
13. Session bị thu hồi trong lúc đăng ký thì xử lý phản hồi đến trễ ra sao?
14. Vì sao cập nhật kích hoạt credential cần tính nguyên tử?
15. Khi phát hiện một credential lạ, chỉ đổi mật khẩu có đủ không?
16. Vì sao email hiển thị có thể gây gắn nhầm tài khoản trong một hệ thống multi-tenant?

## 21. Ghi nhớ

- **Đăng ký yếu tố không chỉ là kiểm tra thiết bị:** đó là hành động gắn khả năng đăng nhập mới vào một tài khoản đã được xác định đúng.
- **Hai bằng chứng phải tách biệt:** quyền quản lý tài khoản và quyền kiểm soát phương tiện mới.
- **Phiên hợp lệ cho thao tác thường ngày chưa chắc đủ điều kiện thêm MFA;** cần kiểm tra độ mới, mức bảo đảm, quyền và rủi ro.
- **Challenge phải được ràng buộc với account, session, purpose và loại authenticator;** hết hạn, đổi ngữ cảnh hoặc dùng lại phải bị từ chối.
- **Credential chỉ ACTIVE sau khi proof-of-possession và chính sách đều đạt**, với cập nhật trạng thái bền vững và chống race.
- **WebAuthn, TOTP và kênh nhận mã có các bước kiểm chứng riêng**; không được dùng một mã từ phương tiện mới thay cho quyền sở hữu tài khoản cũ.
- **Thông báo, audit, thu hồi và recovery an toàn** là phần không thể thiếu của vòng đời MFA, dù thuật toán xác thực mạnh tới đâu.
