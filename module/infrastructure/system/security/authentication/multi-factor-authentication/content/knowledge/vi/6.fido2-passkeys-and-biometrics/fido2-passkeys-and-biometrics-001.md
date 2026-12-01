# Xác thực bằng khóa công khai và bằng chứng sở hữu khóa

## 1. Bài toán: làm sao chứng minh có khóa bí mật mà không tiết lộ khóa?

Một người đăng nhập vào dịch vụ bằng khóa bảo mật hoặc passkey. Thay vì gửi mật khẩu hoặc mã dùng một lần, thiết bị tạo **chữ ký số** cho một yêu cầu xác thực mới. Dịch vụ kiểm tra chữ ký bằng **khóa công khai** đã đăng ký từ trước. Nếu các điều kiện khác đều hợp lệ, dịch vụ biết rằng có một thực thể đang kiểm soát **khóa bí mật tương ứng** và đã tham gia vào lần xác thực này.

Đây là ý tưởng cốt lõi của **xác thực bằng khóa công khai (public-key authentication)** và **bằng chứng sở hữu hoặc quyền kiểm soát khóa (proof of possession — PoP)**. Dịch vụ **không cần nhận hay lưu khóa bí mật của người dùng** để kiểm tra chữ ký.

Tuy nhiên, chữ ký hợp lệ không tự trả lời mọi câu hỏi: khóa đó đã được đăng ký cho **đúng tài khoản** chưa? Chữ ký có gắn với **lần yêu cầu mới, đúng website** không? Authenticator có yêu cầu **PIN hoặc sinh trắc** không? Phiên truy cập sau đăng nhập được bảo vệ thế nào? Chương trình MFA chỉ đáng tin khi trả lời được cả những câu hỏi này.

Bài thuộc chương **FIDO2, passkey và sinh trắc học** của module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, nhằm **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Phạm vi là **bảo mật xác thực tổng quát**, không phụ thuộc ngôn ngữ lập trình, framework hay sản phẩm cụ thể.

**Sau bài học, bạn có thể:**

1. Phân biệt **public key**, **private key**, **chữ ký số** và **bằng chứng quyền kiểm soát khóa**.
2. Giải thích hai giai đoạn **đăng ký credential** và **xác thực challenge–response**.
3. Mô tả vai trò của **FIDO2, WebAuthn, CTAP, authenticator, client và Relying Party (RP)**.
4. Nêu các trường mà verifier phải kiểm tra, thay vì chỉ tin rằng “chữ ký đúng”.
5. Phân biệt bằng chứng sở hữu khóa với **User Presence (UP)**, **User Verification (UV)** và danh tính con người.
6. So sánh **khóa gắn thiết bị** và **passkey có thể đồng bộ**, hiểu tác động tới assurance.
7. Đánh giá phishing, replay, thất lạc thiết bị, chiếm quyền đăng ký credential và đánh cắp phiên.
8. Xây dựng checklist thiết kế và kiểm thử xác thực bằng khóa công khai theo hướng phòng thủ.

## 2. Nền tảng: mật mã bất đối xứng và hai vai trò của khóa

Trong mật mã bất đối xứng, một **cặp khóa** gồm:

| Thành phần | Ai quản lý? | Vai trò trong xác thực |
| --- | --- | --- |
| **Private key (khóa bí mật)** | Authenticator hoặc môi trường bảo vệ credential của người dùng | Tạo chữ ký số; không được chuyển đến verifier như mật khẩu |
| **Public key (khóa công khai)** | Có thể lưu tại dịch vụ/RP và phân phối cho bên kiểm tra | Xác minh chữ ký có tương ứng với private key hay không |
| **Credential ID** | Authenticator tạo, RP lưu liên kết với tài khoản | Giúp tìm đúng public key/credential khi xác thực |
| **Challenge** | Verifier sinh cho một yêu cầu mới | Làm bằng chứng gắn với lần xác thực hiện tại, chống dùng lại assertion cũ |
| **Signature (chữ ký)** | Được tạo bởi private key | Chứng minh bên tạo chữ ký có quyền sử dụng private key tại thời điểm đó |

Mô hình đơn giản:

```text
ĐĂNG KÝ:
    Authenticator: sinh (private_key, public_key)
    Dịch vụ: lưu public_key + credential_id + account_id

ĐĂNG NHẬP:
    Dịch vụ: tạo challenge mới
    Authenticator: dùng private_key ký dữ liệu được quy định
    Dịch vụ: dùng public_key đã đăng ký để xác minh chữ ký
```

### 2.1. Chữ ký không phải là mã hóa

Đừng nhầm các công dụng của khóa công khai:

- **Ký số:** dùng private key tạo chữ ký; dùng public key kiểm tra chữ ký. Đây là mô hình chính trong xác thực WebAuthn.
- **Mã hóa:** dùng một cơ chế mật mã để bảo mật nội dung khỏi bên không có quyền giải mã. Đây là mục tiêu khác; việc xác thực bằng chữ ký không có nghĩa dịch vụ đang mã hóa dữ liệu đăng nhập bằng public key.

Chữ ký số chứng minh **khả năng dùng private key tương ứng** trên dữ liệu đã ký; nó không mặc nhiên chứng minh tên pháp lý, vai trò tổ chức, quyền chuyển tiền hay ý định phê duyệt nội dung cụ thể.

### 2.2. Vì sao public key có thể lưu trên máy chủ?

Public key **không phải bí mật đăng nhập**. Dịch vụ có thể lưu nó trong cơ sở dữ liệu mà không cần biết private key. Nhưng **tính toàn vẹn của bản ghi public key và liên kết với tài khoản rất quan trọng**: nếu đối tượng tấn công có thể thay public key đang được tin bằng khóa do họ kiểm soát, họ có thể tạo chữ ký hợp lệ cho credential giả.

Vì vậy, *không cần giữ kín public key* **khác** với *không cần bảo vệ public key*. Hệ thống phải bảo vệ đăng ký, sửa, xóa, ánh xạ credential và quyền quản trị các bản ghi này.

## 3. Bằng chứng sở hữu khóa: dịch vụ thực sự xác minh điều gì?

Giả sử dịch vụ đã đăng ký public key `K_pub`. Khi cần đăng nhập, dịch vụ tạo challenge `C` không đoán được và chỉ dùng cho lần xác thực đang chờ. Authenticator dùng private key `K_priv` để ký dữ liệu được giao thức quy định.

Ở mức khái niệm:

\[
\operatorname{Verify}(K_{\mathrm{pub}},\,M,\,\operatorname{Sign}(K_{\mathrm{priv}},M))=\mathrm{true}
\]

