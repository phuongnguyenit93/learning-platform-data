# Backup và restore cho OAuth 2.0 opaque access token: bảo toàn trạng thái, khóa và revocation

## 1. Vì sao backup/restore của opaque token cần kỷ luật đặc biệt?

Trong OAuth 2.0 opaque access token, Resource Server (RS) thường không tự giải mã và xác minh token như một JWT access token có chữ ký. RS gửi token tới Authorization Server (AS) qua **token introspection** theo RFC 7662 để biết token còn active hay không và lấy metadata theo hợp đồng của hệ thống. Vì vậy trạng thái token, grant, refresh-token family, revocation và policy ở AS là một phần của **security control plane**.

Một sự cố database, ransomware, mất region hoặc thao tác vận hành sai có thể làm mất dữ liệu AS. Backup giúp khôi phục dịch vụ, nhưng restore một snapshot cũ có thể tạo ra rủi ro nghiêm trọng: **token đã bị thu hồi sau thời điểm snapshot có thể xuất hiện trở lại dưới trạng thái active** nếu revocation history bị rollback.

Ví dụ:

```text
12:00:00  Backup AS database: token T is active
12:03:00  User/admin revokes T
12:05:00  AS records revocation
12:10:00  Database is lost
12:15:00  Restore snapshot from 12:00
12:16:00  Introspection reads restored row: active=true
```

Nếu chỉ khôi phục database mà không replay revocation events hoặc không áp dụng cơ chế fencing, AS có thể phát `active=true` cho T. RS nhận kết quả tin cậy từ AS và cho request đi tiếp. **Backup có thể phục hồi availability nhưng đồng thời phá vỡ security correctness nếu dữ liệu được khôi phục không nhất quán.**

Bài này thuộc chương **Operations**, đề mục **Backup và restore**, module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Phạm vi gồm opaque token, introspection, scope, audience, expiration, revocation, caching và resilience. Trọng tâm là vận hành backup/restore AS và RS sao cho không làm sống lại token đã hết hạn/thu hồi, không mất refresh-token rotation state và không làm lộ bearer credentials.

> **Bất biến phục hồi:** Nếu hệ thống không chứng minh được revocation history và token state đã được phục hồi đầy đủ, phải **fail closed** hoặc vô hiệu hóa một cách có kiểm soát các token thuộc vùng dữ liệu không chắc chắn. Không dùng snapshot cũ để tự động chấp nhận token active.

## 2. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt dữ liệu authoritative của AS với cache/runtime state của RS.
2. Xác định những bảng, event streams, cấu hình và secrets cần backup.
3. Thiết kế consistent database snapshot cùng WAL/CDC/revocation log.
4. Đặt RPO, RTO, retention và backup frequency theo risk tier.
5. Bảo vệ backup bằng encryption, immutable storage, separation of duties và kiểm soát truy cập.
6. Lập kế hoạch backup/restore HMAC lookup keys, encryption keys, TLS certificates và AS Client credentials.
7. Giải thích vì sao không được khôi phục positive token cache như dữ liệu active authoritative.
8. Ngăn token revoked/expired bị hồi sinh bằng replay revocation events, monotonic epoch/fencing hoặc invalidation toàn bộ token generation.
9. Khôi phục refresh-token family/rotation/reuse-detection state an toàn.
10. Xử lý tình huống mất revocation history hoặc mất key material.
11. Thiết kế thứ tự restore, isolation, canary verification và controlled traffic reopening.
12. Kiểm thử active/inactive, expiry, audience, scope, tenant, revoked token và AS caller authentication sau restore.
13. Thiết lập metrics, audit, alerts và restore drills định kỳ.
14. Đánh giá rủi ro split-brain, stale replica, backup compromise và rollback attack.
15. Xây runbook có người chịu trách nhiệm, bằng chứng và tiêu chí rollback.

**Phạm vi ví dụ:** AS dùng relational database và có thể dùng WAL/CDC hoặc append-only revocation event store; RS có cache local/L2; secrets được quản lý bởi KMS/HSM hoặc secret manager. Các chi tiết PostgreSQL/Redis chỉ là ví dụ triển khai, không phải yêu cầu của OAuth RFC.

## 3. Vai trò và luồng dữ liệu liên quan tới backup

```mermaid
flowchart LR
    C[OAuth Client] -->|Issue / refresh| AS[Authorization Server]
    AS --> DB[(Authoritative token and grant DB)]
    AS --> RV[(Durable revocation ledger / WAL)]
    AS --> KMS[KMS / HSM / Secret Manager]
    RS[Resource Server] -->|POST introspection| AS
    RS --> L1[L1 in-memory cache]
    RS --> L2[(L2 distributed cache)]
    DB --> B[(Encrypted immutable backups)]
    RV --> B
    KMS --> KR[Protected key recovery process]
    IaC[Versioned config / IaC] --> B
```

AS quyết định trạng thái token và trả introspection result. RS dùng kết quả đó để authentication, rồi kiểm scope, audience và authorization policy. Backup plan phải bảo toàn các thành phần có ảnh hưởng tới quyết định đó.

### 3.1. AS là nguồn authoritative

Database/token store và revocation history ở AS (hoặc backing service được AS tin cậy) là nơi quyết định token active/revoked. RS cache là bản sao có giới hạn thời gian và freshness, không được dùng làm nguồn phục hồi authoritative.

### 3.2. RS vẫn có dữ liệu vận hành cần bảo vệ

RS cần cấu hình trusted issuer/introspection endpoint, client authentication, CA/truststore, authorization rules, route policy và cache policy. Các cấu hình này nên được version hóa và có khả năng tái triển khai; không nhất thiết backup process memory.

### 3.3. KMS/secret manager có recovery riêng

Database backup được mã hóa bằng một key. Nếu mất key giải mã, backup không dùng được. Nếu mất HMAC key để tra cứu token handle, AS có thể không tìm được records theo token presented. Vì vậy recovery key material là dependency bắt buộc, nhưng quyền khôi phục phải được tách biệt.

## 4. Backup những gì?

| Thành phần | Vai trò | Cần backup? | Ghi chú phục hồi |
|---|---|---|---|
| Opaque token records/handle digests | Tra cứu token, active state, expiry và metadata | Có | Giữ integrity và schema version. |
| Grant/authorization records | Client, subject, consent, grant context | Có | Khôi phục nhất quán với token records. |
| Revocation records/events | Chặn token đã revoke | **Bắt buộc** | Phải replay mọi event sau snapshot hoặc áp dụng fencing. |
| Refresh-token family state | Rotation, reuse detection, revocation chain | **Bắt buộc** | Không khôi phục stale family state rồi chấp nhận refresh token cũ. |
| Client registry | Client IDs, auth method, allowed grants/scopes | Có | Secrets lưu/backup riêng, không plain text. |
| Scope/audience/resource policies | Quyền và resource binding | Có | Giữ policy version tương thích với tokens còn sống. |
| Signing/encryption/HMAC keys | Mã hóa, lookup, client auth hoặc token generation nếu dùng | Có, qua KMS/HSM | Không nhúng plaintext key vào DB dump. |
| TLS certificates/trust roots | AS/RS channel security | Có kế hoạch | Khôi phục đúng chain, private key và rotation state. |
| AS/RS configuration | Endpoint, timeout, cache, authorization, trust | Có | Ưu tiên IaC/config versioned + secrets references. |
| Audit events | Điều tra issuance, revoke, admin action | Theo policy | Không ghi raw access token/refresh token. |
| Redis positive cache | Derived verified snapshots | Thường không cần authoritative backup | Flush/rebuild; không trust snapshot cũ. |
| RS in-memory cache/futures | Runtime optimization | Không | Không khôi phục; restart tạo state sạch. |
| Logs/traces/metrics | Observability | Theo retention riêng | Redact token/secret/PII; không coi log là token DB. |
| Deployment manifests/IaC | Rebuild AS/RS infrastructure | Có | Version, review và kiểm soát thay đổi. |

### 4.1. Backup không có nghĩa sao chép mọi thứ

Không cần backup mọi ephemeral data. In-flight futures, thread pools, connection pools và local caches không có ý nghĩa phục hồi như authoritative state. Khi restart, chúng phải được tạo mới.

### 4.2. Token raw thường không cần lưu

Một thiết kế tốt có thể tạo token ngẫu nhiên entropy cao và chỉ lưu protected digest/lookup handle. Backup record đó đủ để introspect token khi Client gửi lại; **không cần tái tạo raw token** từ backup. Không thêm raw bearer vào backup để “phòng khi cần”.

### 4.3. Không backup token bằng cách export logs

Logs có thể thiếu transactions, trễ ingest, truncate hoặc bị redacted. Chúng không thay database backup/WAL/revocation ledger. Audit logs hỗ trợ điều tra, không phải nguồn phục hồi trạng thái token trừ khi được thiết kế thành event store authoritative.

## 5. Phân biệt authoritative state và derived state

```mermaid
flowchart TD
    ASDB[AS authoritative token/grant state] --> INT[Trusted introspection result]
    REV[Durable revocation history] --> INT
    POL[Trusted issuer/aud/scope policy] --> INT
    INT --> SNAP[Verified snapshot]
    SNAP --> L1[L1 cache]
    SNAP --> L2[L2 cache]
    L1 --> DEC[Per-request authn]
    L2 --> DEC
    DEC --> AUTHZ[Per-request scope/tenant/object policy]
```

### 5.1. Authoritative state phải có backup/recovery evidence

Nếu token record nói active nhưng revocation event đã xảy ra ở event stream mà chưa được áp vào DB snapshot, hai nguồn không nhất quán. Recovery phải có quy tắc transaction/WAL/event replay để đưa chúng về một trạng thái an toàn.

### 5.2. Cache không chứng minh token còn active

Cache snapshot là kết quả verification tại một thời điểm, còn hạn theo absolute deadline và policy. Restore Redis từ snapshot cũ không được tự biến các entries thành current active evidence.

### 5.3. Tombstone khác positive cache

Một tombstone revoke đã biết có thể cần giữ lâu hơn positive snapshot, ít nhất tới khi mọi token/replica/cache không còn có thể chấp nhận credential đó. Durable revocation ledger nên độc lập với ephemeral cache eviction.

### 5.4. Không khôi phục in-flight operation

Một future có thể đã nhận active=true trước sự cố nhưng chưa complete ở một số waiters. Sau process restart không thể tin future đó; xác minh lại từ authoritative state sau khi phục hồi.

## 6. Consistency boundary: database, WAL và revocation events

Một token lifecycle thường gồm nhiều bước:

```text
Issue:
  create token record
  bind client/subject/grant
  store scope/audience/exp
  commit issuance

Revoke:
  append revoke event
  mark token/family inactive
  commit transaction
  publish invalidation to RS/cache
```

Backup phải đảm bảo snapshot và log chain có ranh giới nhất quán. Nếu DB snapshot ở transaction boundary T0, cần đủ WAL/CDC/events để replay đến recovery point T1.

### 6.1. Database snapshot đơn lẻ có thể thiếu event

Nếu DB và revocation stream là hai storage systems khác nhau, backup từng cái vào thời điểm không đồng bộ có thể bỏ mất revoke event hoặc restore event không tương ứng với DB version. Dùng transaction IDs/LSNs/offsets/watermarks hoặc một protocol consistency được thiết kế rõ.

### 6.2. Write-ahead log/PITR

Với relational database như PostgreSQL, base backup cộng WAL archive cho phép point-in-time recovery tới một mốc. Phải kiểm tính liên tục của WAL segments, backup manifest và restore target timestamp. Không tuyên bố PITR thành công chỉ vì base backup file tồn tại.

### 6.3. Event replay phải idempotent

Replay revocation events có thể chạy lại khi recovery thử nhiều lần. Consumer/state reducer phải idempotent theo event ID/sequence; không đảo revoked thành active do duplicate/out-of-order events.

### 6.4. Ordering quan trọng

