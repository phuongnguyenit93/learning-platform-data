# Audit readiness

## 1. Goal: answer audit questions with verifiable evidence

A system that can send password-reset emails does not prove the account recovery flow is controlled. When users lose their password, MFA, passkey, or authentication device, the system can grant a very powerful access path. Assessors need to know to whom that privilege was granted, based on what evidence, within what scope, and with which controls.

Audit readiness is the state in which an organization can provide appropriate evidence for an assessor to verify claims about the design and operation of controls within a defined scope and timeframe.

In the SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY module, the focus is proving the chain:

~~~text
Requirement identified as applicable
    → Policy in effect
    → Control implemented
    → Decision for a recovery transaction
    → Actual change at an authoritative system
    → Reconcilable outcomes and evidence
~~~

A single missing link limits the conclusion. For example, having a policy requiring session revocation does not prove resource APIs rejected old sessions. Having a log saying "recovery approved" does not prove the approver held authority at approval time.

After this lesson, learners can:

- Define audit boundaries for each account recovery path.
- Build a matrix connecting requirements, controls, owners, and evidence.
- Design business evidence without putting authentication secrets into logs.
- Distinguish design evidence from operating evidence across a period.
- Verify completeness, integrity, and provenance of evidence.
- Prepare reproducible transaction sets, test samples, and exception records.
- Answer honestly on questions where evidence is still missing.

The control IDs, schemas, metrics, assessment statuses, and scenarios in this lesson are illustrative designs for a hypothetical product. They are not mandatory forms of any auditing body.

## 2. Determine exactly what needs to be proven

### 2.1. Design, implementation, and operation are three distinct layers

| Assessment layer | Question | Appropriate evidence | Limitations |
|---|---|---|---|
| Design | Does the proposed control address the risk? | Policy, threat model, design, and bypass-path analysis | Does not prove implementation |
| Implementation | Does the mechanism exist in the in-scope system? | Actual configuration, versions, integration checks, and deployment | A point in time does not represent the entire period |
| Operation | Did the control operate as required during the review window? | Period transactions, reconciliation samples, monitoring outputs, and exception handling | Conclusions depend on scope and testing methodology |

A unit test for single-use tokens is useful evidence for part of a mechanism. It does not itself answer whether production tokens are consumed atomically, whether every endpoint uses the same check, or whether configuration changed mid-period.

Conversely, a successful production transaction does not prove anti-replay design is sound. Evidence is needed for both valid behavior and behavior that must be rejected.

### 2.2. Lock down applicability criteria before building checklists

A requirement record should state source, version, relevant clauses, applicability scope, interpretation, and the accountable confirming owner. Sources may include contracts, internal policies, organization-selected standards, or obligations identified by an authoritative unit.

[NIST SP 800-53A Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/a/r5/final) provides methods and procedures for assessing security and privacy controls while allowing tailoring to risk management context. This lesson adopts that planning and evidence-reconciliation mindset without claiming that filling a table achieves certification.

For a system choosing to apply NIST digital identity guidance, the exact assurance level and recovery method must be cross-checked. [NIST SP 800-63B-4, Account Recovery and Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b/events/) distinguishes recovery methods and related notification requirements. Thus, a claim that "sending an OTP satisfies NIST recovery" must be re-examined against the actually applicable clauses.

This lesson does not prescribe a universal evidence retention period, notification deadline, or authentication assurance level for every product. Those values must be determined in the applicability criteria of the specific system.

### 2.3. Write claims specific enough to be falsified

A claim like "our recovery is secure" is hard to verify. A good claim specifies action, scope, conditions, and criteria.

~~~text
During the review period, every MFA replacement operation via the support branch
must have a valid approval bound to the exact tenant,
account, operation type, and evidence version.

The commit operation must check those bindings on the server.
Exception cases must be separately identified.
~~~

An assessor can look for an unapproved mutation, an approval from another tenant, or a write path bypassing checks to falsify the claim. This testability makes a claim far more valuable than a slogan.

