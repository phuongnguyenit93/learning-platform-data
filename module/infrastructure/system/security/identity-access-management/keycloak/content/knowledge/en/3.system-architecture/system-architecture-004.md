# Luồng API nhận token và xác minh tại tài nguyên

Trong hệ thống dùng Keycloak, ứng dụng lấy access token từ máy chủ cấp quyền, sau đó gửi token đến API đang giữ tài nguyên. API xác minh token và áp dụng chính sách truy cập trước khi xử lý yêu cầu. Hai giai đoạn này có vai trò khác nhau: Keycloak quyết định có cấp token hay không; API quyết định token đó có cho phép thực hiện thao tác cụ thể lên tài nguyên cụ thể hay không.

Bài học trình bày luồng dùng OAuth 2.0 và OpenID Connect theo góc nhìn độc lập ngôn ngữ lập trình. Các nguyên tắc áp dụng cho ứng dụng web, ứng dụng di động, API gateway, dịch vụ nội bộ và hệ thống nhiều tenant.

## 1. Các vai trò trong một yêu cầu API

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| Người dùng | Cho phép ứng dụng thực hiện hoạt động trong ngữ cảnh của mình | Nhân viên xem hóa đơn |
| Client | Khởi tạo luồng lấy token và gọi API | Cổng nhân viên, ứng dụng di động, tiến trình nền |
| Keycloak | Xác thực chủ thể và client theo luồng, áp dụng chính sách rồi cấp token | Realm `workforce` |
| Resource server | Cung cấp API, xác minh token và thực thi phân quyền | Dịch vụ hóa đơn |
| Nguồn dữ liệu nghiệp vụ | Giữ thông tin cần thiết để quyết định truy cập tài nguyên | Chủ sở hữu hóa đơn, tenant, trạng thái hồ sơ |

Client của Keycloak là một mô hình cấu hình giao thức và quyền truy cập, không nhất thiết đồng nghĩa với một tiến trình. Một hệ thống có thể đăng ký riêng client cho giao diện web, ứng dụng di động và tiến trình tích hợp.

### 1.1. Access token, ID token và refresh token

- **Access token** được trình cho resource server để truy cập API trong phạm vi được cho phép.
- **ID token** cung cấp cho client thông tin về việc xác thực người dùng trong OpenID Connect. Không dùng ID token thay access token để gọi API.
- **Refresh token** được gửi đến token endpoint để xin access token mới theo chính sách phiên và client. Không gửi refresh token đến API nghiệp vụ.

Một token có chữ ký đúng chưa chắc là loại token API cần. Ví dụ, ID token có thể được Keycloak ký hợp lệ nhưng audience của nó dành cho client đăng nhập, không phải API hóa đơn. Resource server phải xác minh cả mục đích và ràng buộc của token.

## 2. Chọn luồng lấy token theo chủ thể

### 2.1. Có người dùng: Authorization Code Flow

Ứng dụng chuyển người dùng đến Keycloak để đăng nhập. Sau khi xác thực thành công, Keycloak gửi authorization code về redirect URI đã đăng ký. Client đổi code lấy token ở token endpoint.

PKCE gắn việc đổi code với client đã khởi tạo yêu cầu bằng cặp `code_verifier` và `code_challenge`. Client công khai như ứng dụng di động hoặc ứng dụng chạy trong trình duyệt không thể giữ một client secret lâu dài như bí mật. Các loại client này cần dùng cơ chế phù hợp như Authorization Code Flow với PKCE.

Một backend có khả năng giữ bí mật có thể xác thực client tại token endpoint theo phương thức được cấu hình, đồng thời dùng PKCE khi thiết kế luồng yêu cầu. `state`, `nonce` khi áp dụng OIDC và kiểm tra redirect URI vẫn có vai trò riêng; PKCE không thay thế mọi kiểm tra của luồng đăng nhập.

