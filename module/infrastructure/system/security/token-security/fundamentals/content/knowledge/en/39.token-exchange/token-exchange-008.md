# Preventing Infinite Token Exchange Chains

## Learning objectives

After this lesson, you can:

- Explain why a **token exchange** chain across multiple services can loop, even when every individual exchange is valid.
- Distinguish a **delegation chain**, a **visited service path**, the **exchange hop count**, and calling an API multiple times with the same token.
- Design policies at the **Security Token Service (STS)** to bound hop depth, detect cycles, and prevent privilege expansion.
- Implement pre-issuance validation checks, test edge cases, and monitor loops in production systems.

## 1. The problem: one valid exchange does not guarantee the entire chain is safe

In a microservices system, a service receiving an access token may need another token with an appropriate **audience** to call the next service. OAuth 2.0 Token Exchange (RFC 8693) defines how a client submits an input token to an STS and requests a replacement token. This is a useful mechanism for on-behalf-of flows and inter-service delegation.

Consider the flow:

~~~text
User
   |
   v
Gateway --exchange--> Orders --exchange--> Billing
                         ^                      |
                         |                      |
                         +------exchange--------+
~~~

If Billing requests a token to call Orders, and Orders again requests a token to call Billing, the system can form:

~~~text
Gateway -> Orders -> Billing -> Orders -> Billing -> ...
~~~

Each time the STS sees a valid signature, lifetime, and issuance request, it might still issue a new token. **There is no default, universal hop-count limit across all STSs automatically enforced by RFC 8693.** Each system must define and enforce its own chain policy.

Loops can arise from misconfigured routing, bidirectional service dependencies, uncontrolled retries, forwarding wrong-audience tokens, or a client deliberately requesting repeated exchanges. Common consequences include rapidly multiplying tokens and requests, overloading the STS, increasing latency, hindering traceability, and expanding the token abuse surface.

> **Important distinction:** Calling an API multiple times with the same access token is not a token exchange chain. The exchange hop count only increments when the STS actually issues a new token derived from a prior token. Retries, API call loops, and token reuse require related but distinct controls.

## 2. What must be tracked in a chain?

| Concept | Meaning | Used to control |
| --- | --- | --- |
| Subject | Original principal represented, e.g., user or workload | Preserve delegated identity and enforce policy |
| Actor | Party acting on behalf of the subject | Verify delegation rights and actor history |
| Audience / resource | Target service permitted to receive the token | Prevent token misuse against wrong targets |
| Exchange hop | One STS issuance of a subsequent token from the current token | Enforce chain depth limits |
| Visited service path | Services traversed within a processing branch | Detect revisiting a previous service |
| Scope / authorization details | Specific permissions granted to the token | Prevent privilege escalation across exchanges |
| Expiration | Timestamp when the token expires | Prevent child tokens from outliving chain limits |

RFC 8693 describes parameters such as **subject_token**, **subject_token_type**, **actor_token** (when appropriate), **audience/resource**, and **scope**. The **act** claim can express the current actor and prior actors in a nested structure; **may_act** can supply information about who is permitted to become an actor. However, actor history is not necessarily identical to the list of every service hop or every STS call.

For example, a token issued by the STS for Billing might carry:

~~~json
{
  "iss": "https://sts.example",
  "sub": "user-42",
  "aud": "billing-api",
  "scope": "invoice.read",
  "exp": 1790000000,
  "act": {
    "sub": "orders-service",
    "act": { "sub": "gateway-service" }
  },
  "https://sts.example/claims/token_exchange": {
    "path": ["gateway-service", "orders-service", "billing-api"],
    "hops": 2
  }
}
~~~

In the example, the **act** section describes the actors of the delegation context. The claim keyed by **https://sts.example/claims/token_exchange** is **STS-defined custom metadata**, not a standard claim mandated by RFC 8693. The path recorded there is intended to detect service cycles. In reality, **exp** must match the real token's expiration; the number in the example merely illustrates structure.

With JWTs, the STS trusts chain metadata only after **verifying the signature and all trust conditions** of the token. With opaque tokens, the STS can look up metadata from a trusted state store or an authorized introspection service. Clients must never be permitted to supply or edit **path** or **hops** and expect the STS to trust them.

## 3. Defense-in-depth policy

To prevent infinite chains and limit impact when anomalous chains occur, combine the following rules:

| Control | Recommended rule | Problem prevented |
| --- | --- | --- |
| Depth limit | Reject if **hops >= maxHops** before the next exchange | Overly long chains even without cycles |
| Cycle detection | Reject if the target service already appears in **visited path** on the same branch | A → B → C → B |
| Explicit transition allowlist | Accept only **caller → target** pairs permitted by policy | Exchanges to unrelated services |
| Caller binding | Authenticate the client calling the STS and verify its right to use the subject token | Service impersonating an intermediary |
| Audience binding | Verify the input token has an audience/context fitting the caller and issue the new token only for a permitted target | Using tokens for the wrong purpose |
| Downscope or preserve permissions | Child token permissions must lie within what may be delegated from parent token and target policy | Privilege escalation across hops |
| Lifetime bounding | **Child token `exp` must not exceed parent token `exp`** and the STS maximum TTL | Extending token life via exchange |
| Traffic controls | Rate limits, concurrency limits, and total requests/tokens per subject or chain | Exchange amplification during bugs or attacks |

Illustrative configuration example:

~~~yaml
tokenExchange:
  maxHops: 2
  maxIssuedTokenTtlSeconds: 300
  rejectRepeatedService: true
  allowedTransitions:
    gateway-service: [orders-service]
    orders-service: [billing-api]
    billing-api: []
~~~

This is an **illustrative configuration**, not a default schema of OAuth 2.0 or a Java framework. Under this policy, Gateway → Orders has **hops = 1**, Orders → Billing has **hops = 2**, while Billing → Orders is rejected both for revisiting Orders and for exceeding the hop limit. **maxHops** must be chosen based on your real architecture and business flows; there is no universal magic number for every system.

### How does hop limiting differ from cycle detection?

Hop limiting blocks long linear chains such as A → B → C → D → E. Cycle detection blocks branches that revisit an already-seen service such as A → B → C → B, even before reaching the hop limit. The two rules complement each other.

**A business caveat:** Some legitimate systems need to revisit the same service multiple times. In that case, do not apply a blanket ban on revisiting blindly. Design a new explicitly authorized exchange flow using a separate task or a fresh authorization initiation point. Any exception must still enforce depth limits, TTLs, and specific scopes; never reset counters at a client's unverified request.

## 4. Verification algorithm at the STS

When receiving a token exchange request, the STS should execute checks in order:

1. **Authenticate caller** via appropriate client authentication (such as mTLS or another system-permitted mechanism).
2. **Verify subject token**: trusted issuer, signature/algorithm, expected audience/context, expiration, revocation status if available, and relevant claims. If opaque, use introspection/trusted state.
3. **Read verified chain state** from an STS-controlled token or server-side store; normalize service identifiers rather than taking path/hops from untrusted request parameters.
4. **Check caller authorization** for the subject and exchange request, including delegation authority when an actor or actor token is present.
5. **Enforce policy** on `maxHops`, visited path, allowed transitions, audience, and grantable permissions for the target.
6. **Compute child token** with specific audience, appropriate permissions, TTL no longer than the parent token; increment hops by exactly one and append target to path.
7. **Issue securely**: sign the JWT with managed keys or issue an opaque token with server-side state; return a token only if all checks PASS.
8. **Emit controlled telemetry** and return an appropriate OAuth error on denial without putting raw tokens or secrets in logs.

With initial state:

~~~text
caller = gateway-service
path = [gateway-service]
hops = 0
maxHops = 2
~~~

Flow:

~~~mermaid
flowchart TD
    A["Receive exchange request"] --> B["Authenticate caller and input token"]
    B --> C{"Trusted and authorized?"}
    C -- "No" --> X["Deny"]
    C -- "Yes" --> D{"hops >= maxHops?"}
    D -- "Yes" --> X
    D -- "No" --> E{"Target already in path?"}
    E -- "Yes" --> X
    E -- "No" --> F{"Transition, scope, audience, TTL valid?"}
    F -- "No" --> X
    F -- "Yes" --> G["Append target, increment hops, and issue child token"]
~~~

### Illustrative Java code for policy decision logic

This example uses simple data types to focus on the algorithm. **ParentState** must be constructed only after successful token verification; this snippet does not replace JWT verification, OAuth client authentication, or token signing.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.function.BiPredicate;

record ParentState(
        String subject,
        String currentService,
        List<String> visitedServices,
        int hops,
        Instant expiresAt,
        Set<String> scopes) {}

record ExchangeInput(
        String authenticatedService,
        String targetService,
        Set<String> requestedScopes,
        Instant now) {}

