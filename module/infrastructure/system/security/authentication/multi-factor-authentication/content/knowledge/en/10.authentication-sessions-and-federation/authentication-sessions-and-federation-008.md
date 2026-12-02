# Kiểm tra tính mới của kết quả xác thực do IdP chuyển đến ứng dụng

## 1. Tình huống mở đầu: token mới nhưng người dùng đã xác thực từ sáng

Lúc **08:00**, nhân viên A xác thực tại **nhà cung cấp danh tính (Identity Provider – IdP)** bằng mật khẩu và yếu tố MFA. Đến **17:00**, A mở ứng dụng tài chính thông qua SSO. IdP vẫn có phiên đăng nhập nên có thể phát hành kết quả liên kết mới mà không yêu cầu A xác thực lại. Ứng dụng thấy token được cấp lúc 17:00, chữ ký hợp lệ và chưa hết hạn.

Ứng dụng có đủ căn cứ để cho A **thay tài khoản nhận tiền** hay chưa?

**Chưa chắc.** Token được cấp lúc 17:00 không chứng minh rằng người dùng vừa xác thực lúc 17:00. Nếu chính sách đòi xác thực lại **trong vòng 5 phút trước hành động nhạy cảm**, bằng chứng lúc 08:00 là quá cũ, dù kết quả SSO vừa mới được phát hành.

Đây là vấn đề **tính mới của kết quả xác thực** (*authentication freshness/recency*) trong liên kết định danh. Nó khác với kiểm tra chữ ký, hạn dùng token và việc MFA đã được đăng ký.

Bài thuộc chương **Phiên xác thực và liên kết định danh** của module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, với mục tiêu **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Nội dung áp dụng cho **bảo mật hệ thống nói chung**, độc lập ngôn ngữ lập trình, sản phẩm IdP hoặc nền tảng ứng dụng.

> **Nguyên tắc cốt lõi:** Ứng dụng dựa vào IdP (*Relying Party – RP*) chỉ được sử dụng kết quả liên kết nếu **đáng tin, đúng yêu cầu, còn hiệu lực và có mức xác thực đủ mới/đủ mạnh cho hành động cần thực hiện**. **`iat` gần hiện tại không đồng nghĩa `auth_time` gần hiện tại**.

## 2. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **thời điểm xác thực thực tế**, **thời điểm phát hành token**, **thời hạn token**, **thời hạn phiên IdP** và **phiên ứng dụng**.
2. Hiểu tại sao **SSO** không bảo đảm người dùng vừa nhập MFA hoặc vừa xác minh danh tính.
3. Dùng những tín hiệu **OIDC** như `auth_time`, `max_age`, `acr`, `amr`, `nonce`, `iat` và `exp` đúng mục đích.
4. Đọc các tín hiệu tương ứng của **SAML 2.0** như `AuthnInstant`, `ForceAuthn`, `AuthnContext` và điều kiện thời hạn assertion.
5. Thiết kế kiểm tra **tính mới ở RP**, thay vì chỉ tin vào phản hồi “đăng nhập thành công”.
6. Ngăn **replay**, **login CSRF/session mix-up**, sử dụng nhầm response, token hoặc assertion hết hạn.
7. Yêu cầu **reauthentication/step-up** trước tác vụ nhạy cảm mà không đồng nhất xác thực lại với nhập lại mật khẩu.
8. Biết cách xử lý đồng hồ lệch, phiên tồn tại lâu, đổi tài khoản/quyền và IdP không cung cấp tín hiệu cần thiết.
9. Xây dựng kiểm thử và nhật ký cho một luồng liên kết có yêu cầu xác thực mới.

## 3. Năm “đồng hồ” dễ bị nhầm trong SSO

| Mốc thời gian | Ai tạo/quản lý? | Trả lời câu hỏi nào? | **Không** chứng minh điều gì? |
|---|---|---|---|
| **Thời điểm xác thực (`auth_time` / `AuthnInstant`)** | IdP | Người dùng thực sự được IdP xác thực khi nào? | Không tự cho biết phương thức đạt AAL/phishing resistance nào |
| **Thời điểm phát hành token (`iat` / IssueInstant)** | Bên phát hành | Bằng chứng liên kết này được phát hành khi nào? | Không đồng nghĩa người dùng xác thực lại lúc phát hành |
| **Hạn dùng token/assertion (`exp` / `NotOnOrAfter`)** | Bên phát hành | Bằng chứng còn được phép sử dụng vào lúc nào? | Không chứng minh lần xác thực đủ mới cho một giao dịch |
| **Phiên IdP** | IdP | IdP có thể nhận diện người dùng khi RP chuyển hướng đến không? | Không bảo đảm IdP sẽ hỏi lại MFA cho mỗi RP |
| **Phiên RP/ứng dụng** | Từng ứng dụng | Người dùng có phiên sử dụng ứng dụng hiện hành không? | Không tự phản ánh IdP vừa đăng xuất, vừa khóa tài khoản hay vừa step-up |

Ví dụ ở phần mở đầu:

~~~text
08:00  auth_time: A hoàn thành đăng nhập/MFA tại IdP
17:00  iat: IdP phát hành ID token mới do có phiên SSO
17:05  exp: ID token hết hạn
19:00  Ví dụ phiên RP vẫn có thể còn hiệu lực theo policy riêng

Hành động đổi người thụ hưởng lúc 17:01
Policy RP: xác thực đủ mạnh trong 5 phút gần nhất
=> Token còn hạn nhưng auth_time cách 9 giờ => KHÔNG ĐẠT.
~~~

Các mốc, ngưỡng ở ví dụ **chỉ minh họa chính sách**, không phải thời hạn bắt buộc của OIDC, SAML hay NIST.

**Quy tắc nhớ nhanh:** `exp` giải quyết “token có còn hạn dùng không?”; `auth_time` giải quyết “lần xác thực thực sự gần đây đến đâu?”; `acr/amr` và thỏa thuận tin cậy giúp giải quyết “đã xác thực bằng mức/phương thức nào?”; chính sách ứng dụng quyết định “như vậy đã đủ cho hành động này chưa?”.

## 4. Phân vai IdP, RP và các kênh tin cậy

**IdP** xác thực người dùng và phát hành thông tin liên kết. **RP** là ứng dụng tiêu thụ kết quả đó, kiểm tra tính hợp lệ và quyết định có tạo phiên hay cho phép hành động.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant RP as Ứng dụng (RP)
    participant IDP as Nhà cung cấp danh tính (IdP)
    U->>RP: Muốn thực hiện tác vụ nhạy cảm
    RP->>RP: Chính sách: mức bảo đảm + độ mới cần đạt
    RP-->>U: Chuyển đến IdP, yêu cầu xác thực phù hợp
    U->>IDP: Thực hiện xác thực/step-up khi cần
    IDP-->>U: Kết quả liên kết qua giao thức
    U->>RP: Chuyển kết quả tới RP
    RP->>RP: Xác minh giao thức, tính mới, mức bảo đảm
    alt Đạt tất cả điều kiện
        RP-->>U: Cho phép đúng phiên/hành động
    else Thiếu hoặc không đạt bằng chứng
        RP-->>U: Từ chối hoặc yêu cầu xác thực lại
    end
