# Logout và invalidate: chấm dứt quyền truy cập của phiên và token

## Mục tiêu bài học

Trong chương **Session và token** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, bài này giải thích cách **đăng xuất (logout)** và **làm mất hiệu lực (invalidate/revoke)** các thông tin xác thực để một yêu cầu sau đó không còn được sử dụng quyền cũ. Đây là phần thực hành của phân quyền theo **chủ thể (subject), hành động (action), tài nguyên (resource), ngữ cảnh (context)**: đăng nhập chỉ xác minh danh tính, còn từng request vẫn phải được kiểm tra quyền RBAC, ABAC, quyền cấp đối tượng và tenant tại server.

Sau bài này, bạn có thể:

- Phân biệt **xóa trạng thái đăng nhập phía client**, **hủy session phía server**, **thu hồi refresh token** và **ngăn sử dụng access token**.
- Giải thích vì sao xóa cookie hoặc xóa token trong trình duyệt chưa đủ để vô hiệu hóa một bearer token đã bị lộ.
- Thiết kế logout **một thiết bị**, **tất cả thiết bị**, **thu hồi phiên bởi quản trị viên**, và xử lý người dùng đổi role hoặc rời tenant.
- Chọn chiến lược revocation phù hợp với server-side session, token có trạng thái, JWT tự chứa và các hệ thống phân tán.
- Xử lý retry, refresh rotation, race condition, cache, tác vụ nền và các kết nối dài; ghi audit và kiểm thử thời điểm quyền thực sự mất hiệu lực.

## 1. Logout, expiration và authorization là những việc khác nhau

Một người dùng Alice đăng nhập và nhận thông tin xác thực để gọi API:

```http
GET /tenants/tenant-a/invoices/INV-42
Authorization: Bearer <access-token>
```

Tại thời điểm truy cập, server có ít nhất hai nhóm kiểm tra:

1. **Authentication:** credential còn hợp lệ, chưa hết hạn, có issuer/audience đúng, chưa bị thu hồi theo cơ chế hệ thống không?
2. **Authorization:** Alice có quyền thực hiện `invoice:read` trên **hóa đơn INV-42** của **tenant-a** ở ngữ cảnh hiện tại không?

Sau khi Alice bấm **Đăng xuất**, mục tiêu là chấm dứt phiên/credential đã được chọn. Sau khi quản trị viên **gỡ role** của Alice, mục tiêu là chấm dứt **quyền tương ứng** của Alice, nhưng Alice có thể vẫn đăng nhập và có quyền khác. Hai sự kiện này cần các cơ chế, sự kiện audit và thông báo khác nhau.

| Thuật ngữ | Thay đổi điều gì? | Không đồng nghĩa với |
| --- | --- | --- |
| **Client logout** | Ứng dụng xóa trạng thái phiên, token trong bộ nhớ, điều hướng về màn đăng nhập | Token bị lộ trước đó đã bị server từ chối |
| **Session invalidation** | Server đánh dấu session không còn hoạt động hoặc xóa phiên có kiểm soát | Mọi JWT độc lập với session đều tự mất hiệu lực |
| **Refresh-token revocation** | Không cho cấp access token mới từ refresh token/nhóm token đã thu hồi | Access token đã cấp trước đó chắc chắn không thể tiếp tục dùng |
| **Access-token invalidation** | Server/API từ chối access token dù chữ ký/thời hạn có thể vẫn hợp lệ | Tự xảy ra chỉ vì người dùng đóng tab |
| **Token expiration** | Credential hết hạn theo thời gian quy định | Việc thu hồi ngay lúc người dùng bấm logout |
| **Authorization revocation** | Role, grant, membership hoặc điều kiện chính sách khiến một action chuyển ALLOW thành DENY | Người dùng phải bị logout toàn bộ phiên |

Trong HTTP, `401 Unauthorized` thường phù hợp khi credential thiếu hoặc không còn hợp lệ; `403 Forbidden` phù hợp khi người dùng đã xác thực nhưng không có quyền làm hành động yêu cầu. Với tài nguyên riêng tư, hệ thống có thể dùng `404` theo chính sách không tiết lộ sự tồn tại của resource.

## 2. Threat model: logout phải bảo vệ trước điều gì?

Hãy xét ba tình huống:

