# Phân biệt phiên ứng dụng, phiên IdP và phiên trong hệ thống liên kết

## 1. Tình huống mở đầu: đăng xuất một ứng dụng có nghĩa đã đăng xuất tất cả?

Mai đăng nhập vào cổng danh tính của công ty bằng passkey có xác minh người dùng. Sau đó Mai mở ứng dụng nhân sự và ứng dụng tài chính mà không nhập lại mật khẩu. Đến cuối ngày, Mai bấm **Đăng xuất** trong ứng dụng nhân sự, nhưng ứng dụng tài chính vẫn hoạt động. Mai mở lại nhân sự và có thể đăng nhập nhanh mà không nhìn thấy màn hình MFA.

Đây **không nhất thiết là lỗi**: có thể đang tồn tại những phiên khác nhau với chủ sở hữu, cookie, thời hạn và quy tắc thu hồi riêng. Nếu người thiết kế nhầm chúng thành “một phiên SSO duy nhất”, hệ thống rất dễ:

- Tưởng người dùng vừa thực hiện MFA dù IdP chỉ dùng lại phiên cũ.
- Tưởng logout một ứng dụng sẽ tự hủy phiên ở mọi ứng dụng khác.
- Dùng thời điểm phát hành token mới để thay cho **thời điểm xác thực thực tế**.
- Không thu hồi đúng phiên khi thiết bị bị mất hoặc tài khoản bị chiếm.

Bài học thuộc chương **Phiên xác thực và liên kết định danh**, trong module **xác thực đa yếu tố (MFA)**. Kiến thức áp dụng cho bảo mật nói chung, không phụ thuộc ngôn ngữ lập trình, hệ điều hành hoặc nhà cung cấp.

**Sau bài học, bạn cần phân biệt được** phiên tại ứng dụng (RP/SP), phiên tại nhà cung cấp danh tính (IdP), và ngữ cảnh/quan hệ phiên trong hệ thống liên kết (*federation*); giải thích vòng đời đăng nhập, SSO, xác thực lại, logout và thu hồi; nhận diện thông tin MFA nào ứng dụng có thể tin cậy.

## 2. Các vai trò: người dùng, RP, IdP và federation

- **Người dùng** (*subscriber/end user*): chủ thể muốn truy cập một hoặc nhiều ứng dụng.
- **Relying Party (RP)**: ứng dụng dựa vào kết quả xác thực của đơn vị khác để tạo phiên hoặc cấp quyền. Trong SAML, vai trò gần tương ứng thường được gọi là **Service Provider (SP)**.
- **Identity Provider (IdP)**: dịch vụ xác thực người dùng và phát hành kết quả/assertion mà RP được cấu hình tin cậy.
- **Federation**: quan hệ tin cậy và cơ chế truyền kết quả định danh/xác thực giữa IdP và RP. Thường sử dụng **OpenID Connect (OIDC)** hoặc **SAML 2.0**.
- **Authenticator**: phương tiện người dùng dùng để chứng minh một hoặc nhiều yếu tố, như passkey, khóa bảo mật, TOTP. Các bước này có thể diễn ra tại IdP mà RP không trực tiếp thấy password/OTP.

**SSO (Single Sign-On)** là trải nghiệm người dùng đã xác thực tại một hệ thống danh tính có thể truy cập nhiều RP mà không phải trình đầy đủ bằng chứng đăng nhập từ đầu mỗi lần, tùy chính sách. SSO **không đồng nghĩa** một cookie dùng chung cho mọi website hoặc một phiên toàn cục tự kết thúc đồng thời.

### 2.1. Ba khái niệm “phiên” cần phân biệt

| Khái niệm | Nơi duy trì | Ý nghĩa | Ví dụ |
|---|---|---|---|
| **Phiên ứng dụng (RP session)** | Ứng dụng nhân sự hoặc tài chính | Người dùng được ứng dụng đó coi là đang đăng nhập, với quyền và thời hạn riêng | Cookie `hr_session` trên tên miền HR |
| **Phiên IdP (IdP/SSO session)** | Nhà cung cấp danh tính | IdP ghi nhận người dùng đã xác thực và có thể tái sử dụng trạng thái đó khi RP khác yêu cầu đăng nhập | Cookie SSO chỉ gửi cho miền của IdP |
| **Ngữ cảnh/quan hệ phiên liên kết (federated session context)** | Thông tin và ràng buộc giữa IdP và một hoặc nhiều RP | Liên hệ giữa sự kiện xác thực ở IdP và các phiên RP được tạo từ assertion; có thể có ID dùng để thông báo logout | `sid` theo triển khai OIDC, hoặc `SessionIndex` trong SAML |

**Độ chính xác thuật ngữ:** Không có yêu cầu chung rằng mọi federation phải tạo **một “phiên thứ ba” độc lập, có cookie và bộ đếm thời gian riêng**. Trong nhiều kiến trúc, “phiên liên kết” là **quan hệ và metadata để liên hệ những phiên đã có**, đôi khi được dùng cho quản lý logout. Nó khác với phiên RP và phiên IdP, nhưng **không nhất thiết là một đối tượng phiên duy nhất tồn tại ở mọi hệ thống**.

### 2.2. Cookie, token và phiên không phải một thứ

Một **cookie** có thể chứa session ID hoặc dữ liệu phiên được bảo vệ; một **token** có thể là assertion đăng nhập hoặc credential gọi API. Chúng có thể được dùng để **thiết lập hoặc truy xuất phiên**, nhưng không tự chứng minh có một phiên đồng nhất ở IdP và mọi RP.

Ví dụ: OIDC ID token xác nhận một sự kiện đăng nhập cho client; RP kiểm tra token rồi **tự tạo cookie phiên** cho người dùng. Sau khi cookie đã cấp, RP thường không kiểm tra lại ID token ở mọi request. Việc ID token hết hạn **không tự động làm phiên ứng dụng hết hạn**, trừ khi chính sách và triển khai liên kết hai điều đó.

