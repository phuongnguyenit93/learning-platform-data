# Checking Permissions on Every Sensitive Request

A valid access token only indicates that a request comes from a client/principal issued a token by the Authorization Server and that the token still meets validation conditions. Scope or app permissions indicate the granted functional range. That information is not enough to authorize every sensitive operation. Before every request that can expose data, alter state, transfer funds, approve, delete, or modify security configuration, the Resource Server must re-evaluate permissions on the specific action and resource under current policy.

Permissions must never be inferred from the fact that a user signed in, opened a page, previously viewed a record, or succeeded at another operation. A UI can hide buttons, yet the API must check independently. Permissions can change between two requests because membership was revoked, a resource changed owners, a transaction was frozen, limits changed, or an administrator updated policy.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module focuses on distinguishing OAuth 2.0 for authorization from OpenID Connect for authentication, understanding authorization code, PKCE, scope, access tokens and ID tokens, token validation, session management, consent, refresh and revocation, defending against attacks, and applying these concepts to web, mobile, and service applications. The content applies at the protocol and general security architecture level, independent of Java, Spring, or any specific framework.

## 1. Why Re-Check on Every Request?

Authentication answers "who is calling?". Authorization answers "is this principal allowed to perform this action on this resource in its current state?". The two questions are related but cannot replace each other.

For example, an employee holds a valid access token with the `payments.approve` scope. In the morning, the employee is assigned to approve an 8 million VND payment. In the afternoon, an administrator removes the employee from the approver group or the control team freezes the transaction. The token may not have expired yet, but a new approval request must be denied because current policy has changed.

Situations requiring per-request permission re-evaluation include:

- Reading sensitive records, financial data, HR records, or health data.
- Creating, modifying, deleting, sharing, downloading, or bulk exporting data.
- Approving transactions, refunds, payments, transfers, or changing limits.
- Modifying roles, members, access permissions, security keys, or tenant settings.
- Performing administrative actions, impersonation, issuing credentials, or creating API keys.
- Calling batch endpoints, webhooks, or background tasks capable of altering multiple resources.

Having an earlier request allowed does not create permanent permission for subsequent requests. Every request must be evaluated against the current principal, action, resource, and environment.

## 2. Distinguishing Token Validation from Authorization Decisions

The Resource Server needs multiple layers of checks:

| Layer | Question | Example |
|---|---|---|
| Token validation | Was the token issued by a trusted issuer, unexpired, and targeted at the right audience? | Signature/introspection, `iss`, `aud`, `exp`, token profile. |
| Principal identification | Which user or workload does the request represent? | Verified `(iss, sub)`, client/workload identity. |
| Functional permission | Does the principal have the scope/permission for this operation? | `payments.approve` or granted app permission. |
| Resource permission | Does the principal have permission on the exact transaction/record/tenant? | Approver assigned to the specific transaction. |
| Point-in-time policy | Do current state and conditions permit the action? | Transaction not locked, limit sufficient, approval window valid. |
| Step-up authentication | Does the operation require recent authentication or a higher assurance level? | Re-authentication/MFA required per policy. |

A valid access token is a prerequisite to proceed, not the final decision. Scope is an API/functional-level permission boundary; application policy determines permissions on each specific resource and action.

Never use an ID token to call an API or replace an access token. ID tokens serve OIDC clients in verifying authentication outcomes; APIs must accept access tokens with the right audience/resource and validate them against their own token profile.

## 3. Decision Model: Subject, Action, Resource, and Context

An authorization decision should be expressed using four components:

- **Subject:** verified user or workload, along with necessary attributes such as tenant, groups, roles, and account status.
- **Action:** read, create, update, delete, approve, refund, export, modify config, or another specific action.
- **Resource:** target object, owner, tenant, state, value, and business relationships.
- **Environment/context:** time, device, risk level, policy-governed location, access channel, session state, and operational conditions.

Example payment approval decision input:

```json
{
  "subject": {
    "type": "user",
    "issuer": "https://login.example.test",
    "sub": "user-4821",
    "tenant": "tenant-vn-01",
    "roles": ["PaymentApprover"]
  },
  "action": "payment.approve",
  "resource": {
    "type": "payment",
    "id": "PAY-2048",
    "tenant": "tenant-vn-01",
    "amount": 8000000,
    "currency": "VND",
    "status": "PENDING_APPROVAL"
  },
  "context": {
    "channel": "web",
    "risk": "normal",
    "requested_at": "2026-12-04T10:15:00Z"
  }
}
```

Policy may permit the operation only if the principal belongs to the right tenant, holds an active approver role, is assigned to the transaction, the transaction remains pending, the amount is within limits, and separation of duties is not violated.

## 4. PEP and PDP: Policy Enforcement and Decision

In an access control architecture:

- **Policy Enforcement Point (PEP)** sits on the request processing path and strictly enforces allow/deny outcomes.
- **Policy Decision Point (PDP)** evaluates policies based on subject, action, resource, and context and returns a decision.
- **Policy Information Point (PIP)** supplies needed attributes such as memberships, resource state, limits, or risk signals.

The PEP may live in an API gateway, middleware, or directly inside a service. The PDP may be a centralized policy engine or policy logic implemented inside the service. Regardless of architecture, every path to a sensitive operation must pass through a trusted enforcement point.

```mermaid
flowchart LR
    C[Client] -->|Access token + request| PEP[PEP at API]
    PEP --> TV[Token validation]
    TV -->|Verified principal| PDP[PDP / Policy engine]
    PIP[PIP: membership, resource state, limits, risk] --> PDP
    PDP -->|ALLOW / DENY / STEP-UP| PEP
    PEP -->|ALLOW| S[Execute operation]
    PEP -->|DENY| R[Deny]
    PEP -->|STEP-UP| U[Require step-up authentication]
```

The PEP must never bypass the PDP when the PDP is slow or unavailable for sensitive operations. The default policy is deny-by-default: allow only upon an explicit ALLOW decision. No decision, missing required attributes, or check errors must never be treated as allow.

## 5. Verification Workflow for Each Sensitive Request

A general workflow:

1. Extract the access token via an API-supported channel, typically `Authorization: Bearer`.
2. Validate the token per the trusted profile: signature or introspection, issuer, audience, expiration, token type, and required claims.
3. Identify the principal and client/workload from verified data; never take identities from arbitrary headers or bodies.
4. Determine the action from the route and HTTP method; never let the client choose the action to bypass policy.
5. Load the resource within the appropriate tenant/partition scope and check required relationships.
6. Check the functional scope/app permission.
7. Read current state and attributes from authoritative data sources.
8. Evaluate policy across subject, action, resource, and context.
9. If policy requires step-up, pause the operation and require a step-up authentication flow.
10. Immediately before side effects, re-check conditions that could change and execute mutations inside an appropriate transaction.
11. Log a secure audit event, then return the result.

Do not check permissions only when users load a page or fetch a list. The API must check at action execution points, because clients can invoke endpoints directly without going through the UI.

## 6. Which Operations Require Step-Up Authentication?

Certain operations may require stronger authentication than the current session provides. This is commonly called step-up authentication or reauthentication. Examples:

- Approving payments exceeding normal thresholds.
- Changing payout accounts or payment details.
- Creating, downloading, or sharing sensitive data broadly.
- Adding administrators, changing roles, or issuing new credentials.
- Disabling MFA, changing authentication methods, or altering recovery information.
- Deleting tenants, locking accounts, or performing irreversible actions.

Step-up is not a new scope. It is a requirement regarding the strength or freshness of authentication evidence before permitting an action. The client may need to initiate a new OIDC authorization request with provider-appropriate parameters, receive the new authentication result, and continue the request per the designed mechanism.

### Common OIDC Signals

