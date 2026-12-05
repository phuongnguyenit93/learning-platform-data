# Runbook vận hành Authorization Server cho OAuth 2.0 opaque access token

**Chương:** Operations  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Authorization Server (AS) là thành phần trung tâm cấp access token, quản lý trạng thái token, xác thực Resource Server (RS) khi RS introspect và xử lý thu hồi. Với **opaque access token**, RS không thể tự đọc claims từ token string theo cách của JWT; nó phụ thuộc vào **introspection endpoint** của AS để nhận quyết định `active` và metadata theo quyền được cấp. Vì vậy, sự cố AS có thể đồng thời ảnh hưởng đến **đăng nhập/cấp token mới**, **xác thực API đang chạy**, **thu hồi token**, **quản lý client credentials** và **phạm vi tenant/issuer**.

Runbook này hướng dẫn đội vận hành phát hiện, phân loại, khoanh vùng, xử lý và khôi phục các sự cố AS trong môi trường production. Nội dung tập trung vào **vận hành an toàn**: khi chưa xác minh được token, RS không được tự coi token là hợp lệ; khi AS lỗi, cần phân biệt lỗi của RS caller với trạng thái token của end user; khi thu hồi, cần đo thời gian từ lúc revoke đến lúc mọi RS từ chối token theo SLA đã công bố.

**Phạm vi:** OAuth 2.0 Authorization Server, opaque access tokens, token introspection theo RFC 7662, revocation theo RFC 7009, RS→AS authentication bằng client secret hoặc mTLS, token store/database/cache, high availability, observability, incident response và disaster recovery. Runbook không thay thế quy trình nội bộ về phê duyệt thay đổi, quản lý secrets, phân loại dữ liệu hoặc thông báo sự cố.

> **Nguyên tắc vận hành:** **Availability không được đánh đổi bằng fail-open authentication.** Nếu AS không thể đưa ra quyết định tin cậy, chỉ được dùng một positive introspection result đã xác minh và còn fresh theo chính sách được duyệt; nếu không có bằng chứng đó, protected request phải bị từ chối theo dependency-error contract. Không trả `active:true` mặc định, không tắt TLS, không thử issuer khác để tìm nơi chấp nhận token, và không log raw bearer/refresh token.

Các hostname, namespace, service names, metric names, số lượng replica, thời gian và lệnh trong bài là **ví dụ minh họa**. Thay bằng thông tin đã phê duyệt của môi trường. Không chạy lệnh thay đổi/khôi phục ở production nếu chưa xác nhận cluster, namespace, tenant, issuer và change/incident authority.

## 1. Mục tiêu và ranh giới trách nhiệm

Runbook được thiết kế để trả lời nhanh các câu hỏi:

1. AS có đang cấp token và introspect token được không?
2. RS nào/tenant nào/issuer nào bị ảnh hưởng?
3. Lỗi nằm ở **RS→AS authentication**, **AS application**, **token store/database**, **replication**, **cache**, **network/TLS** hay **capacity**?
4. Token bị từ chối do AS trả `active:false` hay do AS dependency failure?
5. Revocation có được phản ánh đến mọi RS trong freshness SLA không?
6. Có dấu hiệu token/secret bị lộ, issuer routing sai hoặc cross-tenant access không?
7. Có thể khôi phục bằng failover/scale/credential rotation mà không mở quyền truy cập sai không?

### Thành phần trong phạm vi

| Thành phần | Vai trò | Chủ sở hữu vận hành thường gặp |
|---|---|---|
| **Authorization Server application** | OAuth endpoints: authorization, token, introspection, revocation và client administration theo deployment. | IAM/Identity platform. |
| **Introspection endpoint** | Xác minh opaque token, trả `active` và metadata được phép. | IAM + API platform. |
| **Token store** | Trạng thái token, expiration, revocation, grant/subject/client associations. | IAM + database team. |
| **AS cache** | Tăng tốc token lookup/policy lookup theo consistency contract. | IAM/platform. |
| **RS clients** | Xác thực với AS bằng credential được cấp quyền introspection. | Service owners + IAM. |
| **RS fleet/API Gateway** | Gọi introspection, kiểm claims/scope/audience/tenant và phục vụ API. | API platform/service teams. |
| **Secrets/certificates/PKI** | Basic client secret, mTLS identity, TLS trust roots, key lifecycle. | Security/PKI/secrets team. |
| **Network/DNS/LB** | Routing, TLS termination, health checks, egress, rate limits. | SRE/network platform. |
| **Monitoring/audit** | Metrics, traces, logs, security events và incident timeline. | SRE/SecOps/IAM. |

### Ranh giới quan trọng

- **AS HTTP 401** tại introspection có thể có nghĩa RS caller credential sai; không mặc nhiên chứng minh user access token hết hạn.
- **AS HTTP 200 `{"active":false}`** là kết quả token inactive; không phải network failure.
- **AS timeout/429/5xx** không cho biết token inactive; RS chưa có quyết định đáng tin.
- **RS HTTP 401** gửi tới API Client có thể xuất phát từ `active:false`, thiếu Bearer hoặc lỗi mapping; phải xem AS outcome riêng.
- **AS revocation endpoint** xử lý token revocation theo authorization/credential của caller; nó không tự bảo đảm mọi cache tại RS bị invalidated tức thời.

## 2. Sơ đồ hệ thống và trust boundaries

```mermaid
flowchart LR
    C["OAuth Client / BFF"] -->|"Bearer access token"| G["API Gateway"]
    G --> R["Resource Server"]
    R -->|"POST /introspect + RS credential"| I["AS Introspection API"]
    C -->|"Authorization / token grant"| T["AS Token Endpoint"]
    C -->|"POST /revoke"| V["AS Revocation Endpoint"]
    I --> S[("Token State Store")]
    T --> S
    V --> S
    S <--> D[("Primary Database / Replicas")]
    I --> A["Audit / Security Events"]
    T --> A
    V --> A
    M["Metrics / Logs / Traces"] --- I
    M --- S
    M --- R
```

### Trust boundaries cần giữ

1. **Client→RS:** Client gửi Bearer access token tới đúng API audience.
2. **RS→AS:** RS gửi token qua TLS tới introspection endpoint đã cấu hình, kèm RS caller authentication.
3. **AS→Token store:** AS đọc trạng thái token từ nguồn dữ liệu có consistency phù hợp với revocation SLA.
4. **AS→RS:** AS chỉ trả metadata cần thiết cho RS caller có quyền introspection.
5. **Client→Revocation endpoint:** Caller chỉ revoke token theo grant/credential/authorization contract.
6. **AS→Audit:** Cấp, introspect, revoke, credential failure và administrative changes được audit theo chính sách.

**Không để Client quyết định introspection URL** bằng query/header tùy ý. Opaque token string không phải bằng chứng để RS thử nhiều AS. Endpoint phải lấy từ trusted issuer/tenant configuration.

## 3. Chuẩn bị trước khi có incident

Runbook chỉ hữu ích khi thông tin vận hành đã được chuẩn bị. Mỗi production environment cần có một **service inventory** được duy trì ngoài bài viết:

| Thông tin cần có | Ví dụ placeholder | Cần xác nhận |
|---|---|---|
| AS service/cluster | `authorization-server-prod` | Cluster, namespace, deployment. |
| Issuer identifier | `https://login.example.com/realms/main` | Exact issuer string và owner. |
| Introspection URL | `https://login.example.com/oauth2/introspect` | Trusted endpoint, TLS hostname. |
| Revocation URL | `https://login.example.com/oauth2/revoke` | Endpoint và caller authorization. |
| Token endpoint | `https://login.example.com/oauth2/token` | Grant types được bật. |
| Token store | `oauth-token-db` | Primary/replica topology, backup owner. |
| AS cache | `token-state-cache` | TTL, invalidation, failure behavior. |
| RS caller identities | `orders-rs, payments-rs` | Owner, scopes/permissions, secret/cert reference. |
| Rate limits | `per RS / tenant / endpoint` | Approved quotas and burst. |
| SLOs | `availability, p95/p99, revoke freshness` | Approved targets. |
| On-call contacts | `IAM, DB, network, SecOps` | Primary/secondary/escalation. |
| Recovery dependencies | `DNS, PKI, secrets, KMS` | Who can approve/use them. |

### Access cần có

- Read-only access tới dashboards/logs/traces/AS admin health.
- Quyền xem AS deployment, pod events, ingress/LB health và database replica state.
- Quyền xác minh RS credential **metadata/version**, không cần hiển thị secret raw.
- Quyền chạy synthetic checks bằng **synthetic test client/token**.
- Quyền kích hoạt incident/change process.
- Quyền revoke token hoặc disable client chỉ theo quy trình phê duyệt.

**Không lưu secret, token hoặc private key trong runbook, ticket, chat, terminal history hay dashboard annotations.** Dùng secret manager/PKI console đã được phê duyệt.

## 4. Severity và tiêu chí kích hoạt incident

Severity phụ thuộc **security impact, số API/tenant/issuer bị ảnh hưởng, availability và khả năng xác minh token**, không chỉ số lượng HTTP 5xx.

