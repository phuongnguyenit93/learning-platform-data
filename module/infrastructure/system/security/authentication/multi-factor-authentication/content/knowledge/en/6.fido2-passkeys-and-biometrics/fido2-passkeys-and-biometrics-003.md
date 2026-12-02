# Challenge, origin và RP ID trong khả năng chống lừa đảo

Một trang giả có thể sao chép gần như toàn bộ hình thức của website đăng nhập thật. Nếu người dùng phải đọc mã OTP rồi tự nhập, kẻ tấn công có thể lừa họ đưa mã còn hiệu lực vào trang giả và chuyển tiếp ngay đến dịch vụ thật. **FIDO2/WebAuthn** dùng cơ chế khác: authenticator chứng minh quyền kiểm soát **khóa riêng đã đăng ký** bằng chữ ký mật mã, trong khi **challenge**, **web origin** và **Relying Party ID (RP ID)** ràng buộc phản hồi với một lần xác thực và phạm vi website cụ thể.

Đây là nền tảng của **khả năng chống phishing** (*phishing resistance*): không có một mã bí mật ngắn mà người dùng đọc được để đưa sang trang khác. Tuy nhiên, ràng buộc đó chỉ được bảo đảm khi **trình duyệt/authenticator hoạt động đúng và máy chủ xác minh đầy đủ**. Một RP bỏ kiểm tra origin hoặc cho phép mọi subdomain có thể làm yếu mô hình bảo vệ.

Bài thuộc chương **FIDO2, passkey và sinh trắc học**, trong module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION** với mục tiêu *hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan*. Kiến thức trình bày ở mức **an toàn thông tin tổng quát**, không phụ thuộc ngôn ngữ lập trình, framework hay sản phẩm.

**Mục tiêu học tập:** người học có thể phân biệt ba thành phần challenge–origin–RP ID, đọc được ý nghĩa các dữ liệu trong phản hồi WebAuthn, mô tả vì sao trang giả khó chuyển tiếp bằng chứng xác thực như OTP, nhận diện lỗi thiết kế ở verifier, và kiểm tra một luồng passkey từ đăng ký tới thu hồi.

## 1. Ba ràng buộc, ba câu hỏi

| Thành phần | Câu hỏi cần trả lời | Ví dụ | Giá trị bảo mật |
| --- | --- | --- | --- |
| **Challenge** | Bằng chứng này có thuộc **lần xác thực đang chờ** không? | Dãy byte ngẫu nhiên do máy chủ tạo | Ngăn phát lại phản hồi cũ, ràng buộc đúng ceremony |
| **Origin** | Trình duyệt thực hiện WebAuthn ở **website nào**? | **https://login.example.com** | Phân biệt trang thật với trang ở host/scheme/port khác |
| **RP ID** | Credential được phép sử dụng trong **phạm vi dịch vụ** nào? | **example.com** | Giới hạn phạm vi khóa và cho phép kiểm tra **rpIdHash** |

**Challenge không tự xác minh origin. Origin không thay thế challenge. RP ID cũng không tự chứng minh một người cụ thể vừa đăng nhập.** Phải kiểm các ràng buộc cùng lúc và kết hợp chữ ký, tài khoản, credential ID, trạng thái authenticator và chính sách bảo đảm.

Các thuật ngữ nền:

- **Relying Party (RP):** dịch vụ dựa vào kết quả WebAuthn để xác thực người dùng.
- **Authenticator:** khóa FIDO riêng, nền tảng bảo mật trên điện thoại/máy tính hoặc cơ chế lưu passkey.
- **Credential:** cặp khóa gắn với RP và thông tin đăng ký cần thiết, thường có **credential ID**.
- **User presence (UP):** authenticator ghi nhận thao tác hiện diện như chạm khóa; không đồng nghĩa nhận diện người dùng.
- **User verification (UV):** authenticator đã kiểm tra người dùng qua PIN, sinh trắc học hoặc cơ chế được chấp nhận.
- **Passkey:** credential dựa trên FIDO/WebAuthn, có thể gắn thiết bị hoặc được đồng bộ tùy mô hình.

**RP ID không phải địa chỉ IP của người dùng.** Nó là tên miền dịch vụ được dùng để ràng buộc credential.

## 2. Cấu trúc một lượt đăng nhập WebAuthn

Trong luồng đăng nhập điển hình:

1. Người dùng chủ động mở **origin** của dịch vụ.
2. RP phát một **challenge** mới và ghi lại ngữ cảnh dự kiến.
3. Trình duyệt yêu cầu authenticator thực hiện WebAuthn **get**, với **RP ID** phù hợp.
4. Authenticator tìm credential thuộc RP ID, yêu cầu người dùng chạm/xác minh nếu chính sách yêu cầu.
5. Authenticator ký dữ liệu liên quan tới **challenge, origin, RP ID**.
6. RP kiểm tra chữ ký cùng tất cả ràng buộc; chỉ khi đạt mới cấp phiên.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Trình duyệt
    participant A as Authenticator
    participant S as Máy chủ RP
    U->>S: Bắt đầu đăng nhập
    S->>S: Tạo challenge mới, lưu ngữ cảnh
    S-->>B: Challenge và RP ID
    B->>A: Yêu cầu assertion cho RP ID
    A->>U: Chạm / PIN / sinh trắc nếu cần
    U->>A: Xác minh cục bộ
    A-->>B: Authenticator data và chữ ký
    B-->>S: Client data, credential ID, chữ ký
    S->>S: Kiểm challenge, origin, RP ID, public key, flags
    S-->>U: Cấp phiên khi toàn bộ kiểm tra đạt
