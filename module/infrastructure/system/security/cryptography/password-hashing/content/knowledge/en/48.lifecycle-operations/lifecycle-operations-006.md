# Operations Team Training for Password Hashing

The operations team is responsible for keeping the password verification system secure, reliable, and recoverable during incidents. This work includes monitoring password KDF performance, managing algorithm configurations, supporting legacy verifier upgrades, protecting peppers and related keys, controlling changes, investigating attack indicators, and coordinating with application teams when login flows fail.

An effective training program must clarify what each role is authorized to do, which evidence to inspect, when to halt a change, and when to escalate. Operators must understand why passwords are stored using slow, salted password hashing, why parameters cannot be changed arbitrarily across all data, and how to distinguish verification errors from infrastructure capacity or secrets management incidents.

## 1. Training Objectives

After the program, operations team members will be able to:

- Explain the password storage and verification model, distinguishing password hashing from decryptable encryption and general-purpose fast hashes.
- Recognize Argon2id, bcrypt, scrypt, and PBKDF2 verifiers; understand the meaning of parameters stored with a verifier.
- Inspect KDF configurations, CPU/RAM capacity, latency, throughput, queues, and impact on login SLOs.
- Execute procedures to change KDF profiles, upgrade verifiers, and handle legacy credentials under a rollback-capable plan.
- Manage peppers and related keys following least privilege, versioning, rotation, and recovery principles.
- Detect and handle anomalies such as login floods, password spraying, credential stuffing, and verifier or pepper leaks.
- Protect sensitive data in logs, metrics, tracing, tickets, backups, and test environments.
- Collect operational evidence, rehearse runbooks, and escalate at the right time.

Training does not replace organizational approval authority or change management processes. Anyone completing this lesson must operate within their granted role and use the profiles, thresholds, and tools approved for their environment.

## 2. Role Allocation and Responsibility Boundaries

All password hashing operations should not be assigned to an undifferentiated group. The roles below serve as a reference model; a small organization may combine roles, but must still preserve separation of duties for operations with broad impact.

| Role | Primary responsibility | Typical actions | Boundaries to maintain |
|---|---|---|---|
| Application engineer | Integrates KDF libraries and verification flows | Hash, verify, rehash-on-login, handle auth errors | Do not directly change production profiles or retrieve peppers |
| SRE / Platform operator | Service health, capacity, and deployment | Monitor latency, CPU/RAM, queues, rollouts, and rollbacks | Do not read plaintext passwords or bulk-export verifiers |
| Security engineer | Password policy and risk assessment | Approve KDF profiles, threat models, incident criteria | Do not make ad-hoc production changes outside approved processes |
| Secrets / Key administrator | Manages peppers and keys | Grant access, create versions, rotate, audit KMS/HSM | Do not access account data unnecessarily |
| Incident commander | Coordinates incidents | Set severity, assign tasks, decide containment and communications | Do not perform specialized technical actions without authorized specialists |
| Auditor / Compliance partner | Verifies controls and evidence | Review configurations, permissions, logs, and change records | Access within approved scope, preferring de-identified data |
| Support / Helpdesk | Assists users | Guide resets, verify identity per procedure | Never ask users to send passwords, OTPs, or tokens via tickets |

Each service needs a technical owner and a policy approver. On-call rosters must clearly identify who is authorized to change profiles, manage peppers, operate the platform, and coordinate after-hours incidents.

## 3. Core Competencies Operators Must Master

### 3.1. Password storage and verification model

Passwords entered by users are processed in the authentication flow. When creating or changing a password, the system generates a unique random salt for the credential and runs the password KDF with an approved profile. The resulting verifier typically contains the algorithm identifier, parameters, salt, and hash output. At login, the system reads the verifier, parses the algorithm and parameters, runs verification, and performs a safe comparison via the library.

A verifier is not ciphertext to be decrypted back into a password. If the verifier database is stolen, attackers can attempt offline guessing; salts defeat shared lookup tables, while slow or memory-hard KDFs raise the cost of each guess. Therefore, both the verifier data and verification capacity must be protected against abnormal load.

