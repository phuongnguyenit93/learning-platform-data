# Static service credential

## Lesson objective

After this lesson, you can:

- Distinguish a service account, a static credential, and the access permissions granted to the account.
- Identify risks of long-lived passwords, API keys, and private keys used in applications.
- Design inventory, storage, distribution, and monitoring for static credentials within PAM scope.
- Build rotation workflows suited to applications with one or multiple simultaneously valid credentials.
- Determine the evidence needed before concluding that an old credential has been eliminated from use.

## 1. What is a static service credential?

A **static service credential** is authentication material for a service that is issued and reused across many runs or requests, rather than generated freshly per session or short-lived job.

Examples:

- A database account password used by an application to connect.
- An API key for an integration system.
- A client secret used by a service to request tokens.
- An SSH private key of a synchronization process.
- A private key and certificate used to authenticate a service.

The word “static” emphasizes how the credential is provisioned and reused. It does not mean the credential cannot change or never expires. A three-month client secret can still be a static credential if the application reuses that same value throughout that period.

In PAM, static credentials require special management when they allow access to sensitive resources, perform administrative operations, or open paths to higher privileges. A password used purely automatically can still carry privileges equivalent to a human administrator account.

### 1.1. Separate three concepts: identity, credential, and permission

Suppose a reporting application uses the `svc_report_reader` account to read data.

| Component | Example | Role |
|---|---|---|
| Service identity | `svc_report_reader` | Principal recognized by the target system |
| Credential | Password or key used to authenticate | Proof to verify identity |
| Permission | Read certain report views | Limits actions the principal is permitted to perform |
| Consumer | Report generation process | Component using the credential |
| Owner | Team accountable for the service | Decides need, coordinates operations, and handles incidents |

Changing the password does not automatically reduce the account's permissions. Reducing permissions also does not automatically invalidate every copy of the credential already taken. Deleting a copy from a configuration repo does not automatically change the credential accepted by the target system.

To manage properly, all three layers must be tracked: identity, credential, and permissions.

### 1.2. Not all data accompanying a credential is secret

Account names, API key IDs, secret reference paths, and public keys are usually not authentication secrets. However, they may still be internal information requiring restricted disclosure.

Passwords, API key values, client secrets, and private keys must be protected as secrets. With asymmetric key authentication, the private key is what requires confidentiality; the public key is used for verification.

A public certificate does not need the same protection as a private key. Even so, the certificate still being valid does not prove the corresponding private key has not been compromised or replaced.

## 2. Why do static credentials create cumulative risk?

Static credentials typically outlive a single application run. Over that time, the same value can pass through many places:

```text
Target system accepts credential
               │
               ▼
Vault or secret store
               │
               ▼
Distribution mechanism → App memory → Connections or requests
               │
               ├→ Old configuration versions
               ├→ Deployment tools
               └→ Backups or diagnostic data
```

Every copy creates another location to control. When you do not know where the credential resides and who is using it, changing it can cause outages; not changing it extends the window of abuse.

### 2.1. Reusability after theft

If the target system only checks the credential value without binding tightly enough to the workload or access conditions, anyone obtaining that value can impersonate the service.

Abuse severity also depends on permissions, network policies, resource scope, and other authentication conditions. Do not assume an API key only works from the declared application unless the target system actually enforces that constraint.

MFA applied to administrators opening the vault does not automatically protect every request an application sends using a retrieved credential.

### 2.2. Overly broad permissions and sharing

One credential used by multiple applications complicates both controls and operations:

- Hard to tell which application generated an action.
- One compromised application can exercise all privileges of the shared account.
- Cannot rotate independently for one consumer without affecting the remaining consumers.
- Hard to revoke permissions for a retired service.
- Operations teams easily delay rotation because dependencies are not fully inventoried.

Issuing a separate credential per application reduces secret sharing. Yet if those credentials still represent a single broadly privileged account, the blast radius can remain large. Both identity and permissions must be designed properly.

### 2.3. Outliving the application lifecycle

A retired application whose API key remains valid is a classic example of an abandoned credential.

A monthly scheduled worker, disaster recovery environment, or standby deployment may not appear in logs from the last few days. Lack of recent activity is insufficient proof that a credential has no remaining users.

## 3. Static credentials, dynamic credentials, and workload identity

