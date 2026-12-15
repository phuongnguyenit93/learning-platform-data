# XMLSignatureFactory, SignedInfo, and Reference in Java XML Signatures

**XML Digital Signature (XMLDSig)** is a mechanism for creating digital signatures represented in XML. The standard Java API is defined in **JSR 105**, located in the `java.xml.crypto` module, specifically the `javax.xml.crypto.dsig` package. This API has been supported since Java 6 and **still applies in Java 17+ as well as current Java SE**. The most important part of learning XMLDSig is properly understanding three interfaces:

- **`XMLSignatureFactory`:** factory that creates `DigestMethod`, `Transform`, `Reference`, `CanonicalizationMethod`, `SignatureMethod`, `SignedInfo`, and `XMLSignature`; it also reads a signature structure from a document using `unmarshalXMLSignature(...)`.
- **`SignedInfo`:** the XML part **signed with the private key** after canonicalization. It contains the canonicalization algorithm, the signing algorithm, and a list of one or more `Reference` elements.
- **`Reference`:** specifies which data is protected via `URI`, which `Transform`s the data goes through, which `DigestMethod` is used, and what the `DigestValue` is.

**Distinguishing the two checks:** `SignatureValue` verifies the cryptographic signature of the **canonicalized SignedInfo**, whereas `Reference.validate(...)` checks the digest of the **actual data pointed to by the URI**. If business XML is altered while `SignedInfo` remains unchanged, the `SignatureValue` check may return **true** while the `Reference` digest returns **false**, causing `XMLSignature.validate(...)` to return **false**.

This lesson belongs to the **XML Signatures** group. It uses only knowledge still applicable to current JDKs: **SHA-256 digest, RSA-SHA256 signature, 3072-bit RSA for demonstration, Exclusive XML Canonicalization, same-document Reference, XXE-hardened XML parser configuration, and XMLDSig secure validation**. Do not use legacy SHA-1/MD5 patterns as a recommended choice for new systems.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Create a DOM-based factory using `XMLSignatureFactory.getInstance("DOM")`.
2. Build a `Reference` with `URI="#purchase-1"`, `DigestMethod.SHA256`, and semantically correct transforms.
3. Build `SignedInfo` using `CanonicalizationMethod.EXCLUSIVE`, `SignatureMethod.RSA_SHA256`, and a list of references.
4. Create an `XMLSignature` and sign it using `DOMSignContext` and a private key.
5. Reparse the XML, create a `DOMValidateContext`, register the ID, and verify with a trusted public key.
6. Compare `XMLSignature.validate`, `SignatureValue.validate`, and `Reference.validate`.
7. Distinguish between canonicalization of `SignedInfo` and canonicalization transforms of `Reference` data.
8. Restrict `Reference URI` with `URIDereferencer` to avoid unauthorized file/HTTP access.
9. Understand why `KeyInfo` in XML is not a trust anchor.
10. Detect duplicate IDs, signature wrapping, namespace confusion, or processing unsigned business elements.
11. Avoid cached validation results when XML has been modified and prevent parser XXE/DTD attacks.
12. Compile/run a complete Java 17+ program with negative tests verified on JDK 24.

## 2. XMLDSig Structural Diagram

An enveloped signature (where the signature resides inside the document containing the signed data) has the conceptual structure:

```xml
<p:Purchase xmlns:p="urn:example:purchase" Id="purchase-1">
  <p:Amount>100</p:Amount>
  <ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
    <ds:SignedInfo>
      <ds:CanonicalizationMethod Algorithm="URI_EXCLUSIVE_C14N"/>
      <ds:SignatureMethod Algorithm="URI_RSA_SHA256"/>
      <ds:Reference URI="#purchase-1">
        <ds:Transforms>
          <ds:Transform Algorithm="URI_ENVELOPED_TRANSFORM"/>
          <ds:Transform Algorithm="URI_EXCLUSIVE_C14N"/>
        </ds:Transforms>
        <ds:DigestMethod Algorithm="URI_SHA256_DIGEST"/>
        <ds:DigestValue>BASE64_DIGEST</ds:DigestValue>
      </ds:Reference>
    </ds:SignedInfo>
    <ds:SignatureValue>BASE64_SIGNATURE</ds:SignatureValue>
  </ds:Signature>
</p:Purchase>
```

**This is only a diagram**, not a valid XMLDSig to copy into a system: strings like `URI_*` and `BASE64_*` are illustrative placeholders. The program in Section 8 uses **real Java constants** and generates a valid `SignatureValue`.

Relationships:

```text
XMLSignature
├── SignedInfo                         <- Digitally signed
│   ├── CanonicalizationMethod          <- C14N of SignedInfo
│   ├── SignatureMethod                 <- RSA-SHA256
│   └── Reference[1..n]                 <- Objects to protect
│       ├── URI                         <- #purchase-1
│       ├── Transforms                   <- enveloped, exclusive C14N
│       ├── DigestMethod                 <- SHA-256
│       └── DigestValue                  <- hash of data after transforms
├── SignatureValue                       <- signature over SignedInfo
└── KeyInfo (optional)                   <- key hint, does NOT prove trust by itself
```

A Reference can point to a fragment in the current document, to the entire document, or to another resource; **the application must decide in advance which target types are allowed**, rather than letting untrusted XML choose arbitrarily.

### 2.1. Layered Signature Creation Process

```text
[Reference URI] → [Dereference XML data]
      → [Transforms] → [DigestMethod] → [DigestValue]
                                             |
                                             v
[CanonicalizationMethod] + [SignatureMethod] + [References]
                                             |
                                             v
                                         SignedInfo
                                             |
                                             v
                                   Canonicalize SignedInfo
                                             |
                                             v
                              SIGN with PRIVATE KEY → SignatureValue
```

