# SSO, phiên liên kết và yêu cầu xác thực lại giữa các ứng dụng

**Single Sign-On (SSO)** cho phép người dùng đăng nhập vào nhiều ứng dụng nhờ một hệ thống xác thực chung, thường là **nhà cung cấp định danh (*Identity Provider – IdP*)**. Sau khi đã xác thực ở IdP, người dùng có thể mở ứng dụng thứ hai mà không phải nhập lại mật khẩu hoặc sử dụng MFA ngay lập tức. Đó là lợi ích chính của SSO, đồng thời là nguồn gốc của một câu hỏi bảo mật quan trọng:

**Làm sao ứng dụng thứ hai biết lần xác thực trước có đủ mạnh và còn đủ mới cho hành động hiện tại?**

Một phiên SSO còn hoạt động **không chứng minh** rằng người dùng vừa hoàn thành MFA, cũng không bảo đảm mọi phiên tại các ứng dụng sẽ kết thúc cùng lúc khi người dùng đăng xuất. Để triển khai an toàn, cần phân biệt **phiên IdP**, **phiên riêng của từng ứng dụng**, **kết quả xác thực được liên kết**, **thời điểm/mức xác thực** và **quyền truy cập tài nguyên**.

Bài thuộc chương **Phiên xác thực và liên kết định danh** của mô-đun **xác thực đa yếu tố (MFA)**. Nội dung mô tả kiến trúc và chính sách bảo mật chung, không phụ thuộc ngôn ngữ lập trình hay nhà cung cấp sản phẩm.

Sau bài học, bạn có thể:

- Giải thích vì sao đăng nhập thành công qua SSO không đồng nghĩa với MFA mới được thực hiện.
- Phân biệt phiên IdP, phiên tại ứng dụng A/B, ID token, access token và kết quả xác thực.
- Mô tả yêu cầu **xác thực lại (*reauthentication*)** và **nâng mức xác thực (*step-up*)** khi chuyển ứng dụng.
- Hiểu cách sử dụng các thông tin như `auth_time`, `acr`, `amr` và các yêu cầu `max_age`/`prompt` trong OpenID Connect (OIDC).
- Nhận diện rủi ro khi truyền mức MFA sai, đăng xuất không đồng bộ, gắn nhầm tài khoản hoặc sử dụng phiên cũ.

## 1. SSO là trải nghiệm đăng nhập; federation là mối quan hệ tin cậy

Các thuật ngữ sau liên quan nhưng không đồng nghĩa:

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **SSO** | Trải nghiệm truy cập nhiều ứng dụng mà không phải lặp lại toàn bộ bước đăng nhập trong mỗi ứng dụng. | Đăng nhập ứng dụng A, sau đó mở B mà không nhập lại mật khẩu. |
| **Federated identity** | Một dịch vụ **Relying Party (RP)** tin kết quả xác thực do một **IdP** đáng tin cậy phát hành theo giao thức. | Ứng dụng B nhận ID token/assertion hợp lệ từ IdP. |
| **IdP session** | Trạng thái đăng nhập tại IdP; có thể cho phép IdP xác thực SSO cho ứng dụng khác. | Cookie phiên của IdP trong trình duyệt. |
| **RP/application session** | Phiên riêng của ứng dụng sau khi kiểm tra kết quả đăng nhập; có thời hạn và quyền riêng. | Cookie phiên của A và cookie phiên của B. |
| **Authentication event** | Lần người dùng thực sự chứng minh danh tính theo một phương thức và thời điểm cụ thể. | Người dùng dùng passkey có UV lúc 08:00. |
| **Federation assertion** | Kết quả đã được bảo vệ bằng giao thức, để RP xác minh chủ thể và ngữ cảnh xác thực. | OIDC ID token hoặc SAML assertion. |
| **Step-up** | Yêu cầu mức bảo đảm cao hơn hoặc xác thực mới hơn trước khi cho phép hành động cụ thể. | B yêu cầu MFA mạnh trước khi xuất dữ liệu. |

**SSO không tự là một yếu tố MFA.** Nếu IdP chỉ xác thực bằng mật khẩu, việc dùng lại phiên IdP ở ứng dụng B không làm cho phiên đó trở thành xác thực đa yếu tố. Ngược lại, IdP có thể dùng WebAuthn/FIDO2 hoặc phương thức MFA phù hợp, rồi truyền kết quả đã xác minh để các RP áp dụng chính sách.

### Trách nhiệm của từng bên

- **IdP:** xác minh danh tính, quản lý các yếu tố và phiên IdP, áp dụng chính sách xác thực, phát hành kết quả theo giao thức.
- **Ứng dụng RP:** xác minh kết quả từ IdP, thiết lập **phiên riêng**, áp dụng chính sách mức xác thực cho tài nguyên và thực hiện **phân quyền**.
- **Người dùng/thiết bị:** sử dụng client và authenticator đã đăng ký để chứng minh danh tính khi được yêu cầu.
- **MFA verifier:** kiểm chứng bằng chứng OTP, push, passkey hoặc phương thức khác; có thể là một thành phần của IdP.

RP không nhất thiết biết seed TOTP hoặc khóa riêng của người dùng. RP cần **bằng chứng đáng tin cậy rằng chính sách xác thực đã được đáp ứng**, chứ không phải tự sao chép toàn bộ logic MFA vào từng ứng dụng.

## 2. Mỗi ứng dụng có thể có phiên độc lập

Xét một tổ chức có hai ứng dụng, A và B, cùng sử dụng IdP.

```mermaid
flowchart TD
    U["Người dùng / trình duyệt"] --> A["Ứng dụng A (RP A)"]
    U --> B["Ứng dụng B (RP B)"]
    U <--> I["Nhà cung cấp định danh (IdP)"]
    I --> M["MFA verifier + chính sách"]
    I --> IS["IdP session"]
    A --> AS["RP A session"]
    B --> BS["RP B session"]
    I -. "OIDC/SAML assertion<br/>cho đúng ứng dụng" .-> A
    I -. "OIDC/SAML assertion<br/>cho đúng ứng dụng" .-> B
```

Sau khi người dùng mở cả hai ứng dụng, có thể tồn tại **ba phiên độc lập**: một ở IdP, một ở A và một ở B.