## 3. Audit boundaries of account recovery

### 3.1. Inventory by business path and enforcement point

At minimum, identify the paths that exist in the product:

| Business path | Boundary questions |
|---|---|
| Forgot password | Who issues and verifies permission to reset the password? |
| Lost MFA | Who is permitted to remove or replace factors? |
| Lost passkey or device | How is a new authenticator bound after verification? |
| Recovery codes | Where are codes issued, replaced, and consumed? |
| Manual support | Which tools can approve or directly change credentials? |
| Tenant administration | Are admin privileges bounded to the exact tenant and account? |
| Legacy or batch flows | Are there credential-modification paths bypassing the main API? |
| Post-recovery privilege revocation | Which sessions, refresh tokens, and resources enforce the decision? |
| Notification sending | Who picks addresses, sends, retries, and confirms status? |

In lost-passkey cases, evidence usually needs to explain authorization to register a new credential and handling of old credentials per policy. Do not describe recovery as a mechanism to retrieve private keys that the service never held.

Cover only paths that actually exist. If a path does not exist, record the basis rather than leaving readers to guess.

### 3.2. Distinguish owners, operators, and evidence providers

An email service can prove it accepted a send request. It does not prove the application picked the right notification address per policy.

An identity verification provider can return a result. The application still must prove it verified the signature or source of the result, bound it to the right transaction, and applied the right conditions before granting permissions.

For each dependency, record:

- Which party decides to allow recovery.
- Which party executes credential changes.
- Which party holds data and authoritative records.
- Which party has permission to alter configuration or bypass normal mechanisms.
- Which evidence can be obtained and which lies outside observability.

A provider's assessment report supports conclusions only for the service, period, and scope covered by that report. Do not use a provider's certification name in place of application integration evidence.

### 3.3. In-scope timeframe and versions

The scope record must state start time, end time, time zone, environment, account groups or tenants, active versions, and transaction types under review.

If policy changed mid-period, split the assessment by version and effective timestamp. Do not use current configuration as evidence that the entire prior period used the same configuration.

## 4. Building a control and evidence matrix

The matrix should start from risks and claims to test, rather than starting from screenshots already on hand.

| Illustrative ID | Claim to verify | Design evidence | Operating evidence | Owner |
|---|---|---|---|---|
| REC-01 | Verification evidence satisfies the recovery branch policy | Acceptance rules, risk-level bindings | Decisions bound to policy and references to verification outcomes | Identity |
| REC-02 | Recovery permissions are scoped only to permitted actions | Grant model and authorization checks | Reconciliation of tenant, account, and action across grants and mutations | Recovery |
| REC-03 | Single-use permissions do not create extra mutations outside contract | Atomic boundaries and retry rules | Concurrency test results, reconciliation of mutations per grant | Credential |
| REC-04 | Support actions have valid actors and permissions | Permission matrix and approval workflows | Grant history, approvals, actions, and exceptions | Support |
| REC-05 | Old privileges are handled per policy after recovery | Revocation design and resource inventory | Request timestamps, effective timestamps, and checks at relevant resources | Session |
| REC-06 | Notifications are generated on the right events and addresses | Notification rules, retries, error handling | Events, versioned address references, provider statuses | Messaging |
| REC-07 | Evidence is protected and retrieved under proper permissions | Read/write access and retention design | Permission checks, store access, data exports, and restores | Platform |
| REC-08 | Policy changes and exceptions are controlled | Change process and override scope | Approvals, diffs, deployments, exception expirations, and reviews | Security |

Each row requires clear acceptance criteria. For REC-03, "has a `usedAt` column" is not proof of anti-reuse. A criterion may require that two concurrent requests do not create two independent business mutations from a single permission allowing only one mutation.

Not every control needs the same evidence type or sampling method. Authorization policies may require checking both granted and denied privileges; continuous operational controls may require data across the period rather than a single end-of-period snapshot.

## 5. Designing an evidence chain for a transaction

