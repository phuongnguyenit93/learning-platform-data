# Policy Review

A password hashing policy defines how a system generates, stores, verifies, and upgrades password verifiers. Policies must be reviewed periodically and when context changes, because algorithms, libraries, hardware, login traffic, and security requirements can all change over time. A configuration that once met its goals can become too weak, too resource-intensive, or unsuitable for a new platform.

A policy review is an evidence-backed governance activity: defining scope, assessing current risks, inspecting actual configurations, deciding whether changes are needed, obtaining approval from accountable parties, and tracking rollout through completion. Outcomes may include retaining the policy with clear rationale, raising KDF cost, switching algorithms, updating the hash upgrade workflow, adding operational controls, or planning the retirement of legacy configurations.

## Distinguishing Policy, Standard, and Deployment Configuration

Three documentation layers are typically involved, each serving a distinct purpose:

| Layer | Question to answer | Example content |
|---|---|---|
| Policy | What does the organization require and who is accountable? | All user passwords must be processed with a dedicated password KDF; do not store plaintext passwords; algorithm changes require approval. |
| Standard | What is the minimum acceptable technical bar? | Permitted algorithms, salt requirements, pepper protection, parameter selection principles, and verifier format. |
| Configuration | What specific values is the service running? | Argon2id with approved version and parameter set; policy version ID; resource limits and timeouts. |

Runbooks describe how to operate changes, handle errors, recover, and monitor. Review evidence records the data inspected, decisions, approvers, and deployment outcomes. You should not simply edit a config file and consider a review complete: configurations must be traceable back to standards and authoritative decisions.

Policy scope must clearly state which credential types are governed. This lesson focuses on user passwords verified by a service. API keys, tokens, service keys, and machine secrets have separate lifecycles; do not automatically apply a password KDF to every type of secret. If a system uses passwords for service accounts, its owner, provisioning method, and rotation schedule must be defined separately.

## When Should a Review Happen?

Review cadence should be set based on the organization's risk level and governance requirements. Regular cycles catch gradual drift; event triggers enable timely response when initial assumptions no longer hold. A policy can mandate a maximum review interval while enabling earlier reviews when the following triggers occur:

- New advisories or vulnerabilities are discovered affecting the algorithm, library, hash format, or implementation.
- Internal security standards, regulatory requirements, contracts, or compliance frameworks change.
- The system migrates clouds, changes CPU types, changes RAM limits, changes container quotas, or undergoes major hardware capacity shifts.
- Login traffic, account counts, or concurrency rises enough that KDF cost impacts SLOs.
- Signs of offline guessing, verifier leaks, account takeovers, or pepper-related incidents appear.
- The service adds new platforms, geographic regions, identity providers, or login flows.
- Support is added for longer passwords, Unicode, password managers, or input-handling rules change.
- Upgrades to runtimes, frameworks, cryptographic libraries, or changes to storage formats are planned.
- Legacy verifier ratios, inactive accounts, or hash upgrade failures exceed defined thresholds.
- Benchmarks or monitoring show that the current configuration no longer meets security or operational goals.

Do not wait for the next scheduled review if an algorithm or library version is found to be no longer recommended. During an incident, a review can convert into an emergency assessment with a narrow scope, clear approvers, and concrete remediation deadlines.

## Who Participates and Who Approves?

Reviews require a policy owner and representatives from teams who understand both risks and deployment impact. Depending on organizational scale, one person may hold multiple roles, but decisions and accountabilities must still be recorded.

| Role | Responsibility in the review |
|---|---|
| Authentication service owner | Provides architecture, inventory, actual config, traffic, and rollout plan. |
| Security team | Evaluates threat model, algorithms, parameters, salts, peppers, vulnerabilities, and control requirements. |
| Platform/SRE team | Evaluates CPU, RAM, concurrency, queues, SLOs, resource limits, and resilience. |
| Development team | Confirms libraries, parsers, verifier formats, input compatibility, and rehashing logic. |
| Risk/compliance governance | Verifies internal requirements, evidence, exceptions, and remediation deadlines. |
| Approver | Accepts residual risk and approves standards or exceptions under authority. |

Proposers should not self-approve their own exceptions when authorization processes require independent oversight. Reviews also require an owner accountable for implementation and someone to verify completion; a decision without an owner and deadline often goes unexecuted.

