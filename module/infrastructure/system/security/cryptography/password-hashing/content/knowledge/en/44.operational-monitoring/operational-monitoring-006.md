# Measuring Rehash Progress: Tracking Credential Migration to the Current Password Hashing Policy

> **Chapter:** Operational Monitoring
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — mastering how to store and verify passwords securely against offline guessing threats, and distinguishing password hashing from general encryption.
>
> **Objective:** Accurately measure the upgrade progress of password hashes from legacy algorithms or cost profiles to the current policy. Know how to build inventories and denominators, distinguish rehash attempts from successful commits, track active/dormant cohorts, conflicts, and errors; and design metrics, dashboards, alerts, completion estimates, and runbooks without exposing passwords, hashes, or identifying information.

## 1. What Is Rehash Progress and Why Measure It?

**Rehash progress** is the degree to which credentials have transitioned from a legacy password hashing policy to the current policy. This typically occurs when a user logs in successfully: the application verifies the password against the old record, creates a new hash under the current policy, and updates the record.

A system may already support Argon2id yet still hold many legacy bcrypt or PBKDF2 records. Deploying new code does not convert those records automatically. Without measuring inventory and actual rehash velocity, operations does not know:

- How many credentials still use legacy schemes or cost profiles?
- How many records already meet the current policy?
- What is the hourly/daily rehash commit rate?
- How many successful logins still go through legacy verifiers?
- How many rehashes fail, get deferred, or lose races against password resets/changes?
- Do dormant cohorts still make up most of the backlog?
- When can legacy verifiers be retired?
- Does the rehash workload increase login latency or create CPU/RAM pressure?

**Rehash progress is a credential lifecycle indicator**, not a count of successful logins or hash function calls. A rehash counts as complete only when the new record has been written and the transaction has committed successfully.

### Distinguishing Concepts

| Concept | Meaning |
| --- | --- |
| **Password verify** | Checking the candidate password against the stored hash. |
| **Rehash needed** | The current record no longer meets the target policy. |
| **Rehash attempt** | The application starts generating a new hash after the old password verified successfully. |
| **Rehash commit** | The new record and related metadata have been stored successfully. |
| **Rehash conflict** | The credential revision/hash changed before the update, e.g., due to a concurrent password reset. |
| **Rehash deferred** | The upgrade was postponed due to capacity, policy, or authentication flow. |
| **Legacy backlog** | Credentials remaining to be upgraded or handled under the migration plan. |

Do not substitute rehash attempt for rehash commit. If the KDF finishes generating a new hash but the database transaction fails, the credential remains on the old policy.

## 2. Classifying Credential States Before Computing Progress

Accurate measurement requires a stable classification rule. Checking only the algorithm name is insufficient: an Argon2id record may still use a lower memory/time cost than the current policy.

A classification model may include:

| State | Definition | Action |
| --- | --- | --- |
| **current** | Scheme, version, parameters, salt/digest profile, and input profile meet the current policy. | No rehash needed. |
| **legacy_supported** | Valid record, verifier still supported, but scheme or cost is no longer the target. | Can rehash after successful password verification. |
| **unsupported** | Scheme/version lacks a reader or metadata cannot be processed safely. | Investigate, recover, or perform controlled reset. |
| **metadata_missing** | Missing mandatory policy/input/pepper metadata needed to select the right verifier. | Restore metadata with evidence or recover. |
| **corrupt** | Record is damaged, malformed, or unparseable. | Fail closed and handle per incident/recovery policy. |
| **excluded** | Credential outside migration scope, e.g., account/service credentials with separate policies. | Track separately with documented exclusion reason. |

**`current` is a policy-based state**, not merely scheme-based. For example, Argon2id with old `m/t/p` values may still be `legacy_supported`; bcrypt with a cost lower than the internal standard may also require rehashing even though the verifier still works.

### Classification Sources

Prefer explicitly managed metadata:

- Scheme and algorithm version in the encoded hash or corresponding column.
- Policy version recorded when the credential was created.
- Input profile version if password bytes are normalized by version.
- Pepper key version if the application uses a pepper.
- Parameter inspection results from a supported parser/library.
- Current service rules determining `needs-rehash`.

Do not parse strings with simple regexes and conclude a record meets policy. Use the password hashing library's parser and APIs; a policy guard must validate scheme, version, and cost before running the KDF.

