# Testing XML Signatures: Content Tampering, Wrong Keys, and Unexpected References (Java 17+)

## 1. Why Might "XMLSignature.validate() Returns True" Still Be Insufficient?

In systems exchanging e-invoices, contracts, business messages, or XML vouchers, digital signatures verify the **integrity of referenced data** and the validity of the signature over `SignedInfo`. However, a message can be **mathematically validly signed while failing to protect the exact business element the application intends to use**. That is why XML Signature testing cannot consist solely of a "happy path" and a single `signature.validate(context)` call.

Three core test groups:

1. **Tampering with signed content:** changing the amount or order ID while keeping the signature unchanged. Expected: the `Reference` digest mismatches, so core validation fails. `SignatureValue` itself may remain **true** because `SignedInfo` was not edited.
2. **Wrong verification key:** using a public key that does not correspond to the signing private key. Expected: `SignatureValue` fails; `Reference` may remain true because XML content did not change. Do not confuse this with "corrupted file" — those are two distinct conditions.
3. **Unexpected reference:** XML has a **completely valid** RSA-SHA256 signature, yet `Reference URI` points to `<Memo>` instead of `<Invoice>`, or includes an extra `Reference` disallowed by the protocol. Expected: **core may be true**, yet **business verification must reject** before consuming data.

Accompanying scenarios:
- **External Reference URI** such as `https://example.invalid/untrusted`: reject **before dereferencing**; never open network/files just to test whether a signature validates.
- **Duplicate ID / signature wrapping:** reject when multiple nodes can match the business ID, or when the data consumed by the app is not the data that was signed.
- **DTD/XXE:** block at the **DOM parser stage**, because `DOMValidateContext` is not a defense for an XML parser that ran earlier.
- **XMLSignature/Reference cache:** when testing modified data, use a **fresh DOM and fresh `DOMValidateContext`**; never mutate the DOM and re-call on an `XMLSignature` that already cached its result.

In current Java SE, supported APIs belong to **`java.xml.crypto`** and **`java.xml`**. The examples use Java **17+**, `javax.xml.crypto.dsig.XMLSignature`, `XMLSignatureFactory`, `DOMSignContext`, and `DOMValidateContext`. `javax.xml.crypto.*` is the right package in Java SE 25; no legacy XMLDSig library is needed.

## 2. Testing Model: Three Conditions That Must All Pass

~~~text
          Received XML (bytes)
                   |
             Secure DOM parser
                   |
               XML structure?
                   |
              ID identification?
                   |
              1 Signature?
                   |
        DOMValidateContext(trustedKey, Signature)
                   |
          XMLSignatureFactory.unmarshal
                   |
          Check signed policy:
          Reference URI / Reference count /
          algorithms / transforms
                   |
            Allowed URIs only
                   |
            Core XMLDSig validate
              /             \
    SignatureValue        Reference digest(s)
       valid?                  valid?
              \             /
                both valid?
                   |
          Key trust / authorization
                   |
       exact signed business element?
                   |
             ACCEPT / REJECT
~~~

A result unit should clearly distinguish:

| Status | Meaning | Business Acceptance? |
| --- | --- | --- |
| `SignatureValue=true` | Signature over canonicalized `SignedInfo` verifies with current public key | **Insufficient** |
| `Reference=true` | Digest of `Reference` data after transforms matches | **Insufficient** |
| `core=true` | XML Signature core validation passes, including SignatureValue and References | **Insufficient** |
| `core=true, policy=false` | Signature is mathematically valid yet signed the wrong element, wrong Reference set, or failed key identity policy | **No** |
| `evaluated=false` | Validator intentionally **skipped crypto/dereferencing** because URI, algorithm, or structure was disallowed | **No** |
| `accepted=true` | Core is valid **and** application policy confirms trusted key, exact signed target, structure, IDs, Reference count, algorithms | **Yes**, if other business rules also pass |

**Never equate "not evaluated" with "evaluated and failed."** In the runnable example in Section 6, `Verdict.evaluated` separates the two states. The external URI case rejected before cryptographic validation returns `evaluated=false`; it sends zero network requests and draws no conclusion about the external digest value.

### Why Are `SignatureValue` and `Reference` Independent?

`SignedInfo` contains the list of `Reference URI`s and computed digests. `SignatureValue` is the private-key signature over canonicalized `SignedInfo`. Therefore:

~~~text
Original Invoice: amount = 125.50
Reference digest on #invoice-42 -> D1
SignedInfo holds D1
PrivateKey signs SignedInfo -> SignatureValue S

Attacker edits amount = 999.99, leaves SignedInfo/S intact:
    SignatureValue S still matches SignedInfo -> true
    Actual Reference digest D2 != D1 -> false
    XMLSignature.validate(...) -> false
~~~

Conversely, using a different public key still reads and hashes the XML to D1, so `Reference=true`, yet that public key cannot verify signature S, so `SignatureValue=false`.

**A critical bug** is calling only:

~~~java
boolean ok = signature.getSignatureValue().validate(context);
~~~

and treating it as "XML content is intact." That method **only** checks `SignatureValue`. To confirm XMLDSig core, call **`signature.validate(context)`** on the configured context; for diagnostics, inspect each `Reference.validate(context)` as well, yet **never** rely on them individually instead of core+policy.

## 3. Minimum Test Matrix for XML Signatures

| Test ID | Input/Modification | SignatureValue | Reference(s) | Core | Expected Policy |
| --- | --- | --- | --- | --- | --- |
| T0 | Intact XML, trusted key, right URI | true | true | true | **ACCEPT** |
| T1 | Edit `Amount` of signed invoice | true | false | false | REJECT |
| T2 | Use different public key | false | true | false | REJECT |
| T3 | Validly sign `#memo-7` instead of `#invoice-42` | true | true | true | **REJECT** |
| T4 | Sign both `#invoice-42` and `#memo-7` when contract allows only 1 Reference | true | true | true | **REJECT** |
| T5 | Change URI to `https://example.invalid/untrusted` | Not run | Not run | Not run | **REJECT before dereferencing** |
| T6 | Add node with duplicate `Id="invoice-42"` | Not run | Not run | Not run | **REJECT structurally** |
| T7 | XML with DTD/external entity | Not parsed into DOM | Not run | Not run | **REJECT at parser** |

**Table scope:** the true/false outcomes for `SignatureValue`/`Reference` are **expectations of the specific test program** below, which mutates one condition at a time and starts from a validly generated signature. There is no universal rule that *every* modified document keeps `SignatureValue` true: if `SignedInfo` or `SignatureValue` itself is altered, `SignatureValue` fails; if parts **outside Reference** are altered, core can stay true and business policy must address it.

T3 and T4 are especially crucial: signing the wrong element can stem from misconfiguration, wrong ID mapping, untrusted external XML, or signature-wrapping/payload-confusion. An application must never approve an invoice record merely because **a valid signature exists somewhere in the XML**.

