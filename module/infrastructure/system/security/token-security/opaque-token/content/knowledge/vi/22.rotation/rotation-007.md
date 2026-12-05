# Phát hiện reuse trong refresh token rotation của OAuth 2.0

## 1. Bài toán: một refresh token bị sử dụng lần thứ hai

Một ứng dụng mobile có **refresh token R1** và **access token A1**. Khi A1 sắp hết hạn, ứng dụng gửi R1 đến **Authorization Server (AS)** để nhận **access token A2** và **refresh token R2**. Theo chính sách **refresh token rotation**, R1 bị tiêu thụ và không còn được sử dụng để xin token mới.

Sau đó AS lại nhận một request chứa **R1**. Có hai khả năng:

- Kẻ tấn công đã sao chép R1 và đang cố đổi token.
- Client hợp lệ gửi lại R1 vì request trước bị timeout, response mất trên mạng hoặc có hai tiến trình refresh đồng thời.

AS **không thể luôn xác định chắc chắn** bên nào là kẻ tấn công chỉ từ việc thấy R1 được dùng lại. Tuy nhiên, việc trình một **refresh token đã được rotation/tiêu thụ** là tín hiệu quan trọng: một bản sao credential cũ vẫn đang được sử dụng. Cơ chế **reuse detection** giúp AS phát hiện tín hiệu này và thực hiện biện pháp giảm thiểu theo chính sách.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, chủ đề nằm ở chương **Rotation**. Cơ chế phát hiện reuse là phần bảo vệ **vòng đời refresh token** và liên hệ với **opaque access token, introspection RFC 7662, scope, audience, thu hồi, caching và khả năng chịu lỗi**. Bảo vệ refresh token giúp giảm khả năng kẻ tấn công liên tục xin access token mới; RS vẫn phải kiểm tra access token hiện có theo chính sách.

> **Ý chính:** Reuse detection trong refresh token rotation là **phát hiện một refresh token đã bị thay thế hoặc tiêu thụ nhưng lại xuất hiện trong một yêu cầu refresh mới**, rồi vô hiệu hóa đường cấp token còn lại theo chính sách. Nó **không** có nghĩa mọi lần sử dụng lại một **access token** đều là tấn công.

## 2. Những khái niệm phải phân biệt

| Khái niệm | Ý nghĩa | Có mặc nhiên là hành vi nguy hiểm không? |
| --- | --- | --- |
| **Access token reuse** | Client dùng cùng access token gọi API nhiều lần trước khi hết hạn | **Không**; Bearer access token thường dùng cho nhiều request |
| **Refresh token reuse sau rotation** | Refresh token R1 đã bị thay bằng R2 nhưng được trình lại tại token endpoint | **Có tín hiệu bất thường**; cần xử lý theo chính sách |
| **Refresh token replay** | Một bản sao refresh token bị sử dụng bởi bên không được phép | Nguy hiểm; có thể được phát hiện khi các bên cùng dùng dòng rotation |
| **Concurrent refresh** | Hai request hợp lệ cùng gửi R1 gần như đồng thời | Có thể tạo tín hiệu giống replay nếu Client không phối hợp |
| **Lost response / retry** | AS đã commit rotation nhưng Client không nhận R2, nên retry R1 | Có thể gây false positive về nguồn gốc tấn công |
| **Refresh token family** | Chuỗi các refresh token kế tiếp thuộc một grant/session | Dùng để xác định token hiện hành và phạm vi xử lý khi reuse |
| **Token revocation** | Làm token/grant không còn được chấp nhận | Biện pháp thực thi sau khi phát hiện hoặc theo yêu cầu riêng |
| **Sender-constrained token** | Token ràng buộc với khóa hoặc chứng chỉ của bên sử dụng | Có thể ngăn bản sao token được dùng nếu không có proof hợp lệ |

Trong một triển khai, tên trạng thái `ACTIVE`, `ROTATED` hay `COMPROMISED` là **quy ước nội bộ**, không phải enum chuẩn của OAuth 2.0. Cũng không nên đánh đồng **refresh token family** với toàn bộ các grant của người dùng; một tài khoản có thể có nhiều Client, thiết bị và phiên độc lập.

## 3. Vì sao refresh token cần bảo vệ mạnh hơn một chuỗi ngẫu nhiên?

Một refresh token hợp lệ thường có thể được dùng để xin **access token mới** mà không bắt người dùng nhập lại mật khẩu mỗi lần. Vì vậy, nếu bị đánh cắp, nó có thể duy trì khả năng truy cập lâu hơn một access token ngắn hạn.

Ví dụ:

```text
Access token A1:
  scope = "orders.read"
  audience = "orders-api"
  expires_in = 900 seconds

Refresh token R1:
  tied_to = "client:orders-mobile / grant:G7"
  allowed_scope = "orders.read"
  refresh policy = rotating
```

Nếu kẻ tấn công chỉ lấy được A1, nó không mặc nhiên đổi A1 thành access token mới. Nếu lấy được R1 và có thể đáp ứng những ràng buộc của token endpoint, nó có thể thử refresh để nhận token mới. **Rotation** làm mỗi refresh token chỉ có một lần tiêu thụ thành công theo chính sách; **reuse detection** giúp nhận biết khi token cũ bị trình lại.

Tuy nhiên, **rotation một mình không bảo đảm kẻ tấn công chưa bao giờ xin được token**. Nếu kẻ tấn công dùng R1 trước Client hợp lệ, nó có thể nhận R2. Việc Client hợp lệ sau đó dùng R1 sẽ làm AS nhận ra reuse; **biện pháp xử lý phải chặn dòng token còn hiệu lực**, không chỉ từ chối yêu cầu thứ hai.

**Không cấp phạm vi quyền mới chỉ vì refresh thành công.** AS vẫn phải kiểm tra Client, grant, scope, audience, thời hạn và chính sách hiện hành; request refresh không được vượt quyền của grant ban đầu.

## 4. Quan hệ với RFC 9700 và các RFC liên quan

**OAuth 2.0 Security Best Current Practice (RFC 9700)** mô tả yêu cầu giảm nguy cơ **replay của refresh token**. Đối với refresh token cấp cho **public Client**, AS phải sử dụng cơ chế phát hiện replay như **sender-constrained refresh token** hoặc **refresh token rotation**.

Với rotation, AS phát refresh token mới trong mỗi lần refresh phù hợp, vô hiệu hóa token trước và **duy trì mối liên hệ giữa các token**. Nếu một token cũ xuất hiện lại, AS phát hiện khả năng có hai bên đang sử dụng cùng dòng token. Khi không thể xác định bên hợp lệ, một biện pháp theo mô hình được mô tả là **vô hiệu hóa refresh token đang active trong chuỗi đó**, khiến các bên phải hoàn tất một authorization grant mới để tiếp tục.

Các chuẩn liên quan:

| Chuẩn | Vai trò với bài toán reuse |
| --- | --- |
| **RFC 6749** | Refresh Token Grant tại token endpoint, kiểm tra Client và grant, phản hồi token/error |
| **RFC 9700** | OAuth 2.0 Security BCP: phòng chống replay và bảo vệ refresh token |
| **RFC 7009** | Token revocation endpoint; phân biệt yêu cầu revoke với reuse detection nội bộ AS |
| **RFC 7662** | Token introspection; RS xác minh opaque access token qua `active` và metadata |
| **RFC 8705** | mTLS client authentication và certificate-bound access token trong profile liên quan |
| **RFC 9449** | DPoP: chứng minh bên gửi sở hữu khóa, phục vụ sender-constraining trong ngữ cảnh được hỗ trợ |

**Không được suy ra rằng RFC 6749 bắt buộc mọi refresh token đều phải rotation**, hay RFC 9700 định nghĩa một API JSON `reuse_detected` mà RS nào cũng có thể gọi. Cơ chế đánh dấu family, xử lý cảnh báo, thời gian giữ tombstone và trải nghiệm đăng nhập lại là **thiết kế của AS/hệ thống**.

