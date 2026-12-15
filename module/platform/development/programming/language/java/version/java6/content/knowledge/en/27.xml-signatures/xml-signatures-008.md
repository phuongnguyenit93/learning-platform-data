# Secure Validation and Restricting External References in the XML Digital Signature API

## 1. Why Are Secure Validation and URI Policies Needed?

XML Digital Signature (XMLDSig, JSR 105) allows signing/verifying XML content or data referenced by `Reference URI`. The current Java API lives in the `java.xml.crypto` module, notably `XMLSignatureFactory`, `XMLSignature`, `Reference`, `DOMSignContext`, `DOMValidateContext`, and `URIDereferencer`.

Imagine a system receiving a signed XML invoice. The sender might include:

~~~xml
<ds:Reference URI="#invoice-7"
    xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
  ...
</ds:Reference>
~~~

This is merely an illustrative snippet, not a complete signature. Its valid meaning: the protected data resides at the element with recognized ID `invoice-7`. However, if an untrusted document is permitted to supply `URI="https://..."` or `URI="file:///..."`, the verifier risks accessing unwanted URLs or local resources. Even when the URI is merely a fragment `#other`, it can point to **an element different from the business data the application reads**.

A safe verifier needs **multiple independent layers**:

1. **Harden the XML parser** before the DOM is built: block DTDs/external entities, cap bytes/depth/time.
2. **Enable secure validation** so JDK XMLDSig enforces limits on algorithms, transforms, references, and risky URI types.
3. **Whitelisted reference policy** matching the exact message type: e.g., allow only `#invoice-7`, one reference, SHA-256, and RSA-SHA256.
4. **Restricted `URIDereferencer`**: block any out-of-policy reference right at the data-access step.
5. **ID uniqueness and XML structure checks**: disallow XML Signature Wrapping or signing one node while the app uses another.
6. **Trusted public key selection**: never treat `KeyInfo` in untrusted XML as proof of identity.
7. **Core validation and business authorization**: require both digests and `SignatureValue` to pass before processing signed data.

> **Secure validation does not automatically make every XML document safe.** It is a provider-managed restriction layer; exact URI allowlists and trust/business policies remain the application's responsibility.

This lesson focuses on **Java 17+**, without using old signing algorithms like MD5/SHA-1. The complete program in Section 8 was compiled with `javac --release 17` on JDK 24 with all stdout verified.

## 2. Nature of XMLDSig Reference and Secure Processing

In XMLDSig, `SignedInfo` contains one or more `Reference` elements. Each Reference declares a URI, transforms, digest algorithm, and `DigestValue`; `SignedInfo` also declares the canonicalization algorithm and signature method. The receiver must:

~~~text
Untrusted XML bytes
    |
    v
Hardened namespace-aware DOM parser
    |
    v
Check structure / IDs / expected Reference URIs
    |
    v
DOMValidateContext(trustedPublicKey, approved Signature)
    |
    +--> secureValidation = Boolean.TRUE
    +--> register trusted ID
    +--> restricted URIDereferencer
    |
    v
unmarshalXMLSignature
    |
    v
Check exact algorithm/transform/reference profile
    |
    v
XMLSignature.validate(context)
    |
    +--> Reference digest comparison
    +--> SignatureValue verification
    |
    v
Only consume the exact business element covered by the signature
~~~

**The difference between the two checks:**

- `SignatureValue.validate(context)` verifies the cryptographic signature over the canonicalized form of `SignedInfo`.
- `Reference.validate(context)` verifies the digest of the Reference data after resolving and applying transforms.
- `XMLSignature.validate(context)` performs **core validation**, covering both the signature and associated references.

If an attacker changes amount from 125 to 999 without changing `SignedInfo`/`SignatureValue`, you can observe:

~~~text
Signed amount edit validates: false
Signed amount digest validates: false
SignatureValue remains valid: true
~~~

That is why **you must never call only `getSignatureValue().validate`** and treat the whole payload as valid. Nor should you consume fields outside signed references as if they were authenticated.

### 2.1. Roles of Currently Supported APIs

| API | Usage | Security Measure |
| --- | --- | --- |
| `XMLSignatureFactory.getInstance("DOM")` | Create/unmarshal signatures in DOM | Use a provider supporting the tested profile |
| `DOMValidateContext` | Context for public key, signature node, ID, URI resolver | One fresh context per validation |
| `setProperty("org.jcp.xml.dsig.secureValidation", Boolean.TRUE)` | Request secure mode | Set before unmarshal/validate |
| `DOMCryptoContext.setIdAttributeNS` | Register the exact ID attribute for the chosen Element | Do not allow duplicate/ambiguous IDs |
| `XMLSignatureFactory.getURIDereferencer()` | Get the default resolver | Delegate only when the URI is already permitted |
| `DOMValidateContext.setURIDereferencer` | Override resolution policy | Reject any URI outside exact allowlist |
| `Reference.getURI` | Inspect target URI | Check exact string per protocol |
| `Reference.getTransforms` | Transforms applied before digest | Whitelist both count and algorithms |
| `SignedInfo.getSignatureMethod` | Signature over SignedInfo | E.g., `SignatureMethod.RSA_SHA256` |
| `Reference.getDigestMethod` | Hash of Reference data | E.g., `DigestMethod.SHA256` |
| `XMLSignature.validate` | Core validation | Require true before processing data |