Nếu issuance event có sequence 100, revoke event 101, recovery không được apply event 100 sau 101 theo kiểu ghi đè state active. Dùng monotonic sequence/version và reject stale state transitions.

## 7. RPO, RTO và security freshness

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa chấp nhận mất khi phục hồi.
- **RTO (Recovery Time Objective):** thời gian tối đa mục tiêu để khôi phục dịch vụ.
- **Revocation freshness SLO:** thời gian tối đa từ authoritative revoke commit tới khi mọi RS không còn chấp nhận token.
- **Key recovery objective:** thời gian cần để lấy lại key material hợp lệ, không hạ thấp key security.
- **Integrity objective:** khả năng chứng minh backup, WAL và event chain không bị sửa đổi.

| Tier | RPO ví dụ | RTO ví dụ | Security recovery |
|---|---:|---:|---|
| Critical admin AS | 0–1 phút | 15–30 phút | Replay revocation, external epoch fencing, fresh-only. |
| Standard production AS | ≤5 phút | ≤1 giờ | Reconcile event log, flush RS positive caches. |
| Non-production | ≤24 giờ | ≤1 ngày | Dùng test-only tokens/clients, không production secrets. |
| Audit archive | Theo retention/legal policy | Theo incident needs | Immutable integrity + restricted access. |

Các con số chỉ là **ví dụ để lập kế hoạch**, không phải chuẩn OAuth hay khuyến nghị áp dụng chung. Nếu revocation không thể chấp nhận mất dù chỉ vài phút, async backup 5 phút là không đủ; cần durable synchronous/near-real-time replication hoặc epoch invalidation strategy.

### 7.1. RPO của database không phải RPO của revocation

Một DB snapshot mới nhưng revocation stream cũ vẫn có thể mất revoke events. Định nghĩa riêng recovery point của **token state**, **revocation ledger** và **refresh-token family**.

### 7.2. RTO không được đạt bằng fail-open

Nếu AS chưa khôi phục được, có thể trả 503 cho protected APIs. Không đưa RS vào chế độ chấp nhận mọi bearer token chỉ để RTO “đẹp”.

### 7.3. Availability và security correctness cùng là recovery objectives

Khôi phục AS process healthy nhưng token revoked được chấp nhận trở lại không phải successful recovery. Release gate cần kiểm both service health và security invariants.

## 8. Thiết kế backup schedule và retention

Một chiến lược điển hình:

- **Base/full backup:** theo lịch phù hợp DB size và RTO.
- **Incremental/differential:** giảm thời gian và storage nếu nền tảng hỗ trợ.
- **WAL/transaction log archive:** liên tục hoặc theo chu kỳ nhỏ để PITR.
- **Revocation event replication:** durable, gần real-time, có offsets/sequence và retention.
- **Configuration/IaC snapshots:** mỗi thay đổi được review/version control.
- **KMS key metadata/backup:** theo key management policy, có recovery access độc lập.
- **Restore drills:** định kỳ, và sau thay đổi schema, DB engine, KMS, revocation architecture.

### 8.1. Retention không chỉ dựa trên dung lượng

Giữ backup đủ lâu cho detection window, legal/incident requirements và khả năng quay lại known-good state. Nhưng retention không được giữ PII/secret lâu hơn policy; có lifecycle/crypto-erasure và access logging.

### 8.2. Backup chain phải có manifest

Mỗi backup set nên lưu: backup ID, source cluster, DB/schema version, snapshot time, WAL start/end LSN, revocation event watermark, key version references, checksum/signature, encryption metadata và completion status.

### 8.3. Bảo vệ khỏi ransomware/attacker đã chiếm AS

Nếu attacker có quyền xóa backup cùng database, recovery không còn. Dùng immutable/WORM storage, separate account/project, credentials riêng, MFA/approval và backup deletion protection.

### 8.4. Không giữ mọi backup trong cùng failure domain

Nếu DB, backup object store, KMS và audit log cùng region/account mà sự cố xóa hết, bản backup vô dụng. Phân tách region/account theo threat model và kiểm cross-region restore.

## 9. Backup encryption và key management

Backup chứa token metadata, grant relationships, subject references và Client configuration; phải mã hóa at rest và in transit. Envelope encryption thường dùng DEK cho data và KEK trong KMS/HSM để bảo vệ DEK.

```mermaid
flowchart TD
    D[AS backup data] --> DEK[Data encryption key]
    DEK --> ENC[Encrypted backup object]
    KEK[KEK in KMS/HSM] --> WRAP[Wrapped DEK]
    WRAP --> ENC
    ENC --> STORE[Immutable backup storage]
    KMSB[Protected KMS recovery / key escrow] --> KEK
```

### 9.1. Phân biệt các key

| Key | Vai trò | Recovery concern |
|---|---|---|
| Backup KEK | Mở DEK để giải mã backup | Mất KEK thì backup không đọc được. |
| DEK | Mã hóa một backup/object | Phải có wrapped DEK và key metadata. |
| Token lookup HMAC key | Tra cứu opaque handle digest | Mất key có thể khiến AS không map raw token về record. |
| Token encryption key (nếu thiết kế có) | Giải mã token/reference payload | Cần key version và controlled rotation. |
| AS Client secret/private key | RS authenticate khi gọi introspection | Khôi phục hoặc rotate có phối hợp với RS. |
| TLS private key/certificate | Bảo vệ kênh AS/RS | Trust chain/expiry/hostname phải hợp lệ. |
| DPoP/mTLS client private keys | Sender-bound proof/client auth nếu AS/Client quản lý | Không export/backup trái chính sách sở hữu key. |

### 9.2. HMAC lookup key bị mất

Nếu AS lưu `HMAC(K, token)` và dùng K để tìm record, mất K có thể làm tất cả opaque tokens không tra cứu được. Không thể tái tạo K từ digest. Recovery phải lấy key version cũ từ KMS/escrow hoặc vô hiệu hóa các tokens phụ thuộc key đó và yêu cầu re-auth/re-issue.

### 9.3. Key rotation có version

Mỗi record/key lookup cần biết key version hoặc cơ chế thử một tập key versions được kiểm soát. Backup/restore phải giữ metadata này và không dùng một key mới để diễn giải digest cũ sai cách.

### 9.4. Không đưa plaintext keys vào SQL dump

KMS references, wrapped keys và key version metadata có thể được backup theo design. Plaintext private keys/client secrets cần recovery workflow riêng, least privilege và audit; không nén vào cùng archive tiện dụng.

### 9.5. Compromise khác với loss

Nếu key bị mất nhưng không có dấu hiệu compromise, recovery key có thể restore theo quy trình. Nếu key bị compromise, không restore key cũ để tiếp tục tin cậy; rotate/revoke, cập nhật trust và đánh giá token/session exposure.

## 10. Những dữ liệu cụ thể trong opaque token record

Một record tối thiểu có thể chứa metadata tương tự:

```text
token_handle_digest
lookup_key_version
issuer_id / authorization_server_id
client_id
subject_reference
grant_id
token_kind
issued_at
expires_at
revoked_at / state
scope_set
audience_set
tenant_binding (if trusted by AS)
refresh_family_id (if applicable)
security_epoch
created_at / updated_at
```

Đây là **mô hình logical**, không phải schema RFC bắt buộc. Tùy AS, một số trường có thể nằm ở bảng grant/client/family riêng.

### 10.1. Token handle digest

Không lưu raw token nếu không cần. Digest lookup cần collision-resistant/keyed theo design; backup giữ đúng bytes, collation/encoding và key version.

### 10.2. Scope và audience phải có semantics

Không chỉ backup string JSON rồi coi mọi policy version tương đương. Scope naming, audience canonicalization và resource mapping thay đổi có thể làm token cũ được diễn giải khác sau restore. Lưu schema/policy version và có migration compatibility.

### 10.3. Expiration và time source

`expires_at` dùng trusted time/UTC. Backup restore về database cũ không được làm đồng hồ lùi và token hết hạn trở lại active; luôn kiểm hiện tại so với expiry, không chỉ dựa state field.

### 10.4. Refresh token family

Refresh rotation thường cần lưu current token hash, family/session, previous-token reuse markers, revocation/compromise status và version. Nếu restore thiếu reuse markers, refresh token cũ có thể được chấp nhận lại. Khi không chắc state, invalidate affected families.

## 11. Backup database: full, incremental và transaction logs

Một chiến lược DB production thường kết hợp:

- **Base/full backup:** bản nền nhất quán tại một mốc.
- **Incremental/differential backup:** thay đổi kể từ base/previous backup theo engine.
- **WAL/binlog/transaction log archive:** hỗ trợ PITR và giữ thứ tự commit.
- **Backup manifest:** checksum, LSN/offset range, schema version, source cluster, timestamp, key versions.
- **Restore validation:** khôi phục vào môi trường cô lập, chạy integrity checks và security probes.

### 11.1. Ví dụ PostgreSQL

PostgreSQL physical backup có thể dùng `pg_basebackup` kết hợp WAL archive; logical backup có thể dùng `pg_dump`/`pg_restore` cho một số mục đích migration/portable restore. Chọn phương pháp theo RPO/RTO, database size, extension, replication architecture và PITR requirements.

```bash
# MINH HỌA: chạy trong backup automation với quyền phù hợp.
pg_basebackup \
  --host="$AS_DB_HOST" \
  --username="$BACKUP_ROLE" \
  --pgdata="$BACKUP_STAGING_DIR" \
  --format=plain \
  --wal-method=stream \
  --checkpoint=fast
```

Đây là ví dụ minh họa, không phải lệnh có thể copy chạy ngay: cần cấu hình authentication, TLS, destination, retention, permissions, WAL archive và backup manifest đúng môi trường. Không ghi password trong command line/process list hoặc shell history; dùng secret manager/`.pgpass` có quyền file phù hợp hoặc cơ chế workload identity được hỗ trợ.

### 11.2. Physical backup và logical dump không tương đương

Physical base backup giữ dữ liệu ở mức storage engine và thường hỗ trợ PITR qua WAL; logical dump biểu diễn schema/rows, phù hợp portability nhưng cần kiểm transaction consistency, sequence, extensions và restore time. Không lấy một logical dump rời rạc rồi giả là full disaster-recovery strategy.

### 11.3. Kiểm backup completion

Một backup job chỉ thành công khi tất cả required artifacts, WAL ranges, manifests, encryption và remote upload đã hoàn tất, checksum verify. “Command exit code 0” ở bước đầu chưa chứng minh toàn bộ backup chain usable.

### 11.4. Backup consistency với nhiều DBs

Nếu token records, client registry và revocation ledger nằm ở nhiều databases, tạo snapshot barrier/consistent offsets. Ghi rõ mỗi source watermark; nếu không thể consistent atomic snapshot, phải có reconciliation/replay protocol.

## 12. Revocation ledger: nguồn chống rollback

Revocation là security state cần tồn tại sau mọi restore. Có thể thiết kế ledger append-only:

```text
event_id
issuer_id
token_handle_digest / family_reference
event_type = TOKEN_REVOKED | FAMILY_REVOKED | CLIENT_DISABLED
event_sequence
committed_at
actor_reference
reason_code (bounded)
schema_version
signature/checksum (if required by architecture)
```

### 12.1. Append-only không tự động immutable

Nếu cùng admin có thể sửa/xóa event store, “append-only” chỉ là convention. Dùng access separation, retention lock/WORM hoặc integrity chaining/signature theo threat model; audit deletion/retention changes.

### 12.2. Không ghi raw token trong ledger

Dùng protected token reference/digest hoặc opaque internal token ID; reason code bounded. Không ghi Bearer token, refresh token, private key hoặc full subject PII.

### 12.3. Event ordering

Một event có sequence thấp hơn current token/family version không được ghi đè state mới hơn. Dedupe theo event ID và sequence; xử lý gap/out-of-order bằng replay hoặc quarantine, không silently skip.

### 12.4. Revocation propagation

AS DB commit và RS cache invalidation event có thể không đồng thời. Backup phải bảo toàn cả durable source events và outbox/CDC offsets để sau restore có thể tiếp tục publish. Không dùng Redis pub/sub transient messages làm sole durable revocation ledger.

