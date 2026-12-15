# XML Signatures: Distinguishing Valid Signatures from Trusted Certificates and Valid Business Content

## Learning Objectives

When a Java system receives an invoice, payment order, voucher, or XML message with an **XML Digital Signature (XMLDSig)**, calling **`XMLSignature.validate(...)`** and getting **`true`** is an important check, yet **not sufficient grounds to execute business logic**.

At least **three independent questions** must be answered:

1. **Is the signature cryptographically and referentially valid?** That is, XML Signature core validation succeeds, covering **Reference digest validation** and **SignatureValue validation**.
2. **Whom does the public key/certificate represent, and is it genuinely trusted per system policy?** A `KeyValue` or `X509Data` embedded inside sender-supplied XML **does not become a trust anchor merely because the signature verifies with that key**. X.509 certificates must be verified using PKIX chains, independent trust anchors, key usage, identity, time, revocation policy, and related conditions.
3. **Is the signed XML information business-valid?** A negative amount, unauthorized recipient, duplicate `orderId`, expired transaction, or invalid state can still be signed with a **valid key** and carry a **valid cryptographic signature**.

In real systems there should be a fourth question: **is the holder of that key/certificate authorized to perform this specific operation?** A valid certificate chain **does not automatically grant authority to approve a payment, issue an invoice, or mutate a contract's state**.

~~~text
External XML
      │
      ▼
[0] Safe XML parsing, matches expected structure
      │
      ▼
[1] XMLDSig CORE VALIDATION
    - SignatureValue valid?
    - All Reference digests valid?
    - Algorithms, URI/transforms, signed scope match profile?
      │
      ▼
[2] TRUST & SIGNER IDENTITY
    - Where does the key come from?
    - Certificate/PKIX chain to an approved trust anchor?
    - Time, usage, revocation, subject name valid?
      │
      ▼
[3] AUTHORIZATION
    - Is this principal authorized to perform the operation?
      │
      ▼
[4] BUSINESS VALIDATION
    - Amount, currency, recipient, state, idempotency, expiration?
    - Are the consumed fields the exact ones that were signed?
      │
      ▼
Only when all mandatory checks PASS → accept
~~~

The implementation order may check metadata and key policy prior to running expensive transforms to reduce DoS risk; fundamentally, **all conditions must pass before trusting the data**.

This lesson helps you:

- Distinguish **`XMLSignature.validate`**, **`SignatureValue.validate`**, and **`Reference.validate`**, avoiding partial verification.
- Understand that a signature verifies **the binding between a key and referenced data**, without automatically proving the key belongs to an authorized person or company.
- Recognize the risks of **KeyInfo self-assertion**, unverified `X509Data`, and misconfigured CAs/truststores.
- Understand the workflow of **PKIX `CertPathValidator`**, **`TrustAnchor`**, certificate validity, `KeyUsage`/`ExtendedKeyUsage`, revocation, and signer identity mapping.
- Distinguish a **valid certificate chain** from an **authorized signer** and a **valid business payload**.
- Recognize **XML Signature Wrapping (XSW)**, duplicate IDs, external URIs, dangerous transforms, and the gap between *what was signed* and *what the application consumes*.
- Configure current **secure validation mode** and an XML parser hardened against DTD/XXE.
- Run a standalone **Java 17+** example creating XMLDSig with **RSA-SHA256**, signing the whole document, checking an independently pinned public key, and checking sample business rules.
- Observe four cases: valid; untrusted signer key; valid signature yet invalid business rules; content modified after signing.
- Design error handling, auditing, replay protection, test matrices, and acceptance policies for production systems.

**Current versions:** The Java XML Digital Signature API resides in the **`java.xml.crypto` module**, DOM/JAXP parsers in `java.xml`, and cryptography/PKIX in `java.base`. The example was tested on **OpenJDK 24.0.2**, compiled with **`javac --release 17`**, using APIs still supported in Java SE 17+ and Java SE 26. No obsolete legacy techniques are used.

---

## 1. What Does XMLDSig Protect?

XMLDSig is a W3C standard for representing signatures over **one or more referenced resources**. Those resources can be XML in the same document, external data, or other objects depending on the profile.

Common structure:

~~~xml
<ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
  <ds:SignedInfo>
    <ds:CanonicalizationMethod Algorithm="..."/>
    <ds:SignatureMethod Algorithm="..."/>
    <ds:Reference URI="">
      <ds:Transforms>...</ds:Transforms>
      <ds:DigestMethod Algorithm="..."/>
      <ds:DigestValue>...</ds:DigestValue>
    </ds:Reference>
  </ds:SignedInfo>
  <ds:SignatureValue>...</ds:SignatureValue>
  <ds:KeyInfo>...</ds:KeyInfo>
</ds:Signature>
~~~

**This is an XML diagram with illustrative `...` placeholders, not a real verifiable signature.** The `ds` prefix is a common convention; the XML namespace URI and structure are what must be verified.

### 1.1. Reference Digest Validation

Each **Reference** identifies protected data, usually via **URI** and **Transforms**. Verification software:

1. Locates the exact data object referenced by `Reference`.
2. Executes the exact profile-permitted transforms.
3. Computes the hash with an allowed `DigestMethod`, such as SHA-256.
4. Compares against `DigestValue` inside `SignedInfo`.

If signed content is modified after signing, Reference validation typically fails. However, **if the application reads another node outside the signed Reference scope**, the signature can still pass while the information consumed by the app is unprotected.

### 1.2. SignatureValue Validation

**`SignedInfo`** is canonicalized per `CanonicalizationMethod`, and `SignatureValue` is verified using the public key matching the signing private key.

This answers: **was the signature created by the key corresponding to the verifying public key for that specific `SignedInfo`?**

It does **not** answer:

- Who owns this key?
- Was it certified by a trusted CA?
- Is the certificate revoked or expired?
- Is the signer authorized to perform this transaction?
- Are the amount, recipient, and state in the document valid per policy?
- Is the XML receiver actually consuming the exact signed content?

### 1.3. Both Parts Must Pass Together

~~~text
core validation =
  SignatureValue validation PASS
  AND
  all required Reference digest validations PASS
~~~

In Java, use **`XMLSignature.validate(DOMValidateContext)`** to perform **core validation** per profile.

A mistake:

~~~java
// Illustration snippet — WRONG if used alone to decide acceptance.
boolean signatureOnly =
        signature.getSignatureValue().validate(validationContext);
if (signatureOnly) {
    // NEVER immediately disburse funds or trust the payload.
}
~~~

`SignatureValue.validate(...)` can pass while a Reference's data has been altered. In that case, **core validity must be false**. For diagnostics, you can inspect `SignatureValue` and each `Reference` separately, but **never skip verifying both**.

### 1.4. KeyInfo Is Not a Trust Anchor

**`KeyInfo`** can contain `KeyValue`, `X509Data`, `KeyName`, `RetrievalMethod`, or other key metadata. This content usually resides inside externally received XML.

If an attacker generates an RSA key pair, signs a document, and embeds **their own public key** in `KeyInfo`, the signature **can still verify cryptographically using that embedded key**. That proves only **self-consistency**, not that the signer is an authorized partner.

