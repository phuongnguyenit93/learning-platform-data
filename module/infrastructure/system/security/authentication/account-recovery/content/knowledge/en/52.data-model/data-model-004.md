# Recovery Evidence Entity

## 1. What Does Recovery Evidence Represent?

Recovery evidence is the record of a piece of evidence submitted into an account recovery request: what type of evidence it is, which source it came from, how it was verified, and whether it is still permitted to be used for a recovery decision.

For example, when a user loses a phone containing MFA and enters a backup code, the system needs to distinguish three objects:

- **Recovery request:** the recovery request currently being processed.
- **Recovery code:** the backup secret issued previously with a corresponding verification record.
- **Recovery evidence:** the result of receiving, verifying, and using that code within a specific request.

The evidence entity does not necessarily contain the raw secret entered by the user. It primarily stores structured data so the server can evaluate the evidence in the right context.

A single `verified = true` field is not enough. Without links to the account, request, verification source, and expiration, a verification result could be misused for another request or reused after it has expired.

## 2. Types of Evidence to Distinguish

[NIST SP 800-63B in Digital Identity Guidelines 800-63-4](https://pages.nist.gov/800-63-4/sp800-63b.html) distinguishes categories of recovery methods such as saved codes, codes issued during recovery, recovery contacts, and repeating the identity proofing process. The data model should preserve the differences in source and verification method of each approach.

An illustrative catalog:

| Evidence Type | Related Source | What Must Be Verified |
| --- | --- | --- |
| `SAVED_RECOVERY_CODE` | Issued backup code record | Code matches, belongs to the right account, not yet used per policy |
| `ISSUED_RECOVERY_CODE` | Challenge and code issued for the recovery step | Right challenge, right purpose, still valid |
| `EXISTING_AUTHENTICATOR` | Still-usable authentication method | Fresh authentication result, bound to account and context |
| `RECOVERY_CONTACT` | Established recovery contact | Correct workflow and accepted contact source |
| `IDENTITY_REPROOFING` | Identity re-proofing result | Result from a trusted verifier and bound to the exact subject |

This is a design enum for the lesson, not a standard schema shared across all systems.

An email address just entered by the user does not automatically become proof of ownership. A device described as "familiar" also does not automatically equate to an authenticated authenticator. The evidence type must reflect what was actually proven.

## 3. Relationships with Request, Evidence Source, and Attempt History

The logical model can include:

```text
Account
  └── RecoveryRequest
        ├── RecoveryEvidence
        │     ├── EvidenceVerificationAttempt
        │     └── reference to evidence source
        └── RecoveryDecision
```

One request can have multiple pieces of evidence because policy may require combining multiple proofs. One evidence record may have multiple processing events or verification calls, but it must be clearly defined what constitutes resubmitting the same evidence versus submitting new evidence.

Do not place all attempt limits solely on each individual evidence record if creating a new evidence record resets the counter to zero. Attempt budgets must be managed at scopes protected by policy, such as challenge, request, or account, alongside other anti-abuse controls.

Evidence sources have their own lifecycles. A backup code may have existed prior to the request; a passkey may be used for many fresh authentications. Evidence only records a specific usage or result and does not replace the source record.

If `sourceReference` is used to point to multiple source types, a mechanism is needed to ensure the reference matches the right type and right subject. A string column holding an arbitrary ID does not inherently have referential integrity. A unified source table, per-type detail tables, or controls appropriate to the storage model can be used.

## 4. Core Data Fields

The table below describes an illustrative design. Values relating to permissions, outcomes, and authoritative timestamps must be established by the server.

| Field | Role | Notes |
| --- | --- | --- |
| `id` | Identifier of the evidence record | Do not treat knowing the ID as proof of access permission |
| `recoveryRequestId` | Request owning the evidence | Immutable after intake |
| `accountId` | Target account | Can be derived from request; if stored redundantly, must be consistently constrained |
| `tenantId` | Organizational scope if applicable | Must be consistent with request and source |
| `evidenceType` | Evidence type | Controlled catalog |
| `sourceReference` | Reference to code, challenge, or source result | Contains no raw secrets |
| `challengeReference` | Anti-replay context when required by method | Bound to purpose and request |
| `state` | Processing state | Transitions per server rules |
| `submittedAt` | Intake timestamp | Do not use client time as the decision source |
| `verifiedAt` | Timestamp when verification result was accepted | Present only after valid verification step |
| `expiresAt` | Expiration of evidence for decision-making | Does not automatically extend upon review |
| `consumedAt` | Timestamp when evidence was used for a decision | Distinct from when the source secret was consumed |
| `verifiedBy` | Authoritative verification component | E.g., verifier identifier or approved workflow |
| `policyVersion` | Policy used during evaluation | Supports explanation and re-evaluation when needed |
| `verificationReference` | Reference to verification result or audit event | Do not copy full sensitive responses |
| `reasonCode` | Structured internal reason | Not returned to client by default |
| `version` | Version for concurrent update control | Useful only when write operations actually check the version |

If storing attributes supporting assurance evaluation, store only attributes from trusted sources. The client must not submit `assuranceLevel`, `verifiedBy`, or `state = VERIFIED` to be accepted by the system.

`policyVersion` indicates how it was evaluated previously, not permission to bypass a current policy that has revoked the validity of the evidence. Invalidation or re-evaluation conditions must be clearly defined.

## 5. Example of a Verified Record

The following data is an illustrative internal representation; expirations and IDs are examples only, not security defaults:

```json
{
  "id": "ev_example_004",
  "recoveryRequestId": "rr_example_010",
  "accountId": "acct_example_021",
  "evidenceType": "SAVED_RECOVERY_CODE",
  "sourceReference": "rc_record_example_008",
  "state": "VERIFIED",
  "submittedAt": "2026-11-23T11:00:00Z",
  "verifiedAt": "2026-11-23T11:01:00Z",
  "expiresAt": "2026-11-23T11:06:00Z",
  "consumedAt": null,
  "verifiedBy": "saved-code-verifier",
  "policyVersion": "recovery-policy-v3",
  "verificationReference": "audit_event_example_031",
  "version": 2
}
```

This record states that one piece of evidence has been verified for a specific request. It does not state that the entire recovery request is eligible, does not grant a login session, and does not allow changing all authentication methods.

`sourceReference` points to the code record, not the code value itself. Public DTOs should be designed separately, returning only information the user is permitted to see. Do not put the raw internal entity in API responses because the entity may contain account links, policies, and reasons that must not be disclosed.

## 6. Evidence Lifecycle

The following states can be chosen for a record:

```mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> VERIFIED: Valid verification
    SUBMITTED --> REJECTED: Evidence rejected
    SUBMITTED --> EXPIRED: Processing deadline exceeded
    SUBMITTED --> REVOKED: Request or source invalidated
    VERIFIED --> CONSUMED: Used for an allowed decision
    VERIFIED --> EXPIRED: Usage deadline exceeded
    VERIFIED --> REVOKED: No longer accepted
```

In this model, `REJECTED`, `EXPIRED`, `REVOKED`, and `CONSUMED` are terminal states of the record. If the user submits new evidence, create a new intake per contract instead of altering history to turn a rejected evidence record into a different piece of evidence.

At `expiresAt`, the evidence is no longer eligible for use even if a background job has not changed the `state` column to `EXPIRED`. When making a decision, check both expiration and current state.

A `CONSUMED` evidence record is a historical trace of an earlier decision. Do not revert it back to `VERIFIED` when a request is reopened or on a retry. Subsequent revocation of the source can be recorded by a separate event and affect current permissions per policy, without turning old evidence into new permission.

## 7. Two Single-Use Boundaries to Keep Separate

It is necessary to separate consumption of the **source secret** from consumption of **evidence within the request**.

A concrete design for backup codes can work as follows:

1. The user submits a code into an active request.
2. The server verifies the code and subject.
3. In an appropriate transaction, mark the source code as used for this request and transition the evidence to `VERIFIED`.
4. Later, when decision conditions are satisfied, the evidence transitions to `CONSUMED`.

In this design, the backup code is already unusable for another request immediately after the successful verification step, even while the evidence is still waiting to be combined with remaining proofs. If the request is cancelled, do not automatically restore the code to an unused state.

[OWASP on Recovery Tokens](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) emphasizes single-use and expiration properties. The model must enforce those properties on the source record, not merely on an evidence row that could be recreated.

If two requests submit the same code, locking the two evidence records alone is insufficient because they are two different rows. They must contend on the same usage state of the source code or an equivalent atomic mechanism.

Example logical sequence, not complete implementation code:

```text
BEGIN
  Lock request, evidence, and source record in a consistent order
  Re-read state and authoritative decision time
  Check subject, purpose, expiration, and attempt budget
  Check that the source has not been consumed by another usage
  Mark the source as used for this request
  Transition evidence SUBMITTED -> VERIFIED
  Record the corresponding verification event
COMMIT
```

[PostgreSQL Documentation on Row Locking](https://www.postgresql.org/docs/current/explicit-locking.html) describes how update locks prevent other transactions from modifying the same row until the transaction finishes. When using this approach, keep transactions short and maintain a consistent lock ordering.

Do not hold a database transaction open while waiting for the user or a remote verification provider. External results must be checked and bound to context before applying them in a controlled state transition step. If the source resides in another system, do not assume a local transaction can automatically guarantee atomicity across both systems.

## 8. Integrity Constraints and Evidence Set Evaluation

Invariants must be properly distributed between the database and business logic:

| Invariant | Appropriate Mechanism |
| --- | --- |
| Evidence belongs to an existing request | Foreign key or equivalent integrity mechanism |
| Evidence, request, and source share subject/scope | Composite key or appropriate consistency check |
| Required fields are not missing | `NOT NULL` and server input validation |
| `expiresAt` after `submittedAt` | Row-level data constraint |
| Verified state has `verifiedAt` | State and timestamp constraint |
| Only one party wins when using a single-use source code | Conditional update, locking, or atomic constraint |
| Evidence set meets recovery policy | Policy evaluator within request context |
| Evidence has not expired at time of use | Time check at decision time |

[PostgreSQL Documentation on Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html) notes that `CHECK` is not used to guarantee conditions depending on other rows and is only evaluated when writing data. Therefore, do not use a `CHECK` against the current time and assume it will automatically invalidate evidence as the clock advances.

Do not check eligibility generically via `count(VERIFIED) >= 2`. Two rows could be the same evidence submitted twice, the same challenge, or the same control source. The evaluator must know the factor types, sources, freshness, and combination requirements of the actual policy.

If using optimistic locking, updates must include the version condition and handle the case where zero rows are updated. Merely having a `version` column without using it in write operations does not prevent race conditions.

## 9. Sensitive Data, Retention, and Traceability

Evidence should not become an unbounded store of secrets and identity dossiers.

- Do not store raw OTPs, passwords, tokens, or recovery codes in entities or logs.
- Reference a protected verifier store instead of copying secrets into metadata.
- For identity proofing dossiers, keep only necessary data and apply appropriate access controls, storage protection, and retention periods.
- Use per-type metadata catalogs; avoid a JSON field that accepts whatever data the client sends.
- Separate permissions for intake, verification, decision-making, and audit viewing where appropriate.
- Record state history via events containing actor, timestamp, and request link; do not re-log secrets for traceability.

How verifier data is protected must fit the secret type and unpredictability. Not storing plaintext is insufficient to conclude security if a short code remains easy to guess offline from leaked data.

Retaining audit records longer than valid evidence can support investigations, but must not extend permission to use the evidence. Once retention expires, dispose of records, attachments, copies, and related references per policy.

## 10. Application Scenario

Trang loses her phone containing MFA and submits a backup code into request R1. The verifier locates the exact code record belonging to Trang's account. In a controlled update step, the source code is marked used for R1 and evidence E1 transitions to `VERIFIED`.

Another request R2 submitting the same code cannot create another valid piece of evidence simply by creating a new entity. It must pass through the single-use state of the same source and be handled according to the current outcome.

If policy also requires another method, E1 is not yet sufficient to complete recovery. When the evidence set satisfies policy and remains valid, the system consumes the selected evidence within the appropriate decision step. If E1 expires before then, the system does not use it even if the row has not been updated by a background job.

The recovery evidence entity helps the system explain "which evidence was trusted, in which request, verified by whom, and until when it remained usable." Subject binding, clear lifecycle, and single-use boundaries form the foundation for that record to support secure recovery.