| Mức | Dấu hiệu | Hướng xử lý |
|---|---|---|
| **SEV-1 Critical** | Nghi token/RS secret/private key compromise; fail-open; cross-issuer/cross-tenant acceptance; revocation bị bỏ qua vượt policy; AS/token store mất integrity. | Kích hoạt Security Incident Commander, cô lập trust boundary, preserve evidence, revoke/rotate theo phê duyệt. |
| **SEV-2 Major** | AS toàn vùng không sẵn sàng; đa số protected APIs không thể xác thực; token issuance/revocation diện rộng lỗi; database primary/replicas mất consistency nghiêm trọng. | Incident commander + IAM/DB/network; khôi phục có kiểm soát, cập nhật stakeholders. |
| **SEV-3 Partial** | Một issuer/tenant/RS group lỗi, p99/429/503 vượt SLO, credential/cert sắp hết hạn nhưng chưa outage diện rộng. | Service owner + IAM xử lý theo runbook, theo dõi blast radius. |
| **SEV-4 Low** | Cảnh báo capacity/latency nhẹ, lỗi synthetic đơn lẻ, dashboard gap không ảnh hưởng security/availability. | Tạo work item, kiểm soát trend và corrective action. |

### Kích hoạt ngay Security Incident nếu

- Raw access/refresh token, RS client secret, mTLS private key hoặc AS signing/encryption key có dấu hiệu lộ.
- RS chấp nhận request khi AS unavailable mà không có permitted fresh evidence.
- Token của tenant/issuer A được chấp nhận trong context B.
- Token đã revoke vẫn được chấp nhận vượt revoke freshness SLA.
- AS introspection trả metadata nhạy cảm cho RS không được phép.
- Có dấu hiệu sửa token store/audit hoặc administrator trái phép.

**Không hạ severity chỉ vì API vẫn trả 200.** 200 trái quyền có thể nghiêm trọng hơn outage.

## 5. Vai trò và nguyên tắc điều phối

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Xác định severity, điều phối, duyệt hướng khôi phục, quản lý timeline và communications. |
| **IAM/AS on-call** | AS app/introspection/token endpoint/config/client registration. |
| **Database on-call** | Token store availability, lock/connection pool, replication/backup/restore. |
| **Network/Platform on-call** | DNS, ingress/LB, firewall, egress, TLS, pods/nodes. |
| **Security/SecOps** | Token/secret compromise, audit, containment, evidence và notification. |
| **RS/API owner** | RS credentials/config, retry/cache, request impact và application error mapping. |
| **Scribe/Communications** | Ghi timeline, quyết định, impact và status update. |

### Điều phối

1. Một người điều phối duy nhất giữ incident timeline và quyết định severity.
2. Mỗi thay đổi có **owner, scope, expected effect, rollback** và người xác nhận.
3. Không đồng thời đổi AS endpoint, rotate RS credentials, failover database và tăng retry nếu chưa biết nguyên nhân; thay nhiều biến khiến không thể xác định hiệu quả.
4. Ghi rõ thời gian theo UTC và timezone vận hành; correlate request/trace IDs đã redacted.
5. Chỉ đóng incident sau khi **security invariants** và recovery SLO được xác nhận, không chỉ sau khi dashboard xanh.

## 6. Dashboard và signals tối thiểu

### AS health

| Signal | Ý nghĩa | Alert gợi ý |
|---|---|---|
| Token endpoint availability/latency | Khả năng cấp access token mới. | Error ratio hoặc p95/p99 vượt SLO. |
| Introspection endpoint availability/latency | Khả năng RS xác minh token. | 5xx/timeout tăng, p99 vượt budget. |
| Revocation endpoint success/failure | Caller có revoke được token không. | Failures hoặc propagation delay tăng. |
| AS process saturation | CPU, heap, GC, thread/worker pool. | Sustained saturation, queue buildup. |
| AS HTTP connection pool | Active/idle/pending connections outbound. | Pool starvation/downstream queue. |
| AS inbound connections | Accept queue, TLS handshakes, active requests. | Connection spikes / handshake errors. |

### Token store/database

- Query latency p50/p95/p99 theo query class.
- Connection pool leased/idle/pending, wait time và timeout.
- Slow queries/locks/deadlocks/transaction aborts.
- Primary/replica lag và read-routing behavior.
- Token-state lookup errors, cache hit/miss/eviction.
- Revocation commit timestamp và propagation/invalidation delay.
- Backup/restore status và storage capacity.

### RS caller và tenant

- Introspection calls/s theo **RS client alias** và AS cluster.
- HTTP status class: 200 active/inactive, 400, 401, 403, 429, 5xx, timeout.
- `active:true` vs `active:false` counts (không suy ra nguyên nhân inactive).
- RS caller authentication failure (`invalid_client`/mTLS errors).
- Rate-limit decisions theo bounded client/tenant alias.
- Per-issuer/tenant p95/p99 và error ratio.

### Metrics privacy

Không đưa các giá trị sau vào labels:

- Raw access/refresh token, token digest có thể correlate, Authorization header.
- Client secret/private key/certificate private material.
- `sub`, email, username, user ID hoặc tenant ID không giới hạn.
- Full request body introspection/revocation.

Dùng alias có bounded cardinality như `rs_client=orders-rs`, `issuer_cluster=eu-main`, `outcome=active|inactive|timeout|invalid_client`. Nếu cần điều tra cá nhân, dùng audit store có kiểm soát truy cập và retention riêng.

## 7. Phân biệt các outcome quan trọng

| Lớp | Ví dụ | Diễn giải vận hành | Hành động |
|---|---|---|---|
| **Token inactive** | AS HTTP 200 `{"active":false}`. | AS đưa ra quyết định inactive. | RS từ chối token; không retry để tìm active. |
| **Token active** | AS HTTP 200 `{"active":true,...}`. | AS xác nhận active tại thời điểm lookup. | RS tiếp tục validate audience/scope/exp/tenant/proof. |
| **RS caller authentication failure** | AS HTTP 401/`invalid_client`. | RS credential hoặc mTLS identity có vấn đề. | Alert IAM/RS owner; không báo user token expired. |
| **RS caller unauthorized** | AS HTTP 403. | RS thiếu quyền introspection hoặc policy. | Kiểm registration/permission, fail closed. |
| **Rate limited** | AS HTTP 429. | Quota/burst vượt mức. | Kiểm traffic, retry-after, caller quotas. |
| **AS unavailable** | 502/503/504, timeout. | Không có quyết định token tin cậy. | Fail closed/dependency error; kiểm AS/dependencies. |
| **Protocol error** | 200 body malformed/missing `active`. | Contract/parser/config không hợp lệ. | Fail closed, alert; không mặc định inactive. |
| **Local authorization deny** | Active nhưng thiếu scope/sai audience/tenant/owner. | Token active nhưng không có quyền cho API này. | 403/401 theo policy; không introspect lại vô hạn. |

### Lưu ý về API response

Spring Security mặc định có thể map lỗi authentication thành 401; một hệ thống có thể cấu hình dependency error mapping khác (ví dụ 503) để Client không refresh vô ích. **HTTP status ở API RS không đủ phân loại sự cố AS**. Luôn đối chiếu outcome và request ID ở RS→AS, nhưng không log token.

## 8. Synthetic checks an toàn

Synthetic check cần kiểm tra các luồng mà không dùng user/token production:

1. **AS liveness:** process đang sống; không nhất thiết chứng minh token store hoạt động.
2. **AS readiness:** có thể nhận traffic; kiểm dependency cần thiết theo readiness policy.
3. **Introspection synthetic:** test token active được cấp riêng cho health checker, RS caller riêng với quyền tối thiểu.
4. **Inactive synthetic:** token fixture đã revoke/unknown; kiểm `active:false`.
5. **Revocation synthetic:** cấp token test, revoke, đợi propagation trong budget, introspect lại inactive.
6. **RS caller auth synthetic:** xác minh credential/cert test đúng, không dùng secret production để thử brute force.

### Không dùng token user thật làm health check

- Health check không được tạo session/token dài hạn hoặc cấp scope rộng.
- Không ghi synthetic token vào logs/metrics.
- Không làm tăng quota AS production vượt mức.
- Tách readiness của AS với availability của một downstream optional dependency.
- Không trả health endpoint công khai metadata/credentials/tenant state.

### Ví dụ outcome kỳ vọng

```text
Synthetic active:
    HTTP 200 + JSON active=true + expected audience

Synthetic revoked:
    HTTP 200 + JSON active=false

Synthetic RS caller credential:
    AS accepts dedicated health-check RS identity

AS dependency unavailable:
    readiness fails or degraded state per deployment policy
    protected API does not fail open
```

## 9. Quy trình triage chung trong 10 phút đầu

**Bước 1 — Xác nhận symptom**

- Alert từ token endpoint, introspection, revocation hay RS API?
- Bắt đầu lúc nào? Sau deploy, secret/certificate rotation, DB failover, policy change hay traffic spike?
- Tất cả tenants/issuers hay chỉ một route/RS client?
- Tỷ lệ valid user requests bị ảnh hưởng hay chỉ invalid-token traffic tăng?

**Bước 2 — Kiểm tra AS và dependency**

- Readiness/liveness và pod restart/OOM/GC.
- Ingress/LB/DNS/TLS handshake errors.
- Database primary/replica, connection pool, locks, lag.
- Cache cluster availability/invalidation.
- AS thread/worker/connection pool saturation.

**Bước 3 — Phân loại AS response**

- 200 active true/false.
- 401 invalid_client.
- 403 insufficient caller permission.
- 429 quota.
- 5xx/timeout.
- 200 malformed/missing active.

**Bước 4 — Xác định blast radius**

- Issuer/tenant/RS client nào?
- API nào phụ thuộc introspection?
- Token issuance mới, request đang chạy, revoke hay refresh bị ảnh hưởng?
- Có nguy cơ cross-issuer/cross-tenant hoặc credential exposure không?

**Bước 5 — Chọn playbook cụ thể**

