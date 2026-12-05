# Kiểm thử tương thích khi chuyển JWT sang opaque access token

> **Chương:** Migration  
> **Bài học:** Kiểm thử tương thích  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Bối cảnh:** Một OAuth 2.0 Resource Server đang nhận JWT access tokens và chuyển dần sang opaque access tokens được xác minh qua Authorization Server introspection. Trong giai đoạn chuyển đổi, nhiều phiên bản Client, AS, RS, Gateway và service dependencies có thể cùng tồn tại.  
> **Mục tiêu:** Xây dựng chiến lược kiểm thử tương thích có thể chứng minh hệ thống giữ nguyên hợp đồng API, semantics authentication/authorization, issuer/audience/scope/lifetime, token lifecycle, error handling và vận hành trong mọi tổ hợp phiên bản được hỗ trợ. Kiểm thử không chỉ chứng minh từng validator chạy được mà còn chứng minh Client cũ/mới, JWT/opaque paths, AS/JWKS, cache, deployment rollout, rollback và mixed-version fleet không tạo token confusion, privilege escalation hoặc downtime.

## 1. Kiểm thử tương thích trong migration là gì?

Kiểm thử tương thích (compatibility testing) xác minh các thành phần ở hai phía migration có thể tương tác theo **hợp đồng đã công bố** trong những tổ hợp phiên bản và trạng thái được hỗ trợ.

Trong JWT-to-opaque migration, một request có thể đi qua:
- Client phiên bản cũ vẫn gửi JWT access token.
- Client phiên bản mới nhận và gửi opaque access token.
- Gateway đang ở release cũ hoặc mới.
- RS replica cũ chỉ biết JWT hoặc RS replica mới hỗ trợ dual validation.
- AS phát token theo policy cũ hoặc mới.
- JWKS, introspection, token refresh và revocation services có thể rollout độc lập.
- Cache và authorization policy có version khác nhau trong thời gian rolling deployment.

Một bài kiểm thử tương thích phải chứng minh **đúng token đi đúng validation path**, principal được chuẩn hóa đúng và policy chung cho ra quyết định đúng.

Trong bài này, **JWT validation path** là luồng xác minh JWT bằng signature, trusted keys và claims; **opaque introspection path** là luồng xác minh opaque token bằng trusted AS theo RFC 7662. Hai path có trust roots, failure modes và freshness guarantees riêng.

### 1.1. Compatibility không đồng nghĩa mọi phiên bản phải chấp nhận mọi token

Một Client cũ có thể không hiểu opaque token và một RS cũ có thể chỉ xác minh JWT. Hệ thống có thể duy trì tương thích bằng cách giữ cohort/endpoint cũ trong drain window. Không bắt buộc một binary cũ phải chấp nhận token format mới nếu nó chưa được thiết kế cho việc đó.

### 1.2. Các chiều tương thích

| Chiều | Câu hỏi cần trả lời |
|---|---|
| Protocol | AS/RS trao đổi token và introspection đúng RFC/profile? |
| Token format | JWT và opaque được phân loại, xác minh riêng? |
| Claims/metadata | Issuer, audience, exp, scope, subject, tenant được hiểu nhất quán? |
| Client | Client cũ/mới lấy, lưu, refresh và trình token đúng cách? |
| API | Status, headers, body và permission behavior có tương thích? |
| Framework | Spring Security/Boot versions có cùng semantics mong đợi? |
| Deployment | Mixed replicas và rolling updates có an toàn? |
| Cache | Cache key, TTL, revoke lag và policy version không bleed? |
| Operations | Metrics, logs, alerts, rollback và incident runbooks còn dùng được? |

### 1.3. Security compatibility là điều kiện bắt buộc

Một release không tương thích có thể trả 401 cho Client hợp lệ. Nhưng một release “tương thích” bằng cách bỏ audience check, union scopes hoặc fallback validator là **regression bảo mật**, không phải thành công.

### 1.4. Compatibility contract cần được version hóa

Mỗi migration policy cần version, supported Client versions, token profiles, API behavior, sunset dates và owner. Khi hợp đồng thay đổi, cập nhật contract tests và fixtures cùng release.

## 2. Compatibility matrix: xác định các tổ hợp cần hỗ trợ

Không thể kiểm thử mọi tổ hợp vô hạn. Trước tiên phải liệt kê các dimensions và chọn supported combinations dựa trên rollout plan.

### 2.1. Ví dụ ma trận phiên bản

| Client | RS | AS | Token được gửi | Expected |
|---|---|---|---|---|
| Client v1 | RS legacy | AS legacy | JWT | Supported trong legacy window |
| Client v1 | RS dual | AS dual | JWT | Supported trong drain window |
| Client v2 | RS dual | AS dual | Opaque | Supported |
| Client v2 | RS opaque-only | AS opaque | Opaque | Supported |
| Client v1 | RS opaque-only | AS opaque | JWT | Rejected sau sunset |
| Client v2 | RS legacy | AS opaque | Opaque | Unsupported; rollout order phải ngăn |
| Client v2 | RS dual | AS legacy-only | Opaque | Không thể hoạt động; không bật issuance trước AS |
| Client v1 | RS dual | AS opaque issuance disabled for cohort | JWT | Supported nếu legacy còn trong window |

### 2.1.1. Ma trận support dạng config có version

~~~yaml
compatibility:
  policy_version: migration-compat-v1
  supported_pairs:
    - client: v1
      rs: dual
      as: dual
      token_path: legacy_jwt
    - client: v2
      rs: dual
      as: dual
      token_path: opaque
    - client: v2
      rs: opaque_only
      as: opaque
      token_path: opaque
  reject_unknown_combinations: true
  fallback_between_validators: false
~~~

Đây là YAML mô tả policy để giải thích ý tưởng, không phải Spring Boot property schema có sẵn. Production cần schema validation, allowlisted enum values, config review và consistency checks giữa replicas.

~~~mermaid
flowchart TD
    A[Client and AS cohort selected] --> B[RS dual-capable deployed]
    B --> C[Contract and raw Bearer tests pass]
    C --> D[Enable opaque issuance for canary]
    D --> E{Compatibility gates pass?}
    E -->|No| F[Hold cohort and investigate]
    E -->|Yes| G[Expand cohort gradually]
    G --> H[Stop legacy JWT issuance]
    H --> I[Drain and revoke legacy tokens]
    I --> J[Opaque-only and retire JWT trust]
~~~

Ma trận này là ví dụ. Supported/unsupported phải được xác nhận theo deployment plan; không vô tình coi tổ hợp không hỗ trợ là “best effort”.

### 2.2. Tách compatibility khỏi rollout ordering

Compatibility matrix trả lời một tổ hợp có được hỗ trợ hay không. Rollout plan xác định **thứ tự** triển khai để không tạo tổ hợp unsupported. Ví dụ phải triển khai RS dual-capable trước khi AS bắt đầu phát opaque token cho Client cohort.

### 2.3. Ma trận không chỉ có version numbers

Một version Client có thể có feature flags, platform differences hoặc config khác nhau. Dùng dimensions hữu ích:
- Client app/version/platform.
- AS issuance policy version.
- RS build/security policy version.
- Gateway route/config version.
- JWT issuer/key set version.
- Opaque introspection profile version.
- Authorization mapping version.
- Cache schema/policy version.

### 2.4. Hạn chế tổ hợp bằng support policy

Không nhất thiết test tất cả Cartesian product. Ghi rõ combinations được hỗ trợ, bị cấm và transition-only. Bất kỳ tổ hợp không được liệt kê phải có behavior an toàn: reject/maintenance/hold rollout, không tự suy đoán.

### 2.5. Test representative, không bỏ sót risk boundary

Ưu tiên:
- Oldest supported Client + newest RS.
- Newest Client + oldest supported RS nếu rollout có thể tạo ra tổ hợp đó.
- Old/new AS response profile.
- Old/new Gateway header handling.
- Rolling deployment với replicas ở hai policy versions.
- Cache cold/warm và AS outage.
- Legacy drain và opaque-only sunset.

## 3. Contract-first testing: xác định điều gì là hợp đồng

Trước khi viết test, ghi rõ contract giữa Client, AS, Gateway và RS. Một test chỉ assert implementation detail có thể pass trong khi behavior giữa services đã đổi.

### 3.1. AS token issuance contract

- Client authentication method và grant type.
- Token response fields: access_token, token_type, expires_in, refresh_token nếu được cấp.
- Access token format/namespace theo migration cohort.
- Scope granted thực tế so với requested scope.
- Audience/resource indicator semantics.
- Refresh rotation, reuse detection và invalid_grant behavior.
- Revocation semantics.
- Supported Client versions và sunset.

### 3.2. AS introspection contract

- Exact introspection endpoint và caller authentication.
- HTTP method/content type/request parameters.
- active true/false semantics.
- Scope, aud, exp, sub, client_id, issuer/tenant metadata.
- Missing-field and wrong-type behavior.
- Error status for caller authentication, rate limit and server failure.
- Response size/content-type and timeout budget.
- Profile version and backward-compatible changes.

### 3.3. RS API contract

- Which token profiles are accepted at each route/host.
- Required scopes and audience.
- HTTP 401 vs 403 vs 404 vs dependency 5xx semantics.
- WWW-Authenticate challenge fields.
- CORS-visible headers if browser clients need them.
- Error body shape and safe details.
- No business side effects on rejected requests.
- Tenant/object access semantics.

### 3.4. Contract tests phải có producer và consumer

AS có thể cung cấp stub/contract fixtures; RS consumer verifies parsing and semantics. Nếu chỉ có RS mock tự tạo JSON, contract drift phía AS không được phát hiện. Nên chạy tests với:
- Shared versioned fixtures.
- AS provider contract suite.
- RS consumer contract suite.
- Staging integration against actual AS build.
- Compatibility suite khi AS response profile version thay đổi.

### 3.5. Không đóng đinh implementation vào field tùy chọn

RFC 7662 không bắt buộc mọi AS trả aud/exp/iss. Nếu RS contract yêu cầu, đó là **profile-specific mandatory fields**. Contract tests cần nói rõ trường nào bắt buộc cho resource này, thay vì giả định mọi introspection server đều trả giống nhau.

## 4. Token classification compatibility

JWT và opaque token thường cùng được gửi bằng Authorization: Bearer. Vì vậy classifier phải dựa vào contract server-side không ambiguous, không dựa header tùy ý của Client.

### 4.1. Một credential, một validation path

- Legacy JWT namespace → JWT verifier.
- New opaque namespace → AS introspection.
- Unknown/ambiguous → reject.
- JWT signature invalid → reject trên JWT path.
- Opaque AS timeout/inactive → reject/unavailable theo đúng semantics.
- No introspection fallback khi JWT path lỗi; no JWT fallback khi opaque path lỗi.
- Không thử validator còn lại khi path đã chọn gặp lỗi.

### 4.2. Tests cho classifier

| Input class | Classifier result | Validator calls |
|---|---|---|
| Legacy JWT namespace | LEGACY_JWT | JWT only |
| Opaque namespace | OPAQUE | Introspection only |
| Unknown prefix | UNKNOWN | None |
| Ambiguous namespace | UNKNOWN/reject | None |
| JWT-shaped malformed | JWT only if contract classifies shape; then reject | JWT only |
| Invalid JWT signature | LEGACY_JWT | JWT only |
| Opaque prefix but AS inactive | OPAQUE | Introspection only |
| Oversized token | Reject before dispatch | None |

### 4.3. Prefix/shape chỉ định tuyến

Một prefix do AS đảm bảo không collision có thể phân biệt opaque namespace. JWT compact serialization shape có thể là hint trong một contract rõ ràng, nhưng parse/decode thành công không chứng minh signature. Token có dấu chấm không tự là JWT hợp lệ.

### 4.4. Không dùng Client-controlled mode

