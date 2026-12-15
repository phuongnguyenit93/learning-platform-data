# XML Digital Signature API and XML Data Integrity

## 1. What Problem Does XML Digital Signature Solve?

Suppose a service receives an XML document representing a payment transaction. The document contains `payment` with `Id="pay-42"`, an amount of `100`, and a digital signature. The receiving service needs to know **whether the protected bytes/logical data have been altered since the holder of the private key signed them**, while also verifying the signature against a **trusted public key according to the application's policy**.

Java SE provides the **XML Digital Signature API** (commonly known as *JSR 105*) through the `java.xml.crypto` module and the following packages:

- `javax.xml.crypto.dsig`: creating and validating XML signatures, with `XMLSignatureFactory`, `XMLSignature`, `SignedInfo`, `Reference`, `DigestMethod`, `SignatureMethod`, and `CanonicalizationMethod`.
- `javax.xml.crypto.dsig.dom`: DOM integration via `DOMSignContext` and `DOMValidateContext`.
- `javax.xml.crypto.dsig.spec`: parameter specs for transforms/canonicalization.
- `javax.xml.crypto.dsig.keyinfo`: representing `KeyInfo`, `KeyValue`, `X509Data`, `KeyName`; **does not establish the trust of a key by default**.
- `javax.xml.crypto`: abstractions such as `URIDereferencer`, `URIReferenceException`, `KeySelector`.
- `org.w3c.dom` and `javax.xml.parsers` (`java.xml` module): representing/parsing XML using DOM.

These APIs **are still current**, available in Java 17+ and recent Java SE versions. Legacy or superseded Java XMLDSig libraries are not needed to learn the core concepts; real-world applications may use other providers/libraries if they satisfy security policies and compatibility standards.

Goals of XML digital signatures:

1. **Integrity:** modifying data within the signed scope causes `Reference` digest verification to fail.
2. **Authentication with respect to a key:** `SignatureValue` is only valid for the corresponding public key. **External identity** is only trusted once the application has established a trust anchor and key/certificate verification policy.
3. **Signing scope binding:** `Reference URI` values determine which parts are protected. If the entire document is not signed, parts outside the references can be modified while the signature **still validates**.
4. **Does not provide confidentiality:** signed XML remains **readable** data, not encrypted.
5. **Does not automatically prevent replay:** a party that intercepts a properly signed document can resend it. If replay protection is needed, sign the request ID, nonce/timestamp, and authorization scope as well, and check deduplication/expiration at the application layer.

> Security core: **a cryptographically valid signature does not prove that the application is using the exact XML node that was signed**, or that the signing key belongs to a trusted partner. You must verify cryptography, key trust, reference targets, and business semantics.

## 2. W3C XML Signature Structure

An XML signature uses the namespace `http://www.w3.org/2000/09/xmldsig#`, commonly with the prefix `ds`, though the prefix **is not the identity**: the namespace URI and local name determine the element.

~~~xml
<ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
  <ds:SignedInfo>
    <ds:CanonicalizationMethod Algorithm="..."/>
    <ds:SignatureMethod Algorithm="..."/>
    <ds:Reference URI="#pay-42">
      <ds:Transforms>
        <ds:Transform Algorithm="..."/>
      </ds:Transforms>
      <ds:DigestMethod Algorithm="..."/>
      <ds:DigestValue>...</ds:DigestValue>
    </ds:Reference>
  </ds:SignedInfo>
  <ds:SignatureValue>...</ds:SignatureValue>
</ds:Signature>
~~~

This is a **structural diagram**, not a valid XML Signature ready for verification: the Algorithm URIs, digest/signature values, and key material have been replaced with ellipses.

Components:

| Component | Role |
| --- | --- |
| `Signature` | Container for the entire XML signature |
| `SignedInfo` | The data that is cryptographically signed: canonicalization method, signature algorithm, and references/digests |
| `CanonicalizationMethod` | Normalizes the XML of `SignedInfo` before generating/verifying `SignatureValue` |
| `SignatureMethod` | Asymmetric signature algorithm or MAC according to the profile |
| `Reference URI` | Identifies the resource or XML node-set to protect |
| `Transforms` | Ordered transformations applied before computing the digest (e.g., canonicalization) |
| `DigestMethod` | Hash algorithm for the reference content |
| `DigestValue` | Computed hash of the reference content after transforms |
| `SignatureValue` | Cryptographic signature over the canonicalized form of `SignedInfo` |
| `KeyInfo` | *Optional*: hint for the key/certificate/KeyName; **not a trusted source by default** |
| `Object` | *Optional*: data wrapped inside the signature (enveloping case) |

### 2.1. Two Distinct Verifications

When receiving an XML Signature, **core validation** requires at least two layers:

~~~text
                         XML Signature
                                |
                +---------------+---------------+
                |                               |
                v                               v
       SignedInfo / SignatureValue        Reference(s) / DigestValue
                |                               |
      Canonicalize SignedInfo           Resolve reference URI
                |                               |
      Verify cryptographic signature     Apply allowed transforms
       with trusted public key                   |
                                                v
                                         Digest referenced data
                                                |
                                         Compare DigestValue
                |                               |
                +---------------+---------------+
                                |
                                v
                        Core validation true
~~~

An easy-to-understand case: **changing the amount in the signed XML part**, without modifying `SignedInfo` and `SignatureValue`, can produce:

~~~text
SignatureValue validation: true
Reference digest validation: false
Core XMLSignature.validate: false
~~~

Reason: the signature over `SignedInfo` **has not been altered**; however, the data pointed to by `Reference` has changed, resulting in a digest mismatch. Code that only calls `getSignatureValue().validate(context)` is **insufficient** to confirm XML data integrity!

Another case: keeping the signed data unchanged while replacing the verifying public key with a non-matching key. In that case, the Reference digest can still pass, while SignatureValue validation and core validation fail.

### 2.2. SHA-256 Is a Hash, RSA-SHA256 Is a Signature Algorithm

The two components serve different purposes:

~~~java
DigestMethod.SHA256
SignatureMethod.RSA_SHA256
~~~

- `DigestMethod.SHA256` computes the SHA-256 hash of **each Reference's** data after transforms.
- `SignatureMethod.RSA_SHA256` verifies/generates the **RSA signature over SignedInfo** with SHA-256 according to the specified algorithm.
- `CanonicalizationMethod.EXCLUSIVE` is a canonicalization algorithm, **not a hash** or signature algorithm.

Do not confuse SHA-256 with **principal authentication**. Anyone can compute a new SHA-256 digest; only the holder of the valid private key can generate the corresponding RSA signature over SignedInfo. In production applications, signing keys must be managed securely, and the verifying public key must come from a trust policy.

## 3. Three Signature Layouts: Enveloped, Enveloping, Detached

W3C terminology distinguishes the location of the signed data relative to `Signature`:

| Layout | Relationship between signature and data | Consequence |
| --- | --- | --- |
| **Enveloped** | `Signature` is located **inside** the signed XML part | Typically requires `Transform.ENVELOPED` to exclude the signature itself from the digest |
| **Enveloping** | Data is wrapped in `ds:Object` **inside** `Signature` | Reference typically points to `Object` by ID |
| **Detached** | `Signature` is outside the signed XML part, either in another document or as a sibling | Enveloped transform is not needed if the signature is not inside the referenced subtree |

Enveloped example:

~~~xml
<order xmlns="urn:example:orders" Id="ord-9">
  <amount>100</amount>
  <ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
    ...
  </ds:Signature>
</order>
~~~

This is a structural snippet. If the Reference points to the root `order` while the signature is inside the root, the signature must be excluded from the hashed material so there is no circular dependency of the signature on itself. With Java DSig, that is:

