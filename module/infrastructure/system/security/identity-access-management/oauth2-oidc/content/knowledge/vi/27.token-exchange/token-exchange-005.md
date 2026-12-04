# Giới hạn quyền qua từng tầng dịch vụ

Trong một hệ thống gồm nhiều dịch vụ, request thường đi qua nhiều tầng: ứng dụng gọi API gateway, gateway gọi Order service, Order gọi Billing service, rồi Billing gọi Ledger hoặc dịch vụ thanh toán. Nếu mỗi tầng chuyển tiếp nguyên access token ban đầu, các dịch vụ phía sau có thể nhận credential được cấp cho tầng trước, có audience quá rộng hoặc chứa scope lớn hơn nhu cầu thực tế. Điều này làm tăng nguy cơ token bị dùng sai đích và khiến một dịch vụ bị xâm nhập có thể truy cập sâu hơn vào hệ thống.

**Giới hạn quyền qua từng tầng dịch vụ** nghĩa là mỗi lần một dịch vụ gọi dịch vụ tiếp theo, credential được dùng phải thể hiện đúng danh tính, vai trò, resource đích và quyền tối thiểu cần cho hop đó. OAuth 2.0 Token Exchange (RFC 8693) cung cấp cơ chế để authorization server đổi một token đầu vào thành token mới theo policy. Token mới có thể giới hạn audience, scope, thời hạn và ngữ cảnh delegation phù hợp với dịch vụ tiếp theo.

Token exchange không tự động làm token an toàn hơn. Authorization server phải xác thực client đang yêu cầu đổi token, kiểm tra token đầu vào, xác định subject/actor, áp dụng policy và chỉ phát hành quyền mà actor được phép chuyển tiếp. Mỗi resource server vẫn phải xác minh token mới trước khi xử lý request.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, nội dung này áp dụng cho OAuth 2.0 và OIDC trong hệ thống phân tán, gồm web, mobile, workload và service-to-service. Phạm vi là giao thức và kiến trúc bảo mật tổng quát, không phụ thuộc Java, Spring hoặc Spring Security.

## Vì sao cần giới hạn quyền theo từng hop?

Một access token được phát hành cho một resource server cụ thể. Nếu Order service nhận token dành cho Order API rồi chuyển nguyên token đó đến Billing API, token có thể không có audience phù hợp. Nếu nhiều API cùng chấp nhận audience tổng quát như **all-services**, token bị đánh cắp ở một tầng có thể được dùng để gọi các tầng khác.

Việc chuyển tiếp token rộng còn gây ra các vấn đề:

- **Audience mismatch:** token được cấp cho dịch vụ A nhưng bị gửi đến dịch vụ B.
- **Excessive privilege:** scope của token bao gồm nhiều hành động hơn dịch vụ B cần.
- **Confused deputy:** dịch vụ B dùng quyền rộng của chính nó để thực hiện yêu cầu thay mặt caller mà không kiểm tra caller có được phép yêu cầu hành động đó hay không.
- **Privilege propagation:** một dịch vụ có quyền cao chuyển tiếp quyền đó qua nhiều hop, khiến tầng cuối nhận nhiều quyền hơn yêu cầu ban đầu.
- **Poor attribution:** audit khó phân biệt người dùng ban đầu, workload gọi trực tiếp và các actor trung gian.
- **Lateral movement:** khi một service bị xâm nhập, bearer token rộng có thể giúp attacker di chuyển sang API khác.

Mục tiêu là giới hạn mỗi token theo ba câu hỏi:

1. **Ai là subject?** Hành động cuối cùng đang được thực hiện cho người dùng hoặc workload nào?
2. **Ai là actor?** Thành phần nào đang trực tiếp gọi resource server?
3. **Quyền được dùng ở đâu và làm gì?** Token dành cho audience/resource nào và chỉ cho phép scope nào?

Audience giới hạn nơi token được chấp nhận; scope giới hạn hành động; subject/actor mô tả ngữ cảnh danh tính và delegation. Không yếu tố nào thay thế được các yếu tố còn lại.

## Một ví dụ qua nhiều tầng dịch vụ

Giả sử người dùng yêu cầu tạo một đơn hàng. Luồng xử lý gồm:

- Mobile/Web client gọi Order API.
- Order service kiểm tra đơn hàng và gọi Billing API.
- Billing service yêu cầu Ledger API ghi nhận khoản phải thu.
- Ledger API ghi dữ liệu vào hệ thống sổ cái.

