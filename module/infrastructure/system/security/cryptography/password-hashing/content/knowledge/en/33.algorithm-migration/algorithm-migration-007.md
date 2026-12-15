# Measuring Password Hashing Algorithm Migration Progress

> **Chapter:** Algorithm Migration
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — storing and verifying passwords securely against offline guessing threats; distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning computational costs, upgrading hashes, and securing login flows.
>
> **Objective:** Accurately measure **how many password credentials truly meet the target policy, how many still do not, why progress stalls**, and whether migration degrades security or login availability. Define denominators and policies, classify credentials, reconcile database snapshots with rehash-on-login events, build dashboards, measure cohorts, and decide when to retire legacy verifiers.

## 1. Why Can't You Just Count Hash Function Calls?

A system transitions from bcrypt/PBKDF2 to Argon2id, or increases Argon2id costs, to make **offline** password guessing from a stolen database copy more CPU- and/or RAM-intensive. Migration succeeds only when **active credentials** have been generated with the approved algorithm and parameters.

Suppose a system records 20,000 Argon2id calls in a week. That figure alone does not reveal:

- How many **distinct credentials** actually changed?
- How many calls came from **new signups, resets, password changes**, or rehash-on-login?
- How many new hashes **never committed** due to transaction rollbacks or CAS conflicts?
- How many accounts still **log in using old hashes**?
- Do the new Argon2id hashes genuinely match target **m/t/p, format, and input profiles**?
- Are any legacy login paths or instances still unable to **read the new format**?
- Were login success rates, latency, and KDF memory impacted?

**Never treat KDF call counts as proof of migration completion.** Measure four dimensions in parallel:

| Metric Type | Question Answered | Best Source |
| --- | --- | --- |
| **Stock / state** | How many in-scope credentials currently meet policy? | Credential database and trusted classifier. |
| **Flow / change** | Over a period, how many upgrades were attempted, committed, conflicted, or failed? | Deduplicated application/audit/outbox events. |
| **Health / quality** | Is migration causing login failures, latency spikes, OOMs, or rollbacks? | Auth metrics, resource metrics, canary tests. |
| **Exposure / backlog** | Which cohorts still hold legacy hashes and can still log in? | Snapshots by account, credential type, and last-login age. |

State metrics are the **final source of truth** on how many usable password hashes exist; event metrics explain **what happened** to reach that state.

## 2. Defining "Migrated" via a Versioned Policy

A credential should be labeled **compliant** only if it satisfies the approved *target policy*. Illustrative example:

~~~yaml
target_policy_id: argon2id-2026-q4
scheme: argon2id
algorithm_version: 19
memory_cost_kib: 65536
time_cost: 3
parallelism: 1
salt_length_bytes: 16
digest_length_bytes: 32
input_profile: utf8_nfc_v1
pepper_version: key-v3 # Only if the system uses a pepper
~~~

These parameters are **teaching examples**, not fixed recommendations for every application. Cross-check current OWASP/RFC 9106 guidance and run real benchmarks across CPU, RAM, concurrency, and latency targets.

A record prefixed with **argon2id** is not automatically compliant:

- It may use **outdated m/t/p**, an unsupported version, or mismatched salt/digest lengths.
- It may use a **password input profile** (Unicode normalization/encoding) different from the new policy.
- It may carry a **pepper version** no longer permitted for new hashes.
- It may be just one record while the app still accepts **another legacy credential** for the same account.
- It may have been reset or revoked after the assessment ran.

**Reading metadata does not prove all security properties.** Salt length in a PHC string does not prove the salt came from a CSPRNG—that is assured by the library, hashing workflow, and testing. Nor can scheme/cost alone imply passwords are strong, MFA is enabled, or passwords were never leaked.

### Distinguishing Versions

| Version | Scope | Example |
| --- | --- | --- |
| **Algorithm version** | Cryptographic function variant/version. | `v=19` in Argon2id PHC. |
| **KDF policy version** | Cost, salt/digest length, algorithm for new hashes. | `argon2id-2026-q4`. |
| **Input profile version** | Unicode/UTF-8 and password preprocessing rules. | `raw_utf8_v0`, `utf8_nfc_v1`. |
| **Pepper version** | Extra secret outside DB, if used. | `key-v3`. |
| **Classifier version** | Logic classifying compliant/outdated/invalid. | `inventory-classifier-v2`. |
| **Credential revision** | Mutation sequence of the active hash record. | 17, 18, 19... |

Avoid equating **library version** with hash or policy version. Upgrading a package may not alter byte formats, and updating a policy does not automatically recompute hashes for every user.

