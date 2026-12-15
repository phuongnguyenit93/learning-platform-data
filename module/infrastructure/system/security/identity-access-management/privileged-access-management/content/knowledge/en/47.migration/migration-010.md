# Decommissioning Legacy Credentials

## 1. Purpose of the Final Migration Step

A system already using PAM to fetch new credentials has not necessarily eliminated legacy privileged access paths. Passwords may still work directly on servers, SSH keys may sit on standby nodes, API keys may remain accepted in another region, or pre-cutover login sessions may persist.

**Decommissioning legacy credentials** is the process of removing a replaced credential from usability, eliminating remaining dependency paths, and retaining sufficient evidence for the closure decision. In PAM migration, this step turns "a new path exists" into "only managed and approved paths remain."

After this lesson, learners should be able to:

- Distinguish credentials, accounts, privileges, and sessions to revoke the exact right object.
- Inventory legacy credentials along with authentication authorities and consuming systems.
- Design a sequence for halting issuance, migrating dependencies, disabling, and handling copies.
- Verify both that new access paths work and legacy paths are rejected.
- Handle exceptions, controlled recovery, and the risk of credentials reviving after restore.
- Compile closure records without storing secret values in tickets or logs.

This lesson covers the final phase of privileged access migration for administrative accounts, service accounts, and sensitive infrastructure. Execution steps must be tailored to each system's actual authentication mechanisms; examples and configs below are learning models.

## 2. Identify Precisely What Must Be Retired

### 2.1. Credentials Are Not Identical to Accounts

A credential is the information or artifact used to prove an identity: password, private key, API secret, refresh token, or certificate key. An account is the identity recognized by the system. Privileges describe actions the identity can execute. A session is the access state formed after authentication.

| Object | Example in PAM Migration | Item to Verify Separately |
|---|---|---|
| Legacy credential | Password before onboarding account into vault | Does the target still accept this password? |
| Identity | Service account running reconciliation tasks | Will this identity continue with a new credential? |
| Privileges | Database administrative privileges | Have privileges been reduced to actual need? |
| Session or connection | Open SSH session or connection pool | Post-credential revocation, can the session still execute? |
| Issuing source | Legacy API-key generation pipeline | Can this source still issue credentials outside PAM? |
| Copies | Config files in deployment images | Could copies reload on the next startup? |

Changing a password usually does not terminate all open sessions. Deleting a secret from a vault does not make the target reject that secret. Deleting a service account just to remove a password can destroy ownership or cause outages beyond migration scope.

Before acting, determine one of two cases:

1. Keep identity, replace credential mechanism or version: revoke legacy credential, keep needed privileges for the new path.
2. Replace identity too: migrate workloads and ownership, revoke old identity's privileges, then process the account per lifecycle policy.

### 2.2. New Authentication and Effective Access Are Two Layers

One rejected legacy login attempt only proves that authentication failed under the tested conditions. It does not prove every access path derived from that credential lost validity.

For example, an API key might be used to obtain temporary tokens. After the API key is revoked, issued tokens may remain valid depending on system mechanisms. A certificate no longer renewed may still be accepted by verifiers until expiration unless an enforced revocation mechanism exists.

Therefore, records must separate:

- Root credential state.
- Derived credential or token state.
- Session and connection state.
- Identity privilege state.
- Re-issuance capability.

An object is only declared decommissioned when all applicable layers show compliant results, or an approved exception exists with explicit expiration and owner.

## 3. Completion Is a Set of Verifiable Conditions

The following conditions can serve as closure criteria for one decommission unit:

1. New access path via PAM works with right privileges and scope.
2. Known consumers switched to the new path or stopped operating.
3. Legacy credential disabled at all places able to accept it in scope.
4. Related sessions, derived tokens, and caches handled or have verified bounded lifetimes.
5. No automated sources continue re-issuing credentials via legacy mechanisms.
6. Removable copies handled; retained copies have controls.
7. Negative tests are conclusive and reconciled against authentication-authority logs.
8. Infrequent tasks, standby paths, and restore scenarios addressed.
9. System owner confirms operations; verifier confirms evidence.
10. Open exceptions are not misrecorded as complete.

"In scope" must be written specifically: systems, environments, regions, tenants, nodes, login types, and credential versions. A test on a primary node does not automatically cover replicas, offline machines, or DR regions.

