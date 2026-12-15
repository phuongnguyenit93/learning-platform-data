# Namespace Handling in XPath and XQuery: Semantically Accurate XML Querying and Injection Prevention

## 1. Why do namespaces matter for injection prevention?

**Namespace handling** is the process of resolving XML element and attribute names based on their **namespace URI**, **local name**, and **prefix → namespace URI** mapping within the document or query language context. When using XPath/XQuery, mishandling namespaces can produce empty results, select the wrong object, bypass permission checks, or inadvertently broaden the queried dataset.

Namespaces **do not cause XPath/XQuery injection by themselves**. Injection occurs when untrusted data is concatenated into an **XPath/XQuery expression** and treated by the interpreter as executable syntax. However, namespaces are part of **query semantics**: if clients control prefix mappings, QNames, or path fragments, they can redirect the query toward different node types or resources than business logic intended—even while the expression remains syntactically valid.

This lesson belongs to the **XPath and XQuery** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module, which studies injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax. The module spans SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defense. Here, the focus is **namespace resolution, static context, query variables, structural allowlists, and XML authorization**.

### Learning objectives

After this lesson, you will be able to:

- Distinguish **XML prefix**, **namespace URI**, **local name**, **expanded name**, and **default namespace**.
- Explain why XPath 1.0 often fails to match XML elements in a default namespace when paths omit prefixes.
- Configure prefix mappings properly in XPath, even when the XML prefix and XPath prefix differ.
- Identify risks when clients choose prefixes, URIs, local names, QNames, or XPath/XQuery expressions.
- Keep search values in **variable bindings**, while node/namespace names and query shapes stay server-controlled.
- Design tests featuring **namespace collisions**, prefix rebinding, attributes, and untrusted XML documents.
- Distinguish namespace errors, XPath/XQuery injection, XXE, and authorization flaws.

## 2. XML namespaces: prefixes are aliases, URIs define names

Consider an XML document:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<dir:directory xmlns:dir="urn:example:directory:v1"
               xmlns:hr="urn:example:hr:v1">
  <dir:user id="u-100">
    <dir:login>alice</dir:login>
    <dir:email>alice@example.test</dir:email>
    <hr:role>employee</hr:role>
  </dir:user>
</dir:directory>
~~~

The `dir:user` element is identified by its **expanded name**:

~~~text
namespace URI = urn:example:directory:v1
local name    = user
expanded name = {urn:example:directory:v1}user
~~~

The prefix `dir` is a **syntactic alias** inside the document. If another document uses prefix `p` mapped to the same URI, `p:user` and `dir:user` share the **same expanded name**.

~~~xml
<p:user xmlns:p="urn:example:directory:v1" id="u-100">
  <p:login>alice</p:login>
</p:user>
~~~

Conversely, two elements with the same local name `user` in **different namespace URIs** are distinct names:

~~~xml
<record xmlns:a="urn:example:directory:v1"
        xmlns:b="urn:example:admin:v1">
  <a:user id="public-user"/>
  <b:user id="admin-user"/>
</record>
~~~

An application checking only `local-name() = 'user'` might pick `b:user` by mistake, even though business logic permits only elements in `urn:example:directory:v1`.

| Concept | Example | Security Significance |
| --- | --- | --- |
| **Prefix** | `dir`, `p` | Local alias; not a trustworthy identifier of element type. |
| **Namespace URI** | `urn:example:directory:v1` | Distinguishes namespaces; typically used by applications as an identifier, not necessarily a URL to fetch. |
| **Local name** | `user` | Local identifier only; can collide across multiple namespaces. |
| **Expanded name** | `{urn:example:directory:v1}user` | Combines namespace URI and local name to uniquely identify a node name. |
| **Namespace declaration** | `xmlns:dir="..."` | Establishes in-scope mapping in XML; can be overridden on child elements. |
| **Query namespace mapping** | `{"p": "urn:example:directory:v1"}` | XPath/XQuery static context; must be controlled per contract. |

**A namespace URI is an identifier**, not an instruction to fetch a network address. Whether a parser fetches DTDs, XSDs, or external resources depends on separate configuration—an independent trust boundary.

## 3. Default namespaces: a common cause of selecting the wrong nodes

XML can use a **default namespace** without attaching prefixes to every element:

~~~xml
<directory xmlns="urn:example:directory:v1">
  <user id="u-100">
    <login>alice</login>
  </user>
</directory>
~~~

Although written `<user>`, its **expanded name** is:

~~~text
{urn:example:directory:v1}user
~~~

In **XPath 1.0**, the expression:

~~~xpath
/directory/user
~~~

usually **matches nothing** on the document above, because unprefixed element name tests in XPath 1.0 select elements **with no namespace**.

Write the expression using a prefix defined by the **XPath evaluator context**—it does not need to match the document's prefix:

~~~xpath
/d:directory/d:user
~~~

with the mapping:

~~~text
d -> urn:example:directory:v1
~~~

**Key point:** An XML document using a default namespace **does not automatically** cause XPath 1.0 to apply that default namespace to unprefixed names. You must configure a namespace context when writing expressions.

### 3.1. Do not apply XPath 1.0 rules blindly to every XPath/XQuery version

In **XPath 2.0 and later**, the static context includes a **default element/type namespace**, and XQuery provides an explicit declaration for it. When a default element/type namespace is configured, unprefixed element names in certain expressions resolve to that namespace. This is an **important difference from XPath 1.0**.

XQuery example:

~~~xquery
declare default element namespace "urn:example:directory:v1";

for $u in /directory/user
return $u/login
~~~

Here, the default element namespace declaration resolves `directory`, `user`, and `login` into the specified namespace URI per XQuery static context rules.

