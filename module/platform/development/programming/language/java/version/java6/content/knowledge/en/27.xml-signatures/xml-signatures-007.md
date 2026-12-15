# Selecting Acceptable Algorithms on Modern JDKs for XML Signatures (Java 17+)

## 1. What Does "Acceptable Algorithm" Mean?

When an application signs or verifies an XML document, the issue is not merely picking `SHA-256` or checking whether Java has a `SignatureMethod` class. A suitable algorithm suite must simultaneously satisfy:

1. **Cryptographic strength:** signing, digest, key, and parameter choices are strong enough for the required data protection lifetime.
2. **Runtime capability:** the JDK version and Java Cryptography Architecture (JCA) provider actually implement them.
3. **XML Signature specification:** the algorithms have **standard URIs** supported by `XMLSignatureFactory` for `SignatureMethod`/`DigestMethod`/`CanonicalizationMethod`/`Transform`.
4. **Verification policy:** the algorithms are not blocked by `secureValidation` and `jdk.xml.dsig.secureValidationPolicy` or organizational config.
5. **System interoperability:** partners, gateways, HSMs, trust services, and signature profile specs use the exact same algorithms, variants, and encodings.
6. **Signing key trust:** the verifying public key/certificate is **trusted via an external source**; never take an arbitrary key declared in the XML itself as proof of identity.
7. **Protected target:** the exact business data processed by the application resides inside the verified `Reference` elements, preventing signature wrapping and wrong-node selection.

Thus there are three distinct questions:

- **Does the JDK define the algorithm constant?** E.g., `SignatureMethod.RSA_SHA256` is an API-published URI.
- **Can the provider execute it?** `XMLSignatureFactory.newSignatureMethod(...)` may succeed, yet actual signing/verification still requires the matching key type, JCA provider, and parameters.
- **Should the application permit it?** Only algorithms on the **current policy allowlist** may sign/verify, even if a provider still supports decoding an older algorithm.

**Recommended starting defaults for Java 17+:** a new XMLDSig system can use **RSA-SHA256** with RSA ≥ 2048 bits (often choosing RSA-3072 to match key lifecycle plans), **ECDSA-SHA256** on NIST curve P-256 (`secp256r1`), or **RSA-PSS/SHA-256** once all parties confirm interoperability. `Reference` digests typically use **SHA-256**; stronger tiers can use SHA-384/SHA-512 per profile. For JDK 21+, **Ed25519** can be considered if all parties support XMLDSig EdDSA. These are common technical choices, **not an "approved across every agency/country/FIPS mode" list**.

**Do not issue new XML signatures using SHA-1 or MD5.** Those algorithms do not satisfy modern security policies for new signatures; JDK secure-validation mode also imposes restrictions on XML signatures containing SHA-1/MD5. `SignatureMethod.RSA_SHA1` remains in the API for recognizing legacy documents, which **does not** make it a recommended option.

This lesson uses `java.xml.crypto` and `java.xml` from Java 17+; no legacy XML signature library is needed. Where an organization has its own policy or specialized digital signing system, the **approved policy**, certificates, key usage, and compliance mandates determine the final choice.

## 2. Four Algorithm Layers in an XML Signature

An XML digital signature has multiple cryptographic/XML processing components, not "one algorithm":

```text
         XML document / signed objects
                    |
          Reference URI (which data)
                    |
         Transforms (enveloped, C14N...)
                    |
          DigestMethod: SHA-256
                    |
          DigestValue in Reference
                    |
     SignedInfo containing References and metadata
                    |
 CanonicalizationMethod of SignedInfo: Exclusive C14N
                    |
 SignatureMethod: RSA-SHA256 / RSA-PSS / ECDSA-SHA256
                    |
             Private key signs
                    |
            SignatureValue
                    |
       Verify with trusted public key
```

| XMLDSig Element | Java API | Responsibility | Chosen Based On |
| --- | --- | --- | --- |
| `Reference URI` | `XMLSignatureFactory.newReference` | Specifies which resource or node-set to digest. | Pinning target content, same-document references, ID/URI validation. |
| `Transforms` | `Transform`, `TransformService` | Transforms the data set before digesting. | Using only necessary transforms per allowlist. |
| `DigestMethod` | `DigestMethod.SHA256` | Hashes **Reference content after transforms**. | SHA-256/384/512 per requirements. |
| `CanonicalizationMethod` | `CanonicalizationMethod.EXCLUSIVE` | Normalizes `SignedInfo` into bytes for signing. | Interoperable C14N with proper namespace semantics. |
| `SignatureMethod` | `SignatureMethod.RSA_SHA256` | Signs canonicalized SignedInfo bytes. | Public-key/HMAC algorithm, strength, provider, and peer support. |
| `KeyInfo` | `KeyInfoFactory`, `X509Data`, `KeyValue` | Carries identification/key hints for verification. | Does not establish trust alone; verify via truststore/PKI policy. |

**DigestMethod differs from SignatureMethod:**
- `DigestMethod.SHA256` does not provide a digital signature: anyone can compute SHA-256 over data.
- `SignatureMethod.RSA_SHA256` authenticates `SignedInfo` using an RSA private key and corresponding signing algorithm.
- When the document is altered, the `Reference` digest mismatches; when `SignedInfo` or the signature is altered, signature verification mismatches.
- **`XMLSignature.validate(...)` returning true still does not prove the signer is authorized or the exact business data was signed.** Trust and signed-object selection are also required.

**XMLDSig URIs are not identical to JCA strings.** For example:
- XMLDSig: `SignatureMethod.RSA_SHA256` holds a URI like `http://www.w3.org/2001/04/xmldsig-more#rsa-sha256`.
- JCA: `Signature.getInstance("SHA256withRSA")` uses a JCA algorithm name.
- The XMLDSig provider maps the URI to the matching JCA implementation; code must not pass `"SHA256withRSA"` as a `SignatureMethod` URI.

## 3. Signing Algorithms to Consider on JDK 17+

### 3.1. RSA-SHA256 — Interoperable Option When Supported by Partners

```java
SignatureMethod method = factory.newSignatureMethod(
        SignatureMethod.RSA_SHA256, null);
```