| Approach | Characteristics | What must be managed |
|---|---|---|
| Static credential | Same value reused across many authentications | Secret copies, expiration, rotation, consumer dependencies |
| Dynamic credential | Issued on demand, usually with a lease or short TTL | Issuance policy, identity binding, lease, revocation, and quotas |
| Workload identity | Workload proves identity via platform or federation mechanism | Platform trust, federation conditions, audience, and permissions |
| Static credential used to obtain short-lived tokens | Long-lived secret exchanged for access tokens | Both the root secret and lifecycle of issued tokens |

A service using a static client secret to obtain tokens expiring after a short time still has a long-lived dependency on that client secret. Short-lived tokens do not eliminate the risk of the root secret.

Workload identity can help avoid distributing a shared long-lived secret, yet still requires permission controls, trust relationship configuration, and runtime environment protection. It is not a mechanism that automatically makes every workload secure.

Where systems provide appropriate support, mechanisms reducing long-lived credentials can be prioritized. For legacy systems or partners providing only static API keys, manage static credentials as exceptions with clear owners and lifecycles.

## 4. Inventory before managing

A useful inventory is not just a list of secret names in a vault. It must connect the secret to the target account, permissions, and consumers.

### 4.1. Data to collect

| Data group | Content needed |
|---|---|
| Identification | Internal credential ID, credential type, target account or principal |
| Scope | Service, environment, resources, tenant, or authentication domain |
| Permissions | Roles, groups, effective permissions, and ability to grant further access |
| Owner | Business team, operations team, contact person, and backup |
| Consumers | Applications, workers, scheduled jobs, deployment tools, standby sites |
| Distribution | Vault reference, secret retrieval mechanism, caching, reload or restart |
| Lifecycle | Creation time, expiration, last rotation, and next check |
| Recovery | Service recovery procedure, rollback conditions, and time limits |
| Monitoring | Vault access logs, target authentication logs, and evidence storage |
| Exceptions | Reason another mechanism is not yet used, accepted risk, and review date |

The inventory must not contain secret values.

### 4.2. Example inventory record

The example below contains illustrative metadata only:

```yaml
credentialId: cred-report-prod-01
credentialType: database-password
targetPrincipal: svc_report_reader
environment: production
ownerTeam: reporting-platform
secretReference: vault-ref/reporting/prod/database
permissionsSummary:
  - read-approved-reporting-views
consumers:
  - reporting-api
  - monthly-report-job
  - disaster-recovery-reporting
deliveryMode: runtime-fetch
refreshMode: controlled-reload
rotationOwner: pam-operations
rotationRunbookRef: runbook-reporting-db
lastRotationResult: verified
exceptionReviewRef: review-static-credential-example
```

This is an illustrative model, not direct configuration for a product. Do not place password values in the same record for administrative convenience.

### 4.3. Verify consumers instead of only asking maintainers

Combine deployment configs, secret read logs, target system authentication logs, and job schedules to verify the consumer list.

Distinguish:

- Declared consumers that are no longer active.
- Active consumers not yet declared.
- Consumers that may operate under rare conditions, such as failover or recovery.
- Testing tools accidentally using production credentials.

Inventory is a continuous activity. If done only once when onboarding a secret to the vault, the dependency list will quickly drift.

## 5. Designing permissions for service accounts

PAM does not merely store passwords for powerful accounts. It must also reduce the need for overly powerful accounts.

### 5.1. Separate by service and environment

Avoid using the same credential across development, test, and production. Each environment needs its own identity and appropriate access scope.

Also separate tasks with different privilege needs. For example:

- Request-serving processes only need to read and write permitted business data.
- Migration jobs need schema-change permissions within a controlled window.
- Backup tools need backup-related permissions per system design.
- Operations teams have separate administrative access paths tied to human identities.

Combining everything into one static administrative account means a minor application bug can open a massive blast radius.

### 5.2. Verify effective permissions

A role named “reader” does not prove the account only has read access. Permissions can come from multiple groups, inheritance, direct grants, or administrative rights at another layer.

Check capabilities including:

- Reading secrets or sensitive configurations.
- Writing executable code, plugins, or automated tasks.
- Creating accounts and granting permissions to other principals.
- Switching to a stronger role.
- Accessing resources outside service scope.
- Modifying logs or monitoring configurations.

An account allowed to edit a task running under an administrative identity can indirectly reach high privileges even if it is not named “admin”.

### 5.3. Restrict interactive login when unnecessary

