# Enveloped, Enveloping, and Detached Signatures

## 1. Same XML Digital Signature, Yet Where Is the Signed Data Located?

**XML Digital Signature (XMLDSig)** is a digital signature format expressed in XML. It lets you check whether referenced data has been altered and whether the cryptographic signature was created by the private key corresponding to the verifying public key. **To conclude who signed and what they are authorized to do, the application must also verify the identity/trust/authorization of the public key**. XMLDSig **does not encrypt content**; signed data usually remains readable.

There are three common layouts:

- **Enveloped signature**: the `ds:Signature` element is placed **inside** the XML part that it signs.
- **Enveloping signature**: the signed XML part is placed **inside `ds:Object`**, while `ds:Object` resides inside `ds:Signature`.
- **Detached signature**: `ds:Signature` resides **outside** the data it signs. The data can be a **sibling element in the same document** or an **external file/bytes**.

This classification concerns the **relationship between the signature and the content**, not three cryptographic algorithms. All three can use `DigestMethod.SHA256`, `SignatureMethod.RSA_SHA256`, and appropriate canonicalization/transforms.

### Objectives

After this lesson, you will be able to recognize the three layouts; understand `Reference` and the scope of protected data; create/verify XML signatures using the JSR 105 API in Java 17+; use SHA-256 instead of legacy SHA-1; register ID attributes; lock down dangerous URI dereferencing; understand XML Signature Wrapping; test edits to signed data and **unsigned** data; and distinguish core cryptographic validation from PKI trust, schema validation, and business authorization.

## 2. Current Java SE API, Java 6 Origins

JSR 105 (Java XML Digital Signature API) appeared in **Java 6** and remains the current API in the **`java.xml.crypto` module of Java SE 26**. The examples in this lesson use **Java 17+** and have been compiled/run with `javac --release 17`.

| Component | Role |
| --- | --- |
| `XMLSignatureFactory.getInstance("DOM")` | Factory to create/unmarshal XMLDSig under the DOM mechanism |
| `Reference` | URI pointing to data, transforms, and data digest |
| `DigestMethod` | Hash algorithm for each Reference's data |
| `SignedInfo` | Holds CanonicalizationMethod, SignatureMethod, and References |
| `SignatureMethod` | Algorithm signing the canonicalized SignedInfo |
| `CanonicalizationMethod` | Normalizes the XML representation of SignedInfo |
| `Transform` | Processes Referenced data content before hashing |
| `XMLSignature` | `sign` or `validate` |
| `XMLObject` | Data inside Signature in the enveloping layout |
| `DOMStructure` | Wraps a DOM Node for XMLObject content |
| `DOMSignContext` | Private key, Signature placement, ID/resolver registration |
| `DOMValidateContext` | Trusted public key, Signature Node, ID/resolver, security policy |
| `URIDereferencer` | Determines data fetched from a Reference URI |
| `OctetStreamData` | Input bytes for external detached references |
| `KeyInfo` | Metadata hinting key/certificate location; **does not prove trust by itself** |

The signature package is `javax.xml.crypto.dsig`, not `java.security.Signature` directly (though JSR 105 uses JCA engines underneath). The API can work with XML or binary referenced data.

**Historically accurate, still taught as current:** `SignatureMethod.RSA_SHA256` is available in JDK 17+ (Javadoc constant since Java 11), while Java text blocks and `List.of` are newer Java features than Java 6. Therefore, do **not** claim the code runs unmodified on JDK 6; XMLDSig concepts started in Java 6, but modern applications should build/run on a supported JDK.

## 3. General Structure of an XML Signature

~~~xml
<ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
  <ds:SignedInfo>
    <ds:CanonicalizationMethod Algorithm="..."/>
    <ds:SignatureMethod Algorithm="..."/>
    <ds:Reference URI="...">
      <ds:Transforms>...</ds:Transforms>
      <ds:DigestMethod Algorithm="..."/>
      <ds:DigestValue>...</ds:DigestValue>
    </ds:Reference>
  </ds:SignedInfo>
  <ds:SignatureValue>...</ds:SignatureValue>
  <!-- ds:KeyInfo (optional) -->
  <!-- ds:Object (optional) -->
</ds:Signature>
~~~

This is only a **structural diagram** with illustrative `...` placeholders, not a verifiable signature. The namespace `http://www.w3.org/2000/09/xmldsig#` is the primary identifier; the `ds` prefix is merely an alias.

### 3.1. Two Mandatory Cryptographic Steps

**Digest verification:** for each `Reference`, the resolver locates the referenced data; applies transforms in order; hashes with `DigestMethod`; compares against `DigestValue`.

**Signature verification:** canonicalizes `SignedInfo` per `CanonicalizationMethod`, then uses `SignatureMethod` and a trusted public key to verify `SignatureValue`.

`XMLSignature.validate(context)` performs the two-sided **core validation** above. A boolean `true` **does not** mean all XML nodes are protected or all business rules hold. The application must identify the exact **node/bytes that were signed** and read business data **only from that object** after verification.

### 3.2. DigestMethod Differs from SignatureMethod

| Concept | Modern example | Function |
| --- | --- | --- |
| `DigestMethod.SHA256` | SHA-256 | Hashes the content pointed to by Reference |
| `SignatureMethod.RSA_SHA256` | RSA/SHA-256 | Signs canonicalized SignedInfo with the private key |
| `CanonicalizationMethod.EXCLUSIVE` | Exclusive XML Canonicalization | Normalizes SignedInfo prior to signing |
| `Transform.ENVELOPED` | Enveloped transform | Excludes Signature itself from hashed data |
| `CanonicalizationMethod.EXCLUSIVE` as Reference Transform | Exclusive C14N | Normalizes referenced XML node-set |

**Canonicalization is not encryption.** It converts an XML representation into an algorithmically canonical form; it does not make content secret.

