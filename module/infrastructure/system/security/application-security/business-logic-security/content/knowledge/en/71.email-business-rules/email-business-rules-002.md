# Email ownership signal — Interpreting Email Control Signals Correctly

## 1. Objective and Scope

In the **Email Business Rules** chapter, an email ownership signal is evidence or an observation used by a system to assess whether a principal can control a specific email address. The term "ownership" here must be understood in the technical semantics of the workflow, not as automatic legal ownership, a single human individual, or permanent control.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module. Its focus is protecting business invariants when an application uses signals such as verification tokens, `email_verified` claims, delivery status, or corporate domains to decide whether to activate a contact, deliver data, grant promotions, link accounts, or join a tenant.

After this lesson, you should be able to evaluate what a signal actually proves, which source issued it, which address/subject it is bound to, whether it remains valid for the current purpose, and what additional business authorization is required before producing an effect.

The policies, data types, and examples below are illustrative designs. No single boolean or single score is sufficient to safely authorize every email-related operation.

## 2. Three Very Different Events Commonly Collapsed into `verified`

| Observation | What Can Be Concluded Within Scope | What Remains Unproven |
| --- | --- | --- |
| Syntactically valid address | Parser accepts the format per supported policy | Mailbox exists or user controls it |
| Provider reports delivery | Message reached a delivery milestone per provider contract | Account owner actually read and completed a challenge |
| Valid challenge response | Presenter held a token routed through the assumed channel, bound to a specific address/request | Real-world identity, mailbox exclusivity, or authority over other data |

For example, SES defines delivery as the email having been delivered to the recipient's mail server. That is not equivalent to verifying control of the address in the application. [Source: Amazon SES EventDestination](https://docs.aws.amazon.com/ses/latest/APIReference-V2/API_EventDestination.html).

A message may land in a shared mailbox, be forwarded, be accessed by an email administrator, or have its link opened by a scanner. Therefore, even when using a challenge, the design must bind evidence to the request, subject, and an appropriate intentional action. Do not record ownership solely from a tracking pixel, open event, or generic click callback from a mail service.

## 3. Scenario: One Verification Flag Applied to Another Email

Suppose the application initially stores:

```text
user.id = USER-101
user.email = first@example.invalid
user.email_verified = false
```

Flawed flow:

1. Create challenge T1 for `first@example.invalid`.
2. Before confirming, the user edits `user.email` to `second@example.invalid`.
3. T1 receives a valid response.
4. The backend executes `UPDATE users SET email_verified = true WHERE id = :userId`.
5. The application starts sending invoices or enabling recovery at the second email.

T1 does not prove control over the second email. The flaw is attaching verification status to the account in general while the evidence only speaks to one specific binding at a specific point in time.

Another variant is when the client sends:

```json
{
  "email": "finance@company.example.invalid",
  "email_verified": true,
  "verificationSource": "trusted-idp"
}
```

These self-asserted fields are not verified claims. Naming a trusted source in the request body does not turn the payload into evidence from that source.

The design must keep signals and bindings immutable: changing the address creates a new binding/version, and old proofs do not automatically carry over to the new binding. Eligibility to receive invoices, use recovery, or join a tenant is evaluated separately by purpose.

## 4. What Are the Limits of Email Control Evidence?

### 4.1. Controlling an Address Is Not Comprehensive Identification

A valid local challenge generally supports a narrow conclusion: within the designed workflow, someone responded with a secret sent to the target address. The level of confidence also depends on token protection, forwarding possibilities, request binding, and execution environment.

It does not by itself prove that:

- The responder is the legal or sole owner of the mailbox.
- One email corresponds to exactly one human or one customer.
- That person is currently an employee of the company owning the domain.
- That person is entitled to receive all invoices, approve actions, or administer a tenant.
- The address will not be revoked, reassigned, or transferred to another manager in the future.

Therefore, a promotion-abuse control system cannot rely solely on "once per verified email" to guarantee "once per person." Aliases, shared mailboxes, and catch-alls can cause those two concepts to diverge.

### 4.2. Necessary Condition Is Not Sufficient Condition

Example policy for activating a billing contact:

```text
allowBillingDelivery = actorMayConfigureThisContact
    AND contactIsBoundToThisCustomerOrContract
    AND acceptableEmailControlEvidenceExists
    AND evidenceMatchesThisBindingAndPurpose
    AND recipientMayReceiveTheInvoiceData
    AND endpointAndDeliveryPolicyAllowUse
```

The email control signal satisfies only one part of the expression. It must not be turned into a grant to read invoices of all customers sharing a domain or a grant to change an existing account's email.

Similarly, accepting a tenant invitation requires a valid invitation, the exact tenant/role, and eligibility conditions; verifying an email does not permit altering `tenantId` or `role` in the invitation. Discount approval authority also depends on assignment, limits, and separation-of-duties rules.

## 5. Classifying Signal Sources and Trustworthiness

| Source | Useful Value | Additional Checks |
| --- | --- | --- |
| Properly designed local challenge | Evidence of target control within a specific request | Secret, binding/version, expiry, one-time use, and subject context |
| Verified IdP claim | Issuer's contract assertion about the subject's email | Valid token/flow, issuer–subject mapping, claim semantics, and assurance level |
| Manual admin entry | Attestation by an actor with operational authority | Reason, scope, review; never masquerade as a local mailbox challenge |
| Delivery/open/click event | Operational mail-sending telemetry | Never use as ownership proof or approval proof |
| Address in From/Reply-To | Data supplied by the email | Never use alone to identify a business sender |
| Domain DNS/MX | Domain infrastructure signal | Does not prove a specific mailbox exists or user authority |
| Imported list with verified column | Data requiring provenance evaluation | Do not import directly as evidence with the same freshness and assurance as local verification |

Do not collapse `ADMIN_ATTESTED`, `LOCAL_CHALLENGE_COMPLETED`, and `IDP_ASSERTED` into a single `VERIFIED` source. Policy may accept them for different purposes, but the audit log must reflect the actual source.

### 5.1. The `email_verified` Claim in OpenID Connect

