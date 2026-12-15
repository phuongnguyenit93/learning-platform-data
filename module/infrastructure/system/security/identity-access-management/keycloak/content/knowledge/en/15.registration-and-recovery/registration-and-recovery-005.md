# Email Changes and Verifying the New Address

## Scope and objectives

Within the **Registration and Recovery** chapter, changing an email address directly impacts identity and account recovery capabilities. Users may need to change their email after changing jobs, losing access to an old mailbox, or switching to a long-term personal address. Attackers can also exploit this same operation to redirect account recovery paths to a mailbox they control.

This lesson focuses on Keycloak as a centralized identity management platform: managing the email attribute, verifying the new address, choosing self-service or administrative flows, effects on OIDC/SAML applications, and controls when operating multiple realms. Content is independent of programming language or specific application frameworks.

After this lesson, learners can:

- Distinguish successful login, authorization to request an email change, and proof of control over the new mailbox.
- Design an email-change workflow that avoids improper verification marking or accidental account takeover.
- Distinguish stored email, verified email, and pending confirmation email in customized workflows.
- Handle impacts on tokens, sessions, password recovery, identity provider links, and consuming applications.
- Build suitable test cases and monitoring for real environments.

## 1. Email is a sensitive attribute, not an account identifier

In Keycloak, each user has an internal identifier. With OIDC, applications typically receive `sub` as the subject identifier within the corresponding issuer context. Email addresses can change, can be reassigned to someone else, and do not prove that the currently logged-in user controls the mailbox.

An application should bind accounts to the `(iss, sub)` pair per its identity contract. For SAML, applications need a mutually agreed `NameID` or stable identifier attribute. Using email as the primary key for business data causes email changes to create duplicate accounts, lose data links, or mismerge two people.

| Data | Meaning | What must not be inferred |
|---|---|---|
| Keycloak user ID | Record identifier in the realm | Can be replaced by email across all systems |
| `email` | Address currently attached to profile | User has proven control of the mailbox |
| `emailVerified` | Email verification status in Keycloak's user model | Mailbox will belong to the same person forever |
| `email_verified` | OIDC claim when emitted per scope and mapper settings | Every token carries this claim or it always reflects newly changed data |
| `username` | Name used for identification/login per realm settings | Always independent of email or always equal to email |

`emailVerified` is the administrative attribute name; `email_verified` is the OIDC claim name. Confusing the two often causes bugs in API integrations and token parsing.

**Example:** a user with `sub = 7d6f...` changes from `lan.old@example.com` to `lan.new@example.net`. The subject remains the same user. Orders, access rights, and support history must stay linked to the stable identifier; only contact data and subsequently issued identity snapshots update the email.

## 2. Three distinct pieces of evidence

A secure workflow answers three separate questions:

1. **Who is requesting?** An active session or recent authentication ties the request to an account.
2. **Is that person allowed to change the email?** User profile policies, identity sources, and administrative rules govern this permission.
3. **Do they control the new address?** A verification link sent to the new mailbox provides proof of mailbox control at confirmation time.

An active session is not necessarily strong enough for this operation. A computer may be left unlocked or a session cookie stolen. For sensitive accounts, require re-authentication and potentially MFA before accepting an email change request.

Conversely, clicking a link sent to the new email does not prove ownership of the original Keycloak account. A verification link must bind to the exact account, purpose, and request; it cannot be a generic code usable by any logged-in user.

Verifying the old mailbox can be an extra safeguard in some models. However, if made the sole mandatory condition, users who have lost access to their old mailbox cannot finish the process. That case requires a controlled recovery path, such as authenticating with another factor or identity-verified administrative support.

## 3. Keycloak configurations to check beforehand

Screen names, default states, and flow details can differ across Keycloak versions. Before rolling out, record the deployed version and test its flow directly. Do not assume two ways of updating email follow the same verification sequence.

