# Account Console and User Self-Service Capabilities

The Account Console is the interface where users self-manage their own accounts within a Keycloak realm. Depending on configuration, users can update personal info, manage login methods, view and terminate sessions, manage links to external identity providers, or review applications using their account.

In a centralized identity platform, self-service reduces support overhead and gives users control over their accounts. Yet every change made through the Account Console crosses a security boundary: who may edit which attributes, which identity sources those edits affect, and what access changes might result afterward. Therefore, the Account Console must be designed alongside profile, authentication, session, and identity-linking policies.

This lesson belongs to the **Users and Profiles** chapter and applies to systems using OIDC or SAML across diverse application platforms. Its content does not depend on any application programming language or security framework.

## 1. Who Does the Account Console Serve?

### 1.1. Users Managing Their Own Accounts

A learner wants to change their display name, add an authentication factor, or sign out an unfamiliar session. Rather than asking operations to adjust each setting, the learner opens the Account Console and performs actions permitted by the realm.

These actions must stay restricted to the currently authenticated identity. Knowing another user's ID must never grant permission to view their profile or delete their credentials.

### 1.2. Distinguishing Interfaces

| Interface or Component | Primary Audience | Responsibility |
|---|---|---|
| Login pages and auth steps | Authenticating user | Log in, enter MFA, complete required actions in auth flows |
| Account Console | End user | Self-manage current account within granted scope |
| Admin Console | Administrator | Manage realms, clients, users, roles, groups, and system config per admin rights |
| Application profile page | Application user | Manage business data and information owned by the application |

Having permission to edit a personal profile in the Account Console does not grant user administration rights. Conversely, granting a realm admin role just to make a rename button work is unnecessary privilege expansion.

Login pages, Account Console, and Admin Console may also use distinct theme types. Editing the login theme does not automatically update the account interface.

## 2. Position in Keycloak Architecture

The Account Console is scoped to a realm. Its URL typically takes the form:

```text
https://sso.example.com/realms/learning/account/
```

The actual address also depends on hostname, reverse proxy, and deployed context path. If a path prefix exists, preserve it accurately. Applications should construct links from trusted configuration rather than assembling URLs from arbitrary user-supplied realms or hostnames.

When a user lacks a suitable session, visiting the account interface triggers authentication. An SSO session may let someone already signed into an app open the Account Console without re-entering a password, depending on authentication policy.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant C as Account Console
    participant K as Keycloak
    U->>A: Select Manage Account
    A-->>U: Link to realm's Account Console
    U->>C: Open account interface
    C->>K: Check or establish auth session
    K-->>C: Identity and self-service permissions
    U->>C: Request profile update
    C->>K: Submit operation for current account
    K->>K: Check permissions, profile policy, and storage source
    K-->>C: Outcome or actionable error
