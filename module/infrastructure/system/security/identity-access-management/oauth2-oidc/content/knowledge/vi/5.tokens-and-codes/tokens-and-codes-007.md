# Audience, scope, issuer, subject và thời hạn

Trong OAuth 2.0 và OpenID Connect (OIDC), token mang các thông tin giúp bên nhận xác định **ai phát hành token, token dành cho ai, token đại diện cho chủ thể nào, được phép làm gì và còn hiệu lực đến khi nào**. Những khái niệm `issuer`, `subject`, `audience`, `scope` và thời hạn thường xuất hiện cùng nhau, nhưng mỗi khái niệm giải quyết một câu hỏi bảo mật khác nhau.

Một ứng dụng chỉ nên chấp nhận token sau khi xác minh nguồn phát hành và chữ ký (nếu token có chữ ký), kiểm tra đúng đối tượng nhận, thời hạn và các quyền cần thiết. Không thể kết luận một token hợp lệ chỉ vì nó có claim `scope` phù hợp hoặc có thể giải mã thành công. Các nguyên tắc dưới đây áp dụng cho web server, SPA, native app, API và workload tự động; OAuth 2.0 tập trung vào ủy quyền, còn OIDC bổ sung thông tin xác thực danh tính người dùng.

## 1. Bốn câu hỏi cần trả lời khi đọc token

| Khái niệm | Câu hỏi bảo mật | Claim hoặc trường thường gặp |
| --- | --- | --- |
| **Issuer** | Ai đã phát hành token? | `iss` |
| **Subject** | Token đại diện cho người dùng hoặc chủ thể nào? | `sub` |
| **Audience** | Token được phát hành cho ứng dụng hoặc API nào? | `aud` |
| **Scope** | Token cho phép thực hiện những loại thao tác nào? | `scope` hoặc trường quyền theo profile của nhà cung cấp |
| **Thời hạn** | Token có hiệu lực trong khoảng thời gian nào? | `exp`, thường kết hợp với `iat` và đôi khi `nbf` |

Các giá trị này bổ sung cho nhau. `iss` xác định nguồn tin cậy, `sub` xác định chủ thể trong miền của issuer, `aud` giới hạn nơi nhận token, `scope` mô tả quyền được cấp và `exp` giới hạn thời gian sử dụng. Bên nhận phải kiểm tra tất cả điều kiện cần thiết theo loại token và giao thức đang dùng.

## 2. Issuer (`iss`): ai phát hành token?

**Issuer** là máy chủ hoặc miền danh tính phát hành token. Trong OIDC, claim `iss` của ID token phải khớp chính xác với issuer đã được RP cấu hình và tin cậy. Trong hệ thống OAuth phát hành JWT access token, Resource Server cũng cần xác minh issuer theo hợp đồng token của Authorization Server.

Ví dụ một issuer:

```text
https://identity.example.com
```

Khi cấu hình một OP, RP thường lấy metadata từ issuer đã biết, xác nhận trường `issuer` trong metadata khớp chính xác với giá trị cấu hình, rồi sử dụng các endpoint được công bố như `authorization_endpoint`, `token_endpoint` và `jwks_uri`. Việc này tạo chuỗi tin cậy từ cấu hình ban đầu đến khóa dùng để xác minh chữ ký.

### 2.1. Cách kiểm tra issuer

- So sánh `iss` với issuer tin cậy theo quy tắc chính xác của giao thức; không tùy tiện bỏ dấu `/`, đổi chữ hoa/thường hoặc chuẩn hóa URL theo cách làm hai giá trị khác nhau trở thành một.
- Gắn khóa JWKS, metadata và cache với đúng issuer. Không dùng khóa của issuer A để xác minh token được khai báo do issuer B phát hành.
- Nếu ứng dụng hỗ trợ nhiều issuer, duy trì danh sách issuer được phép và chính sách riêng cho từng issuer. Không tự động tin issuer được lấy từ tham số người dùng hoặc nội dung token.
- Chỉ tải metadata và JWKS qua HTTPS từ endpoint đã được cấu hình và xác nhận. Không tự động lấy khóa từ URL bất kỳ trong header JWT.

