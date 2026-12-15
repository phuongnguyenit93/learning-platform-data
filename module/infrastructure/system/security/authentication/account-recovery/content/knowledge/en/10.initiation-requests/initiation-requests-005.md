# Rejecting account recovery requests safely

In the **Initiation Requests** chapter, **Recovery request rejection** is the decision not to allow an initiation request to enter the recovery flow under current conditions. That decision may stem from invalid input, abusive behavior, account policy, lack of a suitable method, or the system's inability to process safely.

In **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY**, users may be losing a password, MFA, passkey, or authentication device. Being overly permissive creates an account-takeover bypass; rejecting without control can lock legitimate owners out of the service. This lesson focuses on the initiation boundary: when to stop a request, when to wait for further conditions, how to respond, and which side effects must strictly never occur yet.

A sound decision must simultaneously maintain three properties: **do not grant privileges exceeding available evidence**, **do not disclose account information to unauthorized callers**, and **do not turn anonymous requests into a tool to disrupt a victim's recovery flow**.

## 1. What does initiation rejection mean?

Lan cannot sign in because she lost the phone containing her MFA app. She submits a recovery request from a computer on a new network. The system sees an unfamiliar device, yet has no proof this is an attacker. Permanently rejecting based solely on a new IP would block the exact scenario account recovery is meant to solve.

In another scenario, an automated script sends thousands of requests to make the service continuously email Lan. If the system treats every call as a valid intent and issues new tokens, an attacker can cause spam, generate load, and disrupt genuine requests.

Therefore, rejection is not merely returning an HTTP code. It is a business decision with a clearly defined scope, reason, time validity, and consequence.

Distinctions must be made:

| Internal outcome | Meaning | Does it automatically permit changing credentials? |
|---|---|---|
| `ACCEPTED` | Accept processing the initiation request under policy | No; evidence is still required in subsequent steps |
| `REJECTED` | This request is not allowed to continue under the current decision | No |
| `DEFERRED` | Temporarily postponed due to rate limits or transient conditions | No |
| `REVIEW_REQUIRED` | Requires a designed review or additional verification workflow | No |
| `UNAVAILABLE` | The system cannot currently make or persist a safe decision | No |

Status names in this article are an illustrative model, not a mandatory status set for every product. A system may use different names, yet must distinguish business rejection from infrastructure errors and from needing additional evidence.

`ACCEPTED` also does not mean the sender has proven account ownership. Successful initiation does not automatically create a sign-in session, remove MFA, or register a new passkey.

## 2. Separating internal decisions from public responses

Unauthenticated callers can enter anyone's email. If the API returns “no account exists”, “account is locked”, or “you have not configured MFA”, the recovery endpoint becomes an account and security-state enumeration tool.

The model should have two layers:

```text
Internal decision
  outcome + reason_code + policy_version + timestamp + scope
                         |
                         v
Mapper based on recipient's authority
                         |
                         v
Safe public response or permitted guidance
```

For example, the following internal reasons can map to a single public message:

```text
ACCOUNT_NOT_FOUND
SELF_SERVICE_NOT_ALLOWED
NO_ELIGIBLE_RECOVERY_CHANNEL
ACCOUNT_POLICY_REQUIRES_REVIEW
IDENTIFIER_RECOVERY_THROTTLED
```

The message might be:

> If the information matches and the request is eligible, instructions will be sent via the registered channel. You can view other recovery options on the help page.

This message does not promise that an email was sent. The public help page must apply generally to everyone, without inferring which authentication factors an account uses from lookup results.

Once the user has provided evidence and received a scoped recovery session, the UI can provide further guidance within the permitted scope. Viewing detailed notifications must be based on specific privileges, not merely knowing an email or a request ID.

Do not assume “returning the same sentence for all cases” is enough. HTTP codes, JSON structure, response length, headers, redirects, polling states, and processing times can all leak differences.