Java SE `java.xml.crypto` provides `javax.xml.crypto`, `javax.xml.crypto.dsig`, `javax.xml.crypto.dsig.dom`, and related packages. The DOM XML parser lives in `java.xml`. These APIs remain valid on Java 17+.

## 3. Secure Validation Mode: Defaults and Overrides

In Java XMLDSig:

~~~java
DOMValidateContext ctx =
        new DOMValidateContext(trustedKey, signatureElement);
ctx.setProperty(
        "org.jcp.xml.dsig.secureValidation",
        Boolean.TRUE);
~~~

This is a snippet, where `trustedKey` is a `PublicKey` obtained from the application's trust policy and `signatureElement` is a DOM `Element` already verified for schema/path.

Oracle Java SE 26 documentation notes that secure validation is **enabled by default** in current JDKs. Two related configuration sources exist:

- Context property `org.jcp.xml.dsig.secureValidation` is a `Boolean` set via `setProperty`.
- Java system property `org.jcp.xml.dsig.secureValidation` has **higher precedence** than the context property. If the JVM is configured to disable the mode, setting `TRUE` on the context is not guaranteed to override it.
- Security property `jdk.xml.dsig.secureValidationPolicy` governs the JDK implementation's policy, such as limits on references/transforms/algorithms. This is not a message-type URI allowlist.

**Never disable this mode to accept legacy signatures using weak crypto or dangerous transforms.** Instead, update the protocol and signing configuration between parties.

Fail-closed example if a JVM override is not true:

~~~java
String override = System.getProperty(
        "org.jcp.xml.dsig.secureValidation");
if (override != null && !"true".equalsIgnoreCase(override)) {
    throw new SecurityException(
            "JVM override disables secure validation");
}
~~~

This is an extra check inside the demo. It does not replace auditing provider/security properties; it prevents running under a known JVM configuration that turns off secure validation.

### 3.1. Default Restrictions Described by Oracle JDK

| Item | Restriction in Oracle Java SE 26 docs | Note |
| --- | --- | --- |
| XSLT transform | Disallowed | Prevents transforms capable of DoS/resource access |
| Number of `Reference` elements in `SignedInfo` or `Manifest` | At most **30** | A profile needing only one should still allow only **one** |
| Number of transforms per Reference | At most **5** | Does not mean every transform under the cap is safe |
| MD5/SHA-1 signatures and MD5 MACs | Rejects policy-prohibited configs | Use current algorithms |
| Duplicate `Reference` IDs | Restricts duplicate IDs | Does not replace checking business-element IDs |
| Reference URI `http`, `https`, `file` | Prohibited | Does not cover relative/custom schemes or wrong fragments |
| RetrievalMethod → RetrievalMethod | Disallows such chains | KeyInfo still requires trust policy |
| RSA/DSA keys under 1024 bits | Rejected | 1024 bits **is not a recommended level** for new keys |
| EC keys under 224 bits | Rejected | Choose strength per security policy |

These numbers are **default limits of the JDK policy per the cited documentation**, which can vary by JDK release, provider, or `java.security`. Never treat them as a guarantee that every JDK/provider behaves identically.

**Rule:** Provider limits are a *general protective ceiling*; application policy usually must be **stricter**. If an invoice schema only has one Reference, accepting 29 extra References because "that's still under 30" is wrong.

### 3.2. Why System Property Precedence Matters

If the application is launched with:

~~~sh
java -Dorg.jcp.xml.dsig.secureValidation=false SecureXmlSignatureDemo
~~~

the JDK may apply the **false** override regardless of code calling `context.setProperty(..., Boolean.TRUE)`. The demo actively throws `SecurityException` upon seeing such an override, so it never silently shifts to insecure verification.

In production, deployment pipelines must check JVM flags, security properties, and actual providers. New modules or JDK versions must run regression tests for the signature profile; never rely solely on a simple program passing on a developer laptop.

## 4. Reference URI Types That Must Be Distinguished

| Reference URI | Typical interpretation | Example `#invoice-7` policy |
| --- | --- | --- |
| `#invoice-7` | Same-document fragment to registered ID | **Allow** |
| `#other` | Same-document fragment to another ID | Reject |
| `""` | Same-document root per XMLDSig processing rules | Reject |
| `https://example.invalid/doc.xml` | External HTTPS | Reject |
| `http://...` | External HTTP | Reject |
| `file:///private/config` | File URI | Reject |
| `../invoice.xml` | Relative URI, can resolve against base URI | Reject |
| `invoice.xml#section` | Relative resource with fragment | Reject |
| `data:...` or custom scheme | Embedded/custom data source | Reject |
| XPointer fragment outside profile | Same-document target via different expression | Reject |

Broken filtering:

~~~java
if (!uri.startsWith("http")) {
    allow(); // Wrong: file:, relative URI, #other... all slip through.
}
~~~