## 3. Một lần MFA tại IdP có thể tạo nhiều phiên ứng dụng

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant HR as Ứng dụng nhân sự (RP A)
    participant IDP as IdP
    participant FIN as Ứng dụng tài chính (RP B)
    U->>HR: Mở trang nhân sự
    HR-->>U: Chuyển đến IdP
    U->>IDP: Đăng nhập + MFA theo chính sách
    IDP->>IDP: Tạo/duy trì phiên SSO
    IDP-->>HR: Kết quả OIDC/SAML hợp lệ
    HR->>HR: Kiểm tra kết quả, cấp phiên RP A
    U->>FIN: Mở trang tài chính
    FIN-->>U: Chuyển đến IdP
    IDP->>IDP: Kiểm tra phiên SSO và chính sách
    opt Không cần xác thực lại
        IDP-->>FIN: Kết quả xác thực dựa trên phiên IdP còn hợp lệ
    end
    FIN->>FIN: Kiểm tra kết quả, cấp phiên RP B
```

Sơ đồ chỉ trình bày **trình tự logic**, không biểu diễn mọi redirect hoặc token exchange của giao thức. Phiên RP A được ứng dụng nhân sự kiểm soát, phiên RP B được ứng dụng tài chính kiểm soát, còn phiên IdP thuộc IdP. Ba vòng đời này có thể thay đổi **độc lập** nếu không có cơ chế đồng bộ/thu hồi được thiết kế rõ.

### 3.1. Dòng thời gian ví dụ

| Thời điểm | Sự kiện | Phiên liên quan |
|---|---|---|
| **08:00** | Mai đăng nhập IdP với MFA | IdP tạo phiên SSO, ghi thời điểm xác thực |
| **08:05** | Mai mở ứng dụng nhân sự | RP A kiểm tra assertion rồi tạo phiên HR |
| **10:00** | Mai mở ứng dụng tài chính | IdP có thể dùng SSO session; RP B tạo phiên riêng |
| **12:00** | Phiên IdP hết hạn theo chính sách | Có thể không ảnh hưởng tức thời đến RP A/B đang còn hiệu lực |
| **13:00** | Mai vẫn dùng được HR bằng cookie HR còn hạn | Phiên RP A vẫn hoạt động theo chính sách của HR |
| **13:30** | Mai mở chức năng nhạy cảm trong Finance | RP B có thể yêu cầu MFA lại/step-up nếu cần |
| **14:00** | Mai logout HR | Thường chấm dứt phiên RP A; IdP và RP B có thể vẫn hoạt động |

Đây là **ví dụ giả định**, không phải thời hạn mặc định của một tiêu chuẩn. Chính sách từng IdP/RP, trình duyệt và cơ chế logout thực tế quyết định hành vi.

## 4. So sánh vòng đời và trách nhiệm

| Câu hỏi | Phiên ứng dụng (RP) | Phiên IdP | Ngữ cảnh phiên federation |
|---|---|---|---|
| **Ai tạo?** | RP sau khi xác thực/kiểm tra assertion | IdP sau khi xác thực người dùng | Các bên theo giao thức/triển khai khi thiết lập quan hệ SSO |
| **Dùng để làm gì?** | Cho người dùng dùng chức năng của **một ứng dụng** | Cho IdP nhận biết lần đăng nhập trước và quyết định có cần reauth | Liên hệ sự kiện/phiên phục vụ SSO, logout hoặc quản lý phiên liên kết |
| **Bằng chứng thường gặp?** | Session ID/cookie hoặc cơ chế phiên ứng dụng | SSO cookie/session record tại IdP | Assertion, `sid`, `SessionIndex` và metadata liên kết nếu có |
| **Thời hạn do ai quản lý?** | RP | IdP | Giao thức, chính sách và khả năng đồng bộ giữa các bên |
| **Đã có MFA chưa?** | Chỉ biết nếu RP xác minh được thông tin tin cậy và đủ mới | IdP biết phương thức và thời điểm xác thực thực tế | Có thể truyền một phần thông tin assurance, không tự bảo đảm RP áp đúng |
| **Logout ở đâu?** | RP có thể chấm dứt phiên của mình | IdP có thể chấm dứt phiên SSO | Có thể gửi thông báo/điều phối tới các RP liên quan |
| **Ảnh hưởng ứng dụng khác?** | Không mặc định | Không mặc định chấm dứt phiên RP đang tồn tại | Tùy cơ chế single logout, khả năng các RP thực thi và trạng thái mạng |

**Một phép thử tư duy:** Nếu HR vẫn có thể nhận cookie hợp lệ mà không liên hệ IdP, thì việc IdP hết hạn phiên SSO **không thể tự nhiên làm cookie HR biến mất**. Muốn logout/thu hồi xuyên ứng dụng phải có **giao thức truyền sự kiện và khả năng thực thi ở RP** hoặc một chính sách phiên có kiểm tra lại phù hợp.

## 5. OIDC: đăng nhập liên kết tạo phiên RP như thế nào?

Trong hệ thống dùng **OpenID Connect (OIDC)**, IdP thường đóng vai trò **OpenID Provider (OP)**, còn RP là **OIDC client**. Với ứng dụng web, một luồng phổ biến là **Authorization Code Flow**.

### 5.1. Các bước logic

1. Người dùng truy cập RP nhưng chưa có phiên hợp lệ. RP khởi tạo yêu cầu đăng nhập đến IdP/OP.
2. RP tạo các tham số chống giả mạo/phát lại và ràng buộc luồng, chẳng hạn **`state`**, **`nonce`** khi dùng và **PKCE** theo thiết kế/chuẩn áp dụng.
3. IdP kiểm tra **phiên SSO hiện có**. Nếu chưa có, không đủ mới hoặc không đạt assurance RP yêu cầu, IdP tiến hành xác thực/step-up theo chính sách.
4. IdP trả **authorization code** về đúng `redirect_uri` đã đăng ký. RP/client kiểm tra `state`, đổi code qua token endpoint và thực hiện các kiểm tra client/PKCE theo luồng.
5. RP xác minh **ID token** theo OIDC: issuer, audience, chữ ký/thuật toán tin cậy, hạn, nonce khi áp dụng, subject và điều kiện chính sách.
6. RP tạo **phiên ứng dụng riêng** với session ID an toàn, lưu thông tin đã được xác minh và quyết định quyền theo chính sách của RP.

```mermaid
flowchart LR
    B[Trình duyệt] -->|Cookie của RP A| RP[RP A]
    RP -->|OIDC authorization request| OP[IdP / OpenID Provider]
    B -->|Cookie của IdP khi duyệt IdP| OP
    OP -->|Authorization code qua browser| RP
    RP -->|Code + client/PKCE checks| OP
    OP -->|ID token / token response| RP
    RP -->|Tạo phiên cục bộ| S[Session store của RP A]