```mermaid
sequenceDiagram
    participant U as Người dùng / Trình duyệt
    participant C as Client ứng dụng
    participant K as Keycloak
    participant R as API tài nguyên
    U->>C: Mở chức năng cần đăng nhập
    C-->>U: Chuyển hướng đến authorization endpoint
    U->>K: Đăng nhập, thực hiện MFA nếu được yêu cầu
    K-->>U: Chuyển hướng về redirect URI kèm code
    U->>C: Gửi authorization code về client
    C->>K: Đổi code, gửi code_verifier và xác thực client nếu cần
    K-->>C: Access token và các token phù hợp với luồng
    C->>R: Authorization: Bearer access_token
    R->>R: Xác minh token và quyền trên tài nguyên
    R-->>C: Dữ liệu hoặc lỗi truy cập
```

Trong ứng dụng chạy hoàn toàn trên trình duyệt, chính mã phía trình duyệt có thể thực hiện token request nếu kiến trúc lựa chọn như vậy. Với mô hình backend phục vụ giao diện, backend có thể giữ token và sử dụng cookie phiên được bảo vệ cho giao tiếp với trình duyệt. Hai mô hình có cách quản lý token và bề mặt tấn công khác nhau, nhưng API phía sau vẫn cần xác minh bằng chứng được chuyển tới nó.

### 2.2. Không có người dùng: Client Credentials

Một tiến trình nền có thể lấy token bằng Client Credentials khi nó hoạt động bằng danh tính dịch vụ của chính mình. Trong Keycloak, luồng này thường gắn với service account của client đã được cấu hình phù hợp.

```mermaid
sequenceDiagram
    participant J as Tiến trình đối soát
    participant K as Keycloak
    participant R as API hóa đơn
    J->>K: Client Credentials + xác thực client
    K-->>J: Access token của danh tính dịch vụ
    J->>R: Bearer access token
    R->>R: Xác minh token và quyền dịch vụ
    R-->>J: Kết quả được phép
```

Token này không đại diện cho một nhân viên đang đăng nhập. Nếu API cần xác định người dùng đã ra lệnh thực hiện thao tác, không được tự gắn một `user_id` vào header rồi coi đó là danh tính đã được Keycloak xác nhận.

Mỗi dịch vụ nên có danh tính và quyền phù hợp. Dùng chung một client có quyền quản trị rộng cho mọi tích hợp khiến việc giới hạn quyền, thu hồi và truy vết trở nên khó khăn.

### 2.3. Không thu mật khẩu người dùng chỉ để gọi API

Không thiết kế ứng dụng thu mật khẩu Keycloak của người dùng rồi chuyển đến token endpoint như cách mặc định để lấy token. Cách làm này tăng số nơi tiếp xúc với mật khẩu và không thích hợp với nhiều cơ chế MFA hoặc liên kết danh tính. Dùng luồng chuyển hướng đăng nhập để Keycloak thực hiện trách nhiệm xác thực.

## 3. Hợp đồng token giữa Keycloak và API

Trước khi viết bộ xác minh, cần thống nhất một hợp đồng tối thiểu:

```text
Issuer được tin cậy: https://id.example.com/realms/workforce
Audience của API: invoices-api
Quyền đọc dự kiến: scope invoices:read hoặc role đã định nghĩa
Chính sách tenant: kiểm tra thành viên và tenant của tài nguyên
Thuật toán chữ ký: danh sách cho phép theo cấu hình triển khai
Độ lệch đồng hồ: nhỏ, có giới hạn và được giám sát
```

Tên scope và audience ở đây là ví dụ thiết kế. Keycloak không tự tạo đúng các giá trị này chỉ vì có API mang tên tương tự. Cần cấu hình client, client scope, protocol mapper và audience theo mô hình đã chọn, sau đó kiểm tra token thực tế.

Một payload minh họa có thể chứa:

```json
{
  "iss": "https://id.example.com/realms/workforce",
  "sub": "8e25b650-7b29-4c4d-a8fb-e0f67bb69c21",
  "aud": ["invoices-api"],
  "azp": "employee-portal",
  "exp": 1922353800,
  "iat": 1922353500,
  "scope": "openid invoices:read",
  "resource_access": {
    "invoices-api": {
      "roles": ["invoice-reader"]
    }
  }
}
```

