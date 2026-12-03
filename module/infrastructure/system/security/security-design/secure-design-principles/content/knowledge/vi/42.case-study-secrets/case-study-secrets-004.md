# Giới hạn thời gian sử dụng secret

> **Chương:** Case study secrets  
> **Chủ đề:** Giới hạn thời gian sử dụng secret  
> **Ngữ cảnh:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES — vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ; xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá kiến trúc trước triển khai.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt thời hạn sử dụng thật của credential với thời gian cache hoặc lịch rotation.
2. Giải thích issued-at, not-before, expiry, lease, refresh, maximum lifetime và revocation.
3. Chọn thời hạn phù hợp với scope, sensitivity, mức độ lộ, tính sẵn sàng và yêu cầu nghiệp vụ.
4. Thiết kế short-lived credential hoặc cấp quyền đúng lúc cần (just-in-time) cho các workload.
5. Nhận ra giới hạn của static API keys, ký URL, refresh tokens và các khóa mã hóa dài hạn.
6. Kiểm soát cấp phát, gia hạn, xoay khóa, thu hồi, cache và xử lý lỗi fail secure.
7. Kiểm tra credential đã hết hạn hoặc bị thu hồi thực sự bị resource server từ chối.
8. Tổ chức một lộ trình hardening, ma trận kiểm thử, audit và ứng phó sự cố trong hệ thống thực tế.

## 1. Vấn đề: key không có hạn sử dụng

Giả sử nền tảng học tập LearningHub phục vụ nhiều tenant. Một Export Worker tạo báo cáo rồi gọi API bên ngoài để chuyển dữ liệu thành tài liệu. Worker giữ một API key tĩnh được tạo nhiều năm trước. Key được sao chép vào biến môi trường production, staging và một số CI jobs, có quyền xử lý mọi file trong tài khoản dịch vụ và chưa từng bị vô hiệu hóa.

Sau một cuộc security review, nhóm đề xuất giảm SECRET_CACHE_TTL từ một giờ xuống mười phút. Nhưng **nếu vendor vẫn chấp nhận chính key đó sau mười phút**, thay đổi này không làm giảm thời gian có thể sử dụng credential. Nó chỉ thay đổi thời điểm ứng dụng đọc lại secret.

Đó là lỗi thiết kế trọng tâm của bài học: **giới hạn thời gian sử dụng phải được thực thi tại nơi chấp nhận credential**, không phải chỉ ở nơi lưu, nơi log, nơi refresh hoặc nơi cấu hình.

### 1.1. Threat scenario

Kẻ tấn công có được API key thông qua log của worker. Nó có thể gọi API trực tiếp trong nhiều ngày dù container đã restart hoặc secret manager được refresh mỗi mười phút, vì vendor chưa revoke key.

Tình huống này cho thấy ba vấn đề khác nhau:

- Bí mật được phân phối rộng và rò qua telemetry.
- Credential có scope quá lớn.
- Credential không có expiry được verifier thực thi hoặc chưa có quy trình revocation hiệu quả.

Giới hạn thời gian chỉ là một lớp; cần phối hợp với least privilege, giảm phạm vi, phân tách môi trường, kiểm toán và phòng vệ chiều sâu.

## 2. Secret, credential và key: chọn chính sách riêng

**Secret** là thông tin cần giữ bí mật. **Credential** là chứng từ cho phép một hệ thống xác thực hoặc cấp quyền. **Capability** là khả năng thực hiện hành động cụ thể, có thể được biểu diễn bằng handle hoặc token.

| Loại | Ví dụ | Kiểm soát thời gian |
|---|---|---|
| Access token | Token truy cập API. | Expiry/nbf được resource server kiểm tra. |
| Temporary cloud credential | Token/role session của workload. | Expiry do bên cấp và dịch vụ đích thực thi. |
| Dynamic DB credential | User/password cho tác vụ tạm. | Lease, renew và revoke có hiệu lực tại DB. |
| Signed URL | Link đọc một object. | Signature, hạn dùng, object/method scope của storage. |
| Session identifier | Session browser. | Idle/absolute timeout và invalidation nếu hỗ trợ. |
| Refresh token | Chứng từ xin access token mới. | Rotation, lifetime, revoke và reuse policy. |
| Static vendor API key | Khóa tích hợp lâu dài. | Rotation và revoke; expiry có thể không được provider hỗ trợ. |
| Signing key | Key ký token hoặc message. | Key version, rotation và thời gian chấp nhận bản cũ. |
| Data encryption key | Key bảo vệ dữ liệu lưu trữ. | Cryptoperiod, deactivation, retirement và khả năng decrypt dữ liệu cũ. |
| One-time code | OTP/recovery token. | TTL ngắn, giới hạn thử và chống replay. |
| Password người dùng | Bí mật do user biết. | Chính sách riêng, không áp dụng máy móc TTL của token. |

### 2.1. Không đồng nhất token với key mã hóa

Access token có thể hết hạn sau vài phút nhưng signing key dùng để tạo nó có thể sống lâu hơn. Một data encryption key có thể phải duy trì khả năng giải mã những bản ghi và backup cũ sau khi ngừng dùng cho encryption mới. Xóa key mã hóa theo TTL của access token có thể làm mất dữ liệu.

## 3. Tại sao giảm thời hạn có ích?

Một secret bị lộ gây nguy hiểm khi bên không được phép còn có thể sử dụng. Hạn sử dụng được thực thi giúp thu hẹp **cửa sổ có thể lạm dụng bản credential bị đánh cắp**.

~~~text
Secret bị lộ --------- credential không còn được verifier chấp nhận
            |<-- cửa sổ có thể dùng bản secret bị lộ -->|

Token có enforced expiry:
  Cửa sổ bị chặn bởi remaining lifetime, policy về clock skew,
  revocation, cache và connection behavior.

Key không có enforced expiry:
  Cửa sổ tồn tại cho tới khi revoke hoặc kiểm soát khác thực sự chặn.
~~~

Nhưng thời gian không thay thế phạm vi quyền. Một token cho phép tải toàn bộ dữ liệu của mọi tenant trong 60 giây vẫn có thể gây thiệt hại lớn. Cần giảm đồng thời:

- Đối tượng/resource.
- Action/read/write/delete.
- Tenant.
- Audience và service đích.
- Đối tượng giữ quyền (nếu có sender binding).
- Thời hạn.
- Hạn mức sử dụng hoặc rate budget theo cơ chế hỗ trợ.
- Quyền delegation và refresh.

### 3.1. Hết hạn token không thu hồi dữ liệu đã lấy

Khi hết hạn, verifier đúng sẽ không chấp nhận thao tác mới bằng token cũ. Nhưng dữ liệu đã tải, quyền được tạo hoặc giao dịch đã commit vẫn có thể tồn tại. Incident response phải điều tra **hậu quả** và các quyền tiếp nối chứ không chỉ vô hiệu token.

## 4. Các khái niệm thời gian không được nhầm lẫn

| Khái niệm | Ý nghĩa | Lưu ý |
|---|---|---|
| Issued at (iat) | Mốc phát credential. | Không tự tạo hạn sử dụng. |
| Not before (nbf) | Mốc sớm nhất được phép dùng. | Không thay kiểm tra quyền. |
| Expiry (exp) | Mốc verifier không được chấp nhận sau hạn. | Cần validation tại điểm dùng. |
| TTL | Khoảng thời gian theo đối tượng được mô tả. | Cache TTL khác credential TTL. |
| Lease | Grant tạm có thể renew/revoke. | Có thể cần trần tổng lifetime. |
| Refresh | Xin token/credential mới. | Không nên phát nếu quyền gốc đã mất. |
| Rotation | Thay A bằng B. | Chưa chắc A bị vô hiệu. |
| Revocation | Kết thúc quyền chủ động. | Có thể có độ trễ hiệu lực. |
| Retention | Thời gian giữ dữ liệu hoặc audit. | Không phải thời gian credential được dùng. |

Các khái niệm thêm: **idle timeout** (session không hoạt động), **absolute timeout** (trần tuổi session), **grace period** (chấp nhận cũ/mới khi chuyển) và **refresh margin** (đệm xin token mới trước lúc exp).

### 4.1. Một ví dụ minh họa

~~~text
Token issued_at       = 10:00
Token not_before      = 10:00
Token refresh_after   = 10:07
Token expires_at      = 10:10

Application cache TTL = 30 minutes
~~~

Cache có thể giữ token 30 phút, nhưng resource server vẫn phải reject khi đến hạn 10:10 theo hợp đồng. Ngược lại, cache của static key được refresh mỗi 10 phút không làm vendor key mất hiệu lực.

## 5. Ai thực sự thực thi thời hạn?

Một hệ thống cần xác định rõ:

- **Issuer:** thành phần có thẩm quyền tạo credential.
- **Requester/holder:** workload hoặc user yêu cầu/dùng credential.
- **Verifier/resource server:** nơi tiếp nhận yêu cầu và xác minh credential.
- **Policy engine:** nơi đánh giá quyền theo identity, action và resource.
- **Secret manager:** nơi lưu/phân phối credential, có thể cấp dynamic secret tùy khả năng nền tảng.
- **KMS/HSM:** nơi bảo vệ key material hoặc thực hiện thao tác mật mã.
- **Audit:** nơi ghi issuance, use, renewal, revocation và outcome.

Một secret manager có thể giữ bản API key có quyền rộng nhưng không thể tự quyết định vendor có chấp nhận key đó nữa hay không. Nếu vendor chỉ biết một key không hạn, giới hạn TTL ở local cache không có hiệu lực bảo mật tương đương.

### 5.1. Hợp đồng credential tối thiểu

~~~text
issuer          = authorized broker
audience        = conversion-api
subject         = verified worker identity
tenant_id       = T9
resource_id     = report R7
action          = document.convert
issued_at       = issuer-controlled
not_before      = start of allowed usage
expires_at      = bounded expiry
grant_id        = identifier for audit/revocation
renewal_policy  = recheck current authority
revocation      = explicit strategy and propagation target
~~~

Không bắt buộc mọi trường nằm trong token; opaque token có thể trỏ tới metadata phía server. Nhưng **resource server phải thực thi** các giới hạn cần thiết. Chỉ giải mã claims mà không xác minh chữ ký/trạng thái không phải authorization.

## 6. Sơ đồ hệ legacy và điểm lộ

~~~mermaid
flowchart LR
    A["Learning API"] --> Q["Queue"]
    Q --> W["Export Worker"]
    W --> ENV["Static vendor API key"]
    ENV --> V["Document Vendor"]
    CI["CI/CD"] --> ENV
    STG["Staging"] --> ENV
    W --> LOG[("Debug logs")]
    V --> S[("Output file")]
~~~

| Ranh giới | Nguy cơ | Kiểm soát |
|---|---|---|
| CI → Runtime | Secrets được phát rộng. | Workload identity, IAM hẹp, không build-in secret. |
| Staging → Production vendor | Cùng credential xuyên môi trường. | Key và tài khoản riêng. |
| Queue → Worker | Job giả điều khiển service có quyền mạnh. | Committed-job lookup, producer permission, tenant/resource validation. |
| Worker → Vendor | Key không hết hạn và scope rộng. | Dynamic token hoặc tách quyền, revoke, adapter. |
| Worker → Logs | Credential lộ qua headers. | Redaction, structured audit không mang secret. |
| Vendor → Output | Dữ liệu học viên có thể bị xuất. | Data minimization, controlled storage và retention. |

## 7. Kiến trúc mục tiêu: lấy token ngay trước lúc dùng

~~~mermaid
sequenceDiagram
    participant A as Learning API
    participant Q as Queue
    participant W as Export Worker
    participant ID as Workload Identity
    participant B as Token Broker
    participant V as Vendor
    A->>Q: Enqueue committed job reference
    Q->>W: Deliver job ID
    W->>W: Verify job, tenant, resource, permission
    W->>ID: Authenticate workload
    ID-->>W: Verified workload assertion
    W->>B: Request scoped token for operation
    B->>B: Authorize scope, expiry and requester
    B-->>W: Short-lived credential
    W->>V: Request with credential
    V->>V: Validate issuer, audience, scope and expiry
    V-->>W: Authorized result
~~~

Điều kiện:

1. API không đưa raw vendor token vào queue.
2. Worker không tin authorized=true trong message như bằng chứng đủ.
3. Token Broker biết requester có quyền mint loại credential nào.
4. Token chỉ cho operation/resource/tenant cần thiết.
5. Token được phát gần lần sử dụng và hết hạn ở verifier.
6. Refresh/reissue phụ thuộc quyền hiện hành.
7. Không có credential admin tĩnh làm fallback khi broker lỗi.

### 7.1. Nếu vendor chỉ nhận static key

Có thể sử dụng **mediating adapter** giữ key ở một vùng hạn chế và kiểm tra từng operation bằng workload identity, resource policy và audit. Tuy nhiên, nếu key gốc lộ và vendor vẫn cho gọi trực tiếp, adapter **không chặn được** việc sử dụng ngoài adapter. Cần thu hồi ở vendor, tách credentials, giới hạn quyền hoặc cân nhắc nhà cung cấp khác.

## 8. Chọn TTL theo threat model

Không có giá trị TTL chuẩn cho mọi hệ thống. Cần cân nhắc:

1. Quyền có thể làm gì và ảnh hưởng tới bao nhiêu dữ liệu.
2. Khả năng token bị lộ tại browser, plugin, worker, log hoặc queue.
3. Các thao tác có thể thực hiện nhanh đến đâu nếu token bị đánh cắp.
4. Thời lượng một lần gọi và số dependency hops.
5. Issuer/secret manager có đủ availability và capacity cho refresh không.
6. Revocation nhanh đến đâu và cache quyền có stale bao lâu.
7. Clock skew và connection behavior.
8. Sự khác biệt giữa token dùng một lần, session, long-running job và key dữ liệu.

| Tác vụ | Định hướng |
|---|---|
| Tải một file export | Scoped read grant với TTL ngắn theo độ nhạy. |
| Service-to-service API | Workload token có audience/action rõ và expiry. |
| Batch job nhiều giờ | Cấp token theo chặng, không cần sống bằng cả job. |
| Quyền quản trị tạm | JIT/approval, giới hạn resource, action và thời gian. |
| Database | Dynamic credentials/lease, connection handling. |
| Vendor static key | Scope hẹp, rotation/revocation và bảo vệ phân phối. |
| Encryption keys | Cryptoperiod, retirement và backup/recovery riêng. |

**Đừng đặt TTL quá ngắn đến mức hệ thống thường xuyên lỗi rồi buộc đội vận hành tắt kiểm tra expiry**. Thiết kế phải vận hành được mà không hạ chuẩn bảo mật.

## 9. Lease, renewal và trần lifetime

Một lease là một quyền tạm, có thể gia hạn nếu policy cho phép. Nhưng lease ngắn không còn ý nghĩa giới hạn dài hạn nếu requester gia hạn vô hạn mà không bị xét quyền lại.

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> DENIED: unauthorized
    REQUESTED --> ISSUED: authorized
    ISSUED --> ACTIVE: not_before reached
    ACTIVE --> RENEWING: request renewal
    RENEWING --> ACTIVE: policy permits
    RENEWING --> EXPIRED: denied or timeout
    ACTIVE --> EXPIRED: expires_at reached
    ACTIVE --> REVOKED: emergency action
    EXPIRED --> [*]
    REVOKED --> [*]
    DENIED --> [*]
~~~

Những chính sách phải rõ:

- Max thời hạn một lease.
- Có hard maximum lifetime cho chain khi cần không.
- Renewal có recheck principal, resource, tenant và scope không.
- Có cho delegation sang secret mới không, có thể tăng quyền không.
- Parent grant bị revoke thì các child grants chịu tác động ra sao.
- Lease hết hạn ảnh hưởng connection đang mở thế nào.

## 10. Rotation không đồng nghĩa thu hồi

Khi phát key B và chuyển consumer từ A sang B, A có thể vẫn được verifier chấp nhận nếu không được disable/revoke.

~~~mermaid
sequenceDiagram
    participant O as Owner
    participant I as Issuer or Vendor
    participant M as Secret Manager
    participant W as Workload
    O->>I: Create B with limited permissions
    I-->>O: B metadata
    O->>M: Store B under controlled IAM
    M-->>W: Distribute B
    W->>I: Test B usage
    I-->>W: Scoped success
    O->>O: Verify all consumers migrated
    O->>I: Revoke A after approved cutoff
    O->>I: Confirm A now rejected
    O->>O: Audit and close change
~~~

Một kế hoạch rotation cần có:

- Owner và thời gian chuyển.
- Inventory mọi consumer, cron job, replica, CI/CD.
- Test key mới trước khi revoke cũ.
- Cửa sổ dual-key nếu thực sự cần, có giới hạn.
- Old-key negative test sau cutoff.
- Rollback không làm sống lại credential đã bị compromise.
- Phương án xử lý connection/worker còn đang dùng A.

**Rotation hoàn thành** không chỉ là secret manager đánh dấu version B là latest; cần chứng minh A đã hết quyền theo mục tiêu.

## 11. Revocation là một đường khẩn cấp riêng

Khi phát hiện lộ secret, không nên đợi expiry nếu hậu quả có thể lớn.

| Loại | Có thể revoke bằng | Giới hạn cần ghi |
|---|---|---|
| Opaque token | State lookup: mark revoked. | Cache/replica/propagation. |
| Signed token offline | Denylist, introspection, key rotation hoặc đợi expiry. | Không tự có revoke riêng tức thì. |
| Static vendor key | Disable/delete tại vendor. | Provider quyết định độ trễ. |
| Dynamic DB credential | Disable/drop role/user. | Connection đang mở có thể cần xử lý thêm. |
| Signed URL | Provider policy, object/credential state hoặc expiry. | Không phải provider nào hỗ trợ revoke từng URL. |
| Session | Server-side invalidate/refresh chain. | Stateless session và caches có thể trễ. |
| Encryption key | Disable/retire theo vòng đời key. | Có thể khiến ciphertext cũ không đọc được. |

### 11.1. Playbook khi secret bị lộ

1. Xác định secret, phạm vi, issuer, môi trường và thời điểm nghi ngờ.
2. Chặn đường lộ, bảo vệ logs và giới hạn truy cập.
3. Revoke ở verifier/provider, không chỉ xóa local copy.
4. Phát bản mới scope nhỏ và chuyển workload có kiểm soát.
5. Thử bản cũ tại resource server, xác nhận từ chối.
6. Đối soát usage, dữ liệu và side effects.
7. Loại secrets khỏi CI, log, artifacts, backup theo quy trình và policy.
8. Ghi timeline, owner, residual risk và cải thiện phòng ngừa.

