# Quyền thay đổi trong khi token còn hiệu lực

## Mục tiêu bài học

Sau bài học, người học có thể giải thích vì sao access token vẫn có thể hợp lệ về mật mã nhưng chứa quyền đã cũ; nhận diện các thay đổi như thu hồi role, khóa tài khoản, rút consent hoặc đổi quyền trên tài nguyên; lựa chọn cơ chế cập nhật quyết định authorization phù hợp; và thiết kế thời gian thu hồi quyền có thể dự đoán được cho API.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## Vì sao quyền có thể thay đổi khi token vẫn còn hiệu lực?

Access token được phát hành tại một thời điểm và phản ánh quyền mà authorization server đã cấp tại thời điểm đó. Với access token tự chứa như JWT, các claim về scope, role hoặc permission thường là ảnh chụp của trạng thái cấp quyền khi token được tạo. Sau khi phát hành, token có thể tiếp tục được chấp nhận đến `exp` nếu resource server chỉ xác minh chữ ký và các claim cục bộ.

Trong khi đó, quyền nghiệp vụ có thể thay đổi bất kỳ lúc nào:

- Quản trị viên gỡ một role hoặc permission khỏi tài khoản.
- Nhân viên chuyển phòng ban hoặc rời tổ chức.
- Tài khoản bị khóa sau khi phát hiện xâm nhập.
- Người dùng thu hồi consent hoặc ngắt kết nối ứng dụng.
- Client bị vô hiệu hóa hoặc workload không còn nhiệm vụ.
- Người dùng mất quyền sở hữu hoặc quyền truy cập một tài nguyên cụ thể.
- Chính sách thay đổi, ví dụ giảm hạn mức giao dịch hoặc giới hạn tenant.

Vì vậy, một token có thể đồng thời thỏa mãn hai điều kiện: chữ ký đúng, chưa hết hạn; nhưng quyền ghi trong token không còn phản ánh chính sách hiện tại. API phải phân biệt **token validity** với **authorization decision**.

## Token hợp lệ không đồng nghĩa request được phép

Việc xác minh access token trả lời các câu hỏi như token có do issuer tin cậy phát hành không, có dành cho API này không, còn hạn không và có bị sửa không. Quyết định authorization còn phải xét quyền hiện tại và ngữ cảnh request.

| Lớp kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
| Token validation | Credential có hợp lệ cho API này không? | Chữ ký, `iss`, `aud`, `exp`, `nbf`, loại token. |
| Token permission | Token được cấp scope/permission nào? | `invoices.read`, `invoices.approve`. |
| Current entitlement | Quyền hiện tại của chủ thể/client còn hiệu lực không? | Nhân viên còn thuộc nhóm phê duyệt không? |
| Resource policy | Chủ thể có quyền với tài nguyên cụ thể trong ngữ cảnh này không? | Hóa đơn thuộc tenant và đơn vị được phân công. |
| Business constraints | Hành động có đáp ứng điều kiện nghiệp vụ hiện tại không? | Hóa đơn chưa thanh toán, hạn mức chưa vượt ngưỡng. |

Một API chỉ kiểm tra chữ ký JWT và `exp` có thể chấp nhận quyền cũ đến khi token hết hạn. Điều đó có thể phù hợp với một số chức năng ít rủi ro, nhưng không đủ cho thao tác nhạy cảm cần thu hồi nhanh.

## Ví dụ quyền bị thu hồi giữa vòng đời token

Giả sử lúc 09:00, authorization server cấp access token có scope `payments.approve` và claim role `payment-approver`, hết hạn lúc 09:15. Lúc 09:05, quản trị viên phát hiện tài khoản bị xâm nhập và gỡ quyền phê duyệt.

Nếu Payments API chỉ xác minh chữ ký, audience và thời hạn của JWT, token vẫn có thể được chấp nhận đến 09:15. Người giữ token có thể tiếp tục thử phê duyệt giao dịch trong khoảng thời gian đó.

