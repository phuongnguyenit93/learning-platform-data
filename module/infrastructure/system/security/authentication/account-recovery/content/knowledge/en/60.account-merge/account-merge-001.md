# Account merge eligibility

## 1. What problem does account merge solve?

A person may create multiple accounts unintentionally: registering once with a personal email, once with federated login, or creating a new account after losing an MFA device. After regaining access to the old account, that person may want to consolidate data and activity into a single account.

**Account merge eligibility** is the set of conditions that determine whether a pair of accounts is permitted to merge within a specific scope. The evaluation must consider account control, subject relationship, data compatibility, access privileges, security state, and safe executability.

In the account recovery module, merging is especially sensitive because the requester may have just gone through a recovery flow with a different assurance level than normal login. If the system only requires signing in to one account and then lets the user select another account to import data from, the merge feature can become an account takeover vector.

The goal is not to merge as many accounts as possible. The goal is to allow only a well-defined change when there is sufficient basis for both accounts and without expanding privileges or losing data outside the permitted scope.

## 2. Distinguishing merge, link, transfer, and recovery

The operations below may appear together in the user experience, yet they have different security boundaries:

| Operation | Primary outcome | Question to resolve |
|---|---|---|
| Account recovery | Regain access to an account | Does the requester have sufficient evidence to recover this account? |
| Account linking | Establish a link between identities or sign-in methods | Who has authority to attach the link and what does the link permit? |
| Account merge | Consolidate permitted parts of two accounts into a chosen outcome | Are both accounts and their data eligible to be merged? |
| Ownership transfer | Transfer ownership of a resource or account to another subject | Who has authority to transfer and who is eligible to receive? |

Merging is not merely changing one account's email to the other's email. Nor is it implicitly a union of privilege sets. A merge design may transfer only personal learning data while keeping transaction records unchanged and without transferring organizational privileges.

For example, account A holds personal learning progress, while account B holds other progress belonging to the same person. A product might allow merging progress after full verification. However, if B is also a member of an enterprise, permission to use enterprise resources does not automatically follow the personal data over to A.

If the goal is only to add a sign-in method to the same account, account linking may be more appropriate than merge. If the goal is to transfer resources between two different people, that is an ownership transfer problem with its own conditions; it should not be called a merge in order to bypass controls.

## 3. Identifying the account pair and merge direction

A request must specify:

- **Source account:** the account whose data is considered for transfer or consolidation.
- **Target account:** the account expected to continue existing as the primary active account.
- **Merge scope:** exactly which data categories, identifiers, and relationships are in scope.
- **Surviving identity:** which internal identity continues to represent the account after completion.
- **Conflict policy:** how to handle items that have differing values or cannot be combined.

The two directions `A → B` and `B → A` can produce different outcomes. They may differ in retained login credentials, resource ownership, billing profiles, or organizational affiliations. Therefore, consent evidence for one direction should not be reused for the reverse direction.

The internal account identifier must be used to bind the operation. Email addresses or display names can change, so they are insufficient to identify the account pair across the entire processing lifecycle.

The system must also reject requests where source and target are the same account. If an account has already been merged previously, its state and current reference must be recognized according to policy, rather than silently creating a new merge chain from an old alias.

## 4. Eligibility condition groups

A useful model separates mandatory conditions from supporting signals:

```text
Eligible(A, B, scope) =
    DistinctAccounts(A, B)
    AND AuthorizedForBoth(A, B)
    AND AllowedSubjectRelationship(A, B)
    AND CompatibleAccountContexts(A, B)
    AND CompatibleDataPlan(A, B, scope)
    AND NoDisqualifyingSecurityState(A, B)
    AND SufficientConsentAndApproval(A, B, scope)
    AND ExecutableUnderCurrentVersions(A, B, scope)
```

This is a conceptual representation, not an expression to be computed from flags submitted by the client. Each condition needs a data source, a verification method, and handling for insufficient information.

| Group | Example condition | Example insufficient basis |
|---|---|---|
| Authority | Appropriate evidence authorizing the operation on both accounts | Only able to sign in to target |
| Subject | Relationship between the two accounts complies with merge policy | Same display name or profile picture |
| Context | Account types and organizational boundaries are compatible | Same email domain but different tenants |
| Data | A plan exists for each data group and conflict | Only total record counts look similar |
| Security | No state currently blocks merge | One account just completed recovery without post-recovery restriction evaluation |
| Consent | Agreement to the presented direction, scope, and outcome | Generic agreement to terms of service |

Factors should not be summed into an aggregate score where a high score compensates for a missing mandatory condition. Many signals suggesting two accounts look like the same person still do not replace valid authority over an unverified account.