Không thực hiện các hành động có blast radius rộng (disable client, rotate tất cả credentials, flush mọi caches, promote database replica) khi chưa có bằng chứng và approval theo quy trình.

## 10. Playbook A — Introspection endpoint không sẵn sàng

### Triệu chứng

- RS nhận timeout, connection reset, 502/503/504 khi gọi `/introspect`.
- Synthetic introspection fail ở một hoặc nhiều region.
- API protected trả dependency errors/401 do error mapping.
- AS pods restart, readiness fail, worker/thread pool hoặc inbound queue cạn.
- Token endpoint có thể vẫn hoạt động trong khi introspection riêng bị lỗi.

### Khoanh vùng

1. **Endpoint:** health/readiness của AS, ingress/LB route và TLS certificate.
2. **Application:** pod restarts, OOM, CPU throttling, GC pause, thread pool/worker saturation.
3. **Database:** token lookup latency, connection pool, locks, failover/replica status.
4. **Cache:** cache cluster down, stale data, miss storm hoặc connection pool exhausted.
5. **Network:** DNS, firewall, egress, proxy, TLS handshake/hostname mismatch.
6. **Traffic:** RPS, token churn, retry amplification, client/tenant burst.

### Hành động theo thứ tự

1. Mở incident theo severity và xác định issuer/tenant/RS bị ảnh hưởng.
2. So sánh health của token endpoint, introspection và revocation; không giả định cả ba cùng lỗi.
3. Kiểm tra AS service/ingress events và resource saturation.
4. Kiểm tra token store read path, cache health và connection pools.
5. Nếu vừa deploy, đối chiếu phiên bản, config diff, endpoint routing và dependency changes.
6. Nếu chỉ một region lỗi, xác minh trusted regional route/replica trước khi failover.
7. Chỉ rollback/restart/scale theo change process và với một thay đổi có owner/rollback.
8. Chạy synthetic active + inactive sau khi AS phục hồi; kiểm RS nhận đúng kết quả.

**Không làm:** không map timeout thành `active:false`; không bật fail-open; không tắt TLS; không thử issuer khác; không tăng retries tại mọi RS cùng lúc.

### Điều kiện đóng

- Synthetic introspection active và inactive đều cho kết quả mong đợi.
- RS caller auth hoạt động; AS 401/403 không còn bất thường.
- AS p95/p99, 429/5xx và pool pending trở về trong SLO.
- Revocation propagation và cache freshness được xác minh.
- Không có request được cho phép khi chưa có verified active evidence.

## 11. Playbook B — Introspection latency hoặc p99 tăng cao

| Tầng | Kiểm tra | Hướng xử lý |
|---|---|---|
| RS pool | leased/available/pending, lease wait. | Connection pool lifecycle/limits, response leaks, noisy neighbor. |
| Network/TLS | RTT, connect, handshake, resets. | DNS/LB/route/certificate, keep-alive, network saturation. |
| AS app | CPU, GC, worker queue, request duration. | Capacity, slow code path, thread/worker sizing. |
| Token store | Lookup p95/p99, slow queries, locks. | Query plan/index/connection pool; phối hợp DB owner. |
| AS cache | Hit/miss, eviction, invalidation, stale. | Kiểm consistency; không kéo dài TTL vượt revoke SLA. |
| Replication | Lag giữa primary và read replicas. | Route reads theo consistency contract; không bỏ revocation check. |
| Rate limit | 429 theo RS/client/tenant. | Xác định caller burst, quota và retry-after behavior. |

**Hành động:** xác định latency bắt đầu ở RS pool wait hay AS processing; so sánh p50/p95/p99; kiểm số introspection calls trên mỗi logical request; tìm retry chồng lớp; kiểm unique token rate/cache miss burst; kiểm DB query/replica lag; scale theo load test/DB capacity; cô lập noisy tenants bằng quota/bulkhead đã duyệt; đo lại p95/p99, AS QPS và revoke-to-deny freshness.

AS trả `active:false` có thể nhanh và là kết quả hợp lệ. AS timeout/503 có thể chậm và **không có token decision**. Dashboard phải tách active/inactive, caller-auth failures, 429/5xx/timeout và local authorization denials. Không tăng inactive count khi AS outage bằng cách đổi error mapping.

## 12. Playbook C — AS HTTP 401 / invalid_client từ Resource Server

### Phân biệt credential

```text
Client -> RS:
    Authorization: Bearer <opaque access token>

RS -> AS:
    Authorization: Basic <RS introspection client credential>
    OR mTLS client certificate

AS HTTP 401 invalid_client:
    RS -> AS identity is rejected
    It does NOT prove the user's access token is expired.
```

### Quy trình xử lý

1. Xác nhận đúng AS hostname/issuer và introspection endpoint.
2. Xác định RS client alias từ audit/metrics; không tìm secret bằng cách in raw config.
3. Kiểm secret manager version/rotation timestamp và RS deployment rollout state.
4. Kiểm AS client registration: enabled, authentication method và introspection permission theo implementation.
5. Với Basic: kiểm client ID/secret pair, encoding theo RFC 6749 Section 2.3.1 và AS contract.
6. Với mTLS: kiểm certificate validity, SAN/subject mapping, trust chain, EKU, revocation/OCSP policy và fingerprint đã đăng ký.
7. Đối chiếu thời điểm lỗi với secret/cert rollout và RS pod versions.
8. Khôi phục credential theo quy trình rotation/rollback; không paste secret vào incident chat.
9. Chạy synthetic introspection bằng RS identity bị ảnh hưởng.
10. Kiểm các RS khác không bị dùng nhầm credential/identity.

**Không làm:** không đổi sang RS client có quyền rộng hơn; không disable caller authentication; không forward Client Bearer làm RS credential; không retry cùng secret/cert sai; không map AS 401 thành user `invalid_token` một cách mù quáng.

### Điều kiện đóng

- AS nhận đúng RS identity và permission tối thiểu.
- Synthetic active/inactive được xử lý đúng.
- RS credential version mới được rollout đầy đủ; credential cũ được retire theo kế hoạch.
- Không có secret/private key bị lộ trong logs hoặc ticket.

## 13. Playbook D — AS HTTP 403 / RS thiếu quyền introspection

Nguyên nhân có thể: RS client chưa được cấp quyền gọi introspection; RS gán nhầm audience/resource/tenant; AS policy thay đổi; multi-tenant RS dùng credential tenant khác; hoặc mTLS identity được nhận diện nhưng thiếu permission.

**Cách xử lý:** lấy RS client alias và endpoint từ telemetry đã redacted; xác minh RS identity bằng AS admin/audit view; kiểm policy/permission cụ thể cho introspection; đối chiếu tenant/issuer/registration; rollback policy theo approval hoặc cấp quyền tối thiểu đúng owner; chạy negative test để RS khác không introspect vượt quyền; audit thay đổi policy và xác nhận metadata không bị lộ.

**403 là lỗi caller authorization**, không phải bằng chứng token inactive. RS vẫn fail closed cho protected request.

## 14. Playbook E — AS HTTP 429 / rate limit

### Triage

1. Xác định quota scope: per RS identity, endpoint, tenant, IP hay global.
2. Đối chiếu offered RPS, actual AS attempts, retry multiplier và cache hit ratio.
3. Kiểm một logical request có bị Gateway + RS + HTTP client retry chồng nhau không.
4. Xác định invalid-token flood/token guessing có làm AS tốn quota không.
5. Kiểm burst sau deployment/rolling restart khiến local caches cùng cold.
6. Đối chiếu `Retry-After` với RS total deadline và retry policy.

### Hành động

- Giảm duplicate retries; chỉ có một retry owner cho introspection.
- Bật/điều chỉnh backpressure, bounded concurrency và per-RS/tenant quotas.
- Phân loại `active:false` là terminal; không retry.
- Dùng `Retry-After` đúng semantics; nếu thời gian chờ vượt remaining deadline thì dừng.
- Scale AS/token store chỉ khi capacity đã được đo và DB có headroom.
- Tách invalid-token abuse khỏi legitimate valid-token workload.
- Không tăng quota không giới hạn hoặc tắt rate limit dài hạn.

### Điều kiện đóng

- AS attempts/logical call trở lại budget.
- 429 giảm mà không có fail-open.
- Valid clients có fair access; một RS/tenant không chiếm toàn bộ quota.
- Token inactive vẫn bị từ chối và AS không bị retry flood.

## 15. Playbook F — Token store/database chậm hoặc không sẵn sàng

### Dấu hiệu

- AS process healthy nhưng introspection p95/p99 cao.
- Database connection pool pending/timeout, slow query, lock/deadlock.
- Token issuance, introspection và revocation cùng bị ảnh hưởng hoặc chỉ một operation.
- Replica lag tăng, revocation commit chưa xuất hiện trên read replica.

### Hành động

1. Xác nhận database primary/replica health, pool saturation, storage, locks và query plans.
2. Phân biệt connection exhaustion với query chậm hoặc replication lag.
3. Nếu vừa deploy schema/index/query, đối chiếu change và rollback plan.
4. Chỉ route introspection reads sang replica nếu **consistency guarantees** đáp ứng revocation freshness SLA.
5. Nếu cần failover primary, để DB owner/IC thực hiện theo DB runbook; xác nhận RPO/RTO và write fencing trước promote.
6. Sau failover, xác minh token vừa revoke không bị resurrect từ replica cũ.
7. Kiểm idempotency/transaction state của revocation và refresh-token rotation.
8. Chạy synthetic token issue → introspect active → revoke → introspect inactive.

