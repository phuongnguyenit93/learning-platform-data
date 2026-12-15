# Post-Deployment Verification for HMAC Request Authentication Systems

## 1. Objective: A Successful Deployment Does Not Guarantee Secure Authentication

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, each HTTP request is authenticated with **HMAC using a shared secret** over a **canonical request** agreed upon by client and server. Depending on the signing contract, the canonical request may cover method, URI, headers, and/or body digest. The system also requires **timestamps/nonces against replay**, **key rotation/revocation** management, proper **proxy/gateway** behavior, and separation between **authentication** and **authorization**.

The **Operations** chapter focuses on preserving these guarantees once software runs live. **Post-deployment verification** guides evaluating a release just shipped to staging or production: **does the service function accurately, keep rejecting invalid requests, and maintain consistent trust boundaries across every instance?**

An HTTP 200 health check only proves the process or health endpoint responds. It **does not prove**:

- The gateway forwards the exact path/query/headers/body the client signed.
- A valid HMAC signature traverses the new filter, key lookup, timestamp, and nonce store.
- An **invalid** signature or revoked key is **not** accepted.
- Two concurrent requests sharing a nonce on two replicas cannot execute business logic twice.
- An authenticated principal lacking permissions is still blocked by authorization.
- When the secret store or nonce store fails, the verifier still **fails closed**.

Therefore, a safe rollout requires **security smoke tests**, metrics, auditing, config-drift detection, rollout-halt criteria, and rollback procedures **that never resurrect revoked credentials**.

**After this lesson, you will be able to:** build an ordered post-deploy checklist, design synthetic principals, write Java 17 probes using test-only credentials, assert expected HTTP statuses and side effects, configure canary gates and observability thresholds, verify multi-replica consistency, and choose appropriate rollback or forward-fix paths.

> Commands, endpoints, timings, and thresholds in this lesson are **illustrative examples**, not default Spring Security/HMAC settings. Before running against production, ensure approved synthetic endpoints, credentials, permissions, and traffic caps exist. Never use test requests to trigger real payments, transfers, or real data access.

## 2. The Request Path Must Be Verified Outside-In

~~~mermaid
flowchart TD
    A[Synthetic client with test secret] --> B[Public ingress / TLS]
    B --> C[Gateway / WAF / proxy rewrite]
    C --> D[HTTP parser + route matcher]
    D --> E[HMAC authentication filter]
    E --> F[Header/canonical request + body digest]
    F --> G[Key resolution + validity + MAC verification]
    G --> H[Timestamp / atomic nonce claim]
    H --> I[Authenticated principal]
    I --> J{Authorization}
    J -- Authorized --> K[Read-only synthetic handler]
    J -- Unauthorized --> L[403; handler unexecuted]
    E --> M[401 on bad credential]
    G --> N[503 when key cannot be checked]
    H --> O[503 when nonce store unavailable]
~~~

In the diagram, timestamp sits after MAC to highlight the trust boundary. Implementations may **check syntax/timestamp early** to avoid expensive lookups, provided the contract defines the outcome explicitly, MAC remains mandatory prior to authentication, and **nonces are claimed only after valid signatures**.

### 2.1. Four Distinct Verification Layers

| Layer | Question Verified | Evidence |
|---|---|---|
| **Deployment/infra** | Are pods ready, TLS working, routes active? | Deployment status, readiness, gateway logs |
| **Cryptographic contract** | Do client and server produce identical canonical bytes, matching key/profile? | Golden vectors, signed synthetic requests |
| **Security semantics** | Are bad MACs, replays, revocations, and unauthorized calls blocked? | Negative probes, audit events, zero side effects |
| **Operational behavior** | On dependency faults or rollout shifts, does the system fail closed and recover? | Health, metrics, controlled fault injection, rollback tests |

A deployment passes only when all four layers provide proper evidence. **Never treat high 2xx rates as the sole metric**: if a filter was accidentally disabled and accepts unsigned requests, success rates climb while security has failed.

## 3. Post-Deployment Workflow Across Control Gates

Recommended sequence for deployments affecting HMAC:

~~~mermaid
flowchart TD
    A[Preflight: version, policy, key, rollback] --> B[Deploy small canary]
    B --> C[Valid smoke via real ingress]
    C --> D[Approved negative probes]
    D --> E[Replay / key / authz invariants]
    E --> F[Inspect metrics, logs, and regional drift]
    F --> G{Security gate and SLO gate PASS?}
    G -- Yes --> H[Ramp traffic in stages]
    H --> F
    G -- No --> I[Freeze rollout + mitigate]
    I --> J{Rollback safe per key policy?}
    J -- Yes --> K[Roll back software version]
    J -- No --> L[Forward-fix / isolate / safely disable route]
    H --> M[Stabilize + record evidence]
~~~

Traffic steps like 1%, 5%, 25%, 100% are **canary examples**. Allocations, bake times, and halt criteria must reflect real traffic, replica counts, cache TTLs, client batch schedules, and endpoint risk. Running a single probe against one pod never proves an entire region is safe.

### 3.1. Pre-Deployment Preflight