## 3. Choosing the Denominator: Who Is Truly in Scope?

**The denominator** defines the meaning of every percentage. A common baseline counts **password credentials still accepted by the server for login**, with edge cases explicitly documented.

| Entity | In Scope? | Explanation |
| --- | --- | --- |
| Active user with usable password credential | **Yes.** | Exposes password verification surface. |
| User inactive for months whose password stays valid | **Yes.** | Dormant does not mean zero risk. |
| Pending-activation account with usable password | Depends on actual auth state; document rule. | Never infer password disabled from a UI display flag. |
| Disabled account **genuinely barred from password login** | Usually excluded from active-login scope, reported separately. | Hashes in backups still carry protection/retention needs. |
| SSO/passkey-only user with **no local password** | Outside password KDF scope. | No hash to migrate. |
| Service account still using local password | **Yes**, track as dedicated cohort. | Needs rotation plan avoiding integration breaks. |
| Single user with multiple valid password credentials | Count **both per credential and per account**. | One Argon2id hash doesn't offset a still-active legacy verifier. |
| Revoked password hash retained strictly for audit | Outside active-login scope; track retention separately. | Must never authenticate. |

Define two metrics:

1. **Credential-level coverage:** share of **all verifiable password credentials** meeting the target policy.
2. **Account-level coverage:** share of accounts where **every accepted password credential** is compliant.

If an account holds one Argon2id credential and one still-accepted legacy credential, account-level **is not compliant**, even if credential-level reads 50%.

**Never exclude dormant accounts from scope just to make percentages look better.** You can show a "logged in within 30 days" cohort panel, yet total active exposure must include every still-usable password.

### Recording Scope Alongside Snapshots

~~~text
snapshot_at
target_policy_id
scope_definition_version
classifier_version
eligible_password_credential_count
eligible_password_account_count
assessment_freshness
~~~

If policy or scope rules change, subsequent charts **no longer measure the same thing**. Mark change dates and/or recompute baselines.

## 4. Classifying Credentials into Mutually Exclusive Groups

A reliable classifier reads scheme/metadata, validates against policy, and returns **exactly one state**:

| State | Meaning | Handling |
| --- | --- | --- |
| **compliant** | Verified scheme, parameters, input profile, and policy conditions meet target. | No rehash needed merely due to newer package versions. |
| **legacy_scheme** | bcrypt, scrypt, PBKDF2, or older scheme temporarily allowed for verification. | Rehash-on-login or secure password change/reset. |
| **outdated_parameters** | Uses target scheme, yet cost/version/profile misses policy. | Review differences and upgrade under control. |
| **unsupported_or_invalid** | Corrupt hash, malformed format, unsupported scheme, or untrusted metadata. | Fail closed, investigate, and recover; never drop from backlog. |
| **unclassified** | Not yet inspected or assessment is stale relative to revision/policy. | Re-run assessment; never assume compliant. |

**Never treat every parameter differing from policy as weaker.** An Argon2id hash with higher memory and different time, or higher-cost bcrypt than current defaults, should not automatically downgrade just because **`check_needs_rehash()`** returns true. Maintain an **allowed profiles** policy and approved migration decisions.

**Unsupported/invalid records remain backlog.** Dropping broken hashes from the total to hit 100% compliant falsifies both security and metrics.

A system may break legacy into bcrypt, scrypt, PBKDF2, and sub-variants, provided the grand sum remains non-overlapping:

~~~text
compliant + legacy_scheme + outdated_parameters
+ unsupported_or_invalid + unclassified
= total eligible password credentials
~~~

If both sides fail to match, the pipeline is dropping records, double-counting, or mixing snapshots across timestamps.

## 5. Progress Formulas and Illustrative Example

Let:

- **N(t)**: all in-scope password credentials at time t.
- **C(t)**: compliant.
- **L(t)**: legacy_scheme.
- **P(t)**: outdated_parameters.
- **E(t)**: unsupported_or_invalid.
- **X(t)**: unclassified.

When every credential belongs to exactly one state:

\[
N(t)=C(t)+L(t)+P(t)+E(t)+X(t).
\]

**Policy coverage rate:**

\[
\operatorname{Coverage}(t)=\frac{C(t)}{N(t)}\times100\%.
\]

**Absolute backlog:**

\[
\operatorname{BacklogCount}(t)=N(t)-C(t).
\]

**Backlog rate:**

\[
\operatorname{BacklogRate}(t)=\frac{L(t)+P(t)+E(t)+X(t)}{N(t)}\times100\%.
\]

If **N(t) = 0**, report **N/A**—never assume 100% or divide by zero.

### Illustrative Snapshot