### 3.2. Algorithms and operational implications

| Algorithm | Characteristics to understand | What operators must monitor |
|---|---|---|
| Argon2id | Memory-hard KDF combining side-channel resistance and memory cost | Version, memory cost, time cost, parallelism, RAM per verify, and concurrency limits |
| scrypt | Memory-hard KDF whose cost depends on N, r, and p | Expected memory, max memory limits, concurrency, and rejection of oversized parameters |
| bcrypt | Purpose-built password KDF with logarithmic cost; byte-based input limits in many implementations | Cost, behavior with passwords exceeding implementation limits, version, and compatibility |
| PBKDF2 | Iterative KDF; configuration typically includes PRF, iteration count, and output length | PRF, iteration count, verify duration, compatibility or environment cryptographic policy requirements |

Do not directly compare cost numbers across algorithms. A bcrypt cost value is not equivalent to a PBKDF2 iteration count, nor to Argon2id's memory/time cost or scrypt's N/r/p. Profile selection must rely on security policy, benchmarks on real hardware, and service SLOs.

Operations teams must know the verifier format of the library in use, such as PHC strings for algorithms supporting that format. Do not manually parse verifiers with arbitrary string splitting or assume every record uses the same algorithm. Legacy data may contain differing formats, encodings, or parameters; verifier readers must operate with bounds and reject invalid structures.

### 3.3. Salt, pepper, and keys

Salt is a random, non-secret value stored alongside the verifier so every credential has a unique salt. Pepper is an additional secret managed outside the verifier database, typically through KMS, HSM, or a secrets service. Pepper does not replace salt and must not be stored next to verifiers in the same data store.

Operators must know where peppers are stored, how the application obtains access permissions, which version is active, and recovery procedures during KMS/HSM outages. Do not store peppers in easily dumped environment variables, logs, tickets, config files, or CI pipelines. Do not copy peppers onto personal machines for testing.

### 3.4. Verification path and resource bounds

A single login may include account lookup, reading the verifier, checking rate limits, waiting for a worker, running the KDF, updating the verifier if rehash is needed, issuing a session, and MFA steps. Distinguish KDF time from total login time to isolate root causes when latency rises.

Argon2id and scrypt consume significant memory per profile. As concurrency increases, total RAM can scale roughly as concurrent verifications multiplied by memory per verify, plus process overhead. Bcrypt and PBKDF2 primarily create CPU pressure based on configuration. An attacker can abuse the login endpoint to exhaust resources if the system lacks admission control, rate limiting, queue bounds, and verifier parameter limits.

## 4. Role-Based Competency Matrix

Use this matrix to define learning content and hands-on privileges. Level 1 is awareness, level 2 is operating per runbooks, and level 3 is designing or approving within assigned scope.

| Competency | Engineer | SRE / Platform | Security | Key admin | Incident commander | Support |
|---|---:|---:|---:|---:|---:|---:|
| Explain KDF, salt, and verifier | 3 | 2 | 3 | 2 | 2 | 1 |
| Read Argon2id/bcrypt/scrypt/PBKDF2 profiles | 2 | 2 | 3 | 1 | 2 | 1 |
| Monitor latency, CPU, RAM, and queues | 2 | 3 | 2 | 1 | 2 | 1 |
| Implement rehash-on-login | 3 | 2 | 2 | 1 | 1 | 0 |
| Change production KDF profiles | 2 | 2 | 3 | 1 | 2 | 0 |
| Rotate pepper / handle key incidents | 1 | 2 | 2 | 3 | 2 | 0 |
| Investigate verifier dumps | 2 | 2 | 3 | 2 | 3 | 0 |
| Support resets and user communications | 1 | 1 | 2 | 0 | 2 | 3 |
| Collect evidence and audit trails | 2 | 3 | 3 | 3 | 3 | 1 |

The matrix does not automatically grant permissions. Production access must be managed in IAM systems and separate approval workflows. Personnel with high competency levels may still only act within their assigned roles and active permissions.