## 4. Enveloped: Signature Inside the Signed Element

~~~xml
<Invoice Id="invoice-42">
  <Amount>900</Amount>
  <ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
    <!-- SignedInfo/SignatureValue -->
  </ds:Signature>
</Invoice>
~~~

This is an illustrative diagram. `Invoice` is the signed object, and `ds:Signature` sits inside it. To avoid including the signature inside the digest it is computing, the Reference usually requires **`Transform.ENVELOPED`**.

### 4.1. Reference for Enveloped

~~~java
Reference reference = factory.newReference(
    "#invoice-42",
    factory.newDigestMethod(DigestMethod.SHA256, null),
    List.of(
        factory.newTransform(Transform.ENVELOPED,
            (TransformParameterSpec) null),
        factory.newTransform(CanonicalizationMethod.EXCLUSIVE,
            (TransformParameterSpec) null)),
    null, null);
~~~

This is an **excerpt**, not a standalone file; `factory` is an `XMLSignatureFactory`. Transform order matters: remove the signature first, canonicalize second. Another option is `URI=""` to reference the whole document, though a `#id` fragment helps the application bind clearly to the business object if the ID is properly registered/checked.

### 4.2. Id in DOM Is Not Automatically Treated as an XML ID

~~~java
DOMSignContext ctx = new DOMSignContext(privateKey, invoice);
ctx.setIdAttributeNS(invoice, null, "Id");
~~~

The `Id` attribute must be bound with the right element and namespace in the signing context. During verification, `DOMValidateContext` also needs to know that exact ID if the parser/provider has not already typed the ID. Using a literal `Id` does not mean DOM automatically guarantees uniqueness.

### 4.3. Significance of Tampering

If `<Amount>900</Amount>` is signed and then changed to `901`, the Invoice Reference digest must fail. If only a small subtree is signed, other XML parts outside the Reference can be edited while core validation remains true. **Always determine signing scope from the business contract**, not from visually spotting a Signature in the file.

## 5. Enveloping: Data Inside Signature's ds:Object

~~~xml
<ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
  <ds:SignedInfo>
    <ds:Reference URI="#object-42">...</ds:Reference>
  </ds:SignedInfo>
  <ds:SignatureValue>...</ds:SignatureValue>
  <ds:Object Id="object-42">
    <Message>Signed in ds:Object</Message>
  </ds:Object>
</ds:Signature>
~~~

This is a structural illustration without a valid signature. `Message` is wrapped inside `ds:Object`, and `Reference` points to the **Object with that specific ID**. Do not use `Transform.ENVELOPED` in a Reference pointing to Object because Signature is not located **inside Object**.

### 5.1. XMLObject in Java

~~~java
XMLObject object = factory.newXMLObject(
    List.of(new DOMStructure(payloadElement)),
    "object-42", null, null);
Reference reference = factory.newReference(
    "#object-42",
    factory.newDigestMethod(DigestMethod.SHA256, null),
    List.of(factory.newTransform(CanonicalizationMethod.EXCLUSIVE,
        (TransformParameterSpec) null)),
    null, null);
XMLSignature signature = factory.newXMLSignature(
    signedInfo, null, List.of(object), "sig-42", null);
~~~

This is an **excerpt** with variables `factory`, `payloadElement`, and `signedInfo` already initialized. In the runnable code in Section 9, `XMLObject` has `Id="object-42"` and contains `Message`, while `Signature` is the document root.

### 5.2. Do Not Confuse Object with All Business Content

`ds:Object` can hold XML, arbitrary data, or structures like `Manifest`. **Core validation** does not let an application assume everything inside Signature is signed payload if the Reference points to a different object. Notably, Manifest references have separate validation rules; in the JDK, property `org.jcp.xml.dsig.validateManifests` controls checking them, defaulting to false. This lesson's examples **do not use Manifest**.

Enveloping is often convenient when distributing a **self-contained XML Signature package carrying the payload**. For large data, DOM `XMLObject` can consume significant heap; detached external may fit better when paired with a safe storage/resolver design.

## 6. Detached: Signature Resides Outside Signed Data

### 6.1. Same-Document Detached: Two Sibling Elements

~~~xml
<Bundle>
  <Payload Id="payload-42">important</Payload>
  <UnsignedNote>original</UnsignedNote>
  <ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
    <ds:SignedInfo>
      <ds:Reference URI="#payload-42">...</ds:Reference>
    </ds:SignedInfo>
  </ds:Signature>
</Bundle>
~~~

`Payload` and `ds:Signature` are **sibling elements** inside `Bundle`. Per W3C, this **is still detached**, even though the XML is a single file. The data protected by Reference is **`Payload`**, not the entire `Bundle`.

When `Payload` is properly signed:

- Modifying `Payload` → verification returns **false**.
- Modifying `UnsignedNote` → verification **still returns true**, because the note is **outside the signed scope**.
- `Transform.ENVELOPED` is not needed, because Signature is not inside Payload.
- The application **must not rely on UnsignedNote as approved data**; if important, include the note in the signed scope or apply another authentication mechanism.

### 6.2. External Detached: Signature and Data Are Separate

~~~text
Separate data:   invoice=42;amount=900
Signature XML:   <ds:Signature><ds:SignedInfo><ds:Reference
                   URI="urn:lesson:payload:42"/> ...</ds:SignedInfo>...</ds:Signature>
~~~

This is a **text diagram**, not a complete XML signature. The signature lives in a separate document; `Reference URI` points to data that may be **binary bytes**, an XML file, or a storage content object.

A valid external detached signature will fail if the bytes received at verification time differ from the exact bytes hashed during signing. For external **octet stream** data, changing a single byte, newline, or encoding alters the digest. If you want to canonicalize external XML rather than sign exact bytes, both sides must agree on shared transforms/C14N.