~~~

Sơ đồ là **mô hình khái niệm**. OIDC có thể dùng authorization code trao đổi qua kênh máy chủ; SAML có thể dùng response qua trình duyệt; các bước chi tiết phụ thuộc cấu hình.

### Ranh giới trách nhiệm

- **IdP** chịu trách nhiệm ghi nhận đúng sự kiện xác thực, mức bảo đảm, phiên và phát hành assertion/token theo giao thức.
- **RP** chịu trách nhiệm xác minh nguồn tin cậy, đối tượng nhận, thời hạn, ràng buộc với yêu cầu đang chờ và **chính sách xác thực đủ mới** cho tác vụ của mình.
- **Ứng dụng nghiệp vụ** chịu trách nhiệm phân quyền; MFA đủ mới **không cấp** quyền chuyển tiền hoặc thay đổi vai trò nếu người dùng không được phép.
- **Nhà quản trị liên kết** phải quy định ý nghĩa các giá trị `acr`/`AuthnContext` và mức tin cậy của IdP; không suy đoán từ tên claim hoặc giao diện đăng nhập.

## 5. Bốn câu hỏi phải trả lời trước khi dùng kết quả IdP

Đừng gộp “token hợp lệ” và “xác thực đủ mới” thành một boolean duy nhất.

| Kiểm tra | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| **Authenticity – Nguồn và tính toàn vẹn** | Kết quả thật sự do IdP tin cậy phát hành, chữ ký/kênh có hợp lệ không? | RP chấp nhận token tự ký |
| **Audience/request binding – Đúng đích và yêu cầu** | Kết quả dành cho ứng dụng và phiên đã khởi tạo, không phải ứng dụng khác? | Dùng response của RP B cho RP A |
| **Validity/replay – Còn hiệu lực, chưa dùng** | Token/assertion trong thời hạn, nonce/state/InResponseTo phù hợp, không bị dùng lại? | Đăng nhập bằng assertion đã tiêu thụ |
| **Freshness/assurance – Đủ mới và đủ mạnh** | Lần xác thực thực tế trong cửa sổ cho phép, đạt phương thức/mức bảo đảm cần thiết? | Token mới nhưng MFA từ nhiều giờ trước |

Phải **PASS cả bốn** trước khi ứng dụng sử dụng kết quả cho hành động cần bảo vệ. Một kết quả đủ mới nhưng chữ ký sai phải bị từ chối; một kết quả có chữ ký hợp lệ nhưng đã quá cũ cũng không được dùng để vượt chính sách xác thực lại.

## 6. OIDC: hiểu đúng các trường thời gian và bảo đảm

**OpenID Connect (OIDC)** bổ sung lớp xác thực trên OAuth 2.0. Trong luồng OIDC, **ID token** dùng để chuyển tuyên bố về xác thực người dùng cho client/RP; **access token** phục vụ truy cập tài nguyên/API và không được tự coi là bằng chứng danh tính chỉ vì là token.

| Trường/đầu vào | Nơi xuất hiện | Ý nghĩa và cách sử dụng đúng |
|---|---|---|
| `auth_time` | Claim trong ID token | Thời điểm người dùng thực sự xác thực tại IdP; căn cứ chính để kiểm tra **độ mới** |
| `iat` | Claim trong ID token | Thời điểm **phát hành ID token**; không phải `auth_time` |
| `exp` | Claim trong ID token | Thời điểm token hết hạn; cần kiểm tra nhưng **chưa đủ** để kết luận authentication recency |
| `nbf` (nếu có) | Claim về hiệu lực token | Không được chấp nhận token trước mốc này theo quy tắc của loại token |
| `max_age` | Tham số yêu cầu xác thực | Giới hạn tuổi tối đa của lần xác thực được yêu cầu; **0** có ý nghĩa đòi xác thực lại |
| `prompt=login` | Tham số yêu cầu xác thực | Đề nghị IdP nhắc người dùng xác thực lại; **không tự bảo đảm MFA mạnh** |
| `acr` | Claim về authentication context | Mức/ngữ cảnh xác thực theo **quy ước giữa các bên**, không có giá trị phổ quát |
| `amr` | Claim về phương thức đã dùng | Các phương thức được báo cáo; cần hiểu theo hợp đồng và bằng chứng IdP |
| `nonce` | Giá trị RP phát và phản ánh trong ID token | Gắn token với yêu cầu của RP, chống replay/mix-up trong phạm vi giao thức |
| `state` | Tham số OAuth/OIDC do RP quản lý | Ràng buộc phản hồi authorization với phiên/yêu cầu RP và chống CSRF; **không phải** claim thể hiện tuổi xác thực |
| `iss` / `aud` | Claims ID token | Nhà phát hành và đối tượng nhận; phải thuộc trust configuration |
| `azp` (khi áp dụng) | Claim ID token | Bên được ủy quyền; phải kiểm tra trong các trường hợp quy định |

**OIDC Core 1.0** quy định: khi RP yêu cầu `max_age`, ID token được trả về phải chứa `auth_time`. RP cần **tự kiểm tra** mốc này với chính sách; không chỉ dựa vào việc đã gửi tham số `max_age`.

### Điểm dễ nhầm nhất: `iat` không thay `auth_time`

~~~text
ID token của ví dụ:

{
  "iss": "https://idp.example",
  "aud": "finance-app",
  "sub": "user-A",
  "iat": 1796144400,      // phát hành lúc 17:00 (minh họa)
  "exp": 1796144700,      // token hết hạn lúc 17:05
  "auth_time": 1796112000 // xác thực lúc 08:00
}
~~~

Các timestamp minh họa cấu trúc chứ không được dùng làm chứng cứ cho một sự kiện thực tế; không cần kiểm chứng chính xác ngày trong ví dụ để hiểu **độ tuổi tương đối**.

Nếu ứng dụng chỉ kiểm tra `exp > now` rồi cho phép đổi thông tin nhận tiền, nó đã kiểm tra **hạn token**, nhưng **bỏ qua độ mới của xác thực**.

## 7. Thiết kế yêu cầu xác thực mới trong OIDC

Một RP muốn người dùng có bằng chứng xác thực **vừa được thực hiện** có thể yêu cầu thông qua OIDC theo ngữ cảnh phù hợp.