Đây chỉ là payload minh họa, không phải token có chữ ký và không phải mẫu khẳng định mọi Keycloak token đều chứa các claim này. Cấu trúc claim phụ thuộc protocol mapper, client scope và cấu hình realm.

Phân biệt các trường quan trọng:

- `iss` xác định bên phát hành token.
- `sub` định danh chủ thể trong ngữ cảnh issuer; không mặc định là tên đăng nhập hay email.
- `aud` xác định bên nhận dự kiến của token và có thể là một chuỗi hoặc một mảng.
- `azp` có thể cho biết client được ủy quyền liên quan đến token trong mô hình sử dụng. Không dùng nó thay cho kiểm tra audience của API.
- `exp` là thời điểm hết hạn, tính theo NumericDate của JWT.
- `scope` thường biểu diễn các phạm vi được cấp, nhưng cách ánh xạ chúng thành quyền API phải được định nghĩa.
- Role trong các claim như `realm_access` hoặc `resource_access` chỉ tồn tại theo cấu hình tương ứng; API cần đọc đúng vị trí và đúng client.

Hai realm có thể dùng cùng một giá trị `sub`. Với hệ thống chấp nhận nhiều issuer, cặp `(iss, sub)` thường là cơ sở định danh rõ ràng hơn việc chỉ dùng `sub`.

## 4. Client gửi access token đến API

Cách gửi bearer token thông thường là header HTTP:

```http
GET /invoices/INV-1042 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

Bearer token cho phép bên đang giữ token sử dụng nó trong các điều kiện token cho phép. Vì vậy, cần bảo vệ token khỏi bị đọc trộm và phát tán ngoài phạm vi:

- Dùng HTTPS trên các chặng truyền cần bảo vệ.
- Tránh đưa token vào URL, vì URL dễ xuất hiện trong log, lịch sử và hệ thống phân tích.
- Không ghi nguyên token vào log hoặc thông báo lỗi.
- Không gửi token đến một dịch vụ chỉ vì dịch vụ đó có URL nội bộ; phải xét audience và quyền cần thiết.
- Giới hạn nơi lưu token và quyền truy cập theo kiến trúc client.

CORS kiểm soát một số hành vi gọi chéo origin của trình duyệt. CORS không thay thế xác minh token và không ngăn một client ngoài trình duyệt gọi API.

## 5. Resource server xác minh JWT tại chỗ

Nếu access token là JWT có chữ ký và hệ thống chọn xác minh cục bộ, API cần một thư viện xác minh được duy trì cùng cấu hình tin cậy rõ ràng. Giải mã Base64URL để đọc JSON không phải xác minh chữ ký.

### 5.1. Chuỗi kiểm tra cần có

Một bộ xác minh phải thực hiện các kiểm tra phù hợp với hợp đồng token:

1. Đọc bearer token đúng định dạng, đặt giới hạn kích thước và từ chối đầu vào không hợp lệ.
2. Chọn cấu hình issuer từ danh sách tin cậy được cấu hình sẵn.
3. Chỉ cho phép thuật toán chữ ký đã chấp thuận; không chấp nhận thuật toán tùy ý chỉ vì header của token yêu cầu.
4. Chọn khóa xác minh từ tập khóa tin cậy tương ứng và xác minh chữ ký.
5. Kiểm tra issuer khớp chính xác với issuer được phép.
6. Kiểm tra audience có chứa định danh API đang nhận yêu cầu.
7. Kiểm tra `exp`, `nbf` nếu có và các yêu cầu thời gian khác của chính sách, với độ lệch đồng hồ có giới hạn.
8. Kiểm tra loại token và các claim bắt buộc theo hợp đồng triển khai.
9. Chỉ sau khi xác minh thành công mới sử dụng claim làm đầu vào cho quyết định truy cập.

Trình tự thực hiện bên trong thư viện có thể khác, nhưng kết quả chấp nhận phải thỏa đầy đủ các điều kiện. Dữ liệu đọc được từ token trước khi xác minh vẫn là dữ liệu không tin cậy.

```text
authorize(request, resource):
    token = extractBearerToken(request)
    verified = verifier.verify(token, configuredTrust)
    required = permissionFor(request.method, request.route)

    requirePermission(verified, required)
    requireTenantMembership(verified.subject, resource.tenant)
    requireResourcePolicy(verified.subject, resource)

    return allow