Người dùng chỉ có quyền tạo đơn hàng. Order service được phép yêu cầu Billing xử lý khoản thanh toán cho đơn hàng đó. Billing được phép tạo bút toán trong Ledger theo policy nghiệp vụ. Quyền của từng tầng khác nhau và không nên được gộp thành một token có quyền quản trị toàn hệ thống.

| Hop | Caller trực tiếp | Resource đích | Quyền tối thiểu ví dụ |
| --- | --- | --- | --- |
| 1 | Mobile/Web client | Order API | **order.create** |
| 2 | Order service | Billing API | **payment.initiate** |
| 3 | Billing service | Ledger API | **ledger.entry.create** |
| 4 | Ledger API | Database/ledger store | Quyền ghi dữ liệu theo transaction nội bộ |

Token dành cho Order API không nên được dùng trực tiếp tại Billing API. Token dành cho Billing API cũng không nên được chuyển nguyên vẹn sang Ledger API. Mỗi hop cần token có audience và scope tương ứng.

~~~mermaid
flowchart LR
    U[Mobile / Web client] -->|Token aud=Order, scope=order.create| O[Order API]
    O -->|Token exchange: aud=Billing, scope=payment.initiate| B[Billing API]
    B -->|Token exchange: aud=Ledger, scope=ledger.entry.create| L[Ledger API]
    L --> D[(Ledger store)]
~~~

Sơ đồ minh họa luồng quyền. Token exchange diễn ra giữa workload và authorization server; request cuối cùng đến từng API mang token được cấp cho API đó. Không chuyển access token dành cho tầng trước sang tầng sau.

## Token Exchange theo RFC 8693

RFC 8693 định nghĩa OAuth 2.0 Token Exchange. Client gửi một token hiện có đến token endpoint và yêu cầu authorization server phát hành token khác phù hợp với ngữ cảnh mới. Token đầu vào có thể là subject token hoặc actor token; token đầu ra có thể khác về audience, scope, thời hạn hoặc ngữ cảnh actor.

Các tham số thường gặp:

| Tham số | Vai trò |
| --- | --- |
| grant_type | Giá trị **urn:ietf:params:oauth:grant-type:token-exchange** để chọn grant type Token Exchange. |
| subject_token | Token đại diện cho subject mà quyền được thực hiện thay mặt. |
| subject_token_type | URI mô tả loại subject token, thường là access token. |
| actor_token | Token đại diện cho actor thực hiện việc delegation, nếu có. |
| actor_token_type | URI mô tả loại actor token. |
| requested_token_type | Loại token client muốn nhận, thường là access token. |
| audience | Định danh resource server hoặc audience đích được yêu cầu. |
| scope | Tập quyền client yêu cầu cho token mới. |
| resource | URI của resource đích, khi authorization server hỗ trợ Resource Indicators theo RFC 8707. |

Các URI token type thường dùng:

~~~text
urn:ietf:params:oauth:token-type:access_token
urn:ietf:params:oauth:token-type:refresh_token
urn:ietf:params:oauth:token-type:id_token
~~~

Client không được mặc định authorization server hỗ trợ mọi token type hoặc mọi tham số. Phải kiểm tra khả năng của provider, client registration và policy triển khai. Tham số resource thuộc Resource Indicators; chỉ dùng khi authorization server hỗ trợ profile đó.

### Request minh họa

Order service đã nhận subject token hợp lệ từ luồng trước. Nó xác thực chính nó với authorization server rồi yêu cầu token dành cho Billing API:

~~~http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic ORDER_SERVICE_CLIENT_AUTH

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=SUBJECT_ACCESS_TOKEN&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
requested_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=https%3A%2F%2Fbilling.example.com&
scope=payment.initiate
~~~

Đây là ví dụ minh họa. Client authentication phải theo phương thức đã đăng ký; confidential client có thể dùng private_key_jwt hoặc mTLS. Không đưa raw token vào log, URL hoặc command-line argument.

Authorization server cần xác minh:

- Order service là client đã đăng ký và được phép dùng Token Exchange.
- Subject token hợp lệ, chưa hết hạn, đúng issuer và có audience phù hợp với policy đầu vào.
- Order service được phép thực hiện hành động delegation này cho subject.
- Billing API là resource hợp lệ mà Order service được phép yêu cầu.
- Scope payment.initiate nằm trong quyền có thể chuyển tiếp của subject và actor.
- Token mới có thời hạn và ràng buộc bảo mật phù hợp.