```

Sơ đồ lược bỏ một số redirect đi qua trình duyệt để nhấn mạnh **ranh giới tin cậy**. RP và IdP thường ở **hai hostname khác nhau**: cookie IdP không được sao chép sang RP để làm session cookie. RP phải kiểm tra assertion và **tự cấp phiên của mình**.

### 5.2. ID token, access token và session cookie khác nhau

| Giá trị | Mục đích chính | Không nên dùng làm |
|---|---|---|
| **ID token** | Assertion về sự kiện xác thực người dùng, được phát hành cho đúng OIDC client | Bearer token để truy cập API bất kỳ |
| **Access token** | Credential để gọi **resource server** theo audience/scope/quyền được cấp | Bằng chứng mặc định rằng người giữ token vừa hoàn tất MFA |
| **Refresh token** | Xin access token mới theo chính sách, không yêu cầu người dùng tương tác mỗi lần | Bằng chứng rằng có một lần MFA mới |
| **Cookie phiên RP** | Truy xuất phiên do RP quản lý tại tên miền RP | Cookie SSO của IdP hoặc credential được dùng tại mọi RP |
| **Cookie phiên IdP** | Duy trì đăng nhập với IdP | Quyền trực tiếp truy cập chức năng của RP nếu chưa có ràng buộc tin cậy |

**Quan trọng:** Token được phát hành lúc 11:00 có thể phản ánh sự kiện xác thực lúc 08:00. Việc **ID token còn hạn hoặc mới phát hành** không tự bảo đảm **MFA vừa được thực hiện**. Tương tự, access token đã hết hạn không tự bắt RP phải xóa phiên ứng dụng nếu RP vẫn dùng cơ chế cookie riêng; RP cần quyết định khi nào phải lấy token mới, chặn API hoặc yêu cầu đăng nhập lại.

### 5.3. Không “tin token chỉ vì có chữ ký”

RP cần tin cậy **issuer cụ thể**, kiểm tra token dành cho **đúng client** và ràng buộc kết quả với luồng đã bắt đầu; một ID token hợp lệ cho client X không được dùng như ID token của client Y. Với hệ thống nhiều IdP, cần ngăn **mix-up giữa issuer và kết quả callback**. Khi kiểm tra access token, API phải xác minh **đối tượng nhận**, phạm vi và quyền tương ứng; không tự xem mọi JWT từ cùng IdP là được phép.

## 6. SAML: assertion và SessionIndex không phải cookie dùng chung

Trong **SAML 2.0**, IdP phát **assertion** về người dùng và sự kiện xác thực cho SP (ứng dụng). Assertion có thể chứa một `AuthnStatement` cho biết thông tin như thời điểm xác thực, ngữ cảnh xác thực, và khi dùng, **`SessionIndex`** để tham chiếu phiên trong các luồng quản lý phiên/logout.

Ví dụ minh họa ý nghĩa các trường, **không phải XML assertion hoàn chỉnh có thể đưa vào hệ thống thật**:

```text
SAML Assertion (mô tả)
  Issuer           = IdP đã được SP tin cậy
  Subject          = người dùng tại IdP
  Audience         = SP được phép nhận
  Conditions       = điều kiện thời gian và đối tượng
  AuthnStatement:
    AuthnInstant    = thời điểm xác thực ở IdP
    SessionIndex    = định danh tham chiếu phục vụ quản lý phiên nếu có
    SessionNotOnOrAfter = mốc không được dùng phiên theo ý nghĩa SAML khi có
    AuthnContext    = ngữ cảnh/phương thức xác thực theo chính sách
