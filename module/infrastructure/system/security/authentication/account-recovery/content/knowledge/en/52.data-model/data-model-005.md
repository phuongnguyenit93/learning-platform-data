# Recovery Decision Entity — Account Recovery Decision Entity

A recovery request can go through multiple evaluations: insufficient evidence, requires staff review, permitted to reset password, or denied. If the system only stores an `approved=true` flag on the account, it is hard to tell which request that decision was for, what data it was based on, and whether it still applies.

In the SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY module, **RecoveryDecision** represents the conclusion of an evaluation with a clearly defined context. It helps explain and enforce policy when a user loses a password, MFA, passkey, or authentication device.

The table names, outcomes, actions, and rules in this article are an illustrative design. They are not a schema prescribed by NIST or OWASP.

## 1. Decision Differs from Request, Evidence, and Execution Grant

| Component | Core Question |
| --- | --- |
| `RecoveryRequest` | What change is the user requesting for which account? |
| Evidence and verification results | What did the user provide, and how was it checked? |
| `RecoveryContextSnapshot` | What exact dataset was used for the evaluation? |
| `RecoveryDecision` | Under which policy, what did the system conclude? |
| `RecoveryGrant` | What scoped permission was granted to perform the change? |
| Execution result | Was the change actually persisted or not? |

Example:

1. Request R1 wants to re-register MFA.
2. A backup code is verified and the result is placed into snapshot S1.
3. Policy finds that additional independent evidence is needed.
4. Decision D1 has outcome `MORE_EVIDENCE_REQUIRED`.
5. After providing additional evidence, snapshot S2 is evaluated.
6. Decision D2 allows the exact requested action.
7. The system can issue grant G1 based on D2, and then process re-registration.

D1 and D2 are both meaningful historical data. Do not modify D1 from "more evidence required" to "approved" and lose the trace of progression.

An `APPROVE` decision also does not mean the change has already completed or that a full-privilege login session already exists.

NIST SP 800-63B describes different recovery methods and requirements depending on the account's assurance context. This shows that a generic approval flag cannot replace specifying the method and applicability conditions. [NIST SP 800-63B: Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery)

## 2. Defining Outcome and Action Scope

In this model, outcomes include:

| Outcome | Meaning | Does it automatically grant permission to modify? |
| --- | --- | --- |
| `APPROVE` | Evidence and conditions satisfy policy for the action under evaluation | Can serve as the basis for issuing a grant; current context must still be checked |
| `DENY` | Not accepted under the policy of this evaluation | No |
| `MORE_EVIDENCE_REQUIRED` | Appropriate additional evidence is needed | No |
| `MANUAL_REVIEW_REQUIRED` | Requires evaluation via a manual review workflow | No |

Do not use `PENDING` to represent the conclusion of an evaluation that has not finished running. The execution state of an evaluation task should live in a separate job object. A decision record in this design is a formed result.

Each request has a fixed action, such as:

- `RESET_PASSWORD`.
- `REBIND_MFA`.
- `REGISTER_REPLACEMENT_PASSKEY`.
- `CHANGE_RECOVERY_CHANNEL`.

An approval for `RESET_PASSWORD` does not automatically permit disabling MFA, changing the recovery address, or creating an unrestricted session.

If the requested purpose changes, this design creates a new request. Do not alter the action of a request that already has decision history and reinterpret old approvals.

Note that MFA recovery has many scenarios and must avoid turning the recovery branch into a path to bypass existing protections. [OWASP: Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa)

## 3. Essential Attributes

Attributes can be grouped by responsibility:

| Group | Illustrative Attributes | Purpose |
| --- | --- | --- |
| Identity | `id`, `request_id` | Identify the decision and transaction |
| Context | `context_revision`, `snapshot_id` | Bind to the exact data version |
| Conclusion | `outcome`, `requested_action` | State clearly what was decided and for which action |
| Policy | `policy_key`, `policy_version` | Explain the applied rules |
| Evaluator | `evaluator_kind`, `evaluator_id` | Distinguish policy engine from human reviewer |
| Timing | `decided_at`, `valid_until` | Know when the conclusion was made and the approval applicability window |
| Explanation | `reason_codes` | Store structured reasons |
| History | `supersedes_id` | Link the new decision to the prior decision |
| Deduplication | `idempotency_key` | Identify the same result-writing operation |

Several principles:

- `request_id` does not replace read or operation authorization checks.
- `policy_version` must point to a policy version retrievable per retention policy, not merely an arbitrary label.
- `evaluator_id` is taken from the authenticated service or staff identity, not directly from a client-submitted field.
- `reason_codes` are controlled codes, not a place to store tokens or full document contents.
- `valid_until` applies only to approvals in this model. It does not determine historical retention time for other outcomes.

There is no need to copy `account_id` into every table if the request already binds the account and that relationship is immutable. If copied to optimize queries, a mechanism is needed to ensure two conflicting values cannot be created.

## 4. Snapshot: Which Data Was the Decision Based On?

A decision should reference the dataset that was evaluated, rather than merely pointing to a constantly mutating object.

A snapshot can contain references to:

- Evidence verification results.
- Verification timestamps and related expirations.
- Risk evaluation results and model version.
- Account security state version.
- Indicators of recovery channel or authenticator changes.
- Source and verification status of input data.

A snapshot should not be a copy of all sensitive data. For example, referencing a "backup code verified" result does not need to contain the raw code again.

### Two Types of Versions to Distinguish

| Version | When Does It Change? |
| --- | --- |
| `context_revision` | When data meaningful to evaluation changes |
| `row_version` | When the request record is updated for concurrent write control |

For example, adding new evidence increments both `context_revision` and `row_version`. Selecting a current decision might only increment `row_version`, because it does not change the evaluated evidence data.

Without distinguishing them, updating the decision pointer could inadvertently make the newly created decision immediately "stale."

In this design:

- Each snapshot is bound to exactly one request and one context revision.
- A snapshot already used for evaluation is not mutated in place.
- When new data arrives, a new revision and snapshot are created.
- Old decisions remain readable as history but do not automatically apply to the new revision.

A digest of normalized data can help reconcile snapshot contents. A digest does not prove the data source is trustworthy and is not a safe hiding method for secrets with small value spaces. Do not hash a raw OTP and treat it as a harmless snapshot.

## 5. Illustrative Relational Schema

The DDL below uses PostgreSQL and focuses on the relationships among request, snapshot, and decision. It does not include the full schema for accounts, evidence, grants, outbox, or database permissions.