Confirm:

1. **Exact versions**: image digest, build ID, release SHA, security chain config, gateway route version, feature flags, and DB/secret-store changes.
2. **Signing contract**: accepted signature profiles, methods, public URIs, queries, signed headers, raw body/digest, charsets, line endings, timestamp format, nonce rules.
3. **Key policy**: permitted key IDs, active/overlap/revoked lifecycles, secret storage/cache/invalidation, and tenant policies.
4. **Anti-replay**: nonce store endpoint, atomic operation, TTL, partition scope, deadlines, and fail-closed settings.
5. **Authorization**: authority/tenant/resource requirements per protected route; no unintended `permitAll` fallbacks.
6. **Synthetic test tenant**: test identity/credential, **read-only or no-op** endpoint holding zero real data; least-privilege scope.
7. **Observability**: dashboards, alerts, audit reason enums, trusted trace/correlation IDs, baseline SLOs.
8. **Execution authority**: canary approvers, security owners, emergency channels, and rollback strategy.

If any **core** item—credential, nonce store, revocation policy, or route mapping—is unclear, never treat "service ready" as readiness to ramp load.

## 4. Designing Synthetic Identities and Probe Endpoints

Production security probes must never trigger real business side effects. A safe fixture set includes:

| Component | Example | Constraint |
|---|---|---|
| Principal | `synthetic-hmac-probe` | Not a real customer account |
| Key ID | `synthetic-probe-v2` | Scoped strictly to test tenant/namespace |
| Secret | Fetched from secret manager under least privilege | Never hardcoded in source/logs/CI output |
| Authority | `probe:read` | No payment or data-write permissions |
| Success endpoint | `GET /public/health/signed-probe` | Zero side effects; enforces real HMAC |
| Unauthorized endpoint | `GET /public/health/admin-probe` | Requires an authority the principal lacks |
| Nonce | Random, fresh per request | Never reused across positive/negative tests except replay tests |
| Timestamp | Current UTC per contract | Probe clock synced with server |
| Correlation | System-controlled Request ID | Used for audit correlation; **never** a metric tag |

The synthetic principal **must never bypass HMAC**. If the probe route is marked `permitAll` or a filter mocks a 200, the test fails to validate the live HMAC chain. Success can return HTTP 204 with non-sensitive metadata; never echo key ID, MAC, or raw canonical strings.

### 4.1. Production Probes Differ From Staging Fault Injection

**Production probes** should:

- Run read-only/no-op at low, rate-limited frequency, marked in audits via trusted sources.
- Use immediately revocable test keys with zero real-data permissions.
- Execute negative probes strictly at approved cadences—avoid firing thousands of malformed requests that trigger WAFs, lockouts, or consume real partner quotas.
- Never intentionally shut down Redis/secret manager/KMS during peak hours just to test fail-closed behavior.

**Staging/pre-production** is where fault injection belongs: cutting off key stores, throttling nonce stores, testing multi-replica races, key revocation, large clock skew, and edge-case gateway rewrites. Run production fault injection only under an approved chaos program with controlled blast radius.

## 5. Positive Smoke Tests: Valid Requests Must Traverse the Full Security Chain

A baseline smoke test sends a request like:

~~~http
GET /public/health/signed-probe?check=postdeploy HTTP/1.1
Host: api.example.test
X-Key-Id: synthetic-probe-v2
X-Timestamp: 2026-11-28T10:00:00Z
X-Nonce: 74f2601e-20e7-449f-a4b8-592e2c339d69
X-Signature: <base64-hmac-mac>
~~~

The server resolves the synthetic client's key record to verify the signature. Only when the MAC matches, timestamp falls in window, and nonce claim succeeds does it build `Authentication` and proceed. If the route requires `probe:read`, the principal must hold that permission to receive 2xx/204 per contract.

**Expected evidence**:

- HTTP status and latency within agreed thresholds.
- Exact route ID/region/build version recorded as serving the request.
- `authn_accepted` counter increments accordingly without unexpected MAC/replay/key-unavailable errors.
- Probe handler invoked **once** with **zero writes**.
- Zero shared secrets, expected MACs, signed canonical bodies, or nonces in logs.

Never treat a cached 200 from the gateway as success: configure signed probe endpoints with **no response caching** and confirm requests hit the new version's verifier. Separate gateway health endpoints do not substitute for synthetic HMAC tests.

### 5.1. Useful Post-Deployment Golden Vectors

Tests should include an **independent golden vector** for the active signature profile. Example hypothetical signing contract:

~~~text
HMAC-V1
<METHOD_UPPERCASE>
<TRUSTED_PUBLIC_RAW_PATH>
<TRUSTED_PUBLIC_RAW_QUERY_OR_EMPTY>
<KEY_ID>
<UTC_TIMESTAMP>
<NONCE>
<LOWERCASE_HEX_SHA256_OF_EXACT_BODY_BYTES>
~~~

Lines joined by LF, UTF-8 encoded, no trailing LF. **This is solely an illustrative contract**; if the live API uses signed headers or another version, probes must match the real API contract. Golden vectors should be validated by two independent implementations (e.g., client SDK and server) to catch shared bugs such as both sides omitting query strings.

