# Signature timestamps — Trusted timestamps and time-based digital signature verification

## 1. What is a signature timestamp and what problem does it solve?

A **digital signature timestamp** is timing information attached to a signature or signed document to help answer the question: **since when has the signature or attested data existed?** In systems requiring reconciliation and long-term archival, this question is nearly as critical as verifying who signed and whether content was altered.

Consider an invoice signed with an enterprise private key in January. By June, the signer's certificate expires. An auditor needs to know whether the invoice existed and may have been signed **before expiration** or was only created afterward. Date/time fields filled in by the signer inside a PDF or business payload can be edited or mis-set; they are insufficient as independent time evidence. A **cryptographic timestamp from a trusted source** can add proof that a specific hash existed **no later than** an attested point in time.

In the **Digital signatures** chapter of the cryptographic key management module, three aspects must be grasped together:

1. **Digital signature:** Private signing key signs a message; verifiers use the matching public key and algorithm to verify.
2. **Time evidence:** A system supplying trusted timestamps—usually a **Time-Stamping Authority (TSA)** per **RFC 3161**—signs a structure containing a hash and timestamp.
3. **Key/lifecycle management:** Signing keys, TSA signing keys, certificates, revocation data, hash algorithms, and archived evidence have distinct lifetimes, permissions, and risks.