To verify, the system recomputes digests from the actual data and verifies the `SignedInfo` signature using a trusted public key; performing only a digest comparison or only an RSA verify **is not sufficient**.

## 3. XMLSignatureFactory: Provider Selection and Component Creation

`XMLSignatureFactory` is an abstract factory following the Java Cryptography Architecture (JCA) model. The API supports the `"DOM"` XML mechanism:

```java
XMLSignatureFactory factory =
        XMLSignatureFactory.getInstance("DOM");
```

The snippet imports `javax.xml.crypto.dsig.XMLSignatureFactory`. The JDK's default Java XML Digital Signature provider supports DOM; an application may use a different provider and must test algorithms/interop.

Main methods:

| Factory method | Return type | Purpose |
| --- | --- | --- |
| `getInstance("DOM")` | `XMLSignatureFactory` | Factory suitable for DOM XML signatures. |
| `newDigestMethod(...)` | `DigestMethod` | Hash algorithm for each Reference. |
| `newTransform(...)` | `Transform` | Transforms data before digesting. |
| `newCanonicalizationMethod(...)` | `CanonicalizationMethod` | C14N of SignedInfo. |
| `newSignatureMethod(...)` | `SignatureMethod` | Signing algorithm for SignedInfo. |
| `newReference(...)` | `Reference` | URI, transforms, digest, and optional metadata. |
| `newSignedInfo(...)` | `SignedInfo` | C14N, SignatureMethod, and References. |
| `newXMLSignature(...)` | `XMLSignature` | Object to be signed via `sign`. |
| `unmarshalXMLSignature(...)` | `XMLSignature` | Parses the XML Signature structure into the API model; **not yet verified**. |

Example of preparing algorithms:

```java
DigestMethod digest =
        factory.newDigestMethod(DigestMethod.SHA256, null);

SignatureMethod signatureMethod =
        factory.newSignatureMethod(SignatureMethod.RSA_SHA256, null);
```

Both are snippets inside a method handling checked exceptions. Do not instantiate `SignedInfo` or `Reference` implementations directly via `com.sun.org.apache...` class names: those are internal provider APIs, not a stable Java application contract.

### 3.1. Packages and Types to Distinguish

- `javax.xml.crypto.dsig.XMLSignatureFactory` creates the signature structure.
- `javax.xml.crypto.dsig.SignedInfo` represents the signed portion.
- `javax.xml.crypto.dsig.Reference` represents the digested resource.
- `javax.xml.crypto.dsig.XMLSignature` provides `sign` and `validate`.
- `javax.xml.crypto.dsig.dom.DOMSignContext` specifies the signing key and Signature insertion point.
- `javax.xml.crypto.dsig.dom.DOMValidateContext` specifies the verification key and Signature location.
- `javax.xml.crypto.URIDereferencer` defines how data is retrieved from a Reference URI.
- `javax.xml.crypto.dsig.keyinfo.KeyInfo` is optional key metadata, not a substitute for trust policy.

Do not confuse the low-level `java.security.Signature` primitive with `javax.xml.crypto.dsig.XMLSignature`. An XML signature is not simply `Signature.sign(rawXmlString)`; XMLDSig requires URI dereferencing, transforms, C14N, `SignedInfo`, and `Reference` digests.

## 4. SignedInfo: The Content Actually Signed

`SignedInfo` contains three mandatory components: `CanonicalizationMethod`, `SignatureMethod`, and a list of **at least one `Reference`**. Example:

```java
SignedInfo signedInfo = factory.newSignedInfo(
        factory.newCanonicalizationMethod(
                CanonicalizationMethod.EXCLUSIVE,
                (C14NMethodParameterSpec) null),
        factory.newSignatureMethod(
                SignatureMethod.RSA_SHA256, null),
        List.of(reference));
```

This snippet requires importing the interfaces/spec classes and a previously created `reference` variable. `SignedInfo.getReferences()` returns an unmodifiable list view, while `getSignatureMethod()` and `getCanonicalizationMethod()` allow reading back the algorithms during policy checks.

**SignatureValue signs the canonicalized SignedInfo, not raw XML bytes directly.** Business data is protected by **`Reference.DigestValue` inside SignedInfo**. If the XML is altered, the Reference digest fails; if `SignedInfo` is altered, `SignatureValue` fails.

### 4.1. Core Validation Differs from SignatureValue Validation

```java
boolean coreValid = xmlSignature.validate(validation);
boolean signedInfoOk =
        xmlSignature.getSignatureValue().validate(validation);
```

Where:

- `signedInfoOk` only checks the cryptographic signature over `SignedInfo`.
- `coreValid` checks core XMLDSig rules, including both the signature and Reference digests.

If an `Amount` is altered from `100` to `999` while keeping the Signature intact:

```text
SignatureValue.validate() = true
Reference.validate()      = false
XMLSignature.validate()   = false
```

This is an actual result verified in this lesson's Java 17+ example. It demonstrates that checking only the key/signature over `SignedInfo` is not enough to verify the data.

### 4.2. Do Not Accept Just Any SignedInfo

A signature might be valid for unimportant data, such as a header or logo, while `Purchase.Amount` remains unprotected. Therefore, the application must specify:

- Which Reference count is **mandatory** per the protocol?
- Which URI corresponds to the exact business object?
- Which Digest and Signature algorithms are approved?
- Which Transforms are allowed and in what valid order?
- Does the referenced element have the correct namespace, position, and ID?
- Is there any signed subtree outside where the business code reads?