| Phiên | Ai quản lý? | Thời hạn/thu hồi | Không thể suy ra |
| --- | --- | --- | --- |
| **IdP session** | IdP | Theo cookie, chính sách IdP và trạng thái người dùng. | Không tự xác định quyền tài nguyên ở A/B. |
| **A session** | Ứng dụng A | Theo chính sách A và các tín hiệu từ IdP nếu có. | Không chứng minh B cũng đang đăng nhập. |
| **B session** | Ứng dụng B | Theo chính sách B, có thể khác A. | Không tự kết thúc chỉ vì A đã logout. |

Một người dùng có thể **đăng xuất khỏi A nhưng vẫn giữ phiên IdP**. Nếu mở lại A, trình duyệt có thể được IdP xác thực theo SSO và tạo **một phiên A mới** mà không hiện màn hình mật khẩu. Đây không nhất thiết là lỗi logout; nó phản ánh hai phạm vi phiên khác nhau.

Ngược lại, **hết hạn phiên IdP không tự xóa mọi phiên A/B đã cấp**. Ứng dụng có thể tiếp tục cho truy cập đến khi phiên của chính nó hết hạn hoặc có cơ chế đồng bộ thu hồi thích hợp.

### Phân biệt phiên với token

Trong OIDC/OAuth, thường có thêm các dữ liệu sau:

- **ID token:** khẳng định danh tính và thông tin về lần xác thực cho **client/RP được chỉ định**. RP phải kiểm chữ ký và các claim theo giao thức.
- **Access token:** dùng để gọi **resource server/API** đúng audience/scope; **không phải giấy chứng nhận rằng MFA vừa được thực hiện**, trừ khi có một hợp đồng/chuẩn riêng đáng tin cậy về ngữ cảnh xác thực.
- **Refresh token:** cho phép lấy token mới theo điều kiện được cấp. Việc đổi refresh token **không tự là một lần xác thực mới của người dùng**.
- **Session cookie:** cơ chế lưu/nhận diện phiên của IdP hoặc RP. Cookie của A không nên được dùng như cookie phiên của B.

**Thời điểm phát hành token (`iat`) khác thời điểm người dùng xác thực (`auth_time`).** ID token vừa mới được phát hành từ một phiên SSO cũ không chứng minh người dùng vừa hoàn thành MFA.

## 3. Luồng SSO: truy cập A trước, mở B sau

Ví dụ khái niệm với OIDC Authorization Code Flow:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Trình duyệt
    participant A as Ứng dụng A
    participant B as Ứng dụng B
    participant I as IdP
    U->>C: Mở ứng dụng A
    C->>A: Không có phiên A
    A-->>C: Chuyển hướng tới IdP theo yêu cầu có state/nonce
    C->>I: Authorization request của A
    I->>U: Đăng nhập / MFA theo policy
    U->>I: Hoàn tất bằng chứng xác thực
    I->>I: Tạo phiên IdP, ghi nhận authentication event
    I-->>C: Callback chứa authorization code cho A
    C->>A: Callback cho A
    A->>I: Đổi code tại token endpoint
    I-->>A: Kết quả OIDC dành cho A
    A->>A: Kiểm token; tạo phiên A
    U->>C: Mở ứng dụng B
    C->>B: Không có phiên B
    B-->>C: Chuyển hướng tới IdP theo yêu cầu của B
    C->>I: Authorization request của B
    I->>I: Kiểm phiên IdP hiện có và policy
    I-->>C: Có thể hoàn tất SSO không cần MFA mới
    C->>B: Callback dành riêng cho B
    B->>I: Đổi code của B
    I-->>B: Kết quả OIDC dành cho B
    B->>B: Kiểm token và mức xác thực; tạo phiên B
