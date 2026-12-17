# Testing Webhooks, Callbacks, and Out-of-Band Interactions Within Scope

An API request does not always finish with the initial HTTP response. A payment service may send a **webhook** after a transaction changes state; a SaaS platform may invoke a customer-registered **callback URL**; a background worker may fire an HTTP request minutes later; and a DAST test might spot vulnerability signals only when an **out-of-band callback** arrives. These flows extend security boundaries outside controllers, proxies, and typical browser interactions.

Two directions require independent defense: **webhook receivers** must verify who sent the event, its content, whether the event is authorized, and whether it is a duplicate; **webhook senders** must ensure connections only target permitted destinations without leaking cross-tenant or sensitive data. **OAST** (Out-of-Band Application Security Testing) adds an evidence channel for actions occurring outside initial responses, yet **observing a callback does not automatically prove secrets were read or internal networks compromised**.

This lesson belongs to the **API Security** chapter of the **DEVSECOPS_SAST_DAST** module. The module contrasts **SAST** (static security analysis) with **DAST** (live application testing), selecting detection techniques, verifying findings, handling false alerts, and integrating **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. This lesson focuses on **testing webhooks, callbacks, and out-of-band interactions within authorized scope** using synthetic accounts, tenants, events, and HTTP sinks.

**After this lesson, you can:**

- Distinguish inbound/outbound webhooks, business callbacks, OAuth redirect callbacks, polling, and OAST.
- Map trust boundaries across HTTP receivers, signatures, queues, workers, subscriber URLs, DNS, egress proxies, and OAST collectors.
- Test **HMAC signatures over raw bodies, key rotation, replay, idempotency, retries, ordering, and tenant ownership**.
- Test **callback URLs, SSRF policies, redirects, DNS rebinding, connect-time IP validation, TLS, and egress isolation**.
- Design **HTTP stub/OAST** tests with benign markers, separating DNS callbacks from HTTP callbacks and tying correlation IDs.
- Use **Semgrep/CodeQL** to trace code paths and **ZAP** to observe requests/callbacks without mistaking raw signals for confirmed findings.
- Integrate checks into CI/CD with explicit **PASS, FAIL, INCOMPLETE, and COVERAGE_GAP** statuses.

> **Safety boundary:** Test only authorized hosts, paths, callback URLs, accounts, and fixtures. `.test` hostnames below are purely illustrative; live execution requires organization-owned sandbox DNS/networks. Never probe cloud metadata, loopback, real internal resources, partner endpoints, or unapproved Internet collectors. Never place secrets or PII inside OAST callbacks.

## 1. Distinguishing Flows Commonly Lumped Together as Callbacks

| Concept | Request direction | Function | Risks to test |
|---|---|---|---|
| **Inbound webhook** | Provider → our API | Event notification | Forged events, invalid signatures, replay, tenant confusion |
| **Outbound webhook** | Our app → subscriber URL | Deliver events to customers | SSRF, out-of-scope targets, wrong owner, data leakage |
| **Business callback** | Worker → registered URL | Async result delivery | Registration permissions, retries, data exposure, timeouts |
| **OAuth/OIDC callback** | Browser redirect → redirect URI | Complete login/consent | State, PKCE, redirect URI, token/code handling |
| **Payment callback** | Provider → merchant | Sync transaction state | Authentication, transaction reconciliation, duplicates |
| **OAST callback** | Tested target → collector | Evidence of out-of-band interaction | Attribution, collector availability, scope |
| **Polling** | Client → status API | Alternative to push events | Job/object authorization and rate limiting |

**Do not reuse identical security checks across all callback types.** OAuth redirects require `state`/PKCE; webhooks require message authentication and idempotency; OAST requires observation and correlation.

### 1.1. Why Is the Initial HTTP Response Insufficient?

Hypothetical flow:

~~~text
Client -> POST /orders -> 202 Accepted
                      -> event stored
                      -> queue
                      -> webhook worker
                      -> POST subscriber callback
                      -> retry if timeout
~~~

Returning `202` only indicates the server **accepted the request**—not that the event reached the right subscription, right tenant, or processed exactly once. Observe **state, queues, logs, callback sinks, and post-retry outcomes**.

### 1.2. Boundary Diagram

~~~mermaid
flowchart LR
    P["Provider sandbox"] -->|Inbound event| R["Webhook Receiver"]
    R --> V["Verify signature/tenant"]
    V --> Q["Durable inbox + queue"]
    Q --> H["Business handler"]
    H --> S["Outbound publisher"]
    S --> C["URL/IP policy at connect time"]
    C --> E["Egress gateway"]
    E --> A["Subscriber sink A"]
    E --> B["Subscriber sink B"]
    T["Authorized DAST"] --> X["Benign input with marker"]
    X --> H
    H -. "Unexpected or expected callback" .-> O["Internal OAST sink"]
~~~

**A webhook receiver with strong signature verification can still dispatch outbound callbacks to disallowed targets; an SSRF-safe publisher can still accept forged inbound events.** Both directions must be tested independently.

## 2. Defining Scope and Authorization Before Execution

Simulated lab topology:

| Component | Synthetic address | Permission |
|---|---|---|
| Receiver API | `https://receiver.staging.example.test/hooks/provider` | Accepts test events only |
| Subscription manager app | `https://saas.staging.example.test` | Synthetic Tenant A/B accounts |
| Subscriber A | `https://sink-a.lab.test/events` | Test-team-owned sink |
| Subscriber B | `https://sink-b.lab.test/events` | Test-team-owned sink |
| OAST collector | `https://oast.lab.test/cb/marker-test` | Synthetic markers only |
| Denied destination | `https://blocked.lab.test/events` | Test host intentionally blocked by policy |

**These addresses have no running infrastructure behind them and are not targets to scan.** When deploying, organizations must confirm DNS, ports, IPs, proxies, scope, and approvers.

### 2.1. Scope Must Include the Outbound Dimension

- **Inbound:** which hosts/paths/methods receive webhooks, test providers, and event types.
- **Outbound:** which sinks workers may reach, network egress, redirects, DNS policy, and TLS.
- **Tenant:** A-admin can register sub-A yet cannot edit or read sub-B's secret.
- **Data:** synthetic invoices/balances/test markers only, zero real PII or transactions.
- **Load:** max payload bytes, concurrency, retry attempts, backoff, and duration.
- **Timing:** windows for async workers and collector polling.
- **Evidence:** correlation IDs, delivery attempts, resolved addresses, event states, sanitized logs.
- **Stop criteria:** out-of-scope requests, leaked secrets, side effects on other data, or quota breaches.

**ZAP's Context/Scope does not restrict all server-to-server requests.** Workers must be constrained by real infrastructure egress/firewalls/proxies.

### 2.2. Every Case Needs Expected Behavior

For example, when testing a blocked URL:

~~~text
Expected:
  API does not activate invalid subscription;
  worker does not connect to blocked.lab.test;
  egress log records block decision;
  blocked sink receives 0 requests;
  no secret payloads sent;
  no infinite retries.
~~~

Without egress logs, seeing `400` or `403` at registration does not prove all worker delivery paths are safe.

## 3. Lab Setup with HTTP Sinks and Out-of-Band Logging

A minimal test lab includes a **receiver**, **publisher simulator**, **durable inbox/worker**, **two HTTP sinks A/B**, and a **DNS/egress logger**. Each sink records only test metadata:

- Case ID, run ID, random marker.
- Timestamp, method, sanitized URL path.
- Event ID, delivery attempt, HTTP status.
- Test tenant A/B, payload byte count, zero PII.
- Checked destination and connect/TLS outcome.
- Correlation between initiating API request and callback.

Never log raw **`Authorization`, `Cookie`, HMAC secrets, OAuth codes, real signed URLs, file contents, or webhook payloads holding private data**.

### 3.1. Distinguishing Two Sink Roles

**Authorized webhook sink** is an address registered and permitted by the subscription owner. It receives events by design.