### Response minh họa

~~~json
{
  "access_token": "EXCHANGED_ACCESS_TOKEN",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 180,
  "scope": "payment.initiate"
}
~~~

Response này cho biết token mới được cấp theo loại được yêu cầu và scope thực tế. Token có thể là JWT hoặc opaque token. Client không được tự giả định payload JWT hoặc tự quyết định quyền từ response; Billing API phải xác minh token theo hợp đồng đã thống nhất.

## Subject và actor: quyền của ai, ai đang hành động?

Trong delegation, subject là danh tính mà hành động được thực hiện thay mặt; actor là thành phần trực tiếp thực hiện hành động. Hai vai trò có thể khác nhau.

Ví dụ:

- Subject: người dùng **user-42** yêu cầu thanh toán đơn hàng.
- Actor: Order service **order-service** gọi Billing API.
- Resource: Billing API.
- Scope: **payment.initiate**.

Authorization server có thể phát hành token mới mang thông tin subject và actor theo profile được hỗ trợ. Với JWT, RFC 8693 mô tả actor claim **act** để biểu diễn actor trong delegation chain. Cấu trúc claim cụ thể phải theo RFC/profile và policy của hệ thống.

Ví dụ payload minh họa:

~~~json
{
  "iss": "https://id.example.com/",
  "sub": "user-42",
  "aud": "https://billing.example.com",
  "scope": "payment.initiate",
  "act": {
    "sub": "order-service"
  },
  "exp": 1796385180
}
~~~

Đây là payload minh họa, không phải cấu trúc bắt buộc cho mọi provider. Resource server cần biết claim nào được issuer phát hành và tin cậy; không tự tin một trường act do client tùy ý thêm vào token.

Nếu Billing API cần biết người dùng nào yêu cầu thanh toán và service nào đang gọi trực tiếp, nó có thể kiểm tra sub và act theo policy. Nếu chỉ cần workload identity, mô hình có thể dùng client credentials riêng cho service. Lựa chọn phụ thuộc nghiệp vụ; không được gán nhầm actor thành subject hoặc ngược lại.

### Delegation và impersonation

Hai mô hình cần được phân biệt:

- **Delegation:** actor thực hiện hành động thay mặt subject. Hệ thống giữ được cả ngữ cảnh subject và actor để policy kiểm tra và audit.
- **Impersonation:** hệ thống cho phép một thành phần hành động với danh tính subject mà không thể hiện rõ actor trong cách resource server nhìn thấy request. Đây là quyền mạnh và dễ gây nhầm lẫn nếu không được kiểm soát chặt.

Token exchange có thể được triển khai theo các semantics khác nhau tùy authorization server và policy. Không phải mọi token exchange đều là delegation, và không phải mọi token mới đều bảo toàn subject. Client phải biết token mới đại diện cho ai, ai là actor, resource nào nhận token và quyền nào được cấp.

## Thu hẹp quyền qua từng tầng

Một token đầu vào có thể có scope rộng, nhưng token đầu ra của mỗi hop chỉ nên chứa tập quyền cần thiết và được policy cho phép. Một cách mô hình hóa là:

~~~text
effective_scopes =
    requested_scopes
    ∩ subject_granted_scopes
    ∩ actor_delegable_scopes
    ∩ resource_allowed_scopes
    ∩ tenant_policy_scopes
~~~

Công thức là mô hình tư duy, không phải thuật toán chuẩn do RFC quy định. Authorization server phải áp dụng policy tương đương hoặc chặt hơn. Nếu scope yêu cầu không nằm trong giao của các quyền được phép, server phải từ chối hoặc chỉ cấp phần quyền hợp lệ theo semantics đã công bố. Client phải đọc scope thực tế được cấp và không giả định yêu cầu đã được chấp nhận đầy đủ.

Ví dụ:

| Ngữ cảnh | Scope có thể có |
| --- | --- |
| Subject được cấp | order.read, order.create, payment.initiate |
| Order service được phép delegation | order.read, payment.initiate |
| Billing API cho phép | payment.initiate, payment.status.read |
| Tenant policy cho phép | payment.initiate |
| Client yêu cầu | payment.initiate, payment.refund, ledger.admin |
| Token đầu ra phù hợp | payment.initiate |

