# Kiểm chứng quyền đã mất tại resource server

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Thu hồi token**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Khi Authorization Server thu hồi token hoặc grant, resource server (RS) cần biết quyền truy cập đó không còn hiệu lực để từ chối request tiếp theo. Đây là vấn đề quan trọng vì access token có thể vẫn tồn tại ở client, cache hoặc log sau khi quyền đã bị thu hồi. Một JWT tự chứa có thể vẫn có chữ ký hợp lệ và chưa đến `exp`, nhưng điều đó không chứng minh grant vẫn còn hoạt động hoặc subject vẫn được phép truy cập tài nguyên.

RS cần kết hợp hai nhóm kiểm tra:

- **Token/grant status**: token hoặc authorization grant còn active theo trạng thái mà Authorization Server quản lý không?
- **Current authorization policy**: subject còn quyền thực hiện action trên resource cụ thể trong tenant và bối cảnh hiện tại không?

Introspection, denylist, tra cứu trạng thái grant và cơ chế phát sự kiện có thể giúp RS nhận biết quyền đã bị thu hồi. Cách triển khai cần cân bằng độ trễ thu hồi, khả năng sẵn sàng, chi phí gọi Authorization Server và yêu cầu nhất quán của nghiệp vụ.

Sau bài học, người học có thể:

- Giải thích vì sao xác minh chữ ký JWT không đủ để phát hiện mọi trường hợp quyền đã bị thu hồi.
- Dùng OAuth Token Introspection để kiểm tra trạng thái token khi phù hợp.
- Thiết kế denylist hoặc tra cứu trạng thái token/grant cho JWT tự xác minh.
- Hiểu ảnh hưởng của cache, event propagation và độ trễ đồng bộ đến thời điểm chặn truy cập.
- Phân biệt token inactive với token active nhưng thiếu quyền trên resource cụ thể.
- Thiết kế hành vi fail-closed, giám sát và kiểm thử sau khi quyền bị thu hồi.

## Vì sao resource server phải kiểm tra lại quyền?

Access token được cấp tại một thời điểm. Sau đó, trạng thái có thể thay đổi:

- Người dùng rút consent hoặc authorization grant bị thu hồi.
- Quản trị viên khóa tài khoản hoặc loại người dùng khỏi tổ chức/tenant.
- Service account bị disable hoặc workload ngừng hoạt động.
- Client credential bị lộ và bị thu hồi.
- Quyền truy cập vào một resource bị gỡ, resource chuyển trạng thái hoặc ACL thay đổi.
- Authorization Server phát hiện refresh token reuse hoặc hành vi rủi ro và thu hồi token family/grant.

RS không thể giả định quyền tại thời điểm token được phát hành vẫn còn nguyên trong suốt thời hạn token. Chữ ký JWT chứng minh token được ký bởi bên giữ khóa tương ứng và nội dung không bị sửa sau khi ký; nó không tự cập nhật khi quyền hoặc grant bị thu hồi sau đó.

### Ba câu hỏi độc lập

| Câu hỏi | Ví dụ kiểm tra | Kết quả cần có |
|---|---|---|
| Token có hợp lệ về mật mã và thời gian không? | Chữ ký, issuer, audience, `exp`, `nbf` | Token đúng nguồn, đúng API và còn trong thời hạn. |
| Token/grant còn active không? | Introspection, trạng thái grant, denylist hoặc sự kiện thu hồi | Không bị thu hồi, disable hoặc đánh dấu không còn hiệu lực. |
| Request có được phép không? | Scope, role, tenant, ownership, resource state và policy | Subject được thực hiện action cụ thể trên resource cụ thể. |

Một request chỉ được phép khi tất cả kiểm tra bắt buộc đều đạt. Token active không đồng nghĩa người gọi có quyền đọc mọi bản ghi; ngược lại, quyền nghiệp vụ không thể làm một token đã hết hạn hoặc bị thu hồi trở nên hợp lệ.

## Authorization Server là nguồn trạng thái token/grant

Authorization Server quản lý authorization grant, refresh token và các trạng thái liên quan. Resource server thường không giữ toàn bộ lịch sử cấp/thu hồi token, nên cần một cách nhận trạng thái đáng tin cậy.

