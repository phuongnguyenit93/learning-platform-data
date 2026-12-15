# KeyInfo, Key Selection, and Trust Sources in XML Signatures (Java)

## 1. Objective: A Valid Signature Does Not Mean a Trusted Signer

**XML Digital Signature (XMLDSig)** allows signing and verifying the integrity of referenced parts inside XML. In Java, the current APIs belong to the `java.xml.crypto` module, specifically `javax.xml.crypto.dsig`, `javax.xml.crypto.dsig.keyinfo`, and `javax.xml.crypto.KeySelector`.

A signature can be **cryptographically valid** while being **untrusted regarding the signer's identity**. For example, an attacker generates their own RSA key pair, signs XML with their private key, and puts the public key inside `<KeyInfo><KeyValue>...</KeyValue></KeyInfo>`. If the application extracts the key directly from the XML and calls `XMLSignature.validate()`, cryptographic verification may return `true`: the signature is valid for the key supplied by the sender. However, that **does not prove the key belongs to a legitimate partner**.

The lesson **"KeyInfo, Key Selection, and Trust Sources"**, under the **XML Signatures** topic, clarifies three verification layers that must be separated:

1. **Cryptographic signature validation:** do the signature and `Reference` digests match the selected key?
2. **Key trust/authorization:** does the key or certificate belong to the set trusted by the application **from an independent source**, and is it valid for the right partner, purpose, and time?
3. **Document semantics:** is the data consumed by the application actually **the signed portion**, with valid structure, ID, and transaction/request details?

Only when all three layers satisfy business policy can an XML message be accepted.

After this lesson, you will know:
- The structure of `Signature`, `SignedInfo`, `Reference`, `DigestValue`, `SignatureValue`, and `KeyInfo`.
- The meaning and limits of `KeyValue`, `KeyName`, `X509Data`, and `RetrievalMethod`.
- The roles of `KeySelector` and `DOMValidateContext`.
- Why `KeyInfo` is a *hint for finding a key*, not a trust anchor.
- How to retrieve keys from trusted configuration/trust stores/PKI and prevent key-name spoofing.
- The differences among **public-key pinning**, **PKIX certificate-path validation**, **signer identity policy**, and **signature verification**.
- How to guard `Reference URI`, avoiding external URIs, duplicate IDs, and XML Signature Wrapping.
- How to use `org.jcp.xml.dsig.secureValidation` properly on current JDKs.
- How to design rotation policies, diagnostics, and integration tests.

**Currency:** Java SE 26 continues to provide the XML Digital Signature API. The full example uses Java 17+, RSA-2048 with RSA-SHA256 and SHA-256, running purely on the JDK with no external libraries. Compiled with `javac --release 17` and run on OpenJDK 24: **23/23 assertions PASS**.

## 2. Examining the Whole XML Signature Before Discussing KeyInfo

An illustrative structural example of an XML signature:

```xml
<Envelope>
  <Payload Id="payload">amount=100;to=partner</Payload>
  <ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
    <ds:SignedInfo>
      <ds:CanonicalizationMethod Algorithm="..." />
      <ds:SignatureMethod Algorithm="..." />
      <ds:Reference URI="#payload">
        <ds:Transforms>...</ds:Transforms>
        <ds:DigestMethod Algorithm="..." />
        <ds:DigestValue>...</ds:DigestValue>
      </ds:Reference>
    </ds:SignedInfo>
    <ds:SignatureValue>...</ds:SignatureValue>
    <ds:KeyInfo>
      <ds:KeyValue>...</ds:KeyValue>
    </ds:KeyInfo>
  </ds:Signature>
</Envelope>
```

The `...` markers are omissions in an **illustrative diagram**, not complete XML suitable for verification. The program in Section 12 generates real XMLDSig output.

Components:

| Component | Role | Security note |
| --- | --- | --- |
| `SignedInfo` | Contains algorithms and signed `Reference`s | Accept only policy-compliant algorithms and references |
| `Reference URI` | Indicates the node/data source being digested | Do not arbitrarily fetch external URIs or unexpected IDs |
| `DigestValue` | Digest of transformed content | Checks integrity of reference content |
| `SignatureValue` | Signature over canonicalized `SignedInfo` | Requires the right public key to verify |
| `KeyInfo` | Information helping the receiver **locate** the key | **Does not prove the key is trusted** |
| `KeyValue` | Public key embedded in XML | The XML sender can generate a key themselves |
| `KeyName` | Key name/alias hint | The transmitted name can be spoofed |
| `X509Data` | Certificate/issuer/serial/subject/SKI... | Certificates inside XML still require separate trust validation |

In common XMLDSig layouts, `KeyInfo` sits outside `SignedInfo` and is not automatically protected by the signature unless a dedicated `Reference` covers it. Even if signed, key information **still cannot establish trust out of itself**; an independent trust source is required.

### 2.1. What Happens During Verification?

```text
Receive untrusted XML
        |
        v
Parse XML safely with limits
        |
        v
Identify exact Signature + Payload + Reference
        |
        v
Read KeyInfo (hint, not authority)
        |
        v
KeySelector / trusted-key registry / PKIX
        |
        +-- No trusted key found -> REJECT
        |
        v
XMLSignature.validate(context)
        |
        +-- Digest / Signature invalid -> REJECT
        |
        v
Check policy: right partner, document, permissions, time
        |
        +-- Non-compliant -> REJECT
        |
        v
Consume THE EXACT verified Payload node
```

Never invert this flow into "find any public key in XML, see `validate==true`, and trust every field in the document."

## 3. What Does `KeyInfo` Actually Mean?

`javax.xml.crypto.dsig.keyinfo.KeyInfo` represents the `<ds:KeyInfo>` tag. It is an `XMLStructure` containing a list of structures that assist in finding a key.

Basic APIs:

```java
KeyInfoFactory kif = xmlSignatureFactory.getKeyInfoFactory();
KeyInfo info = kif.newKeyInfo(
        List.of(kif.newKeyName("partner-prod")));
```

This is a **snippet**, requiring a valid `xmlSignatureFactory` and imports from `javax.xml.crypto.dsig.keyinfo` / `java.util`.

`KeyInfo.getContent()` returns a non-empty, unmodifiable list that may contain several types of `XMLStructure`. `KeyInfo.getId()` returns an optional ID if present.

According to the Oracle Java SE 26 XML Digital Signature API tutorial, `KeySelector` locates and **may validate** keys based on information in `KeyInfo`. The documentation also warns that a selector merely extracting `KeyValue` for verification is an **academic example** that **does not verify whether the key is trusted**.

### 3.1. KeyInfo Is Not Mandatory

`KeyInfo` is optional in XMLDSig. When the application **already knows the trusted key from configuration**, it can use:

```java
DOMValidateContext context =
        new DOMValidateContext(trustedPublicKey, signatureNode);
```

This is a snippet; `trustedPublicKey` must come from a **trusted configuration source**, and `signatureNode` must be the exact `ds:Signature`. When using the `Key` constructor, `DOMValidateContext` uses a corresponding singleton key selector. **`KeyInfo` is not required** to verify against a known public key.

This is often the easiest option to control for fixed integrations with a single partner/key.

## 4. Types of KeyInfo Content and Trust Levels

### 4.1. `KeyValue`: Exposes a Key Without Proving Identity

XML can embed RSA/DSA/EC public-key material per the provider and XMLDSig standard:

```xml
<ds:KeyInfo xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
  <ds:KeyValue>
    <!-- Public key content per XMLDSig standard -->
  </ds:KeyValue>
</ds:KeyInfo>
```

A naive selector:

```java
if (structure instanceof KeyValue keyValue) {
    return () -> keyValue.getPublicKey();
}
```

This is merely an **illustrative idea**, not a complete `KeySelector` implementation. It picks the public key directly from untrusted XML. For a message self-signed by an attacker with their own key, cryptographic verification will still return `true`.

