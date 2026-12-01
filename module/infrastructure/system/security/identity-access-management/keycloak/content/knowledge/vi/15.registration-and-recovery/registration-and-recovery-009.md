# Application-Initiated Actions và yêu cầu xác thực lại

Một ứng dụng đã tích hợp Keycloak thường có các nút như **Đổi mật khẩu**, **Thiết lập OTP** hoặc **Quản lý phương thức đăng nhập**. Ứng dụng cần đưa người dùng đến đúng chức năng của nền tảng danh tính, sau đó nhận họ quay lại mà không tự thu thập credential hay tự xây toàn bộ màn hình quản trị tài khoản.

**Application-Initiated Actions**, viết tắt là **AIA**, phục vụ hành trình đó. Tuy nhiên, đưa người dùng tới một action và chứng minh người dùng vừa xác thực đủ mạnh là hai yêu cầu khác nhau. Nếu chỉ dựa vào việc trình duyệt quay lại, ứng dụng có thể cho phép một thao tác nhạy cảm dù người dùng đã hủy action, đổi sang tài khoản khác hoặc chỉ được nhận diện bằng phiên SSO cũ.

Bài học thuộc chương **Đăng ký và khôi phục** của `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`. Nội dung tập trung vào giao thức và thiết kế bảo mật dùng chung cho ứng dụng web, thiết bị di động và backend, không phụ thuộc Java hay Spring.

## 1. AIA giải quyết bài toán gì?

AIA cho phép client yêu cầu một action trên Keycloak thông qua hành trình đăng nhập OIDC. Tham số đặc thù của Keycloak là `kc_action`; ví dụ `kc_action=UPDATE_PASSWORD`. Người dùng có thể đang có phiên SSO trước khi bắt đầu. Cơ chế này dành cho OIDC client, không phải phần mở rộng dùng chung cho cả OIDC và SAML. [Hướng dẫn AIA của Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_application_initiated_actions).

Ví dụ nghiệp vụ:

1. Người dùng đang ở trang bảo mật của nền tảng học tập.
2. Họ bấm **Đổi mật khẩu**.
3. Ứng dụng bắt đầu một authorization request có yêu cầu action tương ứng.
4. Keycloak thực hiện authentication flow và chính sách liên quan.
5. Người dùng hoàn thành hoặc hủy action.
6. Trình duyệt quay về callback của client.
7. Client xử lý phản hồi và cập nhật giao diện theo kết quả thực tế.

AIA giúp giữ thao tác quản lý credential trong miền danh tính. Mật khẩu mới, mã OTP hoặc thao tác với khóa bảo mật không cần đi qua biểu mẫu do ứng dụng nghiệp vụ tự tạo.

Điều này cũng tránh một thiết kế dễ sai: ứng dụng tự hỏi mật khẩu của người dùng rồi gửi đến Admin API để đổi credential. Một client nghiệp vụ thông thường không cần đặc quyền quản trị toàn realm để cung cấp nút **Đổi mật khẩu**.

## 2. Phân biệt AIA với các cơ chế gần giống

| Cơ chế | Ai khởi phát? | Mục tiêu chính | Điểm cần nhớ |
|---|---|---|---|
| Required action áp dụng cho tài khoản | Quản trị viên, chính sách hoặc điều kiện tài khoản | Hoàn thành yêu cầu còn thiếu | Có thể xuất hiện dù ứng dụng không yêu cầu AIA |
| AIA | Client thông qua trình duyệt người dùng | Mở một action được hỗ trợ trong hành trình OIDC | Client phải xử lý trường hợp hủy hoặc không đạt điều kiện |
| Account Console | Người dùng vào khu vực tự quản trị tài khoản | Quản lý hồ sơ và credential | Phù hợp khi cần nhiều chức năng quản trị tài khoản |
| Thư thực hiện action | Quy trình quản trị hoặc hỗ trợ được cấp quyền | Gửi liên kết thực hiện action | Có vòng đời action token và yêu cầu bảo vệ liên kết |
| Xác thực lại thuần túy | Client hoặc chính sách bảo mật | Lấy bằng chứng xác thực đủ mới | Không nhất thiết cần thực hiện một required action |
| Step-up authentication | Chính sách theo ngữ cảnh hoặc thao tác | Đạt mức bảo đảm cao hơn | Không đồng nhất với đăng nhập lại bằng cùng một yếu tố |