~~~

**WebAuthn** là thành phần web của FIDO2. **CTAP** hỗ trợ giao tiếp giữa client và authenticator trong những mô hình cần thiết. Người dùng không phải tự nhập một chữ ký vào form như cách nhập OTP.

## 3. Challenge: chống phát lại và nhầm phiên

Challenge là **dữ liệu ngẫu nhiên do RP tạo cho một lần thực hiện** (*ceremony*), dùng để chứng minh phản hồi không phải kết quả cũ bị đem dùng lại.

Một challenge đúng cần:

- Được tạo bằng **bộ sinh ngẫu nhiên an toàn mật mã**, đủ entropy; thông thường nên dùng **ít nhất 16 byte ngẫu nhiên** theo hướng dẫn áp dụng.
- **Mới** cho mỗi yêu cầu đăng ký hoặc đăng nhập, không phải timestamp hoặc ID tăng dần dễ đoán.
- Có **thời hạn**, chỉ được dùng trong luồng đang chờ.
- Được liên kết với đúng **mục đích, tài khoản hoặc credential, phiên/ngữ cảnh** theo cách verifier quản lý.
- Bị đánh dấu **đã tiêu thụ** khi chấp nhận thành công; không tái sử dụng.
- Được xử lý an toàn trước **yêu cầu đồng thời**, không để hai phản hồi cùng được chấp nhận với một challenge.

Ví dụ trạng thái khái niệm ở server:

~~~text
ceremony_id: login-a84...
type: webauthn.get
challenge: <16 byte ngẫu nhiên hoặc nhiều hơn>
expected_rp_id: example.com
allowed_origins:
  - https://login.example.com
expires_at: <mốc giới hạn>
status: pending

Sau khi xác minh hợp lệ:
  pending -> consumed
Nếu hết hạn hoặc hủy:
  pending -> expired / canceled
~~~

Đây là **mô hình logic**, không phải cấu trúc bắt buộc của một SDK.

**Challenge không cần là một bí mật được người dùng giấu.** Nó đi tới client trong luồng hợp lệ; kẻ tấn công biết challenge vẫn không thể tự tạo chữ ký bằng khóa riêng của người dùng. Điều thiết yếu là **không đoán trước được khi chưa phát hành, không tái sử dụng, kiểm đúng và hết hạn**.

### Challenge giải quyết được gì?

- Chữ ký từ lần đăng nhập hôm qua **không hợp với challenge mới**.
- Phản hồi của phiên A **không được dùng** cho phiên B.
- Phản hồi tới sau khi challenge hết hạn **phải bị từ chối**.

**Challenge không tự tạo khả năng chống phishing**: một trang giả có thể tìm cách chuyển tiếp challenge từ dịch vụ thật. Vì vậy còn cần kiểm origin và RP ID.

## 4. Origin: địa chỉ website ở tầng trình duyệt

Web origin là bộ ba **scheme + host + port**, không phải toàn bộ URL.

| URL được mở | Origin | Nhận xét |
| --- | --- | --- |
| **https://login.example.com/sign-in** | **https://login.example.com** | Đường dẫn không thuộc origin |
| **https://login.example.com/profile** | **https://login.example.com** | Cùng origin với trang đăng nhập |
| **https://app.example.com/** | **https://app.example.com** | Khác origin vì host khác |
| **https://login.example.com:8443/** | **https://login.example.com:8443** | Khác origin vì port |
| **http://login.example.com/** | **http://login.example.com** | Khác origin vì scheme |
| **https://login.example.net/** | **https://login.example.net** | Miền khác, origin khác |

WebAuthn yêu cầu **secure context**, thường là HTTPS. **localhost** có thể được các trình duyệt cho phép trong môi trường phát triển theo quy tắc secure contexts, nhưng **không được xem đó là lý do tin mọi HTTP origin trong production**.

Trình duyệt tạo **clientDataJSON** chứa origin và các trường khác:

~~~json
{
  "type": "webauthn.get",
  "challenge": "<challenge đã mã hóa Base64URL>",
  "origin": "https://login.example.com",
  "crossOrigin": false
}
~~~

Mẫu JSON chỉ minh họa cấu trúc dữ liệu, không phải phản hồi hoàn chỉnh. Trình duyệt kiểm soát **origin của ceremony**, không phải một trường văn bản do trang web tự do gán theo ý muốn.

**Verifier phải kiểm chính xác origin bên trong clientDataJSON đã được chữ ký bảo vệ**, thay vì chỉ tin URL do client báo, HTTP Referer, header Origin hoặc tên logo.

### Khác biệt giữa origin và đường dẫn

Một assertion được tạo tại **https://app.example.com** không tự chứng minh người dùng đồng ý với **/transfer-money**, **/admin/grant-role** hay một đường dẫn nghiệp vụ bất kỳ. Vì origin không gồm path, hệ thống cần **ràng buộc riêng cho hành động nhạy cảm** khi cần xác nhận giao dịch hoặc quyền.

