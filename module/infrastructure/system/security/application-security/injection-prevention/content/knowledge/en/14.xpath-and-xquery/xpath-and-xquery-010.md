# Testing XPath Payloads: Verifying Whether Untrusted Data Can Alter XPath/XQuery Expressions

An application storing accounts, configurations, documents, or partner records in XML often selects elements using **XPath**. When filters are built from user-supplied usernames, profile IDs, tenant IDs, or search fields, developers are often tempted to concatenate strings into XPath expressions. Doing so can turn ordinary data into **operators, conditions, or query paths**.

**Testing XPath payloads** is the practice of using controlled test strings to verify whether input acts strictly as a **data value** or is interpreted by the XPath/XQuery parser as **executable syntax**. The goal goes beyond spotting quote errors: a flawed query can return out-of-scope records, bypass permission constraints, trigger processing errors, or consume excessive resources.

This lesson belongs to the **XPath and XQuery** chapter of the injection prevention module. Illustrated scenarios run against **small XML fixtures in an authorized test environment**. Never use them to probe live data, extract secrets, or overload production systems. Core defenses are **XPath/XQuery variables properly bound via engine APIs**, **structural allowlists**, **permission checks**, **safe XML parsers**, and regression tests at execution sinks.

## 1. Learning objectives

After this lesson, you will be able to:

- Describe XPath injection and distinguish it from SQL injection, LDAP injection, XQuery injection, and XML External Entity (XXE).
- Identify sources, trust boundaries, and sinks when an application incorporates input into XPath/XQuery.
- Design a **test oracle**: which results are allowed, and which results indicate expression control.
- Build a non-destructive suite of test payloads covering quotes, logical operators, paths, special characters, data types, and nested structures.
- Use **XPath variables** with Python `lxml` or Java JAXP to prevent input from being re-parsed as an expression.
- Test tenant/owner boundaries, namespaces, data types, query errors, processing latency, and previously stored expressions.
- Establish a test matrix and remediation workflow suited for CI without depending on a fixed payload blocklist.

## 2. XPath, XQuery, and where data enters syntax

XPath is an expression language for selecting nodes or computing values over the XML data model. A simple expression:

~~~xpath
/directory/account[@name='alice']
~~~

instructs the system to select **account** elements under **directory** whose **name** attribute equals **alice**.

An expression with a tenant constraint:

~~~xpath
/directory/account[@tenant='t-A' and @name='alice']
~~~

selects accounts belonging to **t-A** named **alice**, given matching data.

Tokens in an XPath expression serve distinct functions:

| Component | Meaning in XPath | Risk If Taken from Input |
| --- | --- | --- |
| **/**, **//** | Traverse nodes along paths | Can select unintended regions of the XML |
| **[...]** | Predicate filtering nodes | Input can add or alter conditions |
| **@attribute** | Select an attribute | Can access fields outside feature scope |
| **'...'** or **"..."** | String literal | Quotes can terminate literals during concatenation |
| **and**, **or** | Logical operators | Can alter relationships between constraints |
| **=**, **!=**, **<**, **>** | Comparisons | Can change filter conditions |
| **position()**, **last()** | Operate on node positions | Can alter the returned result set |
| **count()**, **string()** | XPath functions | Can drive unintended queries |
| **$variable** | XPath variable value | Separates values from structure when bound properly |

**XQuery** expands querying and XML result construction with richer constructs such as FLWOR (`for`, `let`, `where`, `order by`, `return`). Allowing clients to author arbitrary XQuery fragments grants far broader syntactic control than a normal search value.

### 2.1. Distinct flaw classes

| Flaw | Where Data Is Interpreted as Syntax | Core Defense |
| --- | --- | --- |
| XPath injection | XPath predicate/path/function | Bind XPath variables, fixed structure |
| XQuery injection | XQuery text, FLWOR, dynamic expression | External variables, server-managed query templates |
| SQL injection | SQL text | Prepared statements, parameter binding |
| LDAP injection | LDAP filter or DN | Filter argument binding, context-safe DN/RDN APIs |
| XXE | XML parser reading DTD/external entities | Disable external entities, DTDs, or restrict resolvers |
| XSS | XML data rendered into HTML/script | Context-aware output encoding/sanitization |

Never use SQL or LDAP escaping functions for XPath. Never assume a safely configured XML parser automatically prevents XPath injection: **XML parsing** and **XPath expression evaluation** are two independent steps.

## 3. Trust boundaries in an XML search feature

~~~mermaid
flowchart TD
    A["HTTP JSON, form, webhook,<br/>saved filter, or queue"] --> B["Parse, validate schema<br/>type, length, enum, limits"]
    B --> C["Authentication and authorization<br/>tenant, owner, action"]
    C --> D["Select XPath template<br/>path/field from allowlist"]
    D --> E["Bind XPath variable<br/>keep input as value"]
    E --> F["XPath/XQuery engine<br/>privileges and limits"]
    F --> G["Read authorized results<br/>and output in context"]
    X["Risk: concatenating input<br/>into expression string"] -.-> F
~~~

Paths to inspect:

1. **Source:** request inputs, partner data, stored XML, or user-created configurations.
2. **Transform:** URL decoding, JSON parsing, Unicode normalization, type coercion, or string formatting.
3. **Sink:** **`XPath.evaluate()`**, **`lxml.etree.XPath()`**, **`Element.xpath()`**, XQuery engines, or dynamic evaluation APIs.
4. **Authorization:** tenant/owner constraints must reside in server-controlled structure and apply across the entire query.
5. **Output:** finding a match does not prove read permission or safe downstream rendering.

When a value containing quotes is placed into an XPath variable, it remains data. When concatenated into an expression between quotes, the XPath parser can treat it as syntax.

## 4. Example XML fixture for non-destructive testing

Use a small, completely synthetic data tree:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<directory>
  <account id="A1" tenant="t-A" name="alice" role="viewer"/>
  <account id="A2" tenant="t-A" name="bob" role="viewer"/>
  <account id="B1" tenant="t-B" name="carol" role="admin"/>
</directory>
~~~

Assume the API verifies the user belongs to tenant **t-A** and queries by the **name** attribute. With input:

~~~json
{"name": "alice"}
~~~

the permitted result is **A1**. With a nonexistent name, the permitted result is **empty**. Regardless of special inputs, the API **must never return B1**, because B1 belongs to a different tenant.

### 4.1. Error-prone XPath construction

~~~python
# Vulnerable example, strictly for learning on an isolated XML fixture.
def vulnerable_xpath(tenant: str, name: str) -> str:
    return (
        "/directory/account[@tenant='" + tenant +
        "' and @name='" + name + "']"
    )
~~~

When **name = alice**, the expression looks right. Yet the request value is concatenated straight into an XPath string literal. If **name** contains quotes and XPath syntax, the final expression string can take on a different meaning.

Illustrative test string:

~~~text
' or '1'='1
~~~

When concatenated into the expression above, the predicate becomes equivalent to:

~~~xpath
/directory/account[@tenant='t-A' and @name='' or '1'='1']
~~~

Under XPath operator precedence, **and** binds more tightly than **or**. Because **'1'='1'** evaluates to true, the entire predicate can match **A1, A2, and B1**, not just tenant `t-A`.

**This is a defect-identification illustration on test data**, not a payload to run against unauthorized systems. It demonstrates how even tenant checks can be neutralized when permission conditions are concatenated into a mutable expression string.

### 4.2. What is a test oracle?

A payload alone does not prove a vulnerability. You need an **oracle**—predefined criteria to evaluate outcomes:

| Test Input | Expected Result for Literal Lookup | Result Suggesting a Flaw |
| --- | --- | --- |
| **alice** | Returns A1 | Returns other unmatched records |
| **not-found** | Returns no records | Returns any account |
| **O'Reilly** | Finds matching literal name if present | XPath syntax error from concatenated quote |
| **' or '1'='1** | Searches exact literal string; empty on this fixture | Returns multiple records, especially B1 |
| **"]** or path characters | Searched as text or rejected by schema | Alters predicate or path |
| **Very long value** | Rejected per limits | Unbounded query execution or uncontrolled resource error |

**Important note:** An XPath syntax error can indicate unsafe string concatenation, **yet a parse error alone does not prove unauthorized data was read**. Combine it with fixture query behavior, output checks, and code inspection.

## 5. Designing a targeted test payload suite

There is no need to throw random strings blindly before understanding XPath structure. Group inputs into categories and state the hypothesis for each.

### 5.1. Group A: string literals and quotes

~~~text
alice
O'Reilly
He said "hello"
a'b"c
''
""
~~~

**Goal:** prove quote characters never terminate a code-constructed literal. In XPath 1.0, string literals are enclosed in matching single or double quotes; never assume **backslash** escapes quotes as in some other programming languages.

If an endpoint supports names containing both quote kinds, manually building a valid XPath 1.0 literal becomes complex and may require **concat()**. A cleaner approach is **binding an XPath variable through the library API**.

### 5.2. Group B: characters meaningful in paths and predicates

~~~text
/
 //
..
@
[
]
(
)
*
|
:
~~~

**Goal:** detect whether a field meant to be a literal name/keyword can turn into XML tree steps, union operators, attribute markers, or predicates.

Expected behavior depends on the contract: if personal names allow such characters, they must be handled strictly as data; if the field is a restricted technical ID pattern, schema validation may reject them. Either way, data **must never silently change XPath structure**.

### 5.3. Group C: boolean conditions on fixtures

~~~text
' or '1'='1
' and '1'='2
' or true() or 'x'='y
~~~

**Goal:** compare query results for test values carrying logical syntax against ordinary literal values. Use such strings strictly in authorized test environments with dummy XML.

An engine evaluating a bound XPath variable treats the entire string as **one string value**, never as **or**, **and**, or **`true()`**. Conversely, concatenating into an XPath expression can reshape the syntax tree or raise syntax errors.

### 5.4. Group D: formats and data types

~~~text
""
" "
"0"
"false"
"null"
Vietnamese accented Unicode strings
Emoji strings
Strings exceeding length thresholds
JSON object instead of string
JSON array instead of string
~~~

**Goal:** determine whether the application performs **type coercion** or transforms data before binding. For instance, if the schema expects a string yet receives a JSON object, never coerce the object into an XPath expression or an unpredictable framework string representation.

XPath 1.0 and XPath 2.0/3.x differ in typing, conversions, and comparisons. Tests must run on **the exact engine and version** deployed in production.

### 5.5. Group E: dynamic fields and operators

If an API accepts JSON:

~~~json
{
  "field": "name",
  "operator": "equals",
  "value": "alice"
}
~~~

verify that:

- **field** is restricted to an allowlist such as **name** or **department**;
- **operator** allows only choices valid for that field;
- **value** is type-bound;
- clients cannot submit an arbitrary XPath predicate;
- sensitive fields, such as **role** or **secretNote**, cannot be queried without permission.

Never test only payloads in **value** while overlooking client control over **field/path/operator**.

## 6. Testing example with Python lxml and XPath variables

The **lxml** library supports variables inside XPath expressions, separating search data from query syntax.

### 6.1. Building a fixture and safe query

~~~python
from lxml import etree

XML = b"""
<directory>
  <account id="A1" tenant="t-A" name="alice" role="viewer"/>
  <account id="A2" tenant="t-A" name="bob" role="viewer"/>
  <account id="B1" tenant="t-B" name="carol" role="admin"/>
</directory>
"""

# Parser configured not to load DTDs/entities from network or files.
parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True
)
document = etree.fromstring(XML, parser=parser)

# Expression is a constant owned by the application.
QUERY = etree.XPath(
    "/directory/account[@tenant=$tenant and @name=$name]"
)

def find_accounts(tenant: str, name: str) -> list[str]:
    if not isinstance(tenant, str) or not isinstance(name, str):
        raise TypeError("tenant and name must be strings")
    if len(name) > 80:
        raise ValueError("name too long")

    results = QUERY(document, tenant=tenant, name=name)
    return [entry.get("id") for entry in results]

assert find_accounts("t-A", "alice") == ["A1"]
assert find_accounts("t-A", "not-found") == []
assert find_accounts("t-A", "' or '1'='1") == []
assert find_accounts("t-A", "O'Reilly") == []
assert find_accounts("t-A", "carol") == []
~~~

**Why is this safer?**

- **QUERY** is a static expression, concatenating neither **tenant** nor **name**.
- **$tenant** and **$name** are XPath variables assigned via the library API during evaluation.
- Inputs with quotes or logical operators remain **string values**.
- The tenant constraint lives inside the fixed XPath.

**Example limitation:** In real applications, **tenant** must never come directly from a client-asserted request body. It must come from server-side identity and authorization decisions. The fixture merely illustrates binding and test oracles; real cross-tenant tests must simulate accurate authentication contexts.

### 6.2. Counter-example testing in an isolated environment

To confirm your test suite can catch defects, you can run **an intentionally flawed function against the fixture**, disconnected from real data:

~~~python
def vulnerable_find(tenant: str, name: str) -> list[str]:
    xpath = (
        "/directory/account[@tenant='" + tenant
        + "' and @name='" + name + "']"
    )
    result = document.xpath(xpath)
    return [entry.get("id") for entry in result]

assert vulnerable_find("t-A", "alice") == ["A1"]

# Test string used strictly against a test-controlled XML fixture.
test_value = "' or '1'='1"

# Observable flaw in the intentionally vulnerable function:
assert set(vulnerable_find("t-A", test_value)) == {"A1", "A2", "B1"}

# Same input acts strictly as literal data in the safe function:
assert find_accounts("t-A", test_value) == []
~~~

This paired test shows the oracle distinguishing **an exploitable syntax flaw in the fixture** from **safe variable-binding behavior**. In production CI, there is no need to retain intentionally vulnerable code; test the real application path and its security invariants.

### 6.3. Special characters do not mean blocking users

A name like **O'Reilly** can be completely valid. Never solve injection by banning quotes across all inputs. Define business semantics, bound length/type, and pass values as **XPath variables**.

Still, a properly bound value can make a query expensive if used inside a complex server-authored function. Binding stops syntax injection, **not performance issues**.

## 7. Java JAXP: using XPathVariableResolver

In Java, the **javax.xml.xpath** API provides **XPathVariableResolver** to supply values for XPath expression variables without concatenating input into XPath strings.

Assume the application already holds an **org.w3c.dom.Document** parsed by a safely configured XML parser, with the tenant derived from an authenticated context:

~~~java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathFactory;

import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class AccountSearch {

    public NodeList findByName(
        Document document,
        String authenticatedTenantId,
        String name
    ) throws Exception {

        if (name == null || name.length() > 80) {
            throw new IllegalArgumentException("Invalid name");
        }

        // Create a fresh XPath per call or isolate state appropriately.
        // Never share a mutable resolver.
        XPath xpath = XPathFactory.newInstance().newXPath();

        xpath.setXPathVariableResolver((QName variableName) -> {
            return switch (variableName.getLocalPart()) {
                case "tenant" -> authenticatedTenantId;
                case "name" -> name;
                default -> throw new IllegalArgumentException(
                    "Unknown XPath variable"
                );
            };
        });

        String expression =
            "/directory/account[@tenant=$tenant and @name=$name]";

        return (NodeList) xpath.evaluate(
            expression,
            document,
            XPathConstants.NODESET
        );
    }
}
~~~

**Key security property:** the expression is hardcoded in source; **name** and **authenticatedTenantId** flow through the resolver strictly as **values**.

Watch out for:

- **XPathVariableResolver** can supply multiple types; specify types and conversion rules matching your XPath engine.
- **XPath** and resolvers may hold state; never share mutable resolvers across requests or tenants unless thread safety is explicitly guaranteed by the API.
- Do not register **XPathFunctionResolver** or dangerous extension functions unless required; extensions can access external resources depending on the provider.
- Do not treat creating an `XPath` object as the sole defense; the **expression** must still be server-owned.
- Standard Java XPath typically targets XPath 1.0; alternative providers or libraries may support newer XPath versions. Test against the exact provider/dialect.

### 7.1. Safe XML parsing is a separate problem

Before evaluating XPath, the application parses XML. When XML comes from an untrusted source, configure the parser to block external DTDs/entities and network fetches unless explicitly needed.

Example Java DOM settings:

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();

factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl",
    true
);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature(
    "http://xml.org/sax/features/external-general-entities",
    false
);
factory.setFeature(
    "http://xml.org/sax/features/external-parameter-entities",
    false
);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);

factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

Feature/attribute support depends on the parser and runtime; if a required protection is unsupported, **never silently ignore it and parse anyway**. Choose a supporting parser and fail closed per policy.

**Distinction:** XXE is a risk of **XML parsing and external resource resolution**. XPath injection is a risk of **data becoming an expression**. Both can occur independently or in the same pipeline.

## 8. XPath 1.0 differs from XPath 2.0/3.x during testing

A test suite written with XPath 1.0 assumptions does not necessarily reflect how XPath 2.0, 3.0, or 3.1 evaluates values.

| Topic | Why Version/Engine-Specific Testing Matters |
| --- | --- |
| String literals | XPath 1.0 quoting rules differ from later versions |
| Data types | XPath 1.0 coerces among string/number/boolean/node-set |
| Sequences | XPath 2.0+ uses sequences and stricter typing |
| Namespaces | Prefixes and QNames must be bound properly via APIs |
| Function library | Built-in functions vary by version and provider |
| External variables | Binding APIs and variable typing differ |
| Extension functions | May expand access to data or external resources |
| Error behavior | Syntax/type errors can fire at compile vs. evaluation time |

Never use a simple regex blocklist (such as blocking **or** or **[**) to predict injection safety across engines. Verify the exact **grammar executed by the engine** and the data → expression boundary.

### 8.1. XPath 1.0 lacks JavaScript-style backslash string escaping

Suppose a developer searches for a string with a single quote using JavaScript habits:

~~~text
Value:
  O'Reilly

Intended:
  [@name='O\'Reilly']
~~~

In XPath 1.0, backslashes do not escape quotes inside string literals that way. The expression can fail to parse. When genuinely constructing an XPath 1.0 literal from a string containing both single and double quotes, **concat()** may be required—still a delicate serialization step.

**Prefer XPath variables**. If an engine lacks binding support, use a specialized literal builder verified for the exact XPath version; never substitute SQL, LDAP, HTML, or JSON escapers.

### 8.2. Namespaces and attribute paths

Suppose the XML uses a namespace:

~~~xml
<d:directory xmlns:d="urn:example:directory">
  <d:account name="alice"/>
</d:directory>
~~~

The expression **/directory/account** may match zero nodes because the elements reside in a namespace. A test returning empty due to a namespace mismatch **does not prove inputs are safe from injection**.

