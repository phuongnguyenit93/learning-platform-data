# Storing passwords in spreadsheets

## 1. Why is this a PAM anti-pattern?

A spreadsheet with columns like `System`, `Username`, `Password`, and `Owner` often starts as a convenient solution: the operations team needs to know where administrative passwords live and who can use them. As the number of systems grows, the file moves into shared folders, gets sent to vendors, gets downloaded to laptops, or gets attached to handover documents. From a tracking tool, it becomes a credential store lacking the full controls of a dedicated secrets vault.

In Privileged Access Management (PAM), the issue is not merely preventing outsiders from opening the file. Organizations must also control who can use a credential, on which resource, during what time window, with what permissions, and retain evidence of that usage. A spreadsheet holding passwords struggles to satisfy these requirements simultaneously, especially for administrative accounts, service accounts, and sensitive infrastructure.

The anti-pattern occurs when an organization uses a spreadsheet as a storage or distribution source for secrets, even if the file is password-protected, hosted on a collaboration platform with access controls, or shared only within an internal team. File-level protections have value, yet they do not turn a spreadsheet into a credential lifecycle management system.

After this lesson, you will be able to:

- Identify credential sprawl paths originating from a seemingly tightly managed spreadsheet.
- Distinguish an account inventory sheet from a secrets store.
- Choose appropriate access methods for administrators, applications, and emergency situations.
- Plan the migration of credentials into a vault and replacement of credentials that previously appeared in spreadsheets.
- Define evidence showing which risks the migration closed and which exceptions remain.

## 2. A typical scenario

An enterprise's operations team uses a file named `Infrastructure-Accounts.xlsx` for account handovers. The file holds database administrator passwords, network device management accounts, a service account running nightly jobs, and a rescue account. Initially, only three people had access. After several deployment cycles, the file also appears in handover emails, laptop sync folders, and documentation packages sent to partners.

When an engineer leaves the company, the team revokes access to the original folder. However, no one knows whether the engineer had already downloaded the file. The operations team also does not know which passwords are used elsewhere, and a legacy application still depends on a password in the sheet. Fearing disruption, the team leaves those credentials unchanged.

This scenario contains several distinct issues:

| Observation | Actual risk | What PAM needs to control |
|---|---|---|
| Multiple people read the same admin password | Hard to attribute actions to individuals | Individual identity, controlled authorization, session correlation |
| Entire file can be downloaded or sent | Secrets escape the control boundary of the original file | Restrict disclosure and reduce the need to view passwords |
| Unclear which applications use the account | Rotation easily causes outages | Dependency inventory, testing, and coordinated credential replacement |
| File access revoked after staff departure | Existing copies still persist | Invalidate old credential values and handle related sessions |
| Rescue account stored in the same sheet | File compromise can also expose the recovery path | Dedicated break-glass mechanism, protected and rehearsed |

Lack of evidence of unauthorized access does not prove credentials are safe. Conversely, discovering a spreadsheet containing passwords does not by itself prove an intrusion occurred. Access reach, copy paths, and usage trails must be evaluated to decide on appropriate remediation.

## 3. What counts as a credential besides passwords?

The review scope should not stop at cells labeled `Password`. Any value capable of directly authenticating or restoring access must be treated as a secret:

- Passwords for operating system, database, network device, or application admin accounts.
- Passwords for service accounts, batch job accounts, and integration accounts.
- API keys, access tokens, refresh tokens, or connection strings with embedded credentials.
- Private keys, passphrases protecting private keys, and certain signing keys with sensitive privileges.
- Recovery codes, MFA backup codes, and seeds used to configure authenticator generators.
- Credentials for the vault itself, emergency accounts, or accounts used to recover the PAM system.

Usernames, system names, management addresses, and reference paths are usually not authentication secrets like passwords. Even so, they can still be sensitive internal information and must be classified with restricted sharing. An inventory sheet without passwords does not mean that sheet is safe to make public.

A URL can also contain access tokens or signatures. Therefore, use only resource identifiers or reference IDs stripped of authentication data; do not assume every `Link` column is safe.

## 4. Mechanisms that make spreadsheets risky

### 4.1. File read access means knowing multiple secrets

In many password sheets, a person only needs the credential for one system but must read the entire workbook. Files can split sheets or restrict certain ranges, yet the platform's actual enforcement capabilities must be evaluated rather than assuming display boundaries equal security boundaries.

