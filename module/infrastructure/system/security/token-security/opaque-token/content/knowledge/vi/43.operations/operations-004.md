# Theo dõi token store: vận hành kho opaque access token an toàn và đáng tin cậy

## Mục tiêu học tập

Bài **“Theo dõi token store”** thuộc chương **“Operations”** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** hướng dẫn vận hành và giám sát kho lưu trạng thái **opaque access token** trong OAuth 2.0. Với opaque token, giá trị Bearer mà Client trình thường chỉ là một định danh khó đoán; Resource Server (RS) cần kiểm tra token theo hợp đồng với **Authorization Server (AS)**, thường qua **RFC 7662 introspection**. Token store ở phía AS là một thành phần có ảnh hưởng trực tiếp tới tính sẵn sàng, việc thu hồi, thời hạn, scope và audience. Theo dõi store không chỉ là đo dung lượng đĩa, mà còn phải bảo đảm AS trả trạng thái token đúng và kịp thời.

Sau bài này, người học có thể:

- Phân biệt **AS token store**, **RS introspection cache**, **Client token cache**, session/grant store và audit log; xác định nguồn sự thật cho mỗi loại dữ liệu.
- Mô hình hóa token lifecycle và predicate **active** dựa trên expiry, revoked state, grant/client/user/tenant policy và quyền của introspection caller.
- Thiết kế metrics cho issued, valid/expired/revoked, token-store reads/writes, transaction/lock/connection pool, latency, errors, index/partition, cleanup, replication lag và revocation propagation.
- Hiểu vì sao **số lượt introspection trả active:true** không phải **số token duy nhất đang active**; biết thiết kế inventory gauge và reconciliation.
- Ước lượng dung lượng, retention, write/read amplification, index/partition growth và cleanup backlog; dự báo giới hạn trước khi store đầy.
- Giám sát **độ nhất quán** khi AS có nhiều replica/region, read replica lag và token revoke; đo khoảng thời gian từ revoke commit đến khi các RS từ chối token.
- Bảo vệ opaque token khỏi rò rỉ qua database, SQL logs, metrics, APM traces, snapshots và backups; kiểm soát ACL, encryption, secret rotation và audit access.
- Sử dụng PostgreSQL/SQL, Prometheus/PromQL, Micrometer/Spring Boot và HTTP stub làm **ví dụ minh họa**, kết hợp runbook, capacity plan và kiểm thử bảo mật.
- Thiết kế SLO/alert và xử lý các sự cố như token-store saturation, DB read latency, cleanup fail, deadlocks, replication delay, AS introspection outage và false inactive responses.

> **Phạm vi:** Bài tập trung vào **quan sát/vận hành token store phía Authorization Server**, không chỉ xử lý bearer ở Resource Server. Một số hệ thống dùng Redis, SQL, distributed KV hoặc token state service; không có một schema cố định do RFC 7662 bắt buộc. Ví dụ PostgreSQL/Prometheus/Spring ở đây là thiết kế minh họa, cần điều chỉnh theo AS implementation, privacy/security controls và SLO thực tế. Các token, hostname, Client ID, subject và thời điểm trong ví dụ đều giả lập.

## 1. Token store trong hệ thống opaque token là gì?

Opaque token thường không tự mang claims có thể được RS kiểm tra đáng tin chỉ bằng việc giải mã chuỗi. AS phát một access token như:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "access_token": "<OPAQUE_ACCESS_TOKEN_GIA_LAP>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

AS phải có một cách xác định token này có còn hiệu lực hay không. Một phương án là **token store** chứa token identity, metadata/authorization context, expiry, revocation state hoặc reference tới grant/session. Khi RS gửi token đến introspection endpoint, AS kiểm tra store rồi trả Boolean `active` theo policy.

### 1.1. Nguồn sự thật không nhất thiết là một bảng

Những triển khai hợp lệ có thể gồm:

- Relational DB làm nguồn sự thật cho token/grant records.
- Redis hoặc distributed KV với TTL cho token state, backed by durable grant records khi cần.
- Token handle mapping tới authorization/grant record thay vì lưu từng scope ngay trên token row.
- State service phân tán với snapshot và event log.
- Kết hợp durable store, in-memory AS cache và revocation index.

**Không có yêu cầu RFC 7662 rằng mọi opaque token bắt buộc nằm trong PostgreSQL**. Điều bắt buộc đối với Resource Server là nhận **kết quả đáng tin phù hợp hợp đồng AS**, không tự suy token active chỉ từ chuỗi random.

### 1.2. Phân biệt các lớp có tên “token cache/store”

| Thành phần | Vị trí | Trách nhiệm | Có phải nguồn sự thật active không? |
|---|---|---|---|
| **Token store** | Authorization Server | Lưu trạng thái phát hành, hạn, revoke và grant binding. | Thường là nguồn sự thật hoặc một phần authoritative state. |
| **Grant/authorization store** | Authorization Server | Trạng thái grant/client/user/session, quyền đã ủy quyền. | Có thể tham gia predicate active. |
| **AS local token lookup cache** | Authorization Server | Giảm đọc nguồn trạng thái. | Chỉ là bản sao; phải có freshness/invalidation. |
| **RS introspection cache** | Resource Server | Cache metadata `active:true/false` theo TTL. | **Không** phải nguồn sự thật hiện tại của AS. |
| **OAuth Client token acquisition cache** | Client/BFF | Lưu access token để dùng lại cho đúng resource/scope. | Không xác nhận token còn active ở AS. |
| **Audit/event log** | AS/security telemetry | Ghi issuance, revoke, policy change, admin access. | Dùng điều tra/reconciliation, không tự thay state store. |
| **Business session cache** | Web app/IdP | Quản lý web session. | Khác access token state; liên hệ tùy grant policy. |

### 1.3. Một request liên quan store như thế nào?

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant DB as Authoritative token store

    C->>AS: OAuth token grant request
    AS->>DB: Create token/grant state
    DB-->>AS: Commit success
    AS-->>C: Opaque access token

    C->>RS: Authorization: Bearer Token O
    RS->>AS: POST /introspect token=O
    AS->>DB: Lookup verified token identity
    DB-->>AS: State and authorization metadata
    AS-->>RS: HTTP 200 active=true/false
    RS->>RS: Audience/scope/tenant/object policy
    RS-->>C: Allow or deny according to policy
~~~

Sơ đồ chỉ là đường đi khái niệm. AS có thể cache lookups, dùng read replicas hoặc tính quyền từ grant store; RS cũng có thể cache introspection. **Không có store lookup mới** trên mỗi request nếu có các caches đó.

### 1.4. Nếu store down, hoạt động nào bị ảnh hưởng?

- Cấp token mới có thể thất bại nếu không commit được state.
- Introspection cho token chưa được cache có thể không xác minh được.
- Revocation requests có thể thất bại hoặc delayed nếu không commit được.
- Cleanup/retention jobs có thể dừng, làm store phình to.
- Audit events có thể thiếu nếu pipeline không bảo đảm transaction/event consistency.
- RS positive introspection cache còn TTL có thể tiếp tục phục vụ theo policy, nhưng **không có quyền fail-open khi thiếu bằng chứng còn hạn**.

Tùy thiết kế, AS có thể vận hành được một số flows trong degraded mode; **không suy trạng thái store down đồng nghĩa mọi token inactive**.

## 2. Token lifecycle và predicate active ở AS

### 2.1. Trạng thái logic của một token

Một lifecycle minh họa:

~~~mermaid
stateDiagram-v2
    [*] --> Issuing
    Issuing --> Active: Store commit + grant valid
    Issuing --> Failed: Transaction fails
    Active --> Revoked: Explicit revoke / grant disable
    Active --> Expired: expires_at reached
    Active --> Disabled: Client/user/tenant policy
    Revoked --> Retained: Audit/retention
    Expired --> Retained: Cleanup policy
    Disabled --> Retained: State lifecycle
    Retained --> Deleted: Retention elapsed
    Failed --> [*]
    Deleted --> [*]
~~~

Đây là **mô hình logic**; không khẳng định một bảng token nhất thiết có các enum columns giống nhau. `Expired` có thể là trạng thái **được suy từ thời gian**, không có một DB update/event đúng lúc hết hạn.

### 2.2. Một status column không đủ

Token có `status=ISSUED` trong DB không có nghĩa luôn active. AS có thể xác định active bằng predicate:

~~~text
active(token, caller, now) =
    token_record_exists
    AND token_type_allowed_for_introspection
    AND token_not_revoked
    AND now < token_expires_at
    AND any_not_before_policy_satisfied
    AND grant_is_valid
    AND client_is_enabled
    AND user_or_subject_policy_allows
    AND tenant_is_active
    AND caller_can_introspect_this_token
    AND other_AS_profile_constraints
~~~

Đây là **mã giả phụ thuộc AS**, không phải RFC 7662 quy định từng điều kiện cụ thể. AS có thể trả `active:false` khi caller không có quyền biết token, ngay cả khi token active với caller khác.

### 2.3. Token expiration không đồng nghĩa cleanup

Một access token hết hạn lúc 10:00 có thể vẫn còn record tại 11:00 nếu retention yêu cầu giữ audit. Vì vậy:

- `stored_token_rows` có thể gồm active + expired + revoked + retained.
- `expired_rows_pending_cleanup` đo backlog vật lý/logical.
- `active_token_inventory` cần predicate thời gian/AS state, **không** phải tổng số rows.
- `cleanup_deleted_rows_total` không phải số token bị revoke.
- Việc xóa record không tự chứng minh token đã bị RS từ chối trước đó nếu cache còn stale.

### 2.4. Token revocation và status visibility

RFC 7009 quy định token revocation endpoint, nhưng revocation request thành công không tự bảo đảm mọi RS đang dùng cached metadata **đã thấy thay đổi ngay**. Theo dõi hai mốc:

1. **Authoritative revocation commit:** AS/token store đã ghi nhận trạng thái.
2. **Effective revocation at resources:** Các RS cần thiết ngừng chấp nhận token, qua introspection fresh, cache expiry hoặc invalidation đáng tin.

Một token store có thể đúng nhưng đường propagation tới AS replicas/RS caches vẫn quá chậm so với security SLO.

### 2.5. Time và clock semantics

- `expires_at` là mốc thời gian tuyệt đối, nên dùng UTC/Instant.
- `now == expires_at` thường được coi expired theo policy.
- DB clock, AS clock và RS clock lệch nhau có thể tạo active/expired inconsistencies.
- Test seconds vs milliseconds trong RFC 7662 `exp` Unix timestamp.
- Monotonic timers phù hợp đo duration/TTL; wall clock UTC phù hợp lưu expiry timestamps.
- Không dùng local timezone conversion để kéo dài token lifetime.

## 3. Thiết kế storage model minh họa cho giám sát

Một mô hình SQL tối giản dùng cho minh họa:

~~~sql
CREATE TABLE oauth_access_token_state (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    token_fingerprint BYTEA NOT NULL UNIQUE,
    issuer_id VARCHAR(80) NOT NULL,
    client_ref BIGINT NOT NULL,
    grant_ref BIGINT,
    subject_ref BIGINT,
    tenant_ref BIGINT,
    audience_ref VARCHAR(80) NOT NULL,
    issued_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    state_version BIGINT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

**Đây là schema minh họa, không phải DDL production-ready.** Cấu trúc token hash/HMAC, scopes mapping, grant state, partition keys, indexes, row-level security, encryption, foreign keys, retention và transaction boundaries phải được thiết kế theo AS. Không lưu plaintext raw Bearer token trừ khi có yêu cầu được review và biện pháp bảo vệ riêng.

### 3.1. Dùng fingerprint thế nào?

Một phương án là lưu HMAC của **toàn bộ raw token** và AS namespace bằng một khóa bí mật:

~~~text
store_key = HMAC_SHA256(
    secret_key_version_N,
    encodeLengthPrefixed(issuer_id, raw_opaque_token)
)
~~~

HMAC giúp tránh giá trị raw token xuất hiện trong index/key, nhưng không biến token giá trị ngắn/yếu thành credential an toàn, không mã hóa metadata và không thay access control. HMAC secret cần protected KMS/secret management, rotation plan và khả năng tra cứu key versions theo token profile.

**Không** gắn token_fingerprint làm metric label, trace tag hoặc incident chat identifier mặc định; nó vẫn có thể là định danh linkable.

### 3.2. Indexes phù hợp đường lookup

Tùy access pattern, AS cần lookup nhanh theo unique token fingerprint:

~~~sql
CREATE UNIQUE INDEX idx_token_fingerprint
  ON oauth_access_token_state(token_fingerprint);
~~~

**Lưu ý DDL:** Bảng ví dụ đã khai báo `UNIQUE` trên `token_fingerprint`; DB thông thường sẽ có unique index tương ứng. **Không tạo lại index trùng** trong production; đoạn `CREATE INDEX` chỉ minh họa access pattern nếu schema thực chưa có unique constraint/index.

Các đường truy cập khác có thể cần index theo `expires_at` cho cleanup, `grant_ref` cho revoke theo grant, `tenant_ref`/`client_ref` khi chạy job đã được cho phép. Không thêm index theo mọi column: mỗi index làm tăng write amplification, storage và vacuum cost.

### 3.3. Không lookup theo prefix hoặc subject

Sai:

~~~sql
SELECT *
FROM oauth_access_token_state
WHERE token_fingerprint_prefix = :first_8_chars;
~~~

Lookup theo prefix dễ collision hoặc cho phép attacker đoán token. Cũng không tra token theo `subject_ref`/`client_ref` để xác thực một bearer request: user có thể có nhiều tokens với scopes/audiences/exp khác nhau. Token identity phải được xác minh từ **đúng token bytes + issuer namespace**.

### 3.4. State metadata và quyền domain

Token metadata có thể chứa audience/scope snapshot, nhưng quyền order/payment theo object/tenant thường được kiểm ở RS/domain mỗi request. Một token store record `active` không tự cấp quyền cancel order hoặc đọc dữ liệu tenant khác. Monitoring cần tách **AS token state** và **RS authorization denials**.

### 3.5. Những dữ liệu không nên mặc định lưu

- Raw access token/refresh token, Client secrets hoặc mTLS private keys.
- Plaintext OAuth authorization code/PKCE verifier.
- Full user profile/PII trong token row nếu chỉ cần stable references.
- Request Authorization headers và introspection form body trong slow SQL logs/traces.
- Large JSON blobs của mọi permissions không có retention/index strategy.

Nếu có token metadata nhạy cảm bắt buộc, áp dụng encryption, minimization, ACL và audit theo data classification.

## 4. Bản đồ các điểm quan sát token store

~~~mermaid
flowchart LR
    Client["OAuth Client"] -->|"Issue / revoke"| AS["AS API"]
    RS["Resource Server"] -->|"RFC 7662"| AS
    AS --> Auth["Client and grant policy"]
    Auth --> Reader["Token lookup service"]
    Reader --> Hot["AS local cache"]
    Reader --> Primary[("Primary token store")]
    Primary --> Replica[("Read replica / remote region")]
    Primary --> Cleanup["Expiry / retention workers"]
    Primary --> Events["Revoke / change events"]
    Events --> RS
    AS -.-> Metrics["Metrics, traces, redacted logs"]
    Reader -.-> Metrics
    Primary -.-> Metrics
    Cleanup -.-> Metrics
    Events -.-> Metrics
~~~

Mọi mũi tên là **mô hình có thể có**, không bảo đảm mọi AS triển khai local cache/read replica/event bus.

### 4.1. Đo ở từng boundary khác nhau

| Boundary | Số đo nên có | Chủ sở hữu |
|---|---|---|
| OAuth token issuance | Requests, outcomes, created token state, commit duration. | AS OAuth flow. |
| RFC 7662 introspection | Valid active/inactive outcomes, caller auth errors, latency. | AS introspection endpoint. |
| Token identity lookup | Query count, found/not found, latency, timeout, retries. | AS token-state repository. |
| Token/grant mutation | Insert, revoke, grant disable, transaction outcome. | AS token lifecycle. |
| Connection pool | In-use, idle, pending, acquire timeout. | AS DB client/DBA. |
| Primary database | p95 query latency, CPU, IOPS, locks, deadlocks, WAL, disk. | Platform/DBA. |
| Replica/region | Replication lag, stale reads, apply backlog, failover. | AS/DBA/SRE. |
| Expiry cleanup | Due records, processed, failures, backlog age, deletion rate. | Lifecycle worker. |
| Revoke propagation | AS commit, event delay, RS cache invalidation/rejection. | Identity + RS/SRE. |
| Security audit | Admin access, unusual reads, exports, key rotation. | Security/Identity. |

### 4.2. Đừng nhân đôi cùng một outcome

Một introspection operation có thể:

~~~text
AS API received:           +1 request
Token-store read attempted:+1
Token-store query completed:+1
AS introspection active:   +1
RS authentication accepted:+1 if token/policy valid
RS domain authorized:      +1 or +0
~~~

Đây là **nhiều loại events khác nhau**. Không tăng một metric chung `token_active_total` ở mọi stage rồi gọi là token count.

## 5. Token store metrics: bộ chỉ số tối thiểu và nâng cao

### 5.1. Các counters/histograms/gauges đề xuất

| Metric đề xuất | Loại | Đơn vị | Ý nghĩa |
|---|---|---|---|
| `oauth_as_token_issuance_total` | Counter | operations | Issue attempts/success/fail theo result enum. |
| `oauth_as_token_revocations_total` | Counter | operations | Revoke requests/committed outcomes, rõ phase. |
| `oauth_as_introspection_results_total` | Counter | responses | Valid RFC 7662 active/inactive outcomes. |
| `oauth_as_introspection_errors_total` | Counter | operations | Caller auth/transport/store/schema errors, không gộp inactive. |
| `oauth_as_token_store_reads_total` | Counter | queries | Store lookup attempted/completed, có outcome classes. |
| `oauth_as_token_store_writes_total` | Counter | transactions | Insert/update/revoke/delete commits/failures. |
| `oauth_as_token_store_read_duration_seconds` | Histogram | seconds | Query duration hoặc repository operation duration, mô tả rõ. |
| `oauth_as_token_store_write_duration_seconds` | Histogram | seconds | Commit duration, lock/transaction latency. |
| `oauth_as_token_store_pool_pending` | Gauge | requests | Threads/requests chờ DB connection. |
| `oauth_as_token_store_pool_active` | Gauge | connections | DB connections đang dùng. |
| `oauth_as_token_store_rows` | Gauge | records | Total stored records, **không** active inventory. |
| `oauth_as_active_tokens` | Gauge | tokens | Unique active token inventory khi AS có nguồn tính đúng. |
| `oauth_as_token_expiry_cleanup_backlog` | Gauge | records | Expired/retention-eligible records chờ xử lý. |
| `oauth_as_token_cleanup_oldest_age_seconds` | Gauge | seconds | Tuổi backlog cleanup cũ nhất. |
| `oauth_as_token_store_replication_lag_seconds` | Gauge | seconds | Lag của replica/state projection theo phép đo rõ. |
| `oauth_as_revocation_propagation_seconds` | Histogram | seconds | Commit revoke→last relevant RS reject (synthetic/audit). |
| `oauth_as_token_store_disk_bytes` | Gauge | bytes | Physical storage/index/WAL theo component. |
| `oauth_as_token_store_deadlocks_total` | Counter | incidents | Transaction deadlocks theo DB metrics. |

Các tên trên là **custom conventions gợi ý**, không phải RFC hay Spring Boot tự cung cấp toàn bộ. Nhiều DB metrics lấy từ exporter/managed DB service thay vì Java application.

### 5.2. Bốn loại metrics không nên trộn

**Request counters** (AS endpoint requests), **query counters** (DB lookups), **state inventory** (số token records), **security correctness** (RS có chấp nhận sai token không) phải có labels/units và SLO riêng.

Ví dụ 1.000 introspection requests có thể tạo 50 DB reads nếu AS cache hit; 50 DB reads có thể trả state của chỉ một token; token inventory có thể tới 100.000 active records. Không dùng phép toán giữa các loại đơn vị này mà không có mô hình.

### 5.3. Mẫu số chính xác cho tỷ lệ

~~~text
introspection_active_share =
  valid_active_results /
  (valid_active_results + valid_inactive_results)

token_store_read_error_rate =
  failed_store_read_operations / all_store_read_operations

token_store_write_commit_rate =
  successful_commits / attempted_write_transactions

cleanup_backlog_ratio =
  eligible_expired_records_not_cleaned / eligible_expired_records
~~~

Mọi ratio phải có điều kiện denominator > 0, window rõ và không gộp **HTTP retries** với **logical operations**. Token `active:false` là outcome RFC 7662 hợp lệ, **không phải token-store technical error**.

### 5.4. Metrics phục vụ capacity lẫn bảo mật

Một store có thể đạt throughput SLO nhưng còn **revocation lag** lớn; một store có disk 80% vẫn có thể trả đúng mọi token state nhưng thiếu capacity headroom; một store có active inventory tăng có thể do Client lạm dụng refresh/issuance. Cần đối chiếu **lifecycle, DB performance, retention và security propagation** để ra quyết định.

## 6. Theo dõi số token active thật sự trong store

### 6.1. Gauge inventory khác introspection counter

Giả sử store có 100.000 token records, 8.000 đang active theo AS policy và một token được introspect 500 lần. Khi đó:

- `oauth_as_active_tokens` có thể là **8.000** token duy nhất.
- `oauth_as_introspection_results_total{result="active"}` tăng **500** chỉ vì một token được hỏi nhiều lần.
- `oauth_as_token_store_rows` có thể là **100.000**, bao gồm expired/revoked/retained rows.
- RS cache hit từ cùng token có thể tăng 10.000 mà AS result counter không tăng thêm.

Không dùng “active requests minus inactive requests” để xây gauge inventory.

### 6.2. Predicate inventory phụ thuộc grant state

Một state model đơn giản có thể định nghĩa:

~~~text
active_count_at(now) =
  COUNT distinct access tokens where:
    issued/committed
    expires_at > now
    revoked_at is null
    grant/client/tenant state valid
    allowed token type and local policy
~~~

Với token có một số metadata động (ví dụ user disable hoặc tenant offboard), phải xác định liệu AS kiểm tra state đó **trực tiếp mỗi introspection** hay đồng bộ vào projection; gauge và RFC 7662 phải có **cùng semantic contract**. Không gọi một phép count dựa trên `expires_at` là exact nếu grant disable không được xét.

### 6.3. SQL chỉ làm ví dụ cho một trạng thái đơn giản

~~~sql
-- CHỈ MINH HỌA: chưa tính grant/client/tenant policy.
SELECT COUNT(*) AS active_like_rows
FROM oauth_access_token_state
WHERE revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP;
~~~

Không chạy `COUNT(*)` full scan bảng lớn **mỗi Prometheus scrape**; tùy index và table distribution, truy vấn có thể tiêu tốn I/O/CPU. AS có thể dùng materialized counts, event-driven projections hoặc sampled snapshot kèm thời điểm/freshness.

### 6.4. Materialized inventory: event + reconciliation

Một phương án:

~~~text
token issued and committed -> active count +1
token revoked and committed -> active count -1
token expires              -> active count -1 at expiry boundary
grant/client disabled      -> adjust affected state
reconciliation job         -> compare projection to authoritative state
~~~

**Khó khăn:** Expiration xảy ra theo thời gian, không cần DB row update. “Issued minus revoked” **sẽ đếm dư** token expired nếu không có expiry processing. Grant disable có thể vô hiệu hàng nghìn tokens; phải xử lý idempotent, versioned transitions và reconcile để không trừ hai lần.

### 6.5. Metric inventory nên đi kèm freshness

Các gauges/supporting metrics:

~~~text
oauth_as_active_tokens{issuer_group="primary"}
oauth_as_inventory_last_refresh_timestamp_seconds{issuer_group="primary"}
oauth_as_inventory_reconciliation_errors_total{issuer_group="primary"}
oauth_as_inventory_projection_lag_seconds{issuer_group="primary"}
~~~

Cách instrument phải kiểm timestamp trong metrics registry và UTC semantics; các metric names chỉ minh họa. Nếu projection cập nhật chậm 5 phút, dashboard nên hiển thị **snapshot staleness**, không khẳng định token count “hiện tại” chính xác đến từng giây.

### 6.6. Nhãn inventory phù hợp

Dùng các nhóm có cardinality hữu hạn như `issuer_group`, `token_type=access`, `region_role=primary`; không đưa token ID, subject, raw tenant/client IDs có hàng chục nghìn giá trị vào labels. Không cộng gauge của read replicas trùng dữ liệu để kết luận tổng số tokens.

## 7. Theo dõi phát hành opaque token và tính bền vững của commit

### 7.1. Tách “HTTP request thành công” với “token state commit”

Một OAuth token issuance operation có thể gồm:

~~~text
Validate client/grant
  -> Generate high-entropy token bytes
  -> Persist token identity/state
  -> Commit transaction / guarantee durability
  -> Return access token to Client
~~~

Nếu AS trả token cho Client **trước khi store commit đáng tin**, Client có thể gọi RS và nhận `active:false` vì chưa tìm thấy token hoặc AS replica chưa thấy commit. Test ordering và consistency theo AS design.

### 7.2. Counters nên theo phase

| Metric/outcome | Ý nghĩa | Không nên hiểu là |
|---|---|---|
| `issuance_attempted` | OAuth token grant request được xử lý. | Có token mới được commit. |
| `issuance_rejected_client` | Client/grant không hợp lệ, request bị deny. | DB outage. |
| `issuance_persist_failed` | DB write/transaction failed. | User token inactive vì revoked. |
| `issuance_committed` | Token/grant state đã commit. | Client chắc chắn nhận được response. |
| `issuance_response_delivered` | HTTP response successfully sent/observed ở AS. | RS chắc chắn đã accept token. |
| `issuance_duration_seconds` | Thời gian logical operation. | Chỉ thời gian DB write. |

Không cố gán “exactly once token issuance” chỉ dựa trên HTTP status: nếu Client timeout **sau commit**, retry có thể tạo token khác theo grant semantics. Ghi correlation/audit event IDs an toàn, không dùng raw token làm primary metric label.

### 7.3. Test transaction timeout và retry

Timeline:

~~~text
T0: AS begins issue Token O.
T1: DB commit succeeds.
T2: Connection closes before AS sends HTTP response.
T3: Client retries token request.
~~~

Cần kiểm idempotency/duplicate issuance policy theo grant type, rotation rules và AS implementation. Không trả token chưa được commit; không mặc định retry issuance **luôn** an toàn, đặc biệt với authorization code/refresh token rotation.

### 7.4. Metrics giúp phát hiện issuance/introspection consistency gap

- `issuance_committed_total` tăng.
- `introspection_inactive_total` tăng **ngay sau issuance** cho test token.
- Read-replica lag tăng ở introspection lookup path.
- AS cache miss hoặc HMAC key version drift giữa issuer replicas.
- API Client nhận 401 ngay lập tức dù token vừa cấp.

Đó có thể là read-after-write consistency, token identity key version, replication hoặc grant registration error; không đơn giản là Client chưa đăng nhập.

### 7.5. Làm gì khi token mint rate tăng bất thường?

- Xác định Client/grant class theo metadata **đã xác thực**, không tự khai.
- Kiểm Client token acquisition cache, refresh loops và retry budgets.
- Kiểm AS token lifetime thay đổi khiến Client xin token thường xuyên hơn.
- Kiểm abuse/rate limiting, keyspace growth và DB write amplification.
- Tương quan với legitimate traffic/AS issuance commits, không dùng raw `client_id` làm label khi có cardinality lớn.
- Kiểm failed issuance/DB deadlocks: traffic tăng có thể vì retries khi store khó ghi.

## 8. Theo dõi đường introspection đọc token store

### 8.1. Đường đọc có nhiều lớp

~~~mermaid
flowchart TD
    R["RS POST /introspect"] --> A{"AS caller authenticated and authorized?"}
    A -->|"No"| F["Caller auth error; no token state conclusion"]
    A -->|"Yes"| K{"AS local cache fresh?"}
    K -->|"Yes"| P["Trusted token state snapshot"]
    K -->|"No"| D["Primary or read-replica lookup"]
    D --> P
    P --> S{"Evaluate exp/revoke/grant/client/tenant policy"}
    S -->|"active true"| T["HTTP 200 active=true"]
    S -->|"inactive / not visible"| U["HTTP 200 active=false"]
    D -->|"DB unavailable"| E["Technical error; fail closed"]
~~~

AS có thể trả `active:false` cho token không tồn tại/hết hạn/revoked hoặc ngoài quyền caller. Lỗi DB không phải một Boolean inactive result trừ khi AS có **authoritative evidence** khác để xác nhận.

### 8.2. Một introspection operation không tương đương một DB read

Ví dụ:

~~~text
1000 HTTP introspection requests
700 AS local cache hits
300 token-store repository lookups
200 valid active responses
750 valid inactive responses
50 technical errors
~~~

Các số chỉ minh họa. Vì 700 cache hits, DB reads là 300; vì technical errors, classified outcomes chỉ 950. Không tính DB read hit ratio bằng HTTP active share.

### 8.3. Đo duration ở nơi đúng

Nên phân biệt:

- `as_introspection_http_duration_seconds`: client authentication + lookup + policy + response.
- `token_store_lookup_duration_seconds`: repository operation, không gồm network HTTP từ RS.
- `db_query_duration_seconds`: actual DB call (nếu instrument).
- `connection_acquire_wait_seconds`: thời gian chờ lấy connection.
- `as_introspection_queue_wait_seconds`: thời gian nằm trong worker/queue khi quá tải.
- `cache_lookup_duration_seconds`: thời gian cache tier local/Redis.

Nếu API p99 tăng, một histogram tổng hợp không chỉ ra bottleneck. Không lấy trung bình p99 các pods thay vì aggregate histogram buckets hoặc metric distribution chính xác.

### 8.4. Query outcome taxonomy

| Query outcome | Kết quả token | Ghi metrics |
|---|---|---|
| Row found, active theo AS policy | Active nếu caller được phép. | Store lookup found; AS introspection active. |
| Row found, expired/revoked | Inactive. | Store found; state outcome inactive. |
| No row, unknown token | Inactive theo AS contract. | Store not_found; AS inactive. |
| Row exists, caller cannot inspect | AS có thể che bằng inactive. | Không leak row existence qua metrics công khai. |
| DB timeout/connection error | Unknown state. | Store technical error, **không** inactive tự động. |
| Malformed/corrupt record | Unknown/contract failure. | Store data integrity error, fail closed. |
| Replica stale after revoke | May be incorrectly active. | State consistency incident/replication lag. |

### 8.5. Kiểm AS caller authentication trước khi lookup

Introspection endpoint được bảo vệ. Nếu unauthenticated caller có thể hỏi store rồi đo timing/response differences, attacker có thể suy token existence. Test:

- RS caller Basic/mTLS/private_key_jwt auth đúng.
- Unauthenticated/unauthorized caller không được gọi unrestricted token store queries.
- AS response không tiết lộ token metadata vượt policy.
- Rate limiting và request body size bounds.
- No tokens/credentials trong access log, APM hoặc SQL bindings.

### 8.6. Query failure không đồng nghĩa token inactive

Anti-pattern:

~~~java
// SAI: DB lookup exception bị ngụy trang thành token inactive.
try {
    return tokenRepository.findByFingerprint(fingerprint);
} catch (Exception ex) {
    return IntrospectionResult.inactive();
}
~~~

Khi store down, mọi token sẽ bị báo inactive, gây Clients refresh/login storms và mất khả năng chẩn đoán. Đúng hơn: phân loại **store_unavailable/caller_auth/timeout/malformed**, RS fail closed khi không có fresh cache evidence, và API error mapping theo hợp đồng (ví dụ 503); không giả mạo `active:false`.

## 9. Theo dõi revoke, disable grant và propagation

### 9.1. Một revoke có nhiều mốc

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Token Store Primary
    participant E as Event/Replica Channel
    participant RS as Resource Server

    C->>AS: POST /revoke (authorized caller)
    AS->>DB: Transaction revoke token/grant state
    DB-->>AS: Commit acknowledged
    AS-->>C: Revocation response
    AS->>E: Publish state invalidation (if supported)
    E-->>RS: Cache invalidation
    RS->>AS: Fresh introspection on next use
    AS-->>RS: active=false
    RS-->>C: Reject token
~~~

Event channel là tùy chọn, không phải RFC 7009/7662 bắt buộc. RS có thể tiếp tục dùng positive cache cho tới TTL; revoke endpoint thành công không làm được promise zero-delay ở mọi RS nếu hệ thống không có cơ chế thích hợp.

### 9.2. Metrics revocation theo phase

- `revoke_requests_total`: caller requests; **không** đồng nghĩa unique tokens newly revoked.
- `revoke_committed_total`: successful authoritative state transitions; chú ý idempotency.
- `revoke_commit_duration_seconds`: DB transaction latency.
- `revoke_outbox_pending`/`event_delivery_lag_seconds`: nếu có transactional outbox/event bus.
- `revoke_invalidation_applied_total`: consumer đã xử lý event, không tự chứng minh RS deny.
- `revoke_to_last_rs_reject_seconds`: đo end-to-end bằng synthetic canaries/audit trong privacy-safe channel.
- `revoked_token_rows_retained`: records giữ lại theo retention, không tự là backlog failure.

### 9.3. Định nghĩa security revocation SLO

~~~text
T0: DB primary commits revoke.
T1: Relevant AS replicas reflect revoked state.
T2: RS cache invalidation completed or entries expired.
T3: Last relevant RS stops accepting test token.

revocation_latency = T3 - T0
~~~

Đo **worst-case relevant regions/RSs** chứ không chỉ “đầu tiên reject”. Có thể dùng test tokens không truy cập dữ liệu production nhạy cảm và controlled audit events. Không tạo public metrics label theo raw token/fingerprint.

### 9.4. State change event ordering/race

Một race nguy hiểm:

~~~text
T0:  AS replica/RS begins reading active Token O.
T1:  Revoke commits, invalidation event emitted.
T2:  RS or AS cache entry for Token O deleted.
T3:  Old active read response arrives and repopulates cache.
~~~

Dùng state version, epoch/generation fencing, atomic compare-and-set/invalidation semantics hoặc AS authoritative revision theo kiến trúc. Test event duplicate/out-of-order/delayed/lost và late response. **Metrics event_applied tăng không chứng minh stale cache không quay lại**.

### 9.5. Grant/session/client disable

Một thao tác disable Client hoặc revoke grant có thể ảnh hưởng **nhiều access tokens**. Nếu store chỉ cập nhật grant row mà không sửa từng token row, token inventory projection phải tính grant state; cache invalidation và metrics không được giả định số revoke events bằng số tokens bị mất hiệu lực.

Test:

- Disable Client → tokens thuộc Client không còn được cấp quyền trong SLO.
- Revoke refresh family → descendants theo AS policy, không suy tự động.
- Suspend tenant → tenant-bound tokens bị từ chối theo policy.
- Delete user/session → token state visibility theo grant contract.
- Rolling policy version → caches không dùng cached allow sai version.

## 10. Hết hạn, cleanup và retention: chỉ số dễ gây nhầm

### 10.1. Expired không có nghĩa record được xóa ngay

Một token hết hạn lúc 08:00 có thể được giữ tới 15 ngày vì audit, security analytics hoặc legal retention. Để giám sát đúng:

- **expired logical state** được suy theo `now >= expires_at`.
- **eligible_for_cleanup** phụ thuộc retention cutoff.
- **cleanup backlog** chỉ những rows **đã đủ điều kiện xóa nhưng chưa được xóa**.
- **retained expired rows** có thể hoàn toàn hợp lệ theo retention.
- **active inventory** loại token expired kể cả DB row vẫn còn.

### 10.2. SQL cleanup minh họa theo batch nhỏ

~~~sql
-- CHỈ MINH HỌA; dùng cutoff retention của AS.
-- PostgreSQL dialect, LIMIT nằm trong CTE chứ không trực tiếp DELETE.
WITH candidates AS (
    SELECT id
    FROM oauth_access_token_state
    WHERE expires_at < :retention_cutoff
    ORDER BY expires_at, id
    LIMIT 1000
    FOR UPDATE SKIP LOCKED
)
DELETE FROM oauth_access_token_state t
USING candidates c
WHERE t.id = c.id;
~~~

**Cảnh báo:** Đoạn SQL này chỉ xem `expires_at` và không xử lý grant references, audit holds, soft delete hoặc token rows có legal retention khác. Production cleanup cần safety predicates, foreign key/archival workflow và transaction budgets. Không chạy xóa tự động trong môi trường người dùng dựa trên snippet học thuật.

### 10.3. Theo dõi cleanup job

| Metric | Ý nghĩa |
|---|---|
| `cleanup_job_runs_total{outcome=...}` | Success/failure theo run. |
| `cleanup_deleted_rows_total` | Số rows vật lý đã xóa. |
| `cleanup_duration_seconds` | Thời gian mỗi batch/job. |
| `cleanup_oldest_eligible_age_seconds` | Backlog record cũ nhất đã đủ điều kiện. |
| `cleanup_eligible_rows_estimate` | Ước lượng backlog hiện tại; có freshness. |
| `cleanup_lock_wait_seconds` | Job bị chặn do locks. |
| `cleanup_errors_total{class=...}` | Timeout, deadlock, storage quota, permission. |
| `cleanup_last_success_timestamp_seconds` | Mốc job thành công gần nhất. |

Một `deleted_rows_total` tăng không có nghĩa revoke thành công; cleanup là thao tác retention vật lý **sau** khi token không còn được phép theo active predicate.

### 10.4. Batch size là một trade-off

- Batch quá lớn: locks lâu, WAL/replication tăng, DB I/O spike, transaction rollback tốn kém.
- Batch quá nhỏ: nhiều round trips, job kéo dài, backlog tăng.
- Đặt batch size và schedule theo DB capacity/SLO, measurement và partition design.
- Monitor AS introspection p95/p99 trong lúc cleanup; nếu latency tăng, giảm concurrency/batch.
- Dùng `SKIP LOCKED` cần hiểu starvation/race và cần reconciliation, không mặc định nó bảo đảm mọi eligible row được xóa đúng thứ tự.

### 10.5. Partition TTL và drop partition

Partition theo expires_at hoặc lifecycle bucket có thể giảm delete cost, nhưng chỉ drop partition khi **tất cả rows đã quá retention**, không còn audit/legal holds hoặc active records, và index/FK/data lineage cho phép. Drop partition không giải quyết revocation propagation; backup/restore retention cũng cần được quản lý.

### 10.6. Test cleanup không làm token active biến mất

Một regression test quan trọng: token O có `expires_at` tương lai, retention job phải **không** xóa nó khi thay timezone/cutoff. Nếu token row bị xóa nhầm, AS có thể trả active:false cho token vừa cấp. Test boundaries, daylight saving, time units, negative durations và cutoff inclusivity.

## 11. Index, partition và query plan: tìm đúng bottleneck

### 11.1. Đường truy vấn exact-token lookup

Opaque token thường có access pattern **lookup theo toàn bộ token fingerprint**:

~~~sql
-- PostgreSQL illustration; use test fingerprint only.
SELECT id, issuer_id, grant_ref, client_ref, tenant_ref,
       audience_ref, issued_at, expires_at, revoked_at,
       state_version
FROM oauth_access_token_state
WHERE token_fingerprint = :trusted_hmac_fingerprint;
~~~

AS sau đó đánh giá expiry, revoke, grant/client/tenant policy. Không tra theo raw token prefix, subject hoặc Client ID để xác thực bearer request.

### 11.2. EXPLAIN ANALYZE phải dùng có kiểm soát

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, expires_at, revoked_at
FROM oauth_access_token_state
WHERE token_fingerprint = :trusted_hmac_fingerprint;
~~~

`EXPLAIN ANALYZE` thực thi truy vấn. Chạy trên staging với dữ liệu giả hoặc tuân DB change-control khi production; không paste token/fingerprint thật vào SQL console, logs hoặc monitoring URLs.

### 11.3. Những dấu hiệu truy vấn lookup chậm

- Sequential scan bất ngờ trên bảng nhiều token records.
- Index thiếu hoặc bị bloated do writes/deletes.
- Planner statistics cũ, phân bố token data skewed.
- Physical I/O, page cache miss, CPU saturation.
- Connection pool acquire wait hoặc transaction lock wait.
- Read replica ở vùng xa, lag và network RTT.
- Join grant/client/tenant state thiếu index.
- Chi phí HMAC calculation hoặc serialization/JSON mapping ngoài DB.

Tách thời gian HTTP introspection, repository lookup, DB query và pool wait để biết bottleneck.

### 11.4. Index quá nhiều cũng gây hại

Mỗi token insert, revoke update và retention delete có thể tạo write amplification lên indexes/WAL/compaction. Monitor:

~~~text
token inserts/sec and updates/sec
index bytes / table bytes
WAL bytes/sec and replica apply lag
db write commit p95/p99
MVCC dead tuples and autovacuum lag
lock wait and deadlocks
~~~

Trong PostgreSQL, DELETE không đảm bảo trả physical disk space ngay; cần vacuum/partition/maintenance theo workload. Không tạo index theo mọi dashboard filter nếu query thực không cần.

### 11.5. Partition strategy phải tôn trọng token lookup

Partition theo expiration tháng có thể giúp cleanup, nhưng một query chỉ theo `token_fingerprint` có thể phải scan nhiều partitions nếu không có partition key để prune. Cần benchmark số partitions scanned, cross-partition uniqueness, index maintenance, revoke-by-grant lookup và migration locks.

Không mặc định partitioning cải thiện cả token introspection và retention; **query access pattern** quyết định.

### 11.6. Schema migration là một nguồn auth outage

Một migration có thể:

- Bỏ unique index khiến token lookup chậm.
- Chuyển `expires_at` sang đơn vị khác.
- Thay token fingerprint derivation/key version.
- Thay grant/tenant join, khiến active predicate sai.
- Giữ schema lock lâu trong peak AS traffic.
- Làm AS pods V1/V2 đọc sai metadata.

Dùng expand–migrate–contract, canary AS introspection tests, versioned schemas và rollback plan. Không “mở quyền tạm” khi migration làm AS unreachable.

## 12. Capacity planning: số rows khác số token active

### 12.1. Các biến đầu vào

- `r_issue`: token records mới mỗi giây.
- `TTL_token`: access token lifetime.
- `R_retention`: thời gian giữ records sau expiry/revoke.
- `b_row`: row/metadata footprint.
- `b_index`: index footprint per row.
- `replica_factor`: số bản sao physical.
- `write_amplification`: WAL/compaction/update overhead.
- `peak_factor`: max issuance rate / average.
- `r_cleanup`: records eligible được xóa mỗi giây.

### 12.2. Ước lượng steady-state

~~~text
N_rows_approx =
    average_tokens_issued_per_second
    * average_record_residence_seconds

N_active_approx =
    average_tokens_issued_per_second
    * average_active_lifetime_seconds
~~~

Đây chỉ là approximation, không phải số đếm chính xác: revoke sớm, disabled grant, retention rules, skewed traffic và duplicate issuance đều làm kết quả thay đổi.

### 12.3. Ví dụ có số

~~~text
Token issue rate:               100 records / second
Token lifetime:                 10 minutes (600 seconds)
Retention after expiry:         7 days (604,800 seconds)
Approx row residence:           605,400 seconds
Approx retained rows:           60,540,000
Approx active (before revoke):  60,000
Approx row + index overhead:    600 bytes/record
Logical data + index size:      36.3 GB
~~~

36,3 GB chưa gồm WAL, backups, replication, bloat, encryption/compression hoặc headroom. Active count có thể thấp hơn 60.000 vì revoke/grant disable; stored rows có thể cao hơn 60,54 triệu do cleanup backlog.

### 12.4. Cleanup throughput phải bắt kịp issuance

Giả định:

~~~text
New token records: 100 / second
Eligible cleanup:    70 / second
Net backlog:         30 / second
Per day growth:      30 * 86,400 = 2,592,000 rows
~~~

Monitor backlog slope, oldest eligible age, days-to-full, query latency và cleanup rate thay vì chỉ nhìn phần trăm disk.

### 12.5. Capacity dashboards nên có

- Free disk/headroom, logical rows, index bytes, bloat.
- Peak issue and revoke writes/second.
- Cleanup eligible backlog/count and oldest age.
- IOPS/CPU/connection pool utilization.
- WAL bytes/sec, apply lag, replica storage.
- Read/write p95/p99, deadlocks/lock wait.
- Backup size/duration, restore RTO and RPO.
- Days-to-capacity-estimated based on growth slope.

Không dùng một threshold cố định như “disk 80%” hoặc “retention 7 ngày” cho mọi AS; risk profile và rate growth quyết định.

### 12.6. Retention thay đổi phải có quyền phê duyệt

Giảm retention có thể xóa evidence phục vụ audit; tăng retention làm index/storage/backups lớn. Cần xét legal holds, privacy deletion, breach investigation, AS revoke records, backup TTL và storage capacity. Không tự xóa token rows đang active chỉ để xử lý đầy disk.

## 13. DB connection pool, transactions và lock contention

### 13.1. Pool saturation

DB CPU thấp **không đồng nghĩa** AS queries không chậm: threads có thể chờ connection. Monitor:

~~~text
pool_active_connections
pool_idle_connections
pool_pending_requests
pool_connection_acquire_timeout_total
pool_connection_create_failures
db_max_connections
~~~

Metric names tùy HikariCP/JDBC/DB exporter; không khẳng định tất cả tên trên có sẵn.

### 13.2. Budget connections theo tổng số AS pods

~~~text
20 AS pods * 30 maximum connections/pod = 600 max connections
Database total connection budget = 400
Result: configuration may cause connection exhaustion
~~~

Phải tính cả cleanup jobs, migrations, admin tools và headroom; pool quá lớn có thể làm DB lock/CPU contention nặng hơn.

### 13.3. Revoke transaction boundaries

- Revoke update thành công nhưng outbox/audit event không được ghi.
- Event publish trước DB commit rồi read replica vẫn active.
- DB commit revoke thành công nhưng HTTP response timeout, caller retry.
- Disable grant state nhưng token lookup không join/read grant state.
- Cleanup giữ lock, làm revoke chậm.

Dùng transactional outbox/CDC hoặc thiết kế consistency khác được phê duyệt; event consumer phải idempotent và hiểu state version. Không hứa exactly-once delivery chỉ nhờ message bus.

### 13.4. Deadlocks và retry

Đo DB deadlocks/sec, retries per transaction, aborted logical operations, lock wait p95/p99, unique key conflicts và cleanup contention. Chỉ retry transient errors với bounded budget và idempotency; token issuance/refresh rotation không được replay tùy tiện rồi phát nhiều tokens.

### 13.5. Cleanup ảnh hưởng introspection latency

~~~text
Normal introspection p95:       35ms (illustration)
Cleanup batch holds DB resources
Introspection p95:              700ms
RS client read timeout:         500ms
RS sees dependency error, not valid inactive result
~~~

Giải pháp có thể gồm smaller batches, throttling, partition maintenance, separate workload resources và query tuning, thay vì catch timeout rồi gán `active:false`.

### 13.6. Transaction isolation không thay multi-region consistency

Read transaction ở replica/snapshot cũ có thể nhìn token active sau revoke. Isolation level trong một DB instance không tự tạo consistency trên cache, replicas hoặc RS. Test read-after-revoke visibility và eventual lag theo AS threat model.
## 14. Replication, read replicas và consistency đa vùng

### 14.1. Một replica khỏe có thể trả token state cũ

Giả sử có Primary P và Read Replica R:

~~~text
T0: Token O active on P and R.
T1: Revoke O commits on Primary P.
T2: Replica R is 5 seconds behind, still shows active.
T3: AS introspection routed to R -> active=true (stale).
T4: Replica R applies revoke state.
~~~

Read replica vẫn trả HTTP 200, DB vẫn up, nhưng **token-state correctness** bị ảnh hưởng. Vì vậy health checks và replication lag metrics phải được bổ sung bằng **end-to-end revoke propagation tests**.

### 14.2. Các nguồn trễ nối tiếp

- Primary WAL/log shipping delay.
- Replica apply/replay delay.
- WAN partition hoặc cross-region RTT.
- AS local token-state cache TTL.
- Grant/session state replication delay.
- Revocation outbox/message bus backlog.
- RS positive introspection cache TTL.
- In-flight introspection response đến sau invalidation.
- Clock skew làm expiry predicate khác nhau.

Không lấy “AS up 99,99%” để suy “revoke luôn có hiệu lực dưới 1 giây”.

### 14.3. Metric replication cần hiểu vendor semantics

| Metric | Ý nghĩa | Không suy được |
|---|---|---|
| Primary-to-replica apply lag | Trễ token writes/revokes hiện diện tại replica. | RS cache đã invalidate. |
| Pending WAL/log bytes | Dữ liệu đang chờ shipping/apply. | Độ trễ auth chính xác theo giây nếu không có rate. |
| Read-after-write miss count | Token vừa issued không thấy ở đọc replica. | Tất cả tokens của AS bị inactive. |
| Revoke-state stale read count (canary) | Replica/AS trả active cho token đã revoke. | Số user tokens bị lộ nếu không có đối chiếu audit. |
| Event propagation lag | Outbox/consumer queue chậm. | In-flight response không repopulate. |
| RS revocation detection latency | AS revoke commit→last RS reject. | Nguyên nhân thuộc DB hay cache nếu không có spans hỗ trợ. |

### 14.4. Primary reads, quorum và bounded staleness

Một AS có thể dùng primary/strong reads cho lookup nhạy cảm, hoặc bounded-staleness replicas với policy/invalidation khác. Trade-off gồm latency, throughput, availability và revoke SLO. Chỉ nên nói “đã đáp ứng security requirement” sau khi đo **end-to-end** theo lưu lượng và topology thực, không chỉ nhìn replication dashboard.

### 14.5. Failover tests bắt buộc

1. Promote replica khi primary vừa commit revoke O.
2. Introspect O qua AS ở region mới.
3. Không cho AS trả stale active ngoài approved SLO.
4. Kiểm token vừa issued có lookup được (read-after-write).
5. Kiểm HMAC key versions/issuer registration/tenant policies đồng bộ.
6. Kiểm GRANT/Client disabled state đi kèm token records.
7. Kiểm cached active responses từ old region không được dùng sau invalidation fence.
8. Kiểm số lần AS 5xx/timeout và RS fail closed khi state không xác minh được.
9. Đo RPO/RTO thực và so với nghĩa vụ bảo mật/vận hành.
10. Kiểm dashboard regional, không chỉ global average.

### 14.6. Replication health không thay audit correctness

Nếu AS có eventual consistency, ghi rõ thời gian token vừa issue/revoke có thể chưa nhìn thấy ở replica. Một lỗi cấp token thành công rồi introspection active:false ngay lập tức có thể là **read lag**, còn token revoked vẫn active có thể là **security issue** nghiêm trọng. Cần test riêng cả hai chiều.

## 15. RS introspection cache tác động thế nào đến store metrics?

### 15.1. Số API requests khác số DB reads

~~~text
10,000 protected RS requests
  1,500 RS cache misses
  1,500 AS introspection HTTP operations
    900 AS local cache hits
    600 token-store DB reads
~~~

Đây là số minh họa: không có nghĩa AS chỉ có 600 tokens hay 900 token active. Cần correlation theo **bốn stages** chứ không cộng bừa.

### 15.2. AS cache và RS cache là hai vòng TTL riêng

- RS cache giữ kết quả RFC 7662, nên có TTL không vượt token exp/freshness policy.
- AS local cache có thể giữ token state đã xác minh, nên phải invalidate khi revoke hoặc giới hạn TTL.
- Read replica có thể trễ, làm AS cache chứa state cũ dù query vừa được gọi.
- Token expiration theo UTC là bound tuyệt đối, không được kéo dài bởi cache hit.
- L1→L2/L2→L1 promotion không reset absolute freshness nếu policy sử dụng fixed TTL.

### 15.3. Negative cache có thể làm inactive metrics giảm

Một token inactive được Client gửi 100 lần có thể chỉ làm AS trả `active:false` một lần nếu RS negative-cache trong khoảng ngắn. Thay negative TTL có thể làm AS inactive count tăng/giảm dù số invalid API requests không đổi.

### 15.4. AS outage và những cache còn fresh

| State | Cách xử lý phù hợp | Không được làm |
|---|---|---|
| RS cache miss, AS store down | Không xác minh được; fail closed, dependency error theo API contract. | Bỏ qua Bearer. |
| RS cache hit positive còn TTL/exp | Có thể tiếp tục theo approved policy; vẫn check audience/scope/tenant/object. | Cấp quyền mọi route. |
| RS cache expired, AS unavailable | Fail closed. | Stale-if-error vô hạn. |
| Trusted AS response active:false | Deny; có thể negative-cache TTL ngắn. | Coi là AS outage. |
| AS caller HTTP 401/DB timeout | Dependency/config error. | Cache thành token inactive. |
| Request hoàn toàn không có Bearer | Protected API trả local 401 Bearer challenge. | Introspect empty token hoặc dùng last principal. |

### 15.5. Cần correlate giữa AS và RS metrics

Một dashboard chung gồm:

- RS API demand/Bearer presence/403/401 counts.
- RS cache lookup hit/miss/expired/bypass.
- AS introspection active/inactive/caller/technical errors.
- AS token-store read/write p95/p99 và DB pool.
- Primary/replica lag, active inventory, cleanup backlog.
- Revoke commits, event propagation và RS last-reject SLO.
- Client token acquisition/refresh rates theo low-cardinality grant classes.

Nếu AS DB read count không đổi trong khi RS request tăng, có thể cache đang hoạt động tốt. Nếu DB reads tăng trong khi traffic không đổi, cần kiểm cache eviction, TTL, key versions và AS cache configuration.

## 16. Độ tin cậy: phân loại lỗi store trước khi trả HTTP

### 16.1. Không phải lỗi nào cũng là token inactive

| Vấn đề | AS biết token state chưa? | Kết quả logic |
|---|---|---|
| Store trả row và token hợp lệ | Có. | AS active:true nếu caller đủ quyền. |
| Store trả row revoked/expired | Có. | AS active:false. |
| Store xác nhận không có token | Có theo consistent lookup policy. | AS active:false. |
| Store timeout | Không. | Technical dependency error. |
| DB pool exhausted | Không. | Technical dependency error. |
| Read replica lag không chắc state | Không đủ tin cậy. | Fail closed hoặc read stronger source theo policy. |
| Token row corrupt/serialization failure | Không. | Data integrity error; không fake inactive. |
| RS caller Basic secret sai | Caller chưa authorized. | AS HTTP 401 caller, chưa cần tra token. |
| AS local cache stale | Evidence cũ. | Correctness risk; invalidate/revalidate. |

RFC 7662 có thể trả HTTP 200 active:false khi token không tồn tại, expired, revoked hoặc caller không được phép introspect. Điều đó **khác** DB không hoạt động: mất khả năng biết token state không biến thành `active:false` có bằng chứng.

### 16.2. Fail closed không đồng nghĩa dùng mã 401 cho mọi thứ

Client→RS HTTP 401 `invalid_token` phù hợp khi token đã được xác minh inactive/invalid; AS introspection HTTP 401 có thể do RS caller credential sai. Khi RS có token nhưng AS/DB timeout, nên **không tạo authenticated principal**. HTTP trả về Client có thể 503 theo dependency error contract và exception mapping đã test; Spring Security không tự đảm bảo một custom exception luôn thành 503.

### 16.3. Circuit breaker phải dựa lỗi technical

Một breaker của AS token-store client có thể tính timeout, connection failures, DB 5xx/transient overload; không tính mỗi `active:false` hợp lệ là lỗi dependency. Nếu attacker gửi rất nhiều random tokens và AS trả inactive, việc đếm inactive làm breaker technical error có thể gây DoS.

### 16.4. Cần bảo vệ khỏi retry storm

Nếu RS retry AS introspection 3 lần, AS retry DB 3 lần và DB client retry connection 3 lần, một request có thể tạo nhiều attempts bùng nổ. Thiết kế:

- Một hoặc ít retry owners, shared budget.
- Overall deadlines.
- Concurrency limits/bulkheads.
- Backoff và jitter bounded cho đúng error class.
- Single-flight theo token + trusted issuer/caller context nếu có cache.
- Cache TTL không vượt exp/revocation bounds.
- Metrics tách logical operations và physical attempts.

### 16.5. Thứ tự ưu tiên khi AS store outage

1. Giữ authentication/authz gates và **không fail open**.
2. Giảm retry amplification, bảo vệ DB/AS pool.
3. Kiểm active connections, pending requests, deadlocks, IO và recent deploy/migration.
4. Kiểm DB primary/replica failover và token state consistency.
5. Có thể sử dụng RS fresh cache theo approved TTL, không dùng stale beyond bound.
6. Canaries xác minh valid/expired/revoked/wrong audience behavior.
7. Chỉ khôi phục full traffic khi AS/store và revoke SLO đạt; monitor recovery stampede.

## 17. Bảo mật và privacy của token store observability

### 17.1. Opaque token là Bearer credential có thể replay

Không thể đọc claims từ opaque token không làm nó “vô hại”. Nếu bị lấy cắp, token có thể dùng để gọi đúng Resource Server trong thời gian còn active, trừ sender constraints như DPoP/mTLS được enforce hiệu quả.

### 17.2. Những nguồn rò rỉ thường bị bỏ sót

- Token plaintext bị ghi vào DB row, query bindings và slow SQL logs.
- ORM debug logs ghi raw Authorization header hoặc token fingerprint.
- APM trace ghi HTTP POST form `token=...` tới RFC 7662.
- Heap dumps, crash diagnostics, request/response archives.
- Redis/cache snapshots và backup exports.
- Metrics labels theo token hash, subject, tenant ID.
- Audit event payload chứa Client secret/refresh token.
- Alert webhooks/SRE tickets dán raw token để điều tra.
- Shared dashboard hiển thị token identity/PII cho nhóm không cần.

### 17.3. Bảo vệ theo lớp

| Lớp | Bảo vệ đề xuất |
|---|---|
| Token generation | High-entropy CSPRNG, sufficient length per threat model. |
| Lookup key | HMAC/full-token fingerprint với protected key và namespace. |
| Database | Least-privilege roles, ACL, encryption at rest/in transit, audit access. |
| Backup | Encrypted, access-controlled, retention/deletion policy. |
| Metrics | Low-cardinality allowlist labels, no token/PII. |
| Tracing | Header/body capture redaction tại source, collector policy bổ sung. |
| Secrets | KMS/secret manager, key rotation, separate RS caller auth creds. |
| Admin operations | Dual approval/change log cho bulk revoke/export/cleanup. |
| Availability | Rate limiting, bounded queries, connection pooling, safe failover. |

### 17.4. HMAC key rotation và store lookups

Nếu fingerprint được tính từ HMAC key version N, rotate sang N+1 cần chiến lược có kiểm soát: dual lookup với bounded versions, re-key migration hoặc version encoded trong token handle/profile nếu được thiết kế. Không thay key đột ngột làm toàn bộ token active thành “không tìm thấy”. Không expose HMAC key version/secret trên public metrics nếu thông tin này nhạy cảm; chỉ dùng low-cardinality deployment/config aliases được review.

### 17.5. Không dùng token fingerprint làm Prometheus label

Fingerprint dù không phải token plaintext vẫn có thể là stable identifier liên kết user/requests và làm tăng series cardinality khi Client gửi nhiều tokens. Khi cần điều tra một token cụ thể, dùng restricted security audit logs với protected correlation identifiers, không đưa token fingerprints vào public metrics.

### 17.6. Đảm bảo DB read audit không tạo token oracle

Nếu một user có quyền xem metrics theo `not_found`/`found` và token prefix/tenant, attacker có thể suy existence qua kết hợp side channel. Aggregate outcome theo AS cluster/route template, hạn chế phân tách nhạy cảm. Introspection response của AS cũng phải áp dụng caller authorization/privacy policy RFC 7662.

## 18. Spring Boot, Micrometer và PostgreSQL: ví dụ đo mà không lộ token

### 18.1. Instrument tại repository boundary

Nếu AS viết bằng Spring Boot/JDBC, có thể bọc repository:

~~~java
package example.auth.metrics;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Supplier;

public final class TokenStoreMetrics {
    private final MeterRegistry metrics;

    public TokenStoreMetrics(MeterRegistry metrics) {
        this.metrics = Objects.requireNonNull(metrics);
    }

    public <T> Optional<T> measureLookup(
            Supplier<Optional<T>> readAction) {
        Timer.Sample timer = Timer.start(metrics);
        String outcome = "technical_error";

        try {
            Optional<T> result = readAction.get();
            outcome = result.isPresent() ? "found" : "not_found";
            return result;
        } finally {
            metrics.counter("oauth.as.token.store.lookups",
                    "outcome", outcome).increment();

            timer.stop(Timer.builder("oauth.as.token.store.lookup.duration")
                    .tag("outcome", outcome)
                    .register(metrics));
        }
    }
}
~~~

Đây là minh họa **repository lookup metrics**, **không phải** exact RFC 7662 active metric. Row found còn cần check exp/revoke/grant/caller; row not found thường dẫn tới inactive nhưng có thể là kết quả của caller-specific visibility logic hoặc wrong fingerprint key version.

**Lưu ý:** Đoạn code sẽ phân loại mọi exception thành technical_error và ném nguyên exception; production cần phân loại timeout/constraint/connection errors theo bounded taxonomy ở layer có evidence, không log token fingerprint hoặc SQL bindings.

### 18.2. Đừng instrument `active` bằng cách đo `Optional.isPresent()`

Anti-pattern:

~~~java
boolean active = tokenRepository.findByFingerprint(key).isPresent();
metrics.counter("oauth.as.introspection.results",
        "result", active ? "active" : "inactive").increment();
~~~

Record tồn tại nhưng token expired/revoked/grant disabled sẽ bị đo active sai. Metric RFC 7662 `active:true/false` cần được phát **sau khi AS đánh giá active predicate và caller visibility**, không chỉ sau DB read.

### 18.3. Metrics ở HTTP introspection handler

Pseudocode:

~~~text
authenticateIntrospectionCaller()
validateFormRequestAndTokenInput()

state = readAuthoritativeTokenState()
result = evaluateTokenStateForCaller(state, now, policy)

if result is valid Boolean active=true:
    increment introspection_results{result="active"}
elif result is valid Boolean active=false:
    increment introspection_results{result="inactive"}
else:
    increment introspection_errors{error_class=boundedEnum}

return RFC7662 response or appropriate HTTP error
~~~

Đếm **một final outcome per logical operation**; nếu HTTP client retries hay handler coalesces, instruments cho attempts và operations phải đặt tên khác nhau.

### 18.4. PostgreSQL metrics lấy từ đâu?

- Managed DB/Prometheus postgres exporter cho connections, WAL, locks, deadlocks, table/index sizes, replication lag.
- AS application Micrometer cho repository-specific token lookups, transaction durations, cache hit/miss và policy outcomes.
- Spring Boot Actuator có thể xuất HikariCP/HTTP/JVM metrics tùy dependencies/config; không giả định database table metrics có sẵn.
- Collector/OTel có thể nối traces đã redact để chẩn đoán latency per stage.
- Inventory gauge có thể đến từ AS materialized state projection, không chạy `COUNT(*)` mỗi scrape.

### 18.5. Application metric labels nên có giới hạn

Ví dụ:

~~~text
oauth_as_token_store_reads_total{
  as_cluster="auth-prod",
  operation="lookup",
  outcome="found"
}

oauth_as_token_store_writes_total{
  as_cluster="auth-prod",
  operation="revoke",
  outcome="committed"
}
~~~

Không dùng `token`, `token_hash`, `client_secret`, `sub`, email, raw tenant ID hoặc full SQL query làm label. Các ví dụ là custom names; Micrometer exporter có thể normalize tên/suffix khác tùy registry. Test scrape endpoint thực.

## 19. PromQL cho token store: đọc đúng số và đúng mẫu số

Các metric names sau là **ví dụ custom instrumentation**. Trước khi copy PromQL, kiểm tra tên đã xuất bởi Micrometer/PostgreSQL exporter, hậu tố `_total`/`_seconds`, histogram buckets và labels thực trong TSDB.

### 19.1. Token issuance throughput

~~~promql
sum by (as_cluster) (
  rate(oauth_as_token_issuance_total{outcome="committed"}[5m])
)
~~~

Đây là **số token issuance commits/giây**, không phải unique active tokens đang sống. Phải phân biệt `committed` với HTTP token endpoint requests và Client retries, vì một request timeout sau commit có thể làm Client retry theo policy.

### 19.2. Store read rate và errors

~~~promql
sum by (as_cluster, operation) (
  rate(oauth_as_token_store_reads_total[5m])
)
~~~

Nếu metric có `outcome="found"|"not_found"|"technical_error"`, có thể tính error ratio với cùng đơn vị **logical repository reads**:

~~~promql
sum by (as_cluster) (
  rate(oauth_as_token_store_reads_total{outcome="technical_error"}[5m])
)
/
clamp_min(
  sum by (as_cluster) (
    rate(oauth_as_token_store_reads_total[5m])
  ),
  0.000001
)
~~~

Không trộn failed **SQL attempts** với successful **logical operations** trong cùng denominator. Nếu retry repository query được đếm nhiều lần, tên metric phải thể hiện attempts hoặc tạo operation-level counter riêng.

### 19.3. P95 token lookup latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le, as_cluster) (
    rate(oauth_as_token_store_read_duration_seconds_bucket[5m])
  )
)
~~~