```

SP phải xác minh **chữ ký và nguồn tin cậy**, audience, subject, conditions, ngữ cảnh request/response, chống phát lại assertion, và các yếu tố giao thức cần thiết. Sau đó SP có thể tạo **phiên riêng** cho người dùng.

**Ba điểm không được nhầm:**

1. `SessionIndex` là **giá trị tham chiếu phiên** trong SAML, hữu ích khi phối hợp Single Logout; **không phải** cookie để đăng nhập trực tiếp vào SP.
2. `SessionNotOnOrAfter` trong `AuthnStatement`, khi có, có ý nghĩa theo giao thức SAML; **không đồng nghĩa** mọi phiên cục bộ đã bị chấm dứt ngay nếu SP không áp dụng/đồng bộ chính sách.
3. Một SAML assertion chỉ còn hiệu lực để trình trong khoảng thời gian quy định **không có nghĩa phiên SP đã tạo sẽ hết hạn cùng lúc**. SP cần chính sách session và logout riêng.

**So với OIDC:** Cả OIDC và SAML đều cho phép IdP truyền kết quả xác thực tới RP/SP, nhưng **cách biểu diễn assertion, liên kết phiên và logout khác nhau**. Không suy diễn trực tiếp `SessionIndex` bằng mọi `sid` OIDC hoặc coi một trong hai luôn tồn tại.

## 7. MFA được IdP thực hiện, RP cần kiểm tra điều gì?

Trong federation, RP thường **không trực tiếp nhìn thấy** vân tay, mật khẩu hoặc mã OTP người dùng đã sử dụng tại IdP. RP phụ thuộc vào **assertion và hợp đồng tin cậy** để biết mức bảo đảm của sự kiện xác thực.

| Thông tin | Ý nghĩa | Sai lầm thường gặp |
|---|---|---|
| **`auth_time` (OIDC)** | Thời điểm người dùng được xác thực theo quy tắc IdP | Nhầm với `iat` là lúc token phát hành |
| **`amr` (OIDC, khi có)** | Phương thức xác thực được khai báo, theo ngữ nghĩa của nhà cung cấp/thỏa thuận | Chỉ cần chuỗi “mfa” là chắc chắn chống phishing |
| **`acr` (OIDC, khi có)** | Lớp/ngữ cảnh bảo đảm xác thực được IdP khai báo | Tưởng mọi IdP định nghĩa mức ACR giống nhau |
| **SAML AuthnContext** | Bối cảnh xác thực theo SAML và thỏa thuận tin cậy | Coi mọi assertion SAML đều tương đương một mức MFA |
| **Session ID/cookie RP** | Cho phép RP sử dụng phiên đã cấp | Nghĩ chính cookie tạo thêm yếu tố xác thực mới |

**Ví dụ:** RP tài chính yêu cầu phishing-resistant MFA trong vòng một khoảng thời gian ngắn trước khi duyệt giao dịch. IdP có thể đã xác thực bằng password + TOTP lúc sáng; đó là MFA nhưng **không mặc định chống phishing**, và thời điểm có thể đã quá cũ. RP phải xác định yêu cầu này đã được đáp ứng hay chưa dựa trên **ngữ nghĩa assurance mà các bên thống nhất**, chứ không chỉ vì IdP đã cấp một token hợp lệ.

### 7.1. Xác thực lại (*reauthentication*) và tăng mức (*step-up*)

- **Reauthentication:** yêu cầu người dùng trình lại bằng chứng để làm mới kết luận xác thực.
- **Step-up:** yêu cầu mức assurance mạnh hơn, ví dụ từ password/TOTP sang passkey hoặc khóa bảo mật với user verification theo chính sách.
- **Session refresh:** gia hạn hoặc cấp token mới dựa vào phiên/refresh token hiện có; **không mặc nhiên** là reauthentication.

OIDC có những tham số như `max_age`, `prompt` và `acr_values` trong những tình huống phù hợp. Ví dụ `max_age=0` hướng tới yêu cầu xác thực lại; khi `max_age` được yêu cầu theo OIDC, RP cần kiểm tra **`auth_time`** trong ID token trả về. Việc yêu cầu `acr_values` **không tự bảo đảm** IdP sẽ đạt mức mong muốn: cần kiểm tra kết quả và hành vi của nhà cung cấp.

Trong SAML, SP có thể đưa yêu cầu về xác thực lại hoặc lớp xác thực theo khả năng giao thức/IdP, nhưng cũng cần **xác minh assertion thực tế**. Không coi một redirect qua trang IdP là bằng chứng người dùng đã làm MFA mới nếu IdP chỉ sử dụng SSO cookie đang còn hiệu lực.

### 7.2. Bảo đảm phiên RP có thể giảm theo thời gian

RP có thể ghi lại mức assurance và thời điểm xác thực đã được tin cậy, rồi kiểm tra theo **từng hành động**:

- Xem trang tin nội bộ: phiên RP đang hợp lệ và có quyền thích hợp có thể đủ.
- Xem hồ sơ nhạy cảm: kiểm tra mức bảo đảm và rủi ro phiên.
- Đổi email khôi phục hoặc thêm authenticator: thường cần xác thực lại gần thời điểm thao tác.
- Phê duyệt thanh toán: có thể cần step-up và xác nhận **nội dung giao dịch cụ thể**.

**Không lấy `iat` của token refresh mới để đặt lại `auth_time` của người dùng.** Hai đồng hồ này đo **hai sự kiện khác nhau**.

## 8. Thời hạn và điểm chấm dứt của các phiên độc lập

Để thiết kế đúng, hãy xem **ít nhất bốn đồng hồ**:

1. **Thời gian phiên IdP:** IdP có thể yêu cầu người dùng đăng nhập lại sau giới hạn idle/absolute theo chính sách.
2. **Thời gian phiên RP:** ứng dụng tự quyết định hết hạn, gia hạn hoặc thu hồi session của mình.
3. **Thời gian hiệu lực token:** `exp` của ID/access token, vòng đời refresh token, authorization code... là các giới hạn riêng theo loại.
4. **Độ mới của sự kiện xác thực:** `auth_time` hoặc bằng chứng tương đương, dùng để xét liệu MFA/step-up có đủ gần một hành động nhạy cảm hay không.

| Sự kiện | Hậu quả trực tiếp thường thấy | Điều **không** tự xảy ra |
|---|---|---|
| **IdP session hết hạn** | Lần xác thực mới tại IdP có thể yêu cầu đăng nhập lại | Các phiên cục bộ RP đang tồn tại không mặc nhiên mất hiệu lực |
| **RP A session hết hạn** | RP A yêu cầu thiết lập phiên mới | Không làm logout IdP hay RP B |
| **Access token hết hạn** | API từ chối token đó; client có thể cần token mới | Không tự làm mất IdP session hoặc RP session |
| **Refresh token bị thu hồi** | Không thể dùng token đó để nhận access token tiếp | Access token đã cấp có thể còn hiệu lực tới hạn nếu không có biện pháp khác |
| **MFA đã quá cũ theo policy** | Hành động nhạy cảm có thể đòi reauth/step-up | Không nhất thiết phải đóng mọi phiên dùng tác vụ ít nhạy cảm |
| **IdP thay đổi quyền/tình trạng tài khoản** | IdP có thể ngừng cấp token mới, gửi sự kiện hoặc khóa phiên | Các RP đang giữ phiên cục bộ có thể chưa biết ngay nếu không có đồng bộ |

**Đừng chọn TTL chỉ dựa vào một nguồn.** Ví dụ RP cần bảo vệ dữ liệu tài chính có thể đặt thời hạn phiên và giới hạn reauthentication **ngắn hơn** IdP. Ứng dụng ít nhạy cảm có thể cho thời hạn khác, nhưng vẫn phải có chính sách thu hồi khi tài khoản bị khóa hoặc bị chiếm.

### 8.1. “Remember me” và “trusted device”

Tùy nhà cung cấp, các chức năng ghi nhớ thiết bị hoặc giảm yêu cầu MFA có thể thay đổi **chính sách thử thách tại IdP**, không tự tăng mức bảo đảm của sự kiện xác thực. RP cần hiểu các claims đáng tin cậy được IdP phát hành. Không coi cookie “trusted device” hoặc một phiên được ghi nhớ là **một yếu tố MFA mới**.

### 8.2. Trình duyệt đóng không luôn đồng nghĩa logout

Một số cookie là session cookies, một số được lưu bền hơn; trình duyệt có thể khôi phục phiên sau khi mở lại. Logout đáng tin phải **làm mất hiệu lực phía server** hoặc áp dụng phương thức thu hồi phù hợp, không chỉ kỳ vọng việc đóng tab xóa được cookie.

## 9. Logout: tại RP, tại IdP và trên toàn hệ thống liên kết

Có ba phạm vi logout phổ biến, với cam kết khác nhau:

### 9.1. Local logout tại một ứng dụng

Mai bấm Logout tại HR. HR vô hiệu hóa session record/cookie của HR, xóa trạng thái ứng dụng và chặn request dùng session cũ. **Phiên IdP vẫn có thể còn**, nên nếu Mai mở lại HR, HR chuyển qua IdP và IdP có thể đăng nhập tự động nhờ SSO cookie.

Vì thế “vừa logout rồi mở lại được ngay” **không nhất thiết** có nghĩa HR quên thu hồi session cũ. Cần xác định HR đã cấp **session mới** nhờ lần SSO tiếp theo hay vô tình tiếp tục chấp nhận session cũ.

### 9.2. Logout tại IdP

Mai logout khỏi cổng danh tính. IdP chấm dứt phiên SSO của mình. **RP A/B không mặc định mất phiên đang có**, trừ khi RP nhận/xử lý một tín hiệu logout, token bị vô hiệu hóa theo thiết kế, hoặc RP tự hết hạn/kiểm tra lại.

Nếu mong muốn “logout khỏi IdP = không còn truy cập bất kỳ ứng dụng nào”, kiến trúc phải có **cơ chế lan truyền logout/thu hồi đến các RP**, hoặc chính sách phiên đủ ngắn và kiểm tra trạng thái phù hợp. Không thể chỉ dựa vào thao tác xóa cookie IdP.

### 9.3. Single Logout (SLO) hoặc logout phối hợp liên kết

Một số hệ thống hỗ trợ **logout xuyên các RP có liên quan**. Ví dụ:

- **SAML Single Logout:** sử dụng thông điệp giao thức và thông tin phiên như `SessionIndex` để một bên yêu cầu bên kia kết thúc phiên.
- **OIDC Front-Channel Logout:** thông báo logout qua trình duyệt; phụ thuộc khả năng trình duyệt nhận/xử lý request và chính sách cookie.
- **OIDC Back-Channel Logout:** IdP gửi **logout token** qua kênh server-to-server cho RP, RP xác minh token và định vị phiên liên quan để thu hồi.

**Quan trọng:** Những cơ chế này đòi hỏi **IdP/RP hỗ trợ, cấu hình tin cậy, định danh phiên tương ứng và xử lý lỗi**. Không phải mọi hệ thống tự động có SLO, cũng không bảo đảm một RP đang offline đã thu hồi phiên ngay thời điểm IdP gửi tín hiệu.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as RP A
    participant OP as IdP
    participant B as RP B
    U->>OP: Yêu cầu logout tại IdP
    OP->>OP: Hủy IdP session
    opt Có cơ chế SLO / back-channel đã cấu hình
        OP-->>A: Thông báo logout liên quan phiên
        OP-->>B: Thông báo logout liên quan phiên
        A->>A: Xác minh, đối chiếu và thu hồi RP A session
        B->>B: Xác minh, đối chiếu và thu hồi RP B session
    end
    Note over A,B: Nếu không có/thất bại SLO, RP session có thể còn sống theo TTL riêng
```

