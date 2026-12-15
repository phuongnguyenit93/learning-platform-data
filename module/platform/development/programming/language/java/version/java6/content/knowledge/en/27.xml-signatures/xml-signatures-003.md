# XML Signatures: Canonicalization, Transforms, and Impact on Signed Data

## Lesson Objectives

**XML Digital Signature (XMLDSig)** uses digital signatures to protect content referenced inside or outside an XML document. It does not simply sign the raw source XML string directly. XML can differ in attribute order, quote style, or empty-element notation while still having the same semantic representation at the XML level. Conversely, a "pretty-print" formatting step can insert whitespace text nodes and invalidate a signature. **Canonicalization (C14N)** and **transforms** are the technical steps that determine which bytes are hashed and signed.

This lesson focuses on three issues:

1. `Reference URI` specifies **exactly which data** is within the protected scope.
2. `Reference Transforms` (such as `enveloped-signature`, exclusive C14N) process the source **in order** before computing `DigestValue`.
3. `SignedInfo/CanonicalizationMethod` normalizes **`SignedInfo` itself** before generating and checking `SignatureValue`; it is **not the same** as canonicalizing every `Reference`.

By the end of the lesson, you will be able to:

- Distinguish a **Reference digest** from a **cryptographic SignatureValue**, and verify both during validation.
- Compare inclusive C14N, Canonical XML 1.1, and exclusive C14N, with/without comments.
- Understand why changing attribute order may not affect the digest, whereas changing signed text, attribute values, whitespace nodes, or child element order can break the digest.
- Explain `Transform.ENVELOPED` when `Signature` resides inside the XML it signs, and the significance of transform order.
- Distinguish modifying **signed data** from modifying parts **outside** the scope of `Reference URI`.
- Know that C14N does not perform Unicode NFC/NFD normalization, does not validate business schemas, and does not protect unsigned elements.
- Use the Java SE 17+ `javax.xml.crypto.dsig` API in the `java.xml.crypto` module to sign/verify using **SHA-256 + RSA-SHA256**.
- Understand XMLDSig secure validation in JDK 17+ and why you must not use SHA-1, accept arbitrary external References/transforms, or disable security to let legacy signatures pass.
- Prevent **XML signature wrapping / wrong-node selection** vulnerabilities using expected Reference URIs, unique IDs, trust policies, and post-verification node binding.
- Run a standalone Java 17+ program with **25 automated checks** executed on OpenJDK 24.

**Special Note:** Apply only knowledge still valid under Java SE 26, W3C XML Signature 1.1, and JDK 17+; do not use legacy practices or weak signature algorithms. The main code is compiled with `javac --release 17` and requires no database, network, or external libraries outside the JDK.

## 1. XML Signature Structure and Component Meanings

A general structure:

```xml
<ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
  <ds:SignedInfo>
    <ds:CanonicalizationMethod Algorithm="..."/>
    <ds:SignatureMethod Algorithm="..."/>
    <ds:Reference URI="#pay-001">
      <ds:Transforms>
        <ds:Transform Algorithm="..."/>
        <ds:Transform Algorithm="..."/>
      </ds:Transforms>
      <ds:DigestMethod Algorithm="..."/>
      <ds:DigestValue>...</ds:DigestValue>
    </ds:Reference>
  </ds:SignedInfo>
  <ds:SignatureValue>...</ds:SignatureValue>
</ds:Signature>
```

This is an **illustrative diagram**, not a verifiable signature. The `...` markers are placeholders in the XML example and must not be used to construct a production document.

| Component | Role | What to remember |
| --- | --- | --- |
| `Signature` | Element containing SignedInfo, SignatureValue, optional KeyInfo | Can sit inside, outside, or wrap the signed data |
| `SignedInfo` | Describes Reference(s), digest(s), signing algorithm, and canonicalization | The canonicalized bytes of SignedInfo are what gets cryptographically signed |
| `CanonicalizationMethod` | C14N algorithm for SignedInfo | Does not automatically canonicalize Reference data |
| `SignatureMethod` | Signing algorithm, e.g., `RSA_SHA256` | Do not confuse with DigestMethod |
| `Reference URI` | Identifies the source to hash | Having a Signature does not mean the entire XML is protected |
| `Transforms` | Chain of transformations on the referenced source | Transform order matters |
| `DigestMethod` | Hashes the transform output, e.g., `SHA256` | Does not require a private key to compute the digest |
| `DigestValue` | Base64 of the digest, part of SignedInfo | Protected indirectly by SignatureValue |
| `SignatureValue` | Signature over SignedInfo after canonicalization | Can be valid even if a Reference digest fails |
| `KeyInfo` | Optional data helping locate the key/certificate | **Does not establish a trusted key on its own** |

### Two Pipelines That Must Not Be Confused

```text
Reference URI="#pay-001"
      |
      v
DEREFERENCE data object
      |
      v
Transform 1: enveloped-signature (excludes self-contained Signature)
      |
      v
Transform 2: Exclusive C14N (node-set -> canonical octets)
      |
      v
Digest SHA-256 -> DigestValue ---------+
                                        |
                                        v
SignedInfo [algorithms, URI, transforms, DigestValue]
      |
      v
SignedInfo CanonicalizationMethod: Exclusive C14N
      |
      v
SignatureMethod: RSA-SHA256 + private key
      |
      v
SignatureValue
```

When checking received XML, the verifier must **(a)** verify the `SignedInfo` signature using a **trusted** public key, and **(b)** dereference/recompute digests for **all References** requiring protection. `XMLSignature.validate(context)` performs core validation. The application still needs trust, authorization, business data binding, and anti-replay steps.

## 2. What Canonicalization Is and Is Not

Canonicalization produces a **more consistent** serialization of an XML node-set for signing or hashing. For example, source XML:

```xml
<item b="2" a="1"></item>
```

and:

```xml
<item a='1' b='2'/>
```

can produce the same canonical representation, provided the parsing/namespace context and algorithm are the same. C14N sorts attributes, normalizes empty element representations, escaped character data, and namespace declarations according to specific rules. Thus, **different raw bytes** do not necessarily mean a **different Reference digest**.

However:

- **C14N is not an XML Schema validator.** It does not verify that Amount is positive, that the invoice is valid, or that the user has permission.
- **C14N is not a Unicode Normalizer.** `é` in `U+00E9` form and `e` + `U+0301` form may look identical but are not automatically converted by C14N into a single Unicode normalization form.
- **C14N does not arbitrarily trim whitespace text nodes.** Inserting `"\n    "` into a signed subtree can break the digest.
- **C14N does not sort child elements** by business key. Changing child order can invalidate the signature.
- **C14N does not ignore all comments.** With-comments/without-comments algorithms and Reference dereferencing rules determine this.
- **C14N does not process the entire XML according to user wishes**; it processes the exact declared node-set and algorithm.
- **C14N does not turn XMLDSig into an identity guarantee.** Key trust and the signed object remain the app's responsibility.