## 13. Transactional outbox và CDC

Nếu AS cập nhật token state và phát revoke event, một cách phổ biến là **transactional outbox**:

```mermaid
sequenceDiagram
    autonumber
    participant AS as AS service
    participant DB as AS database
    participant Relay as Outbox relay
    participant Bus as Durable event bus
    participant RS as RS/cache invalidation

    AS->>DB: BEGIN
    AS->>DB: UPDATE token SET revoked=true
    AS->>DB: INSERT revocation_outbox(event_id, sequence)
    AS->>DB: COMMIT
    Relay->>DB: Read committed outbox
    Relay->>Bus: Publish idempotent event
    Bus-->>RS: Revoke/invalidate snapshot
    RS-->>Bus: Acknowledge/advance offset
```

### 13.1. Vì sao outbox quan trọng?

Nếu DB commit thành công nhưng process crash trước publish, revoke event không bị mất vì outbox row nằm trong cùng transaction. Sau restore, relay tiếp tục publish outbox chưa xử lý.

### 13.2. Backup phải gồm outbox và relay checkpoint

Khôi phục DB nhưng bỏ outbox rows có thể làm mất invalidation; khôi phục bus offsets sai có thể skip events. Giữ event IDs, sequence, consumer offsets và idempotency semantics.

### 13.3. Event bus không phải token database

Bus phục vụ propagation; AS authoritative token state vẫn phải trả đúng introspection. RS không được cho phép chỉ vì chưa nhận revoke event; cache freshness policy vẫn giới hạn staleness.

## 14. Ngăn token resurrection bằng recovery epoch/fencing

Nếu không thể chứng minh đã replay **đầy đủ mọi revocation event** sau snapshot, lựa chọn an toàn là vô hiệu hóa toàn bộ token generation nằm trong vùng dữ liệu không chắc chắn.

Một mô hình:

```text
Each issued token record includes:
  security_epoch = E

AS has current security_epoch = E

On uncertain restore:
  external recovery control plane advances current epoch to E+1

Introspection accepts a record only if:
  record.security_epoch == current_security_epoch
  AND record is active
  AND not expired
  AND resource policy passes
```

### 14.1. Epoch phải không bị rollback cùng DB

Nếu `current_security_epoch` nằm trong chính snapshot cũ rồi restore, nó quay về E và không còn fencing. Lưu recovery epoch ở **control plane độc lập, strongly protected và monotonic**, hoặc có recovery generation mới được cấp bởi một hệ thống không rollback cùng DB.

### 14.2. Token records không được bulk-update sang epoch mới

Nếu restore job tự đổi mọi token record từ E sang E+1, token cũ lại hợp lệ. Record cũ giữ epoch cũ; AS hiện tại chỉ chấp nhận epoch mới cho tokens được issue sau recovery fence.

### 14.3. Invalidate toàn bộ tokens có tác động tới người dùng

Các access tokens cũ sẽ inactive và Client phải xin token mới qua grant hợp lệ/refresh flow được phép hoặc re-authenticate. Đây là availability cost có chủ đích để tránh chấp nhận credentials có trạng thái không chắc chắn.

### 14.4. Epoch và token families

Refresh-token families cũng cần gắn generation/version. Không để một refresh token cũ thuộc epoch trước được dùng để tạo token mới sau restore nếu family state/reuse history không còn đáng tin.

### 14.5. Nếu revocation log replay đầy đủ thì sao?

Có thể giữ token generation hiện tại nếu chứng minh được snapshot consistency, WAL/CDC/event replay tới watermark đủ mới và integrity verified. Epoch bump là fallback khi history không đầy đủ, không phải yêu cầu phải logout mọi người sau mọi backup restore.

## 15. Khôi phục database cũ có thể làm mất token mới như thế nào?

Ví dụ snapshot T0 và outage T1:

| Trạng thái tại T0 (snapshot) | Sự kiện sau T0 nhưng trước outage | Sau restore T0 nếu không replay |
|---|---|---|
| Token A active | A revoked | A có nguy cơ active trở lại. |
| Token B chưa tồn tại | B issued | B không có record, introspection thường inactive. |
| Refresh family C active | C rotated, old token marked used | Old refresh token có thể bị chấp nhận lại nếu stale family restored. |
| Client D enabled | D disabled/compromised | D có thể trở lại enabled. |
| Scope policy v4 | v5 removes permission | Token/policy có thể được diễn giải theo policy cũ. |
| HMAC key version 3 | Rotate to version 4 | Restore không biết version/key mapping có thể không tra cứu được. |

### 15.1. Lost issuance không đồng nghĩa resurrected token

Token B issued sau snapshot có thể không có record nên AS trả inactive; Client cần refresh/reissue. Đây là availability/session continuity issue, không phải cùng loại nguy cơ với token A đã revoke bị active lại.

### 15.2. Stale refresh family nghiêm trọng hơn access token mất

Nếu restore trạng thái trước rotation, old refresh token có thể được dùng lại. Với refresh token rotation/reuse detection, state rollback có thể vô hiệu hóa detection. Cần replay logs/epoch invalidate affected families.

### 15.3. Client registry rollback

Khôi phục Client D thành enabled có thể mở lại một Client đã bị disable do compromise. Client status/security event cũng cần ledger/replay/fencing, không chỉ token rows.

## 16. Backup/restore refresh-token rotation và grant state

Refresh token là credential dài hạn hơn access token trong nhiều hệ thống. Backup phải giữ:

- Refresh token handle/digest và key version.
- Token family/session identifier (protected reference).
- Current/previous token sequence và rotation version.
- Reuse-detection markers, revoked/compromised family state.
- Client, grant, subject, consent và scope binding.
- Expiry/absolute session deadline.
- Revocation events/outbox and event sequence.

### 16.1. Không khôi phục “last-used” lùi thời gian

Nếu restore state trước lần refresh, old refresh token có thể trông như chưa dùng. Khi history thiếu, revoke family/force re-auth theo risk tier; không âm thầm bỏ reuse detection.

### 16.2. Atomic rotation

Issue refresh token mới và đánh dấu token cũ used/revoked phải là atomic transition hoặc có durable event/transaction protocol. Backup cần capture một consistent commit boundary; không được chỉ restore một nửa transition.

### 16.3. User logout và administrative revoke

Logout có thể revoke family hoặc session. Administrative revoke/compromise có thể cần revoke tất cả tokens/grants. Backup/replay phải bảo toàn semantics của event, không chỉ một boolean token row.

## 17. Backup của Redis/L2 cache: vì sao thường flush khi restore?

Redis/L2 cache có thể chứa positive verified snapshots, negative inactive entries, revocation tombstones, lock metadata và ephemeral coordination. Restore một snapshot Redis cũ có thể:

- Khôi phục positive active entry đã hết TTL hoặc đã revoke.
- Làm mất tombstones đã nhận sau snapshot.
- Phục hồi lock/future ownership không còn process tương ứng.
- Reset TTL khi dữ liệu được load lại.
- Làm các pods cùng lúc tin cache stale.

### 17.1. Positive cache coi là disposable

Sau DR, flush positive cache và yêu cầu AS verification lại, hoặc chỉ cho phép snapshots được chứng minh còn eligible theo policy. Default safe choice là **không restore positive cache**.

### 17.2. Durable revocation tombstone không được bỏ

Nếu Redis chỉ là ephemeral projection, rebuild tombstones từ authoritative revocation ledger/event stream. Nếu hệ thống lưu tombstone duy nhất trong Redis, đó là một architecture gap; chuyển nó vào durable authoritative storage.

### 17.3. In-flight coordination không restore

Không backup/restore single-flight maps, distributed locks hoặc futures như token state. Sau restart, mọi operation phải bắt đầu lại với bounded admission và trusted AS verification.

### 17.4. Negative cache cũng có thể bỏ

Negative cache chỉ là optimization của confirmed inactive; có thể rebuild từ AS. Không biến stale negative cache do AS outage thành permanent denial sau restore.

## 18. Backup của RS configuration và deployment artifacts

RS có thể cần phục hồi:

- Trusted issuer/AS alias và introspection URI.
- Introspection Client auth method (secret reference, mTLS, private_key_jwt).
- CA trust roots, certificate chains, hostname verification policy.
- HTTP client pool, connect/read/overall timeout và retry budgets.
- Token validation decorators: audience, issuer, token kind, tenant binding.
- Scope-to-authority mapping và default-deny route/method rules.
- Cache eligibility/TTL/revocation invalidation configuration.
- DPoP/mTLS sender constraint validation settings nếu có.
- Actuator/metrics/tracing privacy and access controls.
- Deployment/IaC manifests, policy versions và rollback artifacts.

### 18.1. Ưu tiên declarative config

IaC/Git versioning + review + signed deployment artifacts giúp rebuild RS nhất quán. Không lưu secrets plaintext trong Git/backup archive.

### 18.2. Restore không được hạ security policy

Nếu backup config cũ dùng `permitAll`, audience validation disabled hoặc timeout/cache TTL quá rộng, restore phải qua security review và policy version gate. “Khôi phục giống trước sự cố” không có nghĩa khôi phục một cấu hình đã bị superseded vì security incident.

### 18.3. Secret reference và secret value

Config backup nên tham chiếu secret version/name; secret manager/KMS có backup/access recovery riêng. Kiểm đúng version và permissions khi khôi phục; không in giá trị vào startup logs.

## 19. Thứ tự restore tổng thể

```mermaid
flowchart TD
    A[Declare incident; protected APIs fail closed] --> B[Fence old AS writers / avoid split brain]
    B --> C[Select known-good signed backup + manifest]
    C --> D[Recover KMS keys and verify decrypt access]
    D --> E[Restore DB into isolated environment]
    E --> F[Apply WAL/CDC to target recovery point]
    F --> G[Replay revocation/client/family events]
    G --> H{Is history complete and consistent?}
    H -->|Yes| I[Keep valid token epoch after verification]
    H -->|No| J[Advance external recovery epoch; invalidate uncertain tokens]
    I --> K[Integrity and security validation]
    J --> K
    K --> L[Restore AS config and trusted client auth]
    L --> M[Flush RS positive caches and restart stale processes]
    M --> N[Canary introspection and authorization probes]
    N --> O{All security and service gates pass?}
    O -->|No| P[Keep protected traffic closed; investigate]
    O -->|Yes| Q[Gradually reopen traffic]
```

### 19.1. Cô lập trước khi phục hồi

Old primary phải bị fence khỏi write traffic trước khi restore/new primary mở. Hai AS writers có thể phát token/revoke state không đồng bộ, gây split-brain. Network/DNS/load balancer failover phải không còn route tới old writer.

### 19.2. Không mở traffic khi mới thấy health endpoint xanh

`/health` chỉ có thể chứng minh process/dependency health ở mức liveness/readiness. Cần introspection active/inactive/revoked, expiry, wrong audience, scope và Client caller authentication probes.

### 19.3. Canary trước full traffic

Chỉ route một lượng nhỏ synthetic/approved traffic, kiểm p95/p99, 401/403/503, AS load, revoke freshness, cache rebuild và event propagation. Mở rộng dần theo gates.

## 20. Restore runbook theo từng bước

Một quy trình DR có thể áp dụng theo thứ tự sau. Người vận hành cần có owner/approver, incident record và evidence cho mỗi gate.