OAuth Token Revocation theo RFC 7009 cho phép client yêu cầu Authorization Server thu hồi token tại Revocation Endpoint. Nhưng việc client gửi revocation request và việc RS từ chối token là hai phần khác nhau:

1. Client gửi token cần thu hồi đến Revocation Endpoint qua HTTPS.
2. Authorization Server xác thực client khi cần và cập nhật trạng thái token/grant.
3. RS cần nhận biết trạng thái mới qua introspection, denylist/trạng thái cục bộ hoặc cơ chế event được triển khai.
4. RS từ chối request dùng token/grant không còn active.

HTTP 200 từ Revocation Endpoint không phải bằng chứng rằng mọi RS đã nhận cập nhật hoặc mọi access token liên quan đã bị chặn tức thời. RFC 7009 được thiết kế để tránh tiết lộ trạng thái token ban đầu; RS cần kiểm chứng trạng thái theo cơ chế xác minh của mình.

## Cách 1: Token Introspection

OAuth Token Introspection theo RFC 7662 định nghĩa endpoint để một protected resource hỏi Authorization Server về trạng thái của token. RS gửi token đến Introspection Endpoint; Authorization Server trả metadata về token, trong đó claim `active` cho biết token có đang active theo cách diễn giải của server hay không.

Ví dụ request:

```http
POST /introspect HTTP/1.1
Host: identity.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=opaque-access-token&token_type_hint=access_token
```

Introspection Endpoint là endpoint được bảo vệ. RS phải xác thực theo cấu hình đã đăng ký, thường bằng client authentication. Không để browser hoặc mobile client gọi introspection trực tiếp bằng credential của RS.

Ví dụ response khi token active:

```json
{
  "active": true,
  "scope": "invoice.read invoice.write",
  "client_id": "billing-client",
  "sub": "user-1842",
  "aud": "invoice-api",
  "iss": "https://identity.example",
  "exp": 1893456300,
  "iat": 1893452700
}
```

Ví dụ response khi token inactive:

```json
{
  "active": false
}
```

Các trường ngoài `active` phụ thuộc loại token và chính sách Authorization Server. RS chỉ nên dựa vào metadata đã được chuẩn hóa trong profile triển khai. Không giả định mọi response đều có `sub`, `scope`, `aud` hoặc cùng một tập claim.

### Cách diễn giải `active`

- `active: true`: Authorization Server cho biết token đang active theo trạng thái và policy của server tại thời điểm introspection. RS vẫn phải kiểm tra audience, scope và quyền trên resource.
- `active: false`: RS phải từ chối token cho request cần token đó. Không cố dùng payload cache cũ để cho phép.
- Không nhận được response hợp lệ: RS không biết token còn active hay không. Đây là trạng thái **unknown**, không được tự coi là `active: true`.

Introspection không thay thế xác minh/authorization đầy đủ. Nếu response cho biết token active nhưng `aud` không dành cho API hoặc scope không đủ, RS vẫn phải từ chối.

### Khi nào dùng introspection?

Introspection phù hợp khi:

- Access token là opaque và RS không thể tự xác minh bằng chữ ký.
- Cần kiểm tra trạng thái token/grant gần thời gian thực.
- Authorization Server là nguồn duy nhất quản lý trạng thái token.
- Hệ thống chấp nhận chi phí network và phụ thuộc availability của introspection service.

Introspection cũng có thể dùng với JWT access token nếu Authorization Server hỗ trợ và kiến trúc yêu cầu kiểm tra trạng thái trung tâm. JWT không bắt buộc phải được xác minh offline.

## Cách 2: JWT validation kết hợp denylist

RS có thể tự xác minh JWT access token bằng public key của issuer. Cách này giảm độ trễ và phụ thuộc vào Authorization Server trên mỗi request, nhưng chữ ký hợp lệ không cho biết token có bị thu hồi sau khi phát hành hay không.

Để phát hiện token đã bị thu hồi, RS có thể tra cứu thêm trạng thái cục bộ:

- Denylist theo `jti` nếu token có claim này.
- Denylist theo fingerprint/hash của token nếu cần phân biệt token cụ thể.
- Trạng thái grant/session/principal được đồng bộ từ Authorization Server hoặc hệ thống danh tính.
- Version/epoch của principal hoặc grant để vô hiệu hóa một nhóm token được phát hành trước một mốc.