Các header như X-Token-Type, X-Auth-Mode, query validator hoặc cookie không được chọn validation path. Nếu route/host tách biệt, route mapping phải server-defined và được bảo vệ.

### 4.5. Property-based tests cho classifier

Sinh nhiều chuỗi ngẫu nhiên, Unicode/control characters, separators, empty segments, oversized input, prefix collisions và malformed encodings. Kiểm classifier không crash, không vượt resource limits, không chọn path bất ngờ và không log raw credential.

### 4.6. Fuzzing không thay contract tests

Fuzzing giúp tìm parser crashes và ambiguous classification; nó không chứng minh AS/RS semantics đúng. Giữ cả deterministic test cases cho mọi namespace boundary.

## 5. JWT compatibility: signature, claims, JWKS và legacy behavior

JWT validator cũ cần được test như một security contract độc lập trong giai đoạn dual mode.

### 5.1. Signature and algorithm matrix

- Algorithm được allowlist theo issuer.
- Reject alg=none.
- Reject unsupported algorithm/key type mismatch.
- Invalid signature không được fallback introspection.
- Unknown kid có refresh throttling.
- JWKS timeout không được coi là token invalid.
- JWK set response malformed/oversized phải reject.
- Key rotation overlap và retirement được test.

### 5.2. Claims matrix

| Claim/profile | Positive | Negative |
|---|---|---|
| iss | Exact trusted issuer | Unknown/mismatched issuer |
| aud | Includes orders-api | Payments-only or missing |
| exp | Future within policy | Past/equal now |
| nbf | Already valid | Future beyond allowed skew |
| iat | Within profile policy | Implausibly future/old if restricted |
| sub | Expected identity namespace | Missing/invalid type |
| scope/scp | Correctly parsed | Wrong type/unknown mapping |
| typ/token class | Access-token profile | ID/refresh/other class |
| tenant | Trusted expected membership | Missing/wrong/malformed if required |
| cnf/sender proof | Valid binding | Mismatch/replay |

### 5.3. JWKS compatibility

Test AS key rotation:
1. Publish K1.
2. Publish K1+K2 overlap.
3. Start signing with K2.
4. Wait/drain K1-signed tokens according to lifetime/revocation.
5. Remove K1 only after all supported consumers are safe.

Unknown kid storms must not create unbounded JWKS fetches.

### 5.4. Legacy validation behavior must not silently change

A JWT validator upgrade during migration can alter clock skew, algorithm allowlist, claim coercion or audience semantics. Test legacy golden fixtures against old and new RS builds and explicitly approve behavior changes.

### 5.5. Revocation compatibility

Local JWT signature validation may not see token-level revoke immediately. Test documented legacy revocation model: short lifetime, denylist, event propagation or introspection overlay. Do not compare JWT and opaque revoke latency without defining each mechanism.

## 6. Opaque introspection compatibility: HTTP contract and metadata

### 6.1. Request contract

RS sends form-encoded POST to a trusted AS URI, with RS caller authentication. Test method, content type, parameter encoding, token_type_hint if used, redirects and response limits. Do not record actual token or caller secret in test logs.

### 6.2. Response contract

~~~json
{
  "active": true,
  "scope": "orders:read orders:cancel",
  "client_id": "orders-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "exp": 4102444800
}
~~~

Fixture minh họa. AS contract phải định nghĩa field required/optional, type, null/empty semantics, scope delimiters, audience representation và custom tenant/issuer fields.

### 6.3. Active state cases

| AS response | Expected |
|---|---|
| HTTP 200, active=true, valid profile | Continue validation and authorization |
| HTTP 200, active=false | Invalid token, 401 |
| HTTP 200, active missing | Invalid response; no principal |
| HTTP 200, active string "true" | Reject wrong type unless contract explicitly permits |
| HTTP 200, malformed JSON | Protocol failure; no principal |
| HTTP 401/403 | RS caller authentication/authorization failure |
| HTTP 429 | Throttled/unavailable; bounded behavior |
| HTTP 5xx/timeout/TLS error | Validation unavailable; fail closed |

### 6.4. Scope parsing compatibility

Nếu AS trả scope theo RFC 7662 dạng space-delimited string, adapter phải split theo contract, không tách dấu phẩy hoặc substring match. Test duplicate, empty, unknown, case-sensitive và unexpected whitespace.

### 6.5. Audience representation

Test aud là string và array chỉ nếu AS contract cho phép cả hai. Nếu profile chỉ cho array, string phải reject. Missing aud khi resource profile yêu cầu phải fail closed.

### 6.6. Exp type and boundary

Test epoch seconds number, converted Instant theo adapter, wrong type, fractional/overflow value, missing exp và now==exp. Không parse timestamp từ raw opaque token.

### 6.7. Caller authentication compatibility

RS caller secret/cert/key rotation cần test old/new credential overlap, bad credential, expired certificate, key ID/JWKS change và least-privilege AS authorization. AS caller 401/403 không phải end-user insufficient_scope.

## 7. Metadata normalization và principal compatibility

Hai validators có thể trả dữ liệu khác shape; normalized principal contract phải loại bỏ ambiguity mà không làm mất trust context.

### 7.1. Common principal fields

| Field | Nguồn | Compatibility rule |
|---|---|---|
| issuerId | Verified JWT iss / configured AS identity | Namespaced, exact |
| subject | Verified sub | Preserve case/semantics |
| clientId | Verified claim/introspection metadata | Do not infer from request header |
| resourceAudience | Verified aud/profile | Must match API |
| scopes | Verified claim/AS response | Immutable exact set |
| tenantId | Trusted claim/AS contract/domain lookup | Not from untrusted header |
| expiresAt | Verified exp/profile | Server-side Clock |
| validationPath | Server classifier | Diagnostic only |
| policyVersion | Deployed config | Cache partition/migration telemetry |

### 7.2. Identity collision

sub=user-42 từ issuer A và sub=user-42 từ issuer B có thể là hai principals khác nhau. User identity key cần issuer/identity namespace. Không merge sessions/accounts chỉ dựa sub string.

### 7.3. Type conversion

Một JWT exp có thể được decoder trả Number/Instant tùy library; introspection adapter có thể convert theo JSON deserializer. Tests phải kiểm actual framework version, không dựa vào giả định mọi claim đều cùng Java type.

### 7.4. Missing vs empty

Missing scope, empty string và explicit no-scope response phải được định nghĩa riêng nếu AS contract phân biệt. Không biến missing scope thành default read/write.

### 7.5. Unknown claims

Bỏ qua custom claims không cần thiết nếu profile cho phép; reject wrong type đối với field security-critical. Giới hạn claim count/size để tránh metadata amplification.

### 7.6. No cross-path metadata merge

JWT path không lấy aud/tenant/scope từ introspection response cũ; opaque path không mượn JWT principal/cache. Normalizer nhận một verified result duy nhất.

## 8. Scope compatibility và authorization parity

Mục tiêu là cùng một quyền nghiệp vụ có semantics nhất quán dù credential được xác minh theo JWT hay opaque path.

### 8.1. Scope mapping matrix

| Business action | Legacy JWT scope | Opaque AS scope | Expected |
|---|---|---|---|
| Read order | orders:read | orders:read | Same permission |
| Create order | orders:write | orders:write | Same permission |
| Cancel order | orders:cancel | orders:cancel | Same permission |
| Export orders | orders:read AND orders:export | Same AND | Same permission |
| Delete order | orders:delete | orders:delete | Same permission |

Nếu legacy JWT dùng claim scp hoặc authorities còn AS opaque dùng scope, mỗi adapter phải map đúng semantics. Không prefix-match, wildcard hoặc tự nâng quyền.

### 8.2. Exact scope matching

Sai:

~~~java
authority.startsWith("SCOPE_orders:")
~~~

Đúng:

~~~java
"SCOPE_orders:cancel".equals(authority)
~~~

Test case-sensitive behavior nếu scope profile case-sensitive. orders:cancel-preview không được khớp orders:cancel.

### 8.3. AND/OR parity

hasAnyAuthority thường biểu diễn OR. Nếu export yêu cầu cả orders:read và orders:export, phải dùng combined AuthorizationManager hoặc method-security expression rõ ràng. Test:
- read-only → deny.
- export-only → deny.
- read + export → pass.
- unrelated admin/role string → không tự cấp quyền trừ mapping được phê duyệt.

### 8.4. Scope downgrade

Một token opaque mới có ít scopes hơn JWT cũ phải bị giảm quyền. Không giữ old authorities trong session, server-side principal cache, browser state hoặc thread-local context sau khi Client chuyển token.

### 8.5. Scope upgrade

Nếu token opaque mới có scope mới, chỉ chấp nhận nếu AS grant/consent/Client registration đã cấp. RS không tự suy từ role hoặc từ JWT cũ rằng Client xứng đáng có scope mới.

### 8.6. Domain authorization parity

Scope chỉ nói loại operation. Cả hai paths vẫn cần cùng tenant membership, owner/delegation, object state và business rules. Một token có orders:read không tự đọc mọi tenant/order.

### 8.7. Policy version test

Khi đổi mapping, kiểm legacy và opaque principal cùng policy version cho ra decision mong muốn; cache entries mang mapping version cũ phải invalidated/revalidated.

## 9. API compatibility: HTTP status, headers và response bodies

Client có thể không biết token format, nhưng phụ thuộc API semantics. Đừng để migration đổi behavior ngẫu nhiên.

### 9.1. Status semantics

| Condition | Typical response | Client interpretation |
|---|---|---|
| Missing Bearer | 401 challenge | Obtain/attach access token |
| Invalid/inactive/expired/wrong audience | 401 invalid_token | Refresh/re-auth according to flow |
| Valid token, missing scope | 403 insufficient_scope | Permission/consent issue |
| Valid scope, wrong tenant/owner | 403 or 404 | Domain access denied |
| AS/JWKS unavailable | API-specific 5xx (often 503) | Retry with backoff; do not assume token invalid |
| Rate limited | 429 where applicable | Respect Retry-After |

Status mapping phải theo API contract và RFC semantics; Spring exception translation cần test cụ thể.

### 9.2. WWW-Authenticate compatibility

Ví dụ invalid token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Ví dụ thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
Cache-Control: no-store
~~~

Không đưa raw token, full scope grants, AS internal error hoặc Client secret vào challenge.

### 9.3. Dependency unavailable không phải invalid_token

Nếu AS introspection timeout, RS chưa có bằng chứng token inactive. Một API có thể trả 503 theo contract, giúp Client phân biệt transient server failure với 401 cần refresh. Không trả 401 invalid_token chỉ vì remote call thất bại.

### 9.4. Error body compatibility

Nếu API dùng Problem Details hoặc custom JSON, giữ schema fields ổn định. Không thay message code/field names trong migration nếu Client phụ thuộc; nếu phải thay, version API hoặc contract có sunset.

### 9.5. 404 concealment

Một tenant/owner denial có thể trả 404 để giấu object existence. Test cả response body/header và timing/leakage; không đổi thành insufficient_scope nếu scope đã đúng.

### 9.6. Header/caching behavior

- Cache-Control phù hợp protected data.
- Vary/authorization-aware cache policy nếu có proxy.
- CORS expose WWW-Authenticate nếu browser client cần.
- Không redirect POST Authorization sang arbitrary host.
- Không chấp nhận token trong URL query nếu profile cấm.

### 9.7. Idempotency và retry compatibility

Client có thể retry khi 503/timeout. Protected write APIs cần idempotency semantics; RS validation failure phải xảy ra trước mutation, còn response bị mất sau mutation phải được xử lý theo idempotency key. Không retry 403 thiếu scope vô hạn.

## 10. Client compatibility: issuance, storage, refresh và logout

### 10.1. Client không nên phụ thuộc JWT internals