1. **Declare incident:** phân loại outage, integrity compromise hay ransomware; protected APIs ở trạng thái fail-closed.
2. **Fence old writers:** ngắt quyền write của AS primary cũ, scheduler/worker và replication promotion tự động có thể tạo split-brain.
3. **Chọn backup:** xác minh backup ID, source cluster, time, manifest, checksums, signatures và WAL/CDC ranges.
4. **Recover KMS:** khôi phục quyền giải mã và các key versions cần thiết qua quy trình dual control; kiểm tra không có key compromise.
5. **Restore isolated DB:** khôi phục vào network/namespace không phục vụ production traffic.
6. **Apply transaction logs:** replay WAL/binlog tới recovery target đã phê duyệt.
7. **Reconcile revocation:** replay revoke/client/family events tới watermark; xác minh sequence gaps và outbox pending.
8. **Apply recovery fence:** nếu lịch sử không đầy đủ, advance external epoch và vô hiệu hóa tokens/families không chắc chắn.
9. **Validate database:** schema, referential integrity, unique constraints, sequences, row counts, event continuity và backup integrity.
10. **Restore AS config:** issuer, endpoints, client auth method, key versions, TLS/trust, scopes/audiences và policy version.
11. **Start isolated AS:** introspection chỉ cho test/canary callers, chưa mở public issuance.
12. **Run security probes:** synthetic active, inactive, expired, revoked, wrong audience, insufficient scope, wrong caller credential.
13. **Flush RS caches:** xóa positive snapshots/locks/futures cũ; restart/reload pods theo rollout plan.
14. **Verify event propagation:** outbox/CDC relay hoạt động, RS cache invalidation nhận sequence mới.
15. **Canary traffic:** chỉ một phần approved traffic; kiểm authn/authz correctness, p95/p99, 401/403/503 và AS load.
16. **Re-enable issuance/refresh:** chỉ khi token generation/family state đáng tin; nếu epoch bump thì Client cần refresh/re-auth.
17. **Gradually reopen:** mở rộng theo traffic gates, giữ rate limits và fail-closed policy.
18. **Close incident:** ghi RPO/RTO thực tế, revocation gap, evidence, owners và regression tests.

### 20.1. Tách “database restored” và “AS safe to serve”

Database có thể đã restore xong nhưng event replay, key recovery, epoch fencing hoặc security probes còn pending. Readiness cho introspection phải thể hiện **security-ready**, không chỉ database-connected.

### 20.2. Không bật issuance trước khi state đáng tin

Nếu issuance mở trong lúc revocation history chưa được reconciled, tokens mới có thể được issue trong một state không rõ generation. Giữ issuance/refresh ở maintenance mode; revoke/compromise events cần một đường durable được bảo vệ trong incident.

### 20.3. Không để RS fallback sang local positive cache cũ

Trong DR, AS outage + RS cache hit có thể khiến API vẫn trả 200 với stale active token. Chỉ dùng verified snapshot nếu chính sách freshness và revocation continuity chứng minh còn hợp lệ; nếu không, flush/deny.

## 21. Ví dụ khôi phục PostgreSQL: kiểm tra manifest và PITR

Một restore physical backup thường cần:

- Base backup đầy đủ.
- WAL archive liên tục từ checkpoint/base đến recovery target.
- PostgreSQL version/extensions tương thích.
- `backup_label`, tablespace mapping và recovery configuration theo phiên bản.
- Key material/permissions để giải mã backup.
- Recovery target được phê duyệt và recorded.

```bash
# MINH HỌA: kiểm tra backup directory theo PostgreSQL version hỗ trợ.
pg_verifybackup "$AS_BASE_BACKUP_DIR"

# Restore/PITR thực tế phụ thuộc version, archive_command,
# restore_command, recovery.signal và recovery_target_time/LSN.
# Chỉ thực hiện trong isolated restore environment.
```

Đây là minh họa vận hành, không phải lệnh cần chạy trong bài học. Đối chiếu PostgreSQL documentation đúng version. `pg_verifybackup` kiểm tính nhất quán backup ở mức được công cụ hỗ trợ, **không** chứng minh revocation history ngoài DB đã replay đầy đủ hoặc KMS keys hợp lệ.

### 21.1. PITR target cần được chọn có chủ đích

Khôi phục tới thời điểm ngay trước corruption có thể tốt hơn restore bản mới nhất đã bị attacker sửa. Nhưng chọn target quá cũ làm tăng revocation/issuance gap. Phải kết hợp forensic timeline với event watermarks.

### 21.2. Logical restore

`pg_restore` từ custom-format dump có thể phù hợp database migration/partial restore. Kiểm sequences, ownership, grants, extensions, triggers, constraints và transaction ordering. Không coi partial table restore là consistent token system nếu bảng liên quan không được restore cùng nhau.

### 21.3. Không promote hai primaries

Trước khi mở new AS primary, old primary phải được fence bằng network/storage/cluster control plane. DNS switch một mình có thể không ngăn old writer vẫn ghi dữ liệu.

## 22. Reconcile revocation events sau snapshot

Giả sử backup manifest ghi:

```text
database snapshot LSN = 0/AB120000
revocation event watermark = 8000
outbox watermark = 7800
bus consumer offset = 7900
```

Các giá trị chỉ minh họa. Restore phải xác định event nào đã commit trước/sau snapshot và event nào đã publish/acknowledge.

### 22.1. Replay tới một high-water mark

Chọn high-water mark được chứng minh bền vững. Apply events theo sequence/transaction order, idempotent theo event ID. Không lấy “latest offset nhìn thấy ở một replica” nếu replica lag hoặc chưa commit.

### 22.2. Gaps phải dừng recovery gate

Nếu sequence 8001, 8002 bị thiếu mà 8003 đã có, không silently advance. Tìm event từ durable archive/replica; nếu không thể, áp epoch fence/invalidate affected token family/client scope.

### 22.3. Consumer offsets không phải source of truth duy nhất

Offset có thể nói consumer đã đọc message, không chứng minh AS database đã áp đúng state. Rebuild projection từ authoritative events hoặc verify DB state tương ứng.

### 22.4. Replay không được re-issue

Revocation event replay chỉ thay đổi state/invalidation; không phát access token/refresh token mới. Issuance là operation riêng, phải được kiểm soát sau recovery.

## 23. Recovery epoch: chi tiết triển khai và giới hạn

Một cách triển khai là đặt `recovery_generation` tại một control plane độc lập:

```text
Current generation in protected control plane: 42

Token T issued before incident:
  record.security_epoch = 42

Restore loses complete revoke history.
Recovery operator advances generation:
  current generation = 43

Introspection:
  T.security_epoch (42) != current (43)
  => active=false / token rejected

New token U issued after service resumes:
  record.security_epoch = 43
  => eligible for normal validation
```

### 23.1. Control plane phải có strong access control

Advance generation là thao tác có tác động logout toàn hệ thống; cần dual approval, audit event, idempotency và protection khỏi rollback. Không để AS DB snapshot là nơi duy nhất lưu giá trị hiện hành.

### 23.2. Introspection phải enforce epoch

Chỉ ghi field epoch mà không so sánh với current trusted epoch thì không bảo vệ gì. Enforcement phải nằm trong AS authoritative decision path trước khi trả `active=true`.

### 23.3. Epoch không thay mọi revoke events khi history còn đầy đủ

Một global epoch bump có thể invalidate cả tokens chưa bị revoke, tạo session disruption. Dùng replay đầy đủ nếu có thể; bump khi có uncertainty có ý nghĩa security.

### 23.4. Per-client/per-family generation

Có thể giới hạn blast radius bằng epoch theo issuer/client/family nếu architecture hỗ trợ và state mapping đáng tin. Không thiết kế per-tenant bypass cho attacker hoặc client chưa verified.

### 23.5. Clock cutoff fallback

Nếu không có epoch nhưng có trusted recovery cutoff, có thể từ chối mọi token issued trước cutoff theo policy. Cần bảo đảm `issued_at` trusted và không bị client-controlled; đây là invalidation broad, không phải replay chính xác revocation history.

## 24. Restore Redis/L2 cache an toàn

Quy trình mặc định:

```text
1. Start RS with positive-cache reads disabled.
2. Flush L1 local caches and all in-flight maps/futures.
3. Flush or namespace-rotate L2 positive cache.
4. Rebuild durable revoke tombstones from AS ledger/events.
5. Start introspection with bounded concurrency and rate limits.
6. Gradually enable cache writes only after verified AS responses.
7. Confirm cacheNotAfter <= token exp and revocation freshness budget.
```

### 24.1. Namespace rotation

Có thể tạo cache namespace mới theo recovery generation để old entries không được đọc lại. Nhưng old namespace vẫn cần xóa/expire theo retention/security policy, không giữ raw tokens.

### 24.2. Redis restore có thể gây cache stampede

Khi cache trống, mọi pods cùng introspect. Warmup bằng synthetic/safe strategy, per-token single-flight, bounded AS concurrency và rollout waves; không import stale positive snapshot chỉ để tránh stampede.

### 24.3. Redis locks không được xem là proof

Một lock key được restore có thể trỏ owner process đã chết hoặc lease đã hết. Bỏ locks cũ; distributed lock mới cần lease/fencing và deadline, không được quyết định token active.

### 24.4. Cache TTL không được reset

Nếu một snapshot còn 2 giây trước restore nhưng restore serialization tạo TTL 60 giây, token có thể active vượt deadline. Dùng absolute timestamp/deadline, hoặc flush.

## 25. Key recovery: khôi phục đúng version, không hạ trust

Key recovery cần tách:

1. **Backup encryption keys:** đủ giải mã artifacts.
2. **Token lookup HMAC keys:** đủ map presented token về record.
3. **AS caller credentials:** RS có thể authenticate tới introspection endpoint.
4. **TLS keys/certificates:** xác minh endpoint và bảo vệ channel.
5. **Signing keys nếu AS dùng cho ID token/other artifacts:** tách khỏi opaque access token handle design.

### 25.1. Key escrow không phải bản sao plaintext tiện lợi

KMS/HSM recovery phải theo quorum/dual control, hardware boundary và audit. Không gửi private key qua ticket/chat hoặc lưu trong cùng database dump.

### 25.2. Rotation sau compromise

Nếu key bị compromise, restore key cũ để “khôi phục tương thích” có thể tiếp tục cho attacker giả mạo/có quyền. Rotate key, revoke affected credentials, cập nhật client trust và invalidate tokens chịu ảnh hưởng.

### 25.3. Client secret rotation coordination

AS restore có thể chứa client secret version cũ; RS đã rotate sang secret mới. Dùng secret manager version/overlap protocol có thời hạn, kiểm introspection caller 401 và không biến nó thành user-token inactive.

### 25.4. TLS truststore rollback

Restore truststore cũ có thể thiếu CA mới hoặc tin CA đã bị loại bỏ. Kiểm certificate validity, hostname, pinning/trust policy và revocation của cert; không dùng trust-all để bypass.

## 26. AS recovery tests: những probes bắt buộc

| Probe synthetic | AS result mong đợi | RS/API outcome mong đợi |
|---|---|---|
| Active access token đúng issuer/audience/scope | `active=true` | 200 nếu object/tenant policy cho phép. |
| Revoked access token | `active=false` | 401 invalid_token. |
| Expired token | Inactive hoặc expiry metadata theo AS contract | Không authenticated. |
| Unknown token | `active=false` | 401; không tiết lộ token existence chi tiết. |
| Wrong audience | Active có thể true ở AS | RS resource validation reject. |
| Wrong scope | Active có thể true | 403 insufficient_scope. |
| Disabled client | Inactive hoặc contract-defined rejection | Không issue/refresh/accept token theo policy. |
| Refresh token đã dùng/rotated | Reuse detection | Không phát token mới; family response theo policy. |
| AS caller wrong credential | HTTP 401/403 từ AS | Dependency/config failure; không negative-cache bearer. |
| AS unavailable | Timeout/5xx | RS fail closed nếu không có eligible verified snapshot. |
| Old epoch token | AS current generation mismatch | Inactive/rejected. |
| New post-recovery token | Active theo current generation | Normal authorization. |

### 26.1. Kiểm cả API và introspection endpoint

Không chỉ gọi AS internal API. Gửi raw synthetic Bearer tới RS protected route qua real filter chain để chứng minh RS dùng đúng trusted AS bean, cache namespace và audience/scope validators.

### 26.2. Không dùng production token trong restore drill

Tạo synthetic Clients/subjects/tokens với TTL ngắn, không chứa PII; revoke chúng qua test flow. Không export raw access token vào backup test report.