~~~java
fac.newTransform(Transform.ENVELOPED,
        (TransformParameterSpec) null)
~~~

Whereas the main demo will have:

~~~xml
<p:envelope xmlns:p="urn:demo:payment">
  <p:payment Id="pay-42">
    <p:amount>100</p:amount>
  </p:payment>
  <p:note>original</p:note>
  <ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
    ...
  </ds:Signature>
</p:envelope>
~~~

This is a **diagram**, not a valid signature since `Signature` is abbreviated. `Signature` is a sibling next to `payment`, not inside `payment`. Reference `#pay-42` only signs `payment`: this is a **same-document detached signature** with respect to the signed data. Therefore, the demo uses an exclusive C14N transform **without needing an enveloped-signature transform**.

**Do not treat `URI=""` and `URI="#pay-42"` as equivalent.** According to W3C, `URI=""` represents a same-document reference to the document root per the processing model (which may require an enveloped transform if the signature is inside the document); `#pay-42` targets an object with a validly resolved ID.

## 4. Signing and Verification Flow in Java

Signing path:

~~~text
Private key (trusted on the signer side)
        |
        v
XMLSignatureFactory.getInstance("DOM")
        |
        +--> Reference("#pay-42", SHA256, allowed transforms)
        |
        +--> SignedInfo(exclusive C14N, RSA_SHA256, reference)
        |
        +--> DOMSignContext(privateKey, insertionNode)
        |          |
        |          +--> setIdAttributeNS(payment, null, "Id")
        |
        +--> XMLSignature.sign(context)
                   |
                   v
             DOM containing ds:Signature
~~~

Verification path:

~~~text
XML bytes
   |
   v
Hardened namespace-aware DOM parser
   |
   v
Validate expected root/schema/path/ID uniqueness
   |
   v
Select exactly expected ds:Signature
   |
   v
DOMValidateContext(TRUSTED PUBLIC KEY, Signature element)
   |
   +--> secureValidation = true
   +--> register trusted Id
   +--> whitelist reference URI / dereferencer
   |
   v
Unmarshal XMLSignature
   |
   v
Validate allowed SignatureMethod/DigestMethod/Transforms/URI
   |
   v
XMLSignature.validate(context)
   |
   v
Only then consume the exact validated business node
~~~

**Order matters**: Do not arbitrarily select a `//payment` node and pass it directly into business logic before verifying that it is the exact node **protected by the Reference**. Having validation return true on one element while the application uses an attacker-injected element is an **XML Signature Wrapping (XSW)** vulnerability.

## 5. Generating Signing Keys Safely: Demo vs. Production

To keep the exercise self-contained, use the current Java Security API:

~~~java
KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
generator.initialize(3072);
KeyPair pair = generator.generateKeyPair();
~~~

This snippet generates a **key pair for demonstration**, not production key management. 3072-bit RSA with RSA-SHA256 is a modern choice suitable for examples. Real-world profiles may use ECDSA-SHA256, RSA-PSS, or algorithms mandated by the applicable standard suite for the system; **support depends on the JDK/provider and partner interoperability**.

In production:

- Do not generate a new signing key for every request: signatures will be difficult to verify long-term without storing and managing key identifiers.
- Keep private keys in a **KeyStore, KMS, HSM, or approved secrets management mechanism**, rather than embedding them in source code.
- Enforce signing permissions, rotation, auditing, and backups according to operational requirements.
- Use key sizes/algorithms permitted by the security policy. Do not pick MD5/SHA-1 or weak signature algorithms just because of old internet examples.
- Distinguish **signing keys** from **verification keys**: the receiver needs a trusted public key source (configuration, keystore, certificate trust) independent of the unverified content.

### 5.1. Do Not Automatically Trust Any `KeyInfo` Sent with the XML

`KeyInfo` can contain `KeyValue`, `X509Data`, `KeyName`, or a retrieval hint. An attacker can also generate their own key pair, sign an arbitrary document with their private key, and attach their public key in `KeyInfo`. **A signature that validates using the key sent by the attacker does not prove the document was signed by a trusted partner.**

If using X.509:

- Build/verify the trust chain up to a configured trust anchor.
- Verify time validity, key usage, algorithm policy, names/identifiers, and partner bindings.
- Evaluate revocation according to system policy (CRL/OCSP when appropriate).
- Do not fetch arbitrary certificate/key URLs from XML over the network without a controlled policy.
- Bind the trusted public key/certificate to a specific tenant, merchant, role, or partner.

The demo passes a **public key already held by the application** into `DOMValidateContext`. There is no `KeyInfo` in the XML; thus, the example avoids giving the false impression that trust emerges merely from the signature's contents.

## 6. Canonicalization: Why Does XML Need a Normalization Step?

Two XML serialized forms can express equivalent content in certain respects while differing in syntax: attribute ordering, prefixes, escape syntax, newline handling, or namespace declarations. Cryptographic signatures operate on **octets**, so XMLDSig uses **Canonical XML (C14N)** to turn an XML node-set into a deterministic byte sequence according to a specific algorithm.

Algorithms to distinguish:

- **`SignedInfo` canonicalization**: defines how to produce the bytes to sign/verify `SignatureValue`.
- **Reference transforms**: an ordered sequence of transformations on the signed content before hashing; canonicalization may appear here.
- **Enveloped-signature transform**: removes `Signature` itself from the hashed content if the signature is a descendant of the signed subtree.
- **Digest method**: hashes the bytes after transforms.

The demo uses:

~~~java
fac.newCanonicalizationMethod(
        CanonicalizationMethod.EXCLUSIVE,
        (C14NMethodParameterSpec) null)
~~~

for `SignedInfo`, and:

~~~java
fac.newTransform(
        CanonicalizationMethod.EXCLUSIVE,
        (TransformParameterSpec) null)
~~~

in `Reference`. The XML algorithm URI string for exclusive C14N is `http://www.w3.org/2001/10/xml-exc-c14n#`.

**Do not assume every whitespace change is harmless**. Whitespace inside text nodes and whitespace between elements can be preserved by the DOM and become part of the signed data. After signing, pretty-printing that adds indentation to the signed subtree can create new text nodes → digest mismatch.

### 6.1. Exclusive C14N Does Not Resolve All XML Differences

Exclusive C14N is often useful when signing a subtree that may be placed in multiple namespace contexts, as it limits certain unrelated namespace declarations. However, it **does not guarantee** that two documents using different prefixes, different text, or different structures will produce the same digest. Canonicalization is not XML Schema validation and does not automatically distinguish valid business fields.

You must choose the C14N algorithm according to the partner protocol; do not switch from inclusive to exclusive after signing. The signature declares the canonicalization algorithm/mode in `SignedInfo`, but **the receiver still needs a policy whitelist** rather than blindly accepting any algorithm requested by an untrusted document.

## 7. Reference URI: What Part Was Signed?

`Reference URI="#pay-42"` means the dereferencer looks for **an object with a recognized ID of `pay-42`** in the document. In a DOM without XML Schema validation, a literal attribute `Id="pay-42"` **is not automatically treated as an ID type by the DOM**.

On the Java DSig DOM API, the application can register it:

~~~java
signContext.setIdAttributeNS(payment, null, "Id");
validateContext.setIdAttributeNS(payment, null, "Id");
~~~

The two lines above are **snippets in two different contexts**; `payment` is the selected and checked `Element`, and `Id` is a non-namespaced attribute. When a parser uses a schema that reliably identifies ID attributes, the mechanism may differ; however, **do not rely on an arbitrary `"Id"` string name** and let the implementation pick the first matching node.

### 7.1. Why Are Duplicate IDs Dangerous?

Suppose an attacker injects:

~~~xml
<envelope>
  <payment Id="pay-42"><amount>999</amount></payment>
  <wrapper>
    <payment Id="pay-42"><amount>100</amount></payment>
  </wrapper>
  <Signature>...</Signature>
</envelope>
~~~

This is an **attack diagram**, not a complete XMLDSig. A validator might dereference `#pay-42` to one node, while the business code uses the other `payment` node. If the policy does not check structure/IDs, the signature could be validated for **a piece of data other than the one being processed**.

To mitigate XSW risk:

1. Only accept the **root element, namespace, and schema/path** defined for the message type.
2. Only **one** business element is permitted at the expected location.
3. The Reference ID must be **unique** according to the ID rules of the entire vocabulary; check for duplicate IDs including namespaced ID attributes if the schema allows them.
4. **Register the exact node** as the ID in `DOMValidateContext`.
5. Whitelist `Reference URI`, reference count, algorithms, and transforms.
6. Select the single `ds:Signature` at the policy-permitted location; do not arbitrarily take the first signature from `getElementsByTagNameNS` without checking.
7. Only consume **the exact verified node** and validated data; do not reparse or select another node after verification without binding it to the reference.
8. If the protocol allows multiple signatures/references, rules for selecting signatures and signed material must be explicit, with corresponding anti-wrapping tests.

The demo checks for **exactly one** `payment` direct child of root, **exactly one** `Signature` direct child, and **exactly one** literal `Id` attribute matching `pay-42` in the DOM, then registers that exact node as the ID. This is a **demo-schema-scoped guard**, not a replacement for XML Schema validation or general XSW defense across multiple ID attribute vocabularies like `xml:id` and `wsu:Id`.

### 7.2. External References and SSRF

W3C XMLDSig allows a Reference to point to external or same-document data. However, externally received XML could contain:

~~~xml
<ds:Reference URI="https://example.invalid/private-resource.xml"/>
~~~

If the application/driver dereferences arbitrarily, there is risk of **SSRF, local file reading, large resource downloads, redirect attacks**, and nondeterministic validation.

The demo **allows only exact** `#pay-42` and uses a `URIDereferencer` to reject other URIs:

~~~java
var delegate = factory.getURIDereferencer();
context.setURIDereferencer((reference, cryptoContext) -> {
    if (!"#pay-42".equals(reference.getURI())) {
        throw new URIReferenceException(
                "URI outside trusted local ID");
    }
    return delegate.dereference(reference, cryptoContext);
});
~~~

This is a snippet from the verification method; place the policy *before* unmarshal/validate. Also check `Reference.getURI()` after unmarshalling. In production, **do not automatically relax the policy** to URLs from `KeyInfo`/Reference declared in XML unless there is a business requirement and a sandboxed/allowlisted fetch mechanism.

## 8. Java XML Digital Signature Secure Validation

Current Oracle Java SE includes an **XML Signature secure validation mode**; Java SE 26 documentation describes this mode as **enabled by default**. The demo still sets it explicitly:

~~~java
context.setProperty(
        "org.jcp.xml.dsig.secureValidation",
        Boolean.TRUE);
~~~

Policies can restrict risky constructs such as:

- Disallowing certain XSLT transforms.
- Limiting the number of `Reference` elements and transforms.
- Prohibiting algorithms deemed weak (e.g., certain MD5-based algorithms).
- Disallowing certain external reference URI schemes such as `http`, `https`, `file`.
- Controlling duplicate references/IDs in cases recognized by the provider.
- Enforcing minimum key sizes or blocking weak cryptographic configurations.

Specific limits and policies **depend on the JDK, security properties, and provider**. For Oracle/OpenJDK, the `jdk.xml.dsig.secureValidationPolicy` property adjusts certain restrictions. **Do not disable secure validation to let an old, weak document pass**, especially on untrusted input.

This mode **is not enough to address trust policy, XSW, business-level replay/authorization, XML Schema validation, or XML parser XXE**. It is **one layer** in defense-in-depth.

## 9. DOM Parser Must Be Secured Before Signature Verification

When receiving XML bytes from outside, they must be parsed into a DOM to use the DOM-based `XMLSignatureFactory`. **The parser runs before the signature is verified**, so an attacker can attack at the parse stage via DTDs, external entities, entity expansion, or oversized input.

Conservative parser creation pattern:

~~~java
DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
f.setNamespaceAware(true);
f.setXIncludeAware(false);
f.setExpandEntityReferences(false);
f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
f.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true);
f.setFeature(
        "http://xml.org/sax/features/external-general-entities",
        false);
f.setFeature(
        "http://xml.org/sax/features/external-parameter-entities",
        false);
f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

This is a snippet; you must import `javax.xml.XMLConstants` and `javax.xml.parsers.DocumentBuilderFactory`. Parser implementation feature URIs may not be supported by every provider. If a security-critical setting is unsupported, **fail closed** rather than silently continuing to parse untrusted data.

In addition to the flags:

- **Limit input size** before parsing, e.g., to a business-appropriate MB limit.
- Limit element depth, attribute count, reference/transform counts, and canonicalization volume.
- Set timeouts/cancellation for streams read from the network.
- Do not log full signed XML when it contains secrets/PII.
- Validate message type/schema/required business elements, especially namespaces and locations of signed nodes.
- For partner XMLDSig, verify algorithms, key trust, certificate policy, and replay/expiry even when core validation is true.

### 9.1. DOM Does Not Mean End-to-End Streaming

DOM must hold the document structure in memory; an XML signature with many references/transforms can consume significant CPU/memory. StAX is suited for event stream processing, but **the DOM `XMLSignatureFactory` API does not become streaming just because the initial input is an InputStream**. For large XMLs requiring streaming signatures, carefully evaluate the implementation/library/protocol, resource limits, and compatibility testing.

## 10. Standalone Java 17+ Program: Signing a Payment and Detecting Data Tampering

### 10.1. Objectives and Safety Scope

The program `XmlSignatureIntegrityDemo.java`:

1. Creates a namespace-aware DOM with root `{urn:demo:payment}envelope`.
2. Adds a `payment Id="pay-42"` element containing `amount=100`, and a `note` **not within the signed scope**.
3. Generates a 3072-bit RSA key pair **for demo only**.
4. Creates `Reference URI="#pay-42"` with SHA-256 and exclusive C14N.
5. Creates `SignedInfo` using exclusive C14N and RSA-SHA256.
6. Uses `DOMSignContext(privateKey, root)` to insert `ds:Signature` alongside `payment`.
7. Serializes the XML to bytes and reparses it with a safe parser, verifying with a **public key provided by trusted code**.
8. Changes the unsigned note and verifies the signature still passes, demonstrating signing scope.
9. Modifies `amount` in the signed payment, verifying that core validation is false and reference digest is false, while `SignatureValue` remains true.
10. Verifies with an incorrect public key, yielding false.
11. Introduces a duplicate `Id` and an external URI, confirming the policy guard blocks them before consumer use.
12. Prints the exact algorithms and ID so learners understand the configuration.

**Limitations:** The program does not read from the network, does not use X.509 certificates, does not execute a payment system, and does not prove a certificate chain. It only illustrates cryptographic integrity, signed scope, and a **schema-specific validation policy**.

### 10.2. Full Source `XmlSignatureIntegrityDemo.java`

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.util.List;
import javax.xml.XMLConstants;
import javax.xml.crypto.URIReferenceException;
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
import javax.xml.transform.OutputKeys;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamResult;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;

public final class XmlSignatureIntegrityDemo {
    private static final String NS = "urn:demo:payment";
    private static final String ID = "pay-42";
    private static final String URI = "#" + ID;