For PAM, the unit of authorization should align closely with job needs: one person, one role, one resource, one operation, and one time window. If reading a spreadsheet exposes an entire set of credentials, access scope typically exceeds that need.

Least privilege applies not only to permissions on the target system. It also applies to permissions to retrieve, view, export, and manage secrets in storage.

### 4.2. Copies exist independently of the original's permissions

Once someone knows a password, revoking their access to the spreadsheet does not make them forget it. Downloads, screenshots, clipboard history, emails, or synced copies can exist outside the original file's management boundary.

This spread can be pictured as follows:

```text
Original spreadsheet
  ├─ local download on personal device
  ├─ attachment in handover email
  ├─ copy in project folder
  └─ archive or version history

Revoking access to original ≠ invalidating credentials in all copies
```

This is why a migration plan must include replacing or invalidating old credentials. Simply moving the exact same password from a spreadsheet into a vault does not strip old copies of their value.

### 4.3. File-read logs are not account-usage logs

A collaboration platform may record open, download, edit, or share events depending on product capabilities and configuration. Those events help investigations, yet are generally insufficient to conclude who used a specific credential on a target system.

Even vault checkout logs do not by themselves prove all subsequent user actions. Evidence must combine individual identity, request and grant events, access sessions, target system logs, timestamps, and correlation identifiers.

For shared accounts, never promise that simply putting the password in a vault achieves full accountability. If the target system supports individual identities or short-lived access mechanisms, consider using them. If a shared account must remain, design brokering, concurrency controls, and session evidence appropriate to the environment's capabilities.

### 4.4. Rotation becomes editing a cell

Changing a value in a spreadsheet does not mean the password on the target system was changed. Changing a password on the target system does not guarantee dependent applications received the new value. When these two steps are done manually and separately, the sheet can contain stale credentials or ones still used elsewhere.

Reliable rotation requires knowing where an account is used, who owns it, how dependencies update, how to verify the new credential works, and how to confirm the old credential no longer functions. For environments allowing multiple valid credentials during a transition window, the overlap period and retirement of old values must be controlled.

### 4.5. A single exposure can affect multiple systems

A file centralizing passwords across an environment increases the blast radius upon unauthorized access. Risk grows further if passwords are reused, accounts carry broad privileges, or credentials from multiple environments sit together.

A vault is also a centralized component needing strict protection. The benefits of a vault do not come from its name, but from its authorization design, key protection, access controls, monitoring, resilience, and issuance mechanisms. An overly permissive vault can recreate the spreadsheet problem under a different interface.

## 5. Why temporary fixes fail to solve enough?

| Commonly applied workaround | Potential value | Remaining risk |
|---|---|---|
| Password-protecting the file to open | Can protect file contents when using strong encryption | Authorized readers still see and copy credentials; file password itself must be managed |
| Locking cells or protecting sheets | Limits certain editing operations | Must not be treated as content security equivalent to encryption or secret-level authorization |
| Hiding sheets or password columns | Reduces accidental display in some situations | Not appearing in the UI does not prove it cannot be extracted |
| Sharing only with the operations team | Reduces initial readers | The team may have overly broad access; copies and known credentials remain |
| Splitting a password across two files | Adds a step to assemble the secret | Increases manual handling; both files can reach the same person; no PAM lifecycle |
| Renaming columns or inventing custom encoding | May casually obscure readability | Provides no reliable cryptographic protection; hard to audit and maintain |
| Moving the file to storage with encryption at rest | Protects against certain storage-layer access | Does not prevent authorized users from reading or exporting values |
| Adding MFA to the platform hosting the sheet | Reduces some platform account takeover risks | Does not enforce MFA on direct logins to target systems using those credentials |

Do not conclude that all spreadsheets lack encryption or all platforms lack audit logs. The accurate conclusion is that document protection features do not automatically satisfy secret management and privileged usage control requirements.

An interim measure can reduce exposure during transition. It needs an owner, scope, end date, and retirement plan; it must not become an excuse to keep a password store indefinitely.

## 6. Target design: separating inventory from secrets

### 6.1. Spreadsheets used only for allowable metadata

An inventory sheet can support tracking coverage, owners, onboarding status, and exceptions. It should hold reference IDs to managed objects instead of secret values.

Illustrative example:

```csv
asset_id,environment,account_ref,owner_team,secret_ref,access_method,review_state
DB-017,production,acct-db-maint,DataOps,secretref-017,brokered-session,reviewed
APP-024,staging,svc-reporting,AppOps,secretref-024,workload-identity,pending
NET-008,production,acct-net-emergency,NetOps,secretref-008,break-glass,reviewed
```

These identifiers are dummy data. `secret_ref` is purely a reference, containing no access token, password, or self-authorizing URL. Anyone holding the inventory sheet must still authenticate and be separately authorized when requesting a secret or access session.

Depending on the environment, the inventory sheet can add account owner, privilege tier, dependencies, rotation policy, last verification date, and exception ID. These fields support operations, yet the sheet should not become a duplicate of sensitive configuration beyond need.

### 6.2. For administrators: prefer scoped and time-bound privileges

A target access flow may include:

1. The user authenticates with an individual identity and satisfies the environment's authentication requirements.
2. The system evaluates resource, role, business justification, time window, and authorization conditions.
3. If approval is required, an authorized approver approves the specific request.
4. PAM grants privileges or creates an access session with appropriate scope; JIT/JEA can be used where supported by the environment.
5. Authorization, session, and related activities are recorded per policy.
6. Upon expiration, privileges are revoked or access capability terminated, and actual outcomes verified.

Just-in-Time (JIT) limits how long privileges exist. Just Enough Administration (JEA) limits the administrative scope permitted using the environment's mechanisms. These two goals complement each other; privileges lasting ten minutes that allow doing anything can still be too broad.

If PAM supports brokered connections without disclosing passwords to users, fewer people learn secrets. However, a broker does not automatically make every action inside the session safe. Appropriate target system permissions, controls over non-brokered access paths, and purposeful monitoring are still required.

### 6.3. For service accounts: change how workloads receive secrets

Applications should not open a spreadsheet or receive passwords via email to connect to infrastructure. Design options can include workload identities, short-lived credentials, or fetching secrets from a vault using a dedicated identity.

The conceptual flow below is not a specific product's API:

```text
workload_identity = authenticate_workload()
access_context = authorize(workload_identity, resource_ref, required_scope)
lease = obtain_short_lived_credential(access_context)
connection = connect_to_target(lease.credential)
perform_allowed_operation(connection)
close(connection)
finish_lease_according_to_policy(lease)
```

Applications should only receive credentials needed for their tasks. Never write credentials to logs, error messages, telemetry, or temporary files. Avoiding spreadsheets is pointless if secrets appear in deployment logs instead.

Not every system supports dynamic credentials or workload identities. If static passwords remain necessary, they still need owners, minimal scope, controlled retrieval, dependency management, and proper rotation. Credentials used by an application to reach the vault must also be protected; avoid simply turning a target system's password into a bootstrap password shared elsewhere.

### 6.4. For break-glass: design a separate recovery path

Emergency accounts must work in defined scenarios, including certain cases where identity or PAM infrastructure is unavailable. That does not mean storing rescue passwords in a shared spreadsheet.

Break-glass mechanisms must specify who can activate them, conditions for use, how credentials are retrieved, where evidence is stored, how notifications fire when monitoring recovers, and post-use credential replacement. Fallback mechanisms must be protected by dedicated design and rehearsed periodically.

Avoid circular dependencies: if the vault recovery path can only be fetched from the broken vault itself, recoverability is unresolved. Conversely, a rescue copy anyone can download opens a control bypass path.

## 7. Controlled migration process

### Step 1 — Contain the source and stop further sprawl

Identify the original file, owner, sharing permissions, recipients or groups, known exports, and channels used for handover. Narrow sharing permissions where appropriate and stop adding new credentials to the sheet.

During review, do not create another consolidated spreadsheet holding all passwords. Reports only need credential IDs, source locations, remediation status, and responsible owners. If investigation is needed, preserve evidence following organizational procedures; do not paste secret values into tickets.

### Step 2 — Inventory accounts and dependencies

For each credential, verify at least:

- Which system and environment the account belongs to, and whether it is active or retired.
- Who owns the account and who is accountable for dependent applications or services.
- What privileges the account holds, and whether rights can be reduced or replaced with another identity.
- Which direct users, applications, scripts, scheduled jobs, or tools use it.
- Capabilities for credential replacement, session revocation, testing, and connection recovery on failure.
- Whether the credential is reused elsewhere or linked to related secrets requiring simultaneous replacement.

There is no need to collect passwords into inventory documentation to answer these questions. If an owner or dependency is not yet identified, explicitly mark it as unknown and assign someone to resolve it.

