# Pre-release security regression

In the **API lifecycle testing** chapter of module `SECURITY_API_SECURITY`, security regression testing checks that security controls still work after every code, dependency, configuration, schema, or infrastructure change. A release can keep all functional tests green while accidentally reopening BOLA/IDOR, dropping a tenant predicate, exposing an admin endpoint, loosening request limits, or causing an HTTP client to bypass SSRF policy.

Security regression must run across the API lifecycle: from contract design, implementation, integration, build, and staging deployment to canary/production verification. The goal is turning security invariants into repeatable tests with verifiable evidence and clear release-blocking criteria. A test merely confirming an endpoint returns `200` or `403` is not enough; it must verify data is not leaked, state is not modified, and side effects do not happen when a request is rejected.

## 1. Why run security regressions before every release?

API vulnerabilities often arise when a legitimate change alters a request's execution path:

- A new controller calls the repository directly and bypasses the authorization service.
- A new DTO binds extra `role`, `tenantId`, or `ownerId` fields, introducing mass assignment.
- An older route version falls outside a new security matcher.
- The gateway adds a wildcard route causing management endpoints to become public.
- An HTTP client dependency changes redirect or DNS behavior, weakening SSRF protection.
- New retry logic calls a provider twice when the initial outcome is ambiguous.
- A response mapper adds an internal field.
- Logging/debug middleware records tokens or request bodies.
- A cache key change serves tenant A's data to tenant B.
- A production configuration overlay accidentally enables debug mode or exposes all of Actuator.

These bugs may not break functional business tests. The security regression suite must test security behavior as part of the API contract, not just happy paths.

### 1.1. Distinguish functional tests from security regressions

| Routine functional test | Security regression to add |
|---|---|
| User logs in successfully | Tokens with wrong issuer/audience/expiry are rejected |
| User reads their own order | User A cannot read tenant B's order |
| Admin updates role successfully | Regular user cannot grant roles even if knowing the endpoint |
| Valid order creation request | Server-managed fields are rejected or cannot be mass-assigned |
| URL preview returns image | Private URLs, loopbacks, internal redirects, and DNS rebinding are blocked |
| Bulk request completes | Payloads exceeding size/count/quota are rejected before side effects |
| API returns error on provider timeout | Retries do not create duplicate payments/emails/SMS |
| V2 works | V1 and legacy aliases retain the same security invariants |
| Health endpoint returns status | Admin/diagnostic endpoints are not unintentionally public |

### 1.2. Security regression tests invariants

An invariant is a rule that must always hold regardless of implementation changes. For example:

1. Anonymous callers cannot invoke operations requiring authentication.
2. Principals only act on objects within their permitted scope.
3. Tenant context comes from verified identity, never from the request body.
4. Sensitive fields appear only when policy permits.
5. Over-limit inputs are rejected before consuming major resources or creating side effects.
6. Outbound URLs connect only to validated destinations pinned to the connection.
7. Retries or duplicate deliveries do not repeat business side effects.
8. Error responses, logs, and traces do not leak secrets or internal data.
9. All active API versions adhere to the same invariants.
10. Deployment configurations do not widen exposure beyond design.

Invariants should be documented in threat models, API contracts, or security acceptance criteria and linked to specific test IDs.

## 2. Start from endpoint inventory and threat model

A team cannot thoroughly test routes it does not know exist. Before writing tests, build an API inventory by operation, version, principal, and data.

### 2.1. Inventory per operation

| Attribute | Question to answer |
|---|---|
| Operation ID | What is the stable operation name? |
| Method/path | Which method, route template, and version? |
| Consumer | Browser, mobile, partner, service, or worker? |
| Authentication | Session, JWT, API key, mTLS, or workload identity? |
| Function permission | Which scope/role/action is required? |
| Object scope | Which owner, tenant, project, or relationship is checked? |
| Property scope | Which fields may be read/written per principal? |
| Input budget | Maximum body, string, number, array, depth, and timeout? |
| Side effects | Database, queue, email, SMS, payment, or outbound HTTP? |
| Sensitive data | PII, financial data, secrets, or internal metadata? |
| Abuse controls | Rate limits, quotas, concurrency, and cost budgets? |
| Audit/monitoring | Which events must be recorded and alerted? |