If an account only serves automated processes, restrict interactive login paths not serving its duty, within system capabilities.

Do not use service accounts as shared team login accounts. Humans should have individual identities for actions and traceability, even when PAM permits checking out credentials for emergency situations.

## 6. Storing in a vault: what changes and what still needs solving?

A vault or secret management system helps centralize access policies, protect stored data, and log secret reads. However, once an application receives a static credential, the target system still decides whether that credential remains valid.

### 6.1. Distinguish storage locations and authentication points

```text
Secret store:
  Who is allowed to retrieve the credential?
  Which version is distributed?
  Which reads occurred?

Target system:
  Which credential is currently valid?
  What permissions does the account have?
  Which connections, tokens, or sessions remain active?

Consumer:
  Which version is currently in use?
  Where is the secret cached?
  When does it reload or reconnect?
```

Changing the value only in the vault without changing the target can make the application receive an unusable credential.

Changing only on the target without updating distribution can make the application keep receiving the old value.

Deleting a version from the vault does not guarantee previously retrieved copies stop working.

### 6.2. Separate read, change, and operational permissions

Permissions may need separation:

- Workloads read only the specific secret needed.
- Rotation mechanisms create or update credentials on target systems.
- Operators trigger workflows and view status.
- Auditors view metadata and logs without reading secret values.
- Policy managers decide who gets access.

Do not assume every secret store administrator needs to read every secret value. Actual permission separation capability depends on the product and architecture; verify rather than relying on role names.

### 6.3. Protect the secret store and recovery procedures

Protect data at rest, transport channels, store encryption keys, backups, and administrative identities. A backup may contain old credentials; those credentials remain dangerous if the target system has not revoked them.

Secret store recovery procedures must account for differences between the restored version and current target system state. Restoring a backup should not automatically reactivate revoked credentials.

## 7. Distributing credentials to applications

### 7.1. Solving authentication to retrieve secrets

Applications must prove identity before reading credentials from the vault. Placing a long-lived vault token right inside source code to fetch a password may simply move a long-lived secret from one place to another.

When platforms support it, use workload identity or a scoped, time-bound bootstrap mechanism. Policies must bind to the exact workload, environment, and secret being read.

An identity used to read a secret should not have permissions to list or retrieve all organizational secrets if the task only needs one credential.

### 7.2. Ways to deliver secrets into processes

| Delivery method | Advantages | Controls required |
|---|---|---|
| Application calls secret service at runtime | Can manage versions and re-fetch when needed | Workload identity, caching, timeouts, network errors |
| Local agent or sidecar fetches secret | Reduces secret management logic in app | Agent permissions, internal communication channel, reload |
| File provisioned at runtime | Easy integration with legacy software | File permissions, copies, lifecycle, replacement mechanism |
| Environment variables at startup | Compatible with many apps | Exposure in diagnostics, inheritance, and restart requirements |
| Bundled in image or source code | Appears simple at deploy time | Creates hard-to-control copies, hard to revoke, spreads easily |

Never bundle production secrets into source code or images. Once a secret has appeared in source history, deleting the current line does not remove existing copies.

Environment variables are neither inherently safe nor inherently unusable. Assess whether processes, debugging tools, dumps, and operational tooling can read or log those values.

### 7.3. Caching needs a policy

Applications may cache credentials to reduce vault dependency and latency. In return, cache lifetime directly affects rotation and revocation capability.

Specify:

- Whether the cache resides in memory or is written to disk.
- Cache TTL and refresh conditions.
- Whether reload signals are supported or restarts are required.
- How invalidated credentials are handled.
- Behavior when the vault is temporarily unavailable.
- How to avoid all replicas querying simultaneously and overloading the vault.

If continuing to use cached copies during vault outages is allowed, this limit must be explicitly designed and monitored. Do not silently use an indefinite copy to bypass all errors.

### 7.4. Keep secrets out of observability

Review paths that could record secrets:

- Startup configuration logs.
- Connection strings in error messages.
- HTTP logs with authorization headers.
- Traces containing sensitive payloads or parameters.
- Core dumps, heap dumps, and diagnostic bundles.
- Operational commands saved in history or process lists.
- Tickets, screenshots, and support chats.

Masking secrets in the UI does not mean those values are absent from underlying logs. Testing must use test data; never intentionally inject real credentials into observability tools to verify filtering.

## 8. Credential rotation is a distributed change