This is an in-method **snippet**; it requires `XMLSignatureFactory factory` and importing `javax.xml.crypto.dsig.SignatureMethod`. Supported in Java 17+ via standard XMLDSig. This is an RSA signature with SHA-256 (PKCS#1 v1.5 signature encoding per XMLDSig URI), **not RSA encryption**, and does not use `Cipher`.

Recommendations:
- RSA keys of **at least 2048 bits** for new work; many systems pick **3072 bits** for a larger safety margin or policy compliance.
- Never use RSA-1024 even if some JDK secure-validation default thresholds only reject keys **smaller than 1024**. Runtime minimums are not modern key design standards.
- The verifying public key must come from an independent trust source. Merely seeing `KeyValue`/`X509Data` in XML is insufficient.
- This is a common choice if partner/enterprise PKI does not yet support RSA-PSS or EdDSA.

**When should it not be chosen?** If organizational policy requires RSA-PSS, curve-based signatures, a specific FIPS profile, or industry certifications disallow PKCS#1 v1.5 for new signatures, follow that policy. Never infer from "supported by the API" to "accepted by all standards."

### 3.2. RSA-PSS / SHA-256 — Recommended When Permitted by Profile

Starting in Java 17, XMLDSig JSR 105 includes `SignatureMethod.RSA_PSS`. The Javadoc specifies that if created with `factory.newSignatureMethod(SignatureMethod.RSA_PSS, null)`, **the RFC 6931 default parameters** are:
- SHA-256 digest.
- Mask Generation Function MGF1 with SHA-256.
- 32-byte salt length.
- Trailer field 1.

```java
SignatureMethod pssMethod =
        factory.newSignatureMethod(SignatureMethod.RSA_PSS, null);
```

**Point to verify:** RSA-PSS has multiple ways to specify parameters/URIs across XMLDSig profiles; do not assume that merely because a peer says "RSA-PSS", they expect this exact XML `SignatureMethod`. Agree on **URI, digest, MGF, saltLength, trailerField, key type, and CanonicalizationMethod** with the receiving system. The complete example in Section 8 successfully signs/verifies RSA-PSS/SHA-256 on the tested JDK.

Another XMLDSig variant is `SignatureMethod.SHA256_RSA_MGF1` (present since Java 11), encoding SHA-256/RSA-MGF1 directly in the URI. Never swap the two URIs interchangeably when a partner profile accepts only one. **Use the exact algorithm accepted by the contract/profile**, even though both use RSA-PSS at the JCA layer.

### 3.3. ECDSA-SHA256 on P-256 — Compact and Efficient

```java
SignatureMethod ecMethod = factory.newSignatureMethod(
        SignatureMethod.ECDSA_SHA256, null);
```

EC keys are generated/loaded using **`secp256r1`** (NIST P-256). For documents requiring higher security and peer support, ECDSA-SHA384 + P-384 can be considered per policy, though always verify interop and key agreement with partners.

Benefits:
- Signatures and public keys are typically smaller than RSA at comparable security targets.
- Fits PKI/hardware infrastructures supporting ECDSA.
- `SignatureMethod.ECDSA_SHA256` and `ECDSA_SHA384` are present in JDK 17.

Notes:
- **ECDSA does not use RSA keys**; `InvalidKeyException` or provider errors occur if the wrong key type is supplied.
- When managing ECDSA keys outside a safe JCA provider, nonce/implementation quality is security-critical. Never roll your own ECDSA or use weak RNGs; rely on vetted JCA/HSMs.
- ECDSA XMLDSig signature encoding must conform to the profile; never splice ASN.1 DER and XMLDSig signature values manually.

### 3.4. Ed25519 — Only Starting in the Java 21+ XMLDSig API

`SignatureMethod.ED25519` and `SignatureMethod.ED448` were added **in Java 21** to the JDK XMLDSig API. This differs from a JDK merely having JCA `KeyPairGenerator.getInstance("Ed25519")`.

- **Java 17:** do not use `SignatureMethod.ED25519` in code targeting compile version 17 because this XMLDSig constant does not exist yet.
- **Java 21/25+:** XMLDSig `SignatureMethod.ED25519` can be used when the provider and partner systems support the exact URI/verification.
- **Do not treat Ed25519 as accepted by every standard:** certificates, PKI, XMLDSig profiles, and agency/country mandates may not yet accept it.
- Ed25519 uses its own EdDSA mechanism; do not invent `"SHA256withEd25519"` as if it were a standard URI. `Reference` can still use `DigestMethod.SHA256` as its separate XMLDSig component.
- Section 9 contains a program compiled with `--release 21` that signs/verifies with XMLDSig Ed25519 on the tested JDK.

### 3.5. HMAC-SHA256 — Suitable for Shared-Secret Trust Models

`SignatureMethod.HMAC_SHA256` is a **MAC** over `SignedInfo`. It can fit when two backend components share a securely managed symmetric secret and mutually trust each other.

**However, this is not an independent public-key signature:** both parties knowing the shared secret can generate the MAC; accountability cannot be attributed to a single distinct signer as with asymmetric signatures. Never use HMAC in place of RSA/ECDSA/EdDSA where PKI, third-party verification, or non-repudiation is required. The secret must have adequate entropy, be managed via KMS/secret vault, rotated, and scoped.

`HMAC_SHA1`, though still present as an API constant, **is not an option for new work**. Use only HMAC-SHA256 or SHA-2 variants per policy.

## 4. Practical Selection Table by JDK and Requirements

| XMLDSig signature method | JDK XMLDSig | Key type | Fits when | Conditions |
| --- | --- | --- | --- | --- |
| `SignatureMethod.RSA_SHA256` | Java 17+ | RSA ≥2048 bit; often 3072 in new policies. | Broad enterprise interop. | Partner allows RSA PKCS#1 v1.5 signatures; trusted key. |
| `SignatureMethod.RSA_SHA384` / `RSA_SHA512` | Java 17+ | Strong RSA. | Profile mandates SHA-384/512. | Do not inflate hash instead of key size; align profile. |
| `SignatureMethod.RSA_PSS` | Java 17+ | PSS-capable RSA. | Systems agree on PSS parameters. | Align digest, MGF1, salt, trailer, URI. |
| `SignatureMethod.SHA256_RSA_MGF1` | Java 17+ | RSA. | Profile requires SHA256-RSA-MGF1 URI. | Check provider/peer; URI differs from `RSA_PSS`. |
| `SignatureMethod.ECDSA_SHA256` | Java 17+ | EC P-256. | Environment supports EC/ECDSA. | Proper curve, certificate/key provenance. |
| `SignatureMethod.ECDSA_SHA384` | Java 17+ | EC P-384. | Policy requires stronger profile. | Peer/profile publishes support. |
| `SignatureMethod.ED25519` | Java **21+** | Ed25519. | Infrastructure/partner supports EdDSA XMLDSig. | Not usable for Java 17 compile target. |
| `SignatureMethod.ED448` | Java **21+** | Ed448. | Modern profile mandates Ed448. | Test provider/actual interoperability. |
| `SignatureMethod.HMAC_SHA256` | Java 17+ | Symmetric secret. | Authenticated data between key-sharing peers. | Not equivalent to PKI public signatures. |

**Do not choose for new signatures:** `SignatureMethod.RSA_SHA1`, `DSA_SHA1`, `ECDSA_SHA1`, `HMAC_SHA1`, or digest algorithm `SHA1`; MD5 algorithms and overly weak key configurations are also unsuitable. The JDK retains some constants for legacy document recognition/compatibility; this lesson **does not teach creating new signatures with those options**.

### 4.1. SHA-3: Usable, But Distinguish JDK Versions

SHA-3 constants on `DigestMethod` exist in Java 17+, yet not every SHA-3 `SignatureMethod` exists in Java 17:
- `SignatureMethod.SHA3_256_RSA_MGF1` URIs and the SHA-3 RSA-MGF1 family were added to the API in **Java 22**.
- `SignatureMethod.ECDSA_SHA3_256` and the ECDSA-SHA3 family were added to the API in **Java 25**.
- The JDK having a SHA3-256 `MessageDigest` does not mean the XMLDSig provider/counterparty knows the corresponding SHA-3 URI.
- Prefer widely supported SHA-2 first unless a clear SHA-3 profile exists; if so, test with the exact JDK/provider/peer.

The table in Section 4 lists candidate options; **there is no guarantee every provider implements every constant**. An HSM/FIPS provider may permit only a subset.

### 4.2. Strong Keys and Protection Lifetime

Strength does not come from the SHA name alone:
- A 3072-bit RSA key + SHA-256 suits many applications; a tiny RSA key + SHA-512 **is still weak**.
- EC P-256 + SHA-256 is a common pairing; for P-384 you can choose SHA-384 per profile.
- Ed25519 has its own fixed profile; do not manually mix digests into `SignatureMethod`.
- Certificate validity, key usage, trust anchors, private key custody, revocation, and rotation are all part of policy.

Set **minimum key sizes** per organizational policy, current cryptographic strength guidance, and interoperability. **Do not treat the minimum permitted by JDK `secureValidation` as a key-generation recommendation**; some default restrictions only block RSA/DSA below 1024 bits and EC below 224 bits, which is weaker than modern design standards should target.

## 5. DigestMethod: SHA-256/384/512 for References

In XMLDSig, `DigestMethod` applies to a **`Reference`** after its transform chain. It does not create an asymmetric signature directly.

```java
DigestMethod digest = factory.newDigestMethod(
        DigestMethod.SHA256, null);
```

This is a snippet, assuming an existing `XMLSignatureFactory factory`. A `SignedInfo` can contain multiple `Reference`s with corresponding `DigestMethod`s; policy should constrain reference counts, URIs, and algorithms per reference.

| Digest | Meaning | When to use |
| --- | --- | --- |
| `DigestMethod.SHA256` | SHA-256 digest, widespread, strong interop. | Reasonable default for new XMLDSig if profile allows. |
| `DigestMethod.SHA384` | SHA-384 digest. | P-384/SHA-384 profiles or specific mandates. |
| `DigestMethod.SHA512` | SHA-512 digest. | Profiles requiring SHA-512. |
| `DigestMethod.SHA3_256`… | SHA-3 digest algorithms. | Only when JDK/provider/peer and profile support them. |
| `DigestMethod.SHA1` | SHA-1 digest. | **Do not use for new signature designs**. |
| Uncommon digests | Constants/providers may exist. | Use only when approved by policy and interop; not by default. |

**Relationship to RSA-PSS:** `DigestMethod.SHA256` in a Reference is the **XML object hashing step**, whereas SHA-256 in RSA-PSS of `SignatureMethod.RSA_PSS` is the **hashing step during SignedInfo signing**. They serve different purposes and locations. Never pass `SignatureMethod.RSA_SHA256` as an argument to `newDigestMethod`.

**Never pick SHA-1 to "fix a verify error"** when an older document is rejected. Changing the digest method in XML modifies `SignedInfo` and invalidates the signature; you cannot "upgrade the hash" on an existing signature merely by editing the URI. You must re-sign with a private key under the new policy and preserve chain evidence per business rules.

## 6. Canonicalization and Transforms Must Be Selected Separately

### 6.1. Why Is XML Not Signed as a Raw String?

Two serializations can share identical XML semantics while differing in:
- Attribute order.
- Namespace prefixes/declarations.
- Whitespace representation in compatible contexts.
- Quote style, escaping, and XML declaration.
- Serialization output after passing through a DOM/transformer.

`CanonicalizationMethod` converts XML structure into a standard representation for consistent signing/verification. The sample uses **exclusive canonicalization**:

```java
CanonicalizationMethod c14n =
        factory.newCanonicalizationMethod(
                CanonicalizationMethod.EXCLUSIVE,
                (C14NMethodParameterSpec) null);
```

This is a snippet requiring imports for `javax.xml.crypto.dsig.CanonicalizationMethod` and `javax.xml.crypto.dsig.spec.C14NMethodParameterSpec`. **Exclusive C14N is not a hash algorithm**. It normalizes XML before signing; it provides neither secrecy nor authentication.

### 6.2. EXCLUSIVE, INCLUSIVE, and Comments

| Canonicalization | Characteristics | Notes |
| --- | --- | --- |
| `CanonicalizationMethod.EXCLUSIVE` | Exclusive XML canonicalization; often helpful when signing XML parts inside a namespace context. | Must match profile/peer; actual namespace handling must be tested. |
| `CanonicalizationMethod.INCLUSIVE` | Inclusive canonicalization. | Outer namespace context can affect results in some structures. |
| `CanonicalizationMethod.INCLUSIVE_11` | Canonical XML 1.1. | Use only when required and properly supported. |
| `EXCLUSIVE_WITH_COMMENTS` / `INCLUSIVE_WITH_COMMENTS` | Variants retaining comments in canonical form. | Modified comments can affect the signature; choose intentionally. |

**Never automatically change canonicalization to make an old signature "pass."** The verifier must use the `SignedInfo.CanonicalizationMethod` declared in the signature if it is on the policy allowlist. If the algorithm is disallowed or unsupported by the provider, reject; never retry verifying under a different algorithm with the same `SignatureValue`.

### 6.3. Enveloped Signature Transform

When the `Signature` element sits **inside the signed content itself**, the Signature node must be stripped from the node-set fed to the digest to avoid self-reference. For enveloped signatures:

```java
Transform enveloped = factory.newTransform(
        Transform.ENVELOPED,
        (TransformParameterSpec) null);
```

When a Reference's input is a DOM document node-set, an explicit C14N transform helps avoid relying on implicit canonicalization during conversion to octets. The full runnable example uses:

```java
List.of(
    factory.newTransform(
            Transform.ENVELOPED,
            (TransformParameterSpec) null),
    factory.newTransform(
            CanonicalizationMethod.EXCLUSIVE,
            (TransformParameterSpec) null)
)
```

These snippets require imports for `Transform`, `TransformParameterSpec`, `CanonicalizationMethod`, and `List`. Select transforms per profile and **allow only the required set**; never blindly accept an arbitrary `Transforms` chain from an unverified document.

### 6.4. Transforms to Restrict

JDK secure-validation mode has a policy **prohibiting XSLT transforms** by default, capping transforms/reference, and forbidding common external URIs. In the app, you should:
- Allow **enveloped + canonicalization** if that matches the XMLDSig profile in use.
- Reject unapproved XSLT/XPath transforms, as they can alter **what data actually gets digested** or cause resource exhaustion.
- Disallow `Reference URI` access to `http:`, `https:`, `file:` for externally supplied documents, unless the app has a specialized protocol, resolver allowlist, and dedicated threat model.
- Cap total References, transforms, XML depth, and resource consumption.
- Always confirm **which node was signed** and **which node business logic consumes** are the exact same object.

**Warning:** an XML Signature with cryptographic validity true where the app reads an unsigned `<payment>` to transfer money is still exploitable. That is **signature wrapping / unsigned data consumption**, which SHA-512 alone cannot fix.

## 7. `secureValidation` and Algorithm Allowlist Policy

### 7.1. Default Secure Validation Mode in Modern JDKs

The Oracle Java Security Guide notes that **XML Signature secure validation mode is enabled by default** on modern JDKs. It restricts dangerous XMLDSig constructs, such as:
- Prohibiting XSLT transforms.
- Limiting `Reference` count in `SignedInfo`/`Manifest` (default 30).
- Limiting transforms per Reference (default 5).
- Restricting signing/MAC algorithms using SHA-1/MD5 per current security policy.
- Preventing duplicate Reference IDs under specific conditions.
- Prohibiting external Reference URIs such as `http`, `https`, `file`.
- Disallowing `RetrievalMethod` referencing another `RetrievalMethod`.
- Enforcing minimum key lengths (e.g., RSA/DSA under 1024 and EC under 224 bits are blocked per the guide).

**This is a runtime protection layer**, not a comprehensive compliance certification. Default lists and policies can change across JDK updates, security files, and vendors. **The application still needs a tighter allowlist**, modern policy key size checks, trust/PKI, and signed-object identity.

When creating a validation context, set it explicitly:

```java
DOMValidateContext context =
        new DOMValidateContext(trustedPublicKey, signatureElement);
context.setProperty(
        "org.jcp.xml.dsig.secureValidation", Boolean.TRUE);
```

This is a snippet; `trustedPublicKey` is a `PublicKey` verified against a trust source, `signatureElement` is the exact signature DOM node, and XML was safely parsed. Never pass `Boolean.FALSE` to bypass an "algorithm forbidden" error; if a signature is blocked by policy, handle compatibility/business migration through authorized channels without silently downgrading.

**If a corresponding system property is present, it can take precedence over the API property** per the JDK guide. Operations must check actual runtime JDK and security properties, rather than trusting one `setProperty` call when platform-level controls exist.

### 7.2. jdk.xml.dsig.secureValidationPolicy

`jdk.xml.dsig.secureValidationPolicy` is a **Java Security Property** allowing granular configuration of XMLDSig restrictions; it is managed through runtime security properties (not by inventing an arbitrary system property and hoping it takes effect).

Never hardcode a full copy of the JDK policy file into your application:
- Contents can change across JDK releases/vendors/security updates.
- Careless overrides can weaken verification protections across the board.
- If the organization needs to tighten rules, test on the real deployment/image under change control.
- Application policy must also maintain independent **algorithm allowlists, key sizes, and reference/transform allowlists**.

**An algorithm supported by the provider yet blocked by policy is the intended behavior of the security system**. Never work around it by setting `secureValidation=false` or loosening `jdk.xml.dsig.secureValidationPolicy`.

### 7.3. Why Is an Application Allowlist Still Necessary?

If code only calls:

```java
XMLSignature signature =
        factory.unmarshalXMLSignature(context);
boolean valid = signature.validate(context);
```

passing cryptographic validation does not prove all business algorithm rules were satisfied. Explicitly verify:
- `signature.getSignedInfo().getSignatureMethod().getAlgorithm()` is on the allowlist.
- `getCanonicalizationMethod().getAlgorithm()` is on the allowlist.
- Every `Reference` uses an approved `DigestMethod` and valid URI.
- Every `Transform` is on the allowlist and count fits the profile.
- Key type and size meet requirements; certificate chain/trust/usage remain valid.
- Signed target IDs/root/path are free from wrapping/duplication/node substitution.

Section 8 illustrates an **allowlist for a very narrow educational profile**, which is still not a full production verification gateway.

## 8. Complete Java 17+ Program: Sign, Verify, Tamper Test, and Allowlist

The example below **requires no JDBC, key store, certificate files, or dependencies outside the JDK**. It demonstrates:
1. Generating **ephemeral** RSA-3072 and EC P-256 key pairs solely for testing.
2. Building a small XML `<invoice><id>INV-7</id><amount>19.75</amount></invoice>`.
3. Signing **enveloped** using RSA-SHA256, RSA-PSS/SHA-256, or ECDSA-SHA256.
4. Selecting `DigestMethod.SHA256` for `Reference URI=""`; using enveloped transform and exclusive C14N.
5. Serializing and **securely reparsing XML** to verify as if receiving a document.
6. Using `DOMValidateContext` with a **public key supplied by the trusted caller**, rather than taking an arbitrary key from `KeyInfo`.
7. Explicitly enabling `secureValidation` and checking algorithm/URI/transform structure before `validate()`.
8. Modifying the amount and swapping the trusted public key: signatures are rejected.
9. Verifying `RSA_SHA1` is **not** on the allowlist, without generating any SHA-1 signatures.

### 8.1. File XmlSignatureAlgorithmsDemo.java

Save the full contents below into **`XmlSignatureAlgorithmsDemo.java`** as UTF-8:

```java
import java.io.StringReader;
import java.io.StringWriter;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.spec.ECGenParameterSpec;
import java.util.List;
import java.util.Set;
import javax.xml.XMLConstants;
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
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.transform.OutputKeys;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamResult;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.xml.sax.InputSource;

public final class XmlSignatureAlgorithmsDemo {
    private static final XMLSignatureFactory FACTORY =
            XMLSignatureFactory.getInstance("DOM");

    private static final Set<String> ALLOWED = Set.of(
            SignatureMethod.RSA_SHA256,
            SignatureMethod.RSA_PSS,
            SignatureMethod.ECDSA_SHA256);

    private static DocumentBuilderFactory safeDomFactory()
            throws Exception {
        DocumentBuilderFactory f =
                DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(true);
        f.setXIncludeAware(false);
        f.setExpandEntityReferences(false);
        f.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true);
        f.setFeature(
                "http://xml.org/sax/features/external-general-entities",
                false);
        f.setFeature(
                "http://xml.org/sax/features/external-parameter-entities",
                false);
        f.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        return f;
    }

    private static Document buildInvoice() throws Exception {
        Document d = safeDomFactory()
                .newDocumentBuilder().newDocument();
        Element root = d.createElement("invoice");
        d.appendChild(root);

        Element id = d.createElement("id");
        id.setTextContent("INV-7");
        root.appendChild(id);

        Element amount = d.createElement("amount");
        amount.setTextContent("19.75");
        root.appendChild(amount);

        return d;
    }

    private static String write(Document d) throws Exception {
        TransformerFactory f = TransformerFactory.newInstance();
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

        Transformer t = f.newTransformer();
        t.setOutputProperty(
                OutputKeys.OMIT_XML_DECLARATION, "yes");

        StringWriter out = new StringWriter();
        t.transform(new DOMSource(d), new StreamResult(out));
        return out.toString();
    }

    private static Document read(String xml) throws Exception {
        return safeDomFactory().newDocumentBuilder().parse(
                new InputSource(new StringReader(xml)));
    }

    private static void sign(
            Document d, KeyPair pair, String algorithm)
            throws Exception {
        Reference reference = FACTORY.newReference(
                "",
                FACTORY.newDigestMethod(
                        DigestMethod.SHA256, null),
                List.of(
                    FACTORY.newTransform(
                            Transform.ENVELOPED,
                            (javax.xml.crypto.dsig.spec
                             .TransformParameterSpec) null),
                    FACTORY.newTransform(
                            CanonicalizationMethod.EXCLUSIVE,
                            (javax.xml.crypto.dsig.spec
                             .TransformParameterSpec) null)),
                null, null);

        SignedInfo signedInfo = FACTORY.newSignedInfo(
                FACTORY.newCanonicalizationMethod(
                        CanonicalizationMethod.EXCLUSIVE,
                        (javax.xml.crypto.dsig.spec
                         .C14NMethodParameterSpec) null),
                FACTORY.newSignatureMethod(algorithm, null),
                List.of(reference));

        XMLSignature sig =
                FACTORY.newXMLSignature(signedInfo, null);

        DOMSignContext context =
                new DOMSignContext(
                        pair.getPrivate(), d.getDocumentElement());
        context.setDefaultNamespacePrefix("ds");
        sig.sign(context);
    }

    private static boolean allowedStructure(XMLSignature sig) {
        SignedInfo signedInfo = sig.getSignedInfo();

        if (!ALLOWED.contains(
                signedInfo.getSignatureMethod().getAlgorithm())) {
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

        Reference reference =
                (Reference) signedInfo.getReferences().get(0);

        if (!"".equals(reference.getURI())
                || !DigestMethod.SHA256.equals(
                    reference.getDigestMethod().getAlgorithm())) {
            return false;
        }

        if (reference.getTransforms().size() != 2) {
            return false;
        }

        Transform first =
                (Transform) reference.getTransforms().get(0);
        Transform second =
                (Transform) reference.getTransforms().get(1);

        return Transform.ENVELOPED.equals(
                    first.getAlgorithm())
                && CanonicalizationMethod.EXCLUSIVE.equals(
                    second.getAlgorithm());
    }

    private static boolean verify(
            Document d, PublicKey trustedKey) throws Exception {

        Node node = d.getElementsByTagNameNS(
                XMLSignature.XMLNS, "Signature").item(0);

        if (!(node instanceof Element)) {
            return false;
        }

        DOMValidateContext context =
                new DOMValidateContext(trustedKey, node);
        context.setProperty(
                "org.jcp.xml.dsig.secureValidation", Boolean.TRUE);

        XMLSignature signature =
                FACTORY.unmarshalXMLSignature(context);

        if (!allowedStructure(signature)) {
            return false;
        }

        return signature.validate(context);
    }

    private static KeyPair rsaPair() throws Exception {
        KeyPairGenerator g =
                KeyPairGenerator.getInstance("RSA");
        g.initialize(3072);
        return g.generateKeyPair();
    }

    private static KeyPair ecPair() throws Exception {
        KeyPairGenerator g =
                KeyPairGenerator.getInstance("EC");
        g.initialize(
                new ECGenParameterSpec("secp256r1"));
        return g.generateKeyPair();
    }

    private static void roundTrip(
            String label, String algorithm, KeyPair keys)
            throws Exception {
        Document invoice = buildInvoice();
        sign(invoice, keys, algorithm);

        Document received = read(write(invoice));
        boolean valid = verify(
                received, keys.getPublic());

        System.out.println(label + "=" + valid);
        if (!valid) {
            throw new AssertionError(
                    "Valid signature rejected");
        }

        if ("rsaSha256".equals(label)) {
            received.getElementsByTagName("amount")
                    .item(0).setTextContent("999.99");

            System.out.println("tamperedAccepted="
                    + verify(received, keys.getPublic()));

            System.out.println("untrustedKeyAccepted="
                    + verify(
                        read(write(invoice)),
                        rsaPair().getPublic()));
        }
    }

    public static void main(String[] args) throws Exception {
        roundTrip(
                "rsaSha256",
                SignatureMethod.RSA_SHA256,
                rsaPair());

        roundTrip(
                "rsaPssSha256",
                SignatureMethod.RSA_PSS,
                rsaPair());

        roundTrip(
                "ecdsaSha256",
                SignatureMethod.ECDSA_SHA256,
                ecPair());

        System.out.println("sha1Allowed="
                + ALLOWED.contains(
                        SignatureMethod.RSA_SHA1));
    }
}
```

**Note on formatting imports/casts:** inside the Java code block, the qualified names of `TransformParameterSpec` and `C14NMethodParameterSpec` wrap after the dot solely to fit horizontal width, which is valid Java whitespace. If an IDE reformats it, the code retains identical semantics. The entire program compiled and ran successfully on OpenJDK 24 with `javac --release 17`.

### 8.2. Compile and Run

```bash
javac --release 17 -encoding UTF-8 XmlSignatureAlgorithmsDemo.java
java XmlSignatureAlgorithmsDemo
```

The code uses APIs already present in Java 17. **No `--enable-preview`, external dependencies, private key files, or internet required**. It generates ephemeral keys in RAM for learning only. Key generation timing for RSA may vary, while the boolean output lines below are the executed checks.

**Exact stdout from the verified run on OpenJDK 24:**

```text
rsaSha256=true
tamperedAccepted=false
untrustedKeyAccepted=false
rsaPssSha256=true
ecdsaSha256=true
sha1Allowed=false
```

Explanation:
- `rsaSha256=true`: signed XML after safe serialization/parsing verifies properly with the trusted RSA public key.
- `tamperedAccepted=false`: changing `<amount>19.75</amount>` to `999.99` causes the Reference digest to mismatch.
- `untrustedKeyAccepted=false`: the same document signed with private key A fails verification with a different public key B. This is a **right-key check**, not a full PKI certificate trust program.
- `rsaPssSha256=true`: the tested JDK accepts RSA-PSS with default parameters SHA-256/MGF1/Salt32/Trailer1.
- `ecdsaSha256=true`: EC P-256 + ECDSA-SHA256 signs/verifies successfully.
- `sha1Allowed=false`: the application's `Set` check **does not** permit RSA-SHA1. The program **creates no SHA-1 signatures**.

### 8.3. Security Limitations of the Demo

The example intentionally has a small, focused structure:
- `Reference URI=""` with enveloped transform signs the **entire XML document** per XMLDSig rules. In complex documents, a tighter profile is needed to verify signed node identities.
- No `KeyInfo` is used; the verifier receives the trusted public key from code, avoiding proving trust with an attacker-attached key.
- There is no X.509 certificate chain validation, certificate revocation, timestamps, CRL/OCSP, or legal signing policies.
- `getElementsByTagNameNS(...).item(0)` only suits self-generated examples and does not enforce **exactly one signature, exact placement, and exact signed object** on untrusted external documents. Production must handle signature wrapping, duplicate IDs, and business element selection.
- `allowedStructure` is an allowlist for a narrow educational profile (one root Reference + two transforms), not a general verifier for all valid XMLDSig profiles.
- DOM parsing/Transformer are hardened for the default JDK APIs used in the demo; if swapping in a non-JDK XML provider, test supported features/properties.
- Never log or serialize private keys. Production should fetch private keys from an HSM/KMS/keystore managed under policy.

**Never use `XMLSignature.validate()` as the sole step deciding whether to pay money/modify accounts/execute transactions.** You must verify signer identity, certificate trust, and that business data resides inside the signed node.

## 9. Java 21+ Example: Ed25519 XML Signature

Starting in Java 21, you can generate XMLDSig `SignatureMethod.ED25519`. The example below is a **separate program**; it does not compile with `--release 17` because the API constant did not exist yet. It signs a small DOM document using an Ed25519 key, then verifies the signature on the same DOM with `DOMValidateContext`.

### 9.1. File Ed25519XmlSignatureDemo.java

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.util.List;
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
import javax.xml.crypto.dsig.spec.C14NMethodParameterSpec;
import javax.xml.crypto.dsig.spec.TransformParameterSpec;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.w3c.dom.Element;

public final class Ed25519XmlSignatureDemo {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator keyGen =
                KeyPairGenerator.getInstance("Ed25519");
        KeyPair keys = keyGen.generateKeyPair();

        DocumentBuilderFactory dom =
                DocumentBuilderFactory.newInstance();
        dom.setNamespaceAware(true);
        Document doc = dom.newDocumentBuilder().newDocument();

        Element root = doc.createElement("message");
        root.setTextContent("Xin chào 🌏");
        doc.appendChild(root);

        XMLSignatureFactory factory =
                XMLSignatureFactory.getInstance("DOM");

        Reference reference = factory.newReference(
                "",
                factory.newDigestMethod(
                        DigestMethod.SHA256, null),
                List.of(factory.newTransform(
                        Transform.ENVELOPED,
                        (TransformParameterSpec) null)),
                null, null);

        SignedInfo signedInfo = factory.newSignedInfo(
                factory.newCanonicalizationMethod(
                        CanonicalizationMethod.EXCLUSIVE,
                        (C14NMethodParameterSpec) null),
                factory.newSignatureMethod(
                        SignatureMethod.ED25519, null),
                List.of(reference));

        XMLSignature signature =
                factory.newXMLSignature(signedInfo, null);
        DOMSignContext signContext =
                new DOMSignContext(keys.getPrivate(), root);
        signature.sign(signContext);

        Element signatureElement = (Element)
                root.getElementsByTagNameNS(
                    XMLSignature.XMLNS, "Signature").item(0);

        DOMValidateContext validation =
                new DOMValidateContext(
                        keys.getPublic(), signatureElement);
        validation.setProperty(
                "org.jcp.xml.dsig.secureValidation", Boolean.TRUE);

        XMLSignature decoded =
                factory.unmarshalXMLSignature(validation);

        System.out.println("ed25519Valid="
                + decoded.validate(validation));
    }
}
```

**Run on JDK 21+:**

```bash
javac --release 21 -encoding UTF-8 Ed25519XmlSignatureDemo.java
java Ed25519XmlSignatureDemo
```

**Stdout compiled and verified on OpenJDK 24:**

```text
ed25519Valid=true
```

This example creates **its own DOM**, does not parse externally received XML, and does not check a truststore. When verifying Ed25519 signatures from partner files/XML, you must add **DOM parser hardening, algorithm allowlists, signed-node checks, and trust verification** as shown in the other sections. `DigestMethod.SHA256` here is the Reference digest; it does not turn Ed25519 into an "Ed25519-SHA256" algorithm.

## 10. API Support Differs from JCA Provider Support

Sometimes code compiles yet throws `NoSuchAlgorithmException`, `InvalidAlgorithmParameterException`, `XMLSignatureException`, or provider errors at runtime. Reasons:
- The compile-target JDK defines a `SignatureMethod` constant, yet the actual runtime lacks it or uses a different provider.
- The XMLDSig provider recognizes the URI, yet the JCA provider/HSM lacks the corresponding signing engine.
- Key is the wrong type, lacks algorithm parameters, is too small, or the certificate restricts key usage.
- XMLDSig security policy blocks the algorithm/key.
- A partner uses a different URI/format for RSA-PSS/ECDSA/EdDSA.
- A provider supports verification only, or signing only within a token/HSM.
- An HSM does not allow exporting the private key; `PrivateKey` is a token handle and requires the matching provider.

### 10.1. Never Attempt a "Fallback to SHA1"

**Anti-pattern:**

```java
// WRONG: solely to illustrate what must never be done.
try {
    return signWithStrongProfile(document);
} catch (Exception ignored) {
    return signWithLegacyWeakProfile(document);
}
```

This is broken pseudocode, not a standalone Java program. When a modern algorithm policy is unsupported by the provider, **fail closed** and report a configuration/interop error. Never downgrade to RSA-SHA1/HMAC-SHA1/MD5 or disable `secureValidation` just to obtain a "valid" signature.

### 10.2. Algorithms Cannot Be Guessed from a Key Alone

A `PrivateKey` reporting algorithm `RSA` does not tell you whether to pick RSA-SHA256, RSA-PSS, or which URI profile. An `EC` key does not indicate which curve or policy is allowed solely from `getAlgorithm()`. Certificate/PKI/contract metadata must be consulted before deciding.

With RSA-PSS, you must also agree on `PSSParameterSpec` or `RSAPSSParameterSpec` per the API/XMLDSig. Never hardcode defaults without reading the contract and peer documentation.

### 10.3. KeyInfo Is Not a Trust Anchor

`KeyInfo` can contain `KeyValue` or `X509Data`, yet an attacker can also generate a key pair, sign forged XML, and attach their own public key. Verification **can return true** against that attached key, while the signer remains **untrusted**.

Proper design:
- Resolve signer identity through a trusted certificate chain or pinned public key/key identifier.
- Check certificate validity, EKU/key usage, trusted roots, and revocation/time evidence per rules.
- Compare principal/issuer against the operation permitted to sign.
- Never skip trust simply because XMLDSig `validate()` returned true.

## 11. Verifying the Signed Object: Avoiding Signature Wrapping

**Signature wrapping** is a class of attacks where XML carries a cryptographically valid signature on node A while the application consumes unsigned node B. This is an XML parsing business logic flaw, not SHA-256 being broken.

Simplified example:

```xml
<Envelope>
  <Order Id="signed-1">
    <amount>19.75</amount>
  </Order>
  <Order Id="unsigned-2">
    <amount>999.99</amount>
  </Order>
  <ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
    <!-- Illustrative signature structure, not a complete XMLDSig. -->
  </ds:Signature>