| Component | Items to check | Impact |
|---|---|---|
| Realm SMTP | Mail host, authentication, TLS, sender address, and actual sendability | Users must receive messages with verification links |
| Email verification policy | Realm `Verify email` setting and related required actions | Determines when users must verify; does not auto-define every email-change policy |
| User Profile | View/edit permissions on email attribute, requiredness, validators | Determines which users or admins may update it |
| Required Actions | Email verification and email update actions if supported by version, enabled and configured | Determines action pages and completion criteria |
| Login with email | Whether email can be used to log in | Changing email may change login credentials |
| Email as username | Whether username is bound to email | Check impact on username, external systems, and user guidance |
| Duplicate emails | Policy allowing or denying the same address across multiple users | Affects lookup, login, and recovery |
| User federation/identity brokering | Whether email is managed by Keycloak or an external source | Local changes may be rejected or overwritten on next sync |
| Clients and mappers | OIDC scopes, email claims, SAML attributes | Determines what data applications receive |
| Hostname/proxy | Public URLs, HTTPS, and reverse proxy config | Links sent in mail must point to the right trusted domain |

Enabling `Verify email` does not turn every email-write path into a "verify new address first, then replace current address" workflow. Account Console, dedicated required actions, Admin REST API, imports, and external sync can travel through different processing paths. Confirm the behavior of the exact path in use.

Do not grant users broad administrative permissions just so they can edit their email. Self-service flows must run in user context under realm policy; calling the Admin REST API belongs to separately controlled administrative components.

## 4. Two state-transition models

The most critical decision is defining **when the new address becomes the official email**.

### 4.1. Save new address, then verify

Some update paths write the new email to the profile first and then require verification. While pending, the profile may hold:

```text
email = lan.new@example.net
emailVerified = false
```

This model is suitable only if all email consumers understand unverified status. Never use the new email as a trusted recovery channel merely because it appears on the record.

Separately inspect behavior of forgot-password flows, email login, business notifications, and application sync. Do not assume the verification flag automatically blocks every usage path of the email field. Any recovery workflow sending mail to the current email must also be evaluated during this stage.

### 4.2. Verify intended address, then replace official email

This model keeps the old email as the active address while sending confirmation to the new address. Only upon successful verification does the new address become official.

In versions with a dedicated email update flow, test whether it provides the exact desired behavior. If the system needs additional custom workflows, design and operate the pending state deliberately; never assume Keycloak provides a built-in `pendingEmail` attribute with invariant semantics across all versions.

| Stage | Official email | Pending email in custom workflow | Meaning |
|---|---|---|---|
| Initial | `lan.old@example.com` | None | Account operating normally |
| Request sent | `lan.old@example.com` | `lan.new@example.net` | No proof yet of control over new address |
| Verified | `lan.new@example.net` | Request closed | New address becomes active address |
| Expired/cancelled | `lan.old@example.com` | No valid request remaining | Active email unchanged |

This table describes a **state design**, not a default Keycloak field list. If building extensions, storage mechanisms, concurrency locking, and token handling must be designed explicitly.

Never arbitrarily mix the two models—for instance, never overwrite the primary email field while telling the user "your old email remains unchanged until verified."

## 5. Self-service flow viewed end-to-end

```mermaid
sequenceDiagram
    participant U as User
    participant K as Keycloak/update flow
    participant M as New mailbox
    participant A as Application
    U->>K: Open change email feature
    K->>U: Re-authenticate per policy
    U->>K: Enter new address
    K->>K: Check permissions, format, conflicts
    K->>M: Send time-limited verification link
    M-->>U: Receive mail
    U->>K: Open verification link
    K->>K: Check account, purpose, expiry, and request state
    K->>K: Complete email change per chosen model
    K-->>U: Show outcome
    U->>A: Continue using application
    A->>A: Update profile from valid identity source
```

### Step 1: Start from an appropriate session

The user accesses the Account Console or an application-provided entry point redirecting into a supported Keycloak flow. If the application uses required-action initiation, verify the action name, parameters, client, redirect URI, and re-authentication behavior on the deployed version.