```

**Lưu ý:** sơ đồ lược giản. Với OIDC thực tế, client cần tuân thủ yêu cầu về redirect URI, `state`, `nonce`, PKCE theo loại client và profile bảo mật, token endpoint authentication khi áp dụng và kiểm tra ID token. Một authorization code của A **không được** đổi hoặc sử dụng cho B ngoài những ràng buộc giao thức.

### Điều gì thực sự diễn ra khi B dùng SSO?

Khi B chuyển người dùng đến IdP, IdP có thể nhận thấy **phiên IdP vẫn đang hoạt động** và hoàn tất yêu cầu mà không hỏi lại người dùng. B có thể nhận một ID token **mới phát hành**, nhưng lần xác thực thực tế có thể là **lần dùng MFA tại A nhiều giờ trước**.

Điều đó có thể hợp lệ với ứng dụng rủi ro thấp. Nhưng nếu B là hệ thống quản trị hoặc giao dịch nhạy cảm, B **phải kiểm mức xác thực và độ mới cần thiết**; việc “SSO thành công” không được tự động coi là “MFA vừa hoàn tất”.

## 4. Dòng thời gian: phiên mới không phải xác thực mới

Giả sử chính sách ví dụ:

- 08:00: người dùng xác thực tại IdP bằng passkey có user verification.
- 08:05: ứng dụng A tạo phiên riêng.
- 10:30: người dùng mở B, IdP hoàn tất SSO từ phiên cũ.
- 11:00: người dùng muốn thay đổi thông tin nhận thanh toán trong B; chính sách của B yêu cầu xác thực chống phishing **trong 10 phút gần nhất**.

| Thời điểm | Diễn biến | Độ mới xác thực thực tế |
| --- | --- | --- |
| **08:00** | Xác thực tại IdP bằng passkey, MFA đạt. | `auth_time≈08:00`. |
| **08:05** | A cấp cookie phiên cho ứng dụng. | Không tạo thêm authentication event nếu chỉ cấp session. |
| **10:30** | B nhận kết quả SSO, tạo phiên B. | Có thể vẫn `auth_time≈08:00`, dù token B có `iat≈10:30`. |
| **11:00** | B yêu cầu thay thông tin thanh toán. | Lần xác thực lúc 08:00 **không đủ mới** theo chính sách 10 phút. |
| **11:01** | B yêu cầu xác thực lại phù hợp tại IdP. | Sau khi kiểm chứng, có thể có `auth_time≈11:01`. |
| **11:02** | B hoàn tất kiểm tra quyền và giao dịch. | Có thể thực hiện hành động nếu các điều kiện khác cũng đạt. |

**10 phút chỉ là quy tắc minh họa của ứng dụng B**, không phải yêu cầu chung của mọi dịch vụ hay tiêu chuẩn. Trong thực tế, cần xây ngưỡng dựa trên rủi ro, tính nhạy cảm hành động và chính sách tổ chức.

### Một phép kiểm cốt lõi

Với policy yêu cầu xác thực trong `Δ` giây:

\[
\text{fresh} =
(\text{now}_{RP}-\text{auth\_time}) \leq \Delta
\]

RP phải xem xét **độ tin cậy của nguồn `auth_time`, sai lệch đồng hồ, sự hiện diện của claim và ngữ cảnh phiên**. Nếu không biết chính xác lúc nào người dùng được xác thực, **không được lấy `iat` thay thế** để “làm mới” kết quả.

## 5. Phân biệt reauthentication và step-up

Hai yêu cầu này có thể đi cùng nhau, nhưng không đồng nghĩa:

| Yêu cầu | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Reauthentication (xác thực lại)** | Người dùng có **vừa chứng minh lại danh tính** bằng một phương thức được phép hay không? | Yêu cầu xác thực mới trước khi đổi mật khẩu. |
| **Step-up (nâng mức xác thực)** | Lần xác thực hiện tại có đạt **mức bảo đảm cao hơn** mà tài nguyên yêu cầu không? | Từ phiên chỉ có mật khẩu chuyển sang WebAuthn có UV. |
| **Fresh step-up** | Lần xác thực mới **vừa đủ mạnh vừa đủ gần thời điểm thao tác** chưa? | Dùng khóa FIDO2 ngay trước khi cấp quyền quản trị. |

**Không phải mọi reauthentication đều tăng mức bảo đảm.** Nếu người dùng xác thực lại chỉ bằng mật khẩu, một ứng dụng yêu cầu MFA chống phishing vẫn không được cho qua.

**Không phải mọi step-up đều đòi nhập lại mật khẩu.** Một passkey hoặc authenticator đa yếu tố có thể đáp ứng chính sách mà không cần quay về màn hình mật khẩu truyền thống.

### Khi nào nên yêu cầu lại?

Các trường hợp thường có lý do chính đáng:

- Mở **ứng dụng B có mức rủi ro cao hơn** ứng dụng A.
- Đổi mật khẩu, thay email/số điện thoại khôi phục, thêm hoặc xóa authenticator.
- Chuyển tiền, thay thông tin người thụ hưởng, xuất dữ liệu nhạy cảm.
- Cấp/quản trị đặc quyền hoặc truy cập môi trường quan trọng.
- Phiên có dấu hiệu bị chiếm, thiết bị mới hoặc mức rủi ro tăng.
- Kết quả SSO không có bằng chứng đủ mạnh/đủ mới theo chính sách của ứng dụng.

Các ngưỡng thời hạn và phương thức cho phép phải được xác định **theo từng nhóm tài nguyên/hành động**, không dựa duy nhất vào việc có hay không có cookie IdP.

## 6. OpenID Connect: yêu cầu và kiểm chứng độ mới

OIDC có những cơ chế chuẩn để **RP yêu cầu một lần xác thực mới hơn** và **đọc kết quả xác thực**. Tuy nhiên, các yêu cầu từ RP không tự có giá trị nếu IdP không thực hiện đúng, và các claim không được RP kiểm chứng.

### 6.1. `max_age` và `auth_time`

Theo OIDC Core:

- `max_age` trong authorization request chỉ ra **độ tuổi tối đa** của lần xác thực được RP chấp nhận, tính bằng giây.
- `max_age=0` yêu cầu **xác thực lại chủ động**.
- Khi `max_age` được sử dụng, ID token phải chứa `auth_time` theo quy tắc chuẩn để RP có thể kiểm tra.
- `auth_time` thể hiện **thời điểm người dùng được xác thực**, không phải lúc token được phát hành.

Ví dụ yêu cầu ở mức khái niệm:

```text
Ứng dụng B yêu cầu:
  response_type = code
  scope         = openid
  max_age       = 600
  state         = <giá trị chống CSRF cho phiên của B>
  nonce         = <giá trị ràng buộc ID token khi dùng>
  PKCE          = <code_challenge theo profile client>