## 12. Clock skew và validation ở biên

Nếu issuer và verifier có đồng hồ khác nhau, một token gần expiry có thể bị từ chối sai hoặc được chấp nhận lâu hơn dự định. Cần:

- Sử dụng nguồn thời gian tin cậy.
- Kiểm tra nbf, exp, iat và giới hạn tổng lifetime khi hợp đồng yêu cầu.
- Leeway nhỏ, có chính sách và giám sát.
- Không cho caller tự chọn expiry vượt hạn.
- Không mở leeway hàng giờ để chữa lỗi đồng bộ đồng hồ.
- Test tại nhiều verifier nếu kiến trúc có nhiều region.

Bộ test nên gồm token chưa đến nbf, đang hợp lệ, tại exp, vượt leeway, wrong audience, wrong issuer và giả mạo claims.

## 13. Refresh và nguy cơ quá tải issuer

Hàng trăm worker có thể xin token đồng thời khiến issuer quá tải. Cần:

- Chủ động refresh trước expiry theo margin phù hợp.
- Jitter để phân tán thời gian.
- Single-flight trong một process khi nhiều thread dùng cùng scope.
- Exponential backoff và giới hạn số lần thử.
- Không retry 403/permission denied để tìm cách được cho phép.
- Không ghi token vào error telemetry khi refresh lỗi.
- Không dùng expired credential khi issuer outage.
- Giới hạn issuances theo workload và mục đích.

**Refresh phải reauthorize.** Nếu user/workload đã mất quyền, issuer không nên tiếp tục phát token chỉ vì token cũ từng hợp lệ.

## 14. Pseudocode: cấp quyền cho job đã commit

~~~python
# Pseudocode minh họa hợp đồng, không phải security library hoàn chỉnh.
def acquire_token(job_id, job_store, broker, workload_identity):
    job = job_store.get_committed(job_id)
    if job is None or job.state not in {"QUEUED", "RUNNING"}:
        raise Forbidden()

    principal = workload_identity.verify()
    require_permission(
        principal,
        action="credential.issue",
        purpose="document.convert",
    )
    require_operation_scope(
        principal,
        job.tenant_id,
        job.resource_id,
        job.operation_id,
    )

    grant = broker.issue(
        caller=principal,
        audience="document-vendor",
        tenant_id=job.tenant_id,
        resource_id=job.resource_id,
        action="convert",
        max_lifetime_seconds=600,
    )
    validate_grant_metadata(
        grant,
        expected_audience="document-vendor",
        expected_resource=job.resource_id,
        max_lifetime_seconds=600,
    )
    return grant
~~~

Consumer kiểm tra grant metadata là lớp phòng vệ bổ sung. **Broker phải tự ra quyết định quyền và resource server phải thực thi token validation.** Không tin tenant/resource tự khai từ queue.

## 15. Pseudocode refresh có fail secure

~~~python
# Pseudocode: đã lược bớt chi tiết clock, concurrency và revoke.
def token_for_call(cache, broker, operation, clock):
    cached = cache.peek(operation.scope_key)
    if cached and cached.valid_now(clock):
        if not cached.needs_refresh(clock):
            return cached

    with cache.single_flight(operation.scope_key):
        cached = cache.peek(operation.scope_key)
        if cached and cached.valid_now(clock):
            if not cached.needs_refresh(clock):
                return cached

        try:
            fresh = broker.issue_for_authorized_operation(operation)
            require_scope_lifetime(fresh, operation, clock)
            cache.store(fresh)
            return fresh
        except BrokerUnavailable:
            # Chỉ dùng credential cũ nếu còn hợp lệ và policy cho phép.
            if cached and cached.valid_now(clock):
                return cached
            raise RetryLaterWithoutPrivilegeEscalation()
~~~

Không có fallback sang admin key, không tự nới expiry, không hồi sinh revoked credential. Nếu quyền bị revoke, hàm valid_now cần xét trạng thái theo kiến trúc thực tế, không chỉ so timestamp.

## 16. Secret hết hạn giữa request hoặc connection

Một request bắt đầu trước expiry nhưng có thể commit sau expiry. Một kết nối database được xác thực trước lúc lease hết hạn có thể vẫn tiếp tục hoạt động tùy cơ chế DB.

Cần xác định rõ:

- Verifier kiểm tra credential lúc bắt đầu hay tại nhiều điểm?
- Stream đã mở có bị ngắt khi token hết hạn không?
- Worker cần reauthorize ở mốc commit nào?
- Khi role bị revoke giữa operation, tác vụ có dừng hay hoàn tất?
- Connection pooling có giữ quyền cũ ngoài mục tiêu không?
- Nếu request đã commit nhưng response thất lạc, retry được thực hiện ra sao?

Các hành vi này là **quyết định nghiệp vụ và bảo mật** cần test thực; không thể suy ra từ exp đơn thuần.

## 17. Batch jobs: không truyền bearer token qua queue

LearningHub có job export xếp hàng tới 45 phút, trong khi token vendor chỉ có thời hạn 10 phút. Cách thiết kế sai thường là:

~~~text
Learning API:
  Verify user; mint vendor token.
  Publish queue message containing raw vendor token.

Queue:
  Job waits 45 minutes; raw token retained in queue and DLQ.

Worker:
  Receives expired token; retries using shared admin key.
~~~

Các lỗi:

1. Token bị cấp quá sớm, có thể hết hạn trước lần sử dụng.
2. Queue, DLQ và logs trở thành nơi lưu bearer secret.
3. Worker tin payload mà không kiểm chứng authority hiện hành.
4. Fallback admin key phá nguyên tắc least privilege và fail secure.
5. Việc phát token không gắn với job đã commit, gây rủi ro dùng sai resource.

### 17.1. Luồng thiết kế tốt hơn

~~~text
API:
  Authenticate principal.
  Resolve resource in verified tenant.
  Authorize report.export.
  Commit job + outbox event; no raw credential in queue.

Worker:
  Verify producer/event provenance and committed job.
  Recheck execution policy or scoped delegation.
  Request short-lived token near the actual vendor API call.
  Use idempotent operation and record outcome.
  Do not fallback to static administrator credential.