</Envelope>
```

This is **partial illustrative XML**, unusable for verification because it lacks real `SignedInfo`/`SignatureValue`. If a real signature signs `#signed-1` yet the app processes "the last Order" or an unconstrained XPath, it can process `unsigned-2`. **Replacing RSA-SHA256 with RSA-PSS does not fix this bug.**

### 11.1. Binding Reference and ID

With same-document ID references, the application must:
1. Specify/accept only IDs residing in the validated document structure.
2. Register the exact ID attribute (e.g., `DOMValidateContext.setIdAttributeNS(...)` or DOM `setIdAttributeNS(...)` per parser/schema), rather than assuming an attribute named `Id` is automatically recognized properly.
3. Reject duplicate IDs and unexpected nodes.
4. Verify `Reference URI` matches the profile value, with no external dereferencing.
5. After `validate()`, consume **only the exact node covered by Reference**, without performing a second ambiguous DOM search.
6. Verify root/namespace, schema, and content semantics.
7. If multiple signatures exist, enforce an explicit policy specifying valid count/placement/signers.

**The lesson's example uses `Reference URI=""` signing the entire document** with a single Signature; an application signing a specific `<Order Id="...">` requires tighter ID and coverage checks.

### 11.2. Blocking External Reference URIs

An XMLDSig with `Reference URI="https://example.test/foo"` can force the verifier to fetch external data if the dereferencer permits it. Secure validation mode blocks many common schemes by policy, yet the app should also enforce a `Reference.getURI()` allowlist and a **restricted `URIDereferencer`** if special requirements exist.

