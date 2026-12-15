# Measuring Hash Versions

## Objective

After this lesson, you will be able to identify the hashing policy versions used to store passwords, measure account counts per version, monitor verification performance, and evaluate hash upgrade progress. You will also know how to collect metrics without exposing passwords or credential data.

## 1. What Does "Hash Version" Include?

In operations, the term *hash version* is often used for several distinct concepts. They must be separated for metrics to be meaningful:

| Component | Meaning | Examples |
|---|---|---|
| Algorithm and format | How the hash is generated and represented | Argon2id, bcrypt, PBKDF2-HMAC-SHA-256 |
| Algorithm version/variant | Version or variant encoded in the hash string | Argon2 `v=19`, bcrypt `$2b$` |
| Cost parameters | Computational cost required during verification | Argon2 `m`, `t`, `p`; bcrypt `cost`; PBKDF2 iteration count |
| Application policy version | Set of rules explicitly named and managed by the system | `pwd-v1`, `pwd-v2`, `pwd-v3` |

For example, the following Argon2id string contains the algorithm name, algorithm version, and parameters:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
~~~

`v=19` is the Argon2 algorithm version represented in the hash format. It does not automatically mean the application's policy is `pwd-v19`. Similarly, a bcrypt string might begin with `$2b$12$`; `$2b$` indicates the bcrypt variant, while `12` is the cost factor. For PBKDF2, how the PRF algorithm, iteration count, salt, and output length are stored depends on the application's chosen format. Therefore, systems often need a wrapper format or metadata to identify everything unambiguously.

A **policy version** should represent an immutable configuration: algorithm, variant, parameters, encoding, and corresponding verification rules. When parameters must change, create a new policy ID instead of silently altering the meaning of an old ID. Illustrative example:

| Policy ID | Registered Configuration |
|---|---|
| `pwd-v1` | PBKDF2-HMAC-SHA-256, iteration count and output length fixed in registry |
| `pwd-v2` | bcrypt, `$2b$` variant, cost fixed in registry |
| `pwd-v3` | Argon2id, algorithm version 19, `m=65536 KiB`, `t=3`, `p=1` |

Values in this table only illustrate naming and configuration management. Actual deployment parameters must be selected by benchmarking on real infrastructure, based on security targets, login load, and CPU/memory limits. Never copy sample parameters into production without load testing.

## 2. Building an Inventory of Stored Hashes

To know how many passwords still use old policies, you first need an inventory snapshot. For each credential record, the system must classify it into:

- Current policy.
- Legacy policy still supported for verification.
- Unrecognized or invalid format.
- Records without a hash, disabled, or in a status excluded from the denominator by system convention.

If the credential table already has standardized metadata columns, you can aggregate with a query like:

~~~sql
SELECT hash_scheme, hash_policy, COUNT(*) AS account_count
FROM user_credentials
WHERE password_hash IS NOT NULL
GROUP BY hash_scheme, hash_policy;
~~~

Table and column names here are examples. Use this approach only when metadata is updated atomically with the hash and backed by consistency checks. If the hash format is self-describing, use the cryptography library's parser to read the algorithm and parameters, then map them against an allowlisted policy registry. Do not classify using ad-hoc `substring` calls or custom regexes on hash strings: format variations can cause misassignment of versions.

If `hash_policy` is stored separately for fast queries, treat it as controlled metadata. When creating or upgrading hashes, update the hash and metadata in the same transaction. Periodically reconcile metadata against parsed hash formats to catch data drift. For custom PBKDF2 formats, metadata must explicitly specify PRF, iteration count, salt, and output length; do not infer a policy merely from the name "PBKDF2".

Inventories should be aggregated periodically, such as daily, and stored as counts per policy. Emit only aggregate counts; never put hash strings into logs, dashboards, or metric systems. Hash strings are sensitive credential data that attackers can use for offline password guessing if obtained.

## 3. Selecting Metrics to Track

A useful dashboard should answer three questions: how many legacy hashes remain, is verification stable, and is the upgrade progressing?

| Metric | Type | Usage |
|---|---|---|
| Accounts by `hash_policy` | Gauge from inventory | Measures the size of each hash generation at a point in time |
| Verifications by policy and result | Counter | Shows whether legacy policies are still used during logins |
| Verification and hashing duration | Histogram | Tracks p50, p95, p99 and detects abnormal cost increases |
| Hash upgrades by source policy, target policy, and result | Counter | Tracks successful or failed rehashes |
| Stored hashes in unparseable formats | Gauge from inventory | Counts `unknown` records at snapshot time |
| Parser errors during verification | Counter by error reason | Detects format errors or unsupported versions in the login flow |

Prometheus-style metric examples:

~~~text
password_hash_inventory{scheme="argon2id",policy="pwd-v3"} 82000
password_verify_total{policy="pwd-v2",result="success"} 1250
password_verify_duration_seconds_bucket{policy="pwd-v3",le="0.1"} 76000
password_hash_duration_seconds_bucket{policy="pwd-v3",le="0.1"} 76000
password_rehash_total{from_policy="pwd-v2",to_policy="pwd-v3",result="success"} 340
password_hash_parse_error_total{reason="unsupported_format"} 0
~~~

`password_hash_inventory` is a gauge because record counts can rise, fall, or shift across policies. Counters record cumulative events. Use only low-cardinality, controlled labels such as algorithm name, policy ID, and outcome. Never use email, user ID, IP, salt, digest, or full hash strings as labels; those values create excessive cardinality and can expose sensitive data.

Measure `verify` and `hash` durations separately, as the two operations can have different load characteristics. Also monitor CPU, memory, queue depth, and timeouts at the authentication service layer. With memory-hard algorithms like Argon2id or scrypt, rising concurrency can cause memory pressure even when single-verification latency looks stable.

## 4. Measuring Version Ratios and Interpreting Results

Suppose a system's inventory has 100,000 eligible accounts:

| Policy | Algorithm | Accounts | Ratio | Needs Upgrade per Registry |
|---|---|---:|---:|---|
| `pwd-v3` | Argon2id | 82,000 | 82% | No |
| `pwd-v2` | bcrypt | 14,500 | 14.5% | Yes |
| `pwd-v1` | PBKDF2-HMAC-SHA-256 | 3,500 | 3.5% | Yes |
| **Total** |  | **100,000** | **100%** |  |

The ratio of a policy is calculated as:

\[
\text{Policy ratio} = \frac{\text{Accounts using policy}}{\text{Total accounts with valid hashes}} \times 100\%
\]

In this example, 18% of accounts still use legacy policies. This is the count of stored hashes remaining, not the number of users actively logging in. Dashboards should place verification counters by policy alongside the inventory to distinguish two situations: old hashes remaining in the database but rarely used, versus old hashes still appearing frequently in login traffic.

When reading dashboards, inspect both absolute counts and percentages. The percentage of current hashes can drop even while upgraded accounts increase, if total new accounts grow faster. Conversely, the percentage of legacy hashes can fall because accounts are deleted or disabled. Therefore, clearly document the denominator, included account states, and snapshot timestamp. Where possible, also track aggregate buckets by time since last login to estimate how much of the legacy hash pool may persist long-term.

Do not conclude a hash needs upgrading based solely on algorithm name. The registry must evaluate both variant and parameters. One bcrypt hash with low cost may need upgrading while another bcrypt hash already meets system policy. Similarly, an Argon2id hash with parameters below the new target may still need rehashing even though the algorithm name is unchanged.

## 5. Measuring and Executing Upgrades on Login

A common way to migrate hashes is *rehash on login*. Once a user enters the correct password, the application has the plaintext password in request memory and can compute a hash under the current policy. You cannot convert an old hash into a new hash simply by hashing the old hash string; doing so alters verification semantics and is not equivalent to hashing the original password.

Conceptual processing flow:

~~~python
def authenticate(account, submitted_password):
    stored_hash = account.password_hash
    parsed = password_hasher.inspect(stored_hash)

    if parsed is None:
        metrics.increment("password_hash_parse_error_total",
                          reason="unsupported_format")
        return False

    started = monotonic()
    try:
        verified = password_hasher.verify(stored_hash, submitted_password)
    except InvalidHashFormat:
        metrics.increment("password_hash_parse_error_total",
                          reason="invalid_format")
        return False
    finally:
        metrics.observe("password_verify_duration_seconds",
                        monotonic() - started,
                        policy=parsed.policy_id)

    metrics.increment("password_verify_total",
                      policy=parsed.policy_id,
                      result="success" if verified else "failure")

    if not verified:
        return False

    if password_hasher.needs_upgrade(parsed, CURRENT_POLICY):
        hash_started = monotonic()
        replacement = password_hasher.hash(submitted_password,
                                            policy=CURRENT_POLICY)
        metrics.observe("password_hash_duration_seconds",
                        monotonic() - hash_started,
                        policy=CURRENT_POLICY.id)
        updated = credential_store.compare_and_swap_hash(
            account_id=account.id,
            expected_hash=stored_hash,
            new_hash=replacement,
            new_policy=CURRENT_POLICY.id,
        )
        metrics.increment("password_rehash_total",
                          from_policy=parsed.policy_id,
                          to_policy=CURRENT_POLICY.id,
                          result="success" if updated else "not_updated")

    return True
~~~

This is pseudocode; function names and exceptions must be replaced with the APIs of the library in use. `inspect` and `needs_upgrade` must rely on a trusted parser/registry. `verify` must use the salt and parameters stored in the hash. Generate a new hash only after verification succeeds.

`compare_and_swap_hash` illustrates conditional updates: only replace the hash if the stored value still equals the verified hash. This prevents overwriting a password change that just happened in another request. If the update fails because the record changed, record `not_updated` and handle according to the account's new state; do not overwrite blindly. The new hash and policy metadata must be stored atomically.

