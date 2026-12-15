# XPath Predicate Injection: When Data Turns Into XML Query Conditions

## Learning objectives

After this lesson, learners will be able to:

1. Explain what an **XPath predicate** is, why square brackets `[...]` determine the selected node set, and where **XPath injection** arises.
2. Identify data flows from HTTP, mobile apps, files, databases, or integration outputs that get concatenated into XPath expressions instead of being handled as values.
3. Describe how input can alter comparison conditions, `and`/`or` combinations, node selection, and return semantics.
4. Write XPath with **variable binding** in Python `lxml` and Java JAXP, while recognizing the limits of XPath 1.0/2.0 and individual libraries.
5. Handle **dynamic paths and element names** using server-managed selection/allowlists rather than trying to substitute full syntax via value variables.
6. Combine XML parser controls (XXE), object-level authorization, result caps, logging, and regression testing when preventing injection.

## 1. XPath and predicates in an XML query

**XPath (XML Path Language)** selects nodes or evaluates expressions over an XML tree. An XPath expression may include paths, node-selection steps, *axes*, element names, attributes, functions, and **predicates**.

Example XML data from an internal account management system:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<directory>
  <account id="a-101">
    <username>alice</username>
    <tenant>tenant-a</tenant>
    <enabled>true</enabled>
    <role>reader</role>
  </account>
  <account id="b-202">
    <username>bob</username>
    <tenant>tenant-b</tenant>
    <enabled>true</enabled>
    <role>manager</role>
  </account>
  <account id="c-303">
    <username>charlie</username>
    <tenant>tenant-a</tenant>
    <enabled>false</enabled>
    <role>reader</role>
  </account>
</directory>
```

Example query:

```xpath
/directory/account[username='alice' and enabled='true']
```

The expression consists of:

| Component | Role |
| --- | --- |
| `/directory/account` | Path to the `account` elements |
| `[ ... ]` | **Predicate**: retains only nodes satisfying the condition |
| `username`, `enabled` | Element names and relative node location steps |
| `=` and `and` | Operators and condition control structure |
| `'alice'`, `'true'` | String literals in XPath syntax |

In XPath 1.0, predicates can be evaluated under XPath's type-conversion rules; numeric expressions also carry *positional* semantics, e.g., `account[1]` selects the first element in context. In this lesson, we focus on **logical expressions inside predicates**, especially when values inside the condition originate from users.

### Distinguishing XPath from XML

XML is **tree-structured data**, whereas XPath is a **query language** over that tree. Characters inside XML element content do not automatically become XPath. Risk arises when a program takes a string from an untrusted source and inserts it into the **text of an XPath expression** evaluated by the parser.

As with SQL injection, the core question is: **is the user's value treated strictly as data in a comparison, or is it allowed to inject condition and path syntax?**

## 2. How does XPath predicate injection occur?

Suppose an API looks up active accounts by username using string concatenation:

```python
# UNSAFE: input sits between quotes inside XPath text.
username = request_json["username"]
expression = (
    "/directory/account[username='" + username +
    "' and enabled='true']"
)
accounts = root.xpath(expression)
```

A normal request passes `alice`, producing the intended XPath:

```xpath
/directory/account[username='alice' and enabled='true']
```

However, if the input is:

```text
' or '1'='1
```

the constructed string becomes:

```xpath
/directory/account[username='' or '1'='1' and enabled='true']
```

In XPath, `'1'='1'` is a true comparison. Because `and` has higher precedence than `or`, the branch after `or` can make the predicate evaluate to true for multiple active accounts rather than only the requested username. On the sample XML, the query can select both `alice` and `bob` even though the sender entered no valid username.

This illustrates **altering the conditional structure of XPath**. The effect of a given input depends on the original XPath string, XPath version, data types, XML structure, and execution library; no single payload applies universally to every query.

**Important note:** A search returning extra nodes does not automatically mean logging in or bypassing a password. Actual impact depends on the application: a search page may leak data; an authorization flow checking `len(results)>0` may grant access wrongly; a login feature taking the first node as the principal may allow account takeover. Testing must verify **the resulting business behavior**, not just that the XPath changed.

## 3. Predicates are critical because they control the result set

XPath predicates can contain far more constructs than simple equality checks:

```xpath
/directory/account[username='alice']
/directory/account[@id='a-101']
/directory/account[enabled='true' and tenant='tenant-a']
/directory/account[1]
/directory/account[contains(username, 'ali')]
```

These examples show different capabilities:

- **Equality predicates**: matching username, ID, or tenant.
- **Boolean predicates**: combining conditions with `and`/`or`, applying `not(...)`.
- **Positional predicates**: selecting by index; `[1]` is not equivalent to an attribute with value 1.
- **Function predicates**: `contains`, `starts-with`, `string-length`, or other functions depending on the XPath version.
- **Path expressions**: querying parent/child relationships, attributes, `ancestor::`/`descendant::` axes, and the union operator `|` in XPath 1.0.

If a caller controls the predicate text, they can affect **the filter logic** rather than merely **a filter value**. An application must never allow clients to submit a complete XPath expression when the feature only needs to "look up an account by name."

```mermaid
flowchart TD
    A["Untrusted HTTP username"] --> B{"How is it placed into XPath?"}
    B --> C["Concatenated into expression text"]
    C --> D["Parser interprets input as syntax"]
    D --> E["Risk: predicate/path altered"]
    B --> F["Proper API variable binding"]
    F --> G["Fixed expression + independent value"]
    G --> H["Input participates only in data comparison"]