**Cảnh báo consistency:** replica có thể phục vụ nhanh nhưng chưa thấy revoke mới. Không dùng read replica stale cho introspection chỉ vì p99 tốt hơn. Nếu consistency không đạt SLA, route sang primary/consistent read hoặc fail closed theo thiết kế.

**Không làm:** không xóa token rows để giảm DB load; không restore snapshot cũ khi chưa đánh giá state loss; không promote replica lagging bỏ qua RPO; không tắt revocation lookup.

## 16. Playbook G — Cache outage, stale cache hoặc revocation propagation trễ

| Sự cố | Tác động | Hành động |
|---|---|---|
| AS cache unavailable | AS phải đọc DB nhiều hơn; latency/DB load tăng. | Backpressure/scale DB, fail closed khi không thể xác minh. |
| Cache positive stale | Token đã revoke có thể còn active. | Invalidate/fix freshness, đánh giá security impact. |
| Negative cache stale | Token hợp lệ có thể bị từ chối. | Xác minh issuance replication, giảm/clear scoped entries theo change. |
| Invalidation event lost | AS nodes giữ dữ liệu cũ. | Replay event hoặc invalidate đúng namespace theo approved procedure. |
| Cache stampede | Nhiều lookup cùng key khi expiry. | Single-flight/jittered refresh/admission controls trong freshness budget. |

### Quy trình revoke-to-deny

1. Xác nhận revocation request được authorize và AS đã commit revoked state.
2. Ghi timestamp commit từ audit/source of truth.
3. Kiểm AS cache, replica propagation và invalidation events.
4. Chạy synthetic introspection tới từng AS region/replica path.
5. Chạy RS probe cho từng cluster/tenant có cache.
6. Đo thời điểm mọi RS từ chối token.
7. So sánh revoke-to-deny với SLA; nếu vượt, đánh giá incident security và blast radius.
8. Invalidate cache theo token/issuer/tenant namespace **đã được phê duyệt**, không dump raw token vào lệnh hoặc log.

### Positive cache policy

- TTL không vượt `exp`, AS cache directives và revoke freshness budget.
- `Cache-Control: no-store` phải được tôn trọng theo contract.
- Không cache AS 401/403/429/503/timeout như `active:false`.
- Không dùng connection TTL làm token cache TTL.
- Không để stale active entries sống qua AS policy/tenant disable event.

Nếu invalidation không tin cậy, có thể giảm/disable positive introspection cache theo rollout đã duyệt, đồng thời kiểm capacity AS trước khi áp dụng diện rộng. Không tự tăng TTL để tránh AS overload. Nếu AS không thể đáp ứng load không cache, cần kế hoạch capacity/backpressure; **không chấp nhận token chưa xác minh**.

## 17. Playbook H — TLS certificate hết hạn hoặc không được tin cậy

### Phân biệt hai hướng TLS

| Hướng | Certificate xác minh | Lỗi thường gặp |
|---|---|---|
| **RS→AS server TLS** | RS xác minh AS server certificate/hostname/CA. | AS cert expired, SAN mismatch, missing intermediate, truststore cũ. |
| **RS→AS client mTLS** | AS xác minh RS client certificate/chain/identity. | RS cert expired, wrong SAN/EKU, CA not trusted, registration mismatch. |
| **Client→Gateway/RS TLS** | Client xác minh public API certificate; nếu mTLS, gateway xác minh client cert. | Không trực tiếp chứng minh RS→AS mTLS hợp lệ. |

### Quy trình

1. Xác định lỗi nằm ở server certificate hay RS client certificate.
2. Kiểm hostname/SAN, issuer/CA chain, validity window, EKU, truststore version và clock skew.
3. Kiểm cert rotation timeline với RS pods, AS ingress/LB và secret/cert manager.
4. Xác minh đúng cert fingerprint/alias từ PKI console, không export private key vào ticket.
5. Nếu AS server cert đổi, cập nhật trust chain theo quy trình PKI và rollout truststore.
6. Nếu RS client cert đổi, đăng ký certificate mới tại AS, rollout client TLS context và **drain pool connections đã handshake bằng cert cũ**.
7. Chạy synthetic introspection từ từng RS cluster/tenant.
8. Theo dõi handshake failure, client identity và connection churn.

**Không làm:** không tắt hostname verification, trust-all certificate hoặc chuyển sang HTTP; không copy private key vào pod manifest/log; không dùng certificate của RS khác để chữa lỗi; không coi pooled mTLS connection cũ là đã dùng certificate mới.

## 18. Playbook I — RS client secret hoặc mTLS credential sắp hết hạn/đã bị lộ

### Trước khi rotate

1. Xác định đúng RS client alias, issuer, AS endpoint và các consumers.
2. Kiểm credential type: Basic secret, private-key JWT, mTLS certificate hay phương thức khác.
3. Xác định có dual-credential/overlap window được hỗ trợ hay không.
4. Xác nhận secret/cert mới được provision qua approved secret manager/PKI.
5. Chuẩn bị rollout, rollback và monitoring; không paste credential vào ticket.

### Rotation có overlap (nếu AS hỗ trợ)

```text
Phase 1:
    Register new RS credential at AS
    Keep old credential valid during bounded overlap

Phase 2:
    Publish new credential/certificate reference
    Roll RS instances gradually
    Verify each instance uses the new identity

Phase 3:
    Observe introspection success and old-credential usage
    Confirm all RS instances migrated

Phase 4:
    Revoke/remove old credential
    Verify old credential now fails
    Close rotation change
```

**Không phải mọi AS cho phép hai client secrets đồng thời.** Nếu không có overlap, dùng phương án rotation được nhà cung cấp/AS contract hỗ trợ; tránh khoảng trống auth bằng cách disable caller authentication.

### Nếu credential bị compromise

- Kích hoạt Security Incident; xác định exposure window và access logs.
- Thu hồi/disable credential bị lộ theo approval và thay bằng credential mới.
- Kiểm mọi request introspection bất thường theo client identity/IP/issuer/tenant.
- Kiểm attacker có đọc metadata token/subject/scope từ introspection hay không.
- Xem xét revoke token liên quan nếu token store/grant bị ảnh hưởng; **đừng revoke toàn bộ user tokens theo phản xạ** nếu chưa xác định blast radius.
- Kiểm tra RS config/CI logs/secret manager audit để tìm nguồn lộ.
- Bảo toàn evidence và thực hiện notification theo owner.

### Xác minh sau rotation

1. Synthetic active/inactive từ từng RS identity.
2. Old credential/cert bị từ chối như dự kiến.
3. New credential có least privilege đúng; không dùng client rộng hơn.
4. Pool/TLS sessions cũ được drain khi cần.
5. Không còn pod/worker sử dụng credential version cũ.
6. Không có AS HTTP 401 spike sau rollout.

## 19. Playbook J — Access token hoặc refresh token bị lộ

Đây là **security incident**, không phải chỉ là vấn đề hiệu năng.

| Loại | Rủi ro | Hướng containment |
|---|---|---|
| **Opaque access token** | Kẻ giữ token có thể gọi API trong scope/audience/expiry và sender-binding constraints. | Revoke token/grant theo khả năng AS; xác định RS/cache propagation. |
| **Refresh token** | Có thể xin access token mới và kéo dài quyền; rotation/reuse detection có thể giúp phát hiện. | Revoke refresh-token family/grant/session theo policy; kiểm reuse. |
| **RS introspection credential** | Kẻ giữ credential có thể introspect tokens trong phạm vi RS permission. | Disable/rotate RS identity; kiểm metadata disclosure và AS audit. |
| **AS signing/encryption/private key** | Có thể ảnh hưởng rộng tùy key purpose/protocol. | Kích hoạt key-compromise plan; rotate/revoke trust theo chuyên gia PKI/IAM. |

### Quy trình ứng phó

1. **Declare security incident**, chỉ định IC/SecOps/IAM.
2. Ghi loại token/credential, issuer, client, tenant, scope, audience, thời gian và nơi bị lộ.
3. **Không paste token vào incident channel**; dùng event ID/audit correlation đã redacted.
4. Revoke đúng token/grant/family/client credential theo AS capability và approved authority.
5. Xác nhận revoke commit và **revoke-to-deny tại AS, cache, RS và Gateway**.
6. Nếu refresh token bị lộ, kiểm rotation/reuse events và revoke family/session phù hợp.
7. Kiểm API access logs theo subject/client/tenant/audience/time window, theo data-access policy.
8. Xác định data/actions đã bị truy cập; preserve evidence.
9. Rotate credential/keys nếu chúng cũng bị ảnh hưởng; cập nhật trust stores/pools theo plan.
10. Thực hiện thông báo, legal/privacy/regulatory obligations qua owner.

Nếu token ràng buộc DPoP hoặc mTLS, proof có thể giảm khả năng sử dụng token bị lấy cắp từ một thiết bị khác; **không được coi là thay thế revoke**. Xác minh proof validation và certificate/key compromise riêng. Nếu private key bị lộ cùng token, sender constraint không còn đủ bảo vệ.

### Điều kiện đóng

- Token/grant/credential bị ảnh hưởng đã được revoke/rotate.
- Tất cả RS clusters từ chối token trong SLA.
- Không còn cache positive entry vượt freshness.
- Log/audit/evidence được lưu theo retention và access controls.
- Root cause/exposure path và remediation owner đã xác định.

## 20. Playbook K — Cross-issuer hoặc cross-tenant acceptance

### Triệu chứng

