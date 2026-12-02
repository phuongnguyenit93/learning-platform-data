# Token revocation: Thu hồi hiệu lực của token

## Mục tiêu bài học

Sau bài này, người học có thể:

1. Phân biệt **token hết hạn** (`expiration`) với **token bị thu hồi** (`revocation`) và giải thích tại sao token JWT có chữ ký hợp lệ vẫn có thể không còn được chấp nhận.
2. Chọn cách thu hồi thích hợp cho **access token**, **refresh token**, **session** và các loại token được xác minh trực tuyến hoặc ngoại tuyến.
3. Thiết kế luồng đăng xuất, mất thiết bị, thu hồi đặc quyền, vô hiệu hóa tài khoản và đổi tenant theo phạm vi tác động đã quy định.
4. Kiểm tra token tại server cùng với **subject, action, resource, context** và quyền hiện hành; xử lý cache, đa instance và yêu cầu đang chạy.
5. Viết kiểm thử và bằng chứng cho việc thu hồi có hiệu lực đúng thời điểm, bao gồm các tình huống refresh token bị sử dụng lại.

## 1. Token revocation giải quyết vấn đề gì?

Trong `SECURITY_AUTHORIZATION_FUNDAMENTALS`, **authentication** xác định danh tính, còn **authorization** quyết định chủ thể có thể thực hiện hành động trên tài nguyên cụ thể, trong ngữ cảnh cụ thể hay không. Token là một phương tiện mang hoặc tham chiếu đến thông tin xác thực và phạm vi ủy quyền; token hợp lệ về mặt cú pháp và chữ ký **không đương nhiên chứng minh quyền vẫn còn**.

**Token revocation** là việc chủ thể có thẩm quyền làm cho token hoặc tập token liên quan **không còn được chấp nhận trước thời điểm hết hạn thông thường**, theo chính sách của hệ thống. Những tình huống điển hình:

- Người dùng đăng xuất khỏi một thiết bị hoặc yêu cầu **đăng xuất mọi thiết bị**.
- Thiết bị hoặc refresh token bị đánh cắp; người dùng báo mất quyền kiểm soát phiên.
- Nhân viên rời tổ chức; tài khoản hoặc phiên bị khóa.
- Quản trị viên thu hồi role, scope, quyền cấp theo đối tượng hoặc tư cách thành viên tenant.
- Hệ thống phát hiện refresh token đã bị sử dụng lại sau khi xoay vòng (rotation).
- Một ứng dụng OAuth hoặc một khoản cấp quyền (grant) không còn được chủ tài khoản cho phép.

Phân biệt hai việc:

| Khái niệm | Điều xảy ra | Điều cần kiểm tra |
|---|---|---|
Expiration | Token qua mốc `exp` (hoặc hết hạn theo kho phiên) | Kiểm tra thời gian, có xét sai lệch đồng hồ hợp lý |
Revocation | Token bị vô hiệu hóa trước khi hết hạn | Tham chiếu trạng thái thu hồi hoặc version có thẩm quyền |
Permission revocation | Role/grant/ACL/thuộc tính cho một hành động bị thay đổi | Tính lại authorization theo quyền hiện hành; có thể không cần hủy mọi token |
Account/session disable | Tài khoản hoặc phiên bị khóa | Mọi token ràng buộc với trạng thái đó phải bị chặn theo hợp đồng |

**Ví dụ:** Alice đang có JWT access token với `exp=12:00`, role `admin`. Lúc 10:30 quản trị viên gỡ role. Ở 10:31, chữ ký JWT và `exp` vẫn hợp lệ. Nếu API chỉ giải mã role từ JWT rồi cho phép `invoice.export`, quyền `ALLOW` có thể đã lỗi thời. Hệ thống cần một trong hai cơ chế: ràng buộc và kiểm tra hiệu lực quyền hiện hành khi xử lý request; hoặc quy định rõ khoảng trễ chấp nhận được và bảo đảm khoảng trễ đó không bị vượt quá.

## 2. Token nào được thu hồi và thu hồi phạm vi nào?