| State | Credentials |
| --- | ---: |
| compliant | 7,200 |
| legacy_scheme | 2,100 |
| outdated_parameters | 500 |
| unsupported_or_invalid | 80 |
| unclassified | 120 |
| **Total in scope** | **10,000** |

Coverage = **7,200 / 10,000 = 72%**; backlog = **2,800**. Within the backlog, **200 records** are invalid or unclassified, needing dedicated triage rather than being treated like valid bcrypt hashes.

### Why Both Views Are Necessary

| Simulated Snapshot | Current Total Credentials | Compliant | Coverage |
| --- | ---: | ---: | ---: |
| Week 0 | 10,000 | 7,200 | 72.0% |
| Week 1 | 10,050 | 7,650 | Approx. 76.1% |
| Week 2 | 10,120 | 8,120 | Approx. 80.2% |

There are **920 more compliant credentials**, while total scope also grew by 120. Therefore track both:

- **Coverage on current scope:** shows the system's live exposure right now.
- **Coverage of fixed baseline cohort:** accounts/credentials present at program start, measuring burn-down of old debt.

Deleted accounts or accounts switched to SSO-only **must not be reported as rehashed**; scope changes must record their cause.

## 6. Taking Reconcilable Snapshots from the Database

The **credential database** used by the backend is the authoritative source for current compliant counts. Event logs can duplicate or drop events, and frontend analytics never reflect real credential state.

Never run arbitrary SQL regexes over millions of PHC strings in the live login path. Use a **controlled classification job** or classify on credential creation/mutation using an **approved parameter-reading library**, storing an assessment containing only needed metadata.

Example assessment structure:

~~~text
user_id
credential_revision_inspected
target_policy_version_inspected
classifier_version
classification
inspected_at
metadata_format_valid
~~~

**Assessments must bind to credential revision and policy version.** If a hash changes after inspection or the target policy updates, old results go **stale** and must not count as compliant.

### PostgreSQL SQL: Counting States by Policy

Assuming an **illustrative schema**, not an existing product schema:

- **users(id, status)**;
- **password_credentials(user_id, credential_revision, password_login_enabled)**;
- **password_credential_assessments(user_id, credential_revision_inspected, policy_version_inspected, classification)**.

Assuming one active password credential per user and at most one assessment row per user:

~~~sql
WITH eligible AS (
    SELECT
        c.user_id,
        c.credential_revision,
        a.credential_revision_inspected,
        a.policy_version_inspected,
        a.classification
    FROM password_credentials AS c
    JOIN users AS u ON u.id = c.user_id
    LEFT JOIN password_credential_assessments AS a
           ON a.user_id = c.user_id
    WHERE u.status = 'active'
      AND c.password_login_enabled = TRUE
),
classified AS (
    SELECT
        CASE
            WHEN credential_revision_inspected
                     IS DISTINCT FROM credential_revision
              OR policy_version_inspected
                     IS DISTINCT FROM :target_policy_version
              OR classification IS NULL
                THEN 'unclassified'
            ELSE classification
        END AS state
    FROM eligible
)
SELECT state, COUNT(*) AS credential_count
FROM classified
GROUP BY state
ORDER BY state;
~~~

**Prerequisites before use:**

1. The classifier must be server-controlled and accurately read scheme, version, m/t/p, bcrypt cost, scrypt N/r/p or PBKDF2 PRF/iterations, salt/digest length, Unicode profile, and pepper version if used.
2. If assessments hold multiple rows per user, the JOIN must select the **exact revision/policy** with uniqueness constraints or deterministic tie-breakers to prevent double-counting.
3. Scope includes only **active** users in the example; products with pending activations, service accounts, tenants, and multi-credentials must **add explicit rules**.
4. Queries do not verify **password quality** or salt randomness; those belong to hash-creation controls.
5. Never export encoded hashes, salts, or peppers to dashboards solely to compute ratios.

For large datasets, classify in checkpointed batches/partitions capping CPU/DB load; run periodic reconciliation to catch missed events. Track **snapshot age** so stale counts are never displayed as live.

## 7. Measuring Rehash-on-Login at Exact Commit Boundaries

Migration often relies on **rehash-on-login**:

1. Read credential and pick **legacy verifier** matching scheme/profile.
2. Verify user-submitted password with **old salt/cost**; never compute a new hash and compare strings.
3. If valid and policy/account state permit, hash **the verified candidate password itself** with Argon2id/current policy and a fresh salt.
4. Write **scheme + encoded hash + profile + revision** via compare-and-swap (CAS) or atomic transaction.
5. If affected rows = 1 and commit succeeds, emit migration event. If 0 rows or rollback, **never** emit success.
6. Continue MFA/session checks and recheck latest credential state before granting access.

