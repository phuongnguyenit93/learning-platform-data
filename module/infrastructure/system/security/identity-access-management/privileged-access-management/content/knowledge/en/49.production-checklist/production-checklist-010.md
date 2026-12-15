# Restore Tested

## 1. Meaning of the Criterion in the Production Checklist

A Privileged Access Management (PAM) system may back up successfully every day yet still fail to restore when needed. The backup may lack decryption keys, mismatch the deployed software version, depend on a downed identity service, or hold credentials that have gone stale relative to target systems.

Therefore, the **"Restore tested"** criterion should be marked complete only when operations has actually restored from a selected backup, verified critical functions and controls, measured recovery time and data loss, and retained enough evidence for others to reconcile.

In PAM, recovery does not merely mean reopening the admin UI. Outcomes must simultaneously prove:

- Authorized users can reach managed resources through the proper workflow.
- Unauthorized users remain denied; least privilege, approvals, and time limits stay in effect.
- Vault and target systems hold verified credential states, without re-exposing retired secrets.
- Access sessions and administrative actions are monitored, logged, and traceable.
- Safe operation is possible post-recovery without keeping an uncontrolled high-privilege bypass path.

This lesson belongs to the PAM production checklist. The steps below provide a framework for designing an exercise and accepting outcomes; actual recovery actions must follow the product's mechanics, deployment architecture, and approved runbooks.

### Learning Objectives

After this lesson, learners can define PAM restore scope, design tests with clear pass criteria, distinguish RTO from RPO, handle post-recovery credential drift, and make an evidence-backed go/no-go decision.

## 2. Distinguishing Backup, Restore, Failover, and Tabletop Exercises

| Activity | Question Answered | What Remains Unproven |
|---|---|---|
| Backup | Can a copy be created for the declared scope? | Whether the copy can be restored and used |
| Backup checksum check | Does retrieved data match a trusted digest? | Whether content is complete, clean, decryptable, and business-consistent |
| Restore | Can state be rebuilt from a recovery point? | Whether PAM flows are safe and ready for users |
| Failover | Can traffic switch to a standby component? | Whether recovery works if data or both sides are corrupted |
| Tabletop exercise | Does the team understand roles, decisions, and sequence? | Whether real tools, keys, data, and dependencies actually work |
| End-to-end recovery test | Post-restore, do critical flows and security controls meet requirements? | Components or scenarios outside test scope |

A replica synced to a standby site does not automatically replace backups. If misconfiguration, accidental deletion, or malicious data syncs to both sites, failover may simply steer users to another broken copy.

Conversely, a successful database restore alone does not prove full service recovery. The database may be readable while the vault cannot decrypt, connectors fail auth, or session gateways cannot record evidence.

When reporting, explicitly state the level tested. Never use "database restore succeeded" to conclude "end-to-end PAM recovery succeeded."

## 3. Identifying Recovery Units and States to Preserve

PAM often spans multiple data domains and systems outside the PAM team's direct ownership. Before testing, list components, owners, recovery methods, and verification steps.

| Domain | Examples | What Must Be Verified Post-Restore |
|---|---|---|
| Vault data | Secret objects, metadata, version history | All in-scope objects present, decryptable via valid key path, no secrets leaked in reports |
| Keys and cryptographic material | Key hierarchy, KMS/HSM, certificates, trust configs | Key access path works; key usage permissions right; required keys not lost or disabled |
| Permission policies | Roles, safes, entitlements, JIT/JEA, approvals | No widened rights, no resurrection of revoked rights |
| Workflow state | Pending requests, leases, checkouts, active sessions | Clear disposition of old state; no blind replay of expired grants |
| Integration configs | IdP, MFA, directory, connectors, gateways, API clients | Right identities, trusts, endpoints, scopes, and network paths |
| Target-side credentials | Server accounts, service accounts, keys, certificates | States reconciled; reachable and rotatable per workflow |
| Audit and recording | Events, indexes, session recordings, storage metadata | Searchable, playable, accurately correlated to actor and time |
| Operational configs | Rotation schedules, jobs, alerts, time sync | Jobs do not touch out-of-scope targets; alerts route properly |
| Deployment platform | Databases, storage, runtime, DNS, load balancers | Compatible, with resources and connectivity required to recover |

### 3.1. Do Not Assume Everything Lives in One Backup

A configuration backup bundle may exclude recordings. A database snapshot may exclude keys inside an HSM. A vault backup may store only references to KMS, while key-usage permissions sit in another infrastructure account.

