# Parameterized XPath: Passing Values via Variables Instead of Concatenating Query Syntax

> **Chapter:** XPath and XQuery  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Focus:** Write fixed XPath expressions and bind untrusted data to variables/parameters using the XPath engine's API; additionally protect the XML parser, access permissions, namespaces, and downstream data consumers.

## Learning objectives

After studying this lesson, you will be able to:

1. Describe how XPath injection occurs when **untrusted values are concatenated into XPath source**, and how it differs from XML External Entity (XXE).
2. Explain why **variable binding / parameterized XPath** preserves query structure, even when values contain quotes, operators, or brackets.
3. Write safe queries using **Python lxml with XPath variables** and **Java JAXP with `XPathVariableResolver`**.
4. Handle cases where the engine lacks variable support or requires dynamic element/attribute names, and distinguish **XPath 1.0** from **XPath 2.0/3.x and XQuery**.
5. Verify permissions, namespaces, data types, the XML parser, external resources, and node counts before using results.
6. Design tests for injection, mistyped inputs, tenant scope, Unicode inputs, and subsequent XML processing steps.

## 1. What is XPath and which values are typically dynamic?

**XPath (XML Path Language)** is a language for selecting nodes or evaluating expressions over an XML document. XPath is used with XML in DOM trees, configuration files, SOAP, XML databases, document processing, and many integration applications.

Example document:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<directory>
  <user uid="mai" tenant="t-a" active="true">
    <displayName>Mai</displayName>
  </user>
  <user uid="nam" tenant="t-b" active="true">
    <displayName>Nam</displayName>
  </user>
</directory>
```

To retrieve the user whose `uid` equals `mai`, an application might use an XPath expression:

```xpath
/directory/user[@uid='mai']
```

Its parts have distinct roles:

- `/directory/user` is the **path/structure** chosen by the application.
- `@uid` is a fixed attribute name.
- `=` and the brackets `[ ... ]` are XPath condition syntax.
- `'mai'` is a **literal value** inside the expression.

In a real application, users may supply a different `uid`. The legitimate requirement is **changing the comparison value**, not letting callers alter the path, predicate, or operators.

**Parameterized XPath** enforces that exact boundary: the expression contains an **XPath variable** whose value is supplied separately via an API, for example:

```xpath
/directory/user[@uid = $wantedUid]
```

`$wantedUid` is a **variable reference in the XPath language**, not a string manually substituted via concatenation. When the engine supports variable binding, the input is passed as a **typed value** to the compiled expression.

## 2. Where does XPath injection occur?

### 2.1. Dangerous string concatenation pattern

```python
# UNSAFE: raw_uid comes from a request or external source.
expression = "/directory/user[@uid='" + raw_uid + "']"
matches = root.xpath(expression)
```

If `raw_uid` contains characters meaningful to XPath, it can break out of the original string literal boundary.

A short example in an authorized test environment:

```text
raw_uid:           ' or '1'='1
Generated XPath:   /directory/user[@uid='' or '1'='1']
```

The new expression contains an OR condition that is always true in XPath 1.0, because comparing two identical string literals `'1'='1'` evaluates to true. Applied to the sample document, it can select multiple `user` nodes rather than one specific UID.

**Note:** Real-world exploitability also depends on the surrounding concatenation syntax, XPath engine, data, permissions, and how the application uses returned nodes. This example explains the root cause; it does not prove that a single payload works across all applications.

### 2.2. Why can the flaw be severe?

If XPath results are used to:

- Decide which user is logged in.
- Select an XML record representing an order, account, or document.
- Extract fields to write into another system.
- Evaluate an authorization check.
- Count nodes or compute values in a sensitive document.

...then a modified expression can lead to **reading the wrong node, bypassing intended conditions, exposing data, or mishandling permissions**.

An application is especially dangerous if it acts on: "If XPath finds at least one node, treat the sender as authenticated." Finding an XML entry is not equivalent to verifying the caller's identity, password, certificate, or token.

### 2.3. XPath injection differs from XXE

| Topic | Affected Point | Primary Defense |
|---|---|---|
| **XPath injection** | Query expression built from input | XPath variable binding, fixed expressions, structural allowlists. |
| **XXE / entity expansion** | XML parser reading a document and resolving DTDs/entities | Disable DTDs, external entities, external resource loading; enforce limits. |
| **XQuery injection** | XQuery source or dynamic XQuery expressions | Bind external variables; never concatenate XQuery source. |
| **XSLT injection / unsafe transform** | Stylesheet/source or extensions/external resources | Do not trust external stylesheets; restrict extensions and privileges. |
| **Authorization** | Deciding who may access or modify which node | Authenticate principal and enforce resource-level permissions. |

An XPath query with bound variables **does not make the parsed XML file safe**, and an XXE-hardened XML parser **does not make XPath string concatenation safe**. Both boundaries must be addressed.

## 3. Core principle of parameterized XPath

Compare the two flows:

```mermaid
flowchart TD
  U["uid from request"] --> V["Parse + validate against contract"]
  V --> Q{"How is XPath constructed?"}
  Q -->|Concatenate uid| T["uid becomes text inside XPath source"]
  T --> I["Risk of XPath injection"]
  Q -->|Bind variable| F["Application-defined XPath source"]
  V --> P["Typed bound value"]
  F --> E["XPath evaluator"]
  P --> E
  E --> R["Nodes/result from fixed expression"]
  R --> A["Check permissions and use safely"]