## 4. Designing Test Documents with Clear Boundaries

The example has a root `Envelope` containing two elements:

~~~xml
<d:Envelope xmlns:d="urn:demo:documents">
  <d:Invoice Id="invoice-42">
    <d:Amount>125.50</d:Amount>
  </d:Invoice>
  <d:Memo Id="memo-7">Unrelated note</d:Memo>
  <!-- XML Signature is inserted as the third child of Envelope -->
</d:Envelope>
~~~

This is a **pre-signing structural diagram**, not full XML output. The runnable program:
- Registers both `Id` attributes on the context via `setIdAttributeNS(element, null, "Id")`.
- Builds `Reference URI="#invoice-42"` for the valid case; builds `#memo-7` or two References for negative tests.
- Places the signature under `Envelope`, **outside `Invoice`** and `Memo`. Because `Signature` does not sit inside the referenced `Invoice` element, this case **does not need `Transform.ENVELOPED`**.
- Uses **SHA-256** for digest and **RSA-SHA256** for signature, with inclusive canonicalization.
- Declares namespace prefix `d` **before signing**, preventing the serializer from adding namespace context after digest generation.
- After signing, serializes to bytes and **parses a fresh DOM** prior to validation. This is vital for catching canonicalization/namespace bugs often missed by unit tests operating on a single DOM.

**This is a same-document signature placed outside the signed element**, not an enveloped signature example inside `Invoice`. If the signature were inserted **inside** the referenced element (enveloped signature), you would need to consider `Transform.ENVELOPED` to strip the signature from the data prior to digesting. Do not blindly copy this example's transforms across all XMLDSig layouts.

### Who Owns Trust?

In the test, `KeyPairGenerator` generates an RSA key pair; the private key is used only in `DOMSignContext`. When verifying, the caller supplies `signer.getPublic()` or an intentionally wrong public key; **there is no `KeyInfo` in the XML**. This clarifies the rule: applications **never trust arbitrary public keys supplied by the XML itself**.

In production, trusted keys typically come from a keystore/truststore, PKIX certificate path, or KMS/PKI system with verified identity/role. `SignatureValue=true` under an arbitrary sender-supplied public key is insufficient to authenticate the signer.

## 5. Current APIs and Invariants to Verify

### `DOMSignContext` and `DOMValidateContext`

~~~java
DOMSignContext signing =
        new DOMSignContext(privateKey, envelopeElement);
signing.setIdAttributeNS(invoiceElement, null, "Id");
xmlSignature.sign(signing);

// Receiver must create a NEW context after parsing:
DOMValidateContext verification =
        new DOMValidateContext(trustedPublicKey, signatureElement);
verification.setIdAttributeNS(invoiceElement, null, "Id");
verification.setProperty(
        "org.jcp.xml.dsig.secureValidation", Boolean.TRUE);
XMLSignature parsed = factory.unmarshalXMLSignature(verification);
boolean core = parsed.validate(verification);
~~~

This is an **in-method illustration** with `privateKey`, `envelopeElement`, `invoiceElement`, `signatureElement`, `xmlSignature`, and `factory` initialized and their classes imported. It cannot run standalone. When signing, the context targets the parent where the signature is inserted; when verifying, the context targets the **Signature node itself**.

`setIdAttributeNS` helps same-document `Reference URI="#..."` locate the exact element. In DOM, an attribute named `Id` does not automatically become an ID merely from its name; the context needs explicit mapping. That **does not replace** checking ID **uniqueness**, element placement, or XML schema: an attacker could inject extra attributes/nodes with the same name causing code to select the wrong element.

### `XMLSignature.validate` Caches Results

The Java SE 25 Javadoc states:
- `XMLSignature.validate(context)` computes core validation **on the first call** on that object; subsequent calls return the **cached result**.
- `XMLSignature.SignatureValue.validate(context)` also caches.
- `Reference.validate(context)` computes digest validation only on the first call, returning the cached result afterward.

**Therefore negative tests must reparse bytes** or create a fresh DOM/`DOMValidateContext`/unmarshalled `XMLSignature` for each case. Never write:

~~~java
boolean first = signature.validate(context);
amountElement.setTextContent("999.99");
boolean second = signature.validate(context); // May return cached result!
~~~

This is an **annotated anti-pattern**, not a reliable test. In the runnable example, each case calls `parse(goodBytes)` to obtain a fresh DOM tree, or builds a fresh signed fixture from scratch. Every test case is isolated.

### `Reference URI`, Count, and Algorithm Policy

An invoice profile may mandate **exactly one Reference**:

~~~java
List<? extends Reference> refs = signature.getSignedInfo().getReferences();
if (refs.size() != 1
        || !"#invoice-42".equals(refs.get(0).getURI())) {
    throw new SecurityException("Unexpected Reference");
}
~~~

In-method illustration, assuming objects already exist. **Never** treat "at least one Reference points to the right invoice" as sufficient if the profile forbids extra references; a signature with an additional Reference to unrelated data stays core-valid yet violates the protocol structure. For profiles requiring multiple References, define an **exact allowlist over URI/algorithm/transforms/targets** rather than applying a single-Reference rule universally.

The test design **refuses external URIs**. Before calling `signature.validate(context)` or `ref.validate(context)`, constrain references per trust policy. External data requires a dedicated allowlist/bounded resolver if truly mandatory; never let `URIDereferencer` fetch arbitrary `file:`/`http:`/`https:`.

## 6. Runnable Java 17+ Program: Full Negative Test Suite

Create **`XmlSignatureAdversarialTests.java`**. Requires only JDK 17+, with no Maven, Bouncy Castle, internet, certificate files, or database. The code uses Java `record`, `DOM`, `javax.xml.crypto.dsig`, `JAXP`, and JDK RSA.

**Principles in the code:**
- `secureBuilder()` forbids DTD/external entities and enables namespace awareness.
- `sign(...)` signs URIs specified by the **test suite**.
- `serialize(...)` and `parse(...)` simulate bytes transferred between signer and verifier.
- `checkStructure(...)` enforces exact root, exact node count, exact ordering, and unique IDs per the small profile.
- `verify(...)` unmarshals under `secureValidation` and **cryptographically evaluates only** internal URIs **`#invoice-42`** or **`#memo-7`** known to the fixture; any other URI returns `evaluated=false`, **without dereferencing**.
- **Stricter business policy:** accepts only **exact one `Reference URI="#invoice-42"`**.
- `main` runs 8 scenarios on isolated fixtures: valid, tamper, wrong key, wrong target, extra ref, external URI, duplicate ID, DOCTYPE.

