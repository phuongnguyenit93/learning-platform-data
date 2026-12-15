# Key compromise and signature validity

## 1. When a signing key is leaked, is a digital signature still valid?

**Key compromise** is a situation in which the confidentiality or control of a cryptographic key is no longer assured. For **digital signatures**, what is especially dangerous is that the **private signing key** can be stolen, copied, derived, or illegitimately used through a signing service. When that happens, an unauthorized party can create signatures that look indistinguishable from those of the rightful owner.

**Signature validity** must be evaluated across **multiple layers**. After a private key leaks, an old signature may still **verify mathematically**, yet that **does not prove by itself** that the signature was created by the legitimate entity or before the compromise occurred. Whether to continue trusting and accepting a signature also depends on timing, independent evidence, certificate/key status, policy, and intended use.

Example: a contract-signing system uses private key `signing-v1`. On 10/08, the organization discovers an account with signing rights was compromised on 06/08. Using public key `verification-v1`, a contract signed on 02/08 may still return `Verify = true`. Yet a forged contract signed by the attacker on 08/08 may also return `Verify = true`. A verifier cannot look only at those two results to determine which contract was issued by the legitimate entity.

This lesson belongs to the **Digital signatures** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module. Its content connects asymmetric cryptography, key lifecycle management (generation, provisioning, storage, usage, rotation, revocation, destruction), KMS/HSM, access control, and auditing; while explaining the roles of symmetric cryptography, MACs, and envelope encryption in protecting digital signature systems.

After this lesson, you can:

- Distinguish a **cryptographically valid signature** from a **trusted/accepted signature**.
- Analyze the impact of a compromised private key on signatures **before, during, and after** the suspected leak time.
- Explain the roles of **trusted timestamps**, X.509 certificates, PKI, CRL/OCSP, key registries, and long-term archival evidence.
- Design **key rotation, revocation, re-issuance**, and incident response workflows when a signing key is suspected compromised.
- Apply verification policies suited for **JWT/JWS, digitally signed documents, software artifacts**, and business transactions.
- Understand a Java example separating **Ed25519 signature verification** from **trust evaluation**.

## 2. Three layers to check when evaluating a signature

A result of `verify(signature) = true` is a necessary step, yet normally insufficient to conclude a signature can be accepted.

| Evaluation layer | Question to answer | Example |
| --- | --- | --- |
| **1. Cryptographic validity** | Does the signature match the **exact message bytes**, algorithm, and public key under consideration? | Ed25519 verification returns `true`. |
| **2. Trust validity** | Whom does the public key belong to; is the certificate/issuer trusted; is the key revoked, compromised, or outside its usage scope? | Publisher public key fetched from a key registry or trusted certificate chain. |
| **3. Application/business validity** | Is the signer permitted to issue this artifact type, is data unexpired, are rights and context right, is the artifact revoked/replayed? | JWT has matching `aud`, is unexpired, and is not on a revocation list. |

If a signature fails layer 1, reject at the cryptographic step. If it passes layer 1 yet lacks evidence at layer 2 or layer 3, the system **must not automatically infer "trusted."**

```mermaid
flowchart TD
    A["Receive message + signature + metadata"] --> B["Select verification key from trusted source"]
    B --> C["Verify exact bytes and algorithm"]
    C --> D{"Cryptographic validity?"}
    D -- "No" --> X["Reject"]
    D -- "Yes" --> E["Check key status, PKI, timing, evidence"]
    E --> F{"Sufficient trust evidence?"}
    F -- "No" --> U["Insufficient evidence / manual review"]
    F -- "Yes" --> G["Check purpose, permissions, expiry, replay, policy"]
    G --> H{"Meets application requirements?"}
    H -- "No" --> X
    H -- "Yes" --> I["Accept per policy"]
```

**Note on terminology:** in some products, `valid` refers strictly to the signature math; in others, it combines the certificate chain, revocation status, and other checks. When reading logs or APIs, explicitly determine **at which layer** `valid` applies, avoiding treating a Boolean flag as the final word for all cases.

### 2.1. Digital signatures are neither encryption nor HMAC

- **Asymmetric digital signatures:** private key generates signature; corresponding public key verifies. Public keys are usually non-secret yet must come from a trusted source.
- **Symmetric encryption:** the same DEK can use AES-GCM to encrypt/decrypt data; KEK in KMS/HSM protects the DEK. They are **not** digital signature signing keys/certificates.
- **HMAC/MAC:** parties sharing a secret can both create and verify MACs; signer attribution differs from asymmetric signatures.
- **AEAD authentication tag:** protects ciphertext and AAD under an encryption key; does not replace digital signatures when multiple parties must verify without being permitted to sign.

A system may simultaneously use **AES-GCM + envelope encryption** to keep documents confidential and **Ed25519/RSA-PSS/ECDSA** to sign manifests or encrypted documents. If the private signing key leaks, **rotating the KEK** of the encryption layer does not resolve the loss of signature trust; handle the exact key type that was compromised.

## 3. Forms of key compromise and attack paths

"Key compromise" is more than a private key file appearing in Git. Distinguish **compromised key material** from **compromised key usage permissions**:

| Scenario | Attacker's capability | Priority measure |
| --- | --- | --- |
| **Private key bytes/seed copied** | Can sign outside the system even after API permissions are revoked; can forge signatures with old key while verifiers still trust it. | Stop trusting or revoke key per policy, replace key pair, analyze timelines and artifacts. |
| **Service account with `Sign` access compromised** | Can invoke KMS/HSM to create signatures within permission scope even though private key is non-exportable. | Block identity/session, inspect `Sign` logs, restrict approval flows. |
| **Key policy/IAM modified illegitimately** | Can grant signing rights to another identity, disable auditing, or manipulate lifecycle. | Revoke grants, protect privileged admin access, restore policy, and audit history. |
| **Trusted public-key registry/JWKS altered** | Can make verifiers accept signatures signed with another key pair controlled by the attacker. | Restore registry from trusted source, audit trust anchor changes and token scope. |
| **CA or trust anchor compromised** | Can broadly undermine trust across many certificates/issuers, not just one application key. | Follow PKI incident response, analyze trust chains, and distribute replacement anchors. |
| **Signing system input tampered with** | Can cause the legitimate private key to sign content unintended by the subject without exporting the key. | Authenticate content/intent before signing, verify approvals, and retain transaction evidence. |

**HSMs and non-exportable private keys** lower the risk of copying key material, yet cannot stop all **unauthorized API signing**. Policies must protect keys, key-using identities, signed-content approval paths, and permissions to update trusted public keys.

Warning signs to monitor: anomalous spikes in `Sign` volume, requests outside normal hours or network origins, unapproved new `Sign` grants, out-of-process key exports, modified key registries, firmware signed from unfamiliar pipelines, or signatures for content lacking valid orders/transactions.

### 3.1. Suspected compromise vs. confirmed compromise

- **Suspected compromise:** suspicious indicators exist, yet insufficient proof confirms key material or signing rights were hijacked. Apply risk-appropriate isolation while preserving evidence.
- **Confirmed compromise:** credible evidence confirms key material leaked or signing rights were abused. Re-evaluate trust scope and execute the corresponding revocation/replacement plan.
- **Unknown compromise time:** evaluate across a **plausible time range** and each evidence source's reliability, never treating discovery date as the start of exposure by default.

An event might involve only a signing caller account without proving the private key was copied. Still, signatures produced while that account was compromised may be untrustworthy in terms of **authorization**, even if the HSM successfully protected the secret material.

## 4. How does the compromise timeline affect signatures?

Consider an illustrative scenario:

```text
01/08  Private key v1 is used normally.
03/08  Document A is signed; carries an independent trusted timestamp at signing.
06/08  Earliest evidence suggesting signing permissions may have been compromised.
08/08  Document B appears, self-declaring "signed on 02/08".
10/08  Organization detects the incident, blocks permissions, and starts investigating.
11/08  Key v1 is revoked/marked untrusted; v2 begins being used.
```

```mermaid
flowchart LR
    A["03/08: signature A + trusted timestamp"] --> B["06/08: suspected start of compromise"]
    B --> C["08/08: signature B without independent time evidence"]
    C --> D["10/08: detection, isolation"]
    D --> E["11/08: revoke v1, switch to v2"]
```

Signatures A and B may **both verify mathematically** with public key v1. However:

- **Document A** has independent, trusted time evidence prior to the suspected compromise point; there is a **basis to evaluate** the historical signature per policy if conditions on algorithm, trust chain, certificate status, and related evidence all pass.
- **Document B** has only a date field declared by the document itself. An attacker holding private key v1 can backdate it and sign after stealing the key. **Self-declared dates do not prove** the signature was created before 06/08.
- **Signatures after revocation** may still yield `Verify = true`, yet generally must be rejected in new trust flows unless a specially evaluated policy exception allows them.

Never conclude "all signatures before discovery date are valid" or "all historical signatures become invalid the instant the CA publishes revocation." Both extremes ignore **timing, evidence, and policy**.

### 4.1. Cryptographic validity does not change merely due to revocation

An Ed25519 verification can be written:

\[
\operatorname{Verify}(pk, M, S) = \text{true}
\]

If public key `pk`, message bytes `M`, and signature `S` stay unchanged, updating a revocation list or IAM state **does not automatically flip that mathematical check to false**.

What changes is the **trust decision** on `pk` and whether to accept signature `S` in the given context. Separating these two layers enables accurate auditing and avoids designing verification systems around a single ambiguous `signatureValid` flag.

### 4.2. Self-declared signing times are not independent time evidence

`signedAt`, `iat`, a date inside a PDF, the signing machine's clock, or a signer-app-generated timestamp can all be controlled by whoever hijacked the private key or signing account.

Even when `signedAt` is **included in the signed data**, an attacker holding the key can sign a forged date field. Thus, when assessing signatures affected by compromise, **time evidence from an independent, trusted source is required**, not merely a timestamp attested by the compromised private key.

## 5. Trusted timestamps and evidence a signature existed before an incident

A **trusted timestamp** is evidence supplied by a trusted time authority/mechanism binding a digest or artifact to a point in time under a defined protocol. For instance, the **Time-Stamp Authority (TSA)** model in RFC 3161 issues a signed token certifying that a data footprint existed at the relevant time.

A conceptual workflow:

```mermaid
sequenceDiagram
    participant S as Signing service
    participant T as Trusted TSA
    participant A as Evidence archive
    participant V as Future verifier
    S->>S: Generate digital signature on document
    S->>T: Send appropriate message imprint / digest
    T-->>S: TSA-signed timestamp token
    S->>A: Store document, signature, token, certs, and revocation evidence
    V->>A: Retrieve historical evidence
    V->>V: Verify signature, TSA token, and trust status per policy
```