Một chữ ký hợp lệ chỉ chứng minh token được ký bằng khóa tương ứng. Nếu ứng dụng chấp nhận khóa từ một issuer không đáng tin cậy, token giả vẫn có thể vượt qua kiểm tra chữ ký. Do đó, xác minh chữ ký và xác minh `iss` là hai bước cần thiết, có quan hệ với nhau.

## 3. Subject (`sub`): token đại diện cho ai?

`sub` là định danh của **chủ thể** trong miền của issuer. Trong ID token OIDC, `sub` xác định End-User đã được OP xác thực. RP thường dùng cặp `(iss, sub)` làm khóa định danh ổn định cho tài khoản liên kết với OP.

Ví dụ:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-8f31a2"
}
```

Giá trị `sub` không nhất thiết là email, tên đăng nhập, số điện thoại hay mã nhân viên. Nó có thể là chuỗi định danh nội bộ, không mang ý nghĩa nghiệp vụ đối với RP. Cùng một chuỗi `sub` từ hai issuer khác nhau cũng không có nghĩa là cùng một người.

### 3.1. Vì sao phải ghép `iss` với `sub`?

Định danh OIDC có phạm vi theo issuer. Ví dụ:

| Issuer | Subject | Danh tính trong tích hợp |
| --- | --- | --- |
| `https://id-a.example.com` | `u-1042` | Chủ thể `u-1042` do issuer A quản lý |
| `https://id-b.example.net` | `u-1042` | Chủ thể `u-1042` do issuer B quản lý |

Hai hàng có cùng `sub` nhưng là hai định danh khác nhau vì issuer khác nhau. Dùng riêng `sub` làm khóa toàn cục có thể dẫn đến ghép nhầm tài khoản.

### 3.2. Pairwise subject và quyền riêng tư

OP có thể phát hành **pairwise subject identifier**: cùng một người dùng nhận các giá trị `sub` khác nhau ở các RP hoặc nhóm RP khác nhau. Cách này hạn chế việc nhiều ứng dụng phối hợp đối chiếu hoạt động của cùng người dùng chỉ bằng một định danh chung.

Vì vậy, một RP không nên giả định `sub` của người dùng sẽ giống nhau giữa mọi ứng dụng hoặc mọi cấu hình client. Nếu cần liên kết nhiều tài khoản, phải có quy trình liên kết có xác thực và sự đồng ý phù hợp, thay vì tự động ghép chỉ vì email hoặc tên hiển thị giống nhau.

### 3.3. Subject trong access token

Không nên mặc định `sub` trong mọi access token luôn là người dùng cuối. Với luồng ủy quyền thay mặt người dùng, `sub` có thể đại diện cho người dùng hoặc chủ thể được ủy quyền. Với Client Credentials, token đại diện cho client/workload và ý nghĩa `sub` phụ thuộc profile token cùng chính sách của Authorization Server. Resource Server phải hiểu hợp đồng token của hệ thống để phân biệt quyền của người dùng và quyền của dịch vụ.

Các claim như `client_id`, `azp` hoặc claim riêng của nhà cung cấp có thể cung cấp thêm ngữ cảnh về ứng dụng đã yêu cầu token. Không suy ra danh tính người dùng chỉ từ sự hiện diện của `client_id`.

## 4. Audience (`aud`): token dành cho ai?

**Audience** xác định đối tượng nhận mà token được phát hành cho. Bên nhận phải kiểm tra token có được dành cho chính mình hay không trước khi chấp nhận. Đây là ranh giới quan trọng để ngăn token được phát hành cho một ứng dụng hoặc API bị sử dụng tại một dịch vụ khác.

Trong ID token OIDC, `aud` phải bao gồm `client_id` của RP. Trong access token, audience thường xác định Resource Server hoặc API được phép nhận token, theo profile và hợp đồng do Authorization Server công bố.