Safer approach when using pinning:
- Retrieve the **trusted public key** from an independently managed trust registry/keystore.
- If `KeyValue` is sent, match it against the pinned key, or ignore it and use the trusted key directly.
- Return only the trusted key to the verifier.
- Never auto-onboard a new key just because an XML arrives with an unknown `KeyValue`.

### 4.2. `KeyName`: An Alias, Not an Authenticated Identity

`KeyName` holds a hint name, such as `partner-prod`:

```xml
<ds:KeyInfo xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
  <ds:KeyName>partner-prod</ds:KeyName>
</ds:KeyInfo>
```

This value **is supplied by the XML source** and can be set to any string. It is only useful if the application maintains a **mapping outside the XML**:

```text
"partner-prod" -> approved public key in trusted registry
"partner-old"  -> old key still valid during rollover window
"unknown"      -> REJECT
```

An attacker can write `partner-prod` into `KeyInfo`, yet **cannot produce a valid signature using the partner's private key merely by using the right name**. The selector retrieves the trusted key, and `SignatureValue` must still pass verification against that key.

Never allow a new `KeyName` to automatically create an entry in the trusted registry.

### 4.3. `X509Data`: X.509 Certificate Information

`X509Data` can contain:
- `X509Certificate`;
- `X509IssuerSerial`;
- `X509SubjectName`;
- `X509SKI` (subject key identifier);
- `X509CRL`;
- or other contract-specific structures.

It helps locate a certificate or related certificate chain, yet **a certificate sent inside XML is not a trust anchor**.

To trust an X.509-based signature, the application typically must:
1. Locate the candidate leaf certificate/public key.
2. Build and validate a PKIX **certificate path** up to a trust anchor **configured outside XML**.
3. Check the validity period at a well-defined verification time per policy.
4. Check appropriate key usage and extended key usage policies if applicable.
5. Check revocation (CRL/OCSP) per policy, including explicitly defined fail-open/fail-closed behavior.
6. Bind the validated certificate to the **exact partner/tenant/role** permitted by the system to sign this document type.
7. Use the accepted leaf's public key to verify XMLDSig.
8. Only consume signed content once structure and business policies are satisfied.

**Specifically:** A certificate chain valid to a public CA **does not automatically confer authority to sign your internal orders/documents**. Identity and authorization are separate steps. Conversely, a service that only needs to trust a pinned partner key does not necessarily need PKI if the contract permits pinning.

### 4.4. `RetrievalMethod`: A Reference for Fetching a Key

`RetrievalMethod` can contain a URI/reference to key material. If a program automatically fetches external URLs from untrusted `KeyInfo`, it introduces SSRF risks and violates trust boundaries.

Safe default policy:
- Do not automatically dereference external URLs from untrusted `RetrievalMethod`.
- Restrict remote resolution using `URIDereferencer` or reject it outright.
- If an external key directory is required, the endpoint must come from **trusted configuration**, with dedicated identity/TLS, policy, caching, timeouts, and rotation.
- Successfully downloading a certificate/public key **does not prove it is trustworthy**.

## 5. Separating Four Decisions About "Trust"

| Decision | Question to Answer | Where Handled |
| --- | --- | --- |
| **Key discovery** | Where do we get the candidate public key? | KeyInfo/KeyName/KeyValue/X509Data or config |
| **Key trust** | Is the key in the accepted set? | Pinning, trusted registry, certificate-path policy |
| **Crypto validation** | Do signature/digests verify against the selected key? | `XMLSignature.validate()` |
| **Authorization + payload binding** | Is this key authorized to sign that document/partner and the exact signed object? | Business + XML structure policy |

You cannot collapse all four into a single boolean simply by calling `XMLSignature.validate()`.

### 5.1. Key Material Is Not a Trust Anchor

Trusted sources can be:
- Public keys/certificates provisioned via secure administrative channels.
- Local `PKCS12`/`JKS` keystores deployed and updated under change control.
- Trust anchors used for PKIX and partner identity rules.
- An authenticated and access-controlled key registry/KMS/HSM.
- Versioned key configuration scoped by partner/tenant/environment.

Untrusted inputs include:
- Embedded `KeyValue` in XML.
- `KeyName` or `X509SubjectName` declared by the sender.
- Certificate chains attached by the XML itself before validation.
- `RetrievalMethod` URLs specified by XML.

### 5.2. When to Use Pinning?

**Public-key pinning** is useful when an integration has a small number of partners with pre-known public keys. The application fetches the key from a trusted source, checks that any embedded public key matches the trusted key (if present), and verifies. Administration must enforce:
- New keys approved **out-of-band**.
- Trusted key sets scoped by partner and algorithm.
- Time-limited rollover windows.
- Key revocation/emergency removal.
- Auditing for all trust configuration changes.

Never automatically update a pin when XML presents a mismatched `KeyValue`. Pinning reduces CA dependence while shifting key lifecycle responsibilities to the organization.

### 5.3. When to Use PKIX?

**PKIX path validation** fits when policy relies on a PKI system: many keys/certificates, chains to trusted CAs, and identity determination from certificate attributes.

`CertPathValidator.getInstance("PKIX")`, `PKIXParameters`, `TrustAnchor`, and `CertPathBuilder` are current Java Security APIs. However, certificate chains/trust are only one piece; the application must still map the signer to roles/tenants and allowed signing profiles.

### 5.4. Verification Time

A signature might be created before a certificate expires, yet by verification time the certificate has expired. Deciding whether to trust historical signatures requires a **trusted timestamp or time evidence**, certificate status, and archival/evidence policies. Do not simply take a self-asserted `SigningTime` from XML and treat it as a trusted timestamp.

## 6. `KeySelector` and `DOMValidateContext`

`javax.xml.crypto.KeySelector` is an abstract class with the method:

```java
KeySelectorResult select(
        KeyInfo keyInfo,
        KeySelector.Purpose purpose,
        AlgorithmMethod method,
        XMLCryptoContext context)
        throws KeySelectorException;
```

Each parameter:

- `keyInfo`: hint for finding the key; may be `null` if omitted.
- `purpose`: intended use of the key, e.g., `VERIFY`.
- `method`: associated algorithm, such as RSA-SHA256.
- `context`: the XML crypto processing context; can hold application config.
- `KeySelectorResult`: object returning the selected `Key`.

A practical implementation should:
- Verify the expected `purpose` and algorithm allowlist.
- Never fetch keys from untrusted URIs.
- Look up partner keys strictly in trusted sources.
- Reject empty `KeyInfo`, unknown aliases, or disallowed keys.
- Keep key/trust policies consistent with document type/tenant.

### 6.1. `DOMValidateContext` Directly Receiving a Trusted Key

```java
DOMValidateContext ctx =
        new DOMValidateContext(knownPartnerPublicKey, signatureElement);
ctx.setProperty(
        "org.jcp.xml.dsig.secureValidation",
        Boolean.TRUE);
```

When there is only one trusted partner key, this can be simpler than writing a custom `KeySelector`. However, the application **still** needs to check Reference URIs, the signed element, document structure, and authorization.

### 6.2. When There Are Multiple Keys: Selector Backed by a Trusted Registry

`KeyName` is only an alias. Application-managed registry:

```java
Map<String, PublicKey> approved = Map.of(
        "partner-prod", trustedPartnerPublicKey
);
```

The selector can use the alias to fetch the exact key **already present in `approved`**. Never write code that falls back to extracting an embedded `KeyValue` and treating it as trusted if the alias is missing; that is a **fail-open fallback**.

### 6.3. Exceptions to Handle

`KeySelectorException` can occur when the selector fails to find a valid key. In DOM XMLDSig validation, it may be wrapped in an `XMLSignatureException`. `MarshalException` occurs when XMLDSig is invalid or cannot be unmarshalled.