Trong đó `M` là **dữ liệu xác thực được giao thức ràng buộc**: không đơn giản chỉ là tên tài khoản hay một chuỗi cố định; với WebAuthn, cấu trúc chính xác được trình bày ở mục 6.

Để diễn giải chữ ký thành *proof of possession* cho đúng tài khoản, verifier cần biết:

1. Public key được **đăng ký đáng tin** với tài khoản/credential nào.
2. Chữ ký kiểm tra đúng trên **dữ liệu hiện tại**, không phải thông điệp cũ.
3. Dữ liệu chứng minh đúng **dịch vụ/nguồn gốc** theo giao thức áp dụng.
4. Authenticator và thuật toán có đáp ứng **chính sách bảo mật** của dịch vụ hay không.
5. Nếu dịch vụ đòi xác minh người sử dụng cục bộ, thuộc tính **UV** đã được xác minh đúng.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Authenticator giữ credential
    participant V as Dịch vụ / Verifier
    V->>U: Yêu cầu xác thực + challenge mới
    U->>A: Chọn credential và thực hiện tương tác theo chính sách
    A->>A: Sử dụng private key trên dữ liệu xác thực
    A-->>V: Credential ID + dữ liệu xác thực + chữ ký
    V->>V: Tìm public key đã đăng ký
    V->>V: Kiểm tra chữ ký, challenge và ràng buộc ngữ cảnh
    V->>V: Kiểm tra UP/UV và chính sách
    V-->>U: Chấp nhận hoặc từ chối
```

**Giới hạn của kết luận:** bên ký có thể là thiết bị vật lý người dùng đang giữ, một authenticator tích hợp, hoặc một bản credential có thể đồng bộ trong hệ sinh thái hỗ trợ. Bằng chứng cho thấy khả năng **sử dụng credential private key**, không tự chứng minh private key chỉ tồn tại trên *một* thiết bị phần cứng duy nhất.

## 4. FIDO2, WebAuthn, CTAP và passkey nằm ở đâu?

**FIDO2** là hệ sinh thái tiêu chuẩn cho xác thực mật mã dựa trên khóa công khai. Hai thành phần thường gặp:

| Thành phần | Nhiệm vụ | Đối tượng trao đổi |
| --- | --- | --- |
| **WebAuthn** | API và mô hình xác thực giữa ứng dụng web (RP), trình duyệt/client và authenticator | Đăng ký credential, tạo assertion, xác minh challenge và origin |
| **CTAP / CTAP2** | Giao thức giữa client platform và authenticator tương thích | Khám phá/điều khiển authenticator, tạo và sử dụng credentials |
| **Authenticator** | Quản lý credential private key; có thể kiểm tra UP/UV | Khóa bảo mật rời, nền tảng điện thoại/máy tính |
| **Relying Party (RP)** | Dịch vụ đăng ký và xác minh credential public key | Quản lý challenge, khóa công khai, tài khoản, chính sách |
| **Passkey** | Credential FIDO thường hỗ trợ đăng nhập thân thiện, có thể khám phá tài khoản (*discoverable credential*) | Có thể gắn thiết bị hoặc đồng bộ tùy loại và nhà cung cấp |

**WebAuthn không đồng nghĩa mọi dạng xác thực public key**. SSH public-key authentication, xác thực client certificate hoặc chữ ký giao thức khác cũng có thể dùng proof of possession, nhưng có **ngữ nghĩa giao thức và kiểm soát ràng buộc ngữ cảnh riêng**. Không áp quy tắc kiểm tra `origin` của WebAuthn cho SSH, hoặc coi việc máy chủ hỗ trợ TLS là đã triển khai MFA cho người dùng.

### 4.1. Khóa bảo mật rời và authenticator nền tảng

- **Roaming authenticator:** thiết bị độc lập như khóa bảo mật USB/NFC; người dùng có thể mang giữa các máy tương thích.
- **Platform authenticator:** authenticator gắn với điện thoại hoặc máy tính, có thể được bảo vệ bằng phần cứng và dùng PIN/sinh trắc cục bộ.

Cả hai đều có thể tạo bằng chứng mật mã. **Chất lượng bảo vệ private key**, khả năng đồng bộ và chính sách xác minh người dùng quyết định mức assurance cụ thể, không phải đơn thuần tên thiết bị.

### 4.2. Passkey có phải là mật khẩu được mã hóa?

Không. Passkey là credential mật mã dựa trên **cặp khóa bất đối xứng**, không phải mật khẩu dạng văn bản được “bọc” bằng mã hóa rồi gửi tới website. RP thường lưu **public key**, còn quyền sử dụng private key được bảo vệ bởi authenticator hoặc hệ sinh thái credential.

## 5. Giai đoạn 1 — Đăng ký credential công khai với đúng tài khoản

Để sau này xác minh được chữ ký, dịch vụ phải **ràng buộc public key với tài khoản** qua một luồng đăng ký được bảo vệ. Nếu người không được phép có thể đăng ký khóa của họ vào tài khoản nạn nhân, chữ ký hợp lệ sau đó không còn chứng minh đúng chủ tài khoản.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant RP as Relying Party
    participant C as Trình duyệt / Client
    participant A as Authenticator
    U->>RP: Yêu cầu đăng ký authenticator
    RP->>RP: Xác minh tài khoản và quyền đăng ký
    RP-->>C: Tùy chọn tạo credential + challenge + RP info
    C->>A: Yêu cầu tạo cặp khóa cho RP
    A->>A: Tạo private/public key; kiểm tra UP/UV theo policy
    A-->>C: Credential ID + public key + attestation data
    C-->>RP: WebAuthn registration response
    RP->>RP: Kiểm tra challenge, origin, RP ID hash, policy
    RP->>RP: Kiểm tra attestation nếu chính sách yêu cầu
    RP->>RP: Lưu credential ID + public key với đúng tài khoản
    RP-->>U: Đăng ký hoàn tất
```

### 5.1. Điều kiện trước khi đăng ký

Đăng ký lần đầu và thêm một authenticator mới là những **hành động bảo mật khác nhau**:

- Đăng ký lần đầu có thể thuộc quy trình tạo tài khoản và xác minh ban đầu.
- Thêm/thay authenticator cho tài khoản đang tồn tại thường cần **xác thực lại hoặc step-up tương xứng**, tránh dùng một session cũ hay đường recovery yếu để lén gắn khóa của người khác.

Với tài khoản nhạy cảm, nên có cảnh báo khi thêm/xóa credential, lưu lịch sử thay đổi và cho phép thu hồi theo quy trình được kiểm soát.

### 5.2. Verifier lưu gì?

Một bản ghi credential điển hình có thể có:

| Trường | Chức năng |
| --- | --- |
| `account_id` | Tài khoản được ràng buộc với credential |
| `credential_id` | Định danh credential do authenticator tạo |
| `public_key` | Khóa để xác minh các assertion tiếp theo |
| `rp_id` hoặc phạm vi RP | Phạm vi dịch vụ mà credential được phép sử dụng |
| `sign_count` | Giá trị counter quan sát được nếu authenticator hỗ trợ |
| `created_at`, `last_used_at`, `revoked_at` | Quản lý vòng đời và kiểm toán |
| `aaguid`, metadata/attestation nếu hợp lệ và cần thiết | Thông tin loại authenticator theo chính sách, có giới hạn quyền riêng tư |

**Không lưu private key của người dùng** trong cơ sở dữ liệu RP. Mẫu sinh trắc thô cũng **không cần gửi hoặc lưu tại RP** chỉ để dùng WebAuthn. Cần giới hạn dữ liệu định danh thiết bị thu thập vì mục đích quyền riêng tư.

### 5.3. Attestation không đồng nghĩa proof of possession khi đăng nhập

**Attestation** là bằng chứng về đặc tính/nguồn gốc authenticator trong lúc **đăng ký**, nếu hệ thống chọn sử dụng và có chính sách tin cậy phù hợp. Nó **khác** với **assertion chữ ký dùng để xác minh đăng nhập hằng ngày**.

Phần lớn dịch vụ phổ thông không cần bắt buộc attestation nhận diện từng thiết bị; có thể chọn chính sách `none` hoặc không dựa vào attestation để giảm phức tạp và rủi ro quyền riêng tư. Môi trường doanh nghiệp có yêu cầu thiết bị được quản lý có thể cần kiểm tra attestation/metadata chặt hơn, nhưng phải thẩm định chuỗi tin cậy và chính sách tương ứng.

Không mặc định rằng **có attestation tức mọi lần đăng nhập đều có user verification**, hoặc rằng thiếu attestation đồng nghĩa chữ ký WebAuthn không có giá trị xác thực.

## 6. Giai đoạn 2 — Đăng nhập bằng WebAuthn assertion

Sau đăng ký, RP gửi **challenge mới** cho một yêu cầu đăng nhập. Client yêu cầu authenticator tạo assertion bằng credential có thể dùng cho RP. Verifier kiểm tra assertion trước khi hoàn tất phiên.

### 6.1. Dữ liệu được ký gồm những gì?

Trong một **WebAuthn authentication assertion** thông thường, chữ ký được kiểm tra trên:

\[
M = \texttt{authenticatorData}\ \Vert\
\operatorname{SHA256}(\texttt{clientDataJSON})
\]

Ở đây:

- `authenticatorData` chứa **RP ID hash**, các **flags** như UP/UV, `signCount` và những phần khác tùy cấu trúc.
- `clientDataJSON` bao gồm loại thao tác như `webauthn.get`, **challenge** và **origin** theo định dạng đặc tả.
- Dấu `\Vert` biểu diễn phép **nối byte**, không phải cộng chuỗi tùy ý.
- Authenticator dùng private key ký `M`; RP dùng **public key đã lưu** kiểm tra chữ ký.

Điều này làm cho **challenge và ngữ cảnh dịch vụ** trở thành một phần của bằng chứng được xác thực theo giao thức. Đó là lý do một chữ ký cũ không thể mặc nhiên dùng cho lần đăng nhập mới.

### 6.2. Checklist xác minh assertion tại RP

Một verifier đúng không chỉ chạy hàm `verify_signature` và trả về `true`. Nó cần:

1. **Xác định credential:** `credential_id` được nhận diện, chưa bị thu hồi và được phép cho đúng tài khoản/ngữ cảnh.
2. **Kiểm tra loại thao tác:** `clientDataJSON.type` tương ứng `webauthn.get` cho bước xác thực.
3. **Đối chiếu challenge:** trùng với yêu cầu đang chờ, đủ mới, còn hiệu lực và được xử lý chống dùng lại.
4. **Kiểm tra origin:** nguồn web của client thuộc danh sách được RP cho phép; xử lý các ngữ cảnh cross-origin theo đúng chính sách và đặc tả nếu có.
5. **Kiểm tra RP ID:** `rpIdHash` trong authenticator data khớp hash RP ID dự kiến.
6. **Kiểm tra chữ ký:** dùng đúng public key và thuật toán đã lưu; xác minh trên đúng cấu trúc byte được quy định.
7. **Kiểm tra UP/UV:** yêu cầu UP và UV theo chính sách của lần đăng nhập; không suy UV từ một cú chạm.
8. **Liên kết tài khoản:** kiểm tra `userHandle` khi có và ngữ nghĩa tương ứng; không cho một credential của tài khoản A xác thực thành tài khoản B.
9. **Đánh giá sign counter:** dùng `signCount` theo khả năng authenticator và quy định của WebAuthn; không coi mọi trường hợp không tăng là bằng chứng chắc chắn bị sao chép khóa.
10. **Hoàn tất yêu cầu một cách nhất quán:** chỉ tạo phiên sau khi toàn bộ điều kiện và trạng thái request được xác nhận.

Đối với đăng nhập không cần nhập tên tài khoản (*usernameless*), authenticator có thể trả về credential có thể khám phá; RP phải dùng ánh xạ credential và user handle đã đăng ký để xác định **đúng tài khoản**. Không chấp nhận một tên tài khoản do client tự gửi nếu nó mâu thuẫn với credential.

### 6.3. Pseudocode ở mức thiết kế

```text
function verify_public_key_login(response, pending_request):
    require pending_request còn hạn và chưa được xử lý
    require response.type == "webauthn.get"

    credential = tìm_credential_đã_đăng_ký(response.credential_id)
    require credential tồn tại, được phép và chưa thu hồi

    require clientData.challenge == pending_request.challenge
    require clientData.origin nằm trong danh sách hợp lệ
    require authenticatorData.rpIdHash == SHA256(RP_ID_đã_duyệt)

    signed_bytes = authenticatorData || SHA256(raw_clientDataJSON)
    require verify_signature(credential.public_key,
                             signed_bytes,
                             response.signature)

    require điều_kiện_UP_theo_giao_thức_được_đáp_ứng
    if pending_request.policy.requires_UV:
        require UV được xác minh từ authenticatorData

    require account_binding và userHandle phù hợp
    đánh_giá_signCount_và_các_điều_kiện_còn_lại

    đánh_dấu_pending_request_đã_được_xử_lý_một_cách_an_toàn
    tạo_phiên_với_mức_quyền_phù_hợp
```

