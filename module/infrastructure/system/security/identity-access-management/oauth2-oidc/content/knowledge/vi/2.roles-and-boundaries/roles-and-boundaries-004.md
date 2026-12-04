# OpenID Provider và Relying Party trong OIDC

OpenID Connect (OIDC) bổ sung một lớp xác thực danh tính lên trên OAuth 2.0. Trong một giao dịch OIDC, **OpenID Provider (OP)** là bên xác thực người dùng và phát hành thông tin danh tính; **Relying Party (RP)** là ứng dụng dựa vào kết quả đó để đăng nhập người dùng vào hệ thống của mình. Hiểu đúng hai vai trò này giúp xác định bên nào chịu trách nhiệm xác thực, bên nào phải kiểm tra token và ranh giới tin cậy nằm ở đâu.

OIDC thường được dùng khi một ứng dụng web hoặc mobile cho phép người dùng đăng nhập bằng tài khoản của một nhà cung cấp danh tính. Ví dụ, cổng nhân sự có thể chuyển người dùng đến nhà cung cấp danh tính của doanh nghiệp. Nhà cung cấp xác thực người dùng và gửi kết quả về cổng nhân sự; cổng nhân sự kiểm tra kết quả rồi tạo phiên đăng nhập riêng cho ứng dụng.

## 1. OIDC bổ sung vai trò nào cho OAuth 2.0?

OAuth 2.0 định nghĩa các vai trò phục vụ **ủy quyền truy cập tài nguyên**. OIDC sử dụng lại nền tảng đó và bổ sung quy tắc để ứng dụng nhận biết người dùng đã được xác thực.

| Vai trò trong OAuth 2.0 | Vai trò tương ứng trong OIDC | Trách nhiệm chính |
| --- | --- | --- |
| Resource Owner | End-User | Người dùng sở hữu tài nguyên hoặc danh tính đang được sử dụng. |
| Client | Relying Party (RP), khi Client triển khai OIDC | Khởi tạo yêu cầu đăng nhập, nhận và kiểm tra kết quả xác thực. |
| Authorization Server | OpenID Provider (OP), khi máy chủ hỗ trợ OIDC | Xác thực người dùng, xử lý yêu cầu và phát hành token theo OIDC. |
| Resource Server | Có thể là API riêng | Bảo vệ tài nguyên và kiểm tra access token dành cho API đó. |

Một OAuth Client không tự động trở thành RP. Client chỉ là RP trong giao dịch mà nó yêu cầu và xử lý xác thực theo OIDC, chẳng hạn gửi scope `openid` và kiểm tra ID token. Tương tự, một Authorization Server chỉ được gọi là OP trong phạm vi nó cung cấp các chức năng OIDC.

OP thường bao gồm chức năng của Authorization Server và các chức năng bổ sung của OIDC. Tuy nhiên, OP không nhất thiết là nơi lưu trữ hoặc cung cấp mọi dữ liệu nghiệp vụ. API chứa hồ sơ nhân viên, đơn hàng hay dữ liệu khác có thể là Resource Server độc lập.

## 2. OpenID Provider (OP)

OP là nhà cung cấp danh tính trong giao dịch OIDC. OP xác thực End-User, xử lý yêu cầu đăng nhập, áp dụng chính sách xác thực và phát hành ID token để RP có thể xác minh danh tính. Tùy yêu cầu và chính sách, OP cũng có thể cấp access token để RP gọi UserInfo endpoint hoặc truy cập một API được ủy quyền.

### 2.1. Các trách nhiệm của OP