payment.refund và ledger.admin bị loại vì không được tất cả policy cho phép. Nếu client yêu cầu các quyền này như điều kiện bắt buộc, authorization server nên từ chối toàn bộ request thay vì âm thầm cấp token thiếu quyền mà client cần để xử lý an toàn. Cách xử lý partial scope phải rõ ràng trong hợp đồng API.

### Không tăng quyền ở mỗi hop

Mỗi hop chỉ được duy trì hoặc thu hẹp quyền trong phạm vi delegation đã được cho phép. Một dịch vụ trung gian không thể dùng Token Exchange để biến scope order.read thành ledger.admin chỉ vì nó có client credential mạnh. Client authentication chứng minh actor là ai; nó không tự trao quyền hành động thay subject.

Authorization server nên kiểm tra quan hệ giữa:

- Subject token và quyền gốc.
- Actor token/client identity và quyền delegation.
- Audience/resource đích.
- Scope được yêu cầu.
- Tenant và resource ownership.
- Policy về loại thao tác, dữ liệu và rủi ro.

Nếu một hop cần thực hiện hành động hệ thống không phụ thuộc người dùng, hãy dùng workload identity/client credentials được cấp quyền riêng, thay vì nâng scope của subject token một cách ngầm định.

## Token exchange cho chuỗi nhiều dịch vụ

Ví dụ đầy đủ:

1. Mobile client gọi Order API bằng access token dành cho Order API.
2. Order service xác minh issuer, audience, thời hạn, scope và policy của đơn hàng.
3. Order service xác thực client với authorization server.
4. Order service gửi subject token đầu vào, yêu cầu audience Billing và scope payment.initiate.
5. Authorization server kiểm tra subject, actor, resource, tenant và delegation policy.
6. Authorization server phát hành token mới cho Billing API với scope giới hạn.
7. Billing API xác minh token và kiểm tra subject/actor theo policy thanh toán.
8. Nếu cần gọi Ledger API, Billing service thực hiện một lần token exchange khác để xin token có audience Ledger và scope ledger.entry.create.
9. Ledger API xác minh token dành riêng cho nó, kiểm tra quyền trên transaction và ghi nhận audit.

~~~mermaid
sequenceDiagram
    participant U as Mobile client
    participant O as Order service
    participant AS as Authorization server
    participant B as Billing service
    participant L as Ledger API
    U->>O: Request + token aud=Order
    O->>O: Validate token và order.create
    O->>AS: Authenticate client, exchange subject token
    AS->>AS: Check subject + actor + policy
    AS-->>O: Token aud=Billing, scope=payment.initiate
    O->>B: Request + token aud=Billing
    B->>B: Validate token và payment policy
    B->>AS: Authenticate client, exchange token
    AS->>AS: Check delegation to Ledger
    AS-->>B: Token aud=Ledger, scope=ledger.entry.create
    B->>L: Request + token aud=Ledger
    L->>L: Validate audience, scope, subject/actor
    L-->>B: Result
    B-->>O: Payment result
    O-->>U: Order result
~~~

Mỗi token được dùng tại resource server tương ứng. Không gửi token aud=Order đến Billing hoặc token aud=Billing đến Ledger. Khi dịch vụ tiếp theo cần ngữ cảnh subject, token exchange phải bảo toàn hoặc biểu diễn subject theo policy; nếu chỉ cần danh tính workload, có thể dùng mô hình workload identity riêng.

## Subject token, actor token và chuỗi delegation

RFC 8693 cho phép client gửi subject_token và, tùy trường hợp, actor_token. Subject token đại diện cho subject; actor token đại diện cho actor. Authorization server quyết định có chấp nhận chúng, có thể phát hành token mới với thông tin actor hoặc delegation chain.

Không được mặc định actor token là bắt buộc trong mọi token exchange. Một số triển khai xác định actor từ client authentication; một số yêu cầu actor token riêng. Điều quan trọng là authorization server có cách xác thực actor và ràng buộc nó với client đang thực hiện request.

Khi nhiều dịch vụ lần lượt delegation, cần giới hạn độ sâu và kiểm soát transitive delegation. Nếu Order delegation cho Billing, Billing không mặc nhiên được phép delegation sang bất kỳ API nào khác. Mỗi lần đổi token cần policy độc lập dựa trên subject, actor hiện tại, resource đích và quyền được phép chuyển tiếp.