Đây là **mô hình tư duy**, không phải mã triển khai WebAuthn. Việc giải mã CBOR, xử lý các flags/extensions, loại credential, attestation, chứng thực origin, chính sách thuật toán và chống cạnh tranh phải theo **thư viện/đặc tả đã được kiểm thử**. Không tự viết một verifier mật mã cho production chỉ từ pseudocode này.

### 6.4. Challenge phải mới và có trạng thái

Verifier cần challenge khó đoán, có thời hạn, gắn với phiên/yêu cầu tương ứng và **không chấp nhận replay** sau khi đã hoàn thành. Với nhiều máy chủ xác minh, việc kiểm tra và tiêu thụ challenge cần phối hợp trạng thái nhất quán; một request đã được chấp nhận không nên tạo thêm các phiên trái phép khi assertion bị gửi lại đồng thời.

Không dùng **challenge cố định**, challenge dựa hoàn toàn vào đồng hồ dễ đoán hoặc nonce chỉ có giá trị hiển thị nhưng server không kiểm tra.

## 7. Vì sao mô hình này chống phishing tốt hơn OTP nhập tay?

OTP như TOTP có thể được người dùng đọc rồi nhập vào một trang web giả; kẻ tấn công có thể chuyển tiếp mã còn hiệu lực trong thời gian thực. Với WebAuthn được triển khai đúng, một assertion có ràng buộc với **RP ID**, **origin** và **challenge**. Trang giả trên origin khác không thể đơn giản dùng lại assertion do authenticator tạo cho chính nó để đăng nhập RP thật.

| Thuộc tính | OTP dạng mã nhập tay | WebAuthn public-key assertion |
| --- | --- | --- |
| Bằng chứng | Mã được nhập vào verifier | Chữ ký do credential private key tạo |
| Ràng buộc với origin của RP | Không mặc định | Có cơ chế kiểm tra origin/RP ID |
| Chống phát lại | Cần verifier quản lý một lần và hạn dùng | Challenge mới cùng chữ ký/ràng buộc ngữ cảnh |
| Bí mật được gửi tới RP | Giá trị OTP, verifier có thể giữ seed liên quan | Public key đã đăng ký; không gửi private key |
| Chống relay qua trang giả | Hạn chế, tùy kiến trúc | Mạnh hơn nhờ ràng buộc RP/origin khi triển khai đúng |
| Rủi ro còn lại | Phishing, seed theft, session theft, recovery | Endpoint compromise, session theft, recovery/enrollment yếu |

**Không có nghĩa mọi hệ thống hiển thị nút “Passkey” đều chống phishing thành công.** Một backend bỏ qua kiểm tra origin, RP ID, challenge hoặc credential binding có thể đánh mất các bảo đảm cốt lõi.

### 7.1. Khả năng chống phishing khác với mức MFA

Phishing resistance là thuộc tính của **giao thức và việc ràng buộc bằng chứng với dịch vụ**. Multi-factor là yêu cầu **hai loại yếu tố**. Một xác thực public key có thể chống phishing nhưng chỉ sử dụng **một yếu tố sở hữu** nếu authenticator không yêu cầu kích hoạt bằng PIN/sinh trắc và không có yếu tố khác. Ngược lại, mật khẩu + TOTP có thể dùng hai loại yếu tố nhưng vẫn bị phishing thời gian thực.

## 8. User Presence, User Verification và bằng chứng sở hữu

Khi dùng FIDO2/WebAuthn, thường có ba khái niệm liên quan nhưng không trùng nhau:

| Khái niệm | Bằng chứng | Không nên suy ra |
| --- | --- | --- |
| **Quyền kiểm soát private key** | Chữ ký đúng bằng credential key đã đăng ký | Ai là người thao tác, có PIN/sinh trắc hay không |
| **User Presence (UP)** | Authenticator ghi nhận tương tác/hiện diện theo cơ chế của nó | Đã xác minh đúng người, đã quét vân tay |
| **User Verification (UV)** | Authenticator đã kiểm tra PIN/sinh trắc hoặc cơ chế cục bộ phù hợp | Danh tính pháp lý tuyệt đối hoặc đã phê duyệt mọi giao dịch |

Một **cú chạm** trên khóa bảo mật thường có thể đáp ứng UP, không tự tạo UV. Một **PIN do website so sánh** không tự là UV của authenticator. Ngược lại, PIN được kiểm tra **cục bộ bởi authenticator** trước khi sử dụng private key có thể là yếu tố kích hoạt để đạt UV.

### 8.1. Một authenticator có thể cung cấp hai yếu tố

Với authenticator hỗ trợ multi-factor cryptographic authentication:

1. **Sở hữu/kiểm soát:** authenticator có private key tương ứng với public key đã đăng ký.
2. **Kiến thức hoặc sinh trắc:** người dùng phải vượt qua **PIN/biometric cục bộ** để dùng khóa.
3. **Verifier kiểm tra:** assertion có chữ ký hợp lệ và **UV được yêu cầu, xác minh** theo chính sách.

Một người có thể chỉ thấy một lần quét vân tay trên điện thoại, nhưng bằng chứng được xác minh gồm **quyền sử dụng credential key** và **yếu tố kích hoạt**. Tên “passkey” không tự bảo đảm UV luôn được yêu cầu.

### 8.2. Khóa bảo mật chỉ cần chạm có thể là MFA không?

- **Chỉ khóa có UP, không UV, không yếu tố khác:** thường là **xác thực một yếu tố sở hữu**.
- **Mật khẩu độc lập + khóa có UP:** có thể là **MFA kiến thức + sở hữu**, nếu cả hai bằng chứng được xác minh đúng.
- **Khóa có PIN/sinh trắc cục bộ và UV hợp lệ:** có thể là **MFA qua một authenticator**.

Trong WebAuthn, các giá trị `userVerification` như `required`, `preferred` và `discouraged` định hướng hành vi client/authenticator; **backend phải kiểm tra UV thực tế** khi policy yêu cầu. Gửi `required` từ giao diện nhưng chấp nhận assertion thiếu UV là một lỗi thực thi chính sách.

## 9. Khóa gắn thiết bị và passkey đồng bộ: cùng xác thực public key, khác bảo đảm lưu giữ khóa

Không phải mọi credential private key đều có cùng tính chất lưu trữ:

| Khía cạnh | Credential gắn thiết bị | Passkey có thể đồng bộ |
| --- | --- | --- |
| Phạm vi private key | Thường được bảo vệ trên một authenticator/thiết bị, thiết kế không cho xuất khóa | Có thể được sao lưu/đồng bộ bảo vệ qua nhiều thiết bị |
| Dùng trên thiết bị mới | Cần đăng ký credential khác hoặc dùng thiết bị chứa khóa | Có thể có credential sau đồng bộ/khôi phục |
| Lợi ích | Giảm bề mặt sao chép khóa nếu phần cứng thực thi không xuất | Thuận tiện, giảm mất quyền truy cập khi đổi/mất thiết bị |
| Rủi ro chính | Mất thiết bị, cần dự phòng; nguy cơ thiết bị bị chiếm | Bảo mật tài khoản đồng bộ, quy trình phục hồi, thiết bị được liên kết |
| Proof of possession | Chứng minh khả năng dùng key của authenticator đó | Chứng minh khả năng dùng key; **không mặc định chỉ một thiết bị đang có bản sao** |
| Assurance | Phụ thuộc phần cứng, giao thức, UV và policy | Phụ thuộc bảo vệ hệ sinh thái, UV và các yêu cầu assurance |

**Đồng bộ không có nghĩa private key bị gửi rõ đến RP.** Thao tác đồng bộ là cơ chế quản trị credential của hệ sinh thái; RP vẫn xác minh chữ ký bằng public key. Nhưng khả năng xuất/đồng bộ ảnh hưởng nhận định về **khóa không thể xuất (non-exportability)** và mức tin cậy.

Theo NIST SP 800-63B-4, một số authenticator có khóa đồng bộ có thể được sử dụng trong bối cảnh **AAL2** khi đáp ứng các yêu cầu liên quan, nhưng **không mặc nhiên đạt AAL3**: AAL3 có yêu cầu chặt hơn, gồm bảo vệ khóa chống xuất, chống phishing và các đặc tính khác. Không tự kết luận AAL chỉ từ tên “passkey”, “security key” hoặc “biometric”.

### 9.1. Dùng passkey giữa các thiết bị

Một người có thể dùng authenticator trên điện thoại để xác thực phiên đang bắt đầu trên máy tính qua **cơ chế cross-device** mà hệ sinh thái hỗ trợ. Giao diện có thể sử dụng mã QR hoặc cơ chế xác lập kết nối gần. **Mã QR chỉ là một thành phần hỗ trợ thiết lập luồng**, không tự là bằng chứng sở hữu khóa; RP vẫn phải xác minh WebAuthn assertion và chính sách đăng nhập.

Luôn yêu cầu người dùng nhận biết đúng dịch vụ và ngữ cảnh; không suy luận QR, Bluetooth hoặc việc hai thiết bị ở gần tự thay thế kiểm tra cryptographic credential.

### 9.2. Sign counter không phải bộ đếm chắc chắn cho mọi passkey

Một số authenticator cung cấp `signCount` tăng dần, có thể hỗ trợ phát hiện bất thường. Tuy nhiên, có authenticator không hỗ trợ counter hoặc trả 0; credential đồng bộ giữa nhiều thiết bị có thể có ngữ nghĩa counter không tăng tuyến tính.

Do vậy, một counter bất thường **có thể là tín hiệu rủi ro**, không phải kết luận chắc chắn khóa đã bị nhân bản; RP cần xử lý đúng đặc tả và chính sách, tránh tự động khóa mọi người dùng passkey hợp lệ.

## 10. Đánh giá mức bảo đảm xác thực

**Authentication Assurance Level (AAL)** theo NIST nói về mức tin cậy của quy trình xác thực hoàn chỉnh. Bằng chứng sở hữu khóa là một thành phần quan trọng nhưng **không đủ tự quyết định AAL**.

| Mức bảo đảm | Cách diễn giải liên quan | Điều không được suy luận |
| --- | --- | --- |
| **AAL1** | Có thể chấp nhận một yếu tố theo các điều kiện áp dụng | Chữ ký public key tự động tương đương MFA |
| **AAL2** | Cần bằng chứng của **hai loại yếu tố** thông qua phương thức chấp nhận được | Có UV hoặc hai màn hình là đủ cho mọi yêu cầu AAL2 |
| **AAL3** | Yêu cầu cao hơn với cryptographic authenticator, key protection, phishing resistance và quy định liên quan | Mọi passkey hay khóa bảo mật đều đạt AAL3 |

Ví dụ minh họa, **chưa phải chứng nhận đạt AAL**:

- **Khóa ký challenge không yêu cầu UV, dùng riêng:** có thể là single-factor cryptographic authentication.
- **Mật khẩu + khóa ký challenge:** có thể là MFA nhờ kiến thức và sở hữu; vẫn cần kiểm tra các yêu cầu AAL2 liên quan.
- **Authenticator giữ khóa + PIN/sinh trắc cục bộ có UV:** có thể là multi-factor cryptographic authenticator.
- **Passkey đồng bộ có UV:** có thể cung cấp MFA theo chính sách nhưng không tự thỏa yêu cầu khóa không thể xuất của AAL3.

**User Verification không bằng identity proofing**: một người vượt PIN/vân tay của thiết bị không đồng nghĩa dịch vụ đã xác minh danh tính pháp lý ở mức chứng thực danh tính nhất định. Cần tách *Identity Assurance Level (IAL)* với *Authentication Assurance Level (AAL)*.

## 11. Mô hình đe dọa: private key an toàn chưa đủ cho toàn hệ thống

| Mối đe dọa | Khâu bị tác động | Rủi ro | Kiểm soát phòng thủ |
| --- | --- | --- | --- |
| Đối tượng tấn công đăng ký khóa của mình vào tài khoản người khác | **Enrollment** | Có public key giả ràng buộc đúng account trong DB | Xác thực lại/step-up, bảo vệ thay yếu tố, thông báo, audit |
| Khóa riêng bị lấy/sao chép từ môi trường không an toàn | **Authenticator/credential store** | Có thể ký như credential hợp lệ | Hardware key protection, quản lý đồng bộ, thu hồi credential |
| Chấp nhận challenge cũ hoặc không kiểm tra challenge | **Verifier** | Replay assertion | Challenge mới, hạn dùng và quản lý trạng thái tiêu thụ |
| Kiểm tra chữ ký nhưng bỏ qua RP ID/origin | **Verifier** | Đánh mất bảo đảm ràng buộc với dịch vụ | Xác minh đầy đủ WebAuthn origin/RP ID |
| Chỉ kiểm UP trong khi yêu cầu UV | **Verifier/policy** | Người giữ khóa nhưng không được xác minh vẫn có thể dùng | Kiểm tra UV thực tế; từ chối assertion thiếu UV |
| Chấp nhận credential ID không gắn đúng tài khoản | **Credential binding** | Xác thực nhầm chủ tài khoản | Ràng buộc credential/userHandle và account |
| Endpoint bị xâm nhập trong lúc đăng nhập | **Client/session** | Có thể thực hiện yêu cầu hoặc lấy phiên sau đăng nhập | Bảo vệ endpoint, giới hạn phiên, step-up |
| Cookie hoặc access token bị đánh cắp | **Session** | Người khác dùng quyền sau MFA | Cookie/TLS/timeout/revocation, kiểm soát quyền mỗi yêu cầu |
| Recovery cho xóa passkey bằng kiểm tra yếu | **Recovery** | Vượt qua authenticator mạnh | Quy trình khôi phục tương xứng, đa kênh, nhật ký và cảnh báo |
| Khóa bị mất, không có authenticator dự phòng | **Availability** | Chủ tài khoản bị khóa | Dự phòng, thu hồi và recovery được thiết kế từ trước |