- **Xác thực người dùng:** kiểm tra thông tin đăng nhập hoặc phương thức xác thực đã đăng ký, có thể kết hợp MFA, khóa bảo mật hoặc cơ chế xác thực khác.
- **Quản lý phiên đăng nhập tại OP:** duy trì trạng thái đăng nhập một lần (SSO) theo chính sách của nhà cung cấp. Phiên tại OP độc lập với phiên ứng dụng do RP quản lý.
- **Xử lý yêu cầu và consent:** kiểm tra client, redirect URI, scope và các tham số yêu cầu; hiển thị consent khi chính sách hoặc loại quyền truy cập yêu cầu.
- **Phát hành token:** tạo ID token có chữ ký để biểu diễn kết quả xác thực; có thể phát hành access token với phạm vi và đối tượng nhận phù hợp.
- **Công bố thông tin xác minh:** cung cấp metadata OIDC và khóa công khai tương ứng để RP khám phá endpoint và xác minh chữ ký token.
- **Bảo vệ vòng đời danh tính và khóa:** bảo vệ tài khoản, khóa ký, thông tin phiên và các endpoint; hỗ trợ thay khóa và các cơ chế thu hồi hoặc kết thúc phiên theo khả năng triển khai.

OP xác nhận người dùng theo danh tính mà nó quản lý. OP không tự động quyết định người dùng được phép làm gì trong mọi ứng dụng của RP. RP vẫn phải áp dụng chính sách phân quyền nghiệp vụ của chính mình.

### 2.2. Endpoint và metadata thường gặp

Một OP OIDC thường công bố các endpoint sau thông qua tài liệu discovery, thường tại đường dẫn `/.well-known/openid-configuration` gắn với issuer:

| Thành phần | Mục đích |
| --- | --- |
| `issuer` | Định danh duy nhất của OP trong cấu hình OIDC; giá trị này phải khớp chính xác với claim `iss` trong ID token. |
| `authorization_endpoint` | Nhận yêu cầu đăng nhập/ủy quyền từ RP qua trình duyệt hoặc user-agent. |
| `token_endpoint` | Đổi authorization code lấy token qua kết nối back-channel. |
| `jwks_uri` | Cung cấp bộ khóa công khai để RP xác minh chữ ký ID token. |
| `userinfo_endpoint` | Trả về các claim về người dùng khi RP gửi access token hợp lệ. |
| `end_session_endpoint` | Endpoint kết thúc phiên tại OP nếu OP hỗ trợ cơ chế này. |

RP phải lấy metadata từ issuer đã được cấu hình và tin cậy. Không nên nhận một issuer tùy ý từ tham số do người dùng hoặc một nguồn không đáng tin cậy cung cấp rồi tự động khám phá endpoint theo issuer đó. Việc này có thể khiến ứng dụng gửi mã hoặc token đến máy chủ giả mạo.

### 2.3. ID token và danh tính người dùng

ID token là một đối tượng bảo mật do OP phát hành, thường ở định dạng JWT được ký. Nó truyền đạt cho RP rằng OP đã xác thực một người dùng trong ngữ cảnh của một giao dịch OIDC. Một số claim quan trọng gồm:

| Claim | Ý nghĩa và cách RP sử dụng |
| --- | --- |
| `iss` | Issuer đã phát hành token. RP so sánh chính xác với issuer được cấu hình. |
| `sub` | Định danh chủ thể người dùng tại issuer. RP nên dùng cặp `(iss, sub)` làm khóa nhận diện ổn định trong phạm vi tích hợp. |
| `aud` | Đối tượng nhận token; phải bao gồm `client_id` của RP. |
| `exp` | Thời điểm token hết hạn; RP từ chối token đã hết hạn. |
| `iat` | Thời điểm token được phát hành; RP có thể kiểm tra tính hợp lý của thời gian phát hành. |
| `nonce` | Giá trị gắn ID token với yêu cầu xác thực đã khởi tạo; RP đối chiếu với nonce đã lưu cho giao dịch đó. |
| `auth_time` | Thời điểm người dùng được xác thực, nếu có trong token. |
| `acr`, `amr` | Thông tin về mức hoặc phương thức xác thực, nếu OP phát hành và RP có chính sách sử dụng. |
| `azp` | Authorized party; cần được kiểm tra theo quy tắc OIDC khi claim này xuất hiện hoặc khi cấu hình yêu cầu. |