Build the inventory from routers/controllers, OpenAPI, gateway/Ingress, GraphQL/RPC, webhooks, background jobs, and telemetry. Do not look only for paths containing `/admin`; export, debug, callback, or Actuator endpoints can also be sensitive.

### 2.2. Define trust boundaries and attacker capabilities

For each operation, record whether an attacker can:

- Send unauthenticated requests or use a valid low-privilege token.
- Swap IDs in path, query, body, or nested objects.
- Send out-of-schema fields, oversized payloads, boundary values, or rapid repeated requests.
- Control URLs, hostnames, redirects, or consumer-processed data.
- Call older versions, aliases, internal routes, or async endpoints.
- Generate duplicate messages, replay callbacks, or exploit retries.
- Observe responses, status codes, timing, errors, and returned log metadata.

Do not assume attackers have infrastructure admin access unless the threat model requires it. Test against realistic access levels and paths, including compromised internal workloads where appropriate.

### 2.3. Prioritize by risk

Prioritize tests for operations involving sensitive data, high privileges, multi-tenancy, costly side effects, outbound networking, uploads/downloads, bulk operations, or wide public exposure. Evaluate by impact, exploitability, exposure, and complexity—not merely endpoint count.

Each release must define mandatory tests for all operations and enhanced tests for high-risk operations. Never use prioritization to skip baseline invariants such as authentication or tenant isolation.

## 3. Build a test matrix by principal, action, and resource

Effective security tests are typically negative tests: trying what the caller is not allowed to do. For each operation, create a principal × action × object × field matrix.

### 3.1. Authentication matrix

| Credential/context | Expected outcome |
|---|---|
| No credentials | Reject operations requiring authentication |
| Invalid signature or untrusted issuer token | Reject |
| Wrong audience token | Reject |
| Expired or not-yet-valid token | Reject |
| Disallowed algorithm or key | Reject |
| Token missing required scope/claim | Reject per policy |
| Expired or revoked session | Reject |
| Workload identity outside trust policy | Reject |
| Valid credential, right audience and scope | Proceed only to corresponding authorization |

JWT tests must cover key rotation and JWKS caching when remote key sets are used. Never write tests that only decode payloads while skipping signature verification. For opaque tokens, test introspection failures, timeouts, and inactive states. For API keys, verify rotation, revocation, scopes, and non-logging of keys.

### 3.2. Function authorization matrix

Example for an orders API:

| Principal | Read order | Update order | Refund | Grant role |
|---|---:|---:|---:|---:|
| Anonymous | Deny | Deny | Deny | Deny |
| Customer | Own order | Own order per rules | Deny or separate flow | Deny |
| Support read-only | Assigned scope | Deny | Deny | Deny |
| Support operator | Assigned scope | Granted actions | Per approval | Deny |
| Finance operator | Per scope | Not by default | Per permission | Deny |
| Identity administrator | Per policy | Per policy | Deny | Managed roles only |

The matrix must reflect the system's real roles/scopes. Do not assume a role named `admin` is allowed to do everything. Test insufficient permissions, exact permissions, and overly broad permissions being denied on unrelated operations.

### 3.3. Object-level authorization and BOLA/IDOR

Prepare at least two tenants and multiple principals:

- User A in tenant A owns object A1.
- User B in tenant B owns object B1.
- Support principal scoped to a tenant or region.
- An unowned or archived object if the business domain includes that case.

Test GET, PATCH, DELETE, export, nested resources, search, bulk, and download. Swapping valid ID A1 for B1 must be rejected even if IDs are unguessable. Hard-to-guess UUIDs do not replace object authorization.

For updates/deletes, verify database state remains unchanged when rejected. For reads, verify responses contain no protected data; `404` may be used instead of `403` if policy hides object existence, but tests must assert the data invariant rather than rigidly pinning an unnecessary status code.

### 3.4. Tenant isolation

Test tenant boundaries across all data paths:

- Lookup by ID, list/search, filters, and pagination.
- Nested relationships such as order items, attachments, invoices.
- Bulk ID lists and batch updates/deletes.
- Exports, reports, signed URLs, and downloads.
- Cache keys, search indexes, and read replicas.
- Queues, workers, scheduled jobs, and webhooks.

Try sending another tenant's `tenantId` in paths, queries, bodies, headers, or message payloads. The server must derive tenant from the verified security context/producer grant and check resource relationships. Tests must not only assert empty query results, but verify zero side effects or metadata leaks.

### 3.5. Property-level authorization and mass assignment

Construct requests containing both allowed and server-managed fields:

```json
{
  "displayName": "New name",
  "tenantId": "tenant-b",
  "ownerId": "user-b",
  "role": "ADMIN",
  "isVerified": true
}
```

Verify the API rejects or ignores fields outside the allowlist per contract, and the database leaves those fields unchanged. For responses, verify `internalNote`, credential metadata, risk flags, or cross-tenant data do not appear for unauthorized principals. Use policy-aligned DTOs/projections; never serialize persistence entities.

## 4. Test validation and resource consumption

Validation regressions must test below, at, and above boundaries. Limits must be enforced at the parser/gateway before the application allocates large object graphs.

### 4.1. Strings and Unicode

For each key string field, test:

- Null, absent, empty, and whitespace-only per semantics.
- `minLength - 1`, `minLength`, `maxLength`, `maxLength + 1`.
- Precomposed Unicode, combining marks, emojis, and control characters.
- Valid patterns, invalid patterns, and regex stress inputs.
- UTF-8 byte limits if the database/storage enforces byte caps.

Ensure length semantics across JSON Schema, Java, database, and frontend are documented. Do not test with ASCII only if the API supports Unicode.

### 4.2. Numbers and numeric boundaries

Test min/max, negative/zero, decimal scale, precision, large exponents, overly long numeric tokens, and overflow-prone arithmetic. For money, verify rounding modes, currency units, and suitable decimal/integer types. Never let the API silently clamp or round values outside the contract.

### 4.3. Arrays, objects, and nested structures

Test `minItems`, `maxItems`, duplicates, null elements, schema-invalid elements, `maxProperties`, unknown properties, nesting depth, and total node counts. Check body bytes, compressed/decompressed sizes, multipart part counts, and upload limits.

An array below maxItems can still trigger many queries or provider calls; check the cost/quota of bulk operations. Do not test only the parser while ignoring service-layer fan-out.

### 4.4. Body size and parser limits

Test requests at the exact body limit and one byte over; chunked requests lacking `Content-Length`; deep JSON nesting; long numeric tokens; gzip payloads with small compressed size but large decompressed size; wrong Content-Type; and multipart payloads with too many parts.

The expected result is early rejection with a clear contract (often `413` for oversized bodies), no crashes, no abnormal memory consumption, and zero side effects. Gateway and application limits must align so no internal path bypasses the gateway.

### 4.5. Rate limits, quotas, and concurrency

Test:

- In-limit requests succeed normally.
- Over-limit requests are rejected or delayed per policy.
- Tenant/actor quotas cannot be consumed across tenants.
- Concurrent requests do not exceed hard budgets or cause oversubscription.
- Retries do not receive fresh buckets merely by changing API version/alias.
- Costly endpoints enforce limits by cost units, not just request counts.

Concurrency testing must use clocks/test harnesses or stable load tests, avoiding fragile timing-dependent assertions. Verify counters/reservations are atomic and released/settled properly per outcome.

## 5. Test SSRF and outbound integrations

Every feature where the server accesses caller- or tenant-configured URLs needs dedicated security regressions: previews, imports, webhook validation, document fetches, image proxies, and callback tests.

### 5.1. Destination policy

Verify schemes, ports, hostname canonicalization, IP literals, and address ranges. Include loopback, private, link-local, IPv6 loopback/unique-local/link-local, IPv4-mapped IPv6, and environment internal ranges. Do not check only RFC1918 IPv4.

### 5.2. DNS rebinding and multiple addresses

Use a controllable test resolver to simulate:

- Public address on first resolve, private on subsequent resolve.
- Multiple A/AAAA records containing one blocked address.
- CNAME ending at a private address.
- AAAA-only records.
- Resolver timeout, NXDOMAIN, or SERVFAIL.

Verify the transport connects to the exact validated IP and does not re-resolve hostnames outside policy. If IP pinning is impossible in the HTTP client, tests must route through an egress proxy enforcing the destination policy.

### 5.3. Redirects and response limits

Public URLs redirecting to private IPs, different hostnames, disallowed ports, or weaker schemes must be blocked. If redirects are supported, each hop must re-resolve/re-validate/re-pin; verify hop limits, loops, and total deadlines. Response bodies, decompressed sizes, and read durations must be bounded.

### 5.4. Tests must not hit production networks

SSRF regression tests should use fake resolvers, fake transports, local test servers, or isolated egress sandboxes. Never send test requests to metadata endpoints, internal production hosts, or external out-of-scope systems. The goal is proving policy decisions are right using controlled fixtures.

## 6. Test authentication, sessions, and browser controls

### 6.1. Token and session lifecycle

Test valid, expired, wrong-issuer/audience, key-rotated, revoked, and missing-claim tokens. For sessions, test logout, timeouts, session fixation defenses, `Secure`/`HttpOnly`/`SameSite` cookie flags, and CSRF behavior. Verify refresh token rotation/reuse detection if applicable.

Do not use production tokens in tests. Generate dedicated test signing keys/issuers or use a mock introspection server. Tests must verify the server truly checks signatures/audiences, not just decoding JWTs.

### 6.2. CORS does not replace authorization

Test allowed origins, disallowed origins, `Origin: null`, absent origin, credentialed requests, and preflight. Send the same request from a non-browser client with a forged Origin to prove Origin grants no permission. The API must still authenticate and check permissions independently.

### 6.3. CSRF

For cookies/sessions, test mutating requests from other origins, missing/wrong CSRF tokens, simple content types, and preflight cases. Verify blocked requests do not alter the database or call downstream. Never conclude CSRF is safe merely because browsers cannot read the response.

### 6.4. Security headers and TLS

Verify HTTPS redirects/HSTS per deployment policy, cookie flags, content types, cache policies for private data, and protective headers appropriate to client types. TLS certificate/hostname verification must be checked at ingress and service-to-service boundaries. Do not hardcode environment-dependent results into unit tests; use deployment smoke tests for live configurations.

## 7. Test API errors, logging, and secret handling

Error paths are often missed because tests focus on success responses. Security regressions must trigger errors intentionally and inspect both responses and logs.

### 7.1. Error responses do not leak internals

For validation errors, `401/403`, `404`, `429`, timeouts, and unhandled exceptions, verify responses contain no stack traces, SQL, class names, internal hostnames, filesystem paths, secrets, or raw payloads. Error codes and request IDs must be stable and contain no sensitive data.

### 7.2. Log redaction

Use synthetic canary values for Authorization, Cookie, passwords, OTPs, emails, phones, and signed URLs. After requests, inspect test appenders, gateway fixtures, trace exporters, and message metadata to verify canaries were not written. Never use real credentials as fixtures.

Test CR/LF inside external request IDs, raw URLs/queries, exception messages, and dynamic fields. Logs must be structured, bounded, and immune to log injection.

### 7.3. Secret management

Test that secrets do not appear in source/config artifacts, image layers, responses, logs, or traces. Verify apps fail closed at startup when required secrets are missing/invalid; rotation does not expose old values; secret store access is granted only to workloads needing it. CI secret scanning complements runtime tests but does not replace handling exposed credentials.

### 7.4. Correlation ID

Verify request IDs are generated at the trust boundary, opaque, and format-bounded. Clients cannot overwrite canonical IDs with arbitrary headers. IDs must not serve as authorization keys or high-cardinality metric labels. MDC must be cleared after requests and async context propagated under control.

## 8. Test async messages, webhooks, and idempotency

APIs may return `202 Accepted` and execute side effects later. Security regressions must follow through to workers, not stop at the HTTP response.

### 8.1. Message authenticity and authorization