- Token của issuer/tenant A được API thuộc B chấp nhận.
- RS chọn introspection endpoint theo untrusted header/request.
- Cache key bỏ issuer/tenant/audience/RS identity.
- AS introspection caller của tenant A nhận metadata token tenant B.
- Một AS failover endpoint khác issuer trả `active:true` cho cùng opaque string.

Mặc định đánh giá **SEV-1 Security Incident** cho đến khi chứng minh được không có unauthorized access.

### Hành động containment

1. Dừng route/feature có thể chọn AS không tin cậy; không tắt toàn bộ AS nếu có thể cô lập chính xác.
2. Cô lập tenant/issuer/RS client bị ảnh hưởng theo incident commander.
3. Chặn cross-host egress và bảo toàn AS request/audit evidence.
4. Xác minh issuer/tenant/audience mapping từ trusted registry.
5. Kiểm cache namespace, single-flight key, token store tenant predicates và client registration.
6. Kiểm logs/audit xem raw token có được gửi tới wrong AS không; không copy token ra ngoài hệ thống.
7. Revoke token/credential bị ảnh hưởng khi có bằng chứng phù hợp.
8. Patch route/cache isolation; triển khai negative tests trước khi mở lại traffic.
9. Kiểm lại các requests trước đó có thể đã truy cập dữ liệu sai tenant.

### Test bắt buộc trước khi khôi phục

- Token A chỉ đi tới AS A; **0 calls** tới AS B không liên quan.
- AS A `active:true` không thể cấp quyền cho RS B nếu audience/tenant không khớp.
- Cache entry của A không được đọc trong namespace B.
- RS credential A không introspect vượt permission tại AS B.
- Gateway headers do Client tự khai không thay đổi issuer/tenant context.

**Không dùng thử token thật qua nhiều AS để xác định endpoint đúng.** Chỉ dùng synthetic tokens và route registry đã được duyệt.

## 21. Playbook L — Token issuance/refresh lỗi nhưng introspection vẫn khỏe

### Triệu chứng

- Client nhận token endpoint 400/401/429/5xx.
- Refresh grant trả `invalid_grant` hoặc rotation conflict.
- Existing access tokens vẫn introspect active; API đã cấp token trước đó tiếp tục chạy.
- AS introspection health check pass nhưng user login/refresh fail.

### Triage và hành động

1. Tách token endpoint khỏi introspection/revocation endpoint trong dashboard.
2. Kiểm grant type/client registration/redirect URI/PKCE/client authentication theo OAuth flow.
3. Kiểm user authentication/consent/identity provider dependencies nếu flow cần.
4. Kiểm refresh-token rotation/reuse detection và concurrent refresh requests.
5. Kiểm DB write/transaction/lock và client secret/certificate rotation.
6. Xác định lỗi theo client/tenant/flow; không suy từ một endpoint sang tất cả.
7. Nếu `invalid_grant`, kiểm refresh token expired/revoked/rotated/reused; không retry vô hạn với cùng token.
8. Nếu AS capacity/database write path chậm, xử lý queue/pool/DB theo owner.
9. Kiểm Client single-flight/atomic refresh rotation để tránh nhiều requests cùng dùng một refresh token cũ.

**Không yêu cầu RS tự refresh token thay Client.** RS introspection chỉ xác minh token được gửi; OAuth Client/BFF quản lý refresh grant theo flow.

## 22. Playbook M — AS deploy/maintenance gây lỗi

### Trước maintenance

- Xác nhận change window, owner, impact scope và rollback.
- Kiểm tương thích schema/database migration giữa old/new AS versions.
- Kiểm rolling deployment capacity; healthy replicas còn lại phải đáp ứng peak introspection.
- Kiểm connection draining, readiness/liveness, LB deregistration và keep-alive idle policy.
- Kiểm secrets/certificates, issuer metadata và endpoint URLs.
- Đánh giá cache invalidation và token-state consistency.
- Chuẩn bị synthetic active/inactive/revocation tests.

### Trong rollout

1. Roll một phần theo canary/region.
2. Quan sát introspection p95/p99, 4xx/5xx, DB latency, connection pool, AS 429.
3. Kiểm old/new version cùng đọc/ghi token state tương thích.
4. Kiểm revocation event/schema/cache behavior qua rollout.
5. Dừng rollout nếu active/inactive semantics hoặc revocation propagation sai.
6. Không scale down old replicas trước khi in-flight requests/connection draining hoàn tất.

### Sau rollout

- Synthetic token issue→introspect active→revoke→introspect inactive.
- Kiểm tất cả issuer/tenant và RS caller identities.
- Kiểm old connection pools reconnect an toàn; không theo redirect sang host lạ.
- Kiểm logs/metrics mới không lộ PII/credentials.
- Ghi version, config hash và kết quả trong change record.

## 23. Playbook N — Disaster recovery và regional failover

### Trước khi failover

**Không promote database replica hoặc chuyển traffic chỉ vì health endpoint xanh.** Xác định:

- RPO/RTO được phê duyệt.
- Replication lag tại thời điểm sự cố.
- Token issuance/revocation writes nào có thể mất.
- AS signing/encryption keys hoặc client credentials có sẵn ở region DR không.
- Issuer identifier, discovery/metadata, introspection URL và DNS TTL có giữ đúng không.
- Cache state và revocation events có được replay/invalidate không.
- RS truststores/client certificates có tin endpoint DR không.

### Checklist failover

1. Incident commander/DB owner phê duyệt failover.
2. Fence old primary/region để tránh split-brain writes.
3. Xác minh replica được promote có data consistency/RPO đã chấp nhận.
4. Khởi động AS theo thứ tự dependency và readiness.
5. Kiểm keys/certificates/client registrations/issuer config tại DR.
6. Chuyển traffic bằng trusted routing/DNS/LB change.
7. Chạy synthetic active/inactive/revocation từ các RS regions.
8. Xác minh revoked token không bị active lại do replica thiếu write.
9. Kiểm rate limits/capacity của region mới và connection pools sau DNS change.
10. Theo dõi revoke-to-deny và token issuance/refresh trong thời gian ổn định.

### Failback

Failback cũng là một change có rủi ro consistency. Đồng bộ data/key/credential state, fence writes đúng cách, test issuer/routing và revocation trước khi chuyển lại. **Không failback chỉ vì region cũ đã healthy** nếu chưa chứng minh token-state convergence.

## 24. Runbook lệnh/kiểm tra tham khảo

Các lệnh sau chỉ minh họa cho môi trường Kubernetes/Linux. Thay namespace/labels bằng giá trị được duyệt. Dùng **read-only commands trước**, và không in environment variables/secrets.

### Kiểm tra pod và events

```bash
kubectl -n "$AS_NAMESPACE" get pods -l app=authorization-server
kubectl -n "$AS_NAMESPACE" get events --sort-by=.lastTimestamp
kubectl -n "$AS_NAMESPACE" describe deployment authorization-server
```

### Kiểm tra health endpoint không cần credential

```bash
curl --fail --silent --show-error \
  --connect-timeout 2 --max-time 5 \
  "https://$AS_HEALTH_HOST/health/ready"
```

Endpoint health phải được thiết kế để không tiết lộ config/secret. Không dùng URL public không thuộc trusted inventory.

### Kiểm tra logs có lọc

```bash
kubectl -n "$AS_NAMESPACE" logs deployment/authorization-server \
  --since=10m --all-pods=true
```

Lệnh trên có thể trả log nhạy cảm nếu ứng dụng log sai. Chỉ chạy qua công cụ có redaction/access control; không copy raw output chứa token/secret vào ticket.

### Kiểm tra metric endpoint nội bộ

```bash
curl --fail --silent --show-error \
  --connect-timeout 2 --max-time 5 \
  "https://$AS_METRICS_HOST/actuator/prometheus"
```

Chỉ thực hiện từ network được phép; metric endpoint không nên public. Không dùng command-line flags chứa secret.

### Introspection synthetic

Dùng **approved synthetic checker** đã cấu hình RS test credential và token fixture trong secret manager. Checker cần gửi form POST đúng endpoint/issuer, xác thực RS caller đúng phương thức (Basic/mTLS), ghi status/outcome/latency và request ID đã redacted, không in token/Basic header/form body/full principal, hỗ trợ token active/inactive riêng biệt.

**Không đưa token thật vào shell command**, không chạy `curl -u client:secret ... token=...` trong terminal history và không dùng một endpoint do người dùng cung cấp.

## 25. Quy tắc thay đổi production trong incident

Mỗi thay đổi cần có một record ngắn:

| Field | Nội dung |
|---|---|
| Incident/change ID | Mã incident/change. |
| Owner/approver | Người thực hiện và người duyệt. |
| Target | AS/issuer/tenant/RS client/region cụ thể. |
| Current state | Metrics/log evidence đã redacted. |
| Proposed action | Một thay đổi rõ ràng. |
| Expected result | Metric/behavior dự kiến. |
| Risk/blast radius | Ai/endpoint nào có thể bị ảnh hưởng. |
| Rollback | Điều kiện và thao tác quay lại. |
| Validation | Synthetic active/inactive, revoke, caller auth, SLO. |

### Những hành động phải có approval phù hợp

- Disable/enable AS client hoặc introspection permissions.
- Rotate/revoke client secrets, mTLS certs, signing/encryption keys.
- Change issuer/introspection endpoint, DNS, ingress/LB.
- Promote database replica/restore backup.
- Flush token/positive/negative caches diện rộng.
- Thay rate limits, retry policy, cache TTL hoặc failover region.
- Revoke token/grant/session diện rộng.

Không biến runbook thành quyền tự động chạy lệnh destructive; **owner và approval phụ thuộc incident/change policy của tổ chức**.