**Never allow unrestricted Internet/file dereferencing** for user-supplied data. For an internal referenced object with a clear ID, use a same-document URI and validate ID uniqueness. For detached references, if genuinely needed by business logic, resolve from an **authenticated/controlled** data source per policy, never letting XML dictate URLs.

### 11.3. A Valid Signature Does Not Mean Valid Business XML

`XMLSignature.validate()` checks cryptographic structure and digests within XMLDSig scope; it does not replace:
- Hardened XSD validation.
- Schema version/issuer verification.
- Business checks on amount/currency/signing rights.
- Request authorization.
- Confirmation of certificate trust/revocation/timestamps.
- Anti-replay/nonce/transaction ID and logging/audit policies.

Always execute **signature verification + node binding + signer authentication + business checks** in the designed order.

## 12. XML Input Parser Hardening Is a Prerequisite Before Verification

XMLDSig resides in `java.xml.crypto`, whereas DOM parsing comes from `java.xml`. If the DOM parser allows external entities/DTDs, the application can suffer XXE **before** `XMLSignatureFactory` begins verification.

For untrusted XML:
- `DocumentBuilderFactory.setNamespaceAware(true)` to locate `ds:Signature` by URI.
- Enable `FEATURE_SECURE_PROCESSING` and disable DOCTYPE unless required by policy.
- Disable external-general/external-parameter entities, XInclude, and restrict `ACCESS_EXTERNAL_DTD`/`ACCESS_EXTERNAL_SCHEMA`.
- **Fail closed** if the parser/provider does not support a required security property/feature.
- Enforce byte/depth/attribute/text/timeout limits before and during parsing; do not use DOM for huge documents without budgets.
- For `TransformerFactory`, lock down `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_STYLESHEET` when processing untrusted sources.
- Never allow XML signature transforms to perform arbitrary network/file re-access.
- Never log payloads or certificate private material on verification failure.