Hệ thống cần một cơ chế để API biết quyền đã thay đổi trước khi token hết hạn, hoặc giới hạn thời gian mà quyền cũ có thể được sử dụng. Mức độ cần thiết phụ thuộc rủi ro của hành động và yêu cầu vận hành.

## Các nguồn gây thay đổi quyền

| Thay đổi | Phạm vi ảnh hưởng | Câu hỏi API cần kiểm tra |
|---|---|---|
| Gỡ role/permission | Chủ thể hoặc workload | Role/permission hiện tại còn được gán không? |
| Khóa tài khoản | Danh tính người dùng | Tài khoản còn được phép hoạt động không? |
| Thu hồi consent/grant | Client và quyền delegated | Grant/token còn được authorization server chấp nhận không? |
| Vô hiệu hóa client | Ứng dụng/workload | Client còn được phép gọi API không? |
| Chuyển tenant/phòng ban | Phạm vi dữ liệu | Chủ thể còn thuộc tenant hoặc đơn vị của tài nguyên không? |
| Đổi quyền sở hữu tài nguyên | Một hoặc nhiều bản ghi | Quan hệ với tài nguyên còn đúng tại thời điểm request không? |
| Thay đổi policy | Nhóm hành động hoặc toàn hệ thống | Request có còn đáp ứng policy mới không? |

Không phải thay đổi nào cũng yêu cầu thu hồi toàn bộ token. Ví dụ, thay đổi quyền trên một hóa đơn có thể chỉ cần API kiểm tra lại quan hệ với hóa đơn đó. Ngược lại, tài khoản bị khóa hoặc client bị xâm phạm có thể cần chặn mọi request liên quan.

## Những cơ chế xử lý quyền thay đổi

Không có một cơ chế duy nhất phù hợp cho mọi hệ thống. Các lựa chọn thường được kết hợp:

1. Access token có thời hạn ngắn.
2. Introspection hoặc kiểm tra trạng thái token trực tuyến.
3. Sự kiện thu hồi và cache invalidation.
4. Denylist theo token ID hoặc token reference.
5. Authorization version hoặc entitlement version.
6. Kiểm tra policy hiện tại tại API đối với hành động nhạy cảm.

Các cơ chế này có độ trễ, chi phí và yêu cầu nhất quán khác nhau. Thiết kế cần xác định rõ thời gian tối đa mà quyền đã bị thu hồi vẫn có thể được chấp nhận.

## 1. Access token có thời hạn ngắn

Giảm thời hạn access token giúp giới hạn khoảng thời gian token cũ có thể được dùng nếu API không kiểm tra trạng thái trực tuyến. Ví dụ, token sống 5 phút sẽ tạo cửa sổ tồn tại của quyền cũ ngắn hơn token sống 60 phút.

Tuy nhiên, token ngắn hạn không tự thu hồi token ngay khi role bị gỡ. Nếu token còn hiệu lực 5 phút, API chỉ xác minh JWT cục bộ vẫn có thể chấp nhận quyền cũ trong phần thời gian còn lại.

Ưu điểm:

- Dễ triển khai với JWT tự chứa.
- Giới hạn thời gian phơi nhiễm khi token bị đánh cắp hoặc quyền thay đổi.
- Giảm phụ thuộc vào truy vấn trực tuyến ở mỗi request.

Đánh đổi:

- Client phải lấy token thường xuyên hơn.
- Tăng tải token endpoint và yêu cầu xử lý refresh hợp lý.
- Không phù hợp nếu đặt TTL quá ngắn so với độ trễ mạng, thời gian xử lý hoặc yêu cầu sẵn sàng.
- Không giải quyết tức thời việc thu hồi quyền.

Chọn TTL theo rủi ro, loại API và khả năng vận hành. Không có một con số cố định đúng cho mọi ứng dụng.

## 2. Token introspection và kiểm tra trạng thái trực tuyến

