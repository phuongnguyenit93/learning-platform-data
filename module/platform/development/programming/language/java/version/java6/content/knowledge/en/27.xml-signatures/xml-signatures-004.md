# DOMSignContext and DOMValidateContext: Signing and Verifying XML Signatures Safely (Java 17+)

## 1. Context: An XML Digital Signature Is Not Just a Base64 String

A Java application receiving invoices, business documents, transaction slips, or XML messages may need to ensure that **the signed content has not been tampered with** and that **the signer used a key trusted by the receiver**. Java SE provides the **XML Digital Signature API (JSR 105)** in the `java.xml.crypto` module, with the primary interfaces in the `javax.xml.crypto.dsig` package.

When XML is represented using **DOM (Document Object Model)**, two classes play a special role:

- **`javax.xml.crypto.dsig.dom.DOMSignContext`**: directs the **signature creation** process, including the key used for signing and where to insert the `<Signature>` element into the DOM tree.
- **`javax.xml.crypto.dsig.dom.DOMValidateContext`**: directs the **signature reading and verification** process, including the trusted key/`KeySelector` and the **signature node to verify** in the DOM tree.

Both extend **`javax.xml.crypto.dom.DOMCryptoContext`** to share mechanisms for namespace prefixes, ID mapping, base URI, properties, `KeySelector`, and `URIDereferencer`. They are **not** `DocumentBuilder`, do **not** generate keys, and are **not** the digital signature itself. The actual signature is created/read via **`XMLSignatureFactory`** and `XMLSignature`.

**Two core questions:**

1. When signing: "Which key should be used? Where should `<Signature>` be inserted? Which exact element is being protected?"
2. When verifying: "Which `<Signature>` should be read? Which **externally trusted key** should be used? Does the digest of the **exact business data** match?"

Returning `signature.validate(context) == true` is **core cryptographic validation**; it **does not imply** that the signer is authorized to execute the transaction or that the application is consuming the exact element that was signed. You must check **trust policy** and defend against **XML Signature Wrapping (XSW)**.

### Distinguishing Current Packages

| Name | Module | Role |
| --- | --- | --- |
| `XMLSignatureFactory` | `java.xml.crypto` | Creates/reads XML Signatures by mechanism, usually `"DOM"` |
| `XMLSignature` | `java.xml.crypto` | Holds SignedInfo, SignatureValue, KeyInfo; `sign`/`validate` |
| `SignedInfo` | `java.xml.crypto` | Reference details, canonicalization, and signature method |
| `Reference` | `java.xml.crypto` | Identifies digested data via URI and transforms |
| `DOMSignContext` | `java.xml.crypto` | Signing key + DOM signature insertion point |
| `DOMValidateContext` | `java.xml.crypto` | Verification key + DOM signature node |
| `DOMCryptoContext` | `java.xml.crypto` | ID mappings, prefixes, URI dereferencer, properties |
| `DocumentBuilderFactory` | `java.xml` | Securely parses XML into DOM |
| `TransformerFactory` | `java.xml` | Serializes DOM to bytes if needed |

**The `javax.xml.crypto.*` names remain the current Java SE API in Java 17+ and Java SE 25**. Do not speculatively rename these classes to a `jakarta.*` package, and do not rely on SHA-1 examples or obsolete APIs. XML Signature is a **digital signature**, not encryption: signed XML content **does not become confidential**.

## 2. Processing Flow from Signing to Verification

~~~text
          SIGNER                                      RECEIVER
     Document (DOM)                                  XML bytes
          |                                              |
    check schema/ID                               XXE-hardened parser
          |                                              |
   XMLSignatureFactory("DOM")                         Document (DOM)
          |                                              |
    SignedInfo + Reference                   find Signature in right namespace
          |                                              |
     DOMSignContext                              DOMValidateContext
    (PrivateKey, parent)                     (trusted PublicKey, Signature node)
          |                                        + register exact ID
    signContext.setIdAttributeNS                         |
          |                                  factory.unmarshalXMLSignature(ctx)
    xmlSignature.sign(ctx)                                |
          |                                       signature.validate(ctx)
    insert <ds:Signature>                                 |
          |                                   verify SignatureValue and References
     serialize XML                                       |
          |                                 confirm exact data node, trust, business rules
          v                                              v
       SIGNED                                      ACCEPT / REJECT
~~~

**Signing and verification are two distinct contexts.** In the example:
- `DOMSignContext` takes a **`PrivateKey` and a DOM parent element**, and `sign` creates `<Signature>` under that parent.
- `DOMValidateContext` takes a **`PublicKey` and the `<Signature>` element**, after which the factory **unmarshals** and validates the signature.
- `Reference` uses URI `#inv-0001` pointing to the `Invoice Id="inv-0001"` element, **not** to any arbitrary element merely resembling "Invoice".
- `Transform.ENVELOPED` excludes the signature element being inserted from the data during digest calculation, preventing the signature from signing itself.

### Three XML Signature Forms

| Form | Signature placement | Example and notes |
| --- | --- | --- |
| **Enveloped** | `<Signature>` sits **inside the signed data** | E.g., invoice root contains signature; usually needs `Transform.ENVELOPED` |
| **Enveloping** | Signature wraps the signed data, typically in `<Object>` | Data may sit under `<Signature>`; must check exact Reference |
| **Detached** | Signature is separate from the signed data | Reference may point to external file/URI/object; must prevent SSRF, allowlist/disallow external dereferencing |

Choosing the **form** of signature is not determined by the `DOMSignContext` name, but by the **DOM tree, insertion point, and `Reference`/transforms**. The example below uses an **enveloped XML Signature** with a same-document URI, avoiding all external References.

## 3. `DOMSignContext` — Right Insertion Point and Right Signing Key

### Supported Constructors

`DOMSignContext` has these primary constructors:

~~~java
DOMSignContext sign1 = new DOMSignContext(privateKey, parentNode);
DOMSignContext sign2 = new DOMSignContext(
        privateKey, parentNode, nextSiblingNode);

// If using a KeySelector to select the signing key:
DOMSignContext sign3 = new DOMSignContext(keySelector, parentNode);
DOMSignContext sign4 = new DOMSignContext(
        keySelector, parentNode, nextSiblingNode);
~~~

**These are API illustration snippets, not a standalone Java file**: variables `privateKey`, `parentNode`, `nextSiblingNode`, and `keySelector` must be validly created beforehand. The two overloads taking `Key` are suitable when the application already knows the exact private key for signing; the `KeySelector` overloads apply when key selection is managed under another policy.

- `parentNode` is the **DOM node that will contain the generated signature**, not a pre-existing `<Signature>` node.
- When `nextSiblingNode` is **omitted**, `<Signature>` is appended as the **last child** of the parent.
- When `nextSiblingNode` is specified, the signature is inserted **immediately before that sibling node** under the same parent.
- `setParent(Node)`, `getParent()`, `setNextSibling(Node)`, and `getNextSibling()` can be used per the API to adjust configuration before signing.
- `privateKey` belongs to a protected `KeyPair`/keystore/KMS on the signer side. **Never** put the private key inside XML.
- `DOMSignContext` **does not automatically choose which part of the document to protect**. The actual signed data scope lives in `SignedInfo/Reference URI` and `Transforms`.