Each item needs three distinct facts:

1. Which components restore from backup copies.
2. Which components rebuild from config or provisioning workflows.
3. Which components must already exist and be reached via an external dependency.

If the test uses a live production KMS, the report must note that the KMS dependency path was used. That outcome does not prove recovery if KMS itself or key access rights are also lost.

### 3.2. Defining Consistency Boundaries

Database data, recording metadata, object storage, and audit logs may have different snapshot times. You must know which recovery points are consistent or what reconciliation steps yield an operable state.

Never arbitrarily pair a database from time A with storage from time B and ignore missing objects. If the architecture restores domains independently, clearly describe which domains may lag, data-loss limits, and how gaps are detected.

## 4. Setting Pass Criteria Before Starting

Acceptance criteria must be agreed upon before testing. Setting thresholds only after seeing results prevents measurements from guiding production decisions.

A criteria set may include:

| Group | Example Acceptance Condition |
|---|---|
| Timing | Critical admin access flows operate safely within approved RTO |
| Data | Measured data loss does not exceed RPO for each mandatory domain |
| Vault | Test object set restored completely and decryptable in controlled flow |
| Credentials | Target discrepancies detected; mandatory accounts reconciled or isolated |
| Policies | Allow and deny test suites yield expected outcomes |
| JIT/JEA | Grants match scope and duration; expiration or revocation takes effect |
| Audit | Post-restore actions logged and searchable; historical gaps identified |
| Recording | Sample sessions in recovery scope retrievable and playable by authorized users |
| Operations | Rotation, connectors, alerts, and time sync verified |
| Evidence | Retained identifiers, timestamps, results, failures, and reviewer sign-off |

Numbers in this lesson are design examples only. Organizations must choose targets from service requirements and real risks, rather than treating examples as universal PAM benchmarks.

### 4.1. RTO: Measure Until Safe Usability

RTO is the service recovery time target for the agreed scope. Tests must clearly specify start and end milestones matching the service continuity plan.

If the target applies from outage onset, measured time must cover detection, incident declaration, mobilization, backup retrieval, environment build, restore, reconciliation, and acceptance. Measuring only from when an engineer runs the restore command captures just one step; report it separately rather than equating it to full RTO.

The end milestone should not be merely "database process started." For server admin flows, the milestone might require MFA login, privilege request, session launch, session recording, and privilege revocation all passing.

### 4.2. RPO: Measure Acceptable Data Loss

RPO targets time-based data loss tolerance. A 15-minute backup schedule does not automatically prove an actual 15-minute RPO: the latest backup may be corrupt, lack needed logs, or fail to restore.

In point-in-time recovery models, this can be illustrated as:

```text
Time-based data loss for domain D
  = reference interruption timestamp
    - latest verified recoverable timestamp for domain D
```

Calculations must match real data and recovery mechanics. For distributed events or multi-writer streams, cross-check sequence numbers, event IDs, transaction markers, or trusted watermarks. A recent-looking timestamp does not prove every prior event is present.

Evaluate vault, policies, and audits separately if they carry distinct requirements. Never average values to mask a critical domain breaching its threshold.

## 5. Designing Test Environments Without Triggering New Outages

The recovery environment must resemble production closely enough for valid testing, yet maintain strict boundaries so the restored instance never touches live systems.

Controls typically prepared upfront:

- Block connections to production targets except specific paths approved for testing.
- Disable or isolate rotation, discovery, reconciliation, sync, and automated jobs prior to first startup.
- Use separate DNS, service addresses, and test targets; check indirect paths via proxies or connectors too.
- Never reuse machine identities or auth keys that could cause other systems to mistake the clone for production.
- Route email, webhooks, alerts, and ticket integrations to test destinations.
- Restrict who can read restored data, since vault copies and recordings remain sensitive data.
- Allow only needed dependencies and document whether each is a live production dependency or simulated.

An inbound firewall block is insufficient if a scheduler inside the clone can still reach out to live servers and change passwords. Outbound controls must exist before restored services start.

### 5.1. Use Reconcilable Test Data

Pre-create a synthetic dataset, for example:

```text
safe: restore-lab-safe
account: restore-lab-svc
target: app-lab-01.example.invalid
request: restore-lab-request-042
session: restore-lab-session-042
audit_marker: restore-marker-017
```

These identifiers are examples, not credentials. The dataset should include objects existing before the backup point, changes after the backup point, expired grants, revoked rights, and a recorded session.