## 6. Negative Probes: Reject Bad Requests Without Executing Handlers

Never send only valid requests. A deployment might accidentally drop a filter or turn on a fallback, letting unsigned requests receive 2xx.

| Probe | How to Construct | Expected |
|---|---|---|
| Missing signature | Omit signature header on protected probe route | **401** per contract, handler unexecuted |
| Bad HMAC | Sign A, send request B keeping A's MAC | **401**, handler unexecuted |
| Altered query | Sign `check=postdeploy`, send `check=other` | **401** if query is signed |
| Altered path | Sign route A, send protected route B | **401** if path is signed |
| Altered body | Sign body A, send bytes B | **401** if body digest is signed |
| Expired timestamp | Stale timestamp with valid MAC | **401**, handler unexecuted |
| Nonce replay | Resend previously accepted request | **401**, handler not called a second time |
| Revoked key | Sign with revoked test key | **401**, unauthenticated |
| Missing authority | Valid MAC, principal lacks permission | **403**, handler unexecuted |
| Key/nonce store unavailable | Staging fault injection | Illustrative **503**, fail closed |
| Oversized body | Bounded test payload, staging | **413** per HTTP policy |

**Distinguish 401 causes.** If a test alters the query while reusing an **already-claimed** nonce, the 401 may come from replay rather than MAC query validation. Give every negative case a fresh nonce; sign the baseline data under that fresh nonce, then mutate only one signed field. Reserve nonce reuse strictly for the replay test.

**Never blast unbounded negative probes into production.** Use synthetic endpoints, test keys, low cadences, and coordinate with WAF/on-call; if key-ID rate limits or lockouts exist, document permitted probes and evaluation methods.

### 6.1. HTTP Status Does Not Prove Complete Behavior

A 401 emitted after a controller already wrote to the DB is still a security failure. In staging/integration tests, assert further:

~~~text
given: protected handler + synthetic key + event/database spy
when: send invalid MAC / replay / insufficient authority
then:
  HTTP status = expected rejection
  handler invocation = 0 for rejected requests
  database writes = 0
  events published = 0
  downstream commands = 0
~~~

In production no-op probes, count invocations inside the synthetic handler and inspect audits rather than touching live DBs; **never trigger real side effects hoping to roll them back**.

## 7. Validating Canonical Requests Through Gateways/Proxies

Deployment paths may include TLS termination, WAFs, path rewrites, query normalization, Content-Encoding transforms, or header additions/removals. Such mutations can cause client and verifier to construct different canonical bytes.

| Gateway Transformation | Post-Deploy Test | Risk |
|---|---|---|
| Public path → internal path | Sign public path, send via real ingress | Verifier hashes wrong internal URI and rejects valid requests |
| Query reorder/percent-encoding | Build raw/canonical vectors per contract | Bad MAC or verifier/handler semantic divergence |
| Strip/append signed headers | Probe with exact signed header set | Authn fails or signed coverage shrinks |
| Normalize `//` or dot segments | Staging path-ambiguity matrix | Security matcher and router disagree on target |
| Body decode/re-serialize | Probe fixed body bytes | Digest mismatch or handler parses different payload |
| Forwarded metadata | Send spoofed `X-Original-URI` from test client | Spoofed header cannot override signed public target |
| HTTP/2 ↔ HTTP/1.1 | Test across client protocols | `:path`/request-target equivalence preserved |
| Cross-region routing | Compare identical vector per ingress | Config drift, differing keys/policies |

**Never treat client-supplied `X-Forwarded-*`/`X-Original-URI` as trusted evidence.** If a service must reconstruct the public target, use only metadata emitted by a trusted gateway where ingress strips/overwrites client headers over a controlled hop (network identity/mTLS or equivalent). Verify route matching so signatures verified for endpoint A cannot execute endpoint B.

Direct-to-service probes help isolate bugs, yet **never replace** smoke tests traveling the exact ingress/edge path partners use. Direct gateway bypasses should typically be blocked by network policies in production.

## 8. Timestamps, Clock Skew, and Anti-Replay Nonces

### 8.1. UTC Freshness

Suppose the contract allows timestamps within `now ± W` with `W = 300 seconds`, inclusive at both ends. Rules:

~~~text
timestamp < now - W -> expired
timestamp > now + W -> future
otherwise           -> freshness valid
~~~

Post-deployment checks:

- Compare NTP/time-sync health across nodes/regions, clock drift, and cross-replica consistency.
- Verify UTC/offset formatting matches contract; never assume local time.
- Use `Clock.fixed` in staging boundary tests; production probes run against live trusted clocks.
- Inspect `expired` and `future` metrics per route without treating client timestamps as identity proof.
- Never widen windows carelessly to suppress 401s; wider windows increase replay exposure.

### 8.2. Nonces Must Be Claimed Atomically

A valid MAC **does not stop replay** when a request is resent. A shared multi-replica nonce store must run an operation equivalent to:

~~~text
SET hmac:nonce:<trusted-scope>:<hash(nonce)> 1 NX PX <ttl-ms>
~~~