## Preparing Data Before Assessment

Start with a verifiable inventory. The inventory should describe verifier state without exporting passwords, full hashes, salts, peppers, or data usable for guessing attacks. Useful information typically includes:

- Services, environments, deployment regions, and relevant storage systems.
- Active algorithms, format versions, parameter sets, and policy versions.
- Account counts per verifier configuration, activity status, and cohorts needing migration.
- Salt generation method, salt length, random source, and salt storage format.
- Whether pepper is used; key version identifiers and where keys are managed, without putting key values in reports.
- Library, runtime, framework, and cryptographic dependency versions.
- Input handling: encoding, Unicode policy, size limits, long-password behavior, and historical compatibility rules.
- Verification mechanics, dummy verification, rate limiting, admission control, and error handling.
- Rehash-on-login mechanics, concurrent updates, inactive accounts, and legacy verifier retirement policy.
- Aggregate operational metrics: latency, throughput, CPU, RAM, queue wait, timeouts, errors, and impact on login SLOs.

Separate desired configuration from actual configuration. Policy may state the service must use a new profile, while some instances still run old images or a shard still holds verifiers from an earlier profile. Inspect source code, deployment configs, runtime state, and inventory data to establish actual state.

Do not include secret data in review documents. If verifier format verification is needed, use synthetic fixtures or controlled test records. Logs, dashboards, and exports supporting the review must also strip passwords, tokens, full hashes, salts, and peppers.

## Evaluating Algorithms and KDF Parameters

Reviews must check whether algorithms still fit the threat model and deployment platform. For new systems, Argon2id is typically preferred when well supported by libraries and the environment. scrypt may fit when a memory-hard KDF is needed and safely supported. bcrypt or PBKDF2 may still appear due to compatibility, ecosystem, or specific standard requirements. Never choose an algorithm simply because a single benchmark showed it was fastest.

Each algorithm has its own way of tuning cost:

| Algorithm | Parameters to review | Verification points |
|---|---|---|
| Argon2id | Version, memory cost (m), time cost (t), parallelism (p), output length | RAM consumption, verification time, concurrency limits, and library-supported profiles. |
| scrypt | N, r, p, memory limit | Memory and CPU cost, overflow checks, resource limits, and library compatibility. |
| bcrypt | Cost factor, variant version, input encoding | Exponential cost scaling; common 72-byte input limit and specific library behavior. |
| PBKDF2 | PRF, iteration count, output length | Selected PRF, current iteration count, standard requirements, and benchmarks on real hardware. |

Do not directly compare cost numbers across algorithms. For example, bcrypt's cost factor does not share units with Argon2id's memory cost or PBKDF2's iteration count. Reviews must evaluate each profile against current security standards, offline guessing resistance, and cost on the actual system.

For each profile, answer:

1. Does the profile meet the organization's approved security baseline?
2. Is the library still maintained and does it support the required version/format?
3. Are parameters set from controlled configuration, or scattered/hard-coded?
4. Are input values truncated, normalized, or transformed differently between hashing and verification?
5. Are there parser bounds so a malicious or corrupted verifier cannot request unbounded resources?
6. Does the system have capacity to handle normal and peak load without bypassing security controls?
7. Is there a plan to upgrade old verifiers when users log in or during password reset events?

Target parameter levels must come from approved baselines and current trusted guidance. Do not copy a number from an old article without checking the algorithm version, library, platform, and applicable requirements. When baselines change, document the rationale, reference sources, evaluation date, and policy version.

## Salt, Pepper, and Verifier Format

Every password must have a unique random salt generated by a cryptographically secure random number generator. Salt is not secret; it is typically stored alongside the verifier so the algorithm can verify later. Reviews must confirm salts are not reused across accounts, not derived from predictable usernames or timestamps, and not lost during backup/restore.

Pepper is an optional extra secret, typically protected separately from the verifier database via KMS, HSM, or an access-controlled secrets store. If pepper is used, reviews must check:

- Which system manages the key, who has access to use it, and how access is audited.
- Whether the verifier or metadata can identify the pepper version without exposing the key.
- Procedures for rotation, version transitions, and handling KMS/HSM outages.
- Recovery from key loss, backups, disaster recovery, and environment isolation.
- Impact of pepper rotation on users who do not log in for long periods.