### Attribute Order vs. Attribute Value

XML attribute order generally carries no meaning in the parsed XML data model, so C14N sorts attributes to eliminate lexical differences. Conversely, changing `role="payer"` to `role="payee"` is a **data change** — the digest changes and core validation fails.

### Empty Tags

`<empty/>` and `<empty></empty>` represent the same empty element in XML, so canonicalization removes that lexical difference. However, adding a new `<child/>` into a signed subtree is **adding a node**, not a lexical variation, so it must change the digest.

### Whitespace Is Not Always "Decorative"

Whitespace between child elements can be text nodes in the DOM. A pretty-printer adding indentation before `<Amount>` after signing will produce different bytes upon canonicalization, even if the business data looks identical to a human. Never reformat signed XML without verifying the signing/verification workflow.

## 3. Inclusive C14N, C14N 1.1, and Exclusive C14N

Java SE 26 defines constants in `CanonicalizationMethod`:

```java
CanonicalizationMethod.INCLUSIVE;
CanonicalizationMethod.INCLUSIVE_WITH_COMMENTS;
CanonicalizationMethod.INCLUSIVE_11;
CanonicalizationMethod.INCLUSIVE_11_WITH_COMMENTS;
CanonicalizationMethod.EXCLUSIVE;
CanonicalizationMethod.EXCLUSIVE_WITH_COMMENTS;
```

These are **API constant names**, not a standalone Java program. They are algorithm URIs; do not replace them with invented strings like `"exclusive"`.

### Inclusive C14N 1.0

Inclusive Canonical XML can pull in **namespace context from ancestors** when canonicalizing a subtree. If a signed element is moved from container A to container B with different namespace declarations, the canonical octets may change. This causes interoperability issues when a signed XML fragment traverses multiple SOAP/Envelope contexts.

### Canonical XML 1.1

W3C XML Signature 1.1 recommends **Canonical XML 1.1** when inclusive canonicalization is chosen, to address certain context issues (e.g., involving `xml:id`/`xml:base` per the specification). Choose the profile agreed upon by signer and verifier; do not alter the algorithm of an existing signature.

### Exclusive C14N

Exclusive Canonical XML limits the impact of **unused ancestor namespace declarations**. Given:

```xml
<Envelope xmlns:unused="urn:outside">
  <p:Payment xmlns:p="urn:example:payments" Id="pay-001">
    <p:Amount>1000</p:Amount>
  </p:Payment>
</Envelope>
```

if `Reference` uses exclusive C14N for `Payment` and the `unused` prefix is unused, adding/modifying `xmlns:unused` on an ancestor may **not affect the digest**. The demo tests this case.

**Do not misunderstand:** Exclusive C14N does not remove namespaces actually used to name elements/attributes. If the XML format contains QNames inside **attribute values or text**, the application may need to declare the list of prefixes to preserve via `ExcC14NParameterSpec` (inclusive namespace prefix list) per the profile. The algorithm does not infer that business value automatically.

### With-Comments and Without-Comments

Without-comments variants omit comment nodes within their scope; with-comments variants can retain comments and change the digest if comments change. However, when `Reference URI` is a bare-name fragment `#id`, **the dereference step** also determines the node-set and has specific rules regarding comments. Therefore, merely seeing `WITH_COMMENTS` is not enough to assume every comment in the file is signed.

In this lesson's **specific fixture**, `#pay-001` + enveloped + exclusive without-comments results in adding a comment inside `Payment` **not breaking core validation**. That must not be generalized into "comments are always harmless."

## 4. CanonicalizationMethod in SignedInfo vs. Reference Transform

### 4.1. Canonicalizing SignedInfo

```xml
<ds:SignedInfo>
  <ds:CanonicalizationMethod Algorithm="http://www.w3.org/2001/10/xml-exc-c14n#"/>
  <ds:SignatureMethod Algorithm="http://www.w3.org/2001/04/xmldsig-more#rsa-sha256"/>
  ...
</ds:SignedInfo>
```

`SignedInfo/CanonicalizationMethod` produces the **canonicalized SignedInfo bytes** for the digital signature algorithm. It does **not** automatically turn every Reference's XML into exclusive canonical XML.

### 4.2. C14N as a Separate Reference Transform

```xml
<ds:Reference URI="#pay-001">
  <ds:Transforms>
    <ds:Transform Algorithm="http://www.w3.org/2000/09/xmldsig#enveloped-signature"/>
    <ds:Transform Algorithm="http://www.w3.org/2001/10/xml-exc-c14n#"/>
  </ds:Transforms>
  <ds:DigestMethod Algorithm="http://www.w3.org/2001/04/xmlenc#sha256"/>
  <ds:DigestValue>...</ds:DigestValue>
</ds:Reference>
```

Here, the final C14N in `Transforms` canonicalizes **the data already dereferenced and filtered by the enveloped-signature transform**, and then `DigestMethod` computes SHA-256.

W3C recommends explicitly declaring the transform that converts a node-set to canonical octets when signing, rather than relying on implicit rules. This ensures all parties share the same pipeline, especially when node-sets and octet-streams are processed differently.

### 4.3. Transform Order Matters

```text
Reference URI
    -> dereference XML node-set
    -> enveloped-signature transform
    -> exclusive canonicalization transform
    -> SHA-256 digest
```

Do not swap the order to "simplify": an earlier transform can change the data type or drop nodes that a subsequent transform expects to process. Use only protocol-permitted transformations; never accept arbitrary XPath/XSLT scripts from untrusted data.

## 5. Transform.ENVELOPED: Why Is It Needed?

With an **enveloped signature**, `ds:Signature` sits **inside the signed XML**:

```xml
<p:Payment xmlns:p="urn:example:payments" Id="pay-001">
  <p:Amount>1000</p:Amount>
  <ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
    ...
  </ds:Signature>
</p:Payment>
```

If `ds:SignatureValue` itself were included in the data used to compute the Reference digest, there would be a circular dependency: you would need SignatureValue to know the digest, yet need the digest to generate SignatureValue.

**`Transform.ENVELOPED`** excludes the corresponding signature from the hashed data set per the standard algorithm. It is not a blanket search/delete for every element named `Signature` in the document, but has specific semantics in XMLDSig.

In Java:

```java
Transform enveloped = factory.newTransform(
        Transform.ENVELOPED, (TransformParameterSpec) null);
Transform exclusive = factory.newTransform(
        CanonicalizationMethod.EXCLUSIVE, (TransformParameterSpec) null);
```