### 6.3. Never Let URIs Lead Arbitrarily to Network or Files

`Reference URI` resides inside XML that may be supplied by someone else. Letting the library automatically fetch `http://`, `https://`, or `file://` exposes the application to SSRF, local file disclosure, cloud metadata access, or bandwidth exhaustion.

In modern Java, use a `URIDereferencer` with a **URI allowlist** where content is served from a **trusted/authorized source**. The runnable example in Section 10 allows only `urn:lesson:payload:42` and returns `OctetStreamData` from a safe byte array, making zero network requests.

## 7. Signing and Verification Must Connect to Business Data Scope

### 7.1. Signature Creation Flow

~~~text
Select exact business element / byte content
       |
       v
Create Reference URI + Transforms + DigestMethod
       |
       v
Hash each Reference -> DigestValue
       |
       v
Create SignedInfo (C14N, SignatureMethod, references)
       |
       v
Sign SignedInfo with trusted PrivateKey
       |
       v
Attach ds:Signature at layout-appropriate location
~~~

`XMLSignatureFactory.newXMLSignature` only builds the structure; `XMLSignature.sign(DOMSignContext)` actually computes digests, `SignatureValue`, and inserts the XML into the DOM. `DOMSignContext` holds the private key, parent node, ID registry, and optional URI resolver.

### 7.2. Verification Flow

~~~text
Parse XML with DTD/XXE disabled, size/depth limits
       |
       v
Select exact ds:Signature at accepted location
       |
       v
Create DOMValidateContext(trusted PublicKey, Signature Node)
       |
       v
Enable secureValidation, register ID, URI allowlist
       |
       v
Unmarshal, verify Reference URI/count/transforms/algorithms
       |
       v
XMLSignature.validate(context)
       |
       +-- SignatureValue check on SignedInfo
       |
       +-- Digest checks on each Reference
       |
       v
Consume only the exact verified business node/bytes
       |
       v
Perform additional PKI trust, authorization, and schema checks
~~~

**A `validate()==true` boolean does not mean an arbitrary different XML node was signed.** For example, a system signing `<Invoice Id="original">` that later reads a different unsigned `//Invoice` is vulnerable to **XML Signature Wrapping**.

### 7.3. Trusted Key: Public Keys Are Not Simply Taken from KeyInfo

The two sample programs generate an ephemeral RSA `KeyPair` and verify using `keys.getPublic()` from an **independent source** — namely the fixture itself. They **do not provide production PKI**. In practice you must:

- Obtain public keys/certificates via trust store, PKIX path validation, issuer, expiration, revocation/status, key usage, and policy.
- Verify the signer is **authorized to sign that document/business type**.
- Store private keys in a KeyStore/HSM/key management system, never hardcoding or logging them.
- Handle key rotation, auditing, timestamps, and long-term verification.
- Never treat an attacker-attached `KeyInfo` as proof of a trusted certificate or signer: anyone can generate a key pair and produce a cryptographically valid signature with their own key.

### 7.4. Both XML Schema and Signature Are Needed

An XML document with a valid digital signature can still contain a negative amount, wrong customer ID, or unauthorized data; XSD/domain validation and authorization are needed. Conversely, valid XSD does not prove content was not tampered with. Signatures do not provide confidentiality; use TLS/encryption by design if secrecy is needed.

## 8. Applicable Algorithms and Secure Validation

The examples use:

- `DigestMethod.SHA256` — Reference hash.
- `SignatureMethod.RSA_SHA256` — signs canonicalized SignedInfo.
- **3072-bit** RSA — ephemeral key generated for fixtures.
- `CanonicalizationMethod.EXCLUSIVE`.
- Enveloped reference: `Transform.ENVELOPED` followed by exclusive canonicalization.
- Enveloping and detached sibling: exclusive canonicalization, **without** enveloped transform.

Do not use `RSA_SHA1`, `DSA_SHA1`, or MD5/SHA-1 signatures in new applications. ECDSA-SHA256, RSA-PSS, or EdDSA may fit modern environments/infrastructure when **JDK/providers and partners** support the same standard, never chosen purely on preference.

### 8.1. C14N Does Not Make Every XML Change Harmless

Exclusive C14N normalizes per rules, yet modifying text nodes, significant whitespace, namespace scope, transform order, ID typing, or external bytes can still break the signature. Never parse-serialize signed XML and assume byte-identity. To confirm **XML semantic equality**, you need an appropriate canonicalization policy, especially regarding namespaces and detached external payloads.

### 8.2. JDK Secure Validation

`DOMValidateContext` supports:

~~~java
ctx.setProperty("org.jcp.xml.dsig.secureValidation", Boolean.TRUE);
~~~

In modern JDKs, secure validation is **enabled by default**. Oracle Java SE 26 documents the default restrictions on XMLDSig verification:

- Prohibits XSLT transforms inside signatures.
- Caps `Reference` and transform counts.
- Prohibits MD5/SHA-1 signatures and MD5 MACs.
- Prevents duplicate Reference IDs and retrieval-method loops.
- Disallows external `http/https/file` Reference URIs.
- Enforces minimum key lengths, governed by `jdk.xml.dsig.secureValidationPolicy`.
- Policy details may change across JDK versions; additionally, JDK 26 introduces updates related to XPath transform policies.

The **system property** `org.jcp.xml.dsig.secureValidation`, if set, **takes precedence over the per-context property**. Therefore, production must inspect JVM configuration; never resolve incompatibility by disabling secure validation.

An **XSLT transform inside `ds:Reference`** (restricted by policy) differs from a Java program running XSLT outside the signature workflow to transform XML in an independent step. Do not relax signature policy to use XSLT for other purposes.

## 9. Java 17+ Runnable: Three XMLDSig Shapes, Verification, and Tamper Tests