- **Máy tính dùng chung:** Alice logout, Bob mở lại ứng dụng. Bob không được thấy dữ liệu của Alice qua cookie, bộ nhớ ứng dụng, history, cache hoặc phiên server còn hoạt động.
- **Refresh token bị đánh cắp:** kẻ tấn công đã có bản sao refresh token trước khi Alice logout. Xóa token khỏi trình duyệt của Alice không ảnh hưởng bản sao đó. Server phải có cơ chế từ chối refresh token đã thu hồi.
- **Access token bị đánh cắp:** kẻ tấn công đã có JWT access token còn hạn. Nếu API chỉ kiểm tra chữ ký và `exp` mà không kiểm tra session/revocation, JWT đó vẫn dùng được cho đến khi hết hạn.

Yêu cầu bảo mật cần được viết rõ: **logout tại thiết bị hiện tại**, **logout mọi thiết bị** và **thu hồi ngay credential bị lộ** có mức bảo đảm khác nhau. Không nên ghi chung “đã logout thành công” nếu thực tế chỉ mới xóa trạng thái phía client.

### Quyền nào còn lại sau logout?

Nếu session bị vô hiệu hóa đúng cách, mọi lời gọi mới dùng session đó sẽ thất bại ở bước xác thực, **trước khi** đến quyết định cấp quyền cho invoice, user hoặc tenant. Nhưng các tác vụ nền đã khởi tạo, transaction đã commit, dữ liệu đã tải xuống và thông báo đã gửi không thể “được thu hồi” chỉ bằng logout.

Đối với yêu cầu đang xử lý khi logout xảy ra, cần định nghĩa chính sách riêng: chặn ở thời điểm nhận request, kiểm tra lại trước thao tác nhạy cảm, hủy tác vụ dài, hoặc chấp nhận các thao tác đã hoàn tất trước thời điểm revocation. Bằng chứng bảo mật phải phản ánh đúng ranh giới đó.

## 3. Logout một server-side session

Với session có trạng thái, client thường lưu **cookie phiên opaque**. Server tra cứu bản ghi session tương ứng trong kho có thẩm quyền:

```text
session = {
  id: "sid-8d2",            // ID minh họa; client thực tế nhận giá trị khó đoán
  subject_id: "usr-alice",
  tenant_context: "tenant-a",
  created_at: "...",
  expires_at: "...",
  revoked_at: null,
  authn_version: 12
}
```

Một luồng logout an toàn thường gồm:

1. Xác thực và xác định **session hiện tại** từ cookie/token đã được server kiểm chứng. Không chọn session cần hủy chỉ bằng `sessionId` do client tự khai.
2. Đánh dấu phiên đó `REVOKED` hoặc xóa phiên một cách atomic trong kho session có thẩm quyền; đảm bảo mọi lần tra cứu sau đó không coi phiên còn hiệu lực.
3. Vô hiệu hóa refresh token hoặc nhóm token gắn với phiên (nếu kiến trúc có dùng).
4. Tạo audit event để biết actor, session reference, phạm vi logout, kết quả; không ghi credential bí mật.
5. Trả phản hồi và yêu cầu client xóa cookie/bộ nhớ, dọn dữ liệu nhạy cảm đã lưu trong phạm vi ứng dụng.

Cookie nhận diện session nên dùng thuộc tính bảo vệ phù hợp như `HttpOnly`, `Secure` và `SameSite`. Khi xóa cookie phải khớp **name, Path và Domain (nếu có)** của cookie đã tạo; `Secure` và `SameSite` cần cấu hình tương thích. Một `Set-Cookie` có thời điểm hết hạn trong quá khứ làm browser xóa cookie, **nhưng không thay thế việc hủy bản ghi session trên server**.

Vì logout là hành động thay đổi trạng thái, endpoint sử dụng cookie cần được bảo vệ trước CSRF theo mô hình ứng dụng, chẳng hạn `SameSite`, kiểm tra `Origin` và/hoặc CSRF token phù hợp. Logout do request giả mạo có thể gây gián đoạn trải nghiệm người dùng và tạo sự kiện bảo mật sai lệch.

## 4. Access token và refresh token cần cơ chế khác nhau

### 4.1. Refresh token

Refresh token thường có thời hạn dài hơn access token và dùng để lấy access token mới. Khi logout, cần thu hồi token hoặc **token family** thuộc phiên được chọn để token bị lộ không thể tiếp tục tạo credential mới.