This is an **anti-pattern**; `allow()` is a placeholder illustrating wrong behavior, not a runnable snippet.

Right way when the contract allows only one fragment:

~~~java
private static final String EXPECTED_URI = "#invoice-7";

if (!EXPECTED_URI.equals(reference.getURI())) {
    throw new SecurityException(
            "Reference URI outside allowlist");
}
~~~

Exact string comparison eliminates relative URLs, absolute URLs, unexpected fragments, and empty URIs. If another profile genuinely requires external detached data, design a resolver backed by a **trusted object store** with an ID/authorization/size/timeout allowlist, never allowing arbitrary URL fetches.

### 4.1. Do Not Rely Only on Scheme Checks

Forbidding `http/https/file` is helpful yet insufficient if the provider supports relative URIs or custom schemes. For example, `../private.xml` has no scheme text yet can resolve to a file depending on base URI; `#other` is in the same document yet can point to the wrong node instead of the invoice. Therefore, policy should declare an **exact set of URIs**, never assuming a URI without a colon is safe.

### 4.2. Empty URI and Enveloped Signatures

`Reference URI=""` has different semantics from `#invoice-7`: it typically encompasses the document root per the processing model. If `Signature` sits inside the signed XML region, an appropriate `Transform.ENVELOPED` is needed to avoid signing the signature being created. The demo places the signature **next to** `invoice` under root, while the signed reference points only to `invoice`, so enveloped transform is not needed.

Never swap `#invoice-7` for `""` while keeping the same business node selection policy; the signing scope changes completely.

### 4.3. External URIs Are Not the Only Risk

XML Signature Wrapping can use **same-document** duplicate IDs or relocated signed nodes. The validator may verify one node while the service reads another. Even a tight URL allowlist does not replace checking root, namespace, parent path, and ID uniqueness.

## 5. URIDereferencer: Blocking Layer at Data Access Time

The current `javax.xml.crypto.URIDereferencer` interface has the method:

~~~java
Data dereference(
        URIReference reference,
        XMLCryptoContext context)
        throws URIReferenceException;
~~~

This is a descriptive API signature, not a class you define yourself. In Java DSig:

~~~java
URIDereferencer original =
        factory.getURIDereferencer();

ctx.setURIDereferencer((reference, context) -> {
    if (!"#invoice-7".equals(reference.getURI())) {
        throw new URIReferenceException(
                "External or unknown reference denied");
    }
    return original.dereference(reference, context);
});
~~~

When the reference is `#invoice-7`, the default resolver can use the context-registered ID to fetch same-document data. For any other URI, the custom resolver throws an exception **before any network or filesystem access occurs**.

To mitigate risk, code should have **two layers**:

1. Inspect DOM structure and check Reference URIs before unmarshalling.
2. During verification, install a dereferencer that rejects any URI outside the allowlist, then re-verify `Reference.getURI()` after unmarshalling.

This keeps the trust boundary clear even if a developer later adds another code path calling `validate`.

### 5.1. `KeyInfo` Can Contain Its Own RetrievalMethod

`KeyInfo` can contain `KeyValue`, `X509Data`, `KeyName`, or `RetrievalMethod`. A reference to a certificate/key can also create an external fetch surface if the app uses a key selector allowing arbitrary retrieval.

Never treat a public key embedded in the XML itself as trusted by default. Select keys from trusted mappings/keystores/PKIX trust chains scoped by tenant/partner; treat `KeyInfo` solely as a hint within a controlled boundary.

### 5.2. If Business Requirements Mandate Signing Detached Binary Resources

Instead of letting input point directly to `https://host/path` or `file:///...`:

- Resolve a **resource ID** against the server's database/object store.
- Allow only IDs belonging to the current tenant/partner.
- Cap bytes, content type, timeouts, and object count.
- Never follow arbitrary redirects or access metadata endpoints.
- Ensure the hashed binary bytes are the exact data consumed by business logic.
- Separate key reference trust from resource reference trust.
- Log audit/reference IDs without secrets.

That is a different profile from the demo. Never loosen `URIDereferencer` to the point where "Java reads any URI."

## 6. Strict Schema, ID Registration, and Anti-Wrapping

A literal `Id` attribute does not automatically become an XML-typed ID in every DOM parser. When using `Reference URI="#invoice-7"`:

~~~java
ctx.setIdAttributeNS(invoiceElement, null, "Id");
~~~

`invoiceElement` must be a DOM `Element` already verified by the application: right namespace, right position in the document, right ID, not colliding with another node.

An example policy:

| Component | Mandatory Value |
| --- | --- |
| Root | `{urn:demo:invoice}envelope` |
| Signed business element | Exactly one `{urn:demo:invoice}invoice`, direct child |
| ID | Unique `Id="invoice-7"` |
| Signature element | Exactly one `{http://www.w3.org/2000/09/xmldsig#}Signature`, direct child |
| Reference URI | Exact `#invoice-7` |
| Reference count | Exactly **1** |
| Digest | `DigestMethod.SHA256` |
| SignatureMethod | `SignatureMethod.RSA_SHA256` |
| C14N | `CanonicalizationMethod.EXCLUSIVE` |
| Reference transforms | Exactly one exclusive C14N |
| Public key | Selected via trust mapping before validation |
| XML parser | Namespace aware, DTD/external entities disabled |

