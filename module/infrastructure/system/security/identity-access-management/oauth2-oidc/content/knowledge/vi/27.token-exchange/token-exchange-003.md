# Delegation khác impersonation

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, một dịch vụ thường cần gọi API khác để hoàn thành yêu cầu bắt nguồn từ người dùng. Ví dụ, ứng dụng quản lý đơn hàng nhận yêu cầu của nhân viên rồi gọi dịch vụ hóa đơn. Dịch vụ hóa đơn cần biết **người dùng nào là chủ thể của hành động** và **dịch vụ nào đang thực hiện lời gọi**. Hai danh tính này liên quan nhưng không giống nhau.

**Delegation (ủy quyền thay mặt)** giữ được sự phân biệt giữa subject và actor: subject là người hoặc workload mà quyền đang được đại diện; actor là dịch vụ thực sự thực hiện hành động thay mặt subject. **Impersonation (mạo danh theo ủy quyền)** khiến token đích thể hiện danh tính subject như thể requester đang hành động dưới danh tính đó, trong khi danh tính actor có thể không được thể hiện rõ trong token đích. Impersonation chỉ được dùng khi authorization server policy cho phép rõ ràng, vì nó làm giảm khả năng phân biệt ai thực sự thực hiện hành động.

OAuth 2.0 Token Exchange theo RFC 8693 cung cấp giao thức để đổi một security token lấy token khác, có thể thay đổi audience, scope hoặc ngữ cảnh subject/actor theo policy. RFC định nghĩa cách trao đổi token và các claim liên quan; nó không tự cấp quyền delegation hoặc impersonation cho mọi client. Authorization server phải xác minh token đầu vào, quan hệ giữa subject và actor, tài nguyên đích và policy trước khi phát hành token mới.

Phạm vi bài học là bảo mật OAuth 2.0 và OpenID Connect ở cấp giao thức, kiến trúc và vận hành cho ứng dụng web, mobile và dịch vụ. Các nguyên tắc này áp dụng độc lập với ngôn ngữ lập trình; không yêu cầu framework Java, Spring hoặc Spring Security.

## 1. Subject và actor là hai vai trò khác nhau

- **Subject:** chủ thể mà token đại diện hoặc chủ thể mà hành động được thực hiện thay mặt. Trong luồng delegated user access, subject thường là người dùng.
- **Actor:** ứng dụng, dịch vụ hoặc workload thực sự thực hiện hành động nhân danh subject.
- **Client:** OAuth client gửi yêu cầu đến authorization server. Client có thể cũng là actor, nhưng cần xác định theo semantics của hệ thống.
- **Resource server:** API nhận token đích và thực thi quyền.
- **Authorization server:** xác minh token đầu vào, đánh giá policy và phát hành token mới.

Ví dụ: nhân viên Linh yêu cầu tạo hóa đơn. user-42 là subject; orders-service là actor; billing-api là resource server. Billing API cần biết cả người dùng có liên quan và dịch vụ đang gọi để áp dụng policy, audit và giới hạn quyền.

Không suy ra subject từ tên service hoặc client_id. Cũng không coi actor là subject chỉ vì actor có credential hợp lệ. Mỗi vai trò cần nguồn danh tính được xác minh.

## 2. Delegation là gì?

Delegation cho phép actor thực hiện một tập hành động thay mặt subject trong phạm vi được cấp. Token đích giữ được sự phân biệt giữa hai bên, để resource server có thể kiểm tra cả quyền của subject và quyền/điều kiện của actor.

Ví dụ:

- Người dùng yêu cầu ứng dụng xuất báo cáo; report-service gọi analytics-api thay mặt người dùng.
- Nhân viên yêu cầu tạo hóa đơn; orders-service gọi billing-api thay mặt nhân viên.
- Một API gateway chuyển tiếp yêu cầu đã xác thực đến dịch vụ chuyên biệt với token giới hạn audience và scope.