## 5. Proving authority over both accounts

### 5.1. A session on one account does not prove the other account

A person signed in to B may know the email, username, or customer number of A. That data does not authorize that person to import A's data into B.

A secure design requires a way to verify authority over each account. Depending on policy, it may require separate re-authentication for A and B, or completing recovery of the inaccessible account before evaluating merge. An alternative administrative flow is valid only when backed by clearly defined grounds and authority; support staff capabilities must not be used to arbitrarily substitute for missing evidence.

Evidence must be bound to the exact account pair and the merge purpose. An OTP issued to change A's password does not automatically become authority to transfer all of A's data to B.

### 5.2. Account control and subject relationship are two distinct questions

A person may control two accounts yet policy still prohibits merging them. For instance, one account represents personal activity while the other represents a unit holding organization-owned resources.

Conversely, there may be strong evidence that two profiles belong to the same person, yet one account is compromised or blocked from recovery. Identity similarity does not grant permission to execute a merge immediately.

If the product allows a delegate or administrator to perform part of the operation, the scope of delegation must be stated explicitly. Tenant administration privileges may allow managing members without allowing transfer of personal data to an account outside the tenant.

### 5.3. Two verifications are not always two independent sources

Two accounts sharing the same mailbox or two addresses forwarding to the same destination can both be affected by a single incident. Sending two OTPs to those addresses does not create two independent sources of control merely because two different codes were issued.

The system must evaluate the actual assurance level and operation type. Do not represent the number of code entries as a stronger guarantee than the channels actually used. For high-risk operations, policy may require additional authentication, a waiting period, or appropriate review.

## 6. Attributes insufficient to conclude the same subject

### 6.1. Identical or normalized-identical emails

Emails can change, be recycled, or be compromised. An email verified at some earlier point does not prove the current holder of that email is the legitimate owner of every historically associated account.

Do not blindly apply rules such as stripping dots or stripping everything after `+` across all email providers and treating two accounts as one. The semantics of those parts depend on the email system; over-normalization can conflate genuinely distinct addresses.

Even when the system has appropriate normalization rules for lookup, a matching result is only an evaluation input, not authority to merge.

### 6.2. Federated identities

With federated login, an identifier generally must be interpreted within the scope of its corresponding issuer. Two identical subject values from two different issuers do not implicitly represent the same person. An email supplied by one provider should also not replace that provider's stable federated identifier.

If federation configuration changes or an organization migrates identity management, a separate verification process is required. Do not use merge as a way to automatically resolve every identity collision caused by configuration.

### 6.3. Profile and behavioral data

Name, date of birth, phone number, photo, IP address, and device history can assist in finding profiles or assessing risk. They can also be known beforehand, shared, or spoofed. A duplicate-account detection algorithm must not automatically execute a merge based on similarity.

## 7. Account type compatibility and tenant boundaries

A pair of accounts may belong to different types: personal, enterprise member, administrative, service, or shared accounts depending on the product model. It should not be assumed that every pair shares the same merge rules.

| Context pair | Issues to clarify |
|---|---|
| Personal with personal | Subject relationship, duplicate data, login methods to keep |
| Personal with organization-managed account | Organization's rights over data, login capability, and transfer limits |
| Two accounts in two tenants | Authority of each tenant and validity of moving data |
| Privileged account with standard account | Risk of privilege inheritance or altering administrative authentication paths |
| User account with service account | Different purposes, credential lifecycles, and ownership |

In many designs, certain pairs should be rejected from merging and directed to another workflow. This is an intentional security choice, not a bug to be "fixed" by copying data directly.

Two accounts in the same tenant are not necessarily compatible either. They may be attached to different organizational units or resources with separate permission boundaries. Conversely, if a product supports cross-tenant transfer, that requires a specific contract rather than being inferred from ordinary merge rights.

Rules on retention, classification, and data processing rights must come from the organization's authoritative policy. The merge tool enforces established boundaries; it does not decide on its own that any data may be transferred just because the user clicked agree.

## 8. Do not merge privileges by union

A major risk is using a naive implementation: taking all roles, memberships, resource permissions, and entitlements of A and adding them to B. When that happens, an account recovered via a weaker flow can become an account carrying stronger privileges.

Eligibility evaluation must specify what is kept, what is recomputed, and what must not be transferred:

- Administrative and delegated privileges must be reviewed under current authorization policy.
- Organization memberships must continue to obey organization permissions and joining conditions.
- Licenses, service plans, or quotas require dedicated product rules; do not add them together by default.
- API keys, app passwords, and integration secrets require an explicit handling plan.
- Expired or revoked privileges must not be resurrected via the target account.