Signing on root:

~~~java
Element root = document.getDocumentElement();
DOMSignContext signContext = new DOMSignContext(privateKey, root);
signature.sign(signContext);
~~~

This is an in-method snippet requiring prepared `document`, `privateKey`, and `signature`. As a result, the DOM signature is inserted **inside root**, but **only the parts pointed to by `Reference` are digest-checked**. If `Reference` only signs a small `<Payload>`, elements outside `Payload` may remain unprotected even though `<Signature>` is inserted under root.

### Namespace Prefix for the Signature

`DOMCryptoContext.setDefaultNamespacePrefix("ds")` lets the provider use the `ds` prefix when generating XMLDSig elements:

~~~java
DOMSignContext ctx = new DOMSignContext(privateKey, root);
ctx.setDefaultNamespacePrefix("ds");
signature.sign(ctx);
~~~

**The `ds` prefix is only a representation detail**; the standard XML Signature namespace URI is **`http://www.w3.org/2000/09/xmldsig#`**. The validation side must locate the element by URI + local name, e.g., `getElementsByTagNameNS(XMLSignature.XMLNS, "Signature")`, **not** only `getElementsByTagName("ds:Signature")`, because the prefix can vary.

In addition to `<Signature>`'s prefix, **prefix/namespace bindings of the signed data element must be stabilized before signing**. In the demo, root `<inv:Invoice>` is declared as:

~~~java
Element root = doc.createElementNS("urn:demo:invoice", "inv:Invoice");
root.setAttributeNS(XMLConstants.XMLNS_ATTRIBUTE_NS_URI,
        "xmlns:inv", "urn:demo:invoice");
root.setAttribute("Id", "inv-0001");
~~~

This snippet is an **in-method illustration**. Declaring `xmlns:inv` prior to signing prevents the serializer from adding namespace declarations **after the digest has been computed**, which would alter the representation needing canonicalization. With inclusive canonicalization, a namespace context change can alter the digest even when visible text does not change.

**Tested practical note:** an initial version of the example without an explicit namespace binding yielded `SignatureValue=true` yet `Reference=false` after serialize→parse. Once the namespace was declared stably **before `signature.sign`**, both returned `true`. This is an important canonicalization lesson, not a reason to disable digest verification.

### Do Not Reuse `DOMSignContext` Indiscriminately

The Java 25 Javadoc warns that each instance may maintain state associated with a specific signature structure. Using **one `DOMSignContext` for two different `XMLSignature` instances** can result in unpredictable behavior. **Create a dedicated context per operation** with clear parent, key, and ID mappings; do not share mutable contexts across threads.

## 4. `DOMValidateContext` — Signature Node, Verification Key, and Trust Boundary

### Constructors

~~~java
DOMValidateContext validate1 =
        new DOMValidateContext(trustedPublicKey, signatureNode);

DOMValidateContext validate2 =
        new DOMValidateContext(keySelector, signatureNode);
~~~

**These are illustrative snippets**, requiring valid `trustedPublicKey`/`signatureNode`/`keySelector`. The two overloads mean:

- `Key validatingKey`: a known key for verifying the signature, such as a public key from a **truststore/pinned key** or certified under enterprise policy.
- `KeySelector`: a callback selecting a key based on `KeyInfo`/metadata and policy. Even if the XML carries `KeyInfo`, **that does not mean the public key inside it is automatically trustworthy**.
- `signatureNode` must be the **`<Signature>` node to verify** in the DOM; **never** pass the invoice root or `Document` instead of the signature node.
- `setNode(Node)`/`getNode()` manage the validation node. Avoid swapping the node between unmarshal/validate or reusing the context across different signatures.

In practice:

~~~java
NodeList signatures =
        document.getElementsByTagNameNS(XMLSignature.XMLNS, "Signature");
if (signatures.getLength() != 1) {
    throw new SecurityException("Expected exactly one Signature");
}
DOMValidateContext ctx =
        new DOMValidateContext(trustedPublicKey, signatures.item(0));

XMLSignatureFactory factory = XMLSignatureFactory.getInstance("DOM");
XMLSignature signature = factory.unmarshalXMLSignature(ctx);
boolean valid = signature.validate(ctx);
~~~

This is an **in-method illustration** requiring DOM/XMLDSig imports and existing variables. For an application accepting only one signature, **reject 0 or more than 1 `Signature`**; never silently pick `item(0)` when an attacker could inject extra signatures or subtrees. Other applications may allow multiple signatures, but must have a clear "who signs what" policy for **each** signature.

### Do Not Treat the `validate` Boolean as Complete Business Authorization

Suppose a signature is valid on `<Payload Id="p1">` while the application conducts business using an unsigned `<Payload Id="p2">`. Core validation of the signature on `p1` can return **true** while business logic reads the wrong `p2`. This is the common mechanism of **signature wrapping / signed-element confusion**.

Verify:
1. Is the exact signature accepted by the trusted system being validated?
2. Does `Reference URI` match the exact identifier of the payload to process?
3. Is the ID identifier **unique** across the document per schema/policy?
4. Is the payload **consumed** by the application the exact DOM element referenced and protected by the digest?
5. Does the signer key/identity fall within the trust policy for the right tenant/role/issuer/audience?
6. Do namespace, schema, payload location, amount/currency, and XML structure match the business contract?
7. If there are multiple References or Manifests, does policy explicitly specify all data requiring validation?

**XSW defense is not achieved solely via `setIdAttributeNS`**; ID registration is just one step in reference resolution. You must also bind the exact signed node to the data node consumed by code.

## 5. `DOMCryptoContext` and `setIdAttributeNS`: A Detail That Easily Breaks Examples

In DOM, an attribute named `Id` **does not automatically become an XML ID** merely because its name is "Id". Without a DTD/schema or proper ID marking step, `getElementById("inv-0001")` can return null. A same-document `Reference URI="#inv-0001"` can fail when the resolver cannot find the target element.

Both `DOMSignContext` and `DOMValidateContext` inherit:

~~~java
void setIdAttributeNS(
        Element element, String namespaceURI, String localName);
~~~

Example on an **invoice element already selected and checked**:

~~~java
DOMSignContext signCtx = new DOMSignContext(privateKey, invoice);
signCtx.setIdAttributeNS(invoice, null, "Id");
signature.sign(signCtx);

// Receiver side, after parsing and identifying the exact Invoice:
DOMValidateContext valCtx =
        new DOMValidateContext(trustedPublicKey, signatureElement);
valCtx.setIdAttributeNS(invoice, null, "Id");
XMLSignature verified =
        XMLSignatureFactory.getInstance("DOM").unmarshalXMLSignature(valCtx);
boolean ok = verified.validate(valCtx);
~~~

This is an **in-method illustration**, not a standalone runnable file; it assumes valid objects and imports, avoiding registering an ID pulled arbitrarily from unchecked XML.