```

**Required invariant:** Changing `uid` from `mai` to `O'Neil`, `"team (blue)"`, or a string resembling XPath syntax **does not change the expression's parse tree**. Only the value compared by the expression changes.

Similar to prepared statements in SQL:

- The **syntax/path/predicate** is defined by the application.
- **External values** are bound via an API with a clear contract.
- Attribute names, namespaces, axes, function names, or entire expressions cannot be treated as scalar values and substituted via bind parameters.

Some engines provide direct variable-binding APIs, while others only support an XPath subset or an evaluate function accepting raw expressions. **Do not assume every library labeled XPath supports parameter binding.**

## 4. Python lxml: XPath variables in fixed expressions

The `lxml.etree` library supports compiled XPath expressions and passing variables as keyword arguments during evaluation.

Assume the XML document **has already been safely parsed** and the application needs to locate an entry whose UID matches the request value within the caller's authorized tenant.

```python
from lxml import etree

FIND_USER = etree.XPath(
    "/directory/user[@uid = $wanted_uid "
    "and @tenant = $tenant "
    "and @active = 'true']"
)

def select_user(root, raw_uid: object, verified_tenant: str):
    if not isinstance(raw_uid, str):
        raise ValueError("uid must be a string")
    if not 1 <= len(raw_uid) <= 64:
        raise ValueError("uid length is outside policy")

    if not verified_tenant:
        raise ValueError("missing verified tenant context")

    matches = FIND_USER(
        root,
        wanted_uid=raw_uid,
        tenant=verified_tenant,
    )

    # Do not arbitrarily pick the first node if the contract expects a unique UID.
    if len(matches) != 1:
        return None

    return matches[0]
```

### Why is this safer than concatenation?

1. `FIND_USER` is a **fixed expression** compiled by the application. Input never enters the expression source.
2. `wanted_uid=raw_uid` passes an XPath variable value; quotes or other characters in the UID cannot open or close expression literals.
3. `tenant` is also a variable, but its value must originate from a **verified context**, not blindly from the user's request body.
4. `@active = 'true'` is a server-chosen rule, not an arbitrary client option.
5. Zero or multiple matching nodes are handled explicitly; it never assumes "any match proves identity."

**Limitation:** A tenant check inside an XML document is only protective if the XML `tenant` attribute is trusted data in the system model. If a client can author the XML file itself and set `tenant="t-a"`, that XPath condition does not replace server-side authorization on real objects.

### 4.1. Testing with quoted data

```python
xml = b"""
<directory>
  <user uid="O'Neil" tenant="t-a" active="true"/>
  <user uid="mai" tenant="t-a" active="true"/>
</directory>
"""

# Local illustration; for untrusted XML use the hardened parser in Section 8.
root = etree.fromstring(xml)

assert len(FIND_USER(root, wanted_uid="O'Neil", tenant="t-a")) == 1
assert len(FIND_USER(root, wanted_uid="' or '1'='1", tenant="t-a")) == 0
```

The exact same XPath source is used for both values. The expression-like string in the second test is compared strictly as a **string**, without changing the comparison into an OR condition.

### 4.2. Using `root.xpath` with variables

```python
matches = root.xpath(
    "./user[@uid = $wanted_uid]",
    wanted_uid=raw_uid,
)
```

