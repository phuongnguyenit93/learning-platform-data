# Non-Repudiation

## Learning Objectives

After completing this lesson, you will be able to:

- Explain **non-repudiation** and distinguish it from authentication, integrity, confidentiality, accountability, and auditability.
- Identify who could deny what in a transaction: request creation, approval, sending, receipt, or execution.
- Design mechanisms to generate and preserve evidence based on digital signatures, identity, timestamps, transaction content, and verifiable logs.
- Recognize the limitations of digital signatures, MACs, TLS, logs, timestamps, and digital certificates; avoid concluding beyond what the evidence supports.
- Translate non-repudiation goals into measurable requirements, security controls, test cases, assessment records, and continuous remediation workflows.

## 1. What Is Non-Repudiation?

**Non-repudiation** is a security objective aimed at providing **verifiable evidence** of an action or event so that a party cannot credibly deny having performed it in the event of a dispute. Two common forms are:

- **Non-repudiation of origin:** provides evidence showing that an identified entity originated or approved a message or transaction.
- **Non-repudiation of receipt:** provides evidence showing that the receiving party received content or confirmed receipt of an identified message or transaction.

In practice, specify precisely **which event** is being proven. "The system sent the request" differs from "the receiver acknowledged it"; "the user logged in" differs from "the user approved a 100 million VND transfer." You cannot infer reading, understanding, or agreement solely from an intermediary system's "delivered successfully" status.

> Non-repudiation does not mean someone is **physically prevented from making a denial**, nor does it guarantee an absolute legal outcome. It increases verifiability and accountability using appropriate evidence, within a defined trust model and scope.

In the **SECURITY_SECURITY_ASSURANCE** module, non-repudiation is a **security objective evaluated through evidence**. To conclude the objective is satisfied, engineering and operations teams must link risks, requirements, controls, test results, audits, and finding remediation—rather than merely confirming the system has a signing feature.

### Real-World Example

An enterprise operates a payment limit change approval system. When a dispute arises, stakeholders may ask:

1. **Who** initiated and approved the change?
2. What exact **limit, target account, and conditions** were in the request?
3. **When** did the event occur, and under which policy was it approved?
4. Can we prove the approved content **was not altered** afterward?
5. Can the evidence be **independently verified** after a period of time?

A log entry saying "User alice clicked Approve" does not fully answer these questions: you must verify identity, the exact content approved, the event sequence, log trustworthiness, and whether someone else could have used Alice's session or key.

## 2. Distinguishing Non-Repudiation from Related Security Properties

| Property | Core Question | Verification Example | Why Insufficient for Non-Repudiation Alone? |
| --- | --- | --- | --- |
| **Confidentiality** | Who may read the information? | Encrypted data, restricted access rights | Does not show who approved a transaction. |
| **Integrity** | Was content modified? | Comparing hashes or verifying signatures | A standalone hash does not bind content to a specific person. |
| **Authentication** | Which entity is participating in the session? | Multi-factor login | Having logged in does not prove approval of **specific content**. |
| **Authenticity** | Did the message come from the declared source? | Verifying a signature or message auth mechanism | Still needs key governance, identity, timing, context, and dispute readiness. |
| **Accountability** | Who is responsible for which activity? | Audit trails, ownership, and authorization | Recording an actor does not prove logs cannot be altered or forged. |
| **Non-repudiation** | Is evidence strong enough to verify an action or receipt? | Signature on content, identity proof, timestamps, chain of custody | This is a **composite objective**; persuasiveness depends on the entire evidence system. |

**Cryptographic distinction example:** a *Message Authentication Code* (MAC) based on a shared secret key can detect tampering and authenticate origin among parties holding the key. However, because **both parties can generate the MAC**, one party generally cannot use a MAC alone to prove to a third party that only the other party created the message. Asymmetric digital signatures support third-party verification much better, yet still depend on establishing which principal holds the private key.

## 3. Components That Build Non-Repudiation Evidence

An effective mechanism layers multiple components rather than relying on a single signature file.

