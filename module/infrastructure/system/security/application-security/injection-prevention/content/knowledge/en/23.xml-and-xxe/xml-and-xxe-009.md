# XPath After Parsing: Protecting XML Queries After Safe Parsing

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish the **XML parsing stage** from the **XPath evaluation stage** and explain why preventing **XML External Entities (XXE)** does not automatically prevent **XPath injection**.
2. Identify untrusted XML sources from HTTP, file uploads, message queues, SOAP, SAML, configs, databases, and third-party integrations.
3. Configure parsers to **disallow DTD/external entities when unneeded**, prevent unintended resource access, and bound size/resources.
4. Keep **XPath expressions** application-defined; pass dynamic data via **variable binding** or filter via tree APIs instead of string-concatenating expressions.
5. Write Python examples with `defusedxml.ElementTree` and `lxml.etree.XPath`, and Java examples with JAXP `DocumentBuilderFactory` and `XPathVariableResolver`.
6. Handle namespaces, data types, XPath 1.0/2.0/3.x differences, structural XPath parts requiring allowlists, and query scope limits.
7. Control **permissions on XML documents/nodes**, result uniqueness, sensitive data, caching, compute resources, and error handling.
8. Build a test matrix covering parser XXE, XPath predicate injection, namespaces, multi-tenant data, anomalous results, and post-processing features like XInclude/XSLT.

## 1. Where Does "XPath After Parsing" Sit in the Processing Flow?

XML (*eXtensible Markup Language*) stores data as structured elements, attributes, and text. An application can receive XML, build a DOM/`ElementTree`, and then use XPath to find nodes or evaluate a condition.

Example input:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<directory>
  <users>
    <user id="u-101" tenant="a" active="true">
      <name>An</name>
    </user>
    <user id="u-102" tenant="b" active="true">
      <name>Binh</name>
    </user>
  </users>
</directory>
```

The application wants to look up a `user` by `id`. There are two distinct interpretation steps:

```mermaid
flowchart TD
    A["HTTP / file / queue: XML bytes"] --> B["Limit size and source type"]
    B --> C["XML parser with anti-DTD/XXE policy"]
    C --> D["XML tree / DOM"]
    E["Client input: userId"] --> F["Parse type, length, check permissions"]
    D --> G["XPath evaluator"]
    H["Application-fixed XPath source"] --> G
    F --> I["XPath variable binding"]
    I --> G
    G --> J["Node-set / scalar result"]
    J --> K["Verify cardinality, tenant, permissions, and output"]
```

**Stage 1 — XML parsing:** bytes are turned into a tree. The parser may encounter DTDs, entity declarations, external references, namespaces, or other XML features.

**Stage 2 — XPath evaluation:** an **expression** selects data on the parsed tree. If the application concatenates client-supplied values into the expression, it may accidentally let the client control query syntax.

Both stages must be defended **independently**:

- A parser safe against XXE **does not automatically** prevent an XPath predicate from having operators injected.
- An XPath with proper variable binding **does not automatically** stop an earlier parser from processing external entities.
- Neither of the above **verifies** user authorization on the accessed document/node.

This is the core focus of **XPath after parsing** in the *XML and XXE* chapter of the injection prevention module.

## 2. Four Trust Boundaries to Maintain

| Boundary | Input Data | When Risk Arises | Core Defense |
| --- | --- | --- | --- |
| **XML bytes → parser** | XML from requests, files, services | DTDs, entities, network/file resolution, resource abuse | Parser hardening, prohibit DTD/XXE, resource limits |
| **Application value → XPath source** | IDs, usernames, filter conditions | String concatenation turns values into operators/predicates | Fixed XPath + variable binding |
| **XPath result → business resource** | Node-sets, text values | Returning cross-tenant nodes, multiple results, leaking secrets | Authorization, scoping, cardinality, and schema checks |
| **Result → downstream sink** | Text/XML extracted from document | Data concatenated into HTML, SQL, shell, templates | Context-appropriate output encoding or parameterization |

An "XML login" feature also has a separate password-authentication boundary. Finding a `user` node via XPath does not prove the user authenticated validly. This lesson focuses on **reading/evaluating XPath**, not using XPath as a substitute for authentication or authorization.

## 3. XXE Occurs Before XPath Runs

An XML document can contain DTDs and entity declarations. Depending on parser, configuration, and context, an external entity can instruct the parser to access **local resources or external URLs** while building the XML tree.

Illustrative DTD structure example referencing no real files:

```xml
<!DOCTYPE directory [
  <!ENTITY example "value defined inside DTD">
]>
<directory>
  <note>&example;</note>
</directory>
```

Even internal entities remind us that a parser can do more than create nodes from tags. **XXE** specifically involves external entities/references and how the parser resolves them; massive entity expansion can also cause resource exhaustion. If XML is used solely for exchanging ordinary business data, the safest approach is usually **rejecting DTDs**, disabling external entity resolution, and disabling automatic network/file access.

Settings that must be reviewed include:

- **DOCTYPE/DTD:** is it needed for this use case? If not, reject it.
- **External general and parameter entities:** disallow parser resolution unless a special requirement exists.
- **External DTD loading/validation:** do not automatically fetch external resources.
- **XInclude:** do not automatically follow includes to out-of-scope files/URLs.
- **Schema validation:** do not automatically fetch remote schemas from `schemaLocation` without a catalog/trust policy.
- **XSLT:** do not allow arbitrary stylesheets/user expressions to call document-reading functions or open files/networks.
- **Entity expansion / document depth:** bound bytes, node counts, depth, and processing time.

**Precision note:** an API option like `no_network=True` generally restricts networking only; it is **not standalone proof** that all local files or resolvers are blocked. Combine appropriate flags, reject DTDs when unneeded, and test the exact deployed parser/version.

## 4. XPath Injection: The Bug Occurs in Query Source, Not XML Bytes

Suppose the application wants to select a node:

```xpath
/directory/users/user[@id='u-101']
```

A developer constructs the expression by concatenating `userId` into a string:

```python
# UNSAFE: user_id may come from the request.
expression = "/directory/users/user[@id='" + user_id + "']"
matches = xml_root.xpath(expression)
```

With an ordinary value `u-101`, the expression selects the right node. If the input is not a valid ID and instead contains **quotes and XPath operators**, the predicate structure can be altered.

Conceptual example illustrating only the semantic change:

```text
Expected input:
  u-101