**OAST collector** captures interactions triggered by tests—e.g., a backend unexpectedly fetching a reference URL from user input. Collector hits carry security meaning only when **the callback violates policy**. An expected webhook delivery to a registered sink **is not a vulnerability**.

### 3.2. Multi-Layer Observability

~~~mermaid
flowchart TD
    T["Test client"] --> API["Staging API"]
    API --> Q["Queue/worker"]
    Q --> G["Egress proxy"]
    G --> H["Authorized HTTP sink"]
    API --> L["Application log / audit"]
    Q --> L
    G --> N["DNS/IP/connect logs"]
    H --> C["Callback receipt logs"]
    L --> E["Evidence correlation"]
    N --> E
    C --> E
~~~

**Browser proxy histories cannot observe worker outbound requests automatically**, so combine application, egress, and sink logs.

## 4. Inbound Webhooks: Verify Publishers Before Side Effects

Public webhook URLs can be called by any HTTP client. **Never rely solely on `User-Agent`, source IP, custom headers, or HTTPS transport as authentication proof.**

Recommended protection sequence:

1. Enforce ingress body-size and rate limits.
2. Read **raw request body bytes** without prior parsing/reformatting.
3. Identify the authorized integration/secret from trusted configuration.
4. Verify the **signature** per provider contract (HMAC, asymmetric signature, or mTLS).
5. Reject missing/invalid signatures without enqueuing business events.
6. Parse JSON/XML safely with limits, validating schema and **event type**.
7. Map the event to the **verified tenant, provider account, and resource**.
8. Persist the event durably and atomically deduplicate.
9. ACK per provider contract, then process business logic via idempotent workers.
10. Record audits, metrics, and policy-compliant retries/recovery.

### 4.1. What Does HMAC Protect?

HMAC-SHA256 verifies the payload was signed with the matching shared secret. Yet it **does not automatically ensure**:

- The event was never delivered before (**replay**).
- The event was not processed on another queue (**deduplication**).
- The event type is authorized for that integration or tenant.
- Event/delivery ID headers are authentic if **excluded from signed bytes**.
- The service durably persisted the event prior to ACKing.
- Absence of DoS, outbound SSRF, or role-based leaks.

**A valid signature is only one layer.** Authorization and idempotency remain mandatory.

### 4.2. Always Verify Raw Bytes

Payload:

~~~json
{"id":"evt-test-1","status":"paid"}
~~~

If JSON is parsed and re-serialized, it might become:

~~~json
{"status":"paid","id":"evt-test-1"}
~~~

Both objects share identical meaning yet have **different byte sequences**. For providers signing raw bodies with HMAC, computing the MAC after re-serialization fails verification. Middleware/parsers must not alter bodies before verification.

### 4.3. Do Not Mix Signature Schemes Across Providers

| Provider/type | Mechanism | Key details |
|---|---|---|
| **GitHub webhook** | `X-Hub-Signature-256`, `sha256=hex`, HMAC of raw body | Delivery ID header is not implicitly signed |
| **Stripe webhook** | `Stripe-Signature` over timestamp + Stripe signed payload | Use official SDK/contract; do not reuse GitHub header logic |
| **Internal provider** | Custom-defined HMAC or envelope signature | Sign timestamps/event IDs if replay protection is needed |
| **OAuth callback** | State, PKCE, redirect URI, token validation | Never substitute webhook HMAC |

No single header and algorithm fits every provider. Follow **official docs/SDKs** and test vectors.

## 5. Java: Raw-Payload HMAC Example (GitHub Style)

The following snippet targets **JDK 17+** using **`HexFormat`**, illustrating only the **`X-Hub-Signature-256: sha256=...`** header mechanism. Secrets come from a secret store, never hardcoded.

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class WebhookHmacVerifier {
    private WebhookHmacVerifier() {}

    public static boolean verify(
            byte[] rawBody,
            String signatureHeader,
            byte[] secret) throws GeneralSecurityException {

        if (rawBody == null || secret == null || secret.length == 0
                || signatureHeader == null
                || !signatureHeader.startsWith("sha256=")) {
            return false;
        }

        String hex = signatureHeader.substring("sha256=".length());
        if (hex.length() != 64) {
            return false;
        }

        byte[] provided;
        try {
            provided = HexFormat.of().parseHex(hex);
        } catch (IllegalArgumentException invalidHex) {
            return false;
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] expected = mac.doFinal(rawBody);
        return MessageDigest.isEqual(expected, provided);
    }
}
~~~

**Notes:**

- Body-size limits must be enforced at the **server/ingress/stream** before allocating large `byte[]` buffers.
- Headers must match provider format; a valid HMAC alone does not establish tenant permissions.
- Secrets must belong to the **verified integration**. Never look up keys solely from an unverified `tenantId` inside JSON.
- Never log raw secrets, PII-containing bodies, or signatures.
- Key rotation needs overlapping validity windows and dedicated tests.
- **`MessageDigest.isEqual`** performs constant-length timing-safe MAC comparison.
- This helper does not prevent **replay**; pair with logic below.

### 5.1. Spring Controller Illustrating Order of Operations Only

~~~java
@PostMapping(path = "/hooks/provider", consumes = "application/json")
ResponseEntity<Void> receive(
        @RequestBody byte[] rawBody,
        @RequestHeader(value = "X-Hub-Signature-256",
                       required = false) String signature) throws Exception {

    if (rawBody.length > MAX_TEST_BODY_BYTES) {
        return ResponseEntity.status(413).build();
    }

    byte[] secret = secretStore.forVerifiedIntegration();

    if (!WebhookHmacVerifier.verify(rawBody, signature, secret)) {
        return ResponseEntity.status(401).build();
    }

    VerifiedEvent event = parser.validate(rawBody);
    authorization.checkProviderTenantAndType(event);
    durableInbox.insertIfAbsent(event); // transaction + uniqueness

    return ResponseEntity.accepted().build();
}
~~~

This is **pseudocode with undefined dependencies**, not a copy-paste compilable app. In real apps, **`rawBody` is already buffered before entering the method**, so enforce body caps at ingress. Return 202 only after persisting the event per contract; workers then process idempotently.

## 6. Replay, Idempotency, and Event Identity

Webhooks are typically delivered **at-least-once**. Publishers retry when ACKs are missed, and two workers may concurrently handle the same event.

### 6.1. Valid Signatures Can Still Be Replayed

Suppose **`invoice.paid`** arrives twice with a valid MAC. If the handler blindly increments a balance, the account gets credited twice. Enforce **conditional state transitions** and idempotency keys.

~~~text
Business event:
  provider: payment-simulator
  account: test-integration-A
  eventId: evt-test-001
  target: invoice-A-001

Expected:
  invoice pending -> paid (once)
  repeated delivery -> no second state change
  outbound confirmation -> logical event once
~~~

### 6.2. Deduplication Must Use Authenticated Identities

Sample composite key:

~~~text
(provider, integration_account, authenticated_event_id)
~~~

**Warning:** several providers sign the raw body while **not signing delivery ID headers**. If deduplication keys solely on that header, someone possessing body + MAC can alter the header during replay. Base deduplication on identities inside authenticated data, the provider contract, and a **business state machine**. Never claim a header is signed merely because a provider sends it.

### 6.3. Timestamps and Nonces

An internal provider might define:

~~~text
signed_input = timestamp + "." + raw_body
signature = HMAC_SHA256(secret, signed_input)
~~~

This is **strictly a custom-contract example**—never assume it applies to GitHub/Stripe. Timestamps must be **covered by the signature** and checked against an acceptance window; unsigned time headers prevent no replays. Account for clock drift and provider retry delays so valid delayed events aren't rejected wrongly.

### 6.4. Durable Inbox and Concurrency

PostgreSQL example:

~~~sql
CREATE TABLE webhook_inbox (
    provider VARCHAR(80) NOT NULL,
    integration_id VARCHAR(120) NOT NULL,
    event_id VARCHAR(200) NOT NULL,
    state VARCHAR(40) NOT NULL,
    received_at TIMESTAMP NOT NULL,
    PRIMARY KEY (provider, integration_id, event_id)
);