> **Core takeaway:** A **self-declared timestamp** is not equivalent to a **trusted timestamp**. A validly verified RFC 3161 timestamp token can prove **a matching hash was certified by the TSA to exist before or at the stated time (within the TSA's accuracy bounds and trustworthiness)**; the token **does not by itself prove who signed, whether the transaction was approved, or whether the signature satisfies all legal requirements**.

### Example of three distinct questions

- **"Does this signature verify against the public key?"** → Question about signature algorithm and signed content.
- **"Who owns the public key and is the certificate trusted?"** → Question about certificates, trust chain, policy, and revocation status.
- **"Did this signature exist prior to a given point in time?"** → Question about trusted timestamps and validating time evidence.

A PDF might satisfy one of those three questions while failing the other two. Therefore, verification must never rely merely on a `"signed"` icon or a date string displayed in the UI.

## 2. Distinguishing types of time in signature systems

A field having "time" in its name does not convey its evidentiary value.

| Time type | Who supplies it? | Cryptographically bound? | What can be concluded? |
| --- | --- | --- | --- |
| **Document creation/modification time** | Document-authoring app or PDF metadata | Possibly not | Suggests creation/edit time; easily altered or inaccurate |
| **Claimed signing time** | Signer's device/application | May lie inside signed attributes | Signer **declared** that time; not independent time evidence |
| **Server received time** | Server receiving the request/document | Usually a log, possibly with extra controls | System recorded the event at server clock time; trust depends on clock/logs |
| **Trusted timestamp (TSA token)** | Trusted timestamping authority with dedicated signing key | Yes, if token verifies and TSA is trusted | Token-linked hash existed **no later than the TSA's timestamp** per policy/accuracy |
| **Blockchain anchoring** | Mechanism recording to a specific ledger | May combine hash and transaction evidence | Depends on consensus, block time, finality, and data binding; not synonymous with RFC 3161 |
| **NTP-synchronized clock** | Clock synchronized by time service | Synchronization can be secured depending on deployment | Keeps operations on steady time, yet **does not issue independent cryptographic document evidence by itself** |

### A signed `signingTime` field can still be untrustworthy

Some formats such as **CMS SignedData** can carry a `signingTime` attribute inside the signer's signed attributes. Modifying that field then breaks signature verification; however, **the initial value was still chosen by the signer or signing software**. Someone holding signing rights can set a wrong clock or intentionally pick a past time.

That means: a digital signature can protect **the integrity of a time claim**, yet **does not validate that the claim matched real wall-clock time**. Independent time evidence requires a trusted time source and signing mechanism external to the signer.

## 3. How does an RFC 3161 timestamp work?

**RFC 3161** defines a widely used **Time-Stamp Protocol (TSP)** for requesting a TSA to timestamp a **hash value (message imprint)**. The TSA service does not need to receive the entire document or the customer's private signing key.

Core components:

| Component | Role |
| --- | --- |
| **Client / Time-Stamping Requestor** | Computes hash of data to attest and sends request |
| **Message imprint** | Pair of **hash algorithm** and **hash value** sent to TSA |
| **TSA (Time-Stamping Authority)** | Attaches time from a trusted source and issues a token signed with the TSA key |
| **TimeStampReq** | Request carrying message imprint; may include policy, nonce, and certificate-request flag |
| **TimeStampResp** | Response containing processing status and **timeStampToken** if accepted |
| **TimeStampToken** | CMS SignedData wrapping timestamp info and TSA's signature |
| **TSTInfo** | Token contents such as policy, message imprint, serial number, `genTime`, published accuracy, and nonce if present |
| **TSA certificate** | Certificate to verify token signature and identify timestamping key usage |

### Timestamp issuance flow

~~~mermaid
sequenceDiagram
    participant Signer as Signing service
    participant KMS as KMS/HSM signing document
    participant TSA as Trusted TSA
    participant Store as Document/evidence store
    Signer->>KMS: Sign(document or digest per protocol)
    KMS-->>Signer: Digital signature S
    Note over Signer: Compute H(S) if timestamp binds to signature
    Signer->>TSA: TimeStampReq: hashAlg, H(S), nonce, policy if any
    Note over TSA: Validate request, attach genTime
    TSA-->>Signer: TimeStampResp + TSA-signed token
    Note over Signer: Verify imprint, TSA signature, and trust policy
    Signer->>Store: Save document + signature S + timestamp token + metadata
~~~

In many **signature timestamp** formats, the data attested by the TSA is the **hash of digital signature `S`** after `S` is generated, rather than **necessarily the hash of the original document content**. Linkage to the document works transitively: signature `S` verifies over the signed data, and the timestamp token binds to `S`. There are also **document timestamp** or **archive timestamp** types hashing different parts of the document/evidence bundle depending on format and technical profile.

### Conceptual sequence

1. **Generate document signature** per approved algorithm and format.
2. **Select exact bytes to timestamp** per format profile: the signature, the entire document at a specific version, or an evidence bundle. Compute hash with a supported algorithm such as SHA-256.
3. **Build `TimeStampReq`** with hash algorithm and message imprint, optionally adding a random **nonce** to bind response to request, plus desired TSA policy if needed.
4. **TSA validates** request, reads time, and issues **`TSTInfo`** signed with the TSA's private key; tokens typically include policy identifiers and serial numbers.
5. **Client validates response**: success status; matching digest/algorithm, nonce if sent, policy if requested; TSA signature, certificate, trust chain, and timing conditions.
6. **Store the intact token** alongside signature and document, plus evidence supporting future checks.

**Do not assemble JSON fields `hash`, `time`, `signature` yourself and call it RFC 3161.** RFC 3161 uses specific ASN.1/CMS structures and verification rules. Use libraries supporting the chosen protocol and format profile.

## 4. What does a trusted timestamp prove, and what does it not prove?

A valid token with **message imprint `X`**, signed by a trusted TSA with `genTime = T`, provides evidence that **data with hash `X` existed—or at least the TSA received evidence of `X`—no later than `T`**, assuming the TSA operates honestly and time is maintained per policy. Intuitively: to request a timestamp for a specific hash, the requester had to know that hash before the TSA issued the token.

However, several limitations remain:

1. **Does not pinpoint exact signing time.** A signature timestamp can be requested **after** signature creation. The token only upper-bounds when the signature existed, not the exact minute/second the signer pressed the button.
2. **Does not verify the document signature itself.** If the original signature is wrong, the signer was unauthorized, the document was altered, or the signing key was already hijacked beforehand, a TSA can still issue a token for the submitted hash if the request is well-formed.
3. **Does not prove signer identity or intent.** The TSA does not necessarily know who submitted the hash or whether document content is legal or approved.
4. **Does not automatically prove the signer's certificate was valid at all times.** Trust chains, revocation status evidence, timing, and verification policies still must be evaluated separately.
5. **Does not guarantee infinite absolute clock precision.** Timestamps depend on TSA clocks, synchronization, stated accuracy, and infrastructure trustworthiness.
6. **Is not secret.** Message imprints and tokens are often stored or exchanged openly; hashes of small/predictable data can reveal info via offline guessing in some scenarios.

If a timestamp binds to the **hash of the signature**, an attacker cannot simply swap the signature for another and reuse the old token: the message imprint will mismatch. If a system timestamps an arbitrary string unlinked to the real signature, "having a valid token" no longer protects the target object.

## 5. What steps are needed to verify a timestamp token?

This is easily overlooked. A system might see a `genTime` field and display `"timestamped"` without checking whether the token was genuinely signed by the TSA and still meets policy.

### RFC 3161 token verification checklist

| Step | What must be checked | What happens if skipped? |
| --- | --- | --- |
| **1. Decode structure strictly** | Valid `TimeStampResp`, granted status, token present per rules | Could trust malformed or fabricated data |
| **2. Recompute imprint** | Hash **exact bytes** required by format binding | Token from another object gets attached mistakenly |
| **3. Match algorithm and digest** | Hash algorithm OID and message imprint in `TSTInfo` equal expected values | Accepts token for a different hash/algorithm |
| **4. Check nonce/policy** | Nonce matches request if sent; policy OID is accepted | Fails to catch mismatched response or wrong policy |
| **5. Verify TSA signature** | Valid CMS SignedData and matching signer, valid signature | Attacker alters `genTime` or token |
| **6. Authenticate TSA identity** | Certificate chain to accepted trust anchor; proper timestamping purpose | Accepts self-signed or untrusted-party tokens |
| **7. Evaluate time and certificate** | Validity of `genTime`, TSA certificate at relevant time, revocation status/evidence | Trusts tokens made with policy-invalid keys |
| **8. Evaluate algorithms and policy** | Hash, signature, key length, and TSA policy still acceptable per security level | Trusts evidence relying on weakened algorithms |
| **9. Combine with original signature verification** | Document data, signature, signer certificate, and revocation status independently | Attaches timing to an invalid signature |
| **10. Preserve evidence** | Store original token, certificate chain, revocation data, and verification metadata | Unable to verify independently later |

**`genTime` is the time claimed by the TSA upon issuing the token.** When `TSTInfo` includes `accuracy` or `ordering` fields, interpret them per RFC 3161 and TSA policy. Do not blindly compare `genTime` against a user's machine clock and ignore skew; time-acceptance rules belong in a pre-defined verification profile.

### Verification pseudocode example

~~~text
function validateSignatureWithTimestamp(document, signature, token, policy):
    # Signature and signed object must be verified independently.
    signatureOk = verifyDocumentSignature(document, signature, policy)
    if not signatureOk:
        return INVALID_SIGNATURE

    # Steps below require an actual CMS/RFC 3161 library.
    tstInfo = parseAndVerifyTstInfo(token)
    boundBytes = selectTimestampedBytesAccordingToProfile(signature, document)

    computedImprint = hash(tstInfo.hashAlgorithm, boundBytes)
    require constantTimeEquals(computedImprint, tstInfo.messageImprint)
    require validateTsaSignedDataAndChain(token, policy)
    require validateTsaCertificatePurposeAndTime(token, policy)
    require validateTokenPolicyAndNonceIfApplicable(token, policy)
    require validateAlgorithmsAndRevocationEvidence(token, policy)

    return evaluateSignatureAndEvidenceAtTrustedTime(
        signature, tstInfo.genTime, policy
    )
~~~

This pseudocode **is not a fully implemented library**, and `evaluateSignatureAndEvidenceAtTrustedTime` cannot merely return `true` whenever the signer certificate satisfies `NotBefore ≤ T ≤ NotAfter`: revocation, certificate purpose, trust path, policy, signature type, and historical evidence all apply.

## 6. Expired or revoked certificates: how do timestamps help?

A major purpose of timestamps is supporting signature verification **after the signing certificate has expired**. Yet this requires carefully separating **expiration**, **revocation**, and **key compromise**.

### 6.1. Certificate expiration

Suppose:

~~~text
01/01/2026: Signer certificate becomes valid
10/03/2026: Signature is created
10/03/2026: TSA timestamp applied to signature (verified)
30/06/2026: Signer certificate expires
01/12/2026: Recipient verifies the document
~~~

If the timestamp is trusted and other PKI/policy conditions pass, the recipient **can evaluate the signature based on evidence that it existed before the certificate expired**, rather than evaluating strictly against the December inspection date.

**Never conclude automatically** that a signature is valid solely because the timestamp falls before `NotAfter`. Verify the original signature, matching identity, key usage/EKU, certificate chain, relevant revocation status, and verification policy at the appropriate time.

### 6.2. Certificate revocation

**Revocation** may involve suspected private key compromise, subject changes, mis-issuance, or other causes. A timestamp after revocation **cannot rescue** a signature carrying that risk. A timestamp before the revocation publication time **also does not prove** the signature predated the actual key leak.

Example:

- March 10: Attacker may have stolen the private key.
- March 11: Forged signature receives a TSA timestamp.
- March 15: CA publishes certificate revocation notice for key compromise.

The March 11 token can be a completely valid cryptographic timestamp, yet **it only indicates the signature existed on March 11**, not that the rightful signer made it or that the key was uncompromised.

Checking historical signatures may require **CRLs, OCSP responses, revocation time, compromise detection time, preservation evidence, and verification policies**. Never use a bare `T < revocationDate` comparison to declare every signature trustworthy under all legal and technical regimes.

### 6.3. TSA certificates also have lifecycles

Not only the signer's private key, **TSA private signing keys and TSA certificates** must also have cryptoperiods, usage purposes, states, rotation, and audits. When a TSA certificate expires later on, historical tokens do not necessarily lose value immediately if the organization has long-term verification mechanisms and proper evidence. Yet if a TSA key leaks or a token's signature/hash algorithm weakens, evidence may require reinforcement through archival and **refresh timestamps** per policy.

## 7. Timestamps, certificates, CRL/OCSP, and LTV/LTA in long-lived documents

Signatures checked right after issuance can rely on online PKI systems. When archived for **5, 10, or 20 years**, certificates expire, OCSP URLs go offline, CRLs disappear, and current algorithms may become too weak.

### 7.1. Long-term validation (LTV)

**Long-term validation** preserves signature verifiability years later by **preserving evidence**: signatures, timestamps, certificates, trust chains, CRLs/OCSPs, or relevant status info per profile. LTV is not a simple flag flipped inside a PDF; it is a collection of data and verification processes.

### 7.2. PDF/CMS signatures and archival profiles

| Mechanism/profile | Role related to timestamps | Things to remember |
| --- | --- | --- |
| **CMS/CAdES** | Can hold signature timestamps and verification attributes/evidence | Check CAdES profile and exact data covered by timestamp |
| **PAdES** | Digital signatures and evidence in PDF, including signature/document timestamps per profile level | A PDF showing a date field does not necessarily have a trusted timestamp |
| **XAdES** | Signature attributes and evidence in XML per profile | Requires XML canonicalization and accurate timestamp binding |
| **JAR code signing** | Can attach TSA timestamps for later software signature checks | Distinguish reading a timestamp from validating signer/TSA trust chains |
| **Archive timestamp / LTA** | Protects an archived evidence bundle; can issue new timestamps before old algorithms weaken | Requires periodic governance; not store-once-and-forget forever |

Names like **PAdES-B-T, B-LT, B-LTA** denote functional levels/profiles for trusted time and long-term evidence in the PAdES ecosystem. **B-T** addresses providing trusted time; **B-LT** adds info needed for long-term validation; **B-LTA** targets long-term protection via archive timestamps over data/evidence. When implementing, consult the **applicable standard version and policy**, as detailed requirements vary by profile.

### 7.3. Re-timestamping to protect evidence

When the security margin of an older TSA hash/signature algorithm risks falling short of the retention span, a system can **add a new timestamp** over the evidence bundle before old evidence loses trust. The goal is preserving the evidence chain and integrity of data/evidence over time.

Applying a new timestamp does not "turn" an initially invalid document into a valid one. It only adds fresh time evidence for a bound object/evidence set. Retain original tokens and data so verifiers can evaluate each stage.

## 8. Role of hash functions and cryptographic algorithms in timestamps

TSAs typically accept a **message imprint**, i.e., a data hash, instead of the original document. This limits data transfer volume and reduces the need to expose content directly to the TSA.

However, time evidence is only as strong as **a hash meeting collision/preimage resistance requirements** and a trustworthy TSA signature.

- **Secure hash:** Pick SHA-256 or an algorithm accepted by profile/policy. Never use MD5/SHA-1 for new timestamping workflows requiring modern collision resistance.
- **TSA signature:** Use an approved digital signature algorithm and manage the TSA private key strictly for its purpose, guarding against timestamp-issuance abuse.
- **Exact byte binding:** Timestamping `H(signatureValue)` differs from timestamping `H(documentBytes)`. Hashing the wrong bytes during verification breaks token linkage.
- **Representation control:** If a document is canonicalized, repackaged, or updated after signing/timestamping, follow structure and byte rules allowed by the profile. Never arbitrarily reconstruct signed sequences differently.
- **Algorithm agility:** Store hash algorithms, signature algorithms, and token formats; design for future algorithm changes, TSA replacement, and archival timestamping.

**Timestamps are also not encryption.** Although tokens carry signed information, document data is not encrypted just because it is timestamped. If confidentiality is required, use **AES-GCM** and manage DEK/KEKs in **envelope encryption** for that separate purpose. Hashes, signatures, timestamps, and AEAD protect distinct properties.

### Privacy considerations of message imprints

A digest is not plaintext, yet if content belongs to a small/predictable space (such as `"approved/rejected"` status codes), anyone holding the digest can hash candidates to guess the value. Sending a digest to a TSA generally leaks less than sending the full document, yet never call a digest "completely anonymous." When needed, structure timestamped data to balance privacy and verifiability.

## 9. Managing user signing keys and TSA keys in KMS/HSM

There are at least **two private key roles** in a timestamping workflow:

| Key | Who controls it? | Purpose | Consequence if leaked/abused |
| --- | --- | --- | --- |
| **Signer's private signing key** | Signer/organization, per key owner and key custodian | Signs document or hash per signature algorithm | Signature forgery, signer impersonation |
| **Private TSA signing key** | TSA and operators under dedicated policy | Signs timestamp tokens, binding imprint to TSA time | Unauthorized or forged timestamp issuance, eroding token trust |
| **Public verification keys / certificates** | Distributed to verifiers | Verifies corresponding signatures | Misdistribution can lead verifiers to trust wrong identities |
| **Archival DEK/KEK** | Application/KMS and admin teams | Encrypts documents / wraps data keys | Content exposure or inability to decrypt; does not determine time authenticity |

**KMS/HSM** protect private keys and allow signing without exporting key material if supported by the product. However, permission to call `Sign` with a TSA key is especially sensitive: if an attacker can invoke the TSA signing service outside policy, they can mint tokens with timing claims the TSA ecosystem accepts. You must therefore control **time-validation mechanisms, clock sources, issuance rights, and event logs**, not merely place the private key in an HSM.

### Role separation

| Role | Typical decisions/actions | Critical controls |
| --- | --- | --- |
| **Signing key owner** | Decides purpose, signable services, cryptoperiod, and risk handling | Does not grant themselves all admin rights |
| **Signing key custodian** | Protects key, implements IAM, rotation, approved backups/destruction | Not automatically allowed to sign arbitrary content |
| **TSA operator/custodian** | Operates time source, HSM, timestamp service, token issuance, monitoring | Independent controls over setting clocks and signing tokens |
| **Verifier** | Verifies signatures, tokens, PKI, and time policies | Trust stores and verification policies protected from arbitrary edits |
| **Auditor** | Inspects issuance, rights, time, incidents, and retention | Reads evidence; restricted from modifying logs/policies |

For applications using a public TSA, the **document's key owner has no admin rights over TSA keys**; the organization simply selects an appropriate provider, trust anchor, profile, and verification policy.

### Lifecycle must be designed upfront

1. **Generation:** Private signing keys and TSA keys use cryptographic randomness, approved algorithms, and protected environments.
2. **Provisioning:** Only required principals get document-signing or token-issuing rights; distribute public keys/certificates securely.
3. **Usage:** Approve signable data, restrict APIs, protect inputs, enforce TSA and time policies; log events.
4. **Rotation:** Update signing keys/certs and/or TSA keys/certs; ensure verifiers still handle old tokens/signatures.
5. **Revocation/disabling:** Halt key use on suspected leak or end of duty; distinguish stripping permissions, revoking certificates, and destroying key material.
6. **Retention/destruction:** Keep evidence needed for historical checks; destroy private keys only once dependencies and retention expire; manage backups and controlled recovery.

## 10. Java example: reading a timestamp from a signed JAR

For JAR files, Java offers APIs to check entry signatures and retrieve **signer-associated timestamps**, if the JAR was signed with an appropriate TSA. This example demonstrates reading timestamp info after the JAR is checked via the built-in mechanism.

**Input:** A JAR file signed via `jarsigner` with an appropriate TSA timestamp configuration. A JAR file is not automatically trusted merely because it carries a signature or token.

~~~java
import java.io.InputStream;
import java.nio.file.Path;
import java.security.CodeSigner;
import java.security.Timestamp;
import java.util.Enumeration;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;

public final class JarSignatureTimestampDemo {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Usage: java JarSignatureTimestampDemo <signed.jar>");
        }

        Path file = Path.of(args[0]);
        boolean foundSignedContent = false;

        // verify=true: JarFile checks entry signatures as they are read.
        try (JarFile jar = new JarFile(file.toFile(), true)) {
            Enumeration<JarEntry> entries = jar.entries();

            while (entries.hasMoreElements()) {
                JarEntry entry = entries.nextElement();
                if (entry.isDirectory() || entry.getName().startsWith("META-INF/")) {
                    continue;
                }

                // Must read the entire entry to trigger signature checking.
                try (InputStream stream = jar.getInputStream(entry)) {
                    byte[] buffer = new byte[8192];
                    while (stream.read(buffer) != -1) {
                        // Consume data only to trigger entry verification.
                    }
                }

                CodeSigner[] signers = entry.getCodeSigners();
                if (signers == null || signers.length == 0) {
                    System.out.println("UNSIGNED entry: " + entry.getName());
                    continue;
                }

                foundSignedContent = true;
                for (CodeSigner signer : signers) {
                    Timestamp timestamp = signer.getTimestamp();
                    if (timestamp == null) {
                        System.out.println("SIGNED WITHOUT TSA TIMESTAMP: "
                                + entry.getName());
                    } else {
                        System.out.println("SIGNED AND TIMESTAMPED: "
                                + entry.getName());
                        System.out.println("TSA time: "
                                + timestamp.getTimestamp());
                        System.out.println("TSA certificate path entries: "
                                + timestamp.getSignerCertPath()
                                           .getCertificates().size());
                    }
                }
            }
        } // invalid signatures can throw SecurityException when reading entries.

        if (!foundSignedContent) {
            System.out.println("No signed content entries found");
        }
    }
}
~~~