**Pitfalls to avoid:**

- `namespaceURI=null` is only valid if the `Id` attribute **is not in a namespace**. For `xml:id` or an attribute in a custom namespace, provide the appropriate namespace URI and localName.
- `setIdAttributeNS` registers the ID mapping in the **context**; it does not replace scanning for **duplicate IDs** or verifying XML structure.
- `Reference URI="#inv-0001"` is not equivalent to `Reference URI=""`: an empty URI typically represents the entire root/document per XML Signature rules, whereas `#inv-0001` points to an ID-mapped element.
- `setBaseURI` helps resolve relative URIs when needed, but does not make external URIs safe. This lesson uses only same-document URIs and forbids external resolution.
- Never alter DOM content after signing and expect `Reference` to stay valid. If the invoice needs editing, re-sign with an authorized private key.
- After `XMLSignatureFactory.unmarshalXMLSignature(ctx)`, **do not mutate the DOM beneath the unmarshalled `XMLSignature` object and reuse it**: the `DOMValidateContext` Javadoc states behavior is undefined if the underlying tree is mutated by the caller after `XMLSignature` creation. To test a modified version, **reparse / create a new context + `XMLSignature`**.

## 6. `SignedInfo`, `Reference`, and Canonicalization Are Not the Context's Sole Responsibility

An enveloped XMLDSig document can have the general structure:

~~~xml
<inv:Invoice xmlns:inv="urn:demo:invoice" Id="inv-0001">
  <inv:Amount>125.50</inv:Amount>
  <ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
    <ds:SignedInfo>
      <ds:CanonicalizationMethod Algorithm="..."/>
      <ds:SignatureMethod Algorithm="..."/>
      <ds:Reference URI="#inv-0001">
        <ds:Transforms>
          <ds:Transform Algorithm="...enveloped-signature"/>
        </ds:Transforms>
        <ds:DigestMethod Algorithm="...sha256"/>
        <ds:DigestValue>...</ds:DigestValue>
      </ds:Reference>
    </ds:SignedInfo>
    <ds:SignatureValue>...</ds:SignatureValue>
    <ds:KeyInfo>...</ds:KeyInfo>
  </ds:Signature>
</inv:Invoice>
~~~

This is a **simplified XML diagram**, where `...` denote structural notes, **not** a valid signed XML document. The runnable program later generates actual signature bytes.

- **`Reference`** targets data `#inv-0001`, applies transforms, and computes SHA-256 digest.
- **`SignedInfo`** contains the Reference, signature algorithm, and canonicalization method.
- **`SignatureValue`** is the digital signature over canonicalized `SignedInfo`, here RSA-SHA256.
- **`KeyInfo`** can carry KeyValue/certificate metadata to help find the key, but information from unverified XML **does not grant trust**.

### Canonicalization (C14N)

Visually equivalent XML can differ in namespace bindings, whitespace, attribute order, or encoding when serialized. Canonicalization normalizes a representation for hashing/signing. It does **not** mean you can arbitrarily change whitespace or move nodes after signing and expect the signature to hold: the post-C14N bytes must still match.

In the example, `CanonicalizationMethod.INCLUSIVE` is used to illustrate the rule that namespace declarations must be stabilized prior to signing. In real protocols, select the **canonicalization algorithm matching the profile** (inclusive/exclusive, comments/no-comments) and confirm interoperability across implementations; do not switch algorithms after signing.

### Why Is `Transform.ENVELOPED` Needed?

The signature is inserted into **the exact invoice element** protected by the Reference. If the invoice digest included the `<Signature>` being created, signing would create a circular dependency. The **enveloped-signature transform** strips the relevant signature element from the Reference data prior to computing the digest.

~~~java
Reference reference = factory.newReference(
        "#inv-0001",
        factory.newDigestMethod(DigestMethod.SHA256, null),
        List.of(factory.newTransform(
                Transform.ENVELOPED, (TransformParameterSpec) null)),
        null, null);
~~~

This is an in-method Java 17 snippet, where `factory` is `XMLSignatureFactory`; imports for `List`/`TransformParameterSpec` are required. For a **detached signature** or a signature on an element that does not contain `Signature`, this transform may be unnecessary. Never allow an arbitrary chain of transforms because each transform alters the digested data and expands the attack surface.

### Current Algorithms

The example uses **RSA with SHA-256** and **SHA-256 digest**:

~~~java
SignatureMethod.RSA_SHA256
DigestMethod.SHA256
CanonicalizationMethod.INCLUSIVE
Transform.ENVELOPED
~~~

All are constants present in Java 17+. Never use `SHA1` for new systems: JDK 17+ enables secure validation by default and restricts weak signing/digest algorithms. Choose key sizes/algorithms per security policy, industry profiles, HSM/KMS capabilities, and partner compatibility; the example generates an ephemeral **3072-bit** RSA key pair for testing, **never** storing the private key in XML.

## 7. Complete Java 17+ Program: Sign, Serialize, Reparse, Validate, and Detect Tampering

The **`DomXmlSignatureDemo.java`** example below is standalone, requiring only JDK 17+ with no database/network/external libraries. It models an invoice in namespace `urn:demo:invoice`, generates an RSA key pair, signs the invoice, serializes to XML bytes, and parses **with a secure DOM parser** before validating.

To clearly separate steps, the program:
1. Creates DOM `Invoice Id="inv-0001"` with a namespace declaration **established before signing**.
2. Uses `XMLSignatureFactory.getInstance("DOM")`, `Reference URI="#inv-0001"`, enveloped transform, SHA-256 digest, RSA-SHA256 `SignedInfo`.
3. Inserts the signature via `DOMSignContext(keys.getPrivate(), root)`; registers `Id` on the sign context.
4. Serializes to bytes using a JAXP `Transformer` with external access restrictions.
5. Reparses the XML to simulate the receiver, finds **exactly one** `Signature`, and validates using the **public key passed by the caller** (ignoring `KeyInfo`).
6. `DOMValidateContext.setIdAttributeNS(...)` maps the same-document reference and explicitly enables `secureValidation=true`.
7. Checks **core / SignatureValue / Reference** separately.
8. Edits `Amount` then reparses/verifies with a **fresh context**; verifies `SignatureValue` remains valid while `Reference` fails.
9. Tries a different public key: core validation fails.
10. Adds another element with duplicate `Id`: demo rejects before validation.
11. Tests input with `DOCTYPE`/external entity: secure DOM parser rejects.

**Note:** the demo's duplicate-ID check only counts non-namespaced `Id` attributes with value `inv-0001`; **it is not a complete XSW filter for arbitrary XML**. Production requires defining all permitted ID types/schemas/namespaces, payload structure/business nodes, and stricter trust policies. Keys generated in `main` are for testing only and do not represent real PKI workflows.

Create the complete file:

~~~java
import java.io.*;
import java.security.*;
import java.util.*;
import javax.xml.XMLConstants;
import javax.xml.crypto.dsig.*;
import javax.xml.crypto.dsig.dom.*;
import javax.xml.crypto.dsig.keyinfo.*;
import javax.xml.crypto.dsig.spec.*;
import javax.xml.parsers.*;
import javax.xml.transform.*;
import javax.xml.transform.dom.*;
import javax.xml.transform.stream.*;
import org.w3c.dom.*;
import org.xml.sax.*;
import org.xml.sax.helpers.*;

