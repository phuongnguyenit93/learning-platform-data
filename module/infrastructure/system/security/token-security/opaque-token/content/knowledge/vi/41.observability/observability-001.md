# Metric introspection: đo lường OAuth 2.0 opaque token an toàn và có thể vận hành

Một hệ thống **OAuth 2.0 Resource Server (RS)** nhận **opaque access token** dưới dạng Bearer token. Vì RS không xác minh claims offline như khi dùng JWT tự chứa, RS thường phải gọi **Authorization Server (AS)** qua **Token Introspection (RFC 7662)**, hoặc sử dụng một bản cache introspection còn hợp lệ theo chính sách bảo mật. Mỗi lần xác minh có thể tác động trực tiếp tới độ trễ, khả năng mở rộng, tỷ lệ lỗi API và cửa sổ chấp nhận token đã bị thu hồi.

Hãy xem một tình huống: dashboard hiển thị “99,9% introspection HTTP 200”, nhưng người dùng liên tục bị trả HTTP 401. Nguyên nhân có thể là AS đang trả **HTTP 200 với `{"active":false}`** cho nhiều tokens bị thu hồi, hoặc một middleware không kiểm tra audience/scope đúng. Trong trường hợp khác, biểu đồ chỉ ghi “5xx tăng”, khiến nhóm vận hành nghĩ AS bị lỗi trong khi thực tế **Resource Server gửi sai introspection client secret** sau rotation. Một biểu đồ cache hit ratio 99% cũng chưa chứng minh token revoked được từ chối trong SLO bảo mật.

Bài **“Metric introspection”** thuộc chương **Observability** của mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Mục tiêu là thiết kế metrics, traces và logs cho đường **opaque token → RFC 7662 introspection → validation → scope/audience/tenant authorization → cache/revocation**; xác định SLIs/SLOs, alert, dashboard và cách kiểm thử observability. Các ví dụ dùng **Spring Boot 3.x, Spring Security 6.x, Micrometer, Prometheus, Grafana, OpenTelemetry, Redis và event stream**, nhưng nguyên tắc áp dụng được ở công nghệ khác.

**Những giả định của bài:**

- Tất cả URL, tokens, issuer aliases, số đo và credentials là **synthetic**.
- Tên metric/labels trong ví dụ là **schema đề xuất do nhóm ứng dụng định nghĩa**, không phải metrics tự động có sẵn trong mọi Spring Security release.
- Các API/framework thay đổi theo phiên bản; cần chạy integration tests trên phiên bản thực tế.
- Scope, audience, expiration, revocation và token holder binding phải được kiểm tra độc lập với việc metric được thu thập thành công.
- **Không bao giờ dùng raw bearer token, refresh token hoặc introspection client secret làm metric label, log field hay trace attribute.**

> **Điểm mấu chốt:** **Metric introspection phải đo cả kết quả giao thức, quyết định xác thực, hành vi cache và thời gian thực thi**, nhưng không được đánh đồng chúng. **HTTP 200 không có nghĩa token active; `active:false` không phải AS outage; timeout không chứng minh token invalid; scope thiếu không phải introspection failure; cache hit cao không chứng minh revocation đúng.**

## 1. Observability của introspection cần trả lời câu hỏi nào?

Một thiết kế metrics phải giúp trả lời:

1. **AS có đang phản hồi đúng giao thức RFC 7662 không?**
2. **Bao nhiêu introspection attempts đến AS, với độ trễ p50/p95/p99 ra sao?**
3. **Bao nhiêu token được xác minh active, bao nhiêu inactive, bao nhiêu response invalid?**
4. **RS có đang từ chối tokens sai issuer/audience, hết `exp`, revoked hoặc thiếu scope không?**
5. **Bao nhiêu requests dùng fresh positive cache thay vì gọi AS?**
6. **Cache có đang nhận stale entries, sai tenant context hoặc mất deny markers không?**
7. **Một AS timeout dẫn đến lỗi dependency, được retry bao nhiêu lần và có làm tăng tải AS không?**
8. **AS caller `client_id` hoặc mTLS credential của RS có lỗi sau rotation không?**
9. **Hệ thống từ chối token revoked nhanh đến đâu trên mọi RS, gateway và region?**
10. **Một tenant/noisy-neighbor có làm AS/pool/Redis chậm cho tenants khác không?**
11. **HTTP 401/403/503 ngoài gateway bắt nguồn từ RS auth gate, domain ACL hay AS không khả dụng?**
12. **Có rò raw tokens, secrets hoặc PII qua telemetry không?**

Nếu một dashboard chỉ có ba dòng “QPS, p95, errors” mà không phân loại được **token decision** với **transport failure**, nó chưa đủ cho vận hành opaque-token security.

### 1.1. Quan sát security correctness và availability song song

Đối với xác thực token, có hai mục tiêu dễ xung đột:

- **Security:** Không cấp quyền cho token invalid/revoked/wrong audience.
- **Availability:** User có token hợp lệ vẫn dùng API được khi AS chậm/hỏng, trong phạm vi security policy cho phép.

Fail closed khi AS timeout có thể tăng HTTP 503 mà vẫn **đúng bảo mật**. Ngược lại, chấp nhận stale `active:true` có thể giảm 5xx và tăng cache hit ratio, nhưng **vi phạm revoke-to-deny SLO**. Metrics phải cho thấy cả hai mặt thay vì tối ưu duy nhất “% 2xx”.

### 1.2. Trục trạng thái không được gộp

Một request có thể có:

```text
inbound bearer present: yes
cache lookup: miss
AS HTTP status: 200
AS introspection active: true
issuer/audience check: pass
scope check: deny (orders.write missing)
domain authorization: not reached
client HTTP status: 403 insufficient_scope
```

Số liệu tương ứng có thể tăng:

```text
oauth_token_verification_requests_total{decision="verified"}
oauth_introspection_http_attempts_total{outcome="success"}
oauth_introspection_response_total{token_state="active"}
oauth_resource_authorization_total{decision="scope_denied"}
http_server_requests_seconds_count{status="403"}   # if HTTP server timer enabled
```

**Không** tăng `oauth_introspection_dependency_failures_total` chỉ vì client nhận 403. Các metrics mô tả **các giai đoạn khác nhau**, nên không cộng chúng lại như một “số requests duy nhất”.

## 2. Xác định instrumentation boundaries trước khi tạo metrics

```mermaid
flowchart TD
    C["Client / BFF"] --> GW["API Gateway<br/>inbound metrics"]
    GW --> RS["Resource Server<br/>Bearer authentication request"]
    RS --> K{"Fresh token cache / deny?"}
    K -->|"Deny marker"| D["DENY: revoked"]
    K -->|"Fresh positive"| V["Validate resource policy"]
    K -->|"Miss/expired"| H["HTTP introspection delegate"]
    H --> AS["Authorization Server<br/>RFC 7662"]
    AS --> H
    H --> P["Parse + active decision"]
    P --> V
    V --> AUTH{"Audience/tenant/scope/object policy"}
    AUTH -->|"Allow"| OK["API operation"]
    AUTH -->|"Deny"| NO["HTTP 401/403"]
    H -->|"Dependency error"| ERROR["Fail closed / 503 policy"]
    RS -.-> OBS["Micrometer / OTel<br/>metrics & traces"]
    H -.-> OBS
    K -.-> OBS
    AUTH -.-> OBS
```

Đặt tên ba boundary chính:

| Boundary | Một lần đo ứng với | Ví dụ |
| --- | --- | --- |
| **Authentication attempt** | Một inbound request có Bearer cần xác minh | Client → Orders RS |
| **Introspection HTTP attempt** | Một outbound POST tới AS, kể cả retry | Orders RS → AS `/introspect` |
| **Token decision** | Quyết định cuối cùng active/invalid/unknown cho request | Verified, denied, fail-closed |

Một inbound request có thể **0 HTTP attempts** khi cache hit; có thể **2–3 HTTP attempts** khi retry. Không chia `HTTP attempts` cho `inbound requests` rồi gọi đó là “failure rate của người dùng”.

### 2.1. Những metric khác thuộc các phase riêng

- **Cache lookup:** một lần kiểm tra positive/negative/deny store.
- **AS HTTP call:** đo transport, HTTP response status, timeout.
- **RFC 7662 parse/validate:** đo metadata schema, `active`.
- **RS resource policy:** đo audience, scope, tenant/object denial.
- **Revocation propagation:** đo AS commit → stable deny ở từng RS.
- **Business request:** đo 2xx/4xx/5xx end-to-end.

Mỗi phase cần một **decision owner**. Đừng tăng cùng một counter ở HTTP client interceptor và custom introspector rồi công bố thành “AS requests ×2”.

### 2.2. Một tình huống retries

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant A as Authorization Server

    C->>R: GET /orders (Bearer T)
    R->>A: Introspection attempt 1
    Note over A: HTTP read timeout
    R->>A: Introspection attempt 2
    A-->>R: 200 active=true
    R-->>C: 200 OK if scope/domain pass
```

Theo cách đếm nhất quán:

```text
authentication attempts (inbound): 1
introspection HTTP attempts:       2
transport timeouts:                1
valid introspection responses:     1
authentication verified:           1
client successful requests:        1
```

Đừng gộp “timeout 1” vào “request thất bại 1” khi attempt hai thành công. Hãy có metric riêng cho **request-level final outcome** và **attempt-level failure**.

## 3. Taxonomy kết quả RFC 7662: HTTP response khác token state

### 3.1. HTTP 200 có thể là active hoặc inactive

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Đây là **response introspection hợp lệ** cho token inactive/unrecognized/not visible theo policy. Không được đánh dấu AS không khỏe chỉ vì số lượng `active:false` cao.

AS cũng có thể trả:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "client_id": "synthetic-dashboard",
  "exp": 1893456000
}
```

Kết quả `active:true` **chưa** đủ cho phép request; RS còn cần audience, expiration, scope/tenant/domain và sender proof nếu có.

### 3.2. Bảng phân loại ở đúng nơi phát sinh

| Nguồn | Kết quả | Phân loại telemetry | Quyết định |
| --- | --- | --- | --- |
| AS HTTP | 200 + `active:true`, JSON hợp lệ | `http_outcome=success`, `token_state=active` | Tiếp tục RS policy |
| AS HTTP | 200 + `active:false` | `http_outcome=success`, `token_state=inactive` | Deny token |
| AS HTTP | 200 + body không hợp lệ | `http_outcome=protocol_error` | Fail closed |
| AS HTTP | 401/403 của **RS caller** | `http_outcome=caller_auth_error` | Fail closed, incident |
| AS HTTP | 429 | `http_outcome=rate_limited` | Bounded retry / fail closed |
| AS HTTP | 500/502/503/504 | `http_outcome=server_error` | Bounded retry / fail closed |
| Transport | connect/read/pool timeout | `http_outcome=timeout`, `phase=...` | Fail closed nếu không có fresh policy |
| RS validator | AS active, wrong audience | `validation_decision=audience_denied` | Deny |
| RS validator | AS active, expired | `validation_decision=expired_denied` | Deny |
| RS authorization | AS active, scope thiếu | `authorization_decision=scope_denied` | 403 insufficient_scope |
| RS domain | ACL/tenant không cho phép | `authorization_decision=domain_denied` | 403/404 policy |
| Cache | Trusted revoke marker | `cache_decision=deny_hit` | Deny token ngay |

**AS HTTP 401** vì introspection credential sai không phải client-facing **401 `invalid_token`**. Nếu metrics gộp cả hai, hệ thống có thể bị đội vận hành chẩn đoán sai thành “mọi tokens hết hạn” và gây login/refresh storm.

### 3.3. Parser phải kiểm tra schema

Không phân loại:

```json
{"active": "true"}
```

là một token active. RFC 7662 yêu cầu `active` Boolean. Một response thiếu `active` hoặc JSON incomplete phải rơi vào `protocol_error`, không `success` hay `inactive`.

### 3.4. Không gắn lý do inactive mà AS không chứng minh

RFC 7662 `active:false` có thể do expired, revoked, unknown hoặc không authorized để xem. **Không** gắn `reason=revoked` chỉ từ `active:false` nếu AS không cung cấp trusted error/revocation reason. Metric nên dùng `token_state=inactive`, kết hợp các event AS khác khi được quyền.

### 3.5. “Không có AS response” là một trạng thái riêng

```text
as_response = none
cause = deadline_exceeded
token_state = unknown
final_authentication = failed_closed
```

Không tự tạo `token_state=inactive`, không cache negative vĩnh viễn, không trả principal.

## 4. Xây taxonomy và naming convention cho metrics

Thiết kế metric dựa vào câu hỏi vận hành, không dựa vào tên class nội bộ. Ví dụ Micrometer names:

| Micrometer metric | Type | Mục đích | Cardinality |
| --- | --- | --- | --- |
| `oauth.token.verification.requests` | Counter | Inbound token verification attempts | Thấp |
| `oauth.token.verification.decisions` | Counter | Verified/invalid/dependency_unknown | Thấp |
| `oauth.introspection.http.attempts` | Counter | Mỗi outbound HTTP attempt tới AS | Thấp |
| `oauth.introspection.http.duration` | Timer/histogram | Latency của outbound AS call | Thấp |
| `oauth.introspection.response` | Counter | JSON token state active/inactive/schema_error | Thấp |
| `oauth.introspection.validation` | Counter | Issuer/audience/exp/token-kind decisions | Thấp |
| `oauth.introspection.transport.failures` | Counter | Connect/TLS/read/pool/timeout categories | Thấp |
| `oauth.introspection.retry.attempts` | Counter | Additional attempts sau lần đầu | Thấp |
| `oauth.introspection.retry.exhausted` | Counter | Global deadline/retry budget exhausted | Thấp |
| `oauth.introspection.cache.lookup` | Counter | Hit/miss/deny/stale/error | Thấp |
| `oauth.introspection.cache.entry.ttl` | Distribution summary/histogram | TTL của verified positive entries | Thấp |
| `oauth.introspection.inflight` | Gauge | AS calls đang thực thi | Thấp |
| `oauth.introspection.pool.pending` | Gauge | Chờ lấy HTTP connection | Thấp |
| `oauth.introspection.circuit.state` | Gauge | Circuit CLOSED/OPEN/HALF_OPEN | Thấp |
| `oauth.resource.authorization` | Counter | Scope/tenant/domain decisions | Thấp |
| `oauth.revocation.events.applied` | Counter | Trusted revoke events đã durably apply | Thấp |
| `oauth.revocation.consumer.lag` | Gauge | Consumer lag/freshness | Vừa |
| `oauth.revocation.to.stable.deny` | Timer/histogram | AS commit đến stable deny | Thấp/vừa |
| `oauth.revocation.stale.allow.violations` | Counter | Test/synthetic phát hiện revoked token được allow | Thấp |