**Do not assume** any engine automatically inherits the XML document's default namespace into queries. Verify the exact XPath/XQuery version, library, and static-context configuration.

### 3.2. Default namespaces do not apply to unprefixed XML attributes

Consider:

~~~xml
<user xmlns="urn:example:directory:v1"
      id="u-100"
      xml:lang="vi"
      xmlns:sec="urn:example:security:v1"
      sec:level="normal"/>
~~~

- Element `user` belongs to `urn:example:directory:v1`.
- Unprefixed attribute `id` **has no namespace**.
- Attribute `xml:lang` belongs to the standard XML namespace `http://www.w3.org/XML/1998/namespace`.
- Attribute `sec:level` belongs to `urn:example:security:v1`.

Appropriate XPath 1.0 expressions:

~~~xpath
/d:user/@id
/d:user/@xml:lang
/d:user/@sec:level
~~~

Here `d` and `sec` map to their respective URIs, while `xml` is reserved by the XML specification. Never remap `xml` to another URI.

## 4. Why is namespace handling a security issue?

Three risk groups should be kept distinct:

1. **XPath/XQuery injection:** user input becomes XPath/XQuery syntax via string concatenation.
2. **Namespace confusion:** the application resolves prefixes or namespace URIs improperly, matching the wrong node type, missing elements, or selecting unintended data.
3. **Authorization failure:** a syntactically and namespace-correct query still returns entries or fields outside the caller's permissions.

Suppose an application needs to read usernames from `urn:example:directory:v1`. An external XML payload deliberately includes two nodes with the same local name:

~~~xml
<root xmlns:d="urn:example:directory:v1"
      xmlns:a="urn:example:admin:v1">
  <d:user><d:login>alice</d:login></d:user>
  <a:user><a:login>root</a:login></a:user>
</root>
~~~

If code executes:

~~~xpath
//*[local-name() = 'user']
~~~

it can select **both**. That is an overly broad local-name selection bug—not necessarily XPath injection, since the expression itself can be static. **When authorization depends on node type or document source, this can break access boundaries.**

A stricter query checks the URI too:

~~~xpath
//*[local-name() = 'user'
   and namespace-uri() = 'urn:example:directory:v1']
~~~

However, when the engine supports a namespace context, the **cleaner and clearer** approach is a prefix-configured QName:

~~~xpath
//d:user
~~~

with server-side mapping `d → urn:example:directory:v1`.

## 5. Injection mechanics when mixing values with XPath expressions

Suppose an API looks up users by login. If a developer concatenates `login` into the expression:

~~~python
# UNSAFE: login comes from an untrusted source.
query = (
    "/d:directory/d:user[d:login='"
    + login
    + "']"
)

matches = root.xpath(query, namespaces={
    "d": "urn:example:directory:v1"
})
~~~

`login` is not kept separate from XPath syntax. Quotes and expression characters sent by a client can alter the predicate or render the expression invalid.

**Fix:** use **variable binding** via an engine-supported API instead of manual string escaping.

~~~python
matches = root.xpath(
    "/d:directory/d:user[d:login = $wanted]",
    namespaces={"d": "urn:example:directory:v1"},
    wanted=login,
)
~~~

Here:

- The query shape is fixed and authored by the server.
- Prefix `d` maps to an application-mandated constant URI.
- `$wanted` is an XPath variable; `login` is passed strictly as a value.
- Even if `login` contains single quotes or XPath-like fragments, it remains a string value.

**Do not confuse these:** variable binding protects **values**, yet does not automatically allow variables to substitute **element names, attributes, axes, or operators**.

~~~mermaid
flowchart TD
    A["Input: login, field, namespace option"] --> B["Schema + authorization"]
    B --> C{"How is the expression built?"}
    C -->|"Concatenate raw login"| D["Input enters XPath text"]
    D --> E["XPath parser may treat it as expression"]
    C -->|"Bind variable $wanted"| F["Fixed XPath text"]
    F --> G["Only value passed separately"]
    B --> H{"Dynamic field/namespace?"}
    H -->|"Raw QName/URI"| I["Risk of wrong node or altered query"]
    H -->|"Allowlist mapping"| J["Server-controlled expanded name"]
    J --> F
~~~

## 6. Namespace mapping is query structure, not arbitrary data

In XPath 1.0, expressions contain prefixes like `d`, and the engine requires a namespace map. Configuration:

~~~python
NS = {"d": "urn:example:directory:v1"}
~~~

is not a "value variable" like `$wanted`. It **changes how the expression resolves**: `d:user` means something completely different if the URI in `NS` changes.

Anti-pattern example:

~~~python
# Query-scope RISK: client controls the URI.
ns_uri = request_body["namespace"]
results = root.xpath(
    "//d:user",
    namespaces={"d": ns_uri},
)
~~~

If a client changes `ns_uri` to another namespace containing `user` nodes, the results change **without concatenating a single character into the XPath string**.

That is not necessarily *XPath expression injection* in the sense of altering expression syntax, yet it is **query semantics/scope manipulation**. When namespace distinctions carry privilege boundaries, it becomes a serious security flaw.

### 6.1. Hardcode the namespace URI or map via allowlist

If business logic uses a single schema:

~~~python
DIRECTORY_NS = "urn:example:directory:v1"
NS = {"d": DIRECTORY_NS}

results = root.xpath(
    "//d:user[d:login = $wanted]",
    namespaces=NS,
    wanted=login,
)
~~~

When supporting multiple schema versions, never accept arbitrary raw URIs. Let clients choose a **business key**:

~~~python
ALLOWED_SCHEMAS = {
    "directory-v1": "urn:example:directory:v1",
    "directory-v2": "urn:example:directory:v2",
}