| Component | Role | Evaluation Question |
| --- | --- | --- |
| **Principal identification** | Links an account, organization, or individual to an action | How was identity verified? Are there shared accounts, delegation, or machine identities? |
| **Content binding** | Binds evidence to the exact target, value, and approved terms | Does the signature cover amount, recipient, currency, action, version, and transaction ID? |
| **Cryptographic evidence** | Detects tampering and verifies the matching key generated the signature | Are algorithms sound? Are keys protected? Can it be independently verified? |
| **Trustworthy timing** | Helps determine sequence, validity, and certificate status at event time | Is time self-reported by client, recorded by server, or attested by a trusted service? |
| **Business context** | Demonstrates signing ties to an intentional decision | Did the approver see the right content and explicitly confirm the action? |
| **Key/certificate lifecycle** | Links public keys to principals and controls signing | Who issues and manages keys? Are there revocations, expirations, or suspected leaks? |
| **Retention and retrieval** | Preserves verifiable evidence for the required period | Who can write/edit/delete, and are integrity, access history, and retention enforced? |
| **Independent verification** | Enables an assessor or external system to verify | Are raw inputs, algorithms, public keys/certs, outcomes, and verification conditions available? |

For example, a **delivery receipt** is meaningful only if the record captures **which party received, what exact item was received, at what time, and via what confirmation mechanism**. An API returning HTTP 200 merely shows the app processed a request at one stage; it does not prove the recipient confirmed receipt of the exact content.

## 4. How Digital Signatures Support Non-Repudiation

In asymmetric digital signatures, a principal uses a **private key** to sign the bytes representing content; a verifier uses the corresponding **public key** to check the signature. If the content changes, verification must fail for that signature and key. Real systems must also verify that the public key binds to the **right principal** under a trust policy.

```mermaid
flowchart LR
    A["Approver views content"] --> B["Canonicalize transaction data"]
    B --> C["Sign with protected private key"]
    C --> D["Store message + signature + metadata"]
    D --> E["Verifier retrieves evidence"]
    E --> F["Check signature and identity binding"]
    F --> G["Evaluate timing, key status, and context"]
```

### Conditions for a Signature to Be Meaningful

1. **Exact approved bytes:** define a clear, stable message format to sign. With JSON, logically equivalent payloads can have different byte sequences; specify *canonicalization* rules or a deterministic serialization format.
2. **No business ambiguity:** include action type (e.g., "APPROVE_LIMIT_CHANGE"), unique transaction ID, schema version, amount, currency, target recipient, conditions, and system scope to prevent cross-context reuse.
3. **Governed private keys:** restrict usage rights, log signing operations, support rotation/revocation, and—for high-risk transactions—consider dedicated signing devices or key systems like HSMs or hardware-backed keys.
4. **Identity binding:** verify public keys/certificates against the trust chain, identity, intended usage, validity period, and status per policy at the relevant time. A certificate does not prove the owner personally signed if the key was stolen or shared.
5. **Intent confirmation in workflow:** display content clearly to the user and require an intentional approval step; retain evidence of that confirmation. This is a workflow concern not solved by signing algorithms alone.
6. **Future verifiability:** store the original message/signed bytes, signature, algorithm, certificate or key ID, verification status, and required timing evidence.

### Java Example: Signing and Verifying Content with RSA-PSS

This example uses the Java Security API with RSA-PSS and SHA-256. Keys are generated in memory **solely to illustrate cryptographic mechanics**; this example does not verify real identities, manage production keys, or provide full non-repudiation on its own.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.PSSParameterSpec;
import java.util.Base64;

public class SignatureEvidenceExample {
    private static final PSSParameterSpec PSS = new PSSParameterSpec(
            "SHA-256", "MGF1", MGF1ParameterSpec.SHA256, 32, 1);

    static byte[] sign(byte[] content, PrivateKey privateKey) throws Exception {
        Signature signer = Signature.getInstance("RSASSA-PSS");
        signer.setParameter(PSS);
        signer.initSign(privateKey);
        signer.update(content);
        return signer.sign();
    }