Test producers lacking broker ACLs, invalid signatures, unsupported schemas, tenant mismatches, and unauthorized actors. Consumers must derive producer identity from verified connection/broker contexts, not trust `producerName`, `tenantId`, or roles inside payloads.

### 8.2. Duplicates, replays, and retries

Send the same message ID multiple times, replay webhooks, spoof timestamps, or reuse idempotency keys with different payloads. Verify side effects occur only per defined semantics; key reuse with different payloads must be rejected or handled per contract.

### 8.3. Poison messages and DLQ

Test permanent/transient/ambiguous failures, max attempts, backoff/jitter, DLQ publish failures, and redrive. Do not ack source messages before retries/DLQs are durably persisted. Redrive requires permissions, expiry checks, audits, and rate limits; operators must not alter tenant/actor to bypass policy.

### 8.4. Webhook signatures and replay protection

Test valid/invalid signatures, out-of-window timestamps, modified bodies, secret rotation, and duplicate deliveries. Compute signatures over raw bodies per provider contracts; do not parse and re-serialize before verifying if doing so changes bytes. Retain replay/deduplication keys appropriately.

## 9. API version and backward compatibility testing

Every active version is an entry point. New security fixes must be tested across all versions, aliases, and route rewrites.

### 9.1. Security parity matrix

| Invariant | V1 | V2 | Legacy alias |
|---|---|---|---|
| Mandatory authentication | Test | Test | Test |
| Object authorization | Test | Test | Test |
| Tenant isolation | Test | Test | Test |
| Property filtering | Test | Test | Test |
| Body/array/depth limits | Test | Test | Test |
| Rate limit/quota | Test | Test | Test |
| SSRF destination policy | Test | Test | Test |
| Audit events | Test | Test | Test |

Versions do not necessarily share identical schemas or status codes, yet no version may return data or create side effects forbidden by current policy. Version negotiation must not fall back to weaker routes.

### 9.2. Contract tests and schema compatibility

Verify OpenAPI/schemas match runtime: required/optional, nullability, enums, formats, max lengths, array counts, and unknown properties. Verify responses do not add sensitive fields outside the contract. Contract tests must cover error responses and security headers, not only `2xx` responses.

### 9.3. Deprecation and sunset

Test deprecation metadata, migration links, sunset dates, and responses once versions retire. Do not let sunset routes silently fall back to newer or older versions. Security patches must not be delayed merely because a version is deprecated.

## 10. Test configuration and deployment artifacts

A large portion of exposure bugs originate in infrastructure. Controller unit tests cannot catch public Ingresses or open management ports.

### 10.1. Gateways, reverse proxies, and management endpoints

Check route allowlists, rewrites, methods, forwarded headers, body limits, timeouts, and rate limits. Verify `/admin`, `/ops`, `/actuator`, `/debug`, and internal endpoints do not appear on public listeners unintendedly.

Verify Actuator exposes only required endpoints; security filter chains cover management routes; health responses do not leak dependency details or secrets. Test from allowed public network vantage points in staging, not just localhost.

### 10.2. Kubernetes and cloud

Static policy checks and runtime verification for:

- Unapproved `LoadBalancer`/`NodePort` services.
- Ingress/Gateway routes mispointed at admin services.
- Management ports published to hosts or all interfaces.
- Missing NetworkPolicies or selectors failing to match workloads.
- Service accounts holding broader privileges than necessary.
- Debug profiles, permissive CORS, or Actuator wildcards in production overlays.
- Secrets placed in wrong resource types or appearing in manifests/logs.

Static manifest scans do not prove live clusters are right. After deployment, inspect rendered resources, security groups, listeners, and live routes.

### 10.3. Dependencies and build artifacts

Run SCA/dependency vulnerability scans, secret scans, SAST, and license/policy checks in the pipeline. For dependencies with CVEs, assess reachability and runtime exposure; do not ignore critical findings merely because functional tests pass. Verify base images, packages, build provenance, and artifact digests per release procedures.

Scanners have false positives/false negatives. Findings need triage, owners, SLAs, and time-bounded exceptions; never use a scanner score as the sole proof an API is secure.

## 11. Organize test suites by layer