Với access token opaque hoặc kiến trúc cần biết trạng thái hiện tại, resource server có thể gọi introspection endpoint của authorization server theo RFC 7662. Endpoint trả thông tin về token, bao gồm `active` và các thuộc tính được provider hỗ trợ.

Ví dụ request khái niệm:

```http
POST /introspect HTTP/1.1
Host: identity.example.com
Authorization: Basic RESOURCE_SERVER_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

token=ACCESS_TOKEN_VALUE&token_type_hint=access_token
```

Ví dụ response:

```json
{
  "active": true,
  "client_id": "payments-api-client",
  "scope": "payments.read payments.approve",
  "sub": "user-82a1",
  "aud": "https://api.example.com/payments",
  "iss": "https://identity.example.com",
  "exp": 1796400000
}
```

Đây là dữ liệu minh họa. Resource server phải xác thực với introspection endpoint theo cấu hình được cấp, bảo vệ request và kiểm tra các thuộc tính cần thiết. `active: true` cho biết token đang được authorization server coi là active; API vẫn phải kiểm tra audience, scope và policy tài nguyên theo hợp đồng.

Nếu quyền hoặc grant bị thu hồi, authorization server có thể trả `active: false` trong lần introspection sau khi trạng thái được cập nhật. Cơ chế này cho phép API nhận biết token bị vô hiệu hóa mà không cần chờ `exp`.

### Đánh đổi của introspection

- Request API có thể cần thêm network call, làm tăng latency.
- Authorization server trở thành dependency về tính sẵn sàng và khả năng chịu tải.
- Cache kết quả introspection làm giảm tải nhưng tạo cửa sổ dữ liệu cũ.
- Cần xác định hành vi khi introspection timeout hoặc không truy cập được.

Với API nhạy cảm, có thể kiểm tra trực tuyến ở mỗi request hoặc dùng cache rất ngắn. Với API ít rủi ro, cache dài hơn có thể chấp nhận nếu giới hạn độ trễ thu hồi được công bố rõ.

## 3. Revocation endpoint

OAuth 2.0 Token Revocation theo RFC 7009 cho phép client yêu cầu authorization server thu hồi token. Tùy provider và loại token, việc thu hồi có thể làm token không còn được chấp nhận ở các lần kiểm tra trạng thái tiếp theo.

Ví dụ request:

```http
POST /revoke HTTP/1.1
Host: identity.example.com
Authorization: Basic CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

token=REFRESH_TOKEN_VALUE&token_type_hint=refresh_token
```

Thu hồi refresh token ngăn client tiếp tục dùng token đó để xin access token mới. Thu hồi access token có thể được hỗ trợ riêng theo provider. Đối với JWT tự chứa được API xác minh hoàn toàn cục bộ, việc authorization server ghi nhận revocation không tự động làm API biết token đã bị thu hồi. API cần introspection, denylist, sự kiện thu hồi hoặc cơ chế kiểm tra trạng thái khác để có hiệu lực sớm.

Không đồng nhất ba thao tác:

- Thu hồi refresh token.
- Thu hồi access token hoặc grant tại authorization server.
- Kết thúc local application session.

Chúng có thể được phối hợp nhưng có vòng đời và phạm vi khác nhau.

## 4. Sự kiện thu hồi và cache invalidation

Trong hệ thống phân tán, authorization server hoặc hệ thống IAM có thể phát sự kiện khi quyền thay đổi, ví dụ `user.disabled`, `client.revoked`, `grant.revoked` hoặc `role.removed`. Resource server nhận sự kiện và xóa cache hoặc đánh dấu token/subject không còn hợp lệ.

Luồng khái niệm:

```mermaid
flowchart LR
    A[Quản trị viên thu hồi role] --> B[IAM / Authorization Server]
    B --> C[Phát sự kiện quyền thay đổi]
    C --> D[Resource Server nhận sự kiện]
    D --> E[Xóa cache / cập nhật entitlement version]
    E --> F[Request tiếp theo kiểm tra quyền mới]
```