Production applications should:
- Reject failed validations.
- Log safe error categories without logging private keys or full XML containing confidential data.
- Never retry by **disabling `secureValidation`** or accepting a random `KeyValue`.
- Never expose details of the trusted-key registry in public responses.

## 7. `secureValidation`, Algorithms, and Policy Limits

Current JDKs support:

```java
context.setProperty(
        "org.jcp.xml.dsig.secureValidation",
        Boolean.TRUE);
```

Per Oracle Java SE 26 documentation, **secure validation mode is enabled by default** in the JDK provider. It enforces constraints in `jdk.xml.dsig.secureValidationPolicy`, such as limiting transforms/references, forbidding many weak algorithms, and restricting external URI schemes, duplicate IDs, and dangerous reference/transform types. Policy details may change across JDK updates.

**Never disable secure validation to resolve a failed signature.** If a legacy system uses MD5, SHA-1, or outdated transforms, the right direction is to update the sender's format/protocol, not lower protections for untrusted XML.

**Important regarding overrides:** System property `org.jcp.xml.dsig.secureValidation` can **override** the value set in `DOMValidateContext`, per the JDK. Audit startup/runtime configuration; do not claim `setProperty(..., TRUE)` alone guarantees an invariant if the app lets system properties disable the mode.

### 7.1. Algorithms in the Example

The example uses:
- `SignatureMethod.RSA_SHA256`.
- `DigestMethod.SHA256`.
- `CanonicalizationMethod.EXCLUSIVE`.
- One `Reference URI="#payload"`.
- One exclusive canonicalization transform for the reference.
- A **2048-bit** RSA key pair solely for in-memory testing.

These choices remain valid in Java 17+. In production, algorithms/key sizes must adhere to organizational security policy, retention lifecycles, and partner interop profiles; do not assume the minimum permitted by JDK `secureValidation` represents your company's security recommendation.

Never pick `SignatureMethod.RSA_SHA1` or `DigestMethod.SHA1` for new work when SHA-256 is available. Never treat an algorithm URI pulled from XML as "permitted" without checking an allowlist.

### 7.2. Canonicalization Does Not Mean All Data Is Signed

Canonicalization normalizes how a signed node is converted to bytes. It does not turn **every sibling XML element** into signed data. If `Reference` only targets `#payload`, siblings outside `Payload` are not protected merely by sharing an `Envelope`.

## 8. XML Signature Wrapping and Reference Binding

XML wrapping is a class of vulnerabilities where an application **verifies one node yet consumes another**.

Dangerous scenario:
- The signature validly references `#payload`.
- An attacker injects a second `Payload` with fraudulent values.
- Business code reads "the first/convenient Payload" without confirming it was the verified node.
- The system accepts data **outside the signed set**.

Required checks before/after validation:
1. Expected `Signature` count per protocol.
2. `Signature` located at the expected structural position.
3. Exact allowed `Payload` with the right parent node.
4. Target element ID is unique within the controlled scope.
5. `SignedInfo` has the exact permitted `Reference` count and URI.
6. No dereferencing of `http:`, `https:`, `file:`, or unexpected URIs.
7. Digest/signature/transform algorithms are on the allowlist.
8. Pass **the exact referenced and verified element** to business logic.
9. If the XML schema permits extra nodes, trust only the signed nodes per contract.
10. Do not rely on document-wide `getElementsByTagName("Amount").item(0)` without verifying structure.

### 8.1. ID Attribute Must Be Properly Registered

DOM typically does not treat an attribute named `Id` as an XML ID automatically. Use:

```java
validateContext.setIdAttributeNS(
        payloadElement, null, "Id");
```

This registers the application-verified ID for resolving `URI="#payload"`. It **does not** replace checking duplicate IDs and proper placement. Never let untrusted XML pick a duplicate ID and assume lookup always resolves the right node.

### 8.2. Custom URIDereferencer

You can restrict the exact permitted URI:

```java
URIDereferencer base = signatureFactory.getURIDereferencer();
validateContext.setURIDereferencer(
        (reference, cryptoContext) -> {
            if (!"#payload".equals(reference.getURI())) {
                throw new URIReferenceException(
                        "Only the expected local reference is allowed");
            }
            return base.dereference(reference, cryptoContext);
        });
```

This snippet requires `signatureFactory` and `validateContext`. This technique does not guarantee the entire policy if the application dereferences elsewhere in another layer, but it blocks unwanted references at the validation point.

## 9. Common Trust Models

### 9.1. A — Single Partner, Known Public Key

```text
Trusted deploy configuration:
  partner A -> PublicKey A
               |
               v
DOMValidateContext(PublicKey A, Signature)
               |
               v
XMLSignature.validate()
               |
               v
Business signature profile + payload binding
```

No `KeyInfo` needed. If the sender includes `KeyInfo`, the validator does not need to use it.

### 9.2. B — Multiple Partners, KeyName as Hint Only

```text
<ds:KeyName>partner-prod</ds:KeyName>  [UNTRUSTED]
               |
               v
Map from approved config
               |
               v
PublicKey of approved "partner-prod"
               |
               v
Crypto + authorization validation
```

Merely mapping a key from the registry is insufficient if partner B's XML claims partner A's privileges. Bind the registry against the **expected sender identity** supplied by transport/tenant/business context.

### 9.3. C — Certificate Chain with X509Data

```text
<X509Data>certificate(s)</X509Data> [UNTRUSTED CANDIDATES]
                  |
                  v
Certificate path verification (PKIX)
             trusted anchor(s)
                  |
                  v
Validity/revocation/keyUsage/identity policy
                  |
                  v
Leaf public key -> XMLSignature.validate()
                  |
                  v
Signed payload + business authorization
```

Never trust a root CA sitting inside the XML as your own root CA. `TrustAnchor` must come from a **source outside XML**. `X509IssuerSerial` or subject name references only assist *lookup*, never proving identity.

## 10. `X509Data` and PKIX: Distinguishing Certificate Authentication from XMLDSig

A short sketch of Java certificate validation:

```java
CertificateFactory cf = CertificateFactory.getInstance("X.509");
CertPath path = cf.generateCertPath(
        List.of(leafCertificate, intermediateCertificate));

PKIXParameters params = new PKIXParameters(trustedTrustAnchors);
params.setRevocationEnabled(true);

CertPathValidator validator =
        CertPathValidator.getInstance("PKIX");
validator.validate(path, params);

PublicKey verifiedKey = leafCertificate.getPublicKey();
```

This is an **illustrative, non-standalone snippet**: `leafCertificate`, `intermediateCertificate`, and `trustedTrustAnchors` must be supplied from verified PKI/configuration; the chain in `generateCertPath` is ordered from leaf to intermediates and normally omits the trust anchor from the path. `setRevocationEnabled(true)` also requires CRL/OCSP/cert stores/network policies suitable for deployment. Do not assume enabling the flag guarantees revocation checks are properly queried.

Production must add:
- `leafCertificate.checkValidity(...)` per validation-time policy.
- `KeyUsage` verification for digital signatures if required by profile.
- `ExtendedKeyUsage` verification when specifically required.
- Subject/SAN or certificate policy verification matching expected partner identity.
- Revocation and rotation checks per trust policy.
- Rejecting unknown CAs or self-signed certificates from XML as trust anchors.
- Never falling back to "any `KeyValue` in `KeyInfo`" if PKIX fails.

For long-lived signed data, trusted timestamps and historical revocation evidence are separate topics. Never infer that an unprotected XML `SigningTime` constitutes valid time evidence.

### 10.1. Keystore Provisioned Outside XML

An approved public key can live in a keystore:

```java
KeyStore store = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(keystorePath)) {
    store.load(in, keystorePassword);
}

Certificate cert = store.getCertificate("partner-prod");
if (cert == null) {
    throw new GeneralSecurityException("Unknown trusted partner");
}
PublicKey approvedKey = cert.getPublicKey();
```