Never build a custom form that sends the user's password through the application backend just to perform an email change. Let the identity system handle authentication and MFA steps under configured policy.

For users logging in via an external identity provider, "re-authentication" must be assessed along the actual chain. Redirecting to an IdP may reuse an active SSO session. Whether a login screen appeared or not is insufficient to prove the user freshly re-verified identity at the required assurance level.

### Step 2: Validate the new address

Check format server-side, length limits, and domain policies if applicable. Verifying via the new mailbox checks mail receipt; syntax validation does not replace it.

Normalize addresses carefully. Do not strip dots or `+tag` suffixes across all providers, as those rules are not universal. Matching, case sensitivity, and duplicate checks must stay consistent with Keycloak and the underlying user store.

If the email already exists, feedback should help the user proceed without turning the API into a bulk account-enumeration tool. Use limited-detail messages, rate limiting, and monitoring for multi-address probing patterns.

### Step 3: Send link and display pending state

The email should clearly state this is an account address-change request, the service name, expiration, and what to do if the recipient did not request it. Avoid putting tokens into email subjects, logs, or analytics.

The waiting screen should show a masked target address, how to resend mail, and how to fix a typo. Rate-limit resends to avoid mailbox spam and SMTP abuse. Never treat "SMTP accepted message" as "user received message" or "address is verified."

Token lifespans must balance user experience and risk. Check action token lifespans on the exact flow; do not infer verification link lifespans from access token lifespans.

### Step 4: Confirm and close the request

When the user opens the link, the system must verify validity before updating state. Invariants to test include:

- The token applies to the right account, realm, address, and purpose.
- The token is unexpired and has not been invalidated per request policy.
- An old link cannot mistakenly confirm a newer address entered later.
- Requests cannot apply cross-account when the browser has another user logged in.
- Two near-simultaneous confirmations do not overwrite into unwanted state.
- The post-completion destination lies within allowed redirect settings.

If using Keycloak's built-in flow, leverage its mechanisms and test these invariants. If building a custom flow, these checks become implementation responsibilities; merely signing a string containing an email is insufficient.

Upon success, clearly inform the user the new address is active and give next login instructions if email is also used for login. For sensitive accounts, send a change notification to the old address when feasible, along with a path to report unauthorized changes. Notices to the old address should not themselves carry a recovery link that could be abused to hijack the account.

## 6. Admins changing email: understand the Admin REST API accurately

Administrative updates differ from users proving mailbox control. An admin can update a profile, yet a successful update does not mean the account owner verified the new email.

This conceptual example illustrates setting a new address while keeping unverified status:

```http
PUT /admin/realms/{realm}/users/{user-id}
Authorization: Bearer {admin-access-token}
Content-Type: application/json

{
  "email": "lan.new@example.net",
  "emailVerified": false
}
```

This is a privileged admin operation and has already replaced the active address. It does not represent the model of preserving the old email until confirmed. In production systems, check service account permissions, user-update contracts, and version-specific return payloads.

If policy requires sending a verification action to the current email, the action-email endpoint can be used per client and allowed redirect configuration:

```http
PUT /admin/realms/{realm}/users/{user-id}/execute-actions-email
Authorization: Bearer {admin-access-token}
Content-Type: application/json

["VERIFY_EMAIL"]
```

This second call sends a verification action for the email currently attached to the account. It does not restore the old email and does not create an independent pending-address store. An accepted send request is also not proof that the user completed the action.

Do not use the following pattern "just to make it work" after support enters a new address:

```json
{
  "email": "lan.new@example.net",
  "emailVerified": true
}
```

Setting `emailVerified: true` makes an assertion about address trustworthiness. Only do so when an approved workflow supplies equivalent evidence with an audit trail, such as data from an authoritative identity source under organizational policy. A support call requesting an email change is not enough by itself to infer that evidence.

Permissions to edit email, send actions, and manage other attributes must follow least privilege. Keep admin tokens out of frontends, email URLs, logs, and support documentation.

## 7. Effects on OIDC, SAML, and login sessions