Expression:
  /directory/users/user[@id='u-101']

Out-of-contract input:
  nobody' or 'a'='a

Expression after string concatenation:
  /directory/users/user[@id='nobody' or 'a'='a']
```

In XPath 1.0, `'a'='a'` evaluates to true, potentially causing the predicate to select more nodes than intended. This is **XPath injection**, even if the XML parser was hardened against XXE.

No shell commands or altered XML bytes are needed. Data was placed in the **wrong syntactic role**: instead of acting as a string value compared to `@id`, it became part of an expression interpreted by the XPath parser.

### Root Cause

- `xml_root.xpath(...)` expects an **expression language**.
- `user_id` should be strictly a **value**.
- String concatenation lets `user_id` alter syntax.
- Safe XML parsing protects only the preceding stage; it does not check who wrote the expression.

**Do not fix by merely replacing quotes or stripping a few characters.** XPath has literals, operators, functions, and version-specific syntax; the primary solution is **binding**.

## 5. The Right Principle: Fixed Expressions, Bound Values

A secure query keeps the XPath source constant:

```xpath
/directory/users/user[@id=$target_id]
```

Dynamic data is passed separately under the variable name `target_id`. The engine parses the **application-controlled expression source** and uses the variable value for comparison, never parsing the variable's contents as XPath code.

```text
Application-owned XPath source:
  /directory/users/user[@id=$target_id]

Bound value:
  target_id = "nobody' or 'a'='a"

Meaning:
  Find @id whose literal value equals that exact string;
  DO NOT add an `or` operator to the predicate.
```

This mirrors the **parameterized SQL** principle, yet **XPath and SQL have separate APIs, grammars, and data types**. You cannot use JDBC `PreparedStatement` to bind XPath; use the **variable mechanism of the specific XPath evaluator** or use a tree-traversal API without building dynamic expressions.

If your XPath library **does not support variable binding**, prefer **a fixed query with code-side value filtering**, or switch to a library supporting binding; avoid hand-rolling a universal `escapeXPath()` function.

## 6. Python: Parse Safely, Then Filter with `ElementTree`

When you only need to traverse a small XML tree and compare attributes, a full XPath engine is unnecessary. For instance, use `defusedxml` to reject DTDs/entities per policy, then use a **fixed node-selection path** and compare strings in Python.

```python
from defusedxml import ElementTree as SafeET

MAX_XML_BYTES = 256 * 1024

def find_user_name(xml_bytes: bytes, user_id: str) -> str | None:
    if not isinstance(xml_bytes, bytes) or len(xml_bytes) > MAX_XML_BYTES:
        raise ValueError("Invalid or oversized XML")
    if not isinstance(user_id, str) or not (1 <= len(user_id) <= 64):
        raise ValueError("Invalid user_id")

    # This pattern disallows DTDs/entities since business logic needs none.
    root = SafeET.fromstring(
        xml_bytes,
        forbid_dtd=True,
        forbid_entities=True,
        forbid_external=True,
    )
    if root.tag != "directory":
        raise ValueError("Wrong XML document")

    # The XPath-like path below is an application constant; input is never concatenated.
    users = root.findall("./users/user")
    matches = [node for node in users if node.get("id") == user_id]

    if len(matches) != 1:
        raise ValueError("Not found or not unique")
    return matches[0].findtext("name")
```

**Why does this pattern reduce injection?**

1. `fromstring` builds the tree with a parser blocking DTD/entity features prohibited by policy, rather than parsing normally and expecting XPath to "filter XXE".
2. `root.findall("./users/user")` uses a fixed path; users cannot choose operators or node names.
3. Comparing `node.get("id") == user_id` is a **Python data comparison**, never interpreting `user_id` as expression source.
4. Result cardinality is checked; if the document has two `user` nodes sharing an ID, it does not silently return the first.
5. The result is **text from an XML source**; when rendered into HTML it still requires context-appropriate output encoding.

`defusedxml.ElementTree` has limited query capabilities compared to a full XPath engine. If business logic requires full namespaces/functions and variable binding, an engine like `lxml` can be used with carefully evaluated parser settings. **Never parse once with a safe library and then pass raw XML to an insecurely configured parser.**

**Limitation:** The example omits principal/tenant checks. Callers must verify the user has permission on the document and user record before returning the name; validating `user_id` format alone is not authorization.

## 7. Python `lxml`: Parsing XML with a Restricted Policy

`lxml.etree` supports XPath 1.0 and passing variables into expressions. Before using XPath, configure the parsing step itself.

Example for business XML **needing no DTD, entities, or networking**:

```python
from lxml import etree

MAX_XML_BYTES = 256 * 1024

def parse_directory(xml_bytes: bytes):
    if not isinstance(xml_bytes, bytes) or len(xml_bytes) > MAX_XML_BYTES:
        raise ValueError("Wrong XML type or exceeds limit")

    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        dtd_validation=False,
        attribute_defaults=False,
        no_network=True,
        huge_tree=False,
        recover=False,
    )
    root = etree.fromstring(xml_bytes, parser=parser)

    # Use case needs no DTD: reject all documents containing DOCTYPE.
    if root.getroottree().docinfo.doctype:
        raise ValueError("DTD is not permitted")
    if root.tag != "directory":
        raise ValueError("Wrong root element")
    return root