Do not store pepper in the same database as verifiers, and do not put key values in logs or review documents. If pepper exposure is suspected, assess the blast radius and response plan; do not assume simply rotating the key immediately secures all old verifiers.

Verifiers should use a self-describing or explicitly versioned format containing enough information to verify and decide whether rehashing is needed. For example, the PHC format expresses the algorithm, parameters, salt, and digest. The parser must check the algorithm against an allowlist, enforce size limits, and validate parameters within valid bounds before allocating resources. Never blindly trust parameters read from the database: corrupted or tampered records can request excessive RAM/CPU.

Reviews must verify that the system retains the ability to verify old verifiers during a controlled migration window while never creating new verifiers under retired profiles. Every legacy profile must have an owner, remaining count, retirement criteria, and processing deadline.

## Evaluating Operational Cost and Abuse Resistance

Slow and memory-intensive KDFs raise offline guessing costs, but also consume resources when legitimate users log in. Attackers can exploit login endpoints to force the service into running numerous verifications. Reviews must evaluate security and operational capacity together.

Use benchmarks representative of the actual deployment environment. Measure KDF verification time and end-to-end login flow latency separately. Track p50, p95, p99, throughput, CPU, RAM, queue wait, timeouts, and errors under concurrent load. Inspect CPU quotas, memory limits, autoscaling configurations, and differences between staging and production environments.

Controls to review include:

- Rate limiting by account, IP, device, or appropriate risk signals; avoid relying solely on IP because NAT and mobile networks can group many users together.
- Admission control and concurrency limits so KDFs do not exhaust workers or memory.
- Bounded queues, timeouts, and controlled rejection behavior under overload.
- Input length limits and verifier size limits before calling the KDF.
- Dummy verification or equivalent measures to reduce timing differences causing account enumeration, with its cost factored into capacity.
- Anomaly monitoring without logging passwords or sensitive verifiers.
- Mixed-load testing covering accounts on the new profile, legacy verifiers, non-existent accounts, and failed logins.

Do not silently lower KDF costs to remediate a load incident. When changes are needed, assess security risk, set an expiry, and seek approval per procedure. During an overload incident, adjust admission control, scale resources, or throttle traffic per approved runbooks. All parameter changes require control and evidence.

## Input Handling and Password Compatibility

Password managers can generate long, random passwords containing spaces and Unicode characters. Reviews must check that data is handled consistently across the entire lifecycle. Do not trim whitespace, change case, strip special characters, or truncate strings unless policy explicitly defines that behavior.

Standardize encoding, typically UTF-8, and length measurement rules across frontend, API, backend, and the KDF library. Character counts do not always equal byte counts. If the system applies Unicode normalization, specify the normalization form and ensure identical behavior during registration, verification, and verifier upgrades. Changing normalization policy can lock out existing users, so a compatibility plan is required.

With bcrypt, many implementations have a 72-byte input limit. Verify exactly how the library in use handles longer inputs; some libraries reject, while others truncate. Prevent two passwords sharing the same prefix from accidentally being treated as identical because trailing bytes were dropped. When migrating algorithms, test long inputs, Unicode, byte boundaries, and historical data prior to rollout.

Reviews must also confirm the frontend does not block paste or password managers, the backend does not log passwords, and input errors are returned without leaking accounts or secrets.

## Rehash and Legacy Configuration Retirement Plans

When raising cost or switching algorithms, you do not necessarily have to force all users to change passwords immediately. A common strategy is rehash-on-login:

1. User submits password over an HTTPS-protected login flow.
2. Service reads the verifier and identifies the active profile/version.
3. Service verifies the password using the exact algorithm and parameters of that verifier.
4. If verification succeeds and the verifier does not meet current policy, the service generates a new verifier using the target profile.
5. Service updates the verifier safely against concurrent modifications.
6. Service logs the upgrade event with non-sensitive metadata and continues the login flow.

Only rehash after successful verification, because the service needs the plaintext password just supplied by the user. Old verifiers cannot be converted to a new algorithm merely by hashing the old hash string again; doing so produces a different secret and alters the verification protocol.

Verifier updates must handle contention with password changes, password resets, or concurrent logins. Use compare-and-swap, version columns, or equivalent transactional mechanisms so stale rehash results do not overwrite newer verifiers. If a conflict is detected, reload state and proceed per defined rules.

