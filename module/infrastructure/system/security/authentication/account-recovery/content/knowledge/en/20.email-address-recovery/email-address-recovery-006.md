# Handling email address collisions in account recovery workflows

## 1. Why is an email collision a security decision?

In the **Email Address Recovery** chapter, **Email address collision handling** is how a system handles a proposed email address that is already bound to another account, request, or identity constraint. Collisions can appear immediately upon entering the address, after mailbox verification, or at the exact moment the system completes the change.

Within the scope of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, users may lose their password, MFA, passkey, or authentication device. Changing the email at this stage often changes where future recovery authority is sent. Mishandling a collision can transfer password-reset authority to the wrong account, link two different people, or create an account-enumeration vector.

For example, Lan is recovering account A and proposes `lan.new@example.com`. The system detects that this address is already the recovery email for account B. Even if Lan can read the verification message sent to that address, the system cannot yet conclude that A and B share the same owner. The address could be a shared mailbox, have been reassigned, or have been mistyped by someone else earlier.

An appropriate design must simultaneously answer three questions:

- Does the requester have sufficient authority to recover **account A**?
- Does that person have authority to use the **new address** for the intended purpose?
- Does attaching that address to A violate identity constraints or impact **account B**?

This lesson uses a reference design featuring time-limited address reservations and atomic completion transactions. State names, data models, and pseudocode in the lesson are illustrative choices; adapt them to the product's identity policy.

## 2. Separate account identity from the email address

### 2.1. Email is a mutable attribute

Accounts require a stable internal identifier, such as `account_id`. Ownership of data, sessions, and authentication methods binds to this identifier. Email is a contact channel, login name, or recovery method per configuration—not a reason to automatically transfer all data to another record.

If a recovery request is already bound to A, the new-email verification step must never re-run `findAccountByEmail(newEmail)` and switch to handling B. That is a mid-workflow principal-switching bug: initial evidence belonged to A, yet the final action impacts B.

Every step after identifying the principal must remain bound to `account_id`, identity scope, and the specific recovery transaction. Changing the target email does not mean changing the target account.

### 2.2. Mailbox proof has narrow scope

Completing a challenge sent to the new address proves only a degree of mailbox control at verification time. It does not prove:

- The requester is the historical owner of the account being recovered.
- The requester controls every account that has ever used that address.
- The mailbox has only one reader or will never change hands.
- Passwords, MFA, or passkeys of another account may be removed.

If the user lost all registered authentication factors, the system requires an alternative verification path accepted by policy. Being able to receive mail at a new email must never make up for missing account evidence.

## 3. Identify collision categories

Do not collapse every scenario into a single error inside internal logic, even though external messages may need to stay neutral.

| Case | Processing significance | Reference handling |
|---|---|---|
| Address active on another account | An active identity constraint exists | Do not transfer ownership or overwrite; suggest another address or separate workflow |
| Address held by another request | Temporary contention exists | Check request owner, reservation expiry, and retry policy |
| Address equivalent to the same account's active email | May not be an actual change | Do not create a fake channel switch; distinguish from channel re-verification |
| Same account resends same request | Likely a retry | Return idempotent result if semantics and authority match |
| Same account proposes two different addresses | Two transactions competing over account state | Decide which request proceeds, invalidate stale request appropriately |
| Two different strings share the same comparison key | Collision after canonicalization | Apply shared comparison policy; do not ignore because display strings differ |
| Address exists only in history or soft-deleted account | Retention constraint may still apply | Check reuse policy; do not treat as free merely because it is hidden from UI |
| Two legacy accounts already share a key | Data is currently inconsistent | Block ambiguous decisions and route to controlled data remediation |

An identity collision does not automatically indicate an attack. A user might accidentally create two accounts through different login methods. Nevertheless, a plausible explanation does not grant permission to merge or transfer accounts.

## 4. Define uniqueness scope before checking duplicates

### 4.1. Unique within which scope?

An email may need to be unique system-wide, within an identity realm, per tenant, or by role type. The system must choose the model explicitly before designing queries and storage constraints.