Đây là **tên đề xuất**, không phải auto-instrumentation mặc định. Trên Prometheus, Micrometer thường chuyển dấu chấm sang gạch dưới và thêm hậu tố tương ứng (ví dụ `oauth.introspection.http.attempts` Counter → `oauth_introspection_http_attempts_total`; Timer → `_seconds_count`, `_seconds_sum`, có thể `_seconds_bucket` khi bật histogram). **Kiểm tra output thật ở `/actuator/prometheus`**, không giả định một tên export ở mọi registry/version.

### 4.1. Counter, Timer, Histogram, Gauge khác nhau

- **Counter:** số sự kiện tích lũy, chỉ tăng; dùng `rate(...)` hoặc `increase(...)` trong PromQL.
- **Timer:** duration và count; Micrometer có count, sum, maximum tùy backend, có thể publish histogram.
- **Histogram:** các buckets tích lũy cho percentiles/SLIs từ nhiều replicas.
- **Gauge:** snapshot số kết nối in-flight, queue, consumer lag; không dùng counter để diễn tả số in-flight hiện tại.
- **DistributionSummary:** kích thước payload/TTL/queue size được quan sát; không tự biểu thị thời gian nếu không dùng units hợp lý.

### 4.2. Có hai latency cần đo

1. **AS HTTP attempt latency:** tính từ bắt đầu I/O attempt đến response/error/timeout của attempt đó.
2. **Resource Server authentication wall time:** từ khi nhận token đến lúc kết luận verified/denied/unknown, **bao gồm cache, queuing, retries và backoff**.

Không so p99 AS attempt = p99 của auth gate. Khi retry, authentication latency có thể dài gấp đôi dù AS HTTP attempt histogram không thay đổi nhiều.

### 4.3. Đếm đúng một lần per event

Một successful introspection có thể đồng thời:

- tăng `http.attempts{outcome=success}`;
- tăng `response{token_state=active}`;
- tăng `validation{decision=accepted}`;
- cuối cùng tăng `token.verification.decisions{decision=verified}`.

Đây là nhiều phép đo **có chủ đích**, không phải “bốn requests”. Tài liệu mỗi metric phải ghi rõ **denominator, owner, event time, labels và exclusions**.

## 5. Quy tắc thiết kế labels: bounded và không tiết lộ bí mật

### 5.1. Những labels thường hữu ích

| Label | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `issuer_alias` | `as-primary` | Configured AS, không phải URL client đưa |
| `resource_alias` | `orders` | Resource Server/audience logical group |
| `region` | `region-a` | Deployment region |
| `environment` | `prod` | Staging/prod |
| `outcome` | `success`, `timeout` | Taxonomy ổn định |
| `phase` | `connect`, `read`, `pool` | Timeout boundary |
| `token_state` | `active`, `inactive`, `unknown` | Protocol state, nếu đủ evidence |
| `decision` | `verified`, `invalid`, `dependency_unknown` | Final RS auth decision |
| `cache_result` | `hit_positive`, `miss`, `deny_hit` | Cache behavior |
| `tenant_tier` | `shared`, `dedicated` | Phân nhóm bounded |
| `http_status_class` | `2xx`, `4xx`, `5xx` | AS HTTP protocol outcome |
| `route_template` | `/api/orders/{id}` | Bounded path template |

**Chỉ dùng labels có tập giá trị cho phép/được giới hạn**, ưu tiên static aliases từ server config. Nếu multi-tenant có hàng chục nghìn tenant IDs, **không tự thêm tenant ID trực tiếp** làm label cho tất cả request metrics.

### 5.2. Labels tuyệt đối không nên có

```text
access_token="opq_live_secret"
refresh_token="rt_live_secret"
authorization_header="Bearer opq_live_secret"
introspection_client_secret="client_secret"
token_fingerprint="per_token_unique_hmac"
user_email="person@example.invalid"
subject_id="user-42"
order_id="ord-874910273"
tenant_id="arbitrary_external_user_input"
exception_message="raw error body containing token"
introspection_uri="https://host/path?token=..."
```

Ngay cả **HMAC token fingerprint** không phải plaintext vẫn có thể là identifier theo token có cardinality rất lớn và hỗ trợ correlation; không dùng làm Prometheus label hoặc public dashboard field.

### 5.3. Tính toán cardinality

Giả sử metrics có:

```text
issuer_alias = 5 values
region = 3 values
outcome = 8 values
phase = 6 values

Maximum combinations = 5 × 3 × 8 × 6 = 720 series
```

Con số 720 là **upper bound cho một metric khi mọi tổ hợp tồn tại**, chưa tính pods/instances, histogram buckets, status labels và metric variants. Một histogram 15 buckets có thể nhân thêm nhiều time series; 100.000 token labels làm bùng nổ cardinality.

### 5.4. Tenant-aware observability mà không lộ tenant IDs

Thay vì label tenant ID ở mọi request:

- Dùng `tenant_tier`/`shard_alias`/`region` để phát hiện noisy-neighbor.
- Dùng per-tenant rate-limits/quota metrics trong hệ analytics có ACL khi thực sự cần.
- Lưu chi tiết tenant trong **audit/event store phân quyền chặt**, có retention và access review, không mặc định trong Prometheus.
- Nếu business yêu cầu per-tenant SLO, cân nhắc allowlist cho số ít tenants có hợp đồng và kiểm soát chi phí/cardinality.

### 5.5. Label normalization

Không tạo label từ raw HTTP host/path, issuer URL do client gửi, `error_description` hay exception class tùy ý. Chuẩn hóa vào enum:

```text
outcome ∈ {success, inactive, protocol_error, timeout,
           rate_limited, caller_auth_error, server_error,
           network_error, policy_denied, other}
```

Không để attacker tạo hàng triệu label values bằng cách thay header `X-Tenant-Id`, dynamic scope hoặc bearer token.

## 6. Mô hình đo end-to-end: bốn quyết định độc lập

Định nghĩa **event tree**:

```text
Inbound Resource Server request
  ├── Bearer extraction: present/missing/malformed
  ├── Authentication: verified/invalid/dependency_unknown
  │   ├── cache lookup: positive/negative/deny/miss/error
  │   ├── HTTP AS attempts: 0..N
  │   ├── RFC7662 response: active/inactive/protocol_error
  │   └── token validation: accepted/audience/expiry/issuer/holder deny
  ├── OAuth authorization: scopes sufficient/insufficient
  ├── Domain authorization: tenant/object ACL allowed/denied
  └── Business operation: succeeded/failed/not reached
```

**Không nhầm scope với introspection result**: token `active:true` + `scope=orders.read` gửi POST cần `orders.write` là **introspection HTTP success** nhưng **authorization 403 insufficient_scope**.

### 6.1. Authentication outcome denominator

Nếu muốn tỷ lệ requests không xác minh được vì dependency:

\[
SLI_{\mathrm{auth\_dependency\_availability}}
=
1 -
\frac{N_{\mathrm{dependency\_unknown}}}
{N_{\mathrm{eligible\_auth\_attempts}}}.
\]

`eligible_auth_attempts` là requests có token cần validation theo policy; loại bỏ public endpoints nếu metric chỉ áp dụng auth-protected APIs. Negative tokens `active:false` là **kết luận hợp lệ** của cơ chế xác minh, dù request bị từ chối.

### 6.2. AS HTTP availability denominator

Tỷ lệ outbound AS attempts có response protocol/transport đáng tin:

\[
SLI_{\mathrm{AS\_HTTP}}
=
\frac{N_{\mathrm{successful\_protocol\_responses}}}
{N_{\mathrm{outbound\_AS\_attempts}}}.
\]

Nếu `active:false` hợp lệ, nó thuộc numerator; HTTP `200` malformed JSON thì **không** thuộc numerator. Phải tài liệu hóa loại HTTP errors nào được tính.

### 6.3. Security correctness không thể quy thành 2xx rate

Mục tiêu an toàn có thể đo qua **synthetic known-revoked probes**:

\[
SLI_{\mathrm{revoke\_enforcement}}
=
1-
\frac{N_{\mathrm{revoked\_token\_allowed}}}
{N_{\mathrm{synthetic\_revoked\_probes}}}.
\]

Chỉ số này đòi test harness đã biết **authoritative revoke commit point** và kiểm tra nhiều RS/regions. Không đo bằng việc đếm `active:false` từ AS đơn thuần.

### 6.4. Hiệu năng và bảo mật là hai dashboards liên quan

- **Performance:** p95/p99 latency, QPS, retries, queue, cache hit ratio.
- **Security:** issuer/audience deny, token invalid/revoked, deny marker, stale allow, event lag.
- **Availability:** dependency unknown, fail closed, 503, probe recovery.

Một hệ thống có thể cải thiện Performance nhưng xấu đi Security khi tăng TTL positive quá mức. SLO phải bảo vệ cả hai.

## 7. Spring Boot + Micrometer + Prometheus: lớp đo cơ sở

Spring Boot Actuator và Micrometer có thể cung cấp JVM, HTTP server/client và application meters. **Metrics riêng cho RFC 7662 token state không mặc nhiên tồn tại** chỉ vì đã cấu hình `spring.security.oauth2.resourceserver.opaquetoken`; cần custom instrumentation nơi có trusted outcome.

### 7.1. Các dependencies thường cần

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
</dependencies>
```

Snippet dành cho **Maven + Spring Boot dependency management**; không cố định version vì release thực tế khác nhau. Resource Server opaque support sử dụng Spring Security OAuth2 Resource Server machinery, nhưng dependency/version setup phải kiểm tra theo project.

### 7.2. Application configuration

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: orders-api
      environment: staging
```

**Cảnh báo:**

- Cấu hình hiển thị ở trên chỉ là ví dụ; endpoint `/actuator/prometheus` phải được **giới hạn truy cập** bằng network policy, mTLS/identity, ACL hoặc scraping topology. Không công khai metrics cho toàn Internet.
- `client-secret` là synthetic environment placeholder; không commit secret thật.
- Common tags phải bounded; đừng biến `tenant_id`, token hoặc user thành common tag.
- Không cấu hình metrics endpoint trả stack traces/config/secrets.

### 7.3. Xác nhận exporter hoạt động

Trong môi trường được phép, dùng monitoring stack scrape:

```text
GET /actuator/prometheus
Accept: text/plain

# HELP ...
# TYPE oauth_introspection_http_attempts_total counter
oauth_introspection_http_attempts_total{outcome="success",issuer_alias="as-primary",...} 42
```

Các dòng trên là **ví dụ format**, không phải output bảo đảm. Meters mới có thể chỉ xuất hiện sau khi được sử dụng; điều này cần tính trong startup tests/dashboards. Prometheus scrape thất bại **không được** làm RS bỏ xác thực token.

## 8. Thực thi instrumentation: decorator cho Servlet introspector

Một cách tương đối an toàn là **bao quanh `OpaqueTokenIntrospector` đáng tin** để đo wall-clock thời gian từ lúc gọi introspection delegate đến lúc được trả principal hoặc exception. Metric này là **verification delegate duration**, không đương nhiên là HTTP transport latency nếu delegate có cache/retry.

### 8.1. Java Micrometer wrapper

```java
package example.orders.metrics;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class InstrumentedOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final MeterRegistry registry;
    private final String issuerAlias;
    private final String resourceAlias;

    public InstrumentedOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            MeterRegistry registry,
            String issuerAlias,
            String resourceAlias
    ) {
        this.delegate = Objects.requireNonNull(delegate);
        this.registry = Objects.requireNonNull(registry);
        this.issuerAlias = Objects.requireNonNull(issuerAlias);
        this.resourceAlias = Objects.requireNonNull(resourceAlias);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";
        String errorClass = "unclassified";

        try {
            OAuth2AuthenticatedPrincipal principal =
                    delegate.introspect(token);
            outcome = "verified";
            errorClass = "none";
            return principal;
        } catch (BadOpaqueTokenException ex) {
            // The delegate classifies token invalidity.
            // Without HTTP-level metadata we cannot prove the
            // precise AS cause (revoked vs expired vs unknown).
            outcome = "invalid";
            errorClass = "bad_opaque_token";
            throw ex;
        } catch (RuntimeException ex) {
            // No token/secret/exception-message labels!
            // Transport-specific errors need separate typed
            // classification by the HTTP client boundary.
            outcome = "error";
            errorClass = "unclassified";
            throw ex;
        } finally {
            Timer timer = Timer
                .builder("oauth.introspection.verification.duration")
                .description("Opaque token verification delegate duration")
                .tag("issuer_alias", issuerAlias)
                .tag("resource_alias", resourceAlias)
                .tag("outcome", outcome)
                .tag("error_class", errorClass)
                .publishPercentileHistogram()
                .register(registry);

            sample.stop(timer);
        }
    }
}
```

**Đây là code component minh họa**: cần wiring bean/qualifier phù hợp và kiểm chứng Spring Security version. Đừng inject một bean `OpaqueTokenIntrospector` vào chính bean factory đang tạo wrapper làm circular dependency. Tạo trusted HTTP delegate rõ ràng rồi wrap.

### 8.2. Điều wrapper này làm được và không làm được

**Làm được:**

- Đo duration và outcome của delegate call.
- Không dùng raw token làm tag.
- Phân biệt một số exception types đã xác định.
- Có thể gắn issuer/resource aliases tĩnh từ server config.

**Chưa làm được:**

- Không biết **HTTP retries count** nếu chúng xảy ra bên trong delegate.
- Không biết AS HTTP 200 `active:false` hay expired/wrong audience chỉ từ `BadOpaqueTokenException`.
- Không biết connect/pool/read timeout phase nếu exception bị wrap.
- Không tự phân biệt cache hit và HTTP call nếu delegate chứa cache.
- Không đo route/method scope/tenant/domain authorization.
- Không bảo đảm dependency error được trả HTTP 503; cần test filter chain.
- Không đo revoke-to-deny chỉ bằng request latency.

Đừng gắn label `token_state=revoked` trong `catch BadOpaqueTokenException`; không có bằng chứng.

### 8.3. Để có HTTP-level metrics, instrument thêm tại outbound client

Ở HTTP client có thể biết:

```text
POST /introspect start
  → pool wait/connect/TLS/write/read
  → response code / exception
  → elapsed duration
```

