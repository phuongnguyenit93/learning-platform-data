# Audit revocation

## 1. Audit revocation là gì và vì sao quan trọng?

Một hệ thống sử dụng **opaque access token** có thể xác minh token bằng cách Resource Server (RS) gọi **Authorization Server (AS)** qua introspection endpoint (RFC 7662). AS cũng có thể cung cấp revocation endpoint theo RFC 7009 để client yêu cầu thu hồi token.

Nhưng cần phân biệt hai điều:

- **“AS đã chấp nhận yêu cầu thu hồi.”**
- **“Mọi RS liên quan đã ngừng chấp nhận token đó.”**

**Audit revocation** là thiết kế nhật ký chứng cứ và quan sát quá trình thu hồi token, đủ để trả lời ai yêu cầu, khi nào, AS quyết định và commit gì, sự kiện đã lan tới đâu, RS còn chấp nhận token bao lâu, mà **không làm lộ Bearer token hoặc thông tin cá nhân không cần thiết**.

Khoảng trễ điển hình:

~~~text
t0   Administrator clicks "Revoke session".
t1   AS commits authoritative token state: REVOKED.
t2   AS returns HTTP 200 on revoke request.
t3   Orders RS still has positive introspection cache (active=true).
t4   Orders RS accepts one more request using revoked token.
t5   Cache invalidation event reaches Orders RS.
t6   Orders RS stops accepting that token.
t7   Payments RS in another region catches up later.
~~~

Nếu chỉ ghi `t2`, tổ chức không biết có request nào còn được chấp nhận tại `t4`. Nếu chỉ ghi `active:false` khi introspection, vẫn không biết token bị revoke, hết hạn, unknown hay caller không được phép introspect, trừ khi có bằng chứng nội bộ đáng tin.

### 1.1. Bối cảnh module

Bài **Audit revocation** thuộc chương **Observability** trong module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Module học opaque OAuth 2.0 access token so với JWT, introspection, scope/audience, thời hạn, thu hồi, caching và fault tolerance. Trọng tâm bài là **quan sát vòng đời và thực thi thu hồi** qua AS, event bus, cache, RS và audit pipeline.

### 1.2. Mục tiêu học tập

1. Phân biệt revocation request accepted, state committed, event published, RS invalidated và deny observed.
2. Hiểu đúng RFC 7009 HTTP 200 và RFC 7662 `active:false`, không suy diễn quá mức.
3. Thiết kế audit event schema có actor, target, correlation ID, reason, timestamp, issuer, phạm vi và privacy controls.
4. Đo propagation lag từ AS tới các RS/region, phân biệt metrics quan sát với guarantee.
5. Thiết kế tamper-evident audit store, kiểm quyền truy cập và retention nhưng không log raw token.
6. Phát hiện stale cache, in-flight races, outbox, retries, ordering, queue outage và AS replication lag.
7. Instrument Spring Security và Java đúng authentication/revocation boundary.
8. Xây dashboard, alerts, integration tests, incident runbook và production acceptance criteria.

## 2. RFC 7009 và RFC 7662: các tín hiệu mang ý nghĩa khác nhau

### 2.1. Revocation endpoint nhận yêu cầu thu hồi

Theo RFC 7009, một authorized client có thể gửi:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <authenticated-test-client>
Content-Type: application/x-www-form-urlencoded

token=opaque-synthetic-token&token_type_hint=access_token
~~~

Response thành công:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
~~~

Điều cần nhớ:

- **HTTP 200 không chứng minh token trước đó active.** RFC 7009 quy định success response cho cả yêu cầu chứa token invalid để tránh dò token.
- Thu hồi một token **có thể** ảnh hưởng các tokens khác trong cùng authorization grant tùy AS policy; không tự suy mọi token của user bị thu hồi.
- Nếu client timeout sau khi gửi revoke, AS **có thể đã commit**; cần reconciliation/idempotent retry theo contract, không gắn trạng thái NOT_REVOKED chỉ vì mất response.
- `token_type_hint` là gợi ý, không phải nguồn chân lý về loại token.
- Credential gọi revoke có thể là OAuth client/workload/admin được phép; đó không mặc nhiên là user sở hữu token.

### 2.2. Introspection endpoint xác minh token

RS gửi:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <authenticated-rs-caller>
Content-Type: application/x-www-form-urlencoded

token=opaque-synthetic-token
~~~

AS trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

`active:false` là **negative introspection decision theo caller/context**, không ghi rõ nguyên nhân. Token có thể unknown, expired, revoked, invalid hoặc AS không được phép cho RS caller xem metadata.

Vì vậy:
 
- AS có thể ghi nội bộ `TOKEN_REVOKED` khi đã commit state.
- RS có thể ghi `INTROSPECTION_INACTIVE` khi nhận `active:false`, **không tự đặt reason=REVOKED**.
- Hai nguồn chỉ nên liên kết bằng **stable, controlled correlation identifier**, không qua raw token xuất hiện trong logs.

### 2.3. HTTP và telemetry chứng minh được gì?

| Bằng chứng | Suy luận có căn cứ | Không suy luận được |
| --- | --- | --- |
| RFC 7009 HTTP 200 | Endpoint trả success | Token trước đó active; tất cả RS đã deny |
| AS DB transaction commit | State authoritative đã ghi | Event đã đến RS |
| Outbox event committed | Sự kiện durable cùng transaction | Consumer đã nhận và xử lý |
| Event broker publish ack | Broker nhận message theo config | Mọi RS đều invalidate |
| RS invalidation ack | RS instance xử lý invalidation theo contract | Các instance khác cũng đã xử lý |
| Fresh AS introspection active=false | Token không active cho caller hiện tại | Lý do chính xác là revoke |
| RS HTTP 401 invalid_token | Request cụ thể bị từ chối | Không còn RS nào cho phép token |
| Không thấy allow logs | Không có allow trong tập telemetry thu được | Chưa có allow hoặc không mất logs |
| Controlled probe bị deny | Điểm được probe từ chối tại lúc probe | Mọi API/region luôn deny |

**Audit phải thể hiện cấp độ bằng chứng, không chuyển “observed” thành “guaranteed”.**

### 2.4. Không trộn authentication và authorization

~~~text
active=true + wrong audience -> token rejected for this RS
active=true + missing scope  -> authenticated, action forbidden
active=false                -> authentication cannot be established
AS unavailable              -> status unknown, fail closed unless allowed valid cache
~~~

Một user bị `403 insufficient_scope` hoặc tenant ACL deny **không phải** bằng chứng token bị revoke. Phải tách event types để dashboards không báo nhầm revocation spike.

## 3. Kiến trúc audit: AS, bus, RS và kho chứng cứ

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Admin / OAuth Client
    participant AS as Authorization Server
    participant DB as Token State DB
    participant OB as Transactional Outbox / Broker
    participant R1 as Orders RS Region A
    participant R2 as Payments RS Region B
    participant AU as Audit Pipeline
    A->>AS: Revoke token/grant
    AS->>DB: Commit state + outbox event
    DB-->>AS: Transaction committed
    AS-->>A: Safe revocation response
    AS->>OB: Publish revocation event
    OB-->>AU: Audit event
    OB-->>R1: Cache invalidation event
    OB-->>R2: Cache invalidation event
    R1-->>AU: Applied generation / ack
    R2-->>AU: Applied generation / ack
    A->>R1: Controlled test probe
    R1->>AS: Fresh introspection
    AS-->>R1: active=false
    R1-->>AU: Authn rejected
~~~

Đây là mô hình **minh họa có outbox/event-driven invalidation**. Hệ thống không có broker vẫn cần audit AS commit + expiry-bounded RS cache. Có broker **không tự bảo đảm exactly-once delivery hoặc tất cả RS nhận sự kiện tức thì**.

### 3.1. Nguồn chân lý của từng thành phần

| Thành phần | Nguồn chân lý cho | Không tự chứng minh |
| --- | --- | --- |
| AS authoritative store | Token/grant state | RS thấy update |
| AS revocation endpoint | Request/caller authentication | Mọi API đã deny |
| AS outbox transaction | Event durable cùng state commit | Event đã xử lý |
| Event broker | Publish/offset/delivery | RS đã thực thi deny |
| RS introspection client | AS visibility tại thời điểm gọi | RS khác đã có cùng state |
| RS positive cache | Cached verified decision + hard TTL | State mới nhất khi cache stale |
| RS authn gate | Request thực tế allow/deny trên instance | Chưa có request nào khác được allow |
| Central audit store | Telemetry nhận được | Hoàn toàn không có missing events |

### 3.2. Phạm vi revocation cần xác định

- **Access token riêng lẻ:** target một token cụ thể.
- **Refresh token:** chặn refresh tiếp theo, có thể ảnh hưởng grant family theo chính sách.
- **Authorization grant/session family:** AS có thể thu hồi nhiều tokens cùng một grant.
- **Logout/SSO session:** không tự suy mọi access token đã inactive nếu policy không có liên kết.
- **Disable OAuth client:** có thể chặn issuance/refresh hoặc làm token inactive theo AS policy; không mặc định mọi token đã revoke tức thì.
- **Compromised DPoP key / mTLS certificate:** có thể cần thu hồi những tokens gắn binding đó.
- **Tenant membership/role removal:** có thể là authorization change thay vì `active:false` nếu dùng dynamic membership.

Audit phải giữ `target_type` và `effective_scope`, không dùng một event `LOGOUT` để khẳng định mọi grant đã bị vô hiệu.

## 4. Các mốc trạng thái và thời gian phải quan sát riêng

### 4.1. State machine của audit revocation

~~~mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Rejected: Caller unauthorized or bad request
    Received --> Unknown: Client timeout / no response
    Received --> Accepted: Accepted under policy
    Accepted --> Committed: AS state persisted
    Committed --> Published: Outbox publish acknowledged
    Published --> PartiallyApplied: Some RS instances processed event
    PartiallyApplied --> AllExpectedApplied: All known expected instances ack
    Committed --> VerifiedDeny: Fresh check / controlled probe denies
    AllExpectedApplied --> VerifiedDeny: Probe confirms
    Unknown --> Reconciled: Authoritative reconciliation
    VerifiedDeny --> [*]
    Rejected --> [*]
~~~

Đây là state machine **nội bộ của hệ thống quan sát**, không phải trạng thái OAuth chuẩn. Một revocation request có token đã invalid sẵn có thể chỉ có event `REVOCATION_REQUEST_ACCEPTED` hoặc `REVOCATION_NOOP`, không cần phát event `TOKEN_STATE_CHANGED` giả.

`AllExpectedApplied` chỉ đúng trong **tập các instances được xác định và có ack**. Không thể suy mọi RS không thấy trong inventory đều cập nhật.

### 4.2. Năm timestamp tối thiểu

- `t_req_received`: AS nhận yêu cầu thu hồi.
- `t_commit`: authoritative transaction commit token state.
- `t_event_published`: broker xác nhận publish.
- `t_rs_applied[r]`: RS instance r áp invalidation hoặc thấy state mới qua introspection.
- `t_deny_observed[r]`: tại RS r, một request/probe bị token-level deny.

Một token revoked tại AS không đồng nghĩa cache RS bị vô hiệu ngay. Phải đặt **authority effectiveness** và **enforcement effectiveness** ở hai cột khác nhau.

### 4.3. Last observed allow và first observed deny

~~~text
10:00:00.000  AS commits revoke T1.
10:00:00.120  RS-1 still allows T1 using positive cache.
10:00:00.250  RS-1 applies revocation event.
10:00:00.400  RS-1 denies fresh T1 request.
~~~

Ta biết **có allow sau commit ít nhất đến 120 ms** nếu đồng hồ/correlation đúng; đã có observed deny tại 400 ms. Nhưng một event ack lúc 250 ms không chứng minh mọi request in-flight đã dừng. Một RS không có deny log có thể chỉ là **không có request**, không phải RS đã cập nhật.

Nếu probes chạy định kỳ, thời gian dừng accept được **giới hạn bởi một khoảng quan sát**, không xác định tuyệt đối đến mili-giây.

### 4.4. Request in-flight và business commit

~~~text
authn_checked_at
access_decision_at
business_action_committed_at
resource_server_id
token_state_version_observed
request_correlation_id
~~~

Một request đã qua authentication **trước** `t_commit` có thể hoàn tất transaction sau t_commit. Security policy phải định nghĩa là “cấm các authentication checks bắt đầu sau commit” hay “cấm mọi sensitive business commits sau commit”. Trường hợp thứ hai có thể cần fresh revalidation trước commit, không giải quyết được chỉ bằng cache invalidation.

### 4.5. Expiration và revocation trùng nhau

~~~text
ACCESS_TOKEN_EXPIRED at exp
REVOCATION_REQUEST_RECEIVED later
REVOCATION_NOOP_ALREADY_INACTIVE (internal only if reliably known)
~~~

RFC 7009 external HTTP 200 không tiết lộ token existence. Internal reason codes phong phú hơn phải giới hạn quyền truy cập và retention.

## 5. Event taxonomy: biết sự kiện nào là chứng cứ gì