Low-activity accounts may never log in to trigger rehashing. Policy must govern how this cohort is handled: retain legacy verifiers for a bounded time, require resets on next login, apply risk-based targeted resets, or disable per account lifecycle rules. Do not blindly pick one option for all services; weigh user impact, risk evidence, and support capacity.

Track progress via verifier counts by profile, percentage of upgraded accounts, successful/failed rehashes, conflicts, and remaining accounts. Use a clear denominator, such as the eligible account cohort at migration start. Do not report only rehash event counts, since a single account can generate multiple events.

## Process for Conducting a Review

A review process can follow these steps:

1. **Open review:** record service scope, review period, trigger, owner, reviewers, approver, and deadline.
2. **Gather evidence:** collect current policy, standards, inventory, production configs, library versions, benchmarks, metrics, incidents, and active exceptions.
3. **Verify actual state:** compare policy against code, config, deployments, and verifier data; explicitly note anything that could not be verified.
4. **Assess risks:** review algorithms, parameters, salts, peppers, inputs, parsers, online abuse, capacity, migration, and legacy accounts.
5. **Propose decision:** retain, raise cost, switch algorithms, add controls, retire profiles, or open time-bounded exceptions.
6. **Assess impact:** model compatibility, benchmark, load test, estimate affected account counts, login SLO impact, and support plan.
7. **Approve:** record decision, residual risk, conditions, approver, and deadline.
8. **Deploy:** release in stages with monitoring and rollout stop mechanisms.
9. **Confirm:** inspect actual configuration, migration progress, errors, performance, and legacy profile removal.
10. **Close review:** archive evidence, update next review date, and convert remaining items into owned action items.

Do not mark a review complete simply because policy documentation was updated. Evidence must confirm the service deployed the decision properly, or clearly document open status, rationale, and deadlines.

## Assessing Changes Prior to Approval

Every significant change requires an impact analysis. The following table helps reviewers compare aspects that need checking:

| Aspect | Assessment question |
|---|---|
| Security | Does it increase offline guessing resistance? Does it reduce risks from old libraries or algorithms? |
| Compatibility | Can old verifiers still be verified? Do long passwords, Unicode, and password managers work? |
| Performance | How do verify latency, CPU, RAM, and throughput change at peak load? |
| Reliability | How does the service respond if KDF overloads, KMS fails, or rollout fails? |
| Data | Can the new verifier format be stored, backed up, restored, and inventoried? |
| Migration | Can upgrades happen gradually? What happens to inactive accounts? |
| Recovery | Can rollout be halted without lowering security standards or losing verification capability? |
| Compliance | Are there specific algorithm, module, or approval process requirements? |
| Users | Are resets, re-logins, or UX changes required? |

For algorithm changes, test on fixtures with dummy passwords, fresh salts, and edge cases. For parameter changes, benchmarks must use representative hardware and concurrency. For pepper changes, test accessing old key versions, new key versions, KMS failures, and recovery.

## Rollout, Monitoring, and Halt Plan

Rollouts should have clear stages: test environment, internal group, small cohort, gradual percentage ramp, and full deployment. Each stage has go/no-go criteria. Monitor login success rate, verify latency, timeouts, KDF errors, CPU, memory pressure, queues, rate-limit outcomes, and migration progress.

Feature flags or profile registries can control the profile used to create new verifiers. However, flags must not break verification of existing verifiers. Separate two decisions: the profile used for creating new verifiers and the list of profiles allowed to verify old verifiers. When halting a rollout, the service can stop creating verifiers under the new profile while still verifying already-created ones, provided that profile remains safe.

Rollbacks must be designed upfront. If a new software version causes parser bugs or format incompatibilities, you need the ability to revert to an app version that still understands existing formats. Do not overwrite newer verifiers with stale data from backups if doing so loses recent password updates. If a new profile is found to be weak or vulnerable, do not use rollback to resume creating weak verifiers; switch to another safe profile via emergency decision.

After rollout, verify actual state via inventory and telemetry. Check that instances received the config, new verifier counts, verification errors, rehash conflicts, and un-upgraded cohorts. If migration stalls, diagnose the cause rather than extending indefinitely.

## Exceptions and Risk Acceptance

Exceptions should only be used with concrete justification and compensating measures. Exception records must state:

- Policy requirement that cannot be met and affected service/scope.
- Technical or business justification, with supporting evidence.
- Resulting risk and potentially impacted parties.
- Compensating controls, such as access restrictions, enhanced monitoring, or reset plans.
- Accountable owner, approver, and expiration date.
- Remediation plan, milestones, and exception closure criteria.

Exceptions must not become permanent default configurations. Re-review when triggers change, compensating controls lose effectiveness, or deadlines arrive. Never record passwords, full hashes, salts, or peppers in exception records.

## Evidence to Retain

Evidence should enable an independent reviewer to understand decisions and verify deployment status. A review dossier may include:

| Evidence | Minimum content |
|---|---|
| Policy and standard | Before/after versions, scope, effective date, owner, and approvals. |
| Verifier inventory | Counts by algorithm/profile/version, capture timestamp, and data source; contains no secret verifiers. |
| Deployment configuration | Running profile, app/library versions, deployment regions, and production reconciliation evidence. |
| Benchmarks | Hardware, runtime, library, concurrency, measurement method, p50/p95/p99, CPU/RAM, and test limits. |
| Threat/risk assessment | Risks considered, assumptions, impact, and residual risk. |
| Testing | Test cases, results, failures, compatibility, and rollout evidence. |
| Decision | Selected option, rationale, approver, and approval date. |
| Migration | Initial cohort, progress, remaining verifiers, errors, and exit criteria. |
| Exceptions | Scope, compensating controls, owner, deadline, and status. |
| Closure | Post-deployment config, open action items, and next review date. |

Evidence must have source, timestamp, creator, and integrity checks aligned with internal procedures. Restrict access on a need-to-know basis with defined retention periods. If sharing with auditors, generate sanitized copies with sensitive info removed.

## Review Record Template

The following template can standardize records across services:

```text
Policy ID:
Policy version:
Service / environment:
Review date:
Review trigger:
Review owner:
Security reviewer:
Operations reviewer:
Approver:

Scope:
- Credential types covered:
- Algorithms and verifier profiles:
- Pepper/key management:
- Legacy cohorts:
- Exclusions and rationale:

Evidence reviewed:
- Inventory snapshot and timestamp:
- Runtime/library versions:
- Production configuration:
- Benchmark and capacity results:
- Security findings/incidents:
- Current exceptions:

Assessment:
- Algorithm and parameter status:
- Salt and pepper controls:
- Input/Unicode compatibility:
- Parser and resource limits:
- Online abuse controls:
- Rehash and migration status:
- Operational risks:

Decision:
- Retain / strengthen / migrate / retire / exception:
- Rationale:
- Residual risk:
- Required approvals:

Actions:
- Action / owner / due date / completion evidence:

Rollout and rollback:
- Stages and gates:
- Stop conditions:
- Recovery plan:

Closure:
- Production verification:
- Remaining legacy verifier count:
- Open actions/exceptions:
- Next review date:
```

This template is a documentation framework; non-applicable fields must note why. Never populate real secrets into the template.

## Common Review Scenarios

### Scenario 1: Service still uses bcrypt

Inventory shows a portion of accounts use bcrypt. Reviewers must inspect library version, cost factor, 72-byte limit behavior, compatibility, and current security baselines. If bcrypt remains acceptable in that specific context, legacy verification can be kept during the transition period while creating new verifiers with an approved profile. Plan progress tracking, inactive account handling, and a legacy profile retirement deadline.

Do not merely increase the cost factor while ignoring input limits or CPU impact. Also do not migrate by directly hashing existing bcrypt hash strings.

### Scenario 2: Migrating to Argon2id

The proposal must state Argon2id version, memory/time/parallelism cost, library, benchmarks, and expected concurrency. Test verification across deployment platforms, RAM limits, parsers, and long/Unicode password cases. Choose rehash-on-login or risk-based targeted resets. During rollout, monitor login latency, memory pressure, and verifier ratios by profile.

### Scenario 3: Environment requires PBKDF2

First verify whether the requirement stems from a standard, contract, or technical limitation, and which components it applies to. Choose PRF and iteration count per the approved baseline at deployment time; check library and operating environment. Document the rationale for choosing PBKDF2 and a plan to revisit if constraints change. Never infer that a compliance requirement means PBKDF2 is always the best choice for every service.

