# Recovery Discovery Result Consistency

In the **Recovery Discovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, discovery is the step that determines which recovery methods a user can use to proceed. Users may have lost a password, an MFA phone, a passkey, or an authentication device. The system must guide them along the right route while limiting account enumeration and preventing attackers from exploiting stale data to choose a weaker recovery path.

**Discovery result consistency** is consistency across the discovery result, the level of evidence the user has provided, the account's security state, and execution decisions in the next step. An option shown on screen describes capability only at the time of evaluation; it does not by itself authorize resetting a password, removing MFA, or creating a login session.

Example: at 09:00, the system allows sending a code to a verified phone number. At 09:01, the account owner removes that number using a valid session. At 09:02, the old discovery screen is still open. Consistency requires the server to detect that the option is no longer valid before issuing a new challenge. The UI still displaying a button must not resurrect a revoked phone number.

## 1. Three Questions a Discovery Result Must Answer

A result can be data-accurate yet still wrong for security. Distinguish three questions:

1. **What has the account registered?** This covers passwords, MFA, passkeys, backup codes, contact channels, and support workflows.
2. **Which methods are eligible in the current context?** Policy, risk level, waiting periods, and existing evidence may exclude some registered factors.
3. **What is permitted to be disclosed to the requester?** Before sufficient evidence exists, a list of factors or contact addresses can expose account existence.

Only the intersection of all three questions forms the displayed result. "Registered," "permitted to use," "permitted to disclose," and "still accessible by the user" are distinct attributes.

A still-registered passkey does not prove the user still has the device holding it. A verified email does not prove the mailbox is still accessible. Clicking "I no longer have my phone" only provides routing input; that action does not increase trust or automatically unlock MFA removal.

## 2. Consistency Dimensions to Guarantee

| Consistency Dimension | Requirement | Incorrect Example |
| --- | --- | --- |
| Across requests | Same state and context yield semantically equivalent outcomes | Clicking reload surfaces a method that was prohibited |
| Across screens | UI, method-selection API, and challenge-issuance API enforce one policy | UI hides SMS, yet calling the API directly still sends it |
| Over time | Security-impacting changes must be checked before sensitive actions | A removed channel still receives codes from an old selection |
| By evidence level | Detail and usage rights increase with accepted evidence | Entering only an email already exposes a partially masked phone number |
| Within transactions | Precondition checks and side effects share a consistent boundary | Validating a channel, then it gets revoked before writing the challenge |
| Across service nodes | Slow replicas or caches must not reopen revoked authority | Node A rejects while Node B still issues a code |
| On external side effects | Retries must not accidentally create multiple challenges or sends | Double-clicking sends two codes and invalidates the first without explanation |

Consistency does not mean every user always receives the same list or every call returns identical bytes. Risk may rise, lifetimes may expire, or policy may change. When that happens, changing results are correct if backed by a valid cause and handled safely.

Nor should all display data be forced into a strict synchronous model. Descriptive details may lag within acceptable limits. Decisions to issue challenges or accept evidence must satisfy safety preconditions at the execution point defined by the design.

## 3. Public Consistency and Anti-Enumeration

Before the requester proves adequate access rights, discovery often starts with an email or username. If the system returns results like these, an attacker can build lists of accounts and authentication factors:

```text
Unregistered email -> 404, "Account not found"
Registered email   -> 200, "Choose SMS or email"
Account with MFA   -> 200, "Additional verification code needed"
```

A cautious design uses an equivalent public response contract:

```http
HTTP/1.1 202 Accepted
Cache-Control: no-store
Content-Type: application/json

{
  "message": "If the details match, recovery instructions will be sent via a registered channel.",
  "flowId": "opaque-flow-handle"
}
```

`flowId` must be unpredictable, expiring, and carry no implication confirming account existence. If the API always returns a flow handle, the design also needs a neutral context for non-matching identifiers; do not let the very next call distinguish them immediately by whether the handle exists. This public handle only tracks the flow; it is not proof of account ownership.