```

### Why character filtering is not a foundational solution

Some codebases try blocking `'`, `"`, `[`, `]`, `|`, `@`, or the word `or`. That approach easily misses alternate data representations, type conversions, XPath 1.0/2.0 syntax, and legitimate quoted strings such as `O'Brien`.

Format validation on usernames still has business value, but the fundamental injection-prevention rule is **never constructing an XPath program by inserting data into program text**.

## 4. Analyzing the XPath syntax / value boundary

An architecture should clearly separate two parts:

| Content Type | Example | How to Handle |
| --- | --- | --- |
| Expression template | `/directory/account[username=$name]` | Defined by trusted code |
| Element/attribute name | `account`, `username`, `@id` | Never bind as literals; select via allowlist |
| Operator/function | `=`, `and`, `contains` | Choose structure in code, never accept raw text |
| Username, ID, email | `alice`, `a-101` | **Variable binding** via the XPath engine's API |
| Authorized tenant | `tenant-a` | Derived from authorization or membership check before binding |
| XML file path | Configuration file path | Server-controlled resource, permission-checked |
| Node-set result | Matching accounts | Enforce result limits, permissions, and output DTOs |

XPath variables typically use `$name` notation. Distinguish:

```xpath
/directory/account[username=$name]
```

from:

```xpath
/directory/account[username='$name']
```

The second expression compares `username` against a **literal containing a dollar sign and the letters `name`**, not a variable reference. A program must use the **engine's real binding mechanism**, not a manual `replace("$name", input)`.

### Type conversion and boolean expressions

XPath 1.0 defines conversion rules among string, number, boolean, and node-set. For example, `boolean(node-set)` is true when the node-set is non-empty; comparing a node-set to a string follows specific rules. XPath 2.0/3.x introduce sequences, atomization, and *effective boolean value*, which differ from XPath 1.0.

Therefore, tests must confirm **expression outcomes on the actual engine in use**, never extrapolating mechanically from SQL or the host programming language. Especially avoid logic like "logging in whenever the XPath result is truthy" without independently verifying identity and permissions.

## 5. Python lxml: using XPath variables instead of concatenation

With `lxml.etree`, variables can be passed to an expression as keyword arguments to `.xpath()`:

```python
from lxml import etree

def find_account(root, username: str):
    if not isinstance(username, str) or not (1 <= len(username) <= 128):
        raise ValueError("invalid username")

    nodes = root.xpath(
        "/directory/account[username=$login and enabled='true']",
        login=username,
    )
    if len(nodes) != 1:
        # Fail closed when business logic requires a unique account.
        return None
    return nodes[0]