    static boolean verify(byte[] content, byte[] signature, PublicKey publicKey)
            throws Exception {
        Signature verifier = Signature.getInstance("RSASSA-PSS");
        verifier.setParameter(PSS);
        verifier.initVerify(publicKey);
        verifier.update(content);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072);
        KeyPair keys = generator.generateKeyPair();

        // Fixed format for illustration only; production systems need explicit canonicalization.
        String approval = "approval-v1|event=EVT-901|action=APPROVE_LIMIT_CHANGE"
                + "|actor=alice|account=ACC-007|amount=50000000|currency=VND";
        byte[] original = approval.getBytes(StandardCharsets.UTF_8);
        byte[] signature = sign(original, keys.getPrivate());

        System.out.println("Signature: " + Base64.getEncoder().encodeToString(signature));
        System.out.println("Original valid: " + verify(original, signature, keys.getPublic()));

        byte[] tampered = approval.replace("50000000", "90000000")
                .getBytes(StandardCharsets.UTF_8);
        System.out.println("Changed valid: " + verify(tampered, signature, keys.getPublic()));
    }
}
```

Logically, the original message verifies while the amount-tampered message fails verification. **Valid conclusion:** the signature is consistent with the original bytes and supplied public key. **Not yet concluded:** that the real-world Alice personally read and intentionally approved the transaction. Broader conclusions require key management, identity binding, confirmation steps, and additional evidence chains.

In real systems, **never store plaintext private keys in source code, log variables, or ordinary databases**; never invent ambiguous ad-hoc serialization formats like the toy string above. Choose standardized signing protocols/formats suited to the use case and design verification checks on the verifier side.

## 5. Non-Repudiation of Origin vs. Receipt: Two Different Requirements

Suppose Party A sends a purchase order to Party B. Events might unfold in order:

```mermaid
sequenceDiagram
    participant A as Party A
    participant S as Intermediary Service
    participant B as Party B
    A->>S: Send signed order (order ID, content, signature)
    S-->>A: Acknowledgment of receipt by S
    S->>B: Forward order
    B-->>S: Receipt signed by B (order ID, content hash, status)
    S-->>A: Forward B's receipt
