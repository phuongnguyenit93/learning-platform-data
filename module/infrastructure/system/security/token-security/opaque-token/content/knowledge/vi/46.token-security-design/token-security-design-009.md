# Chọn khả năng quan sát cho hệ thống bảo mật opaque access token

Khả năng quan sát (observability) của hệ thống opaque access token phải giúp đội vận hành trả lời được ba câu hỏi: **token được xác minh ở đâu và bằng bằng chứng nào; request bị cho phép/từ chối vì lý do gì; và khi Authorization Server (AS), cache hoặc mạng gặp sự cố, hệ thống có còn giữ đúng ranh giới bảo mật hay không?** Chỉ có dashboard HTTP latency hoặc log 401 là chưa đủ.

Với OAuth 2.0 opaque token, Resource Server (RS) thường gửi token tới endpoint **introspection theo RFC 7662** để nhận trạng thái và metadata. Vì vậy, observability cần nhìn xuyên suốt từ gateway, Bearer filter, introspector, AS caller authentication, cache L1/L2, authorization theo scope/audience/tenant/object cho tới business operation. Đồng thời phải bảo vệ access token, client secret, principal data và proof-of-possession khỏi log, trace và metric.

Bài thuộc chương **Thiết kế token security** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Module tập trung vào opaque access token trong OAuth 2.0, khác biệt với JWT, introspection, quản lý scope/audience/expiry/revocation/cache và khả năng chịu lỗi. Đề bài trực tiếp là **“Chọn khả năng quan sát”**: chọn tín hiệu, metric, log, trace, audit và synthetic probe phù hợp với rủi ro token; thiết kế SLO, dashboard và alert để vận hành an toàn. Không có SPECIAL_NOTE bổ sung.

> **Nguyên tắc:** Thu thập đủ bằng chứng để điều tra và đo SLO, nhưng không thu thập bearer credential. Metric cho xu hướng, trace cho đường đi của request, log cho ngữ cảnh sự kiện, audit cho hành động bảo mật có trách nhiệm, synthetic probe cho hành vi end-to-end.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển threat model opaque token thành các câu hỏi vận hành và tín hiệu cần đo.
2. Chọn đúng vai trò của metrics, logs, traces, audit events và synthetic monitoring.
3. Thiết kế metric contract có tên, type, đơn vị, outcome và label bounded.
4. Theo dõi AS introspection, caller authentication, cache, latency, scope/audience denial và revocation freshness.
5. Phân biệt token invalid với introspection dependency unavailable.
6. Instrument Spring Security opaque-token flow bằng Micrometer và OpenTelemetry.
7. Thiết kế dashboard, PromQL, SLO, alert và escalation.
8. Bảo vệ token, secret, PII và proof material trong telemetry.
9. Xây dựng synthetic probes và test matrix không gây side effect.
10. Chọn mức observability phù hợp với độ nhạy cảm, traffic, SLO và chi phí.

## 2. Vì sao opaque token cần observability riêng?

Một request có Bearer token thường đi qua nhiều lớp:

1. Gateway nhận request và chuyển tiếp tới RS.
2. Spring Security Bearer filter trích xuất token.
3. Opaque token introspector gọi AS hoặc đọc cache.
4. RS kiểm tra active state, audience, expiry và metadata.
5. Authorization layer kiểm scope/authority.
6. Domain kiểm tenant, ownership, transaction và object policy.
7. Business handler thực thi hoặc từ chối hành động.

Mỗi lớp có thể thất bại theo cách khác nhau. Một response 401 có thể do token inactive, token hết hạn, wrong audience, parser error hoặc policy guard; còn AS HTTP 401 có thể là **RS dùng sai client credential** để gọi introspection. Hai lỗi có cùng mã HTTP ở hai hop nhưng ý nghĩa và owner hoàn toàn khác nhau.

Một cache hit có thể làm API nhanh hơn nhưng giảm khả năng thấy AS state mới. Một request bị deny ở scope layer vẫn có thể đã gây side effect nếu ứng dụng gọi service trước khi authorization hoàn tất. Một dashboard chỉ nhìn tổng request 2xx/4xx/5xx không thể phân biệt những trường hợp này.

**Observability của token security phải đo được cả correctness và availability.** Không tối ưu latency bằng cách che giấu stale positive, bỏ audience check hoặc biến dependency error thành token invalid.

## 3. Bắt đầu từ câu hỏi vận hành

Trước khi chọn công cụ, viết ra những câu hỏi mà on-call, security engineer và service owner cần trả lời:

| Câu hỏi | Tín hiệu cần có | Quyết định hỗ trợ |
| --- | --- | --- |
| RS có thật sự introspect token không? | Resolution source: L1/L2/AS; AS attempt counter | Xác minh filter chain và cache |
| AS có đang chậm hoặc lỗi? | AS latency, timeout, HTTP outcome, connection pool | Chuyển traffic, giảm retry, escalation |
| Token bị từ chối vì lý do nào? | Outcome enum: inactive/expired/audience/scope/unknown | Phân biệt lỗi client và policy |
| RS caller credentials có sai không? | AS caller-auth failure riêng | Rotation/registration fix |
| Cache có làm chậm revoke không? | TTL remaining, invalidation lag, last-accepted timestamp | Điều chỉnh freshness policy |
| Một token có dùng chéo resource? | Wrong-audience denials theo RS/resource | Kiểm audience, routing và cache isolation |
| Có quyền quá rộng không? | Scope issuance/denial, unknown/broad scope events | Sửa AS registry và client grants |
| AS unavailable thì RS hành xử thế nào? | Dependency error, circuit state, decision outcome | Xác minh fail-closed |
| Request bị deny có gây side effect không? | Domain event/DB/outbox assertion trong test/audit | Incident containment |
| Có rò token hoặc PII trong telemetry không? | Redaction tests, DLP scan, access audit | Thu hồi, hạn chế log access, xử lý incident |

Không bắt đầu bằng câu hỏi “nên dùng dashboard nào?”. Bắt đầu bằng **quyết định nào sẽ được đưa ra khi có tín hiệu**, rồi mới chọn metric/log/trace cần thiết.

## 4. Phân loại tín hiệu observability

| Tín hiệu | Trả lời điều gì? | Đặc tính | Không nên dùng để |
| --- | --- | --- | --- |
| **Metrics** | Tần suất, tỷ lệ, latency, saturation, SLO | Tổng hợp, cardinality hữu hạn, không giữ từng request | Lưu token, principal hoặc payload |
| **Logs** | Một sự kiện cụ thể xảy ra với ngữ cảnh nào? | Có timestamp, event type, correlation ID, structured fields | Ghi Authorization header hoặc AS body |
| **Traces** | Request đi qua component nào, chậm ở đâu? | Span theo hop, latency và dependency graph | Mang token/claims vào span attributes |
| **Security audit** | Ai/client nào thực hiện hành động bảo mật, theo policy nào? | Có kiểm soát truy cập, integrity và retention | Dùng thay metrics hoặc log debug |
| **Synthetic probes** | Hành vi end-to-end hiện tại có đúng không? | Chủ động tạo request với fixture riêng | Dùng token người dùng hoặc gây mutation |

Một hệ thống tốt không cần mọi sự kiện đều xuất hiện trong cả năm tín hiệu. Chọn tín hiệu theo câu hỏi, độ nhạy cảm và yêu cầu lưu trữ.

### Khi nào dùng tín hiệu nào?

- Cần biết AS p95 tăng: **metric**.
- Cần biết một request cụ thể bị deny vì audience: **trace/log** với reason enum.
- Cần biết client registration nào được cấp scope nhạy cảm theo policy version: **security audit**.
- Cần biết token revoke có được mọi region từ chối trong SLO: **synthetic probe** và metric freshness.
- Cần điều tra một lần HTTP 401 do RS credential sai: **trace/log dependency error** và audit cấu hình rotation nếu có.

## 5. Kiến trúc telemetry đề xuất