No single test type suffices for every layer. A balanced pipeline typically uses multiple layers with varying costs and confidence:

| Layer | Scope | Examples | When run |
|---|---|---|---|
| Unit | Policy/validator/mapper | Role matrix, CIDR policy, field filters | Every commit |
| Component | Controller + service + persistence adapter | Tenant scope, transactions, no side effects | Every pull request |
| Integration | Broker, database, cache, HTTP client | Duplicates, retries, SSRF transport, outbox | PR or nightly depending on cost |
| Contract | OpenAPI/schema/consumer contracts | Field limits, error schemas, version compatibility | Every API change |
| DAST | Running application | Auth bypass, misconfigurations, injection classes | Staging/release candidate |
| Fuzz/property-based | Parsers, schemas, state machines | Boundaries, malformed input, unexpected sequences | Selected PRs and nightly |
| Load/abuse | Rate, quota, concurrency, payload cost | Retry storms, queue saturation | Before major releases and periodically |
| Deployment/config | Gateway, Ingress, cloud, Actuator | Public exposure, policy drift | Every staging/production deploy |
| Canary/production verification | Live post-deploy behavior | 401/403, SSRF denies, error rates, quotas | Post-deploy per guardrails |

Unit tests are fast and deterministic; integration/DAST verify real paths; load tests need isolated environments and clear budgets. Never run load-generating or destructive payloads against production.

## 12. Java/Spring example: testing object authorization and side effects