## 5. RP ID: định danh miền của dịch vụ

**Relying Party ID (RP ID)** thông thường là **tên miền**, không chứa **https://**, port hoặc path.

Ví dụ:

~~~text
Trang đăng nhập: https://login.example.com
RP ID:          example.com
~~~

Trong quy tắc web thông thường, RP ID phải phù hợp với **tên miền hiệu lực của origin hoặc một hậu tố miền hợp lệ**; không thể tự chọn một miền không liên quan hay public suffix thuần như **com**.

| Origin | RP ID | Phân tích |
| --- | --- | --- |
| **https://login.example.com** | **login.example.com** | Phù hợp host |
| **https://login.example.com** | **example.com** | Có thể hợp lệ theo quy tắc suffix |
| **https://app.example.com** | **example.com** | Có thể dùng chung phạm vi credential |
| **https://attacker.example.net** | **example.com** | Không hợp lệ theo quy tắc mặc định |
| **https://login.example.com** | **example.net** | Không hợp lệ theo quy tắc mặc định |
| **https://login.example.com** | **com** | Không dùng public suffix này như RP ID thông thường |

Một số khả năng **related origins** được tiêu chuẩn và trình duyệt hỗ trợ ở những phiên bản nhất định; phải cấu hình/kiểm tra theo cơ chế hỗ trợ chính thức. **Không được suy ra có thể dùng tùy ý một RP ID trên mọi domain.**

### RP ID ảnh hưởng credential thế nào?

Authenticator sử dụng thông tin RP ID để tìm/cho phép credential và cung cấp **rpIdHash** trong dữ liệu xác thực:

~~~text
rpIdHash = SHA-256("example.com")
~~~

RP kiểm tra **rpIdHash** nhận được với hash của **RP ID mà chính nó mong đợi**. Giá trị này cũng nằm trong phần được ký khi tạo assertion.

**RP ID và origin liên quan nhưng không đồng nhất.** RP ID miền cha có thể bao phủ nhiều subdomain; **máy chủ vẫn phải chọn origin cụ thể nào thực sự được tin**.

## 6. Điều gì thực sự được ký?

Trong **authentication assertion**, các phần chính là:

- **clientDataJSON:** có **type = webauthn.get**, challenge, origin và ngữ cảnh như crossOrigin.
- **authenticatorData:** có **rpIdHash**, cờ UP/UV và các thuộc tính authenticator liên quan.
- **credential ID:** giúp RP tìm khóa công khai đã lưu.
- **signature:** do khóa riêng của credential tạo ra, để RP kiểm bằng khóa công khai.

Sơ đồ khái niệm:

~~~text
clientDataHash = SHA-256(clientDataJSON_bytes)

signedBytes = authenticatorData_bytes || clientDataHash

signature = Sign(credentialPrivateKey, signedBytes)

Verify(credentialPublicKey, signedBytes, signature) == true
~~~

Dấu **||** nghĩa là nối byte. Dữ liệu được ký bao gồm **authenticatorData** chứa RP ID hash và hash của **clientDataJSON** chứa origin/challenge. Chữ ký ràng buộc cả hai phần này với **khóa riêng đã đăng ký**.

**Không tự tạo lại JSON text** rồi lấy hash với thứ tự trường khác để kiểm chữ ký. Dùng byte gốc từ phản hồi và thư viện WebAuthn được kiểm chứng, vì chi tiết cấu trúc/encoding/giao thức phức tạp.

### Vì sao nó khác OTP?

**OTP nhập tay** là một giá trị có thể đọc và chuyển cho người khác. Một mã hợp lệ có thể được chuyển tiếp ngay khi chưa dùng.

**WebAuthn** không đưa người dùng một chuỗi chữ ký để đọc và gõ lại. Authenticator ký cho **credential, challenge và ngữ cảnh dịch vụ**. Trang giả khác origin/RP ID không thể đơn giản phát một ô nhập rồi thu “mã WebAuthn” để sử dụng như OTP.

## 7. Đăng ký passkey: khởi tạo ranh giới tin cậy

Đăng ký credential (*registration*) cũng là một ceremony WebAuthn, với **type = webauthn.create**.

Các bước cần có:

1. Người dùng được phép đăng ký một authenticator mới sau mức xác minh phù hợp.
2. RP tạo **challenge đăng ký**, thiết lập RP ID và yêu cầu chính sách.
3. Trình duyệt gửi yêu cầu tạo credential cho authenticator.
4. Authenticator tạo cặp khóa, trả public key/credential ID và dữ liệu registration.
5. RP kiểm **challenge, type, origin, rpIdHash, UP/UV theo chính sách**, dữ liệu khóa công khai và những thuộc tính cần thiết.
6. RP xử lý **attestation** khi chính sách yêu cầu, sau đó lưu credential gắn với **đúng tài khoản**.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Trình duyệt
    participant A as Authenticator
    participant S as RP
    U->>S: Yêu cầu thêm passkey
    S->>S: Kiểm quyền đăng ký và tạo challenge
    S-->>B: Registration options
    B->>A: Tạo credential cho RP ID
    A->>U: Yêu cầu UP/UV theo chính sách
    U->>A: Xác minh
    A-->>B: Credential và registration response
    B-->>S: clientDataJSON + attestationObject
    S->>S: Kiểm origin, challenge, RP ID, key, flags
    S->>S: Lưu public key và liên kết tài khoản