### 5.1. Separate decisions, mutations, and enforcement

An illustrative event sequence:

~~~text
recovery.request.received
    → recovery.evidence.evaluated
    → recovery.authorization.decided
    → recovery.grant.issued
    → credential.change.committed
    → recovery.grant.consumed
    → session.revocation.requested
    → session.revocation.enforced
    → recovery.notification.dispatched
~~~

Actual sequences may differ; not every transaction emits all events. What matters is that each event name has clear meaning and is emitted where authority exists to confirm it.

A controller log saying "password changed" before database commit is not evidence the mutation succeeded. An event from the session service saying "revocation requested" does not mean every resource has already rejected old access tokens.

Display ordering at a collector also does not prove commit ordering. Preserve source timestamps, ingestion timestamps, versions or sequences when the mechanism provides them, and clock-synchronization limits.

### 5.2. Identifiers that must link together

There should be a stable recovery transaction reference, a mutation reference from the authority, and links sufficient to locate the authorization decision.

Audit identifiers must be references without self-authorizing capability. Do not use recovery tokens, session cookies, or bearer grants as correlation IDs.

In multi-tenant systems, tenant is part of the reconciliation key. Account IDs or mutation IDs unique only within one tenant must not be joined as if globally unique.

A request from an unauthenticated caller may not yet link to a real account. Records must reflect actual knowledge level, keep external responses aligned with anti-enumeration design, and restrict read access to internal data that could reveal account existence.

### 5.3. Example minimal business-meaningful event

~~~json
{
  "schemaVersion": 1,
  "eventId": "evt-example-204",
  "eventType": "credential.change.committed",
  "occurredAt": "2026-09-18T08:20:31Z",
  "ingestedAt": "2026-09-18T08:20:33Z",
  "producer": {
    "service": "credential-authority",
    "deploymentRef": "release-example-17"
  },
  "scope": {
    "tenantRef": "tenant-example-a",
    "accountRef": "account-example-91"
  },
  "actor": {
    "type": "service",
    "principalRef": "recovery-completion-service"
  },
  "recovery": {
    "transactionRef": "recovery-example-52",
    "grantAuditRef": "grant-reference-77",
    "authorizationDecisionRef": "decision-example-18",
    "initiatingActorRef": "support-agent-example-8"
  },
  "policyRef": "recovery-policy-example-v7",
  "mutation": {
    "ref": "mutation-example-106",
    "type": "mfa-factor-replaced",
    "authorityVersion": 45
  },
  "evidenceRef": "verification-record-example-12",
  "outcome": "COMMITTED"
}
~~~

This is synthetic data. The schema contains no recovery codes, TOTP seeds, private keys, passwords, access tokens, or document scans.

The principal executing the mutation and the initiating actor may differ. Recording only the service principal can prevent assessors from identifying which staff member approved it. However, these references are valid only when attached from trusted context with source records to reconcile; do not trust client-submitted actor IDs.

Recording `policyRef` is also insufficient if policies can be edited in place without preserving history. References must point to content reconstructible for the period under review.

### 5.4. Select data by purpose

[OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) recommends clearly recording timestamp, source, subject, action, and outcome, while instructing to exclude authentication secrets and protect log data.

Applied to recovery, prioritize evidence type, check results, applied policy, and controlled references. Authorized personnel can access detailed verification records when needed; broad dashboards do not need to hold those full records.

Using pseudonymous identifiers reduces direct data exposure without making data anonymous. If references can link back to a person, appropriate access controls and data lifecycles remain required.

## 6. Making evidence reflect actual commits

### 6.1. Gaps when business writes and audit writes are decoupled

Two common mistakes:

~~~text
Writing audit before:
  audit records success
  → business transaction rolls back
  → audit describes a mutation that never existed

Writing audit after:
  business transaction commits
  → process crashes before sending audit
  → mutation exists while audit stream lacks a matching record
~~~

Do not fix this by renaming every event to "success". Describe meaning at emission time and select an appropriate guarantee mechanism.