## 3. Choosing the Measurement Unit and Inventory Scope

Before building dashboards, answer the question: **are we counting credential records or users?**

If each user has one password credential, the two numbers may be close. However, a system may have multiple credential records per user, merged accounts, tenant memberships, or service identities. Therefore, define the unit explicitly.

Recommendations for password rehashing:

- The primary unit is **one active password credential record**.
- Count only records within the password login scope undergoing migration.
- Exclude WebAuthn/passkeys, API keys, or OAuth tokens as password credentials.
- Disabled, deleted, suspended, or service accounts must have explicit include/exclude rules.
- If a user has multiple valid password credentials, count each record separately; dashboards may show unique user counts in a separate report.

### Scope Must Be Recorded

An inventory snapshot should store:

- Snapshot timestamp.
- Covered environment/region or shards.
- Included credential types and account states.
- Target policy version.
- Counts for `current`, `legacy_supported`, `unsupported`, `metadata_missing`, `corrupt`, and `excluded`.
- Exclusion rules and rationale.
- Total records and total users if both are reported.

Do not compare two snapshots with different scopes as if percentage shifts came from rehashing. For instance, if a new snapshot starts excluding disabled accounts, the `current` ratio can rise even if zero records were rehashed.

## 4. Denominators: Avoiding Misleading Progress Percentages

A dashboard displaying only "Rehash 85%" without specifying the denominator is easily misunderstood.

Report **two separate perspectives**:

### Live Policy Coverage

Measures the proportion of active credentials meeting the current policy at snapshot time:

\[
\text{Live coverage} =
\frac{\text{current}}
{\text{current}+\text{legacy supported}+\text{unsupported}+\text{metadata missing}+\text{corrupt}}
\times 100\%
\]

This formula includes records requiring manual intervention in the denominator so problems do not vanish from dashboards. `excluded` credentials are reported separately with a documented reason.

### Baseline Cohort Rehash Progress

Capture an initial set of legacy credentials as a baseline. Track how many credentials in that set have been successfully rehashed:

\[
\text{Baseline rehash progress} =
\frac{\text{baseline credentials successfully rehashed}}
{\text{initial eligible legacy baseline}}
\times 100\%
\]

Keep the baseline denominator fixed throughout the migration. Credentials later deleted, revoked, or removed from scope must be reported separately as lifecycle removals; do not silently subtract them from the baseline to inflate the percentage artificially.

### Numbers That Should Be Displayed Side by Side

- Live current coverage (%).
- Current credential count.
- Legacy supported backlog.
- Unsupported/corrupt/metadata-missing count.
- Baseline cohort rehash commits (% and count).
- Lifecycle removals from baseline.
- Newly created credentials under the current policy.
- Newly created credentials still on legacy due to rollbacks or old services (if any).

**Do not mix newly created credentials with rehashed legacy credentials** if the goal is measuring migration effectiveness for the legacy cohort. Both increase the `current` count, but only one reflects rehash progress.

## 5. Inventory Snapshots: Counting States Accurately

Inventory should be computed from the authoritative credential data source, not inferred from login counts or telemetry events.

Illustrative schema example:

~~~sql
SELECT
    scheme,
    policy_version,
    credential_state,
    COUNT(*) AS credential_count
FROM password_credentials
WHERE credential_type = 'password'
  AND deleted_at IS NULL
  AND migration_scope = 'password-v2'
GROUP BY
    scheme,
    policy_version,
    credential_state
ORDER BY
    scheme,
    policy_version,
    credential_state;
~~~

Table/column names are illustrative. In real systems, `current`/`legacy` states may be derived from policy metadata or an inventory job using the same library/parser as the application.

### Requirements for Inventory Jobs

- Run read-only against the designated data source.
- Record snapshot timestamp and consistent scope.
- Use pagination/batching to avoid full-table memory loads.
- Never output passwords, encoded hashes, salts, digests, peppers, or raw identifiers.
- Do not execute KDFs on every record just to count; inventory usually only needs guarded metadata/parameter inspection.
- Record malformed, unsupported, and missing-metadata records separately.
- Monitor replica lag if inventory runs on a read replica.
- If a scan fails to cover all shards/partitions, mark the snapshot incomplete.
- Do not treat query timeouts or missing shards as an inventory of 0.