| Loại | Vai trò chính | Cách kiểm tra và thu hồi thường gặp |
|---|---|---|
**Opaque access token** | Chuỗi không tự mô tả, đại diện cho quyền truy cập API | Resource server/API gateway hỏi authorization server hoặc kho trạng thái (introspection); đổi trạng thái sang inactive |
**JWT access token** | Chứa claim được ký, API có thể xác minh ngoại tuyến | Kiểm chữ ký, `iss`, `aud`, `exp`, `nbf`… và thêm denylist, trạng thái phiên, version/epoch quyền hoặc thời hạn ngắn theo hợp đồng |
**Refresh token** | Xin access token mới từ authorization server | Vô hiệu hóa ở token endpoint/kho grant; dùng rotation, phát hiện reuse và thu hồi token family nếu phù hợp |
**Session cookie / session ID** | Duy trì phiên đăng nhập trình duyệt | Vô hiệu hóa session ID ở session store hoặc version; xóa cookie phía client chỉ là bước bổ sung |
**ID token (OpenID Connect)** | Truyền thông tin sự kiện xác thực cho client | Không dùng làm access token để gọi API; đăng xuất/thu hồi session cần cơ chế riêng |

Một token có thể gắn với **một phiên**, **một thiết bị**, **một ứng dụng client**, **một grant**, **một tenant**, hoặc **một phiên bản đặc quyền**. Trước khi triển khai cần xác định chính xác **revocation target**:

- **Một token**: vô hiệu hóa chính token đó, thông thường qua `jti` hoặc token ID.
- **Một session/thiết bị**: vô hiệu hóa các token ràng buộc với session đó, vẫn giữ phiên thiết bị khác.
- **Một grant hoặc refresh token family**: chặn việc tiếp tục đổi token từ toàn bộ dòng grant/rotation.
- **Mọi phiên của một chủ thể**: ví dụ khi khóa tài khoản hoặc ứng phó chiếm đoạt danh tính.
- **Một quyền/scope/tenant cụ thể**: ngăn hành động đã thu hồi nhưng có thể giữ những quyền còn hợp lệ.

Hành vi “revoke refresh token” không mặc nhiên làm mọi **access token JWT đã phát hành** hết hiệu lực tại API. Việc vô hiệu hóa access token liên quan tùy thuộc thiết kế authorization server, resource server và hợp đồng bảo mật; phải triển khai và kiểm thử riêng.

## 3. Xác định thời điểm thu hồi có hiệu lực

Các thời điểm cần phân biệt:

1. `t_requested`: lệnh thu hồi đến hệ thống.
2. `t_committed`: nguồn có thẩm quyền đã ghi nhận token/session/grant bị thu hồi.
3. `t_effective`: thời điểm mọi điểm thực thi cần tuân thủ trạng thái mới.
4. `t_observed`: thời điểm test quan sát được lần từ chối đầu tiên hoặc lần `ALLOW` cuối cùng.

Với quyền nhạy cảm, hệ thống có thể cam kết rằng **mọi request mới bắt đầu sau phản hồi thu hồi thành công đều bị từ chối**. Nếu cho phép đồng bộ chậm, phải định nghĩa trễ tối đa `W` và bảo đảm yêu cầu mới từ `t_committed + W` không được dùng token cũ.

Không được gọi “thu hồi ngay” nếu server chỉ đợi JWT hết `exp` sau 15 phút. Đồng thời, thu hồi không thể tự đảo ngược một response hoặc tác dụng phụ đã hoàn thành **trước** mốc hiệu lực. Với request đã bắt đầu nhưng chưa commit thao tác nhạy cảm, phải quy định rõ có cần kiểm tra lại ngay trước khi thực hiện hay không.

### Phân biệt mốc thời gian với dữ liệu được cache

Khi kiểm tra trạng thái phiên hoặc token bằng cache, đặt `cacheTTL` không thể lớn hơn giới hạn stale mà chính sách chấp nhận nếu không có cơ chế kiểm tra phiên bản/invalidation khác. Chú ý lỗi sau:

```text
10:00:00  Access token JWT được phát hành, hết hạn 10:15
10:02:00  API cache trạng thái session=ACTIVE trong 5 phút
10:03:00  Quản trị viên vô hiệu hóa session trong kho có thẩm quyền
10:03:02  API đọc cache session=ACTIVE, vẫn ALLOW
10:07:00  Cache hết hạn, API mới bắt đầu DENY
```