schema_key = request_body["schema"]
schema_uri = ALLOWED_SCHEMAS.get(schema_key)
if schema_uri is None:
    raise ValueError("Unsupported schema")

NS = {"d": schema_uri}
~~~

This is an allowlist *scoped to the feature*. If v2 holds more sensitive data or belongs to another tenant, you must still confirm **the caller is authorized to select that schema**. A URI present in a global allowlist is not automatically permitted on every endpoint.

### 6.2. Prefixes in expressions are arbitrary, URIs are not

In source XML, the prefix might be `a`:

~~~xml
<a:user xmlns:a="urn:example:directory:v1"/>
~~~

Yet XPath can write `d:user` so long as `d` binds to the same URI. There is no need to inspect the XML's prefix and copy it into the expression. Staying **independent of source document prefixes** keeps code resilient across equivalent XML serializations.

### 6.3. Prefix shadowing in XML

A prefix can be redeclared on child elements:

~~~xml
<root xmlns:p="urn:example:directory:v1">
  <p:user id="ordinary"/>
  <section xmlns:p="urn:example:admin:v1">
    <p:user id="admin"/>
  </section>
</root>
~~~

The two `p:user` elements look alike by prefix **yet have different expanded names**. XPath configured with `{"d":"urn:example:directory:v1"}` and `//d:user` targets only the intended namespace regardless of prefix reuse in the XML.

**Never compare node names via `element.prefix` or the string `"p:user"` to infer permissions.** Rely on the namespace URI + local name pair.

## 7. Python lxml: proper parsing and XPath variables

`lxml` uses `libxml2`'s XPath 1.0 engine for its `xpath` API. Accordingly, querying elements in a default namespace or prefixed namespace requires an explicit mapping.

### 7.1. Safe, self-contained example

~~~python
from lxml import etree

DIRECTORY_URI = "urn:example:directory:v1"
NS = {"d": DIRECTORY_URI}

xml_bytes = b"""\
<directory xmlns="urn:example:directory:v1">
  <user id="u-100"><login>alice</login></user>
  <user id="u-101"><login>bob</login></user>
</directory>
"""

# Parser restricts network/DTD/entity resolution; see parser hardening.
parser = etree.XMLParser(
    resolve_entities=False,
    no_network=True,
    load_dtd=False,
    huge_tree=False,
)
root = etree.fromstring(xml_bytes, parser=parser)

wanted_login = "alice"
users = root.xpath(
    "/d:directory/d:user[d:login = $wanted]",
    namespaces=NS,
    wanted=wanted_login,
)

assert len(users) == 1
assert users[0].get("id") == "u-100"
~~~

This protects **two things simultaneously**:

1. Node names `directory`, `user`, and `login` resolve against a fixed namespace URI.
2. `wanted_login` is bound via an XPath variable instead of concatenated into expression text.

`XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False)` signals intent to shrink the parser surface. However, comprehensive safety for untrusted XML also depends on the `libxml2`/`lxml` version, XInclude/XSLT usage, privileges, and other parser APIs. These options do not replace resource limits and document-source controls.

### 7.2. Precompile XPath for repeated evaluation

~~~python
query = etree.XPath(
    "/d:directory/d:user[d:login = $wanted]",
    namespaces={"d": DIRECTORY_URI},
)

alice = query(root, wanted="alice")
bob = query(root, wanted="bob")

assert alice[0].get("id") == "u-100"
assert bob[0].get("id") == "u-101"
~~~

`etree.XPath` reuses an expression with a **fixed namespace context** while passing distinct values per invocation. Only compile application-controlled expressions; compiling an untrusted XPath string does not make it safe.

### 7.3. Do not assign an empty prefix for default namespaces in lxml XPath 1.0

A common mistake is passing `{None: URI}` and writing `/directory/user` in `root.xpath`. In `lxml`'s XPath 1.0 API, **there is no default namespace for unprefixed element name tests via that mapping**; pick an explicit prefix such as `d` and write `/d:directory/d:user`.

This differs from some XML tree APIs like `ElementTree.findall`, where **Clark notation** represents expanded names.

## 8. Python ElementTree: Clark notation for fixed names

In Python's `xml.etree.ElementTree`, parsed element names can be queried as `{URI}localname`:

~~~python
import xml.etree.ElementTree as ET

xml = """\
<directory xmlns="urn:example:directory:v1">
  <user><login>alice</login></user>
</directory>
"""
root = ET.fromstring(xml)

uri = "urn:example:directory:v1"
users = root.findall(f"{{{uri}}}user")
login = users[0].findtext(f"{{{uri}}}login")

assert login == "alice"
~~~

This is the **ElementPath API**, supporting only an XPath subset rather than a full XPath/XQuery interpreter. The example uses a server-defined URI. Never build format strings with client-supplied `uri` or `localname` to pick sensitive nodes. To match user-supplied values, locate nodes via a **fixed** path and compare values in Python, or use an XPath API with variable binding.

### 8.1. When should Clark notation be used?

- You need to access nodes with **fixed expanded names** in a known XML layout.
- You are using tree-traversal APIs supporting `{uri}local` syntax.
- You want to stay independent of prefixes used in the source document.

Do not mistake Clark notation for a general XPath string escaper. It is a **notation for element names**, not a mechanism for binding values into arbitrary XPath expressions.

## 9. Java JAXP: NamespaceContext and XPathVariableResolver

In Java, `javax.xml.xpath.XPath` offers `setNamespaceContext` to map prefixes used in expressions. To keep input strictly as data, use `setXPathVariableResolver` with variables like `$wanted` in the expression.

### 9.1. Configuring a safe namespace context

~~~java
import java.util.Map;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;
import java.util.Iterator;
import java.util.Collections;