**Use `#memo-7` strictly in test-only cryptographic evaluation** to *prove core=true yet business-invalid*. Production must never keep a "broad test allowlist" that might accidentally accept `Memo`; final acceptance permits only `Invoice`.

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.util.ArrayList;
import java.util.List;
import javax.xml.XMLConstants;
import javax.xml.crypto.dsig.CanonicalizationMethod;
import javax.xml.crypto.dsig.DigestMethod;
import javax.xml.crypto.dsig.Reference;
import javax.xml.crypto.dsig.SignatureMethod;
import javax.xml.crypto.dsig.SignedInfo;
import javax.xml.crypto.dsig.XMLSignature;
import javax.xml.crypto.dsig.XMLSignatureFactory;
import javax.xml.crypto.dsig.dom.DOMSignContext;
import javax.xml.crypto.dsig.dom.DOMValidateContext;
import javax.xml.crypto.dsig.spec.C14NMethodParameterSpec;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamResult;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;
import org.xml.sax.helpers.DefaultHandler;

public final class XmlSignatureAdversarialTests {
    private static final String NS = "urn:demo:documents";
    private static final String INVOICE_ID = "invoice-42";
    private static final String MEMO_ID = "memo-7";

    record Verdict(
            boolean evaluated, boolean core,
            boolean signatureValue, boolean references,
            boolean accepted) {
        static Verdict rejectedBeforeCrypto() {
            return new Verdict(false, false, false, false, false);
        }
    }

    static DocumentBuilder secureBuilder() throws Exception {
        DocumentBuilderFactory factory = DocumentBuilderFactory.newDefaultNSInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setErrorHandler(new DefaultHandler() {
            @Override public void fatalError(SAXParseException error)
                    throws SAXException {
                throw error;
            }
        });
        return builder;
    }

    static Document createDocument() throws Exception {
        Document doc = secureBuilder().newDocument();
        Element root = doc.createElementNS(NS, "d:Envelope");
        root.setAttributeNS(XMLConstants.XMLNS_ATTRIBUTE_NS_URI, "xmlns:d", NS);
        doc.appendChild(root);

        Element invoice = doc.createElementNS(NS, "d:Invoice");
        invoice.setAttribute("Id", INVOICE_ID);
        Element amount = doc.createElementNS(NS, "d:Amount");
        amount.setTextContent("125.50");
        invoice.appendChild(amount);
        root.appendChild(invoice);

        Element memo = doc.createElementNS(NS, "d:Memo");
        memo.setAttribute("Id", MEMO_ID);
        memo.setTextContent("Unrelated note");
        root.appendChild(memo);
        return doc;
    }

    static void sign(Document doc, KeyPair signer, String... referenceUris)
            throws Exception {
        XMLSignatureFactory f = XMLSignatureFactory.getInstance("DOM");
        List<Reference> refs = new ArrayList<>();
        for (String uri : referenceUris) {
            refs.add(f.newReference(uri,
                    f.newDigestMethod(DigestMethod.SHA256, null),
                    null, null, null));
        }
        SignedInfo info = f.newSignedInfo(
                f.newCanonicalizationMethod(CanonicalizationMethod.INCLUSIVE,
                        (C14NMethodParameterSpec) null),
                f.newSignatureMethod(SignatureMethod.RSA_SHA256, null),
                refs);
        XMLSignature signature = f.newXMLSignature(info, null);

        Element root = doc.getDocumentElement();
        Element invoice = (Element) doc.getElementsByTagNameNS(NS, "Invoice").item(0);
        Element memo = (Element) doc.getElementsByTagNameNS(NS, "Memo").item(0);
        DOMSignContext context = new DOMSignContext(signer.getPrivate(), root);
        context.setIdAttributeNS(invoice, null, "Id");
        context.setIdAttributeNS(memo, null, "Id");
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

    static Element only(Document d, String namespace, String localName) {
        NodeList nodes = d.getElementsByTagNameNS(namespace, localName);
        if (nodes.getLength() != 1) {
            throw new SecurityException("Expected exactly one " + localName);
        }
        return (Element) nodes.item(0);
    }

    static void checkStructure(Document doc, Element invoice, Element memo,
                               Element signature) {
        Element root = doc.getDocumentElement();
        if (!NS.equals(root.getNamespaceURI())
                || !"Envelope".equals(root.getLocalName())
                || invoice.getParentNode() != root
                || memo.getParentNode() != root
                || signature.getParentNode() != root
                || !INVOICE_ID.equals(invoice.getAttribute("Id"))
                || !MEMO_ID.equals(memo.getAttribute("Id"))
                || root.getElementsByTagNameNS(NS, "Amount").getLength() != 1) {
            throw new SecurityException("Unexpected document structure");
        }
        int invoiceIds = 0, memoIds = 0;
        NodeList elements = doc.getElementsByTagName("*");
        for (int i = 0; i < elements.getLength(); i++) {
            Element e = (Element) elements.item(i);
            if (INVOICE_ID.equals(e.getAttribute("Id"))) invoiceIds++;
            if (MEMO_ID.equals(e.getAttribute("Id"))) memoIds++;
        }
        if (invoiceIds != 1 || memoIds != 1) {
            throw new SecurityException("Duplicate or missing Id");
        }
        // Strict profile: exactly three root element children in this order.
        Element first = null, second = null, third = null;
        int count = 0;
        for (Node n = root.getFirstChild(); n != null; n = n.getNextSibling()) {
            if (n.getNodeType() == Node.ELEMENT_NODE) {
                if (++count == 1) first = (Element) n;
                if (count == 2) second = (Element) n;
                if (count == 3) third = (Element) n;
            } else if (n.getNodeType() == Node.TEXT_NODE
                    && !n.getTextContent().isBlank()) {
                throw new SecurityException("Unexpected root text");
            }
        }
        if (count != 3 || first != invoice || second != memo
                || third != signature) {
            throw new SecurityException("Unexpected root children");
        }
    }

    static Verdict verify(Document doc, PublicKey trustedKey) throws Exception {
        Element invoice = only(doc, NS, "Invoice");
        Element memo = only(doc, NS, "Memo");
        Element signatureNode = only(doc, XMLSignature.XMLNS, "Signature");
        checkStructure(doc, invoice, memo, signatureNode);

        DOMValidateContext context = new DOMValidateContext(trustedKey, signatureNode);
        context.setProperty("org.jcp.xml.dsig.secureValidation", Boolean.TRUE);
        context.setIdAttributeNS(invoice, null, "Id");
        context.setIdAttributeNS(memo, null, "Id");

        XMLSignatureFactory f = XMLSignatureFactory.getInstance("DOM");
        XMLSignature signature = f.unmarshalXMLSignature(context);
        SignedInfo info = signature.getSignedInfo();
        List<Reference> references = new ArrayList<>();
        for (Object item : info.getReferences()) {
            references.add((Reference) item);
        }

        if (!SignatureMethod.RSA_SHA256.equals(
                    info.getSignatureMethod().getAlgorithm())
                || !CanonicalizationMethod.INCLUSIVE.equals(
                    info.getCanonicalizationMethod().getAlgorithm())
                || references.isEmpty()) {
            return Verdict.rejectedBeforeCrypto();
        }

        // A test-only allowlist: safely evaluate signatures on either local
        // element; business policy BELOW accepts only invoice-42.
        for (Reference ref : references) {
            String uri = ref.getURI();
            if ((!("#" + INVOICE_ID).equals(uri)
                    && !("#" + MEMO_ID).equals(uri))
                    || !DigestMethod.SHA256.equals(
                            ref.getDigestMethod().getAlgorithm())
                    || !ref.getTransforms().isEmpty()) {
                // Never dereference an unfamiliar/file/HTTP URI.
                return Verdict.rejectedBeforeCrypto();
            }
        }

        boolean core = signature.validate(context);
        boolean value = signature.getSignatureValue().validate(context);
        boolean allDigests = true;
        for (Reference ref : references) {
            allDigests &= ref.validate(context);
        }
        boolean exactInvoiceOnly = references.size() == 1
                && ("#" + INVOICE_ID).equals(references.get(0).getURI());

        return new Verdict(true, core, value, allDigests,
                core && value && allDigests && exactInvoiceOnly);
    }

    static byte[] signed(KeyPair signer, String... uris) throws Exception {
        Document d = createDocument();
        sign(d, signer, uris);
        return serialize(d);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072);
        KeyPair signer = generator.generateKeyPair();
        byte[] good = signed(signer, "#" + INVOICE_ID);

        Verdict valid = verify(parse(good), signer.getPublic());
        System.out.println("baseline core: " + valid.core());
        System.out.println("baseline accepted: " + valid.accepted());

        Document tampered = parse(good);
        only(tampered, NS, "Amount").setTextContent("999.99");
        Verdict changed = verify(tampered, signer.getPublic());
        System.out.println("tampered SignatureValue: " + changed.signatureValue());
        System.out.println("tampered Reference: " + changed.references());
        System.out.println("tampered accepted: " + changed.accepted());

        PublicKey other = generator.generateKeyPair().getPublic();
        Verdict wrong = verify(parse(good), other);
        System.out.println("wrong key SignatureValue: " + wrong.signatureValue());
        System.out.println("wrong key Reference: " + wrong.references());
        System.out.println("wrong key accepted: " + wrong.accepted());

        Verdict wrongTarget = verify(
                parse(signed(signer, "#" + MEMO_ID)), signer.getPublic());
        System.out.println("wrong target core: " + wrongTarget.core());
        System.out.println("wrong target accepted: " + wrongTarget.accepted());

        Verdict extraRef = verify(parse(signed(signer,
                "#" + INVOICE_ID, "#" + MEMO_ID)), signer.getPublic());
        System.out.println("extra reference core: " + extraRef.core());
        System.out.println("extra reference accepted: " + extraRef.accepted());

        Document external = parse(good);
        Element ref = only(external, XMLSignature.XMLNS, "Reference");
        ref.setAttribute("URI", "https://example.invalid/untrusted");
        Verdict externalResult = verify(external, signer.getPublic());
        System.out.println("external URI skipped crypto: "
                + !externalResult.evaluated());
        System.out.println("external URI accepted: " + externalResult.accepted());

        Document duplicate = parse(good);
        Element added = duplicate.createElementNS(NS, "d:Extra");
        added.setAttribute("Id", INVOICE_ID);
        duplicate.getDocumentElement().appendChild(added);
        boolean duplicateRejected = false;
        try {
            verify(duplicate, signer.getPublic());
        } catch (SecurityException e) {
            duplicateRejected = true;
        }
        System.out.println("duplicate Id rejected: " + duplicateRejected);

        String dangerous = "<!DOCTYPE Envelope [<!ENTITY xxe SYSTEM "
                + "\"file:///blocked.txt\">]><Envelope>&xxe;</Envelope>";
        boolean dtdRejected = false;
        try {
            parse(dangerous.getBytes(StandardCharsets.UTF_8));
        } catch (SAXException e) {
            dtdRejected = true;
        }
        System.out.println("DOCTYPE rejected: " + dtdRejected);
    }
}
~~~