## 26. Playbook O — Revocation endpoint lỗi hoặc revoke không có hiệu lực

### Phân biệt ba bước

```text
1. Revocation request is authenticated and authorized.
2. AS commits token/grant revocation in its source of truth.
3. Introspection/RS/cache paths observe the revoked state.
```

Một HTTP response thành công từ revocation endpoint chỉ chứng minh endpoint đã xử lý theo contract; **không tự chứng minh mọi RS đã từ chối token**.

Theo RFC 7009, revocation endpoint thường trả HTTP 200 cho request hợp lệ kể cả khi token gửi lên không còn tồn tại/không hợp lệ, nhằm tránh tiết lộ trạng thái token cho caller. Vì vậy, **không dùng HTTP 200 đơn lẻ để kết luận token đã được tìm thấy hoặc mọi cache đã được invalidated**; kiểm audit/commit theo AS implementation và xác minh bằng introspection synthetic trong test realm.

### Triệu chứng

- Caller nhận 400/401/403/429/5xx từ `/revoke`.
- Revocation endpoint trả success nhưng introspection vẫn active.
- Một số AS replicas/RS clusters còn nhận token active.
- Refresh token vẫn cấp access token mới sau khi session/grant được kỳ vọng revoke.

### Triage

1. Xác minh caller authentication/authorization và token hint theo RFC 7009/AS contract.
2. Kiểm AS audit: request received, caller, grant/token reference và commit outcome.
3. Kiểm token store transaction và source of truth.
4. Kiểm refresh-token family/grant/session semantics; revoking one token có thể khác revoking grant/family.
5. Kiểm event/invalidation pipeline, AS cache, replica lag và RS cache.
6. Chạy synthetic introspection tới từng AS region/replica path và RS probe; không gửi token production vào chat hoặc shell.

### Hành động

- Nếu caller auth lỗi: xử lý RS/Client credential riêng, không nới quyền revoke.
- Nếu DB commit fail: phối hợp DB/IAM; không báo revoke hoàn tất khi chưa commit.
- Nếu invalidation event mất: replay/invalidate theo mechanism có audit và scope chính xác.
- Nếu RS cache vượt SLA: kích hoạt cache remediation và đánh giá security incident.
- Nếu refresh token family bị compromise: revoke family/session theo policy, kiểm reuse detection và access tokens được cấp từ family.

### Điều kiện đóng

- Revoke commit có audit record.
- Introspection trả inactive theo contract.
- Tất cả RS clusters/cache paths từ chối trong SLA.
- Refresh grant không còn cấp token ngoài policy.
- Không có token bị hồi sinh sau failover/restore.

## 27. Playbook P — Client registration, scope hoặc audience bị cấu hình sai

### Triệu chứng và triage

- AS cấp token nhưng RS từ chối do thiếu scope/audience.
- Client nhận scope ngoài policy hoặc token được cấp cho resource không mong muốn.
- Introspection metadata thay đổi sau registration/policy deployment.
- Một RS introspection caller nhìn thấy nhiều claims hơn mức cần thiết.

Xác định client registration và policy version từ audit/change history; kiểm grant type, allowed scopes, resource indicators/audience, tenant mapping và consent; kiểm RS caller permissions độc lập với OAuth Client permissions; so sánh policy/config giữa replicas/regions.

### Hành động

- Sửa client/resource policy theo least privilege và change approval.
- Nếu scope/audience đã cấp sai, đánh giá token/grant đã phát trong exposure window.
- Revoke tokens/grants liên quan theo risk và khả năng AS.
- Kiểm RS vẫn validate audience/scope/tenant tại local authorization.
- Chạy negative tests: scope không được phép không thể xin; audience A không dùng tại API B.

**Không chữa lỗi scope bằng cách cấp scope rộng hơn cho mọi Client.** Đó là mở rộng quyền, không phải khôi phục đúng cấu hình.

## 28. Playbook Q — AS administrative access hoặc audit integrity bất thường

### Dấu hiệu

- Client registration, redirect URI, allowed scope hoặc introspection permission thay đổi không rõ owner.
- Admin login lạ, role elevation, API key/certificate mới.
- Audit gaps, timestamp discontinuity hoặc logs bị xóa.
- Nhiều token được cấp/revoke ngoài pattern.

### Hành động

1. Kích hoạt Security Incident và preserve audit/database/admin logs theo evidence policy.
2. Xác định admin identity, source network/device/session và change event.
3. Cô lập admin session/credential bị nghi ngờ theo approval.
4. Kiểm thay đổi client, redirect URI, grant, scopes, tenant mapping, RS permissions và keys.
5. Rollback unauthorized configuration bằng change có audit; không xóa evidence.
6. Xác định token/grants đã cấp từ config bị thay đổi; revoke theo blast radius.
7. Kiểm introspection access logs để xác định metadata disclosure.
8. Thực hiện forensic/notification theo SecOps/legal/privacy owner.

**Không dùng thao tác “reset all clients” hoặc xóa audit table để làm hệ thống sạch lại.** Giữ bằng chứng và khoanh vùng.

## 29. Quản lý key, certificate và client authentication

| Material | Dùng ở đâu | Rotation cần lưu ý |
|---|---|---|
| **RS client secret** | RS xác thực với AS bằng Basic hoặc method tương ứng. | Update RS secret source, verify new credential, retire old. |
| **RS mTLS client certificate/private key** | TLS client authentication RS→AS. | Register cert mới, replace TLS context, drain old pooled connections. |
| **AS TLS server certificate/private key** | RS xác minh AS endpoint. | Roll trust/cert theo hostname/CA, tránh outage trong propagation. |
| **AS signing key** | Chỉ liên quan nếu AS ký artifact/token/protocol object trong deployment. | Key rollover/verification overlap theo protocol, không mặc định opaque token tự ký. |
| **AS encryption/KMS key** | Encrypt token store/client secrets hoặc data at rest theo implementation. | Rotation phải giữ khả năng decrypt dữ liệu hiện có và backup. |
| **private_key_jwt key** | Client/RS authentication nếu AS hỗ trợ profile này. | Update JWKS/client registration và overlap theo contract. |

### Nguyên tắc

- Mỗi key có owner, purpose, scope, expiry, version, storage và audit.
- Không dùng cùng private key cho nhiều trust domains nếu không có lý do được duyệt.
- Kiểm certificate chain/hostname/EKU, thời gian hệ thống và revocation policy.
- Rotation cần có canary, overlap bounded và kiểm old credential bị retire.
- Không lưu private key trong source control, Docker image, runbook hoặc log.
- Backup/DR phải bảo vệ key material theo KMS/HSM policy; không restore key tùy tiện.

## 30. Quản lý token lifetime, refresh và session revocation

AS operation team cần phân biệt:

- **Access token expiry:** thời điểm token hết hạn theo `exp`/AS state.
- **Access token revocation:** AS đánh dấu token inactive trước expiry.
- **Refresh token rotation:** refresh token cũ được thay bằng token mới theo grant policy.
- **Grant/session revocation:** có thể ảnh hưởng nhiều access/refresh tokens liên quan.
- **Client disable:** ngăn một client tiếp tục sử dụng grant/token theo implementation; không mặc định mọi access token lập tức inactive nếu AS không kiểm client state trên introspection path.
- **User/tenant disable:** cần policy rõ để introspection/authorization phản ánh thay đổi.

### Khi cần revoke rộng

1. Xác định user, client, tenant, grant, scope, audience và thời gian exposure.
2. Chọn token-level, grant/family-level, client-level hay tenant-level action đúng policy.
3. Ước lượng blast radius và tải revocation/invalidation.
4. Thực hiện qua approved admin/API flow có audit.
5. Kiểm introspection và RS cache propagation.
6. Kiểm Client không refresh lại token từ grant/session đã bị revoke.
7. Xác minh không ảnh hưởng nhầm tenant/client không liên quan.

**Không chạy mass revoke chỉ để giảm AS database load hoặc xử lý một 401 spike.** Đây là thay đổi lớn với người dùng và cần security/business approval.

## 31. Khôi phục sau sự cố: acceptance criteria

Không đóng incident chỉ vì endpoint health trả 200. Cần chứng minh cả **availability** và **security correctness**:

| Kiểm tra | Kết quả bắt buộc |
|---|---|
| AS liveness/readiness | Healthy trên replicas/regions dự kiến. |
| Token endpoint | Synthetic authorized flow hoạt động theo policy. |
| Introspection active | Synthetic token active trả Boolean `true` và metadata đúng. |
| Introspection inactive | Synthetic revoked/unknown trả Boolean `false` theo contract. |
| RS caller authentication | Đúng Basic/mTLS/private-key identity và least privilege. |
| Revocation endpoint | Synthetic revoke được commit và audit. |
| Revoke-to-deny | Mọi RS/cache paths từ chối trong freshness SLA. |
| Token store | Primary/replica consistency, locks/pool/lag bình thường. |
| Cache | TTL/no-store/invalidation đúng; không stale positive vượt policy. |
| Multi-tenant | Không cross-issuer/cross-tenant; đúng audience và RS permissions. |
| Resilience | Timeout/503/429 không tạo principal giả; fail closed. |
| Capacity | p95/p99, QPS, pool, queue, CPU/DB dưới SLO. |
| Privacy/audit | Không lộ token/secret; logs/audit đầy đủ và có access controls. |

### Canary trước khi mở toàn bộ traffic