| Event type | Emitter | Khi nào | Evidence class |
| --- | --- | --- | --- |
| `REVOCATION_REQUEST_RECEIVED` | AS edge | Caller gửi request | Attempt |
| `REVOCATION_REQUEST_DENIED` | AS | Caller unauthorized/malformed | Decision |
| `REVOCATION_REQUEST_ACCEPTED` | AS | Request được tiếp nhận | Decision |
| `TOKEN_STATE_REVOKED` | AS transaction/outbox | State thực chuyển active→revoked | Authority commit |
| `GRANT_FAMILY_REVOKED` | AS | Grant/family state thực đổi | Authority commit |
| `REVOCATION_NOOP` | AS protected audit | Không có state change mới | Internal-only |
| `REVOCATION_EVENT_PUBLISHED` | Outbox publisher | Broker ack publish | Transport |
| `REVOCATION_EVENT_RECEIVED` | RS consumer | Nhận event | Delivery observation |
| `RS_CACHE_INVALIDATED` | RS/cache service | Entry/generation invalidated | Local enforcement |
| `RS_POLICY_GENERATION_APPLIED` | RS | Generation mới active | Local enforcement |
| `RS_TOKEN_AUTHN_ALLOWED` | RS authn gate | Một request qua authn | Enforcement observation |
| `RS_TOKEN_AUTHN_DENIED` | RS authn gate | Token-level reject | Enforcement observation |
| `RS_AUTHZ_DENIED` | RS policy | Scope/tenant/object deny | Authorization observation |
| `REVOCATION_PROPAGATION_BREACH` | Monitor | Vượt SLO hoặc thiếu evidence | Monitoring |
| `AUDIT_DELIVERY_FAILED` | Pipeline | Audit event không được ingest | Telemetry health |

Không nhất thiết log toàn bộ per-request `RS_TOKEN_AUTHN_ALLOWED` đồng bộ ở hệ thống throughput cao; nhưng **sampled allow telemetry không chứng minh “không còn allow”**. Với revocation quan trọng có thể cần targeted un-sampled enforcement evidence trong khoảng đã định nghĩa.

### 5.1. Ba loại định danh

- `event_id`: unique cho mỗi event, hỗ trợ deduplication.
- `revocation_operation_id`: nối REQUEST/COMMIT/PUBLISH của một workflow.
- `token_ref`: pseudonymous identifier hoặc internal token ID đáng tin để liên kết các trạng thái **không chứa raw Bearer**.

Một operation có thể thu hồi nhiều tokens, một event có thể bị deliver lặp, một token có thể nhận nhiều idempotent revocation requests. **Không dùng cùng một ID cho tất cả**.

### 5.2. Reason code không phải free-text PII

Các enum minh họa:

~~~text
USER_LOGOUT
ADMIN_SESSION_TERMINATION
RISK_DETECTED
CLIENT_CREDENTIAL_COMPROMISE
CONSENT_WITHDRAWN
KEY_COMPROMISE
GRANT_REVOKED
TOKEN_EXPIRED_ALREADY
UNKNOWN_OR_NOT_DISCLOSED
~~~

Kèm ticket/approval ID từ hệ thống đáng tin nếu cần; tránh log email, password, raw token trong lý do tự do nhập. Không biến `RS_TOKEN_AUTHN_DENIED(reason=INTROSPECTION_INACTIVE)` thành `TOKEN_REVOKED` khi không có AS authority evidence.

### 5.3. Phân tách security audit và telemetry

Security audit cần durable, access-controlled, tuân theo retention. Metrics/traces vận hành có thể aggregate/sampled. Có thể chia sẻ correlation ID được giới hạn nhưng **không đẩy toàn bộ security audit payload vào metric labels, public traces hoặc client-facing errors**.

## 6. Audit event schema: ví dụ với token định danh giả danh

Event do AS tạo sau authoritative state transaction:
 
~~~json
{
  "schema_version": 1,
  "event_id": "evt-1001",
  "event_type": "TOKEN_STATE_REVOKED",
  "revocation_operation_id": "revop-0079",
  "issuer_id": "commerce-as-prod",
  "target": {
    "target_type": "ACCESS_TOKEN",
    "token_ref": "tokref:v3:synthetic-digest-001",
    "grant_ref": "grantref:g-183",
    "state_version": 42
  },
  "actor": {
    "actor_type": "ADMIN",
    "actor_ref": "actorref:security-17",
    "authentication_assurance": "MFA",
    "approval_ref": "INC-294"
  },
  "decision": "STATE_CHANGED",
  "reason_code": "ADMIN_SESSION_TERMINATION",
  "effective_scope": "TOKEN_ONLY",
  "occurred_at": "2030-04-01T10:00:00.110Z",
  "committed_at": "2030-04-01T10:00:00.125Z",
  "policy_version": "revocation-v7",
  "request_correlation_id": "req-79",
  "producer": "as-token-state-service",
  "region": "region-a"
}
~~~

**Event envelope minh họa, không phải RFC 7009/7662 quy định audit schema.** Các IDs và times đều giả lập.

### 6.1. Ý nghĩa trường tối thiểu

| Field | Mục đích |
| --- | --- |
| `schema_version` | Parse/schema evolution |
| `event_id` | Deduplication at-least-once delivery |
| `revocation_operation_id` | Join REQUEST/COMMIT/PUBLISH |
| `issuer_id` | Namespace AS/token |
| `target_type` | Access/refresh/grant/key/session |
| `token_ref`/`grant_ref` | Restricted correlation không chứa Bearer |
| `state_version` | Fencing và out-of-order |
| `actor_ref`/`authentication_assurance` | Verified actor và MFA/security context |
| `approval_ref` | Approval từ IAM/ticket |
| `reason_code` | Controlled enum |
| `effective_scope` | TOKEN_ONLY/GRANT_FAMILY/... |
| `committed_at` | Authority time |
| `policy_version` | Quy tắc tạo quyết định |
| `request_correlation_id` | Join trace/request |
| `producer`/`region` | SRE attribution |

### 6.2. RS confirmation event là một loại chứng cứ khác

~~~json
{
  "schema_version": 1,
  "event_id": "evt-rs-1002",
  "event_type": "RS_CACHE_INVALIDATED",
  "revocation_operation_id": "revop-0079",
  "issuer_id": "commerce-as-prod",
  "target_ref": "tokref:v3:synthetic-digest-001",
  "state_version_applied": 42,
  "resource_server": "orders-api",
  "instance_id": "orders-region-a-pod-12",
  "region": "region-a",
  "cache_layer": "l1-and-l2",
  "result": "APPLIED",
  "received_at": "2030-04-01T10:00:00.180Z",
  "applied_at": "2030-04-01T10:00:00.230Z",
  "trace_id": "trace-390"
}
~~~

`RS_CACHE_INVALIDATED` chứng minh consumer xử lý invalidation, **không tự chứng minh request mới nào cũng bị deny**: có thể tồn tại in-flight requests, bug policy hoặc cache layer chưa được invalidated.

### 6.3. Một grant family gồm nhiều tokens

Nếu AS revoke cả grant family, event `GRANT_FAMILY_REVOKED` có `grant_ref`, state version và count nếu phù hợp. Không xuất danh sách raw token strings vào broker. Consumer cần contract rõ token→grant mapping hoặc grant generation; không assume “revoke whole user” chỉ từ một event token.

### 6.4. Không tin actor do client khai

~~~text
HTTP X-Actor: admin-17            -> untrusted request metadata
Verified admin Authentication     -> trusted identity
AS authorization decision         -> trusted policy result
Operator approval in IAM/ticket   -> separately verified evidence
~~~

Actor audit phải lấy từ verified security context và authorization decision, không từ body/header untrusted. Admin approval reference là một phần bằng chứng, không thay MFA hoặc quyền thao tác.

### 6.5. Schema evolution

~~~text
AS emits v2 with new state_version and issuer_id.
RS consumers support v1/v2 during rolling upgrade.
Monitor unknown_schema_version_total.
Retire v1 after all consumers migrated.
~~~

Nếu đổi format tokenRef hoặc enum, phải duy trì correlation và migration có phê duyệt; không giữ key bí mật vô thời hạn chỉ để join logs.

## 7. Token correlation an toàn: tuyệt đối không log raw Bearer

Opaque token là **Bearer credential**. Bất kỳ log, trace, error hoặc queue message nào chứa raw token có thể giúp attacker sử dụng token trước expiry/revocation.

### 7.1. Dữ liệu không đưa vào audit/metrics công khai

~~~text
Authorization: Bearer ot_live_secret
POST /introspect body=token=ot_live_secret
POST /revoke body=token=ot_live_secret
Authorization: Basic rs-client:private-secret
DPoP: <signed-proof>
Set-Cookie: refresh_token=...
Full principal attributes: email/phone/roles/tenant/private claims
~~~

Scrub **ingress, HTTP client, AS endpoint, reverse proxy, APM exporter, exception mapper, event pipeline, support console và CI artifacts**. Không chỉ kiểm logger của một service.

### 7.2. Nguồn token reference ưu tiên

1. **AS-internal random token record ID** không phải Bearer token, qua protected event contract.
2. **Revocation operation ID + secure mapping** giữa AS và authorized consumers.
3. **HMAC fingerprint** khi RS/AS cần đối chiếu raw token nhưng không có opaque internal ID khác.

Không dùng:
 
~~~text
token_ref = rawToken
token_ref = token.substring(0, 16)
token_ref = token.length + ":" + firstCharacters
token_ref = plain SHA256(token) if linkability/dictionary risk unacceptable
~~~

Một digest có thể vẫn là **pseudonymous identifier**, không tự thành dữ liệu công khai chỉ vì không phải raw token.

### 7.3. HMAC token reference theo domain

Một định nghĩa minh họa:
 
\[
ref(T)=\text{"tokref:v3:"}\parallel\operatorname{Hex}\left(
\operatorname{HMAC}_{SHA256}
\left(K_{\mathrm{audit,v3}},\;
\mathrm{UTF8}("opaque-audit-v1")\parallel 0x00\parallel
\mathrm{UTF8}(issuerId)\parallel 0x00\parallel T\right)\right).
\]

Trong đó:
 
- `K_audit,v3` là secret chuyên dụng trong KMS/secret manager.
- `issuerId` ngăn nối nhầm cùng token text giữa issuers.
- Domain separator ngăn reuse HMAC cho ngữ cảnh khác.
- Prefix version `v3` hỗ trợ key rotation.
- Raw token T chỉ được xử lý trong memory; không ghi input vào logs.

**Không chia sẻ audit HMAC key cho tất cả RS nếu không có threat model rõ.** Chia sẻ một secret correlation rộng làm tăng blast radius; thay bằng AS-issued protected identifier/mapping nếu có thể.

### 7.4. HMAC vẫn mang rủi ro privacy

Một fingerprint ổn định có thể liên kết các requests/session/services. Cần:
 
- Chỉ dùng trong controlled security audit store.
- Hạn chế quyền query theo purpose/role.
- Đặt retention và key rotation minh bạch.
- Không dùng tokenRef làm Prometheus label.
- Không trả tokenRef trong 401/403 bodies.
- Không để trace sampling/scraping làm lộ grantRef/userRef.
- Khi xóa/chặn dữ liệu, tôn trọng quy trình retention/forensic hold theo luật áp dụng.

### 7.5. Correlation nhiều RS không bắt buộc chia sẻ key

Orders và Payments có thể ghi **local keyed fingerprint** khác nhau, trong khi một restricted correlation service tại AS giữ mapping token internal ID ↔ local references với access audit. Phương án này giảm quyền cho các RS nhưng tăng complexity; chọn theo data classification/risk, không mặc định có một global fingerprint.

### 7.6. Bảo vệ chính event và actor data

Event targetRef/actorRef có thể bị lạm dụng để suy hành vi user. Bảo vệ audit index, encryption-at-rest, query access, export controls, retention, và bảo đảm support agent không thể tra toàn bộ revocations ngoài tenant/phạm vi được phép.

## 8. Transactional outbox: durable audit và delivery có kiểm soát

### 8.1. Dual-write tạo lỗ hổng

Nếu AS làm hai việc tách biệt:
 
~~~text
1. UPDATE token state = REVOKED; COMMIT.
2. Publish Kafka event TOKEN_REVOKED.
~~~

và process crash giữa bước 1 và 2, token thực đã revoked nhưng **broker/RS có thể chưa nhận notification**, audit stream mất dấu quan trọng.

### 8.2. Ghi state và outbox cùng một DB transaction

~~~sql
BEGIN;

UPDATE oauth_tokens
SET state = 'REVOKED',
    state_version = state_version + 1,
    revoked_at = CURRENT_TIMESTAMP
WHERE internal_token_id = :trusted_internal_token_id
  AND state = 'ACTIVE';

-- Only create STATE_REVOKED when update actually changed a row.
INSERT INTO security_outbox (
    event_id, aggregate_type, aggregate_id,
    event_type, schema_version, payload, created_at
)
VALUES (
    :event_id, 'OPAQUE_TOKEN', :trusted_internal_token_id,
    'TOKEN_STATE_REVOKED', 1, :sanitized_payload, CURRENT_TIMESTAMP
);

COMMIT;
~~~

**SQL minh họa, không chạy nguyên xi production.** Phải kiểm update row count, unique operation ID, grant-family scope, concurrency, transaction isolation và rollback. Token đã inactive không được tạo fake state transition. Nếu update thất bại, outbox record tương ứng cũng không được commit.

### 8.3. Publisher và at-least-once semantics

~~~text
read pending outbox records
publish each event_id with trusted broker credentials
wait for broker acknowledgment
mark as published in outbox
retry pending records after restart
~~~

