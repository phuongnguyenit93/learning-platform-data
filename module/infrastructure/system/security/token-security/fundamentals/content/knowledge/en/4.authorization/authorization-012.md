# Auditing Authorization Decisions

An employee is validly authenticated and holds an access token with scope `orders.read`. They attempt to read an order belonging to another tenant, and the API denies the request. Weeks later, the security team must answer: **who attempted access, when, which resource, which policy did the system apply, and why was it denied?** Logging only `GET /orders/42 403` lacks sufficient data to explain an authorization decision. Conversely, writing raw JWTs into logs for investigation can turn the logs themselves into a credential leak.

This lesson belongs to the **Authorization** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. The focus is designing *authorization decision audits* for OAuth 2.0/OpenID Connect (OIDC) token security systems: tracing trusted sources of principals, claims, scopes, audiences, policies, and accessed objects; while protecting evidence against tampering or misuse for token theft/replay.

## 1. What Is Authorization Decision Auditing?

**Authorization** answers: "Is this subject permitted to perform **this action** on **this resource**, in **the current context**?". **Authorization auditing** records a structured entry capturing **the process and outcome of that decision**, sufficient to reconstruct why the system permitted or denied access.

Distinguish event types that frequently sit side by side in systems:

| Event Type | What It Describes | Example |
|---|---|---|
| **Authentication event** | Whether authenticating the principal/credential succeeded. | Expired JWT; OIDC client successfully verified ID token. |
| **Authorization decision event** | What the authenticated principal was permitted to do on which resource. | `DENY` due to missing `orders.write`; `PERMIT` per owner policy. |
| **Enforcement event** | How the enforcement point blocked or honored the decision. | API returns `403`; PEP forwards request to service. |
| **Business action event** | Whether the operation, once permitted, actually succeeded. | Order updated; transaction failed due to data conflict. |
| **Administrative policy change** | Who modified policies, roles, permission relations, and effective time. | Admin removed `orders.approve` from group. |

A **`PERMIT` record does not prove the operation succeeded**: a database failure or transaction rollback may still happen afterward. Similarly, a `DENY` record does not necessarily prove the user entered a wrong password: they may have authenticated successfully yet lacked permission. Therefore, correlate event types via `trace_id`, `request_id`, or `decision_id` as appropriate.

## 2. Where Does Decision Auditing Sit in the Architecture?

In an access control architecture, useful roles include:

- **PEP (Policy Enforcement Point):** receives requests and enforces outcomes, such as an API gateway, servlet filter, or service method. The PEP must halt execution when the decision is deny.
- **PDP (Policy Decision Point):** evaluates rules to return `PERMIT`, `DENY`, or additional statuses if the policy model supports them.
- **PIP (Policy Information Point):** supplies data to the PDP, such as current entitlements, ownership relations, tenant, and order state.
- **PAP (Policy Administration Point):** manages, modifies, and versions policies. Not all systems deploy PAP/PIP as separate services.
- **Audit collector / audit sink:** ingests normalized events and delivers them to a protected audit store.

```mermaid
sequenceDiagram
    autonumber
    actor C as Client
    participant PEP as API / PEP
    participant V as Token validator
    participant PDP as Policy evaluator / PDP
    participant PIP as Entitlement data / PIP
    participant AUD as Audit sink
    participant S as Business service
    C->>PEP: GET /orders/42 + access token
    PEP->>V: Verify token and build trusted principal
    V-->>PEP: Verified principal, issuer, audience, scope
    PEP->>PDP: subject + action + resource + context
    PDP->>PIP: Query owner, tenant, role, and current policy
    PIP-->>PDP: Required attributes
    PDP-->>PEP: DENY, policyId, reasonCode
    PEP->>AUD: AuthorizationDecisionRecorded
    PEP-->>C: 403 Forbidden (or 404 per policy)
    Note over PEP,S: Execute operation only when PERMIT and checks remain valid
```

With JWTs, the **resource server** must verify signature/algorithm, trusted issuer, audience, expiration, and token type before trusting claims for the PDP. With **opaque access tokens**, the resource server can obtain verified status and metadata via authorization server introspection. **Never** construct audits from unverified headers sent by the client or freshly decoded but unverified JWT payloads.