Tình huống này vi phạm hợp đồng thu hồi tức thời; cũng vi phạm hợp đồng trễ tối đa hai giây. Kiểm thử phải đo **đầu ra của API**, không chỉ xác nhận lệnh cập nhật database đã thành công.

## 4. Các chiến lược revocation

### 4.1. Opaque token và kiểm tra trực tuyến

Resource server nhận opaque token và gửi token tới authorization server (hoặc tra kho có thẩm quyền). Kết quả gồm trạng thái `active` cùng các thuộc tính tin cậy cần thiết. Khi revoke, token chuyển sang không hoạt động; request tiếp theo bị từ chối theo hợp đồng.

**Ưu điểm:** có thể thu hồi theo token/grant/session và áp dụng thay đổi nhanh. **Đánh đổi:** thêm network lookup, latency, khả năng phụ thuộc dịch vụ và rủi ro cache trả kết quả `active` cũ. Với thao tác nhạy cảm, cần quy tắc rõ khi dịch vụ kiểm tra không sẵn sàng: không nên mặc định cho phép vì lookup bị lỗi.

Trong OAuth 2.0, RFC 7662 định nghĩa **token introspection**; khi token inactive, đáp ứng tối thiểu chứa `"active": false`. Không nhầm introspection với endpoint tự động thu hồi token.

### 4.2. JWT tự xác minh và denylist

JWT access token hợp lệ về chữ ký thường vẫn được API chấp nhận ngoại tuyến đến `exp`. Có thể thêm denylist theo `jti` (hoặc token fingerprint một chiều) lưu đến khi token hết hạn:

```text
Nếu signature/issuer/audience/type/time không hợp lệ -> REJECT
Nếu jti nằm trong denylist -> REJECT
Nếu session/user đã bị khóa -> REJECT
Nếu scope/tenant/resource không thỏa policy hiện hành -> DENY
Ngược lại -> tiếp tục xử lý hành động
```

Denylist yêu cầu mỗi request phải tra trạng thái đủ mới; cache denylist hoặc Redis mất kết nối có thể làm giảm bảo đảm thu hồi. Cần khóa theo issuer/token namespace để tránh trùng ID và tính toán thời gian giữ mục thu hồi đến `exp` cùng mức clock skew cho phép.

Không lưu raw bearer token vào log hoặc kho denylist nếu có thể dùng định danh an toàn. Việc băm token giúp giảm phơi lộ trong kho trạng thái nhưng cần quản lý kỹ thuật băm, khóa và rủi ro liên kết dữ liệu; JWT `jti` phải được sinh đủ khó đoán và xác thực chữ ký trước khi tin.

### 4.3. Session version, subject epoch và permission version

Một cách thu hồi hàng loạt là quản lý **version tăng đơn điệu** trong nguồn có thẩm quyền:

```text
user-42: session_version = 8
access token: session_version = 7
=> token không còn hợp lệ, dù chữ ký và exp vẫn còn hạn
```

Khi người dùng chọn “logout all sessions”, tăng `session_version`. Với thu hồi một thiết bị, dùng `session_id` hoặc version riêng của phiên. Với thay đổi role/scope, có thể dùng `authz_version` của subject, tenant hoặc grant và buộc đánh giá lại khi version không khớp.

**Cần chú ý:**

- Nếu chỉ so `iat >= revoked_after`, sai số độ phân giải timestamp và đồng hồ có thể tạo lỗi ranh giới. Version tăng đơn điệu thường dễ kiểm tra hơn.
- Đảm bảo version thay đổi trong giao dịch commit có thẩm quyền; cache version và replica cũng phải theo cùng hợp đồng đồng bộ.
- Quyền theo object/tenant có thể thay đổi mà version người dùng không đổi; version phải bao phủ đúng **phụ thuộc của quyết định**.
- Thay đổi quyền không nhất thiết làm toàn bộ phiên bị thu hồi. Hệ thống có thể giữ session đã xác thực rồi **tính lại authorization** cho hành động bị ảnh hưởng.

### 4.4. Access token ngắn hạn và refresh token có kiểm soát

