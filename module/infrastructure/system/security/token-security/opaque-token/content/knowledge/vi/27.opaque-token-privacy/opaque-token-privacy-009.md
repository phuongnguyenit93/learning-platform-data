# Xóa dữ liệu theo chính sách: vòng đời, quyền riêng tư và tính an toàn của opaque token

Hệ thống OAuth 2.0 dùng **opaque access token** thường lưu thông tin token tại **Authorization Server (AS)** hoặc token store: token còn `active` hay không, thời điểm phát hành/hết hạn, scope, audience, client, authorization grant, subject hoặc session liên quan. Khi **Resource Server (RS)** nhận một chuỗi opaque token, nó không tự đọc được claims từ chuỗi mà thường gọi **token introspection** theo RFC 7662 để hỏi AS xem token có thể được chấp nhận hay không.

Điều đó tạo ra một bài toán quan trọng của chương **Privacy**: **dữ liệu về token và người dùng được giữ ở đâu, giữ bao lâu, được xóa theo điều kiện nào, ai có quyền yêu cầu xóa và làm sao chứng minh việc xóa thực sự hoàn tất?** Nếu hệ thống giữ token records, logs, session mappings và backups không giới hạn, opaque token vẫn có thể trở thành nguồn dữ liệu cá nhân và dữ liệu bảo mật tồn đọng. Ngược lại, xóa quá sớm có thể phá hỏng **thu hồi, phát hiện refresh token replay, điều tra sự cố hoặc khả năng kiểm chứng quyền truy cập**.

Bài học **“Xóa dữ liệu theo chính sách”** giải thích cách xây dựng một **data-retention and deletion policy** cho mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`: phân biệt expiration/revocation/deletion, phân loại dữ liệu trong token ecosystem, lập lịch xóa theo mục đích và vòng đời, giới hạn dữ liệu lộ qua introspection, xử lý dữ liệu chủ thể yêu cầu xóa, dọn cache/log/backup, ngăn token đã thu hồi sống lại sau restore, và kiểm chứng end-to-end.

**Nguyên tắc:** “Không còn dùng để xác thực” không đồng nghĩa “đã xóa khỏi mọi nơi”; “đã chạy lệnh DELETE” cũng không đồng nghĩa đã xóa mọi bản sao. Một chính sách hoàn chỉnh phải chỉ rõ **đối tượng, mục đích lưu, thời hạn, hành động, ngoại lệ có căn cứ, người chịu trách nhiệm và bằng chứng thực thi**.

## 1. Phân biệt năm khái niệm dễ bị trộn lẫn

| Khái niệm | Ý nghĩa trong hệ OAuth opaque token | Có bảo đảm xóa dữ liệu vật lý không? |
|---|---|---|
| **Expiration** | Token hết hạn khi `now >= exp` hoặc điều kiện thời hạn tương đương | **Không.** Record, log, backup vẫn có thể tồn tại |
| **Revocation** | AS vô hiệu token/grant trước hạn theo yêu cầu hoặc chính sách | **Không.** Có thể chỉ cập nhật `status=REVOKED`/epoch |
| **Logical deletion** | Dữ liệu bị ẩn khỏi luồng nghiệp vụ, gắn `deleted_at` hoặc trạng thái bị xóa | **Không.** Vẫn còn byte trong storage |
| **Physical deletion** | Xóa record/đối tượng khỏi nguồn dữ liệu đang hoạt động | **Không tự động** xóa replica, snapshot, log hay bản export |
| **Secure disposal / lifecycle erasure** | Loại bỏ, hết hạn hoặc làm dữ liệu không thể truy cập theo quy trình đã xác định trên các bản sao liên quan | Phụ thuộc loại storage, backup/key management và khả năng xác minh |

Trong triển khai thực tế, một bản ghi có thể **đã bị revoke** nhưng vẫn được giữ một thời gian để chống replay/audit; sau đó bị **xóa theo retention policy**. Điều này không mâu thuẫn nếu thời hạn và mục đích giữ được định nghĩa, có kiểm soát truy cập và không kéo dài vô hạn.

### 1.1. Ví dụ: token hết hạn nhưng dữ liệu chưa bị xóa

```text
09:00  AS cấp opaque AT1, exp=09:10
09:10  AT1 hết hạn -> introspection phải coi AT1 inactive
09:11  AT1 record vẫn ở token store vì cleanup chưa chạy
09:20  Retention worker xóa record theo policy
10:00  Một snapshot cũ vẫn có thể chứa record AT1
```

Nếu RS gọi introspection lúc 09:11, AS **không được trả `active:true` chỉ vì record còn tồn tại**. Trạng thái hiệu lực phải xét `exp`, revoke, grant/client policy và mọi điều kiện liên quan. Việc record còn được giữ để cleanup/audit **không kéo dài quyền của token**.

### 1.2. Ví dụ: user yêu cầu xóa dữ liệu nhưng chưa thể xóa mọi dấu vết ngay

User có thể yêu cầu xóa tài khoản hoặc dữ liệu liên quan. AS có thể cần **chặn token/RT ngay**, ngừng xử lý dữ liệu không còn cần thiết, đồng thời xử lý những phần dữ liệu có nghĩa vụ giữ riêng cho mục đích an ninh, tranh chấp hoặc yêu cầu pháp lý áp dụng. **Quyền yêu cầu xóa và ngoại lệ retention phụ thuộc luật, hợp đồng, mục đích và vai trò xử lý dữ liệu cụ thể**; không suy rằng mọi request đều bắt buộc xóa mọi byte ngay tức thì, cũng không dùng “cần audit” để giữ vô thời hạn.

## 2. Dữ liệu riêng tư xuất hiện ở đâu trong hệ token?

Một opaque access token có thể là chuỗi ngẫu nhiên không tự chứa tên người dùng, nhưng **record phía AS** vẫn có thể liên kết token với một người cụ thể. Vì vậy **opaque format giúp giảm claim exposure ở client/RS**, chứ **không tự làm hệ thống vô danh**.

```mermaid
flowchart LR
    U[Resource owner / User] --> C[Client / BFF]
    C -->|Grant / refresh| A[Authorization Server]
    A --> S[(Token + grant store)]
    A --> I[(Identity / account store)]
    C -->|Opaque AT| R[Resource Server]
    R -->|Introspection| A
    A -->|Minimal metadata| R
    A -.-> L[(Audit / logs)]
    R -.-> L
    S -.-> B[(Backups / replicas)]
    L -.-> B
    R --> Q[(Introspection cache)]
    A --> E[Retention / deletion pipeline]
    E --> S
    E --> L
    E --> Q
    E --> B
```

Các nơi cần đưa vào **data inventory**:

- **AS token store:** token fingerprint/HMAC lookup key, `sub`, `client_id`, `grant_id`, `scope`, `aud`, `iat`, `exp`, `status`, `revoked_at`.
- **Refresh token family store:** family/generation, RT active/consumed/revoked, dấu vết reuse detection, session/client binding.
- **Account/session/grant store:** consent, grant history, device/session reference, subject mapping.
- **RS/gateway introspection cache:** metadata `active`, scope, audience, subject, expiration, `cnf` nếu có.
- **Application data:** dữ liệu Orders/Payments/Inventory được RS truy cập, có chính sách retention riêng không trùng với token store.
- **Logging/observability:** request ID, user/session identifiers, raw token nếu cấu hình lỗi, token fingerprints, API access events.
- **Asynchronous transport:** event bus, retries, dead-letter queues (DLQ), batch exports và analytics pipelines.
- **Backups/snapshots/replicas:** bản sao có thể tiếp tục tồn tại sau khi record nguồn bị xóa.
- **Third-party processor/support exports:** hệ thống giám sát, hỗ trợ hoặc xử lý log được ủy quyền.

**Xóa token record ở một Redis instance không phải là xóa toàn bộ dữ liệu liên quan người dùng**; cần inventory và mapping theo từng mục đích.

## 3. Nhóm dữ liệu theo mục đích và độ nhạy cảm

| Nhóm | Ví dụ | Mục đích thường có | Cần lưu ý khi xóa |
|---|---|---|---|
| **Bí mật xác thực** | Raw AT, raw RT, client secret, DPoP private key | Gửi/xác minh hoặc phát hành token | Tối thiểu hóa số bản sao, không log, xóa khỏi nơi không cần |
| **Token operational metadata** | `exp`, `status`, `grant_id`, `aud`, `scope` | Introspection và authorization | Có thể xóa khi hết vòng đời + policy; không xóa khi vẫn cần xác minh |
| **Định danh liên kết** | `sub`, `session_id`, `device_id`, `client_id` | Liên kết quyền, phiên và tài khoản | Có thể là dữ liệu cá nhân khi gắn được với cá nhân |
| **Security state** | RT consumed tombstone, revoke epoch, replay `jti` | Chống replay, ngăn credential hồi sinh | Giữ tối thiểu tới hết cửa sổ rủi ro cần bảo vệ |
| **Audit có mục đích** | Incident ID, actor, reason code, thời điểm revoke | Điều tra, tuân thủ/kiểm toán khi có căn cứ | Retention riêng, tách quyền truy cập và giảm định danh |
| **Telemetry vận hành** | Latency, error code, route template | Độ tin cậy dịch vụ | Không cần raw token/subject ở metrics thông thường |
| **User profile / domain data** | Email, địa chỉ, đơn hàng, consent | Vận hành dịch vụ/đáp ứng quyền chủ thể dữ liệu | Chính sách pháp lý/nghiệp vụ riêng; không thể suy từ TTL AT |

**“Có HMAC” không đồng nghĩa đã ẩn danh.** Một HMAC fingerprint ổn định mà tổ chức vẫn liên kết với account/session có thể là **dữ liệu có khả năng liên kết (pseudonymous)**; vẫn phải bảo vệ, giới hạn thời hạn và quyền truy cập thích hợp. Hash/ngẫu nhiên hóa token chỉ hạn chế cách đọc raw secret, không xóa quan hệ với người dùng ở các bảng khác.

## 4. Thiết kế retention policy theo mục đích, không theo thói quen

Một policy nên trả lời:

1. **Loại record nào?** AT, RT family, grant, consent, audit, log, cache, backup.
2. **Dùng để làm gì?** Xác minh token, phát hiện reuse, đối soát, khắc phục sự cố.
3. **Thời điểm bắt đầu đếm**: issuance, expiration, revocation, closing grant hay last-use.
4. **Giới hạn giữ**: TTL tuyệt đối, inactivity timeout, retention period hoặc mốc theo nghĩa vụ.
5. **Tác vụ khi đến hạn**: revoke, xóa, ẩn danh đúng điều kiện, key destruction, archive có hạn.
6. **Ngoại lệ**: legal hold đã được phê duyệt, incident có căn cứ; ai xác nhận và khi nào review.
7. **Phạm vi bản sao**: primary store, read replicas, cache, stream, log, backups, exports.
8. **Bằng chứng**: số record đến hạn/đã xóa, snapshot lifecycle, revision và kiểm chứng.

### 4.1. Ma trận mẫu (không phải ngưỡng bắt buộc của OAuth)

| Dữ liệu | Trigger bắt đầu | Ví dụ thời hạn minh họa | Hành động | Điều kiện cần xem xét |
|---|---|---|---|---|
| AT active | `exp`/revoke | Token TTL 10 phút, cleanup trong 1 ngày | Xóa record hết hạn theo batch/TTL | Không dùng việc còn record để cho phép AT |
| AT revoked | `revoked_at` | Retention vận hành ngắn, ví dụ 24 giờ | Giữ tombstone tối thiểu rồi xóa | Audit/incident reference nếu thật sự cần |
| RT active | Absolute/idle expiry hoặc revoke | Tùy grant, ví dụ 30 ngày absolute | Ngừng cấp AT, xử lý metadata theo policy | RT family/session state cần nhất quán |
| RT consumed tombstone | Lúc RT bị thay | Đến khi replay không còn ý nghĩa + buffer policy | Xóa fingerprint/generation record | Tránh mất khả năng phát hiện RT reuse |
| Introspection positive cache | Lúc cache | Vài giây, không vượt `exp` | TTL eviction/invalidation | Revoke SLO, aud/scope/issuer key |
| DPoP `jti` replay cache | Lúc proof được chấp nhận | Cửa sổ proof hợp lệ + skew policy | Expire replay marker | Không xóa sớm làm mở replay window |
| App access logs | Mỗi request | Ngắn theo mục đích và quy định tổ chức | Purge/anonymize theo policy | Không chứa raw bearer token ngay từ đầu |
| Security audit | Sự kiện bảo mật | Policy riêng có căn cứ | Hạn chế truy cập, xóa đúng thời hạn | Chứng cứ incident/legal hold |
| Backup snapshot | Lúc snapshot | Lịch backup retention đã phê duyệt | Expire/delete snapshot và khóa nếu áp dụng | Không phục hồi dữ liệu đã xóa một cách vô ý |

**Các mốc 10 phút, 24 giờ, 30 ngày chỉ để minh họa cách điền ma trận**. RFC 6749/7009/7662 không đưa ra một lịch xóa dữ liệu ấn định cho mọi tổ chức. Không sao chép những con số này vào production nếu chưa xem lifetime thực tế, chính sách riêng tư, pháp lý, incident window và replication.

### 4.2. Thời hạn phải được định nghĩa bằng trường cụ thể

```text
access_token.valid_until = exp
access_token.cleanup_eligible_after = max(exp, revoked_at_if_relevant) + approved_buffer

