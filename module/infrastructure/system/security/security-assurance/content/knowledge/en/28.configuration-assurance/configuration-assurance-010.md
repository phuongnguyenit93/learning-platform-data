# Configuration Evidence in Security Assurance

## 1. What does configuration evidence prove?

In **Configuration assurance**, a configuration is considered to meet security requirements only when verified reliably and reproducibly. An approved policy file, command output from a host, data from a cloud management API, and a "compliant" status on a dashboard are different kinds of evidence: each answers part of the question, with distinct reliability and limitations.

Within the **SECURITY_SECURITY_ASSURANCE** program, evidence-based assessment must link **security objective → risk → requirement → security control → deployment state → check result → finding/remediation**. Configuration evidence is data with clear provenance, scope, and timestamp enabling reviewers to conclude whether a configuration requirement is met, unmet, or lacks sufficient information to decide.

Example: a baseline requires Linux bastion hosts *not to allow direct root login via SSH*. The following pieces of information are not equivalent:

- **Requirement:** "Forbid direct root SSH" is the criterion to prove, not evidence itself.
- **Deployment intent:** Ansible code declaring `PermitRootLogin no` proves *configuration intent*, not that the host is running that value.
- **Effective state:** `sshd -T` output for a connection context shows the configuration the SSH daemon interprets at measurement time.
- **Observed behavior:** an authorized test confirming root is rejected shows the checked condition holds on the tested access path.
- **Assurance conclusion:** `PASS`/`FAIL` is meaningful only when tied to the baseline, asset, test scope, and raw evidence above.

A screenshot lacking hostname or measurement date is generally insufficient to confirm state across the entire system. Conversely, a record holding measurement method, expected and observed values, policy version, and data source can be independently re-verified by operations, auditors, or finding owners.

### Learning objectives

After this lesson, learners can:

1. Classify configuration evidence by source and evidentiary strength.
2. Structure an evidence package linking controls, baselines, assets, measurements, and conclusions.
3. Collect configuration data from Linux, Windows, cloud, and configuration management systems.
4. Assess completeness, freshness, integrity, and reliability of evidence.
5. Track drift, manage exceptions, and prove remediation outcomes across retests.

## 2. Distinguishing requirements, evidence, and conclusions

Separate three elements: **the claim to prove**, **supporting data (evidence)**, and **rule-based judgment (assessment)**. This separation allows re-evaluating conclusions when baselines evolve while preserving historical measurement data.

| Element | Example | Question to answer |
|---|---|---|
| Security objective | Reduce risk of admin privilege abuse | Why must the control exist? |
| Control and check criteria | `OS-SSH-01`: on Linux bastions, direct root SSH is forbidden | What is the pass condition, and to whom does it apply? |
| Approved baseline | `linux-bastion-v3`, `permitrootlogin no` | Which value is the benchmark at assessment time? |
| Raw evidence | `sshd -T -C ...` output, exit code, timestamp | What did the host actually return, and how was it collected? |
| Evaluation result | `FAIL` when observing `permitrootlogin prohibit-password` | Does the observation match criteria? |
| Finding and handling | `CFG-241`, owner, deadline, retest evidence | Who handles it, and how is remediation proven? |

A **conclusion record** never replaces **raw evidence**. Storing only `PASS` makes it impossible later to determine whether the scanner had sufficient permissions, whether the script computed effective values accurately, or which baseline version applied.

The converse is also true: **raw data without evaluation criteria** merely reflects state, not an assurance result. For instance, a list of 200 listening ports does not reveal which ports are legitimate without architecture and machine role context.

## 3. Classifying evidence sources

Combine multiple evidence layers suited to risk and control characteristics.

