# Audience, scope hoặc role bị thiếu trong token

Ứng dụng đăng nhập thành công nhưng API trả về lỗi vì token không có audience mong đợi, thiếu scope hoặc thiếu role là một tình huống chẩn đoán phổ biến. Nguyên nhân có thể nằm ở yêu cầu cấp token, danh tính thực sự đang được đại diện, role scope mappings, client scope, protocol mapper hoặc cách API đọc claim.

Trong chương **Chẩn đoán và kiểm thử** của module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`, bài này xây dựng một quy trình lần theo đường đi của claim. Mục tiêu là sửa đúng cấu hình với quyền tối thiểu, đồng thời kiểm chứng kết quả tại ứng dụng tiêu thụ token. Nội dung áp dụng cho các nền tảng tích hợp Keycloak qua OAuth 2.0/OIDC, không phụ thuộc ngôn ngữ hoặc framework.

## 1. Xác định đúng điều đang bị thiếu

Ba khái niệm thường bị gộp thành “quyền trong token” có vai trò khác nhau:

| Thành phần | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| Audience, claim `aud` | Token được dành cho bên nhận nào? | `orders-api` |
| OAuth scope, thường ở claim `scope` | Phạm vi được biểu diễn bằng các tên scope nào? | `openid profile orders-access` |
| Role | Danh tính có vai trò nào được đưa vào token? | Client role `order-read` của `orders-api` |
| Authorized party, thường ở `azp` trong token Keycloak | Client nào liên quan đến việc nhận token? | `portal-web` |

`aud` có thể là chuỗi hoặc mảng chuỗi; không được viết bộ kiểm tra chỉ chấp nhận một dạng. JWT định nghĩa audience trong [RFC 7519, mục 4.1.3](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.3). Giá trị `scope` của OAuth là danh sách tên phân cách bằng khoảng trắng, không phải một mảng role; xem [RFC 6749, mục 3.3](https://www.rfc-editor.org/rfc/rfc6749.html#section-3.3).

Có audience đúng chưa đủ để được đọc dữ liệu. Có role đúng cũng không cho phép gửi token đến bất kỳ API nào. Trong ví dụ của bài, API yêu cầu đồng thời token hợp lệ, audience `orders-api` và client role `order-read`; tên scope `orders-access` dùng để chọn cấu hình cấp token theo thiết kế.

Trước khi sửa, viết một hợp đồng ngắn:

```text
Realm: workforce
Client nhận token: portal-web
API đích: orders-api
Danh tính: user linh
Grant: Authorization Code
Audience yêu cầu: orders-api
Role yêu cầu: client role orders-api / order-read
Client scope cần áp dụng: orders-access
```

Nếu chưa biết role là realm role hay client role, hoặc API kiểm tra claim nào, cần làm rõ hợp đồng từ cấu hình ứng dụng. Đừng thêm hàng loạt role để tìm một cấu hình tình cờ hoạt động.

## 2. Kiểm tra đúng token trước khi kiểm tra cấu hình

### 2.1. Access token khác ID token

Token response có thể chứa nhiều loại token. ID token phục vụ client xác nhận thông tin đăng nhập; access token được dùng để gọi tài nguyên được bảo vệ. Audience của ID token hướng đến client OIDC, nên không dùng audience đó làm mẫu cho access token của API. Vai trò ID token được mô tả trong [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html#IDToken).

Hãy kiểm tra trường `access_token` trong token response và token thực sự được gửi trong request đến API. Một lỗi ở frontend có thể gửi nhầm `id_token`, hoặc gửi access token cũ từ một lần đăng nhập khác.

### 2.2. Kiểm tra nguồn gốc và thời điểm

Ghi lại các dữ kiện sau bằng dữ liệu đã được che phù hợp:

- Realm và issuer của token.
- Client đã yêu cầu token, loại grant và các scope đã gửi.
- Danh tính là người dùng hay service account.
- Thời điểm cấp, thời điểm hết hạn và thời điểm cấu hình được sửa.
- Token đến API trực tiếp hay đã qua token exchange hoặc một gateway.
- Claim cần có và đường dẫn mà API đang đọc.

Một JWT đã phát hành không tự thay đổi khi bạn sửa mapper hoặc gán thêm role. Sau khi sửa, lấy token mới bằng đúng luồng cần kiểm chứng và xác nhận thời điểm cấp mới hơn thay đổi. Nếu đang thử thêm optional scope cho Authorization Code flow, hãy khởi tạo yêu cầu authorization mới có scope đó; đừng mặc định refresh token cũ sẽ mở rộng phạm vi đã được cấp.

### 2.3. Payload minh họa

Payload sau là ví dụ giả đã lược bỏ nhiều trường, không phải một token có thể sử dụng:

```json
{
  "iss": "https://login.example.com/realms/workforce",
  "azp": "portal-web",
  "aud": ["orders-api"],
  "scope": "openid profile orders-access",
  "realm_access": {
    "roles": ["employee"]
  },
  "resource_access": {
    "orders-api": {
      "roles": ["order-read"]
    }
  }
}
```

`employee` là realm role; `order-read` là client role thuộc `orders-api`. API đọc `resource_access.orders-api.roles` sẽ không tìm thấy `order-read` nếu bạn chỉ tạo một realm role có cùng tên.

Giải mã payload chỉ giúp quan sát. API vẫn phải xác minh chữ ký, issuer, audience, thời hạn và những điều kiện bảo mật khác theo hợp đồng. Không đưa token thật lên công cụ giải mã công cộng để lấy ảnh chụp phục vụ chẩn đoán.

## 3. Mô hình đường đi của role và claim

Với các role mapper thông thường, có thể dùng mô hình sau để định vị nơi dữ liệu bị loại:

```mermaid
flowchart TD
    A[Role hiệu lực của danh tính] --> C[Role được phép dùng cho token]
    B[Role scope mappings hiệu lực của client] --> C
    D[Default và optional client scopes áp dụng] --> B
    D --> E[Protocol mappers hiệu lực]
    C --> E
    E --> F[Access token được phát hành]
    F --> G[API xác minh và đọc đúng claim]