If a valid path remains unhandled, the right status is in-progress or exception; do not rename statuses to inflate migration percentages.

## 4. Inventory by Dependency Relationship

### 4.1. Four Points to Trace

For each legacy credential, answer four questions:

- **Who issues?** Humans, legacy vaults, pipelines, scripts, or key management services.
- **Who consumes?** Administrators, apps, batch jobs, backup agents, monitoring, vendors.
- **Who authenticates?** Servers, databases, API gateways, directories, cloud control planes.
- **Where do copies sit?** Configs, environment variables, secret stores, images, artifacts, docs, caches, or backups.

Each relationship requires an accountable person or team to confirm. "Unknown consumer" is an investigation work item, not proof no consumers exist.

### 4.2. Minimum Record

Do not put passwords, private keys, full tokens, or secrets into inventory sheets. Use version IDs, public key IDs, public key fingerprints, certificate serials, or appropriate internal references.

~~~yaml
decommissionUnit:
  id: MIG-PAM-DC-017
  environment: training
  identityRef: reconciliation-service
  credentialRef: legacy-secret-version-04
  credentialKind: PASSWORD
  replacementRef: pam-managed-version-05
  identityAction: RETAIN
  authorities:
    - id: database-cluster-training
      coverage: primary-and-standby
      owner: database-team
  consumers:
    - id: daily-reconciliation
      owner: finance-platform
      schedule: daily
    - id: month-end-reconciliation
      owner: finance-platform
      schedule: month-end
  issuanceSource:
    id: legacy-deployment-template
    retirementOwner: delivery-team
  sessionHandling:
    method: drain-and-reconnect
    owner: application-team
  recovery:
    method: issue-new-controlled-credential
    owner: incident-coordinator
  state: DEPENDENCIES_DISCOVERED
~~~

This is a process-record example, not a PAM product configuration. Replacement references must point to access-controlled objects; never embed secrets in records.

### 4.3. Find Dependencies Missing from Daily Flows

Discovery sources can include scheduler calendars, deployment manifests, service configs, secret-store metadata, auth logs, service-account mappings, and system owner confirmations. When supported by tools, match usage by exact credential version or key ID; logs showing only username often fail to distinguish old from new.

Specifically inspect:

- Month-end, quarter-end, or manually triggered tasks.
- Standby nodes, DR clusters, agents running only during backup or restore.
- Scale-to-zero machines and images booting from old versions.
- Rollback pipelines still referencing old environment variables.
- Temporarily disconnected devices and fallback local accounts.
- Vendors accessing only during incidents.
- Queue workloads fetching credentials only on reconnect.

Zero usage logs over seven days does not rule out a monthly dependency. Observation window length must tie to consumer schedules and traits rather than picking one generic number for every credential.

## 5. Checkpointed Decommission Sequence

~~~mermaid
flowchart TD
    A["Inventory credentials and dependencies"] --> B["Verify new path via PAM"]
    B --> C["Switch consumers and block legacy issuance"]
    C --> D["Approve disablement window"]
    D --> E["Revoke at authentication authority"]
    E --> F["Handle sessions, derived tokens, and caches"]
    F --> G["Run positive/negative tests and monitor business"]
    G --> H{"Evidence sufficient and no dependencies left?"}
    H -->|Yes| I["Clean up permitted copies, archive record, close"]
    H -->|Not yet| J["Resolve dependencies or open bounded exception"]
    J --> G
~~~

The diagram depicts logical milestones. Some systems require handling sessions concurrently with revocation, or emergency revocation before finishing dependency investigations. Runbooks must describe sequences compatible with specific systems.

### 5.1. Prepare the New Path

Before retiring the old path, test the new PAM path from the real usage context:

- Exact workload, service account, and environment.
- Exact protocol, endpoint, and privilege scope.
- Exact secret-fetch mechanism, lease duration, or JIT/JEA workflow.
- Logs attributable to identity and access request.
- Ability to reconnect when the new credential rotates.
- Approved and suitably verified recovery path.

An administrator reading a new secret in the vault UI does not prove applications can fetch and use it.

### 5.2. Stop Creating More Migration Debt