### Ví dụ luồng khái niệm

~~~text
RP: Người dùng muốn thay người thụ hưởng.
Policy: yêu cầu authentication age <= 300 giây
        và mức assurance đủ cho thao tác nhạy cảm.

RP -> IdP:
  authorization request có state, nonce (khi áp dụng),
  max_age=300, yêu cầu context/assurance phù hợp.

IdP:
  Dùng phiên hiện tại chỉ nếu đáp ứng yêu cầu,
  hoặc xác thực/step-up lại theo chính sách.

RP nhận kết quả:
  1. Xác minh response, ID token, issuer, audience, chữ ký...
  2. Gắn response với yêu cầu đã phát (state/nonce, PKCE...).
  3. Lấy auth_time do IdP cung cấp và kiểm tra tuổi.
  4. Kiểm tra acr/amr theo hợp đồng tin cậy.
  5. Chỉ cho hành động tiếp tục nếu tất cả đạt.
~~~

**`max_age=300`** ở ví dụ nghĩa là RP yêu cầu IdP không dựa vào một lần xác thực đã quá **300 giây**. Đây không phải cấu hình chung cho mọi ứng dụng. Với yêu cầu **xác thực lại ngay**, RP có thể dùng `max_age=0`, nhưng vẫn phải **xác minh `auth_time` và mức bảo đảm sau khi nhận kết quả**.

### `prompt=login` không thay kiểm tra kết quả

`prompt=login` yêu cầu IdP thúc đẩy người dùng xác thực lại, nhưng RP vẫn cần dựa vào **bằng chứng đã được phát và được kiểm tra**. Một màn hình hỏi mật khẩu không tự chứng minh người dùng vừa sử dụng khóa FIDO2 hoặc đạt mức chống phishing. Nếu ứng dụng yêu cầu MFA mạnh, phải có chính sách về **authentication context/assurance**, không chỉ yêu cầu “hiện màn hình login”.

### `acr_values` và OIDC claims request

RP có thể yêu cầu các mức xác thực/ngữ cảnh qua `acr_values` hoặc `claims` tùy IdP hỗ trợ. Tuy nhiên:

- `acr_values` là **yêu cầu ưu tiên/ngữ cảnh**, không tự chứng minh IdP đã thực hiện đúng mức.
- Giá trị `acr` cần có **ý nghĩa được hai bên thống nhất**; chuỗi bất kỳ như `"strong"` không phải chuẩn đảm bảo chung.
- `amr` hữu ích để giải thích phương thức được báo cáo, nhưng **không thể tự suy ra** toàn bộ chính sách phishing resistance hoặc AAL từ một chữ viết tắt.
- Nếu IdP không trả bằng chứng đủ rõ hoặc không đạt yêu cầu của RP, **không được âm thầm chấp nhận mức thấp hơn** chỉ để giữ trải nghiệm SSO.

**Không cần ép người dùng xác thực lại vô cớ** nếu IdP đã có một sự kiện xác thực **còn đủ mới và đủ mạnh** được chứng minh tin cậy. Mục tiêu là kiểm soát rủi ro, không phải tăng số lần popup.

## 8. Công thức kiểm tra độ mới tại RP

Sau khi kết quả IdP đã vượt qua các bước xác minh chữ ký/nguồn/request, RP có thể tính:

\[
\mathrm{age} = \mathrm{now}_{RP} - \mathrm{auth\_time}_{IdP}.
\]

Điều kiện minh họa cho một thao tác:

\[
0 \leq \mathrm{age} \leq \mathrm{max\_allowed\_age},
\]

với **ngoại lệ sai lệch đồng hồ nhỏ đã được xác định trong policy**, chứ không dùng giá trị tuyệt đối để chấp nhận thời điểm bất thường.

Ví dụ:

| Thời điểm hiện tại | `auth_time` | Policy tối đa | Kết quả |
|---|---|---|---|
| 10:04 | 10:00 | 5 phút | **Đạt độ mới** (còn phải kiểm tra các điều kiện khác) |
| 10:06 | 10:00 | 5 phút | **Không đạt** |
| 10:04 | **10:10 trong tương lai** | 5 phút | **Bất thường**; không coi là “rất mới” |
| 10:04 | **Không có claim** dù yêu cầu `max_age` | 5 phút | **Thiếu bằng chứng**; từ chối hoặc tái khởi động luồng phù hợp |
| 10:04 | 10:03 nhưng `acr` không đạt yêu cầu | 5 phút | **Đủ mới, chưa đủ mạnh** |

**Thời điểm xác thực có thể thay đổi trong một luồng step-up** theo cách IdP định nghĩa. Vì vậy RP phải dùng **dữ liệu và ngữ nghĩa đã thỏa thuận** với IdP, không lấy thời điểm một tin nhắn push đến hay thời điểm token refresh làm `auth_time` thay thế.

### Đồng hồ lệch

- Đồng bộ đồng hồ đáng tin cậy cho IdP, RP và máy chủ kiểm tra token.
- Chỉ chấp nhận một **mức lệch có giới hạn** (*clock skew/leeway*) theo chính sách, ví dụ vài chục giây hoặc một phút nếu rủi ro cho phép.
- Không đặt leeway quá rộng đến mức vô hiệu ngưỡng “xác thực trong 5 phút”.
- Ghi rõ RP đang dùng **thời điểm máy chủ**, không dùng giờ do JavaScript/trình duyệt tự cung cấp.
- Phân biệt lệch đồng hồ với sự kiện IdP phát `auth_time` sai ngữ nghĩa; nới skew không sửa được một sự kiện không trung thực.

## 9. Bảo vệ giao thức trước khi xét độ mới

Ngay cả khi `auth_time` có giá trị đẹp, nó **chỉ đáng tin sau khi toàn bộ kết quả liên kết được xác minh**.

### Checklist căn bản cho OIDC

1. **IdP tin cậy:** `iss` khớp cấu hình nhà phát hành; khóa ký/thuật toán được chấp nhận theo metadata và chính sách.
2. **Token dành cho đúng RP:** `aud`, `azp` khi áp dụng và client ID đúng; không nhận ID token phát cho một ứng dụng khác.
3. **Chữ ký và thời hạn:** kiểm tra chữ ký, `exp`, `iat` và `nbf` nếu có; không chấp nhận thuật toán bất ngờ do token tự khai.
4. **Ràng buộc request:** kiểm tra `state` với phiên trình duyệt, `nonce` với ID token khi dùng, và PKCE trong luồng authorization code phù hợp.
5. **Sử dụng đúng token:** ID token là bằng chứng xác thực dành cho RP, không coi access token API bất kỳ là ID token.
6. **Chống sử dụng lại phản hồi:** yêu cầu đã hoàn tất phải được tiêu thụ; authorization code chỉ dùng một lần và có xác thực client/PKCE theo thiết kế.
7. **Chỉ sau đó** kiểm tra `auth_time` và `acr/amr` với policy hành động.