## 5. Mô hình trạng thái của refresh token rotation

Một mô hình dễ hiểu dùng bốn nhóm trạng thái nội bộ:

| Trạng thái | Ý nghĩa | Có thể dùng xin token mới? |
| --- | --- | --- |
| **ACTIVE** | Refresh token hiện hành của một family, còn hạn và hợp lệ | Có, nếu Client/grant/policy đều hợp lệ |
| **ROTATED / CONSUMED** | Refresh token cũ đã được đổi lấy successor | **Không**; việc dùng lại có thể kích hoạt reuse detection |
| **REVOKED** | Token/family bị vô hiệu theo chính sách hoặc theo yêu cầu | Không |
| **EXPIRED** | Quá hạn được AS cho phép | Không |

Một **token family** có thể được biểu diễn:

```text
Family F7, thuộc Client C1, Grant G7

R1 (ROTATED) --> R2 (ROTATED) --> R3 (ACTIVE)

Khi nhận R1 hoặc R2 lần nữa:
  detected_reuse = true (nếu trạng thái và policy xác nhận)
  hành động: revoke token ACTIVE / family / grant theo quy định

Khi nhận R3:
  nếu hợp lệ -> consume R3, sinh R4, cập nhật family một cách nguyên tử
```

```mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Rotated: Refresh thành công, tạo successor
    Active --> Revoked: Thu hồi/family compromise
    Active --> Expired: Hết hạn
    Rotated --> ReuseDetected: Trình token cũ lần nữa
    ReuseDetected --> FamilyRevoked: Chặn dòng token active
    Rotated --> [*]: Dọn tombstone sau retention
    FamilyRevoked --> [*]
    Revoked --> [*]
    Expired --> [*]
```

**Tombstone** là bản ghi tối thiểu giữ bằng chứng rằng R1 từng tồn tại và đã được rotation. Nếu xóa ngay mọi dấu vết R1, AS có thể chỉ biết “token không tồn tại”, khó phân biệt reuse với một chuỗi ngẫu nhiên không hợp lệ.

Tuy nhiên, một **token quá hạn từ lâu** không nhất thiết phải gây thu hồi family hiện tại. AS cần quy tắc retention, trạng thái family và cửa sổ phát hiện rõ; không giữ dữ liệu vô hạn hoặc coi mọi token lạ là chứng cứ chắc chắn của tấn công.

## 6. Luồng rotation hợp lệ: dùng R1 đúng một lần

Trong một confidential Client, yêu cầu có thể có Client authentication. Với public Client, phương thức xác thực và ràng buộc refresh token phải phù hợp đăng ký và chính sách, **không giả định public Client có thể giữ client secret**.

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=rt_example_R1&scope=orders.read
```

AS xác minh R1, grant và Client rồi trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "otk_example_A2",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read",
  "refresh_token": "rt_example_R2"
}
```

Các giá trị token trên chỉ là **placeholder**, không phải cấu trúc do OAuth 2.0 bắt buộc. Với rotation, trạng thái R1 và R2 phải được cập nhật **trong một thao tác có tính nguyên tử thích hợp**:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp lệ
    participant A as Authorization Server
    participant S as Kho refresh family
    C->>A: POST /token với R1
    A->>A: Xác thực Client và kiểm tra grant/policy
    A->>S: Khóa/kiểm tra family F7 + R1 ACTIVE
    S-->>A: R1 hiện hành, hợp lệ
    A->>S: Transaction: consume R1, tạo digest R2, set current=R2
    S-->>A: Commit thành công
    A-->>C: Access A2 và refresh R2
    Note over C: Client thay R1 bằng R2 an toàn
```

**Không trả R2 cho Client trước khi state thay thế được commit bền vững.** Nếu AS gửi token mới rồi crash trước khi lưu bản ghi, Client có thể nhận một token mà AS không xác minh được.

## 7. Kẻ tấn công dùng R1 trước Client hợp lệ

Điều nguy hiểm là kẻ tấn công có thể đến **trước**:

```mermaid
sequenceDiagram
    autonumber
    participant X as Attacker giữ R1 bị lộ
    participant A as Authorization Server
    participant S as Refresh family F7
    participant C as Client hợp lệ
    X->>A: Refresh bằng R1
    A->>S: R1 hiện ACTIVE?
    S-->>A: Có
    A->>S: Consume R1, tạo R2, current=R2
    A-->>X: A2 + R2 nếu attacker đáp ứng mọi ràng buộc
    C->>A: Refresh bằng R1
    A->>S: R1 hiện ROTATED?
    S-->>A: Có, family active với R2
    A->>S: Đánh dấu reuse, revoke R2/family
    A-->>C: invalid_grant
    Note over A: Không thể chỉ từ lần reuse xác định bên nào hợp lệ
```

Nếu AS chỉ trả `invalid_grant` cho Client hợp lệ mà **vẫn để R2 của attacker active**, reuse detection hầu như không ngăn được mục tiêu duy trì quyền truy cập. Chính sách cần **xử lý refresh token còn active trong family**, phù hợp RFC 9700 và threat model.

Trong mô hình này, kẻ tấn công đã có thể nhận **A2**, một access token còn hạn. Cần quyết định **có thu hồi cả access token đã cấp từ family/compromised grant** hay không; nếu chỉ thu hồi refresh token, A2 có thể tiếp tục được RS chấp nhận đến hết hạn hoặc tới khi AS đánh dấu inactive. Với opaque access token, AS có thể kiểm tra grant/family state khi introspection.

Một hạn chế quan trọng: nếu chỉ **một** bên sử dụng R1 và không bao giờ có lần dùng lại, rotation **không tự phát hiện** nó bị đánh cắp. Sender-constraining, bảo vệ lưu trữ Client và giám sát issuance vẫn cần thiết.

## 8. Kẻ tấn công dùng R1 sau Client hợp lệ

Trường hợp ngược lại:

1. Client hợp lệ dùng R1, AS commit R1 → R2 và cấp A2.
2. Kẻ tấn công dùng bản sao R1 sau đó.
3. AS thấy R1 đã `ROTATED`, đánh dấu reuse và revoke family hoặc refresh token active R2 theo chính sách.
4. Client hợp lệ không thể tiếp tục refresh bằng R2, phải reauthorize/reauthenticate.

Tác động: cả người dùng hợp lệ cũng có thể bị buộc đăng nhập lại. Đó là **đánh đổi được chủ đích** để ngăn một dòng refresh credential có thể đã bị nhân bản tiếp tục sống.

**Không tự gửi R2 cho request dùng lại R1.** Làm vậy có thể đưa successor đang active cho kẻ tấn công, biến rotation thành không có tác dụng chống replay. Bất kỳ cơ chế retry/idempotency nào cũng phải được thiết kế tường minh với threat model và ràng buộc đủ mạnh, không đơn giản trả token cũ từ cache cho mọi ai biết R1.

## 9. Điều kiện nào được coi là reuse?

**Không phải mọi lần refresh thất bại đều là reuse**. AS cần phân loại chính xác:

| Trạng thái/điều kiện | Ý nghĩa | Hành động minh họa |
| --- | --- | --- |
| Token không tồn tại trong kho | Chuỗi lạ hoặc token đã được dọn theo retention | Từ chối; không tự tìm family ngẫu nhiên để revoke |
| Token còn ACTIVE, đúng Client/grant và còn hạn | Refresh hợp lệ nếu ràng buộc khác đạt | Rotation atomically |
| Token ROTATED, family còn active | **Replay/reuse signal** | Mark compromise và revoke active family theo policy |
| Token ROTATED, family đã REVOKED | Credential cũ đã vô hiệu | Từ chối, audit phù hợp, tránh xử lý lặp gây side effect |
| Token EXPIRED | Đã hết hạn | Từ chối; xem chính sách có cần cảnh báo thêm không |
| Token ACTIVE nhưng thuộc Client khác | Token/client binding không khớp | Từ chối; không cho Client khác đổi token |
| Token ACTIVE nhưng sender proof không hợp lệ | Bên gửi không chứng minh binding | Từ chối; audit/suspicious event theo policy |
| Token ACTIVE nhưng grant/security epoch bị revoke | Grant không còn quyền | Từ chối, không phát successor |
| Token đã rotation nhưng retry hợp lệ do response mất | Có thể trông như reuse | Phải chọn chính sách xử lý lỗi mạng/false positive từ trước |

**Độ tin cậy của phân loại phụ thuộc vào state store và retention.** Token `ROTATED` phải được giữ cùng quan hệ family ít nhất trong thời gian cần phát hiện replay, theo giới hạn lưu trữ đã phê duyệt.

Không trả thông điệp cho Client kiểu “R1 được kẻ tấn công dùng lúc 10:00 tại địa chỉ X” nếu không có quyền và quy trình xác minh phù hợp; nó có thể tiết lộ dữ liệu an ninh hoặc định danh.

## 10. Vì sao kiểm tra `if active` rồi `update` không đủ?

Xét hai request refresh R1 đến hai AS instance cùng lúc:

```text
AS-1: SELECT R1 -> ACTIVE
AS-2: SELECT R1 -> ACTIVE