## 5. Training Path

The program can be delivered in short sessions combined with labs. Exact duration depends on team experience and system complexity.

| Stage | Content | Activity | Completion evidence |
|---|---|---|---|
| 1. Foundations | Password hashing, salt, pepper, verifier, and offline guessing | Explain a hash/verify flow on synthetic data | Concept quiz and flow diagram |
| 2. Algorithms | Argon2id, bcrypt, scrypt, PBKDF2, and verifier formats | Read sample profiles, identify invalid parameters | Sample verifier interpretation sheet |
| 3. Performance | Benchmarks, SLOs, concurrency, memory pressure, and queues | Read dashboards and analyze latency scenarios | Simulated metrics analysis report |
| 4. Lifecycle | Rehashing, migration, legacy credentials, and rollout | Perform migration on synthetic fixtures | Rollout and rollback plan |
| 5. Secrets | Pepper, KMS/HSM, versioning, and rotation | Rehearse rotation in lab environment | Key lifecycle checklist and mock audit record |
| 6. Incident response | Credential stuffing, verifier dumps, pepper compromise, and login outages | Tabletop exercise and runbook execution | Timeline, decisions, and post-exercise report |
| 7. Daily operations | Change management, access reviews, evidence, and handover | Review change records and shift handovers | Completed record per organizational template |

New team members should complete foundations and labs before joining the on-call rotation. Experienced staff may pass an initial assessment to shorten theory modules, but must still demonstrate runbook execution and awareness of system-specific risks.

## 6. Runbooks the Team Must Practice

### 6.1. Password verification health check

The objective is to determine whether the service meets SLOs and has sufficient capacity to handle verifications.

1. Confirm scope: service, environment, deployment region, and time window.
2. Check login success/failure rates, end-to-end latency, and isolated KDF latency if instrumented.
3. Check CPU, RSS, memory pressure, throttling, active worker counts, and queue depth.
4. Separate legitimate traffic, credential errors, rate limiting, and dependency failures like database or KMS.
5. Cross-check recent changes: KDF profile, library version, deployments, autoscaling, or rate-limit policies.
6. If overload threatens, apply admission control and rate limiting per runbook; never unilaterally lower KDF profiles across the board to resolve an incident.
7. Record dashboards, timestamps, impact scope, and remediation decisions.

Metrics should use low-cardinality labels like service, environment, algorithm family, profile version, and outcome. Never attach username, email, password, salt, verifier, token, full IP, or request body to metric labels.

### 6.2. Changing a KDF profile

Profile changes can impact CPU, RAM, latency, queue capacity, and credential verification. Before deploying:

- Have a documented security or operational rationale and approvers.
- Benchmark hashing and verification on machine types, container limits, and runtimes close to production.
- Evaluate concurrency and peak memory, not just single-request timings.
- Verify compatibility across all running application versions and existing verifier formats.
- Define how to identify verifiers needing upgrades, the rehash strategy, and progress metrics.
- Set rollback thresholds, canary scope, and who holds stop authority.

Deploy via canary or a small cohort. Monitor p50/p95/p99, throughput, CPU, RAM, queue wait, timeouts, and verification errors. Expand incrementally while metrics stay within approved thresholds. If thresholds are breached, halt rollout and execute the tested rollback plan.

Do not lower KDF costs system-wide merely to cut latency without evaluating security impact. If emergency load shedding is required, prioritize traffic controls, concurrency caps, capacity scaling, or isolating attack sources per runbook.

### 6.3. Rehashing and verifier migration

Rehash-on-login is typically the method for gradually upgrading credentials: after the old password is verified successfully, the application checks whether the verifier still matches the current profile. If needed, the application computes a new verifier from the user-supplied password and updates it with concurrency control.

The workflow must ensure:

1. Rehash only after verifying the old credential succeeds.
2. Generate a fresh salt and use the approved target profile.
3. Update with concurrency control against simultaneous password changes or resets; use optimistic locking/CAS or equivalent mechanisms to avoid overwriting newer credentials.
4. Never write plaintext passwords to queues, logs, or background jobs for deferred rehashing.
5. Emit metrics on verifiers needing upgrades, attempts, commits, conflicts, and failures using aggregate labels.
6. Define handling for long-inactive accounts: keep legacy boundedly, require resets, or apply risk-based policies.

