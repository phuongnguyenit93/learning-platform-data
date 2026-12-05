# Validation Checklist

An opaque access token is only accepted when the Resource Server (RS) has sufficient trusted evidence that the token is active, issued by an Authorization Server (AS) trusted by the system, intended for the right resource, still within its validity period, and carries permissions appropriate for the request. After authentication, the application must still verify tenant, object ownership, and business policy.

The validation checklist must cover the entire path from receiving the Bearer token to deciding whether to allow an action. Successfully calling introspection or receiving active=true alone is not enough to conclude the request is permitted. Conversely, a correct scope cannot compensate for a wrong audience, an expired token, or an AS whose state cannot be verified.

The **“Validation Checklist”** lesson belongs to the **Opaque Token Summary** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. Its contents summarize the validation layers, the RFC 7662 contract, Spring Security implementation, cache/revocation, dependency failures, testing, and release conditions. This is a reference document when designing, reviewing, or operating a Resource Server using opaque access tokens.

## 1. Validation Decision Model

### 1.1. A Request Must Pass Multiple Layers

~~~text
HTTP request
  |
  v
1. Bearer transport
  |
  v
2. Trusted AS / introspection caller
  |
  v
3. Token active and expiry
  |
  v
4. Issuer and resource audience
  |
  v
5. Sender constraint (if configured)
  |
  v
6. Scope / coarse-grained authorization
  |
  v
7. Tenant / object / business authorization
  |
  v
8. Allow or deny + safe audit event
~~~

Each layer has a distinct goal. Do not skip a layer just because another layer has passed.

### 1.2. Authentication and Authorization

| Layer | Question | Example Result |
| --- | --- | --- |
| Bearer parsing | Did the request send the credential properly? | Valid header |
| Introspection | Does the AS recognize the token as active? | active=true |
| Expiry | Is the token still within its validity period? | now before exp |
| Issuer | Does the token come from a trusted AS? | Allowed issuer alias |
| Audience | Is the token intended for the current RS? | Orders API |
| Sender binding | Does the request prove the right key/certificate? | Valid DPoP/mTLS proof |
| Scope | Does the token have the coarse-grained grant? | orders.read |
| Tenant/object | Does the principal have permission for the specific data? | order belongs to allowed tenant |

Authentication establishes the credential/principal. Authorization decides whether that principal is permitted to perform the specific action.

### 1.3. Decision Principles

- Default to deny when there is no valid evidence.
- Only use metadata from a configured and authenticated AS endpoint.
- Do not decode an opaque token to infer claims.
- Do not infer audience from client_id, issuer, or scope.
- Do not turn network errors into an inactive token or an active token.
- Do not use a validation result from one resource for another resource.
- Do not write raw bearer tokens to logs, metrics, traces, or error responses.

### 1.4. Decision Outcomes Should Be Categorized

An internal decision model may include:

~~~text
ALLOW
DENY_INVALID_TOKEN
DENY_WRONG_AUDIENCE
DENY_INSUFFICIENT_SCOPE
DENY_TENANT_OR_OBJECT_POLICY
DEPENDENCY_UNAVAILABLE
PROTOCOL_OR_CONFIGURATION_ERROR
~~~

It is not necessary to expose all reasons to the client. Keep internal reason codes for operations and investigation.

## 2. Pre-Implementation Checklist

### 2.1. Scope and Ownership

- [ ] Identify which service is the Resource Server.
- [ ] Record the official resource identifier/audience.
- [ ] Identify trusted AS/issuers.
- [ ] Identify the owner of the AS–RS contract.
- [ ] List endpoints and HTTP methods requiring protection.
- [ ] List required scopes for each route/action.
- [ ] Identify tenant, ownership, and object-level rules.
- [ ] Identify client types: browser, mobile, backend, workload, or batch.
- [ ] Determine whether tokens are sender-constrained or plain Bearer.
- [ ] Identify the security owner and policy approver.

### 2.2. Threat Model

- [ ] Assess token leakage from browser, device, logs, tracing, and memory.
- [ ] Assess replay risk.
- [ ] Assess confused deputy/cross-resource substitution.
- [ ] Assess privilege escalation caused by scope mapping.
- [ ] Assess tenant isolation.
- [ ] Assess AS outage, timeout, and regional partition.
- [ ] Assess stale positive cache after revocation.
- [ ] Set a measurable revocation propagation objective.
- [ ] Set a maximum token lifetime according to the risk profile.
- [ ] Set audit and incident response requirements.

## 3. Bearer Token Transport Checklist

### 3.1. Only Accept Credentials via Defined Transport

With a Bearer access token, clients typically send:

~~~http
GET /api/orders HTTP/1.1
Host: api.example.internal
Authorization: Bearer synthetic_opaque_token
Accept: application/json
~~~

The RS must use TLS. Do not pass access tokens in the URL query string because URLs commonly appear in access logs, browser history, proxy logs, analytics, and referrer data.

### 3.2. Header Checks

- [ ] Only accept Authorization schemes per contract.
- [ ] Handle case-insensitive schemes per HTTP authentication rules.
- [ ] Reject headers missing a credential.
- [ ] Reject empty or malformed credentials.
- [ ] Do not automatically trim/transform tokens in ways that alter bytes.
- [ ] Reject ambiguous/multiple credentials per policy.
- [ ] Do not accept tokens via query parameters by default.
- [ ] Do not accept tokens from cookies unless the architecture explicitly defines it and CSRF has been evaluated.
- [ ] Limit header size to prevent resource exhaustion.
- [ ] Do not echo the token back in responses.