**Never auto-trust public keys/certificates extracted from untrusted XML.** Verify against a key or trust policy established **independently of the payload**.

---

## 2. Three Verification Layers and Signer Authority

| Aspect to Confirm | Question | Tool/Mechanism | If FAIL |
| --- | --- | --- | --- |
| **Core XMLDSig** | Are SignedInfo, SignatureValue, and References valid? | `XMLSignature.validate` and profile allowlist | Do not trust content |
| **Trust/key binding** | Does the key/certificate come from a policy-trusted source? | Trusted key pin, PKIX validation, trust anchors | Reject even if core passes |
| **Signer identity/authorization** | Is this principal authorized to sign this document/action? | Contract registry, identity mapping, ACL/role | Reject even if cert is valid |
| **Business semantics** | Does payload satisfy schema and business rules? | Validated domain model, amount/currency/recipient/idempotency | Reject even if crypto and PKIX pass |

These are **four verification conditions**, where **trust/certificate** and **authorization** should be separated even though both relate to "the signer."

### 2.1. Decision Matrix

| Core signature | Trusted key/cert | Signer authorized | Business-valid content | Accept? |
| --- | --- | --- | --- | --- |
| FAIL | Any | Any | Any | **No** |
| PASS | FAIL | Any | PASS | **No** |
| PASS | PASS | FAIL | PASS | **No** |
| PASS | PASS | PASS | FAIL | **No** |
| PASS | PASS | PASS | PASS | **Potentially**, after required state/replay checks |

"Potentially" rather than "definitely" because the system may still need to verify **the request has not been replayed, transaction is not yet finalized, deadlines, reconciliation, or user confirmation** per contract.

### 2.2. A Valid Signature on an Invalid Command

For example, a partner with a recognized key signs:

~~~xml
<order orderId="O-2026-001">
  <amount>-10</amount>
  <currency>VND</currency>
  <recipient>SHOP-APPROVED</recipient>
  <!-- Signature validly created at signing time -->
</order>
~~~

Here a **negative amount** may violate business rules, yet **the signature remains valid** because the signer genuinely signed that exact content.

A signature cannot turn invalid data into valid data.

### 2.3. A Trusted Certificate Without Sufficient Authority

Suppose the Accounting department's certificate has a valid CA chain, whereas a disbursement over 100 million may only be signed by the `APPROVER` role. If that certificate belongs to someone lacking the `APPROVER` role, **even passing PKIX validation must result in rejection**.

Verify signer authority using **mapped identity and application-managed policy**, possibly scoped by tenant, department, transaction type, monetary limit, and authorization window.

### 2.4. A Validly Signed Transaction Already Processed

Even when signature, trust, and business fields are all valid, someone can **replay the same old XML**. Cryptography does not automatically detect "this command was already executed."

You need an **`operationId`/nonce, idempotency key, `issuedAt`/expiry**, or transaction state per contract, bound inside the signed data. Store processed outcomes by key to prevent double payments/duplicate orders. A `createdAt` appearing in XML **does not prove the time was attested by a third party**.

---

## 3. Trusted X.509 Certificate Differs from Valid XML Signature

### 3.1. A Certificate Contains Public Key and Subject Info

An X.509 certificate can contain:

- Public key.
- Subject and issuer names.
- Validity period.
- Serial number.
- Issuer's signature.
- Basic Constraints, KeyUsage, ExtendedKeyUsage, certificate policies, and other extensions.
- Subject Alternative Names or profile-specific identifiers.

A certificate **is not a guarantee that every message signed by that subject is business-valid**. It is part of identity/PKI infrastructure.

### 3.2. Certificate Chain and Trust Anchor

~~~text
End-entity certificate (XML signer)
                │
                ▼
Intermediate CA certificate
                │
                ▼
Root CA / Trust Anchor
(pre-configured as trusted by the system)
~~~

**PKIX `CertPathValidator`** verifies the certification path per PKIX rules. The root is a **`TrustAnchor` configured outside the received XML**, not blindly trusting any "Root CA" certificate encountered inside `KeyInfo`.

If the organization only accepts certificates from a dedicated private CA, do not unnecessarily trust every CA bundled in the OS/JDK truststore.

### 3.3. Additional Steps Beyond Chain Validity

A sound policy typically defines:

1. **Trust anchors**: which CAs or public keys the system permits.
2. **Time**: certificate validity at check time per business contract; historical signing-time verification requires appropriate trusted timestamps/evidence.
3. **KeyUsage**: is the key permitted to verify digital signatures per profile?
4. **ExtendedKeyUsage/certificate policies**: appropriate business/certificate purpose if mandated by profile?
5. **Revocation**: CRL/OCSP or revocation verification mechanism per policy, with clear fail-open/fail-closed rules when the network is unavailable.
6. **Algorithm/key strength**: reject weak algorithms or out-of-policy key sizes.
7. **Signer identity binding**: map certificate subject/SAN/identifier to a registered partner or account.
8. **Authorized operation scope**: what may this principal do, for which tenant, up to what limit?
9. **Key rotation/incident handling**: when a certificate or signer key is replaced/revoked, how are old/new documents handled?
10. **Evidence/audit**: retain necessary evidence for dispute resolution and compliance per retention policy.

**Do not disable revocation checking merely to make PKIX path validation fast.** If using offline validation, maintain an approved CRL/OCSP cache, freshness, and soft-fail/hard-fail policy.

### 3.4. PKIX Snippet Illustrating the Mechanism Only

~~~java
// ILLUSTRATIVE SNIPPET, not a standalone file.
// certPath: properly constructed X.509 CertPath.
// trustAnchors: Set<TrustAnchor> loaded from independent, trusted config.
// validationDate: verification time per policy.
java.security.cert.PKIXParameters parameters =
        new java.security.cert.PKIXParameters(trustAnchors);
parameters.setDate(validationDate);
parameters.setRevocationEnabled(true);

java.security.cert.CertPathValidator validator =
        java.security.cert.CertPathValidator.getInstance("PKIX");
validator.validate(certPath, parameters);
~~~

**This snippet is NOT a complete certificate verifier.** It does not show how to construct `CertPath`, supply CRLs/OCSP, handle revocation network failures, verify signer identity/KeyUsage/EKU/business profile, or bind the leaf certificate's public key to the XML signature. Those steps must be implemented and tested using your system's PKI.

When using certificates inside `X509Data`, `CertPathValidator` **is not automatically invoked by `XMLSignature.validate` simply because `X509Data` is present**. A `KeySelector`/validator policy must actively verify the certificate.

### 3.5. Do Not Confuse Fingerprint/Public Key Pinning with PKIX

A B2B system may use **public-key pinning**: administrators pre-configure a partner's valid public key through a trusted channel. If the XML signature validates with that exact public key, you have trust binding via a **pinned key policy**.

This is **not** PKIX certification path validation. Pinning still requires managing rotation, authorization expiry, signer permissions, key revocation, and key compromise. A key can match the pin yet its holder may lack authority to sign a specific payment.

**The runnable example below models trust purely via public-key pinning**, generating no X.509 certificates and making no claim of PKIX verification.

---

## 4. XML Signature Wrapping: Valid Signature on the Wrong Node