Nếu histograms được tạo theo operation, p95 phản ánh repository call; nếu đo DB query physical attempts, sẽ khác. Với native histograms cần query khác. Không lấy trung bình p95 từng pod.

### 19.4. Active share của các kết quả introspection

~~~promql
sum by (as_cluster) (
  rate(oauth_as_introspection_results_total{result="active"}[5m])
)
/
clamp_min(
  sum by (as_cluster) (
    rate(oauth_as_introspection_results_total{result=~"active|inactive"}[5m])
  ),
  0.000001
)
~~~

Chỉ xét responses RFC 7662 đã phân loại Boolean hợp lệ. Khi denominator nhỏ, chart cần **No data/Insufficient samples**; không tự coi 0% là AS outage. Cache TTL thay đổi gây selection bias.

### 19.5. Technical introspection errors

~~~promql
sum by (as_cluster, error_class) (
  rate(oauth_as_introspection_errors_total[5m])
)
~~~

Một AS DB outage có thể làm `error_class="store_unavailable"` tăng, trong khi inactive result không đổi. AS caller 401 authentication failure cũng phải có class riêng.

### 19.6. Cleanup backlog và oldest age

~~~promql
max by (as_cluster) (
  oauth_as_token_expiry_cleanup_backlog
)
~~~

~~~promql
max by (as_cluster) (
  oauth_as_token_cleanup_oldest_age_seconds
)
~~~