1. Chọn một RS synthetic identity và tenant test.
2. Gửi active/inactive probes qua region/route vừa khôi phục.
3. Kiểm AS QPS, DB query latency và replica lag.
4. Mở một phần traffic; theo dõi error ratio/p95/p99.
5. Kiểm revoke-to-deny và negative cases.
6. Mở rộng dần theo approval; giữ rollback path.

## 32. Incident communication và timeline template

```text
Incident ID:
Severity:
Start time (UTC):
Affected issuer / region / RS aliases:
Affected operations: token / introspection / revocation
Observed AS outcomes: 401 / 403 / 429 / 5xx / timeout
User/API impact:
Security impact assessment:
Current mitigation:
Actions in progress + owners:
Next update time:
Data/credential exposure: yes / no / under investigation
```

### Timeline entry

```text
2026-12-05T03:20:00Z
  Signal: introspection p99 above SLO in region eu-main
  Evidence: trace group, dashboard link, redacted request IDs

2026-12-05T03:27:00Z
  Finding: token-store replica lag increased
  Decision: route consistent introspection reads per approved DB plan
  Owner: IAM + DB on-call

2026-12-05T03:40:00Z
  Validation: active/inactive synthetic pass; revoke-to-deny within SLA
```

Ví dụ timeline là dữ liệu giả. Ghi link tới evidence có ACL/retention, không đính kèm token hoặc raw HTTP body.

## 33. Sau incident: postmortem và corrective actions

Postmortem blameless cần trả lời:

1. Điều gì xảy ra? Timeline và blast radius.
2. Vì sao alert phát hiện sớm/muộn? SLO/error budget có đúng không?
3. Vì sao token issuance/introspection/revocation bị ảnh hưởng riêng hay cùng lúc?
4. AS caller credential, token store, replica, cache hoặc network có lỗi gì?
5. Có retry amplification, pool exhaustion, cache stampede hoặc noisy-neighbor không?
6. Có fail-open, stale positive, cross-tenant acceptance hoặc credential leakage không?
7. Revocation propagation thực tế có đúng SLA không?
8. Runbook/dashboard/synthetic checks nào thiếu hoặc gây hiểu nhầm?
9. Những thay đổi nào cần owner, due date và test/monitoring chứng minh hoàn tất?

### Action item nên đo được

| Không đủ cụ thể | Action có thể xác minh |
|---|---|
| “Improve monitoring.” | Thêm histogram introspection p95/p99 theo AS alias và alert 429/503/timeout. |
| “Fix caching.” | Thêm test no-store, exp cap, revoke-to-deny và cache namespace isolation. |
| “Make AS faster.” | Profile token-state query, đặt index change có benchmark và rollback. |
| “Rotate secrets better.” | Automated expiry alert + canary rotation + old-credential rejection test. |
| “Improve failover.” | DR exercise chứng minh no split-brain và revoked token không active lại. |
## 34. Ma trận sự cố và hành động nhanh

Ma trận này giúp on-call chọn playbook; **không thay thế điều tra evidence**. HTTP status cần được đối chiếu với AS outcome, issuer, RS identity và dependency health.

| ID | Alert / symptom | Khả năng nguyên nhân | Playbook | Điều kiện an toàn |
|---|---|---|---|---|
| **O01** | Introspection timeout toàn vùng. | AS, DB, network hoặc pool saturation. | 10, 11, 15. | Fail closed; không tạo principal. |
| **O02** | Token endpoint lỗi nhưng introspection khỏe. | Grant/client/IdP/DB write path. | 21. | Không thay đổi RS validation. |
| **O03** | Revocation endpoint lỗi. | Caller auth, DB commit hoặc endpoint outage. | 26. | Không báo revoke hoàn tất khi chưa commit. |
| **O04** | AS trả 401 invalid_client. | RS Basic secret/mTLS identity sai. | 12, 18. | Không coi user token expired. |
| **O05** | AS trả 403. | RS thiếu introspection permission. | 13. | Không cấp quyền rộng hơn tùy tiện. |
| **O06** | AS trả 429. | Quota, burst, retry amplification. | 14. | Bounded retry; tôn trọng Retry-After. |
| **O07** | AS trả 503/504. | AS/dependency unavailable. | 10, 11. | Fail closed, không negative-cache giả. |
| **O08** | Active false tăng đột ngột. | Token expiry/revoke, wrong issuer, token guessing. | 7, 9, 20. | Không retry active:false. |
| **O09** | Introspection p99 tăng. | DB/replica, pool, cache miss, AS saturation. | 11, 15, 16. | Không kéo TTL vượt revoke SLA. |
| **O10** | Replica lag tăng. | DB replication/backpressure. | 15, 23. | Không đọc stale state nếu vi phạm SLA. |
| **O11** | Revoked token vẫn active. | Cache/invalidation/replica issue. | 16, 26. | SEV-1 nếu vượt security SLA. |
| **O12** | Valid token bị inactive sau issuance. | Replica lag, negative cache, wrong AS. | 16, 20. | Không đổi inactive thành active mặc định. |
| **O13** | TLS handshake failures. | Cert expiry/CA/SAN/truststore. | 17. | Không disable TLS validation. |
| **O14** | mTLS RS identity bị từ chối. | Cert/registration/EKU mismatch. | 17, 18. | Không dùng cert của RS khác. |
| **O15** | Basic credential rotation gây 401. | Partial rollout/old secret. | 18. | Không paste secret vào logs. |
| **O16** | Refresh grant invalid_grant tăng. | Rotation/reuse/expiry/revoke. | 21, 30. | Không retry refresh cũ vô hạn. |
| **O17** | Client registration thay đổi bất thường. | Admin compromise/misconfiguration. | 27, 28. | Preserve audit; không xóa evidence. |
| **O18** | Token scope quá rộng. | Client policy/config error. | 27. | Revoke affected grants theo risk. |
| **O19** | Token audience sai. | Resource indicator/client mapping. | 27. | RS vẫn kiểm exact audience. |
| **O20** | Token A được chấp nhận ở tenant B. | Routing/cache/authorization isolation bug. | 20. | SEV-1; cô lập affected path. |
| **O21** | AS region failover. | Regional outage/DR exercise. | 23. | Kiểm RPO, issuer, revoke consistency. |
| **O22** | AS deploy gây 5xx. | Schema/config/connection draining. | 22. | Dừng rollout nếu security semantics đổi. |
| **O23** | AS admin audit gap. | Logging/storage/admin compromise. | 28, 33. | Preserve evidence. |
| **O24** | Access token bị lộ. | Logs/browser/client storage. | 19. | Revoke và xác minh mọi RS. |
| **O25** | Refresh token bị lộ/reuse. | Client compromise/rotation race. | 19, 21. | Revoke family/session theo policy. |
| **O26** | RS introspection secret bị lộ. | CI/log/config leak. | 18, 19. | Rotate RS identity, inspect introspection audit. |
| **O27** | AS key/private key bị lộ. | KMS/HSM/PKI compromise. | 19, 29. | Security/PKI incident. |
| **O28** | Cache outage. | Redis/AS cache failure. | 16. | No stale-positive bypass. |
| **O29** | Token lookup DB pool full. | Query latency/connection leak. | 15. | Bounded backpressure. |
| **O30** | AS cache stampede. | Cold start/TTL synchronization. | 11, 16. | Single-flight/admission within policy. |
| **O31** | Cross-issuer egress. | Untrusted issuer routing/fallback. | 20. | Block host; inspect token exposure. |
| **O32** | Revocation request 200 nhưng RS chưa deny. | Cache/replica propagation. | 16, 26. | Đo revoke-to-deny, không suy từ HTTP 200. |
| **O33** | Invalid-token flood. | Credential stuffing/token guessing. | 14, 16. | Rate limit; no retry inactive. |
| **O34** | AS worker/thread pool cạn. | Slow dependency/queueing. | 10, 11. | Bulkhead/backpressure, không fail open. |
| **O35** | AS DB restore/failover. | DR/data loss. | 15, 23. | Kiểm revoked tokens không resurrect. |
| **O36** | Introspection response thiếu active. | AS schema/version regression. | 7, 10. | Protocol error, fail closed. |
| **O37** | Metadata trả thừa PII. | Claim release/RS permission regression. | 28, 33. | Minimize response, preserve audit. |
| **O38** | AS 302 redirect. | Proxy/endpoint misconfiguration. | 10, 20. | Không forward token sang host lạ. |
| **O39** | RS API trả 401 trong khi AS outage. | Error mapping sai. | 7, 10, 11. | Tách dependency error khỏi inactive. |
| **O40** | AS khỏe nhưng một RS lỗi. | RS config/credential/network/cache. | 12, 13, 17. | Scope incident đúng RS/tenant. |

## 35. Quick decision tree cho on-call

```mermaid
flowchart TD
    A["Protected APIs fail or slow"] --> B{"AS introspection request observed?"}
    B -->|"No"| C["Check RS filter, cache, URI and routing"]
    B -->|"Yes"| D{"AS HTTP result"}
    D -->|"200 active=false"| E["Token inactive; no retry; check issuer/token mix"]
    D -->|"200 active=true"| F["Check aud/scope/exp/tenant/local policy"]
    D -->|"401 invalid_client"| G["RS caller Basic/mTLS credential"]
    D -->|"403"| H["RS introspection permission / client registration"]
    D -->|"429"| I["Quota, burst, retry amplification"]
    D -->|"5xx/timeout"| J["AS app, network, DB, cache, capacity"]
    J --> K{"Replica/cache consistency issue?"}
    K -->|"Yes"| L["Revoke freshness incident; fail closed"]
    K -->|"No"| M["Capacity/availability recovery"]
    E --> N["Verify no cross-issuer or stale cache"]
    F --> O["Validate authorization policy"]
```