~~~mermaid
sequenceDiagram
    participant User
    participant API
    participant DB
    participant KDF
    participant Event as Metrics/Outbox

    User->>API: Login over TLS
    API->>API: Rate limit and input validation
    API->>DB: Read scheme/hash/revision
    DB-->>API: Legacy credential
    API->>KDF: Verify against old hash
    KDF-->>API: Password matches
    API->>Event: rehash_eligible
    API->>KDF: Hash verified password, fresh salt
    KDF-->>API: New Argon2id PHC
    API->>DB: CAS on revision/old hash
    alt Commit succeeded
        DB-->>API: 1 row committed
        API->>Event: rehash_committed
    else Conflict / rollback
        DB-->>API: 0 rows or error
        API->>Event: rehash_conflict/failed
        API->>API: Reload account state
    end
    API-->>User: Outcome per MFA/session policy
~~~

**Never increment migrated counters right when `hash()` finishes.** Transactions can roll back, commits can fail, or concurrent resets can supersede the new hash.

### Event Set to Distinguish

| Event | Meaning | Immediately Increases Compliant Stock? |
| --- | --- | --- |
| **rehash_eligible** | Valid verify and policy concludes upgrade needed. | No. |
| **rehash_started** | Starts computing new hash, consuming CPU/RAM. | No. |
| **rehash_committed** | CAS + commit confirmed successful. | Potentially; reconcile with snapshot. |
| **rehash_cas_conflict** | Another credential mutation got there first. | No; may be a benign race. |
| **rehash_failed** | KDF/DB error or rollback. | No. |
| **credential_new_policy_committed** | Signup/change/reset wrote compliant new credential. | Potentially increases compliant; **not rehash-on-login**. |
| **legacy_verify_attempt** | Verification still going through an old verifier. | No. |
| **legacy_verifier_retired** | Legacy path disabled/locked after rollout and tests. | Does not alter hashes on its own. |

One user logging in repeatedly can generate multiple attempts, yet only **one credential state transition at a given revision**. Thus **event count differs from distinct credential count**.

With a **transactional outbox**, workers may deliver events **at-least-once**; consumers must deduplicate by event ID. Events contain no passwords, encoded hashes, raw reset tokens, or peppers. On network errors during COMMIT, verify via credential revision/snapshot before confirming state rather than blindly retrying hash writes.

## 8. Dashboard: Showing Coverage, Backlog, and Auth Health

A proper dashboard shows simultaneously **how much is done, how much remains, whether migration is advancing, and whether logins are breaking**.

### Sample Executive Panel

~~~text
TARGET POLICY: argon2id-2026-q4
SCOPE: Active password credentials
SNAPSHOT: 2026-11-29 10:00 UTC
FRESHNESS: 8 minutes

Credential-level coverage       80.2%
Compliant                       8,120
Backlog                         2,000
  legacy_scheme                 1,450
  outdated_parameters             360
  unsupported_or_invalid           40
  unclassified                    150
Total in scope                 10,120

7-day committed rehashes          420
7-day CAS conflicts                18
7-day KDF/DB failures               4
New credential write compliance 99.9%
Authentication SLO              Within monitoring bounds
~~~

**All figures are simulated**, not live system metrics. Panels must expose **snapshot timestamp, policy version, denominator definition, and data freshness**.

### Essential KPIs

| KPI | How to Read It |
| --- | --- |
| **Credential-level coverage** | Share of in-scope password credentials meeting target policy. |
| **Account-level coverage** | Share of accounts with zero remaining accepted legacy password credentials. |
| **Absolute backlog** | Uncompliant credentials split by legacy/outdated/invalid/unknown. |
| **Committed rehash events** | Deduplicated committed upgrades, not distinct accounts. |
| **Distinct migrated credentials** | Distinct credential IDs transitioning state over the window. |
| **New write compliance** | Share of new hashes from signup/change/reset/admin meeting policy. |
| **Legacy verifier traffic** | Attempts still hitting bcrypt/scrypt/PBKDF2 or other legacy verifiers. |
| **Rehash failures / CAS conflicts** | True failures separated from normal race conditions. |
| **Authentication success rate** | Can users still log in post-rollout? |
| **KDF p95/p99 latency, peak RAM, concurrency** | Is the memory-hard KDF staying within load budgets? |
| **Assessment freshness** | Does the snapshot still reflect current DB and policy? |
| **Legacy dormant exposure** | How many old credentials stay valid despite infrequent logins? |