| Claim/parameter | Meaning | Notes |
|---|---|---|
| `auth_time` | Time when the user was last authenticated per the issuer. | Use only after validating the ID token or token profile carrying this claim; compare against policy freshness requirements. |
| `max_age` | Authorization request parameter requiring authentication no older than a specified interval. | OP may prompt for reauthentication; when used, the client must check `auth_time` per OIDC. |
| `acr` | Authentication Context Class Reference, indicating authentication context/level per issuer convention. | Value meanings must be agreed upon with the OP; there is no universal mapping across all issuers. |
| `amr` | Authentication Methods References, describing authentication methods used per profile/issuer. | Do not infer assurance solely from names like `mfa`; requires agreed policy and semantics. |
| `prompt=login` | Requests the OP to perform interactive login per OIDC. | Does not guarantee a specific method; the OP applies its own authentication policy. |
| `acr_values` | Hints/requests for authentication context per OIDC/provider profile. | Support and precedence depend on the OP; verify actual returned outcomes. |

Never trust `acr`, `amr`, or `auth_time` claims from unverified tokens. Never assume two issuers use the same `acr` string with identical meaning. Applications must explicitly configure assurance levels committed by the provider and test that mapping.

## 7. Step-Up Workflow for a Sensitive Transaction

Suppose a user wants to approve an 80 million VND payment:

1. The client sends an approval request with a valid access token.
2. The API validates the token and checks functional/object-level permissions.
3. Policy determines the transaction exceeds the threshold and thus requires recent authentication at a higher assurance level.
4. The API does not perform the approval; it returns a response indicating step-up is required per the application contract.
5. The client initiates a new OIDC authorization request using `state`, PKCE, and appropriate `max_age`/`acr_values` per the OP.
6. The user completes step-up authentication at the OP.
7. The client validates the authorization response and new ID token; checks `auth_time`, `acr`, and agreed conditions.
8. The client resumes the approval request with an appropriate access token per architecture, potentially needing a new token if policy/token profile requires.
9. The API re-evaluates all permissions, transaction state, and step-up evidence; never merely trust that the client returned from a login page.
10. The API executes the operation in a transaction, writes an audit event, and returns the result.

Never send an ID token in place of an access token to a Resource Server. If the API needs to verify authentication level, the design must define how assurance evidence reaches the API reliably—such as a new access token carrying claims per an agreed profile, or a BFF/session server that verified OIDC and passes internal context over a protected channel. Never trust a client-set header like `X-MFA: true`.

## 8. Binding Confirmation to the Exact Transaction

For financial operations or high-impact changes, re-authenticating the user may not be enough. An attacker might alter transaction details between when the user views them and when confirmation occurs. Confirmation must be bound to the specific transaction contents.

For example, before confirming a transfer, the UI displays:

- Source account.
- Recipient and destination account.
- Amount and currency.
- Fees, execution time, or transfer schedule.
- Transaction reference code.

The server generates a transaction challenge bound to canonicalized data, user, session, expiration, and a one-time nonce. After the user confirms/completes step-up, the server verifies the challenge still matches the pending transaction. If recipient or amount changes, the challenge must become invalid and require reconfirmation.

Never sign or confirm only a generic string like "I agree". Confirmation must bind to the exact content meaningful to the user. Exact implementation varies by application and authentication method, but the server must remain the authoritative holder of transaction state.

## 9. Re-Checking Immediately Before Side Effects: Preventing TOCTOU

TOCTOU (Time-of-check to time-of-use) occurs when permissions or state are checked at one point but change before the operation actually executes.

Example:

1. The API verifies An is an approver for the payment.
2. An administrator removes An from the approver group.
3. The old request continues running and updates the payment to `APPROVED`.

If the system checks permissions only at the beginning of the request, the operation can succeed even though permissions were revoked. For sensitive operations:

- Read policy and resource state close to execution time.
- Use transactions or optimistic concurrency to bind checks and mutations.
- Check version numbers of resources/memberships if concurrent changes are possible.
- Reject if state no longer matches evaluated conditions.
- In distributed systems, explicitly define consistency delays and acceptable risk levels.