```

In the code above:

1. The XPath structure is declared **fixed** in source code.
2. `$login` represents a value passed separately by the engine via `login=username`.
3. The string `' or '1'='1` enters the variable **as a string value**, never closing quotes or appending an `or` branch.
4. `len(nodes) != 1` prevents accidentally picking the first node when multiple accounts match; uniqueness rules must align with real data.

The expression can also be compiled for reuse:

```python
from lxml import etree

FIND_ACCOUNT = etree.XPath(
    "/directory/account[username=$login and enabled='true']"
)

def lookup_account(root, username: str):
    matches = FIND_ACCOUNT(root, login=username)
    return matches[0] if len(matches) == 1 else None
```

Reject overly long or mistyped input before invoking XPath. Map retrieved nodes into business DTOs rather than returning raw XML subtrees to clients.

### Scoping within a tenant

Example adding a tenant constraint:

```python
FIND_SCOPED_ACCOUNT = etree.XPath(
    "/directory/account[username=$login and tenant=$tenant "
    "and enabled='true']"
)

def find_scoped_account(root, username, authorized_tenant):
    return FIND_SCOPED_ACCOUNT(
        root, login=username, tenant=authorized_tenant
    )
```

`authorized_tenant` **must never be taken straight from a self-declared header**. A user could submit another user's valid tenant ID; XPath variables keep the expression syntactically safe, yet do not prove the caller is allowed to view that tenant.

## 6. Java JAXP: XPathVariableResolver and XPathExpression

Java JAXP provides `javax.xml.xpath.XPath`, `XPathFactory`, and `XPathVariableResolver` for XPath 1.0. Example assuming `Document document` was created from safely parsed XML:

```java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import javax.xml.xpath.XPathVariableResolver;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class AccountLookup {
    public static NodeList findByUsername(Document document, String username)
            throws Exception {
        if (username == null || username.isBlank() || username.length() > 128) {
            throw new IllegalArgumentException("invalid username");
        }

        XPath xpath = XPathFactory.newInstance().newXPath();
        XPathVariableResolver resolver = name -> {
            if ("login".equals(name.getLocalPart())
                    && (name.getNamespaceURI() == null
                        || name.getNamespaceURI().isEmpty())) {
                return username;
            }
            throw new IllegalArgumentException("Unsupported XPath variable");
        };
        xpath.setXPathVariableResolver(resolver);

        XPathExpression expr = xpath.compile(
            "/directory/account[username=$login and enabled='true']"
        );
        return (NodeList) expr.evaluate(document, XPathConstants.NODESET);
    }
}
```

Each invocation creates an `XPath` instance with a resolver bound to the current request's value, avoiding sharing **mutable resolver/request state** across threads. If caching `XPathExpression`, check the thread-safety and resolver contract of your **specific XPath provider**; never assume all JAXP/XPath objects are thread-safe across concurrent requests.

Security does not come from calling `compile()` alone. Code like the following is still vulnerable:

```java
// UNSAFE: concatenating username into XPath before calling compile.
String expression = "/directory/account[username='" + username + "']";
XPathExpression compiled = xpath.compile(expression);
```

Compiling a **tainted query** does not fix the data flow. Keep the expression fixed and supply values through the resolver.

### Note on XPath versions

Standard JAXP `XPathFactory` commonly implements XPath 1.0; `lxml` relies on `libxml2`'s XPath 1.0 plus select extensions. XPath 2.0/3.x and XQuery offer richer variables, types, and functions, requiring an appropriate engine. The `XPathVariableResolver` and keyword-variable examples above are not universal APIs across all XQuery processors.

## 7. When an expression has dynamic structural parts

In some workflows, users can choose the search field: username, email, or ID. A developer might be tempted to write:

```python
# UNSAFE: field is a fragment of XPath syntax.
expr = "/directory/account[" + field + "=$value]"
result = root.xpath(expr, value=search_value)
```

Even though `search_value` is bound, `field` remains a **client-controlled element name / syntax fragment**.

A safer pattern maps the business choice to **fixed expressions**:

```python
from lxml import etree