This is an **integration snippet**: requiring `keystorePath` and `keystorePassword` managed by a secrets/config system, plus imports for `java.security.*`, `java.security.cert.Certificate`, `java.io.InputStream`, and `java.nio.file.Files`. If the keystore holds **pinned trusted leaf certificates**, that public key can serve as a trust source under a pinning contract. If the keystore only holds **CA roots**, you still need PKIX path + signer identity validation; never treat every leaf signed by the CA as an authorized partner.

## 11. Test Suite Design: Real Signing, Real Verification, and Separating Trust

The Java 17+ example below does not mock XMLDSig. It uses the JDK DOM XML Digital Signature implementation to:
1. Generate two independent RSA-2048 pairs: **partner** and **attacker**.
2. Sign `Payload Id="payload"` using RSA-SHA256 and SHA-256.
3. Write `KeyInfo` as `KeyValue` or `KeyName`.
4. Verify using a **pinned public key**, a **trusted alias registry**, or directly with a known public key.
5. Demonstrate that an **unsafe selector** taking any `KeyValue` will accept the attacker's signature cryptographically.
6. Demonstrate that a pinned selector/direct trusted key **rejects** the exact same attacker signature.
7. Prove that spoofing `KeyName` does not produce the partner's private key.
8. Detect tampered payload.
9. Verify XML can be signed **without KeyInfo** when the key is known externally.
10. Reject duplicate IDs, an extra second Payload, external Reference URIs, and multiple `Signature` nodes.
11. Enable `secureValidation` and dereference only `#payload`.
12. Restrict signature/digest/canonicalization/transform algorithms.

**Protection design:** The code accepts only **one `Envelope` with one `Payload` and one `Signature`**. This is a hypothetical XML profile for the lesson, not a universal profile for all XMLDSig implementations. In production, enforce schemas and rules per the exact message format; never hardcode `Envelope/Payload` names across other formats.

The test suite ran on `javac --release 17` and OpenJDK 24: **23/23 PASS**.

## 12. Complete Java 17+ Program — `XmlSignatureTrustDemo.java`

Save the **exact file** below. No Maven, Gradle, or external XMLDSig libraries required.