Ví dụ logic:

```text
function authorizeRequest(jwt, request):
    claims = verifyJwtSignatureAndStandardClaims(jwt)

    if claims.iss != trustedIssuer:
        deny("untrusted_issuer")

    if not audienceIncludes(claims.aud, thisResourceServer):
        deny("wrong_audience")

    if isExpiredOrNotYetValid(claims.exp, claims.nbf):
        deny("token_time_invalid")

    if revocationStore.contains(tokenKey(claims)):
        deny("token_revoked")

    if grantStore.isRevoked(claims.grant_id):
        deny("grant_revoked")

    if not currentPolicyAllows(claims, request):
        deny("not_authorized_for_resource")

    allow()
```

Đây là pseudocode minh họa. Claim như `grant_id`, `jti` hoặc principal version không bắt buộc xuất hiện trong mọi JWT; chỉ dùng nếu issuer và RS đã định nghĩa hợp đồng rõ ràng. Không lấy khóa tra cứu từ claim chưa được xác minh.

### Thiết kế denylist

Denylist nên lưu định danh token hoặc fingerprint thay vì lưu nguyên token bearer nếu không cần thiết. Nếu dùng `jti`, khóa tra cứu nên kết hợp issuer để tránh va chạm giữa các issuer:

```text
revocation_key = hash(issuer || ":" || jti)
```

Mỗi mục denylist cần có thời hạn lưu ít nhất đến khi token tương ứng không còn được chấp nhận. Có thể đặt TTL theo `exp` cộng clock skew cho phép. Không giữ vô hạn nếu không có nhu cầu audit hoặc điều tra được phê duyệt.

RS phải bảo đảm denylist được kiểm tra ở mọi đường xử lý request cần bảo vệ. Nếu một service phụ bỏ qua store hoặc cache cũ, token đã thu hồi vẫn có thể đi qua đường đó.

### Thu hồi theo grant hoặc principal

Một số sự kiện cần thu hồi nhiều token cùng lúc, ví dụ user bị disable hoặc consent của một ứng dụng bị rút. Nếu hệ thống có định danh grant/session/principal version đã được định nghĩa, RS có thể kiểm tra trạng thái đó thay vì thêm từng `jti` vào denylist.

Ví dụ:

- Mỗi token mang `grant_id` do issuer cấp.
- Khi grant bị thu hồi, trạng thái `grant_id` chuyển sang revoked.
- RS tra cứu grant state trước khi cho phép request.

Hoặc:

- Mỗi principal có `authz_version`.
- Token mang version lúc được cấp.
- Khi quyền principal bị vô hiệu hóa trên diện rộng, version hiện tại tăng lên.
- RS từ chối token có version thấp hơn version hiện tại.

Đây là các pattern triển khai, không phải claim bắt buộc của OAuth/OIDC. Cần kiểm soát quyền sửa trạng thái, đồng bộ dữ liệu và tránh tăng version sai làm vô hiệu hóa nhầm người dùng.

## Cách 3: Event propagation và trạng thái thu hồi phân tán

Trong hệ thống có nhiều resource server, Authorization Server hoặc hệ thống quản trị quyền có thể phát sự kiện khi token, grant, principal hoặc consent thay đổi. Các RS nhận sự kiện và cập nhật cache/denylist cục bộ.

Ví dụ luồng:

```mermaid
flowchart TD
    A[User/admin revokes grant] --> B[Authorization Server cập nhật trạng thái]
    B --> C[Phát revocation event]
    C --> D[Event bus / authenticated channel]
    D --> E[Invoice API cập nhật denylist/grant cache]
    D --> F[Reporting API cập nhật denylist/grant cache]
    D --> G[Files API cập nhật denylist/grant cache]
    E --> H[Request tiếp theo bị từ chối]
    F --> H
    G --> H
```

Event propagation giảm nhu cầu introspection cho mọi request, nhưng tạo ra bài toán phân tán: event có thể trễ, trùng, sai thứ tự hoặc thất lạc. Hệ thống phải có:

- Kênh phát/nhận được xác thực và bảo vệ toàn vẹn.
- Event ID/version để phát hiện trùng lặp và bỏ qua event cũ.
- Cơ chế retry, acknowledgement và dead-letter/quarantine phù hợp.
- Khả năng đồng bộ lại trạng thái đầy đủ sau khi consumer mất kết nối.
- Metric đo độ trễ từ lúc revoke đến lúc mọi RS cập nhật.
- Quy tắc fail-safe khi không thể xác định trạng thái mới nhất.

Không giả định OAuth tự động cung cấp một event bus revocation cho mọi RS. Event channel thường là phần kiến trúc triển khai hoặc profile liên quan được hai bên hỗ trợ. Nếu dùng một chuẩn event cụ thể, cần xác minh issuer, audience, chữ ký, thời hạn và loại event trước khi cập nhật trạng thái.

## Cache và giới hạn thời gian thu hồi

Cache giúp giảm tải introspection hoặc state store, nhưng có thể khiến token đã thu hồi tiếp tục được chấp nhận trong một khoảng thời gian.

Ví dụ:

1. RS introspect token tại thời điểm T0 và nhận `active: true`.
2. RS cache kết quả trong 5 phút.
3. Người dùng rút consent tại T1, Authorization Server thu hồi grant.
4. RS tiếp tục dùng kết quả cache cũ đến khi TTL hết hoặc cache bị invalidation.

Trong trường hợp này, độ trễ thu hồi tối đa có thể gần bằng TTL cộng độ trễ event/network/clock. Nếu nghiệp vụ yêu cầu quyền bị chặn trong vài giây, cache 5 phút không phù hợp.

### Thiết kế cache

- Đặt TTL theo rủi ro và thời hạn token; không dùng một TTL dài cho mọi API.
- Cache key phải phân biệt issuer, token hoặc grant và loại trạng thái.
- Cache `active: false` có thể được giữ đến khi token hết hạn theo policy, vì token đã biết là inactive.
- Cache `active: true` cần TTL ngắn hơn nếu yêu cầu thu hồi nhanh.
- Hỗ trợ invalidation khi nhận revocation event.
- Khi refresh token rotation hoặc grant thay đổi, cập nhật cache theo version để tránh ghi đè trạng thái mới bằng response cũ.
- Không để cache stale chuyển trạng thái unknown thành allow.

### Đặt mục tiêu độ trễ thu hồi

Hệ thống nên định nghĩa rõ thời gian tối đa từ khi quyền bị thu hồi đến khi RS từ chối request. Ví dụ:

| Mức rủi ro | Chiến lược có thể phù hợp | Đánh đổi |
|---|---|---|
| Thấp, token ngắn hạn | JWT offline validation và access token lifetime ngắn | Thu hồi có thể chậm đến khi token hết hạn. |
| Trung bình | Introspection với cache TTL ngắn hoặc event invalidation | Phụ thuộc availability và độ trễ đồng bộ. |
| Cao, dữ liệu/tác vụ nhạy cảm | Introspection gần mỗi request hoặc state lookup mạnh, event invalidation và kiểm tra policy tại thời điểm commit | Tăng độ trễ, chi phí và phụ thuộc dịch vụ trạng thái. |

Không có một con số TTL phù hợp cho mọi hệ thống. Cần xác định RTO/revocation SLA, tải request, availability Authorization Server và hậu quả nếu token cũ được chấp nhận thêm một khoảng thời gian.

## Fail-closed khi không xác định được trạng thái

Nếu RS không thể gọi introspection hoặc state store bị lỗi, RS không biết token còn active hay không. Cần phân biệt:

- **Inactive**: Authorization Server trả `active: false`; từ chối token.
- **Invalid**: token sai chữ ký, issuer, audience hoặc thời hạn; từ chối token.
- **Unknown/unavailable**: không thể xác định trạng thái do timeout, network error hoặc backend lỗi.

Không được chuyển unknown thành active chỉ để tăng availability. Với dữ liệu nhạy cảm, thanh toán hoặc thao tác quản trị, fail-closed thường là lựa chọn an toàn: từ chối tạm thời hoặc trả lỗi dịch vụ thay vì cho phép request.

Một số API ít rủi ro có thể dùng kết quả active cache còn trong TTL khi introspection tạm thời lỗi. Đây là policy có chủ đích, phải ghi rõ thời gian stale tối đa và không được áp dụng cho mọi endpoint. Không kéo dài TTL vô hạn khi Authorization Server mất kết nối.