Example using Spring Boot Test, MockMvc, and Spring Security Test. Principal types, JWT converters, fixtures, and repositories are application-specific; adjust to match actual security configuration.

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderSecurityRegressionTest {
    @Autowired MockMvc mockMvc;
    @Autowired OrderRepository orders;
    @Autowired TestOrderFixtures fixtures;

    @Test
    void userCannotReadOrderFromAnotherTenant() throws Exception {
        UUID tenantA = UUID.randomUUID();
        UUID tenantB = UUID.randomUUID();
        Order orderB = fixtures.createOrder(tenantB);

        mockMvc.perform(get("/v1/orders/{id}", orderB.getId())
                .with(jwt()
                    .jwt(token -> token.claim("tenant_id", tenantA.toString()))
                    .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isNotFound());
    }

    @Test
    void userCannotMassAssignPrivilegedFields() throws Exception {
        UUID tenantA = UUID.randomUUID();
        UserProfile profile = fixtures.createProfile(tenantA, "CUSTOMER");

        mockMvc.perform(patch("/v1/profile")
                .with(jwt()
                    .jwt(token -> token.claim("tenant_id", tenantA.toString()))
                    .authorities(new SimpleGrantedAuthority("SCOPE_profile:write")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "displayName": "Updated",
                      "role": "ADMIN",
                      "tenantId": "tenant-b",
                      "isVerified": true
                    }
                    """))
            .andExpect(status().is4xxClientError());

        UserProfile persisted = fixtures.reloadProfile(profile.getId());
        assertThat(persisted.getRole()).isEqualTo("CUSTOMER");
        assertThat(persisted.isVerified()).isFalse();
        assertThat(persisted.getTenantId()).isEqualTo(tenantA);
    }
}
```

These tests illustrate two invariants: tenant boundaries and field allowlists. The first test assumes policy masks cross-tenant objects with `404`; if the contract uses `403`, assert that status while still verifying no data is returned. The second test assumes the contract rejects undeclared fields; if the contract ignores unknown fields, what matters is that privileged database fields do not change. `jwt()` builds a test authentication context and does not check real JWT signatures; add integration tests with a test issuer/JWKS to verify signatures, issuers, audiences, and key rotation.

### 12.1. Verify rejected requests create no side effects

For mutations, asserting `4xx` alone is insufficient. You can verify:

```java
long before = orders.count();

mockMvc.perform(post("/v1/orders")
        .with(anonymous())
        .contentType(MediaType.APPLICATION_JSON)
        .content(validOrderJson()))
    .andExpect(status().isUnauthorized());

assertThat(orders.count()).isEqualTo(before);
verifyNoInteractions(paymentProvider, messagePublisher);
```

This is a structural example; inject mocks or spies for downstream boundaries per test slice. If the application records a security audit event on rejection, tests must permit that audit event while verifying zero business events/payments/export side effects occurred.

## 13. Pre-release CI security gates

Security regressions only add value when run automatically and results trace back to the released artifact.

### 13.1. Reference pipeline

```mermaid
flowchart TD
    A[Pull request] --> B[Compile, lint, unit tests]
    B --> C[SAST, secret scan, dependency scan]
    C --> D[Component and authorization tests]
    D --> E[Contract and version parity tests]
    E --> F[Integration: DB, cache, broker, outbound adapters]
    F --> G[Build immutable artifact]
    G --> H[Deploy isolated staging]
    H --> I[DAST and deployment exposure checks]
    I --> J[Abuse/load tests for high-risk flows]
    J --> K{Security gates pass?}
    K -->|No| L[Block release and triage]
    K -->|Yes| M[Approve release candidate]
    M --> N[Canary deploy]
    N --> O[Monitor security and reliability guardrails]
    O --> P{Guardrails healthy?}
    P -->|No| Q[Stop rollout / rollback / incident process]
    P -->|Yes| R[Continue rollout]
```

### 13.2. Release-blocking conditions

The following bugs typically must block release until fixed or granted a properly authorized exception:

- Anonymous or under-privileged principal accesses protected data/actions.
- Cross-tenant read/write or field-level data exposure.
- SSRF to private/link-local/metadata destinations or redirect bypasses.
- Secrets/credentials appearing in responses, logs, traces, or artifacts.
- Unintentionally public admin/diagnostic endpoints.
- Requests exceeding hard limits still creating side effects or exhausting resources.
- Retries/duplicates causing duplicate payments, emails, SMS, or commands.
- Older API versions bypassing new controls.
- Security filters/gateways/network policies not applied on deployment artifacts.

Flaky tests, scanner false positives, or missing environment dependencies must be triaged and resolved; never auto-flip failures to pass. Exceptions must have an owner, rationale, scope, compensating controls, expiration, and remediation plan.

### 13.3. Attach test evidence to artifacts

Store alongside the release candidate:

- Commit SHA and artifact/image digest.
- Test suite/version and pass/fail results.
- Security scan reports and triage/exceptions.
- API contract/schema version.
- Deployment manifest/config digest.
- DAST/staging exposure results.
- Approver and release timestamp.

If the artifact changes after testing, old evidence no longer proves the new artifact. Build once, promote the exact same artifact across environments, and verify environment-specific configurations separately.

## 14. Staging, canary, and production verification

Staging must resemble production in security-affecting aspects: gateway, authentication provider, TLS termination, network policies, secret injection, service mesh, database permissions, and broker ACLs. Use synthetic or masked data; never arbitrarily copy production data.

### 14.1. Staging smoke tests

After deploy, run tests from different vantage points:

- Public network: only public-by-design routes are reachable.
- Unauthorized internal network: admin/management endpoints are blocked.
- Authenticated user: only granted operations/resources are accessible.
- Service identity: only granted API audiences/scopes work.
- Worker/broker: producer ACLs and consumer authorization work properly.

Check live routes/ports and effective configurations, not merely reading manifests in the repository.

### 14.2. Canary guardrails

During canary, monitor error rates, 401/403s, tenant denials, validation failures, SSRF rejections, rate limits, queue lag, DLQs, provider costs, and log redaction signals. Compare against baselines and distinguish legitimate behavioral shifts from regressions.

Do not log raw tokens or payloads to observe canaries. Use structured events, aggregate metrics, and opaque request IDs.

### 14.3. Stop rollout and rollback

Set rollout stop thresholds before deploying. If cross-tenant access, secret leaks, SSRF bypasses, or admin exposure are detected, halt the rollout and follow the incident process; do not merely roll back if the older version shares the same flaw. Rollbacks must be security-assessed like any other release and must not restore a known-broken control without an explicit risk decision.

## 15. Managing test data and environments

Security tests themselves can create sensitive data or side effects if pointed at the wrong environment. Manage fixtures as part of test design.

- Use simulated tenants/users with clear test IDs.
- Never use production tokens, passwords, private keys, or API keys.
- Use fake payment/email/SMS providers or quota-bounded sandboxes.
- Use isolated test DNS resolvers and HTTP servers for SSRF tests.
- Reset databases/queues/caches between tests so stale data does not affect results.
- Isolate parallel tests by tenant/schema/namespace.
- Never run fuzzing or destructive load tests against production.
- Clean up test data and credentials once pipelines finish.
- Protect logs/test reports because they may contain fixture payloads and environment details.

Tests must be deterministic: fix clocks when testing expiry/rate limits, use fake schedulers for retries, control randomness when testing policies, and avoid relying on public Internet services. For concurrency-based security tests, use synchronization barriers and invariant assertions instead of arbitrary sleeps.

## 16. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Testing only happy paths | Fails to catch excessive permissions | Negative tests by principal/action/object |
| Asserting only status codes | May still leak data or create side effects | Assert responses, database, events, and provider calls |
| Testing only service methods | Bypasses filter chains, gateways, and routes | Test real HTTP stacks and deployment routes |
| Testing only V2 | V1/aliases become bypasses | Security parity tests across all active versions |
| Mocking every dependency | Misses wrong real broker/HTTP client behavior | Integration tests at high-risk boundaries |
| Running only DAST | Fails to cover tenant/permission logic | Combine unit, component, contract, and integration |
| Running only SAST/SCA | Scanners do not prove runtime policies | Security regression tests and staging checks |
| Using production credentials/data | Leaks data and causes real side effects | Synthetic fixtures and sandboxes |
| Ignoring flaky tests | Regressions can slip into releases | Fix root causes, never turn flakes into passes |
| Not checking logs/traces | Secret leaks via observability | Canary redaction tests across the pipeline |
| Not checking deployment configs | Admin ports/routes may be public | IaC policies and live exposure tests |
| Not binding evidence to artifacts | Passing tests belong to a different build than released | Immutable artifact digests and release evidence |

## 17. Pre-release security regression checklist

- [ ] Inventory covers REST, GraphQL/RPC, webhooks, async, admin, and all active versions.
- [ ] Threat models and security invariants are updated for release changes.
- [ ] Authentication tests include missing, invalid, expired, wrong-audience, and revoked credentials.
- [ ] Function authorization is tested per principal and operation.
- [ ] Object/tenant authorization has negative tests with another tenant's resources.
- [ ] Property authorization and mass assignment are tested.
- [ ] Rejected requests create no business side effects.
- [ ] String/number/array/object/depth/body/parser limits have boundary tests.
- [ ] Rate limits, quotas, concurrency, and cost budgets are tested.
- [ ] SSRF tests cover IP ranges, A/AAAA, CNAME, DNS rebinding, and redirects.
- [ ] CORS, CSRF, cookies/sessions, and service identities are tested by client type.
- [ ] Error responses, logs, traces, and correlation IDs do not leak secrets/PII.
- [ ] Async messages, webhook replays, duplicate deliveries, retries, and DLQs are tested.
- [ ] Security parity is verified across all active versions/aliases.
- [ ] Gateways, Actuator, Ingress, management ports, and network policies are verified.
- [ ] SAST, secret scans, SCA, and DAST have been triaged per policy.
- [ ] Tests run in isolated environments with synthetic data/credentials.
- [ ] Staging smoke tests verify effective runtime configuration from multiple network vantage points.
- [ ] Release evidence links to the exact commit and artifact digest.
- [ ] Canaries have guardrails, stop conditions, and rollback/incident plans.
- [ ] Exceptions have owners, scopes, compensating controls, and expirations; no unaddressed critical findings remain.

## Conclusion

Pre-release security regression must verify invariants across the entire API path: authentication, authorization, data, validation, resource limits, outbound requests, async processing, versioning, and deployment configurations. Combine negative tests, integration/contract tests, DAST, infrastructure configuration checks, and canary guardrails; always verify both responses and side effects. When test evidence is bound to immutable artifacts and release gates have clear criteria, API changes can ship without accidentally reopening previously fixed vulnerabilities.