### 6.2. Transactional outbox in single-database architectures

In architectures where credential mutation and outbox share the same database transaction, both can be written atomically:

~~~text
BEGIN TRANSACTION
  verify recovery privilege, scope, expiration, and state at authority
  verify grant consumption condition under chosen concurrency mechanism
  perform authorized credential mutation
  record grant consumed state
  write outbox event describing executed mutation
COMMIT

dispatcher:
  fetch committed outbox records
  send to source-authenticated audit sink
  retry with same eventId when needed
~~~

This example assumes the operations requiring atomicity sit inside the same transaction boundary. If the credential authority lives in another service, adding a local outbox alone does not make the entire distributed chain atomic.

The dispatcher may send duplicates when uncertain whether a prior send was received. The audit sink must deduplicate by stable identifier; do not count every delivery as a new mutation.

An outbox helps ensure emitted events reflect commits, yet still requires monitoring backlogs, retries, dead letters, data-modification permissions, and event content accuracy. It does not prove every mutation path has been instrumented.

### 6.3. Events without mutations also need dedicated evidence

Reconciling against the mutation authority covers only committed changes. It does not reveal how many rejections, code-guessing attempts, or canceled decisions occurred.

For those events, use an appropriate inventory source such as a transaction registry, authorization decision store, or clearly bounded counters. Do not use the count of successful mutations as the denominator for logging coverage of all recovery attempts.

Policies for audit pipeline outages must also be clear. Designs may allow low-risk steps to proceed, buffer pending records durably, or temporarily restrict sensitive branches. Do not arbitrarily lock out all users because a collector fails, nor let privileged paths run indefinitely without trace.

## 7. Verifying completeness of the evidence set

### 7.1. Define the population before sampling

The population is the set of eligible items within the test scope. Units must be recorded: requests, recovery transactions, grants, mutations, accounts, approvals, or decisions.

One account can have multiple requests and multiple transactions. One transaction can trigger multiple redeliveries of the same event. Without distinguishing units, metrics get inflated or undercounted.

When checking "every sensitive mutation has an audit event", the population source should originate where mutations actually committed, combined with inventorying write paths that could bypass that source. Pulling events from the audit sink and asking which events have audits becomes circular.

### 7.2. SQL reconciliation example

Suppose the system has two datasets exported with read-only permissions:

- `credential_mutation`: committed mutation records from the authority.
- `audit_event_export`: collected events, including source info and mutation identifiers.

The PostgreSQL example below finds mutations missing a matching event. Table names, fields, and input parameters are illustrative; the query is not executed in this lesson.

~~~sql
SELECT
    m.tenant_id,
    m.account_id,
    m.mutation_id,
    m.mutation_type,
    m.committed_at
FROM credential_mutation AS m
WHERE m.committed_at >= :period_start
  AND m.committed_at <  :period_end
  AND m.mutation_type IN (
      'password-replaced',
      'mfa-factor-replaced',
      'passkey-bound-via-recovery'
  )
  AND NOT EXISTS (
      SELECT 1
      FROM audit_event_export AS a
      WHERE a.event_type = 'credential.change.committed'
        AND a.outcome = 'COMMITTED'
        AND a.tenant_id = m.tenant_id
        AND a.account_id = m.account_id
        AND a.mutation_id = m.mutation_id
        AND a.mutation_type = m.mutation_type
  );
~~~

`NOT EXISTS` prevents duplicate event deliveries from multiplying rows in this reconciliation. It cannot catch content bugs such as wrong `policyRef` or spoofed `actorRef`; those attributes need separate checks.

If mutation IDs are unique only per authority, include authority ID in the join key. Reconciliation keys must follow the real schema—never drop components simply to make sample queries shorter.

### 7.3. Keep snapshots and late-arriving events explicit

Record export time, committed window under review, data sources, query versions, filter criteria, and pagination limits.