**Thứ tự tư duy:** “Đây là bằng chứng hợp lệ từ IdP đúng yêu cầu của tôi?” trước, “Bằng chứng này có đủ mới?” sau. Không phân tích `auth_time` của một JWT chưa được xác minh như sự thật.

### Tại sao `state`, `nonce` và `auth_time` không thay nhau được?

- `state`: giúp khớp **authorization response với request/phiên** RP đã mở, chống login CSRF/mix-up.
- `nonce`: giá trị RP tạo và được phản ánh trong **ID token** để gắn token với phiên xác thực theo giao thức.
- `auth_time`: thời điểm IdP **đã xác thực người dùng**.
- `iat`: thời điểm **phát ID token**.

Một kết quả có `auth_time` mới nhưng `state` không khớp **vẫn phải từ chối**. Một kết quả khớp `state/nonce` nhưng `auth_time` quá cũ **không đáp ứng chính sách reauthentication**.

## 10. SAML 2.0: tương đương về mục tiêu, khác trường dữ liệu

Trong SAML, IdP phát **assertion** chứa các tuyên bố về xác thực. RP thường gọi là **Service Provider (SP)**.

| Thành phần SAML | Ý nghĩa | Không được nhầm với |
|---|---|---|
| `AuthnStatement/AuthnInstant` | Thời điểm sự kiện xác thực người dùng | `Response IssueInstant` hoặc thời điểm SP nhận response |
| `AuthnContextClassRef` | Lớp/ngữ cảnh xác thực đã sử dụng theo thỏa thuận | Bằng chứng tự động rằng mọi lớp đều là MFA mạnh |
| `ForceAuthn="true"` | Yêu cầu IdP xác thực lại người dùng, không chỉ dựa vào phiên SSO cũ | Bằng chứng RP đã kiểm tra `AuthnInstant` |
| `RequestedAuthnContext` | Yêu cầu mức/lớp xác thực trong AuthnRequest | Chính sách đã được đáp ứng nếu assertion trả mức khác |
| `Conditions/NotBefore`, `NotOnOrAfter` | Cửa sổ hiệu lực **assertion** | Thời điểm người dùng xác thực |
| `SubjectConfirmationData/NotOnOrAfter` | Thời hạn cho subject confirmation theo cấu hình | Hạn phiên ứng dụng |
| `InResponseTo` | Gắn response/subject confirmation với **AuthnRequest** của SP | Chỉ cần thấy username đúng |
| `AudienceRestriction` | Giới hạn SP/RP được phép dùng assertion | Bằng chứng người dùng có quyền tại ứng dụng |
| `SessionNotOnOrAfter` | Giới hạn liên quan **phiên IdP** khi hiện diện trong AuthnStatement | Tự kết thúc mọi session tại SP |

### Luồng SAML có yêu cầu xác thực mới

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant SP as Ứng dụng (SP)
    participant IDP as IdP
    U->>SP: Hành động cần xác thực lại
    SP->>SP: Sinh AuthnRequest R1
    SP-->>U: Chuyển hướng kèm ForceAuthn/RequestedAuthnContext
    U->>IDP: Xác thực lại theo yêu cầu và policy
    IDP-->>U: SAML Response chứa assertion
    U->>SP: Gửi SAML Response
    SP->>SP: Kiểm tra chữ ký, issuer, audience,<br/>InResponseTo, thời hạn, replay
    SP->>SP: Kiểm tra AuthnInstant + AuthnContext
    SP-->>U: Cho phép chỉ khi đáp ứng policy
~~~

**`ForceAuthn` không phải nút “bảo đảm có MFA”.** Nó yêu cầu IdP thực hiện xác thực mới; mức mạnh của phương thức phải được đánh giá riêng qua **AuthnContext** và chính sách. SP vẫn cần **đọc `AuthnInstant` thực tế** và kiểm tra ràng buộc request.

### Chống phát lại và nhầm phiên trong SAML

- Xác minh **chữ ký** trên thành phần thích hợp theo cấu hình an toàn và xác định chính xác assertion nào được ký; phòng **XML signature wrapping**.
- Kiểm tra **Issuer**, Destination, Recipient, AudienceRestriction, SubjectConfirmation và thời hạn.
- Với luồng **SP-initiated**, kiểm tra `InResponseTo` đối với **AuthnRequest chưa dùng và đang chờ**.
- Lưu **assertion ID/response ID đã sử dụng** trong cửa sổ hiệu lực phù hợp để ngăn phát lại.
- Không cho assertion dành cho SP B mở phiên tại SP A.
- Với **IdP-initiated unsolicited SSO**, không mặc nhiên có `InResponseTo` tương ứng. Ứng dụng yêu cầu độ mới cao nên đánh giá hạn chế/không dùng luồng này cho hành động nhạy cảm hoặc bổ sung kiểm soát tương ứng.

**Lưu ý:** `Conditions.NotOnOrAfter` và `AuthnInstant` phục vụ hai câu hỏi khác nhau. Assertion mới phát hành sau một phiên SSO cũ **có thể còn hạn sử dụng** nhưng **không đủ mới về authentication**.

## 11. Chính sách độ mới theo hành động

Độ mới nên phụ thuộc **hành động và mức rủi ro**, không chỉ loại ứng dụng. Bảng sau là **ví dụ chính sách để thảo luận**, không phải ngưỡng chuẩn chung:

| Hành động | Yêu cầu gợi ý | Lý do |
|---|---|---|
| Đọc tài liệu nội bộ thông thường | Phiên hợp lệ, mức xác thực theo chính sách chung | Tránh yêu cầu xác thực lại không cần thiết |
| Xem dữ liệu nhạy cảm | Kiểm tra phiên và mức bảo đảm; reauth nếu độ tuổi vượt ngưỡng do tổ chức chọn | Giảm nguy cơ dùng phiên cũ |
| Thay mật khẩu hoặc thêm MFA | Reauthentication đủ mới bằng yếu tố đang tin cậy; kiểm soát binding | Không để cookie bị chiếm tự thêm yếu tố |
| Đổi người thụ hưởng/chuyển khoản lớn | Xác thực đủ mới/đủ mạnh, xác nhận **đúng nội dung giao dịch** | Hành động có tác động khó đảo ngược |
| Cấp đặc quyền quản trị | Step-up bằng phương thức phù hợp rủi ro, thời hạn rất ngắn, audit | Giảm lạm dụng phiên đặc quyền |
| Thu hồi tài khoản sau sự cố | Chặn truy cập đáng ngờ và thực hiện recovery/reauth tin cậy | Không để token mới từ phiên IdP bị chiếm vượt policy |