Cả hai là **gauges**, không dùng `rate()` cho số bản ghi backlog tức thời nếu chỉ cần current state. Có thể dùng `deriv()`/`delta()` trong phân tích xu hướng phù hợp với scrape quality; không coi backlog=0 khi collector mất dữ liệu.

### 19.7. Connection pool pending

Nếu application xuất gauge custom:

~~~promql
sum by (as_cluster) (
  oauth_as_token_store_pool_pending
)
~~~

Thực tế HikariCP có thể xuất tên khác như `hikaricp_connections_pending`; xác minh exporter và label mapping. Chỉ số pending kéo dài kèm AS introspection latency tăng có thể chỉ pool saturation, dù CPU DB thấp.

### 19.8. Replica lag và write commit duration

~~~promql
max by (as_cluster, replica_role) (
  oauth_as_token_store_replication_lag_seconds
)
~~~

Lag gauge cần có nguồn thời gian/reference rõ, không tự diễn giải “0” khi replica disconnected nhưng exporter stale. Theo dõi scrape health và last update.

### 19.9. Days-to-capacity approximation

Một phép ước lượng vận hành có thể dựa trên disk bytes và growth rate (đơn vị phải nhất quán):

~~~text
days_to_full =
    free_bytes /
    max(positive_growth_bytes_per_day, minimum_stable_growth)