A prominent risk in XMLDSig is **XML Signature Wrapping (XSW)**. An attacker keeps a validly signed element intact while inserting another element at the position where the application reads first.

Diagram:

~~~xml
<Envelope>
  <Order>
    <amount>999999</amount>
    <!-- Element mistakenly read by app, outside Reference -->
  </Order>
  <Wrapper>
    <Order Id="signed-1">
      <amount>100</amount>
      <!-- Valid signature for signed-1 -->
    </Order>
  </Wrapper>
</Envelope>
~~~

**This is a conceptual example, not a valid XMLDSig with full signatures.** If the verifier checks the Reference to `signed-1` while business code reads the first `/Envelope/Order`, the verifier may report valid for **`100`** while the app processes **`999999`**. The flaw lies in the **mismatch between the signed node and the consumed node**.

### 4.1. Prevention Principles

- Explicitly define the **document profile**: allow enveloped, enveloping, or detached signatures? Which Reference URIs?
- Verify **`Signature` count/placement**; do not blindly take `getElementsByTagNameNS(...).item(0)` and ignore all other signatures.
- Reject **duplicate IDs** and unsafe registration; when using `#id`, identify ID attributes per schema and enforce a single target.
- Verify **Reference URI and transforms** against an allowlist.
- Never assume arbitrary XPath/XSLT/external References are safe; disable unused algorithms/transforms.
- Ensure **the exact node cryptographically authenticated is the node used by the business parser**.
- Never verify on one DOM tree and reparse under different rules causing the app to pick a non-matching node.
- Apply independent schema/profile validation to reject extra elements, nested payloads, and namespace confusion.
- Never read business fields from an arbitrary XML path (`getElementsByTagName(...).item(0)`) if duplicates/nesting are possible.
- Never treat XML `SignatureValue`/`KeyInfo` as proof that every piece of data in the same file is signed.

### 4.2. Why Did the Demo Choose an Empty Reference URI?

In the program, `Reference URI=""` targets **the entire XML document** per XMLDSig same-document semantics. The signature is enveloped and excluded from the digest by **`Transform.ENVELOPED`**. The code also:

- Permits **only one `Signature` as a direct child of root**.
- Permits **only one Reference**.
- Permits **exactly two transforms**: enveloped + exclusive canonicalization.
- Accepts only **SHA-256**, **RSA-SHA256**, and the expected canonicalization.
- Reads business data from **the exact verified DOM document**, among the **direct children** of root.
- Verifies child element counts against the expected structure.

That is a **small controlled profile** suited to the example. **It is not a general-purpose anti-XSW library** for SOAP/SAML/XAdES or detached/multi-reference signatures. Those formats require dedicated ID, namespace, schema, transform, and trust semantics.

### 4.3. Watch Out for Namespaces and Canonicalization

Two elements with identical prefixes can have **different namespace URIs**; two different prefixes can share the same expanded name. Compare **namespace URI + localName** per schema, not raw XML prefixes alone.

Canonicalization resolves certain XML lexical differences yet **does not automatically verify business validity**. Never assume that as long as whitespace/namespace edits still pass canonicalization, schema validation is unnecessary.

---

## 5. Secure Validation in Current JDKs

According to Oracle Java SE 26, **XML Signature secure validation mode is enabled by default** in the JDK XMLDSig implementation. It can be set explicitly:

~~~java
DOMValidateContext context = new DOMValidateContext(keySelector, signatureNode);
context.setProperty("org.jcp.xml.dsig.secureValidation", Boolean.TRUE);
~~~

This is an illustration snippet; `keySelector` must be designed properly and `signatureNode` must be at the right XMLDSig position. The JDK also supports a system property of the same name, and **the system property can override the context property**, so deployment environments must inspect/lock down configuration.

### 5.1. Restrictions Enforced by Secure Validation

Per current JDK guides, by default this mode can:

- Reject **XSLT transforms**.
- Limit **the number of References** and **transforms** to mitigate DoS.
- Reject certain **weak algorithms** like MD5 and SHA-1 under current XMLDSig policy.
- Reject **external Reference URI schemes** like `http`, `https`, `file`.
- Reject duplicate Reference IDs per policy.
- Prevent a `RetrievalMethod` from chaining to another `RetrievalMethod`.
- Enforce minimum thresholds for certain public-key sizes.
- Use security property **`jdk.xml.dsig.secureValidationPolicy`** to configure JDK-enforced limits.

**Never treat runtime minimums as a sufficient production cryptographic policy.** Establish an independent business/organization algorithm allowlist and key-lifecycle policy. In Java 26, security policies for certain XPath transforms also changed, so always test against the exact target JDK/runtime.

### 5.2. Secure Validation Does Not Replace Trust or Business Rules

Even with secure validation enabled:

- A self-asserted `KeyInfo` can still supply a public key against which the signature validates.
- `XMLSignature.validate()` does not fetch application-designed trust anchors.
- A valid signature over a negative amount still validates.
- A Reference covering only part of a document leaves out-of-scope parts unprotected.
- Replay of an old XML can still pass core signature checks.

**Secure validation is a hardening mechanism for signature checking**, not a complete authorization/PKIX/domain validation system.

---

## 6. XML Parser Must Be Hardened Before Checking Signatures

The XMLDSig DOM provider needs an **already-parsed DOM document**. When XML arrives externally, parsing must be secured **before invoking `XMLSignatureFactory`**.

A current `DocumentBuilderFactory`:

~~~java
// ILLUSTRATIVE SNIPPET importing javax.xml.parsers.DocumentBuilderFactory,
// javax.xml.XMLConstants.
DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl", true);
factory.setFeature(
        "http://xml.org/sax/features/external-general-entities", false);
factory.setFeature(
        "http://xml.org/sax/features/external-parameter-entities", false);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

If a required security property **is unsupported by the provider**, sensitive applications must **fail closed**, rather than silently continuing with a parser capable of opening files/URLs from external entities.

Also enforce quotas on **input bytes, element depth, total nodes, attributes, text lengths, parse time, and concurrency**, since DOM materializes the entire tree on the heap; blocking DTD/XXE alone does not stop all XML bombs.

### 6.1. Parser and XMLDSig Are Not the Same Step

~~~text
Untrusted bytes
    │
    ├── XML parser allows XXE / DTD?  → compromise can happen BEFORE signature check
    │
    ▼
DOM (structure checked)
    │
    ▼
XMLSignature.validate(context)
    │
    ▼
Trust + signer authorization + business
~~~

Never let a `ResourceResolver` or Reference URI from untrusted XML hit arbitrary network/files before trust policy is applied. In the example's profile, **only `Reference URI=""` is allowed** to avoid external reference dereferencing.

### 6.2. Never Return Raw XML/Stacktraces as Public Errors

An XML document may hold customer PII, account numbers, amounts, certificate subjects, or signed assertions. For signature verification failures, public APIs should return **stable error codes** and correlation IDs. Internal diagnostic logs can record which step failed (CORE, TRUST, AUTHORIZATION, BUSINESS), algorithm URI, sanitized reference URI, cert thumbprint, or issuer per policy, **without dumping full XML**.

---

## 7. Standalone Java 17+ Example: Valid Signature ≠ Trusted ≠ Business-Valid