Ví dụ payload minh họa:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-8f31a2",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "exp": 1796400000
}
```

API đơn hàng phải xác nhận audience phù hợp với định danh API của nó. Một API hồ sơ nhân sự không nên chấp nhận token chỉ vì token có scope `orders.read` hoặc được ký bởi cùng Authorization Server.

### 4.1. Audience có thể là một hoặc nhiều giá trị

Trong JWT, `aud` có thể là chuỗi hoặc mảng chuỗi. Bên nhận cần áp dụng quy tắc của loại token:

```json
{
  "aud": "https://api.example.com/orders"
}
```

Hoặc:

```json
{
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/reports"
  ]
}
```

Resource Server chỉ nên chấp nhận token khi định danh của chính nó nằm trong audience theo chính sách đã định. Không nên chấp nhận mọi token có `aud` tồn tại hoặc bỏ qua kiểm tra audience vì token đã được ký bởi một OP tin cậy.

Đối với ID token có nhiều audience, RP phải áp dụng các quy tắc OIDC liên quan, bao gồm kiểm tra `azp` (authorized party) khi cần. `azp` giúp xác định client được ủy quyền là bên nhận token; nó không thay thế việc kiểm tra `aud`.

### 4.2. Audience khác scope

Audience trả lời **token được gửi đến dịch vụ nào**; scope trả lời **dịch vụ đó được phép thực hiện loại thao tác nào**. Hai điều kiện độc lập:

- Token có audience đúng nhưng scope không đủ: API nhận đúng token cho mình, nhưng phải từ chối thao tác vượt quyền.
- Token có scope tên `orders.read` nhưng audience là API khác: API đơn hàng vẫn phải từ chối vì token không dành cho nó.
- Token có issuer tin cậy và còn hạn nhưng audience sai: bên nhận phải từ chối.

Đây là lý do mỗi API cần xác định audience riêng và kiểm tra scope/permission tương ứng với từng endpoint hoặc thao tác.

## 5. Scope: token cho phép làm gì?

**Scope** biểu diễn phạm vi quyền mà client yêu cầu và Authorization Server có thể cấp. Client thường gửi tham số `scope` trong authorization request hoặc token request. Authorization Server đánh giá yêu cầu theo đăng ký client, quyền của người dùng, consent và chính sách bảo mật, sau đó cấp một tập quyền có thể bằng hoặc hẹp hơn yêu cầu ban đầu.

Ví dụ một client yêu cầu:

```text
scope=openid profile email orders.read
```

Các giá trị có ý nghĩa khác nhau:

- `openid` kích hoạt yêu cầu xác thực theo OIDC.
- `profile` yêu cầu các claim hồ sơ người dùng được OIDC định nghĩa.
- `email` yêu cầu các claim liên quan email nếu OP có và được phép cung cấp.
- `orders.read` là scope ví dụ do hệ thống API định nghĩa cho thao tác đọc đơn hàng.

Các scope OIDC chuẩn như `profile` và `email` mô tả nhóm claim người dùng có thể được tiết lộ. Scope API như `orders.read` hoặc `payments.write` là quy ước do nhà cung cấp API và Authorization Server thống nhất. Không có ý nghĩa phổ quát cho mọi scope tùy chỉnh; Resource Server phải dựa trên hợp đồng của hệ thống.

### 5.1. Scope được yêu cầu và scope được cấp

Yêu cầu scope không đồng nghĩa quyền đó chắc chắn được cấp. Authorization Server có thể:

- Cấp đầy đủ các scope được yêu cầu nếu client và người dùng đáp ứng chính sách.
- Cấp một tập scope nhỏ hơn vì người dùng chỉ đồng ý một phần hoặc chính sách giới hạn quyền.
- Từ chối yêu cầu nếu client không được đăng ký scope đó hoặc quyền không được phép.
- Yêu cầu người dùng consent trước khi cấp quyền, tùy chính sách và loại ứng dụng.

Khi token endpoint trả về trường `scope`, client cần ghi nhận tập scope thực tế được cấp. Theo OAuth 2.0, nếu scope được cấp giống scope client đã yêu cầu thì Authorization Server có thể bỏ trường `scope` khỏi token response; nếu scope được cấp khác, phản hồi phải nêu tập scope thực tế. Khi client không gửi scope, việc cấp quyền mặc định phụ thuộc chính sách của Authorization Server. Resource Server vẫn phải kiểm tra quyền thực tế từ access token hoặc cơ chế ủy quyền được định nghĩa.

Trong JWT access token, scope thường được biểu diễn bằng claim dạng chuỗi gồm các giá trị phân tách bởi dấu cách, ví dụ:

```json
{
  "scope": "orders.read orders.update"
}
```

Một số hệ thống dùng claim khác như `permissions`, `roles` hoặc cấu trúc quyền riêng. Cách biểu diễn không được mặc định giống nhau giữa các nhà cung cấp. Resource Server cần xác định chính xác nguồn quyền và cách ánh xạ theo profile token đã thỏa thuận.

### 5.2. Scope không đồng nghĩa role

Scope thường mô tả quyền mà client được phép yêu cầu hoặc token được cấp. Role thường mô tả nhóm trách nhiệm hoặc vị trí của một chủ thể trong hệ thống, chẳng hạn `billing_operator` hay `support_agent`. Một role có thể được ánh xạ thành nhiều permission; một scope có thể được cấp theo consent hoặc chính sách của người dùng.

Ví dụ:

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Role | `order_manager` | Nhóm trách nhiệm được gán cho tài khoản trong hệ thống nghiệp vụ. |
| Permission | `order:approve` | Hành động cụ thể mà chính sách cho phép. |
| Scope | `orders.read` | Quyền OAuth được cấp cho client/token để đọc tài nguyên đơn hàng theo hợp đồng API. |

API có thể cần kiểm tra cả scope lẫn quyền nghiệp vụ chi tiết. Có scope `orders.read` không nhất thiết cho phép đọc mọi đơn hàng; người dùng vẫn có thể bị giới hạn theo tenant, chủ sở hữu, trạng thái hoặc quy tắc nghiệp vụ.

### 5.3. Nguyên tắc cấp scope tối thiểu

- Chỉ yêu cầu các scope cần cho chức năng đang thực hiện.
- Tách quyền đọc và quyền ghi khi có thể, ví dụ `orders.read` và `orders.update`.
- Không yêu cầu scope quản trị chỉ để tránh xử lý trường hợp thiếu quyền.
- Dùng audience phù hợp để giới hạn token cho đúng API.
- Kiểm tra scope tại Resource Server ở mỗi thao tác được bảo vệ; không chỉ kiểm tra một lần khi đăng nhập.
- Rà soát scope và consent khi ứng dụng thay đổi chức năng hoặc không còn cần một quyền cũ.

## 6. Thời hạn token: `exp`, `iat` và `nbf`

Token cần giới hạn thời gian sử dụng để giảm tác động khi bị đánh cắp hoặc lộ. Với JWT, các claim thời gian thường gặp gồm:

| Claim | Ý nghĩa | Cách kiểm tra |
| --- | --- | --- |
| `exp` | Expiration time, thời điểm token hết hạn. | Từ chối khi thời gian hiện tại bằng hoặc sau thời điểm hết hạn, theo quy tắc và clock skew được phép. |
| `iat` | Issued at, thời điểm token được phát hành. | Kiểm tra giá trị hợp lý, ví dụ không nằm quá xa trong tương lai hoặc ngoài giới hạn chính sách. |
| `nbf` | Not before, thời điểm token bắt đầu có hiệu lực. | Từ chối token nếu chưa đến thời điểm được phép sử dụng. |

Các giá trị NumericDate trong JWT biểu diễn thời gian theo giây kể từ Unix epoch (UTC), không phải chuỗi ngày giờ định dạng tùy ý. Ví dụ `exp: 1796400000` là một mốc thời gian số; bên nhận phải dùng bộ xử lý JWT hiểu đúng định dạng này.

`iat` không phải thời điểm hết hạn. Một token được phát hành gần đây vẫn có thể hết hạn nếu `exp` đã qua hoặc token bị thu hồi theo cơ chế của hệ thống. Tương tự, token có `exp` trong tương lai nhưng `nbf` nằm trong tương lai thì chưa được phép sử dụng.

### 6.1. Clock skew

Máy phát hành và máy xác minh có thể lệch đồng hồ một khoảng nhỏ. Hệ thống thường cấu hình một khoảng dung sai (clock skew) giới hạn để tránh từ chối nhầm token do sai lệch thời gian nhỏ. Khoảng dung sai cần nhỏ, thống nhất và được giám sát; không nên kéo dài quá mức vì sẽ làm tăng thời gian token được chấp nhận ngoài mốc dự kiến.

Ví dụ, nếu API cho phép clock skew 30 giây theo chính sách, API có thể áp dụng dung sai đó khi kiểm tra `exp` hoặc `nbf`. Giá trị cụ thể cần dựa vào độ chính xác đồng hồ của hạ tầng và yêu cầu an toàn, không phải con số mặc định cho mọi hệ thống.

### 6.2. Thời hạn access token và refresh token

Access token thường có thời hạn tương đối ngắn vì được gửi đến Resource Server để truy cập tài nguyên. Refresh token có thể có vòng đời dài hơn và được gửi đến token endpoint để xin access token mới; nó không được gửi đến API thay cho access token.

Thời hạn dài hơn giúp giảm số lần đăng nhập hoặc làm mới, nhưng tăng thời gian kẻ tấn công có thể sử dụng token bị đánh cắp. Khi thiết kế cần cân bằng:

- Giá trị và độ nhạy của dữ liệu được bảo vệ.
- Mức độ tin cậy của thiết bị hoặc môi trường chạy client.
- Khả năng phát hiện và thu hồi token.
- Yêu cầu trải nghiệm người dùng và thời gian hoạt động của workload.
- Cơ chế refresh token rotation, sender constraint và xác minh lại người dùng khi cần.

Không nên xem việc access token chưa hết hạn là bằng chứng duy nhất rằng quyền truy cập vẫn được phép. Người dùng có thể bị khóa, consent có thể bị thu hồi hoặc quyền nghiệp vụ có thể thay đổi. Hệ thống cần cơ chế xử lý những thay đổi đó theo yêu cầu rủi ro, chẳng hạn access token ngắn hạn, introspection, denylist, sự kiện thu hồi hoặc kiểm tra trạng thái phiên.

## 7. Phân biệt claim trong ID token và access token

ID token và access token phục vụ hai mục đích khác nhau nên ý nghĩa của các claim phải được đọc trong đúng ngữ cảnh.

| Thuộc tính | ID token (OIDC) | Access token |
| --- | --- | --- |
| Bên nhận chính | RP/client OIDC | Resource Server/API |
| `iss` | OP phát hành danh tính | Authorization Server phát hành quyền truy cập |
| `sub` | End-User đã xác thực tại OP | Chủ thể được ủy quyền; có thể là người dùng hoặc workload tùy grant/profile |
| `aud` | Phải bao gồm `client_id` của RP | Phải xác định API/resource server được phép nhận token theo hợp đồng |
| `scope` | Không phải claim cốt lõi để RP xác nhận danh tính; có thể xuất hiện theo ngữ cảnh/claim tùy chọn | Thường biểu diễn quyền truy cập được cấp hoặc quyền theo profile token |
| `exp` | Giới hạn thời gian RP chấp nhận kết quả xác thực | Giới hạn thời gian Resource Server chấp nhận quyền truy cập |
| `nonce` | Liên kết token với yêu cầu xác thực của RP khi đã gửi nonce | Không có vai trò xác minh đăng nhập OIDC tương tự |

Ví dụ ID token payload đã giải mã để minh họa (không phải token thật):

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-8f31a2",
  "aud": "employee-portal-client",
  "exp": 1796400000,
  "iat": 1796396400,
  "nonce": "n-0S6_WzA2Mj"
}
```