**Cryptographic validity and business binding are complementary conditions, not substitutes for each other.**

## 5. Reference: URI, Transforms, DigestMethod, and DigestValue

`Reference` protects a data item identified by a URI. For a target in the current document:

```java
Reference reference = factory.newReference(
        "#purchase-1",
        factory.newDigestMethod(DigestMethod.SHA256, null),
        List.of(
                factory.newTransform(
                        Transform.ENVELOPED, (TransformParameterSpec) null),
                factory.newTransform(
                        CanonicalizationMethod.EXCLUSIVE,
                        (TransformParameterSpec) null)),
        null, null);
```

This snippet uses the five-parameter overload: `URI`, `DigestMethod`, `List<Transform>`, optional `type`, and optional `id`. **The last two `null` parameters are not the target ID**: the target is indicated by `URI="#purchase-1"`. `Reference.getId()`, if present, is the `Id` attribute of the `Reference` element itself.

### 5.1. Meaning of the URI

| URI | Represented target | Rule to consider |
| --- | --- | --- |
| `""` | Same-document whole XML per XMLDSig rules. | Enveloped signatures must avoid self-digesting the Signature. |
| `"#purchase-1"` | Same-document element with ID `purchase-1`. | Register properly typed ID; allow only one valid target. |
| `"data.xml"` | Relative resource against base URI. | Never resolve files automatically from untrusted input. |
| `"file:///..."` | External filesystem resource. | Must be denied unless governed by a special policy. |
| `"https://..."` | External network resource. | Prevent SSRF/remote content substitution. |

In this lesson, the policy is to **accept only exact `"#purchase-1"`**, opening no remote URIs. While this does not cover every XMLDSig use case, it gives the Purchase signature clear semantics.

### 5.2. DigestValue Is Not SignatureValue

- `DigestMethod` hashes **Referenced Data** after Transforms; `DigestValue` is the stored hash result.
- `SignatureMethod` uses the private key to sign the **canonicalized SignedInfo**, which contains one or more `DigestValue`s.
- A Reference can have a valid digest even if the `SignedInfo` signature fails (e.g., wrong public key).
- A `SignatureValue` can be valid even if a Reference digest fails (data modified after signing).

`Reference.getDigestValue()` returns the stored digest; `Reference.getCalculatedDigestValue()` can return the newly calculated digest after validation. The result is a `byte[]` and may be `null` if the operation has not run yet. Use these two values **for debugging only**; never replace `Reference.validate(...)` with a simple manual hash comparison.

### 5.3. Transforms Execute in Order

The example uses:

1. `Transform.ENVELOPED`: removes the `<Signature>` element from the data being signed, because `Signature` sits **inside** `Purchase`.
2. `CanonicalizationMethod.EXCLUSIVE` as a Reference transform: canonicalizes the remaining data for input into the SHA-256 digest.

Reversing the order or choosing different transforms can alter the digested data. A signature can fail even when important elements look visually identical if whitespace, namespace context, or XML serialization changes.

**Reference C14N** and **SignedInfo C14N** are two distinct steps:

| Property | Applied to | Result |
| --- | --- | --- |
| `Reference.Transform` C14N | Target XML data | Byte input for DigestMethod. |
| `SignedInfo.CanonicalizationMethod` | SignedInfo XML structure | Byte input for SignatureMethod. |

Do not replace XMLDSig with `MessageDigest.getInstance("SHA-256").digest(xml.getBytes(...))`: that bypasses URIs, transforms, canonicalization, and the `SignedInfo` signature.

## 6. Canonicalization and Three XML Signature Forms

Multiple XML serializations can represent the same structure: reordered attributes, namespace declarations, quote styles, or character entity representations. **XML Canonicalization (C14N)** defines how to convert an XML node-set/structure into a canonical form prior to hashing or signing.

The demo uses `CanonicalizationMethod.EXCLUSIVE` for `SignedInfo` and an exclusive C14N transform for `Reference`. Exclusive C14N works well for XML subtrees across namespace contexts, but **does not turn arbitrary data edits into equivalent forms**. Changing `Amount` from `100` to `999` must still cause the digest to fail.

Three common signature forms:

| Form | Where is the Signature? | What to remember |
| --- | --- | --- |
| **Enveloped** | Signature resides inside the data document. | Use enveloped transform when signing a region containing Signature. |
| **Enveloping** | Data resides inside Signature, typically in `XMLObject`. | Must accurately identify the signed data object. |
| **Detached** | Signature resides outside the referenced data. | Requires safe dereferencing and content identity binding. |

An application may have multiple References in `SignedInfo`, such as signing XML alongside attachments. You must verify **all mandatory References**, not just the first one that returns true.

## 7. DOMSignContext, DOMValidateContext, and ID Registration

The signing side needs the private key and signature insertion location:

```java
DOMSignContext signContext =
        new DOMSignContext(privateKey, purchaseRoot);
signContext.setIdAttributeNS(purchaseRoot, null, "Id");
signature.sign(signContext);
```

The verification side needs a public key from a trusted source and the signature location:

```java
DOMValidateContext valContext =
        new DOMValidateContext(trustedPublicKey, signatureNode);
valContext.setIdAttributeNS(purchaseRoot, null, "Id");
valContext.setProperty(
        "org.jcp.xml.dsig.secureValidation", Boolean.TRUE);
XMLSignature parsed =
        factory.unmarshalXMLSignature(valContext);
boolean valid = parsed.validate(valContext);
```

These are code snippets: `privateKey`, `purchaseRoot`, `signature`, `trustedPublicKey`, `signatureNode`, and `factory` are provided by the application.

### 7.1. Why Must the ID Be Registered?