Download:
  After completion, reauthorize user.
  Issue separate short-lived scoped download capability.
~~~

Job ID không tự tạo quyền truy cập. Endpoint xem job hoặc tải kết quả vẫn phải kiểm tra user/tenant/resource hoặc một capability được thiết kế và xác minh phù hợp.

### 17.2. Tests cho queue

- Job được xử lý sau thời điểm một token cũ hết hạn.
- Event đến hai lần và worker không tạo side effect sai.
- Issuer timeout sau khi job đã accepted.
- User bị thu hồi quyền lúc job còn chờ.
- Worker bị restart giữa refresh.
- Vendor đã xử lý request nhưng phản hồi thất lạc.
- Queue payload của tenant T9 cố điều khiển job T12.
- Dead-letter queue không ghi raw access token.

## 18. Dynamic database credentials và connection pooling

Một secret manager có thể cấp DB username/password tạm thời, gắn lease và thực thi revoke theo khả năng database. Điều này giảm việc ứng dụng giữ password admin dài hạn. Tuy nhiên các kết nối đã mở trước khi hết hạn có thể được xử lý khác nhau bởi từng database.

| Kiểm soát | Câu hỏi thực tế |
|---|---|
| Quyền DB | User tạm chỉ được SELECT các bảng cần thiết hay có wildcard? |
| Thời hạn | Khi lease hết hạn, DB có từ chối login mới bằng password đó? |
| Connection | Session đã đăng nhập còn dùng được không? Có cần drain/terminate? |
| Transaction | Job đang giao dịch khi revoke có bị rollback hoặc được hoàn tất? |
| Pooling | Một connection có rò tenant context sang request tiếp theo không? |
| Failover | Replica/backup có khôi phục credential đã revoke không? |
| Audit | Có đối soát lease issuance, renewal, revoke và DB access không? |

**Không khẳng định lease 10 phút chắc chắn chấm dứt mọi truy cập ở phút thứ 10** nếu chưa kiểm thử semantics session/connection thực tế.

## 19. Signed URL: thời gian truy cập khác thời gian tồn tại dữ liệu

Signed URL thường là một bearer capability cấp quyền trên một object. Chúng có thể được dùng để tải báo cáo mà không giao storage admin credential cho browser.

### 19.1. Phạm vi cần giới hạn

- Object hoặc resource cụ thể.
- HTTP action cần thiết, thường read.
- Tenant và resource binding.
- TTL ngắn tương ứng sensitivity.
- Audience/recipient binding khi nền tảng hỗ trợ.
- Object version hoặc content digest nếu cần tránh thay nội dung sau phát link.
- Rate/quota và expiration policy.
- Revocation strategy có thể thực hiện được.
- Không lộ URL qua log, browser analytics hoặc referrer.

### 19.2. Không hứa mọi URL có thể thu hồi ngay

Một số cơ chế signed URL không có trạng thái riêng cho từng link; muốn thu hồi trước hạn có thể cần thay policy, rotate signing credential, đổi object hoặc dùng broker-mediated redemption. Khả năng chính xác phụ thuộc provider. Mọi thiết kế phải ghi **thời gian thu hồi thực tế và rủi ro bản sao đã tải**.

Hết hạn URL chỉ ngăn truy cập mới bằng URL đó; không xóa bytes đã có trong thiết bị người nhận.

## 20. Encryption key và cryptoperiod

Không được áp cùng TTL của access token cho encryption keys. Một key dùng mã hóa báo cáo có thể phải tồn tại để giải mã bản ghi và backup cũ.

Cần phân biệt:

1. **Activation:** thời điểm được phép encrypt dữ liệu mới.
2. **Cryptoperiod:** khoảng được sử dụng cho mục đích mật mã cụ thể.
3. **Deactivation:** dừng dùng key cho operations mới theo policy.
4. **Decrypt/verify period:** vẫn cần dùng key cũ cho ciphertext/signature trước đây.
5. **Rewrap/re-encrypt:** chuyển dữ liệu sang phiên bản key khác có kiểm chứng.
6. **Retirement/destruction:** chỉ khi không còn dữ liệu, backup hoặc nghĩa vụ cần key đó.

Ví dụ: K1 bị ngừng dùng để mã hóa mới, K2 được kích hoạt. Nếu xóa K1 ngay trong khi backup vẫn chứa dữ liệu được mã hóa dưới K1, hệ thống có thể mất khả năng restore. Rotation key và token expiry là **hai vòng đời khác nhau**.

### 20.1. KMS outage

Khi KMS unavailable, không được lưu report plaintext hoặc thay key thật bằng key hard-code để đạt uptime. Có thể hoãn job/deny theo chính sách, giữ operation state rõ và retry khi key service phục hồi.

## 21. Refresh tokens và quyền gia hạn

Một access token thời hạn 10 phút có thể được làm mới nhờ refresh token hoặc workload credential. Nếu refresh credential tồn tại vô hạn, bị lộ và không bị thu hồi, kẻ tấn công có thể tạo nhiều access token mới.

Review cần xác định:

- Refresh credential nằm ở đâu, có scope gì?
- Có absolute lifetime hoặc giới hạn inactivity không?
- Có cơ chế rotation/reuse detection khi phù hợp?
- Mỗi lần refresh có xét lại quyền user/workload không?
- Khi user rời tenant hoặc role giảm, token mới có giảm quyền không?
- Có ràng buộc thiết bị/holder/session hoặc audience cần thiết không?
- Khi phát hiện compromise, có revoke toàn bộ chain và child grants không?

**Quyền xin token mới cũng là một quyền phải được quản lý**, không thể dùng access-token TTL ngắn để bỏ qua rủi ro đó.

## 22. Secret trong CI/CD và môi trường staging

Không ít secret bị rò từ pipeline thay vì production API.

### 22.1. Kiểm soát cần có

- Build job không tự có runtime production secrets.
- Tách identities và credentials giữa staging/production.
- Với hạ tầng hỗ trợ, dùng workload federation hoặc credential ngắn hạn.
- Cấp quyền theo pipeline job và target environment.
- Không phát production secret cho pull request từ nguồn không tin cậy.
- Không đưa secret trong build arguments, Docker layers hoặc artifacts.
- Redact logs, error reports và test fixtures.
- Có owner và runbook revoke/rotate khi CI/CD bị compromise.
- Test secret cũ bị verifier từ chối sau khi phát hiện lộ.