**Important limitation:** This code demonstrates **reading a JAR's signature and timestamp**, **not a complete production software trust-verification system**. Having a `CodeSigner` or `Timestamp` does not prove the signer's/TSA's public key/certificate is on the organization's trusted list; nor does it replace checking key usage, revocation, policy, algorithms, publishing authority, and whole-artifact policy. A JAR can contain both signed and unsigned entries, so applications need explicit policies to **reject unsigned entries** if required.

For real JAR signing workflows, use the JDK's standard `jarsigner` tool and an appropriate PKI policy. Never conclude an entire JAR is trustworthy solely from this demo's `SIGNED AND TIMESTAMPED` output.

### Handling non-JAR RFC 3161 timestamps

**Java SE does not provide a single universal high-level API** to verify every RFC 3161 `TimeStampResp`/`TimeStampToken` used for PDF, CMS, or arbitrary documents. You need a CMS/TSP library supporting ASN.1 structures and the chosen profile's PKI flow, such as an organization-vetted library. Avoid partially decoding ASN.1 yourself while skipping TSA signature verification.

In RFC 3161–capable libraries, the API flow usually involves: building a request from a **message imprint**; calling the TSA; parsing the response; validating response against request; verifying the token with the TSA certificate; checking policy, trust chain, certificate status, and algorithms; and storing the raw token. **Never print private keys or sensitive data into logs** when debugging.