Sự kiện nên chứa định danh tham chiếu an toàn như subject, client, grant hoặc version; không gửi access token hay refresh token dạng rõ trong message. Kênh sự kiện phải xác thực nguồn phát, bảo vệ tính toàn vẹn, chống phát lại và có kiểm soát quyền tiêu thụ.

### Những vấn đề cần xử lý

- Sự kiện có thể đến trễ, trùng lặp hoặc sai thứ tự.
- Consumer có thể mất kết nối và bỏ lỡ sự kiện.
- Cache ở nhiều instance hoặc region có thể không được xóa đồng thời.
- Sự kiện có thể được xử lý thành công nhưng cache cục bộ vẫn còn dữ liệu cũ.

Do đó, cần idempotency, sequence/version, retry, dead-letter handling và cơ chế đồng bộ lại trạng thái đầy đủ. Với quyền nhạy cảm, không nên chỉ dựa vào một luồng sự kiện best-effort mà không có cách phát hiện sự kiện bị mất.

## 5. Denylist theo `jti` hoặc token reference

Nếu access token có claim `jti` duy nhất, resource server có thể duy trì denylist các token ID đã bị thu hồi. Khi nhận request, API xác minh token rồi kiểm tra `jti` có nằm trong danh sách chặn không.

Ví dụ payload JWT minh họa:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-82a1",
  "aud": "https://api.example.com/payments",
  "scope": "payments.read payments.approve",
  "jti": "token-9f31",
  "exp": 1796400000
}
```

Khi token `token-9f31` bị thu hồi, API ghi nhận ID đó vào denylist và từ chối request sử dụng token tương ứng.

Denylist cần lưu trạng thái ít nhất đến khi token hết hạn, có cơ chế đồng bộ giữa các instance và chống giả mạo message cập nhật. Nếu không có `jti` ổn định hoặc token opaque, có thể dùng token reference/hash phù hợp theo thiết kế; không lưu token dạng rõ trong danh sách.

Đánh đổi là kích thước danh sách, chi phí tra cứu và độ trễ đồng bộ. Denylist theo token chỉ xử lý token cụ thể; nếu muốn chặn mọi token của một chủ thể hoặc client, cần cơ chế theo subject/client/grant hoặc version.

## 6. Authorization version và entitlement version

Một hệ thống có thể gắn version vào trạng thái quyền của chủ thể hoặc client. Ví dụ, token được phát hành với claim `authz_ver=12`. Khi quyền thay đổi, IAM tăng version hiện tại lên `13`. API so sánh version trong token với version mới nhất của chủ thể.

```text
Access token: authz_ver = 12
Current entitlement record: authz_ver = 13

Decision: token chứa quyền theo snapshot cũ; từ chối hoặc tính lại authorization.
```

Cách này có thể chặn mọi token cũ của chủ thể mà không phải liệt kê từng `jti`. Tuy nhiên, API cần truy cập version hiện tại hoặc cache có invalidation đáng tin cậy. Nếu version được cache quá lâu, cửa sổ quyền cũ vẫn tồn tại.

Version phải được quản lý bởi nguồn có thẩm quyền; client không được tự tăng hoặc đặt version. Cần phân biệt version của profile, version của credential và version của quyền nếu chúng có vòng đời khác nhau.

## Kiểm tra quyền hiện tại tại API

Ngay cả khi token hợp lệ và scope còn hiệu lực, API vẫn cần kiểm tra quan hệ với tài nguyên và policy hiện tại. Ví dụ, `documents.read` không có nghĩa client được đọc mọi tài liệu; quyền còn phụ thuộc tenant, chủ sở hữu, phân loại dữ liệu và trạng thái chia sẻ.

Đối với thao tác nhạy cảm như chuyển tiền, cấp quyền quản trị hoặc xuất dữ liệu cá nhân, API có thể truy vấn entitlement/policy service ngay trước khi thực hiện. Quyết định cần dựa trên dữ liệu hiện hành và nên được kiểm tra trong cùng ranh giới transaction với thay đổi nghiệp vụ nếu có thể.

Ví dụ pseudocode:

```text
function approvePayment(request, accessToken):
    claims = validateAccessToken(accessToken)
    require claims.audience includes PAYMENTS_API
    require claims.scope includes "payments.approve"

    current = authorizationService.getCurrentEntitlements(
        subject = claims.subject,
        client = claims.client_id,
        resource = request.paymentId
    )

    require current.accountActive
    require current.canApprove(request.paymentId)
    require paymentPolicy.allows(request, current)

    executeApprovalAtomically(request.paymentId)