### Cách dùng

- Bắt đầu từ một request/trace đã redacted.
- Xác định request có tới AS không; nếu không, kiểm RS cache/routing/filter trước.
- Nếu có, phân loại theo **AS HTTP response và body contract**.
- Không dùng RS HTTP status đơn lẻ để kết luận token expired.
- Nếu phát hiện fail-open/cross-tenant/credential leakage, chuyển ngay Security Incident.

## 36. Checklist mở incident và đóng incident

### Mở incident

- [ ] Incident Commander và severity đã được xác định.
- [ ] Issuer/region/tenant/RS aliases bị ảnh hưởng đã khoanh vùng.
- [ ] Token endpoint, introspection và revocation được kiểm riêng.
- [ ] AS outcomes được phân loại: active/inactive/invalid_client/403/429/5xx/timeout/protocol.
- [ ] Evidence links có ACL, redaction và timestamps UTC.
- [ ] Database/cache/network/IAM owners đã được gọi nếu cần.
- [ ] Có đánh giá sơ bộ về token/secret exposure và cross-tenant risk.

### Đóng incident

- [ ] AS replicas/readiness ổn định.
- [ ] Synthetic active và inactive đều pass.
- [ ] RS caller authentication và permission đúng.
- [ ] Token store/replica consistency được xác minh.
- [ ] Revocation propagation đáp ứng freshness SLA.
- [ ] Không còn stale positive cache vượt policy.
- [ ] Không còn retry storm/429/503/pool saturation.
- [ ] Issuer/tenant/audience isolation được kiểm.
- [ ] Không có fail-open hoặc raw token/secret leakage chưa xử lý.
- [ ] Security/business stakeholders đã nhận update theo policy.
- [ ] Postmortem/action owners và due dates được ghi.

## 37. Anti-pattern vận hành cần tránh

| Anti-pattern | Rủi ro | Thay thế |
|---|---|---|
| AS outage → RS fail open. | Chấp nhận token chưa xác minh. | Fail closed; chỉ fresh verified cache nếu được duyệt. |
| AS 401 → báo user access token expired. | Client refresh storm, che RS credential failure. | Phân loại invalid_client riêng. |
| Retry AS active:false. | Tăng tải và token fishing. | Terminal decision, từ chối token. |
| Cache timeout/503 thành inactive. | False denial kéo dài. | Dependency error riêng, không negative-cache. |
| Cache positive vô hạn. | Revoked/expired token tiếp tục được dùng. | TTL/revoke SLA/exp bound. |
| Thử nhiều AS khi token không active. | Cross-issuer token leakage. | Trusted issuer routing. |
| Dùng một RS credential quyền rộng cho mọi API. | Blast radius lớn, metadata disclosure. | Least privilege per RS/tenant. |
| Tắt TLS verification để chữa handshake. | MITM và token/secret theft. | Sửa certificate/trust chain. |
| Rotate secret không có rollout plan. | Partial outage và khó rollback. | Bounded overlap/canary/old credential retirement. |
| Revoke toàn bộ tokens vì một alert 401. | Outage diện rộng, user impact. | Xác định token/grant/client blast radius. |
| Promote DB replica không kiểm lag. | Revoked token có thể resurrect. | RPO/fencing/consistency verification. |
| Flush toàn bộ cache không đo capacity. | Cache stampede/AS overload. | Scoped invalidation và capacity plan. |
| Log raw token để debug. | Credential disclosure. | Request ID/audit correlation đã redacted. |
| Đóng incident khi health endpoint trả 200. | Revocation hoặc RS caller auth vẫn lỗi. | Acceptance criteria đầy đủ. |
| Chỉ test happy path active=true. | Bỏ sót inactive, 401, 429, outage và cross-tenant. | Synthetic active/inactive + failure tests. |

## 38. Checklist vận hành định kỳ

### Hàng ngày / mỗi ca trực

- Kiểm AS readiness, introspection latency/error ratio và token endpoint availability.
- Kiểm database pool/replica lag, cache hit/miss và invalidation health.
- Kiểm 401 invalid_client, 403, 429, 5xx và timeout theo RS alias.
- Kiểm certificate/secret expiry alerts.
- Xác nhận synthetic active/inactive và revocation check gần nhất.
- Kiểm audit pipeline và log redaction.

### Hàng tuần

- Review top RS callers/tenants theo QPS, 429 và introspection p99.
- Review unique-token churn, retry attempts/logical call và cache freshness.
- Kiểm service inventory, on-call contacts, endpoint/issuer registry.
- Review admin/client registration changes và unusual token issuance/revocation.
- Kiểm backup/replication health, disk capacity và database slow queries.

### Hàng tháng / trước release lớn

- Diễn tập revoke-to-deny trên tất cả regions/RS classes.
- Diễn tập RS secret/mTLS certificate rotation.
- Kiểm restore/DR plan và no-resurrection of revoked tokens.
- Load test introspection endpoint, pool, token store và rate limits.
- Review client permissions, scopes, audiences và least privilege.
- Review retention/access control của audit/logs/traces.
- Kiểm runbook links, synthetic checker credentials và rollback contacts.

## 39. Câu hỏi ôn tập

**1. Vì sao AS HTTP 401 tại introspection không mặc nhiên có nghĩa access token của user hết hạn?**  
Vì AS có thể đang từ chối **RS caller authentication** (invalid_client), chẳng hạn Basic secret sai hoặc mTLS identity không được tin. Đây là lỗi RS→AS, không phải token decision active:false.

**2. AS HTTP 200 với active:false khác timeout thế nào?**  
active:false là một token decision hợp lệ theo RFC 7662. Timeout nghĩa RS không nhận được quyết định đáng tin; phải fail closed và phân loại dependency error.

**3. Khi revocation endpoint trả thành công, điều gì còn phải xác minh?**  
Revocation đã commit trong source of truth, cache/replicas được cập nhật, và mọi RS/Gateway từ chối token trong revoke freshness SLA.

**4. Có nên retry khi AS trả active:false?**  
Không. Đây là terminal outcome. Retry để tìm một AS khác trả active có thể gây token fishing và cross-issuer disclosure.

**5. Vì sao không dùng replica có latency thấp hơn cho mọi introspection?**  
Replica có thể chưa thấy revocation mới. Read routing phải đáp ứng consistency/freshness SLA; nếu không, dùng consistent read hoặc fail closed theo thiết kế.

**6. AS cache outage thì có thể chấp nhận mọi token để giảm tải database không?**  
Không. Chỉ được dùng positive cache entry đã xác minh và còn fresh theo policy. Nếu không có evidence, không tạo principal.

**7. Vì sao RS client secret khác access token?**  
RS secret xác thực RS với AS để được phép hỏi introspection. Bearer access token là credential của Client dùng gọi API. Không thể hoán đổi hai loại.

**8. Khi mTLS certificate của RS được rotate, vì sao cần drain pooled connections?**  
TLS identity được thiết lập trong handshake. Connection cũ vẫn gắn với certificate cũ; thay file cert không biến kết nối đã mở thành identity mới.

**9. Khi nào cần SEV-1?**  
Khi nghi token/secret/key compromise, fail-open, cross-tenant/issuer acceptance, metadata disclosure hoặc revoked token vẫn được chấp nhận vượt SLA.

**10. Vì sao không flush mọi cache khi một token bị revoke?**  
Flush toàn bộ có thể gây cache stampede, tăng AS/DB load và ảnh hưởng tenants không liên quan. Invalidate đúng token/issuer/tenant namespace theo approved procedure.

**11. AS health endpoint trả 200 có đủ đóng incident không?**  
Không. Cần synthetic active/inactive, RS caller authentication, revocation propagation, database/cache consistency và SLO.

**12. Có nên revoke tất cả tokens khi thấy một RS invalid_client?**  
Không. Đầu tiên sửa RS caller identity; revoke token chỉ khi có bằng chứng token/grant compromise và theo blast radius.

**13. Vì sao phải giữ audit khi nghi admin compromise?**  
Audit là evidence để xác định client/policy/token changes, actor, time window và blast radius. Xóa log làm mất khả năng điều tra.

**14. Regional failover có thể làm revoked token active trở lại không?**  
Có nếu replica/backup thiếu revocation write hoặc cache cũ được phục hồi. Phải kiểm RPO, fencing, consistency và revoke-to-deny sau failover.

**15. Khi nào được dùng stale positive cache trong AS outage?**  
Chỉ khi policy/AS contract cho phép, entry vẫn trong freshness/expiry bound và security owner đã duyệt tradeoff. Mặc định không dùng stale positive; thiếu evidence thì fail closed.

**Ghi nhớ cốt lõi:** Runbook AS cho opaque tokens phải giữ rõ ba loại kết quả: **AS xác nhận token active/inactive**, **AS từ chối Resource Server caller**, và **AS không thể đưa ra quyết định vì dependency/capacity failure**. Vận hành đúng nghĩa là khôi phục endpoint, token store, cache, credentials và routing **mà vẫn bảo toàn issuer/tenant isolation, audience/scope, expiry và revocation freshness**. Mọi sự cố phải được xử lý bằng evidence đã redacted, thay đổi có owner/approval và acceptance tests active/inactive/revoke-to-deny trước khi đóng incident.

## 40. Tài liệu tham khảo chính thức

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — Resource Server Multitenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html)
- [Kubernetes — Probes (Liveness, Readiness and Startup)](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)
- [Kubernetes — Deployments and Rolling Updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [OpenTelemetry — Distributed Tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