Do not extract all passwords or verifiers to run an out-of-band batch rehash. Without plaintext passwords, the system cannot simply re-run a KDF over an old verifier to produce a new verifier for the same password. When old verifiers are deemed no longer acceptable, users may need to be prompted to reset passwords according to a risk-assessed plan.

### 6.4. Pepper rotation

Pepper rotation must be designed before it is needed. Design records must specify versions, storage locations, access permissions, how applications select key versions, overlap windows, and retirement criteria for old versions.

If verifiers include pepper version metadata, the application can determine which version to use for verification. When a user logs in successfully, the verifier can be upgraded to the current version if design permits and the user provides plaintext in the request. Rotation must never assume you can just swap a secret in KMS and all old verifiers will automatically work with the new secret.

When a pepper is suspected compromised, assess access scope and exposure duration, preserve KMS/HSM audit trails, block unauthorized access, plan version transitions, and identify cohorts needing resets. If old credentials cannot be verified after key revocation, forced password resets may be required. All actions must coordinate with Security, Key admins, Application owners, and the Incident commander.

## 7. Protecting Environments and Data During Training

Labs must use dummy accounts, synthetic passwords, and lab-specific secrets. Never copy production databases, verifier dumps, peppers, reset tokens, or real user data into training environments.

Mandatory rules:

- Never ask learners to submit real passwords in exercises, chat, tickets, or screenshots.
- Never use production verifiers as fixtures. Generate mock verifiers using synthetic passwords and profiles detached from real users.
- Never put production peppers into notebooks, shell history, config files, or environment variables on trainee machines.
- Never log request bodies of login, registration, password change, or reset calls in lab logs.
- Restrict read access to fixtures, artifacts, and logs; purge lab data on a set schedule.
- Never run heavy load tests or credential attacks against production without explicit approval and a testing window.
- Never send reset tokens or OTPs through support channels; use fixtures and mock codes.

If practicing verifier dump investigations, generate a synthetic dataset with mock algorithms, salts, and parameters. Exercises focus on identifying verifier types, assessing scope, and building response plans—never cracking real user passwords.

## 8. Monitoring and Operational Metrics

Operations teams must know which dashboards reflect password verification health and who owns alert response. A reference metric set:

| Metric | Meaning | Usage |
|---|---|---|
| `password_verify_duration_seconds` | KDF verification time | Track percentiles and shifts by profile |
| `login_request_duration_seconds` | Total login flow duration | Compare with KDF duration to isolate causes |
| `password_verify_total` | Verification counts by outcome | Separate success, mismatch, malformed verifier, and error |
| `password_rehash_total` | Rehash outcomes | Track attempts, commits, conflicts, and failures |
| `password_rehash_backlog` | Verifiers in cohorts needing upgrades | Estimate migration progress against a clear baseline |
| `password_verify_queue_depth` | Pending verification jobs | Spot worker saturation or admission control |
| `password_verify_memory_bytes` | Actual or estimated memory by profile | Monitor memory pressure with memory-hard KDFs |
| `pepper_key_operation_total` | Key access operations by outcome and version | Detect KMS/HSM errors or anomalous access |

Metric names are examples; adapt them to existing telemetry systems. Do not create per-account or per-request labels. Dashboards must display time, environment, deployment version, KDF profile, traffic volume, and SLO thresholds.

When an alert fires, the on-call operator must determine whether it stems from traffic shifts, library bugs, profile changes, database issues, KMS/HSM failures, or attack behavior. Do not conclude credential stuffing solely from failed login counts; correlate sources, account distributions, timing patterns, and other security signals within authorized access.

## 9. Incident Scenarios to Rehearse

### 9.1. Login flood exhausting KDF resources

**Signals:** queue depth climbs, p95/p99 login latency rises, CPU or RAM nears limits, timeout rate increases.