Equivalence must cover HTTP codes, JSON structure, optional fields, messages, redirects, cookies, and the behavior of subsequent public steps. A field like `hasRecoveryOptions: true`, method counts, partially masked email addresses, or special wait timers for existing accounts can also break this goal.

Latency is a signal as well. Offload notification delivery to background processing, minimize divergent execution branches, and evaluate latency distributions across input groups. Adding a fixed sleep or random delay does not by itself eliminate all inference channels. Side effects like emails sent to registered mailboxes must be governed by abuse controls, rather than reflected as confirmation signals on public APIs.

Once suitable evidence exists, the system can reveal further details per policy. Permission to view a contact hint and permission to use that channel to complete recovery must still be evaluated separately. A link proving email access is not automatically enough to remove MFA or replace a passkey.

## 4. Result Model: A Scoped, Expiring Snapshot

A server-side model may include:

| Attribute | Meaning |
| --- | --- |
| `flowId` | Random handle tied to a recovery flow |
| `subjectRef` | Internal account reference, omitted from public responses |
| `purpose` | Specific purpose such as password reset or lost-MFA recovery |
| `proofContext` | Accepted evidence, scope, and verification timestamps |
| `recoveryRevision` | Version of state affecting account recovery |
| `policyVersion` | Policy version used to produce the result |
| `evaluatedAt`, `expiresAt` | Evaluation time and snapshot lifetime boundary |
| `options` | Choices filtered by policy and disclosure permissions |
| `state` | States such as `DISCOVERED`, `CHALLENGE_PENDING`, `EXPIRED` |

This is a suggested design model, not a mandatory API contract. None of these attributes need to be returned wholesale to the browser.

Each choice carries an unpredictable `optionHandle`, resolved strictly within the exact flow. Handles must not embed real phone numbers, allow arbitrary `factorId` selection, or work for other accounts or purposes. Even if a handle is signed and tamper-proof, it can still go stale; signatures do not replace checking current state.

Once an allowable evidence level is reached, the response might be:

```json
{
  "flowId": "flow-f83...",
  "expiresAt": "2026-11-23T09:05:00Z",
  "options": [
    {
      "optionHandle": "option-a91...",
      "label": "Use backup code",
      "nextAction": "SUBMIT_RECOVERY_CODE"
    }
  ]
}
```

Do not include backup codes, recovery tokens, TOTP secrets, or internal identifiers in discovery results. The content of `label` must obey disclosure permissions at the time the result is returned.

Separating purposes is also vital. Password recovery for an account that still has MFA differs from recovery when MFA itself is lost. An option valid for the first purpose must not automatically be reused to bypass requirements of the second.

## 5. What Invalidates an Old Result?

Designs must list events that affect recovery eligibility. Expiration is not the only event that invalidates a result.

- The account owner removes or changes an email, phone number, or authentication device.
- Backup codes were used, revoked, or regenerated as a new set.
- A passkey is revoked, the account is security-locked, or compromise-response workflows start.
- Another flow completed recovery, changed credentials, or incremented the security version.
- Policy for the recovery purpose changed, or current evidence exceeded its acceptance window.
- A newly added channel is in a waiting period and thus not yet eligible for recovery, even though present in the profile.
- A new risk assessment demands extra evidence or pauses the operation.

A monotonically increasing `recoveryRevision` per account can be maintained whenever relevant state changes. This version must update in the same transaction as the security data it represents. Do not rely on a low-resolution timestamp assuming all concurrent edits can be distinguished.

`policyVersion` addresses a different change class: many accounts affected by a new policy simultaneously. Dynamic risk signals may require re-evaluation rather than merely comparing a version number. If a decision depends on multiple data sources, define the authoritative source and mechanisms to detect stale decisions.