**A trusted timestamp does not "cure" a compromised private key.** If an independent timestamp is obtained **after** an attacker already gained signing access, the attacker can still forge a signature and request a valid timestamp for that very forgery. A timestamp's value lies in **upper-bounding when an artifact existed** and cross-checking against evidence of the compromise window.

To use time evidence, the verifier must check at minimum:

1. Was the timestamp token created for the **exact signature/artifact being evaluated**?
2. Are the TSA's signature and algorithm valid; is the TSA certificate/source in the policy-trusted set?
3. Do the token's time, structure, and trust chain align with the protocol and evaluation point?
4. Is the timestamp **prior to the credibly established start of compromise**?
5. Is there any evidence the TSA, the TSA's key, source data, or evidence archive was tampered with?

Sometimes a timestamp binds to the **signature**, other times to the **document** or another evidence structure. Evaluation depends precisely on **what object the timestamp protects**; never assume all timestamp types mean the same thing.

### 5.1. Not every log timestamp is trustworthy

Application logs like `signed_at=...` help investigations, yet if a compromised account can alter logs, they fail as independent evidence. Factors raising trustworthiness include time synchronization, centralized logging with minimal edit rights, tamper-resistant retention, log signing/attestation, log replication to another trust domain, and cross-checking against transaction receipts.

Still, **no single evidence source is always enough**. Evaluate the independence, modifiability, creation time, integrity, and acceptance policy of each evidence type.

### 5.2. Long-Term Validation (LTV)

Digitally signed documents may need verification years later when the signing certificate has expired or original OCSP/CRL endpoints are gone. To support historical evaluation, long-term signature archives preserve:

- The signature, signed document/bytes, and **signature format**.
- Signer's certificate and **related certificate chain**, per standard.
- Certificate status evidence at the evaluation time: **CRL, OCSP**, or another protocol-specified mechanism.
- Trusted timestamp and timestamp verification evidence.
- Algorithm info, key ID/version, policy, evidence renewals, and trust origin.

In formats like PAdES, XAdES, or CAdES, evidence packaging and long-term validation rules depend on the specific profile. **LTV is not merely keeping a signed PDF file.** If algorithms or hash functions weaken over time, evidence renewal or attested archival under applicable standards may be required.

## 6. X.509 certificates, revocation, and impact of key compromise

In PKI systems, an X.509 certificate binds a **public key** to an identity/attributes under a CA signature. Checking a certificate-backed document signature usually requires evaluating the entire **trust chain**, validity period, usage purpose, and revocation status.

### 6.1. What does revocation mean?

**Certificate revocation** is an announcement by a CA or authoritative system that a certificate **should no longer be trusted** under policy conditions. One revocation reason may involve **key compromise**; others include cessation of operation, supersession, or privilege changes.

Common channels for status retrieval include:

- **CRL (Certificate Revocation List):** list of revoked certificates published and signed by a CA.
- **OCSP (Online Certificate Status Protocol):** query/response mechanism for certificate status; responses must be authenticated and evaluated for status freshness.
- **Key registry/JWKS status:** for non-certificate systems, organizations can manage signing key status in an internal trust source; representation and effect differ from traditional PKI.

An OCSP `good` response is not absolute proof a private key has never leaked, and a `revoked` status must be interpreted under **verification-time policies**. Never equate the revocation publication date with the exact date the key first leaked.

### 6.2. Revocation time, compromise time, and signing time

| Timestamp | Meaning | Limitations |
| --- | --- | --- |
| **Signing time** | When the signature was created per available evidence | Self-declared values can be forged; distinguish from trusted timestamps. |
| **Compromise time** | When key/signing-access hijacking is suspected or confirmed to have started | Often **unknown precisely**; may only narrow to a time window. |
| **Detection time** | When the organization became aware of the incident | Can trail actual exposure by days. |
| **Revocation time** | When revocation status was published by CA/issuer or took effect per protocol | Need not coincide with start of compromise. |
| **Verification time** | When a current verifier executes verification | Must specify whether evaluating **as of now** or **at a historical time**. |

Some ecosystems supply extra metadata on when a key became invalid, such as a suspected compromise date field in revocation notices. Whether it is usable depends on the CA, profile, data trustworthiness, and verification rules. Never assume every PKI library automatically draws accurate historical signature conclusions from a single CRL alone.

### 6.3. When can a pre-compromise signature be accepted?

A signature may continue to be **evaluated as trustworthy for historical purposes** if, under applicable policy:

1. The signature is cryptographically valid over exact bytes and algorithm.
2. Public key/certificate binds to the right subject and purpose.
3. Trusted evidence shows the signature existed **before a credibly established compromise point**.
4. Certificate status, trust chain, validity period, and conditions at the relevant historical point all pass.
5. No other evidence indicates signer coercion, unauthorized signing-system use, or document manipulation.
6. Legal, industry, organizational, or protocol policies permit accepting that historical signature.

These are **evaluation conditions**, not a guarantee that every signature timestamped before suspected compromise is automatically valid. Depending on signature type, standards, and regulations, the system may need to reject or require extra investigation.

### 6.4. Verifying when CRL/OCSP sources are unavailable

Verifiers need an explicit policy for **missing status data**: reject, defer evaluation, use suitable archived evidence, or apply standard-permitted methods. Never default an OCSP timeout to `good` or silently decide `valid` just to avoid operational errors.

