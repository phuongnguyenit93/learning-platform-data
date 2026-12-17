# Retaining, Updating, and Deleting Profile Data

In the module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, we distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and study authorization codes, PKCE, scopes, access tokens, ID tokens, token validation, session management, consent, refresh, and revocation for web, mobile, and service applications. This lesson focuses on the profile data lifecycle: what data an organization stores, how long it retains it, how it updates it, and how it handles account deletion requests in systems with an identity provider, relying party applications, and multiple dependent services.

These principles apply across all languages, frameworks, and providers. Specific legal obligations depend on jurisdiction, data category, organizational role, and processing purpose; technical processes must be mapped to applicable policies and legal requirements.

## Where does profile data flow?

In an OAuth/OIDC system, user data can appear in multiple places with different purposes:

| Storage location | Example data | Role |
|---|---|---|
| Identity provider (IdP) | Display name, email, phone number, authentication methods, account status, security attributes | Manages user identity and authentication. |
| Relying party application (RP/client) | Application profile, preferences, shipping address, personal settings | Provides application-specific functionality. |
| Tokens and claims | `sub`, `email`, `name`, `email_verified`, `auth_time`, scopes or roles per design | Carries information or permissions needed for a transaction; usually a snapshot at issuance time. |
| Resource servers and internal services | User ID, permissions, business data, profile cache | Executes business logic and enforces access control. |
| Operational systems | Audit events, sign-in logs, consent history, backups | Security, investigation, recovery, and compliance. |

Not all data needs to be replicated to every component. Each storage location needs a purpose, owner, lawful basis, retention period, and handling rules when data changes or an account is deleted.

A useful division is identifying the **authoritative data source**. The IdP may be the primary source for login email and authentication methods; the application may be the primary source for UI preferences or shipping addresses. When multiple sources exist, clearly specify which source may update each attribute and how conflicts are resolved.

## Distinguishing profile, account, session, and delegated grants

The following objects are related but have distinct lifecycles:

- **Profile:** Attributes describing the user or personal preferences.
- **Account:** Sign-in relationship and user status within a system.
- **Session:** Active authenticated state at the IdP or application.
- **Grant/consent:** Permissions granted by the user or principal for a client to access specific resources.
- **Token:** Credential issued to prove permissions or authentication results within a scope and lifetime.
- **Federated link:** Relationship between a local account and an identity from an external IdP.

Deleting a profile attribute does not equal deleting an account. Signing out does not equal revoking all tokens. Withdrawing consent does not automatically delete a profile. Deleting an account must also address sessions, grants, tokens, identity links, business data, and backups under their respective policies.

## Retaining data by purpose and duration

Do not retain profile data indefinitely simply because it can be stored. For each data category, define:

1. **Purpose:** Is the data needed for sign-in, contact, contract fulfillment, personalization, security, or archival obligations?
2. **Minimum necessary:** Can an internal identifier or less sensitive attribute be used? Is it necessary to keep both the original value and copies?
3. **Lawful basis:** Does the organization rely on consent, contract, legal obligation, legitimate interest, or another appropriate basis under applicable law?
4. **Retention period:** How long must the data exist to fulfill the purpose? Which event starts or ends the period?
5. **Locations and recipients:** Does the data reside in the IdP, RP, logs, caches, analytics warehouses, vendors, or backups?
6. **End of lifecycle:** Once the purpose ends, how is data deleted, anonymized, aggregated, or restricted from processing?

Example policy table:

| Data category | Purpose | Retention rules to define |
|---|---|---|
| Login email | Sign-in, security alerts, and account recovery | Keep while account is active; update after verifying new address; delete or unlink upon closure per policy. |
| Display name and avatar | Display inside the application | Allow editing; retain only while needed for the feature. |
| Authentication attributes | MFA, passkeys, trusted devices | Strict access control; revoke when user removes method or closes account. |
| Consent/grants | Demonstrate authorization scope | Retain status and timestamps required for operations and auditing; do not keep raw tokens as proof of consent. |
| Access/refresh tokens | Resource access | Store only where needed, protect as credentials, and delete/revoke per token lifecycle. |
| Security logs | Fraud detection and investigation | Retain for approved duration; minimize or mask unnecessary identifying data. |
| Transaction data | Business operations and record-keeping obligations | Follow separate business/legal retention schedules; may need separation from login profile. |