Publisher có thể crash **sau** broker ack nhưng **trước** việc đánh dấu published; event được gửi lại. Consumer cần dedupe theo `event_id` và fence theo `state_version`. Transactional outbox **không tự cung cấp exactly-once end-to-end** giữa DB, broker, Redis và RS.

### 8.4. Failure matrix

| Fault | Audit evidence | Recovery |
| --- | --- | --- |
| DB rollback | Received/Rejected, no commit event | Không claim token revoked |
| DB commit, publisher crash | Pending outbox with age | Retry publish |
| Broker ack timeout | Publish outcome unknown | Idempotent retry |
| Duplicate delivery | Same event ID/version | Dedupe |
| Out-of-order delivery | Version gap/older version | Fencing/reconcile |
| RS consumer offline | Missing ack + lag | Replay on restart |
| Broker partition | Pending outbox grows | Alert/backpressure |
| Audit sink outage | Durable spool/pending age | Replay when healthy |
| Revoke client timeout | Client result unknown | Authorized reconciliation |
| AS replica stale | Conflicting introspection state | Detect AS consistency lag |

### 8.5. Version theo token/grant aggregate

~~~text
Token state v42 = REVOKED.
RS receives family policy v43.
Later a delayed event v41 arrives.
RS must not restore old positive state from v41.
~~~

Version phải do authoritative source cấp, monotonic theo aggregate có issuer namespace, không chỉ dùng event timestamp để xác định thứ tự.

### 8.6. Audit sink outage và fail-closed policy

Đối với admin revoke có yêu cầu forensic, hệ thống có thể coi durable local outbox/audit record là **một phần điều kiện commit**. Remote audit sink chậm không nên khiến DB transaction giữ lock lâu để chờ network; dùng outbox và monitor backlog.

Per-request allow telemetry throughput lớn có thể dùng asynchronous sampling, nhưng **security-critical revocation commit events cần guarantee riêng**. Không dùng audit sink outage làm lý do bỏ qua authentication, hoặc âm thầm bỏ audit record của hành động đặc quyền.

## 9. RS cache invalidation và bằng chứng áp dụng

### 9.1. Nhiều tầng cache tạo ra nhiều vị trí stale

~~~text
AS authoritative token state DB
 -> remote introspection endpoint
 -> Redis shared positive cache (L2)
 -> Caffeine/JVM in-process positive cache (L1)
 -> Spring Authentication for incoming API request
~~~

Nếu chỉ invalidate Redis nhưng L1 vẫn giữ `active:true`, RS còn chấp nhận token. Nếu chỉ clear L1, request tiếp theo có thể đọc lại principal stale từ L2. Audit phải ghi **tầng cache, generation, số entries impacted và result** theo triển khai.

### 9.2. Consumer xử lý event có kiểm soát

~~~text
1. Verify trusted producer, signature/broker ACL, schema, issuer, target.
2. Deduplicate event ID and reject obsolete state versions.
3. Invalidate all matching L1/L2 positive entries or bump generation.
4. Prevent in-flight cache loader from reinserting older positive result.
5. Persist/update applied state_version for local enforcement path.
6. Emit RS_CACHE_INVALIDATED with instance, region, version and outcome.
7. Reconcile/alert if any layer failed or consumer lag exceeded policy.
~~~

Không nên nhận một event `TOKEN_REVOKED` từ Kafka topic do client không tin cậy có quyền publish: attacker có thể gây mass logout hoặc che dấu lỗ hổng revocation thật. Broker identity, topic ACL và event integrity là một phần trust boundary.

### 9.3. Chống stale resurrection

~~~text
t0: RS starts introspection T1; AS replica will answer active=true.
t1: AS commits revoke T1, state version v42.
t2: RS applies revoke v42 and invalidates positive cache.
t3: Old active=true response from request at t0 arrives.
t4: Loader stores active=true again: BUG.
~~~

Chỉ gọi `cache.invalidate(key)` không ngăn được loader đang chạy. Cần generation/version fencing khi cache put, authoritative revalidation hoặc race-safe design. Test với latches/fake clock và delayed AS response.

### 9.4. RS acknowledgment cần phân loại kết quả

~~~json
{
  "event_type": "RS_CACHE_INVALIDATED",
  "event_id_applied": "evt-1001",
  "issuer_id": "commerce-as-prod",
  "target_ref": "tokref:v3:synthetic",
  "state_version_applied": 42,
  "resource_server": "orders-api",
  "instance_id": "orders-pod-12",
  "region": "region-a",
  "l1_status": "INVALIDATED",
  "l2_status": "INVALIDATED",
  "result": "APPLIED",
  "applied_at": "2030-04-01T10:00:00.230Z"
}
~~~

Một result `NO_MATCH` có thể đúng vì token chưa được cache. Nhưng phải phân biệt `NO_MATCH_CONFIRMED` với `INVALIDATION_FAILED` và `UNKNOWN_MAPPING`. Không tự suy all consumers applied chỉ từ một ACK.

### 9.5. Scale-out và restart

Pod mới không chắc đã nhận event cũ; có thể đọc Redis L2 stale. Khi khởi động:
 
- Load revocation/policy generation snapshot nếu kiến trúc yêu cầu.
- Không dùng positive cache entries với generation lỗi thời.
- Nếu chưa sync, chọn introspection mới hoặc deny đối với protected route theo risk policy.
- Readiness nên phản ánh khả năng thực thi policy, không chỉ tiến trình JVM đang chạy.
- Audit phải có instance lifecycle (start/stop/redeploy) để tính expected RS count đúng.

### 9.6. Hệ thống không có event bus

Nếu chỉ có introspection cache TTL:
 
~~~text
AS commits T1 revoked at t0.
RS positive entry remains valid up to hard TTL.
At expiry RS re-introspects, AS responds active=false.
~~~

Không phát biểu “all consumers applied” nếu không hề có consumers/ack. Thay vào đó ghi **cache hard TTL**, AS read consistency, observed denials và estimated bound nếu các giả định được kiểm chứng.

## 10. Đo propagation lag và xác định SLO

### 10.1. Phân rã latency

Các mốc:
 
- `t_c`: AS commit.
- `t_p`: broker publish ack.
- `t_r`: RS event received.
- `t_a`: RS applied invalidation.
- `t_d`: observed deny.

\[
L_{\mathrm{publish}}=t_p-t_c,\qquad
L_{\mathrm{delivery}}=t_r-t_p,\qquad
L_{\mathrm{apply}}=t_a-t_r.
\]

Trong một hệ thống đồng hồ đồng bộ, có thể tính:
 
\[
L_{\mathrm{propagation}}=t_a-t_c
=L_{\mathrm{publish}}+L_{\mathrm{delivery}}+L_{\mathrm{apply}}.
\]

**Các timestamp khác máy có clock skew và uncertainty.** Dùng monotonic clock cho durations bên trong process; để đo cross-host phải đồng bộ NTP/PTP, ghi nhận clock error bounds hoặc đo bằng một trusted observer. Một phép trừ ra giá trị âm không nên ép thành 0 rồi coi là đạt SLO.

### 10.2. Ví dụ minh họa có số

| Mốc | Thời gian |
| --- | --- |
| AS state commit | 10:00:00.000 |
| Broker publish | 10:00:00.040 |
| RS-1 event received | 10:00:00.080 |
| RS-1 cache applied | 10:00:00.110 |
| RS-2 event received | 10:00:00.200 |
| RS-2 cache applied | 10:00:00.260 |
| RS-1 first observed deny | 10:00:00.320 |
| RS-2 first observed deny | 10:00:00.410 |

Nếu clocks đồng bộ đủ tốt:
 
- Publish lag ≈ 40 ms.
- RS-1 apply lag ≈ 110 ms.
- RS-2 apply lag ≈ 260 ms.
- First observed deny lags ≈ 320 ms và 410 ms.

Tuy nhiên hai probes không chứng minh **mọi request sau 410 ms luôn bị deny**. Cần enforcement invariant/code proof, cache TTL bound, traffic coverage và không có stale races.

### 10.3. Hai loại SLO

1. **Enforcement freshness guarantee** từ thiết kế: AS state consistency, cache hard TTL, invalidation fencing, fail-closed.
2. **Observed propagation SLO** từ AS commit, broker, RS acknowledgments và controlled probes.

Một p99 observed-lag thấp có thể vẫn che các RS không báo ack hoặc event bị mất. Không coi metric p99 là safety proof nếu denominator thiếu.

### 10.4. Risk-based SLO

Ví dụ phân lớp, **không phải tiêu chuẩn RFC**:
 
| Risk | Tình huống | Freshness policy |
| --- | --- | --- |
| Low | Read-only dữ liệu ít nhạy cảm | Bounded positive TTL |
| Medium | Orders CRUD | TTL + event invalidation |
| High | Payment refund/admin export | Fresh introspection hoặc strict short TTL/stronger checks |
| Critical | Credential theft/privileged grant compromise | Revoke grant family, priority invalidation, containment |

SLO cần định nghĩa:
 
- Bắt đầu tính từ AS commit hay client HTTP 200?
- Phạm vi token, audiences, RS/pods/regions nào?
- Có ngoại lệ cho in-flight requests trước commit không?
- Mốc kết thúc là cache ACK hay observed deny?
- Missing consumer evidence có được coi là breach/unknown?
- AS outage/cache miss và replication partition fail closed ra sao?

### 10.5. Expected consumers và denominator

“100% ACK” có thể sai nếu inventory chỉ thấy 8/10 pods. Denominator cần tập **eligible RS enforcement points** trong time window: các regions, instances đang active, cache consumer groups và newly started pods cần generation sync. Một pod offline lúc incident không được âm thầm loại khỏi ảnh hưởng; một pod đã decommission thật không nên giữ mãi denominator.

### 10.6. Missing evidence không phải lag bằng 0

Sai:
 
~~~text
if missing RS ack:
    observedLag = 0
~~~

Đúng hơn:
 
~~~text
state = MISSING_OR_UNKNOWN_EVIDENCE
elapsed = now - t_commit
overdue = elapsed > configured_window
~~~

Các cases overdue là **right-censored/missing observations**; phải hiện alert và inventory coverage, không bị loại khỏi p95/p99 để làm dashboard đẹp hơn.

## 11. Metrics: revocation latency, gaps và coverage

### 11.1. Instrument những mốc quyết định

| Metric gợi ý | Nguồn | Mục đích |
| --- | --- | --- |
| `oauth_revocation_requests_total{result,target_type}` | AS endpoint | Attempt/accepted/denied |
| `oauth_revocation_commits_total{target_type,reason_class}` | AS DB | State transitions committed |
| `oauth_revocation_noops_total{reason_class}` | AS audit | Already invalid/no state change |
| `oauth_revocation_commit_seconds` | AS | Transaction latency |
| `oauth_revocation_outbox_pending` | Outbox | Events chưa publish |
| `oauth_revocation_outbox_oldest_age_seconds` | Outbox | Long-running stuck events |
| `oauth_revocation_publish_failures_total{reason}` | Publisher | Broker errors |
| `oauth_revocation_event_delivery_lag_seconds{consumer_group}` | Broker/RS | Event delivery lag |
| `oauth_rs_revocation_apply_seconds{service,region}` | RS consumer | Time to apply |
| `oauth_rs_revocation_apply_total{service,result}` | RS | APPLIED/NO_MATCH/FAILED |
| `oauth_rs_revocation_ack_missing_total{service}` | Monitor | Missing evidence |
| `oauth_revocation_propagation_seconds{service,region}` | Correlator | AS commit→RS apply |
| `oauth_revocation_slo_breaches_total{risk_class}` | SLO monitor | Overdue propagation |
| `oauth_revocation_coverage_ratio{service,region}` | Inventory | Expected RS acknowledged |
| `oauth_introspection_results_total{service,result}` | RS/AS | Active/inactive/upstream errors |
| `oauth_introspection_cache_hits_total{service,result}` | RS | Cache behavior |
| `oauth_introspection_cache_stale_rejected_total{service}` | RS | Hard TTL rejection |
| `oauth_revoked_token_allow_observed_total{risk_class}` | Correlator | Allow after authoritative revoke |
| `oauth_audit_ingest_failures_total{sink}` | Pipeline | Evidence delivery health |
| `oauth_clock_offset_seconds{component}` | Time infrastructure | Time measurement uncertainty |

Đây là **metric names đề xuất, không phải Spring Security tự sinh**. Cần implement và document definitions. Một metric `RS_CACHE_INVALIDATED` thành công **không tự khẳng định** đã ngăn tất cả business actions.

### 11.2. Labels nào an toàn?

Cho phép low-cardinality labels như `service=orders-api`, `region=region-a`, `result=APPLIED`, `target_type=ACCESS_TOKEN`, `risk_class=HIGH`, `reason_class=ADMIN_REVOKE`.

Không đưa `raw_token`, `token_ref`, `subject_id`, `email`, `tenant_id`, `grant_id`, `request_id` thành metric labels: vừa dễ rò dữ liệu vừa tạo **cardinality explosion**.

### 11.3. Percentiles và missing denominator

Một p99 lag 200 ms chỉ tính **operations đã có sample**. Nếu 5% RS không ack, graph p99 thấp không thể chứng minh SLO. Dashboard cần cả:
 
- Lag p50/p95/p99 theo service/region và risk class.
- Count operations committed và event published.
- Count overdue/missing ack.
- Expected RS instances vs observed ack coverage.
- AS consistency error và revocation windows vượt policy.

**Missing lag phải là UNKNOWN/OVERDUE**, không tự gán bằng 0.