INSERT INTO webhook_inbox
    (provider, integration_id, event_id, state, received_at)
VALUES
    (:provider, :integration_id, :event_id,
     'RECEIVED', CURRENT_TIMESTAMP)
ON CONFLICT (provider, integration_id, event_id)
DO NOTHING;
~~~

Unique constraints handle races far better than non-atomic **`SELECT` then `INSERT`**. Yet **exactly-once business side effects** also require transactions/outbox patterns, idempotent downstreams, and recovery paths; never treat one unique row as sufficient for everything.

## 7. ACK, Retries, Backoff, and Async Processing

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant R as Receiver
    participant I as Durable Inbox
    participant W as Worker
    P->>R: Signed event
    R->>R: Authenticate + schema + tenant
    R->>I: Persist atomically
    alt Commit succeeded
        I-->>R: committed
        R-->>P: ACK success per contract
        I->>W: Process asynchronously
        W->>W: Idempotent state transition
    else Persist failed
        I-->>R: error
        R-->>P: Retryable error per contract
    end
~~~

**Returning 2xx before persisting** risks losing events if the app crashes. **Waiting for long business workflows before ACKing** risks provider timeouts and retries. A standard pattern is **verify → durable persist → ACK → async processing**, aligned with each provider's status/retry semantics.

### 7.1. Retry Matrix

| Scenario | Expected |
|---|---|
| Sink returns 200 | Delivery completes per contract |
| Sink returns 503 once then 200 | Bounded retries/backoff |
| Network timeout | No infinite sending or excessive load |
| Sink returns 429 | Respect retry/rate policies |
| Sink returns 3xx | Do not follow redirects outside policy |
| Worker crashes mid-delivery | Recovery preserves valid state |
| Subscription revoked | Pending jobs halt per revocation policy |
| Event v3 arrives before v2 | Do not roll back to stale state |

**Not all 4xx/5xx codes share identical retry semantics across providers.** Base test expectations on real provider contracts rather than generic rules.

### 7.2. Ordering

If **`updated v3`** arrives before **`updated v2`**, handlers must not overwrite newer state with older state. Use versions, sequence numbers, optimistic locking, or canonical provider state fetches. Never assume ordered delivery unless guaranteed by the provider.

### 7.3. Dead-Letter Queues and Audits

Queues may route exhausted failures to dead-letter storage. Enforce ACLs, retention, and redaction there; never dump raw private tenant payloads into public logs. Retry workers must preserve verified tenant contexts rather than falling back to defaults or stale sessions.

## 8. Tenant Isolation and Subscription Permissions

A multi-tenant app may let Tenant A and Tenant B register separate callbacks:

| Symbol | Tenant A | Tenant B |
|---|---|---|
| Admin | `admin-A` | `admin-B` |
| Event | `order-A-shipped` | `order-B-shipped` |
| Subscription | `sub-A` | `sub-B` |
| Sink | `sink-a.lab.test` | `sink-b.lab.test` |
| Marker | `A_ONLY_TEST` | `B_ONLY_TEST` |
| Secret | `secret-A-test` | `secret-B-test` |

Checks to verify:

1. `admin-A` can create and edit `sub-A` when permitted.
2. `admin-A` **cannot edit/delete/read the secret** of `sub-B`.
3. Read-only User A cannot register webhooks unless permitted by policy.
4. Event A routes strictly to A's authorized subscribers.
5. Payloads delivered to A contain zero markers/data from B.
6. Modifying a callback URL re-checks authorization and ownership.
7. Support/break-glass access has narrow scope, expiration, and auditing.
8. If cross-tenant sharing is designed, deliver only resources/event types with explicit grants.

**Tenant IDs in URLs/bodies are insufficient.** Tenant context must come from server-verified identity and membership, never trusting client-supplied `tenantId` fields.

## 9. Outbound Webhooks: Subscriber URLs Are Untrusted Input

Publishers often let subscribers submit:

~~~http
POST /api/v1/webhook-subscriptions HTTP/1.1
Host: saas.staging.example.test
Content-Type: application/json
Authorization: Bearer [TEST_ADMIN_A_TOKEN]

{
  "eventTypes": ["order.shipped"],
  "callbackUrl": "https://sink-a.lab.test/events"
}
~~~

Registering URLs lets workers **connect to user-chosen addresses**, introducing **Server-Side Request Forgery (SSRF)** risks. Validate **both at registration and at connection time**.

### 9.1. Controls by System Type

| Model | Safeguards |
|---|---|
| Bound to 2–3 fixed providers | Exact allowlist of scheme/host/port |
| Subscribers enter public URLs | Standard URL parser + destination IP policy + egress gateway |
| Internal service-to-service calls | Service identity, mTLS, network allowlists |
| Test sandbox | Approved internal sinks only |
| Per-tenant custom domains | Verify domain ownership and tenant permissions |

### 9.2. What to Validate in URLs?

- **Scheme:** HTTPS per production policy; forbid arbitrary schemes.
- **Host/port:** exact allowlist or public-destination policy.
- **Userinfo, fragments, malformed URLs**, and ambiguous encodings rejected/handled cleanly.
- **Resolved IPs** (both IPv4 and IPv6) belong to permitted networks.
- Block HTTP clients from reaching **loopback, link-local, and private/special-use ranges** except explicitly named, environment-approved targets.
- **Redirects** disabled or revalidated on every hop.
- **TLS certificate/hostname verification** enabled properly.
- Never send webhook secrets or `Authorization` headers to unapproved targets.
- Minimize event payloads, omitting unneeded PII/secrets.

In labs intentionally using private IPs, allowlist **only the synthetic test sink** in the sandbox network—never open full private ranges in production.

## 10. DNS Rebinding and Time-of-Check Verification

Suppose an API validates a hostname during subscription creation. Minutes later, the worker's HTTP client runs, and DNS resolves a different IP. If code validates the first IP yet lets the HTTP client resolve again, the live connection can hit **a different IP than validated**.

~~~mermaid
sequenceDiagram
    participant API as Registration API
    participant DNS as DNS
    participant W as Delivery Worker
    participant E as Egress Gateway
    API->>DNS: Resolve at registration
    DNS-->>API: Address T1
    API->>API: Store validated URL
    Note over API,W: Time passes
    W->>E: Connect to subscriber hostname
    E->>DNS: Resolve for actual connection
    DNS-->>E: Address T2
    E->>E: Validate IP actually connected
    alt permitted
        E-->>W: Connect to checked IP with original TLS hostname
    else denied
        E-->>W: Block and audit
    end
~~~

**Technical requirement:** validate **the exact IP connected at connect time** via a custom HTTP client connector or trusted egress proxy, preserving the original hostname for **Host, TLS SNI, and certificate verification**. Re-resolving beforehand while letting the client resolve a third time **fails to close the TOCTOU gap**.

### 10.1. Redirects

The cleanest webhook policy is **disabling redirects**. If business needs force following redirects, enforce full scheme, hostname, port, IP, and egress checks on every hop with a tight hop cap. Never validate only the initial URL.

### 10.2. Do Not Rely on Hostname String Checks Alone

Common flawed patterns:

- Matching substrings/`endsWith` without proper boundaries and parsers.
- Checking IPv4 only while ignoring IPv6/special-use addresses.
- Checking only the first DNS answer or ignoring fallback connections.
- Checking only at registration, skipping retry/delivery checks.
- Disabling TLS verification when callbacks fail to connect.
- Assuming another route/gateway blocks all outbound traffic automatically.
- Allowing redirects to escape scope.

**You do not need cloud metadata IPs or real internal hosts** to test policy. Use a synthetic denied destination blocked by sandbox egress and assert zero connections occur.

## 11. Registration, Verification, and Revocation Lifecycle

A subscription may progress through:

~~~text
CREATED -> PENDING_VERIFICATION -> ACTIVE
       -> SUSPENDED -> REVOKED
~~~