**Actions:** identify affected region and cohort; enable or tune rate limiting/admission control per runbook; inspect traffic sources; scale capacity if possible; ensure KDF workers stay within RAM limits; retain the security profile unless an approved decision dictates otherwise. Monitor impact on legitimate users and update the incident commander.

### 9.2. Unauthorized access to verifier database detected

**Signals:** anomalous data access alerts, out-of-process dumps, unapproved credential exports, or exfiltration indicators.

**Actions:** trigger the incident process; preserve logs and evidence; identify affected tables, backups, and time windows; assess algorithms, parameters, salts, and pepper status; revoke abused access; evaluate offline guessing exposure and define reset actions by risk level. Never send verifiers or passwords to investigators via unsecured tickets.

### 9.3. Pepper or KMS/HSM outage

**Signals:** widespread verification errors for peppered credentials, KMS latency spikes, key access denied, or anomalous audit logs.

**Actions:** separate availability issues from suspected key compromise; check versions and access permissions; follow approved recovery procedures; avoid deleting old keys before assessing impact on existing verifiers; if compromise indicators exist, coordinate with security for planned rotation and resets.

### 9.4. New profile causes latency spikes or verify errors

**Signals:** canary shows rising latency or errors, worker memory climbs, some app versions fail to read new verifiers.

**Actions:** stop expanding rollout; identify affected versions and cohorts; inspect parsers, libraries, and resource limits; roll back configuration or binary per plan; ensure already-written verifiers remain verifiable; record credentials needing reprocessing. Never bulk-delete or overwrite verifiers before identifying the root cause.

## 10. Change Management and Shift Handover Procedures

Every password hashing change needs a record sufficient for others to reconstruct the decision. Minimum contents:

- Purpose of change and risk being addressed.
- Affected service, environment, cohort, and versions.
- Current and target profiles, including algorithm, version, and parameters.
- Benchmark results, capacity estimates, and SLO impact.
- Canary plan, go/no-go criteria, rollback plan, and approvers.
- Impact on legacy verifiers, rehashing, peppers, and library compatibility.
- Post-deployment monitoring plan and on-call retention period.
- Deployment results, errors encountered, final decision, and evidence links.

During shift handover, outgoing operators must state open alerts, active rollouts, remaining legacy cohorts, queue status, KMS/HSM health, active key versions, recent changes, and who owns the next actions. Never put secrets in handover notes.

## 11. Lab Exercises

### Lab A — Reading verifiers and identifying profiles

**Input:** synthetic verifier set containing various mock algorithms and parameters.

**Task:** classify algorithms, extract versions and parameters, identify salts and outputs, and spot records with invalid formats or exceeding parser bounds. Trainees must explain why costs cannot be directly compared across algorithms.

**Pass criteria:** do not confuse verifiers with ciphertext; do not ask for plaintext; correctly identify records requiring safe rejection and escalation.

### Lab B — Reading dashboards during KDF overload

**Input:** simulated dashboard with login latency, KDF duration, CPU, RAM, queue depth, rate limits, and traffic.

**Task:** identify the bottleneck, separate KDF compute from queue wait and other dependencies; propose containment and rollout continuation thresholds.

**Pass criteria:** base decisions on multiple metrics, preserve the profile without approval to change it, and articulate impact on legitimate users.

### Lab C — Rehash-on-login plan

**Input:** synthetic verifier cohort with multiple old versions and profiles.

**Task:** design states and metrics for attempts, verify success, rehash, commits, conflicts, and failures; handle concurrent user password changes during rehash.

**Pass criteria:** rehash only after successful verification; use conditional updates; never put plaintext into background jobs; identify inactive cohorts needing separate policy.

### Lab D — Pepper version rotation

**Input:** lab KMS/HSM with two key versions and verifier fixtures carrying version metadata.

**Task:** describe rollout, overlap, credential updates on user login, old key revocation criteria, and fallback plan when keys are unavailable.

**Pass criteria:** do not assume swapping keys automatically converts old verifiers; protect access permissions; include a reset plan when verification can no longer proceed.