A DOM attribute named `Id` **is not automatically treated as an XML ID** if the parser does not validate against a schema/DTD. When `Reference URI="#purchase-1"`, the provider needs to locate the exact node bearing that ID. `setIdAttributeNS` registers the corresponding attribute on the `DOMCryptoContext` used by XMLDSig; a wrong element or namespace can prevent reference resolution or point to the wrong target.

### 7.2. DOM Data Is Not Guaranteed Safe If Found Only by Name

`getElementsByTagNameNS(...,"Purchase")` may return multiple elements; an XML under a wrapping attack could contain a legitimately signed Purchase in one branch and a forged Purchase in another. After validation, do not consume "the first Purchase" or use an unconstrained XPath for business logic.

**You must use the exact verified target element and ensure ID/namespace/location/structure comply with the policy.**

## 8. Standalone Runnable Java 17+ Program: Full Signing and Verification

The example below requires no database, Maven/Gradle, or network downloads. It generates an **ephemeral RSA keypair for learning the API**, signs a `Purchase` XML, serializes, reparses, and executes tests:

- An intact signature validates.
- Both the signature over `SignedInfo` and the `Reference` digest validate.
- Modifying `Amount` causes core validation to return false, while the `SignedInfo` signature stays true.
- An incorrect public key causes core validation to return false even though the data digest still passes.
- Duplicate `Id` is rejected by policy before validation.
- XML with `DOCTYPE` is rejected by the secure DOM parser.

It deliberately **omits `KeyInfo`**: the verifying application uses a pre-established trusted public key, because trusting `KeyInfo` from input XML without verifying identity is dangerous.

### 8.1. File `XmlSignaturePartsDemo.java`