Block legacy issuance sources: deployment templates, pipelines, key-generation tools, account-creation guides, auto-provisioning, or manual privilege-granting procedures.

If immediate blocking is impossible, add detection controls for new objects and a firm end date. A revoked credential set can still be replaced by another legacy-style credential if pipelines keep creating accounts outside PAM.

### 5.3. Switch Consumers

Each consumer needs evidence of using the new path. This can be a successful secret fetch combined with target authentication and business outcome, or a representative run in a controlled environment.

For applications keeping long-lived connections, app owners must determine when credentials reload. Some apps read per connection open; others read only at startup. Switching secret references without reloading or reconnecting may only change configuration on paper.

### 5.4. Approve Disablement Window

Decisions must state scope, timing, executor, business monitor, stop conditions, and recovery plan. For credentials shared across multiple consumers, avoid revoking on a blanket announcement without confirmation from each owner.

If handling a suspected credential leak, priorities shift: revoking to limit unauthorized access may need to precede guaranteeing every consumer stays up. Use the incident response flow, log impact, and coordinate recovery; do not treat leaked credentials as a normal rollback option.

### 5.5. Revoke at the Authentication Authority

The decisive action must act on where credentials are actually accepted: changing passwords at targets, removing exact authorized public keys, disabling exact API keys, revoking issuing rights, or updating acceptance policies.

Reconcile identifiers before acting. Account names may match across environments; secret labels may point to different versions. Combine at least enough attributes to disambiguate: environment, authority, identity, and credential version or key identifier.

Do not put generic revocation commands into pipelines without knowing target properties. In practice exercises, use sandbox environments and simulated credentials.

## 6. Two Time Periods Often Conflated

### 6.1. Coexistence Window

Some systems support two concurrent keys or credentials to transition consumers. When using this mechanism, the coexistence window must have:

- Start time and end deadline.
- List of consumers still using the legacy credential.
- Restricted scope and usability on the legacy path if supported.
- Alerts when the legacy credential is used unexpectedly.
- Authority allowed to approve extensions.
- Determinable revocation action.

Not every system supports two passwords for one account. Do not describe "keeping both" as a default feature.

### 6.2. Post-Revocation Observation Window

Once the old credential is disabled, operations monitors auth errors, service health, and scheduled tasks. This is not a reason to keep the old credential valid.

Distinguish two outcomes:

- No successful legacy access: necessary evidence, though dependent on monitoring quality.
- No unresolved business impact: confirms the system transitioned successfully.

If an infrequent task has not reached its schedule, proactively run a controlled test or log an exception waiting for the real run. The choice must depend on test representativeness, not mere convenience.

## 7. Handling by Credential Type

### 7.1. Admin or Service Account Passwords

If keeping the account, change the password at the authority and verify sync with PAM. Old secret copies in other stores lose authentication value once the target changes properly, yet still require handling as sensitive data.

Identify password authority clearly: central directory, local account, or application-specific user store. Changing a directory password does not change the password of an identically named local account.

Points commonly missed:

- Local nodes with separate user databases.
- Services using credentials saved in scheduler configs.
- Reconcile mechanisms that might reset passwords back to old values.
- Already-authenticated connection pools or admin sessions.
- Account lockout states skewing negative tests.

If the goal is eliminating shared accounts, changing passwords is only one part. Operational responsibility must still move to individual identities or appropriate workload identities, and the old account's privileges must be revoked per plan.

### 7.2. SSH Keys

Do not merely delete private keys from operator machines. Public keys may still be accepted on target accounts, configuration management systems, images, or central authorization sources.

Use public key fingerprints for inventory and reconciliation. Do not copy private keys into tickets to "prove the right key." If the same key serves multiple systems, decommission scope must cover every accepting location.

Remove public keys from authoritative config sources and applicable targets. Editing targets directly without updating configuration management allows the next sync run to re-grant privileges.

For SSH certificates, handle per the system's trust model: certificate, principal, CA trust, and revocation mechanism may be separate objects. Do not remove a shared CA just to revoke one credential if doing so disrupts out-of-scope identities.

Open SSH sessions must be evaluated separately; removing a key does not guarantee terminating existing sessions.

### 7.3. API Keys, Access Keys, and Tokens

Verify the exact key ID in the relevant tenant, project, account, or region. If the platform supports disable-before-delete, disabled state can verify and observe before deleting the object; choice depends on platform mechanics.