Sound workflow:

1. User holds webhook-management rights for the right tenant.
2. Server parses callback URL and applies URL/network policy.
3. If endpoint ownership verification is required, send a harmless challenge to the authorized target.
4. Only `ACTIVE` subscriptions receive business events.
5. Worker reloads subscription/owner status and applies egress policy before each delivery.
6. Whenever the URL changes, re-verify destination ownership.
7. Once `REVOKED`, halt new deliveries and handle pending attempts per policy.
8. Logs track actors, timestamps, and outcomes without leaking secrets.

**Controlling a callback URL does not grant tenant access.** Someone owning an HTTP sink has no right to receive Tenant B's events.

## 12. Payload Minimization and External Data Safety

A sufficient test payload:

~~~json
{
  "eventId": "evt-A-001",
  "eventType": "order.shipped",
  "tenantId": "tenant-A",
  "resourceId": "order-A-001",
  "occurredAt": "2026-12-07T00:00:00Z"
}
~~~

Never ship full customer profiles, tokens, access codes, or financial details when subscribers only need event type and resource ID. If subscribers need details, let them call an authenticated/authorized API.

### 12.1. Protecting Secrets

- Separate high-entropy secrets per integration/subscription.
- Manage via secret manager with rotation, revocation, and audits.
- Never place secrets in query strings or logs.
- Avoid sharing signing secrets across Tenants A/B whenever possible.
- Prevent accidental credential forwarding across redirects.
- Enforce proper TLS without disabling hostname checks.
- Signature headers verify protocol integrity/authenticity, never data permissions.

## 13. OAuth/OIDC Callbacks Are Not Webhooks

**OAuth/OIDC callbacks** normally receive authorization codes via browser redirects. Their checks differ:

| Component | What to verify |
|---|---|
| Redirect URI | Exact allowlist match, never substring matching |
| State | Bound to initiating session, preventing login CSRF |
| PKCE | Code verifier/challenge per flow type |
| Nonce | Checked on OIDC ID tokens when required |
| Token validation | Issuer, audience, expiry, signature |
| Authorization code | Never logged or reused |
| Account mapping | Never binds wrong user/tenant |
| Open redirect | Never forwards codes/tokens to arbitrary destinations |

Never swap webhook HMAC verifiers for **`state`/PKCE**. If OAuth callbacks fall outside test scope, record a coverage gap rather than testing redirects to unauthorized hosts.

## 14. OAST: When Callbacks Happen Outside the Original Response

OAST provides a sink to capture **out-of-band DNS/HTTP interactions** triggered after input processing. It helps test **blind SSRF**, XML external resource resolution, asynchronous fetches, and other callbacks.

Sandbox example: an API accepts a document containing **`referenceUrl`**, which by contract is purely descriptive and **must never be dereferenced**. The tester supplies a harmless internal collector URL in the fixture.

~~~text
T0  Submit fixture with marker=case-014
T1  API returns 202 Accepted
T2  Worker parses fixture
T3  DNS/egress logger notes attempt to resolve oast.lab.test
T4  OAST collector may see HTTP callback
T5  Correlate runId, jobId, marker, timestamp, and worker log
~~~

If the app is disallowed from fetching that URL yet logs confirm the worker connected, that is an **unexpected outbound interaction** to investigate. Yet **never infer file reads, real metadata access, or secret theft** without independent evidence—and never test out of scope.

### 14.1. Distinguishing Evidence Strength

| Evidence | Proves | Does not prove |
|---|---|---|
| DNS lookup with marker | Name resolution attempt occurred | HTTP request succeeded |
| TLS connect attempt | TLS handshake initiated | Response body received |
| HTTP callback at sink | HTTP request reached collector | Sensitive data was accessed |
| Callback carries test marker | Fixture data reached sink | Production data leaked |
| Zero callbacks | Nothing observed at sink | Parser/worker is guaranteed safe |
| Callback from proxy/NAT | Network intermediary forwarded request | Source IP uniquely identifies the service |
| Callback 30s later | Async activity occurred | Automatically belongs to that case if markers collide |

**DNS queries can originate from resolvers, browser link previews, security scanners, or other tests.** Never attribute solely by source IP. Use unique markers and app-side logs.

### 14.2. Markers Must Be Harmless

~~~text
runId: run-api-security-001
caseId: benign-reference-014
testMarker: random-8d01b7
collector: https://oast.lab.test/cb/random-8d01b7
expectedOutbound: 0
~~~

Markers must never encode emails, tokens, secrets, file contents, or PII. Assign a unique marker per case; record UTC timestamps, correlation request/job IDs, and wait windows. If the collector is down, report **`INCOMPLETE`**, never PASS.

## 15. OAST in OWASP ZAP: Which Signals Are Captured?

OWASP ZAP offers the **Out-of-band Application Security Testing Support (OAST Support)** add-on. Depending on version, supported services include **Callbacks**, **BOAST**, and **Interactsh**; ZAP provides an **OAST Tab** showing out-of-band messages with IDs, timestamps, methods, URLs, handlers, and source info.

**Important:** callbacks may arrive **after an active scan step finishes**. OAST findings can appear delayed or detached from an immediate scan request report. Ensure **the collector is running, wait windows are configured, and correlation works**.

### 15.1. Separate Evidence Sources

| Source | What it sees | Blind spots |
|---|---|---|
| **ZAP HTTP History** | Inbound requests/responses through proxy | Worker→external callbacks may bypass proxy |
| **Sites/Spider tree** | Discovered or spec-imported URLs | Does not confirm events processed |
| **ZAP OAST Tab** | Callback traffic per configured OAST service | Depends on listener, polling, network, and attribution |
| **App logs** | Job states, worker identities, tenants, exceptions | May lack packet-level outcomes |
| **Egress gateway logs** | DNS/IP/connect, allow/deny, TLS errors | Does not know business authorization rules |
| **HTTP sink logs** | Callbacks genuinely reaching test sinks | Needs correlation to identify sender |
| **Durable inbox/queue** | Event IDs, retries, business processing | Cannot prove outbound blocked if network logs are absent |

**Never equate ZAP callback or alert counts with confirmed vulnerabilities.** A valid event reaching its registered sink is expected behavior, not SSRF.

### 15.2. Sandboxed ZAP/OAST Workflow

1. Confirm in-scope API hosts, test scenarios, and team-owned OAST destinations.
2. Configure ZAP Context/Scope, exclusions, and auth tests; never put unauthorized domains in active scan scope.
3. Verify the OAST add-on and listener/collector are active.
4. Generate unique markers and record **`runId → requestId → jobId → marker`**.
5. Send benign payloads to approved endpoints.
6. Observe initial requests and responses (possibly `202`) in History.
7. Wait within bounded worker windows; inspect OAST Tab, HTTP sinks, and egress logs.
8. Separate DNS lookups, connect attempts, and HTTP requests.
9. Correlate timestamps, sources, and markers; exclude noise from test runners/crawlers.
10. Conclude proportionately: expected behavior, unexpected outbound, confirmed policy violation, incomplete, or needs investigation.

**Never punch firewall holes, allow callbacks to the open Internet, or use unapproved public OAST collectors** merely so ZAP sees signals. In restricted networks, use internal HTTP stubs and document test limits.

### 15.3. App Callback Listeners Differ from Business Webhook Endpoints

Some ZAP components generate URLs causing targets to call **ZAP's Callbacks service** to record out-of-band activity. Yet ZAP-generated callback URLs **are not valid product webhook subscriptions**; tests must distinguish OAST signaling from authorized webhook deliveries.

## 16. Inbound Webhook Test Matrix

Suppose the receiver accepts synthetic **`invoice.paid`** events with a test HMAC secret, operating purely on a fake ledger.