refresh_family.revoked_at = t_revoke
refresh_family.replay_record_retain_until =
    max(latest_possible_replay_detection_need, t_revoke + approved_buffer)

audit_event.delete_after = purpose_specific_retention_deadline
backup_snapshot.delete_after = backup_policy_deadline
```

Đây là **mô hình chính sách nội bộ**, không phải tính toán bắt buộc của một RFC. `replay_record_retain_until` phải dựa trên threat model/khả năng AS, **không được gán bừa bằng TTL của AT** nếu RT có vòng đời dài hơn.

## 5. Vòng đời trạng thái: từ active đến xóa

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: AS phát hành token
    ACTIVE --> EXPIRED: exp hoặc policy time limit
    ACTIVE --> REVOKED: user / AS / security policy
    EXPIRED --> RETAINED_LIMITED: Kiểm tra retention
    REVOKED --> RETAINED_LIMITED: Giữ tối thiểu để an ninh/audit
    RETAINED_LIMITED --> DELETION_ELIGIBLE: Hết mục đích giữ / không có hold
    DELETION_ELIGIBLE --> PURGED_ACTIVE_STORE: Xóa record chính
    PURGED_ACTIVE_STORE --> ERASURE_TRACKED: Cache/replica/export/backup lifecycle
    ERASURE_TRACKED --> [*]: Đóng quy trình sau xác minh
```

**State machine này mô tả vòng đời dữ liệu**, không phải state machine bắt buộc cho OAuth token. Token có thể **inactive ngay khi bị revoke** trong khi trạng thái dữ liệu là `RETAINED_LIMITED`. Không cho phép token chuyển ngược từ `REVOKED` sang `ACTIVE` khi data deletion ticket bị hủy hoặc account được mở lại.

### 5.1. Các invariants bất biến

1. Token `now >= exp` không được chấp nhận dù record còn trong store.
2. Token bị revoke không được chấp nhận dù cleanup chưa chạy.
3. Xóa record token đang active phải **vô hiệu hóa token một cách rõ ràng**, không để fallback auth khác chấp nhận.
4. Thao tác dọn dữ liệu không được làm mở lại grant/client hoặc hồi sinh RT family.
5. Record không còn mục đích giữ và không thuộc ngoại lệ phải được xử lý theo deadline.
6. Bất kỳ backup restore nào cũng phải tôn trọng revocation/deletion có hiệu lực **sau thời điểm snapshot**.
7. Mọi trạng thái “đã xóa” phải có **định nghĩa phạm vi** (active DB, cache, backups, processor...) để tránh báo quá mức.

## 6. Expiration không phải vật lý xóa

Trong RFC 7662, `active` được AS xác định theo trạng thái token và các điều kiện liên quan. Nếu token quá hạn, AS có thể trả:

```json
{
  "active": false
}
```

AS không cần tiết lộ `sub`/scope/reason trong response inactive. **RS chỉ cần từ chối**, không được suy từ việc record còn trong database rằng token vẫn hợp lệ.

### 6.1. Tại sao không DELETE ngay khi `exp`?

Một hệ thống có thể giữ record thêm một khoảng ngắn vì:

- Cleanup theo batch, partition hoặc TTL asynchronous.
- Khả năng điều tra sự kiện truy cập/abuse đã được phát hiện.
- Yêu cầu ngăn replay đặc biệt nếu record dùng chung với RT family/grant state.
- Đồng bộ replication và chống dữ liệu cũ được phục hồi.

Nhưng **mỗi lý do giữ phải có thời hạn, owner và quyền truy cập tối thiểu**. “Chưa kịp dọn” không được trở thành retention vô thời hạn.

### 6.2. Nếu record biến mất

Khi AS tra không thấy fingerprint/record của token, một introspection request hợp lệ có thể trả `active:false`. Đối với RS, kết quả là từ chối. Điều này an toàn hơn việc chấp nhận token chỉ vì một cache hoặc quy tắc xác thực phụ còn biết secret.

**Phân biệt “không tìm thấy record vì đã xóa” với “không thể tra store vì timeout”**: timeout không cung cấp kết luận token inactive đã được xác minh. RS phải fail closed nếu không có cache đáng tin còn hạn, nhưng trả lỗi dịch vụ phù hợp thay vì giả mạo kết quả introspection.

## 7. Revocation trước deletion: thứ tự an toàn

Một yêu cầu xóa user/session/grant có thể ảnh hưởng token còn hiệu lực. Quy trình an toàn thường cần **chặn khả năng sử dụng credential trước khi dọn dữ liệu**.

```mermaid
sequenceDiagram
    autonumber
    participant U as User / Authorized Admin
    participant P as Privacy Service
    participant A as Authorization Server
    participant S as Token + Grant Store
    participant R as Resource Server
    participant D as Deletion Worker
    U->>P: Yêu cầu xóa dữ liệu theo quyền đã xác minh
    P->>A: Revoke sessions/grants/tokens theo scope
    A->>S: Commit revoked/epoch barrier
    S-->>A: Durable commit
    A-->>P: Revocation committed
    P->>D: Deletion plan + revision + due dates
    R->>A: Introspect token cũ
    A-->>R: active=false
    D->>S: Purge dữ liệu đến hạn, giữ tối thiểu tombstone nếu cần
    D-->>P: Report deletion outcomes per store
    P-->>U: Thông báo trạng thái trong phạm vi được xác minh
```

### 7.1. Không coi RFC 7009 là data erasure API

RFC 7009 định nghĩa **token revocation**, không định nghĩa xóa toàn bộ user profile hoặc mọi log/backup. AS có thể nhận yêu cầu:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<refresh-token-to-revoke>&token_type_hint=refresh_token
```

Một HTTP 200 hợp lệ theo RFC 7009 **không chứng minh dữ liệu token đã bị xóa khỏi mọi storage**, thậm chí không chứng minh mọi RS cache đã được invalidate. Phải có **lifecycle/deletion workflow riêng**.

### 7.2. Revoke RT và AT liên quan

Khi một RT/grant bị thu hồi, cần xác nhận **AS có vô hiệu hóa những AT từ cùng grant hay không** theo chính sách thực tế và RFC 7009. Không mặc định RT revocation luôn kéo theo mọi AT; nếu yêu cầu xóa user phải ngăn mọi truy cập, AS/RS cần grant/client/session-state check, epoch hoặc cơ chế tương đương.

### 7.3. “Xóa user” không tự đồng nghĩa “xóa dữ liệu giao dịch”

Hệ ứng dụng có thể có đơn hàng, thanh toán, chứng từ và nghĩa vụ lưu độc lập với OAuth. Xóa account identity/token/grant **không mặc nhiên xóa các bản ghi nghiệp vụ** mà luật/hợp đồng hoặc quyền của bên khác yêu cầu giữ. Cần mapping mục đích rõ và dùng các biện pháp giảm định danh khi phù hợp, thay vì xóa mù quáng mọi record có cùng email.

## 8. Refresh token: xóa quá sớm có thể phá replay detection

Refresh token rotation thường làm RT cũ bị **consumed** sau lần dùng hợp lệ, AS cấp RT mới. Nếu xóa hết dấu vết RT cũ ngay tức thì, hệ thống có thể không phân biệt:

- Một RT chưa từng tồn tại.
- Một RT đã consumed nhưng lại bị trình bày lần nữa.
- Một RT bị revoke vì compromise.

```text
RT1 ACTIVE
  -> refresh thành công
  -> RT1 CONSUMED, RT2 ACTIVE