Separate refresh tokens, access tokens, and login sessions. Revoking refresh tokens may stop new token issuance without automatically invalidating already-issued access tokens immediately.

If static credentials were replaced by workload identities or short-lived tokens, check:

- Whether the new workload has the right trust policy and audience.
- Whether the old token-issuing source still works.
- What maximum lifetime issued tokens hold.
- Whether sessions can be revoked or privileges altered to cut remaining validity.
- How deeply logs distinguish issuer, key ID, or token context.

Do not assume short TTLs fully replace revocation plans; TTLs take effect only per how targets actually validate tokens.

### 7.4. Certificates and Private Keys

Distinguish destroying held private keys, revoking certificates, and stopping certificate trust at verifiers. Destroying one private key copy does not prove zero copies remain.

If using revocation checking, confirm relevant verifiers actually query and enforce results. If relying on expiration, records must state expiration time, clock sync method, and remaining risk window.

Do not delete shared CA trust when scope is only one workload's certificate. With mTLS, inspect client certificates, server trust, identity mappings, and held connections.

### 7.5. Dynamic Credentials and Leases

Blocking consumers from fetching old credentials is insufficient while leases remain on target systems. Verify whether lease revocation truly disables accounts or privileges at the target, or merely deletes management records in the store.

Dynamic credentials can also leave orphan accounts if prior revocations failed. Reconcile lease inventory against existing target identities where that possibility exists.

## 8. Sessions, Caches, and Derived Tokens

Create a dedicated table for live access states:

| State Type | Risk If Only Root Credential Revoked | Handling to Decide |
|---|---|---|
| Interactive sessions | Already logged-in users still run commands | Terminate sessions or apply policy time limits |
| Connection pools | Apps keep running on old connections | Drain, reconnect, and run business tests |
| Temporary tokens | Verifiers still accept tokens | Revoke if supported, restrict privileges, or monitor until expiry |
| Credential caches | Workloads reuse secrets on reconnect | Refresh caches per application mechanism |
| Offline agents | Carry old config upon reconnecting | Quarantine or force update before serving |
| Session recordings | Evidence lost when cleaning infrastructure | Preserve data per retention policy |

Handling deadlines must match real capabilities. Do not promise "instant revocation of all tokens" if the system provides no such mechanism. Records can state issuing source revoked while awaiting token expiry, along with scope and monitoring measures.

Never use old connections still working to conclude new credentials are healthy. Testing new paths requires fresh authentication, while checking old paths must exclude previously accepted sessions.

## 9. Positive and Negative Testing

### 9.1. Positive Tests Prove Replacement Paths Work

From a representative consumer, fetch credentials or privileges via PAM, open fresh connections, and execute permitted business operations. Reconcile PAM and target logs by timestamp, identity, request, or session reference.

A valid test must avoid old connections and unclear cache states. When needed, establish a fresh connection per approved operational procedure.

Beyond success, test privilege boundaries: workloads must not gain extra administrative rights just from switching credential retrieval mechanisms. JIT/JEA or least privilege must hold in the new access path.

### 9.2. Negative Tests Must Yield Sound Conclusions

Negative testing attempts to use the legacy credential under permitted conditions to determine whether the target still accepts it. Execute only within approved scope; consider lockouts, rate limits, alerts, and risks of logging secrets.

Do not place secrets on command lines, URLs, debug logs, or ticket bodies. Use reference-based secret tools, protect inputs, and output only redacted results.

If the old credential value is no longer retained, do not create new copies just for testing convenience. State-management evidence combined with logs and other suitable tests can be used; records must explicitly state limits rather than claiming unperformed tests.

| Observed Result | Sufficient to Prove Legacy Credential Revoked? | Next Step |
|---|---|---|
| Target confirms key disabled; attempt denied for right reason | Valid within tested scope and time | Combine management evidence, coverage, and logs |
| Timeout or DNS failure | No | Restore test conditions or record inconclusive |
| Blocked by firewall before authentication layer | Does not prove credential invalid | Test at authority using suitable method |
| Account locked reported | Insufficient to distinguish valid vs. wrong credential | Verify credential status independently |
| Authenticates yet denied an operation | Proves action limit, not credential invalidation | Analyze authentication and authorization layers |
| No log events | Insufficient alone | Check log pipeline, observation scope, and target outcome |