```sql
CREATE TABLE recovery_request (
    id UUID PRIMARY KEY,
    account_id UUID NOT NULL,
    requested_action TEXT NOT NULL,
    state TEXT NOT NULL,
    context_revision BIGINT NOT NULL CHECK (context_revision > 0),
    row_version BIGINT NOT NULL DEFAULT 0 CHECK (row_version >= 0),
    expires_at TIMESTAMPTZ NOT NULL,
    current_decision_id UUID,

    CHECK (requested_action IN (
        'RESET_PASSWORD',
        'REBIND_MFA',
        'REGISTER_REPLACEMENT_PASSKEY',
        'CHANGE_RECOVERY_CHANNEL'
    )),
    CHECK (state IN (
        'OPEN', 'CANCELLED', 'COMPLETED', 'EXPIRED'
    )),
    UNIQUE (id, requested_action)
);

CREATE TABLE recovery_context_snapshot (
    id UUID PRIMARY KEY,
    request_id UUID NOT NULL REFERENCES recovery_request(id),
    context_revision BIGINT NOT NULL CHECK (context_revision > 0),
    evidence_bundle_ref UUID NOT NULL,
    risk_snapshot_ref UUID,
    account_security_revision BIGINT NOT NULL
        CHECK (account_security_revision >= 0),
    snapshot_schema_version TEXT NOT NULL,
    captured_at TIMESTAMPTZ NOT NULL,

    UNIQUE (request_id, context_revision),
    UNIQUE (id, request_id, context_revision),
    CHECK (length(btrim(snapshot_schema_version)) > 0)
);

CREATE TABLE recovery_decision (
    id UUID PRIMARY KEY,
    request_id UUID NOT NULL,
    requested_action TEXT NOT NULL,
    context_revision BIGINT NOT NULL CHECK (context_revision > 0),
    snapshot_id UUID NOT NULL,
    outcome TEXT NOT NULL,
    policy_key TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    evaluator_kind TEXT NOT NULL,
    evaluator_id TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL,
    valid_until TIMESTAMPTZ,
    reason_codes TEXT[] NOT NULL,
    supersedes_id UUID,
    idempotency_key UUID NOT NULL,

    CHECK (outcome IN (
        'APPROVE',
        'DENY',
        'MORE_EVIDENCE_REQUIRED',
        'MANUAL_REVIEW_REQUIRED'
    )),
    CHECK (evaluator_kind IN ('POLICY_ENGINE', 'HUMAN')),
    CHECK (length(btrim(policy_key)) > 0),
    CHECK (length(btrim(policy_version)) > 0),
    CHECK (length(btrim(evaluator_id)) > 0),
    CHECK (cardinality(reason_codes) > 0),

    CHECK (
        (
            outcome = 'APPROVE'
            AND valid_until IS NOT NULL
            AND valid_until > decided_at
        )
        OR
        (
            outcome <> 'APPROVE'
            AND valid_until IS NULL
        )
    ),

    UNIQUE (id, request_id),
    UNIQUE (request_id, idempotency_key),

    FOREIGN KEY (request_id, requested_action)
        REFERENCES recovery_request(id, requested_action),

    FOREIGN KEY (snapshot_id, request_id, context_revision)
        REFERENCES recovery_context_snapshot(
            id, request_id, context_revision
        ),

    FOREIGN KEY (supersedes_id, request_id)
        REFERENCES recovery_decision(id, request_id)
);

ALTER TABLE recovery_request
ADD CONSTRAINT fk_current_decision_same_request
FOREIGN KEY (current_decision_id, id)
REFERENCES recovery_decision(id, request_id);

CREATE INDEX idx_recovery_decision_history
ON recovery_decision (request_id, decided_at DESC, id);
```

Composite foreign keys prevent a decision from using another request's snapshot or superseding a decision belonging to a different request.

However, DDL alone does not guarantee:

- Approval does not exceed request expiration or evidence expiration.
- Snapshot reflects verified data.
- The pointed-to decision matches the current context revision.
- Staff has permission to approve the action.
- Reason codes all belong to the catalog and contain no blank elements.
- Decisions and snapshots are not modified.
- There are no invalid cycles in the supersession history.

Those require the business logic layer, authorization, and appropriate transaction mechanisms. `evidence_bundle_ref` and `risk_snapshot_ref` are references to data stores outside the illustrative DDL; a real system must enforce corresponding existence and access control.

PostgreSQL distinguishes `NOT NULL`, `CHECK`, `UNIQUE`, and foreign keys; `CHECK` is not suitable for assuming arbitrary data in other tables always remains valid. [PostgreSQL: Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html)

If the system is multi-tenant, tenant must be included in appropriate keys, relationships, and query scopes. Adding a filter condition in one API does not automatically turn the schema above into a complete tenant-isolation design.

## 6. Decisions Should Be Written Immutably

In this model, a recorded decision never changes its outcome. A new evaluation creates a new record.

Example:

| Decision | Revision | Outcome | Supersedes |
| --- | --- | --- | --- |
| D1 | 3 | `MORE_EVIDENCE_REQUIRED` | None |
| D2 | 4 | `MANUAL_REVIEW_REQUIRED` | D1 |
| D3 | 4 | `APPROVE` | D2 |

