# Risk Signals, Challenges, and Step-Up

APIs can be abused even when requests are syntactically valid and the caller is authenticated. A compromised account can execute bulk actions; an integrated client can suddenly change its behavior; or a legitimate user can send a sensitive request from a new device, after multiple failed attempts, or within an unusual sequence of operations.

Risk signals, challenges, and step-up authentication are control layers that allow systems to respond contextually. Risk signals provide evidence of anomalous activity; challenges require an additional verification step or proof that the client is interacting appropriately; step-up requires a stronger authentication assurance level before allowing high-risk actions.

These mechanisms complement authentication, authorization, quotas, rate limiting, and business checks. They do not replace identity verification, object-level permissions, or workflow state validation. A request with a low risk score must still be denied if the principal lacks permission; a request with a high risk score may require a challenge or step-up even if the initial credential was valid.

## 1. Distinguishing Risk Signal, Challenge, and Step-Up

| Component | Role | Example |
|---|---|---|
| Risk signal | Input indicator to assess whether behavior or a request is anomalous | Multiple failed logins, new device, sudden spike in API call rate |
| Risk decision | Policy combining signals, context, and impact to choose an action | Allow, monitor, challenge, step-up, restrict, or deny |
| Challenge | Request for additional proof or an appropriate verification step | CAPTCHA, confirmation via registered channel, proof-of-possession, or action confirmation |
| Step-up authentication | Elevating the principal's authentication level before permitting sensitive actions | Requiring passkey/WebAuthn or stronger MFA than the current session |

For example, a user logs in with a valid session but suddenly requests to change the settlement bank account. The system detects a new device and unusual behavior, requires re-authentication with a strong factor, and enforces independent workflow approval. Passing the challenge does not automatically grant permission to change the account; the server must still check permissions, tenant, object, and approval rules.

## 2. Determining When Risk Evaluation Is Needed

Not every request needs to run a complex risk model. Identify points likely to be abused and the consequences if the action occurs.

Points that commonly require evaluation:

- Login, registration, email/phone verification, and account recovery.
- Creating or modifying API keys, credentials, MFA, trusted devices, and recovery info.
- Reading sensitive data, exporting, downloading, or sharing documents.
- Payments, refunds, money transfers, pricing changes, or payout account updates.
- Modifying roles, permissions, tenant memberships, or ownership.
- Sending bulk notifications, publishing content, or moderation actions.
- Batch operations, imports, exports, and high-processing-cost endpoints.
- Endpoints showing signs of object enumeration, credential stuffing, or automation.

Risk evaluation may occur at the gateway, authentication service, or domain service depending on signal type. Signals tied to business behavior can only be fully evaluated where objects and workflows are understood. For instance, the risk of a refund depends on amount, payment history, status, and tenant; a gateway seeing only the URL may lack sufficient data.

### 2.1. Tying Risk Levels to Impact

Risk assessment should weigh both abuse likelihood and consequence:

| Action | Impact if Abused | Controls to Consider |
|---|---|---|
| Reading public data | Low if no private data is involved | Rate limiting and scraping detection |
| Reading sensitive records | Data leakage and privacy impact | Object authorization, risk signals, auditing, and policy-based step-up |
| Changing email or resetting MFA | Can lead to account takeover | Strong verification, out-of-band notification, and session review |
| Creating API keys or granting permissions | Access privilege expansion | Step-up, purpose confirmation, auditing, and scope limits |
| Refunds or money transfers | Direct financial loss | Step-up, transaction confirmation, idempotency, caps, and dual control |
| Publishing or mass notifications | Reputational and user-rights impact | Challenge/approval, previews, audience checks, and kill-switch capability |

An action that is low-risk under normal conditions can become high-risk when executed hundreds of times, across many objects, or from a session showing signs of compromise.

## 3. Collecting and Evaluating Risk Signals

Risk signals are inputs to a decision. Each signal should have a clear source, timestamp, confidence, scope, and expiration. No single signal should be treated as conclusive proof of fraud.

### 3.1. Request and Velocity Signal Group

- Number of requests across different time windows.
- Rate of login attempts, password resets, OTP sends, or verification code checks.
- Number of distinct object IDs accessed in a short time.
- Unusual increases in 401, 403, 404, 409, or 429 error rates.
- Attempts at coupons, payments, refunds, or sensitive actions.
- Requests with large payloads, complex queries, or repetitive patterns.

