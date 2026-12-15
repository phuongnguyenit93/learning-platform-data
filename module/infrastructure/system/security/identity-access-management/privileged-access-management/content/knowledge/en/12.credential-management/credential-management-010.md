# Handling Invalid Credentials

## 1. Correctly Interpreting the Invalid Credentials Signal

In Privileged Access Management (PAM), credentials may include administrative passwords, SSH private keys, passphrases, API keys, certificates, or tokens used for a service account. When an access attempt fails, the system must determine whether the credential genuinely stopped working or another layer is blocking access.

An `"invalid credentials"` message is an observed signal, not a root-cause conclusion. The password may be right while the account is locked; the private key may be right while the public key is not authorized on the target host; the token may be unexpired yet issued for a different audience. Network faults, wrong endpoints, or missing task permissions can also be summarized into a generic error by a connector.

The handling objective is restoring a valid usage path within the required privilege scope, limiting disruption, preventing retry-induced account lockouts, and preserving evidence. You should not default to resetting passwords or expanding privileges every time a session is rejected.

For example, two reporting jobs use account `svc-reporting-prod`. A rotation changed the password on the database but lost the response before the vault finalized state. The vault still issues V7 while the target already accepts V8. If the jobs and connector continuously retry V7, the desynchronization error can escalate into an account lockout and wider outage.

This lesson belongs to the Credential management chapter, focusing on administrative accounts, service identities, and sensitive infrastructure. Handling must align with dependency inventory, least privilege, JIT/JEA, vaults, rotation, session monitoring, and audit/incident-response evidence.

## 2. Distinguishing Failure Layers

A PAM access flow may traverse multiple layers:

```mermaid
flowchart LR
    U[User or workload] --> I[Authenticate with IdP / PAM]
    I --> P[Check tenant, policy, and grant]
    P --> V[Vault / credential issuance]
    V --> C[Broker / connector]
    C --> N[Connect and verify target]
    N --> A[Authenticate target account]
    A --> Z[Authorize task]
```

| Failure layer | Example | Initial inspection direction |
|---|---|---|
| Identity calling PAM | Workload token expired; user failed MFA | Authentication session and caller's bootstrap identity |
| Vault access permissions | Not permitted to read needed secret or version | Tenant, object, policy, and granted actions |
| Connectivity and trust | Timeout, wrong DNS, certificate or host key mismatch | Network path and target identity, before sending credentials |
| Secret format or unlocking | Private key unsupported by connector; passphrase mismatch | Version and integration capabilities; do not immediately reset target account |
| Target authentication | Password mismatch, revoked key, invalid token for target | Right account, credential, version, and context |
| Account state | Locked, disabled, expired, or deleted | State from authoritative source and lifecycle intent |
| Task authorization | Login succeeds, yet reading a resource is denied | Target permissions; do not conclude credential is wrong |
| Unknown change outcome | Password-change call timed out | Pending operation and actual target state |

Do not infer cause solely from an HTTP code or generic error string. Meaning depends on protocol and connector. Standardize reason codes from structured outcomes, retain source and certainty level, and allow undetermined states.

Denied secret-read access in the vault is not a reason to reset the database password. Similarly, successful login followed by a denied command is not a reason to grant system-wide administrative privileges.

## 3. Gathering Minimal, Scoped Context

Before retrying or changing credentials, identify the affected objects and scope.

| Data group | Content to reconcile |
|---|---|
| Identity | Calling user or workload, tenant, target account, and where identity is managed |
| Resource | Stable ID, environment, endpoint, node, or cluster actually accessed |
| Credential | Object reference, version reference, credential type, and issuance state |
| Event | Timestamp, normalized error code, connector, and failed step |
| Recent changes | Rotation, manual reset, vault restore, trust change, or consumer updates |
| Dependencies | Jobs, services, brokers, agents, and caches that may share the credential |
| Coordination | Operation ID, management lock, retry state, or running reconciliation |

Do not put passwords, private keys, passphrases, or tokens into tickets, logs, and notifications. Do not print values or password hashes externally for comparison. Use version references, public-key fingerprints where appropriate, operation IDs, and controlled verification evidence.