### 11.4. PromQL ví dụ cho histogram

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(oauth_revocation_propagation_seconds_bucket[5m])
  )
)
~~~

Đây là ví dụ query khi histogram được instrument đúng; không tự biểu diễn missing probes hoặc đảm bảo p99 của các revocations không được quan sát.

### 11.5. Alerts theo triệu chứng

| Signal | Alert | Hướng điều tra |
| --- | --- | --- |
| Outbox oldest age tăng | REVOCATION_EVENT_STUCK | AS publisher/broker |
| Một RS thiếu ack | RS_INVALIDATION_OVERDUE | Consumer/pod/region |
| Observed allow sau revoke | REVOKED_TOKEN_ALLOW_OBSERVED | Security incident |
| RS introspection 401 upstream | RS_CALLER_CREDENTIAL_FAILURE | Registration/rotation |
| AS 5xx và cache miss tăng | AUTHN_VERIFICATION_UNAVAILABLE | AS availability |
| Audit sink missing commits | AUDIT_EVIDENCE_GAP | Pipeline/storage |
| Clock skew vượt bound | LAG_MEASUREMENT_UNRELIABLE | Time synchronization |
| Region trả active=true lâu sau revoke | AS_REPLICATION_STALE | AS replicas |
| High-risk revoke vượt SLO | HIGH_RISK_REVOKE_OVERDUE | On-call containment |

Alert nên chứa link sang restricted audit record có correlation ID, **không chứa raw access token hoặc secret**.

## 12. Distributed tracing: nối events nhưng không thay security audit

### 12.1. Span và async links

Một trace cho revoke HTTP request có thể chứa: `authenticate_caller`, `authorize_target`, `token_state_transition`, `db_transaction_commit`, `outbox_insert`. Event publisher/consumer chạy bất đồng bộ nên dùng **trace links** hoặc event correlation thay vì giả định luôn là child span trực tiếp.

Một request API sau đó tạo trace riêng: Bearer filter → cache hit/miss → introspection (nếu cần) → scope/tenant ACL → action. Chỉ link forensic khi đã có quyền query.

### 12.2. Span attributes tối thiểu

- `oauth.operation`: revoke/introspect.
- `oauth.target_type`: access_token/grant.
- `security.decision`: denied/applied.
- `revocation.reason_class`: category được phép.
- `resource_server.name` và `region`.
- `event.schema_version`.
- `broker.delivery_result`: acknowledged/error.
- `policy.version` khi không làm lộ policy nội bộ cho người không được phép.

**Không ghi** Authorization header, form token, Basic secret, DPoP proof, full introspection response, user email/tenant hay private claims vào span attributes/baggage. Trace exporters có thể gửi ra vendor ngoài và được sample; không dùng trace làm immutable forensic store.

### 12.3. Sampling không chứng minh không có allow

Nếu chỉ lấy 10% request traces, việc **không thấy** `RS_TOKEN_AUTHN_ALLOWED` sau revoke không chứng minh 90% requests còn lại bị deny. Để chứng minh enforcement cần cache invariants có tests, durable targeted audits, acknowledgments và controlled probes.

### 12.4. Correlation giữa nhiều issuers

Hai AS có thể phát cùng `sub=user-42`. Không join traces theo `sub` đơn lẻ. Identity namespace nên gồm trusted issuer, còn token-specific audit dùng `issuer_id + protected token_ref + version/operation ID`.

### 12.5. Client-facing request ID

Response cho caller có thể chứa một `requestId` để support tra cứu; điều đó **không cấp quyền xem audit**. Một revocation operation đang propagate không được được mô tả là “tất cả sessions đã logout” nếu chỉ có AS HTTP 200.

## 13. Audit integrity, privacy và retention

### 13.1. Audit store chống sửa đổi

Cân nhắc các cơ chế kết hợp:
 
- Append-only writer role, không cho application UPDATE/DELETE audit entries.
- Immutable/WORM storage nếu compliance thực sự yêu cầu.
- Per-event signature/chained hash + independent anchoring để phát hiện sửa đổi.
- Object versioning, backup/replication và point-in-time recovery.
- Separate producer/read/admin roles; security investigation cần MFA/approval.
- Audit chính các truy vấn/export forensic data.
- Key/certificate rotation cho event signing, encryption at rest/in transit.
- Reconciliation giữa AS token state/outbox, broker offsets và central audit sink.

**Tamper-evident không đồng nghĩa tamper-proof**. Nếu attacker chiếm AS producer trước khi ký, họ có thể tạo event giả mà vẫn có chữ ký hợp lệ; producer authentication, verified actor, independent reconciliation và trust separation vẫn quan trọng.

### 13.2. Hash-chain minh họa

~~~text
eventHash[n] = SHA256(
    canonicalSerializedEvent[n] || eventHash[n-1]
)
periodically anchor headHash in independently controlled store
~~~

Nếu attacker sửa được cả chain và head hash cùng một DB, họ có thể tính lại toàn bộ. Cần trust anchor riêng và thuật toán canonical serialization deterministic qua schema versions. Đây không phải một thiết kế cryptographic protocol hoàn chỉnh.

### 13.3. Ai có thể xem dữ liệu gì?

| Role | Nên xem/ghi gì |
| --- | --- |
| AS transaction writer | Append valid state/audit/outbox, không sửa events cũ |
| RS consumer | Chỉ ghi own invalidation ACK và check expected events |
| SRE | Aggregate metrics, sanitized traces, backlog/lag |
| Security investigator | Restricted correlate tokenRef, actor, target, policy theo case approval |
| Tenant admin | Chỉ tenant-scoped audit view được sản phẩm cấp quyền |
| Application developer | Synthetic fixtures, không raw production audit |
| External auditor | Read-only approved export + audit truy cập |
| DBA | Infrastructure maintenance với separation of duties |

Một dashboard support cho phép search `token_ref` của tenant khác có thể là **một lỗ hổng privacy**, dù tokenRef đã HMAC.

### 13.4. Retention không có một con số mặc định

Cần xác định theo:
 
- Laws/privacy and security compliance áp dụng cho tổ chức.
- Incident investigation window và legal hold được phê duyệt.
- Access-token/refresh-token/grant lifecycle.
- Data residency, cross-border audit replication.
- Right-to-delete/minimization workflow (khi áp dụng).
- Key rotation, backup retention, forensic evidence preservation.

Không giữ raw tokens vì lý do “để debug revoke dễ hơn”. Pseudonymization vẫn là dữ liệu có thể liên kết khi có mapping/key; không mặc định vô danh.

### 13.5. Log forging và event spoofing

Client có thể gửi `reason_code` hoặc `X-Actor` trông đáng tin, nhưng phải validate ở AS security policy. Broker cần producer ACL và authenticated event integrity. Nếu attack có thể publish `TOKEN_REVOKED` tùy ý, họ có thể gây denial-of-service hoặc làm sai audit trail.

Text fields đưa vào logs phải escaping/structured serialization để ngăn attacker nhét newline giả tạo thêm dòng `REVOCATION_COMMITTED`.

### 13.6. Evidence incompleteness là trạng thái cần alert

Đôi khi audit sink unavailable còn AS vẫn hoạt động. Nếu durable outbox pending tăng, dashboard cần hiện:
 
~~~text
EVIDENCE_INCOMPLETE
unpublished_event_count = ...
oldest_unpublished_age = ...
expected_consumer_ack_count = ...
observed_consumer_ack_count = ...
~~~

Không được quy “không có revocations” chỉ vì audit pipeline đang mất dữ liệu.

## 14. Spring/Java: instrument đúng điểm authoritative AS

### 14.1. Không chỉ log tại HTTP controller

Một revocation REST controller có thể trả HTTP 200 do RFC 7009 ngay cả khi token unknown. Audit `TOKEN_STATE_REVOKED` phải phát **khi state thực sự chuyển trong authoritative transaction**, không chỉ khi controller trả success.

Tầng đề xuất:

~~~text
Authenticated revoke HTTP request
  -> check caller and target authorization
  -> RevocationService transactional operation
       -> conditional token/grant state transition
       -> insert durable outbox record for actual changes
  -> HTTP response per OAuth revocation contract
  -> independent outbox publisher
~~~

### 14.2. Service contract minh họa

~~~java
enum RevocationChange { CHANGED, ALREADY_INACTIVE, UNCHANGED_UNKNOWN }

record RevocationOutcome(
    RevocationChange change,
    String operationId,
    long newStateVersion) {}

interface TokenStateRepository {
    RevocationOutcome revokeIfActive(
        String trustedInternalTokenId,
        String operationId,
        Instant now);
}

interface SecurityOutbox {
    void appendStateChanged(
        String eventId,
        String operationId,
        String issuerId,
        String internalTokenId,
        long version,
        String verifiedActorRef,
        String reasonCode,
        Instant committedAt);
}
~~~

Types này thuộc domain ứng dụng, không phải API chuẩn của Spring Authorization Server. Không bao giờ viết `rawAccessToken` vào audit outbox payload.

### 14.3. Transactional business code

~~~java
@Service
public class RevocationService {
    private final TokenStateRepository tokens;
    private final SecurityOutbox outbox;
    private final Clock clock;

    public RevocationService(TokenStateRepository tokens,
                             SecurityOutbox outbox,
                             Clock clock) {
        this.tokens = tokens;
        this.outbox = outbox;
        this.clock = clock;
    }

    @Transactional
    public RevocationOutcome revoke(
            String trustedInternalTokenId,
            String verifiedIssuerId,
            String verifiedActorRef,
            String reasonCode,
            String operationId) {

        Instant now = clock.instant();
        RevocationOutcome outcome =
            tokens.revokeIfActive(trustedInternalTokenId,
                                 operationId, now);

        if (outcome.change() == RevocationChange.CHANGED) {
            outbox.appendStateChanged(
                UUID.randomUUID().toString(),
                operationId,
                verifiedIssuerId,
                trustedInternalTokenId,
                outcome.newStateVersion(),
                verifiedActorRef,
                reasonCode,
                now);
        }

        return outcome;
    }
}
~~~

Đây là **skeleton minh họa**: `TokenStateRepository` phải thực thi atomic compare-and-set/versioning và outbox cùng một database transaction; type `SecurityOutbox` phải bảo đảm append tham gia transaction, không remote Kafka call ẩn trong method. Caller phải đã xác thực và được authorize; reasonCode/IDs phải được validate; `trustedInternalTokenId` không phải raw Bearer token.

### 14.4. Tránh báo commit quá sớm

Một `@Transactional` service method có thể return trước khi proxy transaction commit hoàn tất. Event bên trong outbox chỉ là **proposed transaction record** cho tới khi commit. Audit pipeline không nên publish commit success từ controller trước khi DB xác nhận commit. Nếu cần `committed_at` chính xác, dùng DB transaction time/commit evidence theo DB capabilities, không tự khẳng định timestamp lấy từ JVM ngay trước UPDATE là commit timestamp tuyệt đối.

### 14.5. Multi-token revoke

Một admin operation có thể revoke cả grant family. Service cần ghi:
 
- Scope `GRANT_FAMILY`.
- Grant state/version chính thức.
- Số token bị ảnh hưởng nếu có thể xác định đáng tin.
- Mapping event thành cache generation invalidation.
- Actor/admin approval.
- Distinct idempotent operation ID.

Không ghi một event `ACCESS_TOKEN_REVOKED` cho một token rồi coi tất cả refresh tokens đã revoke trừ khi AS policy bảo đảm và event phản ánh đúng.

### 14.6. External response không tiết lộ state

Revocation endpoint RFC 7009 trả success cho token invalid theo chuẩn; không đưa `ALREADY_INACTIVE`, `UNKNOWN_TOKEN` hoặc internal token IDs vào response. Internal audit có thể biết distinction nhưng phải kiểm quyền xem.

### 14.7. AS outbox publisher có health riêng

Không giấu pending outbox nếu event broker unavailable. Publisher cần metrics:
 
- Pending count/oldest age.
- Publish attempts, retry reason, ack latency.
- Duplicate/idempotent deliveries.
- Failed/delayed critical revocation operations.
- Per-aggregate version gaps/ordering issues.
 
Nếu backlog vượt SLO, high-risk action cần containment theo security policy; không đánh dấu toàn bộ workflow hoàn tất chỉ vì HTTP revoke trả 200.

## 15. Spring Security: quan sát introspection và quyết định tại RS

### 15.1. Vị trí instrumentation trong Servlet flow

~~~text
HTTP Authorization: Bearer opaque
  -> BearerTokenAuthenticationFilter
  -> OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector
       -> optional positive cache
       -> HTTP AS introspection
       -> principal/attributes conversion
  -> verified Authentication
  -> scope, audience, tenant and business authorization
  -> business controller/service
~~~

Không instrument chỉ `@ControllerAdvice`: authentication failure thường được xử lý **trong filter chain**. Cần visibility tại HTTP introspection adapter, cache hit/miss path, final authentication gate và business authorization boundary.

### 15.2. Wrapper đo introspection result với Micrometer

Ví dụ Java 17+/Spring Security Servlet, **không tự gửi network request hoặc log token**:
 