Delegation không có nghĩa actor được thừa hưởng mọi quyền của subject. Authorization server có thể giới hạn quyền theo giao của policy: subject được phép làm gì, actor được phép làm gì, resource đích chấp nhận gì và ngữ cảnh hiện tại có đáp ứng điều kiện hay không.

Token delegated nên giữ actor có thể nhận diện được. Khi audit, hệ thống cần trả lời được “ai là người liên quan?” và “dịch vụ nào đã thực hiện?”.

## 3. Impersonation là gì?

Impersonation cho phép một client được ủy quyền hành động như subject. Trong mô hình này, token đích có thể thể hiện subject mà không thể hiện actor rõ ràng trong dữ liệu token mà resource server nhận được. Vì vậy, downstream service có thể xử lý request như đến trực tiếp từ subject.

Impersonation có thể cần trong một số hệ thống cũ hoặc tích hợp có hợp đồng rõ ràng, nhưng rủi ro cao hơn nếu audit và policy không lưu lại actor ở nơi đáng tin cậy. Nếu actor bị che khuất, điều tra sự cố có thể không xác định được dịch vụ nào đã thực hiện thao tác.

Nếu sản phẩm buộc phải hỗ trợ impersonation:

- Chỉ cho phép role/service chuyên biệt và được phê duyệt.
- Ràng buộc subject, resource, action và thời gian.
- Bắt buộc lý do hoặc ticket tham chiếu nếu phù hợp.
- Ghi actor thực tế vào audit log bất biến hoặc hệ thống audit tin cậy.
- Hiển thị trạng thái impersonation trong giao diện quản trị nếu có người vận hành tương tác.
- Không để token impersonated tồn tại lâu hoặc dùng cho API ngoài phạm vi.
- Có cơ chế kết thúc và thu hồi phiên impersonation.

Không coi impersonation là cách đơn giản để “chuyển user ID”. Nó là một quyền đặc biệt có thể làm mất ranh giới giữa actor và subject.

## 4. So sánh delegation và impersonation

| Tiêu chí | Delegation | Impersonation |
|---|---|---|
| Subject | Được giữ như chủ thể được đại diện | Token đích thường thể hiện subject như danh tính hành động |
| Actor | Được biểu diễn riêng, ví dụ qua claim act | Có thể không hiện diện trong token đích |
| Downstream nhìn thấy | Có thể phân biệt subject và actor | Có thể chỉ thấy subject |
| Audit | Có thể ghi cả subject và actor từ token | Cần audit ngoài token hoặc context đáng tin để giữ actor |
| Phân quyền | Có thể kết hợp quyền subject và actor | Dễ bị hiểu nhầm thành toàn bộ quyền của subject |
| Rủi ro chính | Actor được cấp quyền vượt phạm vi delegation | Mất dấu actor, confused deputy và khó truy vết |
| Sử dụng | Phù hợp khi cần minh bạch chuỗi dịch vụ | Chỉ dùng khi semantics và policy yêu cầu rõ |

Tên gọi trong từng sản phẩm có thể khác nhau. Điều cần kiểm tra là token đích biểu diễn subject và actor như thế nào, resource server có thể phân biệt họ không và audit giữ được thông tin gì.

RFC 8693 không định nghĩa một tham số request phổ quát như mode=delegation hoặc mode=impersonation. Authorization server xác định semantics của token được phát hành dựa trên token đầu vào, client registration, policy và profile được triển khai. Client phải dựa vào hợp đồng đã thống nhất, không tự chọn semantics bằng một tham số tùy ý.

## 5. Token Exchange theo RFC 8693

Token Exchange cho phép client gửi một token hiện có đến token endpoint để yêu cầu token mới. Token mới có thể có token type, audience, resource, scope hoặc actor context khác, tùy policy của authorization server.

Grant type được định danh bằng:

~~~text
urn:ietf:params:oauth:grant-type:token-exchange
~~~

Một request thường có các tham số:

| Tham số | Vai trò |
|---|---|
| grant_type | Chỉ định Token Exchange grant |
| subject_token | Token đại diện subject |
| subject_token_type | Loại của subject token |
| actor_token | Token đại diện actor nếu có |
| actor_token_type | Loại của actor token nếu có |
| requested_token_type | Loại token đích client muốn nhận |
| audience | Định danh bên nhận token nếu được hỗ trợ |
| resource | Resource đích theo cơ chế resource indicator nếu được hỗ trợ |
| scope | Scope client yêu cầu cho token đích |

Authorization server xác minh token đầu vào, client gọi token endpoint, quan hệ subject/actor và policy. Việc gửi subject_token hoặc actor_token không tự chứng minh client được phép sử dụng chúng.

actor_token là tham số tùy chọn trong giao thức. Nếu không có actor token, authorization server phải áp dụng semantics đã định nghĩa cho client/requester; không được tự suy diễn một actor khác từ dữ liệu do caller gửi. Client và actor có thể là cùng một thành phần, nhưng hệ thống phải quy định rõ quan hệ đó.

## 6. Ví dụ Token Exchange request

Ví dụ sau minh họa một dịch vụ đổi access token của người dùng lấy token đích dành cho billing-api, đồng thời cung cấp actor token của chính dịch vụ:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_AUTHENTICATION

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=USER_ACCESS_TOKEN&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
actor_token=ORDERS_SERVICE_TOKEN&
actor_token_type=urn:ietf:params:oauth:token-type:access_token&
requested_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=billing-api&
scope=invoices.create
~~~

Đây là ví dụ khái niệm; provider có thể yêu cầu client authentication khác, resource identifier, token type hoặc tham số riêng. Client không được gửi token qua URL/query string. Tất cả token và credential phải được bảo vệ trên HTTPS và redaction khỏi log.

Authorization server phải kiểm tra ORDERS_SERVICE_TOKEN thực sự đại diện actor được phép hoạt động với subject tương ứng. Nếu actor token thuộc một dịch vụ khác hoặc audience không phù hợp, request cần bị từ chối.

## 7. Ví dụ Token Exchange response

Một response có thể có dạng:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "DOWNSTREAM_ACCESS_TOKEN",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "invoices.create"
}
~~~

issued_token_type cho biết loại token được phát hành. access_token là token đích mà client gửi đến resource server. Cấu trúc claim bên trong phụ thuộc token format và profile của issuer.

Token đích nên được giới hạn theo audience/resource, scope và thời hạn cần thiết. Không mặc định token mới có quyền rộng bằng subject token hoặc actor token. Authorization server có thể downscope hoặc từ chối nếu policy không cho phép.

## 8. Biểu diễn actor trong JWT bằng claim act

RFC 8693 định nghĩa claim act để biểu diễn actor trong JWT. Claim này là một JSON object; trường sub bên trong xác định actor. Ví dụ minh họa:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": "billing-api",
  "scope": "invoices.create",
  "act": {
    "sub": "orders-service"
  },
  "exp": 1790000000
}
~~~

Trong ví dụ này:

- sub ở cấp token là subject user-42.
- act.sub là actor orders-service.
- aud giới hạn token cho billing-api.
- scope giới hạn thao tác được cấp.

Resource server phải xác minh chữ ký, issuer, audience, thời hạn và profile trước khi tin bất kỳ claim nào. Không chấp nhận act từ HTTP header do caller tự gửi hoặc từ payload JWT chưa xác minh.

Không phải mọi token delegated đều bắt buộc có đúng cấu trúc minh họa này; phải tuân thủ profile và hợp đồng issuer đã cấu hình. Nếu issuer không cung cấp actor claim, API không được tự suy ra actor từ client-supplied header.

## 9. Claim may_act và giới hạn quyền trở thành actor

RFC 8693 cũng định nghĩa claim may_act để biểu thị một party được phép trở thành actor thay mặt subject theo policy. Ví dụ khái niệm:

~~~json
{
  "sub": "user-42",
  "may_act": {
    "sub": "orders-service"
  }
}
~~~

Claim này không có nghĩa bất kỳ client nào tự khai báo orders-service đều được phép delegation. Authorization server phải xác minh token chứa claim, nguồn phát hành, subject, actor được yêu cầu và các policy khác.

may_act có thể giúp diễn đạt quyền delegation đã được cấp, nhưng không thay thế kiểm tra audience, scope, thời hạn, tenant hoặc trạng thái tài khoản. Nếu policy cần giới hạn actor theo resource hay action, authorization server phải áp dụng các ràng buộc đó khi phát hành token đích.

Không tin may_act trong token chưa xác minh hoặc trong dữ liệu do client tự gửi. Claim chỉ có ý nghĩa khi nằm trong token được xác minh theo issuer tin cậy và được diễn giải đúng profile.

## 10. Delegation chain qua nhiều dịch vụ

Trong hệ thống nhiều tầng, một actor có thể yêu cầu dịch vụ tiếp theo thực hiện hành động, rồi dịch vụ đó gọi dịch vụ khác. Ví dụ:

~~~mermaid
flowchart LR
    U[User: user-42] --> A[orders-service]
    A --> B[billing-service]
    B --> C[ledger-api]
    A -. subject=user-42, actor=orders-service .-> B
    B -. subject=user-42, actor=billing-service .-> C
~~~

Một delegation chain cần giữ rõ subject gốc và actor hiện tại theo semantics của token. RFC 8693 cho phép biểu diễn actor lồng nhau trong act để thể hiện chuỗi delegation, nhưng hệ thống cần xác định cách diễn giải và giới hạn độ sâu.

Ví dụ token đích ở ledger-api có thể biểu diễn subject là user-42, actor hiện tại là billing-service, đồng thời lồng actor trước đó là orders-service. Cách biểu diễn chính xác cần theo RFC và profile issuer; không tự tạo cấu trúc tùy ý rồi kỳ vọng mọi resource server hiểu giống nhau.

Càng nhiều tầng delegation, càng cần giới hạn chain length, audience, scope và thời hạn. Không để service tự tạo actor chain hoặc chèn actor giả mà không có token đầu vào chứng minh.

## 11. Impersonation làm thay đổi cách downstream nhìn subject

Trong impersonation, token đích có thể được phát hành như thể client đang hành động dưới danh tính subject. Ví dụ, một công cụ hỗ trợ được cấp quyền impersonate user-42 để tái hiện lỗi trong phạm vi hỗ trợ.

Nếu token đích chỉ chứa sub=user-42 mà không có actor context, downstream có thể ghi nhận thao tác như do user-42 thực hiện. Đây là rủi ro audit nghiêm trọng nếu hệ thống không ghi actor ở một nơi khác.

Nếu sản phẩm buộc phải hỗ trợ impersonation:

- Chỉ cho phép role/service chuyên biệt và được phê duyệt.
- Ràng buộc subject, resource, action và thời gian.
- Bắt buộc lý do hoặc ticket tham chiếu nếu phù hợp.
- Ghi actor thực tế vào audit log bất biến hoặc hệ thống audit tin cậy.
- Hiển thị trạng thái impersonation trong giao diện quản trị nếu có người vận hành tương tác.
- Không để token impersonated tồn tại lâu hoặc dùng cho API ngoài phạm vi.
- Có cơ chế kết thúc và thu hồi phiên impersonation.

Không coi impersonation là cách đơn giản để “chuyển user ID”. Nó là một quyền đặc biệt có thể làm mất ranh giới giữa actor và subject.

## 12. Authorization server phải kiểm tra gì?

Trước khi phát hành token đích, authorization server cần đánh giá ít nhất:

1. Client đã xác thực và được phép dùng Token Exchange grant chưa?
2. Subject token có chữ ký/trạng thái hợp lệ, issuer và audience được chấp nhận không?
3. Subject có còn active và có quyền thực hiện loại hành động được yêu cầu không?
4. Actor token có hợp lệ và đại diện đúng actor không?
5. Actor có được phép hành động thay mặt subject không?
6. Quan hệ actor-subject có bị giới hạn bởi tenant, organization hoặc resource không?
7. Audience/resource đích có được phép không?
8. Scope yêu cầu có nằm trong quyền tối đa được cấp không?
9. Token type đích có được client và resource server hỗ trợ không?
10. Có yêu cầu MFA, consent, approval hoặc step-up nào cần thỏa mãn không?

Nếu bất kỳ điều kiện bắt buộc nào không đạt, authorization server phải từ chối. Không phát hành token chỉ vì client đã gửi một subject token có chữ ký hợp lệ.

## 13. Downscoping và giới hạn token đích

Token exchange thường được dùng để giảm quyền trước khi gọi downstream service. Ví dụ subject token có scope orders.read orders.write invoices.create, nhưng billing-api chỉ cần invoices.create. Token đích chỉ nên chứa scope cần thiết.

Các giới hạn nên xét:

- Audience/resource chỉ đến API đích.
- Scope chỉ gồm thao tác cần thực hiện.
- Thời hạn ngắn, phù hợp với tác vụ.
- Subject và actor được giữ đúng semantics.
- Tenant hoặc resource cụ thể được giới hạn nếu policy hỗ trợ.
- Sender constraint như mTLS hoặc DPoP nếu hệ thống yêu cầu.

Không mặc định token đích được kế thừa toàn bộ quyền từ token đầu vào. Cũng không cho client tăng scope bằng cách gửi thêm tham số scope trong token exchange request. Authorization server quyết định quyền được cấp.

## 14. Không nhầm Token Exchange với đăng nhập người dùng

Token Exchange không phải một màn hình đăng nhập và không chứng minh người dùng vừa nhập mật khẩu. Subject token có thể đại diện một user, workload hoặc loại security principal khác tùy profile. Actor token có thể đại diện một service hoặc client.

Nếu ứng dụng cần xác thực người dùng qua OIDC, cần thực hiện OIDC flow phù hợp như Authorization Code Flow với PKCE cho native/public client. Sau đó, hệ thống có thể dùng Token Exchange để lấy token đích cho downstream API theo policy.

Không dùng token đích từ Token Exchange làm bằng chứng rằng người dùng đã thực hiện một lần đăng nhập mới. Không tự thêm ID token vào flow chỉ để tạo cảm giác có user authentication; phải tuân thủ token type và semantics của issuer.

## 15. Rủi ro confused deputy và privilege escalation

Confused deputy xảy ra khi một dịch vụ có quyền rộng bị caller khiến nó dùng quyền đó sai mục đích. Trong delegation, actor có thể bị lợi dụng để xin token đích với quyền lớn hơn quyền mà subject hoặc actor được phép.

Ví dụ, orders-service chỉ được tạo hóa đơn cho đơn hàng của tenant mình, nhưng attacker thay order ID hoặc tenant ID để yêu cầu token exchange đến billing-api với scope rộng hơn.

Biện pháp kiểm soát:

- Xác minh subject và actor riêng biệt.
- Ràng buộc actor-subject theo policy.
- Kiểm tra tenant/resource ở authorization server và resource server.
- Downscope và giới hạn audience.
- Không tin tenant, subject hoặc actor từ header do caller gửi.
- Không cho actor tự chọn issuer hoặc resource URL tùy ý.
- Kiểm tra lại quyền trên object ở downstream API.
- Giới hạn delegation chain và thời hạn token.
- Audit cả subject, actor, client, audience, scope và transaction ID.

Token exchange không thay thế authorization tại resource server. Downstream vẫn phải kiểm tra token và quyền trên tài nguyên cụ thể.

## 16. Token type, issuer và audience phải rõ ràng

Token exchange có thể nhận nhiều loại security token, nhưng authorization server chỉ nên chấp nhận token type được cấu hình. subject_token_type và actor_token_type mô tả loại token đầu vào; chúng không làm token trở nên đáng tin.