    private static DocumentBuilderFactory safeParserFactory()
            throws Exception {
        DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(true);
        f.setXIncludeAware(false);
        f.setExpandEntityReferences(false);
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true);
        f.setFeature(
                "http://xml.org/sax/features/external-general-entities",
                false);
        f.setFeature(
                "http://xml.org/sax/features/external-parameter-entities",
                false);
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        return f;
    }

    private static Document newDocument() throws Exception {
        Document doc =
                safeParserFactory().newDocumentBuilder().newDocument();
        Element root = doc.createElementNS(NS, "p:envelope");
        root.setAttributeNS(XMLConstants.XMLNS_ATTRIBUTE_NS_URI,
                "xmlns:p", NS);
        doc.appendChild(root);

        Element payment = doc.createElementNS(NS, "p:payment");
        payment.setAttribute("Id", ID);
        Element amount = doc.createElementNS(NS, "p:amount");
        amount.setTextContent("100");
        payment.appendChild(amount);
        root.appendChild(payment);

        Element note = doc.createElementNS(NS, "p:note");
        note.setTextContent("original");
        root.appendChild(note);
        return doc;
    }

    private static byte[] serialize(Document doc) throws Exception {
        TransformerFactory factory = TransformerFactory.newInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
        Transformer t = factory.newTransformer();
        t.setOutputProperty(OutputKeys.OMIT_XML_DECLARATION, "no");
        t.setOutputProperty(OutputKeys.INDENT, "no");
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        t.transform(new DOMSource(doc), new StreamResult(output));
        return output.toByteArray();
    }

    private static Document parse(byte[] bytes) throws Exception {
        return safeParserFactory().newDocumentBuilder().parse(
                new ByteArrayInputStream(bytes));
    }

    private static Element requiredOne(Document doc, String localName) {
        NodeList nodes = doc.getElementsByTagNameNS(NS, localName);
        if (nodes.getLength() != 1) {
            throw new SecurityException(
                    "Expected exactly one " + localName);
        }
        Element element = (Element) nodes.item(0);
        if (element.getParentNode() != doc.getDocumentElement()) {
            throw new SecurityException(
                    localName + " must be a root child");
        }
        return element;
    }

    private static Element requiredSignature(Document doc) {
        NodeList signatures = doc.getElementsByTagNameNS(
                XMLSignature.XMLNS, "Signature");
        if (signatures.getLength() != 1) {
            throw new SecurityException(
                    "Expected exactly one Signature");
        }
        Element signature = (Element) signatures.item(0);
        if (signature.getParentNode() != doc.getDocumentElement()) {
            throw new SecurityException(
                    "Signature must be a root child");
        }
        return signature;
    }

    private static Element trustedPayment(Document doc) {
        Element payment = requiredOne(doc, "payment");
        if (!ID.equals(payment.getAttribute("Id"))) {
            throw new SecurityException("Unexpected payment Id");
        }

        int count = 0;
        NodeList elements = doc.getElementsByTagName("*");
        for (int i = 0; i < elements.getLength(); i++) {
            Element element = (Element) elements.item(i);
            if (element.hasAttribute("Id")
                    && ID.equals(element.getAttribute("Id"))) {
                count++;
                if (element != payment) {
                    throw new SecurityException(
                            "Duplicate payment Id");
                }
            }
        }
        if (count != 1) {
            throw new SecurityException(
                    "Payment Id is not unique");
        }
        return payment;
    }

    private static void sign(Document doc, KeyPair pair)
            throws Exception {
        XMLSignatureFactory f =
                XMLSignatureFactory.getInstance("DOM");
        Element payment = trustedPayment(doc);

        Reference reference = f.newReference(
                URI,
                f.newDigestMethod(DigestMethod.SHA256, null),
                List.of(f.newTransform(
                        CanonicalizationMethod.EXCLUSIVE,
                        (TransformParameterSpec) null)),
                null, null);

        SignedInfo signed = f.newSignedInfo(
                f.newCanonicalizationMethod(
                        CanonicalizationMethod.EXCLUSIVE,
                        (C14NMethodParameterSpec) null),
                f.newSignatureMethod(SignatureMethod.RSA_SHA256, null),
                List.of(reference));

        DOMSignContext context = new DOMSignContext(
                pair.getPrivate(), doc.getDocumentElement());
        context.setDefaultNamespacePrefix("ds");
        context.setIdAttributeNS(payment, null, "Id");
        f.newXMLSignature(signed, null).sign(context);
    }

    record Verification(boolean core, boolean signatureValue,
                        boolean referenceDigest) {}

    private static Verification verify(
            Document doc, PublicKey trustedKey)
            throws Exception {
        if (!NS.equals(doc.getDocumentElement().getNamespaceURI())
                || !"envelope".equals(
                        doc.getDocumentElement().getLocalName())) {
            throw new SecurityException("Unexpected root element");
        }

        Element payment = trustedPayment(doc);
        Element signatureNode = requiredSignature(doc);
        XMLSignatureFactory f =
                XMLSignatureFactory.getInstance("DOM");

        DOMValidateContext context = new DOMValidateContext(
                trustedKey, signatureNode);
        context.setProperty(
                "org.jcp.xml.dsig.secureValidation", Boolean.TRUE);
        context.setIdAttributeNS(payment, null, "Id");

        var delegate = f.getURIDereferencer();
        context.setURIDereferencer((ref, cryptoContext) -> {
            if (!URI.equals(ref.getURI())) {
                throw new URIReferenceException(
                        "URI outside trusted local ID");
            }
            return delegate.dereference(ref, cryptoContext);
        });

        XMLSignature sig = f.unmarshalXMLSignature(context);
        List<?> references = sig.getSignedInfo().getReferences();
        if (references.size() != 1) {
            throw new SecurityException(
                    "Unexpected reference count");
        }

        Reference reference = (Reference) references.get(0);
        if (!URI.equals(reference.getURI())) {
            throw new SecurityException(
                    "External or unexpected URI");
        }
        if (!DigestMethod.SHA256.equals(
                    reference.getDigestMethod().getAlgorithm())
                || !SignatureMethod.RSA_SHA256.equals(
                    sig.getSignedInfo().getSignatureMethod()
                            .getAlgorithm())
                || !CanonicalizationMethod.EXCLUSIVE.equals(
                    sig.getSignedInfo().getCanonicalizationMethod()
                            .getAlgorithm())
                || reference.getTransforms().size() != 1
                || !CanonicalizationMethod.EXCLUSIVE.equals(
                    ((Transform) reference.getTransforms().get(0))
                            .getAlgorithm())) {
            throw new SecurityException(
                    "Unexpected XML signature policy");
        }

        boolean core = sig.validate(context);
        boolean signatureValue =
                sig.getSignatureValue().validate(context);
        boolean digest = reference.validate(context);
        return new Verification(core, signatureValue, digest);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072);
        KeyPair pair = generator.generateKeyPair();

        Document unsigned = newDocument();
        sign(unsigned, pair);
        byte[] signedBytes = serialize(unsigned);

        Verification original =
                verify(parse(signedBytes), pair.getPublic());
        System.out.println("Signed document validates: "
                + original.core());

        Document unsignedEdit = parse(signedBytes);
        requiredOne(unsignedEdit, "note").setTextContent("changed");
        System.out.println("Unsigned note changed, validates: "
                + verify(unsignedEdit, pair.getPublic()).core());

        Document signedEdit = parse(signedBytes);
        Element amount = (Element) requiredOne(
                signedEdit, "payment").getElementsByTagNameNS(
                NS, "amount").item(0);
        amount.setTextContent("999");
        Verification changed =
                verify(signedEdit, pair.getPublic());
        System.out.println("Signed amount changed, validates: "
                + changed.core());
        System.out.println("Signed amount digest validates: "
                + changed.referenceDigest());
        System.out.println(
                "SignatureValue still validates on payload edit: "
                + changed.signatureValue());

        KeyPair another = generator.generateKeyPair();
        System.out.println("Wrong trusted public key validates: "
                + verify(parse(signedBytes), another.getPublic()).core());

        Document duplicate = parse(signedBytes);
        Element extra =
                duplicate.createElementNS(NS, "p:other");
        extra.setAttribute("Id", ID);
        duplicate.getDocumentElement().appendChild(extra);
        try {
            verify(duplicate, pair.getPublic());
            throw new AssertionError(
                    "Duplicate Id should be rejected");
        } catch (SecurityException expected) {
            System.out.println("Duplicate Id rejected: true");
        }

        Document differentReference = parse(signedBytes);
        Node referenceNode =
                differentReference.getElementsByTagNameNS(
                        XMLSignature.XMLNS, "Reference").item(0);
        ((Element) referenceNode).setAttribute(
                "URI", "https://example.invalid/external.xml");
        try {
            verify(differentReference, pair.getPublic());
            throw new AssertionError(
                    "External URI should be rejected");
        } catch (SecurityException expected) {
            System.out.println("External URI rejected: true");
        }

        System.out.println("Referenced element Id: " + ID);
        System.out.println(
                "Digest algorithm: " + DigestMethod.SHA256);
        System.out.println(
                "Signature algorithm: " + SignatureMethod.RSA_SHA256);
        System.out.println(
                "Demo keys only; no certificate trust claim: true");
    }
}
~~~