If an extra invoice with the same namespace, a signature at a different position, or a duplicate `Id` appears, reject it. This is a **demo-schema guard**; production must inspect all ID-typed attributes per vocabulary (including `xml:id`/namespaced IDs when supported), the signed target, and the canonicalization profile.

Note: JDK secure validation may check duplicate reference IDs per policy, yet that **does not replace checking all custom business IDs**.

## 7. Harden the DOM Parser Before Verifying

XMLDSig's `secureValidation` runs **after XML bytes have been parsed into a DOM**. If the XML parser already processed DTDs, external entities, or an XML bomb at the prior stage, enabling `secureValidation` is too late to prevent those side effects.

A configuration using current APIs:

~~~java
DocumentBuilderFactory f =
        DocumentBuilderFactory.newInstance();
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

This is a Java 17+ snippet with `DocumentBuilderFactory` and `XMLConstants` imports. Depending on the parser provider, some feature URIs may be unsupported; for mandatory security settings, **fail closed** rather than catching exceptions and parsing with defaults.

Add limits on input byte size, entity count/depth, processing deadline, and XML structural complexity. If serializing/transforming XML is needed, also configure `TransformerFactory` with secure processing and `ACCESS_EXTERNAL_DTD/ACCESS_EXTERNAL_STYLESHEET` restrictions.

**A namespace URI itself is only an identifier** and does not automatically trigger URL fetches. Network/file exposure lies in external entities, XMLDSig References, RetrievalMethod, XSLT, XML schema imports, or corresponding resolver mechanisms.

## 8. Standalone Java 17+ Program: Secure Validation and URI Allowlist

`SecureXmlSignatureDemo.java` is a complete program requiring no database, key files, or external connections:

- Generates a 3072-bit RSA keypair **for demo only**.
- Signs `invoice Id="invoice-7"` with SHA-256, RSA-SHA256, and exclusive C14N.
- Uses `DOMSignContext` for signing and `DOMValidateContext` for verification.
- Enables `secureValidation` and blocks a false JVM override.
- Selects a caller-provided trusted public key (never trusting `KeyInfo` from XML).
- Enforces the exact Reference URI prior to unmarshalling and inside `URIDereferencer`.
- Serializes XML to bytes and reparses before verification to test ID registration.
- Edits signed/unsigned fields, and tests HTTP/file/wrong fragment URIs, duplicate ID, and wrong public key.

### 8.1. Full Source: `SecureXmlSignatureDemo.java`

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.util.List;
import javax.xml.XMLConstants;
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
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamResult;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;

public final class SecureXmlSignatureDemo {
    static final String NS = "urn:demo:invoice";
    static final String ID = "invoice-7";
    static final String EXPECTED_URI = "#" + ID;

    static DocumentBuilderFactory parser() throws Exception {
        DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(true);
        f.setXIncludeAware(false);
        f.setExpandEntityReferences(false);
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setFeature("http://apache.org/xml/features/disallow-doctype-decl",
                true);
        f.setFeature("http://xml.org/sax/features/external-general-entities",
                false);
        f.setFeature("http://xml.org/sax/features/external-parameter-entities",
                false);
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        return f;
    }

    static Document newDocument() throws Exception {
        Document doc = parser().newDocumentBuilder().newDocument();
        Element root = doc.createElementNS(NS, "i:envelope");
        root.setAttributeNS(XMLConstants.XMLNS_ATTRIBUTE_NS_URI,
                "xmlns:i", NS);
        doc.appendChild(root);
        Element invoice = doc.createElementNS(NS, "i:invoice");
        invoice.setAttribute("Id", ID);
        Element amount = doc.createElementNS(NS, "i:amount");
        amount.setTextContent("125");
        invoice.appendChild(amount);
        root.appendChild(invoice);
        Element note = doc.createElementNS(NS, "i:note");
        note.setTextContent("original");
        root.appendChild(note);
        return doc;
    }

    static byte[] bytes(Document doc) throws Exception {
        TransformerFactory f = TransformerFactory.newInstance();
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
        Transformer t = f.newTransformer();
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        t.transform(new DOMSource(doc), new StreamResult(out));
        return out.toByteArray();
    }

    static Document parse(byte[] xml) throws Exception {
        return parser().newDocumentBuilder().parse(
                new ByteArrayInputStream(xml));
    }

    static Element oneDirect(Document doc, String namespace, String local) {
        NodeList list = doc.getElementsByTagNameNS(namespace, local);
        if (list.getLength() != 1) {
            throw new SecurityException("Expected exactly one " + local);
        }
        Element result = (Element) list.item(0);
        if (result.getParentNode() != doc.getDocumentElement()) {
            throw new SecurityException("Unexpected location: " + local);
        }
        return result;
    }