## 3. Defining the "Audit Unit": A Specific Decision

An authorization decision can be described by this tuple of information:

\[
\text{Decision} = f(\text{subject}, \text{action}, \text{resource}, \text{context}, \text{policy version})
\]

Where:

- **Subject:** verified principal, which may be a user, service account, or OAuth 2.0 client; the `(iss, sub)` pair is often critical when multiple issuers exist.
- **Action:** business-meaningful operation such as `orders.read`, `orders.approve`, `refund.issue`; not merely the HTTP method.
- **Resource:** type and identifier of the target resource, such as order `order-42`, along with tenant or required management scope.
- **Context:** timestamp, calling system, resource state, session conditions, authentication assurance level when applicable, and other trusted attributes.
- **Policy version:** version or fingerprint of the rule set/ACL used at decision time.

### Decision Outcome and Enforcement Outcome Are Not Synonymous

Policy engines may return simply `allow/deny`, or also distinguish `INDETERMINATE` (unable to evaluate due to error/missing data) and `NOT_APPLICABLE` (no matching rule). If the engine supports these states, **log the exact original outcome** along with how the PEP handled it. Systems should follow a *fail-closed* principle: without sufficient basis to grant access, **never treat evaluation errors as `PERMIT`**.

| PDP Decision | Meaning | Typically Appropriate Enforcement |
|---|---|---|
| `PERMIT` | Current policy permits under checked conditions. | Proceed with execution, provided required conditions and checks remain valid. |
| `DENY` | Policy intentionally denies access. | Block request, record reason code. |
| `INDETERMINATE` | Unable to evaluate reliably, e.g., policy engine or attribute source failed. | Block per fail-safe policy; distinguish system error in audit. |
| `NOT_APPLICABLE` | No applicable rule exists (if the engine uses this outcome). | Handle per default-deny or defined combining policy, and record outcome. |

Do not lump everything into an `access denied` message, as that makes it hard to distinguish **unauthorized behavior** from **failures preventing the system from deciding**.

## 4. Designing the Audit Event Schema

An event should be **structured, searchable, carry stable reason codes, and contain no secrets**. Field groups can be designed as follows:

| Group | Suggested Fields | Purpose |
|---|---|---|
| Event identity | `event_id`, `schema_version`, `decision_id`, `trace_id`, `request_id` | Deduplication and correlation across API, PDP, service, and audit store. |
| Time and origin | `occurred_at`, `recorded_at`, `service`, `environment`, `instance_id` if needed | Trace timing and originating component; use UTC and synchronized clocks. |
| Trusted principal | `principal_type`, `issuer`, `subject_ref`, `client_id`, `tenant_ref` | Identify verified user, service, or client; do not rely on display names. |
| Credential/token | `token_type`, `token_validation`, `audience`, `scope`, optional `token_ref` | Explain token constraints checked by the system; `token_ref` must never be the raw token. |
| Request | `action`, `resource_type`, `resource_ref`, `target_tenant_ref` | Record what the caller attempted to do on which resource. |
| Policy | `policy_id`, `policy_version`, `decision`, `reason_code` | Identify which rule and reason led to the conclusion. |
| Enforcement | `enforcement_result`, `http_status`, `obligations` if any | Verify PEP blocked/allowed matching the decision; do not confuse with business outcome. |

**Not every field is required for every event type.** Data must align with risk and audit requirements. For example, if no token was present (unauthenticated request), `issuer`/`subject_ref` may be absent and the event should be `AUTHENTICATION_REJECTED` rather than inventing a synthetic principal.

### Meaning of `reason_code`

Select a countable, statistical set of reason codes, for example:

| Code | Explanation | Typical Decision |
|---|---|---|
| `OWNER_MATCH` | Subject is allowed to act on an owned record. | `PERMIT` |
| `APPROVER_ROLE_MATCH` | Holds valid approver role for the task. | `PERMIT` |
| `MISSING_SCOPE` | Valid token lacks required scope. | `DENY` |
| `CROSS_TENANT` | Resource lies outside permitted tenant/scope. | `DENY` |
| `RESOURCE_POLICY_DENIED` | Resource-state rule blocks the action. | `DENY` |
| `ATTRIBUTE_LOOKUP_FAILED` | Failed to retrieve attribute data needed to decide. | `INDETERMINATE` |
| `NO_MATCHING_POLICY` | No matching policy per engine model. | `NOT_APPLICABLE` or combined outcome per policy. |