### 9.4. Khi nhận logout token, RP phải làm gì?

Với OIDC Back-Channel Logout, RP phải xác minh **đúng token logout theo đặc tả**, gồm issuer, audience, chữ ký, thời hạn/nhãn sự kiện phù hợp và các điều kiện khác; sau đó đối chiếu **`sid` và/hoặc `sub`** theo thiết kế để thu hồi đúng phiên. Không lấy một chuỗi `sid` bất kỳ từ request không xác thực rồi hủy tùy ý các session của người dùng.

**Đừng coi `sid` là bearer access token.** Nó là tham chiếu hữu ích trong ngữ cảnh phiên liên kết, không tự cấp quyền gọi API. Kể cả có `sid`, RP vẫn phải ánh xạ nó đến phiên cục bộ một cách chính xác (có thể một quan hệ liên kết tương ứng với nhiều phiên cục bộ tùy thiết kế).

### 9.5. Logout và revocation không phải một thao tác

- **Logout RP:** kết thúc phiên tại một ứng dụng.
- **Logout IdP:** kết thúc SSO tại IdP; có thể kích hoạt SLO tùy hỗ trợ.
- **Thu hồi refresh token:** chặn khả năng nhận token tiếp theo qua credential đó.
- **Thu hồi access token:** đòi hỏi cơ chế phù hợp; token tự chứa có thể còn hợp lệ đến khi hết hạn nếu resource server không kiểm tra trạng thái thu hồi.
- **Khóa tài khoản:** cần chính sách tác động đến các phiên và credential đã phát hành tại những nơi đang sử dụng.

Ứng phó sự cố phải **liệt kê từng loại credential/phiên cần chặn**, thay vì chỉ “bấm nút Logout” rồi mặc định toàn bộ SSO đã biến mất.

## 10. Các rủi ro bảo mật do nhầm ranh giới phiên