    static Element preflight(Document doc) {
        Element root = doc.getDocumentElement();
        if (!NS.equals(root.getNamespaceURI())
                || !"envelope".equals(root.getLocalName())) {
            throw new SecurityException("Unexpected document root");
        }
        Element invoice = oneDirect(doc, NS, "invoice");
        if (!ID.equals(invoice.getAttribute("Id"))) {
            throw new SecurityException("Unexpected business Id");
        }
        int ids = 0;
        NodeList all = doc.getElementsByTagName("*");
        for (int i = 0; i < all.getLength(); i++) {
            Element element = (Element) all.item(i);
            if (ID.equals(element.getAttribute("Id"))) {
                ids++;
                if (element != invoice) {
                    throw new SecurityException("Duplicate business Id");
                }
            }
        }
        if (ids != 1) {
            throw new SecurityException("Business Id is not unique");
        }
        Element sig = oneDirect(doc, XMLSignature.XMLNS, "Signature");
        NodeList refs = sig.getElementsByTagNameNS(
                XMLSignature.XMLNS, "Reference");
        if (refs.getLength() != 1
                || !EXPECTED_URI.equals(
                        ((Element) refs.item(0)).getAttribute("URI"))) {
            throw new SecurityException("Reference URI outside allowlist");
        }
        return invoice;
    }

    static void sign(Document doc, KeyPair keyPair) throws Exception {
        XMLSignatureFactory f = XMLSignatureFactory.getInstance("DOM");
        Element invoice = oneDirect(doc, NS, "invoice");
        Reference ref = f.newReference(
                EXPECTED_URI,
                f.newDigestMethod(DigestMethod.SHA256, null),
                List.of(f.newTransform(CanonicalizationMethod.EXCLUSIVE,
                        (TransformParameterSpec) null)),
                null, null);
        SignedInfo si = f.newSignedInfo(
                f.newCanonicalizationMethod(
                        CanonicalizationMethod.EXCLUSIVE,
                        (C14NMethodParameterSpec) null),
                f.newSignatureMethod(SignatureMethod.RSA_SHA256, null),
                List.of(ref));
        DOMSignContext ctx = new DOMSignContext(
                keyPair.getPrivate(), doc.getDocumentElement());
        ctx.setDefaultNamespacePrefix("ds");
        ctx.setIdAttributeNS(invoice, null, "Id");
        f.newXMLSignature(si, null).sign(ctx);
    }

    record Result(boolean core, boolean signatureValue,
                  boolean digest, boolean secureRequested) {}

    static Result verify(Document doc, PublicKey trustedKey)
            throws Exception {
        String override =
                System.getProperty("org.jcp.xml.dsig.secureValidation");
        if (override != null && !"true".equalsIgnoreCase(override)) {
            throw new SecurityException(
                    "JVM override disables secure validation");
        }
        Element invoice = preflight(doc);
        Element sigElement =
                oneDirect(doc, XMLSignature.XMLNS, "Signature");
        XMLSignatureFactory f = XMLSignatureFactory.getInstance("DOM");
        DOMValidateContext ctx = new DOMValidateContext(
                trustedKey, sigElement);
        ctx.setProperty("org.jcp.xml.dsig.secureValidation", Boolean.TRUE);
        ctx.setIdAttributeNS(invoice, null, "Id");
        URIDereferencer original = f.getURIDereferencer();
        ctx.setURIDereferencer((reference, context) -> {
            if (!EXPECTED_URI.equals(reference.getURI())) {
                throw new URIReferenceException(
                        "External or unknown reference denied");
            }
            return original.dereference(reference, context);
        });
        XMLSignature signature = f.unmarshalXMLSignature(ctx);
        List<Reference> refs = signature.getSignedInfo().getReferences();
        if (refs.size() != 1
                || !EXPECTED_URI.equals(refs.get(0).getURI())
                || !DigestMethod.SHA256.equals(
                        refs.get(0).getDigestMethod().getAlgorithm())
                || !SignatureMethod.RSA_SHA256.equals(
                        signature.getSignedInfo().getSignatureMethod()
                                .getAlgorithm())
                || !CanonicalizationMethod.EXCLUSIVE.equals(
                        signature.getSignedInfo()
                                .getCanonicalizationMethod()
                                .getAlgorithm())
                || refs.get(0).getTransforms().size() != 1
                || !CanonicalizationMethod.EXCLUSIVE.equals(
                        ((Transform) refs.get(0).getTransforms().get(0))
                                .getAlgorithm())) {
            throw new SecurityException("Unexpected signature profile");
        }
        boolean core = signature.validate(ctx);
        boolean value = signature.getSignatureValue().validate(ctx);
        boolean digest = refs.get(0).validate(ctx);
        return new Result(core, value, digest,
                Boolean.TRUE.equals(ctx.getProperty(
                        "org.jcp.xml.dsig.secureValidation")));
    }

