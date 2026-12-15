# Governance Evidence

## 1. What is governance evidence?

**Governance evidence** is a set of sourced, contextualized, and verifiable information used to prove how an identity governance decision or access control was designed, executed, and monitored.

In IAM, evidence must help answer concrete questions:

- Who was the subject granted or revoked access?
- Which permission, on which resource and scope?
- Which business need and policy authorized the decision?
- Who approved it, and what authority did they hold at approval time?
- Which system executed the change and when?
- To what extent was the actual outcome checked?
- What remains unverified, and who is accountable for next steps?

A single line stating "approved" answers very little of this. Likewise, a "job succeeded" log is insufficient to prove effective access matches what was requested.

Governance evidence holds value when it connects **authorized intent, executed actions, and verified state**, while clearly stating the scope and limits of the conclusion.

## 2. Evidence must tie to a specific assertion

Do not gather data first and assume any data proves proper governance. Define the assertion to be tested first.

For example:

> Requests for the refund-approval role in application A, within the scope of campaign X, must have valid approval prior to provisioning.

This assertion differs from:

> Terminated personnel retain no access paths to application A after the effective revocation timestamp.

The first assertion focuses on authority and sequence of processing. The second also requires verifying accounts, permissions, sessions, and related access paths in the actual architecture.

A conclusion should be accompanied by four elements:

```text
Assertion to prove
    + Subject and system scope
    + Timestamp or time window
    + Evidence and observation limits
```

"Removed group G membership for account T at 09:10" is more specific and verifiable than "user lost all access." If the system observed only group G, do not extrapolate the conclusion to local logins, direct permissions, or active sessions.

### Control design vs. control operation

Distinguish evidence of how a control is designed from evidence that the control operated across real instances.

| Evidence type | Example | What it does not automatically prove |
|---|---|---|
| Design and configuration | Policy requires approval before granting privileges | Every actual grant went through that policy |
| Operational | A request has an approval decision prior to execution time | Every request during the period met requirements |
| State | Permission snapshot read back at target | Permissions were never misgranted earlier |
| Monitoring and remediation | Discrepancy detection, remediation ticket, and verification outcome | Root cause was eliminated across all systems |

Good configuration, one well-handled case, and an aggregate report are distinct layers of evidence. They complement rather than replace one another.

## 3. Evidence chain of a permission change

An access change can generate multiple records across multiple systems:

```text
Lifecycle event or access request
    → Policy evaluation
    → Authorized decision
    → Provisioning/deprovisioning job
    → Target system change
    → Readback and reconciliation
    → Conclusion, exception, or open remediation
```

Each link answers a specific set of questions.

### Intent and basis

Inputs may be hiring, department transfer, termination, project request, or temporary access request events.

Evidence must identify the authoritative source, subject, effective timestamp, and revision of the change. When using HR data, display names should not be the sole identifier because names can collide or change.

Requests must also state business need clearly. "Requesting access for work" fails to explain why administrative rights are needed instead of read-only access.

### Evaluation and decision

Decision records must show:

- Subject and decided permission.
- Applied policy version or contents.
- Results of prerequisite checks, approvals, or relevant conflicts.
- Person or automated mechanism making the decision.
- Basis of authority at decision time.
- Timestamp, scope limits, and expiration date if any.

Storing only the reviewer ID may be insufficient to prove historical authority. That person could change roles later. Preserve or reference data explaining why they held approval authority at that time.

### Execution

Execution records must link decisions to concrete operations. One request can spawn multiple jobs, and one job can have multiple attempts.

Distinguish:

```text
requestId: intent or request
decisionId: authorized decision
operationId: specific change operation
attemptId: one execution attempt of the operation
```

Using a single shared ID and continually overwriting outcomes risks losing failed attempts, compensating actions, or partial changes.

### Verification and remediation

Verification evidence must indicate where state was observed, when, and which conditions were checked.

If a revocation operation fails or returns indeterminate outcomes, the evidence chain must continue to the remediation owner, risk mitigation decision, and post-remediation outcome. Never end the chain at an open ticket.