| Product model | Example constraint key | What must be ensured across other flows |
|---|---|---|
| One email identifies one account service-wide | `(global_realm, identity_namespace, email_key)` | Registration, login, and recovery use the same scope |
| Tenants have independent identities | `(tenant_id, identity_namespace, email_key)` | Tenant is determined from trusted context, not arbitrarily swapped in request |
| Multiple accounts may share a contact email | No uniqueness for contact role alone | Do not infer the account to recover solely from that email |
| Email used simultaneously for login and recovery | Shared identity namespace or clear coordination rules | Do not let the same address point to two principals across two endpoints |

If the login screen has only an email field with no way to determine tenant, a per-tenant-only uniqueness constraint can make routing ambiguous. Conversely, if the product allows one person to join multiple tenants with the same mailbox, forbidding global duplicates may contradict the intended model.

### 4.2. Do not split roles in ways that create bypasses

For instance, registration checks duplicates in `login_emails`, while recovery checks only `recovery_emails`. Address E could be B's login email while getting attached as A's recovery email. If a reset endpoint accepts E without distinguishing roles, the target account becomes ambiguous.

If the product intentionally permits this setup, every endpoint must select the account using context and verified supplemental evidence. If the product requires one email to identify one account, registration and recovery must contend on the same constraint rather than each table enforcing only half.

In the implementation sections below, this lesson assumes **each email key within a scope and identity namespace has at most one active owner or one valid reservation**. This is a design assumption, not a mandatory rule for all products.

## 5. Canonicalize for comparison, do not guess identity

### 5.1. Distinguish mail-delivery data from duplicate-detection keys

Distinguish the accepted communication address, the policy-defined comparison key, and the canonicalization policy version. The comparison key does not have to be the string placed into the email recipient header.

