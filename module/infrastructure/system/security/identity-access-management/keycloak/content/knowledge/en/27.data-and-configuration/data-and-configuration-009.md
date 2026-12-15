# User Data, Sessions, and Privacy Requirements

## Objectives and Scope

Keycloak centralizes highly sensitive information: identities, credentials, organizational relationships, login sessions, and authentication activity. Centralization enables consistent access management while creating the responsibility to clearly determine where data is collected, shared, retained, and deleted.

This lesson belongs to the **Data and Configuration** chapter and helps you:

- Map user data, sessions, tokens, and events in a Keycloak system.
- Distinguish authentication validity duration from data retention duration.
- Minimize profile data and claims shared with applications.
- Design workflows for handling requests to access, rectify, or erase data per applicable policy.
- Coordinate Keycloak with LDAP, external IdPs, applications, logs, and backups.
- Verify access restrictions and data handling rather than merely looking at a delete-account button.

Examples use a multi-tenant learning platform with learners, instructors, and support staff. The content focuses on general architecture, security, and operations, independent of language/framework. Specific legal requirements and retention periods must be determined according to operating scope, organizational role, and approved privacy procedures.

## 1. Start with a Data Map

### 1.1. One Person Has Multiple Representations

A learner may have:

- A local profile in Keycloak.
- A source account in LDAP or an external IdP.
- Federated identity links between source accounts and brokered accounts.
- SSO sessions, client sessions, offline grants, and tokens in applications.
- Learning records, invoices, or user-generated content in business services.
- Traces in user events, admin events, proxy logs, SIEM, and support systems.
- Copies in exports, snapshots, and backups.

Deleting or modifying one representation does not prove the rest have been handled.

```mermaid
flowchart LR
    S[Source LDAP / IdP] --> K[Keycloak]
    K --> A[Applications / APIs]
    K --> E[Events / Logs / SIEM]
    K --> B[Database backups / Exports]
    A --> D[Business data]
    A --> L[Application logs and backups]
```

Every arrow needs a defined purpose, transmitted data, recipient, read permissions, and appropriate retention policy.

### 1.2. Data Categories to Inventory

| Category | Examples | Governance Issues |
|---|---|---|
| Profile | Username, email, name, locale, custom attributes | Necessity, authoritative source, view/edit permissions |
| Access relationships | Roles, groups, tenant, memberships | Granting authority, accuracy, data inferring organizational ties |
| Credentials | Password auth data, OTP, recovery, WebAuthn metadata | Strict protection, no accidental export, revocation lifecycle |
| Identity links | IdP alias, external subject, account links | Ability to correlate a person across systems |
| Sessions | Timestamps, involved clients, state, source info per config | Lifetimes, storage locations, and who can observe |
| Tokens/assertions | Subject, email, roles, tenant, and mapper-added claims | Recipients, lifetimes, copying, and unintended logging |
| Events/audit | Logins, failures, profile edits, administrative actions | Security purpose, retention, and access control |
| Copies | Realm exports, database backups, snapshots, dumps | Data scope, protection, restoration, and expiration schedule |

Password hashes, subjects, or surrogate identifiers replacing email do not automatically render data anonymous. If the ability to link back to a person or account remains, evaluate it within the organization's personal data model.

## 2. Processing Purpose Must Be Clear Before Choosing Retention

### 2.1. Collect Only What Is Sufficient

Keycloak needs data to authenticate, link identities, and authorize access. It does not necessarily need complete academic transcripts, identity documents, health information, or product behavioral histories.

For each attribute, ask:

```text
Which authentication/authorization decision uses it?
Which client or operations team genuinely needs it?
Which source has authority to update it?
Can a reference be used instead of copying detailed data?
When the purpose ends, how are the value and copies handled?
```

Do not store sensitive data in a custom attribute simply because adding fields is easy. An attribute can flow into tokens, event representations, exports, or future integrations if settings change.

### 2.2. Define Privacy Requirements in the Applicable Context

A common framework includes purpose limitation, data minimization, accuracy, storage limitation, security, and accountability. Where GDPR applies, Article 5 and articles on data subject rights serve as official references; the right to erasure has conditions and exceptions, rather than being an unconditional command to erase every record in all cases. See [Regulation (EU) 2016/679 on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679).

Do not treat a Keycloak configuration as automatic compliance proof for every regulation. Data owners and privacy teams must define purposes, legal bases, durations, retention exceptions, and recipients matching real operations.

