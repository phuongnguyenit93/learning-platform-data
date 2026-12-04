# Không dùng ID token thay access token để gọi API

Trong một luồng OpenID Connect (OIDC), ứng dụng có thể nhận cả ID token và access token. Hai token có thể được phát hành cùng lúc và đôi khi đều có định dạng JWT, nhưng chúng phục vụ hai mục đích khác nhau. **ID token dành cho OIDC client để xác minh kết quả xác thực người dùng; access token dành cho Resource Server để cấp quyền truy cập API.** Gửi ID token đến API thay cho access token làm sai ranh giới tin cậy, có thể dẫn đến token substitution, chấp nhận nhầm đối tượng nhận hoặc bỏ qua các quyền truy cập mà API cần kiểm tra.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module tập trung phân biệt OAuth 2.0 dùng cho ủy quyền với OIDC dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ. Nội dung bài áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Hai token, hai hợp đồng bảo mật

OAuth 2.0 là framework ủy quyền. Nó cho phép client nhận access token để truy cập tài nguyên được bảo vệ. OIDC xây dựng trên OAuth 2.0 và bổ sung một lớp xác thực người dùng. Khi client yêu cầu scope `openid`, OpenID Provider có thể phát hành ID token để client biết kết quả xác thực.

| Thuộc tính | ID token | Access token |
|---|---|---|
| Mục đích | Truyền thông tin về kết quả xác thực người dùng cho OIDC client. | Đại diện cho quyền truy cập được cấp để gọi một Resource Server. |
| Bên nhận dự kiến | Client OIDC (Relying Party), thường được xác định trong `aud`. | API hoặc tài nguyên đích, theo audience/resource và hợp đồng của Authorization Server. |
| Bên xác minh chính | OIDC client. | Resource Server nhận request. |
| Thông tin thường gặp | `iss`, `sub`, `aud`, `exp`, `iat`, có thể có `nonce`, `auth_time`, `acr`, `amr`. | Có thể biểu diễn subject, client, scope/permission, audience, thời hạn và thông tin khác theo profile. |
| Định dạng | OIDC ID token là JWT. | Có thể là chuỗi opaque hoặc JWT; OAuth 2.0 không bắt buộc access token phải là JWT. |
| Cách sử dụng | Xác minh đăng nhập và tạo ngữ cảnh phiên ứng dụng. | Gửi đến API bằng cơ chế được quy định, thường là `Authorization: Bearer`. |

Điểm phân biệt quan trọng nhất là **audience và mục đích phát hành**. ID token được phát hành cho client để client xác minh danh tính trong một lần xác thực. Access token được phát hành để Resource Server quyết định có chấp nhận request hay không. Việc cả hai token cùng do một nhà cung cấp phát hành, cùng có chữ ký hợp lệ hoặc cùng chứa claim `sub` không làm chúng có thể thay thế nhau.

## 2. ID token dành cho OIDC client

ID token là một cấu trúc JWT do OpenID Provider phát hành theo OIDC Core. Nó truyền các claim về sự kiện xác thực và chủ thể đã được xác thực. Một ID token thường có những claim sau:

| Claim | Ý nghĩa | Cách client sử dụng |
|---|---|---|
| `iss` | Issuer phát hành token. | So khớp chính xác với issuer mà client đã cấu hình và tin cậy. |
| `sub` | Định danh chủ thể trong phạm vi issuer. | Kết hợp với `iss` để nhận diện tài khoản; không mặc định đây là ID toàn cục hoặc email. |
| `aud` | Đối tượng nhận ID token. | Phải bao gồm `client_id` của OIDC client dự kiến nhận token. |
| `azp` | Authorized party, được dùng trong các trường hợp OIDC quy định. | Kiểm tra theo quy tắc OIDC, đặc biệt khi `aud` có nhiều giá trị. |
| `exp` | Thời điểm hết hạn. | Từ chối token đã hết hạn, có xét chính sách clock skew hợp lý. |
| `iat` | Thời điểm phát hành. | Kiểm tra tính hợp lý của thời điểm phát hành. |
| `nonce` | Giá trị liên kết ID token với yêu cầu xác thực ban đầu. | Nếu client gửi nonce, phải so khớp claim với nonce đã lưu cho giao dịch đó. |
| `auth_time` | Thời điểm người dùng được xác thực. | Dùng khi yêu cầu xác thực có `max_age` hoặc ứng dụng cần kiểm tra độ mới của lần đăng nhập. |
| `acr`, `amr` | Thông tin về mức hoặc phương thức xác thực theo profile. | Diễn giải theo chính sách và hợp đồng của OpenID Provider. |