Một outbound interceptor/observation có thể phát metric riêng `oauth.introspection.http.duration`, với tags **status class, error taxonomy, phase, issuer alias**. Phải bảo đảm:

- Token nằm trong POST form body không bị capture.
- Basic header/MTLS credentials không bị capture.
- URL label là fixed route template `/introspect`, không raw URI query.
- Redirects không chuyển credentials sang untrusted host.
- Retry mỗi attempt được đếm chính xác tại transport boundary.

### 8.4. Không đếm hai lần vì instrumentation chồng lớp

Nếu Micrometer HTTP client auto-observations và custom interceptor cùng phát `oauth.introspection.http.attempts`, số liệu sẽ nhân đôi. Có thể giữ cả built-in HTTP client metric và specialized introspection metric nhưng **tên, denominator và owner phải khác nhau**, hoặc quyết định một layer làm nguồn chính.

## 9. Spring WebFlux: reactive instrumentation và cancellation

Reactive Resource Server dùng `ReactiveOpaqueTokenIntrospector`. Instrumentation phải đo **mỗi subscription thực**, không đo thời điểm tạo `Mono` rồi kết thúc timer ngay.

### 9.1. Reactive decorator

```java
package example.orders.metrics;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

public final class InstrumentedReactiveIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    private final ReactiveOpaqueTokenIntrospector delegate;
    private final MeterRegistry registry;

    public InstrumentedReactiveIntrospector(
            ReactiveOpaqueTokenIntrospector delegate,
            MeterRegistry registry
    ) {
        this.delegate = delegate;
        this.registry = registry;
    }

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        return Mono.defer(() -> {
            Timer.Sample sample = Timer.start(registry);
            AtomicReference<String> outcome =
                new AtomicReference<>("cancelled");

            return delegate.introspect(token)
                .doOnNext(principal ->
                    outcome.set("verified"))
                .doOnError(error ->
                    outcome.set("error"))
                .doFinally(signal -> {
                    if (signal == SignalType.CANCEL) {
                        outcome.set("cancelled");
                    }
                    Timer timer = Timer
                        .builder("oauth.introspection.verification.duration")
                        .tag("execution", "reactive")
                        .tag("outcome", outcome.get())
                        .register(registry);
                    sample.stop(timer);
                });
        });
    }
}
```

**Giới hạn:** Một `Mono.empty()` (nếu delegate bất thường trả rỗng) sẽ có `outcome=cancelled` trong mẫu này do initial default; production phải thêm `doOnSuccess`/`SignalType.ON_COMPLETE` classification cho empty-completion và xác minh không coi “rỗng” là token valid. Vì mỗi subscriber có state riêng, `AtomicReference` không bị chia sẻ giữa requests.

### 9.2. Timeout operator có thể hiển thị như cancellation

Nếu outer pipeline gọi:

```java
delegate.introspect(token)
    .timeout(Duration.ofMillis(300))
```

thì upstream introspector có thể quan sát `SignalType.CANCEL` khi outer timeout xảy ra, trong khi bên ngoài thấy `TimeoutException`. **Không gắn “mọi cancel = user disconnect”**. Đặt một **outer authentication outcome metric** tại boundary biết nguyên nhân timeout, tách:

- Request cancelled by client.
- Upstream cancelled due to timeout.
- Authorization flow abandoned because gateway deadline.
- Retry cancelled because result already available.

### 9.3. Reactor context và labels

Không lấy tenant ID/issuer từ một `ThreadLocal` không được propagate. Dùng immutable trusted context/Reactor Context, nhưng cũng phải **được xác minh từ AS/route registry** trước khi dùng làm security attribution. Không để client gửi header gây metric cardinality hoặc đổi issuer.

### 9.4. Không `block()` trong metrics callback

Một `doFinally` hay `doOnEach` không nên ghi synchronous audit DB/remote HTTP hoặc Redis blocking operations trên event loop chỉ để phát metrics. Dùng Micrometer local meter registry/OTel SDK được cấu hình đúng; kiểm soát exporter queues/batching riêng.

## 10. Bộ metrics cache: đo “fresh verified” chứ không chỉ hit ratio

Một RS có thể có L1 in-memory, L2 Redis và trusted deny overlay:

```mermaid
flowchart LR
    IN["Inbound Bearer request"] --> L1{"L1 positive cache"}
    L1 -->|"hit fresh"| DENY["Trusted deny lookup"]
    L1 -->|"miss/expired"| L2{"L2 Redis"}
    L2 -->|"hit fresh"| DENY
    L2 -->|"miss"| AS["RFC 7662 AS introspection"]
    AS --> DENY
    DENY -->|"deny marker"| BLOCK["Reject token"]
    DENY -->|"allowed"| POLICY["Audience/scope/domain policy"]
```

### 10.1. Cache events phải có định nghĩa rõ

| `cache_result` | Ý nghĩa |
| --- | --- |
| `hit_positive_fresh` | Có verified active metadata và còn absolute TTL |
| `hit_negative_fresh` | Có trusted `active:false` state còn TTL |
| `hit_deny` | Trusted revoke marker/generation áp dụng |
| `miss` | Không có entry |
| `expired` | Entry tồn tại nhưng quá freshness bound |
| `bypass` | Không dùng cache vì lag/breaker/security policy |
| `error` | Cache/Redis unavailable hoặc failed trusted lookup |
| `stale_write_blocked` | Late active response không thể ghi vì revoke fence |

Không có label `hit_positive_stale_allowed` nếu security policy không cho phép; nếu ứng dụng có ngoại lệ thật, cần metric và review riêng, không chôn trong “hit”.

### 10.2. Ba tỷ lệ khác nhau

**Cache positive hit ratio:**

\[
H_{\mathrm{positive}} =
\frac{N_{\mathrm{fresh\ positive\ hits}}}
{N_{\mathrm{cache\ lookups}}}.
\]

**AS avoidance ratio:** tỷ lệ authentication requests không cần outbound AS call (do fresh cache/deny etc.):

\[
A_{\mathrm{AS}} =
\frac{N_{\mathrm{auth\ attempts\ with\ zero\ AS\ calls}}}
{N_{\mathrm{eligible\ auth\ attempts}}}.
\]

**Stale rejection ratio:** đo số expired entries bị loại, **không phải lỗi hệ thống**:

\[
R_{\mathrm{stale}} =
\frac{N_{\mathrm{expired\ entries\ rejected}}}
{N_{\mathrm{cache\ lookups}}}.
\]

Mỗi metric có denominator riêng. Ví dụ `hit_deny` là một quyết định auth an toàn nhưng không phải positive hit.

### 10.3. Không dùng sliding positive TTL

Với AS `exp`:

\[
TTL_{\mathrm{positive}} =
\max(0,\min(TTL_{\max},exp-now-\mathrm{skew})).
\]

RFC 7662 không buộc AS phải trả `exp`. Nếu thiếu, dùng bounded TTL theo AS–RS contract hoặc không positive-cache. **Không refresh absolute TTL mỗi lần cache hit**: token revoked có thể được chấp nhận lâu vô hạn nếu attacker tiếp tục gọi API.

### 10.4. Cache hit ratio cao không đủ để khẳng định đúng bảo mật

Một lỗi nguy hiểm:

```text
AS revokes token T.
L1 cache still has active=true for T.
Every attacker request refreshes TTL.
Cache hit ratio = 99.9%.
AS QPS drops.
Security outcome = violated.
```

Phải theo dõi trusted revoke markers, event lag, stale revalidation và **revoke-to-deny**, không tối ưu dashboard chỉ theo hit ratio.

### 10.5. Cache key context và telemetry

Một cache key đúng có thể bao gồm:

```text
trusted_issuer
verified/candidate_tenant_context
resource_audience
introspection_caller_profile
HMAC-SHA256(cache_secret, raw_token)
```

HMAC digest giảm rủi ro lưu raw token, nhưng **không** dùng fingerprint làm metric label, log field không kiểm soát hoặc span name. Metrics chỉ dùng `cache_tier=L1/L2`, `result`, `issuer_alias`, `resource_alias` và số ít bounded context.

### 10.6. Negative cache không đồng nghĩa dependency cache

AS `active:false` có thể được negative-cache theo policy; **AS timeout/503/401 caller credentials không được negative-cache thành token inactive**. Metric nên tách:

```text
cache_result=hit_negative_fresh
dependency_result=timeout
dependency_result=caller_auth_error
```

Không có phép suy `timeout → token_state=revoked`.

## 11. Revocation metrics: đo thời gian *stable deny* trên toàn hệ thống

Một opaque access token có thể bị thu hồi theo **RFC 7009**. AS biết trạng thái authoritative, nhưng RS/gateway có thể giữ cache active. Event bus có thể thông báo revoke, song **event received không đồng nghĩa request đã bị deny**.

### 11.1. Sơ đồ sự kiện

```mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant DB as AS token state
    participant BUS as Trusted event bus
    participant RS1 as Orders RS
    participant RS2 as Billing RS
    participant P as Synthetic probe

    AS->>DB: Commit T=REVOKED
    AS->>BUS: Publish revoke event
    BUS->>RS1: Apply deny marker and evict
    BUS-->>RS2: Event delayed
    P->>RS1: Request with synthetic T
    RS1-->>P: DENY
    P->>RS2: Request with synthetic T
    RS2-->>P: ALLOW (violation until denied)
    BUS->>RS2: Apply deny
    P->>RS2: Request with T
    RS2-->>P: DENY stably
```

### 11.2. Những thời điểm cần đo

| Thời điểm | Ý nghĩa |
| --- | --- |
| `t_as_commit` | AS ghi state authoritative inactive |
| `t_outbox_published` | Trusted revoke event được publish |
| `t_consumer_received` | Consumer group nhận event |
| `t_deny_applied` | Deny state được durably applied |
| `t_first_denied` | Một probe đầu tiên nhận DENY |
| `t_stable_denied` | Mọi thử nghiệm liên tục sau đó DENY qua các paths relevant |

Từ đó:

\[
L_{\mathrm{publish}}=t_{\mathrm{outbox\ published}}-t_{\mathrm{as\ commit}}
\]

\[
L_{\mathrm{apply}}=t_{\mathrm{deny\ applied}}-t_{\mathrm{as\ commit}}
\]

\[
L_{\mathrm{stable\ deny}}=
t_{\mathrm{stable\ denied}}-t_{\mathrm{as\ commit}}.
\]

**Không nhầm `first deny` với `stable deny`:** response `active:true` cũ có thể tới muộn và ghi lại cache sau eviction nếu thiếu atomic fencing.

### 11.3. Đo bằng synthetic token probes

Một orchestrator được ủy quyền:

```text
1. AS issues a synthetic token T with intended aud/scopes.
2. Confirm T works at each intended RS path/region.
3. AS revokes T; capture authoritative commit point.
4. Probe every relevant RS/gateway endpoint repeatedly.
5. Record every ALLOW after revoke as violation.
6. Find first and stable deny times per path/region.
7. Compute system-wide max/p95/p99 latency and violations.
8. Do not expose raw T in metrics/logs/results.
```

Một cache metric `deny_marker_hit` không tự chứng minh các requests khác không bypass filter chain hoặc một region chưa áp state. **Synthetic probing** là evidence mạnh hơn cho end-to-end security.

### 11.4. Clock skew và measurement

Wall clocks giữa AS và RS có thể lệch: thời gian tính từ logs có thể âm. Dùng synchronized clocks/central capture và monotonic durations khi hợp lý. State versions và fencing là thiết kế consistency; **không chỉ so timestamps nhận events** để quyết định token revoked.

### 11.5. Event metrics nên có boundaries

```text
oauth.revocation.events.published
oauth.revocation.events.received
oauth.revocation.events.applied
oauth.revocation.consumer.lag
oauth.revocation.stale.write.blocked
oauth.revocation.stale.allow.violations
oauth.revocation.to.stable.deny
```

Chỉ ghi event applied khi deny đã được **durably applied**; Kafka offset ack trước apply có thể gây mất revocation nếu consumer crash. Theo dõi lag per partition/consumer group bằng **bounded labels**, không dùng raw token reference.

### 11.6. Mất event/Redis không làm metric tốt hơn

Nếu Redis deny store mất marker do eviction/failover, cache hit ratio vẫn có thể cao. Cần alert `deny_store_unavailable`, `revoke_event_gap`, `consumer_lag_threshold_exceeded`, `cache_namespace_untrusted`. Khi event channel untrusted, hệ thống phải bypass/revalidate hoặc fail closed theo policy; **không im lặng cho phép stale cache** để giữ tỷ lệ 2xx.

---

## 12. AS-side metrics: hai phía của một lời gọi introspection

Resource Server biết outbound HTTP attempt đã chờ bao lâu, nhưng **Authorization Server** mới có thể biết vì sao request chậm trong nội bộ: AS caller authentication, token store lookup, HMAC/KMS operations, DB locks, tenant shard routing và policy evaluation.

### 12.1. Những chỉ số nên có ở AS

| AS-side metric | Đơn vị/type | Ý nghĩa |
| --- | --- | --- |
| `as.introspection.requests` | Counter | Inbound `/introspect` calls |
| `as.introspection.duration` | Timer | End-to-end AS handler latency |
| `as.introspection.caller.authentication` | Counter | RS caller verified/rejected |
| `as.introspection.token.lookup.duration` | Timer | Token store lookup latency |
| `as.introspection.token.lookup.result` | Counter | Found/not_found/denied_store_error |
| `as.introspection.response.token_state` | Counter | Active/inactive decision |
| `as.introspection.db.pool.pending` | Gauge | DB pool queue |
| `as.introspection.db.query.errors` | Counter | DB errors |
| `as.introspection.kms.duration` | Timer | Per-tenant key/decrypt latency, if applicable |
| `as.introspection.rate.limit.denied` | Counter | Caller/tenant/global quota rejects |
| `as.introspection.client.auth.failures` | Counter | Introspection client credential failures |
| `as.introspection.tenant.routing.errors` | Counter | Untrusted/missing/invalid routing |
| `as.introspection.response.bytes` | Summary | Payload size without content |
| `as.token.revocation.committed` | Counter | Authoritative token/grant revocations |

Không tạo tất cả metrics nếu quá đắt: chọn dựa trên threat model, service latency budget và troubleshooting questions. AS instrumentation không được làm token store lookup/cryptographic verification chậm đáng kể.

### 12.2. So RS và AS latency để khoanh vùng

Ví dụ:

```text
Orders RS outbound AS p99 = 600ms
AS handler p99             =  60ms

Possible gaps:
  DNS, TLS handshake, connection pool,
  network, proxy retries, queue or response streaming.
```

Ngược lại:

```text
Orders RS outbound AS p99 = 600ms
AS handler p99             = 560ms

Investigate:
  AS database/KMS/authentication/tenant lookup,
  AS process saturation, rate limiting.
```

Không trừ p99 của hai distributions để kết luận chính xác “network p99 = 40ms”: **p99(a) – p99(b) không phải p99(a – b)**. Cần request-level paired traces hoặc histograms có context nếu muốn phân tích từng phase.

### 12.3. Dùng metric bounded để bảo vệ AS caller secrets

AS có thể định danh caller theo `client_id`. Nếu số lượng OAuth clients rất lớn, không nên dùng raw `client_id` làm Prometheus label cho mỗi request. Dùng `caller_tier`, `caller_service_alias` hay tập bounded service IDs; chi tiết client cụ thể lưu audit store có ACL.

### 12.4. AS `active:false` có thể do không nhìn thấy token

Một caller không được quyền introspect token ngoài tenant/resource có thể nhận `active:false` theo AS policy. Đừng tự kết luận “token revoked”. AS internal metrics có thể phân loại riêng **lookup_not_visible** hoặc **policy_denied** nếu an toàn, nhưng public AS response không phải tiết lộ khác biệt đó.

### 12.5. Không dùng token value cho AS cache hit analysis

Khi AS có DB token store và cache, đo lookup by stage:

```text
token_locator_cache: hit/miss
tenant_token_shard_lookup: hit/miss/error
token_state: active/inactive
caller_authorized: true/false
```

Không log database row chứa bearer secret hoặc token digest công khai. HMAC lookup token có thể giúp hạn chế raw token storage, nhưng digest vẫn cần bảo vệ.

## 13. Distributed tracing: nhìn chuỗi gọi mà không phát tán token

Metrics rất tốt cho trends, nhưng để điều tra “tại sao p99 tăng ở region B” thường cần traces.

### 13.1. Span hierarchy

```text
HTTP SERVER span: POST /api/orders
  ├─ application auth span: oauth.token.verify
  │  ├─ cache span: oauth.introspection.cache.lookup
  │  ├─ HTTP CLIENT span: POST /oauth2/introspect
  │  │  └─ AS SERVER span: POST /oauth2/introspect
  │  │      ├─ AS caller authentication
  │  │      ├─ AS token store lookup
  │  │      └─ AS active decision
  │  ├─ token metadata validation
  │  └─ scope/resource authorization
  └─ domain operation: orders.create
```

Không cần tạo một span cho mọi scalar check nếu overhead lớn. Giữ spans quan trọng: auth gate, AS attempt, cache, critical dependency, business operation. Tracing có thể sampled; metrics nên duy trì counts độc lập sampling.

### 13.2. Safe span attributes

```text
oauth.resource.alias = "orders"
oauth.issuer.alias = "as-primary"
oauth.introspection.outcome = "timeout"
oauth.introspection.phase = "response_headers"
oauth.introspection.attempt = 2
oauth.cache.result = "miss"
oauth.authorization.decision = "not_reached"
deployment.region = "region-b"
```

Đây là **custom semantic attributes minh họa**, không tuyên bố chúng đã được chuẩn hóa trong OpenTelemetry Semantic Conventions. Nên dùng semantic conventions chuẩn khi có, phần mở rộng riêng phải document.

### 13.3. Tuyệt đối không capture bearer token vào spans

Không bao giờ xuất:

```text
http.request.header.authorization = "Bearer opq_SECRET"
http.request.body = "token=opq_SECRET"
oauth.token = "opq_SECRET"
oauth.client_secret = "secret"
url.full = "https://auth.example/introspect?token=opq_SECRET"
```

OpenTelemetry instrumentation có thể mặc định **không** capture body/headers nhưng một số cấu hình/custom interceptors có thể bật. Phải audit exporters, HTTP header capture options, log enrichers và error attributes. **Chỉ cung cấp allowlist safe attributes**, không chỉ redact ở dashboard trong khi collector đã lưu raw secrets.

### 13.4. Trace context propagation tới AS

Một RS có thể propagate W3C Trace Context headers `traceparent`/`tracestate` đến AS theo policy để ghép trace. Cần bảo đảm:

- Propagation qua TLS/trusted AS endpoint.
- Không chứa raw tokens/PII trong baggage.
- Không cho client tùy ý ghi trace attributes được tin làm issuer/tenant authorization.
- Tracing context **không phải credential** và không thay AS caller authentication.
- AS và RS có thể thuộc các tổ chức khác nhau; chỉ propagate theo trust/privacy agreement.
- Sampling phù hợp để không làm lộ tenant identity trong cross-organization traces.

### 13.5. Correlate retry attempts

Một inbound auth request có thể gọi AS hai lần. Cần một trace chứa **hai client spans** với bounded attempt number; đừng tạo hai root request traces không liên kết nếu muốn tính root cause. Nhưng **traces thường sampled**: không dùng số spans sampled để thay Counter tất cả attempts.

### 13.6. Cancellation vs timeout trong tracing

Reactive source có thể phát cancellation khi outer timeout; nếu chỉ xem `SignalType.CANCEL`, span có thể ghi “client cancelled” dù nguyên nhân là AS read timeout. Outer auth span phải ghi đúng classification; mối quan hệ giữa inner cancellation và outer deadline được giải thích bằng trace event/metric mà không log exception message chứa sensitive payload.

## 14. Logs, audit và Metrics: ba nguồn chứng cứ với retention khác nhau

### 14.1. Metrics

- Dùng cho aggregates, SLOs, trends, thresholds.
- Labels bounded, không có per-token identity.
- Retention và cardinality phải quản lý.
- Không đủ để điều tra một token có được revoke sai hay không.

### 14.2. Structured diagnostic logs

- Dùng để điều tra request failures theo trace ID và error category.
- Có thể lưu safe issuer/resource alias, route template, AS status class, retry count.
- Không echo Authorization header, form body, Basic secret, subject email, token reference nếu không được phép.
- Sampling/retention riêng, log debug production cần review.

### 14.3. Security audit events

- Dùng cho hành động nhạy cảm: revoke grant, credential rotation, đổi tenant policy, break-glass.
- Có access control/retention/tamper-evidence chặt hơn logs thường.
- Có thể chứa **safe non-bearer token reference** do AS quản lý (đã đánh giá privacy) để correlate revocation.
- Không nên lấy raw bearer token làm identifier audit chỉ vì dễ tìm.

### 14.4. Ví dụ structured log an toàn

```json
{
  "event": "oauth.introspection.dependency_failure",
  "service": "orders-api",
  "issuerAlias": "as-primary",
  "resourceAlias": "orders",
  "region": "region-b",
  "phase": "read",
  "category": "timeout",
  "attemptCount": 2,
  "latencyMs": 704,
  "finalDecision": "FAIL_CLOSED",
  "httpResponseStatus": 503,
  "traceId": "synthetic-trace-42",
  "rawAccessToken": "REDACTED",
  "introspectionClientSecret": "REDACTED"
}
```

Đây là record synthetic, không khuyến khích thực tế thêm cả key `rawAccessToken` vào logs chỉ để ghi `REDACTED`. Tốt nhất **không serialize field nhạy cảm từ đầu**, vì một nhánh exception/error logger có thể quên redact.

### 14.5. Error messages là dữ liệu không tin cậy

Không gắn:

```text
exception.message = "POST https://auth?token=... failed"
```

vào label/spans/logs. Một số client exceptions chứa URI, response body, headers. Chỉ log **typed error enum**; chi tiết được kiểm soát tại secure diagnostic pipeline nếu bắt buộc.

### 14.6. Audit chuỗi revocation

Ví dụ record:

```json
{
  "eventId": "synthetic-revoke-evt-18",
  "issuerAlias": "as-primary",
  "tokenReferenceAlias": "synthetic-tokref-7",
  "scope": "one_access_token",
  "asCommittedAt": "2030-01-01T10:00:00Z",
  "resource": "orders",
  "region": "region-a",
  "appliedAt": "2030-01-01T10:00:01Z",
  "outcome": "DENIED"
}
```

Không xem việc RS nhận/ghi một audit event là bằng chứng token đã bị deny trên **mọi** paths. Kết hợp synthetic probes và authoritative AS state.

## 15. Prometheus: cách viết truy vấn không đánh đồng denominators

Các truy vấn dưới đây giả định Micrometer export đúng metric names/tags đã định nghĩa ở các phần trước. **Kiểm tra `/actuator/prometheus` và label names thật**; ví dụ PromQL không tự động hoạt động nếu app chưa instrument hoặc histogram chưa bật.

### 15.1. Introspection HTTP attempt rate

```promql
sum by (issuer_alias, resource_alias) (
  rate(oauth_introspection_http_attempts_total[5m])
)
```

Đây là **AS HTTP attempts/s**, có thể lớn hơn auth requests/s vì retry. Không phải token issuance rate hay user login rate.

### 15.2. AS dependency failure ratio

```promql
sum(
  rate(oauth_introspection_http_attempts_total{
    outcome=~"timeout|network_error|server_error|rate_limited|protocol_error"
  }[5m])
)
/
clamp_min(
  sum(rate(oauth_introspection_http_attempts_total[5m])),
  1
)
```

Đây là **failure ratio theo outbound HTTP attempts**. Việc tính `protocol_error` là AS dependency failure là một lựa chọn hợp lý nhưng cần document; **caller_auth_error** có thể report riêng thay vì trộn vào server reliability SLO.

### 15.3. Inactive token ratio không phải AS availability

```promql
sum(rate(oauth_introspection_response_total{
  token_state="inactive"
}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_response_total{
    token_state=~"active|inactive"
  }[5m])),
  1
)
```

Tỷ lệ này tăng có thể là token expiration/revoke, client bugs hoặc token spraying. Không alert “AS down” chỉ vì inactive tăng.

### 15.4. P99 AS HTTP latency theo issuer/region

Nếu `Timer.publishPercentileHistogram` đã tạo buckets:

```promql
histogram_quantile(
  0.99,
  sum by (le, issuer_alias, region) (
    rate(oauth_introspection_http_duration_seconds_bucket[5m])
  )
)
```

**Sử dụng histogram aggregation** giữa replicas, không trung bình các p99 của từng pod. Cẩn thận khi histogram chứa cả error/timeout durations: muốn đo **successful AS response latency**, nên có bounded `outcome` label và lọc theo SLI.

### 15.5. P95 latency của requests được AS trả success

```promql
histogram_quantile(
  0.95,
  sum by (le, resource_alias) (
    rate(oauth_introspection_http_duration_seconds_bucket{
      outcome="success"
    }[10m])
  )
)
```

Nếu metric không có `outcome` label, truy vấn không trả kết quả. Không nên thêm raw token label chỉ để debug một slow request; dùng traces có redaction.

### 15.6. Cache fresh positive hit ratio

```promql
sum(rate(oauth_introspection_cache_lookup_total{
  cache_result="hit_positive_fresh"
}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_cache_lookup_total[5m])),
  1
)
```

**Denominator là cache lookups**, không phải HTTP attempts. Nếu L1 và L2 đều tăng một counter `cache.lookup` trong cùng request, cần lựa chọn level/phase label hoặc một metric **request-level cache outcome** để không tính sai.

### 15.7. Auth decision fail-closed do dependency

```promql
sum(rate(oauth_token_verification_decisions_total{
  decision="dependency_unknown"
}[5m]))
/
clamp_min(
  sum(rate(oauth_token_verification_decisions_total[5m])),
  1
)
```

Đây là tỷ lệ **final token verification decisions**, khác với per-attempt AS timeout ratio. Cần tránh đưa requests thiếu/malformed Bearer hoặc public endpoint vào denominator nếu SLO định nghĩa chỉ cho requests có token hợp lệ về input syntax.

### 15.8. Caller credential failures

```promql
sum by (issuer_alias, resource_alias) (
  increase(oauth_introspection_http_attempts_total{
    outcome="caller_auth_error"
  }[10m])
)
```

Khi counter lớn hơn 0 sau secret rotation có thể cần kiểm tra nhanh; nhưng điều kiện alert nên tính traffic volume, deployment state và việc AS có thực sự trả 401/403 hay không.

### 15.9. Retry amplification

```promql
sum(rate(oauth_introspection_http_attempts_total[5m]))
/
clamp_min(
  sum(rate(oauth_token_verification_requests_total{
    source="inbound"
  }[5m])),
  1
)
```

Cần hiểu metric này **có thể thấp hơn 1** khi cache hit cao, và **có thể trên 1** khi retries nhiều. Không gọi giá trị này là “retries per request” nếu chưa trừ cache/no-call hoặc join theo request. Nó là **AS attempts / eligible authentication requests**. Label `source=inbound` chỉ có nếu team đã khai báo.

### 15.10. Đo trực tiếp additional retries

```promql
sum by (issuer_alias) (
  rate(oauth_introspection_retry_attempts_total[5m])
)
```

Với Counter được tăng **chỉ ở attempt thứ hai trở đi**, metric này đo additional attempts/s và giúp phát hiện retry storm.

### 15.11. In-flight requests

```promql
sum by (issuer_alias, resource_alias) (
  oauth_introspection_inflight
)
```

Gauge name phụ thuộc registry/exporter. Đo cao kéo dài kèm latency và timeouts cho thấy pool/AS concurrency saturation.

### 15.12. Security redline: stale token allow violations

```promql
sum(
  increase(oauth_revocation_stale_allow_violations_total[15m])
)
```

Counter này chỉ có ý nghĩa nếu được tạo bởi **trusted synthetic probes hoặc security test harness**. Đừng gắn mọi HTTP 200 vào “stale token allow”; chỉ biết vi phạm khi token đã authoritative revoked, request target đúng và probe đủ tin cậy.

### 15.13. Consumer lag

```promql
max by (issuer_alias, region) (
  oauth_revocation_consumer_lag_seconds
)
```

Nếu record lag bằng Kafka offset count thay vì seconds, đổi tên/unit; đừng đặt `_seconds` cho số offsets. Một heartbeat consumer thành công không đủ: cần **per partition lag/gap**.

### 15.14. Những bẫy PromQL

