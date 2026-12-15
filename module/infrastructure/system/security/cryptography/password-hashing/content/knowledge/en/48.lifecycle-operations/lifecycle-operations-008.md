# Periodic Password Hashing Review

Periodic reviews confirm that a system still stores and verifies passwords under current security policy as algorithms, libraries, hardware, traffic, and operational requirements evolve. A configuration that once fit can become too weak as hardware speeds up, too resource-heavy after infrastructure changes, or unsupported by its library. Regular reviews catch these shifts before they cause incidents or stall hash upgrades.

Review activities must examine the entire lifecycle: password creation and new hashes, metadata storage, login verification, legacy hash upgrades, salt/pepper management, auth endpoint protection, monitoring, and recovery. Outcomes must identify which configs remain valid, which risks need remediation, who is accountable, and completion deadlines.

## 1. Setting Review Cadence and Triggers

No single cadence fits every system. Choose a schedule based on service criticality, rate of change, audit requirements, incident detection times, and operations team capacity. Reviews can be organized across multiple cadences:

| Review cadence | Appropriate scope |
|---|---|
| Continuous or daily | Verification error alerts, KDF latency, worker saturation, credential store errors, pepper access failures, and login abuse signals |
| Monthly | Trends in legacy hashes, rehash errors, unusual shifts in algorithm distribution, alerts, and capacity |
| Quarterly or per internal control cycle | Reconciling runtime configs against policy, access rights, dependencies, benchmarks, and remediation progress |
| Annual or per risk assessment cycle | Re-evaluating policy, KDF cost targets, legal/contractual obligations, recovery plans, and algorithm support scope |

These intervals are examples for scheduling. System owners must approve actual cadences and shorten them when risk levels or rates of change demand it.

Beyond fixed schedules, trigger a review when any of the following events occur:

- Vulnerabilities or security advisories affect the KDF, library, runtime, OS, or auth components.
- Changes to Argon2id, bcrypt, scrypt, PBKDF2, cost parameters, storage formats, or library versions.
- Changes to machine types, CPU, memory, container limits, concurrency, autoscaling, or deployment platforms.
- Significant shifts in login rates, latency, KDF queues, OOM errors, or rate-limit hit rates.
- Detection of leaked password hashes, peppers, tokens, sessions, or credential incidents.
- Changes to password policies, MFA, rate limits, customer requirements, standards, or legal obligations.
- Major shifts in user counts, regions, login patterns, or third-party integrations.

An out-of-cycle review must not wait until the next scheduled date if a new event significantly alters risk.

## 2. Preparing Scope and Data Sources

Before starting, specify the service, environment, review timestamp, software versions, participants, and dependent systems. Define the questions to answer and what evidence supports conclusions.

Common data sources include:

- Password hashing policy, internal standards, and parameter approval records.
- Desired configurations in repositories/IaC and actual configuration reports from runtime.
- Library versions, lockfiles, SBOMs, images/containers, and deployment records.
- Aggregate statistics on algorithms, versions, parameters, and legacy hash counts.
- KDF benchmark results on representative hardware and sanitized production metrics.
- Metrics on verification, rehashing, CPU, memory, queues, rate limits, timeouts, and dependency errors.
- Database, secrets manager, and KMS/HSM access permissions evidence and sanitized audit logs.
- Test reports, past incidents, runbooks, and open action item lists.

You do not need to export real password hashes, salts, passwords, peppers, or tokens to run a review. Use aggregate statistics, safe runtime reports, and dedicated test fixtures. If a specific record must be inspected to troubleshoot a bug, use controlled access procedures and omit secret values from reports.

## 3. Reviewing Algorithms and KDF Parameters

Inspect the algorithms used for new passwords alongside those remaining in legacy data. Evaluate both security suitability and operational viability.

| Algorithm | Items to review |
|---|---|
| Argon2id | Version, memory cost, time cost, parallelism, salt/digest lengths, and per-worker memory limits |
| bcrypt | Prefix/version, cost factor, library byte-length input limit, and behavior on long strings |
| scrypt | `N`, `r`, `p`, memory requirements, resource bounds, and storage format |
| PBKDF2 | PRF, iteration count, salt, output length, and compatibility environment or approved crypto module requirements |

