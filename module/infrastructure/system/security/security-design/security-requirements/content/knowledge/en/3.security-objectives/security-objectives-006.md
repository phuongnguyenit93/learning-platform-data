# Non-repudiation

## 1. What is the non-repudiation objective?

Suppose a user approves a payment order. Later a dispute arises: "I never approved it", "I approved a different amount", or "The system changed the beneficiary after I confirmed."

A record stating "payment approved" is insufficient to resolve these questions. You need to know:

- Which principal is bound to the action?
- Which exact content did the action apply to?
- How was the evidence generated and protected?
- Can the evidence still be verified after the login session has expired?
- Which assumptions limit the conclusion?

**Non-repudiation** is the objective of creating and maintaining evidence so that a party cannot deny an action or message without being confronted by verifiable evidence.

In security design, this objective must be translated into requirements for **principal attribution, content binding, evidence protection, and verifiability**. Do not write an absolute requirement like "users can never repudiate."

Technical evidence can support evaluating a dispute, but does not by itself prove every aspect of human intent or determine how a competent authority will judge it. Compromised accounts, leaked keys, controlled devices, or untrustworthy identity-binding processes can all weaken conclusions.

This lesson belongs to the **Security Objectives** chapter and uses a hypothetical scenario of payment approval in a multi-tenant system. Illustrative requirements and thresholds must be adjusted to real assets, threat models, and obligations.

## 2. Distinguishing from related security objectives

| Concept | Key question | Limitations when used as non-repudiation evidence |
| --- | --- | --- |
| Authentication | How is the interacting principal identified? | Logging in does not by itself prove agreement to specific transaction content |
| Authorization | Is the principal permitted to perform this action on this object? | Having approval permission does not prove actual approval occurred |
| Integrity | Was content altered outside permitted conditions? | Detecting changes does not by itself identify who created the content |
| Traceability and accountability | Can activity be traced to a principal and context? | Records might be self-generated, editable by one party, or lack decision content |
| Non-repudiation | What evidence exists to counter denial of principal, content, or action? | Value depends on evidence origin, key management, identity, and process |
| Confidentiality | Can unauthorized parties read the data? | Encrypting data does not by itself prove who agreed to that data |

The objectives complement each other. Signatures can support integrity and origin attribution, but do not replace authorization. Logging supports investigation, but does not automatically achieve every level of non-repudiation assurance.

### 2.1. Not every system needs the same assurance level

An operation changing UI colors may only need operational logs. A disbursement decision, changing a beneficiary, or approving critical documents may require stronger evidence.

Decisions needed:

- Which disputes must be resolved?
- Which parties might deny or manipulate evidence?
- Who will verify the evidence?
- For how long and under what conditions must it remain verifiable?
- What is the loss if it cannot be proved?

The required assurance level must come from risk and obligations, not merely from having a signature library available.

### 2.2. Different types of evidence

Evidence may be needed for:

- **Origin:** which party created or sent a message.
- **Approval:** which principal confirmed specific content and an action.
- **Receipt:** what content the recipient or receiving system accepted.
- **Delivery:** that content was delivered to a point or party under defined delivery conditions.

Do not use a sender's signature to conclude the recipient read the content. A server receipt may prove the server acknowledged receipt, yet does not prove an individual viewed or understood the message.

Each type of evidence must accurately describe what it confirms.

## 3. Setting objectives by threat model

### 3.1. Illustrative context

A tenant is a customer organization with its own data and permissions. Within each tenant:

- Requesters create payment orders.
- Approvers have permission to approve per policy.
- The application records the decision and may advance the order to execution.
- Audit/reviewers need to verify the decision later.

Critical assets include order content, approval permissions, identities, signing keys, decision state, and evidence records.

### 3.2. Scenarios to consider

| ID | Scenario | Gap needing protection |
| --- | --- | --- |
| R-NR-01 | User denies having approved | Binding between principal and action |
| R-NR-02 | User claims amount or beneficiary was altered | Binding between evidence and exact content |
| R-NR-03 | Administrator edits logs to blame someone else | Integrity and independent verifiability of evidence |
| R-NR-04 | Attacker replays an old approval | Uniqueness, versioning, and usage conditions |
| R-NR-05 | Key or account is compromised | Attribution limits and incident response procedures |
| R-NR-06 | After restore, approved state remains while evidence is lost | Completeness and consistency of records |
| R-NR-07 | Certificate expiration or key rotation breaks verification of old records | Verifiability throughout the retention period |