`sub` là định danh do OP cấp, không nên mặc định là email, tên đăng nhập hay mã nhân viên. Một OP có thể dùng pairwise subject để cung cấp giá trị `sub` khác nhau cho các RP hoặc nhóm RP khác nhau nhằm hạn chế khả năng liên kết hoạt động của cùng một người dùng giữa các ứng dụng. Vì vậy, RP không nên tự ghép tài khoản chỉ dựa trên email hoặc tên hiển thị.

RP có thể yêu cầu thêm claim bằng các scope như `profile` hoặc `email`, nhưng việc một claim được yêu cầu không có nghĩa là OP luôn có dữ liệu hoặc luôn được phép tiết lộ dữ liệu đó. RP cần xử lý trường hợp claim vắng mặt và kiểm tra các thuộc tính xác minh, ví dụ `email_verified`, trước khi dùng email cho một quyết định nhạy cảm.

## 3. Relying Party (RP)

RP là ứng dụng tin cậy một OP đã được cấu hình để xác thực người dùng. RP có thể là website, ứng dụng mobile, ứng dụng desktop hoặc một thành phần dịch vụ có luồng đăng nhập OIDC. Từ góc nhìn OAuth 2.0, RP là một Client; từ góc nhìn OIDC, nó có thêm trách nhiệm xử lý kết quả xác thực.

### 3.1. Các trách nhiệm của RP

- **Đăng ký và cấu hình OP:** lưu issuer, `client_id`, redirect URI và phương thức xác thực client phù hợp với loại ứng dụng.
- **Khởi tạo yêu cầu OIDC:** gửi yêu cầu có scope `openid`, chọn flow phù hợp và tạo các giá trị liên kết giao dịch như `state` và `nonce`.
- **Bảo vệ callback:** chỉ chấp nhận phản hồi phù hợp với giao dịch đang chờ; kiểm tra `state` và xử lý lỗi hoặc phản hồi bất thường.
- **Đổi authorization code:** gửi code đến token endpoint; với public client, sử dụng PKCE. Confidential client cũng nên dùng PKCE để tăng khả năng chống đánh cắp hoặc chèn authorization code.
- **Xác minh ID token:** kiểm tra chữ ký, issuer, audience, thời hạn, nonce và các điều kiện liên quan trước khi chấp nhận kết quả đăng nhập.
- **Tạo phiên ứng dụng:** sau khi xác thực thành công, tạo phiên riêng của RP, áp dụng thời hạn và cơ chế gia hạn/kết thúc phiên phù hợp.
- **Áp dụng phân quyền cục bộ:** quyết định người dùng được truy cập chức năng hoặc dữ liệu nào theo chính sách của ứng dụng.
- **Bảo vệ token:** lưu token ở vị trí phù hợp với nền tảng, giới hạn quyền truy cập, tránh ghi token vào log và không để token rò rỉ qua URL hoặc mã phân tích.

RP chịu trách nhiệm về an toàn của ứng dụng và phiên cục bộ. Việc OP xác thực thành công chỉ chứng minh danh tính theo kết quả OIDC đã được kiểm tra; nó không thay thế kiểm tra quyền trên từng tài nguyên của RP.

### 3.2. Authorization Code Flow dưới góc nhìn vai trò

Authorization Code Flow là lựa chọn phổ biến cho đăng nhập OIDC. Luồng sau mô tả trách nhiệm của từng bên ở mức khái quát:

```mermaid
sequenceDiagram
    actor U as End-User
    participant B as Browser / User-Agent
    participant RP as Relying Party
    participant OP as OpenID Provider

    U->>B: Mở ứng dụng RP
    B->>RP: Yêu cầu đăng nhập
    RP->>RP: Tạo state, nonce và PKCE code_verifier/code_challenge
    RP-->>B: Chuyển hướng đến authorization_endpoint
    B->>OP: Authorization request (scope=openid, state, nonce, code_challenge)
    OP->>U: Xác thực người dùng và yêu cầu consent nếu cần
    U->>OP: Hoàn tất xác thực / consent
    OP-->>B: Chuyển hướng về redirect_uri với authorization code và state
    B->>RP: Gửi callback
    RP->>RP: Đối chiếu state với giao dịch đã lưu
    RP->>OP: Gửi code và code_verifier đến token_endpoint
    OP-->>RP: Trả ID token và access token (nếu được cấp)
    RP->>RP: Xác minh ID token và tạo phiên ứng dụng
    opt Cần thêm claim người dùng
        RP->>OP: Gọi userinfo_endpoint bằng access token
        OP-->>RP: Trả UserInfo claims
        RP->>RP: Kiểm tra sub khớp với ID token
    end
    RP-->>B: Hoàn tất đăng nhập
```