Monitor CRL/OCSP validity windows, issuing sources, authenticating signatures, cache states, data recoverability, and outage decisions. Align these with **protocol and risk level**, avoiding a single blanket rule for all digital signatures.

## 7. Decision matrix after detecting private key compromise

The matrix below is an **illustrative technical guide**; real systems must apply specific trust standards and policies.

| Case | Math `Verify` | Time/trust evidence | Handling guidance |
| --- | --- | --- | --- |
| Signature has altered payload | **Fail** | No timestamp can rescue verification | **Reject** signature. |
| Signature predates suspected compromise, has independent trusted timestamp and full historical status | May **Pass** | Grounds exist that signature predated incident | **Evaluate under historical policy**; may accept if all other conditions pass. |
| Signature dated before compromise yet only has self-declared `signedAt` | May **Pass** | Does not prove actual creation date | **Insufficient evidence**; investigate or reject per policy. |
| Signature within suspected compromise window | May **Pass** | Risk of unauthorized signing | **Quarantine/evaluate separately**; never trust by default. |
| Signature after key was declared distrusted | May **Pass** | Trust policy has changed | **Reject in new flows** per policy, barring approved exceptions. |
| Signature predates compromise yet issuer/chain untrusted | May **Pass** | Cannot bind to authorized subject | **Reject or insufficient evidence**. |
| Valid signature timestamped before compromise, yet TSA evidence compromised | May **Pass** | Timestamp anchor lost trustworthiness | **Re-evaluate** with independent evidence. |

**Key point:** `CRYPTO_VALID`, `TRUSTED_AT_SIGNING_TIME`, `AUTHORIZED`, `REVOKED`, and `UNKNOWN` carry distinct meanings. If an API returns only a Boolean, the application still needs separate policy and metadata checking layers.

## 8. Can KMS/HSM prevent forged signatures after a key compromise?

KMS/HSM protect private signing keys and enforce usage rights, yet protection scope depends on architecture:

```mermaid
flowchart LR
    A["Signing service identity"] -->|"Permitted to Sign"| H["KMS/HSM: non-exportable private key"]
    H -->|"Signature"| A
    A -->|"Artifact + signature"| V["Verifier"]
    R["Trusted public key + policy"] --> V
    V --> Z["Verify + trust checks"]
    I["Attacker hijacks identity A"] -.->|"Abuses Sign API"| H
```

Three separate boundaries require control:

1. **Key material protection:** private key generated/stored inside a protected module; restrict export, copying, and uncontrolled backups.
2. **Usage permission protection:** IAM/key policies allow `Sign` strictly by right identity, key, purpose, environment, timing, and approval flow.
3. **Signed content protection:** even a `Sign` request from a valid identity must meet issuance policies: amounts, contract types, software versions, additional approval signatures, or transaction limits if needed.

If an attacker merely hijacked signing API rights, revoking the identity can halt **new signing via the service** without necessarily concluding key material was exported. Still, signatures made during the hijacked window may be unauthorized. Inspect audits, request logs, caller identities, and approval evidence to decide whether to continue trusting those signatures.

### 8.1. Differences between key rotation and key revocation

| Operation | Purpose | Limitations |
| --- | --- | --- |
| **Rotation** | Switches new signing to a new key pair/version. | Does not make forged signatures already created with the old key vanish or fail mathematically. |
| **Disable signing** | Stops the old private key from running `Sign` via KMS/HSM. | Does not block an attacker who already copied the private key externally. |
| **Revoke/distrust key or certificate** | Updates trust policies at verifiers, PKI/registries, or token systems. | Requires consistent propagation and enforcement of revocation status; historical signatures need separate evaluation. |
| **Reissue/re-sign** | Re-issues artifacts using a new key and trusted process. | Requires linking versions, timing, and identity, avoiding treating it as retroactive validation of the old signature. |
| **Destroy private key** | Eliminates ability to continue using secret material within managed scope. | Does not retrieve stolen copies; retain public key/evidence for historical checks when needed. |

Asymmetric signing keys and **KEK/DEKs** in envelope encryption serve different purposes. If a **signing** private key is compromised, evaluate signature trust; if an **encryption** DEK is compromised, evaluate **data confidentiality** and potentially re-encrypt. Both are called "key rotation," yet their **remediation targets** differ.

## 9. JWT/JWS: how does key compromise affect signature validity?

With JWS-signed JWTs, an issuing server signs tokens with its private signing key; resource servers verify via public keys fetched from a **JWKS or trusted registry**. Tokens may carry `kid` to select the key:

```json
{
  "alg": "EdDSA",
  "typ": "JWT",
  "kid": "auth-signing-v3"
}
```

Even when `Verify = true`, applications must still check `iss`, `aud`, `exp`, `nbf`, token type, scope/role, tenant, and revocation status where applicable.

### 9.1. When a JWT-issuing private key leaks

An attacker holding the private key can mint forged tokens with valid signatures, including tokens claiming old `iat` timestamps or elevated privileges. Public-key verification alone cannot tell whether a token was minted by the real issuer or the attacker.

Response typically requires:

- Stopping issuance with the affected private key and switching to a clean new key version.
- Publishing the new public key from the **trusted issuer/JWKS** prior to or coordinated with cutover.
- **Rejecting** tokens from the compromised key at verifiers per incident decision—even unexpired tokens (`exp` not yet reached)—if trust cannot be guaranteed.
- Coordinating JWKS cache, resource server, gateway, and partner updates so distrust takes effect uniformly.
- Reviewing login events, access grants, and sensitive actions during the potential forgery window.
- If supported by protocol, combining session/refresh-token revocation, token introspection, or denylists; assess impact on legitimate users.