```java
import java.io.StringReader;
import java.io.StringWriter;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.util.List;

import javax.xml.XMLConstants;
import javax.xml.crypto.Data;
import javax.xml.crypto.URIReference;
import javax.xml.crypto.URIReferenceException;
import javax.xml.crypto.URIDereferencer;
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
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamResult;

import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;

public final class XmlSignaturePartsDemo {
    private static final String NS = "urn:example:purchase";
    private static final String ID = "purchase-1";
    private static final String REF_URI = "#" + ID;

    private static void check(String name, boolean condition) {
        if (!condition) throw new AssertionError(name);
        System.out.println(name + "=PASS");
    }

    private static DocumentBuilderFactory safeDomFactory() throws Exception {
        DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(true);
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        f.setXIncludeAware(false);
        f.setExpandEntityReferences(false);
        return f;
    }

    private static Document createPurchase() throws Exception {
        Document doc = safeDomFactory().newDocumentBuilder().newDocument();
        Element root = doc.createElementNS(NS, "p:Purchase");
        root.setAttributeNS(XMLConstants.XMLNS_ATTRIBUTE_NS_URI, "xmlns:p", NS);
        root.setAttribute("Id", ID);
        doc.appendChild(root);
        Element amount = doc.createElementNS(NS, "p:Amount");
        amount.setTextContent("100");
        root.appendChild(amount);
        Element title = doc.createElementNS(NS, "p:Title");
        title.setTextContent("Đơn hàng Việt Nam 😀");
        root.appendChild(title);
        return doc;
    }

    private static URIDereferencer onlyExpectedReference(XMLSignatureFactory factory) {
        URIDereferencer delegate = factory.getURIDereferencer();
        return (reference, context) -> {
            if (!REF_URI.equals(reference.getURI())) {
                throw new URIReferenceException(
                        "Only expected same-document URI is allowed");
            }
            return delegate.dereference(reference, context);
        };
    }

    private static void sign(Document doc, KeyPair keys) throws Exception {
        XMLSignatureFactory f = XMLSignatureFactory.getInstance("DOM");
        Reference reference = f.newReference(
                REF_URI,
                f.newDigestMethod(DigestMethod.SHA256, null),
                List.of(
                    f.newTransform(Transform.ENVELOPED,
                                   (TransformParameterSpec) null),
                    f.newTransform(CanonicalizationMethod.EXCLUSIVE,
                                   (TransformParameterSpec) null)),
                null,
                null);
        SignedInfo info = f.newSignedInfo(
                f.newCanonicalizationMethod(CanonicalizationMethod.EXCLUSIVE,
                                             (C14NMethodParameterSpec) null),
                f.newSignatureMethod(SignatureMethod.RSA_SHA256, null),
                List.of(reference));
        XMLSignature signature = f.newXMLSignature(info, null);
        Element root = doc.getDocumentElement();
        DOMSignContext context = new DOMSignContext(keys.getPrivate(), root);
        context.setDefaultNamespacePrefix("ds");
        context.setIdAttributeNS(root, null, "Id");
        context.setURIDereferencer(onlyExpectedReference(f));
        signature.sign(context);
    }

    private static String xml(Document doc) throws Exception {
        TransformerFactory f = TransformerFactory.newInstance();
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
        var transformer = f.newTransformer();
        transformer.setOutputProperty(OutputKeys.OMIT_XML_DECLARATION, "yes");
        transformer.setOutputProperty(OutputKeys.INDENT, "no");
        StringWriter out = new StringWriter();
        transformer.transform(new DOMSource(doc), new StreamResult(out));
        return out.toString();
    }

    private static Document parse(String source) throws Exception {
        return safeDomFactory().newDocumentBuilder().parse(
                new InputSource(new StringReader(source)));
    }

    private static void requireUniqueTarget(Document doc, Element root,
                                            Node signatureNode) {
        if (!NS.equals(root.getNamespaceURI())
                || !"Purchase".equals(root.getLocalName())
                || !ID.equals(root.getAttribute("Id"))
                || signatureNode.getParentNode() != root) {
            throw new SecurityException("Unexpected signed-data structure");
        }
        NodeList all = doc.getElementsByTagName("*");
        int matches = 0;
        for (int i = 0; i < all.getLength(); i++) {
            Element e = (Element) all.item(i);
            if (ID.equals(e.getAttribute("Id"))) matches++;
        }
        if (matches != 1) {
            throw new SecurityException("Duplicate or missing target Id");
        }
    }

    record Result(boolean core, boolean signatureValue, boolean reference) {}

    private static Result verify(Document doc, PublicKey trustedPublicKey)
            throws Exception {
        XMLSignatureFactory f = XMLSignatureFactory.getInstance("DOM");
        NodeList signatures =
                doc.getElementsByTagNameNS(XMLSignature.XMLNS, "Signature");
        if (signatures.getLength() != 1) {
            throw new SecurityException("Expected one Signature");
        }
        Node signatureNode = signatures.item(0);
        Element root = doc.getDocumentElement();
        requireUniqueTarget(doc, root, signatureNode);

        DOMValidateContext context =
                new DOMValidateContext(trustedPublicKey, signatureNode);
        context.setIdAttributeNS(root, null, "Id");
        context.setProperty("org.jcp.xml.dsig.secureValidation", Boolean.TRUE);
        context.setURIDereferencer(onlyExpectedReference(f));
        XMLSignature signature = f.unmarshalXMLSignature(context);
        SignedInfo info = signature.getSignedInfo();
        if (!SignatureMethod.RSA_SHA256.equals(
                    info.getSignatureMethod().getAlgorithm())
                || !CanonicalizationMethod.EXCLUSIVE.equals(
                    info.getCanonicalizationMethod().getAlgorithm())
                || info.getReferences().size() != 1) {
            throw new SecurityException("Unexpected SignedInfo policy");
        }
        Reference reference = (Reference) info.getReferences().get(0);
        if (!REF_URI.equals(reference.getURI())
                || !DigestMethod.SHA256.equals(
                    reference.getDigestMethod().getAlgorithm())
                || reference.getTransforms().size() != 2
                || !Transform.ENVELOPED.equals(
                    reference.getTransforms().get(0).getAlgorithm())
                || !CanonicalizationMethod.EXCLUSIVE.equals(
                    reference.getTransforms().get(1).getAlgorithm())) {
            throw new SecurityException("Unexpected Reference policy");
        }
        boolean valid = signature.validate(context);
        boolean signatureValue =
                signature.getSignatureValue().validate(context);
        boolean referenceValid = reference.validate(context);
        return new Result(valid, signatureValue, referenceValid);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator rsa = KeyPairGenerator.getInstance("RSA");
        rsa.initialize(3072);
        KeyPair trusted = rsa.generateKeyPair();

        Document document = createPurchase();
        sign(document, trusted);
        String signedXml = xml(document);

        Result valid = verify(parse(signedXml), trusted.getPublic());
        check("signedDocumentValid", valid.core());
        check("signatureValueValid", valid.signatureValue());
        check("referenceDigestValid", valid.reference());

        Document tampered = parse(signedXml);
        ((Element) tampered.getElementsByTagNameNS(NS, "Amount").item(0))
                .setTextContent("999");
        Result altered = verify(tampered, trusted.getPublic());
        check("changedAmountRejected", !altered.core());
        check("changedAmountSignatureValueStillValid",
                altered.signatureValue());
        check("changedAmountReferenceDigestInvalid", !altered.reference());

        KeyPair unknown = rsa.generateKeyPair();
        Result wrongKey = verify(parse(signedXml), unknown.getPublic());
        check("untrustedKeyRejected", !wrongKey.core());
        check("untrustedKeyReferenceDigestStillValid",
                wrongKey.reference());

        Document wrapping = parse(signedXml);
        Element duplicate = wrapping.createElementNS(NS, "p:Purchase");
        duplicate.setAttribute("Id", ID);
        wrapping.getDocumentElement().appendChild(duplicate);
        try {
            verify(wrapping, trusted.getPublic());
            throw new AssertionError("Duplicate target Id should be rejected");
        } catch (SecurityException expected) {
            System.out.println("duplicateId=REJECTED");
        }

        try {
            parse("<!DOCTYPE x [<!ENTITY e SYSTEM 'file:///no-file'>]>"
                    + "<x>&e;</x>");
            throw new AssertionError("DOCTYPE should be rejected");
        } catch (SAXException expected) {
            System.out.println("doctype=REJECTED");
        }
    }
}
```

### 8.2. Compile and Run

Create a UTF-8 file named exactly `XmlSignaturePartsDemo.java` and run:

```bash
javac --release 17 -encoding UTF-8 XmlSignaturePartsDemo.java
java XmlSignaturePartsDemo
```

This is a **standalone JDK 17+ program**. `java.xml.crypto` is a standard module, requiring no external JARs. The keypair is randomly generated on each run, so the base64 of `SignatureValue` is not printed as expected output.

### 8.3. Exact Stdout Verified on JDK 24

```text
signedDocumentValid=PASS
signatureValueValid=PASS
referenceDigestValid=PASS
changedAmountRejected=PASS
changedAmountSignatureValueStillValid=PASS
changedAmountReferenceDigestInvalid=PASS
untrustedKeyRejected=PASS
untrustedKeyReferenceDigestStillValid=PASS
duplicateId=REJECTED
doctype=REJECTED
```