**Do not treat `XMLSignatureFactory` as a complete XML parser input gateway.** JSR 105 accepts an already-parsed DOM and processes References/transforms; risks at the parser, schema, transformation, and business layers must be defended separately.

## 13. Choosing Algorithms by Deployment Context

### 13.1. Internal Systems, Java 17, and RSA-Supporting Partners

Initial recommendation:
- RSA key minimum 2048, often RSA-3072 if appropriate.
- `SignatureMethod.RSA_SHA256`.
- `DigestMethod.SHA256`.
- `CanonicalizationMethod.EXCLUSIVE` if the XML profile permits.
- Same-document `Reference` with checked URI, plus enveloped transform if the signature sits inside the document.
- `secureValidation` enabled, allowlist, and trusted public key/certificate chain.

The advantage is broad XMLDSig/PKI support for RSA-SHA256. If a partner mandates RSA-PSS, choose RSA-PSS and test parameters/URI rather than trying to force RSA-SHA256.

### 13.2. Java 17+ Systems Wanting RSA-PSS

Use `SignatureMethod.RSA_PSS` when all parties agree. JDK 17 supports this constant with default PSS SHA-256/MGF1/Salt32/Trailer1. When signing with an HSM, verify token/provider support for PSS and parameter mapping. Test both the Java verifier and the real receiver to avoid "signs locally yet rejected by gateway."

