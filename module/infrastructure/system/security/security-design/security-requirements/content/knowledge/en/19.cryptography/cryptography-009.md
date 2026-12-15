# Digital Signatures

## 1. What Do Digital Signatures Verify?

A digital signature uses a key pair: a private key to sign and a corresponding public key to verify the signature. At the mechanism level, a verifier feeds the exact data, signature, and public key into the algorithm to check the cryptographic relationship between them.

```text
Private key + data to sign → signature
Public key + data + signature → cryptographic verification result
```

Signatures help detect data alterations and support origin authentication when the public key is bound to an issuer under an appropriate trust model. The NIST Digital Signature Standard describes objectives related to tamper detection and signer authentication. [NIST: FIPS 186-5](https://csrc.nist.gov/pubs/fips/186-5/final).

In security requirements design, a `verify=true` result is insufficient to accept a document. The system must also know whether the public key belongs to a trusted party, whether the data matches the intended purpose, whether it is expired or revoked, and whether the recipient is permitted to use that result for the current operation.

For example, in a learning platform, a certificate with a valid signature under a sender-generated key does not prove the school issued it. Even an authentic certificate for course A does not automatically allow turning it into proof of completing course B.

This lesson focuses on the requirements that turn digital signatures into a meaningful system control: signed data, key trust sources, verification workflows, lifecycles, and acceptance evidence.

## 2. Distinguishing Signatures, Encryption, Hashes, and MACs

| Mechanism | Primary property to examine | How it differs from digital signatures |
| --- | --- | --- |
| Cryptographic hash | Digest of data per algorithm | Anyone can recompute it; an unprotected digest does not authenticate origin |
| MAC/HMAC | Integrity and authentication among parties sharing a key | Any party permitted to check with the shared key can also create MACs |
| Digital signature | Verifies data using public key matching signing private key | Verification rights can be distributed without distributing signing rights |
| Encryption | Preserves confidentiality per chosen key model and mechanism | Does not inherently share the same signature verification contract |
| Base64/hex | Represents bytes as text | Preserves no confidentiality and creates no origin evidence |

A document that is merely signed remains readable in content. If a certificate or report holds private information, separate decisions are needed regarding data disclosure, access control, or an appropriate encryption layer. Signatures are not a method for hiding content.

Do not describe digital signing as "encrypting with a private key" and use general encryption APIs to implement it yourself. Signing is a scheme with its own rules and parameters; an implementation of an approved scheme must be used.

A signature also does not prove an individual understood or consented to the content. Conclusions about signer intent rely on key control, subject identification, signing authority, and application confirmation flows. Never turn a cryptographic result into an absolute guarantee outside those boundaries.

## 3. Scenario: Course Completion Certificate

A platform wants to issue certificates verifiable by employers or partners. The scenario's data document might contain:

```json
{
  "schemaVersion": 1,
  "purpose": "learning-certificate",
  "issuer": "https://issuer.learning.example",
  "certificateId": "certificate-8f12",
  "learnerRef": "learner-73a4",
  "courseId": "course-java-foundation",
  "issuedAt": "2026-11-27T00:00:00Z",
  "validUntil": "2027-11-27T00:00:00Z"
}
```

The identifiers and timestamps above merely illustrate the lesson's contract. They do not describe certificates issued by a real system.

### 3.1. Assets and Risks Requiring Specification

| Risk | Requirement to formulate |
| --- | --- |
| Altering learner or course on a certificate | Business-significant fields must reside inside the authenticated portion |
| Generating own key and submitting with a fake certificate | Public keys must come from a trust source independent of the unverified document |
| Reusing signed data for another purpose | Verify type/purpose/profile and business domain |
| Resubmitting a revoked certificate | Check status per policy, not merely signature verification |
| Compromising the signing service | Restrict signing rights, key scope, auditing, and compromise plans |
| Displayed result differs from verified object | Renderers/consumers use the exact data that was verified |
| Public verification leaks learner data | Disclosure field sets and lookup permissions have separate policies |

A QR code on a PDF may link to a lookup page, yet does not sign the PDF bytes itself. Conversely, signing a data payload does not automatically guarantee every line rendered on a PDF matches that payload. It is essential to lock down exactly which artifact is verified and what users are guided to understand from the result.

## 4. Designing the Signing Contract Before Calling Signing APIs

A signing profile must describe at least:

```text
Document type and intended purpose
Format/version and size limits
Which fields or bytes lie within signature scope
Serialization/canonicalization rules
Approved algorithm, parameters, and provider
Source for selecting signing keys and verification keys
Issuer, audience/context if the use case needs them
Timestamps, validity, status, and anti-replay if needed
Error behavior and published outcome set
```

Do not expose an endpoint privileged to sign arbitrary client-submitted bytes and treat it as a certificate issuance service. Permission to use the private key must follow authorized business commands: eligible learner, valid course, right issuer, and authorized actor.

For the sample certificate, the service should build validated data from authoritative sources and serialize per profile. Clients may request certificate issuance for an eligible case; they must not choose `issuer`, keys, or completion criteria themselves and hand them to the signer to stamp.

An arbitrary-data signing use case might be valid in another product, yet carries a different permission model and objective. Do not reuse a certificate-issuance key as a general-purpose signing key for integration convenience.

## 5. Which Bytes Are Signed and Which Bytes Are Verified?

Signature algorithms process data according to defined inputs. If two parties construct different bytes from an object that looks identical, verification can fail or the application layer may interpret different content.

### 5.1. Two Contract Choices to Distinguish

| Choice | Contract | Control points |
| --- | --- | --- |
| Sign exact payload bytes | Preserve and verify the exact signed payload | Do not parse then re-serialize before verify if that alters bytes |
| Sign canonical representation | Both sides produce identical standard representation before crypto | Canonicalization rules, parsers, and data domains must align |

JSON can vary in property order, whitespace, or number formatting while looking equivalent at an application layer. RFC 8785 defines the JSON Canonicalization Scheme for a deterministic JSON representation under specific constraints. It is not merely an arbitrary runtime "sort keys then stringify" operation. [RFC 8785: JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785.html).

If choosing JCS, use compliant implementations and test vectors while obeying the scheme's data domain. Do not normalize Unicode, dates, or numbers under custom rules unknown to the other party. Canonicalization defines representation; it does not replace business validation of fields.

### 5.2. Critical Metadata Must Be Authenticated

Signature formats may have protected metadata and unprotected metadata. The signing profile must specify where items like algorithm/profile and key identifier reside; do not assume every field in an envelope falls inside the signature.

JWS is an example format representing content protected by a signature or MAC, with rules for protected headers and signing inputs. If the goal is asymmetric signatures, select the exact algorithm family and library per profile, prohibiting clients from switching to MAC or unsigned modes. [RFC 7515: JSON Web Signature](https://www.rfc-editor.org/rfc/rfc7515.html).

Do not assemble JWS bytes manually using a generic signing helper and claim standard compliance. Likewise, PDF, XML, or other containers have distinct rules requiring matching libraries and validation.

### 5.3. Data Used Must Be the Data That Was Verified

After verifying, do not take a different object copy sent by the request to display or grant permissions. With detached signatures, bind the exact payload and signature of the same artifact, never letting an unprotected `displayPayload` field dictate what appears on screen.

For structured formats, avoid parsers interpreting duplicate fields, aliases, numeric types, or reference positions differently. A valid signature over one section of a document may not protect the section business code actually reads.

## 6. Public Keys Need an Independent Trust Source

Verifying with a public key taken directly from the sender's file only shows the signature matches that key. It does not bind the key to an issuing organization the system trusts.

Three models typically require consideration:

| Model | Trust source | Operational requirements |
| --- | --- | --- |
| Configured public key registry | Approved issuer–purpose–key mapping | Distribution, rotation, revocation, and protecting registry edit permissions |
| PKI/X.509 | Trust anchors and certificate path validation | Appropriate issuer/key usage/validity, policies, and revocation status |
| Discovery mechanism of a chosen protocol | Pre-established trusted root issuer/endpoint | HTTPS, allowlists, caching, rotation, and bounding key lookups |

RFC 5280 describes the X.509 profile and certificate path validation procedure. A self-signed certificate or a chain bundled with a document does not become a trust anchor by default. [RFC 5280: PKIX Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280.html).

### 6.1. `keyId` Is Only a Selector Within a Permitted Namespace

If an envelope carries `keyId`, the verifier uses it to look up within the key set locked down for that issuer and purpose. Never turn `keyId` into a filesystem path, arbitrary query, or unrestricted network URL.

For headers referencing external keys/certificates, never auto-fetch from arbitrary client-supplied addresses. Follow approved discovery mechanisms and network policies; bundled certificate material remains only a candidate requiring trust validation.

A valid key for tenant A does not automatically authorize signing for tenant B. Registries and payloads must bind keys to corresponding issuers/purposes rather than keeping a single public key list usable across all documents.

## 7. Java Example: Signing and Verifying Exact Bytes with Ed25519

Java provides the `Signature` API initialized with private/public keys, feeding data via `update`, followed by `sign` or `verify`. [Oracle Java 17: Signature](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/Signature.html).

The following example uses an illustrative Ed25519 profile with a 64 KiB payload limit. Algorithm names are application-chosen constants, not taken from envelopes. Java has standard name `Ed25519`; deployed provider capabilities and modes must still be confirmed per environment. [Oracle: Standard Algorithm Names](https://docs.oracle.com/en/java/javase/17/docs/specs/security/standard-names.html#signature-algorithms), [RFC 8032: EdDSA](https://www.rfc-editor.org/rfc/rfc8032.html).

```java
import java.security.GeneralSecurityException;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.util.Objects;

public final class Ed25519SignatureExample {
    private static final String ALGORITHM = "Ed25519";
    private static final int MAX_MESSAGE_BYTES = 65_536;
    private static final int SIGNATURE_BYTES = 64;

    public static byte[] signBytes(byte[] message, PrivateKey signingKey)
            throws GeneralSecurityException {
        byte[] exactMessage = boundedCopy(message);
        Objects.requireNonNull(signingKey, "Signing key required");

        Signature signer = Signature.getInstance(ALGORITHM);
        signer.initSign(signingKey);
        signer.update(exactMessage);
        return signer.sign();
    }

    public static boolean verifyBytes(
            byte[] message,
            byte[] signatureBytes,
            PublicKey trustedVerificationKey
    ) throws GeneralSecurityException {
        byte[] exactMessage = boundedCopy(message);
        Objects.requireNonNull(signatureBytes, "Signature required");
        Objects.requireNonNull(trustedVerificationKey, "Trusted key required");
        if (signatureBytes.length != SIGNATURE_BYTES) {
            return false;
        }
        byte[] exactSignature = signatureBytes.clone();

        Signature verifier = Signature.getInstance(ALGORITHM);
        verifier.initVerify(trustedVerificationKey);
        verifier.update(exactMessage);
        return verifier.verify(exactSignature);
    }

    private static byte[] boundedCopy(byte[] message) {
        Objects.requireNonNull(message, "Message required");
        if (message.length == 0 || message.length > MAX_MESSAGE_BYTES) {
            throw new IllegalArgumentException("Message outside example limits");
        }
        return message.clone();
    }

    private Ed25519SignatureExample() {}
}
```

This code only illustrates the primitive over exact input bytes; it does not implement JWS, PDF signatures, or a complete certificate issuance service. Do not hash the payload yourself with an arbitrary algorithm and feed the digest into this helper unless the signing profile specifies that; doing so changes the signed message.

`trustedVerificationKey` must be supplied by a verified trust resolution layer. The Java method cannot know whether a caller-supplied public key actually belongs to the school. Likewise, permission to invoke `signBytes` must be protected by business services and private key permissions.

The 64 KiB limit is an example policy for small certificate payloads, not a limit for all digital signatures. Signature objects are created per operation in the example; do not share a stateful instance across concurrent requests.

When `verify` returns false or throws an error, the integration layer must reject the artifact per contract. Never catch exceptions and treat content as valid to preserve document readability.

## 8. Verification Workflows Must Lead to Business Decisions

A sample pipeline for documents from external sources:

```text
Bound request/artifact size
→ parse minimal envelope with bounded parser
→ check required format/profile and metadata
→ resolve verification key in permitted trust registry
→ verify exact signing input of the format
→ parse/validate payload per profile schema
→ check issuer, purpose, timestamps, and status
→ check use-case permissions/conditions
→ use the exact data that was verified
```

Some formats require parsing or canonicalizing payloads before the cryptographic step; in those cases, parsers and canonicalization must be bounded and profile-compliant. Never interpret the parsing step as trusting the content, and never execute arbitrary extensions from unverified data.

### 8.1. Separating Cryptographic Results from Acceptance Results

| Individual result | Meaning | Must not be inferred |
| --- | --- | --- |
| Signature matches public key | Data passes verification with the supplied key | Key belongs to a trusted issuer or artifact is still valid |
| Key accepted by trust registry | Key belongs to permitted scope/purpose | Whether payload matches the right course or learner |
| Payload matches schema and context | Fields satisfy locked-down contract | Certificate has not been revoked at time of use |
| Document still valid per policy | Time/status checks pass | Current actor has permission to perform every action using the document |
| Use case accepts | All conditions of the specific operation pass | Document may be used for another purpose in the future |

A lookup page may need to display a human-friendly conclusion, yet internally should distinguish verification layers to diagnose root causes accurately. Avoid having a single boolean `valid` interpreted differently by every service.

### 8.2. Do Not Let Unverified Metadata Expand Algorithms

Algorithm identifiers in artifacts may only be checked against profile and corresponding key-type allowlists. Never call `Signature.getInstance` with an arbitrary client-supplied string. If multiple profiles must be supported, profile–algorithm–key-type mappings must be managed by trusted configuration.

For formats supporting both signatures and MACs, avoid confusing a public key for a MAC secret or accepting unsigned modes for a use case requiring asymmetric signing. Chosen protocol libraries still require configuring algorithm policies and purpose-appropriate keys.

Unsupported formats or keys must produce clear rejections. Do not try a list of weaker modes or skip verification after one verification attempt fails.

## 9. Validity, Revocation, and Freshness Are Separate Requirements

### 9.1. Signatures Do Not Automatically Expire

A verification check can still return true after the business date when a document should stop being accepted. Fields like `issuedAt`, `validUntil`, audience, or purpose hold force only if protected inside the signing contract and properly checked by recipients.

Time sources, allowed clock skew, timezone handling, and exact expiration-boundary conditions must be finalized. Never let a client send current time to the server to decide whether a certificate remains valid.

For string-formatted timestamps in payloads, parsers must follow the profile's published format rather than guessing multiple representations causing consumer discrepancies. Validity windows must also align with document types and issuer authority.

### 9.2. Three Status Types Often Conflated as "Certificate"

In this scenario, distinguish:

- A course completion certificate is a business object that may be revoked due to rescinded results or erroneous issuance.
- An X.509 certificate, if used, is a structure binding a public key to PKI information and policies.
- A signing key has its own usage lifecycle, including rotation, signing retirement, or compromise.

A learning certificate can be revoked while the signing key remains healthy. A rotated signing key does not automatically invalidate all older certificates. Acceptance policies must describe these relationships rather than collapsing them into an ambiguous `revoked` flag.

### 9.3. Offline Verification Has Limits on Current Status

Offline verification can verify signatures and bundled data against a pre-distributed trust model. It cannot automatically learn about a just-occurred revocation without sufficiently fresh status data.

If online status checks are required, finalize authoritative status sources, channel authentication, timeouts, cache TTLs, and behavior when unreachable. `STATUS_UNKNOWN` must never flip to "confirmed not revoked" merely to keep screens green.

A use case may permit viewing content without accepting it as proof for a sensitive action when status is unknown. Decisions must be documented in policy rather than hidden inside a library fallback.

### 9.4. Replay Depends on Document Type

A public certificate can be verified many times; that is usually the intended functionality. Conversely, a one-time approval message or partner command may require an event ID, nonce/challenge, TTL, and server-side processed state.

A signature authenticating a message does not automatically prevent replaying a valid message. If one-time use is required, marking as used must maintain consistency across concurrency and retries while binding the exact operation/object.

Never add a nonce symbolically while skipping recipient verification. Likewise, assigning a unique `certificateId` does not turn a repeatedly verifiable certificate into a single-use voucher.

## 10. Signing Key Lifecycle and Long-Term Verifiability

### 10.1. Restrict Signing Permissions Before Protecting Key Material

Private keys must never be hard-coded, placed into source repositories, logged, or distributed to parties needing only verification. KMS/HSM or environment-appropriate key protection can be used; using identities must be scoped to exact keys and exact operations.

However, an HSM cannot stop a service permitted to sign from issuing wrong certificates. If the service is compromised or accepts unauthorized commands, an attacker can invoke the legitimate signing API itself. Business command controls, key purpose separation, quotas, and auditing are required.

Never use the same private key across dev and production environments or across purposes lacking identical trust boundaries. Verifiers must distinguish issuers and purposes instead of accepting any artifact matching any key ever seen in the system.

### 10.2. Rotation Requires Plans for Both Signers and Verifiers

When switching to a new key, newly issued data uses the active key version. Old public keys may need to remain in the trust registry for documents still accepted under policy.

Do not delete old public keys from all consumers merely because that private key stopped signing. Nor keep a key in active-signing state indefinitely merely because historical documents need verification. The two permissions have different lifecycles.

Registries must link key IDs with issuer, purpose, algorithm/profile, timestamps, and usage states. Distributing changes to consumers requires revisions and reconciliation capability, especially for offline verifiers or caching partners.

### 10.3. Compromise Differs from Scheduled Rotation

When a private key is exposed, an adversary can forge valid signatures under that key. Changing keys only for new documents does not address which artifacts were issued illegitimately or must stop being accepted.

A plan is needed to contain impact, halt signing permissions, update trust/status, identify affected artifacts, and reissue per business rules if needed. Signer logs aid investigation yet do not prove by default that every off-log signature is forged if logging is incomplete.

An `issuedAt` field inserted by the signer is not independent proof of when the signature was created. Anyone holding a compromised private key can set a past timestamp in a new payload.

If long-term verification requires proof that data existed before a point in time, a trusted timestamp mechanism under an appropriate profile can be used. RFC 3161 describes the Time-Stamp Protocol and TSA services for such evidence; timestamps still require verification under a separate trust model. [RFC 3161: Time-Stamp Protocol](https://www.rfc-editor.org/rfc/rfc3161.html).

A timestamp does not prove the signer had business authority or that certificate contents are truthful. It adds one type of temporal evidence rather than replacing the full verification chain.

## 11. Operations, Errors, and Auditing

### 11.1. Block Errors Without Skipping Verification

| Error | Behavior to specify |
| --- | --- |
| Signature mismatch or malformed | Reject artifact; do not use payload as verified |
| Unknown key ID or untrusted issuer | Do not auto-trust bundled keys; no out-of-policy discovery |
| Unsupported algorithm/profile | Reject; no downgrade or switch to unsigned mode |
| Signer/KMS unavailable | Do not issue unsigned certificates and report issuance success |
| Status source unreachable | Result follows unknown policy; never fake valid conclusions |
| Parser/canonicalization error | Never verify an alternate representation and use unverified content |

The HTTP layer may aggregate messages to limit internal disclosure. Observability still needs reason codes distinguishing integrity, trust, expiry, revocation, and availability to respond properly.

### 11.2. Bound Resources Before Expensive Operations

Verifiers accepting untrusted input must bound artifact size, structural depth, signature/certificate counts, key ID lengths, and discovery costs. Never let a tiny file trigger unbounded network fetches or unlimited candidate key sets.

Signers need rate limits/quotas by operation and authorized actor. This protects service capacity and helps detect key abuse, yet does not replace checking whether a learner actually completed the course.

### 11.3. Auditing Records Operation Meaning

An issuance event can correlate certificate ID, actor/workload, issuer, profile, key version, payload digest, and business outcome. Do not log private keys, passwords, or entire learner datasets merely to diagnose signatures.

Payload digests in audits aid content reconciliation per design, yet edit permissions and integrity of audit logs themselves must also be protected. A digest stored in logs that an adversary can also modify creates no independent proof.

Public verification must also restrict returned data. A certificate's signature does not automatically grant permission to query entire academic records or use an endpoint to harvest learner information in bulk.

## 12. Verifiable Security Requirements Set

| ID | Sample requirement | Acceptance evidence |
| --- | --- | --- |
| SR-SIG-01 | Each signed document type has finalized purpose, format/profile, data scope, and issuer | Signing contract and trust/use-case matrix |
| SR-SIG-02 | Signers sign only data passing authorized business commands; never act as arbitrary byte-signing oracles | Wrong actor/object cases and key service call-path checks |
| SR-SIG-03 | All acceptance-relevant fields and necessary metadata lie in signing input per profile | Cross-check protected data against business decisions |
| SR-SIG-04 | Both sides agree on bytes/canonicalization; never use re-parsed objects outside contract representations | Test vectors and serialization discrepancy cases |
| SR-SIG-05 | Verification keys come from an approved trust model bound to issuer/purpose; never trust bundled keys blindly | Self-generated key, unknown issuer, and cross-tenant key cases |
| SR-SIG-06 | Algorithms and key types are allowlisted; never accept out-of-profile or unsigned modes | Unknown algorithm, unsigned mode, and mismatched key type cases |
| SR-SIG-07 | Consumers use only the exact data verified and validated | Detached payload, mismatched display object, and unprotected field cases |
| SR-SIG-08 | Validity, revocation status, and unknown states are handled per policy | Expired, revoked, status-source error, and time-boundary cases |
| SR-SIG-09 | One-time-use messages bind freshness and handle replay consistently | Replay, retry, and concurrency cases |
| SR-SIG-10 | Private keys are protected and separated by purpose/environment; least-privilege signing is audited | Key identity matrix and denied workload cases |
| SR-SIG-11 | Rotation/compromise plans cover new issuance and historical document verification | Key swap drills, registry updates, and artifact reconciliation |
| SR-SIG-12 | Parser, verify, or signer errors never lead to accepting/issuing unsigned artifacts | Controlled fault injection and state readback |
| SR-SIG-13 | Verifiers/signers bound resources, discovery, and log data | Oversized input, many candidate keys, and telemetry checks |

SR-SIG-09 applies only to messages requiring single use; repeatedly verifiable certificates must not accidentally be consumed on the first lookup. Requirements must follow each use case's goals rather than copying one replay mechanism onto every artifact type.

If the project requires provider validation, a specific signature format, or long-term verifiability, add gates matching that exact environment. An algorithm name appearing in a standard does not prove every library build and application configuration meets deployment requirements.

## 13. Designing Verification Evidence

This section describes how to verify a product implementation; it does not claim the tests below were executed in this lesson.

### 13.1. Test Case Matrix

| Case | Data/action | Expectation |
| --- | --- | --- |
| S1 | Valid artifact from trusted issuer/key | Passes verification layers and accepted for right use case |
| S2 | Alter `learnerRef`/`courseId` inside signed portion | Verification fails or artifact rejected per format |
| S3 | Alter one signature byte or truncate signature | Rejected; no unsigned fallback |
| S4 | Generate own key and send public key with document | Does not become a trusted issuer merely because signature matches self-sent key |
| S5 | Real key belonging to a different issuer/tenant/purpose | Rejected by trust/context |
| S6 | Change algorithm or request unsigned mode | Rejected per profile before accepting data |
| S7 | Alter JSON whitespace/key order | Outcome matches raw-byte or canonical contract chosen, no flexible guessing |
| S8 | Payload with duplicate fields, wrong types, or over-limit sizes | Blocked by parser/schema; no dual business interpretations |
| S9 | Valid signature with unsuitable purpose or audience | Not used for current operation |
| S10 | Expired, revoked, or unknown-status artifact | Outcome follows policy; not collapsed to valid just because `verify=true` |
| S11 | Signer/KMS fails during issuance | Does not create issued state paired with unsigned artifact |
| S12 | Rotate keys while retaining acceptance for old certificates | Signer uses new key; verifier handles history per policy |
| S13 | Replay a one-time-use message | No repeated side effects; retries follow contract |
| S14 | Displayed content differs from verified payload | Does not publish valid conclusion for unprotected portion |

S7 must have expectations tailored to the format choice. With the exact-byte Java signing helper in this lesson, changing bytes changes the input. With a proper JCS profile, canonically equivalent representations verify identically after canonicalization; never mix both contracts in one test.

### 13.2. Must Test Untrusted Trust Anchors Even When Verification Succeeds

A test that generates a key pair, signs, and verifies with that pair's public key is a primitive happy-path check. Case S4 must prove the application rejects a new key pair self-generated by the sender as an authoritative issuer.

Similarly, case S5 proves issuer/purpose boundaries. If a verifier simply tries every known public key and accepts whichever verifies, boundaries across issuers, tenants, and purposes can vanish.

### 13.3. Test Exact Time Boundaries and Status

Use controllable time sources in the test environment to test before, at, and after validity boundaries. Never alter production clocks to run expiry cases.

For online status, test stale caches, status service timeouts, and revocation events occurring after signature issuance. Outcomes must reflect exact validity/update windows committed by policy, without promising immediate revocation if consumers are offline or caches remain live.

If trusted timestamps exist, include valid/invalid timestamp, wrong TSA trust, and mismatched timestamp data cases. A time field inside the payload does not replace independent time-evidence checks.

### 13.4. Observe Side Effects and Data Actually Used

Read back issuance state after a signer failure to ensure no certificate was marked successful while lacking a valid artifact. For one-time messages, verify side effects occur strictly under settled retry semantics.

For verification screens, reconcile displayed learner/course/issuer against the exact verified portion. A "signature valid" badge sitting next to content pulled from an unprotected object is a design flaw even if the cryptographic check itself passed.

## 14. Assumptions to Eliminate

**"The public key is inside the file, so trust information is sufficient."** Files supply only a key candidate. Independent trust sources and issuer/purpose scopes are required.

**"Signed means the data is confidential."** Signatures do not encrypt content. Public verification requires separate decisions on disclosed fields.

**"`Verify=true` is a license to execute any action."** Context, timestamps, status, and business permissions for the specific operation must all be checked.

**"A signer in an HSM cannot issue wrongly."** HSMs protect key material and operations per their mechanisms; services permitted to invoke signing still need authorization and authoritative data.

**"An `issuedAt` field proves when the signature was created."** Fields set by key holders are not independent timestamps, especially after compromise.

**"Renaming a JSON field does not affect signatures."** That depends on the signing contract. Exact signed bytes or canonical representations must be specified.

**"Rotation means deleting all old public keys."** New signing authority and historical document verification are two separate lifecycles requiring separate management.

**"Counting successful verifications suffices for auditing."** Audits must link issuer, profile, artifact, and use-case acceptance decisions within allowed data limits.

## 15. Applied Exercise

A platform issues PDF certificates alongside a signed JSON payload. The lookup page receives payload, public key, and a separate `displayName` field from the client, then displays "valid" if verification returns true. The signing key is about to rotate and a partner wants to verify offline for several years.

Propose an alternative design:

1. Choose the artifact and exact protected fields; describe the relationship between PDF, payload, and lookup results.
2. Define the trust model for issuer/keys and how unauthorized self-sent public keys are rejected.
3. Choose a raw-byte or canonical/protocol profile, along with parser and protected metadata requirements.
4. Separate cryptographic verification results from expiry, revocation, purpose, and acceptance decisions.
5. Create a rotation/compromise plan and describe offline verifier limitations regarding current status.
6. Write three requirements and acceptance cases proving it is impossible to display data differing from the verified portion.

The output must show what data is signed, who has authority to sign it, and why recipients accept it in a concrete scenario. Digital signatures become a meaningful control when cryptographic verification is bound to clear trust, context, key lifecycles, and business decisions.