Client phải xác minh chữ ký ID token bằng khóa tin cậy của issuer, kiểm tra thuật toán được phép, `iss`, `aud`, `exp`, `iat` và các yêu cầu OIDC liên quan. Khi có `nonce`, phải kiểm tra nó khớp với yêu cầu đã khởi tạo. Nếu các kiểm tra không đạt, client không được tạo phiên đăng nhập dựa trên token đó.

ID token không phải một giấy phép tổng quát để truy cập dữ liệu. Claim `sub` chỉ nhận diện chủ thể trong phạm vi issuer; nó không chứng minh rằng chủ thể có quyền đọc một hồ sơ, sửa một bản ghi hoặc gọi mọi API. Quyền truy cập tài nguyên phải được thể hiện qua access token và được Resource Server kiểm tra theo chính sách.

## 3. Access token dành cho Resource Server

Access token là thông tin xác thực mà client trình cho Resource Server khi gọi API. Token đại diện cho quyền đã được cấp trong một ngữ cảnh cụ thể. Ngữ cảnh đó có thể là quyền được ủy quyền thay mặt người dùng (delegated access), quyền của chính ứng dụng/dịch vụ (app-only access), hoặc một mô hình ủy quyền khác được Authorization Server hỗ trợ.

Một access token có thể là:

- **Opaque token:** chuỗi không mang cấu trúc mà client không thể tự diễn giải. Resource Server có thể kiểm tra bằng introspection hoặc cơ chế tra cứu nội bộ.
- **JWT access token:** token có cấu trúc và chữ ký, theo profile hoặc hợp đồng của nhà cung cấp. Resource Server có thể xác minh chữ ký và claim theo chính sách.

OAuth 2.0 không quy định mọi access token đều phải là JWT. Vì vậy, client không nên tự giải mã hoặc dựa vào một trường claim chưa được cam kết. API phải biết rõ loại access token mà Authorization Server phát hành và cách xác minh tương ứng.

Với JWT access token, Resource Server thường cần kiểm tra:

1. Chữ ký hợp lệ bằng khóa tin cậy gắn với issuer đã cấu hình.
2. Thuật toán ký nằm trong danh sách cho phép; không tự tin thuật toán do token đề xuất.
3. `iss` khớp với issuer tin cậy.
4. `aud` hoặc resource indicator bao gồm API đang nhận request.
5. `exp`, `nbf` nếu có, và các điều kiện thời gian khác còn hợp lệ.
6. Scope, role hoặc permission cần thiết cho hành động.
7. Ngữ cảnh chủ thể và chính sách nghiệp vụ, chẳng hạn tenant, chủ sở hữu, quan hệ chia sẻ và trạng thái tài nguyên.

Với opaque token, Resource Server có thể gọi introspection endpoint theo RFC 7662 hoặc tra cứu trạng thái theo cơ chế đã thống nhất. Resource Server không được xem việc token được truyền qua HTTPS là đủ để chấp nhận token; TLS bảo vệ kênh, còn API vẫn phải xác minh thông tin xác thực và quyền truy cập.

## 4. Vì sao không thể dùng ID token gọi API?

### Audience không đúng

ID token được phát hành cho `client_id` của OIDC client. API thường là một resource server khác với audience riêng. Nếu API chấp nhận ID token chỉ vì chữ ký đúng và `iss` đáng tin, API có thể chấp nhận token được phát hành cho một đối tượng nhận khác. Đây là lỗi kiểm tra audience và ranh giới tin cậy.