| Rủi ro | Nhầm lẫn cốt lõi | Cách giảm thiểu |
|---|---|---|
| **Session fixation** | RP nâng pre-auth session ID cũ thành full session sau SSO | Tạo/luân chuyển session ID an toàn khi đăng nhập hoặc tăng quyền |
| **Chiếm session RP** | Tưởng MFA ở IdP bảo vệ mọi cookie RP | Bảo vệ cookie, timeout, revocation, reauth cho thao tác nhạy cảm |
| **SSO session bị chiếm** | Tưởng từng RP tự phát hiện IdP session bị chiếm | Bảo vệ IdP, kiểm soát thiết bị, giám sát và chính sách phát hành assertion |
| **MFA quá cũ** | Dùng `iat` mới thay cho `auth_time` | Kiểm tra thời điểm xác thực thực, step-up khi policy yêu cầu |
| **Lẫn IdP/issuer** | Chỉ kiểm tra chữ ký JWT mà không xác định đúng nguồn/đích | Kiểm tra issuer, audience, flow binding và issuer mix-up |
| **Token substitution** | Dùng ID token của một client làm access token cho API | Phân biệt loại token, audience, scope và mục đích |
| **SAML assertion replay** | Chấp nhận lại response cũ hoặc response dành cho SP khác | Kiểm tra conditions, recipient, InResponseTo khi áp dụng và chống replay |
| **Logout không lan truyền** | Nghĩ xóa cookie IdP là mọi RP đã logout | Thiết kế SLO, TTL, đối soát và thu hồi tại RP |
| **CSRF/login CSRF** | Không ràng buộc callback đăng nhập với request RP đã khởi tạo | `state`/correlation, PKCE, nonce theo luồng, kiểm tra origin/CSRF |
| **Phụ thuộc IdP không có fallback an toàn** | IdP lỗi thì RP cho phép quyền nhạy cảm chỉ bằng token không đủ bảo đảm | Fail closed cho hành động cần fresh MFA, recovery được thiết kế riêng |

### 10.1. Phishing-resistant MFA vẫn cần bảo vệ session

WebAuthn/FIDO2 giúp chống lừa người dùng trình bằng chứng sử dụng được cho tên miền khác nhờ cơ chế ràng buộc RP ID/origin. Nhưng sau đó RP có thể cấp **cookie phiên**. Cookie này có thể bị đánh cắp theo một đường khác, ví dụ thiết bị bị chiếm hoặc ứng dụng có lỗ hổng; lúc đó cần phát hiện, chặn và thu hồi phiên.

Một RP yêu cầu assurance cao phải bảo vệ **cả luồng federation lẫn local session**: kết quả IdP được xác minh đúng, session ID được tạo ngẫu nhiên, cookie có thuộc tính phù hợp (`Secure`, `HttpOnly`, `SameSite` theo ngữ cảnh), kiểm soát CSRF và timeout, có khả năng reauthenticate/step-up.

### 10.2. Thiết kế nhiều IdP hoặc đa tenant

Nếu ứng dụng chấp nhận nhiều IdP, cần ràng buộc rõ **IdP đã chọn, issuer thực, client ID, subject và tenant**. Không dùng email hiển thị trùng nhau để tự gộp hai danh tính thuộc hai IdP khác nhau. Chủ thể `sub` thường được hiểu **trong phạm vi issuer**; cặp `(iss, sub)` là điểm nhận diện tin cậy phổ biến hơn một email có thể thay đổi.

Lỗi gộp danh tính hoặc kiểm tra token từ sai tenant có thể tạo lỗi **ủy quyền liên tài khoản**, ngay cả khi mỗi IdP tự yêu cầu MFA đúng cách.

## 11. Bốn tình huống thực tế để chọn đúng hành động

### Tình huống A — Logout HR, mở lại HR không cần nhập MFA

**Bối cảnh:** Mai đăng xuất ứng dụng HR rồi mở lại; IdP vẫn có phiên SSO và đưa Mai quay lại HR ngay.

**Phân tích:** Nếu HR thực sự hủy session cũ và tạo **session mới sau khi xác minh assertion mới**, local logout có thể hoạt động đúng. Hệ thống đơn giản đang dùng **phiên IdP còn hợp lệ** để xác thực liên kết. Nếu mục tiêu sản phẩm là **đăng xuất khỏi tất cả ứng dụng**, phải có UX và cơ chế logout IdP/federation phù hợp, không chỉ gọi local logout.

**Điểm kiểm tra:** Session ID HR trước và sau, trạng thái phiên HR cũ, sự kiện đăng nhập mới qua IdP, yêu cầu xác thực lại khi chính sách cần.

### Tình huống B — IdP hết phiên, Finance vẫn cho xem dashboard

**Bối cảnh:** IdP hết SSO session lúc 12:00 nhưng phiên Finance còn hiệu lực tới 15:00.

**Phân tích:** Điều này có thể đúng theo thiết kế. Finance dựa vào **phiên ứng dụng cục bộ** đã tạo trước đó; không nhất thiết gọi IdP trên mọi request. Tuy nhiên Finance cần giới hạn phiên riêng, xác định hành động nào buộc liên hệ IdP để reauthenticate, và có đường nhận/áp dụng tín hiệu tài khoản bị vô hiệu hóa khi chính sách đòi hỏi.

**Không nên kết luận:** IdP hết hạn thì mọi API Finance chắc chắn phải từ chối ngay; hoặc Finance cứ còn cookie là được phép phê duyệt giao dịch lớn mà không kiểm tra độ mới.

### Tình huống C — Chuyển tiền yêu cầu MFA vừa thực hiện

**Bối cảnh:** Mai đăng nhập IdP bằng TOTP lúc 08:00, mở Finance lúc 10:00 nhờ SSO; lúc 16:00 muốn duyệt chuyển tiền. Finance nhận ID token vừa phát hành nhưng `auth_time` vẫn phản ánh 08:00.

**Phân tích:** Finance phải kiểm tra **freshness** và mức phương thức theo policy. Nếu cần phishing-resistant MFA mới gần thời điểm duyệt, nó phải yêu cầu IdP **reauthentication/step-up** phù hợp và kiểm tra kết quả; không lấy `iat` mới làm bằng chứng. Với giao dịch quan trọng, có thể còn cần **xác nhận nội dung giao dịch** như người thụ hưởng và số tiền.