### Scenario 4: Pepper needs rotation

The review verifies key versions, access permissions, audits, procedures for creating new versions, and ability to use old versions during transition. Test KMS failures, backup/restore, and inactive accounts. Determine whether the system can rehash on user login or requires a reset flow. If key compromise is suspected, handle as a security incident with blast-radius assessment and response planning.

### Scenario 5: Latency rises after increasing KDF cost

Do not rush to lower parameters. Compare before/after benchmarks on identical hardware, inspect concurrency, queue wait, CPU quotas, RAM, and autoscaling. Determine whether latency rose in KDF verification or elsewhere in the login flow. Capacity, admission control, or phased rollout adjustments may be needed. If the profile must change, re-evaluate offline guessing goals and obtain approval.

### Scenario 6: KDF library has a security advisory

Identify affected versions, exploitation conditions, services, and related verifiers. Check patches, format compatibility, parser behavior, and post-upgrade benchmarks. If emergency action is needed, open an out-of-cycle review, scope by evidence, and track updates until all instances are verified.

## Common Mistakes During Policy Reviews

- **Reading docs without checking production:** policy may look right while actual running configs have drifted.
- **Checking only the algorithm:** overlooking parameters, salt, pepper, parsers, libraries, and input handling.
- **Comparing costs across algorithms:** parameters lack common units and cannot be directly ranked.
- **Selecting config from a single benchmark:** results fail to reflect concurrent load, hardware, or real SLOs.
- **Forgetting legacy accounts:** new policy lacks a plan for old verifiers and inactive accounts.
- **Marking complete with only a decision:** lacking rollout evidence and production verification.
- **Omitting owners and deadlines:** unowned action items tend to be dropped.
- **Letting expired exceptions persist:** old risks continue without re-approval.
- **Putting secrets in evidence:** hashes, salts, peppers, or passwords copied into tickets and reports.
- **Using rollback to downgrade standards:** rollout incidents leading to weaker verifiers without risk assessment.

## Reviewer Checklist

- [ ] Policy scope and credential types are clearly defined.
- [ ] Owner, reviewers, approver, and review period are recorded.
- [ ] Triggers and changes since the last cycle have been reviewed.
- [ ] Inventory reflects actual verifier configs with a capture timestamp.
- [ ] Algorithms, library versions, and parameters meet approved baselines.
- [ ] Unique, random salts are properly stored alongside verifiers.
- [ ] Pepper, if present, is isolated and has rotation/recovery plans.
- [ ] Parsers and verifier parameters have allowlists and resource bounds.
- [ ] Long passwords, Unicode, and password managers are handled consistently.
- [ ] Rate limits, dummy verify, admission control, and capacity are evaluated.
- [ ] Benchmarks represent real hardware, runtime, and concurrency.
- [ ] Rehash, inactive accounts, and old-profile retirement deadlines are planned.
- [ ] Rollout, stop conditions, and rollback are tested.
- [ ] Exceptions have owners, approvals, compensating controls, and expiration dates.
- [ ] Decisions have evidence, action items, deadlines, and deployment verification.
- [ ] Review records contain no passwords, full verifiers, salts, or peppers.

## Self-Check Questions

1. Why must a policy review inspect production configs instead of just reading documentation?
2. How do policy, standard, configuration, and runbook differ in purpose?
3. Which events should trigger an out-of-cycle review?
4. Why cannot cost factors be directly compared across Argon2id, bcrypt, scrypt, and PBKDF2?
5. What requirements must salt satisfy, and why can it be stored with the verifier?
6. How must pepper be protected and lifecycle-managed?
7. Why must parsers bound parameters read from verifiers?
8. Which metrics help assess KDF impact on login SLOs?
9. How must rehash-on-login handle concurrent user password changes?
10. Why do inactive accounts prolong migration?
11. When must an emergency review be opened?
12. What evidence proves a decision was deployed properly?
13. What fields and expiration details must an exception contain?
14. Why must rollbacks not automatically revert the system to a weaker profile?
15. What criteria allow closing a review cycle?

A good review cycle leaves behind explainable decisions, traceable configurations, accountable owners, and verification evidence. When algorithms, parameters, or processes must change, migration and operational plans must be evaluated alongside offline guessing resistance so the system continues verifying passwords securely throughout its lifecycle.