D3 can use the same context revision as D2 if staff evaluates the existing snapshot under an allowed workflow. If staff gathers additional evidence, a new context revision must be created.

`supersedes_id` expresses historical relationship in this design; it does not automatically revoke grants issued from the previous decision. Grant consumption mechanisms must still check the current decision and request state, or be atomically revoked per corresponding policy.

`current_decision_id` is an orchestration pointer, not data the client is permitted to choose. Do not select the decision with the greatest `decided_at` and assume it is the active decision: timestamps can collide, results can arrive late, and write order does not inherently indicate validity.

Append-only here is a rule for business flows. Database privileges or corresponding enforcement measures must be used; a line in documentation saying "do not modify" does not stop an application account with UPDATE privileges.

Nor should immutability be understood as retaining all data indefinitely. Controlled retention or deletion policies are a separate responsibility, not a right to edit outcomes in regular APIs.

## 7. Writing Decisions Without Accepting Stale Results

Suppose the policy engine begins evaluating revision 7. While it runs, the user adds evidence causing the request to move to revision 8. The late-arriving result for revision 7 must not automatically become the current approval.

Illustrative workflow:

```text
1. Read request, context_revision, and row_version.
2. Create or fetch the immutable snapshot for that exact revision.
3. Evaluate the snapshot against the chosen policy version.
4. Open a short transaction to write the result:
   - re-check permissions and result provenance;
   - lock the request or apply equivalent write control;
   - compare revision, row_version, state, and expiration;
   - check idempotency;
   - insert decision;
   - update current_decision_id;
   - record related events/outbox if needed.
5. Commit.
```

Do not hold a database lock for the duration of calling a remote scoring system or waiting for a staff member to act.

If context or row version has changed, do not automatically "re-attach" the result onto the new revision. A re-evaluation can be requested or an out-of-band stale-task event can be triggered outside the decision flow.

Transactions are only part of the solution. Isolation level and locking strategy determine what can happen under concurrent writes; for instance, queries in Read Committed do not implicitly see a single snapshot for the entire transaction. [PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)

### Retrying the Same Operation

`UNIQUE(request_id, idempotency_key)` helps identify a re-submitted write operation. When the key collides:

- Read the existing record within the exact permitted scope.
- Compare action, snapshot, policy, and semantic payload of the operation.
- If it is the same operation, return the appropriate prior result.
- If the content differs, report a conflict; do not return an unrelated approval.

Do not treat an idempotency key as authentication proof. A key must not switch requests, escalate scope, or reactivate an old decision.

Two different keys may evaluate the same revision concurrently. Locking or row version must decide which becomes the current decision; a deduplication unique key alone does not resolve all races.

## 8. Validity of an Approval Is More Than a Timestamp

An approval can be used when policy conditions are simultaneously met, for example:

```text
outcome == APPROVE
AND decision belongs to the exact request and action
AND request is still in an allowed state
AND decision is the current decision
AND context_revision is still valid
AND account security state has not invalidated the decision
AND decided_at <= now < valid_until
AND evidence and grant conditions remain satisfied
```

These are illustrative conditions for verification, not an expression a client can send up to self-validate.

The approval window generally must stay within the limits of related data:

```text
valid_until <= request.expires_at
valid_until <= expiration milestone of required evidence
valid_until <= policy-defined approval limit
```

Do not infer that all types of evidence share the same expiration model. For instance, document verification results, one-time codes, and device signals have different meanings; policy must define the required freshness.

If a risk service returns no result, `risk_snapshot_ref=NULL` must not be interpreted as "zero risk." The conclusion when signals are missing must be specified by policy, such as requiring additional evidence or routing to review.

When a request is cancelled or the account undergoes a significant security change, historical approvals still exist but must not be used by default. "Was previously approved" differs from "is permitted to execute right now."