Không cần chọn một con số cho tất cả các hàng. Ứng dụng có thể lưu **last_strong_auth_at** trong phiên của mình khi nhận bằng chứng IdP đã được xác minh, nhưng phải cập nhật **từ `auth_time`/`AuthnInstant` và mức bảo đảm thực**, **không từ thời điểm RP nhận token mới**.

### Khi độ mới đạt nhưng mức bảo đảm không đạt

Một xác thực **vừa diễn ra bằng mật khẩu** có thể **rất mới** nhưng không đáp ứng yêu cầu **MFA chống phishing** cho quyền quản trị. Ngược lại, một lần xác thực bằng khóa FIDO2 từ sáng có thể **mạnh** nhưng **quá cũ** cho việc thay yếu tố MFA vào chiều tối.

**Hai trục cần kiểm tra độc lập:** *freshness* và *assurance*. Thêm điều kiện *authorization* (người dùng được phép làm gì) để hoàn chỉnh quyết định.

## 12. Step-up/reauthentication: đừng tự động chấp nhận kết quả thấp hơn

**Step-up** là nâng bằng chứng xác thực so với phiên hiện tại khi rủi ro tăng: có thể cần phương thức mạnh hơn, thời điểm mới hơn hoặc cả hai.

Một luồng hợp lý:

1. RP xác định **hành động cụ thể** và policy: ví dụ cần xác thực chống phishing, không quá 5 phút.
2. RP kiểm tra bằng chứng đã lưu từ phiên hiện có: phương thức, IdP, `auth_time` và độ tin cậy.
3. Nếu bằng chứng đủ mới/đủ mạnh thì **không cần nhắc lại vô ích**.
4. Nếu chưa đủ, RP tạo **yêu cầu xác thực mới có state/nonce hoặc AuthnRequest riêng**, yêu cầu IdP áp điều kiện.
5. RP nhận kết quả và **xác minh lại từ đầu**: chữ ký/đích/yêu cầu/thời hạn/chống replay.
6. RP kiểm tra **thời điểm thực tế và assurance**; nếu IdP chỉ trả cùng phiên cũ hoặc mức thấp hơn yêu cầu, **không cho phép hành động**.
7. Nếu IdP không hỗ trợ cung cấp bằng chứng cần thiết, trả lỗi có hướng xử lý hoặc dùng **phương thức xác thực thay thế đã được phê duyệt**.

Một ứng dụng không nên lặp vô hạn các vòng chuyển hướng khi IdP không thể đáp ứng. Hãy có **giới hạn vòng lặp**, thông báo cho người dùng và xử lý thiếu khả năng hỗ trợ thay vì tự hạ yêu cầu bảo mật.

## 13. Phiên IdP mới, phiên RP cũ: hai vòng đời riêng

Giả sử người dùng đăng nhập vào IdP lúc 09:00, ứng dụng A tạo phiên lúc 09:05, ứng dụng B tạo phiên lúc 10:00. Đến 15:00, người dùng đăng xuất khỏi IdP hoặc IdP khóa tài khoản.

**Không thể mặc định** phiên A và B lập tức hết hiệu lực. Tùy nền tảng và các cơ chế logout/revocation, ứng dụng có thể còn chấp nhận session cookie của riêng mình.

| Thành phần | Khi nào phải đánh giá lại? | Điều cần lưu ý |
|---|---|---|
| **SSO session tại IdP** | Khi RP chuyển hướng, khi IdP risk engine yêu cầu hoặc theo policy IdP | Phiên IdP còn sống có thể tránh MFA tương tác mới |
| **ID token/SAML assertion** | Tại thời điểm RP nhận và tiêu thụ để tạo/đổi phiên | Token có hạn dùng riêng; không tự kết thúc session RP |
| **Phiên ứng dụng RP** | Theo hạn phiên, sự kiện rủi ro, step-up, thay quyền hoặc logout | Phải có timeout/revocation riêng phù hợp |
| **Refresh/access token** | Khi cấp mới, refresh, revoke, đổi quyền hoặc sự cố | Refresh token **không chứng minh người dùng vừa xác thực** |
| **Remembered device/trusted browser** | Khi thay device, có nghi chiếm tài khoản hoặc đổi MFA | “Thiết bị tin cậy” không phải sự kiện xác thực mới |

**Refresh không phải reauthenticate.** Một token được phát hành từ refresh token có thể có `iat` rất gần hiện tại nhưng **không phát sinh sự kiện xác thực người dùng mới**. Nếu RP cần một `auth_time` mới, phải dùng luồng xác thực phù hợp, không suy luận từ chu kỳ refresh.

## 14. Ba mô hình tấn công liên quan tính mới

### 14.1. Dùng lại assertion/token đã từng được chấp nhận

Kẻ gian sao chép một SAML assertion hoặc một authorization response rồi gửi lại. Nếu RP không có cache chống replay hoặc không gắn request với phiên đang chờ, nó có thể tạo **phiên thứ hai** bằng cùng bằng chứng.

**Phòng vệ:** kiểm tra signature, issuer, audience, hạn dùng, `InResponseTo` hoặc `state/nonce` và trạng thái một lần sử dụng. ID token còn hạn **không tự cho phép** dùng nó như “vé đăng nhập dùng đi dùng lại” ngoài luồng giao thức.

### 14.2. SSO silent login kéo dài quyền truy cập nhạy cảm

Người dùng xác thực lúc sáng, nhưng IdP liên tục phát hành token mới dựa trên session cũ. RP chỉ kiểm tra `iat/exp`, nên luôn tin lần xác thực “vừa xong”.

**Phòng vệ:** so `auth_time` với thời điểm server và policy; yêu cầu `max_age`/reauth khi cần; kiểm tra assurance chứ không tin riêng timestamp phát token.

### 14.3. Chiếm phiên sau MFA

Một người dùng xác thực mạnh với FIDO2, rồi bị mã độc đánh cắp cookie phiên RP. Kẻ gian dùng cookie mà **không cần tạo kết quả IdP mới**.

**Phòng vệ:** bảo vệ cookie/endpoint, giới hạn và thu hồi phiên/token, step-up cho tác vụ nhạy cảm, kiểm soát quyền, giám sát hành động. **Freshness check tại lúc đăng nhập** không loại bỏ nhu cầu bảo vệ **phiên sau đăng nhập**.

## 15. Sai lệch đồng hồ, timezone và dữ liệu thiếu

Các timestamp xác thực dùng để ra quyết định bảo mật nên được hiểu theo **mốc thời gian chuẩn được giao thức quy định**, không theo giờ hiển thị của người dùng trên máy.