```

Hãy tách bốn lớp:

1. **Danh tính có role:** gán trực tiếp, kế thừa qua group hoặc composite.
2. **Client được phép đưa role đó vào token:** thông qua role scope mappings hiệu lực.
3. **Mapper xuất role:** đặt đúng claim và đúng loại đầu ra.
4. **API hiểu claim:** đọc đúng client ID, tên role và cấu trúc dữ liệu.

Một role có ở lớp đầu không chứng minh nó sẽ xuất hiện ở lớp cuối. Ngược lại, một mapper gán role cố định có thể tạo kết quả khác mô hình gán role cho danh tính; khi chẩn đoán cần kiểm kê cả mapper tùy chỉnh hoặc mapper cố định.

## 4. Nhánh chẩn đoán role bị thiếu

### 4.1. Danh tính có đúng role hiệu lực không?

Trong realm đúng, chọn đúng user và xem role mappings, gồm các role được kế thừa. Kiểm tra:

| Điểm kiểm tra | Sai lệch thường gặp |
| --- | --- |
| Realm role hay client role | Tạo `order-read` ở realm nhưng API yêu cầu role của `orders-api` |
| Client ID | Nhìn Display Name hoặc UUID nội bộ thay vì client ID dùng trong claim |
| Group | User chưa ở group có role hoặc đã rời group |
| Composite | Role cha không thực sự chứa role con cần dùng |
| Nguồn liên kết | Mapping từ nguồn ngoài chưa tạo role mong đợi trong Keycloak |
| Danh tính | Đang xem quyền của user trong khi token đại diện service account |

Đừng chỉ nhìn tên role. Hai client có thể có hai role cùng tên nhưng khác ý nghĩa. Hãy ghi role dưới dạng cặp `(client ID, role name)` hoặc ghi rõ đó là realm role.

### 4.2. Role scope mappings có cho phép role đó không?

Role scope mappings giới hạn những role của danh tính được đưa vào token cho một client. Khi cần kiểm tra `portal-web` gọi `orders-api`, hãy kiểm tra phạm vi của **client nhận token `portal-web`**, không chỉ cấu hình của API đích.

Trong Admin Console, mở client, vào **Client scopes**, chọn dedicated scope của client rồi xem phần **Scope**. Đồng thời kiểm tra role scope mappings kế thừa từ các client scope được áp dụng. Dedicated scope là cách Console trình bày cấu hình gắn riêng với client; không cần tìm một client scope dùng chung có cùng tên trong danh sách realm.

Ví dụ:

```text
Role hiệu lực của linh:
  employee
  orders-api / order-read
  billing-api / invoice-read

Phạm vi role được phép của portal-web:
  employee
  orders-api / order-read