In a learning platform, login identity data and certification/academic result records may have distinct retention purposes. Design clear boundaries rather than forcing all data behind a single "delete account" button.

## 3. Sessions, Tokens, and History Have Distinct Lifecycles

### 3.1. Distinguish What Exists

| Component | Role | What Expiration/Termination Does Not Prove |
|---|---|---|
| Authentication session | State of an in-progress authentication | Does not prove profiles or events were deleted |
| User SSO session | Remembers login and participating clients | Does not delete application data or all issued tokens |
| Client session | Application-linked state within a session | Does not automatically delete cached claim copies at the client |
| Access token | Carries permissions/claims for recipients within validity | Expiration does not remove the token string from logs/caches/backups |
| Refresh token | Permits obtaining new tokens per policy | Not a full copy of user data |
| Offline access | Permits access per granted offline lifecycle | Does not automatically end on browser logout |
| User/admin events | Activity history serving selected purposes | Does not automatically expire with session timeout |

Keycloak administration docs describe sessions, timeouts, and offline access in the [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/). Review client-level overrides as well as realm settings, not just a single SSO timeout number.

### 3.2. Do Not Assume Sessions Live Only in Memory

Keycloak versions and features differ in how state is stored. Current guidance describes user sessions as persisted by default, along with modes and changes by release. See [Keycloak: Configuring distributed caches](https://www.keycloak.org/server/caching).

Therefore, restarting the cluster is not a procedure for deleting sessions or private data. Nor should data be assumed gone merely because one node's cache lacks an entry.

The data map must document which state lives in databases, caches, clients, and external sources under the deployed configuration.

### 3.3. Logout Does Not Mean Revoking All Access Tokens

An API verifying JWTs locally may continue accepting unexpired access tokens unless an additional revocation mechanism is integrated. Logging out at Keycloak also does not automatically erase application profiles.

Keycloak notes that signing out all active sessions does not automatically revoke valid access tokens across all client types. Verify actual logout/revocation mechanics for each relying party; see [Keycloak: Managing user sessions](https://www.keycloak.org/docs/latest/server_admin/).

For access termination requests or account incidents, plan session termination, refresh/offline access handling, and API access token validity separately. For data erasure requests, also address stored data and copies.

## 4. Minimize Data Shared via Tokens and Protocols

### 4.1. Include Only Necessary Claims for the Right Client

Example:

| Client | Data Likely Needed | Data to Question Why It Must Receive |
|---|---|---|
| Learner portal | Subject, display name, locale | Internal HR ID or support notes |
| Course API | Subject, permissions, and managed tenant | Home address or detailed contact info |
| Reporting system | Appropriate identifier and task permissions | All groups and all profile attributes |
| Backoffice | Data matching administrative functions | Credentials and out-of-scope tenant data |

Protocol mappers and client scopes must be inventoried. A default scope attached to every client can broadcast data more widely than intended. Never use an "export all attributes" mapper by default to support new applications.

### 4.2. Signed JWTs Are Not Encrypted Data by Default

A signed token can still be read by anyone holding it, depending on the format/protection in use. Never place data in claims expecting confidentiality just because the string looks unreadable.

Every time a token is sent to an application, its data may be copied into that application's sessions, logs, or analytics stores. Minimizing claims at the source limits future copies, though it does not retroactively purge copies already issued.

### 4.3. User Profile Permissions Do Not Replace Export Policies

Hiding an attribute from the profile screen does not guarantee its absence from tokens, UserInfo, or SAML assertions. Check profile management permissions and data-exporting mappers separately.

Conversely, letting users view an attribute does not mean they may edit it. Permission-affecting values such as tenant, employee status, or entitlements require trusted authoritative sources, even if displayed so users understand their account.

## 5. Retention: Schedule Each Data Layer

### 5.1. A Retention Table Needs More Than Day Counts

| Data Group | Purpose | Clock Start Point | Action at Expiration | Owner |
|---|---|---|---|---|
| Active sessions | Maintain valid logins | Per idle/max and client policy | End session via supported mechanism | Identity team |
| Offline grants | Long-lived delegated tasks | Per grant lifecycle and activity | Revoke/expire per policy | Identity + client teams |
| User events | Security detection and investigation | Event timestamp | Delete/expire per policy | Security team |
| Admin events | Administrative accountability | Action timestamp | Handle per schedule/approved exception | Operations team |
| Logs/SIEM | Observability and investigation | Collection timestamp | Delete/de-identify per purpose | Log-receiving unit |
| Temporary exports | Request handling or migration | Upon job creation/completion | Destroy temporary copies on schedule | Executor |
| Backups | Incident recovery | Backup point | Expire and destroy per lifecycle | Database/backup team |

Retention periods must have rationale and enforceability. No single default fits every system or every data type.

### 5.2. Event Expiration Does Not Manage All Copies

Keycloak lets you configure user event storage, event types, and retention durations. Operational guidance resides in [Keycloak: Auditing user events](https://www.keycloak.org/docs/latest/server_admin/).

Keycloak expiration settings do not automatically apply to proxy logs, outbound event listeners, SIEMs, or database backups. If admin event representations are enabled, evaluate what profile data may appear inside their payloads.

Never wipe all realm events to fulfill one person's request before determining scope and retention obligations. Overly broad deletion can destroy necessary evidence concerning other subjects.

### 5.3. Retention Needs Verification and Exceptions

Verify that cleanup jobs actually run and old data does not linger in active systems outside policy. Data retained under an authoritative decision needs clear scope, accountable owner, and review schedule.

Keeping data indefinitely "in case we need it later" is not a clear purpose model. Deleting everything indiscriminately can also violate investigative needs or valid retention obligations. Design should reflect deliberate policy rather than letting disk capacity dictate data lifecycles.

## 6. Receiving User Data Requests

### 6.1. Verify Identity with Minimal Data

A data access request can become an information-theft vector if based solely on a claimed email address. Verify the requester and appropriate authority while avoiding collecting unnecessary extra documents.

In multi-tenant platforms, identify the exact realm/issuer and account identifier. Emails or names can change, collide, or be recycled. Keep internal correlation keys context-bound; never search and delete every account matching an email string.

### 6.2. Classify Requests

| Request Type | Technical Questions |
|---|---|
| Access/data copy | Where does this person's data reside, and is another person's data mixed in? |
| Rectification/update | Which source is authoritative; will LDAP/IdP overwrite it? |
| Erasure | Which scope is erased, which has retention grounds, and how is access handled? |
| Restriction/stop one purpose | Can processing for that purpose be separated from login functionality? |
| Withdraw consent/delegation | Which consents/grants, clients, and external data need coordination? |
| Data portability if applicable | Which format, scope, and conditions have been defined? |

Do not assume every case shares the same rights, deadlines, or verification rules. Technical execution must follow decisions established by policy owners.

### 6.3. Auditable Progress Tracking

A request record should include:

```text
Request ID, request type, and confirmed scope
Verification method and outcome, without storing excess credentials
Realm/issuer and subject identifier
Involved systems/stores and owners
Processing decision or authoritative exception
Actions taken, outcomes, and errors needing follow-up
Evidence of scoped delivery/erasure/restriction
Completion timestamp and schedule for remaining copies
```

Request records also contain personal data. They require separate access controls and retention, rather than becoming a second permanent identity store.

## 7. Delivering Data Without Accidentally Exporting Secrets

### 7.1. Never Use Raw Exports as the Default Response Package

Realm exports, Admin API responses, database dumps, and logs serve different purposes. They may contain client configurations, other people's data, or sensitive material outside request scope.

Assemble a data package matching the approved scope, containing required fields and clear explanations. Avoid accidentally sending password hashes, OTP seeds, recovery secrets, active tokens, or private keys in a technical export.

If credentials must be described, metadata such as method type, label, or timestamp may serve a specific purpose without exposing authentication secrets. Exact scope must be defined in procedure rather than letting operators dump entire rows.

### 7.2. Protect Delivery Channels and Temporary Copies

- Only authorized personnel may generate and download the data package.
- Verify the recipient before delivery.
- Use an appropriately protected channel, access expiration, and download controls if design requires.
- Never send bearer tokens or admin links as the data access mechanism.
- Destroy temporary files, working copies, and ticket copies on schedule.

Do not place the data package into logs to prove delivery. Keep safe metadata and correlation IDs for audit.

### 7.3. Exports Do Not Cover Every State

Keycloak documentation notes limitations of realm import/export; certain data such as events and persisted sessions are not exported through that mechanism. See [Importing and exporting realms](https://www.keycloak.org/server/importExport).

Thus, having a realm JSON file does not prove all of a person's data was collected; nor does it prove backup/restore covers every state. Privacy workflows must rely on the data map, not just one artifact type.

## 8. Rectifying Data Must Follow the Authoritative Source

### 8.1. Local Accounts

For local data, use supported functions and least privilege. Identifier/contact fields may require re-verification or affect login/account linking; do not treat changing an email as equivalent to changing a display name.

Check protocol mappers, client caches, and when application data refreshes. Previously issued tokens holding old values do not update themselves after a profile edit.

### 8.2. LDAP and External IdPs

If LDAP or an IdP is authoritative, local edits may be overwritten at the next sync or login. A field read-only in Keycloak may still be editable by another principal at the source.

Document where changes are executed, which stores are replicas, and how to verify post-sync. Do not report a fix complete merely because an Admin Console page displays the new value for a few minutes.

### 8.3. Prevent Unintended Privilege Creation

Data rectification requests must not allow users to alter their own tenant, roles, or privilege status. Values may be displayed and feedback accepted, but changes require confirmation by the authoritative source.

A backend supporting profile updates must never forward arbitrary user JSON to the Admin API via a broad-privilege service account. Enforce allowlists and validate targets/actions per request type.

## 9. Erasing or Restricting Data Is a Multi-System Workflow

### 9.1. Do Not Equate Disable, Logout, and Delete

| Action | Primary Purpose | What It Does Not Automatically Prove |
|---|---|---|
| Disable account | Blocks certain login paths per policy | Data deleted or old tokens immediately rejected by all APIs |
| Logout/revoke sessions | Ends sessions/grants within mechanism scope | Profiles/logs/backups deleted |
| Delete account via supported function | Handles user object per provider and version | Source/application/SIEM/backup data handled |
| De-identify | Reduces linkability within designed scope | Automatically achieves irreversible anonymization |

Never edit/delete internal tables directly as a routine processing path. Doing so can bypass providers, caches, data relationships, and audits.

### 9.2. Reference Processing Order

1. Confirm subject, scope, erasure/restriction decision, and data retained with justification.
2. Coordinate with the identity source to avoid re-creation or unintended ongoing grants.
3. Handle sessions, refresh/offline access, and access privileges as required.
4. Execute the action in Keycloak using supported mechanisms with appropriate permissions and auditing.
5. Coordinate application data, logs, SIEM, exports, and external systems within scope.
6. Apply schedules/measures for backups and retained data.
7. Verify results, test re-sync/re-login per design, and record remaining items.

This is a technical framework, not a rigid universal sequence. Some systems need to hold a minimal mapping during orchestration to locate the requester's records; protect that mapping and dispose of it per policy.

### 9.3. Prevent Accounts from Reappearing via Federation

If an LDAP/IdP account stays active and provisioning keeps recreating it, local deletion may only be temporary. The next sync or login can create a fresh representation.

Conversely, deleting a federated user via Keycloak may depend on the provider, mode, and permissions. Do not assume it always deletes only locally or always deletes at the source. Test with a dedicated test account and consult docs for the deployed integration.

Agree on a unified lifecycle decision across parties: stop provisioning, revoke access, or handle source records within permitted scope. Avoid creating a blocklist holding excess personal data indefinitely without clear purpose/expiration.

### 9.4. Business Data with Foreign-Key References

Applications may reference subjects in courses, comments, certificates, or transactions. Deleting a Keycloak user does not automatically dictate whether each business record is deleted, de-identified, or retained.

Business and privacy owners must define handling rules, preserving integrity and limiting access. Never reassign a former user's content to a new person merely because an email address was reused.

## 10. Logs, Backups, and Data Resurrection Risks

### 10.1. Log-Receiving Systems Have Separate Responsibilities

If Keycloak forwards events to a SIEM, a deletion request in Keycloak does not automatically invoke deletion in the SIEM. Similarly, reverse proxies may log IPs/URLs and applications may log claims.

Maintain a list of recipients, protected correlation keys, and policy-compliant handling per store. Never let an event listener become an unintended full-profile export channel.

### 10.2. Backups Are Not Normal Active Datastores

For backups, define expiration policies, access restrictions, restore conditions, and how completed requests are handled prior to restoration. Never promise "deleted from all backups" if in reality only rows in the active database were deleted.

If backups must be retained for an approved period, clearly document scope and safeguards preventing reuse for other purposes. Legal/policy decisions require proper authority, not backup utilities deciding unilaterally.

### 10.3. Restores Can Revive Processed Data

Suppose a request completes today, and tomorrow last week's snapshot is restored. Old accounts, sessions, or data may return via backup contents.

Restore runbooks need a step reconciling active lifecycle/privacy decisions and re-applying processing before opening service per design. That reconciliation list must itself be minimal, access-controlled, and time-bound—not a permanent archive of everyone who ever requested deletion.

Rehearse with synthetic data: create an account, run the workflow, restore an older backup in an isolated environment, and verify the reappearance-prevention step works.

## 11. Authorization and Observability

### 11.1. Grant Only Needed Data Access

Support staff may need to view account or session status, without needing all attributes or impersonation capability. Privacy processing tasks need sufficient scoped permissions and auditing, avoiding system-wide admin credentials for every step.

In multi-tenant setups, verify actors cannot read or process another tenant's data. A user ID in a request does not prove the actor is authorized to act on that subject.

### 11.2. Useful Metrics Without Building Excessive Tracking

Track:

- Open/completed requests by category and processing duration.
- Cleanup/retention job successes and failures.
- Age of temporary exports and overdue counts.
- Reconciled datastore scope and pending steps.
- Restore drills and lifecycle re-application outcomes.

Never use emails, tokens, or personal data as metric labels. Do not copy full profiles onto dashboards just to know a request finished.

## 12. Privacy Acceptance Matrix

Use controlled test accounts and data. Never delete real user accounts merely to prove the workflow.

| Test | Required Evidence |
|---|---|
| Map a local account | Locate exact profile, sessions, involved clients, and event stores |
| Federated account | Identify source, local record, mappers, and re-provision risk |
| Collect data copy | Accurate subject, no mixed third-party data or auth secrets |
| Rectify local/source data | After login and sync, values match authoritative source |
| Logout/revoke | Understand access token and offline access limits per client |
| Erase/restrict | Active system and applications handle within scope |
| Minimal tokens/claims | Each client receives only required data |
| Event/log retention | Expired data handled across all stores, not just Keycloak |
| Multi-tenant | Actor A cannot access or process Tenant B users out of authority |
| Temporary exports | Delivery channel, download rights, and scheduled destruction work |
| Old backup restore | Does not reopen accounts/data violating active decisions |
| Retained data cases | Clear decision, access scope, and review schedule |

A passing test requires comparing before/after states and actual permissions. A "user deleted" message does not replace results in connected systems.

## 13. Case Study Exercise

A learner requests data handling under the organization's privacy workflow. The system uses LDAP, Keycloak, a portal, and a SIEM. An operator deletes the user in Keycloak and marks it complete. However:

- The source account remains provisioned.
- The portal retains the profile and tokens in its sessions.
- The SIEM retains events under its own policy.
- An export file sits in a shared folder.
- Last week's backup still holds the account and old states.

**Task:** Point out what remains undefined and propose an evidence-backed workflow.

**Analysis approach:**

1. First confirm which data types the handling decision covers, which have retention grounds, and system scope. Do not assume all learning records must be deleted or all must be kept.
2. Coordinate with LDAP/provisioning so the account does not reappear unintentionally. Check provider behavior before acting at the source.
3. Handle sessions/tokens/grants as needed, while coordinating with the portal on business data and cached claim copies.
4. Submit appropriate requests to SIEM/log owners per policy, and handle export files and shared storage.
5. Document schedules and safeguards for backups, adding reconciliation into restore runbooks.
6. Test with representative test data and store outcome metadata without keeping excess profiles inside tickets.

An inventory record template for a dataset:

```text
Data name and purpose:
Authoritative source:
Active storage / cache / log / backup locations:
Correlation identifier and issuer/realm/tenant scope:
Who may view, edit, export, and process:
Clients/systems receiving copies:
Related session/token lifecycles:
Retention period and clock-start event:
Request handling and authoritative exceptions:
Safeguards against unintended re-creation or resurrection:
Test evidence and owner:
```

Managing privacy in an identity system requires tracking **data**, **access permissions**, and **copies over time**. Keycloak provides profile and session management features, while a complete workflow connects them to identity sources, applications, logs, and recovery across the entire system.