AS-1: tạo R2, UPDATE R1 -> ROTATED
AS-2: tạo R3, UPDATE R1 -> ROTATED

Kết quả nguy hiểm:
  hai request đều được cấp successor,
  family có hai nhánh,
  reuse detection không kích hoạt đúng.
```

Đây là race **time-of-check/time-of-use (TOCTOU)**. Cần một **điểm quyết định nguyên tử** để chỉ một request được tiêu thụ R1:

- Transaction với row lock và ràng buộc trạng thái family;
- Compare-and-swap có điều kiện và kiểm tra chính xác số hàng cập nhật;
- Cơ chế đồng thuận/serializable transaction phù hợp khi có nhiều vùng;
- Unique constraint/index và kho có bảo đảm nhất quán cho `current_token`.

**Lock in-memory** của một AS instance không đủ khi có nhiều instance hoặc region. Redis lock không tự bảo đảm an toàn nếu nguồn state và lock có mô hình failure khác nhau; phải xem xét atomicity thực tế của kho lưu trữ và partition.

## 11. Thiết kế token family và bản ghi dùng để phát hiện reuse

Ví dụ schema **PostgreSQL minh họa**, không phải cấu trúc OAuth chuẩn:

```sql
CREATE TABLE oauth_refresh_families (
  family_id UUID PRIMARY KEY,
  issuer_id TEXT NOT NULL,
  client_id TEXT NOT NULL,
  grant_id TEXT NOT NULL,
  subject_ref TEXT,
  current_token_id UUID,
  state TEXT NOT NULL CHECK (state IN ('ACTIVE', 'REVOKED', 'COMPROMISED')),
  security_version BIGINT NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL,
  revoked_at TIMESTAMPTZ
);

CREATE TABLE oauth_refresh_tokens (
  token_id UUID PRIMARY KEY,
  family_id UUID NOT NULL REFERENCES oauth_refresh_families(family_id),
  token_digest BYTEA NOT NULL UNIQUE,
  parent_token_id UUID,
  successor_token_id UUID,
  state TEXT NOT NULL CHECK (
    state IN ('ACTIVE', 'ROTATED', 'REVOKED', 'EXPIRED')
  ),
  issued_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  consumed_at TIMESTAMPTZ,
  last_reuse_seen_at TIMESTAMPTZ
);

CREATE INDEX oauth_refresh_tokens_family_idx
  ON oauth_refresh_tokens(family_id);
```

Những điểm quan trọng:

1. **`token_digest` không phải raw refresh token.** AS tạo refresh token ngẫu nhiên bằng CSPRNG, lưu digest/HMAC tra cứu và trả giá trị thô cho Client đúng lúc phát hành.
2. **`family_id`** gắn các token kế tiếp vào cùng luồng rotation, giúp tìm active successor và xác định phạm vi phản ứng.
3. **`current_token_id`** chỉ token hiện hành nếu family ACTIVE; trong thực tế cần ràng buộc toàn vẹn để chống hai current token.
4. **`parent_token_id`/`successor_token_id`** phục vụ audit có giới hạn và theo dõi lineage; không được dùng chúng để cấp quyền khi chưa xác minh token.
5. **`security_version`** có thể hỗ trợ concurrency/epoch; ý nghĩa phải được định nghĩa rõ.
6. Cần thêm **tenant, token type, key version, audience/resource, scope, grant/security state** ở vị trí thích hợp theo kiến trúc.
7. Có **chính sách retention** cho ROTATED/tombstone, audit và bảo vệ PII. Không giữ raw bearer credential trong audit hoặc sự kiện.

Để tránh token type confusion, nên **phân tách lookup domain giữa access và refresh token**, ví dụ dùng HMAC khác khóa hoặc prefix mục đích. Không chấp nhận access token ở refresh endpoint chỉ vì cùng dạng chuỗi opaque.

## 12. Thuật toán rotation nguyên tử và xử lý token đã tiêu thụ

Một bản thiết kế logic:

```text
refresh(raw_refresh, authenticated_client, proof):
  1. Xác thực caller theo client type/phương thức đăng ký.
  2. Validate cấu trúc, giới hạn kích thước; tính digest để lookup.
  3. Bắt đầu transaction có consistency phù hợp.
  4. Lock bản ghi refresh token và family liên quan theo thứ tự cố định.
  5. Đối chiếu issuer, client_id, grant, sender-binding,
     expires_at, family state và security epoch.
  6. Nếu token ACTIVE và là current:
       - Tạo raw successor bằng CSPRNG.
       - Lưu digest successor, liên kết parent/child.
       - Đánh dấu token cũ ROTATED/consumed_at.
       - Trỏ family.current_token_id sang successor.
       - Phát access token mới với scope/audience hợp lệ.
       - Commit; sau commit mới trả raw successor.
  7. Nếu token ROTATED và family ACTIVE:
       - Ghi reuse event/compromise và revoke family/current.
       - Commit; trả lỗi generic.
  8. Nếu token lạ/expired/revoked:
       - Từ chối theo policy; không tự cấp successor.