This is also valid variable usage in `lxml`. For repeatedly executed expressions, precompiled `etree.XPath` objects improve clarity and reduce the chance of different branches building query strings inconsistently.

**Do not carry these keyword arguments over verbatim to other libraries**: Python's standard `xml.etree.ElementTree` supports only an XPath subset and does not offer the same variable API as `lxml`. When choosing another engine, verify its variable-binding capabilities in its official documentation.

## 5. Java JAXP: `XPathVariableResolver`

In Java, the `javax.xml.xpath` API supports **`XPathVariableResolver`**. Rather than placing raw input into expression source, the application declares variables in the XPath expression and defines how to resolve them at evaluation time.

### 5.1. Complete Java illustrative code

```java
import java.util.Map;
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathExpressionException;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class SafeXPathSearch {
    private SafeXPathSearch() {}

    public static NodeList findUser(
        Document safelyParsedDocument,
        String uid,
        String verifiedTenant
    ) throws XPathExpressionException {
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }
        if (verifiedTenant == null || verifiedTenant.isBlank()) {
            throw new IllegalArgumentException("Unverified tenant");
        }

        Map<QName, Object> values = Map.of(
            new QName("wantedUid"), uid,
            new QName("tenant"), verifiedTenant
        );

        XPath xpath = XPathFactory.newInstance().newXPath();

        // Variables are fetched solely from the code-defined map.
        xpath.setXPathVariableResolver(name -> {
            Object value = values.get(name);
            if (value == null) {
                throw new IllegalArgumentException(
                    "Unexpected XPath variable: " + name
                );
            }
            return value;
        });

        XPathExpression expression = xpath.compile(
            "/directory/user[@uid = $wantedUid " +
            "and @tenant = $tenant " +
            "and @active = 'true']"
        );

        return (NodeList) expression.evaluate(
            safelyParsedDocument,
            XPathConstants.NODESET
        );
    }
}
```

Here, `new QName("wantedUid")` denotes an unnamespaced XPath variable name. For expressions using prefixed/namespaced variables, variable names and namespace resolvers must be configured accordingly. `uid` is returned as a Java `String` so the XPath engine treats it as a **string value**.

**Lifecycle note:** `XPath`, variable resolvers, compiled expressions, and DOM objects may hold state or have implementation-dependent thread-safety constraints. Do not share an instance with a mutable resolver across requests/threads without explicit thread-safety guarantees; the pattern above scopes them per invocation.

### 5.2. Why not manually replace `$wantedUid` in a string?

Common mistakes:

```java
// UNSAFE: manual text substitution, not binding.
String expression =
    "/directory/user[@uid='" + requestUid + "']";
```

Or:

```java
// Wrong approach: calling String.replace before compile.
String expression = TEMPLATE.replace(
    "$wantedUid", requestUid
);
```

In both cases, `requestUid` becomes **part of the XPath expression source** before the engine parses it. API parameterization requires the **variable reference to remain in the expression** while the resolver supplies its value during evaluation.

### 5.3. Multi-node results, data types, and permissions

JAXP `XPathConstants.NODESET` returns a set of nodes, whereas `XPathConstants.STRING`, `NUMBER`, and `BOOLEAN` produce other result types. Choose the appropriate return type instead of coercing arbitrarily to string.

If business logic expects exactly one user, check `NodeList.getLength() == 1`. Node selection in XPath only determines **which nodes match the expression**; it does not prove the caller is authorized to log in, read sensitive attributes, or update the corresponding entity.

## 6. XPath 1.0: variables are not just for strings

XPath 1.0 has four core data types: **node-set, boolean, number, and string**. When an engine supports variable binding, variable values are used according to the language's type conversion rules.

Example:

```xpath
/directory/user[@age >= $minimumAge]
```

`$minimumAge` must be validated as an appropriate number before binding. If the frontend sends `"18"` as a string while the backend expects a number, parse and convert explicitly at the boundary rather than assuming all engines perform identical implicit conversions.

Key points to watch:

- XPath 1.0 represents numbers as IEEE double-precision floats; large IDs or currency values can suffer precision loss if handled as floating-point numbers.
- Comparing a node-set with a scalar has different semantics from comparing two scalars; understand what the expression actually evaluates rather than relying on a few test outputs.
- The `=` operator in XPath 1.0 compares according to operand types; do not assume it performs case-insensitive string comparison.
- Limits on node count, depth, time, and readable data remain important even without injection.

### Fixed Boolean filter example