If the threat model includes malicious administrators, a log table where the same administrator can alter both content and hash values has different limitations than evidence protected by an independent administrative domain.

Appropriate controls cannot be chosen without clearly stating who is trusted and who has the ability to manipulate each part.

### 3.3. Assumptions that must be documented

Examples:

- By what process is an identity bound to a key or account?
- Is the private key managed by the user, device, organization, or server?
- Who is authorized to request that the system sign?
- Which public key sources do verifiers trust?
- What role do clocks or time services play?
- Which content does the user see before confirming?
- Can evidence still be used if the original account or service no longer exists?

Unverified assumptions must be documented. Do not turn an assumption about who holds a key into a proven fact.

## 4. What must an evidence record bind?

The objective is to prevent evidence of action A from being used to explain action B or a different content version.

### 4.1. Approval content must be sufficiently specific

An illustrative message:

```json
{
  "schemaVersion": "1",
  "purpose": "payment-approval",
  "tenantId": "tenant-example",
  "paymentId": "payment-example",
  "paymentVersion": 7,
  "action": "APPROVE",
  "amountMinor": 1250000,
  "currency": "VND",
  "beneficiaryRef": "beneficiary-example",
  "approvalRequestId": "approval-request-example",
  "challengeId": "challenge-example",
  "policyVersion": "approval-policy-example"
}
```

This is only a content sample, not a ready-to-use standard format.

Roles of the fields:

- `purpose` and `action` constrain the message's meaning.
- `tenantId`, `paymentId`, and `paymentVersion` bind exact scope, object, and version.
- Amount, currency, and beneficiary bind business content.
- Request ID and challenge distinguish confirmation attempts and prevent workflow reuse.
- Policy version supports explaining conditions applied at that time.

If `beneficiaryRef` points to a mutable object, signing only the reference ID may be insufficient. Bind to the beneficiary version or content that was displayed and approved.

### 4.2. The exact data being signed must be defined

Two visually identical representations can differ in bytes. A monetary value can also be interpreted differently without units or formatting rules.

Specify:

- Which source data is used and deterministic packaging rules.
- Character encoding rules, numeric types, and mandatory fields.
- Handling of extra, missing, duplicate, or unrecognized fields.
- How attachments or long contents are linked.
- Permitted algorithms and parameters per trust configuration.

If using JSON or a format with multiple equivalent representations, choose a suitable serialization or canonicalization mechanism. Do not assume every library automatically produces the same byte sequence.

Do not invent cryptographic algorithms. Use appropriate mechanisms and libraries, and clearly specify content and verification policies for which the system is accountable.

### 4.3. Evidence is more than just a signature

Depending on assurance level, a record may include:

| Component | Purpose |
| --- | --- |
| Exact approved content | Know which data the action applies to |
| Signature and formatting metadata | Verify cryptographic binding |
| Key-to-principal binding | Explain whom the key belongs to or is used on behalf of |
| Permission and policy context | Know under what conditions the action was authorized |
| Request and object identifiers | Link the record to business state |
| System receipt | Know what the system confirmed receiving or completing |
| Suitable time evidence | Help establish when data existed or when the event was recorded |
| Long-term verification data | Enable policy-compliant verification after key rotation or session end |

It is unnecessary to collect every conceivable piece of data. Retain enough to verify the objective while minimizing unnecessary personal data and secrets.

## 5. Selecting evidence mechanisms and understanding limits

### 5.1. Hash values do not by themselves prove who created them

Hash values help compare content when a trustworthy expected value exists. If someone can alter content and simultaneously alter the hash stored in the same place, hashing alone does not detect that alteration.

A hash value also does not automatically bind data to a user. "Having a hash" is not yet non-repudiation evidence regarding a principal.

### 5.2. HMACs have limits when multiple parties share the secret

HMACs can support message authentication and integrity in a shared-secret model. However, parties capable of computing the same HMAC cannot easily prove to an independent third party that only one specific party created the message.