Not every profile edit needs to invalidate discovery. Changing an avatar rarely affects recovery rights. Overly broad version scopes force users to restart repeatedly; overly narrow scopes cause security changes to be missed.

## 6. From Display to Execution: Where to Re-Check?

There are at least three decision points:

1. **Building the discovery result:** fetch state, filter options, and apply disclosure rules.
2. **Selecting a method or issuing a challenge:** re-check flow, evidence, channel, policy, version, and abuse limits.
3. **Accepting evidence and completing recovery:** verify challenge validity, consume it once, and check authority to apply the specific change.

One check at the beginning cannot suffice for the entire chain. This is a time-of-check to time-of-use problem, commonly called TOCTOU.

```mermaid
sequenceDiagram
    participant U as User
    participant R as Recovery service
    participant S as Authoritative state
    U->>R: Request discovery
    R->>S: Read state and revision
    S-->>R: Eligible data, revision 41
    R-->>U: Bounded, expiring options
    Note over S: Owner removes a channel, revision becomes 42
    U->>R: Select optionHandle from old result
    R->>S: Check current revision and conditions
    S-->>R: Revision 42, old option invalidated
    R-->>U: Prompt to refresh options
```

A "options need refreshing" response should only appear in contexts where the requester is permitted to know that flow's state. For public requests lacking sufficient evidence, detailed errors must still map onto the neutral response contract.

When results go stale, do not automatically fall back to email, SMS, or support merely because it is the remaining method. Re-evaluate and require the user to choose within the new scope. Losing an option is no reason to lower identity verification requirements.

## 7. Transaction Boundaries and Concurrency Handling

Suppose the server executes:

```text
1. Read that SMS is still valid.
2. Release connection or switch to another task.
3. Create SMS challenge.
```

A phone-number revocation can happen between step 1 and step 3. Re-checking only matters if the check outcome is bound to the challenge-creation operation.

When data resides in one transactional store, use account-level locking or version-conditioned updates. The pseudocode below illustrates the boundary, not library code to deploy verbatim:

```text
selectOption(flowId, optionHandle, idempotencyKey, clientContext):
    validate format, flow context, and abuse controls
    evaluate risk under current policy

    in transaction serializing security changes for the account:
        load flow and authoritative state
        check account is not barred from performing action
        check flow is unexpired, unfinished, and matches purpose
        check evidence remains accepted for that purpose

        if same idempotencyKey already exists in same flow and same action:
            check previously created side effect is still permitted to use
            return outcome of that operation; do not create a new challenge

        if flow is no longer in a state allowing method selection:
            return state-handling outcome; do not create a new challenge

        if revision or policy no longer matches:
            return prompt requiring re-discovery; do not issue challenge

        resolve optionHandle within exact flow
        re-check factor and required evidence level
        verify risk decision remains valid at execution time
        create expiring challenge bound to flow, account, factor, and purpose
        transition flow to CHALLENGE_PENDING
        persist idempotency result and delivery event in outbox
    end transaction

    background worker delivers notification from outbox
```

This pseudocode assumes policy and risk decisions have mechanisms to confirm validity at write time. If risk signals come from an external service, calling that service before the transaction does not create atomicity. Define decision lifetimes, versions, or extra verification mechanisms appropriately; never hold database locks while waiting on unbounded network calls.

If factors live in other services, design state-confirmation protocols or version checks against the exact authoritative service. Reading from arbitrary replicas and opening a local transaction does not produce a system-wide consistent snapshot.

An outbox ties challenge creation to delivery intent. It does not guarantee the provider sends only once; the sender must handle retries and deduplication. If revocation occurs after a valid challenge was created, an in-flight notification may still arrive. Verification must reject challenges invalidated by policy rather than treating code receipt as sufficient.

## 8. Distinguishing Three Easily Confused Data Types

| Type | Role | Must Not Be Inferred |
| --- | --- | --- |
| Discovery result | Describes continuable paths within a scope | Authority to alter credentials |
| Verification challenge or token | Collects evidence for a specific purpose | Authority to skip all remaining factors |
| Post-verification narrow recovery grant | Permits one policy-accepted action | Full login session or administrative authority |