```

Đây là **hình minh họa các tham số**, không phải URL hoặc request copy-paste dùng trong production. Các tham số phải được tạo và lưu theo giao thức. Nếu B yêu cầu `max_age=600` nhưng ID token cho biết `auth_time` đã hơn 600 giây trước, B phải **từ chối kết quả đó hoặc yêu cầu lại qua một luồng hợp lệ**, không tạo phiên nâng mức.

### 6.2. `prompt=login` và `prompt=none`

- `prompt=login` là yêu cầu IdP **hiển thị trải nghiệm xác thực lại**; RP vẫn phải xác minh kết quả thực tế, không chỉ dựa vào việc đã gửi tham số.
- `prompt=none` yêu cầu hoàn tất **không tương tác**. Nếu không thể đáp ứng yêu cầu xác thực/consent bằng phiên hiện có, IdP cần trả lỗi theo giao thức thay vì âm thầm giảm yêu cầu.

Đối với chính sách yêu cầu độ mới, **`max_age` kết hợp kiểm tra `auth_time`** thường tạo điều kiện rõ ràng hơn việc chỉ gửi `prompt=login` và tin rằng đã có MFA mới. Nếu cần MFA mạnh, RP còn phải kiểm tra **mức và phương thức** được xác minh.

### 6.3. `acr`, `amr` và chính sách MFA

| Claim | Ý nghĩa | Điều không được tự suy diễn |
| --- | --- | --- |
| **`auth_time`** | Thời điểm người dùng xác thực theo IdP. | Không tự cho biết đã dùng MFA hay phương thức chống phishing nào. |
| **`acr`** (*Authentication Context Class Reference*) | Mã tham chiếu tới một **lớp/ngữ cảnh bảo đảm** của lần xác thực. | Một chuỗi `acr` không có nghĩa phổ quát giữa các IdP nếu không có thỏa thuận về ý nghĩa. |
| **`amr`** (*Authentication Methods References*) | Các phương thức liên quan tới xác thực, theo cách IdP phát hành. | `amr=mfa` không tự chứng minh phishing-resistant hoặc AAL3. |
| **`iat`** | Thời điểm token được phát hành. | Không phải thời điểm xác thực lại. |
| **`exp`** | Thời điểm token hết hạn. | Không phải thời điểm phiên ở IdP hay RP bắt buộc kết thúc. |

RP có thể gửi `acr_values` hoặc yêu cầu claims theo khả năng của IdP để đề nghị mức xác thực phù hợp. **`acr_values` là một yêu cầu/ưu tiên theo giao thức và cấu hình**; đừng coi việc gửi nó là bằng chứng IdP đã thực hiện mức đó. RP cần **kiểm tra `acr` trong kết quả** theo hợp đồng tích hợp và từ chối nếu kết quả không đáp ứng chính sách.

### 6.4. RP vẫn phải xác minh ID token hoàn chỉnh

Chính sách MFA không thay thế các phép kiểm định danh cơ bản:

- Kiểm **chữ ký/thuật toán** ID token và nguồn khóa đáng tin cậy.
- Kiểm **`iss`** (issuer), **`aud`** (audience), `exp`, `iat` và các điều kiện khác theo giao thức; kiểm `nonce` khi đã dùng.
- Ràng buộc authorization response với yêu cầu gốc bằng **`state`**, PKCE/authorization code và redirect URI hợp lệ theo profile triển khai.
- Định danh người dùng bằng cặp ổn định **`(iss, sub)`**, không chỉ dựa vào email có thể thay đổi hoặc được xác thực theo chính sách khác.
- Kiểm `auth_time`, `acr`, `amr` theo **yêu cầu của phiên/tài nguyên** khi các claim đó cần thiết.
- Tạo hoặc nâng mức **phiên B** chỉ sau khi các phép kiểm đạt; đồng thời kiểm tra quyền ứng dụng.

**Không tin cờ `mfa_verified=true`, `auth_level=high` hoặc `user_id` do trình duyệt tự gửi.** Mức xác thực phải đến từ kết quả được bảo vệ và kiểm chứng ở phía server.

## 7. SAML SSO có những cơ chế tương đương nào?

Một hệ thống dùng **SAML 2.0** có thể áp dụng các nguyên tắc giống OIDC nhưng bằng các trường giao thức khác.

| Mục tiêu | Cơ chế SAML thường dùng | Lưu ý |
| --- | --- | --- |
| Yêu cầu đăng nhập lại tại IdP | `ForceAuthn="true"` trong `AuthnRequest`. | SP phải kiểm tra phản hồi và chính sách triển khai; không chỉ tin màn hình đã hiện. |
| Yêu cầu mức xác thực | `RequestedAuthnContext` và `AuthnContextClassRef`. | Giá trị class reference cần được IdP–SP thống nhất ngữ nghĩa. |
| Kiểm độ mới xác thực | `AuthnInstant` trong `AuthnStatement`. | Phân biệt thời điểm xác thực với thời điểm assertion được phát hành. |
| Theo dõi phiên IdP | `SessionIndex` khi có. | Hữu ích cho quản lý logout, không chứng minh mọi SP đã kết thúc phiên. |
| Bảo vệ phản hồi | Chữ ký, issuer, audience, recipient, destination, thời hạn, `InResponseTo` và các điều kiện phù hợp. | Không chấp nhận assertion cho một SP/giao dịch khác. |

SAML `ForceAuthn` **không tự tạo MFA** nếu IdP chỉ yêu cầu lại một yếu tố. Tương tự, `AuthnContextClassRef` cần ánh xạ rõ sang mức bảo đảm mà ứng dụng mong muốn.

Không sao chép trực tiếp ý nghĩa của `acr` trong OIDC sang một chuỗi class của SAML mà **chưa có hợp đồng tin cậy giữa các bên**.

## 8. Step-up khi người dùng chuyển từ A sang B

Giả sử A là cổng thông tin nội bộ và B là bảng điều khiển quản trị. Cả hai dùng IdP, nhưng B bắt buộc **phương thức phishing-resistant** và **xác thực đủ mới**.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Trình duyệt
    participant A as Ứng dụng A
    participant B as Ứng dụng B
    participant I as IdP / MFA verifier
    U->>C: Đang có phiên A và IdP
    C->>B: Yêu cầu truy cập trang quản trị
    B->>B: Kiểm phiên B và policy
    B-->>C: Yêu cầu step-up qua IdP
    C->>I: Authorization request với freshness/assurance
    I->>I: Đánh giá phiên IdP hiện có
    alt Phiên cũ không đủ mới / không đủ mạnh
        I->>U: Yêu cầu WebAuthn/FIDO2 theo policy
        U->>I: Hoàn tất xác thực
        I->>I: Ghi authentication event mới
    else Đã đạt chính sách
        I->>I: Có thể sử dụng lần xác thực còn hiệu lực
    end
    I-->>C: Authorization response dành cho B
    C->>B: Callback đúng yêu cầu
    B->>I: Đổi code / xác minh theo giao thức
    I-->>B: ID token và authentication context
    B->>B: Kiểm issuer, audience, auth_time, acr/amr
    B->>B: Kiểm authorization và tạo/nâng mức phiên B
    B-->>C: Cho truy cập trang quản trị
```

**B không nên nhận “A đã dùng MFA” chỉ qua một tham số URL hoặc header do client kiểm soát.** Nếu có một cơ chế truyền authentication context giữa ứng dụng và IdP, nó phải là **kết quả đáng tin cậy có kiểm chứng**, gắn với đúng chủ thể và giao dịch.

### Chuyển ứng dụng không đồng nghĩa chuyển quyền

Người dùng có thể được xác thực mạnh ở A nhưng vẫn **không có quyền quản trị ở B**. Sau bước authentication, B phải kiểm **authorization** từ nguồn quyền hợp lệ.

Ngược lại, người dùng có quyền quản trị ở B nhưng chưa đạt chính sách MFA hiện tại thì **phải bị từ chối hoặc được yêu cầu step-up**. Vai trò cao không phải ngoại lệ để bỏ xác thực mạnh.