```

**Access token mới cũng cần trạng thái có thể xác minh**, đặc biệt khi đó là opaque reference token. Nếu một database transaction không bao trùm state của access token mới, phải thiết kế consistency/cam kết phát hành để Client không nhận token chưa tồn tại ở AS phục vụ introspection.

Việc **ghi cả trạng thái và ý định phát event reuse** trong transactional outbox có thể giúp không mất cảnh báo khi tiến trình crash sau commit. Sự kiện bất thường cần gắn định danh nội bộ, không chứa refresh token thô.

## 13. Pseudocode triển khai tại AS

Ví dụ JavaScript sau là **giả mã giao diện kho và chính sách**, không phải implementation hoàn chỉnh; các hàm `withSerializableTransaction`, `lock...` và `commit...` cần bảo đảm tính nguyên tử thật.

```javascript
async function rotateRefreshToken(presentedRawToken, caller, ctx) {
  const client = await ctx.authenticateAndValidateClient(caller);
  const proof = await ctx.validateSenderProofIfRequired(caller);
  const digest = await ctx.hashRefreshTokenForLookup(presentedRawToken);

  const outcome = await ctx.store.withSerializableTransaction(async tx => {
    const candidate = await tx.findRefreshTokenByDigestForUpdate(digest);
    if (!candidate) return { kind: "INVALID" };

    const family = await tx.lockFamily(candidate.familyId);
    if (!ctx.matchesIssuerClientAndBinding(candidate, family, client, proof)) {
      return { kind: "INVALID" };
    }

    if (candidate.state === "ROTATED" && family.state === "ACTIVE") {
      await tx.revokeFamilyAndActiveSuccessor(family.familyId, "REUSE");
      await tx.insertOutboxEvent({
        type: "oauth.refresh_token_reuse_detected",
        familyId: family.familyId,
        clientId: client.id
      });
      return { kind: "REUSE" };
    }

    if (family.state !== "ACTIVE" ||
        candidate.state !== "ACTIVE" ||
        family.currentTokenId !== candidate.tokenId ||
        ctx.isExpired(candidate) ||
        !(await tx.grantAndSecurityStateAllowsRefresh(family))) {
      return { kind: "INVALID" };
    }

    // Chỉ tạo successor nếu tất cả điều kiện đã được kiểm tra
    // trong phạm vi transaction có bảo đảm nhất quán.
    const nextRaw = ctx.generateRandomRefreshToken();
    const nextDigest = await ctx.hashRefreshTokenForLookup(nextRaw);
    const access = await ctx.prepareNewAccessToken(family, client, tx);

    await tx.consumeAndLinkSuccessor({
      oldTokenId: candidate.tokenId,
      familyId: family.familyId,
      nextDigest,
      newAccessTokenRecord: access.record,
      allowedScope: access.scope,
      allowedAudience: access.audience
    });

    return {
      kind: "ISSUED",
      accessRaw: access.rawToken,
      refreshRaw: nextRaw,
      scope: access.scope,
      expiresIn: access.expiresIn
    };
  });

  if (outcome.kind !== "ISSUED") {
    // Không phân biệt publicly INVALID và REUSE nếu policy không yêu cầu.
    return { status: 400, body: { error: "invalid_grant" } };
  }

  // Chỉ trả credential sau khi commit thành công.
  return {
    status: 200,
    body: {
      access_token: outcome.accessRaw,
      token_type: "Bearer",
      expires_in: outcome.expiresIn,
      refresh_token: outcome.refreshRaw,
      scope: outcome.scope
    }
  };
}
```

**Chú ý về mã giả:** Phương thức kiểm tra Client, sender proof, grant, lock ordering, uniqueness và rollback khi transaction bị retry phải được triển khai thật. Nếu thư viện transaction **tự gọi lại callback** sau conflict, tạo và trả token thô cần được kiểm soát để chỉ credential thuộc **giao dịch thực sự commit** được xuất ra; không thể sử dụng kết quả từ lần callback đã rollback.

Việc kiểm tra `candidate.state === "ROTATED"` chỉ diễn ra **sau khi xác minh binding/Client theo chính sách thích hợp**. Một request không có quyền hoặc không đáp ứng sender proof không được tùy ý dùng bất kỳ chuỗi token nhặt được để **kích hoạt thu hồi** family của người khác.

## 14. Đồng thời hai request refresh hợp lệ: race và false positive

Một SPA có thể gửi ba request API gần hết access token. Mỗi request bắt đầu luồng refresh riêng:

```text
Tab A -> refresh(R1)
Tab B -> refresh(R1)
Service worker -> refresh(R1)
```

Nếu AS bảo đảm rotation nguyên tử, **chỉ một** request được thành công. Hai request còn lại có thể bị coi là reuse. Với chính sách nghiêm ngặt, AS sẽ revoke family, khiến Client tự “đá” chính mình khỏi phiên.

### Phòng ngừa phía Client: single-flight

Các request cùng Client instance nên dùng một promise/lock refresh chung:

```javascript
let refreshInFlight = null;

function refreshOnce(refreshFunction) {
  if (refreshInFlight) return refreshInFlight;

  refreshInFlight = Promise.resolve()
    .then(refreshFunction)
    .finally(() => {
      refreshInFlight = null;
    });

  return refreshInFlight;
}

// Tất cả API callers dùng cùng refreshOnce(...);
// token store phải được cập nhật an toàn sau khi refresh thành công.
```

Mã trên chỉ đồng bộ **trong một JavaScript runtime**. Nhiều tab, worker, thiết bị hoặc backend instance cần cơ chế phối hợp/token store thích hợp. Nếu các Client instance **cố ý chia sẻ cùng một refresh token**, thiết kế này vốn dễ race; nên cân nhắc cấp grant/token family tách biệt theo session/device khi thích hợp.

**Không khắc phục race bằng cách bỏ atomicity ở AS**. AS phải tiếp tục chống hai nhánh token cùng active; Client là bên nên tránh gửi duplicate request do concurrency của mình.

## 15. Response bị mất sau khi AS đã commit rotation

Một tình huống khó:

1. Client gửi R1 tới AS.
2. AS commit R1 → R2 và gửi HTTP 200 chứa A2/R2.
3. Kết nối bị ngắt trước khi Client nhận response.
4. Client vẫn chỉ có R1 và retry.
5. AS thấy R1 đã ROTATED và có thể đánh dấu reuse.

Đây là **false positive về việc token bị đánh cắp**, nhưng **không phải lỗi sai trong nhận biết token R1 đã được dùng lại**. AS không thể suy luận chỉ từ nội dung R1 rằng retry thuộc đúng request ban đầu hay kẻ tấn công.

### Các lựa chọn thiết kế

| Chiến lược | Ưu điểm | Rủi ro/đánh đổi |
| --- | --- | --- |
| **Rotation nghiêm ngặt, reuse → revoke family** | Bảo vệ mạnh trước replay | Có thể buộc đăng nhập lại do timeout hoặc race |
| **Client single-flight, timeout/retry có kiểm soát** | Giảm duplicate từ Client hợp lệ | Không loại trừ mất response ở mạng |
| **Grace window giới hạn** | Có thể giảm false positive | Bản sao refresh token có thể bị tái dùng trong cửa sổ; làm yếu phát hiện |
| **Idempotency theo request có ràng buộc đủ mạnh** | Có thể trả kết quả cho retry thực sự tương đương | Khó chứng minh cùng caller/proof; giữ credential response an toàn phức tạp |
| **Yêu cầu authorization mới khi không chắc trạng thái** | Không mở lại family nghi ngờ | Tăng ma sát trải nghiệm |

**Không nên mặc định dùng “5 giây grace” trong mọi hệ thống.** RFC 9700 không ấn định một grace window phổ quát. Với public Client chứa bearer refresh token, ai có R1 có thể thử trong cửa sổ được phép, làm giảm tính chất phát hiện replay.

Một cơ chế idempotency an toàn cần bảo vệ **request identity, client/sender binding, replay boundary và cách lưu/trả credential mới**. Nếu AS chỉ lưu hash của R2, nó **không thể khôi phục R2 thô** để trả lại mà không có thiết kế escrow mã hóa rất ngắn hạn hoặc phương án khác được thẩm định. Không “giải quyết” bằng việc lưu raw refresh token vô thời hạn trong database.

## 16. Scope của một token family: nên thu hồi đến đâu?

Khi reuse được phát hiện, phải định nghĩa **blast radius**:

1. **Chỉ từ chối refresh token cũ R1:** *Không đủ* nếu R2 đã rơi vào tay attacker.
2. **Thu hồi refresh token đang active trong cùng family:** Ngăn attacker/Client tiếp tục xin token qua dòng đó; là mô hình chính cho rotation replay detection.
3. **Thu hồi grant chứa family:** Có thể phù hợp nếu cùng grant có nhiều credential liên quan cần chặn.
4. **Thu hồi access token đã cấp từ family/grant:** Giảm cửa sổ truy cập của kẻ tấn công với A2 còn hạn.
5. **Thu hồi mọi phiên/token của user:** Có thể hợp lý khi xác nhận chiếm đoạt tài khoản nghiêm trọng, nhưng không phải lúc nào cũng cần.

**Không tự động thu hồi refresh token của mọi thiết bị, mọi Client hoặc mọi user cùng tenant** chỉ vì một token cũ trong một family bị lặp. Mức thu hồi phải do chính sách rủi ro và quan hệ grant/session quyết định, có kiểm tra đối tượng chính xác.

Ngược lại, **không nên bỏ qua access token đang hoạt động** khi sự cố có nguy cơ truy cập dữ liệu nhạy cảm. Với opaque access token, AS có thể đánh dấu token/grant/family compromised rồi để introspection trả `active:false` đối với các token bị ảnh hưởng. RS có cache thì còn cần TTL/invalidation.

## 17. Sender-constrained refresh token: điểm khác với rotation

Một **sender-constrained refresh token** ràng buộc việc sử dụng token với chứng cứ nắm giữ một khóa hoặc credential bổ sung. Bản sao giá trị token một mình có thể không đủ để refresh nếu kẻ tấn công không có proof đúng.

Các cơ chế liên quan:

- **mTLS**: Xác thực Client bằng chứng chỉ và các cơ chế token binding khi profile hỗ trợ.
- **DPoP (RFC 9449)**: Client chứng minh quyền sở hữu khóa bằng DPoP proof tại các endpoint được hỗ trợ; có thể ràng buộc token với khóa theo cơ chế profile.
- **Refresh token rotation**: Mỗi lần refresh hợp lệ tạo refresh token mới và làm token trước mất hiệu lực để phát hiện các bản sao bị dùng lại.

**Sender-constraining và rotation có thể bổ sung nhau** nếu kiến trúc cần mức an ninh cao. Tuy nhiên:

- Nếu kẻ tấn công lấy được **cả refresh token và private key/proof material** từ thiết bị bị chiếm quyền, sender-constraining có thể không ngăn được sử dụng trái phép.
- Nếu Client là public và không có shared secret giữ kín được, **client secret nhúng trong app không phải sender constraint đáng tin**.
- Nếu DPoP proof đã hết freshness window hoặc `jti` bị replay, AS phải từ chối proof theo DPoP policy; đó là vấn đề khác việc phát hiện R1 đã ROTATED.

Không gọi một DPoP `jti` được sử dụng lại là “refresh token reuse” nếu không có refresh token cũ trong sự kiện. Hai loại replay có thể liên quan nhưng cần **telemetry và xử lý riêng**.

## 18. Client binding và quyền đối với grant không được bỏ qua

AS phải xác định refresh token thuộc **đúng Client và grant**. Ví dụ:

```text
Refresh token R1:
  issuer = https://auth.example.test
  client_id = orders-mobile
  family_id = F7
  grant_id = G7
  allowed_scope = orders.read
  allowed_resource = orders-api