## 11. Real-world scenario: PDF invoice needing verification years later

Suppose an enterprise issues digitally signed electronic invoices, must retain them for years, and may present them to partners/auditors after certificate expiration.

### High-level design

~~~mermaid
flowchart TD
    A[Invoice content finalized] --> B[Check approvals & canonical bytes]
    B --> C[Sign digitally with private signing key in KMS/HSM]
    C --> D[Signature value S]
    D --> E[Compute message imprint per PDF/CMS profile]
    E --> F[TSA issues RFC 3161 token]
    F --> G[Verify token, TSA trust, and signature binding]
    G --> H[Store signed PDF and intact timestamp]
    H --> I[Store certificates, CRL/OCSP, and LTV evidence]
    I --> J[Verifier evaluates signature at appropriate time]
    J --> K[Schedule algorithm re-evaluation / archival timestamp]
~~~

This workflow must standardize the **PDF/PAdES profile**, signed byte range, reserved byte space for inserting signature/token, and verification-data storage. **Never edit a PDF arbitrarily after signing** if the edit falls outside signature-format-permitted operations: altering bytes can break the signature or timestamp.

### Why must a timestamp bind to the signature?

If you merely record in a database:

~~~json
{
  "invoiceId": "INV-2026-001",
  "signedAt": "2026-03-10T08:00:00Z",
  "signed": true
}
~~~