Discovery can be reloaded multiple times within its lifetime, whereas single-use verification secrets must be consumed atomically. Never mark a token used simply because an email scanner or browser opened a GET page; separate page loading from side-effecting confirmation actions per flow design.

An evidence record inside a flow is a verified outcome, not a copy to reuse the original token. The system must specify how long that evidence remains usable and which security changes invalidate it.

Upon completing recovery, decisions to revoke existing sessions, refresh tokens, trusted devices, or recovery grants must follow the operation's policy. Discovery must never create a login session automatically. Two concurrent requests using the same backup code must result in at most one successful consumption, even when both started from a valid discovery result.

## 9. Retries, Multiple Tabs, and Multiple Flows

Users may double-click, refresh pages, or open two tabs. These normal behaviors must produce understandable outcomes and never grant extra privileges.

- **Same request resent:** idempotency keys must be scoped to flow and operation, bound to request payload. Same key with a different method must not silently reuse the old outcome.
- **Two concurrent selections:** if design allows only one active challenge in a flow, state transitions must be atomic. One request wins; the other receives current state or must refresh options.
- **Two flows for the same account:** explicitly define up to which stage they may coexist. Completing one recovery can increment the security version and invalidate remaining flows or recovery grants.
- **Reloading discovery:** must not infinitely extend evidence lifetimes. A new snapshot's TTL must not automatically renew tokens or already-verified evidence.
- **Out-of-order responses:** the UI applies only the response for the current request; stale late responses must not overwrite a newer list. This aids UX while the server must still validate every selection itself.

Idempotency must never resurrect a revoked challenge. A retry record may describe an effect that occurred, yet continuing to use that effect remains subject to current expiration and revocation checks.

## 10. Caches, Replicas, and Service Degradation

Discovery results often contain private, context-dependent data. Avoid shared caching for personalized responses; `Cache-Control: no-store` is part of browser and proxy control, not a replacement for server-side authorization. If the app uses service workers or private state stores, manage data there too.

Internal caches, if used, should key by account or internal reference, purpose, evidence level, and decision versions. Never use a cache key containing only an email address and return the same result to every caller.

Cache-invalidation messages can be delayed or lost. Thus short TTLs and cache purges are only assists; challenge creation and recovery completion still require checking authoritative state or a defined sufficiently strong consistency mechanism.

Pay special attention to UX right after a user edits security factors. A lagging replica may re-display a just-removed channel. Use primary reads, minimum version requirements, or appropriate routing to avoid stale reads. If sufficiently fresh state is unavailable, never assume old factors remain valid.

When required policies, factors, or risk decisions cannot be read, the outcome must express an undetermined state internally. Never turn a timeout into "account has no MFA" or "no passkeys left," as that can open a weaker recovery route. The UI may suggest retrying; an alternative support process must still maintain its own verification requirements.

## 11. Real-World Scenario: Changing Channels Mid-Recovery

Lan lost the phone with her MFA app but still accesses her registered email. The system verifies email access and displays only routes permitted for MFA recovery—for instance, entering a backup code or starting a support process with additional verification. Permission to view these options does not allow Lan to remove MFA on its own.

Illustrative timeline:

| Time | Event | Consistent Handling |
| --- | --- | --- |
| 09:00 | Flow A generates discovery at revision 80 | Stores purpose, evidence, and expiration |
| 09:01 | Lan opens a second tab with flow B | Both flows keep separate state, sharing account state |
| 09:02 | A valid session regenerates backup codes | Revokes old set and increments revision in the same transaction |
| 09:03 | Flow A selects code entry from old snapshot | Prompts to refresh discovery; does not treat old set as valid |
| 09:04 | Flow B submits a backup code from old set | Rejects code as revoked, even though earlier discovery listed it |
| 09:05 | User lacks sufficiently strong evidence | Directs to policy support process, keeping verification requirements intact |