RT1 xuất hiện lại trong cửa sổ AS cần phát hiện:
  -> replay/reuse signal
  -> xử lý family theo policy
```

**RT1 không còn quyền refresh**, nhưng **fingerprint/tombstone tối thiểu** của RT1 có thể cần được giữ đủ để phát hiện reuse. Đó là retention **vì an ninh**, không phải lý do lưu mọi metadata người dùng mãi mãi.

### 8.1. Metadata tối thiểu phục vụ reuse detection

```json
{
  "kind": "refresh_token_tombstone",
  "token_fingerprint": "<HMAC-of-retired-RT>",
  "family_id": "<random-family-reference>",
  "generation": 7,
  "state": "CONSUMED",
  "consumed_at": "2026-12-05T09:00:00Z",
  "retain_until": "<policy-approved-timestamp>"
}
```

Đây là **schema minh họa**, không phải tiêu chuẩn bắt buộc. Khi không còn cần liên kết trực tiếp đến subject, có thể tách mapping định danh sang kho khác, hạn truy cập và chỉ giữ trạng thái tối thiểu cần ngăn replay.

### 8.2. Không giữ tombstone vô hạn

Retention phải gắn với vòng đời RT family, cửa sổ quan sát và mô hình rủi ro. Khi RT cũ không còn khả năng vượt qua điều kiện token validity và hệ thống đã hết mục đích replay/audit được phê duyệt, phải purge theo chính sách. Nếu còn **security hold** vì incident, hold cần có owner, hạn review và lý do.

### 8.3. Sender-constrained RT cũng cần quản lý xóa

RFC 9700 nêu các cơ chế chống replay với refresh token cho public client, trong đó có **rotation hoặc sender constraint** theo yêu cầu profile. Với RT bound DPoP/mTLS, metadata khóa/chứng thư (`cnf.jkt` hoặc `cnf["x5t#S256"]`) cũng cần vòng đời giữ/xóa tương ứng. Không lưu private key của client trong AS chỉ để có binding; AS/RS chỉ cần dữ liệu công khai/thumbprint phù hợp để xác minh.

## 9. Token store: TTL, batch deletion và partition lifecycle

Các kho dữ liệu khác nhau có cơ chế xóa khác nhau; policy phải phân biệt **khả năng token ngừng dùng** và **thời điểm byte biến mất khỏi storage**.

| Công nghệ/cơ chế | Có thể dùng để làm gì | Hạn chế phải kiểm tra |
|---|---|---|
| **Redis EXPIRE/PEXPIRE** | Tự động hết hạn key theo TTL, dùng cho cache/token records | Expiry không bảo đảm xóa ngay theo thời gian thực ở mọi replica/snapshot |
| **SQL deletion job** | Xóa batch theo `delete_after`, có audit tiến độ | Transaction, index, foreign keys, locks, vacuum/compaction, backups |
| **Partition drop** | Purge dữ liệu theo vùng thời gian trên bảng lớn | Retention của từng record phải phù hợp partition; có legal hold khác biệt |
| **Object lifecycle policy** | Xóa archive, export, backup object theo hạn | Versioning, object lock, replication, archive tiers |
| **Event-driven purge** | Phản ứng khi grant/account đóng hoặc privacy request đã duyệt | Event mất/trùng/sai thứ tự, consumer lag |
| **Cryptographic erasure** | Phá khóa mã hóa đủ riêng biệt để dữ liệu không giải mã được | Không thay việc xóa plaintext/bản sao ngoài phạm vi khóa |

**Redis TTL thường là cơ chế hỗ trợ**, không phải chứng cứ mọi bản sao dữ liệu đã bị xóa đúng `exp`. SQL `DELETE` xóa record logic khỏi bảng đang dùng, nhưng storage internals, WAL, replicas và backup có vòng đời riêng.

### 9.1. Ví dụ policy retention không chứa raw token

```yaml
# Cấu hình minh họa; KHÔNG phải cú pháp OAuth/RFC bắt buộc.
privacy_retention:
  access_token_metadata:
    inactive_on_exp_or_revocation: true
    cleanup_after_expiration: "approved short operational window"
    allow_indefinite_storage: false

  refresh_token_family:
    rotation_or_sender_constraint: required_by_security_profile
    consumed_token_tombstone:
      retain_until: "replay detection no longer required by policy"
      store_raw_token: false

  introspection_cache:
    maximum_ttl: "bounded by token exp and revocation policy"
    invalidate_on_revocation: true

  audit:
    purpose: security_and_accountability
    retention: "documented lawful period with access controls"
    raw_access_token_allowed: false

  backups:
    retention: "approved lifecycle with deletion reconciliation"
    restore_requires_revocation_and_erasure_replay: true

  deletion_request:
    require_identity_or_authority_verification: true
    record_scope_and_policy_exceptions: true
    track_by_store_and_processor: true
```

Các chuỗi mô tả cần được thay bằng thông số/cơ chế thật khi triển khai. **Không biến cấu hình ví dụ thành cơ chế xóa đã được triển khai.**

## 10. SQL deletion job: xóa từng đợt và giữ tính nhất quán

Giả sử AS lưu record token với các cột chính:

```sql
-- Ví dụ schema nội bộ rút gọn.
CREATE TABLE access_token_records (
    token_lookup_key VARCHAR(128) PRIMARY KEY,
    grant_id VARCHAR(64) NOT NULL,
    client_id VARCHAR(64) NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    status VARCHAR(16) NOT NULL,
    delete_after TIMESTAMP WITH TIME ZONE NOT NULL
);
```

Một tác vụ retention không nên dựa đơn thuần vào `issued_at` hay thời điểm tạo hàng. Cần bảo đảm token **không được dùng** và `delete_after` đã tới:

```sql
-- Pseudocode SQL cho chính sách, không phải portable SQL production.
SELECT token_lookup_key
FROM access_token_records
WHERE delete_after <= CURRENT_TIMESTAMP
  AND (status IN ('EXPIRED', 'REVOKED')
       OR expires_at <= CURRENT_TIMESTAMP)
ORDER BY delete_after
LIMIT 500;
```

Sau khi chọn batch, một worker có thể xóa theo khóa **với điều kiện trạng thái/thời điểm được kiểm tra lại trong transaction** để tránh race. Không chỉ đọc danh sách ở thời điểm T rồi xóa không điều kiện tại T+10 giây nếu record có thể được migrate hoặc gắn hold.

### 10.1. Các kiểm tra bắt buộc trước purge

- Không có token/grant đang active bị đưa vào tập purge sai.
- Hạn `delete_after` được định nghĩa theo policy, không do client tự gửi.
- Không có **legal/security hold** được phê duyệt áp dụng lên bản ghi.
- Tombstone/replay window của RT family được bảo toàn.
- Foreign key, trigger, index và replication không làm tạo bản sao không mong muốn.
- Batch size và giới hạn tải tránh làm AS/introspection timeout hàng loạt.
- Có audit **số lượng** record đã xử lý, không ghi raw token vào output.

### 10.2. Không hiểu `DELETE` là xóa vật lý tức thì

RDBMS có thể giữ thông tin ở WAL, MVCC pages, replicated storage hoặc backup cho tới compaction/retention. **Giải pháp phải mô tả đúng phạm vi bảo đảm** và có kế hoạch lifecycle cho phần dữ liệu phụ trợ, thay vì hứa xóa mọi byte trong thời gian transaction commit.

## 11. Cache introspection: vừa ngắn hạn vừa đúng quyền

Một RS có thể cache response:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

Nếu RS lưu cache lâu, dữ liệu liên kết subject và quyền tiếp tục tồn tại dù AS đã xóa record hoặc subject yêu cầu xóa. Đồng thời, cache `active:true` có thể khiến AT bị revoke **vẫn được chấp nhận** trong cửa sổ TTL.

### 11.1. Hai giới hạn độc lập phải cùng đúng

1. **Giới hạn xác thực:** cache dương không vượt thời hạn AT `exp` và policy thu hồi.
2. **Giới hạn riêng tư:** cache chỉ giữ các metadata cần cho RS, xóa/invalidate khi không còn mục đích hoặc khi có sự kiện relevant.

```text
positive_cache_ttl =
    min(policy_cache_ttl, max(0, token_exp - current_time))