### 22.2. Xóa secret khỏi Git chưa đủ

Sau khi một static key bị commit, nó có thể tồn tại trong clones, caches, forks, CI logs và lịch sử. Phải revoke tại provider, phân phối key mới an toàn và điều tra hành vi sử dụng trong thời gian lộ.

## 23. Lộ trình hardening cho vendor legacy

Khi vendor không hỗ trợ dynamic credentials, vẫn có thể cải thiện hệ thống từng bước:

~~~mermaid
flowchart LR
    A["Inventory static secrets"] --> B["Contain and assess leaked keys"]
    B --> C["Reduce scope and separate environments"]
    C --> D["Control secret storage and distribution"]
    D --> E["Rotate and revoke old credentials"]
    E --> F["Use broker/workload identity if supported"]
    F --> G["Enforced short-lived credential"]
    G --> H["Continuous verification"]
~~~

### 23.1. Giai đoạn đầu: giảm blast radius

- Liệt kê nơi sử dụng key và mọi consumer.
- Xóa key khỏi logs, source, image và CI khi không cần.
- Tách môi trường và resource scope.
- Hạn chế IAM của các process có quyền đọc key.
- Giới hạn egress và rate budget của adapter.
- Đặt owner, ngày review, tiêu chí revoke và kế hoạch incident.

### 23.2. Giai đoạn chuyển đổi

- Xác minh vendor có hỗ trợ OAuth, token exchange, expiration, per-key scope hoặc key management API.
- Nếu có, chuyển workloads dần sang token ngắn hạn với negative tests.
- Nếu không, tạo adapter hạn chế việc dùng key, nhưng ghi rõ rủi ro direct vendor use của key bị lộ.
- Chuyển consumer theo cohort, quan sát usage của old key.
- Revoke old key tại provider; test old key bị từ chối.
- Tắt đường legacy và thu hồi IAM dư thừa.

Không được gắn nhãn **“short-lived enforced”** cho static key chỉ vì cache được refresh thường xuyên.

## 24. Fail secure khi issuer hoặc secret manager lỗi

| Fault | Hành vi đúng | Anti-pattern |
|---|---|---|
| Issuer timeout, token còn hợp lệ | Có thể dùng token còn hạn theo policy; retry có budget. | Retry vô hạn hoặc log token. |
| Issuer timeout, token expired | Hoãn/deny và phát token lại khi phục hồi. | Bỏ kiểm tra expiry. |
| Policy unavailable | Không mint grant nếu chưa xác minh quyền. | Mặc định allow. |
| Secret manager unavailable | Sử dụng cơ chế dự phòng được thiết kế, không cấp quyền rộng. | Static admin key trong source. |
| KMS unavailable | Hoãn thao tác mật mã nhạy cảm. | Ghi plaintext. |
| Rotation giữa nhiều phiên bản | Xác minh old/new key theo chuyển đổi có hạn. | Tin issuer/kid bất kỳ. |
| Revoke propagation chậm | Alert, containment và đo thời gian hiệu lực. | Tuyên bố đã revoke tức thời không kiểm chứng. |
| Clock skew bất thường | Sửa đồng hồ và theo dõi. | Mở leeway quá lớn. |
| Worker refresh thất bại | Giữ job trạng thái rõ, retry/defer an toàn. | Bật root credential. |
| Audit sink lỗi | Buffer bền hoặc ngăn thao tác bắt buộc theo policy. | Commit mà không có bằng chứng cần thiết. |

### 24.1. Khi hoạt động suy giảm

Có thể cho các tác vụ **không cần secret nhạy cảm** tiếp tục nếu business contract cho phép. Không biến mất issuer thành lý do bỏ authorization của export, mở bucket public hay sử dụng plaintext key.

## 25. Kiểm thử xác minh expiry tại điểm sử dụng

Pseudocode minh họa kiểm thử với synthetic credentials, trong môi trường được phép.

~~~python
def test_expired_token_is_rejected(issuer, verifier, test_clock):
    worker = synthetic_verified_workload()
    report = synthetic_report(tenant="T9")

    test_clock.set("2026-11-07T10:00:00Z")
    token = issuer.issue(
        principal=worker,
        resource=report,
        audience="conversion-service",
        action="convert",
        lifetime_seconds=120,
    )

    assert verifier.convert(report, token).allowed

    test_clock.set("2026-11-07T10:03:00Z")
    denied = verifier.convert(report, token)

    assert not denied.allowed
    assert verifier.no_unauthorized_side_effect(report)
~~~

Để test đáng tin:

- Fake clock phải thực sự ảnh hưởng tới verifier, không chỉ client.
- Nếu vendor là dịch vụ bên ngoài, dùng test credential và thời gian thật được kiểm soát.
- Kiểm tra side effects của vendor/storage/DB, không chỉ response code.
- Đối chiếu issuer, audience, scope, expiry và key version.
- Nếu test fault injection không thực sự kích hoạt lỗi, kết quả là inconclusive, không phải pass.