Redis `NX` + `PX` executes in **one atomic operation**; never `GET` then `SET`, since two concurrent requests both see "missing." Nonce scoping must use the **authenticated** client/key identity, never an untrusted key ID header. TTL must span the entire lifetime a request/signature could be accepted; for symmetric windows, account for roughly `2W` from earliest receipt rather than assuming `W` suffices.

**Multi-replica staging post-deploy test**:

~~~text
Client sends identical valid HMAC + nonce N concurrently
       ├──> Service replica A ──┐
       └──> Service replica B ──┴──> shared nonce store

Expected:
  exactly one atomic nonce claim succeeds
  at most one protected handler invocation
  the other request is rejected as replay
~~~

If both requests fail 401 due to bad timestamps, the test did not prove atomicity. Maintain a valid baseline and observe claim results. If the store is unreachable, every request whose replay cannot be checked must **fail closed** instead of assuming nonces are fresh.

## 9. Verifying Key Lifecycles and Key Cache Consistency

Key lookups may be cached per pod; a new release can accidentally use stale caches or delay revocations. Post-deploy verification must reconcile **key state** against policy.

| Scenario | Check |
|---|---|
| Newly activated key | Replicas accept key at agreed `notBefore` |
| Permitted K1/K2 overlap | Active keys signing per profile remain accepted |
| Revoked K1 | No replica accepts K1 beyond revocation propagation bound |
| Key past `notAfter` | Rejected even if cache entry still has TTL |
| Unknown key ID | Returns generic credential error; no existence leak |
| Key store timeout | Returns unverifiable error; never caches timeout as `NOT_FOUND` |
| Secret manager rotation | Verifier selects exact secret/key version; never tries all secrets |
| Deprecated HMAC profile | No fallback to old algorithm when new profile fails |

**Never revoke a live partner production key just to run a smoke test.** Use dedicated synthetic keys in staging, or scope-limited production test keys under an approved revocation workflow.

### 9.1. Verifying Cache Invalidation

A valuable test:

~~~text
1. Prime caches on replicas A and B with active key K.
2. Revoke K in the test key store.
3. Publish invalidation/policy update per design.
4. Send requests signed with K to every replica.
5. Verify K is rejected within published SLA bounds.
6. Simulate one replica missing invalidation (staging).
7. Confirm fallback never accepts stale keys against policy.
~~~

Cache TTL **only caps staleness**, never guaranteeing instant revocation. Application rollbacks must likewise never resurrect revoked keys. Whenever key state cannot be confirmed reliably, **fail closed**.

## 10. Ensuring Authorization Remains Independent of HMAC

Successful authentication proves a request was signed with an authorized key/client's secret; **it does not grant** access to every route or tenant.

Post-deploy checks must verify:

1. Principal holding `probe:read` calls protected read-only probe: authn succeeds, authz allows.
2. Same principal calls route requiring `probe:admin`: MAC still valid yet **403 Forbidden**.
3. Two synthetic tenants: valid MAC for tenant A **must not** act on tenant B's resources.
4. Alternate HTTP methods (GET/POST) and alias paths: zero paths bypass the HMAC chain or policy.
5. With method-level security, configuration updates do not silently disable annotations/authorization managers.

Never use `@WithMockUser` as a substitute for HMAC authentication in integration tests; mock principals hide filter bugs. Nor trust client-supplied `X-Tenant-Id` or `X-Role` headers as authority without verifying bindings against the key record.

**HTTP responses** must distinguish: `401` for unauthenticated/bad credentials; `403` when authenticated yet lacking permissions. Authorization failures must produce zero business side effects.

## 11. Fail-Closed Behavior and Dependency Health

Conditions that must act as **hard rollout blockers** within protected scopes:

- Missing key store yet requests succeed via `catch(Exception) { return true; }`.
- Nonce store fails yet the filter skips `claimOnce`.
- Oversized requests accepted and buffered unboundedly.
- HMAC filter missing from a protected route or replica.
- Revoked keys continue working due to out-of-policy stale caches.
- Gateway or middleware builds `Authentication` from unverified headers.

When dependencies fail, **reject requests safely** (e.g., HTTP 503), never "lower security to protect uptime."

| Dependency | Staging Fault Injection | Expectation |
|---|---|---|
| Trusted key repository | Timeout, 5xx, network partition | Never treat as unknown key; 503/fail closed |
| Secret manager/HSM | Quota exceeded, timeout, unavailable | Never guess keys or bypass MAC |
| Nonce store | Redis down, high latency | Never pass nonces without claiming |
| Policy/config store | Unable to verify allowed profile/revocations | Never authorize using out-of-policy stale data |
| Gateway trust metadata | Spoofed headers, ambiguous routes | Reject forged signed targets |
| Time synchronization | Clock skew on one replica | Never inconsistently accept/reject past allowed window |

**Production post-deploy** primarily verifies dependency readiness and behavior via **safe probes**. Destructive fault injection belongs in staging or approved isolated test zones.

## 12. Post-Rollout Observability: Metrics, Traces, Logs, and Audits