### Lab E — Investigating a credential incident

**Input:** simulated timeline of a verifier export, login anomaly, key access, and deployment.

**Task:** classify severity, build a timeline, determine affected data and accounts, and propose containment, recovery, and internal communications.

**Pass criteria:** preserve evidence, restrict data access, never crack user passwords, state assumptions clearly, and escalate to the proper roles.

## 12. Assessment and Competency Verification

Assessment should combine conceptual knowledge, supervised hands-on execution, and incident response scenarios. A single multiple-choice quiz does not prove an operator can handle production incidents.

| Assessment component | Content | Pass criterion |
|---|---|---|
| Core knowledge | KDF, salt, pepper, verifier, offline guessing | Explains accurately and does not confuse hashing with encryption |
| Reading configs | Algorithm, parameters, version, and format | Identifies valid profiles against internal catalog |
| Operational analysis | Latency, CPU/RAM, queues, and SLOs | Identifies root causes with evidence |
| Change exercise | Canary, migration, rollback | Executes in proper order with stop criteria |
| Secrets exercise | Key versions, access reviews, and rotation | Protects keys and records audit trails |
| Incident tabletop | Verifier dump, pepper compromise, login flood | Coordinates proper roles and preserves evidence |
| Privacy review | Logs, metrics, tickets, and lab fixtures | Does not expose credentials or unnecessary personal data |

Organizations must define passing thresholds, practice counts, evaluators, and competency validity periods. Personnel who have not passed production operations assessments may only continue training in lab environments or work under appropriate supervision. When libraries, algorithms, pepper procedures, or login architectures change, re-evaluate relevant training content.

## 13. Sustaining Knowledge and Improving the Program

Password hashing training is continuous because configurations, hardware, libraries, threat landscapes, and operational requirements evolve. Program owners should:

- Review training materials whenever KDF profiles, libraries, runtimes, KMS/HSM, or login architectures change.
- Update runbooks after incidents, exercises, or SLO changes.
- Run periodic drills covering KDF overload, verifier exposure, pepper rotation, and rehash conflicts.
- Feed lessons from post-incident reviews back into labs and checklists.
- Audit production permissions and on-call rosters on the organization's cadence.
- Track training metrics such as completion rates, lab outcomes, operational errors in drills, and incident response times.
- Remove outdated docs, profiles, and guides from places operators frequently consult.

Do not measure training quality solely by study hours. More important evidence is whether operators can read signals, follow procedures, recognize permission boundaries, and coordinate responses without exposing secrets or making uncontrolled changes.

## 14. Operational Readiness Checklist

- [ ] Every service has a clear technical owner, policy owner, and on-call roster.
- [ ] Roles and production permissions are separated with a change approval process.
- [ ] Staff understand KDFs, salts, peppers, verifiers, and differences among Argon2id, bcrypt, scrypt, and PBKDF2.
- [ ] KDF profiles are centrally managed with versions, benchmarks, and parser/resource bounds.
- [ ] Dashboards separate login latency, KDF duration, queue wait, CPU, and memory pressure.
- [ ] Runbooks for health checks, profile rollouts, rehashing, pepper rotation, and incidents have been rehearsed.
- [ ] Rehashing never requires storing or passing plaintext passwords to background jobs.
- [ ] Verifier updates protect against overwrites from concurrent resets or password changes.
- [ ] Peppers are managed in KMS/HSM or an appropriate secrets system; access is audited.
- [ ] Labs use only synthetic data and mock secrets; no production credentials enter training environments.
- [ ] Logs, metrics, traces, tickets, and artifacts contain no passwords, salts, verifiers, or peppers outside permitted scope.
- [ ] Competency criteria, evaluators, and training update schedules are established.
- [ ] Change records, rollback records, shift handovers, and evidence exist for critical operations.

An operations team is ready when each role understands its responsibilities, executes runbooks safely, and knows when to escalate beyond its granted authority or capability. This keeps password verification secure across daily operations, migrations, and incidents.
