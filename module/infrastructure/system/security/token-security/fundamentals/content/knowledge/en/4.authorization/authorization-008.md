# Time- and Context-Based Authorization

In systems using **access tokens** to call APIs, a valid token does not mean every operation ever granted to that token is permitted **at the current moment**. An employee with an approval scope may still only be allowed to approve during their shift; an API key may become active starting tomorrow; a configuration change may only be allowed from a device complying with security policy; or a money transfer may require fresh strong authentication because the transaction carries high risk.

**Time- or context-based authorization** means deciding access by combining identity and granted permissions with **time**, **resource state**, and **request context** at execution time. This is a necessary extension beyond authorization models checking only static roles or scopes, especially in OAuth 2.0/OpenID Connect (OIDC), JWTs, and opaque tokens.

## 1. From Static Permissions to Time- and Context-Based Permissions

Consider a `payment-api` service allowing users to approve payment orders. A user has an access token with scope `payments:approve`, issued by a trusted authorization server, unexpired, and intended for the right API. Yet the operation is valid only if:

1. The user belongs to the exact **unit/tenant** owning the payment order.
2. The order is still in `PENDING` status and within the user's approval limit.
3. The execution timestamp falls within the designated **approval window**.
4. If the amount exceeds a threshold, there is proof of **recent and sufficiently strong authentication** per policy.
5. The device or connection satisfies conditions trusted by the organization, if business rules require it.

Checking only the JWT signature and `scope` ignores conditions that can change hour by hour or per transaction. Therefore, distinguish:

| Mechanism | Question Answered | Example | Limitation |
| --- | --- | --- | --- |
| **RBAC** (Role-Based Access Control) | Which role does the subject hold? | `FINANCE_APPROVER` | A role does not tell whether the person is on shift or authorized for a specific transaction |
| **OAuth 2.0 Scope** | Which access scope was granted to the client/token? | `payments:approve` | Scope does not check amount, owner, time of day, or transaction state |
| **ABAC** (Attribute-Based Access Control) | Do attributes of subject, resource, action, and environment satisfy policy? | Matching tenant, limit, and time window | Requires trusted attribute sources and timely evaluation |
| **Context-aware authorization** | Do current conditions of the request permit it? | Managed device, recent auth, low risk | Dynamic context can be missing, stale, or spoofed |
| **Time-based authorization** | At which times is the permission effective? | 09:00 to 17:00 on business days | Requires time zone, timestamps, and an authoritative clock |

RBAC, scope, ABAC, and context are not mutually exclusive. A practical policy typically combines them all; **defaulting to deny** when a mandatory condition is unmet or unverifiable.

The decision can be expressed as a formula:

```text
allow(subject, action, resource, environment, now)
  = valid_access_token
    AND correct_issuer_and_audience
    AND required_scope
    AND authorized_subject_for_resource
    AND resource_state_is_valid
    AND inside_allowed_time_window(now)
    AND required_trusted_context_is_satisfied
```

Here `environment` is the set of trusted data at evaluation time, such as device attestation results, shift status, or transaction risk level. Each condition must identify its **data source**, the **component responsible for checking it**, and **behavior when data is unavailable**.

## 2. Trust Boundaries Among Client, Authorization Server, and Resource Server

In OAuth 2.0, three roles participate in access decisions:

| Component | Responsibility | Must Never Be Assumed |
| --- | --- | --- |
| **Client** | Obtain access tokens via permitted flows, store and present them when calling APIs | Cannot escalate privileges by sending `role=admin`, `shift=active`, or a client-asserted clock |
| **Authorization server (AS)** | Authenticate clients per client type; issue tokens with issuer, audience, scope, lifetime; manage renewal/revocation | Does not necessarily know the latest business state of every resource |
| **Resource server (RS)** | Verify tokens and **evaluate authorization for the action on the specific resource** | Never treat a valid token or matching scope as the final allow decision |

Example: the AS issued a token to an employee at 08:55, valid until 09:55. At 09:10, their approval permission is revoked or their shift changes. If the RS relies only on old claims inside the JWT, it may not know entitlements changed. The RS needs mechanisms to reflect changes appropriately: live entitlement lookups, introspection, denylists, short-lived tokens, or a combination.