### 26.3. Test Client refresh/re-auth

Nếu recovery epoch invalidates tokens, test Client nhận 401, refresh/re-auth theo grant policy, rotation atomic và không refresh storm khi nhiều API requests cùng hết hạn.

## 27. Split-brain và replication lag

Một AS failover có thể mở new primary trong khi old primary vẫn nhận writes. Hai nơi có thể issue cùng logical sequence khác nhau, hoặc một bên ghi revoke còn bên kia trả active.

### 27.1. Fencing old primary

Dùng cluster quorum/lease/fencing token, storage/network isolation hoặc platform-specific mechanism. DNS/traffic routing cần phối hợp nhưng không đủ một mình nếu old process vẫn có write access.

### 27.2. Replication lag

Replica lag làm introspection đọc state cũ sau revoke. Nếu dùng read replicas, policy phải đảm bảo read-after-revoke consistency, route critical operations tới authoritative source hoặc dùng invalidation/epoch mechanism.

### 27.3. Restore từ replica không mặc định tốt hơn

Replica có thể lag hoặc đã replicate corruption/deletion. Chọn recovery source theo known-good backup, integrity, transaction log và forensic evidence.

### 27.4. Rejoin old region

Trước khi old region quay lại, reconcile generation/sequence, flush cache, fence stale DB writer và verify no old active snapshot. Không cho node cũ tự động tham gia service discovery với state chưa kiểm.

## 28. Backup security: encryption, immutability và separation of duties

Backup phải chống các threat khác nhau:

- **Confidentiality:** encryption at rest/in transit, restricted decrypt.
- **Integrity:** checksums/signatures/manifests, protected WAL/event chain.
- **Availability:** offsite/cross-region copies, immutable retention.
- **Ransomware:** backup credentials tách khỏi production admin, deletion lock.
- **Insider threat:** dual control, least privilege, audit, approval.
- **Supply chain:** signed deployment artifacts, schema/version manifests.
- **Privacy:** minimize PII, retention/deletion, restricted audit data.

### 28.1. Separate backup account

Backup writer không nên có quyền delete immutable snapshots hoặc sửa KMS key policies một mình. Recovery operator không cần quyền thường trực đọc mọi production secrets.

### 28.2. Immutable backup

WORM/object lock có thể ngăn overwrite/delete trong retention window; nhưng cần test expiry/legal hold, storage costs và recovery permissions. Immutable backup vẫn có thể chứa corrupted data; giữ multiple generations và known-good points.

### 28.3. Backup integrity

Checksum phát hiện corruption, signature/manifests giúp kiểm authenticity. Chỉ tin artifacts từ trusted backup pipeline; không restore archive vừa nhận từ nguồn không xác định.

### 28.4. Restore access logging

Ghi ai đã request decrypt, download, restore, promote database, advance epoch và re-enable traffic. Audit log phải nằm ở failure domain độc lập và không chứa raw token/secret.

## 29. Retention, data minimization và quyền riêng tư

Opaque token records có thể liên kết tới subject/client/grant. Backup retention phải phù hợp privacy/legal policy và data classification.

### 29.1. Xóa dữ liệu qua mọi bản backup

Một yêu cầu deletion/retention expiry có thể khó áp dụng ngay trên immutable backup. Thiết kế retention horizon, deletion tombstones, crypto-erasure/key scope và restore-time deletion replay; sau restore không được phục hồi PII đã phải xóa nếu policy yêu cầu.

### 29.2. Token metadata tối thiểu

Chỉ backup fields cần cho introspection/audit/legal obligation. Không lưu raw access/refresh token, request bodies, full Authorization headers hoặc secrets trong audit snapshots.

### 29.3. Restore phải replay deletion events

Nếu data subject/client deletion diễn ra sau snapshot, cần replay deletion/tombstone events trước khi hệ thống phục vụ requests. Nếu không thể chứng minh deletion history đầy đủ, cách ly dataset và xử lý theo privacy recovery policy.

### 29.4. Logs và metrics có retention khác nhau

Không lấy log retention dài làm lý do lưu token details. Observability data nên redacted, aggregate và có retention ngắn/riêng theo purpose.

## 30. Schema migration và backup compatibility

AS database schema có thể thay đổi giữa lúc backup và restore.

### 30.1. Restore vào đúng engine/schema path

Ghi DB engine/version, extension versions, collation, encoding, schema migration version và application compatibility range trong manifest.

### 30.2. Không chạy migration mù quáng trên backup

Khôi phục isolated trước, kiểm migration ordering/idempotency. Migration có thể drop fields quan trọng như token epoch, key version hoặc refresh reuse markers nếu migration scripts sai.

### 30.3. Backward/forward compatibility

New AS code phải đọc dữ liệu restored cũ theo contract; nếu không, migrate data trong isolated environment và chạy introspection/security tests trước canary.

### 30.4. Rollback app không rollback security state

Nếu rollback application binary, không rollback database/revocation events/epoch một cách tự động. Schema compatibility và security generation phải được tách.

## 31. Observability cho backup/restore

Các metrics vận hành gợi ý:

| Metric/measurement | Mục tiêu |
|---|---|
| `as_backup_last_success_timestamp` | Phát hiện backup quá hạn. |
| `as_backup_age_seconds` | Tuổi của backup gần nhất. |
| `as_backup_duration_seconds` | Theo dõi thời gian hoàn tất. |
| `as_backup_bytes_total` | Dung lượng/đột biến dữ liệu. |
| `as_wal_archive_lag_seconds` | Độ trễ archive transaction log. |
| `as_revocation_watermark_lag` | Khoảng cách event sequence đã durable/replayed. |
| `as_backup_integrity_failures_total` | Checksum/signature/manifest failure. |
| `as_restore_drill_last_success_timestamp` | Restore drill gần nhất. |
| `as_restore_duration_seconds` | RTO thực tế. |
| `as_restore_epoch_current` | Recovery generation hiện hành (bounded/safe representation). |
| `as_token_epoch_mismatch_total` | Số tokens bị invalidated do epoch fence. |
| `as_refresh_family_recovery_failures_total` | Refresh family state không thể xác minh. |
| `rs_positive_cache_flush_total` | Cache flush sau restore. |
| `rs_introspection_unavailable_total` | AS dependency failures. |

### 31.1. Không đưa token IDs vào metrics

Các metrics chỉ dùng counters/gauges/timestamps và bounded labels như `cluster`, `region`, `backup_type`, `result`. Không dùng raw token, digest, subject, email hoặc arbitrary tenant IDs.

### 31.2. Alert theo freshness và integrity

- Không có successful backup trong interval mục tiêu.
- WAL/CDC gap hoặc revocation watermark lag vượt budget.
- Backup signature/checksum mismatch.
- KMS decrypt test fail.
- Restore drill quá hạn hoặc RTO vượt objective.
- Epoch rollback/mismatch bất thường.
- RS cache vẫn có positive entries sau restore fence.
- Protected traffic mở trước security probes.

### 31.3. Metrics không thay restore drill

Backup age 1 phút không chứng minh có thể restore trong 15 phút. Phải thực sự restore, replay logs, recover keys và chạy probes.

## 32. Restore drill và game day

Một lịch thực hành:

- **Monthly:** kiểm manifest, checksums, KMS decrypt và backup freshness.
- **Quarterly:** restore isolated AS database + WAL, verify schema và introspection.
- **Quarterly/half-year:** full regional DR với RS canary, Redis flush và event replay.
- **After key rotation:** test restore old/new key versions và AS caller authentication.
- **After schema migration:** test backup compatibility/restore.
- **After revocation architecture change:** test event replay, tombstone, epoch fencing.
- **Before major release:** run recovery tabletop với on-call, security, DB/KMS owners.

Lịch là ví dụ; chọn theo risk, compliance, service criticality và operational capacity.

### 32.1. Drill phải dùng synthetic data

Dùng token synthetic có trạng thái active/inactive/revoked/expired, test Client credentials và test subjects. Không copy production bearer tokens vào staging.

### 32.2. Đo RTO thực tế

Bắt đầu khi incident declared và kết thúc khi protected traffic phục vụ đúng policy, không chỉ lúc DB process starts. Ghi từng phase: key recovery, DB restore, WAL replay, revocation replay, probes, cache rebuild, canary.

### 32.3. Đo RPO thực tế

So transaction/event watermarks đã mất với authoritative event history. RPO database 1 phút nhưng revocation event loss 10 phút vẫn là failure nếu revocation SLO thấp hơn.

### 32.4. Drill phải có failure injection

Thử missing WAL segment, KMS unavailable, corrupted manifest, out-of-order revoke events, old primary still reachable và Redis stale snapshot. Runbook phải dừng traffic đúng gate thay vì “best effort”.

## 33. Khi nào nên invalidate tất cả token?

Global invalidation là lựa chọn an toàn nhưng có blast radius. Cân nhắc khi:

- Revocation history bị mất hoặc không chứng minh được complete.
- HMAC lookup key bị compromise/mất không thể khôi phục.
- Token database có corruption ảnh hưởng active/revoked state.
- Client registry/grant state rollback làm quyền cũ có thể sống lại.
- Epoch/generation metadata không nhất quán.
- Có bằng chứng attacker sửa state hoặc backup source không đáng tin.

### 33.1. Chọn phạm vi invalidation

Có thể invalidate toàn issuer, một client, grant family hoặc token generation nếu ranh giới được chứng minh chính xác. Nếu không biết chính xác scope bị ảnh hưởng, chọn phạm vi rộng hơn thay vì giữ token không chắc chắn.

### 33.2. User impact

Client sẽ nhận 401, phải refresh/re-auth theo policy; có thể tạo login/refresh storm. Chuẩn bị capacity, retry coordination và communications, nhưng không giảm invalidation chỉ để tránh support tickets.

### 33.3. Không để epoch rollback

Epoch được bump phải được ghi ở independent control plane và kiểm bằng probes. Nếu old AS node quay lại với epoch cũ, nó phải bị fence khỏi traffic.

### 33.4. Invalidation không thay key compromise response

Nếu private key/client secret bị compromise, cần rotate/revoke credential và đánh giá token issuance sau thời điểm compromise. Bump access-token epoch đơn thuần không thu hồi client credential đã lộ.

## 34. Khi nào có thể giữ nguyên token sau restore?

Chỉ khi có bằng chứng đủ mạnh:

1. Snapshot/transaction boundary nhất quán.
2. WAL/CDC/event log liên tục tới recovery target.
3. Revocation/client/family events replay tới watermark đã xác minh.
4. Key versions còn đầy đủ và không compromise.
5. Token expiry/issuer/audience/scope semantics không bị rollback.
6. Refresh rotation/reuse markers đầy đủ.
7. Old writers đã fenced; không split-brain.
8. RS positive caches đã flush/revalidated hoặc có proof eligibility.
9. Canary tests active/inactive/revoked/expired/wrong-aud pass.
10. Security owner chấp thuận evidence.

Không đáp ứng bất kỳ invariant trọng yếu nào thì giữ protected traffic closed hoặc áp dụng invalidation fence.

## 35. Failure modes và phản ứng

| Failure | Hệ quả | Phản ứng |
|---|---|---|
| Missing WAL segment | Không PITR tới target | Chọn backup khác hoặc epoch invalidate vùng không chắc chắn. |
| Revocation stream gap | Revoked token có thể sống lại | Dừng traffic, recover events hoặc bump epoch. |
| KMS key unavailable | Không decrypt backup | Recover KMS theo quorum; không bypass encryption. |
| HMAC key lost | Opaque handles không tra cứu được | Recover key version hoặc invalidate tokens. |
| Stale Redis snapshot | Positive cache cũ | Flush/namespace rotate, rebuild từ AS. |
| Old AS writer alive | Split-brain | Fence network/storage/cluster, không chỉ DNS. |
| Stale replica promoted | Revoke lag | Reconcile authoritative ledger/epoch trước traffic. |
| Refresh family rollback | Reuse detection bypass | Revoke affected families/epoch, require re-auth. |
| Client registry rollback | Disabled Client re-enabled | Replay client status events/fence. |
| Config rollback | Audience/deny policy weakened | Restore reviewed policy version, test default deny. |
| Backup corrupted/tampered | Integrity untrusted | Reject artifact, choose known-good immutable copy. |
| Private key compromised | AS/Client trust compromised | Rotate/revoke, invalidate affected tokens, audit. |
## 36. Case study A — Restore database cũ làm token revoked active trở lại