| Layer | Example sources | Can prove | Limitations to document |
|---|---|---|---|
| **Design/policy** | Baselines, requirements, architecture approvals, control mappings | Expected criteria and scope | Does not prove real environments applied it |
| **Desired state** | Terraform plan/state, Ansible inventory/playbooks, GPO, MDM, image templates | Configuration intent and deployment source | May diverge from running hosts; state may miss runtime |
| **Deployed configuration** | Files, registry, OS security policies, firewall configs, cloud APIs | Values stored or returned by management systems | Can be overridden, unloaded, or changed out of band |
| **Effective state** | `sshd -T`, active applied firewall profiles, service runtime | Values actually used by the service/OS in measured context | Valid only for the timestamp, host, and test conditions |
| **Behavioral testing** | Controlled connectivity tests, access permission checks, audit event generation | Control operates in tested scenarios | Test samples are bounded; passing does not rule out all attack paths |
| **Monitoring and history** | SIEM logs, drift detection, change logs, tickets, patches, agent heartbeats | Changes, events, and handling chains over time | Logs may drop events or drift in time; verify source and coverage |
| **Third-party attestation** | Auditor reports, external tool results, scoped attestations | Independent assessment or confirmation perspective | Must check date, methodology, scope, and attestor responsibility |

For critical controls such as privileged accounts, network segmentation, encryption, and audit trails, screenshots from configuration tools alone rarely suffice. Reconcile **effective state** and, when safe and approved, **actual behavior**.

### Example: three evidence layers of a host firewall

1. **Declared:** rulesets stored in the config repository or management policy state admin connections are allowed only from approved subnets.
2. **Effective:** the host firewall is running, on the right profile, with rulesets loaded for the corresponding interfaces/bindings.
3. **Behavioral:** from an unauthorized network zone, test connections to the admin port are blocked; from an authorized zone, valid flows succeed.

Conclusions must specify *direction (inbound/outbound)*, *protocol/port*, *source/destination*, and *timestamp*. A test on one interface does not automatically prove all remaining paths.

## 4. Attributes that make evidence valuable

Good evidence is not necessarily a long report; it must answer key audit questions.

| Attribute | Evaluation criteria | Risk if missing |
|---|---|---|
| **Relevance** | Data matches the right control, asset, OS version, and environment | Using properly formatted logs from the wrong host |
| **Provenance** | Identifies collecting actor/agent, API/host source, tool version, and execution privileges | Cannot verify how data was produced |
| **Accuracy** | Command/method fits effective config, checks errors and applicability conditions | Reporting `PASS` from stale values or wrong commands |
| **Completeness** | Covers expected assets and controls; reports unmeasurable gaps | Hides offline hosts or skipped controls |
| **Freshness** | UTC timestamp, evidence age, risk-based validity window | Using last week's evidence for today's change |
| **Reproducibility** | Captures inputs, commands, context, baseline, and evaluation logic | Others cannot repeat the measurement |
| **Integrity** | Preserves originals, records hashes, or uses versioned/audit-trailed storage | Data tampered with after collection |
| **Confidentiality** | Restricted access, secret redaction, appropriate retention | Leaks sensitive configs, account lists, or tokens |

**Note on integrity:** a SHA-256 value detects content changes *if the reference hash is stored and trusted*, yet by itself it **does not prove who collected it** or **that the data reflects the intended target machine**. Pair with collector identity, authenticated collection channels, access logs, evidence versioning, and, where needed, digital signatures or tamper-resistant storage.

**Note on freshness:** evidence reflects state **at measurement time**, unless backed by trustworthy continuous monitoring. Yesterday's `PASS` record does not guarantee the host remains compliant after today's policy updates, reboots, app installs, or manual edits.

## 5. Designing an evidence record

Each evaluated control should link to structured evidence. Suggested minimal fields:

| Group | Fields to store | Role |
|---|---|---|
| Scope | `asset_id`, environment, role, OS/platform, region/tenant | Precisely identifies target |
| Control | `control_id`, `baseline_version`, source docs, applicability conditions | Ties measurement to requirement |
| Method | `collector_id`, tool/version, command/API, privileges, and context | Verifies collection approach |
| Timing | `collected_at_utc`, source time, processing time, evidence age | Evaluates freshness and event ordering |
| Observation | `expected`, `observed`, `exit_code`/API status, errors, units/context | Separates raw values from conclusions |
| Result | `result`, rule/version, rationale, confidence/limitations | Reproduces decision logic |
| Evidence | `raw_evidence_ref`, checksum, storage metadata, access controls | Retrieves and preserves originals |
| Tracking | `finding_id`, owner, `exception_id`, ticket, retest reference | Tracks discrepancies to completion |

**Illustrative** record for an SSH security control check:

```yaml
evidence_id: ev-20261128-001
asset_id: vm-bastion-01
environment: production
asset_role: linux-bastion
control_id: OS-SSH-01
baseline_version: linux-bastion-v3
claim: "Root cannot log in directly by SSH"
expected:
  permitrootlogin: "no"
observed:
  permitrootlogin: "prohibit-password"
assessment:
  result: FAIL
  rule_version: "os-ssh-01-check-v2"
  reason: "Root login still permitted through non-password methods"
collection:
  collector_id: collector-platform-01
  tool: "OpenSSH sshd"
  method: "sshd -T -C user=root,host=bastion.example.internal,addr=192.0.2.10"
  collected_at_utc: "2026-11-28T03:00:00Z"
  outcome: success
evidence:
  raw_ref: "secure-evidence/ev-20261128-001/stdout.txt"
  sha256: "<digest-calculated-from-raw-file>"
  access_classification: internal-restricted
follow_up:
  finding_id: CFG-241
  owner: platform-ops
```

*This is simulated data to illustrate schema, not a check record from a real host.* The `sha256` value is a placeholder that must be replaced by the digest computed from the saved file; never use that example string as evidence.

Typically keep **two separate artifacts**:

- **Raw artifact:** stdout/stderr, API responses, event logs, policy exports, or raw captures (if truly needed), with collection context.
- **Normalized assessment:** standardized fields, `PASS`/`FAIL` result, rationale, rule version, and reference to the raw artifact.

This separation permits updating evaluation rules or baselines and re-running comparisons against historical evidence, while clearly flagging conclusions derived solely from historical state.

## 6. Collecting evidence reproducibly

A collection workflow can follow six steps:

1. **Select asset set from inventory** reconciled with owners and environments; avoid scanning only online hosts and treating them as the full scope.
2. **Identify controls and baseline versions** by OS, role, risk tier, and approved exceptions.
3. **Record collection method:** commands/APIs, parameters, read-authorized accounts, scanner version, and expected output.
4. **Collect raw data** with UTC timestamp, exit code/API status, and errors; never discard stderr or turn errors into empty data.
5. **Evaluate against versioned rules;** assign `PASS`, `FAIL`, `INCONCLUSIVE`, `NOT_APPLICABLE` with rationale.
6. **Store and protect evidence:** link asset/control, checksum, retention, findings, and retest schedule.

### 6.1. Linux example: verifying SSH and services

The commands below illustrate Linux systems using OpenSSH, systemd, and nftables; some commands exist only on supporting distributions. Run within authorized administrative privileges and system collection policies.

```bash
# Host and platform identity data
hostnamectl
cat /etc/os-release
uname -r

# Effective SSH result for the assessed context
sudo sshd -T -C user=root,host=bastion.example.internal,addr=192.0.2.10 \
  | grep -E '^(permitrootlogin|passwordauthentication|pubkeyauthentication) '

# Service status and listening TCP ports
systemctl is-active sshd   # Some distributions use the name ssh
sudo ss -lntup

# Applicable only if the system uses nftables with read permissions
sudo nft list ruleset
```

When saving output, record **host, timestamp, full command, exit code, tool version, and execution privileges**. Never rely on `grep` alone: if `sshd -T` errors or omits the required field, the check status is `INCONCLUSIVE`; an unchecked pipeline can mask command errors before the `|` operator.

To spot overrides, inspect `Include`, `Match`, configuration management tools, and whether the daemon reloaded after edits. Configs on disk can differ from running process state if changes have not taken effect; behavioral testing or live inspection may be necessary depending on the control.

### 6.2. Windows example: checking applied policies

```powershell
# Windows version to tie evidence to platform
Get-ComputerInfo -Property WindowsProductName,WindowsVersion,OsBuildNumber

# Active firewall profile status
Get-NetFirewallProfile -PolicyStore ActiveStore |
  Select-Object Name,Enabled,DefaultInboundAction,DefaultOutboundAction

# Host-level effective firewall rules
Get-NetFirewallRule -PolicyStore ActiveStore |
  Select-Object DisplayName,Enabled,Direction,Action

# Identify GPOs applied to the computer
gpresult /scope computer /r

# System-effective audit policy
auditpol /get /category:*
```

These commands reveal only partial state; when criteria mandate specific ports/source IPs, also inspect address/port filters, active profiles, network paths, and connectivity behavior. In domain environments, inspect GPO/MDM policies alongside effective policies; local policy snapshots may not reflect applied settings.