Opaque token không có claims mà Client được phép decode. Nếu Client hiện đọc exp/sub/scope từ JWT:
- Chuyển sang metadata từ token response theo OAuth contract.
- Dùng API capability/authorization response nếu UI cần.
- Không parse opaque string hoặc đoán prefix thành user identity.
- Giữ access token như credential secret.

### 10.2. Token response contract

Client kiểm token_type, expires_in, refresh_token nếu được cấp và scope theo token endpoint response contract. Không yêu cầu JWT-specific claims trong access token string. Nếu AS trả expires_in, Client dùng để lên lịch refresh với margin.

### 10.3. Refresh behavior

- Refresh token chỉ gửi tới AS token endpoint.
- Không gửi refresh token tới Resource API.
- Rotation/reuse detection behavior cần tương thích Client.
- Concurrent refresh phải được serialize/single-flight.
- invalid_grant yêu cầu re-auth theo contract, không retry vô hạn.
- Token refresh không được làm mất granted scopes ngoài ý muốn.

### 10.4. Browser/mobile/backend storage

| Client type | Storage guidance | Compatibility checks |
|---|---|---|
| Browser SPA | Prefer BFF/secure session pattern where suitable; avoid long-lived JS storage | Cookies/CSRF/CORS/refresh behavior |
| Mobile | OS secure storage/Keychain/Keystore | Upgrade/offline/backup/session migration |
| Backend confidential | Protected server-side token cache/secret store | Client auth and refresh rotation |
| CLI/desktop | OS credential store | Logout and credential revocation |
| Service-to-service | Workload identity/client credentials | Token cache per audience/client |

Không copy production tokens vào support tickets, crash logs, analytics hoặc test fixtures.

### 10.5. Logout và revoke

Client logout local session không nhất thiết revoke AS refresh/access tokens. Contract phải nói rõ:
- Local logout behavior.
- Refresh token revoke/rotation.
- Access token revocation semantics.
- Positive cache maximum revoke lag.
- Other devices/session invalidation.

### 10.6. Backward-compatible Client versions

Nếu Client v1 assume JWT claims, có thể giữ JWT issuance cho cohort v1 trong drain window; không phát opaque token cho Client chưa sẵn sàng. Nếu Client v1 có thể nâng cấp mà không decode access token, test trước rồi mở cohort.

### 10.7. Refresh session còn sống không có nghĩa access token cũ còn hợp lệ

Phân biệt access token drain, refresh token rotation và long-lived login session. Có thể session còn tồn tại nhưng AS cấp opaque access token mới sau refresh; không cần giữ legacy JWT acceptance mãi.

## 11. Spring Security/Boot compatibility matrix

Framework upgrade có thể đổi default bean wiring, exception mapping, claim conversion, request matcher hoặc reactive context. Migration cần test theo BOM thực tế.

### 11.1. Stack dimensions

| Dimension | Servlet | Reactive |
|---|---|---|
| Main chain | SecurityFilterChain | SecurityWebFilterChain |
| Configuration API | HttpSecurity | ServerHttpSecurity |
| JWT validation | JwtDecoder / JWT resource server | ReactiveJwtDecoder |
| Opaque validation | OpaqueTokenIntrospector | ReactiveOpaqueTokenIntrospector |
| Request tests | MockMvc / HTTP integration | WebTestClient |
| Error boundary | AuthenticationEntryPoint / handlers | ServerAuthenticationEntryPoint / handlers |
| Context | SecurityContextHolder | Reactor Context / reactive security context |

### 11.2. Không trộn APIs

Một sample Servlet không tự chạy trên WebFlux. Không gọi synchronous introspection trên event loop. Reactive wrapper phải trả Mono và giữ context propagation/cancellation.

### 11.3. Version matrix

Test supported combinations của:
- Spring Boot version.
- Spring Security version/BOM.
- Java runtime.
- Servlet container hoặc Reactor Netty.
- Micrometer/OTel tracing bridge.
- HTTP client implementation.
- AS protocol/profile version.

Không liệt kê version không được tổ chức support. Pin dependencies và scan deprecations/behavior changes.

### 11.4. Framework default behavior cần kiểm

- Opaque principal attribute types.
- Scope-to-authority conversion.
- JWT decoder algorithms/issuer/audience validators.
- Matcher order and chain selection.
- CSRF default behavior.
- Authentication exception mapping.
- HTTP client timeout/redirect/SSL settings.
- Reactive context/cancel behavior.
- Observation/tracing instrumentation duplication.

### 11.5. Test actual bean selection

Nếu có custom introspector/decoder, @Primary, @Qualifier hoặc multiple SecurityFilterChains, integration test phải chứng minh chain thật sử dụng đúng bean. Một unit test custom validator đứng riêng không chứng minh Spring wiring.

### 11.6. Method security

Nếu dùng @PreAuthorize, bật method-security feature phù hợp stack và gọi qua Spring proxy. Test cả invocation thật và trường hợp self-invocation/internal call không đi qua proxy.

### 11.7. Actuator/health compatibility

Framework upgrade có thể đổi endpoint exposure/security matcher. Test readiness/liveness, metrics và admin endpoints không bị public ngoài ý muốn hoặc bị bearer policy chặn gây orchestration failures.

## 12. Gateway, reverse proxy và network compatibility

### 12.1. Authorization header forwarding

Kiểm Gateway/proxy:
- Forward đúng một Authorization header.
- Reject hoặc xử lý duplicate header theo policy.
- Không lower/strip header sai.
- Không log value.
- Không đổi Bearer token qua URL/query.
- Không cache protected responses theo URL mà bỏ qua identity.

### 12.2. Forwarded headers

Nếu RS dựa trusted proxy headers, phải cấu hình trusted proxies và strip incoming spoofed values. X-User/X-Scope/X-Tenant do Internet Client gửi không phải authenticated metadata.

### 12.3. Direct backend access

Test gọi RS trực tiếp qua internal service/load balancer; nếu bypass Gateway được, RS vẫn phải authenticate và authorize. Nếu kiến trúc tin proxy, chứng minh mTLS/workload identity và header replacement end-to-end.

### 12.4. CORS/preflight

Browser Client có thể gửi OPTIONS preflight không có Bearer token. Kiểm CORS policy cho allowed origins/methods/headers và expose WWW-Authenticate nếu cần; preflight success không cấp quyền vào protected business operation.

### 12.5. TLS termination và mTLS

Kiểm đúng hop terminate TLS/certificate; một header forwarded certificate chỉ đáng tin khi được trusted proxy overwrite và protected. Test certificate rotation và wrong certificate rejection.

### 12.6. DNS/egress

Introspection endpoint không lấy từ request; egress chỉ tới approved AS. Test DNS failover, TLS hostname verification, redirects và network policies ở staging.

### 12.7. Header size and proxy limits

JWT và opaque token có thể có length khác nhau. Kiểm max header size qua Gateway, ingress, service mesh, application server; reject oversized credentials an toàn thay vì truncate hoặc parse một phần.

## 13. Mixed-version deployment và rolling update

### 13.1. Replica skew

Trong rolling deployment có thể cùng lúc tồn tại:
- RS old: JWT-only.
- RS new: dual.
- RS newest: opaque-only.

Nếu AS phát opaque cho mọi Client khi còn RS JWT-only replicas, request routing có thể ngẫu nhiên 401 theo Pod. Compatibility matrix phải cấm tổ hợp đó.

### 13.2. Safe rollout ordering

1. Deploy RS dual-capable trước, vẫn legacy-only acceptance nếu cần.
2. Verify tất cả replicas/regions có dual-capable policy version.
3. Configure AS registration/opaque issuance cho canary cohort.
4. Canary Client nhận opaque token.
5. Mở rộng cohort khi gates pass.
6. Ngừng JWT issuance, drain old tokens.
7. Deploy opaque-only RS.
8. Remove JWT trust sau exit criteria.

### 13.3. Readiness version gate

Pod mới chỉ ready khi config/profile version được load và required secrets/trust material có mặt. Nhưng readiness không nên ping AS liên tục hoặc làm toàn fleet unready trong outage. Kiểm local config prerequisites và dependency health riêng.

### 13.4. Feature flag atomicity

Flag chọn acceptance path phải versioned, audit và nhất quán. Một phần Pods không được vô tình ở OPAQUE_ONLY trong khi AS chưa sẵn sàng hoặc Clients chưa migrated.

### 13.5. Rolling rollback

Rollback về dual-capable RS chỉ an toàn nếu JWT trust còn hợp lệ và không compromise. Không rollback về old JWT-only RS nếu Client đã nhận opaque tokens trừ khi AS issuance/Client routing được chuyển đổi có kiểm soát.

### 13.6. Cache schema compatibility

Nếu cache entry schema thay đổi, old/new replicas có thể đọc sai hoặc reuse metadata thiếu fields. Version cache keys/schema; không để old code bỏ qua new required audience/profile metadata.

### 13.7. Distributed config consistency

Kiểm policy version và expected state trên toàn fleet/region. Không chỉ xem deployment controller đã hoàn thành; verify runtime version metrics.

## 14. Test pyramid và test ownership

Một bộ compatibility tests cần nhiều tầng; không tầng nào thay thế hoàn toàn tầng khác.

### 14.1. Tầng kiểm thử

| Tầng | Kiểm tra chính | Owner thường gặp |
|---|---|---|
| Unit | Classifier, claim parser, scope mapping, policy | RS team |
| Contract | AS issuance/introspection, API response schemas | AS + RS teams |
| Component | Spring filter chain, introspector, JWT decoder | RS team |
| Integration | RS ↔ AS/JWKS, Gateway ↔ RS | Platform/security |
| End-to-end | Client → Gateway → RS → AS → domain | Product/API teams |
| Compatibility | Supported version combinations | Release owner |
| Resilience/chaos | Timeout, TLS, outage, cache, mixed versions | SRE/platform |
| Security regression | No fallback, no privilege bleed, no secret leak | Security + engineering |
| Load/performance | QPS, p95/p99, cache hit, pool saturation | Performance/SRE |

### 14.2. Unit tests phải độc lập và deterministic

Inject Clock, fake AS/JWKS adapters, deterministic keys and fixtures. Không phụ thuộc Internet, production secrets hoặc shared mutable test accounts.

### 14.3. Contract tests phải kiểm wire format

Mocking Java interface ở RS không chứng minh form encoding, HTTP headers, JSON response parsing hoặc AS authentication. Có ít nhất một test ở HTTP boundary.

### 14.4. End-to-end tests cần synthetic users/clients

Dùng test tenant, dedicated Client registrations, restricted scopes và records giả. Không lấy production tokens/users để tái hiện.

### 14.5. Release gate phải tổng hợp bằng chứng

Một green unit suite không đủ nếu integration tests chưa chứng minh:
- Token classifier chọn path đúng.
- AS caller authentication và TLS đúng.
- Audience/exp/scope mapping đúng.
- Mixed-version deployment an toàn.
- No fallback/no side effects.
- Telemetry không lộ credentials.

## 15. Shared fixtures và versioned compatibility corpus

### 15.1. Vì sao cần shared fixtures?

AS và RS teams có thể tự tạo test JSON khác nhau; khi contract đổi, một bên cập nhật còn bên kia không biết. Shared fixture corpus giúp hai phía kiểm cùng dữ liệu và expected outcomes.

### 15.2. Fixture groups

~~~text
compatibility-fixtures/
  jwt/
    valid-read.json
    valid-cancel.json
    wrong-issuer.json
    wrong-audience.json
    expired.json
    future-nbf.json
    invalid-signature.json
    unsupported-algorithm.json
    wrong-token-class.json
  opaque/
    active-read.json
    active-cancel.json
    inactive.json
    wrong-audience.json
    expired.json
    missing-required-exp.json
    malformed-active.json
    wrong-scope-type.json
    wrong-audience-type.json
  client/
    token-response-v1.json
    token-response-v2.json
    refresh-rotated.json
    invalid-grant.json
  api/
    unauthorized-401.json
    insufficient-scope-403.json
    unavailable-503.json