Do not force logout or reject login merely because a rehash encountered a transient error after the password was verified. Error handling policies must protect account security and be explicitly designed; at minimum, record errors safely without logging passwords/hashes and without losing the existing hash. Track failed rehashes separately to detect storage or configuration issues.

Rehash on login upgrades only accounts that log in. Inactive accounts may keep old hashes for a long time. Therefore, do not judge progress solely by successful rehash counts. Reconcile counters against inventory: inventory shows remaining legacy hashes, while counters show conversion velocity. For long-inactive accounts, you may need a version expiration policy or require a password reset through approved product and account recovery flows.

## 6. Using Benchmarks to Explain Variations

When changing algorithms or parameters, benchmark on server configurations close to production. Measure both hash creation and verification times under normal load and expected concurrency. For Argon2id and scrypt, measure memory usage and safe concurrent request limits as well. For bcrypt and PBKDF2, monitor the impact of cost or iteration counts on CPU and latency.

Compare identical operation types, identical machine specs, and identical load levels. A single measurement on a developer laptop is insufficient to conclude a new policy is viable. Set latency and resource budgets for the authentication service, then check p95/p99 during deployment. If latency spikes, determine whether the cause is hash parameters, concurrency, memory limits, queues, or infrastructure changes.

Never lower security parameters simply to make dashboards look better or meet a latency target. If a new policy exceeds budget, evaluate infrastructure capacity, limit concurrency, optimize request paths, and adjust the rollout plan. Every parameter change must be registered as a new policy version so inventories and historical metrics remain comparable.

## 7. Alerting and Operational Criteria

Configure alerts on conditions meaningful to the system:

- Unrecognized hashes or format parse errors spike suddenly.
- Verification failure rates or verification errors rise abnormally compared to baseline.
- `verify` or `hash` p95/p99 exceeds the defined budget.
- Authentication service memory, CPU, or queues approach operational limits.
- Rehash failure rate rises, or legacy policy inventory stops declining as planned.
- Hash counts per policy shift unexpectedly after a release or migration.

Do not page alerts merely because the legacy account count is still large if an active migration plan upgrades users upon login. Set clear targets, such as: zero hashes in unsupported formats; verification p95 within budget; current-policy hash share growing in phases; and remaining legacy hashes having an owner and remediation timeline. Specific thresholds must be grounded in baselines and service requirements.

When rolling out a new policy, record an initial inventory, deploy a verifier supporting both old and new formats, enable new hash creation under the current policy, and monitor rehash on login. Remove support for verifying old formats only after inventory reaches 0 or remaining accounts have been handled through a defined process. Maintain data recovery capabilities and monitor errors after every rollout stage.

## 8. Practice: Reading a Hash Version Report

Suppose today's report shows:

- `pwd-v3` increased from 78,000 to 82,000 accounts.
- `pwd-v2` decreased from 18,000 to 14,500 accounts.
- `pwd-v1` stayed constant at 3,500 accounts.
- Rehash counter from `pwd-v2` to `pwd-v3` recorded 3,400 successes today.
- Rehash counter from `pwd-v1` to `pwd-v3` did not increment.

Analyze in order:

1. Verify both inventory snapshots use the same account definition and denominator calculation.
2. Check whether the change in `pwd-v2` aligns with successful rehashes, new accounts, deleted accounts, and status changes.
3. Inspect verification counters for `pwd-v1`. If successful logins still occur under this policy, investigate why the upgrade flow did not run or failed to update.
4. Check error, latency, and resource metrics to ensure upgrades are not degrading the login service.
5. Record remaining legacy hash counts, rate of decline, and target timeline for handling inactive accounts.

Numbers in this example do not prove migration succeeded on their own. Event counters can replay or increment while database updates fail if instrumentation is not tied to storage outcomes. Therefore, `rehash success` metrics should increment only after hash and metadata updates succeed; inventory remains the final reconciliation of stored state.

## 9. Implementation Checklist

- [ ] Maintain an immutable policy registry describing the algorithm, variant, and parameters of each ID.
- [ ] Use an appropriate library parser to classify hashes; unknown formats are marked `unknown`.
- [ ] Aggregate inventory periodically with a clearly defined denominator.
- [ ] Collect metrics for counts per policy, verifications, latency, rehashes, and format errors.
- [ ] Keep metric labels low-cardinality; logs and dashboards contain no passwords or hash strings.
- [ ] Update new hashes and policy metadata atomically; rehashes use conditional updates.
- [ ] Rehash only after successful password verification.
- [ ] Ensure benchmarks and alert thresholds reflect deployment load, CPU, and memory.
- [ ] Have a plan for inactive accounts and remove legacy format support only after remaining records are handled.

When hash versions are measured properly, operations knows exactly which hash generations remain stored, how they are being used, and how upgrades affect the login service. That data enables controlled policy transitions while preserving password verification for existing accounts.