public final class DomXmlSignatureDemo {
    private static final String NS = "urn:demo:invoice";
    private static final String ID = "inv-0001";

    static DocumentBuilder secureBuilder() throws Exception {
        DocumentBuilderFactory f = DocumentBuilderFactory.newDefaultNSInstance();
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        f.setXIncludeAware(false);
        f.setExpandEntityReferences(false);
        DocumentBuilder builder = f.newDocumentBuilder();
        builder.setErrorHandler(new DefaultHandler() {
            @Override public void fatalError(SAXParseException e) throws SAXException {
                throw e;
            }
        });
        return builder;
    }

    static Document newInvoice() throws Exception {
        Document doc = secureBuilder().newDocument();
        Element root = doc.createElementNS(NS, "inv:Invoice");
        root.setAttributeNS(XMLConstants.XMLNS_ATTRIBUTE_NS_URI, "xmlns:inv", NS);
        root.setAttribute("Id", ID);
        doc.appendChild(root);
        Element amount = doc.createElementNS(NS, "inv:Amount");
        amount.setTextContent("125.50");
        root.appendChild(amount);
        return doc;
    }

    static void sign(Document doc, KeyPair keys) throws Exception {
        XMLSignatureFactory fac = XMLSignatureFactory.getInstance("DOM");
        Reference reference = fac.newReference("#" + ID,
                fac.newDigestMethod(DigestMethod.SHA256, null),
                List.of(fac.newTransform(Transform.ENVELOPED, (TransformParameterSpec)null)),
                null, null);
        SignedInfo signedInfo = fac.newSignedInfo(
                fac.newCanonicalizationMethod(CanonicalizationMethod.INCLUSIVE,
                        (C14NMethodParameterSpec)null),
                fac.newSignatureMethod(SignatureMethod.RSA_SHA256, null),
                List.of(reference));
        KeyInfoFactory kf = fac.getKeyInfoFactory();
        KeyInfo info = kf.newKeyInfo(List.of(kf.newKeyValue(keys.getPublic())));
        XMLSignature signature = fac.newXMLSignature(signedInfo, info);
        Element root = doc.getDocumentElement();
        DOMSignContext context = new DOMSignContext(keys.getPrivate(), root);
        context.setIdAttributeNS(root, null, "Id");
        context.setDefaultNamespacePrefix("ds");
        signature.sign(context);
    }

    static byte[] serialize(Document doc) throws Exception {
        TransformerFactory f = TransformerFactory.newDefaultInstance();
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
        Transformer t = f.newTransformer();
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        t.transform(new DOMSource(doc), new StreamResult(bytes));
        return bytes.toByteArray();
    }

    static Document parse(byte[] bytes) throws Exception {
        return secureBuilder().parse(new ByteArrayInputStream(bytes));
    }

    record Check(boolean core, boolean signatureValue, boolean reference) {}

    static Check validate(Document doc, PublicKey trustedKey) throws Exception {
        Element root = doc.getDocumentElement();
        if (!NS.equals(root.getNamespaceURI())
                || !"Invoice".equals(root.getLocalName())
                || !ID.equals(root.getAttribute("Id"))) {
            throw new SecurityException("Unexpected signed payload");
        }
        int n = 0;
        NodeList all = doc.getElementsByTagName("*");
        for(int i=0;i<all.getLength();i++){
            if(ID.equals(((Element)all.item(i)).getAttribute("Id")))n++;
        }
        if(n!=1)throw new SecurityException("Duplicate Id");
        NodeList signatures = doc.getElementsByTagNameNS(XMLSignature.XMLNS,"Signature");
        if(signatures.getLength()!=1)throw new SecurityException("Expected one Signature");
        DOMValidateContext context = new DOMValidateContext(trustedKey,signatures.item(0));
        context.setIdAttributeNS(root,null,"Id");
        context.setProperty("org.jcp.xml.dsig.secureValidation",Boolean.TRUE);
        XMLSignatureFactory fac = XMLSignatureFactory.getInstance("DOM");
        XMLSignature signature = fac.unmarshalXMLSignature(context);
        if(signature.getSignedInfo().getReferences().size()!=1){
            throw new SecurityException("Unexpected references");
        }
        Reference reference=(Reference) signature.getSignedInfo().getReferences().get(0);
        if(!("#"+ID).equals(reference.getURI())) {
            throw new SecurityException("Unexpected URI");
        }
        boolean core=signature.validate(context);
        return new Check(core,signature.getSignatureValue().validate(context),
                reference.validate(context));
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator gen=KeyPairGenerator.getInstance("RSA");
        gen.initialize(3072);
        KeyPair pair=gen.generateKeyPair();
        Document original=newInvoice();
        sign(original,pair);
        byte[] data=serialize(original);
        Document received=parse(data);
        Check valid=validate(received,pair.getPublic());
        System.out.println("Signature elements: "+
                received.getElementsByTagNameNS(XMLSignature.XMLNS,"Signature").getLength());
        System.out.println("Valid core: "+valid.core());
        System.out.println("Valid SignatureValue: "+valid.signatureValue());
        System.out.println("Valid Reference: "+valid.reference());
        Document changed=parse(data);
        changed.getElementsByTagNameNS(NS,"Amount").item(0).setTextContent("999.99");
        Check tampered=validate(changed,pair.getPublic());
        System.out.println("Tampered core: "+tampered.core());
        System.out.println("Tampered SignatureValue: "+tampered.signatureValue());
        System.out.println("Tampered Reference: "+tampered.reference());
        Check wrongKey=validate(parse(data),gen.generateKeyPair().getPublic());
        System.out.println("Wrong key core: "+wrongKey.core());
        Document duplicate=parse(data);
        Element extra=duplicate.createElementNS(NS,"inv:Other");
        extra.setAttribute("Id",ID);
        duplicate.getDocumentElement().appendChild(extra);
        boolean duplicateRejected=false;
        try {validate(duplicate,pair.getPublic());}
        catch(SecurityException e){duplicateRejected=true;}
        System.out.println("Duplicate Id rejected: "+duplicateRejected);
        String malicious="<!DOCTYPE Invoice [<!ENTITY xxe SYSTEM "
                +"\"file:///blocked.txt\">]><Invoice>&xxe;</Invoice>";
        boolean dtdRejected=false;
        try {parse(malicious.getBytes(java.nio.charset.StandardCharsets.UTF_8));}
        catch(SAXException e){dtdRejected=true;}
        System.out.println("DOCTYPE rejected: "+dtdRejected);
    }
}
~~~

Compile and run with JDK **17 or newer**, in the directory containing `DomXmlSignatureDemo.java`:

~~~bash
javac --release 17 DomXmlSignatureDemo.java
java DomXmlSignatureDemo
~~~

**Exact stdout** verified on **OpenJDK 24.0.2** compiled with `javac --release 17`:

~~~text
Signature elements: 1
Valid core: true
Valid SignatureValue: true
Valid Reference: true
Tampered core: false
Tampered SignatureValue: true
Tampered Reference: false
Wrong key core: false
Duplicate Id rejected: true
DOCTYPE rejected: true
~~~

### Reading Output with Exact Semantics

1. `Signature elements: 1`: the application found **exactly one** `Signature` in the XML Signature namespace. It did **not** search by the literal prefix `ds`.
2. `Valid core: true`: the signature satisfies core rules; verified on a DOM that **was serialized and reparsed**, not merely on the in-memory DOM right after `sign()`.
3. `Valid SignatureValue: true`: RSA-SHA256 verification over `SignedInfo` passes with the right public key.
4. `Valid Reference: true`: SHA-256 digest over the data referenced by `#inv-0001`, after enveloped transform/canonicalization, matches.
5. `Tampered core: false`: changing `Amount` causes the invoice content to no longer match the signed version.
6. `Tampered SignatureValue: true` yet `Tampered Reference: false`: `SignedInfo` and `SignatureValue` themselves did not change; **the Reference's data was altered**, so the digest fails. Calling only `getSignatureValue().validate(...)` would miss XML data tampering.
7. `Wrong key core: false`: a different public key cannot verify the signer's valid RSA signature in the example.
8. `Duplicate Id rejected: true`: application policy rejects immediately upon detecting another element with `Id="inv-0001"`. This is an anti-ambiguity condition, not the entirety of production XSW checks.
9. `DOCTYPE rejected: true`: `DocumentBuilder` is configured to reject DTDs before external entities can be processed along the demo parser path.

**One important detail:** the demo embeds `KeyInfo` with `KeyValue` in the XML to show that XMLDSig can carry public key metadata, **but `validate` uses the `trustedKey` passed by the caller**, completely ignoring `KeyInfo` for key selection. Thus, swapping the public key inside the XML does not make a new signer trusted. In real systems, pinned keys/truststores must be managed outside XML, and key rotation, revocation, and role policies must follow established processes.

### Why Does the Example Generate Key Pairs Dynamically?

Because the file's purpose is to demonstrate `DOMSignContext`/`DOMValidateContext` without requiring PKI, HSM, or real certificates. In production:
- Private keys come from a protected keystore, HSM, or KMS per policy; never embed them in code, logs, or XML.
- Public keys/certificate chains must be verified from a trust anchor, bound to the proper signer identity/role, certificate policy, and signing time.
- The application must distinguish "mathematically valid signature" from "key/certificate authorized to sign this invoice."
- Never let the sender supply a new key via `KeyInfo` and accept it by default.

## 8. Why Must `DOMValidateContext` Point to the Exact `Signature`?

When XML contains multiple signatures or multiple sub-documents, the pattern:

~~~java
NodeList list = doc.getElementsByTagNameNS(
        XMLSignature.XMLNS, "Signature");
DOMValidateContext ctx = new DOMValidateContext(
        trustedPublicKey, list.item(0));
~~~

is **not safe enough** without knowing `list.getLength()`, placement, and what data is signed. An attacker can supply a valid signature that is **unrelated to the payload the application consumes**. The demo code rejects unless there is exactly one `Signature`, and pins the Reference URI to `#inv-0001`.

For more complex XML, select **`Signature` by structure/protocol**, not merely by document-wide NodeList order. Multiple valid signatures may be verified and governed by business policy dictating who may sign what; in that case, each signature uses **a fresh context and `XMLSignature`**.

### `SignatureValue` Differs from `Reference`

XML Signature core validation has two parts:

- **Signature validation:** computes/verifies `SignatureValue` over canonicalized `SignedInfo`, using the selected public key.
- **Reference validation:** dereferences each `Reference URI`, applies transforms, computes the digest, and compares against the signed `DigestValue`.

**Core validation requires both to pass.** `signature.getSignatureValue().validate(ctx) == true` **does not prove the XML payload was not altered**. The `Amount` tampering example produced `Reference` false while `SignatureValue` remained true.

If core fails, inspect individual components for **diagnostics**; never use a single component alone as an acceptance criterion. `Reference.validate` can **cache results** within an `XMLSignature` instance; when the document changes, reparse/create a fresh signature and context before validating, as the Javadoc and example require.

## 9. Key Trust Management: `KeyInfo`, `KeySelector`, and `DOMValidateContext`

### `DOMValidateContext(Key, Node)`

When the caller already knows the exact key to use, this is the least ambiguous option:

~~~java
PublicKey trustedKey = trustedKeyStore.getPublicKeyFor(issuerId);
DOMValidateContext ctx = new DOMValidateContext(trustedKey, signatureNode);
~~~

**This is integration pseudocode**, as `trustedKeyStore.getPublicKeyFor` is not a standard JDK method; real applications use a validated keystore/PKIX/certificate service with issuer→key mappings managed outside XML. Passing the right `PublicKey` enables crypto verification, though it does not yet prove the certificate is unrevoked or authorized for the business object.

### `DOMValidateContext(KeySelector, Node)`

When XML carries `KeyInfo` and the application has a policy to select a key:

~~~java
DOMValidateContext ctx =
        new DOMValidateContext(policyKeySelector, signatureNode);
~~~

`KeySelector` receives context including `KeyInfo`, purpose, algorithm, and `XMLCryptoContext`, and returns a `KeySelectorResult`. It **does not provide a trust policy on its own**: the application must map certificates/KeyName/issuer to trust anchors, check algorithms, key usage, validity, signer authorization, and revocation if required by business rules.

**Never** write a naive selector that "pulls the first `KeyValue` from XML, returns it, and considers identity verified" for externally supplied XML. An attacker can generate their own key pair, sign their own XML, embed their public key in `KeyInfo`, and pass `validate == true` mathematically without being an authorized signer.

### When XML Carries an X.509 Certificate

`KeyInfo` may contain `X509Data`/`X509Certificate`, however:
- You must validate the certificate chain against managed **trust anchors**.
- Check certificate validity at the valid time per business workflow, plus revocation/CRL/OCSP when required by policy.
- Check key usage/extended key usage, subject/issuer/role, and bind the signer to the document.
- JDK XMLDSig is not a PKI service that "automatically verifies all trust conditions" just because you use `DOMValidateContext`.
- For timestamped/long-term validation signatures, distinct standard profiles and retention/evidence strategies are needed.

## 10. Signature Wrapping, Duplicate IDs, and Reference URI

A general attack pattern:

~~~xml
<Envelope>
  <Payload Id="old">Signed old value</Payload>
  <Signature><!-- Reference URI="#old", valid signature --></Signature>
  <Payload Id="new">Malicious value read by the app</Payload>
</Envelope>
~~~

This is an **incomplete non-runnable XMLDSig diagram** for illustration. If code only validates the `Signature` for `old` yet executes payment using payload `new`, the application is vulnerable to **signature wrapping / payload substitution**, even though a `Reference` is cryptographically valid.

**Layered defenses:**