**JWT** access tokens usually allow the RS to verify signature and claims without calling the AS on every request. **Opaque** access tokens can be verified via token introspection. Both still require enforcing **time- and context-based policies on the trusted side**. Token format never replaces business authorization.

```mermaid
sequenceDiagram
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant P as Policy/Attribute Service
    participant DB as Resource Database
    C->>RS: POST /payments/42/approve + access token
    RS->>RS: Verify JWT or prepare introspection
    opt Opaque token / verify state from AS
        RS->>AS: Introspection over protected channel
        AS-->>RS: active, scope, audience, subject...
    end
    RS->>DB: Read transaction, tenant, current state
    DB-->>RS: Resource data
    RS->>P: Evaluate subject, action, resource, now, trusted context
    P-->>RS: Allow / Deny + reason/validity bound
    alt Permitted and state still valid on update
        RS->>DB: Approve within transaction
        DB-->>RS: Updated
        RS-->>C: 200 OK
    else Fails policy
        RS-->>C: 403 Forbidden or appropriate error code
    end
```

The policy engine may live directly inside the RS or be a separate service. If split into **Policy Decision Point (PDP)** and **Policy Enforcement Point (PEP)**, the PEP must invoke/enforce PDP outcomes at the right time while protecting transport and context data. A PDP returning `allow` does not turn client-supplied inputs into trusted sources.

## 3. Distinguishing Token Lifetime From Permitted Action Time

Separate **technical token lifetime** from **business time windows**.

| Value / Info | Meaning | Verifier |
| --- | --- | --- |
| `iat` (JWT) | Timestamp when token was issued | RS/validator per token profile; does not prove permissions remain valid |
| `nbf` (JWT) | Token must not be accepted before this timestamp | RS verifies before trusting token |
| `exp` (JWT) | Token must not be accepted at or after expiration | RS verifies before processing request |
| `auth_time` (OIDC) | Timestamp when user authenticated at OpenID Provider | RP verifies in ID token; API only uses it when auth context is conveyed via a trusted mechanism |
| Policy `valid_from`, `valid_until` | Time interval when **business permissions** are active | RS/PDP from authoritative policy store |
| Shifts, maintenance windows, transaction cutoffs | Business calendar rules, usually in a specific time zone | RS/PDP using active schedule data |

Suppose a token has `nbf=08:00` and `exp=18:00`, while policy only allows approvals during **09:00–17:00**. The token is still valid at 17:30, yet the approval action **is not permitted**. Conversely, a schedule permitting approvals until 17:00 does not make a token that expired at 16:00 valid again.

For business time intervals, the standard convention is **[start, end)**:

```text
allowed_at(now) = (now >= valid_from) AND (now < valid_until)

Example:
valid_from  = 2026-11-23T09:00:00+07:00
valid_until = 2026-11-23T17:00:00+07:00

08:59:59 -> Deny
09:00:00 -> May Allow if all other conditions pass
16:59:59 -> May Allow
17:00:00 -> Deny
```

This rule prevents two consecutive schedules from both including the exact boundary timestamp. When storing timestamps in a database, normalize **absolute instants to `Instant`/UTC**, while attaching explicit time zones to **local calendar rules**.

### 3.1. Whose Clock Is Trusted?

**Never use the clock sent by a browser or mobile app** as the final decision source. Users can alter device clocks or tamper with request values. The RS/PDP must use a properly operated and synchronized server-side clock; in distributed systems, monitor clock skew across nodes.

Do not rely merely on client-side `new Date()` to determine "during working hours". Frontends can display helper cues to users, but the backend must **recompute the condition** during processing.

**Time zones and DST (Daylight Saving Time)** also matter. A rule like "09:00–17:00 business days in Hanoi" requires an explicit `ZoneId`, such as `Asia/Ho_Chi_Minh`; rules in regions observing DST must define how nonexistent or ambiguous times during clock transitions are handled. Never blindly add a fixed 24 hours to infer "same local time tomorrow" in DST regions.