If the library must parse encoded hashes to determine policy, the parser must enforce input length and resource bounds; never call verify/KDF inside an inventory job.

## 6. Rehash-on-Login: The Natural Source of Progress

In most systems, the server does not know a user's plaintext password when they are not logging in. Because password hashing is one-way, the application **cannot convert an old hash into a new hash by simply hashing the encoded hash**.

The typical rehash-on-login flow is:

1. Receive candidate password from login request.
2. Read credential record and metadata.
3. Verify candidate using the supported legacy verifier.
4. On mismatch, end login; do not rehash.
5. On match and if the record needs an upgrade, compute a new hash under the current policy with a fresh salt.
6. Update the record using a transaction/CAS conditioned on the credential revision or old hash.
7. Increment the successful rehash counter only after commit.
8. Continue account state, MFA, session, and remaining login checks per policy.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Auth service
    participant V as Legacy verifier
    participant K as Current KDF
    participant D as Credential DB
    U->>A: Login with candidate password
    A->>D: Read hash and revision
    D-->>A: Legacy hash, revision 12
    A->>V: Verify candidate
    V-->>A: Match
    A->>K: Hash candidate under new policy
    K-->>A: New encoded hash
    A->>D: CAS update if revision is still 12
    D-->>A: Commit succeeded
    A-->>U: Continue MFA/session policy
~~~

If the password is wrong, never generate a new hash from the candidate. If the update conflicts, never overwrite the newer credential.

## 7. Attempt, Commit, Conflict, and Failure: Measuring Every State

To understand why the backlog is shrinking or stalling, separate each step.

| Event | When Recorded | Does It Reduce Backlog? |
| --- | --- | --- |
| **legacy_login_verified** | Candidate password matched a legacy record. | No. |
| **rehash_attempt_started** | After successful verify, before creating the new hash. | No. |
| **rehash_hash_generated** | New KDF produced the encoded hash in memory. | No. |
| **rehash_commit_succeeded** | Database transaction/CAS committed. | Yes. |
| **rehash_cas_conflict** | Revision/hash changed before the update. | No; re-read new state. |
| **rehash_kdf_failed** | New KDF failed or resource budget rejected it. | No. |
| **rehash_storage_failed** | DB write/transaction failed. | No. |
| **rehash_deferred** | Intentionally postponed due to capacity/policy. | No. |
| **rehash_not_needed** | Record already meets the current policy. | No backlog reduction needed. |

### Key Points

- Do not increment the commit counter before the transaction commits.
- Do not treat `hash_generated` as migrated.
- Do not increment the attempt counter on every HTTP retry if the same logical operation is deduplicated; choose semantics and document clearly.
- A CAS conflict is not necessarily a security error. A concurrent password reset/change may have updated the credential first.
- If the post-conflict record is already `current`, the backlog actually shrank via another flow; the inventory snapshot will reflect this. Do not credit a commit to the worker that lost the race.
- Separate KDF, DB, KMS/pepper, and serialization errors to locate the exact bottleneck.
- Do not merge rehash failures into password mismatches; the two events have different operational meanings.

## 8. CAS and Correctness Under Concurrent Password Resets/Changes

A login may read a legacy hash, verify successfully, and start rehashing. Meanwhile, the user or a recovery flow might change the password. If login writes the new hash without checking the revision, it can overwrite the new password.

Example:

~~~text
Initial credential:
    revision = 12
    hash = legacy_hash

Login request:
    reads revision 12
    verifies old password successfully
    generates current_hash

Password reset:
    writes reset_hash
    revision = 13
    commits

Login request:
    CAS expected_revision = 12
    update fails
~~~

The correct result is **not overwriting revision 13**. The system re-reads state per policy and does not issue a session based solely on a stale snapshot if the credential changed in a way that invalidates that authentication.

### Metrics for Race Conditions

- CAS attempts.
- CAS commits.
- CAS conflicts.
- Conflict reason from a finite enum: `password_changed`, `revision_changed`, `concurrent_rehash`, or `stale_record`.
- Retry/read-after-conflict count.
- Post-conflict credential state if safely determinable.

Do not include user ID, email, or encoded hash in metric labels. Rising conflict rates may indicate high password reset/change traffic, duplicate logins, or transaction contention; analyze by cohort and endpoint.

