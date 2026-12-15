# Exception Handling

## Objectives

In practice, a system may not immediately satisfy every password storage requirement: a legacy application only understands bcrypt hash formats, a service vendor does not yet support the organization's approved algorithm, or an operating environment is constrained by a specific cryptographic standard. Such situations must be handled in a controlled manner so operations teams can continue serving users while clearly knowing what risk is accepted, who is accountable, and when remediation must occur.

After this lesson, you will be able to determine when an exception is needed, assess the risk of a non-compliant password hashing configuration, select compensating controls, collect evidence, and close the exception after verifying remediation.

## What Is an Exception in Password Hashing Management?

An exception is a time-bound approval for a system, account group, or deployment phase that does not yet meet a prescribed security requirement. For example, policy mandates Argon2id with benchmarked parameters, yet a legacy service can only verify previously created bcrypt hashes. The exception documents this gap, affected scope, residual risk, compensating controls, and the plan to bring the system into compliance.

An exception does not make a weak configuration secure. It simply establishes that authorized stakeholders understand and temporarily accept the risk within a defined scope. A sound exception always has an owner, approver, expiration date, and closure criteria. Without a completion deadline or verification method, an exception easily turns into a permanent shortcut.

Key principles to uphold:

- **Clear scope:** identify the system, environment, account types, and number of affected records. Never issue a blanket exception across all applications.
- **Justification:** state which requirement is unmet, technical evidence showing the gap, and why immediate remediation is not feasible.
- **Risk assessment:** consider the likelihood of an attacker obtaining the hash database, offline guessing feasibility, prevalence of weak or reused passwords, and account compromise impact.
- **Compensating controls:** reduce the likelihood or impact of the risk while the exception remains active.
- **Timeline and roadmap:** define implementation milestones, accountable owners, completion criteria, and review dates.
- **Independent verifiability:** retain sufficient evidence for an assessor to verify both the decision and control execution.

## Distinguishing Exceptions from Operational Errors and Incidents

Not every deviation should be recorded as an exception.

| Situation | Appropriate Handling |
|---|---|
| A legacy service currently verifies bcrypt hashes while new policy mandates Argon2id; migration requires a planned upgrade | Propose a time-bound exception with migration roadmap and compensating controls |
| Argon2id configuration was misdeployed due to a release bug and can be fixed immediately | Treat as a configuration error, restore proper configuration, and record the change per operations workflow |
| A new account table is discovered storing plaintext passwords or using fast hashes like SHA-256 without proper password hashing | Remediate urgently; assess scope and treat as an incident if data was potentially accessed |
| The hash database suffered unauthorized access or theft | Trigger incident response, assess guessing feasibility and account takeover risk; never substitute an exception for incident handling |
| A group of isolated test accounts has no real passwords and is separately managed | Document environment classification and controls; file an exception only if an applicable requirement is still violated |

If hashes or authentication data may have been exposed, treat it as a security incident requiring investigation. Having a previously approved exception does not waive incident evaluation obligations.

## Exception Proposal Process

### 1. Identify the Exact Unmet Requirement

Cite the relevant requirement ID or policy clause. Record the system's current state: algorithm, library version, cost parameters, salt generation method, hash storage format, and password verification flow. Do not merely state vaguely that the system "uses an old algorithm."

For example, a record might state: "The legacy service verifies existing bcrypt records; current policy requires new hashes to use Argon2id under security-approved configuration. The service cannot read the new format until verifier upgrades are completed." Distinguish legacy records from new passwords registered or changed during the exception window.

### 2. Bound Scope and Assess Risk

List affected applications, environments, account cohorts, and record counts. Determine whether the system creates new hashes with the legacy config or only verifies existing hashes. These two cases carry very different risk levels: continuing to create weak hashes grows the backlog requiring remediation, whereas verifying only legacy data caps exposure.

Assess at minimum the following questions:

- Could an attacker obtain copies of the database, backups, or logs containing hashes?
- How expensive do the current algorithm and parameters make offline guessing on modern hardware?
- Are salts randomly generated, of sufficient length, and unique per password? Are salts stored alongside hashes for verification?
- Are there password length limits or input truncation behaviors? For instance, bcrypt enforces a 72-byte input limit in many implementations; verify the exact behavior of the library in use so two distinct passwords are not treated as identical input.
- Are users likely to reuse passwords across other services, and which accounts hold high privileges or sensitive data?
- Does the system have MFA, anomalous login monitoring, password reset workflows, and session revocation capabilities?