Reason codes are an **internal contract**: names in the table are examples, not standard OAuth/OIDC enums. Never log raw exception messages or secret data in `reason_code`.

## 5. JSON Record Examples: Denial and Permit

Event denying a cross-tenant order read (synthetic values, no real token):

```json
{
  "event_type": "AUTHORIZATION_DECISION",
  "schema_version": "1.0",
  "event_id": "evt-a1f0",
  "decision_id": "dec-8e31",
  "occurred_at": "2026-11-23T01:50:00Z",
  "service": "orders-api",
  "environment": "production",
  "trace_id": "trace-f41a",
  "principal": {
    "type": "user",
    "issuer": "https://id.example.test",
    "subject_ref": "user-an",
    "client_id": "orders-web",
    "tenant_ref": "tenant-a"
  },
  "credential": {
    "type": "access_token",
    "validation": "VERIFIED",
    "audience": ["orders-api"],
    "scopes": ["orders.read"]
  },
  "request": {
    "action": "orders.read",
    "resource_type": "order",
    "resource_ref": "order-42",
    "target_tenant_ref": "tenant-b"
  },
  "policy": {
    "id": "orders.tenant-boundary",
    "version": "v7",
    "decision": "DENY",
    "reason_code": "CROSS_TENANT"
  },
  "enforcement": {
    "result": "BLOCKED",
    "http_status": 403
  }
}
```

In the same system, an allowed event can be shown shortened to highlight the difference:

```json
{
  "event_type": "AUTHORIZATION_DECISION",
  "event_id": "evt-b9e2",
  "decision_id": "dec-11c0",
  "trace_id": "trace-f41b",
  "principal": { "issuer": "https://id.example.test", "subject_ref": "user-an" },
  "request": { "action": "orders.read", "resource_type": "order", "resource_ref": "order-10" },
  "policy": { "id": "orders.owner-read", "version": "v7", "decision": "PERMIT", "reason_code": "OWNER_MATCH" },
  "enforcement": { "result": "PROCEEDED" }
}
```

The second event is solely an **abbreviated illustrative excerpt**, not permission to omit timestamp/origin fields in a production schema. If updating the order subsequently fails due to a database error, emit a separate **business action event** linked via `trace_id` or `decision_id`.

If policy intentionally returns `404 Not Found` to avoid disclosing another tenant's resource, the internal record should still keep `DENY` and `CROSS_TENANT`; `http_status` is then `404`. Never alter the true decision merely to make logs match the HTTP status shown to the client.

## 6. What Data Must Never Enter Logs?

Audits must suffice for investigations while **never turning log storage into a credential or unnecessary PII store**.

- **Never log raw access tokens, refresh tokens, ID tokens, authorization codes, client secrets, session cookies, or `Authorization` headers.** These artifacts can be replayed; leaked refresh tokens allow minting new tokens if unblocked.
- **Never routinely log full JWT payloads.** Claims can contain emails, addresses, and sensitive attributes. Extract only verified fields genuinely needed for auditing; internal identifiers or pseudonyms may be used.
- **Avoid logging raw `jti` or widely correlatable credential identifiers.** If tracking token replay is needed, consider a `token_ref` computed via **HMAC with a protected secret key** over an appropriate token identifier so related events correlate without exposing the token. Plain hashing of low-entropy tokens may offer insufficient protection; require explicit classification and key management.
- **Never trust unverified request inputs** like `X-User-Id`, `X-Tenant-Id`, trace headers, or URL parameters as authoritative principal sources. If they must be logged, mark them as untrusted input and bound length/escape to prevent log injection.
- **Never log business record contents** when audits only require identifiers and decision reasons. Whether to retain IP addresses, user-agents, location, or other fields depends on risk, privacy, and applicable retention regulations.