### 6.3. Cloud and Infrastructure as Code

In the cloud, separate **declared configuration** (IaC), **deployed resources** (reading current APIs), and **path behavior**. For instance, Terraform restricting SSH to an admin subnet may differ from the security group actually attached to a VM due to out-of-pipeline edits, wrong resource bindings, or drift.

For a cloud network access control, the evidence package may include:

- Commit/tag and policy-as-code check results for Terraform or equivalent IaC templates.
- Resource ID, region, account/project, timestamp, and API output showing rules actually bound to the tested workload.
- Path analysis results and, where approved, traffic tests from representative source zones.
- Links to change requests and post-deployment scanner runs; drift detection results if available.

Never place API tokens, private keys, pipeline secrets, connection strings, or customer data into raw evidence. A deployer's statement that "Terraform ran" carries very narrow evidentiary value.

## 7. Deciding PASS, FAIL, and insufficient-evidence states

Maintain **deterministic evaluation rules** applied consistently per control version. A foundational model:

| Status | Usage condition | Action |
|---|---|---|
| `PASS` | Control applies; data collected validly and matches expected value/condition | Store evidence, monitor data age and drift |
| `FAIL` | Control applies; collection succeeded yet observation violates criteria | Create finding, assess risk, assign remediation, and retest |
| `INCONCLUSIVE` | Unable to conclude due to lost connectivity, permission errors, missing fields, untrusted source, or stale data | Log exact error, restore measurement capability, or perform supplementary checks |
| `NOT_APPLICABLE` | Control does not apply to the asset per defined conditions and rationale | Record rationale/scoping logic |
| Approved exception | Risk acceptance decision exists with scope, approver, and expiration | Track `exception_id` separately; never rewrite observed value to `PASS` |

Pseudocode logic for the SSH control:

```text
if asset.os_family != "linux" or asset.role != "bastion":
    return NOT_APPLICABLE with reason

if baseline_version is missing or evidence.age > allowed_age:
    return INCONCLUSIVE with reason

if collection.error or collection.exit_code != 0:
    return INCONCLUSIVE with original_error

if effective_config.permitrootlogin == "no":
    return PASS
else:
    return FAIL with observed_value
```

**Check conditions must align closely with the objective.** For example, requiring `passwordauthentication no` is insufficient to prove root login is blocked; `permitrootlogin no` matches the criterion "root cannot SSH directly" in OpenSSH. For controls requiring effective behavior, a `PASS` at the config layer should be recorded strictly as *passed configuration check*; end-to-end conclusions need supplementary evidence.

In reporting, **coverage** and **pass rate** are distinct quantities. Across 100 in-scope hosts where 80 are measured successfully and 78 pass, report:

- Successful assessment coverage: **80/100 = 80%**.
- Pass rate among successfully checked hosts: **78/80 = 97.5%**.
- The 20 unassessed hosts must be displayed separately; there is insufficient basis to claim 97.5% fleet compliance.

When each host carries multiple controls, specify whether the unit is *host*, *control*, or *host-control pair*. Avoid comparing ratios with mismatched denominators.

## 8. Preservation, integrity, and chain of custody

An evidence package requires full traceability from creation through auditing or retention expiry.

```mermaid
flowchart LR
    A["Requirement / risk"] --> B["Versioned control<br/>+ baseline"]
    B --> C["Asset + scope"]
    C --> D["Collector + method<br/>+ UTC timestamp"]
    D --> E["Raw evidence<br/>+ hash + metadata"]
    E --> F["Evaluation rule<br/>PASS / FAIL / INCONCLUSIVE"]
    F --> G["Finding / exception<br/>/ remediation"]
    G --> H["Retest evidence<br/>+ closure record"]
```

The **chain of custody / provenance** should record: which user or service identity created the artifact, from which asset, at what time, where the file moved and was stored, what transformations occurred, and who accessed/approved the conclusion.

An organization may use versioned object storage with immutability policies, audit-logged repositories, or integrated GRC tools. Mechanisms depend on requirements; what must be proven is that critical evidence cannot be silently altered and exact assessment-time versions remain retrievable.

**Example verifying checksum of a stored raw file** (on an authorized system):

