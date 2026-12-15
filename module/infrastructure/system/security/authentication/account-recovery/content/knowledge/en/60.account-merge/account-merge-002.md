# Account ownership proof in account merging

## 1. Why does merging require proof for each account?

A person may create multiple accounts within the same service: one using a password, one using federated login, or an old account that no longer has a convenient authentication method. Merging helps consolidate data and sign-in methods into one surviving account. However, it is also a way to transfer access to data if the system verifies incorrectly.

Suppose a user controls account A and requests to import all of B's data into A. If only login to A is required, that person could pick someone else's account B. If the system relies solely on two accounts sharing the same email, an attacker could exploit recycled emails, misbound identities, or unverified profile data.

**Account ownership proof** in a merge flow is system-verified evidence establishing that the requester has authority to act on each participating account, at the assurance level required by policy. It must be bound to the exact merge operation, not merely prove that the person signed in somewhere in the past.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this requirement is especially critical when an account has lost its password, MFA, passkey, or authentication device. The merge operation must not become a shortcut to bypass the recovery workflow for an account whose control has not been proven.

A foundational principle is:

```text
Eligible for merge consideration =
    valid proof for account A
    AND valid proof for account B
    AND consent to the exact merge plan
    AND merge authorization under policy
    AND permitted by risk evaluation
```

Having sufficient ownership proof does not mean all data, roles, and sessions are permitted to be combined. Which data gets transferred still requires its own plan and rules.

## 2. Distinguishing identity, control, and merge authority

The word "ownership" easily leads designers to conflate several different concepts:

| Concept | Question to answer | Example limitation |
| --- | --- | --- |
| Human identification | Who is the person presenting evidence? | Valid identity documents do not automatically prove rights to a specific account |
| Account control | Which account's authentication conditions does that person satisfy? | A stolen session can create the appearance of control |
| Data authority | Which resources is that person permitted to transfer? | A user can read group data without owning the group |
| Merge consent | Did the authorized person approve this exact change? | Successful login is not consent to transfer data |

Two accounts accessed by the same person are not necessarily permitted to merge. One account may belong to an organization, have retention requirements, or hold tenant-bound roles. Conversely, an administrator with account management privileges does not automatically have the right to transfer all of that user's data into a personal account.

Policy must define the supported scope. For example: allow an individual to merge two personal accounts within the same tenant after re-authenticating both; disallow self-service when either side is a service account or an organizational account. Moving data between two different people, staff handovers, or organizational ownership transfers should have dedicated workflows rather than masquerading as personal account merges.

## 3. What proof is valid and how far does it go?

The strength of proof depends on the authentication mechanism, timing, verification source, and risk context. There is no trustworthy `owner=true` field if the client supplies it itself.

| Evidence type | Can help establish | Should not immediately infer |
| --- | --- | --- |
| Re-authentication with enrolled method | Current control at that method's assurance level | Permission to merge all resources |
| Fully verified federated authentication | Authority over a specific principal from the identity provider | All accounts with the same email have the same owner |
| Validly completed recovery workflow | Access re-established per policy | No further risk or auth checks needed for merge |
| Mailbox control | The person received mail at check time | Full authority over an account with stronger MFA |
| Profile info or usage history | Context supporting investigation | Sufficient evidence to transfer access rights |
| Decision from organization admin system | Authority within the granted scope | Permission to bypass tenant limits or resource ownership |

Knowing a display name, date of birth, email, phone number, or an old transaction is not inherently sufficient. Such information may be public, shared, or leaked. A support agent seeing two similar profiles does not constitute ownership proof either.

For sensitive accounts, policy may require step-up authentication with an enrolled method, additional verification, a waiting period, or manual handling. These conditions must be determined by risk level, not lowered merely because the user wants to merge quickly.

### Matching emails are a signal, not a conclusion

An email address can change owners or be recycled. An address may be an alias, shared mailbox, or user-entered profile field. Normalizing dots, suffixes, or casing under a generic rule can conflate addresses that the provider actually treats as distinct.

Even when both systems carry a verified-email indicator, that mainly reflects each system's email check process. It does not by itself prove the same person has authority to merge the two current accounts. Use internal account identifiers and stable federated identities, and require evidence for each side.