### 11.1. “Chữ ký đúng” nhưng tài khoản vẫn có thể bị chiếm

Nếu một đối tượng khác **thêm khóa của mình** vào tài khoản qua help desk yếu, họ có thể tạo **chữ ký hoàn toàn hợp lệ** trong các lần đăng nhập sau. Đây không phải lỗi toán học của mật mã mà là lỗi **đăng ký và ràng buộc khóa**.

Tương tự, nếu session cookie bị lấy sau đăng nhập, người có cookie có thể truy cập theo quyền phiên mà không cần ký thêm challenge. Việc dùng public-key authentication **không tự biến tất cả session thành khóa ràng buộc với thiết bị**.

### 11.2. Chống phishing không bằng chống mọi dạng lừa đảo

WebAuthn đúng giúp ngăn kiểu **đánh cắp bằng chứng rồi dùng cho website khác** vì có ràng buộc với RP/origin. Nhưng người dùng vẫn có thể bị lừa:

- Đăng ký một credential mới cho đối tượng khác nếu UI và chính sách thiếu bảo vệ.
- Cấp quyền truy cập thông qua tính năng chia sẻ/ủy quyền ngoài luồng xác thực.
- Thực hiện thao tác nhạy cảm sau khi đăng nhập hợp lệ nhưng hiểu sai nội dung.
- Tiết lộ thông tin recovery, hoặc bị kẻ khác chiếm phiên trên thiết bị.

Do đó, bên cạnh bảo mật xác thực cần kiểm soát **ủy quyền, ý định giao dịch, bảo mật phiên và phản ứng sự cố**.

## 12. Vòng đời credential: từ tạo khóa đến thu hồi

Một hệ thống vận hành an toàn cần quản lý credential như một tài sản có vòng đời:

```mermaid
flowchart LR
    A["Đăng ký và liên kết public key"] --> B["Credential hoạt động"]
    B --> C["Xác thực challenge và kiểm tra policy"]
    C --> B
    B --> D["Thêm khóa dự phòng / thay thiết bị"]
    D --> B
    B --> E["Mất thiết bị, nghi lộ hoặc thay đổi quyền"]
    E --> F["Thu hồi credential"]
    F --> G["Xác minh lại và đăng ký credential mới"]
```

**Các kiểm soát tối thiểu:**

1. **Đăng ký:** xác thực đủ mạnh cho chủ tài khoản, ghi nhận nguồn thay đổi và kiểm tra public key thuộc credential đáp ứng chính sách.
2. **Sử dụng:** xác minh chữ ký, challenge, origin/RP ID, account binding và UV/UP.
3. **Dự phòng:** hỗ trợ đăng ký nhiều authenticator theo giới hạn hợp lý; không buộc người dùng dùng một đường recovery yếu khi mất thiết bị.
4. **Thu hồi:** cho phép xóa credential đã mất và từ chối mọi assertion tiếp theo dùng credential đó.
5. **Thông báo:** báo cho chủ tài khoản khi có thay đổi credential, đặc biệt với tài khoản đặc quyền.
6. **Quản lý phiên:** sau mất thiết bị hoặc sự kiện nghiêm trọng, đánh giá việc thu hồi phiên/token hiện có; xóa public key không tự kết thúc mọi session.
7. **Audit:** ghi actor, thời điểm, loại thay đổi, credential ID ở mức cần thiết; không ghi private key, PIN, biometric template.

Khôi phục tài khoản phải cân bằng **khả năng truy cập** và **mức bảo đảm**. Không được biến thao tác “xóa tất cả passkey, thêm khóa mới” thành đường bỏ qua yêu cầu xác thực mạnh mà dịch vụ công bố.

## 13. Đối chiếu với các phương thức xác thực khóa công khai khác

| Phương thức | Có proof of possession không? | Điểm khác cần nhớ |
| --- | --- | --- |
| **WebAuthn/FIDO2** | Có, bằng chữ ký của credential private key | Ràng buộc RP ID/origin/challenge, UP/UV, đăng ký credential theo RP |
| **SSH public-key authentication** | Có, client chứng minh quyền dùng SSH private key | Không có các trường origin/RP ID như WebAuthn; chính sách keys/host trust riêng |
| **Mutual TLS (mTLS)** | Có thể chứng minh quyền dùng private key của client certificate | Cần PKI, tin cậy certificate, kiểm tra danh tính và ủy quyền riêng |
| **OAuth sender-constrained tokens (mTLS/DPoP)** | Có bằng chứng sử dụng khóa liên quan đến token theo giao thức | Ràng buộc token với bên sử dụng, không tự thay thế đăng nhập/MFA người dùng |
| **TOTP/HOTP** | Chứng minh kiểm soát OTP authenticator dựa trên secret chia sẻ | Không phải chữ ký public key; verifier có thông tin bí mật dùng kiểm tra mã |
| **Password** | Chứng minh kiến thức về secret theo giao thức password | Verifier thường cần lưu password verifier; không có chữ ký private key của client |

Không được coi **tất cả hệ thống dùng chữ ký số** là tương đương về phishing resistance hoặc AAL. Chính sách nhận diện dịch vụ, lưu private key, tính mới của bằng chứng, kiểm tra chủ thể và ràng buộc phiên khác nhau theo giao thức.

## 14. Checklist thiết kế/verifier

| Nhóm kiểm tra | Câu hỏi bắt buộc |
| --- | --- |
| **Key generation** | Private key được tạo/quản lý ở đâu; có export hoặc sync được không; chính sách bảo vệ phù hợp chưa? |
| **Enrollment** | Ai được thêm credential; có yêu cầu xác thực lại; account binding có thể bị thay trái phép không? |
| **Public key store** | Credential ID/public key được lưu và bảo vệ toàn vẹn như thế nào? |
| **Challenge** | Có đủ ngẫu nhiên, thời hạn, gắn request/phiên, ngăn replay và xử lý cạnh tranh không? |
| **Cryptographic verification** | Kiểm tra chữ ký trên đúng byte, đúng thuật toán, đúng public key chưa? |
| **RP/origin binding** | Origin, RP ID hash và ngữ cảnh client có được so khớp theo chính sách không? |
| **UP/UV** | Backend yêu cầu và kiểm tra các thuộc tính cần thiết không? |
| **Account binding** | User handle, credential ID và tài khoản có khớp nhất quán không? |
| **Counter/metadata** | Có xử lý authenticator không hỗ trợ signCount và passkey sync hợp lý không? |
| **Assurance** | AAL được xác định bằng toàn bộ yêu cầu, không chỉ bằng cờ UV hay tên thiết bị chưa? |
| **Session** | Có tái sinh phiên lúc đăng nhập, giới hạn lifetime, bảo vệ cookie/token, step-up và revocation? |
| **Recovery** | Mất/đổi khóa, khôi phục và xóa yếu tố có chống social engineering không? |
| **Privacy** | RP có tránh thu thập biometric/raw identifiers hoặc attestation không cần thiết? |