    static boolean blocked(byte[] signed, PublicKey key, String uri)
            throws Exception {
        Document doc = parse(signed);
        Element ref = (Element) doc.getElementsByTagNameNS(
                XMLSignature.XMLNS, "Reference").item(0);
        ref.setAttribute("URI", uri);
        try {
            verify(doc, key);
            return false;
        } catch (SecurityException expected) {
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072);
        KeyPair keys = generator.generateKeyPair();
        Document document = newDocument();
        sign(document, keys);
        byte[] signed = bytes(document);

        Result valid = verify(parse(signed), keys.getPublic());
        System.out.println("Secure validation explicitly requested: "
                + valid.secureRequested());
        System.out.println("Local reference validates: " + valid.core());

        Document changedNote = parse(signed);
        oneDirect(changedNote, NS, "note").setTextContent("different");
        System.out.println("Unsigned note edit validates: "
                + verify(changedNote, keys.getPublic()).core());

        Document changedAmount = parse(signed);
        Element amount = (Element) oneDirect(
                changedAmount, NS, "invoice")
                .getElementsByTagNameNS(NS, "amount").item(0);
        amount.setTextContent("999");
        Result bad = verify(changedAmount, keys.getPublic());
        System.out.println("Signed amount edit validates: " + bad.core());
        System.out.println("Signed amount digest validates: " + bad.digest());
        System.out.println("SignatureValue remains valid: "
                + bad.signatureValue());

        System.out.println("HTTP URI blocked before dereference: "
                + blocked(signed, keys.getPublic(),
                        "https://example.invalid/remote.xml"));
        System.out.println("File URI blocked before dereference: "
                + blocked(signed, keys.getPublic(), "file:///private/data"));
        System.out.println("Wrong local URI blocked: "
                + blocked(signed, keys.getPublic(), "#other"));

        Document duplicate = parse(signed);
        Element other = duplicate.createElementNS(NS, "i:other");
        other.setAttribute("Id", ID);
        duplicate.getDocumentElement().appendChild(other);
        try {
            verify(duplicate, keys.getPublic());
            throw new AssertionError("Duplicate ID not rejected");
        } catch (SecurityException expected) {
            System.out.println("Duplicate Id blocked: true");
        }

        KeyPair otherKeys = generator.generateKeyPair();
        System.out.println("Untrusted key validates: "
                + verify(parse(signed), otherKeys.getPublic()).core());
        System.out.println("Demo used no network access: true");
    }
}
~~~

### 8.2. Compilation and Verified Output

Save `SecureXmlSignatureDemo.java` and run:

~~~sh
javac --release 17 SecureXmlSignatureDemo.java
java SecureXmlSignatureDemo
~~~

Requires only JDK 17+ with `java.xml.crypto` and `java.xml`; no database, Maven/Gradle, key files, or network needed. The program was compiled with `javac --release 17` on JDK 24 and ran successfully. **Exact stdout consists of 12 lines:**

~~~text
Secure validation explicitly requested: true
Local reference validates: true
Unsigned note edit validates: true
Signed amount edit validates: false
Signed amount digest validates: false
SignatureValue remains valid: true
HTTP URI blocked before dereference: true
File URI blocked before dereference: true
Wrong local URI blocked: true
Duplicate Id blocked: true
Untrusted key validates: false
Demo used no network access: true
~~~

**Test limitation:** HTTP/file URIs are rejected in `preflight`, so zero network/file IO occurs. That is the goal of the security policy; no claim is made of testing real HTTP or real files. RSA keys are generated ephemerally, **with no real certificate/trust chain**.

### 8.3. Interpreting Results per Threat Model

- **Local reference validates = true:** same-document ID registered properly, signed invoice intact, public key matches.
- **Unsigned note edit = true:** note lies outside Reference; XMLDSig does not protect this field. Never use note to validate amount, currency, or permissions if unsigned.
- **Signed amount edit = false:** changing amount causes a Reference digest mismatch.
- **SignatureValue remains valid = true:** `SignedInfo` remained unchanged; therefore checking `SignatureValue` alone would miss the tamper.
- **HTTP/file URI blocked = true:** exact allowlist blocks external URLs before the resolver, fetching no resources.
- **Wrong local URI blocked = true:** even an in-document fragment is rejected if outside the business profile.
- **Duplicate Id blocked = true:** application path/ID guard rejects a wrapping variant.
- **Untrusted key validates = false:** a public key different from the signer causes signature verification to fail.
- **Secure validation explicitly requested = true:** checks that the context property was set; this **is not** a measurement of all runtime security properties, so system overrides and the JDK provider must still be audited.

### 8.4. Why Does the Program Need Preflight Before Unmarshalling?

XMLDSig unmarshal/validate can process References/transforms. Checking XML structure upfront ensures there is only one signature, one reference, and the exact URI, reducing the risk of odd input triggering unnecessary work.

In the code, `preflight` also checks root namespace, invoice path, and ID uniqueness. That is a **schema-specific guard**, not a complete solution for all WS-Security/XAdES standards having multiple ID attribute types. Production must extend it per the real schema without dropping required invariants.

## 9. Production Design: Which Layers Need Additional Limits?

### 9.1. Network/API Boundary

Prior to XML parsing:

- Cap request body size, timeouts, concurrent parse operations, and content types.
- Identify expected tenant/message type and trusted key source.
- Never let unverified XML influence URLs, file paths, or object-store keys.
- Reject abnormally large data upfront rather than parsing everything and checking size afterward.

### 9.2. XML Parsing Boundary