### 3.3. Tokens Are Sensitive Data

Do not log tokens into:

- Application logs.
- Reverse-proxy/access logs.
- Distributed traces.
- Metrics labels.
- Exception messages.
- APM request attributes.
- Unprotected crash dumps/artifacts.
- Support tickets or chat.

If correlating a token across events is needed, use a controlled keyed HMAC/fingerprint; do not use a raw token or unkeyed hash as a public label.

### 3.4. Header Forwarding

If there is a gateway/proxy:

- [ ] Only forward Authorization to permitted downstreams.
- [ ] Strip client-spoofed headers in internal identity channels.
- [ ] Authenticate gateway/workload identity separately.
- [ ] Do not trust X-Forwarded-* from sources not in the trusted proxy list.
- [ ] Do not let a single gateway token become a valid token for every downstream.
- [ ] Identify direct-access paths and protect the RS if the gateway is bypassed.

## 4. RFC 7662 Introspection Contract Checklist

### 4.1. Request

RFC 7662 defines a protected introspection endpoint. The request is typically form-encoded POST:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.internal
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=synthetic_opaque_token&token_type_hint=access_token
~~~

token_type_hint is only a hint for the AS; it must not be treated as proof that the token actually belongs to that type.

### 4.2. Response

Illustrative response:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "orders-web",
  "token_type": "Bearer",
  "scope": "orders.read orders.write",
  "aud": "https://api.example.internal/orders",
  "iss": "https://auth.example.internal",
  "iat": 1893455400,
  "nbf": 1893455400,
  "exp": 1893456000
}
~~~

Many fields in an RFC 7662 response are optional. Do not assume every AS always returns sub, client_id, scope, aud, iss, or exp. The deployment's contract must specify which metadata is required for the RS to make a decision.

### 4.3. Contract Must Explicitly Specify

- [ ] Fixed introspection URI per environment.
- [ ] Endpoint accessible only over TLS.
- [ ] Agreed RS caller authentication method.
- [ ] Caller is authorized to introspect the right token type.
- [ ] active must be a JSON Boolean.
- [ ] Agreed scope representation and delimiter.
- [ ] Audience representation: string, array, or specific profile.
- [ ] Behavior when aud is missing is defined.
- [ ] Issuer semantics/allowlist defined if used.
- [ ] token_type and allowed token types defined if used.
- [ ] iat/nbf/exp and timestamp units defined if used.
- [ ] Sender-binding metadata defined if applicable.
- [ ] Token inactive/revoked/expired semantics tested.
- [ ] Timeout, 429, 5xx, malformed response behaviors are clear.
- [ ] Rate limits, SLA, latency budget, and support owner are defined.

### 4.4. active Must Be Boolean true

- [ ] Only Boolean active=true is treated as active.
- [ ] active=false is rejected.
- [ ] Missing active is treated as a protocol/contract failure.
- [ ] String "true" for active is rejected.
- [ ] Number/null/object for active is rejected.
- [ ] HTTP 200 must not be confused with an active token.
- [ ] Do not create a principal if the delegate introspector reports an invalid token.

active=true only states that the AS considers the token active per the AS's contract. It does not by itself prove the token is intended for the current resource or has sufficient scope for the request.

### 4.5. Introspection Caller Is Different from End-User

- [ ] Each RS has its own client registration/identity or an approved trust model.
- [ ] RS credentials only have necessary permissions.
- [ ] Do not use a user's access token as the RS client secret.
- [ ] Do not send the RS secret to browser/mobile.
- [ ] Secrets are injected from a secret manager/workload identity.
- [ ] Secret rotation is tested.
- [ ] Do not log the introspection request's Authorization header.
- [ ] Caller 401/403 is distinguished from an inactive token.

## 5. Expiry and Token State Checklist

### 5.1. AS Is the Source of Truth

Opaque tokens generally do not tell the RS the expiry by reading the token string. The AS manages token state and returns the verdict via introspection.

- [ ] Do not decode an opaque token like a JWT.
- [ ] AS returns active=false for expired tokens per contract.
- [ ] AS returns active=false for revoked tokens per contract.
- [ ] If nbf is returned, the RS/AS contract defines how to handle tokens not yet valid.
- [ ] If token_type is returned, the RS verifies the right access token type per contract.
- [ ] If exp is returned, the timestamp format/unit is confirmed.
- [ ] RS checks exp when required by contract.
- [ ] Clock synchronization is monitored.
- [ ] Clock skew margin is small and approved.
- [ ] Cache TTL does not exceed remaining exp minus skew.
- [ ] Missing exp does not create an unbounded positive cache.
- [ ] Cache hits do not extend absolute expiry.

### 5.2. Boundary Conditions

Test tokens:

- [ ] Newly issued.
- [ ] With plenty of time remaining.
- [ ] With little time remaining.
- [ ] Exactly at exp.
- [ ] Past exp.
- [ ] AS clock ahead of RS.
- [ ] RS clock behind AS.
- [ ] Cache node with clock drift.
- [ ] Introspection response arriving after expiry.
- [ ] In-flight request crossing the expiry timestamp.