### Nguyên tắc

- Với OIDC, `auth_time` và `iat` là số giây Unix timestamp; không thêm/bớt múi giờ lần nữa.
- Với SAML, `AuthnInstant` dùng giá trị thời gian theo định dạng giao thức; parser phải xử lý đúng múi giờ.
- Đồng hồ RP và IdP cần được đồng bộ, nhưng vẫn phải có xử lý **leeway hữu hạn** cho sai lệch nhỏ.
- Một `auth_time` **ở tương lai vượt leeway** là dữ liệu bất thường; không được coi tuổi âm là “mới hơn”.
- Nếu yêu cầu tính mới mà IdP **không cung cấp bằng chứng thời điểm phù hợp**, **không dùng `iat` thay thế**.
- Nếu IdP phát `AuthnInstant` không nhất quán với cơ chế `ForceAuthn`, phải điều tra thỏa thuận giao thức và từ chối hành động cần bảo đảm cao cho đến khi có bằng chứng hợp lệ.
- Khi hệ thống mất khả năng kiểm tra trạng thái request hoặc đồng hồ sai nghiêm trọng, **không tự cho phép** để tránh lỗi trải nghiệm.

### Bảng quyết định khi thiếu dữ liệu

| Tình huống | Kết luận phù hợp |
|---|---|
| Thiếu `auth_time` dù RP đã yêu cầu `max_age` | Không đủ bằng chứng; từ chối/khởi động luồng xác thực khác |
| Có `auth_time` nhưng sai định dạng | Từ chối kết quả cho chính sách độ mới |
| `auth_time` ở quá khứ xa hơn ngưỡng | Yêu cầu reauthentication theo policy |
| `auth_time` ở tương lai bất thường | Từ chối và kiểm tra clock/IdP |
| `acr` không có hoặc không được quy ước rõ khi cần mức mạnh | Không được tự suy ra đã đạt MFA phù hợp |
| `AuthnInstant` đạt nhưng `InResponseTo` sai | Từ chối vì liên kết yêu cầu thất bại |
| Token còn hạn nhưng session RP đã bị thu hồi | Không tái sử dụng như chứng cứ tự khôi phục phiên |

## 16. Ví dụ thực tế A — Ứng dụng tài chính và ID token vừa cấp

**Bối cảnh:** A xác thực IdP lúc 08:00. Lúc 17:00, IdP phát ID token với `iat` mới và `auth_time` cũ. RP yêu cầu chứng cứ **không quá 5 phút** để thay số tài khoản nhận thanh toán.

**Xử lý đúng:** xác minh toàn bộ ID token trước; kiểm tra `auth_time` so với thời điểm máy chủ, phát hiện quá ngưỡng. RP yêu cầu xác thực lại/step-up với `max_age` phù hợp. Khi IdP trả kết quả, RP **vẫn đọc lại `auth_time` và `acr/amr`**; chỉ cho thay đổi nếu đủ điều kiện và người dùng có quyền.

**Lỗi cần tránh:** cập nhật `last_mfa_at = iat` chỉ vì token mới được phát hành.

## 17. Ví dụ thực tế B — IdP bỏ qua `ForceAuthn` hoặc trả context thấp

**Bối cảnh:** Ứng dụng quản trị dùng SAML. SP yêu cầu `ForceAuthn="true"` và một lớp xác thực mạnh, nhưng assertion trả về có `AuthnInstant` từ nhiều giờ trước hoặc `AuthnContext` chỉ thể hiện mức không đủ.

**Xử lý đúng:** SP không coi “SAML Response hợp lệ chữ ký” là đủ. Phải so `AuthnInstant` với chính sách độ mới, kiểm tra `AuthnContext` theo thỏa thuận tin cậy và từ chối hoặc yêu cầu luồng khác nếu không đạt.

**Lỗi cần tránh:** suy luận từ sự hiện diện của `ForceAuthn` trong **request** rằng IdP chắc chắn đã thực hiện MFA mới, bất kể assertion phản hồi nói gì.

## 18. Ví dụ thực tế C — Hai yêu cầu xác thực chạy song song

**Bối cảnh:** Người dùng mở hai tab: tab A cần xác thực lại để đổi MFA; tab B chỉ đăng nhập thông thường. Hai luồng OIDC có `state` và `nonce` khác nhau.

**Xử lý đúng:** RP phải gắn mỗi response với **đúng request/phiên**. Token của tab B dù mới và có `auth_time` gần hiện tại **không tự động** thay thế response dành cho tab A nếu chưa kiểm chứng bối cảnh và yêu cầu A. Luồng A còn phải đạt policy thay yếu tố và quyền tài khoản.

**Lỗi cần tránh:** cờ `recent_mfa=true` chung cho mọi session của user mà không xét nguồn và phạm vi bằng chứng, dẫn tới **session mix-up**.

## 19. Ví dụ thực tế D — Người dùng đã xác thực mạnh nhưng phiên bị lấy

**Bối cảnh:** A dùng khóa bảo mật chống phishing lúc 10:00, sau đó cookie phiên RP bị chiếm. Đến 10:02, hệ thống chỉ dựa vào việc xác thực vừa mới xảy ra để cho thay email khôi phục.

**Phân tích:** `auth_time` rất mới **không chứng minh** người đang gửi yêu cầu là chủ phiên hợp pháp nếu session cookie đã bị chiếm. Đối với thay thông tin khôi phục, có thể cần **reauthentication gắn với đúng phiên/transaction**, kiểm tra thiết bị/rủi ro, cảnh báo độc lập và bảo vệ đường thay MFA.

**Bài học:** authentication recency **không thay** session security. Mỗi lớp giải quyết một kiểu đe dọa.