Rotation is not just generating a new string. At least three states must be coordinated:

1. Which credential the target system accepts.
2. Which version the secret store distributes.
3. Which version consumers are actually using.

Completion criteria also include verifying the old credential can no longer establish new authentications and handling residual sessions as required.

### 8.1. Questions to answer before rotating

- Does the target system allow one or multiple simultaneous credentials?
- Can a new credential be created before revoking the old one?
- Does the application auto-reload, re-read on connection, or only read once at startup?
- How long do connection pools keep old connections?
- Are there replicas, scheduled jobs, standby systems, or unlisted consumers?
- How is it verified that applications have switched versions?
- If the change fails, what recovery option does not reactivate a suspected compromised credential?
- Who decides to halt rollout, shift traffic, or trigger emergency revocation?

A rotation schedule with only an execution date but missing these answers is not yet a sufficient runbook.

### 8.2. Supporting two simultaneously valid credentials

If the target system supports two keys or two valid versions, a transition window can be used:

```text
Only A valid
    ↓ create B
A and B valid
    ↓ distribute B, switch consumers, verify
A and B valid within bounded transition window
    ↓ revoke A, test new authentication
Only B valid
```

Illustrative steps:

1. Verify consumer list and health criteria.
2. Create B via appropriate mechanism; save to secret store under a new version.
3. Test authentication with B using expected permissions.
4. Switch a subset of consumers first, monitoring authentication and business errors.
5. Switch remaining consumers, including jobs and standby sites.
6. Confirm required groups use B or have a verified migration plan.
7. Revoke A at the target system.
8. Verify A is no longer accepted for new authentication using permitted testing methods.
9. Handle remaining connections, tokens, or sessions per system mechanism.
10. Record evidence and close work.

The window where A and B are both valid lowers disruption risk during transition, yet also extends the time A could be abused. This window must be bounded, owned, and alerted if overdue.

### 8.3. Only one valid password supported

Some systems accept only one password per account at a time. When changed at the target, consumers holding the old value may fail on their very next authentication attempt.

What may be needed:

- Maintenance windows.
- Pausing certain jobs.
- Draining or coordinating connections.
- Updating target and secret store per runbook.
- Controlled reload or restart.
- Checking all consumer groups before reopening traffic.

Do not promise “zero downtime” if applications and target systems do not support an appropriate transition mechanism.

Another option in some environments is preparing a replacement identity with verified equivalent permissions. Because this changes the identity and permission model, assess impact, control the old account, and avoid leaving two identities active indefinitely.

### 8.4. Changing passwords may not end open sessions

Target systems may check credentials when establishing connections, while already-authenticated connections persist after password changes. Exact behavior depends on the system.

Similarly, replacing a client secret may prevent obtaining new tokens without automatically invalidating all already-issued access tokens.

Therefore, separate:

- Old credential cannot perform new authentication.
- No previously authenticated connections or sessions remain.
- No derived tokens, keys, or permissions remain valid.
- No persistence mechanisms created by the account remain.

During a security incident, these distinctions directly impact the conclusion of whether access has been revoked.

## 9. Rollback and failure handling

### 9.1. Distinguish operational failure from suspected compromise

If a routine change fails due to an un-updated consumer, the runbook may allow a limited recovery option depending on the system.

If the old credential was suspected of compromise, restoring it to get the application running again can also restore the attacker's access. In that case, prioritize generating another new value or using a prepared recovery path, per incident lead decision.

Do not apply the same rollback rule for every rotation reason.

### 9.2. Common failure points

| Failure point | Possible state | Remediation approach |
|---|---|---|
| Created at target successfully, vault save failed | Unmanaged credential exists | Reconcile state, save or disable per runbook |
| Vault updated, but a consumer did not reload | Part of system uses old value | Identify consumer, bound transition window, handle reload |
| Old revocation failed | Two credentials remain valid | Keep work open, escalate, and restrict access as needed |
| Target changed, but vault retains old value | Consumers fetch invalid secret | Restore consistency and monitor auth errors |
| Controller stopped mid-process | Unclear which steps completed | Read actual state; do not blindly rerun |
| Infrequent job not yet tested | Errors appear after presumed completion | Proactive testing or accepted equivalent drill |
| Old connections mask new credential errors | Health check remains green | Test creating new connections and appropriate business checks |

Automation must preserve job IDs, per-step state, and check results. Retrying a step must not accidentally create multiple orphaned credentials or revoke the wrong version.