A merge that is valid for data may still be rejected if there is no way to guarantee the resulting access permissions. If only part of the data is compatible, the system may propose a smaller scope, but it must re-present and obtain consent for that exact scope.

A valid subject and valid data do not make all login methods of the source suitable for the target. Old credentials, especially when the source was recently suspected of compromise, must be evaluated separately rather than transferred as-is.

## 9. Inventory data and resolve conflicts before allowing

Eligibility is not solely an identity security check. The system needs to know whether a consistent merge plan can actually be executed.

| Data group | Questions to answer before merge |
|---|---|
| Personal profile | Which value to keep, what confirmation to obtain when values differ? |
| Progress or activity history | By what key to merge, how to handle duplicate records? |
| User-created resources | Who is the owner after merge, what permissions do others retain? |
| Memberships and sharing | Could this expose data to another group or tenant? |
| Transactions and billing | How to preserve historical references, may the displayed subject be changed? |
| Credentials | Which types to keep, revoke, or re-enroll? |
| Audit | How to preserve the actor and original account of past events? |
| Pending data | What happens to active jobs, deletion requests, or recovery flows? |

Some data should not be rewritten as if it had always belonged to the target. For example, audit records must preserve the account that performed the past action, along with a link explaining the subsequent merge. If every historical actor is replaced with the target, investigative capability can be lost.

If there are conflicts without resolution rules, the appropriate state is needing clarification or being ineligible for the current scope. Do not approve first and leave a background job to arbitrarily choose which data survives.

## 10. Security states that can block a merge

An account may have an active login state yet still be ineligible for merging. Situations requiring explicit policy include:

- Unresolved indicators of account takeover.
- Recovery in progress or recently completed with post-recovery restrictions.
- Authentication factors or contact channels recently changed in a way that increases risk.
- Account restricted for abuse or awaiting verification.
- Another active merge request exists.
- Account is undergoing deletion, data lock, or conflicting business workflows.

Do not allow merge to become a way to evade restrictions. If the source is banned from an action, transferring data to the target should not automatically erase the trail or restore the ability to perform that action.

A cooldown period can serve as a protective layer after recovery or factor changes. Duration and applicability must come from the product's risk policy, not a one-size-fits-all number across all systems. Expiration of a cooldown also does not replace resolving existing alerts.

Signals such as a new IP or device should be evaluated in context. They may raise authentication requirements or route to review, but they must not be used as sole proof that two accounts belong to the same person.

## 11. Consent must be bound to a specific plan

Before the user confirms, the system must present meaningful impacts:

1. Which account will be kept for continued sign-in.
2. Which data groups will be transferred or merged.
3. Which data will not be transferred and unresolved conflicts.
4. Changes to login methods, sessions, and organizational affiliations.
5. Which parts cannot be undone through normal operations.

Consent must be bound to the source identity, target identity, merge direction, scope, plan version, and expiration. A screen saying "I agree to merge accounts" without stating which account survives is not clear enough to confirm impact.

If the plan changes—for example, adding enterprise data or changing the target—the old confirmation no longer applies. Do not use a token authorizing `A → B` to execute `A → C` even if the requester uses the same login session.

For data or privileges managed by an organization, individual consent may be insufficient. The system must obtain the proper authoritative approval per established policy. The approver's authority must be checked independently of the requester's permissions.

## 12. Evaluation results are not just yes or no

An evaluation result model can use the following statuses:

| Result | Meaning | Next action |
|---|---|---|
| `ELIGIBLE` | Eligible for the current plan at evaluation time | Create a time-bound plan, await confirmation or execute per workflow |
| `REQUIRES_VERIFICATION` | Missing mandatory evidence but an allowed verification path exists | Complete verification then re-evaluate |
| `REQUIRES_REVIEW` | Requires decision by an authorized person per policy | Route case and keep bindings intact |
| `TEMPORARILY_BLOCKED` | A temporary state is currently blocking merge | Resolve state or wait for valid conditions |
| `INELIGIBLE` | Account pair or scope is unsupported under policy | Do not execute merge; present alternatives if available |

`ELIGIBLE` is not a permanent right to merge. It is meaningful only for the evaluated account pair, plan, and version.

`REQUIRES_REVIEW` is also not a bypass allowing a reviewer to skip all mandatory conditions. For example, a data-handling exception might be considered if policy permits, but failing to establish who has authority over the source cannot be resolved with an "approve anyway" button.