### 5.3. Access Token Is Not a Refresh Token

- [ ] Only access tokens are sent to the RS.
- [ ] Refresh tokens are only sent to the AS token endpoint.
- [ ] Refresh tokens are not accepted as Bearer tokens at the API.
- [ ] Session idle/absolute lifetime is distinguished from access-token exp.
- [ ] Client renewal does not automatically extend the old token.
- [ ] Refresh rotation/reuse detection is handled per AS policy.

## 6. Issuer and Audience Checklist

### 6.1. Issuer Trust

Issuer identifies the AS that issued the token. One AS can issue tokens for multiple resource servers. Therefore, a valid issuer does not replace audience.

- [ ] Introspection endpoint belongs to the configured AS.
- [ ] TLS peer and hostname are verified.
- [ ] If the response has iss, check it per contract.
- [ ] Do not accept issuers outside the trust allowlist.
- [ ] Do not take issuer from a request header to select the endpoint.
- [ ] Do not automatically follow arbitrary introspection URLs from token metadata.

### 6.2. Audience/Resource Binding

Audience identifies the intended resource recipient. Orders API must verify the token is intended for Orders API.

- [ ] Expected audience comes from trusted deployment config.
- [ ] If aud is in the response, compare exactly per contract.
- [ ] Properly support string/array schema.
- [ ] Missing aud is rejected if required by policy.
- [ ] Malformed aud is rejected.
- [ ] Multi-audience has a clear allowlist and policy.
- [ ] Do not use substring, prefix, or suffix matching.
- [ ] Do not use client_id in place of aud.
- [ ] Do not use iss in place of aud.
- [ ] Do not use scope in place of aud.
- [ ] Do not take expected audience from Host/query/body.
- [ ] Do not dereference audience URIs over HTTP.
- [ ] Gateway and downstream resource boundaries are checked independently.

### 6.3. Resource-Specific Introspection Alternative

Some ASs can bind introspection results to the caller's identity/resource context and return active=false for tokens not intended for the caller. Only use this model if:

- [ ] The AS owner confirms the semantics in writing.
- [ ] Each RS caller has its own identity/resource binding.
- [ ] Shared caller credentials do not break resource isolation.
- [ ] Negative cross-resource tests prove Orders tokens are rejected at Billing.
- [ ] Behavior holds across failover, cache, and multi-region.
- [ ] The contract has a version/owner and regression tests.

Without aud and without an equivalent guarantee, the RS lacks sufficient evidence to permit the token.

## 7. Sender Constraint and Proof-of-Possession Checklist

### 7.1. Bearer and Sender-Constrained Tokens

Bearer tokens can be used by any party holding the token. DPoP or mTLS certificate-bound access tokens can bind the credential to a key/certificate per the corresponding profile.

- [ ] Determine whether the token is Bearer or sender-constrained.
- [ ] If Bearer, TLS and token secrecy are protected.
- [ ] If DPoP, verify proof signature/key, method, target URI, time, replay identifier, and access-token binding per RFC 9449.
- [ ] If mTLS-bound, verify certificate/key binding per RFC 8705.
- [ ] Check cnf metadata per the AS contract when present.
- [ ] Do not treat cnf metadata alone as proof that the request holder possesses the key.
- [ ] Do not allow Bearer fallback when proof/certificate validation fails.
- [ ] Test replay and key rotation.

### 7.2. Sender Binding Does Not Replace Other Layers

A valid DPoP proof does not fix a wrong audience, missing scope, expired token, or tenant mismatch. Sender constraint is an additional layer in the validation pipeline.

## 8. Scope and Authorities Checklist

### 8.1. Scope Parsing

- [ ] AS–RS contract defines whether scope is a space-separated string or another representation.
- [ ] Parser rejects malformed types.
- [ ] Do not automatically add default scopes when the field is missing.
- [ ] Do not grant authorities from unknown scopes.
- [ ] Scope names are namespaced by resource/action when appropriate.
- [ ] Scope mapping is version-controlled and reviewed.
- [ ] Do not union scopes across multiple tokens or multiple principals.

### 8.2. Scope-to-Authority Mapping

Example:

~~~text
orders.read   -> SCOPE_orders.read
orders.write  -> SCOPE_orders.write
orders.export -> SCOPE_orders.export
~~~

Mapping must be explicit and have unit tests. Do not turn orders.write into ROLE_ADMIN or system-wide administrative privileges.

### 8.3. Route Authorization