Not every policy can be locked inside the same database transaction. When policy resides in another system, define decision validity windows, cache invalidation mechanisms, and behavior when the policy source is unavailable. For irreversible operations, prioritize fresh checks and fail-closed behavior.

## 10. Delegated and App-Only in Sensitive Requests

The API must determine the exact token context:

### Delegated Request

The application acts on behalf of a user. The decision must combine:

- Verified user subject.
- Client permitted to call the API.
- Granted delegated scopes.
- User's current membership/role/relationship.
- Permissions on the specific resource and action.
- Step-up evidence if required by the operation.

The `payments.approve` scope does not turn every user into an approver for every transaction. The API must check assignment, limits, tenant, and separation-of-duties rules.

### App-Only Request

A workload acts under its own identity. The API verifies workload identity, app permissions, assigned tenants/resources, and task policies. There is no user session for interactive user step-up; if an operation requires human approval, the workload must go through a dedicated human-approval workflow rather than impersonating a user.

A workload holding broad app permissions must never bypass tenant, resource, or state constraints. App-only permissions and user roles are two distinct types of authority.

## 11. Permissions Can Change Even When Access Tokens Have Not Expired

Access tokens typically contain scopes or permissions from issuance time. If roles, memberships, consent, or policies change afterward, self-contained JWTs may still carry stale claims until expiration. Therefore, for sensitive operations, do not rely solely on permission snapshots inside tokens.

Controls that can be combined:

- Access token lifetimes aligned with risk.
- Introspection or server-side policy checks when fresher state is required.
- Reading membership/role/resource state from authoritative data sources.
- Emitting revocation events and invalidating caches when grants or memberships change.
- Using version/authorization epochs to detect policy changes.
- Requiring step-up or fresh authorization for high-risk operations.

Introspection alone does not guarantee all business changes are reflected if the provider caches state. The API must still verify its own business data. With JWTs, revoking a refresh token does not necessarily invalidate all issued access tokens immediately; understand the system's token lifetime and revocation model clearly.

## 12. Bounded Caching of Authorization Decisions

Caching can improve performance, yet caching authorization decisions too long allows revoked permissions to continue being honored.

If caching, ensure:

- Cache keys include subject/workload, action, resource, tenant, and policy version.
- TTLs match sensitivity; high-risk operations may require direct policy checks.
- Entries are invalidated when membership, ownership, resource status, roles, or grants change.
- ALLOW decisions are never shared between two users or two tenants merely because scopes match.
- PDP errors/timeouts are never cached as ALLOW.
- Behavior is explicitly defined for cache misses, stale entries, or unavailable policy sources.

Token validation caches and authorization decision caches are separate things. A token may still be valid while the access decision for a specific object has changed.

## 13. Batch, Export, and Background Jobs

A batch endpoint can execute hundreds of operations in a single request. Checking scope once is insufficient when each object has distinct ownership or state.

- Check each object or apply server-side query policies to select only permitted objects.
- Define atomic semantics: whole-batch success/failure vs. partial results; communicate clearly to clients.
- Never process unauthorized objects and merely hide them from the response.
- Exports must check permissions across the entire dataset and at both creation and download times.
- Asynchronous jobs must securely store principal/tenant/action/resource context and re-check permissions against current policy when executing or when downloading results.
- Never pass refresh tokens into queues or workers; use access tokens with the right audience or workload identities.

If permissions are revoked after a job is created but before it runs, the system needs a clear policy: cancel the job, narrow the dataset, or require re-approval. Never assume enqueue-time permissions remain valid indefinitely.

## 14. Idempotency and Operations with Side Effects

Sensitive requests may be retried due to timeouts, network retries, or repeated clicks. Authorization and idempotency solve two distinct problems:

- Authorization determines whether the principal is allowed to perform the action.
- Idempotency prevents the same business request from executing multiple times unintentionally.

