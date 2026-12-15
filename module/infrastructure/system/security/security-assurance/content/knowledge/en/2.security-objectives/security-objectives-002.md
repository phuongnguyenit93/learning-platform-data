# Integrity: From Security Objective to Assurance Evidence

## Learning Objectives

After this lesson, learners will be able to:

1. Explain integrity within the **Confidentiality – Integrity – Availability (CIA)** triad and distinguish integrity from confidentiality, availability, and authenticity.
2. Identify the data, workflows, configurations, and evidence that must be protected against unauthorized modification or unintended corruption.
3. Translate an integrity objective into **business invariants, testable requirements, controls, and evidence**.
4. Select appropriate mechanisms such as authorization, database transactions, data constraints, hashing, HMAC, digital signatures, audit logs, and monitoring.
5. Organize testing, assessment, finding remediation, and continuous monitoring to prove controls actually operate as intended.

In the **SECURITY_SECURITY_ASSURANCE** module, this topic is approached from a *security assurance* perspective: rather than stopping at "the data is secure," you must establish **what must always hold true, what risks could break it, which measures reduce those risks, and what evidence demonstrates those measures are effective**.

## 1. What Is Integrity?

**Integrity** is the security property that ensures information and system state are created, modified, processed, and used **strictly according to authorized rules**, while unauthorized changes or unintended corruption are prevented or detected commensurate with risk.

For example, a payment order confirmed by a user for **750,000 VND** to beneficiary **A** must be executed only according to the confirmed terms. Changing 750,000 to 7,500,000, changing the recipient to B, executing twice, or transitioning to "approved" without authorization are all scenarios that can violate integrity.

"Integrity" **does not mean data can never be modified**. Systems still need to edit orders, update accounts, and cancel transactions. What matters is that every change has an authorized principal, valid conditions, a proper workflow, a consistent outcome, and verifiability.

### 1.1. Distinguishing Integrity from Related Properties

| Property | Core Question | Example for a Money Transfer Order |
|---|---|---|
| **Confidentiality** | Who is allowed to view the information? | Unauthorized users cannot read account numbers. |
| **Integrity** | Are information and state created, changed, and used per rules? | Amount, recipient, and approval state cannot be altered improperly. |
| **Availability** | Can the service be used when needed? | The payment service operates within committed hours. |
| **Authenticity** | Which source did the data/request truly come from? | The request is verified as sent by the right account or system. |
| **Accountability** | Can we trace who performed which action? | Audit records show the approver, timestamp, and outcome. |

These properties support one another but are not interchangeable. An encrypted channel can protect data in transit; it does not stop a compromised account from modifying data on the server. A valid digital signature can prove data was signed by the corresponding key; it **does not prove the business content is right** if an authorized signer created erroneous data.

### 1.2. Integrity Layers to Protect

- **Data integrity:** Data values, structure, relationships, and history are not improperly altered; for example, balances, invoice details, and access permissions.
- **Transaction and workflow integrity:** Steps occur in the right order, under proper authority, without missing, duplicated, or bypassed approval steps.
- **Software and configuration integrity:** Deployed code, libraries, container images, security configurations, and infrastructure match reviewed and approved versions.
- **Log and evidence integrity:** Audit records, test results, deployment records, and incident evidence cannot be deleted or altered to conceal actions.

A system with "well-formatted" data does not necessarily have integrity. For instance, `amount=7500000` is completely valid numerically yet still wrong if the user approved only `750000`. Integrity checks must therefore cover **business rules**, not just checksums or data types.

## 2. Identifying What Must Always Hold True

To evaluate integrity, start from **assets to protect**, **data flow paths**, **trust boundaries**, and **invariants**.

Consider a payment system with a user app, API, approval service, database, message broker, and reconciliation system.

```mermaid
flowchart LR
    A["User confirms<br/>amount and recipient"] --> B["API receives order"]
    B --> C["Authentication, authorization,<br/>rule checks"]
    C --> D["DB transaction:<br/>write state and version"]
    D --> E["Processing event<br/>with unique ID"]
    E --> F["Payment / reconciliation service"]
    C --> G["Tamper-resistant audit log"]
    D --> G
    E --> G
```

Critical boundaries include: user device → API; API → database; service → event queue; development environment → production environment; running system → evidence store. Wherever data crosses a boundary, determine who is permitted to create, modify, verify, and trust it.

### 2.1. Expressing Requirements via Business Invariants

Testable invariants include:

- **I1 – Preserve approved content:** Once an order is confirmed, amount and beneficiary do not change; any edit must create a new version and require re-approval.
- **I2 – Valid state transitions:** Orders move only along permitted states, such as `CREATED → APPROVED → EXECUTED`; jumping straight from `CREATED` to `EXECUTED` is forbidden.
- **I3 – No duplicate processing:** A single business request ID must not result in two debits.
- **I4 – Concurrency consistency:** Two approvers or two processes updating the same order must not silently overwrite each other's result.
- **I5 – Audit trail exists:** Each sensitive operation is recorded with enough context for investigation, and an actor changing business data cannot delete the corresponding trace.
- **I6 – Reconcilable:** Aggregated internal transactions and partner system outcomes must match, or discrepancies must be detected and handled.

An **invariant** states what must always be true. A **control requirement** describes what the system must do to uphold it. **Evidence** shows the requirement was verified or is actively enforced.

### 2.2. Risk Analysis Along the Data Path

| Risk / Scenario | Threatened Invariant | Typical Control | Verification Method |
|---|---|---|---|
| Client modifies `amount` or `beneficiary` after confirmation | I1 | Bind approval record to order content; validate on server | Submit modified request; expect rejection and no debit |
| Support account modifies an order outside its authority | I1, I2 | Server-side authorization by role, object, and state; least privilege | Attempt actions across roles and states |
| Two concurrent updates lose one change | I4 | Transactions, locks, or optimistic locking | Test concurrent updates; only one valid change succeeds |
| Event retry/replay causes double transfer | I3 | Idempotency keys, unique constraints, state and expiry checks | Resend identical request repeatedly; only one business effect |
| Attacker tampers with messages between services | I1, I2 | TLS/mTLS, source and payload integrity verification per trust model | Inject forged/altered payloads; expect detection |
| User with DB access alters logs to hide tracks | I5 | Ship logs to an independent system, separate permissions, tamper-resistant storage | Attempt to alter/delete logs with normal ops accounts |
| Unapproved code or configuration is deployed | I1–I6 | Branch protection, reviews, artifact verification, deployment controls | Reconcile commits, artifacts, signatures, and running instances |
| Internal records diverge from partner results | I6 | Periodic reconciliation, discrepancy alerts, handling workflow | Inject controlled mismatch and verify alerts/tickets |

Risk assessment should weigh **likelihood, impact, attacker privileges, exploit paths, and existing controls**. A few seconds of drift in a display counter and an unauthorized change of payment recipient carry vastly different priorities.

## 3. Designing Integrity Safeguards

No single technique protects every dimension of integrity. Reliable designs layer controls across inputs, business rules, storage, monitoring, and independent evidence.

### 3.1. Access Control and Approval Workflows

- Authenticate principals before processing; enforce authorization **on the server** for every action, resource, attribute, and state.
- Apply *least privilege* and separation of duties where risk is high: the creator and the approver are distinct principals when required by policy.
- Validate state transitions via a centralized state machine or rule engine; deny undefined transitions by default.
- Bind approvals to the **exact reviewed content**; modifying sensitive fields invalidates prior approvals.
- Never trust client-supplied fields like `approved=true`, `role=admin`, or `price` when the server must decide those values.

Transport encryption and authentication protect part of the data path, but enforcing "who may change which value and when" must still reside in application logic.

### 3.2. Integrity Controls in Databases

Databases support integrity through **PRIMARY KEY, FOREIGN KEY, UNIQUE, CHECK, transactions**, and concurrency controls. However, these must be paired with business rules.

Example order table with a version column:

```sql
CREATE TABLE payment_instruction (
    id UUID PRIMARY KEY,
    amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
    beneficiary VARCHAR(120) NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('CREATED', 'APPROVED', 'EXECUTED', 'REJECTED')),
    version BIGINT NOT NULL DEFAULT 0
);

-- Update only if version and state still match what was read.
UPDATE payment_instruction
SET status = 'APPROVED',
    version = version + 1
WHERE id = :id
  AND version = :expected_version
  AND status = 'CREATED';
```

The application must check the **updated row count**: if 0, the request is stale or the state is no longer valid, and approval must not report success. The update must run within an appropriate transaction, while the server verifies that the approver has authority.

**Optimistic locking** prevents silent version overwrites, but by itself does not prevent authorized abuse, enforce cross-table invariants, or replace idempotency. When an invariant spans multiple rows/tables or multiple services, design transaction boundaries, isolation levels, locks, idempotency mechanisms, and reconciliation accordingly.

### 3.3. Hash, HMAC, and Digital Signatures: Using Each Properly