```

Đây là giả mã để thể hiện ranh giới trách nhiệm. Một thư viện chỉ cung cấp hàm `decode()` không đáp ứng vai trò của `verifier.verify()`.

### 5.2. Discovery và JWKS

Với một realm OIDC, metadata discovery có thể được công bố tại đường dẫn dạng:

```text
https://id.example.com/realms/workforce/.well-known/openid-configuration
```

Metadata cho biết issuer và các endpoint, trong đó có `jwks_uri`. JWKS chứa các khóa công khai để xác minh chữ ký phù hợp. Khóa riêng dùng để ký token phải được giữ trong phạm vi hạ tầng cấp token.

API nên lấy metadata từ issuer đã được cấu hình tin cậy. Không xây dựng một URL từ `iss`, `jku` hoặc `x5u` tùy ý trong token rồi truy cập URL đó. Cách làm này có thể khiến API tin khóa của kẻ tấn công hoặc gửi yêu cầu đến đích ngoài dự kiến.

Nếu hỗ trợ nhiều realm, dùng bảng ánh xạ issuer được cho phép sang cấu hình xác minh. Không biến sự hỗ trợ đa tenant thành việc chấp nhận mọi issuer có cấu trúc URL giống Keycloak.

### 5.3. Cache khóa và xoay vòng khóa

API thường cache JWKS để không gọi Keycloak ở mỗi yêu cầu. Khi nhận một `kid` chưa biết, bộ xác minh có thể làm mới tập khóa theo cơ chế có giới hạn.

Các yêu cầu vận hành gồm:

- Lưu cache riêng theo issuer để tránh nhầm khóa giữa các realm.
- Giới hạn tần suất tải lại khi gặp nhiều `kid` không hợp lệ.
- Có timeout và cơ chế xử lý lỗi tải khóa rõ ràng.
- Không bỏ qua chữ ký khi không lấy được khóa.
- Phối hợp việc xoay khóa với thời hạn của token đã cấp và thời gian cache khóa tại các API.

Nếu khóa cần thiết đã có trong cache và vẫn được chính sách cho phép dùng, API có thể tiếp tục xác minh token hợp lệ khi Keycloak tạm thời không truy cập được. Nếu xuất hiện khóa mới mà API chưa tải được, những token tương ứng có thể bị từ chối. Khả năng hoạt động khi mất kết nối không đồng nghĩa API được chấp nhận token không xác minh được.

## 6. Xác minh bằng introspection

Introspection là cách resource server hỏi máy chủ cấp quyền về trạng thái token. Với Keycloak, endpoint của realm thường có dạng:

```text
https://id.example.com/realms/workforce/protocol/openid-connect/token/introspect
```

Resource server xác thực với endpoint bằng phương thức client được cấu hình và được phép sử dụng. Credential này phải được bảo vệ như một bí mật của dịch vụ.

Một trao đổi khái quát:

```http
POST /realms/workforce/protocol/openid-connect/token/introspect HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: <phương thức xác thực client đã cấu hình>