that is **business metadata**, creating no trusted cryptographic proof of signing time. Even if the application signs the metadata, it can still reflect a signer-declared time.

With a signature timestamp under an appropriate profile, the application sends the **hash of signature `S`** to the TSA. The verifier reads `S` back from the document, recomputes the hash, matches the token, and checks the TSA signature. Thus the token binds directly to the exact signature under review.

### Minimal archival record

| Data | Purpose |
| --- | --- |
| **Document ID / version** | Identifies the exact finalized document |
| **Signed bytes or intact signed PDF** | Verifies signature over exact byte range |
| **Signature algorithm and signer certificate/path** | Verifies signature and identity |
| **Raw TSA token + timestamp profile** | Time evidence bound to signature/data |
| **Applicable trust policy/version** | Records acceptance criteria in the system |
| **CRL/OCSP or matching status evidence** | Historical PKI evaluation and long-term validation |
| **Key ID, TSA identity, audit references** | Key management lookup and investigations |
| **Retention/revalidation schedule** | Preserves and renews evidence when needed |

Never store **private signing keys or private TSA keys** inside invoice packages. Those keys are governed independently in KMS/HSM or an appropriate environment.

## 12. Common risks when deploying signature timestamps

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Treating application `signingTime` as a trusted timestamp | Signer can backdate clocks or declare false times | Use trusted TSA/protocol and time policies |
| Looking only at `genTime` without verifying the token | May accept forged or modified tokens | Verify CMS signature, TSA cert/path, imprint, and policy |
| Timestamping **document hash** yet checking as **signature hash** | Token does not bind to the right object | Follow the exact PDF/CMS/JAR profile |
| Failing to compare requested nonce or policy | Could match wrong response or wrong policy | Compare request/response, OIDs, and protocol conditions |
| Trusting any TSA certificate to sign tokens | Trusts tokens from an unapproved TSA | Enforce trust anchors, timestamping EKU, and policy |
| Checking only `NotAfter` of signer certificate | Ignores revocation, key usage, and key compromise | Verify PKI/revocation and point-in-time policy |
| Using MD5/SHA-1 for new timestamps | Increases collision risk, weakens evidence | Pick SHA-256 or stronger per profile and policy |
| Not storing CRL/OCSP/verification evidence | Cannot verify independently once PKI endpoints shut down | Apply LTV and store appropriate evidence |
| Storing token once without re-evaluation | Algorithms or certificates may weaken during long retention | Revalidation, algorithm agility, archival timestamps |
| Embedding token yet altering signed bytes | Breaks signature or timestamp linkage | Follow exact update rules of PDF/CMS/JAR profile |
| Putting application's private signing key into TSA | Mixes functions, widens exposure scope | Separate document signing keys and TSA signing keys |
| Keeping TSA key in HSM yet granting broad issuance rights | Attackers can abuse token-issuance service | IAM, dual control where fitting, audit, and time-source protection |
| Treating a timestamp as proof "the signer consented" | Concludes beyond time evidence's scope | Verify identity/authorization/business approval separately |