OWASP recommends applying a consistent canonicalization policy across identity flows, storing both original and comparison values, and avoiding provider-specific transformations when semantics are outside your control. [OWASP — Email canonicalization](https://cheatsheetseries.owasp.org/cheatsheets/Email_Validation_and_Verification_Cheat_Sheet.html#email-canonicalization).

Per SMTP, the domain part is case-insensitive, while the local-part can be case-sensitive and belongs to the semantics of the destination mail system. Thus, lowercasing the entire address is not a transformation guaranteed to preserve mailbox meaning. [RFC 5321 — General syntax principles](https://www.rfc-editor.org/rfc/rfc5321#section-2.4).

### 5.2. Illustrating a conservative comparison policy

Suppose a product supports a published set of email formats, normalizes the domain, and preserves the local-part. Then:

| Pair of values | Decision in the illustrative policy |
|---|---|
| `mai@EXAMPLE.COM` and `mai@example.com` | Same key |
| `Mai@example.com` and `mai@example.com` | Do not auto-fold local-part into one key |
| `mai+work@example.com` and `mai@example.com` | Do not auto-strip `+work` suffix |
| `m.ai@example.com` and `mai@example.com` | Do not auto-remove dots |
| Two visually similar addresses with different Unicode characters | Do not auto-treat as same principal based on appearance |

This table shows an example comparison choice; it does not assert that pairs with different keys always route to different mailboxes. Multiple addresses may forward to the same destination, and one mailbox may have multiple readers. Consequently, a count of distinct emails must not be treated as a count of independent identity proofs.

If an architecture chooses case-insensitive local-part comparison, apply that decision from the start and migrate existing data under the same rule. Do not wait until recovery to change policy in favor of a current requester.

### 5.3. Do not use canonicalization to arbitrarily mutate input

Rules for trimming outer whitespace, handling internationalized domains, and supported local-part characters must be clearly specified. Unsupported strings should be rejected with appropriate explanations rather than stripping internal characters and accidentally creating a different address.

Address parsing libraries, databases, and identity services must agree on comparison semantics. If the application treats two keys as distinct while column collation treats them as equal, in-memory decisions can diverge from write-time behavior.

When changing canonicalization algorithms, pre-compute newly colliding keys, decide how to resolve them, and migrate in a controlled way. Merely adding `normalization_version` to a unique key allows the same address to exist under two versions, failing to solve the issue.

## 6. Report collisions without creating an account-enumeration tool

### 6.1. Separate authority over A from knowing info about B

Even after proving recovery authority over A, a requester could still enter batches of emails to probe for account B. Permission to manage A does not mean permission to learn which addresses others use.

At public entry points, OWASP recommends consistent response messages and timings between existing and non-existing accounts, paired with automated-request rate limits. This underpins neutral response design in recovery flows. [OWASP — Forgot password request](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

Example intake response:

> If the request meets conditions, we will send next-step instructions via an appropriate channel. Intake does not confirm an email change.

Inside an appropriately authorized recovery session, when the address cannot be used:

> This address cannot currently be used for the request. You may choose another address or continue through an official support channel.

Do not display the conflicting account's name, tenant, phone number, login method, or security status. Even a hint like "This email belongs to an account using Google login" leaks information about B.

### 6.2. Neutral text alone is insufficient

If cases share the same response body yet differ noticeably in status code, redirect URL, public error code, payload length, or response latency depending on whether the address exists, the endpoint can still leak enumeration results.

Heavy processing can be decoupled into asynchronous work with a common intake acknowledgment. However, `202 Accepted` only means accepted for processing—not that the address is free, mail was sent, or the change will definitely finish.

Do not turn "choose another email" into a guarantee that the first address belongs to someone else. It might also violate policy, be reserved, or be unsupported at that moment. Detailed reasons should serve internal operations within appropriate permission scopes.

## 7. Reference workflow from request to completion

### 7.1. Separate decision gates

A workflow can be structured as follows:

1. Identify the target account via the recovery transaction, not via the new email.
2. Check evidence authorizing the requester to change that account's recovery channel.
3. Check format, scope, and comparison key of the proposed address.
4. Acquire a bounded reservation through the authoritative data source.
5. Verify control of the new address via a challenge bound to the transaction.
6. Perform risk checks, waiting periods, or reviews if required by policy.
7. Re-check authority, reservation, and state version at commit time.
8. Activate the new channel, revoke old authority per policy, and record the event within one consistency boundary.

OWASP describes email change as an action requiring re-authentication, storing the change in a pending state, notifying the current email, and confirming the new address. When losing email or authentication factors, alternative evidence must be explicitly designed rather than waiving account-authority requirements. [OWASP — Changing a user's registered email address](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#changing-a-users-registered-email-address).

### 7.2. Decision flowchart

```mermaid
flowchart TD
    A[Request bound to target account] --> B{Sufficient recovery authority?}
    B -->|No| C[Continue verification or reject per policy]
    B -->|Yes| D[Parse address and compute comparison key]
    D --> E{Atomic reservation succeeded?}
    E -->|No| F[Leave account unchanged, return appropriate guidance]
    E -->|Yes| G[Verify new address for exact transaction]
    G --> H{Current conditions still valid?}
    H -->|No| I[Expire, cancel, or route to review]
    H -->|Yes| J[Commit channel switch and record event]
    J --> K[Notify and handle sessions per policy]
```

Collisions never create a branch that switches to another account, disables MFA, or skips verification. When unable to proceed, the system must leave an explainable state rather than partially updating the active email.

## 8. Time-limited address reservations

### 8.1. A reservation is a temporary hold, not mailbox ownership

Reservations prevent two transactions from concurrently advancing to activate the same address. They do not permit logging in, receiving reset tokens, or reading account data.

In the illustrative design, a reservation binds to:

```text
scope_id + namespace + email_key
account_id
transition_id
reservation_id
lease_expires_at
generation
```

Create reservations only after the request clears appropriate evidence and anti-abuse thresholds. If anyone could reserve thousands of addresses from a public form, duplicate prevention becomes a tool to block others from recovering.

### 8.2. Expiration does not automatically mean safe reassignment

When a reservation expires, another transaction may claim the address only after an authoritative operation checks state and atomically switches reservation ownership. Slow cleanup jobs must not keep an address blocked indefinitely; simultaneously, two threads must never both think an expired slot belongs to them.

When reassigning, issue a new identifier or generation. Tokens, retries, and cleanup jobs from the old lease must not affect the new lease, even for the same address or account.

Do not extend reservations indefinitely on every page reload, email resend, or network retry. Policy must cap total duration, the number of addresses an account can hold, and extension rules after mailbox verification.

### 8.3. Reservations and waiting periods must align

If a transaction's waiting period exceeds the reservation lifetime, the system must support authorized renewal or require re-reserving and re-verifying when needed. Never let the UI promise the email will switch tomorrow while the reservation expires in a few minutes.

An alternative is verifying the mailbox first and reserving afterward. This reduces address squatting by users who never read mail, yet allows users to finish verifying only to learn completion is blocked. Regardless of order, atomic checking at activation remains mandatory in a uniqueness model.

## 9. Data model where active addresses and reservations contend together

### 9.1. A single arbitrator for key usage rights

Putting a unique constraint only on active emails does not prevent two concurrent reservations. Putting a unique constraint only in the reservation table does not prevent a registration flow from claiming the email outside that table.

One option is an `email_identity_slot` table acting as the shared arbitrator. Each key in the table has a state:

- `ACTIVE`: address currently active in the identity namespace.
- `RESERVED`: a transaction holds a time-limited reservation.
- `QUARANTINED`: address temporarily withheld from reuse per a reasoned, time-bounded decision.

Transaction cases and notification history are stored separately, never granting active rights merely because a historical record exists. Every flow creating or changing emails must update the same arbitration table or use an equivalent consistent mechanism.

### 9.2. Unique constraints are the last line of defense

In PostgreSQL, a unique constraint can cover a group of columns. Key columns must be designed to avoid nulls letting duplicate semantics slip through. [PostgreSQL 18 — Unique constraints](https://www.postgresql.org/docs/18/ddl-constraints.html#DDL-CONSTRAINTS-UNIQUE-CONSTRAINTS).

Abbreviated DDL example for key arbitration:

```sql
CREATE TABLE email_identity_slot (
    scope_id          text NOT NULL,
    namespace         text NOT NULL,
    email_key         text COLLATE "C" NOT NULL,
    state             text NOT NULL,
    owner_account_id  uuid NOT NULL,
    transition_id     uuid,
    reservation_id    uuid,
    lease_expires_at  timestamptz,
    generation        bigint NOT NULL,
    CONSTRAINT uq_email_identity_slot
        UNIQUE (scope_id, namespace, email_key)
);
```

This SQL snippet illustrates the key constraint, not a complete production schema. Add state checks, foreign-key relationships, state-dependent required-field constraints, and write-access controls. For instance, `RESERVED` needs a transaction, reservation ID, and expiry; `ACTIVE` must never be evicted by a reservation-cleanup worker.

Collation and data types across the entire key must match the comparison policy. For example, pick deterministic comparison for `email_key`; avoid collation rules that accidentally equate strings the application algorithm treats as distinct.

### 9.3. Do not use read-before-write as a uniqueness guarantee

The following pattern has a race condition:

```text
if not emailRepository.exists(key):
    account.email = proposedEmail
    save(account)
```

Two requests can both read a non-existent result. Storage constraints or atomic compare-and-set operations must decide which request wins. Checks against caches or replicas can aid UX, never grant completion authority.

When systems span multiple shards or regions, local uniqueness on each shard does not provide global uniqueness. A single arbitrator for the promised scope—or a protocol with equivalent guarantees—is needed; if network partitioning leaves the outcome undetermined, keep the transaction pending rather than letting both sides win.

## 10. Pseudocode: safe reservation and completion

### 10.1. Reserve after obtaining appropriate authority

```text
reserveEmail(authorizedRecoveryContext, proposedEmail, idempotencyKey):
    accountId = authorizedRecoveryContext.boundAccountId
    scope = resolveTrustedIdentityScope(authorizedRecoveryContext)
    candidate = parseAndCompareUsingCurrentPolicy(proposedEmail, scope)

    transaction:
        account = lockAccount(accountId)
        requireCurrentRecoveryAuthority(authorizedRecoveryContext, account)
        enforceAttemptAndReservationBudgets(account, candidate)

        request = loadOrCreateBoundRequest(
            accountId, scope, candidate, idempotencyKey
        )
        rejectIfSameIdempotencyKeyHasDifferentMeaning(request)
        returnRecordedOutcomeIfThisIsAnAuthorizedRetry(request)

        result = claimSlotAtomicallyOrInspectConflict(
            candidate.key, accountId, request.transitionId
        )

        if result is ACTIVE_FOR_SAME_ACCOUNT:
            recordNoChannelChangeOrRouteToReverification(request)
        else if result is NOT_AVAILABLE:
            recordAttemptOutcomeWithoutModifyingExistingOwner(request)
        else:
            bindReservationAndGeneration(request, result)
            createBoundVerificationChallenge(request, candidate)
            enqueueVerificationMessageOnce(request)
```

`claimSlotAtomicallyOrInspectConflict` is the critical part to implement using data-store primitives. Never replace it with an unlocked read followed by overwriting the owner. When no row exists to lock, the unique constraint must arbitrate competing inserts.

In PostgreSQL, if a statement triggers a constraint error inside a transaction, continuing reads and writes must follow transaction error handling, such as rolling back or using an appropriate savepoint. Never write code assuming catching an application exception alone restores the transaction to normal.

The `ACTIVE_FOR_SAME_ACCOUNT` case also requires checking the exact role and channel state. An email active for general contact is not necessarily eligible as a recovery channel. Channel re-verification can be a separate workflow and should not generate a notice claiming a switch from A to A.

### 10.2. Recording email verification is not committing

```text
confirmNewEmail(verificationToken, confirmationContext):
    transaction:
        challenge = loadChallengeByVerifier(verificationToken)
        lockBoundAccountAndTransitionInSharedOrder(challenge)
        requireCorrectPurposeExpiryAndUnusedChallenge(challenge)
        requireExpectedTransitionCandidateAndReservation(challenge)
        requireAcceptableConfirmationContext(confirmationContext, challenge)
        recordMailboxProofAndConsumeChallengeAtomically(challenge)
```

After this step, the transaction has mailbox proof per policy, yet may still await risk evaluation, effective time, or account verification. Never immediately set `account.recoveryEmail` solely because the user opened a link.

### 10.3. Final check inside the channel-switch transaction

```text
commitRecoveredEmail(transitionId, authorizedRecoveryContext):
    transaction:
        account, transition, slots = lockUsingSharedGlobalOrder(transitionId)

        requireContextBoundToAccount(authorizedRecoveryContext, account)
        requireCurrentRecoveryAuthority(authorizedRecoveryContext, account)
        requireExpectedAccountSecurityVersion(account, transition)
        requireVerifiedExactCandidateAndPolicyVersion(transition)
        requireCurrentReservationOwnerGenerationAndExpiry(slots, transition)
        requireRiskAndScheduleConditionsSatisfied(transition)

        oldChannel = snapshotCurrentRecoveryChannel(account)
        activateReservedEmailSlotForSameAccount(slots, transition)
        replaceRecoveryChannelAndRevokeOldAuthority(account, transition)
        releaseOrQuarantineOldSlotOnlyIfNoRemainingRoleRequiresIt(oldChannel)
        revokeSupersededRecoveryGrantsAndAdvanceSecurityVersion(account)
        applyRequiredSessionPolicy(account, transition)
        markTransitionCommitted(transition)
        appendAuditAndNotificationOutboxOnce(oldChannel, transition)
```

All active updates must succeed together or have zero effect within the chosen consistency boundary. Do not remove the old email in one transaction and then attempt to attach the new email in another without an explicitly designed compensation protocol and state model.

If policy dictates the old email was compromised and must have recovery authority suspended immediately, that is a separate incident-response decision. It must never occur accidentally just because updating the new address hit a duplicate error.

## 11. Token binding, idempotency, and stale requests

### 11.1. Tokens bind to more than an email string

A new-address verification challenge may contain or reference:

```text
purpose = VERIFY_RECOVERY_EMAIL
account_id
transition_id
scope_id + namespace
candidate_key + normalization_policy_version
reservation_id + generation
expected_account_security_version
token_verifier
expires_at
consumed_at
```

Tokens must be sufficiently random, time-limited, stored and verified safely, and single-use per purpose. These are foundational recovery-token properties recommended by OWASP. [OWASP — Forgot password guidance](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#introduction).

When switching from B to C, proof that verified B must not activate C. When a reservation for B expires and gets reassigned, the old lease's token must not complete the new lease.

A JWT with a valid signature and unexpired timestamp can still reference a cancelled transaction, an outdated security version, or a reassigned reservation. The system must verify the corresponding authoritative state, not just signature and timestamp.

### 11.2. Retries do not mean minting a new grant

Idempotency keys must bind to the account, operation, and request payload. Using the same key with a different address or account must be rejected appropriately rather than silently editing the created transaction.

If commit succeeded while the browser response was lost, retries can return the recorded outcome. They must not trigger another channel switch, reissue an active token, or extend reservation lifetime.

A consumed token must never re-execute a change. If the UI needs to show an authorized user a prior result, distinguish reading the transaction outcome from re-accepting a token as an action grant.

### 11.3. Opening mail links and confirmation actions

Pages opened via `GET` should display the request and confirmation step without automatically completing the email change or cancelling the transaction. Intentional user confirmation must be checked server-side and protected appropriately for the active session.

Do not let someone reading a verification email intended for the wrong account automatically enter a full session for the recovering account. Confirmation pages should show enough safe context to identify the request while hiding unnecessary information about other accounts.

## 12. Races that must have deterministic outcomes

| Race | Design outcome to guarantee |
|---|---|
| A and B simultaneously reserve an available key | At most one gets authorized; the other receives unavailable |
| New registration competes with recovery | Both route through the same arbitrator, never creating two active owners |
| Confirmation arrives right as reservation expires | Decision rests on authoritative time and state at write time |
| Re-reservation worker runs alongside old token | Old token is invalid for the new generation |
| Stale cleanup job runs after reassignment | May delete or transition state only if matching exact old lease and generation |
| One account has two email-change transactions | State version or policy designates valid transaction; never apply both from same stale snapshot |
| Request cancellation races with commit | Commit ordering determines branch; never both report cancelled and activate email |
| Collision appears after UI check | Does not pass final check merely because UI earlier reported available |
| User reports incident after commit | Enters current incident handling, does not blindly revert email |

Example with reservation generations:

```text
09:00  T1 reserves address E, reservation=R1, generation=41.
09:10  R1 expires per authoritative time source.
09:11  T2 acquires lease R2, generation=42 via atomic operation.
09:12  T1's old token arrives at the server.
       Rejected: reservation/generation no longer match.
09:13  R1's cleanup worker runs late.
       Does not delete R2 because old lease matching condition fails.
```

Checking only address and token expiry would allow T1 to resurrect a request that lost its reservation. If the cleanup worker deleted solely by email, it could destroy T2's valid lease. Lease IDs and generations prevent confusing a reused resource with its previous use.

Flows locking accounts, transactions, and slots must follow a shared ordering. Upon deadlocks or serialization failures, bounded retries must reload current state and evidence rather than replaying a decision based on stale data.

## 13. Cases where accounts must never be automatically transferred or merged

### 13.1. Address bound to an unverified account

An outsider might register using a victim's address without verifying, setting up a collision or pre-empting the identity. Yet it is equally unsafe to delete any unverified record on sight and transfer all links to a new requester.

Products can give unverified registrations bounded reservations, keep unactivated accounts separate from the active identity namespace, and set explicit revocation conditions. Revocation should invalidate tokens, sessions, or temporary grants issued for the old registration per design.

If that record already holds data or links to another login method, do not merge data into the recovering account. "Email unverified" does not mean all attributes of the record are ownerless.

### 13.2. Dormant accounts, soft deletes, or reassigned mailboxes

Long inactivity does not prove an account was abandoned. Soft deletion may still preserve data-restoration rights or unreleased constraints.

Current mailbox control does not prove rights to historical data of an account that previously used the mailbox. When disputes or signs of address reassignment appear, require independent account evidence and a defined workflow for that situation.

If policy permits address reuse after release, the new account must still have its own `account_id` and data links. Never restore sessions, transaction history, or authentication methods of a prior owner solely because the email matches.

### 13.3. Federated logins sharing the same email

OpenID Connect defines the `iss` and `sub` pair as the guaranteed stable identifier for a subject within the protocol context; the email claim can change or be reused. Therefore, email claims do not replace this federated identifier. [OpenID Connect Core — Claim stability and uniqueness](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

If account B logs in via a provider sharing the same email Lan wants to use for A, do not automatically link A to B's external identity. Even having `email_verified` accepted does not grant permission to merge two internal accounts into one.

### 13.4. User claims both accounts are theirs

Guide users to manage or recover each account through official paths. If the product supports merging, that is a separate workflow requiring ownership verification on both sides and resolving organizational roles, data, billing, and error handling.

Do not automatically switch to resetting account B just because recovering A encountered B's address. Nor should you tell the user to delete B immediately to free up the email while ownership evidence for B remains unclear.

## 14. Impact on sessions, recovery tokens, and notifications

### 14.1. Encountering a collision does not alter current permissions

A request failing because an email is unavailable must not drop passkeys, disable MFA, or issue new sessions. Such effects require dedicated authority and security rationale, not catching a duplicate-key exception.

When an email switch actually completes, handle stale tokens or grants tied to the prior channel. For instance, a reset token sent before the change may remain unexpired yet must not continue working if policy revoked the old channel's authority.

Session revocation, credential re-verification, and sensitive action restrictions must follow recovery policy and risk tier. Never assume updating an email string in the database automatically revokes issued refresh tokens or cookies.

### 14.2. Sessions must keep pointing to the right account

A's session stays bound to A. Changing the email must never cause a component to look up by email again and switch the principal to B. Similarly, displaying an email inside a token must not turn that claim into a resource-ownership key.

When systems use emails in caches or events for routing, design invalidation and version checks explicitly. Never let a stale cache make the new address point to A in the recovery service while pointing to B in the login service.

### 14.3. Send the right event to the right recipient

Completion notices are generated only after the change commits. Delivery jobs should use event IDs and protected recipient snapshots, avoiding reading `currentEmail` at send time and alerting the wrong channel.

Do not send account B a message revealing Lan is recovering A simply because someone typed B's address. If the system sends abuse alerts, apply separate conditions and limits to avoid creating a harassment tool or leaking relationships between accounts.

New-address verification messages must clarify that this confirms a specific request, not access to every account using that address. Old-email alerts and new-email verifications serve distinct purposes and never share authorization tokens.

## 15. Preventing squatting, abuse, and support bypasses

### 15.1. Measure limits across multiple dimensions

An anti-abuse policy can count attempts across account, recovery session, device, target address, and network source alongside global service caps. IP-only limits are easily bypassed with multiple sources; email-only limits let outsiders exhaust a victim's budget.

Separate email-sending budgets, reservation budgets, and evidence-attempt budgets. Exhausting the sending budget must not silently erase a valid verification; resending mail must not automatically extend all expirations.

Timeouts and attempt caps must be chosen based on risk and operational capacity. No universal number of minutes or attempts is safe for every system.

### 15.2. Do not let support exceptions bypass constraints

Support staff must not resolve collisions by directly editing B's email, adding fake suffixes to addresses, or temporarily dropping unique constraints. Those approaches alter identity semantics and can leave tokens or sessions pointing to the wrong principal.

Exception workflows require a verified subject, restricted operational permissions, a rationale, risk-tiered approval trails, and clear handling of related data. Disputes lacking sufficient evidence may have to end by choosing another channel or halting rather than randomly picking a winner.

If legacy data errors left two accounts sharing one key, never use `findFirst()` to pick which account to recover. Block ambiguous routing and resolve each principal via a controlled workflow.

## 16. Observability and audit trails without leaking extra identity

Internal reason codes can distinguish `ACTIVE_CONFLICT`, `RESERVATION_CONFLICT`, `SAME_ACCOUNT_NO_CHANGE`, `STALE_GENERATION`, `POLICY_BLOCKED`, or `LEGACY_DUPLICATE`. Do not expose internal codes in public APIs if they reveal another account's state.

Investigation records may contain request ID, internal target account, scope, policy version, collision type, reservation ID, timestamp, and state-transition result. Permission to view details about the account holding the address must be separately restricted.

Do not log plaintext tokens, passwords, MFA codes, backup codes, or verification documents. Full email addresses, message bodies, and identity-matching data should also not be copied into every analytics system just to count collisions.

Useful metrics include unavailable-request rate, expired reservations, verification latency, post-commit retries, and legacy duplicate occurrences. Avoid using emails or account IDs as high-cardinality metric labels.

A spike in collision rates may stem from canonicalization bugs, policy changes, new registration flows, or squatting attacks. Metrics should aid root-cause analysis, never replace identity decisions.

## 17. End-to-end scenario

Lan lost her old mailbox and the phone used for MFA. An approved recovery workflow lets Lan prove authority over account A using independent evidence still satisfying policy.

1. Lan proposes `lan.new@example.com`. The server keeps `account_id=A` from the recovery transaction, never re-identifying the account from the new address.
2. The arbitrator reports the address key is active on B. The system does not modify B, issue B's tokens, or disclose B's login method. A receives guidance to pick another address or use an official channel.
3. Lan claims B is also her account. The system explains how to manage each account or merge if supported, without letting that assertion substitute for B's evidence.
4. Lan selects another address E. After anti-abuse checks, transaction T1 reserves E with lease R1. Another user registering the same E goes through the same arbitrator and therefore cannot simultaneously obtain active ownership.
5. T1's verification email arrives late. R1 expires and is revoked per policy. Another lease R2 is granted to an eligible request; T1's old token is rejected because it no longer matches the active lease.
6. Lan creates a valid request for address F and completes verification before expiry. The server re-checks account evidence, security version, risk, and reservation before commit.
7. Within one consistency boundary, F becomes A's recovery channel, old-channel authority is handled per policy, and the completion event is persisted. B's authorities remain with B.
8. The browser response is lost. Lan's retry returns the completed transaction result without changing the email again or re-issuing recovery authority.

Changing the email does not automatically resolve the lost MFA. If the workflow also requires re-enrolling a factor or controlling post-recovery sessions, those steps must execute under A's corresponding authority and conditions.

## 18. Behavioral criteria for implementers to verify

| Scenario | Expected behavior |
|---|---|
| Proposed address is active on B | A gains no authority over B; B is not overwritten |
| Requester reads mail at colliding address | Records only scoped mailbox proof, does not auto-merge accounts |
| Domain casing differs | Resolves to same key per domain policy |
| Dots, suffixes, or local-part differ | Handled per published policy, no arbitrary provider-specific assumptions |
| Cache reports address free while primary store has owner | Authoritative store rejects or holds; never completes from cache |
| Two requests contend for one address | Never two active owners within a uniqueness scope |
| Registration flow and recovery flow race | Do not miss each other due to separate constraint tables |
| Token for a request whose target email changed | Cannot verify or activate the new address using old token |
| Reservation reassigned | Tokens and cleanup jobs from old lease do not affect new lease |
| Two email-change requests for same A | Decided by current state and version, not UI arrival order |
| Retry with same key but different content | Does not silently alter prior request |
| Commit succeeded while response lost | Retry produces no extra effects or extended permissions |
| Collision with unverified account | Does not auto-merge data or hold identity indefinitely outside policy |
| Soft-deleted account still holds constraint | Address not treated as free until validly released |
| OIDC email matches another account | Does not auto-link solely from email claim |
| Shared contact email permitted | Never infers a single account to reset solely from that address |
| Public requests probe many emails | Returns no other account data and avoids unbounded harassment mail |
| Legacy data discovered with two owners for one key | Never picks the first record to proceed with recovery |
| Email switch fails due to collision | Does not accidentally drop MFA, passkeys, or active email |
| Email switch completes | Tokens, sessions, caches, and notices reflect actual effective policy |

These are design and verification criteria for a future implementation, not test results of a specific product.

A decision record for this flow must document uniqueness scope, comparison rules, arbitration source, reservation and release conditions, evidence authorizing email changes, token permissions, and collision response behavior. Implementers must be able to explain why an address attaches to the exact right account without misdirecting authority, disclosing other accounts, or letting stale requests revive after losing validity.