Ví dụ, client `work-planner-web` nhận ID token với `aud` là `work-planner-web`. API `calendar-api` chỉ nên chấp nhận access token được phát hành cho `calendar-api` theo cấu hình. Việc ID token có `sub` của nhân viên và được ký bởi cùng issuer không biến nó thành token dành cho `calendar-api`.

### ID token không phải hợp đồng quyền API

ID token tập trung vào kết quả xác thực. Nó không nhất thiết chứa scope hoặc permission của API, và các claim về danh tính không thể thay thế quyết định ủy quyền. Nếu API dựa vào `sub` trong ID token rồi cho phép đọc/sửa dữ liệu mà không kiểm tra scope, audience và chính sách tài nguyên, API đã tự tạo ra một mô hình phân quyền không được giao thức đảm bảo.

### Nguy cơ token substitution và confused deputy

Nếu một API chấp nhận bất kỳ JWT nào từ một issuer đáng tin mà không kiểm tra token type, audience và mục đích phát hành, kẻ tấn công có thể đưa một token hợp lệ nhưng dành cho client hoặc dịch vụ khác. API trở thành confused deputy: nó sử dụng quyền của chính mình để xử lý yêu cầu dựa trên một bằng chứng xác thực không được phát hành cho API đó.

Kịch bản lỗi điển hình:

1. Ứng dụng đăng nhập người dùng qua OIDC và nhận ID token.
2. Ứng dụng gửi ID token đến API vì token có vẻ là JWT hợp lệ.
3. API chỉ kiểm tra chữ ký và issuer, bỏ qua audience và loại token.
4. API lấy `sub` từ ID token làm danh tính đã xác thực rồi xử lý yêu cầu, dù token được phát hành cho client chứ không phải API.

Kết quả là API chấp nhận nhầm token có mục đích khác. Việc token còn hạn và chữ ký hợp lệ không khắc phục được lỗi này.

## 5. Luồng đúng: xác thực bằng ID token, gọi API bằng access token

Trong Authorization Code Flow với OIDC, client yêu cầu scope `openid` cùng các scope cần cho API. Authorization Server có thể trả về authorization code, sau đó client đổi code tại token endpoint để nhận ID token và access token. Mỗi token được dùng theo hợp đồng riêng.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as OIDC client
    participant OP as OpenID Provider / AS
    participant API as Resource Server
    U->>C: Bắt đầu đăng nhập
    C->>OP: Authorization request: code, openid, API scopes, PKCE
    OP->>U: Xác thực và consent nếu cần
    OP-->>C: Authorization code qua redirect
    C->>OP: Đổi code kèm code_verifier
    OP-->>C: ID token + access token (và có thể refresh token)
    C->>C: Xác minh ID token và tạo phiên ứng dụng
    C->>API: API request với access token
    API->>API: Xác minh access token, audience và quyền
    API-->>C: Trả dữ liệu được phép