In the directory containing `XmlSignatureAdversarialTests.java`, run:

~~~bash
javac --release 17 XmlSignatureAdversarialTests.java
java XmlSignatureAdversarialTests
~~~

**Exact stdout**, compiled and executed on **OpenJDK 24.0.2** targeting Java 17:

~~~text
baseline core: true
baseline accepted: true
tampered SignatureValue: true
tampered Reference: false
tampered accepted: false
wrong key SignatureValue: false
wrong key Reference: true
wrong key accepted: false
wrong target core: true
wrong target accepted: false
extra reference core: true
extra reference accepted: false
external URI skipped crypto: true
external URI accepted: false
duplicate Id rejected: true
DOCTYPE rejected: true
~~~

### Why Does the Program Not Need `Transform.ENVELOPED`?

In `createDocument()`, `Invoice` and `Memo` are children of `Envelope`, while `<Signature>` is inserted by `DOMSignContext(signer.getPrivate(), root)` as **another child** of `Envelope`. `Reference="#invoice-42"` only digests **`Invoice`**, which does not contain Signature itself, so there is no self-reference cycle. If changing the architecture so Signature sits **inside the signed `Invoice`**, you must redesign Reference/transforms and test canonicalization rather than reusing the code verbatim.

### Why Declare the Namespace Before Signing?

`root.setAttributeNS(XMLConstants.XMLNS_ATTRIBUTE_NS_URI, "xmlns:d", NS)` establishes the prefix `d` binding before `signature.sign`. Across serialize→parse, the namespace context stays stable; the digest over the signed node is not altered by an output writer adding prefix declarations after signing. For other XML Signature protocols (inclusive/exclusive C14N), follow the official canonicalization profile and test interoperability.

### Why Have `Verdict.evaluated`?

For URIs outside the allowlist, the code **does not call** `signature.validate(context)` or `Reference.validate(context)`. It returns `rejectedBeforeCrypto` with `evaluated=false`. This keeps the validator from dereferencing `file:`/`http:` merely for diagnostics. The false core/reference flags in that case are **fail-closed return values**, **not an actual digest check that failed**.

### Why Does the Test-Only Allowlist Include `#memo-7`?

Final application policy allows only `invoice`. However, to build a **counterexample test** demonstrating "a valid signature over Memo," the test-only verifier checks cryptography for two **controlled same-document IDs**. The `wrong target core: true` outcome proves cryptographic conditions are insufficient. The `accepted` flag stays false because the URI is not `invoice`.

**Never run this test with un-whitelisted URIs.** If an environment needs to sign multiple valid XML payload types, define a distinct profile per type and specify precisely which data may be processed.

## 7. Analyzing Each Negative Test

### T0: Baseline — When Is It Truly ACCEPTED?

The `good` fixture is generated with the private key matching the trusted public key. Both `SignatureValue` and the `Reference="#invoice-42"` digest validate, and root/namespace/IDs satisfy the small schema. Result:

~~~text
baseline core: true
baseline accepted: true
~~~