Nếu dùng **refresh-token rotation**, mỗi lần refresh thành công có thể cấp refresh token mới và đánh dấu token cũ đã dùng. Server cần xử lý refresh và logout có tính nguyên tử để tránh một request refresh đồng thời cấp token còn hoạt động sau khi logout.

Trường hợp có **refresh token reuse detection**, việc dùng lại token cũ có thể dẫn đến khóa family hoặc phiên theo chính sách. Event nên cho phép điều tra tình huống này mà không ghi raw token.

### 4.2. Access token dạng opaque

API hoặc gateway tra access token qua một kho có thẩm quyền/introspection và có thể biết trạng thái `active=false` sau khi thu hồi. Tuy vậy, nếu kết quả introspection được cache, cần tính cả độ trễ cache và invalidation vào bảo đảm revocation.

### 4.3. JWT access token tự chứa

JWT có thể được xác minh cục bộ bằng chữ ký, issuer, audience, `exp` và các điều kiện khác. **JWT đã phát hành không tự bị vô hiệu chỉ vì server ghi “logout” trong DB** nếu API không tham chiếu đến trạng thái thu hồi. Các lựa chọn thường gặp:

| Cách tiếp cận | Khả năng sau logout | Đánh đổi và yêu cầu |
| --- | --- | --- |
| JWT sống ngắn + không cấp mới sau logout | Ngăn gia hạn; JWT cũ có thể dùng đến `exp` | Đơn giản, nhưng có khoảng thời gian tồn dư |
| Kiểm tra session ID/version đáng tin tại mỗi request | Có thể từ chối JWT cũ sau khi session/revision bị thu hồi | Có tra cứu hoặc cơ chế phân phối trạng thái; phải bảo vệ cache freshness |
| Denylist theo `jti`/token hash, có TTL đến hết hạn | Từ chối token cụ thể nếu các API kiểm tra denylist | Cần lưu trữ và đồng bộ, xử lý hết hạn và sự cố tra cứu |
| Introspection / reference token | Server có thể quyết định token còn active | Phụ thuộc dịch vụ tra cứu và chính sách cache |
| Đổi key ký JWT | Có thể vô hiệu hóa hàng loạt token ký bằng key cũ | Rất rộng, ảnh hưởng nhiều người; thường không phù hợp logout một phiên |

Tùy threat model, có thể kết hợp JWT ngắn hạn với session check/denylist cho hành động nhạy cảm. Không gọi một hệ thống “thu hồi JWT tức thời” nếu các resource server tiếp tục chấp nhận JWT chỉ dựa trên `exp` và chữ ký.

## 5. Luồng logout end-to-end

```mermaid
sequenceDiagram
    autonumber
    actor A as Alice
    participant UI as Client
    participant API as Auth / Session API
    participant DB as Session + Refresh Store
    participant AU as Audit Outbox
    participant RS as Resource Server
    A->>UI: Chọn Đăng xuất
    UI->>API: POST /sessions/current/logout
    API->>API: Xác thực credential và session hiện tại
    API->>DB: Transaction: khóa session/family, revoke
    API->>AU: Lưu event trong cùng transaction
    DB-->>API: Commit
    API-->>UI: 204 + clear-cookie nếu có
    UI->>UI: Xóa state/token và dữ liệu riêng tư cục bộ
    A->>UI: Thử truy cập lại tài nguyên
    UI->>RS: Request với credential cũ nếu còn bản sao
    RS->>DB: Kiểm tra trạng thái phiên/token theo kiến trúc
    DB-->>RS: Revoked
    RS-->>UI: 401 Unauthorized
```

Sơ đồ biểu diễn kiến trúc mà **resource server có thể kiểm tra revocation**. Nếu resource server chỉ xác thực JWT offline, nhánh kiểm tra ở gần cuối không tồn tại và token cũ vẫn có thể hoạt động đến khi hết hạn.

### Ví dụ TypeScript: logout session hiện tại

Đây là mã minh họa cho ứng dụng dùng cookie phiên và refresh-token family lưu trong cơ sở dữ liệu. `requireVerifiedSession` phải xác thực credential và lấy `sessionId` từ kết quả tin cậy; lớp repository dùng cùng transaction với outbox.