~~~

**Attestation** có thể cung cấp thông tin về loại/nguồn authenticator khi được cấu hình và tin cậy phù hợp. Nó **không thay thế** kiểm origin/challenge/RP ID và không bắt buộc phải kiểm định danh nhà sản xuất cho mọi passkey.

Nếu kẻ tấn công chiếm được phiên rồi **tự đăng ký credential của họ**, những lần đăng nhập sau có thể có chữ ký hợp lệ về mặt kỹ thuật. Vì vậy, **thêm/xóa passkey, quản lý recovery và phiên hiện có** cũng phải có step-up, thông báo và kiểm toán tương xứng rủi ro.

## 8. Đăng nhập: checklist của verifier

Đối với một assertion đăng nhập, RP phải kiểm tra tối thiểu:

1. **Challenge** trùng với yêu cầu đang chờ, còn hạn, đúng mục đích; xử lý dùng một lần an toàn.
2. **clientDataJSON.type = webauthn.get**.
3. **clientDataJSON.origin** thuộc **danh sách origin cụ thể được phép** trong luồng này.
4. **crossOrigin** và **topOrigin** khi hiện diện/áp dụng thỏa chính sách iframe và nguồn gốc.
5. **authenticatorData.rpIdHash** trùng **SHA-256(RP ID mong đợi)**.
6. **credential ID** thực sự thuộc credential còn hiệu lực; ràng buộc với **tài khoản phù hợp**.
7. **signature** hợp lệ dưới **public key đã đăng ký** và thuật toán được cho phép.
8. **UP/UV flags** đáp ứng yêu cầu tương ứng; không chỉ tin option phía client.
9. Trạng thái credential, userHandle và các extension/counter liên quan được xử lý đúng.
10. Sau khi đạt mọi yêu cầu mới **cấp phiên**, rồi quản lý phiên theo chính sách truy cập.

### Vì sao account binding đặc biệt quan trọng?

Với **discoverable credential/passkey**, người dùng có thể không nhập tên tài khoản trước. Hệ thống phải phân giải danh tính dựa trên **credential đã đăng ký và thông tin được kiểm chứng**, thay vì tin một trường username hoặc userHandle do client tự khai mà không đối chiếu.

**Không coi chữ ký hợp lệ của một tài khoản khác là đủ** để đăng nhập vào tài khoản đang được yêu cầu.

### Sign counter có phải chứng cứ tuyệt đối?

Không. Counter có thể hỗ trợ phát hiện một số bất thường hoặc nguy cơ sao chép credential trong những authenticator phù hợp. Nhưng **nhiều passkey đồng bộ và authenticator hợp lệ có counter bằng 0 hoặc không tăng theo cách dự đoán đơn giản**. Không được kết luận gian lận chỉ vì counter bằng 0, và cũng không dùng counter tốt để thay kiểm challenge/origin/chữ ký.

## 9. Vì sao trang giả khác miền khó chuyển tiếp bằng chứng WebAuthn?

Giả sử:

~~~text
Dịch vụ thật: https://login.example.com
RP ID thật:   example.com

Trang giả:    https://login-example.com.attacker.test
Origin giả:   https://login-example.com.attacker.test
~~~

Với OTP, người dùng có thể gõ mã vào trang giả; mã có thể bị chuyển tiếp.

Với WebAuthn thông thường:

- Trang giả có **origin riêng**.
- Trình duyệt không cho trang giả tùy tiện yêu cầu credential với **RP ID = example.com** do không thỏa quan hệ miền mặc định.
- Nếu trang giả yêu cầu RP ID của chính nó, credential của RP thật không nằm trong phạm vi đó.
- RP thật phải kiểm **origin và rpIdHash**; một assertion cho dịch vụ khác không được chấp nhận.
- Phản hồi cũ của người dùng không qua được **challenge mới**.

~~~mermaid
flowchart TD
    A[Trang giả khác miền mở WebAuthn] --> B{RP ID yêu cầu hợp lệ với origin giả?}
    B -- Không --> C[Trình duyệt chặn thao tác]
    B -- Có, RP ID của trang giả --> D[Không có credential của RP thật]
    C --> E[Không tạo được assertion hợp lệ cho RP thật]
    D --> E
~~~

Đây là **phishing resistance theo giao thức**, khác với việc chỉ đặt cảnh báo “Đừng chia sẻ OTP”.

**Không có nghĩa không thể chiếm tài khoản bằng bất kỳ cách nào.** Endpoint bị xâm nhập, phiên đã bị đánh cắp, XSS trên origin thật, enrollment/recovery yếu hoặc lừa phê duyệt hành động sau đăng nhập vẫn cần lớp bảo vệ riêng.

## 10. Cạm bẫy subdomain: RP ID hợp lệ không có nghĩa origin đáng tin

Đây là lỗi dễ bị bỏ sót nếu RP ID được đặt ở **miền cha**.