### 10.3. Compile and Run

Save the source as `XmlSignatureIntegrityDemo.java` matching the public class name. In the directory containing the file:

~~~sh
javac --release 17 XmlSignatureIntegrityDemo.java
java XmlSignatureIntegrityDemo
~~~

Uses only current Java SE APIs (`java.xml.crypto` and `java.xml` modules). No Maven/Gradle, database, or cert files needed. The KeyPair is generated ephemerally at runtime for testing only.

**Exact stdout**, compiled with `javac --release 17` on JDK 24 and run successfully:

~~~text
Signed document validates: true
Unsigned note changed, validates: true
Signed amount changed, validates: false
Signed amount digest validates: false
SignatureValue still validates on payload edit: true
Wrong trusted public key validates: false
Duplicate Id rejected: true
External URI rejected: true
Referenced element Id: pay-42
Digest algorithm: http://www.w3.org/2001/04/xmlenc#sha256
Signature algorithm: http://www.w3.org/2001/04/xmldsig-more#rsa-sha256
Demo keys only; no certificate trust claim: true
~~~

These lines are the output of the **self-contained program**, independent of the random bytes of the RSA pair in text form. The signature generated on each run has different bytes, but the expected true/false conditions remain consistent as long as the provider supports the algorithms.

### 10.4. Explaining Why Changing `note` Still Keeps the Signature Valid

The Reference only protects `<p:payment Id="pay-42">...</p:payment>`. `<p:note>` is a sibling **outside the reference**. When changing the note text from `original` to `changed`:

- The XML document changes.
- However, the **canonicalized bytes of the referenced payment** do not change.
- `Reference DigestValue` remains valid.
- `SignedInfo` and `SignatureValue` remain unchanged.
- `XMLSignature.validate(...)` returns true.

That is **not a bug** in XMLDSig: the signing scope is explicitly designed. However, **it is an application security bug** if the service trusts that all information in the document (including note, deadline, payer account, destination) is authenticated simply because one Reference is valid.

**Rule:** every business field that affects decisions must **be within the signed references**, or have another verified protection mechanism; do not feed unsigned data into authorization/payment calculations.

### 10.5. Explaining Why Changing `amount` Makes Core Validation False

After changing the amount from `100` to `999` inside the exact signed payment:

- Ref URI `#pay-42` still points to payment.
- Canonicalization of payment yields different bytes.
- The SHA-256 digest differs from the signed `DigestValue`.
- Reference validation is false.
- `SignatureValue` over `SignedInfo` remains true, because `SignedInfo` was not modified.
- Core validation (`XMLSignature.validate`) is false.

This proves **you cannot check only SignatureValue**; you must use core validation and ensure the references are correct.

### 10.6. Explaining `Wrong trusted public key validates: false`

The demo creates a second RSA pair and uses the new public key to verify the signature created with the first private key. Because the keys do not match, `SignatureValue` verification fails. This illustrates why the verifying key must come from a **trusted source**.

However, returning false with a random key **is no substitute for certificate path validation**. The demo does not issue or verify real X.509 certificates.

### 10.7. Why Were Duplicate ID and External URI Rejected?

- The demo adds another element with the same literal `Id="pay-42"`. The `trustedPayment` method detects the duplicate and throws `SecurityException`. The guard blocks it even before performing digest comparisons.
- The demo changes `Reference URI` to an external HTTPS URL. The `verify` method checks whether the reference URI is exact `#pay-42` and rejects it. The `URIDereferencer` policy also prevents out-of-scope dereferencing if invoked during validation.
- These are not complete XSW exploit examples; they illustrate **input shape and reference policy** checks.

### 10.8. Why Serialize and Then Reparse?

Signing and verifying on the same DOM object can mask certain canonicalization or ID setup bugs. The program calls `serialize(Document)` then `parse(byte[])` before verifying to simulate the send/receive boundary and require the receiver to **re-register the ID** via `DOMValidateContext.setIdAttributeNS`.

Do not use `transformer.setOutputProperty(OutputKeys.INDENT,"yes")` on the signed region after signature creation if it introduces whitespace nodes. The Javadoc does not guarantee that all forms of pretty-printing preserve the signed digest.

## 11. Signing/Verifying Pattern in Real Systems

### 11.1. Signer Side

~~~text
Validate outgoing data/schema
        |
        v
Build stable namespace-aware DOM
        |
        v
Resolve exact business element and unique ID
        |
        v
Obtain authorized private key from keystore/HSM/KMS
        |
        v
Construct expected references + canonicalization + algorithms
        |
        v
DOMSignContext + XMLSignature.sign(...)
        |
        v
Serialize without changing signed content
        |
        v
Deliver XML + key identifier/certificate profile as required
~~~

Avoid issuing signatures if input data has not passed validation or if required fields are not covered by a reference. Ensure the **tenant, operation, amount, destination, request ID, and expiry** are properly signed per the message contract. If sending multiple references, test that **all** are properly scoped and no reference is outside the whitelist.

### 11.2. Receiver Side

~~~text
Receive bounded-size XML bytes
        |
        v
Parse with XXE-disabled, namespace-aware DOM
        |
        v
Check expected root/message type/schema and signature placement
        |
        v
Resolve expected business element(s), unique ID(s)
        |
        v
Select trusted verification key for sender/tenant/role
        |
        v
DOMValidateContext(...), secureValidation=true
        |
        v
Restrict references, transforms, algorithms, dereferencer
        |
        v
XMLSignature.validate(context)
        |
        v
Verify business fields are from the same protected node(s)
        |
        v
Check expiry, nonce/request ID, duplicate/replay, authorization
        |
        v
Execute business operation idempotently
~~~

**Fail closed** if a reference does not match the expected target, if there are multiple signatures/IDs not conforming to the profile, if namespaces mismatch, or if the certificate is no longer trusted. Do not "try several signatures one by one until one validates true" and then use whatever payment node the application happens to find.

### 11.3. Multiple References or Multiple Signatures