**The proper source for `issuer`, `subject_ref`, `scopes`, and `audience`** is the authentication context verified by the API against a trusted issuer (or authenticated introspection with the AS). For a service account obtaining a token via `client_credentials`, `subject_ref` may be the client/service identifier; never label it an end user.

In delegation/on-behalf-of models, explicitly log the **acting actor** and the **represented subject** when the token profile and policy distinguish them, instead of a vague `user` field. Leave unsupported fields blank rather than guessing.

## 7. How Token Validation and Auditing Relate

Auditing does not replace **token validation**. It records the decision after trust preconditions have been verified:

| Scenario | Handling | Appropriate Audit Info |
|---|---|---|
| Missing bearer token at an API requiring auth. | Usually return `401`. | `AUTHENTICATION_REJECTED` / `MISSING_CREDENTIAL`; do not invent a fake `sub`. |
| JWT with bad signature, untrusted `iss`, wrong `aud`, expired, or ID token sent to wrong API. | Usually return `401`. | Record verification failure category safely; never log raw token. |
| Opaque token introspection returns `active: false`. | Reject credential. | Log rejected authentication event; limit untrusted metadata. |
| Valid access token lacking `orders.write`. | Usually return `403`; OAuth Bearer may return `insufficient_scope`. | `AUTHORIZATION_DECISION`, `DENY`, `MISSING_SCOPE`. |
| Valid token with scope, yet resource belongs to another tenant. | Return `403` or `404` per policy. | `DENY`, `CROSS_TENANT`, referencing checked resource/policy. |
| Valid token, sufficient scope, sufficient record permission. | Proceed with operation. | `PERMIT`, policy/version, and enforcement; log business outcome separately if needed. |

Bearer access tokens are **credentials anyone holding them can present** unless sender-constrained. A `PERMIT` audit for principal `user-an` indicates the system accepted a credential tied to that subject; **it does not by itself prove An personally triggered the request**. When investigating suspected token theft, correlate authentication data, device/session info, safe `token_ref`, anomaly detection, and sender-constrained mechanisms like DPoP/mTLS if deployed.

### Tokens and Entitlements May Have Changed

Example: at 09:00 an access token was issued with `orders.approve`; at 09:05 the role was revoked, yet the JWT remains valid until 09:15. If the API uses only static claims, a `PERMIT` decision at 09:07 still reflects the **issuance-time entitlement snapshot**, not the current ACL.

To investigate accurately, audits should distinguish **token scopes**, **roles/permission relations fetched from PIP**, **policy version**, and evaluation time. When using introspection/denylists or permission caches, understand how long cached data can linger. Revoking a refresh token does not by default immediately invalidate already-issued JWT access tokens.

## 8. Auditing at Decision Points and Enforcement Points

Conceptually, a Java service can implement this as:

```java
// Pseudocode: VerifiedPrincipal, AuthorizationRequest, Decision,
// PolicyEngine, and AuditSink are application abstractions.
public Decision authorizeAndAudit(
        VerifiedPrincipal principal,
        AuthorizationRequest request) {

    // principal was built from a verified access token/session.
    Decision decision = policyEngine.evaluate(principal, request);

    auditSink.record(AuthorizationAuditEvent.fromVerifiedContext(
        principal,
        request.safeResourceReference(),
        request.action(),
        decision.policyId(),
        decision.policyVersion(),
        decision.outcome(),
        decision.reasonCode()
    ));

    if (!decision.isPermit()) {
        throw new AccessDeniedException("Access denied");
    }

    return decision;
}
```

This is **pseudocode illustrating an integration pattern**, not a standalone compilable Spring Security class. Objects are named to clarify responsibilities. In Spring Security, hooks in HTTP/method security, `AuthorizationManager`, interceptors, or authorization events can capture decisions; verify whether the configuration and version emit events for **both `PERMIT` and `DENY`**, as not all defaults emit both completely.

For production, three additional concerns must be handled:

1. **Exception paths:** policy engine timeouts or attribute lookup errors must normalize into `INDETERMINATE`/evaluation-error events, never defaulting to `PERMIT` and never disappearing without trace.
2. **Execution may lag behind decision:** if owner/tenant/resource state changes, check permissions at time of use or combine conditions into queries/transactions to limit *time-of-check/time-of-use (TOCTOU)* bugs.
3. **Audit durability:** `auditSink.record(...)` can fail or only buffer in memory. For high-risk actions, architecture must decide whether durable recording is mandatory prior to execution (*fail closed* if audit write fails) or use an outbox/guaranteed delivery; never assume a log call equals durable evidence.

