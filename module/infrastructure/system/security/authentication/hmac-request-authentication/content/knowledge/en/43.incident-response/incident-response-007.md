# Blocking a client in HMAC Request Authentication incident response

## 1. Objectives and context

In an HTTP request authentication system using **HMAC (Hash-based Message Authentication Code)**, each client uses a shared secret to sign a canonical request according to an agreed contract. The canonical request may include the HTTP method, URI, selected headers, timestamp, nonce, and a body digest. The server verifies the signature to confirm the request was signed with the corresponding secret and that the signed components were not modified. Timestamps and nonces bound replay; authorization policies must still execute separately after the authentication step.

When a secret leaks or a client exhibits dangerous behavior, operations needs the ability to **block a client** to prevent new requests from impacting the system. This is an incident response action with an explicit scope, duration, and recovery mechanism—not simply adding an IP address to a blocklist.

After this lesson, learners will be able to:

- Distinguish client blocking, HMAC key revocation, rate limiting, and rejecting a business operation.
- Identify reliable signals for blocking while avoiding false blocks caused by spoofed client IDs or canonicalization bugs.
- Design enforcement points for block policies across gateways, Spring Security, and authentication services.
- Execute the workflow of detection, isolation, effectiveness verification, credential re-issuance, and unblocking.
- Test behavior across multiple instances, proxies/gateways, and during key rotation windows.

**Running scenario:** An integrating client hypothetically named **partner-demo** signs requests with HMAC-SHA256. The system detects numerous validly signed requests calling a sensitive API beyond normal usage patterns. Responders must verify the signal source, contain impact, investigate potential secret exposure, and decide whether to block by client, by key, or by endpoint.

## 2. "Blocking a client" can mean several things

One client may hold multiple active keys for key rotation; multiple clients may egress through the same NAT/proxy; one client may be permitted to call multiple different APIs. Therefore, the **blocking target** must be represented explicitly.

| Measure | Affected target | Suitable scenario | Limitations to remember |
| --- | --- | --- | --- |
| **Revoke HMAC key** | A single `keyId` or secret version | Key leaked or requires emergency retirement | If the client has another valid key, the client can still send requests |
| **Block client ID** | All credentials belonging to an authenticated client identity | Client hijacked, out of control, or must be temporarily suspended | Impacts all integration flows for that client |
| **Block route/permission** | A specific API group or action | Only one function is abused; need to minimize blast radius | Does not substitute for revoking an exposed key |
| **Rate limit / quota** | Authenticated client, IP, network, or route | Unusual load surge, suspected bot or DoS | Only throttles; does not reliably stop malicious requests |
| **WAF/network block** | IP/CIDR/ASN or network-layer signature | Flood from verified network source | IPs can be shared, dynamic, or spoofed in headers |

For example, if **partner-demo**'s secret leaked, blocking the old integration server's IP is insufficient: an attacker can sign requests from a different IP. You must **revoke the exposed key**; depending on certainty and impact, block the client as well until ownership is verified and credentials are reissued. Conversely, if only one endpoint is called too fast with valid signatures, rate limiting or restricting permissions on that endpoint may be a more proportional temporary measure.

Define independent statuses:

- **Credential**: active, rotating, revoked. A revoked key must never be re-accepted merely because the client is unblocked.
- **Client**: active, temporarily blocked, suspended. Client policy can override all keys of that client.
- **Access policy**: permissions for routes, methods, or actions. This is **authorization**, not HMAC verification outcome.

## 3. When to block and what evidence is strong enough?

A high signature error rate alone does not prove a client's secret leaked. Errors can stem from clock skew, reverse proxy URL rewrites, inconsistent query normalization, differing body handling, or unsynchronized key rotation.