### Step 3 — Prioritize by blast radius

Factors such as high privilege, internet exposure, sharing outside the team, reused passwords, and lack of logs can raise priority. Accounts showing signs of unauthorized usage must follow the organization's incident response process rather than waiting for the entire migration project to finish.

Avoid applying a rigid sequence across every environment. A service account may need coordinated change windows to avoid disrupting critical systems; such coordination must have an accountable person and specific deadline.

### Step 4 — Onboard target access methods

Create secret objects or access methods in the chosen system, configure owners, authorization, retrieval policies, and monitoring. Verify authorized users can perform required tasks and unauthorized users are denied.

For administrators, test individual identities, PAM access paths, and restricting direct logins where part of the design. For applications, test secret retrieval and error handling without leaking secrets. For break-glass, test emergency procedures against approved scenarios.

### Step 5 — Replace credentials that appeared in spreadsheets

Onboarding only prepares the new management location. Passwords must be changed, keys/tokens revoked, or equivalent secrets reissued as supported by target systems. Confirm new credentials work and old values are no longer accepted within the target scope.

For a service account, a change plan might include:

1. Verify all known consumers and the change window.
2. Prepare the new credential or credential-issuance mechanism.
3. Update consumers according to platform capabilities, controlling any overlap window with multiple valid credentials if supported.
4. Run connectivity and representative task checks.
5. Invalidate the old credential and confirm no consumer still needs it.
6. Monitor authentication failures and anomalous behavior post-cutover.

Do not reuse a password considered exposed to roll back for convenience. Recovery plans should rely on another controlled credential or other prepared recovery mechanisms. For systems supporting only one password at a time, coordinate updates and plan downtime realistically.

### Step 6 — Handle lingering sessions and permissions

Changing a password does not guarantee all active sessions, cookies, tickets, tokens, or derived credentials automatically become invalid. Behavior depends on the target system and authentication type.

Assess what sessions or tokens were created from the old credential, then revoke or terminate them per system features and remediation scope. Record what was invalidated, what is awaiting expiration, and controls in place during that interval.

### Step 7 — Remove the spreadsheet's role as a secrets store

Once old credentials are handled, remove secret values from distribution locations. Review version history, exports, attachments, and known copies per administrative permissions, retention requirements, and organizational procedures.

Do not unilaterally delete logs, evidence, or required backups just to clean metrics. If an archive cannot be deleted immediately due to policy, restrict access, protect it, and log a remediation deadline. Replaced or revoked credentials reduce the exploitation value of archived data, yet do not render those documents non-sensitive.

Keep a metadata sheet if operationally useful, using reference IDs and owners. Update handover docs so newcomers use PAM workflows, preventing password spreadsheets from reappearing a few months later.

## 8. What evidence shows the migration met its goal?

Counting rows moved into a vault reflects only part of progress. Each credential needs evidence suited to its usage pattern:

| Criterion | Usable evidence | Pitfall to avoid |
|---|---|---|
| Has owner and known purpose | Account ID, owning team, confirmed dependencies | Treating the last file editor's name as the default owner |
| Has controlled access path | Allow/deny test results, reconciled access configs | Only proving a vault admin can retrieve the password |
| Old value invalidated | Replacement/revocation events and safe auth tests | Putting old and new passwords in evidence screenshots |
| Consumers work post-cutover | Task checks, connectivity, and auth error monitoring | Testing only manual login while ignoring batch jobs |
| Traceability exists | Links across request, user/workload, session, target event | Equating file-open logs with admin action logs |
| Proper recovery exists | Drill results and clear handling responsibilities | Keeping a password spreadsheet as a hidden rescue plan |

A secret-free migration record might just contain these fields:

```yaml
credential_ref: cred-mig-017
owner_team: DataOps
source_ref: legacy-register-01
target_ref: secretref-017
access_test_ref: evidence-access-017
old_credential_invalidation_ref: evidence-revoke-017
consumer_validation_ref: evidence-consumer-017
session_review_ref: evidence-session-017
exception_ref: null
```

This is an example record structure, not a runnable product configuration. Evidence IDs reference an access-controlled evidence store; they do not contain credentials.

## 9. Handling discovery of a widely shared file

Suppose a spreadsheet holding admin accounts was sent to multiple parties outside the intended scope. Coordinated actions may include containing sharing paths, identifying affected credentials, preserving trails, replacing or revoking credentials, and reviewing target system activity.