Một giải pháp giảm phơi nhiễm là access token ngắn hạn, refresh token được xác minh trực tuyến và có thể revoke. Sau thu hồi refresh token, client không thể xin access token mới nhưng **access token cũ vẫn có thể dùng đến lúc hết hạn**, trừ khi có biện pháp chặn bổ sung. Vì vậy **thời hạn ngắn làm giảm cửa sổ rủi ro, không tương đương thu hồi tức thời**.

Đối với đặc quyền cao, có thể kết hợp thời hạn ngắn với kiểm tra trạng thái session/permission online và invalidate ngay khi có sự cố.

## 5. Luồng revocation tiêu biểu

```mermaid
sequenceDiagram
    participant U as Người dùng / Admin
    participant AS as Authorization Server
    participant DB as Session / Grant Store
    participant C as Cache / Event Bus
    participant API as Resource Server
    U->>AS: Revoke session / grant / token
    AS->>DB: Commit REVOKED hoặc tăng version
    DB-->>AS: Đã commit
    AS->>C: Invalidate và phát phiên bản mới
    AS-->>U: Kết quả theo hợp đồng
    U->>API: Gửi token cũ
    API->>API: Verify token + kiểm trạng thái mới
    API-->>U: 401 / từ chối truy cập
```

Điểm quan trọng là **resource server phải thực sự áp dụng trạng thái mới**. Phát một sự kiện `session_revoked` chưa chứng minh mọi API instance đã xóa cache. Nếu endpoint revocation báo thành công trước khi thay đổi lan đến nơi cần thiết, hợp đồng phải công bố giới hạn trễ và có biện pháp bảo đảm giới hạn đó.

### OAuth 2.0 token revocation (RFC 7009)

OAuth 2.0 định nghĩa một **revocation endpoint** để client yêu cầu authorization server thu hồi token. Ví dụ minh họa qua HTTPS:

```http
POST /oauth/revoke HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

token=<REDACTED>&token_type_hint=refresh_token
```

Trong thực tế, client phải được xác thực hoặc nhận diện theo loại client và phương thức mà server hỗ trợ; truyền bằng HTTPS, không đưa token vào query string hoặc log. `token_type_hint` là gợi ý tối ưu tra cứu, **không phải bằng chứng phân loại token**. Server cần kiểm soát client nào được thu hồi token/grant tương ứng, tránh để bất kỳ người gọi nào tùy tiện vô hiệu hóa token của người khác.

Theo RFC 7009, response thành công thường là HTTP `200`, kể cả khi token được gửi lên đã không còn hợp lệ/không được nhận diện; không nên suy từ HTTP `200` rằng mọi access token liên quan đã lập tức ngừng hoạt động. Server phải hỗ trợ thu hồi refresh token và nên hỗ trợ thu hồi access token; việc làm vô hiệu các token cùng grant tùy chính sách và hỗ trợ triển khai. Kiểm tra trạng thái sau thu hồi tại **resource server** mới xác nhận hiệu lực đối với tài nguyên.

## 6. Refresh token rotation và phát hiện sử dụng lại

Refresh token thường có vòng đời dài hơn access token, vì vậy dễ bị lạm dụng nếu lộ. **Refresh token rotation** là cấp refresh token mới mỗi lần làm mới và đánh dấu token trước đó đã sử dụng:

```mermaid
flowchart TD
    A["Client gửi refresh token R1"] --> B{"R1 còn active và chưa dùng?"}
    B -->|Có| C["Giao dịch nguyên tử: đánh dấu R1 đã dùng"]
    C --> D["Cấp access token mới + R2"]
    B -->|Không, reuse đáng ngờ| E["Đánh giá replay / sự cố"]
    E --> F["Thu hồi token family hoặc yêu cầu đăng nhập lại"]
    B -->|Đã revoke hoặc hết hạn| G["Từ chối"]
```

Kho trạng thái nên lưu **hash định danh refresh token**, `token_family_id`, `session_id`, `client_id`, `expires_at`, trạng thái và quan hệ token trước/sau. Thao tác đánh dấu R1 đã dùng và tạo R2 phải là **giao dịch nguyên tử** hoặc có cơ chế tương đương chống hai request đồng thời cùng đổi R1 thành hai token hợp lệ.

