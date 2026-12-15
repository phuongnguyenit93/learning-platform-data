# Binding token to risk decision

## 1. Why must a token be bound to a risk decision?

A recovery token may be issued after the server evaluates context and permits a specific step. **Binding token to risk decision** means maintaining a verifiable link between the token and that decision, including subject, operation, conditions, and validity period.

For example, the service allows resetting account A's password after verifying required proof and evaluating current context. The issued token must not be used to:

- Recover account B.
- Replace MFA when the decision only permitted resetting a password.
- Skip an additional verification step.
- Continue using an expired or revoked decision.
- Carry a low-risk outcome from one request over to another request.

The relationship should express:

```text
token
    -> specific authorization decision
    -> account + request + operation
    -> accepted evidence and conditions
    -> time bounds and invalidation mechanism
```

OWASP describes adaptive authentication as adjusting authentication requirements based on context; signals like IP or device characteristics do not replace authentication evidence. See [OWASP Authentication Cheat Sheet — Adaptive or Risk Based Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#adaptive-or-risk-based-authentication).

The field names, states, and algorithms in this article represent an illustrative design model for account recovery, not a mandatory standard schema.

## 2. Distinguishing signals, scores, decisions, and evidence

These four concepts play distinct roles:

| Component | Examples | Role |
| --- | --- | --- |
| Signals | Device history, contact channel change, attempt count | Inputs whose quality and freshness must be evaluated |
| Risk score or level | A score or label from an internal model | Analytical output requiring policy interpretation |
| Decision | Allow continuation, require additional proof, hold, deny | Determines which step is permitted to execute |
| Verified evidence | Valid recovery code, confirmation via an accepted method | Verification basis under recovery policy |

A low risk score does not by itself prove the actor is the account owner. Nor does it grant permission to replace an authentication factor.

A decision can be modeled as:

```text
decision = evaluatePolicy(
    subject,
    recoveryRequest,
    requestedAction,
    verifiedEvidence,
    riskSignals,
    accountSecurityState
)
```

The output should not be merely `riskScore = 12`, because the meaning of 12 depends on model version, scale direction, thresholds, and operation type. The enforcement component needs an explicit conclusion along with conditions that must be met.

| Illustrative outcome | Meaning |
| --- | --- |
| ALLOW | Permits the exact stated operation while conditions remain valid |
| REQUIRE_MORE_EVIDENCE | Does not permit completion yet; requires accepted additional evidence |
| HOLD | Temporarily paused under a workflow with explicit continuation conditions |
| DENY | Does not permit the operation within the scope of this decision |

If the outcome requires more evidence, the system may issue a token permitting only challenge completion. That token must not carry the same permissions as a token allowing credential reset.

Users who lost MFA may no longer have a standard method to re-verify. Policy needs a recovery branch designed for that scenario; neither silently drop identity verification nor force users into endlessly repeating a step they can no longer perform.

## 3. What must a bindable decision contain?

A decision must be specific enough not to be used out of scope. A conceptual model:

```json
{
  "decisionId": "rd_demo_81",
  "decisionRevision": 1,
  "tenantId": "tenant_demo_1",
  "accountId": "account_demo_A",
  "recoveryRequestId": "request_demo_18",
  "action": "COMPLETE_PASSWORD_RESET",
  "outcome": "ALLOW",
  "evidenceSetRef": "evidence_demo_24",
  "contextDigest": "DIGEST_OF_CANONICALIZED_CONTEXT",
  "accountSecurityEpoch": 7,
  "policyVersion": "recovery-policy-demo-4",
  "modelVersion": "risk-model-demo-2",
  "evaluatedAt": "2026-01-01T03:00:00Z",
  "validUntil": "2026-01-01T03:05:00Z",
  "status": "CURRENT"
}
```

All IDs and timestamps above are placeholder data. The five-minute window is purely illustrative, not a general recommendation.

Fields that must be understood accurately:

- `decisionId` identifies a specific decision; knowing the ID does not equate to permission to use it.
- `decisionRevision` distinguishes updates or replacements per the system's contract.
- `action` is the evaluated operation, not every account-related action.
- `evidenceSetRef` references an authoritative verification result; a client-declared label is insufficient.
- `accountSecurityEpoch` snapshots the version of critical security state for re-checking upon use.
- `validUntil` is the decision's expiration deadline, independent of token expiration.
- `policyVersion` and `modelVersion` assist interpretation, traceability, and applying compatibility rules.

There is no need to copy full device details, IP addresses, or identity documents into the token. Keep sensitive data inside access-controlled systems and reference only what is necessary.

### What is a context digest for?

The server can compute a digest over a canonicalized attribute set:

```text
contextDigest = Hash(canonicalEncode(
    tenantId,
    accountId,
    recoveryRequestId,
    action,
    targetReference,
    evidenceSetRevision,
    accountSecurityEpoch
))
```

This list is an example. Choose the authorization-determining attributes and clearly specify null handling, data types, ordering, and field boundaries.

A digest helps detect two mismatched contexts. It does not prove who generated the data. If the client is allowed to swap both the context and the digest, the binding has no authorization value.

Origin and integrity guarantees must come from an authoritative data store or messages protected by appropriate cryptographic mechanisms.

## 4. Binding tokens to decisions on the server side

For opaque tokens, a record might hold:

```text
RecoveryToken {
    tokenRecordId
    secretVerifier
    tenantId
    accountId
    recoveryRequestId
    purpose
    decisionId
    decisionRevision
    contextDigest
    accountSecurityEpoch
    expiresAt
    state
}
```

The client holds the token secret; the server manages the authorization attributes. When verifying a token, the service retrieves the exact decision referenced by the record.

A bug to avoid:

```text
request:
    token = valid_token
    decisionId = any_ALLOW_decision
```

If the server only checks that both values are valid individually, a caller can pair one workflow's token with another workflow's decision.

The proper condition must be:

```text
token.decision_id == decision.id
token.decision_revision == decision.revision

token.tenant_id == decision.tenant_id
token.account_id == decision.account_id
token.recovery_request_id == decision.recovery_request_id
token.purpose is permitted by decision.action

token.context_digest == decision.context_digest
```

The server obtains the decision reference from the verified token record. A client-sent `decisionId` field, if required by the API, may only be used after matching it against that reference.

### If the decision comes through another service

The token-issuing service must authenticate the response source and verify the exact request, subject, action, and deadline. Do not accept an `ALLOW` JSON simply because it arrived at the right callback endpoint.

If using a signed assertion, the receiver must verify the signature, issuer, intended audience, timestamps, and all linking attributes. A freshly decoded payload is not verified data.

A signature protects an assertion against undetected tampering. It does not by itself address single-use tokens, decision revocation, or context that changed after signing.

## 5. Separating token lifetime from decision lifetime

A token may still be unexpired while the decision authorizing it has already expired.

Example:

```text
09:00  evaluate and create ALLOW decision
09:05  decision's validUntil
09:15  token's expiresAt
09:07  user submits token to complete
```

Checking only `token.expiresAt` misses that the decision has passed its permitted validity window.

A simple design option is bounding the token by the decision:

```text
token.expiresAt <= decision.validUntil
```

If a longer-lived token is needed so users have time to receive the message, it must be explicitly specified that completion triggers a re-evaluation and issues a suitable fresh grant. Never assume a token extends the validity of an old decision.

Enforcement conditions may include:

```text
token is active
AND token is unexpired
AND decision is still accepted
AND decision.outcome == ALLOW
AND current time < decision.validUntil
AND all target, operation, and context bindings match
```

Time must come from an authoritative system source. Retries or reopening links must not reset `evaluatedAt` or extend `validUntil`.

Recording policy versions does not mean every new policy deployment must invalidate all old tokens. The system needs explicit compatibility rules and an emergency revocation mechanism when needed. If a version is no longer accepted, the token-consuming endpoint must enforce that.

## 6. When must a decision be re-evaluated?

A decision only holds meaning within the context it evaluated. Certain changes can invalidate the authorization basis:

| Change | Question to examine |
| --- | --- |
| Recovery channel was just modified | Is proof based on the old or new channel still acceptable? |
| An authentication factor was reported lost or compromised | Does the decision rely on that factor? |
| Account was flagged as compromised | Must already-issued recovery grants be halted? |
| Purpose switched from password change to MFA replacement | Old decision did not evaluate the new operation |
| Request was reopened or sub-target changed | Does transaction scope still match? |
| Additional proof expired or was revoked | Are ALLOW conditions still satisfied? |
| Decision was superseded by a new outcome | Is the old token referencing a no-longer-current version? |

Changes requiring invalidation must be defined by policy, along with how authoritative versions or states are updated. Do not merely log an alert and let the completion endpoint ignore it.

### Changed signals do not automatically mean immediate rejection

A recovering user may use a new phone, switch from Wi-Fi to cellular data, or be in a different location. That is normal when they lost an authentication device.

Policy must distinguish:

- Changes that break permission bindings, such as changing target account or purpose.
- Changes to critical evidence, such as revoking the method just used for verification.
- Contextual signals warranting re-evaluation, such as a different IP than before.
- Weak or unreliable signals, insufficient to reach a conclusion on their own.

If cryptographic device binding is desired, use a key-possession proof mechanism or an appropriate protocol. Comparing User-Agent or browser fingerprints does not yield the same assurance.

## 7. Checking bindings at the point of change execution

A common bug is querying the risk engine only when issuing the token. Minutes later, the completion endpoint only checks token expiration and swaps the credential.

The server needs a final control gate tied to the write operation. OWASP also recommends checking authorization before executing transactions to limit step-skipping and TOCTOU bugs. See [OWASP Transaction Authorization Cheat Sheet — Final control gate](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html#28-system-should-check-each-transaction-execution-and-make-sure-it-has-been-properly-authorized).

The following pseudocode assumes the token, request, account state, and authoritative decision reside in the same transactional database:

```text
completeRecovery(rawToken, requestedAction):
    parse and bound inputs
    prepare mutation data per the operation's policy

    BEGIN TRANSACTION

    read and lock relevant records
        in a consistent lock order
    obtain authoritative time for the final control gate

    verify token secret
    verify token is ACTIVE and unexpired

    decision = read from token.decisionId + token.decisionRevision
    verify decision is still accepted and unexpired
    verify decision.outcome == ALLOW

    verify token, decision, and request match:
        tenant, account, request, purpose, contextDigest
    verify requestedAction falls within granted scope
    verify required evidence remains valid
    verify security epoch and current policy rules
    verify request is neither completed nor canceled

    execute the exact permitted change
    mark token CONSUMED
    mark request completed per workflow contract
    invalidate related grants per policy
    write audit and notification intent to outbox

    COMMIT
```

This pseudocode describes the consistency boundary. It does not replace implementation details such as updated-row-count checks, lock ordering, rollback handling, and transaction timeouts.

If two tokens reference the same decision and request, checking each token alone is insufficient to guarantee the request completes only once. Request state or the corresponding authorization lock must also be serialized.

If another transaction is revoking the decision, the two operations must be ordered against authoritative state. A completion ordered before revocation differs from continuing to use authority after revocation takes effect.

Tasks like sending email or handling sessions in other services may require separate coordination mechanisms. Writing to an outbox does not prove every old session was invalidated immediately at commit time.

## 8. New decisions, step-up, and distributed systems

### Completing additional evidence

An illustrative flow:

```text
decision-1: REQUIRE_MORE_EVIDENCE
    -> permits only the evidence-submission step

additional evidence is verified

decision-2: ALLOW for COMPLETE_MFA_REPLACEMENT
    -> issues grant matching the new decision
```

Do not let the client change decision-1's `outcome` to `ALLOW`. Additional results must be linked by the server to the exact challenge, request, and account, then pass through the corresponding evaluation policy.

An easily controllable option is issuing a new token for decision-2, marking the old grant superseded, and keeping a linkage trail between both decisions. Reissuance must not extend the absolute deadline of the entire recovery request.

If the system allows updating an existing token's binding, that must be a controlled state transition with version checks and full auditing. Do not silently change `decisionId` so an old token acquires broader authority.

### Calling a risk engine outside the database

In distributed architectures, the recovery service may query a risk engine before opening the write transaction. The result must carry explicit identifiers, scope, input state versions, and expiration.

Inside the write transaction, the service can check the security epoch against the current account record. If the version differs, the evaluation result no longer matches context and must be reprocessed per policy.

However, locking the account record in a local database does not lock all changes in a remote risk engine. A just-checked result can still be revoked in another system.

The architecture must select an appropriate consistency contract, such as:

- One authoritative component jointly managing decision acceptance and grant completion.
- A confirmation and single-use consumption protocol coordinating with the target operation.
- An explicitly bounded acceptance window with a revocation-lag bound accepted by the system.

Do not treat a decision cache as the source of truth and claim instant revocation effectiveness. If update propagation lags, visibility of changes is likewise limited.

### Out-of-order decisions

If an old ALLOW message arrives after a revocation or replacement message, it must not resurrect old authority. Consumers must use identifiers, versions, and state-transition rules instead of applying outcomes in whatever order messages happen to arrive.

Audits or UI projections can update asynchronously. The recovery enforcement point must satisfy the authorization contract chosen by the system.

## 9. Implementation flaws that break binding

### Overly broad caches

Cache keys like `risk:account-A = ALLOW` can cause one request's decision to be reused for another request or a more sensitive operation.

Cache keys and stored values must reflect the full required scope: subject, request, action, decision version, and relevant context versions. Cache TTL must not exceed the remaining validity of the cached grant.

Even a properly scoped cache still needs a mechanism to honor revocation. Correct scope does not guarantee sufficient freshness.

### Letting clients self-declare authoritative signals

Do not directly trust fields such as:

```json
{
  "riskLevel": "LOW",
  "identityVerified": true,
  "requiredEvidenceComplete": true
}
```

The server must know the provenance of every signal. For example, forwarded IP address headers may only be interpreted within a configured trusted proxy chain; a value sent directly from the Internet does not carry the same trust.

Do not populate missing or parse-failed fields with low-risk defaults. Unknown data must be handled per the policy for unknown data.

### Fail-open when the risk service errors

A timeout is not an ALLOW decision. When required conditions cannot be confirmed, the flow must pause, retry within limits, or transition to an approved recovery path.

Any fallback mechanism, if present, must be pre-designed with explicit scope, evidence, and limits. Do not lower requirements just because an internal API is failing.

### Bypassing decisions via support tools

A manual support action must generate a decision recording the acting principal, reason, scope, expiration, and required approvals per policy. An unchecked `skipRisk=true` flag can become a bypass around the entire model.

### Logging excessive sensitive data

Audits may record `decisionId`, version, token record ID, request ID, action, outcome code, and structured internal reasons. Do not log raw tokens, OTPs, cookies, or complete identity profiles.

Do not expose anti-fraud threshold details or account data in public error messages. The UI only needs enough information for the user to perform the next valid step.

## 10. Example: context changes before MFA replacement

Suppose someone loses a device holding an authentication factor and starts an MFA replacement workflow:

```text
10:00  request-18 is created for account-A
10:02  required evidence is verified
10:03  decision-81 permits replacing the exact evaluated factor
10:03  token-42 is bound to decision-81, accountSecurityEpoch = 7
10:04  a critical security event increments epoch to 8
10:05  token-42 is submitted to complete
```

At 10:05, the token secret may be valid and the token still unexpired. However, the security epoch no longer matches the decision.

The system must halt completion based on decision-81 and route to appropriate handling: re-evaluate, request different proof, hold, or reject per policy. Do not rely on a standalone `tokenValid=true` flag to proceed.

If a fresh evaluation allows proceeding, the issued grant must link to the new decision and current context. If the new outcome requires extra proof, the old grant must not be used to skip that step.

This mechanism also has limits: if a dangerous event has not yet been detected or propagated to the authoritative source per contract, epoch comparison will not know about that event on its own. Assurance must be evaluated across the entire chain of signal collection, decision, and execution.

## 11. Contract to reflect in the design

| Scenario | Required behavior |
| --- | --- |
| Token of A paired with decision of B | Reject for subject mismatch |
| Token matches request but wrong action | Reject scope expansion |
| Token unexpired, decision expired | Do not complete based on stale decision |
| Outcome REQUIRE_MORE_EVIDENCE | Permit only the appropriately scoped step |
| Previously valid evidence was revoked | Do not reuse old conditions to grant authority |
| Policy has a new version | Apply defined compatibility or revocation rules |
| User's network changes | Evaluate per trust and policy; do not equate with attack |
| Late-arriving old ALLOW message | Do not restore a superseded decision |
| Risk engine timeout | Do not treat as ALLOW |
| Two concurrent completion requests | Allow only one execution of a single-use grant |
| User needs another recovery branch | Route through an accepted workflow without skipping identity verification |

A token bound to a risk decision must answer three questions: **which decision granted this authority, does that authority match the current operation, and is the basis for granting authority still accepted at execution time**. Storing `decisionId` is only the first step; security value comes from enforcing that full relationship.