### 7.1. Example Design

**`XmlSignatureTrustLayersDemo.java`** uses:

- **`KeyPairGenerator` RSA 2048** to generate two key pairs in memory: one **pinned** by the app as an authorized signer, and one outsider key. **2048 bits is chosen solely for the demo**; real systems follow current crypto profiles/key rotation.
- **`XMLSignatureFactory.getInstance("DOM")`**, SHA-256 digest, RSA-SHA256 signature, Exclusive Canonicalization, and enveloped transform.
- **`KeyInfo` carrying `KeyValue`**; demonstrating an attacker can sign validly using a self-embedded public key.
- **`DOMValidateContext`** with `secureValidation=true` and a `KeySelector` solely to extract the embedded public key and run XMLDSig core verification.
- **Public-key pinning** comparing against a trusted public key configured outside XML.
- **Simple business rules**: expected `orderId`, `amount > 0` and `<= 1,000,000`, currency `VND`, recipient `SHOP-APPROVED`, right root/direct children structure.
- Signing and **serializing + reparsing XML** before verifying, testing XMLDSig beyond the signing-time in-memory DOM.
- A case where `amount` is altered after signing to demonstrate Reference digest failure.

**Critical limitation:** The example **does not create X.509 certificates, does not run PKIX, CRL, or OCSP**, and lacks a real authorization database. The `trust` column means **the key matched the application-configured pinned public key**; it does NOT mean a certificate is trusted under PKIX. The example models acceptance gates only and must not be used directly as a production invoicing/payment system.

### 7.2. Source: XmlSignatureTrustLayersDemo.java

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.security.KeyException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.util.List;
import javax.xml.XMLConstants;
import javax.xml.crypto.AlgorithmMethod;
import javax.xml.crypto.KeySelector;
import javax.xml.crypto.KeySelectorException;
import javax.xml.crypto.KeySelectorResult;
import javax.xml.crypto.XMLCryptoContext;
import javax.xml.crypto.XMLStructure;
import javax.xml.crypto.dsig.CanonicalizationMethod;
import javax.xml.crypto.dsig.DigestMethod;
import javax.xml.crypto.dsig.Reference;
import javax.xml.crypto.dsig.SignatureMethod;
import javax.xml.crypto.dsig.SignedInfo;
import javax.xml.crypto.dsig.Transform;
import javax.xml.crypto.dsig.XMLSignature;
import javax.xml.crypto.dsig.XMLSignatureFactory;
import javax.xml.crypto.dsig.dom.DOMSignContext;
import javax.xml.crypto.dsig.dom.DOMValidateContext;
import javax.xml.crypto.dsig.keyinfo.KeyInfo;
import javax.xml.crypto.dsig.keyinfo.KeyInfoFactory;
import javax.xml.crypto.dsig.keyinfo.KeyValue;
import javax.xml.crypto.dsig.spec.C14NMethodParameterSpec;
import javax.xml.crypto.dsig.spec.TransformParameterSpec;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamResult;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;

public final class XmlSignatureTrustLayersDemo {
    record Verdict(boolean core, boolean trusted, boolean business,
                   boolean accepted) {
        @Override public String toString() {
            return "core=" + core + " trust=" + trusted
                    + " business=" + business + " accept=" + accepted;
        }
    }

    static final class EmbeddedPublicKey extends KeySelector {
        PublicKey selected;

        @Override
        public KeySelectorResult select(KeyInfo info, Purpose purpose,
                AlgorithmMethod method, XMLCryptoContext context)
                throws KeySelectorException {
            if (info == null) {
                throw new KeySelectorException("Missing KeyInfo");
            }
            for (XMLStructure structure : info.getContent()) {
                if (structure instanceof KeyValue value) {
                    try {
                        PublicKey key = value.getPublicKey();
                        selected = key;
                        return () -> key;
                    } catch (KeyException e) {
                        throw new KeySelectorException(e);
                    }
                }
            }
            throw new KeySelectorException("No KeyValue found");
        }
    }