## 9. Mô hình trạng thái phiên tại ứng dụng B

Ứng dụng nên quản lý trạng thái phiên riêng, không dùng một cờ toàn cục “SSO=true” cho mọi tài nguyên.

```mermaid
stateDiagram-v2
    [*] --> ANONYMOUS
    ANONYMOUS --> BASE_SESSION: Kết quả SSO cơ sở hợp lệ
    BASE_SESSION --> STEP_UP_PENDING: Truy cập tài nguyên cần mức cao
    STEP_UP_PENDING --> ELEVATED: Xác thực mới / mức cao được kiểm chứng
    STEP_UP_PENDING --> BASE_SESSION: Thất bại hoặc hủy
    ELEVATED --> BASE_SESSION: Hết độ mới cho mức cao
    BASE_SESSION --> REVOKED: Logout / nguy cơ / thu hồi
    ELEVATED --> REVOKED: Logout / nguy cơ / thu hồi
    REVOKED --> [*]
```

Đây là state machine **minh họa**. Một hệ thống có thể dùng session mới thay vì nâng mức session cũ, miễn là:

- Không cấp tài nguyên nhạy cảm **trong lúc đang chờ step-up**.
- Sau khi có kết quả mới, cập nhật trạng thái **đúng session, đúng người dùng và đúng yêu cầu**.
- Luân chuyển hoặc bảo vệ session identifier phù hợp khi quyền/mức xác thực thay đổi để giảm **session fixation**.
- Không sử dụng lại kết quả step-up đã hết hạn cho hành động khác.
- Có cơ chế thu hồi/hạ mức khi credential bị mất, phiên có rủi ro hoặc thời hạn xác thực không còn đạt.

**Authentication state và authorization state phải tách biệt.** Nâng mức xác thực không tự thêm role. Một người dùng có thể bị thu hồi quyền quản trị trong khi phiên vẫn còn MFA hợp lệ.

## 10. Logout, SLO và thu hồi phiên: không phải một nút đồng bộ tuyệt đối

Người dùng thường kỳ vọng nhấn “Đăng xuất” ở A sẽ đăng xuất khỏi A, B và IdP. Trong kiến trúc liên kết định danh, điều này **không phải mặc định**.

### Ba thao tác cần phân biệt

1. **Local logout:** hủy phiên tại **một RP** (ví dụ A), xóa/hết hiệu lực cookie của A.
2. **IdP logout:** kết thúc **phiên IdP** theo quy tắc IdP. Phiên đã cấp tại A/B có thể vẫn tồn tại.
3. **Federated Single Logout (SLO):** cố gắng truyền sự kiện logout tới các RP đã liên kết để họ kết thúc phiên tương ứng.

Các cơ chế như **OIDC Front-Channel Logout**, **OIDC Back-Channel Logout** và **SAML Single Logout** hỗ trợ trao đổi tín hiệu theo giao thức. Nhưng **độ tin cậy và tính bao phủ phụ thuộc triển khai**: mạng lỗi, browser hạn chế cookie, ứng dụng offline hoặc một RP không hỗ trợ logout có thể khiến phiên không được kết thúc tức thì.

| Hành động | Phiên IdP | Phiên A | Phiên B |
| --- | --- | --- | --- |
| Chỉ logout A | Có thể vẫn còn. | Kết thúc theo logic A. | Có thể vẫn còn. |
| Logout tại IdP | Kết thúc theo logic IdP. | Có thể vẫn còn nếu không có tín hiệu/revocation. | Có thể vẫn còn. |
| Yêu cầu SLO | Tùy phạm vi giao thức. | Có thể nhận sự kiện. | Có thể nhận sự kiện. |
| Thu hồi phiên A tại server A | Không nhất thiết đổi. | Kết thúc khi A thực thi. | Không nhất thiết đổi. |
| Thu hồi credential MFA | Cần chính sách đánh giá các phiên IdP. | Có thể cần thu hồi/hạ mức riêng. | Có thể cần thu hồi/hạ mức riêng. |

**Thiết kế theo giả định có thể có phiên còn sót**. Với tài nguyên rủi ro cao, nên dùng session lifetime và độ mới phù hợp, xác thực lại ở thao tác nhạy cảm, kiểm tra trạng thái rủi ro và cơ chế thu hồi có thể quan sát được.

### Access token, refresh token và logout

Đăng xuất trên trình duyệt **không tự khiến mọi access token đã phát hành mất hiệu lực ngay**. Token có thể còn hợp lệ đến khi hết hạn, tùy loại token và resource server. Để giảm tác động:

- Giới hạn vòng đời token và phạm vi quyền theo rủi ro.
- Thu hồi refresh token hoặc phiên liên quan theo cơ chế dịch vụ hỗ trợ.
- Áp dụng introspection/revocation/kiểm tra trạng thái khi kiến trúc yêu cầu.
- Không đặt access token/refresh token nhạy cảm vào URL hoặc log.
- Với hành động nhạy cảm, kiểm authentication freshness ở **điểm quyết định tài nguyên** khi cần, không chỉ lúc tạo cookie đầu tiên.

## 11. Định danh liên kết và rủi ro gắn nhầm tài khoản

SSO làm phát sinh một ranh giới quan trọng: **người dùng ở IdP có đúng là tài khoản nội bộ ở RP không?**

### Khóa định danh nên dùng

Trong OIDC, cặp **`(iss, sub)`** xác định một subject trong phạm vi issuer. Trường email có thể hữu ích cho hiển thị hoặc mời người dùng, nhưng **không nên tự dùng email làm khóa duy nhất để gắn/chiếm tài khoản**, vì email có thể đổi, được tái cấp hoặc có các chính sách xác minh khác nhau.

Khi cần **account linking** (gắn một danh tính IdP với tài khoản RP đã tồn tại), hãy yêu cầu xác minh đủ mạnh rằng người dùng thực sự sở hữu **cả hai quan hệ danh tính**, hoặc dùng quy trình quản trị tin cậy có kiểm soát. Không tự gắn tài khoản chỉ vì email trùng.

### Rủi ro với nhiều IdP hoặc tenant