```

Purpose of each setting:

| Setting | Meaning | Limitation to Remember |
| --- | --- | --- |
| `resolve_entities=False` | Does not substitute entity references via this processing path | Does not replace DTD-prohibition policies or all resolvers |
| `load_dtd=False` | Does not request fetching DTDs for parsing | Not all external resource features are DTDs |
| `dtd_validation=False` | Does not enable DTD validation | Requires another validation mechanism if business logic needs it |
| `attribute_defaults=False` | Does not pull default attributes from DTDs | Does not replace XML schema policies |
| `no_network=True` | Restricts network access from the parser | **Does not automatically block local file access** on all paths |
| `huge_tree=False` | Does not relax protective limits for huge trees | Byte/time/node quotas remain necessary |
| `recover=False` | Does not attempt recovering malformed XML in ambiguous ways | Does not replace schema/authorization checks |
| Checking `doctype` | Rejects documents with DTDs per contract | Runs post-parse; combine with parser hardening and limits |

**Deployment caution:** Parser/resolver behavior depends on the `lxml`/libxml2 version and extensions used. Consult documentation for your exact deployed version, test DTD/external resource blocking, and avoid registering custom resolvers that open files/networks. If the requirement is **strictly prohibiting DTDs prior to parsing**, consider a parser/API supporting parse-time DTD rejection like `defusedxml` or a verified equivalent configuration; post-parse `doctype` checks alone do not eliminate early-stage resource consumption risks.

## 8. Python `lxml`: Compiled XPath with Variable Binding

After parsing XML per policy, use a **constant** XPath and bind `user_id`:

```python
from lxml import etree

FIND_USER = etree.XPath(
    "/directory/users/user[@id=$target_id]",
    smart_strings=False,
)

def lookup_user(xml_bytes: bytes, user_id: str):
    if not isinstance(user_id, str) or not (1 <= len(user_id) <= 64):
        raise ValueError("Invalid user_id type or length")

    root = parse_directory(xml_bytes)
    nodes = FIND_USER(root, target_id=user_id)

    if len(nodes) != 1:
        raise ValueError("User ID not found or duplicated")
    node = nodes[0]
    return {
        "id": node.get("id"),
        "name": node.findtext("name"),
        "tenant": node.get("tenant"),
    }
```

**Execution-statement protections:**

- `FIND_USER` is a fixed XPath source defined in code.
- `$target_id` is a **variable reference** inside the expression.
- `target_id=user_id` supplies the value to the XPath evaluator via binding; quotes and operators inside the string do not become XPath syntax.
- `smart_strings=False` controls string result/lifecycle types in `lxml`; it is **not an anti-injection mechanism**.
- `len(nodes) == 1` checks cardinality; "grabbing the first element" when multiple results match can pick the wrong object.

**Do not conclude this function enforces authorization.** It returns the `tenant` attribute as data; the service must check whether the caller has permission on the document and matching record before returning it. A record belonging to tenant B cannot be read merely because XPath bound safely.

### When Input Intentionally Looks Like XPath Code

Suppose `user_id = "nobody' or 'a'='a"`. With string concatenation in Section 4, it can alter the predicate. With `FIND_USER(..., target_id=user_id)`, the engine looks for **an `@id` attribute equaling that exact literal string**. If no such user exists, the result is empty.

This demonstrates **code/data separation** — not a claim that every XPath query path in the application is protected by one binding call.

## 9. Java JAXP: Hardening `DocumentBuilderFactory`

On the JVM, `DocumentBuilderFactory` and XML parser providers can support varying features. For business XML flows not using DTDs, a typical defensive configuration:

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public final class SecureXmlInput {
    public static Document parse(byte[] xml) throws Exception {
        if (xml == null || xml.length > 256 * 1024) {
            throw new IllegalArgumentException("XML too large or empty");
        }

        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

        // Reject DTDs; remaining flags provide defense in depth.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl", true
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities", false
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities", false
        );
        factory.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = factory.newDocumentBuilder();
        return builder.parse(new ByteArrayInputStream(xml));
    }
}
```

**Do not copy code while ignoring provider behavior:** Certain features/properties may not be supported by a particular XML parser. For a **mandatory** security requirement, if setting a protective feature fails, the application must **fail closed**, never silently catching the exception and parsing with default settings.

Also ensure:

- Cap **bytes from HTTP before passing to the parser**, not only `byte[].length` if upstream already buffered without bounds.
- Control charset, content type, schema/shape, and allowed fields; never trust arbitrary well-formed XML as valid.
- Verify the actual JAXP parser/dependency path at runtime; never assume all providers share identical defaults.
- If `SchemaFactory`, `TransformerFactory`, SAX/StAX, or XInclude runs later, **configure protections individually on each processor**; flags on `DocumentBuilderFactory` do not automatically propagate everywhere.
- Never enable external-resource fetching solely to "make legacy data run" without a threat model and controlled catalog.

## 10. Java JAXP: `XPathVariableResolver` Keeps Source Fixed

Once a `Document` is created safely, JAXP `XPath` supports **`XPathVariableResolver`** to supply values. Simple example avoiding shared global contexts across requests:

```java
import javax.xml.XMLConstants;
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class SecureXPathQuery {
    public static NodeList findById(Document doc, String userId)
            throws Exception {
        if (userId == null || userId.length() < 1 || userId.length() > 64) {
            throw new IllegalArgumentException("Invalid userId");
        }

        XPathFactory factory = XPathFactory.newInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        XPath xpath = factory.newXPath();

        xpath.setXPathVariableResolver((QName name) -> {
            if (name.getNamespaceURI().isEmpty()
                    && name.getLocalPart().equals("targetId")) {
                return userId;
            }
            throw new IllegalArgumentException("Unknown XPath variable");
        });

        XPathExpression expr = xpath.compile(
            "/directory/users/user[@id=$targetId]"
        );
        return (NodeList) expr.evaluate(doc, XPathConstants.NODESET);
    }
}
```

Points to verify:

1. `"/directory/users/user[@id=$targetId]"` is **application-defined** source, with `userId` never concatenated into it.
2. The resolver returns a `String` for `$targetId`, keeping input in the value role.
3. `XPath`/the resolver are created **per invocation**, reducing cross-request/cross-tenant leakage risks and thread-safety issues; never assume every provider is thread-safe.
4. `FEATURE_SECURE_PROCESSING` is defense in depth; it **does not replace document access rights**, result rules, or controls over provider extension functions.
5. If `setFeature` is unsupported in a required runtime, handle explicitly and **never fall back to uncontrolled expression sources**.
6. JAXP `javax.xml.xpath` typically serves XPath 1.0; if using Saxon/XPath 2.0/3.x, review binding APIs, data types, and extensions for the actual engine.

The consuming service must check `NodeList.getLength()`, ownership/tenant, record status, and output. A syntactically valid XPath expression does not establish valid authentication/authorization.

## 11. What If the XPath Engine Does Not Support Binding?

Not every XPath wrapper supports variable binding or supports it via the same API. Avoid "wrapping input in quotes and escaping internal quotes" as a **general protection strategy**.

Preferred options in order:

1. **Avoid dynamic XPath:** use tree-traversal methods and typed value comparisons in code.
2. **Choose an engine/API supporting binding:** use a variable resolver or equivalent API.
3. **Select expressions from a constant registry:** when changing the queried field, map an enum/allowlist to predefined expressions.
4. **If dynamic XPath is unavoidable due to special requirements:** use a builder/parser/AST matching the XPath version, keep structural assembly in trusted code, and add security tests; never rely on a hand-written generic sanitizer.

Example avoiding dynamic expressions:

```python
def find_by_attribute(root, field: str, needle: str):
    # Both attribute name and node set come from application allowlists.
    attribute_by_filter = {
        "id": "id",
        "tenant": "tenant",
    }
    if field not in attribute_by_filter:
        raise ValueError("Unsupported field")

    attr_name = attribute_by_filter[field]
    return [
        node for node in root.findall("./users/user")
        if node.get(attr_name) == needle
    ]
```

When `field` is **structure** and `needle` is **value**, separate the two: choose structure via an allowlist, and compare values using data operations.

## 12. XPath Paths, Axes, Functions, and Predicates: What Must Be Fixed

An XPath expression can contain multiple syntactic components:

```xpath
/directory/users/user[@active='true' and @id=$target_id]/name/text()
```

| Component | Example | May Clients Supply Raw Text? |
| --- | --- | --- |
| Root/path | `/directory/users/user` | Typically no; pick from constant registry |
| Axis | `child::`, `descendant::`, `ancestor::` | No, if only ID lookups are needed |
| Node test | `user`, `*`, `text()` | No; wildcards can broaden scope |
| Predicate operator | `and`, `or`, `=` | No; business logic selects approved filters |
| Literal/variable | `$target_id` | Dynamic values via binding |
| Function | `contains()`, `starts-with()`, `local-name()` | Only functions needed by business logic |
| Namespace prefix | `d:user` | Code-defined prefix/URI registry |
| Union | `|` | Never let input add result branches |
| Parent/descendant navigation | `..`, `//` | Never allow escaping permitted tree scope |
| XPath extension functions | Provider-specific | Disable/restrict on untrusted sources |

A string **with no quotes** can still carry XPath syntax such as operators, functions, or paths. Thus, "banning quotes" is not a general solution for XPath injection.

If an API needs to accept query types, use an enum:

```json
{ "lookupBy": "id", "value": "u-101" }
```

The server maps `id` to constant expression `/directory/users/user[@id=$value]` and `email` to another constant expression if offered. Never accept `lookupBy="/directory//user | //secret"` to choose the query path dynamically.

## 13. Namespaces: Valid XML Yet XPath Can Return Empty

An XML document with a **default namespace**:

```xml
<?xml version="1.0"?>
<directory xmlns="urn:example:directory">
  <users>
    <user id="u-101"><name>An</name></user>
  </users>
</directory>
```

The XPath:

```xpath
/directory/users/user[@id=$target_id]
```

typically **does not** match namespace-qualified nodes, because in XPath 1.0 unprefixed element names inside expressions do not automatically inherit the XML document's default namespace.

A clear approach in `lxml` is binding a code-chosen **namespace prefix**:

```python
from lxml import etree

NS = {"d": "urn:example:directory"}
FIND_NAMESPACED_USER = etree.XPath(
    "/d:directory/d:users/d:user[@id=$target_id]",
    namespaces=NS,
    smart_strings=False,
)

# root: a document parsed under a safe policy.
nodes = FIND_NAMESPACED_USER(root, target_id="u-101")
```

**Security point:** Never react to namespace mismatches by switching XPath to `//*[local-name()='user']` across the entire document without re-evaluating scope. Overly broad expressions can select nodes sharing a local name from another namespace, such as an extension or a sensitive XML section.

Namespace URIs/prefixes must be determined by a **trusted schema/data contract**, never accepting arbitrary client-chosen namespace strings if doing so widens query targets.

## 14. XPath 1.0, 2.0/3.x, and Data Types

XPath spans multiple versions and engines. Syntax, types, and binding mechanisms are not identical across all of them:

- **XPath 1.0** is common in DOM/JAXP and libxml2/`lxml`. It uses node-sets, booleans, numbers, and strings with specific coercion rules.
- **XPath 2.0/3.x** supports richer type systems and sequences in compatible engines.
- Some engines add **extension functions** and ways to access external resources; impacts depend on configuration.
- XQuery is a related language with its own capabilities and APIs; do not assume XPath binding patterns transfer verbatim.

### Why Does Type Validation Still Matter After Binding?

Suppose the application compares `@quantity` against a numeric threshold. Using XPath 1.0 with careless string/number casting can produce unexpected results due to XPath's **coercion semantics**. Even a syntactically safely bound query needs checks on:

1. Is the compared field text or numeric?
2. Is numeric input bounded in length, range, precision, and format?
3. How does the XML schema constrain the attribute value?
4. Is an exact string comparison required for IDs instead of numeric comparison?
5. Are `NaN`/`Infinity`, whitespace, number formatting, empty results, or multiple nodes handled?

For IDs, prefer **exact string comparison** and strict format rules. Never let an engine coerce to numbers just for convenience. For currency, quantities, or permissions, parse data into trusted domain types before making decisions.

## 15. Query Scope: From XML Document to Authorized Objects

An XPath can select a node cleanly in syntax yet **violate scope**.

Suppose the backend holds one document containing multi-tenant data:

```xml
<directory>
  <users>
    <user id="u-101" tenant="a"><name>An</name></user>
    <user id="u-102" tenant="b"><name>Binh</name></user>
  </users>
</directory>
```

A caller in tenant A must not read tenant B's data simply by sending `userId=u-102` through a safe XPath variable.

To prevent **Broken Object Level Authorization (BOLA/IDOR)**:

- Derive principal and tenant membership from verified authentication context.
- Never trust client-sent `tenantId` or `X-Tenant-Id` as proof of authorization.
- Verify caller permissions on the **document**, and where needed on **each node/record**.
- If documents span multiple tenants, partition data at the storage/query layer rather than relying on UI filtering.
- Bind or compare **server-verified tenant scope**, never an arbitrary tenant from the request.
- Check result cardinality: empty, single, multiple — handle per contract.
- Never return entire DOM nodes, internal attributes, or XML fragments when the API needs only one field.
- Scope result caches by tenant, principal, document version, and permissions.

Post-lookup check example:

```python
def authorized_public_user(node, authorized_tenant: str):
    # authorized_tenant is supplied by the authentication/authorization layer.
    if node.get("tenant") != authorized_tenant:
        raise PermissionError("Unauthorized to access record")
    return {
        "id": node.get("id"),
        "name": node.findtext("name"),
    }
```

This example shows a **record-level check** only; it does not replace storage/document-level authorization. If XML lacks a `tenant` attribute, external metadata may be a more reliable authority.

## 16. Selecting One vs. Many Nodes: Cardinality Is a Security Condition

When queries return node-sets, developers often write:

```python
# RISK if the API expects exactly one user:
result = root.xpath(expression)
user = result[0] if result else None
```

If predicate injection or duplicate IDs cause multiple nodes to match, taking `result[0]` can:

- Pick the wrong user based on document order.
- Pick a higher-privileged user.
- Return a coincidental match instead of flagging corrupted data.
- Mask the existence of duplicate records sharing an identifier.
- Create behavioral differentials across parsing/schema/namespace layers.

Define explicit contracts:

| Goal | Valid Cardinality | When Outside Expectations |
| --- | --- | --- |
| Unique ID lookup | Exactly 1 | Reject/not found or flag duplicate data |
| List query | Bounded 0..N | Pagination, size caps, auth per result |
| Condition check | Boolean | Evaluate on authorized data |
| Read required field | Exactly 1 valid scalar | Schema/data validation error |
| Read optional field | 0 or 1 | Never fall back to another node |

**Limiting result count** does not replace authorization: taking "the first 5 results" can still expose another tenant's records if scope filters are missing.

For sensitive actions such as authentication, permission decisions, or financial transactions, **do not use XML/XPath user lookups as the primary authentication mechanism**; use dedicated identity/credential flows.

## 17. XML Structure May Still Be Untrusted Despite Fixed XPath Source

When XML comes from partners or users, keeping XPath expressions constant does not make document contents trustworthy.

For example, a document could contain:

- Two elements sharing the same ID.
- Nodes nested in unexpected positions.
- Out-of-contract namespaces or element names.
- Missing, extra, or mistyped attributes.
- Text values containing special characters for HTML/logs.
- Excessive node counts or nesting depth.
- Self-declared internal references, ID/IDREFs, or file paths from partners.
- Self-declared `active`, `role`, or `owner` fields without authority over those attributes.

Combine safely implemented **schema validation or structural validation**:

1. Verify root namespace/name, element order, and element types when required by business logic.
2. Parse types and enforce data constraints post-parse.
3. Check key uniqueness, node counts, and size limits.
4. Never treat `role`/`tenant` from unverified XML as an authorization decision.
5. When using XSD, prevent validators from fetching remote schemas out of policy; configure `ACCESS_EXTERNAL_SCHEMA` or appropriate resolvers/catalogs.
6. When content carries XML digital signatures, perform signature verification and **bind the exact verified node to the node consumed by business logic**; prevent node/ID confusion (XML signature wrapping).
7. Never equate "well-formed XML" with "trusted business object".

**A safe XPath and an XXE-safe parser only protect two syntactic layers**, not data correctness or permissions.

## 18. XPath Extension Functions and Host Object Capabilities

An XPath evaluator may expose **extension functions** registered by the library or application. Not all engines merely evaluate pure operators over an XML tree.

If the application permits custom functions accessing databases, filesystems, networks, or internal services, a user-controlled expression can do far more than select nodes.

Inspect:

- Who constructs the **expression source**? Do users genuinely need to author XPath?
- How are namespaces for extension functions configured?
- Do custom functions have side effects or return sensitive data?
- Are there unintended document/URI/module resolvers?
- Are nodes from multiple documents/tenants placed into one evaluation context?
- Are contexts or compiled expressions reused across requests with mutable variable resolvers?
- If the engine is XPath 2.0/3.x or XQuery, does it allow extended function/module/URI resolution?

The preferred defense is **never letting users write XPath source**. If business logic truly needs free-form expressions, enforce a **grammar/AST allowlist**, minimal function set, authorized data sources, resource limits, and execution isolation fitting the threat model.

Never treat `secureProcessing=true` or a "sandbox" flag as sufficient proof that the engine has no path to host functions.

## 19. XInclude, Schemas, XSLT, and XQuery Are Independent Processing Steps

An application may parse XML safely and continue to:

```text
XML parse
  -> XPath lookup
  -> XInclude expansion
  -> schema validation
  -> XSLT transformation
  -> serialize HTML/PDF
```

Protections at the first step **do not automatically propagate** to later steps.

| Step | What to Review | Example Principle |
| --- | --- | --- |
| **XInclude** | Does it process `xi:include` or read files/URLs? | Disable if unneeded; resolver/allowlist |
| **XSD validation** | Can schemas import/include external resources? | Trusted local schema catalog; block external access |
| **XSLT** | Stylesheet source, `document()`, extension functions, output | Trusted stylesheets, access controls, proper sandboxing |
| **XQuery** | Query source, external variables, modules/collections | Variable binding, source allowlists, resource resolvers |
| **XML serialization** | Is output used in HTML/scripts/attributes? | Context-appropriate encoding; avoid raw text concatenation |
| **PDF/HTML rendering** | Does it fetch URLs, files, fonts, or images from content? | Network/file policies, worker limits |

Example never to trust:

```python
# MODEL FLAW: safely parsing XML earlier does not make
# client-sent query_source safe for a downstream engine.
query_source = request_json["query"]
result = privileged_xquery_engine.execute(query_source)
```

Similarly, a user-submitted XSLT stylesheet must be treated as **an interpreted program**, not "merely presentation formatting". Never enable resolver/file/network access simply because the input XML passed a safe initial parse.

## 20. Performance: Bound XPath Can Still Consume Heavy Resources

Even without injection, a valid query can burn heavy CPU/RAM if the XML tree is massive or the expression is expensive:

- XML input has millions of nodes or extreme depth.
- XPath uses the descendant axis `//` on a huge tree.
- A rule matches many nodes and repeats evaluation per record.
- Functions like `contains()` run across many long strings.
- A massive returned node-set is serialized completely.
- DOM retains multiple copies of the same document in memory.
- Query expressions are recompiled for every item.
- An extension function invokes DB/network calls repeatedly.

Mitigations:

1. Limit request body/XML bytes **before** the parser.
2. Limit depth, node count, parse time, and process resources when required by the threat model; use streaming SAX/StAX if full DOM is unneeded.
3. Use **constant** XPath expressions with controlled compilation/caching if supported, without caching mutable request contexts.
4. Prefer narrow paths and small documents/partitions rather than scanning all tenants.
5. Block user queries with arbitrary XPath source; if permitted, enforce dedicated grammars/quotas.
6. Bound result count, query count, text output size, and processing time.
7. Handle timeouts at a layer capable of actually stopping work; HTTP timeouts alone may merely stop waiting.
8. Classify malformed XML, policy denials, XPath data mismatches, auth failures, and resource limits in telemetry without returning sensitive details.

**Variable binding prevents data from becoming XPath syntax; it does not stop a fixed XPath from running too long over a giant document.**

## 21. Logs and Errors: XML Data Remains Untrusted Data

When XML or XPath fails, applications can inadvertently log:

- Entire XML payloads containing PII, credentials, tokens, or document content.
- Raw XPath expressions/variables containing private data.
- Parser exceptions with file paths or accessed URIs.
- Stack traces, classpaths, schema directories, and internal configs.
- Result nodes or objects belonging to other tenants.

Suggested audit event:

```json
{
  "event": "xml.xpath.lookup",
  "documentType": "directory",
  "tenantId": "tenant-a",
  "queryId": "find-user-by-id",
  "resultCount": 1,
  "outcome": "success",
  "correlationId": "req-204"
}
```

`tenantId`, `queryId`, and `outcome` must be **server-determined/verified**, never copied from self-declared fields as proof of permissions. Never log raw XML or XPath variables in general logs just for debugging.

For parser and validation errors:

- Return stable error codes to clients; avoid exposing file paths, external URIs, and parser implementation details.
- If documents carry confidential info, restrict log access permissions and retention.
- Never "retry until it works" with a DTD-enabled parser or string-concatenated XPath expression when the safe path fails.
- Never fall back to broader queries like `//*` when a scoped expression returns empty.
- Never turn "unauthorized" errors into info allowing account or out-of-scope document enumeration.

## 22. Common Anti-Patterns

| Anti-pattern | Why Incorrect? | Better Approach |
| --- | --- | --- |
| Disabling XXE only, then concatenating `userId` into XPath | Parser security differs from XPath expression security | XPath variables, fixed expressions |
| Binding XPath only, while using default XML parser | XXE/entity expansion can occur **before** XPath | Harden parser/DTD/resource policies |
| Escaping `'` or `"` in input | XPath has varied syntax; manual escaping breaks across versions/contexts | Use XPath variable binding |
| Selecting nodes via `//user` across whole document | Escapes scope; can grab unintended nodes | Narrow root/path, authorization |
| Taking `results[0]` regardless of count | Masks duplicate data / picks wrong user | Enforce contract cardinality |
| Letting clients send raw XPath | Grants unexpected structural/field query power | Lookup enum → expression registry |
| Using `local-name()` tree-wide to fix namespaces | Ignores namespaces and widens scope | Namespace mapping with trusted URIs |
| Trusting `no_network=True` blocks all file access | Network and file resolvers are separate | Disable DTD/entities and resolvers, test |
| Catching XML feature errors and parsing with defaults | Fails open into insecure parser | Fail closed |
| Using schema URLs from XML input | Validator can fetch remote schemas | Trusted local schemas/catalogs |
| Re-parsing safe XML with another engine | Re-opens XXE/DTD in second parser | Keep tree or configure every parser |
| Putting XPath result raw into HTML | Causes XSS at downstream sink | HTML output encoding |
| XPath input belongs to tenant B, caller is A | Binding does not verify object ownership | Principal/tenant authorization |
| Allowing XPath extensions to call DB/services | Exposes host capabilities to expressions | Source allowlists, function permissions |
| Logging entire XML on error | Leaks PII/secrets | Structured logs and redaction |
| Scanning giant documents with constant queries | Resource exhaustion still exists | Byte/node/time/result quotas |