Therefore, do not assume an HMAC between an application and a partner provides the same attribution capability as signatures using separately managed private keys.

HMACs can still suit defined communication-protection goals. What must be avoided is drawing conclusions exceeding the key-holding model.

### 5.3. Digital signatures support evidence, but do not prove everything alone

Digital signatures enable algorithmically verifying relationships among data, signature, and public key. Attributability to a principal further depends on:

- How identity is established and bound to the key.
- Protection and usage restrictions on the private key.
- Content confirmation workflows.
- Evidence of timing, key status, and incidents.
- Trust configuration of the verifier.

Anyone able to use the private key outside controls can weaken arguments about who acted. Thus, the statement "a valid signature definitively proves that individual acted voluntarily" is too strong.

### 5.4. What does a server signature confirm?

If the application signs a receipt with a server key, the receipt can prove the application or operating organization issued that confirmation, under key and process assumptions.

It does not automatically turn into the user's personal signature. If the server can itself generate both request data and signature, the model still relies on trusting the server regarding who initiated the request.

Distinguish:

- Users signing content using mechanisms bound to their own keys.
- Organizations signing on behalf of users per a defined workflow.
- Servers signing confirmations that they observed a request from a session.

These three models serve different assurance levels and must be described accurately.

### 5.5. TLS and MFA do not replace transaction evidence

TLS protects a transport channel per its model. It does not automatically provide a durable record producible later to prove exactly which content a user approved.

MFA strengthens authentication protection. If a user completes MFA to log in and the application then creates a different transaction itself, logging in does not automatically prove agreement to that transaction.

For sensitive actions, bind the confirmation step to specific content and clearly describe which mechanism provides the evidence.

## 6. Designing an approval flow with evidence

The flow below illustrates a model with signed evidence for approval content. Key storage and signing mechanisms must be selected according to required assurance levels.

```mermaid
sequenceDiagram
    actor U as Approver
    participant A as Application
    participant S as Signing mechanism
    participant E as Evidence store
    participant D as Business state

    U->>A: Request to view order pending approval
    A->>A: Check identity, permissions, and version
    A-->>U: Approval content and confirmation prompt
    U->>S: Confirm content per workflow
    S-->>A: Bound content and signed evidence
    A->>A: Verify evidence, permissions, and current state
    A->>E: Persist record via designed consistency mechanism
    A->>D: Record decision linked to evidence record
    A-->>U: Receipt reflecting actual outcome
```

The diagram is a logical flow. It does not assume two stores can participate in a single technical transaction. Practical design must address consistency and failure points between steps.

### 6.1. Displaying and confirming the exact content

Approvers must be shown decision factors such as action, amount, currency, beneficiary, and related objects.

Displayed content must bind to signed or confirmed content. If the UI displays one order while the signing component processes another, a cryptographically valid signature still fails to resolve disputes over presented content.

Trustworthiness of the device, UI, and path to the signing component is part of the threat model. A generic "confirm" prompt does not by itself generate evidence of agreement to transaction details.

### 6.2. Re-verifying before creating side effects

Between viewing and submitting evidence, content or permissions may have changed.

The server must check:

- Evidence applies to the exact tenant, action, object, and version.
- The principal linked to the evidence meets identity requirements.
- Current approval permissions and business state allow the action.
- Challenge or confirmation request remains valid per policy.
- Evidence has not already been used to create an impermissible duplicate side effect.
- No content changes occurred after the bound step.

Signatures do not inherently prevent replay. Unique identifiers in the payload are useful only when the system checks and persists usage state appropriately, including under concurrent requests or retries.

### 6.3. Binding business state to evidence

An "approved" state must trace to a corresponding evidence record. An approval record must also indicate whether the system received, applied, or rejected the action.

Avoid:

- Business confirmed successful while evidence has not yet been durably saved.
- Holding a valid signature when the system never applied the decision, then later interpreting that signature as proof the transaction completed.
- Resending a request creating another approval or payment.
- Restoring data keeping only one side of the link.

Intermediate states such as "received, verifying" or a consistent persistence mechanism between changes and records may be needed. Receipts must report accurate state, not calling an acceptance step a completed payment transaction.

## 7. Translating objectives into concrete requirements