```

Nếu `billing-worker` gửi R1 vào token endpoint, AS phải từ chối do **Client/token binding hoặc grant mismatch**, không phát access token mới cho billing. Với confidential Client, cần xác thực Client theo phương thức đã đăng ký. Với public Client, ràng buộc và các cơ chế bảo vệ khác phải phù hợp profile; không được giả định giữ `client_secret` bí mật.

**Phát hiện reuse không được trở thành primitive DoS**: một bên biết token cũ hoặc gửi một request trái quyền không nên tùy ý revoke family của người khác mà chưa qua những điều kiện xác minh cần thiết. Đồng thời cũng không được dùng việc từ chối Client mismatch để lặng lẽ bỏ qua dấu hiệu theft đã xác định trong kênh audit an toàn.

Một chính sách có thể phân loại sự kiện `client_binding_violation` riêng với `rotated_token_reuse`; cách kết hợp tín hiệu để quyết định family revocation cần được threat model và kiểm thử.

## 19. Hash refresh token khi lưu và nhận diện token cũ

Refresh token là bearer credential nhạy cảm. AS có thể dùng **opaque token ngẫu nhiên đủ entropy** và chỉ lưu **digest/HMAC** làm khóa tra cứu:

```text
raw_refresh = CSPRNG(32 bytes)
digest = HMAC-SHA-256(refresh_lookup_key, "refresh:v1:" || raw_refresh)

Lưu:
  token_id, family_id, digest, state,
  issued_at, expires_at, consumed_at, successor_id

Không lưu:
  raw_refresh trong database/log/event bus/URL
```

Tại lần refresh, AS nhận `raw_refresh` qua HTTPS token endpoint, tính lại digest và tra bản ghi. Khi R1 đã ROTATED, **giữ digest/tombstone cùng lineage trong retention được thiết kế** để nhận biết một lần trình lại R1.

HMAC có thể giúp giảm nguy cơ bản sao database chứa các bearer token dùng được, nhưng **không ngăn reuse khi raw token đã rò ở Client hoặc log**. Không dùng SHA-256 của user ID, timestamp hay counter làm refresh token; token gốc phải khó đoán.

Nếu rotation khóa HMAC, AS phải biết cách lookup token cũ trong cửa sổ còn hiệu lực. Chỉ có digest dưới khóa v1 thì không thể tạo digest v2 của cùng raw token nếu không có raw token. Phải có chiến lược version và thời hạn giữ khóa/reissue phù hợp.

## 20. Nhiều AS instance, multi-region và yêu cầu nhất quán

Với hai AS ở vùng khác nhau, nếu mỗi vùng đọc replica cũ và tự cho phép refresh R1, hệ thống có thể vô tình phát **R2 và R3**:

```mermaid
flowchart LR
    C1[Request refresh R1] --> A1[AS vùng A]
    C2[Request refresh R1] --> A2[AS vùng B]
    A1 --> D1[(Replica vùng A)]
    A2 --> D2[(Replica vùng B)]
    D1 -. Replication lag .- D2
    A1 --> X[Nguy cơ: R2 được cấp]
    A2 --> Y[Nguy cơ: R3 cũng được cấp]
```

**Refresh rotation cần consistency mạnh tại điểm consume token**, không chỉ eventual consistency của hai bản sao. Những phương án có thể dùng:

- Route mọi transaction refresh của một family tới một leader/shard có tính nhất quán phù hợp;
- Dùng transaction có isolation và điều kiện update nguyên tử trên một kho có bảo đảm phù hợp;
- Dùng fencing/version và giải quyết failover sao cho không có hai writer được đồng thời commit successor;
- Khi mất quorum hoặc không thể xác nhận trạng thái hiện hành, **không cấp token mới**.

Một câu lệnh `SELECT` từ replica được đồng bộ cuối cùng, tiếp theo `UPDATE` ở node cục bộ, **không đủ bảo đảm single-use**. Không thể hy sinh tính nguyên tử với lý do muốn giữ refresh availability bằng mọi giá.

### Nếu AS đã commit nhưng replica introspection chưa thấy access token mới

Ngoài refresh family, AS còn phải bảo đảm token A2 mới có thể được xác minh theo **read-after-issue contract**. Khi access token là opaque, RS có thể lập tức gọi introspection qua một AS vùng khác. Không để Client nhận access token chưa visible theo hợp đồng rồi kỳ vọng RS tự cho qua.

## 21. Event reuse và transactional outbox

Khi một transaction phát hiện reuse và revoke family, AS có thể cần phát:

- Sự kiện **reuse detected** cho hệ thống bảo mật;
- Sự kiện **grant/family revoked** cho các hệ thống cache/invalidation;
- Audit record hỗ trợ điều tra;
- Tín hiệu tới Client hoặc hệ thống quản lý phiên để yêu cầu reauthentication.

**Transactional outbox** giúp lưu **thay đổi trạng thái và ý định phát event trong cùng transaction**, tránh việc commit revoke rồi crash trước khi publish.

Ví dụ event nội bộ **không phải schema chuẩn OAuth**:

```json
{
  "event_id": "evt-reuse-731",
  "type": "oauth.refresh_token_reuse_detected",
  "issuer": "https://auth.example.test",
  "client_id": "orders-mobile",
  "family_ref": "family-7",
  "grant_ref": "grant-42",
  "family_state": "COMPROMISED",
  "detected_at": "2030-03-07T11:22:00Z",
  "correlation_id": "req-12ad"
}
```

Không chứa **raw refresh token, raw access token, mật khẩu, client secret hoặc private key**. Event phải có xác thực nguồn, ACL, tính idempotent, version và replay/reconciliation khi consumer mất kết nối.

Một event bị gửi trùng không nên làm family “bị revoke lần thứ hai” theo cách tạo lỗi side effect; event đến sai thứ tự không được làm `COMPROMISED` quay về `ACTIVE`. **Chỉ dùng event để invalidation/cập nhật trạng thái có thẩm quyền**, không cấp quyền từ một event `active:true` tùy ý.

## 22. Reuse detection ảnh hưởng thế nào đến opaque access token?

Sau khi phát hiện R1 reuse, AS có thể vô hiệu hóa refresh family F7. Nhưng Client hoặc kẻ tấn công vẫn có thể giữ **access token A2**, vốn có scope và audience được cấp trước đó.

Nếu chính sách còn yêu cầu revoke access token liên quan, AS có thể:

1. Gắn A2 với grant/family để hàm introspection kiểm tra tình trạng compromised;
2. Đánh dấu các access token liên quan `revoked_at` hoặc grant revoked;
3. Trả `active:false` khi RS introspect A2 sau khi trạng thái mới visible;
4. Đẩy cache invalidation nếu cần giảm thời gian chặn;
5. Giới hạn introspection cache dương theo TTL, `exp` và ngân sách thu hồi.

```mermaid
sequenceDiagram
    autonumber
    participant X as Bên giữ access A2
    participant R as orders-api / Resource Server
    participant A as Authorization Server
    participant S as Token/grant store
    Note over A,S: Phát hiện refresh R1 reuse và revoke family F7
    X->>R: GET /orders với Bearer A2
    R->>A: Introspect A2 khi cache miss/hết hạn
    A->>S: Kiểm tra A2, family/grant và thời hạn
    S-->>A: Family F7 compromised
    A-->>R: active=false nếu policy revoke access liên quan
    R-->>X: 401 invalid_token