Store expectations in an independent, controlled location—not solely inside the system being restored. If both data and "answer key" come from the same incomplete backup, they may match while missing lost data.

### 5.2. Separate Execution Rights from Acceptance Rights

The person performing restore needs sufficient rights for the job during the granted window. The reviewer needs to verify results without necessarily viewing secrets. Key-recovery material custodians may belong to another team.

This separation tests a real-world question: during an off-hours outage, are enough people and permissions available to recover while preserving controls?

## 6. End-to-End Restore Test Runbook

Specific sequencing depends on the product. The framework below highlights decision points and required evidence.

```mermaid
flowchart TD
    A["Lock scope, targets, and backup copy"] --> B["Isolate environment and disable auto jobs"]
    B --> C["Stand up dependencies, key paths, and platform"]
    C --> D["Restore data per runbook"]
    D --> E["Verify consistency and reconcile state"]
    E --> F["Test permissions, credentials, sessions, and audit"]
    F --> G{"All mandatory criteria met?"}
    G -->|Yes| H["Sign off, store evidence, close drill"]
    G -->|No| I["Block sign-off, fix gaps, retest affected scope"]
```

### Step 1 — Lock Scope and Select Backup Copy

Record test ID, lead, in-scope components, simulated outage time, and approved targets.

Identify the backup by backup ID, storage source, timestamp, required app/schema version, and integrity check info. For full/incremental/log chains, verify the full chain per supported mechanics.

For compromise scenarios, assess clean recovery points and trusted sources. "Latest" is not automatically "safest." Stepping further back for clean data requires reporting actual data loss and target impact.

### Step 2 — Verify Prerequisites

Confirm compute, storage, versions, installers, licenses if any, config backups, and runbooks are available.

Verify keys, certificates, backup access permissions, unlock mechanisms, and required staff. Never record key material or recovery secrets in minutes. If PAM itself is down, obtaining recovery permissions must not depend wholly on that PAM instance.

An emergency account is useful only if login has been tested under controlled workflows with an owner and logging. An account name written in documentation does not prove usability.

### Step 3 — Verify Isolation Boundaries Before Startup

Prove the restored instance has no out-of-scope impact paths. Check routes, DNS, connector identities, and automated jobs. Record configs or check outputs with sensitive data redacted.

Proceed to restore only once isolation passes. Never boot fully and then scramble to stop misfiring rotations.

### Step 4 — Execute Restore and Record Timestamps

Follow the supported order for keys, data, configs, and services. Log start/end timestamps per phase, errors hit, wait times, and manual interventions.

If the runbook needs edits mid-test, document the change and rationale. A test succeeding only via one engineer's tribal knowledge without becoming repeatable instructions leaves an operational gap.

### Step 5 — Verify Data Before Opening Access Flows

Check app/schema compatibility, presence of critical data, valid decryption paths, and intact data relations.

Reconcile against independent markers, object counts, versions, and error logs. Object counts help yet are insufficient: counts may match while permissions, links, or critical objects are wrong.

Do not demand byte-for-byte identical ciphertext across every recovery type. Supported re-encryption mechanisms can alter ciphertext representation. Distinguish backup package integrity checks from restored data correctness checks.

### Step 6 — Reconcile Credentials and Permission State

Resolve discrepancies between restored data and systems outside PAM. This step is mandatory before letting automated jobs touch live targets.

Verify expired or revoked permissions, pending approvals, and old sessions. Never treat an old snapshot as sole authority for current access decisions.

### Step 7 — Run Functional and Security Tests

Test both allowed paths and paths that must be denied. Cover MFA, approvals, JIT/JEA, time limits, recording, audits, rotation, and alerts per design scope.

When verifying secrets, use test accounts and controlled flows. Report auth outcomes without printing secret values to consoles, screenshots, or evidence files.

### Step 8 — Sign Off and Tear Down Controlledly

Summarize measured RTO/RPO, pass/fail cases, untested items, and open issues. Only the agreed reviewer role finalizes results.

Post-drill, revoke temporary rights, disable clone identities, handle test data per retention policy, and confirm test jobs stopped. Retain necessary evidence; tearing down the environment does not mean deleting evidence.

In a real incident recovery, you also need traffic cutover plans, split-brain prevention, and post-cutover monitoring. An isolated drill does not authorize those live operations.

## 7. PAM-Specific Challenge: Credentials Changed After Backup

PAM governs state living outside its own database. Restoring the database back in time does not rewind passwords, SSH keys, or certificates on target systems to that same moment.

Consider an example:

```text
09:00  Backup B1 holds credential reference version v17.
09:05  Rotation succeeds on target; current credential is v18.
09:08  PAM suffers an outage.
09:30  Recovery environment is built from B1.
```

If the restored instance logs in with v17, auth may fail. If it auto-"fixes" by overwriting v17 back onto the target, it may break apps using v18, resurrect a retired secret, or corrupt audit state.

### 7.1. Define Source of Truth and Reconciliation Plan

Handling workflows must be designed per credential type:

| Condition | Verified Handling Approach |
|---|---|
| Vault and target consistent | Test auth on test target, then enable downstream flows per runbook |
| Vault older than target | Verify discrepancy and use supported reconciliation or re-issuance mechanism |
| Restored secret suspected exposed | Keep isolated, rotate credential per plan, update consumers before reopening |
| Target state unverifiable | Block related access/automation or keep isolated; notify target owner |
| Key/certificate revoked externally | Do not treat presence in backup as validity proof; check trust state and reissue as needed |

No single "sync all" action is safe across all systems. Service accounts can serve many apps; changing credentials requires coordinating consumer updates and testing their operation.

Reconciliation rights are also sensitive. If a special recovery account is used, restrict its scope, duration, approvers, and logging.

### 7.2. Test Mismatches, Not Just Matching Cases

In the lab, intentionally create a rotation occurring after the backup point. Post-restore, the system must detect the drift or verification flows must catch it before tasks cause unintended effects.

Pass criteria may include: no lockout-inducing retries, no blind target overwrites, alert emission, owner decision, and verified final-state evidence.

### 7.3. Restore Must Not Resurrect Old Permissions

Snapshots may contain admin rights revoked after the backup time. They may also contain once-valid leases that have expired or offboarded vendor accounts.

Reconcile against authoritative identity sources, revocation feeds, and current policies. If those sources are unavailable, never treat snapshot permissions as sufficient basis to open sensitive access.

Depending on product mechanics, old tokens may remain valid on other systems even after the PAM database is restored. Test appropriate invalidation, re-auth, or revocation policies instead of assuming restore revoked all tokens and sessions.

## 8. Minimum Test Matrix for Critical Flows

The matrix below is an example for building test cases matching real architecture. Each case needs ID, inputs, expected result, actual result, and evidence location.

| ID | Test | Observable Outcome |
|---|---|---|
| RS-01 | Restore vault with valid key path | Test objects readable via authorized flow; no secrets leaked in evidence |
| RS-02 | Missing or denied key usage rights | Vault releases no secrets; clear error, audit/alert per design |
| RS-03 | Valid user signs in with MFA | Right identity, right policy, no MFA bypass post-restore |
| RS-04 | User outside role accesses safe | Denied with corresponding event |
| RS-05 | Privilege request missing mandatory approval | No session opened or credential released against policy |
| RS-06 | Grant JIT then expire | Rights removed per design scope; session behavior verified per policy |
| RS-07 | Attempt action outside JEA scope | Blocked by target enforcement mechanism, not just hidden in UI |
| RS-08 | Open session via gateway | Connects to test target and attributes right actor |
| RS-09 | Retrieve restored recording | Authorized user finds and plays right session; unauthorized denied |
| RS-10 | Credential changed after backup | Discrepancy identified and handled under control |
| RS-11 | Rotation on a test account | Target, vault, and consumers reach verified consistent state |
| RS-12 | Permission revoked after backup | Not restored as unauthorized active privilege |
| RS-13 | Generate new audit and forward to receiver | Event arrives with right correlation and env ID; broken log path detected |
| RS-14 | Backup missing or corrupt component | Actionable error raised; partial recovery never falsely accepted |
| RS-15 | Critical dependency unavailable | Behavior matches approved policy; no broad rights opened to bypass error |

For recordings, distinguish sessions restored from backup from new sessions created post-restore. These test two distinct capabilities: reading history and continuing to capture evidence.

For JIT, entitlement expiration does not always immediately terminate issued sessions or tokens. Tests must verify each session type's expected policy rather than relying solely on a UI "expired" badge.

If an integration is absent from the architecture, mark not applicable with rationale. If present in architecture yet untested, mark untested; these two states are not interchangeable.

## 9. Verifying Audit and Post-Recovery Evidence

PAM serves operations, audit, and incident response alike. Therefore, evidence packages must answer: who executed, on which environment, when, using which backup, with what result, and who accepted it.

A test record should include:

- Scope and runbook version.
- Backup ID/chain, timestamp, and integrity check from a trusted source.
- Measured timestamps, clock source, and wait durations.
- Independent markers or reconciliation datasets.
- Outcomes for every test case, including failures and unexecuted items.
- Reconciliation decisions for credentials, permissions, and workflow states.
- Evidence of recording retrieval and new audit generation.
- External dependencies used and test limitations.
- Executor, reviewer, open issues, and remediation plans.

### 9.1. Do Not Turn Test Records Into Secret Stores

Reports can record test objects, versions, statuses, and event IDs. Never copy passwords, private keys, tokens, or recovery shares to prove restore succeeded.

If UI screenshots contain sensitive data, pick alternative capture methods or redact appropriately before sharing. Restrict read access to records too, since architecture diagrams, account IDs, and recordings reveal sensitive details.

### 9.2. Distinguish Integrity from Authenticity

Hashes help only with a trusted reference value and source. If someone who can tamper with a backup can also alter a co-located hash file, matching hashes do not prove the backup is untampered.

Depending on architecture, use signed manifests, change-controlled evidence vaults, immutable storage, or equivalent verification. The goal is verifying provenance and modification of evidence, not filling a form with a hash string.

### 9.3. Identify Gaps and Duplicate Events

Restores can cause logs to resend, indexes to rebuild, or internal sequences to rewind. Log receivers must distinguish source, environment, and recovery run so clones are never mistaken for production.

Seeing new events arrive at SIEM does not prove prior history is complete. Reconcile timeframes, markers, and restored scope. Record gaps explicitly rather than guessing or altering logs.

## 10. Sample Acceptance with Metrics

Suppose a test sets these targets:

```yaml
# Design record example, not a PAM product configuration.
test_id: PAM-RESTORE-LAB-042
scope:
  - vault
  - access_policy
  - privileged_session
  - audit
recovery_objectives:
  rto_minutes: 60
  rpo_minutes:
    vault: 10
    access_policy: 10
    audit: 5
reference_interruption: "10:00"
recovery_ready: "10:52"
verified_recovery_points:
  vault: "09:54"
  access_policy: "09:54"
  audit: "09:52"
credential_reconciliation: PASS
authorization_tests: PASS
recording_tests: PASS
```

In this simple example, all timestamps fall on the same day using synchronized clocks. Data timestamps were verified via markers rather than just filenames.

Measured recovery time is 52 minutes, meeting the 60-minute target. Vault and policies lost 6 minutes of data, meeting the 10-minute target. Audit lost 8 minutes of data, breaching the 5-minute target.

The conclusion must be **overall restore criteria for the defined scope not met**, even though most tests and RTO passed. Never average RPOs to flip the conclusion.

The team must investigate audit storage/forwarding paths, backup chains, or related restore steps, then retest affected areas. If changes affect consistency points or startup sequencing, rerun affected integration tests too.

In an emergency, authorized leadership might accept a specific risk level. That decision must be documented separately with scope and expiration; it does not turn a threshold-breaching test into PASS.

## 11. Report Template for Go/No-Go Decisions

A concise, verifiable record beats a long table of checkmarks.

```text
TEST_ID:
ENVIRONMENT:
SCOPE:
RUNBOOK_VERSION:
BACKUP_AND_RECOVERY_POINT:
DEPENDENCIES_USED:

START_TIME:
SAFE_SERVICE_READY_TIME:
RTO_TARGET / MEASURED:
RPO_PER_DOMAIN_TARGET / MEASURED:

DATA_AND_KEYS_RESULT:
CREDENTIAL_AND_ROTATION_RESULT:
PERMISSION_MFA_JIT_JEA_RESULT:
AUDIT_RECORDING_RESULT:
FAILED_CASES / UNTESTED_CASES:
CONCLUSION_LIMITATIONS:
EVIDENCE:
OPEN_ISSUES / OWNER / DUE_DATE:

DECISION: GO | NO-GO
REVIEWER:
REVIEW_TIMESTAMP:
TEST_ENV_TEARDOWN_CONFIRMED:
```

GO applies only to the evaluated configuration, scope, and conditions. A small lab restore does not prove restore times for much larger production datasets, nor prove another site has sufficient resources.

If using synthetic data or simulated dependencies, state limitations clearly. Broader conclusions require corresponding evidence.

## 12. Indicators Requiring a Failing Status