```xpath
count(/directory/user[@active = 'true' and @tenant = $tenant]) > 0
```

The application can bind `$tenant` as a string, yet a `true` result only indicates that a matching node exists **in that document**. It does not replace user authentication; if the XML is externally supplied, an adversary could craft data making the count positive.

## 7. Element names, attributes, and dynamic XPath structure

**Variable binding primarily protects value positions**; variables cannot automatically substitute node names, axes, predicates, or operators in XPath source.

Example of what not to do:

```python
# UNSAFE: client-controlled field/path becomes XPath syntax.
expression = "/directory/user[@" + requested_field + "=$value]"
matches = root.xpath(expression, value=raw_value)
```

Even though `raw_value` is bound, `requested_field` directly influences the XPath structure. Depending on the field name and concatenation context, this enables injection or at least unauthorized field querying.

### Solution: select among fixed expressions

```python
from lxml import etree

LOOKUP = {
    "uid": etree.XPath("/directory/user[@uid=$needle]"),
    "email": etree.XPath("/directory/user[@mail=$needle]"),
}

def search(root, raw_field: object, raw_value: object):
    if not isinstance(raw_field, str) or raw_field not in LOOKUP:
        raise ValueError("Unsupported lookup field")
    if not isinstance(raw_value, str) or len(raw_value) > 128:
        raise ValueError("Invalid lookup value")

    return LOOKUP[raw_field](root, needle=raw_value)
```

`raw_field` only selects a key from an allowlist. Both XPath expressions are predefined. This approach fits especially well when lookup types are few and the data structure is fixed.

Another option is traversing the XML/DOM via APIs or using a builder that constructs expressions from **validated structural nodes**, provided the builder handles names/namespaces and data safely in context. Never assemble complex expressions from arbitrary client fragments.

### 7.1. Watch out for namespaces

In XML, the namespace URI—not the prefix appearing in the document—identifies an element's namespace. Example:

```xml
<d:directory xmlns:d="urn:example:directory">
  <d:user uid="mai" tenant="t-a"/>
</d:directory>
```

Using `lxml` with an application-controlled namespace mapping:

```python
from lxml import etree

namespaces = {"d": "urn:example:directory"}
lookup = etree.XPath(
    "/d:directory/d:user[@uid=$wanted_uid]",
    namespaces=namespaces,
)

matches = lookup(root, wanted_uid="mai")
```

In this example, `uid` is an **unnamespaced attribute**. With an XML default namespace, the default namespace applies to **element names**, not automatically to unprefixed attributes. Verify the exact schema and namespace URIs of the document.

If a client can pick arbitrary prefixes or namespace URIs, or if code uses `local-name()` indiscriminately to bypass namespaces, the application may match unintended elements in multi-namespace documents. Namespace mappings in expressions must come from trusted code/schemas.

## 8. The XML parser must be safe before XPath evaluation

Parameterized XPath secures **the query expression**. If the XML document comes from an untrusted source, the parser itself is a separate boundary facing **XXE, DTD, entity expansion, XInclude, and DoS** risks.

### 8.1. Python lxml: restricting parser features

```python
from lxml import etree

MAX_XML_BYTES = 64 * 1024

def parse_untrusted_directory(raw_xml: bytes):
    if not isinstance(raw_xml, bytes):
        raise ValueError("XML must be bytes")
    if len(raw_xml) > MAX_XML_BYTES:
        raise ValueError("XML exceeds policy limit")

    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        huge_tree=False,
    )

    root = etree.fromstring(raw_xml, parser=parser)

    # Application policy: completely reject DOCTYPE.
    if root.getroottree().docinfo.doctype:
        raise ValueError("DOCTYPE is not allowed")

    return root
```

**Scope of protection to understand accurately:**

- `resolve_entities=False` prevents the parser from automatically substituting entity references with expanded content in dangerous ways.
- `load_dtd=False` avoids proactively loading DTDs; `no_network=True` restricts network access from the parser.
- **`no_network=True` alone does not block all local file access.** Settings must be combined and tested on the actual library version in use.
- `huge_tree=False` avoids relaxing built-in parser safety limits.
- The code above rejects `DOCTYPE` after parsing with a restricted parser; if policy requires rejecting DTDs prior to parsing across formats, use a verified library check or a parser/API that blocks DTDs at parse time.
- A byte limit before `fromstring` is meaningful only when the request layer also enforces limits **while reading**, rather than loading huge files into RAM first.