HTTP response nên nhất quán:

| Tình huống | Phản hồi thường phù hợp |
|---|---|
| Token hết hạn, sai chữ ký, inactive hoặc revoked | `401 Unauthorized` kèm challenge/error phù hợp theo API profile. |
| Token active nhưng thiếu scope hoặc subject không có quyền trên resource | `403 Forbidden` hoặc `404` theo chính sách chống lộ sự tồn tại của resource. |
| Introspection/state backend unavailable và policy fail-closed | `503 Service Unavailable` có thể phù hợp hơn `401`, vì lỗi không chứng minh token không hợp lệ. |

Không trả chi tiết nhạy cảm như token tồn tại hay không, grant nào bị thu hồi hoặc nguyên nhân nội bộ cho caller không có quyền biết.

## Token đã cấp và quyết định trên từng request

RS cần tránh hai lỗi đối lập:

1. **Tin token quá lâu**: JWT signature hợp lệ nên API cho phép đến `exp`, dù grant hoặc quyền đã bị thu hồi.
2. **Coi token inactive là vấn đề duy nhất**: token active nhưng scope hoặc quyền trên object không đủ vẫn bị cho phép.

Quy trình kiểm tra có thể gồm:

1. Xác định access token đúng loại và lấy token từ Authorization header.
2. Xác minh token theo profile: chữ ký/introspection, issuer, audience, thời hạn và token type.
3. Kiểm tra trạng thái revoked/inactive theo introspection, denylist hoặc grant state nếu kiến trúc yêu cầu.
4. Lấy principal đã xác minh và ánh xạ sang account/service identity nội bộ.
5. Đánh giá scope/role và policy theo subject, action, resource, tenant và context hiện tại.
6. Với thao tác nhạy cảm, kiểm tra quyền ngay trước khi commit để giảm TOCTOU.
7. Ghi audit event không chứa token nguyên văn.

Việc kiểm tra token status và policy phải được áp dụng nhất quán ở tất cả replica, API gateway và service xử lý tài nguyên. Một endpoint phụ hoặc worker nền bỏ qua revocation check có thể trở thành đường vòng.

## Kiểm chứng sau khi thu hồi

Sau khi Authorization Server hoặc quản trị viên thu hồi token/grant, cần xác minh RS thực sự từ chối token đó. Không chỉ kiểm tra Revocation Endpoint trả thành công.

Quy trình kiểm chứng:

1. Tạo một test client/user và cấp access token có quyền rõ ràng đến API thử nghiệm.
2. Gửi request trước thu hồi để xác nhận token hoạt động đúng scope/resource.
3. Thu hồi refresh token hoặc grant qua Revocation Endpoint/admin action theo test case.
4. Xác minh introspection trả `active: false` nếu token được quản lý qua introspection.
5. Gửi lại request đến RS bằng access token cũ; kiểm tra RS từ chối trong thời gian mục tiêu.
6. Kiểm tra mọi replica/region/API gateway/worker đã nhận state hoặc event cập nhật.
7. Kiểm tra cache: token active cache cũ bị invalidation hoặc hết TTL đúng SLA.
8. Xác minh token khác trong cùng grant bị xử lý đúng theo semantics của Authorization Server.
9. Kiểm tra audit log có sự kiện revoke và decision deny, không chứa raw token.

Các tình huống kiểm thử bổ sung:

- Token hết hạn tự nhiên nhưng chưa bị revoke.
- Token có chữ ký hợp lệ nhưng sai audience.
- Token inactive nhưng vẫn còn trong cache active cũ.
- Introspection endpoint timeout.
- Event revoke bị gửi trùng, trễ hoặc sai thứ tự.
- Một RS bị ngắt kết nối rồi hoạt động lại và phải đồng bộ trạng thái.
- User bị disable hoặc bị gỡ khỏi tenant trong khi token chưa hết hạn.
- Một token active vẫn thiếu quyền trên object cụ thể.

## Ví dụ tổng hợp

Một ứng dụng quản lý hóa đơn dùng JWT access token cho `invoice-api`. Người dùng có scope `invoice.read`. Sau đó quản trị viên thu hồi grant của ứng dụng vì phát hiện thiết bị bị mất.