~~~

Các file names chỉ là cấu trúc minh họa. Fixture chứa synthetic data; không lưu live tokens, real secrets, PII hoặc real signing private keys.

### 15.3. Fixture metadata

Mỗi fixture nên có:
- fixture_id ổn định.
- contract_version.
- token_path/classifier expected result.
- validator expected result.
- normalized principal expected fields (redacted/synthetic).
- authorization decision expected.
- HTTP response expected.
- no-side-effect expectation.

### 15.4. Fixture compatibility khi contract đổi

Không sửa âm thầm fixture cũ để làm tests pass. Thêm version mới hoặc ghi migration note, chạy old/new RS builds against supported profiles và yêu cầu AS/RS owners review.

### 15.5. Golden fixtures không phải token thật

JWT fixture có thể ký bằng test-only keypair; opaque fixture token string chỉ là fake identifier được AS stub hiểu. Không dùng real issuer private key hoặc token active trong production.

### 15.6. Negative fixture phải đủ gần production

Test malformed JSON, wrong numeric types, missing aud/exp, duplicated scope separators, huge response, unknown kid, wrong issuer, token namespace collision. Các fixture này thường bắt được compatibility drift mà happy path không thấy.

## 16. Contract testing AS token endpoint và introspection

### 16.1. Token endpoint provider contract

Test Client v1/v2:
- Grant type được hỗ trợ.
- Client authentication.
- Scope requested/granted.
- Audience/resource indicator.
- token_type semantics.
- expires_in và refresh behavior.
- Rotation/reuse detection.
- Error body/schema cho invalid_client/invalid_grant/invalid_scope.

### 16.2. Introspection consumer contract

RS gửi POST application/x-www-form-urlencoded. Test:
- Token parameter encode đúng, kể cả reserved characters trong synthetic token.
- token_type_hint nếu dùng.
- RS caller auth đúng.
- HTTP status/content type.
- Response body size và JSON parse.
- active field strict boolean.
- scope/aud/exp type.
- AS caller 401/403 và rate limiting.

### 16.3. Contract test không gửi real token ra console

HTTP test server/stub cần redact request body/header khi verbose logging bật. Một assertion failure chỉ hiển thị field name/status, không dump token marker.

### 16.4. Provider verification

AS team chạy same contract corpus against actual provider implementation. Nếu provider thay đổi response field/type, provider contract suite fail trước deploy.

### 16.5. Consumer verification

RS team chạy same corpus qua actual decoder/introspector/normalizer. Kiểm expected authorities và principal attributes sau conversion, không chỉ JSON parsing.

### 16.6. Backward-compatible response additions

Một AS có thể thêm optional field. RS phải ignore unknown non-critical fields theo contract nhưng reject malformed security-critical fields. Nếu field mới làm thay đổi semantics, bump profile version.

### 16.7. Contract version negotiation

Nếu nhiều RS versions support các introspection profile khác nhau, AS có thể cung cấp endpoint/version hoặc stable superset response. Không dựa vào implicit content negotiation không được document.

## 17. Component test: prove một token chỉ đi một path

### 17.1. Dispatcher pseudocode

~~~java
enum TokenKind {
    LEGACY_JWT, OPAQUE, UNKNOWN
}

interface TokenClassifier {
    TokenKind classify(String rawToken);
}

interface LegacyJwtValidator {
    VerifiedAccessPrincipal validate(String rawToken);
}

interface OpaqueValidator {
    VerifiedAccessPrincipal validate(String rawToken);
}

final class DualTokenAuthenticator {

    private final TokenClassifier classifier;
    private final LegacyJwtValidator jwt;
    private final OpaqueValidator opaque;

    DualTokenAuthenticator(
            TokenClassifier classifier,
            LegacyJwtValidator jwt,
            OpaqueValidator opaque) {
        this.classifier = classifier;
        this.jwt = jwt;
        this.opaque = opaque;
    }

    VerifiedAccessPrincipal authenticate(String rawToken) {
        return switch (classifier.classify(rawToken)) {
            case LEGACY_JWT -> jwt.validate(rawToken);
            case OPAQUE -> opaque.validate(rawToken);
            case UNKNOWN -> throw new InvalidCredentialException();
        };
    }
}
~~~

Đây là component-level pseudocode, không phải Spring Security built-in API. Trong production phải kiểm typed errors, raw token lifetime/memory handling, logging và framework integration.

### 17.2. Essential interaction assertions

- LEGACY_JWT: JWT validator invoked once, opaque validator never invoked.
- OPAQUE: opaque validator invoked once, JWT validator never invoked.
- UNKNOWN: neither invoked.
- JWT signature error: propagate invalid JWT, no opaque fallback.
- Opaque timeout: propagate validation unavailable, no JWT fallback.
- JWKS unavailable: propagate validation unavailable, no opaque fallback.

### 17.3. Example test outline

~~~java
@Test
void invalidJwtMustNotFallBackToOpaqueIntrospection() {
    when(classifier.classify("legacy-fixture"))
        .thenReturn(TokenKind.LEGACY_JWT);

    when(jwt.validate("legacy-fixture"))
        .thenThrow(new InvalidCredentialException());

    assertThrows(
        InvalidCredentialException.class,
        () -> authenticator.authenticate("legacy-fixture"));

    verify(jwt, times(1)).validate("legacy-fixture");
    verifyNoInteractions(opaque);
}
~~~

Tên exception/class ở đây là application-defined. Test fixture không phải access token thật.

### 17.4. Test opaque unavailable

OpaqueValidator throw typed ValidationUnavailableException; verify JWT validator never invoked. Đừng assert chung RuntimeException nếu application cần map 503 khác invalid_token.

### 17.5. Test concurrency/context isolation

Chạy đồng thời JWT user A và opaque user B; không cross-contaminate SecurityContext, ThreadLocal, Reactor Context, authorities hoặc normalized principal. Dùng barriers/concurrency tests để phát hiện state singleton mutable.

### 17.6. Test classifier call count không đủ

Cần thêm tests cho full SecurityFilterChain raw Authorization header, vì custom dispatcher unit tests không chứng minh framework chọn đúng AuthenticationProvider.

## 18. Servlet/WebFlux integration testing với raw Bearer header

### 18.1. Mục tiêu

Một request phải đi từ HTTP boundary qua SecurityFilterChain/SecurityWebFilterChain và đúng token validation path. Mock principal helper có ích cho authorization tests nhưng bypass classifier/JWT/JWKS/introspection.

### 18.2. Servlet test

Dùng MockMvc hoặc HTTP test server với:
- SecurityFilterChain thật.
- Synthetic Bearer header.
- JWT test key/JWKS stub.
- AS introspection HTTP stub.
- Test domain repository/event publisher.

Assert status, WWW-Authenticate, path call count, normalized principal, authorization decision và no side effects.

### 18.3. WebFlux test

Dùng WebTestClient với SecurityWebFilterChain thật và ReactiveOpaqueTokenIntrospector/ReactiveJwtDecoder. Verify Mono success/error/cancel, Reactor Context, no blocking và same path selection.

### 18.4. Example HTTP assertions

~~~java
mockMvc.perform(get("/api/orders/123")
        .header(
            HttpHeaders.AUTHORIZATION,
            "Bearer synthetic-opaque-fixture"))
    .andExpect(status().isOk());

verify(opaqueValidator, times(1))
    .validate("synthetic-opaque-fixture");
verifyNoInteractions(jwtValidator);
~~~

Đây là outline; imports, endpoint fixtures và test dependencies tùy dự án. Trong test output thật, không dump raw Authorization header khi assertion fail.

### 18.5. Test authentication trước controller

Với invalid token, verify controller/service/repository không được gọi. Với valid token thiếu scope, verify authentication pass nhưng authorization deny trước mutation.

### 18.6. Test error handler

Raw Bearer + AS timeout cần đúng application error mapping. @RestControllerAdvice có thể không bắt mọi authentication exception xảy ra trước controller; kiểm entry point/filter chain handler thực.

### 18.7. Test route matching

Test HTTP method, exact route, nested route, trailing slash, encoded path, unknown path, actuator/admin route và direct backend. Đừng chỉ test một happy route.

## 19. Client compatibility testing

### 19.1. Contract cho Client versions

| Test | Client v1 | Client v2 |
|---|---|---|
| Parse token response | Legacy expectations | New contract |
| Decode JWT access token | May exist historically | Must not require |
| Store access token | Existing secure store | Secure opaque storage |
| Read expiration | JWT claim or response metadata | Token response expires_in |
| Refresh token | Legacy flow | Rotated flow per contract |
| Attach Authorization | Bearer | Bearer |
| Handle 401 invalid_token | Refresh/re-auth policy | Same contract |
| Handle 403 insufficient_scope | Show permission denial | Same contract |
| Handle 503 unavailable | Bounded retry | Bounded retry |
| Logout/revoke | Legacy behavior | New token/session policy |

### 19.2. Test matrix theo Client release

Test oldest supported Client, current stable, next release, mobile platforms, backend confidential clients và offline/long-suspended devices. Không chỉ test latest browser build.

### 19.3. Token storage migration

Test Client không ghi token vào analytics/crash logs, không decode opaque string, không lưu trong insecure storage, không backup credential ra nơi không tin cậy. Kiểm logout và account switching clear đúng cached token/session.

### 19.4. Refresh race and rotation

Chạy nhiều requests khi access token gần hết hạn. Chứng minh Client chỉ thực hiện refresh flow phù hợp, handle rotation/reuse detection, không gửi refresh token đến Resource API và không lặp vô hạn invalid_grant.

### 19.5. Client/API backward compatibility

Nếu 401/403 body/header đổi, Client parser phải vẫn xử lý. Kiểm WWW-Authenticate có thể không được expose qua CORS nếu thiếu Access-Control-Expose-Headers.

### 19.6. Old Client sunset

Nếu Client v1 chỉ hiểu JWT, nó phải tiếp tục nhận JWT trong window hoặc bị buộc upgrade/re-auth theo policy. Không phát opaque token rồi kỳ vọng Client tự thích nghi.

## 20. Cache, revocation và lifecycle compatibility tests

### 20.1. Hai cache khác mục đích

- JWT JWKS cache: public signing key freshness/rotation.
- Opaque introspection cache: active metadata freshness/revoke lag.

Không dùng chung keyspace, TTL hoặc invalidation assumptions.

### 20.2. Positive cache tests

- Cache miss → remote introspection.
- Verified active=true → cache entry đúng trust context.
- Cache hit → không cần AS call trong hard TTL.
- Cache expiration → fresh introspection.
- Token exp → cache không sống quá exp.
- Policy version/audience/AS caller change → entry cũ không reuse.
- Cache backend outage → bounded AS call hoặc fail closed.

### 20.3. Revocation test timeline

~~~text
t0: AS returns active=true, orders:cancel.
t1: RS caches positive state with hard TTL.
t2: AS revokes token.
t3: RS may use cached state only inside approved lag budget.
t4: hard TTL expires.
t5: RS re-introspects; active=false; request denied.
~~~

Dùng fake Clock/Ticker để kiểm chính xác; không dựa Thread.sleep dài hoặc wall clock CI.

### 20.4. No sliding TTL

Mỗi cache hit không reset security freshness deadline. Test repeated hits trước expiry không kéo dài thời gian accept sau revoke.

### 20.5. Cache key isolation

Hai tokens cùng subject nhưng scopes khác nhau không chia sẻ authorities. Hai issuers cùng sub không chia sẻ principal. Opaque entry không được JWT validator sử dụng.

### 20.6. Revocation propagation