RP kiểm tra `aud` có chứa `employee-portal-client`, `iss` khớp OP tin cậy, chữ ký hợp lệ, token chưa hết hạn và `nonce` trùng giao dịch đăng nhập đang chờ. Sau đó RP mới dùng `(iss, sub)` để liên kết danh tính và tạo phiên cục bộ.

Ví dụ access token payload theo một profile JWT access token (không phải mọi nhà cung cấp đều dùng đúng cấu trúc này):

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-8f31a2",
  "aud": "https://api.example.com/orders",
  "client_id": "employee-portal-client",
  "scope": "orders.read",
  "exp": 1796400000,
  "iat": 1796396400,
  "jti": "at-5e81c2"
}
```

API đơn hàng kiểm tra token theo profile đã thống nhất, xác minh issuer, chữ ký, audience của API, thời hạn và scope cần cho thao tác. API vẫn cần kiểm tra quyền trên bản ghi cụ thể, ví dụ người dùng có được phép xem đơn hàng thuộc tenant của họ hay không.

Lưu ý: payload JWT thường chỉ được mã hóa Base64URL, không được mã hóa bảo mật. Bất kỳ bên nào có token đều có thể đọc claim. Không đặt mật khẩu, secret, dữ liệu nhạy cảm hoặc thông tin không cần thiết vào token chỉ vì token được ký.

## 8. Cách bên nhận đánh giá một token

RP và Resource Server có vai trò khác nhau, nên checklist xác minh cũng khác nhau.

### 8.1. RP xác minh ID token

1. Chỉ nhận token từ giao dịch OIDC mà RP đã khởi tạo; kiểm tra `state` ở callback.
2. Xác minh chữ ký bằng khóa công khai lấy từ JWKS URI của issuer tin cậy.
3. Kiểm tra thuật toán thuộc allowlist và khóa phù hợp với thuật toán.
4. So sánh `iss` chính xác với issuer đã cấu hình.
5. Kiểm tra `aud` chứa `client_id` của RP và xử lý `azp` theo quy tắc OIDC khi áp dụng.
6. Kiểm tra `exp`, `iat`, `nonce` và các yêu cầu xác thực khác như `auth_time` nếu đã yêu cầu.
7. Dùng `(iss, sub)` để nhận diện chủ thể; chỉ tạo phiên cục bộ sau khi mọi kiểm tra cần thiết thành công.

### 8.2. Resource Server xác minh access token

1. Xác định loại access token và profile được Authorization Server công bố: JWT hay opaque.
2. Với JWT, xác minh chữ ký và thuật toán bằng khóa thuộc issuer tin cậy; với opaque token, dùng introspection hoặc cơ chế xác minh được quy định.
3. Kiểm tra `iss` và `aud` để bảo đảm token đến từ nguồn được tin cậy và dành cho API hiện tại.
4. Kiểm tra thời hạn (`exp`, và `nbf` nếu có), trạng thái token và các ràng buộc bổ sung.
5. Kiểm tra scope/permission cần thiết cho thao tác đang gọi.
6. Áp dụng phân quyền nghiệp vụ trên tài nguyên cụ thể, ví dụ quyền sở hữu, tenant, trạng thái hoặc quan hệ giữa các đối tượng.
7. Từ chối token thiếu claim bắt buộc, không xác minh được hoặc không đủ quyền; không tự hạ mức kiểm tra khi một endpoint xác minh gặp lỗi.

### 8.3. Minh họa quyết định truy cập

```mermaid
flowchart TD
    A[Nhận access token] --> B{Token đúng định dạng/profile?}
    B -- Không --> X[Từ chối]
    B -- Có --> C{Issuer và chữ ký/trạng thái hợp lệ?}
    C -- Không --> X
    C -- Có --> D{Audience dành cho API hiện tại?}
    D -- Không --> X
    D -- Có --> E{Token còn trong thời hạn?}
    E -- Không --> X
    E -- Có --> F{Scope/permission đủ cho thao tác?}
    F -- Không --> X
    F -- Có --> G{Chính sách trên tài nguyên cho phép?}
    G -- Không --> X
    G -- Có --> H[Cho phép thao tác]