## 9. Core Metrics for Measuring Rehash Progress

Maintain separate inventory gauges and event counters.

| Suggested Metric | Type | Meaning |
| --- | --- | --- |
| `password_credential_inventory{state,scheme,policy_version}` | Gauge | Credential count by state in the latest snapshot. |
| `password_rehash_baseline_credentials{state}` | Gauge | Baseline cohort record count by migration status. |
| `password_rehash_attempts_total{from_scheme,to_scheme,source}` | Counter | Number of rehashes started. |
| `password_rehash_commits_total{from_scheme,to_scheme,source}` | Counter | Number of successful rehash commits. |
| `password_rehash_failures_total{reason,from_scheme}` | Counter | Rehash errors by cause category. |
| `password_rehash_conflicts_total{reason}` | Counter | CAS/revision conflicts. |
| `password_rehash_deferred_total{reason}` | Counter | Deferred rehashes. |
| `password_legacy_login_total{scheme,policy_version}` | Counter | Successful logins via legacy verifiers. |
| `password_rehash_duration_seconds{from_scheme,to_scheme}` | Histogram | Duration of the rehash path or defined hash/write portion. |
| `password_rehash_inflight` | Gauge | Number of currently running rehashes. |
| `password_rehash_queue_depth` | Gauge | Number of queued rehashes if using a worker queue. |

Metric names are suggestions. Pick a consistent naming convention and clearly define units, increment points, reset behavior, and scrape scope.

### Label Cardinality

Use only labels with finite, controlled values:

- `scheme`: `argon2id`, `bcrypt`, `scrypt`, `pbkdf2`.
- `state`: `current`, `legacy_supported`, `unsupported`, `corrupt`, `metadata_missing`.
- `source`: `login`, `password_change`, `password_reset`, `admin_recovery`, `migration_worker`.
- `reason`: `kdf_error`, `storage_error`, `cas_conflict`, `capacity_deferred`, `key_unavailable`.
- `policy_version`: short, finite identifier, not a free-form string from records.

**Never use** email, username, user ID, arbitrary tenant ID, IP, password, PHC string, salt, digest, pepper, or request ID as metric labels. If tenant-level breakdown is needed, use controlled cohorts/tiers or access-restricted dashboards with proper aggregation.

## 10. PromQL: Backlog, Coverage, and Commit Throughput

The queries below are illustrative; match them to your actual metrics.

### Remaining Legacy Credentials

~~~promql
sum(password_credential_inventory{state="legacy_supported"})
~~~

### Current Policy Coverage

~~~promql
100 *
sum(password_credential_inventory{state="current"})
/
clamp_min(
  sum(password_credential_inventory{
    state=~"current|legacy_supported|unsupported|metadata_missing|corrupt"
  }),
  1
)
~~~

This query is meaningful only if the inventory snapshot covers the full scope and all states use the same credential unit. Excluded records are omitted from the denominator but must be reported separately.

### Rehash Commits per Hour

~~~promql
sum by (from_scheme, to_scheme) (
  increase(password_rehash_commits_total[1h])
)
~~~

### Commit-to-Attempt Ratio

~~~promql
sum(increase(password_rehash_commits_total[24h]))
/
clamp_min(
  sum(increase(password_rehash_attempts_total[24h])),
  1
)
~~~

This is the **attempt-to-commit ratio**, not the percentage of backlog completed. Attempts and commits can straddle window boundaries for long-running operations; check duration and in-flight counts before concluding an error.

### Rehash Failure Rate

~~~promql
sum(increase(password_rehash_failures_total[24h]))
/
clamp_min(
  sum(increase(password_rehash_attempts_total[24h])),
  1
)
~~~

If one operation can emit multiple failure events, deduplicate or define metrics so each attempt has at most one terminal outcome. Otherwise, the ratio can exceed 100%.

### Legacy Login Rate

~~~promql
sum by (scheme) (
  rate(password_legacy_login_total[1h])
)
~~~

Legacy login rate shows ongoing login activity through old verifiers. It is not the remaining legacy credential count: one account can log in repeatedly while dormant accounts emit no events.

## 11. Which Panels Should a Dashboard Have?

An operational dashboard should show **backlog size, burn-down rate, and login impact**.