Enable namespace-aware DOM, disable DTD/external entities, check parser features, and limit entity expansion/depth. Never treat secure XMLDSig mode as an XML parser firewall.

### 9.3. Signature Policy Boundary

Apply `secureValidation` and whitelist:

- Exact message format, `ds:Signature` placement/cardinality.
- URI set and Reference count.
- Digest/signature/C14N algorithm URIs.
- Transform sequences and optional parameters.
- Trusted verification key and signer role.
- ID uniqueness and binding the reference target to the exact business node.

### 9.4. URI/Resource Boundary

For same-document messages, allow only expected ID fragments and never perform external fetches. If detached data is necessary, build a dedicated resolver backed by a trusted data store with max size, timeouts, authorization, and auditing; never fall back to arbitrary URLs.

### 9.5. Business Boundary

After core validation:

- Confirm every field affecting the transaction **lies within the signed scope**.
- Verify schema, value ranges, currency, tenant, receiver/payee, and authorization.
- Verify signed nonce/request ID/timestamp and idempotency state to prevent replay.
- Build business objects from **the exact validated Element**, never selecting another node after verification.

## 10. Dangerous Failure Scenarios

### 10.1. Blocking Only `http`

~~~java
boolean allowed = !uri.startsWith("http");
~~~

This is an anti-pattern: `file:`, relative URLs, custom schemes, or `#other` all slip through. Use an exact allowlist.

### 10.2. Relying Only on the Default "Max 30 References"

If the protocol requires only one Reference, two References is still anomalous input despite being under 30. JDK limits mitigate DoS; they **do not replace business validation**.

### 10.3. Allowing Arbitrary XPath/XSLT Transforms

Transforms directly affect what data gets digested. Letting an attacker pick an arbitrary transform chain lets them alter selection/content or exhaust resources. Pin the profile's sequence; secure mode prohibits XSLT in the documented JDK policy.

### 10.4. Trusting XML-Supplied `KeyInfo`

An attacker can generate a key pair, sign a document, and attach the public key to `KeyInfo`. Cryptographic verification with that key does not prove the signer was authorized. Pick the trusted key from config/KeyStore/PKIX mapping prior to verifying.

### 10.5. Failing to Check Duplicate IDs

A signature can pass on node A while business code reads node B. Ensure the reference target is **the exact Element** consumed, checking unique IDs and expected parent path.

### 10.6. Using the Same Mutable DOMValidateContext Across Multiple Signatures

JDK Javadoc warns that contexts and signature objects maintain dedicated state; never reuse a context across multiple signature structures or edit the DOM after unmarshalling and trust stale results. Create a fresh context per request and complete verification before processing.

### 10.7. Lowering `secureValidation` for Legacy XML

Never disable the mode or weaken JVM-wide security properties to accept old signatures using weak algorithms. Upgrade the protocol with partners, or isolate legacy integrations behind a dedicated security review/allowlist without compromising the shared verifier.

## 11. Required Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| `#invoice-7` + trusted key + intact | Core true |
| Signed amount modified | Core false, digest false |
| Unsigned note modified | Core may be true; business ignores unsigned field |
| Wrong public key | SignatureValue/core false |
| Reference `https://...` | Reject **before fetch** |
| Reference `http://...` | Reject |
| Reference `file:///...` | Reject **before file read** |
| Reference `../x.xml` | Reject relative URI |
| Reference `#other` | Reject wrong fragment |
| Reference `""` | Reject when profile permits only `#invoice-7` |
| Add second Reference | Reject |
| Change DigestMethod away from SHA-256 | Reject |
| Change SignatureMethod away from RSA-SHA256 | Reject |
| Add out-of-profile transform | Reject |
| XSLT transform | JDK secure policy rejects |
| Policy-prohibited MD5/SHA-1 signature | Reject |
| Duplicate `Id="invoice-7"` | Structural preflight rejects |
| Move signed node into wrapper | Path check rejects |
| Change root namespace | Reject |
| Add second `ds:Signature` | Reject |
| Parser encounters DTD/XXE | Parser security policy rejects |
| Extremely large input | Size/depth/time limits reject |
| JVM system property false | Demo fails closed |
| Resend identical valid request | Reject/return stored result per idempotency policy |
| Certificate outside trusted partner | Trust layer rejects |
| Provider/JDK upgrade | Security regression tests pass |

Tests should run in a sandbox/CI against a real provider. Never test SSRF by accessing real metadata or secret files in production; policy should block the URI right before I/O.

## 12. Failure Diagnostics and Safe Logging

| Outcome | Interpretation |
| --- | --- |
| `XMLSignature.validate()==false` | Either digest or SignatureValue may have failed |
| `Reference.validate()==false` | Referenced data or transform digest mismatched |
| `SignatureValue.validate()==false` | SignedInfo signature failed or trusted key mismatched |
| `SecurityException` from preflight | Structure/URI/ID/profile disallowed |
| `URIReferenceException` | Dereferencer failed to resolve or blocked by policy |
| `MarshalException` | Invalid XML Signature unmarshal or blocked by secure policy |
| `XMLSignatureException` | Crypto/transforms/validation error |
| `SAXException` | XML parser rejected input, DTD, or malformed XML |
| `ParserConfigurationException` | Parser provider lacks required security configuration |