### 3.2. Freshness of Authentication

A high-risk operation may require the user to have **re-authenticated within 5 minutes**. In OIDC, the RP can pass `max_age=300` in the authorization request and then check `auth_time` inside the **verified ID token**. A fresh ID token's `iat` does not substitute for `auth_time`: the OP can mint a new ID token from an older SSO session.

When an API needs recent authentication info, there must be an agreed-upon mechanism to **convey trusted authentication evidence** to RS authorization, such as profile-defined access token claims, introspection, or a trusted backend decision. **Never accept the client's ID token as an access token**, and never trust `auth_time` or `mfa=true` self-asserted in client headers/JSON.

## 4. Types of Context Commonly Affecting Authorization

Context is data describing the circumstances of a request. The trustworthiness of each attribute matters as much as its value.

| Context Type | Example | Trusted Source | Design Risk |
| --- | --- | --- | --- |
| **Subject** | User/service principal, tenant, groups, limits | Verified AS and/or current entitlement system | Stale claims, confusing user with client service |
| **Resource** | Owner, tenant, state, sensitivity label, amount | Resource-owning database/service | Trusting only client-sent ID/owner; IDOR/BOLA |
| **Time** | Business hours, delegation expiry, shift schedule, cutoff date | Server clock and authoritative calendar | Wrong time zone, stale cache, confusing `iat` with entitlement |
| **Authentication** | `auth_time`, assurance class `acr`, step-up outcome | OP/AS and protected backend session | Trusting client-claimed MFA, inferring assurance solely from `amr` strings |
| **Device posture** | Managed device, key attestation, config compliance | MDM/attestation system with verification and replay protection | Trusting user-agent, localStorage, or `trustedDevice=true` flag |
| **Network/location** | Connection via trusted channel, corporate IP range | Trusted network infrastructure/gateway and proper proxy setup | Trusting internet-supplied `X-Forwarded-For` or self-reported GPS |
| **Transaction risk** | Exceeds threshold, new recipient | Fraud/risk engine and real transaction data | Using expired or client-modifiable risk scores |
| **Relationships** | Team lead of owner, delegated representative | Authoritative HR/ACL/relationship graph | Revoked relationship still sitting in un-invalidated cache |

Client-provided context can still be **used as untrusted input**, such as a user-supplied location for computing suggestions. However, if an attribute governs access permission, source verification and freshness commensurate with risk are mandatory. For instance, policy can specify that `device_posture` is valid only when an attestation result is signed, bound to the device/request, and unexpired.

A good policy explicitly states **who is authoritative for stating truth about each attribute**. For example, a user agent does not prove a managed device; `X-Forwarded-For` is trustworthy only when overwritten by a proxy inside a configured trust boundary with direct access to the RS blocked.

## 5. Designing a Time- and Context-Based Policy

Suppose an expense approval feature has these rules:

- Caller needs an access token from `https://auth.example.test`, intended for `payments-api`, with scope `payments:approve`.
- Approver must be authorized in the transaction's tenant, cannot self-approve their own request, and must stay within their approval limit.
- Transaction must be in `PENDING` status.
- Only allowed from 09:00 to before 17:00, Monday through Friday in `Asia/Ho_Chi_Minh`, excluding company holidays.
- For amounts above 100 million VND, require the assurance agreed upon with the OP and authentication no older than 300 seconds.

These requirements can be expressed in an illustrative policy, **not a specific framework's configuration format**:

```yaml
action: payments.approve
token:
  issuer: https://auth.example.test
  audience: payments-api
  required_scope: payments:approve
subject:
  same_tenant_as_resource: true
  cannot_approve_own_request: true
  enforce_current_approval_limit: true
resource:
  required_status: PENDING
time:
  timezone: Asia/Ho_Chi_Minh
  weekdays: [MON, TUE, WED, THU, FRI]
  local_window: "[09:00, 17:00)"
  exclude_company_holidays: true
step_up:
  if_amount_greater_than_vnd: 100000000
  required_acr: "urn:example:assurance:strong"
  max_authentication_age_seconds: 300
on_missing_required_context: DENY
```