```typescript
type VerifiedSession = {
  sessionId: string;
  subjectId: string;
  tenantId: string;
};

async function logoutCurrent(req: Request, res: Response) {
  const auth: VerifiedSession = await requireVerifiedSession(req);
  const operationId = req.context.requestId;

  await db.transaction(async (tx) => {
    const session = await tx.oneOrNone(
      `SELECT id, subject_id, status
       FROM sessions
       WHERE id = $1 AND subject_id = $2
       FOR UPDATE`,
      [auth.sessionId, auth.subjectId]
    );

    // Logout lặp lại: không phát event "revoked" lần thứ hai.
    if (!session || session.status === "revoked") return;

    await tx.none(
      `UPDATE sessions
       SET status = 'revoked', revoked_at = CURRENT_TIMESTAMP
       WHERE id = $1 AND subject_id = $2`,
      [auth.sessionId, auth.subjectId]
    );

    // Mọi refresh token của phiên đều bị khóa theo family.
    await tx.none(
      `UPDATE refresh_token_families
       SET revoked_at = CURRENT_TIMESTAMP
       WHERE session_id = $1 AND revoked_at IS NULL`,
      [auth.sessionId]
    );

    await tx.none(
      `INSERT INTO audit_outbox(event_id, event_type, payload)
       VALUES ($1, $2, $3)`,
      [
        newUuid(),
        "session.revoked",
        JSON.stringify({
          actor_id: auth.subjectId,
          session_ref: auth.sessionId,
          tenant_id: auth.tenantId,
          scope: "current_session",
          reason_code: "USER_LOGOUT",
          operation_id: operationId
        })
      ]
    );
  });

  // Cookie phải bị xóa với Path/Domain khớp cookie đã phát hành.
  res.clearCookie("sid", {
    path: "/",
    httpOnly: true,
    secure: true,
    sameSite: "lax"
  });
  return res.status(204).end();
}
```

Các chi tiết cần bổ sung khi triển khai thực tế:

- Hệ thống cần có **session store được kiểm tra bởi mọi resource server**, hoặc một cơ chế revocation tương đương. Nếu không, `UPDATE sessions` chưa chắc vô hiệu hóa các access token cũ.
- Refresh endpoint cũng phải khóa/kiểm tra phiên trước khi phát token mới; logout và refresh cạnh tranh phải được giải quyết bằng transaction hoặc một cơ chế atomic tương đương.
- Nếu API đang kiểm tra tình trạng active session ngay trong `requireVerifiedSession`, một request logout lặp lại sau lần đầu có thể nhận `401`. Điều này không tạo lại phiên; trạng thái ở server vẫn là revoked. Muốn API trả cùng response cho retry, cần thiết kế xác thực/idempotency riêng.
- Event `session.revoked` trong outbox phải được commit cùng transaction. Audit attempt thất bại hoặc authn failure phải được ghi bằng kênh riêng, tránh ghi “đã thu hồi” khi transaction rollback.
- Với session opaque bị lộ, không ghi nguyên giá trị cookie/session secret vào log. Có thể dùng reference nội bộ hoặc mã băm phù hợp để truy vết.

## 6. Logout trên nhiều thiết bị và thu hồi có quản trị

### Logout phiên hiện tại

Chỉ thu hồi session/refresh-token family đang dùng. Các phiên hợp lệ khác của Alice trên thiết bị khác có thể tiếp tục hoạt động. Phạm vi logout phải rõ để người dùng không hiểu nhầm rằng mọi thiết bị đã bị đăng xuất.

### Logout tất cả thiết bị

Server cần xác định các phiên thuộc **đúng principal** và thu hồi tất cả theo transaction/quy trình bền vững. Có thể dùng `user_session_epoch` hoặc `authn_version` để khiến credential phát hành theo phiên bản cũ không còn hợp lệ, **nếu resource server thực sự kiểm tra phiên bản đó**.

Nếu có hàng chục service và vùng triển khai, thời điểm mọi service nhận trạng thái thu hồi có thể khác nhau. Một thiết kế yêu cầu revocation tức thời cần đọc trạng thái mới từ nguồn có thẩm quyền hoặc cơ chế đồng bộ đáp ứng SLA; event propagation bất đồng bộ tự nó không đảm bảo tính tức thời.

### Thu hồi bởi quản trị viên hoặc hệ thống bảo mật