## 26. Ma trận kiểm thử toàn vòng đời

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| T01 | Token trước nbf. | Reject. |
| T02 | Token còn hạn và đúng scope. | Chỉ action/resource được cấp. |
| T03 | Token đã exp vượt leeway. | Reject. |
| T04 | exp trước iat hoặc vượt max lifetime. | Reject theo contract. |
| T05 | Issuer sai. | Reject. |
| T06 | Audience sai. | Reject. |
| T07 | Token bị sửa action/resource. | Reject. |
| T08 | Token tenant T9 dùng với T12. | Reject. |
| T09 | Grant bị revoke trước expiry. | Reject theo SLA đã định. |
| T10 | Refresh credential nguồn đã revoked. | Không mint token mới trái quyền. |
| T11 | User/workload mất quyền trước renewal. | Broker từ chối hoặc thu hẹp. |
| T12 | Job đến sau khi token cũ hết hạn. | Worker lấy token mới hợp lệ. |
| T13 | Issuer outage khi token còn hạn. | Theo fallback được phê duyệt, không mở quyền. |
| T14 | Issuer outage khi token expired. | Không dùng token cũ. |
| T15 | Old vendor key sau rotation cutoff. | Vendor từ chối. |
| T16 | Clock skew có kiểm soát. | Đúng leeway/nbf/exp. |
| T17 | 100 worker refresh đồng thời. | Không gây retry storm mất kiểm soát. |
| T18 | Dynamic DB lease hết hạn. | Login mới từ chối credential cũ. |
| T19 | DB session đã mở khi revoke. | Hành vi theo connection policy. |
| T20 | Signed URL hết hạn. | Không truy cập mới ngoài policy. |
| T21 | Signed URL bị gửi cho người khác. | Hành vi theo bearer/holder design. |
| T22 | Secret lộ trong debug log giả. | Redaction/alert và incident flow. |
| T23 | Queue chứa token. | Schema/test scanner chặn hoặc phát hiện. |
| T24 | Rollback app sau revoke. | Không hồi sinh old key. |
| T25 | Queue event đến trùng sau token refresh. | Không nhân side effects sai. |
| T26 | Vendor đã xử lý rồi response mất. | Status lookup/idempotent retry. |
| T27 | KMS outage. | Không plaintext fallback. |
| T28 | Secret manager trả key version cũ. | Không sử dụng trái version/expiry policy. |
| T29 | Staging cố dùng key production. | Cấm hoặc phát hiện theo isolation policy. |
| T30 | Emergency revoke. | Đo độ trễ đến effective denial. |

**Điểm quan trọng:** Old-key rejection cần được đo tại provider/resource server. Test chỉ xác nhận ứng dụng không còn cấu hình old key không đủ chứng minh key đó không sử dụng được nữa.

## 27. Observability và audit không làm lộ secret

### 27.1. Sự kiện quan trọng

| Sự kiện | Thông tin an toàn |
|---|---|
| credential.requested | Requester, purpose, scope requested. |
| credential.issued | Non-secret grant ID, issuer, scope, expires_at. |
| credential.renewed | Parent/new grant IDs, result, expiry. |
| credential.denied | Principal, action, reason code. |
| credential.rotated | Key version cũ/mới, rollout stage. |
| credential.revoked | Actor, grant ID, reason, cutoff, result. |
| credential.rejected | Expired/revoked/wrong-scope/wrong-issuer. |
| leakage.detected | Nguồn phát hiện và ticket, không có secret plaintext. |

Không lưu raw token, password, signed URL hay private key trong logs, traces, metrics, ticket hoặc audit. Dùng grant ID không mang quyền để liên kết.

### 27.2. Chỉ số

- Số static secrets vượt vòng đời review.
- Tỷ lệ credential có scope wildcard/admin.
- Issuer latency, error rate và capacity.
- Refresh failure rate và refresh retry storm signals.
- Số requests bị từ chối do expiry/revoke.
- Độ trễ từ revoke decision tới effective denial.
- Mức dùng old key trong cửa sổ rotation.
- Tỷ lệ negative tests theo loại credential.
- Số lần phát hiện secret trong repo/log/artifacts.
- Khoảng trống audit và nguồn telemetry bị mất.

Không gắn token value hoặc dữ liệu cá nhân vào metric labels.

## 28. Runbook khi token đồng loạt hết hạn

Triệu chứng: 401/403 do expired tăng đột biến, queue backlog tăng, issuer trả timeout, nhiều worker đồng loạt refresh.

1. Xác định service, issuer, verifier và thời điểm bắt đầu.
2. Đối chiếu expiry, token version, clock và signing trust.
3. Phân biệt bình thường hết hạn với revoke do compromise.
4. Điều chỉnh concurrency, retry/backoff để không làm issuer quá tải.
5. Khôi phục đường cấp token hợp lệ, kiểm tra workload identity.
6. Không tắt exp/signature checking; không bật admin fallback.
7. Đối soát các jobs đã accepted và trạng thái outcome không chắc chắn.
8. Kiểm tra những credentials cũ bị revoke không tự trở lại.
9. Thực hiện negative tests expiry/revoke sau phục hồi.
10. Ghi timeline, nguyên nhân, tác động và giải pháp ngăn lặp.

Cần diễn tập với synthetic workload trong phạm vi được phê duyệt, không tự tạo gián đoạn khách hàng khi thử lỗi.

## 29. ADR mẫu: giới hạn thời gian sử dụng vendor credential

~~~text
ADR ID: CASE-SECRETS-004
Title: Time-bounded credential for document conversion
Status: Proposed / Accepted / Superseded

Context:
  One vendor key is long-lived and shared across environments.
  Queue jobs may wait longer than a desired token lifetime.

Security invariants:
  No raw bearer token in queue, logs or artifacts.
  No broad vendor privilege in ordinary worker.
  Token bound to audience, action, tenant and resource.
  Expired token rejected by vendor verifier.
  Revoked key rejected after effective cutoff.
  Issuer outage must not trigger admin fallback.

Decision:
  API stores committed job reference without secret.
  Worker validates job and current execution authority.
  Worker authenticates to token broker via workload identity.
  Broker issues scoped short-lived token close to use.
  Vendor validates issuer, audience, scope and expiry.
  Rotation and revocation managed separately.

Alternative:
  If vendor only supports static key:
  use environment-scoped keys, restricted adapter,
  controlled secret storage, rotation and provider revoke.
  State that true short-lived vendor credential is unavailable.

Rollout:
  Inventory -> containment -> canary -> new credential
  -> old-key cutoff -> negative tests -> remove legacy route.

Recovery:
  No reactivation of compromised key, no fail-open.
  Deferred jobs can be retried under renewed authority.

Evidence:
  Resource-server expiry test, old-key rejection,
  worker tenant-scope negative tests, issuer outage,
  telemetry redaction and audit completeness.

Residual risks:
  Already downloaded data cannot be recalled.
  Provider revocation may have nonzero latency.

Owners:
  Security, Export Team, Platform, Vendor Integration.
~~~

## 30. Checklist review