Do not include real user passwords or hash strings in risk records. Use aggregate counts, sanitized configurations, and synthetic examples. Password hashes themselves are sensitive authentication data: anyone obtaining them can run offline guessing unrestricted by online login rate limiters.

### 3. Select Compensating Controls

Compensating controls must address the specific root cause and attack path. Depending on the scenario, combine:

- Block creation of any additional hashes under the legacy configuration. All new registrations and password changes must use the current approved configuration.
- Upgrade hashes upon successful login. Once the library verifies the password against the legacy hash, the application computes a new hash under current policy and safely replaces it.
- Require password resets for accounts that fail to log in within the approved transition window, or high-risk accounts that cannot be upgraded via login.
- Enforce MFA on privileged accounts and strengthen anomalous login detection. MFA reduces account takeover likelihood if a password is guessed, though it does not make weak hashes secure.
- Restrict database access, separate operational privileges from authentication data read rights, protect backups, and control data exports.
- If the architecture uses a pepper, store the pepper separate from the database in a suitable secret vault or HSM, restrict access, and maintain a rotation plan. A pepper is an additive layer; it does not replace per-password salts or a proper password hashing algorithm.
- Track upgrade progress by remaining legacy record counts, alert when counts fail to decline as expected, and log conversion errors.

Disk, database, and backup encryption remain essential for protecting data at rest, yet do not replace password hashing. If an attacker obtains both hash data and decryption keys, they can still guess offline. Similarly, login screen rate limiting cannot stop password attempts run directly against a stolen copy of hashes.

### 4. Obtain Approval Before Applying

The system owner supplies technical justification and the remediation plan. The business risk owner accepts residual risk; the security team evaluates compensating controls; compliance or legal participates when contracts, standards, or regulations apply. Specific approval authority must follow organizational governance procedures.

The proposer should not self-approve risk they directly manage. If an exception is rejected, the system needs a path back to compliance, such as delaying release, disabling the affected flow, or forcing upgrades before continuing password processing.

### 5. Implement, Monitor, and Review

Once approved, operate strictly within the documented scope and timeframe. Track verifiable metrics such as remaining legacy hashes, post-login upgrade success rates, accounts requiring forced resets, verification errors, and anomalous login events. Never log passwords, peppers, secret keys, or real hashes to prove progress.

Re-evaluate upon major changes: discovery of an algorithm or library vulnerability, evidence of database access, growth in affected account counts, failure of compensating controls, or slipped migration milestones. If risk rises above approved thresholds, narrow scope, add controls, or terminate the exception early.

### 6. Close the Exception

Close an exception only after completion criteria are verified. For example: the verifier supports the new format; all new passwords use the approved configuration; remaining legacy hashes reach zero or remaining accounts have been handled per approved decision; verification and upgrade tests pass; and legacy configuration has been removed from hash generation paths.

If expiration arrives before completion, request an extension prior to expiry along with an updated risk assessment and explanation for the delay. An extension is a new decision requiring approval; never automatically prolong an exception simply by leaving its status open.

## Example: Migrating Legacy bcrypt Hashes

Suppose a service holds 40,000 accounts using bcrypt from years ago. Current policy mandates Argon2id with parameters benchmarked on production infrastructure. The current application's verifier does not yet support Argon2id formatting, so changing algorithms requires a service upgrade.

An exception can be proposed scoped strictly to the 40,000 existing bcrypt records and sufficient time to deploy the new release. The remediation plan may include:

1. Deploy a verifier supporting both the legacy bcrypt format and the new Argon2id format.
2. Switch new registrations and password changes to Argon2id immediately upon deploying the new version.
3. When a user logs in successfully with a valid password, inspect hash metadata using library-provided functions. If the hash needs upgrading, generate a new Argon2id hash and update the record.
4. Track remaining bcrypt hashes. For accounts inactive past the approved cutoff date, require a password reset at next use or apply the agreed account disposition process.
5. Test that valid passwords are accepted, invalid passwords are rejected, legacy hashes upgrade exactly once, and no code paths continue generating bcrypt hashes.
6. Reconcile post-migration metrics, archive test results, and approve exception closure.