| Signal | How to verify | Possible initial action |
| --- | --- | --- |
| Evidence secret/key leaked, or malicious requests with **valid HMAC** | Correlate authenticated key ID, traces, business activity, and owner confirmation | Emergency key revocation; block client if full credential scope is uncontained |
| Many requests reusing the same timestamp/nonce and signature | Check nonce store, gateway retries, and valid retransmission possibilities | Reject replays, throttle attack source, investigate; escalate if compromise signals appear |
| Many invalid HMACs self-declaring a client ID in headers | Treat key ID/client ID as **unauthenticated**, check trusted source address and canonical errors | Network-layer rate limit; **do not automatically lock the declared client ID's owner** |
| Valid request calling APIs beyond granted permissions | Inspect principal permissions, config changes, and `403` logs | Reject at authorization; assess whether client suspension is warranted |
| Mass signature mismatches after gateway change | Compare canonical inputs at both ends, host/path/query, encoding, body digest, clock skew | Roll back or fix proxy config; avoid misattributing as a client incident |

**Anti-false-block principle:** `clientId`, `keyId`, `X-Forwarded-For`, or any header initially carried by a request can be forged. An attacker can send thousands of invalid signatures bearing a competitor's `clientId` to deliberately get the competitor locked out. Automatic blocking decisions on an identity must rely on authenticated evidence or a controlled investigation process.

Even when HMAC is valid, that only proves the sender **was able to use the secret**. It does not prove the legitimate owner intentionally sent the request; the secret may have been stolen. Combine business data, behavior, permission history, and owner confirmation as needed.

## 4. Block policy enforcement flow

The system should separate malicious traffic blocking, HMAC authentication, client policy, and authorization layers. Reference flow:

~~~mermaid
flowchart TD
    A[HTTP request arrives at gateway] --> B{Flood or network<br/>rate-limit violation?}
    B -- Yes --> C[429 or drop at gateway]
    B -- No --> D[Read untrusted keyId and metadata]
    D --> E{Key already revoked?}
    E -- Yes --> F[401 with generic message]
    E -- No --> G[Verify canonical request,<br/>HMAC, timestamp, and nonce]
    G -- Fail --> H[401; record internal reason]
    G -- Pass --> I{Policy currently blocking<br/>client or key?}
    I -- Yes --> J[403; record incident audit]
    I -- No --> K[Authorize by route and action]
    K --> L{Permitted?}
    L -- No --> M[403 per authorization]
    L -- Yes --> N[Execute business logic]
~~~

Implementation notes:

1. **Revoked-key lookup** may happen early by `keyId` to drop requests and save resources. However, `keyId` before authentication is only a lookup hint; return a generic error message and do not use it as proof attributing the client.
2. **HMAC verification** must follow the canonicalization contract, compare MACs in time independent of mismatch byte position, enforce bounded timestamp checks, and atomically reserve nonces against replay. Nonces bind to key/client identity and persist at least long enough for the timestamp acceptance window plus allowed clock skew.
3. **Client blocking** should be checked against the authenticated principal, or an equally trusted internal credential mapping. Execute before business processing and before any side effects occur.
4. **Authorization** continues for unblocked requests. Valid HMAC and absence from blocklists do not mean permission to perform an action.
5. **Reference HTTP statuses**: `401 Unauthorized` for invalid signatures/credentials or revoked keys; `403 Forbidden` for an authenticated client that is blocked or lacks permissions; `429 Too Many Requests` for rate limits. Some WAFs may drop requests without returning an HTTP response.

If a client's key was revoked, requests may be rejected with `401` before reaching the client-block check. Therefore tests should not assume every request from a suspended client returns the exact same code. External responses should reveal minimal detail, while internal logs must distinguish `INVALID_SIGNATURE`, `REPLAY`, `KEY_REVOKED`, `CLIENT_BLOCKED`, and `AUTHORIZATION_DENIED`.

### Blocking points with a gateway and multiple services

In an architecture with centralized gateway authentication, the gateway can enforce block policies and forward verified client identity downstream. Backends may trust this metadata only if the gateway → backend channel is protected (e.g., mTLS or internal auth) and the gateway **strips client-supplied identity headers from outside** before attaching its own metadata. If individual services verify HMAC themselves, every service must receive consistent block policies.

Never treat `X-Forwarded-For` from public requests as trusted identity; use proxy forwarding data only from proxies explicitly configured as trusted. Specifically test path transformations, percent-encoding, queries, and bodies along the path, since they affect canonical requests and must not disable blocking.