~~~

Đừng tự lập alert dựa một query ngắn khi writes/vacuum/partition drops tạo sawtooth. Dùng window đủ dài, peak factors và safety headroom, kiểm backup/WAL riêng.

### 19.10. Counter resets và failover

Prometheus counters có thể reset khi AS pods restart. Dùng `rate`/`increase`, không lấy raw counter đầu/cuối tùy tiện. Khi AS active region chuyển, dashboards group theo **trusted AS cluster/role** để tránh double-count nhiều replicas. Không dùng untrusted issuer URI từ Client làm label.

## 20. Dashboard token store cho SRE/Identity/Security

### 20.1. Bố cục đề xuất

| Khu vực | Panels | Câu hỏi |
|---|---|---|
| **OAuth demand** | Issuance attempts/commits, introspection requests, revokes. | Lưu lượng nào gây load? |
| **Token-state correctness** | Active/inactive responses, malformed/caller errors, AS inventory age. | AS đang xác minh đúng trạng thái? |
| **Repository reads/writes** | Query rates, p95/p99, errors, timeouts, writes commit. | Store có chịu được traffic? |
| **Database pool** | Active/pending connections, acquire waits, deadlocks. | Threads đang chờ DB? |
| **Storage health** | Disk, row count, index sizes, bloat, WAL/compaction. | Có tăng trưởng vượt capacity? |
| **Cleanup/retention** | Eligible backlog, oldest age, rows deleted/sec, job failures. | Retention có được thực thi? |
| **Consistency** | Replica lag, failover, stale-read canaries, AS cache freshness. | Token state có đồng nhất? |
| **Revocation** | Commits, event backlog, propagation p95/p99/max. | Token revoked bị RS reject trong SLO? |
| **RS integration** | RS cache hit/miss/AS dependency errors, authorization denial. | RS có dùng metadata cũ? |
| **Telemetry** | Scrape up, dropped samples, series cardinality, export lag. | Dashboard có đáng tin? |

### 20.2. Ba tầng nên đặt cạnh nhau

~~~text
Traffic demand:
    Client token issuance, RS bearer requests, AS introspection calls

AS/store performance:
    DB read/write latency, connections, rows, cleanup, replica lag

Security outcomes:
    AS active/inactive, revoke freshness, RS authz denies, fail-closed tests
~~~

Một spike AS DB reads có thể đến từ RS cache eviction, không phải attack vào AS. Một spike AS inactive có thể đến từ Client retry expired tokens, không phải token store outage. Dashboard ghép cả ba tầng giúp giảm false diagnosis.

### 20.3. Deploy/config annotations

- AS code/repository schema migration.
- Index changes, partition maintenance, vacuum/compaction tuning.
- Positive/negative cache TTL, HMAC key version changes.
- DB primary failover và read replica topology changes.
- OAuth Client SDK/token acquisition releases.
- RS introspection callers/secret/cert rotation.
- Token lifetime, retention, grant policy changes.
- Cleanup job batch size/schedule changes.
- AS/RS region expansion và message bus reconfiguration.

### 20.4. Dashboard “active tokens” phải ghi rõ đơn vị

Nên hiển thị:

~~~text
AS active token inventory: 60,000 tokens
  snapshot refreshed: 12s ago
  includes: access-token records only
  excludes: expired/revoked/grant-disabled under configured model

AS active introspection results: 12,000 operations / 5 min
  includes: valid RFC7662 active=true outcomes only
  excludes: RS cache hits and technical errors
~~~

Hai dòng **không so trực tiếp** hoặc cộng lại. Inventory có thể đổi vì issuance/revoke/expiry không phát sinh request.

### 20.5. Dashboard để điều tra tenant cụ thể

Nếu có hàng chục nghìn tenants, **không** gắn raw tenant ID vào mọi Prometheus series. Dùng tier/region/issuer group có cardinality thấp, và restricted audit log/query với tenant ID có ACL khi cần drill-down. Log query phải redact token và kiểm quyền truy cập của người điều tra.

## 21. Alerting, error budget và SLO

### 21.1. Những security invariants quan trọng hơn uptime

| SLO / invariant | Cách đo | Khi vi phạm |
|---|---|---|
| Store lookup availability | % store operations completed trong deadline. | Bảo vệ fail-closed, điều tra DB/pool. |
| Introspection correctness | Không trả active:true cho expired/revoked/wrong-caller token trong approved consistency policy. | Security escalation. |
| Issuance durability | Committed token state có thể introspect theo read-after-write contract. | Investigate primary/replica lag and transaction. |
| Revocation freshness | Commit revoke→last relevant RS reject. | Incident theo data sensitivity nếu quá bound. |
| Cleanup retention | Eligible backlog oldest age trong SLO. | Data/storage operations alert. |
| DB capacity headroom | Days-to-full theo forecast. | Scaling/retention/partition plan. |
| Restore readiness | Backup recoverable trong RTO/RPO. | DR escalation. |
| Observability freshness | Scrapes/reconciliation cập nhật trong SLA. | Đừng coi no data là healthy. |

### 21.2. Technical store error ratio

Nếu mỗi read operation cho đúng một final outcome:

~~~promql
sum by (as_cluster) (
  rate(oauth_as_token_store_reads_total{outcome="technical_error"}[10m])
)
/
clamp_min(
  sum by (as_cluster) (
    rate(oauth_as_token_store_reads_total[10m])
  ), 0.000001
)
~~~

Cần thêm min volume và `for` duration. Threshold như 1%/10 phút chỉ để minh họa, không phải giá trị RFC hay SLO mặc định.

### 21.3. Pool pending spike

Một pending-connection gauge cao kéo dài có thể cảnh báo trước HTTP 503. Alert nên correlate with connection acquire timeout count, introspection latency và DB max connections. Không tự nâng pool size khi DB đã quá tải; tổng tất cả AS pods có thể vượt DB budget.

### 21.4. Cleanup oldest age vượt retention SLO

Giả sử policy yêu cầu eligible rows được cleanup trong 24 giờ. Alert nếu oldest eligible age vượt budget **và** job success gần nhất quá cũ. Nhưng rows đang legal hold hoặc retained-by-policy phải **không bị tính là eligible**, tránh alert thúc ép xóa sai dữ liệu.

### 21.5. Issuance commit failure

Nếu AS bắt đầu trả `invalid_grant` cho mọi issuance do DB commit timeout, cần phân biệt:

- Legitimate `invalid_grant` do OAuth authorization code dùng lại/expired.
- DB `persist_failed/timeout` technical failure.
- Rate-limit overload hoặc Client secret rotation.
- Refresh token family reuse detection policy.

Không trộn “Client grant denied” và “AS storage failure” trong một generic failure counter.

### 21.6. Revoke SLO violation

Alert dựa synthetic canary/audit đo từ commit tới **last relevant RS reject**. Nếu Event bus lag hoặc replica lag cao nhưng RS đã từ chối token theo fresh introspection, đó là risk signal; vẫn cần đo actual security effect. Không đưa token IDs vào public histogram labels.

### 21.7. Inventory gauge stale

Nếu gauge AS active token inventory không được refresh trong 10 phút, báo **stale inventory** thay vì đột ngột báo zero active tokens. Dùng last-refresh timestamp và collector health; nếu projection fail/reconcile mismatch, không đưa số cũ như realtime.

### 21.8. No-data vs zero errors

Một chart error count=0 có thể vì:

- Hệ thống idle.
- AS caches giảm DB calls.
- Metrics exporter/collector chết.
- Query label rename/deployment mới.
- AS region failover sang cluster không có scrape.

Cần monitoring endpoint health, ingestion lag, sample volume và expected traffic correlation; không dùng metric không có mẫu làm bằng chứng hệ thống khỏe.

## 22. Backup, restore và disaster recovery cho token store

### 22.1. Khôi phục DB có thể làm “hồi sinh” token revoked

Một tình huống:

~~~text
T0: Backup captures Token O as active.
T1: AS commits revoke Token O.
T2: Primary DB corrupted.
T3: Restore from backup at T0 without replay revoke log.
T4: AS introspects Token O -> active again.
~~~

Đây là **security regression** rất nghiêm trọng. Backup/restore plan phải bảo vệ revocation state và key/grant consistency theo RPO, có khả năng replay authoritative log hoặc invalidate/reissue tokens khi không thể bảo đảm state.

### 22.2. RPO/RTO không tự chứng minh revoke correctness

- **RPO**: mức mất dữ liệu tối đa có thể chấp nhận sau restore.
- **RTO**: thời gian phục hồi dịch vụ.
- Security requirement riêng: không chấp nhận token đã revoked hoặc không chắc trạng thái theo policy.
- AS token issuance/revoke event log phải có durability/retention phù hợp.
- HMAC key versions/secret manager state phải restore đúng để lookup token issued trước disaster.

Nếu không thể bảo đảm revoke log completeness, có thể phải dùng conservative invalidation/re-authentication strategy theo AS design, **không** đơn giản cho tất cả backup token rows active.

### 22.3. DR drills kiểm tra gì?

1. Restore từ encrypted backup có kiểm quyền.
2. Verify schema/indexes, token fingerprint key versions.
3. Reconcile issuance/revoke/expiry/grant state tới authoritative checkpoint.
4. Introspect token active test fixture: kết quả đúng aud/scope/exp.
5. Introspect token revoked trước disaster: vẫn `active:false`.
6. Introspect token expired: `active:false`.
7. Disable Client/tenant fixture: tokens không được cấp quyền.
8. Verify replica consistency/failover state.
9. Verify RS caches không dùng stale pre-disaster metadata beyond approved TTL.
10. Đo RTO/RPO, restore checksums, audit access và traffic ramp.
11. Test AS unable to verify: RS fail closed.
12. Confirm backup copy deletion/retention, no raw token leak.

### 22.4. Encryption và key recovery

Nếu token store hoặc HMAC fingerprints phụ thuộc KMS keys, backup restore phải đảm bảo key recovery/rotation policy. Mất HMAC key có thể khiến token đang active không lookup được; khôi phục một key cũ không kiểm soát có thể làm accept stale token. Key lineage và versioning phải có audit, RBAC, security review và test cross-region.

### 22.5. Thử nghiệm restoration không lấy production bearer

Dùng synthetic test tokens, staging AS/DB và dữ liệu giả/ẩn danh để kiểm. Nếu cần production DR drill, tuân change control và không trích xuất raw user tokens vào test fixtures hoặc báo cáo.

## 23. Case study A: cleanup backlog làm token store gần đầy

### 23.1. Bối cảnh

AS cấp opaque access tokens cho nhiều Client, retention bảy ngày sau expiry, cleanup worker xóa các rows đủ điều kiện. Một deploy thay đổi index khiến cleanup chậm.

~~~text
Ngày 1: issue rate = 150 tokens/sec
        cleanup rate = 145 records/sec
Ngày 3: issue rate = 150 tokens/sec
        cleanup rate = 75 records/sec
Ngày 5: disk utilization = 85%
        expired eligible backlog = 30 million rows
        oldest eligible age = 48 hours
~~~

Đây là số minh họa. Hàng chục triệu stored records **không có nghĩa** hàng chục triệu active tokens.