## 20. Checklist nghiệm thu kỹ thuật

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Token OIDC chữ ký sai | **Từ chối** trước khi đọc `auth_time` như bằng chứng |
| `iss`/`aud` không đúng trust configuration | **Từ chối** |
| ID token của client B gửi tới client A | **Từ chối** |
| `exp` quá hạn | **Từ chối**, kể cả `auth_time` gần hiện tại |
| `iat` mới nhưng `auth_time` cũ hơn policy | **Từ chối/step-up** |
| Có `max_age` nhưng ID token không có `auth_time` | **Thiếu bằng chứng**, không cho vượt policy |
| `auth_time` quá xa trong tương lai | **Từ chối/điều tra clock** |
| `auth_time` đủ mới nhưng `acr` không đạt | **Từ chối/step-up** |
| `state`/`nonce` không khớp request đang chờ | **Từ chối** |
| Authorization response/code bị dùng lại | **Từ chối** hoặc không có tác động mới |
| Refresh token phát access token mới, không có sự kiện user auth | **Không** cập nhật thời điểm MFA gần nhất |
| SAML `AuthnInstant` cũ, `Conditions` còn hạn | **Không đạt** policy yêu cầu authentication freshness |
| SAML `InResponseTo` sai hoặc assertion ID dùng lại | **Từ chối** |
| SAML `ForceAuthn` yêu cầu nhưng kết quả không chứng minh xác thực mới | **Không** suy đoán đã đạt; từ chối hoặc xử lý giao thức |
| Phiên RP bị thu hồi nhưng IdP session còn | Không tự hồi sinh RP session nếu chưa qua luồng hợp lệ |
| Người dùng thay đổi vai trò/quyền sau khi token phát hành | Kiểm tra **authorization hiện tại**, không dựa mãi vào claims cũ |
| Hai tab có yêu cầu khác nhau | Mỗi response chỉ hoàn tất đúng request/session |
| Đồng hồ RP lệch quá policy | Không nới leeway vô hạn để cho phép |
| Log/audit | Có times, request IDs, assurance, quyết định; **không** ghi secret/token nguyên văn |

**Tiêu chí nghiệm thu:** không một token/assertion **hợp lệ nhưng quá cũ, sai yêu cầu, sai ngữ cảnh hoặc không đủ mức bảo đảm** nào được dùng để hoàn tất tác vụ cần reauthentication.

## 21. Nhật ký và chỉ số vận hành

Để kiểm tra một quyết định freshness sau sự cố, cần có dấu vết về **thông tin nào đã được RP tin và vì sao**.

| Dữ liệu sự kiện | Nên có | Không nên có |
|---|---|---|
| Tạo yêu cầu step-up | Account reference, RP/client, request ID, purpose, policy age/assurance | Raw session cookie, mã MFA |
| Nhận kết quả liên kết | IdP issuer, thời gian nhận, token/assertion reference đã bảo vệ | ID token/SAML assertion nguyên văn nếu chứa dữ liệu nhạy cảm |
| Xác minh giao thức | Kết quả signature/issuer/audience/state/nonce, mã lỗi tổng quát | Secret hoặc private key |
| Đánh giá độ mới | `auth_time`/`AuthnInstant` đã xác minh, tuổi tính toán, ngưỡng và quyết định | Token đầy đủ hoặc thông tin sinh trắc |
| Đánh giá assurance | Context/method theo thỏa thuận, trạng thái đạt/không đạt | Phỏng đoán “đã MFA” không có nguồn |
| Từ chối hoặc step-up | Nguyên nhân tổng quát, số vòng lặp và outcome | Chi tiết giúp attacker dò cấu hình |
| Hoàn tất hành động | Transaction ID, phiên RP, thời điểm và người chịu trách nhiệm | Nội dung nhạy cảm không cần thiết |

Các chỉ số có ích:

- Tỷ lệ tác vụ nhạy cảm có **bằng chứng `auth_time` hợp lệ**.
- Số lần **token còn hạn nhưng authentication quá cũ**.
- Tỷ lệ IdP không cung cấp `auth_time` hoặc `acr` như đã cam kết.
- Số phản hồi có `state`, `nonce`, `InResponseTo` sai hoặc assertion replay.
- Số vòng step-up không thể hoàn tất do IdP không hỗ trợ mức yêu cầu.
- Độ trễ thu hồi session/token sau khóa tài khoản hoặc sự cố.
- Tỷ lệ yêu cầu xác thực lại **không cần thiết**, giúp giảm phiền hà mà không hạ policy.

**Bảo vệ log:** claim xác thực và dữ liệu người dùng có thể nhạy cảm; chỉ ghi trường cần cho kiểm toán, có giới hạn truy cập và thời gian lưu.

## 22. Những hiểu lầm thường gặp

| Nhận định | Đúng/sai | Lý do |
|---|---|---|
| “ID token mới nghĩa là người dùng vừa MFA.” | **Sai** | `iat` không phải `auth_time` |
| “Token chưa hết hạn nghĩa là xác thực còn đủ mới.” | **Sai** | `exp` và tuổi xác thực là hai điều kiện khác |
| “Chỉ gửi `max_age` là đủ, không cần kiểm tra kết quả.” | **Sai** | RP phải xác minh `auth_time` thực tế |
| “`prompt=login` đảm bảo sử dụng khóa FIDO2.” | **Sai** | Mức/phương thức phải kiểm tra độc lập |
| “`acr` luôn mang một chuẩn bảo đảm giống nhau.” | **Sai** | Ý nghĩa theo thỏa thuận tin cậy |
| “`amr` có chữ mfa là đủ cho mọi tác vụ.” | **Sai** | Không tự chứng minh mức và chống phishing |
| “`nonce` và `state` là timestamp MFA.” | **Sai** | Chúng giúp liên kết response với request |
| “SAML assertion còn hạn tức `AuthnInstant` mới.” | **Sai** | Hạn assertion khác thời điểm xác thực |
| “`ForceAuthn` trong request chứng minh IdP đã làm lại MFA.” | **Sai** | Phải kiểm tra response và context |
| “Session IdP kết thúc là mọi session RP lập tức hết.” | **Không mặc định** | Vòng đời và logout/revocation riêng |
| “Refresh token mới nghĩa là reauthentication.” | **Sai** | Có thể cấp token mà không có tương tác người dùng |
| “MFA đủ mới nghĩa là người dùng có quyền làm mọi việc.” | **Sai** | Authorization là quyết định riêng |
| “MFA chống phishing bảo vệ được cookie đã bị đánh cắp.” | **Không hoàn toàn** | Session hijack cần biện pháp riêng |

## 23. Bài tập vận dụng

### Bài 1 — Tách năm mốc thời gian

Một phiên IdP được tạo lúc 07:00, người dùng hoàn thành MFA lúc 07:05. ID token phát lúc 14:00, hết hạn 14:10; phiên RP vẫn hoạt động đến 18:00.

**Yêu cầu:** chỉ rõ thời điểm nào dùng để tính freshness trước khi đổi MFA lúc 14:02; tại sao không dùng thời điểm token phát hoặc hết hạn?

### Bài 2 — Thiết kế policy trong OIDC

RP yêu cầu bằng chứng không quá 3 phút và phương thức chống phishing cho việc cấp quyền quản trị.

**Yêu cầu:** viết các điều kiện cần kiểm tra trên ID token, request binding, `auth_time` và authentication context; xử lý trường hợp IdP chỉ trả mật khẩu vừa dùng.

### Bài 3 — SAML có `ForceAuthn` nhưng kết quả cũ