```

- **Origin evidence:** A's signature and evidence binding the signing key to A support verifying A created/approved that exact order.
- **Intermediary evidence:** S's receipt proves S received the message within S's confirmation scope; it does not prove B received it.
- **Receipt evidence:** a receipt verified as signed by B supports concluding B received the order matching the content and status recorded in the receipt.
- **Agreement evidence:** if you need to prove B **accepted** the order, the receipt must explicitly represent acceptance; a "received" status alone is insufficient.

Receipts should bind **event ID, hash or content to confirm, business outcome, recipient identity, and timestamp**. Define rules for resent orders, duplicate receipts, late replies, or content version mismatches; otherwise evidence may be cryptographically valid yet wrong in business meaning.

## 6. Timestamps and Long-Term Reliability

An application-generated "createdAt" field helps operational tracing, yet is not independent timing evidence. Client clocks can be wrong or tampered with; server clocks can be synchronized yet still depend on infrastructure and admin privileges.

For high-assurance transactions, use a **trusted timestamping service** (such as the RFC 3161 model) to prove data or its hash existed no later than the attested time, under that service's trust assumptions. A timestamp does not prove who signed or whether they agreed to the content.

Verification years later also depends on algorithm lifecycles, certificates, revocation info, and archived validation data. A certificate that is expired today does not mean a signature created in the past is forged, nor does it mean all old signatures are valid; apply historical validation policies and associated trust evidence. When algorithms weaken, organizations may need evidence preservation or renewal mechanisms under applicable standards.

## 7. Designing Testable Non-Repudiation Requirements

Requiring "The system must support non-repudiation" is insufficient. Specify principals, events, content, trust levels, retention periods, and verification methods.

Example for a payment limit approval service:

| ID | Assessable Requirement | Illustrative Security Control | Evidence / Evaluation Criteria |
| --- | --- | --- | --- |
| NR-01 | Every limit approval must bind to an authenticated identity and an intentional confirmation of **displayed content**. | Strong auth for sensitive actions, amount/recipient confirmation screen, session controls. | UX flows, auth config, forged-actor tests, and skipped-step tests. |
| NR-02 | Each approval must generate an integrity-verifiable record containing actor, action, transaction, values, policy version, and unique ID. | Digital signature over canonicalized payload, anti-replay ID. | Signed content, valid verification, and failure when altering any critical field. |
| NR-03 | Verifiers must validate signing keys bound to the principal at signing time and scope per policy. | PKI/trusted key registry, key and certificate lifecycle management. | Tests with wrong certs, unknown keys, expired/revoked keys; key governance records. |
| NR-04 | The system must retain evidence with access history, protected from unauthorized edits/deletes per retention policy. | Restricted storage, controlled immutability, audit trail, backups. | Unauthorized edit/delete tests, permission configs, restore checks, and integrity reconciliation. |
| NR-05 | Authorized assessors must be able to re-verify evidence by transaction ID, independent of initial UI state. | Verification API / evidence package export workflow. | Tests reading evidence bundles, reconciling keys, signature checks, and timestamps. |
| NR-06 | When keys, approval flows, or transaction schemas change, affected evidence must be identified and reassessed. | Change management, versioning, CI tests, risk reviews. | Links among change requests, builds, regression tests, findings, and retests. |

Required rigor depends on asset value, threat model, risk appetite, and regulations. Not every action—like saving a draft or viewing a page—requires a per-user digital signature.

### Path from Risk to Assurance Case

| Element | Example |
| --- | --- |
| **Risk RISK-APPROVAL-01** | An attacker modifies the amount or a party denies the approved content. |
| **Objective OBJ-NR-01** | Verify who approved which transaction value and at what time. |
| **Claim CL-NR-01** | For build X in environment Y, transaction approvals bind to exact content, principal, and traceable records. |
| **Argument** | Payload includes all critical fields, signatures validate, keys are governed, approval requires confirmation, and evidence is preserved. |
| **Evidence** | Payload tampering tests, signature verification outputs, key management configs, issuance/revocation records, audit events, storage permission checks, and reviews. |
| **Residual risk** | If an account or key is compromised, valid signatures could still be produced against the owner's intent; compensating controls are required. |

## 8. Evidence and Testing Activities for Security Assurance

Organizations must verify both **evidence generation** and **whether evidence stays trustworthy during a dispute**.

### Minimum Test Scenario Suite

| Scenario | Expected Outcome |
| --- | --- |
| Verify valid payload with matching public key | Signature valid; business fields match accurately. |
| Modify amount, recipient, action type, or transaction ID after signing | Verification fails or transaction is rejected due to content mismatch. |
| Reuse a signature from another transaction to approve a new one | Rejected via transaction ID binding, purpose binding, and anti-replay checks. |
| Verify with an untrusted key or policy-invalid certificate | Rejected; evaluation reason clearly recorded. |
| Revoke user privileges prior to a new approval | Cannot produce a policy-valid approval; privilege change is logged. |
| Unauthorized user attempts to edit or delete evidence records | Action blocked/logged, or tampering detectable via trusted source reconciliation. |
| Alter displayed content to differ from signed content | Discrepancy detected; approval does not complete. |
| Query historical transaction after schema or release changes | System interprets legacy version properly and still verifies evidence. |
| Signing key suspected compromised or system clock skewed | Incident controls trigger; assessment does not ignore origin/timing doubts. |
| Send request without receiving destination receipt | Conclude only observed/proven events; never claim destination receipt. |

**Assessment methods:** combine automated tests, design reviews, key policy inspections, logging system checks, evidence restoration drills, and operational evaluations. A unit test verifying `Signature.verify == true` tests only the algorithm and inputs inside test scope; it does not prove production builds, signer identity, or archive integrity.

### Example Evidence Record Structure

The structure below is a **template**; replace `<...>` placeholders with real data during assessment:

```yaml
evidence_id: EV-NR-2026-001
claim_id: CL-NR-01
requirement_ids: [NR-01, NR-02, NR-03, NR-04]
transaction_id: "<TRANSACTION_ID>"
event_type: APPROVE_LIMIT_CHANGE
actor_id: "<VERIFIED_ACTOR_ID>"
payload_schema: approval-v1
payload_digest_sha256: "<DIGEST_OF_EXACT_SIGNED_BYTES>"
signature_format: "<ALGORITHM_AND_ENCODING>"
signature_artifact: "<PROTECTED_ARTIFACT_URI>"
public_key_or_certificate_id: "<TRUSTED_KEY_REFERENCE>"
timestamp_evidence: "<TRUSTED_TIME_REFERENCE_IF_APPLICABLE>"
source_commit: "<SOURCE_COMMIT_SHA>"
deployment_id: "<DEPLOYMENT_ID>"
environment: "<ENVIRONMENT>"
observed_at: "<UTC_ISO_8601>"
verification_result: "<PASS_FAIL_INCONCLUSIVE>"
reviewer: "<REVIEWER_ID>"
limitations: "<UNTESTED_SCOPE_AND_RESIDUAL_RISKS>"
```

This YAML file **does not automatically become strong evidence** merely by having all fields populated; real value rests on underlying artifacts, verifiable signatures, access controls, data provenance, and related assessment logs. Link collection to commit, build, and deployment IDs so tests match the running version.

## 9. Logs, Chain of Custody, and Audits

**Audit logs** are a vital evidence source, provided you inspect who can create, modify, or delete them. Plaintext logs written and editable by the same maximally privileged application provide no independent tamper resistance. Safeguards include:

- Shipping logs to a collection system independent of the app, separating read/write rights, and alerting on deletes or edits.
- Recording event ID, correlation ID, actor, action, state, timestamp, source, app version, and signed payload reference; keep schemas consistent across services.
- Enforcing retention policies, backups, and write-protected storage commensurate with risk; log all access to the evidence vault.
- Where appropriate, using hash chains anchored externally or batch signatures to detect tampering. **A bare hash chain cannot defeat an actor who can rewrite the entire chain and root value** without an independent anchor or control.
- Monitoring ingestion lag, log gaps, clock drift, and pipeline errors so missing events are never mistaken for non-occurrence.

**Chain of custody** answers who collected an artifact, when, from where, who handled it next, through what operations, and how integrity was verified. Preserve this rigorously for investigations, audits, or disputes. Artifact hashes detect alterations yet **do not establish origin or timing** if collection records are untrustworthy.

Evidence can contain personal data, transaction details, tokens, or device IDs. Access controls, redaction, and retention must balance auditability with security and legal obligations; never place private keys, access tokens, or raw sensitive payloads into broadly readable logs.

## 10. Often-Overlooked Limitations and Risks

| Misconception or Scenario | Why Is It Dangerous? | How to Reduce Risk |
| --- | --- | --- |
| "A valid signature proves Alice signed willingly." | Private keys may be leaked, delegated, or signed by software showing misleading content. | Protect keys, re-authenticate sensitive actions, clear approval steps, anomaly monitoring, context capture. |
| "TLS authenticated the sender, so nobody can deny sending." | TLS protects the transport session but does not create per-transaction signed proof for third parties. | Sign business payloads or use separately authenticated receipts where required. |
| "Server returned HTTP 200, so the recipient agreed." | 200 only reflects processing status at that endpoint. | Explicitly define receipt/acceptance events and signed receipts confirming content. |
| "A log hash proves tamper resistance." | Anyone able to edit the log file can recompute hashes without an external anchor. | Store hashes independently, sign/timestamp batches, and restrict permissions. |
| "Signing JSON is enough regardless of serialization." | One logical payload can have multiple byte representations, or parsers may differ. | Use deterministic canonicalization, schema versions, and verify the exact bytes checked. |
| "Digital certificates settle every dispute." | Disputes also depend on identification, key usage, intent, timing, authority, and governing law. | Document assurance cases, trust conditions, limitations, and workflow evidence. |
| "One assessment is enough." | Keys, certs, algorithms, policies, deployments, and risks evolve. | Reassess periodically and on events; continuously track keys, tests, and findings. |

Whether evidence holds up in legal proceedings also depends on **jurisdiction, transaction type, electronic signature rules, and certification workflows**. Never equate a cryptographically valid signature with universal legal admissibility.

## 11. Continuous Assessment and Finding Remediation

A continuous security assurance program can operate in a loop:

```text
Identify dispute / spoofing / tampering risks
    -> Define concrete non-repudiation claims and requirements
    -> Design controls (signing, identity, confirmation, timestamps, retention)
    -> Test, review, and collect evidence per build/environment
    -> Assess reliability, scope, and limitations
    -> Log findings, remediate, and retest
    -> Monitor keys, system changes, incidents; reassess
