# Linking Existing Accounts and Preventing Email-Based Account Takeover

A user already has an account on the learning platform and then chooses **Log in with corporate account**. The identity provider returns the same email address stored on their Keycloak account. The system must connect the user back to their learning data without creating a duplicate account, yet must not turn an externally asserted email into a key that unlocks an existing account.

This is the **account linking** problem: binding an external identity to an internal account. Linking is not just a profile update. It can add a login path into an account holding critical data, permissions, and recovery methods.

This lesson belongs to the **Identity brokering** chapter of `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`. The content applies security principles common to OIDC, SAML, and social login, independent of Java, Spring, or application frameworks.

## 1. What Is Actually Being Linked?

A Keycloak account has an internal user ID. A user may control multiple external identities, such as a corporate account and a social account. Once properly linked, those identities can lead to the same internal account per policy.

```mermaid
flowchart LR
    A[Identity at corporate IdP] --> L1[Controlled link]
    B[Identity at social provider] --> L2[Controlled link]
    L1 --> U[Internal Keycloak user ID]
    L2 --> U
    U --> D[Data and permissions per application policy]
```

Three activities must be separated:

| Activity | Purpose | Does It Prove Linking Rights by Itself? |
|---|---|---|
| Upstream authentication | Proves right to use an identity at one provider | Does not prove right to access another local account |
| Finding potentially related accounts | Identifies candidates by email, username, or admin data | Insufficient |
| Account linking | Records a persistent relationship between external identity and local user ID | Requires separate policy and evidence |

For instance, authenticating at provider X only proves what provider X has authority to assert. If provider X lets users fill in arbitrary emails, logging in at X does not prove they own that mailbox, let alone control the Keycloak account using the same email.

## 2. Why Matching Emails Are Not Enough