**Rotating only the signing key for new tokens is insufficient** if verifiers keep trusting the old public key and accepting forged tokens. Conversely, removing the old public key from JWKS can disrupt valid tokens; during severe compromises, that disruption may be an intentional security decision requiring communication and handling.

### 9.2. JWTs differ from long-term archived signed documents

JWT access tokens are typically **short-lived**, and verification targets **access rights at request time**. Upon signing-key compromise, revoking trust in older tokens may be necessary.

Signed contracts may require **verification years later**. A historical signature with an independent trusted timestamp and proper PKI evidence may be treated differently from an immediate-access token. **Do not copy document historical-signature acceptance rules verbatim to JWTs** or vice versa.

### 9.3. Preventing algorithm confusion and key substitution

In JWS, token headers prior to verification are **untrusted data**. Never let `alg`, `kid`, `jku`, or `x5u` from a token dictate key sets, URL sources, or out-of-policy algorithms.

- Bind **issuer → permitted algorithms → matching public key/curve**.
- Select `kid` strictly within the configured issuer's registry/JWKS.
- Reject `alg=none` or switching from RSA/EdDSA to HMAC at the sender's request.
- Constrain JWKS refreshes and test unsynchronized cache scenarios during revocation.

A verifier can still suffer trust failures even when the library executes Ed25519/RSA-PSS math flawlessly.

## 10. Signed documents, signed software, and differing risk profiles

### 10.1. Electronic contracts/invoices

Suppose a contract was signed by a key in an HSM. Days later, the organization discovers an employee abused an account granted signing rights.

Distinguish:

- Contracts signed through a **valid approval workflow**, with independent minutes and timestamps before the incident.
- Contracts with valid signatures yet **lacking evidence an authorized person approved**.
- Contracts claiming old dates yet ingested during the window showing signs of hijacking.
- Contracts whose certificates were revoked due to key compromise and policy mandates re-evaluation.

Retaining **audit trails, approval requests, `Sign` API caller identities, timestamps, and historical CRL/OCSP** can be decisive in telling these apart. Legal validity of a contract/signature depends on regulations and standards; `Verify=true` **is not a legal opinion**.

### 10.2. Software/firmware releases

For software artifacts, digital signatures typically verify **release origin and integrity**. If the signing key leaks, an attacker can build a malicious update package that still verifies cleanly under the old public key.

A secure update must verify further:

1. Public key belongs to a **root of trust** or trusted publisher.
2. Signature protects the exact artifact manifest/digest.
3. Version and product/channel match; **no rollback** to vulnerable versions.
4. Key status has not been distrusted at install time per policy.
5. Release timing and evidence/provenance match the release workflow.

When a key leaks, you need a mechanism to distribute the **new key and revocation status** over a still-trusted channel. If a system relies on a single root signing key with no root-recovery path, recovery can be extremely difficult. Key rollover and root recovery must therefore be designed upfront.

### 10.3. MAC/HMAC does not follow public-verification rules

If a system uses **HMAC** instead of asymmetric signatures, both producer and verifier may hold the shared secret, so "public keys only verify, never sign" does not apply. If the shared secret leaks, anyone holding it can forge MACs. During incident evaluation, rotate the secret, its version, and the set of parties using it; never pretend a valid HMAC proves a single unique signer.

## 11. Key compromise incident response workflow from detection to recovery

A practical workflow must separate handling the **ongoing incident** from evaluating **trustworthiness of historical signatures**.

```mermaid
flowchart TD
    A["Detect signs of compromise"] --> B["Isolate signing rights / preserve evidence"]
    B --> C["Identify key ID, version, systems, suspected window"]
    C --> D["Create new key from clean source and switch signing path"]
    D --> E["Publish public key, distrust/revoke status"]
    E --> F["Synchronize verifiers, token services, and partners"]
    F --> G["Inventory signatures, classify by time and evidence"]
    G --> H["Assess: accept historically, quarantine, revoke, reissue"]
    H --> I["Test recovery, log, and update policies"]
```

### 11.1. Step 1 — Isolate and preserve evidence

- Lock or revoke suspected compromised accounts, access tokens, service accounts, key grants, or policies commensurate with risk.
- When needed, disable the key/version to block **new signing via KMS/HSM**; evaluate operational impact before broad action.
- Preserve audit logs, `Sign` request records, approvals, certificate metadata, IAM events, registry/JWKS snapshots, CI/CD history, and independent timestamps.
- Clearly record **observation time, suspected compromise start time, and disablement time**; never conflate them.

Do not immediately wipe all compromised keys, logs, or containers if doing so destroys vital evidence. Follow incident response procedures and proper evidence preservation.

### 11.2. Step 2 — Assess scope and severity

Inventory:

- Were private key bytes ever **exported** or copied?
- Are there signs of **`Sign` permission** abuse despite a non-exportable key?
- Which identities, tenants, services, CI/CD pipelines, and environments could use the key?
- Were any public key registries, certificates, or trust anchors modified illegitimately?
- How many documents, JWTs, firmware/packages, or transactions were signed in the suspected window?
- What timestamps, CRL/OCSP records, immutable logs, approvals, or independent evidence show signatures predated the incident?
- Which keys/issuers are verifiers currently caching? Are there offline systems needing separate updates?