**Terminology note:** "XML injection", "XXE", "XPath injection", "XSLT injection", and "XML signature wrapping" may be related yet are **not synonymous**. Describe the exact data source and parser/evaluator for each sink accurately.

## 23. Code Review Checklist: XML First, XPath Second

In a PR adding XML and XPath handling, answer:

1. Where do XML bytes come from? HTTP body, file, DB, queue, SOAP/SAML, or authenticated service?
2. Are bytes capped before reading into memory and the parser?
3. Does the parser need DTDs, external entities, or XInclude? If not, are they explicitly **rejected/disabled**?
4. Are external DTDs, external general/parameter entities, and schema imports/remote resources blocked per required API?
5. Are parser flags actually supported by the provider? Do config errors fail closed?
6. Are XML schema/namespace/structure and scale checked prior to querying?
7. Does XPath source come from **code constants/registries** or concatenation with request/DB values?
8. Does dynamic data use **variable binding** or post-parse code filtering?
9. If fields/operators/paths are dynamic, are they chosen from an **application allowlist**?
10. Are custom XPath extension functions and host object access prohibited or restricted?
11. Are namespace mappings configured from trusted schemas rather than client-supplied strings?
12. Do expressions use narrow paths, explicit roots, and avoid unnecessary `//*`?
13. Are result counts and uniqueness checked?
14. Is principal/tenant/object authorization checked **before and after lookup when needed**?
15. Are returned fields/attributes authorized rather than serializing raw DOMs unintentionally?
16. Are XML results encoded/bound per downstream sinks such as HTML, SQL, or shell?
17. If running XSLT/XQuery/schema validation/XInclude, is **each processor** hardened?
18. Are depth, node count, total query count, CPU/time/output limits enforced?
19. Does error handling avoid falling back to "easier-to-run yet less secure" parsers or expressions?
20. Do tests run on the exact XML parser, XPath engine, Java/Python runtime, and dependency versions?

A function named `safeParseXml()` or `secureXPath()` **is insufficient evidence**. Inspect the actual implementation, dataflow, and enforced boundaries.

## 24. Test Matrix: Proving Two Independent Boundaries

Use dummy data and small XML documents; run tests in authorized environments without granting production file/network/secret permissions to the XML worker.

| Test Case | Condition/Input | Expected Result |
| --- | --- | --- |
| Valid XML | Directory XML with one user | Parses and selects expected node |
| Malformed XML | Unclosed tag | Parser rejects, no fallback |
| Wrong XML root | Root is not `directory` | Rejected |
| Oversized XML | Payload exceeds byte limit | Rejected before parser |
| Internal DTD | Document contains `DOCTYPE` | Rejected if policy needs no DTD |
| External entity | XML has external entity pointing to authorized test fixture | Zero file/network access; parser rejects |
| Parameter entity/DTD | DTD has external reference to fixture | Does not resolve external source |
| Large entity expansion | Entity expansion test in sandbox | Does not exceed resource caps |
| Deep XML | Deeply nested tree | Bounded by parser/worker policy |
| XInclude | Document contains `xi:include` | Does not auto-resolve if disabled |
| Remote schema | XML has out-of-policy `schemaLocation` | Validator does not auto-fetch |
| Valid query ID | `u-101` | Selects exactly one user |
| Predicate-like input | `nobody' or 'a'='a` | Bound as literal; does not expand node-set |
| Brackets/operators | Input contains `]`, `\|`, `or` | Does not alter XPath source |
| Client-sent XPath path | `//*` or arbitrary path | API rejects as out-of-contract |
| Unknown lookup field | Field outside enum | Rejected |
| Duplicate ID | Two nodes with same `id` | Does not arbitrarily pick the first |
| No results | Non-existent ID | Consistent not-found handling |
| Valid namespace | XML uses valid default namespace | Prefix-mapped query selects properly |
| Unknown namespace | Document uses out-of-contract URI | Never falls back to tree-wide wildcard query |
| Different tenant | Principal A requests user B | Rejected by authorization despite safe binding |
| Privileged attribute | XML contains client-filled `role=admin` | Not trusted as verified permission |
| HTML-like text result | Name contains markup characters | Proper output encoding; zero XSS |
| Host function | Expression attempts disallowed extension | Capability absent in policy |
| Expensive XPath | Huge document/dense lookups | Blocked by resource limits |
| Reparse | Safe XML parsed again by another library | All parsers enforce policy, or no re-parse |
| Downstream XSLT/XQuery | Document enters second engine | Engine has independent source/binding/resource policies |
| Cross-tenant cache | Two tenants share similar user IDs | No cross-contamination of documents/results |
| Logging | XML contains fake secret | Secret absent from logs/errors |
| Real provider tests | Alternative Java parser/XPath engine provider | Config is never silently ignored |

### 24.1. Unit Test Proving XPath Variable Binding

Using `parse_directory` and `lookup_user` from earlier sections:

```python
XML = b"""<directory>
  <users>
    <user id="u-101" tenant="a"><name>An</name></user>
  </users>
</directory>"""

def test_regular_lookup():
    result = lookup_user(XML, "u-101")
    assert result["name"] == "An"

def test_predicate_text_is_literal():
    try:
        lookup_user(XML, "nobody' or 'a'='a")
    except ValueError:
        pass
    else:
        raise AssertionError("Input must not expand XPath results")
```

This test proves **one logical property**: XPath-like syntax in input does not make the query return another user. Add engine-level tests ensuring XPath sources stay immutable and no alternate code path concatenates input into expressions.

### 24.2. What Must Parser XXE Tests Observe?

Do not check only that the API returns HTTP 400. In an isolated environment, create **dummy resource fixtures** and verify:

- The parser does not read the fixture file if the document contains an external entity.
- The parser sends no requests to test hosts.
- Documents with DTDs are rejected per contract.
- The parser has no fallback enabling DTDs upon errors.
- Outputs, logs, and exceptions contain no fixture data.
- Resource limits operate on deep/large inputs.