`XmlSignatureShapesDemo.java` compiled and ran successfully on OpenJDK 24 targeting Java 17. It creates internal DOM documents, signs with RSA-SHA256, verifies with `DOMValidateContext`, enforces the exact `Reference URI`, and tests post-signing data modification.

- **Enveloped:** Signature inside `Invoice Id="invoice-42"`, reference has enveloped transform.
- **Enveloping:** Signature root contains `ds:Object Id="object-42"` and `Message`.
- **Detached sibling:** Signature and `Payload Id="payload-42"` sit together in `Bundle`; `UnsignedNote` is excluded from the reference.
- Modifying signed data causes verify to return false; modifying only the unsigned sibling leaves verify true.

**Limitations:** the demo uses DOM and ephemeral private keys with no KeyStore/PKI/certificates; it is not a complete anti-XML Signature Wrapping system. The XML parser in the demo creates fresh documents and does not read untrusted files.

### 9.1. File XmlSignatureShapesDemo.java

~~~java
import java.security.*;
import java.util.*;
import javax.xml.XMLConstants;
import javax.xml.crypto.dom.DOMStructure;
import javax.xml.crypto.dsig.*;
import javax.xml.crypto.dsig.dom.*;
import javax.xml.crypto.dsig.spec.*;
import javax.xml.parsers.*;
import org.w3c.dom.*;

public final class XmlSignatureShapesDemo {
    private static final XMLSignatureFactory FAC = XMLSignatureFactory.getInstance("DOM");
    private static final String DATA_ID = "invoice-42";
    private static final String OBJECT_ID = "object-42";
    private static final String DETACHED_ID = "payload-42";

    private static Document newDoc() throws Exception {
        DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(true);
        f.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
        f.setFeature("http://xml.org/sax/features/external-general-entities", false);
        f.setFeature("http://xml.org/sax/features/external-parameter-entities", false);
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setXIncludeAware(false);
        f.setExpandEntityReferences(false);
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        return f.newDocumentBuilder().newDocument();
    }

    private static Element element(Document doc, String tag, String text) {
        Element el = doc.createElement(tag);
        if (text != null) el.setTextContent(text);
        return el;
    }

    private static Reference ref(String uri, List<Transform> transforms)
            throws Exception {
        return FAC.newReference(uri,
                FAC.newDigestMethod(DigestMethod.SHA256, null),
                transforms, null, null);
    }

    private static Transform transform(String algorithm) throws Exception {
        return FAC.newTransform(algorithm, (TransformParameterSpec) null);
    }

    private static SignedInfo info(Reference reference) throws Exception {
        return FAC.newSignedInfo(
                FAC.newCanonicalizationMethod(
                        CanonicalizationMethod.EXCLUSIVE,
                        (C14NMethodParameterSpec) null),
                FAC.newSignatureMethod(SignatureMethod.RSA_SHA256, null),
                List.of(reference));
    }

    private static Element oneSignature(Document doc) {
        NodeList signatures = doc.getElementsByTagNameNS(
                XMLSignature.XMLNS, "Signature");
        if (signatures.getLength() != 1)
            throw new IllegalArgumentException("Expected exactly one Signature");
        return (Element) signatures.item(0);
    }

    private static boolean verify(Document doc, PublicKey trustedKey,
                                  String expectedReference, Element signedElement)
            throws Exception {
        DOMValidateContext ctx = new DOMValidateContext(trustedKey, oneSignature(doc));
        ctx.setProperty("org.jcp.xml.dsig.secureValidation", Boolean.TRUE);
        if (signedElement != null)
            ctx.setIdAttributeNS(signedElement, null, "Id");
        XMLSignature signature = FAC.unmarshalXMLSignature(ctx);
        List<?> refs = signature.getSignedInfo().getReferences();
        if (refs.size() != 1) return false;
        Reference actual = (Reference) refs.get(0);
        if (!expectedReference.equals(actual.getURI())) return false;
        return signature.validate(ctx);
    }

    private static Document enveloped(KeyPair keys) throws Exception {
        Document doc = newDoc();
        Element invoice = element(doc, "Invoice", null);
        invoice.setAttribute("Id", DATA_ID);
        invoice.appendChild(element(doc, "Amount", "900"));
        doc.appendChild(invoice);

        Reference reference = ref("#" + DATA_ID,
                List.of(transform(Transform.ENVELOPED),
                        transform(CanonicalizationMethod.EXCLUSIVE)));
        XMLSignature signature = FAC.newXMLSignature(info(reference), null);
        DOMSignContext context = new DOMSignContext(keys.getPrivate(), invoice);
        context.setDefaultNamespacePrefix("ds");
        context.setIdAttributeNS(invoice, null, "Id");
        signature.sign(context);
        return doc;
    }

    private static Document enveloping(KeyPair keys) throws Exception {
        Document doc = newDoc();
        Element payload = element(doc, "Message", "Signed in ds:Object");
        XMLObject object = FAC.newXMLObject(
                List.of(new DOMStructure(payload)), OBJECT_ID, null, null);
        Reference reference = ref("#" + OBJECT_ID,
                List.of(transform(CanonicalizationMethod.EXCLUSIVE)));
        XMLSignature signature = FAC.newXMLSignature(
                info(reference), null, List.of(object), "sig-42", null);
        DOMSignContext context = new DOMSignContext(keys.getPrivate(), doc);
        context.setDefaultNamespacePrefix("ds");
        signature.sign(context);
        return doc;
    }