```java
import java.security.Key;
import java.security.KeyException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.util.List;
import java.util.Map;
import javax.xml.XMLConstants;
import javax.xml.crypto.AlgorithmMethod;
import javax.xml.crypto.KeySelector;
import javax.xml.crypto.KeySelectorException;
import javax.xml.crypto.KeySelectorResult;
import javax.xml.crypto.URIReferenceException;
import javax.xml.crypto.XMLCryptoContext;
import javax.xml.crypto.XMLStructure;
import javax.xml.crypto.dsig.CanonicalizationMethod;
import javax.xml.crypto.dsig.DigestMethod;
import javax.xml.crypto.dsig.Reference;
import javax.xml.crypto.dsig.SignatureMethod;
import javax.xml.crypto.dsig.SignedInfo;
import javax.xml.crypto.dsig.Transform;
import javax.xml.crypto.dsig.XMLSignature;
import javax.xml.crypto.dsig.XMLSignatureException;
import javax.xml.crypto.dsig.XMLSignatureFactory;
import javax.xml.crypto.dsig.dom.DOMSignContext;
import javax.xml.crypto.dsig.dom.DOMValidateContext;
import javax.xml.crypto.dsig.keyinfo.KeyInfo;
import javax.xml.crypto.dsig.keyinfo.KeyInfoFactory;
import javax.xml.crypto.dsig.keyinfo.KeyName;
import javax.xml.crypto.dsig.keyinfo.KeyValue;
import javax.xml.crypto.dsig.spec.C14NMethodParameterSpec;
import javax.xml.crypto.dsig.spec.TransformParameterSpec;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;

public final class XmlSignatureTrustDemo {
    private static int passed;

    static void check(String label, boolean success) {
        if (!success) throw new AssertionError("FAIL " + label);
        System.out.println("PASS " + label);
        passed++;
    }

    static KeyPair keyPair() throws Exception {
        KeyPairGenerator g = KeyPairGenerator.getInstance("RSA");
        g.initialize(2048);
        return g.generateKeyPair();
    }

    static Document newDocument(String text) throws Exception {
        DocumentBuilderFactory b = DocumentBuilderFactory.newInstance();
        b.setNamespaceAware(true);
        b.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        b.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl", true);
        b.setFeature(
                "http://xml.org/sax/features/external-general-entities",
                false);
        b.setFeature(
                "http://xml.org/sax/features/external-parameter-entities",
                false);
        b.setFeature(
                "http://apache.org/xml/features/nonvalidating/load-external-dtd",
                false);
        b.setXIncludeAware(false);
        b.setExpandEntityReferences(false);
        b.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        b.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        Document doc = b.newDocumentBuilder().newDocument();
        Element envelope = doc.createElement("Envelope");
        doc.appendChild(envelope);

        Element payload = doc.createElement("Payload");
        payload.setAttribute("Id", "payload");
        payload.setIdAttribute("Id", true);
        payload.setTextContent(text);
        envelope.appendChild(payload);
        return doc;
    }

    static Document sign(String text, KeyPair pair, String keyName,
                         boolean includeKeyInfo) throws Exception {
        Document doc = newDocument(text);
        Element root = doc.getDocumentElement();
        Element payload = (Element)
                root.getElementsByTagName("Payload").item(0);

        XMLSignatureFactory factory =
                XMLSignatureFactory.getInstance("DOM");

        Reference ref = factory.newReference(
                "#payload",
                factory.newDigestMethod(DigestMethod.SHA256, null),
                List.of(factory.newTransform(
                        CanonicalizationMethod.EXCLUSIVE,
                        (TransformParameterSpec) null)),
                null, null);

        SignedInfo signedInfo = factory.newSignedInfo(
                factory.newCanonicalizationMethod(
                        CanonicalizationMethod.EXCLUSIVE,
                        (C14NMethodParameterSpec) null),
                factory.newSignatureMethod(
                        SignatureMethod.RSA_SHA256, null),
                List.of(ref));

        KeyInfo info = null;
        if (includeKeyInfo) {
            KeyInfoFactory kif = factory.getKeyInfoFactory();
            XMLStructure entry = keyName == null
                    ? kif.newKeyValue(pair.getPublic())
                    : kif.newKeyName(keyName);
            info = kif.newKeyInfo(List.of(entry));
        }

        DOMSignContext context =
                new DOMSignContext(pair.getPrivate(), root);
        context.setIdAttributeNS(payload, null, "Id");

        XMLSignature signature =
                factory.newXMLSignature(signedInfo, info);
        signature.sign(context);
        return doc;
    }

    static final class PinnedKeyValue extends KeySelector {
        final PublicKey trusted;

        PinnedKeyValue(PublicKey trusted) {
            this.trusted = trusted;
        }

        @Override
        public KeySelectorResult select(
                KeyInfo info,
                Purpose purpose,
                AlgorithmMethod method,
                XMLCryptoContext context)
                throws KeySelectorException {

            if (!SignatureMethod.RSA_SHA256.equals(
                    method.getAlgorithm())) {
                throw new KeySelectorException(
                        "Signature algorithm not allowed");
            }
            if (info == null) {
                throw new KeySelectorException("KeyInfo missing");
            }

            for (XMLStructure structure : info.getContent()) {
                if (structure instanceof KeyValue kv) {
                    try {
                        PublicKey offered = kv.getPublicKey();
                        if (MessageDigest.isEqual(
                                trusted.getEncoded(),
                                offered.getEncoded())) {
                            return () -> trusted;
                        }
                    } catch (KeyException e) {
                        throw new KeySelectorException(e);
                    }
                }
            }
            throw new KeySelectorException(
                    "KeyValue not pinned");
        }
    }

    static final class AliasFromTrustedConfig
            extends KeySelector {
        final Map<String, PublicKey> trustedAliases;

        AliasFromTrustedConfig(
                Map<String, PublicKey> aliases) {
            trustedAliases = Map.copyOf(aliases);
        }

        @Override
        public KeySelectorResult select(
                KeyInfo info,
                Purpose purpose,
                AlgorithmMethod method,
                XMLCryptoContext context)
                throws KeySelectorException {

            if (!SignatureMethod.RSA_SHA256.equals(
                    method.getAlgorithm())) {
                throw new KeySelectorException(
                        "Signature algorithm not allowed");
            }
            if (info == null) {
                throw new KeySelectorException("KeyInfo missing");
            }

            for (XMLStructure item : info.getContent()) {
                if (item instanceof KeyName name) {
                    PublicKey trusted =
                            trustedAliases.get(name.getName());
                    if (trusted != null) return () -> trusted;
                }
            }
            throw new KeySelectorException(
                    "Unknown key alias");
        }
    }

    // ONLY for a security-negative demonstration, never for trust.
    static final class UnsafeKeyValue extends KeySelector {
        @Override
        public KeySelectorResult select(
                KeyInfo info,
                Purpose purpose,
                AlgorithmMethod method,
                XMLCryptoContext context)
                throws KeySelectorException {

            if (info == null) {
                throw new KeySelectorException("Missing KeyInfo");
            }

            for (XMLStructure item : info.getContent()) {
                if (item instanceof KeyValue kv) {
                    try {
                        Key key = kv.getPublicKey();
                        return () -> key;
                    } catch (KeyException ex) {
                        throw new KeySelectorException(ex);
                    }
                }
            }
            throw new KeySelectorException("No KeyValue");
        }
    }

    static boolean validate(Document doc, KeySelector selector)
            throws Exception {
        return validate(doc, selector, null);
    }

    static boolean validate(
            Document doc, KeySelector selector,
            PublicKey directKey) throws Exception {

        XMLSignatureFactory factory =
                XMLSignatureFactory.getInstance("DOM");

        Element root = doc.getDocumentElement();
        if (!"Envelope".equals(root.getTagName())) return false;

        NodeList payloads = root.getElementsByTagName("Payload");
        if (payloads.getLength() != 1) return false;

        Element payload = (Element) payloads.item(0);
        if (payload.getParentNode() != root) return false;
        if (!"payload".equals(payload.getAttribute("Id"))) {
            return false;
        }

        // Duplicate ID values are never permitted by this profile.
        NodeList all = doc.getElementsByTagName("*");
        int idCount = 0;
        for (int i = 0; i < all.getLength(); i++) {
            Element e = (Element) all.item(i);
            if (e.hasAttribute("Id")
                    && "payload".equals(e.getAttribute("Id"))) {
                idCount++;
            }
        }
        if (idCount != 1) return false;

        NodeList signatures = doc.getElementsByTagNameNS(
                XMLSignature.XMLNS, "Signature");
        if (signatures.getLength() != 1) return false;
        if (signatures.item(0).getParentNode() != root) {
            return false;
        }

        DOMValidateContext context = directKey != null
                ? new DOMValidateContext(
                        directKey, signatures.item(0))
                : new DOMValidateContext(
                        selector, signatures.item(0));

        context.setProperty(
                "org.jcp.xml.dsig.secureValidation",
                Boolean.TRUE);
        context.setIdAttributeNS(payload, null, "Id");

        var safeDereferencer =
                factory.getURIDereferencer();
        context.setURIDereferencer(
                (reference, cryptoContext) -> {
                    if (!"#payload".equals(reference.getURI())) {
                        throw new URIReferenceException(
                                "Only #payload is permitted");
                    }
                    return safeDereferencer.dereference(
                            reference, cryptoContext);
                });

        try {
            XMLSignature sig =
                    factory.unmarshalXMLSignature(context);
            SignedInfo signedInfo = sig.getSignedInfo();

            if (!SignatureMethod.RSA_SHA256.equals(
                    signedInfo.getSignatureMethod()
                            .getAlgorithm())) {
                return false;
            }
            if (!CanonicalizationMethod.EXCLUSIVE.equals(
                    signedInfo.getCanonicalizationMethod()
                            .getAlgorithm())) {
                return false;
            }
            if (signedInfo.getReferences().size() != 1) {
                return false;
            }

            Reference ref = (Reference)
                    signedInfo.getReferences().get(0);
            if (!"#payload".equals(ref.getURI())) return false;
            if (!DigestMethod.SHA256.equals(
                    ref.getDigestMethod().getAlgorithm())) {
                return false;
            }
            if (ref.getTransforms().size() != 1) {
                return false;
            }

            Transform transform = (Transform)
                    ref.getTransforms().get(0);
            if (!CanonicalizationMethod.EXCLUSIVE.equals(
                    transform.getAlgorithm())) {
                return false;
            }

            return sig.validate(context);

        } catch (XMLSignatureException
                 | javax.xml.crypto.MarshalException ex) {
            // Demo only. Production should record safe diagnostics.
            return false;
        }
    }

    static boolean verifyDirect(
            Document doc, PublicKey trusted)
            throws Exception {
        return validate(doc, null, trusted);
    }

    static void mutatePayload(Document doc, String text) {
        ((Element) doc.getElementsByTagName("Payload").item(0))
                .setTextContent(text);
    }

    static void addDuplicateId(Document doc) {
        Element extra = doc.createElement("AnotherNode");
        extra.setAttribute("Id", "payload");
        extra.setTextContent("Forged claim");
        doc.getDocumentElement().appendChild(extra);
    }

    static void replaceReferenceWithExternal(Document doc) {
        NodeList refs = doc.getElementsByTagNameNS(
                XMLSignature.XMLNS, "Reference");
        ((Element) refs.item(0)).setAttribute(
                "URI", "https://example.invalid/never-fetch");
    }

    public static void main(String[] args) throws Exception {
        KeyPair partner = keyPair();
        KeyPair attacker = keyPair();

        check("independent-rsa-keys",
                !MessageDigest.isEqual(
                        partner.getPublic().getEncoded(),
                        attacker.getPublic().getEncoded()));
        check("rsa-2048-demo-key",
                ((java.security.interfaces.RSAPublicKey)
                        partner.getPublic()).getModulus()
                        .bitLength() == 2048);

        Document good =
                sign("amount=100;to=partner", partner, null, true);

        check("keyvalue-present",
                good.getElementsByTagNameNS(
                        XMLSignature.XMLNS, "KeyValue")
                        .getLength() == 1);
        check("trusted-keyvalue-validated",
                validate(good,
                        new PinnedKeyValue(partner.getPublic())));
        check("trusted-direct-key-validated",
                verifyDirect(good, partner.getPublic()));
        check("wrong-pinned-key-rejected",
                !validate(good,
                        new PinnedKeyValue(attacker.getPublic())));

        Document selfSignedByAttacker =
                sign("amount=999999;to=attacker",
                        attacker, null, true);

        check("attacker-signature-cryptographically-valid",
                validate(selfSignedByAttacker,
                        new UnsafeKeyValue()));
        check("attacker-not-trusted-by-pinning",
                !validate(selfSignedByAttacker,
                        new PinnedKeyValue(partner.getPublic())));
        check("attacker-not-trusted-by-direct-key",
                !verifyDirect(selfSignedByAttacker,
                        partner.getPublic()));

        Document edited =
                sign("amount=100", partner, null, true);
        mutatePayload(edited, "amount=1000000");

        check("payload-tampering-detected",
                !validate(edited,
                        new PinnedKeyValue(partner.getPublic())));

        Document aliasDoc =
                sign("id=7;status=OK", partner,
                        "partner-prod", true);

        check("keyname-present",
                aliasDoc.getElementsByTagNameNS(
                        XMLSignature.XMLNS, "KeyName")
                        .getLength() == 1);

        KeySelector aliases = new AliasFromTrustedConfig(
                Map.of("partner-prod", partner.getPublic()));

        check("trusted-keyname-alias-resolves",
                validate(aliasDoc, aliases));
        check("trusted-keyname-validates-with-direct-key",
                verifyDirect(aliasDoc, partner.getPublic()));
        check("unknown-alias-rejected",
                !validate(aliasDoc,
                        new AliasFromTrustedConfig(
                                Map.of("other-partner",
                                        partner.getPublic()))));

        Document aliasImpersonation =
                sign("id=8;status=FORGED",
                        attacker, "partner-prod", true);
        check("spoofed-alias-cannot-forge-signature",
                !validate(aliasImpersonation, aliases));

        Document noKeyInfo =
                sign("id=9", partner, null, false);

        check("no-keyinfo-allowed-with-external-key",
                verifyDirect(noKeyInfo, partner.getPublic()));
        check("no-keyinfo-rejected-by-pinned-hint-selector",
                !validate(noKeyInfo,
                        new PinnedKeyValue(partner.getPublic())));

        Document duplicate =
                sign("id=10", partner, null, true);
        addDuplicateId(duplicate);
        check("duplicate-id-rejected",
                !validate(duplicate,
                        new PinnedKeyValue(partner.getPublic())));

        Document duplicatedPayload =
                sign("id=11", partner, null, true);
        Element second =
                duplicatedPayload.createElement("Payload");
        second.setAttribute("Id", "other");
        second.setTextContent("Untrusted copy");
        duplicatedPayload.getDocumentElement().appendChild(second);

        check("unexpected-payload-rejected",
                !validate(duplicatedPayload,
                        new PinnedKeyValue(partner.getPublic())));

        Document externalRef =
                sign("id=12", partner, null, true);
        replaceReferenceWithExternal(externalRef);

        check("external-reference-rejected-before-dereference",
                !validate(externalRef,
                        new PinnedKeyValue(partner.getPublic())));

        Document secondSignature =
                sign("id=13", partner, null, true);

        Element originalSig = (Element)
                secondSignature.getElementsByTagNameNS(
                        XMLSignature.XMLNS, "Signature").item(0);
        secondSignature.getDocumentElement().appendChild(
                originalSig.cloneNode(true));

        check("multiple-signatures-rejected",
                !validate(secondSignature,
                        new PinnedKeyValue(partner.getPublic())));

        Document goodAgain =
                sign("hello=world", partner,
                        "partner-prod", true);
        check("separate-validate-context-reusable-policy",
                validate(goodAgain, aliases));

        check("java-xml-crypto-factory-dom",
                XMLSignatureFactory.getInstance("DOM") != null);

        System.out.println("passed=" + passed);
    }
}
```