These signals help detect enumeration, credential stuffing, brute force, scraping, and automation. Distinguish rejected requests from completed business operations to avoid miscalculating consumption.

### 3.2. Session and Device Signal Group

- New session or device never previously used in the account's context.
- Sudden changes in user-agent or client characteristics.
- Multiple accounts used from the same device or automated environment.
- Tokens used concurrently in implausible contexts.
- Refresh tokens or sessions showing signs of replay.
- Credential changes immediately preceding a sensitive action.

Device fingerprinting can help detect changes, though it is often unstable and carries privacy implications. Devices can be shared, reset, or change traits after updates. Do not use fingerprints as definitive identity or as the sole basis to reject users.

### 3.3. Network and Location Signal Group

- IPs or ASNs with poor reputation from curated intelligence feeds.
- Request rate and volume from a network source.
- Unusual geographic or network region changes compared to history.
- Proxies, hosting providers, or automated infrastructure exhibiting atypical behavior.
- Requests originating from network regions inconsistent with service policy.

IP addresses can change due to VPNs, mobile networks, NAT, corporate proxies, or travel. IP geolocation is only an estimate and does not prove true physical location. Avoid using a single login from another country as the sole reason to lock an account.

### 3.4. Behavioral and Business Signal Group

- Changing payout details immediately before settlement day.
- Refunding many transactions or multiple refund attempts in a short time.
- Unusual role, owner, or tenant membership changes.
- Sequential access to many objects lacking a business relationship.
- Creating large numbers of API keys, users, coupons, or jobs.
- Behavior deviating markedly from the user's, tenant's, or client's history.
- Actions executed after a high-risk sequence, such as resetting a password then exporting data.

Business signals are often more valuable than looking solely at IPs or user-agents, but must be scoped by tenant and access permissions. Risk services should receive only the minimum data required to make a decision.

### 3.5. Evaluating Signal Quality

For each signal, record:

- **Source:** origin generating the signal, such as gateway, identity provider, fraud service, or domain event.
- **Freshness:** timestamp when generated and remaining useful lifetime.
- **Confidence:** reliability of the source and measurement method.
- **Scope:** whether it applies to request, session, user, API client, or tenant.
- **Reason code:** code usable in policies and audits.
- **Data handling:** retention period, purpose, and access permissions.

Stale signals should not continue elevating risk indefinitely. An alert on a shared device should not automatically attach to every user in the tenant.

## 4. Combining Signals into Risk Decisions

A risk engine may use rules, scores, statistical models, or a combination. The goal is to produce explainable and operable decisions, not a mysterious number where nobody knows why a request was challenged.

### 4.1. Rule-Based Decisions

Rules work well when conditions are clear and consequences require direct control:

- Exceeding OTP send count in a window: pause sending and require waiting.
- Revoked API key: reject request.
- Invalid or expired token: require re-authentication.
- Request exceeding quota: return 429 per contract.
- Financial action exceeding approver's limit: escalate approval or reject.
- Repeated failed attempts on an account: apply throttling and additional controls.

Hard rules must avoid creating long-lasting account lockouts from easily spoofed signals. For example, an IP should not be able to lock a victim's account indefinitely by repeatedly submitting wrong passwords.

### 4.2. Risk Scoring

A simple model can sum weights across signals:

| Signal | Illustrative Weight |
|---|---:|
| New device | +15 |
| Multiple failed verifications | +25 |
| Abnormal request rate | +20 |
| Recent recovery info change | +25 |
| Reliable token replay indicator | +40 |

These numbers merely illustrate the concept, not production deployment thresholds. In practice, weights and thresholds must be calibrated with controlled data, evaluated for false positives/false negatives, and monitored for behavioral shifts.

Do not mechanically add points if signals are strongly correlated. For instance, poor IP reputation, hosting ASN, and proxy flags may reflect the exact same underlying cause. Models must avoid double-counting evidence and support explaining reason codes.

### 4.3. Decision Tiers

A policy may use the following tiers:

| Decision | Behavior |
|---|---|
| Allow | Permit continuation after authentication, authorization, and business checks pass |
| Monitor | Permit but increase auditing or monitoring |
| Challenge | Require a time-limited additional verification step |
| Step-up | Require stronger authentication or re-authentication |
| Restrict | Slow down, limit features, or route the operation to review |
| Deny | Reject when strong evidence exists, policy is violated, or hard conditions fail |