The requirements below are structural templates to apply to the example. They need obligation sources, owners, environments, and concrete policies added in a real project.

### 7.1. SR-NR-01 — Binding decision content

For payment approvals, evidence must bind at minimum the action, tenant, order ID and version, amount, currency, version-identified beneficiary, and approval request ID.

If decision content changes, the application must not use evidence from an older version to approve a newer version.

**Acceptance criteria:**

- Evidence matching exact content is processed according to valid permissions and state.
- Altering individual decision fields causes old evidence to no longer be accepted for new content.
- One piece of evidence cannot be used for another tenant, order, or action.
- Missing fields or non-conforming data representations are handled per defined rules.

### 7.2. SR-NR-02 — Attribution under the identity and key model

The application must only accept evidence when the signing principal or role is identified per the chosen model, verified via approved mechanisms and trust anchors, and business permissions are checked independently.

Public keys or certificates attached to messages must not automatically become trustworthy merely because the signature matches that key itself.

**Acceptance criteria:**

- Untrusted key sources are rejected.
- Self-asserting a different signer ID cannot change the attributed principal.
- A valid key belonging to an unauthorized principal cannot create an approval.
- Delegated signing models, if present, accurately reflect the authorizing party and scope.
- Records allow explaining why the key was bound to the principal in that context.

### 7.3. SR-NR-03 — Preventing improper reuse

The application must not create additional business side effects from resending the same request or approval evidence. Old evidence must not apply to new content versions.

**Acceptance criteria:**

- Resending the same request returns a consistent result or is rejected per contract.
- Concurrent requests do not create duplicate side effects.
- Evidence of a view action cannot be used as approval evidence.
- Expired challenges cannot produce new decisions per applicable policy.

This is a supporting control so evidence is not placed in the wrong context. It does not replace checking signatures or permissions.

### 7.4. SR-NR-04 — Durable persistence and consistent linking

The application must not confirm approval completion unless durable persistence conditions for the evidence record and linkage to business state are satisfied per the approved design.

Design must state recovery methods when failures occur between persisting evidence and recording the decision.

**Acceptance criteria:**

- Inject faults at critical points to verify no success state exists lacking mandatory records.
- Received-but-unapplied records are not interpreted as completed decisions.
- Retries do not create duplicate side effects.
- Records can be reconciled against business data and inconsistencies detected.

### 7.5. SR-NR-05 — Protection and verification throughout retention

During policy-defined retention periods, records must suffice for authorized parties to verify content, attributed principal per trust model, and processing outcome. Alterations or missing components affecting conclusions must be detected or reported as insufficient evidence.

Signed content must not be silently overwritten. If corrections are needed, a new linked record must be created while preserving history per policy.

**Acceptance criteria:**

- Modifying content, swapping signatures, swapping records, or omitting mandatory components never yields a valid conclusion.
- After key rotation or account closure, old records remain verifiable per stated policy.
- Results distinguish valid, invalid, and insufficient evidence.
- Evidence is restored alongside related data per recovery requirements.

If specific durations are required, state the source and rationale for selection. Do not assume all evidence types must be retained indefinitely.

### 7.6. Quantitative requirements must state what is measured

Limits may be needed for:

- How long a confirmation request remains usable.
- Time to detect and stop accepting revoked keys.
- Latency to durably persist or retrieve records.
- Evidence retention duration.
- RPO/RTO of evidence stores and business data.

Each quantity needs measurement boundaries, scope, failure conditions, and verification methods.

For example, "retrieve records within 30 seconds" lacks record size, load, start/end checkpoints, and error-handling rules. Performance requirements must not allow skipping verification or concluding validity with missing data just to meet timing targets.

## 8. Key and identity management determines attribution strength

### 8.1. Who truly controls the key?

If a user's private key is stored by the server in a form application administrators can use arbitrarily, the claim "only the user can sign" must be re-evaluated.

A hardware key-protection device or key management service can reduce key extraction risk, yet still requires controlling who may request signing and what content may be signed. Protecting keys from copying does not prevent unauthorized key use through an authorized interface.

Specify:

- How keys are generated, provisioned, and bound to identities.
- Permission to trigger signing operations.
- Confirmation conditions tied to specific content.
- Separation of administrative and approval duties where required.
- Revocation, key rotation, and response when key compromise is suspected.
- Authorization evidence when a service signs on behalf of a party.

Do not place private keys, passwords, or verification codes into evidence records or logs.

### 8.2. Shared accounts weaken accountability

If multiple people share one account and one key, the system can only bind actions to that account or organization, lacking grounds to distinguish individuals.

If the objective is individual attribution, requirements must include suitable identification and corresponding usage processes. This gap cannot be fully compensated by adding a client-asserted "operator name" field.

### 8.3. A compromised key does not give every record the same conclusion

When key compromise is detected, define the suspected scope and collect relevant evidence. Do not automatically conclude all historical signatures are forged, nor assume all signatures prior to discovery are trustworthy.

Discovery time may lag compromise time. If the compromise point cannot be determined, uncertainty must be reflected in conclusions.

Preserving state and data needed for point-in-time evaluation is important, yet conclusions still depend on the trust model and evidence quality.

## 9. Time, certificates, and long-term verifiability

### 9.1. Self-asserted signer time has limits

A `signedAt` field inside signed content proves the key signed that value as well. It does not by itself prove the clock was accurate or that the signature was actually created at the declared time.

Similarly, timestamps in application logs depend on clock sources and log protection.

Clarify whether using:

- Principal-asserted time.
- Server-received time.
- Time attested by a trusted source.
- Ordering or progression points of an event log.

These time types do not automatically substitute for one another.

### 9.2. What do timestamps support?

A trusted timestamping service can provide evidence that data or a content digest existed no later than the time attested by the service, under applicable mechanisms and assumptions.

It does not by itself prove content is business-valid, that the user read the content, or that the key was never compromised before that time.

Time evidence must also be verified via trusted sources and retain components needed for evaluation time.

### 9.3. Current expiration does not automatically decide old records' validity

A certificate expired today does not automatically mean historical signatures are unverifiable or definitely invalid.

Historical evaluation may need:

- Public keys and suitable trust chains.
- Applicable verification policies.
- Sufficiently trustworthy time evidence.
- Relevant status or revocation information.
- Exact content that was signed.
- Incident data and known limitations.

Do not assume an online check to a current status source will always adequately answer questions about the past.

### 9.4. Long-term retention is a separate engineering problem

Over long retention periods, algorithms, formats, libraries, key sources, or services can change. A plan is needed to preserve readability and verifiability, retain trust anchors, and re-evaluate when protection mechanisms weaken.

Do not alter original signed content merely to convert formats. Preserving originals and creating supplemental records or renewed protection mechanisms per defined procedures may be required.

A plan to "keep signature files" without keeping content and verification info may be insufficient for long-term goals.

## 10. Logging, storage, and recovery supporting non-repudiation

### 10.1. Operational logs and evidence records have different roles

Operational logs help diagnose issues and correlate events. Evidence records must preserve components satisfying defined verification objectives.

Record IDs can link from logs to evidence storage instead of copying all sensitive contents into every observability system.

| Data | Appropriate storage location per design | Notes |
| --- | --- | --- |
| Request ID and record ID | Logs and evidence store | Must be correlatable without themselves granting access |
| Approved content | Evidence store with appropriate retrieval permissions | Preserves exact bound data |
| Signature and verification data | Evidence store | Ensures sufficient verification context |
| Business processing outcomes | Business data and linked records | Distinguish receipt, acceptance, and completion |
| Private keys and auth secrets | Appropriate secret or key management system | Never place into logs or exported inspection bundles |

If only hashes are kept without being able to produce original content or a trustworthy equivalent representation, verifiers may not know exactly what was approved. Conversely, keeping original content everywhere increases exposure risk. Storage locations and retrieval permissions must be designed intentionally.

### 10.2. Protecting against alteration and deletion per threat model

Measures may include restricted write permissions, separation of duties, append-only storage, cryptographic integrity protection, reconciliation, and copies in a different administrative domain.

Each measure has limits:

- Append-only modes must be evaluated alongside admin privileges capable of changing configs or deleting storage.
- Hash chains require a trustworthy anchor; if the entire chain and reference points can be replaced, detection capability drops.
- Encryption supports confidentiality but does not automatically prevent deletion.
- A signature on a record does not automatically ensure the record remains available.