final Map<String, String> allowedNamespaces = Map.of(
    "d", "urn:example:directory:v1"
);

NamespaceContext ns = new NamespaceContext() {
    @Override
    public String getNamespaceURI(String prefix) {
        if (prefix == null) {
            throw new IllegalArgumentException("Null prefix");
        }
        if (XMLConstants.XML_NS_PREFIX.equals(prefix)) {
            return XMLConstants.XML_NS_URI;
        }
        if (XMLConstants.XMLNS_ATTRIBUTE.equals(prefix)) {
            return XMLConstants.XMLNS_ATTRIBUTE_NS_URI;
        }
        return allowedNamespaces.getOrDefault(
            prefix,
            XMLConstants.NULL_NS_URI
        );
    }

    @Override
    public String getPrefix(String namespaceURI) {
        return allowedNamespaces.entrySet().stream()
            .filter(e -> e.getValue().equals(namespaceURI))
            .map(Map.Entry::getKey)
            .findFirst()
            .orElse(null);
    }

    @Override
    public Iterator<String> getPrefixes(String namespaceURI) {
        String prefix = getPrefix(namespaceURI);
        return prefix == null
            ? Collections.emptyIterator()
            : Collections.singleton(prefix).iterator();
    }
};
~~~

`allowedNamespaces` is defined by the application, **never copied from requests**. Reserved prefixes like `xml` follow XML spec rules; clients must never redefine them.

**Note:** This illustrates a `NamespaceContext` implementation. Production apps can use tested framework utilities and handle standard namespaces, default namespaces, and multiple prefixes fully per contract.

### 9.2. Bind variables instead of concatenating XPath text

~~~java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

// doc is a safely parsed, namespace-aware Document.
final String wanted = requestedLogin;

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(ns);

xpath.setXPathVariableResolver(name -> {
    if (new QName("wanted").equals(name)) {
        return wanted;
    }
    throw new IllegalArgumentException("Unknown XPath variable");
});

String expression =
    "/d:directory/d:user[d:login = $wanted]";

NodeList result = (NodeList) xpath.evaluate(
    expression,
    doc,
    XPathConstants.NODESET
);
~~~

`NamespaceContext` resolves `d:user` and `d:login`; `XPathVariableResolver` supplies the **value** `$wanted`. Two APIs address two separate concerns. If running concurrent queries, never share a mutable `XPath` instance and changing resolver across requests unless implementation thread-safety is confirmed.

For the DOM document to carry accurate namespace metadata, the parser must be **namespace-aware**. External entity/DTD protections require separate security configuration, covered later.

### 9.3. Ensure the parser is namespace-aware

~~~java
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);

// In production, apply XXE protections matching your parser provider
// and version before parsing untrusted XML.
~~~

If the parser is not namespace-aware, lookups relying on `getNamespaceURI()`/expanded names can misbehave, breaking node checks. `setNamespaceAware(true)` only enables namespace processing; **it does not prevent XXE**.

## 10. XQuery: static namespace context and external variables

**XQuery** supports namespace declarations in its prolog. Those prefixes belong to the query's **static context** and resolve element or attribute names in paths.

Example:

~~~xquery
xquery version "3.1";

declare namespace d = "urn:example:directory:v1";
declare variable $wanted as xs:string external;

for $user in /d:directory/d:user
where string($user/d:login) = $wanted
return
  <result>
    <login>{string($user/d:login)}</login>
  </result>
~~~

The application passes `$wanted` via the active XQuery engine's **external-variable binding API**. Never take an external string and replace `$wanted` in the query source by concatenation.

In this example:

- Namespace `d` is declared in application-controlled query source.
- `/d:directory/d:user` selects elements in the exact namespace URI.
- `$wanted` is a **value variable**, not a re-parsed XQuery fragment.
- `<result>` and `<login>` are created in the **direct element constructor**'s default namespace in static context; do not confuse output namespaces with input namespaces.

**Version note:** Declaration syntax and host-code variable binding differ across Saxon, BaseX, eXist-db, and other XQuery engines. These declarations illustrate fixed queries and value binding. Check your actual engine's compiler/execution API rather than assuming one universal call works everywhere.

### 10.1. Default element namespace and default function namespace

XQuery can declare:

~~~xquery
declare default element namespace "urn:example:directory:v1";
~~~

With this declaration, unprefixed **element** names in paths resolve to that namespace per static-context rules. That **does not** put unprefixed attributes into the default namespace, nor does it place function names into that namespace.

XQuery also defines a **default function namespace**, separate from the element/type namespace. When calling application-defined functions, keep function prefixes/namespaces explicit to avoid confusion between standard and custom functions.

### 10.2. Never build namespace prologs from requests

Anti-pattern:

~~~text
Client sends:
  prefix = "d"
  namespaceUri = "urn:example:admin:v1"
  expression = "/d:directory/d:user"

Application constructs XQuery source via concatenation:
  declare namespace d = "<namespaceUri>";
  <expression>
~~~

Here both the URI and expression are client-modifiable; risks include **altering query structure, picking unauthorized namespaces, or invoking out-of-scope XQuery engine capabilities**.

Safer approach:

1. Pick a **fixed query template** for a server-approved use case.
2. Select schema namespaces from an **allowlist** when versioning is required.
3. Bind values into external variables.
4. Restrict available engine features, especially external-document functions/extensions.
5. Verify authorization for actor, document, node, and action before returning results.

### 10.3. When dynamic QNames are needed

Advanced XQuery/XPath includes `xs:QName` and QName-related functions. **A QName is a structured name**, not a guarantee that a client-chosen name is authorized.

Example configuration payload:

~~~json
{
  "schema": "directory-v1",
  "field": "email",
  "value": "alice@example.test"
}
~~~