Risk scores only assist in choosing an action. They must never turn into permissions. For example, a low score cannot allow a user to read another tenant's object; a high score should not expose internal anti-fraud rules to the client.

### 4.4. Per-Action Risk Combination

A user may have low risk when reading routine data yet high risk when changing emails, adding API keys, or issuing refunds. Therefore, decisions should depend on both the action and its impact, rather than assigning one static risk label to the whole account.

Examples:

- Reading profile: allow if authentication and object authorization pass.
- Exporting sensitive records: require step-up if the session is old or the device is new.
- Changing payout bank account: step-up and dual control even if risk score is low.
- Unusual refund: require review or reject based on limits and policy.

Mandatory business conditions such as limits, approvals, or workflow state must never be bypassed simply because the risk engine rated the request safe.

## 5. Matching Challenges to Scenarios

A challenge is an additional verification step. Select the challenge type based on risk, client type, and required assurance level. Not every challenge verifies identity.

| Challenge Type | Purpose | Limitations |
|---|---|---|
| CAPTCHA or bot challenge | Increase automation cost or detect automated interaction | Does not prove the solver owns the account |
| OTP via registered channel | Verify access to a contact channel | Vulnerable to phishing, SIM swap, or forwarding |
| Push approval | Require confirmation on a registered device | Must mitigate MFA fatigue and clearly display action details |
| Passkey/WebAuthn | Authenticate via public-key credential bound to origin/RP | Requires registration, recovery flows, and proper user verification checks |
| Proof-of-possession | Prove the client holds the private key bound to a credential | Suitable for client/API credentials; does not prove user authorization by itself |
| Human review | Route anomalous cases to authorized reviewers | Slower; requires auditing and consistent procedures |

### 5.1. CAPTCHA and Bot Challenges

CAPTCHA can raise automation costs on registration, OTP sending, or public search endpoints. However:

- CAPTCHAs can be solved by external solver services or bypassed via other automation techniques.
- CAPTCHAs do not replace rate limits, authorization, or account verification.
- Accessible alternatives must exist for users facing difficulties with visual/audio challenges.
- Avoid repeatedly prompting legitimate API clients with CAPTCHAs on every request.
- The server must verify the challenge token with the provider or trusted verifier; never trust results submitted directly by the browser.

### 5.2. OTP and Out-of-Band Confirmation

OTP can be suitable for verifying access to a registered channel, but needs send/attempt limits, short expiration, replay protection, and binding to the exact purpose. Never log OTPs and never return information enabling phone/email existence enumeration.

For financial operations or credential changes, SMS/email OTP may not be strong enough. Consider passkeys, security keys, or phishing-resistant MFA mechanisms aligned with the required assurance level.

### 5.3. Challenges Must Be Purpose-Bound

A challenge completed to verify an email change must not be reusable for issuing a refund or creating an API key. Challenges should be bound to:

- Principal and session or client identity.
- Tenant and action type.
- Object or operation ID where applicable.
- Transaction content or a hash of critical fields.
- Expiration time.
- Nonce or single-use code.
- Consumed/unconsumed status.

If the payload changes after the challenge is completed, the server must require re-verification or re-evaluate per policy. Never accept a client-submitted `verified=true` flag.

## 6. Step-Up Authentication

Step-up authentication requires a principal to prove a higher level of authentication assurance than their current session before performing a sensitive action. This may involve re-authentication, additional MFA, or a stronger phishing-resistant method.

Common scenarios to consider:

- Changing email, phone number, password, MFA, or trusted devices.
- Creating, rotating, or granting permissions to API keys.
- Adding administrative users or modifying roles.
- Exporting sensitive data or granting sharing permissions.
- Changing payout accounts, transferring funds, or issuing refunds.
- Approving transactions or publishing critical information.

### 6.1. Selecting Authentication Factors by Assurance Level

Not all MFA methods provide the same phishing resistance. SMS OTP, email OTP, TOTP, push approval, and passkeys/security keys have different properties. For high-impact actions, prefer phishing-resistant methods like WebAuthn/passkeys or security keys when feasible, alongside a sufficiently secure recovery flow.

Step-up should evaluate:

- Current authentication level and timestamp of most recent authentication.
- Registered MFA methods and their reliability.
- Whether the session shows signs of sharing or replay.
- Whether the action requires immediate re-verification right before execution.
- Whether the user can safely complete the challenge on the current device.

### 6.2. Fresh Authentication and Expiration