## 9. Condensed Java Model Example

The following record illustrates the internal constraints of a decision. It does not contain all persistence fields and does not perform cross-table checks or authorization.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public record RecoveryDecision(
        UUID id,
        UUID requestId,
        long contextRevision,
        Action action,
        Outcome outcome,
        String policyVersion,
        Instant decidedAt,
        Instant validUntil,
        Set<String> reasonCodes
) {
    public enum Action {
        RESET_PASSWORD,
        REBIND_MFA,
        REGISTER_REPLACEMENT_PASSKEY,
        CHANGE_RECOVERY_CHANNEL
    }

    public enum Outcome {
        APPROVE,
        DENY,
        MORE_EVIDENCE_REQUIRED,
        MANUAL_REVIEW_REQUIRED
    }

    public RecoveryDecision {
        Objects.requireNonNull(id);
        Objects.requireNonNull(requestId);
        Objects.requireNonNull(action);
        Objects.requireNonNull(outcome);
        Objects.requireNonNull(policyVersion);
        Objects.requireNonNull(decidedAt);
        Objects.requireNonNull(reasonCodes);

        if (contextRevision <= 0 || policyVersion.isBlank()) {
            throw new IllegalArgumentException("Invalid decision context");
        }

        reasonCodes = Set.copyOf(reasonCodes);
        if (reasonCodes.isEmpty()
                || reasonCodes.stream().anyMatch(String::isBlank)) {
            throw new IllegalArgumentException("Reason codes are required");
        }

        if (outcome == Outcome.APPROVE) {
            if (validUntil == null || !validUntil.isAfter(decidedAt)) {
                throw new IllegalArgumentException(
                        "Approval needs a positive validity window"
                );
            }
        } else if (validUntil != null) {
            throw new IllegalArgumentException(
                    "Only approval has a validity window in this model"
            );
        }
    }

    public boolean hasApprovalWindowAt(Instant now) {
        Objects.requireNonNull(now);
        return outcome == Outcome.APPROVE
                && !now.isBefore(decidedAt)
                && now.isBefore(validUntil);
    }
}
```

`hasApprovalWindowAt` only checks outcome and time interval. Do not use it as the entire authorization decision. The service must still check the request, action, snapshot, grant, and current state in a consistent mechanism.

`Set.copyOf` creates an unmodifiable set through the record; it does not make database data immutable on its own. Reason code catalogs and data lengths must be validated at appropriate boundaries.

Do not accept an object like the above from a request body and persist it directly into the table. `outcome`, `policyVersion`, `decidedAt`, and the evaluator must come from trusted system components under specific permissions.

## 10. Decision, Grant, and Account Changes

After an approval, a grant can be created referencing `decision_id` and scoped strictly to the action. Grants require their own secret model, expiration, single-use, or revocation mechanism.

Illustrative relationships:

```mermaid
flowchart LR
    R["RecoveryRequest"] --> S["Context snapshot"]
    S --> D["RecoveryDecision"]
    D -->|Applicable APPROVE| G["Scoped grant"]
    G --> E["Check and execute change"]
    E --> C["Record completion result"]
