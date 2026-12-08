# Anonymous Attackers, Legitimate Users, and Compromised Clients

## Why Distinguish Three Actor Groups?

An API can successfully authenticate a caller and still be exploited. Logging in only tells you which identity a request carries; it does not prove that the caller is authorized to read a record, invoke a function, modify a data field, or execute a step in a business workflow. HTTPS protects data in transit, but it does not prevent legitimate users from abusing privileges or attackers from using a stolen session.

When threat modeling an API, consider at least three actor groups:

1. **Anonymous attackers** do not yet have an active login session or valid credentials.
2. **Legitimate users** have an account and an authenticated session, but may be curious, intentionally abuse privileges, or automate behavior beyond what was intended.
3. **Compromised clients** are client-side applications, devices, or processes that have been taken over. An attacker can use the tokens, keys, or permissions held by the client and craft requests directly.

These are capability states of an actor, not three permanently separate types of people. An anonymous attacker may obtain a password and become an authenticated user. A legitimate user may have their token stolen, turning their session into a compromised-client scenario. The model needs to track these state transitions because the access privileges observed by the API may still be valid while the entity controlling the request has changed.

## 1. Anonymous Attackers

Anonymous attackers do not need an account to begin probing the API surface. They can send requests directly to public endpoints, login, registration, password reset, file upload, search, or endpoints that were accidentally configured as public. Automated tools allow them to test many paths, parameters, and payloads at high speed.

Common targets include:

- **Resource discovery and enumeration:** probing user IDs, order IDs, usernames, or account statuses from responses and processing times.
- **Account takeover:** testing leaked passwords, credential stuffing, brute force, or abusing password reset flows and verification codes.
- **Input exploitation:** sending malformed payloads, oversized data, unusual paths, or attacker-controlled URLs to find validation flaws and SSRF.
- **Resource exhaustion:** sending large numbers of requests, expensive search queries, large uploads, or creating many background jobs.
- **Abusing public endpoints:** abusing invitation sending, SMS/email sending, link previews, or data lookup features designed for unauthenticated access.

### Defenses

- Clearly define which endpoints are truly public. Every other endpoint must require server-side authentication; do not rely on the UI hiding a path.
- For login and account recovery, apply multi-dimensional rate limiting such as by IP, account, device, or risk signals; use consistent response times and messages to reduce account enumeration.
- Return only the minimum necessary data. Do not expose stack traces, internal queries, infrastructure details, tokens, or detailed reasons that help attackers distinguish whether an account exists.
- Validate input type, size, format, and value range before processing. Use allowlists when the set of valid values can be defined.
- Enforce quotas for requests, uploads, searches, and resource-intensive tasks. Gateway limits should be complemented by in-service quotas so an internal call path cannot bypass the gateway.
- Monitor indicators such as repeated failed logins, spikes in 404/401 responses, sequential ID probing, and abnormal request volume from a single source.

Public endpoints still need their own threat model. "No login required" does not mean "no risk" or "allowed to return unlimited data."

## 2. Legitimate Users

Legitimate users have an authenticated identity. However, they are only allowed to perform actions appropriate to their role, relationship to the data object, tenant, and current business state. Users can change IDs in the URL, modify JSON, call endpoints directly, replay requests, or use scripts instead of the official UI.

Notable risks include:

| Risk | Scenario | What the API Must Check |
|---|---|---|
| BOLA/IDOR (Broken Object Level Authorization) | User A replaces their `orderId` with user B's order ID. | Permission on the exact object: owner, tenant, or granted relationship. |
| BFLA (Broken Function Level Authorization) | A regular user calls an admin or refund endpoint that the UI does not display. | Server-side function-level permission for every request. |
| Incomplete property-level authorization | A user sends extra `role`, `ownerId`, `price`, or `status` fields in JSON. | Only bind fields permitted for modification; check read/write permissions per field when needed. |
| Business workflow abuse | A user calls confirmation before payment, cancels after the deadline, or requests refunds multiple times. | State transition conditions, step ordering, limits, and atomicity. |
| Resource abuse via a real account | One account invokes heavy searches or creates thousands of jobs. | Quotas per user, tenant, and operation type; cost controls. |

### Authorization Must Be Tied to the Request, Function, and Object

Authentication answers "who is calling?". Authorization answers "what is this identity allowed to do, on which object, under what conditions?". The two steps must be performed independently.

For each endpoint, check at a minimum:

1. **Function permission:** does the principal have permission to perform this action, such as `order:read`, `order:cancel`, or `refund:create`?
2. **Object permission:** does the object belong to the user or tenant that the principal is allowed to access? Is there a valid sharing or delegation relationship?
3. **Property permission:** which fields is the user allowed to read or update? System fields such as role, owner, balance, and status should generally not be accepted directly from regular payloads.
4. **Business conditions:** is the operation valid in the current state, within limits, and in the right order?