Nếu chỉ cần người dùng xác thực lại trước khi thay đổi tài khoản nhận thanh toán, không nhất thiết phải mở action đổi mật khẩu. Ngược lại, nếu người dùng muốn đổi mật khẩu, việc có một ID token mới chưa chứng minh mật khẩu đã được thay.

AIA cũng không phải quyền phân quyền mới. Một người dùng hoàn thành action vẫn cần quyền thực hiện chức năng nghiệp vụ ở ứng dụng đích.

## 3. Luồng hoạt động và các ranh giới tin cậy

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as Ứng dụng
    participant K as Keycloak
    participant I as IdP ngoài nếu có
    U->>A: Chọn chức năng bảo mật
    A->>A: Tạo giao dịch OIDC và lưu yêu cầu
    A->>K: Authorization request + kc_action
    K->>K: Chạy browser flow và kiểm tra phiên
    opt Cần xác thực tại IdP ngoài
        K->>I: Chuyển tiếp yêu cầu theo cấu hình
        I-->>K: Kết quả xác thực
    end
    K->>U: Yêu cầu xác thực lại hoặc thực hiện action
    U->>K: Hoàn tất hoặc hủy
    K-->>A: Redirect về callback
    A->>K: Đổi authorization code theo giao thức
    K-->>A: Token response
    A->>A: Kiểm tra giao dịch, token và điều kiện nghiệp vụ
    A-->>U: Hiển thị kết quả phù hợp
```

Có ba ranh giới cần bảo vệ:

- **Ứng dụng → Keycloak:** yêu cầu có đúng client, realm, action và callback không?
- **Keycloak → ứng dụng:** phản hồi có thuộc giao dịch mà ứng dụng đã bắt đầu không?
- **Ứng dụng → API nghiệp vụ:** bằng chứng thu được có đủ để cho phép thao tác đang chờ không?

Trình duyệt là phương tiện vận chuyển, không phải nguồn chính sách đáng tin cậy. Người dùng hoặc phần mềm can thiệp trình duyệt có thể sửa tham số URL. Vì vậy, ứng dụng cần nhớ yêu cầu ban đầu trong giao dịch được bảo vệ và kiểm tra kết quả khi quay về.

## 4. Chuẩn bị realm và client

Trước khi cung cấp nút AIA, cần kiểm tra các điều kiện sau trong môi trường thử nghiệm:

1. Action tồn tại trong phiên bản Keycloak đang triển khai và hỗ trợ cách khởi phát dự kiến.
2. Action được bật cho realm liên quan.
3. Client có cấu hình OIDC Authorization Code flow phù hợp.
4. Callback nằm trong danh sách redirect URI đã cho phép.
5. Authentication flow có thể xử lý người dùng cục bộ, người dùng qua IdP và chính sách MFA liên quan.
6. Ứng dụng có đường xử lý hủy, lỗi và tài khoản thay đổi.

Không cần đặt action làm mặc định cho mọi người dùng chỉ để mở action bằng AIA. **Khả dụng**, **áp dụng mặc định** và **được client yêu cầu** là các trạng thái khác nhau.

Sử dụng danh sách action cho phép ở phía ứng dụng. Ví dụ, một màn hình chỉ hỗ trợ đổi mật khẩu không nên lấy tên action tùy ý từ query parameter rồi đưa thẳng vào authorization request. Các action có tham số hoặc tác động mạnh cần quy trình riêng; không nên suy ra tên action và định dạng từ nhãn hiển thị.

Đối với một sản phẩm cần đầy đủ chức năng hồ sơ, credential, liên kết IdP và phiên, Account Console có thể giảm lượng logic mà ứng dụng phải tự duy trì. AIA phù hợp khi cần một hành trình cụ thể và có cách quay lại rõ ràng.

## 5. Tạo yêu cầu AIA

### 5.1. Hình dạng authorization request

Ví dụ sau mô tả cấu trúc một yêu cầu đổi mật khẩu. Dòng được tách để dễ đọc; trong thực tế đây là một URL được thư viện OIDC tạo và mã hóa đúng cách:

```text
https://id.example.com/realms/learning/protocol/openid-connect/auth
  ?client_id=learning-web
  &response_type=code
  &scope=openid
  &redirect_uri=https%3A%2F%2Flearn.example.com%2Foidc%2Fcallback
  &state=<gia-tri-ngau-nhien-gan-voi-giao-dich>
  &nonce=<gia-tri-ngau-nhien-gan-voi-giao-dich>
  &code_challenge=<S256-cua-code-verifier>
  &code_challenge_method=S256
  &kc_action=UPDATE_PASSWORD
  &max_age=120