Nếu R1 xuất hiện lần nữa sau khi được dùng, đó là tín hiệu replay/chiếm đoạt; chính sách có thể thu hồi cả family, cảnh báo và buộc xác thực lại. Nhưng **hai refresh request song song do cùng ứng dụng gửi** cũng có thể gây reuse ngoài ý muốn. Hệ thống nên giảm cạnh tranh phía client (single-flight refresh), xử lý trùng lặp có kiểm soát và đánh giá mức rủi ro. Không biến “grace period” thành cửa cho cùng refresh token cấp vô hạn token mới.

**Trường hợp khác biệt cần test:** logout một thiết bị chỉ revoke family của thiết bị đó; logout all cần revoke mọi family/session thuộc tài khoản theo hợp đồng. Việc quay vòng refresh token ở authorization server không đảm bảo API đã chặn access token cũ nếu JWT vẫn tự xác minh.

## 7. Authorization server và resource server phải phối hợp

Một API cần phân biệt **token hợp lệ để xác thực** với **quyền thực hiện hành động hiện tại**:

```mermaid
flowchart TD
    A["Request + Bearer token"] --> B{"Signature / iss / aud / typ / exp hợp lệ?"}
    B -->|Không| Z["401: Không được xác thực"]
    B -->|Có| C{"Session / token / grant còn hiệu lực?"}
    C -->|Không| Z
    C -->|Có| D{"Action trên resource và tenant có được phép?"}
    D -->|Không| E["403 hoặc 404 theo chính sách tiết lộ"]
    D -->|Có| F["Thực hiện tại server + audit"]
```

Với JWT, chữ ký phải được kiểm tra với thuật toán cho phép rõ ràng, đúng `iss`, `aud`, `typ`, `exp` và `nbf` (nếu có). Không chấp nhận token chỉ vì client tự khai role/scope; không dùng ID token làm bearer access token. Trạng thái token/session có thể đến từ online introspection, denylist hoặc version. Quyết định cuối vẫn phải kiểm tra quyền dựa trên **tài nguyên đáng tin cậy được tải từ server**, không tin `resource_tenant_id` do client tự khai.

Ví dụ pseudo-TypeScript (các hàm dependency là abstraction cần được triển khai an toàn):

```ts
async function exportInvoice(bearerToken: string, invoiceId: string) {
  const token = await verifyAccessToken(bearerToken, {
    issuer: EXPECTED_ISSUER,
    audience: "billing-api",
    tokenType: "access",
  }); // Kiểm signature, alg allowlist, exp, nbf, iss, aud, typ.

  // Lookup dùng nguồn đủ mới theo hợp đồng revocation.
  const session = await sessions.getCurrent(token.sessionId);
  if (!session || session.revoked || session.userId !== token.sub) {
    throw new UnauthorizedError();
  }
  if (session.version !== token.sessionVersion) {
    throw new UnauthorizedError();
  }

  const invoice = await invoices.getById(invoiceId);
  if (!invoice) throw new NotFoundError();

  const allowed = await authorization.can({
    subjectId: token.sub,
    action: "invoice.export",
    resource: invoice, // Tenant và owner lấy từ database.
    context: { sessionId: session.id },
  });
  if (!allowed) throw new ForbiddenError();

  // Với luồng dài hoặc đặc quyền cao, kiểm lại tại điểm commit theo policy.
  return exportService.export(invoice);
}
```

Ví dụ cố ý dùng API trừu tượng; hệ thống thực tế cần bổ sung thông tin tenant, bảo vệ race và xử lý lỗi phù hợp. Nếu lookup trạng thái token/session thất bại, đặc biệt ở endpoint nhạy cảm, phải có chính sách lỗi rõ ràng; không được âm thầm “cho phép tạm” chỉ dựa vào token cũ.

**401 và 403:** token không hợp lệ, hết hạn hoặc đã bị revoke thường trả `401 Unauthorized` (và challenge phù hợp khi dùng Bearer). Token hợp lệ nhưng thiếu quyền đối với hành động/tài nguyên thường trả `403 Forbidden`, hoặc `404` nếu hệ thống muốn tránh tiết lộ sự tồn tại của tài nguyên. Chọn một quy ước nhất quán và kiểm tra **không có side effect** khi từ chối.

## 8. Các lỗi thiết kế thường gặp