**Look beyond percentage charts.** A cohort at 99% compliant where the remaining 1% are **admin accounts** can be riskier than 90% compliant elsewhere.

## 9. Prometheus Metrics Example and Alerts

Export a **gauge** with classified states from the same snapshot:

~~~text
password_migration_credentials{state="compliant",policy="argon2id-2026-q4"} 8120
password_migration_credentials{state="legacy_scheme",policy="argon2id-2026-q4"} 1450
password_migration_credentials{state="outdated_parameters",policy="argon2id-2026-q4"} 360
password_migration_credentials{state="unsupported_or_invalid",policy="argon2id-2026-q4"} 40
password_migration_credentials{state="unclassified",policy="argon2id-2026-q4"} 150
~~~

Separate **counters** can carry low-cardinality labels like:

~~~text
password_migration_rehash_committed_total{from_scheme="bcrypt"}
password_migration_rehash_cas_conflict_total{from_scheme="bcrypt"}
password_migration_rehash_failed_total{reason="kdf_error"}
password_migration_new_write_total{compliant="true"}
password_migration_snapshot_timestamp_seconds
~~~

These are **illustrative metric names**, not a live instrumented dashboard. Never put **email, user_id, IP, credential ID, encoded hash, or reset token** in labels: they explode cardinality and leak data. Per-user tracing belongs in a **secured audit store**.

### PromQL for Coverage Percentage

~~~promql
100 *
sum(password_migration_credentials{state="compliant",policy="argon2id-2026-q4"})
/
clamp_min(
  sum(password_migration_credentials{policy="argon2id-2026-q4"}),
  1
)
~~~

`clamp_min` avoids division by zero, yet **a zero scope total must display N/A**, never 0% or 100%. State gauges must export from the **same consistent snapshot**; otherwise sums drift temporarily when metrics update asynchronously.

### Critical Alert Groups

| Condition | Appropriate Response |
| --- | --- |
| **New write compliance** drops. | Inspect signup/reset/admin paths or stale instances writing legacy. |
| **Unsupported/invalid** rises. | Investigate format/parser/dependency bugs and recovery paths. |
| **Unclassified** climbs or snapshot grows stale. | Re-run inventory, inspect jobs and policy versions. |
| **Rehash KDF/DB errors** rise. | Inspect exceptions, DB, native bindings, and commit failures. |
| **Login success drops, p95/p99 spikes** right after rollout. | Halt canary/write-new; inspect compatibility and capacity. |
| **RAM/CPU/KDF concurrency** exceeds budget. | Throttle workers/queues and scale capacity; never downgrade to SHA-256. |
| **Coverage stalls** for long periods. | Analyze dormant cohorts and event/assessment pipelines. |
| **Old app fails to verify new hashes**. | Halt rollout / incompatible rollback; restore reader support. |

Percentage thresholds and alert windows must match product **SLOs and baseline traffic**; never treat illustrative thresholds as rigid rules.

## 10. Tracking Cohorts and Un-Logged-In Accounts

**Rehash-on-login** climbs fast among frequent users, then plateaus on dormant accounts. The server cannot directly convert old bcrypt hashes into Argon2id hashes **of the original password** without a verified candidate password.

| Cohort | Key Question | Resolution |
| --- | --- | --- |
| Logged in within 7 days | Why are active users still uncompliant? | Check rehash attempts, commits, CAS conflicts, old clients. |
| Logged in within 30–90 days | Is migration blocked on a specific app version or tenant? | Analyze deployments and format compatibility. |
| No login >180 days | How many old credentials can still authenticate? | Plan reset-on-next-login and outreach. |
| Privileged accounts | Do admin/owner accounts still carry old hashes? | Prioritize risk reviews, strong auth, and recovery. |
| Service accounts | Can credentials rotate safely on schedule? | Tested rotations avoiding integration downtime. |
| Unsupported/invalid | Can accounts recover without weakening verifiers? | Triage, fail closed, trusted recovery channels. |
| Legacy clients/runtimes | Do any readers still lack new Argon2id support? | Read-new-before-write-new deployment. |

**Never "finish" by deleting dormant accounts from the denominator while their passwords remain valid.** When policy retires legacy verifiers, provide **safe recovery paths** for users unable to rehash-on-login.

### Backlog Remediation Phases

1. **Opportunistic migration:** rehash after valid login or when users change/reset passwords.
2. **Targeted remediation:** reach out safely to dormant cohorts; support resets via short-lived single-use tokens post-verification.
3. **Controlled deprecation:** tighten legacy verifiers per approved policy rather than abruptly locking out accounts without recovery.
4. **Retirement:** remove legacy paths only after no valid credentials need them or approved exceptions/recovery exist.

