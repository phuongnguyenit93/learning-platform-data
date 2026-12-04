# Không chuyển bearer token tùy tiện qua nhiều API

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Token Exchange**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Trong kiến trúc nhiều API, một dịch vụ thường nhận access token từ client rồi gọi tiếp một dịch vụ khác. Cách đơn giản là chuyển nguyên bearer token đầu vào cho API tiếp theo. Cách này chỉ phù hợp khi token thực sự được phát hành cho API đích, quyền của token phù hợp và trust policy cho phép chuyển tiếp. Nếu token chỉ dành cho API đầu tiên, có quyền quá rộng hoặc chứa danh tính/claims không phù hợp, việc chuyển tiếp có thể làm lộ token và mở rộng phạm vi truy cập.

Bearer token là credential: bất kỳ bên nào nắm được token đều có thể sử dụng token trong giới hạn mà resource server chấp nhận. Nếu một API nhận token rồi chuyển nó đến nhiều API khác, token có thể lan qua nhiều log, trace, proxy, queue hoặc hệ thống có mức bảo vệ khác nhau. Các dịch vụ downstream cũng có thể vô tình chấp nhận token không được phát hành cho chúng.

OAuth 2.0 Token Exchange theo RFC 8693 cung cấp một cách để client đổi một security token đầu vào lấy token mới phù hợp với đích truy cập hoặc ngữ cảnh ủy quyền tiếp theo. Authorization Server xác minh token đầu vào, danh tính client/actor và policy; sau đó có thể cấp token mới với audience/resource, scope và thời hạn được giới hạn cho API đích.

Sau bài học, người học có thể:

- Giải thích rủi ro khi chuyển tiếp bearer token qua nhiều API.
- Xác định khi nào token forwarding được phép và khi nào cần token exchange.
- Mô tả Token Exchange Grant theo RFC 8693 và các tham số chính.
- Phân biệt `subject_token` với `actor_token`, cũng như delegation với impersonation.
- Giới hạn token mới theo audience/resource, scope, client và policy.
- Thiết kế kiểm tra token ở từng trust boundary và tránh confused-deputy/token-laundering.

## Vì sao không chuyển bearer token tùy tiện?

Giả sử Browser gọi API Gateway, gateway gọi Orders API, rồi Orders API gọi Inventory API. Nếu mọi dịch vụ đều nhận cùng một access token, token đó phải được phát hành với audience và quyền phù hợp cho tất cả các resource server. Điều này dễ dẫn đến token có audience rộng, scope lớn và vòng đời dài hơn mức cần thiết.

Các rủi ro chính:

1. **Audience mismatch**: token được cấp cho API A nhưng API B lại chấp nhận vì chỉ kiểm tra chữ ký hoặc issuer mà không kiểm tra `aud`.
2. **Over-privilege**: token có quyền của API đầu vào rộng hơn quyền mà dịch vụ downstream cần.
3. **Credential propagation**: mỗi dịch vụ mới trở thành một nơi có thể làm lộ bearer token qua log, trace, crash dump, proxy hoặc telemetry.
4. **Confused deputy**: một dịch vụ có quyền cao dùng token do caller cung cấp để thực hiện hành động mà caller không được phép yêu cầu.
5. **Identity ambiguity**: API downstream không phân biệt được người dùng cuối, dịch vụ trung gian và client đang thực sự thực hiện hành động.
6. **Revocation khó khăn**: token bị sao chép đến nhiều hệ thống, khó xác định nơi lưu và nơi cần chặn khi quyền bị thu hồi.

### Token forwarding không phải lúc nào cũng sai

Có thể chuyển tiếp access token hiện tại nếu kiến trúc và Authorization Server chủ đích phát hành token đó cho API downstream, audience/resource bao phủ đúng đích, scope đủ hẹp và mọi bên cùng thuộc trust boundary được phê duyệt. Việc này thường được gọi là token propagation hoặc bearer-token forwarding.

Không nên chuyển tiếp chỉ vì token “đang hợp lệ” hoặc API tiếp theo chấp nhận nó. Chữ ký hợp lệ không chứng minh token được dành cho API đích. Nếu API B cần quyền hoặc audience riêng, hãy dùng Token Exchange hoặc cơ chế ủy quyền phù hợp để nhận token riêng cho B.