- **Issuer confusion/mix-up:** RP chấp nhận assertion từ IdP khác với IdP dự kiến.
- **Audience confusion:** token cấp cho ứng dụng A được chấp nhận tại B.
- **Token substitution:** một ID token hoặc access token bị dùng sai mục đích.
- **Login CSRF/account swap:** phản hồi đăng nhập của kẻ tấn công được gắn vào phiên trình duyệt của nạn nhân.
- **JIT provisioning sai chính sách:** người dùng mới được tạo với role vượt quá quyền được phép chỉ dựa trên một claim chưa kiểm soát.

Cần kiểm issuer, audience, client binding, token type, `state`/`nonce` và mapping role/tenant từ các nguồn được tin cậy. **MFA mạnh không sửa được lỗi mapping danh tính hoặc phân quyền sai.**

## 12. Threat model cho SSO và xác thực lại

| Nguy cơ | Kịch bản | Phòng vệ trọng tâm |
| --- | --- | --- |
| **Silent SSO bị coi là fresh MFA** | B nhận token mới từ phiên IdP cũ, bỏ qua step-up. | Kiểm `auth_time` và mức xác thực theo chính sách. |
| **IdP downgrade** | B yêu cầu FIDO2 nhưng IdP thực hiện OTP yếu mà RP vẫn chấp nhận. | Hợp đồng `acr`/`amr`, verifier policy, từ chối kết quả không đạt. |
| **Session fixation** | Session ID cũ được giữ nguyên khi nâng mức. | Bảo vệ/luân chuyển session identifier theo thiết kế. |
| **Session theft sau MFA** | Kẻ tấn công sử dụng cookie/token đã xác thực. | Session security, thiết bị/risk signals, reauthentication và revocation. |
| **SLO không đầy đủ** | Logout A nhưng B vẫn có session. | Phạm vi logout rõ ràng, hạn phiên, event propagation và giám sát. |
| **Account linking sai** | Email trùng gây gắn danh tính IdP vào tài khoản RP khác. | Dùng `(iss, sub)` và xác minh linking. |
| **Token/audience confusion** | ID token cho A được dùng ở B hoặc access token bị coi như ID token. | Đúng audience, issuer, token type và client binding. |
| **Phishing IdP** | Website giả đánh cắp mật khẩu/OTP của tài khoản chung. | Ưu tiên phishing-resistant MFA như WebAuthn/FIDO2, bảo vệ phiên. |
| **Recovery bypass** | Helpdesk cho reset MFA IdP quá dễ, ảnh hưởng nhiều RP. | Recovery đủ mạnh, audit, thông báo và thu hồi phiên liên quan. |
| **Tài khoản chung dùng cho nhiều ứng dụng** | Một lần chiếm IdP mở đường đến nhiều tài nguyên. | Least privilege, phân tầng ứng dụng, step-up và phát hiện bất thường. |
| **Refresh token bị lạm dụng** | Dùng refresh token để tiếp tục gọi API dù người dùng đã logout UI. | Quản lý refresh token, rotation/revocation và phạm vi quyền. |
| **Mức xác thực hết hạn nhưng session còn** | B tiếp tục thực hiện hành động cao sau khi step-up hết hiệu lực. | Hạ mức theo thời gian, kiểm freshness ở tài nguyên nhạy cảm. |

### Một điểm dễ hiểu sai

Yêu cầu MFA mỗi lần người dùng mở một trang không tự chặn **chiếm session**. Ngược lại, không yêu cầu MFA ở mọi bước cũng không mặc nhiên thiếu an toàn nếu **phiên còn đủ mới/đủ mạnh**, đã được bảo vệ và hành động phù hợp chính sách. Mục tiêu là **đảm bảo bằng chứng xác thực có giá trị đúng lúc, đúng nơi và đúng mục đích**.

## 13. Ví dụ chính sách liên ứng dụng

Đây là mô hình policy **minh họa**, không phải cấu hình cụ thể của một IdP:

| Ứng dụng/hành động | Phương thức tối thiểu | Yêu cầu về độ mới | Hành vi khi chưa đạt |
| --- | --- | --- | --- |
| **A – xem thông tin công việc thông thường** | SSO/MFA cơ sở theo chính sách tổ chức. | Có thể dùng phiên IdP hiện còn hiệu lực. | Redirect tới IdP nếu chưa có phiên phù hợp. |
| **B – vào giao diện quản trị** | Phishing-resistant MFA. | Phiên xác thực còn trong ngưỡng do tổ chức đặt. | Yêu cầu step-up; không dùng OTP-only nếu bị cấm. |
| **B – cấp quyền quản trị cho người khác** | Phishing-resistant MFA + quyền quản trị phù hợp. | Xác thực mới hơn phiên vào B nếu rủi ro yêu cầu. | Reauthentication/step-up và kiểm authorization. |
| **C – xuất dữ liệu nhạy cảm** | MFA đáp ứng mức assurance tương ứng. | Kiểm fresh auth ngay trước thao tác. | Chặn export cho đến khi xác minh lại. |
| **Mọi ứng dụng – đổi phương thức khôi phục** | Xác thực lại mạnh hoặc recovery đã được xác minh. | Chính sách riêng cho thay đổi bảo mật tài khoản. | Không cho đường “chỉ biết mật khẩu” tự thêm yếu tố mới. |

### Pseudocode độc lập ngôn ngữ

```text
evaluate_sensitive_action(subject, application, action, rp_session):
    policy = resolve_policy(subject.roles, application, action)

    if not rp_session.valid or rp_session.revoked:
        return REQUIRE_AUTHENTICATION

    auth = rp_session.verified_federated_authentication_context

    if auth is missing or auth.subject != subject:
        return REQUIRE_AUTHENTICATION

    if auth.issuer_not_trusted_for(application):
        return DENY

    if auth.assurance_does_not_meet(policy.required_assurance):
        return REQUIRE_STEP_UP_OR_DENY

    if auth.method_does_not_meet(policy.allowed_methods):
        return REQUIRE_APPROVED_AUTHENTICATOR

    if auth.age_at_trusted_server_time() > policy.maximum_auth_age:
        return REQUIRE_REAUTHENTICATION

    if policy.requires_transaction_binding:
        if not transaction_approval_matches_exact_action(action):
            return REQUIRE_TRANSACTION_APPROVAL

    if not authorization_allows(subject, application, action):
        return DENY

    return ALLOW
```