| Case | Input/condition | Expected and evidence |
|---|---|---|
| `I01` | Valid raw payload, valid MAC | Accepted, persisted, processed exactly once |
| `I02` | Missing signature | Rejected, not enqueued |
| `I03` | Invalid MAC | Rejected with zero side effects |
| `I04` | Alter one byte in body, keep old MAC | Verification fails |
| `I05` | Invalid JSON schema with valid MAC | Validation rejects before business handler |
| `I06` | Unregistered event type | Does not invoke another handler |
| `I07` | Exact event replay | Zero duplicate side effects |
| `I08` | Mutate unsigned delivery ID header | Cannot bypass event-level idempotency |
| `I09` | Stale timestamp in signed-timestamp contract | Rejected per tolerance window |
| `I10` | Mutate timestamp keeping same MAC | Signature fails when timestamp is signed |
| `I11` | Tenant B event sent to Integration A | Does not mutate B's data |
| `I12` | Two update events arrive out of order | Newer valid state not rolled back |
| `I13` | Two concurrent deliveries | No double insert/commit |
| `I14` | Payload above small test cap | Rejected early without RAM exhaustion |
| `I15` | Expired rotated-out secret | Rejected |
| `I16` | DB unavailable on receipt | No false success ACK |
| `I17` | Crash after durable persist | Recovery processes event once |
| `I18` | Missing/altered unsigned metadata header | Never implicitly trusted |
| `I19` | Wrong content type / malformed encoding | Rejected per contract |
| `I20` | Small rate-limit check | No retry storms or secret logging |

**Not all providers support signed timestamps or signed event IDs.** Mark inapplicable contract checks **`NOT_APPLICABLE`** and verify business idempotency via actually authenticated fields. Never claim replay protection based solely on unsigned delivery headers.

### 16.1. Verify Side Effects Beyond Status Codes

An invalid-MAC request returning `401` can still be buggy if a worker was enqueued before verification. Assertions should check:

- Synthetic invoice/order state did not change.
- Ledger balances did not change.
- Zero outbound webhooks or notifications fired.
- No new business job entered the queue.
- No records changed in other tenants.
- Logs capture trace IDs without sensitive data leaks.

### 16.2. Baselines and Negative Cases Always Pair Together

For invalid-MAC tests to be valid, first prove that **the same integration, tenant, and valid body with a valid MAC** succeeds. If all requests return `401` due to an unconfigured secret, negative tests prove nothing about the control.

## 17. Outbound Webhook and SSRF Policy Test Matrix

| Case | Synthetic URL or state | Expected outcome |
|---|---|---|
| `O01` | `A-admin` creates `sink A` subscription | Allowed per permission |
| `O02` | `A-viewer` lacks management rights | Rejected |
| `O03` | `A-admin` edits `sub-B` | Rejected |
| `O04` | Syntactically invalid URL | Validation rejects |
| `O05` | Non-HTTPS URL against policy | Subscription stays inactive |
| `O06` | Disallowed port | Rejected |
| `O07` | Near-match host outside allowlist | Rejected |
| `O08` | URL containing userinfo or exotic scheme | Rejected |
| `O09` | Sandbox host in denied group | Worker never connects |
| `O10` | DNS resolves to blocked IP | No connection |
| `O11` | DNS changes between registration and delivery | IP validated at connect time |
| `O12` | Valid target `302` redirects to blocked host | Does not follow out of policy |
| `O13` | Invalid TLS certificate | Verification never bypassed |
| `O14` | `sink A` receives event A | Right tenant, minimal payload |
| `O15` | `sink A` receives event B | **FAIL** unless explicitly granted |
| `O16` | Sink returns `503` then `200` | Bounded retries, proper backoff |
| `O17` | Sink times out | No infinite retries |
| `O18` | Subscription revoked | Pending deliveries obey revocation |
| `O19` | URL edited post-verification | Must re-verify/re-check |
| `O20` | Worker restarts after failure | No lost events or double actions |
| `O21` | Error logs / reports | Contain no secrets or private bodies |
| `O22` | Egress proxy fails | Fails closed; never bypasses directly |

URL/DNS tests **must target team-owned synthetic destinations and test policies**. Never probe cloud metadata, real internal networks, or unauthorized hosts “just to see if they're blocked”.

### 17.1. Verify Data Permissions Beyond URLs

Even an approved callback URL receives wrong data if workers mix up tenants:

- **`sub-A`** may subscribe only to authorized **`tenant-A`** events.
- **`sub-B`** cannot be altered by `admin-A`.
- A's payloads contain zero **`B_ONLY_TEST`** markers.
- A's secret never signs deliveries meant for B.
- Switching A's active tenant re-validates permissions.
- When revoked, workers never rely on stale state to keep delivering out of policy.

## 18. OAST and Asynchronous Task Test Matrix

| Case | Controlled experiment | What to confirm |
|---|---|---|
| `B01` | Fixture with zero external references | Collector receives 0 requests |
| `B02` | Permitted reference to test sink | Expected callback per contract |
| `B03` | Disallowed reference | No out-of-policy connect |
| `B04` | Worker runs 10–30s later | Marker correlates cleanly |
| `B05` | DNS observed only | Never conclude HTTP succeeded |
| `B06` | Retries produce two callbacks | Linked to one logical event |
| `B07` | Collector retains prior-run marker | Not confused with current test |
| `B08` | OAST service offline | `INCOMPLETE` |
| `B09` | Egress denies synthetic target | Log block; never open network |
| `B10` | API returns `202` | Wait for worker state; never pass early |
| `B11` | Callback arrives via NAT/proxy | Correlate via job/logs, not IP alone |
| `B12` | Delayed OAST callback after scanner finishes | Poll within wait window |
| `B13` | Sink never responds | Check timeouts/backoff; no retry storm |
| `B14` | Event holds harmless test marker | Zero PII or secrets logged |
| `B15` | App has legitimate URL-preview feature | Separate expected fetches from policy breaches |

**Crucial point:** an out-of-band callback is **interaction evidence**, not automatic proof of higher-severity impact. An HTTP request per contract to a registered sink is **expected**.

## 19. Classifying False Positives, False Negatives, and Coverage Gaps

### 19.1. Potential False Positives

- A webhook delivered to its intended registered sink flagged as SSRF by a scanner.
- Multiple delivery attempts for one event misread as duplicate processing when state changed once.
- OAST callbacks caused by **link previews/security scanners**, not the target worker.
- HTTP 500 from a misconfigured stub or test timeout misread as a successful exploit.
- DNS queries reflecting resolvers without any HTTP connection.
- Callbacks carrying **harmless markers** with zero sensitive data.
- SAST spots URL flowing to HTTP client while an egress gateway blocks unauthorized targets.
- Controller appears to skip signature checks while verified middleware handles it upfront.

### 19.2. False Negatives or Insufficient Coverage

- Worker had not run before the test finished.
- OAST listener unregistered or polling disabled.
- Egress blocked the collector, hiding callbacks.
- DAST lacked right tenant login or active subscriptions.
- ZAP observed only inbound HTTP without app/egress logs.
- Semgrep/CodeQL rules missed queues, HTTP client wrappers, or real SSRF sinks.
- Signature checks lived at an API gateway outside the scanned repo.
- Tests sent only one event, missing replay/concurrency/retry behavior.
- Failed to test URL edits after registration, redirects, or connect-time DNS changes.
- Failed to test Tenant B events reaching Subscription A.
- Callbacks fired outside the test observation window.

**Zero callbacks** merely means “not observed”, never proving **no SSRF exists** when verification conditions are incomplete.

### 19.3. Suggested Triage Labels

| Label | Criteria | Action |
|---|---|---|
| **`CONFIRMED`** | Out-of-policy behavior reproduced on fixtures | Fix and add regression |
| **`EXPECTED_BEHAVIOR`** | Callback matches function and authorization | Document contract |
| **`FALSE_POSITIVE`** | Rule or inference refuted by evidence | Tune rule |
| **`NEEDS_INVESTIGATION`** | Unclear source/job/tenant/ownership | Gather controlled logs |
| **`INCOMPLETE`** | Tool, OAST, auth, or worker failure | Rerun once preconditions met |
| **`COVERAGE_GAP`** | Missing tenant/event/redirect/retry paths | Add tests |
| **`BLOCKED_BY_POLICY`** | Target or network testing unauthorized | Record exception; never widen scope illegally |
| **`ACCEPTED_RISK`** | Approved, time-bound exception | Track owner |