### 13.3. EC-Supporting Systems

Use ECDSA-SHA256 with P-256 or ECDSA-SHA384 with P-384 per policy. Verify `SignatureValue`/certificate encoding matches XMLDSig properly. Never sign with `java.security.Signature` and Base64-encode a raw DER signature into XML without adhering to XMLDSig encoding.

### 13.4. Java 21+ and Modern Partners

Ed25519 can be considered, but confirm:
- The XMLDSig EdDSA URI is recognized by the peer.
- Certificates/CAs, HSMs, and trust services accept Ed25519.
- Minimum JDK/client is Java 21 for `SignatureMethod.ED25519`.
- Compliance/FIPS modes or national policies do not mandate another algorithm.
- Key rotation/certificate validity and audit evidence are compatible.

**Never force Ed25519 merely because it is "newer."** The right choice satisfies both cryptographic policy **and** interoperability.

### 13.5. Systems Using HMAC

Use `HMAC_SHA256` only when both parties genuinely share a protected secret and third-party verification is not needed. HMAC does not use X.509 public-key trust the same way RSA/ECDSA does. Never assume an HMAC XML Signature carries the same legal evidentiary weight as an asymmetric signature.

### 13.6. Regulated Industry or FIPS Environments

Never write a rule "supported by JDK means FIPS-approved." Acceptance depends on:
- The cryptographic provider/FIPS module and its validated status.
- Key generation/storage and private key protection.
- FIPS operating mode and profile-accepted algorithms/curves/parameters.
- Certificates/issuance/identity procedures and applicable legal policies.
- Guidelines from integrators, industry standards, and signing partners.

When compliance dictates differently from the selection table above, **follow the approved policy** and document exceptions/migration plans if older signatures must still be read.

## 14. Legacy Signed Documents and SHA-1 Migration

If maintaining data with legacy signatures, separate **reading historical documents** from **issuing new signatures**.

Do not:
- Disable `secureValidation` system-wide to let a legacy SHA-1 file pass.
- Re-enable SHA-1 on the allowlist for all new requests.
- Edit `DigestMethod`/`SignatureMethod` in old XML to "upgrade" a signature.
- Discard certificate/time evidence without archival storage.
- Mask the verifier rejecting SHA-1 by reporting "file corrupted."