Các giá trị trong yêu cầu có mục đích riêng:

- `state` liên kết phản hồi callback với yêu cầu do RP khởi tạo, giúp chống CSRF và nhầm lẫn giao dịch. RP phải kiểm tra giá trị nhận lại với giá trị đã lưu.
- `nonce` liên kết ID token với yêu cầu xác thực cụ thể, giúp RP phát hiện token bị phát lại hoặc bị đưa vào nhầm giao dịch.
- PKCE tạo cặp `code_verifier` và `code_challenge`. RP giữ verifier bí mật trong giao dịch và gửi challenge trong authorization request; khi đổi code, RP gửi verifier để OP kiểm tra. Kẻ chỉ chặn được authorization code sẽ khó đổi code nếu không có verifier.

Authorization code đi qua trình duyệt, còn việc đổi code lấy token diễn ra giữa RP và OP qua back-channel. RP cần dùng TLS, redirect URI đã đăng ký chính xác và kiểm tra đầy đủ phản hồi. Với ứng dụng mobile hoặc loại public client khác, không thể dựa vào client secret được nhúng trong ứng dụng như một bí mật thực sự; PKCE là biện pháp bảo vệ quan trọng cho luồng code.

### 3.3. RP xác minh token như thế nào?

RP không được chấp nhận ID token chỉ vì có thể giải mã phần payload của JWT. Giải mã không chứng minh token được OP ký hoặc token dành cho RP. Trước khi tạo phiên, RP cần thực hiện tối thiểu các kiểm tra sau:

1. Lấy khóa xác minh từ `jwks_uri` thuộc OP đã cấu hình; chọn khóa phù hợp với `kid` và xử lý việc xoay vòng khóa an toàn.
2. Xác minh chữ ký bằng thuật toán được cấu hình cho phép. Không tự tin vào thuật toán do token tùy ý đề xuất và không chấp nhận token không có chữ ký trong trường hợp triển khai yêu cầu chữ ký.
3. Kiểm tra `iss` khớp chính xác issuer tin cậy và `aud` bao gồm `client_id` của RP.
4. Kiểm tra `azp` theo quy tắc OIDC khi có nhiều audience hoặc khi claim này xuất hiện; từ chối token không thỏa điều kiện của client.
5. Kiểm tra `exp`, `iat` và các giới hạn thời gian liên quan, có tính đến sai lệch đồng hồ nhỏ theo chính sách.
6. Đối chiếu `nonce` với giao dịch đăng nhập đang chờ và chỉ chấp nhận token thuộc giao dịch đó.
7. Nếu gọi UserInfo, kiểm tra claim `sub` trong phản hồi trùng với `sub` của ID token.

RP cũng cần kiểm tra rằng token thuộc đúng loại và đúng mục đích. **ID token dành cho RP để xác nhận đăng nhập; access token dành cho Resource Server để cho phép truy cập API.** Không gửi ID token đến API thay cho access token, và không suy ra danh tính người dùng chỉ bằng cách đọc một access token nếu giao thức hoặc hợp đồng của API không quy định điều đó.

## 4. Ranh giới tin cậy giữa OP, RP và Resource Server

OP và RP hợp tác nhưng không chia sẻ toàn bộ trách nhiệm bảo mật. Mỗi bên có miền kiểm soát riêng:

| Ranh giới | OP chịu trách nhiệm | RP / Resource Server chịu trách nhiệm |
| --- | --- | --- |
| Danh tính và xác thực | Xác thực End-User, quản lý phương thức xác thực và phát hành kết quả OIDC. | Kiểm tra kết quả OIDC và liên kết danh tính ngoài với tài khoản cục bộ theo chính sách. |
| Token | Ký ID token, cấp token theo yêu cầu và bảo vệ khóa ký. | Xác minh ID token; bảo vệ token nhận được; chỉ gửi access token đến đúng Resource Server. |
| Phiên | Quản lý phiên SSO tại OP. | Quản lý cookie/phiên cục bộ, thời hạn, đăng xuất và thu hồi quyền truy cập trong ứng dụng. |
| Consent và scope | Xử lý consent và giới hạn dữ liệu/quyền được cấp theo chính sách OP. | Chỉ yêu cầu scope cần thiết, giải thích mục đích sử dụng và không vượt quá quyền được cấp. |
| Phân quyền nghiệp vụ | Cung cấp claim hoặc thông tin xác thực nếu được phép. | Quyết định quyền truy cập vào chức năng và dữ liệu của ứng dụng/API. |

Các điểm cần giữ rõ trong thiết kế:

- **Front-channel không phải kênh tin cậy tuyệt đối.** Trình duyệt chuyển hướng giữa RP và OP; tham số callback có thể bị can thiệp. Vì vậy cần `state`, redirect URI chính xác và PKCE.
- **Back-channel cũng cần xác thực và bảo vệ.** RP trao đổi code/token qua TLS và xác thực client khi loại client yêu cầu. Không ghi authorization code, access token, refresh token hoặc client secret vào log.
- **Chữ ký chỉ xác nhận nguồn phát hành và tính toàn vẹn.** RP vẫn phải kiểm tra issuer, audience, thời hạn, nonce và ngữ cảnh giao dịch; token có chữ ký hợp lệ nhưng phát hành cho ứng dụng khác vẫn không được chấp nhận.
- **Claim là dữ liệu đầu vào cho chính sách.** Không cấp quyền quản trị chỉ vì token chứa một chuỗi tên nhóm hoặc email. RP cần xác định nguồn, độ tin cậy, thời điểm cập nhật và quy tắc ánh xạ claim sang quyền nội bộ.
- **Phiên OP và phiên RP độc lập.** Người dùng đăng xuất khỏi một ứng dụng chưa chắc đã đăng xuất khỏi OP hoặc các ứng dụng khác. Thiết kế cần xác định rõ hành vi local logout, RP-initiated logout và cơ chế logout liên kênh nếu có.

Access token có thể là JWT hoặc định dạng opaque tùy hệ thống. Resource Server phải xác minh token theo hợp đồng của Authorization Server, chẳng hạn kiểm tra chữ ký và claim hoặc gọi introspection khi token opaque. RP không nên tự giả định mọi access token đều là JWT hay mọi token đều có thể đọc và xác minh theo cùng một cách.

## 5. Ví dụ: cổng nhân sự dùng đăng nhập tập trung

Một doanh nghiệp có OP dùng chung cho nhiều ứng dụng. Cổng nhân sự là RP, còn API hồ sơ nhân viên là Resource Server.

1. Nhân viên mở cổng nhân sự và chọn đăng nhập bằng tài khoản doanh nghiệp.
2. Cổng nhân sự chuyển trình duyệt đến OP với `scope=openid`, `client_id`, `redirect_uri`, `state`, `nonce` và PKCE challenge.
3. OP xác thực nhân viên theo chính sách doanh nghiệp. Nếu cần, OP yêu cầu MFA hoặc consent trước khi tiếp tục.
4. OP trả authorization code về callback đã đăng ký. Cổng nhân sự kiểm tra `state`, đổi code bằng PKCE verifier và nhận ID token.
5. Cổng nhân sự xác minh chữ ký và các claim bắt buộc. Sau đó nó tìm tài khoản cục bộ bằng `(iss, sub)` và tạo phiên ứng dụng.
6. Khi nhân viên mở hồ sơ, cổng nhân sự dùng access token phù hợp để gọi API. API tự kiểm tra token và quyền truy cập dữ liệu.