## 4. Object- and relationship-based evidence modeling

IAM permissions typically emerge through multiple relationships rather than a single "role" column on a user profile.

```text
Identity → account → group → role → permission → resource
```

An account may also hold direct permissions, inherit permissions via multiple groups, or face attribute-based conditions. Evidence must retain enough data to reconstruct grant paths within the assessed scope.

### Identifiers that must remain stable

Link source subjects to target accounts using managed identifiers and correlation rules. Never rely on email, username, or display group name as sole evidence when those values can change or be reused.

For permissions, separate the permission ID from the description reviewers read. If a role changes composition, historical evidence must identify which role definition version or snapshot was used.

### Conceptual data of a record

```yaml
evidenceId: evidence-730
claim:
  type: entitlement-revocation
  subjectId: person-284
  targetAccountId: account-762
  entitlementId: payment-approve
  resourceScope: business-unit-south
context:
  lifecycleRevision: 52
  policyRevision: iam-policy-18
links:
  decisionId: decision-410
  operationId: operation-620
  verificationId: verification-905
provenance:
  sourceSystem: payment-app
  sourceRecordId: account-762
  collectorId: collector-payment-read
  observedAt: "2026-11-26T09:12:00Z"
result:
  status: PARTIALLY_VERIFIED
  verifiedFact: Direct assignment no longer present
  unresolvedFact: Group-based grant not yet verified
```

This is an illustrative data model example, not a mandatory schema or product configuration. IDs and timestamps are for explanation only.

A record need not embed all raw source data in one entry. It may reference other sources, provided those references remain accessible throughout the required retention period. A URL to a screen always displaying live current data does not preserve historical state.

### Workload identities

For service accounts or workload identities, include the owner or sponsor, consuming application, environment, purpose, and expected lifecycle.

Evidence need not store the secret itself used by the workload. Store provisioning metadata, version changes, validity windows, and control check results as needed. Logging tokens or secret keys into audit records creates an additional leak vector for access credentials.

## 5. Quality attributes of governance evidence

### Provenance

Know which system data came from, which source record, which collection mechanism, and who is accountable for that source.

A CSV export sent by someone can be helpful, yet without knowing filter scope, export timestamp, and the exporter's privileges, do not assume it represents the complete system population.

### Accuracy

Identifiers, correlation logic, and permission interpretations must be right. An intact record linking two accounts belonging to two different people remains false evidence for the assertion under test.

Data normalization steps should preserve ties to raw source data, mapping rule versions, and unmatched items.

### Completeness

Know the intended population requiring assessment, which sources succeeded in collection, and which remain missing.

Errors that easily leave evidence incomplete while looking valid include:

- Connectors losing read permission for certain groups or tenants.
- Fetching only the first page of paginated results.
- Filters accidentally excluding disabled accounts or unowned accounts.
- Unprocessed gaps in event queues.
- Collecting only direct assignments while missing group-inherited paths.
- Dropping correlation-error records from reports silently.

A list with zero error rows does not prove completeness. Separate evidence of the collection process and observation scope is required.

### Timeliness

Data must match the assertion's timeframe. Last week's snapshot is insufficient to assert a permission was revoked today.

Track event occurrence time, effective time, observation time, and ingestion time. Latency among them can alter conclusions.

### Integrity and retrievability

Evidence must be protected against untracked modification while staying readable, explainable, and linkable when needed.

An archive preserving raw files intact yet missing decryption tools, decryption keys, or field definitions still fails evidence retrieval needs.

### Relevance and limits

Data has value only relative to the question being proven. A successful login log does not directly prove a role assignment was approved.

Conclusions must stay within source boundaries. If only configuration state was observed, describe it as configuration state; do not extrapolate into claims about every runtime access request.

## 6. Timing, versioning, and concurrent changes

An evidence chain can appear out of order if a single timestamp field is used for all events.