```

**Không được mặc định mọi AS đều tự thu hồi access token khi refresh family bị đánh dấu compromised.** Đây là quyết định chính sách và cách AS liên kết access–refresh–grant. Nếu không thu hồi, A2 có thể được dùng đến `exp` hoặc tới khi cơ chế kiểm soát khác chặn.

Với **JWT access token xác minh cục bộ**, thay family state ở AS **không tự sửa JWT đã ký**. Muốn chặn trước `exp` phải có denylist, session/grant status lookup, introspection hoặc cơ chế tương đương.

## 23. Caching, TTL và độ trễ thu hồi sau reuse

Với opaque access token, RS có thể cache kết quả introspection `active:true`. Nếu gia đình token bị revoke lúc 10:00:05, một cache entry đã được tạo lúc 10:00:00 với TTL 30 giây có thể khiến RS tiếp tục chấp nhận A2 trong khoảng thời gian đó nếu không nhận invalidation.

Đặt ra ba mốc:

- `t_commit`: AS commit trạng thái `family=COMPROMISED`/grant revoked.
- `t_visible`: mọi đường đọc introspection cần thiết thấy trạng thái mới.
- `t_enforced`: RS ngừng cho phép những access token bị ảnh hưởng.

Một chính sách TTL minh họa:

```text
positive_cache_ttl = min(
  configured_max_ttl,
  remaining_access_token_lifetime_if_known,
  maximum_revocation_staleness_budget,
  other_security_limits
)

if cache_expired and introspection_unavailable:
  do_not_authorize()
```

**Không mở rộng cache đã hết hạn khi AS outage**. Nếu có `exp` trong metadata, TTL phải được tính bảo thủ; nếu thiếu trường này, RS áp dụng hợp đồng AS–RS (có thể không cache). Các trường `scope`, `aud`, `iss` và `exp` là tùy chọn theo RFC 7662, nhưng có thể bắt buộc theo hợp đồng RS.

**Reuse detection không đồng nghĩa access token bị chặn tức thì.** Thời gian phản ứng thực tế phụ thuộc AS consistency, event invalidation, RS cache và failure handling. Cần đo từ `t_commit` đến `t_enforced`, không chỉ xác nhận dòng DB đã đổi.

## 24. HTTP error và trải nghiệm Client sau reuse

Với một refresh token bị từ chối, token endpoint thường trả lỗi OAuth:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
```

`invalid_grant` có thể xảy ra vì refresh token hết hạn, bị revoke, không thuộc đúng Client, đã được rotation hoặc grant không còn hợp lệ. **Không cần và thường không nên tiết lộ đầy đủ nguyên nhân reuse cho Client không được ủy quyền**.

Phân biệt:

| Tình huống | Kết quả/ý nghĩa |
| --- | --- |
| Credential confidential Client sai | `invalid_client` theo cơ chế Client authentication |
| Refresh token không hợp lệ/revoked/reused | Thường `invalid_grant` |
| Client không được phép dùng refresh grant | `unauthorized_client` khi phù hợp |
| Scope refresh xin vượt quyền được cấp | `invalid_scope` hoặc lỗi theo chuẩn/hợp đồng phù hợp |
| AS token endpoint timeout/`5xx` | Lỗi hạ tầng, **không tự chứng minh** R1 đã bị tiêu thụ hay chưa |
| RS thấy access token inactive | `401` với Bearer `invalid_token` khi phù hợp |
| RS thấy access token active nhưng thiếu scope | `403`, `insufficient_scope` khi phù hợp |

Khi Client gặp `invalid_grant` vì reuse/compromise:

1. Ngừng retry vô hạn cùng refresh token.
2. Xóa/không tiếp tục sử dụng refresh token đã thất bại theo chính sách.
3. Khởi động luồng authorization/reauthentication phù hợp khi có tương tác người dùng.
4. Không gửi raw token vào telemetry, crash report hoặc ticket hỗ trợ.

**Không tự cấp quyền API bằng access token đã xác định inactive**, dù Client “đang trong quá trình refresh”. Sự cố mạng nên được trình bày là lỗi không xác minh được, không ngầm biến thành `invalid_grant` hoặc `active:true`.

## 25. Chống biến reuse detection thành công cụ gây từ chối dịch vụ

**Một token thô bị lộ đã là credential nhạy cảm**. Nhưng còn phải xét việc một kẻ tấn công có thể dùng một **token cũ** đã biết để gây **revoke family** và buộc người dùng đăng nhập lại.

Các lớp bảo vệ:

- **Client binding:** Kiểm tra token thuộc đúng Client/issuer/grant; confidential Client phải xác thực.
- **Sender constraint khi hỗ trợ:** Kiểm tra proof trước khi cho caller thay đổi trạng thái family theo chính sách.
- **Rate limit:** Giới hạn thử token trên token endpoint và telemetry theo Client/trust domain.
- **Giới hạn family scope:** Không revoke toàn bộ user/tenant từ một chuỗi token lạ.
- **Idempotent state transition:** Family đã compromised không lặp side effect không cần thiết.
- **Không lộ lookup oracle:** Tránh trả thông tin giúp đoán một digest/token có tồn tại, belongs-to-client hoặc lineage.
- **Bảo vệ log/audit:** Không cho bất kỳ người đọc log nào dễ dàng lấy token thô để phát replay.

**Không bỏ reuse detection để tránh DoS**, mà phải thiết kế **ràng buộc quyền và phạm vi thu hồi** thích hợp. Nếu một request với Client mismatch là đủ để hủy phiên người khác, đó là điểm cần xem xét lại trong threat model.

## 26. Ghi log và điều tra reuse mà không làm lộ credential

Điều tra sự cố cần biết **family nào, Client nào, thời điểm nào và đã xử lý ra sao**, nhưng không nên lưu raw refresh token:

| Log/metric | Dữ liệu có ích | Cần tránh |
| --- | --- | --- |
| `refresh_reuse_detected_total` | Issuer, Client type, môi trường, lý do nhóm | Raw refresh/access token trong label |
| `refresh_family_revoked_total` | Phạm vi revoke, policy version | Danh sách toàn bộ token thô |
| `refresh_rotation_conflicts_total` | Conflict/race giữa transaction | Body `refresh_token` trong log |
| `refresh_invalid_grant_rate` | Xu hướng lỗi grant, broken client | Dùng email/`sub` làm metric label |
| `refresh_response_lost_suspected_total` | Tín hiệu retry/timeout do Client báo và vận hành xác minh | Tự coi “retry” là bằng chứng chắc chắn không bị tấn công |
| `token_endpoint_latency_ms` | p50/p95/p99, timeout, rate limit | Ghi form body hoặc Basic client credential |
| `reuse_to_access_revocation_ms` | Từ family commit đến RS chặn access token liên quan | Chỉ đo trạng thái DB rồi suy ra RS đã chặn |
| `outbox_delivery_lag_ms` | Sự kiện revoke/invalidation đến consumers | Lộ user–token link không kiểm soát |