### 23.2. Dashboard sai ngữ nghĩa

~~~text
Stored token rows: 120,000,000
Active tokens:     120,000,000 (incorrect label)
~~~

Đội vận hành tưởng 120 triệu access tokens đang còn sống, trong khi phần lớn là expired/retained. Đồng thời alert “deleted rows count đang tăng” vẫn xanh, dù **cleanup throughput thấp hơn eligible arrival rate** và backlog tiếp tục tăng.

### 23.3. Điều tra root cause

1. Kiểm `cleanup_eligible_rows_estimate` và oldest eligible age, không chỉ deleted total.
2. So token issue rate với cleanup rate.
3. Kiểm query plan/index health/statistics cho retention cutoff.
4. Đo lock wait, batch duration, WAL và vacuum lag.
5. Kiểm AS introspection p95/p99 trong lúc cleanup.
6. Kiểm UTC/timezone/cutoff boundary, legal hold exclusions.
7. Kiểm deployment partition/index/worker concurrency.
8. Dự báo table/index growth và days-to-full.

### 23.4. Backlog growth

~~~text
Issue = 150 rows/sec
Cleanup = 75 eligible rows/sec
Net steady backlog growth ≈ 75 rows/sec
Per day ≈ 75 * 86,400 = 6,480,000 rows
~~~

Nếu mỗi row + index khoảng 600 bytes, backlog tăng ≈3,89 GB/ngày logical chưa kể WAL/replication/bloat.

### 23.5. Cách xử lý

- Tối ưu query/index/partition theo workload, đo trước/sau.
- Batch throttling/concurrency để không làm AS introspection timeout.
- Tăng storage/DB resources có kế hoạch nếu cần.
- Kiểm data retention, không xóa active token hay legal holds để giảm disk nhanh.
- Duy trì AS/RS fail closed khi store thực sự không xác minh được token.
- Theo dõi backlog slope, oldest age và headroom sau thay đổi.

### 23.6. Regression tests

- Eligible rows được xóa; active/legal-hold rows còn nguyên.
- Tại `expires_at == retention_cutoff` hành vi đúng boundary policy.
- Cleanup job idempotent và không giữ long locks quá budget.
- AS introspection healthy khi cleanup chạy.
- Backlog giảm và disk/index growth về mức dự kiến.

**Bài học:** Token store row count khác active token inventory. Phải đo retention eligibility, cleanup throughput, backlog tuổi lớn nhất và physical storage overhead.

## 24. Case study B: read replica trễ trả active sau revoke

### 24.1. Timeline

AS có Primary P và Replica R2; để giảm latency, AS region R2 phục vụ introspection bằng read replica:

~~~text
10:00:00  Token O active on P and replicas.
10:00:05  P commits revoke Token O.
10:00:06  Replica R1 applied revoke.
10:00:07  Replica R2 still 15 seconds behind.
10:00:08  AS R2 introspects O -> active:true (stale).
10:00:09  RS caches metadata active for 20 seconds.
10:00:22  R2 receives revoke update.
10:00:29  RS cache expires, AS returns active:false.
~~~

AS/DB vẫn trả HTTP 200 với latency tốt nhưng **security freshness có thể vi phạm** nếu SLO chỉ cho phép 10 giây.

### 24.2. Vì sao DB health không đủ?

- R2 vẫn online, CPU/disk/queries bình thường.
- `replication_lag_seconds` tăng rõ trên R2.
- Revoke commit xảy ra trên P, nhưng AS R2 vẫn có thể trả active:true.
- RS cache hit_positive tiếp tục cho đến expiry/invalidation.
- Revocation commit→last RS reject vượt approved bound.

### 24.3. Chỉ giảm RS TTL chưa giải quyết gốc

Giảm RS cache TTL 20s xuống 2s có thể khiến RS hỏi AS R2 nhiều lần trong 15s lag và vẫn nhận active:true. Phải sửa **source consistency/routing policy, AS cache, event invalidation hoặc replica SLO**, không chỉ cache TTL RS.

### 24.4. Test tái hiện

1. Primary stub trả active:false sau revoke.
2. Replica stub cố ý trả active:true trong 15s fake time.
3. RS introspects theo region và cache metadata, đo revoke SLO.
4. Khi replica lag vượt threshold, test policy fallback strong read hoặc fail closed.
5. Gửi invalidate event, bảo đảm in-flight active response không repopulate stale cache.
6. Test wrong audience/scope/tenant vẫn deny dù metadata cached active.
7. Failover primary, xác minh revoked token không revive.
8. Không log Token O thật; dùng synthetic token/correlation ở restricted audit.

**Bài học:** Revocation freshness gồm AS token store consistency và RS cache TTL. Phải đo end-to-end, không chỉ database uptime.

## 25. Case study C: restore backup làm token đã revoke sống lại

### 25.1. Timeline

~~~text
09:00  Backup chứa Token O active.
09:10  AS commits revoke Token O.
09:30  Token-store primary failure.
09:40  Restore backup 09:00 mà không replay revoke log.
09:45  AS introspects Token O -> active:true (WRONG).
~~~

Nếu token chưa exp, Client/attacker còn token có thể replay. Nếu token đã exp, expiry có thể bảo vệ nhưng không thể dựa vào điều đó để miễn phục hồi revoke state.

### 25.2. Health metrics có thể xanh nhưng security sai

DB up; query p95 và connection pool trở lại bình thường; AS HTTP introspection 200. Tuy nhiên **revoked token được trả active**. Healthcheck chỉ đo availability không phát hiện data correctness regression.

### 25.3. Root cause

- Backup RPO cho phép mất revoke commit.
- Outbox/WAL/CDC chưa replay tới authoritative checkpoint.
- AS route traffic trước khi verify token/grant state.
- HMAC keys/issuer registry có thể stale sau restore.
- RS caches có thể giữ metadata trước disaster.

### 25.4. Recovery an toàn

1. Hạn chế mở AS traffic tới khi state được kiểm chứng.
2. Verify backup integrity/schema/key versions.
3. Replay authoritative revoke/issuance/grant log nếu có.
4. Reconcile expiry/client/tenant state tới checkpoint.
5. Test token revoked trước disaster vẫn active:false.
6. Test token issued trước disaster đúng AS contract.
7. Test disabled client/tenant/grant không tạo active.
8. Invalidate/limit RS caches theo policy.
9. Nếu không đủ revoke evidence, chọn conservative recovery như invalidate impacted token families/re-authenticate theo security incident plan.
10. Ramp traffic khi correctness và availability SLO đều đạt.

### 25.5. DR acceptance tests

| Token fixture | Expected after restore |
|---|---|
| Issued trước backup, chưa revoke, còn exp | Active nếu grant/client/tenant policies còn đúng. |
| Revoked sau backup, trước disaster | **Inactive**, không revive. |
| Expired trước restore | **Inactive** dù row vẫn còn. |
| Tenant disabled sau backup | Không cấp quyền tenant. |
| Client registration disabled | Theo AS active predicate, không default active. |
| Token của issuer khác | Không nhận như token của current issuer. |
| Old HMAC key version | Lookup theo rotation plan, không trả token sai. |
| Store state unknown/incomplete | Fail closed theo conservative recovery contract. |

**Bài học:** DR đạt RTO nhưng làm revoked token active lại là khôi phục thất bại về bảo mật. Reconcile authoritative token state quan trọng ngang uptime.

## 26. Ma trận kiểm thử vận hành token store

**Cách đọc:** Các test cases dùng AS/RS/DB fixtures giả lập và ngưỡng từ threat model/SLO của dự án, không yêu cầu chạy trên production token store. AS `active:true/false` chỉ được ghi khi có RFC 7662 response hợp lệ. Một security acceptance test đạt khi **không cấp quyền trái issuer/audience/scope/tenant/exp/revoke policy**, kể cả trong lỗi dependency.

### 26.1. Issuance và token identity

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **TS001** | Tạo token có entropy đủ theo generator policy. | Unique/unpredictable; no raw token in logs. |
| **TS002** | Client Credentials issue thành công. | Token state commit trước response theo AS durability contract. |
| **TS003** | Authorization Code grant hợp lệ. | Grant/client binding, scope/audience đúng. |
| **TS004** | OAuth token issuance invalid client. | Rejected grant, không ghi store technical error. |
| **TS005** | DB insert timeout trước commit. | Không trả uncommitted token; technical failure. |
| **TS006** | DB commit thành công nhưng HTTP response mất. | Retry/idempotency policy đúng, không tạo unauthorized token. |
| **TS007** | Unique token identity collision giả lập. | Constraint/error path an toàn, không overwrite token khác. |
| **TS008** | HMAC fingerprint full-token lookup. | Stable key đúng issuer/key version; no raw token stored. |
| **TS009** | Token bytes case khác nhau. | Không lowercase/trim, không map sai. |
| **TS010** | Token prefix trùng nhau. | Không prefix lookup/collision acceptance. |
| **TS011** | Two issuers issue same opaque bytes. | Namespaced state lookup, không cross-issuer. |
| **TS012** | HMAC key rotate N→N+1. | Existing active tokens tra được theo plan hoặc bị revoke có chủ ý. |
| **TS013** | HMAC key mất khi AS restart. | Không default accept/fail-open, alert key recovery issue. |
| **TS014** | Client disabled sau issuance. | Active predicate theo AS policy, test immediate/bounded effect. |
| **TS015** | Grant revoked ảnh hưởng multiple tokens. | Không bỏ grant policy khi row vẫn ISSUED. |
| **TS016** | Tenant offboarding. | Tokens bị deny đúng tenant policy. |
| **TS017** | Refresh token được gửi làm Bearer đến RS. | Token type policy reject; không coi access token. |
| **TS018** | AS token record thiếu exp dù AS contract yêu cầu. | Reject malformed/unknown, không infinite lifetime. |
| **TS019** | Exp Unix seconds vs milliseconds. | Timestamp parse đúng unit và boundary. |
| **TS020** | AS caller không có quyền introspect token. | Response privacy policy phù hợp; không leak token state. |

### 26.2. Introspection và phân loại kết quả

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **TS021** | Store record active, aud/scope hợp lệ. | AS HTTP 200 active:true, RS vẫn check policy. |
| **TS022** | Store record revoked. | AS HTTP 200 active:false. |
| **TS023** | Store record expired. | AS HTTP 200 active:false. |
| **TS024** | Token không tồn tại trong consistent lookup. | AS active:false, không expose existence details. |
| **TS025** | Caller được xác thực nhưng không được xem token. | Active:false hoặc AS policy response, không leak metadata. |
| **TS026** | AS HTTP 200 active:"true" String. | Malformed contract, không cache/đếm active. |
| **TS027** | AS HTTP 200 thiếu active. | Malformed response, không coi inactive. |
| **TS028** | AS HTTP 401 do RS caller secret sai. | Caller auth error, không token inactive. |
| **TS029** | AS HTTP 429. | Rate limiting, bounded retry/backoff. |
| **TS030** | AS HTTP 503 khi store down. | Technical failure; RS fail closed khi không fresh cache. |
| **TS031** | DB pool exhausted trong introspection. | Technical store error, không trả active:false giả. |
| **TS032** | Token lookup timeout. | Error class timeout, không tạo principal. |
| **TS033** | Token row corrupted. | Data integrity error, fail closed. |
| **TS034** | RS request thiếu Bearer. | Local 401 challenge; AS/store zero calls. |
| **TS035** | RS token active nhưng sai audience. | RS deny; AS active counter có thể tăng. |
| **TS036** | RS token active nhưng thiếu scope. | RS 403 insufficient_scope theo Bearer contract. |
| **TS037** | RS token active nhưng object/tenant sai. | Domain deny, không biến thành active:false. |
| **TS038** | AS valid inactive response under token guessing flood. | Không tính breaker technical error. |
| **TS039** | AS local cache hit. | Store read count không tăng; AS response count theo operation. |
| **TS040** | AS cache expired và store timeout. | Technical error; không reuse stale vô hạn. |

### 26.3. Expiration, cleanup, index và capacity

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **TS041** | now < expires_at. | Temporal policy có thể active nếu các điều kiện khác đạt. |
| **TS042** | now == expires_at. | Expired theo contract. |
| **TS043** | now > expires_at. | Không active dù row còn retained. |
| **TS044** | Clock jumps backward. | Không hồi sinh token/expiry policy bị vi phạm. |
| **TS045** | Cleanup cutoff ở UTC boundary. | Không xóa active/within-retention rows. |
| **TS046** | Cleanup job chạy lặp same eligible set. | Idempotent, không crash/corrupt state. |
| **TS047** | Legal hold records trong cleanup batch. | Không bị xóa trước khi hold release. |
| **TS048** | Cleanup worker crash giữa transaction. | Commit/rollback rõ, retry an toàn. |
| **TS049** | Cleanup batch khóa lookup rows lâu. | Alert lock/latency, throttling policy. |
| **TS050** | Cleanup backlog grow > issuance delta. | Capacity alert trước days-to-full. |
| **TS051** | Cleanup metrics deleted rows tăng nhưng oldest age tăng. | Monitoring phát hiện backlog vẫn xấu đi. |
| **TS052** | Stored rows gồm expired/revoked. | Active inventory không bằng row count. |
| **TS053** | Active inventory projection thiếu expiration events. | Reconciliation phát hiện overcount. |
| **TS054** | Inventory snapshot stale. | Last-refresh gauge/alert, không hiển thị realtime giả. |
| **TS055** | Token-store lookup không dùng unique index. | Query plan regression test/capacity alert. |
| **TS056** | Index bị tạo trùng unique constraint. | Migration review tránh write overhead. |
| **TS057** | Partition cleanup drop với một active/legal-hold row. | Reject unsafe partition drop. |
| **TS058** | Partition prune không dùng trong fingerprint lookup. | Performance test phát hiện scans nhiều partitions. |
| **TS059** | Index/table bloat tăng sau retention delete. | Maintenance/capacity alert. |
| **TS060** | Insert 100/s, cleanup 70/s trong nhiều ngày. | Forecast backlog +30/s/days-to-full. |

### 26.4. Pool, transaction và replication

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **TS061** | 20 pods × 30 connections > DB budget. | Capacity validation và pool throttle. |
| **TS062** | DB CPU thấp nhưng acquire wait tăng. | Pool saturation được phát hiện. |
| **TS063** | Deadlock trong revoke transaction. | Bounded retry/idempotency; no false success. |
| **TS064** | AS emit revoke event trước commit. | Test phát hiện ordering inconsistency. |
| **TS065** | DB commit revoke nhưng publish event fail. | Outbox retry/invalidation lag alert. |
| **TS066** | Revoke event duplicate/out-of-order. | Idempotent/versioned processing. |
| **TS067** | In-flight active read tới sau revoke event. | Generation/CAS fencing chống stale repopulation. |
| **TS068** | Read replica lag 15s sau revoke. | Security SLO test phát hiện stale active. |
| **TS069** | AS route sensitive read tới stale replica. | Strong read/fail-closed/bounded stale policy. |
| **TS070** | AS primary failover sau revoke. | Revoked token không revive. |
| **TS071** | Token vừa issued chưa visible ở read replica. | Read-after-write contract và monitoring. |
| **TS072** | Multiple AS regions có HMAC key version khác nhau. | No wrong-token mapping, rotation alert. |
| **TS073** | RS cache còn active sau AS revoke. | Lag bounded, đo last-reject SLO. |
| **TS074** | RS L1/L2 cache promotion reset TTL. | Test phát hiện extended active beyond approved bound. |
| **TS075** | AS replica healthy HTTP 200 nhưng state stale. | Consistency alert, không coi healthy=correct. |
| **TS076** | Outage AS + cache miss tại RS. | Fail closed, technical error classification. |
| **TS077** | Outage AS + fresh RS cache hit. | Chỉ dùng trong approved TTL/exp và policy checks. |
| **TS078** | AS caller HTTP 401 do secret rotation. | Caller error riêng, không negative-cache token. |
| **TS079** | Mass token issuance sau failover. | Bounded retries, duplicate prevention theo grant. |
| **TS080** | Recovery stampede sau AS/pool outage. | Backpressure/coalescing, AS capacity không bị phá. |