### 9.3. Coverage-Driven Test Matrix

A credential used across multiple targets requires corresponding test rows. If sharing a centralized authority, centralized evidence combined with representative enforcement-layer checks may be used; explain why sampling covers the scope.

~~~text
Unit: MIG-PAM-DC-017

Target A:
  New PAM path: fresh connection + business logic succeeds
  Legacy credential: target rejects; audit reference recorded
  Legacy sessions: drained and zero old-version sessions remain

Standby Target B:
  New PAM path: connection drill succeeds
  Legacy credential: rejected after config synchronization
  Failover: uses new secret source

Month-end job:
  Representative run: succeeds after clearing old cache
  Scheduled run: continue monitoring per closure plan
~~~

Do not treat an unqualified `"PASS"` cell without conditions and evidence as complete verification.

## 10. Handling Copies and Preventing Credential Revival

### 10.1. Active Copies

Once targets properly revoke, clean up places still distributing or loading old secrets: CI/CD variables, config files, secondary secret stores, container envs, schedulers, images, and runbooks.

For secrets in repositories or artifacts, deleting from the current version does not erase historical copies. Target-side revocation reduces authentication value of those copies; handle history and artifact distribution per dedicated policies, avoiding out-of-scope history rewrites.

If unauthorized access to a secret is suspected, route assessment to incident response. Do not record secrets in investigation reports to illustrate findings.

### 10.2. Backups and Retained Copies

Modifying every immutable backup just to delete one revoked credential is neither necessary nor typically appropriate. Instead, govern read rights, encryption, retention periods, and restore procedures per organizational policy.

A backup can simultaneously restore old configurations, accounts, and password hashes of a target system. Credentials thought revoked could then become accepted again. Thus a revocation catalog or equivalent measure preserved outside application rollback scope is required.

That catalog may contain identity references, key fingerprints, credential versions, revocation timestamps, tickets, and actions to re-apply; no secrets.

### 10.3. Post-Restore Verification Gate

Restore runbooks should require before returning systems to service:

1. Isolate newly restored scope from normal access.
2. Reconcile accounts, keys, and configs against the revoked catalog.
3. Re-apply revocations, rotations, or required replacement policies.
4. Refresh secret sources and block old templates from recreating credentials.
5. Verify new PAM paths and that legacy paths are rejected.
6. Record evidence before lifting isolation per approval.

A snapshot taken pre-migration cannot carry revocation states created afterward. The restore gate handles that discrepancy.

## 11. Operational Recovery Without Losing Control

### 11.1. Identify Points of No Return Beforehand

Before revoking or deleting, know whether the system supports re-enabling and whether restoring is permitted in the current situation. Credentials exposed or lacking copy control should not be reused as rescue paths.

In many cases, forward recovery fits better: issue a temporary new credential, fix consumers, re-verify, and revoke the temporary credential when done.

Recovery options may include:

- Issuing a new replacement credential via controlled PAM workflows.
- Opening bounded JIT privileges to fix workloads.
- Using a prepared dedicated break-glass account.
- Reverting application version compatible with the new secret source.
- Failing over workloads to a verified standby route.

Rolling back an application version does not mean rolling back old secrets. Keep those two decisions separate in runbooks.

### 11.2. Exceptions Restoring Legacy Credentials

If organizational policy permits reactivating an uncompromised legacy credential, the decision requires specific justification, approver, expiration, restricted scope, and follow-up revocation plan. Do not auto-re-enable just because a health check errors.

Once reactivated, prior decommission conclusions no longer hold across the reopened scope. Records must return to an appropriate status with continued monitoring rather than staying "completed" with a footnote elsewhere.

### 11.3. Break-Glass Is a Separate System

Do not keep legacy admin accounts outside PAM indefinitely labeled "backup." A valid break-glass path needs purpose, owner, protection, activation conditions, monitoring, and periodic testing.

If break-glass sits inside the infrastructure being migrated, evaluate dependencies so a single incident cannot break both routine and emergency paths.

## 12. Practice Scenario: Reconciliation Service

### 12.1. Context