For example, a mutation committed near the end of the period might not have reached the collector when the export was generated. Do not filter `audit_event_export` with a narrow ingestion window and conclude end-of-period events were lost. Establish a cutoff and confirmation mechanism showing data reached completeness, or record incomplete portions.

"Waiting a bit longer" does not itself prove the pipeline is complete. One may need to check outboxes, per-partition watermarks, and failed records. The approach depends on architecture; remaining uncertainty must appear in the results.

### 7.4. Do not explain away every discrepancy as a retry

A discrepancy may stem from late events, incompatible schemas, wrong tenant filters, incomplete pagination, pipeline data loss, or an uninstrumented mutation path.

Each root cause needs evidence. Backfilled records must preserve their real source, regeneration timestamp, and link to the finding. Do not falsify ingestion timestamps to make it look as though events were collected immediately when mutations occurred.

Zero discrepancies during reconciliation also holds value only within covered sources and write paths. It does not rule out someone directly editing credentials somewhere outside the inventory.

## 8. Protecting, retaining, and exporting evidence

### 8.1. Integrity accompanies provenance and governance

A manifest with SHA-256 helps recipients verify whether file contents changed since manifest creation. If someone can modify both the file and the manifest, a standalone checksum does not provide the desired protection.

Combine authenticated sources, write-permission controls, export history, appropriate separation of duties, and tamper-detection mechanisms. Signatures or write-restricted stores may help depending on architecture.

Even when a file is validly signed, the signature does not prove the source recorded every event or that every field inside reflects reality. Evidence still needs cross-checking against authorities and clear trust boundaries.

### 8.2. Control read and export permissions

Support staff handling recovery do not necessarily need to download full verification history for every tenant. Assessors also need only the slice corresponding to scope.

Manage permissions separately for querying, viewing sensitive details, bulk exporting, changing retention settings, and deleting data. Keep records of export actions so it is clear who extracted what, when, and for what purpose.

If using redacted versions for review, maintain a controlled linkage back to source records. Redaction must happen prior to sharing, not rely on asking recipients not to look at a column.

### 8.3. Retain by data class and purpose

Decision records, technical events, and verification ID images may have different retention needs. Do not infer that all raw data must be kept as long as audit summaries.

A retention policy should clarify data owner, purpose, applicable duration, modification permissions, archive retrieval, and handling under valid preservation requests.

Preservation mechanisms for investigations need scope and accountable owners; do not retain all data indefinitely by default. Decisions tied to legal obligations must rest on actually applicable requirements.

Readability must also be demonstrated. An object that still exists without decryption keys, without a schema decoder, or with broken permissions may fail to satisfy evidence delivery needs.

### 8.4. Do not collect extra secrets to make records look nicer

Do not store plaintext recovery tokens just so assessors can "re-test". Do not request TOTP seeds or passkey private keys. Do not include live session cookies in sample files.

When testing mechanisms, use synthetic data or authorized test accounts. When checking operations, use decision records, references, and reconcilable outcomes. Neither need requires copying live secrets.

## 9. Sampling reflecting risks and flow variants

### 9.1. Explainable and reproducible sample selection

A plan should document population, eligibility criteria, sampling method, timeframe, executor, and objective of each test group.

Agreed sampling methods can be combined with high-risk judgmental selections, provided each part's selection method is clearly recorded. Do not mix targeted selections and interpret them as statistically representative rates for the whole system.

There is no single sample size fitting every assessment. Sample size and assurance must be agreed based on assessment methodology, risk, control frequency, and scope.

### 9.2. Groups easily missed

| Transaction group | Why attention is needed |
|---|---|
| Successful recovery | Verify granted privileges and post-conditions |
| Denied or expired | Verify blocking behavior and reason codes |
| Replays, retries, concurrent requests | Verify single-use and consistency |
| Support or override branches | High privileges, human factor |
| Different tenants or deployment regions | Configurations and permission boundaries may differ |
| Policy or release transition points | Two versions may serve simultaneously |
| Provider failures or outages | Prone to fallbacks and missing evidence |
| Mid-flow canceled transactions | Verify whether already-issued permissions remain active |
| Accounts with MFA or passkeys | Must prove permission to enroll or replace factors is proper |