```

The UI does not make the final authorization decision on whether an operation is permitted. Keycloak must validate requests server-side even if a user bypasses the UI and sends HTTP requests directly.

### 2.1. Related Clients and Roles

Standard Keycloak realms include built-in clients serving account functionality, commonly `account` and `account-console`. Account roles such as `view-profile` or `manage-account` may govern whether users can use self-service features.

Inspect clients, effective role mappings, composite roles, and default roles in your actual realm. Do not assume a role list from another version is an unchanging default, and never delete or alter built-in client settings without understanding their relationships.

Three layers must be evaluated together:

1. **Account permissions:** does the user have permission to use the self-service action?
2. **Data policy:** is that attribute or credential editable in the user context?
3. **Storage source capability:** does the local store or external provider accept the modification?

Holding an account-management role does not mean every attribute is editable, every LDAP source allows writes, or every sensitive action skips step-up authentication.

## 3. Map of Self-Service Capabilities

Menu names and visible features vary by version, theme, enabled features, permissions, and realm configuration. Base user documentation on your actual deployment.

| Capability Group | Examples | Conditions to Check |
|---|---|---|
| Personal info | Name, email, profile attributes | User Profile, validators, edit permissions, authoritative source |
| Signing in | Password, OTP, WebAuthn or passkeys | Credential policy, auth flows, provider capabilities |
| Device activity and sessions | View sessions, sign out sessions | Provided metadata and client impact |
| Linked accounts | Manage links to external IdPs | Broker config, linking permissions, proof of identity ownership |
| Applications and consent | View apps or granted consents | Account permissions, consent policy, client config |
| Account deletion | Self-deletion request workflow if supported and allowed | Realm policy, identity source, data workflows |

Not every realm exposes all of these groups. A missing feature may be intentional policy, absence of applicable credentials, or lack of support in the active version/theme.

## 4. Managing Personal Info with User Profile

### 4.1. Not Every Profile Field Is Self-Asserted

A profile may contain:

- Display name and UI language chosen by the user.
- Email used for notifications or access recovery.
- Employee number issued by HR.
- Customer ID managed by the application.
- Organizational attributes used to identify tenants or access scopes.

These fields carry different trust levels. Users can edit their display name, but must not edit their organization code if the system relies on it to grant access to organizational data.

| Example Attribute | User-Editable? | Authoritative Source |
|---|---|---|
| Display name | Usually yes | User, per profile policy |
| Preferred language | Usually yes | User |
| Contact email | Depends on policy and verification | User with verification, or org source |
| Employee number | Usually no | HR system or directory |
| Tenant ID | Not self-editable if deciding access | Tenant governance system |
| Approval level | Never as a self-asserted field | Controlled authorization workflow |

### 4.2. Role of User Profile Configuration

User Profile configuration defines attributes, required conditions, validators, view permissions, and context-based edit permissions. These settings guide how the Account Console renders fields and help the server validate submitted inputs.

Distinguish:

- **Hidden in UI:** users do not see a field on the current page.
- **No write permission:** the server rejects user attempts to edit that field.
- **Read-only from external source:** values may display, yet edits must occur in the source system.

Hiding a field with CSS does not create access control. For security-sensitive fields, server policy must reject direct writes.

Validators also do not replace authorization. A string `tenant_b` may satisfy format checks while a user in `tenant_a` must still be blocked from moving themselves into that tenant.

### 4.3. Username and Email Have Dedicated Policies

Username editability and how email is used also depend on realm settings. Never treat these two fields as ordinary text attributes.

Changing an email must be evaluated alongside:

1. Email's role in login and account recovery.
2. Whether the new address requires verification.
3. How verification status updates after the change.
4. Impacts on applications and external data stores.
5. How suspicious changes are alerted or detected per org policy.

Test your actual setup to verify email updates demand and record verification as intended. Never let users edit a verification flag or self-assert ownership of a new address.

In OIDC, applications should use an appropriate subject identifier—typically `iss` and `sub`—to link accounts rather than using email as an immutable key. If an email change causes an application to create a new business account or reassign data to someone else, the flaw lies in the application's identity linking model.

### 4.4. Attributes in Tokens May Not Update Immediately

Suppose a user changes their name from `Lan` to `Lan Anh`. The Account Console saves successfully, yet an application keeps displaying `Lan` because it reads claims from an older token or a cached profile copy in its own database.

Updating a profile does not rewrite already-issued tokens. Determine when applications re-read profiles, fetch fresh tokens, or sync changed values. For access-affecting fields, update and caching mechanisms require stricter design than display-name changes.

## 5. Self-Managing Login Methods

### 5.1. Changing Passwords

When an account has a Keycloak-managed password or a federated source supporting password writes, the Account Console can offer a password change or update action per policy.

Design considerations include:

- New passwords must meet active policies.
- Sensitive operations require authentication strength suited to system policy.
- External source failures must surface clearly rather than showing success when the source rejected the change.
- Impact on old sessions and tokens must be defined and tested separately.

Do not assume changing a password automatically signs out all devices. If policy requires ending other sessions, verify actual behavior or add an explicit session-termination step.

Users logging in only via an external IdP may have no local password. Password changes at the IdP must happen at the IdP or authoritative system. Adding a local password to a brokered account creates a new login path and must be an explicit policy decision.

### 5.2. OTP and Additional Factors

When configured, users can enroll OTP authenticator apps via Keycloak's setup flow. Adding a credential requires proving setup completion, such as confirming an OTP code in that flow.

QR codes and secrets used for OTP enrollment are sensitive data. Keep them out of guides with real data, support logs, and UI analytics tools.

Removing an OTP credential is just as sensitive as adding one. If organizational policy mandates MFA, do not assume a credential screen automatically guarantees users retain a valid second factor. Review authentication flows, required actions, and recovery paths after credential removal or device loss.

### 5.3. WebAuthn and Passkeys

When a realm supports WebAuthn or passkeys per deployment config, the Account Console can handle registering and managing those credentials. Exact UX depends on browser, authenticator, policies, and Keycloak version.

Users should give credentials recognizable labels if the UI supports it, such as `Backup Security Key` or `Personal Phone`. Labels aid management; they are not reliable proof of device hardware or who holds it.

Removing a credential from Keycloak changes whether it can authenticate in that realm. It does not erase the credential from the user's device, passkey manager, or credential sync service.

### 5.4. Recovery Must Be Designed Alongside Self-Service

Any system encouraging users to add login methods must also answer what happens when:

- An OTP phone is lost.
- The sole security key breaks.
- The user loses access to a linked IdP.
- The account lacks a suitable recovery email.
- The user accidentally removes their last usable login method.

If your deployment supports recovery codes, provide guidance on generating, storing, and rotating them per actual features. Otherwise, establish a support workflow with proportional identity verification; never use easily guessed questions to bypass MFA.

The goal is helping users regain access without creating a weaker backdoor than the authentication mechanisms protecting the account.

## 6. Viewing Activity and Terminating Sessions

### 6.1. Displayed Sessions Do Not Equal Physical Devices

The UI may display sessions or activity with details such as timestamps, applications, and browser or IP hints. These aid recognition rather than forming an exact hardware inventory.

One device can hold multiple sessions; many devices can share an IP address; user agents are not sufficient to prove identity. Do not conclude an account is compromised solely from an unfamiliar browser label, though do provide a clear remediation path when users suspect misuse.

### 6.2. Signing Out One Session vs. All Sessions

When available, users can terminate a single session or all sessions within UI scope. Clarify whether the current session also terminates and which applications the action affects.

Three layers are often confused:

```text
SSO session in Keycloak
        ↓ related but not identical