### 14.1. Các lỗi thiết kế thường gặp

| Ngộ nhận | Cách sửa |
| --- | --- |
| “Có public key thì khỏi cần kiểm tra đăng ký.” | Public key phải được **ràng buộc đáng tin** với đúng tài khoản. |
| “Chữ ký hợp lệ là đủ cấp phiên.” | Còn challenge, origin, RP ID, credential/account, flags và policy. |
| “Private key không đến server nên không thể chiếm tài khoản.” | Enrollment/recovery/session vẫn có thể bị lạm dụng. |
| “Touch nghĩa là vân tay, vậy đã MFA.” | Touch thường là UP, không tự là UV hay yếu tố sinh trắc. |
| “Passkey nào cũng bị khóa cứng vào một máy.” | Có passkey **đồng bộ** và credential **gắn thiết bị**. |
| “Passkey đồng bộ không thể chống phishing.” | Ràng buộc RP/origin của WebAuthn vẫn có; bảo vệ khóa và assurance cần đánh giá riêng. |
| “Có UV=true tức đạt AAL3.” | AAL3 còn yêu cầu cryptography và bảo vệ khóa chặt hơn. |
| “Không có signCount tăng nghĩa chắc chắn bị sao chép.” | Counter có thể không hỗ trợ hoặc khác ngữ nghĩa trên credential đồng bộ. |
| “RP nên lưu mẫu vân tay để kiểm tra chữ ký.” | RP kiểm tra **public-key assertion**, không cần lưu biometric template. |
| “Mỗi lần tải trang phải ký lại challenge.” | Phiên có vòng đời riêng; bảo vệ cookie/token và step-up khi cần. |

## 15. Ma trận kiểm thử phòng thủ

Các ca sau dành cho **tài khoản lab và môi trường được ủy quyền**; chúng mô tả điều kiện kiểm tra và kết quả mong đợi, không hướng dẫn tấn công hệ thống thật.

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **K1** | Credential mới được đăng ký qua luồng hợp lệ | Public key/credential ID gắn đúng tài khoản và chính sách |
| **K2** | Thử thêm khóa mới khi phiên thiếu quyền/reauthentication | Bị từ chối hoặc bắt step-up phù hợp |
| **A1** | Assertion với chữ ký đúng, challenge hiện hành | Chỉ chấp nhận nếu **mọi kiểm tra còn lại** đạt |
| **A2** | Chữ ký không khớp public key đã lưu | Từ chối |
| **A3** | Assertion dùng challenge cũ/đã tiêu thụ | Từ chối replay |
| **A4** | Origin hoặc RP ID hash không thuộc dịch vụ hợp lệ | Từ chối |
| **A5** | Credential ID của tài khoản khác | Không xác thực nhầm chủ tài khoản |
| **A6** | Policy yêu cầu UV nhưng assertion không có UV | Từ chối dù chữ ký đúng |
| **A7** | Chỉ UP, không UV, trong luồng cho phép one-factor | Áp chính sách one-factor; không gắn nhãn MFA sai |
| **A8** | Credential đã bị thu hồi | Không cho dùng public key cũ để đăng nhập |
| **A9** | Hai request cạnh tranh dùng một challenge | Không cấp thành công trái phép nhiều lần |
| **A10** | Credential đồng bộ có counter không tăng như loại khác | Xử lý theo chính sách và loại authenticator; không suy kết luận sai |
| **S1** | Đã đăng nhập bằng WebAuthn rồi session bị thu hồi | Session/token bị từ chối sau thu hồi |
| **R1** | Mất thiết bị, dùng recovery được phê duyệt | Chủ tài khoản phục hồi hợp lệ; không hạ mức bảo vệ tùy tiện |

**Đánh giá cả response và trạng thái lưu thực tế**: credential được gắn cho ai, challenge đã bị tiêu thụ chưa, session nào được cấp, credential bị thu hồi có còn được sử dụng không. Chỉ nhìn thông báo “Authentication successful” trên giao diện chưa chứng minh chính sách được thực thi.

## 16. Bài tập tình huống

### Bài tập 1 — Chứng minh quyền dùng private key

Hãy mô tả bằng lời vì sao RP có thể xác minh chữ ký bằng public key mà không nhận private key. Phân biệt điều được chứng minh (**quyền dùng khóa**) với điều chưa chứng minh (**danh tính pháp lý hoặc quyền phê duyệt giao dịch**).

### Bài tập 2 — Hai credential, một tài khoản

Một người có khóa bảo mật rời và passkey trên điện thoại, đều được đăng ký cho cùng một tài khoản. Vẽ sơ đồ cách RP lưu hai `credential_id`/public keys và chọn public key đúng khi xác thực. Giải thích vì sao không dùng public key của khóa A để kiểm tra chữ ký của khóa B.

### Bài tập 3 — Chữ ký đúng nhưng đăng nhập phải thất bại

Một assertion có chữ ký đúng nhưng `origin` không thuộc RP, hoặc challenge đã được dùng trước đó. Hãy nêu lý do RP phải từ chối trong từng trường hợp và thuộc tính bảo mật được bảo vệ.

### Bài tập 4 — UP khác UV

So sánh: (a) khóa cần chạm để ký, không có PIN; (b) khóa yêu cầu PIN cục bộ trước khi ký; (c) mật khẩu tài khoản cộng khóa chỉ chạm. Phân loại **bằng chứng sở hữu, UP, UV và số loại yếu tố** ở mỗi trường hợp.

### Bài tập 5 — Passkey đồng bộ

Một người đổi điện thoại nhưng vẫn có thể dùng passkey sau khi khôi phục từ hệ sinh thái đồng bộ. Điều đó nói gì về khả năng lưu giữ private key? Vì sao **vẫn có thể có proof of possession**, nhưng không nên kết luận khóa nằm duy nhất trong phần cứng của điện thoại cũ?

### Bài tập 6 — Đăng ký trái phép