If a branch had zero actual transactions in the period, record population as zero with rationale. Design and drills can be tested with synthetic data, without calling them proof of regular production operation.

### 9.3. Avoid picking only easy-to-explain records

A sample consisting only of end-of-period transactions from one tenant, one release, and zero errors hides important variants.

Preserve the original sample list, reasons for any replacements, and unretrievable records. Do not drop a record lacking evidence and swap in a cleaner one unrecorded.

## 10. Preparing a reproducible evidence package

### 10.1. Organize by question and control

An evidence package should let a recipient trace from claims to source data without asking an engineer line by line.

Commonly useful components:

1. Scope, review period, and exclusions.
2. List of applicable requirements with versions.
3. Control matrix, owners, and criteria.
4. Policies, configurations, and relevant change history.
5. Population, sampling rules, and sample lists.
6. Queries or generation methods for each dataset.
7. Per-transaction evidence and reconciliation tables.
8. Discrepancy list, exceptions, and remediation.
9. Manifest covering provenance, integrity, and access permissions.

This is a proposed documentation structure, not a requirement to create extra files for the learning module.

### 10.2. Example manifest in an assessment record

~~~yaml
evidencePackage:
  packageRef: recovery-audit-example-q3
  environment: production
  scope:
    service: account-recovery
    tenantSetRef: approved-scope-example
    periodStart: "2026-07-01T00:00:00Z"
    periodEndExclusive: "2026-10-01T00:00:00Z"
  artifacts:
    - ref: mutation-population-example
      source: credential-authority
      snapshotRef: read-only-export-example-24
      extractionMethodRef: query-example-v3
      generatedAt: "2026-10-03T09:00:00Z"
      integrityManifestRef: protected-manifest-example
    - ref: audit-reconciliation-example
      source: audit-platform
      populationRef: mutation-population-example
      completenessAssessmentRef: pipeline-check-example-11
  limitations:
    - legacy-resource-verification-is-tracked-separately
  access:
    classification: restricted
    ownerRole: recovery-control-owner
~~~

References in the example do not point to real resources. A real manifest needs values sufficient for authorized reviewers to re-verify; never leave placeholders looking like completed evidence.

Do not mark "complete" merely because the expected list of files was zipped. Verify each file fits scope, is retrievable, and supports the relevant conclusion.

### 10.3. Sensitive evidence should be referenced under control

For a suspected-fraud transaction, summaries can state verification outcomes, evidence types, and references. Authorized assessors access detailed records only if test objectives require it.

If data was deleted per policy before the evidence request, state clearly what remains, what cannot be proven, and the basis of the retention decision. Do not fabricate a fake record as if it had been preserved from the beginning.

## 11. Walkthrough: answering an audit request

Suppose an assessor picks synthetic transaction `recovery-example-52` and asks: "Why was this MFA replacement allowed, and how were old privileges handled afterward?"

### 11.1. Follow a reconcilable verification trail

| Step | What to provide | Cross-check |
|---|---|---|
| Identify transaction | Tenant, account reference, recovery type, and timestamp | Does it belong to the population and period? |
| Identify rules | Policy version in effect | Did it differ from current version? |
| Subject verification | Accepted evidence outcomes and references | Sufficiently independent from suspected compromised path? |
| Approval authority | Actor, permissions at decision time, and scope | Any policy-violating self-approval or wrong tenant? |
| Scoped grant | Grant audit reference, action, expiration | Any scope change or reuse? |
| Mutation confirmation | Committed record from authority | Matching account, action, and decision? |
| Post-conditions | Old factor state, sessions, and refresh tokens per policy | Evidence of enforcement where required? |
| Notification | Address rules, dispatch event, observable status | Any confusion with an untrusted new address? |

There is no need to cram the entire chain into a single screenshot. A table with references to sources, retrieval instructions, and clear access permissions is usually far easier to inspect.