## 5. Runbook: from detection to isolation

### Step 1 — Record incident and impact scope

Create an incident ID, determine start time, involved clients/keys/routes, on-call responders, and alert source. Preserve minimum evidence: request ID, timestamp, key ID, client ID **if authenticated**, route, auth result, nonce state, HTTP code, gateway-confirmed network source, request counts, and business impact.

Never put shared secrets, secret-bearing `Authorization` headers, private credential copies, or full sensitive bodies into tickets/logs. Signatures can become sensitive when paired with signed requests and timestamps, so store them only when strictly needed for investigation, under access controls and proper retention.

### Step 2 — Verify subject and classify incident

Correlate key IDs against the credential store, HMAC verifier results, allowed key versions, owner alerts, and recent gateway/SDK changes. Separate scenarios:

- **Confirmed compromise**: evidence of leaked key or valid requests exhibiting hijacked behavior.
- **Suspected abuse**: anomalous behavior whose source is not yet verified.
- **Integration failure**: signing, canonicalization, clock skew, or communication configuration errors.

Evidence confidence determines action scope. A clearly leaked key requires immediate revocation; high volumes of bad signatures may warrant only traffic throttling during investigation.

### Step 3 — Choose block scope and duration

For an exposed key, set state to **revoked** immediately in the authentication store, invalidate all copies of that key, then decide whether to suspend the entire client to stop other keys from being used. For single-function abuse, consider blocking the route or restricting permissions with the smallest feasible blast radius.

Every block policy should include at minimum: target type and identifier, internal reason, incident ID, deciding actor/task, start time, expiry or review schedule, policy version, and current state. Never create permanent blocks lacking owners or review mechanisms.

**Illustrative data** example for a temporary block decision:

~~~yaml
incidentId: INC-EXAMPLE-001
scope: CLIENT
subjectId: partner-demo
reasonCode: SUSPECTED_CREDENTIAL_ABUSE
state: ACTIVE
createdAt: "2026-11-28T04:00:00Z"
expiresAt: "2026-11-28T05:00:00Z"
decidedBy: security-oncall
policyVersion: 107
~~~

This is a block-policy management data model, **not lesson YAML metadata**. When a key is exposed, saving a `CLIENT` policy does not automatically replace the `KEY_REVOKED` action in the credential store.

### Step 4 — Issue block command and verify propagation

Issue commands via authenticated, authorized admin channels with immutable or tamper-evident auditing; avoid mutating individual nodes without a shared source of truth. Across multiple instances/regions:

- Write policies to a versioned/revisioned centralized data source.
- Emit cache invalidation/state sync events, or poll with bounded TTLs and defined update latency targets.
- Verify data at the gateway and **every** verifier/service able to accept that key or client.
- Account for open connections, queued requests, and asynchronous jobs; blocking new HTTP requests does not automatically cancel previously accepted tasks.
- For emergency blocks, consider pausing write paths or high-risk business actions during synchronization.

Distinguish **when a policy is saved** from **when it actually takes effect on every processing path**. A node caching old policy can accept requests even when the console shows the client blocked. Designs must specify sync latency bounds and behavior when the policy store is unavailable. For high-risk operations, unverifiable state should result in denial or privilege reduction per policy—while avoiding accidentally turning a cache issue into a system-wide denial of service.

### Step 5 — Verify blocking measures and continue investigation

From a controlled test environment, send a fresh validly signed request using the blocked key/client, observe rejection before business execution, and confirm an audit event is emitted. Verify other clients continue working, unrelated routes obey policy, and all deployment regions updated.

Continue investigating the secret leak source, data access scope, executed actions, and potential need for rollback or data remediation. Successful blocking only isolates new access paths; it does not automatically reverse executed transactions.

### Step 6 — Reissue credentials and conditionally unblock

Verify the client owner via an independent channel. Generate a new secret with a CSPRNG, distribute via an approved secret channel, and update `keyId`. Never reuse a secret confirmed exposed, even after unblocking. If key rotation uses an overlap period, **the compromised key must be removed immediately**, with no normal grace period granted.