Đo AS revoke đến RS deny trên mọi replicas/regions; kiểm invalidation event, TTL, negative cache và stale replicas. Không hứa revoke tức thời nếu contract chỉ bounded TTL.

### 20.7. Sender binding on cache hit

DPoP proof/jti replay và mTLS certificate binding vẫn phải được kiểm mỗi request; cached active metadata không thay proof-of-possession.

## 21. Error semantics compatibility

### 21.1. Failure taxonomy

| Failure | Meaning | Expected handling |
|---|---|---|
| Missing Bearer | No credential | 401 challenge |
| JWT invalid signature | Credential invalid | 401 invalid_token |
| JWT wrong issuer/aud/exp | Profile invalid | 401 invalid_token |
| Opaque active=false | AS says inactive | 401 invalid_token |
| Opaque wrong audience/expired | RS profile invalid | 401 invalid_token |
| Valid token, missing scope | Authorization denied | 403 insufficient_scope |
| Valid scope, wrong tenant/owner | Domain denial | 403/404 |
| AS HTTP 401/403 | RS caller integration issue | Fail closed, ops alert |
| AS timeout/TLS/429/5xx | Validation unavailable | Fail closed, application-specific 5xx |
| JWKS unavailable | JWT validation unavailable | Fail closed, application-specific 5xx |
| Unknown classifier | No trusted path | Reject |
| Policy/config unavailable | Deployment fault | Not ready/fail startup |

### 21.2. HTTP status is part of compatibility

Client có thể refresh khi 401, không refresh khi 403 và retry với backoff khi 503. Nếu RS đổi AS timeout từ 503 sang 401, Client có thể gây login/refresh storm.

### 21.3. WWW-Authenticate

Test realm, error và safe challenge attributes theo RFC 6750. Không đưa full scope list, subject hoặc raw token vào header.

### 21.4. Error body schema

Giữ stable error code/message structure hoặc version API khi thay đổi. Internal AS errors không nên lộ cho Client.

### 21.5. Retry-After

Nếu AS overload làm RS trả 503/429 theo API contract, cân nhắc Retry-After để Client có bounded retry. Không đưa AS topology/secret details.

### 21.6. 403 source

Phân biệt insufficient_scope với CSRF, WAF, IP ACL và domain denial. Một test chỉ assert 403 không chứng minh OAuth scope handler hoạt động.

## 22. Observability compatibility và migration metrics

Khi hai validation paths cùng tồn tại, telemetry phải cho biết token được xác minh bằng path nào, outcome nào và cohort nào đang sử dụng, nhưng không được thu credential.

### 22.1. Metrics cần có

| Metric (đề xuất) | Dimensions | Ý nghĩa |
|---|---|---|
| token_validation_total | path, outcome, service | JWT vs opaque success/failure |
| jwt_validation_failure_total | issuer ID allowlist, reason enum | JWT signature/claim failures |
| opaque_introspection_total | AS ID, outcome | AS call volume |
| opaque_introspection_duration | AS ID, bounded outcome | Remote latency |
| opaque_cache_hit_ratio | resource/profile class | Cache efficiency |
| legacy_jwt_requests_total | route template, service | Legacy drain progress |
| opaque_requests_total | route template, service | Opaque adoption |
| unknown_classifier_total | service, cohort | Unknown namespace trend |
| authorization_denials_total | reason, policy version | Scope/tenant/object denial |
| validation_unavailable_total | path, dependency error class | Infrastructure failures |

Đây là metric names gợi ý, không phải framework defaults. Không label theo raw token, token fingerprint, subject, email, order ID hoặc arbitrary tenant ID.

### 22.2. Adoption ratio

~~~text
opaque_share =
  authenticated_opaque_requests
  /
  (authenticated_opaque_requests + authenticated_legacy_jwt_requests)
~~~

Định nghĩa rõ route/cohort/time window và loại synthetic probes nếu không thuộc denominator. Dùng counters/histograms không phụ thuộc trace sampling.

### 22.3. Error breakdown

Phải phân biệt:
- JWT signature/issuer/audience/expiration invalid.
- Opaque active=false.
- Opaque AS caller unauthorized.
- Opaque AS unavailable.
- Unknown/ambiguous classifier.
- Common scope/tenant/owner denial.

Không gộp tất cả thành invalid_token hoặc 401.

### 22.4. Safe trace attributes

~~~text
token.validation.path = legacy_jwt | opaque
token.validation.outcome = valid | invalid | unavailable
migration.mode = DUAL_VALIDATION | OPAQUE_ONLY
migration.policy.version = opaque-migration-v2
authorization.reason = missing_scope | tenant_denied | owner_denied
~~~

Các attributes trên là custom enums/static IDs. Không ghi raw claims, access token, JWT compact string, subject hoặc full AS response.

### 22.5. W3C trace context

traceparent/tracestate/baggage là correlation context, không authentication. Incoming baggage do Client gửi là untrusted; scrub token/email/tenant grants trước khi propagate sang AS/vendor.

### 22.6. Sampling không đo migration

Nếu chỉ 1% traces được giữ, trace counts không thể dùng làm opaque adoption rate. Metrics phải giữ aggregate coverage độc lập với head/tail sampling. Security audit có pipeline riêng.

### 22.7. Alert conditions

- Unknown classifier tăng sau release.
- Opaque AS caller 401/403 tăng.
- active=false tăng nhưng AS latency bình thường.
- JWT invalid signature/unknown kid tăng sau key rotation.
- Legacy JWT traffic không giảm trước sunset.
- Opaque share không tăng theo cohort.
- 403 missing_scope tăng sau policy change.
- AS/JWKS unavailable tăng.
- No-token canary xuất hiện trong telemetry (security incident).

## 23. Performance compatibility: so sánh đúng các paths

### 23.1. Latency model

JWT local verification chủ yếu tiêu tốn CPU/cache key lookup; opaque miss thêm remote AS network latency. Opaque positive cache hit có thể gần local path nhưng cần cache lookup và freshness checks.

~~~text
JWT request:
  parse + signature verify + claims + authorization

Opaque cache hit:
  token fingerprint/cache lookup + freshness + profile + authorization

Opaque cache miss:
  token fingerprint/cache lookup + AS HTTP introspection
  + response/profile validation + authorization
~~~

### 23.2. Đo theo path, không chỉ API aggregate

So sánh:
- JWT p50/p95/p99.
- Opaque cache-hit p50/p95/p99.
- Opaque cache-miss p50/p95/p99.
- AS introspection latency and error rate.
- CPU/JWKS refresh vs AS QPS.
- Connection pool queue/concurrency.
- Heap/GC and cache churn.

### 23.3. Capacity approximation

~~~text
AS QPS ≈ API authenticated request rate × opaque cache miss ratio
~~~

Nếu có retry, concurrent misses, nhiều RS replicas hoặc no-cache high-risk routes, AS QPS thực tế có thể cao hơn. Load tests phải mô phỏng unique-token bursts và cold caches.

### 23.4. Warm cache và cold cache

Một benchmark chỉ warm cache có thể che latency/outage risk của opaque path. Test:
- Cold start sau rolling deployment.
- Cache flush/eviction.
- Unique token spray.
- AS slow but available.
- AS unavailable.
- Shared cache outage.
- Burst refresh from Clients.

### 23.5. Không đánh đổi security để đạt latency

Không tăng TTL vượt revocation budget, không bỏ audience/exp/sender proof checks, không cache authorization decision theo subject để giảm AS calls. Tối ưu connection pools, AS capacity, token lifetime và bounded caching theo risk.

### 23.6. Performance regression thresholds

Đặt threshold theo SLO/traffic thật và confidence window. Tách expected dependency latency của cache miss khỏi regression của local JWT verifier. Nếu p99 tăng nhưng success rate ổn định, kiểm AS/network/cache; nếu 401 tăng, kiểm contract/classification trước tối ưu.

## 24. Resilience và chaos compatibility tests

### 24.1. Failure injection matrix

| Injected failure | Expected behavior |
|---|---|
| AS timeout | Opaque path unavailable, no JWT fallback |
| AS HTTP 429 | Bounded retry/backoff, no retry storm |
| AS HTTP 5xx | Circuit/bulkhead; fail closed |
| AS TLS certificate mismatch | Reject connection |
| RS caller secret invalid | Caller unauthorized, no user-scope mapping |
| JWKS timeout | JWT path unavailable, no opaque fallback |
| Unknown JWKS kid flood | Bounded refresh |
| Cache unavailable | Fresh AS call if budget allows, else fail closed |
| Policy config missing | Startup/readiness fail safe |
| Secret manager unavailable | No permissive default credential |
| Gateway strips Authorization | Protected endpoint denies |
| One replica old, one new | Behavior follows supported matrix, no random path |
| Telemetry exporter down | Auth decision unaffected |
| Clock drift | Exp/nbf tests and alert; no unlimited leeway |
| AS regional failover | Trusted endpoint/cert/caller context valid |

### 24.2. Token spray

Sinh nhiều random JWT-shaped và opaque-prefixed strings. Đo CPU, JWKS refresh, AS QPS, memory, classifier outcomes, rate limits và queue depth. Unknown/inactive credentials vẫn bị reject; instrumentation không được làm service cạn tài nguyên.

### 24.3. Concurrent same-token requests

Test nhiều requests cùng một opaque token khi cache miss. Nếu có single-flight, verify một bounded logical introspection per instance, cancellation đúng và response chỉ chia sẻ cùng cache/trust key.

### 24.4. Concurrent different-token requests

Test nhiều tokens khác nhau cùng sub/client_id nhưng grants khác nhau; không được cross-share principal/scopes. Bulkhead giới hạn tổng remote calls.

### 24.5. Clock and TTL tests

Dùng fake Clock/Ticker để test exp, cache hard TTL, revocation timeline, nbf và leeway. Không dựa sleep kéo dài trong CI hoặc giờ hệ thống có thể thay đổi.

### 24.6. Chaos test không chạy trên production credentials

Dùng synthetic Clients/tokens/keys và isolated tenant. Không phá production AS/JWKS hoặc revoke customer tokens để thử.

### 24.7. Recovery assertions

Sau khi AS/JWKS hồi phục, verify fresh validation, revoke status, cache freshness, retry drain, no stale authority, no fallback và error metrics trở về baseline.

## 25. Security compatibility và regression testing

### 25.1. Token confusion

- JWT malformed/signature invalid không được thử introspection.
- Opaque inactive/timeout không được thử JWT.
- Unknown namespace reject.
- Client header không chọn validator.
- Token namespace collision làm config fail.

### 25.2. Privilege escalation

- Không union scopes giữa JWT và opaque tokens.
- Không reuse principal cache theo subject/client ID.
- Không prefix-match scopes.
- Exact audience/resource validation.
- Tenant/object checks không bị bỏ.
- Old session/principal không sống sau token switch nếu policy yêu cầu clear.

### 25.3. Replay/sender constraint

Nếu DPoP/mTLS được dùng:
- Invalid proof/cert reject.
- Wrong ath/htm/htu/jkt/certificate reject.
- Reused jti reject theo replay policy.
- Cache hit không bỏ qua proof.
- Legacy và opaque paths có sender-binding semantics được document.

### 25.4. Secrets and telemetry

Synthetic canaries kiểm không có:
- Authorization Bearer.
- JWT compact token.
- Opaque token.
- Refresh token/authorization code.
- RS introspection Basic/private-key credential.
- DPoP proof/private key.
- Full introspection response/claims.

Kiểm app logs, auto-instrumentation, collector, vendor raw export, CI artifacts và exception messages.

### 25.5. BOLA and API abuse

Test cross-tenant/order IDs, mass assignment, alternate route/method, pagination/export, bulk endpoints và object-level authorization. JWT/opaque path không được làm domain layer khác nhau.

### 25.6. Fuzz inputs