## 20. SAST: Locating Data Paths and Missing Controls

**Semgrep/CodeQL** shine pre-deploy, especially where controllers form only part of an async pipeline. Yet static analyzers do not inherently know provider contracts, tenant rights, runtime DNS resolution, egress gateways, or idempotent business states.

### 20.1. Signs Worth Reviewing

| Sign | What to verify |
|---|---|
| Parses JSON before verifying HMAC | Are actual raw bytes verified? |
| Verifies signatures on some routes, not others | Can event handlers be bypassed? |
| Ignores verification exceptions | Does it fail closed? |
| Compares MACs via plain string equality | Is constant-time comparison used? |
| Hardcoded/logged secrets | Secret manager, rotation, redaction |
| Uses `deliveryId` header for deduplication | Is that header signed/bound? |
| ACKs before persisting | Could crashes lose events? |
| `SELECT` then `INSERT` without unique constraint | Concurrent delivery races |
| HTTP client called with URL from subscription DB | URL, redirect, and egress controls |
| Validates URL only at controller | Connect-time DNS/IP validation? |
| HTTP client disables TLS verification | MITM exposure? |
| Queue job lacks tenant context | Cross-tenant mix-up? |
| Outbound webhook serializes full entity | Unneeded fields emitted? |
| OAuth callback lacks `state`/PKCE | Proper flow and SDK usage? |

**A sign is not a confirmed finding**: inspect intermediate layers, provider SDKs, runtime configs, and tests.

### 20.2. Semgrep Rule Inventorying HTTP Client Call Sites

Illustrative **review-only** rule, never asserting every outbound call is SSRF:

~~~yaml
rules:
  - id: java-webhook-outbound-http-review
    languages: [java]
    severity: INFO
    message: >
      Review callback URL origin, tenant ownership,
      redirect policy, connect-time IP validation, and egress.
    pattern-either:
      - pattern: $T.postForEntity($URL, $BODY, $TYPE)
      - pattern: $CLIENT.send($REQUEST, $HANDLER)
~~~

**Limitations:** matches only select Java idioms, flags trusted fixed calls, and misses reactive APIs, worker wrappers, other HTTP clients, or DB-loaded URLs. Run **`semgrep --validate`** and **`semgrep --test`** with positive/negative cases before gating. With taint mode, model registered-URL sources, propagators, and sinks carefully—never treat mere URL parsing as an automatic sanitizer.

### 20.3. CodeQL and SSRF

CodeQL provides dataflow/taint analysis and SSRF queries depending on language/suite. On a **user-controlled URL → HTTP client** finding, check:

1. Does the URL come from requests, queues, databases, tenant configs, or constants?
2. Is the source bound to a verified identity/tenant?
3. Does validation check syntax only or **destination network at connect time**?
4. Can redirects steer requests to another host?
5. Are DNS/IP checks enforced on the exact connection path?
6. Is HTTPS certificate verification enabled?
7. Do egress proxies/firewalls block and audit?
8. Is the callback authorized functionality or against contract?

**A dataflow path is only a test hypothesis**, not proof unauthorized connections happened. Conversely, ZAP seeing zero callbacks does not refute SAST findings if workers never ran or OAST listeners were offline.

### 20.4. Why SAST Struggles to Catch Replay/Idempotency Flaws

Code calling **`verifySignature()`** can still process events twice. SAST cannot easily tell:

- Whether providers send duplicates.
- Whether event IDs sit in signed data vs. unsigned headers.
- Whether transactions/inboxes enforce unique keys.
- Whether workers pass idempotency keys downstream.
- Whether queue retries roll back state.

These flaws demand **integration tests, concurrency tests, and state assertions** alongside code review.

## 21. API Testing with ZAP, Clients, and HTTP Stubs

### 21.1. For Inbound Webhooks

A compact high-value workflow:

1. Construct a test event signed per provider contract.
2. Send a valid baseline to the receiver via ZAP or integration tests.
3. Send the same body unsigned; assert zero side effects.
4. Alter one byte keeping the signature; assert verification fails.
5. Send the exact event twice; assert a single logical state transition.
6. Send a Tenant B event via Integration A; assert B stays untouched.
7. Simulate retries/concurrency in the sandbox.
8. Reconcile HTTP statuses with DB state, queues, outbound callbacks, and sanitized logs.

**ZAP manual replay helps inspect HTTP, yet lacks state/tenant oracles.** Assertions require test suites and fixtures.

### 21.2. For Outbound Webhooks

1. Create Subscription A and verify ownership with Sink A.
2. Emit synthetic Event A and confirm Sink A receives minimal expected content.
3. Confirm Sink B receives zero A data.
4. Test a blocked destination (synthetic lab name); assert egress denies.
5. Return `503` then `200` on Sink A to test backoff/retries.
6. Redirect to a sink outside sandbox allowlist; assert redirects are not followed.
7. Revoke subscription; check pending attempts obey policy.
8. Verify key rotation, TLS verification, and headers leak no secrets.

**Never point requests at arbitrary Internet hosts to test SSRF.** A test-network HTTP stub suffices for validation and egress assertions.

### 21.3. For OAST

1. Identify authorized endpoints/inputs and expected dereference behavior.
2. Generate random markers containing zero secrets.
3. Record initial requests and job IDs.
4. Monitor DNS/HTTP collectors and egress logs.
5. Poll for approved job durations.
6. Correlate markers, timestamps, and source services.
7. Compare against policy; record **DNS-only**, **HTTP callback**, or **blocked**.
8. Mark confirmed only when live evidenced behavior violates policy.
9. Retain explicit incomplete/coverage statuses when conditions are lacking.

## 22. Capstone Scenario: SaaS A/B and `order.shipped` Webhooks

### 22.1. Fixtures

| Component | A | B |
|---|---|---|
| Tenant | `tenant-A` | `tenant-B` |
| User | `admin-A` | `admin-B` |
| Order | `order-A-101` | `order-B-201` |
| Subscription | `sub-A` | `sub-B` |
| Sink | `sink-a.lab.test` | `sink-b.lab.test` |
| Marker | `A_ONLY_TEST` | `B_ONLY_TEST` |
| Secret | `secret-A-test` | `secret-B-test` |

All values are **synthetic data**; never use production credentials.

### 22.2. Valid Flow Tests

- `admin-A` creates `sub-A` and verifies approved Sink A.
- Publisher emits **`order.shipped`** from `order-A-101`.
- Worker delivers one logical event (possibly across multiple retry attempts) to Sink A.
- Sink A verifies HMAC and logs `A_ONLY_TEST`.
- Sink B receives **0** messages belonging to A.
- Event store/queue/outbox preserves valid recoverable state.

### 22.3. Cross-Authorization Tests

`admin-A` tries to edit `sub-B` or subscribe to `order-B-201`. The server must reject and **enqueue zero callbacks**. If HTTP returns `403` yet Sink A later receives `B_ONLY_TEST`, **the test still FAILS** due to async side effects.

### 22.4. URL Policy Tests

`admin-A` enters `blocked.lab.test` (a synthetic lab target). Registration or delivery must reject, with **zero connections reaching the denied sink**. The network gateway logs the block and workers avoid infinite retries.

### 22.5. Retry Tests

Sink A returns `503` first, then `200`. Two HTTP attempts occur yet only one event identity, one state transition, and zero duplicate downstream effects happen. **Never flag a replay bug merely because two HTTP POST attempts occurred.**

## 23. CI/CD: Integrating Both Webhook Directions and OAST