Distinguish the scope of a single binding from the entire credential. An SSH key rejected on one host does not prove the key is invalid on every host. An unsynchronized database node also does not necessarily share state with the authoritative authentication point.

If multiple vault records or multiple consumers point to one actual account, identify that relationship. Per-request retry limits alone will fail when dozens of consumers simultaneously retry bad credentials against an account with a shared lockout policy.

## 4. Containing and Preventing Error Cascading

When a wave of authentication failures appears, prioritize controlling retry sources before making widespread changes:

1. Identify the actual credential and account impacted, plus the consumers using them.
2. Throttle or stop unhelpful automatic retries within the affected scope; avoid halting the entire platform when the fault belongs to one object.
3. Check running credential-modification operations so you do not start a competing rotation or reconciliation.
4. Record the suspect status and classify the failed step, retaining secret-free evidence.
5. Allow only one coordinated test path to run necessary probes within the allowed budget.

Attempt budgets must account for account lockout policy, external attempt sources, and root-cause certainty. No single fixed retry count is safe for all platforms. Uninventoried consumers may keep sending old passwords even after the connector stops.

An account- or credential-scoped circuit breaker can be used: when error thresholds trigger, pause new attempts and reopen only via controlled checks. A pause does not fix a wrong credential; it prevents further lockouts and buys time for reconciliation.

Handle open sessions based on risk. A transient network fault is not by itself a reason to terminate all running sessions. If credential compromise is suspected or the account was intentionally revoked, terminating sessions and blocking new privileges may be necessary parts of response.

## 5. Controlled Credential Verification

### 5.1. Use the Operational Path

Tests must use the exact vault version, managed identity, account, and target that the broker or workload uses. An administrator logging in with a password from memory does not prove the vault record is right.

Verify target host identity before sending credentials. Never skip certificate checks or auto-accept new host keys to bypass connection errors. Wrong targets both invalidate diagnosis and risk exposing authentication material.

For multi-part credentials, verify all parts belong to the same context: username, domain, private key, passphrase reference, and version reference. Do not pair a new private key with an old passphrase or use a valid password on a different account sharing the same display name.

### 5.2. Create a Fresh Authentication

Connection pools, multiplexed SSH sessions, or existing sessions can continue operating without re-authenticating. A controlled fresh connection is needed to prove the current credential works. For SSH, prevent agents or fallback configs from silently supplying another key and falsely reporting success.

Execute only the minimal permitted check task. If authentication succeeds yet the check operation is denied due to object permissions, record those as two separate outcomes. Never run config-altering or privilege-escalating commands just to test login capability.

Verification results must bind to resource, account, version reference, timestamp, and method. They prove state at check time, not that the credential cannot be altered out-of-band afterward.

### 5.3. Inspect Data Without Exposing It

Errors can arise from consumers appending newlines, changing encoding, mis-escaping characters, or reading the wrong version. Do not blindly `trim` or transform secrets to "clean" them: whitespace may be a valid part of the value.

Reconcile retrieval and transmission paths using appropriate protection mechanisms rather than printing entire values to logs to compare. If format checks are needed, return structured error codes and minimal data scope. Metadata like version references is safer and more useful than putting actual lengths or password hashes into support messages.

## 6. Retry Policy by Error Type

Retries are helpful only when the cause can change and attempt impact is controlled. For authentication errors backed by evidence of credential mismatch, resending the same value typically fixes nothing.

| Scenario | Retry handling |
|---|---|
| Transient network or service fault prior to auth step | Bounded retries with backoff and jitter per policy |
| Timeout during authentication | Assess impact and budget; do not assume attempt never reached target |
| Evidence current value mismatches | Stop repeating that value; reconcile versions and choose recovery action |
| Account locked or disabled | Stop attempt sources; do not loop unlocks or auto-enable account |
| Token expired per normal lifecycle | Request new credential if current identity and permissions allow |
| Timeout after credential-change operation | Retain unknown outcome; reconcile operation before making new changes |
| Known target sync latency post-rotation | Probe only within planned schedule and defined budget; do not retry infinitely |

Backoff must be coordinated at the account scope, not just per process. If each job allows itself three retries, the total may still exceed the target's lockout threshold. Account for out-of-PAM consumers that have not finished migrating.