Never use paths to real sensitive files to prove XXE. **Using dummy resources in an authorized environment** is sufficient to verify the policy.

## 25. Practice Scenario: Multi-Tenant XML Profile Lookup API

An application accepts synced XML from a third party, storing all tenant profiles in one document. An endpoint looks up users by `userId`:

```python
# UNSAFE — illustrates two bug classes in the same snippet.
from lxml import etree

def get_user(xml_bytes: bytes, user_id: str):
    root = etree.fromstring(xml_bytes)
    query = "/directory/users/user[@id='" + user_id + "']"
    nodes = root.xpath(query)
    return etree.tostring(nodes[0]).decode("utf-8") if nodes else None
```

The HTTP request also carries a client-sent `tenantId`; the backend fails to check whether the principal has permissions for that tenant. Raw XML results are inserted into HTML responses on certain routes.

### 25.1. Analysis of Independent Flaws

1. **Unhardened XML parser:** uses default `etree.fromstring`, without proving DTDs/entities or external resources are forbidden per policy; never rely on library/version defaults.
2. **No byte or resource limits:** a huge or malformed XML can exhaust RAM/CPU.
3. **XPath injection:** `user_id` is concatenated into predicate source; input can alter expression logic.
4. **No cardinality check:** `nodes[0]` can select the wrong user if multiple nodes match.
5. **Missing authorization:** self-declared `tenantId` and `userId` do not prove permission; another tenant's user can be selected.
6. **Over-exposure of data:** `etree.tostring(nodes[0])` returns the entire XML node, potentially containing non-public attributes/fields.
7. **XSS/HTML context:** serialized XML fragments must never be concatenated raw into HTML responses; select permitted fields and apply sink-specific output encoding.
8. **Untrusted data provenance:** partner XML still requires schema validation, ID/tenant policy checks, and record verification.
9. **Missing observability and fallback policy:** parser/XPath errors could trigger "recovery" paths using less-restricted parsers or broader queries.

### 25.2. Remediation Design

Update the contract:

```json
{
  "userId": "u-101"
}
```

Recommended flow:

```text
HTTP / internal job
  -> authenticate principal
  -> authorize directory.users.read permission
  -> accept XML within byte cap from verified source
  -> parse XML with fail-closed DTD/XXE policy
  -> validate root namespace, schema, node counts, and types
  -> compile/select fixed XPath
  -> bind userId and scope from principal
  -> verify cardinality = 1
  -> verify node actually belongs to authorized tenant/owner
  -> select DTO containing permitted fields
  -> encode output per HTML/JSON sink
  -> audit event with scope and zero raw XML logging
```

If one document holds multiple tenants, bind the authenticated tenant in the fixed expression as well:

```xpath
/directory/users/user[@id=$target_id and @tenant=$authorized_tenant]
```

Both variables must have clear provenance:

- `target_id` comes from the request, checked for type and length.
- `authorized_tenant` comes from authentication/authorization context, **never** directly from `request["tenantId"]`.

A scoped predicate alone still requires object-level authorization and input checks; a `tenant` attribute inside XML must not be trusted blindly if the XML source can be spoofed.

### 25.3. Remediated Code Example at the Lookup Layer

```python
from lxml import etree

SCOPED_USER = etree.XPath(
    "/directory/users/user[@id=$target_id and @tenant=$authorized_tenant]",
    smart_strings=False,
)

def lookup_scoped_user(xml_bytes, user_id, authorized_tenant):
    # Caller must derive authorized_tenant from principal and document permissions.
    if not isinstance(user_id, str) or not (1 <= len(user_id) <= 64):
        raise ValueError("Invalid user_id")
    if not isinstance(authorized_tenant, str) or not authorized_tenant:
        raise ValueError("Missing tenant scope")

    root = parse_directory(xml_bytes)
    nodes = SCOPED_USER(
        root, target_id=user_id, authorized_tenant=authorized_tenant
    )
    if len(nodes) != 1:
        raise ValueError("No unique result within permitted scope")

    node = nodes[0]
    return {
        "id": node.get("id"),
        "name": node.findtext("name"),
    }
```

**Illustrative limitation:** This function does not contain authentication, authorization, or the storage registry. Never let clients invoke the helper with a self-chosen `authorized_tenant` and treat that as authorization. The proper pattern has the service extract trusted context, verify permissions, and only then invoke the helper.

### 25.4. Decisive Test Cases

- XML with DTD is rejected; zero external file/network access.
- Input containing predicate-like strings is compared strictly as a literal.
- Duplicate or missing IDs never return an arbitrary node.
- Tenant A cannot read tenant B's user even when knowing the ID.
- Unknown namespaces never cause fallback to wildcard queries.
- Output returns an allowlisted DTO, never serializing raw XML nodes.
- HTML-like name strings are encoded properly on display.
- Oversized XML or overly deep trees are bounded.
- Tests run on the exact deployed parser/XPath engine/version.
- Downstream XSLT, schema, XInclude, or PDF steps each enforce independent policies.

## 26. Key Takeaways

**"XPath after parsing" requires two mandatory, independent defensive layers:** first, **parse XML safely** so it cannot process DTDs/external entities or unintended resources; second, **evaluate XPath safely** using **fixed expressions and variable binding**, never concatenating input into paths/predicates/sources.

An XXE-safe parser does not cure XPath injection; XPath variable binding does not cure XXE. For **structural** XPath parts such as fields, axes, functions, or namespaces, use **allowlists/registries** rather than raw input. Enforce **data types, result uniqueness, document/node scope, tenant permissions, schemas, resource budgets, and output encoding** at every boundary. If the flow includes **XInclude, schemas, XSLT, XQuery, or PDF/HTML renderers**, harden each processor individually. The ultimate goal is keeping **XML bytes, XPath source, XPath values, and result access permissions** strictly in their proper roles, preventing untrusted data from turning into privileged syntax.