Across different enforcement points (gateway, service, database policy), multiple events may fire. Attaching `decision_id`, `policy_id`, and `enforcement_point` identifies **decisions specific to each layer**, avoiding mistaking multiple events for separate independent accesses.

## 9. Retention, Integrity, and Investigability

For audits to hold forensic and operational value, protect **transport, storage, access permissions, and modification history**.

| Goal | Design Control | Risk If Missing |
|---|---|---|
| **Integrity** | Append-only or WORM storage as required; delete/edit restrictions, signing or hash-chaining event batches where appropriate. | Attackers alter/delete evidence after unauthorized access. |
| **Durability** | Durable queues/outbox, bounded retries, dead-letter queues, and missing-event reconciliation. | API returns success while audit silently drops. |
| **Uniqueness** | Non-duplicate `event_id`; idempotent consumers on retry. | Duplicate statistics, inflated `DENY` counts. |
| **Ordering** | UTC timestamps, clock synchronization, `occurred_at` and `recorded_at` where needed. | Unable to sequence cross-service decisions accurately. |
| **Confidentiality** | Encryption in transit/at rest, strict RBAC for log readers, masking/pseudonymizing sensitive data. | Audit store becomes a credential/PII leak vector. |
| **Retention policy** | Retention windows by event classification, risk, and legal requirements; proper purge/anonymization workflows. | Retained too long beyond investigation need or fails retrieval mandates. |
| **Audit pipeline monitoring** | Alerts on stopped collectors, queue backlogs, schema errors, and sudden deny-rate spikes. | Loss of incident visibility because the audit mechanism itself broke. |

**Do not assume every system must retain logs forever.** Retention durations and granularity must be approved based on business, security, and privacy requirements. For highly sensitive actions like disbursements, admin privilege edits, or bulk exports, higher audit standards can apply than for reading public info.

Never grant business services unrestricted permission to delete or alter history they themselves generated. Also restrict audit viewers from reading underlying user payload contents unless needed.

## 10. Investigating an Incident Using Decision Records

Suppose the system detects 200 `DENY/CROSS_TENANT` events from the same `client_id` within 3 minutes. A sound investigation workflow:

1. Filter events by time window, `service`, `decision`, `reason_code`, and `client_id`; distinguish event count from unique request count using `decision_id`/`trace_id` to avoid double-counting retries.
2. Group by `(issuer, subject_ref)`, `tenant_ref`, and `resource_type`; determine whether one principal is probing many `resource_ref`s or multiple principals are involved.
3. Cross-check `policy_id`/`policy_version`, entitlement change events, and deployment versions to see if a recent misconfiguration triggered mass `DENY`s.
4. Correlate authentication events, session changes, device signals, and anomalous token events using safe identifiers; **never** rely solely on `sub` to conclude the account owner performed the actions.
5. Confirm the PEP actually `BLOCKED` the requests and no illicit business action occurred after `DENY`; any discrepancy must be prioritized as an enforcement vulnerability.
6. If token theft is indicated, execute session lockout/token revocation per supported mechanisms, inspect related `PERMIT` requests, and preserve evidence per incident response policy.

Conceptual query on a normalized audit table:

```sql
SELECT issuer, subject_ref, client_id,
       policy_id, reason_code, COUNT(*) AS denied_count
FROM authorization_audit
WHERE occurred_at >= :start_utc
  AND occurred_at < :end_utc
  AND decision = 'DENY'
GROUP BY issuer, subject_ref, client_id, policy_id, reason_code
ORDER BY denied_count DESC;
```

This query merely aggregates; before running it, define **log access scope** and principal/tenant mapping so unauthorized data is not displayed. Good investigations connect decisions with enforcement and policy changes rather than staring solely at a `403` chart.

## 11. Mistakes That Render Audits Untrustworthy