| Lỗi | Vì sao nguy hiểm | Hướng khắc phục |
|---|---|---|
Chỉ xóa token trong browser khi logout | Token bị lộ vẫn được server chấp nhận | Revoke session/grant phía server, sau đó xóa cookie/token ở client |
Thu hồi refresh token và cho rằng access token cũng chết ngay | JWT access token cũ có thể vẫn hợp lệ đến `exp` | Kiểm tra online/denylist/version tại API hoặc công bố rõ giới hạn trễ |
Cache `active=true` quá lâu | Quyết định thu hồi không tới điểm thực thi đúng hạn | Invalidation đúng cách, kiểm tra version, giới hạn TTL |
Chỉ chặn qua API gateway | Worker, WebSocket, job hoặc API nội bộ có thể bỏ qua gateway | Thực thi authorization tại mỗi điểm truy cập đáng tin cậy |
Xóa một key cache rồi coi như đã an toàn | Replica khác hoặc request đang chạy có thể ghi lại `ALLOW` cũ | Dùng monotonic version, kiểm thử write-after-invalidate và đồng bộ nhiều instance |
Đưa `jti` vào denylist nhưng không bảo vệ lookup | Phân vùng mạng khiến kiểm tra bị bỏ qua | Có fail policy rõ, metric và test lỗi hạ tầng |
Thu hồi toàn bộ phiên vì một thay đổi ACL | Vô hiệu hóa rộng hơn yêu cầu, ảnh hưởng dịch vụ | Phân biệt token/session revocation với permission re-evaluation |
Không kiểm tra tenant/object sau khi xác minh token | Token của tenant A có thể dùng để hỏi resource tenant B | Server kiểm tra quyền theo subject/action/resource/context |
Ghi nguyên bearer token vào audit log | Log có thể trở thành nguồn lấy cắp phiên | Chỉ log ID/fingerprint phù hợp, che bí mật |

### Lưu ý về cookie và logout

Nếu session được truyền qua cookie, logout cần vô hiệu session phía server; gửi `Set-Cookie` làm cookie hết hạn giúp xóa bản sao phía trình duyệt nhưng không đủ ngăn token/session ID đã bị sao chép. Cookie nên có `Secure`, `HttpOnly`, `SameSite` phù hợp, và các endpoint thay đổi trạng thái sử dụng cookie cần phòng CSRF. Với OAuth hoặc SSO, **đăng xuất ứng dụng**, **đăng xuất khỏi nhà cung cấp danh tính** và **thu hồi OAuth grant** có thể là ba thao tác khác nhau.

## 9. Kiểm thử token revocation

Kiểm thử phải dùng **token cũ đã được cấp trước khi thu hồi**, gọi API ở **nhiều instance** và đo từ thời điểm thay đổi đã commit. Mỗi trường hợp cần thêm một yêu cầu đối chứng hợp lệ để tránh kết quả “tất cả đều bị chặn”.

| Ca thử | Chuẩn bị | Tác động | Kỳ vọng sau mốc hiệu lực |
|---|---|---|---|
RV-01 Revoke access token | Access token T đọc được tài nguyên | Revoke T | T bị từ chối trên mọi API replica; T2 còn hợp lệ vẫn dùng được nếu khác phạm vi |
RV-02 Revoke refresh token | R1 dùng refresh thành công | Revoke R1 | R1 không lấy được access token mới; đánh giá riêng access token đã cấp |
RV-03 Logout một thiết bị | Session S1 và S2 đều active | Revoke S1 | Token của S1 bị từ chối; S2 hoạt động theo policy |
RV-04 Logout mọi thiết bị | Hai session có access token còn hạn | Revoke all | Token từ cả hai phiên bị từ chối đúng hạn |
RV-05 Khóa tài khoản | User đang đăng nhập | Disable user | Mọi endpoint dùng user đó tuân thủ trạng thái khóa |
RV-06 Thu hồi role | Token ghi `role=admin` | Gỡ role trên server | `admin.action` bị `DENY`, thao tác vẫn được cấp quyền có thể tiếp tục |
RV-07 Chuyển tenant | User được truy cập tenant A | Gỡ membership A | API không trả dữ liệu tenant A, không dùng scope/claim cũ |
RV-08 Refresh token reuse | R1 đã đổi thành R2 | Gửi lại R1 | Reuse được nhận diện và xử lý theo chính sách; không sinh chuỗi token song song trái phép |
RV-09 Concurrent refresh | Hai request đồng thời dùng R1 | Atomic rotation | Không có hai nhánh token hợp lệ ngoài thiết kế |
RV-10 Cache mất invalidation | T đang active trên A/B | Revoke; chặn event tới B | B vẫn phải tuân thủ giới hạn thu hồi hoặc báo lỗi an toàn |
RV-11 Job đang chờ | Token hợp lệ lúc enqueue | Revoke trước khi worker xuất dữ liệu | Job kiểm tra lại theo hợp đồng, không tạo kết quả trái phép |
RV-12 Race với request đang chạy | Yêu cầu nhạy cảm đang xử lý | Revoke trước thời điểm commit | Hành vi đúng theo đặc tả kiểm tra lại tại điểm thực thi |