~~~java
public final class ObservedIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final MeterRegistry meters;

    public ObservedIntrospector(
            OpaqueTokenIntrospector delegate,
            MeterRegistry meters) {
        this.delegate = delegate;
        this.meters = meters;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        Timer.Sample sample = Timer.start(meters);
        String result = "verification_unavailable";

        try {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(rawToken);
            result = "verified_active";
            return principal;
        } catch (BadOpaqueTokenException ex) {
            result = "invalid_or_inactive";
            throw ex;
        } catch (OAuth2IntrospectionException ex) {
            result = "introspection_error";
            throw ex;
        } finally {
            meters.counter(
                "oauth_introspection_results_total",
                "service", "orders-api",
                "result", result
            ).increment();

            sample.stop(Timer.builder("oauth_introspection_latency")
                .tag("service", "orders-api")
                .tag("result", result)
                .register(meters));
        }
    }
}
~~~

**Lưu ý kỹ thuật:** API exception classes và nguyên nhân được Spring HTTP introspector ném ra có thể khác theo Spring Security version/custom adapter. Đoạn này là code minh họa; cần imports và integration tests với version thật. Nếu delegate ném exception không thuộc hai loại đã catch, `finally` vẫn metric `verification_unavailable`, nhưng cần HTTP adapter phân loại rõ network/AS caller/schema. **Không suy `BadOpaqueTokenException` luôn có nghĩa revoked**; nó có thể đại diện token invalid theo policy.

### 15.3. Wrapper chỉ thấy những gì delegate trả

Nếu delegate có cache, một `introspect(token)` có thể trả principal **từ cache**, không gọi AS. Wrapper chỉ đo `verified_active` về kết quả đã được delegate chấp nhận, **không phân biệt fresh AS result với cached positive**. Muốn quan sát:
 
- HTTP AS call success/failure.
- Positive cache HIT/MISS.
- Cache hard TTL/generation rejected.
- Actual final authentication allow/deny.

phải instrument từng tầng cụ thể, không dùng một metric `introspection_success` làm evidence fresh state.

### 15.4. Authn allow sau AS commit: correlation có giới hạn

Để phát hiện `revoked_token_allow_observed`, cần join **verified AS revocation tokenRef** với **RS authentication decision** trên cùng tokenRef/issuer/time. Nếu RS không có quyền tạo global tokenRef, dùng restricted mapping service hoặc secure targeted audit. Không bắt RS ghi raw Bearer tokens mỗi request.

Trong enforcement log, chỉ ghi:
 
~~~json
{
  "event_type": "RS_TOKEN_AUTHN_ALLOWED",
  "resource_server": "orders-api",
  "instance_id": "orders-pod-12",
  "region": "region-a",
  "token_ref": "tokref:v3:synthetic",
  "decision_at": "2030-04-01T10:00:00.150Z",
  "credential_state_source": "POSITIVE_CACHE",
  "policy_version": "orders-token-v4",
  "request_correlation_id": "req-990"
}
~~~

Chỉ sử dụng targetRef theo security policy, bảo vệ log quyền truy cập và không dùng tokenRef làm metric labels. Với sampled allow logs, kết quả là **observed evidence**, không là chứng minh chắc chắn không còn allow khác.

### 15.5. Deny classification

| RS outcome | Ghi reason class | Không ghi |
| --- | --- | --- |
| AS `active:false` | INTROSPECTION_INACTIVE | “Revoke verified” nếu thiếu AS evidence |
| Wrong issuer/audience | TOKEN_POLICY_INVALID | “AS unavailable” |
| Expired `exp` | TOKEN_EXPIRED | “Admin revoked” |
| Missing scope | INSUFFICIENT_SCOPE | “Token invalid” |
| Tenant/object ACL deny | BUSINESS_FORBIDDEN | “Token revoked” |
| AS HTTP 401 Basic caller | AS_CALLER_AUTH_FAILED | “User token invalid” |
| AS HTTP 5xx/timeout | VERIFICATION_UNAVAILABLE | “Token active” |
| Cache past hard TTL | STALE_CACHE_REJECTED | “AS already revoked” |

### 15.6. Error path không được tạo principal

Khi AS unavailable và cache miss, không xác minh được token nên phải fail closed. Không dùng:
 
~~~java
catch (Exception ex) {
    return previousUserPrincipal;
}
~~~

Nếu AS HTTP 401 do RS secret sai, đừng đổi mọi lỗi thành `invalid_token` rồi làm ứng dụng user login loop; external mapping 503 có thể thích hợp tùy API contract và phải được test với actual authentication filters.

### 15.7. Scope/audience/sender binding vẫn kiểm

Dù AS cache báo verified active:
 
- Resource Server kiểm expected audience/issuer/time theo contract.
- Cần scope của action.
- Tenant/owner ACL vẫn enforce.
- Sender-constrained token (DPoP/mTLS) phải kiểm proof/certificate của request, không chỉ introspection metadata.
- Một revocation event chỉ ảnh hưởng token state, không bỏ authorization checks khác.

## 16. Audit query và reconciliation: từ event đến kết luận

### 16.1. Một bảng audit minh họa

~~~sql
CREATE TABLE security_events (
    event_id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    issuer_id TEXT NOT NULL,
    token_ref TEXT,
    operation_id TEXT,
    resource_server TEXT,
    region TEXT,
    state_version BIGINT,
    occurred_at TIMESTAMPTZ NOT NULL,
    committed_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL
);
~~~

Lược đồ minh họa; production cần indexes, row-level access/purpose limitation, data retention partitions, append-only write policy, encryption và event signature/integrity. `token_ref` là pseudonymous restricted data, **không là raw token**.

### 16.2. Tìm allow đã được quan sát sau revoke

~~~sql
WITH revoked AS (
    SELECT issuer_id, token_ref,
           MIN(committed_at) AS committed_at
    FROM security_events
    WHERE event_type = 'TOKEN_STATE_REVOKED'
      AND committed_at IS NOT NULL
    GROUP BY issuer_id, token_ref
)
SELECT a.resource_server, a.region,
       a.issuer_id, a.token_ref,
       r.committed_at, a.occurred_at AS allow_at
FROM security_events a
JOIN revoked r
  ON r.issuer_id = a.issuer_id
 AND r.token_ref = a.token_ref
WHERE a.event_type = 'RS_TOKEN_AUTHN_ALLOWED'
  AND a.occurred_at > r.committed_at;
~~~

**Caveats bắt buộc:** Cột `committed_at` phải được ghi từ bằng chứng commit đáng tin của AS; một timestamp do producer tùy tiện tự gán trước transaction commit không chứng minh DB commit time. Query chỉ là **minh họa**: phải account clock uncertainty, replay/duplicate events, in-flight request policy và permissions của người điều tra. Không chạy forensic query trên audit database thật với quyền quá rộng mà chưa phê duyệt.

### 16.3. Tìm RS không ACK theo operation

Logic query:
 
~~~text
expectedRS = eligible RS instances at revocation commit time
observedACKs = distinct (issuer, tokenRef, eventId, instance, appliedVersion)
missing = expectedRS minus observedACKs
overdue = missing with elapsed > riskBasedSLO
~~~

Đừng chỉ join trên `resource_server=orders-api` mà bỏ instance/region. Một service có thể có 50 pods và 2 cache tiers; một ACK từ 1 pod không đại diện toàn bộ.

### 16.4. Reconciliation định kỳ

Một reconciliation job read-only được phê duyệt có thể:
 
1. Chọn sample hoặc tập high-risk revoked tokens từ AS authoritative state bằng internal IDs.
2. Kiểm có durable outbox/audit commit records tương ứng.
3. Kiểm broker delivery/RS applied versions.
4. Phát hiện gaps/duplicates/out-of-order và unknown consumers.
5. Với staging, dùng synthetic tokens gọi các RS để kiểm deny; production probes phải qua cơ chế riêng được phê duyệt.
6. Tạo `AUDIT_EVIDENCE_GAP` khi records không khớp, không auto-heal bằng cách forge event cũ.

### 16.5. Query privacy và audit-of-audit

Search theo tokenRef/actorRef/tenant/grant cần authorization và purpose; ghi actor, ticket, query scope, query time và export recipient. Không cho API khách hàng thử từng token rồi xem `token_ref`, vì tạo oracle dò token/session.

### 16.6. Phân biệt deny và không còn quyền

Một request từ token T bị 403 thiếu scope sau revoke không tự chứng minh token đã inactive. Nếu instrumentation chỉ ở authorization filter, RS có thể không ghi token state. Cần đối chiếu **token-level authentication decision** ở tầng phù hợp và event AS.

## 17. Multi-region, cache và các failure modes khó thấy

### 17.1. AS có authoritative store nhưng read replicas chậm

~~~text
Region A: AS primary commits T1 REVOKED at 10:00:00.
Region B: AS replica still answers active=true until 10:00:02.
Orders RS Region B introspects T1 at 10:00:01.
Orders RS caches active=true for 10 seconds.
~~~

Dù event bus nhanh, một cache loader có thể lấy positive stale từ AS replica và lưu thêm TTL. Audit phải theo dõi:
 
- AS token-state replication lag.
- Fresh introspection outcome per AS region.
- RS cache generation of loaded decision.
- Revoke event commit/applied version.
- Positive allows after AS commit.

Không tự kết luận “RS bug” nếu AS replica thật sự đưa ra active stale; nhưng RS vẫn cần enforcement strategy đáp ứng security SLO.

### 17.2. Active-active AS và split-brain

Nếu nhiều AS writers nhận revoke/issue cùng lúc khi network partition, cần authority/consistency model và monotonic state version globally or per token. Một revoke v42 ở region A không được bị issue/refresh v41 ở B làm mất. Audit cả **conflicting transitions, epochs/fencing và reconciliation**; không chỉ event published metrics.

### 17.3. RS failover sang AS region khác

RS chỉ được introspect tại trusted AS endpoints đã đăng ký, cùng issuer/authorization scope/caller credentials phù hợp. Không lấy AS URL từ request header; không gửi raw token/RS secret tới origin chưa được phê duyệt. Nếu fallback region thiếu revocation state mới hơn, policy có thể phải fail closed cho high-risk actions.

### 17.4. Service-to-service audience

Orders và Payments có RS callers khác và expected audiences khác. A token có `aud=Orders` không tự hợp lệ ở Payments. Audit không được suy `RS_TOKEN_AUTHN_DENIED` tại Payments nghĩa token revoked; có thể chỉ wrong audience.

### 17.5. Sender-constrained tokens

Với RFC 9449 DPoP hoặc RFC 8705 mTLS:
 
- Revocation target có thể là token, grant family hoặc binding key/cert.
- Một cached token state positive không thay kiểm DPoP proof hoặc certificate mỗi request.
- Audit binding proof failures bằng reason class, **không log private key, raw DPoP proof hay certificate private material**.
- Khi key compromise, AS có thể phải revoke mọi tokens gắn binding ID theo contract; ghi effective scope rõ.
- Sender-constraint không làm revocation propagation tự tức thì.

### 17.6. AS outage và cache miss

Khi AS timeout, token state **UNKNOWN**. RS fail closed nếu không có verified positive cache còn hạn được policy cho phép. Audit outcome nên là `VERIFICATION_UNAVAILABLE`, không `TOKEN_REVOKED` hoặc `ACTIVE`.

Với AS HTTP 401 do **RS introspection client secret sai**, lỗi này không có nghĩa access token của user bị thu hồi. Ghi `AS_CALLER_AUTH_FAILED`, alert đúng owner; không kích hoạt client refresh/login storm.

### 17.7. Grant family và refresh rotation

Một token refresh bị rotate có thể bị reuse detection/AS family revocation theo policy. Audit:
 
- `REFRESH_TOKEN_ROTATED` nếu AS hỗ trợ event.
- `REFRESH_REUSE_DETECTED` theo risk event contract.
- `GRANT_FAMILY_REVOKED` khi authority commit family revoke.
- Affected audiences/RS enforcement expectations.
- No raw refresh/access token in forensic logs.

Không áp dụng logic “một access token revoke = mọi grant revoke” nếu AS không bảo đảm.

### 17.8. High-risk mutation đã bắt đầu trước revoke

Payment refund có thể được authn lúc t0 và commit t1 sau AS revoke. Security team phải định nghĩa liệu fresh validation trước commit là bắt buộc. Audit nên ghi **authn decision point** và **business side-effect commit point** nếu rủi ro cao, nhưng không tự tuyên bố mọi late commit là vi phạm nếu policy không cấm.

### 17.9. Policy/issuer migration

Khi đổi AS issuer hoặc client registration, old/new tokenRef namespaces phải khác nhau. Nếu HMAC key rotation, old events vẫn correlate được qua protected mapping hoặc incident migration policy. Không trộn token IDs từ staging/prod/tenant realms.

### 17.10. Clock synchronization

Nếu RS clock lệch +1s và AS clock lệch -0.5s, lag tính trực tiếp có thể bị sai 1.5s. Telemetry cần lưu clock offset/uncertainty; dùng duration monotonic local và trusted observer cho cross-host comparisons. Alert `CLOCK_SKEW_TOO_HIGH` nếu đo SLO không đáng tin.

## 18. Case study: rút token bị lộ trong hệ thống Orders–Payments–Reports

### 18.1. Bối cảnh

Hệ thống giả lập `Commerce Cloud`:
 
~~~text
AS:
  issuer: https://auth.example.com
  token/grant state in authoritative DB
  transactional outbox + broker
  two regions with read replicas

Orders RS:
  aud: https://api.example.com/orders
  per-process L1 + Redis L2 positive cache
  scope: orders.read, orders.write

Payments RS:
  aud: https://api.example.com/payments
  high-risk refund, stricter freshness policy