```bash
sha256sum ssh-effective-config.txt
```

If the hash is recorded in the manifest, future retrievals can recompute and compare hashes. Any processing—such as stripping secrets, normalizing logs, or reformatting output—must be logged. If redaction is necessary, generate a **redacted copy** linked to the original inside a controlled secure vault; if policy forbids storing originals containing secrets, never collect them in the first place.

### Protecting data inside evidence

Configuration data can expose machine names, accounts, internal hostnames, IPs, firewall rules, file paths, authorization models, or secrets. Apply these principles:

- **Minimization:** collect only fields truly needed to prove the control; avoid dumping all environment variables, secret files, or configs containing credentials.
- **Access control:** control/audit personnel view only needed scope; govern collector service accounts and access history.
- **Protection in transit and at rest:** use authenticated channels, appropriate encryption, and anti-tampering controls per system policy.
- **Lifecycle:** define retention periods, expiration/deletion rules, custodianship, and handling when staff or assets change.
- **Collector self-logging:** capture errors, missing fields, version changes, permission losses, and collection drop-offs.

## 9. Evidence in testing, auditing, and continuous operations

Do not wait until audit week to collect evidence. Observe the same control across multiple stages:

| Stage | Evidence to maintain | Purpose |
|---|---|---|
| Design and risk assessment | Control mappings, baselines, applicability decisions | Define target standard |
| Image/IaC build | Policy-as-code results, artifact checks, and pipeline logs | Catch discrepancies pre-deployment |
| Provisioning | Deployment logs, image versions, asset IDs, and policies | Link requirements to applied versions |
| Post-deployment | API/host queries, runtime policies, appropriate behavioral checks | Prove actual state |
| Operations | Periodic/event-driven scans, drift alerts, logs/telemetry | Detect unexpected changes |
| Finding remediation | Tickets, change approvals, before/after raw evidence, retests | Prove root cause addressed |
| Audit | Indexed evidence package with scope, history, and limitations | Enable independent reconstruction of conclusions |

**Events that should trigger re-measurement:** baseline updates, image changes, OS upgrades, GPO/MDM edits, network policy changes, admin group edits, key rotations, security tool rollouts, drift detections, hosts restored from backup, or major risk changes.

Scans can run daily, weekly, or event-driven depending on risk. No fixed schedule fits every system. If evidence exceeds allowed age, flip status to `INCONCLUSIVE` or mark `STALE` in metadata and trigger re-measurement; never continue asserting current compliance from stale results.

### Detecting and handling drift with evidence

Configuration drift is the difference between **expected state** and **observed state**. Drift stems from manual edits, GPO/MDM rollouts, image replacements, app installers, emergency actions, or third-party updates.

When drift is detected, evidence must capture at least:

1. Baseline version and previously compliant value.
2. Current drifted value, timestamp, and measurement tool.
3. Related change events if present; avoid inferring causality from timestamp coincidence alone.
4. Resulting risk and business impact.
5. Remediation decision or authorized exception.
6. Re-measured value, timestamp, outcome, and link to finding.

Automatically reverting configs to baseline can disrupt networks, lock out logins, or impact services. High-risk changes need canary tests, rollback plans, and post-deployment reachability checks.

## 10. Practical scenario: investigating conflicting evidence

**Context:** A production Linux bastion has control `OS-SSH-01` forbidding direct root SSH login. The Ansible pipeline shows "successful." An old scanner dashboard reports "compliant," yet an engineer discovers root can still log in with a public key.

**Collected evidence sources:**

| Source | Value / observation | Meaning |
|---|---|---|
| Ansible playbook version `v3` | `PermitRootLogin no` | Shows configuration management intent |
| Pipeline run 5 days ago | `success` | Shows task completed under pipeline conditions |
| Scanner report 7 days ago | `PASS`, lacks raw output | Stale evidence, insufficient for re-verification |
| Current `sshd -T -C` for root context | `permitrootlogin prohibit-password` | Effective config permits certain root login methods |
| Authorized login test | Root can log in via key | Behavioral evidence for the chosen test path |

**Analysis:** the requirement "root SSH completely forbidden" fails at measurement time. Pipeline success does not prove the daemon uses the right value; the old scanner lacks raw data and is stale. Possible causes include `Include`, `Match`, unexpected precedence, or an un-reloaded process. Do not conclude root cause until checking configurations and change history.