W3C XMLDSig allows multiple References in `SignedInfo` and multiple signatures in a document. If a real protocol uses multiple refs, the policy should declare the **exact set of Reference URIs** along with the role of each signed part. Every Reference must have its digest verified, and the policy must bind the exact data processed by the code.

The demo intentionally accepts only **one** reference `#pay-42` and **one** signature to keep the invariant simple. Do not hardcode this policy for SOAP/WS-Security or multi-signature documents if those are valid protocols; replace it with the corresponding schema/profile policy and tests.

## 12. XML Signature Wrapping: A Valid Signature Can Still Be Abused

A classic XSW pattern:

1. The attacker keeps a validly signed subtree intact so the validator still sees a matching digest.
2. The attacker inserts or relocates a new subtree with malicious data at the position where business code reads.
3. The validator verifies the old subtree; business code reads the new subtree (e.g., `document.getElementsByTagName("payment").item(0)`).
4. The system executes business logic on **data that was never signed**.

Mitigate the risk with:

- A strict XML schema specifying element positions, counts, and namespaces.
- ID uniqueness (including custom IDs, namespaced IDs, typed IDs), rejecting duplicates or ambiguous matches.
- Explicit reference resolution and an algorithm/transform/URI whitelist.
- Binding the final business object to the **exact DOM Element protected by the reference**.
- Not allowing arbitrary XSLT/XPath transforms from untrusted input to alter the selection context.
- Not trusting message types/authorizations outside the signed scope.
- Unit/integration tests with duplicate IDs, reordered wrappers, nested nodes, altered namespaces, unsigned overrides, and multiple signatures.

**Note:** The demo's `trustedPayment` checks literal `Id`, direct-child placement, and the `payment` count in its specific namespace. That is a good guard **for the demonstration schema**, but does not check all ID types/prefixes/foreign protocols. For real XSW defense, you need a formal policy per specific XML schema, validated ID-typed attributes, protocol reference rules, and a library/parser with a strong security track record.

## 13. KeyInfo and Certificates: Example of Application Responsibility

Java XMLDSig provides `KeyInfoFactory` and related interfaces:

~~~java
KeyInfoFactory keyInfoFactory = factory.getKeyInfoFactory();
~~~

This is a snippet using `XMLSignatureFactory factory`. `KeyInfo` can contain:

- `KeyValue`: public key as an XMLDSig structure.
- `X509Data`: certificate, issuer/serial, or related X.509 structures.
- `KeyName`: key name defined by the protocol.
- `RetrievalMethod`: reference to other key data.

None of these guarantee **trust** on their own. A tutorial-style `KeyValueKeySelector` can extract the public key from the document and use it for cryptographic verification, but **the receiver must still verify that the public key/certificate is authorized to sign the message**.

In real systems, client onboarding may provision a trusted certificate fingerprint/public key per partner, or use a PKIX trust chain and constraints. Verify signer identity, key usage, certificate policy, and expiration/revocation as required. Treat `KeyInfo` only as a **hint** to locate a key within a trusted key set; do not let the XML dictate the entire trust anchor.

## 14. Do Not Conflate Signatures with Encryption and Authorization

Three concepts:

| Protection | Question Answered | Provided by XMLDSig Alone? |
| --- | --- | --- |
| **Integrity** | Was the signed data modified? | Yes, when core validation passes |
| **Key authentication** | Was the data signed by the corresponding private key? | Yes cryptographically; key-to-identity requires a trust policy |
| **Confidentiality** | Can unauthorized parties read the XML? | **No**; requires TLS/XML Encryption or storage protection |
| **Authorization** | Is the signer permitted to request this transaction? | **No**; requires policy/role/tenant checks |
| **Replay protection** | Has this message been used before? | **No**; requires nonce/idempotency key/timestamp bound in signed scope |
| **Semantic validation** | Are amount, currency, recipient, and schema valid? | **No**; requires schema/business validation |

A valid signature does not confirm that a 100 USD transaction is authorized. It only confirms that the signed data matches the public key and reference rules. It does not replace application authentication/authorization.

## 15. Common Issues That Cause Unexpected Verification Failures

### 15.1. Whitespace Changes Inside the Signed Subtree

XML:

~~~xml
<p:payment xmlns:p="urn:demo:payment" Id="pay-42">
  <p:amount>100</p:amount>
</p:payment>
~~~

Adding/removing indentation or newlines can alter text nodes and canonicalized bytes. Do not run an automatic formatter on signed XML before verification, nor arbitrarily normalize text content whitespace.

### 15.2. Modifying Namespace Prefixes or Declarations

Canonicalization processes namespace bindings according to the specific algorithm. Changing lexical prefixes can alter canonicalized bytes even if namespace URIs have the same application meaning. Exclusive C14N limits some ancestor context effects, but **does not** guarantee that every prefix rewrite is safe after signing.

### 15.3. Failing to Register the ID on the Validation Side

A DOM parser does not automatically know a literal `Id` is of type ID. `#pay-42` may fail to resolve, causing a `URIReferenceException` or validation error. The receiver must perform proper parsing/schema/ID registration; do not "fix" it by allowing uncontrolled URI dereferencing.

### 15.4. Forgetting Enveloped Transform When Signature Is Inside Signed Region

If the signature is a descendant of the signed node, canonicalization/digest must avoid hashing the new signature itself. Use `Transform.ENVELOPED` per the profile. The demo omits it because the signature sits **outside `payment`**.

### 15.5. Changing `SignatureMethod` Without Updating Key/Profile

An RSA key cannot be used directly with an ECDSA signature algorithm; algorithm mismatch or an unsupported provider throws `XMLSignatureException`/`MarshalException`/`NoSuchAlgorithmException` depending on the phase. Whitelist algorithms and run interoperability tests with partners.

### 15.6. Validating Only SignatureValue

`SignatureValue.validate(context)==true` does not prove all Reference digests are valid. Always call **`XMLSignature.validate(context)`** and ensure the signed material is what business logic consumes.

### 15.7. Accepting In-Document KeyInfo as a Trusted Key

An attacker can sign with their own private key and send the corresponding public key. Cryptographic verification returning true **does not** mean identity/trust is true. Pin keys or verify a trust chain.

### 15.8. Confusing XML Signature with XML Schema Validation

Schema validation can confirm field types/structure; signature validation proves integrity/authentication for the references. Both are needed when the message contract requires them.

### 15.9. Relying on External URIs from XML

This poses SSRF/file access risks and nondeterministic results. For same-document business documents, lock refs strictly to `#knownId` and use a restrictive dereferencer; for protocol-approved external refs, execute fetches inside a sandbox/allowlist with independent limits and trust.

## 16. Diagnosing Failures Without Leaking Secrets

If `XMLSignature.validate(context)` returns false, you can inspect `SignatureValue` and each `Reference` separately to determine whether the failure is in the signature key/algorithm or the digest/transforms/data.

Snippet example:

~~~java
boolean core = signature.validate(context);
boolean crypto = signature.getSignatureValue().validate(context);

for (Object item : signature.getSignedInfo().getReferences()) {
    Reference ref = (Reference) item;
    boolean validDigest = ref.validate(context);
    System.out.println(
            ref.getURI() + " digest=" + validDigest);
}
~~~

This is a **snippet**, assuming `signature` has been unmarshalled and `context` has been safely configured. **Do not invoke validation on unbounded input**, because dereferencing/transforms can be resource-intensive; enforce policies beforehand.

Useful logging fields:

~~~text
operation/message_type
tenant_or_partner_id (no secrets)
signature_id / trusted_key_id
reference_uri_allowlist_decision
digest_algorithm
signature_algorithm
canonicalization_algorithm
core_valid
signature_value_valid
reference_digest_valid
schema_path_valid
id_uniqueness_valid
trust_policy_valid
elapsed_ms
reason_category
~~~