Reports RS:
  aud: https://api.example.com/reports
  asynchronous exports and signed file URLs

Security Audit:
  restricted event store + outbox ingestion
  monitoring by operation and region
~~~

User Alice có access token T1 dành Orders. Security phát hiện T1 có khả năng bị lộ trên một log hệ thống (ví dụ giả lập). Incident commander yêu cầu thu hồi T1 hoặc cả grant family theo đánh giá rủi ro.

### A. AS nhận yêu cầu nhưng token đã inactive

RFC 7009 trả HTTP 200. AS internal audit có thể ghi request accepted/noop, **không phát `TOKEN_STATE_REVOKED` như thể có transition mới**. Không cho caller biết token tồn tại hay không.

### B. AS commit revoke token T1

Atomic DB transaction chuyển state ACTIVE→REVOKED và lưu outbox event. Event có operation ID, issuer ID, protected tokenRef, actor/approval, effective scope, version, timestamp. Không đưa raw T1 vào event.

### C. Publisher crash ngay sau DB commit

Event còn trong outbox pending, audit pipeline cảnh báo oldest age. RS có thể tiếp tục positive cache tới hard TTL nếu không có event. SRE không claim propagation complete.

### D. Broker duplicate event

Publisher retry khiến consumer nhận cùng event ID hai lần. RS invalidate idempotently và không ghi thêm fictitious state change; audit có thể ghi duplicate delivery metrics.

### E. RS Orders L1 còn positive sau L2 invalidation

Redis L2 đã xóa T1 nhưng Orders pod L1 chưa xóa. Một API GET còn được allow sau AS commit; incident correlator phát hiện. ACK chỉ cho Redis không đủ chứng minh mọi cache layers.

### F. Late active loader hồi sinh cached principal

Introspection bắt đầu trước revoke trả delayed `active:true` sau khi event v42 đã apply. Loader ghi cache positive lại. Test version fencing phải bắt và ngăn sự kiện này; audit hiển thị allow sau commit là evidence điều tra.

### G. Orders pod offline trong lúc event phát

Pod restart nhưng bỏ mất event cũ. Startup phải sync state/generation hoặc re-introspect; readiness không được xanh nếu hệ thống có thể dùng stale persisted cache. RS inventory phải tính pod trong rollout đúng thời gian.

### H. Payments không giữ token T1 trong cache

Payments nhận event T1 nhưng không match target, trả `NO_MATCH_CONFIRMED`. Không mặc nhiên nói Payments “đã revoke token T1” nếu token chưa từng dành audience đó. Correct expected target set cần căn cứ issuer/audience policy.

### I. AS Region B read replica stale

Region A trả T1 active=false, region B còn active=true một khoảng. Fresh introspection ở region B có thể cấp quyết định sai freshness. Audit cần AS replica consistency lag/region, security containment nếu vượt SLO.

### J. Security admin revoke cả grant family

Một operation scope GRANT_FAMILY làm nhiều access/refresh tokens inactive theo AS policy. Audit không phát mỗi token raw token list; dùng grant generation/target mapping. Cần chứng minh cụ thể những RS audiences chịu tác động.

### K. User logout là signal khác token revoke

Ứng dụng ghi `SESSION_ENDED` nhưng không gọi AS revoke và refresh grant vẫn usable. Audit không báo TOKEN_STATE_REVOKED. Cần test product logout contract riêng.

### L. Token tự hết hạn trước revoke request

AS HTTP 200 với revocation request nhưng không có state transition mới. Audit ghi noop nếu policy cho phép; không đảo reason thành “compromised token revoked” khi chưa có commit event.

### M. High-risk payment bắt đầu trước revoke

Payments authn T1 trước t_commit; refund commit sau. Điều tra dựa trên authn_checked_at vs business_commit_at và policy về in-flight transaction, không chỉ so thời điểm HTTP response.

### N. DPoP token bị lộ nhưng private key chưa lộ

Token state revoke vẫn cần nếu incident policy yêu cầu; attacker không có DPoP key thì token leak có thể chưa khai thác được. Audit binding claim/proof errors nhưng không log raw key/proof, không chủ quan bỏ revoke nếu policy yêu cầu.

### O. AS introspection caller secret sai

Orders RS nhận upstream HTTP 401 khi AS credential rotate chưa đồng bộ. Đó là **AS_CALLER_AUTH_FAILED**, không là T1 revoked. Alert secret rollout theo RS/region; không làm user refresh token liên tục.

### P. User từ tenant B đoán operation ID của tenant A

Audit API phải enforce tenant/resource authorization; không cho B xem tokenRef, actor identity, admin ticket hoặc revoked state của A. Idempotent operation ID không thay authorization.

### Q. Queue audit sink outage

AS state commit/outbox vẫn durable nhưng remote audit ingest chậm. Monitor EVIDENCE_INCOMPLETE/backlog và replay; không xóa pending audit để giảm disk. Nếu compliance đặt blocking requirement, áp chính sách rõ.

### R. Probe chỉ chạy Orders Region A

Probe T1 bị deny ở A, nhưng Payments/Orders region B chưa được kiểm. Dashboard không được hiển thị 100% coverage; phân biệt all expected RS và actual sampled probes.

### S. Aggregated metric p99 tốt nhưng 3 pods chưa ACK

Nếu thiếu pods bị loại khỏi histogram, p99 nhỏ là misleading. Alert missing/overdue và reconciliation theo inventory. Không tự gán lag 0 khi ACK không có.

### T. Raw token vô tình xuất trong debug log

Một HTTP interceptor log form body introspection chứa T1. Đây là **credential leakage** mới; phải redact/rotate/revoke liên quan và điều tra access audit log. Không tiếp tục lưu token để làm forensic “thuận tiện”.

### U. Audit event bị publish giả từ untrusted producer

Attacker gửi `TOKEN_STATE_REVOKED` giả vào topic để làm RS invalidate hàng loạt hoặc gây nhiễu forensic. Broker producer ACL/event authenticity phải chặn; consumer không tin plain JSON vì event name trông đúng.

### V. Revoke success response đến muộn hoặc mất

Client timeout khi AS đã commit. Client gọi lại có thể nhận HTTP 200 nữa; reconciliation theo operation ID/AS state, không phát duplicate actual state change. Monitor vẫn phân biệt request attempt với commit.

### W. Clock drift tạo lag âm

RS clock chậm hơn AS; naive `t_apply-t_commit` < 0. Sửa bằng time sync/uncertainty, không dùng `max(0, lag)` rồi cho rằng SLO đạt.

### X. Reports export job chạy sau revoke

HTTP request đã enqueue job trước revoke, worker chạy sau. Tùy domain policy, worker có thể cần re-authorize/fresh delegation trước export. Audit queue/job/result ownership và timing; không chỉ audit HTTP 202.

### Y. Backups phục hồi state cũ

Disaster recovery khôi phục token store/Redis/audit snapshot cũ, có thể mất revocation commits đã xảy ra. Cần version/generation fencing, restore reconciliation và không đưa AS/RS vào readiness khi authoritative revocation state chưa đảm bảo.

### Z. Incident closure sau đủ evidence

Chỉ đóng khi AS commit evidence đúng, outbox backlog đã xử lý, eligible RS coverage/SLO đạt theo contract, không có observed unauthorized allow còn mở, high-risk routes đã test và audit gaps được giải quyết hoặc ghi rõ giới hạn. Một HTTP 200 revoke là **đầu** workflow, không phải chứng nhận kết thúc.

## 19. Ma trận kiểm thử Audit revocation

Mục tiêu: **chứng minh state transitions, evidence, propagation và deny behavior**, không chỉ assert HTTP status của endpoint revoke. Mọi token, actor và tenant trong tests phải là synthetic.

| ID | Bề mặt | Tình huống | Expected |
| --- | --- | --- | --- |
| R01 | Protocol | RFC 7009 revoke active token | Success contract, state transition |
| R02 | Protocol | RFC 7009 revoke already invalid token | Success without token existence leak |
| R03 | Protocol | RFC 7009 token_type_hint wrong | AS profile xử lý, no blind inference |
| R04 | Protocol | Revoke caller unauthenticated | Deny, no state change |
| R05 | Protocol | Revoke caller lacks token/grant permission | Deny, audit attempt |
| R06 | Protocol | Revoke HTTP request timeout after commit | Outcome UNKNOWN to client; reconcile |
| R07 | Protocol | Same operation retried | Idempotent state, no duplicate change |
| R08 | Protocol | AS HTTP 200 but no actual transition | No fake STATE_REVOKED event |
| R09 | Protocol | Introspection after revoke returns active=false | RS no principal |
| R10 | Protocol | active=false for unknown token | No public unknown/revoked distinction |
| R11 | Protocol | AS HTTP 401 for RS caller | Classify caller credentials, not revoke |
| R12 | Protocol | AS HTTP 503 / timeout | State unknown, fail closed |
| R13 | Protocol | Active token lacks required scope | 403 not revoke event |
| R14 | Protocol | Wrong audience token at RS | Deny, not AS revoke evidence |
| R15 | Protocol | Token expired before revoke | Expiry and noop distinguishable internally |
| R16 | Authority | Conditional ACTIVE→REVOKED update | Exactly one valid transition |
| R17 | Authority | Two admins revoke same token concurrently | One state change, idempotent audits |
| R18 | Authority | Database transaction rollback | No committed revoke/outbox |
| R19 | Authority | DB commit success then HTTP response lost | Durable transition, reconcile |
| R20 | Authority | Revoke token after grant already revoked | No privilege resurrection |
| R21 | Authority | Grant family revoke | Correct effective scope |
| R22 | Authority | Refresh token revoke policy | Accurate grant-family effects |
| R23 | Authority | OAuth client disabled | Separate disable vs revoke semantics |
| R24 | Authority | User logout without AS revoke | No fake TOKEN_STATE_REVOKED |
| R25 | Authority | AS version race | Monotonic state version |
| R26 | Authority | Revoke due compromised DPoP key | Correct target scope/proof behavior |
| R27 | Authority | Revoke due mTLS cert compromise | Correct binding family scope |
| R28 | Authority | Wrong issuer token ID collision | Namespace separation |
| R29 | Authority | Production vs staging token IDs | No mixed audit |
| R30 | Authority | Old state restored from backup | Reconcile before readiness |
| R31 | Outbox | State and outbox same DB transaction | Atomic commit/rollback |
| R32 | Outbox | State committed, publisher crashes | Pending durable event |
| R33 | Outbox | Broker ack lost | Safe duplicate publish |
| R34 | Outbox | Publisher retries event | Same event ID, deduped |
| R35 | Outbox | Publisher outbox age exceeds threshold | Alert |
| R36 | Outbox | Broker partition unavailable | Backlog/monitor; no false success |
| R37 | Outbox | Audit sink unavailable | Durable spool and EVIDENCE_INCOMPLETE |
| R38 | Outbox | Outbox insert fails | High-risk policy transaction outcome consistent |
| R39 | Outbox | Event schema version unknown | Reject/quarantine, alert |
| R40 | Outbox | Event payload has raw token | Security test fails |
| R41 | Event | Same revoke event delivered twice | Idempotent consumer |
| R42 | Event | v44 arrives before v42 | No rollback to older state |
| R43 | Event | Event has mismatched issuer | Reject/ignore safely |
| R44 | Event | Event forged by unauthorized producer | Producer ACL/auth integrity denies |
| R45 | Event | Reason field includes log newline injection | Structured escaping |
| R46 | Event | Missing targetRef but token-specific event | Quarantine/error, not silently applied |
| R47 | Event | Old HMAC key version | Managed migration/correlation |
| R48 | Event | Event says GRANT_FAMILY but consumer only knows token | No false full-apply ACK |
| R49 | Event | Unexpected target_type enum | Fail safe, alert contract drift |
| R50 | Event | One operation revokes many tokens | Distinct scope and evidence |
| R51 | RS cache | L2 Redis invalidated, L1 stale | Test catches cached allow |
| R52 | RS cache | L1 invalidated, L2 stale | Test catches repopulation |
| R53 | RS cache | Cache NO_MATCH for revoked token | Distinct from FAILED |
| R54 | RS cache | Invalidation cache API throws | FAILED ack, alert |
| R55 | RS cache | Old active loader finishes after invalidate | Generation fencing blocks resurrection |
| R56 | RS cache | Entry hard TTL exceeds token exp | Reject unsafe entry |
| R57 | RS cache | Sliding TTL extends verified principal | Test fails |
| R58 | RS cache | Cache positive without issuer/audience context | Reject collision |
| R59 | RS cache | AS outage + new token MISS | Fail closed |
| R60 | RS cache | AS outage + valid positive HIT | Only if risk policy permits |
| R61 | RS cache | Redis unavailable | Safe introspection or deny |
| R62 | RS cache | RS pod restarts after revoke | Sync generation before serving |
| R63 | RS cache | Pod offline during event | Missing ack/replay |
| R64 | RS cache | Broker redelivery after restart | Idempotent apply |
| R65 | RS cache | Cache entry from another RS caller | Reject wrong context |
| R66 | Enforcement | Request with token after fresh active=false | No Authentication |
| R67 | Enforcement | Observed allow after AS commit | Record alert with controlled evidence |
| R68 | Enforcement | In-flight request authn before AS commit | Correct policy classification |
| R69 | Enforcement | High-risk mutation commit after revoke | Freshness contract and side effects tested |
| R70 | Enforcement | Payments token sent to Orders | Wrong audience deny, not revoke |
| R71 | Enforcement | Tenant B access denied to A data | Not mislabeled revoke |
| R72 | Enforcement | DPoP-bound token lacks proof | Deny even on cache HIT |
| R73 | Enforcement | mTLS-bound token wrong cert | Deny even on cache HIT |
| R74 | Enforcement | Role removed but token remains active | Authorization change not fake revoke |
| R75 | Enforcement | Authn denied but queue event emitted | Test fails |
| R76 | Timing | AS/RS clocks synchronized | Lag within measured error |
| R77 | Timing | RS clock ahead/behind AS | Flag unreliable, no clamp to zero |
| R78 | Timing | Outbox publish lag over SLO | Alert |
| R79 | Timing | RS apply lag over SLO | Alert |
| R80 | Timing | One RS has no ack | Mark UNKNOWN/OVERDUE |
| R81 | Timing | Inventory has 10 pods but only 8 ack | Coverage not 100% |
| R82 | Timing | Pod decommissioned legitimately | Denominator adjusts by time |
| R83 | Timing | New pod starts with stale snapshot | Not ready/deny |
| R84 | Timing | AS Region B stale active=true | Detect replica lag |
| R85 | Timing | P99 fine but missing operations | SLO not falsely green |
| R86 | Audit | AS commit event without actor verification | Reject/flag |
| R87 | Audit | Event ID duplicated | Deduped without lost evidence |
| R88 | Audit | Operation ID joined across retries | Correct single workflow |
| R89 | Audit | TokenRef generated from raw token prefix | Test rejects design |
| R90 | Audit | TokenRef uses domain-separated HMAC | Deterministic under authorized key |
| R91 | Audit | HMAC key rotated | Versioned refs and restricted mapping |
| R92 | Audit | TokenRef appears in Prometheus label | Privacy/cardinality test fails |
| R93 | Audit | Raw Authorization header in logs | Redaction test fails |
| R94 | Audit | Introspection form token in traces | Redaction test fails |
| R95 | Audit | Free-text reason contains PII | Sanitized/denied |
| R96 | Audit | Tenant B views tenant A audit | Access denied |
| R97 | Audit | Audit record modified | Integrity verification fails |
| R98 | Audit | Audit pipeline loses sample | Gap/sequence/lag alert |
| R99 | Audit | Auditor exports records | Query/export access audit |
| R100 | Positive | Controlled revoked-token probe across expected RS | Deny with documented coverage |