```

Critical boundaries:

- Decision ID is not a bearer token.
- An approval for this request must not be used for another request.
- A superseded decision or changed context must be handled consistently with issued grants.
- Execution must check and consume authorization under anti-concurrency controls.
- Request cancellation and completion must contend on a clear state boundary.
- A "decision approved" event does not prove all changes and notifications have completed.

If the system spans multiple services, consistency guarantees, event redelivery, and handling of stale grants must be defined. Do not assume publishing a message immediately invalidates all permissions across consumers.

## 11. Manual Review and Policy Changes

`MANUAL_REVIEW_REQUIRED` is the conclusion that another workflow is needed for further examination, not an approval waiting delayed in the UI.

When a staff member decides:

1. Authenticate the identity and permissions of the acting operator.
2. Verify the request and snapshot are still valid.
3. Identify the applicable review policy or workflow.
4. Record a new decision with `evaluator_kind=HUMAN`.
5. Store reason codes and review dossier reference within the necessary scope.
6. Update the current pointer in a controlled manner.

Do not use a note box saying "verified by phone" to bypass all conditions. If an override mechanism exists, permissions, evidence, and conditions for using overrides must be defined separately.

When a policy is updated from P1 to P2, retain history showing D1 was evaluated under P1. If the change must invalidate old approvals, execute an explicit invalidation or re-evaluation mechanism.

A version label is insufficient for explainability if the corresponding policy content has been overwritten. Policy artifacts and related data must be managed according to the system's traceability needs.

Results cannot always be reproduced by re-running: external services, risk data, or models may have changed. Storing references and provenance helps explanation, though absolute reproducibility should not be promised unless designed for it.

## 12. Internal Reasons, Public Messages, and Privacy

Examples of internal reason codes:

| Illustrative Code | Meaning |
| --- | --- |
| `REQUIRED_EVIDENCE_MISSING` | Missing mandatory evidence type |
| `EVIDENCE_TOO_OLD` | Evidence does not meet freshness requirements |
| `RECENT_RECOVERY_CHANNEL_CHANGE` | Channel change occurred that requires evaluation per policy |
| `POLICY_REQUIREMENTS_SATISFIED` | Policy requirements met for the action |
| `MANUAL_REVIEW_COMPLETED` | Appropriate review workflow completed |

Do not return all reason codes, risk scores, or anti-fraud rules to public clients. They can be mapped to messages like "Additional verification step required" in contexts the user is permitted to see.

Also do not use different public codes for existing versus non-existing accounts during identifier intake. Internal decisions are not a contract for disclosing account existence.

Do not store directly inside a decision:

- Raw OTPs, backup codes, or reset tokens.
- Passwords or MFA seeds.
- Full URLs containing secrets.
- Document images or biometric data.
- Unbounded risk payloads containing personal data beyond necessity.

OWASP recommends removing or protecting sensitive information in logging and controlling access to log data. Decision history needs similar discipline regarding content, read permissions, and integrity protection. [OWASP: Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

Storing a record in a business table does not automatically make it safer than logs. Permissions for support, policy engine, execution services, and retention jobs must be defined. Analytical queries should use appropriately minimized data.

## 13. Queries and Common Modeling Mistakes

History queries by `request_id` can use the index noted above. To decide execution, start from the request and current pointer and re-check conditions; do not query "find any approval for this account."

| Practice | Risk | Modeling Direction |
| --- | --- | --- |
| Single `approved` flag on account | Unknown request, action, or basis | Decision per transaction and snapshot |
| Overwriting old outcome | Loss of progression and explainability | New record, linked history |
| Picking latest row by timestamp | Accepting stale or inappropriate result | Controlled pointer updates |
| Storing raw evidence in free-form JSON | Hard to restrict access and data | Referenced with explicit schema and permissions |
| Using risk score as sole decision | Fails to express evidence requirements or scope | Policy combining signals and conditions |
| Staff editing `APPROVE` directly | Missing actor, policy, or control | Review flow creating a new decision |
| Grant checking only signature and expiry | Can miss cancellation or new context | Consistent state checks per design |
| Treating decision ID as capability secret | ID leak becomes account takeover | Separate identifier and capability |

Scenarios that clarify requirements include: two evaluations running concurrently, request cancelled while policy engine has not returned, staff reviewing a stale snapshot, emergency policy change, and a grant coming from a superseded decision.

A useful RecoveryDecision must answer: **Who or which component concluded, for which action, based on which snapshot and policy, and under what conditions does that conclusion remain applicable?** Keeping this information clear helps the system avoid turning a historical approval into indefinite recovery permission.