- [ ] Đã xác định owner và hệ thống cấp/kiểm tra mỗi secret.
- [ ] Đã phân biệt TTL cache, expiry token, lease và rotation.
- [ ] Resource server thực thi not-before, expiry và scope.
- [ ] Token không có lifetime vượt chính sách.
- [ ] Renewal có recheck quyền hiện hành và hard maximum nếu cần.
- [ ] Workload identity thay static shared key khi công nghệ hỗ trợ.
- [ ] Không đưa bearer token vào queue, DLQ, logs và CI artifacts.
- [ ] Tách staging/production credentials và quyền đọc secret.
- [ ] Có thời hạn, scope, audience, tenant và resource phù hợp.
- [ ] Có rate limits/quotas cho các token quyền mạnh.
- [ ] Có refresh margin, jitter, single-flight và retry budget.
- [ ] Issuer/KMS outage không fail open.
- [ ] Có kế hoạch token/key rotation và cửa sổ chuyển đổi có hạn.
- [ ] Old key thật sự bị verifier từ chối sau cutoff.
- [ ] Có playbook revoke khẩn cấp và đo propagation.
- [ ] DB connection behavior sau lease hết hạn được xác minh.
- [ ] Signed URL có lifetime và mô hình revoke thực tế.
- [ ] Encryption keys có cryptoperiod/recovery lifecycle riêng.
- [ ] Có negative tests trước/sau expiry, wrong audience và revoke.
- [ ] Có test job trễ, duplicate, retry và role revoked.
- [ ] Không khôi phục compromised key khi rollback.
- [ ] Có audit/metrics mà không chứa raw secret.
- [ ] Có evidence và owner cho residual provider limitations.

## 31. Bài tập thực hành

**Bối cảnh:** Export Worker gọi API A hỗ trợ token 10 phút và vendor B chỉ hỗ trợ static API key. Job chờ 45 phút, thời gian chạy 10 phút. User có thể bị hạ quyền trong lúc job chờ.

~~~text
A_ACCESS_TOKEN_TTL = 10 minutes
B_API_KEY_CACHE_TTL = 10 minutes
B_PROVIDER_EXPIRY = none
QUEUE_PAYLOAD = {job_id, tenant_id, user_access_token}
WORKER_FALLBACK = shared_admin_key
LOGGING = full_request_headers
~~~

Hãy trả lời:

1. Trường nào thể hiện expiry được provider thực thi? Trường nào chỉ là cache?
2. Vì sao đưa user token vào queue là rủi ro?
3. Thiết kế lại cách worker xin A token gần lúc gọi API.
4. Nếu user bị thu hồi quyền, worker cần xử lý theo contract nào?
5. Nếu issuer A lỗi, có được dùng shared_admin_key không?
6. Với vendor B, làm sao giảm scope và tách môi trường?
7. Xóa key B khỏi logs có đủ xử lý khi key đã lộ không?
8. Làm sao kiểm chứng B key cũ bị vendor reject sau rotation?
9. Kết nối DB mở trước lúc lease hết hạn cần được kiểm tra ra sao?
10. Signed URL hết hạn có xóa file recipient đã tải không?
11. Hãy nêu tám negative tests quan trọng nhất.
12. Cần metric nào đo thực tế độ trễ revoke?
13. Viết ADR ngắn ghi trade-offs và residual risks.
14. Giải thích khác nhau giữa key encryption retirement và token expiry.

### 31.1. Gợi ý lời giải

- B key cache TTL không làm vendor B key chết sau 10 phút.
- API lưu job reference, worker lấy token A ngắn hạn ngay trước sử dụng.
- Token broker phải xác minh workload identity và resource/tenant/action.
- Khi A issuer unavailable, defer/deny; không mở quyền bằng admin fallback.
- Key B phải revoke ở provider và có old-key rejection test.
- Queue/telemetry không giữ raw secrets.
- Signed URL expiry chỉ ngăn truy cập mới, không thu hồi dữ liệu đã tải.
- Key mã hóa còn gắn với backup/ciphertext nên có vòng đời khác.

## 32. Anti-patterns cần nhớ

**“Secret manager khiến mọi key hết hạn.”** Không đúng nếu verifier/vendor không thực thi expiry.

**“Refresh mỗi mười phút tức là short-lived credential.”** Không đúng nếu refresh cùng một static key.

**“Rotation thành công nghĩa là key cũ không dùng được.”** Phải revoke và kiểm thử tại provider.

**“TTL càng ngắn càng an toàn tuyệt đối.”** Scope rộng và refresh lỗi vẫn tạo nguy cơ.

**“Hết token sẽ xóa mọi dữ liệu đã truy cập.”** Không thể thu hồi bản sao đã lấy bằng expiry.

**“Xóa key khỏi Git là xử lý sự cố hoàn tất.”** Cần revoke ở issuer và điều tra usage.

**“Khi issuer down cứ dùng admin key tạm.”** Đây là fail-open trái nguyên tắc secure design.

**“Lease DB hết hạn tức là mọi session dừng ngay.”** Hành vi session phụ thuộc database và cấu hình.

**“Token và encryption key nên dùng cùng TTL.”** Không; cryptoperiod và khả năng decrypt/restore khác.

**“Còn giữ old key để rollback cho chắc.”** Key đã bị compromise không được tái kích hoạt.

**“Kiểm tra exp ở client là đủ.”** Resource server phải kiểm tra.

## 33. Tổng kết

**Giới hạn thời gian sử dụng secret** là một quyết định bảo mật về **khi nào credential được chấp nhận, gia hạn và vô hiệu**, không phải một giá trị cấu hình cache. Hệ thống phải xác định issuer, verifier, scope, thời hạn, refresh, rotation, revocation và cả những giới hạn do nhà cung cấp áp đặt.

Case study LearningHub cho thấy ba kết luận thực hành: không cất access token trong queue cho job chạy muộn; cấp credential ngắn hạn theo quyền hiện hành ngay trước lần sử dụng; và nếu vendor chỉ hỗ trợ static key thì phải thừa nhận giới hạn, tách quyền, lưu có kiểm soát, rotate/revoke thật sự và kiểm thử bằng old key ở provider.

Hãy hỏi khi review bất kỳ secret nào: **“Nếu bị lộ ngay bây giờ, credential có thể làm gì, trong bao lâu, điểm nào thực sự chặn nó sau expiry, và chúng ta có bằng chứng credential cũ đã bị từ chối không?”** Trả lời bằng triển khai, negative tests và audit là cách kết hợp least privilege, secure defaults, defense in depth và fail secure vào toàn bộ vòng đời secret.