### 36.1. Bối cảnh

AS backup lúc 12:00 ghi T active. Admin revoke T lúc 12:05. AS primary mất dữ liệu lúc 12:10. Đội vận hành restore snapshot 12:00 rồi mở introspection traffic mà không replay revocation ledger.

### 36.2. Triệu chứng

RS gửi T; AS trả HTTP 200 `active=true`. Protected API bắt đầu chấp nhận T trở lại dù revoke đã được xác nhận trước outage.

### 36.3. Root cause

Database snapshot được xem là toàn bộ truth. Revocation event sau snapshot bị mất; RS tin introspection result của AS. Không có recovery epoch/tombstone fencing.

### 36.4. Khắc phục

- Đóng protected traffic/fail closed.
- Recover durable revocation events/WAL/CDC sau snapshot.
- Nếu không chứng minh được completeness, bump external recovery epoch và invalidate token generation cũ.
- Flush RS positive caches, restart stale nodes.
- Probe synthetic revoked token qua AS và raw Bearer qua RS.
- Ghi incident và test regression cho stale active resurrection.

### 36.5. Bài học

**Không bao giờ coi database snapshot cũ là bằng chứng token vẫn active.**

## 37. Case study B — Revocation event stream bị gap nhưng dashboard backup vẫn xanh

### 37.1. Bối cảnh

Backup job và DB snapshot đều thành công. Event bus consumer offset ghi 9.000, nhưng archive revocation events chỉ tới 8.950; 50 events còn thiếu. Dashboard chỉ theo dõi backup age và DB success.

### 37.2. Triệu chứng

Sau restore, một số token/family/client bị revoke trong khoảng missing sequence có thể không được áp lại. Không có checksum failure vì event segment bị thiếu chứ không bị corrupt.

### 37.3. Root cause

Backup manifest không chứa revocation watermark/continuity, hoặc không alert sequence gap. “DB backup success” bị nhầm với “security state recoverable”.

### 37.4. Khắc phục

- Ghi DB snapshot LSN, outbox watermark, event sequence và archive range vào manifest.
- Dừng restore gate khi có gap.
- Recover events từ independent replica/archive.
- Nếu không recover được, invalidate affected scope/families hoặc global epoch theo uncertainty.
- Thêm alert cho watermark lag/gap và restore drill missing-event injection.

### 37.5. Bài học

**RPO của revocation ledger phải được đo riêng, không suy từ RPO của database.**

## 38. Case study C — Refresh token rotation bị rollback

### 38.1. Bối cảnh

Refresh family F ở snapshot ghi refresh token R1 là current. Sau snapshot, Client dùng R1 để refresh; AS issue R2 và ghi R1 đã dùng. Outage xảy ra. Restore snapshot cũ làm R1 trở lại trạng thái chưa dùng.

### 38.2. Rủi ro

Attacker có bản sao R1 có thể thử refresh lại. Reuse detection có thể không nhận ra vì state rollback. AS có thể tạo thêm refresh/access tokens trái với family security semantics.

### 38.3. Khắc phục

- Replay durable refresh rotation/reuse events.
- Nếu family history không đầy đủ, revoke F hoặc invalidate family epoch.
- Yêu cầu re-auth/refresh theo policy.
- Test old refresh token reuse sau DR.
- Client cần single-flight refresh để tránh chính nó tạo parallel refresh race.

### 38.4. Bài học

**Refresh-token family state là security state, không phải cache có thể dựng lại từ access token records.**

## 39. Case study D — Mất HMAC lookup key khiến mọi token không introspect được

### 39.1. Bối cảnh

AS lưu HMAC digest của opaque handle để lookup. Backup database còn nguyên nhưng HMAC key version 3 trong KMS không được backup/escrow. KMS region chính gặp sự cố.

### 39.2. Triệu chứng

AS nhận raw token nhưng không thể tạo digest khớp record. Introspection có thể trả inactive/unknown hoặc lỗi nội bộ, tùy implementation; Clients nhận 401/503.

### 39.3. Root cause

Backup chỉ tập trung dữ liệu mà quên key lifecycle. Digest không thể đảo ngược để lấy key.

### 39.4. Khắc phục

- Recover đúng HMAC key version từ KMS/HSM recovery.
- Nếu key bị mất vĩnh viễn, invalidate token records phụ thuộc key đó và reissue/re-auth.
- Không đổi sang hash không keyed rồi coi là equivalent.
- Test decrypt/lookup key recovery trước khi tuyên bố backup usable.

### 39.5. Bài học

**Backup ciphertext và digest mà không backup key recovery path thì chưa phải backup có thể phục hồi.**

## 40. Case study E — Redis snapshot khôi phục positive cache cũ

### 40.1. Bối cảnh

RS L2 Redis được backup mỗi giờ. Một token T bị revoke sau snapshot. Trong DR, đội vận hành restore Redis snapshot để tránh cache cold-start.

### 40.2. Triệu chứng

Một số RS pods đọc positive cache active snapshot của T và permit trước khi AS introspection được gọi. Cache TTL có thể bị reset bởi quá trình restore.

### 40.3. Root cause

Derived cache được đối xử như authoritative token store. Revocation tombstone sau snapshot không tồn tại trong Redis restore.

### 40.4. Khắc phục

- Disable cache reads trong recovery.
- Flush/rotate L1/L2 positive cache namespace.
- Rebuild durable tombstones từ AS ledger.
- Bật lại cache writes sau khi AS trusted và security probes pass.
- Test restore cache snapshot cũ với revoked synthetic token.

### 40.5. Bài học

**Cache phục hồi hiệu năng; nó không được phục hồi quyền truy cập cũ.**

## 41. Case study F — Hai AS primaries cùng nhận writes sau failover

### 41.1. Bối cảnh

DNS chuyển traffic sang AS region B, nhưng AS region A chưa bị fence và vẫn có Client kết nối trực tiếp. A nhận revoke T, B vẫn ghi active state từ replica cũ.

### 41.2. Triệu chứng

Introspection kết quả khác nhau theo endpoint/region. RS có thể nhận active=true ở B sau khi A đã revoke.

### 41.3. Root cause

Failover chỉ đổi routing mà không revoke old writer lease/quorum hoặc không fence storage access. Có split-brain token state.

### 41.4. Khắc phục

- Fence old writer ở network/storage/cluster layer.
- Chọn một authoritative primary/quorum.
- Reconcile DB/ledger sequence và bump epoch nếu không xác định được state.
- Flush caches toàn region, canary probes qua mọi AS aliases.
- Chặn old region rejoin cho tới khi reconcile hoàn tất.

### 41.5. Bài học

**DNS failover không phải fencing; chỉ một authoritative writer được phép quyết định token state.**

## 42. Case study G — Restore config cũ làm yếu audience và default-deny

### 42.1. Bối cảnh

AS DB restore thành công, nhưng RS deployment khôi phục config cũ trước khi thêm audience validator và `anyRequest().denyAll()`. API mới `/api/v2/admin/**` không được match như mong muốn.

### 42.2. Triệu chứng

Token active ở AS với audience Billing được RS Documents chấp nhận ở route mới hoặc route fallback quá rộng.

### 42.3. Root cause

Configuration được restore theo “last backup”, không theo approved security policy version. Database state và deployment policy không đồng bộ.

### 42.4. Khắc phục

- Restore reviewed IaC/config version.
- Validate exact issuer/audience, scope mapper và default-deny rules.
- Run raw Bearer integration tests cho routes/methods mới/cũ.
- Chỉ mở traffic khi policy version được security owner chấp thuận.

### 42.5. Bài học

**Khôi phục availability không được rollback security policy đã được nâng cấp.**

## 43. Case study H — Restore drill đo sai RTO và bỏ qua security readiness

### 43.1. Bối cảnh

Runbook ghi RTO 10 phút vì DB process start sau 10 phút. Nhưng cần thêm 25 phút replay revocation, recover KMS keys, flush RS cache và chạy probes trước khi protected APIs an toàn.

### 43.2. Sai lầm

RTO kết thúc ở “database connected”, không phải “protected service phục vụ đúng security policy”. Không có synthetic revoked-token test.

### 43.3. Khắc phục

- Định nghĩa RTO end-to-end đến security-ready traffic.
- Đo riêng từng phase.
- Bổ sung probe active/inactive/revoked/expired/wrong audience.
- Đưa cache flush, epoch fence và event propagation vào timeline.
- Game day phải có approval gate để reopen traffic.

### 43.4. Bài học

**Một restore nhanh nhưng chưa bảo đảm revocation/authorization correctness là restore chưa hoàn tất.**

## 44. Ma trận kiểm thử Backup và restore: 100 tình huống

Ma trận này là bộ regression/DR test gợi ý. Không nhất thiết mỗi hàng là một test method; nhóm parameterized/unit/integration/E2E theo đúng boundary. Dùng synthetic token/client/subject, không dùng production bearer credentials.