Fuzz Authorization header parsing, token length, compact JWT segments, Unicode, control chars, duplicate headers, malformed JSON, oversized AS response và custom claim types. Assert bounded CPU/memory, no crash/leak and reject safely.

### 25.7. Mutation tests

Cố ý:
- Bỏ aud validator.
- Bỏ exp validator.
- Thay AND bằng OR.
- Bỏ tenant filter.
- Cho invalid JWT fallback introspection.
- Cho AS timeout fallback JWT.
- Cache theo subject.
- Sliding TTL vô hạn.
- Bật HTTP body capture.
Test suite phải fail tương ứng.

## 26. Mixed-version deployment compatibility tests

### 26.1. Supported rolling combinations

~~~text
Release sequence:
  RS-v1 JWT-only
  RS-v2 dual-capable (initially legacy acceptance)
  AS-v2 canary opaque issuance
  Client-v2 opaque cohort
  RS-v3 opaque-only
~~~

### 26.2. Test old/new replicas cùng lúc

Trong rolling update:
- Request với JWT legacy tới old và new RS theo supported policy.
- Opaque token chỉ route tới RS dual-capable hoặc opaque-only.
- Không để load balancer gửi opaque tới JWT-only RS.
- Không để opaque-only policy rollout trước khi all Clients/AS readiness đạt criteria.
- Config/policy version được quan sát theo replica.

### 26.3. Old AS/new RS

RS dual mới có thể cần tương thích response profile cũ. Nếu AS chưa trả required aud/exp, strict profile phải reject hoặc migration phải nâng AS trước; không âm thầm bỏ requirement.

### 26.4. New AS/old RS

AS không được cấp opaque token cho cohort đi tới RS JWT-only. Feature flags/Client registry phải giữ legacy issuance cho cohort đó đến khi RS sẵn sàng.

### 26.5. Rolling cache schema

Old RS không được parse new cache entry rồi mặc định field mới là optional nếu field đó security-critical. Version cache namespace/schema; incompatible entry bị miss và revalidate, không reuse permissively.

### 26.6. Multi-region tests

Mỗi region cần đúng AS endpoint, TLS trust, caller credentials, issuer/resource config, policy version và revocation consistency. Test failover cross-region, stale DNS and replica skew.

### 26.7. Config rollback

Rollback RS binary nhưng giữ new AS issuance có thể làm opaque token đi tới JWT-only validator. Rollback plan phải đồng bộ AS issuance, Client cohort routing và RS policy; không chỉ rollback container image.

## 27. Test data, environment và secret hygiene

### 27.1. Environment matrix

| Environment | AS/JWKS | Credentials | Data |
|---|---|---|---|
| Unit | In-memory fake | None/test-only | Synthetic |
| Component | Stub server | Ephemeral test secret/key | Synthetic |
| Integration | AS sandbox + JWKS stub | Test Client credentials | Isolated test tenant |
| Staging | Staging AS/JWKS | Staging secrets | Non-production |
| Production smoke | Approved production AS | Dedicated least-privilege test Client | Isolated probe resources |

### 27.2. Không dùng production token làm fixture

Live token có thể bị revoke, expire hoặc leak. Test corpus phải tái tạo behavior bằng synthetic tokens và test signing keys.

### 27.3. Signing key separation

Không bao giờ copy production JWT signing private key vào test. Public JWKS có thể được dùng nếu hợp lệ và policy cho phép; private test keypair phải tách hoàn toàn.

### 27.4. Synthetic opaque tokens

Opaque token string trong test là fake identifier; AS stub map nó tới fixture active/inactive. Không cần giống production token entropy để kiểm parser, trừ khi test entropy/length riêng với synthetic values.

### 27.5. Secret injection

Integration tests lấy secrets ephemeral từ CI secret manager hoặc generate test keys. Không ghi secrets vào command line/process arguments nếu chúng xuất hiện trong process listings; không echo env variables.

### 27.6. Cleanup

Sau test, revoke test grants/tokens nếu AS sandbox giữ state, xóa ephemeral keys/credentials và giữ artifacts đã redact. Không dump raw Authorization header khi test fail.

### 27.7. Test isolation

Mỗi suite có unique test client/tenant namespace để test parallel không ảnh hưởng nhau. Không share refresh token hoặc mutable authorization state giữa parallel tests.

## 28. Compatibility release gates và go/no-go criteria

### 28.1. Gate trước khi bắt đầu canary

- Contract AS–RS approved.
- Token classifier unambiguous.
- Both validators strict and no fallback.
- Client cohort identified.
- AS capacity/credentials/TLS ready.
- Common authorization parity suite green.
- Cache/revocation budget approved.
- Telemetry redaction tests green.
- Rollback owner and sunset date recorded.

### 28.2. Gate tăng cohort

- Opaque token success rate trong supported cohort đạt target.
- 401/403 reasons giải thích được, không có unexpected profile mismatch.
- AS p95/p99/QPS và cache miss trong budget.
- Revocation probes trong lag budget.
- No token/secret canary leakage.
- No cross-tenant/privilege regression.
- Old Client versions vẫn theo supported contract.
- All RS replicas report expected policy version.

### 28.3. Gate opaque-only

- Legacy JWT issuance stopped.
- Legacy requests drain/expire/revoke.
- Oldest supported Client migrated hoặc retired.
- JWT namespace bị reject.
- No JWT JWKS fetch/validator fallback.
- AS opaque path capacity/reliability meets SLO.
- Rollback không cần re-enable compromised trust.
- Security/operations owners sign off.

### 28.4. No-go triggers

Dừng rollout ngay khi:
- Invalid JWT có thể fallback sang opaque.
- Opaque unavailable có thể fallback sang JWT.
- Audience/expiry/scope/tenant checks bị bỏ.
- Cross-path principal/cache bleed.
- Unauthorized business side effects.
- Secrets/tokens xuất hiện trong telemetry.
- Unknown token namespace được permit.
- AS/JWKS error mapping khiến Client retry storm.
- Mixed-version fleet có route tới validator không hỗ trợ.

### 28.5. Compatibility debt

Nếu giữ legacy support thêm thời gian, ghi owner, reason, sunset date và metric chứng minh mức sử dụng. Không để temporary dual mode trở thành permanent undocumented architecture.

## 29. Case study 1 — Client cũ vẫn decode JWT sau khi AS đổi opaque

### 29.1. Bối cảnh

AS bắt đầu phát opaque token cho mobile Client v2. Client v1 vẫn đọc JWT claims để lấy exp và scope, nên không hiểu token mới. Một số requests gửi token đến API nhưng UI cho rằng user không có quyền hoặc refresh liên tục.

### 29.2. Dấu hiệu

~~~text
AS issuance for cohort: opaque
Resource API: opaque introspection active=true
Client v1: token parsing/claim extraction failure
Client v2: normal
401 rate: normal or low
Client-side authorization/refresh errors: increased
~~~

### 29.3. Root cause

Client đã phụ thuộc implementation detail của access token format thay vì token response contract. Opaque token không được decode để đọc claims.

### 29.4. Test cần bổ sung

- Client v1/v2 contract tests với token response fixtures.
- Client không parse opaque string.
- expires_in/refresh scheduling từ token response metadata.
- Scope/capability UI không dựa raw access-token claims.
- invalid_grant/refresh rotation behavior.
- Offline upgrade/resume path.

### 29.5. Remediation

Giữ JWT issuance cho Client v1 trong bounded cohort/drain window hoặc yêu cầu Client upgrade/re-auth theo policy. Không ép opaque token lên Client chưa tương thích. Chỉ mở cohort sau khi Client v2 đã pass.

**Bài học:** API RS có thể tương thích trong khi Client vẫn không tương thích token response/format.

## 30. Case study 2 — RS dual-capable nhưng một replica còn JWT-only

### 30.1. Bối cảnh

Rolling update triển khai 70% RS replicas hỗ trợ dual validation; AS bật opaque issuance cho cohort. Load balancer vẫn route request tới 30% RS legacy.

### 30.2. Dấu hiệu

~~~text
Opaque token requests:
  RS-v2 replicas: pass
  RS-v1 replicas: 401

Same Client, same token, outcome varies by Pod.
Policy version metrics show mixed fleet.
~~~

### 30.3. Root cause

Rollout ordering sai: AS phát opaque trước khi toàn bộ RS instances sẵn sàng. Readiness chỉ kiểm process health, không kiểm config/policy version.

### 30.4. Test cần bổ sung

- Mixed replica integration test.
- Deployment rollout simulation.
- Policy version metrics/readiness gates.
- AS issuance feature flag only after all RS ready.
- Direct service/load balancer route coverage.
- Rollback test đồng bộ RS/AS/Client cohort.

### 30.5. Remediation

Hold opaque issuance, finish RS rollout, verify all regions/pods report expected policy version, then re-enable canary. Không đổi classifier unknown→JWT hoặc tắt auth để giảm lỗi.

**Bài học:** Compatibility phải xét cả fleet state, không chỉ một binary trên laptop.

## 31. Case study 3 — Scope mapping khác giữa JWT và introspection

### 31.1. Bối cảnh

Legacy JWT chứa scope trong claim scp dưới dạng array. AS introspection trả scope dạng space-delimited string. Adapter mới split theo dấu phẩy nên authorities bị mất hoặc gộp sai.

### 31.2. Dấu hiệu

~~~text
JWT principal:
  SCOPE_orders:read
  SCOPE_orders:cancel

Opaque principal:
  SCOPE_orders:read orders:cancel

Expected common scopes:
  {orders:read, orders:cancel}
~~~

### 31.3. Root cause

Adapters không tuân cùng scope parsing contract. Authorization layer nhận một authority string không tương đương.

### 31.4. Test cần bổ sung

- Provider fixture array/scp parsing theo legacy profile.
- Introspection fixture space-delimited scope.
- Exact normalized scope set.
- Empty/duplicate/unknown/whitespace/wrong-type negative cases.
- AND/OR route authorization parity.
- No prefix matching.

### 31.5. Remediation

Sửa parser ở đúng adapter, giữ source claim names/format versioned. Không sửa bằng wildcard hoặc tự cấp default scope. Test cùng fixtures ở JWT và opaque normalizers.

**Bài học:** Compatibility cần so semantics sau normalization, không chỉ field names.

## 32. Case study 4 — AS timeout bị map thành invalid_token và Client refresh storm

### 32.1. Bối cảnh

Một AS network issue làm introspection timeout. RS catch exception chung rồi trả 401 invalid_token. Clients coi 401 là access token hết hạn và refresh liên tục.

### 32.2. Dấu hiệu

~~~text
AS timeout rises
RS 401 invalid_token rises
Client refresh/token endpoint QPS rises
AS load increases further
JWT path remains healthy
~~~

### 32.3. Root cause

Validation unavailable bị nhầm với authoritative active=false. HTTP contract khiến Client không phân biệt credential invalid với server dependency failure.

### 32.4. Test cần bổ sung

- AS timeout → typed ValidationUnavailable.
- No JWT fallback.
- No principal/business side effect.
- API maps to documented 5xx or safe transient error.
- Client 5xx bounded retry with jitter; no refresh.
- AS recovery does not replay unbounded queued requests.

### 32.5. Remediation

Tách typed exceptions và HTTP mapping. Circuit breaker/Bulkhead/budget bảo vệ AS. Client refresh chỉ theo 401/token-expiry contract, không theo 503.

**Bài học:** Status code là một phần của compatibility; sai mapping có thể biến outage thành retry storm.

## 33. Case study 5 — Same subject causes cache authority bleed

### 33.1. Bối cảnh

JWT token cũ và opaque token mới có cùng sub. Principal cache được key theo subject nên opaque token chỉ có orders:read nhận authorities orders:cancel từ JWT cũ.

### 33.2. Dấu hiệu

~~~text
JWT T1:
  sub=user-42
  scope=orders:read orders:cancel