- Counter reset khi process restart: dùng `rate`/`increase`, không trừ raw counters của hai pods.
- Low traffic: `rate` có thể không ổn định; dùng longer windows/min-volume gating.
- Histograms cần buckets có cùng boundary trước khi aggregate.
- Prometheus timeouts/scrape gaps không phải bằng chứng AS outage.
- Missing series có thể do **meter chưa register**, không phải số 0.
- Metrics sampled? Built-in Counter thường không sampled như traces; nếu app sampling counters, SLO calculation sai.
- Một series label `status="200"` không phân biệt `active:true` và `active:false`.

## 16. SLI/SLO: đặt mục tiêu đo đúng thứ người dùng cảm nhận

Các con số dưới đây là **ví dụ cho workshop**, không phải khuyến nghị mặc định hoặc cam kết sản phẩm.

### 16.1. AS availability SLI

```text
Eligible requests: outbound introspection calls made by trusted RS.
Successful protocol outcome:
  response received, valid RFC 7662 JSON,
  caller authenticated, no transport/server/protocol failure.

Active=true and active=false both count as successful protocol outcome.
```

SLO giả định:

```text
AS introspection protocol availability >= 99.9%
over rolling 30 days, excluding approved maintenance if contract permits.
```

Các AS caller 401 do secret sai có thể là một category **operational correctness** riêng nhưng vẫn ảnh hưởng user; đừng loại khỏi user-facing auth availability SLO chỉ để giữ số đẹp.

### 16.2. Authentication user-facing availability SLI

```text
Eligible authentication attempts:
  presented bearer token can be parsed for verification.

Failure due to dependency_unknown:
  AS timeout, AS 5xx, unavailable deny store, AS caller auth error, etc.

Exclude:
  known invalid/revoked tokens as security-correct denials.
```

SLO giả định:

```text
<= 0.1% of eligible auth attempts fail closed
due to unverified dependency state per 30 days.
```

**Không loại AS outage khỏi SLO chỉ vì fail closed là hành vi an toàn.** Availability vẫn giảm, cần có error budget và resilience improvements không làm suy yếu security.

### 16.3. Latency SLI

```text
P95 verified auth gate latency: <= 120ms
P99 verified auth gate latency: <= 450ms
```

Ví dụ chỉ có giá trị với test/load profile cụ thể, region và cache policy. Khi nhiều requests fail nhanh do circuit OPEN, average latency có thể giảm trong khi availability sụp. Vì vậy latency SLI phải song hành với success/availability SLI.

### 16.4. Revocation security SLO

Một yêu cầu có thể:

```text
95% synthetic revocations stable-denied across intended RS paths
within 3 seconds of AS authoritative commit.

100% synthetic probes must not ALLOW after the
defined maximum revocation enforcement bound.
```

Đây là **ví dụ**; security requirement thực có thể chặt hơn. Nếu kiến trúc chỉ dùng positive TTL 30s không có online revalidation/deny overlay, không thể cam kết stable deny dưới 3s chỉ bằng dashboard.

### 16.5. Tỷ lệ tấn công không phải availability error

Một đợt token spraying làm `active:false` tăng từ 1% lên 40%. Nếu AS vẫn xử lý đúng và nhanh, đó có thể là **security abuse indicator**, không phải AS SLO violation. Đưa nó vào security/threat dashboard riêng.

### 16.6. Error budget và burn rate

Với SLO 99,9%, error budget là 0,1% eligible events trong window định nghĩa. Cảnh báo **multi-window burn rate** giúp tránh alert noise do traffic thấp. Nhưng metric security như “revoked token được ALLOW” có thể là **zero-tolerance incident trigger**, không chờ 30-day availability budget.

### 16.7. Không lấy AS p99 làm token correctness SLO

AS p99 đẹp không bảo đảm:

- audience check được áp;
- cache TTL ≤ exp;
- trusted revoke events đã đến tất cả RS;
- tenant/object ACL đúng;
- no stale active responses;
- DPoP/mTLS proof đúng.

SLIs cần bao cả **behavior after AS response**, không chỉ AS performance.

## 17. Alerting: cảnh báo đúng nguyên nhân, tránh alert fatigue

### 17.1. Thang cảnh báo

| Mức | Tín hiệu | Gợi ý phản ứng |
| --- | --- | --- |
| Critical Security | Synthetic revoked token được ALLOW | Incident response ngay |
| Critical Security | Sai audience/tenant principal được cấp quyền | Khoanh vùng và fail closed |
| High | Revoke consumer gap làm cache untrusted | Bypass cache/fail closed và khôi phục event |
| High | Caller auth 401/403 sau secret rotation | Kiểm tra deployment/credentials |
| High | Auth dependency_unknown tăng sustained | Điều tra AS/network/Redis |
| High | AS p99 vượt budget kèm 5xx/timeouts | Incident dependency |
| Medium | Retry amplification tăng cùng AS latency | Rate limits/bulkhead |
| Medium | Pool pending/inflight tăng kéo dài | Kiểm tra leaks/AS slow |
| Medium | Cache hit ratio giảm đột ngột | Capacity/load tuning, không tự nới TTL |
| Informational | Inactive tokens tăng, AS healthy | Phân tích expiration/revoke/token spraying |

**Đừng alert Critical chỉ vì tất cả token `active:false`**. Có thể một revoked token được từ chối đúng là thành công về bảo mật.

### 17.2. Alert rule minh họa — dependency failures

```yaml
groups:
  - name: opaque-introspection
    rules:
      - alert: IntrospectionDependencyFailureRateHigh
        expr: |
          (
            sum(rate(oauth_introspection_http_attempts_total{
              outcome=~"timeout|network_error|server_error|protocol_error"
            }[10m]))
            /
            clamp_min(
              sum(rate(oauth_introspection_http_attempts_total[10m])),
              1
            )
          ) > 0.02
          and
          sum(rate(oauth_introspection_http_attempts_total[10m])) > 5
        for: 10m
        labels:
          severity: high
        annotations:
          summary: "Introspection dependency errors sustained"
```

Rule trên là **ví dụ**: 2%/10 phút, traffic threshold 5 attempts/s, hold 10 phút, không phải ngưỡng production chuẩn. Đo theo issuer/region riêng khi có nhu cầu; một aggregation toàn cục có thể che giấu AS ở một region bị lỗi.

### 17.3. Alert — caller credential errors

```yaml
- alert: IntrospectionCallerAuthenticationFailures
  expr: |
    sum(increase(oauth_introspection_http_attempts_total{
      outcome="caller_auth_error"
    }[5m])) > 10
  for: 2m
  labels:
    severity: high
```

Khi ít traffic, một số ít lỗi caller auth vẫn đáng quan tâm. Kết hợp deployment/rotation events, percent affected services và AS HTTP 401/403 để giảm nhiễu. **Không hiển thị client secret trong annotation**.

### 17.4. Alert — revocation stale allow

```yaml
- alert: RevokedOpaqueTokenAllowed
  expr: |
    sum(increase(oauth_revocation_stale_allow_violations_total[5m])) > 0
  for: 0m
  labels:
    severity: critical
```

Chỉ tạo rule nếu nguồn counter là **trusted synthetic probe** với no false positives và có runbook. Sự kiện “token revoked bị ALLOW” có thể yêu cầu phản ứng khẩn, nhưng một exporter duplicate/scrape artifact cũng cần đối chiếu bằng audit/probes.

### 17.5. Alert — auth dependency unknown

```yaml
- alert: OpaqueAuthenticationFailClosedSpike
  expr: |
    sum(rate(oauth_token_verification_decisions_total{
      decision="dependency_unknown"
    }[5m]))
    /
    clamp_min(
      sum(rate(oauth_token_verification_decisions_total[5m])),
      1
    ) > 0.01
  for: 5m
  labels:
    severity: high
```

Lỗi “fail closed” đúng security nhưng ảnh hưởng availability, cần điều tra. Không “sửa alert” bằng `permitAll`/stale accept.

### 17.6. Burn-rate nhiều windows

Một approach production có thể dùng:

- Cửa sổ 5–15 phút: bắt incident lớn nhanh.
- Cửa sổ 1–6 giờ: xác nhận burn kéo dài.
- Cửa sổ nhiều ngày: theo dõi error budget.
- Security redline: alert ngay khi synthetic revoked token được allow.

Không để exact threshold là một constant không được đánh giá theo lưu lượng từng issuer/region/tenant tier.

## 18. Dashboard Grafana: có câu chuyện điều tra, không chỉ nhiều panel

Một dashboard tốt phân tách **tín hiệu người dùng thấy**, **AS dependency**, **cache**, **revocation**, **security**.

### 18.1. Hàng đầu — sức khỏe tổng thể

| Panel | Đơn vị | Câu hỏi |
| --- | --- | --- |
| Inbound Bearer auth attempts/s | req/s | Bao nhiêu requests yêu cầu token validation? |
| Final auth decisions | stacked rate | Verified, invalid, dependency_unknown? |
| Auth dependency failure ratio | % | Bao nhiêu requests không xác minh được vì AS/cache? |
| Auth gate latency p95/p99 | seconds | Người dùng chờ auth bao lâu? |
| Client HTTP 401/403/503 rate | req/s | Failures tại public API? |
| Active AS HTTP attempts/s | req/s | Retry/caching đang ảnh hưởng AS tải thế nào? |

### 18.2. Hàng thứ hai — Authorization Server

| Panel | Nội dung |
| --- | --- |
| AS outbound latency p50/p95/p99 | Phân issuer_alias/region |
| AS HTTP status categories | Success, rate_limited, server_error, caller_auth_error |
| Transport timeout phases | Connect/read/pool/TLS/whole-operation |
| AS in-flight/pool pending | Concurrency và queue |
| AS caller secret rotation correlation | Overlay deployment/rotation events |
| AS-side DB/KMS p99 | Nguyên nhân nội bộ |

### 18.3. Hàng thứ ba — cache/revocation

| Panel | Nội dung |
| --- | --- |
| L1/L2 fresh positive hit ratios | Per resource/region |
| Cache misses/expired/bypass | Policy and capacity |
| Cache stale writes blocked | Revocation race signals |
| Deny marker hits | Revocation enforcement |
| Event consumer lag/gap | Per AS/region/group |
| Revoke-to-stable-deny p95/p99 | Synthetic system-wide SLO |
| Stale allow violations | Security redline |

### 18.4. Hàng thứ tư — security decisions

- Wrong audience denials.
- Unknown/invalid issuer denials.
- Wrong tenant denials.
- Missing scope `insufficient_scope`.
- Invalid token `active:false`.
- Domain ACL denials.
- DPoP/mTLS holder proof failures.
- Suspicious token spraying/invalid token rate.

**Không** đưa `sub`, raw tenant ID hay token refs vào dashboard công khai. Drill-down nên đi qua protected trace/audit system với access control.

### 18.5. Chọn panel correlation

Ví dụ spike `auth.dependency_unknown`:

```text
Look at:
  AS 5xx?
  AS read timeout?
  Connection pool pending?
  Region-specific latency?
  Cache miss ratio?
  Redis deny-store errors?
  Caller auth 401?
  Retry attempts?
```

Biểu đồ giúp loại nguyên nhân và định vị team chịu trách nhiệm; không chỉ báo “API lỗi”.

## 19. Những sai lầm measurement phổ biến

### 19.1. Đếm mọi `401` là token hết hạn

AS caller credential 401 là lỗi giữa RS→AS, không phải user Bearer token expired. Client HTTP 401 có thể đến từ missing header, invalid_token, gateway/WAF. Phải đo **origin và reason**.

### 19.2. Đếm mọi `403` là thiếu OAuth scope

Một token đủ scope nhưng user không có quyền object/tenant có thể 403/404. `insufficient_scope` là Bearer error riêng (RFC 6750), không phải tên chung cho mọi domain deny.

### 19.3. Đếm mọi AS HTTP 200 là token valid

`active:false` cũng trả HTTP 200. Phải parse field Boolean trước khi tăng `token_state=active`. Một response `200` với JSON malformed là protocol_error.

### 19.4. Lấy mean latency thay p99

AS có 99% request 20ms nhưng 1% 10s có mean tương đối thấp; auth deadline/connection pool vẫn có thể bão hòa. Dùng histogram p95/p99 với traffic volumes và in-flight gauges.

### 19.5. Average p99 across pods

Không cộng p99 per-pod rồi lấy trung bình nếu muốn global p99. Aggregate histogram buckets trước `histogram_quantile`. Histograms có buckets không tương thích giữa services không nên merge tùy tiện.

### 19.6. Retry che lỗi outbound attempts

Một inbound request retry ba lần; metric HTTP errors tăng nhưng final API 200. Cả hai đúng, phải có attempt-level và request-level metrics để không đánh đồng.

### 19.7. Cache hit ratio cao = security tốt

Một token revoked có thể vẫn active trong L1 do sự cố deny marker. Hit ratio cao không đo revoke-to-deny.

### 19.8. Zero errors khi AS không có traffic

Nếu breaker OPEN, app không gửi AS calls. AS HTTP error counter có thể giảm về 0 trong khi auth requests fail closed 100%. Phải theo dõi **auth decision** và breaker state.

### 19.9. Scrape up không có nghĩa AS healthy

`up{job="orders"}=1` chỉ chứng minh Prometheus scrape được Orders metrics endpoint. Nó không xác nhận AS introspection hoặc user authentication thành công.

### 19.10. Prometheus samples chậm làm SLO tính sai

Scrape interval 30s có thể bỏ qua một spike rất ngắn trong gauges. Counters/timers tích lũy ổn hơn cho tổng số events, nhưng cần kỹ thuật high-resolution traces/logs khi điều tra race.

## 20. Multi-tenant metrics và noisy-neighbor detection

Một AS phục vụ nhiều tenants có thể bị một tenant gửi hàng nghìn random Bearer tokens. Một request-token không hợp lệ vẫn gây lookup, QPS và network load.

### 20.1. Không dùng unverified tenant header để gắn metric

Sai:

```java
// PHẢN VÍ DỤ:
String tenant = request.getHeader("X-Tenant-Id");
Counter.builder("oauth.introspection.requests")
    .tag("tenant", tenant)
    .register(registry)
    .increment();
```

Attacker có thể tự chọn hàng triệu tenant IDs để bùng nổ time series, giả danh tenant khác để làm sai quota/alert. Chỉ gắn **trusted tier/registry alias**, không dùng raw external input.

### 20.2. Fairness metrics

```text
introspection_connection_pool_inflight{tenant_tier="shared"}
introspection_rate_limit_denied_total{reason="anonymous_edge"}
introspection_bulkhead_rejected_total{resource_alias="orders"}
introspection_retry_budget_rejected_total{issuer_alias="as-primary"}
```