This is a snippet requiring a `factory` of type `XMLSignatureFactory` and imports for `TransformParameterSpec` and `CanonicalizationMethod`. The full demo in Section 10 creates a `Reference` with `List.of(enveloped, exclusive)` in the right order.

### Only What Is Signed Is Protected

W3C emphasizes that transformations can **exclude content**. If a signature signs `Payment` but not `Audit`, `Audit` can change while the signature remains valid. This is a scope limitation by design, not a failure of RSA. Therefore, design Reference URIs/Transforms to protect **every field that business logic relies on**.

## 6. Reference URI: Where Does the Signature Scope Lie?

Common References:

| URI | Interpretation | Note |
| --- | --- | --- |
| `"#pay-001"` | Same-document ID reference to element with matching ID | Must register and verify ID uniqueness |
| `""` | Same-document reference to entire XML document per XMLDSig profile | Typically needs enveloped transform if Signature is inside |
| A local/detached object URI | Object outside Signature, depending on resolver | Do not allow uncontrolled URI dereferencing |
| `http:`, `https:`, `file:` | External resource schemes | JDK XMLDSig secure-validation policy restricts/forbids by default; do not open arbitrarily |

`Reference URI="#pay-001"` does not sign the entire `Envelope`, but signs the data object selected by ID and processed by transforms. Modifying a sibling element outside `Payment` can leave the Reference valid.

### ID in DOM Is a Typed Attribute

An XML attribute named `Id` is not necessarily known to the DOM as an **ID attribute** without XML Schema/DTD type information. Java DOM XMLDSig contexts support:

```java
signContext.setIdAttributeNS(payload, null, "Id");
validateContext.setIdAttributeNS(payload, null, "Id");
```

These are **integration snippets**, requiring proper contexts and `payload`. Do not scan all attributes named `Id` and pick the first element. When receiving external XML, verify **unique ID across the document**, correct node type/path per profile, no namespace ambiguity, and sign the exact element processed by business logic.

### A Signature Can Contain Multiple References

`SignedInfo` can contain multiple References. `XMLSignature.validate` is needed for core validation of the entire signature; you cannot validate only the first Reference and conclude all data is valid. Applications should inspect the Reference list, count, expected URIs, and transforms before consuming any sensitive field.

## 7. When SignatureValue Is Valid but Reference Fails

This is the most error-prone scenario:

```text
SignedInfo + SignatureValue are intact
        |
        +-- SignatureValue.validate() == true
        |
        +-- Signed Amount altered 1000 -> 1001
                |
                +-- Reference.validate() == false
                |
                +-- XMLSignature.validate() == false
```

Because `SignatureValue` signs **`SignedInfo`**, not the `Amount` text directly. When `SignedInfo` is unaltered, the cryptographic signature can remain valid; however, the Reference digest recomputed from the modified XML will differ from the signed `DigestValue`.

Conversely, if only the Base64 `SignatureValue` is modified, the Reference data remains intact, so `Reference.validate()` returns true while `SignatureValue.validate()` returns false and core validation returns false.

| Incident | SignatureValue check | Reference digest check | Core |
| --- | --- | --- | --- |
| Original XML unchanged | true | true | true |
| Signed Amount text altered | **true** can occur | **false** | false |
| Signed attribute altered | **true** can occur | **false** | false |
| SignatureValue altered, data unchanged | **false** | **true** | false |
| SignedInfo/algorithm/URI altered | Usually false or validation error | Depends on altered item | Must be rejected |
| Data outside Reference altered | Can be true | Can be true | Can be true |

**Never use `sig.getSignatureValue().validate(context)` alone to accept business data.** Use `sig.validate(context)` and ensure the allowed References correspond to the exact objects the application consumes.

## 8. Which Changes Preserve the Signature and Which Break It?

The table below was tested with a **fixed profile**: `Reference URI="#pay-001"`; transforms `ENVELOPED` then `EXCLUSIVE without-comments`; `SignedInfo` also uses EXCLUSIVE; SHA-256 digest, RSA-SHA256 signature, public key supplied from code.

| After signing | Demo result | Explanation |
| --- | --- | --- |
| Remove and re-add same `role="payer"` attribute | **Core remains true** | Attribute value/canonical representation unchanged |
| Add XML comment inside Payment | **Core remains true** | Comment does not participate in digest in this specific pipeline |
| Add unused `xmlns:unused` on ancestor Envelope | **Core remains true** | Exclusive C14N limits unused ancestor namespaces |
| Change text of `Audit` sibling outside Payment | **Core remains true** | Audit is not covered by Reference |
| Change `Amount` from 1000 to 1001 | **Core false, Reference false** | Signed content changed |
| Change `role="payer"` to `role="payee"` | **Core false** | Signed attribute value changed |
| Add whitespace node `"\n    "` inside Payment | **Core false** | Whitespace text node is part of signed XML content |
| Add child `p:Extra` to Payment | **Core false** | Signed subtree has a new node |
| Add a Payment sibling **outside Reference** | **Core remains true** | Signature protects Payment ID pay-001, not every Payment |
| Alter Base64 `SignatureValue` | **Core false, crypto false, Reference true** | Only the cryptographic signature was altered |

These results **do not** promise that every XML Signature using other algorithms has the same properties. In particular, comments, ancestor namespace contexts, XML Schema default attributes, and external References must be evaluated per profile.

### Canonicalization Does Not Allow Reordering Child Elements

C14N can stabilize attribute order, but it does not reorder children by ID. Swapping `<Amount>` and `<Currency>` inside a signed Payment changes the node sequence and usually alters the canonical bytes.

### Pretty Printing Can Constitute Data Modification

A serializer adding indentation to a signed subtree can create new character nodes. C14N does not distinguish what "a human considers mere whitespace." Do not add newlines/indentation **after signing** unless you have verified the process preserves canonical data.

### Visually Identical Unicode Can Still Differ

If a string changes from composed to decomposed characters despite looking identical, C14N does not automatically invoke `java.text.Normalizer`. If your application requires Unicode normalization, establish the policy **before signing** and avoid arbitrarily normalizing signed bytes afterward.

## 9. Current Java XML Digital Signature API and Algorithms

Modern Java provides JSR 105 in the `java.xml.crypto` module (still documented in Oracle Java SE 26):

```text
javax.xml.crypto.dsig
javax.xml.crypto.dsig.dom
javax.xml.crypto.dsig.spec
javax.xml.crypto.dsig.keyinfo
javax.xml.crypto.dom
```

| Java type | Role |
| --- | --- |
| `XMLSignatureFactory` | Creates Reference, transforms, SignedInfo, signature object |
| `Reference` | URI/transforms/digest data |
| `CanonicalizationMethod` | C14N algorithm URIs |
| `Transform` | Enveloped, base64, XPath/XSLT identifiers, and C14N transforms |
| `DigestMethod` | SHA-256 digest identifier |
| `SignatureMethod` | RSA-SHA256 signature identifier |
| `SignedInfo` | Signed metadata and DigestValues |
| `XMLSignature` | `sign`, `validate`, `SignatureValue` |
| `DOMSignContext` | Private key, Signature insertion point, ID registration |
| `DOMValidateContext` | Public key, Signature location, ID registration, security properties |