**Never re-hash encoded bcrypt/PBKDF2 digests** to inflate migration metrics. That is not equivalent to hashing the original password and can break verification.

## 11. Forecasting Velocity: Avoid Promising 100% Too Early

First-week growth slows quickly once frequent users migrate. Separate **net stock progress** from **commit event volume**.

For the **same cohort and stable policy**:

\[
\operatorname{NetProgress}=C(t_2)-C(t_1),
\]

\[
\operatorname{DailyRate}=\frac{C(t_2)-C(t_1)}{t_2-t_1}.
\]

Yet with new signups, deleted accounts, or scope/policy edits, **C(t₂) − C(t₁)** no longer measures solely rehashed legacy credentials.

A proper reconciliation explains:

~~~text
Compliant(t2)
  = Compliant(t1)
  + legacy/outdated -> compliant (committed upgrades)
  + newly created compliant credentials
  - compliant credentials leaving scope
  +/- scope, policy, and classification changes
~~~

**Never linearly extrapolate from the first 7 days** to promise an exact finish date. Forecast by segment:

- **Active cohort:** expected logins in 7/30/90 days, rehash success rate, and actual login behavior.
- **Dormant cohort:** accounts needing reset/recovery; they won't convert passively via backend math.
- **Service accounts:** rotation dates aligned with integrating system release windows.
- **Unsupported/invalid:** triage effort, independent of rehash-on-login velocity.
- **Policy changes:** establish a fresh baseline and annotate differences instead of connecting unlabeled trend lines.

When data is insufficient, reporting **"cannot yet forecast reliably"** is more accurate than an ungrounded target date.

## 12. Measuring Migration Alongside Rollout and Rollback Safety

Safe migration typically follows phased gates:

~~~mermaid
flowchart TD
    A["Inventory + lock target policy/baseline"] --> B["All instances read old and new hashes"]
    B --> C["Canary: enable new hash writes on small slice"]
    C --> D["Measure coverage, verify failures, KDF latency/RAM"]
    D --> E{"Any gate breached?"}
    E -- "Yes" --> F["Stop write-new; keep readers verifying committed hashes"]
    E -- "No" --> G["Roll out writer fleet-wide"]
    G --> H["Rehash-on-login + change/reset + cohort remediation"]
    H --> I["Check if legacy verifiers still used"]
    I --> J["Review exit criteria + safely retire legacy"]
~~~

**Read-new-before-write-new:** if an old instance cannot verify new hashes yet still serves logins, rising Argon2id adoption can simultaneously **lock users out**. Migration KPIs **must never override authentication KPIs**.

| Control Gate | Required Evidence |
| --- | --- |
| **Baseline** | Every in-scope credential classified; unknowns reported separately. |
| **Reader compatibility** | Old/new hash fixtures tested across all active runtime versions. |
| **Canary writer** | New hashes match policy and verify across all required readers. |
| **Authentication SLO** | Login success, latency, timeouts, RAM/KDF concurrency, and MFA healthy. |
| **Data integrity** | CAS/transactions, revisions, event vs. snapshot reconciliation. |
| **Legacy retirement** | Zero password-login paths still requiring old verifiers, or approved recovery ready. |
| **Rollback** | Rollback builds still read all **already-committed** new hashes. |

**Rolling back code does not roll back stored hashes.** You cannot revert new Argon2id hashes back to bcrypt by renaming scheme labels or rehashing encoded strings; if rollback builds lack new-format readers, preserve compatible readers rather than trapping users out of their accounts.

## 13. Do Not Trade Security Away for Pretty Dashboards

Ways to boost percentages while defeating the goal:

1. Counting **`hash()` calls** instead of committed DB records.
2. Editing **scheme labels** in DB without hashing real passwords.
3. Re-hashing **stored bcrypt/PBKDF2 digests** as if they were original passwords.
4. Dropping dormant accounts from scope while their passwords remain accepted.
5. Lowering **cost policy** or downgrading stronger profiles to weaker ones.
6. Excluding unsupported/unclassified records from the denominator.
7. Measuring only the primary hash column while leaving a **legacy login path** accepting old credentials.
8. Letting signup/reset/admin tools keep issuing legacy hashes while monitoring only login rehashes.
9. Logging **passwords, encoded hashes, peppers, or reset tokens** for debugging.
10. Disabling **MFA, rate limiting, or global KDF concurrency caps** to speed up migration.

**Policy compliance does not equal absolute account security.** Argon2id, salts, m/t/p, and proper libraries must still pair with session protection, anti-credential-stuffing controls, breached-password checks, and risk-based MFA.