Specific retention durations cannot be chosen from a single universal number for all systems. Data owners, legal, and security teams must align on retention schedules, legal hold exceptions, and destruction procedures.

## OIDC claims are not an authoritative profile

An ID token is an assertion of an authentication event intended for the OIDC client. It may contain profile claims such as `name` or `email`, but it is typically a snapshot of data at issuance time. Changing an email in the IdP does not alter the contents of previously issued ID tokens.

Similarly, an access token may carry claims for resource servers, but tokens should not serve as long-term profile stores. Tokens have lifetimes, can be revoked or invalidated, and should carry only information needed for the token's purpose.

If the client needs up-to-date profile data, it can use the OIDC UserInfo Endpoint with an access token carrying appropriate scopes, or the application's profile API. UserInfo returns claims bound to the subject the access token represents; the client must verify the response and ensure `sub` matches the verified subject from the ID token. Do not assume all ID token claims will always stay synchronized with UserInfo.

When storing a local profile, keep linking identifiers such as the issuer and subject pair (`iss`, `sub`) per the OIDC contract. `sub` is unique only within an issuer; never treat a standalone `sub` value as a global identifier. If the IdP uses pairwise subject identifiers, the same person may have different `sub` values across different clients. Account linking must require verification, avoiding automatic profile merges merely because two accounts share an email.

## Updating profile data securely

### Verifying the requester and changed attributes

Before updating, verify whether the requester has authority over the account. For sensitive changes such as login email, recovery phone number, MFA methods, or payment details, reauthentication, verifying the new channel, or additional approval steps may be required.

Do not treat an old active session as sufficient for all sensitive updates. Policy may require recent authentication, checking `auth_time`, MFA, or independent channel confirmation. Tokens/claims are merely inputs to the decision; the application must still verify session state and business rules.

### Email update workflow

A secure workflow typically includes:

1. The user requests an email change and reauthenticates if required by policy.
2. The system checks format, uniqueness per account rules, and mis-linking risks.
3. Sends a verification message to the new address using a short-lived, single-use verification token bound to the specific account and purpose.
4. Only after successful verification, marks the new email as verified and promotes it to primary per policy.
5. Sends a change alert to the old channel or another security channel as appropriate so the user can spot unauthorized changes.
6. Updates the authoritative data source, emits events to dependent systems, and handles caches.
7. Reviews sessions, recovery factors, and anomalous activity; revokes sessions/tokens if account compromise is suspected.

Do not set `email_verified=true` merely because the user entered a new address. This claim must reflect verification status under the issuer's policy.

### Synchronizing attributes between IdP and application

If the IdP is the primary source, the application should receive updates via UserInfo, profile APIs, webhooks, or provider-supported sync mechanisms. Each event needs a user identifier, changed attribute type, timestamp, version, or event ID for safe idempotent handling.

If the application is the primary source for an attribute, do not write that attribute back to the IdP unless a clear API and policy exist. Avoid synchronization loops where the IdP updates the RP, the RP writes back to the IdP, and both continuously emit events.

When synchronization fails, implement bounded retries, dead-letter queues, and reconciliation capabilities. Do not silently keep using stale data indefinitely for attributes affecting security or access rights. For less sensitive display data, latency may be acceptable if clearly stated by policy.

## Data deletion and account closure

An "account deletion" request must be decomposed into concrete actions. A user may want to delete a single attribute, unlink an IdP, close an application account, or request erasure of personal data. These actions do not necessarily have the same scope.

### Categorizing requests

| Request | Processing scope |
|---|---|
| Delete attribute | Remove or replace a profile field if no longer needed and there is no basis to retain it. |
| Withdraw consent | Prevent the client from continuing to use the corresponding grant; handle tokens and sessions per policy. |
| Unlink IdP | Remove the federated login relationship; ensure the user retains a valid login method if the account continues to exist. |
| Disable account | Block new logins and activity; data may remain retained during investigation, recovery, or archival obligations. |
| Delete application account | Terminate the account at the RP and process data controlled by the RP, including business data per policy. |
| Delete identity at IdP | Request the IdP to process the account and data under IdP control; does not automatically delete copies at every RP. |