Parsed XML must still undergo structural, type, namespace, node-count/depth, and authorization validation before business use.

### 8.2. Java DOM: configure before XPath

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);

factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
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
    "http://apache.org/xml/features/nonvalidating/load-external-dtd",
    false
);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

// Create the builder and parse size-bounded input.
// Never ignore errors if a required security feature is unsupported.
```

This snippet illustrates `DocumentBuilderFactory` configuration; other providers might not support every feature URI. **Fail closed** if required protections cannot be enabled. Only then evaluate XPath with a variable resolver over the safely constructed DOM.

If the workflow also involves XSD, XSLT, or external resources, those components require their own access policies. Disabling XXE in one parser **does not automatically lock down** URI resolvers or document-opening functions in another engine.

## 9. XPath and XQuery: same variable principle, different languages

**XPath** selects nodes and evaluates expressions; **XQuery** is a richer XML query language supporting result constructors and `FLWOR` (`for`, `let`, `where`, `order by`, `return`). Many XQuery engines support binding **external variables**.

XQuery example:

```xquery
declare variable $wantedUid as xs:string external;
declare variable $tenant as xs:string external;

for $u in /directory/user
where $u/@uid = $wantedUid
  and $u/@tenant = $tenant
return $u
```

This XQuery source must be a **static, application-controlled structure**. The engine (e.g., an XQuery engine offering an external-variable binding API) receives `$wantedUid` and `$tenant` as bound values. Never construct XQuery source by inserting raw UIDs, raw tenants, or `where` fragments from a request.

### 9.1. Do not confuse external variables with external resources

Some XPath/XQuery engines provide functions like `doc()`, `collection()`, or extension functions; XSLT provides `document()` and include/import mechanisms. These features **can access external resources** depending on runtime/configuration.

Therefore:

- Control **URI resolvers**, allowed document sources, file/network privileges, and callable extensions.
- Never allow users to choose arbitrary paths/URIs simply because they are passed via **variables**. Variable binding prevents query injection, **not SSRF or local file reads** if a fixed XQuery intentionally calls `doc($userUri)`.
- Apply quotas, timeouts, traversal/depth bounds, and result limits.
- Enforce authorization on selected documents/collections rather than merely checking URI syntax.

**Key takeaway:** A value can be properly bound and still misused by the application in another dangerous operation. Injection prevention and resource/permission controls are complementary layers.

### 9.2. XPath 1.0 and XPath 2.0/3.1 are not identical

- XPath 1.0 has a simple type system; XPath 2.0/3.1 use a richer data model and type system.
- Support for external variables, functions, namespaces, and sequence comparisons varies by engine.
- JAXP `javax.xml.xpath` primarily models XPath 1.0. Do not take an XPath 3.x example and assume it runs unchanged on default JAXP.
- On newer XQuery/XPath engines, bind values with matching types (e.g., `xs:string`, `xs:integer`, date/time) instead of turning complex types into expression strings.
- Extension functions can sometimes execute code or read resources; enable only features with explicit business need and appropriate privileges.

## 10. What if the engine does not support variable binding?

**First choice:** Switch to an API or engine that supports variable binding, or traverse the DOM with structural APIs and compare values in the host programming language.

Python example without dynamic XPath:

```python
def find_uid_without_dynamic_xpath(root, wanted_uid: str):
    if not isinstance(wanted_uid, str):
        raise ValueError("uid must be string")

    return [
        node
        for node in root.findall("./user")
        if node.get("uid") == wanted_uid
    ]
```

`"./user"` is a fixed path. `wanted_uid` is compared purely as a string in Python. For large documents, use streaming/indexing or an appropriate query engine instead of loading and scanning everything unboundedly.

### 10.1. Why doesn't XPath have generic backslash escaping?

In XPath 1.0, string literals may be enclosed in **single quotes** or **double quotes**. The backslash is not a standard escape character as in JavaScript or many other programming languages.

If a value contains both `'` and `"`, you cannot protect it simply by prepending backslashes before quotes as a generic filter. XPath 1.0 can build an equivalent string literal via `concat()`, but that is a **fallback** when the engine lacks variable binding and XPath evaluation is unavoidable.

### 10.2. Safe literal builder for XPath 1.0 (fallback)

The following TypeScript snippet builds only **one string literal expression** from a validated value; it does not control any other part of the XPath query.