class ExchangePolicy {
    static ParentState authorizeNextHop(
            ParentState parent,
            ExchangeInput request,
            int maxHops,
            Duration maxChildTtl,
            BiPredicate<String, String> allowedTransition) {

        // Caller and target must be authenticated canonical identifiers.
        if (!parent.currentService().equals(request.authenticatedService())) {
            throw new SecurityException("caller_mismatch");
        }
        if (!parent.visitedServices().contains(parent.currentService())) {
            throw new SecurityException("invalid_chain_state");
        }
        if (parent.hops() != parent.visitedServices().size() - 1) {
            throw new SecurityException("invalid_hop_count");
        }
        if (parent.hops() >= maxHops) {
            throw new SecurityException("max_hops_exceeded");
        }
        if (parent.visitedServices().contains(request.targetService())) {
            throw new SecurityException("exchange_cycle_detected");
        }
        if (!allowedTransition.test(
                parent.currentService(), request.targetService())) {
            throw new SecurityException("transition_not_allowed");
        }
        if (!parent.scopes().containsAll(request.requestedScopes())) {
            throw new SecurityException("scope_escalation");
        }

        Instant ttlLimit = request.now().plus(maxChildTtl);
        Instant childExpiry = parent.expiresAt().isBefore(ttlLimit)
                ? parent.expiresAt() : ttlLimit;
        if (!childExpiry.isAfter(request.now())) {
            throw new SecurityException("expired_parent");
        }

        var path = new ArrayList<>(parent.visitedServices());
        path.add(request.targetService());

        // Return data for issuing a token with audience = targetService.
        return new ParentState(
                parent.subject(),
                request.targetService(),
                List.copyOf(path),
                parent.hops() + 1,
                childExpiry,
                Set.copyOf(request.requestedScopes()));
    }
}
~~~

Assumptions of the example: each exchange step transitions from one service to **one target service**; the initial path contains only the originating service with initial hops equal to 0; caller identity is bound to the service holding the token; real authorization policies must also verify delegation authority, resource, tenant, and specific constraints. In systems where multiple clients share an API, **client ID** and **audience** cannot automatically be treated as the same string; map them to canonical service identifiers before running the algorithm. The code above is only the decision core, not a complete STS.

### Which errors should be returned?

For OAuth token exchange requests denied due to authorization policy, the STS can return an appropriate error such as **invalid_grant** or **access_denied** depending on the scenario and API contract. Detailed internal codes like **max_hops_exceeded** or **exchange_cycle_detected** can be recorded in secure telemetry. Avoid leaking internal service lists, tokens, or sensitive details in client-facing error messages.

## 5. Designing chain state storage: JWT or opaque token?

| Approach | How chain is tracked | Trade-offs |
| --- | --- | --- |
| JWT carrying signed custom metadata | STS updates hops/path in the child token and verifies it on the next call | Avoids store lookup per hop, but token grows larger and immediate revocation is harder |
| Opaque token with STS-side state | STS stores hops/path by reference ID and retrieves it from a trusted store | Easy to update/revoke; requires managing storage, TTL, and availability |
| Chain identifier with short-lived store | Token or record carries a chain ID; STS queries protected state | Useful when tracking branches, total quotas, and detecting anomalous activity |

**Never use a chain ID as the sole basis to allow exchange.** A client-declared chain ID or unverified metadata offers no security guarantee. A new request must also never arbitrarily reset `hops = 0` to bypass policy.

In parallel fan-out processing, two branches originating from the same parent token may call two different services. Each branch needs its own path state; if there is a global quota across the entire chain, the STS must increment it atomically so concurrent exchanges do not exceed the quota.

For systems with multiple STSs or multiple issuers, align trust boundaries and policies: an STS accepting a token from another issuer may inherit chain metadata only after validating the issuer, format, permissions, and an accepted state-propagation contract. Do not wipe history upon crossing STSs and treat it as a fresh unlimited chain.

## 6. Key supporting mechanisms

**Preventing wrong-target token misuse.** Check **iss**, **aud**, **exp**, **nbf**, signature, and allowed JWT algorithms; for opaque tokens, check reliable introspection results. Issue tokens only with an audience matching the target. At each hop, bound permissions by the parent token, actor permissions, target policy, and current request.

**Preventing theft and replay.** Where appropriate for the deployment model, use sender-constrained access tokens with mTLS (RFC 8705) or DPoP (RFC 9449), verifying proof of possession where required. The **jti** claim can aid token identification and certain replay detection strategies, but **jti does not automatically turn every token reuse into unauthorized replay**. Token exchange may allow a valid access token to be used multiple times per policy. Distinguish malicious replay from legitimate requests and enforce nonces, proofs, and traffic limits when required by the applied mechanism.