Per-client login sessions
        ↓ may retain separate cookies or caches
App-managed local sessions
```

If an application supports logout notifications and handles them properly, its local session can close upon notification. If an app maintains independent cookies without listening for or handling logout, ending the Keycloak session alone may leave the user logged into the app.

### 6.3. Access Tokens and Offline Sessions

Issued JWTs retain their claims and signatures until expiry. An API validating tokens locally may keep accepting old tokens after a user clicks sign out, depending on the system's revocation design.

Offline sessions and offline tokens also require separate checks if used. Never treat a standard active-session list as proof covering all background access methods.

User documentation should state the exact scope of the action accurately. Engineering teams must test re-login, token refresh, and API calls after logout to verify the protection level the product promises.

## 7. Managing Linked IdP Accounts

Identity linking associates a realm account with an external IdP identity. This helps when users have multiple login paths yet need the same profile and business data.

### 7.1. Adding a Link Must Prove Ownership

A secure workflow verifies that the operator controls both the current account and the external identity to link per established policy. Never auto-link solely because two sources return the same email string without evaluating trust levels and broker settings.

For instance, if an IdP allows users to self-assert unverified emails, treating that email as proof of ownership in your realm can enable account takeover.

The Account Console does not replace decisions in the First Broker Login flow, email trust policies, and duplicate-identity handling. Those settings must align with the linking behavior exposed by the product.

### 7.2. Unlinking Does Not Delete the IdP Account

Unlinking only removes the association within the scope of the operation. The Google, Microsoft Entra ID, or other IdP account continues to exist. Nor does the IdP session automatically end.

Before letting users unlink an identity, clarify which other login methods remain permitted. For organizations requiring corporate IdP login only, permitting unlinking or adding local login paths may conflict with policy.

Also check what happens on the next login: does the broker create a new account, prompt to re-link, or reject per configuration? Without clarity, users can accidentally create duplicate profiles and lose access to their data.

### 7.3. Federation Differs from Broker Linking

IdP linking and User Federation are not the same relationship. An LDAP account may restrict edits because the directory is authoritative, whereas a local account linked to an IdP is governed differently.

The Account Console should reflect provider capabilities accurately. If a field can only be changed in HR or the directory, the UI should guide users there rather than letting them submit edits that fail with cryptic errors.

## 8. Applications and User Consents

If realm and account permissions allow, users can view connected applications or granted consents.

Separate three concepts:

- **Consent:** which scopes or data the user agreed to let a client request per system flows.
- **Business access:** whether the application lets the person view courses, approve invoices, or administer an organization.
- **Data already received by the app:** information previously sent to the app that may now reside in its own database.

Revoking consent does not automatically delete previously transferred data. Nor does it remove roles or revoke business permissions. Impacts on sessions, refresh tokens, and subsequent token issuance must be tested against the exact UI action.

A button labeled `Stop using application` must be described accurately. Never promise `Delete all my data from the application` if the system only revokes consent in Keycloak.

## 9. Self-Service Account Deletion Requests

If the version, features, and realm policy provide self-deletion or account-closure requests, that feature requires a dedicated workflow. Having the Account Console enabled does not automatically allow users to delete accounts.

The workflow must check:

1. Has the operator authenticated at an appropriate assurance level?
2. Does the account own assets or roles requiring transfer?
3. Are external identity sources inside deletion scope?
4. How is business data deleted, transferred, or retained per policy?
5. How are active sessions and tokens handled?
6. Does the system permit re-registration or auto-reprovisioning?

Deleting the Keycloak record does not delete data across all applications. If the product lacks cross-app data orchestration, offer a closure-request workflow instead of an overpromising self-delete button.

## 10. Integrating Account Management Links into Applications

### 10.1. Use Trusted Configuration

A straightforward integration links directly to the configured realm's Account Console:

```html
<a href="https://sso.example.com/realms/learning/account/">
  Manage Account