Ví dụ kiểm thử tích hợp dạng pseudo-Vitest (adapter `fixture`, `auth`, `api` do dự án cung cấp):

```ts
import { expect, it } from "vitest";

it("không nhận access token của session đã revoke", async () => {
  const user = await fixture.createUser();
  const session = await auth.signIn(user);
  const tokenBeforeRevoke = session.accessToken;
  const invoice = await fixture.createInvoiceFor(user);

  const warm = await api.exportInvoice(tokenBeforeRevoke, invoice.id);
  expect(warm.status).toBe(200);

  await auth.revokeSession(session.id);
  await fixture.waitForRevocationCommit(session.id);

  // Ví dụ giả định hợp đồng thu hồi có hiệu lực ngay sau commit.
  for (const replica of fixture.apiReplicas) {
    const response = await api.exportInvoice(
      tokenBeforeRevoke, invoice.id, { replica }
    );
    expect(response.status).toBe(401);
    expect(await fixture.exportArtifactExists(response.requestId)).toBe(false);
  }

  const unaffected = await auth.signInAnotherUserWithExportPermission();
  const control = await api.exportInvoice(unaffected.accessToken, invoice.id);
  // Fixture của bài thực hành cấp đúng quyền trên invoice cho user đối chứng.
  expect(control.status).toBe(200);
});
```

Trong hệ thống có giới hạn trễ `W`, kiểm thử tại **mốc hiệu lực đã quy định** và sau đó, dùng clock kiểm soát hoặc barrier sự kiện; tránh `sleep` cố định khiến CI chập chờn. Trước khi kết luận test PASS, cần xác nhận lệnh revoke đã commit, mọi endpoint/replica liên quan đều được thử, API không trả dữ liệu và không tạo tác dụng phụ.

Một bài test chỉ xác minh rằng endpoint `/revoke` trả HTTP `200` **không chứng minh token đã bị chặn tại resource server**.

## 10. Quan sát và kiểm toán quá trình thu hồi

Để điều tra và chứng minh hiệu lực, cần lưu:

- **Ai** yêu cầu thu hồi, **vì lý do gì**, tác động đến token/session/grant nào và phạm vi nào.
- Thời điểm yêu cầu, thời điểm commit, version mới và mốc hiệu lực theo hợp đồng.
- Kết quả invalidation, instance/consumer chưa đồng bộ và số lượng access bị từ chối hoặc vẫn `ALLOW` sau mốc hiệu lực.
- `request_id` hoặc `correlation_id` nối thao tác thu hồi với quyết định kiểm tra tại resource server.
- Kết luận sự cố, người xử lý và bằng chứng kiểm thử sau khắc phục.

**Không ghi access token, refresh token, session cookie, secret hoặc payload cá nhân vào log.** Dùng mã định danh phiên hoặc fingerprint được bảo vệ; log phải có kiểm soát truy cập và thời gian lưu theo chính sách.

Một số chỉ số đo hữu ích: `revocation_effective_lag` (thời gian từ commit đến khi không còn chấp nhận token), số `ALLOW` sai sau mốc hiệu lực, tỷ lệ cache invalidation lỗi, số refresh reuse đáng ngờ và tỷ lệ endpoint/job có test thu hồi. Kết luận “không có lỗi” cần có bằng chứng đủ độ phủ; thiếu log ở một replica phải được ghi là **chưa xác minh**, không phải PASS.

