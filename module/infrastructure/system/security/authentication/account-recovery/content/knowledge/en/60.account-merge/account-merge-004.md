# Factor conflict resolution — Handling authentication factor conflicts during account merge

## 1. Merging data does not mean merging login rights

A person may have two accounts due to registering with different methods, changing emails, or creating a new account after losing authentication means. When that person requests an account merge, the system must decide which data is transferred and which means are permitted to sign in to the merged account.

These two decisions are distinct. Transferring learning history from account B to account A does not automatically allow every passkey, TOTP code, phone number, or recovery code of B to become a means of accessing A.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, factor conflict resolution is the process of evaluating factors and recovery paths of both accounts, then determining which factors are kept, must be re-enrolled, are removed, or need to be quarantined for verification. The goal is to restore and merge legitimate access without introducing a weak or compromised access path into the destination account.

An important invariant is:

> Every factor that can access the post-merge account must have its own authorizing basis; merging the source account is not a sufficient basis to inherit all of its login means.

If merge authority cannot be proven or conflicts cannot be safely resolved, the system must halt or escalate appropriately. Do not use account merge as a shortcut to bypass verification when the requester has lost all authentication means.

## 2. Identifying objects before resolving conflicts

The following concepts must be distinguished:

| Concept | Meaning during merge |
|---|---|
| Source account | The account that will transfer part of its data or related status to another account per plan |
| Destination account | The canonical identity used after merging under the system's model |
| Authentication factor | A means used to prove a subject during login, such as a passkey or TOTP |
| Recovery path | A mechanism to regain access, such as recovery codes or an accepted contact channel |
| Memberships and permissions | Rights over a tenant, group, or resource; do not automatically travel with authentication factors |
| Existing sessions and tokens | Previously granted access capability, requiring its own policy when changing identity |

An email can act as a login identifier, notification address, or recovery channel. These roles must not be treated as one. Merely transferring an email value in a personal profile does not mean it has been verified and permitted to become a recovery path for the destination account.

Similarly, two accounts having the same display name or phone number does not prove they belong to the same person. Data may be mistyped, recycled, shared, or modified by an attacker.

Before planning, determine which system is authoritative for managing credentials. If an account signs in through an external identity provider, the local application does not inherently have authority to modify or transfer MFA factors residing at that provider.

## 3. Common conflict types

### 3.1. Conflicts due to same category but different trust levels

Account A has a passkey just used for re-authentication, while account B has a phone number from many years ago. If both are imported into A's login methods, the post-merge account could be accessed via a path the current subject no longer controls.

You cannot simply pick the strongest method and conclude the account is safe. An attacker can use the weakest remaining allowed recovery path to bypass that strong method.

### 3.2. Conflicts due to state

A factor on the source account may have been disabled due to a lost device, revoked due to suspected compromise, or pending verification. If the merge process simply copies the record and sets the default status to active, the dangerous factor will be reactivated.

Revoked, lost, or suspected-compromised states must be preserved in history and handled per policy. Do not use merging to erase the reason a factor was previously disabled.

### 3.3. Conflicts due to identifiers and mappings

A credential may be bound to a specific account identifier or authentication domain. Changing the owner of a database record does not by itself prove all protocol and application checks remain valid.

Conflicts can arise in credential indexes, user mappings, tenants, or federated identity sources. If the same credential maps ambiguously to multiple accounts, the system must not arbitrarily pick the first account found.

### 3.4. Conflicts over permissions and policy

The destination account may be a privileged account or subject to stricter authentication policy than the source account. A factor accepted on B does not necessarily meet requirements when accessing A.

Merging also does not implicitly permit combining all roles or tenant memberships. Decisions for authentication factors and authorization grants must be checked separately under their respective authorities.

## 4. Inventorying factors while protecting secrets

Before making decisions, the system needs a versioned snapshot of relevant credentials and recovery paths. Each item should carry enough information to identify its origin and impact:

- Stable factor identifier and currently owning account.
- Factor type, managing system, and applicable domain.
- Current status along with disable or quarantine reason if any.
- Enrollment timestamp, confirmed last use, and related verification results.
- Technical or policy constraints affecting retention or re-enrollment.
- Record version to detect concurrent changes.

The inventory does not need to contain TOTP seeds, plaintext recovery codes, passwords, OTPs, or private keys. Support staff also do not need to ask users to send those values via chat to "check for duplicates."

Two passkeys both named "Phone" do not prove they are the same credential. Two SMS methods sharing the same trailing digits are also insufficient to establish they use the same channel. Duplicate detection must rely on identifiers or appropriate matching mechanisms in the authoritative system.