### 9.3. Avoid overlapping rotations

Two processes rotating one account simultaneously can cause the secret store and target system to diverge.

A coordination mechanism must allow only one change to hold execution authority at a time, while recording the version in progress. If work is interrupted, the next run must reconcile actual state before continuing.

Processing locks must have recovery mechanisms; a stale lock must not block credential rotation forever.

## 10. Monitoring and evidence

### 10.1. Secret read logs and usage logs are different sources

Vault logs can tell which workload read which version. They do not prove every subsequent action at the target system was made by that legitimate workload.

Target system logs can tell that the account logged in and performed operations. If multiple consumers share one account, that log source alone may not distinguish individual applications.

Correlate appropriate metadata such as workload identity, credential ID, version, timestamps, connection source, and resources. Do not log secret values as correlation keys.

### 10.2. Signals worth watching

- Credential read from an unlisted workload or environment.
- Authentication at target system inconsistent with expected schedules.
- Old credential still used after expected revocation time.
- Service account opening an interactive session unrelated to its task.
- Account accessing resources outside approved scope.
- Permission changes, new key creation, or new account creation.
- Spike in authentication failures following a rotation.
- Secrets read in bulk or from an unusual administrative identity.
- Secret version changed outside operational workflows.

An alert needs an owner and response guidance. Merely shipping logs to a central place does not ensure someone detects and reacts.

### 10.3. Evidence for a rotation

Records should show:

- Reason and work item ID.
- Target account, credential ID, old and new versions.
- Confirmed consumer list.
- New authentication test and functional check results.
- Timestamps for store updates and each consumer group switch.
- Revocation result for the old credential.
- Handling of residual sessions or tokens.
- Errors, exceptions, decision-maker, and follow-up deadline.
- Person or mechanism verifying completion.

Do not paste old and new passwords into tickets to prove a change occurred. Metadata and test results must suffice for traceability without exposing secrets.

## 11. Real-world scenario: one password for three consumers

A reporting service uses a static credential of `svc_report_reader`. Initially, operations only knew about the reporting API. Upon inventorying, they discovered a monthly report job and a standby deployment.

### 11.1. Initial design

```text
Password A
    ├→ Reporting API: fetches secret at startup
    ├→ Monthly report job: reads local config file
    └→ Standby site: uses copied config
```

If you only change A and restart the API:

- The API may run fine.
- The monthly job may fail weeks later.
- The standby site may fail to connect during failover.
- Copies of A remain in files and backups.

A passing API health check does not prove the full credential lifecycle is managed.

### 11.2. Improvement approach

The responsible team executes the steps:

1. Record all three consumers in the inventory and assign owners.
2. Migrate consumers to appropriate secret store references.
3. Verify per-workload secret read permissions.
4. Evaluate splitting identities for API, job, and standby if privilege needs or accountability differ.
5. Design reload mechanisms and new-connection checks.
6. Test the job using test data or an approved equivalent process.
7. Drill fetching new versions at the standby site.
8. Rotate and verify the old value is no longer accepted.
9. Clean up configuration copies and adjust backup and deployment processes.
10. Save evidence and schedule the next review.

If the target system only supports one password, the team must coordinate an appropriate change window. If multiple credentials or identity separation can be used, transition can be more flexible, yet the old part must still be revoked.

### 11.3. Completion criteria

Do not conclude “secure” merely because the secret is in the vault. Conclusions must rest on verifying consumers, permissions, distribution, revocation, and evidence.

If a consumer cannot migrate yet, the record must clearly state the exception, interim controls, owner, and deadline. Do not silently keep old credentials indefinitely.

## 12. Responding to suspected credential exposure

When an API key or service password appears in logs, source code, or an unauthorized place, coordinate secret remediation with service continuity.

A reference sequence:

1. Identify the credential, target account, permissions, and resource scope.
2. Triage exploitation likelihood and impact level.
3. Preserve logs and appropriate evidence without copying the secret to multiple places.
4. Restrict access paths or isolate workloads if the situation requires.
5. Generate replacement credentials via trusted operational paths.
6. Switch consumers and revoke the suspected compromised credential per urgency level.
7. Handle sessions, tokens, newly created keys, or permission changes that may have occurred.
8. Investigate how the secret leaked and identify related credentials.
9. Fix the leak source, such as config logging or deployment pipelines.
10. Document results, notify accountable parties, and monitor post-remediation.