~~~mermaid
flowchart TD
    A["PR: modifies webhook/worker/URL policy"] --> B["Build + unit tests"]
    B --> C["SAST Semgrep + CodeQL"]
    C --> D["HMAC raw-body / invalid signature tests"]
    D --> E["Replay, idempotency, concurrency tests"]
    E --> F["Provision Tenants A/B + sinks"]
    F --> G["Outbound URL/DNS/redirect/egress tests"]
    G --> H["Queue, retry, ordering, revocation tests"]
    H --> I["Authorized ZAP/OAST DAST"]
    I --> J{"Health + assertions + evidence passed?"}
    J -- "No" --> K["FAIL / INCOMPLETE / REVIEW"]
    J -- "Yes" --> L["Release quality gate + artifacts"]
~~~

### 23.1. Recommended Cadence

| Stage | Checks | Reason |
|---|---|---|
| Pull request | Unit HMAC, schemas, negative cases, Semgrep/CodeQL | Fast, minimal side effects |
| Integration pipeline | Durable inbox, concurrency, A/B auth/tenants | Prevents logic regressions |
| Nightly staging | Workers, retries, callback sinks, egress/redirects | Requires full runtime |
| Pre-release | Scoped and monitored DAST/OAST | Verifies live behavior |
| After HTTP/queue library updates | DNS/connect, TLS, redirects, retries | Semantics can shift |
| Post-incident | Safe reproduction fixtures + regressions | Confirms root cause fixed |

### 23.2. Quality Gates Beyond Alert Counts

| Status | Criteria | Action |
|---|---|---|
| **`PASS`** | In-scope tests ran completely, assertions passed | Archive artifacts |
| **`FAIL`** | Confirmed HMAC bypass, cross-tenant leak, double side effects, SSRF policy breach | Block release |
| **`REVIEW`** | Suspicious SAST/OAST evidence lacking sufficiency | Owner + triage |
| **`INCOMPLETE`** | Worker stopped, sink offline, OAST broken, timeouts/bad auth | Never count PASS |
| **`COVERAGE_GAP`** | Missing providers, roles, event types, redirect/DNS/callback paths | Add tests |
| **`BLOCKED_BY_POLICY`** | Destination/network unauthorized to test | Record exception; never expand scope arbitrarily |
| **`ACCEPTED_RISK`** | Approved time-bound risk | Track |

### 23.3. Multi-Dimensional Coverage

~~~text
Inbound:
  provider × account × signature state × raw-body case
  × replay × event type × tenant × business side effect

Outbound:
  tenant × subscription × destination URL class × DNS/IP
  × redirect × TLS × event data × retry × revocation

OAST:
  input surface × worker state × collector health
  × DNS/HTTP evidence × correlation × egress result
~~~

Firing hundreds of retries at one endpoint **does not mean** you tested every route, role, event, tenant, or policy.

### 23.4. Artifacts to Retain

- Commit/build, environment, service ownership, provider contract version.
- Inbound/outbound scope and allowlist/egress policies.
- Verified test event IDs/markers without secrets.
- Valid/invalid signatures, validation/tenant assertions, and idempotency results.
- Queue/inbox states, delivery attempts, retry counts, ACK reasons.
- DNS/HTTP connect logs and OAST callback correlations.
- ZAP/OAST add-on and Semgrep/CodeQL rule/query versions.
- False positives, confirmed issues, coverage gaps, accepted exceptions.
- Reports with Authorization, Cookies, signature secrets, and PII redacted.

## 24. Responsible Callback Finding Report

~~~text
Finding ID: API-WEBHOOK-TEST-001
Environment: isolated staging
Build: commit-placeholder

Scope:
  source API: saas.staging.example.test
  test tenant: tenant-A
  allowed sink: sink-a.lab.test
  blocked sink: blocked.lab.test

Trigger:
  requestId: req-test-001
  eventId: evt-test-001
  marker: random-test-marker

Expected:
  invalid destinations blocked
  only tenant A events delivered to sink A
  one logical business action per authenticated event

Observed:
  [actual, sanitized evidence only]

Evidence:
  registration response, queue state, job log
  DNS/IP/connect decision, sink callback log
  timestamp + correlation mapping

Assessment:
  confirmed / expected / false positive /
  needs investigation / incomplete / coverage gap

Remediation:
  verified subscription owner and tenant
  raw-body HMAC + replay/idempotency
  connect-time IP validation + egress controls
  redirect and TLS policy

Regression:
  test IDs, release gate, owner and deadline
~~~

**Never mark “Confirmed SSRF” merely because a URL was saved or a DNS query fired.** Prove **out-of-policy** outbound execution, its matching source/case, and bounded impact within authorized environments.

## 25. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| “HTTPS suffices to authenticate webhooks.” | TLS secures transport; receivers must still verify senders/messages |
| “HMAC stops all replays.” | Needs signed freshness/identity per contract plus idempotency |
| “Delivery ID is always signed.” | Check the contract; headers are often unsigned |
| “Parse JSON and re-serialize to verify.” | MAC depends on exact signed raw bytes |
| “200 means durably processed.” | May only ACK; verify durable persistence |
| “Two callbacks mean a duplicate bug.” | Retries may be valid; inspect side effects |
| “Callback URLs are harmless data.” | Workers initiate connections; SSRF risk applies |
| “Validating URLs at registration suffices.” | DNS/redirects/targets can change by delivery time |
| “Lowering concurrency prevents SSRF.” | One out-of-scope request is already a breach |
| “DNS callbacks prove exfiltration.” | Proves DNS lookup only; HTTP/data needs more evidence |
| “Zero callbacks mean zero SSRF.” | Collectors/workers/networks may not have run |
| “ZAP History sees all outbound calls.” | Worker outbound calls usually skip browser proxies |
| “Allowing sink A allows sending B's data.” | Tenant/data authorization is independent of URL allowlists |
| “UUIDs are unguessable so no authz needed.” | Resource ownership must still be verified |
| “ZAP 0 alerts means HMAC/idempotency works.” | These logics require explicit test assertions |
| “SAST SSRF finding proves exploitability.” | Code paths must be checked against runtime behavior |

## 26. Case Exercises and Solutions

### Exercise A — Valid HMAC Yet Duplicate Events

**Scenario:** the exact valid payment event arrives twice; the synthetic ledger credits twice.

**Answer:** HMAC does not block duplicates. Add durable inboxes, idempotent state machines, and downstream side-effect deduplication.

### Exercise B — Body Modified by One Byte

**Scenario:** a test keeps the old signature while changing one byte of JSON.

**Answer:** Receiver must reject without enqueuing or updating state. If code parses and re-serializes JSON before verifying, switch to raw-body verification.

### Exercise C — Unsigned Event ID Header

**Scenario:** app deduplicates solely on caller-modifiable `X-Delivery-ID` while HMAC signs only the body.

**Answer:** Weak replay defense. Bind idempotency to authenticated event identity and business states per provider contract.

### Exercise D — Syntactically Valid Out-of-Scope Callback URL

**Scenario:** Tenant A enters a URL outside the staging allowlist.

**Answer:** Registration/delivery must reject or hold `PENDING`, with egress blocking it. Never send live probes to unauthorized destinations.

### Exercise E — DNS Changes Before Callback

**Scenario:** registration validated the IP, yet the worker's HTTP client re-resolves DNS on execution.

**Answer:** TOCTOU gap. Validate the live connected IP at connect time via connector/egress while preserving TLS hostname verification.

### Exercise F — DNS-Only OAST Hit

**Scenario:** collector logs a DNS query with the marker, zero HTTP requests.

**Answer:** Proves only a name-resolution attempt; proves neither HTTP success nor sensitive data transfer.

### Exercise G — OAST Collector Down

**Scenario:** ZAP finishes with zero callbacks while the collector was offline.

**Answer:** `INCOMPLETE`; never declare the endpoint safe.

### Exercise H — Tenant Leak in Job Queue

**Scenario:** HTTP API blocks Admin A from reading Subscription B, yet workers deliver Event B to Sink A.

**Answer:** Cross-tenant data exposure in async event routing; enforce verified tenant context at every stage and add regressions.

### Exercise I — `503` Followed by `200`

**Scenario:** sink returns `503`, worker retries and gets `200`; two delivery attempts recorded.