    static KeyPair newSigner() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        return generator.generateKeyPair();
    }

    static DocumentBuilderFactory safeDocumentFactory() throws Exception {
        DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(true);
        f.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
        f.setFeature("http://xml.org/sax/features/external-general-entities", false);
        f.setFeature("http://xml.org/sax/features/external-parameter-entities", false);
        f.setXIncludeAware(false);
        f.setExpandEntityReferences(false);
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        return f;
    }

    static Document document(String amount, String recipient) throws Exception {
        Document doc = safeDocumentFactory().newDocumentBuilder().newDocument();
        Element root = doc.createElement("order");
        root.setAttribute("orderId", "O-2026-001");
        doc.appendChild(root);
        append(doc, root, "amount", amount);
        append(doc, root, "currency", "VND");
        append(doc, root, "recipient", recipient);
        return doc;
    }

    static void append(Document d, Element parent, String name, String value) {
        Element child = d.createElement(name);
        child.setTextContent(value);
        parent.appendChild(child);
    }

    static Document signAndReparse(String amount, String recipient,
            KeyPair signer) throws Exception {
        Document doc = document(amount, recipient);
        XMLSignatureFactory factory = XMLSignatureFactory.getInstance("DOM");
        Reference ref = factory.newReference(
                "",
                factory.newDigestMethod(DigestMethod.SHA256, null),
                List.of(
                        factory.newTransform(Transform.ENVELOPED,
                                (TransformParameterSpec) null),
                        factory.newTransform(CanonicalizationMethod.EXCLUSIVE,
                                (TransformParameterSpec) null)
                ), null, null);
        SignedInfo info = factory.newSignedInfo(
                factory.newCanonicalizationMethod(
                        CanonicalizationMethod.EXCLUSIVE,
                        (C14NMethodParameterSpec) null),
                factory.newSignatureMethod(SignatureMethod.RSA_SHA256, null),
                List.of(ref));
        KeyInfoFactory keyFactory = factory.getKeyInfoFactory();
        KeyInfo keyInfo = keyFactory.newKeyInfo(
                List.of(keyFactory.newKeyValue(signer.getPublic())));
        DOMSignContext signContext =
                new DOMSignContext(signer.getPrivate(), doc.getDocumentElement());
        signContext.setDefaultNamespacePrefix("ds");
        factory.newXMLSignature(info, keyInfo).sign(signContext);

        TransformerFactory transforms = TransformerFactory.newInstance();
        transforms.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        transforms.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        transforms.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
        Transformer transformer = transforms.newTransformer();
        ByteArrayOutputStream xml = new ByteArrayOutputStream();
        transformer.transform(new DOMSource(doc), new StreamResult(xml));
        return safeDocumentFactory().newDocumentBuilder()
                .parse(new ByteArrayInputStream(xml.toByteArray()));
    }

    static Element singleDirectChild(Element root, String name) {
        Element found = null;
        for (Node child = root.getFirstChild(); child != null;
                child = child.getNextSibling()) {
            if (child.getNodeType() != Node.ELEMENT_NODE) continue;
            Element element = (Element) child;
            if (!name.equals(element.getLocalName())
                    || element.getNamespaceURI() != null) continue;
            if (found != null) return null;
            found = element;
        }
        return found;
    }

    static boolean businessValid(Document doc) {
        Element root = doc.getDocumentElement();
        if (!"order".equals(root.getLocalName())
                || root.getNamespaceURI() != null
                || !"O-2026-001".equals(root.getAttribute("orderId"))) {
            return false;
        }
        Element amount = singleDirectChild(root, "amount");
        Element currency = singleDirectChild(root, "currency");
        Element recipient = singleDirectChild(root, "recipient");
        if (amount == null || currency == null || recipient == null) {
            return false;
        }
        int childCount = 0;
        for (Node node = root.getFirstChild(); node != null;
                node = node.getNextSibling()) {
            if (node.getNodeType() == Node.ELEMENT_NODE) childCount++;
        }
        if (childCount != 4) return false;
        if (amount.getChildNodes().getLength() != 1
                || currency.getChildNodes().getLength() != 1
                || recipient.getChildNodes().getLength() != 1) {
            return false;
        }
        if (!"VND".equals(currency.getTextContent())
                || !"SHOP-APPROVED".equals(recipient.getTextContent())) {
            return false;
        }
        try {
            int value = Integer.parseInt(amount.getTextContent());
            return value > 0 && value <= 1_000_000;
        } catch (NumberFormatException e) {
            return false;
        }
    }

    static boolean expectedReferencePolicy(XMLSignature signature) {
        SignedInfo info = signature.getSignedInfo();
        if (!SignatureMethod.RSA_SHA256.equals(
                info.getSignatureMethod().getAlgorithm())
                || !CanonicalizationMethod.EXCLUSIVE.equals(
                info.getCanonicalizationMethod().getAlgorithm())
                || info.getReferences().size() != 1) {
            return false;
        }
        Reference reference = (Reference) info.getReferences().get(0);
        List<?> transforms = reference.getTransforms();
        return "".equals(reference.getURI())
                && DigestMethod.SHA256.equals(
                        reference.getDigestMethod().getAlgorithm())
                && transforms.size() == 2
                && Transform.ENVELOPED.equals(
                        ((Transform) transforms.get(0)).getAlgorithm())
                && CanonicalizationMethod.EXCLUSIVE.equals(
                        ((Transform) transforms.get(1)).getAlgorithm());
    }

    static Verdict evaluate(Document doc, PublicKey allowedSigner)
            throws Exception {
        Element root = doc.getDocumentElement();
        NodeList signatures =
                doc.getElementsByTagNameNS(XMLSignature.XMLNS, "Signature");
        if (signatures.getLength() != 1
                || signatures.item(0).getParentNode() != root) {
            return new Verdict(false, false, false, false);
        }
        EmbeddedPublicKey embedded = new EmbeddedPublicKey();
        DOMValidateContext context =
                new DOMValidateContext(embedded, signatures.item(0));
        context.setProperty("org.jcp.xml.dsig.secureValidation", Boolean.TRUE);
        XMLSignatureFactory factory = XMLSignatureFactory.getInstance("DOM");
        XMLSignature signature = factory.unmarshalXMLSignature(context);
        if (!expectedReferencePolicy(signature)) {
            return new Verdict(false, false, false, false);
        }
        boolean coreValid = signature.validate(context);
        boolean pinned = coreValid && embedded.selected != null
                && MessageDigest.isEqual(embedded.selected.getEncoded(),
                        allowedSigner.getEncoded());
        boolean rules = pinned && businessValid(doc);
        return new Verdict(coreValid, pinned, rules,
                coreValid && pinned && rules);
    }

    public static void main(String[] args) throws Exception {
        KeyPair trustedSigner = newSigner();
        KeyPair outsider = newSigner();

        Document good = signAndReparse("20000", "SHOP-APPROVED", trustedSigner);
        System.out.println("trustedValid=" +
                evaluate(good, trustedSigner.getPublic()));

        Document untrusted = signAndReparse("20000", "SHOP-APPROVED", outsider);
        System.out.println("unknownSigner=" +
                evaluate(untrusted, trustedSigner.getPublic()));

        Document badBusiness = signAndReparse("-10", "SHOP-APPROVED", trustedSigner);
        System.out.println("badBusiness=" +
                evaluate(badBusiness, trustedSigner.getPublic()));

        Document tampered = signAndReparse("20000", "SHOP-APPROVED", trustedSigner);
        singleDirectChild(tampered.getDocumentElement(), "amount")
                .setTextContent("90000");
        System.out.println("tampered=" +
                evaluate(tampered, trustedSigner.getPublic()));

        System.out.println("noCertificateChainValidation=true");
    }
}
~~~

### 7.3. Compile and Run

Save file as **XmlSignatureTrustLayersDemo.java**, using JDK 17 or higher:

~~~bash
javac -encoding UTF-8 --release 17 XmlSignatureTrustLayersDemo.java
java XmlSignatureTrustLayersDemo
~~~

No database, network, Maven, Gradle, certificate authority, or external JDK dependencies required. The demo creates fresh key pairs on every run and never uses/stores real people's private keys. **Never use such in-memory ephemeral key generation for production signing**; production keys typically reside in a key management system/HSM or policy-governed keystore.

### 7.4. Exact Verified Stdout

~~~text
trustedValid=core=true trust=true business=true accept=true
unknownSigner=core=true trust=false business=false accept=false
badBusiness=core=true trust=true business=false accept=false
tampered=core=false trust=false business=false accept=false
noCertificateChainValidation=true
~~~

**Compiled and run successfully on OpenJDK 24.0.2 with `--release 17`, verifying all 5 stdout lines.** These results are a Java/JDK demo on self-generated data, not output from an external CA or signing/certification service.

### 7.5. Interpreting Each Case

**1. trustedValid**

- `core=true`: XMLDSig SignatureValue and References are valid.
- `trust=true`: the verifying public key **matches the independently pinned public key**.
- `business=true`: the document has valid structure, amount 20000, currency VND, recipient SHOP-APPROVED per the simulated rules.
- `accept=true`: all three gates in the demo passed.

This **does not prove an X.509 certificate was verified**. The demo uses public-key pinning only.

**2. unknownSigner**

- An outsider generates a different key pair and signs completely valid business content.
- `core=true`: the cryptographic signature and Reference digest validate against the public key they embedded in `KeyInfo`.
- `trust=false`: the public key does not equal the key trusted by the application.
- `business=false`: in the sample code this is **gated evaluation**, meaning `businessValid()` is not called when trust fails; it does not mean amount/currency in this document are necessarily wrong.
- `accept=false`: fails the trust gate and is not processed.

This is the exact illustration showing **"verifying successfully using KeyValue in XML" does not mean "the certificate or signer is trusted."**

**3. badBusiness**

- The signer uses the exact pinned key.
- The amount `-10` was signed as-is by the signer, so `core=true` and `trust=true`.
- `business=false`: amount is not positive, violating the contract.
- `accept=false`: **a valid signature does not make a negative amount valid**.

**4. tampered**

- The XML was validly signed with amount=20000.
- After signing, the app simulates an attacker altering the DOM to amount=90000 without **regenerating the signature**.
- Core Reference validation fails, so `core=false`.
- The `trust=false` and `business=false` flags in code reflect **gated evaluation**: the program halts subsequent steps if core fails.
- `accept=false`: tampered content is not processed.