### Do Not Use SHA-1 Algorithms for New XML Signatures

JDK 17 enabled **XML Signature secure validation mode by default** and disabled SHA-1 based XML signatures under the secure-validation policy. SHA-1 is no longer a secure digital signature option for new applications. The demo uses:

```java
fac.newDigestMethod(DigestMethod.SHA256, null);
fac.newSignatureMethod(SignatureMethod.RSA_SHA256, null);
```

These snippets require `fac` of type `XMLSignatureFactory`. The demo's 2048-bit RSA key is purely for teaching; real systems must enforce key length policies, key/certificate lifecycles, and algorithm agility.

### XMLDSig Secure Validation

```java
DOMValidateContext context =
        new DOMValidateContext(trustedPublicKey, signatureElement);
context.setProperty("org.jcp.xml.dsig.secureValidation", Boolean.TRUE);
```

This snippet supplies a public key from a **trusted source outside the document**, without deriving trust from an arbitrary `KeyInfo`. On JDK 17+, `secureValidation` is already enabled by default, though setting true on the context makes intent explicit. Oracle notes that the **system property** of the same name can **take precedence over** the context setting; check production configuration.

Default secure mode applies restrictions such as:

- Blocking XSLT transforms in validation policy.
- Limiting the number of References and transforms to reduce DoS risk.
- Disallowing weak signature algorithms such as SHA-1/MD5 per current policy.
- Restricting URI schemes such as `http`, `https`, and `file`.
- Restricting overly short keys, duplicate IDs, and reference loops.

Exact configuration depends on the JDK/security provider and `jdk.xml.dsig.secureValidationPolicy`. **Do not turn off secure validation just to make a signature using an old algorithm "pass."** Resolve this by upgrading the signature standard or via a controlled interop policy.

## 10. Complete Java 17+ Example: Sign, Modify, and Verify

### Test Objectives

The fixture creates an `Envelope` containing `Payment Id="pay-001"` and an `Audit` sibling. `Signature` sits **inside Payment** (enveloped), using `Reference URI="#pay-001"`. The program:

- Generates an RSA keypair **in RAM**, with no keystore/Internet.
- Signs with RSA-SHA256 and SHA-256 digest.
- Canonicalizes `SignedInfo` with `CanonicalizationMethod.EXCLUSIVE`.
- Uses two Reference transforms in proper order: `ENVELOPED` → `EXCLUSIVE`.
- Registers `Id` via `DOMSignContext.setIdAttributeNS` and `DOMValidateContext.setIdAttributeNS`.
- Verifies core, `SignatureValue`, and `Reference` digest independently.
- Tests lexical/context changes, signed/unsigned content edits, and `SignatureValue` tampering.
- Inserts an **unsigned** `Payment` before the signed `Payment` to illustrate wrong-element selection.

No external library or database is needed. The DOM is **constructed in memory**, without parsing untrusted input; security for parsing real XML files is covered separately in Section 13.

### File `XmlSignatureC14nDemo.java`

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.util.List;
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
import javax.xml.crypto.dsig.spec.C14NMethodParameterSpec;
import javax.xml.crypto.dsig.spec.TransformParameterSpec;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.w3c.dom.Element;

public final class XmlSignatureC14nDemo {
    private static final String ENV_NS = "urn:example:envelope";
    private static final String PAY_NS = "urn:example:payments";
    private static final String PAY_ID = "pay-001";

    private record SignedDocument(Document doc, Element root, Element payload,
                                  Element amount, Element audit) {}

    private record Result(boolean coreValid, boolean signatureValueValid,
                          boolean referenceDigestValid, String uri,
                          String canonicalization, String signatureAlgorithm,
                          String digestAlgorithm, List<String> transforms) {}

    private static SignedDocument makeSigned(KeyPair keypair) throws Exception {
        DocumentBuilderFactory dbf = DocumentBuilderFactory.newInstance();
        dbf.setNamespaceAware(true);
        dbf.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        Document doc = dbf.newDocumentBuilder().newDocument();
        Element root = doc.createElementNS(ENV_NS, "e:Envelope");
        root.setAttributeNS(XMLConstants.XMLNS_ATTRIBUTE_NS_URI, "xmlns:e", ENV_NS);
        doc.appendChild(root);

        Element payload = doc.createElementNS(PAY_NS, "p:Payment");
        payload.setAttributeNS(XMLConstants.XMLNS_ATTRIBUTE_NS_URI, "xmlns:p", PAY_NS);
        payload.setAttribute("Id", PAY_ID);
        payload.setIdAttribute("Id", true);
        payload.setAttribute("role", "payer");
        root.appendChild(payload);

        Element amount = doc.createElementNS(PAY_NS, "p:Amount");
        amount.setAttribute("currency", "VND");
        amount.setTextContent("1000");
        payload.appendChild(amount);
        Element note = doc.createElementNS(PAY_NS, "p:Note");
        note.setTextContent("Xin chào & hẹn gặp 🌏");
        payload.appendChild(note);

        Element audit = doc.createElementNS(ENV_NS, "e:Audit");
        audit.setTextContent("unsigned-audit");
        root.appendChild(audit);

        XMLSignatureFactory fac = XMLSignatureFactory.getInstance("DOM");
        Transform enveloped = fac.newTransform(
                Transform.ENVELOPED, (TransformParameterSpec) null);
        Transform exclusive = fac.newTransform(
                CanonicalizationMethod.EXCLUSIVE, (TransformParameterSpec) null);
        Reference ref = fac.newReference("#" + PAY_ID,
                fac.newDigestMethod(DigestMethod.SHA256, null),
                List.of(enveloped, exclusive), null, "ref-payment");
        SignedInfo signedInfo = fac.newSignedInfo(
                fac.newCanonicalizationMethod(
                        CanonicalizationMethod.EXCLUSIVE,
                        (C14NMethodParameterSpec) null),
                fac.newSignatureMethod(SignatureMethod.RSA_SHA256, null),
                List.of(ref));
        XMLSignature sig = fac.newXMLSignature(signedInfo, null);
        DOMSignContext context = new DOMSignContext(keypair.getPrivate(), payload);
        context.setDefaultNamespacePrefix("ds");
        context.setIdAttributeNS(payload, null, "Id");
        sig.sign(context);
        return new SignedDocument(doc, root, payload, amount, audit);
    }