## 4. Identifying the right accounts and identity sources

Merging should use stable internal account IDs along with the corresponding tenant or administrative domain. Emails and usernames are for display or controlled lookup, not unique keys of ownership.

For federated identities, the issuer and subject must be distinguished within the integration context. An identifier pair such as `issuer + subject` identifies a principal under the provider's contract; a standalone subject should not be treated as unique across all identity sources. Do not link accounts solely by the email field in a login response.

When using an authentication result from a provider, the service must verify the authenticity and protocol constraints in use: issuer, audience, expiration, correlation with the login request, and replay protection. Do not treat a screenshot of "login successful," an account name in a browser page, or client-constructed JSON as proof.

Federated login success must also map to the exact internal account selected. If the user selects the wrong principal at the provider, the flow must stop or prompt re-selection; do not silently switch the merge target to a different account.

Freshness of a local session and freshness of actual authentication must be distinguished. Re-opening an application session via an existing SSO session does not necessarily mean the user just presented an authentication factor. Policy must rely on verified facts and an assurance level appropriate for the sensitive action.

## 5. Binding proof to a specific merge plan

A generic proof such as "authenticated account B today" can be abused for a different merge operation. Create a **merge intent** before collecting proof, containing an immutable or explicitly versioned proposal.

```text
MergeIntent
  intent_id
  tenant_id or policy-allowed tenant scope
  source_account_id
  destination_account_id
  proposal_version
  allowed_data_categories
  credential_and_session_plan
  policy_version
  expires_at
  state
```

The source account is the side whose data or links are transferred; the destination account is the side retained under the plan. Reversing source and destination can alter the outcome and must therefore be treated as changing the proposal, not a display option.

Proof for each side should bind at a minimum to:

```text
intent_id + proposal_version + proposal_digest
account_id + proof_purpose + challenge_id
verified_authentication_reference
verified_at + expires_at + consumption_state
```

`proof_purpose` indicates whether the proof is for the source or destination account of the merge. The challenge must be unpredictable, time-bound, and verified server-side. A nonce merely placed in a URL without being matched against trusted state provides no useful binding.

A signature or hash does not by itself replace context checks. A proposal hash helps verify content matching if creation and storage are protected. A signature on an assertion must be verified together with issuer, audience, expiration, purpose, and replay resistance according to the architecture used.

If the destination account, merge direction, data scope, or credential-handling plan changes, a new version must be created and affected proofs or consents must be re-established per policy. Do not take proof for a smaller proposal and use it to execute a larger one.

## 6. Flow for proving authority over both accounts

A controlled self-service flow may proceed through the following steps:

1. The user authenticates into the current account and selects the merge feature in the official interface.
2. The server creates a merge intent, fixing the source, destination, and proposed plan.
3. The user re-authenticates for the first account as required by policy.
4. The server creates the first proof bound to the exact intent and verified account ID.
5. The user completes a separate authentication flow for the second account.
6. The server verifies that the result belongs to the exact second account and creates the corresponding proof.
7. The user reviews the direction, scope, conflicts, and consequences of the merge; the system records required consent for both sides.
8. The server re-checks all conditions immediately before consuming execution authority.

Separate authentication does not necessarily require two different devices or two different people. It means each account must have properly verified evidence, rather than inferring B is verified merely because the current session is signed in to A.

The two flows may occur in the same browser or across different sessions if the design supports it. In either case, results must return to the exact intent and exact side. Do not use a global session flag like `secondAccountVerified=true` without knowing which account, which proposal, and which expiration apply.

### Preventing session confusion and attacker-driven login

The flow must defend against CSRF, account confusion, and authentication result swapping according to the implemented protocol. Do not let an external page initiate or complete a merge using the user's open session. Callbacks must bind to server-managed initiation state and must not trust identifying parameters from the client.

Clearly display which account was just verified and which account will be retained. Successfully signing in to an account prepared by an attacker must not silently attach the victim's data to that account. A redirect to a "success" page is merely a navigation outcome, not proof or final consent.

The user must be able to cancel. Cancelling an intent invalidates related continuation permissions per policy; a late callback must not revive a cancelled intent.