Separating policy configuration from code can aid auditing and updates, yet still requires **versioning, policy ownership, change-approval workflows, and consistent distribution**. A mistaken hour or threshold change affects the entire system; never let clients submit arbitrary policies.

### 5.1. Processing Order at the Resource Server

A successful request passes through these condition layers:

1. **Authenticate token**: extract bearer token from a protected channel; verify issuer, audience, JWT signature/key or introspection, `exp`/`nbf`, token type, and mTLS/DPoP bindings if applicable.
2. **Basic scope check**: token must hold scopes appropriate for the API/action. Scope is necessary, not sufficient.
3. **Fetch actual resource data**: query the record and owner/tenant/state by requested ID; never take authorization attributes from client JSON.
4. **Fetch trusted context**: server clock, shift schedule, limits, current entitlement status, assurance/step-up if business rules require.
5. **Evaluate policy**: combine all conditions; fail closed whenever mandatory evidence is missing.
6. **Execute controlled action**: for state-mutating operations, handle concurrent state transitions inside a transaction or conditional update, preventing authorization over stale data.
7. **Selective audit logging**: record decision, reason, resource, timestamp, policy version; never log raw bearer/refresh/ID tokens.

Ordering can be optimized to avoid unnecessary queries, yet **required conditions must never be skipped** when the request executes.

## 6. Java Example: Enforcing Time Window, Tenant, and State

Assume the resource server uses a security library that verifies the access token and returns a `VerifiedAccessToken` object. The code below is **Java-like pseudocode** illustrating the decision flow; classes `VerifiedAccessToken`, `Payment`, and `Response` are hypothetical interfaces/objects.

```java
Response approvePayment(String bearerToken, String paymentId) {
    // Must be an access token with right issuer/audience, unexpired, and matching
    // sender-constrained bindings if the token uses mTLS/DPoP.
    VerifiedAccessToken token = tokenVerifier.verify(
        bearerToken,
        "https://auth.example.test",
        "payments-api"
    );
    if (!token.hasScope("payments:approve")) {
        return forbidden("Missing scope");
    }

    // Read and lock the resource in a transaction; never trust client-sent
    // tenantId, ownerId, amount, or status.
    return transaction.run(() -> {
        Payment payment = paymentRepository.lockById(paymentId);
        if (payment == null) {
            return notFound();
        }

        if (!token.tenantId().equals(payment.tenantId())) {
            return forbidden("Wrong tenant");
        }
        if (!accessPolicy.isCurrentApprover(token.subject(), payment)) {
            return forbidden("No approval permission");
        }
        if (payment.requesterId().equals(token.subject())
                || !payment.status().equals("PENDING")) {
            return forbidden("Transaction conditions not met");
        }

        // Clock is server-injected; never use clientTime.
        Instant now = clock.instant();
        ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
        ZonedDateTime local = now.atZone(businessZone);
        DayOfWeek weekday = local.getDayOfWeek();
        LocalTime localTime = local.toLocalTime();

        boolean workingDay = weekday != DayOfWeek.SATURDAY
                && weekday != DayOfWeek.SUNDAY
                && !companyCalendar.isHoliday(local.toLocalDate());
        boolean workingHours = !localTime.isBefore(LocalTime.of(9, 0))
                && localTime.isBefore(LocalTime.of(17, 0));

        if (!workingDay || !workingHours) {
            return forbidden("Outside approval window");
        }

        if (!approvalLimits.canApprove(token.subject(), payment.amount())) {
            return forbidden("Exceeds approval limit");
        }

        if (payment.amount().compareTo(new BigDecimal("100000000")) > 0
                && !assurancePolicy.isSatisfied(
                    token.subject(), payment.id(), now,
                    "urn:example:assurance:strong", Duration.ofMinutes(5))) {
            return stepUpRequired(); // Per integrated protocol/UX
        }

        payment.approve(token.subject(), now);
        paymentRepository.save(payment);
        return ok();
    });
}
```

Key points to note:

- `tokenVerifier.verify` must use standard libraries and configuration; the illustration does not define manual JWT parsing. The RS must distinguish **401** when unauthenticated/invalid token from **403** when authenticated but lacking permission; hiding resources with 404 is a separate policy decision.
- `companyCalendar`, `accessPolicy`, and `approvalLimits` require authoritative data sources. `assurancePolicy` receives step-up evidence from a **trusted server-side flow**, not a browser-submitted flag.
- Transactions with locking/status updates prevent two approvers from acting on the same stale record. In practice, define the effective decision timestamp and how transactions spanning across 17:00 are handled.
- If policy requires "must still be within the time window **at commit time**", place the time check close enough to the effective write (or enforce constraints at the database layer) and define behavior for long-queued transactions. A check upon API entry does not ensure commit finishes before closing time.
- The example assumes the token represents a user. `client_credentials` tokens typically represent clients/services; apply dedicated policies instead of assuming `sub` is always a user ID.

### 6.1. Why Relying Solely on JWT Timestamps Is Not Enough

Suppose the AS issues a JWT with `exp` at 18:00. If an employee's shift ends early at 15:00, data inside the token may not reflect that change. Passing the `exp` check only proves the token **has not expired**; it does not prove the employee is still on shift or still holds the assignment.

Conversely, if policy allows from 09:00 while the token has `nbf` of 10:00, the token **cannot be used yet** between 09:00 and 10:00 even though the shift has started. Token constraints and business constraints always apply simultaneously.

## 7. Fast-Changing Context: Caching, Revocation, and Policy Synchronization

Time-based context is **live data**. If the RS caches an `allow` decision from 16:59:50 for 5 minutes, it could allow requests past 17:00, violating policy.

For cacheable decisions, cache lifetime must not exceed **when a condition is about to change**, for example:

```text
decision_cache_ttl <= min(
    token_remaining_lifetime,
    time_until_next_policy_window_boundary,
    trusted_attribute_validity,
    configured_max_decision_cache_age
)
```

This is an illustrative bound; if rights can be abruptly revoked, **invalidation**, live entitlement lookups, or skipping decision caching for high-risk actions is also needed. Cache keys must include all inputs affecting the outcome: principal, tenant, action, resource, policy state/version, and relevant context. **Never cache `allow` keyed solely on token or URL** when per-transaction data varies.

Distinguish the mechanisms:

| Mechanism | What Can It Help With? | What Does It Not Solve by Itself? |
| --- | --- | --- |
| **Short-lived JWT access token** | Shrinks window accepting stale claims | Rights can be revoked before `exp`; unaware of resource state |
| **Opaque token + introspection** | RS can query AS for token's active status | AS does not necessarily know business schedules or transaction owners |
| **Revocation/denylist** | Blocks specific compromised or disallowed tokens | Does not replace tenant, amount, and shift checks |
| **Policy/attribute service** | Supplies current entitlements, schedules, state | Quality depends on data sources, TTL, and outage handling |
| **Versioning and event invalidation** | Shortens lifetime of stale policy/attribute data | Not guaranteed instantaneous if events are delayed or dropped |

When a mandatory context source is unavailable, the system needs an explicit failure policy: for sensitive operations, **never turn timeouts into `allow`**. Return a temporary failure when data is insufficient to decide rather than conflating "missing data" with "user lacks permission". Regardless of HTTP status choice, execution must fail closed.

## 8. TOCTOU: Time of Check Differs From Time of Use

**TOCTOU** (*Time-of-check to time-of-use*) occurs when a condition is checked at time A, yet changes before the operation executes at time B.

Example:

```text
16:59:59.900  RS checks "within approval hours" -> Allow
17:00:00.020  Transaction delayed; shift ends
17:00:00.300  RS writes "APPROVED" even though policy requires before 17:00
```

Before processing, specify **which timestamp is the effective decision point**: request receipt, transaction start, state transition, or commit. Financial and governance systems often need checks close to the effective execution point and record that timestamp in audits.

Mitigations:

1. For concurrent resource states, use **transactions, row locks, optimistic locking**, or conditional updates (`WHERE status = 'PENDING' AND version = ?`).
2. For time checks, evaluate close to commit per business rules; consider enforcing time checks in the same layer making the mutation or capturing the decision timestamp inside the transaction.
3. If policies or shift info can change mid-transaction, specify re-validation/version pinning or rejecting requests stalled too long.
4. For asynchronous operations, **never treat an `allow` decision at enqueue time as permanent permission**. Workers must re-evaluate policy/authorization when executing, or use a narrowly scoped, time-bound delegation per design.

An accurate check at an API gateway is insufficient if a backend processes a queue hours later. Clearly separate **permitted to request** from **permitted to execute**.

## 9. Context and Step-Up Authentication

**Step-up authentication** typically appears when permissions depend on transaction sensitivity and authentication assurance level. Example:

- View payment history: scope `payments:read` and account rights suffice.
- Approve under 100 million VND: in addition to base rights, requires matching shift.
- Approve over 100 million VND: in addition to the above, requires strong authentication **fresh** within 5 minutes.

In OIDC, the OP can issue an ID token containing:

- `auth_time`: when the user authenticated;
- `acr`: Authentication Context Class Reference per OP–client contract;
- `amr`: Authentication Methods References recorded.

Applications can request `max_age`, `acr_values` in the OIDC flow and then **verify the actual outcome**; requesting an ACR does not guarantee the OP satisfied it. `acr` and `amr` must be interpreted per OP contract, never assuming "strong" solely from string names.

To use assurance in API authorization, client and AS/RS must have a mechanism binding verified evidence to the exact user, client, session, and action; such as profile-defined access token claims carrying trusted context or verified introspection responses. Never send the RP's ID token directly to the RS in place of an access token.

If the RS decides the current token level is insufficient, an appropriately integrated system can return a **step-up challenge** per supported protocol (e.g., RFC 9470), rather than inventing a trusted client-set header. After step-up, the RS must still verify **scope, audience, tenant, resource state, and time window**; strong authentication does not by itself grant business permissions.

## 10. Preventing Context and Token Abuse

| Flaw | Consequence | Mitigation |
| --- | --- | --- |
| Trusting frontend-sent `now`, `timezone` | Client bypasses restricted hours by editing request | Use server time; apply business-configured time zone rules |
| Trusting `tenantId`, `ownerId` from body | Read/edit another tenant's resources (BOLA/IDOR) | Read actual resource attributes and compare to verified principal |
| Treating unexpired `exp` as sufficient permission | Continues allowing after schedule/role change | Dynamic policy evaluation and revocation/sync mechanisms |
| Caching `allow` too long | Stale decisions outlive closing time or revocation | Bound TTL to policy boundaries, invalidation, skip cache on sensitive ops |
| Using `iat` to prove recent MFA | Fresh token yet underlying authentication may be old | Use `auth_time` from verified OIDC context |
| Trusting client-asserted `X-Forwarded-For` or GPS | Spoofs permitted location/network range | Establish proxy trust boundaries, authoritative location, and attestation |
| Assuming `amr=["pwd","otp"]` meets every assurance level | Methods may not satisfy risk policy | Agree on `acr`/assurance meanings; verify step-up result |
| Using ID token or wrong-`aud` access token | Token meant for another system misused | Verify token type, issuer, audience at each RS |
| Stolen bearer token replayed before `exp` | Attacker abuses active permissions | HTTPS, short-lived tokens, storage protection, revocation, sender-constrained tokens as needed |
| Checking policy hours before async execution | Data/time changes before execution | Re-evaluate at execution time or constrain delegation specifically |
| Not logging denial reasons | Hard to spot broken policies or anomalous access | Audit decision, timestamp, context source, policy version; never log raw tokens |

**Bearer** tokens can be used by anyone holding them within accepted conditions. For high risk, consider **DPoP or mTLS** to bind tokens to the user's key and defeat basic token replay. However, these mechanisms **do not replace** context, scope, and resource permission checks.

## 11. Designing Tests for Time-Based Authorization

Tests should cover **time boundaries, context sources, and concurrent changes**, not merely happy paths.