This scenario illustrates that an option like "Use backup code" may remain present after refreshing discovery, while the specific codes from the old set are invalidated. Consistency is not just comparing method lists before and after; it also covers the exact objects and versions referenced by challenges or evidence.

If a valid flow completes recovery, the server handles single-use tokens, security changes, and session controls within designed boundaries. Remaining flows must not proceed merely because they had previously seen a valid result.

## 12. Practices That Break Consistency

| Practice | Consequence | Design Direction |
| --- | --- | --- |
| Trusting `allowedMethods` sent by the browser | User tampers with request to pick prohibited method | Resolve options and check policy on the server |
| Using signed discovery tokens without revocation checks | Old authority persists after security changes | Combine expiration with current version and state |
| Hiding buttons in UI only | Direct API calls still create challenges | Enforce identical decision rules at every execution point |
| Falling back to a weaker method when old one fails | Attackers exploit errors to downgrade requirements | Re-evaluate, keep minimal evidence floor, and ask for a new valid selection |
| Returning detailed errors pre-verification | Discloses account existence or configuration | Map errors according to disclosure privileges |
| Using lagging caches as final decision source | Revoked factors still get accepted | Check authoritative source at action boundaries |
| Retries always create new tokens | Floods sends, boosts abuse, confuses which code is valid | Scoped idempotency and explicit challenge states |
| Equating dependency errors with absent factors | MFA disappears in the model despite existing | Keep undetermined state and defer decision-dependent actions |

## 13. Observability and Scenarios to Verify During Implementation

Internal logs may record flow correlation IDs, purposes, policy versions, evaluated revisions, and reason codes such as `STALE_DISCOVERY`, `PROOF_EXPIRED`, `FACTOR_REVOKED`, or `DEPENDENCY_UNAVAILABLE`. These illustrative log codes are not mandatory user-facing messages.

Never log raw tokens, OTPs, backup codes, MFA secrets, or full contact addresses. Flow identifiers must also be handled in line with their security role; never assume every handle is safe to put into URLs or third-party analytics.

Key scenarios to verify the design include:

1. Same context, unchanged state: reload returns semantically equivalent options; handles may differ if re-issued.
2. Factor removed between discovery and selection: no new challenge sent to removed factor once authoritative check detects the change.
3. Revocation occurs after challenge creation: corresponding evidence fails verification if policy invalidated it.
4. Two concurrent select requests and retry after lost response: side-effect count matches flow and idempotency rules.
5. Two requests consume the same token: at most one succeeds; never produces two recovery grants.
6. Slow replica, unpurged cache, or lost invalidation notice: final decision still rejects revoked authority.
7. Policy change or elevated risk: old snapshot cannot keep opening paths below the new evidence floor.
8. Existing vs. non-existent accounts: public responses and next steps create no distinguishing signals beyond defined disclosure goals.
9. Evidence expires while tab stays open: fresh discovery does not automatically renew old evidence.
10. Dependency timeout: no weaker method surfaces merely due to missing data.

Metrics like stale-result rates, method-selection conflicts, latest-revision read lag, and duplicate retry counts help spot operational drift. Never use accounts or email addresses as unbounded-cardinality metric labels. If stale rates spike, determine whether TTLs, replicas, version scope, or policy changes are the cause before loosening security preconditions.

## 14. Design Principles to Uphold

A trustworthy discovery result must bind to the **exact internal account, exact flow, exact purpose, exact evidence level, exact security state, and an explicit expiration**. The public part of the result contains only information the requester is authorized to know.

The UI may be stale or resend requests; the server's responsibility is checking preconditions at every side-effecting action, consuming secrets once, and never automatically lowering verification requirements when state changes. That way, users receive understandable guidance while changes to MFA, passkeys, contact channels, and sessions remain genuinely valid throughout account recovery.