```

`max_age=120` thể hiện giới hạn tuổi xác thực mà client yêu cầu cho hành trình này. Nó không có nghĩa “token sống 120 giây”. Thời hạn token và độ mới của việc xác thực là hai đại lượng riêng.

Dùng thư viện OIDC phù hợp để quản lý giao dịch, PKCE, nonce, code exchange và token validation. Không tự tạo URL bằng cách nối chuỗi với dữ liệu chưa kiểm soát. Địa chỉ issuer và authorization endpoint phải đến từ cấu hình tin cậy hoặc discovery của issuer đã cho phép.

Authorization Code flow cần bảo vệ khỏi đánh cắp hoặc chèn code; PKCE và việc ràng buộc giao dịch với trình duyệt là các biện pháp quan trọng. Callback cũng cần có cơ chế chống CSRF phù hợp. [OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html).

Không chuyển thẳng người dùng đến các đường dẫn nội bộ kiểu `login-actions` được sao chép từ thanh địa chỉ. Các URL đó phụ thuộc giao dịch và trạng thái của Keycloak; điểm bắt đầu tích hợp phải là giao thức được hỗ trợ.

### 5.2. Ví dụ với Keycloak JavaScript adapter

Đoạn mã này giả định adapter đã được khởi tạo với cấu hình client đúng và hành trình Authorization Code có PKCE:

```javascript
async function openPasswordChange(keycloak) {
  await keycloak.login({
    action: "UPDATE_PASSWORD",
    maxAge: 120,
    redirectUri: "https://learn.example.com/oidc/callback"
  });
}
```

Tên tùy chọn của adapter là `action` và `maxAge`; tham số giao thức tương ứng có tên `kc_action` và `max_age`. Lời gọi bắt đầu redirect, không phải một lời gọi API trả về xác nhận mật khẩu đã đổi. Kết quả cần được xử lý sau khi trình duyệt quay lại và adapter hoàn tất xử lý callback. [Tài liệu Keycloak JavaScript adapter](https://www.keycloak.org/securing-apps/javascript-adapter).

Ứng dụng di động cần dùng cơ chế authorization qua trình duyệt hệ thống phù hợp với nền tảng. Không mở một biểu mẫu nhúng có quyền đọc credential chỉ để làm hành trình giống ứng dụng web.

## 6. Yêu cầu xác thực lại: tuổi phiên khác tuổi xác thực

Một phiên có thể tồn tại nhiều giờ, trong khi thao tác nhạy cảm yêu cầu người dùng vừa xác thực trong vài phút gần đây. Ba loại thời gian thường bị nhầm:

| Đại lượng | Ý nghĩa | Có chứng minh người dùng vừa xác thực không? |
|---|---|---|
| Thời điểm tạo hoặc gia hạn phiên ứng dụng | Vòng đời phiên tại ứng dụng | Không tự chứng minh |
| `iat` của token | Thời điểm phát hành token | Không; token mới có thể dựa trên xác thực cũ |
| `auth_time` | Thời điểm xác thực được issuer công bố | Là dữ liệu để đánh giá độ mới sau khi token được kiểm tra hợp lệ |

Refresh token có thể tạo access token mới mà người dùng không tương tác. Vì vậy, “vừa refresh token” không đồng nghĩa “vừa nhập lại yếu tố xác thực”.

### 6.1. `max_age` và `prompt=login`

`max_age` giới hạn thời gian tính từ lần xác thực chủ động theo OIDC. Khi yêu cầu có `max_age`, ID token phải chứa `auth_time`. `prompt=login` yêu cầu nhà cung cấp xác thực thực hiện xác thực lại; `max_age=0` có ý nghĩa tương đương về yêu cầu xác thực chủ động. [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

Lựa chọn có thể là:

- Cho phép xác thực trong hai phút gần đây: dùng `max_age=120` và kiểm tra độ mới khi quay về.
- Yêu cầu xác thực lại cho từng hành trình: dùng chính sách phù hợp cùng `max_age=0` hoặc `prompt=login`.
- Chỉ kiểm tra phiên một cách im lặng: đây là mục đích khác, không đáp ứng một hành trình bắt buộc tương tác.

Với `max_age=0`, việc xác thực không thể hoàn tất và được truyền về client trong đúng thời gian bằng không. Ứng dụng cần đánh giá thời điểm xác thực so với thời điểm bắt đầu giao dịch, độ trễ và sai lệch đồng hồ cho phép; không viết phép so sánh ngây thơ yêu cầu `now - auth_time <= 0`.

Nếu yêu cầu nghiệp vụ chỉ cho phép xác thực trong khoảng thời gian rất ngắn, chính sách kiểm tra cần ghi rõ giới hạn và dung sai. Đồng hồ của ứng dụng, Keycloak và hạ tầng liên quan phải được đồng bộ.

### 6.2. Chính sách của action vẫn có hiệu lực

Keycloak có giới hạn tuổi xác thực áp dụng cho AIA và có thể có cấu hình riêng cho action. Action đổi mật khẩu còn chịu chính sách tuổi xác thực liên quan đến mật khẩu. Một `max_age` từ client không nên được dùng để nới lỏng yêu cầu chặt hơn của máy chủ. [Yêu cầu xác thực lại trong AIA](https://www.keycloak.org/docs/latest/server_admin/#_application_initiated_actions).

Đừng phụ thuộc vào một giá trị mặc định được nhớ từ môi trường khác. Với mỗi action nhạy cảm, ghi lại cấu hình hiệu lực và kiểm thử trường hợp xác thực vừa đủ mới, đã quá cũ và phải tương tác lại. Khi nâng cấp Keycloak, cần đối chiếu hành vi với bản đang triển khai.

## 7. Xác thực lại không tự đồng nghĩa MFA

Nếu người dùng xác thực lại bằng mật khẩu, ứng dụng chỉ có bằng chứng xác thực mới theo flow đó. Yêu cầu “vừa xác thực bằng hai yếu tố” cần cả **độ mới** và **mức bảo đảm** phù hợp.

Một chính sách khái niệm cho thao tác xóa phương thức đăng nhập có thể yêu cầu:

```text
đúng người dùng đang có phiên ứng dụng
VÀ có quyền quản lý phương thức đăng nhập của chính mình
VÀ bằng chứng xác thực đủ mới
VÀ mức xác thực đáp ứng chính sách của thao tác
```

Khi triển khai step-up, client có thể yêu cầu ngữ cảnh xác thực theo cấu hình đã thống nhất với realm. Không tự mặc định `acr=2` ở mọi hệ thống đều có nghĩa là MFA. Giá trị và phép ánh xạ giữa `acr`, flow và mức bảo đảm phải được định nghĩa, sau đó kiểm tra claim có trong token đã xác minh.

Đăng ký OTP cũng không đồng nghĩa người dùng vừa đăng nhập bằng OTP. Một action tạo credential trả lời câu hỏi “tài khoản đã có phương thức này chưa”; authentication flow trả lời “phương thức nào đã được sử dụng để xác thực lần này”.

Cần tránh luồng khôi phục bị khóa vòng: nếu người dùng mất yếu tố thứ hai, bắt họ dùng chính yếu tố đã mất để đăng ký lại không giải quyết được bài toán. Đường khôi phục phải có chính sách xác minh khác và được kiểm soát tương xứng với rủi ro.

## 8. Xử lý callback và kết quả action

### 8.1. Callback không phải bằng chứng hoàn thành

Một phản hồi AIA có thể mang tên action và trạng thái. Ví dụ, người dùng hủy có thể dẫn đến `kc_action_status=cancelled`. Các tham số này phục vụ việc xử lý kết quả của cơ chế Keycloak; chúng không phải claim được ký trong ID token. Phải xử lý chúng trong ngữ cảnh một giao dịch hợp lệ. [Hướng dẫn AIA của Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_application_initiated_actions).

Những suy luận sau đều không đủ an toàn:

```text
URL callback có chữ success → cho phép thao tác nhạy cảm
không thấy error → người dùng đã đổi mật khẩu
đã yêu cầu CONFIGURE_TOTP → tài khoản chắc chắn có OTP
token được cấp mới → người dùng vừa dùng MFA
```

Một yêu cầu trên URL có thể bị sửa hoặc bỏ bớt. Khi trạng thái credential là điều kiện bắt buộc, cần kiểm tra bằng nguồn dữ liệu đáng tin cậy hoặc thực thi điều kiện tại chính flow/chính sách máy chủ. Không chuyển đặc quyền Admin API xuống trình duyệt chỉ để kiểm tra credential.

### 8.2. Mô hình xử lý phía ứng dụng

Pseudocode sau mô tả thứ tự quyết định; tên hàm không phải API có sẵn của Keycloak:

```text
transaction = lấy_giao_dịch_từ_state_đã_ràng_buộc_với_phiên()
kiểm_tra_giao_dịch_chưa_hết_hạn_và_chưa_dùng()