### Tình huống D — Nghỉ việc, SSO đã khóa nhưng phiên ứng dụng còn tồn tại

**Bối cảnh:** Tài khoản nhân viên bị vô hiệu hóa tại IdP. Người đó vẫn có một phiên ứng dụng quản trị đã mở trước đó và chưa hết hạn.

**Phân tích:** IdP ngừng phát assertion mới chưa đủ nếu ứng dụng không kiểm tra trạng thái thu hồi và không nhận logout/security event. Cần quy trình **deprovisioning và session revocation giữa IdP/RP**, phối hợp SLO nếu hỗ trợ hoặc chính sách timeout/kiểm tra trạng thái, đồng thời thu hồi API/refresh token và quyền liên quan.

**Điểm kiểm tra:** Phạm vi các RP đã phát phiên, các phiên đang hoạt động, token còn hiệu lực, thời điểm khóa tài khoản và thời gian từ khi phát hiện đến khi các ứng dụng ngừng cấp quyền.

## 12. Khảo sát sự cố: phải thu hồi ở đâu?

**Giả định:** Bộ phận bảo mật nghi ngờ cookie phiên HR bị đánh cắp, nhưng chưa có bằng chứng IdP hoặc các ứng dụng khác bị xâm phạm.

Trình tự điều tra và xử lý theo chính sách:

1. **Xác nhận phạm vi:** định danh tài khoản, HR session ID được tham chiếu an toàn, thiết bị, thời điểm MFA/đăng nhập, các request bất thường. Không sao chép cookie hoặc bearer token thật vào ticket.
2. **Cô lập phiên bị nghi lộ:** thu hồi phiên HR tương ứng hoặc các phiên HR liên quan nếu cần; chặn hành động nhạy cảm cho đến khi kiểm tra.
3. **Xem xét nguồn gốc:** có dấu hiệu lấy cookie qua thiết bị, trình duyệt/extension, ứng dụng hay phishing relay không? Có lý do nghi phiên IdP cũng bị lộ không?
4. **Mở rộng khi có bằng chứng:** nếu IdP session bị chiếm, kết thúc SSO session, yêu cầu xác thực lại, thu hồi các token cần thiết và kích hoạt thông báo logout tới RP hỗ trợ.
5. **Kiểm tra các RP khác:** xác định ứng dụng nào có phiên còn hoạt động, cách thu hồi và các hành động đã thực hiện; không cho rằng chỉ một logout giải quyết mọi nơi.
6. **Khôi phục an toàn:** bảo vệ endpoint, cập nhật policy, thông báo cho chủ tài khoản; kiểm tra phiên mới được tạo với mức bảo đảm đúng.

**Điều cần tránh:** Ngay khi phát hiện cookie HR bị lộ, không vội nói “MFA của IdP đã bị phá”; đồng thời cũng không được coi “IdP MFA thành công” là lý do bỏ qua khả năng session theft.

### Bảng xác định phạm vi thu hồi

| Bằng chứng/nghi vấn | Nơi cần xem xét hành động | Lưu ý |
|---|---|---|
| Chỉ cookie HR bị lộ | Phiên cục bộ HR và endpoint người dùng | IdP có thể vẫn an toàn, nhưng cần điều tra |
| IdP SSO cookie bị lộ | Phiên IdP, việc phát assertion/token mới và các RP liên quan | RP có thể vẫn giữ phiên cũ sau khi IdP logout |
| Refresh token của client bị lộ | Authorization server, refresh token family và access tokens liên quan | Token đã phát hành có thể còn hạn |
| Tài khoản bị vô hiệu hóa | IdP, mọi RP/tài nguyên nhận quyền từ tài khoản | Cần deprovisioning và thu hồi tại nơi quyền thực sự được sử dụng |
| SAML SessionIndex hoặc OIDC sid xuất hiện trong log | Kiểm tra sự cần thiết và mức lộ metadata | ID tham chiếu không tự là bearer token, nhưng vẫn cần hạn chế rò rỉ thông tin phiên |

## 13. Bài tập tự kiểm tra có hướng giải

### Bài 1 — Phiên nào đã kết thúc?

**Đề:** Người dùng logout tại RP A nhưng RP B vẫn hoạt động. IdP còn cookie SSO.

**Đáp án:** Local session RP A đã kết thúc nếu implementation đúng. RP B và IdP có vòng đời riêng. Muốn logout mọi nơi cần chính sách/cơ chế truyền sự kiện và xác minh kết quả thực thi ở các RP.

### Bài 2 — Token mới có nghĩa MFA mới?

**Đề:** IdP phát ID token lúc 15:00, trong khi `auth_time` là 09:00. Một ứng dụng yêu cầu MFA trong 10 phút gần nhất.

**Đáp án:** Không thể dựa vào `iat` 15:00. Phải kiểm tra `auth_time`/assurance tin cậy và yêu cầu reauthentication/step-up; token mới không đồng nghĩa người dùng vừa trình yếu tố.

### Bài 3 — SAML SessionIndex dùng làm gì?

**Đề:** SP lưu `SessionIndex` rồi dùng chuỗi đó như cookie để mở API.

**Đáp án:** Sai mục đích. `SessionIndex` là tham chiếu hỗ trợ quản lý phiên SAML, nhất là logout; không tự là credential cấp quyền truy cập. SP phải cấp/quản lý session riêng và bảo vệ API bằng session/token phù hợp.

### Bài 4 — RP không kiểm tra audience

**Đề:** Ứng dụng B chấp nhận ID token được IdP phát hành cho ứng dụng A, vì chữ ký hợp lệ.

**Đáp án:** Đây là lỗi xác minh token. B phải kiểm tra issuer, audience dành cho **đúng client B**, ngữ cảnh request và các điều kiện OIDC; chữ ký hợp lệ không cấp phép sử dụng ở mọi ứng dụng.

### Bài 5 — IdP logout có xóa cookie RP?

**Đề:** Người dùng bấm logout IdP; trình duyệt còn cookie của HR và HR vẫn chấp nhận.