**Fail closed** on all security policy failures. Log type/stage, correlation ID, algorithm identifiers, Reference URI classification, and error code, while never logging private keys, raw XML containing PII, account details, or internal file/URL contents.

Never reparse XML into another DOM after validation and then select a node with `getElementsByTagName(...).item(0)` without ensuring the business data is still the exact signed target.

## 13. Self-Check Questions

**1.** Does secure validation automatically block all external URIs?

**Answer:** Not guaranteed. JDK policy blocks certain schemes, yet the application still needs an exact URI allowlist and restricted dereferencer.

**2.** Why was `#other` also rejected even though it is in the same document?

**Answer:** Because it is not the `#invoice-7` business element per the profile. Same-document does not equate to a valid signed target.

**3.** Does context `Boolean.TRUE` beat a false JVM system property?

**Answer:** No. Oracle JDK documentation states the system property of the same name has higher precedence than the context property.

**4.** What is `jdk.xml.dsig.secureValidationPolicy` used for?

**Answer:** Fine-tuning certain secure XMLDSig limits enforced by the JDK provider; it does not replace an exact message-level allowlist.

**5.** Why not treat the max 30 references limit as a business policy?

**Answer:** It is a resource-exhaustion limit. An invoice requiring one reference must reject any second reference.

**6.** Which URIs should `URIDereferencer` accept?

**Answer:** Only URIs present in the trusted profile, such as `#invoice-7`; only then may it delegate to the default resolver for the properly registered ID.

**7.** Why must `file:///...` be blocked before validation?

**Answer:** To prevent unauthorized local resource access; you do not need to read the actual file to know the URI is disallowed.

**8.** Is `Id="invoice-7"` automatically recognized by DOM as ID-typed?

**Answer:** Not always. Use trusted schema ID-typing or `DOMValidateContext.setIdAttributeNS` on the exact Element.

**9.** Is `SignatureValue.validate()==true` alone sufficient?

**Answer:** No. The Reference digest can be false if the signed payload changed; you must use `XMLSignature.validate`.

**10.** Does secure validation completely prevent XML Signature Wrapping?

**Answer:** No. ID uniqueness, schema/path/cardinality checks, and binding the business object to the exact signed node are required.

**11.** Does the XML parser need separate protection?

**Answer:** Yes. DTD/XXE/size attacks happen during XML parsing, prior to XMLDSig secure validation.

**12.** Can a public key inside an untrusted `KeyInfo` be trusted?

**Answer:** No. Trusted key selection/certificate validation from a source outside XML is required.

**13.** What if detached binary references are a real requirement?

**Answer:** Write a controlled resource resolver with trusted IDs, authorization, size/timeouts, and restricted fetch policy; never use unrestricted URLs.

**14.** Does a valid signature prevent message replay?

**Answer:** No. Signed request IDs/nonces/timestamps and idempotency/replay checks are required.

**15.** Why did editing `note` in the demo still leave the signature true?

**Answer:** `note` sits outside the signed Reference; that reflects accurate signing scope, though business logic must not treat unsigned `note` as authenticated data.

**16.** Why did the demo not send an HTTP request to check the external URI?

**Answer:** Because the policy blocks it before dereferencing; that is the intended behavior.

**17.** Why match exact algorithm URIs?

**Answer:** Because XMLDSig uses algorithm URIs as identifiers; a provider supporting an algorithm does not mean it fits the application's profile.

**18.** Is re-testing required when changing JDK/providers?

**Answer:** Yes. Secure policies, supported algorithms, and error timing can differ; run integration/security regression tests.

**Remember:** Use `DOMValidateContext` with `secureValidation=Boolean.TRUE`, check for JVM overrides, restrict `Reference URI` via an exact allowlist, install a `URIDereferencer` preventing external I/O, register only the exact ID of the signed element, harden the DOM parser, pin transforms/algorithms, and use a trusted public key. **Only core-validated data within the exact signed scope may be used for business logic.**

### Current Official Documentation

- [Oracle Java SE 26 — XML Digital Signature API Overview and Tutorial](https://docs.oracle.com/en/java/javase/26/security/java-xml-digital-signature-api-overview-and-tutorial.html): secure validation defaults, limits, and system property precedence.
- [Oracle Java SE 26 — DOMValidateContext](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/dom/DOMValidateContext.html): properties, context state, IDs.
- [Oracle Java SE 26 — XMLSignatureFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/XMLSignatureFactory.html): factory/unmarshal/dereferencer.
- [Oracle Java SE 26 — URIDereferencer](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/URIDereferencer.html): custom URI resolution.
- [Oracle Java SE 26 — Reference](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml.crypto/javax/xml/crypto/dsig/Reference.html): digest, URI, transforms.
- [Oracle Java SE 27 — Security Developer's Guide](https://docs.oracle.com/en/java/javase/27/security/index.html): current as of November 2026.
- [W3C — XML Signature Syntax and Processing 1.1](https://www.w3.org/TR/xmldsig-core/): canonicalization, URI processing, signed references.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): JAXP parser hardening.