### 26.5. Security, observability và DR

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **TS081** | Raw Bearer token bị ghi SQL bindings. | Security test FAIL, source redaction. |
| **TS082** | Raw token xuất trong APM span. | Security test FAIL, collector/source remediation. |
| **TS083** | HMAC fingerprint thành metric label per token. | Cardinality/privacy test FAIL. |
| **TS084** | Client secret trong AS caller auth log. | Security leak escalation, rotate theo policy. |
| **TS085** | Untrusted admin có quyền export token store. | RBAC/audit test FAIL. |
| **TS086** | Backup không encrypted/ACL. | DR security test FAIL. |
| **TS087** | Alert webhook chứa token value. | Privacy regression; no credential exports. |
| **TS088** | Tracing baggage mang access token. | Reject, không propagate credential. |
| **TS089** | 10.000 random fake tokens tạo per-token series. | Metrics cardinality bounded. |
| **TS090** | Collector down, token-store metrics bằng zero. | Telemetry-health alert, không báo “AS healthy”. |
| **TS091** | SQL slow log chứa query param fingerprint nhạy cảm. | Secure access/redaction/retention review. |
| **TS092** | Admin bulk revoke không có audit. | Security governance test FAIL. |
| **TS093** | Restore backup trước revoke không replay log. | Revoked token vẫn inactive; otherwise DR FAIL. |
| **TS094** | Restore schema HMAC key version mismatch. | Safe lookup/fail closed theo rotation contract. |
| **TS095** | Restore expired token row. | AS trả active:false. |
| **TS096** | Restore client/tenant disable state không đồng bộ. | Tokens không được default active. |
| **TS097** | RPO/RTO đạt nhưng revoked token accepted. | Security recovery FAIL. |
| **TS098** | Synthetic revoke canary ở 2 regions. | Last relevant RS reject trong approved SLO. |
| **TS099** | Spring observed repository returns Optional row found but revoked. | Không ghi AS active chỉ từ found. |
| **TS100** | Prometheus counter reset sau AS restart. | Rate/increase và label handling đúng. |
| **TS101** | SQL store error nhưng code trả active:false. | Regression test FAIL; classify technical. |
| **TS102** | Cache TTL đổi và AS active results giảm. | Dashboard annotation/cross-stage interpretation. |
| **TS103** | AS active-token inventory gauge từ replicas bị cộng trùng. | Dedup/ownership/freshness validation. |
| **TS104** | Missing Bearer trên protected route trong DB outage. | RS trả local 401; store không bị gọi. |

### 26.6. Tiêu chí nghiệm thu tổng thể

Một bộ kiểm thử được xem là đạt khi:

- **Active predicate và expiry/revoke/grant/client/tenant/caller visibility** được áp dụng theo AS contract.
- DB failures, AS caller errors và malformed outcomes **không** bị đo/diễn giải như token inactive.
- Token-store growth, query plan, cleanup, pool/locks và replica lag có tín hiệu định lượng đủ để phát hiện trước sự cố.
- Revocation freshness SLO đo end-to-end, failover/restore không làm token revoked sống lại.
- Cache ở AS/RS không dùng stale evidence vượt approved TTL/exp/policy.
- Không có raw Bearer, RS caller secret, user PII hoặc per-token high-cardinality metric labels.
- Thử nghiệm bằng fake tokens/test environment; thay đổi cleanup/migrations/DR được kiểm soát.
- Security correctness được chứng minh bằng test actual token/RS outcomes, **không chỉ** metrics đẹp.

## 27. Runbook xử lý sự cố token store

### 27.1. Phân loại trước khi xử lý

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
|---|---|---|
| AS introspection p99 tăng, DB CPU thấp. | Pool acquire wait, network, locks. | Pool pending và DB connection use. |
| Token issuance HTTP 5xx tăng. | Write timeout, disk full, deadlock. | Commit errors, disk/WAL, retry budgets. |
| Token vừa issued bị AS báo inactive. | Read replica lag, HMAC key drift, commit ordering. | Read-after-write canary/replica lag. |
| Token revoked vẫn được RS accept. | Replica stale, AS/RS cache TTL, event lost hoặc restore. | Revoke commit→last RS reject. |
| Stored rows tăng, active inventory ổn định. | Cleanup backlog/retention tăng. | Eligible rows, oldest age, cleanup throughput. |
| Disk full dù cleanup xóa rows. | WAL, index bloat, vacuum/compaction. | Physical storage breakdown. |
| AS caller 401 tăng. | RS introspection secret/cert rotation sai. | Caller auth config per region. |
| RS báo invalid_token khi DB down. | Code gộp dependency thành inactive. | Outcome classifier/negative cache. |
| Một region active:true, vùng khác inactive. | AS replica lag, issuer/policy drift. | State version và replica apply lag. |
| Metric active=0, AS vẫn phục vụ. | Exporter/collector/query label lỗi. | Scrape health và ingestion freshness. |
| Role/tenant bị disable nhưng tokens vẫn active. | AS predicate bỏ grant/tenant state hoặc cache stale. | Policy evaluator/invalidation. |
| Sau restore, token revoked sống lại. | Backup rollback/revoke log chưa replay. | Security escalation ngay. |

### 27.2. Quy trình điều tra 18 bước

1. **Khoanh vùng:** AS cluster/issuer, RS/Client, regions, thời điểm bắt đầu và release liên quan.
2. **Kiểm telemetry:** Prometheus scrape/exporter/collector freshness, tránh coi no data là zero errors.
3. **Phân loại lỗi:** Issuance, introspection, revoke, cleanup, replica, key/secret, cache hoặc domain authorization.
4. **Phân biệt HTTP semantics:** 200 active/false khác AS caller 401/429/5xx/timeout, khác RS 401.
5. **Kiểm DB pool:** Active/idle/pending connections và acquire timeout, tổng connections tất cả AS pods.
6. **Kiểm query:** Exact fingerprint lookup plan, p95/p99, index bloat, slow joins, pool wait.
7. **Kiểm writes:** Issuance/revoke commit, locks, deadlocks, WAL và retry amplification.
8. **Kiểm capacity:** Table/index/backup/WAL bytes, cleanup backlog, days-to-full.
9. **Kiểm retention:** UTC cutoff, legal holds, oldest eligible age, batch schedule/last success.
10. **Kiểm HMAC key versions:** Có drift giữa AS pods/regions làm token lookup not_found sai không?
11. **Kiểm replica:** Primary/replay lag, read-after-write/revoke visibility, failover topology.
12. **Kiểm AS/RS caches:** TTL/exp, negative caching errors, invalidation/fencing.
13. **Kiểm policy:** Grant/client/subject/tenant state, scope/audience và token type.
14. **Chạy canary:** Valid, expired, revoked, wrong aud, wrong scope, AS outage và no-Bearer.
15. **Xác nhận fail closed:** Không có default principal/permitAll khi thiếu authoritative evidence.
16. **Khắc phục:** DB scaling, query/index fix, cleanup tuning, key rotation, routing, event replay theo root cause.
17. **Quan sát sau sửa:** Latency, commits, revoke freshness, AS errors, Client retry volume.
18. **Post-incident:** Security impact, RPO/RTO, regression tests, dashboard annotations và owners.

### 27.3. Khi DB gần đầy

- Dự báo days-to-full từ growth trend, không chỉ free bytes.
- Tách table/index bloat, WAL, backup temp và replica slots.
- Kiểm rows **eligible** cleanup, không xóa active/legal holds.
- Tăng batch throughput có kiểm soát, đo AS latency và replica lag khi dọn.
- Scale storage/IO hoặc tối ưu partition strategy sau review.
- Không tăng token lifetime hoặc bỏ introspection chỉ để giảm tải DB.

### 27.4. Khi introspection timeout hàng loạt

1. Kiểm requests có Bearer thực; no-header requests không cần AS.
2. Kiểm AS caller auth, HTTP errors, pool waits, locks và network.
3. Kiểm RS cache miss waves, retries và deploy mới.
4. Bounded retries/bulkhead; không cache timeout như inactive.
5. Fresh RS cache có thể dùng trong approved TTL/exp/policy, không stale indefinitely.
6. Cache miss/expired phải fail closed khi AS không xác minh được.
7. Sau sửa, canary expired/revoked/wrong audience không được accept.

### 27.5. Khi revoke chưa lan tới RS

- Lấy AS authoritative revoke commit timestamp.
- Kiểm AS replica stale reads/local cache, outbox/event lag.
- Kiểm RS cache TTL và invalidation generation.
- Kiểm in-flight active response repopulation race.
- Đo **last relevant RS reject** không chỉ first deny.
- Nếu vượt SLO, escalate security theo sensitivity, cân nhắc cache bypass/targeted invalidation theo change control.
- Không paste raw token vào incident ticket.

### 27.6. Khi HMAC rotation gây false inactive

- Đối chiếu HMAC key versions tại AS pods, regions, KMS và backups.
- Kiểm tokens issued bằng key N còn lookup được sau rollout key N+1.
- Không fallback raw-token prefix lookup hoặc default active.
- Canary tokens trước và sau rotation.
- Verify migration, dual-read nếu được thiết kế, rollback và key revocation.
- Đo store not_found vs real expired/revoked qua restricted diagnostics.

### 27.7. Khi cleanup có nguy cơ xóa sai rows

Dừng hoặc giới hạn job theo on-call procedure nếu thấy:

- Active/within-retention rows hoặc legal holds bị chọn.
- Cutoff UTC/time unit bug.
- Partition drop chứa active tokens.
- Grant/audit references bị xóa ngoài policy.
- AS introspection false inactive sau cleanup rollout.

Recovery từ backups cần **reconcile revoke state**, không làm token revoked hồi sinh.

### 27.8. Khi lộ token/Client secret trong telemetry

1. Ngừng capture mới ở ORM/SQL logs, HTTP instrumentation, metrics labels.
2. Xác định copies trong queues, collector, TSDB, snapshots, backups và alert webhooks.
3. Đánh giá token audience/lifetime/replay risk; kiểm caller secret exposure.
4. Revoke/rotate impacted credentials theo incident policy.
5. Đo revoke propagation, không coi DB commit là RS đã deny.
6. Bảo toàn evidence có ACL, không paste raw token vào chat/ticket.
7. Source minimization/redaction và regression tests.
8. Đánh giá privacy/legal notification requirements theo bằng chứng.

### 27.9. Sau khi AS phục hồi

~~~text
New issued test token -> introspection active:true đúng grant/aud/scope
Revoked test token -> active:false
Expired test token -> active:false
Wrong issuer token -> no cross-issuer acceptance
Bad AS caller credential -> caller auth failure
AS store unavailable -> technical error, no default active
RS missing Bearer -> local 401, zero AS token lookup
~~~

Chỉ mở traffic dần khi DB/AS latency, replica consistency, cache invalidation và security canaries đạt; theo dõi recovery stampede, cleanup và Client retries.

## 28. Checklist triển khai và vận hành token store

### 28.1. Nguồn sự thật và active predicate

- [ ] AS authoritative store hoặc state service được xác định rõ.
- [ ] Token store, grant/session store, RS introspection cache và Client cache không bị nhầm.
- [ ] `active` predicate có expiry/revocation và các grant/client/tenant policies theo AS contract.
- [ ] RFC 7662 introspection caller authentication/authorization được kiểm tra trước token lookup.
- [ ] Token type và issuer namespace ràng buộc đúng.
- [ ] Token lookup bằng full fingerprint/HMAC; không prefix, không subject-only.
- [ ] Generation dùng high-entropy CSPRNG; token có scope/audience/expiry đúng grant.
- [ ] Store commit/durability trước token issuance response theo hợp đồng.
- [ ] AS HTTP 200 active:false khác AS technical failures và RS errors.
- [ ] No-Bearer request không tạo token-store lookup.
- [ ] Metadata `exp`, `aud`, `scope` được phát đúng trusted profile để RS validate.
- [ ] RS token-active introspection không bỏ object/sender/tenant authorization.

### 28.2. Capacity và physical storage

- [ ] Total rows, active inventory và retention-eligible cleanup backlog được đo riêng.
- [ ] Active inventory không được lấy trực tiếp từ introspection response counter.
- [ ] Expired rows retained theo policy không bị gộp vào active count.
- [ ] Inventory snapshot có last-refresh timestamp, reconciliation và lag.
- [ ] Table/index bytes, bloat, WAL, disk headroom được đo.
- [ ] Query lookup đúng index/partition strategy, query plan được benchmark.
- [ ] DB read/write p95/p99, pool acquire, lock wait và deadlocks được giám sát.
- [ ] Sum pool sizes của mọi AS pods/workers nằm trong DB connection budget.
- [ ] Cleanup eligible throughput bắt kịp lifecycle arrival trong steady state.
- [ ] Retention cutoff, legal holds, foreign keys và privacy deletion được tôn trọng.
- [ ] Days-to-full forecast tính peak traffic/replication/backups/headroom.
- [ ] Migration/partition maintenance có canary/rollback và không tạo long locks.

### 28.3. Revocation và state consistency

- [ ] Revoke HTTP request và authoritative revoke commit đo riêng.
- [ ] Event/outbox/CDC delivery idempotent, versioned và có backlog metrics.
- [ ] Read replica apply lag và read-after-write/revoke consistency được đo.
- [ ] AS local cache và RS positive cache có TTL/exp/invalidation bounds.
- [ ] In-flight stale active response không repopulate cache sau revoke.
- [ ] Đo revoke commit→last relevant RS reject SLO, không chỉ AS commit.
- [ ] Disable grant/client/tenant làm tokens bị xử lý đúng AS predicate.
- [ ] AS failover không làm revoked token revive.
- [ ] New issued token có khả năng introspect theo read-after-write contract.
- [ ] Multi-region/issuer routing không trộn token state namespace.
- [ ] Clock UTC/time units/exp equality boundary được test.

### 28.4. Reliability và lỗi dependency

- [ ] Store lookup timeout/pool exhausted được phân loại technical, không `active:false`.
- [ ] AS caller 401 do RS secret sai không làm token negative-cache.
- [ ] Rate limiting/backoff/circuit breaker không xem valid inactive là technical failure.
- [ ] Retries/DB transaction replays có bounded budgets và idempotency.
- [ ] RS cache miss/expired + AS unavailable phải fail closed.
- [ ] RS fresh cached metadata vẫn check aud/scope/tenant/exp/object.
- [ ] AS cache stale/RS cache TTL reset không làm kéo dài revoke vượt SLO.
- [ ] Có endpoint/metric telemetry health để phân biệt no data và zero errors.
- [ ] Security canaries gồm active, expired, revoked, wrong audience, missing scope, caller auth error, AS outage.
- [ ] Không dùng `permitAll` hay default principal làm fallback khi store down.

### 28.5. Security và privacy

- [ ] Raw access/refresh tokens không được ghi trong SQL/ORM/HTTP/trace/metrics.
- [ ] Token fingerprint/HMAC secret không nằm trong public metrics labels.
- [ ] DB users least privilege, TLS/encryption và backup ACL theo policy.
- [ ] AS introspection caller secrets/certs quản lý bằng secret manager/KMS, rotate được.
- [ ] Log request body của OAuth introspection được redact tại source.
- [ ] Không lưu full user PII/permissions JSON nếu không cần.
- [ ] Metrics labels từ trusted configured enums, không dynamic token/tenant values.
- [ ] Security audit riêng cho admin exports, bulk revoke và key rotation.
- [ ] Alert webhooks/incident tickets không chứa secrets.
- [ ] HMAC key rotation/migration có test token cũ và token mới.
- [ ] Backup encrypted, versioned, retention/deletion/audit controls được áp dụng.
- [ ] High-cardinality token guessing flood không làm TSDB/cache vượt resource budget.

### 28.6. Backup/restore và release gates