    private static Document detachedSibling(KeyPair keys) throws Exception {
        Document doc = newDoc();
        Element bundle = element(doc, "Bundle", null);
        doc.appendChild(bundle);
        Element payload = element(doc, "Payload", "important");
        payload.setAttribute("Id", DETACHED_ID);
        bundle.appendChild(payload);
        bundle.appendChild(element(doc, "UnsignedNote", "original"));

        Reference reference = ref("#" + DETACHED_ID,
                List.of(transform(CanonicalizationMethod.EXCLUSIVE)));
        XMLSignature signature = FAC.newXMLSignature(info(reference), null);
        DOMSignContext context = new DOMSignContext(keys.getPrivate(), bundle);
        context.setDefaultNamespacePrefix("ds");
        context.setIdAttributeNS(payload, null, "Id");
        signature.sign(context);
        return doc;
    }

    private static void check(boolean condition, String what) {
        if (!condition) throw new AssertionError(what);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072);
        KeyPair keys = generator.generateKeyPair();

        Document env = enveloped(keys);
        Element invoice = env.getDocumentElement();
        check(invoice.getElementsByTagNameNS(XMLSignature.XMLNS, "Signature")
                .getLength() == 1, "Signature not nested under Invoice");
        check(verify(env, keys.getPublic(), "#" + DATA_ID, invoice), "enveloped");
        System.out.println("enveloped-valid=true");
        ((Element) invoice.getElementsByTagName("Amount").item(0))
                .setTextContent("901");
        check(!verify(env, keys.getPublic(), "#" + DATA_ID, invoice),
                "enveloped mutation should fail");
        System.out.println("enveloped-tamper-detected=true");

        Document objDoc = enveloping(keys);
        Element signatureRoot = objDoc.getDocumentElement();
        check(XMLSignature.XMLNS.equals(signatureRoot.getNamespaceURI()),
                "Expected ds:Signature document root");
        check(signatureRoot.getElementsByTagNameNS(XMLSignature.XMLNS, "Object")
                .getLength() == 1, "Object not nested under signature");
        check(verify(objDoc, keys.getPublic(), "#" + OBJECT_ID, null),
                "enveloping");
        System.out.println("enveloping-valid=true");
        ((Element) objDoc.getElementsByTagName("Message").item(0))
                .setTextContent("changed");
        check(!verify(objDoc, keys.getPublic(), "#" + OBJECT_ID, null),
                "enveloping mutation should fail");
        System.out.println("enveloping-tamper-detected=true");

        Document detDoc = detachedSibling(keys);
        Element bundle = detDoc.getDocumentElement();
        Element payload = (Element) bundle.getElementsByTagName("Payload").item(0);
        check(bundle.getElementsByTagNameNS(XMLSignature.XMLNS, "Signature")
                .getLength() == 1, "missing sibling signature");
        check(verify(detDoc, keys.getPublic(), "#" + DETACHED_ID, payload),
                "detached sibling");
        System.out.println("detached-sibling-valid=true");
        ((Element) bundle.getElementsByTagName("UnsignedNote").item(0))
                .setTextContent("different");
        check(verify(detDoc, keys.getPublic(), "#" + DETACHED_ID, payload),
                "unsigned sibling should not be covered");
        System.out.println("unsigned-sibling-can-change=true");
        payload.setTextContent("tampered");
        check(!verify(detDoc, keys.getPublic(), "#" + DETACHED_ID, payload),
                "detached payload mutation should fail");
        System.out.println("detached-payload-tamper-detected=true");
        System.out.println("tests=PASS");
    }
}
~~~

### 9.2. Compile/Run and Verified Stdout

~~~bash
javac -encoding UTF-8 --release 17 XmlSignatureShapesDemo.java
java XmlSignatureShapesDemo
~~~

**Exact** stdout, executed successfully on OpenJDK 24 with `--release 17`:

~~~text
enveloped-valid=true
enveloped-tamper-detected=true
enveloping-valid=true
enveloping-tamper-detected=true
detached-sibling-valid=true
unsigned-sibling-can-change=true
detached-payload-tamper-detected=true
tests=PASS
~~~

Explanation:

- Both enveloped and enveloping report `valid=true` on unaltered data and `tamper-detected=true` after modifying the **signed** part.
- Detached sibling reports `valid=true` when `Signature` and `Payload` are **siblings** (not signature inside Payload).
- `unsigned-sibling-can-change=true` is a **critical security point**: altering metadata outside Reference leaves the signature valid.
- `detached-payload-tamper-detected=true` confirms that the exact `Payload` targeted by Reference is protected.
- `tests=PASS` only demonstrates the JDK implementation/provider in the test environment for these specific fixtures; it **does not** assert the system has full PKI/trust or anti-wrapping protection.

## 10. Java 17+ Runnable: External Detached and Restricted URIDereferencer

`XmlExternalDetachedDemo.java` is a second standalone example. The signature resides **in a DOM document containing only Signature**, while the data consists of **separately supplied bytes**.

- Fixed logical URI: `urn:lesson:payload:42`.
- `URIDereferencer` clones the bytes, rejects any other URI, and returns `OctetStreamData`.
- Never fetches HTTP, HTTPS, or files automatically.
- Original data verifies true; changing amount from 900 to 901 verifies false.
- Testing a URI not on the allowlist throws `URIReferenceException`.

### 10.1. File XmlExternalDetachedDemo.java

~~~java
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.*;
import javax.xml.crypto.*;
import javax.xml.crypto.dsig.*;
import javax.xml.crypto.dsig.dom.*;
import javax.xml.crypto.dsig.spec.*;
import javax.xml.parsers.*;
import org.w3c.dom.*;

public final class XmlExternalDetachedDemo {
    private static final String SAFE_URI = "urn:lesson:payload:42";
    private static final XMLSignatureFactory FAC =
            XMLSignatureFactory.getInstance("DOM");

    private static void check(boolean ok, String why) {
        if (!ok) throw new AssertionError(why);
    }

    static Document blankDocument() throws Exception {
        DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(true);
        return f.newDocumentBuilder().newDocument();
    }