## 3. Categories of causes and handling

### 3.1. Input does not satisfy the contract

Cases such as oversized bodies, malformed JSON, missing required fields, or recovery purposes unsupported by the API can be rejected before looking up the account.

Public errors must speak about the input contract, such as “Request is missing a required field”, rather than “This email does not belong to a customer of the system”. Do not echo raw input data into error messages or free-form logs.

Identifier normalization must follow established policy. Do not arbitrarily transform usernames or email local parts based on a generic assumption and merge two accounts into one. Once the account is found, use the stable internal identifier for server-side decisions.

### 3.2. Request is assessed as abusive

Signals may include high submission rate, number of distinct identifiers, automated sources, rapid purpose switching, or notification budget consumption. The decision may be blocking at the edge, throttling, requiring an anti-automation step, or routing to policy-based review.

CAPTCHAs and browser cookies only assist anti-abuse or context retention. They do not prove the sender has authority to reset a password or remove MFA. Passing a CAPTCHA must never become the sole condition for recovery.

Do not rely solely on a single IP because many users may share NAT; attackers can also rotate IPs. Use multiple layers of limits and signals, while controlling the cost of the risk evaluator itself.

### 3.3. No recovery path suits the purpose

An account may have a notification email, yet policy may forbid using that email as sole evidence to replace MFA. Someone who lost a passkey must also not automatically be downgraded to a weaker method simply because they lack the device.

When no self-service path is suitable, stop the current request or route to a designed additional verification workflow. Manual support workflows require clear criteria, authorization, and auditing; they are not an exception for staff to bypass all checks.

Information that “no eligible channel exists” is a sensitive internal outcome. Without evidence, do not return the list of factors on the account, partially masked phone numbers, or detailed reasons about account-specific policies.

### 3.4. Account policy or status does not permit recovery

Organizational accounts may have to go through the organization's identity provider. A case under takeover investigation may require a dedicated handling path. Self-service requests must not override those policies.

However, it must be clearly defined which locks actually forbid recovery. An account rate-limited from sign-in due to wrong passwords does not necessarily have to be blocked from initiating recovery; conflating those two states lets an attacker trigger a lockout and block the victim's legitimate recovery entry point too.

### 3.5. The system cannot process safely

If challenge state cannot be read, mandatory limits cannot be checked, or decisions cannot be persisted durably, the system must not default to granting continuation. It may return a transient error, hold the request for later processing if durable intake exists, or halt before side effects.

Do not record `REJECTED` meaning “user is ineligible” just because of a database timeout. Infrastructure errors must be categorized properly for retries and operations, while not becoming a way to distinguish whether an account exists.

## 4. Rejection scope must be clearly defined

A rejection decision may affect one HTTP call, one business request, one challenge issuance, or a restricted time window. It should not implicitly expand from a narrow scope to the entire account.

For example, a sender source exceeded the initiation limit. Reasonable behavior is stopping or deferring new initiations per policy. Dangerous behavior is locking the victim's account, revoking all sessions, or invalidating all valid pending recovery tokens simply because an anonymous source kept calling the API.

Invariants at the initiation boundary:

1. Do not change passwords, remove MFA, add passkeys, or change recovery channels without sufficiently strong evidence for the corresponding action.
2. Do not revoke active sessions solely due to an unverified initiation request.
3. Do not let rejecting request B implicitly invalidate request A.
4. Do not overwrite the target, tenant, or purpose of an existing request based solely on client-resent data.
5. Do not automatically extend tokens or reset attempt counts when handling retries or rejections.
6. Do not issue a weaker recovery path solely to bypass a prior rejection decision.

Revoking an active challenge may still be necessary when specific risk is detected. In that case, it must be a policy-permitted state transition with its own scope and justification, rather than a default side effect of every rejected call.

## 5. Designing HTTP status codes and response bodies

No single HTTP code fits every cause. The contract must distinguish public input errors, system errors, and account-related business outcomes.