## 13. Operational controls and monitoring for TSA/signing applications

A trusted timestamp issuance/verification system needs auditable operational procedures:

1. **Time standardization:** Synchronize TSA clocks to approved sources; monitor drift, time-source health, and accuracy. For high SLAs, consider redundancy, source authentication, and procedures when clocks lose trust.
2. **Separation of duties:** Infrastructure admins, TSA policy configurators, TSA signing key custodians, and auditors hold role-scoped rights; prevent one person from altering clocks, granting access, and signing tokens unsupervised.
3. **Issuance constraints:** Enforce policy OIDs, supported hash algorithms, rate limits, client authentication where required, and service abuse protections.
4. **Controlled logging:** Log token serials, key ID/version, time, status, verification outcomes, and relevant identity/correlation IDs; never log private keys or sensitive document contents.
5. **Certificate and key protection:** Monitor expiration, rotation, revocation status, and KMS/HSM backup/DR evidence.
6. **Incident response:** If a TSA signing key leaks, time sources drift severely, or anomalous issuance is detected, execute a runbook to isolate, notify, assess affected tokens, and rotate keys/certificates.
7. **Long-term testing:** Rehearse offline verification, evidence recovery, and algorithm re-evaluation before algorithms weaken.

### When the TSA does not respond, can you "sign first, timestamp later"?