~~~text
RP ID:                    example.com

Origin được phép:
  https://login.example.com
  https://app.example.com

Origin không được phép:
  https://preview.example.com
  https://untrusted.example.com
~~~

Một trang tại **https://untrusted.example.com** **có thể** yêu cầu credential với RP ID **example.com** theo quy tắc tên miền, vì nó nằm dưới miền cha. Điều này **không có nghĩa RP nên chấp nhận origin đó**.

Nếu verifier chỉ kiểm:

~~~text
rpIdHash = SHA-256("example.com")
signature hợp lệ
~~~

nhưng **không kiểm origin chính xác**, nó có thể chấp nhận assertion phát sinh từ subdomain vốn không được RP tin cậy.

**Cách đúng:** phải kiểm **cả rpIdHash lẫn clientDataJSON.origin**; từ chối **https://untrusted.example.com** dù RP ID hash và chữ ký có vẻ hợp lệ.

### Vì sao wildcard nguy hiểm?

Một quy tắc cho mọi origin **https://*.example.com** có thể vô tình tin:

- Môi trường preview/staging hoặc site thử.
- Subdomain do khách hàng tự đăng nội dung.
- Trang của nhà cung cấp bên ngoài.
- Subdomain cấu hình sai, bỏ quên hoặc bị chiếm.
- Trang có XSS hoặc vòng đời bảo mật không tương đương trang đăng nhập.

Chia sẻ RP ID giữa nhiều ứng dụng là một **quyết định tin cậy miền cha**. Danh sách origin cụ thể cần được review tương tự cấu hình bảo mật của dịch vụ.

**Cookie Domain, RP ID và origin allowlist là ba cơ chế khác nhau.** Không suy ra origin WebAuthn đáng tin chỉ vì một cookie được thiết kế chia sẻ cho nhiều subdomain.

## 11. Kiểm origin chính xác, không chỉ so chuỗi

| Cách kiểm tra sai | Vì sao sai? | Biện pháp |
| --- | --- | --- |
| Origin chứa chuỗi **example.com** | **example.com.attacker.test** vẫn có thể chứa chuỗi đó | Phân tích origin và so khớp danh sách hợp lệ |
| Chỉ kiểm **rpIdHash** | Có thể nhận subdomain thuộc cùng RP ID nhưng không được tin | Kiểm origin riêng |
| Cho phép mọi subdomain mặc định | Mở rộng trust sang trang bị chiếm/thử nghiệm | Allowlist cụ thể |
| Bỏ scheme hoặc port khi so khớp | Có thể nhầm HTTP/HTTPS hoặc origin trên port khác | Kiểm đúng web origin |
| Chỉ tin HTTP header Origin/Referer | Không thay bằng chứng nằm trong dữ liệu được ký | Kiểm **clientDataJSON.origin** |
| Bỏ qua cross-origin iframe | Có thể chấp nhận ngữ cảnh nhúng trái chính sách | Kiểm crossOrigin/topOrigin khi liên quan |
| Để localhost trong production | Tăng bề mặt trust ngoài chủ đích | Tách môi trường dev/prod |
| Chấp nhận origin từ tham số do client tự cung cấp | Cho phép client quyết định policy của server | Server cấu hình expected origins độc lập |

WebAuthn hỗ trợ một số ngữ cảnh iframe/related origins **theo quy tắc và khả năng trình duyệt cụ thể**. Chỉ bật khi thực sự cần và có kiểm chứng; không bỏ kiểm tra nguồn gốc để “sửa lỗi đăng nhập”.

## 12. Sinh trắc, PIN, UP và UV là các trục bổ sung

Một passkey có thể yêu cầu **vân tay, nhận diện khuôn mặt hoặc PIN cục bộ** trước khi authenticator ký challenge.

Các khái niệm khác nhau:

- **Kiểm soát khóa riêng:** bằng chứng sở hữu/kiểm soát credential đã đăng ký.
- **UP (user presence):** người dùng có thao tác hiện diện; ví dụ chạm khóa.
- **UV (user verification):** authenticator đã xác minh người dùng bằng PIN, sinh trắc hoặc cơ chế phù hợp.

**Website thông thường không cần nhận vân tay thô hoặc PIN** để xác minh WebAuthn; nó nhận phản hồi mật mã và kiểm các cờ trong authenticatorData.

Một triển khai gửi **userVerification: required** trong yêu cầu nhưng **không kiểm flag UV ở phản hồi** là chưa xác minh thực sự điều kiện mà chính sách đòi hỏi.

### Passkey có mặc nhiên là MFA?

Không nên kết luận chỉ dựa vào từ “passkey”:

- Authenticator có **kiểm soát khóa và UV phù hợp** có thể đáp ứng một phương án xác thực nhiều yếu tố.
- Authenticator chỉ yêu cầu **UP** chưa chắc thỏa chính sách có thêm một yếu tố kiến thức/sinh trắc học.
- Mức bảo đảm còn tùy thuộc bảo vệ khóa, đồng bộ, khả năng xuất credential, enrollment và recovery.

**Challenge/origin/RP ID** trả lời *phản hồi có thuộc đúng lần xác thực và dịch vụ không*. **UV** trả lời *authenticator đã xác minh người dùng tại chỗ chưa*. Không thể dùng một nhóm kiểm tra để thay nhóm còn lại.