Assess by credential type and blast radius rather than merely asking whether the file was deleted. If one password serves multiple accounts, fixing one row is insufficient. If sessions or tokens were already issued, inspect them separately.

During the investigation:

- Use account identifiers and reference IDs in communications; never paste secrets into chat or tickets.
- Collect access, download, or sharing logs from the file platform if available, then correlate with authentication and target activity logs.
- Determine the window during which credentials were accessible and remained valid.
- Document known copies, observation limits, and what cannot be proved.
- Coordinate with owners to maintain or restore services using controlled credentials.

A file-download event indicates further investigation is needed, not automatic proof the downloader used every credential. Likewise, the absence of a download event may result from logging or retention limits; do not infer with certainty that no copy exists.

## 10. Exceptions must have clear boundaries

A legacy system may not yet integrate with PAM, or application changes may take time. Valid exceptions must specify exactly what cannot yet be done and how risk is controlled in the meantime.

An exception record should state the resource, account, technical reason, owner, risk acceptor, mitigating controls, expiration, and closure plan. If a static password can be placed in a vault even without brokering or automatic rotation, evaluate that option rather than using lack of automation to justify keeping passwords in spreadsheets.

Do not turn exceptions into an `Approved = Yes` column that lives forever. Upon expiration, re-evaluate dependencies and integration capability, then complete migration or record a new decision under proper authority.

For one-time credential exchange in special procedures, choose an organization-approved delivery channel, limit recipients, and set a validity window. Do not assume a link's auto-expiry makes recipients forget a password they already viewed. Track credentials after disclosure and replace them when appropriate.

## 11. Metrics to detect anti-pattern recurrence

Metrics should indicate remaining risk rather than merely counting deleted files:

- Percentage of privileged accounts with confirmed owners and dependencies across the inventoried scope.
- Percentage of credentials previously in spreadsheets with evidenced replacement or revocation.
- Number of open exceptions, overdue exceptions, and sensitivity of related resources.
- Number of newly discovered locations holding secrets, plus time from detection to containment and remediation.
- Percentage of privileged access paths controlled per chosen design.
- Pass rate of break-glass tests and credential recovery tests.

Define denominators and scope for each metric. `100% onboarded to vault` on an incomplete inventory does not prove all accounts were found. Discovery efforts must respect access boundaries, avoid putting secrets into reports, and protect findings.

## 12. Practical exercise

You receive a sheet with three rows:

| Row | Intended use | Known status |
|---|---|---|
| A | Production database admin account | Four admins and one partner previously had read access to the file |
| B | Service account running nightly reports | Has an owner; not all dependent scheduled jobs are known |
| C | Rescue account for the PAM system | Password stored in the same sheet; identity outage never rehearsed |

For each row, propose: target access method, dependencies to clarify, how to invalidate the old credential, and completion evidence.

Reference approach:

- Row A: adopt individual identities and access via PAM with appropriate scope and duration; review partner access; replace the old password, evaluate active sessions, and store evidence correlating authorization with target sessions.
- Row B: inventory scheduled jobs and consumers before changing anything; design how the workload receives credentials; coordinate rotation, test reporting jobs, and confirm the old credential is invalidated.
- Row C: design an emergency path that works under defined scenarios; avoid circular dependencies on the system being recovered; protect the rescue credential via a dedicated mechanism, rehearse it, and re-verify after use.

In all three cases, moving existing values into a vault and deleting the password column still misses handling the old values. Conversely, changing passwords immediately without knowing dependencies can cause unnecessary outages. Execution must combine exposure control, system understanding, and outcome verification.

## 13. Key takeaways

Spreadsheets are suitable for recording allowable metadata, tracking owners, dependencies, and onboarding progress. When they hold usable passwords, keys, or tokens, they act as secrets stores with severe gaps in distribution, revocation, and traceability.

The destination of migration is a controlled credential lifecycle: clear identities, sufficient-only permissions, proper duration, managed retrieval, verifiable rotation or revocation, resilience, and usage evidence. A vault is one component supporting that lifecycle and must be configured and operated properly.

Key risk-closure milestones are that previously exposed credentials no longer hold usable value, consumers operate via controlled paths, and lingering sessions or rights have been assessed. Removing passwords from spreadsheets must go hand in hand with updating handover processes so the anti-pattern does not reappear.