## 7. When one account has lost access

A common scenario is that the user can sign in to A but states B is their old account whose password and MFA are now lost. That claim is grounds to start recovery for B, not sufficient proof to transfer B into A.

The appropriate flow is:

```text
Currently controls A
    ↓
Cannot authenticate B
    ↓
Execute recovery workflow for B under B's policy
    ↓
Complete identity verification, risk evaluation, and mandatory conditions
    ↓
Re-establish authentication capability for B
    ↓
Separately evaluate whether B is eligible to participate in a merge
    ↓
Create or refresh merge proofs for A and B
```

Do not send B's recovery token to the new email attached to A merely because the requester is signed in to A. The receiving channel for B's recovery flow must be acceptable under B's policy. If the channel must be changed due to lost access, that change must also be verified rather than inferred from the desired destination account.

A recovery token for B should carry only its granted scope. A token authorizing MFA re-enrollment does not implicitly authorize data merging. Do not pass that token to the merge endpoint as if it were a full authentication session.

A newly recovered account may require a waiting period, step-up authentication, or manual review before an irreversible or hard-to-undo change. Policy must define criteria and durations based on risk; there is no single number of minutes suitable for all services. Changing an email, recovering MFA, and immediately requesting a merge is a sequence of changes that must be evaluated together.

If sufficiently strong proof cannot be gathered for B, keep the request pending, reject it, or route it to an allowed workflow. Support staff must not manually set `ownership_verified=true` because the two profiles look alike. Administrator approval can be an additional condition, but it does not turn weak evidence into established ownership.

## 8. Proof and consent must match

A person may be able to sign in to two accounts yet not understand that the operation is about to retire one identity, alter login bindings, or move data. Therefore, consent must be recorded for a specific plan after consequences have been clearly presented.

Confirmation content should state at a minimum:

- Which account is the source and which account is retained.
- Data categories to be transferred, excluded data, and unresolved conflicts.
- Which login methods will be kept, removed, or require re-enrollment.
- How roles, organization memberships, and special privileges are handled.
- How old sessions will be revoked or restricted.
- Cancellation options, execution start timing, and undo limits.

Do not apply a blanket rule that unions all privileges. If A is a personal account and B holds an organization-granted role, proof of control over B does not necessarily permit carrying that role over to A. Privileges tied to organization or employment status must be re-determined from the authoritative grant source.

Similarly, a shared resource does not become the merging user's private property merely because they have read access to it. The plan must distinguish owned resources, group memberships, and shared permissions.

Authentication methods must not be blindly combined either. An old password or weak recovery channel from the source account can lower the protection level of the destination account. The plan to retain or remove credentials must be permitted by policy, properly consented to, and re-verified before execution.

Decisions and consent must bind to the same version, proposal fingerprint, and accounts. If a party consented to moving learning data and the proposal later adds billing data, do not use the old consent to transfer both.

## 9. Java example: verifying proof binding

The following example illustrates solely whether a proof record matches the account and proposal under evaluation. Objects must be loaded from server-managed storage after authentication has been verified. Do not accept a client-supplied `OwnershipProof` object and trust it.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

enum ProofPurpose {
    SOURCE_ACCOUNT,
    DESTINATION_ACCOUNT
}

record MergeIntent(
        UUID id,
        UUID tenantId,
        UUID sourceAccountId,
        UUID destinationAccountId,
        long proposalVersion,
        String proposalDigest,
        Instant expiresAt) {
}

record OwnershipProof(
        UUID intentId,
        UUID tenantId,
        UUID accountId,
        ProofPurpose purpose,
        long proposalVersion,
        String proposalDigest,
        Instant verifiedAt,
        Instant expiresAt) {
}