```

Ví dụ RS có cache policy 15 giây, token còn 5 giây: không cache `active:true` thêm 15 giây. Nếu AS không trả `exp`, RS cần TTL chặt và hợp đồng metadata phù hợp; không tự suy expiry từ độ dài chuỗi opaque.

### 11.2. Cache key cũng có thể là dữ liệu cần xóa

Không dùng raw bearer token làm key ở cache/log khi có thể dùng fingerprint/HMAC an toàn. Cache key phải bao gồm **issuer/AS đáng tin, token fingerprint, RS/audience/policy context** khi metadata phụ thuộc caller. Đừng dùng kết quả của Orders API cho Payments API vì cùng token string.

Khi user/token được xóa theo chính sách, cần invalidate **value và key liên quan**, không chỉ xóa response body mà giữ một index chứa subject ID vô hạn.

### 11.3. Invalidation không thay TTL

Event bus có thể mất event hoặc consumer bị chậm. TTL hữu hạn và `exp` cap vẫn cần để không phụ thuộc hoàn toàn vào push invalidation. Nếu privacy policy yêu cầu purge nhanh hơn TTL fallback, phải thay kiến trúc hoặc đặt ràng buộc mạnh hơn; không tuyên bố đã xóa khắp RS khi mới gửi event.

## 12. Logs và audit: mục đích khác nhau, thời hạn khác nhau

**Log truy cập vận hành** và **security audit record** không nên mặc định có cùng thời hạn. Log có thể chứa request metadata ở mức cao, audit có thể cần chứng minh một sự kiện revoke/incident; cả hai đều cần **data minimization và retention cụ thể**.

### 12.1. Log không nên chứa token raw ngay từ đầu

Không an toàn:

```text
INFO /orders/123 Authorization: Bearer <opaque-access-token>
DEBUG /introspect body=token=<opaque-access-token>
```

An toàn hơn:

```json
{
  "event_code": "TOKEN_INTROSPECTION_DENIED",
  "request_id": "req-123",
  "route_template": "/orders/:id",
  "token_fingerprint": "<HMAC-for-correlation-when-needed>",
  "decision": "deny",
  "reason_category": "inactive"
}
```

**Fingerprint cũng cần chính sách retention** nếu liên kết được với subject/grant. Không đưa raw token, RT, client secret hoặc DPoP proof vào metric labels, error messages, DLQ hay support artifacts.

### 12.2. Định nghĩa dữ liệu audit tối thiểu

Một audit event về xóa/thu hồi có thể chỉ cần:

- `operation_id`, `policy_version`, `actor_role`/authorized principal, `subject_reference` đã bảo vệ.
- Loại dữ liệu và **phạm vi** xử lý, không cần lưu raw token.
- `requested_at`, `committed_at`, `verified_at`, trạng thái từng store.
- Reason code, exception/hold reason ở mức không phơi bày dữ liệu nhạy cảm.
- Số bản ghi đã xử lý, checksum/fingerprint theo hợp đồng có khả năng kiểm chứng.

Không cần nhúng toàn bộ profile người dùng hoặc nội dung access log chỉ để ghi bằng chứng “đã xóa”. **Audit nên chứng minh quy trình, không trở thành kho bí mật thứ hai.**

### 12.3. Lưu audit và xóa dữ liệu chủ thể

Một số bản ghi audit có thể cần giữ theo nghĩa vụ hoặc lợi ích được pháp luật cho phép, nhưng **không có ngoại lệ chung cho mọi loại dữ liệu**. Policy cần nêu rõ căn cứ, thời hạn, scope và người phê duyệt. Khi được phép, nên xóa/giảm liên kết subject ở log và giữ các chỉ số tổng hợp không định danh thay cho raw events.

## 13. Subject deletion request: xác minh quyền trước khi xóa

Một yêu cầu “xóa dữ liệu của user X” không nên được thực hiện chỉ vì caller biết `sub` hoặc email. **Xóa tài khoản và grant có thể gây mất quyền truy cập**, nên endpoint/workflow phải kiểm tra người yêu cầu có quyền và phạm vi hợp lệ.

### 13.1. Các bước nghiệp vụ tối thiểu

1. **Nhận yêu cầu:** phân loại xóa tài khoản, ngắt kết nối một OAuth client, xóa session hay xóa log theo policy.
2. **Xác minh danh tính/quyền:** người dùng tự yêu cầu, admin được ủy quyền hoặc policy-based retention job.
3. **Xác định đúng subject/tenant:** không dựa vào email có thể thay đổi hoặc trùng giữa hệ thống.
4. **Lập bản đồ dữ liệu:** AS token/grant, RT family, RS caches, logs, backups, third-party processors, application domain data.
5. **Đánh giá nghĩa vụ/ngoại lệ:** retention, security hold, tính toàn vẹn nghiệp vụ, trách nhiệm xử lý dữ liệu.
6. **Chặn quyền truy cập sớm:** revoke hoặc disable credentials phù hợp nếu yêu cầu xóa bao gồm chấm dứt phiên.
7. **Xóa/ẩn danh theo policy từng kho**; theo dõi phần bất đồng bộ và bản sao.
8. **Xác minh/ghi receipt:** chỉ tuyên bố phạm vi đã kiểm tra; nêu phần còn pending hoặc hold khi được phép.

### 13.2. Đừng suy một subject chỉ từ `sub` toàn cục

Trong OAuth/OIDC, `sub` có ngữ cảnh issuer/IdP; cùng chuỗi `sub` từ hai issuer không nhất thiết đại diện cùng một người. Với một tổ chức nhiều tenant/client, deletion key nên có **issuer và tenant/subject mapping** đáng tin, tránh xóa dữ liệu của người khác.

```text
subject_selector = {
    issuer_id,
    tenant_id,
    subject_id,
    optional_grant_scope
}
```

Đây là schema thiết kế, không phải tham số chuẩn của RFC 7662. Nếu có pairwise subject identifiers, phải dùng mapping được phép thay vì tự ghép ID suy đoán.

## 14. Xóa nhất quán trong hệ thống nhiều dịch vụ

Một yêu cầu xóa có thể phải đi qua **nhiều store độc lập**. Transaction của một RDBMS không tự bao phủ Redis, Kafka, object storage, AS instances, gateway cache và backup.

```mermaid
flowchart TD
    P[Deletion orchestrator] --> V[Verify scope, authority, policy]
    V --> B[Commit revoke / security epoch barrier]
    B --> J[(Durable deletion job + version)]
    J --> T[AS token / RT family store]
    J --> G[Grant / session / subject mapping]
    J --> C[RS and gateway introspection caches]
    J --> L[Operational logs and approved exports]
    J --> M[Processors / DLQ / analytics]
    J --> K[Backup retention and restore controls]
    T --> A[Per-store completion evidence]
    G --> A
    C --> A
    L --> A
    M --> A
    K --> A
    A --> R{All obligations resolved?}
    R -->|No| E[Retry / review hold / alert]
    R -->|Yes| Z[Verified scoped completion receipt]
```

**Một lệnh “delete user” không nên phát nhiều thao tác không theo dõi rồi trả “completed” ngay lập tức.** Thay vào đó cần một **orchestrator** hoặc workflow bền vững với:

- `operation_id` duy nhất/idempotent.
- Mục tiêu đã xác minh: issuer, tenant, subject và phạm vi grant/loại dữ liệu.
- `policy_version` và deadline riêng từng store.
- Revision/security epoch đã commit để ngăn token cũ quay lại.
- Retry/backoff, dead-letter và escalation khi consumer lỗi.
- Receipt từng store, với trạng thái **completed / pending / held / failed**.

### 14.1. Deletion event không được mang dữ liệu cần xóa

Không an toàn:

```json
{
  "event": "DELETE_USER",
  "email": "person@example.test",
  "access_tokens": ["<raw-AT1>", "<raw-AT2>"],
  "refresh_token": "<raw-RT>"
}
```

Sự kiện trên **tạo thêm bản sao** dữ liệu cá nhân và credential ở event broker, DLQ, consumer logs và retry storage.

Tốt hơn:

```json
{
  "event_type": "privacy.deletion.requested",
  "operation_id": "del-abc123",
  "subject_ref": "<opaque-internal-selector>",
  "scope": "authn_credentials_and_associated_metadata",
  "policy_version": "privacy-v5",
  "security_revision": 18,
  "requested_at": "2026-12-05T09:00:00Z"
}
```

`subject_ref` vẫn có thể là dữ liệu liên kết được với cá nhân, cần bảo vệ truy cập và xóa theo retention của chính workflow. Không dùng bearer token làm `operation_id` hoặc `subject_ref`.

### 14.2. At-least-once và out-of-order events

Event broker có thể giao một event nhiều lần hoặc sai thứ tự. Consumer xóa cần:

1. **Idempotent:** cùng `operation_id` chạy lại không phục hồi record đã xóa.
2. **Revision-aware:** event cũ không được ghi đè trạng thái newer revoke/deletion.
3. **Scope-safe:** không xóa nhầm tenant/issuer khác.
4. **Progress-aware:** ghi lại store nào hoàn thành và lý do còn pending.
5. **No-resurrection:** không cho một async “upsert session” cũ tạo lại token/subject mapping sau khi barrier đã có hiệu lực.

### 14.3. Race giữa phát hành token và xóa

```text
09:00:00.000 AS bắt đầu refresh RT1
09:00:00.010 Privacy workflow revoke grant và ghi security epoch=18
09:00:00.020 AS chuẩn bị commit AT2/RT2 từ phiên cũ
```

Nếu AS chỉ kiểm tra grant trước lúc thao tác xóa bắt đầu, nó có thể vô tình cấp AT/RT mới **sau khi yêu cầu xóa đã cam kết chặn phiên**. Cần transaction/version/CAS hoặc cơ chế đối chiếu trạng thái gần lúc commit issuance để đảm bảo:

```text
new_token_issued_only_if:
    client/grant/session currently valid
    AND expected_security_revision matches current_revision
    AND policy permits issuance