Idempotency keys prevent resending the same request from creating extra unintended operations. However, idempotency in PAM's datastore does not guarantee remote reset calls at the target run only once. Connectors need outcome-determination, coordination, and reconciliation mechanisms suited to platform capabilities.

Do not sequentially test historical passwords or private keys to hunt for a working value. That risks lockouts, reuses revoked credentials, and obscures the source of divergence. Test a specific candidate only when justified by an authorized operation and within a defined probe budget.

## 7. Selecting Remediation Based on Evidence

| Observed evidence | Remediation to consider | What to avoid |
|---|---|---|
| Current vault credential authenticates, one consumer fails | Fix consumer binding, cache, retrieval, or identity; retry with fresh connection | Resetting the account just because one consumer did not update |
| Vault and target mismatch after confirmed change | Reconcile operation, finish cutover, or reconcile under authority | Overwriting repeatedly without knowing which value is active |
| Unexplained out-of-PAM reset | Verify actor and intent, retain evidence, treat as signal needing investigation | Assuming all drift is harmless or all drift is an attack |
| Account locked by multiple consumers using old value | Stop attempt sources, fix dependencies, unlock via authorized process, then verify | Repeatedly unlocking while faulty attempt sources keep running |
| Account intentionally disabled | Check lifecycle, revocation decision, and owner | Re-enabling just to clear dashboard errors |
| Login succeeds, task lacks permissions | Assess needed permissions per least privilege | Granting broad admin rights or removing JEA |
| Credential suspected compromised or revoked | Re-issue or rotate, enforce revocation, handle related sessions | Reusing old version because it previously worked |
| Identity calling vault invalid | Fix authentication mechanism or authorize workload per procedure | Switching to a shared vault admin token |

Commonly confused operations must be separated:

- **Verify:** check credential without intending to change the value.
- **Refresh consumer:** make consumer load the currently authorized version; does not change target credential.
- **Rotate:** create or switch to a new credential and handle revoking the old one.
- **Reconcile:** restore sync when managed info diverges, often requiring a separate delegated management path.
- **Unlock or enable:** change account state, carrying distinct lifecycle meaning and risks.

Choose the minimal measure addressing the confirmed root cause. If evidence is insufficient or the platform lacks safe recovery support, keep an incomplete state and escalate to the accountable owner alongside normalized context to continue.

## 8. Specific Considerations by Credential Type

### 8.1. Passwords

Determine whether the account belongs to a local host, directory, or another identity system. Changing it at the wrong authority may not affect the active authentication point. With clusters or replication, understand write points and check points to avoid false conclusions during propagation windows.

Expired states or forced password-change-at-next-login flags may not be supported by non-interactive connectors. Use platform-appropriate procedures; never disable password policies or switch to a broader-privilege account to bypass the issue.

### 8.2. SSH Keys and Passphrases

Separate failures unlocking a private key at the connector from the server rejecting the public key. Check format, passphrase, key pair, target authorization source, account, and source/command restrictions. A valid key unauthorized on one binding differs from a corrupted private key.

Host keys verify the server, not the login account's public key. If host trust changes, verify the origin of the change first; never re-import user keys or disable host verification as a default fix.

### 8.3. Tokens, API Keys, and Certificates

Verify lifetime, revocation state, issuer, intended audience, and task scope by credential type. An unexpired token with the wrong audience or tenant must not be fixed by turning off checks for those fields.

For certificates and time-windowed credentials, check time using a trusted source and handle clock skew per policy. Do not arbitrarily shift clocks or disable expiration checks to force acceptance.

Expired JIT credentials may be intended behavior. Re-issuance must rely on business need, grants, and active permissions; never auto-extend a work session whose authorization ended. Rate-limit or permission-denied error codes must also be separated from key mismatches per protocol rather than reading only a generic message string.

## 9. Safe Reconciliation and Rotation

### 9.1. Preconditions Before Making Changes

Reconciliation may require a management identity independent of the failing credential. That identity must be authorized for the exact account and resource, protected, and audited when used. Never default to using a system-wide admin account for every desynchronization.