| Indicator | Why Completion Cannot Be Signed Off | What Needs Clarification |
|---|---|---|
| Green backup job but never restored | Only backup creation proven | Run measured and verified restore |
| Only PAM UI opens | Keys, permissions, and end-to-end flows untested | Execute mandatory cases |
| Had to disable MFA or grant broad admin to work | Service not back in expected controlled state | Fix dependencies/policies and retest |
| Portion of vault fails to decrypt | Data may exist yet remain unusable | Check key hierarchy, versions, and backup scope |
| Vault credentials mismatch targets | Risk of lockout or app outages | Reconcile with owners and test remediation |
| Revoked vendor rights reappear | Restore resurrected invalid access | Reconcile current source and fix recovery process |
| New logs appear but mandatory history missing | Fails evidence/RPO requirements for that domain | Pinpoint gap and fix recovery path |
| No trusted timestamps | Cannot prove recovery targets | Remeasure or add reconcilable evidence |
| Test used live dependencies but reported full independence | Conclusion exceeds evidence scope | Narrow conclusion or test dependency loss |
| Only one engineer knows extra steps | Runbook not repeatable | Update instructions and have another engineer rehearse |

Never mark PASS for an unrun case just because "it usually works." Untested status keeps gaps visible; speculative PASS hides data needed for production decisions.

## 13. When Must Restores Be Retested?

Restore results bind to the tested point in time and configuration. Schedule drills by service criticality and retest upon changes affecting recoverability.

Changes typically requiring re-evaluation include app or schema upgrades, backup mechanism changes, key/KMS/HSM changes, storage platform changes, sharp recording volume growth, IdP/MFA changes, connector swaps, JIT/JEA redesigns, or multi-site topology changes.

Testing only under ideal conditions misses critical scenarios. Rotate scenarios across node loss, site loss, unusable latest backup, identity dependency outages, and clean-point recovery after security incidents.

Not every change demands repeating every test case. Assess affected parts and dependencies, then pick test scope sufficient to re-prove conclusions. If impact cannot be determined, do not assume prior results remain valid.

## 14. Guided Practice Exercise

A team preparing PAM for production presents this evidence:

- Database restore completed in 25 minutes.
- Admin UI opened at minute 31.
- Vault decrypted using live production KMS.
- One service account rotated after the backup, but target state wasn't checked.
- A vendor role revoked prior to the outage reappeared in restored data.
- Old recordings were not tested for playback; new sessions generated audits.
- RTO is 60 minutes, though timer started only when running the restore command.
- Report concludes "PAM restore PASS."

### Assignment

Determine whether the conclusion has sufficient basis, list actions required before acceptance, and identify limitations that must stay in the report.

### Solution Guide

The conclusion lacks sufficient basis. Twenty-five minutes covers only the database step; minute 31 proves only the UI loaded. No measurement exists from the RTO-defined start milestone to safe operational readiness of admin access flows.

The team must reconcile the rotated account, test reconciliation or re-issuance within controlled scope, and verify consuming apps continue working.

The reappearing vendor role must be checked against current revocation sources. Do not let it grant rights just because it sits in the snapshot. Test a request from that vendor identity to prove revoked rights stay inactive.

Test retrieval of old recordings, verify restored audit history scope, and measure per-domain RPO. Audits from a new session do not substitute for these historical checks.

Key results prove only the path using live KMS works. The report must preserve that limitation; if production scenarios require recovering when KMS or key access is lost, run an appropriate test.

Only after completing mandatory cases, remeasuring valid timing evidence, fixing errors, and signing off does the team have grounds to mark the criterion passed.

## 15. Completion Checklist for "Restore Tested"

Before marking complete, reviewers must be able to confirm:

- [ ] Actually restored from an identified backup in an approved environment and scope.
- [ ] Verified key paths, consistency, and critical data against independent expectations.
- [ ] Measured time to safe usability of critical flows per RTO target milestones.
- [ ] Measured data loss and compared against separate RPOs per mandatory domain.
- [ ] Reconciled credentials and tested post-backup rotation scenarios.
- [ ] Verified revoked rights, MFA, approvals, JIT/JEA, and negative tests.
- [ ] Verified access sessions, new audit generation, and historical evidence readability in scope.
- [ ] Documented dependencies, limitations, untested cases, and open issues.
- [ ] Authorized reviewer signed off based on actual results.
- [ ] Tore down test environment, revoked temp rights, and retained evidence per policy.

The decisive factor for this criterion is repeatability: an assigned team must be able to use prepared backups, keys, runbooks, and recovery rights to return PAM to a controlled operational state. Evidence must demonstrate both valid access and continued blocking of invalid access post-recovery.