```

Không dựa vào mỗi timestamp giây để giải quyết mọi race: hai sự kiện có thể xảy ra cùng một giây, replica có thể chậm.

## 15. Backup, snapshot và WAL: vấn đề “xóa rồi vẫn còn”

Ví dụ:

```text
Ngày 01: Backup chứa AT1, grant G1, subject S1
Ngày 03: User yêu cầu xóa; AS revoke G1, xóa token record
Ngày 05: Phục hồi snapshot ngày 01 vì sự cố hệ thống
Ngày 05: Nếu không áp deletion/revocation ledger, AT1/G1/S1 có thể xuất hiện lại
```

Đây là một rủi ro **bảo mật và riêng tư**:

- AT1 có thể trở lại `active:true` nếu AS coi snapshot là nguồn sự thật duy nhất.
- Các liên kết `subject_id`/session đã được xóa có thể xuất hiện lại.
- Những bản ghi cũ có thể được nhân bản sang logs/analytics sau restore.
- Hệ thống có thể báo “đã xóa” dù restore tái tạo dữ liệu.

### 15.1. Hai vòng đời phải được điều phối

1. **Active data lifecycle:** dữ liệu trên store chính/replica/cache bị xóa hoặc vô hiệu theo policy.
2. **Backup lifecycle:** snapshot/WAL/archive được bảo vệ, hạn chế truy cập, tự hết hạn hoặc được xóa theo lịch, và khi restore phải **tái áp policy và deletion ledger** trước khi mở lại phục vụ.

Không tuyên bố có thể xóa một record cụ thể ra khỏi mọi incremental backup nếu công nghệ không hỗ trợ. **Chính sách phải nói đúng khả năng của storage**, gồm việc backup có thể được giữ tới cuối vòng đời đã công bố và không được đưa trở lại phục vụ nếu chưa tái áp deletion state.

### 15.2. Durable deletion ledger và revocation barrier

Một **deletion ledger** có thể ghi:

```text
operation_id: del-abc123
target_reference: protected_subject_or_grant_id
security_revision: 18
effective_at: 2026-12-05T09:00:00Z
stores_completed: [...]
backup_reconciliation: required_on_restore
ledger_retain_until: approved_deadline
```

Ledger **không nên trở thành hồ sơ cá nhân vĩnh viễn**. Chỉ giữ reference tối thiểu và thời hạn cần thiết để ngăn phục hồi sai; khi hết mục đích, xóa/giảm liên kết theo policy. Nếu dùng `security_epoch`, nguồn epoch phải bền vững, không rollback cùng snapshot cũ.

### 15.3. Restore checklist

- Restore ở vùng cách ly trước, chưa nhận traffic token issuance/introspection.
- Lấy deletion/revocation ledger hoặc nguồn barrier bền vững **mới hơn backup**.
- Reapply revoke, deleted-subject state và grant/client epoch.
- Xóa/ẩn danh dữ liệu subject đã có request hiệu lực mà snapshot còn giữ, theo policy.
- Kiểm tra token đã revoke **không trở lại `active:true`**.
- Kiểm tra retention jobs và cache invalidation hoạt động lại.
- Chỉ sau khi xác minh mới mở lại RS/AS.

**Cơ chế phục hồi không được làm mất tác dụng yêu cầu xóa hoặc thu hồi đã có hiệu lực.**

## 16. Cryptographic erasure không phải “xóa dữ liệu miễn phí”

**Cryptographic erasure** có thể làm dữ liệu mã hóa không thể giải mã thực tế bằng cách hủy **khóa cần thiết** theo một mô hình quản lý khóa an toàn. Nó có thể hữu ích khi nhiều bản sao mã hóa khó xóa ngay, nhưng chỉ hiệu quả nếu:

1. Tất cả bản sao cần xử lý thực sự được mã hóa bằng khóa có thể hủy phù hợp.
2. Không có **plaintext copies**, unencrypted logs, exports hay keys được backup/escrow mà vẫn truy cập được.
3. Khóa được quản lý và hủy theo quy trình có thể kiểm chứng.
4. Khóa không **dùng chung** cho dữ liệu phải tiếp tục sử dụng của chủ thể khác.
5. Có chính sách rotation/retention của key versions và incident recovery.

### 16.1. HMAC lookup key không phải encryption key

AS có thể tra opaque token record bằng:

```text
lookup_key = "at:v5:" + hex(
    HMAC_SHA256(K_lookup_v5, "access-token:" || raw_opaque_token)
)
```

**HMAC là hàm xác thực/hash có khóa, không phải mã hóa record.** Hủy `K_lookup_v5` có thể khiến AS **không tra cứu được** token records phụ thuộc vào khóa đó, nhưng:

- Không xóa metadata hay subject ID đang lưu trong record.
- Không xóa raw bearer token trong log hoặc memory.
- Có thể gây outage đối với AT/RT khác đang sống nếu dùng chung key.
- Không chứng minh mọi backup/key copy đã bị hủy.

Do đó **không gọi hủy HMAC lookup key là biện pháp erasure đầy đủ** của dữ liệu người dùng. Nó là thay đổi key lifecycle có tác dụng phụ an ninh/availability và phải được thiết kế riêng.

### 16.2. Key-per-subject hoặc envelope encryption

Một số hệ thống chọn mã hóa dữ liệu nhạy cảm bằng data-encryption key (DEK) riêng cho subject/tenant và dùng KMS wrap DEK. Khi được thiết kế đúng, hủy DEK liên quan có thể hỗ trợ erasure. Nhưng:

- Token store có thể cần index/metadata không được mã hóa bằng DEK đó.
- Audit/log/analytics có thể có bản sao dữ liệu không nằm dưới cùng khóa.
- DEK có thể được giữ ở cache, replica hoặc backup; cần toàn bộ lifecycle.
- Ràng buộc khóa theo subject quá rộng có thể phá dữ liệu cần giữ theo ngoại lệ hợp lệ.

**Cryptographic erasure là một lựa chọn kiến trúc, không thay thế data inventory và kiểm chứng phạm vi.**

## 17. Introspection response và data minimization

Để RS kiểm tra một AT, nó có thể cần:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "pairwise-user-reference",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

Nhưng **không phải mọi RS đều cần email, tên đầy đủ, vai trò nội bộ, địa chỉ, thiết bị hoặc danh sách tất cả grant**. AS nên thực thi:

- **Minimization:** chỉ trả metadata cần cho RS và policy.
- **Caller authorization:** RS chỉ được introspect token và đọc thông tin trong phạm vi được phép.
- **Audience isolation:** Orders API không tự nhận metadata dành riêng Payments API.
- **Subject pseudonymization khi phù hợp:** dùng identifier tối thiểu, ổn định trong phạm vi cần thiết.
- **No-store/no-log policy:** response không bị ghi nguyên vào telemetry hoặc shared cache.
- **Retention:** RS không tự lưu response lâu hơn `exp`/policy.

Trong RFC 7662, `active` là trường bắt buộc; các trường như `aud`, `scope`, `sub`, `exp` tùy profile và bối cảnh. **Đặc tả không yêu cầu AS công bố toàn bộ user profile** để chứng minh token active.

### 17.1. Khi metadata không còn tồn tại

Nếu subject/grant bị xóa và token đã bị revoke, introspection có thể trả:

```json
{"active": false}
```

Không nên phân biệt quá chi tiết “đã xóa user”, “không tìm thấy token”, “token từng thuộc user X” với caller không có quyền. Một response inactive tối thiểu giúp hạn chế lộ trạng thái và metadata không còn cần.

### 17.2. Cache ở RS có thể chứa PII

Khi introspection response có `sub` hoặc claims khác, RS cache phải được đưa vào data inventory và deletion workflow. **Không chỉ xóa cache ở AS** rồi mặc định RS/gateway đã xóa. Có thể cần event invalidation theo token/grant/session reference hoặc TTL đủ ngắn phù hợp SLO.

## 18. Privacy của opaque token so với JWT

| Khía cạnh | Opaque access token | JWT access token |
|---|---|---|
| Thông tin trực tiếp trong chuỗi | Thường không có claims tự đọc được | Payload thường có claims base64url, **không mặc nhiên mã hóa** |
| Nơi metadata được quản lý | Token store/AS | Claims trong token và đôi khi thêm state ngoài |
| Kiểm soát nội dung tiết lộ tới RS | AS có thể trả metadata tối thiểu qua introspection | Claims đã phát hành có thể tới RS/người giữ JWT |
| Thu hồi sớm | AS có thể chuyển `active:false`; RS cache có độ trễ | Cần cơ chế state/denylist/epoch/introspection hoặc TTL ngắn |
| Xóa record token tại AS | Có thể xóa metadata theo policy sau khi inactive | Không xóa được mọi bản sao JWT đã phát hành ở client/log |
| Xóa claims đã được phát hành | Opaque string không tự chứa claims, nhưng introspection cache/log có thể chứa | JWT claims đã phát hành vẫn có thể nằm trong token ở client/log cho tới khi bản sao được xóa |
| Replay khi lộ Bearer token | Có thể xảy ra | Có thể xảy ra |
| Scope/audience/expiry enforcement | RS xác minh từ AS/cache hợp lệ | RS xác minh claims và profile, cùng policy |

**Opaque token có ưu thế giảm lượng thông tin công khai trong chính token**, nhưng không phải “privacy guarantee tự động”. Introspection response, AS logs, subject mappings và backups vẫn có thể chứa dữ liệu cá nhân. **JWT cũng không đồng nghĩa không thể thiết kế quyền riêng tư**, nhưng cần rất cẩn thận với claims được phát hành và các bản sao ngoài quyền AS.

### 18.1. Không đánh đồng JWT encryption và JWT signing

JWT chỉ được ký (JWS) có payload có thể đọc được, dù không thể sửa mà vẫn giữ chữ ký hợp lệ. Mã hóa (JWE) là một lựa chọn khác với tradeoffs riêng. **Không dùng ký JWT làm biện pháp xóa/ẩn dữ liệu đã phát hành**.

## 19. Legal hold và retention exceptions: có căn cứ, có thời hạn

Chính sách bảo vệ dữ liệu cá nhân chịu ảnh hưởng luật áp dụng, hợp đồng, mục đích xử lý và vai trò controller/processor. Ví dụ, các khuôn khổ như GDPR có nguyên tắc **storage limitation** và quyền yêu cầu xóa trong những điều kiện nhất định; có thể có **ngoại lệ** liên quan nghĩa vụ pháp lý hoặc quyền/lợi ích được pháp luật công nhận. Những điều này **không tạo một TTL chung cho access token hoặc logs**.

Không biến một diễn giải kỹ thuật thành kết luận pháp lý. Chính sách triển khai cần được chủ sở hữu dữ liệu/bộ phận tuân thủ xác nhận theo bối cảnh.

### 19.1. Một hold hợp lệ cần những gì?

| Thuộc tính | Mục tiêu |
|---|---|
| `hold_id` | Có ID để audit/đối chiếu |
| `reason_category` | Nêu mục đích giữ có căn cứ |
| `authorized_owner` | Ai phê duyệt và chịu trách nhiệm |
| `scope` | Dữ liệu/subject/token family nào bị giữ |
| `approved_at` | Thời điểm phê duyệt |
| `review_at` | Thời điểm bắt buộc xem lại |
| `release_conditions` | Khi nào phải bỏ hold và purge |
| `access_controls` | Ai được phép truy cập dữ liệu giữ lại |

**Hold không nên là một cờ vĩnh viễn không owner và không lịch review.** Nếu chỉ cần chứng minh sự kiện revoke, không nhất thiết giữ toàn bộ raw token, IP, email hoặc dữ liệu profile.

### 19.2. Minh bạch về trạng thái xóa

Một báo cáo tiến độ nên phân biệt:

- **DELETION_REQUESTED:** có yêu cầu hợp lệ.
- **ACCESS_DISABLED / REVOCATION_COMMITTED:** token/grant không còn được AS chấp nhận.
- **ACTIVE_STORES_PURGED:** nguồn dữ liệu đang hoạt động được xử lý.
- **CACHE_INVALIDATED:** các cache thuộc phạm vi đã xử lý/TTL hết.
- **BACKUP_LIFECYCLE_PENDING:** snapshot được giữ theo chu kỳ đã công bố, có restore controls.
- **HELD_WITH_BASIS:** dữ liệu cụ thể tạm giữ do ngoại lệ có căn cứ và lịch review.
- **VERIFIED_COMPLETE_WITH_SCOPE:** các hạng mục theo chính sách đã được chứng minh hoàn tất.

Không dùng một ô `deleted=true` để che sự khác nhau giữa xóa active DB và xóa/retire backup.

## 20. Pseudocode: workflow xóa idempotent và an toàn

Ví dụ dưới đây mô tả **logic orchestration**, không phải mã có thể chạy trực tiếp hoặc thay thế IAM/privacy compliance review.

```text
request_deletion(request):
    authenticate_and_authorize_requester(request)
    target = resolve_issuer_tenant_subject_scope(request)
    policy = load_approved_retention_policy(target)
    operation_id = stable_authorized_operation_id(request)

    if existing_operation(operation_id):
        return existing_status_without_repeating_side_effects()

    obligations = classify_data_and_approved_exceptions(target, policy)
    record_minimal_deletion_job(operation_id, target, obligations)

    # Chặn issuance/use trước khi dọn các record phục vụ xác thực.
    revision = commit_revoke_and_issuance_barrier(target)
    enqueue_authenticated_cache_invalidation(target, revision)

    for store in obligations.active_stores:
        if store.has_approved_hold:
            mark_scope_held_with_review_deadline(store)
            continue
        if store.retention_deadline_not_reached:
            mark_pending_until_deadline(store)
            continue
        delete_with_scope_and_revision_guard(store, target, revision)
        record_minimal_completion_evidence(store)

    enqueue_backup_restore_reconciliation(target, revision)
    verify_introspection_inactive_and_resource_server_denial(target)
    return scoped_progress_or_completion_receipt(operation_id)