Do not default to blockchain or a specific storage technology. Choose measures according to who can manipulate evidence and the required verification level.

### 10.3. Recovery must preserve evidence–business relationships

Backups must cover required components, not only the "approved" state.

Recovery drills should check:

1. Are records and exact contents readable?
2. Are verification data and trust anchors sufficient?
3. Can data be decrypted under appropriate permissions?
4. Are business states lacking evidence or unapplied records detected?
5. Are replay-prevention states and necessary revocation info restored?
6. Are duplicate side effects avoided when resuming processing?

If business stores and evidence stores have different recovery points, reconciliation rules are needed before reopening relevant functions.

Fast recovery time does not compensate for losing evidence that objectives require retaining.

### 10.4. Retention must balance evidence and data obligations

Approval content may contain personal data or financial info. Retention requirements must state purpose, duration per applicable source, authorized retrievers, and end-of-retention handling.

You cannot both delete components mandatory for verification and claim all records still verify completely, unless an alternative design evaluated for that objective exists.

If retention and deletion requirements conflict, clarify with obligation owners; do not resolve by arbitrarily retaining forever or arbitrarily deleting evidence.

## 11. Verifying objectives with multiple types of evidence

### 11.1. Illustrative test matrix

| Scenario | Outcome to observe |
| --- | --- |
| Content, principal, permissions, and state all valid | Decision processed and linked to the right record |
| Altering amount, currency, or beneficiary | Old evidence rejected for new content |
| Altering tenant, order ID, or version | No side effect on other objects |
| Replacing public key with sender-chosen key | Cannot bypass trust-source policy |
| Signature matches, yet principal lacks permission | No business approval occurs |
| Resending or concurrently sending same evidence | No duplicate side effect created |
| Evidence store fails at sensitive point | Does not report completion contrary to durable persistence conditions |
| Missing original content or mandatory verification data | Does not conclude full validity; states missing components |
| Rotating keys then verifying old records | Handled per historical policy without losing identity linkage |
| Restoring from backup | Records verifiable and states reconcilable |
| Evidence data or index tampered with | Inconsistency detected within designed control scope |
| Time service or key status unavailable | Classified per requirements, never skipping mandatory steps |

These are verification directions, not existing evidence for a real system.

### 11.2. Separating three verification questions

A verification workflow should distinguish:

1. **Cryptographic check:** does content match the signature for the used key?
2. **Trust and attribution check:** on what basis is the key accepted, which principal is it bound to, and in what time context?
3. **Business check:** is the evidence applied with the right permissions, right version, and right state?

A mathematically matching signature may still be rejected under trust policies. Valid origin evidence may still be insufficient to execute business actions.

Verification outcomes should state reasons and distinguish at least:

- Meets verification conditions within scope.
- Does not meet verification conditions.
- Insufficient information to conclude.

Do not conflate status-source access failures with concluding a forged signature. Nor treat inability to reach needed data as grounds to wave through.

### 11.3. Do not test only signatures

Design reviews must inspect key management, identity mapping, signing trigger permissions, displayed content, and administrative paths.

Integration tests must inspect failure, reuse, and content-modification behaviors. Recovery drills must inspect completeness and consistency of evidence.

A single "sign then verify succeeds" test checks only a tiny fraction. It does not prove users saw the right content, keys are well managed, or administrators cannot forge records under the threat model.

### 11.4. What does verification by another party mean?

If the objective demands verification by an independent party, specify what that party receives and which sources it trusts.

An exported record bundle may need content, signature, verification metadata, receipts, object links, and applicable policies. Verification tools should not merely ask the same server "is this record valid?" and repeat its answer if the threat model includes that server manipulating evidence.

The degree of independence must be concretely described. Not every system needs the same verification method, yet the system must satisfy the exact level it claims.

## 12. Common confusions