Unblock only after risk sources are resolved, the new key is tested, the owner confirms readiness, and the decision is recorded. Recover incrementally: allow a limited test flow, monitor responses/business activity, then restore full scope. TTL-expired blocks should also emit audit events; never implicitly assume old credentials can be reused.

## 6. Implementation example in Java and Spring Security

The snippet below illustrates a **filter checking client blocks after HMAC authentication succeeds**, before authorization and controllers. It assumes the application has `HmacPrincipal` containing `clientId()`, `keyId()` from the verifier, and `ClientBlockRegistry` querying active policies. These are example interface types to map to your actual application model.

~~~java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.time.Clock;

public final class HmacClientBlockFilter extends OncePerRequestFilter {
    private final ClientBlockRegistry registry;
    private final Clock clock;

    public HmacClientBlockFilter(ClientBlockRegistry registry, Clock clock) {
        this.registry = registry;
        this.clock = clock;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        // HmacPrincipal must be created by a trusted HMAC verifier.
        if (authentication == null
                || !authentication.isAuthenticated()
                || !(authentication.getPrincipal() instanceof HmacPrincipal)) {
            chain.doFilter(request, response);
            return;
        }

        HmacPrincipal principal = (HmacPrincipal) authentication.getPrincipal();
        if (registry.isBlocked(
                principal.clientId(),
                principal.keyId(),
                clock.instant())) {
            // Emit internal audit: incidentId, traceId, policyVersion, subjectId.
            response.setStatus(HttpServletResponse.SC_FORBIDDEN);
            response.setHeader("Cache-Control", "no-store");
            response.setContentType("application/problem+json;charset=UTF-8");
            response.getWriter().write(
                    "{\"title\":\"Access denied\",\"status\":403}");
            return;
        }

        chain.doFilter(request, response);
    }
}
~~~

In Spring Security configuration, enforce the order: **HMAC authentication → client block filter → authorization**. A filter running before an authenticated principal exists cannot check client ID reliably. Applications using Spring WebFlux need an equivalent `WebFilter` and reactive context implementation rather than Servlet's `OncePerRequestFilter`.

Components needed outside this example:

- Registry checking both `CLIENT` and `KEY` scopes, `ACTIVE` state, expiry, and policy version, with clear rules when datastore/cache fails.
- HMAC verifier rejecting `KEY_REVOKED` before creating an authenticated principal, enforcing anti-replay with an atomic nonce store and exact canonical signing contract.
- Audits emitted on the block branch without storing secrets, sensitive bodies, or raw signatures.
- Admin policy endpoints with authentication, authorization, auditing, and concurrency control for simultaneous block/unblock commands.

The example does not implement the full verifier because canonicalization must bind to the module's specific signing contract. Passing MAC verification never replaces Spring Security authorization logic.

## 7. Consistency, key rotation, and anti-bypass

**Key rotation:** A client may have active old and new keys during normal transition. Blocking by `KEY` bans only a specific key; blocking by `CLIENT` must apply to both keys. If an old key leaked, revoke it immediately regardless of remaining overlap time. Avoid duplicate or reused `keyId` values to prevent misinterpreting old policies post-rotation.

**Time-based policies:** Compare effective and expiry times using a standardized clock (UTC), test clock skew, and sequence policy versions consistently. When cache misses query the central store, enforce timeouts and error handling. Nodes on newer revisions must never be overwritten by late-arriving older events.

**Block/unblock races:** An unblock command tied to an older incident must never clear a newer block for the same client. Use version checks or compare-and-set, recording approver, reason, and transition events. Across multiple independent incidents, a client resumes only when **all active block policies** for that client are lifted/expired.

**Architectural bypasses:** Audit all entry paths such as public API gateways, internal ingresses, legacy endpoints, and async task consumers. A bypass path skipping re-authentication or missing policy sync defeats blocking. If downstream trusts gateway-generated headers, lock down internal networking and reject forged headers from the Internet.

**Observability:** Track rejected request counts by reason group, active block policies, propagation latency, authentication failure rates, replays, and requests still accepted after policy effective timestamps. In metrics, avoid high-cardinality client ID/key ID labels; store controlled identifiers in restricted access logs/audits and correlate via trace ID. Alert whenever an **authenticated request executes business logic** after a block should have taken effect.