```

Quy trình này có hai bước xác minh ở hai bên:

- **OIDC client xác minh ID token** để xác nhận kết quả đăng nhập và liên kết tài khoản theo `(iss, sub)`.
- **Resource Server xác minh access token** để quyết định request API có được phép hay không.

Không chuyển ID token đến API như một cách “chứng minh người dùng đã đăng nhập”. Nếu API cần biết người dùng nào đang được đại diện, access token phải được phát hành với ngữ cảnh phù hợp và API phải diễn giải subject theo hợp đồng của token. Nếu hệ thống nhiều dịch vụ cần chuyển tiếp ngữ cảnh ủy quyền, hãy dùng cơ chế token exchange hoặc delegation được hỗ trợ, thay vì đổi tên hoặc tái sử dụng ID token.

## 6. Ví dụ request HTTP đúng và sai

Giả sử ứng dụng đã nhận:

- `id_token`: token xác thực dành cho client `work-planner-web`.
- `access_token`: token được cấp để gọi `calendar-api` với scope đọc sự kiện.

Request đúng gửi access token:

```http
GET /v1/events HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token_for_calendar_api>
Accept: application/json
```

Request sai dùng ID token:

```http
GET /v1/events HTTP/1.1
Host: api.example.test
Authorization: Bearer <id_token_for_work_planner_web>
Accept: application/json
```

API phải từ chối request thứ hai vì token không được phát hành cho audience/API đó và không phải loại access token mà API chấp nhận. Không được “sửa” bằng cách thêm `sub` hoặc scope vào ID token phía client; client không có quyền tự thay đổi claim đã được issuer ký.

Một số hệ thống có thể phát hành access token dưới dạng JWT với claim `aud`, `scope` hoặc `client_id`; hệ thống khác dùng opaque token. Các claim cụ thể không giống nhau giữa mọi nhà cung cấp. Hợp đồng API phải nêu rõ issuer, audience/resource, loại token và chính sách xác minh.

## 7. Phân biệt nơi lưu và vòng đời token

ID token và access token có vòng đời khác nhau. ID token thường được client xử lý sau khi đăng nhập để tạo phiên ứng dụng. Ứng dụng web có backend có thể tạo cookie phiên riêng với thuộc tính bảo mật phù hợp; trình duyệt không cần gửi ID token đến từng API. Mobile client có thể duy trì phiên ứng dụng và quản lý token theo cơ chế lưu trữ an toàn của nền tảng.

Access token được lưu hoặc giữ trong phạm vi cần thiết để gọi API. Vì bearer token có thể bị sử dụng bởi bên nào nắm giữ, cần bảo vệ khỏi log, URL, analytics, mã JavaScript không đáng tin và nơi lưu trữ dễ bị trích xuất. Refresh token nếu được cấp có giá trị dài hạn hơn và cần kiểm soát chặt, có thể dùng rotation hoặc ràng buộc theo client/thiết bị tùy khả năng nền tảng.

Đăng xuất khỏi ứng dụng cần xử lý phiên ứng dụng và token theo chính sách. Xóa ID token khỏi bộ nhớ không tự động thu hồi access token hoặc refresh token; ngược lại, access token hết hạn không nhất thiết chấm dứt phiên đăng nhập ở OpenID Provider. Các trạng thái này cần được quản lý riêng.

## 8. API nên xác minh token như thế nào?

Resource Server cần có một chính sách chấp nhận token rõ ràng. Chính sách đó nên được cấu hình từ issuer tin cậy, không suy ra từ token do client gửi. Các bước tổng quát:

1. Nhận access token qua phương thức được API hỗ trợ, thường là HTTP Authorization header với scheme Bearer.
2. Xác định token thuộc issuer và profile nào theo cấu hình tin cậy.
3. Nếu token opaque, dùng introspection hoặc cơ chế tra cứu được chỉ định. Nếu token JWT, xác minh chữ ký bằng khóa gắn với issuer.
4. Kiểm tra loại token theo profile, issuer, audience/resource, thời hạn và các claim bắt buộc.
5. Kiểm tra scope/permission cần cho endpoint và hành động.
6. Kiểm tra quyền ở tầng nghiệp vụ: chủ sở hữu, tenant, quan hệ chia sẻ, trạng thái và các ràng buộc khác.
7. Chỉ xử lý request khi mọi kiểm tra đều đạt; nếu không, trả lỗi xác thực hoặc từ chối truy cập phù hợp.

Với JWT access token theo RFC 9068, Resource Server có thể áp dụng profile JWT Access Token, trong đó `typ` thường được biểu diễn là `at+jwt`. Tuy nhiên, không phải mọi access token đều tuân theo profile này; chỉ kiểm tra `typ` khi hợp đồng của issuer quy định. Dù dùng profile nào, API phải xác minh token được phát hành cho đúng resource và có quyền cần thiết.

API không nên dùng cùng một hàm kiểm tra chung cho ID token và access token rồi chỉ thay đổi vài claim tùy tiện. Nên tách rõ validation policy theo loại token và đối tượng nhận. Điều này làm giảm nguy cơ một token hợp lệ trong ngữ cảnh này bị chấp nhận nhầm ở ngữ cảnh khác.

## 9. OIDC UserInfo cũng cần access token

OIDC định nghĩa UserInfo endpoint để client lấy claim về người dùng. Client gọi UserInfo bằng access token được cấp cho mục đích đó, thường với scope như `openid profile email` tùy nhu cầu và chính sách. UserInfo endpoint không được gọi bằng ID token như thể ID token là bearer token chung.

Khi nhận phản hồi UserInfo, client cần kiểm tra `sub` trong phản hồi khớp với `sub` của ID token trong cùng ngữ cảnh xác thực. Việc đối chiếu này giúp tránh liên kết nhầm thông tin hồ sơ với một người dùng khác. Client cũng phải tuân thủ scope đã yêu cầu và chỉ lưu những thuộc tính thực sự cần thiết.

## 10. Xử lý token không hợp lệ và phản hồi API

API nên phân biệt lỗi xác thực với lỗi quyền:

| Tình huống | Kết quả phù hợp ở API | Ý nghĩa |
|---|---|---|
| Không có token hoặc token không hợp lệ | `401 Unauthorized` | API không nhận được thông tin xác thực hợp lệ. |
| Gửi ID token thay cho access token | `401 Unauthorized` hoặc lỗi xác thực theo hợp đồng API | Sai loại token hoặc audience; không được xử lý như access token. |
| Access token hết hạn hoặc bị thu hồi | `401 Unauthorized` | Token không còn được chấp nhận. Client có thể xin token mới theo chính sách. |
| Access token hợp lệ nhưng thiếu scope | `403 Forbidden` hoặc phản hồi `insufficient_scope` theo Bearer Token Usage | Danh tính/token được chấp nhận nhưng không có quyền cần thiết. |
| Token hợp lệ, scope đủ nhưng người dùng không có quyền trên bản ghi | `403 Forbidden` hoặc phản hồi không tiết lộ sự tồn tại của tài nguyên theo chính sách | Kiểm tra phân quyền nghiệp vụ không đạt. |

Phản hồi lỗi không nên tiết lộ thông tin nội bộ như khóa ký, cấu hình issuer hoặc chi tiết xác minh nhạy cảm. Log bảo mật có thể ghi loại lỗi, issuer/client/resource liên quan và correlation ID, nhưng không ghi nguyên token.

## 11. Các biện pháp phòng vệ bổ sung

- **Ràng buộc audience:** access token chỉ được chấp nhận bởi API/resource mà token được phát hành cho.
- **Tách validation policy:** OIDC client xác minh ID token; Resource Server xác minh access token. Không dùng ID token như access token dự phòng.
- **Dùng Authorization Code + PKCE:** giảm nguy cơ authorization code bị đánh cắp và đổi bởi client khác.
- **Kiểm tra `state` và `nonce`:** `state` liên kết phản hồi authorization với yêu cầu client; `nonce` liên kết ID token với yêu cầu xác thực OIDC.
- **Giới hạn scope:** yêu cầu và cấp quyền tối thiểu, kiểm tra quyền cụ thể ở API.
- **Bảo vệ token:** chỉ truyền qua TLS, không đặt trong URL, không ghi vào log và giới hạn nơi lưu trữ.
- **Kiểm tra issuer và khóa:** chỉ tin issuer đã cấu hình; lấy JWKS từ metadata tin cậy, kiểm tra chữ ký và thuật toán theo allowlist.
- **Quản lý vòng đời:** access token có thời hạn phù hợp; refresh token được bảo vệ, rotation/thu hồi khi được hỗ trợ.
- **Không tin claim do client tự gửi:** API không dùng header hoặc body như `X-User-Id` làm bằng chứng danh tính nếu không có cơ chế xác thực và ràng buộc tin cậy riêng.

## 12. Ma trận kiểm thử để phát hiện lỗi dùng nhầm token

| Ca kiểm thử | Token hoặc điều kiện gửi đến API | Kết quả mong đợi |
|---|---|---|
| Access token hợp lệ | Đúng issuer, audience, thời hạn, scope và quyền tài nguyên | Chấp nhận request. |
| ID token hợp lệ của client | Chữ ký đúng nhưng `aud` là client OIDC | Từ chối; không chấp nhận làm access token. |
| JWT hợp lệ từ issuer khác | Chữ ký có thể hợp lệ theo khóa khác nhưng issuer không được tin cậy | Từ chối. |
| Access token đúng issuer, sai audience | Token dành cho API khác | Từ chối. |
| Access token hết hạn | `exp` đã qua | Từ chối xác thực. |
| Access token thiếu scope | Token hợp lệ nhưng không có quyền cho endpoint | Từ chối quyền. |
| Access token scope đủ, sai tenant | Người dùng không có quyền với tài nguyên đích | Từ chối theo chính sách nghiệp vụ. |
| Opaque token không còn active | Introspection trả `active=false` | Từ chối. |
| JWT access token bị sửa payload | Chữ ký không còn hợp lệ | Từ chối. |

Nên đưa các ca kiểm thử này vào kiểm thử bảo mật của API và xác minh cả log lẫn phản hồi. Đặc biệt, cần có một kiểm thử âm rõ ràng chứng minh API từ chối ID token hợp lệ được phát hành cho chính client đang sử dụng.

## 13. Những nhầm lẫn cần tránh

- **“Cả hai đều là JWT nên dùng thay nhau được.”** Định dạng không quyết định mục đích; audience và hợp đồng phát hành mới quyết định token dành cho ai.
- **“ID token có `sub`, vậy API có thể xác định người dùng.”** `sub` không phải quyền truy cập. API cần access token phù hợp và kiểm tra quyền tài nguyên.
- **“Chữ ký ID token hợp lệ là đủ để API chấp nhận.”** API còn phải xác minh loại token, issuer, audience, thời hạn và quyền theo hợp đồng access token.
- **“Access token luôn chứa thông tin người dùng.”** Access token có thể opaque hoặc đại diện cho quyền app-only; không suy luận danh tính chỉ từ việc có token.
- **“Có thể gửi ID token đến UserInfo.”** UserInfo được gọi bằng access token theo OIDC.
- **“Đăng xuất hoặc xóa ID token sẽ thu hồi mọi token.”** Phiên ứng dụng, ID token, access token và refresh token có vòng đời khác nhau.
- **“API có thể tin `X-User-Id` do client gửi kèm.”** Header do client kiểm soát không phải bằng chứng danh tính nếu không có cơ chế tin cậy riêng.

## 14. Ghi nhớ

ID token là bằng chứng về kết quả xác thực dành cho OIDC client; access token là thông tin cấp quyền dành cho Resource Server. ID token phải được client xác minh theo OIDC, bao gồm issuer, audience, chữ ký, thời hạn và nonce khi áp dụng. Access token phải được API xác minh theo hợp đồng của issuer, gồm chữ ký hoặc trạng thái, issuer, audience/resource, thời hạn, scope/permission và chính sách trên tài nguyên. Không chấp nhận ID token để gọi API chỉ vì nó là JWT hợp lệ hoặc có claim `sub`. Hãy dùng ID token để thiết lập ngữ cảnh đăng nhập ở client và dùng access token đúng audience để gọi API; nếu cần chuyển ngữ cảnh ủy quyền giữa các dịch vụ, dùng cơ chế delegation/token exchange được hỗ trợ.

## Tài liệu chuẩn tham khảo

- RFC 6749 — *The OAuth 2.0 Authorization Framework*.
- RFC 6750 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*.
- RFC 7662 — *OAuth 2.0 Token Introspection*.
- RFC 9068 — *JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens*.
- RFC 8693 — *OAuth 2.0 Token Exchange*.
- OpenID Connect Core 1.0 — phần ID Token Validation và UserInfo Endpoint.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