**10 lines of stdout.** Compiled with `javac --release 17` and run successfully on **OpenJDK 24.0.2**. During testing, the DOM parser also wrote a forbidden DOCTYPE error message to **stderr** on the negative test; this message is not part of the 10 stdout lines and may vary by parser/JDK.

### 8.4. Why Are All These Checks Meaningful?

- `signedDocumentValid`: full signing and verification over a reparsed DOM.
- `signatureValueValid`: RSA-SHA256 verifies `SignedInfo` with the trusted public key.
- `referenceDigestValid`: SHA-256 of Reference URI `#purchase-1` matches the digest stored in the signature.
- `changedAmountRejected`: changing `Amount` from 100 to 999 causes core validation to fail.
- `changedAmountSignatureValueStillValid`: `SignedInfo` was not modified, so the `SignedInfo` signature stays valid even though the data was altered.
- `changedAmountReferenceDigestInvalid`: the Reference digest no longer matches the modified `Purchase`.
- `untrustedKeyRejected`: the public key from another RSA pair cannot verify `SignatureValue`.
- `untrustedKeyReferenceDigestStillValid`: the XML data did not change, so the Reference digest stays valid despite the wrong key.
- `duplicateId=REJECTED`: the unique-ID policy rejects XML containing two nodes with the same `Id="purchase-1"`.
- `doctype=REJECTED`: the parser rejects `DOCTYPE` before signature verification has a chance to run.

The program uses a small purchase schema. `requireUniqueTarget` only checks non-namespaced `Id` attributes; **it must not be treated as a general solution** for all `xml:id`, `wsu:Id`, namespaces/elements, or complex XMLDSig/WS-Security profiles.

## 9. Why Not Reuse Validation After Modifying the XML?

`XMLSignature.validate(...)` and `Reference.validate(...)` may **cache the result of the first call**. The Javadoc also states that behavior is undefined if the caller mutates the DOM containing `XMLSignature` after unmarshalling.

The proper way to test is:

- Keep the original signed XML.
- For each test, **parse into a new Document**.
- Create a dedicated `DOMValidateContext` for each Document/Signature.
- Unmarshal a fresh `XMLSignature` and then validate.
- Do not modify the DOM and call validate again on the same object expecting the implementation to re-evaluate.

The demo follows this exact pattern for the tamper, wrong key, and duplicate ID branches.

### 9.1. Difference Between Signed Object and Displayed XML Bytes

XMLDSig signs **canonicalized structures per profile**, not an arbitrary source string. If a serializer adds indentation inside the signed subtree, the canonicalized bytes may change; conversely, some lexical variations may not alter the canonical structure. Serialize deterministically, avoid unexpected changes to content/namespace contexts, and write interoperability tests across implementations.

## 10. URIDereferencer: Allowing Only the Exact Resource to Sign

If a Reference URI is `https://internal-service/...` or `file:///...` and the application uses an unconstrained default dereferencer, an attacker can trigger SSRF/file access or substitute the hashed content. For externally supplied XML, a safe policy is an **explicit allowlist**.

The demo uses:

```java
private static URIDereferencer onlyExpectedReference(
        XMLSignatureFactory factory) {
    URIDereferencer delegate = factory.getURIDereferencer();
    return (reference, context) -> {
        if (!"#purchase-1".equals(reference.getURI())) {
            throw new URIReferenceException(
                    "Only expected same-document URI is allowed");
        }
        return delegate.dereference(reference, context);
    };
}
```

Only when the URI matches is the provider's resolver allowed to resolve the registered same-document fragment. All other URIs are rejected, **with no custom HTTP/file fetch code**.

Do not use `URI.create(reference.getURI()).toURL().openStream()` inside a custom resolver processing untrusted input. The JDK's `secureValidation` imposes additional restrictions on HTTP/file and transforms, but does not replace a business allowlist or network egress policy.

### 10.1. XML Signature Wrapping and Identity Binding

A cryptographically valid signature might protect `Purchase` A, while business code reads an unsigned `Purchase` B. Therefore:

- Check root element, namespace URI, and location.
- Check for a single Signature in simple profiles.
- Check unique target ID per schema.
- Check that the URI from `SignedInfo` points to the expected target.
- Check Reference count and algorithms/transforms against an allowlist.
- **Process the exact verified DOM node**, never selecting another element after validation.
- With multiple namespaces/ID schemes, extend duplicate-ID checks rather than trusting a scanner that only inspects the `Id` attribute.

Passing crypto **is not** the entirety of business policy checks.

## 11. KeyInfo and Trust: A Valid Signature Does Not Mean a Trusted Signer

`KeyInfo` is an optional element representing key information: `KeyName`, `KeyValue`, `X509Data`, `RetrievalMethod`, and other structures. However, an attacker can generate their own key pair, sign forged XML, and embed their own public key in `KeyInfo`.

If a verifier simply accepts any key from the XML as trusted, `SignatureValue.validate` can pass mathematically while **failing to authenticate the actual principal**.

Practical approach:

- Obtain the trusted public key from application configuration/keystore or managed pinning.
- If using certificates: validate chain, validity, revocation per policy, key usage/EKU, and identity/tenant binding.
- Maintain key rotation/compromise handling and auditing.
- Do not embed private keys in XML or logs.
- If a `KeySelector` is needed, it must select a key tied to a trust policy rather than blindly taking the first public key.

In the demo, `DOMValidateContext(trustedPublicKey, signatureNode)` does not rely on `KeyInfo` from the input. The generated private key serves the test only and is not a production key storage solution.

## 12. XMLDSig Secure Validation and Parser Security