**Pseudocode chỉ mô tả nguyên tắc.** Trong thực tế, `verified_federated_authentication_context` phải được tạo từ assertion/token **đã kiểm chứng ở phía server**, không thể lấy từ request browser không đáng tin cậy. Phải xử lý việc đổi role, thu hồi credential hoặc tăng rủi ro sau khi session được tạo.

## 14. Ba tình huống thực tế

### Tình huống A – Đăng xuất khỏi A nhưng mở lại không cần nhập mật khẩu

Người dùng đăng xuất khỏi ứng dụng A. Vài giây sau mở lại A và được đưa vào ngay.

**Nguyên nhân có thể:** A đã xóa phiên cục bộ nhưng **phiên IdP vẫn hoạt động**; IdP xác thực SSO và A tạo phiên mới.

**Cách xử lý:** giao diện cần nói rõ “Đăng xuất khỏi ứng dụng” và “Đăng xuất khỏi tài khoản SSO/trên các ứng dụng” có phạm vi khác nhau. Nếu yêu cầu logout toàn tổ chức, cần cơ chế SLO được hỗ trợ và biết các giới hạn của nó.

**Không nên:** coi việc IdP trả token mới là một lần reauthentication mới nếu không có bằng chứng `auth_time`.

### Tình huống B – A đã MFA nhưng B vẫn yêu cầu passkey

Người dùng đã dùng TOTP để vào A, rồi mở công cụ quản trị B và bị yêu cầu passkey.

**Đây có thể là hành vi đúng.** A yêu cầu MFA cơ sở; B yêu cầu **phishing-resistant MFA** và mức bảo đảm cao hơn. Một MFA hợp lệ cho A **không nhất thiết đạt chính sách B**.

**Cách xử lý:** IdP và RP phải có cùng hiểu biết về `acr`/`amr` và thời điểm xác thực. B cần kiểm kết quả, không chấp nhận một nhãn chung “MFA completed” nếu thiếu bằng chứng phương thức được yêu cầu.

### Tình huống C – Đổi refresh token thành công sau khi logout

Người dùng đã logout khỏi trình duyệt B, nhưng một ứng dụng hoặc tiến trình khác vẫn gọi được API bằng token còn hiệu lực.

**Nguyên nhân có thể:** logout ở B chưa thu hồi token, hoặc resource server vẫn chấp nhận access token cho đến khi hết hạn.

**Cách xử lý:** xem vòng đời access/refresh token, điểm lưu trữ, cơ chế revoke/introspection khi áp dụng và phạm vi logout. **Không giả định xóa cookie trình duyệt tự vô hiệu hóa token đã cấp**.

## 15. Ma trận kiểm thử SSO và reauthentication

Khi kiểm thử, cần quan sát cả **phiên IdP, phiên từng RP, các claim/khẳng định xác thực và quyền truy cập sau thao tác**.

| Tình huống | Kỳ vọng |
| --- | --- |
| Đăng nhập A bằng MFA, sau đó mở B rủi ro thấp | B có thể SSO nếu chính sách B được đáp ứng và kết quả liên kết hợp lệ. |
| B yêu cầu xác thực mới hơn phiên IdP hiện tại | B yêu cầu lại và **kiểm `auth_time`**, không chỉ tin token mới. |
| B yêu cầu phishing-resistant nhưng IdP trả TOTP-only | B từ chối/tiếp tục step-up cho đến khi đáp ứng chính sách. |
| B gửi `max_age=0` nhưng token chứa `auth_time` cũ | B không coi đây là reauthentication đạt yêu cầu. |
| B chỉ dùng `prompt=login` nhưng không kiểm context | Test phải phát hiện phụ thuộc sai vào request thay vì kết quả. |
| IdP không phát hành `acr` khi B cần xác nhận mức | B không được suy đoán; xử lý theo hợp đồng tích hợp hoặc từ chối. |
| ID token có `amr=mfa` nhưng chính sách B yêu cầu FIDO2 | Không tự coi là đủ nếu không biết phương thức thật. |
| Token mới phát hành với `iat` mới, `auth_time` cũ | Không coi `iat` là bằng chứng MFA mới. |
| Authorization code của A được gửi đến callback B | B từ chối theo client/redirect binding. |
| ID token cho A có `aud` là A được gửi tới B | B từ chối. |
| Token từ issuer/tenant không tin cậy | B từ chối, không gắn nhầm tài khoản. |
| Callback OIDC có `state` hoặc `nonce` sai | B từ chối, không tạo/nâng mức phiên. |
| SAML assertion sai `InResponseTo`/audience | SP từ chối. |
| SAML `ForceAuthn` được gửi nhưng `AuthnInstant` không đủ mới | SP áp chính sách, không chấp nhận nếu yêu cầu độ mới chưa đạt. |
| Logout A nhưng giữ phiên IdP | Mở lại A có thể SSO; hệ thống hiển thị đúng phạm vi logout. |
| Logout tại IdP khi A/B còn phiên | Xác nhận cơ chế SLO/thu hồi; không mặc định A/B mất hiệu lực tức thì. |
| Logout B nhưng access token còn hạn | API xử lý token theo vòng đời thực; test đánh giá nguy cơ token còn sót. |
| Phiên B được step-up rồi quyền quản trị bị thu hồi | B phải từ chối thao tác quản trị theo quyền hiện tại. |
| Kết quả step-up từ session B1 đem dùng cho B2 | Từ chối do sai session/transaction binding. |
| Người dùng chuyển tài khoản tại IdP giữa chừng | RP không gắn assertion của tài khoản mới vào session cũ ngoài ý định. |
| Email IdP giống email tài khoản RP nhưng `(iss, sub)` khác | Không tự account-linking hoặc chiếm tài khoản. |
| Mất mạng trong lúc back-channel logout | Có chính sách xử lý phiên còn sót và giám sát lỗi truyền sự kiện. |
| Refresh token được đổi để lấy ID/access token mới | Không mặc định có authentication event mới. |
| Phiên IdP hết hạn nhưng phiên B còn hiệu lực | B tuân thủ chính sách B, yêu cầu reauth khi cần; không khẳng định logout đã lan truyền. |
| Người dùng chỉ có phương thức MFA yếu khi vào hành động nhạy cảm | Không tự hạ policy; cung cấp enrollment/recovery an toàn. |