This is an illustrative telemetry schema. Do not log private keys, raw payment XML, sensitive tokens, or full certificate chains in default logs. When `XMLSignatureException` or `MarshalException` occurs, log a safe failure category, correlation ID, and redacted cause chain.

### 16.1. `false` vs. `exception`

- `validate()==false`: core signature/digest checks failed for the parsed data and key/algorithms without an exception halting the operation.
- `XMLSignatureException`: an error occurred during validation/dereferencing/crypto.
- `MarshalException`: unable to unmarshal the signature structure per the profile/provider.
- `URIReferenceException`: reference resolution failed or was rejected by policy.
- `ParserConfigurationException`/`SAXException`/`IOException`: error creating the parser or reading XML prior to signature validation.

**Do not** catch all exceptions and treat them as "valid=false and provisionally use the data if unimportant." Business XML from untrusted sources must **fail closed** when parser/validation/trust policies are not satisfied.

## 17. Performance and Memory

DOM-based Java XMLDSig operates on a DOM tree, so:

- Memory typically grows with **document size + DOM overhead + canonicalization buffers**.
- Each `Reference` may incur additional dereferencing/transforms and hashing.
- External Reference URIs or complex XSLT/XPath can cause unusually high costs.
- RSA/ECDSA signature verification is usually smaller than parse/canonicalize costs for large XMLs, though it must be measured under real workloads.
- Reparsing XML after signing adds cost in exchange for testing the real persistence/transport path; production may keep the DOM safely and verify in-process if the contract fits.

Countermeasures:

1. Enforce hard limits on XML bytes, element depth, attribute count, reference count, transform count, and canonicalization work.
2. Keep `secureValidation` enabled.
3. Use a size-limited input stream/reader to block excessive payloads **before parsing**.
4. Do not deserialize the DOM into application models before validation.
5. Do not let untrusted Reference URIs trigger unbounded network fetches.
6. Safely reuse configured key material/trust policies; do not cache mutable `DOMValidateContext` instances shared across threads.
7. Benchmark on the target JDK/provider, especially with multi-MB XMLs and multiple references.
8. Do not raise limits just to accept an unreasonable partner document; investigate and fix the protocol if needed.

## 18. Test Matrix for XMLDSig

| Case | Condition | Expected |
| --- | --- | --- |
| Valid signature | Correct public key and signed payload | Core validation true |
| Signed field edited | `amount=100` changed to `999` | Ref digest false; core false |
| Unsigned field edited | `note` outside reference modified | Core may be true; app must not trust note if business-critical |
| Wrong public key | Different key from signer | SignatureValue/core false |
| Duplicate literal ID | Two elements with `Id="pay-42"` | Schema/profile guard rejects |
| Wrapped signed node | Signed node moved to wrapper, unsigned node at expected path | Schema/path/reference policy rejects |
| Reference URI changed | `#pay-42` changed to HTTPS/file URI | External URI policy rejects |
| Missing target ID | No valid target ID | Fail closed |
| ID in another namespace | `xml:id`/`wsu:Id` in supporting protocols | Handle per explicit schema/ID policy, do not guess |
| Multiple Signatures | Multiple `ds:Signature` elements in input | Select per trusted profile or reject |
| Extra references | Reference outside expected set | Policy rejects |
| Weak algorithms | SHA-1/MD5/unsupported method | Security policy rejects |
| Unknown transform | XSLT/XPath or complex transform outside profile | Reject, do not execute arbitrarily |
| Enveloped mode | Signature inside signed root | Enveloped transform applied properly |
| Detached same-document | Signature is a sibling of signed element | Exact Reference URI |
| Pretty-print after sign | Whitespace text added to signed subtree | May cause digest mismatch |
| Reparse after serialization | Signer DOM → bytes → validator DOM | Stable ID registration and C14N |
| KeyInfo from attacker | Public key only present in XML | Not automatically promoted to trusted key |
| Certificate expired/revoked | X509Data has certificate failing policy | Rejected at trust layer |
| Replay identical document | Same valid signature resent | Blocked by idempotency/nonce checker |
| Unsigned authorization field | Role/tenant outside refs | App refuses to use unsigned field |
| Oversized XML/DTD | XML bomb/XXE | Blocked by parser/security limits |
| Multi-tenant key mismatch | Merchant A signature using B's key | Rejected by trust/key identity policy |
| Java 17 build | JDK 17+ APIs | `javac --release 17` PASS |

Tests for key trust, XSW, certificate revocation, and full protocols must run in an appropriate test environment; the demo only checks basic guards and cryptographic correctness.

## 19. Guided Hands-On Exercises

### 19.1. Exercise A: Add an Important Field to Payment

Add:

~~~xml
<p:currency>USD</p:currency>
~~~

**inside** `p:payment` before signing. After signing, change `USD` to `EUR` and observe verification failing. Reason: the currency field is inside the signed subtree, so the hash changes.

Conversely, if currency is an unsigned sibling of payment, core validation can remain true when currency changes. That is a bug in the message contract design if amount decisions depend on this currency.

### 19.2. Exercise B: Change the Signing Scope

If business requirements dictate protecting both `payment` and `note`, design the protocol to:

- Sign the entire root using `URI=""` and an enveloped transform, **or**
- Use two references with expected IDs (each ID unique, explicitly registered) and verify both references during validation.

Do not merely change `#pay-42` to `""` in the demo while leaving the validation policy untouched; signing logic, transforms, and expected references must all be updated together. When changing the signed scope, unit tests for unsigned changes must also be updated.

### 19.3. Exercise C: Swap the Verification Key

Generate a second `KeyPair` and use the new public key to validate the first signature. Expected:

~~~text
Wrong trusted public key validates: false
~~~

Explain why an attacker could place their own public key in `KeyInfo` to produce a technically valid signature, yet still not be trusted by the system.

### 19.4. Exercise D: Protect Against Signature Wrapping

Try inserting another element with `Id="pay-42"` into the document. Expect the demo to reject the duplicate ID. Upgrade the guard for your chosen protocol:

- Define the expected root path/namespace and cardinality.
- Allow only schema-approved ID attributes.
- Check all ID-typed attributes and uniqueness.
- Bind the reference target to the exact business object.
- Test multiple wrapping payloads/namespace-rebinding/multiple signatures in test fixtures.

Do not treat a guard checking a single literal `Id` as a full XSW library.

### 19.5. Exercise E: Diagnose Both Types of Validation Failure

Run 1: edit the signed payload while keeping the same public key. Expected:

~~~text
Signed amount digest validates: false
SignatureValue still validates on payload edit: true
~~~

Run 2: keep the original payload while swapping the trusted public key. Expect core false due to `SignatureValue`. Both cases illustrate the difference between content hashing and the cryptographic signature over `SignedInfo`.

## 20. Common Mistakes and Fixes