- [ ] Backups phục hồi được với schema/index/key versions đúng.
- [ ] Có RPO/RTO được phê duyệt, kiểm bằng DR drill.
- [ ] Revoke/grant/tenant state sau snapshot được replay/reconciled an toàn.
- [ ] Token revoked trước disaster vẫn inactive sau restore.
- [ ] Expired tokens không revive khi backup cũ được mount.
- [ ] Uncertain store state dẫn tới conservative/fail-closed recovery.
- [ ] AS/RS caches được invalidate hoặc giới hạn TTL trong restore/failover.
- [ ] Canary traffic ramp sau restore và schema migrations.
- [ ] Token-store incidents có runbook, on-call owner, security escalation.
- [ ] Metrics/capacity/replica/backlog/AS caller error dashboards có deployment annotations.
- [ ] Regression tests chạy bằng synthetic tokens trên environment được phép.
- [ ] Không chạy cleanup, DB schema migration hoặc DR trên production chỉ từ ví dụ tài liệu.

## 29. Những hiểu nhầm thường gặp khi theo dõi token store

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Opaque token là chuỗi ngẫu nhiên nên không cần store.” | AS cần authoritative validation state hoặc reference/service tương đương theo architecture. |
| “RFC 7662 bắt buộc dùng PostgreSQL.” | RFC định nghĩa introspection protocol, không áp storage engine/schema. |
| “Token store = RS introspection cache.” | AS store là nguồn state; RS cache chỉ giữ metadata đã xác minh trong TTL. |
| “Có row trong DB nghĩa token active.” | Có thể expired/revoked/grant/client/tenant disabled. |
| “Status=ISSUED nghĩa active mãi đến khi row bị xóa.” | Active predicate phải xét time/revoke và AS policy. |
| “Expired token phải bị xóa đúng tại exp.” | Retention/audit có thể giữ record lâu sau khi token inactive. |
| “Stored rows count là active token inventory.” | Rows gồm active, expired, revoked, retained. |
| “AS active introspection responses là token inventory.” | Đó là lượt response; một token có thể xuất hiện nhiều lần. |
| “AS trả active:false luôn nghĩa revoked.” | Có thể unknown/expired/not visible cho caller. |
| “DB timeout nghĩa token inactive.” | Timeout là unverifiable technical error; không fake active:false. |
| “AS HTTP 401 do Client access token sai.” | Có thể introspection RS caller credentials sai. |
| “AS HTTP 200 luôn nghĩa active.” | RFC 7662 dùng HTTP 200 cả khi active:false. |
| “Client ID/subject có thể dùng để tra token Bearer.” | Một subject có nhiều tokens; phải xác định đúng full token identity. |
| “Chỉ cần hash 8 ký tự đầu token.” | Prefix có collision và tạo token confusion. |
| “HMAC token fingerprint làm token vô hại.” | HMAC không bảo vệ store metadata hay RS replay nếu raw Bearer lộ. |
| “Rotate HMAC key tức thời không ảnh hưởng token đang sống.” | Lookup key versions/migration phải được thiết kế; nếu không có thể false inactive. |
| “Raw opaque token an toàn trong logs vì không đọc được claims.” | Bearer vẫn replay được trong audience/lifetime còn hiệu lực. |
| “Index càng nhiều, AS càng nhanh.” | Index làm write/WAL/cleanup overhead lớn; cần query-plan benchmark. |
| “Partition theo expiry tự tăng tốc lookup theo fingerprint.” | Query có thể scan nhiều partitions nếu không prune được. |
| “DELETE 1 triệu rows trả ngay 1 triệu row bytes cho filesystem.” | MVCC/vacuum/compaction/WAL quyết định physical space reclamation. |
| “Cleanup rows chính là revoke tokens.” | Cleanup chỉ dọn physical records đủ retention, revoke thay active state. |
| “Deleted rows/sec tăng nghĩa cleanup đang bắt kịp.” | Cần so arrival rate, eligible backlog và oldest age. |
| “Expired retention rows phải tính là cleanup backlog.” | Chỉ rows đã đủ điều kiện xóa mới thuộc backlog. |
| “Có thể bỏ legal holds nếu disk gần đầy.” | Retention/legal obligations và security audit cần được tôn trọng. |
| “Disk 80% luôn là incident.” | Ngưỡng dựa growth slope, headroom, WAL, backups và SLO. |
| “DB CPU thấp nghĩa không có bottleneck.” | Pool acquire wait, locks, network I/O có thể là bottleneck. |
| “Càng tăng DB pool size càng tốt.” | Tổng AS pods có thể vượt DB connection budget. |
| “Revoke API 200 nghĩa mọi RS đã deny ngay.” | AS state commit và RS caches/replicas có propagation delay. |
| “Một event invalidate được nhận nghĩa không còn stale cache.” | In-flight active response có thể repopulate nếu không version fencing. |
| “Read replica HTTP 200 nghĩa state mới nhất.” | Replica lag có thể trả active cho revoked token. |
| “Giảm RS cache TTL luôn sửa stale revoke.” | AS replica vẫn có thể stale, cần xử lý source consistency. |
| “Primary failover chỉ cần DB up.” | Phải kiểm revoke/issuance state, issuer/HMAC keys, RPO security. |
| “Backup restore đạt RTO nghĩa bảo mật khôi phục hoàn chỉnh.” | Snapshot cũ có thể revive tokens đã revoke; cần event replay/verify. |
| “Issued minus revoked là active token count.” | Còn expiry, grant/client/tenant disable và duplicate transitions. |
| “Một inventory gauge không cần timestamp freshness.” | Projection stale tạo số liệu đánh lừa, cần last-refresh/reconcile. |
| “Token store access metrics có thể label per token.” | Cardinality, correlation/privacy và TSDB DoS. |
| “Log full SQL parameters giúp debug an toàn nếu dùng TLS.” | SQL logs/queries cũng là nơi làm lộ Bearer token/secret. |
| “Một AS outage chỉ cần trả 401 invalid_token.” | Technical unavailable khác verified invalid token; RS fail closed nhưng giữ semantics. |
| “Fail closed nghĩa mọi errors đều thành active:false.” | Fail closed là không cấp quyền khi thiếu evidence, không bịa token state. |
| “Breaker nên coi mọi active:false là AS failure.” | Valid inactive là verification success; token guessing có thể mở breaker sai. |
| “RS cache hit active cho phép bỏ check scope/audience.” | Authorization policy vẫn chạy mỗi request theo đúng token/resource context. |
| “Nếu health endpoint 200, token store đã healthy.” | Security state, revoke lag, DB pool, cleanup/backups có thể vẫn lỗi. |
| “Không có metrics errors nghĩa không có sự cố.” | Exporter/collector có thể down hoặc dashboard query stale. |
| “Có thể khôi phục từ bất kỳ snapshot nào rồi mở traffic.” | Phải reconcile revoke/grant/client/tenant state và test expired/revoked tokens. |
| “Một token revoke làm mọi exchanged descendants tự inactive.” | Phụ thuộc grant/token family lineage policy của AS. |
| “Cache Redis down nên dùng last authenticated principal.” | Cross-request authentication bypass; no trusted evidence phải fail closed. |
| “Có thể dùng production token trong SQL EXPLAIN để tái hiện.” | Tạo secret exposure trong query/log/history; dùng synthetic fixture. |
| “Mọi AS deployments có cùng error/status metrics.” | Instrumentation custom, vendor/schema/version khác nhau; verify exporter. |
| “Theo dõi token store chỉ là việc DBA.” | Phải phối hợp Identity, SRE, Security và Resource Server teams. |

## 30. Câu hỏi ôn tập và bài thực hành

### 30.1. Tổng quan, lifecycle và tính đúng

1. Opaque access token khác JWT ở khả năng Resource Server tự kiểm token ra sao?
2. Authorization Server token store khác RS introspection cache ở điểm nào?
3. Vì sao Client token cache không phải nguồn xác định token active?
4. Hãy mô tả luồng issuance → store commit → RFC 7662 introspection.
5. Trong AS, token record tồn tại có đủ để trả active:true không?
6. Liệt kê tối thiểu bốn điều kiện có thể khiến token không active dù chưa exp.
7. Vì sao AS có thể trả active:false cho token mà introspection caller không được quyền thấy?
8. HTTP 200 active:false khác HTTP 401 introspection caller như thế nào?
9. Vì sao DB timeout không nên được chuyển thành active:false?
10. Khi request thiếu Bearer, RS có cần query token store không?
11. Tại sao HMAC token fingerprint cần namespace theo issuer?
12. HMAC token identity khác mã hóa metadata như thế nào?
13. Nếu đổi HMAC key mà không migrate, điều gì có thể xảy ra với token đang active?
14. Vì sao không lookup token bằng subject hoặc Client ID?
15. Hãy phân biệt expired logical state, revoked state, retained record và deleted row.

### 30.2. Metrics, capacity và cleanup

16. Token issuance committed counter và token endpoint HTTP success khác nhau ra sao?
17. Vì sao active introspection response counter không phải active inventory gauge?
18. Active inventory gauge cần xét những policy conditions nào?
19. Nếu AS không có expiry transition events, issued minus revoked bị sai thế nào?
20. Tại sao inventory snapshot cần last-refresh timestamp và reconciliation?
21. Một record retention 7 ngày sau exp làm stored rows tăng thế nào so token active lifetime?
22. Với 100 token issued/s và residence 1 ngày, ước lượng steady-state row count.
23. Nếu cleanup kém issue arrival 30 rows/s, backlog tăng bao nhiêu rows/ngày?
24. Vì sao deleted rows total tăng chưa chứng minh cleanup bắt kịp?
25. Cleanup backlog khác số expired rows còn retention như thế nào?
26. Những chỉ số nào giúp dự báo days-to-full của token store?
27. Tại sao index quá nhiều có thể làm issuance/revoke chậm?
28. Partition theo expiry có thể làm fingerprint lookup chậm trong trường hợp nào?
29. Vì sao PostgreSQL DELETE không ngay lập tức trả filesystem disk space?
30. Cleanup batch dài có thể ảnh hưởng AS introspection latency như thế nào?

### 30.3. Concurrency, replication, revoke và DR

31. DB connection pool saturation có thể xảy ra khi DB CPU còn thấp không?
32. Tính tổng max DB connections nếu 30 AS pods × 20 connections/pod.
33. Nếu DB chỉ cho 400 connections, cấu hình trên có rủi ro gì?
34. Revoke token transaction có quan hệ thế nào với outbox event?
35. Vì sao publish revoke event trước DB commit có thể gây inconsistency?
36. Giải thích in-flight active response repopulation race sau invalidation.
37. Dùng generation/epoch CAS để chống stale cache repopulation thế nào?
38. Read replica trễ 15 giây có thể khiến AS trả kết quả sai nào?
39. Vì sao giảm RS cache TTL không luôn giải quyết stale AS replica?
40. Revocation SLO nên đo từ thời điểm nào đến thời điểm nào?
41. Vì sao phải đo last relevant RS reject thay vì first reject?
42. AS vừa issue token nhưng RS/AS read replica trả inactive: những nguyên nhân nào?
43. Một backup trước revoke được restore sau sự cố có thể gây rủi ro nào?
44. RPO/RTO khác với security state correctness như thế nào?
45. Khi không thể replay toàn bộ revoke log, phương án recovery conservative là gì?
46. Vì sao không được phục hồi old HMAC key vô điều kiện khi AS topology khác?
47. Một outbox consumer xử lý duplicate events cần bảo đảm tính chất gì?
48. Tại sao grant/client disable có thể làm nhiều tokens inactive nhưng không cập nhật từng token row?
49. Nếu cache RS còn fresh khi AS down, những policy nào RS vẫn phải áp dụng?
50. Khi cache miss và AS unavailable, vì sao fail closed là bắt buộc?

### 30.4. Observability, bảo mật và vận hành

51. Kể ba chỉ số giúp phân biệt store DB bottleneck với RS cache miss storm.
52. Khi AS caller HTTP 401 tăng, nên kiểm gì trước khi yêu cầu users login lại?
53. Một ASPromQL rate counter cần xử lý restart/reset như thế nào?
54. Vì sao không dùng token fingerprint làm Prometheus label?
55. Những đường rò rỉ Bearer token thường gặp khi bật HTTP/SQL tracing?
56. Hãy mô tả quy trình điều tra cleanup backlog theo runbook.
57. Hãy mô tả quy trình điều tra revoke lag giữa hai AS regions.
58. Một dashboard token store nên có ba nhóm metrics nào?
59. Những acceptance tests nào chứng minh restore không revive revoked token?
60. Hãy lập checklist triển khai token store cho một AS mới: issuance durability, read-after-write, expired/revoked correctness, cleanup, pool, replica lag, key rotation, RPO/RTO và no-secret telemetry.

### 30.5. Bài thực hành A — phân biệt inventory và read traffic

~~~text
AS token records:                  50,000,000
AS active token inventory gauge:   75,000
AS valid active introspections:   100,000 / hour
RS positive cache hits:         2,000,000 / hour
~~~

Giải thích vì sao không thể suy 100.000 active tokens chỉ từ introspection count; xác định metric dùng để đo số unique active token records theo AS policy. Trình bày một cách giảm cost inventory computation và kiểm projection freshness.

### 30.6. Bài thực hành B — cleanup capacity

~~~text
Issue rate:    120 records/sec
Cleanup rate:  80 eligible rows/sec
Average row + index: 500 bytes
Retention:     14 days after exp
~~~

Hãy ước tính net backlog/day sau khi cleanup eligible arrival ổn định, logical storage growth và các metrics cần alert. Đáp án tham khảo: backlog ≈40×86.400=3.456.000 rows/ngày; logical growth ≈1,728 GB/ngày, chưa kể WAL/bloat/backups.

### 30.7. Bài thực hành C — revoke với replication lag

~~~text
T0: Primary commits revoke Token O
T0+4s: Replica A applies revoke
T0+15s: Replica B applies revoke
T0+16s: RS B caches a stale active response from in-flight read
T0+30s: RS B eventually rejects O
~~~

Xác định các điểm sai có thể xảy ra, thế nào là revoke detection lag, vì sao AS availability không chứng minh correctness, và cách test cache generation fencing.

### 30.8. Bài thực hành D — AS outage và error semantics

AS pool exhausted, mọi token-store reads timeout. Viết expected results của:

- RS protected request không có Bearer.
- RS request có opaque token, cache miss.
- RS request có token và fresh introspection cache hit.
- AS endpoint nhận unauthenticated introspection caller.
- Client gửi token đã được AS xác nhận `active:false` trước outage.

Với mỗi trường hợp, nêu metric AS/store/RS sẽ tăng, lỗi nào không được gán là inactive và điều kiện fail closed.

### 30.9. Bài thực hành E — DR security canary

Dựng synthetic tokens A (active), R (revoked sau backup), E (expired) và T (tenant disabled sau backup). Restore backup vào isolated environment, replay event log và kiểm RFC 7662 output. Giải thích khi nào có thể mở traffic trở lại và vì sao DB health/HTTP 200 chưa đủ.

**Ghi nhớ:** **Theo dõi token store** nghĩa là giám sát **nguồn sự thật của opaque access token ở AS** và toàn bộ đường từ phát hành, introspection, thu hồi tới retention/DR. Không nhầm **stored rows**, **active inventory**, **AS active introspection responses** và **RS authenticated requests**. Metrics chính phải bao quát read/write latency, commits, pool/locks, index/partition, disk growth, cleanup eligible backlog, replica lag, cache freshness và revocation propagation. AS/DB technical error **không phải token inactive**; khi state unverifiable, Resource Server phải **fail closed** nếu không có evidence còn hạn. Không đưa raw Bearer token/Client secret vào SQL logs, metrics, traces hoặc backups không được bảo vệ; phục hồi store phải chứng minh revoked token không hồi sinh.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html)
- [PostgreSQL — EXPLAIN](https://www.postgresql.org/docs/current/sql-explain.html)
- [PostgreSQL — Partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html)
- [PostgreSQL — VACUUM](https://www.postgresql.org/docs/current/sql-vacuum.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Boot Reference — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html)
- [Prometheus — Metric Types](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus — Querying Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/)
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/)
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