token=<access-token-duoc-url-encode>
```

Phản hồi có thể chứa `active` cùng các thuộc tính token được server trả về. API chỉ chấp nhận khi phản hồi hợp lệ từ endpoint tin cậy, token hoạt động và các ràng buộc cần thiết của API đều thỏa mãn.

`active: true` không tự chứng minh người dùng được đọc mọi tài nguyên. API vẫn cần kiểm tra token dành cho tài nguyên của mình, thời gian và quyền liên quan theo hợp đồng. Nếu phản hồi không cung cấp đủ thông tin cần cho chính sách, không được tự suy diễn thông tin còn thiếu.

### 6.1. So sánh hai cách xác minh

| Tiêu chí | JWT xác minh cục bộ | Introspection |
| --- | --- | --- |
| Đường xử lý chính | API kiểm tra chữ ký và claim | API gọi endpoint tin cậy để kiểm tra token |
| Độ trễ | Thường thấp, không cần gọi từ xa mỗi lần | Phụ thuộc mạng và thời gian đáp ứng endpoint |
| Phụ thuộc Keycloak khi phục vụ | Cần để lấy hoặc làm mới khóa, tùy trạng thái cache | Trực tiếp trên các lần kiểm tra không dùng cache |
| Dữ liệu về trạng thái hiện tại | Hạn chế với token đã cấp | Có thể phản ánh trạng thái server theo chính sách triển khai |
| Cache | Cache khóa công khai | Có thể cache phản hồi với giới hạn phù hợp |
| Phù hợp | Hệ thống cần khả năng xử lý độc lập với token tự chứa | Hệ thống cần kiểm tra token qua server hoặc dùng token không tự chứa |

Introspection không phải lời hứa thu hồi tức thì trong mọi trường hợp. Cần kiểm chứng Keycloak xử lý loại token và trạng thái phiên đó như thế nào, cùng thời gian cache của gateway hoặc API.

Nếu cache phản hồi introspection, thời gian cache phải phù hợp với yêu cầu thu hồi và không kéo dài quá hiệu lực token. Khi endpoint lỗi, API không được biến lỗi kết nối thành `active: true`.

## 7. Từ token hợp lệ đến quyền trên tài nguyên

API cần phân biệt ba câu hỏi:

1. **Bằng chứng có hợp lệ không?** Chữ ký hoặc introspection, issuer, audience và thời hạn có đạt yêu cầu không?
2. **Chủ thể có quyền thực hiện hành động không?** Ví dụ có `invoices:read` hoặc role `invoice-reader` không?
3. **Quyền đó có áp dụng cho tài nguyên này không?** Ví dụ hóa đơn có thuộc tenant được phép hoặc thuộc phạm vi quản lý của chủ thể không?

Ví dụ, người dùng có role `invoice-reader` không đồng nghĩa được đọc mọi hóa đơn của mọi công ty trên cùng nền tảng. API cần truy vấn hoặc kiểm tra dữ liệu nghiệp vụ để xác định tenant và phạm vi sở hữu.

Không lấy `tenant_id` từ URL hoặc header do client gửi rồi dùng nó làm bằng chứng thành viên tenant. Giá trị đó chỉ là đầu vào yêu cầu. Nó phải được đối chiếu với danh tính và chính sách đáng tin cậy.

### 7.1. Scope và role có thể cùng tồn tại

Scope mô tả phạm vi được cấp cho token theo mô hình OAuth; role mô tả một phân loại quyền trong mô hình danh tính. Một API có thể dùng scope, role hoặc kết hợp, nhưng cần một hợp đồng rõ ràng.

Ví dụ:

```text
GET /invoices/{id}
    yêu cầu scope invoices:read
    và quyền đọc hóa đơn trong tenant tương ứng

POST /invoices/{id}/approve
    yêu cầu role invoice-approver
    và kiểm tra người duyệt không phải người lập hóa đơn