    static URIDereferencer exactBytes(byte[] content) {
        byte[] immutableCopy = content.clone();
        return (uriReference, context) -> {
            if (!SAFE_URI.equals(uriReference.getURI())) {
                throw new URIReferenceException("URI not on the explicit allowlist");
            }
            return new OctetStreamData(
                    new ByteArrayInputStream(immutableCopy),
                    SAFE_URI, "application/octet-stream");
        };
    }

    static Document sign(byte[] content, PrivateKey key) throws Exception {
        Document doc = blankDocument();
        Reference ref = FAC.newReference(SAFE_URI,
                FAC.newDigestMethod(DigestMethod.SHA256, null));
        SignedInfo info = FAC.newSignedInfo(
                FAC.newCanonicalizationMethod(
                        CanonicalizationMethod.EXCLUSIVE,
                        (C14NMethodParameterSpec) null),
                FAC.newSignatureMethod(SignatureMethod.RSA_SHA256, null),
                List.of(ref));
        XMLSignature signature = FAC.newXMLSignature(info, null);
        DOMSignContext ctx = new DOMSignContext(key, doc);
        ctx.setDefaultNamespacePrefix("ds");
        ctx.setURIDereferencer(exactBytes(content));
        signature.sign(ctx);
        return doc;
    }

    static boolean verify(Document doc, byte[] content, PublicKey trustedKey)
            throws Exception {
        NodeList signatures = doc.getElementsByTagNameNS(
                XMLSignature.XMLNS, "Signature");
        if (signatures.getLength() != 1)
            throw new IllegalArgumentException("Expected exactly one signature");
        DOMValidateContext ctx = new DOMValidateContext(
                trustedKey, signatures.item(0));
        ctx.setProperty("org.jcp.xml.dsig.secureValidation", Boolean.TRUE);
        ctx.setURIDereferencer(exactBytes(content));
        XMLSignature signature = FAC.unmarshalXMLSignature(ctx);
        List<?> references = signature.getSignedInfo().getReferences();
        check(references.size() == 1, "unexpected Reference count");
        check(SAFE_URI.equals(((Reference) references.get(0)).getURI()),
                "wrong signed reference URI");
        return signature.validate(ctx);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator g = KeyPairGenerator.getInstance("RSA");
        g.initialize(3072);
        KeyPair keys = g.generateKeyPair();

        byte[] original = "invoice=42;amount=900".getBytes(
                StandardCharsets.UTF_8);
        Document signatureOnly = sign(original, keys.getPrivate());
        check(signatureOnly.getDocumentElement().getLocalName()
                .equals("Signature"), "signature should be separate");
        check(verify(signatureOnly, original, keys.getPublic()), "original");
        System.out.println("external-detached-valid=true");

        byte[] changed = "invoice=42;amount=901".getBytes(
                StandardCharsets.UTF_8);
        check(!verify(signatureOnly, changed, keys.getPublic()),
                "changed bytes must invalidate reference");
        System.out.println("changed-payload-invalid=true");

        try {
            exactBytes(original).dereference(
                    new URIReference() {
                        @Override public String getURI() {
                            return "https://forbidden.example/file.xml";
                        }
                        @Override public String getType() { return null; }
                    }, null);
            throw new AssertionError("Non-allowlisted URI accepted");
        } catch (URIReferenceException expected) {
            System.out.println("unlisted-uri-rejected=true");
        }
        System.out.println("tests=PASS");
    }
}
~~~

### 10.2. Compile/Run and Verified Stdout

~~~bash
javac -encoding UTF-8 --release 17 XmlExternalDetachedDemo.java
java XmlExternalDetachedDemo
~~~

**Exact** stdout on OpenJDK 24 with `--release 17`:

~~~text
external-detached-valid=true
changed-payload-invalid=true
unlisted-uri-rejected=true
tests=PASS
~~~

Explanation:

- `external-detached-valid=true`: the XML Signature references external data via a logical URI, the resolver supplies the exact bytes, and both digest and `SignedInfo` validate.
- `changed-payload-invalid=true`: a change in the exact bytes causes a hash mismatch, even though the Signature XML is unchanged.
- `unlisted-uri-rejected=true`: the resolver **does not** accept an arbitrary HTTPS URL specified externally.
- `tests=PASS`: both verification checks and the URI allowlist check passed on the fixture.

**Do not overgeneralize:** the demo uses in-memory `byte[]` and self-generated RSA keys, not a storage service or production PKI. For large files, the resolver can read from an authorized stream with byte limits; `blankDocument()` only creates an empty document and **must not be used to parse untrusted XML**. The content source must be bound by URI/version and avoid TOCTOU if data changes after verification.

## 11. XML Signature Wrapping: Valid Signature Yet Wrong Data Read

Suppose XML has two similarly named parts:

~~~xml
<Envelope>
  <SignedInvoice Id="original">
    <Amount>100</Amount>
  </SignedInvoice>
  <Invoice>
    <Amount>9999</Amount>
  </Invoice>
  <!-- Valid signature points only to #original -->
</Envelope>
~~~

This is merely illustrative XML, **without a real SignatureValue**. If crypto code verifies `#original`, yet payment processing reads `//Invoice` via XPath or the unverified first/last element, an attacker can achieve `validate()==true` while business logic consumes **unsigned** data.

To prevent this:

1. Constrain document schema/root/namespaces and where `Signature` is permitted to appear.
2. Check **`Signature` count** as required by the business contract; never blindly grab the first signature when multiple signatures exist.
3. Check **`Reference` count and URIs** match the expected payload IDs.
4. Register IDs on the right element/namespace and **check ID uniqueness**; avoid duplicate `Id`s and ambiguous aliases.
5. Pass the **exact verified Element/bytes** to business processing; do not re-query broadly by tag name.
6. Allowlist algorithms/canonicalization/transforms; never trust arbitrary transform chains supplied externally.
7. Verify trusted public keys/certificate paths and signer authorization.
8. Never treat unsigned sibling fields as authenticated.
9. Handle Manifest/KeyInfo/Reference interactions per policy and restrict URI dereferencing.
10. Write adversarial tests for duplicate IDs, signature wrapping, nested signatures, and Unicode/namespace confusion.