## 13. Passkey gắn thiết bị và passkey đồng bộ

Một credential passkey có thể được giữ tại một authenticator hoặc được **đồng bộ qua nhiều thiết bị** nhờ cơ chế bảo vệ của hệ sinh thái. Cũng có những luồng dùng **thiết bị khác gần đó** làm authenticator.

Dù được sử dụng theo mô hình nào, verifier vẫn phải kiểm **challenge, origin, rpIdHash, chữ ký và chính sách UV/UP**. Tính năng đồng bộ **không tự làm mất khả năng chống phishing theo origin**, nhưng có thể ảnh hưởng:

- Ai được thêm thiết bị mới vào hệ sinh thái.
- Khóa được sao lưu, mã hóa, phục hồi và di chuyển ra sao.
- Khả năng dùng credential từ thiết bị đã mất hoặc bị chiếm.
- Cách thu hồi phiên và credential.
- Yêu cầu đặc biệt của tổ chức đối với **device-bound credentials**.
- Chính sách UV và tài khoản recovery của nền tảng lưu passkey.

**Không đánh đồng passkey đồng bộ với OTP có thể đọc và gõ lại.** Rủi ro đồng bộ liên quan tới vòng đời khóa và tài khoản quản lý khóa, còn assertion vẫn dùng chữ ký ràng buộc dịch vụ.

## 14. Khả năng chống phishing không phải phòng vệ toàn diện

| Rủi ro | WebAuthn xử lý thế nào? | Kiểm soát bổ sung |
| --- | --- | --- |
| Website giả khác origin | Khó dùng credential RP thật để ký hợp lệ cho website giả | Origin allowlist, quản trị domain |
| Replay assertion cũ | Challenge mới khiến phản hồi cũ không hợp lệ | TTL, tiêu thụ một lần |
| XSS trên origin thật | Origin vẫn là origin thật; WebAuthn không tự xóa XSS | CSP, chống XSS, kiểm soát script |
| Chiếm cookie/token phiên | MFA bảo vệ bước đăng nhập, không tự thu hồi phiên bị lấy | Cookie/token protection, giới hạn phiên, thu hồi |
| Malware trên endpoint | Khóa có thể vẫn được bảo vệ nhưng dữ liệu sau đăng nhập có thể bị đọc/sửa | Endpoint security, quản lý quyền |
| Enrollment trái phép | Credential attacker tự đăng ký có thể xác thực hợp lệ | Step-up khi thêm passkey, audit và thông báo |
| Recovery yếu | Đường khôi phục có thể bỏ qua phương thức mạnh | Recovery tương xứng mức bảo đảm |
| OAuth consent phishing | Đăng nhập mạnh không ngăn cấp quyền ứng dụng lạ | Review apps/scopes/grants |
| Chuyển tiền sau đăng nhập | Chữ ký đăng nhập không tự gắn với nội dung giao dịch | Transaction authorization và hậu kiểm |
| Subdomain cùng RP ID | rpIdHash có thể giống nhau | Kiểm origin allowlist cụ thể |

**Origin không chứa đường dẫn hoặc nội dung giao dịch.** Đăng nhập thành công tại **https://app.example.com** không tự có nghĩa người dùng đã đồng ý với mọi hành động bên trong ứng dụng. Hành động nhạy cảm cần **ràng buộc nội dung và step-up** khi phù hợp.

## 15. Ma trận kiểm thử phía server

Kiểm thử bằng **tài khoản, credential và môi trường được phép**, không lấy passkey của người dùng thật hoặc thu thập mã bí mật.

| Test case | Dữ liệu đưa vào | Kết quả mong đợi |
| --- | --- | --- |
| Happy path | Challenge mới; origin, RP ID, chữ ký, UV đúng | Chấp nhận nếu các chính sách khác đạt |
| Challenge sai | Khác yêu cầu pending | Từ chối |
| Challenge đã hết hạn | Phản hồi sau TTL | Từ chối |
| Challenge đã tiêu thụ | Replay assertion đã được chấp nhận | Từ chối |
| Hai phản hồi đồng thời một challenge | Race condition | Không cấp hai kết quả hợp lệ do dùng lại |
| Type không đúng | **webauthn.create** ở luồng **get** | Từ chối |
| Origin trang giả | **https://login-example.com.attacker.test** | Từ chối |
| Origin đúng miền nhưng không allowlist | **https://preview.example.com** | Từ chối dù rpIdHash đúng |
| Origin khác scheme/port | Không trùng origin đã duyệt | Từ chối |
| RP ID hash sai | Hash khác RP ID mong đợi | Từ chối |
| Chữ ký sai | Không hợp public key của credential | Từ chối |
| Credential của tài khoản khác | Account binding không phù hợp | Từ chối |
| Credential đã thu hồi | ID không còn hiệu lực | Từ chối |
| UV thiếu | Policy yêu cầu UV nhưng flag không có | Từ chối |
| crossOrigin/topOrigin ngoài chính sách | Ngữ cảnh iframe lạ | Từ chối |
| Passkey đồng bộ hợp lệ | Chữ ký, RP ID, origin, UV đúng; counter có thể 0 | Không mặc định từ chối chỉ vì counter |
| Origin dev trong production | **localhost** hoặc origin thử không được duyệt | Từ chối |
| Fallback yếu hơn policy | Chuyển sang OTP cho tài khoản bắt buộc phishing-resistant | Không cho vượt cổng bảo đảm |