Các tên trên minh họa; chọn metrics thực dựa kiến trúc. Nếu per-tenant quota cần details, đưa vào hệ per-tenant operational store có ACL, không phải public Prometheus metrics.

### 20.3. Tenant isolation trong cache/revocation observability

Cache key nên có issuer/tenant/resource/caller context, nhưng metric chỉ ghi `tenant_tier` hoặc `shard_alias`. Việc cache của Alpha ảnh hưởng Beta có thể phát hiện qua:

- Cross-tenant validation guard counter.
- Cache namespace mismatch denial.
- Wrong audience/tenant authorization denial.
- Synthetic negative tests.
- Shard/region latency disparity.

Không cố phát hiện rò dữ liệu bằng cách ghi raw token/cached principal vào logs.

### 20.4. Per-tenant security SLO

Nếu contract bắt buộc SLO theo tenant, cân nhắc:

- Allowlisted tenant aliases cho số ít enterprise tenants có quyền.
- Isolated Prometheus project/namespace per tenant.
- Cardinality budgets và access controls.
- Chuyển chi tiết vào protected analytics store.
- Synthetic probes theo tenant với data synthetic và retention đúng.

## 21. Resilience metrics: retry, circuit breaker và pool saturation

### 21.1. Retry taxonomy

| Metric | Khi tăng |
| --- | --- |
| `retry.attempts` | Từ attempt thứ hai trở đi |
| `retry.exhausted` | Hết max retries/total deadline |
| `retry.skipped` | Không retry do error non-retryable |
| `retry.budget.rejected` | Global retry budget bị chặn |
| `retry.backoff.duration` | Thời gian chờ trước attempt mới |

`active:false`, wrong audience, insufficient_scope, AS caller 401 và TLS trust failures **không phải retryable**. AS HTTP 429/5xx/network timeouts có thể retry bounded trong total deadline. Metric không được khuyến khích retry những lỗi là kết luận security.

### 21.2. Circuit breaker metrics

```text
state: CLOSED | OPEN | HALF_OPEN
recorded failure: network_timeout, AS_5xx, ...
ignored: active_false, insufficient_scope, invalid_token
half-open allowed probes: bounded
```

Một breaker OPEN mà auth dependency_unknown tăng là behavior fail-closed theo policy, nhưng vẫn là availability incident cần xử lý. Không tăng “token invalid” chỉ vì breaker OPEN.

### 21.3. HTTP connection pool

Theo dõi active, idle, pending, acquisition timeout và pending queue duration. Pool saturated có thể làm AS HTTP attempt latency tăng dù AS handler bình thường. Retry trên pool acquisition timeout có thể làm queue tệ hơn; alert nên đi kèm in-flight và rejected metrics.

### 21.4. Timeouts có phases

```text
phase=pool_acquire
phase=dns
phase=connect
phase=tls
phase=write
phase=response_headers
phase=response_body
phase=overall_deadline
phase=unknown
```

Không gắn `phase=read` cho mọi exception `RuntimeException`; chỉ phân loại khi HTTP client/telemetry có bằng chứng. Nếu không, `unknown` là nhãn trung thực.

### 21.5. Khi AS hồi phục

Cần metric:

```text
breaker_halfopen_probe_success
auth_dependency_unknown_rate returns to baseline
AS HTTP attempts and success recover
cache miss ratio stabilizes
no previously timed-out token remains falsely negative-cached
```

Một circuit breaker stuck OPEN có thể khiến AS HTTP errors bằng 0, vì chẳng còn call nào đến AS; dashboard phải hiển thị breaker state và authentication availability.

## 22. Bảo vệ metrics pipeline khỏi trở thành dependency mới

### 22.1. Metrics exporter không được chặn authentication

Nếu Prometheus/OTel Collector không nhận samples, RS vẫn phải xác minh token theo AS/cache policy. Một metrics exporter synchronous/blocking trong authentication có thể làm request timeout, tạo retry storm hoặc thậm chí làm fail open nếu code catch sai.

### 22.2. Không fail open khi metric write lỗi

Sai:

```java
// PHẢN VÍ DỤ:
try {
    principal = delegate.introspect(token);
    metrics.publish(principal.getAttributes());
} catch (Exception e) {
    return fallbackAuthenticatedUser();
}
```

Ngay cả khi chỉ có metrics exporter lỗi, code cũng không được tạo principal giả. Với instrumentation thông thường nên tách error handling an toàn và không serialize metadata nhạy cảm.

### 22.3. Bounded exporter queues

- OTel SDK batch processor có queue giới hạn, sampling/limits.
- Drop telemetry theo policy khi collector outage thay vì chặn auth.
- Theo dõi dropped spans/metrics/log records.
- Không log warning tràn ngập chứa token.
- Cấu hình backpressure thích hợp.
- Hạn chế histogram buckets và label cardinality.

### 22.4. Kiểm soát truy cập metrics endpoint

`/actuator/prometheus` có thể lộ topology issuer aliases, routes và error counts. Cần:

- Network isolation/mTLS/caller auth phù hợp.
- Không public các actuator endpoints nhạy cảm.
- Scrape credentials được rotation và secret manager.
- Audit metric label values trước production.
- Rate limits để tránh metrics endpoint bị dùng cho DoS.

### 22.5. Secret redaction phải kiểm thử end-to-end

Một secret có thể xuất hiện ở nhiều nơi:

```text
HTTP CLIENT request logs
AS proxy access logs
OpenTelemetry span attributes
Micrometer tags
Prometheus scrape snapshots
Grafana dashboard/drilldowns
Incident chat notifications
CI test failure dumps
```

**Redact ở collector không thay bảo vệ tại source**. Test với synthetic known secret marker và search trong output mà test suite cho phép truy cập; không thử bằng real production tokens.

---

## 23. Kiểm thử observability contract: metrics phải phản ánh sự thật

Một metric sai có thể nguy hiểm gần bằng một policy sai: hệ thống có thể đang fail open nhưng dashboard báo “không có lỗi”. Ngoài correctness của OAuth, cần **contract tests cho instrumentation**.

### 23.1. Ba lớp kiểm thử

| Lớp | Cách thử | Bằng chứng |
| --- | --- | --- |
| **Unit** | `SimpleMeterRegistry` + fake introspector | Tên metric, tags bounded, counters/timer đúng |
| **HTTP component** | Mock AS RFC 7662 + real HTTP client | Kết quả active/inactive vs HTTP status/timeout được phân loại |
| **End-to-end** | Gateway + RS + AS mock + cache/event | Dashboard/auth SLIs, no secret leakage, revoke-to-deny |

Dùng synthetic token/secret markers trong fixtures. **Không** thực thi test xâm lấn trên AS production hoặc tenant thật ngoài phạm vi được phép.

### 23.2. Unit test một Micrometer wrapper

Ví dụ này kiểm tra **wrapper metrics** của `InstrumentedOpaqueTokenIntrospector`, không kiểm tra HTTP introspection:

```java
package example.orders.metrics;

import static org.junit.jupiter.api.Assertions.*;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class InstrumentedIntrospectorMetricsTest {

    @Test
    void recordsVerifiedWithoutUsingRawTokenAsTag() {
        try (SimpleMeterRegistry metrics = new SimpleMeterRegistry()) {
            OpaqueTokenIntrospector stub = token ->
                new DefaultOAuth2AuthenticatedPrincipal(
                    Map.of("sub", "synthetic-subject"),
                    List.of(new SimpleGrantedAuthority("SCOPE_orders.read"))
                );

            var instrumented = new InstrumentedOpaqueTokenIntrospector(
                stub, metrics, "as-primary", "orders"
            );

            instrumented.introspect("opq_SYNTHETIC_SECRET_MARKER");

            Timer timer = metrics
                .find("oauth.introspection.verification.duration")
                .tags("issuer_alias", "as-primary",
                      "resource_alias", "orders",
                      "outcome", "verified",
                      "error_class", "none")
                .timer();

            assertNotNull(timer);
            assertEquals(1L, timer.count());
            assertTrue(timer.totalTime(java.util.concurrent.TimeUnit.NANOSECONDS)
                        >= 0.0);
        }
    }

    @Test
    void recordsInvalidTokenDecisionSeparateFromTransportError() {
        try (SimpleMeterRegistry metrics = new SimpleMeterRegistry()) {
            OpaqueTokenIntrospector invalid = token -> {
                throw new BadOpaqueTokenException("synthetic invalid");
            };

            var instrumented = new InstrumentedOpaqueTokenIntrospector(
                invalid, metrics, "as-primary", "orders"
            );

            assertThrows(
                BadOpaqueTokenException.class,
                () -> instrumented.introspect("opq_SYNTHETIC_T")
            );

            Timer timer = metrics
                .find("oauth.introspection.verification.duration")
                .tags("outcome", "invalid")
                .timer();

            assertNotNull(timer);
            assertEquals(1L, timer.count());
        }
    }
}
```

**Giới hạn test:** Mẫu trên không chứng minh AS trả `active:false` hay header Basic đúng; `BadOpaqueTokenException` là kết luận của fake delegate. Cần HTTP integration tests để xác định RFC 7662 state/transport. Timer có thể bị register với nhiều tag combinations, nên kiểm tra cardinality không tăng từ token inputs.

### 23.3. Test labels không phụ thuộc token value

Dùng 1.000 synthetic tokens khác nhau và gọi wrapper. Kiểm tra:

```text
unique metric series count remains bounded
metric tag names do not include token/user/client secret
tag values belong to allowlisted enums or static aliases
same result/error categories reuse the same series
```

Không assert “metric registry có 1 series” nếu có những outcomes/phases khác nhau chính đáng. Mục tiêu là **series count không tăng tuyến tính theo số tokens**.

### 23.4. Test AS HTTP 200 inactive

Một mock HTTP AS trả:

```json
{"active": false}
```

Assertions:

```text
AS HTTP outcome success += 1
RFC7662 token_state=inactive += 1
RS verification decision invalid += 1
AS dependency timeout += 0
scope authorization decision does not increment as scope_denied
business handler not invoked
```

Nếu library chỉ expose aggregate `BadOpaqueTokenException`, cần AS HTTP instrumentation ở tầng có response body **đã parse** để biết token_state chính xác.

### 23.5. Test AS HTTP 401 caller credentials

AS trả `401` vì RS client secret sai:

```text
AS caller_auth_error += 1
AS invalid token state += 0
RS final dependency_unknown += 1
no negative token cache entry
no principal; no order created
```

Không khẳng định status client sẽ tự là 503 nếu chưa cấu hình/test exception mapping của Spring Security.

### 23.6. Test timeout

Mock AS giữ headers hai giây, auth deadline 300ms:

```text
outbound HTTP attempt timeout += 1
timeout phase = response_headers (if transport can prove it)
final auth decision dependency_unknown += 1
no token_state=inactive event
no authenticated principal
no business side effect
latency within test tolerance
```

Nếu chỉ thấy generic client exception mà không biết phase, label `phase=unknown` chứ không đoán.

### 23.7. Test retries

Một inbound request:

```text
Attempt 1 -> HTTP timeout
Attempt 2 -> HTTP 200 active:true

Expected:
    inbound auth request = 1
    outbound HTTP attempts = 2
    timeout attempts = 1
    response token active = 1
    final verified decision = 1
    retries additional = 1
```

**Quan trọng:** Không tăng final dependency_unknown cho request đã được xác minh ở attempt hai; làm vậy sẽ phóng đại user-facing outage.

### 23.8. Test cache hit

Một request có cache positive fresh, no AS call:

```text
inbound auth = 1
cache lookup fresh_positive = 1
outbound AS HTTP attempts = 0
final token verification verified = 1
```

Nếu trusted deny marker tồn tại, test phải deny, không tăng verified. Có thể đo deny marker lookup riêng nếu security design cần.

### 23.9. Test revoke và response tới muộn

Orchestrator:

```text
1. Issue synthetic token T.
2. Hold AS active response in flight.
3. Commit revoke(T) at AS.
4. Apply trusted deny marker.
5. Release old active response.
6. Assert stale_write_blocked += 1.
7. Probe all RS paths; no ALLOW after revoke bound.
8. Record stable deny latency and violation count.
```

Đừng tăng `stale_allow_violations` chỉ vì stale write attempt bị **chặn**; đó là một safety success. Violation chỉ khi một revoked token được **thực sự ALLOW** sau authoritative commit theo test contract.

### 23.10. Kiểm thử metric scrape và exporter outage

- Metrics route chỉ được phép từ trusted scraping client/network.
- Khi Prometheus/collector hỏng, auth code vẫn hoạt động theo AS/cache policy.
- Registry không vô hạn về dynamic meters.
- Counters/timers không chứa raw token/secret trong exported text.
- Histogram buckets có thể aggregate across pods.
- Missing metrics được nhận diện, không coi missing series = zero success.

## 24. Ma trận kiểm thử Metric introspection — 120 trường hợp

