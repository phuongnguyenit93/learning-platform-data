# First Broker Login Flow and Initial User Creation

A user logs in successfully at an external identity provider and returns to Keycloak. Keycloak must still determine which account in the realm that identity belongs to: is there an existing link, should a new account be created, or does it collide with an existing account?

The **First Broker Login Flow** handles this critical decision when an external identity does not yet have a matching link. Proper configuration enables smooth onboarding of new users; misconfiguration can create duplicate accounts, grant unintended permissions, or mistakenly link into someone else's account.

This lesson belongs to the Identity Brokering chapter of the centralized identity management platform Keycloak. The content focuses on the first-time user lifecycle, linking evidence, and how to test policies; it applies generally to OIDC/SAML IdPs, independent of the application's programming language.

## 1. "First" Is First for Which Link?

Do not interpret the flow name as "runs strictly once in a user's lifetime." The key factor is whether Keycloak recognizes an existing link between the provider identity and a user in the realm.

| Scenario | What Must Be Handled |
|---|---|
| External identity is already linked to a realm account | Usually proceeds with the linked account; does not create a new user |
| External identity is unlinked and matches no account | Evaluates whether creating a new user is permitted |
| External identity is unlinked but matches username/email per policy | Handles the existing account and evidence required to link |
| Existing user logs in via a new IdP | May still need to go through first broker login for the new link |
| Old link removed or provider-side identifier changed | May re-enter the unlinked identity handling path |

A Keycloak account that has existed for years can still encounter this flow when using an unlinked external identity for the first time. Conversely, a user opening a new application does not re-trigger first broker login if Keycloak already knows the link to use.

First broker login also differs from public self-registration on the login page. Turning off the button or self-registration setting is insufficient to conclude user creation via IdPs is prohibited. Onboarding policies via the broker must be checked separately.

## 2. Three Outcomes That Must Be Distinguished

A single execution can lead to three outcome groups:

1. **Create a new user:** creates an account in the realm and links it to the external identity.
2. **Link to an existing account:** retains the old account and adds the link after appropriate verification.
3. **Reject or incomplete:** conditions are not met, the user cancels, the session expires, or another step must be completed.

Do not conflate "authenticated at the IdP," "created the user," and "entered the application" into a single event. Keycloak may still enforce required actions, additional policies, and authorization conditions before the application receives a final result.

```mermaid
flowchart TD
    A[External IdP authenticates and returns result] --> B[Keycloak validates protocol result]
    B --> C{Matching link already exists?}
    C -->|Yes| D[Select linked account]
    C -->|No| E[First Broker Login Flow]
    E --> F[Validate and complete profile per policy]
    F --> G{Suitable matching account exists?}
    G -->|No| H{Allow new creation?}
    H -->|Yes| I[Create account and establish link]
    H -->|No| J[Reject or direct to allowed workflow]
    G -->|Yes| K[Prove control over target account]
    K -->|Pass| L[Link to existing account]
    K -->|Fail| J
    D --> M[Complete remaining flow steps]
    I --> M
    L --> M
    M --> N[Issue result to application if eligible]
```

This is a conceptual diagram, not a default execution structure to import into Keycloak. The actual flow tree may contain different subflows, conditions, and requirements depending on realm version or configuration.

## 3. Understanding the Role of Steps in the Default Flow

Common step names include Review Profile, Create User If Unique, Confirm Link Existing Account, and options for verifying an existing account via email or re-authentication. Exact display names and detailed structure must be verified directly on the deployed version.

Official documentation describes these steps and warns against auto-linking in [First login flow](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/first-login-flow.adoc).

### 3.1. Review Profile: Does the Profile Meet Requirements?

The profile review step handles information supplied by the IdP alongside missing or invalid fields. Depending on configuration, the page may always appear, appear only when information is missing, or not appear on standard paths.

Three separate questions must be answered:

- Which fields are mandatory per User Profile and the active context?
- Which fields may users edit themselves?
- Which data may only be accepted from sources trusted by the organization?

For example, users may enter a missing display name themselves. However, employee IDs, tenants, or conditions granting privileged roles should not become self-editable fields just to let a form complete.