| Mistake | Consequence | Remedy |
|---|---|---|
| Logging only `403` or only `PERMIT`, omitting policy/reason. | Unknown why access was allowed/denied; hard to verify overprivilege. | Record decision events with `policy_id`, `version`, `reason_code`; sample by risk if volume optimization is needed. |
| Logging raw JWTs, refresh tokens, cookies, or Authorization headers. | Anyone with log access can replay tokens. | Strip secrets before emission; use safe references when correlation is truly needed. |
| Logging `sub` or `role` from unverified payloads as fact. | Attackers spoof identity/roles to corrupt evidence. | Use only principals/claims from validated tokens and trusted PIP sources. |
| Recording only HTTP codes without separating `DENY` from auth failures. | Mistaking expired-token errors for malicious privilege escalation. | Separate authentication, authorization, enforcement, and business outcomes. |
| Auditing post-execution when failures drop events. | Data mutates with no decision evidence left behind. | Define transaction boundaries, outbox, or risk-matched durable recording. |
| Treating `PERMIT` as proof a transaction succeeded. | Inaccurate history of data mutations or user activity. | Correlate authorization audits with business action/transaction events. |
| Omitting `policy_version` and attribute sources. | Cannot reconstruct past decisions after role/ACL edits. | Record policy version and key data source/timestamps. |
| Overly verbose logs without view access or retention controls. | Increases data-leak risk and cost; degrades searchability. | Use minimal schemas, data classification, access controls, and retention lifecycles. |

## 12. Verifying Audit System Quality

When deploying, maintain a verification suite based on observable behaviors:

| Scenario | Expected Decision | Required Audit Evidence |
|---|---|---|
| User A reads own order with matching scope. | `PERMIT` | Subject, action/resource, owner policy, version, `OWNER_MATCH`, enforcement. |
| User A reads tenant B order. | `DENY` | `CROSS_TENANT`, protected resource/tenant reference, PEP blocked. |
| Valid token missing `orders.write`. | `DENY` | `MISSING_SCOPE`, audience/issuer from verified credential. |
| Expired token or wrong audience. | Auth fails before authorization. | Safe auth-failure event containing no raw token or untrusted `sub`. |
| Policy/PIP unreachable. | Never self-grant access; error state logged separately. | `INDETERMINATE`/evaluation error and fail-closed enforcement. |
| Same event delivered twice due to retry. | Does not inflate actual access count. | `event_id` enables deduplication/reconciliation. |
| Policy or role changes between two requests. | Decisions may differ per new state. | Clear version/timestamps explaining the divergence. |
| Audit collector disrupted. | Behaves per action's durability policy. | Alerting, retry/outbox, or fail-closed for actions mandating durable audits. |

As an exercise, pick **one sensitive action** (such as `refund.approve`) and specify: who the trusted principal is, what action/resource/tenant are, which PIP data must be checked, where policy version comes from, what code `DENY` records, and how you would prove the operation never executed after PEP denial.

## 13. Core Principles to Remember

1. **Authorization decision auditing** captures *who, requested what, on which resource, under which policy, with what outcome, and why*, not merely HTTP status codes.
2. **Authentication, authorization, enforcement, and business outcomes are distinct events**; correlate them via correlation IDs for accurate investigations.
3. **Trust claims only from verified tokens** and permitted PIP data; `iss`, `aud`, `scope`, `sub`, tenant, and token type must all be interpreted in proper context.
4. **Never log credentials in audits.** The goal is sufficient evidence without creating a new theft vector for access/refresh tokens.
5. **Audit data requires lifecycle and integrity:** stable schema, versioning, timestamps, access controls, durable storage, tamper/delete resistance, retention policies, and collector monitoring.
6. **Decisions can change** when permissions, policies, tokens, or resource states change; audits must capture evaluation-time version/context and verify enforcement matches the outcome.

### References

- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): application log content, data to exclude, and log injection controls.
- [NIST SP 800-53 Rev. 5 — AU (Audit and Accountability)](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): audit, protection, and audit-information management requirements.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): token error responses and `insufficient_scope`.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): validating JWT access tokens and related claims.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): token status/metadata via authorization server.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token lifecycle and abuse-mitigation practices.
- [Spring Security Reference — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): authorization components and integration points in Spring Security.