The deletion request UI should explain the scope, which data will be deleted, which data may have to be retained, and the impact on linked logins or open transactions. Never promise immediate deletion of all copies if the system still holds backups, legal holds, or lawful retention obligations.

### Account deletion workflow at the relying party

A typical workflow may include:

1. **Authenticate the request:** Verify the requester controls the account; for sensitive actions, require recent authentication or an extra confirmation step.
2. **Record the request:** Create a request ID, timestamp, scope, and processing status. Do not write credentials or unnecessary raw profile data to audits.
3. **Block new activity:** Transition the account to pending deletion/disabled status per policy, preventing new logins and sensitive actions.
4. **Terminate sessions:** Invalidate server-side sessions at the RP and request the IdP to end sessions if an appropriate integration mechanism exists.
5. **Revoke permissions:** Revoke related refresh tokens, grants, or consents via IdP-supported endpoints/mechanisms; handle issued access tokens at resource servers.
6. **Clean up links:** Remove federated identity links, trusted devices, recovery methods, and account links per policy.
7. **Process data:** Delete or anonymize profile data, application data, and caches within scope; send requests to processors or dependent systems.
8. **Retain valid exceptions:** Segregate data required for legal obligations, anti-fraud, or disputes from active data; restrict access and set review/deletion dates.
9. **Handle backups:** Apply backup expiration schedules and tombstone mechanisms so deleted records are not restored back into active systems.
10. **Confirm:** Notify the outcome and processed scope; if a dependent system has not completed, record the status and continue tracking.

Actual ordering may vary by architecture, but the workflow must prevent the account from continuing to exercise permissions while deletion is in progress.

## Revoking consent, tokens, and sessions is not data deletion

OAuth Token Revocation (RFC 7009) lets clients ask the authorization server to revoke tokens. Revoking a refresh token typically stops obtaining new access tokens with that token. However, revoking a token does not mean deleting the user profile or business data.

Self-verifying JWT access tokens may continue to be accepted by resource servers until `exp` if APIs lack additional state checks. Thus, account closure workflows must define how to block valid access tokens: introspection, denylists, revocation events, session/version checks, or short token lifetimes per policy.

Logout at an RP usually terminates the application session. OIDC logout can signal session termination between RP and OP/IdP using mechanisms supported by both sides. However, logout does not automatically delete grants, refresh tokens, profiles, or data across every service. Each action must be explicitly coordinated.

Withdrawing consent also has a specific scope: it changes what permissions the client may use going forward. The system must decide whether to revoke issued tokens, end client sessions, or retain data lawfully created earlier. Withdrawing consent does not automatically make all previously processed data vanish; retention bases and related obligations must still be evaluated.

## Data in logs, caches, replicas, and dependent systems

Deleting a record in the primary database does not guarantee the data has disappeared across the entire system. Map all replicas:

- Caches at API gateways, resource servers, applications, and CDNs.
- Search indexes, data warehouses, analytics, and reporting systems.
- Application logs, audits, APMs, crash reports, and support tickets.
- Queues, dead-letter queues, event stores, and temporary sync data.
- Data processors, federated IdPs, and integrated applications.
- Snapshots, backups, disaster recovery replicas, and offline archives.

For caches, purge by user ID, subject key, or version; ensure a cache miss does not repopulate deleted data from an old source. For event-driven systems, emit deletion events with unique identifiers allowing idempotent consumer processing and per-system status tracking.

Backups typically cannot be edited record-by-record immediately. Organizations can apply fixed expiration periods, strict access controls, and tombstones so that on restore, the system reapplies deletion requests that occurred after the backup timestamp. Never bring deleted data back into active operation simply because an old snapshot was restored.

Security logs may need to retain minimal information for investigations or compliance obligations. When permitted, minimize direct identifiers, mask data, separate mapping tables, and restrict access. Do not alter or delete mandatory audit logs in ways that break evidence integrity; instead, define clear bases, retention periods, and access controls.

## Federated accounts and multi-system lifecycles

A user may sign into multiple RPs using the same IdP. Deleting an account at one RP does not necessarily delete the account at the IdP or other RPs. Conversely, closing an account at the IdP may prevent RPs from authenticating the user in the future, without automatically deleting data stored by RPs.