## 8. Mandatory test matrix

| Test case | Input | Expected result |
| --- | --- | --- |
| Normal client | Valid HMAC, fresh timestamp/nonce, active client, permitted | Request passes authentication, block check, and authorization |
| Blocked client | Valid HMAC, fresh nonce, active `CLIENT` policy | `403`, business logic does not run, audit emitted |
| Single revoked key | Request signed with revoked key | `401`, even when client has another active new key |
| Multiple client keys | Client holds keys A and B; blocked by client | Both A and B rejected |
| Block key A only | Key A revoked, key B active, client unblocked | A rejected; B proceeds subject to remaining checks |
| Replay | Resend used timestamp/nonce/signature | Verifier rejects per replay policy; no duplicate side effects |
| Spoofed client ID | Flood of badly signed requests claiming good client ID | Good client not automatically suspended based on declared header |
| Gateway URI/body transform | Proxy config produces different canonical input from sender | Auth errors reported and root cause identified; do not auto-assume compromise |
| Multi-region policy propagation | Block at policy source, probe each instance/region | All instances reject within committed time SLA |
| Expiry/unblock | Policy inactive while key remains revoked | Client unblocked; revoked key still unusable |
| Block/unblock race | Lower-version event arrives after higher-version event | Newer state not overwritten; other independent blocks still deny |
| Authorization | Valid HMAC, unblocked client, missing route permission | `403` from authorization; internal reason distinct from block |
| Rate limit | Exceeds configured client/source quota | `429` or corresponding WAF outcome; do not blindly revoke credential |

When running end-to-end tests, verify **no side effects**: no transactions created, no data written, no jobs enqueued after a request should have been blocked. Beyond HTTP status, confirm audits show the right incident/policy version and responses leak no sensitive data.

## 9. Common mistakes and how to avoid them

1. **Locking clients from unauthenticated headers.** Attackers spoof identities to lock out competitors. Attribute only to authenticated principals or independent evidence.
2. **Blocking only IPs when secrets leak.** Secrets still sign from other networks. Revoke keys at the authentication source and verify no verifier accepts them.
3. **Blocking at the API gateway while forgetting internal paths.** Direct endpoints or consumers keep processing. Inventory every ingress and business execution point.
4. **Treating HMAC pass as access permission.** Validly signed requests can still exceed permissions or cause harm. Run authorization after authentication and block checks.
5. **Overly long blocklist caches or uncontrolled fail-open.** Slow policy propagation creates bypass windows. Set propagation targets, versioning, invalidation, and risk-aligned datastore error handling.
6. **Unblocking while re-enabling old keys.** Lifting a client policy must never restore revoked keys. New credentials must be issued separately after verification.
7. **Treating every replay as an intentional attack.** Network or proxy retries can resend requests. Still reject replays per contract, yet investigate signals before locking the whole client.

## 10. Incident response on-call checklist

- [ ] Incident has owner, priority, data scope, and minimum evidence.
- [ ] Authenticated client/key IDs separated from self-declared request values.
- [ ] Selected block scope (`KEY`, `CLIENT`, `ROUTE`, or network source) with documented rationale.
- [ ] If secret exposure suspected, at-risk keys revoked with no grace period for compromised keys.
- [ ] Policy includes effective time, expiry/review date, version, actor, and audit.
- [ ] Verified policy across gateways, verifiers, services, and regions; assessed in-flight requests/jobs.
- [ ] Tested that valid requests are blocked, normal clients unaffected, and zero side effects occur.
- [ ] Checked for false blocks caused by canonical requests, timestamps, nonces, and proxies.
- [ ] Upon recovery, verified owner, issued safe key, unblocked controllably, and monitored recurrence.

Effective client blocking requires **the right identity, right scope, and right effective timing**. In HMAC architectures, it must pair with shared secret revocation, replay protection, key rotation governance, multi-region observability, and separate authorization so operations can isolate incidents while preserving safe recovery for legitimate clients.