1. Constrain **document shape**/root namespace and signature count per profile.
2. Restrict `Reference URI` to the **same-document, exact ID** allowed by the business protocol; reject arbitrary references.
3. Confirm **unique IDs** across all ID attributes permitted by the schema/protocol; reject XML with multiple candidates for the same URI.
4. `DOMValidateContext.setIdAttributeNS` must register **only the exact application-checked element**, never unconditionally taking the first match.
5. After core validation, the application reads **the exact element proven to belong to the signed Reference**. Never switch to another element merely due to matching localName, broad XPath, or "first child" position.
6. For multiple References, define the expected set, digest methods, transforms, and trust scope; reject extra/missing references if disallowed by the protocol.
7. Verify signer trust/authorization outside XML, avoiding self-asserted trust from embedded `KeyInfo`.
8. Cap parser complexity, reference count, transform count, URI access, and external resources.
9. If XPath/XSLT transforms are permitted in the protocol, maintain a dedicated threat model; never relax `secureValidation` just to "make it work."

**Do not rely solely on Java XMLDSig secure validation checking ID uniqueness**; JDK policies have provider-specific limits, and the application must still verify business payload structure, the exact node, and all ID forms accepted by the parser.

### External URIs and `URIDereferencer`

`DOMCryptoContext.setURIDereferencer(URIDereferencer)` allows customizing how `Reference` URIs (internal or external) are resolved. However, on untrusted XML, a resolver allowing `file:`, `http:`, or `https:` can cause **XXE-like file disclosure, SSRF, or data substitution**.

This lesson/demo only uses `URI="#inv-0001"`, mapped by the context via `setIdAttributeNS`. No network or file URIs are needed. JDK `org.jcp.xml.dsig.secureValidation` applies restrictions by default, including blocking external URI schemes per security policy. Never relax the policy or write a resolver that fetches arbitrary URLs from XML.

If business requirements mandate detached signatures pointing to external resources, there must be an **allowlist and explicit mapping** between the URI and **trusted local bytes**; enforce size/timeout caps, verify digest/identity, and never automatically open sender-controlled paths.

## 11. Secure Validation and XML Parser Security Are Two Separate Layers

### Layer 1: Parsing XML Before Verification

`DOMValidateContext` accepts an **existing DOM node**. If the DOM was built from untrusted XML using a parser that allows DTDs/external entities, an XXE attack can occur **before** you even create `DOMValidateContext`. Thus, the demo builds a hardened parser:

~~~java
DocumentBuilderFactory f = DocumentBuilderFactory.newDefaultNSInstance();
f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
f.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
f.setXIncludeAware(false);
f.setExpandEntityReferences(false);

DocumentBuilder builder = f.newDocumentBuilder();
Document document = builder.parse(inputStream);
~~~

This is an in-method snippet where `inputStream` is owned and closed separately. Security settings depend on the provider; if an essential setting is unsupported, **fail closed** rather than parsing untrusted XML with weak defaults. You must also bound bytes, depth, entity expansion, attributes, parse time, and file/network permissions.

**Never take a `DOMSource` produced by another driver/parser and assume configuring a new `DocumentBuilder` here acts retroactively.** Every parsing/transforming processor must be configured at the exact point where it executes.

### Layer 2: Validating the XML Digital Signature

JDK 17+ enables **XML Signature secure validation mode** by default in the JDK implementation. In the demo, we also set it explicitly:

~~~java
ctx.setProperty("org.jcp.xml.dsig.secureValidation", Boolean.TRUE);
~~~

This mode restricts dangerous constructs such as XSLT transforms, excessive Reference/transform counts, weak algorithms, external URI schemes, small keys, and forms of ID ambiguity per the security policy. Detailed policy settings live in `jdk.xml.dsig.secureValidationPolicy` in `java.security`; exact rules may change across JDK versions/vendors.

**System property note:** `org.jcp.xml.dsig.secureValidation` can also be set at the JVM level; per the Javadoc, the system property value **takes precedence over** the value set on the context. If the system property is set to `false`, `ctx.setProperty(..., Boolean.TRUE)` is not guaranteed to override it. For production, control JVM startup/security properties and test the actual policy; **never** toggle this mode based on user input.

**Do not disable `secureValidation`** via `Boolean.FALSE` just to accept SHA-1 or out-of-policy XML signatures, unless under a strictly evaluated and isolated legacy compatibility exception. For modern Java work, prefer SHA-256 and appropriate key lengths.

### Do Not Assume a Signature Means "Absolute Security"

A valid signature:
- Does not encrypt the data.
- Does not automatically prevent replay of old messages.
- Does not prove the signer holds the current account's permissions.
- Does not automatically validate XML schema/business constraints.
- Does not protect data **outside** the References.
- Does not ensure an embedded certificate is trusted.
- Does not replace authorization, anti-replay nonces/timestamps, audience/tenant binding, and key rotation.

**The application must handle these properties outside `DOMValidateContext`**.

## 12. Signing Data from File/HTTP: Production Operational Order

For XML **created by the application to be signed**:

1. Construct a DOM with stable namespace declarations/ID attributes per schema, and validate domain data.
2. Select the right **private key** via the key management subsystem; never write keys to logs.
3. Choose `XMLSignatureFactory("DOM")`, `SignedInfo`/References, and algorithms matching the profile.
4. Create a `DOMSignContext(privateKey, parent)`, register the ID for the signed target, and pick signature placement.
5. Call `signature.sign(context)`.
6. Serialize XML via Transformer/output with security settings and proper encoding.
7. Never alter signed nodes or namespace context after signing.
8. Transmit XML over a transport channel with required authentication/integrity, logging audit/correlation IDs without exposing private keys.

For XML **received to be verified**:

1. Perform preliminary transport/tenant authentication and apply byte limits.
2. Parse XML using a namespace-aware DOM parser with DTD/XXE disabled and resource limits enforced.
3. Inspect root, namespaces, allowed schema, signature count, and ID uniqueness.
4. From signer/issuer policy, retrieve an **independently trusted public key** or a trust-validating `KeySelector`.
5. Select the exact `<Signature>`, create a new **`DOMValidateContext(trustedKey, signatureNode)`**.
6. Register the exact ID element and set `secureValidation` per policy.
7. Unmarshal via `XMLSignatureFactory.getInstance("DOM")`.
8. Check exact `Reference URI`, permitted transforms/algorithms, signed target, and binding to application data.
9. Call `signature.validate(ctx)`; if false, inspect `SignatureValue` and each `Reference`, and **do not proceed with business logic**.
10. If core valid, proceed with trust/authorization/replay/domain policy, consuming only data **proven to be signed**.
11. Clean up streams and DOM references within scope; never reuse mutable contexts across requests.

**Understanding the DOM choice:** a huge XML document can cause DOM to consume large amounts of RAM. The XML Signature DOM API requires a DOM tree to canonicalize/process references; if untrusted input can be large, enforce file/payload caps before parsing. Do not implicitly assume StAX streaming is used at the `DOMValidateContext` step when the factory mechanism is DOM.