Perform checks on the server side for every request, even when the UI has hidden a button or checked earlier. Deny by default when policy is missing or the relationship cannot be determined. In multi-tenant systems, data queries should bind the tenant at the data access layer; do not fetch a global record and then forget to check the tenant in a processing branch.

Do not treat hard-to-guess IDs as an authorization mechanism. UUIDs or random codes can reduce enumeration, but someone who obtains the ID must still be denied access if they lack permission. Likewise, CORS, hidden buttons, JavaScript checks, and client-sent headers are not proof of the caller's permissions.

## 3. Compromised Clients

A compromised client occurs when an attacker controls the application or its runtime environment, obtains a token/key, or can manipulate requests sent by a legitimate client. Examples include a malware-infected phone, a browser with a malicious extension, a compromised user machine, a modified desktop app, or a leaked secret from an integration process.

In this situation, a request may carry an unexpired token, a valid signature, and properly formatted headers. The API cannot conclude that the person controlling the request is the real user solely because the token is valid.

Attackers can:

- Call APIs directly and bypass any restrictions implemented only in the UI.
- Modify the body, query, object IDs, amounts, requested roles, or order of business steps.
- Replay observed requests, use tokens on another device, or automate actions using the stolen session's privileges.
- Read data that the session is permitted to read and perform actions within the token's scope of permissions.
- Extract API keys or client secrets packaged in a public application. Secrets embedded in applications distributed to users cannot be considered long-term secrets.

### Reducing Impact When a Client Is Compromised

- Treat all data coming from the client as untrusted, including `deviceId`, `appVersion`, `isAdmin`, verified flags, or client-side check results.
- Issue tokens with appropriate audience, scope, and lifetime; avoid overly broad permissions or excessively long-lived tokens. Maintain session/token revocation and credential rotation mechanisms when exposure is suspected.
- For OAuth with public clients, use Authorization Code with PKCE and appropriate flows; do not embed shared client secrets in mobile apps or SPAs. For machine-to-machine integrations, store secrets in a protected server environment and restrict credential permissions.
- For sensitive APIs, consider binding tokens to the client using mechanisms like mTLS or DPoP when architecture and ecosystem support it. This is a layer to mitigate token theft/replay, not a replacement for object-level and business-level authorization.
- Require step-up authentication or transaction confirmation for high-impact actions; limit value, frequency, and recipients according to business policy.
- Detect contextual anomalies: sudden location or device changes, high operation velocity, repeated reads of unrelated objects, security setting changes, or actions deviating from normal patterns. Use device signals as risk indicators rather than absolute proof.
- Do not log full access tokens, refresh tokens, passwords, API keys, or sensitive data. When needed for investigation, log a protected session identifier or an appropriate fingerprint.

If a token is stolen and not yet expired, the API may still accept protocol-valid requests. Therefore, reducing token lifetime and scope, revocation capability, transaction controls, and behavioral monitoring are all essential.

## 4. Putting All Three Actor Groups into One Endpoint Model

Build a table per API action rather than just a generic list for "logged-in users." For example, for an order cancellation action:

| Actor | Request or Behavior | Threat Question | Required Controls |
|---|---|---|---|
| Anonymous attacker | Calls `POST /api/orders/{id}/cancel` without a token. | Does the endpoint accidentally allow public access or return order details? | Require authentication; enforce server-side authorization; minimal response. |
| Legitimate user, order owner | Calls cancel on an order they own. | Is the order still in a cancellable state and within the allowed deadline? | Check ownership relationship, state, deadline, and business policy. |
| Legitimate user, not the owner | Replaces `{id}` with another user's or another tenant's order ID. | Can they read or modify an object outside their granted scope? | Check object-level authorization and tenant boundaries on every request. |
| Compromised owner client | Attacker uses the owner's token to cancel or replay requests. | Can the stolen session trigger duplicate operations or high-impact actions? | Session revocation, rate limits, idempotency, step-up confirmation when appropriate, and anomaly monitoring. |

Example service-layer implementation (illustrative code):

```java
@Transactional
public void cancelOrder(UUID orderId, Principal principal) {
    Order order = orderRepository
        .findByIdAndTenantId(orderId, principal.tenantId())
        .orElseThrow(OrderNotFoundException::new);

    authorization.require(principal, "order:cancel", order);
    order.cancel(clock.instant()); // Self-validates valid state and deadline.
    audit.record(principal.id(), "order.cancel", order.id());
}
```

This example demonstrates the key points to uphold: querying within the tenant scope, checking permissions on the object itself, letting the domain validate state transitions, and recording the action. In a real application, ensure state updates and idempotency handling are atomic; audit logs should contain only necessary data. Whether to respond with `404` or `403` for unauthorized objects should be chosen consistently according to anti-enumeration policy.

## 5. Boundaries to Check When Threat Modeling

For each endpoint or operation, walk through the following questions in order:

| Area | Questions to Answer | Example Controls |
|---|---|---|
| Identity | Who is calling? Are the token's signature, issuer, audience, expiry, and status valid? | Server-side token verification; validate expiry, issuer, audience, scope; revoke when needed. |
| Function | Is the principal allowed to invoke this action? | Function-based, role-based, and policy-based permissions; deny by default. |
| Object | Does the principal have a valid relationship to the record and tenant? | Object-level authorization checks; tenant-scoped queries. |
| Property | Which fields are allowed to be read or written? | DTO allowlists; do not bind entities directly from payloads; filter returned fields. |
| Input | Does the data match the expected schema, type, length, value range, and context? | Server-side validation, appropriate canonicalization, parameterized queries, and context-aware output encoding. |
| Business flow | Is the action in the right state, order, limit, and count? | State machines, transactions, idempotency keys, limit checks, and step-up confirmation. |
| External calls | Does the API access user-specified URLs, files, webhooks, or services? | Destination allowlists, protocol/port restrictions, DNS and redirect validation, egress controls. |
| Resources | How much CPU, memory, connections, money, or background jobs can a request consume? | Body limits, page size limits, query depth limits, timeouts, concurrency, quotas, and rate limits. |
| Data | Do responses and logs expose more data than necessary? | Data minimization, data classification, appropriate encryption, and redacting sensitive data in logs. |
| Observability | Can abuse be detected and investigated? | Audit events, metrics, alerts, and credential/session revocation procedures. |

### Preventing SSRF When APIs Call User-Provided URLs

If an API fetches images, generates link previews, calls webhooks, or retrieves data from a client-provided URL, the server is making a request on the user's behalf. Attackers can exploit this to make the server access internal services, loopback addresses, link-local addresses, or cloud environment metadata.

Prefer hostname/destination allowlists if business requirements allow. If flexible URLs must be supported, accept only necessary schemes; restrict ports; resolve DNS and reject private, loopback, link-local, multicast, or reserved IP addresses; re-validate every redirect; and enforce outbound connection controls at the network layer. Account for DNS results changing between validation time and connection time. Simple regexes or one-time URL checks are not enough to prevent SSRF.

### Preventing Resource Abuse

Limits should be tied to the real cost of the operation. For example: maximum `pageSize`, body/upload size, filter count, query depth and complexity, timeouts, concurrent requests, background job counts, and per-user/per-tenant quotas. A single IP-based limit may be insufficient when attackers distribute requests or use multiple accounts. Return `429` with appropriate retry information when limits are exceeded; ensure rate-limited requests do not still trigger side effects in downstream systems.

## 6. Actor-Based Testing and Monitoring

Security testing must verify both allowed and denied cases. For each critical endpoint, create a matrix covering anonymous callers, authorized users, unauthorized users, users in the same tenant who do not own the object, users in a different tenant, and compromised or expired sessions/tokens.

Practical tests should include:

- Calling endpoints with no token, invalid signature, wrong audience, expired token, or missing scope.
- Swapping object IDs, tenant IDs, and sensitive fields in requests; attempting to read and write unauthorized objects.
- Calling admin functions directly with a regular account; bypassing the UI and sending crafted payloads.
- Attempting out-of-order state transitions, duplicate requests, replayed requests, and concurrent competing operations.
- Sending malformed schemas, overly long inputs, unusual characters/encodings; testing internal URLs and redirects in URL-fetching features.
- Measuring behavior when exceeding rate limits, quotas, file sizes, page sizes, timeouts, and query limits.
- Verifying that sensitive actions produce audit events and that logs do not contain tokens, secrets, or unnecessary private payloads.

Monitoring should correlate events with the actor, principal, tenant, endpoint, action, appropriately scoped object identifier, authorization decision, request ID, and timestamp. Watch for signal clusters such as repeated denials, access to many unrelated objects, repeated requests, quota breaches, abnormal state changes, and blocked outbound connections. Have mechanisms in place to revoke sessions/credentials, lock or downgrade a principal's privileges, and investigate actions that occurred.

## 7. Per-Endpoint Checklist

- [ ] Is the endpoint clearly defined as public or requiring authentication?
- [ ] Does the server verify identity and required token attributes?
- [ ] Are function-level permissions checked for the specific action?
- [ ] Are permissions checked for the exact object, properties, and tenant?
- [ ] Are business state, ordering, limits, and idempotency/replay checked?
- [ ] Is input validated by schema and context; are queries parameterized?
- [ ] Are URLs, files, and outbound calls restricted to mitigate SSRF?
- [ ] Are resource limits enforced per request, principal, and tenant?
- [ ] Do responses contain only necessary data; do logs avoid leaking secrets?
- [ ] Are denied-access tests and abuse monitoring in place?

An API threat model is effective when every endpoint defines who can call it, which data they can operate on, in which business state, with what resource limits, and how the system detects requests violating policy. These three actor groups help test distinct assumptions: requests with no identity, requests from users with a valid identity, and requests carrying valid credentials that may be controlled by an attacker.