```ts
function xpathStringLiteral(value: string): string {
  if (typeof value !== "string") {
    throw new TypeError("Expected a string");
  }

  if (!value.includes("'")) {
    return "'" + value + "'";
  }

  if (!value.includes('"')) {
    return '"' + value + '"';
  }

  // With both quotes: split on apostrophe and rejoin
  // using double-quoted literals for the single quotes.
  return "concat('" + value.split("'").join("', \"'\", '") + "')";
}

const value = "O'Neil \"Team\"";
const literal = xpathStringLiteral(value);

const expression =
  "/directory/user[@uid = " + literal + "]";
```

**Important distinction:** This is **an XPath 1.0 literal builder for a narrow context**, not equivalent to preferred variable binding. The resulting `expression` is safe only if **every other part** of the XPath query is fixed server syntax; dynamic attribute names, paths, or operators remain dangerous.

Do not use this function for SQL, LDAP filters, XPath 2+ with differing rules, shells, HTML, or element names. Unusual Unicode, null bytes, large lengths, and mistyped inputs still require validation and testing against the actual engine.

### 10.3. Unit tests for the fallback function

```ts
import { strict as assert } from "node:assert";

assert.equal(xpathStringLiteral("mai"), "'mai'");
assert.equal(xpathStringLiteral("O'Neil"), '"O\'Neil"');
assert.equal(xpathStringLiteral('A"B'), "'A\"B'");
assert.equal(
  xpathStringLiteral('A\'B"C'),
  "concat('A', \"'\", 'B\"C')"
);
```

These tests verify string-level syntactic output. To confirm safety, execute the expressions with quoted inputs on a real XPath engine and verify the **selected nodes**, not merely the generated string.

## 11. Authorization: selecting an XPath node does not grant permission

Consider code with bound variables:

```xpath
/directory/user[@uid=$wantedUid]
```

If an application puts the entire company's directory into one XML document and lets any user search any UID, correct parameter binding **does not restrict who is allowed to view what**.

Permissions must be explicit:

- **Identity:** Who is sending the request? Are they genuinely authenticated?
- **Scope:** Which departments, tenants, profiles, or documents may they view?
- **Action:** Read-only, or also edit/delete/export?
- **Fields:** May they see personal email, role, phone number, or financial details?
- **Source trust:** Is the queried XML server-managed or client-supplied? If client-supplied, owner/tenant fields can be forged.

When filtering scope via XPath, tenant/owner inputs must come from a verified permission context. For sensitive authorization decisions, **filter against an authoritative permission source**, rather than treating a client-supplied XML node as proof.

Also avoid APIs taking `matches[0]` or `NodeList.item(0)` and treating it as "the current user" when multiple nodes match. Define the expected result cardinality and duplicate-identity behavior.

## 12. Previously stored data still needs binding when reused

An application might save filters as JSON in a database:

```json
{
  "name": "Lookup user ID",
  "field": "uid",
  "value": "O'Neil",
  "scope": "active"
}
```

If the backend later reads `savedSearch.value` and concatenates it into XPath, it is still **externally sourced data**. This is a **second-order XPath injection** scenario: the payload enters during an earlier session and becomes query syntax only when reused.

Do not store raw XPath or XQuery source from clients for arbitrary execution unless the product is explicitly designed as **a query workbench with dedicated authorization and sandboxing**. For business filtering features:

1. Store a **field enum**, **scalar value**, and permitted scope choice.
2. Re-validate the saved configuration at runtime against the current schema.
3. Verify ownership of the saved filter and **current** read permission on the target document.
4. Select a fixed XPath expression from an allowlist.
5. Bind values through the engine and cap returned node counts.

Data "already sitting in the database" does not turn into trusted instructions. The same principle applies to SQL, HQL, NoSQL, LDAP, and templates.

## 13. Common mistakes with Parameterized XPath

### 13.1. "We checked for quotes, so it's safe"

Blocking `'` and `"` breaks legitimate names like `O'Neil` and fails to prove that paths, operators, and other data types are controlled. Use binding instead of character blocklists.

### 13.2. "Using a safe XML parser prevents XPath injection"

Parser settings address XXE/DTDs. If the backend still concatenates input into an XPath expression, the query remains injectable.

### 13.3. "Having a `$` sign in the string means it's parameterized"

Writing `"$wantedUid"` in source and calling `replace` with input before evaluation is **text substitution**, not variable binding. You must use a variable resolver / external-variable API.