SEARCH_EXPRESSIONS = {
    "username": etree.XPath("/directory/account[username=$value]"),
    "id": etree.XPath("/directory/account[@id=$value]"),
}

def search_accounts(root, field_key: str, value: str):
    query = SEARCH_EXPRESSIONS.get(field_key)
    if query is None:
        raise ValueError("Unsupported search field")
    return query(root, value=value)
```

In this example:

- `field_key` only **selects one of the code-defined compiled expressions**.
- `value` remains bound as data.
- Clients can never substitute element names, XPath axes, predicates, or tokens like `/`, `..`, `|`.
- If a search DSL is truly needed, define a restricted grammar, parse it into a controlled AST, and emit expressions only from permitted structures—never accept raw XPath.

### Predicates can encode legitimate business toggles

A status filter might require an optional condition:

```python
ACTIVE = etree.XPath(
    "/directory/account[tenant=$tenant and enabled='true']"
)
ALL_IN_TENANT = etree.XPath(
    "/directory/account[tenant=$tenant]"
)

def list_accounts(root, authorized_tenant, include_disabled: bool):
    query = ALL_IN_TENANT if include_disabled else ACTIVE
    return query(root, tenant=authorized_tenant)
```

`include_disabled` must be validated for **boolean type and permission to view disabled accounts**. Picking a fixed expression prevents injection yet still causes an authorization bug if any user can toggle a flag exposing restricted data.

## 8. Variables and string literals in XPath 1.0

Some legacy applications lack convenient variable-binding APIs and attempt to build XPath literals manually. That is a less preferred approach because quote handling in XPath differs from SQL and HTML.

XPath 1.0 allows string literals enclosed in single or double quotes:

```xpath
/directory/account[username='alice']
/directory/account[username="alice"]
```

If data contains both quote types, simply "switching single quotes to double quotes" fails. You may need to construct an expression with `concat(...)` or a verified string-literal builder for the **exact XPath version**.

Nevertheless, **variable binding** remains the preferred answer. Never write an `escapeXPath()` function and apply it indiscriminately: a value escaper does not make dynamic node names, operators, axes, paths, or free-form XPath expressions safe.

Likewise, never do:

```python
# NOT BINDING: manually replacing a variable with a request string.
expr = "/directory/account[username=$login]"
expr = expr.replace("$login", "'" + username + "'")
```

Here, data enters the expression source before the engine parses it. Manual string substitution offers none of the security properties of variable binding.

## 9. Namespaces, XPath versions, and semantic consistency

XML documents may use namespaces:

```xml
<d:directory xmlns:d="urn:example:directory">
  <d:account id="a-101">
    <d:username>alice</d:username>
  </d:account>
</d:directory>
```

The XPath `/directory/account` will **not** automatically match nodes in the `urn:example:directory` namespace. Register prefix/namespace mappings through the engine API, e.g., in `lxml`:

```python
ns = {"d": "urn:example:directory"}
result = root.xpath(
    "/d:directory/d:account[d:username=$login]",
    namespaces=ns,
    login=username,
)
```

**Namespace prefixes and URIs in expressions should be server-controlled**; never let clients supply parts of XPath paths or privileged namespace mappings unless explicitly required by the feature.

Also check:

- XPath 1.0 and XPath 2.0/3.x can differ in comparison rules, functions, sequences, and type-conversion errors.
- Unicode normalization and case-sensitivity rules in the application must match the XML data; do not assume `Alice` and `alice` match without an explicit policy.
- Input after URL decoding or JSON parsing remains untrusted; never validate one representation and evaluate another.
- XML attributes and element text may require different queries. Never let clients supply raw predicates merely for "search flexibility."
- If XML data can be edited after validation, account for versioning, caching, and source trust before relying on XML attributes for authorization.

## 10. XPath injection differs from XXE: protect both parser and query

When user-supplied XML is parsed before running XPath, another risk class is **XML External Entity (XXE)** and parser resource abuse. The two issues share an XML pipeline yet operate through distinct mechanisms:

| Risk | Source and Failure Point | Defense |
| --- | --- | --- |
| XPath predicate injection | Input concatenated into **XPath expression text** | Variable binding; fixed expression templates |
| XXE | XML parser processes untrusted external entities/DTDs | Disable external entities/DTDs per policy, network/file restrictions |
| XML resource exhaustion | Huge XML, deep recursion, or entity expansion | Size, depth, timeout, and parser settings |
| XQuery code injection | Input concatenated into **XQuery source** | External variables/binding, query limits, sandboxing if needed |
| Authorization bypass | Query selects nodes outside caller's permissions | Principal/tenant policy and object scoping |
| XSS when rendering results | XML text placed unsafely into HTML/DOM | Context-aware output encoding, DOM `textContent` |

Example of a tighter `lxml` parser configuration for untrusted XML:

```python
from lxml import etree

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False,
)