1. Authorization Server đánh dấu grant/refresh token bị thu hồi.
2. Hệ thống phát sự kiện revoke đến `invoice-api` và các resource server liên quan, đồng thời trạng thái introspection chuyển sang inactive nếu endpoint hỗ trợ.
3. `invoice-api` nhận event, cập nhật grant/denylist state và invalidates cache active của token.
4. Request mới dùng JWT cũ vẫn có chữ ký hợp lệ và `exp` chưa đến, nhưng RS phát hiện grant đã revoked nên trả `401`.
5. Nếu request dùng token khác vẫn active nhưng yêu cầu đọc invoice thuộc tenant khác, policy object-level từ chối với `403` hoặc `404` theo thiết kế.
6. Nếu event chưa đến và introspection tạm thời lỗi, API áp dụng policy fail-closed hoặc chỉ dùng active cache còn trong TTL được phê duyệt; không tự coi trạng thái unknown là active.
7. Audit ghi nhận grant bị thu hồi, event propagation latency và các request bị từ chối.

Ví dụ cho thấy chữ ký JWT, trạng thái token/grant và quyền trên object là các lớp kiểm tra khác nhau. Chúng cần được phối hợp để quyền đã mất thực sự bị chặn tại resource server.

## Lỗi thường gặp và cách phòng vệ

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Chỉ xác minh chữ ký JWT | Token đã bị thu hồi vẫn được chấp nhận đến `exp` | Thêm introspection, denylist, grant state hoặc event theo yêu cầu thu hồi. |
| Nghĩ RFC 7009 tự thông báo cho mọi RS | RS không nhận cập nhật và tiếp tục chấp nhận token | Thiết kế kênh introspection/state/event riêng; kiểm chứng propagation. |
| Coi `active: true` là quyền truy cập mọi resource | Token active nhưng sai audience/scope/object vẫn được cho phép | Kiểm tra audience, scope và authorization policy trên từng request. |
| Coi timeout introspection là active | Kẻ tấn công có thể lợi dụng backend lỗi để truy cập | Phân biệt unknown với active; fail-closed theo mức rủi ro. |
| Cache active quá lâu | Thu hồi bị chậm hơn SLA | TTL ngắn theo rủi ro, event invalidation và đo revocation latency. |
| Denylist chỉ theo `jti` mà không theo issuer | Va chạm giữa issuer hoặc tra cứu sai | Dùng khóa ghép issuer và jti; chỉ tin claim sau khi verify token. |
| Chỉ cập nhật một replica | Replica khác tiếp tục cho phép token | Theo dõi event consumer/region, reconciliation và test mọi đường request. |
| Không xử lý event trùng/sai thứ tự | Trạng thái mới bị ghi đè bởi event cũ | Dùng event ID/version, idempotency và monotonic state transition. |
| Chỉ kiểm tra revocation mà bỏ object policy | Token còn active có thể truy cập dữ liệu ngoài quyền | Luôn đánh giá subject/action/resource/context. |

## Nguyên tắc ghi nhớ

- Chữ ký JWT hợp lệ không chứng minh token/grant vẫn active; RS cần cơ chế nhận trạng thái thu hồi nếu yêu cầu chặn trước `exp`.
- Introspection theo RFC 7662 cung cấp `active`; `false` phải bị từ chối, còn timeout/lỗi là unknown chứ không phải active.
- `active: true` không thay thế kiểm tra issuer, audience, scope và quyền trên resource cụ thể.
- JWT offline validation có thể kết hợp denylist `jti`, fingerprint, grant state hoặc principal version nếu có hợp đồng claim rõ ràng.
- Event propagation giúp cập nhật nhiều RS nhưng phải có xác thực, versioning, retry, idempotency, reconciliation và đo độ trễ.
- Cache active là đánh đổi giữa availability và revocation latency; TTL phải phù hợp SLA, event có thể invalidation cache.
- Fail-closed khi không xác định được trạng thái là lựa chọn mặc định cho tài nguyên nhạy cảm; không chuyển unknown thành allow.
- Kiểm chứng thu hồi bằng cách gửi lại token cũ đến mọi RS/replica trong thời gian mục tiêu, không chỉ dựa vào response của Revocation Endpoint.