### 13.4. "Values are bound, so clients can pick the XPath path"

Node names, attributes, namespaces, axes, and predicates are **query structure**. Only choices in an allowlist or controlled DSL may determine them.

### 13.5. "Escape quotes with a backslash like in JavaScript"

XPath 1.0 does not use backslash escaping in string literals like JavaScript. If building a literal is unavoidable, use verified quoting/`concat()`; better yet, bind variables.

### 13.6. "Finding a node means authentication succeeded"

A node existing in XML does not prove the caller holds valid credentials or permissions. An independent authentication/authorization layer is required.

### 13.7. "Using `local-name()` lets us ignore namespaces"

Ignoring namespaces indiscriminately can match nodes belonging to an unintended URI. Namespaces must match the data contract.

### 13.8. "The engine will always preserve thread safety"

If an `XPathVariableResolver` reads request state inside a shared object, concurrent requests can interfere or leak context. Ensure resolver and `XPath` instance scopes match the implementation's concurrency guarantees.

### 13.9. "We used a variable for the URI, so SSRF is impossible"

If a **fixed** XQuery expression calls `doc($uri)`, a bound URI variable can still request external resources. Injection is prevented, but **URI access and network/file permissions** must still be enforced separately.

### 13.10. "XQuery, XSLT, and XPath share the same API"

Engines and versions differ in data types, extension functions, URI resolvers, and variable binding. Verify the exact API and test in the target deployment environment.

## 14. Parameterized XPath testing matrix

| Category | Test Data / Condition | Expectation |
|---|---|---|
| Normal value | `uid="mai"` | Selects the single authorized node. |
| Single quote | `uid="O'Neil"` | Remains a bound string, no syntax error. |
| Double quote | `uid='A"B'` | Does not alter expression. |
| Both quotes | String with both `'` and `"` | Value compared intact. |
| XPath-like string | `' or '1'='1` | Does not alter predicate structure, compared strictly as data. |
| Parens, slash, pipe | `(`, `)`, `/`, `|` | Do not become operators/axes. |
| Wildcard and special chars | `*`, `@`, `[`, `]` | Do not alter path/predicate when bound. |
| Vietnamese Unicode | `Đặng`, `Hòa` | Handled properly in UTF-8/Unicode per engine. |
| Empty/null/object | `""`, `null`, array/object | Validator applies explicit policy without erroneous type coercion. |
| Oversized UID | Exceeds threshold | Rejected before evaluation. |
| Multiple nodes with same UID | Document has duplicates | Does not arbitrarily pick the first node if uniqueness is required. |
| Different namespace | Different prefix with valid URI, or alien URI | Selects by defined URI, never mismatches namespace. |
| Dynamic field | Field/path outside allowlist | Rejected, never constructs arbitrary XPath. |
| Cross-tenant | UID exists in another tenant | Never returns data outside granted scope. |
| XML with DTD/XXE | DOCTYPE, external entity test | Parser rejects or blocks external resource access. |
| XQuery doc URI | URI outside allowed list | Engine/policy blocks unauthorized URL/file access. |
| Saved legacy search | Value containing XPath syntax | Re-validated, bound only into selected expression. |
| Large result | Document with many nodes, broad query | Depth, size, timeout, and result limits enforced. |
| Downstream output | Node text sent to HTML/SQL | Apply encoding/binding at the new sink. |

### What to observe in integration tests

1. Send requests through the **real HTTP parser**, checking post-parse types and duplicate keys.
2. Observe the XPath expression source: for the same use case, it **never contains raw client values** and varies only among allowlisted choices.
3. Inspect returned nodes and **data permissions**; an HTTP 200 or 400 alone does not prove absence of data leakage.
4. Confirm files/URLs **are not opened outside policy** during XML parsing and when evaluating XQuery/XSLT with external-resource functions.
5. In Java, test the actual deployed `XPathFactory` provider; in Python, test the specific `lxml/libxml2` version.
6. Monitor CPU/RAM/latency for large XMLs, broad XPaths, or expensive operations.
7. Never write sensitive XML, credentials, or full data nodes to production logs merely for debugging.

### Unit test proving binding semantics

```python
from lxml import etree

root = etree.XML(
    b'<directory>'
    b'<user uid="mai"/>'
    b'<user uid="O\'Neil"/>'
    b'</directory>'
)

query = etree.XPath("/directory/user[@uid=$uid]")

assert len(query(root, uid="mai")) == 1
assert len(query(root, uid="O'Neil")) == 1
assert len(query(root, uid="' or '1'='1")) == 0
```