```

Điều kiện phân tách trách nhiệm ở ví dụ thứ hai là chính sách nghiệp vụ. Chỉ gán role ở Keycloak không tự thực thi quy tắc này trong database của ứng dụng.

### 7.2. MFA và độ mạnh xác thực

Không suy rằng mọi token đều xuất phát từ một lần đăng nhập có MFA. Nếu API cần bằng chứng về ngữ cảnh hoặc độ mới của việc xác thực, phải thống nhất claim và chính sách phát hành tương ứng, chẳng hạn cách sử dụng `acr`, `amr` hoặc `auth_time` khi được cấu hình phù hợp.

API chỉ nên ra quyết định dựa trên ý nghĩa đã được thỏa thuận và kiểm chứng của các claim này. Việc thấy một trường có tên liên quan đến MFA không đủ để kết luận yêu cầu nghiệp vụ đã được đáp ứng.

## 8. Token hết hạn, refresh và kết thúc phiên

Access token có thời hạn hữu hạn. Khi hết hạn, client lấy token mới theo cơ chế của mình:

- Client đang có phiên người dùng có thể dùng refresh token nếu luồng và chính sách cho phép.
- Client dùng Client Credentials thường yêu cầu access token mới bằng danh tính dịch vụ khi cần.
- Nếu refresh không còn hợp lệ, client có thể phải khởi tạo lại luồng đăng nhập.

API nghiệp vụ không nhận refresh token rồi đổi hộ như một hành vi mặc định. Thành phần chịu trách nhiệm giữ refresh token và tương tác với token endpoint phải được xác định trong kiến trúc.

### 8.1. Tránh vòng lặp retry

Nếu API trả lỗi token hết hạn, client có thể refresh một lần theo thiết kế rồi thử lại thao tác phù hợp. Không refresh vô hạn cho mọi lỗi `401`, vì nguyên nhân có thể là issuer sai, audience sai hoặc credential không hợp lệ.

Các yêu cầu ghi dữ liệu cần cơ chế tránh thực hiện trùng khi thử lại, chẳng hạn idempotency theo nghiệp vụ. Việc đổi token thành công không cho biết yêu cầu trước đó đã được server xử lý đến đâu.

Khi nhiều yêu cầu đồng thời cùng phát hiện token sắp hết hạn, client nên phối hợp để tránh nhiều lần refresh cạnh tranh. Điều này đặc biệt quan trọng khi chính sách xoay refresh token hoặc giới hạn tái sử dụng được bật.

### 8.2. Logout và thu hồi access token

Logout có thể kết thúc trạng thái phiên theo luồng và cấu hình, nhưng một API chỉ xác minh JWT cục bộ không tự nhận thông báo về mọi thay đổi phiên. Access token đã cấp có thể vẫn được API chấp nhận đến khi hết hạn nếu không có cơ chế thu hồi được API thực thi.

Yêu cầu “khóa tài khoản phải chặn truy cập trong một phút” cần được thiết kế thành các giới hạn cụ thể: thời hạn token, cách API kiểm tra trạng thái, cache introspection và quy trình kết thúc phiên. Không chỉ thay một cờ trong giao diện quản trị rồi mặc định tất cả API nhận ra ngay.

## 9. API gateway và nhiều dịch vụ phía sau

Gateway có thể xác minh token, giới hạn tốc độ và chặn sớm các yêu cầu không hợp lệ. Tuy nhiên, dịch vụ phía sau vẫn cần một mô hình tin cậy rõ ràng.

Nếu dịch vụ trực tiếp nhận token, nó cần xác minh theo audience và quyền của mình. Nếu gateway chuyển một định danh nội bộ thay cho token, phải bảo vệ kênh truyền và ngăn client bên ngoài giả mạo các header định danh. Dịch vụ chỉ nên tin bằng chứng đến từ thành phần được phép, qua đường kết nối đã được kiểm soát.

Trong chuỗi dịch vụ A gọi dịch vụ B, không chuyển nguyên access token ban đầu theo quán tính. Cần xem:

- Token ban đầu có audience của B không?
- B cần ngữ cảnh người dùng hay chỉ cần danh tính của A?
- Quyền trong token có vượt nhu cầu của lời gọi tiếp theo không?
- Cơ chế ủy quyền hoặc trao đổi token được chọn có được cấu hình và kiểm soát đúng không?

Token exchange có thể là một phần của một kiến trúc được hỗ trợ và cấu hình phù hợp, nhưng không phải bước tự động xuất hiện trong mọi luồng API.

## 10. Xử lý lỗi có ý nghĩa

| Tình huống | Hành vi API thường phù hợp | Cách xử lý của client |
| --- | --- | --- |
| Thiếu bearer token ở tài nguyên được bảo vệ | `401 Unauthorized`, challenge phù hợp | Bắt đầu xác thực hoặc bổ sung token |
| Token không xác minh được hoặc đã hết hạn | `401 Unauthorized`, `invalid_token` khi áp dụng | Refresh có kiểm soát hoặc đăng nhập lại |
| Token hợp lệ nhưng thiếu quyền hành động | `403 Forbidden`, `insufficient_scope` khi phù hợp | Không lặp lại bằng cùng quyền; xử lý thiếu quyền |
| Token hợp lệ nhưng tài nguyên ngoài phạm vi | Từ chối theo chính sách công bố tài nguyên | Hiển thị kết quả phù hợp, không tự nâng quyền |
| Hạ tầng xác minh bắt buộc đang lỗi | Lỗi dịch vụ phù hợp với tình trạng thực tế | Retry có giới hạn theo loại thao tác |

Không biến mọi lỗi thành `403`, vì client sẽ không phân biệt được thiếu xác thực với thiếu quyền. Cũng không trả chi tiết khóa ký, token nguyên bản hoặc trạng thái nội bộ của tài khoản cho người gọi không tin cậy.

Một phản hồi bearer challenge khái quát:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Thông báo chi tiết dành cho vận hành nên nằm trong log có kiểm soát, gắn request ID thay cho việc lộ dữ liệu nhạy cảm ra phản hồi.

## 11. Kịch bản kiểm chứng đầu cuối

Một lần gọi API thành công chỉ chứng minh đường đi thuận lợi. Cần kiểm tra cả những trường hợp có token “gần đúng” nhưng phải bị từ chối.

| Đầu vào kiểm chứng | Kết quả cần quan sát |
| --- | --- |
| Access token đúng issuer, audience và quyền | Thành công trong phạm vi tài nguyên được phép |
| ID token lấy từ cùng lần đăng nhập | Bị từ chối như bằng chứng không đúng hợp đồng API |
| Access token có chữ ký hợp lệ nhưng audience khác | Bị từ chối |
| Token từ realm không nằm trong danh sách tin cậy | Bị từ chối |
| JWT bị sửa payload hoặc chữ ký | Bị từ chối |
| Token đã hết hạn ngoài độ lệch đồng hồ cho phép | Bị từ chối |
| Token hợp lệ nhưng thiếu scope hoặc role bắt buộc | Bị từ chối vì thiếu quyền |
| Token hợp lệ của tenant A truy cập dữ liệu tenant B | Bị từ chối theo chính sách tài nguyên |
| `kid` không biết xuất hiện liên tục | Từ chối mà không gây tải lại JWKS vô hạn |
| Xoay khóa ký trong điều kiện bình thường | Token mới được chấp nhận sau cập nhật khóa; token cũ theo chính sách hiệu lực |
| Keycloak gián đoạn khi API còn khóa cache hợp lệ | Hành vi đúng mô hình xác minh cục bộ đã cam kết |
| Introspection lỗi hoặc timeout | Không chấp nhận token chỉ vì chưa kiểm tra được |

Với mỗi trường hợp, ghi nhận mã HTTP, thời gian xử lý, số lần truy cập Keycloak và thông tin truy vết không chứa token. Các phép kiểm tra này giúp phân biệt lỗi cấu hình phát hành token với lỗi xác minh và lỗi phân quyền nghiệp vụ.

## 12. Đọc một yêu cầu API theo chuỗi quyết định

Khi phân tích một yêu cầu bị từ chối, hãy lần lượt xác định:

1. Client đã dùng đúng luồng để lấy access token cho chủ thể nào?
2. Token thực tế được phát hành bởi realm nào, cho audience nào và với quyền nào?
3. API tin issuer và khóa nào, hoặc đang gọi introspection endpoint nào?
4. Token thất bại ở xác minh bằng chứng, thời hạn, audience hay quyền?
5. Nếu token hợp lệ, chính sách nào quyết định quyền trên tài nguyên cụ thể?
6. Hành vi refresh, logout và cache có phù hợp với yêu cầu thu hồi quyền không?

Chuỗi này nối liền cấu hình Keycloak với hành vi của API: cấp đúng token, chuyển token đúng đích, xác minh đúng ràng buộc và thực thi quyền đúng tài nguyên. Từng bước đều cần rõ ràng để việc đăng nhập thành công dẫn đến truy cập được kiểm soát trong toàn hệ thống.