Argon2id is typically preferred for new deployments where well supported by the environment and libraries. bcrypt, scrypt, or PBKDF2 may remain necessary for compatibility, legacy systems, or deployment environment mandates. Decisions to keep or switch algorithms must document rationale, bounds, and transition plans.

Do not conclude a configuration is safe from the algorithm name alone. Parameters must be checked against what the application actually passes to the library and against approved cost targets. Verify:

- Do current parameters still satisfy active policies and security guidance?
- Do desired configuration values match runtime across all instances and deployment regions?
- Are parameters stored with the hash to verify using the creation-time configuration?
- Did the library alter defaults, parameter interpretation, or input bounds after the last upgrade?
- Are there hashes with weaker algorithms or parameters that the system still permits for verification?
- Are upper bounds enforced so tampered hash records cannot force unbounded KDF resource usage?

If changing parameters, benchmark on representative hardware, measure latency and memory under normal and peak load, and evaluate concurrency and worker capacity. The goal is raising offline guessing cost within limits that sustain stable logins. Never raise memory cost or time cost solely based on a reference number without measuring in a realistic environment.

## 4. Reviewing Salt, Pepper, and Key Management

Salts must be randomly generated using a cryptographic random source, unique per password, and stored with hash metadata. During review, verify the application uses the chosen library's salt API, the hash format preserves salts, and no custom logic builds salts from timestamps, user IDs, or non-cryptographic PRNGs.

If the system uses a pepper, check:

- Pepper resides outside the password hash store in a suitable secrets manager, KMS, or HSM.
- Only required services/roles have permission to use the pepper; key read or usage permissions are reviewed periodically.
- No peppers or key material appear in source code, images, log variables, database dumps, or evidence bundles.
- Versioning, audit trails, rotation procedures, and handling of hashes tied to old peppers exist.
- Contingency plans exist for KMS/HSM unavailability or suspected key compromise.

Pepper rotation requires a compatibility plan for existing hashes. Because the system cannot recover plaintext passwords from hashes, switching peppers usually requires waiting for successful user logins where the input password is available, or following a password reset workflow. Never delete an old pepper before identifying dependent records and completing the transition plan.

## 5. Evaluating Storage Formats and Libraries

Review hash formats as part of long-term maintainability. Every record must contain or unambiguously reference the algorithm, version, parameters, salt, and digest. Verify the parser accepts only supported formats/algorithms and validates parameters within policy bounds before running the KDF.

Questions to ask:

- Are there legacy formats that are unmaintained or whose parsers are no longer supported?
- Could short database columns, collations, or serialization layers truncate or alter hash strings?
- Are there discrepancies between formats in repositories, runtime, and actual stored data?
- Does the current library version have security patches and active vendor/maintainer support?
- Do dependencies have trusted release sources, lockfiles, and clear update processes?
- Do library upgrades preserve the ability to verify previously created hashes?

When updating libraries, review release notes, advisories, and parser/verify behavior changes. Run synthetic test vectors for every supported format. If a library drops support for a legacy format, establish a time-bounded migration or password reset roadmap; never abruptly delete support while accounts still depend on it.

## 6. Reviewing Legacy Hashes and Rehash Progress

Legacy hashes are records using algorithms, versions, or parameters that are no longer the target configuration. Build distribution reports by algorithm and policy version to track remaining counts, conversion rates, and un-upgraded cohorts.

A typical upgrade flow:

1. At login, verify the password using a still-supported legacy format.
2. After verification succeeds, check `needs_rehash` against current policy.
3. If needed, compute a new hash from the freshly entered plaintext password with a fresh salt and current parameters.
4. Update the record conditionally to avoid overwriting concurrent password changes.
5. Emit aggregate metrics on rehash outcomes and update hash distributions.
6. Set an end-of-support milestone for old formats and define inactive account handling.

Old hashes cannot be directly converted to new hashes without the original password. For accounts that have not logged in for a long time, evaluate compatibility windows and password reset triggers. If the legacy algorithm is too weak or its format has critical flaws, emergency action may be needed rather than waiting for natural logins.

Track at minimum:

- Total hashes by algorithm and policy version.
- Legacy hash share out of all accounts with credentials.
- Successful, failed, and skipped rehash counts.
- Inactive accounts still relying on legacy formats.
- Estimated time to complete migration at current rates.

Never use email, user ID, hash, salt, or token as metric labels. Report by cohorts and aggregate counts to prevent personal data exposure and excessive cardinality.

## 7. Reviewing Performance and Serving Capacity

KDF cost must be high enough to slow offline password guessing without exhausting server resources under concurrent logins. Evaluate both execution time and memory, especially with Argon2id and scrypt.

| Metric | Review question |
|---|---|
| Verify latency p50/p95/p99 | Is latency within service targets, and did it rise after changes? |
| CPU and memory | Are any workers saturating, swapping, or hitting OOM? |
| Concurrent verifications | Does concurrency fit memory cost and worker limits? |
| Queue depth and timeouts | Are queues growing continuously or preventing users from logging in? |
| Rate limit decisions | Are anomalous requests blocked before running the KDF? |
| Error rate | Are errors coming from libraries, hash stores, KMS/HSM, or rehash updates? |

Review where rate limits and global concurrent verification caps sit. Blocked requests should be rejected before executing resource-heavy hashing. Inspect across multiple dimensions—account, source, and global service; IP-only limits miss distributed attacks, while account-only limits can be abused to lock out legitimate users.

If latency rises, correlate against KDF change timestamps, rollouts, hardware, autoscaling, traffic, and dependencies. Never unilaterally reduce KDF parameters in production merely to shed load. If an emergency change is needed, document risk, approvals, expiration, and a plan to restore protective parameters.

## 8. Reviewing the End-to-End Authentication Flow

Evaluate password hashing within the context of the application using it. A strong KDF is insufficient if the login flow can be bypassed, leaks info, or issues sessions insecurely.

Check these steps:

- Registration and password change call the proper hash creation function with current configuration.
- Login uses the library's verification function; no homegrown hash comparisons or reversible encryption.
- Error messages never disclose whether an account exists.
- Rate limits, MFA, and anomaly detection operate across login, recovery, and related integration endpoints.
- Session IDs rotate upon authentication or privilege elevation; session/token revocation can execute when credentials are exposed.
- Password reset uses single-use, time-bounded tokens and never logs tokens.
- Secondary endpoints, legacy APIs, mobile APIs, and SSO flows do not bypass approved controls.
- Logs and telemetry contain no passwords, full hashes, peppers, cookies, or bearer tokens.

Test in a staging/test environment using dummy accounts. If an auth path bypasses rate limits or uses an unexpected legacy hash policy, log it as an actionable finding and scope affected accounts/endpoints.

## 9. Reviewing Access Rights, Monitoring, and Incident Response

Check who holds permissions to read credential stores, alter KDF configs, access peppers, deploy services, and export audit logs. Separate development, approval, deployment, and sensitive data administration roles as appropriate. Confirm temporary access is revoked once tasks finish.

Evaluate whether dashboards and alerts cover these signals:

- Spikes in internal verification errors or parse failures.
- p95/p99 latency, concurrent verifications, queues, and KDF worker OOMs.
- Hash store read/write failures and pepper/KMS/HSM access failures.
- Rate-limit trigger rates, login failures, and anomalous credential stuffing behavior.
- Rehash failures or legacy hash ratios stalling against plan.
- Missing metrics, exporters, or audit pipelines.

Inspect runbooks for compromised hash databases, exposed peppers, stolen sessions/tokens, vulnerable KDF libraries, and resource-exhaustion incidents. Rehearse at least scoping, revoking sessions/tokens, changing or resetting passwords when needed, preserving evidence, notifying users, and confirming system recovery.

## 10. Process for Executing a Review Cycle

A review cycle can follow this sequence:

1. **Open review cycle:** define scope, owner, timeframe, triggers, and baseline requirements to audit against.
2. **Collect data:** gather policies, runtime configs, dependencies, metrics, test reports, and sanitized audit evidence.
3. **Reconcile:** compare actual configs against policy, verifying algorithms, parameters, salts/peppers, formats, and library versions.
4. **Operational evaluation:** review performance, concurrency, rate limits, verify errors, rehashing, and legacy hashes.
5. **Control check:** review permissions, logging, alerts, retention, and incident runbooks.
6. **Classify findings:** record severity, scope, evidence, impact, and probable root causes.
7. **Plan remediation:** assign owners, deadlines, interim mitigations, rollout/rollback plans, and closure criteria.
8. **Approve and archive:** authorized owners sign off on findings, exceptions, and accepted risks.
9. **Track to closure:** verify remediation evidence, update status, and carry over open findings to the next cycle.

Never mark a finding closed simply because a pull request merged. Verify the change deployed to the target environment, runtime configs match, and post-deployment tests passed.

## 11. Review Report Template

The following template can store review outcomes. Fields in brackets must be populated with verified real data.

```yaml
review:
  id: "[review-id]"
  service: "[authentication-service]"
  environment: "[production/staging]"
  period: "[period]"
  reviewed_at: "[UTC timestamp]"
  owner: "[responsible team/person]"
  trigger: "[scheduled/change/incident/advisory]"
scope:
  algorithms_reviewed:
    - argon2id
    - bcrypt
    - scrypt
    - pbkdf2
  runtime_versions: "[service and library versions]"
  policy_version: "[approved policy version]"
findings:
  - id: "[finding-id]"
    severity: "[critical/high/medium/low]"
    description: "[verified finding]"
    evidence: "[evidence reference]"
    owner: "[action owner]"
    due_date: "[date]"
    status: "[open/in-progress/closed]"
decisions:
  parameter_change_required: "[yes/no and rationale]"
  legacy_migration_required: "[yes/no and scope]"
  exceptions: "[approved exceptions or none]"
approval:
  reviewer: "[reviewer]"
  approver: "[approver]"
  approved_at: "[UTC timestamp]"
next_review:
  date_or_trigger: "[date or event]"
```

This is a record template, not a completed review result. Do not fill in speculative values or treat example text as production evidence. Documents must link to corresponding reports, commits, deployment IDs, dashboards, and test runs; references must let auditors trace back to exact sources.

## 12. Assessing and Prioritizing Findings

Classify findings by impact and exploitability, not just bug count. A fast hashing algorithm or missing per-record salt can be high risk if the credential store is potentially accessible. A small but persistent latency warning can escalate into an availability incident as traffic grows.

| Severity | Examples | Handling |
|---|---|---|
| Critical | Pepper or credential store exposed; insecure password storage algorithm broadly deployed; authentication bypassed | Trigger incident response, halt ongoing access, and remediate immediately per response plan |
| High | KDF parameters below policy, parser permits unbounded parameters, auth endpoint bypasses rate limits | Set short remediation deadlines, interim mitigations, and post-deployment verification |
| Medium | Slow legacy hash migration, alert missing a signal, access rights not fully reviewed | Plan with owner/deadline and track into the next cycle |
| Low | Outdated docs, evidence metadata missing non-protective fields | Address within documentation and control maintenance cycles |

Specific severities must follow the organization's risk classification framework. If accepting an exception, record approver, rationale, residual risk, compensating controls, expiration date, and re-evaluation conditions. Exceptions must not automatically roll over across review cycles.

## 13. Review Cycle Completion Criteria

A review cycle is complete when:

- Scope, triggers, timeframe, owner, and policy version are clearly recorded.
- Algorithms, library versions, and runtime parameters have been reconciled against policy.
- Salts, peppers, and key access permissions are inspected against actual design.
- Storage formats, parsers, parameter bounds, and legacy hash compatibility are evaluated.
- Benchmarks and production metrics show the KDF still meets security and serving-capacity goals.
- Rehash progress, verification errors, rate limits, and secondary auth endpoints are reviewed.
- Logging, alerting, retention, access rights, and incident runbooks are reviewed.
- Every finding has severity, evidence, owner, deadline, and closure criteria.
- Approved exceptions have expiration dates and appropriate compensating controls.
- Results are archived in a controlled evidence repository with a scheduled date or trigger for the next cycle.

Periodic reviews turn password hashing policy into a living control aligned with system evolution. When outcomes tie directly to runtime configs, operational metrics, and owned actions, organizations maintain offline password-guessing resistance while keeping login flows reliable.