Nếu nhân viên đã đăng nhập OP ở một ứng dụng khác, OP có thể sử dụng phiên SSO hiện có để giảm thao tác đăng nhập. Tuy nhiên, cổng nhân sự vẫn phải xử lý callback, xác minh token và tạo phiên riêng. Nếu nhân viên bị khóa tài khoản hoặc quyền thay đổi, hệ thống cần có chính sách cập nhật trạng thái và chấm dứt phiên phù hợp; một ID token đã phát hành trước đó không tự động phản ánh mọi thay đổi sau thời điểm phát hành.

## 6. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| OP và RP là hai tên gọi cho cùng một ứng dụng. | Đây là hai vai trò trong một quan hệ OIDC. Một sản phẩm có thể đảm nhiệm cả hai vai trò trong các tích hợp khác nhau, nhưng cần phân biệt rõ từng giao dịch. |
| OP xác thực xong thì RP có thể tin mọi dữ liệu trả về. | RP phải xác minh token và kiểm tra claim theo đúng issuer, audience, thời hạn và giao dịch. |
| ID token và access token có thể dùng thay thế nhau. | ID token dành cho RP; access token dành cho Resource Server và phạm vi truy cập được cấp. |
| Có `email` trong ID token nghĩa là email luôn duy nhất và đã xác minh. | RP phải xem xét `email_verified`, chính sách của OP và quy tắc liên kết tài khoản; `(iss, sub)` mới là định danh OIDC phù hợp. |
| Đăng xuất khỏi RP đồng nghĩa đăng xuất khỏi OP và mọi ứng dụng. | Phiên cục bộ và phiên SSO là các phiên riêng; hành vi đăng xuất phụ thuộc các cơ chế được triển khai. |
| Có chữ ký JWT hợp lệ là đủ để chấp nhận ID token. | Còn phải kiểm tra `iss`, `aud`, `exp`, `nonce`, và các điều kiện OIDC khác. |

## 7. Checklist khi thiết kế tích hợp

**Đối với OP:**

- Công bố issuer và metadata OIDC ổn định qua TLS.
- Đăng ký chính xác redirect URI và kiểm soát client được phép sử dụng.
- Bảo vệ quy trình xác thực, consent, khóa ký và phiên SSO.
- Phát hành ID token với claim phù hợp; quản lý vòng đời và thay khóa có thể dự đoán.
- Cung cấp cơ chế kết thúc phiên hoặc thu hồi token theo khả năng và chính sách của hệ thống.

**Đối với RP:**

- Cấu hình issuer tin cậy trước; không tự động tin issuer do người dùng cung cấp.
- Gửi `scope=openid`; dùng Authorization Code Flow với PKCE và tạo `state`, `nonce` riêng cho mỗi giao dịch.
- Đối chiếu callback với giao dịch đang chờ và chỉ dùng redirect URI đã đăng ký.
- Xác minh chữ ký, `iss`, `aud`, `exp`, `nonce` và `azp` khi áp dụng; xử lý thay đổi khóa từ JWKS.
- Liên kết tài khoản bằng `(iss, sub)`; không dùng email làm khóa định danh duy nhất nếu chưa có chính sách xác minh phù hợp.
- Tạo và quản lý phiên cục bộ; bảo vệ token; áp dụng phân quyền tại RP và Resource Server.
- Xác định rõ cách xử lý refresh, thu hồi token và đăng xuất để tránh phiên tồn tại lâu hơn chính sách mong muốn.

Khi rà soát một tích hợp OIDC, hãy luôn trả lời được ba câu hỏi: **Ai xác thực người dùng? Ai kiểm tra kết quả xác thực? Ai quyết định quyền truy cập tài nguyên?** Thông thường, OP trả lời câu hỏi thứ nhất; RP kiểm tra kết quả và quản lý phiên ứng dụng; RP cùng Resource Server chịu trách nhiệm thực thi phân quyền đối với tài nguyên của mình.