Do:
1. Inventory legacy signatures, algorithm URIs, document age, and trust evidence.
2. Define a verification policy for historical data per legal mandates and business systems.
3. For content needing ongoing exchange, re-sign using modern algorithms while keeping the old record/audit chain per workflow.
4. Separate configurations between **sign-new** and **verify-archived** only when approved by security review; never weaken the production request path's runtime policy.
5. Record timestamps, signer/certificate/trust status, and provenance; never claim an old signature became a modern signature merely because the file was re-serialized.

Because the Special Note mandates current knowledge, this section only explains **how to avoid obsolete algorithms** and plan migrations; it **does not teach generating XML signatures with SHA-1/MD5**.

## 15. Algorithm Selection and Safe Verification Test Suite

**Test 1 — RSA-SHA256 positive control.** Sign with RSA ≥2048, verify with trusted public key, `validate()` returns true, exact signed object.

**Test 2 — RSA-PSS positive control.** Use `SignatureMethod.RSA_PSS` with agreed parameters; verify against both JDK provider and partner gateway.

**Test 3 — ECDSA-SHA256 positive control.** Use EC P-256, confirm proper XMLDSig encoding and verifier support.

**Test 4 — Ed25519 Java 21+.** Test `SignatureMethod.ED25519` on JDK 21+ and real partner; in Java 17 compile-target production source, never reference this constant.

**Test 5 — Reference digest tampering.** Modify a field inside the signed node; verifier must return false. Do not modify something outside Reference expecting the signature to detect it.

**Test 6 — Wrong public key.** Verify using a public key different from the signer's; verifier must return false. Also test trust anchor/PKI logic separately.

**Test 7 — SHA-1 disallow.** Receive signature metadata requesting `RSA_SHA1` or `DigestMethod.SHA1`; **the application allowlist must reject it** without disabling `secureValidation`.

**Test 8 — Unexpected algorithms.** Swap SignatureMethod, DigestMethod, C14N method, or transforms outside the allowlist; reject before using business results.

**Test 9 — Weak key.** Use RSA-1024 or an out-of-policy EC curve in tests; disallow new signing or acceptance under modern policy even if technically supported by the JDK.

**Test 10 — External URI.** `Reference URI` pointing to `file://`/`http://`; zero file/network I/O, verifier fails closed.

**Test 11 — XPath/XSLT transform.** Reject out-of-profile transforms; never execute arbitrary XML-supplied stylesheets/expressions.

**Test 12 — Signature wrapping.** Two similar business nodes, one signed and one unsigned; even though the cryptographic signature on the signed node is valid, the app must process only the signed node.

**Test 13 — Duplicate IDs.** Two DOM elements sharing `Id` or differing only in case/namespace with colliding IDs; policy must reject rather than relying on an ambiguous finder.

**Test 14 — C14N/namespace differences.** Serialize and reparse documents, vary namespace prefixes under compatible conditions; verify per canonicalization/profile without assuming all XML edits are invariant.

**Test 15 — Comment handling.** With/without comments, using the declared C14N variant; verify behavior when comments fall inside the signed scope.

**Test 16 — Parser XXE.** DOM from hostile XML with DOCTYPE/external entity must be blocked by the parser before XMLDSig verification; never rely solely on `secureValidation`.

**Test 17 — Certificate trust.** `SignatureValue` valid with a key outside the truststore: must fail the authentication/authorization layer.

**Test 18 — Revocation/time.** When required by profile, verify CRL/OCSP, validity/timestamp/time evidence; raw crypto verification is insufficient.

**Test 19 — Runtime provider change.** Upgrading JDK/HSM/XML provider: re-run algorithm URI support, PSS params, security policy, C14N/transforms, and negative tests.

**Test 20 — Resource budgets.** Huge XML, many References/transforms, data URI/out-of-band resources, excessive depth/width: enforce size/count/timeouts; prevent unbounded verifier loading/buffering.

**Test 21 — Key rotation.** Post-rotation, the new signer uses the new key; the verifier selects the trusted key by authenticated issuer/key identifier rather than blindly trusting a new `KeyInfo`.

**Test 22 — Multiple signatures.** Documents with 2+ Signatures must enforce authorized signers and reference coverage; never grab `item(0)` and endorse the entire document.

**Test 23 — HMAC.** If using `HMAC_SHA256`, verify symmetric secret scope/rotation/entropy; never treat it as a public signature with non-repudiation.

**Test 24 — Compliance profile.** Verify partner/certificate/HSM profiles and organization-approved algorithms; JDK "can sign" is not policy permission.

### 15.1. Testing Must Not Stop at verify=true

A standard integration test should assert at least:

```text
(1) Algorithm policy              PASS
(2) Reference + transforms policy PASS
(3) Cryptographic signature       PASS
(4) Trusted key/certificate       PASS
(5) Signed business node identity PASS
(6) Schema/business validation    PASS
=> only then accept the operation
```

With only `(3)`, accepting an XMLDSig validly signed by an attacker would mean letting unauthorized transactions proceed.

## 16. Common Mistakes

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| "SHA-256 is the whole XML signature." | Confuses digest with signature method. | Distinguish DigestMethod, SignatureMethod, C14N, transforms, and Reference. |
| Using `"SHA256withRSA"` as an XMLDSig URI. | Provider fails to recognize or breaks profile. | Use `SignatureMethod.RSA_SHA256`. |
| Seeing `RSA_SHA1` constant and continuing new signing. | Legacy algorithm, blocked by policy. | Do not issue SHA-1/MD5; use strong allowlists. |
| Setting `secureValidation=false` to bypass errors. | Strips XMLDSig security limits. | Keep secureValidation and fix profile/input. |
| RSA 1024 key + SHA-512 is secure. | Key is too weak regardless of strong hash. | RSA ≥2048, often RSA-3072 per policy. |
| Using ECDSA method with RSA key. | Wrong key type/provider error. | Match EC key/curve with ECDSA; RSA key with RSA variants. |
| Putting Ed25519 in `--release 17` code. | XMLDSig constant does not exist on JDK 17. | Use Java 21+ or choose RSA/ECDSA for Java 17. |
| Assuming Ed25519 is always accepted by partners. | Interop and compliance failures. | Check partner/HSM/PKI/policy. |
| Treating HMAC_SHA256 as a public signature with non-repudiation. | Wrong trust model. | Use only for shared-secret MAC use cases. |
| Mixing `RSA_PSS` and `SHA256_RSA_MGF1` arbitrarily. | URI/parameter mismatch. | Choose per agreed XMLDSig profile. |
| Changing CanonicalizationMethod after signing. | SignedInfo bytes change; verify fails. | Keep C14N matching signed profile and allowlist. |
| Omitting enveloped transform when signature sits inside signed XML. | Reference digest can include Signature itself. | Use matching transform, test round-trip. |
| Allowing arbitrary XPath/XSLT transforms. | Security risks and signing unintended data. | Strict transform allowlist; disallow unneeded ones. |
| Trusting any public key in KeyInfo. | Attacker self-signs and validates. | Independent trust chain/pinning. |
| Verify=true then taking any business node. | Signature wrapping/unsigned data attack. | Bind exact signed node identity/ID. |
| Allowing arbitrary external Reference URIs. | File/network access, SSRF, wrong signed content. | Same-document references or controlled dereferencer. |
| Assuming default DOM parser is secure. | XXE occurs prior to XMLDSig verification. | Harden DocumentBuilderFactory and input budgets. |
| Not testing real partners. | Signs locally, rejected by external verifier. | Interop tests for URI, PSS, C14N, certificate chain. |
| "Provider supports" means "FIPS-approved." | False compliance assumption. | Verify module/provider and approved policies. |
| Verifying old documents by editing XML algorithm URIs. | Breaks signature, loses provenance. | Re-sign/archival validation through dedicated workflow. |

## 17. Review Questions

**Q1.** How do `DigestMethod.SHA256` and `SignatureMethod.RSA_SHA256` differ?

**Answer:** `DigestMethod` hashes a Reference's data after transforms. `SignatureMethod` uses the signing key to authenticate canonicalized `SignedInfo`. One never replaces the other.

**Q2.** Does a constant existing in the JDK mean the algorithm is permitted in the application?