A session strongly authenticated hours ago is not necessarily sufficient for a financial-impact action. Policies can require authentication freshness, such as re-authenticating within a specific time window or requiring fresh MFA.

When using OAuth/OIDC, the resource server and authorization server must coordinate to request the required authentication level, validating claims like `acr`, `amr`, or `auth_time` per the deployed profile. Never trust claims self-asserted by a client; tokens must be verified and policies must understand the actual meaning of assurance levels.

In systems supporting standard step-up protocols, use challenge and error semantics conforming to the chosen standard. If the API uses a custom contract, clearly document how clients initiate re-authentication, complete the challenge, and retry the operation.

### 6.3. Transaction Confirmation

For transfers or settlement account changes, generic re-authentication may not suffice. Users need to confirm the exact specific transaction: amount, currency, source/destination accounts, or critical changed fields.

Transaction confirmation should bind approval to a stable representation of the transaction. If the amount, beneficiary, or critical fields change, the previous approval is invalidated. With cryptographic transaction signing methods, displayed data and signed data must match to prevent content substitution after user confirmation.

### 6.4. Step-Up Does Not Replace Authorization

A user authenticated with a passkey is not automatically permitted to call administrative endpoints. Step-up only proves authentication level or credential presence; the server must still check:

- Function permissions.
- Object and tenant scope.
- Permitted modifiable fields.
- Workflow state and limits.
- Approvals or separation of duties if required.

## 7. Challenge and Step-Up Flow for APIs

APIs must define a clear protocol so clients know a request is pending a challenge, how to complete it, and when to retry.

Reference flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant R as Risk service
    participant I as Identity provider
    C->>A: Request sensitive action
    A->>A: Authenticate and authorize baseline
    A->>R: Evaluate request context
    R-->>A: Step-up required
    A-->>C: Challenge required with short-lived reference
    C->>I: Complete MFA or passkey
    I-->>C: New authenticated result
    C->>A: Retry action with step-up proof
    A->>A: Verify proof, binding, freshness and one-time use
    A->>A: Recheck permission, object and workflow state
    A-->>C: Execute or reject action
~~~

Key steps:

1. Authenticate initial credentials.
2. Check baseline permissions and object scope.
3. Evaluate risk by action, principal, object, and context.
4. If needed, create a short-lived challenge bound to the operation.
5. Client completes the challenge via the identity provider or trusted verifier.
6. Server verifies the result, assurance level, freshness, audience, purpose, and single-use state.
7. Server re-evaluates permissions, object, state, and data before executing side effects.
8. Record audit events and the risk decision result.

Do not hold an HTTP request open indefinitely waiting for a user to enter an OTP. Issue a time-bound challenge, allow the client to resume via a new request, and ensure the operation is not executed twice.

### 7.1. Designing Challenge Responses

Responses must tell the client the next step without disclosing internal risk rules. For example, a custom contract might return:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/step-up-required",
  "title": "Additional authentication required",
  "status": 403,
  "challenge_id": "ch_opaque_short_lived",
  "action": "complete_step_up",
  "expires_in": 180
}
~~~

This is solely an example custom response. Status codes and schemas must stay consistent with the API contract and OAuth/OIDC mechanisms in use. Do not include risk scores, triggered rules, IP reputation, or fraud-detection signals in public responses.

### 7.2. Protecting Challenge Tokens

Challenge IDs or proofs must be:

- Unpredictable with sufficiently high entropy.
- Short-lived.
- Single-use and atomically marked as consumed.
- Bound to principal, tenant, session, action, and operation.
- Unusable on different endpoints or audiences.
- Excluded from URLs/logs/referrers whenever avoidable.
- Transmitted over secure channels and excluded from public caches.

If two concurrent requests use the same proof, only one may succeed in consuming it. Verification and single-use marking must be atomic to prevent replay.

### 7.3. Client Behavior During Challenges

Clients must:

- Display a user-friendly reason and guide the next step.
- Avoid infinite automatic retries when receiving a challenge.
- Avoid sending sensitive payloads to client-side logs or telemetry.
- Preserve the operation ID/idempotency key when resuming the same operation.
- Start a new operation if the payload has changed.
- Handle expired or revoked challenges by restarting the flow.

For mobile/web apps, avoid unverified deep links or redirects that could leak challenge proofs to another origin.

## 8. Distinguishing Interactive Users from Machine-to-Machine Clients

CAPTCHAs, manually entered OTPs, or interactive passkeys suit flows with a human user present. Do not apply them mechanically to API-to-API or service accounts.