Post-deploy dashboards need more than raw request counts. Check **accurate reason classifications and denominators**.

| Signal | Purpose | Red Flags |
|---|---|---|
| Total requests to protected routes | Volume and traffic split | Canary traffic not hitting new pods |
| Authn accepted/rejected/unavailable | Measures auth behavior | Sudden accepted jump when filter skipped |
| Signature invalid / expired / future | Catches contract/clock bugs | Spike following gateway deploy |
| Replay rejected | Tracks duplicate nonces | Unexpected jump on client retry bugs |
| Key lookup errors/timeouts | Separates 401 from 503 | Secret manager/cache trouble |
| Nonce claim latency/errors | Monitors anti-replay | Rising p99, backlog, or 503s |
| HTTP 401/403/413/429/503 | Classifies errors and load | Abnormal 403 drop from missing policy |
| Authn/HTTP p50/p95/p99 | Latency and tail latency | Slowdowns from key/nonce/body processing |
| Key rotation/revocation propagation | Cross-replica policy sync | Stale pods accepting revoked keys |
| Business side-effect audits | Zero processing of rejected requests | Writes occurring after authn failure |

### 12.1. PromQL Examples

Assuming counter `hmac_auth_requests_total` uses **finite** labels `service`, `route`, `outcome`, and `reason`.

Signature rejection rate:

~~~promql
sum by (service, route) (
  rate(hmac_auth_requests_total{
    outcome="rejected",
    reason="signature_invalid"
  }[5m])
)
~~~

Authentication failure ratio (keep 503s separate from credential rejections if policy isolates `unavailable`):

~~~promql
sum by (service, route) (
  rate(hmac_auth_requests_total{outcome="rejected"}[5m])
)
/
clamp_min(
  sum by (service, route) (
    rate(hmac_auth_requests_total[5m])
  ),
  1e-9
)
~~~

This is a **ratio over counted attempts**, not necessarily over all gateway requests. Enable ratio alerts only with sufficient denominator volume; never alert off a handful of synthetic probes. Document which stage emits each metric to avoid double-counting a single request across filters, gateways, and global exception handlers.

### 12.2. Which Labels Must Never Enter Metrics?

Never use these values as metric tags:

- Unverified raw `X-Key-Id`, raw tenant/client IDs, or arbitrary version headers.
- Nonces, timestamps, full HMAC signatures, body hashes, canonical requests.
- Raw URIs/queries, request/trace IDs, arbitrary client IPs, or user agents.

They can leak sensitive data or trigger **cardinality explosions** under random attacker inputs. Use server-controlled route IDs/templates, reason/outcome enums, environment, region, and deployment version. Detailed investigative fields belong in access-controlled logs with redaction and proper retention.

### 12.3. Comparing Baseline and Canary

Never compare raw counts of a 5% canary pod against 95% old pods. Normalize by QPS, route mix, signature version, body size, and sampling windows. Before/after comparisons must also check:

- Did low-frequency batch clients run inside the observation window?
- Does a specific region have clock skew or differing gateway configs?
- Do key/nonce caches show warm-up differences between old and new pods?
- Did an independent deploy hit edge/WAF/secret manager concurrently?
- Did load or request mix shift rather than a cryptographic bug occurring?

Without sufficient **positive probes** and **negative probes** on the new version, never mark the security gate PASS merely because 401 metrics stayed flat.

## 13. Java 17: A Synthetic Signed-Request Smoke Client

The snippet below illustrates a read-only probe. It **is not a universal standard HMAC protocol**; it applies only when the server matches the hypothetical contract in Section 5 using HMAC-SHA256, empty GET body, raw path/query, and specified headers. In production, substitute an independently verified signer SDK matching your live contract.

Environment variable `HMAC_PROBE_SECRET_B64` holds **solely the probe's dedicated test secret** injected from the secret manager. Never log environments, secrets, or MACs.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import java.util.UUID;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacPostDeployProbe {
    private static final String KEY_ID = "synthetic-probe-v2";
    private static final String PATH = "/public/health/signed-probe";
    private static final String QUERY = "check=postdeploy";

    private static String sign(byte[] secret, String canonical)
            throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return Base64.getEncoder().encodeToString(
                mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8)));
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Expected exactly one approved HTTPS origin");
        }
        URI origin = URI.create(args[0]);
        if (!"https".equalsIgnoreCase(origin.getScheme())
                || origin.getHost() == null
                || (origin.getRawPath() != null
                    && !origin.getRawPath().isEmpty()
                    && !"/".equals(origin.getRawPath()))
                || origin.getRawQuery() != null
                || origin.getRawFragment() != null
                || origin.getRawUserInfo() != null) {
            throw new IllegalArgumentException("Invalid probe origin");
        }

        String encodedSecret = System.getenv("HMAC_PROBE_SECRET_B64");
        if (encodedSecret == null || encodedSecret.isBlank()) {
            throw new IllegalStateException(
                    "Probe secret must be provided by secret manager");
        }
        byte[] secret = Base64.getDecoder().decode(encodedSecret);
        String timestamp = Instant.now().toString();
        String nonce = UUID.randomUUID().toString();
        byte[] emptyBody = new byte[0];
        String digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(emptyBody));

        String canonical = String.join("\n",
                "HMAC-V1",
                "GET",
                PATH,
                QUERY,
                KEY_ID,
                timestamp,
                nonce,
                digest);

        String signature = sign(secret, canonical);
        String originText = origin.toString();
        if (originText.endsWith("/")) {
            originText = originText.substring(0, originText.length() - 1);
        }
        URI uri = URI.create(originText + PATH + "?" + QUERY);
        HttpRequest request = HttpRequest.newBuilder(uri)
                .header("X-Key-Id", KEY_ID)
                .header("X-Timestamp", timestamp)
                .header("X-Nonce", nonce)
                .header("X-Signature", signature)
                .header("Cache-Control", "no-store")
                .GET()
                .build();

        // Never disable TLS certificate/hostname verification.
        HttpResponse<Void> response = HttpClient.newHttpClient()
                .send(request, HttpResponse.BodyHandlers.discarding());

        // Example synthetic API returns 204, no-cache and zero side effects.
        if (response.statusCode() != 204) {
            throw new IllegalStateException(
                    "HMAC probe failed; HTTP status="
                    + response.statusCode());
        }
        System.out.println("HMAC synthetic probe: PASS (HTTP 204)");
    }
}
~~~