This only proves **XML cryptographic + demo application policy** conditions. Real applications also enforce certificate chain/role, authorization, anti-replay, validity time, amount business rules, tenant boundaries, and potentially multiple XMLDSig profiles. In the demo, signer/keys are generated in the same process to test deterministic outcomes, not as a PKI deployment.

### T1: Editing Signed Content

The test creates a **fresh DOM** from `good` bytes:

~~~java
Document changed = parse(good);
only(changed, NS, "Amount").setTextContent("999.99");
Verdict result = verify(changed, signer.getPublic());
~~~

This snippet sits **inside `main`** of the full example. `Amount` sits inside the digested `Invoice`; neither `SignedInfo` nor `SignatureValue` was modified. Result:

~~~text
tampered SignatureValue: true
tampered Reference: false
tampered accepted: false
~~~

If you check only `SignatureValue`, you miss the modified invoice content. If you edit metadata **outside** `Reference`, the digest can remain true: that is not a parser bug, but accurately reflects the signature's scope. Therefore the application must know which data is authoritative and sign all necessary fields.

### T2: Different Key

The test generates another RSA keypair:

~~~java
PublicKey wrongKey = generator.generateKeyPair().getPublic();
Verdict result = verify(parse(good), wrongKey);
~~~

Result:

~~~text
wrong key SignatureValue: false
wrong key Reference: true
wrong key accepted: false
~~~

The XML content is intact so the Reference digest matches; however, RSA verification on `SignedInfo` with the wrong public key fails. **Never interpret "Reference=true" as sender authentication**. If an app accepts a self-asserted `KeyValue` inside untrusted `KeyInfo`, an attacker can use their own keypair to generate a mathematically valid signature; trust must come from an independent source with the right business role.

### T3: Valid Signature Yet Wrongly Referencing Memo

The test generates **a real signature** using the same trusted private key, yet Reference points to `#memo-7`:

~~~java
byte[] wrongTarget = signed(signer, "#memo-7");
Verdict result = verify(parse(wrongTarget), signer.getPublic());
~~~

Result:

~~~text
wrong target core: true
wrong target accepted: false
~~~

This is clear proof: **XMLDSig core validation passing does not mean the Invoice element to be processed was signed**. `Memo` is not `Invoice`; the business profile required exact `#invoice-42`. An application that checks only `core=true` and then reads `Invoice` can process unsigned data.

**QA question:** after verifying, does your code consume *the exact node that was checked* or run another broad XPath/DOM query grabbing a different node? That is a source of signature wrapping/signed-element substitution bugs.

### T4: More References Than Permitted by Contract

The fixture is signed with **two References** pointing to both Invoice and Memo:

~~~java
byte[] tooMany = signed(signer, "#invoice-42", "#memo-7");
Verdict result = verify(parse(tooMany), signer.getPublic());
~~~

Result:

~~~text
extra reference core: true
extra reference accepted: false
~~~

Nothing is cryptographically wrong: both References have valid digests and `SignedInfo` was signed by a valid private key. However, **the demo's profile permits only one Reference**, so the extra reference violates policy.

**Do not** claim "multiple References are malicious in every standard": XMLDSig permits multiple References. The lesson is that **policy must know the exact expected count/set of references**. In another protocol, 2 References may be required; tests should accept the exact protocol-defined set and reject missing/extra/mismatched targets.

### T5: External URI — Reject Before Network/Files Are Touched

In the test, we **edit the Reference attribute on a fresh DOM**, without needing to validly sign a remote resource:

~~~java
Document external = parse(good);
Element ref = only(external, XMLSignature.XMLNS, "Reference");
ref.setAttribute("URI", "https://example.invalid/untrusted");
Verdict result = verify(external, signer.getPublic());
~~~

`verify` unmarshals the structure to inspect the URI and sees a URI outside the local allowlist. It returns `evaluated=false` **before invoking any validate/dereference**:

~~~text
external URI skipped crypto: true
external URI accepted: false
~~~

**Zero HTTP requests occur and no external files are read.** Note that JDK XML Signature secure validation adds restrictions on file/HTTP URIs; however, do not rely solely on default implementation behavior if your application profile allows only same-document IDs. The app must reject at the policy layer; if valid detached References exist, use a controlled `URIDereferencer`, trusted resource allowlist, byte/time quotas, and auditing.

### T6: Duplicate ID or Added Element

The test inserts another element carrying `Id="invoice-42"`:

~~~java
Document duplicate = parse(good);
Element extra = duplicate.createElementNS(NS, "d:Extra");
extra.setAttribute("Id", "invoice-42");
duplicate.getDocumentElement().appendChild(extra);
~~~

`checkStructure` detects the duplicate/extra node and throws `SecurityException` **before running core validation**:

~~~text
duplicate Id rejected: true
~~~

This behavior mitigates **ID ambiguity** risk, yet **is not a complete XML Signature Wrapping defense suite**. A complex protocol may have IDs in other namespaces (`xml:id`, `wsu:Id`), schema ID types, nested wrapper elements, or multiple signatures. All must be handled per profile, and the application must bind **the exact signed element** to business data.

### T7: DTD/XXE

The demo's parser forbids DTDs using `DocumentBuilderFactory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true)` and restricts external access. When fed a payload containing an external entity:

~~~xml
<!DOCTYPE Envelope [
  <!ENTITY xxe SYSTEM "file:///blocked.txt">
]>
<Envelope>&xxe;</Envelope>
~~~

The JAXP parser rejects it before XMLDSig verification ever runs:

~~~text
DOCTYPE rejected: true
~~~

**Do not confuse** `DOMValidateContext` with `DocumentBuilderFactory` protections. An unsafe parser can perform file/network I/O before you even build a validation context. Failing closed in the parser is a separate layer, not a substitute for core XMLDSig validation.

## 8. Signature Wrapping: Where Crypto Passes Yet Business Data Is Wrong

XML Signature Wrapping (XSW) has many variants, usually relying on **a discrepancy between the element protected by the signature and the element processed by the application**.

Conceptual example:

~~~xml
<Envelope>
  <Invoice Id="old-invoice"><Amount>125.50</Amount></Invoice>
  <Signature>
    <!-- Reference URI="#old-invoice", valid signature over old-invoice -->
  </Signature>
  <Invoice Id="new-invoice"><Amount>999.99</Amount></Invoice>
</Envelope>
~~~

This is an **illustration**, not an actual signed XML signature. A validator sees Reference `#old-invoice` and a valid signature. Yet if the business handler reads the **last Invoice** or uses an overly broad XPath, it can process `999.99` even though that amount was never in the signed data.

Layered defenses:

1. **Select exact root/namespaces/schema**, capping the count of elements serving the same role.
2. **Never blindly pick the "first" Signature** if a document can have multiple signatures; verify exact count and placement per profile.
3. **Unique IDs** across the entire document for all permitted ID types; when calling `setIdAttributeNS`, pass the already-checked element.
4. **Exact Reference whitelist** covering URI, count, algorithms, and transforms; reject missing/extra/unexpected references.
5. **Bind signed data to domain data:** extract values from **the exact DOM Element** protected by the Reference, never automatically picking another node.
6. **Pin trusted key/PKI policy** outside XML; check signer identity/role/tenant.
7. **Never mutate DOM after unmarshal/validate**; keep parsing, policy checks, verification, and business field extraction within a clear scope.
8. **Restrict URI dereferencing**: same-document only if the profile requires no external resources.
9. **Block DTD/XXE, cap file size/depth, transform count, Reference count, and processing time**.
10. **Test the application at the integration layer**: a signature validly signing `Memo` yet not `Invoice` must be rejected prior to creating payments/orders, even when `core=true`.

A test suite **lacking a "core=true yet application rejects" case is insufficient** to prove XML Signatures are properly bound to business data.

## 9. Failure Types and Diagnostic Meaning

| Symptom | Faulty component or behavior | Right response |
| --- | --- | --- |
| `SignatureValue=false`, `Reference=true` | Wrong verification key, SignedInfo/SignatureValue altered, algorithm mismatch | REJECT, check trust/algorithm |
| `SignatureValue=true`, `Reference=false` | Signed payload data, namespace, or canonicalized digest altered | REJECT, check exact signed node |
| `core=true`, Reference points to Memo | Good signature yet wrong business target | REJECT via exact URI policy |
| `core=true`, too many References | SignedInfo valid yet violates XML profile | REJECT per allowed Reference count |
| External URI | Risks file/network I/O, SSRF/data substitution | Reject before dereferencing, do not fetch |
| Duplicate ID | Ambiguity/XSW risk | Reject structurally, do not pick first match |
| Multiple `Signature`s | Can select valid signature unrelated to payload | Reject or enforce multi-signature protocol |
| XML DTD/XXE | Attack prior to XMLDSig step | Harden DOM parser before parsing |
| `XMLSignatureException` on validate | Resolver/algorithm/transform/provider error | Fail closed, never treat as success |
| `MarshalException` on unmarshal | Invalid XMLDSig structure or policy restrictions | Fail closed |
| `SecurityException` from structure policy | Document violates layout/ID | Reject before business logic |
| Core true with attacker KeyInfo | Self-asserted key untrusted | PKIX/truststore/pinned-key policy |
| Core true yet replay | Old message still carries a valid signature | Nonce/timestamp/sequence/idempotency business policy |

**Three distinct states** must be reflected in logs/metrics: *crypto PASS*, *crypto FAIL*, and *crypto NOT_EVALUATED due to policy*. Never log "digest invalid" for a URI the validator proactively blocked before dereferencing, as that obscures the real cause.

### When a Reference Has a Cached Result

`Reference.validate(context)` per Javadoc caches the first call's result. Never take a validated `Reference` or `XMLSignature`, mutate the DOM, and re-validate to "test tampering," because you may simply observe the stale cached true/false value. Each test needs **separate fixture bytes, separate parse, separate context, and separate unmarshal**. This is also why you must test serialize→parse, not just in-place DOM.

## 10. Parser Security and Secure XMLDSig Validation Are Two Independent Layers

### DOM Parser

~~~java
DocumentBuilderFactory factory =
        DocumentBuilderFactory.newDefaultNSInstance();
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl", true);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
DocumentBuilder builder = factory.newDocumentBuilder();
~~~

This is an in-method illustrative snippet requiring imports and checked exceptions. For untrusted XML, also enforce maximum payload size, parser/JAXP processing limits, deadlines, and `InputStream` resource ownership. Never catch a security property configuration failure and silently parse with weaker defaults; if the provider lacks an essential setting, **fail closed**.

### XMLDSig Secure Validation

~~~java
DOMValidateContext context =
        new DOMValidateContext(trustedPublicKey, signatureNode);
context.setProperty("org.jcp.xml.dsig.secureValidation", Boolean.TRUE);
~~~

The JDK enables secure validation by default in modern providers. This policy restricts certain weak algorithms, external URIs, transformations, and dangerous document constructs. **Never turn off `secureValidation`** just to make legacy SHA-1/unknown transform signatures "work," especially on untrusted partner data.

**Important on precedence:** per Java SE 25 API documentation, the **`org.jcp.xml.dsig.secureValidation` system property** can take precedence over the context property value. Control JVM startup options/`java.security` policy and test runtime config; `setProperty(..., true)` is not a silver bullet against careless JVM settings.

### Algorithms and KeyInfo

The tests use `SignatureMethod.RSA_SHA256`, `DigestMethod.SHA256`, and 3072-bit RSA, which are current demonstration choices. In production, select algorithms and key lengths per profile, industry standards, and lifetime policy, with key rotation/certificate revocation. An XMLDSig `KeyInfo` can carry `KeyValue` or `X509Data`, yet **does not establish a trust chain on its own**.

For test signing, private keys are generated in RAM and never embedded in XML. For receiving real data, `DOMValidateContext` needs a key/`KeySelector` chosen from external trust anchors/PKI with authorization checks. XML signatures protect integrity/authenticity relative to a public key; they **do not encrypt XML** and **do not prevent replay on their own**.

## 11. Expanding the Test Suite for Production

### Content Mutation Testing

Do not change just one number. Also test:
- Modifying signed element text, changing Unicode characters, signs, decimals, and newlines.
- Changing meaningful attributes inside the signed subtree.
- Changing prefix/namespace bindings, then checking canonicalization and exact XML namespace policy.
- Inserting/deleting/moving child elements inside the signed target.
- Reordering meaningful schema fields.
- Directly editing `SignedInfo`/`SignatureMethod`/`DigestValue`/`SignatureValue`.
- Adding unsigned elements outside the signed Reference and confirming the app **never consumes** them as signed data.
- Modifying a field outside the Reference; core may remain true, and **application policy must decide** whether that field is allowed to influence business results.

Not every XML byte change must invalidate a signature: canonicalization can absorb presentational differences per profile, yet **the post-C14N structure/content of the signed Reference** must match. Define invariants in terms of signed semantic data, not raw byte strings alone.

### Wrong Key Testing

Beyond a public key from another `KeyPair`, test:
- Certificate chain not leading to an approved trust anchor.
- Expired/revoked certificate per policy or wrong key usage.
- Issuer/subject lacking the role to sign that document type.
- Key of the same RSA type yet wrong ID/signer mapping.
- Algorithm mismatch/weak digest or key size below policy.
- Rotation: whether an old key is accepted during an approved migration window.
- Trusted key loaded from config/keystore rather than attacker-supplied `KeyInfo`.

**Never reuse production private keys in unit tests**. Use ephemeral keypairs or clearly labeled fixture test keys; PKI/OCSP/CRL network integration tests must run in a controlled environment rather than relying on unbounded external networks.

### Unexpected URI / Count / Transform Testing