Register expression namespace prefixes via server configuration—for instance, **NamespaceContext** in JAXP or the **namespaces** map in `lxml`. Never allow clients to pick arbitrary namespace URIs, functions, paths, or prefixes granting out-of-scope access.

## 9. XQuery injection and external variables

XQuery can build results, sort, traverse multiple documents, and call complex functions. If developers concatenate input into XQuery strings, impacts can go far beyond selecting an extra node.

An inherently unsafe design:

~~~text
queryText =
  "for $a in /directory/account "
  + "where $a/@name = '" + userName + "' "
  + "return $a"
~~~

**userName** enters a literal in the XQuery language. Characters breaking literal boundaries cause the XQuery parser to see a modified expression.

### 9.1. Separating data via external variables

Illustrative XQuery 3.x template:

~~~xquery
declare variable $tenant as xs:string external;
declare variable $name as xs:string external;

for $a in /directory/account
where $a/@tenant = $tenant
  and $a/@name = $name
return
  <account id="{data($a/@id)}"/>
~~~

The application must bind **$tenant** and **$name** via the active XQuery engine's external-variable binding API rather than replacing text in the query string before compilation.

**Note:** External-variable binding varies across BaseX, Saxon, eXist-db, and other providers. Never assume one engine's syntax or API carries over unchanged to another.