### 11.2. One gap cannot be turned into PASS

Suppose valid MFA replacement evidence exists, session revocation was issued, and the primary resource API rejected old sessions. However, a legacy client refresh path has not been checked.

Conclusions should separate:

~~~text
Evidence present:
  MFA replacement met evaluated criteria.
  Primary resource API rejected sessions within verification scope.

Insufficient evidence:
  Legacy client refresh path fully enforced revocation decisions.

Action required:
  Establish inventory of relevant clients and resources.
  Perform authorized verification.
  Record results, owner, and compensating measures if needed.
~~~

Do not conclude all sessions lost privileges merely because a session table shows revoked status.

### 11.3. Do not over-extrapolate notification claims

A provider status of "accepted" shows the provider received the request under the relevant protocol. A status of "delivered", if provided, carries its own meaning per provider channel and mechanism; it does not prove the rightful account owner read it.

Evidence must match the claim under assessment. If the claim is generating and sending notices per policy, do not turn it into "account owner is aware". If the workflow requires independent user confirmation, a separate mechanism and evidence are needed.

## 12. Managing findings, exceptions, and remediation

### 12.1. Distinguish control failure from insufficient evidence

Internal assessment outcomes such as these may be used:

| Illustrative outcome | Meaning |
|---|---|
| SUPPORTED | Evidence supports criteria within tested scope |
| CONTROL_FAILURE | Evidence shows behavior failing to meet criteria |
| INSUFFICIENT_EVIDENCE | Not enough evidence to conclude |
| NOT_APPLICABLE | Not applicable, with rationale and basis |

These names are used only in illustrative assessment records. They do not replace technical statuses of the lesson.

A mutation missing an event in an export does not immediately prove recovery allowed account takeover. Yet it is an evidence discrepancy requiring investigation. If a tenant A grant is observed replacing tenant B's factor, that is an observed control violation.

### 12.2. A finding must describe consequences and scope

~~~text
Finding:
  Legacy support branch did not store policy version in approval decisions.

Assessment impact:
  Cannot directly reconstruct applicable rules for samples from that branch.

Known scope:
  Transactions routed through legacy endpoint within defined version window.

Unknowns:
  Whether deployment config sources suffice to reconstruct the full period.

Plan:
  Add immutable policy linkage for new decisions.
  Evaluate reconstructing historical data from independent sources.
  Explicitly mark unrecoverable history as insufficient evidence.

Owner and acceptance:
  Accountable owner, deadline, and evidenceRef upon completion.
~~~

Do not invent a `policyRef` for historical data and pretend it was properly recorded from the start. If reconstruction is possible, specify method, sources, and confidence level.

### 12.3. Exceptions need boundaries and expirations

A valid exception in organizational workflows needs an authorizing role, rationale, scope, effective time, end or review time, and compensating controls if any.

An exception does not convert an unmet control into a met control. Assessors still need to know what was bypassed and why the risk was accepted within that scope.

Special override privileges must be logged separately. A shared admin account provides insufficient info to attribute actions to individuals without an appropriate individual identification mechanism.

### 12.4. Closure based on new evidence

"Code fixed" is insufficient to close an operational finding. Depending on the issue, confirm the fix deployed to the right call path, configuration took effect, new records carry required fields, and reconciliation yields expected results.

Preserve historical boundaries at the same time. A fix deployed today does not retroactively make last month's evidence complete.

## 13. Embedding readiness into routine operations

### 13.1. Sensitive changes must preserve explainability

When adding recovery channels, verification providers, passkey methods, or support branches, update the inventory and corresponding matrix.

An event schema change can also break reconciliation even while the recovery API keeps running. Evidence owners must know which consumers use changed fields, how to read legacy data, and how to detect missing fields.

There is no need to store every byte of the system. Retain facts sufficient to explain decisions and test claims for the required duration.

### 13.2. Metrics measuring provability