| Panel | Content | Question Answered |
| --- | --- | --- |
| Live inventory by state | Current/legacy/unsupported/corrupt. | How many records remain in each category? |
| Current policy coverage | Percentage `current` of in-scope inventory. | What share of credentials meets policy? |
| Baseline cohort progress | Migrated commits / initial eligible baseline. | How far has the initial migration cohort progressed? |
| Legacy backlog trend | Legacy count by snapshot/time. | Is the backlog shrinking, flat, or growing? |
| Rehash commits rate | Commits per hour/day by scheme. | What is the actual completion velocity? |
| Attempts vs commits | Both counters over the same window. | Are there many attempts with few commits? |
| Failure/conflict reasons | KDF/storage/CAS/pepper/capacity. | Why are rehashes failing to complete? |
| Legacy login rate | Logins via legacy schemes/policies. | How active are legacy users? |
| Dormant cohort | Legacy grouped by last-login age bucket. | How much backlog is unlikely to migrate via login? |
| Rehash latency and in-flight | Histogram/gauge. | How does rehashing affect latency and capacity? |
| Auth SLO overlay | Login p95/p99, success, 429/503. | Is migration degrading logins? |

### Useful Filters

- Environment and region.
- `scheme`/`from_scheme`/`to_scheme`.
- Policy version.
- Source flow: login, reset, change, recovery.
- Cohort last-login age bucket.
- Current vs. baseline inventory.
- Migration release/canary window.

Filters must have low cardinality. Do not include personal identifiers on general dashboards.

## 12. Estimating Time to Completion (ETA)

A simple estimate:

\[
\text{ETA days} =
\frac{\text{remaining eligible legacy credentials}}
{\text{sustainable successful rehash commits per day}}
\]

For example, if 120,000 eligible legacy credentials remain and the system commits an average of 4,000 rehashes/day:

\[
120{,}000 / 4{,}000 = 30 \text{ days}
\]

This is only a **linear estimate**, not a commitment. Rehash-on-login depends on returning users, so throughput typically slows down once the active group migrates and mostly dormant accounts remain.

### Making ETAs More Reliable

- Use a multi-day moving average, not a single peak hour.
- Separate rehashes from logins, password resets/changes, and recovery.
- Exclude retries/conflicts from commit throughput.
- Track backlog by last-login age bucket.
- Compute rates separately for active and dormant cohorts.
- Display a range or confidence band when traffic fluctuates.
- Do not extrapolate if the commit rate is dropping sharply or policy rollout just began.
- Show "ETA unknown" when data is insufficient or zero commits occur in the observation window.

If rehashing occurs only on login, the dormant backlog may never reach zero. A separate plan is needed—such as prompting a reset on next access, notifications, session step-up, or policy-based credential deprecation; you cannot compute a new hash from an old hash without the plaintext password.

## 13. Cohort Analysis: Active, Dormant, and Legacy Profiles

A total backlog number does not tell you how easy or hard the remaining portion is to migrate.

Cohorts can be segmented by time since last login:

| Cohort | Example Classification | Operational Meaning |
| --- | --- | --- |
| **Recently active** | Login within the last 30 days. | High likelihood of rehash-on-login. |
| **Occasionally active** | Login 31–90 days ago. | Progress depends on usage cycle. |
| **Dormant** | Login 91–365 days ago. | Needs reminder/reset plan or acceptance of long tail. |
| **Long dormant** | No login over 365 days or never logged in. | Unlikely to self-migrate; needs lifecycle/recovery policy. |

Thresholds are examples. Choose them based on user behavior, retention rules, and product lifecycle.

### Cohort Analysis by Scheme

A dashboard might reveal:

- Remaining legacy bcrypt is concentrated in the long-dormant group.
- Legacy PBKDF2 is dropping rapidly due to the active cohort.
- Legacy Argon2id persists because an older cost was below the current policy.
- Unsupported records cluster in an old import batch.

From there, determine the migration path and retirement deadline for each verifier. Do not force all dormant users to change passwords merely to make a chart hit 100% if risk assessment does not require it.

## 14. Rehash Impact on Capacity and Login Latency

Rehash-on-login usually adds a new hash computation after legacy verification succeeds. A successful legacy login may consume:

1. One verification under the old scheme/cost.
2. One hash computation under the new policy.
3. One database write/CAS.
4. Potentially an additional key lookup if pepper is used.
5. Logging/metrics and session operations.