In particular, a system at **99% compliant** where the remaining 1% are admin accounts demands higher urgency than 95% compliant where the backlog holds low-privilege accounts. Always track **backlog risk severity**, not raw percentages alone.

## 14. Auditing, Privacy, and Data Quality

Audit trails can record:

~~~text
event_id
event_type = rehash_eligible | rehash_committed | rehash_failed
             | credential_reset_committed | policy_changed
credential_revision_before / credential_revision_after
target_policy_version
old_scheme / new_scheme
source_flow = login | registration | change | reset | admin_rotation
result = committed | conflict | failed
reason_code
timestamp
~~~

If `user_id` is needed for investigation, store it in a **permissioned audit store with retention**, never as public metric labels. Retain only necessary metadata.

**Never log:** plaintext passwords, prepared/normalized password bytes, encoded PHC/MCF hashes, full salts/digests, peppers, MFA secrets, raw reset tokens, or credential-bearing request bodies.

### Common Sources of Skew

- Outbox events delivered **at-least-once**, causing double-counting without deduplication.
- Events dropped when emitted outside transactions or if app crashes post-commit.
- DB credential updated while **assessment still points to an old revision**.
- Classifier executed against an **outdated policy version**.
- Multiple credentials per user causing JOIN row multiplication without unique keys.
- Denominator shifts from SSO-only transitions, account locks/deletions, or tenant moves.
- Counter metrics resetting on process restarts; apply counter-aware math rather than raw subtraction.
- Dashboards rendering stale snapshots without showing staleness lag.

Periodically **reconcile deduplicated commit events against stock deltas**, accounting for signups/deletions, password changes/resets, conflicts, and policy/scope shifts.

## 15. Progress-Measurement Pipeline Test Matrix

| Scenario | Expected Measurement Result |
| --- | --- |
| Bcrypt hash verifies, Argon2id rehashes and commits | Backlog drops by 1, compliant rises by 1, committed event emitted. |
| KDF builds new hash yet DB rolls back | Migrated stock stays unchanged; logged separately as attempt/failure. |
| CAS conflict when reset already changed password | Newer credential preserved; conflict not counted as success. |
| User logs in again after already compliant | Distinct migrated credentials count does not double. |
| New signup writes target Argon2id | Total scope and compliant rise; not counted as legacy rehash. |
| Legacy credential reset to Argon2id | Compliant rises, `source_flow=reset`. |
| Corrupt metadata or unsupported scheme | Classified `unsupported_or_invalid`, kept in denominator. |
| Missing assessment or stale revision/policy | Classified `unclassified`, never defaulted compliant. |
| User has two credentials, one legacy | Account-level non-compliant; credential-level classifies each. |
| Dormant user still allows password login | Stays in scope, stays in backlog. |
| SSO-only transition, local password revoked | Leaves active password scope with documented reason; not counted as rehash. |
| Outbox event delivered twice | Consumer deduplicates; unique committed count unchanged. |
| Target policy updated | Old snapshots stay tagged with old policy; new baseline created. |
| Zero in-scope credentials | Shows N/A; never divides by zero or fakes 100%. |
| Old app build fails to read new hash | Canary/rollback gate blocks before breaking logins. |
| New KDF exceeds RAM/CPU budget | SLO/alerts fire; throttle concurrency and review capacity. |
| Login success rate drops post-rollout | Pause write-new and investigate instead of celebrating coverage gains. |
| Admin reset path still writes legacy hash | New write compliance drops, flagged separately. |

### Pseudocode Testing Reporting Invariants

This snippet tests **aggregation formulas only**—it does not query DBs, hash passwords, or replace integration tests.

~~~python
from collections import Counter

ALLOWED_STATES = {
    "compliant",
    "legacy_scheme",
    "outdated_parameters",
    "unsupported_or_invalid",
    "unclassified",
}


def summarize_states(states: list[str]) -> dict:
    # Each valid in-scope credential must have exactly one state.
    counts = Counter(states)
    if any(state not in ALLOWED_STATES for state in counts):
        raise ValueError("Unexpected migration classification")

    total = sum(counts.values())
    compliant = counts["compliant"]

    return {
        "total": total,
        "compliant": compliant,
        "backlog": total - compliant,
        "coverage": compliant / total if total else None,
        "by_state": {s: counts[s] for s in ALLOWED_STATES},
    }


sample = (
    ["compliant"] * 7200
    + ["legacy_scheme"] * 2100
    + ["outdated_parameters"] * 500
    + ["unsupported_or_invalid"] * 80
    + ["unclassified"] * 120
)
summary = summarize_states(sample)
assert summary["total"] == 10_000
assert summary["compliant"] == 7_200
assert summary["backlog"] == 2_800
assert summary["coverage"] == 0.72
assert summarize_states([])["coverage"] is None
~~~