The runnable code checks Signature count = 1, expected Reference URI, and ID registration for a simple example. **That is not a complete production verifier** as it does not yet implement full schema/path policies, duplicate-ID scanning, or PKIX trust.

## 12. Input XML Security Workflow

When receiving XML Signatures from others, the **DOM parsing** step must be configured against XXE and resource exhaustion **prior to JSR 105 unmarshalling**:

~~~java
DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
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

This is an **excerpt** of factory configuration, not a full parser. When creating a `DocumentBuilder` to parse an `InputStream`, close the input; for untrusted XML, if the provider does not support required settings, **fail closed** rather than swallowing the error and continuing to parse. Additionally, cap **total bytes, depth, text, entity expansion, timeouts, and concurrent requests**.

Never automatically allow resolving external URIs simply because Signature XML includes a Reference URL. For detached signatures, use a scoped resolver; never treat the URI as a directly downloadable client URL.

## 13. Diagnosing Signature Failures and Validation Cache Limits

`XMLSignature.validate(context)` can return `false` or throw `XMLSignatureException` on processing errors. You can inspect:

~~~java
boolean signatureValueOk =
    xmlSignature.getSignatureValue().validate(validateContext);

for (Object item : xmlSignature.getSignedInfo().getReferences()) {
    Reference ref = (Reference) item;
    boolean digestOk = ref.validate(validateContext);
    System.out.println("uri=" + ref.getURI()
        + " digestOk=" + digestOk);
}
~~~

This **excerpt** assumes `xmlSignature` is already unmarshalled and `validateContext` has key/IDs/resolver configured. Note the Javadoc: `XMLSignature.validate` and `Reference.validate` **cache the result of the first check** on the object; therefore, **do not** mutate the DOM and re-call on the same `XMLSignature` instance/context expecting to re-verify edits. Each tamper test should **re-unmarshal** with a fresh context, as both programs do.

Failures to classify:

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `#Id` does not resolve | DOM does not recognize attribute as ID type | `setIdAttributeNS` on right element/namespace |
| Enveloped verify fails | Missing ENVELOPED transform or data altered | Configure transforms in right order |
| Enveloping verify fails | `XMLObject Id` and Reference mismatch | Check referenced object |
| Detached sibling note changed yet stays true | Note is outside signing scope | Protect or avoid trusting unsigned fields |
| Detached external digest fails | Bytes/encoding/version changed | Bind exact bytes and storage version |
| Verifies true with attacker's key | Flawed key trust, blindly accepting KeyInfo | PKIX/trust store/authorization |
| SHA-1 signature rejected | Secure validation policy | Migrate to still-secure algorithms |
| Duplicate IDs | Signature wrapping risk | Reject per schema/policy |
| `XMLSignatureException` | URI/transform/provider/key issues | Inspect cause chain and policy |
| DTD/XXE | Parser did not disable external refs | Fail closed, secure parsing |
| Heap spikes | DOM/materialization/external byte arrays | Bound input/memory and benchmark |

## 14. Choosing a Layout Based on Business Needs

| Requirement | Consideration |
| --- | --- |
| XML document must carry the signature inside itself | Enveloped |
| Want to transmit an XML Signature package wrapping the payload | Enveloping with `ds:Object` |
| Payload and Signature are siblings inside an envelope | Detached same-document |
| Want to sign files/bytes without embedding inside Signature XML | Detached external |
| Only certain fields need protection | Must declare clear scope/Reference; never rely on unsigned fields for security decisions |
| Signing multiple XML nodes | Multiple References and clear validation policy; watch secure validation limits |
| Very large data | Consider detached external, bound resolver buffers; DOM XMLDSig still incurs overhead |
| Need signer identification | PKIX/trust store + certificate/authorization, not just KeyInfo |
| Content requires confidentiality | Separate TLS/encryption; XML Signature does not encrypt |

### 14.1. Detached Does Not Mean Signing "Everything"

Detached typically signs only the exact resource pointed to by Reference. If an envelope contains `Payload` alongside `AmountOverride` or `UnsignedNote`, the application must **not** use unsigned data as a source of truth. When the whole bundle needs protection, sign the root/appropriate set of References or switch layouts per contract.

### 14.2. Do Not Use Raw XML Serialization Output as the Yardstick

XML canonicalization and transforms can alter how namespace prefixes, attribute order, or whitespace serialize; comparing raw XML byte-for-byte easily fails even when XML semantics match. For detached external binary octets, conversely, **exact bytes** are what the digest protects when no XML transforms apply.

## 15. Integration Tests Needed in Real Products

| Case | Result to Verify |
| --- | --- |
| Intact enveloped | Verifies true, correct Signature position |
| Enveloped signed amount altered | Verifies false |
| Enveloped missing ENVELOPED transform | Fails or violates signature contract |
| Correct enveloping Object Id | Verifies true |
| Enveloping Object altered | Verifies false |
| Detached sibling valid URI | Verifies true |
| Detached unsigned sibling altered | Verifies true; app **does not trust** this field |
| Detached Payload altered | Verifies false |
| Intact external detached bytes | Verifies true |
| External detached 1 byte altered | Verifies false |
| Unknown URI, file/http/https | Blocked, no SSRF/file read |
| Wrong public key | Signature false |
| Forged KeyInfo | Signer not treated as trusted |
| Duplicate IDs/Signature | Rejects under anti-wrapping policy |
| Reference pointing to wrong business object node | Rejects |
| Malformed XML/DOCTYPE/XXE | Parser rejects |
| Unsupported/legacy algorithms | Rejects per policy |
| Too many references/transforms | Blocked by SecureValidation/quotas |
| Large XML | Memory, CPU, concurrent quotas meet SLA |
| JDK/provider upgrade | Policy and interoperability verified |
| Business authorization | Only appropriate signers accepted |