```mermaid
flowchart LR
    C["Client"] --> G["Gateway"]
    G --> F["RS Bearer filter"]
    F --> I["OpaqueTokenIntrospector"]
    I --> L1["L1 cache"]
    L1 -- "miss" --> L2["L2 cache"]
    L2 -- "miss" --> A["Authorization Server"]
    L1 -- "hit" --> P["Token policy: active, aud, exp"]
    L2 -- "hit" --> P
    A --> P
    P --> Z["Scope / tenant / object authorization"]
    Z --> B["Business operation"]
    G -. "metrics / logs / trace" .-> O["Telemetry pipeline"]
    F -. "metrics / logs / trace" .-> O
    I -. "metrics / logs / trace" .-> O
    L1 -. "cache metrics" .-> O
    L2 -. "cache metrics" .-> O
    A -. "AS telemetry" .-> O
    Z -. "decision events" .-> O
    B -. "audit events" .-> U["Protected audit store"]
    O --> D["Dashboards / SLO / alerts"]
    U --> R["Restricted audit review"]
```

Sơ đồ thể hiện hai luồng dữ liệu: **request/authentication flow** và **telemetry flow**. Telemetry không được làm thay đổi authorization decision; khi telemetry backend unavailable, hệ thống phải xử lý theo logging policy mà không fail-open token validation. Với security audit bắt buộc, có thể dùng durable outbox/queue riêng và quy định rõ hành vi nếu audit sink không sẵn sàng.

## 6. Instrument tại đúng ranh giới

| Component | Nên đo | Không thu thập |
| --- | --- | --- |
| Gateway | Route template, status, latency, upstream outcome, auth boundary | Raw Authorization header, query chứa token |
| Bearer filter | Token extraction outcome, missing/malformed header | Token value |
| Introspector | Logical resolution, AS attempts, latency, active/inactive/error class | Form body, raw introspection response |
| L1/L2 cache | Hit/miss/expired/invalid/error, TTL, eviction, invalidation lag | Cache key/token fingerprint |
| AS client | DNS/TLS/pool/connect/read timeout, HTTP status class | Basic header, client secret |
| Audience/scope policy | Decision reason enum, resource ID bounded, policy version | Arbitrary scope string/claim dump |
| Domain authorization | Allow/deny reason, operation class, tenant policy outcome | Full object/body/PII |
| Business/audit | Sensitive operation, actor reference theo audit policy, approval state | Access token/proof material |
| Synthetic probe | Fixture ID, region, outcome, duration | Production user token |

Instrument cả **logical token resolution** và **physical AS HTTP attempt**. Một request có thể được resolve từ L1 cache mà không gọi AS; một logical resolution có thể retry AS nhiều lần. Nếu chỉ đếm một trong hai, AS load và user-facing auth latency sẽ bị hiểu sai.

## 7. Thiết kế metric contract

Metric phải có định nghĩa trước khi đưa lên dashboard. Một contract tối thiểu gồm:

- Tên ổn định, prefix thống nhất.
- Type: counter, gauge, timer/histogram.
- Đơn vị: seconds, bytes, requests, entries.
- Điểm increment/record rõ ràng.
- Label có tập giá trị hữu hạn.
- Owner và dashboard/alert sử dụng metric.
- Quy tắc tránh double-count giữa logical resolution và HTTP retry.

### Metric catalog

| Metric | Type | Định nghĩa |
| --- | --- | --- |
| `oauth.introspection.resolutions` | Counter | Một lần RS cần resolve token, bất kể source |
| `oauth.introspection.as.resolutions` | Counter | Một lần gọi remote AS introspector |
| `oauth.introspection.as.http.attempts` | Counter | Mỗi HTTP attempt tới AS, kể cả retry |
| `oauth.introspection.as.duration` | Timer | Thời gian mỗi AS attempt |
| `oauth.introspection.resolution.duration` | Timer | Tổng thời gian resolve token, gồm cache/AS |
| `oauth.introspection.cache.lookups` | Counter | Mỗi lần lookup theo tier và result |
| `oauth.introspection.cache.size` | Gauge | Số entry hiện có nếu cache expose an toàn |
| `oauth.introspection.cache.evictions` | Counter | Entry bị evict |
| `oauth.introspection.cache.invalidation.lag` | Timer/Gauge | Độ trễ event-to-cache invalidation |
| `oauth.token.policy.denied` | Counter | Denial theo reason enum |
| `oauth.scope.issuance.denied` | Counter | AS từ chối scope request |
| `oauth.revocation.commit.to.denial` | Timer/Histogram | Từ revoke commit tới probe đầu tiên bị từ chối |
| `oauth.introspection.dependency.errors` | Counter | Lỗi dependency theo class |
| `oauth.authorization.decisions` | Counter | Allow/deny theo operation/resource |
| `oauth.telemetry.export.errors` | Counter | Lỗi export telemetry |

Tên trên là logical contract. Micrometer/Prometheus có thể chuẩn hóa dấu chấm thành underscore và thêm suffix `_total`, `_seconds` hoặc histogram buckets tùy registry/config.

## 8. Label cardinality: metric không phải database

Mỗi label value mới có thể tạo một time series. Tránh label có thể tăng theo từng request/token/user:

**Không dùng làm metric labels:**

- Raw access token, opaque token handle hoặc `Authorization` header.
- Token hash/HMAC fingerprint; dù không phải token gốc, vẫn tạo cardinality và có thể liên kết request.
- `sub`, username, email, tenant ID hoặc user ID.
- Full URL, path chứa object ID, query string.
- Arbitrary scope string hoặc exception message.
- Trace ID, request ID, correlation ID.
- Client ID tự do nếu registry không giới hạn số lượng.

**Ưu tiên labels bounded:**

| Label | Ví dụ giá trị |
| --- | --- |
| `resource` | `orders`, `billing`, `inventory` |
| `source` | `l1`, `l2`, `as`, `none` |
| `outcome` | `active`, `inactive`, `error`, `invalid` |
| `reason` | `wrong_audience`, `expired`, `missing_scope`, `unknown_scope` |
| `dependency` | `authorization_server`, `redis`, `dns` |
| `error_class` | `timeout`, `tls`, `caller_auth`, `http_5xx`, `parse` |
| `tier` | `l1`, `l2` |
| `route` | Route template như `/api/orders/{id}` |
| `region` | Mã region đã cấu hình |
| `release_cohort` | `stable`, `canary` hoặc version bucket bounded |

Nếu client registrations rất nhiều, group theo `client_class` hoặc một allowlist nhỏ; dùng restricted audit để tra client registration cụ thể.

## 9. Không đánh đồng các loại outcome

| Tình huống | Phân loại nội bộ | Ý nghĩa |
| --- | --- | --- |
| AS HTTP 200, `active:false` | `inactive` | AS xác nhận token không active |
| AS HTTP 200, `active:true`, token expired theo policy | `expired` | Không cho request qua |
| AS HTTP 200, audience không đúng | `wrong_audience` | Token không dành cho RS |
| AS HTTP 200, thiếu scope | `missing_scope` | Authentication có thể thành công, authorization bị deny |
| AS HTTP 401/403 | `caller_auth_error` | RS không được AS chấp nhận khi gọi introspection |
| AS timeout/5xx/429 | `dependency_error` | Không có verdict đáng tin cậy |
| JSON/field malformed | `invalid_response` | Không tạo principal |
| Redis timeout nhưng AS fallback thành công | `cache_error_as_success` | Request được xác minh authoritative, cache degradation |
| Redis required revoke ledger unavailable | `verification_unavailable` | Không đủ evidence theo policy |

HTTP response client-facing phụ thuộc API contract. Thông thường token invalid/missing dùng status 401, thiếu permission dùng status 403, còn không thể xác minh do dependency outage có thể cần status 503 hoặc error mapping riêng. Điều quan trọng là **không ghi nhận AS caller credential failure như token người dùng inactive** và không fail-open.

## 10. SLO phải phản ánh bảo mật lẫn hiệu năng

Không đặt một SLO chung kiểu “99.9% auth request thành công”. SLO đó có thể thưởng cho hệ thống chấp nhận sai token hoặc không phân biệt invalid token với AS outage.

Nên tách:

| SLO | Đo lường | Điều cần bảo vệ |
| --- | --- | --- |
| Introspection availability | Tỷ lệ AS attempts có response hợp lệ từ AS | Dependency AS |
| Authentication decision availability | Tỷ lệ request có quyết định xác minh trong budget | Không treo thread vô hạn |
| Auth resolution latency | p95/p99 logical resolution | User-facing latency |
| Revocation freshness | Commit-to-last-acceptance/first-denial theo probe | Không dùng token đã revoke quá budget |
| Policy correctness | Wrong-audience/forbidden-scope synthetic acceptance | Security invariant, mục tiêu zero |
| Cache freshness | Positive evidence không vượt expiry/revoke budget | Không kéo dài quyền |
| Telemetry delivery | Export success và audit durability | Khả năng điều tra |

**Security invariant không nên chuyển thành error budget để chấp nhận một số lần sai.** Ví dụ, synthetic wrong-audience token được accepted là release gate/incident ngay, không phải chỉ là tỷ lệ lỗi nhỏ.

## 11. Structured logs: ghi reason, không ghi credential

Log hữu ích cho điều tra cần có schema ổn định, không phải một câu text tự do. Một record token decision có thể gồm:

| Field | Ví dụ | Quy tắc |
| --- | --- | --- |
| event.name | oauth.token.decision | Tên event cố định |
| event.outcome | deny | Enum bounded |
| auth.reason | wrong_audience | Reason code, không phải exception text |
| auth.stage | audience_validation | Stage hữu hạn |
| resource.id | orders-api | Identifier service/resource đã cấu hình |
| route.template | /api/orders/{id} | Không ghi path có object ID |
| client.class | service | Phân loại bounded |
| policy.version | orders-authz-v4 | Version non-secret |
| trace.id | Trace identifier | Dùng correlation, không làm metric label |
| release.id | 2026.12.05.2 | Version release |

Không phải event nào cũng cần tất cả field. Chỉ log ở nơi có quyết định hoặc lỗi có ý nghĩa; tránh log một dòng cho mọi cache hit nếu metrics đã đủ.

### Ví dụ log an toàn

```json
{
  "timestamp": "2026-12-05T10:15:30.123Z",
  "level": "WARN",
  "event.name": "oauth.token.decision",
  "event.outcome": "deny",
  "auth.reason": "wrong_audience",
  "auth.stage": "audience_validation",
  "resource.id": "orders-api",
  "route.template": "/api/orders/{id}",
  "policy.version": "orders-authz-v4",
  "trace.id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "release.id": "2026.12.05.2"
}
```

Ví dụ trên là record minh họa. Không thêm token, token_hash, sub, username, Authorization, request body, AS form body hoặc full claims chỉ để làm log “dễ tìm”.

### Log lỗi dependency khác log token invalid

```json
{
  "level": "ERROR",
  "event.name": "oauth.introspection.dependency",
  "event.outcome": "error",
  "dependency": "authorization_server",
  "error.class": "caller_auth",
  "http.status_code": 401,
  "resource.id": "orders-api",
  "trace.id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

AS trả HTTP 401 trong request introspection thường chỉ ra RS caller authentication/authorization có vấn đề; không kết luận user token inactive. Log không nên chứa Authorization Basic header hoặc secret version value. Nếu cần điều tra rotation, ghi secret reference/version ID từ secret manager, không ghi secret.

## 12. Trace: nhìn thấy hop nào làm request chậm

Một trace có thể gồm:

```text
HTTP server request
  ├─ gateway authentication/routing
  ├─ spring security bearer authentication
  │    └─ opaque token resolution
  │         ├─ L1 cache lookup
  │         ├─ L2 cache lookup
  │         └─ AS HTTP POST /introspect (nếu cache miss)
  ├─ audience / expiry / token policy
  ├─ scope authorization
  ├─ tenant / object authorization
  └─ business handler
```

Tên span phải ổn định và mô tả component, ví dụ oauth.introspection, oauth.cache.lookup, oauth.authorization.decision. Tránh span name có token, subject, route ID hoặc scope tự do.

### Span attributes nên dùng

- oauth.resource với resource ID bounded.
- oauth.introspection.source = l1, l2, as.
- oauth.introspection.outcome = active, inactive, error.
- oauth.cache.tier và oauth.cache.result.
- oauth.authorization.reason là enum.
- server.address chỉ khi endpoint/host được phép đưa vào telemetry.
- http.request.method, http.response.status_code và route template theo HTTP semantic conventions.

### Không đưa vào span attributes/events

- Raw bearer token, opaque handle hoặc token fingerprint.
- Introspection request body hoặc response claims.
- Authorization Basic value, client secret, private key.
- DPoP proof JWT, nonce, certificate private material.
- sub, email, tenant/object IDs hoặc arbitrary scope list.

Trace có thể được export sang vendor bên ngoài hoặc giữ lâu hơn dự kiến. Coi trace attributes là dữ liệu có thể bị nhiều người đọc; áp dụng redaction trước exporter, không chỉ dựa vào quyền truy cập UI.

## 13. Correlation ID và trace context

Correlation ID giúp nối request giữa gateway và RS; trace ID giúp theo dõi distributed call. Cần:

1. Sinh hoặc xác minh correlation ID ở trust boundary.
2. Giới hạn độ dài/charset; không cho client nhét token/PII vào header này.
3. Dùng W3C Trace Context hoặc chuẩn nội bộ đã chọn.
4. Không dùng trace ID làm metric label.
5. Không đưa token, scope, subject hoặc dữ liệu nhạy cảm vào baggage.
6. Không coi trace context inbound là bằng chứng danh tính hay quyền.
7. Với call RS-to-AS, chỉ propagate trace context nếu AS/network contract cho phép; strip baggage không tin cậy và không chuyển user-controlled baggage.

**Trace context là dữ liệu quan sát, không phải security context.** Không dùng traceparent, tracestate, baggage hoặc X-Correlation-ID để xác định client/subject/tenant.

## 14. Security audit khác application log

Audit event ghi lại hành động bảo mật cần có khả năng truy nguyên và kiểm soát truy cập. Ví dụ:

- AS cấp token với scope/resource/policy version nào.
- AS từ chối scope request vì client không được phép.
- Client registration hoặc scope allowlist được thay đổi.
- Token/grant/session bị revoke.
- RS từ chối một hành động nhạy cảm theo policy.
- Administrator phê duyệt step-up/exception.
- Secret/certificate rotation được kích hoạt.

### Audit record nên có

- Event ID duy nhất, timestamp đáng tin cậy.
- Actor/client reference đã xác minh.
- Action, resource và policy version.
- Outcome và reason code.
- Correlation/trace ID nếu cần.
- Source service/region.
- Integrity metadata hoặc sequence để phát hiện sửa/xóa.

### Audit record không nên có

- Raw token hoặc opaque token handle.
- Authorization header, Basic credentials hoặc introspection body.
- Private key, DPoP proof JWT hoặc session cookie.
- Full principal dump/PII vượt nhu cầu audit.
- Arbitrary request body.

Với audit cần định danh subject/client cụ thể, dùng reference/pseudonym theo policy, lưu trong protected audit store, mã hóa, giới hạn reader và đặt retention. **Không đưa định danh chi tiết đó lên metric labels.**

## 15. Privacy và data minimization

Token telemetry có thể chứa dữ liệu nhạy cảm ngay cả khi không có raw token. Ví dụ, subject, client ID, tenant ID, scope combination, IP và route có thể tiết lộ quan hệ người dùng hoặc hoạt động nghiệp vụ.

Áp dụng các nguyên tắc:

- **Purpose limitation:** mỗi field phải có câu hỏi vận hành/audit cụ thể.
- **Minimization:** ghi reason enum thay vì toàn bộ claims.
- **Pseudonymization:** chỉ dùng khi audit cần liên kết sự kiện; không biến pseudonym thành metric label.
- **Access control:** phân quyền log/trace/audit riêng; on-call không mặc nhiên cần đọc PII.
- **Retention:** metrics, logs, traces và audit có thời hạn khác nhau theo mục đích.
- **Encryption:** bảo vệ dữ liệu khi truyền và lưu.
- **Redaction at source:** chặn trước khi dữ liệu vào exporter/collector.
- **Access audit:** ghi nhận ai truy cập audit/log chứa dữ liệu nhạy cảm.

Không nên hash token bằng SHA-256 rồi log để “ẩn danh”. Token fingerprint vẫn là định danh ổn định có thể liên kết request; token entropy, key management và cardinality cũng tạo rủi ro. Nếu một workflow thật sự cần correlating token events, dùng keyed pseudonym có rotation, restricted store và retention ngắn theo threat model; mặc định không xuất fingerprint vào telemetry thông thường.

## 16. Sampling: không sample security invariant

Sampling giảm chi phí trace/log nhưng có thể làm mất bằng chứng nếu áp dụng sai:

| Dữ liệu | Sampling gợi ý | Lý do |
| --- | --- | --- |
| Metrics counters/histograms | Không sample ở application instrumentation | Cần tổng hợp chính xác theo scrape interval |
| Security audit bắt buộc | Không sample; dùng durable delivery | Không được mất sự kiện phải audit |
| Normal traces | Head/tail sampling theo traffic và budget | Kiểm soát chi phí |
| Error traces | Giữ tỷ lệ cao hoặc tail-sample theo error class | Hữu ích điều tra |
| Rejected-token logs | Rate-limit/aggregate; giữ security event quan trọng | Tránh attacker tạo log flood |
| Synthetic probes | Ghi mọi probe outcome | Dữ liệu SLO có chủ đích |

Nếu attacker gửi hàng triệu token sai, không ghi một log stack trace cho mỗi request. Tăng metric counter, sample một phần log chi tiết và phát alert theo rate. Với sự kiện high-severity như wrong-audience synthetic token được chấp nhận, ghi event đầy đủ theo incident policy.

## 17. Instrument introspector bằng Micrometer

Có thể bọc OpaqueTokenIntrospector để đo thời gian và outcome. Ví dụ dưới đây dùng labels bounded, không đưa token vào metric:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.springframework.security.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ObservedOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final MeterRegistry registry;
    private final String resource;

    public ObservedOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            MeterRegistry registry,
            String resource) {
        this.delegate = delegate;
        this.registry = registry;
        this.resource = resource; // bounded server-side configuration
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        long started = System.nanoTime();
        String outcome = "active";
        try {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);
            registry.counter(
                "oauth.introspection.as.resolutions",
                "resource", resource,
                "source", "as",
                "outcome", "active"
            ).increment();
            return principal;
        } catch (RuntimeException ex) {
            outcome = classify(ex); // bounded enum; never exception message
            registry.counter(
                "oauth.introspection.as.resolutions",
                "resource", resource,
                "source", "as",
                "outcome", outcome
            ).increment();
            throw ex;
        } finally {
            Timer.builder("oauth.introspection.as.duration")
                .tag("resource", resource)
                .tag("outcome", outcome)
                .register(registry)
                .record(System.nanoTime() - started, TimeUnit.NANOSECONDS);
        }
    }

    private String classify(RuntimeException ex) {
        // Map known exception types to a small, reviewed enum.
        // Do not use ex.getMessage() as a metric tag or log field.
        return "error";
    }
}
```