| # | Nhóm | Tình huống | Kết quả bắt buộc |
|---|---|---|---|
| 1 | Backup | Full backup thành công. | Manifest, checksum, source/time/version được ghi. |
| 2 | Backup | Backup job lỗi giữa chừng. | Không đánh dấu backup set usable. |
| 3 | Backup | WAL segment bị thiếu. | PITR continuity gate fail. |
| 4 | Backup | WAL archive chậm hơn RPO. | Alert freshness/RPO breach. |
| 5 | Backup | Incremental không có base. | Restore chain reject. |
| 6 | Backup | Backup checksum mismatch. | Artifact bị quarantine/reject. |
| 7 | Backup | Manifest signature sai. | Không restore artifact. |
| 8 | Backup | Backup object bị overwrite. | Immutable storage/access policy phát hiện. |
| 9 | Backup | Backup deletion credentials bị lộ. | Separation of duties/retention lock giữ bản an toàn. |
| 10 | Backup | Restore từ known-good older backup. | Provenance và recovery target được ghi. |
| 11 | Consistency | DB snapshot và revoke ledger cùng watermark. | Cross-store consistency verified. |
| 12 | Consistency | Outbox row commit nhưng publish chưa xảy ra. | Relay replay event sau restore. |
| 13 | Consistency | Event sequence có gap. | Recovery dừng hoặc epoch fence. |
| 14 | Consistency | Duplicate revoke event. | Idempotent replay, state không sai. |
| 15 | Consistency | Out-of-order active/revoke events. | Sequence/fencing ngăn stale active overwrite. |
| 16 | Consistency | Bus offset ahead of DB apply. | Không coi offset là proof; reconcile state. |
| 17 | Consistency | Revocation event nằm sau snapshot. | Replay hoặc invalidate token generation. |
| 18 | Consistency | Client disabled sau snapshot. | Disabled state replay/fenced. |
| 19 | Consistency | Scope policy update sau snapshot. | Approved policy version được restore. |
| 20 | Consistency | Database backup mới nhưng ledger cũ. | Không mở traffic khi mismatch. |
| 21 | Token state | Token active tại snapshot, không có later revoke. | Active chỉ sau integrity/context validation. |
| 22 | Token state | Token revoked sau snapshot. | Không active lại sau restore. |
| 23 | Token state | Token issued sau snapshot. | Unknown/missing record không được fabricate active. |
| 24 | Token state | Token expired trong downtime. | Reject theo current time sau restore. |
| 25 | Token state | Token record thiếu required audience. | Reject theo contract, không assume allow. |
| 26 | Token state | Token record thuộc issuer khác. | Không cross-issuer lookup/accept. |
| 27 | Token state | Token scope policy thay đổi. | Old scope không được widen. |
| 28 | Token state | Token record có epoch cũ. | Reject nếu recovery generation đã bump. |
| 29 | Token state | HMAC digest bytes/encoding khác. | Lookup failure được phát hiện; không hash fallback. |
| 30 | Token state | Token raw xuất hiện trong backup. | Privacy/security scan fail. |
| 31 | Refresh | Refresh token đã rotate sau snapshot. | Old token reuse không được chấp nhận. |
| 32 | Refresh | Refresh family bị revoke sau snapshot. | Family state replay hoặc invalidate. |
| 33 | Refresh | Reuse marker bị thiếu. | Family revoke/re-auth theo policy. |
| 34 | Refresh | Atomic rotation transaction snapshot giữa chừng. | Recovery target nhất quán; không partial accept. |
| 35 | Refresh | User logout sau snapshot. | Logout/revoke event replay. |
| 36 | Refresh | Client credential bị disable. | Client không trở lại enabled. |
| 37 | Key | Backup KEK unavailable. | Restore dừng; không bypass encryption. |
| 38 | Key | HMAC lookup key version bị mất. | Recover key hoặc invalidate affected tokens. |
| 39 | Key | Key rotation giữa backup generations. | Correct key version mapping. |
| 40 | Key | Client secret rotate sau snapshot. | AS/RS credential versions phối hợp. |
| 41 | Key | TLS cert expired/CA revoked. | Trust probe fail, không trust-all. |
| 42 | Key | Private key compromise. | Rotate/revoke, không restore compromised key. |
| 43 | Key | KMS region unavailable. | Quorum/DR key recovery hoạt động. |
| 44 | Key | Restore key metadata thiếu alias/version. | Key validation fail trước serving. |
| 45 | Key | Plaintext private key nằm trong SQL dump. | Security scan phát hiện và xử lý incident. |
| 46 | Cache | Redis positive snapshot cũ được restore. | Flush/namespace rotate, không serve stale active. |
| 47 | Cache | L1 memory cache từ process cũ. | Không restore; process khởi động sạch. |
| 48 | Cache | In-flight future được serialize/restore. | Bị loại bỏ, verification chạy lại. |
| 49 | Cache | Distributed lock owner đã chết. | Lock stale không được xem là verification proof. |
| 50 | Cache | Cache TTL reset khi restore. | Absolute deadline/flush ngăn extension. |
| 51 | Cache | Revocation tombstone chỉ nằm trong Redis. | Architecture gap được phát hiện; durable ledger required. |
| 52 | Cache | Negative cache từ AS timeout. | Không giữ như confirmed inactive. |
| 53 | Cache | Cache cold-start stampede. | Bounded concurrency/single-flight bảo vệ AS. |
| 54 | Cache | Cache key chứa raw token. | Security/privacy test fail. |
| 55 | Cache | Old namespace sau epoch bump. | Không thể được đọc từ new generation. |
| 56 | Restore | Restore isolated DB. | Không phục vụ production traffic trước gates. |
| 57 | Restore | Old primary vẫn write được. | Fencing test fail, new primary không mở. |
| 58 | Restore | WAL replay tới target. | LSN/time được xác minh. |
| 59 | Restore | Revocation replay hoàn tất. | High-water mark/sequence gap check pass. |
| 60 | Restore | Recovery epoch bump. | Old tokens inactive; new issue uses new epoch. |
| 61 | Restore | Epoch nằm trong cùng rollback DB. | Test phát hiện rollback vulnerability. |
| 62 | Restore | Restore job bulk-update old records sang epoch mới. | Security regression fail. |
| 63 | Restore | AS starts nhưng KMS key thiếu. | Not security-ready; no traffic. |
| 64 | Restore | AS health green, revoked probe fails. | Protected traffic remains closed. |
| 65 | Restore | RS cache không flush. | Canary detects stale positive entry. |
| 66 | Restore | RS uses old introspection endpoint. | Trusted endpoint/config check fails. |
| 67 | Restore | AS caller secret mismatch. | AS HTTP 401/403 classified dependency failure. |
| 68 | Restore | Canary active/inactive/expired probes. | Expected results pass before traffic. |
| 69 | Restore | Wrong audience/scope probe. | RS denies correctly. |
| 70 | Restore | Traffic opened before security approval. | Recovery gate blocks deployment. |
| 71 | DR | RPO đo DB nhưng bỏ revocation events. | RPO report rejected as incomplete. |
| 72 | DR | RTO kết thúc khi DB starts. | RTO definition corrected to security-ready. |
| 73 | DR | KMS restore chưa được diễn tập. | Drill incomplete. |
| 74 | DR | Cross-region restore. | Data, keys, events and trust validated. |
| 75 | DR | Backup có corruption đã replicate. | Known-good generation selected. |
| 76 | DR | Ransomware xóa primary và backup cùng account. | Separate immutable backup controls tested. |
| 77 | DR | Restore drill dùng production tokens. | Privacy/security violation, test blocked. |
| 78 | DR | Missing WAL injected. | Runbook halts or fences uncertain tokens. |
| 79 | DR | Old region rejoins. | Epoch/sequence/cache reconcile before service discovery. |
| 80 | DR | AS outage during recovery. | RS fails closed; no stale positive fallback. |
| 81 | Privacy | Subject deletion sau snapshot. | Deletion tombstone replay trước serving. |
| 82 | Privacy | Backup retention expired. | Lifecycle deletion/crypto-erasure policy applied. |
| 83 | Privacy | Token/secret trong audit logs. | Redaction scan fail. |
| 84 | Privacy | Backup download by unauthorized operator. | IAM/audit alert and access denied. |
| 85 | Privacy | Restore audit logs stored in same failure domain. | Resilience review identifies gap. |
| 86 | Schema | DB engine version differs. | Compatibility gate/isolated migration. |
| 87 | Schema | Migration drops security_epoch. | Migration test fails. |
| 88 | Schema | Missing extension/collation. | Restore validation fails before traffic. |
| 89 | Schema | Logical dump missing sequences/grants. | Integrity test detects incomplete restore. |
| 90 | Schema | App rollback tries DB rollback. | Security state/epoch not rolled back. |
| 91 | Monitoring | Backup age exceeds objective. | Alert fires. |
| 92 | Monitoring | Revocation watermark lag exceeds SLO. | Alert fires before recovery risk. |
| 93 | Monitoring | KMS decrypt canary fails. | Backup readiness red. |
| 94 | Monitoring | Restore drill overdue. | Operational alert and owner assigned. |
| 95 | Monitoring | Positive RS cache remains after fence. | Recovery gate blocks traffic. |
| 96 | E2E | Raw synthetic Bearer through RS after restore. | Real filter/introspector/authorization path validated. |
| 97 | E2E | Revoked synthetic token through every RS region. | All deny within freshness objective. |
| 98 | E2E | Old refresh token after family recovery. | Reuse policy enforced. |
| 99 | E2E | AS outage then recovery. | No false negative cache or fail-open. |
| 100 | E2E | Full DR game day. | RPO/RTO, revocation, key and traffic gates all pass. |

### 44.1. Chia tầng test

- **Unit:** epoch comparison, digest/key version mapping, event reducer, idempotency, schema/policy compatibility.
- **Integration:** DB restore + WAL, KMS, outbox/CDC, AS introspection, Redis flush, RS filter chain.
- **Chaos:** missing WAL, event gaps, KMS outage, old primary, stale cache, AS 429/5xx.
- **E2E:** multi-region traffic, synthetic revoked token probes, Client re-auth/refresh, full RTO/RPO drill.

### 44.2. Không PASS chỉ vì database connect

Một restore chỉ pass khi **token state, revocation, key recovery, policy, cache invalidation và protected API behavior** cùng được xác minh.

## 45. Checklist code review và DR readiness

### 45.1. Backup data và consistency

1. AS token/grant database có full/base backup được kiểm tra không?
2. WAL/binlog/transaction log archive có liên tục và đủ RPO?
3. Backup manifest ghi source cluster, snapshot time, schema version và recovery target?
4. Checksum/signature được verify sau upload?
5. Backup encryption key/DEK/KEK references có recovery path độc lập?
6. Revocation ledger/event stream có durable backup/replication riêng?
7. Revocation watermark và DB snapshot LSN có consistency evidence?
8. Transactional outbox và CDC checkpoints có được backup/reconcile?
9. Event replay idempotent theo event ID/sequence?
10. Sequence gaps/out-of-order events có dừng recovery gate?
11. Refresh-token family và reuse-detection markers có được backup?
12. Client registry/disabled-client events có được bảo toàn?
13. Scope/audience/resource policy version có trong manifest?
14. Token lookup digest và key version mapping có được bảo toàn?
15. Backup restore đã được thực hiện thật, không chỉ kiểm file tồn tại?

### 45.2. Keys, secrets và privacy

16. Backup KEK/HMAC keys được quản lý bởi KMS/HSM/escrow có dual control?
17. Plaintext private keys/client secrets không nằm trong DB dump?
18. Secret version references được ghi đúng và restore test được?
19. Compromised keys được rotate/revoke thay vì restore lại?
20. TLS trust roots/certificates được kiểm validity/hostname?
21. Backup account tách khỏi production admin?
22. Immutable/WORM retention chống xóa/sửa trái phép?
23. Cross-region/offsite copy nằm trong failure domain khác?
24. Restore/decrypt/download actions được audit độc lập?
25. Raw access/refresh tokens không nằm trong backups/logs/reports?

### 45.3. Restore correctness và token safety

26. Old AS writer được fence trước khi promote new primary?
27. Restore diễn ra trong isolated environment trước production?
28. WAL/CDC replay tới high-water mark có chứng cứ?
29. Revocation/client/family events sau snapshot được replay?
30. Nếu history thiếu, recovery epoch/fencing có được áp dụng?
31. Epoch nằm ngoài rollback domain và không thể bị rollback?
32. Old token records không bị bulk-update sang new epoch?
33. AS introspection enforce epoch trước khi trả active?
34. Expiry vẫn so với current trusted time sau restore?
35. Wrong issuer/audience/token kind vẫn bị reject?
36. Scope mapping và default-deny route rules vẫn đúng policy version?
37. Refresh family reuse markers không bị rollback?
38. RS L1/L2 positive caches được flush/namespace rotate?
39. Revocation tombstones được rebuild từ durable source?
40. In-flight futures/locks không được restore như authoritative state?

### 45.4. Service readiness, observability và drills

41. AS caller authentication và TLS probes pass?
42. Synthetic active/inactive/revoked/expired probes pass?
43. Wrong audience/scope/tenant probes bị deny?
44. Raw Bearer integration test đi qua real RS filter chain?
45. Client refresh/re-auth behavior sau epoch bump được kiểm?
46. AS outage cache miss fail closed?
47. RPO được đo riêng cho DB, revocation và refresh-family state?
48. RTO kết thúc ở security-ready traffic, không chỉ database start?
49. Backup age/WAL lag/event watermark có alerts?
50. KMS decrypt/integrity/restore drill có alerts?
51. Cache flush và AS traffic warmup có bounded concurrency?
52. Multi-region/old-node rejoin có fencing và epoch check?
53. Restore config không rollback security policy?
54. Deletion/privacy events được replay trước serving?
55. Dashboard có revocation delay, AS availability và cache state?
56. Có owner/approver cho epoch bump/global invalidation?
57. Có restore runbook và rollback criteria đã được diễn tập?
58. Restore drill có synthetic data và failure injection?
59. Evidence và actual RPO/RTO được ghi sau mỗi drill?
60. Security owner sign-off trước khi mở protected traffic?

### 45.5. Tiêu chí release

Không đánh dấu DR-ready chỉ vì backup job xanh. Phải chứng minh **restore được, decrypt được, revocation không mất, refresh reuse không bị bypass, old token không sống lại, RS policy đúng và traffic chỉ mở sau security probes**.

## 46. Câu hỏi tự kiểm tra và đáp án