Email often appears in ID tokens, UserInfo, or SAML attributes when corresponding scopes and mappers are configured. Not every application receives the same data or refreshes at the same time.

A signed JWT is a snapshot at issuance time. Changing email in Keycloak does not alter already-issued tokens. Applications may continue seeing the old email until acquiring new tokens or fetching data from an appropriate source. Likewise, issued SAML assertions and local application sessions do not change automatically when the IdP profile updates.

Decisions for identity and application teams to align on:

| Question | Handling direction |
|---|---|
| What key does the app use to link users? | Protocol- and issuer-stable identifier; avoid using email as key |
| When to update email in local profiles? | Upon receiving valid identity data via agreed sync workflows |
| Allow business actions while unverified? | Check verification status per business policy; do not merely check non-empty email |
| End sessions after email change? | Decide based on risk, account takeover exposure, and UX |
| Revoke other credentials? | Evaluate passwords, MFA, IdP links, refresh tokens, and related sessions separately |

Do not assume updating email automatically logs out every application. Even when sessions are terminated, an already-issued self-contained access token can continue being accepted until expiration if resource servers only check signature and expiry. Session policies and token lifespans must be designed together.

Also never grant roles based solely on an email suffix while ignoring data source and verification status. `user@company.example` does not prove current employment, group membership, or clearance for sensitive data. Roles and groups must come from authoritative authorization processes.

## 8. Federation, IdP linking, and multiple realms

### Email managed by external sources

If users come from LDAP or another federated store, email editability depends on provider and mapper settings. The source may be read-only, writable back to upstream, or synchronized under another policy. Local changes may be overwritten at next sync.

Identify a single authoritative source for the email attribute and make clear where users must change addresses. If emails must be changed in HR or corporate directories, self-service UI should explain that rather than offering a save button with no lasting effect.

### Email received from an external IdP

Whether Keycloak trusts email status supplied by an IdP depends on configuration and IdP trust level. Do not equate "received an email claim" with "claim is verified." Also check sync-on-login policy: a new email sent by an IdP may overwrite local data depending on settings.

Account linking must rely on secure identity-linking mechanisms. Never auto-merge two accounts solely because they present the same email string, especially when a source does not guarantee address ownership.

### Tenant and realm separation

Realms have separate configuration domains and user data. The same person may exist across multiple realms with different emails. Changing email in realm A must not be assumed to update all realms or directories.

In multi-tenant setups, check SMTP, hostnames, mail templates, client redirects, auditing, and sync policies per realm. A verification link matching the right user in the wrong realm is still a flow bug to fix. All bulk admin tools must bind explicitly to both realm and user ID.

## 9. Common failure scenarios

| Symptom | Causes to examine | Remediation |
|---|---|---|
| User does not receive mail | SMTP config, spam filters, mistyped address, queue, or rate limits | Check send results, test controlled mailbox, allow fixing address/rate-limited resend |
| Link points to internal hostname | Wrong public URL or proxy settings | Fix URL config and issue new request |
| New email saved yet unverified | Update-first, verify-later flow; user has not finished action | Display accurate status, check verification action and email-usage policy |
| App tokens still hold old email | Token issued before change | Check issuance time, scopes/mappers, and profile-update mechanism |
| Email reverts to old value | Sync from LDAP/IdP or another writer | Identify authoritative source and edit at right system |
| User cannot log in after change | Email is username or login method | Verify configuration and guide user on new login identifier |
| New email flagged duplicate | Anti-duplicate policy or address already in user store | Handle per workflow; do not arbitrarily merge/delete accounts |
| Link opened under different account | Browser already holds another session or user switched accounts | Reject cross-account application and guide back to right account per support flow |
| Admin changed email and forgot verification | Support workflow lacks confirmation step | Add unverified status, verification action, and audit trail |

During support, avoid asking users to send raw links containing tokens into public channels. Correlation IDs, send timestamps, realm, and internal IDs usually suffice for initial lookup. Mask emails shown in support tools when full viewing is unnecessary.