Với JWT, actor claim có thể biểu diễn actor hiện tại và các actor trước đó theo quy tắc của RFC 8693. Không tự xây một claim chain tùy ý rồi giả định resource server hiểu nó. Chọn profile thống nhất và định nghĩa cách kiểm tra actor chain, giới hạn số tầng, issuer tin cậy và hành động được delegation.

## Audience, resource và scope phải đi cùng nhau

Một token dành cho service B cần audience đúng với B. Scope phải giới hạn hành động B cần thực hiện. Resource indicator có thể giúp client yêu cầu token cho resource cụ thể khi authorization server hỗ trợ RFC 8707.

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Audience | Token dành cho API nào? | https://billing.example.com |
| Resource | Client đang yêu cầu token cho tài nguyên nào? | Billing API |
| Scope | API được phép thực hiện hành động gì? | payment.initiate |
| Subject | Hành động thay mặt danh tính nào? | user-42 |
| Actor | Thành phần nào trực tiếp gọi API? | order-service |
| Expiration | Token có hiệu lực đến khi nào? | 180 giây |

Không dùng scope để thay audience hoặc dùng audience để thay scope. Nếu Billing API nhận token có scope payment.initiate nhưng audience là Order API, Billing phải từ chối. Nếu audience đúng nhưng scope thiếu, Billing cũng phải từ chối hành động.

## Giới hạn thời hạn và khả năng tiếp tục delegation

Token exchange thường phát hành token mới có thời hạn ngắn phù hợp với tác vụ tiếp theo. Không nên để mỗi hop tự kéo dài thời gian sống của quyền bằng cách phát hành token mới có TTL dài hơn token đầu vào mà không có policy rõ ràng.

Authorization server cần quyết định:

- TTL tối đa cho từng resource.
- Token mới có bị giới hạn bởi thời hạn còn lại của subject token hay không.
- Actor có được yêu cầu token dài hơn trong một số workflow đã phê duyệt hay không.
- Refresh token có được cấp cho exchanged token hay không.
- Có cho phép exchange tiếp theo từ token đầu ra hay không.
- Token family hoặc grant nào quản lý vòng đời token mới.
- Điều kiện thu hồi khi subject, actor, grant hoặc client bị disable.

Một chính sách thận trọng là token đầu ra có TTL ngắn, không cấp refresh token nếu không cần, và không cho phép token exchange tiếp theo trừ khi resource/client được allowlist. Thời hạn ngắn giảm cửa sổ lạm dụng nhưng không thay thế audience/scope validation.

## Token exchange không phải chuyển tiếp token và không phải client credentials

Ba cách gọi dịch vụ thường bị nhầm:

| Cách | Danh tính chính | Khi phù hợp |
| --- | --- | --- |
| Bearer token forwarding | Giữ nguyên subject/client context của token ban đầu. | Chỉ khi token được phát hành rõ ràng cho resource đích hoặc có cơ chế gateway được thiết kế để chấp nhận. Không chuyển tiếp tùy tiện. |
| Client Credentials | Workload/client tự gọi API bằng quyền riêng của nó. | Tác vụ máy-máy không cần mang ngữ cảnh người dùng; policy cấp quyền trực tiếp cho workload. |
| Token Exchange | Đổi token đầu vào thành token mới theo subject/actor/resource/scope policy. | Dịch vụ cần gọi service tiếp theo với audience/quyền giới hạn và cần giữ ngữ cảnh delegation. |

Nếu Billing chỉ cần thực hiện tác vụ hệ thống không phụ thuộc người dùng, client credentials riêng của Billing có thể phù hợp hơn. Nếu Billing cần biết khoản thanh toán được yêu cầu thay mặt user nào và phải kiểm tra quyền user đó, token exchange có thể giữ subject/actor context. Quyết định cần dựa trên mô hình quyền, không chỉ vì một grant type tiện triển khai.

## Bảo vệ khỏi confused deputy và privilege escalation

Confused deputy xảy ra khi một dịch vụ có quyền cao dùng quyền của chính nó để thực hiện yêu cầu của caller mà không kiểm tra caller có được phép yêu cầu hành động đó. Token exchange không tự ngăn được vấn đề này; authorization server và resource server phải ràng buộc subject, actor, resource và scope.

Các biện pháp:

- Xác thực client/actor riêng ở token endpoint.
- Xác minh subject token và nguồn issuer tin cậy.
- Chỉ cho phép audience/resource đã đăng ký cho actor.
- Tính scope đầu ra theo quyền subject, quyền actor được phép delegation và policy resource.
- Không cho client yêu cầu scope cao hơn quyền đầu vào.
- Giới hạn loại subject token được phép exchange.
- Giới hạn delegation chain và ngăn actor tự thêm quyền.
- Resource server kiểm tra actor có được phép thực hiện thao tác thay mặt subject không.
- Kiểm tra tenant, ownership và business object ở tầng nghiệp vụ.
- Ghi audit subject, actor, audience, scope và correlation ID; không ghi raw token.

Ví dụ, Order service được phép gọi Billing để khởi tạo thanh toán cho đơn hàng do user có quyền tạo. Nó không được dùng client credential của mình để yêu cầu Billing hoàn tiền cho bất kỳ giao dịch nào. Billing cần kiểm tra payment.initiate, subject, actor và quan hệ đơn hàng; endpoint refund có policy riêng.

## Ranh giới tin cậy và bảo vệ token

Token exchange đưa token đầu vào đến authorization server và token đầu ra đến resource server. Cả hai chặng đều cần bảo vệ.

- Chỉ gửi token qua TLS.
- Xác thực client tại token endpoint theo phương thức đã đăng ký.
- Không log token, authorization header hoặc request body chứa credential.
- Không cache token đầu ra theo một key chung cho mọi resource.
- Cache key cần bao gồm client, subject context, actor, audience/resource, scope và sender constraint.
- Giữ token trong bộ nhớ/kho bí mật phù hợp, đặt TTL ngắn và xóa khi không còn cần.
- Ưu tiên sender-constrained access token như mTLS hoặc DPoP nếu provider và resource server hỗ trợ.
- Resource server xác minh chữ ký/introspection, issuer, audience, thời hạn, scope và claim delegation theo profile.
- Không tin header do caller tự gửi như X-Subject, X-Actor hoặc X-Scopes nếu không được thiết lập lại qua một kênh nội bộ tin cậy.

Nếu token đầu vào là opaque, authorization server cần introspect hoặc xác minh bằng cơ chế nội bộ tin cậy trước khi exchange. Nếu token đầu vào là JWT, vẫn phải xác minh chữ ký, issuer, audience, thời hạn và policy; không chỉ giải mã payload rồi tin claim.

## Cache token exchange theo ngữ cảnh

Dịch vụ có thể cache exchanged token để giảm số lần gọi token endpoint. Tuy nhiên, cache không được làm token của một subject hoặc resource bị dùng cho context khác.

Một cache key tham khảo:

~~~text
(client_id, subject_id, actor_id, issuer,
 audience_or_resource, normalized_scopes,
 tenant_id, sender_constraint)
~~~

Các nguyên tắc:

- Không cache chỉ theo audience hoặc scope.
- Tách token của từng subject và tenant khi policy yêu cầu.
- Không trả token có scope rộng hơn yêu cầu nếu caller mong đợi quyền tối thiểu; lưu scope thực tế được cấp.
- Token gần hết hạn phải được thay mới qua policy exchange hợp lệ.
- Khi grant, subject, actor hoặc client bị revoke/disable, xóa cache và làm resource server nhận biết thay đổi theo SLA.
- Không dùng token exchange cache để vượt qua authorization server khi trạng thái policy đã thay đổi.
- Nếu provider trả token cho audience/resource khác yêu cầu, từ chối lưu cache và xử lý như lỗi cấu hình/policy.

## Thu hồi và lan truyền thay đổi

Khi grant của subject bị thu hồi hoặc actor bị disable, token đã exchange có thể vẫn còn hạn. Cần có chiến lược để resource server không tiếp tục chấp nhận token vượt quá thời gian cho phép.

Các lựa chọn gồm:

- Access token TTL ngắn theo từng hop.
- Opaque token và introspection để kiểm tra trạng thái.
- Denylist theo token ID, grant ID hoặc family ID.
- Revocation event để xóa cache tại resource server.
- Version/epoch gắn với subject, grant hoặc actor.
- Sender constraint để giảm nguy cơ token bị đánh cắp được dùng ở nơi khác.

Nếu token là JWT tự xác minh, việc thu hồi subject token gốc không tự động làm token đã exchange mất hiệu lực, trừ khi resource server kiểm tra trạng thái liên quan hoặc token có thời hạn đủ ngắn. Authorization server nên lưu mối liên hệ giữa token đầu vào, grant, family và token đầu ra theo mức cần thiết để thực thi policy thu hồi.

## Xử lý lỗi trong token exchange