**Limiting system-error amplification.** Rate limit by caller, subject, and target; cap concurrent exchanges, timeouts, and retries with backoff for transient failures. Do not retry infinitely when the STS returns policy errors (such as exceeded hops or detected cycles). A distributed trace ID helps correlate events, but a trace ID alone does not prove a delegation chain's validity.

**Security monitoring.** Track exchanges per chain, denial rates by reason, maximum depth, anomalous transition edges, and STS latency. Log permitted identifiers and correlation IDs with minimal exposure; never log raw bearer tokens, refresh tokens, client secrets, or full sensitive claims.

## 7. Test scenarios

Assume `maxHops = 2`, path starts at Gateway, and only Gateway → Orders → Billing is allowed:

| Case | Action | Expectation |
| --- | --- | --- |
| First exchange | Gateway → Orders, hops 0 → 1 | Allowed when claims, permissions, and audience are valid |
| Second exchange | Orders → Billing, hops 1 → 2 | Allowed when policy is valid |
| Cycle | Billing → Orders | Denied because target is already in path |
| Exceeding hop limit | Billing → Reporting, even if transition is added to allowlist | Denied because `maxHops` is reached |
| Disallowed target | Gateway → Payroll | Denied because transition is not in policy |
| Privilege escalation | Parent token only has `invoice.read`, child requests `invoice.write` | Denied unless allowed by the full policy |
| Extending TTL | Parent token has 60 seconds left, child requests 300 seconds | Child token must not expire after parent token |
| Metadata spoofing | Client sends empty path/`hops = 0` to bypass limits | Ignore untrusted values; use verified state |
| Caller mismatch | Service X presents a token intended only for Service Y | Denied per binding/audience policy |
| Concurrent fan-out | Orders requests tokens for two permitted targets from the same parent | Track per-branch limits and global quota consistently |

Beyond unit-testing individual cases, run an **integration test** with two services configured in a circular dependency and verify the STS stops issuing tokens after the maximum step count, clients do not infinitely retry policy errors, and telemetry reports the denial reason.

## 8. Common pitfalls

1. **Checking only the JWT signature:** a cryptographically valid token can still form a policy-violating delegation chain.
2. **Counting only nested actors in `act`:** not guaranteed to equal exchange count or service path; absence of an actor claim does not mean a fresh chain either.
3. **Trusting `hops` from request parameters:** clients can tamper with counters or erase history to request infinite tokens.
4. **Limiting only TTL:** short-lived token chains can still be minted rapidly without `maxHops`/rate limits.
5. **Assuming every exchange grants extra permissions:** switching audience never implies adding scopes or skipping delegation checks.
6. **Banning all revisits without examining business logic:** can break legitimate workflows; design bounded chains and controlled exceptions instead.
7. **Confusing loop prevention with replay prevention:** two related problems with distinct detection criteria and mitigations.

## 9. Production adoption checklist

- [ ] Clearly define the **hop counting unit**, starting point, and termination boundaries of exchange chains.
- [ ] Normalize caller/target identifiers, configure `maxHops`, and define transition allowlists.
- [ ] Ensure the STS reads path/hops from verified tokens or trusted storage.
- [ ] Check audience, issuer, expiration, delegation rights, and scope at each hop.
- [ ] Never issue child tokens with lifetimes exceeding the parent token's limit.
- [ ] Block cycles or configure explicitly bounded business exceptions.
- [ ] Protect tokens against theft/replay per the chosen token model.
- [ ] Bound rates, concurrency, and retries, and emit metrics without leaking tokens.
- [ ] Test long chains, cycles, metadata spoofing, cross-issuer transitions, and fan-out.

## Takeaways

**Do not treat each valid token exchange as proof that the entire chain is valid.** With OAuth 2.0/OIDC and microservices, the STS must control both individual exchange permissions **and** end-to-end delegation state: bound depth, track traversed services, enforce transition policies, keep privileges minimal, and prevent child tokens from illicitly extending lifetime. RFC 8693 provides the token exchange protocol; specific chain bounds are the system's design and enforcement responsibility.

### Reference standards

- IETF RFC 8693 — *OAuth 2.0 Token Exchange* (subject/actor token, `act`, `may_act`): https://www.rfc-editor.org/rfc/rfc8693
- IETF RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705
- IETF RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449