According to OpenID Connect, `email_verified=true` means the provider took steps to verify that the user controlled the email **at the time of verification**; the exact method depends on the trust framework and deployment agreements. The claim does not guarantee that the address is unique or immutable. [Source: OpenID Connect Core, Section 5.1](https://openid.net/specs/openid-connect-core-1_0.html#StandardClaims).

Process the claim only through a valid OIDC flow and an adapter that has verified the token/assertion per contract: trusted issuer, right audience, signature, expiration, and appropriate flow bindings. An ID token submitted to an arbitrary endpoint does not grant authority to change another subject's contact.

Maintain identity mapping using issuer–subject. If an email from an IdP matches a local account, do not automatically merge the two accounts; an account-linking workflow proving authority over the involved identities is required. When the issuer does not provide the mailbox verification timestamp, store the assertion observation time separately and mark the actual control verification time as unknown.

`iat` is the token issuance time; `auth_time` is the authentication time per OIDC semantics. Do not treat them as the time the mailbox was just re-verified. A freshly issued token may carry an email verification result from long ago.

### 5.2. DKIM and Email Infrastructure Answer a Different Question

DKIM binds a signing domain's responsibility to a message and distinguishes the signer from the claimed message author. It is not proof that the sender has authority over an order or is a specific account principal. [Source: RFC 6376](https://www.rfc-editor.org/rfc/rfc6376.html).

Therefore, a validly signed inbound email or an email from a familiar domain must not automatically be used to change contacts, approve refunds, or grant permissions. Integrations accepting commands via email require a dedicated protocol and authorization policy binding the right principal, resource, purpose, and replay protection.

## 6. Business Invariants for Ownership Signals

| Code | Invariant | Example Violation |
| --- | --- | --- |
| S1 | Signal is bound to the exact subject and email binding/version | Verifying A then flipping the flag for B |
| S2 | Source and method cannot be self-asserted as trusted by the client | JSON containing `verificationSource=trusted-idp` |
| S3 | Conclude only what the evidence actually proves | Delivery becomes user verification |
| S4 | Freshness and observation time are not conflated | `received_at` recorded as the IdP's `verified_at` |
| S5 | Challenges and results are used only for their exact purpose/scope | Contact verification used to reset MFA or approve prices |
| S6 | Proof consumption and effect creation are concurrency-controlled | Token used twice to claim two promotions |
| S7 | Business grants are never created solely because an email is verified | Corporate domain auto-grants tenant admin |
| S8 | Revoking or replacing a binding does not resurrect old proofs | Slow job writes VERIFIED after the contact was revoked |
| S9 | Address comparison rules are consistent and do not mis-merge principals | Alias normalization merges two accounts into one |
| S10 | Audit preserves decision rationale and evidence limits | Storing only a boolean without source or scope |

These invariants must apply across registration, data imports, IdP sync, local verification, recovery, and batch jobs. Protecting the main endpoint while allowing an import or support tool to write `verified=true` directly still breaks the model.

## 7. Evidence Model Instead of a Global Boolean

```text
email_binding(
    binding_id, subject_id, identity_realm_id,
    original_address, comparison_key,
    binding_version, lifecycle_state
)

email_control_signal(
    signal_id, binding_id, binding_version,
    signal_type, trusted_source_id,
    external_subject_reference,
    control_verified_at, observed_at, expires_at,
    declared_or_accepted_scope, assurance_context,
    state, policy_version
)

email_challenge(
    challenge_id, binding_id, binding_version,
    subject_id, purpose, request_id,
    token_verifier, issued_at, expires_at,
    consumed_at, status
)
```

`control_verified_at` may be unknown for assertions from external sources. `observed_at` is when the system received the signal; the two columns must not be substituted for one another to bypass freshness requirements. `expires_at` or policy lifetimes must accurately express the trust window rather than fabricating a new verification date.

`declared_or_accepted_scope` must distinguish the scope the source actually asserted from the purposes for which internal policy allows the evidence to be used. If an IdP only asserts that it verified the subject's email, do not record in audit that the IdP approved a billing contact or an application refund request.

A signal is a historical observation with provenance; whether current policy still accepts it is a separate decision. An old signal need not be deleted once it is no longer accepted for a sensitive purpose. Preserving history helps explain why a contact was previously activated and when the system requires re-verification.

### 7.1. Binding States and Signal States

```text
Binding: PROPOSED -> ACTIVE -> REVOKED
Signal:  PENDING  -> VERIFIED -> STALE / REVOKED
Challenge: ISSUED -> CONSUMED / EXPIRED / CANCELLED
```

This is an illustrative model, not a universal state machine for every table. A verified signal does not automatically make a binding active: the binding still requires authority and workflow conditions. A revoked binding also does not erase the history that mailbox control once occurred; it merely stops being usable to trigger new effects outside policy.

## 8. Recording a Local Challenge Without Mis-Verifying a Binding

### 8.1. Illustrative Flow

```mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant D as Database
    participant M as Mail channel
    U->>A: Propose contact within permitted scope
    A->>D: Save binding/version and purpose-scoped challenge
    A->>M: Send token to pinned address
    U->>A: Open confirmation page
    U->>A: POST proof with matching context/challenge
    A->>D: Lock and verify binding, token, expiry, purpose
    A->>D: Record signal and consume challenge in same transaction
    A-->>U: Proof recorded
    Note over A,D: Contact activation or business grants require separate policy
```

Random tokens require a cryptographic source, sufficient entropy, one-time use, and expiration. Never log secrets or full verification URLs. OWASP recommends these properties for email verification. [Source: OWASP Email Validation and Verification Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Email_Validation_and_Verification_Cheat_Sheet.html#email-ownership-verification).

A GET page should not directly grant permissions or consume proof. Require an explicit confirmation action and protect the request per the session model. Accessing the URL by a scanner must not automatically activate an account/contact without user intent.

For logged-in users, verify that the context matches the subject. For enrollment without an active account yet, require a bound registration context and a dedicated activation policy. Never attach to an existing subject merely because someone presents a token sent to an address matching that subject's email.

### 8.2. DTO and Java Pseudocode

```java
public record SubmitEmailProofCommand(
    UUID challengeId,
    String token
) {}
```

Do not accept `verifiedEmail`, `subjectId`, `verifiedAt`, or `trustedSource` to override data pinned on the challenge.

```java
// Pseudocode: helpers represent the responsibilities of each component.
EmailProofResult submitProof(
    VerificationContext context,
    SubmitEmailProofCommand command
) {
    var reference = challenges.requireAccessibleReference(
        context, command.challengeId()
    );

    return transactions.required(() -> {
        var binding = bindings.lockInRealm(
            context.identityRealmId(), reference.bindingId()
        );
        var challenge = challenges.lockForBinding(
            command.challengeId(), binding.id()
        );
        authority.requireMaySubmitProof(context, binding, challenge);
        tokens.requireValid(command.token(), challenge.tokenVerifier());

        if (challenge.isConsumed()) {
            return proofs.authorizedMinimalReplay(context, challenge);
        }
        challenge.requireIssuedAndNotExpired(clock.instant());
        binding.requireVersion(challenge.bindingVersion());
        binding.requireAcceptableLifecycle(challenge.purpose());
        policy.requireExpectedProofPurpose(context, binding, challenge);

        var now = clock.instant();
        var signal = signals.recordLocalCompletionOnce(
            challenge.id(), binding, challenge.purpose(), now
        );
        challenge.markConsumed(now);
        audit.recordEmailControlSignal(context, binding, challenge, signal);
        outbox.recordEmailControlSignalObserved(binding, signal);
        return EmailProofResult.recorded(signal.id());
    });
}
```

`recordLocalCompletionOnce` requires a unique constraint per challenge or an equivalent lock; every proof-recording path must coordinate using the same locks/versions. Do not rely on an out-of-transaction `if (!exists)` check followed by an insert. The signal and consumed state must commit together so a token is never consumed without saving the signal, or a signal created twice.

A replay returns only a minimal result after verifying context and token, without consuming a second time or emitting new business events. A challenge already consumed for an old binding must never be used to create a signal for a new binding; the historical result stays with the original binding.

This code does not yet activate the contact, grant roles, or complete an account email change. If those steps happen in the same transaction in a product, full authority, request version, and state machine checks must still be applied before producing any effect. Never append an untargeted `users.setVerified(true)` at the end of this helper.

### 8.3. Resends and Network Errors

Resending a challenge must preserve the exact target/purpose and specify whether old tokens remain valid or are invalidated. Challenge generation increments are managed by the server; clients must not reset expiry or turn a token for one purpose into another purpose.

If a submit request times out after commit, a retry returns the recorded outcome without issuing a new grant or promotion. Outbox workers must also handle duplicates. Never treat provider delivery or a retry callback as a local challenge completion.

Rate limits per actor, subject, and target address help reduce brute force and email bombing. Responses must avoid leaking email-to-account relationships outside scope; generic messages are insufficient if error codes, response bodies, or status APIs still permit user enumeration.

## 9. Receiving Signals from IdPs and External Sources

### 9.1. Separating the Authentication Adapter from Business Policy

An internal data type can represent an assertion verified by the adapter:

```java
public record AcceptedEmailAssertion(
    String trustedIssuerId,
    String externalSubject,
    String assertedEmail,
    boolean issuerSaysEmailVerified,
    Instant controlVerifiedAtOrNull,
    Instant observedAt,
    String assertionReference
) {}
```

Type names do not create trust on their own. Only an authenticated flow adapter may instantiate this object; never deserialize a public request into this record. `assertionReference` is for safe auditing, not for logging raw ID tokens.

Policy processes the assertion in steps:

1. Identify the internal subject from the issuer–subject mapping or an authorized registration/linking flow.
2. Match the asserted email against the exact candidate binding according to the comparison policy.
3. Check whether the source is accepted for this signal type and purpose.
4. Store the assertion with provenance, observation time, and control verification time if actually present.
5. Evaluate separately whether to use the signal for contact activation, data delivery, or other actions.

Do not call `findUserByEmail(assertedEmail)` and attach the signal to the returned account while bypassing identity mapping. Nor take a `true` boolean from an arbitrary issuer to substitute for a required unauthenticated issuer.

### 9.2. Historical Data and Admin Attestation

If an import has a `verified=true` column without source, method, or timestamp, record it as legacy data with an appropriate trust level or require re-verification per policy. Do not set `verified_at=now` merely because the batch job just ran.

An administrator may attest a contact under a contracted workflow, but the real actor and real evidence type must be recorded. If an admin action writes `LOCAL_CHALLENGE_COMPLETED` directly, the audit log will no longer reflect what the system actually knows.

A validly signed external piece of evidence still requires checking scope, target, and source. A signature protects assertion integrity; it does not grant the payload authority over arbitrary subjects across the platform.

## 10. Freshness, Revocation, and Changes in Control

### 10.1. No Universal TTL for All Purposes

A signal may suffice for displaying a verified contact in a profile but be insufficient for changing a recovery channel or receiving sensitive reports after a long period. Freshness policy must depend on purpose, source, assurance, risk events, and product commitments.

If the IdP's mailbox verification timestamp is unknown, the system cannot claim that the evidence is fresh within a specific window solely because a token was recently issued. Policy may accept the source under contract for low-sensitivity purposes, or require a fresh local challenge and additional checks for other purposes.

Re-verification adds only fresh evidence of address control at a new point in time. It does not restore a revoked tenant membership, make the user an approver, or prove the recipient is still employed by a company.

### 10.2. Events Requiring Re-evaluation of Signal Usage

| Event | Meaning | Illustrative Behavior |
| --- | --- | --- |
| Address or binding version change | Old evidence does not apply to the new target | New binding starts with its own proof state |
| Contact revoked | No longer usable under the prior relationship | Block new effects and handle pending intents per policy |
| Suspected mailbox or token compromise | Security assumptions of the signal may be broken | Invalidate usable challenges/evidence and require appropriate remediation |
| Hard bounce or address error | Channel may be unable to receive mail | Update deliverability; do not automatically conclude who owns the mailbox |
| Employee leaves organization | Business authority may have ended | Revoke grants/memberships, not merely flip an email flag |
| Alias/domain reassigned | Current controller may differ from history | Never use the email string to transfer assets or merge accounts |

Bounce and ownership are distinct dimensions. A delivery failure does not prove someone else took over the mailbox; a successful delivery does not prove the user verified it.

### 10.3. Preventing Stale Jobs from Resurrecting Proofs

Suppose a binding was revoked at version 4, while a delayed worker receives a callback generated for version 3. The worker must check the version/lifecycle and purpose before recording or using the signal. Do not perform a "last event wins" update based solely on message arrival time.

The signal can be kept as a historical observation without allowing it to reactivate a revoked binding or grant. This decision must be explicit; a newly received message does not mean a newer business state.

## 11. Using Signals in Business Decisions

### 11.1. One Signal, Multiple Purposes

| Decision | Role of Email-Control Signal | Independent Conditions Still Required |
| --- | --- | --- |
| Normal contact activation | Evidence that the address can be controlled per workflow | Authority to create contact and binding scope |
| Receive invoices | One condition for using the endpoint | Customer/contract relationship and permission to receive data |
| Join tenant via invitation | Matches invitation email condition if policy requires it | Valid invitation, exact tenant/role, and grant rules |
| Claim first-time promotion | Bounded anti-abuse signal | Rules keyed by customer/account/trusted entity; do not equate email with a person |
| Discount approval | May serve as the challenge delivery channel | Assignment, limits, separation of duties, request version, and execution authority |
| Change existing account email | Proves the new destination per workflow | Authority grounded in existing identity and email-change policy |
| Account linking | Attribute for user matching | Proof of authority over the involved identities and linking policy checks |

A risk score can help decide whether to demand additional evidence, but should not waive mandatory conditions such as the right tenant or exact subject. High scores from domain, delivery, or login history cannot fix a proof attached to the wrong binding.

### 11.2. Return Structured Outcomes with Reasons Instead of Ubiquitous Booleans

Policy can return a structured result:

```text
decision: ACCEPT / REQUIRE_FRESH_PROOF / DENY
reason: SOURCE_NOT_ACCEPTED / BINDING_MISMATCH /
        AGE_UNKNOWN / PURPOSE_NOT_COVERED / REVOKED / ACCEPTED
binding_id and binding_version
signal_id, signal_type, source_id
purpose, policy_version, and evaluation timestamp
```

Do not build a function `isEmailVerified(user)` and call it for login, recovery, invoicing, and approval without passing purpose and context. A semantic function such as `evaluateEmailControlFor(binding, purpose, policyContext)` keeps the limits of the signal explicit.

An `ACCEPT` decision at the evidence layer is not yet an `ALLOW` for the business command. The execution service must still verify object-level permissions, state, amounts/limits, approvals, and deduplication controls.

### 11.3. Preserving Conditions Across Queues

If a worker uses a signal to produce a later effect, the message should reference the binding/version, purpose, signal, and related resource. The worker re-checks conditions at the published decision boundary rather than blindly trusting a `verified=true` field in the queue.

If a signal is used to grant a sensitive privilege, checking the signal and writing the grant require an appropriate transaction or versioning mechanism so the binding cannot change after the check. A late callback or retry must not re-issue a revoked grant. Event-level idempotency does not replace unique constraints or state machines on grants and promotions.

## 12. Address Comparison and Inferences That Misidentify Principals

### 12.1. Normalization Must Be Consistent and Bounded

Store the original address and a comparison key according to a unified policy. Do not strip dots or `+tag` parts based on one provider's habits across all domains; the local-part can carry different semantics. Unicode/IDN support and comparison rules must be defined consistently. [Source: OWASP Email Validation and Verification — Email Canonicalization](https://cheatsheetseries.owasp.org/cheatsheets/Email_Validation_and_Verification_Cheat_Sheet.html#email-canonicalization).

Consistency must span registration, login lookup, password reset, proof target, unique indexes, caches, and account linking. For example, if registration treats A and B as distinct while recovery merges them, a valid proof could be applied to the wrong account.

Never use "looks similar" as a condition for merging identities. Visually similar addresses may warrant warnings or policy restrictions, but must still be processed according to actual identifiers rather than redirecting proofs to an address the system guesses is intended.

### 12.2. Aliases, Catch-alls, and Corporate Domains

A single mailbox can receive many aliases; a catch-all can receive addresses never assigned to a specific employee. That does not render verification worthless, but it invalidates the assumption that every address is an independent person.

Having an email at a corporate domain does not prove the person has authority to manage the domain, sign contracts, approve prices, or administer a tenant. If a product supports domain-based self-joining into an organization, it must have a dedicated onboarding policy covering registered domains, granted membership tiers, invitation/approval conditions, and revocation.

An email reused after an employee leaves must not inherit the prior subject's data and grants. Bind assets to subject IDs and internal relationships, not to string equality of an address over all time.

### 12.3. Do Not Infer Trustworthiness from Brand or Domain Type

Addresses on well-known providers can be used in attacks; addresses on small domains are not wrong by default. Disposable-domain lists or reputation can serve as business risk signals, but they do not replace challenges and do not create authority.

Do not upgrade weak evidence into strong evidence merely because a user paid, the email contains `admin` or `finance`, or the user claims to be an administrator. Those attributes must have their own authoritative sources and permission models.

## 13. Auditing and Testing Reasoning Correctness

### 13.1. Audit What the System Actually Knows

An evaluation record may contain:

```json
{
  "subjectId": "USER-101",
  "bindingId": "EMAIL-BINDING-8",
  "bindingVersion": 2,
  "signalId": "SIGNAL-12",
  "signalType": "IDP_ASSERTED_EMAIL_CONTROL",
  "sourceId": "TRUSTED-ISSUER-A",
  "controlVerifiedAt": null,
  "observedAt": "2026-11-22T03:00:00Z",
  "purpose": "BILLING_CONTACT_ACTIVATION",
  "decision": "REQUIRE_FRESH_PROOF",
  "reasonCode": "CONTROL_VERIFICATION_TIME_UNKNOWN",
  "policyVersion": 4
}
```

This is an example of a policy requiring freshness that the assertion cannot satisfy. The observation timestamp and decision outcome do not claim that the IdP just verified the mailbox. The IDs and timestamps are illustrative data only.

Record the actor/job, a safe source reference, related challenge/request, and final effect if any. Never log raw tokens, full URLs containing secrets, or complete ID tokens; restrict access to addresses and identity evidence.

Monitor the rate of signals from imports/admins, repeated challenges to the same destination, untrusted source claims, signals used for the wrong purpose, stale jobs trying to activate bindings, and multiple subjects sharing an address per policy. Monitoring data should aid investigation without automatically concluding that every shared mailbox is fraud.

### 13.2. Test Matrix

Verify both the evidence outcome and the business effect. An endpoint that technically returns "verified" can still be flawed if it grants unauthorized permissions.

| Scenario | Expectation | Evidence to Check |
| --- | --- | --- |
| Client sends `email_verified=true` | No trusted signal created | Source comes from adapter/server |
| Challenge for A, binding changed to B | B is not verified | Target/binding version checked |
| Subject A's token submitted in context B | Blocked | Subject and request context match |
| Contact verification token used to approve prices | Blocked for wrong purpose/authority | Approval state does not transition |
| Expired or used token replayed | No new signal/effect created | Consumed state and unique constraint |
| Two concurrent submissions of the same token | One valid recording per contract | Signal, consumed state, and outbox consistent |
| Provider reports delivery/open/click | Updates only appropriate telemetry | Does not set mailbox control to VERIFIED |
| Scanner performs GET on verification link | Does not auto-grant permission | Account/contact not activated by GET |
| Untrusted IdP asserts email verified | Source rejected | No signal created as if from registered issuer |
| Valid token but issuer–subject not bound to target subject | Does not auto-link by email | Account mapping unchanged |
| IdP issues fresh token without mailbox verification time | Control timestamp kept unknown | Not substituted with iat/auth_time/observedAt |
| Import `verified=true` without provenance | Legacy/attested per policy or requires fresh proof | Does not masquerade as local completion |
| Admin override | Proper authority and true evidence type | Audit preserves actor and source |
| Binding revoked then late callback arrives | Not reactivated | Lifecycle/version remains protected |
| Same mailbox with multiple aliases claiming promotion | Handled by dedicated anti-abuse policy | Never assumes one email equals one person |
| Corporate domain email | Does not auto-grant admin/approval authority | Business grants checked separately |
| New employee receives reassigned address | Does not inherit prior subject's assets | Permissions bound to subject ID |
| Different normalization between login and recovery | Detected and mis-resolution prevented | One consistent comparison policy |
| Valid signal but invoice receipt permission revoked | Data not sent without authorization | Evidence ACCEPT does not replace business ALLOW |
| Signal commit succeeds but client times out | Retry does not duplicate effects | Idempotency and outbox remain accurate |

Concurrency tests should overlap two tasks around token consumption or binding changes. Also inject failures before commit, after commit, and before queue acknowledgment. Never merely mock `emailVerified=true`, because that bypasses the very trust boundary under test.

Some properties suitable for property-based testing:

- Changing the target or binding version must never preserve the ability to use an old proof for the new binding.
- No self-asserted source from a request can become a trusted source without going through an authenticated adapter.
- An unknown timestamp never becomes a fresh timestamp merely because a message is reprocessed.
- Every business effect has complete authorization grounds beyond email-control evidence.

## 14. Applied Exercises

### Exercise 1: Classify Existing Data

A system stores `email`, `verified`, `deliveredAt`, `idpIssuer`, and `lastLoginAt`. Identify which columns are telemetry, which lack provenance, and why mailbox verification time cannot be inferred from the most recent login. Propose a migration model that does not automatically promote legacy data into strong evidence.

### Exercise 2: IdP Claims and Account Linking

An IdP returns an email matching a local account with `email_verified=true`, but the external subject has not been linked yet. Design a flow allowing the user to link both identities without auto-merging by email. Specify the required proofs and audit records when linking is rejected.

### Exercise 3: Customer-Scoped Promotions

The product wants "each customer can receive only one promotion." Show why a verified email is insufficient to represent a unique customer. Design invariants around the chosen business entity, unique constraints, and a transaction for two concurrent promotion claims.

### Exercise 4: Old Contact and Stale Signal

A billing contact is revoked while a verification callback is pending. Write the timeline and choose how to preserve the historical observation without reactivating the contact or sending invoices. Explain the difference between a signal that occurred and an authority that remains active.

## 15. Key Takeaways

An email ownership signal is evidence with a source, target, timestamp, and limits. It generally speaks to the ability to control an address within a workflow, not proof of a unique human or comprehensive business authority.

Bind signals to a binding/version, preserve provenance, and distinguish observation time from verification time. Then evaluate by purpose alongside object-level permissions, state machines, and deduplication. A `verified=true` flag is safe only when every consumer understands and enforces those limits.