For machine clients, equivalent controls include:

- Workload identity or OAuth client credentials with least-privilege scopes.
- mTLS or proof-of-possession mechanisms where appropriate.
- Credential rotation and rapid revocation.
- Limits by client, tenant, endpoint, and cost.
- Anomaly detection on volume, endpoints, or call timing.
- Out-of-band approval for scope changes or high-impact operations.
- Separating service identities by duty rather than sharing one administrative credential.

If a machine client performs actions on behalf of a user, verified delegation context and explicit policy defining delegated rights are required. Never let a service account assume a user's permissions solely because a request contains a `userId`.

## 9. Reducing False Positives and Protecting Privacy

Risk-based controls can disrupt legitimate users. Changing IPs, new devices, travel, corporate networks, or seasonal traffic spikes are not necessarily attacks.

To reduce false positives:

- Combine multiple independent signals rather than blocking on one weak indicator.
- Set different thresholds by action and impact.
- Use progressive challenges before long-term locks or rejections when appropriate.
- Provide secure recovery or review paths.
- Monitor challenge completion, abandonment, and complaint rates.
- Test impact on users relying on assistive technologies or shared devices.
- Maintain mechanisms to update rules when a legitimate user group is impacted.

### 9.1. Data Minimization

Do not collect every obtainable signal merely because it might be useful. For each datum—such as IP, user-agent, device signal, approximate location, or behavior—define:

- Specific security purpose.
- Appropriate basis and scope of use.
- Retention period and deletion method.
- Who has access permissions.
- Whether aggregated or pseudonymized data can be used instead.
- Whether it may be used for purposes beyond those disclosed.

Do not write OTPs, access tokens, cookies, secrets, or raw biometric data into risk logs. Device fingerprints and locations must be handled according to privacy policies and applicable regulations.

### 9.2. Not Disclosing Internal Rules

Clients need to know what to do next, not the exact score or anti-abuse rule. If a response states that your IP has bad reputation or you were flagged after 7 attempts, attackers can adapt their behavior to evade detection.

Return sufficiently informative public reason codes like `additional_verification_required` or `temporarily_limited`; keep detailed reasons in internal audit logs with controlled access.

## 10. Handling Risk Service or Challenge Provider Failures

Risk engines and challenge providers can also suffer timeouts, network errors, or data inconsistencies. Define failure behavior by impact:

- For financial actions, credential changes, or sensitive privilege grants, fail closed or route to manual review when risk cannot be evaluated.
- For low-risk read operations, bounded fallback policies with heightened monitoring may be used.
- Never default to allowing all actions when the risk service is unavailable.
- Never block requests or workers indefinitely waiting for a provider.
- Challenge provider timeouts must never be treated as a successful challenge.
- Record metrics, alerts, and reason codes whenever fallback is used.

Fallbacks must be designed upfront and tested. A fail-open mechanism meant for read endpoints must never accidentally apply to refunds or API key updates.

## 11. Testing Risk Signals, Challenges, and Step-Up

Tests must verify both the decision and its enforcement. A proper challenge response is meaningless if the server still executes side effects before the challenge completes.

| Test Group | Scenario | Expected Result |
|---|---|---|
| Signal freshness | Using stale or expired signals | Not applied as current signals |
| Signal scope | User A's risk does not bleed into User B | Scoped strictly to user/session/tenant |
| Thresholds | Sending requests just below, at, and above thresholds | Decisions match defined policy |
| False positives | Isolated new device or IP change | Does not automatically lock account without sufficient evidence |
| Challenge validity | Expired challenge, wrong action, or wrong tenant | Rejected |
| Replay | Reusing a consumed challenge or sending concurrently | Only one execution succeeds |
| Binding | Modifying amount/beneficiary after challenge | Requires re-verification or rejects |
| Step-up assurance | Token has insufficient `acr`/`amr` or stale auth | Blocks action requiring high assurance |
| Authorization | Step-up succeeds but lacks function/object permission | Still rejected |
| Client type | CAPTCHA triggered for a service account | Policy selects appropriate machine mechanism |
| Provider failure | Risk/challenge provider timeout | Applies per-action fallback; never treated as pass |
| Privacy | Inspecting logs and responses | No OTPs, tokens, secrets, or sensitive risk rules leaked |

### 11.1. End-to-End Flow Testing

For a sensitive action like changing a payout account, tests should verify:

1. Valid session without step-up: request is challenged and no data changes.
2. Challenge completed with sufficiently strong method: server verifies proof and freshness.
3. Unchanged payload: action proceeds if permissions, object, and workflow state are valid.
4. Payload modified after challenge: old proof is rejected for the new transaction.
5. Replayed challenge or used across tenants: rejected.
6. Risk service failure: behaves per defined fail policy.
7. All outcomes are audited without leaking credentials.

Run integration tests through the actual authentication provider and API security filters. Mocking a `stepUpPassed=true` boolean in unit tests does not prove tokens or challenges are verified properly.

## 12. Monitoring Risk Control Effectiveness

Useful metrics:

- Counts of requests allowed, monitored, challenged, stepped-up, restricted, and denied.
- Rates of challenges completed, failed, expired, or abandoned.
- Step-up success rates by action and authentication method.
- Counts of replayed challenges or challenges used with the wrong purpose.
- False-positive rates from complaints or manual reviews.
- Latency and errors of risk services/challenge providers.
- Fraud or incident rates occurring even after challenges.
- Fallback invocation counts due to unavailable dependencies.

Metrics should be grouped by endpoint template, action, client type, and risk level; avoid high-cardinality labels or personally identifiable data. Audit logs should record decision ID, internal reason code, policy version, actor, tenant, action, outcome, and correlation ID.

Effectiveness is not measured solely by how many challenges are triggered. If challenges surge while fraud does not drop or legitimate user abandonment rises, policies need tuning. Operational cost, latency, and accessibility must also be evaluated.

## 13. Common Mistakes

- **Treating risk scores as permissions:** a low score does not replace authorization and object scope.
- **Relying on a single weak signal:** IP or new device alone causes false positives.
- **Using CAPTCHA as identity authentication:** solving a CAPTCHA does not prove account ownership.
- **Using OTP for every risk level:** OTP can be phished or intercepted via channel compromise.
- **Step-up without action binding:** proof from one operation gets reused for another.
- **Skipping freshness checks:** stale MFA is treated as sufficient for sensitive actions.
- **Skipping transaction binding:** user confirms one amount while the server executes another.
- **Auto-allowing upon challenge completion:** bypassing function, object, tenant, and state authorization.
- **Challenges lacking expiration or single-use:** creating replay opportunities.
- **Exposing risk rules in responses:** helping attackers learn how to evade detection.
- **Applying CAPTCHA to machine clients:** breaking integrations without adding appropriate assurance.
- **Action-blind fail-open:** risk service outage permits all operations.
- **Excessive signal collection:** increasing privacy risk and cost without proven benefit.
- **Ignoring false-positive measurement:** policies frustrate legitimate users and hurt completion rates.

## 14. Pre-Release Checklist

- [ ] Endpoints/actions requiring risk evaluation are identified based on impact and abuse likelihood.
- [ ] Each risk signal has source, freshness, confidence, scope, and retention defined.
- [ ] Tenant, user, session, and client are clearly distinguished in the risk context.
- [ ] Risk decisions combine multiple signals and produce explainable reason codes.
- [ ] Appropriate allow, monitor, challenge, step-up, restrict, and deny actions exist.
- [ ] CAPTCHA is used solely to raise automation cost, not to replace authentication.
- [ ] OTPs/challenges enforce rate limits, expiration, purpose binding, and replay protection.
- [ ] Step-up requires assurance/freshness aligned with the action.
- [ ] Sensitive transactions are bound to the confirmed amount, beneficiary, or payload.
- [ ] Challenge proofs bind to principal, tenant, session, action, and operation.
- [ ] Successful step-up still passes through function, object, tenant, and workflow authorization.
- [ ] Machine clients use workload identity, least-privilege scopes, and appropriate proofs.
- [ ] Clear fallbacks exist when risk services or challenge providers fail.
- [ ] Responses do not leak scores or internal anti-abuse rules.
- [ ] Logs exclude OTPs, tokens, secrets, and unnecessary sensitive data.
- [ ] Tests cover expiration, replay, payload tampering, concurrency, false positives, and provider failures.
- [ ] Metrics track challenge completion, false positives, latency, and detection effectiveness.

Risk signals, challenges, and step-up authentication enable APIs to adapt verification rigor to the behavior and impact of each action. When signals are properly scoped, challenges are bound to their purpose, and step-up does not bypass business authorization, systems can strengthen abuse resistance while maintaining a reasonable experience for legitimate users and clients.