Thus, as the rehash rate rises, KDF operations/sec can increase even if login RPS remains flat.

### Metrics to Monitor Simultaneously

- Rehash in-flight count and duration.
- KDF verify duration by `from_scheme`.
- KDF hash-new duration by `to_scheme`.
- CPU/RSS/queue and KDF semaphore utilization.
- Login p95/p99 and session-issuance rate.
- CAS conflicts and DB write latency.
- KMS/pepper provider latency if applicable.

### Load Control

- Set a shared KDF concurrency budget or allocate explicitly between interactive verify and hash.
- Isolate background work from the login path.
- Allow deferring rehash when capacity exceeds thresholds, if policy permits and the just-verified credential remains valid.
- Never allow unbounded rehash queues.
- Never lower the new hash's cost just to catch up on progress.
- Never run batch "rehash old hashes" jobs because you lack the original passwords.

The objective is raising `current` coverage without degrading login SLOs or creating a KDF DoS.

## 15. Instrumentation: Placing Counters at the Right Moment

Illustrative pseudocode example:

~~~python
def login_and_maybe_rehash(identifier, candidate_password):
    credential = repository.get_password_credential(identifier)

    if credential is None:
        return verify_dummy_and_return_generic(candidate_password)

    verified = verifier.verify(
        candidate_password,
        credential.encoded_hash,
        input_profile=credential.input_profile,
        pepper_version=credential.pepper_version,
    )

    if not verified:
        return generic_invalid_credentials()

    if not policy.needs_rehash(credential):
        return continue_account_mfa_and_session_checks(credential)

    metrics.rehash_attempt_started(
        from_scheme=credential.scheme,
        to_scheme=policy.current_scheme,
        source="login",
    )

    try:
        new_record = hasher.hash_new(
            candidate_password,
            policy=policy.current,
            input_profile=policy.current_input_profile,
        )

        committed = repository.compare_and_swap_credential(
            credential_id=credential.id,
            expected_revision=credential.revision,
            expected_encoded_hash=credential.encoded_hash,
            new_record=new_record,
        )

        if committed:
            # Increment only after transaction commit.
            metrics.rehash_commit_succeeded(
                from_scheme=credential.scheme,
                to_scheme=new_record.scheme,
                source="login",
            )
        else:
            metrics.rehash_conflict(reason="credential_changed")

    except KdfCapacityExceeded:
        metrics.rehash_deferred(reason="capacity")
    except PepperProviderUnavailable:
        metrics.rehash_failed(reason="pepper_unavailable")
    except StorageUnavailable:
        metrics.rehash_failed(reason="storage_error")

    return continue_account_mfa_and_session_checks(credential)
~~~

This is **pseudocode**, not a ready-made API. Real systems must define the policy when rehashing fails: either continue login if the old password verified and the credential has not been revoked, or require retry/step-up per security policy. Never issue a session from a stale credential snapshot if a concurrent password reset/change occurred.

### Instrumentation Rules

- Increment the attempt counter only after the old password verified and rehashing actually begins.
- Increment the commit counter only after database commit.
- Increment the failure counter only for classified terminal failures.
- Do not count deferred rehashes as failures when policy intentionally postpones them.
- Treat CAS conflict as a separate outcome.
- Each logical attempt has at most one terminal outcome.
- Never put candidate passwords, encoded hashes, or credential IDs into events/metrics.
- If the transaction commits while metric export fails, the inventory snapshot remains the final source of truth; metric events must not dictate credential state.

## 16. Checking Consistency Between Event Metrics and Inventory

Counters show events occurring; inventory shows current state. Both sources must be reconciled.

Example over one day:

- Rehash attempts: 10,000.
- Hashes generated: 9,900.
- Commit successes: 9,700.
- CAS conflicts: 150.
- KDF/storage failures: 50.

You cannot conclude the backlog shrank by 9,700 if that same day saw new credentials created, password resets/changes, account deletions, rollbacks, or an old writer creating legacy records. The inventory snapshot reveals actual state counts.

### Reconciliation

Periodically:

1. Take an inventory snapshot under the same scope.
2. Compare against the previous snapshot.
3. Reconcile commits, credential creations, password resets/changes, lifecycle removals, and policy changes.
4. Investigate unexplained discrepancies.
5. Verify a sample of records with a guarded parser/policy check without logging hashes.
6. Record reconciliation status and snapshot timestamp.