```

Pseudocode chỉ mô tả các lớp kiểm tra. API cần xử lý lỗi từ authorization service, bảo đảm request không bị TOCTOU (time-of-check to time-of-use) đối với thao tác quan trọng và ghi audit quyết định mà không lưu token.

## Chọn cơ chế theo mức rủi ro

| Mức rủi ro/chức năng | Thiết kế có thể phù hợp | Cần lưu ý |
|---|---|---|
| Đọc dữ liệu ít nhạy cảm | JWT TTL ngắn và kiểm tra scope/audience cục bộ. | Cửa sổ quyền cũ tối đa gần bằng TTL còn lại. |
| Đọc dữ liệu nội bộ có thay đổi role thường xuyên | TTL ngắn kết hợp introspection/cache ngắn hoặc version check. | Đặt giới hạn độ trễ thu hồi. |
| Thao tác thay đổi dữ liệu quan trọng | Token validation cộng kiểm tra entitlement/policy hiện tại. | Không chỉ dựa vào claim role trong JWT. |
| Giao dịch tài chính hoặc quản trị | Kiểm tra quyền trực tuyến, trạng thái tài khoản và điều kiện step-up phù hợp. | Có thể cần fail closed khi không xác minh được quyền hiện tại. |
| Client/workload bị xâm phạm | Vô hiệu hóa client/grant, phát sự kiện, chặn token và xoay credential. | Phối hợp authorization server, API và vận hành. |

Không phải request nào cũng cần gọi policy service. Nhưng hệ thống phải phân loại hành động theo rủi ro và xác định rõ độ trễ thu hồi tối đa có thể chấp nhận.

## Cache và consistency: đánh đổi giữa tốc độ và độ mới

Cache introspection hoặc entitlement giúp giảm latency và tải lên authorization server. Tuy nhiên, cache càng lâu thì API càng có thể sử dụng quyền cũ lâu hơn.

Ví dụ:

- Cache 30 giây: quyền bị thu hồi có thể tiếp tục được chấp nhận trong khoảng thời gian gần 30 giây nếu không có invalidation khác.
- Cache 5 phút: giảm số lần gọi authorization server nhưng tăng cửa sổ stale authorization.
- Không cache: trạng thái mới có thể được thấy nhanh hơn nhưng phụ thuộc vào độ sẵn sàng và latency của dịch vụ kiểm tra.

Các con số chỉ để minh họa. Cần tính cả thời gian truyền sự kiện, queue backlog, cache replication và clock skew khi đặt mục tiêu thu hồi.

Thiết kế tốt thường kết hợp:

- TTL cache ngắn cho dữ liệu quyền nhạy cảm.
- Push invalidation khi quyền thay đổi.
- Pull/reconciliation định kỳ để sửa cache nếu sự kiện bị mất.
- Version hoặc timestamp có nguồn thẩm quyền để tránh áp dụng sự kiện cũ ghi đè trạng thái mới.
- Fail closed cho thao tác rủi ro cao khi không thể xác minh trạng thái hiện tại.

## Fail open hay fail closed khi dịch vụ quyền bị lỗi?

Nếu introspection hoặc policy service không truy cập được, API phải có chính sách rõ ràng:

- **Fail closed:** từ chối hành động khi không thể xác minh quyền. Phù hợp với chuyển tiền, thay đổi quyền, dữ liệu nhạy cảm hoặc thao tác không thể đảo ngược.
- **Fail open có giới hạn:** tiếp tục dựa trên cache gần nhất trong một khoảng ngắn đã định trước. Chỉ cân nhắc với chức năng ít rủi ro và có kiểm soát tác động.

Không để timeout vô hạn hoặc mặc định cho phép mọi request khi authorization service lỗi. Cần timeout ngắn, circuit breaker, giới hạn retry và thông báo vận hành. Quyết định fail mode phải được ghi trong thiết kế bảo mật của API.

## Thu hồi token không giống thu hồi quyền trên tài nguyên

Giả sử người dùng vẫn có scope `documents.read`, nhưng một tài liệu được chuyển sang tenant khác. Không nhất thiết phải thu hồi toàn bộ access token. API có thể từ chối truy cập tài liệu đó bằng cách kiểm tra quan hệ tenant hiện tại.

Ngược lại, nếu tài khoản bị khóa, API có thể cần từ chối mọi request của subject đó ngay cả khi token có scope rộng và chưa hết hạn. Đây là lúc subject-level revocation hoặc entitlement version hữu ích.

Phân biệt:

- **Token revocation:** token/grant không còn được chấp nhận.
- **Permission revocation:** một quyền cụ thể bị gỡ.
- **Resource authorization change:** quan hệ giữa chủ thể và một tài nguyên thay đổi.
- **Session termination:** phiên cục bộ hoặc phiên OP bị kết thúc.

Chọn phạm vi thu hồi nhỏ nhất đáp ứng yêu cầu an toàn và nghiệp vụ. Thu hồi quá rộng có thể làm gián đoạn người dùng và các tích hợp không liên quan.

## ID token không phải nguồn quyền cho API

ID token xác nhận kết quả xác thực OIDC cho client và chứa claim về chủ thể. API nghiệp vụ cần access token dành cho audience của API. Không dùng ID token để gọi API hoặc lấy role từ ID token rồi mặc định đó là quyền hiện tại.

Ngay cả khi access token chứa claim role/permission, API cần biết claim đó được phát hành theo hợp đồng nào, cập nhật khi nào và có cần đối chiếu với nguồn quyền hiện tại hay không. Claim trong token là dữ liệu được issuer ký, nhưng có thể là snapshot đã cũ.

## Ví dụ: thu hồi quyền phê duyệt thanh toán

Một nhân viên có JWT access token với `payments.approve`, hết hạn sau 10 phút. Sau khi phát hiện tài khoản bị xâm nhập, quản trị viên gỡ quyền phê duyệt và khóa tài khoản.

Thiết kế có thể thực hiện:

1. IAM cập nhật trạng thái tài khoản và entitlement version.
2. Authorization server thu hồi grant/refresh token liên quan nếu chính sách yêu cầu.
3. IAM phát sự kiện `subject.disabled` và `permission.removed` có version.
4. Payments API xóa cache quyền của subject và cập nhật trạng thái chặn.
5. Request phê duyệt tiếp theo xác minh token, sau đó kiểm tra trạng thái subject/version hiện tại.
6. API từ chối request dù JWT còn hạn và chữ ký vẫn đúng.
7. Audit ghi subject, client, payment reference, policy version và lý do từ chối; không ghi token.

Nếu sự kiện bị trễ hoặc API đang mất kết nối với IAM, thao tác phê duyệt phải fail closed hoặc dùng trạng thái đã đồng bộ theo SLA rất chặt. Đối với chức năng đọc ít nhạy cảm, tổ chức có thể cho phép cache cũ trong khoảng ngắn đã đánh giá.

## Các lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Nghĩ JWT còn hạn thì quyền luôn còn | Role đã bị gỡ nhưng API vẫn chấp nhận claim cũ. | Kết hợp TTL, trạng thái trực tuyến hoặc policy hiện tại theo rủi ro. |
| Nghĩ revoke endpoint tự làm JWT local validation thất bại | API không gọi trạng thái trực tuyến vẫn có thể chấp nhận JWT. | Có introspection, denylist, version hoặc TTL ngắn. |
| Cache introspection quá lâu | Quyền đã thu hồi vẫn được chấp nhận trong cache window. | Đặt TTL theo mục tiêu thu hồi và hỗ trợ invalidation. |
| Chỉ dựa vào sự kiện push | Mất message khiến một instance giữ quyền cũ. | Có version, retry, dead-letter và reconciliation. |
| Dùng scope để thay thế kiểm tra tài nguyên | Token có quyền đọc nhưng truy cập nhầm tenant/bản ghi. | Kiểm tra ownership, tenant và policy trên từng tài nguyên. |
| Cho phép request khi policy service timeout | Hành động nhạy cảm có thể vượt quyền. | Fail closed cho hành động rủi ro cao; đặt timeout/retry có giới hạn. |
| Coi refresh token rotation là thu hồi access token ngay | Access token đã phát hành có thể vẫn hoạt động đến `exp` hoặc theo cơ chế khác. | Quản lý access token revocation riêng. |
| Dùng ID token để quyết định quyền API | Trộn xác thực người dùng với ủy quyền tài nguyên. | Dùng access token đúng audience và policy API. |

## Checklist thiết kế quyền thay đổi

- API đã phân biệt token validation với quyết định authorization hiện tại chưa?
- Có xác định loại thay đổi nào cần chặn ngay: khóa tài khoản, thu hồi grant, gỡ role hay đổi quyền tài nguyên không?
- TTL access token có phù hợp với thời gian thu hồi tối đa được yêu cầu không?
- API có hỗ trợ introspection hoặc trạng thái trực tuyến khi cần không?
- Cache có TTL rõ, invalidation và reconciliation không?
- Sự kiện thu hồi có xác thực nguồn, chống phát lại, xử lý trùng và sai thứ tự không?
- Có denylist theo `jti`/reference hoặc entitlement version cho trường hợp cần chặn nhanh không?
- API có kiểm tra audience, scope, tenant, ownership và policy nghiệp vụ không?
- Hành động rủi ro cao có kiểm tra quyền gần thời điểm thực thi không?
- Đã quyết định fail open/fail closed khi authorization service không sẵn sàng chưa?
- Có đo và cảnh báo độ trễ từ lúc quyền bị thu hồi đến lúc mọi API ngừng chấp nhận không?
- Log/audit có đủ để điều tra mà không lưu token hoặc credential dạng rõ không?
- Đã kiểm thử nhiều instance, nhiều region, cache stale và mất sự kiện chưa?

## Tự kiểm tra

1. Vì sao JWT có chữ ký hợp lệ và chưa hết hạn vẫn có thể chứa quyền đã cũ?
2. Token validity khác authorization decision ở điểm nào?
3. Access token TTL ngắn giới hạn rủi ro gì và không giải quyết được điều gì?
4. Introspection giúp API phát hiện token bị thu hồi như thế nào? Đánh đổi của nó là gì?
5. Vì sao revoke endpoint không bảo đảm API xác minh JWT cục bộ sẽ từ chối token ngay lập tức?
6. Denylist theo `jti` và entitlement version khác nhau như thế nào?
7. Vì sao sự kiện thu hồi cần version, idempotency và reconciliation?
8. Khi policy service không truy cập được, trường hợp nào nên fail closed?
9. Vì sao scope `documents.read` không tự cho phép đọc mọi tài liệu?
10. Phân biệt token revocation, permission revocation và resource authorization change.

Quyền có thể thay đổi nhanh hơn vòng đời của access token. Hãy xác định rõ độ trễ thu hồi mà từng API có thể chấp nhận, rồi kết hợp thời hạn token, introspection, invalidation, version và kiểm tra policy hiện tại theo mức rủi ro. Một request chỉ nên được chấp nhận khi token hợp lệ, quyền còn hiệu lực và hành động phù hợp với tài nguyên cùng chính sách tại thời điểm thực thi.