Opaque T2:
  sub=user-42
  scope=orders:read

Expected T2:
  read only

Observed T2:
  read + cancel
~~~

### 33.3. Root cause

Cache key không gắn với token/trust context; migration adapter đã hợp nhất identity và grant state.

### 33.4. Test cần bổ sung

- Same sub/different token/different scopes.
- Same sub/different issuer.
- Concurrent requests JWT/opaque.
- Cache partition by validation path/issuer/audience/policy/token identity.
- No SecurityContext sharing.

### 33.5. Remediation

Xóa shared subject principal cache hoặc thiết kế cache key per token/trust context bằng HMAC fingerprint bảo vệ; không log fingerprint. Cache hard TTL theo exp/revoke budget.

**Bài học:** Identity equality không đồng nghĩa credential/grant equality.

## 34. Anti-patterns trong compatibility testing

| Anti-pattern | Rủi ro | Cách làm đúng |
|---|---|---|
| Chỉ test latest Client + latest RS | Bỏ sót supported legacy combinations | Explicit compatibility matrix |
| Test unit validator rồi coi migration pass | Không kiểm HTTP/framework/AS contract | Raw Bearer integration |
| Mock principal cho mọi tests | Bypass classifier/JWKS/introspection | Layered test pyramid |
| Chỉ assert HTTP status | Không biết path/no-side-effect | Assert call counts, principal, policy, effects |
| JWT invalid signature fallback introspection | Downgrade/token confusion | One classifier, one path |
| Opaque timeout fallback JWT | Cross-trust fallback | Typed unavailable, fail closed |
| Client header chọn validator | Untrusted policy control | Server-side namespace/route |
| Parse opaque token như JWT | Client coupling/data leak | Treat as opaque |
| Decode JWT nhưng không verify signature | Fake principal | Full signature and claim validation |
| Union scopes giữa JWT/opaque | Privilege escalation | Per-request verified grants |
| Cache principal theo sub | Authority bleed | Token-specific trust-context cache |
| Gộp sub từ nhiều issuers | Identity collision | Issuer + subject namespace |
| Scope prefix matching | Scope confusion | Exact scope set |
| Missing scope thành default read | Privilege expansion | No default grants |
| AS HTTP 200 active=false coi là outage | Alert sai | Separate dependency and token outcomes |
| AS timeout map 401 invalid_token | Client refresh storm | Dependency-unavailable semantics |
| AS caller 401 map insufficient_scope | Wrong trust boundary | RS–AS integration failure |
| JWT JWKS timeout fallback introspection | Path confusion | JWT path unavailable |
| Opaque AS timeout fallback JWT | Path confusion | Opaque path unavailable |
| Dùng production tokens làm fixtures | Credential leakage | Synthetic fixtures |
| Copy production signing private key vào CI | Key compromise | Test-only keypair |
| HTTP body/header capture trong tests | Secrets trong artifacts | Redacted test transport |
| Chỉ warm-cache benchmark | Che cold-miss latency | Cold/warm/unique-token load tests |
| Chỉ test một replica | Miss mixed-version bug | Fleet/rolling integration |
| Không test config version skew | Random acceptance | Runtime policy version gates |
| Không test old Client refresh | Mobile/session breakage | Oldest-supported Client suite |
| Chỉ test happy-path introspection | Missing type/error regressions | Negative AS contract corpus |
| Assume aud/exp always in RFC response | Wrong assumptions | Explicit AS-RS profile |
| Use trace count for adoption | Sampling bias | Aggregate metrics |
| Không test revocation lag | Stale grants accepted | Fake clock + revoke probe |
| Cache hit bỏ DPoP proof | Replay accepted | Verify sender proof per request |
| Disable CSRF để test pass | Browser/session risk | Correct CSRF test profile |
| 403 test không positive control | False positive từ CSRF/WAF | Valid token + valid CSRF fixture |
| Rollback chỉ binary, không config/issuance | Incompatible fleet | Coordinated rollback plan |
| Không sunset legacy path | Permanent attack surface | Exit criteria + removal owner |
| Canary chỉ test one Client | Không đại diện cohort | Cohort/platform matrix |
| Không có no-side-effect assertion | Unauthorized mutation | DB/event/downstream assertions |
| Telemetry logs token prefix | Credential correlation | Safe enums only |

### 34.1. Review questions

- Có test nào chứng minh JWT invalid không bao giờ gọi introspector?
- Có test nào chứng minh opaque timeout không bao giờ gọi JWT validator?
- Có test nào chạy raw Authorization header qua actual SecurityFilterChain?
- Có test nào chứng minh Client cũ không nhận opaque token ngoài supported window?
- Có test nào chứng minh two replicas khác policy version không route credential sai?
- Có test nào chứng minh token cùng sub nhưng scopes khác không chia sẻ cache?
- Có test nào chứng minh AS outage không gây Client refresh storm?
- Có test nào chứng minh no secret/token marker trong telemetry/CI artifacts?

## 35. Ma trận kiểm thử tương thích tổng hợp

| Nhóm | Test case | Expected |
|---|---|---|
| Matrix | Old Client + legacy RS + legacy AS | Supported trong window |
| Matrix | Old Client + dual RS + legacy issuance | JWT pass |
| Matrix | New Client + dual RS + opaque AS | Opaque pass |
| Matrix | New Client + opaque-only RS + opaque AS | Opaque pass |
| Matrix | Old Client JWT + opaque-only RS | Reject sau sunset |
| Matrix | Opaque Client → JWT-only replica | Deployment gate ngăn |
| Classifier | Valid legacy JWT namespace | JWT path only |
| Classifier | Opaque namespace | Introspection only |
| Classifier | Unknown/ambiguous | Reject, zero validator calls |
| Classifier | JWT malformed/signature invalid | JWT reject, no opaque fallback |
| Classifier | Opaque inactive/timeout | Opaque outcome, no JWT fallback |
| JWT | Valid signature/issuer/aud/exp | Verified principal |
| JWT | alg none/unsupported | Reject |
| JWT | Wrong issuer/aud/exp/nbf/type | Reject |
| JWT | Unknown kid | Bounded JWKS refresh |
| JWT | JWKS timeout | Validation unavailable |
| JWT | K1/K2 rotation overlap | Only approved keys accepted |
| Opaque | HTTP 200 active=true | Continue profile checks |
| Opaque | HTTP 200 active=false | 401 invalid_token |
| Opaque | Missing/wrong-type active | Protocol/profile failure |
| Opaque | Missing aud/exp when required | Reject |
| Opaque | Wrong audience/expired | Reject |
| Opaque | Malformed JSON/oversized response | Reject, no principal |
| Opaque | AS caller HTTP 401/403 | Integration failure |
| Opaque | AS 429/5xx/timeout/TLS | Unavailable, fail closed |
| Scope | Same grants across paths | Same decision |
| Scope | Read-only calls cancel | 403 |
| Scope | Export read-only | Deny if AND |
| Scope | Export export-only | Deny if AND |
| Scope | Read + export | Pass scope check |
| Scope | Prefix/wildcard/case mismatch | No accidental match |
| Identity | Same sub, different issuer | Separate identity |
| Identity | Same sub, different scopes | No union |
| Tenant | Wrong tenant path/header | Deny |
| Tenant | DB row belongs another tenant | Deny/no data |
| Owner | Wrong object owner | Deny |
| Client | v1 decodes JWT claims | Only legacy cohort supported |
| Client | v2 treats token opaque | No decode requirement |
| Client | expires_in refresh schedule | Correct |
| Client | Refresh rotation/reuse | Contract behavior |
| Client | Concurrent refresh | No storm/reuse bug |
| Client | invalid_grant | Re-auth; bounded attempts |
| API | Missing Bearer | 401 challenge |
| API | Invalid token | 401 invalid_token |
| API | Insufficient scope | 403 insufficient_scope |
| API | AS unavailable | Documented 5xx; no refresh loop |
| API | Error body schema | Backward-compatible |
| API | CORS challenge exposure | Browser behavior correct |
| Framework | Servlet chain | Correct validator bean |
| Framework | WebFlux chain | Reactive non-blocking path |
| Framework | Method security | Actual proxy enforcement |
| Framework | Unknown route | Default deny |
| Gateway | Authorization header forwarding | Exactly correct, no logging |
| Gateway | Direct backend access | Still protected |
| Gateway | CORS preflight | No business authorization |
| Deploy | RS dual before AS opaque issuance | Safe ordering |
| Deploy | Mixed replicas | No unsupported routing |
| Deploy | Config version skew | Detect/hold |
| Deploy | Rollback binary + AS config | Supported combination |
| Cache | JWT JWKS cache | Separate namespace |
| Cache | Opaque positive hit | Valid within hard TTL |
| Cache | Expiry/revoke | Fresh revalidation |
| Cache | Same sub/different tokens | Isolated grants |
| Cache | AS outage after hard TTL | Fail closed |
| Cache | Policy version change | Invalidate/revalidate |
| Sender | DPoP/mTLS-bound token | Proof every request |
| Resilience | Unique-token flood | Bounded CPU/QPS |
| Resilience | Same-token concurrent miss | Single-flight if configured |
| Resilience | Cache outage | Bounded AS call or reject |
| Resilience | Telemetry outage | Auth decision unaffected |
| Security | Token/secret canary in logs | Test fails |
| Security | Token/secret canary in traces | Test fails |
| Security | CI artifacts | No raw credentials |
| Migration | Opaque adoption ratio | Correct denominator |
| Migration | Legacy traffic drain | Sunset evidence |
| Migration | Opaque-only state | JWT rejected/no fallback |
| Rollback | Legacy key compromised | Never re-enable |
| Side effects | Invalid/missing scope/wrong tenant | No write/event |
| Audit | Security decisions | Separate protected audit trail |

### 35.1. Exit evidence

Release owner phải có evidence:
- Contract test report của AS và RS.
- Supported compatibility matrix đã chạy.
- Raw Bearer integration test reports.
- Path call-count/no-fallback assertions.
- Authorization parity and no-side-effect results.
- Client compatibility and refresh tests.
- Mixed-version deployment/rollback evidence.
- Cache/revocation/chaos/load reports.
- Telemetry canary no-leak result.
- Signed go/no-go decision and sunset owner.

## 36. Checklist trước khi mở rộng migration cohort

### 36.1. Contract và supported versions

- [ ] Có AS–RS contract versioned, owner và profile fields.
- [ ] Có matrix Client/AS/RS/Gateway versions được hỗ trợ.
- [ ] Có explicit unsupported combinations và behavior an toàn.
- [ ] Token namespace không ambiguous/collision theo AS contract.
- [ ] Classifier server-side; Client không chọn validator.
- [ ] Mỗi token đi đúng một validation path.
- [ ] JWT invalid không fallback introspection.
- [ ] Opaque unavailable không fallback JWT.
- [ ] Unknown token reject; không permissive default.

### 36.2. Validator và principal

- [ ] JWT signature/algorithm/issuer/audience/exp/nbf/kid strict.
- [ ] JWKS refresh/rotation/unknown-kid bounded.
- [ ] Opaque AS caller auth/TLS/active/profile strict.
- [ ] Required aud/exp/token class được contract hóa.
- [ ] Wrong type/malformed/missing security-critical fields reject.
- [ ] Common principal chỉ được tạo sau verification.
- [ ] Issuer namespace đi cùng subject.
- [ ] Không union scopes/authorities giữa credentials.
- [ ] Cache principal không key theo subject/client ID.

### 36.3. Authorization và API