If a secret is genuinely discovered to be shared between records that ought to be independent, handle it as a security issue in context rather than merely deleting a duplicate row. The merge workflow should not create extra copies of secrets to check for this situation.

## 5. Proving control of both accounts

The requester must satisfy policy for both the source account and the destination account. A login session into A does not automatically permit merging B, even when both accounts share the same display email.

For still-usable authentication means, the system may require re-authentication close to the merge time and bind that result to the exact case, exact account, merge purpose, and expiration. If an account has lost necessary factors, an appropriate recovery workflow must be applied before using it as a merge basis.

Two authentication results are not necessarily two independent proofs. For example, both A and B might recover via the same compromised email. Verification must inspect actual trust paths, not just count how many times the user entered a correct code.

One successfully presented factor can prove control of that factor at check time. It does not by itself prove all other credentials on the same account are controlled by the same person.

For privileged accounts, federated identities, or multi-tenant setups, corresponding approvals and authorities are required. Support staff assigned to one tenant should not use merging to move a global identity's credentials into an account within the scope they manage.

## 6. Classifying decisions for each factor

Each factor requires an explicit outcome in the merge plan:

| Decision | When it may be appropriate | What must be guaranteed |
|---|---|---|
| Keep already-valid factor on destination | Factor belongs to exact destination identity, is still permitted, and has appropriate proof of control | Do not auto-expand roles or bypass risk limits |
| Re-enroll into destination | Mapping transfer is unsupported or lacks safe basis | Use a protected enrollment step bound to exact destination identity |
| Transfer via specialized mechanism | Product and protocol have an explicit supported flow | Verify compatibility, origin, authority, and state; avoid ambiguous mapping |
| Disable or remove from login capability | Factor is lost, revoked, no longer trusted, or unneeded | Preserve history and handle related access paths |
| Quarantine for evaluation | Anomalies exist without sufficient conclusion | Quarantined factor must not automatically become an active factor |
| Defer merge | Insufficient evidence or unable to establish a safe access state | Retain case and allow continuation only via an appropriate workflow |

Status names may differ across systems. What matters is that the decision takes effect in the authentication service, not merely as a label in an admin UI.

A factor sitting on a "needs review" list that can still sign in is not actually quarantined. Conversely, hiding a factor from the UI without changing authentication mappings or authoritative state does not remove its usability.

## 7. Handling passkeys and public-key credentials

A passkey is not a password that can be read and copied to the destination account. The authentication system typically holds the public key and credential metadata; the corresponding secret is managed by the authenticator.

When evaluating a source account's credential, check constraints of the authentication domain, credential ID, and user mapping. For credentials discoverable on a device without entering a username, the returned user information must also be handled consistently with the post-merge identity.

Do not merely update the `accountId` column and skip those checks. Some products may support mapping transfer within a specific design scope; others should require enrolling a new credential into the destination identity. Do not assume all libraries or providers share the same capabilities.

A re-enrollment workflow may consist of:

1. Verifying the merge case and required proof of control.
2. Granting a capability restricted solely to the factor enrollment step on the destination account.
3. Executing enrollment with the destination identifier and normal protocol checks.
4. Confirming the new factor is bound to the exact account and permitted by policy.
5. Disabling the source mapping per transition plan, ensuring no unintended legacy access path remains.

Do not assess the number of independent devices merely by counting passkey records. One credential may be synced across devices by platform mechanisms; conversely, multiple credentials may reside on the same device. Decisions about backup means must rely on genuinely observed information.

## 8. Handling TOTP, SMS, and contact-channel factors

### 8.1. TOTP

Transferring a TOTP seed from source to destination may allow both old and new copies to generate codes, depending on design. A valid TOTP code does not by itself indicate whether it was generated intending for the merge case or for which account; context must be bound on the server.

If policy chooses re-enrollment, generate a new secret for the destination account through a protected enrollment step, confirm the user has set it up, and then invalidate the old secret per plan. Do not send the old seed to support staff or re-display it merely for merge convenience.

Avoid removing the last valid login path before completing replacement setup, unless risk forces immediate blocking under an incident response workflow. Transition ordering must be designed both to restrict improper access and to avoid creating an unnecessary recovery loop.

### 8.2. SMS or email

A phone number verified on the source account is not implicitly a channel currently controlled by the account owner. Change history, duration of use, and indicators of lost control must be evaluated per policy.

If channel re-verification is needed, receiving the correct code only confirms control of the channel at that moment within the tested context. It does not by itself prove the recipient was originally the subject of both accounts.