Audit có thể giữ **family reference, token record ID, issuer/client ID, policy version, transaction ID và request correlation ID** dưới phân quyền hạn chế, thời gian lưu phù hợp. Nếu cần token fingerprint, dùng HMAC/digest nội bộ có quản lý khóa và không phơi ra hệ thống phân tích công khai.

Những tín hiệu như IP, user agent hoặc vị trí địa lý có thể giúp điều tra, nhưng **không phải chứng cứ tuyệt đối**: NAT, VPN, roaming, proxy và kẻ tấn công dùng cùng thiết bị có thể làm chúng trông giống nhau. Không nên chỉ dựa vào IP trùng nhau để cho phép retry một refresh token đã rotation.

## 27. Kiểm thử reuse detection: từ đơn giản tới phân tán

| Kịch bản | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Refresh lần đầu | R1 ACTIVE, Client/grant hợp lệ | A2/R2 được cấp; R1 ROTATED |
| Refresh bằng successor | Dùng R2 sau rotation thành công | Tạo A3/R3; R2 ROTATED |
| Dùng lại R1 | Family vẫn ACTIVE với R2 | Phát hiện reuse, revoke current family theo policy |
| Dùng R1 sau khi family đã compromised | Family đã revoked | Từ chối, audit idempotent, không khôi phục |
| R1 chưa từng tồn tại | Raw token ngẫu nhiên | Từ chối, không revoke family khác |
| R1 hết hạn từ lâu | Token EXPIRED, family/tombstone theo retention | Từ chối và xử lý đúng chính sách, không báo compromise sai |
| Hai refresh đồng thời cùng R1 | Hai AS instance nhận request | Tối đa một successor commit; không có hai family branches |
| Request retry sau timeout | AS đã commit R1→R2, response bị mất | Hành vi theo strict/grace/idempotency policy, không trả token tùy tiện |
| Grace window bị attacker khai thác | Reuse R1 trong khoảng được phép | Đánh giá phát hiện/mitigation, không mở quyền quá threat budget |
| Client A dùng refresh của Client B | Binding mismatch | Không cấp token, không vô cớ revoke family B |
| Sender proof sai | Token được ràng buộc khóa/chứng chỉ khác | AS từ chối, log theo policy |
| DPoP proof replay | Cùng `jti`/proof bị gửi lại | AS thực thi DPoP replay policy riêng |
| Public Client không có client secret | Authorization Code + PKCE và refresh policy phù hợp | Không dựa vào secret nhúng làm bảo vệ replay |
| Family grant bị revoke | R2 còn token state nhưng grant inactive | Không phát successor |
| User đổi mật khẩu | Security epoch của user tăng theo policy | Refresh cũ không cấp access token mới |
| Scope mở rộng | R1 được phép `orders.read`, xin thêm `orders.delete` | Không cấp scope vượt grant |
| Audience thay đổi không được phép | Refresh yêu cầu resource không hợp lệ | AS từ chối/không cấp token cho API khác |
| AS database unavailable | Không xác minh được family state | Không cấp token; lỗi hạ tầng |
| Multi-region replica lag | Hai vùng dùng trạng thái R1 trước commit | Không có double-spend; consistency được kiểm thử |
| Crash trước commit | Tiến trình chết sau khi tạo R2 trong memory | Không có successor khả dụng chưa commit |
| Crash sau commit, trước response | R2 đã active nhưng Client không nhận | Không cho retry R1 mở quyền; xử lý recovery theo chính sách |
| Event outbox bị trễ | Reuse commit nhưng notification chưa publish | Outbox retry; TTL/RS policy vẫn giới hạn quyền |
| Access token A2 còn hạn | Family compromised; policy revoke access | Introspection mới trả inactive nếu access liên quan đã được revoke |
| RS cache `active:true` | Cache còn trước revoke | Thời gian chặn trong SLO và không gia hạn cache hết hạn |
| RS sai audience/issuer | Token thuộc API/AS khác | RS từ chối bất kể reuse state |
| Log/telemetry | Thực hiện refresh/reuse thành công/thất bại | Không chứa raw refresh/access token, client secret |

**Unit test** cần fake clock và mô hình trạng thái để kiểm tra transition; **integration test** cần DB transaction thật, unique constraints và secret manager; **end-to-end test** cần Client → AS token endpoint → RS introspection, kể cả cache và nhiều vùng.

Đặc biệt, **mock in-memory không chứng minh transaction chống hai writer thật**. Hãy chạy test đồng thời trên nhiều AS instance/connection và kiểm tra không tồn tại hai successor active thuộc cùng family.

## 28. Case study: ứng dụng mobile qua mạng không ổn định

Một ứng dụng mobile `orders-mobile` có:

- Access token A1 sống 15 phút, dùng ở `orders-api`.
- Refresh token family F7 với R1 đang ACTIVE.
- AS 3 instance và DB hỗ trợ transaction nhất quán cho mỗi family.
- RS cache introspection dương tối đa 5 giây.
- Chính sách: dùng lại token `ROTATED` sẽ revoke refresh family và access token liên quan khi cần.

### Tình huống A: Client thiết kế sai

Người dùng đi vào vùng mất sóng. Ba request API cùng phát hiện A1 sắp hết hạn, cả ba đồng thời refresh R1. Một request nhận A2/R2; request khác tới sau thấy R1 ROTATED, kích hoạt revoke family. Người dùng bị buộc đăng nhập lại dù không có attacker.

**Cải thiện:** Client dùng single-flight/token store đồng bộ, không refresh R1 ba lần; nếu nhiều tab hoặc background worker phải phối hợp, cần cơ chế chia sẻ state phù hợp. AS vẫn phải bảo vệ race bằng transaction nguyên tử.

### Tình huống B: Attacker đã sao chép R1

Attacker dùng R1 trước và nhận A2/R2, sau đó Client hợp lệ dùng R1. AS phát hiện reuse và revoke family. Nếu A2 cũng bị đánh dấu inactive theo policy, lần RS introspect mới sẽ trả `active:false`; nếu RS có cache, còn một cửa sổ stale được giới hạn.

**Đánh giá:** Rotation giúp phát hiện khi hai bản sao token cùng được dùng, nhưng người dùng có thể phải reauthorize; attacker có thể đã truy cập API trước khi reuse được phát hiện. Cần thêm bảo vệ lưu trữ, sender-constraining khi phù hợp và monitoring.

### Tình huống C: Response R2 bị mất

AS commit thành công nhưng mạng rớt trước khi Client nhận R2. Client chỉ còn R1; retry có thể kích hoạt revoke. Phải chọn rõ **strict policy** hoặc cơ chế **idempotency được thẩm định**. Không đơn giản thêm “grace 30 giây” không giới hạn cho mọi Client, vì attacker có R1 có thể khai thác khoảng đó.

### Tình huống D: AS region A và B cùng xử lý R1

Nếu hai vùng chỉ dùng replica eventually consistent, chúng có thể cùng cho R1 ACTIVE và phát hai successor. Cần đảm bảo một **single authoritative consume operation** với transaction/leader/quorum phù hợp; nếu thiếu khả năng xác minh, AS từ chối cấp token mới cho đến khi phục hồi.

## 29. Bài tập thiết kế: xác định điểm commit và phản ứng

Hãy thiết kế một hệ thống có **2 triệu phiên mobile**, refresh token rotation, opaque access token, AS nhiều vùng và API có dữ liệu nhạy cảm.