</a>
```

This example only navigates the user, grants no extra permissions, and puts no tokens in URLs. In multi-realm systems, select the address from a server-controlled tenant–realm mapping or verified configuration.

Never accept an arbitrary URL parameter as the account management target. When supporting return links to applications or specialized OIDC flows, use version-supported mechanisms and validate redirect URIs against an allowlist.

### 10.2. Never Put Admin Privileges in the Browser

An application does not need embedded management tokens or admin accounts just for users to edit personal info. The built-in account UI uses dedicated self-service flows and APIs—it is never a reason to grant Admin REST API access to end users.

If building a custom self-service UI, developers must choose supported APIs, define full permissions, handle authentication, and enforce object ownership checks. Copying internal HTTP requests from browser DevTools does not form an upgrade-safe API contract.

### 10.3. Do Not Embed Arbitrarily in Iframes

Prefer navigating to the account page as designed. Embedding in iframes can hit frame-policy restrictions, cookie issues, and auth UX glitches, alongside UI redressing (clickjacking) risks. Never strip browser security headers just to make an iframe work without evaluating the design.

## 11. Securing and Customizing the Account Console

### 11.1. Self-Service Is a Sensitive Surface

Protect the Account Console as part of the identity platform:

- Serve over HTTPS with hostname and proxy headers matching deployment topology.
- Constrain redirect URIs, origins, and client settings to necessary scopes.
- Apply authentication and step-up re-authentication policies suited to sensitive actions.
- Enforce attribute write permissions on the server.
- Monitor security-relevant changes to credentials, links, and profiles.

Do not assume every action demands password re-entry merely because the user is on the account page. Test which actions require recent authentication, which factors apply, and behavior on stale sessions. For IdP-authenticated users, policies must also work with their available authentication methods.

### 11.2. UI Customization Does Not Replace Policy

Branding, translations, and functional explanations can be tailored with themes. However:

- Removing a button from the UI does not revoke server permissions.
- Renaming a label does not alter API behavior.
- Adding an input field does not create secure storage and authorization policies.
- Embedding third-party tracking scripts on account pages can widen exposure of sensitive data.

Themes must remain compatible when upgrading Keycloak. After upgrades, test both functionality and how the UI explains sensitive operations, especially credential and session management.

### 11.3. Selective Event Logging

Depending on event config and observability setups, track changes to profiles, credentials, links, and login activity. Do not assume every Account Console change is logged as an admin event; self-service and administrative operations carry different contexts.

Log only what is needed for investigation and operations. Never log passwords, OTPs, registration secrets, tokens, or sensitive credential details. Log access controls and retention periods must fit their purpose.

## 12. Design Example for a Multi-Org Training Platform

The platform serves two user groups:

- Individual learners using local accounts or social IdPs.
- Corporate employees using an enterprise IdP, with org codes managed by provisioning.

An appropriate self-service design:

| Feature | Individual Learner | Corporate Employee |
|---|---|---|
| Edit display name | Allowed per profile policy | Follows decision on which fields come from corporate source |
| Change email | Supported verification workflow | Directed to corporate source if corporate-owned |
| Manage local password | Allowed for accounts using passwords | Do not self-add if org mandates IdP-only |
| Add MFA method | Per realm policy | Per org and auth source requirements |
| Edit org code | No | No |
| Unlink corporate IdP | Not applicable or per policy | Restricted per corporate login policy |
| View and end sessions | Within provided scope | Within provided scope |
| Close account | Defined individual workflow | Coordinated with org admin and provisioning source |

When a learner updates their name, applications update display rendering without changing data ownership keys. When an employee leaves a company, revoking organizational membership must originate from the authoritative system rather than waiting for the user to unlink in the Account Console.

If multiple organizations share a realm, the Account Console does not automatically enforce tenant boundaries on arbitrary custom attributes. Fields affecting tenants, roles, or groups must be governed by trusted authorization policies and locked against self-editing.

## 13. Pre-Launch Checklist

Test on an environment matching production, using test accounts representing each identity source.

| Scenario | Outcome to Confirm |
|---|---|
| Unauthenticated user opens Account Console | Routed through the right realm's auth flow |
| User updates valid name | Saves cleanly and app updates per defined mechanism |
| Direct request attempts to edit admin-only attribute | Server rejects or ignores unauthorized change |
| User changes email | Verification status and login behavior match policy |
| LDAP user edits read-only field | Does not corrupt source; clear error shown |
| Password change | Password policy and session impact behave as designed |
| Add and remove MFA credential | Correct permissions, auth assurance, and recovery path |
| Unlink login method | Does not bypass policy or cause unexpected results |
| Sign out one session | Keycloak and application results verified independently |
| Reuse old access token after logout | Matches designed lifetime and revocation behavior |
| Account lacks self-service permissions | Feature blocked in both UI and server |
| Two users in same realm | One cannot read or edit the other's self-service resources |
| Two tenants sharing a realm | Self-editable attributes cannot switch tenants or escalate rights |
| Keycloak upgrade or theme swap | Core account flows still function and render accurately |

## 14. Common Design Mistakes

**Allowing edits to authorization-affecting attributes.** A custom field treated as casual profile data gets mapped into an authorization claim. Classify data by trust level and lock write permissions on the server.

**Using email as the account key.** Email changes or reuse can split records or attach data to the wrong person. Use proper subject identifiers and treat email as mutable.

**Protecting features by hiding menus.** Users can still send direct requests. Permissions must be enforced server-side.

**Granting Admin API rights for personal profile edits.** This over-exposes browser or app privileges. Use proper self-service APIs and reserve admin rights for admin tasks.

**Assuming logout immediately invalidates every token.** Verify impacts on access tokens, refresh tokens, offline sessions, and app cookies against actual design.

**Allowing users to remove their last login path without recovery.** Design credential, linking, and support policies as a unified chain.

**Promising full data erasure when only deleting the Keycloak account.** Coordinate with applications and describe data-processing steps accurately.

The Account Console delivers value when users can safely make valid changes, understand the consequences of each action, and stay protected against accidentally locking themselves out. The IAM platform remains responsible for enforcing permission boundaries, authoritative data sources, and consistency across profiles, credentials, sessions, and consuming applications.