Verify tenant, account–resource binding, active policy, and recovery actor privileges. Endpoints must not be chosen by an unchecked parameter and handed high-privilege management credentials. A fix request for one tenant must not allow resetting another tenant's account.

Know which consumers are impacted, how to pause or migrate them, how secrets are loaded, and an independent admin path if failures occur. If the account was disabled due to intentional revocation, respect that decision; reconciliation must not silently restore privileges.

### 9.2. Conceptual Sequence

For a single-password account where the management system can generate a new value, the workflow may include:

1. Acquire coordination lock for the actual account, check active operations, and create an operation ID.
2. Record scope, current state, and consumer plan; stop agents from retrying the known-bad credential.
3. Generate the new value per policy, storing it safely in a recoverable candidate state per design. Do not publish it as active yet.
4. Invoke the authorized change or reset operation via properly scoped connector and management identity.
5. Reconcile outcome; verify the new version from the vault source via a fresh authentication to the exact target.
6. Publish or finalize state via conditional updates, avoiding overwriting changed operations or revisions.
7. Migrate each consumer, verify functionality with fresh connections, and restore traffic in a controlled manner.
8. Revoke the old credential or handle remaining privileges per target mechanism; terminate sessions when policy requires.
9. Record evidence, release coordination lock, and continue monitoring before closing the incident.

This is a reference model. For target-generated API keys returning secrets only once, provide secure intake, storage, and handling for partially created keys. For SSH keys trusted across multiple hosts, track per-binding state and authoritative removal of old public keys. Do not force one password algorithm onto every credential type.

CAS or revisions protect vault state updates; they do not make remote calls execute exactly once. Without coordination and stale-outcome detection, a slow worker can still apply changes after another operation started. Design around connector and target capabilities rather than relying on a single `in_progress` flag.

### 9.3. Handling Each Failure Interval

| Failure interval | State to retain | Handling direction |
|---|---|---|
| Target not called; candidate generation failed | Target credential unchanged by this operation | Fix storage or config before making changes |
| Target returned deterministic failure | Record explicit outcome and reason | Diagnose; do not assume from timeouts that target stayed unchanged |
| Target may have changed; response lost | Outcome unknown | Reconcile operation and grounded candidate within budget |
| New credential verified; publish failed | Cutover incomplete | Finalize same operation and version; avoid generating extra new values |
| Published; one consumer fails | Consumer recovery incomplete | Fix retrieval, binding, or cache; verify with fresh connection |
| Credential exposure discovered | Active security incident remaining | Revoke or replace, check sessions and derived privileges, retain evidence |

Do not default to reverting to the old value. If it was exposed, expired, or revoked, restoring it can revive risk. Even when rollback is allowed, it remains a change requiring execution on the target, consumer coordination, and verification—not merely flipping a vault reference.

After restoring a vault from an old backup, stored credentials may mismatch targets. Never reset targets back to backup passwords just to make both sides match. Reconcile and use an authorized recovery path to establish a valid state.

### 9.4. When Normal Recovery Paths Are Unavailable

If permissions are missing, management identity is lost, or the connector lacks safe support, retain a pending state and route to the right owner. Do not loosen policy to allow all secrets or switch to a broad shared account without justification.

Break-glass, if present, must be prepared upfront with identity, scope, duration, justification, evidence, and post-review. It is not an automatic branch for every authentication error. Emergency actions still require post-use handling of target credentials and privileges per plan.

## 10. Example: Timeout During Reporting Account Rotation

Suppose two jobs share account `svc-reporting-prod`, the target platform accepts only one password, and both jobs can pause during a maintenance window. The workflow safely stored V8 in candidate state while V7 remains published.

The password-change call times out. Illustrative incident metadata might be:

```json
{
  "tenant_ref": "tenant-reporting",
  "credential_ref": "cred-reporting-prod",
  "published_version_ref": "version-007",
  "pending_version_ref": "version-008",
  "operation_ref": "rotation-241",
  "health_state": "UNKNOWN_AFTER_CHANGE",
  "failed_stage": "target_change_ack",
  "consumer_state": "PAUSED_BY_PLAN",
  "next_action": "RECONCILE_OPERATION_STATE"
}
```