| Test Case | Input / Assumption | Expected Outcome |
| --- | --- | --- |
| Shift start | 09:00:00, business day, all other conditions met | Allow |
| Just before shift | 08:59:59.999 | Deny |
| Just before end | 16:59:59.999 | Allow if other conditions pass |
| Exact end time | 17:00:00 | Deny |
| Weekend / holiday | 10:00 Saturday or configured holiday | Deny |
| Expired token | `now >= exp` even during shift | 401 or invalid token error per protocol |
| Token before `nbf` | `now < nbf` even during shift | Reject token |
| Permission revoked mid-shift | Unexpired token, yet current entitlement revoked | Deny per updated policy |
| Wrong tenant | Right scope, transaction belongs to another tenant | Deny |
| Object changed state | Transaction no longer `PENDING` | Deny |
| Critical context missing | Shift-checking service unresponsive | Do not execute; defined safe error |
| Only stale auth evidence | Sufficient ACR, yet `auth_time` past threshold | Require step-up or deny |
| Client spoofs time/IP | Payload contains fake `now` and self-asserted `X-Forwarded-For` | Decision unchanged because input is untrusted |
| Cache across time boundary | `allow` cached at 16:59:59, request at 17:00 | Deny |
| Concurrent request race | Two simultaneous approvals on one `PENDING` transaction | At most one valid state transition |
| Delayed queue processing | Job enqueued during shift, executes after closing | Evaluated per policy at execution time, not auto-allowed |
| Differing time zones | Server in UTC, business uses `Asia/Ho_Chi_Minh` | Consistent results in business time zone |

In tests, **inject a fixed `Clock`** to verify exact boundaries; never rely on wall-clock time and `sleep`. Also test DST transitions in regions with clock shifts, delegations spanning midnight, holiday rules, clock skew, and policy update propagation latency. For critical actions, audit logs must contain enough data to explain *why* `allow`/`deny` happened at that timestamp.

## 12. Checklist for Applying in Token Security Systems

Before deploying time- or context-based authorization to production, confirm:

1. **Policy definition:** Subject, action, resource, environment, and each condition are explicit, with transparent precedence or combining rules.
2. **Token verification:** RS validates issuer, audience, expiration, token type, scope, and sender bindings if any; never accepts ID tokens as access tokens.
3. **Context sources:** Each attribute has an authoritative source, freshness requirement, and missing-data handling plan. Never trust client-asserted time, permissions, or posture.
4. **Time zones:** Specify `ZoneId`, interval bounds, holidays, and overnight/DST calendar rules; use server clock.
5. **Resource permissions:** Always verify owner, tenant, limits, and current state alongside scope.
6. **Authentication freshness:** For high-risk actions, enforce assurance and `auth_time` policies from trusted OIDC sources; distinguish token issuance time.
7. **Revocation/updates:** Define acceptable latency when roles, shifts, or policies change; cap cache TTL to when conditions expire.
8. **Race and replay prevention:** Control TOCTOU, concurrent updates, token/transaction replay per risk; re-evaluate rights when running async jobs.
9. **Auditing and testing:** Log decisions with timestamps, policy versions, and reasons; test time boundaries, tenants, missing context, and revocation scenarios.

## Summary

**Time- or context-based authorization** requires the resource server (or trusted policy engine) to evaluate permissions **when the action executes**, based on a valid token **and** current attributes of the subject, resource, time, and environment. Claims `exp`/`nbf` bound token usability lifetime; they do not replace business time windows, resource state, or revocation policies. Making sound decisions in OAuth 2.0/OIDC requires verifying issuer/audience/scope, using authoritative context sources, handling caching and TOCTOU, and combining step-up authentication when needed without confusing strong authentication with permission to act.

**Further Reading:** RFC 6749 (OAuth 2.0), RFC 6750 (Bearer Token Usage), RFC 7662 (Token Introspection), RFC 7009 (Token Revocation), RFC 8725 (JWT Best Current Practices), RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens), RFC 9700 (OAuth 2.0 Security Best Current Practice), RFC 9470 (OAuth 2.0 Step Up Authentication Challenge Protocol), OpenID Connect Core, and NIST SP 800-162 (Guide to Attribute Based Access Control).