result = thư_viện_oidc_xử_lý_callback_và_kiểm_tra_token()

nếu result là lỗi:
    kết_thúc_giao_dịch_với_kết_quả_lỗi()
    không_tự_tiếp_tục_thao_tác_nhạy_cảm()

kiểm_tra_issuer_và_subject_khớp_tài_khoản_dự_kiến()
kiểm_tra_auth_time_theo_chính_sách_đã_lưu()
kiểm_tra_mức_xác_thực_nếu_thao_tác_yêu_cầu()

nếu action_bị_hủy:
    ghi_nhận_hủy_và_trở_về_màn_hình_phù_hợp()

nếu điều_kiện_cần_thiết_chưa_được_chứng_minh:
    không_đánh_dấu_hoàn_tất()

đánh_dấu_giao_dịch_đã_xử_lý()
hiển_thị_kết_quả_đúng_với_bằng_chứng()
```

Thư viện OIDC cần kiểm tra token theo cấu hình tin cậy: issuer, audience, thời hạn, nonce và chữ ký hoặc cơ chế xác thực phản hồi phù hợp với giao thức. Không chỉ giải mã Base64 rồi đọc claim.

Đối với yêu cầu xác thực lại cho một tài khoản đang đăng nhập, hãy đối chiếu **issuer và subject** với danh tính trong phiên ban đầu. Email hoặc tên hiển thị không phải khóa danh tính đủ chắc chắn. Nếu người dùng chuyển tài khoản trong hành trình, ứng dụng phải áp dụng chính sách rõ ràng thay vì coi đó là xác thực lại tài khoản cũ.

### 8.3. Không dùng một cờ trình duyệt làm giấy phép chung

Giả sử ứng dụng lưu `reauthenticated=true` trong local storage rồi API tin cờ này. Kẻ tấn công có thể tự sửa nó. Kết quả xác thực lại phải được gắn với trạng thái hoặc bằng chứng mà điểm thực thi API kiểm tra được.

Một mô hình backend có thể lưu giao dịch gồm người dùng, phiên ứng dụng, thao tác đang chờ, thời điểm bắt đầu, yêu cầu độ mới, mức xác thực và thời hạn sử dụng kết quả. Nếu dùng chứng nhận ngắn hạn thay cho trạng thái máy chủ, nó cần được bảo vệ tính toàn vẹn và kiểm tra đúng phạm vi.

Với thao tác nhạy cảm một lần, bằng chứng không nên biến thành quyền “đã xác thực lại cho mọi thao tác trong ngày”. Cần quyết định rõ có được tái sử dụng hay không và trong phạm vi nào.

## 9. Phiên SSO và IdP bên ngoài

Khi Keycloak liên kết đến IdP, có thể tồn tại đồng thời phiên ứng dụng, phiên Keycloak và phiên của IdP. Xóa hoặc làm mới một lớp không tự quyết định trạng thái của mọi lớp khác.

Ví dụ: người dùng bấm đổi mật khẩu tại dịch vụ học tập nhưng tài khoản được xác thực bởi IdP doanh nghiệp. Hai câu hỏi cần được trả lời riêng:

1. Mật khẩu thực tế được quản lý ở Keycloak hay ở IdP?
2. Yêu cầu xác thực lại được truyền và thực thi đến đâu?

Nếu credential thuộc IdP, mở action đổi mật khẩu cục bộ có thể sai với mô hình tài khoản. Hành trình nên đưa người dùng đến chức năng quản lý credential của nguồn có thẩm quyền hoặc giải thích rõ phạm vi thao tác.

Không suy ra rằng xuất hiện một lượt redirect qua IdP chứng minh người dùng đã nhập lại credential. IdP có thể dùng phiên SSO riêng. Cần kiểm tra cấu hình chuyển tiếp yêu cầu xác thực lại, giao thức broker, ngữ nghĩa claim và hành vi thực tế của nhà cung cấp.

Đối với client SAML, không thêm `kc_action` vào một SAML request rồi kỳ vọng có hành vi AIA giống OIDC. Nếu cần chức năng quản trị tài khoản, thiết kế một hành trình được hỗ trợ, chẳng hạn Account Console hoặc một thành phần OIDC phù hợp. Yêu cầu xác thực lại của SAML phải được đánh giá trong cơ chế SAML và flow tương ứng.

## 10. Tình huống minh họa: thêm OTP trước khi mở chức năng quản trị

Giả sử một giảng viên được cấp vai trò quản trị khóa học. Ứng dụng muốn họ thiết lập OTP và xác thực đủ mạnh trước khi vào màn hình quản trị.

Một thiết kế thiếu sót:

```text
người dùng bấm Thiết lập OTP
→ client gửi kc_action=CONFIGURE_TOTP
→ trình duyệt quay lại
→ ứng dụng đặt mfaEnabled=true
→ API quản trị chấp nhận
```

Luồng này bỏ qua việc hủy, sửa request, nhầm tài khoản và trạng thái credential thực tế. Nó cũng nhầm lẫn giữa đăng ký OTP và sử dụng OTP để xác thực.

Thiết kế đầy đủ hơn:

1. API vẫn kiểm tra quyền quản trị và yêu cầu xác thực theo chính sách.
2. Nếu cần đăng ký credential, ứng dụng cung cấp hành trình AIA phù hợp.
3. Khi quay lại, ứng dụng xử lý OIDC, tài khoản và kết quả action.
4. Điều kiện về credential được thực thi hoặc xác minh bằng cơ chế tin cậy.
5. Khi vào chức năng quản trị, authentication flow và kiểm tra tại điểm thực thi bảo đảm mức xác thực cần thiết.
6. Người dùng hủy được đưa về trạng thái có thể hiểu và tiếp tục sử dụng chức năng không đòi hỏi điều kiện đó.

Không cần liên tục tự động mở lại action khi người dùng vừa hủy. Hãy trình bày điều kiện cần hoàn thành và một nút chủ động thử lại để tránh vòng lặp redirect.

## 11. Các ca kiểm tra quan trọng

| Kịch bản | Kết quả cần xác minh |
|---|---|
| Không có phiên SSO | Người dùng được xác thực trước khi thực hiện action |
| Phiên có xác thực còn đủ mới | Không xuất hiện yêu cầu tương tác thừa so với chính sách |
| Phiên cũ hơn giới hạn | Có xác thực lại và bằng chứng độ mới phù hợp |
| Token mới được lấy bằng refresh | Không bị coi nhầm là xác thực chủ động mới |
| Người dùng hủy action | Không thông báo hoàn tất hoặc mở quyền nhạy cảm |
| `kc_action` bị xóa khỏi request | Ứng dụng không suy ra action đã được thực hiện |
| Query kết quả bị sửa | Không vượt qua điều kiện nghiệp vụ ở backend |
| Người dùng đổi sang tài khoản khác | Không gắn kết quả với tài khoản trong phiên cũ |
| Callback bị phát lại | Giao dịch đã dùng không được xử lý lần nữa |
| `auth_time` thiếu, sai kiểu hoặc quá cũ | Yêu cầu độ mới không được coi là đạt |
| Xác thực qua IdP có SSO | Hành vi xác thực lại được kiểm tra xuyên suốt các lớp |
| Đã có OTP nhưng chưa dùng OTP lần này | Không nhầm trạng thái credential với kết quả MFA |
| Có nhiều tab cùng bắt đầu hành trình | Không dùng nhầm state, nonce hoặc kết quả giữa giao dịch |
| Người dùng mất yếu tố thứ hai | Có đường khôi phục hợp lệ và không khóa vòng |
| Client/realm/action không đúng | Thất bại có kiểm soát, không chuyển đến endpoint tùy ý |

Đối với `max_age=0`, kiểm thử thời gian truyền thực tế và sai lệch đồng hồ được cho phép. Đối với các action quản lý credential, kiểm thử cả dữ liệu trước và sau thao tác bằng công cụ có quyền phù hợp trong môi trường thử nghiệm.

Khi ghi log, dùng mã giao dịch nội bộ, client, action và nhóm kết quả. Tránh lưu authorization code, token, mật khẩu, OTP hoặc toàn bộ callback URL. Khi cần điều tra lỗi, các dữ liệu này thường gây rủi ro lớn hơn giá trị chẩn đoán.

## 12. Bài tập thiết kế

Hãy thiết kế ba hành trình cho một nền tảng học tập dùng Keycloak:

- Người dùng cục bộ đổi mật khẩu từ trang bảo mật.
- Người dùng qua IdP doanh nghiệp cần quản lý phương thức đăng nhập.
- Quản trị viên phải xác thực lại trước một thay đổi nhạy cảm.

Với mỗi hành trình, ghi rõ ai quản lý credential, có cần AIA không, action nào được phép, độ mới yêu cầu, mức bảo đảm, cách nhận diện đúng tài khoản và bằng chứng API dùng để cho phép thao tác.

Sau đó mô phỏng bốn trường hợp: hủy action, sửa URL, đổi tài khoản và token mới được phát hành từ xác thực cũ. Một thiết kế đạt yêu cầu khi vẫn phân biệt được hành trình đã bắt đầu, xác thực đã thành công, action đã hoàn thành và điều kiện nghiệp vụ đã đủ; không dùng một trạng thái để thay thế cho cả bốn.