**Do not run sample code directly against an API with a different contract.** If V2 uses HMAC-SHA512 or signs `Content-Type`/`Host`, this signature will fail and must be adapted to the **real contract**. The string `synthetic-probe-v2` is a test key name, **not an assertion that profile V2 is active**. Store key ID/profile bindings via trusted configuration rather than inferring algorithms from suffixes.

Production probes can use a dedicated binary/SDK released alongside contract vectors instead of ad-hoc scripts. Restrict probe execution sources, secret read permissions, call frequency, and destination routes; avoid exposing arbitrary signing tools for broad-scoped keys.

### 13.1. Ensure Failure Outputs Do Not Leak Secrets

When status is not 204, print only status and non-sensitive correlation codes. Never print:

~~~text
HMAC_PROBE_SECRET_B64
X-Signature
canonical requests with sensitive raw queries/bodies
nonces + full headers from production requests
~~~

CI/CD logs have varying retention and viewer permissions; "it's just a probe" does not make printed secrets safe. To debug signing errors, use golden vectors with dummy secrets in an isolated test harness.

## 14. Canary Gates: Pass/Fail Requires Explicit Criteria

Lock in a **go/no-go** table **before** rolling out; never relax thresholds mid-incident after spotting failures:

| Gate | PASS When | STOP When |
|---|---|---|
| Deployment identity | Exact artifact + security config + gateway version | Version drift or missing config |
| Positive HMAC probe | New code returns expected 2xx/204 via ingress | Valid contract requests rejected |
| Negative MAC/unsigned | Protected routes return 401, handlers skipped | Invalid/missing MAC returns 2xx |
| Replay protection | Replays blocked, nonces atomic | Two identical-nonce requests execute |
| Key/revoke policy | Revoked keys rejected within SLA | Stale keys stay active past limits |
| Authorization | Unauthorized principal gets 403 | Unauthorized request executes |
| Fail-closed | Verifier rejects when stores unavailable | Any fail-open/bypass occurs |
| Gateway canonical | Public method/path/query/headers/body match | Proxy diverges verifier and handler semantics |
| Errors/latency | Within baseline tolerances | Sustained 401/503/p99 breaches |
| Fleet consistency | All tested regions/replicas comply | Any pod/region enforces stale policy |

**Security invariants are hard stops.** Never advance a rollout if MAC checks bypass, replays succeed, routes skip authz, or revoked keys still authenticate. For latency/availability regressions alone, the IC/release owner may evaluate rollback or traffic shedding per runbook—**never trade security for 2xx rates**.

### 14.1. Observation Thresholds Are Illustrative Only

Example pre-agreed team criteria:

~~~text
- HMAC positive synthetic probes: 100% across checked regions
- Negative unsigned/MAC/replay/authz probes: 0 bypasses
- Authn p99: within approved SLO threshold
- Key/nonce store unavailable: zero fail-open behavior
- 401/503 rates: within baseline + defined allowance
- Each canary stage: enough volume and time to observe cache refreshes
~~~

Never apply one universal 401 threshold across APIs with differing client profiles. Bad client signing can raise 401s unrelated to a release, whereas a bypassed filter drops 401s. Combine **expected probes**, real traffic, audits, and config diffs.

## 15. Rollback and Forward-Fix Must Preserve Security State

Rolling back code is not rolling back every policy. **Key revocations, upgrades to stronger profiles, and nonce history** may have changed since before the deploy.

### 15.1. What Can Safely Roll Back

- Binaries/filters/handlers when the prior version **still satisfies** current security contracts.
- Gateway routes/configs if reverting restores contract-compliant public-target mapping.
- Feature flags that **do not weaken security controls** and have impact assessments.
- Cache tuning changes that leave revocation/secret management intact.