## Token Exchange theo RFC 8693

OAuth 2.0 Token Exchange định nghĩa một grant extension để client gửi security token hiện có đến Token Endpoint và yêu cầu một token mới. Token đầu vào có thể đại diện cho người dùng, một client hoặc một actor tùy loại token và policy. Authorization Server quyết định có tin token đầu vào và có cấp token mới hay không.

Giá trị `grant_type`:

```text
urn:ietf:params:oauth:grant-type:token-exchange
```

Các tham số quan trọng:

| Tham số | Ý nghĩa |
|---|---|
| `grant_type` | Chỉ định Token Exchange Grant. |
| `subject_token` | Security token đại diện cho subject mà client muốn hành động thay mặt. |
| `subject_token_type` | URN mô tả loại của `subject_token`, ví dụ access token, JWT hoặc SAML 2.0 assertion theo loại được hỗ trợ. |
| `actor_token` | Token tùy chọn đại diện cho actor đang thực hiện việc trao đổi/ủy quyền thay mặt subject. |
| `actor_token_type` | URN mô tả loại của `actor_token`; phải gửi khi có `actor_token`. |
| `requested_token_type` | Loại token client muốn nhận, nếu được Authorization Server hỗ trợ. |
| `audience` | Một hoặc nhiều audience dự kiến của token mới theo hỗ trợ của server. |
| `resource` | Resource indicator xác định resource server đích theo RFC 8707 nếu được hỗ trợ. |
| `scope` | Scope client yêu cầu cho token mới; server chỉ cấp phần được policy cho phép. |

`subject_token` và `actor_token` không phải hai tên gọi cho cùng một giá trị. Subject là chủ thể mà quyền đang được sử dụng thay mặt; actor là bên thực hiện hành động đó. Actor token là tùy chọn, tùy mô hình delegation và policy của Authorization Server.

## Luồng trao đổi token

```mermaid
sequenceDiagram
    participant C as Client / Service A
    participant AS as Authorization Server
    participant B as Downstream API B
    C->>AS: Token Exchange: subject_token + audience/resource + scope
    Note over C,AS: Client authentication nếu registration yêu cầu
    AS->>AS: Validate subject token và actor/client
    AS->>AS: Evaluate trust, delegation và authorization policy
    AS-->>C: Token mới dành cho API B
    C->>B: Request với token mới
    B->>B: Validate issuer, audience, expiry, scope và policy
    B-->>C: Response
```

Token exchange diễn ra tại Authorization Server/Token Endpoint, không phải tại API downstream. API B không cần nhận token đầu vào của API A nếu token mới được cấp cho B. API B vẫn phải xác minh token mới theo profile và policy của mình.

## Ví dụ request Token Exchange

Một Orders API nhận access token đại diện cho người dùng. Orders API cần gọi Inventory API để đọc tồn kho. Token ban đầu có audience `orders-api`; không nên gửi nguyên token đó đến `inventory-api` nếu token không được phát hành cho Inventory API.

Orders API gửi yêu cầu exchange đến Token Endpoint:

```http
POST /token HTTP/1.1
Host: identity.example
Authorization: Basic <orders-service-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange&subject_token=<incoming-access-token>&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&resource=https%3A%2F%2Finventory.example%2Fapi&scope=inventory.read
```

Đây là ví dụ minh họa. Authorization Server phải hỗ trợ RFC 8693 và các tham số `resource`/`scope` tương ứng. Nếu Orders API là confidential client, nó xác thực bằng phương thức đã đăng ký. Không nhúng client secret vào browser hoặc ứng dụng public client.

Authorization Server cần:

1. Xác thực Orders API/client đang gửi yêu cầu.
2. Xác minh `subject_token`: issuer, chữ ký hoặc cơ chế kiểm chứng, thời hạn, audience và trạng thái theo policy.
3. Xác định subject trong token đầu vào và quyền subject đã được cấp.
4. Xác minh client có được phép exchange token đó và gọi Inventory API hay không.
5. Kiểm tra `resource`/audience và scope `inventory.read` nằm trong policy được phê duyệt.
6. Cấp token mới có quyền và thời hạn phù hợp, hoặc từ chối nếu policy không cho phép.