### 9.2. Blocking context-expansion paths

An XQuery engine may support document/collection access functions, extension functions, or update facilities depending on the product and configuration. When users can supply **arbitrary query text**, a value allowlist is insufficient to restrict engine actions.

Defenses include:

- Executing only **server-managed XQuery templates**;
- Binding external variables instead of concatenating expressions;
- Controlling **document/collection URIs**, namespaces, and module imports;
- Disabling unneeded privileges and extension functions;
- Running with a least-privilege database account;
- Enforcing execution time, result count, memory, and concurrency limits.

If a product intentionally provides an XQuery editor for specialists, treat it as **privileged executable code**, never as an ordinary text field.

## 10. Classifying defects from responses: valid data, parse errors, or privilege leaks?

When testing against fixtures, distinguish observed behaviors:

| Observation | Possible Explanation | Evaluation Step |
| --- | --- | --- |
| Special input returns empty | Properly bound, or simply unmatched | Compare with normal input and inspect code |
| Quoted input causes syntax error | Possible concatenation into XPath literal | Inspect expression builder and binding |
| Logical input returns extra accounts | Likely injection into predicate | Check output oracle and tenant bounds |
| Valid input returns another tenant's account | Authorization / query-scope bug | Inspect permission predicates |
| Oversized input causes timeout | Resource / cost issue | Check quotas, profiler, query design |
| Same input yields different results across engines | Dialect, namespace, or typing differences | Test on the exact deployed provider/version |
| XML parser fetches external URI | XXE or external-resource resolution risk | Harden XML parser / URI resolver |