**1. Opaque access token thường được xác minh ở đâu?**  
RS thường gọi AS token introspection theo RFC 7662; AS authoritative state quyết định active status theo hợp đồng.

**2. Vì sao restore database snapshot cũ nguy hiểm?**  
Nó có thể rollback revoke events và làm token đã revoke trở lại active.

**3. AS HTTP 200 `{"active":false}` có phải lỗi transport không?**  
Không. HTTP introspection thành công nhưng token-state negative; RS phải reject.

**4. AS HTTP 401 khi RS introspect có nghĩa user token revoked?**  
Không. Có thể RS Client credentials/permission sai; đó là dependency/config error.

**5. Có cần backup raw access tokens không?**  
Thường không. Backup protected handle digest/metadata và key versions là đủ nếu thiết kế lookup dựa trên digest.

**6. Mất HMAC lookup key có thể gây gì?**  
AS không map token được về record. Cần recover đúng key version hoặc invalidate/reissue tokens.

**7. Vì sao backup revocation ledger riêng?**  
RPO/consistency của revocation có thể khác database snapshot; thiếu event có thể làm token revoked sống lại.

**8. Transactional outbox giúp gì?**  
Ghi state change và event trong cùng DB transaction, giúp publish lại sau process crash.

**9. Redis positive cache có nên restore như token database không?**  
Không mặc định. Nó là derived snapshot có deadline; thường flush/rebuild từ AS.

**10. Vì sao cần recovery epoch?**  
Khi revocation history không đầy đủ, epoch fence vô hiệu hóa token generation không chắc chắn, ngăn stale active records được accept.

**11. Epoch lưu trong cùng backup DB có đủ không?**  
Không nếu database có thể rollback; current epoch phải nằm ở control plane độc lập/monotonic.

**12. Có thể bulk-update token records cũ sang epoch mới không?**  
Không. Điều đó làm tokens cũ hợp lệ lại. Record cũ giữ epoch cũ; token mới mới được issue với generation mới.

**13. Nếu replay đầy đủ WAL/revocation events thì có phải invalidate mọi token?**  
Không nhất thiết; nếu consistency, integrity và event completeness được chứng minh, có thể giữ tokens còn hợp lệ.

**14. Refresh token family cần backup những gì?**  
Current/previous token hashes, rotation sequence, reuse markers, revoked state, grant/client binding và expiry.

**15. Vì sao refresh token rotation rollback nguy hiểm?**  
Old refresh token có thể trông như chưa dùng, bypass reuse detection và tạo tokens mới.

**16. RPO và RTO khác nhau thế nào?**  
RPO là lượng dữ liệu/time có thể mất; RTO là thời gian mục tiêu để khôi phục service.

**17. RPO của DB 1 phút có nghĩa revocation RPO cũng 1 phút?**  
Không. Phải đo riêng revocation event ledger/watermark.

**18. Khi nào AS có thể mở traffic sau restore?**  
Khi DB, event replay, keys, epoch, policy và security probes đều pass; không chỉ health endpoint xanh.

**19. Vì sao phải fence old primary?**  
Để tránh split-brain và hai AS writers trả token state mâu thuẫn.

**20. DNS switch có đủ fencing không?**  
Không. Old writer có thể vẫn có kết nối/write access trực tiếp.

**21. Backup immutable có bảo đảm data sạch không?**  
Không. Nó ngăn sửa/xóa trong retention window; vẫn cần known-good generations, integrity và forensic validation.

**22. Checksum có chứng minh revocation history đầy đủ không?**  
Không. Checksum chỉ kiểm integrity của artifact; cần sequence/watermark/continuity evidence.

**23. Vì sao phải flush RS positive cache sau DR?**  
Để không dùng active snapshot cũ hoặc TTL bị reset; cache được rebuild từ AS authoritative state.

**24. Có nên restore in-flight futures/locks?**  
Không. Chúng gắn với process lifecycle đã chết; tạo lại coordination state sạch.

**25. Nếu KMS region chính down thì sao?**  
Dùng KMS/escrow recovery đã diễn tập theo dual control; không bypass encryption hay copy plaintext keys tùy tiện.

**26. Nếu private key đã compromise thì có restore lại không?**  
Không. Rotate/revoke key, cập nhật trust và đánh giá tokens/credentials bị ảnh hưởng.

**27. Vì sao config backup cần policy version?**  
Để tránh restore một config cũ đã bỏ audience validation hoặc default-deny security.

**28. RTO kết thúc khi DB process start có đúng không?**  
Không. Nên kết thúc khi protected traffic phục vụ đúng policy sau security probes.

**29. Có cần test bằng production token không?**  
Không. Dùng synthetic token/client/subject, không đưa bearer credentials thật vào drill.

**30. Quy tắc cốt lõi của Backup và restore opaque token là gì?**  
**Khôi phục đầy đủ dữ liệu và khóa có thể chứng minh; nếu revocation/token state không chắc chắn, invalidate generation liên quan và fail closed thay vì tin snapshot cũ.**

## 47. Bài thực hành theo cấp độ

### 47.1. Lab A — Lập inventory backup

Vẽ data flow AS/RS/KMS/Redis/DB/event bus. Phân loại authoritative, derived, secrets và ephemeral state. Ghi owner, backup frequency, RPO, RTO, retention và restore method.

**Đầu ra:** Backup inventory và manifest schema.

### 47.2. Lab B — Consistent database snapshot

Dựng PostgreSQL test DB có token records, grant/client và outbox. Tạo base backup + WAL archive, restore tới target time trong isolated environment. Kiểm schema, sequences, constraints và event watermarks.

**Đầu ra:** PITR drill report, không chứa production data.

### 47.3. Lab C — Revocation ledger replay

Issue synthetic T, backup DB, revoke T sau snapshot, restore DB rồi replay event. Assert introspection inactive. Bỏ event cố ý và kiểm recovery gate yêu cầu epoch fence.

**Đầu ra:** Test chứng minh revoked token không sống lại.

### 47.4. Lab D — Recovery epoch fencing

Tạo token epoch 42, advance external generation 43 sau simulated history loss. AS chỉ trả active cho records thuộc current generation. Verify old token inactive, new token được issue theo generation mới.

**Đầu ra:** Epoch enforcement unit/integration tests.

### 47.5. Lab E — Refresh-token family recovery

Issue R1, rotate thành R2, backup trước rotation rồi simulate restore. Replay rotation/reuse events hoặc invalidate family. Assert R1 không refresh được.

**Đầu ra:** Refresh rotation rollback regression test.

### 47.6. Lab F — KMS/HMAC key recovery

Tạo synthetic token handle digest với key version 3, rotate sang 4, test restore cả key metadata và decrypt permission. Mô phỏng key 3 unavailable và xác minh policy invalidate tokens phụ thuộc key đó.

**Đầu ra:** Key recovery runbook và audit evidence.

### 47.7. Lab G — Redis stale snapshot

Lưu positive cache T, revoke T, restore snapshot Redis cũ. RS recovery phải flush/rotate namespace, query AS và reject T.

**Đầu ra:** Integration test cache restore không resurrect token.

### 47.8. Lab H — Split-brain game day

Tạo hai AS test instances, fence một primary, replay event sequence và verify mọi introspection requests tới authoritative writer. Thử cho old node rejoin với epoch cũ và xác minh bị chặn.

**Đầu ra:** Fencing/region rejoin test.

### 47.9. Lab I — Full DR runbook

Simulate AS DB outage, restore known-good backup, recover keys, replay WAL/events, bump epoch khi cần, flush RS caches, run probes và canary traffic.

**Đầu ra:** RPO/RTO đo thực tế đến security-ready traffic.

### 47.10. Lab J — Backup integrity và ransomware

Tạo backup manifests/checksums, thử corrupted object, unauthorized deletion và KMS access denied. Kiểm immutable copy/dual control và select known-good backup.

**Đầu ra:** Threat-model test và recovery evidence.

### 47.11. Lab K — Privacy/deletion replay

Tạo synthetic subject/client deletion sau snapshot, restore và replay deletion tombstone trước serving. Scan backup/logs để chắc không có raw tokens/secrets.

**Đầu ra:** Privacy restore test và redaction report.

### 47.12. Lab L — Canary và release gates

Probe active, inactive, expired, revoked, wrong audience, wrong scope, wrong caller credential, AS timeout. Chỉ mở protected traffic khi tất cả security/service gates pass.

**Đầu ra:** Automated recovery gate checklist và sign-off record.

## 48. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection active state và metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint và semantics.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, grants, access/refresh token context.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token protection, refresh rotation/replay và modern OAuth security.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer credential handling và error semantics.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): mTLS client auth và certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained proof and replay.
- [PostgreSQL Documentation — Backup and Restore](https://www.postgresql.org/docs/current/backup.html): physical/logical backup, WAL/PITR.
- [PostgreSQL Documentation — pg_basebackup](https://www.postgresql.org/docs/current/app-pgbasebackup.html): base backup tool.
- [PostgreSQL Documentation — pg_verifybackup](https://www.postgresql.org/docs/current/app-pgverifybackup.html): backup manifest verification.
- [PostgreSQL Documentation — Continuous Archiving and PITR](https://www.postgresql.org/docs/current/continuous-archiving.html): WAL archive and point-in-time recovery.
- [PostgreSQL Documentation — pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html): logical dump.
- [PostgreSQL Documentation — pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html): logical restore.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle and access control.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): encryption/key management.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): do not log bearer secrets/PII.
- [NIST SP 800-34 Rev. 1 — Contingency Planning Guide](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final): contingency planning, BIA, recovery strategy and testing.
- [NIST SP 800-57 Part 1 Rev. 5 — Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycle and protection.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): backup, recovery, audit and access controls.

**Ghi chú triển khai:** Các schema, epoch, event ledger, metrics, PostgreSQL commands và RPO/RTO values trong bài là mô hình học thuật minh họa, không phải cấu hình đã chạy trên repository. Cần đối chiếu database/AS/KMS versions, recovery architecture, transaction boundaries và privacy/legal requirements. Không chạy lệnh minh họa trước khi có backup target, permissions, TLS, secret management và restore isolation phù hợp.

## 49. Kết luận: restore phải phục hồi cả availability lẫn security state

Với OAuth 2.0 opaque access token, AS là nguồn authoritative cho trạng thái token mà RS hỏi qua introspection. Vì vậy một backup/restore strategy đáng tin cần:

1. **Backup đúng nguồn:** token records, grants, Client registry, refresh families, revocation ledger, outbox/WAL, policy versions và key metadata.
2. **Giữ consistency:** snapshot transaction boundary, log/event watermarks, idempotent replay và fencing stale writers.
3. **Bảo vệ keys:** backup encryption, HMAC lookup và TLS/client credentials qua KMS/HSM/secret recovery riêng, có dual control.
4. **Ngăn token resurrection:** replay đầy đủ revoke events hoặc bump external recovery epoch để invalidate tokens/families không chắc chắn.
5. **Xem cache là derived state:** flush positive L1/L2 snapshots và in-flight futures; rebuild từ trusted AS, không reset TTL.
6. **Khôi phục refresh rotation:** giữ reuse markers và family sequence; nếu thiếu history thì revoke family/re-auth.
7. **Restore có isolation và gates:** DB, keys, events, policy, probes, canary và security owner approval trước khi mở protected traffic.
8. **Đo RPO/RTO thực:** kết thúc RTO khi service security-ready; RPO của revocation/refresh state được theo dõi riêng.
9. **Diễn tập định kỳ:** restore drills, missing-WAL/event injection, KMS outage, split-brain, stale Redis và synthetic revoked-token probes.
10. **Bảo vệ dữ liệu:** immutable backups, least privilege, audit độc lập, retention/deletion replay và không lưu raw bearer credentials.

**Một hệ thống đã restore chỉ thực sự sẵn sàng khi nó có thể chứng minh token active còn hợp lệ, token revoked vẫn bị từ chối, refresh-token reuse không bị quên, khóa tin cậy còn nguyên và mọi RS đang áp dụng cùng một security generation.**