Current JDKs enable `org.jcp.xml.dsig.secureValidation` by default in `DOMValidateContext`; the demo also explicitly sets `Boolean.TRUE`. The Oracle Security Guide notes restrictions such as: disallowing certain XSLT transforms, limiting Reference/transform counts, rejecting weak signatures/algorithms, blocking HTTP/HTTPS/file URI schemes, and enforcing key size limits/ID uniqueness via **`jdk.xml.dsig.secureValidationPolicy`**.

**Do not turn off secureValidation to force legacy signatures to pass.** When interoperating with partners using older algorithms, review the protocol, risks, and migration policy; do not make weak configurations the default.

### 12.1. XML Parser Must Be Secured Before Verification

JDK XMLDSig does not automatically eliminate all XXE risks occurring **during initial XML parsing**. The demo uses `DocumentBuilderFactory`:

```java
DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
f.setNamespaceAware(true);
f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
f.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
f.setXIncludeAware(false);
f.setExpandEntityReferences(false);
```

`disallow-doctype-decl` works on the tested JDK parser, **not as a guaranteed feature across every DOM parser provider**. If a parser does not support required protections, fail closed rather than silently ignoring them. Add input size, depth, entity expansion, and time limits per your threat model.

### 12.2. Serialization/Transform Restrictions

The example uses `TransformerFactory` with `FEATURE_SECURE_PROCESSING` and `ACCESS_EXTERNAL_STYLESHEET=""` so no external stylesheets are opened, while not indenting signed XML. Parsing/serializing/validating across providers needs integration tests covering Unicode, namespaces, prefixes, and whitespace. Do not execute XSLT requested by untrusted XML without a strict policy.

### 12.3. Current Recommended Algorithms

| Location | Choice in this lesson | Note |
| --- | --- | --- |
| `Reference.DigestMethod` | `DigestMethod.SHA256` | Hash of data after transforms. |
| `SignedInfo.SignatureMethod` | `SignatureMethod.RSA_SHA256` | Signs canonicalized SignedInfo. |
| `SignedInfo.CanonicalizationMethod` | `CanonicalizationMethod.EXCLUSIVE` | SignedInfo C14N. |
| `Reference.Transforms` | `Transform.ENVELOPED` + Exclusive C14N | Suitable for enveloped signatures on root. |
| Demo key | RSA 3072-bit | Randomly generated for tests; production needs keystore/HSM. |

Avoid legacy MD5 and SHA-1 signatures when designing new protocols. Interoperability standards or compliance may require other algorithms/profiles; use only algorithms genuinely supported by the provider and security-reviewed.

## 13. Common Mistakes

| Mistake | Why wrong | Correct approach |
| --- | --- | --- |
| Checking only SignatureValue | Ignores actual data digest. | `XMLSignature.validate` and verify references. |
| Checking only Reference digest | Does not prove signer has a trusted key. | Verify SignedInfo signature and key trust. |
| Hashing raw XML bytes instead of XMLDSig transforms | Wrong canonicalization/data model. | Use XMLSignatureFactory. |
| Confusing `Reference.Id` with target XML ID | Two different concepts. | Reference URI specifies target Id. |
| Not registering the ID | Same-document URI fails to resolve properly. | `setIdAttributeNS`. |
| Allowing duplicate IDs | Risks XML Signature Wrapping. | Check ID uniqueness per schema. |
| Accepting any Reference URI | Can open files/network, sign wrong content. | Strict URIDereferencer. |
| Relying on prefix name `ds` | XML prefix can vary. | Match namespace URI + localName. |
| Relying on self-declared KeyInfo | Key is not inherently trusted. | Trust store/pinning/certificate policy. |
| Ignoring Signature position and business binding | May validate a node other than the one processed. | Validate exact node and consume that same node. |
| Modifying/replacing XML Signature while keeping old context | Validation cache/undefined state. | Reparse, new context. |
| Using new SHA-1/MD5 | Does not meet current security policy. | SHA-256+ and approved algorithms. |
| Disabling secure validation | Enables dangerous constructs. | Keep secure mode enabled. |
| Using default DOM parser for untrusted XML | Risks XXE/DTD. | Secure XML parser. |
| Changing indentation after signing | Whitespace can affect digest. | Controlled serialization. |
| Hardcoding expected base64 SignatureValue | Random keypair produces different signatures. | Assert booleans/signature semantics. |
| Assuming core valid means valid identity | Crypto does not auto-verify certificates/trust. | Check business signer policy. |

## 14. Production Deployment Checklist

- [ ] Is there a clear profile for XML data, namespaces, target IDs, and Signature placement?
- [ ] Are only approved digest/signature/canonicalization/transform algorithms permitted?
- [ ] Do Reference URIs point only to needed resources, disallowing arbitrary file/HTTP?
- [ ] Are ID attributes registered properly via `setIdAttributeNS`?
- [ ] Is ID uniqueness checked across all supported schemas/namespaces?
- [ ] Are signature wrapping and business node mismatches blocked?
- [ ] Are the exact `Reference` count, algorithm names, and transform order verified?
- [ ] Is a trusted public key independent of input XML used?
- [ ] Is there a certificate chain/identity/rotation policy if using X.509?
- [ ] Is the DOM parser namespace-aware, blocking DTD/XXE, with resource limits?
- [ ] Is secure validation enabled and never turned off to accept legacy SHA-1?
- [ ] Is `XMLSignature.validate` called rather than only `SignatureValue.validate`?
- [ ] For multiple references, is every required reference verified?
- [ ] Is the exact signed DOM node consumed, without reparsing another source to fetch unverified data?
- [ ] Does each verification use its own DOM/context without reusing cached results?
- [ ] Are private keys, raw XML with PII, and unnecessary Signature internals excluded from logs?
- [ ] Are there tests for tampering, wrong key, duplicate IDs, DOCTYPE, external URI, and algorithm downgrade?
- [ ] Are there interoperability tests with deployed partners/JDK/providers?