Do not expect counters to match inventory deltas exactly when other events also alter state. Use a reconciliation equation accounting for all inflows and outflows:

\[
\text{Legacy}_{t+1} =
\text{Legacy}_{t}
+ \text{New legacy writes}
- \text{Rehash commits}
- \text{Lifecycle removals}
+ \text{Reclassified into legacy}
\]

If a policy rollout changes, some records previously considered `current` may become `legacy` under the new policy; record that reclassification separately.

## 17. Operational Alerting

Alerts should be based on trends and meaningful conditions, not merely a single counter incrementing.

| Alert | Example Condition | Meaning |
| --- | --- | --- |
| **Legacy backlog stalled** | Backlog remains large while commits stay near 0 over a long window. | Rehash path not running or cohort inactive. |
| **Rehash failure elevated** | Failure/attempt ratio exceeds operational threshold. | KDF, DB, pepper, or storage failures. |
| **CAS conflict spike** | Conflict rate rises abnormally. | Concurrent resets/changes/rehashes or transaction contention. |
| **Unsupported credentials present** | `unsupported`/`corrupt`/`metadata_missing` count > 0. | Records need manual/recovery handling. |
| **Legacy login remains high** | Legacy login rate fails to decline during rollout. | Reader/writer policy or migration coverage issue. |
| **Rehash latency high** | p95 hash-new/CAS duration exceeds SLO. | Rehashing slowing down logins or DB. |
| **KDF capacity pressure** | In-flight/queue/RSS near limits. | Rehashing may contend with login verification. |
| **Inventory stale/incomplete** | Snapshot overdue or missing shards. | Progress dashboard is no longer trustworthy. |
| **New legacy writes** | Current rollout active yet legacy records are still written. | Old writer, rollback, or un-updated service. |

Specific thresholds must be grounded in baselines, SLOs, backlog size, and traffic. Avoid alerting on "commit rate = 0" when there is no login traffic; combine legacy backlog, login attempts, and snapshot age.

## 18. Rollout and Retiring Legacy Verifiers

A migration plan typically proceeds in stages:

1. **Inventory:** identify current schemes/costs/profiles and record counts by cohort.
2. **Reader compatibility:** deploy verifiers supporting both current and legacy formats fleet-wide.
3. **Current writer:** ensure signups, password changes/resets, and recovery create records under the new policy.
4. **Canary rehash:** enable rehash-on-login for a small cohort; monitor commits, conflicts, errors, and login SLOs.
5. **Progressive rollout:** expand across regions/tenants/cohorts with a rollback plan.
6. **Dormant-account plan:** define how to handle records not rehashed because users never log in.
7. **Legacy backlog review:** confirm `unsupported`/`corrupt` records and exceptions have owners/recovery paths.
8. **Retirement criteria:** retire old verifiers only after reviewing inventory, backup/restore, rollbacks, and retention policies.

### Pre-Retirement Criteria

- No active credentials in scope require the old verifier, or approved exceptions/recovery exist.
- No old writers remain that produce legacy records.
- Standby/rollback versions do not unexpectedly depend on old formats.
- Backup/restore retention has been evaluated: restoring an older snapshot could reintroduce legacy records.
- All batches/tenants/regions have been reconciled.
- Security owner approves the retirement timing.
- Alerts exist in case legacy logins or legacy writes reappear.

Do not delete legacy verifier code simply because one snapshot shows 100% `current`. Review snapshot coverage, backup lifecycles, replica lag, rollback windows, and credential write sources.

## 19. Dormant Accounts: Why Backlog May Never Reach Zero

Rehash-on-login receives a candidate password only when the user logs in. For dormant accounts, the server holds only the one-way encoded hash; it cannot compute a new policy hash from the old record.

Options depending on risk and product policy:

- Keep the legacy verifier during an approved transition period.
- Require a password reset when the user returns.
- Force step-up/recovery if the credential is too old or uses a deprecated scheme.
- Disable/revoke the account per account lifecycle policy if eligible.
- Send notifications or prompts to update credentials per product workflows.
- Handle service accounts with a separate rotation workflow, owner, and downtime plan.

**Do not treat dormant accounts as migrated** just because they generate no login events. Likewise, never re-hash an old encoded hash: the result is not equivalent to hashing the original password and breaks verification.

