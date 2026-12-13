# Segregation control evidence

This lesson belongs to the **Compliance** chapter of the business logic security module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`). Its content focuses on designing, collecting, and verifying evidence for segregation-of-duties mechanisms in sensitive creation, approval, and execution workflows.

An authorization matrix stating that “creator” and “approver” roles exist does not prove the system prevents self-approval. A log line saying `approved=true` also does not tell who approved, what permissions they held at the time, which version of data they approved, or whether actual execution used that exact decision.

**Segregation control evidence** is a traceable collection of information used to evaluate how segregation rules were defined, enforced, and operated within a specific scope and time period.

After this lesson, you should be able to:

- Translate segregation-of-duties requirements into testable invariants.
- Distinguish design, implementation, testing, and operational evidence.
- Link creators, approvers, delegated/impersonated identities, and execution services.
- Bind approvals to the exact object, tenant, critical fields, and policy version.
- Keep evidence consistent with transaction boundaries and the idempotency lifecycle.
- Detect missing evidence, bypass paths, and uncontrolled exceptions.
- Export an evidence package with clear provenance, scope, and limitations.

## 1. What must segregation of duties prove?

**Segregation of duties**, commonly abbreviated **SoD**, splits conflicting responsibilities so that a single subject cannot execute an entire sensitive chain outside approved policy.

Example in a refund system:

~~~text
Maker creates a request with a specific amount and recipient.
Independent Checker reviews and approves that request.
Executor executes only approved data that remains valid.
Evidence custodians do not have unchecked power to conceal their own actions.
~~~

NIST SP 800-53 Rev. 5, AC-5 requires identifying and documenting duties requiring separation and defining access authorizations supporting that separation. This lesson uses AC-5 as a design reference; actual control scope must be defined by the organization. [NIST SP 800-53 Rev. 5, AC-5](https://nvlpubs.nist.gov/nistpubs/specialpublications/NIST.SP.800-53r5.pdf#page=63).

Two common implementation forms:

| Segregation form | Rule example | Primary evidence focus |
|---|---|---|
| Static | One identity may not simultaneously hold two conflicting permissions within scope | Permission grant history, role groups, scope, and conflict reviews |
| Dynamic | One person may hold both permissions, but may not approve a request they created | Per-object decisions, creator/approver identities, and transaction history |

Both forms can coexist. If policy requires static segregation, runtime self-approval checks do not by themselves satisfy that requirement. If policy requires dynamic segregation, a snapshot of role lists does not prove individual transactions were handled properly.

Segregation reduces certain abuse risks; it does not by itself prove two people are not colluding or that an account has not been compromised. Evidence conclusions must be bounded strictly to what was verified.

## 2. Write the control contract before collecting logs

A control must be able to answer:

~~~text
Which actions require segregation?
Which subjects or responsibilities are considered conflicting?
Is scope per tenant, department, object, or system-wide?
Is segregation enforced per account, per human individual, or per responsibility unit?
At which decision points are permissions and policies evaluated?
Which critical fields invalidate an existing approval when modified?
Which exceptions are permitted, who approves them, and how are they recorded?
~~~

### 2.1. Example contract for a refund flow

Suppose the organization defines an illustrative internal control `SOD-REFUND-01`:

~~~text
1. Every refund request within the selected scope must pass through a checker.
2. Maker and checker must be two distinct humans according to a trusted identity source.
3. The checker holds approval authority on the exact tenant and object at decision time.
4. Approval binds to the request ID, version, and reviewed critical data.
5. The executor uses only a valid approval matching the exact executed payload.
6. A refund operation must not produce duplicate effects on retry.
7. Decisions and durable outcomes must be traceable to evidence.
~~~

This is a lesson contract, not a mandatory threshold or rule for every organization. If a real system has tiered limits, multi-stage approvals, or organizational-unit separation, those conditions must be incorporated into the corresponding policy and evidence.

### 2.2. Turning the contract into invariants

For a committed approval:

~~~text
approval.tenant = request.tenant
approval.requestId = request.id
approval.reviewedVersion = version submitted for review
approval.makerPersonId != approval.checkerPersonId
checker holds object-level authorization at the point of approval
~~~

On a new execution attempt, verify that critical fields still match the approval, policy validity conditions still hold, and the state still permits execution. Do not check only a boolean `approved` flag on the request.

When approval rules are evaluated must be explicit. For example, a system may require the checker to hold authorization at approval time and the approval to remain unrevoked at execution time. Do not assume a checker must retain the exact same role forever after a transaction has already completed.

## 3. Four layers of evidence that must connect

| Layer | Evidence examples | What can be assessed | Limitations |
|---|---|---|---|
| Design | Policies, conflicting-duties matrix, scope, owners | What the control is intended to protect | Does not prove enforcement exists |
| Implementation | Server-side guards, state machines, schemas, authz config, deployment version | Whether the mechanism exists and how it is configured | Does not prove the entire period operated properly |
| Testing | Self-approval, post-approval price change, replay, race, and bypass path cases | How the mechanism reacts to specific fixtures | Does not cover every production transaction |
| Operations | Decisions, approvals, commit outcomes, permission history, reconciliation, exceptions | Activities within the inspected scope | Depends on source completeness and trustworthiness |

A good package can connect:

~~~text
Control ID + policy version
  → implementation/deployment version
  → test cases and results
  → transaction population in the period
  → per-transaction decisions and effects
  → review, findings, exceptions, and remediation
~~~

Never extrapolate “logs exist” into “the control is effective”. Nor treat a passing test case as proof that every transaction in the month complied. Explicitly state whether evidence supports a design conclusion or an operational conclusion, and over what scope.

## 4. Matrix of risks, mechanisms, and evidence

| Logic risk | Mechanism to inspect | Evidence to link |
|---|---|---|
| Maker self-approves | SoD gate based on trusted identities | Server-side maker, checker, outcome, and reason |
| One person uses two accounts | Account-to-person binding per policy | Source and version of identity binding, validity history |
| Cross-tenant approval | Object-level authorization | Resolved tenant, resource, permission scope, and decision |
| Amount or recipient edited after approval | Bind approval to version and critical fields | Approved snapshot, modifications, invalidation or re-approval decision |
| Skipping approval step | State machine and final guard | State transition chain, referenced approval at execution |
| Retries cause duplicate effects | Idempotency and business constraints | Command fingerprint, operation ID, outcome, and effect links |
| Role swapped before/after transaction to hide conflict | Persist decisions and time-based permission history | Policy, grant snapshot/reference, grant/revoke events |
| Admin edits data directly | Restrict admin paths and reconcile independently | Privilege-change history, execution path, missing-decision detection |
| Audit modified or deleted | Protect storage and segregate admin duties | Access controls, integrity checks, export and review history |
| Exceptions used as routine bypass | Scoped, time-bounded exception workflow | Authorizer, rationale, related transactions, and post-review results |

A browser-side log line is insufficient to prove the server blocked an action. An HTTP 200 also does not by itself prove an approval committed or the provider executed the effect.

## 5. Identity: two usernames do not necessarily mean two people

### 5.1. Distinguishing principal types

| Concept | Example | Role in evidence |
|---|---|---|
| Authenticated principal | Login account or service credential | Who the system authenticated |
| Accountable human | Resolved internal Person ID | Comparing independence when policy requires two humans |
| Represented subject | User on whose behalf support/admin is acting | Identifying delegation or impersonation |
| Execution service | Worker sending refund commands | Who performed the technical step and under which approval |

Person ID in this lesson is a managed internal identifier, not necessarily a government ID number. The mapping source must be authoritative, access-controlled, and retain sufficient history to explain past decisions.

Never accept `checkerPersonId` from a request payload and treat it as independent evidence. A client declaring another name does not change the authenticated identity.

### 5.2. Delegation and impersonation

If a support agent acts on behalf of a user, evidence must retain both the acting principal and the represented subject along with the delegation basis. Logging only `effectiveUser=checker-B` can hide that maker-A was controlling the impersonation session.

Policy must specify which subjects are checked for conflict. For example, it may forbid a maker from self-approving through any impersonation session they control. Do not merely swap a display field to bypass a two-ID equality check.

### 5.3. Service accounts do not create a second human approver

An automated worker executing after approval is a technical executor. It does not become an independent checker merely by having its own service account.

If rule-based automated approval exists, a separate policy must define permitted cases and evidence for automated decisions. Do not include bot accounts in reports as if a second human reviewed the request.

Shared identities or mappings lacking history must be recorded as limitations or evidence gaps. Never infer independence from role names, email addresses, or two different IP addresses.

## 6. Approvals must bind to exact content and the state machine

Suppose the maker submits request version 3 for 500,000 VND to tokenized beneficiary `beneficiary-X`. The checker approves that exact content.

~~~text
REQUESTED(v3)
  → REVIEW_PENDING(v3)
  → APPROVED(v3, approval-A)
  → EXECUTION_PENDING(v3, approval-A)
  → EXECUTED(v3, approval-A, operation-K)
~~~

If the maker changes the amount to 5,000,000 VND or changes the beneficiary, `approval-A` must not automatically apply to the new data. The system must transition to requiring re-approval or reject the modification per contract.

### 6.1. Versions and digests serve different roles

- Version identifies a data state and controls concurrent updates.
- A digest of critical fields can help verify that approved content matches executed content.
- A reference to a protected snapshot enables an inspector to read back the exact approved content.

Digests require explicit canonicalization rules, schemas, and field sets. Hashing arbitrary JSON is insufficient if field ordering, numeric formatting, or omitted fields alter comparison semantics. Hashes also do not replace access control, retaining necessary originals, or verifying data sources.

OWASP Transaction Authorization recommends controlling workflow sequence, protecting transaction data against tampering, and performing pre-execution verification. Binding approval to content in this example is a design approach supporting those goals. [OWASP: Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

### 6.2. Evidence required at each boundary

~~~text
At submission:
  maker, object, tenant, version, and snapshot of critical fields.

At approval:
  checker, permissions at decision time, policy, reviewed data,
  SoD check result, and committed approval.

At execution:
  approval used, execution payload, operation/idempotency,
  final guard, commit state, and effect outcome.
~~~

Do not just stamp an approval timestamp onto an object and treat that as proof of ordering. Valid state transitions, linked decisions, and consistent persistence are required.

## 7. Designing explainable evidence records

A record must hold enough data for an authorized reviewer to answer: who, did what, on which object, under which policy, with what result, and where the evidence came from.

NIST SP 800-53 Rev. 5 includes AU-3 on audit record content and AU-9 on protecting audit information from unauthorized access, modification, and deletion. These are two complementary references for the evidence design below. [NIST SP 800-53 Rev. 5, AU-3 and AU-9](https://nvlpubs.nist.gov/nistpubs/specialpublications/NIST.SP.800-53r5.pdf#page=94).

### 7.1. Field groups

| Group | Illustrative fields | Purpose |
|---|---|---|
| Identifiers | `eventId`, `decisionId`, `operationId`, `attemptId` | Distinguish events, decisions, operations, and attempts |
| Target | `tenantId`, `resourceType`, `resourceId`, `reviewedVersion` | Prevent linking to the wrong object or version |
| Identity | Principal, person reference, maker reference, delegation reference | Establish accountability and conflicts |
| Authority basis | Policy version, grant/authorization reference, identity binding reference | Explain effective permissions at decision time |
| Outcome | Rule ID, allow/deny, reason code, commit outcome | Separate evaluation from actual state change |
| Content | Snapshot reference, digest, digest schema | Bind approval to critical data |
| Time/order | Decision, commit, collection timestamps, aggregate sequence | Reconstruct sequence within known limits |
| Source | Service, deployment version, export source | Assess provenance and coverage |
| Exception | Exception ID, scope, authorizer, expiration | Explain branches diverging from standard policy |

Not every event has every field. An attempt rejected as unauthenticated has no verified person ID; represent it as “undetermined” rather than copying a client-supplied name to fill the field.

### 7.2. Example of a committed approval event

The following values are an illustrative fixture:

~~~json
{
  "schemaVersion": 1,
  "eventId": "evt-approval-81",
  "eventType": "REFUND_APPROVAL_COMMITTED",
  "controlId": "SOD-REFUND-01",
  "policyVersion": "policy-7",
  "decisionId": "decision-81",
  "tenantId": "tenant-T",
  "requestId": "refund-R",
  "reviewedVersion": 3,
  "makerPersonRef": "person-M",
  "checkerPrincipalRef": "account-C",
  "checkerPersonRef": "person-C",
  "identityBindingRef": "identity-binding-26",
  "authorizationRef": "authorization-81",
  "reviewSnapshotRef": "snapshot-R-v3",
  "controlOutcome": "ALLOW",
  "commitOutcome": "COMMITTED",
  "approvalId": "approval-A",
  "aggregateSequence": 8,
  "sourceService": "refund-service",
  "deploymentRef": "deployment-example-12"
}
~~~

References are useful only if referenced data still exists, has appropriate access controls, and remains interpretable. An ID pointing to a record overwritten with current values fails to preserve historical grounds.

Timestamps are added per the system's contract. Never use a single aggregate's sequence number to conclude global ordering across different aggregates.

### 7.3. Distinguishing outcome types

~~~text
APPROVAL_ATTEMPTED: an attempt occurred; does not prove permission.
SOD_DECISION_DENIED: guard denied; requires recordable reason and basis.
SOD_EVALUATED_ALLOW: evaluation allowed; transaction may still fail.
REFUND_APPROVAL_COMMITTED: approval was durably persisted.
REFUND_EXECUTION_COMMITTED: internal execution decision committed.
PROVIDER_REFUND_CONFIRMED: verified external outcome evidence exists.
~~~

Do not reuse a single `SUCCESS` event across all stages. Committing an intent to send is not equivalent to the provider confirming the refund succeeded.

## 8. Evidence must be consistent with transactions

### 8.1. Persist approval and decision evidence in the same boundary

An approval flow can be described as:

~~~text
Resolve identity, tenant, and permissions from trusted sources.
Begin an appropriate transaction.
Read the request and version to approve under the chosen concurrency mechanism.
Check state, object authorization, SoD, and critical content.

If permitted:
    Create approval bound to reviewedVersion/snapshot.
    Write decision and required commit evidence.
    Write outbox event for shipping evidence to another store.
    Commit atomically.

If not permitted:
    Do not transition request to APPROVED.
    Record the denial via an appropriate durable path.
~~~

This is responsibility pseudocode. Implement isolation, version checks, and unique constraints so two racing checkers or a concurrent request edit cannot create an invalid approval.

A transactional outbox persists the intent to emit evidence alongside business data when both sit inside a properly designed transaction. It does not by itself prove an external audit store received it, eliminate duplicate deliveries, or protect against actors privileged to modify the source database.

### 8.2. Denial audits must not disappear on rollback

If a denial record is inserted inside a transaction that then throws an exception and rolls back, evidence of the blocked self-approval can vanish completely.

A suitable write path is needed—such as a separate transaction after the denial decision is determined, or an independent durable audit mechanism. The design must avoid falsely recording “blocked successfully” when actual business state was not verified.

If denial auditing fails, the denial decision must still never turn into an allow. Simultaneously emit a missing-evidence signal and handle it per the operational contract. For allowed actions, if policy forbids committing without evidence, an evidence write failure within that boundary must abort the commit; never silently drop audit to proceed.

### 8.3. Retries and duplicate event delivery

Distinguish:

- `operationId`: business operation identified across retries.
- `attemptId`: each individual invocation or retry attempt.
- `decisionId`: a control decision created at a defined point.
- `eventId`: an event emitted and potentially delivered multiple times.

Evidence consumers must deduplicate according to the event contract. Multiple deliveries of the same event do not mean multiple approvals occurred. Conversely, collapsing all attempts into one row can lose blocked history or attempts using different payloads.

Do not put raw idempotency keys everywhere if they contain sensitive data; use an appropriate internal reference instead. Evidence must preserve necessary linkage while maintaining access boundaries.

## 9. Java example: separating SoD evaluation from commit

The Java 17 example models only the rule “two distinct humans and checker authorized on the object”. The application service must supply facts resolved from trusted sources; this is not a DTO accepted directly from clients.

~~~java
import java.util.Objects;

final class SegregationGate {
    enum Outcome {
        ALLOW,
        DENY,
        INDETERMINATE
    }

    record Facts(
            String makerPersonId,
            String checkerPersonId,
            boolean checkerAuthorizedForObject,
            boolean identityBindingVerified,
            String policyVersion) {
        Facts {
            Objects.requireNonNull(policyVersion);
            if (policyVersion.isBlank()) {
                throw new IllegalArgumentException("policyVersion is blank");
            }
        }
    }

    record Decision(
            Outcome outcome,
            String reasonCode,
            String policyVersion) {}

    Decision evaluate(Facts facts) {
        Objects.requireNonNull(facts);

        if (!facts.identityBindingVerified()
                || facts.makerPersonId() == null
                || facts.makerPersonId().isBlank()
                || facts.checkerPersonId() == null
                || facts.checkerPersonId().isBlank()) {
            return new Decision(
                    Outcome.INDETERMINATE,
                    "IDENTITY_EVIDENCE_INSUFFICIENT",
                    facts.policyVersion());
        }

        if (!facts.checkerAuthorizedForObject()) {
            return new Decision(
                    Outcome.DENY,
                    "CHECKER_NOT_AUTHORIZED",
                    facts.policyVersion());
        }

        if (facts.makerPersonId().equals(facts.checkerPersonId())) {
            return new Decision(
                    Outcome.DENY,
                    "MAKER_CHECKER_CONFLICT",
                    facts.policyVersion());
        }

        return new Decision(
                Outcome.ALLOW,
                "DISTINCT_AUTHORIZED_CHECKER",
                facts.policyVersion());
    }
}
~~~

`identityBindingVerified` is the output of a trusted adapter in the example. A client-supplied boolean or an adapter that always returns true holds no evidentiary value. Retain references to the binding source and corresponding authorization decision.

`INDETERMINATE` differs from a confirmed violation. Under the lesson contract, that state must not create a new approval and must be recorded as lacking grounds. Do not accuse a user of fraud merely because an identity service temporarily failed to return data.

`ALLOW` from the gate is not yet a committed approval. The service must bind the result to the request/version, verify remaining guards, and persist evidence within the appropriate transaction. The example does not yet check delegation, multi-tier approvals, or unit-level independence; those rules require their own facts and policies.

## 10. Query to detect missing evidence links

A useful report starts from the business population under inspection and then looks for corresponding evidence. Starting only from the audit table can cause transactions missing audit records to vanish from the report.

Suppose there are three illustrative tables:

- `refund_execution`: each committed execution, containing tenant, request/version, execution payload digest, approval ID, and commit timestamp.
- `refund_approval`: approval with approved data, maker/checker person IDs, and referenced SoD decision.
- `control_decision`: control decision containing tenant, control ID, policy version, and outcome.

Composite identifiers must include tenant or have an equivalent global uniqueness constraint. Named parameters in the SQL below must be bound by the data-access layer; this is an illustrative query, not a runnable script across all DBMSs.

In the example, `request_version` is the version of business content that was approved and carried into execution. Workflow state-transition sequence numbers are managed separately; never compare two version types with different semantics just because both are integers.

~~~sql
SELECT
    e.tenant_id,
    e.execution_id,
    e.request_id,
    e.approval_id,
    a.sod_decision_id
FROM refund_execution e
LEFT JOIN refund_approval a
    ON a.tenant_id = e.tenant_id
   AND a.approval_id = e.approval_id
LEFT JOIN control_decision d
    ON d.tenant_id = a.tenant_id
   AND d.decision_id = a.sod_decision_id
WHERE e.tenant_id = :tenantId
  AND e.committed_at >= :periodStart
  AND e.committed_at < :periodEnd
  AND (
      a.approval_id IS NULL
      OR a.request_id IS NULL
      OR a.request_id <> e.request_id
      OR a.reviewed_version IS NULL
      OR e.request_version IS NULL
      OR a.reviewed_version <> e.request_version
      OR a.reviewed_digest IS NULL
      OR e.execution_digest IS NULL
      OR a.reviewed_digest <> e.execution_digest
      OR a.maker_person_id IS NULL
      OR a.checker_person_id IS NULL
      OR a.maker_person_id = a.checker_person_id
      OR d.decision_id IS NULL
      OR d.control_id IS NULL
      OR d.control_id <> 'SOD-REFUND-01'
      OR d.policy_version IS NULL
      OR d.outcome IS NULL
      OR d.outcome <> 'ALLOW'
  );
~~~

Assume the schema enforces non-null `e.request_id` and join keys do not produce uncontrolled many-to-many rows. If legacy data does not satisfy this, perform separate data-quality checks. Empty strings, unreadable snapshots, or unverifiable references also require additional checks; `IS NOT NULL` does not prove data is valid.

Results are **candidates for investigation**: they may indicate a violation, data gap, join bug, or incomplete evidence pipeline. The query does not prove checker permissions at approval time, approval revocation status, delegation, valid exceptions, or provider-side effects. Reconcile those grounds before concluding.

Zero returned rows only indicates the query conditions found no issues on the selected population. It does not by itself prove all execution paths and all SoD rules are covered.

## 11. Completeness and ability to reconstruct history

### 11.1. Define population independently of the logs under review

Clearly state:

~~~text
Subject: execution transactions governed by control SOD-REFUND-01.
Scope: listed tenants, environments, and processing paths.
Period: [periodStart, periodEnd) by defined commit timestamp.
Population source: authoritative business data or ledger/reconciliation source.
Evidence source: decisions, approvals, outbox, audit store, and permission history.
Data cutoff: snapshot/watermark and late-arriving event handling.
~~~

A source in the same database can still be a useful starting point, though it is not independent of all data modification/deletion paths. If the threat model includes source admins, also reconcile against privileged-action logs or an appropriate independent source.

### 11.2. Separate report outcome categories

| Category | Meaning |
|---|---|
| Sufficient basis, no violation detected in checked rules | Links and evaluated conditions match |
| Confirmed violation | Sufficient evidence to conclude a policy breach within scope |
| Approved exception | Valid exception basis matching scope and validity window |
| Missing or untrusted evidence | Insufficient basis to reach a conclusion |
| Out of scope | Explicit exclusion rationale and recorded counts |

Do not convert “missing evidence” into a pass to make reports hit 100%. Categories must be defined with anti-double-counting rules; total population must reconcile back to the chosen source.

### 11.3. Never substitute current state for history

If a checker had permissions revoked after a transaction, querying current roles may falsely flag an earlier decision. Conversely, granting a role after a transaction does not retroactively make an old decision valid.

You need the policy version, effective permissions/bindings at decision time, and relevant changes. Similarly, a request currently at version 8 does not replace the version 3 snapshot that was approved.

Timestamps from multiple sources do not automatically establish global total ordering. Distinguish event, commit, and ingestion times; combine per-object sequences, causal references, and clock-source quality. Never use browser time as the sole basis for approval timing.

## 12. Protecting evidence trustworthiness

Evidence requires evaluating provenance, mutability, completeness, access controls, and readability over time. Each mechanism protects only part of the problem.

| Measure | What it supports | Limitations to disclose |
|---|---|---|
| Controlled append privileges | Limits application edits/deletes through normal paths | Superusers or other admin paths may still affect records |
| Audit store with segregated admin access | Reduces ability for one person to act and conceal | Must verify actual permissions, credentials, and fallback access |
| Write-once retention within configured scope | Protects records after receipt and storage | Does not prove source sent complete data or initial content was accurate |
| Hashes and manifests | Detects byte changes relative to a trusted reference digest | Someone with access to both files and manifest can recompute hashes |
| Digital signatures and proper key management | Supports verifying signing source and integrity | Does not prove signer enforced SoD properly; key compromise weakens assurance |
| Cross-source reconciliation | Detects missing links or discrepancies | Reconciliation sources also have limits and latency |
| Backups and restore-read tests | Reduces risk of data loss or unreadability | Copies also require scope, security, and lifecycle policies |

Do not call a table “immutable” merely because the application lacks an edit button. State who can still modify/delete records, how those actions are controlled, and what independent evidence detects them.

### 12.1. Segregate audit management permissions as well

If someone who can grant themselves checker permissions can also delete permission-grant logs and rewrite approval history, segregation evidence is weakened.

Examine permissions across the entire chain:

~~~text
Account management and identity binding.
Granting/revoking business permissions.
Editing policy or deploying enforcement code.
Altering business data via privileged tools.
Configuring collection, retention, export, and signing keys.
Reading, editing, deleting, or restoring evidence.
~~~

Concrete duty separation depends on the organizational model. Document remaining concentrated privileges and associated monitoring/reconciliation controls rather than merely naming two separate teams.

### 12.2. Log injection, sensitive data, and access levels

The OWASP Logging Cheat Sheet recommends identifying data sources, handling data from other trust zones, protecting logs, and testing behavior when logging fails. SoD evidence also requires these checks so records cannot be forged via input or leak data beyond intended purposes. [OWASP: Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Use typed schemas, length limits, and proper encoding. A client-supplied `reason` field must not inject fake records via newline characters. Do not write passwords, access tokens, OTPs, or full beneficiary account details into events merely for inspection convenience.

Reviewers may view only evidence within their assigned scope. Reads, exports, or permission changes on the evidence store must also be governed and traceable. A CSV exported to a personal machine does not automatically inherit the permissions and lifecycle of the source store.

### 12.3. Retention and readability over time

Retention periods and legal hold handling must follow policies, applicable obligations, and scopes defined by the organization. This lesson does not prescribe a default number of retention years for every system.

Preserving files does not guarantee decisions remain readable: old schemas, old policies, identity mappings, and dependent references may have been lost. Retention plans must consider schema documentation, export formats, verification-key history, and necessary snapshots.

Do not retain identifying data indefinitely just by calling it audit data. Minimize unnecessary data, use appropriate references or pseudonymous IDs, and control re-identification capabilities per authorized purposes.

## 13. Exporting re-verifiable evidence packages

An evidence package must help reviewers understand scope, reconstruct reconciliation, and identify missing portions—not just dump screenshots into a folder.

### 13.1. Contents of an illustrative package

| Component | Required contents |
|---|---|
| Control description | Control ID, objective, rule, scope, owner, and policy version |
| Implementation description | Enforcement points, deployed versions, privileged paths, and limits |
| Population | Source, period, filters, counts, inclusion/exclusion rules |
| Decisions and effects | Approvals, executions, evidence references, and reconciliation links |
| Historical basis | Permissions, identity bindings, approved snapshots, effective policies |
| Testing | Fixtures, expected/actual, version, and tested layers |
| Exceptions and gaps | Classification, evidence, owner, and remediation status |
| Review outcome | Who inspected, what was inspected, findings, and tracking |
| Export manifest | Cutoff timestamp, export source, query version, checksums, and access permissions |

If sampling is used, record the population, sampling method, sample size, selection rationale, and conclusion limits. Never turn a sample result into a claim that all transactions complied.

### 13.2. Export workflow

1. Lock down scope, time window, and a consistent data cutoff.
2. Identify population source and reconcile counts.
3. Run versioned queries/logic with recorded parameters.
4. Join evidence, classify missing data, and handle late-arriving events.
5. Enforce permissions and redact unnecessary data for recipients.
6. Generate a manifest describing sources, counts, versions, and actual digests of exported files.
7. Verify the package is readable, key links are accessible, and counts match.
8. Record exporter, storage location, recipients, purpose, and review results per procedure.

This is an illustrative technical workflow. Whether those pieces of evidence suffice for a given assessment depends on the agreed control criteria and assessment methodology.

### 13.3. Snapshots and late-arriving events

If the population is cut off at 10:00 while the audit table is read at 10:05 during ongoing ingestion, counts can shift between the two reads. The export package must describe the cutoff, acceptable lag, and how late-arriving data is handled.

Never silently overwrite a reviewed package. If additions are needed, create a new package version or addendum linked to the prior version with the reason for change. A package hash confirms the exported bytes, not that the population was complete or the original business content was accurate.

## 14. Exceptions and compensating controls

An organization may encounter emergencies when normal checkers are unavailable. Exception mechanisms must be predefined under proper authority; workers or admins must not self-tag “valid exception” just to make reports look cleaner.

Exception evidence should explain:

~~~text
Exception ID and policy authorizing exceptions.
Rationale, object/action scope, and validity limits.
Requester, authorizer, and their authority basis.
How normal rules are replaced or relaxed.
Transactions that used the exception.
Compensating controls, post-reviewer, results, and remediation actions.
~~~

### 14.1. Post-review does not become pre-approval

If someone self-executes and another person reviews it the next day, that is a detective/post-review control. It does not prove an independent checker existed prior to the effect.

Reports must preserve the exact control type and timing. If policy does not permit that branch, a post-review sign-off does not retroactively legitimize a past violation.

### 14.2. Monitoring repeated exceptions

Repeated exceptions for the same person, tenant, or reason may indicate control misuse or a process lacking operational capacity. Review trends, closure conditions, and impact on control ratings.

Do not delete prior denial records when an exception is later approved. Keep links to tell the full story: initially blocked under standard policy, later processed under a specific exception.

## 15. Testing control and evidence quality

Each case must verify both business outcomes and persisted records. Tests asserting only HTTP status codes are insufficient for this problem.

| Scenario | Business outcome | Evidence to verify |
|---|---|---|
| Maker self-approves with same account | Blocked | Conflict reason, exact request, and no committed approval |
| Maker uses second account of same person | Blocked under two-human contract | Trusted binding showing same person |
| Checker is distinct person with object authorization | May approve if all other guards pass | Approval, decision, policy, and reviewed version match |
| Checker belongs to another tenant | Blocked | Resolved scope and authorization reason |
| Binding cannot be verified | No new approval created | Insufficient-basis outcome, not misrecorded as allow |
| Maker controls checker's impersonation session | Per delegation rules, no SoD bypass | Acting principal, represented subject, and delegation basis |
| Amount/beneficiary edited after approval | Not executed with old approval | Version/digest mismatch and re-approval workflow |
| Two checkers race with a request edit | No approval committed for unreviewed data | Winning version, rollback/conflict, and accurate record links |
| Approval transaction rolls back | No false committed approval | Distinction between evaluation allow and failed commit |
| Audit record inserted in denied transaction rolls back | Denial still has a durable write path | Trail not lost due to full rollback |
| External audit store stops accepting writes | Per chosen durable storage contract | Outbox, lag, alert, and replayability |
| Consumer receives duplicate event | No duplicate approval or effect | Event ID and deduplication mechanism |
| Execution retried with same command | No additional refund | Operation ID, payload fingerprint, and same outcome |
| Checker permission revoked post-transaction | History not evaluated via current roles | Permission basis at decision point |
| Checker permission wrongly granted post-transaction | Does not validate old decisions | Validity history showing sequence and gap |
| Business data has execution lacking decision | Caught in reconciliation | Starting from population detects missing audit |
| Privileged user alters/deletes a record | Prevented or detected per design | Integrity signal, admin history, or reconciliation source |
| Wrong tenant exported or end-of-period data missed | Caught, out-of-scope package not delivered | Filters, counts, watermark, and export permissions |

Tests of recording and reconciliation mechanisms must run at the appropriate layer: pure gate, service/repository, pipeline, or integration environment. A test double for an audit sink does not prove production store permission configurations are correct.

### 15.1. Test for no false evidence after rollback

~~~text
Set up independent, authorized maker M and checker C.
Have SoD guard return ALLOW.
Inject failure before approval commit.
Read back business data and evidence.

Expected:
  No approval in committed state.
  No success event published as committed.
  If an evaluation attempt is stored, its status is not misleading.
~~~

### 15.2. Test capability to detect missing records

In an integration fixture where direct data edits are permitted, create an execution missing its approval or decision link. Run the exact reporting logic intended for operations and verify it lands in the investigation bucket.

This case tests gap-detection capability, not proof that the system allows creating gaps via the API. Enforcement testing and reconciliation testing serve different purposes yet must connect their results in the evidence package.

## 16. End-to-end scenario: from blocked self-approval to execution

Suppose `person-M` has two accounts, both linked to the same human by the identity source. `Person-C` is an authorized checker on `tenant-T`.

| Step | Activity | Expected evidence |
|---|---|---|
| 1 | M creates `refund-R` version 3 | Maker binding, tenant, critical fields, and state |
| 2 | M uses second account to approve R | Deny decision due to same person; no committed approval |
| 3 | C approves version 3 | Allow decision, scoped authorization, snapshot, and committed `approval-A` |
| 4 | M edits amount creating content version 4 | `approval-A` is no longer usable for the new content |
| 5 | Worker attempts to execute version 4 using A | Blocked due to content/version mismatch |
| 6 | C re-reviews version 4 per workflow | `approval-B` bound to new content and corresponding permission basis |
| 7 | Worker executes with B, `operation-K` | Final decision, idempotency, and effect evidence |
| 8 | Message `operation-K` is redelivered | No second effect; retry history preserved |

During review, trace steps by ID and version rather than just finding a line saying “C approved `refund-R`”. That line could belong to `approval-A` while the actual effect used version 4.

If step 6 lacks permission grounds or step 7 lacks trustworthy evidence, the result is a gap or finding requiring action. Do not assume all steps were valid merely because the final monetary total looks reasonable.

## 17. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using role-list screenshots as total evidence | Does not prove per-transaction segregation | Link policy, decision, identity, and effect |
| Treating two usernames as two humans | Misses second accounts or impersonation | Use bindings at the independence unit policy requires |
| Trusting client-supplied actor fields | Evidence can be forged | Resolve identities server-side and retain source references |
| Recording only `approved=true` | Unknown who approved what content | Bind approval to snapshot/version and decision |
| Logging allow before commit as success | Produces false success evidence after rollback | Separate evaluation, commit, and provider outcomes |
| Denial log sits inside rolled-back transaction | Loses evidence of blocked attempts | Use a suitable durable audit path for denials |
| Reporting starts from the audit table | Transactions missing audit are overlooked | Reconcile starting from the business population |
| Using current roles to evaluate old transactions | Wrong conclusions when permissions change | Retain effective basis at decision time |
| Hashing a file and calling it tamper-proof | Both file and hash can be replaced | Protect reference digests, sources, and admin permissions |
| Treating post-review as pre-approval | Masks broken control ordering | Record exact control type and exception basis |
| Folding missing evidence into pass | Creates illusory coverage | Report gaps separately and track remediation |
| Sampling and concluding on the whole | Exceeds evidentiary scope | Disclose methodology and conclusion limits |

## 18. Hands-on exercises

### Exercise 1: Segregation contract

Pick a refund, price-change, or privilege-grant flow. Write the conflicting duties, scope, independence identity unit, enforcement points, and permitted exception cases.

### Exercise 2: Evidence chain design

Create sample records for a blocked self-approval, a committed approval, and an execution. Mark fields resolved by the server, fields referencing historical data, and fields needing protection from data exposure.

### Exercise 3: Missing-basis analysis

An execution has a valid amount, but the checker's permission snapshot at approval time cannot be read. Classify the outcome, state what cannot yet be concluded, and identify what sources could supplement the basis.

### Exercise 4: Extend the reconciliation query

Extend the illustrative query to check approvals revoked per policy and permitted exceptions. Clearly document decision points, NULL handling, late-arriving events, and why a row enters the investigation group.

### Exercise 5: Export an evidence package

For a chosen review period, compile the source inventory, population, filters, policy versions, identity history, test results, exceptions, and manifest. Explain how a reviewer reproduces the same checks without privileges to alter source data.

## 19. Self-check checklist

- Control ID, rule, scope, and owner are clearly defined.
- Static and dynamic SoD are distinguished per active policy.
- Independent identities are resolved from authoritative sources.
- Evidence exists for delegation, object-level authorization, and historical policy.
- Approvals bind to critical data, version, and exact tenant.
- Evaluation, commit, and external effects are distinguished.
- Transactions, outbox, retries, and denial audits leave no overlooked gaps.
- Population is determined from an appropriate source and counts are reconciled.
- Violations, exceptions, gaps, and out-of-scope items have clear classifications.
- Permissions to edit/delete/export evidence and integrity limits are documented.
- Export packages have provenance, cutoffs, versioned logic, and long-term readability.
- Conclusions never exceed what the evidence actually supports.

Segregation-of-duties evidence is valuable when it connects a clear rule to enforced decisions on the exact transactions and durable outcomes. Collection must be sufficient to explain, reconcile, and surface gaps while preserving boundaries on permissions, data minimization, and conclusion scope.