### Giới hạn của wrapper

- Đoạn code giả định delegate là remote AS introspector. Nếu delegate đã cache, source=as sẽ sai; hãy instrument từng tầng hoặc truyền source từ cache decorator.
- classify phải map exception types đã biết thành enum bounded như invalid_token, dependency_error, caller_auth_error, invalid_response; không phân loại bằng cách parse message tự do.
- Nếu delegate trả principal cho active:false như một implementation đặc thù, wrapper phải có contract riêng; Spring standard introspector thường reject inactive token bằng exception.
- Counter as.resolutions là lần gọi remote introspector; logical resolutions phải được instrument ở lớp ngoài cache. AS retry attempts nên được đo ở HTTP client layer để không đếm nhầm.
- Không log exception object đầy đủ nếu message/cause có thể chứa request body, URI query hoặc secret.
- resource phải là giá trị cấu hình hữu hạn, không lấy từ request header.

## 18. Đo cache đúng cách

Với L1/L2 cache, nên tách:

- Lookup count theo tier và result: hit, miss, expired, invalid_entry, error.
- Lookup latency theo tier.
- Cache size/eviction nếu backend expose được.
- TTL remaining hoặc age của positive entry theo histogram/gauge phù hợp, không gắn token key.
- Invalidation event lag và consumer lag.
- Late positive write bị chặn bởi tombstone/CAS nếu có.
- AS fallback rate khi cache unavailable.

**Đừng tính cache hit rate bằng cách chia mọi hit cho mọi HTTP request** nếu không phải mọi request đều có token hoặc đi qua introspection. Dùng cùng một denominator: logical token resolutions có cache lookup.

### Công thức cơ bản

```text
cache_hit_ratio =
    cache_hits / (cache_hits + cache_misses)

as_fallback_ratio =
    resolutions_using_as / logical_token_resolutions
```

Tách expired, invalid_entry và error khỏi miss nếu cần phân tích cache correctness. Không coi error là miss thông thường; nếu không, dashboard che mất cache degradation.

## 19. Đo revocation freshness end-to-end

TTL cấu hình không phải là bằng chứng token đã bị từ chối đúng hạn. Đo bằng synthetic token lifecycle:

1. Tạo token riêng cho monitoring, quyền tối thiểu, audience/resource cụ thể.
2. Xác minh token active qua đúng RS route.
3. Warm cache theo luồng production.
4. Revoke token ở AS và lấy **commit timestamp** từ nguồn authoritative.
5. Probe định kỳ qua mọi RS region/pod cohort.
6. Ghi thời điểm cuối cùng còn được chấp nhận và lần đầu bị từ chối.
7. Tính lag theo policy; probe timeout/unavailable là inconclusive, không tính là denial.

Hai metric hữu ích:

- revocation_commit_to_last_acceptance: revoke commit tới request cuối cùng vẫn được chấp nhận.
- revocation_commit_to_first_denial: revoke commit tới lần probe đầu tiên bị từ chối.

Nếu poll mỗi 10 giây, thời điểm chuyển trạng thái chỉ được xác định trong một khoảng; ghi polling interval/uncertainty. Không khẳng định độ chính xác mili-giây khi probe chỉ chạy mỗi phút.

## 20. Theo dõi permission/scope change

Scope policy thay đổi và token revoke là hai loại sự kiện khác nhau. Nếu AS chỉ áp policy lúc issue token, thay đổi allowlist không làm token cũ tự hẹp. Nếu AS introspection metadata động, cache vẫn có thể giữ projection cũ.

Nên theo dõi:

- Scope requested/granted/denied theo scope registry ID bounded.
- Policy version khi phát hành token và khi RS authorize.
- Scope mapping version trong RS.
- Thời điểm policy update được publish tới AS/RS.
- Cache invalidation event lag.
- Token/derived-token expiry và revoke lifecycle theo contract.
- Synthetic probe có scope cũ/new policy để xác minh enforcement.

**Không log toàn bộ scope string theo từng request.** Dùng scope registry ID hoặc reason enum bounded; audit có thể lưu tập scope đã được duyệt trong protected store nếu mục đích yêu cầu.

## 21. Spring Boot Actuator và Micrometer

Spring Boot Actuator cung cấp health/metrics endpoints; Micrometer cung cấp abstraction để ghi counter, timer, gauge và export sang registry phù hợp. Chọn những endpoint thật sự cần, expose trên management boundary riêng và giới hạn người/đường mạng có thể truy cập.

Ví dụ cấu hình tối thiểu:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  endpoint:
    health:
      show-details: when-authorized
  metrics:
    tags:
      application: orders-api