Các kiểm tra cần có:

- Issuer thuộc trust configuration.
- Token type được phép trong grant.
- Audience của token đầu vào phù hợp với mục đích trao đổi.
- Token chưa hết hạn và chưa bị thu hồi theo policy.
- Client có quyền trao đổi token đó.
- Actor token đại diện actor đã đăng ký/được ủy quyền.
- Token đích có audience đúng resource server.

Không chuyển token từ issuer tùy ý vào token endpoint. Không chấp nhận ID token làm subject token chỉ vì nó là JWT; phải có profile và policy cho phép rõ ràng. Không gửi token đích đến API khác audience.

## 17. Audit và khả năng truy vết

Với delegation, audit cần giữ được cả subject và actor. Một event có thể ghi:

| Trường | Ví dụ |
|---|---|
| subject | user-42 |
| actor | orders-service |
| client_id | orders-service-client |
| audience | billing-api |
| scope | invoices.create |
| resource reference | invoice-request-991 |
| decision | allow hoặc deny |
| token exchange ID | correlation reference |
| policy version | phiên bản policy được áp dụng |
| timestamp | thời điểm quyết định |

Không ghi access token, refresh token, subject token hoặc actor token thô. Dùng correlation ID hoặc fingerprint an toàn để liên kết các sự kiện giữa authorization server và resource server.

Với impersonation, nếu actor không có trong token đích, audit phải lấy actor từ context phía authorization server hoặc một kênh nội bộ đã xác thực. Nếu không thể truy vết actor, không nên bật impersonation cho thao tác nhạy cảm.

## 18. Thu hồi và kết thúc delegation

Token đích có thể tồn tại sau khi subject hoặc actor thay đổi trạng thái. Hệ thống cần xác định cách thu hồi:

- Thu hồi subject grant hoặc token family.
- Thu hồi credential/permission của actor.
- Vô hiệu hóa quan hệ delegation.
- Hết hạn token đích nhanh.
- Introspection hoặc denylist tại resource server nếu cần thu hồi gần thời gian thực.
- Hủy job hoặc session phát sinh từ delegation đã bị thu hồi.

Không giả định thu hồi subject token tự động thu hồi mọi token đích đã phát hành. Với JWT access token tự chứa, resource server có thể tiếp tục chấp nhận đến exp nếu không kiểm tra trạng thái thu hồi. Cần thiết kế thời hạn, introspection và propagation phù hợp.

## 19. Lỗi thường gặp trong Token Exchange

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Không phân biệt subject và actor | Audit sai, quyền bị gán nhầm | Xác định semantics và claim riêng |
| Actor được cấp toàn bộ quyền subject | Privilege escalation | Downscope và kiểm tra policy hai phía |
| Dùng impersonation để đơn giản hóa tích hợp | Mất dấu actor | Ưu tiên delegation hoặc audit actor độc lập |
| Tin actor/subject từ header | Giả mạo danh tính | Lấy từ token đã xác minh |
| Không giới hạn audience | Token dùng được ở API ngoài dự kiến | Ràng buộc audience/resource |
| Token đích có TTL dài | Tăng thời gian khai thác | TTL ngắn và revoke policy |
| Không giới hạn delegation chain | Chuỗi actor khó kiểm toán | Giới hạn độ sâu và xác minh từng mắt xích |
| Coi token exchange là user login | Sai ngữ nghĩa xác thực | Dùng OIDC flow cho login |
| Không audit exchange | Khó điều tra hành động downstream | Ghi subject, actor, scope, audience và decision |

## 20. Ví dụ tổng hợp: orders-service gọi billing-api thay mặt nhân viên

Nhân viên user-42 đăng nhập vào ứng dụng và được cấp access token dành cho orders-api. Ứng dụng gửi yêu cầu tạo hóa đơn. orders-service xác minh token, kiểm tra nhân viên có quyền tạo hóa đơn cho đơn hàng tương ứng và xác định tác vụ cần gọi billing-api.