| Metric | What must accompany it for proper interpretation |
|---|---|
| Mutations with matching events | Population source, reconciliation key, cutoff, and write-path coverage |
| Transactions with retrievable policy version | Applicable transaction types and schema version |
| Active exceptions | Scope, owner, expiration, and compensating controls |
| Unretrievable evidence | Root cause, data age, and impact on assessment period |
| Time to prepare one sample | Sample type and manual steps required |
| Overdue findings | Risk level and acceptance criteria |
| Unreconciled pipeline windows | Sources, partitions, and potentially late data |

Hypothetical example: the authority recorded 120 mutations in the population; audit export has matching events for 118 mutations. The two missing mutations must be investigated; 118/120 describes only the reconciliation result of this set at the recorded cutoff.

Do not call that ratio "system-wide compliance". It does not measure rejections, approval authority, verification quality, or mutation paths outside the population.

### 13.3. Keep responsibilities clear

Control owners are accountable for explaining design and operations. Data owners are accountable for source quality and retrieval permissions. Assessors determine whether evidence suffices for assessment objectives under the applicable methodology.

A small team may wear multiple hats, yet never let an essential duty fall into "the other team probably handled it". Specifically agree on who investigates discrepancies between credential authority, recovery service, and audit platform.

## 14. Applied exercises

### Exercise 1: End-of-period configuration snapshot

A team provides only a final-day configuration snapshot to prove grant lifetimes were bounded throughout the entire period.

Identify what conclusion is supported and what evidence is still missing.

Hint: a snapshot can support state at capture time if the source is trustworthy. Configuration history, rollouts, and effective timestamps are needed to assess the full period; check whether any tenant, instance, or legacy branch used different rules.

### Exercise 2: Sample containing only successful transactions

A report concludes anti-replay controls are effective because 30 users recovered successfully.

Design additional checks.

Hint: valid transactions prove completion capability, not replay protection. Inspect single-use mechanisms, concurrency checks at the right layer, and invariant violations if any. Test evidence and operational evidence must be labeled with their exact types.

### Exercise 3: Is having a checksum enough?

An engineer places export files and checksum files in the same folder editable by every application admin.

Analyze the limitations.

Hint: anyone able to edit both can regenerate checksums. Examine data sources, write permissions, export logs, and manifest protection; checksums also do not prove the export captured the full population.

### Exercise 4: Two tenants sharing the same mutation ID

The audit sink joins with the authority using only `mutation_id`. Each tenant has its own sequence.

Describe the false conclusion that can occur.

Hint: tenant A's event can mask a missing event for a mutation in tenant B. Keys must include uniquely identifying components per real schema, such as authority, tenant, account, and mutation where required.

### Exercise 5: Provider accepted notification

A team claims "the account owner has been confirmed safe" because the provider returned `accepted` for the alert email.

Correct the claim.

Hint: affirm only facts actually supported by the response. Cross-check selected address, policy, delivery outcomes, and privilege-recovery controls; `accepted` does not prove the recipient read it or that an adversary lost access.

### Exercise 6: Backfilling historical data

After discovering old events lacked policy versions, a team wants to backfill all of them with the current policy version.

Propose a verifiable handling approach.

Hint: reconstruct from deployment and configuration history if trustworthy sources exist, recording method and confidence level. Do not assume current versions apply retroactively; records that cannot be determined must remain recorded as evidence gaps.

## 15. Target outcome

An audit-ready recovery flow enables authorized reviewers to trace a decision to policies, verification evidence, granted permissions, actual mutations, and required post-conditions.

Trustworthy records also explicitly identify what remains unproven. When maintained in operations, audit readiness becomes the ongoing ability to explain and verify re-granting access, rather than a scramble to gather files right before an assessment date.

## References

- [NIST SP 800-53A Rev. 5 — Assessing Security and Privacy Controls in Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/a/r5/final): control assessment methods and procedures.
- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): reference on account recovery and notifications, to be cross-checked per applicable scope.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): application log design, data to exclude, and log protection.