root = etree.fromstring(validated_xml_bytes, parser=parser)
```

This is a baseline defensive configuration, **not a complete solution for all dangerous XML**. Production applications need byte limits, depth/CPU/RAM limits, explicit rejection of DTDs when unneeded, avoidance of permissive custom resolvers, and verification on the deployed parser version. If the product does not need DTDs, actively reject documents containing `DOCTYPE` instead of relying solely on parser flags.

In Java JAXP, configure the parser to disallow `DOCTYPE` or external entities, restrict external DTDs/schemas, disable XInclude, and fail closed if the provider does not support required protections. **Never treat `XPathVariableResolver` as XXE protection**: XML data may already have been unsafely processed by the parser before XPath runs.

## 11. How does XQuery relate to predicate injection?

XPath is typically used to select and compare nodes. **XQuery** is a richer XML query and transformation language featuring `for`, `let`, `where`, and `return`, and can embed XPath expressions.

Example XQuery with a filter expression:

```xquery
for $a in /directory/account
where $a/enabled = "true"
return $a/username
```

If an application concatenates `username` into the `where` source, it similarly causes **query injection**. On XQuery engines supporting **external variables**, declare variables and bind values via the processor's API instead of concatenating strings:

```xquery
declare variable $requestedUser external;

for $a in /directory/account
where $a/username = $requestedUser
return $a
```

The XQuery above only illustrates **external-variable syntax**; how `requestedUser` is bound in Java/.NET/Python depends on the XQuery engine (e.g., Saxon, BaseX, or an XML database). Never assume default JAXP XPath 1.0 APIs can execute this XQuery snippet.

If XQuery can read files, access collections, invoke extensions, or update data, add **privilege and execution-environment restrictions**. Binding prevents values from altering syntax, but does not restrict privileged commands already permitted inside an XQuery template.

## 12. Authentication and authorization: a right predicate is not enough

A recurring security flaw is treating an XPath search hit as authentication:

```python
# WRONG for authentication if finding one node suffices to log in.
nodes = root.xpath(expression_built_from_username)
if nodes:
    session["user"] = nodes[0].get("id")