Do not promote an address used solely for notifications into an authentication method or recovery channel merely because it was transferred to the destination profile. Each channel role requires its own authorization decision.

## 9. Recovery codes and pending requests

Recovery codes are typically single-use capabilities tied to an account and an issuance batch. Keeping both old code sets after merge increases the number of secrets that can still open a path into the destination identity.

A policy may choose to invalidate affected code sets and issue a new set after the user has appropriately authenticated to the destination account. Timing and scope of invalidation must be in the plan to avoid locking out backup access before replacement means are issued.

Do not merge two code lists, reset used flags, or treat consumed codes as fresh merely because the account identifier changed. Nor should plaintext codes be recovered from protected storage just to migrate them.

Password reset tokens, MFA enrollment links, recovery grants, and pending approvals on the source account must be reviewed separately. If these capabilities remain valid and are automatically mapped to the destination account, an old request could become a new post-merge access path.

They can be invalidated or required to be re-issued under the newly authorized profile. If a type of capability is retained, policy must prove that scope, subject, version, and purpose remain valid. Do not treat an unexpired token as sufficient proof to transfer it to a new identity.

## 10. Handling matrix for a specific case

Suppose A is the destination account and B is the source account. The requester has completed the necessary verification steps for merging, yet decisions still must be made for each factor.

| Item | Observed state | Illustrative decision | Completion condition |
|---|---|---|---|
| A's passkey | Still valid, recently used in accepted re-auth | Keep | Still belongs to exact identity and satisfies post-merge policy |
| A's TOTP | Reported device lost | Keep disabled | Must not be reactivated by data import |
| B's passkey | Valid usage evidence exists, but product does not support mapping transfer | Enroll new credential into A | Complete destination enrollment step then terminate old mapping usability per plan |
| B's phone number | Old, insufficient proof of current control | Do not auto-inherit | Add back only after appropriate verification and authorization flow |
| B's recovery codes | Partially unconsumed set exists | Invalidate per plan | Cannot be used via B's ID or mapped to A |
| B's pending MFA enrollment grant | Issued prior to merge case | Cancel and reissue if still needed | New grant bound to exact A and current case |

The matrix is a versioned decision, not static data usable forever. If a new factor is enrolled after the table is built, the plan must be re-evaluated before completion.

Keeping A's passkey does not mean automatically keeping B's password, recovery channel, or roles. Those items must be handled in their respective sections of the merge plan.

## 11. Safe transition under concurrent changes

Between inventory and merge, a user or attacker may add a factor, change a contact channel, or create a new recovery request. If the system uses an old snapshot and then copies all current records, an unreviewed factor could slip into the destination account.

A workflow can be organized as follows:

```mermaid
flowchart TD
    A[Verify authority over both accounts] --> B[Snapshot factor inventory and versions]
    B --> C[Make decision for each factor and recovery path]
    C --> D[Approve plan when policy requires]
    D --> E[Provision destination means via restricted step]
    E --> F[Re-check current versions and conditions]
    F --> G{Unplanned changes detected?}
    G -->|Yes| H[Halt transition and re-evaluate]
    G -->|No| I[Commit mappings and states per plan]
    I --> J[Disable old paths and handle related sessions]
    J --> K[Reconcile outcomes and send notifications]
```

Preparation steps may occur before the final switchover point, but temporary authority must permit only the necessary function, such as enrolling a factor on A. A new factor awaiting merge completion must not automatically open a full-privilege session before authorization conditions are met.

At the commit point, version or state controls are needed so that only the exact approved plan is applied. If factor changes must be restricted during the transition window, the restriction scope and duration must be clear. Do not hold a database transaction open while waiting for the user to interact with a device.

Each execution should have an identifier to handle duplicate requests. A retry after timeout must not create extra factors or reactivate previously disabled records.

If external providers must be called, a local transaction does not guarantee changes everywhere are atomic. The system must reconcile results and transitioning states. When only partially completed, authentication state must reflect the permissions actually granted, rather than treating successful data merge as proof that credentials transferred properly too.

If unable to complete, do not blindly restore factors reported lost or suspected compromised. Recovery actions must be based on the actions that occurred and current risk assessment.

## 12. Avoiding mapping old accounts into new login rights

After merging, the system may retain a mapping from identifier B to A for data lookup or UI redirection. Data-serving mappings should not be used unconditionally in the authentication path.

Dangerous example:

```text
Legacy credential of B authenticates successfully
Look up canonical account of B, obtain A
Issue session for A
```