**Kiểm thử cả hai phía:** trình duyệt chuẩn có thể chặn yêu cầu RP ID sai ngay từ client, nhưng **server vẫn phải xử lý phản hồi không hợp lệ** thay vì mặc định mọi client đều tuân thủ.

Chú ý giữ bằng chứng phiên bản thư viện WebAuthn, cấu hình origin/RP ID, loại challenge, các lý do từ chối và kết quả cấp phiên. **Không lưu khóa riêng, PIN, mẫu sinh trắc học hoặc dữ liệu nhạy cảm không cần thiết trong log.**

## 16. Tình huống phân tích

### Tình huống A — Trang giả khác miền

Người dùng được dẫn tới **https://login-example.com.attacker.test**, trong khi credential đăng ký cho **example.com**.

**Phân tích:** origin khác, RP ID không phù hợp theo quy tắc mặc định. Trình duyệt không cho yêu cầu credential thật theo RP ID ngoài phạm vi; máy chủ vẫn cần kiểm origin/RP ID và chữ ký.

### Tình huống B — Subdomain preview cùng miền cha

Dịch vụ có RP ID **example.com** nhưng chỉ cho phép origin **https://login.example.com**. Một trang preview tại **https://preview.example.com** được vận hành bởi bên ngoài.

**Phân tích:** trình duyệt có thể coi RP ID miền cha là hợp lệ với origin preview; **server phải từ chối origin preview** nếu chưa được duyệt.

### Tình huống C — Replay phản hồi đã thành công

Một phản hồi assertion được lưu lại rồi gửi lại sau khi phiên đầu tiên đã cấp.

**Phân tích:** challenge đã tiêu thụ và không còn là yêu cầu pending. Nếu phản hồi vẫn được chấp nhận, cần kiểm tra quản lý challenge và race conditions.

### Tình huống D — Có PIN nhưng UV flag không đạt

Client yêu cầu UV nhưng dữ liệu xác thực trả về không cho thấy điều kiện UV được đáp ứng.

**Phân tích:** server không được chỉ tin option đã gửi. Phải từ chối khi chính sách yêu cầu UV.

### Tình huống E — Credential đúng chữ ký nhưng sai tài khoản

RP nhận assertion hợp lệ của credential đã đăng ký với tài khoản X trong luồng yêu cầu xác thực tài khoản Y.

**Phân tích:** phải kiểm account/credential binding. Chữ ký hợp lệ của X không cấp quyền cho Y.

### Tình huống F — Đăng nhập mạnh, enrollment yếu

Một người có khóa FIDO nhưng bộ phận hỗ trợ cho phép thêm khóa mới bằng câu hỏi bí mật.

**Phân tích:** attacker có thể đăng ký credential của họ rồi đăng nhập hợp lệ về mặt WebAuthn. Cần bảo vệ **enrollment và recovery** theo mức bảo đảm tương xứng.

### Tình huống G — WebAuthn đúng nhưng phiên bị lấy cắp

Một người dùng đăng nhập hợp lệ; sau đó attacker lấy được cookie phiên qua lỗ hổng khác.

**Phân tích:** origin/RP ID không tự bảo vệ phiên đang tồn tại. Cần kiểm soát cookie, token, thời hạn, thu hồi và step-up hành động quan trọng.

## 17. Bài tập tự đánh giá

**Bài 1.** Với URL **https://app.example.com:8443/account**, hãy chỉ ra origin, host, scheme, port và giải thích vì sao path không nằm trong origin.

**Bài 2.** Challenge được tạo từ timestamp và lưu vô thời hạn. Chỉ ra các vấn đề và thiết kế lại vòng đời đúng.

**Bài 3.** Vì sao chữ ký trên **authenticatorData || SHA-256(clientDataJSON)** bảo vệ được cả rpIdHash lẫn origin/challenge?

**Bài 4.** RP ID là **example.com**. Trình duyệt tại **https://attacker.example.net** có thể yêu cầu credential đó theo quy tắc mặc định không? Giải thích.

**Bài 5.** Cũng RP ID **example.com** nhưng origin là **https://preview.example.com**. Khi nào trình duyệt có thể cho phép yêu cầu, và vì sao server vẫn phải kiểm allowlist?

**Bài 6.** Server kiểm chữ ký và rpIdHash nhưng bỏ kiểm origin. Nêu một tình huống tấn công thiết kế mà lỗi này tạo ra.

**Bài 7.** Server yêu cầu **userVerification: required** nhưng không kiểm UV flag. Tại sao như vậy chưa đủ?

**Bài 8.** Một passkey đồng bộ có sign counter bằng 0. Có thể mặc định kết luận bị sao chép trái phép không? Các kiểm tra nào vẫn bắt buộc?

**Bài 9.** Người dùng đã đăng nhập bằng WebAuthn và được yêu cầu chuyển tiền. Vì sao login origin binding không thay thế kiểm tra người nhận/số tiền?