final class ProofBinding {
    static boolean matches(
            MergeIntent intent,
            OwnershipProof proof,
            ProofPurpose expectedPurpose,
            Instant trustedNow) {

        if (intent == null || proof == null || trustedNow == null
                || expectedPurpose == null
                || intent.id() == null || intent.tenantId() == null
                || intent.sourceAccountId() == null
                || intent.destinationAccountId() == null
                || intent.proposalDigest() == null
                || intent.expiresAt() == null
                || proof.verifiedAt() == null
                || proof.expiresAt() == null) {
            return false;
        }

        if (intent.sourceAccountId().equals(intent.destinationAccountId())
                || !trustedNow.isBefore(intent.expiresAt())
                || !trustedNow.isBefore(proof.expiresAt())
                || proof.verifiedAt().isAfter(trustedNow)) {
            return false;
        }

        UUID expectedAccount = expectedPurpose == ProofPurpose.SOURCE_ACCOUNT
                ? intent.sourceAccountId()
                : intent.destinationAccountId();

        return Objects.equals(intent.id(), proof.intentId())
                && Objects.equals(intent.tenantId(), proof.tenantId())
                && Objects.equals(expectedAccount, proof.accountId())
                && expectedPurpose == proof.purpose()
                && intent.proposalVersion() == proof.proposalVersion()
                && Objects.equals(
                        intent.proposalDigest(), proof.proposalDigest());
    }
}
```

The caller must verify one proof with `SOURCE_ACCOUNT` and another proof with `DESTINATION_ACCOUNT`. Because both account ID and purpose must match, a proof for A cannot substitute for a proof for B.

`trustedNow` must come from trusted server time, not from the client. Proof expiration must be computed from policy and the actual authentication reference; the fact that the snippet sees `expiresAt` is in the future does not mean a user-chosen expiration is valid.

This method does not check all security conditions: it does not yet handle revoked or consumed state, authentication assurance level, maximum freshness per policy, consent, risk, or resource transfer authorization. Those conditions must be checked in the execution gate. The example model restricts to a single tenant; cross-tenant flows require dedicated policy and controls rather than removing the tenant check to make the example pass.

## 10. Expiration, revocation, and single-use execution

Control proven at one point in time is not permanent authority. While a request is pending, an account might be locked, a user might report compromise, a password might change, or an identity link might be revoked.

Proof must have an appropriate expiration, reference the authentication event, and carry an invalidatable status. Relevant security changes must cause the execution gate to re-evaluate or require fresh proof per policy. Do not check only a signature and ignore current account state.

### Checking immediately before use

Right before execution, the server must verify:

1. The intent is in an allowed state and has not expired or been cancelled.
2. Both accounts still match the exact identifiers, scope, and merge eligibility.
3. Each side's proof matches version, purpose, scope, and expiration.
4. No proof has been revoked or consumed contrary to the contract.
5. Assurance level, authentication freshness, and post-recovery conditions still meet policy.
6. Consent, additional approvals if any, and risk evaluation remain valid.
7. Account state has not been skewed from the plan by a competing merge or modification.

Checking at the confirmation screen and executing later via a client-sent `canMerge=true` flag creates a time-of-check to time-of-use gap. Do not let the client decide that prior conditions still hold.

In a transactional database, you can lock or check versions of the intent, both accounts, and related proofs; verify conditions and then record consumption together with the execution plan in one transaction. Cancellation, proof revocation, and account modification paths must obey the corresponding coordination mechanism. Locking a row does not automatically lock every side effect in external systems.

If proof depends on an external identity provider or authorization system, define acceptable freshness, how revocation is detected, and how to handle inability to verify. A local transaction does not guarantee external state remains immutable throughout the process.

### Distinguishing challenge, proof, and execution

A challenge is used to generate proof after successful verification; it should not be replayed to generate unlimited new proofs. Proof is a verified record bound to the intent and checked for validity upon use. Execution is the run of the accepted plan.

These three lifecycles must be linked yet must not be merged into a single all-powerful token. A token used to complete the second authentication must not simultaneously grant permission to download data, change email, and re-execute the merge.

When execution spans multiple services, an execution ID and a mechanism for step-by-step resumption or reconciliation are required. A timeout does not prove no change occurred. A retry must look up or resume the existing plan by deduplication key, rather than creating a new merge run with already-used proofs.

Partially completed steps must be recorded for incident handling. Do not automatically restore old passwords, grant extra permissions, or move extra data as a way to "fix it up" outside the approved plan.

## 11. Risk evaluation and protecting information during proof

The following signals should be evaluated per policy:

- An account was recently recovered or recently changed multiple authentication factors.
- The requester proved only a shared email but could not authenticate one side.
- A newly created destination account wants to receive long-standing data or special privileges.
- The two accounts belong to different organizations, tenants, or subject types.
- The second authentication flow returns a different principal than the selected account.
- Multiple attempts to change source, destination, or reuse expired challenges.
- An account takeover alert or cancellation request exists from an authorized party.

Network and device signals assist evaluation but do not by themselves prove the same owner. Two accounts signing in from the same IP may be two different people; one person may use multiple legitimate networks. Do not use device similarity to replace authentication proof.

Rate-limit intent creation, challenge requests, code entry, and authentication attempts along appropriate dimensions. Do not allow an attacker trying many account IDs to enumerate which accounts have MFA, which emails are in use, or who owns data. Public responses should reveal minimal information; necessary details should appear only after proper authentication and authorization.

Do not ask users to send passwords, backup codes, or secret keys to support staff to "prove ownership." Credentials must be entered into official authentication interfaces. Staff review verification results and necessary records rather than collecting those secrets via chat or tickets.

If identity documents are processed, limit the data collected, who can view them, and retention duration. A reference to the verification result may suffice for the merge record; do not automatically copy raw documents into every participating system.

Notify parties via policy-appropriate channels so they are aware of the request and outcome. Do not include secrets or full details of the other account in emails, especially when authority over both sides has not been established. Notification links should only locate the case; they do not by themselves grant merge authority.

## 12. What must logs prove?

Audit records should explain why a merge was allowed without storing authentication secrets. Useful fields to record include:

```text
intent_id, proposal_version, proposal_digest
source_account_id, destination_account_id, tenant_scope
proof_id_for_source, proof_id_for_destination
verified_authentication_reference, assurance_policy_result
verified_at, proof_expires_at, invalidation_reason
consent_reference, approval_reference_if_required
risk_decision_reference, policy_version
execution_id, outcome, occurred_at, actor_reference
```

Record rejections due to wrong account, wrong purpose, expiration, or replay as well. Do not log full tokens, passwords, MFA codes, or raw sensitive assertions in regular operational logs.

Logs must distinguish "authentication input received," "proof verified," "consented," and "execution authority consumed." If only a single line `ownership passed` is logged, investigators can hardly tell which side the proof belonged to or which proposal it was applied to.

Personnel authorized to process merges should not simultaneously be able to arbitrarily alter history to conceal actions. Access to logs and proof records must be restricted, and historical identifiers must preserve traceability after the source account is deactivated per plan.

## 13. End-to-end scenario

Linh has account A using a password and account B signing in via an identity provider. Linh wants to keep A and transfer personal learning data from B to A. Both accounts display the same email, yet the system does not automatically join them based on that email.

The server creates an intent with A as destination, B as source, and a scope containing only transferable learning data. Linh re-authenticates A, then performs the federated login flow for B. The system checks that the result belongs to the exact principal linked to B and creates two separate proofs, both bound to the intent and proposal version.

Suppose the provider automatically picks a different login session and returns the principal of account C. The system does not treat that successful login as proof for B. The flow prompts re-selection or halts; B's data is neither read nor transferred.

After properly verifying B, Linh asks to reverse direction to keep B instead of A. This is a different proposal because the surviving account and credential-handling plan change. The system refreshes the version and required confirmations rather than reusing authority for the old direction.

In another attempt, Linh cannot sign in to B because the authentication device was lost. The system takes Linh through B's recovery workflow under policy, instead of sending B's token to A to bypass checks. Once access to B is re-established, the merge request is still evaluated separately, including conditions for newly recovered accounts.

Finally, when a valid proposal has sufficient proof and consent, the server consumes execution authority once for the exact plan. Shared resources and organization roles are not automatically combined. Sessions and login methods are handled according to the accepted plan, while logs link both sides' proofs to the actual outcome.

Account ownership proof protects the boundary between "I am using one account" and "I am authorized to transfer rights across both of these accounts." That boundary holds only when proof comes from a trusted source, matches the target subject, is sufficiently fresh, is scoped, is revocable, and is checked at time of use.