Admin có thể yêu cầu thu hồi session của Bob khi phát hiện xâm nhập. Quyết định này cần kiểm tra **quyền của admin** trên **session/subject/tenant bị tác động**:

```text
authorize(
  subject  = security-admin,
  action   = "session:revoke",
  resource = { target_user: Bob, target_session: S, tenant: A },
  context  = { approval, reason, risk_level, policy_version }
)
```

Không cho phép một admin của tenant A thu hồi session của tenant B chỉ vì biết `sessionId`. Không lấy `targetUserId` hoặc tenant từ URL làm bằng chứng actor có quyền. Audit phải tách **actor (admin)**, **target (Bob/session)**, **lý do**, **quyết định policy** và **kết quả thu hồi đã commit**.

### Logout khỏi SSO và identity provider

Logout ở ứng dụng thường chỉ chấm dứt phiên của **ứng dụng đó**. Phiên tại identity provider (IdP) hoặc các relying party khác có thể vẫn hoạt động. **Single Logout**, back-channel logout và các cơ chế liên kết phiên phụ thuộc giao thức/khả năng cấu hình; không nên hứa “logout tất cả ứng dụng” chỉ vì đã xóa một cookie tại một domain.

Nếu hỗ trợ federated logout, cần xác nhận sender/issuer của thông báo logout, session identifier, audience, chống replay và cách các ứng dụng nhận, xử lý, xác nhận sự kiện.

## 7. Logout khác với thu hồi role hoặc quyền trên đối tượng

Đây là điểm quan trọng đối với kiến thức RBAC, ABAC, tenant và object-level authorization của module.

Giả sử Alice đang đăng nhập, có role `invoice-editor` trong tenant A. Quản trị viên gỡ role đó, nhưng Alice vẫn là thành viên tenant A và có quyền `invoice:read:own`. Hệ thống **không bắt buộc logout Alice**; thay vào đó cần bảo đảm các yêu cầu sau khi quyền bị gỡ được đánh giá theo chính sách mới.

| Sự kiện | Ảnh hưởng xác thực | Ảnh hưởng phân quyền cần có |
| --- | --- | --- |
| Alice logout phiên hiện tại | Session/credential của phiên được vô hiệu | Request mới dùng phiên đó không được vào bước truy cập dữ liệu |
| Admin gỡ role `invoice-editor` | Alice có thể vẫn đăng nhập | `invoice:update` chuyển thành DENY khi không còn đường quyền khác |
| Alice bị xóa khỏi tenant A | Session có thể vẫn tồn tại ở tenant khác | Mọi API tenant A phải kiểm tra lại membership và từ chối |
| Chủ sở hữu hóa đơn đổi từ Alice sang Bob | Không ảnh hưởng token/session | Quyền owner-level được tính lại trên resource hiện hành |
| Session bị đánh dấu rủi ro cao | Có thể yêu cầu xác thực lại hoặc thu hồi phiên | ABAC thay đổi theo trạng thái bảo mật phiên |
| Bob vẫn có một role khác cấp cùng permission | Credential không đổi | Effective access có thể vẫn ALLOW; không kết luận từ một role assignment |

**Lỗi thường gặp:** nhúng role vào JWT và tin claim đó cho đến `exp`, dù role đã bị thu hồi. Nếu yêu cầu cấp quyền phải phản ánh thay đổi gần như ngay lập tức, cần revision/membership lookup, introspection, token ngắn hạn, invalidation phù hợp hoặc kết hợp các cơ chế; không thể dựa vào “logout sau một lúc” để thay thế kiểm tra quyền theo dữ liệu hiện hành.

## 8. Cache, nhiều node và khoảng trễ thu hồi

Trong môi trường microservice, revocation có thể được lưu ở Session Service rồi phát event đến API Gateway, Auth middleware, Redis cache và WebSocket node.

```mermaid
flowchart TD
    U[Logout hoặc admin revoke] --> S[Session/Token Store]
    S --> E[Phát event qua outbox]
    E --> G[Gateway cache]
    E --> A[API A cache]
    E --> B[API B cache]
    E --> W[WebSocket / worker]
    G --> C[Request mới phải đọc trạng thái hợp lệ]
    A --> C
    B --> C
    W --> C
```

Cần xác định **cửa sổ stale tối đa** được chấp nhận:

- Nếu API chỉ kiểm tra một session record từ nguồn có thẩm quyền mỗi lần, thời điểm revocation commit có thể là mốc bảo đảm cho request bắt đầu **sau commit** (vẫn phải xét replica và transaction race).
- Nếu cache trạng thái session trong 60 giây, API có thể tin phiên đã bị thu hồi thêm tối đa khoảng cache TTL hoặc hơn nếu invalidation lỗi.
- Nếu JWT được xác minh hoàn toàn offline, cửa sổ tồn dư có thể kéo dài đến `exp`, bất kể session DB đã cập nhật.
- Nếu hệ thống phát event nhưng consumer bị mất kết nối, phải có retry, theo dõi backlog, và chính sách khi không xác nhận được trạng thái mới.

Với thao tác có rủi ro cao như chuyển tiền, xuất dữ liệu nhạy cảm hoặc quản trị role, thường cần kiểm tra lại session và **authorization policy** tại điểm thực thi gần thời gian thao tác; cache ALLOW quá lâu có thể vượt qua thu hồi role hoặc session.

**Fail closed:** nếu resource server không thể xác minh một điều kiện bắt buộc cho quyền truy cập nhạy cảm, không coi session là active chỉ vì cache gần nhất từng là active. Phản hồi lỗi vận hành cần được thiết kế riêng; không làm lộ thông tin nội bộ vào response.

## 9. Race condition, request đang bay và tác vụ nền

### Refresh đồng thời với logout

Xét timeline:

```text
T1  Refresh endpoint xác thực refresh token của Alice.
T2  Logout endpoint thu hồi session và refresh-token family.
T3  Refresh endpoint phát token mới nếu không kiểm tra trạng thái sau T2.
```

Nếu refresh và logout chỉ kiểm tra độc lập, phiên vừa logout có thể “sống lại”. Cần dùng locking/CAS/transaction với trạng thái phiên và family, hoặc một cơ chế điều phối có bảo đảm tương đương. Trong transaction refresh, **không phát token mới nếu session hoặc family đã revoked**. Sau khi logout commit, các API vẫn phải từ chối access token của phiên cũ theo cơ chế revocation đã chọn.

### Request đã bắt đầu trước logout

Một request dài bắt đầu trước khi Alice logout có thể đang thực hiện báo cáo. Chính sách cần quy định:

- Request đang xử lý được phép hoàn tất, hay phải kiểm tra session lại trước bước xuất/commit?
- Nếu có hành động nhạy cảm, cần kiểm tra **quyền trên đúng tài nguyên** ngay trước thao tác theo yêu cầu nghiệp vụ.
- Audit ghi nhận thời điểm request, thời điểm policy decision và thời điểm commit; không suy rằng một request sau logout nếu chỉ nhìn vào timestamp kết thúc.

### WebSocket và kết nối dài

Xác thực tại thời điểm kết nối chỉ là một mốc. Nếu session bị thu hồi sau khi WebSocket được mở, server phải có chiến lược đóng kết nối hoặc đánh giá lại trạng thái khi nhận message/có event revocation. Không coi kết nối đang mở là quyền vĩnh viễn.

### Background job và message queue

Job có thể đã được enqueue khi Alice còn quyền. Sau khi Alice logout, worker vẫn là một **service principal** riêng và không tự mất quyền của mình. Chính sách phải quy định job được phép tiếp tục dưới quyền workload hay cần kiểm tra lại ủy quyền của Alice trước khi xuất dữ liệu.

Payload chứa `requestedBy=alice` không phải chứng cứ còn quyền; cần sử dụng ngữ cảnh đã xác thực, ủy quyền có hạn và kiểm tra tenant/resource tại điểm thực thi. Điều này cũng áp dụng khi user bị thu hồi role hoặc rời tenant trong thời gian job chờ.

## 10. Audit, phản hồi API và bảo vệ dữ liệu phía client

Một audit event cho logout thành công có thể có dạng:

```json
{
  "event_type": "session.revoked",
  "timestamp": "2026-11-28T10:15:30Z",
  "actor": { "kind": "user", "id": "usr-alice" },
  "target": { "kind": "session", "reference": "session-ref-28" },
  "action": "session:revoke",
  "scope": "current_session",
  "reason_code": "USER_LOGOUT",
  "outcome": "COMMITTED",
  "request_id": "req-2ef",
  "policy_version": "authz-v12"
}
```