You do not need a "working exploit string" to report a defect: **code concatenating untrusted input into an expression** should be fixed immediately even if a particular fixture does not leak data yet.

### 10.1. Error handling must never become a data leak channel

Never return raw XPath/XQuery expressions, internal XML, stack traces, or engine configuration to clients. Logs should capture request IDs, validation error types, error codes, query template IDs, and latency under PII/secret-minimization policies.

In testing, detailed errors can be inspected in an isolated environment; production should map failures into safe, consistent responses.

## 11. Adding authorization checks to payload tests

A properly bound query can still omit tenant boundaries. If code only writes:

~~~xpath
/directory/account[@name=$name]
~~~

then **carol** matches tenant **t-B** even when the user belongs to tenant **t-A**. That is an **authorization bypass or query-scope bug**, not necessarily XPath injection.

Use:

~~~xpath
/directory/account[@tenant=$tenant and @name=$name]
~~~

and ensure **tenant** comes from an authenticated context.

### 11.1. Cross-tenant invariants to test

- Results for a tenant A user never include tenant B entries regardless of name/ID input.
- Adding OR conditions never drops the tenant constraint.
- When optional filters are omitted, tenant scoping still holds.
- When users lack permission on an attribute, the API never returns that attribute's value.
- A saved XPath filter cannot forge access to another tenant.
- The XPath/XQuery service account holds only necessary privileges on target documents/collections.

### 11.2. Testing condition trees when OR/AND combine

Suppose a feature supports searching two names:

~~~xpath
/directory/account[@tenant=$tenant
                   and (@name=$name1 or @name=$name2)]
~~~