    private static Result verify(SignedDocument signed, KeyPair keypair)
            throws Exception {
        Element signatureElement = (Element) signed.payload()
                .getElementsByTagNameNS(XMLSignature.XMLNS, "Signature").item(0);
        if (signatureElement == null) {
            throw new IllegalStateException("Missing ds:Signature element");
        }
        DOMValidateContext context = new DOMValidateContext(
                keypair.getPublic(), signatureElement);
        context.setProperty("org.jcp.xml.dsig.secureValidation", Boolean.TRUE);
        context.setIdAttributeNS(signed.payload(), null, "Id");
        XMLSignatureFactory fac = XMLSignatureFactory.getInstance("DOM");
        XMLSignature sig = fac.unmarshalXMLSignature(context);
        boolean core = sig.validate(context);
        boolean sigValue = sig.getSignatureValue().validate(context);
        Reference ref = (Reference) sig.getSignedInfo().getReferences().get(0);
        boolean refValue = ref.validate(context);
        List<String> transforms = ref.getTransforms().stream()
                .map(t -> ((Transform) t).getAlgorithm()).toList();
        return new Result(core, sigValue, refValue, ref.getURI(),
                sig.getSignedInfo().getCanonicalizationMethod().getAlgorithm(),
                sig.getSignedInfo().getSignatureMethod().getAlgorithm(),
                ref.getDigestMethod().getAlgorithm(), transforms);
    }

    private static SignedDocument fresh(KeyPair keypair) throws Exception {
        return makeSigned(keypair);
    }

    private static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError(name);
        System.out.println(name + "=true");
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        KeyPair keypair = generator.generateKeyPair();

        SignedDocument original = fresh(keypair);
        Result baseline = verify(original, keypair);
        check("baselineCoreValid", baseline.coreValid());
        check("baselineSignatureValueValid", baseline.signatureValueValid());
        check("baselineReferenceDigestValid", baseline.referenceDigestValid());
        check("referenceOnlyPayment", ("#" + PAY_ID).equals(baseline.uri()));
        check("signedInfoExclusiveC14n",
                CanonicalizationMethod.EXCLUSIVE.equals(baseline.canonicalization()));
        check("signatureRsaSha256",
                SignatureMethod.RSA_SHA256.equals(baseline.signatureAlgorithm()));
        check("referenceSha256",
                DigestMethod.SHA256.equals(baseline.digestAlgorithm()));
        check("referenceEnvelopedThenExclusive",
                baseline.transforms().equals(List.of(
                    Transform.ENVELOPED, CanonicalizationMethod.EXCLUSIVE)));

        SignedDocument sameAttr = fresh(keypair);
        sameAttr.payload().removeAttribute("role");
        sameAttr.payload().setAttribute("role", "payer");
        check("attributeOrderOrReinsertPreserves",
                verify(sameAttr, keypair).coreValid());

        SignedDocument comment = fresh(keypair);
        comment.payload().insertBefore(
                comment.doc().createComment("informational comment"),
                comment.amount());
        check("commentIgnoredByThisReference",
                verify(comment, keypair).coreValid());

        SignedDocument namespace = fresh(keypair);
        namespace.root().setAttributeNS(
                XMLConstants.XMLNS_ATTRIBUTE_NS_URI,
                "xmlns:unused", "urn:example:unused");
        check("unusedAncestorNamespaceIgnored",
                verify(namespace, keypair).coreValid());

        SignedDocument sibling = fresh(keypair);
        sibling.audit().setTextContent("updated-unsigned-audit");
        check("unsignedSiblingCanChange",
                verify(sibling, keypair).coreValid());

        SignedDocument changedText = fresh(keypair);
        changedText.amount().setTextContent("1001");
        Result textResult = verify(changedText, keypair);
        check("signedTextChangeInvalidatesCore",
                !textResult.coreValid());
        check("signedTextChangeFailsReferenceDigest",
                !textResult.referenceDigestValid());
        check("signedTextChangeKeepsSignatureValue",
                textResult.signatureValueValid());

        SignedDocument changedAttribute = fresh(keypair);
        changedAttribute.payload().setAttribute("role", "payee");
        check("signedAttributeValueChangeInvalidates",
                !verify(changedAttribute, keypair).coreValid());

        SignedDocument whitespace = fresh(keypair);
        whitespace.payload().insertBefore(
                whitespace.doc().createTextNode("\n    "),
                whitespace.amount());
        check("signedWhitespaceNodeChangesDigest",
                !verify(whitespace, keypair).coreValid());

        SignedDocument newElement = fresh(keypair);
        Element extra = newElement.doc().createElementNS(PAY_NS, "p:Extra");
        extra.setTextContent("new data");
        newElement.payload().appendChild(extra);
        check("newSignedDescendantInvalidates",
                !verify(newElement, keypair).coreValid());

        SignedDocument wrapping = fresh(keypair);
        Element decoy = wrapping.doc().createElementNS(PAY_NS, "p:Payment");
        decoy.setAttributeNS(XMLConstants.XMLNS_ATTRIBUTE_NS_URI,
                "xmlns:p", PAY_NS);
        decoy.setAttribute("Id", "pay-decoy");
        decoy.setIdAttribute("Id", true);
        Element decoyAmount = wrapping.doc().createElementNS(PAY_NS, "p:Amount");
        decoyAmount.setTextContent("999999");
        decoy.appendChild(decoyAmount);
        wrapping.root().insertBefore(decoy, wrapping.payload());
        check("unsignedDecoyDoesNotBreakCore",
                verify(wrapping, keypair).coreValid());
        check("naiveFirstElementIsDecoy",
                wrapping.root().getElementsByTagNameNS(
                    PAY_NS, "Payment").item(0) == decoy);
        check("signedTargetIsExplicitId",
                wrapping.doc().getElementById(PAY_ID) == wrapping.payload());
        check("signedTargetValueNotDecoy",
                "1000".equals(wrapping.amount().getTextContent())
                && "999999".equals(decoyAmount.getTextContent()));