Nếu quản trị viên thu hồi tất cả phiên của Bob thì actor là **admin**, target là **Bob và các phiên của Bob**. Trường `scope` cần phản ánh `all_sessions`, có thể thêm `approval_ref` và kết quả từng session hoặc batch. Một event “logout completed” không được ghi nếu transaction chưa commit.

Log nên giúp phân biệt:

- **User-initiated logout**, **administrator-initiated revocation**, **suspicious refresh reuse**, **session expiration** và **revoke failed**.
- **Chỉ yêu cầu**, **đã xác thực**, **được phép**, **đã commit**, và **đã lan truyền đến service đích**.
- **Session đã revoked** với **authorization grant đã revoked**; hai loại không có cùng ý nghĩa.

Không ghi raw access token, refresh token, cookie hoặc mật khẩu. Nếu cần ID cho đối soát, dùng reference không bí mật hoặc digest phù hợp và bảo vệ quyền xem log. Hệ thống log/audit cần tránh mất event sau commit, ví dụ thông qua transactional outbox với retry và chống trùng.

### Client vẫn cần làm gì?

Sau khi server xác nhận logout, UI nên dọn state authentication, in-memory credentials, dữ liệu cache cá nhân theo user/tenant, dữ liệu nhạy cảm trong storage nếu đã sử dụng, và đóng subscription/kết nối gắn với session. Tuy nhiên **client cleanup là biện pháp hỗ trợ trải nghiệm và hạn chế rò rỉ trên thiết bị**, không được dùng làm bằng chứng revoke cho server.

Với SPA, nên có cơ chế đồng bộ trạng thái logout giữa các tab cùng origin để tab khác không tiếp tục hiển thị cache riêng tư. Với ứng dụng offline, dữ liệu đã đồng bộ hoặc tải về phải có chính sách bảo vệ và xóa riêng; logout không thể làm mất hiệu lực bản sao đã được người dùng lưu ngoài ứng dụng.

## 11. Ma trận kiểm thử logout và invalidate

Chuẩn bị Alice/Bob, tenant A/B, hai phiên của Alice (`session-1` trên laptop, `session-2` trên điện thoại), access token ngắn hạn, refresh-token family và API `invoice:read` / `invoice:export`.

| Tình huống | Kết quả cần xác minh |
| --- | --- |
| Alice logout `session-1` | Session-1 bị thu hồi; request mới dùng nó thất bại; session-2 vẫn active nếu logout chỉ một thiết bị |
| Alice chọn “logout tất cả thiết bị” | Mọi session thuộc Alice bị thu hồi theo SLA; Bob không bị ảnh hưởng |
| Browser xóa cookie nhưng server chưa thu hồi session | Test phát hiện server còn chấp nhận credential nếu có bản sao; chưa đạt yêu cầu server-side logout |
| Refresh token bị đánh cắp trước logout | Sau logout, token/family không thể đổi lấy access token mới |
| Access JWT còn `exp` nhưng session bị thu hồi | API có revocation check từ chối; nếu thiết kế chỉ dùng offline JWT, test đo và ghi nhận cửa sổ tồn dư |
| Refresh chạy đồng thời logout | Không tạo session/token còn active sau khi logout commit |
| Gửi logout lại (retry) | Không tạo lại session, không phát nhiều event “revoked” cho cùng thay đổi |
| Token sai chữ ký, issuer, audience hoặc hết hạn | 401 nhất quán; không cho thao tác dữ liệu |
| Admin tenant A thử thu hồi session user tenant B | DENY; không làm thay đổi session tenant B; audit actor và target chính xác |
| Role `invoice-editor` của Alice bị gỡ, session vẫn active | Alice vẫn có thể xác thực; `invoice:update` bị DENY nếu không còn grant khác |
| Alice bị xóa membership tenant A | Mọi request dữ liệu tenant A bị từ chối kể cả khi phiên ở tenant khác còn hoạt động |
| Session store lỗi khi API yêu cầu revocation check | Không dùng kết quả stale ALLOW để truy cập dữ liệu nhạy cảm |
| Redis cache/session replica nhận event chậm | Đo khoảng trễ; bảo đảm ranh giới SLA đã định |
| WebSocket được mở trước logout | Kết nối bị đóng hoặc bị từ chối message mới theo chính sách |
| Export job đã enqueue trước logout | Quyết định tiếp tục/dừng phù hợp với chính sách workload/delegation và tenant |
| Logout từ một tab, tab khác còn mở | Tab khác dọn session UI/cache theo cơ chế liên tab và API từ chối credential đã revoked |
| User logout khỏi ứng dụng nhưng IdP session còn | Không khẳng định IdP hoặc ứng dụng khác đã logout nếu chưa có federated logout |
| Audit store không sẵn sàng | Hành vi tuân thủ yêu cầu durability; event không ghi sai COMMITTED khi transaction rollback |