## 16. Self-Assessment and Exercises

**1.** How do enveloped and enveloping differ?

**Answer:** Enveloped places Signature inside the signed XML part; enveloping places data inside `ds:Object` belonging to Signature.

**2.** Is detached always a signature in a separate file?

**Answer:** No. Signature and Payload as siblings inside the same XML is still detached.

**3.** What must enveloped exclude before hashing?

**Answer:** The Signature element sitting inside the signed content, via `Transform.ENVELOPED` or an appropriate transform technique.

**4.** Why must the Id attribute be registered in DOM?

**Answer:** An attribute named `Id` does not automatically become an XML ID resolvable via `#fragment`. Typing/registration and uniqueness checks are required.

**5.** If `UnsignedNote` is modified in a detached sibling case, does the signature fail?

**Answer:** Not if Reference only signs Payload. This warns that any unsigned data can be tampered with.

**6.** Is `DigestMethod` an RSA signing method?

**Answer:** No. Digest SHA-256 hashes Reference; SignatureMethod RSA-SHA256 signs SignedInfo.

**7.** Does verifying true prove the signer is trusted by the enterprise?

**Answer:** No. PKI/trust/authorization outside core signature verification is required.

**8.** Why not automatically open `Reference URI="file:///..."`?

**Answer:** File/network dereferencing from untrusted signatures can cause SSRF/local-file access; use an allowlisted `URIDereferencer`.

**9.** Are SHA-1 signatures suitable for new systems?

**Answer:** No. Choose supported, policy-compliant algorithms like RSA-SHA256; JDK secure validation restricts SHA-1 signatures.

**10.** What is XML Signature Wrapping?

**Answer:** Verifying signed data A while the business layer consumes unsigned data B; binding to the exact business node is required.

**11.** Does an XML signature conceal content?

**Answer:** No; confidentiality requires separate encryption/TLS.

**12.** Why not validate multiple times on the same `XMLSignature` instance after mutating the DOM?

**Answer:** JSR 105 caches validation results; unmarshal in a fresh context for tamper tests.

### Extended Exercises

1. Run `XmlSignatureShapesDemo` and explain each `tests=PASS` line.
2. Modify `Amount` and verify the Reference digest fails.
3. Remove `Transform.ENVELOPED` in a separate test to see the enveloped signature requirement.
4. Change `XMLObject Id` while keeping the old Reference and inspect the error.
5. Create two `Payload` elements with the same `Id` to test wrapping/duplicate-ID policy.
6. Add an important unsigned field to `Bundle` and verify it can be altered while verify remains true.
7. Swap the verifying public key to another key and confirm failure.
8. Test external detached data with differing newlines/encoding and analyze the digest.
9. Write an allowlist resolver reading files from a permitted directory, with path/size/time constraints.
10. Add certificate validation/trust store handling for a real signer.
11. Test across two JDKs/providers and differing security policies.
12. Design a verifier returning the exact **verified payload Element** instead of a plain boolean.
13. Test over 100 MB with detached external streaming and measure heap/GC.
14. Define signed business data vs. unsigned metadata in an XML contract.
15. Design a pipeline storing signature + timestamp/audit + revision/immutability.

## 17. Current Documentation

- [Oracle Java SE 26 — XML Digital Signature API Overview and Tutorial](https://docs.oracle.com/en/java/javase/26/security/java-xml-digital-signature-api-overview-and-tutorial.html).
- [Oracle Java SE 26 — XMLSignatureFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignatureFactory.html).
- [Oracle Java SE 26 — XMLSignature](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignature.html).
- [Oracle Java SE 26 — SignedInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/SignedInfo.html).
- [Oracle Java SE 26 — Reference](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/Reference.html).
- [Oracle Java SE 26 — XMLObject](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLObject.html).
- [Oracle Java SE 26 — DigestMethod](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/DigestMethod.html).
- [Oracle Java SE 26 — SignatureMethod](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/SignatureMethod.html).
- [Oracle Java SE 26 — Transform](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/Transform.html).
- [Oracle Java SE 26 — CanonicalizationMethod](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/CanonicalizationMethod.html).
- [Oracle Java SE 26 — DOMSignContext](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/dom/DOMSignContext.html).
- [Oracle Java SE 26 — DOMValidateContext](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/dom/DOMValidateContext.html).
- [Oracle Java SE 26 — URIDereferencer](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/URIDereferencer.html).
- [Oracle Java SE 26 — OctetStreamData](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/OctetStreamData.html).
- [Oracle Java SE 26 — KeyInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/keyinfo/KeyInfo.html).
- [Oracle Java SE 26 — java.xml.crypto module](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/module-summary.html).
- [Oracle Java SE 17 — XMLSignatureFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignatureFactory.html).
- [W3C — XML Signature Syntax and Processing 1.1](https://www.w3.org/TR/xmldsig-core/).
- [W3C — XML Signature Best Practices](https://www.w3.org/TR/xmldsig-bestpractices/).
- [OWASP — XML External Entity Prevention](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html).

**Remember:** Enveloped = **Signature sits inside the signed content**; enveloping = **content sits inside Signature's `ds:Object`**; detached = **Signature sits outside the signed content**, even as a sibling in the same document. Always verify **Reference URI, transforms, digests, SignatureValue, public key trust, and the exact business element**, never assuming the entire XML is protected merely because a valid signature is present. For external detached signatures, lock down URI dereferencing; in modern Java, use still-secure algorithms and secure-validation policies, never reusing SHA-1 signatures just because they appear in historical Javadocs.