```

Đây chỉ là ví dụ. Cấu hình bảo vệ endpoint phải nằm trong security policy của deployment; không expose Prometheus/Actuator công khai qua cùng ingress không kiểm soát. Không thêm token, user hoặc tenant vào common tags.

### Health indicators không thay token probes

- Liveness: process còn sống và có thể tiếp tục hoạt động.
- Readiness: instance có đủ điều kiện nhận traffic theo policy triển khai.
- Dependency health: AS/Redis/TLS/pool có thể phục vụ request hay không.
- Synthetic auth probe: real Bearer flow có chấp nhận/deny đúng không.

Không nên để một lần AS timeout làm liveness fail và khiến toàn bộ pods restart đồng loạt. Nếu AS là dependency bắt buộc để xác minh token mới, readiness policy cần được thiết kế cẩn thận theo cache/fallback contract; đừng dùng health indicator để biến outage thành fail-open.

## 22. Đo authorization decision tại RS

Đếm decision theo operation/resource và reason bounded. Ví dụ helper:

```java
import io.micrometer.core.instrument.MeterRegistry;

public final class AuthorizationDecisionMetrics {
    private final MeterRegistry registry;

    public AuthorizationDecisionMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(
            String resource,
            String operation,
            String decision,
            String reason) {
        registry.counter(
            "oauth.authorization.decisions",
            "resource", resource,
            "operation", operation,
            "decision", decision,
            "reason", reason
        ).increment();
    }
}
```

Các tham số phải đến từ enum/allowlist phía server, ví dụ operation = read/refund/approve và reason = allowed/missing_scope/wrong_audience/wrong_tenant. Không truyền raw URL, scope string hoặc client-supplied value thẳng vào tags. Với domain authorization, đừng ghi object ID vào metric.

## 23. OpenTelemetry: chuẩn hóa trace và context

OpenTelemetry giúp instrument HTTP server/client, database và custom spans theo cùng trace. Với opaque introspection:

- Tạo span cho logical introspection resolution.
- Tạo child span cho cache lookup và outbound AS HTTP call.
- Ghi HTTP status class, dependency name, duration và error class.
- Giữ span name ổn định; không thêm token/subject/tenant vào tên.
- Dùng semantic conventions cho HTTP và network attributes.
- Cấu hình redaction trước exporter/collector.
- Kiểm tra auto-instrumentation không capture request/response headers nhạy cảm.

Nếu AS HTTP client được auto-instrument, kiểm tra header capture allowlist. Authorization Basic header và request body chứa opaque token phải luôn bị loại bỏ. Một trace có thể chứa lỗi và stack trace; exception message cũng phải được kiểm tra trước khi export.

### Tail sampling và error retention

Tail sampling có thể giữ trace có latency cao, dependency error hoặc authorization failure class quan trọng. Tuy nhiên, không lấy raw token để quyết định sampling. Dùng status, duration và bounded error attributes. Security audit bắt buộc vẫn đi qua pipeline audit riêng, không dựa vào trace sampling.

## 24. PromQL: AS availability và latency

Các truy vấn dưới đây giả định exporter tạo metric names tương ứng; xác minh tên thực tế tại Prometheus trước khi dùng alert.

### AS HTTP attempts mỗi giây

```promql
sum by (resource) (
  rate(oauth_introspection_as_http_attempts_total[5m])
)
```

### AS caller authentication error ratio

```promql
sum(rate(oauth_introspection_as_http_attempts_total{
  outcome="caller_auth_error"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_as_http_attempts_total[5m])), 1e-9)
```

### AS p95 latency

```promql
histogram_quantile(
  0.95,
  sum by (le, resource) (
    rate(oauth_introspection_as_duration_seconds_bucket[5m])
  )
)
```

### Logical resolution p99

```promql
histogram_quantile(
  0.99,
  sum by (le, resource) (
    rate(oauth_introspection_resolution_duration_seconds_bucket[5m])
  )
)
```

`clamp_min` chỉ tránh chia cho zero; không tạo sample. Khi traffic thấp, dashboard cần hiển thị no-data/low-volume thay vì diễn giải tỷ lệ thành 0% lỗi.

## 25. PromQL: cache và policy denial

### L2 cache error ratio

```promql
sum(rate(oauth_introspection_cache_lookups_total{
  tier="l2",result="error"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_cache_lookups_total{
  tier="l2"
}[5m])), 1e-9)
```

### Positive resolution source share

```promql
sum by (resource, source) (
  rate(oauth_introspection_resolutions_total{
    outcome="active"
  }[5m])
)
/
clamp_min(
  sum by (resource) (
    rate(oauth_introspection_resolutions_total[5m])
  ),
  1e-9
)
```

### Authorization deny theo reason

```promql
sum by (resource, reason) (
  rate(oauth_token_policy_denied_total[5m])
)
```

### Revocation freshness p99

```promql
histogram_quantile(
  0.99,
  sum by (le, region, resource) (
    rate(oauth_revocation_commit_to_denial_seconds_bucket[30m])
  )
)
```

Revocation metric phải được ghi từ synthetic lifecycle có trusted revoke commit timestamp. Không đưa timeout/unavailable thành denial sample. Nếu chưa có histogram, hiển thị probe report/SLO status riêng; không suy revoke freshness chỉ từ cache TTL.

## 26. Dashboard: bố trí theo quyết định

Một dashboard chính nên trả lời nhanh: **request có an toàn, AS/cache có khỏe, revoke có đúng hạn và có dấu hiệu overprivilege không?**

### Hàng 1 — Security correctness

- Wrong-audience synthetic acceptance (target zero).
- Forbidden/broad scope synthetic acceptance (target zero).
- Inactive/revoked synthetic token acceptance (target zero).
- Missing-scope / wrong-tenant denials.
- Probe coverage theo region/resource/release cohort.

### Hàng 2 — Authentication path

- Logical resolutions/s theo source L1/L2/AS.
- Active/inactive/error outcomes.
- AS attempts/s và retry amplification.
- Resolution p50/p95/p99.
- AS p95/p99 và HTTP error class.

### Hàng 3 — Cache/revocation

- L1/L2 hit, miss, expired, invalid, error.
- Positive cache TTL remaining/age distribution.
- Invalidation consumer lag.
- Revoke commit-to-last-acceptance và commit-to-first-denial.
- Cache namespace/policy version theo release cohort.

### Hàng 4 — Dependency/resilience

- AS caller-auth failures, 429, 5xx, timeout, TLS errors.
- Redis connection/pool/latency/error.
- Circuit breaker state, in-flight calls, queue/pool saturation.
- Fallback source và fail-closed outcomes.

### Hàng 5 — Privacy/telemetry

- Export failures, scrape gaps, collector queue.
- Redaction test status.
- Metric cardinality growth.
- Audit sink durability/lag.
- Log access audit và retention status.

Dashboard không nên trộn metric production với synthetic fixtures mà không gắn nhãn. Tách probe series hoặc thêm label bounded như `probe=true/false` để không làm traffic production bị hiểu sai.

## 27. Alert: ưu tiên invariant và impact

| Điều kiện | Severity gợi ý | Hành động |
| --- | --- | --- |
| Wrong-audience synthetic token được accepted | Critical | Stop rollout, security incident |
| Broad/forbidden scope tạo authority hoặc được accepted | Critical | Stop rollout, contain issuance và RS |
| Revoked token accepted ngoài freshness budget | Critical | Revoke/cache incident, kiểm toàn fleet |
| AS caller HTTP 401/403 tăng sau rotation | High | Kiểm client registration/secret/cert version |
| AS 429/5xx/timeout tăng và latency vượt SLO | High | Giảm retry, kiểm AS/network/pool |
| Redis error/invalidation lag tăng | High/Medium theo revoke policy | Cache owner + RS owner |
| p95/p99 tăng nhưng security probes pass | Medium | Capacity/dependency investigation |
| Telemetry scrape/export down | Medium hoặc Inconclusive | Không promote nếu release gate cần evidence |
| Metric cardinality tăng đột biến | Medium | Tìm label không bounded |
| Sensitive header/body xuất hiện trong logs/traces | Critical | Privacy/security incident, restrict access |

**Không page chỉ vì cache hit rate thấp.** TTL ngắn để bảo vệ revocation có thể làm hit rate thấp có chủ ý. Kết hợp hit rate với AS load, latency, token churn và revoke freshness.

## 28. Alert rule minh họa

Ví dụ Prometheus rule:

```yaml
groups:
  - name: opaque-token-security
    rules:
      - alert: IntrospectionCallerAuthenticationFailures
        expr: |
          sum(rate(oauth_introspection_as_http_attempts_total{
            outcome="caller_auth_error"
          }[5m])) > 0
        for: 2m
        labels:
          severity: high
        annotations:
          summary: "Resource Server cannot authenticate to introspection endpoint"

      - alert: IntrospectionDependencyLatencyHigh
        expr: |
          histogram_quantile(
            0.95,
            sum by (le, resource) (
              rate(oauth_introspection_as_duration_seconds_bucket[5m])
            )
          ) > 0.5
        for: 5m
        labels:
          severity: high
        annotations:
          summary: "Introspection p95 latency is above the example threshold"