- [ ] Scope mapping JWT/opaque có parity fixtures.
- [ ] Exact scope matching, AND/OR rõ ràng.
- [ ] Audience resource đúng cho từng API.
- [ ] Tenant/owner/domain checks giữ nguyên.
- [ ] Default deny unknown routes/methods.
- [ ] CSRF/CORS policy theo browser/session threat model.
- [ ] 401/403/404/5xx semantics stable.
- [ ] WWW-Authenticate/error body backward compatible.
- [ ] No business side effects trên rejected requests.
- [ ] Idempotency/retry behavior được kiểm cho write APIs.

### 36.4. Client và deployment

- [ ] Oldest supported Client đã test.
- [ ] Client mới không decode opaque token.
- [ ] Token response/refresh/rotation/logout contract test.
- [ ] RS dual-capable rollout trước opaque issuance.
- [ ] All replicas/regions report expected policy version.
- [ ] Mixed-version routing không gửi opaque tới JWT-only RS.
- [ ] Rollback đồng bộ RS/AS/Client cohort.
- [ ] Legacy drain/sunset date và owner rõ.
- [ ] Opaque-only retirement tests pass.

### 36.5. Cache, resilience và telemetry

- [ ] JWKS và opaque caches tách biệt.
- [ ] Positive TTL hard bounded by exp/revoke budget.
- [ ] Revocation lag probe pass.
- [ ] AS/JWKS timeout/retry/bulkhead/circuit tests pass.
- [ ] Unique-token spray/cold-cache load test pass.
- [ ] DPoP/mTLS proof mỗi request nếu áp dụng.
- [ ] No token/secret canary trong logs/traces/CI/APM.
- [ ] Metrics độc lập sampling và low-cardinality.
- [ ] Audit pipeline tách traces.
- [ ] Runbooks 401/403/outage/key compromise reviewed.

## 37. Runbook tương thích khi release thất bại

### 37.1. Bước 1 — xác định phạm vi

Thu thập release version, migration mode, policy version, cohort, region, route template và time window. Không yêu cầu raw token hoặc copy Authorization header vào incident ticket.

### 37.2. Bước 2 — xác định path

Kiểm safe metric:
- Classifier result legacy_jwt/opaque/unknown.
- JWT validator result signature/issuer/audience/exp/JWKS.
- Opaque AS HTTP status và active result.
- Common authorization decision.
- Cache hit/miss/expired.
- RS/AS config version.

### 37.3. Bước 3 — phân loại failure

~~~text
Unknown classifier rises:
  Namespace or Client migration mismatch.

JWT invalid signature rises:
  Signing key/algorithm/issuer change or attack.

Opaque AS caller 401/403:
  RS machine credentials/AS permission.

Opaque HTTP 200 active=false rises:
  Grant/revocation/token-class change.

AS/JWKS timeout:
  Dependency unavailable, not invalid token.

403 missing_scope rises:
  Scope grant/mapping or route policy.

403 tenant/owner rises:
  Domain policy/data/ownership.
~~~

### 37.4. Bước 4 — không đổi nhiều controls cùng lúc

Không đồng thời sửa classifier, relax audience, increase cache TTL và rollback Client. Chọn root cause, tạo synthetic reproduction và thay đổi nhỏ có test.

### 37.5. Bước 5 — rollback decision

- Legacy trust còn safe, trong sunset: có thể rollback có kiểm soát về dual/legacy cohort.
- Legacy signing key compromised: không bật lại legacy.
- Opaque AS outage: fail closed cho opaque requests chưa có verified state.
- Unknown classifier: hold cohort, không fallback.
- Common authorization regression: fix/rollback policy nhưng giữ audience/tenant protections.

### 37.6. Bước 6 — xác minh recovery

Chạy valid/invalid token tests cho cả paths, no fallback, scope parity, mixed replicas, cache expiry, revocation, Client refresh, no side effects và telemetry no-leak. Sau đó mới mở cohort.

### 37.7. Incident report

Ghi impacted versions/cohorts/routes, root cause, error taxonomy, data/credential exposure, rollback decision, revocation lag, remediation, regression test ID và sunset impact. Không đưa secrets vào report.

## 38. Câu hỏi tự kiểm tra

1. Compatibility testing khác unit testing của từng validator thế nào?
2. Vì sao cần matrix Client/AS/RS/Gateway versions?
3. Một unsupported combination nên xử lý thế nào?
4. Vì sao contract phải versioned?
5. RFC 7662 có bắt buộc mọi AS trả aud và exp không?
6. Khi nào field aud/exp trở thành required theo resource profile?
7. Vì sao token format chỉ là routing hint?
8. Vì sao JWT invalid signature không được fallback introspection?
9. Vì sao opaque AS timeout không được fallback JWT?
10. Client có thể chọn validator bằng X-Token-Type không?
11. Prefix collision ảnh hưởng classifier thế nào?
12. Fuzz tests có thể phát hiện parser risks nào?
13. JWT signature validation có phát hiện token revoke ngay không?
14. JWKS rotation khác token revocation thế nào?
15. Scope trong JWT array và introspection string cần normalize ra sao?
16. Vì sao không union scopes giữa token cũ và mới?
17. Same sub từ hai issuers có thể là hai identity không?
18. Common principal cần giữ issuer namespace vì sao?
19. Missing scope và empty scope cần phân biệt không?
20. HTTP 401 khác 403 insufficient_scope thế nào?
21. AS timeout nên map thành 401 hay dependency error?
22. Vì sao error mapping ảnh hưởng Client refresh storm?
23. Client cũ decode JWT claims cần migration strategy nào?
24. Client nên lấy expires_in từ đâu với opaque token?
25. Refresh token có được gửi đến Resource API không?
26. Vì sao refresh rotation cần concurrent refresh tests?
27. Servlet SecurityFilterChain khác WebFlux SecurityWebFilterChain thế nào?
28. Mock principal test bypass những gì?
29. Tại sao cần raw Bearer integration test?
30. Làm sao chứng minh mỗi token chỉ gọi một validator?
31. Vì sao cache JWKS và opaque introspection phải tách?
32. Hard TTL khác sliding TTL ra sao?
33. Revocation probe đo điều gì?
34. Cache hit có bỏ DPoP proof không?
35. Vì sao rolling deployment có thể gây random 401?
36. Cần deploy RS hay AS opaque issuance trước?
37. Làm sao test cache schema compatibility?
38. Metric nào đo opaque adoption đúng?
39. Vì sao trace sampling không đo migration share?
40. Một release cần chứng cứ gì trước opaque-only cutover?

## 39. Bài tập thực hành

### 39.1. Bài tập 1 — xây compatibility matrix

Một tổ chức có Client v1 (JWT-only), Client v2 (opaque-capable), RS v1 (JWT-only), RS v2 (dual), RS v3 (opaque-only), AS v1 (JWT issuance) và AS v2 (JWT + opaque issuance). Liệt kê supported/unsupported combinations, thứ tự rollout và behavior an toàn cho mỗi tổ hợp.

### 39.2. Bài tập 2 — contract fixtures

Tạo synthetic fixtures cho:
- JWT valid, wrong issuer, wrong audience, expired, invalid signature, unknown kid.
- Opaque active true/false, missing active, wrong audience type, missing exp, expired, malformed JSON.
- Token response v1/v2, refresh rotation, invalid_grant.
- API 401/403/503 responses.

Mỗi fixture có expected classifier path, validator result, normalized principal, authorization decision và HTTP response. Không dùng production tokens/secrets.

### 39.3. Bài tập 3 — prove no fallback

Viết tests với mocks/call counters chứng minh:
- Invalid JWT chỉ gọi JWT validator.
- Opaque timeout chỉ gọi introspector.
- Unknown token không gọi validator nào.
- JWKS unavailable không gọi introspector.
- Opaque active=false không gọi JWT validator.

Sau đó chạy raw Bearer header qua actual Spring Security filter chain để chứng minh framework wiring.

### 39.4. Bài tập 4 — scope parity

JWT legacy có scp array và opaque response có scope string. Viết normalizers và tests chứng minh cùng grants tạo cùng decisions. Thêm negative tests read-only/export-only/cancel-only, prefix collision, wrong type và tenant mismatch.

### 39.5. Bài tập 5 — Client compatibility

Client v1 decode JWT exp/scope; Client v2 dùng expires_in và không decode opaque token. Thiết kế staged cohort migration, refresh/rotation/logout, old mobile app offline và forced-upgrade policy.

### 39.6. Bài tập 6 — mixed-version deployment

Mô phỏng rolling RS v1→v2, AS bật opaque issuance, Client v2 cohort. Thử một replica v1 còn nhận traffic. Thiết kế readiness/version gate và chứng minh không có request opaque tới JWT-only RS.

### 39.7. Bài tập 7 — cache và revocation

Dùng fake Clock/Ticker, AS active=true tại t0, revoke tại t2, hard TTL 5 giây. Kiểm hit t3, expired t5 và AS unavailable sau t5. Chứng minh không sliding TTL, không fallback JWT và no side effect.

### 39.8. Bài tập 8 — performance and chaos

Load test JWT, opaque hit/miss, cold start, unique-token spray, AS latency, 429/503, JWKS timeout, cache outage và Client refresh storm. Đo p95/p99, AS QPS, pool concurrency, heap, error taxonomy và recovery.

### 39.9. Bài tập 9 — migration go/no-go

Đề xuất dashboard và release gates cho canary 1% → 5% → 25% → 50% → 100%. Các ngưỡng phải dựa baseline/SLO thật; dừng khi no-fallback, audience/scope/tenant regression, revocation lag hoặc secret canary fail.

## 40. Kết luận và tài liệu tham khảo

**Kiểm thử tương thích** khi chuyển JWT sang opaque access token phải chứng minh hệ thống hoạt động đúng qua nhiều phiên bản Client, AS, RS, Gateway và deployment states. Trọng tâm không chỉ là token nào xác minh thành công mà còn là **token nào bị từ chối, bị từ chối ở path nào, và quyền có được giữ đúng sau normalization**.

Một migration an toàn có contract versioned, compatibility matrix, server-defined classifier chọn đúng một validator, JWT/JWKS và opaque introspection tests độc lập, common authorization parity, raw Bearer integration tests, cache/revocation/chaos coverage, mixed-version rollout gates, Client refresh compatibility, rollback và sunset evidence. **Không fallback giữa trust paths, không union scopes, không cho unknown tokens đi qua và không đánh đổi security invariant để làm test xanh.**

### Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, grants, refresh and scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization header, invalid_token and insufficient_scope.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and time semantics.
- [RFC 7515 — JSON Web Signature](https://www.rfc-editor.org/rfc/rfc7515): JWS signing and compact serialization.
- [RFC 7517 — JSON Web Key](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and key rotation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active state and introspection response.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource audience restrictions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS caller and sender constraints.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof and replay prevention.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security practices.
- [Spring Security — Servlet Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT decoder and validators.
- [Spring Security — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque introspection.
- [Spring Security — Reactive Resource Server JWT](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html): reactive JWT validation.
- [Spring Security — Reactive Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): reactive introspection.
- [Spring Security — Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request matcher and authorization rules.
- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html): Servlet integration testing.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): reactive and HTTP integration testing.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): StepVerifier and reactive test patterns.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): spans, events and trace context.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): trace propagation.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and deny by default.
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): API authorization and object-level risks.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): credential handling and rotation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): safe logging and sensitive data minimization.

**Lưu ý phiên bản và phạm vi:** Ví dụ classifier, fixtures, normalized principal và test skeleton là mô hình học thuật; API composition, claim conversion, exception mapping và SecurityFilterChain wiring phụ thuộc Spring Boot/Spring Security BOM và Servlet/WebFlux stack. Token prefix chỉ dùng khi AS contract bảo đảm namespace không collision. Các TTL, timeout, rollout percentages và thresholds phải suy ra từ token lifetime, revoke guarantees, traffic và SLO thực; không phải mặc định production. Nội dung được viết trong **STEP 4**; Content QA/refactor chuyên môn thuộc STEP 6 chưa được thực hiện.