## 11. Bài tập tình huống: mất thiết bị và thu hồi quyền tenant

Một sản phẩm SaaS có hai tenant `alpha` và `beta`. Nhân viên hỗ trợ `agent-7` đang sử dụng điện thoại và laptop; mỗi thiết bị có refresh token riêng. Lúc 14:00, người này báo mất điện thoại. Quản trị viên thu hồi phiên điện thoại; laptop vẫn phải làm việc bình thường. Lúc 14:03, quyền hỗ trợ truy cập tenant `beta` cũng bị thu hồi, nhưng quyền trong `alpha` vẫn còn.

API dùng JWT access token sống 20 phút và một cache session trạng thái `active` trong 5 phút. Chỉ có refresh token của điện thoại được revoke; API chỉ kiểm chữ ký JWT mà không kiểm session hoặc quyền tại server.

**Yêu cầu:**

1. Sau 14:00, kẻ giữ điện thoại có thể tiếp tục làm gì nếu đã lấy được access token? Vì sao?
2. Cần thay đổi thiết kế gì để đạt mục tiêu “token của điện thoại bị chặn ngay sau khi thu hồi thành công” nhưng không chặn laptop?
3. Sau 14:03, cần kiểm tra điều gì để user không đọc dữ liệu `beta` mà vẫn có quyền hợp lệ trên `alpha`?
4. Hãy đề xuất ba ca test và bằng chứng thu thập.

**Gợi ý đáp án:**

- Access token JWT cũ có thể vẫn được chấp nhận đến `exp`; revoke refresh token chỉ chặn việc lấy token tương lai, không đủ thu hồi token access đang dùng.
- Cần gắn token với `session_id` có trạng thái kiểm tra đủ mới, hoặc denylist/`session_version` theo **phiên điện thoại**; bảo đảm mọi resource server tuân thủ hợp đồng. Kiểm tra đối chứng access token của laptop còn được phép.
- Sau thay đổi quyền tenant, authorization tại server phải kiểm membership/scope/ACL theo tài nguyên hiện hành, không tin mỗi claim tenant trong JWT. Yêu cầu `beta` phải `DENY` đúng hạn, yêu cầu `alpha` hợp lệ vẫn `ALLOW`.
- Kiểm thử (a) điện thoại gửi access token cũ sau revoke → `401`; (b) laptop gửi token hợp lệ cho tài nguyên `alpha` → cho phép; (c) laptop cố truy cập tài nguyên `beta` sau thu hồi → `403` hoặc `404` theo chính sách, không có dữ liệu hoặc side effect. Lưu request IDs, mốc commit, status, decision logs và danh sách replica đã thử.

## 12. Checklist trước khi coi revocation đã hoạt động

1. Đã xác định **thu hồi token, phiên, grant hay quyền** và phạm vi tenant/thiết bị bị ảnh hưởng.
2. Đã có **hợp đồng hiệu lực** và giới hạn chấp nhận `ALLOW` cũ rõ ràng.
3. Access token còn hạn vẫn được kiểm tra hiệu lực khi chính sách yêu cầu; không nhầm chữ ký hợp lệ với quyền hiện hành.
4. Mọi **API, worker, job, gateway và luồng đặc quyền** đều thực thi đúng cơ chế thu hồi.
5. Cache, replica, event trễ hoặc mất, sự cố kho trạng thái và race với cấp token mới đều có cách kiểm tra.
6. Refresh rotation là nguyên tử; phát hiện replay và giới hạn phạm vi thu hồi theo chính sách.
7. Kiểm thử bằng **token cũ thật**, có đối chứng quyền còn hợp lệ, kiểm cả phản hồi lẫn side effect và lưu bằng chứng không chứa bí mật.

**Kết luận:** Token revocation là một phần của bảo đảm phân quyền theo thời gian. Chỉ khi **đúng token hoặc phiên được vô hiệu hóa**, **các điểm thực thi áp dụng thay đổi đúng hạn** và **quyền trên từng tài nguyên/tenant vẫn được kiểm tra ở server**, hệ thống mới có thể thu hồi truy cập một cách kiểm chứng được.