Một website dùng WebAuthn đúng, nhưng chức năng “thêm khóa” cho phép một session cũ không cần xác thực lại. Hãy nêu đường rủi ro chiếm tài khoản, rồi đề xuất bước step-up, cảnh báo và revocation.

### Bài tập 7 — Kiểm thử verifier

Thiết kế ít nhất sáu ca kiểm thử gồm chữ ký sai, challenge cũ, origin sai, credential của tài khoản khác, thiếu UV khi bắt buộc và credential đã thu hồi. Mỗi ca cần ghi điều kiện, kết quả mong đợi và chứng cứ không nhạy cảm.

### Bài tập 8 — Xem xét assurance

So sánh một khóa rời không yêu cầu UV, một passkey có UV và một credential đồng bộ có UV. Giải thích vì sao chỉ biết loại khóa, cờ UV hoặc hình thức thiết bị **chưa đủ** để kết luận đạt AAL2/AAL3; liệt kê các yếu tố cần đánh giá tiếp.

### Câu hỏi tự đánh giá

1. Public key khác private key ở mục đích và quyền quản lý thế nào?
2. Chữ ký số chứng minh điều gì, và không chứng minh điều gì?
3. Vì sao RP phải bảo vệ tính toàn vẹn của public key đã đăng ký dù khóa đó không bí mật?
4. Hai giai đoạn đăng ký và xác thực khác nhau ở điểm nào?
5. `credential_id` được dùng để làm gì?
6. Challenge mới giúp chống kiểu tấn công nào?
7. Trong assertion WebAuthn, những dữ liệu nào được kết hợp để xác minh chữ ký?
8. Vì sao phải kiểm tra `origin` và RP ID hash ngoài chữ ký?
9. Khác biệt giữa UP và UV ảnh hưởng kết luận MFA như thế nào?
10. Vì sao passkey đồng bộ không đồng nghĩa private key đã được gửi cho RP?
11. Sign counter có đủ để kết luận credential bị nhân bản không?
12. Một session bị đánh cắp sau WebAuthn có nghĩa thuật toán chữ ký đã bị phá không?

## 17. Gợi ý đáp án và tiêu chí đánh giá

**Bài 1:** Authenticator tạo chữ ký bằng private key; RP kiểm tra bằng public key đã lưu. Kết quả hợp lệ chứng minh khả năng sử dụng credential key tương ứng trên dữ liệu hiện tại, không tự chứng minh chủ thể có danh tính pháp lý cụ thể hoặc đã phê duyệt thao tác nghiệp vụ.

**Bài 3:** Chữ ký đúng **không bù được challenge cũ hoặc origin sai**. Challenge cũ tạo rủi ro replay; origin/RP ID không khớp làm mất ràng buộc bằng chứng với dịch vụ dự kiến.

**Bài 4:** (a) quyền kiểm soát khóa + UP, thường một yếu tố sở hữu; (b) quyền kiểm soát khóa + PIN kích hoạt cục bộ có thể cung cấp UV, từ đó có thể là multi-factor authenticator; (c) mật khẩu kiến thức + khóa sở hữu có thể là MFA dù khóa chỉ có UP.

**Bài 5:** Syncable passkey cho phép cùng credential có thể được sử dụng trên nhiều thiết bị theo cơ chế đồng bộ được bảo vệ. RP vẫn kiểm tra chữ ký bằng public key, nhưng không được suy ra private key **không thể xuất** hoặc chỉ có trên một phần cứng duy nhất.

**Bài 6:** Một session cũ bị chiếm có thể thêm khóa của đối tượng tấn công, tạo ra những lần đăng nhập sau với chữ ký mật mã hoàn toàn hợp lệ. Cần step-up khi thêm yếu tố, quản trị phiên, thông báo và khả năng thu hồi.

**Bài 8:** AAL phụ thuộc tổ hợp yếu tố, loại authenticator, bảo vệ private key, user verification, phishing resistance, giao thức và chính sách vòng đời. Một passkey có UV không tự là AAL3, đặc biệt nếu private key có thể đồng bộ.

**Tiêu chí tự chấm:** Một câu trả lời đạt yêu cầu phải phân biệt **khóa công khai/khóa bí mật**, **quá trình đăng ký/đăng nhập**, **bằng chứng mật mã/UP/UV**, **ràng buộc với RP**, và **mức bảo đảm toàn hệ thống**. Không chỉ trả lời “có chữ ký đúng là an toàn”.

## 18. Tổng kết

**Xác thực bằng khóa công khai** cho phép một authenticator chứng minh **quyền kiểm soát private key** bằng cách ký dữ liệu yêu cầu, trong khi dịch vụ chỉ cần **public key đã ràng buộc đúng tài khoản** để xác minh. Để bằng chứng có giá trị, mỗi lần xác thực phải gắn với **challenge mới, đúng dịch vụ và đúng credential**, thay vì chấp nhận một chữ ký hợp lệ ngoài ngữ cảnh.

Trong FIDO2/WebAuthn, điều này còn cần kiểm tra **origin, RP ID, UP/UV theo chính sách và tình trạng credential**. Sở hữu khóa không tự là đa yếu tố; một PIN/sinh trắc cục bộ có thể đóng vai trò yếu tố kích hoạt cho authenticator đa yếu tố, còn một passkey đồng bộ vẫn dùng mật mã public key nhưng có đặc tính bảo vệ khóa khác credential gắn phần cứng.

Kiến trúc an toàn vì vậy phải nối liền **đăng ký đáng tin → bằng chứng chữ ký đúng ngữ cảnh → phiên được bảo vệ → quản lý mất/đổi/thu hồi credential**. Chính chuỗi kiểm soát này, chứ không phải tên “passkey” hay một màn hình đăng nhập, quyết định mức tin cậy thực sự.

### Tài liệu tham khảo

- [W3C — Web Authentication Level 2](https://www.w3.org/TR/webauthn-2/): đăng ký credential, assertion, dữ liệu ký, challenge, origin, RP ID và xác minh phía RP.
- [W3C — Web Authentication Level 3](https://www.w3.org/TR/webauthn-3/): các nội dung và cập nhật WebAuthn, cần đối chiếu trạng thái phiên bản áp dụng.
- [FIDO Alliance — FIDO2 overview](https://fidoalliance.org/fido2/): vai trò WebAuthn và CTAP.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): mô hình credential và trải nghiệm passkey.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): yêu cầu về authenticators và xác thực.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): single-factor/multi-factor cryptographic authenticators, activation secrets.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): điều kiện AAL và phishing resistance.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): bảo vệ đăng nhập và vòng đời tài khoản.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): quản trị yếu tố, recovery, phương thức chống phishing.