```

**Các bước có thể bất đồng bộ và lặp lại**. Workflow không được kết luận xóa xong khi mới phát event, chưa có consumer receipt, hoặc khi audit/backup còn nằm trong scope phải xử lý.

### 20.1. Xử lý tiến độ theo từng kho

```json
{
  "operation_id": "del-abc123",
  "policy_version": "privacy-v5",
  "revocation": "COMMITTED",
  "results": [
    {"store": "token-primary", "status": "PURGED"},
    {"store": "grant-mappings", "status": "PURGED"},
    {"store": "rs-introspection-cache", "status": "VERIFIED"},
    {"store": "security-audit", "status": "HELD_WITH_APPROVED_DEADLINE"},
    {"store": "backups", "status": "LIFECYCLE_PENDING"}
  ],
  "overall_status": "PARTIALLY_COMPLETE"
}
```

API trả trạng thái progress cũng cần kiểm tra quyền caller; không công khai tên store, ID subject hoặc hold reason nhạy cảm nếu không cần. Ví dụ dùng để làm rõ **không nên báo hoàn tất tuyệt đối khi chưa hoàn tất**.

### 20.2. Bảo đảm không bị đua ghi lại

Một client/AS instance đang xử lý refresh hoặc signup retry có thể tạo record sau khi deletion job chạy. Cần:

- **Write barrier/security epoch** tại nguồn issuance.
- Idempotent deletion workers và check policy version.
- Reconciliation job tìm **late writes** sau thời điểm barrier.
- Kiểm tra mọi luồng provisioning có thể tạo lại subject mapping.
- Logic restore không phục hồi dữ liệu đã xóa/credential đã revoke.

Không coi một lần chạy SQL DELETE là kết thúc nếu write path chưa bị giới hạn.

## 21. Tình huống thực tế 1: user ngắt quyền truy cập của một ứng dụng

Một người dùng đã cho phép **Orders Portal** truy cập `orders-api` với scope `orders:read`. Sau một thời gian, user vào trang quản lý kết nối và chọn **ngắt quyền ứng dụng**. Yêu cầu này khác với xóa toàn bộ tài khoản.

Thông tin minh họa:

```text
issuer: auth.example.test
subject: employee-123
client: orders-portal
grant: grant-orders-456
scope: orders:read
active AT: AT1
current RT: RT7
```

### 21.1. Phạm vi đúng

1. Xác thực người yêu cầu và xác định **grant của Orders Portal**, không xóa mọi OAuth grant của user.
2. Revoke/disable grant và RT family liên quan để **không cấp AT mới**.
3. AS/RS bảo đảm AT1 không được chấp nhận theo policy thu hồi grant; kiểm chứng introspection.
4. Invalidate introspection cache ở Orders API, giới hạn cửa sổ positive cache.
5. Xóa token records, RT family metadata và grant mapping khi tới retention deadline; giữ tombstone/audit tối thiểu nếu cần phát hiện replay hoặc giải trình thao tác.
6. **Không tự xóa đơn hàng** chỉ vì user ngắt ứng dụng, trừ khi có yêu cầu/điều kiện nghiệp vụ riêng.

### 21.2. Ma trận dữ liệu sau thao tác

| Dữ liệu | Tác động ngay | Tác động theo retention |
|---|---|---|
| AT1 | Inactive sau revoke có hiệu lực | Purge record theo deadline |
| RT7 / RT family | Không được dùng refresh | Giữ record reuse tối thiểu, purge khi hết mục đích |
| Grant mapping | Đánh dấu revoked/closed | Xóa/giảm liên kết theo chính sách |
| Introspection cache RS | Invalidate hoặc hết TTL được giới hạn | Không giữ subject/scope vượt policy |
| Audit “user disconnected app” | Ghi receipt tối thiểu | Purge/giảm định danh khi hết mục đích |
| Orders domain data | **Không tự bị xóa** | Theo vòng đời dữ liệu giao dịch riêng |

**Không nhầm user disconnect với data erasure toàn tài khoản.** Cùng một subject có thể có nhiều client/grant còn hợp lệ.

## 22. Tình huống thực tế 2: xóa tài khoản nhưng cần giữ audit sự cố có căn cứ

User gửi yêu cầu xóa dữ liệu cá nhân. Nền tảng có:

- 6 access token từng được cấp, 2 token còn hạn.
- 1 refresh token family cho thiết bị di động.
- Introspection cache ở 3 RS instance.
- App access logs và một security incident liên quan account.
- Backup snapshot chạy theo chu kỳ đã công bố.

**Quy trình đúng không phải** “DELETE FROM users WHERE email = ...” rồi thông báo toàn bộ dữ liệu đã biến mất.

### 22.1. Luồng xử lý minh họa

| Bước | Hành động | Trạng thái xác minh |
|---|---|---|
| 1 | Xác minh người yêu cầu, issuer/tenant và subject mapping | `REQUEST_VALIDATED` |
| 2 | Phân loại dữ liệu/ngoại lệ và chọn retention policy version | `SCOPE_RESOLVED` |
| 3 | AS revoke các grant/session/RT liên quan | `ACCESS_DISABLED` |
| 4 | Test introspection với token canary/đường xác minh được kiểm soát | `REVOCATION_VERIFIED` |
| 5 | Purge subject mappings/token records đủ điều kiện, chặn late writes | `ACTIVE_PURGE_CONFIRMED` |
| 6 | Invalidate cache ở RS và kiểm tra trên 3 instance | `CACHE_VERIFIED` |
| 7 | Logs được xử lý theo purpose-specific retention | `LOG_SCOPE_RESOLVED` |
| 8 | Incident audit được giữ tối thiểu nếu có hold/căn cứ hợp lệ, có lịch review | `HELD_WITH_BASIS` |
| 9 | Snapshot tiếp tục lifecycle và phải reapply ledger nếu restore | `BACKUP_LIFECYCLE_PENDING` |
| 10 | Cấp báo cáo phạm vi hoàn thành và phần chưa hoàn thành | `PARTIAL_OR_SCOPED_COMPLETE` |

**Không giữ incident audit vô hạn chỉ vì “an ninh cần”.** Nếu phải giữ, cần phạm vi thông tin tối thiểu, owner phê duyệt, thời hạn và quyền truy cập riêng.

### 22.2. Privacy và security có thể đồng thời đúng

Các thông tin định danh không còn cần cho authn và mục đích xử lý hợp lệ nên được xóa/giảm liên kết theo policy. Trong khi đó, một **token fingerprint** hoặc **security epoch** tối thiểu có thể tiếp tục cần để ngăn credential đã revoke được chấp nhận; phải chứng minh thời hạn đó còn có căn cứ và không có thiết kế giảm dữ liệu nào tốt hơn.

## 23. Tình huống thực tế 3: xóa nhầm RT tombstone quá sớm

Giả sử AS triển khai refresh token rotation:

```text
09:00  RT1 được dùng hợp lệ, AS cấp RT2
09:00  RT1 = CONSUMED
09:01  Cleanup job xóa mọi record có status != ACTIVE
09:02  Một request dùng RT1 lần nữa
```

Nếu AS đã xóa hoàn toàn thông tin RT1, nó có thể không nhận biết đây là **RT đã consumed** thuộc family nào. Tùy triển khai, AS có thể chỉ trả `invalid_grant` thay vì phát hiện reuse/revoke current family, làm mất một lớp bảo vệ theo policy.

### 23.1. Khắc phục

1. Tách **trạng thái dùng để xác thực** khỏi **deadline xóa record**.
2. Giữ fingerprint/generation/consumed marker ở mức tối thiểu đủ cho reuse detection.
3. Đặt retention theo **khả năng replay còn ý nghĩa**, không theo TTL ngắn của AT.
4. Không lưu raw RT khi chỉ cần fingerprint có khóa.
5. Xóa tombstone khi deadline được phê duyệt tới, không giữ vô hạn.
6. Kiểm thử RT reuse trước/sau thời hạn giữ; document rõ ranh giới phát hiện.

**Privacy không yêu cầu bỏ tính năng chống replay**, nhưng security cũng không biện minh việc giữ mọi raw credential mãi mãi.

## 24. Tình huống thực tế 4: xóa ở primary nhưng backup phục hồi token

```text
T0: AT1 ACTIVE trong snapshot
T1: AT1 bị revoke và subject yêu cầu xóa
T2: Token record được purge ở primary
T3: Store gặp sự cố, phục hồi snapshot T0
T4: AT1 lại xuất hiện trong snapshot; nếu AS không có barrier -> nguy cơ active
```

**Kiểm soát cần có:**

- Deletion/revocation ledger hoặc security epoch có độ bền và không rollback cùng snapshot.
- Restore gate không cho AS phát hành/introspect theo state cũ trước khi áp ledger.
- Reconciliation xóa dữ liệu subject theo các request hiệu lực sau snapshot.
- Kiểm tra tất cả RS/gateway caches được invalidate.
- Audit restore, thời gian khôi phục và số record bị tái xuất hiện trong vùng cách ly.

Đây là lý do **deletion workflow phải là một phần của disaster recovery plan**, không chỉ là batch job chạy lúc hệ thống bình thường.

## 25. Tình huống thực tế 5: log từng chứa raw bearer token

AS đã tối ưu token store và chỉ lưu HMAC fingerprint, nhưng API gateway lại ghi:

```text
GET /orders/123 Authorization: Bearer <opaque-access-token>
```

Sau khi user yêu cầu xóa, token record được purge khỏi AS nhưng log vẫn còn bản sao raw token. **Opaque token không thể bảo vệ privacy khi telemetry giữ credential raw**.

### 25.1. Phòng ngừa

- Dùng log schema allowlist: `request_id`, `route_template`, `http_status`, `decision`, `duration`.
- Redact `Authorization`, `Cookie`, `DPoP`, `token`/`refresh_token` và client secrets trên mọi logger/agent.
- Không để token trong URL, query, debug exception, crash report hoặc DLQ.
- Đưa log index/replicas/exports/backup vào retention map.
- Hạn quyền đọc và export telemetry theo mục đích.

### 25.2. Khi đã phát hiện exposure

Một log chứa raw bearer AT là **sự cố credential exposure** tiềm năng:

1. Cô lập/khắc phục nguồn ghi log mới.
2. Xác nhận token còn sống và phạm vi quyền/đối tượng.
3. Revoke token/grant phù hợp và kiểm chứng RS từ chối trong SLO.
4. Kiểm kê log copies, cảnh báo đã gửi, support ticket và retention.
5. Purge/limit copies theo incident/privacy policy có căn cứ.
6. Test regression với sentinel token giả.

**Purge log không thay revoke; revoke không thay purge log.** Hai việc giải quyết hai rủi ro khác nhau.

## 26. Kiểm thử chính sách xóa theo vòng đời

Test cần đi qua **AS/token store → introspection → RS/gateway → cache → logs/processor → backup/restore**. Chỉ test một SQL DELETE không đủ.

| Ca kiểm thử | Điều kiện | Kỳ vọng |
|---|---|---|
| AT chưa hết hạn | `now < exp`, chưa revoke | Retention job không xóa nhầm record active |
| AT hết hạn | `now >= exp` | Introspection inactive dù cleanup chưa chạy |
| AT hết hạn, chưa tới `delete_after` | Record còn vì buffer được duyệt | RS không cho phép sử dụng |
| AT hết hạn, tới `delete_after` | Không có hold và dependency | Record được purge theo policy |
| AT revoked trước hạn | Có `revoked_at` | Introspection inactive trước khi physical delete |
| Revoke và delete đồng thời | Hai worker xử lý cùng token | Không re-enable hoặc cấp nhầm quyền |
| Delete operation lặp | Cùng `operation_id` xử lý 3 lần | Idempotent, kết quả nhất quán |
| Event đến sai thứ tự | Event cũ tới sau revision mới | Không phục hồi data/state cũ |
| Xóa sai tenant | Trùng subject string ở hai issuer/tenant | Không xóa tenant/issuer khác |
| User không có quyền yêu cầu | Caller biết `sub` nhưng không được phép | Reject, không tiết lộ user existence nếu không được phép |
| User revoke một client | Các client/grant khác còn hợp lệ | Chỉ xử lý đúng grant được yêu cầu |
| User xóa toàn account | Nhiều grant/session | Disable đúng tập token theo policy |
| RT single-use | RT1 -> RT2 | RT1 consumed, RT2 current |
| RT reuse khi tombstone còn giữ | RT1 được trình bày lại | Replay detection và hành động family đúng policy |
| RT tombstone đến hạn purge | Không còn mục đích giữ | Purge dữ liệu đúng deadline |
| RT tombstone xóa quá sớm | Replay trong cửa sổ policy | Test thất bại, cảnh báo thiết kế |
| Client disabled | AT còn `exp` | Policy gating chặn AT nếu yêu cầu |
| Client re-enabled | Token trước incident còn hạn | Không hồi sinh token đã revoke |
| Introspection caller sai | RS dùng credential không hợp lệ | AS 401 caller auth, không lộ token metadata |
| AS trả `active:false` | Token không có record hoặc revoked | RS từ chối |
| AS timeout | Không có cache còn hạn | RS fail closed, lỗi dịch vụ |
| RS cache còn hạn khi revoke | Positive entry trước lệnh revoke | Đo revocation-to-denial và invalidation |
| Cache dương gần `exp` | Token còn 5 giây, cache policy 20 | TTL không vượt 5 giây |
| Cache chứa `sub` | Subject bị xóa theo policy | Cache được invalidate/expire trong hạn |
| Cache sai audience | Orders cache bị dùng ở Payments | Không chia sẻ kết quả khác context |
| Logger / APM / DLQ | Request có sentinel token giả | Không có raw token trong dữ liệu đã lưu |
| HMAC fingerprint | Fingerprint trong audit/log | Có retention và quyền đọc phù hợp; không coi anonymous |
| Cleanup worker lỗi | Storage timeout giữa batch | Retry idempotent, không báo completed |
| Partial completion | AS purge xong, analytics lag | Receipt báo pending, không báo xóa toàn diện |
| Legal hold có căn cứ | Chỉ một audit record bị hold | Các record ngoài phạm vi vẫn purge đúng hạn |
| Hold hết hiệu lực | Đến `review_at` hoặc release | Purge dữ liệu đến hạn |
| Late write | Refresh đang chạy lúc deletion barrier commit | Không cấp AT2/RT2 ngoài policy |
| Backup snapshot cũ | Snapshot chứa token đã revoke | Restore gate tái áp revocation/deletion ledger |
| Backup key reuse | Key version bị hủy nhưng còn plaintext copy | Không tuyên bố cryptographic erasure hoàn tất |
| Multi-region | Replica chậm/xóa chưa đồng đều | Reconciliation và SLO theo vùng |
| Backup lifecycle | Snapshot tới hạn | Chứng minh lifecycle expiry/delete theo khả năng storage |
| Scope/audience ở RS | Token active nhưng sai aud/scope | Từ chối, không dùng deletion state thay authorization |
| Data subject request | Yêu cầu đã xác minh | Đúng phạm vi/ngoại lệ và receipt tối thiểu |
| Request không định danh | Email nhập vào không xác minh quyền | Không xóa hoặc công bố metadata của user |
| Processor export | Dữ liệu đã chia sẻ theo contract | Có hành động/biên nhận theo phạm vi hợp đồng |
| Retention policy thay đổi | Policy v5 thay v4 | Có migration/reconciliation, không tự kéo dài vô hạn |
| Operation receipt | Một số store còn pending | Không ghi `complete=true` giả |

### 26.1. Mẫu test “không hồi sinh token” sau restore

```text
setup:
  issue AT1 with exp in the future
  snapshot token store while AT1 is active
  revoke AT1 and commit security epoch/deletion ledger
  purge AT1 active record under approved policy