Unit tests help confirm that data does not alter expression source. They **do not replace** testing of the parser, namespaces, permissions, performance, or other XPath code paths.

## 15. Hands-on exercise: looking up a user from XML

An application receives a UID via an API and searches an XML document for the account:

```xml
<directory>
  <user uid="mai" tenant="a" status="active"/>
  <user uid="nam" tenant="b" status="active"/>
</directory>
```

Current code:

```python
uid = request.json["uid"]
tenant = request.json["tenant"]

expression = (
    "/directory/user[@uid='" + uid +
    "' and @tenant='" + tenant +
    "' and @status='active']"
)

matches = xml_root.xpath(expression)
if matches:
    return {"user": matches[0].get("uid")}
```

**Questions:**

1. Which two fields are untrusted values concatenated into XPath?
2. How can variables be used to keep the expression fixed?
3. Why might binding `tenant` from the body **still be insufficient** for authorization?
4. If the XML file is also client-submitted, is the `tenant` attribute in the XML proof of permission?
5. If two nodes share the same UID, what is wrong with taking `matches[0]`?
6. If the XML contains a DOCTYPE/external entity, what protection layer is needed before evaluating XPath?
7. If the frontend allows selecting the `uid`/`email` field, how should that selection be designed?
8. If the user's name is rendered onto an HTML page, what XSS defense is still required?

**Solution hints:**

- Replace the query with `"/directory/user[@uid=$uid and @tenant=$tenant and @status='active']"`; bind UID and tenant through the XPath variables API.
- `tenant` must come from a session/token or backend-verified decision; self-declared client data does not grant authority.
- Externally sourced XML cannot self-certify owner/tenant; cross-check against an authoritative system.
- Require a unique match when business logic demands it; do not arbitrarily select the first node.
- Parse XML with DTDs/external entities disabled, enforce byte/node limits, and validate against a schema.
- Search fields must be enums mapped to fixed expressions; HTML output must be rendered as text or context-encoded.

## 16. Code review checklist

- [ ] Request, file, queue, service-response, or saved-search data is never concatenated into XPath/XQuery source.
- [ ] On supporting XPath engines, genuine **variable binding / parameterization** is used (e.g., lxml keyword variables, Java `XPathVariableResolver`).
- [ ] All expressions, functions, axes, node names, attributes, and operators are server-selected or routed through an allowlist/bounded DSL.
- [ ] Namespace names and URI mappings match the schema; namespaces are not skipped for convenience.
- [ ] Values are validated for type, length, Unicode/format, and domain before binding.
- [ ] Quotes are not "backslash-escaped" using JavaScript syntax and assumed safe for XPath.
- [ ] When binding is unavailable, prefer DOM traversal with fixed APIs; use a verified XPath literal builder only in narrow scopes.
- [ ] Values are never substituted into expression source via `replace` after defining a variable reference.
- [ ] XML parsers are configured against DTD/XXE/entity expansion; inputs are bounded by resource limits and schemas.
- [ ] XQuery/XSLT extension functions, `doc()`, `collection()`, URI resolvers, and file/network access are independently controlled.
- [ ] Session/tenant/user identity and object permissions are verified independently; XPath does not replace authorization.
- [ ] When a single node is expected, result count is checked and duplicates are handled explicitly.
- [ ] Mutable variable resolvers are not improperly shared across requests/threads.
- [ ] Saved filters are re-validated and supply values only, never controlling arbitrary XPath source.
- [ ] Tests cover quotes, XPath-like payloads, namespaces, invalid types, large XML, XXE, cross-tenant access, and external URI sources.
- [ ] Results passed to SQL/NoSQL, LDAP, shell, templates, HTML, or AI still use defenses **tailored to each new sink**.

## Key takeaways

**Parameterized XPath separates the XPath expression's structure from untrusted values using variable binding.** Variables such as `$wantedUid` must be passed via the evaluator API, **never manually text-substituted** prior to compilation. For dynamic structural parts like fields, namespaces, operators, or paths, choose from an allowlist of application-defined expressions. Simultaneously, parse XML safely, lock down external resources as needed, verify tenant/owner/permissions, and test against the actual deployed engine. A properly bound value remains untrusted data at subsequent consumers: apply output encoding, parameterization, and access controls suited to each context.