- Single `Reference URI="#invoice-42"`: valid per demo profile.
- `Reference URI="#memo-7"`: core true yet still rejected.
- Two References, one to Invoice and one to Memo: core true yet still rejected.
- `Reference URI=""`: same document/root, **not equivalent** to Invoice; reject if policy mandates exact ID.
- `Reference URI="file:///..."`: reject before dereferencing.
- `Reference URI="https://..."`: reject before dereferencing, zero SSRF.
- `Reference URI="#missing"`: no ID mapping/target, fail closed.
- `Reference URI="#invoice-42"` yet duplicate ID on two elements: reject.
- `Reference URI` using xpointer/XML fragment outside profile: reject unless defined.
- Adding XPath/XSLT `Transform` or non-allowlisted algorithm: reject.
- SHA-1 digest method or weak signature method blocked by current policy: never re-enable legacy just to make a test "pass."
- `SignedInfo` with too many References/transforms: fail per resource policy and limits.
- Multiple valid `Signature`s on different targets: select per protocol or reject, never take first match.
- Payload signer identity/tenant differs from requirement: reject even if core is valid.

When testing external URIs, **you do not need to actually hit an endpoint**. The goal is to prove the verifier **never enters the dereferencing path**. You can install a test `URIDereferencer` that throws an exception/increments a counter if called with an unexpected URI, or simply block prior to `validate` as in the example. Never write tests that cause CI workers to accidentally read private files or send HTTP requests to real environments.

### Structural Wrapping Testing

Also test:
- Inserting another `Invoice`, with or without an ID.
- Moving the signed Invoice into a new wrapper and inserting an unsigned Invoice where the business parser typically reads.
- Duplicate `Id` with the same namespace or another ID form (`xml:id`, profile-specific IDs).
- Changing prefixes while preserving URI; parser must be namespace-aware.
- Inserting a second signature inside a subtree.
- Changing the order of Signature relative to elements when forbidden by profile.
- Making the app read an unsigned amount via an overly broad XPath.
- Using a different schema version with identical local names.
- Testing DTD/XXE/oversized XML, excessive element depth, and excessive attribute count.

**The content of the signed Reference must be the authoritative business data source.** Never validate one node and then read content from another node found via a separate query without verifying identity.

## 12. Connecting Unit Tests to Integration Tests

The program's unit tests verify actual JDK XMLDSig behavior rather than a mock `XMLSignature` returning fake booleans. However, it remains a synthetic fixture with in-memory keypairs. Real systems also need:

| Layer | Recommended Tests | Purpose |
| --- | --- | --- |
| DOM parsing | XXE/DTD, entity limits, byte/depth quotas | Prevent parser from accessing external resources |
| Signature structure | Count/position/namespaces/IDs | Prevent ambiguity and XSW |
| XMLDSig | SHA-256/RSA, C14N, Reference digest | Detect tampering and wrong keys |
| Reference policy | Exact URIs, count, transforms, algorithms | Never validate the wrong document |
| PKI/trust | Cert path, issuer, role, validity/revocation | Signer is accepted |
| Business binding | Amount/order/customer read from signed node | Never read unsigned payload |
| Replay protection | Message ID, nonce, timestamp | Never reprocess old signatures |
| Interoperability | Files signed by partners/different JDKs | C14N/namespace consistency |
| Resilience | Oversized XML, expensive transforms, timeouts | Prevent DoS/infinite timeouts |
| Logging | Error type, ref policy decision, sanitized IDs | Debuggable without data leaks |

**A green test after serialize→parse in the same JVM does not prove interoperability** with other signing systems: C14N algorithms, comments, namespace attributes, certificate containers, transform types, canonicalization versions, and XMLDSig profiles can differ. You need cross-vendor known-answer fixtures, dedicated test keys/certs, expected accept/reject matrices, and security regression tests on JDK upgrades.

### Test Isolation

- Each test uses a fresh `Document`/`DOMValidateContext`.
- Never mutate a document concurrently from another thread during verification.
- Never share `XMLSignature` instances across tests to avoid validation caching.
- Never open external URIs for negative tests.
- Never print private keys, raw invoice PII, cert secrets, or internal files to stdout/logs.
- Do not rely on the default provider if production uses another provider; verify JDK, `XMLSignatureFactory`, and namespace/algorithm support.
- Assert **both cryptographic and policy outcomes**, not just a generic `true/false`.

## 13. Verification Workflow Before Accepting XML Vouchers

~~~text
1. Receive bytes, authenticated transport, and enforce quotas.
2. Parse XML using DOM factory with DTD/XXE restricted.
3. Verify root namespace/schema and ID uniqueness.
4. Identify exact 1 Signature per placement/profile.
5. Fetch trusted public key from external policy outside XML.
6. Create DOMValidateContext(trustedKey, signatureNode).
7. Enable XMLDSig secure validation (and verify JVM policy).
8. Register exact ID on exact signed element.
9. Unmarshal XMLSignature.
10. Verify precisely:
    - SignatureMethod + DigestMethod + CanonicalizationMethod
    - Number of References
    - Exact expected Reference URI(s)
    - Allowed transforms; strictly no arbitrary HTTP/file.
11. Only after reference policy passes: core signature.validate(ctx).
12. If core false: reject; run SignatureValue/Reference diagnostics
    on a fresh context and policy-allowed URIs if needed.
13. If core true: bind exact signed element to domain object.
14. Check signer authorization, tenant, amount/schema, anti-replay.
15. Execute business logic only when all conditions pass.
~~~

For protocols using **multiple signatures**, **multiple References**, **detached signatures**, or **multiple-signature thresholds**, craft a dedicated profile permitting that exact model. Never treat the demo's "single Reference" rule as universal across all XML types.

### Never Split Validation and Business Reads into Two Unrelated Node Selections

After validating invoice `#invoice-42`, ensure the application consumes **the same Invoice element whose ID was registered and protected by the digest**, rather than calling another API to find the "nearest Invoice" or "last Invoice" without verifying object identity. If mapping to a DTO, extract values **from the verified signed node**, validate business constraints, and then persist. Never let an untrusted part of the XML dictate destination tenant, account ID, or amount when that part is unsigned.

## 14. Common Anti-Patterns