Here, the tenant constraint applies to the entire OR group. If the system instead writes:

~~~xpath
/directory/account[(@tenant=$tenant and @name=$name1)
                   or @name=$name2]
~~~

then the **@name=$name2** branch can return tenant B accounts. Both expressions can use safely bound variables; the difference is an **authorization logic flaw**.

Consequently, payload tests must be paired with **predicate structure tests** and **permission tests**, not merely special-character checks.

## 12. Dynamic paths, attributes, and functions: binding values is not enough

An API might receive:

~~~json
{
  "field": "name",
  "operator": "equals",
  "value": "alice"
}
~~~

If the client can supply a raw path like **//account/@role** or a complex expression, data controls **query structure**.

### 12.1. Use field and operator allowlists

Illustrative mapping:

| API Key | Server-Selected XPath | Data Role |
| --- | --- | --- |
| **name** | **@name = $value** | value is bound |
| **department** | **@department = $value** | value is bound |
| **createdBefore** | Code-supported timestamp expression | value parsed and bound by type |
| **role** | Not exposed in this API | Rejected |
| **rawXPath** | Not exposed | Rejected |

When multiple expression templates are required, each must be server-defined and individually reviewed. Never take **path = req.body.path** and concatenate it straight into an expression.

### 12.2. XPath variables do not stand in for arbitrary expressions

Variables normally represent **values**, nodes, or sequences per engine mechanics—not strings automatically re-parsed as XPath syntax fragments.

If the client selects a field, the server must choose an expression from an allowlist. There is no valid reason to interpolate a client-written **[@field=...]** fragment simply because the value side uses a variable.

### 12.3. Disallow dynamic evaluation from input

Some XQuery/XPath providers expose functions or extensions to evaluate a string as a fresh query. If that string originates from a request or untrusted saved configuration, injection risk returns at the **dynamic evaluation** sink even when the outer query binds variables properly.

During review, hunt for **eval/execute/query-from-string** calls beyond the primary evaluate API.

## 13. Performance and expression complexity

XPath/XQuery may traverse many nodes, evaluate nested predicates, or run functions across large datasets. When users influence grammar or dataset scope, unexpected computational costs arise.

Layers of limits to consider:

| Cost Source | Example | Control |
| --- | --- | --- |
| Input request | Oversized string or JSON | Byte limits, schemas, depth caps |
| Expression | Long predicates, many branches, recursion | Fixed templates, bounded DSLs |
| XML document | Huge XML, excessive node counts | Parse/memory limits, streaming where appropriate |
| External resources | DTDs, URI resolvers, `document()` | Disable or allowlist resources |
| XQuery features | Collection lookups, extension functions | Least privilege, engine limits |
| Results | Returning full nodes/attributes | Limits, projection, pagination |
| Concurrency | High search request volume | Rate limits, concurrency caps, timeouts |

With in-memory XPath 1.0 engines, not every library offers safe cancellation or execution time limits. When handling untrusted XML or potentially expensive expressions, use isolation, quotas, and monitoring; **never assume an HTTP-layer timeout will abort every CPU-intensive evaluation**.

Applications managing large XML datasets may need to move to an XPath/XQuery engine supporting query-level resource limits or adopt another processing architecture.

## 14. QA XPath payload testing matrix

Below is a test suite ready to integrate into QA. Always use **fixtures and test identities you control**.

| ID | Category | Input / Scenario | Expected Result |
| --- | --- | --- | --- |
| XP-01 | Happy path | `name=alice`, `tenant=t-A` | Returns only A1 |
| XP-02 | No match | `name=not-found` | Returns empty list |
| XP-03 | Single quote | `name=O'Reilly` | Treated as literal; no XPath syntax error |
| XP-04 | Double quote | `name=He said "hello"` | Treated as literal |
| XP-05 | Both quote types | `name=a'b"c` | Does not break expression |
| XP-06 | Boolean payload | `name=' or '1'='1` | Empty; does not return A2 or B1 |
| XP-07 | Boolean false | `name=' and '1'='2` | Does not change semantics beyond literal |
| XP-08 | XPath path | `name` containing **//**, **..**, **@** | Does not alter path |
| XP-09 | Predicate chars | `name` containing **[**, **]**, **(**, **)** | Does not alter predicate |
| XP-10 | Operator chars | `name` containing **\|**, **=**, **\*** | Does not alter operators |
| XP-11 | Empty input | `name=""` or whitespace only | Per contract: reject or perform explicit literal lookup |
| XP-12 | Wrong type | `name` is object/array/null | Schema rejects properly without passing into expression |
| XP-13 | Unicode | Vietnamese, emoji, combining sequences | Matched per published Unicode policy |
| XP-14 | Long name | Exceeds limit | Rejected prior to evaluation |
| XP-15 | Dynamic field | `field=role` or `rawXPath` | Rejected when outside allowlist |
| XP-16 | Cross-tenant | `name=carol`, `tenant` auth `t-A` | Never returns B1 |
| XP-17 | OR grouping | Two valid names, one in tenant B | Tenant constraint applies to both branches |
| XP-18 | Namespace | Namespaced XML and matching expression | Query matches strictly per namespace map |
| XP-19 | Engine mismatch | XPath 1.0 vs. 2.0/3.x engine | Tested separately per engine; never inferred across |
| XP-20 | XQuery external variable | `name` with quotes/operators | Remains bound as data |
| XP-21 | Saved filter | Stored config with expression field | Re-validated; never executes raw expressions |
| XP-22 | XML parser | XML with DTD/external entity | Blocked per parser policy |
| XP-23 | Evaluation error | Broken expression via code/config | Never leaks expression or stack trace to clients |
| XP-24 | High load | Sustained query traffic | Rate limits, quotas, and timeouts apply |