Ví dụ response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "access_token": "eyJ...new-token-for-inventory...",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory.read"
}
```

Trong Token Exchange response, `access_token` chứa security token được cấp; `issued_token_type` cho biết loại token thực tế. Client phải dùng token theo đúng loại và mục đích đã thỏa thuận. Thời hạn 300 giây chỉ là ví dụ, không phải giá trị bắt buộc của RFC.

## Subject, actor và ngữ cảnh ủy quyền

### `subject_token`

`subject_token` đại diện cho subject mà client muốn có token mới thay mặt. Trong delegated user access, subject thường là End-User đã xác thực. Trong mô hình khác, subject có thể là workload hoặc principal được policy cho phép.

Authorization Server phải xác minh token đầu vào theo loại token và trust relationship. Không chấp nhận một JWT chỉ vì decode được payload; cần kiểm tra chữ ký, issuer, audience, thời hạn và trạng thái phù hợp. Với opaque token, cần cơ chế kiểm chứng như introspection hoặc lookup tin cậy.

### `actor_token`

`actor_token` đại diện cho actor đang thực hiện hành động. Ví dụ, Orders API có thể exchange token của người dùng để gọi Inventory API. Subject là người dùng; actor là Orders service.

Nếu actor token được gửi, Authorization Server cần xác minh nó và đánh giá actor có được phép hành động thay mặt subject trong resource/scope được yêu cầu không. Không tin một `actor_id` do client tự gửi trong form body nếu không được chứng minh bằng token hoặc credential đã xác minh.

### Claim `act` và chuỗi delegation

Token được cấp có thể mang claim `act` theo RFC 8693 để thể hiện actor. Claim này là JSON object, thường có `sub` nhận diện actor; nó có thể lồng nhau để biểu diễn chuỗi delegation khi profile triển khai hỗ trợ.

Ví dụ minh họa:

```json
{
  "iss": "https://identity.example",
  "sub": "user-1842",
  "aud": "https://inventory.example/api",
  "scope": "inventory.read",
  "act": {
    "sub": "orders-service"
  },
  "exp": 1893453000
}
```

Token thể hiện subject là `user-1842`, actor là `orders-service` và audience là Inventory API. Cấu trúc thực tế phụ thuộc policy/claim profile của Authorization Server. API đích chỉ nên tin claim `act` sau khi xác minh token từ issuer tin cậy.

### Delegation và impersonation

Hai mô hình thường gặp:

| Mô hình | Ý nghĩa | Cách hiểu subject/actor |
|---|---|---|
| Delegation | Một actor thực hiện hành động thay mặt subject và danh tính actor vẫn được thể hiện | Subject là người được đại diện; actor là dịch vụ/người đang hành động. Token có thể mang `act` để giữ dấu vết actor. |
| Impersonation | Dịch vụ hoạt động với danh tính subject theo policy, không thể hiện actor như một principal độc lập trong token được cấp | Downstream có thể chỉ thấy subject; việc impersonation phải được giới hạn và audit ở Authorization Server/chuỗi dịch vụ. |

Token Exchange không tự cấp quyền impersonation hoặc delegation. Authorization Server phải có policy xác định client nào được exchange loại subject token nào, actor nào được thay mặt ai, resource nào và scope nào. Ý nghĩa chính xác của claim và policy phụ thuộc profile/thỏa thuận giữa các bên.

Không dùng impersonation để che giấu actor trong audit. Nếu downstream cần biết dịch vụ nào thực sự gọi, hãy giữ actor context bằng claim được xác minh hoặc metadata/audit đáng tin cậy.

## Giới hạn token mới theo audience, resource và scope

Mục tiêu của exchange là tạo token phù hợp với đích tiếp theo, không tạo một bearer token toàn năng.

- **Audience**: token mới chỉ dành cho resource server đích cần gọi.
- **Resource**: chỉ định API/resource cụ thể theo RFC 8707 nếu Authorization Server hỗ trợ.
- **Scope**: chỉ yêu cầu hành động tối thiểu, ví dụ `inventory.read`, không xin `inventory.admin` nếu không cần.
- **Expiration**: thời hạn ngắn theo mức rủi ro và thời gian cần thực hiện downstream call.
- **Subject/actor**: giữ đúng subject và actor theo mô hình delegation được phê duyệt.
- **Client**: chỉ client đã xác thực và được policy cho phép mới được exchange token đầu vào.

Token mới không được mở rộng quyền vượt quyền mà subject/client có thể ủy quyền. Authorization Server có thể áp dụng thêm giới hạn theo client, tenant, resource, grant, loại token đầu vào và ngữ cảnh request.

### Audience và resource không thể bỏ qua

Ví dụ token ban đầu:

```json
{
  "iss": "https://identity.example",
  "sub": "user-1842",
  "aud": "orders-api",
  "scope": "orders.read orders.create inventory.read inventory.write",
  "exp": 1893456300
}
```

Orders API không được mặc định rằng token này có thể gửi đến mọi API chỉ vì payload có `inventory.read`. Nếu `aud` chỉ là `orders-api`, Inventory API phải từ chối token. Authorization Server có thể exchange thành token mới:

```json
{
  "iss": "https://identity.example",
  "sub": "user-1842",
  "aud": "inventory-api",
  "scope": "inventory.read",
  "act": {
    "sub": "orders-service"
  },
  "exp": 1893453000
}
```

Token mới giới hạn audience và scope cho API đích. Inventory API vẫn phải kiểm tra chữ ký, issuer, audience, thời hạn, trạng thái token và quyền trên tài nguyên cụ thể.

## Token Exchange không phải Refresh Token Grant

Refresh Token Grant dùng refresh token để lấy access token mới theo grant đã có, thường tiếp tục quyền đã được cấp cho client. Token Exchange dùng một security token làm đầu vào để yêu cầu token khác phù hợp với resource, audience hoặc ngữ cảnh ủy quyền mới.

| Khía cạnh | Refresh Token Grant | Token Exchange Grant |
|---|---|---|
| Mục tiêu | Gia hạn quyền truy cập đã được cấp | Chuyển đổi token sang token phù hợp với ngữ cảnh/đích khác |
| Tham số đầu vào chính | `refresh_token` | `subject_token` và `subject_token_type`, có thể có actor token |
| Đích truy cập | Thường tiếp tục resource/scope của grant | Có thể yêu cầu audience/resource và scope khác trong giới hạn policy |
| Có cần user tương tác? | Thường không nếu refresh token còn hợp lệ | Không nhất thiết; Authorization Server áp dụng trust/delegation policy |
| Dùng để giải quyết | Access token hết hạn | Token cần chuyển đến downstream API hoặc đổi từ một loại security token sang loại khác |

Không dùng refresh token như subject token chỉ vì nó là một token. Chỉ dùng loại token được Authorization Server hỗ trợ và policy cho phép. Refresh token là credential nhạy cảm, không được gửi đến resource server.

## Token Exchange không phải Client Credentials Grant

Client Credentials Grant cấp access token cho chính client/service principal, không đại diện cho người dùng. Token Exchange có thể giữ subject của một người dùng hoặc principal khác và bổ sung actor context.

| Tình huống | Cơ chế có thể phù hợp |
|---|---|
| Service gọi API bằng quyền riêng của service, không có người dùng | Client Credentials Grant hoặc workload identity |
| Service gọi API thay mặt người dùng đã được xác thực | Token Exchange/delegation nếu Authorization Server hỗ trợ và policy cho phép |
| Access token hết hạn, cần token mới theo cùng grant | Refresh Token Grant nếu client được cấp refresh token |
| Token bên ngoài (ví dụ assertion từ hệ thống liên kết) cần đổi sang token nội bộ | Token Exchange nếu loại subject token và trust relationship được hỗ trợ |

Không giả mạo user bằng cách gắn `sub` vào request Client Credentials. Nếu cần giữ ngữ cảnh người dùng, dùng cơ chế delegation/token exchange được thiết kế rõ ràng.

## Kiểm soát trust boundary và chống confused deputy

Token Exchange mở ra khả năng chuyển đổi security context, vì vậy Authorization Server cần policy chặt chẽ. Nếu bất kỳ client nào cũng có thể gửi token của người dùng và xin token có scope rộng cho API bất kỳ, token exchange sẽ trở thành con đường leo thang quyền.

Các kiểm soát cần có:

1. **Client authentication**: xác minh client tại Token Endpoint theo registration; public client không được giả định có secret.
2. **Subject token validation**: kiểm tra issuer, chữ ký/introspection, audience, thời hạn, token type và trạng thái thu hồi.
3. **Actor validation**: nếu có `actor_token`, xác minh actor và quyền thay mặt subject.
4. **Trust mapping**: chỉ chấp nhận issuer/token type/subject namespace được tin cậy; không tự động tin token từ domain khác.
5. **Delegation policy**: xác định client nào được thay mặt subject nào, cho resource/action nào và trong thời hạn nào.
6. **Least privilege**: giới hạn audience, resource, scope, expiration và loại token được yêu cầu.
7. **Token type separation**: không chấp nhận ID Token, access token hoặc assertion lẫn lộn nếu profile không cho phép.
8. **Audit**: ghi subject, actor, client, resource, scope được cấp, kết quả policy và correlation ID; không ghi raw bearer token.

### Chống token laundering

Token laundering xảy ra khi một dịch vụ dùng quyền hoặc trust của chính nó để đổi token đầu vào thành token có quyền rộng hơn mà subject/client ban đầu không được phép có. Ví dụ, Orders API chỉ được phép đọc tồn kho nhưng gửi yêu cầu exchange xin `inventory.admin`.

Authorization Server không được chỉ tin yêu cầu `scope` từ client. Nó cần tính quyền tối đa từ subject grant, client policy, actor permission, resource policy và consent/ủy quyền ban đầu. Scope trả về phải là phần thực sự được cấp, có thể hẹp hơn yêu cầu.

### Chống token substitution

Không được chấp nhận token đầu vào chỉ dựa trên việc token có chữ ký hợp lệ. Cần kiểm tra:

- Token được phát hành bởi issuer được trust cho mục đích exchange.
- Token type đúng với `subject_token_type`.
- Audience của token đầu vào phù hợp với client/flow được phép exchange.
- Subject và actor không bị tráo giữa transaction.
- Token chưa hết hạn, chưa bị thu hồi và không bị replay theo policy.
- `resource`/audience đích nằm trong allowlist của client và quan hệ delegation.

## Resource Server downstream phải xác minh token mới

Token exchange không làm cho API downstream tự động tin token mới. API đích phải xử lý như mọi access token khác:

1. Xác minh chữ ký hoặc introspection theo loại token.
2. Kiểm tra `iss` là issuer được tin cậy.
3. Kiểm tra `aud`/resource bao gồm chính API đích.
4. Kiểm tra `exp`, `nbf` và trạng thái thu hồi nếu kiến trúc yêu cầu.
5. Kiểm tra scope/permission cần thiết.
6. Nếu policy dùng delegation, đọc actor context đã xác minh và phân biệt với subject.
7. Kiểm tra tenant, ownership và quyền trên object cụ thể.
8. Ghi audit có thể xác định cả subject lẫn actor khi cần.

API không nên chấp nhận token exchange chỉ vì có claim `act`. Claim này phải nằm trong token đã xác minh từ issuer tin cậy và có semantics được hai bên thống nhất.

## Xử lý lỗi và vận hành

| Tình huống | Hành vi phù hợp |
|---|---|
| Subject token hết hạn/không hợp lệ | Từ chối exchange; client cần lấy token đầu vào hợp lệ theo flow gốc. |
| Subject token sai issuer hoặc audience | Từ chối vì không thuộc trust relationship/flow được phép. |
| Client không được phép exchange | Trả lỗi OAuth phù hợp như `unauthorized_client` hoặc lỗi policy theo profile; không tiết lộ chi tiết nhạy cảm. |
| Scope/resource vượt policy | Từ chối hoặc chỉ cấp phần được phép nếu semantics và client xử lý rõ; không âm thầm cấp quyền rộng. |
| Actor token không hợp lệ | Từ chối delegation request; không bỏ actor để tự chuyển thành impersonation. |
| Token type không được hỗ trợ | Trả lỗi `unsupported_token_type` theo RFC 8693. |
| Authorization Server không khả dụng | Không chuyển tiếp token đầu vào đến API đích như fallback nếu audience/policy không cho phép. |
| Token mới bị từ chối tại downstream | Kiểm tra issuer/audience/scope/actor mapping và trust config; không nới policy tùy tiện. |

Không ghi subject token, actor token, client secret hoặc token mới vào log. Telemetry nên ghi loại exchange, client ID, subject/actor reference đã làm sạch, audience đích, scope được cấp, thời gian xử lý và reason code.

## Ví dụ tổng hợp: API gọi API thay mặt người dùng

Một người dùng tạo đơn hàng trong ứng dụng. API Gateway chuyển access token đến Orders API. Orders API cần kiểm tra tồn kho tại Inventory API.

1. Người dùng được OP xác thực và cấp access token dành cho `orders-api`, có scope `orders.create`.
2. Orders API xác minh token đầu vào, xác định subject là người dùng và chính nó là service principal.
3. Orders API gọi Token Endpoint để exchange `subject_token` cùng `subject_token_type`, yêu cầu resource `inventory-api` và scope `inventory.read`. Nếu policy yêu cầu, Orders API gửi actor token hoặc client assertion tương ứng.
4. Authorization Server kiểm tra subject grant, actor/client, quan hệ delegation và quyền tối đa. Server cấp token mới có `aud=inventory-api`, scope `inventory.read`, thời hạn ngắn và actor context nếu profile sử dụng.
5. Orders API gọi Inventory API bằng token mới. Inventory API xác minh issuer, audience, thời hạn, scope và actor context; sau đó kiểm tra quyền đọc mặt hàng cụ thể.
6. Orders API không chuyển token `orders-api` sang Inventory API. Token đầu vào chỉ được gửi đến Authorization Server để exchange qua back-channel bảo vệ.
7. Audit ghi nhận người dùng là subject, Orders API là actor và Inventory API là resource đích.

Nếu Authorization Server không hỗ trợ Token Exchange hoặc policy không cho phép delegation, Orders API không được tự ý chuyển token đầu vào đến Inventory API. Kiến trúc cần chọn một cơ chế được phê duyệt khác, ví dụ Client Credentials cho quyền riêng của service nếu nghiệp vụ không cần đại diện người dùng.

## Nguyên tắc ghi nhớ

- Bearer token là credential; không chuyển tiếp token qua API chỉ vì chữ ký hợp lệ hoặc token chưa hết hạn.
- Chỉ forwarding khi token được phát hành rõ ràng cho API đích, audience/resource, scope và trust policy đều phù hợp.
- OAuth Token Exchange theo RFC 8693 đổi security token đầu vào thành token mới theo policy của Authorization Server.
- `subject_token` đại diện subject; `actor_token` đại diện actor đang hành động thay mặt subject.
- Delegation giữ ngữ cảnh actor; impersonation thường làm downstream thấy subject mà không thể hiện actor độc lập. Policy và audit phải quy định rõ.
- Token mới cần audience/resource đích, scope tối thiểu và thời hạn phù hợp; client không tự quyết định quyền được cấp.
- Token Exchange khác Refresh Token Grant và Client Credentials Grant; chọn đúng flow theo việc gia hạn, đại diện người dùng hay quyền riêng của service.
- Authorization Server phải xác minh token đầu vào, client, actor và trust relationship; chống token laundering, substitution và confused deputy.
- Downstream API vẫn phải xác minh token mới và kiểm tra quyền trên resource cụ thể.
- Không có Token Exchange hoặc không có policy delegation thì không tự fallback sang forwarding token đầu vào trái audience/trust boundary.

## Tài liệu tham khảo

- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html)
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html)