```

For example, an audit finds a signature covers only `transactionId` **without amount or recipient**. This is a context-binding flaw: the app could fetch the same ID while displaying altered details. Remediation steps:

1. Log the finding with reproduction steps, affected transaction scope, and impact; evaluate whether to pause the feature or add interim controls.
2. Update the signed message schema to include all critical fields, with explicit versioning and migration for legacy evidence.
3. Add negative tests: modifying any critical field must fail; test cross-transaction replay and displayed-content verification.
4. Review key governance, access controls, and logs; confirm the fix reached the target deployment environment.
5. Record retest results and assessor sign-off. Never close a finding merely because a pull request merged.

When reporting, distinguish three states: **verified passing**, **insufficient evidence to conclude**, and **failed**. If an organization accepts residual risk, document owner, rationale, conditions, expiration, and approver; risk acceptance never turns a failed control into a passing one.

## 12. Applied Exercise

**Scenario:** A payment platform issues electronic invoices. The system logs `merchant=ShopA, status=SENT, timestamp=12:00`. Staff assume this log proves the customer received and agreed to the invoice. The customer denies ever seeing it.

Answer the following:

1. What claim can the current log actually support?
2. What additional evidence is needed to distinguish **issuance**, **transmission**, **receipt**, **viewing**, and **acceptance**?
3. Which tests prove issued invoice content was not altered and receipts cannot be mismatched across invoices?
4. What risks remain even when the issuer's digital signature is valid?

**Analysis Guide:**

| Question | Analysis Direction |
| --- | --- |
| 1 | The issuer-recorded log supports only that the application **recorded status SENT** at a time per its own clock; it does not prove the recipient received or agreed. |
| 2 | Use the issuer's signature and invoice content; a receipt or acknowledgment bound to ID/hash and recipient principal; view events support conclusions only within system observability limits. Proving agreement requires an explicit acceptance action. |
| 3 | Tamper with amount, line items, invoice number, and bank details and verify signature fails. Swap receipts between two invoices, replay, alter versions, and verify with wrong keys. |
| 4 | Key leakage, account takeover, wrong cert-to-principal binding, canonicalization bugs, lack of trusted timestamps, and post-transaction evidence loss or tampering. |

## Key Takeaways

- **Non-repudiation is an objective about proving an event** with specific principal, content, context, and timing; it is not a promise disputes will never arise.
- **Digital signatures are an important component**, yet persuasiveness also depends on identity, key protection, confirmation flows, timestamps, and evidence preservation.
- **Sent, received, read, and agreed** are distinct claims requiring separate mechanisms and evidence.
- Security assurance requires **claims, controls, test methods, and evidence** traceable across versions and environments.
- Non-repudiation assessments must be **continuously maintained** as keys, certificates, systems, policies, or risks change; findings close only after verified retesting.