From this, classify artifacts per policy into **evidenced unaffected**, **needs investigation**, **potentially forged**, **revoked**, and **reissued**, avoiding sweeping ungrounded assumptions.

### 11.3. Step 3 — Replace keys and revoke trust

- Generate a new signing key pair from a clean source, selecting appropriate algorithm and protected environment.
- Grant minimal `Sign` permissions; separate admin rights from signing rights.
- Distribute the new public key/certificate via a trusted source.
- Revoke old certificates or mark `distrusted` in registries/JWKS per organizational decision and protocol rules.
- Verify verifiers enforce the update; test online, cached, partner, and offline device paths.
- Decide to reissue/re-sign/reject affected artifacts; never merely swap `kid` in an old signature's header.

**You cannot turn "an old signature into a new key's signature" by editing metadata.** Issuing a new signature requires a valid re-signing workflow over the content/artifact, preserving version links and proper evidence. Re-signing **does not retroactively prove** the old signature was valid.

### 11.4. Step 4 — Post-mortem and recurrence prevention

- Identify root cause: leaked private key, broad IAM grants, secret in CI, forged approvals, registry update flaw, or missing log controls.
- Enforce least privilege, separation of duties, strong auth, privileged session governance, and anomalous-signing monitoring.
- Rehearse key rollover and trust revocation; verify old keys can actually be stopped from being accepted.
- Review retention for private keys, public keys, certificates, timestamps, logs, and backups.
- Update runbooks, alert thresholds, and partner/user incident notification processes where applicable.

## 12. Java example: mathematically valid verification yet insufficient trust decision

The Java 17+ example below intentionally **separates** two outcomes:

1. Ed25519 math returns true/false based on **bytes, signature, and public key**.
2. The system returns an intermediate state `CRYPTO_VALID_NEEDS_TRUST_REVIEW` when the signature matches; PKI, timestamp, compromise window, and business logic must evaluate in another layer.

This is an educational example. It uses an ephemeral key pair in one process to illustrate the principle; it **does not** simulate a CA or trusted timestamp system.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;
import java.util.Map;

public class CompromisedSigningKeyDemo {
    enum Assessment {
        INVALID_SIGNATURE,
        UNKNOWN_OR_UNTRUSTED_KEY,
        CRYPTO_VALID_NEEDS_TRUST_REVIEW
    }

    // Publish only controlled public keys; never trust keys from requests.
    record TrustedKey(PublicKey publicKey, String purpose) {}

    private static byte[] sign(
            java.security.PrivateKey privateKey, byte[] message)
            throws GeneralSecurityException {
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(privateKey);
        signer.update(message);
        return signer.sign();
    }

    private static Assessment assessCryptography(
            String keyId,
            byte[] message,
            byte[] signatureBytes,
            Map<String, TrustedKey> trustedRegistry)
            throws GeneralSecurityException {
        TrustedKey key = trustedRegistry.get(keyId);
        if (key == null || !"document-signing".equals(key.purpose())
                || message == null || signatureBytes == null) {
            return Assessment.UNKNOWN_OR_UNTRUSTED_KEY;
        }

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(key.publicKey());
        verifier.update(message);

        if (!verifier.verify(signatureBytes)) {
            return Assessment.INVALID_SIGNATURE;
        }

        // Mathematically valid, yet compromise, timestamp,
        // certificate, revocation, signing rights, or business policy remain unchecked.
        return Assessment.CRYPTO_VALID_NEEDS_TRUST_REVIEW;
    }

    public static void main(String[] args) throws Exception {
        KeyPair pair = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();
        String keyId = "document-signing-v1";

        Map<String, TrustedKey> registry = Map.of(
                keyId, new TrustedKey(
                        pair.getPublic(), "document-signing")
        );

        byte[] document = "contract:2026-008"
                .getBytes(StandardCharsets.UTF_8);
        byte[] signature = sign(pair.getPrivate(), document);

        System.out.println(assessCryptography(
                keyId, document, signature, registry));
        // CRYPTO_VALID_NEEDS_TRUST_REVIEW

        // Simulate difference between an old signature and one created
        // after permission to use the same private key was hijacked:
        byte[] unauthorizedDocument = "contract:forged"
                .getBytes(StandardCharsets.UTF_8);
        byte[] unauthorizedSignature = sign(
                pair.getPrivate(), unauthorizedDocument);

        System.out.println(assessCryptography(
                keyId, unauthorizedDocument, unauthorizedSignature, registry));
        // Still CRYPTO_VALID_NEEDS_TRUST_REVIEW!

        byte[] changedDocument = "contract:tampered"
                .getBytes(StandardCharsets.UTF_8);
        System.out.println(assessCryptography(
                keyId, changedDocument, signature, registry));
        // INVALID_SIGNATURE
    }
}
```

**Lesson from the code:** both signatures created from the same private key verify mathematically. A computer **cannot look at a signature to know the operator's intent or authority**. Therefore, never write logic like:

```java
if (verifySignature(publicKey, document, signature)) {
    approveContract(); // WRONG: missing trust and business checks!
}
```

Instead, a real API must combine steps; the **pseudocode** below illustrates only the decision structure:

```text
verification = verifyCryptographicSignature(artifact, trustedKeyRegistry)
if verification != CRYPTO_VALID:
    reject

evidence = evaluateTimestampAndHistoricalTrust(
    artifact, certificateChain, revocationEvidence, incidentTimeline
)
if evidence == INSUFFICIENT:
    quarantineForReview
if evidence == UNTRUSTED:
    reject