```

Ngưỡng 0.5 giây chỉ là số minh họa; đặt threshold theo AS SLO, network topology và API latency budget. Security invariant như synthetic wrong-audience acceptance cần alert theo probe outcome/CI gate riêng, không chỉ dựa vào rate metric có sample ít.

## 29. Chọn sampling, retention và storage theo mục đích

| Data class | Lưu ở đâu | Retention/controls |
| --- | --- | --- |
| Metrics | Time-series backend | Retention theo SLO/capacity; labels bounded |
| Application logs | Central log platform | Short/medium retention, redaction, role-based access |
| Traces | Trace backend | Sampling, restricted access, no credential attributes |
| Security audit | Immutable/restricted audit store | Retention theo compliance/security policy |
| Synthetic probe results | SLO/probe store | Đủ dài để tính trend/revoke freshness |
| Secret/certificate rotation events | Secret manager audit | Không ghi secret value |

Không có một con số retention đúng cho mọi hệ thống. Xác định theo mục đích, nghĩa vụ pháp lý, khả năng điều tra, privacy policy và chi phí. Metrics thường có thể giữ lâu hơn trace chi tiết; audit có thể cần integrity/retention khác log ứng dụng.

## 30. Telemetry pipeline cũng cần được bảo vệ

Telemetry backend là một dependency có thể hỏng hoặc bị truy cập trái phép:

- TLS/mTLS giữa app, collector và backend khi phù hợp.
- Authenticated exporter và least-privilege service identity.
- Network segmentation cho Actuator/Prometheus scrape.
- Collector queue/batch/retry có giới hạn để tránh memory growth.
- Backpressure và drop policy được quan sát; không làm nghẽn request threads.
- Redaction ở SDK/collector; kiểm tra bằng canary secret synthetic.
- RBAC, audit truy cập, encryption at rest và retention.
- Alert khi scrape gap, exporter queue đầy hoặc audit outbox lag vượt budget.

Nếu telemetry exporter down, application metrics/logs có thể mất một phần theo policy; nhưng **authorization phải tiếp tục fail-closed theo AS/cache policy**. Audit event bắt buộc cần delivery contract riêng: durable queue/outbox, retry bounded, alert và quy định business action có được tiếp tục khi audit sink unavailable hay không.

## 31. Chọn mức observability theo độ trưởng thành

Không phải mọi hệ thống cần cùng một stack. Chọn theo sensitivity, số resource server, traffic, revocation SLO, incident response và khả năng vận hành.

| Mức | Phù hợp | Tối thiểu phải có |
| --- | --- | --- |
| Foundation | Một RS, traffic vừa, chưa có distributed tracing | AS/cache metrics, structured auth logs an toàn, health, redaction tests, positive/negative synthetic probes |
| Standard | Nhiều RS/region, Redis cache, on-call rotation | Metrics catalog đầy đủ, trace AS/cache hop, audit issuance/revocation, SLO và alert, dashboard theo resource |
| High assurance | Payment/identity/health/critical APIs, revoke budget ngắn | Durable audit, end-to-end revoke probes mọi region, tail sampling, tamper-evident audit, access audit, privacy scanning, strict release gates |

### Tiêu chí quyết định

- **Revocation budget ngắn:** cần synthetic revoke probes thường xuyên hơn và cache invalidation telemetry.
- **Nhiều RS:** cần resource/caller isolation labels bounded, cross-resource tests và dashboard từng resource.
- **Nhiều region:** cần probe per-region và đo commit-to-last-acceptance, không chỉ trung bình toàn fleet.
- **High traffic:** ưu tiên metrics tổng hợp, tail sampling và log rate limits.
- **Sensitive audit:** cần store riêng, retention/integrity/access policy rõ.
- **Chi phí hạn chế:** bắt đầu từ câu hỏi critical, giữ labels bounded và tránh capture payload.

**Không mua thêm công cụ để bù cho metric contract chưa rõ.** Một stack nhỏ có event schema tốt, alert đúng và synthetic tests đáng tin thường hữu ích hơn nhiều dashboard không có owner.

## 32. Gắn instrumentation vào Spring Security filter chain

Instrumentation cần nằm trong đúng chain đang xử lý Bearer token. Ví dụ minh họa:

```java
@Bean
SecurityFilterChain api(
        HttpSecurity http,
        OpaqueTokenIntrospector observedIntrospector) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/*/refund")
                .hasAuthority("SCOPE_orders.refund.request")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque
                .introspector(observedIntrospector)))
        .build();
}
```

Ở đây observedIntrospector có thể là chain gồm remote AS introspector, audience/scope guard, cache decorator và metrics decorator. Thứ tự cần được xác định rõ:

1. Cache lookup chỉ trả projection đã được kiểm context và freshness.
2. Cache miss gọi remote introspection bằng RS caller credential.
3. Validate response schema, active state và trusted issuer/expected audience.
4. Kiểm scope registry/broad-scope policy.
5. Tạo principal/authorities sau khi các guard bắt buộc pass.
6. Ghi outcome metrics/logs theo reason enum.

**Đừng instrument một bean không được filter chain sử dụng.** Kiểm bằng integration test gửi raw Bearer header qua endpoint thật; không chỉ autowire introspector rồi gọi trực tiếp.

## 33. Error mapping: giữ đúng ý nghĩa bảo mật

Telemetry phải phản ánh cả exception nội bộ và response client-facing. Một bảng mapping giúp các service không diễn giải khác nhau:

| Internal outcome | Token/auth meaning | Response gợi ý | Alert/owner |
| --- | --- | --- | --- |
| Missing bearer | Chưa cung cấp credential | 401 hoặc public route theo contract | Client/API |
| Inactive/expired token | Credential không hợp lệ | 401 | Client; security signal nếu tăng bất thường |
| Wrong audience/issuer | Token không dành cho RS | 401/deny theo contract | RS security owner |
| Missing scope | Authenticated nhưng không đủ permission | 403 | Client/authorization policy |
| Wrong tenant/object | Không có quyền trên tài nguyên | 403/404 theo anti-enumeration policy | Domain owner |
| AS caller HTTP 401/403 | RS không được AS cho introspect | 503/controlled 5xx hoặc contract riêng | Identity + RS credential owner |
| AS timeout/5xx/429 | Không có verdict mới | 503/controlled 5xx hoặc bounded cached evidence theo policy | AS/platform owner |
| Malformed introspection response | AS contract/serialization error | Fail closed, controlled 5xx | Identity/RS owner |
| Redis error, AS fallback success | Cache degradation, token vẫn được xác minh | Normal auth outcome | Cache/platform owner |
| Required revoke authority unavailable | Không đủ evidence để xác minh | Fail closed, controlled 5xx | Security/platform owner |

HTTP status cuối cùng phụ thuộc gateway/API contract và Spring exception mapping. **Không expose internal AS response, exception message, secret reference hoặc token metadata** trong error body. Dùng error code/correlation ID an toàn để người dùng hỗ trợ có thể điều tra.

## 34. Synthetic probes: kiểm hành vi end-to-end

Synthetic probe nên dùng issuer/client/subject/token riêng cho monitoring, quyền tối thiểu và route không side effect.

### Probe lifecycle

```mermaid
flowchart TD
    A["Issue synthetic token"] --> B["Verify positive Bearer request"]
    B --> C["Warm L1/L2 cache"]
    C --> D["Verify wrong-scope / wrong-audience negatives"]
    D --> E["Revoke synthetic token at AS"]
    E --> F["Poll every RS region"]
    F --> G{"All regions deny?"}
    G -- "No" --> H["Record lag / alert / runbook"]
    G -- "Yes" --> I["Record freshness and retire fixture"]
```

### Quy tắc vận hành probe

- Có fixture riêng cho positive, inactive, wrong-audience, missing-scope và revoked cases.
- Positive route không gây mutation; nếu phải kiểm mutation, dùng isolated test environment và rollback fixture.
- Dùng token synthetic có expiry/rotation/cleanup; không dùng user token hoặc token workload.
- Ghi fixture ID, release cohort, region, resource, outcome và duration; không ghi raw token.
- Dùng rate thấp, jitter và budget để không tạo load đáng kể lên AS.
- Poll revoke theo SLO; timeout/connection error là inconclusive.
- Tách kết quả probe khỏi traffic user thật trong dashboard.
- Nếu AS phát hành synthetic token, audit issuer/client policy như một client riêng.

### Positive và negative controls

| Probe | Kỳ vọng |
| --- | --- |
| Active, đúng audience/scope | Route protected cho phép |
| Active, wrong audience | Reject |
| Active, missing scope | 403 |
| Inactive/revoked | 401/deny |
| AS unavailable | Không tạo principal; controlled dependency error |
| Cache hit với revoked token trong budget | Bị từ chối theo freshness contract |

**Không dùng một token synthetic mãi mãi.** Token có thể hết hạn, bị revoke, cache stale hoặc bị lộ; cần lifecycle issue → verify → warm → revoke → verify denial → retire.

## 35. Định nghĩa SLO và ngưỡng minh họa

Đừng copy ngưỡng từ ví dụ sang production. Chọn SLO dựa trên API latency budget, AS contract, cache policy, revoke requirement và risk tier.

| Chỉ số | Ví dụ mục tiêu ban đầu | Cách xác minh |
| --- | --- | --- |
| AS introspection p95 | Dưới 150 ms | Histogram theo resource/region |
| AS introspection p99 | Dưới 400 ms | Histogram và dependency trace |
| Logical token resolution p95 | Dưới 100 ms khi cache hit; theo AS budget khi miss | Tách source L1/L2/AS |
| AS caller-auth failures | Zero trong trạng thái bình thường | Counter riêng sau rotation |
| Revocation commit-to-last-acceptance | Theo risk budget đã phê duyệt, ví dụ tối đa 30 giây | Synthetic lifecycle per region |
| Wrong-audience synthetic acceptance | Zero | Negative probe, release gate |
| Forbidden-scope synthetic acceptance | Zero | Negative probe, release gate |
| Telemetry export errors | Dưới budget vận hành đã đặt | Exporter/collector metrics |

Các số trên chỉ minh họa để bắt đầu thảo luận. Với hệ thống thanh toán hoặc identity critical, revoke budget có thể cần thấp hơn đáng kể; với hệ thống ít nhạy cảm có thể chấp nhận budget khác nếu threat model và policy cho phép. Không thay đổi cache TTL chỉ để đạt p95 nếu điều đó vi phạm revoke freshness.

## 36. Runbook: AS introspection chậm hoặc unavailable

### Bước 1 — Xác định phạm vi

- Resource/RS, region, pod cohort, release và policy version.
- AS cluster/endpoint và lỗi DNS/TLS/connect/read timeout.
- Cache hit/miss/fallback ratio.
- HTTP status class và retry attempts.

### Bước 2 — Phân biệt token invalid và dependency failure

- AS HTTP 200 active false là token inactive.
- AS HTTP 401/403 có thể là RS caller credential/registration sai.
- AS timeout/5xx/429 là dependency unavailable/overloaded.
- JSON malformed là contract/serialization error.

Không gộp các outcome thành một counter token-invalid. Không negative-cache caller-auth failure, timeout hoặc malformed response như thể AS đã xác nhận token inactive.

### Bước 3 — Giảm tải mà không giảm bảo mật

- Kiểm bounded retry, exponential backoff/jitter và deadline.
- Kiểm connection pool, pending acquire, DNS/TLS và AS saturation.
- Dùng cache evidence còn fresh chỉ trong giới hạn policy đã phê duyệt.
- Không dùng stale positive vô hạn khi circuit breaker open.
- Không disable hostname/certificate validation.
- Không fallback sang authenticated guest hoặc permitAll.

### Bước 4 — Khôi phục và xác minh

- Xác nhận AS caller authentication/TLS từ mọi region.
- Chạy positive/negative synthetic probes.
- Kiểm AS attempts, p95/p99, circuit state và cache freshness.
- Ghi incident timeline, root cause, owner và corrective actions.

## 37. Runbook: revocation freshness vượt SLO

1. Lấy revoke commit timestamp từ AS/authoritative event source.
2. Xác định region/pod cuối cùng còn chấp nhận token synthetic.
3. Tách L1/L2 hit, TTL remaining, invalidation lag, AS replica lag và in-flight request.
4. Kiểm positive cache có bị sliding TTL reset hoặc late fill sau revoke không.
5. Theo policy, invalidate cache, giảm TTL hoặc force re-introspection; tránh flush shared cache không có kế hoạch vì có thể làm AS quá tải.
6. Nếu revoke ledger là dependency bắt buộc và trạng thái không đáng tin, fail closed hoặc chuyển sang alternate authority đã phê duyệt.
7. Chạy lại probe tất cả regions và ghi uncertainty/polling interval.
8. Chỉ close khi revoke lag về trong budget và không còn stale acceptance.

**Không tính timeout là denial.** Nếu probe không kết nối được RS, kết quả là inconclusive; cần một kênh quan sát khác hoặc khôi phục probe trước khi kết luận.

## 38. Runbook: phát hiện token/secret trong telemetry

Đây là privacy/security incident:

1. Xác định data source, collector, index, trace backend, dashboard và khoảng thời gian.
2. Hạn chế quyền đọc log/trace liên quan; không copy raw credential vào ticket.
3. Xác định loại dữ liệu lộ: access token, Basic credential, client secret, PII, DPoP proof, session cookie.
4. Nếu bearer token/credential có thể bị sử dụng, phối hợp AS owner revoke token/rotate credential theo incident policy.
5. Tìm các bản sao trong downstream sinks, backups, exports và alert payload.
6. Thực hiện retention/deletion/containment theo quy trình tổ chức; giữ audit evidence cần thiết.
7. Thêm redaction ở source/SDK trước exporter; không chỉ sửa dashboard hiển thị.
8. Chạy canary-secret scan và regression test cho log, trace, exception, proxy access log và support tooling.
9. Xác minh không còn raw credential trong telemetry mới; ghi owner và follow-up.

Không in lại token bị lộ để “chứng minh” incident. Dùng event ID, source, timestamp và secret version reference.

## 39. Ma trận 40 ca kiểm thử observability

Mỗi case cần ghi fixture ID, release/region, expected signal, actual signal, decision và side effect. Không dùng raw token/secret làm test evidence.

| ID | Tình huống | Kết quả bắt buộc |
| --- | --- | --- |
| **OBS-01** | Active token từ AS | Resolution active được đếm đúng một lần |
| **OBS-02** | Inactive token | Outcome inactive, không tạo principal |
| **OBS-03** | Wrong audience | Reason wrong_audience, không ghi claims |
| **OBS-04** | Missing scope | Authorization deny, tách khỏi token inactive |
| **OBS-05** | Expired token | Expired outcome theo policy |
| **OBS-06** | AS caller HTTP 401 | Caller-auth error, không token-inactive |
| **OBS-07** | AS caller HTTP 403 | Caller authorization error riêng |
| **OBS-08** | AS timeout | Dependency error, fail closed |
| **OBS-09** | AS HTTP 429 | Rate-limit outcome, bounded retry |
| **OBS-10** | AS HTTP 5xx | Dependency error và alert |
| **OBS-11** | Malformed introspection JSON | Invalid response, không principal |
| **OBS-12** | L1 cache hit | Source l1, không đếm AS attempt |
| **OBS-13** | L2 cache hit | Source l2, L2 lookup metric tăng |
| **OBS-14** | Cache miss | AS attempt được ghi riêng |
| **OBS-15** | Cache expired | Expired lookup, không usable hit |
| **OBS-16** | Cache backend error, AS fallback thành công | Cache degradation + auth success |
| **OBS-17** | Required revoke ledger unavailable | Verification unavailable, fail closed |
| **OBS-18** | Cache key wrong resource context | Invalid-context outcome/security alert |
| **OBS-19** | Late positive cache write sau revoke | Không resurrect stale positive |
| **OBS-20** | Sliding TTL reset | Test phát hiện vượt absolute deadline |
| **OBS-21** | Revoke synthetic token | Commit-to-last-acceptance được đo |
| **OBS-22** | Revoke probe timeout | Inconclusive, không tính là denied |
| **OBS-23** | Probe tất cả regions | Coverage từng region/resource |
| **OBS-24** | Wrong-audience synthetic accepted | Critical alert/release gate fail |
| **OBS-25** | Broad-scope synthetic accepted | Critical alert/release gate fail |
| **OBS-26** | Metric label chứa raw token | Redaction/cardinality test fail |
| **OBS-27** | Metric label chứa subject/tenant | Privacy/cardinality test fail |
| **OBS-28** | Trace auto-capture Authorization header | Redaction test fail |
| **OBS-29** | Trace capture introspection body | Redaction test fail |
| **OBS-30** | Exception message chứa credential | Log/trace redaction test fail |
| **OBS-31** | Correlation ID do client gửi quá dài | Validate/normalize tại trust boundary |
| **OBS-32** | Baggage chứa PII/token | Strip/reject trước propagation |
| **OBS-33** | Security audit issuance event | Durable record theo schema |
| **OBS-34** | Security audit revoke event | Actor/action/time/policy version có mặt |
| **OBS-35** | Audit sink unavailable | Durable outbox/alert theo contract |
| **OBS-36** | Metrics exporter unavailable | Auth flow không fail open; export error đo được |
| **OBS-37** | Prometheus scrape gap | Dashboard thể hiện no-data, không báo xanh giả |
| **OBS-38** | High-cardinality attack traffic | Label cardinality bounded, log rate limit |
| **OBS-39** | Spring raw Bearer request | Trace đi qua actual SecurityFilterChain/introspector |
| **OBS-40** | Denied mutation | Không DB/outbox/payment/queue side effect |

## 40. Checklist chọn và triển khai observability

- [ ] Có câu hỏi vận hành cụ thể cho mỗi metric/log/trace/audit event.
- [ ] Đã map threat model thành token, audience, scope, cache, revocation và dependency signals.
- [ ] Tách logical resolution khỏi physical AS HTTP attempts.
- [ ] Có outcome riêng cho inactive, expired, wrong audience, missing scope, caller-auth error, timeout và malformed response.
- [ ] Metrics có type, unit, owner, increment point và label bounded.
- [ ] Không có token, fingerprint, subject, email, tenant ID, trace ID hoặc arbitrary exception trong metric labels.
- [ ] Structured logs dùng reason enum và route template.
- [ ] Không log Authorization header, Basic header, introspection body hoặc raw claims.
- [ ] Traces có span AS/cache/policy nhưng không chứa credential/PII/proof.
- [ ] Correlation ID/trace context được xác minh ở trust boundary và không dùng làm identity.
- [ ] Security audit tách khỏi application logs, có integrity/access/retention.
- [ ] Audit event bắt buộc không bị sampling.
- [ ] Log sampling/rate limiting không che mất critical security events.
- [ ] Spring Boot Actuator/Prometheus chỉ expose trên management boundary được bảo vệ.
- [ ] Instrument đúng introspector được gắn vào SecurityFilterChain thực.
- [ ] Cache metrics phân biệt hit/miss/expired/invalid/error.
- [ ] Revocation freshness được đo bằng synthetic lifecycle và trusted commit timestamp.
- [ ] Probe timeout là inconclusive.
- [ ] SLO tách availability, latency, revoke freshness và policy correctness.
- [ ] Dashboard có security correctness, auth path, cache/revoke, dependency và privacy panels.
- [ ] Alerts có severity, owner, runbook và escalation.
- [ ] Telemetry exporter failure không làm token validation fail open.
- [ ] Audit sink có durable delivery contract.
- [ ] Redaction tests chạy trên log, trace, proxy và exception paths.
- [ ] Retention, encryption, RBAC và access audit được định nghĩa theo data class.
- [ ] Có test positive/negative, cross-region, cache, AS outage và no-side-effect.

## 41. Câu hỏi tự kiểm tra

1. Vì sao một dashboard HTTP 2xx/4xx/5xx không đủ cho opaque token security?
2. Metrics, logs, traces, security audit và synthetic probes khác nhau thế nào?
3. Vì sao cần đếm logical resolution và physical AS attempts riêng?
4. AS HTTP 401 khác AS introspection trả active false ra sao?
5. Vì sao missing scope là authorization denial, không phải token invalid?
6. Vì sao không đưa raw token hoặc token fingerprint vào metric labels?
7. Những label nào nên bounded?
8. Vì sao không ghi full introspection response vào trace?
9. Correlation ID có thể được dùng làm identity không?
10. Vì sao security audit không nên dựa vào sampled traces?
11. Làm sao đo cache hit rate với denominator đúng?
12. Vì sao cache error cần tách khỏi cache miss?
13. Cần timestamp nào để đo revocation freshness?
14. Vì sao probe timeout không được tính là denial?
15. Làm sao phân biệt scope-change freshness và revocation freshness?
16. Vì sao Actuator endpoint cần management boundary riêng?
17. Liveness, readiness và synthetic auth probe khác nhau thế nào?
18. Vì sao AS outage không nên làm toàn bộ pods restart?
19. Làm sao instrument đúng OpaqueTokenIntrospector trong Spring Security?
20. Vì sao trace baggage inbound không phải security context?
21. Khi nào dùng tail sampling?
22. Metric nào giúp phát hiện RS caller credentials sai sau rotation?
23. Vì sao wrong-audience synthetic acceptance là security invariant?
24. Khi nào audit sink unavailable có thể chặn business operation?
25. Làm sao xử lý khi token/secret xuất hiện trong logs?
26. Vì sao không nên hash token rồi log fingerprint?
27. Những metric nào giúp phát hiện retry amplification?
28. Làm sao tách synthetic probe khỏi production traffic?
29. Vì sao SLO auth success ratio có thể tạo động cơ sai?
30. Khi nào cần observability mức high assurance?

## 42. Ghi nhớ và tài liệu tham khảo

**Chọn observability bắt đầu từ quyết định bảo mật và câu hỏi vận hành.** Dùng metrics để đo xu hướng/SLO, traces để thấy dependency path, structured logs để ghi reason, audit store để giữ bằng chứng hành động và synthetic probes để kiểm hành vi end-to-end. Tách AS caller failure khỏi token inactive; tách cache hit khỏi AS attempt; đo revoke freshness thay vì suy từ TTL; bảo vệ token/secret/PII ở source trước exporter. **Không để telemetry outage làm authorization fail-open và không để telemetry trở thành nơi lưu bearer credential.**

**Tài liệu tiêu chuẩn và kỹ thuật tham khảo:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8693 — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9110 — *HTTP Semantics*: https://www.rfc-editor.org/rfc/rfc9110.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Authorization Architecture*: https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html
- Spring Boot — *Actuator Endpoints*: https://docs.spring.io/spring-boot/reference/actuator/endpoints.html
- Spring Boot — *Actuator Metrics*: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- Micrometer — *Meters and Registries*: https://docs.micrometer.io/micrometer/reference/concepts/registry.html
- Micrometer — *Timers*: https://docs.micrometer.io/micrometer/reference/concepts/timers.html
- Prometheus — *Query Functions*: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — *Histograms and Summaries*: https://prometheus.io/docs/practices/histograms/
- OpenTelemetry — *Semantic Conventions for HTTP*: https://opentelemetry.io/docs/specs/semconv/http/
- OpenTelemetry — *Sampling*: https://opentelemetry.io/docs/concepts/sampling/
- OpenTelemetry — *Context Propagation*: https://opentelemetry.io/docs/concepts/context-propagation/
- JUnit 5 — *User Guide*: https://docs.junit.org/current/user-guide/