| Scenario | Possible representation | Condition to preserve |
|---|---|---|
| Invalid JSON or missing required fields | `400` and generic input error | Decision is not based on account existence |
| Body too large | `413` at the API boundary | Do not look up account before blocking |
| Unsupported content type | `415` | Uniform contract for all identifiers |
| Sender exceeds public rate limit | `429`, optionally with `Retry-After` | Apply that limit consistently; do not leak per-account counters |
| Validly accepted for asynchronous processing | `202` with generic message | Proper intake mechanism exists; do not assert email was sent |
| Endpoint processing completed under generic response contract | `200` with generic message | Does not mean recovery was approved |
| Infrastructure temporarily unable to accept or process | `503` or transient error per contract | Do not apply error branch only to real accounts |

These are illustrative design choices. Pick one consistent contract and test every branch; do not treat the table as a rigid mapping rule for all products.

Example response for an accepted, well-formed initiation request:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "If the information matches and the request is eligible, instructions will be sent via the registered channel."
}
```

Do not return `202` to mask complete failure to intake work and silently drop requests. If the contract only confirms the endpoint handled the call without promising further processing, clearly document the meaning of that response.

A common mistake is returning `429` only when a real account's counter exceeds a threshold, while non-existent identifiers always receive `202`. An attacker can send repeated requests and observe the difference. For identifier-based limits, protect both the response and how limits are tracked for non-matching inputs. Internal dispatch can be deferred while keeping a generic response, depending on architecture and policy.

Public retry messages should not disclose exact unlock times or the investigation status of an account. Source-level limits and per-account limits serve different purposes and must be designed separately.

## 6. Decision flow at the initiation boundary

A general processing flow:

```mermaid
flowchart TD
    A[Receive initiation request] --> B{Valid input?}
    B -- No --> C[Public contract error]
    B -- Yes --> D{Edge limits allow?}
    D -- No --> E[Generic rate-limit response per contract]
    D -- Yes --> F[Durable intake or start synchronous processing]
    F --> G[Resolve target and evaluate internal policy]
    G --> H{Decision outcome}
    H -- Accept --> I[Create request and challenge per policy]
    H -- Reject --> J[Record non-privileged continuation denial]
    H -- Defer --> K[Record bounded wait condition]
    H -- Review required --> L[Route to controlled verification workflow]
    I --> M[Map outcome by recipient authority]
    J --> M
    K --> M
    L --> M
```

In an asynchronous architecture, the API can return a generic message after durable intake, while a worker makes the internal decision later. In a synchronous architecture, carefully inspect latency differences across lookup and notification dispatch branches.

Adding a fixed or random delay does not by itself eliminate all timing leaks: error branches, caches, retries, and system load can still differ. Reduce the dependence of the public response path on sensitive outcomes, then measure actual behavior across many cases.

If returning a reference code, design for both account-not-found and rejected cases. Reference lookup endpoints must not disclose “this account has not registered a recovery email” or “sent to phone number ...” when the requester is not authorized to know.

## 7. Persisting decisions and preventing side effects after rejection

An internal decision record may include:

```text
RecoveryInitiationDecision
  decision_id
  recovery_request_id         may be absent if stopped before creating a request
  trusted_tenant_context
  requested_purpose
  outcome
  reason_code
  policy_version
  decided_at
  retry_condition             if outcome permits retrying
  evaluated_state_version     if concurrency control is needed
```

Creating a fake account entity for every non-existent identifier is unnecessary. However, response and anti-abuse mechanisms must handle missing `account_id` cases without leaking or letting arbitrary inputs grow storage unboundedly.

Once a request exists, recording decisions and transitioning states must be conditional. If another flow already completed or changed state, do not overwrite it with a decision computed from stale data.

Transactions and record versioning can follow an illustrative model:

```text
begin transaction
    request = loadAndLockRequest(request_id)
    require request is still eligible for initiation decision

    decision = evaluatePolicy(request, trusted_context)

    if decision is REJECTED:
        transition request to the permitted rejected state
        append structured audit decision
        do not create an active recovery grant
        do not enqueue challenge dispatch

    if decision is ACCEPTED:
        create challenge bound to request, account and purpose
        append dispatch intent to transactional outbox
        append structured audit decision