High-level processing flow:

```mermaid
flowchart TD
    A[User submits password] --> B[Library verifies existing hash]
    B -->|Invalid| C[Reject login]
    B -->|Valid| D{Hash meets policy?}
    D -->|Yes| E[Create login session]
    D -->|No| F[Generate hash per current config]
    F --> G[Safely replace stored hash]
    G --> E
```

In live implementations, use the verification and upgrade-check APIs of a maintained password hashing library. Do not manually parse hash strings to guess parameters, write custom algorithms, or retain old hashes in logs. Replacement must handle concurrent logins safely—for example, updating only if the stored hash value still matches the exact value just verified.

## Exception Record and Evidence to Retain

The record should be concise enough for approvers to grasp the decision, yet detailed enough for auditors to re-verify. A sample record:

```yaml
exception_id: PW-HASH-LEGACY-001
requirement: "Password hashing requirement ID in current policy"
system: "Legacy authentication service"
scope:
  environment: "production"
  account_population: "Accounts retaining existing bcrypt hashes"
  record_count_at_approval: 40000
deviation:
  current_state: "Verifying existing bcrypt hashes"
  required_state: "New hashes using approved Argon2id configuration"
  reason: "Verifier requires upgrade to support new format"
risk:
  scenario: "Attacker obtains database copy and performs offline hash guessing"
  impact: "Potential account takeover if passwords are guessed"
  assessment_reference: "Risk assessment record ID"
compensating_controls:
  - "No new bcrypt hashes generated"
  - "Upgrade hashes after successful login"
  - "Enable MFA for privileged accounts"
  - "Monitor remaining legacy hash count"
remediation:
  owner: "Service owner"
  milestones:
    - "Deploy verifier supporting new format"
    - "Switch new registrations and password changes to new configuration"
    - "Dispose of accounts with remaining legacy hashes"
  completion_criteria: "No legacy hash generation paths remain; legacy records disposed"
approval:
  risk_owner: "Approver role/person"
  security_reviewer: "Reviewer role/person"
  approved_at: "YYYY-MM-DD"
  expires_at: "YYYY-MM-DD"
review:
  cadence: "Per organizationally approved schedule"
  evidence_location: "Access-controlled evidence repository"
  status: "approved"
```

This is an illustrative structure for organizations to adapt to their governance templates; never populate synthetic placeholders into production records. Evidence typically includes:

- Relevant policy clauses and sanitized descriptions of current configuration.
- List of systems, environments, account cohorts, and record counts affected at approval time.
- Risk assessment outcomes and technical reasons why immediate remediation could not complete.
- Configuration evidence showing salts are uniquely generated, algorithms and parameters are recorded, and library versions in use.
- Test results covering valid/invalid password verification, malformed hash handling, hash upgrades, and blocking legacy hash creation.
- Evidence that compensating controls operate, such as MFA configuration, database access permissions, and aggregate progress reports.
- Approval decisions, expiration dates, review schedules, extensions, and exception closure evidence.

Store evidence in an access-controlled repository subject to retention rules. Tickets, reports, or configuration screenshots must redact secrets. Never include passwords, secret salts/peppers, encryption keys, session tokens, or real password hashes in audit documents. Per-record salts are normally stored with hashes for verification; though not secret like peppers, copying authentication records outside the system should still be minimized.

## Pre-Submission Check

Proposers can self-review using these questions:

- Which exact requirement is violated, and has the affected scope been quantified?
- Does the system continue generating new hashes under a non-compliant configuration?
- Has offline guessing risk been evaluated alongside database and backup leakage scenarios?
- Do compensating controls have owners and operational evidence?
- Does the migration plan include milestones, completion criteria, and handling of inactive accounts?
- Has an authorized stakeholder accepted the risk, and is an expiration date recorded?
- Can evidence be audited without exposing passwords or authentication data?

If scope, owner, compensating controls, deadline, or approver is missing, the package is not ready for submission. If credential exposure is detected, transition to incident response in parallel with root-cause remediation.