| Tình huống | Hành vi mong đợi |
| --- | --- |
| Subject token sai chữ ký/hết hạn/issuer không tin cậy | Từ chối exchange. |
| Client không được phép dùng Token Exchange | Từ chối theo policy client registration. |
| Audience/resource không được allowlist | Từ chối; không cấp token cho resource tùy ý. |
| Scope yêu cầu vượt quyền subject hoặc actor | Từ chối hoặc chỉ cấp phần quyền được phép theo hợp đồng đã định nghĩa. |
| Actor token không khớp client đang xác thực | Từ chối hoặc xử lý theo policy delegation rõ ràng. |
| Subject token không có quyền chuyển tiếp | Từ chối exchange. |
| Token đầu ra có audience không đúng resource yêu cầu | Client không sử dụng token; ghi nhận lỗi provider/policy. |
| Token endpoint timeout | Không log token; retry theo backoff và semantics provider, tránh tạo exchange lặp không cần thiết. |
| Resource server nhận token audience sai | Từ chối request. |
| Resource server nhận đúng audience nhưng thiếu scope | Từ chối hành động. |
| Actor bị disable sau khi token được phát hành | Áp dụng revocation/introspection/TTL policy để giới hạn thời gian còn hiệu lực. |
| Delegation chain quá sâu | Từ chối theo giới hạn độ sâu. |

Token exchange không phải cơ chế sửa một token đầu vào không hợp lệ. Nếu subject token sai issuer, audience hoặc chữ ký, authorization server phải từ chối. Không đổi token lỗi thành token mới chỉ vì client gọi token endpoint bằng credential hợp lệ.

## Ví dụ policy cho từng tầng

Một policy minh họa có thể được mô tả như sau:

| Actor | Subject | Resource đích | Scope được phép | Điều kiện |
| --- | --- | --- | --- | --- |
| mobile-client | user-42 | Order API | order.create, order.read | User được phép thao tác trên tenant. |
| order-service | user-42 | Billing API | payment.initiate | Đơn hàng thuộc user/tenant và đang ở trạng thái cho phép thanh toán. |
| billing-service | user-42 | Ledger API | ledger.entry.create | Payment đã được xác thực và có transaction ID hợp lệ. |
| billing-service | user-42 | Refund API | Không cấp mặc định | Cần workflow refund và policy riêng. |
| order-service | user-42 | Admin API | Không cấp | Actor không có quyền delegation đến Admin API. |

Policy không chỉ dựa trên scope. Điều kiện nghiệp vụ như ownership, transaction state, amount limit, tenant và risk score có thể quyết định token exchange có được phép hay không. Scope là quyền ở mức API/action; resource server vẫn cần authorization trên từng đối tượng dữ liệu.

## Kiểm thử giới hạn quyền qua từng tầng

Kiểm thử phải chứng minh token được thu hẹp đúng, đồng thời các đường vòng đều bị từ chối.

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Token audience Order gửi đến Billing | Billing từ chối audience mismatch. |
| Order exchange sang Billing với scope được phép | Authorization server cấp token audience Billing và scope tối thiểu. |
| Order yêu cầu ledger.admin | Từ chối vì actor/subject không có quyền delegation. |
| Subject token đã hết hạn | Từ chối exchange. |
| Actor bị disable | Từ chối exchange mới; token cũ bị xử lý theo revoke/TTL policy. |
| Scope yêu cầu có quyền thừa | Không cấp quyền ngoài policy; response scope thực tế được kiểm tra. |
| Billing token gửi đến Ledger | Ledger từ chối audience mismatch. |
| Billing exchange sang Ledger với scope đúng | Cấp token audience Ledger và scope ledger.entry.create nếu policy cho phép. |
| Actor chain vượt độ sâu | Từ chối theo giới hạn delegation. |
| Token thiếu actor context khi policy yêu cầu | Từ chối. |
| Tenant trong subject token không khớp resource | Từ chối. |
| Token đầu ra bị sửa claim | Resource server từ chối chữ ký. |
| Grant bị revoke sau khi exchange | Resource server chặn theo SLA introspection/event/denylist/TTL đã thiết kế. |
| Token cache khác subject nhưng cùng audience/scope | Không dùng chung token giữa hai subject. |
| Client gửi actor header giả | Resource server bỏ qua hoặc từ chối header không tin cậy. |