**Recommended actions:** create a finding tied to asset and control, recording conflicting sources, risk level, and owner. Operations locates the effective config source, updates the authoritative management source, validates syntax, tests on a canary, and secures emergency access before reloading the service.

**Closing the finding:** save fresh `sshd -T -C` output showing `permitrootlogin no`, test that root SSH is rejected while valid admin accounts still work, and retain change tickets plus before/after raw evidence. The dashboard updates only after fresh check results using the defined method and baseline.

This scenario shows that an "evidence package" can contain **sources yielding conflicting results**. Assessors must examine discrepancies in *timing, scope, source, and context*, resolving inconsistencies before concluding.

## 11. Common mistakes when building configuration evidence

| Mistake | Consequence | Fix |
|---|---|---|
| Storing only "compliant: true" | Conclusion cannot be re-verified | Store raw output and evaluation logic version |
| Using screenshots without asset/timestamp | Cannot identify target or freshness | Attach resource ID, UTC, actor/agent, and context |
| Checking files instead of effective state | Misses overrides or unreloaded services | Combine declared, effective, and behavioral |
| Ignoring collection errors or offline hosts | Artificially inflates pass rates | Set `INCONCLUSIVE` and disclose coverage |
| Failing to classify assets/baselines | Applies wrong criteria and creates false findings | Bind role/OS/env to versioned baselines |
| Hashing without managing hash sources | Fails to prevent simultaneous tampering of file and manifest | Store trusted manifests, versioning, and audit trails |
| Storing logs containing passwords, tokens, or secrets | Creates new leaks from the assurance process itself | Minimize data, segregate storage, enforce access control |
| Treating exceptions as `PASS` | Hides unaddressed risk | Track measured status and `exception_id` separately |
| Skipping evidence re-collection after changes | Findings closed on verbal confirmation | Retest under identical conditions/criteria with fresh evidence |
| Scanning only a subset of assets | Report misrepresents the full fleet | Explicitly state population, coverage, and gaps |

## 12. Practice exercise: designing an evidence package

Suppose a team must verify the requirement: *on production Windows member servers, Windows Firewall must be enabled for active profiles; administrative paths from outside allowed networks must be blocked.*

Design a package containing:

1. **Control record:** control ID, pass criteria, baseline/version, risk source, machine list, and per-machine applicable policy.
2. **Collection method:** commands/APIs inspecting active firewall profiles, effective rules, and authorized network tests; record privileges, UTC timestamps, and test source/destination addresses.
3. **Raw evidence:** verbatim observed values and error outputs; host/OS/collector metadata; storage path, hash, and access restrictions.
4. **Assessment:** how profiles/rules/network flows are compared; distinguishing `PASS`, `FAIL`, `INCONCLUSIVE`, `NOT_APPLICABLE`.
5. **Remediation:** creating findings for non-compliant hosts, linking GPO/MDM or host policy changes, preserving before/after evidence, and retesting.
6. **Reporting:** total in-scope hosts, successfully measured, passing, failing, unmeasured, exceptions, and evidence age.

**Self-assessment questions:**

- Does a signed approved baseline file prove servers applied the baseline?
- Why does the same SSH check command require user and source address parameters?
- What information is missing from a "99% PASS" metric if unassessed assets or controls are unknown?
- What does an evidence file hash detect, and what can it not prove?
- When a cloud security group changes after the last scan, at which layers must evidence be re-collected?
- If a scanner lacks permissions to read policy on a machine, should it return `FAIL`, `PASS`, or `INCONCLUSIVE`? Why?

## 13. Completion criteria for an audit-ready evidence package

Before handoff, reviewers must confirm the package identifies **which control, which asset, which baseline version, which measurement method, at what time, what was observed, and why the conclusion was reached**. Raw evidence must be retrievable under proper permissions; collection errors, coverage gaps, exceptions, and post-scan changes must be clearly disclosed.

Configuration evidence has value when it supports **independent re-verification**, clarifying what has been proven and what remains uncertain. It connects daily system configuration to continuous security assurance: from risk identification and security control definition, through actual-state measurement and testing/auditing, to remediation and re-verification.