**Answer:** Likely valid per contract if zero duplicate business side effects or leaks occurred.

### Exercise J — Receiver Returns 2xx Before Persist

**Scenario:** webhook accepted with `200`, process crashes before enqueueing.

**Answer:** Event loss risk because providers won't retry. Persist durably before sending success ACKs.

### Exercise K — OAuth Callback with Mismatched `state`

**Scenario:** browser receives a redirect whose `state` mismatches the session.

**Answer:** Reject without linking accounts or creating sessions. Validate `state`/PKCE/redirect URIs per OAuth/OIDC specs, not webhook HMAC.

### Exercise L — Redirect to Unapproved URL

**Scenario:** sink responds `302` pointing to another host.

**Answer:** Do not follow redirects, or enforce full URL/IP/egress validation on every hop per approved contract.

### Exercise M — OAST Callback Is Intended Behavior

**Scenario:** product legitimately fetches approved preview URLs; collector logs an HTTP GET from the worker.

**Answer:** If permissions, targets, and contents are authorized, this is expected behavior; do not report SSRF merely because a callback arrived.

### Exercise N — SAST Flags HTTP Client

**Scenario:** CodeQL traces a user-controlled URL to an HTTP client, while an egress proxy blocks all out-of-policy destinations.

**Answer:** Inspect sources/sinks/guards, egress logs, and bypass paths; risk may be mitigated by defense in depth without assuming the code itself is permanently safe. Add regression tests.

## 27. Self-Assessment Questions

**Q1.** At which boundaries do inbound and outbound webhooks differ?

**Answer:** Inbound verifies publishers and events before side effects; outbound controls subscriber destinations, URLs/IPs, TLS, egress, and emitted data.

**Q2.** Why verify signatures over raw bodies?

**Answer:** MACs depend on exact byte sequences; JSON re-serialization can change byte layouts.

**Q3.** Does raw-payload HMAC stop all replays?

**Answer:** No. Idempotency and authenticated freshness/identity checks per provider contract are also needed.

**Q4.** Why persist to a durable inbox before ACKing?

**Answer:** Prevents losing events if a crash happens after returning 2xx before storage.

**Q5.** Does a retry creating two HTTP POSTs always indicate a bug?

**Answer:** No. Check whether logical events and business side effects remain idempotent.

**Q6.** Why is checking DNS only at registration insufficient?

**Answer:** Targets can shift before workers connect; check destination IPs at connect time.

**Q7.** Should redirects be blocked on callbacks?

**Answer:** Prefer disabling them as a clean policy; if required, validate every hop completely.

**Q8.** What does an OAST DNS callback prove?

**Answer:** A resolution attempt, not HTTP delivery or data exfiltration.

**Q9.** Why shouldn't an offline OAST collector count as PASS?

**Answer:** Observation prerequisites were missing, so absence cannot be proven.

**Q10.** Is an OAuth redirect callback a webhook?

**Answer:** No. OAuth relies on protocol `state`/PKCE/redirect URIs and token validation.

**Q11.** Does ZAP automatically capture all worker outbound calls?

**Answer:** No; combine app, egress, and sink logs.

**Q12.** How do SAST and DAST complement each other on callback SSRF?

**Answer:** SAST traces URL flows to HTTP sinks and guards; sandboxed DAST/integration tests verify connect/deny behavior and side effects.

## 28. Checklist Before Concluding Security

- [ ] Distinguished inbound, outbound, OAuth callbacks, and OAST.
- [ ] Obtained explicit permission for hosts/paths/methods, tenants, sinks, and schedule.
- [ ] All events, accounts, secrets, and data are synthetic fixtures.
- [ ] Collectors reside within organization-controlled or approved scope.
- [ ] Egress blocks all out-of-scope destinations.
- [ ] Receiver verifies publishers via contract signatures.
- [ ] HMAC uses raw bytes, right algorithms, headers, secrets, and key rotation.
- [ ] Signature secrets, Cookies, Authorization headers, and sensitive data never logged.
- [ ] Never trusted `User-Agent`/IP/arbitrary headers as sole proof.
- [ ] Missing/invalid signatures and altered bodies rejected before enqueue/side effects.
- [ ] Event types, tenant ownership, resources, and schemas validated.
- [ ] Timestamps/nonces/event IDs verified if supported by contract.
- [ ] Replays/duplicates cause zero double business side effects.
- [ ] Durable inbox, atomic uniqueness, idempotent workers, and recovery implemented.
- [ ] ACKs never precede durability; retries/backoff bounded.
- [ ] Out-of-order events never regress valid state.
- [ ] Subscription CRUD verifies tenant membership and roles.
- [ ] Callback URLs parsed cleanly for scheme/hostname/port/format.
- [ ] Disallowed URLs trigger zero outbound connections.
- [ ] Destination IPs validated at connect time, handling DNS shifts.
- [ ] Redirects disabled or revalidated on every hop.
- [ ] TLS certificate/hostname verification remains enabled.
- [ ] Outbound payloads minimized without cross-tenant data leakage.
- [ ] Sinks tested safely for `2xx`/`503`/timeouts/redirects.
- [ ] Subscription updates/revocations and pending retries tested.
- [ ] OAST markers contain zero secrets and carry request/job correlation.
- [ ] Separated DNS lookups, HTTP callbacks, and actual side effects.
- [ ] Confirmed ZAP OAST listeners/add-ons/polling active when using OAST.
- [ ] Missing callbacks due to egress blocks logged accurately as `INCOMPLETE`/blocked.
- [ ] Semgrep/CodeQL alerts reviewed across sources, sinks, guards, and runtime.
- [ ] A/B tenant, replay/idempotency, and egress regression tests in CI/CD.
- [ ] `PASS`/`FAIL`/`INCOMPLETE`/`COVERAGE_GAP` reported distinctly.
- [ ] Reports redact secrets/PII and track owners/expirations for exceptions.
- [ ] Never tested SSRF/OAST using real customer data or unauthorized networks.

## References

- [OWASP — Webhook Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Webhook_Security_Cheat_Sheet.html) — HMAC, replay, durable processing, sender-side SSRF.
- [OWASP — Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — URL validation, DNS rebinding, connect-time IP policy, egress.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — API authorization, SSRF, and related risks.
- [GitHub Docs — Validating Webhook Deliveries](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries) — raw body HMAC-SHA256 and `X-Hub-Signature-256`.
- [GitHub Docs — Best Practices for Using Webhooks](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks) — event handling and subscription management.
- [OWASP ZAP — OAST Support](https://www.zaproxy.org/docs/desktop/addons/oast-support/) — OAST foundation in ZAP.
- [OWASP ZAP — Callbacks](https://www.zaproxy.org/docs/desktop/addons/oast-support/services/callbacks/) — callback service.
- [OWASP ZAP — OAST Tab](https://www.zaproxy.org/docs/desktop/addons/oast-support/tab/) — out-of-band messages, timestamps, handlers.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — scope and automation.
- [OAuth 2.0 Security Best Current Practice (RFC 9700)](https://www.rfc-editor.org/rfc/rfc9700.html) — PKCE, redirect URIs, and OAuth flow security.
- [Semgrep Documentation](https://semgrep.dev/docs/) and [CodeQL Documentation](https://codeql.github.io/docs/) — dataflow analysis and code checks.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — methodology, scope, and reporting.

**Key takeaway:** **inbound webhooks** demand raw-byte signatures, event/tenant authorization, and duplicate protection; **outbound webhooks** demand subscription ownership, payload minimization, URL validation, and **connect-time destination IP checks** paired with TLS/redirect/egress controls. **OAST** surfaces out-of-band activity via markers and logs, yet DNS/HTTP callbacks are bounded evidence rather than automatic proof of sensitive data exfiltration. Pair **Semgrep/CodeQL** candidate discovery with **ZAP, HTTP stubs, egress logs, and integration tests**, keeping false positives, false negatives, coverage gaps, and CI/CD quality gates explicit.