Kết quả role đủ điều kiện theo mô hình giao:
  employee
  orders-api / order-read
```

Thiếu `billing-api / invoice-read` trong token này có thể là kết quả đúng của giới hạn quyền. Không coi việc loại role ngoài nhu cầu là lỗi.

Không bật `Full Scope Allowed` để né việc xác định role cần thiết. Tài liệu 26.8.1 đã đánh dấu tùy chọn này là deprecated; với client ứng dụng, hãy dùng role scope mappings rõ ràng theo nhu cầu. Xem [Role scope mappings và token role mappings](https://www.keycloak.org/docs/26.8.1/server_admin/#_role_scope_mappings).

### 4.3. Mapper có xuất role vào đúng đầu ra không?

Kiểm tra các mapper hiệu lực của client, gồm mapper riêng và mapper trong client scope được áp dụng. Những điểm cần đối chiếu:

- Mapper realm role hay client role có phù hợp với loại role không?
- Tên claim có còn là cấu trúc API mong đợi không?
- Mapper có được áp dụng cho access token không?
- Có chuyển role sang một claim tùy chỉnh hoặc thêm tiền tố tên role không?
- Có dùng lightweight access token và tùy chọn đầu ra tương ứng không?

Trong cấu hình Keycloak thông thường, realm roles nằm trong `realm_access.roles`, còn client roles nằm trong `resource_access.<client-id>.roles`. Nếu mapper đã được chỉnh để xuất thành `permissions`, API phải có hợp đồng đọc tương ứng; nó sẽ không tự tìm mọi claim có vẻ giống quyền.

Nếu realm đã bị tùy biến, kiểm tra client scope built-in `roles` còn được liên kết và các mapper bên trong còn đúng hay không. Tên scope tồn tại ở cấp realm chưa chứng minh client hiện tại đã sử dụng nó.

## 5. Nhánh chẩn đoán scope bị thiếu

### 5.1. Phân biệt client scope và role scope mapping

Client scope là một cấu hình có thể chứa protocol mappers và role scope mappings rồi được liên kết với client. Role scope mapping là bộ lọc role, không phải một tên mà ứng dụng tự động nhận trong chuỗi `scope`.

Tạo role `order-read` không tự tạo OAuth scope `order-read`. Tương tự, gửi `scope=orders-access` không tự cấp client role `order-read` cho user. Quan hệ giữa tên scope và quyền nghiệp vụ phải được thiết kế rõ ràng.

### 5.2. Client scope đã được liên kết và được yêu cầu chưa?

Kiểm tra client scope `orders-access` trên client `portal-web`:

| Trạng thái liên kết | Kết quả cần hiểu |
| --- | --- |
| Default | Được áp dụng khi cấp token theo cấu hình liên quan, không cần yêu cầu như optional scope |
| Optional | Chỉ được áp dụng khi request yêu cầu tên scope đó và các điều kiện khác cho phép |
| Không liên kết | Tạo scope ở realm chưa làm nó trở thành scope của client |

Với Authorization Code flow, kiểm tra request thực tế tới authorization endpoint. Những trường liên quan có thể là:

```text
client_id=portal-web
response_type=code
scope=openid profile orders-access
```

Đây chỉ là các trường cần quan sát, không phải yêu cầu authorization hoàn chỉnh. Luồng thực tế vẫn cần redirect URI, state, PKCE và các tham số khác theo loại client và chính sách triển khai.

Nếu cấu hình frontend khai báo một chuỗi scope nhưng request trên mạng không có `orders-access`, nguyên nhân đang nằm trước bước cấp token. Kiểm tra cấu hình của thư viện, môi trường triển khai và nơi ứng dụng ghi đè tham số đăng nhập.

### 5.3. User có được phép dùng client scope không?

Một client scope có role scope mappings có thể chỉ áp dụng cho những danh tính giao với tập role đó. Vì vậy, cùng một request scope nhưng user A nhận được còn user B không nhận được có thể đến từ quyền dùng client scope.

Đối chiếu role mappings của client scope với role hiệu lực của đúng danh tính. Nếu danh tính không được phép dùng scope, mapper trong scope đó cũng không được áp dụng. Đây là lý do một optional scope có thể thiếu đồng thời cả tên scope, role và audience liên quan. Xem [Client scopes và quyền sử dụng client scope](https://www.keycloak.org/docs/26.8.1/server_admin/#_client_scopes).

### 5.4. Scope được áp dụng nhưng tên không được xuất?

Kiểm tra tùy chọn **Include in token scope**. Khi tắt, tên client scope có thể không xuất hiện trong chuỗi `scope` dù các mapper của nó đã được áp dụng. Một số scope built-in có chủ ý dùng cách này.

Vì vậy, cần phân biệt:

- **Thiếu tên scope:** có thể chỉ do cách biểu diễn.
- **Thiếu claim do mapper của scope tạo:** cần kiểm tra scope thực sự được áp dụng và mapper.
- **API bắt buộc tên scope:** cần hợp đồng cho phép tên đó xuất hiện và kiểm tra exact match trong danh sách scope.

Đừng thay đổi Include in token scope chỉ vì thấy token ngắn hơn mong đợi nếu API không yêu cầu tên đó. Ngược lại, nếu API dùng `orders-access` làm điều kiện phân quyền, việc các role mapper vẫn chạy không thay thế được kiểm tra scope theo hợp đồng.

Một thay đổi ở **Realm default client scopes** cũng không nên được hiểu là đã sửa mọi client cũ. Kiểm tra liên kết trên client cụ thể đang phát hành token.

## 6. Nhánh chẩn đoán audience bị thiếu

### 6.1. Không suy ra audience từ `azp`

Trong ví dụ, `portal-web` là client nhận token còn `orders-api` là API đích. Token có `azp=portal-web` chưa chứng minh token dành cho `orders-api`. Cũng không nên đổi API sang chấp nhận `portal-web` chỉ để vượt qua lỗi audience.

Audience của access token cần phản ánh bên nhận theo thiết kế. Nếu API yêu cầu `orders-api`, hãy xác định cơ chế Keycloak nào phải đưa giá trị đó vào `aud`.

### 6.2. Cơ chế Audience Resolve

Audience Resolve dựa vào client roles có thể áp dụng cho token để xác định client audience. Nếu user chỉ có một realm role `employee`, không nên chờ mapper suy ra API đích `orders-api` từ tên realm role đó.

Khi kỳ vọng audience được giải quyết từ client role, kiểm tra theo chuỗi:

```text
Danh tính có orders-api / order-read?
  -> role đó có thuộc phạm vi được phép của token?
  -> client scope chứa Audience Resolve có được áp dụng?
  -> mapper có xuất vào loại token đang dùng?