| Timestamp | Meaning |
|---|---|
| Event time | When the event was recorded as occurring by the source system |
| Effective time | When the requested change takes effect |
| Decision time | When the decision was made |
| Execution time | When the operation ran or target reported processing |
| Observation time | When state was read back |
| Ingestion time | When data arrived in the evidence store |

Use explicit time-zone representations. Clock synchronization and skew monitoring reduce confusion, though close timestamps do not prove causality. Correlation IDs, version numbers, and source event ordering remain necessary.

### Prior decisions can become invalid

An access request approved while a user was employed may no longer be appropriate after termination. Records must show which decision was superseded and which operations remain pending.

If an old job already caused effects on the target, marking the job "superseded" does not automatically revoke permissions. Evidence must track both effects that occurred and actions restoring the new desired state.

### Snapshots and dynamic data

Snapshots preserve information reviewed at one point in time. When reporting over a long period, combine snapshots with intra-period changes or explicitly state the report evaluates a point in time.

Reading only period-end state cannot prove sensitive privileges were never granted out-of-band mid-period. Conversely, a past grant record does not prove the permission remains active now.

## 7. Protecting evidence while protecting sensitive data

### Controlling readers and editors

Governance records can reveal organizational structure, admin accounts, access to sensitive data, and HR history.

Segregate permissions to view, create, export, and manage evidence. If one subject can self-grant permissions, edit logs, and self-certify reports unchecked, evidence trustworthiness collapses.

Appropriate measures include separating evidence-store administration from access operators, auditing administrative actions, and forwarding logs to storage with independent access controls.

### Preserving history instead of editing silently

When bad data is found, do not erase traces and replace them with a record that looks right from the start.

Create an addendum referencing the original record, noting reason, actor, timestamp, and impact on conclusions. Subsequent reports should indicate which evidence version they rely upon.

Append-only storage, versioning, or immutability/delete-protection features of storage repositories help control changes. Select based on real requirements and risk rather than assuming one technology guarantees every evidence property.

### What do hashes and signatures prove?

Hashes help detect content diverging from a trusted reference. However:

- Hashes do not prove original data was accurate.
- Hashes do not independently identify who created the data.
- If a modifier can alter both file and hash together, comparison checks may fail to detect tampering.
- Hashing a redacted file produces a different hash from the original file.

Digital signatures can add information about the signer and tampering of signed content, within the assurance boundaries of the signing mechanism and key management. They do not by themselves prove a permission was revoked from the right person.

When using hashes or signatures, define exact protected data, trusted reference sources, key management rights, and future verification procedures.

### Data minimization and retention

Store only data required for proof. Passwords, session tokens, refresh tokens, and secret keys should not appear in log payloads or evidence screenshots.

If redaction is needed when sharing, maintain clear links between protected originals and redacted copies. Never describe a redacted copy as byte-identical to the original.

Retention, backup, and deletion schedules must align with organizational policies and data types. No single universal day count fits all IAM evidence.

## 8. Evidence for common IAM controls

| Assertion to evaluate | Relevant evidence | Limits to note |
|---|---|---|
| Access grants are approved | Request, policy, approver, timestamp, link to grant action | Must reconcile against grants lacking requests in managed sources |
| Access remains appropriate for work | Review snapshot, business context, reviewer, decision, exceptions | One certification does not guarantee needs do not change afterward |
| Revocation decisions were executed | Decision, revocation operation, readback, related grant paths | Deleting one path does not prove all effective access is gone |
| No SoD conflicts within scope | Conflict rules, consolidated permission data, evaluation results, exceptions | Quality depends on identity matching and permission coverage |
| Terminated accounts were handled | Effective event, account links, disable/revoke actions, verification | Disabling SSO does not prove all sessions or local logins stopped |
| Temporary privileges expired | Approval, duration, activation records, expiration result, verification | Having an expiration date on the request does not prove target removal |
| MFA policy enforced for defined scope | Policy, target population, relevant authentication flow evidence | Enrolling an MFA factor does not prove every access required MFA |
| Workload identities have valid owners | Owner link, purpose, permissions, duration, lifecycle confirmation | A name in the owner field is insufficient if that person left or lost accountability |