If the workload itself was compromised, pushing a new secret into that same environment can expose the new secret as well. Replacing values must accompany remediating the compromise source and re-establishing a trusted environment when needed.

Deleting a secret from the current page of a code repository does not replace revocation. Others may have copied it or accessed history prior to deletion.

## 13. Decommissioning and removing credentials

When an application or integration is retired:

- Verify scheduled jobs, standby sites, and secondary consumers.
- Revoke the credential at the target system.
- Handle remaining sessions and permissions as required.
- Remove the workload's secret read permissions.
- Remove references from configurations and pipelines.
- Retain metadata and evidence per policy.
- Consider disabling or deleting the account if no valid purpose remains.

Do not delete the secret from the vault first and consider the job done. The critical action to prevent reuse is invalidating the credential where it is accepted.

History and backup retention periods must follow organizational policy. During that period, copies must be protected; retaining history does not mean continuing to accept old credentials.

## 14. Common pitfalls

| Pitfall | Why it is insufficient | Improvement |
|---|---|---|
| Putting password in vault and stopping inventory | Unknown current consumers and permissions | Maintain links between identity, secret, permissions, and consumers |
| Sharing credentials across all environments | Expands blast radius | Separate identities and secrets by environment and duty |
| Changing only the copy in the vault | Does not change what the target accepts | Coordinate target, store, and consumer states |
| Believing short-lived tokens eliminate all long-lived secrets | Root client secret may still be static | Manage both root secrets and issued tokens |
| Changing password and assuming all sessions are cut | Old sessions may persist | Check session mechanisms and revoke separately when needed |
| Health check uses old connections | Does not test new credential | Open new connections and run appropriate business checks |
| Keeping two keys forever to avoid risk | Revocation never finishes | Bound transition window and escalate when overdue |
| Rolling back to a suspected compromised secret | Restores attacker access path | Use another new secret and trusted recovery plan |
| Pasting secrets into tickets when troubleshooting | Opens new exposure points | Use only IDs, versions, and evidence references |
| Disabling account without inventorying jobs | Causes delayed, hard-to-trace failures | Check infrequent consumers and standby sites |
| Assessing only password age | Ignores permissions, copies, and abuse signals | Assess full lifecycle and blast radius |

## 15. Testing the design with failure scenarios

Can be rehearsed in an appropriate environment using test credentials:

- Vault unresponsive when application starts.
- Vault fails after application already cached a secret.
- One replica fails to reload the secret.
- Scheduled job runs only after the old credential has been revoked.
- Secret store updates successfully, but target system fails.
- Target system changes successfully, but controller stops before recording results.
- Two rotation requests arrive close together.
- Old credential is revoked, yet an old session remains active.
- Diagnostic tooling triggers while application holds secret.
- Standby site starts up with old configuration.
- Workload loses secret read permission after policy change.
- Credential is suspected compromised right during a scheduled rotation.

A test succeeds when the condition is detected accurately, reconcilable state is preserved, and the designed recovery plan executes. Do not test only that the “happy path” works.

## 16. Practical exercises

### Exercise 1: Map a credential

Choose a hypothetical integration using a static API key. Identify target identity, permissions, storage location, consumers, distribution method, cache, owner, and log sources.

Identify at least one infrequent consumer that might be overlooked and how to verify it before revoking the old key.

### Exercise 2: Design two runbooks

Write two procedures for the same service:

- Target system supports two simultaneously valid keys.
- Target system supports only one password.

Each procedure must state how to verify consumers switched, stop conditions, recovery methods, and how to prove the old credential can no longer authenticate anew.

### Exercise 3: Analyze a flawed conclusion

A report states:

> Password updated in vault. API still passes health check. Rotation complete.

There is insufficient data to conclude completion. You need to know whether the target changed, whether the health check opens a new connection, whether other consumers exist, whether the old credential was revoked, and whether any sessions or tokens require separate handling.

## 17. Key takeaways

A static credential is a reused secret, not an unchangeable secret. Its risk depends on account permissions, copy count, validity duration, and ability to control where it is used.

Managing through PAM requires connecting target account, credential, permissions, consumers, owner, and evidence. A vault helps protect and distribute secrets, while a rotation is complete only when target system, secret store, and consumer states are reconciled, the old credential is handled, and exceptions have clear accountability.