## 15. Hands-On Exercises

**Exercise A — Reference URI:** change `"#purchase-1"` to `""` in a sandbox and update the URI policy; analyze how the scope of digested data changes.

**Exercise B — SignedInfo vs. Reference:** edit `Amount` after signing, verify that `SignatureValue.validate=true` while `Reference.validate=false`.

**Exercise C — Wrong key:** keep the XML intact and use a public key from another RSA pair; why does the reference digest still pass?

**Exercise D — Two references:** sign two elements with distinct IDs, verify the application accepts only when both appear in `SignedInfo` and validate.

**Exercise E — Duplicate ID:** insert two elements with the same ID. Upgrade the check function to cover namespace-specific IDs like `xml:id`/`wsu:Id` if your schema supports them.

**Exercise F — Namespace confusion:** create a `Purchase` with the same local name but a different namespace; the policy must reject if the namespace is incorrect.

**Exercise G — Canonicalization:** alter how a document is serialized without altering data and observe digest pass/fail behavior; explain why C14N does not turn `100` into `999`.

**Exercise H — Reference URI policy:** test a URI `https://untrusted.invalid/a` and ensure the dereferencer blocks it before any network request occurs.

**Exercise I — Secure validation:** test a SHA1/MD5 profile from a safe test fixture and verify the JDK policy rejects it without disabling secure mode to make the test pass.

**Exercise J — Keys and trust:** replace the in-memory generated keypair with a public key loaded from a trust store/verified certificate, without trusting self-declared `KeyInfo`.

**Exercise K — Replay/cached validation:** try editing the DOM after validation and compare with reparsing and validating in a new context; never use cached results as a security assertion.

**Exercise L — Business profile:** design ID/signature location/reference count/algorithm rules tailored to an enterprise invoice or business document.

## 16. Self-Check Questions

**1. What is `XMLSignatureFactory`?** — The XMLDSig factory that creates `Reference`, `SignedInfo`, and `XMLSignature`, and unmarshals XML signatures.

**2. What does `SignedInfo` contain?** — `CanonicalizationMethod`, `SignatureMethod`, and a list of one or more `Reference` elements.

**3. What content does `Reference.DigestValue` protect?** — The data pointed to by the URI after running `Transforms` in order.

**4. What does `SignatureValue` sign?** — The canonicalized `SignedInfo`, not the raw bytes of the entire XML document in whatever way an application chooses.

**5. Why can `SignatureValue` be true while `XMLSignature.validate` is false?** — Referenced data may have been modified; the Reference digest fails.

**6. What does `Reference URI="#purchase-1"` mean?** — A same-document reference to the element with registered ID `purchase-1`.

**7. Is `Reference.getId()` the target ID?** — No. It is the optional `Id` of the `Reference` element itself.

**8. Why is `Transform.ENVELOPED` needed?** — The signature sits inside the data; the transform excludes the signature from the data before digesting to avoid self-reference.

**9. Do `SignedInfo` C14N and `Reference` C14N share the same target?** — No. One produces the bytes for signing `SignedInfo`, and the other produces the bytes for hashing the data.

**10. Should a self-declared `KeyInfo.KeyValue` in XML be trusted?** — No. Independent trust/key identity verification is required.

**11. Does `XMLSignature.validate()` returning true automatically prevent all signature wrapping?** — No. You must check target structure, ID uniqueness, and business node binding.

**12. Should `DOMValidateContext` be reused after the DOM is modified?** — No. Results can be cached; create a fresh parse/context.

**13. Does secure validation replace parser XXE protection?** — No. Both JAXP parser settings and XMLDSig policies are required.

**14. Does the demo test against a database or external URLs?** — No. It runs solely in the JDK with a same-document reference and negative tests.

## 17. Current Official References

- [Oracle Java SE 26 — XML Digital Signature API Overview and Tutorial](https://docs.oracle.com/en/java/javase/26/security/java-xml-digital-signature-api-overview-and-tutorial.html): XMLDSig structure, signing/verification, and secure-validation policy.
- [XMLSignatureFactory — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignatureFactory.html): factory and `newReference`, `newSignedInfo` methods.
- [SignedInfo — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/SignedInfo.html): C14N, SignatureMethod, getReferences.
- [Reference — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/Reference.html): URI, transforms, DigestValue, and calculated digest.
- [XMLSignature — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignature.html): sign, validate, and cache behavior.
- [DOMSignContext — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/dom/DOMSignContext.html): private key and Signature insertion point.
- [DOMValidateContext — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/dom/DOMValidateContext.html): validating key, secureValidation, and ID registration.
- [URIDereferencer — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/URIDereferencer.html): customizing Reference URI handling.
- [DigestMethod — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/DigestMethod.html): SHA-256.
- [SignatureMethod — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/SignatureMethod.html): RSA-SHA256.
- [JAXP Security Guide — Java SE 25](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html): handling untrusted XML and restricting external access.
- [XMLDSig package — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml.crypto/javax/xml/crypto/dsig/package-summary.html): confirming Java 17 API compatibility.

**Remember:** `XMLSignatureFactory` creates `SignedInfo` and `Reference`. `SignedInfo` is the digitally signed portion, while `Reference` identifies the exact data to protect with a digest. To trust XML in a real application, you must simultaneously **verify SignatureValue and Reference digests**, trust the right signer public key, lock down external URIs/XXE, check ID/namespace/target business element, and never reuse cached validation results after mutating the DOM.