| ID | Tình huống | Metric/behavior kỳ vọng |
| --- | --- | --- |
| 001 | AS HTTP 200 + `active:true` | HTTP success, token_state=active |
| 002 | AS HTTP 200 + `active:false` | HTTP success, token_state=inactive |
| 003 | AS HTTP 200 thiếu `active` | protocol_error |
| 004 | AS HTTP 200 `active:"true"` string | Reject schema, no principal |
| 005 | AS HTTP 200 malformed JSON | protocol_error, not active |
| 006 | AS HTTP 204 empty | Protocol-invalid for expected contract |
| 007 | AS HTTP 401 caller auth fails | caller_auth_error, not user invalid_token |
| 008 | AS HTTP 403 caller unauthorized | caller_auth_error/authz category |
| 009 | AS HTTP 429 | rate_limited, bounded retry |
| 010 | AS HTTP 500 | server_error |
| 011 | AS HTTP 502 | server_error |
| 012 | AS HTTP 503 | server_error |
| 013 | AS HTTP 504 from upstream proxy | dependency_error, origin identified |
| 014 | AS TCP connect timeout | timeout phase connect if evidenced |
| 015 | AS DNS resolution stalls | timeout/phase with evidence |
| 016 | AS TLS handshake timeout | timeout/phase TLS if evidenced |
| 017 | AS TLS trust mismatch | security/trust error, not retryable |
| 018 | AS HTTP read timeout | timeout phase read |
| 019 | AS HTTP pool-acquire timeout | timeout phase pool |
| 020 | AS HTTP connection refused | network_error, not timeout |
| 021 | AS response partial body | protocol/read error, no principal |
| 022 | AS headers delayed beyond deadline | deadline exceeded, no principal |
| 023 | AS responds active but aud=Billing at Orders | validation audience_denied |
| 024 | AS responds active but wrong issuer | validation issuer_denied |
| 025 | AS responds active but expired | validation expired_denied |
| 026 | AS responds active and scope read-only, POST write | scope_denied, not AS error |
| 027 | Token active but wrong tenant | tenant_denied, not scope denial |
| 028 | Object ACL denies user with valid scope | domain_denied |
| 029 | No Bearer header | Missing credentials, not AS attempt |
| 030 | Malformed Bearer header | invalid_request, no AS HTTP call |
| 031 | AS response token state unknown due to timeout | dependency_unknown, not inactive |
| 032 | AS response `active:false` retry attempted | Regression: must not retry |
| 033 | AS caller 401 triggers password rotation alert | No raw secret in logs |
| 034 | AS 200 active then custom validator rejects aud | HTTP success + validation denied |
| 035 | AS 200 active and all validators pass | Final verified decision |
| 036 | Inbound request triggers two AS retries | Attempts count per actual request |
| 037 | Retry one timeout then success | One final verified, one failed attempt |
| 038 | Retry budget exhausted | retry.exhausted and final unknown |
| 039 | Retry HTTP 429 exceeds request deadline | Deadline wins |
| 040 | Proxy retries without app awareness | AS-side counts detect amplification |
| 041 | AS breaker OPEN, no AS HTTP calls | Final fail-closed still counted |
| 042 | Breaker HALF_OPEN probe succeeds | State and recovery events |
| 043 | AS active:false miscounted as breaker failure | Regression detected |
| 044 | Pool pending count grows | Gauge increases |
| 045 | Pool pending count declines after recovery | Gauge recovers |
| 046 | Socket leak after many timeouts | Inflight/pool metrics detect |
| 047 | HTTP attempts metric double-instrumented | Count invariant test fails |
| 048 | Token verification count increments twice per request | Count invariant test fails |
| 049 | HTTP 200 inactive counted as AS availability error | Regression test fails |
| 050 | HTTP client exception class changes after upgrade | Error taxonomy remains bounded |
| 051 | Static issuer alias only | Metric label bounded |
| 052 | Raw issuer URL from client used as label | Reject/untrusted label test |
| 053 | Raw token used as label | Security test fails |
| 054 | Raw Basic secret used as label | Security test fails |
| 055 | HMAC token fingerprint used as label | Cardinality/security test fails |
| 056 | Email/subject used as label | Privacy test fails |
| 057 | Untrusted X-Tenant-Id used as label | Security test fails |
| 058 | Dynamic route path/object ID used as label | Cardinality test fails |
| 059 | Route template used as label | Bounded |
| 060 | 1000 unique tokens same outcome | Time series count bounded |
| 061 | 1000 random exception messages | Normalized error_class |
| 062 | Histogram on introspection latency enabled | Buckets available |
| 063 | Histograms aggregate across replicas | p99 calculated from buckets |
| 064 | Aggregate average of p99 per pod | Anti-pattern detected |
| 065 | Unbounded histogram buckets | Cost review fails |
| 066 | Counter process restarts | PromQL rate handles resets |
| 067 | Scrape gap occurs | Missing samples not treated as zero |
| 068 | Missing metric before first event | Dashboard handles absent series |
| 069 | Prometheus scrape endpoint exposed publicly | Access-control test fails |
| 070 | Collector outage | Auth still works by security policy |
| 071 | Exporter blocks event loop | Latency/resource regression |
| 072 | Exporter queue grows unbounded | Backpressure policy test fails |
| 073 | OTel traces sampled at 10% | Do not use sampled spans as total counts |
| 074 | Trace shows two AS attempts | One root auth span, two client spans |
| 075 | Trace records raw HTTP request form body | Redaction test fails |
| 076 | Trace captures Authorization header | Redaction test fails |
| 077 | Trace baggage contains tenant PII | Privacy test fails |
| 078 | Untrusted traceparent used to select AS | Authentication must remain independent |
| 079 | WebFlux outer timeout cancels inner Mono | Outcome classified at correct boundary |
| 080 | WebFlux client disconnect | Distinguish cancellation from timeout |
| 081 | Servlet wrapper catches BadOpaqueTokenException | Invalid label without fabricated revoke cause |
| 082 | Servlet wrapper catches generic RuntimeException | Error label unclassified, no raw message |
| 083 | Default introspector HTTP retries hidden inside | Separate transport instrumentation |
| 084 | Cache miss results in AS call | Miss + outbound attempt |
| 085 | Cache positive fresh hit | Fresh hit + zero outbound attempts |
| 086 | Cache negative fresh hit | Negative hit + final invalid |
| 087 | Cache trusted deny hit | Deny hit, no allow |
| 088 | Cache entry expired | Expired metric, no stale allow |
| 089 | Cache hit extends TTL without bound | Regression test fails |
| 090 | AS `exp` absent with unlimited TTL | Regression test fails |
| 091 | AS outage causes cache stale bypass | Fail-closed/metric according to policy |
| 092 | AS timeout negative-cached as revoked | Regression test fails |
| 093 | Redis deny lookup fails | Fail closed or trusted online fallback |
| 094 | L1 cache hit ignores shared deny marker | Security test fails |
| 095 | Token raw embedded in Redis key/log label | Security test fails |
| 096 | Revoke event produced at AS commit | Published metric and audit record |
| 097 | Event received but not durably applied | Received != applied |
| 098 | Event consumer ack before apply then crashes | Reconciliation/metric detects gap |
| 099 | Duplicate revoke event | Idempotency; no false extra token revocations |
| 100 | Out-of-order event v41 after v42 | State version protects deny |
| 101 | Old `active:true` response after revoke | stale_write_blocked increments |
| 102 | Old response re-allows revoked T | stale_allow_violations increments |
| 103 | First deny followed by ALLOW | Stable-deny measurement fails |
| 104 | AS and RS clocks skew | Measurement strategy accounts for skew |
| 105 | Region B misses revoke events | Consumer lag alert, unsafe cache disabled |
| 106 | One RS denies but another RS ALLOWs | System-wide SLO fails |
| 107 | AS replicas inconsistent after revoke | Deny marker/AS contract review |
| 108 | Tenant Gamma invalid token spraying | AS QPS and quota metrics reveal |
| 109 | Cache hit ratio high with revoked token allowed | Security redline takes priority |
| 110 | Auth 503 rises while AS HTTP errors fall (breaker OPEN) | Dashboard shows dependency_unknown |
| 111 | AS caller secret rotation breaks one RS | Caller auth error by resource |
| 112 | Status 401 from gateway hides AS timeout | Trace/metric origin identified |
| 113 | Domain 403 counted as insufficient_scope | Taxonomy regression |
| 114 | AS HTTP 200 active:false reported as token valid | Taxonomy regression |
| 115 | Security probe reports false allow due to wrong audience | Probe fixture validation |
| 116 | Prometheus labels contain raw exception message | Cardinality/redaction failure |
| 117 | OpenTelemetry collector unavailable during introspection | No security fail open |
| 118 | Synthetic token revoked and probed all regions | Stable deny evidence |
| 119 | AS recovers after timeout and valid token works | Recovery and error metrics normalize |
| 120 | Full end-to-end metrics + audit + probe test | Safety, observability, privacy and SLO consistency |

### 24.1. Một test case có định nghĩa rõ

```yaml
id: 037
name: "AS timeout then succeeds on bounded retry"
given:
  as_first_response: "response timeout"
  as_second_response:
    http_status: 200
    body: {"active": true, "scope": "orders.read"}
  cache_state: "miss"
  retry_budget: "one additional attempt"
when:
  route: "GET /api/orders"
then:
  inbound_auth_requests: 1
  as_http_attempts: 2
  as_timeout_attempts: 1
  as_active_responses: 1
  final_verified_decisions: 1
  final_dependency_unknown_decisions: 0
  leak_raw_credentials: false
```

Schema là minh họa cho test harness, không phải YAML chuẩn của Spring/Micrometer. Cần bổ sung expected audience/expiry, synthetic clock, business authorization và HTTP integration fixture phù hợp.

### 24.2. Security tests không được dựa chỉ vào metrics

Ngay cả khi `oauth_revocation_stale_allow_violations_total` bằng 0, điều đó chỉ có nghĩa là **chưa phát hiện/đếm được vi phạm**. Cần xác định probes có hoạt động ở mọi path, instrument có được scrape, clock/AS commit chuẩn và có bypass routes hay không.

## 25. Bài thực hành: dựng dashboard metric introspection

Mô hình synthetic:

```text
Client/BFF
  → Orders API (Spring Security opaque)
  → Redis positive cache + trusted deny overlay
  → AS https://auth.example/oauth2/introspect

Metrics:
  Spring Boot Actuator + Micrometer + Prometheus
Traces:
  OpenTelemetry (optional)
Dashboard:
  Grafana
```

### Bước 1 — Định nghĩa taxonomy

Tạo data dictionary cho `oauth.token.verification.decisions`, `oauth.introspection.http.attempts`, `oauth.introspection.response` và cache/revoke metrics. Với mỗi metric ghi type, unit, owner, labels và definition of “one event”.

### Bước 2 — Bật Actuator và bảo vệ scrape endpoint

Cấu hình dependencies và `management.endpoints.web.exposure.include=prometheus`. Chỉ cho Prometheus/collector trusted scrape, không public mọi actuator endpoints.

### Bước 3 — Tạo mock AS

Sử dụng MockWebServer/WireMock trong staging/test suite để trả `active:true`, `active:false`, malformed JSON, HTTP 401 caller, HTTP 429/503 và response delays. Dùng synthetic tokens/credentials.

### Bước 4 — Gắn HTTP-level timers/counters

Instrument outbound POST `/introspect` ở HTTP client boundary, không log Authorization header/form body. Verify request counts khớp mock AS captures, kể cả retries.

### Bước 5 — Gắn token-state classifier

Sau khi parse RFC 7662, đếm `active`/`inactive`/`protocol_error`. Không suy `revoked` từ inactive nếu AS không cung cấp reason.

### Bước 6 — Gắn verification outcome

Đếm final decision verified/invalid/dependency_unknown tại auth boundary. Dùng đúng denominator trên một inbound protected request.

### Bước 7 — Gắn scope/tenant/domain authorization outcomes

Đếm `scope_denied` riêng với `domain_denied`, không coi 403 là AS error. Verify client HTTP status được map đúng.

### Bước 8 — Gắn cache metrics

Thử miss/fresh positive/negative/deny hit/expired. So sánh cache hit ratio với actual AS QPS. Không publish raw token fingerprints.

### Bước 9 — Tạo revoked token synthetic probe

Issue token T, confirm it works, revoke tại AS, probe trên mọi intended paths/regions. Ghi stable deny latency và stale allow violations. Nếu có late `active:true` response, assert deny-wins.

### Bước 10 — Tạo Prometheus recording rules

Dùng rate/increase cho Counters; dùng histogram_quantile với bucket aggregation cho p95/p99. Không lấy trung bình p99 từng pod.

### Bước 11 — Tạo Grafana panels

Hiển thị inbound/final auth decisions, AS attempts/p99, cache freshness, retry amplification, caller errors, revocation event lag và stable deny violations.

### Bước 12 — Giả lập AS timeout

Đặt header delay cao hơn auth deadline. Kiểm tra `dependency_unknown` tăng; `active:false` không tăng chỉ vì timeout; business operation không chạy.

### Bước 13 — Giả lập AS `active:false`

Token inactive dẫn tới 401 theo Bearer policy; AS HTTP 200 vẫn là protocol success. Kiểm tra counters không coi inactive là AS outage.

### Bước 14 — Giả lập AS caller 401

Dùng credential test sai. Đảm bảo metric caller_auth_error tăng, alert phù hợp, không có per-token negative cache.

### Bước 15 — Giả lập retry và breaker

Cho attempt đầu timeout, lần hai thành công. AS calls = 2, inbound = 1, final verified = 1. Khi breaker OPEN, AS QPS có thể giảm nhưng `dependency_unknown` tăng.

### Bước 16 — Kiểm tra privacy/cardinality

Sinh nhiều synthetic tokens khác nhau. Assert metric series cardinality không tỷ lệ theo token count, exporters/traces không lộ marker secret.

### Bước 17 — Giả lập event channel lag

Dừng consumer trong test environment, phát synthetic revoke. Cache namespace phải bị coi untrusted theo policy. Alert event lag/gap và security probe phải phản ánh rủi ro.

### Bước 18 — Giả lập collector outage

Tắt OTel collector/scraping trong staging. Verify RS vẫn xác minh tokens an toàn (hoặc fail closed nếu AS không khả dụng), không chặn auth vì exporter.

### Bước 19 — Viết SLO giả định

Định nghĩa inbound auth availability, AS HTTP reliability, p99 verified latency và revoke-to-stable-deny SLO, ghi rõ denominator/exclusions, không dùng một số “99,9%” cho tất cả.

### Bước 20 — Tập diễn tập incident

Giả lập spike dependency_unknown hoặc stale allow violation. Dùng dashboard/traces/runbook xác định phase, cause, mitigation, recovery. Lưu evidence không chứa raw tokens.

## 26. Runbook: từ biểu đồ đến hành động

### 26.1. API trả nhiều 401, AS HTTP 200 vẫn tốt

1. Kiểm tra `token_state=inactive` có tăng không.
2. Kiểm tra expiration/revoke events gần đây.
3. Kiểm tra wrong audience/issuer/tenant validation.
4. Kiểm tra client có gửi token đúng resource không.
5. Kiểm tra gateway có tự tạo 401 không.
6. Không mặc định “AS outage” nếu AS đang trả `active:false` đúng.

### 26.2. AS HTTP 401/403 tăng sau credential rotation

1. Xác định RS caller service/resource affected.
2. So `client_id`/credential version metadata trong hệ secrets quản trị (không log secret).
3. Kiểm tra AS caller permissions, mTLS trust và expiry.
4. Phân biệt user Bearer `invalid_token` với RS caller 401.
5. Restore credentials/rollout theo quy trình; không bỏ auth.
6. Quan sát recovery của HTTP attempts và final authentication decisions.

### 26.3. P99 introspection tăng nhưng AS handler p99 thấp

1. So outbound latency với AS-side handler latency.
2. Kiểm tra DNS/TLS/connect/pool acquire, proxy and network.
3. Kiểm tra HTTP client/retry budgets.
4. Kiểm tra pool queue/inflight.
5. So per-region/per-replica traces.
6. Không lấy hiệu p99 làm “chính xác network latency”.