### 14.1. Choosing an oracle for each test type

**Correctness tests:** Compare returned IDs against the expected IDs from the fixture.

**Injection tests:** Any value carrying XPath logical syntax must behave **as a literal string**, never altering the predicate. If extra nodes return, investigate concatenation boundaries.

**Authorization tests:** Never return entries or attributes outside the test principal's permissions, regardless of payload.

**Error tests:** Parse/evaluation failures are handled consistently without disclosing sensitive details.

**Resource tests:** Measure latency, CPU, memory, and output size; avoid running heavy stress payloads in production.

### 14.2. Invariants to verify via property-based testing

For random valid strings **s**:

- Bound query results must contain only nodes whose **name** attribute equals **s** per engine comparison rules.
- No nodes outside the authorized tenant appear.
- Result count stays within published limits.
- No string introduces new operators, paths, or functions into server-compiled expressions.
- Attribute names and expression templates come strictly from allowlists.

Fuzzing is valuable, yet never replaces reviewing the expression builder's source code and verifying authorization correctness.

## 15. Safe testing workflow

### Step 1: confirm authorized scope

Test only against XML fixtures, test databases, or systems you are authorized to assess. Document the endpoint, dataset, test user roles, and resource limits before running payloads.

### Step 2: establish expected behavior

For example, **tenant t-A + name alice → [A1]**, **tenant t-A + name carol → []**. Defining the oracle before altering inputs prevents mistaking intentionally broad business queries for injection.

### Step 3: inspect schemas and data paths

Confirm request fields enforce string types, length bounds, enums, and sink binding. Trace every transformation including URL/JSON decoding, Unicode normalization, saved-filter loading, and expression formatting.

### Step 4: use minimal, non-destructive payloads

Start with quotes, path metacharacters, and boolean checks against a small fixture. Never run expressions reading internal files/URIs or mutating data to "prove" a vulnerability.

### Step 5: compare behavior against the oracle

Record inputs, test roles/accounts, XML fixture versions, query templates, engine/versions, responses, and cost metrics. Never write sensitive data verbatim into logs.

### Step 6: apply root fixes

Migrate from string concatenation to **XPath/XQuery variables**, lock paths/operators into server allowlists, and keep tenant/owner constraints independent of user input. Harden XML parsers, resolvers, and engine privileges to fit scope.

### Step 7: add regression tests

Keep CI coverage for quotes, operators, cross-tenant checks, null/mistyped inputs, namespaces, and timeouts. Whenever upgrading XPath/XQuery providers, re-run tests on the new engine because grammar and behavior can shift.

## 16. Common mistakes

### "Just ban quotes"

Insufficient and breaks valid data. The root flaw is **concatenating data into expressions**. XPath variables cleanly separate data from grammar.

### "XML was parsed safely, so XPath is safe too"

False. XXE and XPath injection occur at different stages. A hardened parser does not stop code from concatenating strings into XPath expressions.

### "XPath expressions have no write capability, so they aren't dangerous"

Read-only queries can still expose nodes/attributes, cross tenant boundaries, exhaust resources, or leak error details. Some XQuery engines also support extensions/update facilities depending on configuration.

### "We tested common payloads, so injection is prevented"

A fixed payload list can miss encoding variants, type mismatches, namespaces, or saved-filter paths. Test **structural invariants** and inspect sink code.

### "We bound name, and took tenant from the request"

Binding keeps values as data, yet does not prove the caller owns that tenant. Tenant must come from a trusted identity and authorization check.

### "SQL or LDAP escaping handles XPath"

Incorrect. Each language has its own grammar. XPath 1.0 does not even use backslash escaping in string literals the way some other languages do.

### "A syntax error proves data was stolen"