### 19.1. Ưu tiên cho pull request

Tối thiểu nên có:
 
1. State and outbox atomic transaction.
2. One real revoke vs idempotent no-op.
3. Correct schema/event ID/operation ID/tokenRef without raw token.
4. Duplicate/out-of-order version handling.
5. RS L1/L2 cache invalidation and stale-loader race.
6. Unknown AS outcome/caller auth error classification.
7. Positive allow trước revoke và negative deny sau revoke khi fresh state.
8. SLO coverage accounting và missing ACK.
9. No business side effect khi authn đã bị từ chối.
10. Redaction, actor authorization và tenant isolation.

Tests trên mỗi PR có thể nhanh với fake clock, in-memory outbox test DB và mock AS/RS. Nightly/security pipeline chạy broker/Redis/Testcontainers multi-region emulation và concurrency chaos.

### 19.2. Positive controls chống PASS giả

~~~text
Before revoke:
  valid T1, authorized Orders resource -> 200
After AS authoritative revoke and state observed:
  T1 -> token-level reject according to freshness policy
Always:
  unrelated valid T2 -> still authorized according to policy
  wrong issuer/audience -> denied for independent reasons
~~~

Nếu tất cả API requests trả 503 do AS mock down, negative tests sẽ pass giả. Phải kiểm **healthy positive controls** để chắc rằng suite đo đúng revocation semantics.

### 19.3. Assertions không chỉ status

Một 401 sau revoke là cần thiết ở endpoint thuộc coverage, nhưng không đủ nếu:
 
- Order/refund đã commit trước khi filter deny.
- Event/job/export vẫn được enqueue.
- Cache vẫn giữ positive entry ở pod khác.
- Audit ghi commit giả trong khi AS rollback.
- Một RS region không nhận event.
- Token/user secret lộ qua log/trace.

Security acceptance phải bao gồm **state, side effects, event delivery, cache generations, privacy và coverage**.

### 19.4. Các tầng kiểm thử

| Tier | Nội dung |
| --- | --- |
| Unit | Event schema, HMAC ref, reason enum, version fence, lag formulas |
| AS DB integration | Transactional revocation state + outbox + idempotency |
| Broker integration | Duplicate/out-of-order/replay/backlog |
| RS cache integration | L1/L2 invalidation, cache loader race, TTL |
| HTTP Spring integration | OpaqueTokenIntrospector → Bearer filter → 401/403, no business mutation |
| Multi-region/simulation | Clock skew, stale AS replica, missing pod, failover |
| Security/privacy | Log redaction, audit ACL, tamper-evidence, HMAC key controls |
| Operations | Dashboard alerts, incident runbook, recovery evidence |

## 20. Incident runbook: nghi ngờ token đã revoked nhưng còn được dùng

### 20.1. Kích hoạt incident

Những signals nên mở điều tra:
 
- Controlled probe cho revoked token vẫn được accepted ở RS thuộc scope.
- Observed RS_TOKEN_AUTHN_ALLOWED có tokenRef trùng AS authoritative revoke event, sau commit theo clock tolerance.
- RS/region invalidation ACK mất quá risk-based SLO.
- AS replicas trả active results bất đồng sau revoke.
- Outbox pending/broker lag vượt threshold cho high-risk revocation.
- Security audit pipeline mất dữ liệu hoặc token/secret lộ trong logs.
- Một admin báo “revoke thành công” nhưng ứng dụng vẫn dùng được session theo contract cần stop.

### 20.2. Trình tự triage

~~~text
1. Identify incident operation ID, issuer and target scope.
2. Verify authenticated actor/approval and AS authoritative commit.
3. Confirm actual token/grant state and monotonically increasing version.
4. Inspect outbox pending, broker publish ack and consumer lag.
5. Determine expected RS instances and affected regions/audiences.
6. Compare RS acks: applied version, L1/L2 cache result, timestamps.
7. Check AS replicas for stale active=true and trust configuration.
8. Check RS cache hard TTL, stale loader, old pod/startup snapshots.
9. Investigate observed allows and business actions after AS commit.
10. Contain high-risk routes/issuance/credentials according to policy.
11. Repair event delivery, revalidate/reconcile token state and cache.
12. Validate using authorized synthetic probes and positive controls.
13. Restore traffic gradually, verify SLO and audit completeness.
14. Record evidence gaps, impact, root cause, follow-up and notification.
~~~

Không cần gửi raw token trong incident chat. Dùng restricted incident correlation service và references tới secure audit records.

### 20.3. Cách phân loại mức độ

| Evidence | Hướng xử lý |
| --- | --- |
| AS request received nhưng chưa commit | Revoke operation outcome unresolved, investigate DB |
| AS committed nhưng outbox chưa publish | AS publisher/broker bottleneck |
| Event published nhưng một RS chưa ACK | Consumer/pod/region lag |
| ACK applied nhưng allow vẫn quan sát được | Cache/policy race, in-flight classification hoặc stale AS |
| Deny observed tại một RS nhưng missing others | Coverage gap, không đóng incident |
| AS active:false nhưng business action vẫn commit | Authentication enforcement ordering/side effect bug |
| RS AS caller HTTP 401 | Credential/config issue, không tự gọi user token revoked |
| Logger chứa raw token | Credential disclosure incident, revoke/rotate theo policy |
| Audit record missing sau AS commit | Evidence gap/compliance incident, forensic reconciliation |

### 20.4. Containment không được làm gì?

Sai:
 
- Tắt BearerTokenAuthenticationFilter để tránh AS timeout.
- Cho allow-all khi cache invalidation bus lỗi.
- Gia hạn cached principal quá `exp`.
- Bỏ kiểm audience hoặc tenant để “khôi phục availability”.
- Gửi raw token/refresh token vào Slack/ticket để đối chiếu.
- Tự sửa audit event cũ thành “DENIED” khi chưa có chứng cứ.
- Xóa audit backlog khi broker đầy để dashboard xanh.
- Dùng credentials của RS khác để introspect token chưa được authorized.

Hành động an toàn hơn, tùy incident policy:
 
- Tạm disable high-risk refund/admin export routes.
- Fail closed cache misses khi AS unavailable.
- Rotate/repair RS caller credentials và truststore.
- Giảm cache TTL hoặc force generation bump khi có đủ control/evidence.
- Replay verified events với idempotent consumer.
- Cô lập region stale và sửa AS read replica state.
- Thực hiện token/grant family revocation bổ sung nếu risk assessment yêu cầu.

### 20.5. Recovery evidence cho từng RS

Một bảng điều tra:
 
| RS / Region | Expected? | Last version applied | L1/L2 status | Last observed allow | First observed deny | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| Orders/A | Yes | 42 | Applied/Applied | 10:00:00.120 | 10:00:00.320 | Observed deny after stale allow |
| Orders/B | Yes | 42 | Applied/Applied | Not observed | 10:00:00.410 | Observed deny, no last allow proof |
| Payments/A | If token aud eligible | 42 or no match | No match | None | Wrong-aud reject | Audience restricted |
| Reports/B | Yes if grant family scope | Missing | Unknown | Unknown | Unknown | Open gap, not complete |

Timestamps/IDs giả lập. A record "First observed deny" không phải bằng chứng mọi APIs/requests khác bị deny; nếu production không thể dùng token probes an toàn, nêu rõ methodology thay thế và limits.

### 20.6. Tiêu chí đóng incident

Cần:
 
1. AS authoritative state/version/revocation scope đã xác nhận.
2. Outbox pending, broker delivery và audit sink đều reconciled theo contract.
3. Expected RS/region coverage đạt yêu cầu, không missing high-risk unknown consumers.
4. Cache generations/freshness và AS replica consistency đã được kiểm.
5. Bất kỳ observed allow sau revoke được phân tích theo policy/in-flight boundaries.
6. Sensitive business side effects/financial/tenant impact đã được điều tra.
7. No raw token/secret disclosure còn chưa xử lý.
8. Runbook fixes/regression tests/alerts được gắn owner và review.
9. Legal/privacy reporting theo chính sách nếu có data exposure.
10. Incident report ghi **evidence limitations**, không tự phóng đại độ chắc chắn.

### 20.7. Postmortem questions

- Revoke HTTP 200 có bị đánh đồng với enforcement complete?
- Có dual-write gap giữa DB commit và event publish?
- Cache có L1/L2 nào chưa invalidated? Có stale loader race?
- AS replica region nào còn trả active=true sau commit?
- RS nào thiếu ACK và vì sao inventory coverage sai?
- Clock skew có tạo lag âm hoặc SLO pass giả?
- Có per-request allow after commit, từ cache hay AS?
- Có mutation commit sau authn deny hoặc sau business revalidation requirement?
- Có raw tokens/basic secrets trong logs/traces/incident ticket?
- Contract/CI test nào thiếu để lỗi lặp lại?

## 21. Checklist production cho Audit revocation

### 21.1. AS và semantics

1. **RFC 7009:** Biết HTTP 200 không xác nhận token trước đó active?
2. **RFC 7662:** `active:false` là negative result, không tự là reason revoked?
3. **Caller identity:** Revoke client/admin và RS introspection caller được phân biệt?
4. **Authorization:** Caller chỉ revoke target/grant thuộc quyền?
5. **Target scope:** Audit ghi access token/refresh/grant family theo policy?
6. **Token state:** Authoritative store là nguồn chân lý, không phải UI success toast?
7. **Atomic change:** ACTIVE→REVOKED update có concurrency/idempotency?
8. **Noop:** Already inactive/unknown không tạo fake state changed?
9. **Grant effects:** Quy tắc cascade/family revocation rõ?
10. **Issuer:** Token IDs được namespace theo issuer/realm/environment?
11. **Time:** Có AS committed-at evidence và version?
12. **Policy:** Có version của revoke/issuance/verification policy?

### 21.2. Event schema và trust

13. **Event IDs:** Unique event_id và operation_id riêng?
14. **TargetRef:** Không lưu raw access/refresh token trong event?
15. **HMAC:** Nếu dùng fingerprint, key được bảo vệ/domain separated?
16. **Key rotation:** Versioned token references và migration theo retention?
17. **Actor:** Lấy verified identity, không tin X-Actor header?
18. **Reason codes:** Enum/sanitized, không free-text PII?
19. **Approvals:** Admin actions có ticket/MFA provenance theo policy?
20. **Versions:** State version monotonic theo aggregate?
21. **Schema:** Có version và backward-compatible rollout?
22. **Producer auth:** Broker ACL/signature/trusted publisher?
23. **Scope:** Grant family events không bị mô tả thành token-only?
24. **Privacy:** Audit event không chứa full principal claims?

### 21.3. Outbox, broker và delivery