For payments, approvals, or credential creation, the server should use a server-managed idempotency key or transaction ID bound to the principal and canonicalized payload. Never allow the same idempotency key to be reused with different transaction contents.

Every retry must still validate the token and policy. Idempotency is not a way to skip authorization on a second request; the server may return the recorded result if the same operation already completed and policy permits reading that result.

## 15. Audit Trail for Sensitive Decisions

Audit logs explain who requested which action, on which resource, under which policy, and with what outcome. A useful audit event may look like:

```json
{
  "event": "authorization_decision",
  "request_id": "req-72d1c4",
  "subject_key": "user-4821",
  "client_id": "payments-web",
  "action": "payment.approve",
  "resource_type": "payment",
  "resource_id": "PAY-2048",
  "tenant_id": "tenant-vn-01",
  "decision": "DENY",
  "reason_code": "APPROVAL_LIMIT_EXCEEDED",
  "policy_version": "payments-policy-18",
  "timestamp": "2026-12-04T10:15:00Z"
}
```

Never write access tokens, refresh tokens, ID tokens, cookies, client secrets, or private keys into audit logs. `reason_code` should be a controlled internal code that does not expose sensitive policy details to external clients.

For successful operations, log both the authorization decision and the business outcome; these two events can differ if a transaction fails after being allowed. Audit logs require appropriate access controls, integrity protection, retention periods, and queryability.

## 16. Errors and Fail-Closed Behavior

| Situation | Appropriate behavior |
|---|---|
| Missing/invalid signature/wrong issuer or audience token | Reject authentication, typically `401 Unauthorized`. |
| Valid token but missing functional scope/permission | Reject authorization, typically `403 Forbidden`. |
| Sufficient scope but lacking permission on object | Deny; may use `404` per anti-enumeration policy. |
| Membership or resource state unreadable | Disallow sensitive operation; return appropriate temporary error and log incident. |
| PDP timeout or indeterminate policy | Fail-closed for sensitive actions; never default to ALLOW. |
| Step-up required | Do not perform side effect; return challenge/response per application contract so client initiates step-up authentication. |
| Step-up evidence stale or below required level | Deny and require reauthentication per policy. |
| Resource changed after policy check | Use version/transaction to detect; reject or re-evaluate. |
| User permissions removed mid-processing | Re-check before commit or use appropriate policy synchronization. |

Fail-closed does not mean every error returns 403. Infrastructure errors may warrant `503` or temporary error codes; what matters is never executing the operation without a trustworthy ALLOW decision.

## 17. Pseudocode Example Checking Permissions Before Approval

```text
function approvePayment(request):
    token = validateAccessToken(request.authorizationHeader)
    if token.invalid or token.audience != paymentsApi:
        return 401

    principal = resolvePrincipal(token)
    if not tokenHasScope(token, "payments.approve"):
        return 403

    payment = loadPayment(request.paymentId)
    if payment is missing:
        return 404

    decision = policy.evaluate(
        subject = principal,
        action = "payment.approve",
        resource = payment,
        context = currentRiskAndSessionContext
    )

    if decision == DENY:
        audit(DENY, principal, payment, decision.reason)
        return 403

    if decision == STEP_UP:
        return stepUpRequired(decision.requirements)

    begin transaction
        currentPayment = loadPaymentForUpdate(payment.id)
        currentMembership = loadCurrentApproverMembership(principal)
        if currentPayment.version != payment.version:
            rollback
            return 409
        if not policy.recheck(principal, "payment.approve", currentPayment,
                              currentMembership, now):
            rollback
            return 403
        if currentPayment.status != "PENDING_APPROVAL":
            rollback
            return 409
        markApproved(currentPayment, principal)
        writeAuditEvent(...)
    commit

    return 200
```

This is illustrative pseudocode. Real systems need transaction, locking, policy service, and audit designs suited to their data architecture. Never hold a database transaction open while waiting for a user to complete step-up; after step-up, create a secure continuation request and re-evaluate policy before committing.