This is not product configuration and contains no secrets. The state describes what is known without asserting the new password is wrong simply because no response arrived.

The response team executes:

1. Keep both jobs paused per plan, block competing rotations or reconciliations, and inspect the operation.
2. Verify exact endpoint, account, lock state, and candidate version reference.
3. Use an authorized connector to test V8 from vault storage via one fresh connection with bounded attempts.
4. If V8 authenticates, finalize publishing V8 under current revision and operation; do not generate V9 just to rerun the whole change.
5. Have each job load V8, open fresh connections, and run approved functional checks.
6. Restore traffic, monitor errors, and record outcomes for both consumers before closing the incident.

If the account is already locked, testing V8 cannot determine the valid value. Verify state from an authoritative source, stop all failing attempt sources, and unlock only via authorized procedures. Never interleave unlocking with brute-forcing multiple passwords.

If V8 is also rejected for unclear reasons, do not randomly try V7 and older versions. Keep an undetermined state, inspect operation evidence, and select authorized reconciliation once grounded. If out-of-band reset signs appear, investigate the change source before concluding recovery.

A job succeeding over an old connection pool does not complete acceptance. Evidence must show the job re-authenticated with the authorized version and executed its task correctly, with privileges still inside initial bounds.

## 11. Evidence, States, and Alerting

Handling records must link failure events to credentials, versions, accounts, resources, recovery decisions, operations, and consumers. Useful fields include server-side timestamps, actors, tenants, failed stage codes, reason codes, certainty levels, probe counts used, and outcomes.

Never place raw exceptions, request bodies, secret-bearing connection strings, or private key contents into evidence. Structured reason codes and correlation IDs aid investigation without spreading credentials. Viewing permissions for incident data and logs must also match tenant, object, and purpose scope.

States can be organized using a model like:

```text
HEALTHY -> SUSPECT -> DIAGNOSING -> REMEDIATING -> VALIDATING -> HEALTHY
                         |              |
                         +-> WAITING_OWNER
                                        +-> UNKNOWN_OUTCOME -> DIAGNOSING
```

This is a reference operational model. `HEALTHY` must tie to timestamp, version, and checked bindings. Never mark an entire object healthy solely because one host verified while other consumers still fail.

Monitor signals such as consecutive auth failures per account, duration operations sit in unknown states, count of consumers still on old versions, last verification time, and out-of-band drift. Alerts should correlate related events to cut noise without losing track of unresolved incidents.

Separate success milestones: vault stored, target verified, consumers migrated, and old privileges handled. Recovery time is meaningful only when stating which milestone is measured. A successful reset operation does not itself prove full service recovery.

## 12. Verification Matrix for the Handling Workflow

Test using lab accounts, fake credentials, and authorized failure scenarios. Do not induce failures on production accounts just to prove runbook completeness.

An example about retries: suppose a lab exercise sets lockout at five wrong attempts within a time window. Two consumers, each allowing itself three attempts, can generate six failures and hit the lockout condition. This illustrates aggregate impact, not a recommended lockout threshold or retry count for real systems. Actual budgets must factor in current state and all authentication sources.

| Scenario | Required behavior | Evidence to inspect |
|---|---|---|
| Vault denies read permission | Fix identity or policy within scope; do not reset target | Permission decision and no unintended credential mutations |
| Lost connectivity or host trust mismatch | Diagnose connectivity or trust; do not bypass security checks | Failed stage and verified target configuration |
| Valid credential, task lacks permissions | Classify authorization fault; preserve least privilege | Successful auth and separate task decision |
| Two consumers both try old password | Aggregate-impact limits operate by design | Target attempt counts, circuit breaker, and consumer states |
| Account locked | Stop attempt sources before authorized unlock | Handled attempt sources, unlock decision, and fresh auth |
| Account intentionally disabled | Do not auto-re-enable | Lifecycle decision and no unauthorized changes |
| Consumer holds stale cache, vault has right version | Refresh or fix consumer; do not reset needlessly | Actual version reference used and fresh authentication |
| Private key fails to unlock due to wrong passphrase | Diagnose at credential bundle or connector side | Local unlock step; do not confuse with server auth rejection |
| JIT token expired, grant also expired | Do not auto-extend past privileges | Re-issuance or denial decision per current policy |
| Timeout after password change | Keep unknown state and reconcile same operation | Ledger, grounded candidate, and no blind repeated resets |
| Slow worker vs. competing operation | Coordination detects or blocks stale outcomes per target capability | Operation, revision, and actual account state |
| V8 authenticates, publish fails | Finalize same version per conditions | Version reference, revision, and publish outcome |
| One job still uses old connection pool | Do not report done based solely on that job | Fresh connection results and functional probe |
| Credential suspected compromised | Replace or revoke; handle sessions by risk | Evidence across target, consumers, and related privileges |
| Vault restored from old backup | Reconcile before issuing or mass-changing targets | Recovery state and authorized reconciliation |