Dashboards must show the dormant backlog separately and document its handling policy. If the migration goal requires retiring a legacy algorithm by a deadline, a stronger plan than pure rehash-on-login is required.

## 20. Practical Scenario: Attempts Rise While Backlog Does Not Shrink

A dashboard shows 20,000 rehash attempts this week, yet the legacy inventory dropped by only 2,000. Do not immediately blame broken counters; inspect the entire flow.

### Investigation

1. Compare attempts against commits, not attempts against inventory reduction.
2. Check CAS conflicts, storage failures, KDF failures, and deferred counts.
3. Check whether attempts double-increment when clients/gateways retry the same logical login.
4. Verify whether transactions actually commit or if metrics increment before commit.
5. Check whether concurrent password resets/changes are causing CAS conflicts.
6. Check whether the current writer created new records during the same period.
7. Check whether an older service/region is still writing legacy hashes.
8. Verify inventory snapshots use identical scope, full shard coverage, and the same policy version.
9. Check whether the baseline cohort and live inventory are being mixed.
10. Verify whether deleted/revoked credentials are accounted for separately as lifecycle removals.

### Actions

- Fix commit counter increments to fire after transaction commit.
- Deduplicate logical attempts or distinguish retries.
- Investigate CAS conflicts and stale revisions.
- Update writer policies in services still writing legacy hashes.
- Reconcile inventory with a complete snapshot.
- Separate the dormant backlog from the active cohort.
- Adjust ETA based on actual commit throughput.
- Never increase KDF concurrency unboundedly just to boost commit rates.

## 21. Production Checklist

1. **Define scope and unit:** credential record vs. user; which account states are included.
2. **Classify `current`/`legacy`/`unsupported`/`corrupt`/`metadata_missing`/`excluded`** by policy version, not just scheme.
3. **Maintain complete inventory snapshots**, with timestamp, shard coverage, and scope recorded.
4. **Publish clear denominators** for live coverage and baseline cohort progress.
5. **Separate rehash attempt, generated, commit, conflict, failure, and deferred.**
6. **Count commits only after transaction/CAS commit**; never equate attempts with migration success.
7. **Use credential revision/CAS** to avoid overwriting newer password resets/changes.
8. **Rehash only after candidate password verification succeeds**; never hash an old encoded hash.
9. **Track scheme, cost profile, input profile, and pepper version** where applicable.
10. **Separate current writer, legacy reader, and unsupported records**; never fall back weakly on malformed records.
11. **Measure legacy login rate and new legacy writes** to detect active legacy services.
12. **Track dormant cohorts** with a lifecycle/recovery plan.
13. **Monitor KDF duration, in-flight, RSS, queues, and login SLOs** so rehashing does not cause overload.
14. **Use finite metric labels**; never put email, user ID, hash, salt, pepper, or tokens into labels.
15. **Reconcile event counters against inventory snapshots** and explain lifecycle removals/reclassifications.
16. **Base ETA on sustainable successful commits**, with ranges and minimum-data conditions.
17. **Alert on stalled backlogs, failures, conflicts, unsupported records, stale inventory, and legacy writes.**
18. **Retire legacy verifiers only after reviewing backup/restore, rollbacks, replicas, and all regions.**
19. **Maintain runbooks** for KDF/storage/KMS failures, CAS conflict spikes, dormant backlogs, and legacy writers.
20. **Preserve KDF policy**; never lower costs or drop pepper to speed up migration.

**Takeaway:** Measuring rehash progress requires combining **inventory snapshots and event metrics**. Inventory shows how many current/legacy credentials exist; counters show how rehash attempts and commits are unfolding. Only a committed transaction counts as migrated. Denominators must be explicit, baseline cohorts must not silently shift, and dormant accounts need a dedicated plan because there is no plaintext password to rehash. Monitor backlog, commit throughput, failures/conflicts, legacy login rates, and login SLOs together so legacy verifier retirement is backed by evidence.

**References:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html), [Prometheus Metric Types](https://prometheus.io/docs/concepts/metric_types/), [Prometheus Histograms](https://prometheus.io/docs/practices/histograms/), [PromQL Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Metric names, schemas, alert thresholds, and policy versions in this lesson are illustrative; map them to your actual implementation and migration workflow.