This table helps avoid over-claiming beyond evidence. For instance, "MFA configuration enabled" and "specific request satisfied MFA policy" are distinct assertions needing different supporting data.

For permissions formed via RBAC or ABAC, preserve role versions, policies, and relevant attributes as needed. Recording only current role names may fail to reconstruct permissions at historical moments.

## 9. Example: proving revocation of approval permissions

The organization requires revoking An's payment approval permissions after department transfer. An held the same permission via a direct assignment and a project group.

Timestamps below are illustrative UTC times.

| Timestamp | Record or observation | What can be concluded |
|---|---|---|
| 09:00 | Department transfer event received, effective 09:00 | Basis exists to change permission need from effective mark |
| 09:02 | Revocation decision, linked policy and authorized person | Revocation intent established |
| 09:04 | Connector reports direct assignment removal succeeded | Evidence of result received by connector |
| 09:05 | Readback shows direct assignment gone | Direct assignment absent within read source and scope |
| 09:06 | Command to remove project group timed out | Uncertain whether group operation took effect |
| 09:08 | Re-read shows An still in project group | Group-based grant path still exists |
| 09:12 | After retry/remediation, readback confirms both grant paths absent within collected scope | Post-condition achieved for identified permission links |
| 09:15 | Check enforcement mechanism and related access state per app policy | Supplements evidence on testable effective status |

If a report were generated at 09:05 looking only at the direct-assignment removal job, concluding "payment approval access revoked" would be overly broad.

An accurate conclusion at 09:08 is:

> Direct assignment verified removed. Project group grant path still exists; revocation request incomplete, remediation action tracked.

At 09:12, the conclusion must still keep scope boundaries: verified across identified grant paths in the application. If active sessions or cached permission mechanisms remain unassessed, do not assert all access ceased immediately.

Good evidence records not just final outcomes. It also reveals exposure windows, reasons, actions, and remediation accountability.

## 10. Preparing an auditable evidence package

An evidence package need not be one giant file. It can be a linked dossier comprising descriptive summaries and protected source artifacts.

Conceptual structure:

```text
Evidence package
├── Scope, timeframe, and evaluated assertions
├── Source inventory and collection outcomes
├── Object lists, identifiers, and correlation rules
├── Policies, decisions, and authority
├── Execution operations and attempts
├── Readback, reconciliation, and verification results
├── Exceptions, missing data, and open remediation
└── Artifact manifest, versions, and integrity check info
```

This is an illustrative organization; fixed filenames or directories are not mandated.

### Manifest contents

A manifest can record artifact ID, source, collection timestamp, format, version, classification, and storage location. If hashes are used, record algorithm and reference digest while protecting the manifest appropriately.

Transformed or redacted artifacts must be identified as derivatives, linked to originals, and state the applied transformation. This helps assessors understand why row counts or contents may differ.

### Testing reconstructability

An authorized assessor should be able to:

1. Pick a specific decision.
2. Locate exact subject, account, permission, and scope.
3. View basis alongside policy version.
4. Identify the authorized decision-maker or mechanism.
5. Follow links to execution actions.
6. Inspect readback results and conclusion boundaries.
7. Find related exceptions or open remediation items.

If explaining the full chain requires relying on an administrator's memory, the dossier is not sufficiently self-describing. Conversely, bundling excessive unrelated data complicates review and increases exposure risk.

### Sampling vs. full populations

Some assessments use sampling for deep inspection. Sample results must state sampling methodology, underlying population, and inference limits.

Do not use a few successful cases to claim all access across the organization is compliant. Nor call a sample "the full dataset" merely because it covers everything a tool currently sees.

## 11. Handling missing, conflicting, or tampered evidence

Not every item can be immediately marked pass or fail. At minimum, distinguish **verified**, **failed**, and **insufficient evidence**.