| Wrong approach | Why dangerous | Right approach |
| --- | --- | --- |
| Check only `SignatureValue.validate` | Does not check payload digest | `signature.validate` + Reference diagnostics + policy |
| Core=true ⇒ document accepted | Might have signed Memo/unsigned data | Exact target URI and business binding |
| Trust public key from self-declared KeyInfo | Attacker creates their own keypair/signature | External truststore/pinned key/PKIX |
| Pick `Signature[0]` without checking count | Extra signatures can be injected | Enforce count/placement/profile |
| Match only localName, ignoring namespace | Different schema tag looks identical | URI + localName |
| Ignore duplicate IDs | Signature wrapping ambiguity | Schema/ID uniqueness validation |
| `setIdAttributeNS` on first element with duplicate Id | May map wrong signed target | Register only the verified exact element |
| Accept if *one* Reference is valid | Extra/missing References can slip by | Exact expected set and core over all SignedInfo |
| Accept URI `""` instead of `#invoice-42` | Signing root differs from signing exact invoice | Exact URI policy |
| Validate remote URI to "test" | SSRF/file disclosure/DoS | Block before dereferencing |
| Reuse XMLSignature after DOM mutation | Cached validate results | Fresh parse/unmarshal/context |
| Enable insecure XML parser | XXE occurs before XMLDSig | Harden DocumentBuilderFactory |
| Disable secureValidation to accept SHA-1 | Widens attack surface and weak cryptography | SHA-256, current profile |
| Relax transforms arbitrarily | XPath/XSLT DoS/canonicalization confusion | Allowlist transforms/algorithms |
| Skip certificate role/chain | Crypto true with unauthorized key | Authorization/PKI policy |
| Treat XML Signature as encryption | Payload remains readable | Separate encryption/transport security |
| Assume signature prevents replay | Old messages stay valid | ID/nonce/timestamp state |
| Test only the valid path | Does not verify expected failures | Mutation, wrong key, wrong reference tests |
| Compare XML bytes after C14N blindly | Different presentation does not always change digest | Profile-based C14N tests |
| Log raw XML/URI/KeyInfo | Leaks PII or secrets | Sanitized diagnostics/metrics |

## 15. Self-Check Questions

1. **Why is `SignatureValue=true` insufficient?** Because it only proves `SignedInfo` was signed, without checking the payload digest.
2. **Editing signed `Amount` usually makes which part fail?** Reference digest, pulling core to false.
3. **Using the wrong public key makes which part fail?** SignatureValue, while Reference digest can stay true.
4. **Can signing `Memo` with a trusted private key yield core=true?** Yes.
5. **Why is signing `Memo` still rejected?** Policy requires a signature over `Invoice` itself.
6. **Can there be multiple References with core=true?** Yes; application policy decides whether that is allowed.
7. **Why have `Verdict.evaluated`?** To distinguish "crypto skipped due to policy" from "evaluated and failed."
8. **Should external references be dereferenced just for testing?** No, they must be blocked beforehand.
9. **What parent does `DOMSignContext` take?** The DOM node where the signature will be inserted.
10. **What node does `DOMValidateContext` take?** The `<Signature>` node itself.
11. **Does `setIdAttributeNS` automatically guarantee ID uniqueness?** No; the app must verify it.
12. **After mutating the DOM, should `signature.validate` be called again on the same object?** No, the API caches results.
13. **Why must tests serialize→parse?** To catch namespace/canonicalization/interoperability bugs and use an independent DOM.
14. **When `Signature` sits outside `Invoice`, is enveloped transform needed?** Not for a Reference signing only `Invoice` without containing Signature.
15. **What if the signature sits inside the signed element?** Typically needs enveloped transform per profile.
16. **Why not trust KeyValue inside `KeyInfo`?** The sender can supply their own public key.
17. **Does XMLDSig automatically prevent XML parser XXE?** No, the parser must be configured beforehand.
18. **Should property `org.jcp.xml.dsig.secureValidation` be controlled at the JVM level?** Yes.
19. **Are URI `""` and `#invoice-42` the same?** No.
20. **Is changing XML prefixes while keeping the namespace URI always C14N-safe?** Never assume so; check canonicalization profile/serialization.
21. **If XML has two Invoices, is picking the first Invoice enough?** No; enforce schema and signed identity.
22. **Does XML Signature encrypt the invoice?** No.
23. **Does XML Signature prevent replay?** Not automatically.
24. **When encountering an unsupported transform, what should the validator do?** Fail closed; never blindly disable policy.
25. **If the app only needs one signed Invoice, what is the final condition?** Trusted key, core valid, exact single Reference to that Invoice, and valid schema/business binding.
26. **Why is the wrong-target `core=true` test important?** It catches the business signer-target confusion bug class that crypto checks alone miss.
27. **When external references are legitimately designed, what is required?** Controlled dereferencer, source/byte allowlists, size/time quotas, and trust policies.
28. **Does a unit test signing with the same JDK prove interoperability?** No; partner fixtures and profile tests are needed.
29. **When digest fails yet SignatureValue is true, can the digest be patched to accept?** No; reject and investigate tampering/canonicalization.
30. **When the signing key is valid yet the signer does not belong to the current tenant?** Reject per authorization policy.

## 16. Current Official References

- [Java SE 25 — XMLSignature](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignature.html): `validate`, core rules, and **cached validation result**.
- [Java SE 25 — XMLSignature.SignatureValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignature.SignatureValue.html): separate signature-value verification and caching.
- [Java SE 25 — Reference](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml.crypto/javax/xml/crypto/dsig/Reference.html): URI, DigestMethod, transforms, `validate`, and cached digest result.
- [Java SE 25 — SignedInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml.crypto/javax/xml/crypto/dsig/SignedInfo.html): Reference list and signature/canonicalization algorithms.
- [Java SE 25 — DOMSignContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml.crypto/javax/xml/crypto/dsig/dom/DOMSignContext.html): signing key, parent, and placement of Signature.
- [Java SE 25 — DOMValidateContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml.crypto/javax/xml/crypto/dsig/dom/DOMValidateContext.html): trusted key, signature node, and secureValidation property.
- [Java SE 25 — DOMCryptoContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml.crypto/javax/xml/crypto/dom/DOMCryptoContext.html): `setIdAttributeNS`, ID mapping, and `URIDereferencer`.
- [Java SE 25 — XMLSignatureFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignatureFactory.html): generating/unmarshalling XML signatures and provider selection.
- [Oracle Java SE 25 — XML Digital Signature API Overview and Tutorial](https://docs.oracle.com/en/java/javase/25/security/java-xml-digital-signature-api-overview-and-tutorial.html): XMLDSig components, secure validation, and signing practices.
- [Oracle Java SE 25 — JAXP Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html): parser FSP, DTD/external access, resource limits.
- [W3C — XML Signature Syntax and Processing 1.1](https://www.w3.org/TR/xmldsig-core1/): core validation, SignedInfo, Reference, URI, and transforms.
- [W3C — Canonical XML 1.1](https://www.w3.org/TR/xml-c14n11/): XML canonicalization.
- [OWASP — XML Signature Wrapping](https://owasp.org/www-community/attacks/XML_Signature_Wrapping): signed-node substitution model and target binding checks.

**Remember:** Proper XML Signature testing must verify **three separate facts**: whether signed data was modified (`Reference`), whether the signature was created by the matching key (`SignatureValue`), and whether the signature protects **the exact data consumed by the application** (URI/ID/schema/trust/business policy). **Core validation true can coexist with wrongly signing Memo or an extra Reference**; that is precisely why a test suite needs negative cases for **tampering, wrong keys, and unexpected references**, alongside fail-closed gates before network dereferencing and against signature wrapping.