orders-service xác thực chính nó với authorization server, gửi subject token của user-42 cùng actor token đại diện orders-service, yêu cầu token đích cho audience billing-api và scope invoices.create.

Authorization server xác minh cả hai token, kiểm tra service có được phép hành động thay mặt user-42 trong tenant và resource tương ứng không, sau đó phát hành token đích có subject user-42 và actor orders-service. billing-api xác minh token, kiểm tra audience/scope và kiểm tra đơn hàng/hóa đơn thuộc tenant phù hợp. Audit ghi cả subject lẫn actor.

Nếu hệ thống dùng impersonation, billing-api có thể chỉ thấy subject user-42. Khi đó, authorization server và audit pipeline phải giữ actor orders-service một cách đáng tin cậy. Nếu không thể làm điều đó, delegation minh bạch là lựa chọn dễ kiểm soát hơn.

## 21. Checklist thiết kế delegation và impersonation

Trước khi triển khai Token Exchange, hãy xác nhận:

- [ ] Đã định nghĩa rõ subject, actor, client và resource server.
- [ ] Đã xác định token đích biểu diễn subject/actor theo semantics nào.
- [ ] Client được xác thực và được phép dùng Token Exchange grant.
- [ ] Subject token và actor token được xác minh theo issuer, audience, expiry và token type.
- [ ] Authorization server kiểm tra quan hệ actor-subject và policy delegation.
- [ ] act và may_act chỉ được tin sau khi token chứa chúng đã được xác minh.
- [ ] Audience/resource và scope của token đích được giới hạn tối thiểu.
- [ ] Token đích có TTL phù hợp và quy trình revocation rõ.
- [ ] Resource server vẫn kiểm tra quyền trên object, tenant và action.
- [ ] Delegation chain có giới hạn độ sâu và semantics nhất quán.
- [ ] Impersonation chỉ được bật cho use case, client, subject và action được phê duyệt.
- [ ] Audit giữ được subject, actor, client, audience, scope, decision và correlation ID.
- [ ] Không ghi token thô hoặc credential vào log.
- [ ] Có kiểm thử actor không được phép, subject bị khóa, sai tenant, sai audience, scope tăng quyền, token hết hạn và chain quá sâu.
- [ ] Có quy trình thu hồi khi subject, actor hoặc quan hệ delegation thay đổi.

## 22. Những điểm cần ghi nhớ

- Subject là chủ thể được đại diện; actor là bên thực sự hành động thay mặt.
- Delegation giữ phân biệt subject và actor; impersonation có thể khiến downstream chỉ thấy subject.
- RFC 8693 định nghĩa giao thức Token Exchange và claim liên quan; authorization server policy quyết định ai được trao đổi token và quyền nào được cấp.
- subject_token và actor_token là đầu vào cần xác minh; sự hiện diện của chúng không tự cấp quyền.
- act biểu diễn actor trong JWT; may_act có thể biểu diễn party được phép trở thành actor theo policy.
- Token đích cần audience, scope và thời hạn tối thiểu.
- Token Exchange không phải OIDC login và không tự chứng minh người dùng vừa xác thực.
- Downstream API vẫn phải xác minh token và kiểm tra quyền trên resource cụ thể.
- Impersonation cần audit actor ở một kênh tin cậy nếu actor không hiện diện trong token đích.
- Thu hồi subject token không nhất thiết tự động thu hồi mọi token đích đã phát hành.

Khi một dịch vụ cần gọi API thay mặt người dùng, hãy giữ câu trả lời cho hai câu hỏi riêng biệt: **quyền đang được đại diện cho ai (subject)** và **ai thực sự thực hiện lời gọi (actor)**. Delegation giúp duy trì cả hai danh tính trong chuỗi xử lý; impersonation chỉ phù hợp khi semantics, phạm vi và audit được kiểm soát rõ ràng.