Email is useful for contact and lookup, yet it can change, be recycled, or carry different semantics across providers. In OIDC, stable identification relies on issuer and subject; claims like email must not serve as a unique identifier replacing that pair. [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

The following two identities remain two distinct external identities:

```text
issuer = https://login.company.example
subject = employee-8241
email = linh@example.com

issuer = https://social.example
subject = social-user-3928
email = linh@example.com
```

They may belong to the same person, but the system lacks evidence to conclude that from email alone.

### 2.1. Self-Asserted Email

An upstream may return an email from a profile without verifying ownership. If the broker automatically looks up a local account by email and links immediately, whoever controls the external identity can be placed into someone else's account.

### 2.2. Verified Email but Wrong Trust Scope

`email_verified=true` is an assertion by the issuer. It is not a universal certificate that any account carrying that email belongs to the same subject.

You must know whether the issuer is trusted to verify email per your product's policy, how verification works, and whether the provider allows another organization to manage that attribute. A valid signature proves the assertion's origin; it does not prove every content field suffices for a linking decision.

### 2.3. Recycled or Reassigned Email

An employee leaves the organization; their old address is later assigned to a new hire. The newcomer genuinely controls the mailbox today, yet is not the owner of the application account holding the former employee's history.

If matching relies solely on email, a mailbox administrative event becomes an unintended account transfer. HR identifiers or federated subjects must have clear lifecycle policies.

### 2.4. Account Pre-Created Using Someone Else's Email

A local account may have been created earlier using an unverified email. Later, the real mailbox owner logs in via an IdP returning a verified email. If the system merges blindly while preserving credentials or sessions of the original creator, both the real mailbox owner and another person may retain access to the same account.

Do not solve this merely by setting `emailVerified=true`. You need a proper account-resolution workflow checking credentials, links, and active sessions.

## 3. Principle: Prove Control Over Both Sides

A linking policy can be expressed as:

```text
valid external identity authentication result
AND external identity is permitted in this scope
AND user proves control over existing account
AND explicit linking intent exists
AND no conflict with existing links or policies
```

Having just logged in at the new IdP cannot serve as independent proof for a local account to which that IdP is not yet linked. Using the very assertion under verification to confirm the target account creates circular reasoning.

NIST describes linking as binding multiple federated identifiers to the same account at the relying party. Guidance requires an authenticated session for the existing account during linking and recommends authenticating with a previously linked identifier. [NIST SP 800-63C: Account Linking](https://pages.nist.gov/800-63-4/sp800-63c/Federation/#account-linking).

In a Keycloak deployment, evidence may include:

- Re-authenticating with an existing credential on the local account at the required assurance level.
- Re-authenticating through an already-linked IdP accepted for this operation.
- Verification via a registered channel, if policy permits and risk level is appropriate.
- A governed administrative linking workflow using authoritative identity data.

Every choice must bind to the exact account, external identity, and active transaction. A stale SSO session on a shared browser may be insufficient for adding a new login path.

## 4. Two Linking Journeys That Need Separate Design

### 4.1. Linking Triggered During First Broker Login

The user is not logged in locally, picks an external IdP, and the broker receives an unlinked identity. After finding an account with a matching attribute, the system must resolve the collision instead of inferring ownership.

```mermaid
flowchart TD
    A[Valid upstream result] --> B{Stable link exists?}
    B -- Yes --> C[Use linked account per policy]
    B -- No --> D{Candidate account exists?}
    D -- No --> E[Create account if permitted]
    D -- Yes --> F[Explain linking requirement]
    F --> G[Prove control over existing account]
    G --> H{Valid proof and no conflict?}
    H -- Yes --> I[Record link and notify]
    H -- No --> J[Do not link; offer appropriate handling path]
```

This diagram is a decision model, not a flow configuration export ready for direct import. Account creation and linking require separate policies; do not assume disabling self-registration disables all account creation via brokers.

### 4.2. Linking Explicitly Requested by a Logged-In User

The second journey starts from an account management page or Account Console:

1. The user has an active session for an identified local account.
2. They choose to add a provider.
3. The system requires re-authentication if policy demands fresher or stronger evidence.
4. The user authenticates at the new provider.
5. The system verifies the result belongs to the pending link transaction.
6. Confirms and writes the link if no conflict exists.
7. Notifies of the change via an appropriate channel.

The difference is that the target account is already established from a trusted session, not an arbitrary `userId` sent by the browser. Even so, you must still protect against CSRF, wrong upstream accounts, hijacked local sessions, and replayed callbacks.

Prefer Keycloak-supported features like Account Console or official linking mechanisms. Never build a privileged business endpoint letting the browser specify arbitrary local accounts and external IDs to link.

## 5. First Broker Login in Keycloak

Keycloak uses the first broker login flow to handle unlinked external identities. Common components include profile review, creating a user if unique, confirming linking, and verifying ownership of the existing account. [Keycloak First Login Flow](https://www.keycloak.org/docs/latest/server_admin/#_first_login_flow).

Understand each step's security meaning:

| Common Component | Role | Must Not Be Confused With |
|---|---|---|
| Review Profile | Lets user view or complete profile per config | Proving ownership of a local account |
| Create User If Unique | Handles user creation when no relevant collision exists | A rule allowing merging any matching email |
| Confirm Link Existing Account | Captures linking intent | Authentication proof for the existing account |
| Verify Existing Account By Email | Confirms via email channel per flow | Strong MFA or immutable identity proof |
| Verify Existing Account By Re-authentication | Re-authenticates the target account | Merely logging in again at the untrusted new IdP |

A **Confirm Link** button does not replace verification. Anyone controlling an arbitrary upstream session can click that button.

### 5.1. Check Alternative Branches

A flow with multiple `ALTERNATIVE` executions can allow one branch to complete in place of another. If policy requires an existing credential and MFA, verify no email branch or automatic branch slips past without meeting those conditions.

Do not inspect only the flow name. Check:

- Which first login flow the provider actually binds to.
- Whether the copied flow was properly edited and saved.
- Requirements of every subflow and execution.
- Whether accounts have passwords, OTP, passkeys, or only other IdP links.
- Active branches when SMTP is configured, unconfigured, or email delivery fails.

Before making changes, clone appropriately and test representative account types. Flow config must be verified against the running Keycloak version; do not apply screenshots from another version without verification.

### 5.2. Accounts Without a Local Password

If an account logs in solely via an already-linked IdP, forcing a local password can strand the user. The solution is not dropping target account verification. You need a verification path using the already-linked identity or an accepted recovery process.

Avoid circular configurations: requiring a nonexistent local credential to link a new IdP while requiring the new IdP to create that credential.

## 6. Trust Email and Auto-Link Are Two Different Decisions

### 6.1. Trust Email Is Not Permission to Merge Accounts

Trust Email configuration affects how Keycloak handles email verification status from a provider alongside specific signals and sync modes. It must not be interpreted as permission to skip verification when linking existing accounts.

Before enabling it, determine:

- Who can edit email upstream?
- Does upstream verify emails and transmit verification status reliably?
- If the verification claim is absent or negative, how does the system respond?
- Does the IdP host multiple tenants or organizations managing data?
- Can verified emails be recycled?
- Does sync mode overwrite local email or status on future logins?

Saying "the token is signed" is not enough. A provider can validly sign data that users self-entered.

### 6.2. Risks of Automatically Set Existing User

Keycloak includes **Automatically Set Existing User** to select an existing account without a separate verification step inside that component itself. Documentation warns auto-link is dangerous in environments allowing arbitrary username/email registration. [Keycloak Auto-Link Warning](https://www.keycloak.org/docs/latest/server_admin/#_first_login_flow).

Do not strip out verification steps simply so users do not see an "account already exists" message. That message may be blocking an improper link.

Auto-link should only be considered under a proven closed trust model, such as:

- Both local accounts and external identities are issued by authoritative governance sources.
- Matching keys are stable, unique, non-editable by users, and never recycled contrary to policy.
- Issuer scope, tenants, and user groups are controlled.
- Processes for conflicts, changes, and revocation are defined.
- Privileged accounts are protected with extra requirements if needed.

Even in that model, knowing two emails share a domain is insufficient proof. If the organization later enables self-registration or adds a public provider, auto-link assumptions must be re-evaluated.

## 7. Email Verification: Conditions and Limits

Verifying via a registered mailbox can be an option for some systems, yet the assurance level must be explicitly accepted. Email should not be treated as a strong authentication factor for all operations. [OWASP: Email Validation and Verification](https://cheatsheetseries.owasp.org/cheatsheets/Email_Validation_and_Verification_Cheat_Sheet.html).

An email-based link confirmation process must verify:

1. The delivery address belongs to the target account per policy, not an address arbitrarily changed in the profile by the requester.
2. The confirmation link binds to the exact account, provider, and pending external identity.
3. Expiration and single-use / replay protections are enforced.
4. Message content informs the user this **adds a login path**, not merely verifies an address.
5. Recipients can reject or report unwanted activity.
6. Email delivery failures never cause links to auto-accept.

Never send a vague "verify your email to continue" notice if the actual action attaches an external identity to an account holding sensitive data. Users need to understand the operation's impact.

For privileged accounts, risky sessions, or recyclable addresses, require stronger evidence per policy. If both account recovery and link confirmation rely solely on the same compromised mailbox, two screens do not form two independent factors.

## 8. Preventing Mis-Linking Caused by Data Transformations

### 8.1. Do Not Invent Overly Broad Email Normalization Rules

Some systems strip dots, drop `+` subaddressing, or lowercase entire emails and treat them as one person. Such rules may hold for one provider yet fail for another.

Normalization policies must be defined and applied consistently without turning normalized results into proof of ownership. When normalization yields multiple candidates, handle the collision instead of picking the first record.

### 8.2. Do Not Use Mutable Attributes as Persistent Link Keys

With OIDC, preserve the relationship to the configured source's issuer/subject. With SAML, agree on a NameID or stable identifier under the trust relationship. Display username, email, or full name can assist UX, yet must not silently alter the linked identifier.

When users change email upstream, the system should keep recognizing them via the stable link per policy and handle profile updates afterward. Never look up a different account by the new email and move the link there.

### 8.3. External Identity Already Belongs to Another Account

This is a genuine collision, not a UI error to ignore. Prevent overwriting or moving the external identity to a new account simply because the operator happens to be signed into a different local account.

If the product supports migrating or merging accounts, that must be a dedicated workflow with explicit evidence and consequences. Merging also affects learning history, billing, tenants, permissions, and audit logs; adding a broker link does not safely execute that entire migration.

## 9. Active Sessions, Assurance Levels, and Post-Link Permissions

Adding a provider can create a path into the same account with a different authentication level. For example, a local account uses a passkey while the new provider only requires a password. If privileged features treat all sessions on that account identically, the new path lowers effective protection.

Decide:

- Which providers are allowed to link to privileged accounts?
- Is re-authentication and MFA required when adding or removing links?
- Can sessions logged in via each provider access the exact same feature set?
- Is upstream assurance verified and mapped per contract?
- Are features restricted until additional steps complete in Keycloak?

OWASP recommends re-authentication before sensitive changes to mitigate hijacked sessions or brief physical access to a browser. [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#require-re-authentication-for-sensitive-features).

After unlinking, do not assume already-issued access tokens or application sessions expire immediately. Unlinking, session revocation, and token lifetimes must be coordinated if the goal is stopping a suspected access path.

Also avoid unlinking the last login method and locking the user out of all access. Before unlinking, verify what valid credentials, IdPs, or recovery paths remain per policy.

## 10. Example: Preserving a Learning Account When Adding a Corporate IdP

Suppose Linh has local account `u-1042`, owning course data and using MFA. The account has email `linh@example.com`. When Linh logs in via the corporate IdP for the first time, the broker receives subject `employee-8241` with the same email.

An unsafe decision:

```text
upstream email matches local email
→ select u-1042
→ record link
→ log in as u-1042
```

A more suitable decision:

1. Verify the upstream result belongs to an accepted issuer and tenant.
2. Locate `u-1042` as a candidate without granting a session for that account yet.
3. Explain the linking step and require proof of control over `u-1042` per MFA policy.
4. Bind the verification result to subject `employee-8241` and the pending transaction.
5. Check that the subject is not already attached to another account contrary to policy.
6. Record the link, preserving the internal user ID and business data.
7. Notify the account owner and log an audit event.
8. Check access permissions per login source and required assurance level.

If the operator cannot prove control over `u-1042`, do not link solely because they claim the same email. Direct them to log in via the old method or go through an appropriate recovery process.

If `u-1042` turns out to have been created with an unverified email and credentials set by someone else, treat it as an ownership conflict. Do not silently retain all credentials and sessions and declare linking solved the issue.

## 11. Test Suite for Preventing Account Takeover

Use accounts and mailboxes controlled by the testing team. Never attempt to identify or link real people's accounts.

| Scenario | Expected Outcome |
|---|---|
| Upstream asserts matching but unverified email | Does not automatically unlock local account |
| Upstream is validly signed but outside trust scope | Cannot be used to link target account |
| `email_verified=true` from non-authoritative provider | Does not replace proof of local control |
| User clicks confirm without completing verification | Link is not recorded |
| Local verification passes with required credential and MFA | Links exact user ID and subject |
| Account has only old IdP, no local password | Valid verification path or clear guidance exists without dropping checks |
| Upstream email changes after linking | Does not shift to another local account via new email |
| Recycled email | Does not transfer former person's history and permissions |
| Confirmation link expired or reused | Does not create link outside valid transaction |
| User switches upstream account mid-flow | Result is not mistakenly bound to previously cached identity |
| Two tabs or two concurrent requests | Does not create duplicate links or unauthorized overwrites |
| External subject already belongs to another local account | Conflict handled, not silently migrated |
| SMTP fails in email confirmation branch | Does not fall back to skipping verification |
| New public provider added to realm | Closed auto-link policy does not accidentally apply to new provider |
| Suspected link removed | Both new login paths and remaining sessions/tokens inspected |
| User has same email in another tenant | No cross-tenant linking outside policy |

Test cases must verify both login outcomes and post-operation data: user ID, external identity, credentials, roles/groups, tenant memberships, and sessions. A "linking succeeded" notice is insufficient to prove account boundaries held.

## 12. Auditing, Alerting, and Handling Improper Links

Every link addition, removal, or replacement should leave an audit trail covering internal user, provider, operation type, timestamp, initiation channel, and outcome. Do not write tokens, full assertions, or confirmation links into routine logs.

Send alerts to an accepted channel of the account owner when login methods change. Notifications do not replace pre-action verification, yet help detect unintended activity early. Users need a way to report issues and review login methods attached to their account.

When an improper link is discovered, response steps may need to:

1. Preserve audit trails to identify affected account, provider, and timeframe.
2. Block suspicious link paths using appropriate administrative permissions.
3. Evaluate and revoke impacted sessions, tokens, or credentials per design.
4. Verify the legitimate account owner through an independent trusted source.
5. Audit email, recovery methods, permissions, and tenant memberships that changed.
6. Fix the underlying flow or policy cause, then re-test affected branches.

Do not just delete a broker link and consider the incident closed. An already-issued session or a newly added credential created during the compromise window can continue enabling access.

The exercise is to build a decision table for three groups: individual users, pre-provisioned employees, and administrators. For each group, specify allowed providers, linking proof, email policy, re-authentication requirements, and collision handling. The design passes when a matching email only triggers verification, never becoming automatic access to someone else's account.