### 12.1. Compile and Run

In the directory containing the file:

```bash
javac --release 17 -encoding UTF-8 XmlSignatureTrustDemo.java
java XmlSignatureTrustDemo
```

Runs with JDK 17+ on Linux/macOS or Windows PowerShell if `java`/`javac` are on PATH. No database, external Apache Santuario libraries outside the JDK, production private keys, or real certificates are required. The program generates two key pairs **in RAM**, and each run produces different signature bytes, while assertion names/output remain constant on success.

**Never place real private keys in source code/test fixtures.** Production should use a keystore/KMS/HSM or proper secret management; cryptographic parameters must comply with current policy.

### 12.2. Stdout Verified on OpenJDK 24

```text
PASS independent-rsa-keys
PASS rsa-2048-demo-key
PASS keyvalue-present
PASS trusted-keyvalue-validated
PASS trusted-direct-key-validated
PASS wrong-pinned-key-rejected
PASS attacker-signature-cryptographically-valid
PASS attacker-not-trusted-by-pinning
PASS attacker-not-trusted-by-direct-key
PASS payload-tampering-detected
PASS keyname-present
PASS trusted-keyname-alias-resolves
PASS trusted-keyname-validates-with-direct-key
PASS unknown-alias-rejected
PASS spoofed-alias-cannot-forge-signature
PASS no-keyinfo-allowed-with-external-key
PASS no-keyinfo-rejected-by-pinned-hint-selector
PASS duplicate-id-rejected
PASS unexpected-payload-rejected
PASS external-reference-rejected-before-dereference
PASS multiple-signatures-rejected
PASS separate-validate-context-reusable-policy
PASS java-xml-crypto-factory-dom
passed=23
```

**Result:** `javac --release 17` PASS, executed on OpenJDK 24 with **23/23 assertions PASS**.

### 12.3. Why Is This a Memorable Security Example?

Look at these two lines:

```text
PASS attacker-signature-cryptographically-valid
PASS attacker-not-trusted-by-pinning
```

They **do not contradict each other**. The attacker's signature is cryptographically valid when verified with the public key embedded by the attacker; however, that public key does not belong to the partner's trusted key set, so the system rightly **rejects** it.

`UnsafeKeyValue` in the code is **an intentional anti-pattern for negative demonstration**. **Never use this class in production to authenticate identity or authorize actions**. The Oracle tutorial likewise describes a simple `KeyValueKeySelector` as an example of finding a key, not verifying trust.

## 13. Analysis of Test Groups

| Test group | Result | Meaning |
| --- | --- | --- |
| Two independent RSA pairs | `independent-rsa-keys` | Attacker lacks partner's private key |
| KeyValue | `keyvalue-present` | XML can carry a public key |
| PinnedKeyValue | `trusted-keyvalue-validated` | Embedded key must match trusted key |
| Direct key | `trusted-direct-key-validated` | KeyInfo can be omitted when trusted key is known |
| Wrong trust | `wrong-pinned-key-rejected` | Valid partner signature fails against wrong pin |
| Unsafe KeyValue | `attacker-signature-cryptographically-valid` | Verifying with self-asserted key alone does not verify identity |
| Safe trust | `attacker-not-trusted-by-pinning` | Pinning blocks unknown keys |
| Payload integrity | `payload-tampering-detected` | Modifying signed data causes digest/signature failure |
| KeyName alias | `trusted-keyname-alias-resolves` | Name only selects a key from the registry |
| Spoofing | `spoofed-alias-cannot-forge-signature` | Merely supplying the right name cannot forge a trusted signature |
| No KeyInfo | `no-keyinfo-allowed-with-external-key` | KeyInfo is optional when trusted key is supplied separately |
| Duplicate ID | `duplicate-id-rejected` | Reduces ID reference confusion risk |
| Duplicate Payload | `unexpected-payload-rejected` | Prevents app from reading a decoy payload |
| External URI | `external-reference-rejected-before-dereference` | Never fetches unwanted URIs |
| Multiple Signatures | `multiple-signatures-rejected` | Profile requires exactly one signature |
| Separate Context | `separate-validate-context-reusable-policy` | Each validation uses a fresh context |

**Fixture limitation:** It builds DOM XML from scratch via `DocumentBuilder.newDocument()` rather than **parsing raw XML from an attacker**. When receiving XML from network/files, the application also needs an **XXE-hardened DOM parser**, byte/depth limits, and full structural validation. It demonstrates the tested key and Reference policies; it does not replace a security audit or integration testing for a specific XML signing protocol.

## 14. Building a Production Verifier Under Fail-Closed Principles

### 14.1. Securely Parse XML Before Verification

For untrusted XML, configure the DOM parser:
- `DocumentBuilderFactory.setNamespaceAware(true)`.
- Disable DOCTYPE and external entities.
- `ACCESS_EXTERNAL_DTD=""`, `ACCESS_EXTERNAL_SCHEMA=""`.
- Disable XInclude when unused.
- Enforce input bytes, depth, and timeout limits.
- Reject the provider if it cannot enforce security settings.
- Never reparse XML with a weaker parser after verification.

**Note:** The XMLDSig DOM API and StAX are two separate topics. Do not assume that because a pipeline uses a secure StAX parser upfront, an internal DOM parse step later is automatically protected.