        SignedDocument changedSignature = fresh(keypair);
        Element dsSignature = (Element) changedSignature.payload()
                .getElementsByTagNameNS(XMLSignature.XMLNS, "Signature").item(0);
        Element dsSignatureValue = (Element) dsSignature
                .getElementsByTagNameNS(XMLSignature.XMLNS, "SignatureValue").item(0);
        String oldValue = dsSignatureValue.getTextContent();
        dsSignatureValue.setTextContent(
                (oldValue.startsWith("A") ? "B" : "A") + oldValue.substring(1));
        Result altered = verify(changedSignature, keypair);
        check("signatureValueTamperInvalidatesCore", !altered.coreValid());
        check("signatureValueTamperFailsCrypto", !altered.signatureValueValid());
        check("signatureValueTamperKeepsReferenceDigest",
                altered.referenceDigestValid());
    }
}
```

### Compile and Run

Create a file `XmlSignatureC14nDemo.java` containing all of the code above, then:

```bash
javac --release 17 XmlSignatureC14nDemo.java
java XmlSignatureC14nDemo
```

The `java.xml.crypto`, `java.xml`, and `java.base` modules are built into the JDK; no Maven, JARs, DB, or network are required. If using `module-info.java`, declare `requires java.xml.crypto;` and `requires java.xml;`. The output does not print key bytes because RSA keys are randomly generated; assertions deterministically verify the results.

### Exact Stdout (OpenJDK 24)

```text
baselineCoreValid=true
baselineSignatureValueValid=true
baselineReferenceDigestValid=true
referenceOnlyPayment=true
signedInfoExclusiveC14n=true
signatureRsaSha256=true
referenceSha256=true
referenceEnvelopedThenExclusive=true
attributeOrderOrReinsertPreserves=true
commentIgnoredByThisReference=true
unusedAncestorNamespaceIgnored=true
unsignedSiblingCanChange=true
signedTextChangeInvalidatesCore=true
signedTextChangeFailsReferenceDigest=true
signedTextChangeKeepsSignatureValue=true
signedAttributeValueChangeInvalidates=true
signedWhitespaceNodeChangesDigest=true
newSignedDescendantInvalidates=true
unsignedDecoyDoesNotBreakCore=true
naiveFirstElementIsDecoy=true
signedTargetIsExplicitId=true
signedTargetValueNotDecoy=true
signatureValueTamperInvalidatesCore=true
signatureValueTamperFailsCrypto=true
signatureValueTamperKeepsReferenceDigest=true
```

**25/25 assertions PASS.** `check` throws `AssertionError` if any condition is false; the `=true` lines are not printed unconditionally. The code was **compiled with `javac --release 17` and executed on Windows OpenJDK 24**, and temporary fixtures were cleaned up.

### Notable Result Groups

| Group | Assertions | What it proves |
| --- | --- | --- |
| Baseline | `baselineCoreValid`, `baselineSignatureValueValid`, `baselineReferenceDigestValid` | Full signature and digest are valid before modification |
| Scope | `referenceOnlyPayment` | URI targets Payment ID pay-001, not the entire Envelope |
| Algorithms | `signedInfoExclusiveC14n`, `signatureRsaSha256`, `referenceSha256`, `referenceEnvelopedThenExclusive` | Both canonicalization points and transform ordering |
| Attribute/comment | `attributeOrderOrReinsertPreserves`, `commentIgnoredByThisReference` | Changes do not alter canonical bytes in this profile |
| Ancestor namespace | `unusedAncestorNamespaceIgnored` | Exclusive C14N is unaffected by unused ancestor prefixes |
| Unsigned sibling | `unsignedSiblingCanChange` | Audit is unsigned |
| Signed content altered | `signedTextChangeInvalidatesCore`, `signedTextChangeFailsReferenceDigest`, `signedTextChangeKeepsSignatureValue` | Reference digest fails while SignatureValue over SignedInfo stays true |
| Signed attribute/whitespace/child | `signedAttributeValueChangeInvalidates`, `signedWhitespaceNodeChangesDigest`, `newSignedDescendantInvalidates` | Changes inside signed subtree cause core failure |
| Decoy / selection | `unsignedDecoyDoesNotBreakCore`, `naiveFirstElementIsDecoy`, `signedTargetIsExplicitId`, `signedTargetValueNotDecoy` | A preceding unsigned Payment can be mistakenly picked by the app |
| SignatureValue altered | `signatureValueTamperInvalidatesCore`, `signatureValueTamperFailsCrypto`, `signatureValueTamperKeepsReferenceDigest` | Crypto fails while Reference digest remains valid |

## 11. XML Signature Wrapping: When Verification Passes but the App Reads the Wrong Node

Model:

```xml
<Envelope>
  <Payment Id="pay-decoy">
    <Amount>999999</Amount>
  </Payment>
  <Payment Id="pay-001">
    <Amount>1000</Amount>
    <Signature>...signs Payment pay-001...</Signature>
  </Payment>
</Envelope>
```

The XML above is merely an **illustrative model**, not an actual signed file. The Reference points to `#pay-001`, so the second `Payment` is signed. Someone then inserts another Payment at the start of Envelope — outside the Reference scope. An application **can still successfully verify** `pay-001`, yet use:

```java
Element first = (Element) doc.getElementsByTagName("Payment").item(0);
```

to read the business Amount. That is an **unsigned decoy**. The flaw is not in RSA, but in the application **trusting data other than the verified data**.

### Practical Defenses

- Define a profile specifying the **exact element QName and location** allowed to be signed.
- Check that `Reference URI` has the expected value and is on the allowlist, not merely that "some valid signature exists."
- Enforce **unique IDs** and reject duplicate IDs or namespace ambiguity.
- Register/resolve IDs per schema; do not use `getElementsByTagName(...).item(0)` in place of the signed node.
- Pass the **exact verified DOM element** as the business input; do not re-select it from another XML representation.
- Limit the number of signed elements, transforms, refs, and competing elements in the schema.
- Verify that the public key/certificate belongs to a **trusted and authorized principal**; never accept an attacker-supplied public key as trusted.
- Implement anti-replay, audience checks, transaction IDs, timestamps, nonces, and business state checks if required by the profile.

### Decoy vs. Duplicate ID

The fixture has **two distinct IDs** (`pay-decoy` and `pay-001`), demonstrating **flawed selection logic** without needing duplicate IDs. Other signature wrapping variants can exploit duplicate IDs, namespace/schema ambiguity, or transform selection. JDK `secureValidation` restricts certain cases, **but does not replace the application's rules for handling the exact signed node**.

## 12. Trust, Authorization, and Limits of a Valid Signature

A cryptographic signature only guarantees that **the data selected by Reference and transforms** has not changed since signing with the corresponding key, **provided you have established key trust**. It does not tell you:

- Whether the key holder is authorized to transfer funds.
- Whether the certificate/key is still valid, revoked, or superseded.
- Whether the message has already been accepted previously (replay).
- Whether the XML conforms to schema/business rules.
- Whether the application is using an element **outside the signature's scope**.
- Whether the document was parsed/normalized according to the agreed profile.

In the demo, the verifier receives `keypair.getPublic()` from a local variable. That **avoids relying on KeyInfo in XML**, but **does not mean this lesson implements PKI/certificate trust chains**. Production requires a trust store and identity/authorization verification policies appropriate for the system.

## 13. Parser Security and Impact on Canonicalization

The fixture uses `DocumentBuilderFactory.newDocumentBuilder().newDocument()` to build a DOM in memory; it **does not** handle untrusted external XML. When receiving signed XML over files/network, you must have a hardened parser.

A **configuration snippet** (not a standalone program):