For authentication failures, probes must also be bounded so they do not trigger lockouts themselves. For timed-out mutations, simulate both the case where the target changed and where it did not; testing only simple failure paths misses unknown-outcome hazards.

Inspect error logs, traces, tickets, and notifications alongside technical outcomes. A recovery flow that succeeds technically yet logs the password still leaves a security incident requiring response. When testing across multiple tenants or identically named accounts, confirm recovery actions do not cross authorized bindings.

## 13. Recovery Confirmation and Handover Criteria

The following checklist can close or hand over handling:

- [ ] Clearly identified failure layer, certainty, tenant, account, resource, and affected credential version.
- [ ] Retry sources coordinated at account scope; limits and unknown sources documented.
- [ ] Locked, disabled, or expired status checked from the authoritative source without reversing intentional revocations.
- [ ] Distinguished verify, refresh consumer, rotate, reconcile, and account-state changes; justification exists for chosen measure.
- [ ] Recovery user or agent holds active, properly scoped permissions, protected management identity, and verified target.
- [ ] Competing operations and unknown outcomes resolved; no unresolved resets left running.
- [ ] Vault issues the exact authorized version; publication and change history have evidence.
- [ ] Credential verified on the right target via fresh authentication within allowed budget.
- [ ] All consumers in handover scope loaded the right credential and passed appropriate functional tests; uninspected items stated explicitly.
- [ ] Effective privileges still satisfy least privilege and JEA; no privilege-widening changes added just to bypass faults.
- [ ] Old credentials, active sessions, and derived privileges handled per root cause and applicable policy.
- [ ] Evidence contains no secret values and includes actor, operation, version, timestamp, and outcome for traceability.
- [ ] Accountable owner, monitoring window, and re-alerting conditions assigned; awaiting-owner state not recorded as recovered.

If only partially verified, report that exact scope. For example, `"credential V8 works on target, one consumer not yet migrated"` is more useful and honest than a generic success status.

When unable to proceed safely, hand over with normalized metadata, steps already taken, attempt counts, pending operations, and next conditions to satisfy. Never send secrets over messages or ask someone else to try multiple historical values to shortcut diagnosis.

## 14. Design Exercise

Use the context of two reporting jobs and one database account in a lab. Do not put real credentials into documentation or shared tools.

1. Classify four signals: vault denies read, endpoint times out, login succeeds but query is denied, and password rejected after rotation. State what is known and what cannot yet be concluded.
2. Diagram the retry scope of both jobs and the connector. Given a hypothetical lab lockout policy, show why per-process limits alone may be insufficient.
3. Design a verify check using the exact version reference over a fresh connection, with no fallback to other passwords or keys and no value logging.
4. Describe a scenario where V8 was accepted by the target yet the password-change response was lost. Indicate retained state, grounded probe, and publication finalization steps.
5. Describe a plan when the account locks because consumers still hold V7; define the order of stopping attempt sources, authorized unlocking, and re-verification.
6. List cases where accounts must not be auto-re-enabled or V7 restored, including intentional revocation and suspected credential compromise.
7. Build an evidence bundle and closure criteria: vault version, target state, per-consumer results, and revoked privileges or sessions.

Output must demonstrate that each recovery decision relies on evidence, limits blast radius, and has clear confirmation points. That is the foundation for handling invalid credentials in PAM while preserving privilege control and operability.