| Mistake | Why Dangerous | Right Approach |
| --- | --- | --- |
| Only `getSignatureValue().validate` | Can miss Reference digest mismatches | Use `XMLSignature.validate` |
| Trusting `KeyInfo.KeyValue` as identity | Attacker self-signs with their own key | Independent trusted public key/PKIX policy |
| Finding nodes by localName only | May grab a node from a different namespace | Match QName + path/schema |
| Taking the first `payment` arbitrarily | Signature wrapping | Bind to the exact signed target |
| Not checking ID uniqueness | Ambiguous URI resolution | Unique typed IDs, schema validation |
| Skipping `setIdAttributeNS` | Reference fails to resolve or resolves wrongly | Register the exact validated ID |
| Using `Reference URI=""` when wanting one node | Unintended signing scope | Choose URI per protocol |
| Allowing arbitrary URIs | SSRF/file access and untrusted references | URI allowlist/restrictive dereferencer |
| Disabling secureValidation | Re-enables unsafe algorithms/transforms/DoS | Keep enabled and pin algorithms |
| Using SHA-1/MD5 due to old tutorials | Weak and fails security policy | SHA-256 and current signature algorithms |
| Confusing DigestMethod with SignatureMethod | Hash does not prove key ownership | Distinguish digest and digital signature |
| Forgetting enveloped transform | Signature hashes itself | Configure reference layout properly |
| Pretty-printing after sign | Can alter text nodes/digest | Keep signed subtree stable |
| Thinking exclusive C14N absorbs all semantic changes | Incorrect | Canonicalization does not replace schema validation |
| Allowing arbitrary XSLT transforms | Performance/security/selection risk | Restrict transforms per profile |
| Parsing with DTD/external entities | XXE/DoS before verification | Harden DOM parser |
| Relying solely on coreValid=true | Unsigned fields can still change | Check signed scope and business data |
| No replay protection | Valid XML replayed multiple times | Signed nonce/request ID + dedupe |
| Generating new keys per request | Loses signer identity management | Keystore/HSM/KMS + rotation |
| Not checking certificate trust | Key might not belong to partner | PKIX/pinning/issuer policy |
| Ignoring namespace on XML Signature | Selects forged `Signature` | `XMLSignature.XMLNS` + local name |
| Thinking XMLDSig encrypts XML | Leaks sensitive content | TLS/storage encryption/XML Encryption as needed |
| Using DOM for unbounded XML | Memory/CPU DoS | Size/depth/reference limits |
| Sharing `DOMValidateContext` across threads | Mutable state/cached validation | Create a context per validation operation |
| Ignoring Reference algorithms | Attacker uses out-of-policy profile | Pin digest/signature/C14N/transforms |

## 21. Self-Check Questions

**Q1.** Which Java package houses the XML Digital Signature API?

**A:** Primarily `javax.xml.crypto.dsig`, with DOM integration in `javax.xml.crypto.dsig.dom` and key info in `javax.xml.crypto.dsig.keyinfo`. The Java SE module is `java.xml.crypto`.

**Q2.** How do `Reference` and `SignatureValue` differ?

**A:** Reference specifies the data, transforms, and digest. SignatureValue is the cryptographic signature over SignedInfo. Core validation checks both the signature value and reference digests.

**Q3.** Why does changing the payment amount make core validation false while SignatureValue validation stays true?

**A:** SignedInfo did not change, so the signature over SignedInfo remains valid; the payment data changed, so the hash/reference digest mismatches.

**Q4.** Does a `KeyInfo` containing a public key prove the partner is trustworthy?

**A:** No. Trust anchors/certificates/key identities must be established through an independent policy.

**Q5.** Does `URI="#pay-42"` automatically find any element with `Id="pay-42"`?

**A:** You must not rely on that. The DOM must know which attribute is ID-typed; use a trusted schema or `setIdAttributeNS` on the exact verified Element.

**Q6.** Why must duplicate IDs be checked?

**A:** To prevent URI references from becoming ambiguous, and to mitigate signature wrapping when the validator and business code pick different nodes.

**Q7.** What common transform does an enveloped signature need?

**A:** `Transform.ENVELOPED` to exclude Signature itself from the hashed data when Signature resides inside the signed subtree. A same-document detached sibling signature may not need that transform.

**Q8.** Do SHA-256 and RSA-SHA256 serve the same function?

**A:** No. `DigestMethod.SHA256` hashes reference content; `SignatureMethod.RSA_SHA256` signs/verifies SignedInfo using an RSA key and SHA-256.

**Q9.** What is `CanonicalizationMethod.EXCLUSIVE` used for?

**A:** Normalizing XML into octets per the exclusive C14N policy to produce consistent digest/signature calculations. It does not replace XML Schema validation or prevent all prefix/whitespace changes.

**Q10.** If modifying `note` outside the signed subtree leaves the signature true, is that an XMLDSig bug?

**A:** No. The signature only protects the defined references. However, it can be a business design bug if the application trusts `note` without signing it.

**Q11.** Does `secureValidation=true` replace XSW defense and certificate trust?

**A:** No. It restricts certain XMLDSig parser/algorithm/transform risks. You still need schema/path/ID guards and trusted key/certificate validation.

**Q12.** Why should external URLs from XML not be dereferenced automatically?

**A:** There are SSRF/file access/DoS risks and network-dependent validation. Allow only protocol-approved references, using an allowlist and restrictive dereferencer.

**Q13.** Does a valid signature prevent replay?

**A:** No. The receiver must check a signed timestamp/nonce/request ID and store dedupe/idempotency state per policy.

**Q14.** When does `XMLSignature.validate` return false vs. throw an exception?

**A:** False when core checks do not match; exception when parsing/unmarshalling, dereferencing, algorithms/provider, or crypto processing encounter an error. Both must be handled fail closed for untrusted messages.

**Q15.** Why does the demo reparse the XML after serialization?

**A:** To test the byte-level send/receive path and remind developers that the receiver must re-register IDs/trust policies, rather than only verifying on the signer's DOM.

**Q16.** Does a signature authorize transferring 100 USD?

**A:** It confirms that the signed data is unaltered and valid for the public key; authorization to transfer funds still depends on signer identity, authorization, balance, transaction limits, tenant, and business rules.

**Q17.** What is the risk of having a valid signature on one node while business code reads another node?

**A:** XML Signature Wrapping. You must bind the signed reference target to the exact business DOM element being processed.

**Q18.** Does XMLDSig encrypt data?

**A:** No. XML digital signatures provide integrity/authentication for signed content; content confidentiality requires a separate encryption layer.

**Remember:** The Java 17+ XML Digital Signature API uses `XMLSignatureFactory`, `Reference`, `SignedInfo`, `DOMSignContext`, and `DOMValidateContext` to sign/verify XML. Choose current algorithms like SHA-256/RSA-SHA256, configure canonicalization matching the layout, register real IDs, keep `secureValidation` enabled, block external references, and **verify both SignatureValue and all Reference digests**. After core validation, check key trust, schema/path, signed scope, anti-wrapping/anti-replay, and business authorization. A valid signature **only holds for the data actually covered by its references** — it is not a blanket endorsement for every node in the XML.

### Official References and Standards

- [Oracle Java SE 26 — XML Digital Signature API Overview and Tutorial](https://docs.oracle.com/en/java/javase/26/security/java-xml-digital-signature-api-overview-and-tutorial.html): JSR 105, signing/validation, secure validation mode, examples.
- [Oracle Java SE 26 — XMLSignatureFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignatureFactory.html): creating SignedInfo/Reference/Signature.
- [Oracle Java SE 26 — XMLSignature](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignature.html): sign/validate/core validation.
- [Oracle Java SE 26 — DOMSignContext](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/dom/DOMSignContext.html): signing with DOM, registering Id.
- [Oracle Java SE 26 — DOMValidateContext](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/dom/DOMValidateContext.html): verification, key selection/ID/validation context.
- [Oracle Java SE 26 — Reference](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/Reference.html): URI, transforms, DigestMethod/DigestValue, reference.validate.
- [Oracle Java SE 26 — SignatureMethod](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/SignatureMethod.html): RSA_SHA256 and algorithms.
- [Oracle Java SE 26 — CanonicalizationMethod](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/CanonicalizationMethod.html): C14N.
- [W3C — XML Signature Syntax and Processing Version 1.1](https://www.w3.org/TR/xmldsig-core/): structural and processing standard, Reference/SignatureValue, security considerations.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): DOM/JAXP hardening.