exercise:
  restore old snapshot in isolated environment
  replay security epoch/deletion ledger
  invalidate caches and reconcile subject deletion

assert:
  introspect(AT1).active == false
  request_to_RS_using_AT1 == DENIED
  subject mappings marked deleted are not exposed
  no issuance from deleted grant/session
```

**Không thử lại bằng bearer token production trên môi trường chia sẻ**. Dùng credential test, storage phục hồi cách ly và bằng chứng xác minh theo thủ tục được phê duyệt.

## 27. SLO và metrics cho việc xóa dữ liệu

Một chính sách xóa phải **đo được việc hoàn thành**, không chỉ đếm số lần tác vụ chạy.

| Chỉ số | Câu hỏi |
|---|---|
| `expired_token_cleanup_lag` | AT hết hạn bao lâu mới được purge theo policy? |
| `eligible_records_backlog` | Bao nhiêu record đã đến hạn nhưng chưa xóa? |
| `deletion_request_to_access_disable` | Yêu cầu hợp lệ tới revoke/disable mất bao lâu? |
| `deletion_request_to_active_purge` | Mất bao lâu xóa khỏi active stores? |
| `deletion_workflow_completion_latency` | Bao lâu đạt trạng thái hoàn tất theo scope? |
| `deletion_partial_failure_rate` | Bao nhiêu store consumer thất bại hoặc pending? |
| `deletion_reconciliation_lag` | Replica/processor chậm bao lâu? |
| `security_hold_due_for_review` | Bao nhiêu hold đã tới hạn xem lại? |
| `backup_snapshot_age_at_retirement` | Backup còn giữ quá policy không? |
| `restore_revoked_token_resurrection_checks` | Restore có làm token revoked active lại không? |
| `rt_replay_detection_after_cleanup` | Cleanup có vô hiệu khả năng phát hiện reuse không? |
| `cache_data_after_deletion` | RS còn dữ liệu token/subject sau deadline không? |
| `privacy_receipt_accuracy` | Receipt có báo sai complete khi còn pending không? |
| `raw_token_in_logs_violations` | Có token/RT/secret bị đưa vào telemetry không? |

### 27.1. SLO phải ghi rõ ranh giới

Ví dụ **SLO nội bộ minh họa**:

> Sau khi yêu cầu xóa đã được xác thực, hệ thống commit revoke/issuance barrier theo mục tiêu vận hành đã phê duyệt; các active stores trong phạm vi yêu cầu được xử lý trước deadline tương ứng. Backup có retention và restore reconciliation riêng được công bố trong policy.

SLO cần bổ sung **giá trị số thực tế** của tổ chức, vùng triển khai, percentile và ngoại lệ hợp lệ; ví dụ ở đây chỉ trình bày **cấu trúc cam kết**, không phải chuẩn OAuth hay cam kết pháp lý.

### 27.2. Metrics cũng có vòng đời

Không ghi `user_email`, raw `sub`, raw bearer token, RT hoặc HMAC fingerprint của từng user vào metric labels khi không có mục đích cần thiết. Metrics cardinality cao còn gây tải cho observability. Nên dùng nhóm `store`, `reason_code`, `policy_version` và tổng số record; khi cần điều tra một request, dùng `operation_id`/audit record có phân quyền.

## 28. Runbook vận hành một đợt retention/deletion

### Trước khi chạy

1. Xác nhận **phiên bản policy**, owner, data inventory và phạm vi store/region.
2. Xác định `exp`, `delete_after`, RT reuse retention, legal/security holds.
3. Kiểm tra AS/RS có tách token validity khỏi physical retention không.
4. Kiểm tra dữ liệu đủ điều kiện purge không chứa active grant/session cần dùng.
5. Chuẩn bị batch limits, index, SLO và rollback theo hướng **không phục hồi token đã revoked**.
6. Cấu hình log an toàn cho deletion worker; không in raw token, RT, profile hoặc secret.

### Khi chạy

1. Commit revoke/issuance barrier cho event cần chặn access.
2. Xóa theo batch/partition, dùng revision/CAS để tránh race với issuance.
3. Xử lý cache/replica/processor và ghi per-store receipt.
4. Retry idempotent, phân loại lỗi storage/hold và theo dõi backlog.
5. Không dừng toàn bộ quy trình khi một store gặp lỗi; nhưng **không tuyên bố hoàn tất** nếu store bắt buộc chưa đạt.
6. Giám sát introspection, RT replay detection và RS authorization; không làm giảm khả năng bảo vệ.

### Sau khi chạy

1. Kiểm tra record đến hạn đã không còn ở các active stores thuộc phạm vi.
2. Kiểm chứng token đã inactive, không có cấp mới từ grant bị xóa.
3. Đối chiếu cache, event consumers, analytics, logs và backup lifecycle.
4. Lập receipt có điều kiện **completed/pending/held/failed**.
5. Kiểm tra backup restore runbook/reconciliation còn đúng sau policy change.
6. Đóng incident/ticket chỉ khi có bằng chứng scope rõ; lên lịch review hold và báo cáo các ngoại lệ.

## 29. Những hiểu lầm thường gặp

**“Token hết hạn thì dữ liệu đã bị xóa.”** Sai. `exp` là hạn sử dụng credential; record/log/backup có thể tồn tại sau đó.

**“Revoke token nghĩa là xóa hết metadata.”** Sai. Revoke thay đổi hiệu lực; tombstone/audit có thể còn theo policy.

**“Đã chạy SQL DELETE thì không còn bản sao.”** Không chắc. Replica, WAL, snapshots, exports và log có vòng đời riêng.

**“Opaque token là dữ liệu ẩn danh vì là chuỗi ngẫu nhiên.”** Không mặc nhiên. AS có thể liên kết fingerprint với subject, client, session và giao dịch.

**“HMAC fingerprint chắc chắn không phải dữ liệu cá nhân.”** Sai nếu vẫn có thể liên kết với một cá nhân qua hệ thống.

**“Muốn tuân thủ privacy phải xóa RT tombstone ngay khi rotate.”** Không nhất thiết; giữ tối thiểu có thời hạn có thể cần để phát hiện replay.

**“Bảo mật cho phép giữ mọi audit mãi mãi.”** Không. Mục đích, căn cứ, hạn và quyền truy cập phải được xác định.

**“Chỉ cần xóa từ AS là RS không còn biết subject.”** Sai. Introspection cache, logs, gateway và downstream có thể còn metadata.

**“Introspection `active:false` chứng minh mọi bản ghi đã bị xóa.”** Sai. Nó là kết quả kiểm tra hiệu lực token, không phải bằng chứng physical erasure.

**“Cache TTL có thể dài hơn `exp` vì AS sẽ revoke sau.”** Sai. Positive cache không được kéo dài hiệu lực token quá `exp`.

**“Hủy HMAC lookup key là xóa mọi dữ liệu token.”** Sai. HMAC không mã hóa record; metadata/log/raw token có thể còn, đồng thời việc hủy key có thể làm AT/RT hợp lệ không tra được.

**“Mã hóa dữ liệu là đủ, không cần xóa.”** Không. Encryption bảo vệ confidentiality; retention, deletion và key destruction là vấn đề vòng đời riêng.

**“User chỉ cần gửi một email bất kỳ là AS phải xóa account đó.”** Không. Yêu cầu phải được xác minh quyền và định danh đúng issuer/tenant/subject.

**“Xóa account nghĩa phải xóa mọi đơn hàng và hồ sơ giao dịch.”** Không tự suy. Domain data có quyền/nghĩa vụ và retention policy riêng.

**“Backup chỉ giữ bản cũ, không cần quan tâm khi có deletion.”** Sai. Restore có thể tái hiện dữ liệu/token đã xóa hoặc revoke.

**“Token đã revoke có thể re-enable sau khi restore để giảm gián đoạn.”** Không an toàn nếu policy yêu cầu revoke không thể đảo ngược; cần cấp token mới sau flow hợp lệ.

**“Đã gửi deletion event thì có thể trả trạng thái complete.”** Sai. Event có thể bị mất/chậm và consumer chưa xử lý.

**“Mọi data deletion request đều có cùng deadline pháp lý trên toàn thế giới.”** Sai. Nghĩa vụ phụ thuộc pháp luật, vai trò, mục đích và ngoại lệ áp dụng; không tự đưa một con số vào bài học như quy chuẩn chung.

**“Legal hold hợp lệ thì không cần xem lại.”** Sai. Cần owner, phạm vi, căn cứ, review deadline và kết thúc hold khi hết điều kiện.

**“Log không có raw token là không có dữ liệu cá nhân.”** Không chắc; subject ID, IP, grant/client references và event correlations có thể vẫn liên kết một cá nhân.

## 30. Checklist thiết kế xóa dữ liệu theo chính sách

1. **Lập data inventory đầy đủ:** AS token store, RT family/grants, account mappings, RS caches, logs, processors, backups.
2. **Phân biệt expiration, revocation, logical deletion và physical erasure** trong schema, API và dashboard.
3. **Phân loại data purpose**: authentication, authorization, replay detection, audit, telemetry, domain data.
4. **Đặt retention deadline từng nhóm** với trigger, mục đích, owner, policy version và cách xóa.
5. **Không dùng các TTL ví dụ làm chuẩn OAuth**; thống nhất thông số thật với threat model và nghĩa vụ áp dụng.
6. **AS kiểm tra `active`, `exp`, revoke/grant/client state**, không suy hiệu lực từ record còn hay không.
7. **Revoke/disable trước khi purge credential đang active** trong yêu cầu chấm dứt quyền.
8. **Hỗ trợ RFC 7009 khi phù hợp**, nhưng không coi revocation endpoint là API xóa user/logs.
9. **Xác minh quyền chủ thể yêu cầu**, phân biệt issuer/tenant/sub và phạm vi grant/session.
10. **RT rotation có consumed tombstone tối thiểu**, không xóa trước replay policy.
11. **Không lưu raw AT/RT trong token store/log/metrics** nếu không thật sự cần; dùng fingerprint/HMAC có quản lý khóa.
12. **Không coi HMAC là ẩn danh**, vẫn áp retention cho identifier liên kết được người dùng.
13. **Introspection trả metadata tối thiểu** và giới hạn caller access; không gửi toàn bộ user profile.
14. **RS cache dương TTL không vượt `exp`** và đáp ứng revocation/privacy policy.
15. **Invalidate cache theo token/grant/subject scope** khi có deletion event phù hợp.
16. **Xây workflow bền vững với operation ID**, per-store status, idempotent retry và revision guard.
17. **Đặt issuance/write barrier** để không tạo AT/RT hoặc subject mapping mới sau deletion commitment.
18. **Xóa theo batch/partition an toàn**, tránh làm nghẽn AS hoặc xóa nhầm record có hold.
19. **Có legal/security hold có căn cứ và review deadline**, không giữ vô thời hạn.
20. **Đưa logs, APM, exports, DLQ và third-party processors** vào retention/deletion plan.
21. **Quản lý backup lifecycle** theo khả năng storage và chính sách đã công bố.
22. **Restore phải reapply deletion/revocation ledger**, kiểm tra token cũ không hồi sinh.
23. **Đánh giá cryptographic erasure đúng phạm vi**, không hứa hủy HMAC lookup key xóa metadata.
24. **Audit tối thiểu nhưng có thể kiểm chứng**, không biến deletion receipt thành data lake mới.
25. **Đo backlog/deletion latency/partial failures**, giới hạn thông tin trong metrics.
26. **Test multi-region/replica lag/event mất/sai thứ tự** và AS/RS cache consistency.
27. **Test RT replay detection sau cleanup**, không hy sinh an ninh do purge sớm.
28. **Test restore/failover và late-write race**, không chỉ test success-path DELETE.
29. **Không báo “đã xóa hoàn toàn” khi còn backup lifecycle, legal hold hoặc consumer pending**; dùng scoped receipts.
30. **Review chính sách định kỳ** khi TTL, grant, yêu cầu pháp lý và kiến trúc AS/RS thay đổi.

## 31. Kết luận

**Xóa dữ liệu theo chính sách** trong hệ thống OAuth 2.0 dùng opaque token là quá trình quản lý **toàn bộ vòng đời dữ liệu**, không phải hành động gọi `DELETE` lúc access token hết hạn. **Expiration** chấm dứt thời gian hợp lệ; **revocation** làm credential inactive trước hạn; **deletion/erasure** giảm hoặc loại bỏ dữ liệu khỏi những nguồn lưu có liên quan theo mục đích, thời hạn và phạm vi đã được định nghĩa.

Thiết kế tốt phải cân bằng **quyền riêng tư với an ninh**: không giữ raw bearer token hoặc thông tin subject không cần thiết; đồng thời đủ trạng thái tối thiểu để phát hiện RT replay, ngăn issuance từ grant đã revoke và chống hồi sinh token sau restore. Với opaque token, AS quản lý trạng thái và RS introspect theo RFC 7662, nhưng **RS cache, logs, backups và processor exports vẫn cần chính sách giữ/xóa riêng**. Việc hoàn tất phải được chứng minh bằng **workflow idempotent, per-store receipts, revision/epoch, restore reconciliation, retention metrics và kiểm thử end-to-end**.

**Tài liệu chuẩn và khung tham chiếu:** RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (Bearer Token Usage); **RFC 7009 (Token Revocation)**; **RFC 7662 (Token Introspection)**; RFC 7638 (JSON Web Key Thumbprint, để hiểu fingerprint khác HMAC lookup); RFC 8705 (mTLS certificate-bound token); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9449 (DPoP); **RFC 9700 (OAuth 2.0 Security Best Current Practice)**. Các nguyên tắc giảm thiểu dữ liệu, giới hạn lưu trữ và quyền yêu cầu xóa cần được đối chiếu với **khung pháp lý, hợp đồng và chính sách bảo vệ dữ liệu đang áp dụng**, không suy ra một TTL/xóa bắt buộc chung từ các RFC OAuth.