```

Không sửa audience trước khi hiểu vì sao client role cũng đang thiếu. Hai triệu chứng có thể cùng xuất phát từ một optional client scope chưa được áp dụng.

### 6.3. Cơ chế audience tường minh

Nếu thiết kế không dựa trên client role để xác định audience, có thể dùng mapper **Audience** trong client hoặc client scope phù hợp. Đối chiếu:

- **Included Client Audience:** client ID được tham chiếu trong Keycloak.
- **Included Custom Audience:** chuỗi audience theo hợp đồng riêng.
- Loại đầu ra được bật, đặc biệt access token hoặc lightweight access token.
- Client scope chứa mapper được gắn default hay optional.

Thêm audience tường minh không gán role cho danh tính và không tự cấp quyền đọc API. Nó chỉ thay đổi bên nhận được biểu diễn trong token theo cấu hình mapper.

Ở tài liệu 26.8.1, client đã bị disable hoặc bị xóa không được thêm vào audience qua tham chiếu client tương ứng; role của client đó cũng bị loại khỏi token. Nếu cả role lẫn audience của một API đột nhiên biến mất, hãy kiểm tra trạng thái client đích thay vì tạo custom audience để che vấn đề cấu hình. Xem [Audience support](https://www.keycloak.org/docs/26.8.1/server_admin/#_audience).

### 6.4. Tham số request không phải giải pháp chung

Đừng mặc định thêm `audience=orders-api` vào mọi yêu cầu authorization sẽ sửa claim `aud`. Hỗ trợ tham số phụ thuộc loại grant và phiên bản. Trong màn hình Evaluate của tài liệu 26.8.1, tham số audience dành cho mô phỏng token exchange; với grant khác nên để trống để tránh mô phỏng sai tình huống.

## 7. Service account: kiểm tra danh tính và phạm vi riêng

Với `grant_type=client_credentials`, token đại diện service account của client, không đại diện user đang mở Admin Console hoặc user vừa được bạn gán role để thử.

Hãy kiểm tra cả hai phía:

1. **Service account roles:** service account thực sự được gán role nào?
2. **Role scope mappings của client:** client được phép đưa những role nào vào token, kể cả cấu hình kế thừa từ client scopes?

Ví dụ, batch client `order-exporter` cần đọc đơn hàng:

```text
Client nhận token: order-exporter
Grant: client_credentials
Service account role cần có: orders-api / order-read
Role scope mapping cần cho phép: orders-api / order-read
Audience cần có: orders-api
```

Gán role cho user `linh` không thay đổi service account này. Gán role cho service account nhưng không đưa nó vào phạm vi token của `order-exporter` cũng chưa đủ.

Khi sửa service account, ưu tiên role nghiệp vụ cần thiết. Không gán `realm-admin` hoặc những quyền quản trị không liên quan chỉ để token bắt đầu có một tập role nào đó.

## 8. Lightweight token, introspection và token exchange

### 8.1. Claim không xuất trong JWT có thể là lựa chọn thiết kế

Nếu client dùng lightweight access token, kiểm tra tùy chọn mapper dành cho đầu ra lightweight và introspection. Một claim có thể được giữ ở kết quả introspection thay vì nằm trực tiếp trong JWT. Cần thống nhất API sẽ phân quyền từ dữ liệu nào.

Đừng bật mọi claim vào lightweight token để làm nó giống token cũ. Chỉ xuất dữ liệu mà API thực sự cần theo mô hình xác minh được chọn. Với token opaque hoặc token được mã hóa, việc không đọc được payload bằng công cụ JWT thông thường cũng chưa chứng minh claim bị mất.

Introspection là một endpoint riêng, cần xác thực client phù hợp; không đưa client secret vào ứng dụng công khai để gọi nó. Xem [các endpoint OIDC của Keycloak](https://www.keycloak.org/securing-apps/oidc-layers#_endpoints).

### 8.2. Token sau exchange là một đầu ra khác

Nếu gateway nhận token A rồi exchange thành token B, hãy kiểm tra B được gửi tới API. Ghi lại requester client, subject token, scope và audience trong yêu cầu exchange cùng các policy liên quan.

Token sau exchange có thể được thiết kế với phạm vi và audience hẹp hơn. Không dùng việc input có một role hoặc scope làm bằng chứng output phải giữ nguyên nó. Cần chẩn đoán theo cấu hình và quyền của đúng luồng exchange; xem [hướng dẫn token exchange](https://www.keycloak.org/securing-apps/token-exchange).

## 9. Dùng Evaluate để thu hẹp nguyên nhân

Trong Admin Console, mở **Clients → client nhận token → Client scopes → Evaluate**. Chọn đúng user, đúng optional scopes và đúng tình huống grant được hỗ trợ để xem effective mappers, effective role scope mappings và token mẫu.

Kết quả có thể dẫn đến ba nhánh:

| Kết quả | Hướng điều tra tiếp |
| --- | --- |
| Evaluate cũng thiếu claim | Kiểm tra assignment, scope mappings, liên kết scope và mapper |
| Evaluate đúng, token thật sai | So request thật, user/service account, client, grant, thời điểm cấp và cấu hình môi trường |
| Token thật đúng, API vẫn từ chối | Kiểm tra token thực sự tới API, xác minh audience/issuer và cách đọc quyền |

Evaluate là công cụ mô phỏng, không thay thế việc nhận token thật và gọi API. Đặc biệt, một bản mô phỏng của user bình thường không chứng minh client credentials của service account có cùng kết quả.

Nếu phải thu thập token để so sánh, chỉ lưu những claim cần thiết vào hồ sơ sự cố. Không cần đính kèm toàn bộ bearer token còn hiệu lực.

## 10. Kiểm tra cách ứng dụng đọc claim

Đoạn JavaScript sau dùng môi trường Node.js để tóm tắt một JWT ba phần đã được lấy qua kênh chẩn đoán được kiểm soát. Hàm chỉ giải mã payload, không xác minh chữ ký hay tính hợp lệ của token:

```javascript
function summarizeToken(jwt, apiClientId) {
  const parts = jwt.split('.');
  if (parts.length !== 3) {
    throw new Error('Ví dụ này chỉ hỗ trợ JWT ba phần');
  }

  const claims = JSON.parse(
    Buffer.from(parts[1], 'base64url').toString('utf8')
  );

  const audiences = Array.isArray(claims.aud)
    ? claims.aud
    : typeof claims.aud === 'string' ? [claims.aud] : [];

  const scopes = typeof claims.scope === 'string'
    ? claims.scope.trim().split(/\s+/).filter(Boolean)
    : [];

  return {
    issuer: claims.iss,
    authorizedParty: claims.azp,
    issuedAt: claims.iat,
    expiresAt: claims.exp,
    audiences,
    scopes,
    realmRoles: claims.realm_access?.roles ?? [],
    apiRoles: claims.resource_access?.[apiClientId]?.roles ?? []
  };
}
```

Trong code phân quyền thực tế, sử dụng claim từ bộ xác minh token đã hoàn tất. Các lỗi parser cần kiểm tra gồm:

- So `aud` như một chuỗi trong khi token trả về mảng.
- Tìm role ở `realm_access` dù đó là client role trong `resource_access`.
- Dùng Display Name thay client ID làm key.
- Tự thêm tiền tố hoặc đổi chữ hoa/thường của role mà cấu hình token không làm như vậy.
- Dùng tìm kiếm chuỗi con cho scope; ví dụ `orders` vô tình khớp `orders-admin`.
- Đọc ID token hoặc token lưu trong phiên ứng dụng thay vì bearer token của request hiện tại.

Tên role và tên scope phải được so chính xác theo hợp đồng. Claim đúng cấu trúc nhưng thuộc user hoặc tenant khác vẫn không phải quyền cho tài nguyên đang được truy cập.

## 11. Ca chẩn đoán hoàn chỉnh: thiếu đồng thời role và audience

Triệu chứng:

```text
linh đã được gán orders-api / order-read.
Token của portal-web không có resource_access.orders-api.
aud không có orders-api.
scope chỉ có openid profile email.
```

Giả sử `orders-access` là optional client scope, chứa role scope mapping cho `orders-api / order-read`, còn mapper role và audience cần thiết đã được cấu hình phù hợp. Cách xử lý có trình tự:

1. Kiểm tra token đang xem là access token mới của `portal-web` trong realm `workforce`.
2. Xác nhận `linh` có client role đúng, gồm role hiệu lực từ group/composite nếu liên quan.
3. Xác nhận `orders-access` đã được liên kết Optional với `portal-web`.
4. Mở Evaluate, chọn `linh` và thêm optional scope `orders-access`.
5. Nếu mô phỏng có role và audience, đối chiếu request authorization thật.
6. Nếu request thiếu scope, sửa cấu hình yêu cầu scope của ứng dụng rồi chạy lại Authorization Code flow.
7. Nhận access token mới, kiểm tra role/audience và gọi API.
8. Lặp lại với user không có `order-read` để bảo đảm người đó không được cấp quyền ngoài ý muốn.

Trong tình huống này, thêm hardcoded audience có thể chỉ sửa một nửa triệu chứng. Bật Full Scope Allowed có thể làm token rộng hơn nhu cầu. Chẩn đoán theo đường đi của claim giúp tránh hai thay đổi đó khi nguyên nhân nằm ở request thiếu optional scope.

## 12. Tiêu chí xác nhận đã sửa đúng

Một bản sửa cần đạt cả ba lớp bằng chứng:

| Lớp | Điều cần xác nhận |
| --- | --- |
| Cấu hình | Role, client scope, scope mapping và mapper phù hợp hợp đồng |
| Token mới | Đúng issuer, danh tính, client, thời điểm cấp và claim cần thiết |
| API | Cho phép trường hợp hợp lệ, từ chối token sai audience hoặc thiếu quyền |

Thực hiện thêm các ca từ chối có liên quan: user không có role, client không được dùng scope, token của API khác và người dùng thuộc tenant khác. Mã HTTP là một tín hiệu; kết luận phải dựa trên lý do từ chối và kết quả nghiệp vụ, vì cách dùng 401/403 có thể khác giữa ứng dụng.

Ghi nguyên nhân ở mức cụ thể, chẳng hạn “ứng dụng không gửi optional scope `orders-access` trong authorization request”, thay vì “Keycloak lỗi role”. Một báo cáo hữu ích cần chỉ ra cấu hình hoặc request đã sửa, claim thay đổi trên token mới và bằng chứng không mở rộng quyền cho đối tượng ngoài dự kiến.

Khi gặp token thiếu claim, hãy lần theo danh tính, phạm vi được phép, mapper, loại token và bên tiêu thụ. Việc đăng nhập thành công là điểm bắt đầu của kiểm tra; kết quả cần đạt là API nhận đúng token và áp dụng đúng quyền cho đúng tài nguyên.