### 14.2. Catching the Right Exceptions During Validation

```java
try {
    XMLSignature signature =
            xmlSignatureFactory.unmarshalXMLSignature(validateContext);
    boolean cryptographicallyValid =
            signature.validate(validateContext);
    if (!cryptographicallyValid) {
        throw new SecurityException("Signature invalid");
    }
} catch (javax.xml.crypto.MarshalException
         | javax.xml.crypto.dsig.XMLSignatureException ex) {
    throw new SecurityException(
            "XML signature rejected", ex);
}
```

This is an **in-method snippet** requiring valid `xmlSignatureFactory` and `validateContext`. Production may also encounter configuration/algorithm/`KeySelector` errors requiring safe category logging. Never return raw private keys, full XML, or secret values.

### 14.3. Trust Verification and Signature Verification Should Have Separate Outcomes

Instead of a single "valid" boolean, classify failures:
- `UNTRUSTED_KEY`: no approved key found.
- `BAD_SIGNATURE`: cryptographic signature verification failed.
- `BAD_REFERENCE`: Reference does not match expected signed object.
- `BAD_ALGORITHM`: disallowed algorithm/transform.
- `BAD_CERT_PATH`: X.509 certificate path failed policy.
- `UNAUTHORIZED_SIGNER`: key trusted at PKI level yet unauthorized to sign this document.
- `MALFORMED_XML`: invalid XML parse/schema/structure.
- `EXPIRED_OR_REVOKED`: signed using a cert no longer valid per policy.
- `POLICY_MISMATCH`: wrong tenant/partner/document type.

This is a **suggested application error taxonomy**, not built-in JDK constants. Do not expose excessive details about the trusted-key database to unauthenticated senders.

### 14.4. Avoiding TOCTOU on DOM

The `DOMValidateContext` Javadoc explicitly warns that the behavior of an unmarshalled `XMLSignature` is **undefined if the caller subsequently mutates the underlying DOM tree**. Therefore:
- Never share a mutable DOM across threads where another thread could modify it during verification.
- Never alter payload between verification and business consumption.
- Never reuse the same `DOMValidateContext` across different `XMLSignature` instances.
- Create a fresh validation context for each document/signature.
- After verifying, pass an immutable/trusted representation of the **exact signed node** directly to the business layer.

## 15. Key Rotation, Partner Identity, and Environments

A real application should store trust policies as versioned configuration:

| Field | Example | Meaning |
| --- | --- | --- |
| `partnerId` | `partner-A` | Identity from trusted partner registry |
| `environment` | `production` | Prevent staging keys from mixing with production |
| `keyId` | `partner-A-2026` | Versioned label, not an authority by itself |
| `algorithm` | `RSA-SHA256` | Allowed signature algorithm |
| `publicKeyFingerprint` | SHA-256 of SPKI bytes | Key pin matching; fingerprint sourced from trusted config |
| `notBefore/notAfter` | Policy dates | Acceptance window for the key |
| `documentTypes` | invoice/payment | Signing permissions by document type |
| `status` | approved/retired/revoked | Lifecycle |
| `source` | PKCS12/KMS/config | Trusted provisioning source |

During key rotation:
1. Create/receive the new public key via an authenticated out-of-band process.
2. Review and approve the new key prior to use.
3. Permit bounded overlap if required by the protocol.
4. Bind `keyID` and expected partner identity.
5. Retire old keys on schedule, with emergency revocation support.
6. Log the matched `keyID`, never logging private keys or full certificate chains unnecessarily.
7. Never let XML self-extend trust when `KeyInfo` presents an unknown key.

**Do not assume XML stating `KeyName="partner-A"` proves it belongs to partner A**. The alias is just a lookup hint; the signature must verify against the approved key and business context must permit that partner.

## 16. KeyInfo Can Carry Multiple Hints: What Should You Do?

`KeyInfo.getContent()` may contain `KeyName`, `KeyValue`, and `X509Data` simultaneously.

A policy can:
- **Prefer the trusted external key**, ignoring `KeyInfo` if unnecessary.
- Allow only `KeyName` and map it against an allowlisted registry.
- Allow `KeyValue` if it matches an approved pinned key.
- Allow `X509Data` if the certificate path + signer identity policy passes.
- **Reject ambiguity** if multiple `KeyInfo` entries conflict, avoiding fallbacks that pick "the first key that validates" and treat it as trusted.
- Never dereference `RetrievalMethod` outside a whitelist.

If multiple trusted candidates exist due to rotation, the verifier may try a **small set of approved keys**, strictly scoped by partner/tenant/document type and bounded in retry count to prevent DoS. Never "brute force" every public key in the entire system.

## 17. Integration Testing and Threat Modeling

The 23 checks only verify the designed contract on the JDK implementation. In real integration, also test:

| Scenario | Expected Outcome |
| --- | --- |
| Valid signature, right trusted key | Accept if policy/structure pass |
| Valid signature, attacker-generated new KeyValue | Reject due to untrusted key |
| Valid signature, self-signed X509 embedded in XML | Do not automatically treat as trusted |
| Spoofed KeyName matching trusted alias | Crypto verify fails if private key mismatches |
| Unknown KeyName | Reject; do not fall back to arbitrary KeyValue |
| Certificate chain to unknown root | Reject at PKIX |
| Trusted CA certificate with wrong partner role | Reject at authorization |
| Expired/revoked certificate | Follow validation time/revocation policy |
| SignedInfo using disallowed algorithm | Reject |
| Reference external URL/file | Reject before dereferencing |
| Reference pointing to a node other than expected payload | Reject |
| Duplicate ID, extra Payload | Reject or enforce strict schema profile |
| Multiple signatures | Handle per protocol; do not default to taking the first |
| Payload modified after signing | Digest/signature fails |
| XML wrapping | Reject or refuse to consume unsigned replacement |
| DOCTYPE, external entity | Parser rejects prior to XMLDSig |
| Reader input too large | Abort per request resource budgets |
| Unsupported transform/provider | Fail closed |
| Key rotation overlap | Only approved keys within allowed period |
| System property disables secureValidation | Block via deployment policy/health check |
| KeyInfo absent yet trusted key known | Can validate per protocol |
| KeyInfo contains unknown RetrievalMethod | Do not fetch automatically |
| Retry/partial failure | Never fall back to an insecure selector |

**Real-world XMLDSig documents** may use detached signatures, enveloped signatures, or multiple References. This lesson uses a single-`#payload` profile to teach trust boundaries. Do not copy this exact profile verbatim to SAML, WS-Security, e-invoices, or official signing standards if their protocols define different rules. For complex protocols, prefer maintained libraries/validators hardened for the profile rather than ad-hoc generic XMLDSig DOM logic.

## 18. Common Mistakes to Avoid

**1. Using `KeyValue` from XML as a trust anchor.**  
It is only a self-asserted public key; an attacker can sign with their own key.

**2. Treating `XMLSignature.validate()==true` as identity authentication.**  
It only concludes the signature/digest matches the chosen key, without establishing identity/authorization.

**3. Using `KeyName` as proof of the signer.**  
KeyName can be forged; you must look it up in a trusted registry and then verify.

**4. Immediately trusting an X509Certificate attached in X509Data.**  
A certificate not verified by PKIX/identity policy is untrusted.

**5. Treating a certificate chain valid to a CA as sufficient to sign any document.**  
You still need the right partner, key usage, document type, and role.

**6. Letting `RetrievalMethod` automatically fetch arbitrary URLs.**  
Introduces SSRF, remote key substitution, and resource exhaustion risks.

**7. Failing to handle `KeyInfo==null`.**  
KeyInfo is optional. Use an external trusted key if the protocol permits.

**8. Falling back to KeyValue when no trusted key is found.**  
That is fail-open; you must reject.