### Ví dụ kiểm thử tích hợp (pseudocode)

```typescript
const session1 = await loginAs("alice", "laptop");
const session2 = await loginAs("alice", "phone");

expect(await getInvoice(session1, "tenant-a", "INV-42")).toHaveStatus(200);

await logoutCurrentSession(session1);

// Kiểm thử bằng bản sao credential cũ, không chỉ xem UI đã xóa cookie.
expect(await getInvoice(session1, "tenant-a", "INV-42")).toHaveStatus(401);
expect(await refresh(session1.refreshToken)).toBeRejected();

// Logout một phiên không mặc định ảnh hưởng thiết bị còn lại.
expect(await getInvoice(session2, "tenant-a", "INV-42")).toHaveStatus(200);

await logoutAllSessions(session2);
expect(await getInvoice(session2, "tenant-a", "INV-42")).toHaveStatus(401);

const events = await auditStore.find({ actorId: "alice" });
expect(events).toIncludeCommittedRevocation("current_session");
expect(events).toIncludeCommittedRevocation("all_sessions");
```

Ví dụ giả định hạ tầng kiểm thử có `loginAs`, `getInvoice`, `refresh`, `auditStore`. Trong môi trường thực, cần kiểm thử riêng token/session có lỗi, race refresh/logout, cửa sổ đồng bộ của các service, thao tác xuất dữ liệu và các hành động đòi quyền đặc biệt. Không dùng `sleep` tùy ý thay cho việc xác minh revision/trạng thái revocation thực sự.

## 12. Bài tập vận dụng

Một ứng dụng quản lý dữ liệu khách hàng có **API Gateway**, **Identity Service**, **Report Service** và **Export Worker**. Alice là quản trị tenant A. Một access JWT sống 15 phút đã được cấp cho Alice, refresh token sống 30 ngày; Report Service xác minh JWT offline. Lúc 10:00, Alice logout trên laptop. Lúc 10:01, admin thu hồi role `customer:export` của Alice; đến 10:03, một export job đã xếp hàng từ 09:59 bắt đầu chạy.

Hãy trả lời:

1. Nếu logout chỉ xóa cookie phía browser, access JWT bị lộ trước đó có thể tiếp tục dùng không? Vì sao?
2. Những gì Identity Service phải thu hồi để chặn refresh token bị đánh cắp? Report Service cần kiểm tra thêm gì để từ chối JWT còn `exp`?
3. Vì sao gỡ `customer:export` là **authorization revocation** khác với logout? Đặt điểm kiểm tra ở đâu để không xuất dữ liệu tenant khác hoặc dữ liệu không còn quyền?
4. Export Worker được phép chạy job 09:59 trong trường hợp nào? Khi nào phải kiểm tra lại quyền Alice tại 10:03?
5. Nêu các mốc audit cần có để chứng minh logout đã commit, quyền export bị gỡ và worker đã cho phép hoặc từ chối export dựa trên policy hiện hành.
6. Viết tối thiểu sáu test cho access JWT cũ, refresh token, hai phiên đồng thời, khác tenant, job chạy trễ và cache revocation stale.

**Ghi nhớ:** Logout có giá trị bảo mật khi **server có thể ngăn dùng lại phiên và token theo phạm vi đã công bố**. Việc này cần đi cùng expiration, revocation được các resource server thực thi, xử lý refresh/transaction đồng thời, audit và kiểm thử. Với hệ thống phân quyền, **thay đổi role, tenant hoặc quyền đối tượng phải được đánh giá lại tại server** dù session vẫn tồn tại; còn logout phải chấm dứt quyền truy cập của credential đã thu hồi ngay cả khi một token cũ từng hợp lệ.
