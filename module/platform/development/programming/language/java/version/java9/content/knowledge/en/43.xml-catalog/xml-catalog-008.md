# Testing Mappings, Missing Resources, and Out-of-Contract Inputs with XML Catalog (Java 9+)

XML Catalog helps an XML processor locate external resources (DTD, XSD, XSLT, etc.) through a controlled mapping table, such as turning the identifier `https://example.invalid/xml/invoice.dtd` into the `invoice.dtd` file bundled with the application. When testing, distinguish **having a mapping**, **being able to read the target resource**, and **the XML processor actually using the right resource**. These three are not equivalent.

This lesson focuses on the `javax.xml.catalog` API in the `java.xml` module, introduced in Java 9 and still used in modern Java (Java 17/21+). Examples use a DTD to make behavior clearly observable; the same principles apply to XSD import/include, XSLT import/include, and their corresponding JAXP processors.

## 1. Define the Contract Before Writing Tests

Suppose the application only accepts documents with a DTD identifier:

```text
https://example.invalid/xml/invoice.dtd
```

The catalog has the entry:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">
    <system systemId="https://example.invalid/xml/invoice.dtd"
            uri="invoice.dtd"/>
</catalog>
```

The path `invoice.dtd` here is resolved relative to the **catalog file's** location, not an arbitrary process working directory. Example DTD content:

```dtd
<!ELEMENT invoice (#PCDATA)>
<!ENTITY origin "FROM_LOCAL_DTD">
```

And the XML document using it:

```xml
<!DOCTYPE invoice SYSTEM "https://example.invalid/xml/invoice.dtd">
<invoice>&origin;</invoice>
```

The expected parse result is the `invoice` node content equal to `FROM_LOCAL_DTD`. This value proves the parser read the local DTD; merely checking that the resolver returns a URI is not enough.

Processing flow to test:

```text
XML with external ID
    -> CatalogResolver finds matching entry
    -> returns target URI or resource source
    -> parser opens/reads resource
    -> DTD/XSD/XSLT is applied according to processor semantics
```

The **input contract** should specify: supported resource types; set of allowed external identifiers; rules for `publicId`/`systemId`/`URI`; handling when not found; whether network fallback is permitted; and what result must be asserted at the parser layer. XML Catalog is a resource resolution mechanism, **not automatically a firewall blocking all network access or all XML attacks**.

## 2. APIs and Modes Relevant to Testing

- `CatalogFeatures.builder()` configures the catalog; `Feature.FILES` accepts an absolute URI of a catalog file (or a semicolon-separated list of URIs). Use `path.toUri().toString()` to avoid confusing OS file paths with URIs.
- `CatalogManager.catalogResolver(features)` creates a `CatalogResolver`. This resolver supports `EntityResolver` (SAX/DOM), `XMLResolver` (StAX), `LSResourceResolver` (schema), and `URIResolver` (transform).
- For a `system` identifier, the resolver checks system entries (`system`, `rewriteSystem`, `systemSuffix`) first; if appropriate, it then checks `public` according to the `prefer` attribute; next it may check `uri` entries. Therefore, never assume `prefer="public"` overrides a matching `system` entry.
- A document specifying a relative URI may have it converted to an absolute URI by the parser using a base URI before lookup. Tests must use the exact ID string the parser passes to the resolver; do not assume a filename tail always matches. `systemSuffix`/`uriSuffix` are appropriate only when suffix matching is genuinely part of the contract and cannot cause target collisions.
- `Feature.RESOLVE` governs the reaction **when no matching entry exists**; it does not guarantee the target file exists. The default value is `strict`.

| `RESOLVE` | Result on Miss for `EntityResolver.resolveEntity(publicId, systemId)` | Consequence to Test |
| --- | --- | --- |
| `strict` | Throws `CatalogException` | Fail fast; suited for tests requiring all external IDs to be declared. |
| `continue` | Returns `null` | Parser may proceed with subsequent resolution; **does not mean denying network access**. |
| `ignore` | Returns an empty `InputSource` | Reference is skipped per the SAX contract; if the document requires that DTD/entity, parsing may still fail later. |

Note: the table above describes **SAX `EntityResolver`**. For StAX's `XMLResolver` or `LSResourceResolver`, `ignore` behavior is not identical: on the corresponding path, it may return `null` just like `continue`. Do not write a single shared assertion across all APIs based solely on the mode name.

## 3. Required Test Matrix According to the Contract

| Category | Input or Fixture | What Must Be Asserted |
| --- | --- | --- |
| Exact mapping | Declared `systemId` and existing local file | Resolver returns a source with the right local URI; parsing produces the expected output, e.g. `FROM_LOCAL_DTD`. |
| `public`/`system` resolution | Both IDs present with separate mapping entries | Priority order matches API rules, without guessing from the `prefer` attribute name. |
| URI for XSD/XSLT | `uri`/`rewriteURI` with specific href/import | The actual processor uses the expected resource; also check base URI when includes/imports exist. |
| Missing mapping entry | ID not present in catalog | `strict` throws `CatalogException` at the resolver layer; `continue`/`ignore` return the right result type for the API under test. |
| Entry exists, target file missing | Catalog points to non-existent `absent.dtd` | Lookup may succeed, yet parse/load must fail; classify this as **missing target resource**, distinct from **missing mapping**. |
| Out-of-contract ID | `null`, `file:///...`, different host/path, ID with extra fragment | Contract-check layer rejects before parser fallback; never opens unfamiliar URIs. |
| ID representation differences | Relative/absolute ID, letter casing, percent-encoding, URI with different base | Only defined representations are accepted; avoid overly broad suffix matching. |
| Corrupted or misplaced catalog | Wrong `FILES`, missing file, malformed catalog XML | Never mark a test as PASS merely because the parser still finished via another mechanism; always include a positive mapping assertion. |
| Wrong content in target resource | Mapping points to a different yet valid DTD/schema | Assertions must check semantic impact or a distinct marker of the exact fixture, rather than only checking no exception was thrown. |
| Out-of-contract XML document | Wrong root, not well-formed XML, disallowed `DOCTYPE`, malicious entities | Test input/security rules separately; catalog does not replace syntax, schema, or DTD policy checks. |

For exception tests, assert the **exact layer** and **exact cause**. For instance, a `CatalogException` reporting a missing mapping differs from a `FileNotFoundException`/`SAXException` while reading or parsing the mapped file. The outer wrapper exception type can vary by parser; integration tests should check the root cause, an error message naming the ID/target file, or observable I/O events.

## 4. Self-Contained Example: Testing Mapping, Fallback, and Invalid Inputs

The following example is completely standalone and loads no external libraries. It creates fixtures in a temporary directory, builds two catalogs, and runs assertions with clear messages. The `example.invalid` identifier is a dummy address; resources used for successful parsing come from the local DTD.

Save the code as **`CatalogContractTest.java`**:

```java
import java.io.StringReader;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.xml.XMLConstants;
import javax.xml.catalog.CatalogException;
import javax.xml.catalog.CatalogFeatures;
import javax.xml.catalog.CatalogManager;
import javax.xml.catalog.CatalogResolver;
import javax.xml.parsers.DocumentBuilderFactory;
import org.xml.sax.InputSource;

public final class CatalogContractTest {
    private static final String KNOWN = "https://example.invalid/xml/invoice.dtd";
    private static final String UNKNOWN = "https://example.invalid/xml/unknown.dtd";

    private static CatalogResolver resolver(Path file, String mode) {
        var features = CatalogFeatures.builder()
                .with(CatalogFeatures.Feature.FILES, file.toUri().toString())
                .with(CatalogFeatures.Feature.RESOLVE, mode)
                .build();
        return CatalogManager.catalogResolver(features);
    }

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static void expectCatalogException(Runnable action, String test) {
        try {
            action.run();
            throw new AssertionError("Expected CatalogException: " + test);
        } catch (CatalogException expected) {
            System.out.println("PASS " + test);
        }
    }

    private static InputSource resolveAllowed(CatalogResolver resolver, String systemId) {
        if (!KNOWN.equals(systemId)) {
            throw new IllegalArgumentException("External ID outside agreed contract");
        }
        return resolver.resolveEntity(null, systemId);
    }

    private static void expectRejected(CatalogResolver resolver, String systemId) {
        try {
            resolveAllowed(resolver, systemId);
            throw new AssertionError("Expected rejection: " + systemId);
        } catch (IllegalArgumentException expected) {
            // Refused before any parser fallback or I/O.
        }
    }

    private static String document(String systemId) {
        return "<!DOCTYPE invoice SYSTEM \"" + systemId + "\">"
                + "<invoice>&origin;</invoice>";
    }

    private static String parse(String xml, CatalogResolver resolver) throws Exception {
        var factory = DocumentBuilderFactory.newInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        var builder = factory.newDocumentBuilder();
        builder.setEntityResolver(resolver);
        return builder.parse(new InputSource(new StringReader(xml)))
                .getDocumentElement().getTextContent();
    }

    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("xml-catalog-contract-");
        Files.writeString(dir.resolve("invoice.dtd"),
                "<!ELEMENT invoice (#PCDATA)>\n"
                + "<!ENTITY origin \"FROM_LOCAL_DTD\">\n",
                StandardCharsets.UTF_8);

        Path catalog = dir.resolve("catalog.xml");
        Files.writeString(catalog,
                "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
                + "<catalog xmlns=\"urn:oasis:names:tc:entity:xmlns:xml:catalog\">\n"
                + "  <system systemId=\"" + KNOWN + "\" uri=\"invoice.dtd\"/>\n"
                + "</catalog>\n",
                StandardCharsets.UTF_8);

        CatalogResolver strict = resolver(catalog, "strict");
        InputSource matched = strict.resolveEntity(null, KNOWN);
        check(matched != null && matched.getSystemId() != null, "No mapping");
        check(Path.of(URI.create(matched.getSystemId()))
                .equals(dir.resolve("invoice.dtd")), "Wrong local target");
        System.out.println("PASS exact mapping");

        check("FROM_LOCAL_DTD".equals(parse(document(KNOWN), strict)),
                "Local DTD not used");
        System.out.println("PASS offline parse");

        expectCatalogException(() -> strict.resolveEntity(null, UNKNOWN),
                "strict rejects unmapped ID");

        CatalogResolver continuing = resolver(catalog, "continue");
        check(continuing.resolveEntity(null, UNKNOWN) == null,
                "continue must return null to SAX EntityResolver");
        System.out.println("PASS continue resolver contract");

        CatalogResolver ignoring = resolver(catalog, "ignore");
        InputSource ignored = ignoring.resolveEntity(null, UNKNOWN);
        check(ignored != null && ignored.getCharacterStream() != null,
                "ignore must yield an empty SAX source");
        System.out.println("PASS ignore resolver contract");

        Path missingCatalog = dir.resolve("missing-catalog.xml");
        Files.writeString(missingCatalog,
                "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
                + "<catalog xmlns=\"urn:oasis:names:tc:entity:xmlns:xml:catalog\">\n"
                + "  <system systemId=\"" + KNOWN + "\" uri=\"absent.dtd\"/>\n"
                + "</catalog>\n",
                StandardCharsets.UTF_8);
        CatalogResolver missing = resolver(missingCatalog, "strict");
        check(missing.resolveEntity(null, KNOWN) != null,
                "Catalog lookup should match the absent target URI");
        try {
            parse(document(KNOWN), missing);
            throw new AssertionError("Missing local target unexpectedly parsed");
        } catch (Exception expected) {
            System.out.println("PASS mapped target missing fails during load");
        }

        expectRejected(strict, null);
        expectRejected(strict, "file:///etc/passwd");
        expectRejected(strict, UNKNOWN);
        System.out.println("PASS outside-contract IDs rejected");
        System.out.println("ALL TESTS PASSED");
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 --release 17 CatalogContractTest.java
java CatalogContractTest
```

Stdout on a successful run:

```text
PASS exact mapping
PASS offline parse
PASS strict rejects unmapped ID
PASS continue resolver contract
PASS ignore resolver contract
PASS mapped target missing fails during load
PASS outside-contract IDs rejected
ALL TESTS PASSED
```

**Explanation of assertions:**

1. `strict.resolveEntity(null, KNOWN)` tests lookup; comparing the `Path` after converting the URI confirms the catalog points to the exact file, not merely non-null.
2. `parse(document(KNOWN), strict)` is a parser integration test: the `&origin;` entity must actually expand to `FROM_LOCAL_DTD`.
3. The unknown ID is tested under all three modes. For `continue`, only the resolver-layer result is asserted, **without invoking the parser to avoid accidentally trying to fetch the external URL**.
4. The second catalog has a valid mapping entry pointing to `absent.dtd`. The resolver still finds the mapping, whereas the parser cannot read the file; those are two distinct failure states. The broad `catch (Exception)` keeps the example portable; in a production test suite, verify specifically that the cause relates to `absent.dtd` to avoid false positives.
5. `resolveAllowed` illustrates an **application policy**, not a built-in allowlist feature of `CatalogResolver`. When only one ID is permitted, every other input must be rejected early. A `strict` catalog remains useful once the application passes the contract-check layer.

Fixtures are created with `Files.createTempDirectory`. With JUnit, tie fixture creation/cleanup to the test lifecycle (e.g., `@TempDir`) so temporary directories are not left behind and tests share no state.

## 5. Testing JAXP Integration Without Manually Attaching `CatalogResolver`

The example above **attaches the resolver explicitly** via `builder.setEntityResolver(strict)`. When an application uses JAXP's automatic integration mechanism, write separate tests configuring the catalog on the factory/processor, because a custom resolver can take precedence over the default catalog.

DOM configuration snippet (placed inside a method that already has a `Path` variable named `catalog`):

```java
DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setFeature(XMLConstants.USE_CATALOG, true);
factory.setAttribute(CatalogFeatures.Feature.FILES.getPropertyName(),
        catalog.toUri().toString());
factory.setAttribute(CatalogFeatures.Feature.RESOLVE.getPropertyName(), "strict");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

var builder = factory.newDocumentBuilder();
// Do not call builder.setEntityResolver(...) in an automatic integration test.
```

This is a **configuration excerpt** using the imports and variables already stated, not a standalone Java program. After configuring, parse the same XML fixture and assert the node text. Tests should cover two cases: with `USE_CATALOG=true` and valid `FILES`, mapping takes effect; without valid `FILES`, do not assume the parser will find a catalog on its own.

For SAX, StAX, schema validation, or XSLT, use the appropriate factory and configuration point of each API; consistently verify **which resource the actual processor uses**. When the application registers a custom resolver, explicitly test the order among custom resolver, catalog, and fallback. A custom resolver returning `null` may allow the parser to proceed to try the catalog; a custom resolver returning data may prevent the catalog from being consulted.

## 6. Missing Resource Cases: Diagnosing the Right Error Class

At least three error categories must be separated:

1. **No matching entry:** the input ID matches no `system`/`public`/`uri` entry. With `strict`, check for `CatalogException` directly at the resolver.
2. **Mapping exists, but target file is missing/unreadable:** lookup may succeed; failure occurs when the parser opens the `file:` URI or processes the DTD/schema. Inspect the chosen path, access permissions, fixture data, and exception cause.
3. **File exists, but content is wrong/corrupted:** e.g., DTD is missing an entity declaration, XSD imports the wrong namespace, or XSLT includes the wrong stylesheet. Parsing may fail or succeed with unintended content; tests must assert output structure/values, not just `assertDoesNotThrow`.

When a catalog is corrupted or some configured resources are unreadable, having the processor continue via another resolution path can mask configuration errors. To detect this, use an isolated catalog for the fixture, verify the catalog file and targets exist before positive tests, enable `strict`, and always include at least one concrete mapping assertion. Do not rely solely on the resolver-creation API not throwing an error.

## 7. Out-of-Contract Inputs and Security Boundaries

Besides IDs absent from the catalog, write tests for strings that **must never be granted resolution**: `file:///...`, `jar:file:...`, external hosts, XML containing `DOCTYPE` when the module only accepts DTD-less documents, relative paths escaping allowed directories, malformed IDs, or public/system IDs not on the approved list.

There are two independent control layers:

- **Application contract**: validate ID/scheme/host allowlists or reject `DOCTYPE` if unneeded; decide to refuse unfamiliar inputs before invoking the parser.
- **Parser/JAXP configuration**: set external resource access restrictions such as `XMLConstants.ACCESS_EXTERNAL_DTD` and `XMLConstants.ACCESS_EXTERNAL_SCHEMA`; use `FEATURE_SECURE_PROCESSING` and corresponding parser limits. If business logic does not need DTDs, configure the parser to forbid `DOCTYPE` using a parser-supported feature. If DTDs are needed, allow only controlled local copies.

Understand the limits: `ACCESS_EXTERNAL_*` properties govern accesses performed by the processor; resources supplied by a custom resolver follow separate rules. Never treat `RESOLVE=continue` as a secure solution because it permits fallback. Nor does `RESOLVE=ignore` guarantee a document remains valid after a missing DTD/entity. True network-safety tests should run in an isolated environment or with outbound traffic monitored/blocked, rather than assuming an `.invalid` domain proves no connection was attempted.

Schema/XSLT tests should also check sibling properties such as `ACCESS_EXTERNAL_STYLESHEET` on the transform processor. Test conditions vary by API; do not blindly apply the DTD path identically to XSD and XSLT.

## 8. Test Review Checklist and Common Mistakes

Before accepting a test suite, review in order:

1. **Reproducible fixtures:** the catalog is valid XML with the correct OASIS namespace; catalog file URI is absolute; all local files are explicitly created and cleanable.
2. **Mapping verification:** compare input ID against output local URI, then assert a marker present only in the local file via a parser test.
3. **Meaningful negative tests:** distinguish missing entry, missing file, wrong file, out-of-contract ID, and malformed XML; avoid catching every exception and counting it as PASS in production code.
4. **No unintended fallback:** specify `strict`/`continue`/`ignore` explicitly; verify the processor uses the right resolver and makes no network access when policy forbids it.
5. **No environment dependence:** do not hard-code drive letters, current working directories, proxies, or network resources; use `Path.toUri()`, temporary fixtures, and semantic error conditions.
6. **Valid for the Java version in use:** run on the actual JDK version and set `--release` appropriately. Avoid internal `com.sun.*` implementation classes and catalog mechanisms no longer relied on in application code.

Most common mistakes: confusing `strict` with verifying the target file exists; asserting only "no exception"; expecting `prefer="public"` to beat a matching `system` entry; using relative URIs without controlling the base URI; letting `continue` hit the network in CI; thinking catalog replaces anti-XXE settings; and lumping every failure into "mapping not found."

## 9. Self-Check Questions

- A catalog has `<system ... uri="absent.dtd"/>`; `resolveEntity` returns non-null, yet parsing fails. Is this a missing mapping or a missing target resource? Explain which layer detects it.
- If `RESOLVE` is changed from `strict` to `continue`, which assertion still holds on SAX `EntityResolver`, and why must we not infer that the parser will stay offline?
- Why is a test asserting only `matched != null` weaker than one checking `getSystemId()` and the post-parse entity value?
- When XML sends `SYSTEM "invoice.dtd"` while the catalog only has an absolute URI, what factors affect matching and when should the contract be fixed instead of using `systemSuffix`?
- Should an application that normally forbids `DOCTYPE` enable XML Catalog to accept arbitrary `DOCTYPE`s, or reject them at the input boundary?

**Knowledge summary:** good XML Catalog testing must prove that **valid IDs map to the right fixture and the parser actually uses it**, while proving **invalid IDs, missing mappings, and missing target files are handled according to policy**. Place these checks inside current JAXP security configurations so tests are both accurate and independent of external resources.

### Current References

- [Java SE 21 — Package javax.xml.catalog](https://docs.oracle.com/en/java/javase/21/docs/api/java.xml/javax/xml/catalog/package-summary.html)
- [Java SE 21 — CatalogFeatures, precedence order, and RESOLVE](https://docs.oracle.com/en/java/javase/21/docs/api/java.xml/javax/xml/catalog/CatalogFeatures.html)
- [Java SE 21 — CatalogResolver (SAX, StAX, schema, transform)](https://docs.oracle.com/en/java/javase/21/docs/api/java.xml/javax/xml/catalog/CatalogResolver.html)
- [Java SE 21 — JAXP Security Guide](https://docs.oracle.com/en/java/javase/21/security/java-api-xml-processing-jaxp-security-guide.html)