A reconciliation service uses a database account with higher privileges than needed. The password was stored in legacy pipeline variables and a config file on a DR machine. The team migrates the workload to PAM-managed secrets and narrows privileges to required tables and procedures.

Three consumers exist:

- Daily batch.
- Month-end batch.
- DR-region workload running only on failover.

The application uses connection pooling. The new config deployed, yet some pre-existing open connections remain alive.

### 12.2. Potential Mistakes

The team sees the daily batch pass and deletes the secret from the pipeline. However:

- The password on the target never changed, so the DR file still works.
- The month-end batch pulls secrets from a different variable.
- Connection pooling makes passing results fail to prove the new credential is used.
- Old DR templates can restore both config and credential source.

Concluding "migrated to PAM" at this point reflects only part of the access path.

### 12.3. Controlled Execution

**Preparation:** record decommission unit, identity, old and new secret versions, database cluster authority, consumers, and config sources. App owner confirms reload behavior, pooling, and month-end schedule.

**Verify new path:** run representative batch on fresh connections; reconcile PAM secret-fetch logs, database audits, and reconciliation results. Check workload cannot use out-of-need admin privileges.

**Switch dependencies:** update leftover pipeline variables, DR configs, and deployment templates. Test month-end batch with suitable practice data; do not assume daily batch covers it.

**Revoke:** change password at authority during approved window; verify PAM holds the right new version. When retaining the same account, do not delete the account serving the new workload.

**Handle live state:** drain pools per application capability; reopen connections via new path; evaluate admin sessions and DR-region connections.

**Test:** new path succeeds, old password rejected by target under normal network conditions, new privileges scoped accurately. Verify DR path and representative failover.

**Clean up copies:** remove old references from active config sources, update runbooks, add restore gate to re-apply revocation state.

**Close:** app owner, database owner, and verifier confirm evidence within their domains. If unable yet to verify scheduled batch, retain tracking item or approved time-bounded exception.

### 12.4. When a Batch Fails Post-Revocation

A month-end batch reporting auth failure does not mean restoring the old password. First confirm which batch ran, where it fetched credentials, and whether it used old configs.

If it is an overlooked dependency, update the new secret source and rerun per safe business procedure. For non-idempotent batches, business owners must determine what ran and how to prevent duplicate writes. The PAM team must not blindly rerun just because the error appeared at the auth layer.

If rescue privileges are needed, grant controlled temporary access, log who executed, and revoke upon completion.

## 13. Evidence Record for Migration Closure

A good record lets others understand what was revoked, who decided, and which results support the conclusion. Collecting secret data is unnecessary to make records look fuller.

~~~yaml
decommissionEvidence:
  unitId: MIG-PAM-DC-017
  credentialRef: legacy-secret-version-04
  targetScope:
    - database-primary-training
    - database-standby-training
  authorityAction:
    result: REVOKED
    evidenceRef: restricted-audit-event-821
  replacementTest:
    result: PASS
    evidenceRef: controlled-test-run-155
    usedFreshConnection: true
  oldCredentialTest:
    result: REJECTED_BY_AUTHORITY
    evidenceRef: restricted-auth-event-822
    networkReachable: true
  remainingAccess:
    sessions: HANDLED
    derivedTokens: NOT_APPLICABLE
    caches: REFRESHED
  consumerCoverage:
    dailyBatch: VERIFIED
    monthEndBatch: REPRESENTATIVE_TEST_PASSED
    drWorkload: VERIFIED
  restoreControl:
    evidenceRef: recovery-runbook-revision-12
  exceptions: []
  approvals:
    systemOwner: approval-reference-41
    verifier: approval-reference-42
  outcome: READY_FOR_CLOSURE
~~~

Statuses in the example must be defined in the procedure using them. `NOT_APPLICABLE` requires justification, not skipping uninvestigated items. `REPRESENTATIVE_TEST_PASSED` must note limitations if differing from the real scheduled run.

Evidence should include timezone-aware timestamps, actor, scope, method, outcome, and log references. Log read permissions and retention must match contained data.

Preserve IDs and audit trails needed for compliance; removing usable credentials does not mean deleting history about those objects.

## 14. Responsibilities and Handover