| Mechanism | What Can It Prove? | Key Limitations to Remember |
|---|---|---|
| **Cryptographic hash** (e.g., SHA-256) | Whether current data matches a known/trusted reference digest | If an attacker can alter **both data and digest**, matching proves nothing trustworthy |
| **HMAC** (e.g., HMAC-SHA-256) | Payload was not altered and was generated by a holder of the shared secret within the trust model | Any holder of the shared key can create the MAC; keys must be protected and rotated |
| **Digital signature** (e.g., Ed25519, ECDSA) | Payload binds to the corresponding signing key; holders of only the public key can verify | Must trust the right key/certificate, protect the private key, and define expiry/revocation rules |
| **TLS/mTLS** | Protects data integrity **over a connection** between verified endpoints | Does not protect data after connection termination or if an authorized endpoint is compromised |
| **Non-cryptographic checksum** (e.g., CRC) | Detects many accidental transmission/storage errors | Does not resist an active attacker recomputing the checksum |

Three questions to answer before choosing a mechanism:

1. Do we need to detect accidental corruption, intentional tampering, or verify **origin**?
2. Who holds the key or reference digest, and could an attacker modify both the data and the verification reference?
3. Does data need binding to **version, transaction, recipient, timestamp, nonce, and usage context** to prevent reuse?