### Yêu cầu đầu bài

1. Mỗi family chỉ được có **một current refresh token** tại một thời điểm.
2. Refresh request bằng token đã `ROTATED` phải được ghi nhận an toàn và xử lý theo security policy.
3. Khi reuse được xác nhận, không để attacker tiếp tục làm mới access token bằng active successor.
4. Hệ thống phải phân biệt **đổi lại R1 vì timeout** với **attacker thật** ở mức có thể; khi không thể phân biệt, ưu tiên chính sách đã công bố.
5. Raw token không được xuất hiện trong database logs, APM và event bus.
6. Mọi RS dùng opaque token phải áp dụng cache TTL, audience, scope và policy thu hồi.
7. Cần đo thời gian từ reuse commit đến việc RS thực sự ngừng nhận access token bị ảnh hưởng.

### Quyết định thiết kế cần ghi thành tài liệu

| Câu hỏi | Điều phải quyết định |
| --- | --- |
| Token family chia theo gì? | User, Client, grant, device/session, issuer và tenant |
| Điểm consume nguyên tử ở đâu? | Primary/quorum/transaction; xử lý failover và retry |
| Reuse signal được nhận diện thế nào? | State ROTATED, lineage/tombstone, client/sender-binding |
| Sau reuse revoke phạm vi nào? | Active family, grant, access token liên quan, session khác |
| Lost response được xử lý ra sao? | Strict revoke hay idempotency/grace được thẩm định |
| Thời gian giữ ROTATED tombstone? | Phạm vi phát hiện, retention, dữ liệu nhạy cảm và chi phí |
| RS biết access token đã bị thu hồi thế nào? | Introspection, TTL/invalidation, AS consistency |
| Ai nhận cảnh báo? | Security operation, audit, thông báo người dùng đã xác thực khi phù hợp |

Một thiết kế chỉ vẽ hai API `/token` và `/introspect` nhưng **không mô tả consistency, race và recovery** là chưa đủ cho cơ chế rotation có reuse detection.

## 30. Những hiểu lầm cần tránh

1. **“Cùng access token được dùng hai lần tức là refresh token reuse.”** Sai: bearer access token thường được dùng nhiều request.
2. **“Refresh token rotation nghĩa mọi refresh token trong hệ thống luôn đổi tự động theo RFC 6749.”** Không; phải có chính sách AS và profile phù hợp.
3. **“Chỉ cần kiểm tra R1 đã ROTATED rồi trả `invalid_grant`, không cần revoke R2.”** Nguy hiểm: R2 có thể đã thuộc attacker.
4. **“Reuse detection luôn phân biệt được người dùng hợp lệ với attacker.”** Không; cả hai có thể trình cùng bản sao R1.
5. **“Nếu một lần refresh thành công thì token không thể đã bị đánh cắp.”** Sai: attacker có thể đến trước.
6. **“Có single-flight ở Client là đủ ngăn double-spend.”** Sai: AS vẫn cần transaction nguyên tử, nhất là nhiều instance.
7. **“Cho hai request dùng R1 thành công trong grace window luôn an toàn hơn.”** Không: cửa sổ đó có thể che replay.
8. **“Retry R1 sau timeout chắc chắn vô hại.”** Không nếu AS đã commit rotation.
9. **“Dùng client secret trong browser sẽ chống được replay của refresh token.”** Sai: public Client không giữ shared secret bí mật.
10. **“DPoP replay và refresh token reuse là cùng một sự kiện.”** Không; chúng có cơ chế/trạng thái khác nhau.
11. **“Có token family thì không cần giữ tombstone của token cũ.”** Không nếu muốn nhận diện R1 đã ROTATED sau khi bị trình lại.
12. **“Hash refresh token tại AS ngăn token bị đánh cắp từ Client.”** Sai: hash at rest không bảo vệ credential đã lộ ở nơi khác.
13. **“AS hai vùng eventual consistency vẫn có thể cấp hai successor rồi sửa bằng event.”** Không đạt yêu cầu single-use an toàn.
14. **“Revoke refresh family làm mọi access token cũ bị RS từ chối ngay.”** Không tự động; phụ thuộc policy và cache.
15. **“Mọi reuse phải đăng xuất tất cả Client của toàn bộ tenant.”** Không: phải xác định blast radius.
16. **“`invalid_grant` luôn là bằng chứng bị hack.”** Không; có thể hết hạn, revoke, sai binding hoặc retry.
17. **“RS có `active:true` rồi thì không cần kiểm tra scope, audience.”** Sai: quyền API vẫn phải được đánh giá theo request.
18. **“Không thể phát hiện reuse nếu AS chỉ lưu token digest.”** Sai: giữ digest + trạng thái/lineage cho phép lookup token đã tiêu thụ.

## 31. Câu hỏi tự kiểm tra

1. Reuse của refresh token sau rotation khác việc sử dụng lặp lại một access token thế nào?
2. Tại sao R1 đã ROTATED nhưng bị dùng lại là tín hiệu nguy hiểm?
3. Theo RFC 9700, public Client sử dụng refresh token cần cơ chế bảo vệ replay nào?
4. Nếu attacker dùng R1 trước và nhận R2, việc chỉ từ chối request R1 thứ hai có đủ không?
5. Một refresh token family cần lưu những quan hệ và trạng thái gì để phát hiện reuse?
6. Vì sao `SELECT active` rồi `UPDATE rotated` trong hai transaction không đồng bộ có thể tạo hai successor?
7. Khác biệt giữa row lock, compare-and-swap và eventual replication trong bài toán single-use là gì?
8. Vì sao Client cần single-flight và nó có bảo vệ race cross-device/AS không?
9. AS commit R1→R2 nhưng Client mất response: tại sao retry R1 có thể bị coi là reuse?
10. Grace window có lợi ích gì và làm yếu tính chất chống replay ra sao?
11. Nếu muốn retry idempotent an toàn, những ràng buộc request/proof và credential escrow nào cần xem xét?
12. Vì sao token ROTATED/tombstone không nên bị xóa ngay khi family còn active?
13. Sender-constrained refresh token khác refresh token rotation ở cách ngăn hoặc nhận diện replay ra sao?
14. Một request từ Client khác trình đúng R1 có nên được phép revoke family tùy ý không? Vì sao?
15. Khi family bị compromise, cần cân nhắc access token đã cấp như thế nào?
16. Với opaque access token, RS phát hiện grant/family bị revoke bằng cách nào?
17. Vì sao TTL cache introspection có thể làm chậm việc chặn access token sau reuse?
18. Một AS multi-region phải bảo đảm gì khi hai refresh request tới hai vùng đồng thời?
19. Có những loại metric/audit nào chứng minh rotation an toàn mà không ghi raw refresh token?
20. Các test nào chứng minh không có hai current successor và không có token được trả trước commit?

**Ghi nhớ:** **Phát hiện reuse** trong **refresh token rotation** là phát hiện một **refresh token đã được tiêu thụ/thay thế** nhưng lại được trình tới AS. Với mô hình rotation chống replay của **RFC 9700**, khi không phân biệt được bên hợp lệ và kẻ tấn công, hệ thống cần **vô hiệu hóa refresh token active trong family** theo chính sách để ngăn tiếp tục xin token mới, chấp nhận khả năng người dùng phải xác thực lại. Điều kiện thành công là **mỗi refresh được xử lý nguyên tử**, token family/tombstone có quan hệ rõ, Client được binding đúng, lost response và concurrent refresh được thiết kế, đồng thời **không lưu raw token trong log/kho trạng thái**. Với **opaque access token**, muốn chặn các access token liên quan phải thiết kế thêm **revocation + introspection RFC 7662, RS cache TTL và SLO propagation**; RS vẫn kiểm tra `active`, issuer, audience, scope, thời hạn và quyền dữ liệu. **Rotation phát hiện một dạng replay, không thay thế toàn bộ bảo mật token và không bảo đảm tự động thu hồi tức thì.**