This sequence brings every still-usable credential of B into A, including factors the plan removed. It can also extend the impact of an old session or unexpired recovery token.

The authentication path must check an explicit authorization relationship between credential, destination identity, and transition plan. If the system supports credential migration, only credentials decided to be kept or migrated under that mechanism may create a destination session.

For a removed source credential, the fact that the user can still prove possession of it does not override the removal decision. The server must return a result based on authoritative state rather than inferring that "correct secret means login allowed."

Federated identities require similar checks. Do not automatically bind an external provider account to A merely because the email claim matches A's email. Correct provider relationship, subject identifier, and authorized linking workflow are required.

## 13. Sessions, tokens, and privileges post-merge

Credentials and sessions are two layers that must be handled separately. Disabling B's factors does not automatically prove every previously issued session for B has lost validity.

In particular, do not change the subject of an active B session to A merely by looking up a mapping table. That session may have been issued prior to merge verification, based on a weaker factor, or controlled by another person.

Policy should specify:

- Which source sessions must terminate and how to block corresponding refresh tokens.
- Which destination sessions require re-authentication after sensitive changes.
- At which step merge-only sessions or grants are terminated.
- To what extent issued tokens are checked for revocation in real infrastructure.
- When the subject is issued a new session with appropriate identity, privileges, and authentication level.

If the system uses tokens where target services check only signature and expiration, updating a flag in a central database may not stop all tokens immediately. The design needs a mechanism suited to the architecture to achieve the committed revocation scope, or clearly reflect remaining limits.

The authentication level of a new session should not be constructed by combining attributes from two old sessions. Base it on authentication steps actually completed, freshness, destination account policy, and permitted purpose.

Business privileges of the source account also require separate checks. Keeping an authentication factor does not mean keeping all administrative roles or access permissions of the source account across all tenants.

## 14. End-to-end example: one valid passkey and one lost device

Lan has account A using a passkey on a currently controlled device. Lan previously created account B on an old device and wants to transfer usage history to A. B has a passkey, an old phone number, and a previously issued set of recovery codes.

Lan completes re-authentication with A and proof-of-authority steps for B per policy. However, the handler does not assume all of B's factors are safe. The case records that the old phone number lacks sufficient proof of current control and the device holding some old means was reported lost.

The plan selects A as the destination identity, keeps A's valid passkey, does not transfer the old phone number into a recovery channel, and invalidates B's recovery codes at the defined transition step. Factors reported lost remain disabled.

If Lan wants to retain passkey capability from a still-controlled device, the system executes a new credential enrollment step into A per product policy. The case does not ask Lan to export private keys and does not merely rename the owner of the source credential record.

Before completion, the service re-checks the inventory version. If a new factor was just added to B that the plan has not evaluated, the system halts final transition and handles that change. Do not auto-import the new factor into A to "ensure no data loss."

After transition, source sessions in termination scope are handled; Lan is issued an appropriate session after necessary authentication steps. Old recovery links of B cannot traverse an identity mapping to unlock access to A.

Notifications of the change are sent through channels matching policy and risk level. A channel just added in the case should not be the sole place confirming the validity of adding that very channel.

## 15. Audit trail to preserve and mistakes to avoid

Each decision for a factor should include case ID, source and destination accounts, factor ID, before and after states, reason, proof reference, plan version, and execution outcome. If an approver or external service participated, corresponding decisions and outcomes must be linkable.

Logs do not contain authentication secrets. Preserving provenance helps explain why a factor was kept, removed, or required re-enrollment without support staff seeing seeds or one-time codes.

Common mistakes include:

| Mistake | Consequence |
|---|---|
| Merging full factor lists of both accounts | Increases avenues to compromise the destination account |
| Verifying one factor then trusting all factors on the same account | Misses planted factors or factors with lost control |
| Reactivating source factors under default status | Resurrects lost or revoked authentication means |
| Copying seeds, backup codes, or resetting used flags | Creates secret copies and breaks single-use guarantees |
| Updating only credential owner while ignoring protocol bindings | Incorrect, ambiguous, or incompatible login mapping |
| Redirecting all old-account logins to destination account | Accidentally grants excluded credentials, sessions, or grants access to new identity |
| Deleting the last means before completing safe replacement | Continues locking out the legitimate user |
| Ignoring factor changes while merge is pending | Allows unevaluated factors to slip into the plan |

Authentication factor conflict resolution requires a decision per means and per recovery path. A merge outcome is safe only when active means, identity mappings, and issued sessions all conform to the same authorized plan, rather than profile data merely appearing successfully merged.