The Java example below creates and verifies an HMAC for a structured transfer message. Instead of ambiguous string concatenation, it encodes explicit field lengths and a fixed field order:

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class TransferIntegrity {
    public record Transfer(String requestId, long amountMinor,
                           String beneficiary) {}

    private static void writeText(DataOutputStream out, String value)
            throws IOException {
        byte[] utf8 = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(utf8.length);
        out.write(utf8);
    }

    // Stable format agreed by both parties; 1 is the format version.
    public static byte[] encode(Transfer transfer) throws IOException {
        var buffer = new ByteArrayOutputStream();
        var out = new DataOutputStream(buffer);
        out.writeInt(1);
        writeText(out, transfer.requestId());
        out.writeLong(transfer.amountMinor());
        writeText(out, transfer.beneficiary());
        out.flush();
        return buffer.toByteArray();
    }

    public static byte[] calculateTag(Transfer transfer, SecretKey key)
            throws IOException, GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);
        return mac.doFinal(encode(transfer));
    }

    public static boolean verify(Transfer transfer, byte[] receivedTag,
                                 SecretKey key)
            throws IOException, GeneralSecurityException {
        byte[] expectedTag = calculateTag(transfer, key);
        return receivedTag != null
                && MessageDigest.isEqual(expectedTag, receivedTag);
    }
}
```

**What this code achieves:** If both parties safeguard the shared secret and use the same encoding format, altering `requestId`, `amountMinor`, or `beneficiary` without the valid key causes verification to fail.

**What this code does not solve:** Negative or invalid business amounts, whether the signer is authorized to request transfers, message replay, key compromise, or expired requests. In production design, fetch keys from a secrets manager/KMS, include key version, expiration, and a nonce or idempotency key; validate them on the server and atomically record processed markers.

When signing JSON or exchanging data across languages/systems, specify formal **canonicalization** rules (number formatting, Unicode normalization, encoding, field ordering, optional fields). Two different representations of the same logical value can produce different hash/HMAC values.

### 3.4. Audit Logs and Evidence Tamper Resistance

To support investigation and prove controls operate, record at least: **request ID, principal, action, target object, authorization decision, timestamp, before/after state, outcome, and correlation ID**. For sensitive fields, store hashes or minimal change metadata instead of dumping full personal data or secrets.

A useful audit record looks like:

```json
{
  "eventId": "evt-000184",
  "requestId": "req-10021",
  "actorId": "approver-07",
  "action": "PAYMENT_APPROVE",
  "resourceId": "payment-102",
  "oldState": "CREATED",
  "newState": "APPROVED",
  "authorizationDecision": "ALLOW",
  "result": "SUCCESS",
  "occurredAt": "2026-11-20T08:30:00Z"
}
```

Systems should forward logs to a store with administrative privileges **separate** from application admin accounts, enforce retention periods, restrict edits/deletes, and monitor for log loss. *Append-only* storage, write-once retention modes, or hash chains anchored externally can add protection. **A self-contained hash chain is insufficient** if an attacker can rewrite both the entire chain and its anchor. Clocks, identities, and access permissions to evidence stores are also trust assumptions that require evaluation.

### 3.5. Software, Configuration, and Deployment Integrity

Payment orders can still be subverted even if the database is secure when the running program itself has been replaced. Therefore, a security assurance program must also control:

- Code changes via pull requests, reviews, branch protection, and automated tests.
- Verification of dependencies, build artifacts, container images, and intended releases.
- Configuration management with approvals, edit restrictions, and change tracking.
- Reconciliation of **source code → build → artifact → deployment** and detection of configuration *drift*.
- Restricted modification access to CI/CD pipelines, artifact repositories, and signing keys; retain test results and deployment records as evidence.

A valid artifact signature only shows the artifact matches a trusted signing key. To trust the artifact's **contents**, you must also evaluate the build process, dependency sources, and pipeline access controls.

## 4. Proving Integrity Through Security Assurance

A statement like "the API implements integrity checks" is merely a **control description**. An assurance program must assemble evidence across design, implementation, and operations.

### 4.1. Traceability Chain from Risk to Evidence

| Component | Example Applied to Transactions |
|---|---|
| **Objective** | No order is executed with an amount or recipient different from what was approved. |
| **Risks** | Client alters payload after approval; internal account abuses privileges; messages are replayed. |
| **Requirements** | Approved content version is bound to the order; only valid roles approve; one order ID causes at most one debit. |
| **Security controls** | Server-side state checks, authorization, transactions, unique constraints, idempotency, reconciliation. |
| **Verification activities** | Code review, unit/integration tests, privilege escalation tests, replay/concurrency tests, DB config review. |
| **Evidence** | Requirement IDs, test cases and execution results, reviewed commit/build, execution logs, reconciliation reports, defect tickets. |
| **Pass criteria** | All defined unauthorized change or duplicate transaction cases are blocked or detected within accepted thresholds. |

In practice, link each requirement to an owner, risk level, system version, verification timestamp, and retrievable evidence. Test evidence from an old build **does not automatically prove** that a newly deployed build preserves the same properties.

### 4.2. Multi-Layered Testing Strategy

**Functional and invariant testing**

- Modify amount or recipient after approval: API must reject and original data remains unchanged.
- Attempt invalid state transition (e.g., `CREATED → EXECUTED`): no transaction executes.
- Attempt negative amounts, out-of-range values, or invalid references: proper constraints reject them.
- Send the same idempotency key multiple times, including under timeout/retry: only one business effect occurs.
- Submit two requests with the same stale version: system handles conflict with no lost updates.

**Security testing**

- Submit requests from under-privileged roles; swap resource IDs to another user's resource.
- Tamper with each field of an HMAC/signed payload; verify the system detects tampering.
- Replay valid messages across sessions, orders, or times; verify context binding.
- Attempt to alter/delete logs using application privileges, support accounts, and limited admin roles.
- Verify deployment gates: unapproved artifacts or misconfigurations cannot be released.

**Operational and recovery testing**

- Inject sample discrepancies into the reconciliation pipeline in a test environment: alerts and handling workflows must trigger.
- Simulate broker disconnections, duplicate deliveries, and out-of-order events.
- Restore data from backups and verify consistency, transaction records, and reconciliation outputs; backup existence does not guarantee accurate recovery.
- Periodically review administrative privileges, retention settings, and log/evidence retrievability.

For penetration testing, define explicit scope and authorization. Tests that could be destructive or create real transactions must use dedicated test environments, accounts, and data.

### 4.3. Requirement – Test – Evidence Matrix

| ID | Requirement / Pass Condition | Test Type | Retained Evidence |
|---|---|---|---|
| INT-01 | Approved orders cannot have sensitive fields modified without re-approval | API + integration | Test ID, request/response, redacted DB state snapshot |
| INT-02 | Only authorized roles may advance state | Authorization test | Permission matrix, allowed/denied test outputs |
| INT-03 | Retries do not create additional successful transactions | Integration + fault injection | Order ID, processing count, idempotency evidence |
| INT-04 | Concurrent updates do not lose valid state | Concurrency test | Parallel scenario, updated row counts, final state |
| INT-05 | Data discrepancies trigger alerts within defined thresholds | Monitoring/reconciliation | Alert rules, run history, sample tickets |
| INT-06 | Logs cannot be silently deleted via application privileges | Access/configuration test | Access policy, deletion attempt logs, inspection results |
| INT-07 | Deployed release traces back to an approved artifact | Pipeline/deployment review | Commit, build, artifact digest, deployment record |

**Good evidence** must link cleanly to the exact requirement, come from a trustworthy source, include timestamp and scope, and allow independent verification. A screenshot saying "test passed" without version ID, scenario, environment, and detailed results is rarely sufficient.

## 5. Continuous Monitoring and Finding Remediation

Integrity can degrade after deployment due to software changes, configuration shifts, privilege changes, data issues, or integration updates. Assurance programs must maintain a continuous loop:

```mermaid
flowchart LR
    A["Define objectives<br/>and invariants"] --> B["Assess risks"]
    B --> C["Design and implement<br/>security controls"]
    C --> D["Test and audit<br/>to collect evidence"]
    D --> E{"Meets criteria?"}
    E -- "No" --> F["Remediate and assess<br/>residual risk"]
    F --> C
    E -- "Yes" --> G["Deploy and<br/>monitor continuously"]
    G --> B