**Answer:** No. It also depends on the JCA/XMLDSig provider, keys/parameters, `secureValidation`, interop, and organizational policy.

**Q3.** How does RSA-PSS/SHA-256 differ from RSA-SHA256?

**Answer:** RSA-PSS uses the PSS signature padding scheme with hash/MGF/salt/trailer parameters; XMLDSig RSA-SHA256 describes RSA PKCS#1 v1.5 signature encoding. Both can use SHA-256, yet URIs/encodings and profiles differ.

**Q4.** What default parameters does `SignatureMethod.RSA_PSS` use on JDK 17+?

**Answer:** Per Javadoc: SHA-256, MGF1(SHA-256), 32-byte salt, and trailer field 1 when `null` parameter spec is passed.

**Q5.** Which Java version introduced Ed25519 in the XMLDSig API?

**Answer:** `SignatureMethod.ED25519`/`ED448` in Java 21. For Java 17, use existing XMLDSig algorithms like RSA-SHA256/ECDSA-SHA256/RSA-PSS.

**Q6.** Why should RSA-1024 not be chosen even though a JDK might only block keys smaller than 1024?

**Answer:** Runtime minimum thresholds are not design standards. Applications should enforce stronger policies for new keys, such as RSA ≥2048 or 3072 depending on lifetime.

**Q7.** Does `CanonicalizationMethod.EXCLUSIVE` replace SHA-256?

**Answer:** No. C14N normalizes XML representation; the digest hashes normalized bytes; `SignatureMethod` signs `SignedInfo`.

**Q8.** What does using `Reference URI=""` with an enveloped transform do?

**Answer:** Signs the document per same-document reference rules, removing the `Signature` element itself from the digest to avoid self-reference. The app must still verify target profile/content.

**Q9.** Does `secureValidation` replace certificate trust checks?

**Answer:** No. It limits dangerous algorithms/constructs; an attacker possessing a private key can still create a valid signature for its corresponding public key.

**Q10.** Can a public key embedded in `KeyInfo` be trusted?

**Answer:** Not automatically. `KeyInfo` is attacker-controllable data; trust must be proven via PKI/pinning/independent source.

**Q11.** Does `XMLSignature.validate` returning true guarantee the app is reading the exact signed `<Order>`?

**Answer:** No. You must bind Reference, ID uniqueness, namespace/position, and business object identity to defeat signature wrapping.

**Q12.** Why should XMLDSig XSLT transforms not be enabled on untrusted input?

**Answer:** Transforms can alter digested content, exhaust resources, or access external resources; JDK secure validation also forbids XSLT transforms by default.

**Q13.** Should SHA-1 verification of old documents be allowed by turning off `secureValidation` service-wide?

**Answer:** No. Handle archived signatures in a separate workflow approved by security/compliance, without lowering the production path policy.

**Q14.** Does `DigestMethod.SHA3_256` mean Java 17 supports `SignatureMethod.ECDSA_SHA3_256`?

**Answer:** No. XMLDSig ECDSA-SHA3 constants were added in Java 25; RSA-MGF1 SHA-3 in Java 22. Digest and SignatureMethod follow separate API timelines.

**Q15.** Why does the demo create private/public keys in RAM?

**Answer:** To run standalone without requiring secrets. Production must manage key material per HSM/KMS/keystore policies, rotation, and auditing.

**Q16.** Can `HMAC-SHA256` serve two parties who do not want to share a private signing key?

**Answer:** HMAC is a shared-secret MAC: both parties must know the same secret and both can generate the MAC. If proof from a single distinct signer is needed, choose an asymmetric signature plus appropriate trust.

## 18. Checklist for Algorithm Selection in Real Projects

1. Determine the minimum JDK version: Java 17 has RSA-SHA256/RSA-PSS/ECDSA-SHA256; Ed25519 XMLDSig requires Java 21+.
2. Verify the profiles/policies and algorithms actually accepted by partners/HSM/PKI.
3. Choose a strong `SignatureMethod` with matching key type/size; RSA typically ≥2048, consider 3072; ECDSA P-256/P-384 per policy.
4. Choose `DigestMethod.SHA256`/SHA-384/512 appropriately; do not issue SHA-1/MD5.
5. Choose `CanonicalizationMethod` per profile, checking namespaces/comments.
6. Choose minimal `Transforms`; for enveloped signatures, prevent self-reference.
7. Restrict `Reference URI` and allow only business-valid signed objects.
8. Keep `org.jcp.xml.dsig.secureValidation` enabled/verify JDK security policy; never lower policy because verification fails.
9. Maintain an **application allowlist** for signature/digest/C14N/transforms and cap Reference counts.
10. Harden the DOM parser, bounding XML bytes/depth/entities and external access at the input layer.
11. Never take public keys from `KeyInfo` as trust roots; validate certificate chain/usage/revocation/time per profile.
12. Bind the business node to the verified Reference; check duplicate IDs and signature wrapping.
13. Test signing/verification on the **exact target JDK, provider, HSM, and peer**; for RSA-PSS specifically align URIs/parameters.
14. Test tampering, wrong public keys, unsupported/legacy algorithms, external URIs, unsafe transforms, and weak keys.
15. Never auto-retry by downgrading to SHA-1 or disabling `secureValidation`.
16. Never log private keys, credentials, signed XML with PII, certificate secrets, or unscrubbed raw parser diagnostics.
17. Maintain key rotation, signer identity, and clear audit trails; separate new signatures from archived legacy signatures.
18. Verify interoperability when upgrading JDK/providers/PKI profiles; never assume a `SignatureMethod` constant implies acceptance.
19. Distinguish asymmetric signatures from HMAC: trust models, verifying parties, and evidentiary weight differ.
20. Accept an operation only when **algorithm + reference + cryptographic signature + trusted signer + business data** all PASS.

## 19. Official References and Related Standards

- [Java SE 17 — XML Digital Signature API Overview and Tutorial](https://docs.oracle.com/en/java/javase/17/security/java-xml-digital-signature-api-overview-and-tutorial.html): JSR 105, creating/verifying XMLDSig, secureValidation.
- [Java SE 25 — XML Digital Signature API Overview and Tutorial](https://docs.oracle.com/en/java/javase/25/security/java-xml-digital-signature-api-overview-and-tutorial.html): current policy, restrictions on transforms/algorithms/Reference URIs.
- [Java SE 17 — SignatureMethod](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml.crypto/javax/xml/crypto/dsig/SignatureMethod.html): RSA_SHA256, ECDSA_SHA256, RSA_PSS, and Java 17 XMLDSig URIs.
- [Java SE 25 — SignatureMethod](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml.crypto/javax/xml/crypto/dsig/SignatureMethod.html): ED25519/ED448 from Java 21, SHA3 URIs by version.
- [Java SE 17 — DigestMethod](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml.crypto/javax/xml/crypto/dsig/DigestMethod.html): SHA-256/384/512 and digests.
- [Java SE 17 — XMLSignatureFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignatureFactory.html): newSignatureMethod, newDigestMethod, newSignedInfo, newXMLSignature.
- [Java SE 17 — DOMValidateContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml.crypto/javax/xml/crypto/dsig/dom/DOMValidateContext.html): trusted key, ID registration, and validation context.
- [Java SE 17 — Reference](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml.crypto/javax/xml/crypto/dsig/Reference.html): URI, transforms, digest algorithm.
- [Java SE 17 — CanonicalizationMethod](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml.crypto/javax/xml/crypto/dsig/CanonicalizationMethod.html): XML C14N algorithm URIs.
- [Oracle JDK 25 — Security Properties File](https://docs.oracle.com/en/java/javase/25/security/security-properties-file.html): `jdk.xml.dsig.secureValidationPolicy` and provider configuration.
- [Oracle JDK 25 — JAXP Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html): DOM/XSLT/XSD parser hardening and external resource controls.
- [W3C — XML Signature Syntax and Processing Version 1.1](https://www.w3.org/TR/xmldsig-core1/): XMLDSig Reference, SignedInfo, transforms, algorithms, and validation.
- [OWASP — XML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_Security_Cheat_Sheet.html): verifying XML data safely, XML Signatures, and parser security.