if not authorizedSignerForPurpose(artifact, trustedPolicy):
    reject
if not currentBusinessRulesSatisfied(artifact):
    reject

acceptAccordingToPolicy
```

### 12.1. Practical implementation essentials

- Key registries/certificates must be configured from a **trusted source**, mapping issuer, key ID, algorithm, purpose, version, and status.
- For JWT/JWS, use a standard library verifying **JWS signing input**; never parse JSON and re-sign/re-serialize arbitrarily.
- For X.509 certificates, use a policy-compliant PKI validation engine; e.g., `Signature.verify()` **does not perform certificate chain, CRL/OCSP, or timestamp checks**.
- Separate **evidenced trusted time** from a signer-declared `signedAt` field.
- Never return `TRUSTED` on OCSP/CRL timeout or insufficient historical evidence unless a documented risk-assessment policy explicitly allows it.
- Check permissions and business objects after cryptographic verification. Record auditable states rather than storing only a Boolean.
- Enforce payload size limits, format-error handling, timeouts/rate limits, key caching, and anomaly monitoring.

### 12.2. Example metadata to store alongside verification results

```json
{
  "artifactId": "contract-2026-008",
  "signatureAlgorithm": "Ed25519",
  "keyId": "document-signing-v1",
  "cryptoVerification": "VALID",
  "trustedTimeEvidence": "PRESENT_AND_VALIDATED",
  "signingTimePolicy": "HISTORICAL_TRUST_REVIEW",
  "compromiseAssessment": "BEFORE_KNOWN_RISK_WINDOW",
  "certificateStatusAssessment": "CHECKED_AS_REQUIRED",
  "authorizationAssessment": "APPROVED",
  "finalDecision": "ACCEPTED_UNDER_POLICY",
  "decisionPolicyVersion": "signature-trust-policy-2026-03"
}
```

This is an **example schema**, not an actual verification output. Values like `BEFORE_KNOWN_RISK_WINDOW` may be set only with **independent evidence and an appropriate review process**. Never store private keys or sensitive data in assessment records.

## 13. Auditing and measuring digital signature system security

A proper key management system must answer **who was allowed to sign, what was signed, with which key, when it was approved, and how far verifiers have updated key statuses**.

| Evidence group | Data to retain | Value during compromise investigation |
| --- | --- | --- |
| **Key inventory** | Key ID, version, key type, algorithm, owner, purpose, environment, status, creation date | Scopes blast radius and artifacts depending on the compromised key. |
| **IAM/key policy** | Identities with `Sign` access, admin rights, grant edits, and approvals | Reveals abuse paths against the signing service. |
| **Signing audit** | Actor, key ID/version, operation, timestamp, request ID, outcome; artifact reference | Reconciles authorized vs. anomalous signing calls. |
| **Trust registry/PKI** | Keyset history, chains, certificates, revocations, JWKS publishes, trust anchors | Shows which keys verifiers trusted and when. |
| **Timestamp & evidence archive** | TSA tokens, certificate status evidence, artifact hashes/IDs, integrity-protected storage | Verifies when a signature existed. |
| **Verifier decision log** | Crypto result, trust result, policy version, final decision, correlation ID | Explains why an artifact was accepted or rejected. |
| **Incident response** | Timeline, containment steps, rotation, revocation, notifications, exception approvals | Proves the incident was handled and the system recovered. |

Limit logging full confidential documents, private keys, seeds, access tokens, or personal data. For systems signing sensitive content, log **artifact hashes/identifiers and minimal metadata** where appropriate, with separate log access controls and retention.

Signals worth monitoring:

- Anomalous surge in `Sign` requests by key ID/identity/origin.
- Private keys or certificates nearing expiration, or keys past cryptoperiod.
- Broad signing-permission grants, especially in production or multi-tenant scopes.
- Out-of-process JWKS/trust anchor changes.
- Count of verifiers that have not yet received revocation status or new keysets.
- Count of artifacts in the suspected compromise window remaining unclassified.
- Historical evidence restore test results; rate of missing CRL/OCSP/timestamps when needed.

Counting "how many times keys were rotated" **is insufficient** to measure security. A system that rotates keys yet leaves forged tokens valid or loses the ability to verify historical documents still fails.

## 14. Case study: electronic contract signing key compromise

### 14.1. Context

System `contract-sign-prod` uses private key `contract-v2` in KMS/HSM to sign contracts. Recipients verify signatures via the matching public key/certificate. The record service keeps timestamps and transaction approvals.

On 20/09, the security team detects that a service account holding `Sign` access was compromised. Logs show anomalous requests starting 16/09; there is no evidence the private key was exported from the HSM.

Three contracts exist:

- **Contract A:** signed on 12/09, with a verified trusted timestamp and independent approval log.
- **Contract B:** self-declared signed on 14/09 yet first appeared in the system on 18/09; lacks independent time evidence.
- **Contract C:** created via the `Sign` API on 18/09 by the suspicious session with no business approval.

### 14.2. Evaluation approach

| Contract | Crypto verify with public key v2 | Evidence | Recommended technical decision |
| --- | --- | --- | --- |
| **A** | May be `true` | Trusted timestamp and approval before suspected compromise window | Evaluate under historical policy; may keep accepting if PKI and other checks pass. |
| **B** | May be `true` | Self-declared date, no independent timestamp | Place **under investigation**; insufficient basis to conclude signed before incident. |
| **C** | May be `true` | Logs indicate anomalous API usage and missing authorization | Flag **suspected forgery/unauthorized**; reject at business level until resolved. |

Key takeaway: the HSM may have succeeded in **keeping the private key secret** in all three cases. Yet the compromised account wielded the **signing capability** granted by the system. Thus, asking only "is the private key exportable?" is insufficient to judge validity/signatures.

### 14.3. Remediation actions

1. Revoke the service account, inspect all `Sign` requests, and preserve logs.
2. Generate key pair `contract-v3` from a clean source; tighten IAM and enforce two-step approvals for high-risk signing commands.
3. Coordinate certificate/key registry status updates for v2 and publish v3 via a trusted channel.
4. Flag contracts within the suspected impact window; cross-check timestamps, approvals, and partner evidence.
5. Handle B and C per policy: investigate, re-verify with counterparties, void/revoke in business terms, or reissue when justified.
6. Verify verifiers no longer blindly trust all v2 signatures in live flows while supporting proper historical evidence evaluation.
7. Update runbooks, logging, and signing-permission alerts.

**Do not** simply attach `contract-v3` to B/C's signatures or re-sign without workflow, because doing so does not prove an authorized person approved the contract prior to the incident.

## 15. Common misconceptions

| Misconception | Truth to remember |
| --- | --- |
| "Once a key is compromised, `Signature.verify()` automatically returns `false`." | `Verify` depends solely on bytes, signature, public key, and algorithm; revocation is a **separate trust check**. |
| "A mathematically valid signature was definitely created by the rightful owner." | Anyone holding the private key or hijacked `Sign` rights can also produce valid signatures. |
| "A revoked certificate means every past signature is permanently invalid." | Historical signatures must be evaluated by **time, evidence, standards, and policy**; never conclude automatically. |
| "A key-signed `signedAt` date is tamper-proof proof of time." | An attacker with the key can sign a forged date value; an independent time source is needed. |
| "A trusted timestamp always guarantees the real signer signed." | A timestamp helps prove an artifact existed at a given time; it does not prove authorization or key safety then. |
| "The date compromise was discovered is when the key first leaked." | Actual exposure could be earlier; use a **risk window**. |
| "Using an HSM makes forged signatures impossible." | An identity granted `Sign` access can still be hijacked to abuse the signing API. |
| "Rotation alone revokes all forged signatures." | Rotation only shifts new signing; you need distrust/revocation and assessment of old artifacts. |
| "Deleting the old public key invalidates all historical signatures." | Historical data may need the public key and evidence for ongoing evaluation; follow retention policies. |
| "CRL/OCSP timeout means treat the certificate as good." | Handle unknown status per policy/protocol; never fail open automatically. |
| "A JWT with `iat` before the incident is a valid token." | An attacker with the signing private key can mint a token claiming an old `iat`. |
| "Rotating KEK/DEK fixes a compromised private signing key." | Encryption keys and signing keys serve different purposes; remediate the right key type and risk type. |

## 16. Checklist for designing and operating signature validity during key compromise

Before releasing signing/verification features to production, answer:

1. **Identity and purpose:** Who is authorized to sign, with which private key/algorithm, for which data types? Which trusted source binds the public key to issuer/tenant?
2. **Authorization:** Are key administrator, signing service, verifier, auditor, and content approver separated?
3. **Key protection:** Is the private key generated, stored, and used in an appropriate KMS/HSM/secret custody; are exports, backups, and API permissions controlled?
4. **Algorithm and format:** Do you verify exact bytes, right algorithm/curve, key ID/version, and signature encoding?
5. **Trust chain:** If using X.509, are certificate chain, purpose, validity, and revocation status checked per profile?
6. **Time:** Do you distinguish self-declared `signedAt` from independent trusted timestamps; is evidence retained for historical evaluation?
7. **Compromise timeline:** During an incident, can you determine **detection time**, **suspected start time**, and impact window?
8. **Verifier policy:** Do you have distinct states for `CRYPTO_VALID`, `TRUST_UNKNOWN`, `REVOKED`, `AUTHORIZED`, and `FINAL_DECISION`?
9. **Rotation:** Do you have workflows for generating new key pairs, distributing public keys, cutover, caches, and checking verifiers?
10. **Revocation:** Can certificates be revoked or public keys marked distrusted; how will offline systems update?
11. **Artifact response:** Can you enumerate JWTs, contracts, artifacts, or transactions signed in the risk window and decide revocation/investigation/reissuance?
12. **Long-lived signatures:** Is there a plan to retain public keys, timestamps, CRL/OCSP, chains, and evidence as algorithms or services change?
13. **Auditing:** Are `Sign`, grants, key rotations, registry changes, and decision logs complete, tamper-resistant, and free of sensitive data leaks?
14. **Testing:** Have you tested wrong-byte signatures, wrong keys, compromised keys still passing math `Verify`, self-declared timestamps, revoked certificates, OCSP unavailable, stale JWKS, and token replay?
15. **Recovery:** When a root signer/CA/trust anchor is compromised, is there a rehearsed path to restore trust?

**Key takeaway:** **Key compromise does not necessarily break a signature mathematically; it weakens or destroys the basis for trusting who created it.** To evaluate **signature validity** properly, combine cryptographic verification with **key identity, independent time evidence, revocation status, business policies, and audit records**. Managing key pairs across their full lifecycle, restricting `Sign` rights in KMS/HSM, and preparing rotation and incident response upfront are essential for keeping digital signature systems trustworthy.