| Method | Route | Required scope |
| --- | --- | --- |
| GET | /api/orders/** | orders.read |
| POST | /api/orders/** | orders.write |
| DELETE | /api/orders/** | orders.delete |
| POST | /api/orders/export | orders.export |

- [ ] Every protected route has an explicit rule.
- [ ] HTTP method is checked alongside the route.
- [ ] Unknown routes default to deny.
- [ ] Public endpoints are explicitly allowlisted separately.
- [ ] Method security does not conflict with route security.
- [ ] Insufficient scope returns appropriate 403 semantics.
- [ ] Do not return 403 insufficient_scope for an invalid/wrong-audience token.

## 9. Tenant, Object, and Business Authorization Checklist

### 9.1. Tenant Isolation

Audience answers which API the token is for; tenant answers which organization's data the principal can access. Both dimensions must be checked separately.

- [ ] Tenant identity comes from a trusted principal/context.
- [ ] Client-supplied tenant headers do not automatically become the source of truth.
- [ ] Which tenant a user/client belongs to is determined by policy.
- [ ] Queries/data access always filter by tenant.
- [ ] Tenant mismatch is denied.
- [ ] Cross-tenant tests cover both read and write.

### 9.2. Object-Level Authorization

- [ ] Check ownership or sharing policy of each object.
- [ ] Do not rely solely on URL identifiers.
- [ ] Check business state before side effects.
- [ ] Check permissions at transaction/commit boundaries for sensitive operations if needed.
- [ ] Do not let broad scopes replace object ACLs.
- [ ] 404/403 disclosure policy is explicitly decided.

### 9.3. Service-to-Service

- [ ] Workload identity is authenticated separately.
- [ ] Downstream tokens have the right audience.
- [ ] Do not forward gateway tokens to every service.
- [ ] Token exchange/delegation is used per policy when needed.
- [ ] Actor/subject/delegation chain is verified.
- [ ] Client credentials only have minimal scopes/resource grants.

## 10. Spring Security Resource Server Checklist

### 10.1. Configuration

Externalized configuration example:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_RS_CLIENT_ID}
          client-secret: ${OAUTH_RS_CLIENT_SECRET}

security:
  oauth2:
    resource:
      expected-audience: ${ORDERS_EXPECTED_AUDIENCE}
~~~

Spring Boot can resolve these placeholders from environment variables at runtime. Required values must be injected at runtime; do not write real credentials into YAML or the repository.

- [ ] Introspection URI points to the right AS/environment.
- [ ] Client ID/secret are externalized.
- [ ] Expected audience is trusted config.
- [ ] Missing required config causes startup/config validation failure.
- [ ] Do not commit secrets.
- [ ] Do not disable TLS validation.
- [ ] Do not expose config/secrets via actuator.

### 10.2. SecurityFilterChain

Policy example:

~~~java
@Bean
SecurityFilterChain api(HttpSecurity http,
                        OpaqueTokenIntrospector checkedIntrospector)
        throws Exception {
    return http
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque
                .introspector(checkedIntrospector)))
        .build();
}
~~~

This is a wiring sketch; imports, bean creation, and APIs must match the application's Spring Security version.

- [ ] Opaque token support is enabled.
- [ ] Audience decorator is attached to the right filter chain.
- [ ] Scope authorities are checked.
- [ ] Unknown routes deny-by-default.
- [ ] Stateless session is used only when appropriate for transport.
- [ ] CSRF is evaluated according to cookie/Bearer architecture.
- [ ] CORS is not confused with authorization.
- [ ] Public management routes are restricted.

### 10.3. Custom Introspector

- [ ] Delegate calls the configured AS.
- [ ] Delegate checks active per implementation.
- [ ] Decorator checks audience/resource.
- [ ] Missing/malformed metadata does not create a principal.
- [ ] No circular bean dependencies.
- [ ] Timeout/error does not return a principal.
- [ ] Authority mapping grants no default permissions.
- [ ] Integration tests run through the real filter chain.

### 10.4. Servlet and Reactive

Servlet uses OpaqueTokenIntrospector. WebFlux uses ReactiveOpaqueTokenIntrospector. Do not use blocking calls on the reactive event loop; timeouts, cancellations, and errors must propagate as authentication failures.

## 11. Error Semantics Checklist

### 11.1. Error Classification

| Condition | Typical Client-Facing Semantics | Internal Reason |
| --- | --- | --- |
| Missing Bearer token | 401 | MISSING_CREDENTIAL |
| Malformed Bearer token | 401 | MALFORMED_CREDENTIAL |
| active=false | 401 invalid_token | TOKEN_INACTIVE |
| Expired token | 401 invalid_token | TOKEN_EXPIRED |
| Wrong audience | 401 invalid_token | WRONG_AUDIENCE |
| Missing required audience | 401 invalid_token | AUDIENCE_MISSING |
| Insufficient scope | 403 | INSUFFICIENT_SCOPE |
| Tenant/object deny | 403 or 404 per policy | DOMAIN_DENY |
| AS timeout/5xx | Fail closed; status per API contract | AS_UNAVAILABLE |
| RS caller 401/403 | Integration/config incident | INTROSPECTION_CALLER_FAILURE |
| Malformed response | Fail closed | INTROSPECTION_PROTOCOL_ERROR |

### 11.2. 401 and 403

- 401: the request lacks a valid credential for the current resource.
- 403: the principal is authenticated for the resource but lacks permission to perform the action per policy.

503 may be used for dependency outages if clearly distinguished by the API contract. Do not expose AS details/internal secrets in responses.

### 11.3. Fail Closed

- [ ] Timeout does not become active=true.
- [ ] 5xx does not become active=true.
- [ ] Caller 401/403 is not mistaken for an active user token.
- [ ] Malformed JSON does not create a principal.
- [ ] Missing active does not create a principal.
- [ ] Stale cache beyond policy is not used.
- [ ] Open circuit breaker does not bypass authentication.
- [ ] Offline/stale mode only exists with explicit risk acceptance, bounds, and approval.

## 12. Cache and Revocation Checklist

### 12.1. Cache Key/Value

Suggested cache key:

~~~text
issuer_alias
+ resource_server_alias
+ caller_auth_profile
+ HMAC(cache_secret, raw_token)
~~~

Cache value must retain verified metadata: active, audience, scopes, expiry, issuer/resource context, sender binding if present, fetched_at, absolute expiry, and revocation generation if supported by the architecture.

- [ ] Cache key does not use raw tokens.
- [ ] Cache key separates issuer and resource.
- [ ] Cache value is not just a Boolean active.
- [ ] Audience is re-verified per RS context.
- [ ] Scope/expiry are preserved accurately.
- [ ] Negative cache applies only to the corresponding decision.
- [ ] Timeout/5xx is not cached as inactive.
- [ ] Do not share a positive entry between two RSs while skipping validation context.

### 12.2. Positive TTL

If the AS returns exp:

\[
TTL_{positive} =
\max(0,\min(TTL_{policy}, exp-now-\Delta_{clock}))
\]

- [ ] TTL is clamped by remaining expiry.
- [ ] TTL does not exceed the revocation objective.
- [ ] Cache hits do not slide absolute expiry.
- [ ] Missing exp has a bounded AS contract or no positive caching.
- [ ] High-risk routes have separate cache policies.
- [ ] Multi-region cache age is measured.

### 12.3. Revocation

- [ ] AS revoke semantics are confirmed.
- [ ] RS observes revocation within the committed objective.
- [ ] Event/push invalidation has fallback polling TTL.
- [ ] Event loss/lag is tested.
- [ ] Newer deny marker beats stale positive.
- [ ] Old in-flight introspection responses do not overwrite revoke.
- [ ] Token family/session revoke is properly understood.
- [ ] Incident revoke has a runbook and owner.

## 13. Resilience and Dependency Checklist

### 13.1. Timeouts and Connection Pools

- [ ] Connect timeout is configured.
- [ ] Response/read timeout is configured.
- [ ] Overall request deadline fits the API SLO.
- [ ] Connection pool is bounded.
- [ ] Pending connection acquisition is bounded.
- [ ] DNS/TLS failures have telemetry.
- [ ] AS latency p95/p99 is measured.

### 13.2. Retry and Circuit Breaker

- [ ] Do not retry invalid tokens.
- [ ] Do not retry RS caller unauthorized.
- [ ] Retry transient failures with limits.
- [ ] Backoff includes jitter.
- [ ] Deadline is not exceeded by retries.
- [ ] Circuit breaker does not fail open.
- [ ] Bulkhead does not exhaust all request threads.
- [ ] AS rate limit 429 is respected.
- [ ] Recovery does not cause a refresh/introspection storm.

### 13.3. Multi-Region

- [ ] Token state replication lag is known.
- [ ] Revocation propagation is measured per region.
- [ ] Cache namespace and invalidation are consistent.
- [ ] AS failover endpoints are trust-configured.
- [ ] Region partition behavior is defined.
- [ ] Do not use stale positive indefinitely when disconnected.
- [ ] Clock offset is monitored across all regions.

## 14. Testing Checklist

### 14.1. Test Layers

| Test layer | What must be proven |
| --- | --- |
| Unit | Parser, audience matcher, expiry, scope mapping |
| Spring Security test | Route authorization and 401/403 behavior |
| HTTP contract test | Introspection request/response and RS caller auth |
| Integration | Filter chain + real/mock AS endpoint |
| Cache test | TTL, key isolation, stale positive, deny-wins |
| Resilience test | Timeout, 429, 5xx, pool saturation |
| Security test | Cross-resource, replay, tenant isolation |
| Load test | AS QPS, latency, concurrency, cache hit |
| Operational drill | Revoke, AS outage, rollback, alerting |

### 14.2. Limitations of Mock Opaque Tokens

Spring Security Test can create mock authentication to test authorization. That test does not call the AS and does not prove:

- Introspection URI is correct.
- RS client authentication is correct.
- AS returns active properly.
- Audience metadata is correct.
- Expiry/revocation is enforced.
- Timeout/429/5xx are handled.
- TLS/certificate validation is correct.
- Cache has isolation.

Separate HTTP contract/integration tests are required.

### 14.3. Negative Tests Before Release

- [ ] Missing token is rejected.
- [ ] Inactive token is rejected.
- [ ] Wrong audience is rejected.
- [ ] Missing/malformed required audience is rejected.
- [ ] Expired token is rejected.
- [ ] Insufficient scope returns 403.
- [ ] Wrong tenant/object is denied.
- [ ] Invalid sender proof is rejected.
- [ ] AS unavailable does not fail open.
- [ ] Revoked token is blocked within the objective.
- [ ] Cache has no cross-resource reuse.
- [ ] Unknown route is denied.

## 15. Test Matrix — 100 Scenarios

| ID | Scenario | Expected Result |
| --- | --- | --- |
| 001 | No Authorization header | 401 |
| 002 | Valid Bearer scheme and synthetic token | Proceeds to introspection |
| 003 | Header has only Bearer, no token | 401 |
| 004 | Empty credential | 401 |
| 005 | Unsupported scheme | Reject |
| 006 | Two conflicting credential headers | Reject per HTTP policy |
| 007 | Token passed via query parameter | Reject if query transport is not allowed |
| 008 | Header exceeds size limit | Reject |
| 009 | Token contains invalid characters/encoding | Reject |
| 010 | Raw token is logged | Security test fails |
| 011 | Form-encoded POST introspection | Contract pass |
| 012 | Introspection uses valid TLS | Continue |
| 013 | TLS hostname mismatch | Fail closed |
| 014 | Valid RS client authentication | AS processes request |
| 015 | Wrong RS client secret | Integration failure |
| 016 | RS caller receives 403 from AS | Integration failure |
| 017 | token_type_hint is access_token | Hint only |
| 018 | Introspection HTTP 200 active=true | Continue checking metadata |
| 019 | HTTP 200 active=false | 401 invalid_token |
| 020 | active field missing | Protocol failure |
| 021 | active is string "true" | Reject schema |
| 022 | active is number | Reject schema |
| 023 | Malformed JSON | Fail closed |
| 024 | Oversized response body | Reject/bounded parsing |
| 025 | Wrong response content type | Reject per contract |
| 026 | Token expired at AS | active=false/reject |
| 027 | Token revoked at AS | active=false/reject |
| 028 | Token unexpired and active | Continue validation |
| 029 | exp missing when required by contract | Protocol failure |
| 030 | exp has wrong timestamp type | Reject |
| 031 | exp right at boundary | Boundary policy applies |
| 032 | RS clock behind | Skew policy prevents stale acceptance |
| 033 | AS clock drift exceeds threshold | Alert |
| 034 | Introspection response arrives after exp | Reject |
| 035 | Cache TTL exceeds remaining exp | Clamp/reject cache write |
| 036 | Cache hit after absolute expiry | Reject |
| 037 | Valid token issuer | Continue |
| 038 | Issuer not in allowlist | Reject |
| 039 | Issuer metadata missing when required | Reject |
| 040 | Orders audience token at Orders RS | Pass audience |
| 041 | Billing audience token at Orders RS | Reject |
| 042 | Orders audience token at Billing RS | Reject |
| 043 | aud missing when required | Reject |
| 044 | aud null | Reject |
| 045 | aud empty string | Reject |
| 046 | aud empty array | Reject |
| 047 | aud is array containing expected audience | Per multi-audience policy |
| 048 | aud array contains recipient outside allowlist | Reject |
| 049 | aud is object/number/Boolean | Reject malformed |
| 050 | Similar aud by substring | Reject exact mismatch |
| 051 | client_id matches Orders but aud is wrong | Reject |
| 052 | Valid issuer but wrong aud | Reject |
| 053 | Valid scope but wrong aud | Reject |
| 054 | Expected audience taken from Host header | Design test fails |
| 055 | Resource-specific introspection contract | Negative cross-resource tests pass |
| 056 | Scope orders.read on GET | Allow if other layers pass |
| 057 | Only orders.read on POST | 403 |
| 058 | Scope orders.write on GET | Per explicit route policy |
| 059 | Scope field missing | Grant no default authority |
| 060 | Scope is malformed array when contract requires string | Reject |
| 061 | Unknown scope | Grant no authority |
| 062 | Same-named scope in another service | No cross-service privilege |
| 063 | Scope mapping unintentionally creates ROLE_ADMIN | Security test fails |
| 064 | Unknown route | Deny |
| 065 | Public health route | Allow only per explicit policy |
| 066 | Token with right audience/scope, wrong tenant | Domain deny |
| 067 | Token with right audience/scope, wrong object owner | Domain deny |
| 068 | Client sends fake tenant header | Does not override trusted tenant context |
| 069 | Cross-tenant list query | Does not return another tenant's data |
| 070 | Write operation when domain state forbids | Domain deny |
| 071 | Bearer token replayed from another client | Per Bearer threat model/sender binding |
| 072 | Valid DPoP proof and binding | Continue |
| 073 | Invalid DPoP proof signature | Reject |
| 074 | DPoP proof replay | Reject |
| 075 | Valid DPoP proof but wrong audience | Reject |
| 076 | Valid mTLS certificate binding | Continue |
| 077 | mTLS certificate does not match cnf | Reject |
| 078 | cnf metadata present but proof not verified | Reject design |
| 079 | AS timeout | Fail closed |
| 080 | AS HTTP 429 | Bounded retry/backoff |
| 081 | AS HTTP 500/503 | Dependency failure |
| 082 | DNS lookup failure | Dependency failure |
| 083 | Connection pool exhausted | Bounded wait/fail closed |
| 084 | Circuit breaker open | Do not create principal |
| 085 | Retry transient failure | Has deadline and jitter |
| 086 | Positive cache still fresh | Reapply resource/scope policy |
| 087 | Cache key missing resource context | Security test fails |
| 088 | Orders cache entry read at Billing | Do not reuse successful decision |
| 089 | Cache value stores only active Boolean | Design test fails |
| 090 | Revocation event arrives after positive cache | Deny-wins |
| 091 | Late active introspection response after revoke | Do not overwrite deny marker |
| 092 | Revocation event lost | Fallback TTL/alert |
| 093 | Cache unavailable | Fail-closed/re-introspect policy |
| 094 | Negative cache stores AS timeout | Error classification test fails |
| 095 | Mock opaqueToken() test | Only proves mock authorization |
| 096 | Real introspection HTTP contract test | Proves request/response integration |
| 097 | Servlet filter-chain wrong-audience test | 401 before controller |
| 098 | WebFlux timeout test | Reactive error, no principal |
| 099 | Synthetic revoked token across all regions | Deny within objective |
| 100 | End-to-end wrong-audience + insufficient-scope + tenant probes | Each layer returns the right decision |

## 16. Observability and Audit Checklist

### 16.1. Bounded Metrics

Suggested metrics:

| Metric | Purpose |
| --- | --- |
| oauth_introspection_requests_total | Introspection QPS |
| oauth_introspection_duration_seconds | AS latency |
| oauth_introspection_errors_total | Dependency/protocol failures |
| oauth_token_active_total | Active/inactive outcomes |
| oauth_audience_mismatch_total | Wrong audience |
| oauth_scope_denials_total | Insufficient scope |
| oauth_domain_authorization_denials_total | Tenant/object deny |
| oauth_introspection_cache_age_seconds | Positive cache age |
| oauth_revocation_propagation_seconds | Revoke-to-deny duration |
| oauth_sender_proof_failures_total | DPoP/mTLS proof failures |

Use low-cardinality labels: service alias, issuer alias, environment, route template, result, and region. Do not use raw token, subject, email, or arbitrary audience string as labels.

### 16.2. Audit Events

An audit event can record:

~~~json
{
  "event": "resource_server_token_validation",
  "resource_alias": "orders-api",
  "issuer_alias": "as-primary",
  "result": "DENY",
  "reason_code": "WRONG_AUDIENCE",
  "route_template": "/api/orders/{id}",
  "policy_version": "2026-01",
  "trace_id": "synthetic-trace-001"
}
~~~

Do not log raw tokens, refresh tokens, client secrets, or full introspection responses. Audit subject/client identifiers per privacy policy and retention controls.

### 16.3. Alerts

- [ ] Synthetic wrong-audience token is ALLOWed.
- [ ] Missing/malformed audience increases.
- [ ] AS caller authentication failures increase.
- [ ] AS latency/errors exceed SLO.
- [ ] Cache age exceeds revocation budget.
- [ ] Revocation propagation exceeds objective.
- [ ] Clock offset exceeds threshold.
- [ ] Unusual spike in 401/403 after release.
- [ ] Unusual spike in sender-proof failures.
- [ ] Log redaction regression detected.

## 17. Release and Migration Checklist

### 17.1. Before Canary

- [ ] AS–RS contract reviewed.
- [ ] Resource audience confirmed.
- [ ] Scope mapping reviewed.
- [ ] Missing/malformed metadata policy agreed upon.
- [ ] Cache/revocation bounds calculated.
- [ ] Timeout/retry/fail-closed behavior tested.
- [ ] Secrets/TLS/network policies reviewed.
- [ ] Unit, integration, and negative tests pass.
- [ ] Synthetic probes prepared.
- [ ] Runbook and owners are clear.

### 17.2. During Canary

- [ ] Correct-audience tokens pass.
- [ ] Wrong-audience tokens reject.
- [ ] Inactive/expired tokens reject.
- [ ] Insufficient scope returns 403.
- [ ] Tenant/object deny still works.
- [ ] AS errors do not create a principal.
- [ ] Revocation propagation is within objective.
- [ ] Cache age and AS latency are within budget.
- [ ] No raw tokens in logs/traces.
- [ ] Compare 401/403/error rates against baseline.

### 17.3. Rollback

Rollback must not remove validation. Revert to the previous validator/token format only when that path still verifies issuer, audience/resource, expiry, scope, and domain authorization. Do not pass opaque tokens into a JWT decoder and do not allow all requests when the AS is unavailable.

### 17.4. Release Gate

Only release when:

1. Positive cases pass.
2. Negative cases pass.
3. Cross-resource tests pass.
4. Cache/revocation objective is proven.
5. Dependency failures fail closed.
6. Secrets and TLS are protected.
7. Observability/runbook are ready.
8. Rollback has been rehearsed.
9. Security owner accepts residual risk.

## 18. Runbook: Abnormal Token Validation

### 18.1. Triage by Reason Code

- TOKEN_INACTIVE: verify token state/expiry/revocation with AS audit reference.
- WRONG_AUDIENCE: verify resource identifier, token issuance request, and AS metadata.
- AUDIENCE_MISSING: check AS contract/schema rollout.
- INSUFFICIENT_SCOPE: check grant/requested scope and route mapping.
- AS_UNAVAILABLE: check DNS, TLS, latency, pool, rate limit, and regional connectivity.
- INTROSPECTION_CALLER_FAILURE: check RS client registration/secret/auth method.
- CACHE_STALE: check TTL, invalidation events, fencing, and cache namespace.
- DOMAIN_DENY: check tenant/object policy and trusted identity context.
- SENDER_PROOF_FAILURE: check DPoP/mTLS key binding, proof freshness, and replay store.

### 18.2. Incident Handling

1. Identify RS, route, environment, region, and policy version.
2. Distinguish invalid token from AS dependency failure.
3. Use synthetic probes to reproduce; do not copy production tokens into tickets.
4. Check the introspection contract and cache context.
5. Halt rollout if wrong-audience tokens are accepted.
6. Revoke credentials/tokens per incident procedure if compromise is confirmed.
7. Keep affected resource paths fail closed.
8. Recover after negative tests and revocation probes pass.
9. Record redacted evidence and action owners.

## 19. Practice Exercise: Reviewing a Resource Server

Conduct a review on a test API:

1. Record issuer alias and introspection URI per environment.
2. Record RS client identity/authentication method.
3. Record expected audience.
4. Record AS response schema and required metadata.
5. List protected routes/methods.
6. Record scope for each route.
7. Record tenant/object ACLs.
8. Identify whether tokens are Bearer or sender-constrained.
9. Verify expiry/clock contract.
10. Verify cache key/TTL/revocation bounds.
11. Verify timeout/retry/circuit breaker.
12. Verify 401/403/dependency error semantics.
13. Run positive and negative test matrix.
14. Run cross-resource and cross-tenant probes.
15. Run a revoke drill.
16. Verify metrics, log redaction, and alerts.
17. Rehearse AS outage and rollback.
18. Record residual risks, owner, and review date.

## 20. Comprehensive Production Checklist

### Request and Introspection

- [ ] Bearer tokens are only accepted via approved transport.
- [ ] TLS is enabled and verified.
- [ ] Raw tokens do not appear in logs/traces/metrics.
- [ ] Introspection endpoint is statically configured.
- [ ] RS caller authentication is valid and least privilege.
- [ ] active is Boolean true.
- [ ] HTTP 200 is not treated as active.
- [ ] Timeout/5xx/429/malformed response does not create a principal.

### Token Metadata

- [ ] Expiry semantics and clock skew are clear.
- [ ] Issuer trust is clear.
- [ ] Audience/resource binding is verified.
- [ ] Missing/malformed audience fails closed when required.
- [ ] Multi-audience has an allowlist.
- [ ] Scope parsing/mapping has tests.
- [ ] Sender binding is verified if used.
- [ ] Token kind/usage follows the AS contract.
- [ ] Do not decode opaque tokens.

### Authorization

- [ ] Route/method scope policy is clear.
- [ ] Unknown routes deny-by-default.
- [ ] Tenant isolation is verified.
- [ ] Object-level authorization is verified.
- [ ] Business invariants are verified.
- [ ] Gateway/downstream boundaries are protected.
- [ ] Insufficient scope and invalid token are properly distinguished.

### Cache, Revocation, and Resilience

- [ ] Cache key contains issuer/resource context and protected token fingerprint.
- [ ] Cache value retains required metadata.
- [ ] Positive TTL is clamped by exp/revocation objective.
- [ ] Cache hit does not extend absolute expiry.
- [ ] Revocation deny-wins.
- [ ] Event loss has a fallback.
- [ ] Timeouts, pools, and retries are bounded.
- [ ] Circuit breaker does not fail open.
- [ ] Multi-region behavior is measured.

### Testing and Operations

- [ ] Unit and Spring Security tests pass.
- [ ] Introspection HTTP contract tests pass.
- [ ] Wrong-audience/cross-resource tests pass.
- [ ] Expiry/revocation/cache race tests pass.
- [ ] AS outage/429/5xx tests pass.
- [ ] Metrics labels are bounded.
- [ ] Logs are redacted.
- [ ] Alerts and runbooks are ready.
- [ ] Canary probes pass.
- [ ] Rollback preserves security controls.
- [ ] Residual risks are accepted by the owner.

## 21. Conclusion

An opaque access token is accepted when every required validation layer has trusted evidence: proper Bearer transport, trustworthy AS introspection, valid active state, unexpired lifetime, matching issuer/resource, valid sender binding if applicable, and appropriate scope. Afterwards, tenant, object ownership, and business policy continue to decide whether the request is permitted to execute.

RFC 7662 provides the introspection mechanism and active state; it does not by itself define every metadata field that must be present in every deployment. The AS–RS contract must define audience, expiry, scope, issuer, and sender-binding semantics. Spring Security provides the filter chain and introspector; the application must configure resource policy, secret handling, cache, resilience, and domain authorization.

Use this checklist as a release gate, not merely a configuration list. A system meets requirements only when both positive and negative tests pass, wrong-resource tokens are rejected, revocation stays within the objective, AS outages do not fail open, secrets are protected, and the operations team can observe as well as handle incidents.

### References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** roles, grants, access tokens and scopes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer transport and error semantics.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint and lifecycle.
- **RFC 7662 — OAuth 2.0 Token Introspection:** introspection request, active state and optional metadata.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource targeting.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegated/downstream token issuance.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof-of-possession and replay defense.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** current OAuth security guidance.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens:** introspection and principal/authority mapping.
- **Spring Security Reference — Authorization:** request and method authorization.
- **Spring Security Test Reference:** mock authentication and MockMvc testing.
- **OWASP API Security Top 10:** broken authentication and object-level authorization.
- **OWASP Authorization Cheat Sheet:** least privilege and deny-by-default.
- **OWASP Secrets Management Cheat Sheet:** protecting introspection credentials.
- **OWASP Logging Cheat Sheet:** preventing credential exposure.