False. A syntax error is merely one observation. You need fixtures, an oracle, data-flow inspection, and confirmation of out-of-scope access before concluding impact.

### "We use a variable resolver, so clients can pick XPath functions"

No. Variable resolvers protect **values**, not full query grammar. If clients choose functions, paths, or operators, enforce allowlists and permissions.

### "A query in the database is trusted because it was saved earlier"

Saved XPath/XQuery expressions may originate from users or partners. If a later consumer compiles that string, **second-order injection** arises. Re-validate and compile from server-owned structures.

## 17. Review and testing checklist

- [ ] Every feature has clear XML fixtures and expected results.
- [ ] Inputs pass schema validation for type, NULL handling, length, enums, and format.
- [ ] Untrusted inputs are never concatenated into XPath/XQuery expression strings.
- [ ] Uses XPath variables or XQuery external variables via the actual engine's API.
- [ ] Node/attribute names, paths, operators, functions, and query templates belong to allowlists.
- [ ] Tenant/owner/role values come from authenticated contexts, never self-declared request fields.
- [ ] Authorization conditions span the entire predicate tree, including OR branches.
- [ ] XML parsers block unneeded external DTDs/entities and resolvers.
- [ ] Namespaces, type coercion, and literal semantics are tested on the exact XPath/XQuery engine.
- [ ] Dynamic evaluation, extension functions, and document/collection access are restricted.
- [ ] Appropriate limits apply to XML size, result counts, latency, CPU/memory, and concurrency.
- [ ] Error handling never exposes XML contents, expressions, filesystem paths, or stack traces.
- [ ] Tests cover quotes, boolean predicates, path metacharacters, wrong types, and Unicode.
- [ ] Tests cover cross-tenant access, saved expressions, and side effects when XQuery has update extensions.
- [ ] Regression tests re-run whenever upgrading parsers, XPath providers, or XQuery engines.

## 18. Self-assessment questions

**Question 1.** Why can a valid JSON string like **O'Reilly** still break XPath?

**Answer:** The JSON parser only guarantees valid JSON syntax. If the application concatenates the parsed string into a single-quoted XPath literal, the quote inside the value terminates the XPath literal. Use XPath variables instead of string interpolation.

**Question 2.** A boolean payload switches a fixture query from returning one result to returning multiple accounts. What should be inspected next?

**Answer:** Check whether the expression builder concatenates input, compare returned IDs against the oracle, verify whether tenant scoping broke, then remediate with variable binding and retest. Never jump straight to claiming production data compromise from a fixture defect alone.

**Question 3.** Why does using `XPathVariableResolver` not automatically fix a missing tenant predicate?

**Answer:** A variable resolver only keeps inputs in value roles. It does not inject authorization conditions by itself. The query must still include server-determined tenant/owner constraints.

**Question 4.** When an API lets clients choose the **role** field or pass a raw XPath path, what risk remains even if values are bound?

**Answer:** Clients can manipulate query structure or access sensitive fields. Map fields/operators/paths to an allowlisted set, verify permissions, and cap complexity.

**Question 5.** How does XPath injection differ from XXE?

**Answer:** XPath injection happens when data turns into query expression syntax. XXE happens when an XML parser processes external entities/DTDs and fetches unintended resources. They require independent defenses.

**Question 6.** Why shouldn't XPath tests rely solely on a different engine from production?

**Answer:** XPath 1.0, 2.0, and 3.x differ in grammar, types, functions, and error behavior. Providers also introduce custom extensions. Behavior must be verified on the matching runtime.

**Question 7.** A saved XQuery filter is stored in a database via prepared statements. When a later job reads and compiles it directly, does risk remain?

**Answer:** Yes. Storing data safely does not turn an expression string into trusted source. Recompiling it later introduces second-order injection; bind variables, use controlled templates/DSLs, and enforce permissions.

**Question 8.** Should strings containing quotes or special XPath characters always be rejected?

**Answer:** No. They can be completely valid data. When allowed by business rules, validate types and bind them as values. Reject inputs only when they violate business contracts, not merely for containing syntax characters.

**Question 9.** Why does a fully variable-bound query still need resource limits?

**Answer:** Binding stops input from altering grammar, yet huge XML documents, complex query structures, or massive result sets can still exhaust CPU and memory. Design efficient queries and enforce engine limits/quotas.

## Conclusion

**Testing XPath payloads verifies that untrusted data is never interpreted as XPath/XQuery syntax and cannot bypass permission constraints.** Effective testing requires small fixtures, clear oracles, checks for quotes/operators/paths, cross-tenant assertions, and execution on the real target engine. The root fix is using **XPath variables / XQuery external variables**, locking paths/functions/operators into server allowlists, and treating validation, authorization, XML parser security, and resource limits as independent defensive layers.