**Đáp án:** Có thể do HR quản lý local session độc lập và chưa nhận/xử lý logout. Cần cấu hình SLO hoặc cơ chế thu hồi phù hợp, đồng thời đánh giá TTL và yêu cầu reauthentication của HR.

### Bài 6 — Một người dùng, nhiều nhà cung cấp

**Đề:** Hai IdP cùng phát thông tin email `mai@example.test`. RP tự gộp thành một tài khoản có quyền quản trị.

**Đáp án:** Không an toàn. Email không phải khóa định danh bất biến xuyên issuer. RP nên gắn danh tính với **issuer và subject**, quy định rõ chính sách liên kết tài khoản, tenant và quyền; không tự gộp chỉ từ email.

### Bài 7 — SSO nhanh nhưng chức năng nhạy cảm cần xác thực lại

**Đề:** RP muốn người dùng không phải nhập MFA khi xem dashboard nhưng phải xác minh lại khi thêm security key.

**Đáp án:** Giữ phiên RP cho tác vụ thường theo chính sách, nhưng với thay đổi nhạy cảm yêu cầu **reauthentication/step-up tại IdP** với mức assurance và độ mới phù hợp. RP kiểm tra kết quả, không coi chuyển hướng qua IdP là đủ.

### Bài 8 — Back-channel logout chỉ có một số RP thực thi

**Đề:** IdP đã gửi logout event nhưng một RP offline chưa xử lý; quản trị viên tuyên bố tất cả phiên đã thu hồi ngay.

**Đáp án:** Chưa đủ bằng chứng. Cần theo dõi tình trạng nhận/xác minh/xử lý thông báo, retry/đối soát theo thiết kế, timeout và những session còn hiệu lực. Logout liên kết **có thể thất bại một phần**.

## 14. Checklist đánh giá một hệ thống MFA + SSO/federation

- [ ] Phân biệt được **phiên ứng dụng**, **phiên IdP** và **quan hệ/ngữ cảnh phiên liên kết**, không mặc định có cookie/phiên toàn cục thứ ba.
- [ ] Biết ứng dụng nào cấp **session ID/cookie riêng**, nơi lưu và cách thu hồi.
- [ ] RP xác minh đúng **issuer, audience, subject, chữ ký, thời hạn và request correlation** của assertion/token.
- [ ] Luồng OIDC có các cơ chế phù hợp như **state, PKCE, nonce**, redirect URI và policy xác thực.
- [ ] Luồng SAML kiểm tra chữ ký, conditions, recipient/audience, ràng buộc request và chống replay theo thiết kế.
- [ ] Không dùng **ID token làm access token**, hoặc `SessionIndex`/`sid` như bearer token.
- [ ] Mức bảo đảm MFA được lấy từ **nguồn tin cậy** và có ngữ nghĩa `acr`/`amr` hoặc AuthnContext rõ ràng.
- [ ] Kiểm tra **`auth_time`** khi cần độ mới; không lấy thời điểm refresh/cấp token thay thế.
- [ ] Có chính sách **reauthentication và step-up** cho hành động nhạy cảm, không chỉ dựa vào SSO cookie.
- [ ] RP và IdP có **idle/absolute timeout** và quy tắc khác nhau được định nghĩa, không suy ra thời hạn của bên này từ bên kia.
- [ ] Logout cục bộ, logout IdP, Single Logout và token revocation có phạm vi rõ ràng trên UX và trong vận hành.
- [ ] Nếu triển khai SLO/back-channel, RP phải xác minh sự kiện và ánh xạ đúng phiên; có cách xử lý khi một RP offline.
- [ ] Bảo vệ **cookie phiên RP và IdP**, luân chuyển session ID khi xác thực, chống session fixation/CSRF.
- [ ] Có cách thu hồi phiên khi **mất thiết bị, nhân viên nghỉ việc, khóa tài khoản hoặc nghi chiếm session**.
- [ ] Audit cho phép liên hệ sign-in IdP, session issuance tại RP, step-up, logout và revoke **mà không ghi bearer token thật**.
- [ ] Đã kiểm thử ít nhất bốn tình huống: **RP logout nhưng IdP còn**, **IdP logout nhưng RP còn**, **MFA quá cũ**, **RP không nhận logout event**.

## 15. Tài liệu tham khảo và kết luận

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, `sub`, `auth_time`, `acr`, `amr`, `max_age`, nonce và các luồng OIDC.
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): logout token, `sid`, `sub` và cơ chế IdP thông báo RP qua server-to-server.
- [OpenID Connect Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html): logout thông qua trình duyệt và điều kiện phụ thuộc client/browser.
- [OASIS — SAML 2.0 Technical Overview](https://docs.oasis-open.org/security/saml/Post2.0/sstc-saml-tech-overview-2.0.html): SAML federation, SP/IdP, assertion và Single Logout.
- [OASIS — SAML 2.0 Core](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf): AuthnStatement, AuthnContext, `SessionIndex` và điều kiện assertion.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): assurance, reauthentication và vòng đời session.
- [NIST SP 800-63C — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): quan hệ tin cậy, assertion và kiểm soát liên kết định danh.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookie, timeout, session fixation và thu hồi.
- [OWASP — OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): state/PKCE, token, callback và các ranh giới tin cậy OAuth.

Các mô tả trên là kiến thức nền. Hệ thống thực tế có thể hỗ trợ những kiểu SSO/logout khác nhau; cần kiểm tra **khả năng của IdP, RP và phiên bản giao thức** trước khi cam kết logout toàn hệ thống hoặc một mức bảo đảm MFA cụ thể.

**Kết luận:** **Phiên ứng dụng** là quyền tiếp tục dùng **một RP**, **phiên IdP** là trạng thái xác thực/SSO do **IdP** quản lý, còn **phiên liên kết** thường là *ngữ cảnh hoặc quan hệ* nối kết các phiên và sự kiện xác thực giữa hai bên. Chúng **không tự hết hạn, được làm mới hay bị thu hồi đồng thời**. Thiết kế MFA + federation an toàn đòi hỏi RP xác minh assertion, hiểu mức và độ mới của MFA, quản lý local session riêng và triển khai logout/thu hồi có phạm vi, có kiểm chứng.