| Statement | Gap or error | How to clarify |
| --- | --- | --- |
| "Having logs means non-repudiation" | Unclear who can create/edit logs and what content logs bind | Specify origin, integrity, content, and verifiability |
| "Having a hash proves who approved" | Hashes do not automatically bind principals | Add attribution model and appropriate evidence |
| "HMAC proves sender to any third party" | Parties sharing the secret can create the message | State limits of shared-key models |
| "Valid signature guarantees the right person signed voluntarily" | Ignores key compromise, devices, and confirmation workflows | State assumptions and limits of conclusions |
| "Server signs on behalf so user cannot deny" | May only prove the server issued a confirmation | Accurately describe the signer and what is confirmed |
| "MFA login equals consent to all subsequent transactions" | Does not bind specific content | Design content-bound confirmation steps |
| "Timestamp in JSON guarantees accurate time" | Self-asserted time may be untrustworthy | State time sources and evidence types |
| "Certificate expired today invalidates all old records" | Confuses current checks with historical evaluation | Use point-in-time verification policies and data |
| "Signatures inherently prevent replay" | Valid evidence can be reused | Check identifiers, versions, and usage state |
| "Immutable storage is enough" | Fails to solve identity, content, and availability | Connect the full chain of evidence |

## 13. Choosing assurance levels and managing residual risk

Non-repudiation can require extra confirmation steps, key management, data retention, and verification tools. Investment must match dispute impact.

It can be analyzed in sequence:

1. Identify actions and disputes to resolve.
2. Identify parties capable of forging or altering evidence.
3. Choose attribution level: session, account, organization, or individual under a specific model.
4. Choose content-binding and key-protection mechanisms.
5. Define retention duration and degree of independent verification.
6. Verify feasibility, confirmation experience, and failure behavior.
7. Document residual risks and the authorized decision-maker.

For example, if a system keeps only application-signed logs, it can provide organizational evidence recording operations from an account. Do not present that same evidence as a guarantee that only an individual using an independent private key could have created the approval.

A well-designed control still has limits: compromised user devices, flawed identity-provisioning processes, or collusion among roles may lie outside achieved protection. State limits and handling decisions rather than turning them into absolute guarantees.

If mandatory requirements are unmet, record status as failing or insufficient evidence. An exception decision does not alter technical outcomes.

## 14. Practice exercises

### Exercise 1: What can logs say?

The application logs: "Account U approved order P at T." Administrators have permission to edit the log table and payment state.

Can non-repudiation against a malicious administrator be concluded?

**Hint:** insufficient. An evidence model capable of detecting or restricting corresponding manipulation, content binding, and attribution basis is needed. A single log line controlled by the same party does not meet that claim.

### Exercise 2: Valid signature but altered content

A user signs amount 1,000,000 VND for beneficiary A. Later the system modifies the beneficiary in the referenced object while keeping the same transaction ID.

Does the signature still suffice to prove approval for the new beneficiary?

**Hint:** no. The approved beneficiary content or version must be bound. A mutable reference can break linkage to the exact content.

### Exercise 3: Signed evidence and business outcome

The server receives a valid signature but fails before recording the decision. Another department uses that signature to conclude the payment completed.

**Hint:** the conclusion exceeds the evidence. Approval signature, receipt acknowledgement, and payment completion evidence are distinct events. Records must distinguish and link them.

### Exercise 4: Choosing conclusions upon key compromise

A key is discovered compromised today. A record has a self-asserted timestamp from last week without additional trustworthy time basis.

Can it be assumed the record was created prior to key compromise?

**Hint:** no. Discovery time is not necessarily compromise time, and self-asserted time does not prove actual creation time. Additional data is needed and the conclusion may be insufficient evidence.

## 15. Questions before finalizing non-repudiation requirements

- Do we need to prove origin, approval, receipt, or completion?
- At what level does evidence bind to principals, and who manages keys?
- Are exact content, version, action, and tenant bound?
- Is the confirmer shown the exact content requiring approval?
- Is evidence verification separated from business permission checks?
- Does the system prevent improper reuse and duplicate side effects?
- Does business state always meaningfully link to evidence records?
- What does time evidence confirm and what does it not confirm?
- What remains verifiable after key rotation, expiration, incidents, and recovery?
- Do conclusions accurately reflect missing data and trust-model limits?

The non-repudiation objective becomes implementable when the system clearly defines what must be proved, produces evidence binding the right principal and content, protects evidence throughout its retention lifecycle, and provides verification methods alongside conclusion limits.