**9. Failing to restrict algorithms.**  
Never accept weak algorithms or unnecessary transforms.

**10. Disabling secureValidation to "make a signature work."**  
This lowers defenses, especially against untrusted XML.

**11. Thinking `ctx.setProperty(..., TRUE)` always overrides system properties.**  
The JDK system property can override it; manage startup configuration.

**12. Ignoring external URI references.**  
Signature validation can trigger unwanted resource fetches if the dereferencer allows them.

**13. Trusting every node in the Envelope as signed.**  
Only referenced/transformed data is protected.

**14. Consuming a node different from the verified node.**  
Opens the door to XML Signature Wrapping.

**15. Failing to check for duplicate Id.**  
Causes ambiguous ID resolution and divergence between validator and business code.

**16. Using `getElementsByTagName("Payload").item(0)` without checking structure.**  
Can pick a forged payload.

**17. Having multiple signatures and picking the first one outside protocol rules.**  
Specify which signature certifies which object, with policy for all required signatures.

**18. Reusing mutable `DOMValidateContext` across multiple signatures.**  
Javadoc warns of unpredictable results; create a fresh context.

**19. Mutating the DOM after unmarshalling/verifying and still trusting the result.**  
Unsafe; keep the DOM immutable along the validation/use path.

**20. Automatically trusting a newly seen public key pin.**  
Requires out-of-band onboarding and audited approval.

**21. Lacking a key rotation/revocation policy.**  
Risks accepting revoked keys or being unable to transition keys safely.

**22. Mixing staging and production keys.**  
Makes it easy for test keys to sign production messages.

**23. Ignoring certificate revocation/time policies.**  
PKIX signature verification is distinct from business validity and revocation.

**24. Using `SigningTime` in unsigned XML as a trusted signing timestamp.**  
Self-declared data does not replace a trusted timestamp.

**25. Logging raw private keys, full unsigned XML, or unnecessary certificate details.**  
Causes leaks. Log safe key IDs, categories, and correlation IDs.

**26. Letting URI dereferencers access files/network based on XML-supplied keyinfo/references.**  
Block with allowlists and isolation.

**27. Assuming a JDK-only cryptographic demo suffices for production.**  
You need protocol profiles, trust stores, revocation/identity, key lifecycles, and integration tests.

**28. Using one signer policy across all tenants.**  
Trusted keys must be scoped by partner/tenant/document type to prevent key confusion.

**29. Thinking KeyInfo carrying a public key means the private key is also in XML.**  
No. XMLDSig KeyInfo carries **public keys/certificates/key locators**; it must never contain private keys.

**30. Skipping algorithm/key compatibility checks in KeySelector.**  
The selector should enforce exact permitted algorithms and key types.

## 19. Self-Check Questions

**1. Does `KeyInfo` automatically authenticate the signer?**  
No. It primarily helps **locate** the key to validate the XML Signature.

**2. Why can an attacker's self-signed signature return `validate()==true`?**  
If the application uses the `KeyValue` supplied by the attacker, the signature matches that key, without establishing trust.

**3. What is the difference between `KeyValue` and `KeyName`?**  
`KeyValue` contains public-key material; `KeyName` contains an alias string for lookup.

**4. Is KeyName inherently resistant to spoofing?**  
Not by itself. Only when the registry returns a trusted key and the signature verifies against its private-key counterpart.

**5. What if KeyInfo is absent?**  
Verification still succeeds if the trusted public key is known outside the XML and the protocol allows it.

**6. Is a certificate inside `X509Data` enough to prove trust?**  
No. Independent PKIX/trust anchors, revocation/validity checks, and signer authorization policies are required.

**7. Where should `TrustAnchor` come from?**  
From a managed trust store/configuration **outside untrusted XML**.

**8. Does valid PKIX automatically permit a cert to sign any business action?**  
No. Partner identity/role/document-type authorization is required.

**9. What risks can `RetrievalMethod` introduce?**  
SSRF, fetching data outside trust boundaries, and resource abuse if arbitrary URIs are permitted.

**10. Why not check only `SignatureValue`?**  
You must also verify `Reference` digests, transforms, signer trust, and the exact signed payload.

**11. Can `DOMValidateContext` be created directly with a key?**  
Yes. A constructor takes `Key`/`PublicKey` and the Signature Node.

**12. What does `KeySelector.select` return?**  
A `KeySelectorResult` holding the `Key` selected for verification/signing per purpose.

**13. Why restrict Reference to `#payload` in the example?**  
So the verifier processes only the protocol-expected signed object and does not dereference external URIs.

**14. What harm does a duplicate ID cause?**  
Ambiguous ID selection, easily causing divergence between the verified node and the node used by business logic.

**15. How is secure validation configured by default in current JDKs?**  
Enabled by default per Java SE 26 JDK implementation; still verify system properties and policies.

**16. What does safe key rotation require?**  
Out-of-band approval, versioned trusted keys, bounded overlap, and a revocation policy.

**17. Why should KeyInfo not be assumed always signed?**  
In typical messages it resides outside `SignedInfo`; it is only protected if the format includes a relevant `Reference`. Even if signed, trust must still come from outside.

**18. Why must you consume the exact verified node?**  
To prevent XML Signature Wrapping and accepting unsigned replacement data.

**19. What does 23/23 PASS prove?**  
The demo verified the designed pinning/alias policies, signatures/digests, and crafted dangerous constructs; it does not prove every production XMLDSig protocol is secure.

**20. When KeyInfo contains an unknown key or untrusted cert, what should the system do?**  
**Reject**, without auto-adding trusted keys or falling back to an embedded `KeyValue`.

## 20. Current Official Documentation

- [Oracle Java SE 26 — XML Digital Signature API Overview and Tutorial](https://docs.oracle.com/en/java/javase/26/security/java-xml-digital-signature-api-overview-and-tutorial.html): how to generate/validate, `KeySelector`, and warning that a selector taking a key from `KeyValue` **does not check trust**.
- [Oracle Java SE 26 — `KeyInfo`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/keyinfo/KeyInfo.html): `XMLStructure` elements aiding key lookup, `getContent()`, and optional ID.
- [Oracle Java SE 26 — `KeyName`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/keyinfo/KeyName.html): alias/key identifier declared by the signer.
- [Oracle Java SE 26 — `KeyValue`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/keyinfo/KeyValue.html): public key material in `KeyInfo`.
- [Oracle Java SE 26 — `X509Data`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/keyinfo/X509Data.html): certificates and X.509 metadata.
- [Oracle Java SE 26 — `KeySelector`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/KeySelector.html): key selection, `KeySelectorResult`, and purpose.
- [Oracle Java SE 26 — `DOMValidateContext`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/dom/DOMValidateContext.html): trusted key or selector, ID registration, secure-validation implementation note, and mutable DOM warning.
- [Oracle Java SE 26 — `XMLSignature`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignature.html): core validation, SignatureValue, and References.
- [Oracle Java SE 26 — `XMLSignatureFactory`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignatureFactory.html): DOM factory, unmarshalling, creating signatures.
- [Oracle Java SE 26 — `URIDereferencer`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/URIDereferencer.html): URI reference dereferencing.
- [Oracle Java SE 26 — `CertPathValidator`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/CertPathValidator.html): PKIX certificate path validation.
- [Oracle Java SE 26 — `PKIXParameters`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/PKIXParameters.html): trust anchors, revocation, and certificate-path policy.
- [Oracle Java SE 26 — `KeyStore`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/KeyStore.html): managing keys/certificates per trust source.

**Remember:** `KeyInfo` tells you **where a key might be found**, not **whether you are allowed to trust that key**. `KeyValue`, `KeyName`, `X509Data`, and `RetrievalMethod` from untrusted XML must be verified against an independent trust source. Accept only when the signature and References validate **with a trusted key**, the signer is authorized, and the application uses the exact signed payload. That is what makes XML signature verification security-meaningful.