## 10. Testing by security invariants

The following list guides implementation testing; it does not prove every Keycloak version shares identical out-of-the-box behavior.

### Happy path and consistency

- Change email via the chosen flow, confirm in the new mailbox, and verify the user ID remains unchanged.
- Verify when the email field changes and when verification status updates.
- Test logging in with username/email per realm configuration after completion.
- Check fresh tokens, UserInfo, or SAML attributes where the system consumes them.
- Verify roles, groups, and business data did not move to another account.

### Links, sessions, and concurrency

- Open an expired link, reopen a completed link, and open a link after switching to a different address.
- Request change from A to B, then to C; confirm the link sent to B cannot corrupt request C's state.
- Open links in another browser, while logged out, and while logged into a different account; record behavior per design.
- Test two confirmations or two email-change requests nearly simultaneously.
- Test email change with stale sessions, freshly authenticated sessions, and MFA-enabled accounts.

### Admin and integration paths

- Edit email via Admin REST API and inspect actual verification status.
- Check which address `VERIFY_EMAIL` targets at send time and when the user opens the link.
- Test with read-only LDAP users and IdP-authenticated users with email sync.
- Check multiple realms using different SMTP or hostname configurations.
- Test mail send failures, excessive resends, duplicate addresses, and disallowed redirects.
- Test forgot-password flow while the new address is unverified; record recipient address and access conditions.

Tie every result to Keycloak version, realm settings, user type, update path, and expectation. One successful test in the Account Console does not replace testing Admin REST API paths or federated sources.

## 11. Operations and event logging

Enable required user and admin event logging per policy. Inspect the actual events emitted by your running version for update requests, mail sends, successful verifications, and failures; do not assume every step emits a separate event with identical names across versions.

Signals to monitor include mail send failure rate, verification completion rate, resend counts, email-change requests per account, and sensitive action chains occurring close together such as changing email followed by password reset. A spike in requests may reflect UI bugs, SMTP errors, or abuse; correlate before drawing conclusions.

Logs must suffice to stitch steps together via correlation IDs without storing tokens, passwords, or sensitive mail contents. Email is personal data; log only what is necessary, restrict access, and enforce appropriate retention.

In multi-node Keycloak clusters, test links when initiation and confirmation hit different nodes. Clocks, public hostnames, realm config, and required state must operate consistently. A load balancer routing requests to another node must not break a user's ability to finish valid operations.

## 12. Design example for a learning portal

A learning portal uses Keycloak for OIDC login. A user wants to switch to a personal email while retaining existing courses, grades, and roles.

The design can be described as:

1. The portal links data by `(iss, sub)` and launches Keycloak's email-update flow verified on the deployed version.
2. The user re-authenticates per account assurance requirements; admin accounts require stronger factors if policy mandates.
3. Keycloak/the chosen flow checks attribute edit permissions and sends verification to the new address.
4. While pending, the portal does not infer the new address is trusted merely because the email field is populated.
5. On completion, the application receives updated identity data via the agreed mechanism, preserving the user binding and all learning records.
6. The user receives a completion notice; a change alert goes to the old address when policy and deliverability permit.
7. If the user lacks control of the new mailbox or mistyped it, the request is corrected/cancelled via flow mechanics; support staff never manually mark verified to skip the step.

The design must state explicitly whether it uses "save then verify" or "verify then replace." This choice directly affects login and recovery, not merely UI layout.

## 13. Key principles to remember

- Changing email preserves the user's stable identity; email is not a trustworthy account-linking key.
- Permission to request a change, re-authentication, and control over the new mailbox are three separate concerns.
- A populated `email` does not mean `emailVerified` is true; claims in older tokens are also not real-time data.
- Realm email verification settings must be evaluated alongside the exact update path, recovery flow, and authoritative data source.
- Admin operations can overwrite email without mailbox proof; never force verification flags to true solely to bypass broken workflows.
- Implemented flows must consistently handle stale links, concurrent requests, resends, federated sources, and change notifications.