25. **Transaction:** State change và outbox record cùng DB transaction?
26. **Rollback:** State rollback thì outbox không publish fake commit?
27. **Publisher:** Có retry/pending age/ack metrics?
28. **Duplicate:** Consumer idempotent theo event ID?
29. **Out-of-order:** Version fencing không đưa token trở lại active?
30. **DLQ:** Event parse/authorization failure không bị bỏ im lặng?
31. **Replay:** RS restart có replay/snapshot contract?
32. **Audit sink:** Durable ingestion/replay nếu downstream down?
33. **Delivery lag:** Có metric theo consumer group/region?
34. **Backpressure:** Broker outage không làm authn fail open?
35. **Security event:** Unauthorized producer không publish revoke giả?
36. **No exactly-once claim:** Guarantee mô tả trung thực, có reconciliation?

### 21.4. RS enforcement và cache

37. **L1/L2:** Invalidation bao phủ mọi cache layers?
38. **Cache context:** Issuer/RS caller/audience/policy gắn cache keys?
39. **Cache hard TTL:** Không vượt `exp` và risk TTL?
40. **Revocation freshness:** Policy khác nhau cho read vs refund/admin?
41. **Stale loader:** Có generation fence chống cache resurrection?
42. **Consumer ack:** Ghi instance, region, event ID, state version?
43. **Result types:** NO_MATCH/FAILED/APPLIED rõ semantics?
44. **RS inventory:** Có danh sách eligible pods/regions đúng time window?
45. **New pods:** Startup không dùng stale persisted principal?
46. **AS timeout:** Cache miss fail closed, không tạo principal mặc định?
47. **RS Basic error:** AS 401 caller không bị gọi user revoked?
48. **Scope/tenant:** Authorization denies không bị mislabeled revocation?
49. **DPoP/mTLS:** Sender binding vẫn check mỗi request?
50. **Side effects:** Authn deny không chạy business mutation/queue?

### 21.5. SLO, logs và metrics

51. **Mốc bắt đầu:** Tính từ AS commit, không chỉ client HTTP 200?
52. **Mốc kết thúc:** Apply ACK khác first observed deny được phân biệt?
53. **Clocks:** Đồng bộ/uncertainty, monotonic duration ở local process?
54. **Coverage:** Denominator gồm expected RS instances?
55. **Missing ACK:** Mark overdue/unknown, không lag=0?
56. **p99:** Có count/missing coverage cạnh percentile?
57. **Risk SLO:** Admin/high-risk có policy freshness rõ?
58. **Metrics labels:** Không chứa tokenRef, user/tenant IDs?
59. **Introspection:** Active/inactive/unavailable metrics tách biệt?
60. **Revoked allow:** Có cách phát hiện controlled allow-after-revoke?
61. **Trace:** Không ghi raw token/secret/DPoP proof?
62. **Sampling:** Không dùng traces sampled để claim no unauthorized allow?
63. **Alerts:** Outbox age, broker lag, AS stale, missing RS ACK, audit gaps?
64. **Correlation:** Authorized link operation_id/event_id/issuer_ref?

### 21.6. Audit integrity, privacy và vận hành

65. **Append-only:** Producer không UPDATE/DELETE history tùy tiện?
66. **Integrity:** Tamper-evident verification/anchoring phù hợp risk?
67. **Audit-of-audit:** Investigators' queries/exports được log?
68. **Access control:** Tenant B không đọc audit tenant A?
69. **Retention:** Có data minimization, deletion/hold policy rõ?
70. **Encryption:** At rest/in transit, KMS/key rotation?
71. **AS backup:** Restore không làm mất revocation evidence?
72. **Failover:** AS replica stale được phát hiện/contain?
73. **Incident runbook:** Có quy trình triage/containment/recovery?
74. **Positive controls:** Valid token trước revoke thực sự được allow theo policy?
75. **Negative controls:** Revoked token bị deny khi state fresh đúng?
76. **Concurrency tests:** Multiple revoke events/duplicate/old loader races?
77. **Mock AS:** RFC 7009/7662 errors được phân biệt trong tests?
78. **Broker tests:** Outbox crash/retry/replay và consumer gaps?
79. **Multi-region:** Coverage/timing/clock skew được fault inject?
80. **Security gate:** Bỏ version fence/cache invalidation hoặc redaction phải khiến tests fail?

### 21.7. Cách tự đánh giá mức độ hoàn thiện

| Mức | Bằng chứng |
| --- | --- |
| Chưa đủ | Chỉ ghi HTTP 200 revoke và một log “revoked” |
| Cơ bản | Có AS authoritative state/actor/time, đúng RFC semantics |
| Tốt | Có outbox, tokenRef privacy, RS cache ACK, SLO monitor |
| Mạnh | Có version fencing, multi-region, missing evidence, race/chaos tests |
| Vận hành được | Có incident runbook, forensic privacy/retention, audit integrity và CI gates |

Bảng này là khung tự đánh giá học tập, không phải security certification framework.

## 22. Lab: dựng chứng cứ thu hồi token end-to-end

### 22.1. Mục tiêu

Dùng môi trường **test với opaque tokens tổng hợp**: AS token state store, transactional outbox, event broker/test bus, Orders RS với L1/L2 positive cache, và security audit sink. Thực hiện revoke một token rồi đo **AS commit, event publication, RS invalidation và observed deny**. Không dùng production access tokens hay real user data.

### 22.2. Fixtures giả lập

~~~text
Issuer: https://auth.test.local
Token T1: ot_synthetic_T1, aud=Orders, initially active
Token T2: ot_synthetic_T2, aud=Orders, remains active
RS: Orders region A and Orders region B
Cache: positive TTL=3s (test-only), no sliding extension
Audit: restricted event store with operation ID and tokenRef
~~~

TTL 3 giây là giá trị lab, **không phải production recommendation**. Dùng fake clock/ticker và barrier/latch thay vì `Thread.sleep` tùy tiện.

### 22.3. Happy-path

~~~text
1. GET with T1 -> 200 (authorized object): positive control.
2. AS receives authorized revoke request for T1.
3. Assert exactly one authoritative state transition.
4. Assert outbox record contains tokenRef, not raw T1.
5. Publish event; assert broker event_id/version/issuer.
6. Orders A/B invalidate all applicable cache layers.
7. Assert each RS emits truthful apply ACK.
8. GET with T1 -> 401 after defined freshness conditions.
9. GET with T2 still succeeds: unrelated token positive control.
10. Audit joins AS commit, publish, apply and observed deny.
~~~

Không coi HTTP 200 revoke hoặc một broker ACK là chứng minh toàn bộ workflow hoàn tất.

### 22.4. Crash-before-publish

~~~text
Begin AS transaction: revoke T1 and insert outbox.
Commit succeeds.
Simulate publisher crash before publish.
Expected: DB state REVOKED; outbox PENDING.
Restart publisher.
Expected: event published, RS invalidate and ACK.
~~~

Nếu event được phát lặp do ack lost, consumer cần idempotent theo event ID/version. Nếu token state revoked nhưng outbox không có record, implementation cần sửa atomicity.

### 22.5. Stale loader race

~~~text
RS starts loading T1; AS old replica will reply active=true slowly.
AS commits revoke T1 v42.
RS receives v42 and invalidates positive cache.
Old active=true reply arrives from in-flight request.
Cache put tries to store old generation.
Expected: rejected by fencing; no token resurrection.
~~~

Điều khiển bằng deterministic concurrency primitives. Nếu AS introspection không mang version, dùng RS cache generation/load fencing hoặc authoritative recheck theo design, không giả định metadata tự có.

### 22.6. Missing ACK trong multi-region

~~~text
Expected eligible RS pods: A1, A2, B1, B2.
Observed ACKs: A1, A2, B1.
B2 unreachable.
Expected: coverage 3/4, not 100%.
          B2 becomes MISSING/OVERDUE after SLO.
          No fully-propagated status.
~~~

Nếu B2 thật sự đã decommission trước revoke, inventory cần evidence theo time window; không xóa khỏi denominator chỉ vì pod không phản hồi.

### 22.7. Privacy exercise

Cố tình mô phỏng interceptor ghi form token hoặc Authorization header; test phải phát hiện và fail nếu log/traces/CI artifact chứa raw Bearer T1 hoặc RS client secret. Thực hiện log redaction ở proxy, HTTP client, AS, RS và event publisher. TokenRef được HMAC vẫn là pseudonymous sensitive data, không đưa vào metric labels.

### 22.8. Lab rubric

| Phần | Pass khi |
| --- | --- |
| Protocol | RFC 7009 success không bị coi all-RS-ack |
| Authority | State and outbox atomic; transition truthful |
| Delivery | Duplicate/out-of-order safe |
| Enforcement | L1/L2 invalidation và stale-loader fencing |
| SLO | Coverage/missing ACK/clock uncertainty được thể hiện |
| Privacy | Không log raw token/secret/PII |
| Positive controls | T2 vẫn authorized |
| Outage | AS unavailable + cache MISS fail closed |
| Forensics | Protected correlation, auditable and tamper-evident |
| Recovery | Alerts/runbook định vị failures mà không đoán mò |

### 22.9. Câu hỏi tự đánh giá

- AS HTTP 200 revoke đủ chứng minh token trước đó active không?
- RFC 7662 `active:false` đủ chứng minh nguyên nhân revoked không?
- RS không có request sau revoke thì có thể ghi observed deny không?
- Consumer ACK nhưng in-flight request vẫn thành công phải diễn giải thế nào?
- Nếu audit sink không ingest events, p99 bị lệch như thế nào?
- Nếu HMAC tokenRef ổn định qua nhiều services, ai được phép xem?
- Điều gì ngăn delayed `active:true` ghi đè revoked generation?
- Suite có positive controls để phát hiện “tất cả request đều 401/503” không?

## 23. Kết luận: audit revocation là chuỗi chứng cứ, không phải một log

Với opaque access token, AS xác minh hiệu lực qua introspection và RS có thể cache quyết định đã xác minh trong thời gian giới hạn. Revocation vì vậy là **bài toán authority, propagation, enforcement và observability**.

Những nguyên tắc cần nhớ:

1. **Phân biệt request, commit, publish, apply, deny.** HTTP 200 revoke không chứng minh token trước đó active hoặc mọi RS đã ngừng cho phép.
2. **Hiểu đúng RFC 7662:** `active:false` không tự nêu reason revoked; có thể là unknown, expired hoặc không được introspect theo caller context.
3. **Chỉ audit state change thật:** `TOKEN_STATE_REVOKED` dựa vào AS authoritative commit, không chỉ controller log hoặc UI toast.
4. **Không log Bearer token:** Dùng AS internal ID, operation ID hoặc domain-separated keyed HMAC, hạn chế quyền query và retention.
5. **Transactional outbox và idempotency:** Token state cùng durable event, broker at-least-once và consumer version fencing.
6. **Chặn cache stale:** L1/L2 invalidation, hard TTL không quá `exp` và chống delayed positive loader.
7. **Đo propagation trung thực:** Lag p99 phải đi cùng expected RS coverage, missing ACK và clock uncertainty.
8. **Định nghĩa security SLO theo risk:** Admin, refund, export có freshness/in-flight contract khác read-only.
9. **Không nhầm authorization deny với revoked:** Wrong audience, insufficient scope, tenant/ACL hoặc AS outage là nhóm kết quả riêng.
10. **Audit có tính toàn vẹn và quyền riêng tư:** Event producer auth, tamper-evidence, RBAC, access audit và retention.
11. **Kiểm thử end-to-end:** AS/DB/outbox/broker/RS/cache/side effects/regions/privacy, kèm positive controls.
12. **Incident closure cần bằng chứng:** Một region probe deny hoặc một broker ACK không cho phép claim “đã hoàn tất mọi điểm thực thi”.

Tóm tắt:

~~~text
AUTHORIZED REVOKE REQUEST
   -> AS authoritative token/grant state change
   -> same-transaction audit outbox
   -> trusted, idempotent broker delivery
   -> RS L1/L2 invalidation and generation fencing
   -> RS fresh introspection / bounded cache freshness
   -> token-level deny for affected requests
   -> no unauthorized protected business side effect
   -> protected and correlated audit records
   -> coverage-aware SLO and incident evidence review
~~~

**Câu hỏi cần trả lời không chỉ là “token đã bị thu hồi chưa?”, mà là “bằng chứng nào chứng minh AS đã thay đổi trạng thái, những điểm thực thi nào đã nhận thay đổi đó, chúng ngừng chấp nhận trong khoảng thời gian nào và phép đo còn giới hạn gì?”**

## Tiêu chuẩn và tài liệu tham khảo

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint, success responses cho invalid token, grant effects và propagation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, caller permissions, optional metadata, caching và privacy.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, grants, access/refresh token lifecycle và client authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): credential sensitivity, `invalid_token` và `insufficient_scope`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token leakage, token theft mitigation và resource restrictions.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource targeting trong multi-RS.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound token validation.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens, replay protection.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): configuring `OpaqueTokenIntrospector` and resource server authentication.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): instrumentation interface.
- [Spring Security — BearerTokenAuthenticationFilter API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/authentication/BearerTokenAuthenticationFilter.html): Bearer request authentication boundary.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): testing resource server filters and authorization.
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): transaction boundaries for outbox.
- [Micrometer — Reference Documentation](https://docs.micrometer.io/micrometer/reference/): counters/timers/histograms and metric tags.
- [OpenTelemetry — Concepts](https://opentelemetry.io/docs/concepts/): traces, spans, links và sampling.
- [OpenTelemetry — Security](https://opentelemetry.io/docs/security/): sensitive telemetry and collector security.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): log management/access/retention principles.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): event logging, sensitive data exclusion and log injection.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): token validation does not replace tenant/object ACL.