```

Trackable metrics include:

- Count of rejected sensitive-field modifications; frequency of invalid state transitions.
- Count of retries deduplicated by idempotency and suspected duplicate-processing cases.
- Reconciliation discrepancy counts, mismatch magnitude, and time from detection to resolution.
- Percentage of critical transaction flows covered by invariant tests and release-bound evidence.
- Control health checks: log delivery to independent stores, drift checks, access reviews, recovery drills.
- Open audit findings by severity, backlog age, and post-remediation retest results.

**Examples of team-defined measurable targets** (not universal thresholds): "100% of post-approval amount modification tests must be rejected"; "alert within 5 minutes when a reconciliation mismatch occurs"; "every critical finding is assigned an owner and due date." Actual thresholds must reflect risk, system characteristics, and business commitments.

When findings arise, the remediation workflow should specify: **severity → affected data scope → temporary containment → root-cause analysis → fix → regression testing → effectiveness confirmation → risk assessment and evidence updates**. If immediate remediation is not possible, any risk acceptance decision must have an authorized approver, review deadline, and interim mitigations; never treat "ticket closed" as proof the issue is resolved.

## 6. Capstone Scenario: Approved Invoice Modified After Sign-Off

An enterprise system lets accountants create invoices and managers approve them before payout. After an invoice worth **12,000,000 VND** is approved, an employee with record-edit permissions changes the beneficiary while the status remains `APPROVED`. The system uses HTTPS and stores a hash of the PDF file, yet the payout transaction reads the recipient from a mutable table.

**Analysis:**

1. **Assets:** Amount, beneficiary, approval decision, payment status, and change history.
2. **Broken invariant:** The content used for payout no longer matches the content that was approved.
3. **Design root cause:** Approval was not bound to an immutable snapshot/version of payout data; post-approval edits remained possible without invalidating approval.
4. **Why existing controls were insufficient:** HTTPS protects client-server transit; PDF hashing only lets you compare the PDF against a trusted digest. Neither guarantees the mutable beneficiary table used for disbursement matches the approved version.
5. **Remediation:** Store an immutable snapshot/version of the content to approve; bind the approval decision to that snapshot; reset to pending approval if sensitive fields change; re-verify at payout execution time; write audit logs to an independently controlled store.
6. **Completion evidence:** Tests attempting post-approval recipient edits are rejected or force re-approval; disbursement tests verify use of the approved snapshot; review, test, and release records link back to the requirement.

This scenario shows that a system can "use encryption" and "have checksums" yet fail business integrity. Assurance rests on **the relationship among data, approval decisions, and final execution**.

## 7. Practical Exercise

An API consumes limit-update events with fields `eventId`, `accountId`, `newLimit`, and `approvedBy`. The message broker may redeliver events multiple times, and services may receive events out of order.

Draft a brief design covering:

1. Three invariants covering approval authority, version ordering, and duplicate processing.
2. Two trust boundaries to inspect and how to protect messages across them.
3. At least four test cases, covering payload tampering, forged approver, replay, and out-of-order delivery.
4. Artifacts you would collect for the next audit.

**Self-check hints:** A sound design binds a signature/MAC or source verification to *order content and context*, verifies approver authority at a trusted boundary, uses `eventId` for deduplication, uses version/sequence numbers to reject stale events, and stores logs where the same actor cannot easily tamper with them. Relying solely on "messages travel over TLS" or "`approvedBy` is in the payload" leaves significant gaps.

## 8. Key Takeaways for Assessing Integrity

- Start from **what must be true for the business**, then select hashes, HMACs, signatures, database constraints, or controls accordingly.
- Identify who can alter **source data as well as verification evidence**; digests stored alongside mutable data may offer no trustworthy anchor.
- Protect the full lifecycle: creation, approval, transmission, processing, storage, deployment, logging, reconciliation, and recovery.
- Test for **unauthorized** changes, **accidental** errors, **concurrent** updates, **duplicate/stale** events, and log tampering.
- Link every requirement to **controls, tests, pass criteria, evidence, and accountable owners**.
- Treat security assurance as continuous: detect deviations, remediate, re-verify, and update risk assessments after every significant change.