```

## 9. Ví dụ thực tế: cổng nhân sự và API đơn hàng

Một doanh nghiệp có cổng nhân sự dùng OP tập trung và hai API: API hồ sơ nhân viên cùng API đơn hàng nội bộ. Cổng nhân sự đăng nhập người dùng bằng OIDC; khi cần gọi API, backend nhận access token có audience dành cho API tương ứng.

- ID token có `aud` là `employee-portal-client`, vì token này dành cho RP để xác nhận người dùng đăng nhập.
- Access token gọi API đơn hàng có `aud` là `https://api.example.com/orders` và scope `orders.read`.
- Access token gọi API hồ sơ có audience riêng và scope phù hợp như `employees.profile.read`.
- Cả hai access token có thể cùng `iss` và `sub`, nhưng audience và scope khác nhau theo tài nguyên.

Nếu cổng nhân sự gửi access token của API hồ sơ sang API đơn hàng, API đơn hàng từ chối vì audience không phù hợp. Nếu token dành cho API đơn hàng nhưng chỉ có `orders.read`, thao tác cập nhật vẫn bị từ chối. Nếu token đã hết hạn, API từ chối dù audience và scope đúng. Nếu tài khoản bị khóa sau khi token được phát hành, hệ thống cần cơ chế cập nhật trạng thái hoặc thu hồi phù hợp với yêu cầu bảo mật.