**Bài 10.** Dịch vụ khôi phục tài khoản bằng câu hỏi cá nhân rồi tự cho thêm passkey. Hãy đề xuất biện pháp bảo vệ vòng đời credential.

### Định hướng đáp án

- Origin là **scheme + host + port**; RP ID là **miền dịch vụ**, không có scheme/port/path.
- Challenge phải **mới, khó đoán, còn hạn, đúng ngữ cảnh và chỉ dùng một lần**.
- **clientDataJSON** mang challenge/origin/type; **authenticatorData** mang rpIdHash/flags; chữ ký bảo vệ hai thành phần.
- Trang giả **khác miền** không thể đơn giản dùng RP ID của dịch vụ thật; **subdomain cùng miền cha** vẫn cần kiểm origin cụ thể.
- **UV, account binding, enrollment/recovery** không được bỏ qua chỉ vì chữ ký hợp lệ.

## 18. Checklist thiết kế và vận hành

- [ ] RP ID hợp lệ, không chứa scheme/port/path và có chủ sở hữu rõ.
- [ ] Origin allowlist gồm các origin **cụ thể đã phê duyệt**, không tự wildcard mọi subdomain.
- [ ] Origin phát triển/thử nghiệm không lọt vào cấu hình production.
- [ ] Challenge đủ ngẫu nhiên, riêng từng ceremony, có thời hạn và được tiêu thụ một lần.
- [ ] Có xử lý đồng thời để tránh chấp nhận hai phản hồi cho cùng challenge.
- [ ] Server kiểm **type, challenge, origin và cross-origin context** khi cần.
- [ ] Server kiểm **rpIdHash** đúng RP ID mong đợi.
- [ ] Server kiểm **signature** bằng public key của credential đã đăng ký.
- [ ] Credential ID, userHandle, account và trạng thái thu hồi được đối chiếu đúng.
- [ ] Kiểm UP/UV theo yêu cầu thật, không chỉ tin option phía client.
- [ ] Registration có kiểm đầy đủ và chỉ cho người đủ quyền thêm passkey.
- [ ] Có quy trình thông báo, thu hồi credential và recovery an toàn.
- [ ] Passkey đồng bộ và device-bound được đánh giá theo rủi ro cụ thể.
- [ ] Phương thức fallback không phá yêu cầu bảo đảm của tài khoản quan trọng.
- [ ] HTTPS, quản lý phiên/token và bảo vệ ứng dụng khỏi XSS được áp dụng.
- [ ] Giao dịch/hành động nhạy cảm có xác minh và ràng buộc nội dung khi cần.
- [ ] Thư viện WebAuthn/verifier được duy trì, pin phiên bản và kiểm thử.
- [ ] Test có cả challenge sai, origin sai, subdomain không tin, RP ID hash sai, chữ ký sai, UV thiếu và sai account.
- [ ] Log chỉ ghi metadata cần thiết, không lưu khóa riêng, PIN hay dữ liệu sinh trắc.

## 19. Kết luận

**Challenge, origin và RP ID** tạo nên ba ràng buộc bổ sung nhau:

- **Challenge:** *Đúng lần xác thực hiện tại hay phản hồi cũ?*
- **Origin:** *Đúng website thực hiện thao tác hay trang giả?*
- **RP ID:** *Đúng phạm vi dịch vụ và credential đã đăng ký hay không?*

Trong WebAuthn, những thông tin đó được bảo vệ bằng **chữ ký của khóa riêng** và được RP xác minh theo **chính sách server-side**. Chính sự ràng buộc với đúng dịch vụ — không phải việc đăng nhập trông tiện lợi hay không cần mật khẩu — tạo ra khả năng **chống phishing** khác biệt so với OTP nhập tay.

Giới hạn quan trọng nhất: **RP ID miền cha có thể bao phủ nhiều subdomain, nhưng máy chủ chỉ nên tin những origin đã được phê duyệt**. Ngoài ra, phishing resistance không thay thế bảo vệ enrollment, recovery, phiên và giao dịch.

**Ghi nhớ:** *WebAuthn chống lừa đảo nhờ chữ ký gắn với challenge và đúng dịch vụ; nếu verifier bỏ kiểm origin, RP ID hoặc challenge, lợi ích thiết kế có thể bị suy giảm.*

### Tài liệu định hướng

- **W3C Web Authentication (WebAuthn) — Levels 2/3:** thuật ngữ, RP ID, origin, clientDataJSON, authenticatorData và thuật toán kiểm tra.
- **FIDO Alliance — FIDO2 và passkeys:** khóa công khai/riêng, authenticator, user presence và user verification.
- **NIST Digital Identity Guidelines (SP 800-63B):** mức bảo đảm, phishing resistance, quản lý phiên và vòng đời authenticator.
- **OWASP Authentication và Multifactor Authentication Cheat Sheets:** thiết kế MFA, recovery, quản lý phiên và chống bypass.

Khi triển khai một dịch vụ thật, cần đối chiếu phiên bản hiện hành của **WebAuthn, thư viện verifier, trình duyệt và chính sách tổ chức**; bài học cung cấp khung đánh giá an toàn thông tin, không thay thế kiểm thử và thẩm định một hệ thống cụ thể.