Kiểm thử chỉ dùng tài khoản và môi trường đã được cấp quyền. Không giả mạo login người khác hoặc thử đánh cắp token thật để thực hiện bài tập.

## 16. Giám sát và vận hành

### Sự kiện cần ghi ở cả IdP và RP

- IdP: thời điểm/phương thức xác thực, mức bảo đảm, yêu cầu reauthentication, lỗi MFA, thay đổi credential và thu hồi phiên.
- RP: lần xác nhận assertion, issuer/subject, session ID tham chiếu đã được bảo vệ, yêu cầu step-up, lý do từ chối, sự kiện logout và thay đổi quyền.
- Liên hệ theo **transaction/correlation ID**, nhưng không đưa assertion/token bản rõ vào log.
- Quan sát **trượt chính sách**: một RP cấp phiên cao dù claim MFA thiếu hoặc không đủ mới.
- Theo dõi lỗi callback, redirect, refresh token, SLO/back-channel logout và các phiên tồn tại bất thường.

**Không log:** mật khẩu, mã OTP, TOTP seed, private key, session cookie, ID/access/refresh token hoặc dữ liệu sinh trắc thô. Áp dụng giới hạn truy cập, retention và quyền riêng tư.

### Chỉ số hữu ích

| Chỉ số | Mục đích |
| --- | --- |
| Tỷ lệ SSO thành công theo RP | Đánh giá trải nghiệm và lỗi tích hợp. |
| Số lần B yêu cầu reauthentication/step-up | Nhận diện mức sử dụng chính sách cao. |
| Tỷ lệ xác thực mới thành công/thất bại | Phân biệt lỗi thiết bị, IdP và chính sách. |
| Tỷ lệ RP từ chối do `auth_time`/`acr` không đạt | Phát hiện tình trạng bảo đảm không phù hợp. |
| Số phiên còn tồn tại sau logout | Đo hiệu quả SLO và cơ chế thu hồi. |
| Lỗi liên kết account/issuer/subject | Phát hiện mapping sai và nguy cơ chiếm tài khoản. |
| Số lượt thu hồi credential dẫn đến yêu cầu step-up mới | Đánh giá phản ứng khi có sự cố. |

## 17. Checklist thiết kế và đánh giá

- [ ] Phân biệt được **IdP session**, **phiên riêng tại RP** và **authentication event**.
- [ ] Biết SSO thành công không đồng nghĩa người dùng vừa hoàn thành MFA mới.
- [ ] Phân biệt `iat`/`exp` của token với `auth_time` và độ mới xác thực.
- [ ] Có quy tắc reauthentication và step-up theo **tài khoản, ứng dụng, tài nguyên và hành động**.
- [ ] Biết yêu cầu `max_age`/`prompt` và **kiểm kết quả `auth_time`** theo OIDC.
- [ ] Nếu dùng `acr`/`amr`, IdP–RP có thỏa thuận rõ ý nghĩa và các mức bảo đảm.
- [ ] Không coi một chuỗi `mfa` chung là bằng chứng phishing-resistant.
- [ ] RP xác minh ID token, issuer, audience, state/nonce, thời hạn và client binding.
- [ ] Dùng định danh ổn định theo `(iss, sub)`, không tự liên kết account chỉ vì email trùng.
- [ ] Với SAML, biết `ForceAuthn`, `RequestedAuthnContext`, `AuthnInstant` và các phép kiểm assertion.
- [ ] Phiên RP chỉ được nâng mức sau **kết quả đáng tin cậy** và đúng session/transaction.
- [ ] Authentication và authorization được kiểm tra **tách biệt**.
- [ ] Có chính sách chống session fixation, session theft và token replay.
- [ ] Mô tả rõ local logout, IdP logout và federated SLO không phải một thao tác giống nhau.
- [ ] Có cơ chế thu hồi session/token và xử lý trường hợp logout lan truyền không đầy đủ.
- [ ] Enrollment và recovery MFA tại IdP đủ mạnh vì một lần chiếm IdP có thể ảnh hưởng nhiều RP.
- [ ] Đã kiểm thử các trường hợp chuyển từ A sang B, token mới nhưng MFA cũ, đổi account và logout không đồng bộ.
- [ ] Có log tương quan giữa IdP/RP nhưng không lưu secret hoặc token bản rõ.
- [ ] Người dùng được cung cấp hướng dẫn về **đăng xuất khỏi ứng dụng** và **đăng xuất khỏi hệ thống định danh**.
- [ ] Thiết kế hỗ trợ phương thức xác thực phù hợp khả năng tiếp cận của người dùng.

**Kết luận:** SSO giúp người dùng truy cập nhiều ứng dụng thuận tiện hơn, nhưng **phiên SSO không phải bằng chứng xác thực mới**. IdP và mỗi ứng dụng quản lý những phiên, quyền và thời hạn khác nhau. Khi ứng dụng B yêu cầu mức bảo đảm cao hoặc thao tác nhạy cảm, B phải **yêu cầu và kiểm chứng reauthentication/step-up** bằng kết quả đáng tin cậy như `auth_time` và authentication context, không dựa vào thời điểm token được phát hành hay cờ do client tự khai. Đồng thời, hệ thống phải xử lý logout, thu hồi, account linking và session security như những bài toán riêng. Sự phân tách rõ ràng đó giúp MFA có hiệu lực **đúng ứng dụng, đúng người dùng và đúng thời điểm**.

### Tài liệu tham khảo tiêu chuẩn

- [OpenID Connect Core 1.0 – Authentication Request, ID Token, max_age, auth_time, acr/amr](https://openid.net/specs/openid-connect-core-1_0.html)
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html)
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html)
- [OpenID Connect Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html)
- [OASIS – SAML 2.0 Technical Overview](https://docs.oasis-open.org/security/saml/Post2.0/sstc-saml-tech-overview-2.0.html)
- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [NIST SP 800-63C-4 – Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html)
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