## 10. Những lỗi thường gặp

| Lỗi | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Chỉ kiểm tra chữ ký mà bỏ qua `iss` | Token do issuer khác phát hành có thể bị chấp nhận nhầm. | So sánh issuer chính xác và gắn JWKS với issuer. |
| Không kiểm tra `aud` | Token dành cho ứng dụng/API khác có thể được dùng sai nơi. | Mỗi RP/API kiểm tra audience của chính mình. |
| Dùng riêng `sub` làm khóa tài khoản toàn cục | Hai issuer có thể cấp cùng chuỗi subject cho hai người khác nhau. | Dùng cặp `(iss, sub)`; có quy trình liên kết tài khoản riêng. |
| Coi `sub` luôn là người dùng cuối | Token workload có thể đại diện cho client/dịch vụ. | Xác định ngữ nghĩa subject theo grant và profile token. |
| Coi scope yêu cầu là scope được cấp | Client có thể tin rằng mình có quyền chưa được chấp thuận. | Kiểm tra scope thực tế trong phản hồi/token và tại Resource Server. |
| Coi scope là role hoặc quyền trên mọi bản ghi | Có scope đọc không đồng nghĩa được đọc mọi tài nguyên. | Kết hợp scope với phân quyền nghiệp vụ theo đối tượng. |
| Bỏ qua `exp` hoặc cho clock skew quá lớn | Token bị đánh cắp có thể được dùng lâu hơn dự kiến. | Kiểm tra thời hạn với dung sai nhỏ và đồng bộ đồng hồ. |
| Dùng ID token gọi API | API nhận token sai mục đích và audience. | Dùng access token dành riêng cho Resource Server. |
| Tin claim vì payload JWT đọc được | Base64URL không bảo vệ tính toàn vẹn. | Xác minh chữ ký trước khi tin bất kỳ claim nào. |