```

Even after fixing `expression_built_from_username` with variable binding, "finding an account" **does not verify a password, MFA, or valid login credential**. Authentication must be performed by a trusted credential-verification mechanism; XPath can only assist lookup.

Similarly, the query:

```xpath
/directory/account[@id=$accountId]
```

may be safe from injection yet still return another tenant's account if the caller knows `accountId` and the service omits permission checks.

The flow needs explicit steps:

1. Obtain the **principal** from a verified session or token; never trust client-asserted usernames, roles, or tenants.
2. Verify the caller is authorized to access the requested tenant and operation.
3. Bind both search values and the **authorization-approved** tenant into the expression.
4. Expose only attributes/XML subtrees the caller is permitted to view.
5. For state-changing actions, also check write permissions, current state, and concurrency; XPath lookup is not permission to modify.

Never treat a function name like `safeXPathQuery` or a request boolean `authorized=true` as proof of permission. Verify the actual origin and scope of every variable.

## 13. Second-order injection and adjacent XML sinks

In real applications, untrusted strings can be validly stored in XML or a database before later appearing in XPath:

```text
Step 1: HTTP receives savedFilterValue and stores it in the database via a safe API.
Step 2: Background job reads savedFilterValue.
Step 3: Job concatenates savedFilterValue into XPath predicate text and evaluates it.
=> XPath injection occurs on second use.
```

Thus, data originating from **databases, XML, logs, caches, or internal APIs** does not become trusted XPath syntax. Preserve the expression/variable boundary at **every consumption point**, not only at ingestion.

Distinguish other sinks as well:

- If XML values are inserted into **HTML** for display, protect with output encoding / DOM text APIs; XPath binding does not prevent XSS.
- If XPath selects a filename or URL to fetch, enforce resource permissions, path traversal defenses, and redirect/SSRF controls; never let XML dictate arbitrary privileged targets.
- If users can edit XML containing a `role` attribute, do not assume a syntactically safe XPath query makes the `role` data trustworthy.
- If an engine supports XPath extension functions or XQuery external modules, restrict privileged capabilities independently.

## 14. XPath predicate injection review checklist

| Audit Question | Evidence Required |
| --- | --- |
| Which inputs reach XPath? | Trace from HTTP, files, stored data, jobs, or integrations |
| Are expressions built with concatenation? | No input spliced into literals/predicates/paths |
| How does the engine support variable binding? | Correct `lxml`/JAXP/XQuery processor API used |
| Are placeholders manually replaced? | No `replace()`/format/f-string substituting for binding |
| Are node names, axes, operators, or functions dynamic? | Selected from allowlists / fixed expressions |
| Is tenant/owner filtering needed? | Scope comes from a trusted authorization context |
| Is `count>0` treated as login proof? | Real authentication, not mere lookup hits |
| Does code pick `results[0]`? | Handles duplicates, empty sets, and anomalies; never misassigns identity |
| Can clients supply the XML? | Parser blocks XXE; size/depth/resource controls enforced |
| Are namespaces and XPath version defined? | Tested on the right engine and namespace mappings |
| Is data displayed or used as file/URL? | Defends against XSS, traversal, SSRF at next sink |
| Do tests use multi-tenant, multi-node fixtures? | Asserts exact result sets and permissions, not just HTTP status |

Red flags in code review include `root.xpath(f"...{input}...")`, `xpath.compile("..." + value)`, `XPath.evaluate(dynamicExpression)`, `XPathFactory` alongside string concatenation, and XQuery engines executing dynamically built query text. Not every string concatenation is wrong, **but whenever the resulting string becomes XPath source**, verify the origin and placement of every piece of data.

## 15. Predicate safety and correctness test suite

Build test XML with at least two principals and two tenants, including disabled accounts. Test only against dummy data and authorized environments.

| Scenario | Input or Action | Expectation |
| --- | --- | --- |
| Normal username | `alice` | Selects only Alice's account |
| Valid single quote | `O'Brien` | No syntax error; compared as string |
| Double quote | `a"b` | Does not break expression structure |
| Fake OR predicate | `' or '1'='1` | Does not alter condition structure |
| XPath characters | `[`, `]`, `(`, `)`, `|` | Bound as data, or rejected per validation contract |
| Path characters | `../`, `@`, `//` | Does not traverse to other nodes |
| Username is an object | JSON object/array instead of string | Rejected at runtime validation |
| Empty/missing value | `""`, `null` | Contract-defined behavior; never selects all accounts |
| Duplicate username across nodes | Two entries with same username | Never grabs first node silently to assign identity |
| Disabled account | `charlie` in sample data | Excluded when endpoint restricts to active |
| Cross-tenant | Principal A queries account B | Never returns account B even with valid input type |
| Arbitrary search field | `field=role` when only username/id allowed | Rejected outside allowlist |
| Logical toggle filter | Unauthorized `includeDisabled` flag | Does not expose disabled accounts |
| Namespaces | XML with namespaces and different prefixes | Query uses proper mapping, no loose fallback |
| XML with DTD/entity | Test document containing DOCTYPE | Parser rejects or disables per policy |
| Massive XML | Document exceeding size/depth | Bounded by resource limits |
| Results sent to HTML | Username containing markup | Rendered with encoding / DOM text, no XSS |
| Stored filter data | Background job reads XPath-like string | Still uses variable binding, no second-order injection |