## 18. Test Matrix

| Test case | Expected result |
|---|---|
| Valid token, sufficient scope, user assigned, and resource in permitted state | Allow exact operation. |
| Valid token but missing scope | Deny before executing side effect. |
| Sufficient scope but user removed from approver group | Deny per current membership. |
| Unexpired token but account locked | Deny per current account status/policy. |
| Transaction exceeds threshold requiring step-up | Do not execute; require step-up authentication. |
| Step-up completed but `auth_time` too old | Deny or require reauthentication per policy. |
| `acr` not at an accepted level | Disallow sensitive operation. |
| Client sends forged `X-MFA: true` header | Ignore untrusted header; do not treat as step-up evidence. |
| Recipient/amount changed after user confirmation | Challenge no longer matches; require reconfirmation. |
| Resource changed state between policy check and commit | Transaction/version check detects and rejects. |
| PDP timeout | Do not execute side effect; fail-closed. |
| Two concurrent approve requests | Only one request transitions state per concurrency policy. |
| Retry with same idempotency key and payload | Do not execute transaction twice; return appropriate result. |
| Same idempotency key with different payload | Reject due to key conflict. |
| App-only workload not assigned resource/tenant | Deny even if API-level app permission is valid. |
| Batch containing permitted and unpermitted objects | Outcome follows published atomic/partial semantics; no leak of forbidden objects. |
| Permission revoked while background job waits to run | Job canceled/re-evaluated per policy; do not use old permissions indefinitely. |
| Audit log verified | Contains subject/action/resource/decision/policy version; no tokens or secrets. |

## 19. Implementation Checklist

- [ ] Every sensitive endpoint has an explicit action and dedicated policy.
- [ ] API validates access token, issuer, audience, expiration, and token profile.
- [ ] Scope/app permission is treated only as an initial functional permission.
- [ ] Principal, tenant, resource state, and relationships come from trusted sources.
- [ ] Permissions are checked at the API/server, never relying on hidden UI buttons or routes.
- [ ] Deny-by-default and fail-closed apply when policy is indeterminate.
- [ ] High-risk operations have explicit step-up criteria.
- [ ] `auth_time`, `acr`, `amr` are used only after validation and per agreed provider mapping.
- [ ] Transaction confirmation is bound to the exact recipient, amount, and business data.
- [ ] State is re-checked right before side effects; transactions/versions mitigate TOCTOU.
- [ ] Batch/export/background jobs have dedicated policies and semantics.
- [ ] Retries have proper idempotency; authorization is still checked on every request.
- [ ] Authorization caches have TTLs/invalidation matching sensitivity.
- [ ] Audit logs record decisions without logging tokens or secrets.
- [ ] Tests cover permission revocation, step-up, race conditions, PDP outages, and unexpired tokens with changed policies.

## 20. Key Takeaways

Checking permissions on every sensitive request means each request must be re-evaluated against the current principal, action, resource, and context. Access token and scope validation are only the first layer; the API must also check tenant, membership, ownership, resource state, limits, and business rules. For high-risk operations, step-up can be required via OIDC `max_age`, `acr_values`, or equivalent policies, but evidence must be verified and confirmation bound to the exact transaction. Re-check immediately before side effects to mitigate TOCTOU, use transactions/versioning, idempotency for retries, and fail-closed when policy is indeterminate. Never rely on UI hiding, stale claims in tokens, client-set headers, or overly long cached decisions. Maintain an audit trail sufficient for investigation without storing tokens/secrets.

## Reference Standards

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, Access Token Scope and authorization grants.
- RFC 6750 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*.
- RFC 7662 — *OAuth 2.0 Token Introspection*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OpenID Connect Core 1.0 — Authentication Request, `max_age`, `auth_time`, `acr`, and `amr`.
- OWASP API Security Top 10 — Broken Object Level Authorization and Broken Function Level Authorization.
- NIST SP 800-63B — Digital Identity Guidelines: Authentication and Authenticator Management.