```java
DocumentBuilderFactory dbf = DocumentBuilderFactory.newInstance();
dbf.setNamespaceAware(true);
dbf.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
dbf.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
dbf.setFeature("http://xml.org/sax/features/external-general-entities", false);
dbf.setFeature("http://xml.org/sax/features/external-parameter-entities", false);
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
dbf.setXIncludeAware(false);
dbf.setExpandEntityReferences(false);
```

Feature strings like `disallow-doctype-decl` can be provider-dependent; if a required hardening property is unsupported, **fail closed** or pick a verified provider. Also add limits for bytes, depth, entity expansions, node counts, memory, timeouts, and HTTP/request budgets per your threat model.

**Two separate security layers:** `DocumentBuilderFactory` protects XML parsing/XXE; `DOMValidateContext` and XMLDSig secure validation protect Reference dereferencing/algorithms/transforms. Both are required, alongside ID checks, business binding, and trust.

### Parser Configuration Can Affect Signatures

DTD/default attributes, entity expansion, whitespace handling, and namespace-aware settings can produce different parsed DOMs. If the signing side and verifying side have different parse profiles, the canonicalized node-set may differ and the digest will fail. Do not use an XML parser with unknown settings and arbitrarily alter/normalize the document after signing.

## 14. Operations: Serialization, Migration, and Testing with Real Providers

### Do Not Pretty-Print After Signing and Expect Every Signature to Hold

A serializer may preserve meaning when sorting attributes while introducing whitespace nodes into the signed subtree. W3C C14N is not meant to strip all such text nodes. When logging/displaying XML, create a **viewing copy**; do not treat it as equivalent to the file needing verification.

### Do Not Alter the Algorithms of an Already Signed Signature

Changing `CanonicalizationMethod`, `Reference URI`, `Transforms`, `DigestMethod`, or `SignatureMethod` in `SignedInfo` **modifies the signed `SignedInfo` itself**. Do not edit it to "match the verifier" and expect the old signature to remain valid; generate a new signature under the approved profile.

### Detached Binary Differs from XML Node-Set

If a Reference points to raw octets/PDFs/images, Canonical XML does not automatically apply. Only explicitly specified transforms (or standard XMLDSig input-type handling rules) determine the hashed bytes. Do not assume a signed binary file will ignore whitespace or normalize Unicode.

### Validation Order with Multiple References

The receiving application must define expected references, expected types/locations, algorithms, and URI policy. Then run core validation, verify all signed data objects, and only then pass business data into the workflow. If a single Reference fails, do not ignore it just because other References pass.

## 15. Common Mistakes

| Anti-pattern | Why dangerous | Fix |
| --- | --- | --- |
| Directly hashing `xmlString.getBytes()` and calling it XMLDSig | Bypasses Reference XML canonicalization semantics | Use proper JSR 105/XMLDSig profile |
| Equating SignedInfo C14N with Reference C14N | Misunderstands source octets being hashed | Separate the two pipelines |
| Forgetting enveloped transform | Can self-reference Signature | Use `Transform.ENVELOPED` for enveloped profiles |
| Changing Reference transform order | Alters digest input data | Keep standard algorithm order |
| Calling only `SignatureValue.validate` | Misses Reference digest mismatches | `XMLSignature.validate` and expected References |
| Assuming every XML sibling is signed | Abuses signature scope | Enforce expected Reference URIs |
| Picking the first node named Payment | May select an unsigned decoy | Use the exact verified node |
| Trusting XML-supplied KeyInfo | Attacker can self-sign | Key trust/PKI policy |
| Disabling secureValidation to use SHA1 | Strips security restrictions | Use modern algorithms/migration |
| Allowing arbitrary remote URI dereferencing | SSRF / local file read | Restrict URI schemes/resolvers |
| Accepting any XPath/XSLT transform | Can filter signed data or cause DoS | Allowlist transforms |
| Assuming comments are always signed | Without-comments profiles may exclude them | Consider URI+algorithm+input node-set |
| Assuming C14N trims all whitespace | Pretty-printing can break digest | Preserve signed subtree |
| Assuming C14N normalizes Unicode | NFC/NFD still yield different bytes | Define normalization before signing |
| Arbitrarily changing namespace URIs or prefixes | May alter canonical representation | Test profile; do not edit signed data |
| Identifying IDs via arbitrary Id strings | Ambiguous resolution/wrapping | Register IDs and enforce uniqueness |
| Using unhardened XML parser | XXE, entity expansion, DoS | Secure parser alongside XMLDSig mode |
| Claiming SHA256 alone gives full security | Ignores trust/key/authorization | Use full protocol security policy |
| Comparing Base64 SignatureValue across fixture runs | Fresh RSA keys are generated | Assert cryptographic validity |
| Testing only self-generated XML, not drivers/providers | C14N/URI behavior may differ | Integration test against target JDK/provider |

## 16. Integration Test Matrix

| Test | What to verify |
| --- | --- |
| Original signature | Core, SignatureValue, and all References are true |
| Attribute value changed | Digest/core false |
| Attribute order/quote lexical change | Canonicalization remains stable if XML semantics match |
| Empty element notation changed | Not treated as a new child |
| Text value changed | Digest/core false |
| New whitespace text node inside signed subtree | Digest/core false per profile |
| XML comment added | Verify per with/without comments + URI semantics |
| Unused ancestor namespace | Exclusive C14N may leave digest unchanged |
| Used prefix/URI changed | Do not arbitrarily change signed QNames |
| Move signed subtree | Inclusive/exclusive behavior matches protocol |
| Unicode NFC/NFD | Do not assume C14N normalizes |
| Signed child element reordered | Digest fails if node order changes |
| Unsigned sibling changed | Do not treat sibling as trusted data |
| Wrong-node decoy | Application processes only the exact signed element |
| Duplicate IDs | Fail closed per schema/uniqueness policy |
| SignatureValue tampered | Crypto/core false |
| DigestValue/SignedInfo tampered | Core false |
| Multiple References, one Reference bad | Core false |
| KeyInfo with unknown key | Do not treat key as trusted |
| Weak SHA1/XML signature | Secure validation rejects per policy |
| External file/HTTP URI | Restriction/allowlist works; no file/network opened |
| XML DTD/XXE | Parser hardening works |
| Replay of valid payload | Application replay policy rejects |
| Expired/untrusted certificate | Trust policy rejects |
| JDK/provider upgrade | Interop tests continue to pass |

**Never assert exact SignatureValue bytes across runs generating new keys.** Meaningful assertions check scope, cryptographic validity, Reference digests, ID resolution, key trust, and business rules.

## 17. Hands-On Exercises

**Exercise 1 — Two pipelines:** Trace the path from `Reference URI` to `DigestValue` and the path from `SignedInfo` through C14N to `SignatureValue`. Explain why the two paths are independent yet linked via `SignedInfo`.