commit
```

This is pseudocode expressing invariants, not complete implementation code. If the system does not use row locks, conditional updates with version numbers or an equivalent mechanism can be used.

With queues, do not rely solely on deleting a message to stop email dispatch. Consumers must re-read necessary state before executing side effects. A stale event must not reactivate a rejected, expired, or revoked request.

Pre-dispatch checks do not eliminate all races: state can change right after an email is sent. Therefore, token redemption must also verify that the request and challenge remain valid. Receiving an old email must never grant authority to bypass a newer decision.

Do not send emails inside a database transaction and assume a rollback will recall an already-sent email. Dispatch intent and business data must coordinate durably, such as via an outbox; actual sending still requires deduplication and state checks.

## 8. Retries, idempotency, and stale decisions

Users may click send again due to network loss. Retrying the same operation should not create extra tokens, extra emails, or conflicting decisions.

If idempotency is supported, keys must bind to a trusted scope, operation, and business content fingerprint. Client-supplied keys are not proof of account ownership. Reusing the same key with different content must not silently reuse the decision of an old purpose or account.

A recorded rejection outcome can be returned for retries of that same operation within the contract window. This does not mean the account is permanently banned from recovery. When conditions change, creating a new intent or re-evaluating must have an explicit path and remain subject to limits.

Do not do the following upon receiving a retry:

- Extend the lifetime of an existing token.
- Clear failed attempt counters so the sender gets extra guesses.
- Resurrect a rejected or expired request.
- Cancel another request solely because it shares an email with the retrying request.
- Bypass risk checks simply because the previous call timed out.

If the response was lost after commit, the client can retry and safely receive the result from the stored decision. If the transaction did not commit, the system must handle it as an incomplete operation via deduplication mechanisms, rather than inferring from whether an email appeared in an inbox.

Deferral decisions require controlled expiration or re-evaluation conditions. An unbounded retry loop in workers can cause sustained load; use retry budgets and clearly distinguish transient errors from business rejections.

## 9. Preserving a legitimate path for the account owner

Rejections should help users understand the next step within the permitted disclosure level. For callers without evidence, generic guidance can be given: check entered information, wait per public limits, use a saved recovery method, or contact official support channels.

Do not instruct users to try batches of addresses, phone numbers, or accounts to deduce which identifier is valid. Do not suggest emailing arbitrary identity documents to a staff member to bypass checks. If manual identity verification exists, specify the protected intake channel, the genuinely necessary data, and the decision criteria of that workflow.

Opening a support ticket does not automatically grant permission to change credentials. Support staff must see accurate state and permission scopes; claiming “I am the account owner”, a screenshot, or knowledge of public information does not automatically constitute sufficiently strong evidence.

Send notifications about recovery events only to eligible registered channels when policy allows. Never use a new address in the request as the destination for account security alerts. Alerts themselves need rate limits to avoid turning rejection into another spam mechanism.

An initiation rejection does not automatically require signing out users with valid active sessions. If the system has independent grounds to protect sessions upon detecting takeover, that action belongs to the corresponding risk-handling policy and must be recorded separately.

## 10. Auditing and observability without leaking secrets

Logs need to answer: which decision was made, under which policy, for which request, and which side effects were permitted or prevented.

Example of a structured event:

```json
{
  "event_type": "RECOVERY_INITIATION_DECIDED",
  "decision_id": "<internal-reference>",
  "request_reference": "<reference-if-present>",
  "outcome": "REJECTED",
  "reason_code": "SELF_SERVICE_NOT_ALLOWED",
  "policy_version": "<policy-version>",
  "actor_class": "UNAUTHENTICATED",
  "side_effect": "NO_RECOVERY_GRANT_CREATED"
}
```

This internal information is not the body returned to an anonymous sender. Audits require access control, retention periods, and appropriate integrity protections.

Do not log tokens, OTPs, recovery codes, passwords, cookies, or URLs containing secrets. Minimize logging raw identifiers. If linking calls by guessable emails or phone numbers is needed, an unkeyed hash does not make data anonymous; an appropriate protection method is required, such as a keyed fingerprint with controlled access.

Use only finite-cardinality `reason_code` values for aggregate metrics. Do not attach emails, per-request IDs, or client-entered strings as metric labels. This avoids both pushing personal data into observability systems and unbounded label cardinality.

Useful indicators include acceptance rates, rejection rates, deferrals, infrastructure errors, actual notifications emitted, and the rate of legitimate users routed to support. A high rejection rate does not automatically prove the system is safer; it may reflect a policy obstructing real users.

## 11. Scenario: an attacker tries to cancel the victim's request

Lan created request A and is waiting to finish verification. An attacker who knows Lan's email continuously creates requests B, C, and D from multiple sources. After exceeding limits, the new requests are rejected.

A flawed design has a rule: “When a request is suspected, revoke all recovery tokens and lock the account”. Without knowing token A, the attacker can still disrupt Lan's recovery process. If each blocked attempt also sends an alert email, Lan's inbox gets flooded too.

A better design preserves boundaries:

```text
Request A: state and challenge managed under A's policy
Requests B/C/D: rejected or deferred within their respective scopes
Sending budget: protected across multiple rate-limit layers
Existing sessions: altered only with independent grounds and policy
```

If new signals are strong enough to warrant revoking A, the system executes a separate revocation decision with justification and audit. Do not treat the existence of rejected anonymous requests as default evidence that A is invalid.

This scenario shows that anti-abuse must account for both excessive request volume and abusing the rejection mechanism itself to cause denial of service to the account owner.

## 12. Behaviors to verify during implementation

The following table describes expected behaviors; these are not test results run within this lesson.

| Scenario | Required behavior |
|---|---|
| Validly formatted email with no account | Public response does not disclose lookup result |
| Real account ineligible for self-service | Keep policy info internal; provide guidance matching recipient authority |
| Existing-account vs. no-account branches | Compare status codes, body, headers, redirects, timing, and polling for leaks |
| Malformed JSON or oversized body | Stop at the boundary per contract without querying accounts |
| Sender source exceeds limit | Block or defer within proper scope; do not lock victim's account |
| Per-identifier limit exceeded | Do not use differing responses to disclose identifier existence |
| One valid request pending, another request rejected | Do not automatically invalidate the valid request or its challenge |
| Client retries after decision commits | Preserve idempotency semantics; create no extra side effects |
| Same idempotency key with different purpose | Do not use old decision to process new purpose |
| Worker receives stale event for a revoked request | Issue no new privileges; token usage still checks state |
| Cannot persist decision or check required policy | Do not grant by default; classify transient errors accurately |
| Device or IP differs from history | Evaluate via multiple signals and eligible recovery paths, do not infer identity from IP alone |
| User lost MFA but still has email | Only accept evidence meeting the policy for removing/replacing MFA |
| Sender completes CAPTCHA | Only updates anti-automation assessment; no credential change authority yet |
| Request rejected and user contacts support | Support workflow maintains separate evidence requirements and audit |
| Anonymous request rejected | Existing password, MFA, passkey, recovery channels, and sessions are not automatically altered |

When designing recovery request rejection, clearly define **what is stopped**, **within what scope the decision applies**, **what the recipient is allowed to know**, and **what conditions permit retrying**. Those answers must be reflected in the system's state, responses, and side effects so account protections do not become another path for takeover or disruption.