## 11. Checklist thiết kế và rà soát

**Nguồn phát hành và chủ thể**

- [ ] `iss` khớp chính xác issuer đã cấu hình và tin cậy.
- [ ] JWKS/metadata được lấy từ nguồn tương ứng với issuer; không tin URL khóa tùy ý trong token.
- [ ] `sub` được hiểu theo đúng issuer và grant; định danh tài khoản dùng `(iss, sub)` khi phù hợp.
- [ ] Không dùng email hoặc tên hiển thị làm khóa liên kết tự động nếu chưa có quy trình xác minh.

**Đối tượng nhận và quyền**

- [ ] RP kiểm tra ID token có `aud` chứa `client_id` của mình.
- [ ] Resource Server kiểm tra access token có audience dành cho chính API.
- [ ] Scope yêu cầu là tối thiểu và scope/permission thực tế được cấp đã được kiểm tra.
- [ ] API kết hợp scope với phân quyền trên tài nguyên và ngữ cảnh nghiệp vụ.

**Thời hạn và loại token**

- [ ] Kiểm tra `exp` và `nbf` nếu có; kiểm tra `iat` theo chính sách.
- [ ] Clock skew nhỏ, được cấu hình nhất quán và giám sát.
- [ ] Phân biệt ID token, JWT access token và opaque access token.
- [ ] Có chính sách xử lý token/phiên khi tài khoản, consent hoặc quyền nghiệp vụ thay đổi.

Khi xem một token, hãy tự hỏi theo thứ tự: **Ai phát hành? Đại diện cho ai? Dành cho dịch vụ nào? Cho phép thao tác gì? Còn hiệu lực đến khi nào?** Chỉ khi các câu trả lời khớp với giao dịch và chính sách hiện tại, bên nhận mới nên tiếp tục xử lý yêu cầu.