**Exercise 2 — Bad digest:** Change `Amount` from 1000 to 1001; check `Reference` and `SignatureValue` separately. Observe `Reference` returning false while `SignatureValue` can remain true.

**Exercise 3 — Bad SignatureValue:** Alter one character of `SignatureValue` while leaving `Payment` intact; observe crypto false, Reference true.

**Exercise 4 — Comment:** Add a comment inside `Payment`. Explain why it does not cause core failure in the demo's profile, and why this cannot be generalized into a universal comment rule.

**Exercise 5 — Namespace:** Add `xmlns:unused` to `Envelope`. With Exclusive C14N, assert core true in this case; try creating a **new signature** with Inclusive C14N to compare behavior without modifying algorithm metadata on an existing signature.

**Exercise 6 — Whitespace:** Insert a `"\n"` text node into `Payment`. Even if the document remains well-formed, why can the digest still fail?

**Exercise 7 — Unsigned sibling:** Edit `Audit`, then consider whether the protocol needs to sign `Audit` as well. If needed, you must add a Reference/expand scope and generate a new signature.

**Exercise 8 — Wrapping:** Insert an unsigned `Payment` beforehand and verify that the verifier still returns true for `#pay-001`. Update business logic to use the exact element resolved by signed ID rather than picking the first element.

**Exercise 9 — Unicode:** Use a name containing `é` in composed and decomposed forms; compare canonicalization output. Do not normalize after signing without two-party policy agreement.

**Exercise 10 — Security:** Build a test harness verifying that `secureValidation` is not disabled, arbitrary file/http URIs are disallowed, and `KeyInfo` is not trusted merely for containing a public key. Run in an isolated environment without touching sensitive resources.

## 18. Self-Check Questions

**1. What does `CanonicalizationMethod` in `SignedInfo` canonicalize?** `SignedInfo` itself, before signing/verifying `SignatureValue`.

**2. When do Reference transforms run?** After dereferencing, before `DigestMethod`.

**3. Why is the enveloped-signature transform important?** It avoids including a `Signature` located inside the signed data in the digest, which would create a circular dependency.

**4. Is `SignatureValue.validate() == true` enough?** No. You must check Reference digests and the exact target object.

**5. Can C14N ignore attribute order changes?** Yes, within XML semantics and the respective algorithm; it does not ignore attribute value changes.

**6. Is adding whitespace inside a signed subtree safe?** Never assume so. Whitespace text nodes can break the digest.

**7. How do inclusive and exclusive C14N differ?** They differ in how they handle inherited/ancestor namespace context, especially unused namespaces.

**8. Does C14N normalize Unicode NFC/NFD?** No.

**9. Are comments always signed?** No. It depends on URI node selection and the with/without-comments algorithm.

**10. Does `Reference URI="#id"` sign all elements with the same local name?** No. It selects data based on ID resolution and transforms.

**11. Why check ID uniqueness?** To prevent ambiguity/wrapping and avoid using an incorrect ID mapping.

**12. Does a valid signature guarantee the signer is authorized?** No. Key trust and authorization are separate steps.

**13. Should SHA-1 XML signatures be used in new applications?** No; the JDK 17+ secure policy restricts/disables them by default.

**14. Does XMLDSig `secureValidation` automatically fix picking the wrong Payment?** No. Business code must use the exact signed node.

**15. Which demo results show out-of-scope data can change?** `unsignedSiblingCanChange` and `unsignedDecoyDoesNotBreakCore`.

**16. If XML only changes lexically, will the signature always stay valid?** Never guarantee all changes; you must consider the parsed node-set, transform algorithm, namespaces, and whitespace.

**17. How does a signature differ from a data hash?** A hash has no private key trust; `SignatureValue` signs `SignedInfo` and the referenced `DigestValue`s.

**18. Should Base64 SignatureValue strings be compared across two demo runs?** No, new keys are randomly generated; check core verification instead.

## Current Official Sources

- [Oracle Java SE 26 — XML Digital Signature API Overview and Tutorial](https://docs.oracle.com/en/java/javase/26/security/java-xml-digital-signature-api-overview-and-tutorial.html): JSR 105, DOM sign/validate, SignedInfo/Reference pipelines, and secure validation.
- [Oracle Java SE 26 — CanonicalizationMethod](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/CanonicalizationMethod.html): Inclusive/Exclusive C14N and with/without comments.
- [Oracle Java SE 26 — Transform](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/Transform.html): ENVELOPED and transform APIs.
- [Oracle Java SE 26 — XMLSignature](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignature.html): sign, validate, SignatureValue.
- [Oracle Java SE 26 — XMLSignatureFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignatureFactory.html): creating Reference, SignedInfo, Transform, and signature.
- [Oracle Java SE 26 — Reference](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/Reference.html): URI, digest, transforms, and Reference validation.
- [Oracle Java SE 26 — DOMSignContext](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/dom/DOMSignContext.html): private key, signature insertion point, and ID registration.
- [Oracle Java SE 26 — DOMValidateContext](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/dom/DOMValidateContext.html): public key, signature node, and secure validation.
- [Oracle Java SE 26 — DigestMethod](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/DigestMethod.html): SHA-256.
- [Oracle Java SE 26 — SignatureMethod](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/SignatureMethod.html): RSA-SHA256.
- [Oracle JDK 17 Release Notes](https://www.oracle.com/java/technologies/javase/17-relnote-issues.html): secure XMLDSig validation enabled by default, SHA-1 restriction.
- [W3C — XML Signature Syntax and Processing Version 1.1](https://www.w3.org/TR/xmldsig-core/): Reference transforms, canonicalization, SignedInfo, comments, security, and signed-data scope.
- [W3C — Exclusive XML Canonicalization](https://www.w3.org/TR/xml-exc-c14n/): ancestor namespaces and exclusive C14N.
- [W3C — Canonical XML 1.1](https://www.w3.org/TR/xml-c14n11/): inclusive C14N context rules.
- [Oracle Java SE 26 — JAXP Security Guide](https://docs.oracle.com/en/java/javase/26/security/java-api-xml-processing-jaxp-security-guide.html): secure XML parsing and external resource restrictions.

**Remember:** A `Reference URI` specifies **the protected data**; transforms execute **in order** to produce octets for `DigestValue`. Separately, `SignedInfo/CanonicalizationMethod` processes **`SignedInfo`**, after which `SignatureMethod` produces `SignatureValue`. C14N stabilizes some lexical differences, but **does not strip all whitespace, does not normalize Unicode, and does not automatically trust data outside Reference**. Always verify **both crypto and all References**, use a trusted public key, safely register/check IDs, and process the **exact signed node**, never picking another element merely because it shares a name.