## 13. Common Issues and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `unmarshalXMLSignature` fails | Node is not a valid XML Signature, wrong namespace, malformed constructs | Locate signature via `XMLSignature.XMLNS` and profile structure |
| `DOMValidateContext` receives invoice root | Wrong node passed (must be Signature) | Select the exact `<Signature>` node |
| `getElementById("inv-0001") == null` | `Id` attribute not registered as ID | `setIdAttributeNS` on the exact element during both sign and validate |
| `Reference URI="#..."` fails to resolve | Wrong/duplicate/unmapped ID, out-of-policy URI | Check exact URI, schema, ID mapping |
| `SignatureValue=true`, `Reference=false` | XML data/namespace/digest changed after signing | Check canonicalization/namespace declarations, tampering |
| `SignatureValue=false`, `Reference=true` | Wrong public key or SignedInfo/SignatureValue altered | Check trusted key, signature method, and KeyInfo policy |
| Core valid yet business data is wrong | App read a **different element from the signed one** | Defend against signature wrapping; bind signed node to domain |
| Core valid with attacker-supplied key | KeyInfo was blindly trusted | Truststore/pinned key/PKIX validation outside XML |
| Ref fails after serialize→parse | Serializer added namespace binding or altered signed content | Declare stable namespaces/IDs before sign; test roundtrip |
| Parser calls external URL/file | DTD/XXE not disabled on parser | Harden DocumentBuilderFactory before parsing |
| `secureValidation` disabled despite `setProperty` TRUE | JVM system property override | Control JVM properties and runtime policy |
| SHA-1 signature rejected | Weak algorithms restricted in current JDK | Migrate to current algorithms/profiles |
| XSLT transform rejected | Secure validation policy restricts XSLT | Do not blindly disable policy; review profile |
| XML contains multiple signatures | Picking `item(0)` wrongly or attacker injected extra | Enforce expected count/placement/refs |
| `XMLSignature` behavior changes after mutating DOM | Javadoc warns undefined when tree mutates after unmarshal | Reparse, create fresh context + unmarshalled signature |
| `Reference.validate` does not recompute after first call | Reference caches validation result | Never reuse object after DOM mutation |
| Performance/OOM | Huge input, DOM/transform complexity | Limit size, depth, refs/transforms, deadline |

### Controlled Diagnostics

When `signature.validate(ctx)` returns false, you can run:

~~~java
boolean sigValueOk = signature.getSignatureValue().validate(ctx);
for (Reference ref : signature.getSignedInfo().getReferences()) {
    boolean digestOk = ref.validate(ctx);
    System.out.println("Reference " + ref.getURI() + ": " + digestOk);
}
~~~

This is an **in-method illustration**, strictly for **diagnostics** with a fresh context and signature, policy-allowlisted references, and a sanitized logger. In production, never log raw XML/payloads/certificates/private keys/URIs containing secrets. For attacker-supplied URIs, never run out-of-policy dereferencing merely for diagnostics.

**The two types of "false" have different causes**: a false signature value usually points to `SignedInfo`/key/signature issues, whereas a false reference points to signed data/digest/transforms/resolution issues. If the API throws `XMLSignatureException` instead of returning false (e.g., unsupported transform, resolver error), treat it as a **validation failure**, not a missing optional field to skip.

## 14. Testing `DOMSignContext` and `DOMValidateContext`

### Unit Tests / Deterministic Tests

| Scenario | Expected |
| --- | --- |
| Sign standard invoice, SHA-256/RSA-3072 | Produces exactly one Signature |
| Reparse XML after signing | Core, SignatureValue, Reference all true |
| Modify `Amount` after signing | Core=false, Reference=false |
| Modify `SignedInfo` text or SignatureValue | Core=false or structural exception |
| Use different public key | Core=false |
| Missing Signature | Fail closed |
| Multiple Signatures | Fail closed if profile permits only 1 |
| Missing ID mapping | Reference unresolved, validation fails |
| Duplicate `Id` | App rejects per ID uniqueness policy |
| Reference points to another ID | App rejects even if a valid signature exists elsewhere |
| XML DTD/external entity | Parser rejects, no file read/SSRF |
| External Reference URI | Secure validation/policy rejects |
| SHA-1 / MD5 / small key | Blocked by JDK secure validation policy |
| Namespace prefix changed, URI preserved | Handled via namespace-aware XML (not literal prefix) |
| Namespace binding changed after sign | Can cause digest failure; test serializers |
| Whitespace formatting after sign | Accepted only if canonical bytes still match |
| Reuse DOMValidateContext for another signature | **Do not do this**, create separate instance |
| XML has another unsigned payload | Application does not mistakenly read data outside signed Reference |
| KeyInfo contains attacker public key | Does not grant trust unless verified by truststore/PKIX |
| Expired/revoked/wrong-role certificate | Reject per PKI/business policy |
| Replay old signed invoice | Reject per nonce/sequence/time policy if required by app |
| Huge XML / too many References | Resource quotas and secureValidation apply |
| Invalid/malformed XML | Parser fails, does not reach business logic |

### Cross-Provider Integration and Interoperability

JDK `XMLSignatureFactory.getInstance("DOM")` uses the JCA provider framework; even with identical algorithm URIs, exchanging messages with partners can expose differences in canonicalization, namespace propagation, DTD handling, or supported transforms. You should:
- Test with the production JDK/crypto provider version, external partners, and profile canonicalization algorithm.
- Use test fixtures signed by independent **test keys**; never commit or ship real private keys.
- Verify XML output via serialize→parse→validate, rather than only calling validate on a freshly signed DOM.
- Test multi-CA certificates, key rotation, trust revocation, and role/issuer checks.
- Test XML signatures using algorithms supported by the provider yet disallowed by policy (algorithm agility).
- Avoid sharing an `XMLSignatureFactory` instance across threads unless the provider guarantees thread safety for non-static methods; scope per context or synchronize per docs.
- Set validation deadlines/size quotas to prevent resource exhaustion from XMLs with many references or transforms.

**The tests in Section 7 only verify using an in-process ephemeral key pair**; they do not prove an enterprise has established trust anchors, PKIX path validation, or anti-replay policies.