**5. noCertificateChainValidation**

This line is an explicit label so learners do not misread the demo as having verified a CA chain. **There are zero X.509 certificates or `CertPathValidator` calls in the program.** To evaluate real certificates, an independent PKIX step must be added.

---

## 8. Code Analysis: Where Trust Boundaries Are Created

### 8.1. Why Check Reference Policy Before Validating?

`expectedReferencePolicy` permits only:

~~~text
SignatureMethod = RSA-SHA256
DigestMethod    = SHA-256
CanonicalizationMethod = Exclusive C14N
References      = exactly 1
Reference URI   = "" (whole document)
Transforms      = Enveloped + Exclusive C14N
~~~

If XML is signed using a **different reference URI**, it might protect only a child node rather than the content business logic reads. If signed with an out-of-profile algorithm or referencing an external URL, this application has no reason to accept it.

**Never use the demo's policy as a mandatory whitelist for every XMLDSig profile.** SAML, SOAP, e-invoices, and detached signatures have different rules requiring dedicated criteria. What matters is an **explicit, minimal, tested profile**, rather than auto-accepting every XMLDSig the library can process.

### 8.2. Why Does the Demo Still Include `EmbeddedPublicKey`?

Because the lesson's goal is to **observe the difference between core validity and trust**. Reading the signer-supplied `KeyValue` lets us demonstrate:

~~~text
Outsider's KeyInfo
    │
    ├── core signature validate → true
    └── independently pinned public key compare → false
~~~

**In production applications, it is better to verify directly using a public key chosen from a trusted registry or a validated X.509 certificate**, rather than extracting an embedded `KeyValue` and categorizing trust afterward. If you must use an embedded key for verification, combine it with a strict allowlist/trust policy and tight identity binding.

### 8.3. Why Compare Keys with `MessageDigest.isEqual`?

The code compares encoded public keys to simulate a registry trusting **one key**. Using `MessageDigest.isEqual` on byte arrays is a deterministic comparison technique; **do not think it creates PKIX trust**. Trust/rotation/revocation management and related policies must still exist outside XML.

With multiple partners, a trusted registry can map **keyId/certificate fingerprint → partner identity/tenant/permissions**, where an XML-supplied ID serves only as a candidate lookup hint. **Never auto-register unknown public keys**.

### 8.4. Why Read the Exact Node from the Same DOM?

`businessValid` inspects root and the direct child nodes of **the Document used in core validation**. It does not grab an arbitrary `Order` elsewhere via `getElementsByTagName(...).item(0)`, reducing "verify one node, process another" risk.

The code also checks direct element child count and exact values, yet **is not a general-purpose XML schema validator**. A real XMLDSig application needs a namespace/schema profile, unique ID handling, content/transform scoping, and a thoroughly validated domain model.

### 8.5. Never Consume Data Before Verification

In `evaluate`, `businessValid` runs only when both core and pinned key are true. The `business=false` flags when earlier gates fail should be read as **not evaluated/denied**, not as evidence about the payload itself.

In production APIs, richer result types can be used:

~~~text
VerificationStatus:
  CORE_INVALID
  UNTRUSTED_KEY_OR_CERT
  SIGNER_NOT_AUTHORIZED
  BUSINESS_INVALID
  REPLAY_OR_EXPIRED
  ACCEPTED
~~~

Never put full XML messages, certificate private fields, or raw exception stack traces into public responses. Failure reasons can be logged internally in detail per audit policy while returning generic error codes to clients to avoid leaking verification internals.

---

## 9. Evaluating Certificate Trust with PKIX in Production

### 9.1. General Workflow

~~~text
Signature/KeyInfo X509Data
             │
             ▼
Extract and parse candidate X509Certificate
             │
             ▼
Build certificate chain via issuer identifiers
             │
             ▼
PKIX CertPathValidator + app-managed TrustAnchors
             │
             ▼
Time, KeyUsage/EKU, revocation, and policies
             │
             ▼
Bind signer identity ↔ trusted registry / authorized partner
             │
             ▼
Use leaf public key matching XML SignatureMethod
             │
             ▼
XMLDSig core + Reference scope + business validation
~~~

**The check order of parts may vary for security goals**, but no step may be skipped if part of the security contract.

### 9.2. CertPathValidator and CertPathBuilder

- **`CertPathValidator.getInstance("PKIX")`** verifies an existing `CertPath` against PKIX parameters.
- **`CertPathBuilder.getInstance("PKIX")`** can assist in building a certificate path given constraints and authorized certificate stores.
- **`PKIXParameters`** carries trust anchors, time, and validation policies.
- **`PKIXRevocationChecker`** is an additional mechanism controlling revocation behavior per implementation.
- **`X509Certificate.checkValidity(date)`** checks dates yet **does not replace full PKIX validation**.
- **`KeyStore`** is a source capable of holding trusted certificate entries; merely having a cert in a store does not mean that cert is authorized for every action.

Depending on infrastructure, a chain sent in `X509Data` may be incomplete or contain untrusted certificates. Never automatically treat the first/last certificate in XML as a trust anchor.

### 9.3. Revocation and Verification Time

A certificate expired/revoked today while a document signed years ago may require **long-term validation**. Verifying historical validity cannot rely solely on an XML `signingTime` field, because the signer can self-declare that timestamp.

You need a **trusted timestamp**, revocation evidence, and an evidence retention policy matching business/legal standards if confirming a signature was valid at a past point in time.

Never automatically "roll back verification time" to an XML `SigningTime` without trusted time evidence.

### 9.4. Trusted Certificate Yet Unauthorized Signer

A trusted public CA can issue millions of certificates. "Chains to a trusted CA" does not automatically mean that certificate belongs to **partner A** or has permission to approve **tenant B's invoice**.

After verifying the chain, the system must verify **identity/authorization binding**, e.g.:

~~~text
certificate identity → registered partner ID
registered partner   → allowed tenants
partner role         → allowed document types
role/contract        → amount threshold and time window
current policy       → not disabled/suspended
~~~

These rules belong to the application and can vary by contract; XMLDSig libraries have no knowledge of them.

---

## 10. Replay, Business State, and Authority to Use Signed Data

### 10.1. Signed Fields Must Cover the Decision

If business logic processes **amount, currency, recipient, orderId, expiry**, those decision fields must lie inside the Reference-protected region or be verified by another trusted mechanism.

A request whose signature covers `amount` without covering `recipient` allows an attacker to change the recipient while core signature validation still passes for the signed part. This is typically a **signature scope policy** flaw, not a bug in RSA.

### 10.2. Never Treat Signature Pass as Current User Authorization

A validly signed document issued by a partner can be forwarded by another client. The client submitting the document **does not automatically become the signer**, nor does the signature replace the current sender's session authentication. If business requirements demand authority from both sender/requester, also verify API authn/authz.

### 10.3. Idempotency/Replay Prevention

Example processing flow:

~~~text
1. Parse XML safely, enforce size/depth limits.
2. Verify XMLDSig scope + cryptographic validity.
3. Confirm signer identity/trust/authorization.
4. Check domain fields and document profile.
5. Check operationId/nonce/expiry and existing state.
6. Within an appropriate transaction, record unique operationId.
7. Execute the business operation once.
8. Commit and return deterministic result; retries use idempotency contract.
~~~

A signature can remain cryptographically valid forever if the data is unaltered; that does not permit **executing a payment order infinitely many times**.

### 10.4. Do Not Invent Absolute "Non-Repudiation" from XMLDSig Alone

A digital signature is important cryptographic evidence, yet inferring **legal intent, agency authority, or non-repudiation** also depends on certificates, private key management, time evidence, signing workflows, contracts, and applicable law.

Never log "valid signature → person A definitely agreed to all terms" if you only verified the core signature.

---

## 11. Common Mistakes and Fixes

| Mistake | Why wrong | Resolution |
| --- | --- | --- |
| Core validate true → accept | Does not prove trust/business | Separate gates |
| Calling only `SignatureValue.validate` | Can miss Reference digest failures | Use `XMLSignature.validate` |
| Trusting XML-embedded `KeyInfo/KeyValue` | Sender can generate any key | Independent trusted pin/PKIX |
| `X509Data` holds cert → cert trusted | Chain/trust anchor unverified | `CertPathValidator`/PKIX policy |
| Valid CertPath → signer authorized for money | CA trust does not grant business role | Identity mapping + authorization |
| Valid CertPath → valid payload | PKIX knows nothing of business rules | Domain validation |
| Negative amount still core true | Signer can sign bad data | Check amount/currency/recipient |
| Treating old signed XML as a new request | Replay/double processing | Idempotency/nonce/state |
| Using an arbitrary truststore | Unapproved CAs get trusted | Partner-scoped trust anchors |
| Disabling revocation checking for speed | Risk of accepting revoked certs | Clear revocation policy and tests |
| Using self-declared signingTime to accept old cert | Time can be untrustworthy | Trusted timestamp/evidence |
| Taking the first `Signature` in document | May select wrong signature | Exact count/placement |
| Verify signed node A, business reads node B | XML signature wrapping | "See what is signed" |
| Accepting duplicate IDs | Resolver may pick wrong element | Unique ID enforcement |
| Reference pointing to file/http URL | Risk of SSRF/file access, wrong scope | Strict URI allowlist |
| Allowing arbitrary XSLT transforms | Increases DoS/complexity risk | Secure validation, allowlist |
| Using SHA-1/MD5 | Weak algorithms, may be blocked by JDK | Modern SHA-256+ per policy |
| Disabling secure validation | Loses hardening | Enable/verify runtime policy |
| Allowing DTD/XXE in XML input | File/network leaks prior to verification | JAXP parser hardening |
| Parsing XML multiple times with different schemas | Consuming a different node than signed | Keep same verified DOM/model |
| Logging raw signed XML and private data | Leaks PII/identifiers | Redacted diagnostics |
| Not testing tampering | Unknown whether Reference scope suffices | Mutate every business field |
| Testing only self-generated valid samples | Misses wrapping/rogue signer | Negative/adversarial tests |

### 11.1. Why Can a "Right" Key/Cert Fail Verification?

Possible causes:

- Signature or document was modified.
- Reference URI/digest differs from content.
- Canonicalization or namespaces changed outside profile allowances.
- Weak algorithm rejected by JDK secure validation.
- Wrong public key compared to signing private key.
- Reference resolver missing ID registration.
- Input transformed/normalized by parser outside signed scope.
- Signature sits outside document profile placement or multiple signatures exist.
- XMLDSig format mismatches protocol requirements.

Usually check **`XMLSignature.validate`** first, then solely for diagnostics, check **`SignatureValue.validate`** and **`Reference.validate`** on the same context. Never print raw XML containing sensitive data to public logs.

### 11.2. Why Does the System Still Reject a Valid Signature?

Because it passes one layer while failing another:

~~~text
CORE_VALID / UNTRUSTED_SIGNER
CORE_VALID / CERT_EXPIRED
CORE_VALID / CERT_REVOKED
CORE_VALID / SIGNER_UNAUTHORIZED
CORE_VALID / BUSINESS_INVALID
CORE_VALID / DUPLICATE_OPERATION
CORE_VALID / EXPIRED_REQUEST
~~~

Those are **correct and necessary outcomes**, with no contradiction.

---

## 12. Layered Defense Testing

| Test case | Core | Trust | Business | Accept |
| --- | --- | --- | --- | --- |
| Trusted key, valid | PASS | PASS | PASS | Potentially PASS |
| Unknown key self-signs XML | PASS | FAIL | Not needed | FAIL |
| Trusted key, negative amount | PASS | PASS | FAIL | FAIL |
| Trusted key, edit amount after sign | FAIL | Not needed | Not needed | FAIL |
| Edit `SignatureValue` | FAIL | Not needed | Not needed | FAIL |
| Edit Reference-protected part | FAIL | Not needed | Not needed | FAIL |
| Signature protects only auxiliary node | May PASS | PASS | Scope FAIL | FAIL |
| Duplicate XML ID / wrapping | Rejected per profile | — | — | FAIL |
| Multiple `Signature`s outside profile | Rejected | — | — | FAIL |
| XML with external Reference URI | Rejected per policy | — | — | FAIL |
| DTD/XXE input | Blocked prior to verify | — | — | FAIL |
| Unpinned/untrusted self-signed X.509 | May PASS | FAIL | — | FAIL |
| Chain to disallowed CA | May PASS | FAIL | — | FAIL |
| Expired certificate | May PASS | FAIL per policy | — | FAIL |
| Revoked certificate | May PASS | FAIL per policy | — | FAIL |
| Trusted cert, wrong identity | PASS | Signer binding FAIL | — | FAIL |
| Trusted cert, missing role | PASS | Authorization FAIL | — | FAIL |
| Trusted cert, wrong recipient | PASS | PASS | FAIL | FAIL |
| Trusted cert, duplicate operationId | PASS | PASS | Replay FAIL | FAIL |
| Trusted cert, expired request | PASS | PASS | FAIL | FAIL |
| Old cert with trusted timestamp | Per signature policy | PKIX per evidence | Per contract | Potentially PASS |

**Table reflects test expectations under the sample policy**; not every case can be built with the demo code. PKIX/revocation/wrapping cases need integration tests with real certificate chains, truststores, and schemas.

### 12.1. Unit Tests vs. Integration Tests

**Unit tests:** ephemeral key pairs, signed DOM, field mutations, pin comparisons, business predicate checks; these are what the demo executes.

**Integration tests:** real test CA certificates, expired/revoked certificates, CRL/OCSP in test environments, KeyUsage/EKU, partner registries, signed SOAP/SAML/e-invoice envelopes, duplicate IDs, detached refs, data stream limits, and replay state.

**Security/adversarial tests:** payloads with XML Signature Wrapping, extra unsigned `Order`s, multiple `Signature`/`Reference`s, duplicate attributes/mixed namespaces, external URI schemes, DTDs, and entity expansion. Run in a sandbox, never touching production files/networks.

### 12.2. A Crucial Test: Mutate Every Business Field

Starting from a validly signed document, mutate each field one by one:

- amount
- currency
- recipient
- operationId
- tenantId
- issuedAt/expiresAt

If any decision-affecting field can change while the core signature still PASSes, **that field may be outside the protected scope**, or there is a resolver/DOM mapping bug. Never deploy to production until profile coverage is confirmed.

---

## 13. Self-Practice Exercises

1. Run `XmlSignatureTrustLayersDemo` and explain why `unknownSigner` has `core=true` yet `trust=false`.
2. Change `badBusiness` amount from `-10` to `500` and check the business condition.
3. Change recipient from `SHOP-APPROVED` to `SHOP-UNKNOWN` while signing with the trusted key; explain core/trust/business.
4. Mutate `currency` after signing; predict the Reference validation outcome.
5. Modify XML `SignatureValue` after signing; explain the difference from mutating Reference data.
6. Add a second `Order` outside Reference scope in another profile and sketch an XML Signature Wrapping scenario.
7. Build a utility extracting **a single direct child** by namespace URI/local name and rejecting duplicates.
8. Compare `XMLSignature.validate` with `getSignatureValue().validate` and individual `Reference.validate` on tampered XML.
9. Sign with an outsider key while putting their own public `KeyValue` in `KeyInfo`; explain why core still passes.
10. Swap `KeyInfo` with a key mismatching `SignatureValue`; explain the crypto failure.
11. Create a test certificate chain with a test Root CA pinned in a truststore; never use production certificates.
12. Create expired/revoked certificates in a test PKI; verify revocation policy behavior.
13. Add signer authorization by tenant/role/amount threshold, separate from certificate trust.
14. Assign an `operationId` per XML; persist unique idempotency records and reject replays.
15. Add issuer/subject identity mapping based on real certificate attributes rather than raw self-asserted XML `<signerName>`.
16. Add limits on Reference/Transform counts and URL scheme allowlists per profile.
17. Switch `Reference URI=""` to `URI="#data"` in a profile with valid IDs; update code to enforce proper scope.
18. Test XML with multiple `Signature` elements and reject rather than picking the first signature.
19. Create XML with a different namespace prefix yet identical URI; test parser/profile behavior.
20. Test XML with DOCTYPE and an external entity pointing to a dummy URL/file; verify the parser rejects prior to validation.
21. Construct an error response carrying only public code/correlation ID, without dumping XML/certificate details.
22. Write a 4-layer test matrix: core, trust, authorization, business + replay.
23. Design a timestamp verification policy before accepting currently expired certificates.
24. Compare trusted public key pinning with PKIX trust anchors and state the key rotation responsibilities of each.

## 14. Pre-Production Checklist

- [ ] Is there an explicit XMLDSig profile: enveloped/enveloping/detached, References, and transforms?
- [ ] Is the JAXP parser configured against DTD/XXE, namespace-aware, with input limits?
- [ ] Are external Reference URIs disallowed outside an allowlist?
- [ ] Is JDK secure validation mode enabled/verified?
- [ ] Do signature/digest/canonicalization algorithms match the current allowlist?
- [ ] Is `XMLSignature.validate` used for core validation, rather than only `SignatureValue`?
- [ ] Are all critical References verified, with explicit policies for Manifest/extra objects?
- [ ] Do `Signature` and `Reference` counts/placements match the document profile?
- [ ] Are duplicate IDs, XML wrapping, and unsigned business-critical fields eliminated?
- [ ] Does the business parser consume **the exact signed/verified node**, not a lookalike node?
- [ ] Is auto-trusting externally supplied `KeyInfo`/`KeyValue`/`X509Data` forbidden?
- [ ] Is the public key chosen from an independent trusted source, or the certificate chain PKIX-validated?
- [ ] Are `TrustAnchor`/truststores controlled and updated per organizational policy?
- [ ] Are certificate validity period, KeyUsage/EKU, algorithms, and revocation properly checked?
- [ ] Is trusting self-declared `SigningTime` in place of a trusted timestamp/evidence forbidden?
- [ ] Is signer identity mapped to a registered partner/tenant/account?
- [ ] Is signer authorization verified by document type, role, and monetary scope?
- [ ] Are business rules applied after crypto/trust checks and on signed data?
- [ ] Are `operationId`/idempotency/expiry/replay policies enforced when XML triggers state changes?
- [ ] Does the audit trail record each gate's status without dumping secrets/raw XML to public channels?
- [ ] Does error handling fail closed on unknown algorithms/certs/reference scopes?
- [ ] Are there tests for tampering, unknown keys, invalid business data, expired/revoked certs, and unauthorized signers?
- [ ] Are there adversarial tests for wrapping, duplicate IDs, external references, and XXE?
- [ ] Are procedures established for key management, certificate rotation/revocation, truststore updates, and incident response?
- [ ] Is avoiding reliance on demo public-key pinning as proof of PKIX certificate validation enforced?
- [ ] Are only APIs/algorithms and JDK security policies supported in the current runtime used?

## Conclusion

**A valid XML signature, a trusted certificate, and business-valid data are distinct properties.** `XMLSignature.validate(...)` only confirms the **core cryptographic validity** of `SignatureValue` and `Reference`s; it does not treat `KeyInfo` as a trusted identity, does not validate PKIX certificate paths/revocation per business policy, does not know whether the signer has authority, and does not know whether the amount or recipient is valid.

Therefore, accepting business-impacting XML requires **all gates**: safe parsing → validate signature and signed scope → verify key/certificate trust from an independent source → map identity and authorization → verify business/replay/idempotency rules. **A valid signature over bad data must still be rejected**; a valid signature from an unknown party must also be rejected; modified content must fail cryptographic core validation.

The Java 17+ example above demonstrated all four cases using a small controlled signature profile, while transparently stating **it uses public-key pinning only and does not fake PKIX validation**. In real deployments, always adhere to industry/XML standards, PKI, and organizational security policies.

**Official, currently applicable documentation:**

- [W3C XML Signature Syntax and Processing Version 1.1](https://www.w3.org/TR/xmldsig-core/)
- [Oracle Java SE 26 — XML Digital Signature API Overview and Tutorial](https://docs.oracle.com/en/java/javase/26/security/java-xml-digital-signature-api-overview-and-tutorial.html)
- [XMLSignature — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignature.html)
- [DOMValidateContext — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/dom/DOMValidateContext.html)
- [XMLSignatureFactory — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignatureFactory.html)
- [KeyInfo and KeyValue — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/keyinfo/package-summary.html)
- [Oracle Java SE 26 — Java PKI Programmer's Guide](https://docs.oracle.com/en/java/javase/26/security/java-pki-programmers-guide.html)
- [CertPathValidator — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/CertPathValidator.html)
- [PKIXParameters — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/PKIXParameters.html)
- [PKIXRevocationChecker — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/PKIXRevocationChecker.html)
- [DocumentBuilderFactory — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html)
- [JAXP Security Guide — Java SE 17](https://docs.oracle.com/en/java/javase/17/security/java-api-xml-processing-jaxp-security-guide.html)
- [Microsoft — XML Digital Signature Security Considerations](https://learn.microsoft.com/en-us/windows/win32/seccrypto/xml-digital-signature-security-considerations)
