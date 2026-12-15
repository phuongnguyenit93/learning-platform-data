# Token replacement event

## 1. Replacing a token is changing usage authorization

In an account recovery flow, a **token replacement event** records that the system has put a new token into active use in place of a previous token within a defined scope. This event must reflect a state change finalized on the server. Generating a random string or sending another email is not sufficient to conclude that a token has been replaced.

For example, a user holds a recovery link containing token T1. They request a new link and the system accepts replacing T1 with T2. Under a policy allowing only one active token in the flow, once the replacement transaction completes:

- T1 can no longer be used to obtain recovery permissions, even if the deadline originally associated with T1 has not elapsed.
- T2 has a new secret, its own lifetime, and the same authorized permission scope.
- The server stores the relationship T1 → T2 for investigation without writing either token's secret into logs.
- A duplicate request caused by connection loss does not automatically create T3.

What must be protected is the permission to reset a password or continue a specific verification step. Replacing a token does not by itself prove the requester is the account owner, grant permission to bypass MFA, or allow registering a new passkey.

OWASP requires password reset tokens to be generated from a cryptographic random source, stored securely, time-limited, single-use, and protected against excessive automated requests. These are the foundational properties for designing token lifecycles. [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

The event, state, and transaction model below is an illustrative design for account recovery; it is not a mandatory schema prescribed by OWASP.

## 2. Distinguishing operations commonly lumped together as "resend"

| Operation | Does the token secret change? | Previous token state | Meaning |
| --- | --- | --- | --- |
| Retry sending the same message | No | Unchanged if still valid | Recover from delivery failure of an existing issuance |
| Replace the active token | Yes | Transitions to unusable | Issue a new secret within the authorized scope |
| Extend token expiration | Possibly not | May remain active | Extend lifetime of old permission; requires separate policy |
| Start a new recovery flow | Usually yes | Follows cross-flow policy | Create a new context, not merely swap a token |
| Consume token | Does not create a replacement token by default | Used | Exchange proof of token possession for an action or limited permission |
| Revoke due to suspected secret exposure | Not necessarily a new token | Revoked | Block old permission; re-issue only if recovery conditions still hold |

A "Resend" button in the UI must map clearly to server behavior. If it only retries the delivery task, do not record a token-replaced event. If it issues a new secret, the user needs to understand that the old link may stop working.

When the server stores only a one-way verification value, it cannot recover the original token from that value to resend it. Delivery retry capability must be designed at token issuance time, or the system must perform a controlled new issuance.

## 3. Defining the exact replacement scope

An account may simultaneously have multiple recovery-related activities. For example:

- A password reset flow.
- An additional verification flow for a lost MFA app.
- A workflow for a lost device holding passkeys.
- A support request under manual review.

Tokens from these flows must not implicitly transfer permissions to one another. Before replacing a token, the server must determine the scope from trusted data, such as:

~~~text
scope = tenant_id + account_id + purpose + recovery_flow_id
~~~

Where:

- `tenant_id` preserves boundaries between organizations in multi-tenant systems.
- `account_id` is the target account resolved by the server.
- `purpose` is the permitted action or verification step.
- `recovery_flow_id` distinguishes different recovery requests.

An unguessable flow identifier reduces enumeration risk, but by itself does not replace the decision permitting token replacement. The system must still evaluate the recovery route, existing evidence, and anti-abuse policies.

A **cross-flow** policy must also be declared explicitly. Enforcing one token per flow does not mean the account has only one password reset token across the entire system. If the requirement is "the latest token for this account and purpose is the only valid one," the synchronization boundary must span all flows within that scope.

Do not run an "invalidate all tokens for the account" statement for every resend if the actual request only replaces one token in one flow. Conversely, do not replace only one flow's token when an incident requires revoking all recovery permissions for the account.

## 4. Invariants of the illustrative model

This lesson uses the policy: **each open flow has at most one active token, with no overlap window after replacement**.

Invariants to preserve include:

1. A successful replacement invalidates the old token and activates the new token in the same transaction.
2. The new token has an independent secret, not derived from the old token via a predictable transformation.
3. The new token must not broaden the flow's purpose, account, delivery channel, or permission level.
4. A replaced token does not return to active status because email delivery fails.
5. A retry carrying the same operation identity does not increment the token generation again.
6. Every token swap remains subject to the flow's overall deadline and anti-abuse budget.
7. Token acceptance relies on current server state, not solely on event notifications or cached data.

A system may choose to allow multiple concurrent tokens within a bounded scope. In that case, it must clearly define the maximum count, overlap window, and how the group is consumed or revoked. Never claim "the old token is replaced immediately" while silently continuing to accept it.

If the reason for replacement is suspected exposure of the old token, keeping that token valid during an overlap window can defeat the purpose of replacing it.

## 5. Token state and flow state

A minimal token model can use:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Issued and finalized successfully
    ACTIVE --> REPLACED: Next token finalized
    ACTIVE --> CONSUMED: Exchanged for permission or action
    ACTIVE --> REVOKED: Revoked per policy
    ACTIVE --> EXPIRED: Lifetime elapsed
~~~

`REPLACED`, `CONSUMED`, `REVOKED`, and `EXPIRED` are all rejected for recovery, but for different reasons. Distinguishing them helps investigate incidents properly instead of lumping every case into "invalid code."

Do not wait for a background job to change status to `EXPIRED` before rejecting expired tokens. Time conditions must be checked directly upon acceptance:

~~~text
token.state == ACTIVE
and server_now < token.expires_at
and token.id == flow.current_token_id
and token.generation == flow.current_generation
and flow.state == OPEN
and scope_and_policy_still_allow_the_action
~~~

Flow state must be managed separately. For example:

| Flow state | Can a token be replaced via a normal command? |
| --- | --- |
| OPEN, active token still valid | Yes, if policy permits |
| OPEN, but token has expired | Follow the defined reissuance or restart branch |
| REDEEMED, limited recovery permission created | Do not automatically reopen via a resend operation |
| COMPLETED | No |
| CANCELLED or blocked due to risk | No, until another valid decision is made |

In this lesson's example, the replacement command applies only to a still-valid active token in an `OPEN` flow. Expired tokens are handled by a reissuance branch or new flow rather than rewriting history to pretend the old token never expired.

## 6. Storing enough data to explain replacements

A token record can contain:

~~~yaml
token_id: tok_b
flow_id: flow_42
generation: 8
purpose: PASSWORD_RESET
state: ACTIVE
verifier: "<verification-value; not-the-raw-token>"
issued_at: "2026-11-23T03:00:00Z"
expires_at: "2026-11-23T03:10:00Z"
replaces_token_id: tok_a
replaced_by_token_id: null
~~~

The identifiers and lifetimes above are illustrative only. They do not represent a lifetime configuration suitable for every system.

The corresponding flow stores at least:

~~~yaml
flow_id: flow_42
state: OPEN
current_token_id: tok_b
current_generation: 8
revision: 19
absolute_deadline: "2026-11-23T03:20:00Z"
~~~

The two counters have distinct roles:

- `generation` increments when changing the active token.
- `revision` increments whenever the flow aggregate undergoes a relevant state change, including replacement, consumption, or cancellation.

Do not use `generation` as the sole version across all events. A flow can be cancelled after issuing generation 8 without creating generation 9; consumers still need to recognize the newer cancelled state.

Account scope, tenant, purpose, verification method, and delivery channel must be bound in server-side data. If the client also sends these fields, they must be cross-checked; never use them as the source of truth over the stored record.

## 7. Events must describe a committed change

A secret-free event might look like:

~~~json
{
  "event_id": "evt_719",
  "event_type": "RecoveryTokenReplaced",
  "schema_version": 1,
  "flow_id": "flow_42",
  "flow_revision": 19,
  "purpose": "PASSWORD_RESET",
  "previous_token_id": "tok_a",
  "replacement_token_id": "tok_b",
  "previous_generation": 7,
  "replacement_generation": 8,
  "reason": "USER_REQUESTED_NEW_LINK",
  "command_id": "cmd_58",
  "occurred_at": "2026-11-23T03:00:00Z"
}
~~~

The fields answer distinct questions:

| Field | Question answered |
| --- | --- |
| `event_id` | Has this message already been processed? |
| `command_id` | Which operation triggered this replacement? |
| `flow_id` | Which flow does the change belong to? |
| `flow_revision` | Does this change come before or after a known state? |
| Token ID pair | Which token replaced which token? |
| Generation pair | How did the token version increment? |
| `reason` | Why did policy approve the replacement? |
| `occurred_at` | Server-clock time the change was recorded |

Do not include raw tokens, full URLs containing tokens, verification values, or identity verification data in this event. Even internal IDs that are not token secrets still require restricted access permissions and retention periods.

Specifically, `RecoveryTokenReplaced` is not a command telling another service "start invalidating the old token upon receipt." Under this model, invalidation already completed in the authoritative state store before the event was emitted. Consumers may update history, send notifications, or refresh projections, but their lag must never extend T1's permissions.

## 8. Finalizing replacement with an atomic transaction

One implementation uses the flow record as the shared synchronization point for replacement, consumption, and cancellation operations. The pseudocode below illustrates business boundaries only; it is not production-ready service code.

~~~text
replaceCurrentToken(serverContext, command):
    enforceTrafficAndAbuseControls(serverContext, command)

    allowedScope = resolveAllowedRecoveryScope(serverContext, command)
    requireReplacementAllowedByPolicy(allowedScope, command)

    newSecret = generateCryptographicallyRandomSecret()
    newVerifier = deriveVerifier(newSecret)
    newTokenId = generateIndependentTokenId()

    transaction:
        flow = lockFlowInAuthoritativeStore(allowedScope.flowId)

        previous = findCommandReceipt(flow.id, command.commandId)
        if previous exists:
            requireSameAuthorizedContextAndRequestFingerprint(previous, command)
            return previous.nonSecretOutcome

        require flow.state == OPEN
        require serverNow() < flow.absoluteDeadline
        require flow.currentGeneration == command.expectedGeneration

        oldToken = lockToken(flow.currentTokenId)
        require oldToken.state == ACTIVE
        require serverNow() < oldToken.expiresAt
        require oldToken.generation == flow.currentGeneration
        requireCurrentPolicyAndScopeStillAllowReplacement(flow, command)

        newExpiry = min(
            serverNow() + configuredTokenLifetime,
            flow.absoluteDeadline
        )
        require newExpiry > serverNow()

        markReplaced(oldToken, newTokenId)
        insertActiveToken(
            newTokenId,
            newVerifier,
            flow.currentGeneration + 1,
            newExpiry,
            oldToken.id,
            allowedScope
        )
        advanceCurrentTokenAndFlowRevision(flow, newTokenId)

        deliveryRef = persistProtectedDeliveryEnvelope(
            newSecret,
            approvedDestinationSnapshot(flow),
            newTokenId,
            newExpiry
        )
        saveDeliveryJobToOutbox(deliveryRef, flow.id, flow.revision)
        saveReplacementEventToOutbox(withoutSecrets())
        saveCommandReceipt(command, nonSecretAcceptedOutcome())

    return nonSecretAcceptedOutcome()
~~~

Key points to note:

- Persisting the new token, marking the old token, updating the active pointer, saving the receipt, and writing the outbox all sit within the same commit boundary.
- Permission to replace must be re-checked against current state inside the transaction; prior check results may already be stale.
- Two operations targeting the same generation must contend at the same synchronization point. With `expectedGeneration`, only the operation matching the current version is finalized.
- A secret generated beforehand for a transaction that fails must never be sent or accepted as an issued token.
- Never call an email provider while holding database locks.

Idempotency receipts must be bound to the exact authorized context, flow, operation type, and request content. A client-supplied `command_id` is not permission to access someone else's receipt.

When receiving the same request again, return the stored non-secret outcome or appropriate status; do not create a new token simply because the application no longer holds the original token in memory. If that operation's token was subsequently replaced again, the retry response also must not claim the old token is still valid.

If the uniqueness scope is "one token across the entire account and purpose," locking a single flow is insufficient. A coordinating record or constraint covering that broader scope is required.

## 9. Race condition between token replacement and consumption

Suppose T1 is the active token and two requests arrive nearly simultaneously:

- A wants to use T1 to receive password reset permission.
- B wants to replace T1 with T2.

If A only checks T1 before the transaction while B mutates token state without coordinating with A, both can act on a stale snapshot.

With a shared synchronization point, there are two clean outcomes:

### A consumes first

A locks current state, verifies the secret and conditions, consumes T1, and transitions the flow to having exchanged the token for a limited permission. B then sees the flow is no longer `OPEN` and cannot automatically reopen it to issue T2.

If the workflow needs to restart, it must go through a dedicated operation designed with policy for previously granted permissions.

### B replaces first

B finalizes T1 as `REPLACED` and T2 as the active token. A checks state under the same synchronization mechanism, sees T1 is no longer valid, and grants no permission.

That A computed the correct digest for T1 earlier does not keep T1 usable. Knowing the right secret and being permitted to consume at the current moment are two separate conditions.

~~~text
Knowing T1's exact secret
        +
T1 is still active and permitted for use when finalized
        +
Successful consumption under concurrency constraints
        =
Recovery permission may be granted within approved scope
~~~

The same constraint must apply to flow cancellation or risk-based revocation. Synchronizing only "replace vs. replace" while ignoring "replace vs. consume" still leaves a gap.

## 10. Sending the new token without corrupting committed state

Sending email or SMS happens outside the database transaction. It can fail, repeat, or arrive out of order. The outbox persists the send intent alongside business changes so delivery can be retried after commit.

One issue must be resolved explicitly: the delivery service needs the raw token, while the verification record should store only a verification value.

One option is keeping the token in an **encrypted delivery envelope** with narrow read access and a short lifetime. The outbox holds only a reference to the envelope. Decryption keys are not stored alongside encrypted data in a way where reading one table suffices to obtain the secret.

The envelope must be bound to the token ID, expiration, and an approved destination snapshot. Never let a delivery worker pick a new email from arbitrary client-supplied content. Once delivery retries are no longer needed, or upon expiration, secret delivery data must be purged per policy.

This remains a storage location for a recoverable bearer secret. Encryption does not turn it into data safe to freely place in logs, traces, or dead-letter queues.

The delivery worker can check whether the token is still active before sending to reduce stale emails. However, the token can be replaced immediately after that check. Therefore:

- Pre-send checks cannot guarantee the email will still hold the latest token when it reaches the inbox.
- An old email arriving late must never bring an old token back to life.
- UI messages should help users understand why a replaced link is no longer usable.
- If sending T2 fails, the system retries the authorized task or guides the user through an appropriate continuation path; never restore T1's validity.

If the process loses connectivity after commit but before returning the HTTP response, the saved receipt and outbox must suffice to continue the same operation. Never infer from "the client did not receive a response" that the transaction never happened.

## 11. Duplicate events, out-of-order events, and caches

Event systems can deliver the same message multiple times. Consumers must deduplicate by `event_id` or an equivalent mechanism, and tasks creating side effects need appropriate dedicated idempotency.

Example:

~~~text
Flow at revision 19: T1 replaced by T2
Flow at revision 20: T2 replaced by T3

Consumer receives revision 20 first, then revision 19.
~~~

The active projection must not roll back to T2. If a consumer needs a complete snapshot, it can re-read authoritative state when detecting a missing revision. If a consumer must execute every side effect in order, merely dropping old events by comparing revisions is not enough; it also needs gap tracking and handling.

Audit history can store both events under their own identifiers while the projection reflects only the latest state. These two needs should not be collapsed into a "last write wins" update based on message arrival time.

In particular, a cache that has not yet received an invalidation notice must not keep granting permission for T1. In this lesson's model, consumption reads and finalizes conditions in the authoritative state store. Events serve only to synchronize read replicas or operational views.

A signed self-contained token also does not inherently know it has been replaced. Its signature and expiration may remain cryptographically valid. If immediate invalidation before expiration is required, authoritative state, version, or revocation checks are needed.

## 12. Never let token replacement become a recovery-blocking tool

A design where "anyone knowing an email can keep issuing new tokens and invalidating prior ones" lets someone else invalidate a user's link before they can open it.

Therefore, unverified public requests should not automatically have authority to cancel all existing recovery workflows. Replacement decisions must combine route policy, rate controls, and flow-bound evidence.

Measures that can work together include:

- Rate limiting by target account, flow, origin, and relevant risk scope.
- Cooldowns between issuances, with a cap on replacements per flow.
- Identifying duplicate requests caused by user clicks or network retries instead of issuing extra tokens.
- Protected flow-continuation evidence matching the permission level, when the recovery route can provide it.
- Additional risk handling when changing devices, delivery channels, or verification methods.
- Public responses avoiding disclosing account existence or details of active tokens.

Flow-continuation evidence need not be a full login session, since the user may have lost login capability. It must be defined appropriately for the recovery route and never turn a flow ID alone into proof of account ownership.

Do not reset failed-attempt counters to zero merely because generation incremented. Otherwise, an attacker guessing short codes could use replacement to obtain an unlimited guessing budget.

Similarly, a new token must not extend the same flow indefinitely:

~~~text
new_token.expires_at =
    min(server_now + token_lifetime, flow.absolute_deadline)
~~~

Once the overall deadline expires, the flow must follow the defined termination or restart branch. Starting a new flow must still remain subject to abuse controls at account and related scopes; it must not wipe prior risk history.

## 13. Relationship to sessions, MFA, and passkeys

Replacing a recovery token does not automatically alter the state of login sessions. Nor does it automatically revoke a previously granted limited permission if that permission lives in a separate record.

Two scopes must be decided explicitly:

| Change | Policy to define |
| --- | --- |
| Replacing only an unconsumed secret | Old token becomes invalid; existing login permissions handled separately |
| Restarting or replacing an entire recovery process | Can old evidence and limited permissions still be used? |
| Revocation due to suspected account compromise | Should security version be incremented, sessions terminated, or additional verification required? |
| Password reset succeeded | Related tokens and sessions handled per recovery-completion policy |
| Preparing to replace MFA or register a passkey | Is collected evidence sufficient for this action? |

If policy requires invalidating already-granted recovery permissions as well, those permissions must be tied to a version or state that can be re-checked at sensitive actions. Updating only `flow.current_token_id` while continuing to accept old recovery sessions will miss that goal.

Conversely, an unverified resend request must not automatically sign out the entire account. That is a far broader side effect than reissuing a link.

In lost-MFA or lost-passkey-device flows, a new email containing T2 only continues the step that the email channel is authorized to prove. It does not elevate assurance high enough to remove all protective factors. Purpose and permission levels must be preserved across both token replacement and limited-session creation.

## 14. Operational outcomes that must be explainable

| Scenario | Behavior aligned with the model |
| --- | --- |
| User requests replacing an active token | Commit the new token and invalidation of the old token together |
| Same request resent after timeout | Use bound receipt; do not auto-create the next generation |
| Two different requests both target generation 7 | Commit only the request matching current version; handle the other as conflict |
| T1 consumed before replacement command | Do not automatically reopen a flow that already exchanged the token |
| T1 replaced before consumption request | Reject T1 even with valid secret and unexpired time |
| T1 email arrives after T2 email | T1 remains invalid; do not infer state from email arrival order |
| Sending T2 fails after commit | Retry authorized delivery; never restore T1 |
| Outbox redelivered | Consumers do not produce duplicate out-of-policy side effects |
| Consumer receives stale event late | Do not roll back active projection |
| Authoritative state store unavailable at consumption | Do not grant permission from cache that may still hold T1 |
| New token remains within old flow | Retain overall deadline and abuse history |
| Email token replaced in lost-MFA flow | Preserve the email channel's evidence scope |

Investigative logs should allow tracing from command to transaction, token ID, generation, revision, and delivery task. Reason codes such as `VERSION_CONFLICT`, `FLOW_CLOSED`, or `DELIVERY_FAILED` are useful in internal records; they need not be exposed verbatim to unverified callers.

A token replacement event is meaningful when the system can simultaneously answer: which token lost permission, which token is currently active, in which scope replacement occurred, and which state governs the next usage attempt. A new token fulfills its role only when those answers stay accurate across retries, delayed delivery, and concurrent requests.