| Situation | Accountable handling |
|---|---|
| Missing data from one system | Explicitly document missing part, owner, impact, and follow-up collection action |
| Log reports success yet readback mismatches | Retain both sources; investigate latency, target mismatch, or execution error |
| Inconsistent timestamps across sources | Check time zones, clock skew, and ingestion times |
| Ambiguous identity correlation | Do not bind conclusion to one person; escalate linkage investigation |
| Evidence amended | Keep history, reason, and re-evaluate impacted conclusions |
| Unauthorized modification detected | Preserve remaining data, investigate, and reassess trustworthiness per incident workflow |

### Absence of logs does not mean absence of action

An action missing from logs may never have occurred, or it may stem from the source not capturing that event type, log retention expiration, transport failure, or wrong filters.

To use absence of records to support a conclusion, understand the source's capture capability and coverage during the relevant timeframe. Across distributed systems, state limits rather than treating absence as absolute proof.

### Coverage example

Suppose the target population is 100 accounts, defined from an authoritative directory. Complete permission data is collected for 98 accounts, while 2 accounts fail to read due to connector errors.

Do not report "100% of accounts passed" because all 98 observed accounts passed. Reports must state 98 accounts assessed and 2 accounts lacking sufficient evidence, along with their impact on the conclusion.

If the target population list itself is not reliably established, record that limitation too. The number 100 has meaning only when knowing what set it represents and how it was determined.

## 12. Operationalizing evidence as part of IAM

Evidence should be generated and linked within workflows rather than manually assembled only when audits arrive.

### Defining responsibilities

- Control owners define assertions, scope, and pass criteria.
- Data source owners are accountable for semantics, collection capability, and source limits.
- IAM teams link lifecycle, decisions, permissions, and execution.
- Approvers are accountable for decisions within their authority.
- Application owners assist in verifying permissions and target access capabilities.
- Evidence repository operators protect storage, retrieval, and administrative history.
- Assessors inspect evidence and state conclusions within observed scope.

An organization may combine or split these roles, provided accountability and data modification rights remain clear.

### Useful metrics

Track source coverage, collection latency, correlation success rate, evidence chains missing links, actions lacking readback, and aging of unverified items.

Collected log volume or storage size does not directly reflect governance effectiveness. One million records improperly linked to subjects may hold less value than one complete evidence chain for a sensitive permission.

Separate rates by stage: approved, executed, verified, and remaining exceptions. Keep denominators and reporting cutoffs clear to avoid hiding hard-to-resolve items.

### Periodically testing retrievability

Periodically sample-retrieve records, verify links remain intact, artifacts remain readable, and integrity protections remain functional. Successful backups alone do not prove a historical dossier can be fully reconstructed.

When changing connectors, role definitions, or storage platforms, evaluate impacts on historical evidence. Never let new permission names silently overwrite historical meanings in old reports.

## 13. Mistakes to avoid

**Treating screenshots as complete evidence:** images can help but often lack source, timestamp, filters, scope, and structured verifiable data.

**Equating approval with execution:** a valid decision can still encounter grant or revocation failures. Follow the chain to verified state.

**Equating hashes with truth:** hashes verify changes against a trusted reference; they cannot fix flawed or incomplete original data.

**Keeping only current state:** cannot reconstruct permissions, policies, and authority at historical decision points.

**Using display names as unique keys:** easily confuses people, groups, or permissions when renamed or reused.

**Dropping missing-data records to polish reports:** distorts coverage and conclusion confidence. Retain insufficient-evidence statuses.

**Collecting secrets for "complete info":** introduces extra access risk. Store necessary metadata and check results rather than raw secrets.

**Allowing one person to grant permissions and sanitize evidence:** undermines detection of abuse. Control administrative rights and change history.

**Concluding beyond observed scope:** removing one group does not prove all permissions or all sessions lost validity.

Governance evidence turns a claim about access governance into a verifiable conclusion. Its value lies in linking justification, decision, action, and verified state, alongside transparency about what remains unknown.