Federated designs should define:

- Which party is the authoritative source for each attribute.
- Whether the IdP emits account disabled/deleted events and how the RP receives them.
- How the RP handles an account that can no longer authenticate with the IdP.
- How to link and unlink accounts without mis-merging two individuals.
- Data deletion workflows at processors and integrated systems.
- How to handle accounts with multiple login methods or multiple IdP links.

Do not use email as the sole linking key if email can change or be reused. Use stable identifiers under the issuer/subject contract and require verification when a user links a new identity. If the IdP uses pairwise subjects, rely on IdP-supported account linking mechanisms or explicit user verification workflows.

## Example: user changes email and later requests account deletion

Suppose Alice uses an IdP to sign into an e-commerce application. Email at the IdP is the primary source for verified email; shipping address is application-managed data.

When Alice changes her email, the IdP verifies the new address and emits an update event. The RP receives the event, verifies its origin, updates the profile email, and purges stale caches. Previously issued ID tokens may still carry the old email until expiration; the application does not let old claims overwrite newer authoritative data.

When Alice requests account deletion, the RP authenticates the request, blocks new sessions, ends current sessions, revokes related refresh tokens/grants, unlinks the IdP, and deletes profiles and data lacking a basis for retention. If transaction records must be kept under legal obligations, that data is segregated from active profiles, access-restricted, and retained on its own schedule. Caches are purged; backups follow expiration cycles and tombstones. The RP reports what was deleted and what must be retained along with reasons, if required by policy.

This example illustrates that claim updates and account deletion are multi-component workflows; editing only a profile row at the IdP or deleting a single row at the RP is not enough.

## Testing the data lifecycle

Testing should verify both UI outcomes and state across related systems:

| Scenario | Expected result |
|---|---|
| User edits display name | Authoritative source updates; replicas synchronize within defined SLA. |
| User changes login email | New email is marked verified only after verification step; old email does not overwrite back. |
| IdP emits duplicate update event | RP processes idempotently without creating duplicate records or notifications. |
| UserInfo returns `sub` differing from verified ID token | Client refuses to merge data and logs protocol error. |
| User revokes consent | Client cannot continue using grant; related tokens/sessions handled per policy. |
| User logs out | RP session ends; federated logout mechanisms operate per configuration. |
| User requests account deletion | Account is blocked; sessions, grants, links, and in-scope data are processed. |
| Old JWT access token still valid after revocation | Resource server rejects per designed revocation/state mechanism or accepts within disclosed risk limits. |
| Old backup is restored | Tombstones are reapplied; deleted data does not return to active systems. |
| A processor fails to receive deletion request | Retries, alerts, incomplete status tracking, and assigned owner exist. |
| Account under legal hold | Data within hold scope is segregated, access-restricted, and not deleted in violation of obligations. |

## Design and operations checklist

- [ ] Inventory profile data, purposes, authoritative sources, storage locations, and recipients.
- [ ] Set retention periods for each data category and events that start/end retention.
- [ ] Include only necessary claims in ID/access tokens; never use tokens as long-term profiles.
- [ ] Link OIDC accounts by issuer and subject; never auto-merge solely by email.
- [ ] Re-verify users before sensitive changes; verify new email/phone before marking verified.
- [ ] Synchronize changes with versioning, idempotency, retries, and reconciliation.
- [ ] Distinguish attribute deletion, consent withdrawal, logout, IdP unlinking, account disabling, and account deletion.
- [ ] On deletion, handle sessions, grants, refresh tokens, active access tokens, and links.
- [ ] Map caches, logs, analytics, queues, processors, and backups.
- [ ] Implement tombstones or equivalent mechanisms so deleted data does not reappear after restore.
- [ ] Segregate data that must be retained under valid obligations; restrict access and retention periods.
- [ ] Record request IDs and processing status without storing credentials or unnecessary sensitive data.
- [ ] Test updates, deletions, federated sync, token revocation, and backup restores.

Profile data management is an end-to-end lifecycle spanning IdP, RPs, and dependent services. A reliable workflow must know where each piece of data is authoritative, update with verification, delete within proper scope, handle sessions and tokens separately, and ensure backups or integrated systems do not bring deleted data back into operation.