Technically, a system can create a signature first and request a timestamp afterward. However, **the later token only attests that the hash/signature existed no later than when the TSA issued the token**, not as proof of an earlier application-recorded time. If a business process mandates signatures **must have a trusted timestamp upon issuance**, the system must refuse completion or record a pending state per policy rather than displaying the signature as validly timestamped.

When retrying, keep the **exact signature value** needing timestamping; avoid accidentally regenerating a signature and attaching a token for the old signature. If the request carried a nonce, verify the response's matching nonce. Do not mix tokens and signatures across transactions or document versions.

## 14. Design checklist before deploying trusted timestamps to production

1. **Evidence objective:** Does the system need to prove a document, a **signature**, or an entire evidence bundle existed before a point in time?
2. **Right time type:** Are claimed signing times, server logs, and trusted timestamps clearly distinguished? Does the UI show trust levels clearly?
3. **Protocol:** Are you using RFC 3161 or an approved standard profile with the right hash algorithm and timestamped data?
4. **Verification:** Do you verify imprint, nonce/policy, TSA signature, certificate, EKU, trust anchor, algorithms, and timing appropriately?
5. **Original signature:** Are document signature, signer certificate chain, key usage, revocation status, and signing rights verified separately?
6. **Evidence limits:** Does the engineering team understand a timestamp proves **existence no later than `T`**, not the exact click moment or legal intent of the signer?
7. **Keys:** Are the signer's signing key and TSA signing key separated, protected in suitable KMS/HSM, with managed permissions, key states, rotation, and destruction?
8. **Auditing:** Are needed items—token serial, caller, key ID, time, issuance/verification outcomes—audited without leaking private keys or plaintext?
9. **Long-term retention:** Are raw tokens, certificates, CRL/OCSP or needed evidence retained, with plans for LTV/LTA/algorithm re-evaluation?
10. **Data changes:** Are serialize/canonicalize, sign, timestamp-embedding, and PDF/CMS/JAR storage steps consistent in bytes and format versions?
11. **Errors and retries:** When the TSA times out or denies, what state does the document enter? Do you prevent mismatching tokens, faking `genTime`, or mixing messages?
12. **Legal/policy:** Are accepted TSAs, trust levels, jurisdictions, and verification profiles defined per organizational/industry regulations?

### Key takeaway

**Signature timestamps** add **time evidence** to digital signatures and help evaluate historical signatures once certificates expire. **RFC 3161 TSAs** issue signed tokens over **message imprints**, with `genTime` and policy metadata; a token is trustworthy only when verifying **the exact bound bytes, TSA signature, certificate, trust chain, policy, and related PKI evidence**. Timestamps do not replace digital signatures, signer identity verification, or resolve revoked certificates or compromised private keys by themselves. To preserve long-term evidentiary value, systems must combine **KMS/HSM, authorization, auditing, key lifecycles, certificate/CRL/OCSP archival, and LTV/LTA mechanisms when needed**, while maintaining crisp boundaries among **content authentication, data confidentiality, and time attestation**.