### 15.2. What Must Never Be Rolled Back Blindly

- Reactivating keys revoked for suspected compromise.
- Re-accepting HMAC profile V1 after clients moved to `v2-required`.
- Clearing claimed nonces, resetting replay protection, or shrinking TTLs to "ease retries."
- Dropping signed path/query/body/header checks to silence proxy 401s.
- Switching protected endpoints to `permitAll` or disabling authorization.

A binary rollback can be **unsafe** if the older build ignores new profiles, skips nonce checks, or misses revocation state. In those cases, **forward-fix**, isolate routes, shed load, or safely reject traffic per policy—never "roll back at all costs."

### 15.3. Re-Verify Even After Rollback

Re-run positive HMAC probes, negative unsigned/MAC, replay, revocation, authz, and gateway mapping across **every rolled-back region**. Inspect deploy manifests and live policy/secret state to avoid "split-brain" drift between old and new pods.

## 16. Handling Gate Failures

Triage reference table:

| Symptom | Initial Hypothesis | Differentiating Check | Safe Action |
|---|---|---|---|
| Positive HMAC 401 post-deploy | Canonical mismatch | Compare golden vector via gateway; public/raw URI | Freeze rollout; fix route/contract |
| 401 `expired/future` spikes | Clock skew/queuing | Replica clocks, NTP, gateway latency | Fix time sync/queues; never arbitrarily widen window |
| 401 `signature_invalid` spikes on one route | Proxy rewrite/header/body | Signed target and raw body hash | Compare contract; roll back proxy if safe |
| Replayed request returns 2xx twice | Nonce store race/bypass | Atomic claim, shared scope, handler spy | Stop rollout/isolate; investigate side effects |
| V2 key fails | Key/policy cache unsynced | Per-replica key state and profile allowlist | Sync policy; never try arbitrary secrets |
| Revoked key still accepted | Stale cache/revocation failure | Per-replica key status; invalidation events | Hard stop; safely disable route |
| 403 missing when unauthorized | Authz matcher skipped | Security chain ordering, route policy | Hard stop; fix policy |
| 503 on many requests | Key/nonce store unavailable | Dependency metrics, connections/timeouts | Fail closed, restore dependency |
| Abnormal 2xx jump post-deploy | Filter possibly bypassed | Negative unsigned/MAC probes | Hard stop if bypassed |
| p99 rises with normal authn metrics | Gateway/body/handler bottleneck | Trace critical path + QPS | Optimize after confirming security |

**Do not lump all 401s into "bad HMAC."** Timestamp errors, revoked keys, nonce replays, and gateway canonical mismatches follow distinct investigation paths. Public responses may use generic 401s to limit oracles, yet internal events must emit protected finite reason codes.

### 16.1. Controlled Evidence Collection

Preserve:

- Release/build/config identifiers and UTC rollout timestamps.
- Region/replica/route IDs, synthetic test vector IDs, and expected outcomes.
- Canary metrics over the exact window, baselines, and dashboard/query references.
- Audit events with reason enums; confirmation of signed fields and authz checks.
- Probe results (PASS/FAIL, status, latency) excluding secrets or full MACs.
- Freeze/rollback/forward-fix decisions, owner, and timestamps.
- Re-verification test outputs after mitigation.

Never put raw production requests, secrets, full signatures, tokens, nonces, or financial payloads into shared tickets. When analyzing canonical bytes, use dummy data in authorized environments, separate from external communications.

## 17. Example: Deploying a Gateway Mapping Change

**Hypothetical scenario:** a new release changes ingress mapping from `/public/v1/payments` to `/payments` and upgrades signer SDKs to a new profile. At 5% canary, several HMAC requests return 401.

### 17.1. Execution Steps

1. **Verify artifacts:** confirm image/config parity and that all canary pods share the same HMAC profile and route matchers.
2. **Positive probe via ingress:** sign `GET /public/health/signed-probe?check=postdeploy` with the synthetic key. Passing with 204 does not prove the payments route works; test payments vectors separately in staging.
3. **Negative probe:** missing signature must return 401; getting 2xx triggers an immediate rollout halt for filter bypass.
4. **Compare canonicals:** client signed the public path while the verifier read the internal path `/payments` instead of reconstructing the contract-specified public target.
5. **Check timestamp/key/nonce:** rule out 401s from clock skew, key activation/rotation, or nonce replay.
6. **Fix or roll back gateway:** only if public-target binding, key state, and security policies remain intact.
7. **Check authorization:** valid HMAC lacking `payments:write` still returns 403.
8. **Observe fleet:** 401s return to baseline, probes pass across old and new regions, zero unsigned requests accepted.
9. **Record timeline/notice:** if partners were impacted, communicate verified facts; never advise disabling HMAC.

### 17.2. Desired Operational Output

~~~text
Release ID: release-hmac-2026-11-28-b
Canary: 5% (hypothetical level)
Observed:
  signed positive probe: PASS
  unsigned negative probe: PASS
  payments path golden vector via gateway: FAIL
  nonce/replay negative probe: PASS
Decision:
  STOP rollout
  Correct trusted public path reconstruction
  Repeat authn/authz + gateway probes before expanding