SP phát AuthnRequest với `ForceAuthn="true"`. Assertion có chữ ký đúng, `Conditions` còn hiệu lực, nhưng `AuthnInstant` đã cách 2 giờ.

**Yêu cầu:** nên chấp nhận hay từ chối hành động cần xác thực trong 5 phút? Vì sao chữ ký/hạn dùng không đủ?

### Bài 4 — SSO session bị chiếm

IdP vừa xác thực mạnh cho tài khoản A, nhưng cookie phiên RP bị lấy. Tác vụ nhạy cảm diễn ra trong 1 phút sau xác thực.

**Yêu cầu:** freshness check giúp gì và **không giúp gì**? Thiết kế session controls và step-up gắn với hành động để hạn chế rủi ro.

### Bài 5 — Hai phản hồi chạy song song

Hai yêu cầu OIDC R1 và R2 có state/nonce riêng. Token R2 đến trước, `auth_time` đủ mới.

**Yêu cầu:** tại sao không thể dùng response R2 để hoàn tất R1? Đề xuất cấu trúc lưu request và trạng thái tiêu thụ.

### Bài 6 — Đồng hồ và dữ liệu thiếu

IdP trả `auth_time` trong tương lai 4 phút so với đồng hồ RP. RP đang dùng policy 5 phút và có leeway 30 giây.

**Yêu cầu:** hệ thống nên xử lý thế nào? Tại sao không dùng `abs(now-auth_time)` hoặc tăng leeway lên 5 phút để luôn cho qua?

### Bài 7 — Quyền thay đổi sau khi đăng nhập

Một tài khoản được thu hồi quyền phê duyệt tài chính nhưng còn có token cũ với claim role trước đó và `auth_time` rất mới.

**Yêu cầu:** vì sao freshness không thay thế authorization? Cần thêm kiểm tra gì tại RP/tài nguyên?

## 24. Tự kiểm tra kiến thức

1. `auth_time` và `iat` khác nhau như thế nào?
2. `exp` chứng minh điều gì và không chứng minh điều gì?
3. Token vừa phát từ SSO có thể dùng authentication từ nhiều giờ trước không?
4. Vì sao cần kiểm tra cả freshness và assurance?
5. `max_age=0` dùng với mục đích gì?
6. Khi yêu cầu `max_age`, RP cần tìm claim thời gian nào trong ID token?
7. `prompt=login` có bảo đảm MFA chống phishing không?
8. `acr` và `amr` có thể được dùng mà không có thỏa thuận ngữ nghĩa với IdP không?
9. Vai trò `state` trong OIDC là gì?
10. `nonce` khác `auth_time` ở đâu?
11. `AuthnInstant` của SAML tương ứng ý nghĩa với claim OIDC nào?
12. `ForceAuthn` khác `RequestedAuthnContext` như thế nào?
13. `Conditions.NotOnOrAfter` có phải mốc xác thực người dùng không?
14. `InResponseTo` giúp ngăn vấn đề nào?
15. Vì sao SAML unsolicited SSO cần đánh giá kỹ hơn khi đòi độ mới cao?
16. Lỗi nào xảy ra nếu RP coi refresh token mới là một lần MFA mới?
17. Vì sao clock skew không nên được nới vô hạn?
18. Một session RP bị chiếm có thể lạm dụng dù người dùng đã dùng passkey không?
19. Khi một kết quả đủ mới nhưng không thuộc đúng audience, RP phải làm gì?
20. Khi thiếu bằng chứng độ mới bắt buộc, RP nên quyết định ra sao?

**Đáp án gợi ý:** (1) xác thực thực tế so với cấp token; (2) hạn dùng token, không phải tuổi MFA; (3) có; (4) mới chưa chắc đủ mạnh; (5) yêu cầu IdP xác thực lại; (6) `auth_time`; (7) không; (8) cần quy ước tin cậy; (9) ràng buộc response với phiên/request; (10) nonce là challenge request, không phải timestamp; (11) `auth_time`; (12) yêu cầu xác thực lại so với yêu cầu mức/ngữ cảnh; (13) không; (14) nhầm/phát lại response; (15) không có AuthnRequest để ràng buộc trong nhiều trường hợp; (16) cấp quyền nhạy cảm từ authentication cũ; (17) làm mất ý nghĩa ngưỡng mới; (18) có; (19) từ chối; (20) từ chối/reauth theo quy trình phù hợp.

## 25. Kết luận

**Tính mới của kết quả xác thực** không được quyết định bởi việc ứng dụng vừa nhận token. RP phải phân biệt **khi nào IdP xác thực người dùng** với **khi nào token/assertion được phát**, và chỉ dùng một kết quả liên kết khi đã kiểm tra đầy đủ:

1. **Đúng IdP, đúng RP, đúng yêu cầu:** nguồn, chữ ký, issuer/audience, state/nonce hoặc InResponseTo, chống replay.
2. **Còn hạn về giao thức:** exp/Conditions/SubjectConfirmation và trạng thái một lần sử dụng.
3. **Đủ mới về xác thực:** `auth_time` trong OIDC hoặc `AuthnInstant` trong SAML nằm trong cửa sổ chính sách.
4. **Đủ mức bảo đảm:** `acr/amr` hoặc `AuthnContext` được hiểu theo thỏa thuận tin cậy, đáp ứng yêu cầu MFA/step-up.
5. **Đúng quyền và ngữ cảnh:** tài khoản còn được phép làm hành động, phiên và giao dịch không bị đánh tráo hoặc thu hồi.

**Một ID token vừa phát không có nghĩa người dùng vừa xác thực lại.** Ngược lại, một lần xác thực đủ mới không bù được token sai chữ ký, sai audience, không đúng phiên hoặc người dùng không có quyền. Bảo mật MFA trong federation là việc **kiểm chứng toàn bộ chuỗi tin cậy**, không chỉ một trường thời gian.

## Tài liệu tham khảo chính thức

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `auth_time`, `max_age`, `prompt`, `acr`, `amr`, `nonce`, ID Token Validation và authentication request.
- [OASIS – SAML 2.0 Core](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf): AuthnStatement/AuthnInstant, AuthnContext, Conditions, SubjectConfirmation và assertion validation.
- [OASIS – SAML 2.0 Protocols](https://docs.oasis-open.org/security/saml/v2.0/saml-protocol-2.0-os.pdf): AuthnRequest, ForceAuthn, RequestedAuthnContext và InResponseTo.
- [NIST SP 800-63C-4 – Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): trách nhiệm IdP–RP, federation assurance, liên kết kết quả và kiểm soát assertion.
- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): yêu cầu authentication assurance, reauthentication, giới hạn phiên và MFA.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại trước hành động rủi ro và quản lý phiên.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): các vòng đời phiên, cookie, chấm dứt và chống session hijacking.