### Verifying expressions and bound values

Repository-level tests can verify:

```text
Fixed XPath expression:
  /directory/account[username=$login and tenant=$tenant]

Bound variables:
  login  = "' or '1'='1"
  tenant = "tenant-a" (authorization-verified)
```

Crucially, the first string never varies across requests; only the value of `login` changes. Then assert that **the returned node set** and attributes stay strictly within authorized bounds. Never check only HTTP `200` or `400`; a predicate bug can return extra nodes while still returning status `200`.

## 16. Scenario exercise: organizational user lookup

An API accepts `tenantId`, `username`, and `field` from a request and runs:

```python
# UNSAFE: XPath string influenced by the client.
tenant = request_json["tenantId"]
field = request_json["field"]
username = request_json["username"]

expr = (
    "/directory/account[tenant='" + tenant +
    "' and " + field + "='" + username + "']"
)
matches = root.xpath(expr)
return [serialize_account(x) for x in matches]
```

Suppose a user is logged into tenant A, yet can submit `tenantId=tenant-b`. The XML holds roles and sensitive user attributes.

**Task:** Identify the broken boundaries, rewrite the query safely, and propose at least five test cases.

**Solution hints:**

1. `tenantId` and `username` are concatenated into **XPath literals**: switch to **variable binding**.
2. `field` is concatenated into an **element name / XPath syntax**: a value variable cannot solve this; use an allowlist `username|id` selecting between two server-declared compiled expressions.
3. Never accept `tenantId` from the client as proof of permission. The server must verify the principal's membership/role for that tenant and derive `authorizedTenantId`.
4. Return an explicit DTO (e.g., ID and display name); never serialize entire nodes containing roles, secrets, or admin-only attributes.
5. Enforce max results, pagination, and active-account filtering per contract; avoid returning unbounded lists.
6. If the XML can be imported externally, the parser must prevent XXE and resource exhaustion before XPath runs.
7. Test inputs with quotes/`or`, out-of-allowlist fields, cross-tenant access, duplicate usernames, disabled accounts, namespaced/DTD XML, and HTML-rendered outputs.

Sketch of improved code using `lxml`:

```python
from lxml import etree

QUERIES = {
    "username": etree.XPath(
        "/directory/account[tenant=$tenant "
        "and username=$value and enabled='true']"
    ),
    "id": etree.XPath(
        "/directory/account[tenant=$tenant "
        "and @id=$value and enabled='true']"
    ),
}

def search_directory(root, principal, requested_tenant, field, value):
    # require_access() must check real membership and permissions.
    tenant = tenant_policy.require_access(
        principal, requested_tenant, "directory.read"
    )
    if not isinstance(value, str) or not (1 <= len(value) <= 128):
        raise ValueError("Invalid search value")
    query = QUERIES.get(field)
    if query is None:
        raise ValueError("Invalid search field")

    matches = query(root, tenant=tenant, value=value)
    return [to_allowed_dto(node) for node in matches[:50]]
```

This is **integration pseudocode**: `tenant_policy`, `to_allowed_dto`, and performance limits are not defined here. Slicing `matches[:50]` only caps **returned** nodes; it does not prevent the XPath engine from evaluating or materializing the full match set. For large XML datasets, design data partitioning, size bounds, and appropriate query strategies instead of treating list slicing as DoS protection.

## Key takeaways

**XPath predicate injection is the flaw of allowing data to alter the executed XPath condition or path.** Never build expressions by concatenating `username`, `tenant`, or other inputs between quotes; keep XPath templates fixed and bind values via the engine's API. Node names, operators, and query options must be constrained by allowlists rather than treated as string values. Simultaneously, syntactic XPath safety **does not replace** authentication, object/tenant authorization, XXE-hardened XML parsing, resource limits, and output encoding. Test both edge-case inputs and real runtime behavior to protect the entire chain from **XML → XPath predicate → results → business actions**.