~~~

Never mark a rollout PASS simply because 3 of 4 probes succeeded: **canonical route binding is mandatory**. If the server cannot verify the signed path accurately, dropping the path from canonicalization as a workaround is **unacceptable**.

## 18. Scope-Based Post-Deployment Test Matrix

| Check | CI/Unit | Staging | Safe Production | Notes |
|---|---|---|---|---|
| Golden vector crypto | Yes | Yes | Via synthetic read-only probe | Never expose real secrets |
| Positive signed request | Yes | Yes | Yes, read-only/no-op | Through real ingress |
| Missing/wrong MAC | Yes | Yes | Yes, synthetic key/low cadence | Avoid locking out real clients |
| Altered signed path/query/body | Yes | Yes | Selected safe cases | Avoid blasting malformed traffic |
| Timestamp boundaries | Fixed clock | Yes | Via safe telemetry | Never alter production clocks |
| Concurrent nonce replay | Yes (fake atomic) | Yes (Redis/multi-replica) | Approved programs only | Do not corrupt live store |
| Key rotation/revocation | Yes | Yes | Scoped test key, approved | Never revoke customer keys |
| Key/nonce store unavailable | Fake failure | Fault injection | Health/incident signals, approved chaos | Never shut down live Redis casually |
| Gateway rewrite/header spoofing | Adapter test | Real proxy | Approved spot-checks | Inspect raw path at right hop |
| Authn vs authz | Yes | Yes | Synthetic read/admin probes | 401 distinct from 403 |
| Tenant isolation | Yes | Yes | Dummy test tenants only | Zero access to real resources |
| p95/p99 and error rates | Benchmarks | Load tests | Passive canary observation | Require baseline and volume |
| Rollback security invariants | Migration tests | Staging rollback | Verify after real rollback | Never revive revoked keys |

**No single probe replaces all testing tiers.** CI proves logic, staging proves concurrency/fault injection, and production verifies live configurations and network topologies serving customers.

## 19. Post-Deployment On-Call Checklist

### 19.1. Before Rollout

- [ ] Lock traceable build/image, security config, gateway routes, and policy version.
- [ ] Prepare golden vectors for all accepted HMAC profiles/key versions.
- [ ] Configure synthetic key/tenant with least privilege and a read-only/no-op probe route enforcing real HMAC.
- [ ] Exclude real customer secrets from smoke scripts and CI/CD logs.
- [ ] Verify key store/nonce store, cluster topology, timestamp policy, and clock-sync health.
- [ ] Establish baselines for authn 401/403/503, p95/p99 latency, and route-level traffic.
- [ ] Assign freeze, rollback/forward-fix owners, and escalation channels.
- [ ] Define security hard stops and SLO gates upfront.

### 19.2. After Canary

- [ ] Signed probe passes **through public ingress** on the canary without gateway cache hits.
- [ ] Missing signature / wrong MAC / modified signed fields reject with zero handler execution.
- [ ] Fresh HMAC requests still enforce timestamps and nonces; multi-replica tests confirm replays fail.
- [ ] Revoked/expired keys and disallowed profiles fail per policy.
- [ ] Authenticated principal lacking permissions receives 403 with zero side effects.
- [ ] Signed public path/query/headers/body match the effective handler after proxy rewrites.
- [ ] Zero route aliases or `permitAll` fallbacks bypass into protected business handlers.
- [ ] Metrics/reasons contain no secrets or high-cardinality inputs; audits carry safe correlation.
- [ ] Canary vs baseline comparison accounts for traffic mix, cache warm-up, and clock differences.
- [ ] Critical regions/replicas are checked, not just one canary pod.
- [ ] Zero fail-open behavior when key/nonce/policy stores are unverifiable.

### 19.3. Expanding and Concluding Rollout

- [ ] Ramp traffic in stages with adequate bake times and volume.
- [ ] Re-run positive/negative probes across the expanded fleet, monitoring key batch clients.
- [ ] Any hard stop → freeze rollout, contain, and roll back only if security-safe.
- [ ] After rollback/forward-fix, re-run probes—never treat rollback completion alone as sufficient.
- [ ] Record release decision, owner, evidence, dashboards, and UTC timestamp.
- [ ] If customers/partners were impacted, send incident notices via approved channels.
- [ ] Archive results, update runbooks, and add regression tests for any discrepancies found.

## 20. Conclusion

**Post-deployment verification** for HMAC means confirming **every security boundary works in the live environment**, not just seeing `Ready` pods or HTTP 200. You must prove validly signed requests **are accepted**, while missing/bad MACs, replays, revoked keys, and unauthorized principals **are rejected before any side effects occur**.

A trustworthy pipeline runs **preflight → canary → signed synthetic smoke → negative security probes → fleet observation → go/no-go → post-rollback or expansion verification**. Every step must honor canonical requests, timestamps/nonces, key rotation/revocation, gateway trust, and authorization. **Security is a hard gate:** never trade HMAC verification, anti-replay, revoked-key rejection, or policy enforcement for prettier 2xx rates or p99 latency.