Keycloak User Profile provides attribute rules, view/edit permissions, and validation including the brokering review profile context. See [Server Administration Guide: User Profile](https://www.keycloak.org/docs/latest/server_admin/index.html#_user-profile).

Hiding a field in a theme does not replace server-side edit permission checks. An HTTP client can still submit extra data not shown in the UI.

### 3.2. Create User If Unique: Choosing the Creation Branch

This step evaluates creating a user when there is no conflicting account based on identifiers and realm policies. If created, the new user is bound to the corresponding external identity.

"Unique" does not mean "eligible to become an organization member." An email not yet present in the realm could belong entirely to an outsider. Nor does it mean a user owns only one mailbox or one account across the entire system.

How duplicates are detected also relates to username, email, normalization rules, and realm options. Do not assume all realms share the same unique-email policy.

### 3.3. Confirm Link Existing Account: Confirming Intent

The user may be notified about an existing account and asked whether they want to link. This step confirms intent, yet clicking a **Confirm Link** button does not prove the person clicking is the owner of the target account.

Distinguish:

```text
Confirmation of intent:
  I want to link to the suggested account.

Proof of control:
  I have passed an accepted verification method for that account.
```

If skipping the confirmation page to reduce screen count, never accidentally drop the proof-of-control step in the subsequent branch.

### 3.4. Verifying the Existing Account

Two common option groups are verifying via the target account's email or requiring re-authentication for that account. Which method can run depends on flow structure, SMTP configuration, credentials, and already-linked methods.

Verification emails must go to the existing account's recognized address per workflow, not arbitrarily switch to a new address entered by the person attempting to link. Re-authentication must verify the target account itself; do not treat successful login at the new IdP as default substitute evidence.

If the account has no local password, design another permitted method or guide linking from an already-authenticated context. Do not add temporary passwords or disable verification simply to get past a blocked screen.

## 4. Requirements and Subflows Determine the Execution Path

When editing a flow, line order alone is insufficient to understand behavior. Read the parent–child tree and the requirement of each execution/subflow.

| Requirement | How to Interpret in Design |
|---|---|
| REQUIRED | Step or branch mandatory within the semantics of its containing flow |
| ALTERNATIVE | An alternative choice within the corresponding structure; does not mean all checks are optional |
| CONDITIONAL | Branch active depending on evaluated conditions |
| DISABLED | Step is not executed |

Do not assume changing every step to REQUIRED makes it safer. For instance, a branch for creating a new user and a branch for verifying an existing account can be mutually exclusive outcomes. Requiring both may make it impossible for users to complete the flow.

Nor assume placing a verification check somewhere in the tree is enough. If another ALTERNATIVE branch succeeds without passing through it, the protective check can be bypassed.

A useful way to inspect is simulating each user type from start to finish, marking which branches can succeed, which fail, and when the account is selected. Conditions required across all successful paths must sit where those paths actually pass through.

## 5. Creating Users at the Right Time with the Right Permissions

Creating users upon first login is often called just-in-time provisioning: the account is created when the person needs access and meets onboarding policies.

### Initial Data

An illustrative profile contract:

| Data | Recommended Source | Rule |
|---|---|---|
| Stable external identifier | IdP and configured trust relationship | Do not replace with self-entered email |
| Username | Realm rules and provider data | Have a strategy for duplicates or changes |
| Email | Claim from IdP or verified collection flow | Distinguish having a value from being verified |
| Display name | IdP or user if permitted | Appropriate validation and length limits |
| Employee/partner ID | Designated organizational source | Do not allow self-declaration to obtain permissions |
| Initial roles/groups | Approved authorization rules | Grant only the minimum required |

Identity provider mappers and sync modes affect which data is imported or updated. Option descriptions are in [Mapping claims and assertions](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/mappers.adoc).

### Do Not Implicitly Copy Credentials

An account representing an identity in Keycloak does not mean the upstream password was copied there. Brokered users may have no local password. Separately review credential-change, recovery, and additional login-method linking policies.

An organization wanting to force employees to always authenticate through the corporate IdP must inspect paths that could create local credentials, such as recovery flows or administrative actions. Configuring a default provider alone does not prove all other login paths are blocked.

### Default Permissions Must Suit Newcomers

Check default roles, composite roles, default groups, and permission-granting mappers. A successful first broker login that creates an account may cause the user to inherit permissions indirectly through these configurations.

A new account from a partner IdP might only receive permission to read public courses. Permissions to create courses or administer users should require an organization-defined process. Do not let group names from a less-trusted external source automatically map to realm admin roles.

Applications must still enforce permissions at the API layer. A user's existence in a realm does not mean the user can access every client or every tenant.

## 6. Choose an Onboarding Policy Before Editing the Flow

### Model A: Allow Conditional Creation

Suitable for customer portals or external user groups permitted to self-onboard. Must specify:

- Which providers are trusted to onboard newcomers.
- How membership or tenant conditions are verified.
- Which attributes are required and which sources are permitted to supply them.
- What permissions new accounts receive before and after approval.
- What happens upon colliding with an existing account.

An email domain can support part of a policy, yet a domain string alone does not prove membership. When using organization or tenant claims, understand the scope within which the IdP signs them and who can influence those values.

### Model B: Pre-Provisioned Accounts Only

Suitable when administrators or HR systems must create accounts beforehand. People without a matching account must not be auto-created upon IdP login.

In this model, remove the creation path or replace it with a structure accepting only existing accounts, then verify how that account is selected and verified. Detecting an existing account only handles finding candidates; trust policy must decide whether additional proof is needed.

If implementing a flow that auto-attaches pre-provisioned accounts, prove that matching identifiers are not user-editable claims. Identical names or identical emails alone are insufficient to skip verification.

### Model C: Allow Creation, Link Duplicates from Authenticated Account

An organization may prefer not to handle linking on the initial login path. For non-duplicate users, allow creation; for duplicates, halt and instruct the user to sign into the existing account and add the link via an approved workflow.

This model reduces branches during first login but requires clear guidance UX and a secure account-linking mechanism. Do not tell users to invent another email just to avoid collisions if the business requires maintaining a single account.

### Auto-Link Is a Special Trust Decision

Components that automatically select existing accounts can skip part of interactive verification if the flow structure permits. They are suitable only when identifier issuance, registration, and attributes are tightly governed under a defined trust model.

Unsafe example:

```text
Partner IdP allows users to enter arbitrary emails.
Internal realm has a department head account using the same email.
First login automatically picks the internal account without further proof.
An outsider gets attached to the department head's account.
```

Never pick auto-link just to "reduce clicks." Removing a prompt is a UX change; removing proof of control is a system security change.

## 7. Trust Email Does Not Replace Linking Policy

Provider configuration can affect whether Keycloak treats an external email as verified. The `email_verified` value, Trust Email setting, and sync mode must be understood per provider and version. See [General IdP configuration](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/configuration.adoc).

Distinguish three assertions:

1. The IdP returns this email string.
2. The IdP has evidence or policy to consider that email verified.
3. This external identity is permitted to receive the rights of an existing Keycloak account.

The second assertion does not automatically imply the third in all environments. An email can be recycled, changed, or carry different meaning across organizations. Linking privileged accounts typically requires stronger evidence than an attribute sharing the same value.

For OIDC, the issuer and subject pair has different identification properties from email; stability rules are described in [OpenID Connect Core: Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0-errata2.html#ClaimStability).

## 8. Configuring on a Test Realm

Example using realm `workforce-lab`, provider alias `corporate-oidc`, and client `learning-web`.

1. **Document the target policy.** Select one onboarding model and clearly state conditions for new creation, duplicate handling, link verification, and initial permissions.
2. **Inspect the current flow.** Go to Authentication → Flows and open the active first broker login flow to understand the execution tree and per-step config.
3. **Create a copy for editing.** Name it clearly, such as `corporate-first-login-v1`, using the original flow as reference. Avoid editing a shared flow without knowing which providers rely on it.
4. **Adjust according to policy.** Keep needed creation/linking paths, check requirements, profile review, verification, and failure behavior.
5. **Bind at the provider.** Go to Identity Providers → corresponding provider and select the flow in First Login Flow. This is a provider binding; do not confuse it with changing the realm's browser flow.
6. **Cross-check data.** Check whether User Profile, mappers, email verification, username/email policies, and default roles/groups match.
7. **Test with deliberate accounts.** Use new external accounts, duplicate accounts, existing accounts without local passwords, and missing-attribute cases.
8. **Inspect final results.** Observe the user, link, permissions, and application result—not merely the absence of error screens.

UI labels and editing capabilities may vary by version. The environment's actual flow tree is what must be verified; a screenshot from another version does not substitute for this check.

### Decision Table as Testing Baseline

| State | Created New? | Linked? | Illustrative Expected Result |
|---|---|---|---|
| New identity, eligible, no duplicate | Yes | Linked to new user | Creates exactly one user and grants only initial permissions |
| New identity, insufficient membership | No | No | Stops before gaining application access |
| Duplicate account, owner verification passes | No | Yes | Preserves old user and its business data |
| Duplicate account, verification fails or cancelled | No | No | No unauthorized changes to target link |
| Valid link already exists | No | Already linked | Uses the exact existing user |
| Existing account is disabled | No substitute created to bypass block | Per account handling policy | Does not use broker as a bypass |

This is a policy example, not an assertion that all behaviors in the table are enabled by default in a realm.

## 9. Examples of Creation and Duplicate Handling

### New User Onboarded

The corporate IdP returns stable identifier `EMP-0042`, email `mai@example.org`, and department data from a permitted source. The realm has no existing link or relevant collision.

Policy allows onboarding employees from a verified set. The flow collects a missing display name per User Profile, creates a new user, establishes the link, and grants minimal permissions. If additional actions are needed, the user must complete them before receiving application login results per the designed flow.

Next time, identity `EMP-0042` is recognized via the link. Keycloak should not create an extra user merely because the display email changed; exact behavior must be tested with the identifier the provider actually uses.

### Email Collision with an Old Account

The realm already has user `mai-local`, email `mai@example.org`, tied to learning history. An unlinked external identity returns the same email.

The duplicate branch must verify control over `mai-local` per policy before attaching the link. Creating another user with a username variant to avoid errors can split learning history; auto-linking just on matching email can lead to account takeover.

After proper linking, the application must continue seeing the appropriate internal identity so business data is not unintentionally shifted to a new user. Never use email as the sole key for joining application data.

## 10. Mid-Flow Cancellation, Concurrent Logins, and Side Effects

### Account Creation Is Not Completion of All Steps

A user may be created and then stop at a required action, deny consent, or close the browser. Do not assert the system always auto-deletes the user when final steps remain incomplete.

Verify which state persists in your deployed version and flow, then define a policy for incomplete accounts: initial permissions, retention period, completion reminders, or admin cleanup.

Do not provision expensive licenses or business resources just because a user appeared. If application-side provisioning exists, base it on organization-defined conditions and include idempotency mechanisms when the same event or request is reprocessed.

### Multiple Tabs or Simultaneous Requests

Two concurrent first logins may evaluate the same identity or display identifier simultaneously. Test on your actual topology to ensure no unintended duplicate users or links are created and that error messages are recoverable.

Backend data constraints protect uniqueness but do not guarantee good UX. After a conflict error, the user may need to restart so the system picks up the link created by the other login attempt.

### Provider Changes and Active Links

Changing the alias, switching upstream tenants, changing external identifiers, or removing a link can turn a previously recognized identity back into an unlinked one. Plan migrations and test on sample data; do not treat re-running first login as the default fix for every change.

## 11. First Login Flow Differs from Other Control Layers

| Component | Primary Responsibility |
|---|---|
| OIDC/SAML response validation | Ensures external results match trust relationship and protocol |
| First Login Flow | Resolves unlinked identities, creating new or linking accounts |
| Post Login Flow | Additional steps after logging in via a provider per config |
| Required actions | Account actions that must be completed per state/policy |
| Mappers and sync modes | Imports/updates data or permissions per config |
| Application authorization | Checks actual resource access permissions |
| User lifecycle governance | Disablement, revocation, offboarding, and membership changes |

A step placed only in first login does not automatically re-run every time the user returns. If frequently changing conditions must be checked, use mechanisms at authentication, sync, or authorization time—do not rely on an account-import decision made months earlier.

Similarly, MFA requirements are not proven simply because the user once completed first login. Method, recency, and assurance level for the current session must be established per application requirements.

## 12. Testing and Investigation Matrix

| Scenario | What to Verify |
|---|---|
| New user, complete data | Exact user count, exact link, minimal permissions |
| Missing required attribute | Suitable collection/validation step, not bypassable by request tampering |
| Sensitive attribute self-submitted | Does not accept values outside user edit permissions |
| Duplicate username | Handled per policy, does not attach to wrong account |
| Duplicate email | Does not link without required proof |
| Unverified email | Not treated as trustworthy merely because claim has a value |
| Target account has no local password | Permitted verification path or clear instructions exist |
| Linking email expired | Old proof rejected, safe restart path available |
| User cancels on confirmation page | No unintended linking occurs |
| Another provider returns same display identifier | Two identity domains are not arbitrarily conflated |
| Disabled account | No substitute account created to bypass policy |
| Re-login after linking | Uses existing user, does not re-run unintended creation |
| Two concurrent login tabs | No duplicate records or wrong links |
| User created without completing actions | Remaining state and actual permissions match policy |
| Changing flow for one provider | Other providers remain unaffected outside intended scope |
| Multi-tenant users | Self-declared tenant is not used to grant permissions |

When investigating, record realm, provider alias, client, timestamp, effective flow name, and failing step. Check user state, links, and actual events in the deployed version.

Never put tokens, authorization codes, full SAML assertions, secret-bearing email links, or credentials into tickets. Errors mentioning first broker login may stem from profiles, account collisions, SMTP, or flow branches; do not assume every case is a wrong upstream password.

## 13. Policy Design Exercise

A training portal has three requirements:

- Eligible new employees get an account created when using the corporate IdP for the first time.
- People with learning history in an existing account must preserve their account and prove control before linking.
- Outsiders must not gain permissions just by entering an email with the corporate domain.

Write a decision table for each state, select authoritative sources for employee attributes, and describe the flow's successful branches. Then test an admin account whose email matches an external profile, an account without a local password, and a user cancelling mid-flow.

The design meets requirements when learners can explain: which conditions allow user creation, which evidence allows selecting an existing user, when the link is recorded, and which permissions are usable after each outcome. A flow with fewer screens has value only when those decisions remain upheld.