Messages shown to someone who has not proven authority over both accounts must avoid disclosing whether an account exists, its security state, or its organizational affiliation. Detailed reasons can be stored internally and displayed in a controlled manner after access rights have been verified.

## 13. Evidence model and versioned plan

A merge plan may reference the following data:

```text
mergePlanId
sourceAccountId
targetAccountId
direction
scope
sourceSecurityVersion
targetSecurityVersion
sourceDataVersion
targetDataVersion
proofReferences
consentReference
approvalReferences
policyVersion
planDigest
createdAt
expiresAt
status
```

`proofReferences` are references to server-controlled verification results. Do not store passwords, active OTPs, or raw recovery tokens in the plan or logs. If a piece of evidence was used to create a plan for a specific purpose, re-evaluation must not inadvertently turn it into a replayable authorization for other account pairs.

Security versions help detect factor changes, session revocations, or critical privilege changes after preflight. Data versions help detect that part of the plan no longer matches the state the user reviewed.

Not every system has a single version number covering all data. Appropriate milestones or snapshots must be defined for each resource type, along with specifying which changes force re-evaluation. An arbitrary timestamp sent by the client does not replace server-side concurrency control.

## 14. Eligibility evaluation pseudocode

The following pseudocode focuses on control gates. It does not implement data migration algorithms and is not production code:

```java
EligibilityDecision evaluateMerge(MergeRequest request,
                                  AuthenticatedActor actor) {
    require(!request.sourceId().equals(request.targetId()));

    // Verify authority over both accounts before returning account details.
    PairAuthority authority = proofVerifier.requirePairAuthority(
        actor,
        request.sourceId(),
        request.targetId(),
        request.proofReferences());

    AccountPair pair = accounts.loadConsistentPair(
        request.sourceId(), request.targetId());
    MergePolicy policy = policies.resolve(pair, request.scope());

    if (!policy.allowsSubjectRelationship(pair, authority)) {
        return EligibilityDecision.ineligible("SUBJECT_RELATIONSHIP");
    }
    if (!policy.allowsAccountContexts(pair)) {
        return EligibilityDecision.ineligible("ACCOUNT_CONTEXT");
    }
    if (securityStates.blocksMerge(pair, policy)) {
        return EligibilityDecision.blocked("SECURITY_STATE");
    }

    DataCompatibility compatibility = dataPlanner.analyze(
        pair, request.scope(), policy);
    if (!compatibility.hasCompleteAllowedPlan()) {
        return EligibilityDecision.needsResolution("DATA_COMPATIBILITY");
    }
    if (!privilegePlanner.hasAllowedResult(pair, compatibility, policy)) {
        return EligibilityDecision.ineligible("PRIVILEGE_RESULT");
    }
    if (policy.requiresIndependentReview(pair, compatibility)) {
        return EligibilityDecision.requiresReview(
            plans.createReviewCandidate(pair, authority, compatibility, policy));
    }

    return EligibilityDecision.eligible(
        plans.createBoundCandidate(pair, authority, compatibility, policy));
}
```

The reason codes in the example are internal. The API should not necessarily return them verbatim to every caller. An authorization denial decision also needs an appropriate response so that differences in error messages do not become an account enumeration tool.

`loadConsistentPair` and the generated plan must be bound to the state that was read. If changes occur between analysis and saving the plan, a mechanism is needed to detect or regenerate the plan. A read-only check does not by itself prevent subsequent changes.

Creating a candidate plan does not execute the merge and does not cause the user to lose login access to the source. Execution requires confirmation, valid evidence, and re-verification of current constraints.

## 15. From eligible to execution: what to re-check?

An account pair that is eligible at 10:00 may no longer be eligible at 10:05. An account may have just been locked, raised a takeover alert, or received additional data that cannot be transferred.

```mermaid
flowchart TD
    A[Verify authority over both accounts] --> B[Evaluate subject and context]
    B --> C[Analyze data, privileges, and security state]
    C --> D{Eligible for plan?}
    D -->|Not yet| E[Block, verify further, or review]
    D -->|Yes| F[Create versioned, time-bound plan]
    F --> G[Display impacts and obtain consent]
    G --> H[Re-check authority, versions, and state]
    H --> I{Plan still valid?}
    I -->|No| J[Re-evaluate and re-confirm as needed]
    I -->|Yes| K[Execute with consistency and idempotency]
```

Before execution, verify that the plan has not expired or been cancelled, proof and consent match the scope, approvals still apply, current permissions and state satisfy policy, and no other conflicting merge is active.