Nên kiểm thử cả request đi qua gateway lẫn request trực tiếp đến backend. Backend phải tự xác minh token nếu nó có thể được gọi qua một đường khác. Kiểm thử concurrency, token cache, refresh và event thu hồi để bảo đảm quyền không được khôi phục từ trạng thái cũ.

## Bảng kiểm triển khai

| Nhóm | Câu hỏi cần xác nhận |
| --- | --- |
| Client identity | Mỗi service có client identity riêng và xác thực tại token endpoint không? |
| Subject | Subject token có hợp lệ và đại diện đúng người dùng/workload không? |
| Actor | Actor được xác thực độc lập và gắn với client đang exchange không? |
| Token exchange | Authorization server có hỗ trợ RFC 8693 và policy cụ thể cho client/resource không? |
| Audience | Mỗi token đầu ra có audience đúng service tiếp theo không? |
| Resource | Resource URI có được allowlist và ràng buộc theo client không? |
| Scope | Scope có được thu hẹp theo subject, actor, resource, tenant và business policy không? |
| Delegation | Có phân biệt delegation/impersonation và kiểm soát actor chain không? |
| Lifetime | Token đầu ra có TTL phù hợp và không được gia hạn quyền vô hạn qua nhiều hop không? |
| Token type | Có xác minh access token/opaque token theo đúng profile và không dùng ID token gọi API không? |
| Cache | Cache key có tách theo subject, actor, issuer, resource, scope và tenant không? |
| Revocation | Có xử lý token đã exchange khi subject/grant/actor bị thu hồi không? |
| Resource server | Mỗi API có tự xác minh issuer, audience, scope và quyền trên dữ liệu không? |
| Audit | Log có subject, actor, audience, scope và correlation ID mà không lưu token không? |
| Failure mode | Token đầu vào/actor/audience không hợp lệ có bị từ chối rõ ràng không? |

## Những lỗi thiết kế thường gặp

- **Chuyển tiếp nguyên token qua mọi tầng.** Dùng token exchange hoặc workload identity phù hợp để token có audience đúng cho từng resource.
- **Cho rằng token exchange tự động downscope.** Authorization server phải thực thi policy; client yêu cầu scope nhỏ không chứng minh token đã được thu hẹp.
- **Chỉ kiểm tra client authentication.** Client hợp lệ vẫn có thể yêu cầu resource hoặc scope ngoài quyền delegation; kiểm tra subject, actor và policy.
- **Nhầm subject với actor.** Giữ ngữ cảnh người dùng/workload ban đầu và service gọi trực tiếp để authorization và audit đúng.
- **Cho phép actor nâng scope.** Quyền đầu ra phải nằm trong quyền được subject, actor và resource policy cho phép.
- **Dùng client credentials khi cần user delegation.** Client credentials đại diện workload; token exchange phù hợp khi cần giữ subject context.
- **Dùng token exchange cho tác vụ hệ thống không cần subject.** Cân nhắc client credentials riêng, quyền hẹp cho workload.
- **Không ràng buộc audience.** Resource server từ chối token được phát hành cho service khác.
- **Không kiểm tra quyền nghiệp vụ.** Scope không thay thế ownership, tenant, transaction state và giới hạn dữ liệu.
- **Delegation chain không giới hạn.** Đặt giới hạn độ sâu, actor allowlist và policy cho từng hop.
- **Cache token quá rộng.** Phân vùng cache theo subject, actor, resource, scope và tenant.
- **Không xử lý thu hồi token đã exchange.** Dùng TTL, introspection, denylist hoặc revocation event để giới hạn thời gian token còn hiệu lực.
- **Tin actor/subject header từ caller.** Lấy danh tính từ token đã xác minh hoặc kênh nội bộ được bảo vệ.
- **Ghi raw token trong audit.** Chỉ ghi metadata và định danh an toàn.

Giới hạn quyền qua từng tầng dịch vụ đòi hỏi mỗi hop có token phù hợp với resource đích và hành động tối thiểu. Token Exchange theo RFC 8693 cho phép authorization server phát hành token mới dựa trên subject, actor, audience/resource và scope theo policy. Để tránh confused deputy và privilege escalation, authorization server phải xác minh cả client lẫn token đầu vào, giới hạn delegation; resource server phải kiểm tra issuer, audience, scope và quyền nghiệp vụ. Khi mỗi dịch vụ chỉ nhận credential dành cho chính nó, hệ thống giảm khả năng token bị chuyển tiếp sai đích và giữ được dấu vết ai đang hành động thay mặt ai.