| Role | Primary Responsibility |
|---|---|
| System owner | Confirms dependencies, impact, and closure conditions |
| PAM team | Provides replacement path, manages credentials, and supplies grant evidence |
| Target or IAM admin | Executes and verifies revocation at authority |
| App or workload owner | Transitions consumers, handles caches, pools, and runs business checks |
| Operations or SOC | Monitors legacy access, errors, and anomalous signals |
| Backup or DR owner | Prevents restores from bringing back legacy credentials and configs |
| Change approver | Approves windows, exceptions, and recovery plans |
| Verifier | Reconciles coverage and evidence prior to closure |

In small organizations, one person may hold multiple roles per policy. Even so, decision accountability must stay clear; "the migration team did it" fails to identify who handles an unmigrated consumer.

Operational handover must identify where to obtain new privileges, how legacy-access alerts arrive, recovery workflows, the revocation catalog, and contacts when late dependencies surface.

## 15. Metrics Measuring Real Outcomes

Counting secrets deleted from a vault does not reflect legacy credentials still accepted by targets. Track separate dimensions:

- Closed decommission units over total in-scope units.
- Verified legacy-credential acceptance points over total known locations.
- Migrated and verified consumers over total inventoried consumers.
- Unhandled sessions, tokens, or leases.
- Overdue exceptions and their ages.
- Successful accesses using credentials marked revoked.
- Instances where credentials revived after deployment or restore.

Example:

~~~text
Credential units in scope: 40
Closed meeting all criteria: 34
In progress: 4
Time-bounded exceptions: 2

Closure rate = 34 / 40 = 85%
Do not add the 2 exceptions into the closed count.

Known consumers: 96
Verified using new path: 91
Consumer coverage = 91 / 96, against current inventory.
~~~

When discovering more consumers or authorities, update the denominator and note why it changed. 100% coverage is meaningful only relative to the described inventory and discovery method, not a guarantee zero unknown systems remain.

Any successful legacy access post-revocation requires immediate investigation: incomplete revocation, misidentified credential, unfinished propagation, live old sessions, or re-issued credentials. Classify by evidence before modifying statuses.

## 16. Common Mistakes and Fixes

| Mistake | Why Conclusion Is Wrong | Fix |
|---|---|---|
| Deleting secret from store equals done | Target may still accept the old value | Revoke and verify at authority |
| Changing password ends all access | Sessions and tokens have separate lifecycles | Inventory and handle live states |
| One successful fresh login proves migration complete | Other consumers may not have switched | Check against inventory and usage schedules |
| Timeouts recorded as legacy credential rejected | Never reached authentication layer | Classify result inconclusive |
| Keeping old keys indefinitely just in case | Creates uncontrolled privileged path | Prepare managed recovery and break-glass |
| Fixing target only, ignoring templates | Automation can re-grant privileges | Fix config source and verify next deploy |
| Deleting account to revoke one secret | Can break ownership and new paths | Separate credential lifecycle from identity |
| Ignoring backups because they sit offline | Restores can revive old state | Enforce post-restore verification gate |
| Screenshotting or logging secrets as evidence | Creates new sensitive copies | Use IDs, fingerprints, and audit references |
| Counting exceptions as complete | Masks still-valid access paths | Track exceptions and closure rates separately |

## 17. Self-Check Exercise

In a practice environment, a service account transitioned to PAM. You have these facts:

- The main application runs cleanly yet has not opened fresh connections.
- The old API key was marked disabled in one region.
- A token issued prior to disablement still has 20 minutes of validity left.
- The DR job has never been run during the migration wave.
- One legacy-credential test returned a timeout.
- The rollback pipeline still points to the old secret name.

Determine whether decommission can close yet and prioritize next actions.

A sound answer must cover:

1. Not ready to close; application success may come from old connections.
2. Verify key scope, accepting regions/endpoints, and derived token validity.
3. Timeout does not prove key rejection; a conclusive test is required.
4. Run or verify the DR path per approved plan.
5. Fix the rollback source so it cannot issue or reload the legacy path.
6. Handle remaining token validity window and record evidence once exit conditions pass.
7. Then verify new path, business impact, clean up copies, and complete records.

The final question before signing off is not merely "has the old credential been deleted," but: **does any place within controlled scope still accept, re-issue, or restore that legacy privileged access path?** Conclusions must rest on inventory, authority actions, and corresponding operational evidence.