Concurrent operations such as `A → B` and `A → C` must be coordinated so they do not both claim the same source. Likewise, opposing directions `A → B` and `B → A` must not run as two independent jobs. Reservations, unique constraints, or consistent-order locking may be used depending on architecture.

If data spans multiple services, a single database transaction does not automatically cover the entire process. Eligibility must assess whether the plan can be executed with appropriate error handling, retry, and recovery mechanisms. An "eligible" status does not guarantee zero infrastructure failures, but the system must know how to maintain consistency when failures occur.

An idempotency key preventing duplicate execution of a command does not replace proof of authority. Retried requests still require proper identification and authorization, and must match the stored account pair and plan digest.

## 16. Sessions, tokens, and identifiers after merge

The plan must explicitly specify which sessions and credentials remain valid. If an old session of the source automatically gains access to all new data on the target, the merge can escalate privileges for whoever holds that session.

Design choices may include revoking affected sessions, requiring re-authentication, invalidating old recovery tokens, re-checking login links, and having the user re-enroll factors as needed. Choices must be risk-based and enforced where authority is verified, not merely by clearing cookies in the current browser.

Do not automatically combine recovery codes or treat all trusted devices across both accounts as still trustworthy. A device trusted prior to the source's incident may not be appropriate for accessing target data after the merge.

The source identifier may need to be retained as a deactivated record or controlled mapping to preserve references. This mapping must not become an alternate login path that bypasses checks. Also avoid reusing an old identifier in a way that causes a new owner to receive the previous owner's data or notifications.

## 17. Analysis scenarios

### 17.1. Two personal accounts of the same person

The user can sign in to both A and B, completes the required authentication, and wants to keep B. The data consists only of two sets of learning progress with clear merge rules; there are no special privileges or blocking states.

This pair may be eligible if policy permits, the plan resolves duplicate items, and the user consents to the impacts. The system must still re-verify before execution and handle old sessions according to the plan.

### 17.2. Signed in to B but only knows A's email

The requester claims A is an old account and provides an email matching a profile. There is no valid evidence of authority over A.

Ineligible for merge. The system directs the user into an allowed verification or recovery flow for A while avoiding disclosure of A's data. The fact that learning history on B looks similar to A does not fix this gap.

### 17.3. Recently recovered account and privileged account

A was recently recovered after losing MFA. B has organization administrator privileges. The requester wants to merge B into A and keep A's active sessions.

Even with the same subject, this plan could create a weaker access path to stronger privileges. Post-recovery, administrative privilege, and session policies must be applied. The outcome may be blocked, routed for review, or allowed only for a data scope without transferring privileges; there is no default privilege union.

### 17.4. Data belonging to another organization

A is a personal account and B belongs to an enterprise tenant. The user controls both but wants to move all of B's shared resources to A.

Account control does not equal the right to transfer all resources. Organizational ownership, sharing, and approval boundaries must be respected. If the product does not support a suitable plan, this pair or scope is ineligible.

### 17.5. Source restricted due to abuse

A is restricted while B operates normally. The requester wants to merge in order to continue using features blocked on A.

The system must consider the impact of the restriction on the outcome. Do not erase history or restore blocked capabilities merely because the target identifier changes. Until the state is resolved, merge must not be used as a workaround.

## 18. Common design mistakes

| Mistake | Risk | Control direction |
|---|---|---|
| Same email triggers automatic merge | Subject confusion or takeover via email | Verify authority and subject relationship separately |
| Authenticating only the target | Holder of one account can take data from another | Valid basis for both source and target |
| Unioning all roles and memberships | Privilege escalation or tenant boundary crossing | Explicit privilege plan; grant per current policy |
| Using recovery proof for all operations | One token exceeds its original purpose | Bind proof to action type and plan |
| Keeping all old sessions after merge | Source session holder receives target data | Re-evaluate sessions and revoke by impact scope |
| Approving first, figuring out data handling later | Data loss or inconsistent state | Complete compatibility and conflict analysis beforehand |
| Unversioned plans | Consent and approval apply to wrong content | Digest, version markers, and pre-execution re-check |
| Replacing historical actor with target | Loss of investigative capability | Preserve origin and controlled merge link |
| Manual review bypassing ownership | Staff become an attack vector for takeover | Allow exceptions only with proper authority and permitted conditions |
| Retry triggers a second merge | Duplicate data transfer or conflicts | Idempotency bound to command and account coordination |

A pair of accounts is eligible to merge when there is a valid basis for both sides, data and privilege scope are defined, security state permits it, and the plan can be executed consistently. In account recovery, merge must maintain that assurance up to execution time so that regaining access does not become a way to gain unauthorized access to another account.