In real systems, databases should aggregate into buckets directly rather than pulling every account ID into a dashboard list. Validate classifiers, scopes, formats, and assessment freshness independently of the summation logic above.

## 16. Real-World Scenario: Migration Stalls at 92%

A team migrates from bcrypt/PBKDF2 to Argon2id. After three weeks, coverage hits **92%**, then barely moves the next week despite heavy login traffic.

**How to investigate:**

1. Inspect **absolute backlog** broken down by scheme, policy, tenant, account type, and last-login date—not just 92%.
2. Check **new write compliance**: is an endpoint still writing bcrypt/PBKDF2 hashes?
3. For logins hitting legacy credentials, trace **verify → eligible → hash → CAS → commit**; where are events stalling?
4. Separate **normal CAS conflicts** from KDF/DB failures. Check for bugs issuing sessions on reset credentials.
5. If most of the remaining 8% are **long inactive**, accept that rehash-on-login hit its natural ceiling and prepare reset/recovery.
6. Audit **service accounts and admin accounts** so high-risk cohorts don't hide inside aggregated ratios.
7. Reconcile snapshots against events; verify classifier, policy version, and assessment freshness.
8. Confirm all readers verify new hashes and KDF RAM/latency plus login success remain healthy.
9. Schedule **legacy verifier retirement** only once remaining accounts have approved remediation paths.

**Avoid:** dropping dormant accounts from scope, re-hashing bcrypt digests to "hit targets," cutting off legacy verifiers while active users rely on them, or relaxing security controls under migration load.

### Approved Exit Criteria Needed

- Every new password hash path enforces target policy, barring **justified, time-bound** exceptions.
- Zero active un-triaged `unsupported/invalid` password credentials remain.
- Remaining legacy credentials are resolved or covered by an explicit **recovery plan**, especially privileged accounts.
- Zero **legacy authentication fallbacks** permitted outside approved exceptions.
- Readers and rollbacks tested across every active format.
- Login, reset, MFA, rate limits, and KDF resource SLOs remain intact.
- Stock metrics reconcile with DB and events; policy, scope, and versions are explicitly recorded.

Never define "95% means done" when the remaining 5% holds high-risk accounts.

## 17. Checklist for Measuring Migration Progress

1. **Lock a versioned target policy**, covering scheme, parameters, salt/digest lengths, input profile, and pepper version if used.
2. **Define exact scope**: every password credential still accepted for login, including dormant accounts.
3. **Classify exhaustively**: compliant, legacy, outdated, unsupported/invalid, unclassified.
4. **Track both credential-level and account-level coverage** when multiple valid credentials exist.
5. **Measure stock from DB**, flow from events; emit committed only after CAS/transaction commit.
6. **Bind assessments to credential revision + policy version**, detect staleness, and run batch reconciliation.
7. **Monitor all writers** (signup/change/reset/admin) so none keep issuing legacy hashes.
8. **Measure rehash-on-login**: eligible, started, committed, conflict, failed, outbox dedup.
9. **Report by cohort**: active, dormant, privileged, service accounts, tenants/legacy clients.
10. **Track auth SLOs and KDF resources**: login success, errors, latency, CPU/RAM, concurrency, and rate limits.
11. **Read-new-before-write-new** during rolling deploys, testing rollbacks don't lock out users.
12. **Never downgrade** algorithms/costs or accept non-compliant hashes to pad metrics.
13. **Keep passwords, hashes, peppers, and tokens out of telemetry**; low-cardinality metric labels, ACL-protected audits.
14. **Reconcile events and snapshots**; explain scope/policy changes and duplicate events.
15. **Provide recovery paths** for dormant, unsupported legacy, and error-state accounts.
16. **Define approved exit criteria**, accountable owners, and backlog review schedules.

**Remember:** Measuring migration progress is not counting Argon2id invocations—it is measuring **how many still-usable password credentials satisfy policy**, what backlog remains, and whether upgrading keeps authentication safe. Combine **DB snapshots, post-commit events, cohort analysis, and auth/KDF SLOs**, never inflating numbers by weakening security, omitting dormant accounts, or logging secrets.

**References:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html), [Prometheus Metric Types](https://prometheus.io/docs/concepts/metric_types/), [Prometheus Querying](https://prometheus.io/docs/prometheus/latest/querying/basics/), [PostgreSQL Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Validate against actual policies, schemas, library versions, and infrastructure before deploying.