The server can map:

~~~text
schema=directory-v1 -> namespace urn:example:directory:v1
field=email         -> local name email
field=login         -> local name login
~~~

Then construct XPath/XQuery using a **predefined branch** or the engine's structural API. When dynamic element naming is allowed, verify both **namespace URI and local name**, rather than merely checking valid QName syntax. Avoid formatting raw `prefix:local` strings from input into expressions.

## 11. Namespace URI and `local-name()`: why wildcard fallbacks go wrong

When an XPath misses due to a default namespace, a rushed workaround strips namespaces:

~~~xpath
//*[local-name() = 'user']
~~~

This matches every element with local name `user`, **regardless of namespace**. On single-namespace documents it appears to work, yet once elements with the same name appear in another namespace, the query picks unintended objects.

Example:

~~~xml
<root xmlns:directory="urn:example:directory:v1"
      xmlns:internal="urn:example:admin:v1">
  <directory:user>
    <directory:login>alice</directory:login>
  </directory:user>
  <internal:user>
    <internal:login>supervisor</internal:login>
  </internal:user>
</root>
~~~

**Wrong scope:**

~~~xpath
//*[local-name() = 'user']/*[local-name() = 'login']
~~~

**Constraining both local name and namespace:**

~~~xpath
//*[local-name() = 'user'
   and namespace-uri() = 'urn:example:directory:v1']
 /*[local-name() = 'login'
    and namespace-uri() = 'urn:example:directory:v1']
~~~

**Preferred when the engine supports prefix mapping:**

~~~xpath
//d:user/d:login
~~~

The namespace constraint is necessary yet **not sufficient** when multiple paths, tenants, or document types share a namespace. Select the proper document structure and verify permissions on the final nodes.

### 11.1. Wildcards in XPath are also structural choices

| Name Test | Meaning | Risk When Used Carelessly |
| --- | --- | --- |
| `d:user` | `user` element in namespace bound to `d` | Accurate only when `d` mapping is controlled. |
| `*:user` | `user` element across namespaces (in supporting XPath versions) | Can expand into unintended namespaces. |
| `d:*` | Any element in namespace `d` | Can return more fields than necessary. |
| `*` | Any element along the axis | Far too broad compared to an exact path. |
| `local-name() = 'user'` | Checks local name only | Fails to distinguish namespace URIs. |
| `namespace-uri() = 'urn:...'` | Checks URI | Should accompany local name and proper path. |

**Version note:** `*:user` is valid in XPath/XQuery versions supporting wildcard name tests of that form, not standard XPath 1.0. Never copy syntax across engines without checking version support.

### 11.2. Fail closed when the schema is unrecognized

If an incoming document does not use a supported namespace, never silently fall back from strict `//d:user` to `//*[local-name()='user']` just to return something. Instead:

- Identify supported root namespaces and schema versions.
- Reject documents with out-of-allowlist namespaces or route them explicitly to defined parsers.
- Log controlled error codes without dumping full XML containing PII/secrets.
- Ensure empty results are never misinterpreted as "authenticated/authorized."

## 12. Distinguishing XML namespaces from attribute names, IDs, and types

### 12.1. Unprefixed attributes still lack a namespace

In:

~~~xml
<d:user xmlns:d="urn:example:directory:v1"
        id="u-100"
        d:status="active"/>
~~~

XPath:

~~~xpath
//d:user/@id
//d:user/@d:status
~~~

`@id` and `@d:status` **do not share a namespace**. Querying `@d:id` for an unprefixed `id` attribute returns empty and can trigger wrong decisions.

### 12.2. Namespaces of `xsi:type` and `xml:lang`

Some XML documents use standard namespaced attributes:

~~~xml
<d:user xmlns:d="urn:example:directory:v1"
        xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:type="d:Employee"
        xml:lang="vi"/>
~~~

- `xsi:type` belongs to `http://www.w3.org/2001/XMLSchema-instance`.
- `xml:lang` belongs to the defined XML namespace.
- The value of `xsi:type` is a **lexical QName** whose resolution depends on the in-scope namespace context.

If the application uses XML type/role attributes for authorization, never trust self-asserted attributes from an untrusted source as authorization proof. **A valid namespaced attribute does not authenticate the data inside.** Schema validation and XML signature validation (if used) are separate mechanisms with their own constraints and design requirements.

### 12.3. Namespace declarations are not business attributes

`xmlns` and `xmlns:prefix` are namespace declarations; they play a structural role in the XML data model and must not be treated as arbitrary profile fields. Code inspecting attribute-like strings starting with `xmlns` for business decisions is likely confusing document syntax with data.

## 13. Namespace mapping, dynamic fields, and authorization

Sometimes an API supports searching by `login`, `email`, or `status` in XML. Never build expressions like:

~~~python
# UNSAFE: raw field goes straight into XPath text.
xpath_expr = "//d:user/d:" + request_body["field"]
~~~

Even with prefix `d` fixed, callers can inject syntax fragments or access out-of-contract fields.

### 13.1. Map business fields to fixed expressions

~~~python
FIELDS = {
    "login": "./d:login",
    "email": "./d:email",
    "status": "./d:status",
}

key = request_body["field"]
path = FIELDS.get(key)
if path is None:
    raise ValueError("Unsupported field")

# path is strictly an application-declared constant string.
nodes = user_element.xpath(
    path,
    namespaces={"d": "urn:example:directory:v1"},
)
~~~

This mapping should be **scoped by endpoint and role** rather than exposing a single global schema allowlist allowing every API to read every field.

### 13.2. Fixed query templates with multiple conditions

Example looking up a user by login and email:

~~~python
matched = root.xpath(
    (
        "/d:directory/d:user"
        "[d:login = $login and d:email = $email]"
    ),
    namespaces={"d": "urn:example:directory:v1"},
    login=requested_login,
    email=requested_email,
)
~~~

The `and` condition, node tests, and namespace URI are all server-controlled; only **values** are bound. For optional filters, select among constant expressions or use a structured query-building API. Never concatenate raw client predicates.

### 13.3. Do not confuse "right namespace" with "right permissions"

A query can be **free of XPath injection** and **exact in expanded names** while still returning another tenant's records. If a document holds multiple `d:user` entries, add a tenant constraint sourced from the authenticated context rather than self-declared input.

~~~python
matched = root.xpath(
    (
        "/d:directory/d:user"
        "[d:tenantId = $tenant and d:login = $login]"
    ),
    namespaces={"d": "urn:example:directory:v1"},
    tenant=authenticated_tenant_id,
    login=requested_login,
)
~~~

If tenant identity resides outside the XML or involves complex relationships, verify permissions in the service layer. **Variable binding does not grant data permissions**, just as accurate namespace resolution does not authenticate the data source.

## 14. XML parser hardening: namespace-awareness vs. XXE prevention

**Namespace handling** is configured on the parser or XPath engine. Yet XML parsers also handle **DOCTYPE, external entities, external DTDs, XInclude, schema resolution**, and resource limits. When ingesting untrusted XML, permissive expansion features create **XXE**, unauthorized resource reads, or resource exhaustion risks depending on the environment.

Keep these distinct:

| Issue | Root Cause | Primary Defense |
| --- | --- | --- |
| XPath/XQuery injection | Values become expression source | Variable binding, fixed queries. |
| Namespace confusion | Wrong prefix/URI/local-name resolution or overly broad query | Fixed namespace context, expanded-name checks, schema allowlists. |
| XXE / external resource access | Parser/engine allows uncontrolled external references or fetches | Disable/isolate external DTDs/entities, resolver policies, network/file blocks. |
| XML resource exhaustion | Oversized/deep inputs, entity expansion, costly queries | Size/depth/time limits, parser hardening, query limits. |
| Broken authorization | Valid query selects out-of-scope resources | Tenant/actor/target/action authorization. |

### 14.1. Java DOM parsers need both namespace-awareness and XML protections

The example below illustrates configuration when the application **does not need DTDs or external entities**:

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);

factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl",
    true
);
factory.setFeature(
    "http://xml.org/sax/features/external-general-entities",
    false
);
factory.setFeature(
    "http://xml.org/sax/features/external-parameter-entities",
    false
);
factory.setFeature(
    XMLConstants.FEATURE_SECURE_PROCESSING,
    true
);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

**Important:** Feature support varies across parser providers and JAXP versions. Never silently catch configuration exceptions and parse untrusted XML with defaults; **fail closed** or switch to a parser supporting the required policy. Audit the entire XML pipeline, including secondary parses, XSLT transforms, and schema validators.

### 14.2. XQuery and external-document access functions

An XQuery engine may expose `fn:doc()`, `fn:collection()`, `fn:unparsed-text()`, or implementation-specific extensions/modules. When clients can supply arbitrary XQuery source or resource URIs, the issue goes beyond single-value injection: the application is granting callers **query/resource-selection privileges**.

You must:

- Refuse raw client-supplied XQuery expressions outside tightly controlled administrative features.
- Configure resolvers, resource access, sandboxing, and filesystem/network permissions per engine.
- Assign a least-privilege database identity to collections/documents accessible to queries.
- Use approved query templates and external-variable binding for inputs.
- Enforce time, memory, document-size, and result-count caps.

Seeing a namespace URI shaped like `https://example.test/schema` **does not mean** XQuery will fetch that URL. External resource access occurs only when a parser, engine, or resolver explicitly supports and invokes resource retrieval.

## 15. Second-order injection via stored XML and intermediary services

Suppose a system receives partner XML, stores it in a database, and later runs a batch job looking up users by a field recorded in the entry's metadata. Data flows through:

~~~text
Partner XML / HTTP request
        |
        v
Parse XML -> store XML + metadata
        |
        v
Queue / database / cache
        |
        v
Batch job builds XPath/XQuery
        |
        v
XPath interpreter -> result or state change
~~~

A stored record does not automatically become trusted. Risks include:

- Lookup field names supplied by external records getting concatenated into XPath axes/paths.
- Namespace mappings read from external metadata pointing `d:user` at another namespace.
- Search values concatenated into predicates instead of bound.
- Jobs skipping tenant/permission checks because data came from an "internal workflow."
- Outputs rendered to HTML without output encoding, causing XSS in another interpreter.

Defense: store **business keys** such as `schema=directory-v1` and `field=login`, map them at evaluation time to **application-controlled** namespaces/paths, bind values into queries, and enforce permissions in the executing service.

## 16. Namespace collision and control-group testing

A solid test suite should include **two nodes with the same local name in different namespace URIs**. Testing only single-namespace XML lets `local-name()` bugs slip past undetected.

### 16.1. Test example with lxml

~~~python
from lxml import etree

DOCUMENT = b"""\
<root xmlns:pub="urn:example:directory:v1"
      xmlns:adm="urn:example:admin:v1">
  <pub:user id="public">
    <pub:login>alice</pub:login>
  </pub:user>
  <adm:user id="private">
    <adm:login>alice</adm:login>
  </adm:user>
</root>
"""

root = etree.fromstring(
    DOCUMENT,
    parser=etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        huge_tree=False,
    ),
)

selected = root.xpath(
    "//d:user[d:login = $wanted]",
    namespaces={"d": "urn:example:directory:v1"},
    wanted="alice",
)

assert [node.get("id") for node in selected] == ["public"]

# Counter-example: local-name() fails to distinguish namespaces.
too_broad = root.xpath("//*[local-name() = 'user']")
assert len(too_broad) == 2
~~~

This confirms that the XPath prefix `d` does not need to appear in the XML; it only needs to map to the same URI as `pub`.

### 16.2. Testing a value with XPath-like characters

~~~python
user_controlled_value = "x' or '1'='1"

selected = root.xpath(
    "//d:user[d:login = $wanted]",
    namespaces={"d": "urn:example:directory:v1"},
    wanted=user_controlled_value,
)

# Value differs from "alice", so neither node is selected.
assert selected == []
~~~

This uses an expression-like string **strictly to test the data/syntax boundary in an authorized environment**. Never pass such values as XPath source. The outcome confirms the variable is interpreted as a string literal, not an additional predicate.

### 16.3. Testing prefix shadowing

~~~python
SHADOWED = b"""\
<root xmlns:p="urn:example:directory:v1">
  <p:user id="public"/>
  <section xmlns:p="urn:example:admin:v1">
    <p:user id="private"/>
  </section>
</root>
"""

root2 = etree.fromstring(SHADOWED)
selected2 = root2.xpath(
    "//d:user",
    namespaces={"d": "urn:example:directory:v1"},
)
assert [node.get("id") for node in selected2] == ["public"]
~~~

Results must depend on **expanded names**, not on prefix strings used in the source document.

## 17. Testing matrix for namespace handling

| Test Case | Data / Condition | Expected Safe Outcome |
| --- | --- | --- |
| Default namespace | XML uses `xmlns="urn:example:directory:v1"` | XPath 1.0 uses prefix mapping and selects the right node. |
| Arbitrary prefix | XML uses `pub:`, query uses `d:` with same URI | Query still succeeds by expanded name. |
| Prefix rebinding | `p` points to another URI on child node | Nodes outside the allowed namespace are excluded. |
| Identical local names | `user` appears in directory and admin namespaces | Node sets from the two namespaces never mix. |
| Unknown namespace URI | Root or schema URI outside allowlist | Rejected or handled by defined branch without broad fallback. |
| Client alters namespace mapping | Client-declared URI | Raw URI rejected; schema key/role verified. |
| Client alters local name/path | Arbitrary `field`, `path`, or `axis` | Uses only server-defined mappings/query branches. |
| Quoted XPath value | Login string with `'`, `"`, operator chars | Predicate/query shape unchanged; uses variable binding. |
| Unprefixed attribute | `id="u-100"` on element in default namespace | `@id` matches; not confused with `@d:id`. |
| Prefixed attributes | `xml:lang`, `sec:level` | Resolves reserved and application URIs accurately. |
| XPath/XQuery version | XPath 1.0 vs. XQuery with default element namespace | Never relies on a shared default-namespace assumption. |
| Scope authorization | Document holds tenant A and B nodes | Never returns B when caller only has access to A. |
| XML parser XXE | Test XML with DOCTYPE/external entity | Blocked per parser policy; no external resource fetch. |
| Resource exhaustion | Oversized/deep XML or costly query | Bounded by limits and controlled error handling. |
| Stored XML/second-order | Prefix URI and field read from queue/database | Mappings and permissions re-checked before querying. |
| Multiple query engines | Pipeline uses both XPath and XQuery in stages | Static context/namespaces/variable bindings verified per engine. |

### 17.1. Check statement shape and side effects

Do not merely assert that an XPath returns an empty list. For security workflows, ask:

- Did the query **select the wrong namespace** and return empty, pushing code into a "no policy found ⇒ allow" branch?
- Does a rejected request trigger side effects before authorization finishes?
- Did the XML payload cause the parser to access unexpected files/network hosts?
- Did a query return **unauthorized nodes or attributes** even though the path was right?
- Do tests run on the **same interpreter and parser versions** as production?

When code uses XPath to look up policies or roles, enforce **fail closed** behavior if namespaces/schemas fail to resolve or permission metadata is missing.

## 18. Review process for XML/XPath/XQuery data flows

A practical audit flow:

1. **Data sources:** list XML/JSON/HTTP/DB/queue inputs that can affect queries or namespace mappings.
2. **Parser:** identify the parser, whether it is namespace-aware, whether it loads DTDs/entities/external URIs, and what resource limits apply.
3. **Static context:** list prefixes, namespace URIs, default element namespaces, and XPath/XQuery versions.
4. **Query shape:** locate string concatenation into expressions, dynamic paths, QNames, or XQuery prologs.
5. **Value binding:** verify user-supplied scalars travel via engine-supported variable APIs.
6. **Structural allowlists:** constrain schema versions, URIs, local names, attributes, axes, fields, and sort choices.
7. **Expanded-name checks:** check for prefix/local-name confusion and colliding local names across namespaces.
8. **Authorization:** verify actor, document, node, tenant, action, and output projection.
9. **External resource access:** check XQuery document functions, schema resolvers, XInclude/XSLT, and file/network privileges.
10. **Observability/tests:** test namespace collisions, prefix rebinding, quoted values, malformed XML, and side effects.

These checks apply equally to API-request queries and background workers processing stored XML.

## 19. Common misconceptions

**"An XML prefix identifies a node."** No. Prefixes can change or be redeclared; expanded names rest on namespace URIs and local names.

**"Since XML uses a default namespace, unprefixed XPath will automatically match it."** False for XPath 1.0 name tests; explicit prefix mapping is required. XPath 2+/XQuery support a default element/type namespace in static context, so distinguish versions carefully.

**"Just use `local-name()` to avoid namespace headaches."** That can select same-named nodes from different namespaces, breaking scope. Prefer explicit namespace URI constraints and exact paths.

**"Variable binding on `login` makes everything safe."** It isolates **values**, but client-controlled node names, namespace mappings, axes, or document URIs can still violate boundaries.

**"A valid QName is safe to select."** Syntactic QName validity does not mean the node/field belongs to the feature or is authorized; allowlists and authorization remain required.

**"The XPath prefix must match the XML prefix."** No. Different prefixes resolve to the same expanded name whenever bound to the same namespace URI.

**"A default namespace applies to unprefixed attributes too."** No. Unprefixed XML attributes do not inherit the element's default namespace.

**"A namespace URI is a URL, so the parser always fetches it."** No. A namespace URI is an identifier; external fetching is a separate parser/engine/resolver behavior.

**"Enabling namespace-awareness prevents XXE."** No. Namespace processing and external entity/DTD policy are independent settings.

**"Schema-valid XML implies access permission."** Schema validation enforces structural/type contracts; caller authorization is a distinct layer.

**"XML stored in the database is already trusted."** It may originate from clients or partners and be interpreted later at an XPath/XQuery sink; bind values and pick safe namespaces/paths on every evaluation.

**"Filtering single quotes eliminates XPath injection."** Character filtering breaks valid data and misses non-quote contexts. Use variable binding and avoid dynamic query source.

## 20. Implementation checklist

1. **Namespace identity:** Does code match by expanded name rather than raw prefixes?
2. **XPath version:** Are the XPath 1.0/2.0/3.x and XQuery versions known, along with how default element namespaces apply?
3. **Namespace mapping:** Are critical URIs/prefixes server-defined or allowlisted by schema/role?
4. **Default namespace:** Do XPath 1.0 queries use explicit prefixes for elements in a default namespace?
5. **Attributes:** Does code distinguish `@id` from namespaced attributes like `@d:id`?
6. **Binding:** Do all user-supplied scalars pass through XPath variable or XQuery external-variable APIs without concatenation?
7. **Dynamic structure:** Do element/attribute paths, axes, sort keys, and QNames use fixed mappings/branches?
8. **Wildcards:** Are `local-name()` and `*` avoided as lazy fallbacks bypassing namespaces or authorization?
9. **Schema versioning:** Are documents with out-of-allowlist namespaces rejected or routed explicitly?
10. **Parser:** Is namespace-awareness enabled where needed, and are DTDs/entities/network/resource resolvers locked down per policy?
11. **XQuery resources:** Are external-document functions and modules/extensions restricted by privilege?
12. **Authorization:** Are actor/tenant/document/node/field/action checks verified independently of XPath correctness?
13. **Second-order:** Are namespace metadata and fields loaded from DB/queues re-validated before reuse?
14. **Tests:** Do tests cover default namespaces, prefix aliases, prefix rebinding, URI collisions, attributes, and edge-case values?
15. **Monitoring:** Are parser/query failures and anomalous access logged without leaking XML containing secrets?

## 21. Self-assessment questions

**Question 1.** XML has `<directory xmlns="urn:example:directory:v1">`. Why does XPath 1.0 `/directory/user` fail to find `user` elements?

**Answer:** `user` belongs to the default namespace URI, whereas unprefixed name tests in XPath 1.0 match elements with no namespace. Bind a prefix such as `d` to the URI and use `/d:directory/d:user`.

**Question 2.** The XML uses prefix `pub`, while the XPath uses prefix `d`. Is that wrong?

**Answer:** No. Query and XML prefixes do not have to match; as long as both map to `urn:example:directory:v1`, expanded names resolve accurately.

**Question 3.** Two elements share the local name `user`—one in the directory namespace and one in the admin namespace. Can `//*[local-name()='user']` safely select public users?

**Answer:** No. That expression ignores namespaces and selects both. Use a QName with fixed prefix mapping, or check local name, namespace URI, and path scope together.

**Question 4.** `$login` is bound, yet the client can arbitrarily change the mapping `d → namespace URI`. Is it safe?

**Answer:** Not yet. Binding protects values, whereas namespace mappings dictate what `d:user` resolves to. Enforce a URI allowlist and schema/document authorization.

**Question 5.** An element in a default namespace has an unprefixed `id` attribute. Is XPath `@d:id` right?

**Answer:** No, if the attribute is truly unprefixed `id`. XML default namespaces apply to elements, not automatically to unprefixed attributes. Use `@id`.

**Question 6.** When a parser fails to match nodes, should code automatically fall back to `local-name()` to avoid errors?

**Answer:** Not by default. That can widen the query into sensitive namespaces. Verify the schema/namespace, fail closed on out-of-contract documents, and test colliding local names across namespaces.

**Question 7.** Are namespace-awareness and XXE prevention the same setting?

**Answer:** No. Namespace-awareness tells the parser to track namespace URIs and local names. XXE prevention governs `DOCTYPE`, entities, resolvers, and file/network access and must be configured separately.

## 22. Key takeaways

**Proper namespace handling resolves XML names by namespace URI and local name rather than surface prefixes.** In XPath 1.0, elements in a default namespace require explicit prefix mappings; later XPath/XQuery versions provide static-context default element/type namespaces whose exact engine semantics must be understood. Prefixes in XML and XPath can differ while referring to the exact same expanded name.

**Preventing XPath/XQuery injection requires holding two boundaries at once:** untrusted values must pass through **variable binding**, while **query shape, namespace mappings, QNames/fields, and queried resources** must be server-controlled or selected through an authorization-aware allowlist. Combine namespace-aware parsing, parser/XXE hardening, actor/tenant/node checks, resource caps, and namespace-collision tests to avoid both injection and misdirected data selection. This applies the module's core principle directly: **never let data from a lower trust boundary dictate an interpreter's syntax or privileges**.