## 15. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "DOMSignContext is the digital signature." | It is the **context providing the key and DOM insertion point** for `XMLSignature` |
| "DOMValidateContext automatically authenticates the signer." | It supplies the key/selector and signature node; **trust is managed by the application** |
| "`DOMSignContext(privateKey, root)` signs everything in the file." | Signing scope is governed by References/Transforms |
| "`DOMValidateContext(publicKey, root)` is right." | The node argument must be the **Signature element** |
| "Public keys embedded in KeyInfo are definitely trusted." | An attacker can embed their own public key |
| "Reference URI points by tag name." | Internal URIs rely on ID mapping; `setIdAttributeNS` is critical |
| "Attribute `Id` is automatically an ID." | It must be registered by DOM/parser/context per schema/ID policy |
| "Allow duplicate IDs and just take the first element." | Causes signed-element ambiguity/XSW |
| "A core-valid signature means the app uses the right payload." | Must bind signed Reference to business element |
| "SignatureValue=true means the XML content was not modified." | Reference digest can still be false |
| "Canonicalization allows arbitrary namespace changes after signing." | Namespace context can alter the digest |
| "Serializer changing namespace prefixes never matters in any profile." | Not guaranteed; test C14N and XML representation |
| "Enveloped transform is an XXE defense." | It removes the signature from digested data; it does **not** prevent XXE |
| "Secure XMLDSig validation automatically protects the preceding XML parser." | The parser needs independent security configuration |
| "Disabling secureValidation for compatibility is always safe." | Can re-enable weak algorithms/external URIs |
| "RSA-SHA256 provides encryption." | Signatures protect integrity/authentication, not XML secrecy |
| "One DOMValidateContext works for all signatures." | Javadoc warns instance state is not portable across reuses |
| "After unmarshal, you can mutate the tree and keep validating." | Undefined behavior, plus caching; reparse/re-unmarshal |
| "Valid schema implies permission to sign." | Authorization/issuer/tenant/role are policies outside schema |
| "A valid signature prevents replay." | Nonce/timestamp/sequence and out-of-signature validation are required |
| "DOM signatures automatically stream on huge files." | DOM-based implementations require a DOM tree and need quotas |

## 16. Self-Check Questions

1. **What is `DOMSignContext`?** The DOM context for signature creation, holding the signing key/`KeySelector` and insertion location.
2. **What is `DOMValidateContext`?** The DOM context for unmarshalling/validating a signature, holding the verification key/`KeySelector` and the Signature node.
3. **What class do both inherit from?** `DOMCryptoContext`.
4. **Where does `DOMSignContext(key, parent)` insert the signature?** By default, as the last child of `parent`.
5. **How do you insert before a sibling?** Use the overload taking `nextSibling` or `setNextSibling`.
6. **When validating, should Node be root or Signature?** The `<Signature>` node.
7. **API to create/read XMLSignature under the DOM mechanism?** `XMLSignatureFactory.getInstance("DOM")`.
8. **Method to finalize signature generation?** `signature.sign(signContext)`.
9. **Method to unmarshal a signature?** `factory.unmarshalXMLSignature(validateContext)`.
10. **Core validation method?** `signature.validate(validateContext)`.
11. **What does `SignatureValue=true, Reference=false` mean?** `SignedInfo` verified, but the referenced data/digest mismatched.
12. **Why not blindly trust a key from KeyInfo?** Sender-supplied XML can carry an attacker's public key.
13. **What does `setIdAttributeNS` do?** Registers the ID attribute for a specific DOM element on the context.
14. **What does URI `#inv-0001` protect?** The data of the exact element with registered ID `inv-0001`, after transforms.
15. **When is `Transform.ENVELOPED` used?** When the signature sits inside the signed content itself, to avoid digesting it.
16. **Why must namespaces be stabilized before signing?** C14N/digest can change if a serializer inserts declarations later.
17. **Should SHA-1 be used for new XML signatures?** No; modern JDKs block/restrict it in secure validation.
18. **Does `DOMValidateContext` automatically block XXE from the parser?** No, the DOM parser must be configured prior to parsing.
19. **What is `org.jcp.xml.dsig.secureValidation`?** A JDK property restricting dangerous constructs/algorithms during XMLDSig validation.
20. **Can a system property override the context property?** Yes, per Javadoc; runtime config must be controlled.
21. **Does an XML signature prevent replay?** Not automatically; nonce/sequence/time business policies are required.
22. **Why not reuse a context when validating another signature?** State is tied to the signature and Javadoc warns of unpredictable behavior.
23. **What should be done when duplicate IDs are detected?** Reject the document or enforce strict schema rules; never pick the first match.
24. **Is core validation true enough to authorize a payment?** No; trust/role, business constraints, and signed-element binding are required.
25. **After editing the DOM, should validate be called again on the same object?** No; reparse, create a new context, and re-unmarshal.
26. **Where is the private key used in the example?** Only in `DOMSignContext` on the signing side; the receiver uses a trusted public key.
27. **Why does the demo serialize→parse?** To test canonicalization/namespace bindings and real receiver-side data.
28. **Why not use a broad XPath to grab the "first Amount" after validation?** It could select an element outside the signed Reference and suffer XSW.
29. **If detached external references are needed, what must be added?** Allowlist/controlled dereferencer, size/time/resource limits, and trust.
30. **Where are the current XML Signature APIs located?** Module `java.xml.crypto`, packages `javax.xml.crypto.dsig` and `javax.xml.crypto.dsig.dom`.

## 17. Current Official References

- [Java SE 25 — DOMSignContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml.crypto/javax/xml/crypto/dsig/dom/DOMSignContext.html): signing key/KeySelector constructors, parent/nextSibling, context lifecycle.
- [Java SE 25 — DOMValidateContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml.crypto/javax/xml/crypto/dsig/dom/DOMValidateContext.html): validation key/KeySelector, Signature node, default secureValidation, reuse/mutation warnings.
- [Java SE 25 — DOMCryptoContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml.crypto/javax/xml/crypto/dom/DOMCryptoContext.html): `setIdAttributeNS`, prefixes, properties, base URI, and URIDereferencer.
- [Java SE 25 — XMLSignatureFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignatureFactory.html): DOM mechanism, newSignedInfo/newReference/newXMLSignature, unmarshal.
- [Java SE 25 — XMLSignature](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignature.html): `sign`, `validate`, `SignatureValue`.
- [Java SE 25 — Reference](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml.crypto/javax/xml/crypto/dsig/Reference.html): URI, transforms, digest validation, and cached validation results.
- [Java SE 25 — KeySelector](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml.crypto/javax/xml/crypto/KeySelector.html): selecting keys from KeyInfo/policy.
- [Java SE 25 — DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html): namespace-aware DOM parsing and XXE hardening.
- [Oracle Java SE 25 — XML Digital Signature API Overview and Tutorial](https://docs.oracle.com/en/java/javase/25/security/java-xml-digital-signature-api-overview-and-tutorial.html): XML signature forms, DOMSignContext/DOMValidateContext, secure validation policy, signing and verification examples.
- [Oracle Java SE 25 — JAXP Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html): FSP, external DTD/schema/stylesheet access, and resource limits.
- [W3C — XML Signature Syntax and Processing 1.1](https://www.w3.org/TR/xmldsig-core1/): standard Reference URI, SignedInfo, Transforms, SignatureValue, KeyInfo.
- [W3C — Canonical XML 1.1](https://www.w3.org/TR/xml-c14n11/): canonicalization and namespace/attribute normalization scenarios.

**Remember:** `DOMSignContext` specifies the **signing key and insertion location** in the DOM; `DOMValidateContext` specifies the **trusted key and signature node to verify**. Neither replaces choosing the right `Reference URI`, registering unique IDs, stabilizing canonicalization, checking **core = SignatureValue + References**, hardening the DOM parser against XXE, and binding the **exact signed element** to business data. For untrusted XML, a mathematically valid signature is just one layer in authentication, integrity, and authorization.