### 26.4. AS HTTP attempts tăng gấp ba

1. So inbound auth requests/s và cache miss ratio.
2. So retries additional attempts/s.
3. Kiểm tra gateway/service-mesh HTTP retries.
4. Kiểm tra AS HTTP 429/503/timeouts.
5. Thêm bounded retries, single-flight/bulkheads; không cho stale tokens.
6. Verify rate limit changes bằng synthetic load thuộc phạm vi cho phép.

### 26.5. Cache hit ratio cao, nhưng revoked token vẫn ALLOW

1. Xác minh AS authoritative revoke commit.
2. Kiểm tra event outbox/publish/consumer lag.
3. Kiểm tra L1/L2/gateway cache namespaces.
4. Kiểm tra deny markers, TTL, Redis failover/eviction.
5. Kiểm tra late active response viết lại cache.
6. Dùng synthetic probe tất cả RS/regions, đo stable deny.
7. Khoanh vùng/fail closed affected routes nếu security requirement cần.
8. Không nới TTL để giải quyết availability khi chưa kiểm tra revocation correctness.

### 26.6. Prometheus dashboard đột nhiên không có dữ liệu

1. Kiểm tra `up` và scrape target config/network ACL.
2. Kiểm tra Actuator endpoint được bảo vệ và không trả 401 cho trusted scraper.
3. Kiểm tra application có emit metrics sau khi deploy không.
4. Kiểm tra naming/label changes trong Micrometer/registry.
5. Kiểm tra OTel collector queues/dropped samples.
6. Đừng suy “không có metric lỗi = không có lỗi thực”.
7. Không tắt auth để phục hồi metrics endpoint.

### 26.7. Một tenant gây noisy-neighbor

1. So AS/Redis/pool load theo tier/region/trusted caller.
2. Kiểm tra invalid token spraying/anonymous edge quota.
3. Kiểm tra retry amplification và cache negative cardinality.
4. Áp rate limits/bulkheads theo trusted identity.
5. Không dùng untrusted `X-Tenant-Id` làm quota/metric identity.
6. Không để workaround vô tình chuyển traffic sang tenant khác.

### 26.8. Một status `403` tăng sau release

1. Tách `insufficient_scope` khỏi domain ACL.
2. Kiểm tra version của route authorization policy.
3. Kiểm tra scope-to-`SCOPE_*` mapping của Spring.
4. Kiểm tra tenant/object access policy.
5. Kiểm tra không có AS HTTP 403 caller permissions bị proxy nhầm vào client.
6. Không giảm `hasAuthority` gate chỉ để giảm lỗi dashboard.

## 27. Checklist production: Metric introspection

1. Có data dictionary cho mọi OAuth introspection metric.
2. Phân biệt inbound auth request với outbound AS attempt.
3. Phân biệt HTTP success với token active.
4. Đếm `active:false` là token decision, không AS outage.
5. Không suy “revoked” từ `active:false` nếu AS không chứng minh.
6. Đếm malformed JSON/`active` sai kiểu là protocol_error.
7. Đếm AS caller 401/403 riêng.
8. Đếm AS HTTP 429/5xx riêng.
9. Đếm pool/connect/TLS/read/overall timeout khi có evidence.
10. Generic error có label `unclassified` thay vì đoán.
11. Không gộp final auth failure với failed HTTP attempts.
12. Retry nhiều lần phải đếm actual attempts.
13. Final verified/invalid/dependency_unknown đo đúng mỗi auth request.
14. Scope denial là OAuth authorization, không AS failure.
15. Wrong audience/issuer/tenant denial là security validation.
16. Domain ACL deny được phân loại riêng.
17. Micrometer metric names được xác nhận trong exporter thật.
18. Prometheus Counters dùng `rate`/`increase`.
19. Latency histogram bật có chọn lọc.
20. Aggregate histogram buckets trước p95/p99.
21. Không trung bình p99 mỗi pod.
22. Có p95/p99 auth gate và AS HTTP attempts riêng.
23. Có AS-side token lookup/DB/KMS diagnostics khi cần.
24. Có in-flight và pool-pending Gauges.
25. Breaker state được quan sát độc lập AS HTTP calls.
26. Retry rate/budget exhausted được đo riêng.
27. Labels từ allowlist/static context.
28. Không có raw access/refresh token trong labels.
29. Không có Basic introspection client secret trong labels.
30. Không có HMAC fingerprint token làm per-token metric label.
31. Không có user email, subject IDs, order IDs hoặc unbounded tenant IDs.
32. Route dùng template, không object path values.
33. Exception message không trở thành label.
34. Cardinality budget được tính trước histogram buckets/pods.
35. OTel spans không capture Authorization headers/body.
36. Trace baggage không chứa token/PII.
37. Trace context không được dùng làm issuer/tenant authorization.
38. Traces sampled không thay metric Counters.
39. Logs có safe enum/trace ID và không full introspection response.
40. Security audit events có retention/ACL phù hợp.
41. Cache hit positive/negative/deny/miss/expired tách riêng.
42. Cache positive TTL được giới hạn bởi `exp` nếu có.
43. Missing `exp` có explicit bounded TTL/no-cache policy.
44. Không dùng sliding positive TTL.
45. Timeout không negative-cache thành `active:false`.
46. Fresh cache use khi AS outage theo documented security policy.
47. Deny marker thắng cached `active:true`.
48. Có stale-write-blocked counter cho revoke race.
49. Có revocation events published/received/applied tách nhau.
50. “Received” không đồng nghĩa “durably applied”.
51. Có lag/gap metrics cho consumer partitions.
52. Có synthetic revoke-to-stable-deny probes theo resource/region.
53. First deny không thay stable deny.
54. Tính đến AS/RS clock skew.
55. Stale allow violation có critical alert/runbook.
56. Không tuyên bố revocation instant nếu chỉ dùng TTL.
57. Có dashboard availability và security song song.
58. AS HTTP 200 active:false không làm AS availability SLO xấu giả.
59. Auth dependency_unknown vẫn được tính availability impact.
60. Security redline không bị che bằng 2xx success rate.
61. Alerts có hold windows/traffic gating phù hợp.
62. Có multi-window burn-rate strategy khi SLO cần.
63. Không đưa real token vào PromQL/Grafana drilldowns.
64. Actuator Prometheus endpoint được protect network/identity.
65. Exporter outage không chặn authentication.
66. Telemetry queue bounded và dropped-records được theo dõi.
67. Thực hiện tests with `SimpleMeterRegistry`.
68. Có real mock AS integration tests cho RFC 7662.
69. Có tests token active/inactive, AS caller 401, timeout, retries.
70. Có test cache hit không tạo outbound AS call.
71. Có test metrics không nhân đôi ở nested interceptors.
72. Có test AS 200 malformed JSON không tăng token_active.
73. Có test revoked token ALLOW được đo bằng synthetic probe.
74. Có test AS outage không tạo principal giả.
75. Có test collect/export raw secret marker không bị rò.
76. Có test 1000 synthetic tokens không tạo 1000 unique time series.
77. Có test multi-region/tenant tier labels bounded.
78. Có runbook cho 401/403/503/p99/cache/revocation incidents.
79. Không sửa security policy để metrics “đẹp hơn”.
80. Review config/framework versions và security/privacy trước release.

## 28. Những bẫy đo lường cuối cùng

| Anti-pattern | Sai ở đâu | Phương án đúng |
| --- | --- | --- |
| HTTP 200 ⇒ token valid | RFC 7662 `active:false` cũng HTTP 200 | Parse Boolean, đo token_state riêng |
| AS 401 ⇒ user token invalid | Caller secret/permission của RS có thể sai | Caller auth metric riêng |
| 403 ⇒ insufficient_scope | Domain/object ACL cũng có 403 | Authorization reason riêng |
| Timeout ⇒ token revoked | Không có kết luận token | dependency_unknown/fail closed |
| Cache hit ratio cao ⇒ revoke nhanh | Stale positive có thể tồn tại | Synthetic stable deny SLO |
| First deny ⇒ stable deny | Old active response có thể tái cache | Probe liên tục, atomic deny-wins |
| AS HTTP QPS giảm ⇒ AS khỏe | Breaker OPEN làm requests không tới AS | Đo auth fail-closed và breaker |
| Count retries như new inbound requests | Double-count authentication | Phân inbound/attempt metric |
| Gộp mọi HTTP 5xx | Mất source của gateway/AS/RS | Trace/error origin |
| Đưa raw token vào label để debug | Secret leak + series explosion | Safe static aliases; secure audit |
| Đưa raw tenant ID vào Prometheus | Privacy/cardinality/noisy-neighbor | Tenant tier/ACL analytics |
| Trace sampled = tất cả requests | Sampling không phải totals | Micrometer Counters/Timers |
| Trung bình p99 từng pod | Không phải aggregate p99 | Histogram buckets |
| Scrape up = auth works | Metrics route có thể khỏe, AS down | End-to-end auth SLIs |
| Collector down ⇒ disable auth/allow token | Fail-open security bug | Isolate telemetry dependency |
| Metrics tốt nghĩa là không có incident | Có thể instrument sai/bỏ qua path | Contract tests + synthetic probes |

## 29. Một tình huống tổng hợp: đọc dashboard để tìm lỗi thực

Giả sử team nhìn thấy:

```text
HTTP 401 rate:                   up 300%
AS HTTP 200 rate:                stable
AS 5xx:                          near zero
Token_state inactive rate:       up 280%
Cache positive hit ratio:        unchanged
Revoke events committed:         up after account incident
Client login/refresh traffic:    increasing
```

**Suy luận hợp lý:** Nhiều tokens đang được AS xác nhận inactive, có thể do một đợt revocation hoặc client sử dụng tokens cũ. AS HTTP 200 không có nghĩa auth user thành công; tăng 401 có thể chính xác khi token bị revoke. Điều tra token lifecycle/revocation events, client refresh/login loop và đảm bảo không cache stale. **Không khẳng định AS outage khi không có evidence timeout/5xx**.

Một tình huống khác:

```text
AS outbound attempts/s:          drops
AS 5xx attempts/s:               drops
Final dependency_unknown ratio:  rises to 60%
Circuit breaker state:           OPEN
Cache misses:                    increase
Resource Server 503:             increase
```

**Suy luận hợp lý:** AS HTTP attempts giảm vì circuit breaker chặn calls, không phải AS đã hồi phục. Khi không có trusted fresh cache, RS fail closed nên 503 tăng. Kiểm tra breaker recovery, AS health, HTTP pool/deadline, Redis freshness; không trả principal giả để giảm 503.

Một tình huống security nghiêm trọng:

```text
Cache hit ratio:                       99%
AS latency p99:                        20ms
Revocation consumer lag region-b:      high
Synthetic revoked token ALLOW region-b: >0
Stable deny latency:                   violates SLO
```

**Suy luận hợp lý:** Performance trông rất tốt nhưng revocation enforcement đang sai. Ưu tiên điều tra event lag, L1/L2 stale cache và deny markers; có thể phải fail closed/bypass cache ở region-b. **Đừng tối ưu cache p99 trước khi bảo đảm token revoked bị từ chối**.

## 30. Kết luận và tài liệu tham khảo

**Metric introspection** là một phần của thiết kế **bảo mật opaque access token**, không chỉ là thêm Prometheus counters quanh HTTP client. Một hệ thống quan sát đúng phải tách:

- **RFC 7662 transport/protocol outcome**: HTTP status, latency, retries, timeout, malformed response.
- **Token validation**: `active:true`/`active:false`, issuer, audience, expiration, token type và sender binding.
- **Authorization**: OAuth scope, tenant, object ACL, method/domain policy.
- **Caching**: fresh positive/negative/deny, TTL bounded, cache misses và stale writes blocked.
- **Revocation**: AS commit, durable event apply, consumer lag, stable deny trên mọi RS/region.
- **Availability và security**: user-facing fail-closed availability SLI song song với no-stale-allow security SLO.

Sử dụng **Micrometer + Spring Security** để đo ở đúng boundaries, **Prometheus histograms/PromQL** để tính SLIs, **Grafana** để điều tra, **OpenTelemetry** để correlate các phases mà không log token. Mỗi metric phải có **denominator, type, owner, labels bounded, một ý nghĩa rõ**. Nếu AS unavailable, thiếu bằng chứng token active, hệ thống **fail closed**; dashboard cũng phải nói thật thay vì biến timeout thành invalid/revoked hoặc ghi fabricated auth success.

### Tài liệu tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** roles, grants, scopes, client authentication.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer authentication, `invalid_token`, `insufficient_scope`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** authoritative token revocation.
- **RFC 7662 — OAuth 2.0 Token Introspection:** protected introspection endpoint, `active`, `scope`, `aud`, `exp`.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** audience/resource isolation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained tokens.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegated downstream tokens and scopes.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender proof and replay prevention.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth hardening and token protection.
- **RFC 9110 — HTTP Semantics:** HTTP 401/403/429/503/504 and retry semantics.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens:** `OpaqueTokenIntrospector`, authentication and authorities.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** `ReactiveOpaqueTokenIntrospector`.
- **Spring Security Test Reference — MockMvc / WebTestClient / opaqueToken():** security tests, distinct from live HTTP introspection.
- **Spring Boot Reference — Actuator and Micrometer Metrics:** application metrics, registry and endpoint exposure.
- **Micrometer Reference — Timers, Counters, Distribution Summaries, Gauges, Histograms:** metric instrumentation contracts.
- **Prometheus Documentation — Metric types, Instrumentation, PromQL, Alerting Rules:** counters, histograms, aggregation and alerts.
- **Prometheus Documentation — Histograms and Summaries:** quantile calculation and bucket aggregation.
- **Grafana Documentation — Dashboards and Alerting:** panels, templating and SLO monitoring.
- **OpenTelemetry Specification — Traces, Metrics, Context Propagation and Semantic Conventions:** safe spans/attributes and telemetry collection.
- **Project Reactor Reference — Mono, cancellation, doFinally and operators:** reactive signal semantics.
- **Redis Documentation — Key expiration, replication and scripting:** cache/deny correctness.
- **Apache Kafka Documentation — Consumer groups, offsets and delivery semantics:** revocation event propagation.
- **OWASP API Security Top 10:** broken object authorization and resource consumption.
- **OWASP Logging Cheat Sheet:** security logging and sensitive data handling.
- **OWASP Secrets Management Cheat Sheet:** introspection caller credential/lookup key handling.
