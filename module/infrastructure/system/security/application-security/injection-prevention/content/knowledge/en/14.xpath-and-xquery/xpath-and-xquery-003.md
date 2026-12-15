# XPath Variable Binding: Separating Values from XML Query Expressions

## Learning objectives

After this lesson, learners will be able to:

1. Explain **XPath variable binding** and why it prevents untrusted data from becoming XPath syntax.
2. Distinguish fixed XPath expressions, XPath variables, bound value types, namespaces, and **path structures** that the application must control itself.
3. Write safe XML queries using **Python lxml** and **Java JAXP `XPathVariableResolver`** without directly interpolating input strings into expressions.
4. State the similarities and differences between XPath variables and **XQuery external variables**, including limits regarding APIs, versions, and XML source access permissions.
5. Design allowlists when dynamic element/attribute selection is needed, prevent injection via previously stored XPath, and distinguish XPath injection from XXE and XSS.
6. Test that values containing quotes, operators, Unicode, or post-decoded data are still compared strictly as **data**, without altering query logic or access permissions.

This lesson belongs to the **XPath and XQuery** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module covers injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax—including SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection—alongside parameterization, output encoding, and context-aware defenses. The immediate focus here is **XPath variable binding**: keeping query expressions fixed and passing **values** through the XPath evaluator's variable mechanism.

## 1. What is XPath? Why does injection occur?

**XPath** is an expression language used to locate and select nodes within XML data. It commonly appears in XML processors, SOAP integrations, configuration management tools, XML databases, document systems, and data validation components. An XPath expression can point to nodes, evaluate predicates, compare strings/numbers, or invoke engine-supported functions.

Suppose the test data is:

~~~xml
<users>
  <user id="1" tenant="tenant-42">
    <name>alice</name>
    <role>reader</role>
  </user>
  <user id="2" tenant="tenant-42">
    <name>O'Neil</name>
    <role>editor</role>
  </user>
  <user id="3" tenant="tenant-99">
    <name>alice</name>
    <role>admin</role>
  </user>
</users>
~~~

The XPath 1.0 expression:

~~~xpath
/users/user[@tenant = 'tenant-42' and name = 'alice']
~~~

selects `user` elements satisfying two conditions: the `tenant` attribute equals the fixed string and the child element `name` equals `alice`.

If an API accepts `name` from a client and splices it into XPath:

~~~python
# WRONG: name is inserted directly into the XPath code.
name = request_data["name"]
expression = "/users/user[name = '" + name + "']"
results = root.xpath(expression)
~~~

then even a legitimate name like `O'Neil` can break string syntax. Text shaped like operators or predicates can also change the meaning of the XPath condition. This is **XPath injection**: untrusted data is parsed by the XPath evaluator as syntax rather than remaining a plain value.

### Visualizing the trust boundary

~~~mermaid
flowchart LR
    A["Form / HTTP / XML / database"] --> B["Parse and validate type"]
    B --> C["Untrusted value"]
    D["Code-defined fixed XPath expression"] --> E["XPath evaluator"]
    C --> F["Variable binding API"]
    F --> E
    E --> G["Result nodes within authorized scope"]
~~~

**Syntax** is controlled by the application; **variable values** come from data but are passed through a mechanism the engine treats strictly as values. The diagram does not depict all authorization controls: permission to read the XML document and the data source must still be checked separately.

## 2. How XPath injection changes query meaning

Suppose a developer constructs:

~~~text
XPath template (unsafe):
/users/user[name = '<client value>']
~~~

If input is inserted in a string position, characters significant in XPath such as `'`, `"`, `[`, `]`, `(`, `)`, `/`, `=`, or operator keywords can be interpreted by the parser as new syntax depending on context.

Example of a test value used to **check condition broadening**:

~~~text
x' or '1'='1
~~~

When unsafely interpolated into a single-quoted expression, it can produce a predicate evaluated as equivalent to:

~~~xpath
/users/user[name = 'x' or '1'='1']
~~~

Because the constant string comparison `'1'='1'` is true, this predicate no longer filters by name as intended. Actual impact depends on the original expression, XML data, engine, and privileges of the executing process.

This is an **example for learning how to detect the flaw**, not a universal string effective against every XPath expression. Changing quotes, variable position, predicate context, or engine version can render the example above inapplicable.

### Potential consequences

| Affected Target | Example Impact |
|---|---|
| Filter integrity | Returning more nodes than the original condition allowed |
| Broken authentication/authorization | Bypassing a name, tenant, or role check when the application relies on concatenated XPath |
| Data confidentiality | Selecting wrong nodes, fields, or XML branches outside the caller's scope |
| Availability | Constructing expensive expressions or causing repeated evaluation errors |
| Downstream components | Passing unexpected results into HTML, templates, databases, or other tasks |

XPath injection does not mean operating system code execution is always possible; the ability to call functions, access resources, or cause other effects is **engine- and environment-dependent**. Neither underestimate an XPath flaw as only returning wrong results nor assume it grants every privilege of the application.

## 3. What is XPath variable binding?

Instead of stuffing input into XPath source, let the XPath expression contain **variables**:

~~~xpath
/users/user[@tenant = $tenant and name = $name]
~~~

Then invoke the XPath engine API, passing:

~~~text
tenant = "tenant-42"
name   = "O'Neil"
~~~

When performed properly through the variable-binding API, `O'Neil` is a string value compared against `name`, not part of the XPath text. An input like `x' or '1'='1` is likewise merely a string to search for.

### Distinguishing values from structure

| Component | Role | Can It Be Arbitrarily Accepted from Client? |
|---|---|---|
| `/users/user` | XML path | No; chosen by code/allowlist |
| `[@tenant = ...]` | Predicate structure | No; determined by code |
| `$tenant` | Named variable in XPath source | Variable name defined by code |
| Value of `$tenant` | Data used for comparison | May come from a verified context |
| `$name` | Named variable in expression | Variable name defined by code |
| Value of `$name` | Search data | May come from client after validation |
| `and`, `or`, `contains()` | XPath operators/functions | Never insert raw input into syntax |
| Namespace prefix | Part of QName/path syntax | Mapping controlled by application |

**Variable binding is not string replacement.** A custom helper doing `replace("$name", userInput)` does not qualify as variable binding. It can turn input into syntax when the XPath is subsequently parsed.

## 4. Python lxml example: real XPath with variables

The **lxml** library supports XPath variables via keyword arguments during expression evaluation. Complete example with in-memory XML:

~~~python
from lxml import etree

XML_DATA = b"""<users>
  <user id="1" tenant="tenant-42">
    <name>alice</name><role>reader</role>
  </user>
  <user id="2" tenant="tenant-42">
    <name>O'Neil</name><role>editor</role>
  </user>
  <user id="3" tenant="tenant-99">
    <name>alice</name><role>admin</role>
  </user>
</users>"""

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False,
)
root = etree.fromstring(XML_DATA, parser=parser)

# Expression defined by the developer, with no user input interpolated.
find_by_name = etree.XPath(
    "/users/user[@tenant = $tenant and name = $name]"
)

tenant_from_auth = "tenant-42"  # Authenticated/decided on the backend.
name_from_request = "O'Neil"

matches = find_by_name(
    root,
    tenant=tenant_from_auth,
    name=name_from_request,
)

print([user.get("id") for user in matches])  # ['2']
~~~

The two arguments `tenant` and `name` are passed **separately from the XPath string**. The XPath source never needs to change when names contain single quotes, operators, or whitespace.

### Testing an XPath-syntax-like string

~~~python
suspected_expression = "x' or '1'='1"
matches = find_by_name(
    root,
    tenant="tenant-42",
    name=suspected_expression,
)

print(matches)  # [] for the example XML since no literal name matches.
~~~

The empty result does not come from blocking `'` or the `or` keyword, but because **the string value does not match** any name in the XML. If real data actually contained a name equal to that literal string, the valid result would return that matching person.

### Using `contains()` while still binding values

~~~python
find_contains = etree.XPath(
    "/users/user[@tenant = $tenant and contains(name, $term)]"
)

matches = find_contains(
    root,
    tenant="tenant-42",
    term="Neil",
)
print([user.get("id") for user in matches])  # ['2']
~~~

`contains()` is written in the code-managed XPath source; `term` is strictly a string passed to the function. Never concatenate `term` into a literal inside the expression.

**Note:** This is the syntax and API of `lxml.etree.XPath`, not a rule automatically applicable to every XPath implementation. Whether an engine supports variable binding, bound value types, and expression compilation timing must be verified against the specific library.

## 5. Java JAXP example: XPathVariableResolver

Java provides the `javax.xml.xpath.XPath` and `XPathVariableResolver` APIs. An application can set a resolver so the engine retrieves **variable values** when evaluating XPath, rather than inserting data into the expression.

The example below assumes `Document doc` was safely parsed and contains valid XML:

~~~java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class UserLookup {
    public static NodeList findUsers(
            Document doc,
            String authenticatedTenant,
            String requestedName) throws Exception {

        if (authenticatedTenant == null || authenticatedTenant.isBlank()) {
            throw new IllegalArgumentException("Missing tenant");
        }
        if (requestedName == null || requestedName.length() > 100) {
            throw new IllegalArgumentException("Invalid name");
        }

        XPath xpath = XPathFactory.newInstance().newXPath();

        // The resolver is the API used by the XPath engine to retrieve variable values.
        xpath.setXPathVariableResolver((QName variable) -> {
            String namespace = variable.getNamespaceURI();
            if (!namespace.isEmpty()) {
                throw new IllegalArgumentException("Unknown variable namespace");
            }

            if ("tenant".equals(variable.getLocalPart())) {
                return authenticatedTenant;
            }
            if ("name".equals(variable.getLocalPart())) {
                return requestedName;
            }
            throw new IllegalArgumentException("Unknown XPath variable");
        });

        XPathExpression expression = xpath.compile(
            "/users/user[@tenant = $tenant and name = $name]"
        );

        return (NodeList) expression.evaluate(doc, XPathConstants.NODESET);
    }
}
~~~

Points to understand:

1. `XPathVariableResolver` receives the **QName of the variable** to resolve; the resolver returns a value object that the engine converts to the appropriate XPath type.
2. `$tenant` and `$name` are variable names in a **fixed expression**; they are not client-selected field names.
3. `requestedName` stays inside the value returned by the resolver. It is not interpolated into `xpath.compile(...)`.
4. `XPathConstants.NODESET` requests a node-set result; downstream processing must ensure the results stay within what the caller is allowed to view.
5. `XPath` and the resolver should be scoped appropriately per invocation; do not share a resolver with mutable state across requests without concurrency controls.
6. The example uses `String.isBlank()`, available in Java 11+. Older Java versions require different validation.

### A safe XML parser is a separate boundary

Before calling `findUsers`, if the XML comes from an untrusted source, you must configure a safe **XML parser**. Example JAXP configuration restricting DTDs and external access:

~~~java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public static Document parseXml(byte[] xmlBytes) throws Exception {
    DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();
    factory.setNamespaceAware(true);
    factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true
    );
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
    factory.setXIncludeAware(false);
    factory.setExpandEntityReferences(false);

    return factory.newDocumentBuilder().parse(
        new ByteArrayInputStream(xmlBytes)
    );
}
~~~

Some older XML parsers/providers may not support a given feature or property. In that case, **do not ignore configuration failures and proceed to parse untrusted XML**; use a parser with verified protections appropriate for your runtime. XML size, depth, and resource limits must also be enforced at the ingestion layer.

**Distinction:** Variable binding prevents **XPath injection** during expression evaluation; the parser properties above mitigate **XXE, unintended resource access, and entity expansion**. Neither mechanism automatically replaces the other.

## 6. Variable names, namespaces, and QNames

In XPath, a variable reference like `$name` is part of the **expression syntax**. A QName can carry a prefix/namespace depending on context. The namespace of an **XML node** and the namespace of an **XPath variable** are related concepts, not identical ones.

Example XML using a default namespace:

~~~xml
<users xmlns="urn:example:users">
  <user tenant="tenant-42">
    <name>alice</name>
  </user>
</users>
~~~

In XPath 1.0, the expression `/users/user` does not automatically match elements in this default namespace. You must bind an **application-chosen** prefix to the namespace URI:

~~~python
from lxml import etree

namespaces = {"u": "urn:example:users"}
expression = etree.XPath(
    "/u:users/u:user[@tenant = $tenant and u:name = $name]",
    namespaces=namespaces,
)

results = expression(
    root,
    tenant="tenant-42",
    name="alice",
)
~~~

`root` in this example must be the tree from the **namespaced XML** shown above, not the unnamespaced tree from the previous section.

Key takeaways:

- Prefix `u` is merely an alias in the XPath source; the URI `urn:example:users` is the element's namespace identifier.
- Unprefixed attributes such as `tenant` generally **do not belong to the element's default namespace**, so `@tenant` works in the example.
- The `namespaces` mapping is decided by the server. Never let clients supply arbitrary URIs/prefixes to alter which element types are queried unless the feature explicitly allows it.
- Variable `$name` is still bound as a value. Never build variable names dynamically from user data, and do not mistake a namespace resolver for variable binding.

In Java JAXP, mapping namespace prefixes is handled via the `NamespaceContext` interface set with `XPath.setNamespaceContext(...)`; this resolves **prefixes** in the expression. `XPathVariableResolver` supplies **variable values**. The two resolvers solve two different problems.

## 7. Values can be bound, path syntax cannot

A common mistake:

~~~xpath
/users/user[$field = $value]
~~~

In this context, `$field` is evaluated as a **variable value** inside the predicate; it does not become an element name or path step. XPath may even return unexpected results due to type conversion/boolean rules. Never use variable binding to "inject" a dynamic XPath fragment.

Suppose a feature looks up users by `username`, `email`, or `employeeId`. Map **API keys** to fixed expressions:

~~~python
from lxml import etree

ALLOWED_LOOKUPS = {
    "username": etree.XPath(
        "/users/user[@tenant = $tenant and username = $value]"
    ),
    "email": etree.XPath(
        "/users/user[@tenant = $tenant and email = $value]"
    ),
    "employeeId": etree.XPath(
        "/users/user[@tenant = $tenant and @id = $value]"
    ),
}

def search_users(root, tenant_from_auth, field, raw_value):
    if not isinstance(field, str) or field not in ALLOWED_LOOKUPS:
        raise ValueError("Unsupported search field")
    if not isinstance(raw_value, str) or len(raw_value) > 120:
        raise ValueError("Invalid search value")
    if not isinstance(tenant_from_auth, str) or not tenant_from_auth:
        raise ValueError("Invalid tenant context")

    query = ALLOWED_LOOKUPS[field]
    return query(
        root,
        tenant=tenant_from_auth,
        value=raw_value,
    )
~~~

If a field is only allowed for a special role, the mapping must also be **restricted by caller permissions**. For instance, the application should not let an unauthorized user search by `salary` or `internalRiskScore` merely because those elements exist in the XML.

### Dynamic structure is not always wrong

An application may legitimately need to switch paths by business state, such as `active` vs. `archived` catalogs. The right approach is selecting a controlled static expression or building an AST/path via an official API if supported by the engine. Never concatenate `request.query.path` directly into XPath source.

Even if the client can only supply alphanumeric node names, **a syntactically valid name does not imply permission** to read that node. Regex validation of path names does not replace allowlists and authorization.

## 8. XPath 1.0: variable types and semantic traps

XPath 1.0 defines core types including string, number, boolean, and node-set. Newer XPath engines support richer type systems; how host-language objects convert to XPath types depends on the specific API.

| Bound Value | Controls Needed |
|---|---|
| String | Length limits, normalization if required by contract, expected collation/Unicode comparison |
| Number | Type and range parsing; watch for NaN, infinity, floating-point precision, and type comparisons |
| Boolean | Do not confuse the string `"false"` with boolean false |
| Node-set / sequence | Restrict node sources and counts to what the caller is authorized to use |
| URI or document path | Binding alone does not check permissions to read files/network/XML databases |

### Do not rely on implicit truthiness

In XPath 1.0, `boolean('false')` evaluates to **true** because the string is non-empty. If an application binds the string `"false"` while the expression uses the variable as a boolean condition, the outcome can contradict business intent.

~~~xpath
/users/user[$enabled]
~~~

Instead, the API should validate an actual boolean type and pass a real boolean value (if supported by the engine). Or use an explicit string comparison when both the data and contract are strings:

~~~xpath
/users/user[@enabled = $enabledText]
~~~

In the latter example, `$enabledText` must be validated as one of the strings defined by the XML schema, such as `"true"` or `"false"`. Do not assume XML inherently has boolean typing without a schema/type-aware engine.

### Numbers, positions, and counts

XPath provides positional predicates like `[1]` and functions `position()`, `last()`. A numeric value carries different semantics from a string in expressions. If an application lets users specify an index or limit, validate the integer and range before binding; never insert raw numeric text into XPath source.

~~~xpath
/users/user[position() = $position]
~~~

Pay attention to the binding API, XPath node indexing rules, and compatibility with the XPath version in use. Correct typing prevents business logic bugs; proper binding ensures values cannot turn into syntax.

## 9. XQuery external variables: similar principle, different APIs

**XQuery** is a broader XML query language than XPath, featuring query constructs, variables, FLWOR expressions, and the ability to access document sources depending on the engine. In XQuery, variables can be **declared external**, then bound by the host application before execution.

XQuery example:

~~~xquery
xquery version "3.1";

declare variable $tenant as xs:string external;
declare variable $username as xs:string external;

for $u in doc("users.xml")/users/user
where $u/@tenant = $tenant
  and $u/name = $username
return $u
~~~

Here:

1. `$tenant` and `$username` are declared in **developer-managed query source**.
2. The host application must use the **external-variable binding API** provided by the XQuery processor, supplying compatible values and types.
3. Never modify query source via text replacement of `"$username"` or string concatenation into the `where` expression.
4. `doc("users.xml")` is a static source URI in this example. In production, document read permissions and resolvers still require strict control.

This illustrates XQuery syntax, **not code targeting a specific XQuery library**. Saxon, BaseX, eXist-db, MarkLogic, and other processors each have their own binding APIs, data types, update semantics, and resource controls. Do not infer method names or parameter-map signatures for a specific processor from this example.

### XPath variables vs. XQuery external variables

| Aspect | XPath Variable | XQuery External Variable |
|---|---|---|
| Goal | Pass values into an XPath expression via binding/resolver | Pass values into an XQuery query with external declarations |
| Typical syntax | `$name` | `declare variable $name ... external;` |
| Where structure is decided | Application-defined XPath expression | Application-defined XQuery module/query source |
| How bound | XPath engine API, such as lxml kwargs or JAXP resolver | XQuery processor's external-variable binding API |
| Automatically limits resources? | No | No |
| Replaces XML authorization checks? | No | No |

**There is no single binding syntax or API across all systems.** Never rely on the presence of a `$` character in a string to claim data is genuinely bound.

## 10. Where variable binding alone is not enough to protect the system

### 10.1 XML sources / URIs can become resource read access

In XQuery, functions like `doc()` or `collection()` (when supported by the engine) can access documents or collections. If clients can freely pick a URI, such as `doc($requestedUri)`, then even if the URI is **bound as a string**, the application can still read sources **outside the user's permissions**.

That is an **authorization / resource-access** issue, not a binding failure. Apply appropriate strategies:

- Select XML sources from backend-authorized document IDs.
- Use a document resolver or sandbox limiting accessible locations.
- Disable file/network access or unneeded extension functions according to processor capabilities.
- Never let users pick arbitrary databases, collections, or file paths merely because the value is bound.

### 10.2 Dynamic evaluation functions

Some engines/frameworks provide features to evaluate **a string as a new expression**, such as dynamic evaluation or product-specific extension functions. Passing user content into such APIs creates **a new syntax execution sink**.

~~~text
Unsafe in principle:
  queryText = userProvidedExpression
  engine.dynamicEvaluate(queryText)

Safe direction:
  selectedQuery = SERVER_APPROVED_QUERIES[userChoice]
  engine.evaluate(selectedQuery, boundVariables)
~~~

Binding variables in an outer XPath expression does not automatically make an inner dynamic evaluator call safe. Review the exact APIs used and restrict arbitrary query execution.

### 10.3 Permissions and tenants

XPath example:

~~~xpath
/users/user[@tenant = $tenant and name = $name]
~~~

This is only sound for authorization if `$tenant` comes from an **authenticated context**. If a client sends `tenant = "tenant-99"` and the backend binds it verbatim, binding only stops injection; it **does not stop the user from selecting another tenant**.

XML documents can store differing user roles or permissions. When XPath assists account lookup, proper password and authentication verification are required; never treat node existence alone as an unguarded login mechanism.

### 10.4 Unsafe XML parsing

XPath variable binding does not stop **XML External Entity (XXE)** attacks if the XML parsing step allows entity resolution or unintended DTD access. Nor does it inherently stop XML bombs or resource exhaustion. Enforce size, depth, DTD/external-resolution restrictions, and XML resolver permissions.

### 10.5 Post-query results can still cause XSS

XML text retrieved via XPath can contain markup, parsed entities, or arbitrary strings. When rendering content into HTML, use **context-appropriate output encoding** or DOM text APIs—never assign straight to `innerHTML` just because the XPath used binding.

## 11. Comparing XPath injection with adjacent injection classes

| Technique / Risk | Interpreter That Can Be Affected | Essential Primary Control |
|---|---|---|
| XPath injection | XPath evaluator | Variable binding / resolver; expression allowlists |
| XQuery injection | XQuery processor, especially dynamic query sources | External variables + syntax/resource restrictions |
| XXE | XML parser and entity resolver | Disable unnecessary external entities/DTDs, harden parser |
| SQL injection | SQL engine | Prepared statements and bind parameters |
| NoSQL query injection | Query object / selector engine | Strict schemas, server-built query builders / operator allowlists |
| Template injection | Template compiler / evaluator | Trusted template source; data variables never compiled |
| XSS | HTML/JavaScript parser in browser | Output encoding, DOM APIs, context-aware sanitizers |
| Prompt injection | LLM or agent receiving instructional content | Privilege separation and backend tool execution controls |

The common thread is preventing data from crossing the boundary into **authoritative syntax**. Yet each language and API has distinct binding/encoding rules; XPath escaping cannot be copied directly to SQL, HTML, LDAP, or shells.

## 12. Second-order XPath injection

A system might safely store a document name or user filter in a database using a prepared statement. Later, a background job reads the stored string and concatenates it into XPath:

~~~python
# Input was stored earlier, but may still be user-controlled.
stored_name = row["name"]

# WRONG: data from the database turns back into XPath syntax.
expression = "/users/user[name = '" + stored_name + "']"
matches = root.xpath(expression)
~~~

This is **second-order injection**. Safely saving data to a database does not make that content safe when passed into another language:

~~~python
safe_query = etree.XPath(
    "/users/user[@tenant = $tenant and name = $name]"
)

matches = safe_query(
    root,
    tenant=job_authenticated_tenant,
    name=stored_name,
)
~~~

If the job reads a stored `searchPath` or `fieldName` configuration, those values are no longer simple **comparison values**. Re-select expressions from the current allowlist and verify permissions rather than executing stored strings as query source.

## 13. Alternate encoding and canonicalization

A value `O%27Neil` sent in a URL-encoded query string becomes `O'Neil` when the framework parses HTTP. JSON can encode single quotes via Unicode escapes like `"\u0027"`. XML can contain entity references representing characters per XML parser rules.

Ensure the following:

1. **Parse according to the protocol:** HTTP, JSON, and XML each have their own rules; never treat raw text as the final validation source if further parsing/resolution occurs afterward.
2. **Validate the final value:** scalar type, length, enum/ID domain, Unicode, and normalization if required by business logic.
3. **Do not decode again after validation** unless explicitly designed by the protocol; double decoding creates mismatches between layers.
4. **Bind the post-parse value:** `O'Neil` is comparison data, not a string literal fragment spliced into XPath.
5. **Do not treat XML text as trusted code:** values read from XML must still be bound in any subsequent XPath evaluation.

Parameterization does not eliminate special characters; it changes **how data is passed to the engine**. Consequently, blocklists for single quotes, `or`, `=`, or brackets are not primary defenses.

## 14. Specific issues across XPath 1.0, XPath 2.0+, and XQuery

**XPath 1.0** differs in syntax and type system from **XPath 2.0/3.x**. Some engines support only XPath 1.0; others use XDM (sequences, atomic types, complex functions). Check these points before porting code between engines:

- Which functions are supported, and do function names or namespaces differ?
- Are variables bound at runtime or must they be declared in the static context?
- How is `None`/`null` from the host language mapped—an empty sequence or a type error?
- Are integers and decimals converted to `double` or another atomic type?
- Can node-sets/node sequences be passed as variables, and could they contain nodes from an unauthorized XML document?
- What type-coercion rules apply to `=` comparisons in that XPath/XQuery version?
- Does the engine support extension functions, resolvers, URI access, or query updates?

Never conclude from "the XPath compiled" that bound data has the **right type and semantics**. Test valid inputs, mistyped inputs, and missing-variable behavior.

## 15. APIs lacking variable binding where needed

Not every XPath API supports binding variables. For example, the browser's `document.evaluate()` interface typically takes a string XPath expression and a **namespaceResolver** parameter, with no variable-map argument like `lxml.etree.XPath`.

**A namespace resolver is not a variable resolver.** If the API lacks variables:

- Prefer **DOM traversal** or other query APIs capable of comparing **values** separately for simple tasks like matching attributes or text.
- Use an XPath engine/library with real binding support if dynamic XPath queries are required.
- Pick from a set of static allowlisted XPath expressions instead of concatenating input into paths.
- If literal quoting is forced by a constrained API, handle it strictly per the exact XPath grammar and review context carefully; it lacks the strong boundary guarantees of variable binding.

For example, in a browser, if the goal is simply finding `user` nodes whose `data-name` attribute matches a UI string, use DOM APIs for value comparison:

~~~javascript
const requestedName = userInput;
const users = Array.from(
  document.querySelectorAll("user[data-name]")
);

const matches = users.filter(
  (node) => node.getAttribute("data-name") === requestedName
);
~~~

This demonstrates **value comparison via DOM APIs**, not XPath binding. If the source is namespaced XML or has custom structure, node selection must suit the actual data/DOM; do not blindly copy this selector for every XML document.

## 16. Testing variable binding with Python lxml

A meaningful test suite should use a fixture with at least two tenants and multiple users to catch both **XPath injection** and **authorization logic bugs**.

Self-contained `unittest` example (requires `lxml` installed in the test environment):

~~~python
import unittest
from lxml import etree


XML_FIXTURE = b"""<users>
  <user id="1" tenant="tenant-42"><name>alice</name></user>
  <user id="2" tenant="tenant-42"><name>O'Neil</name></user>
  <user id="3" tenant="tenant-99"><name>alice</name></user>
</users>"""


class XPathVariableBindingTests(unittest.TestCase):
    def setUp(self):
        parser = etree.XMLParser(
            resolve_entities=False,
            load_dtd=False,
            no_network=True,
            huge_tree=False,
        )
        self.root = etree.fromstring(XML_FIXTURE, parser=parser)
        self.query = etree.XPath(
            "/users/user[@tenant = $tenant and name = $name]"
        )

    def find_ids(self, tenant, name):
        matches = self.query(
            self.root,
            tenant=tenant,
            name=name,
        )
        return [node.get("id") for node in matches]

    def test_ordinary_name(self):
        self.assertEqual(self.find_ids("tenant-42", "alice"), ["1"])

    def test_apostrophe_is_literal_data(self):
        self.assertEqual(self.find_ids("tenant-42", "O'Neil"), ["2"])

    def test_xpath_looking_input_does_not_broaden_results(self):
        self.assertEqual(
            self.find_ids("tenant-42", "x' or '1'='1"),
            [],
        )

    def test_tenant_boundary_is_part_of_expression(self):
        self.assertEqual(self.find_ids("tenant-99", "alice"), ["3"])
        self.assertEqual(self.find_ids("tenant-42", "alice"), ["1"])

    def test_no_cross_tenant_match(self):
        self.assertEqual(self.find_ids("tenant-99", "O'Neil"), [])

    def test_empty_value_is_still_a_value(self):
        self.assertEqual(self.find_ids("tenant-42", ""), [])


if __name__ == "__main__":
    unittest.main()
~~~

These tests illustrate the principle that **values do not alter XPath source** and that tenant conditions participate in the expression. In a real API, never let clients supply the test's `tenant` and treat it as authorization: `tenant` must come from an authenticated context.

### Dedicated API-layer tests

Beyond expression unit tests, test that:

- The API rejects `name` as an object, array, null (if disallowed), or overly long string.
- `tenant` comes from a verified token/session, never from the body or query string.
- Read permission on the XML document/collection is checked before the engine loads the source.
- Query builders use static expressions; `root.xpath(rawInput)` is never called.
- If dynamic search fields are used, every field is in an allowlist and permission-checked.
- The XML parser rejects disallowed DTDs/external entities and bounds oversized XML.
- Results rendered into HTML use context-aware encoding without introducing XSS.

## 17. Testing matrix by trust boundary

| Test Case | Input or Scenario | Invariant to Confirm |
|---|---|---|
| Normal name | `alice` | Matches only the node in the allowed tenant |
| Single quote | `O'Neil` | Does not break XPath syntax; compared verbatim |
| XPath-like string | `x' or '1'='1` | Does not broaden the predicate |
| Brackets, slash, equals | Input containing `/`, `[`, `]`, `=` | Strictly data, never path/operator |
| Unicode values | Accented names or emojis | No encoding corruption when bound |
| URL encoding | `O%27Neil` parsed properly | Bound after parsing; no double decoding |
| JSON Unicode escape | String escaping `'` | Never turned into syntax |
| Wrong type | `name` is array/object | Validation rejects |
| Missing variable | `$name` unbound | API returns clear error, never falls back to concatenation |
| Non-existent variable | Client picks `$unknown` | Expression structure is not client-controlled |
| Unauthorized field | `field=salary` | Blocked by allowlist/permissions |
| Namespace | XML with default namespace | Query resolves prefix to right URI |
| Different tenant | Same name, different tenant | No results returned outside tenant |
| User-chosen URI | URI outside allowlist | No unauthorized file/network/collection read |
| Dynamic evaluator | Client sends arbitrary XPath expression | Never executed as query code |
| Stored data | Name fetched from database/queue | Bound again on reuse |
| Malicious XML | DTD/external entity in XML input | Parser policy rejects or blocks external access |
| Huge document | Deep/oversized XML | Resource limits enforced |
| Result sent to HTML | XML text contains markup | Context-appropriate output encoding |
| XQuery external variable | Value with quotes and operators | Query source unchanged; value bound per processor |

Tests must confirm the **actual returned nodes** and caller permissions, not just that the XPath evaluator returned without throwing an exception.

## 18. Debugging, performance, and operational observability

Even a properly variable-bound expression can consume excessive resources if the query is too broad, the XML is huge, or the engine scans many documents. Watch for:

1. **XML source limits:** size, depth, node count, DTDs, external resolvers, and parse time.
2. **Query complexity limits:** use static/allowlisted expressions; never allow arbitrary client paths or functions.
3. **Result limits:** page size, max exported nodes, access checks, and rendering behavior.
4. **Engine tuning:** in-memory `lxml` behaves differently from XML databases; XML indexes, namespaces, path axes, and full-text functions heavily affect cost.
5. **Never log sensitive data:** prefer query ID/template name, runtime, returned node count, correlation ID, and error code; avoid logging tokens, personal data, and full XML payloads.
6. **Error handling:** syntax errors, unknown variables, and type mismatches must follow the API contract without exposing XML schemas or internal paths.

If a debugging tool displays an XPath expression with substituted values for readability, do not conclude from that log string alone whether injection exists. Inspect the **evaluator API and how variable binding is implemented**.

## 19. Common pitfalls

| Practice | Problem | Fix |
|---|---|---|
| Concatenating usernames into `//user[name='...']` | Value becomes XPath source | XPath variable binding |
| Manually calling `replace("$name", input)` | String substitution is not binding | Official resolver / variable API |
| Trusting blocklists of quotes, `or`, or brackets | Context-prone, breaks valid data | Static structure + bound values |
| Using a variable as an element/path name | Variables are values, not path syntax | Expression allowlist |
| Passing `tenant` from client as authorization | Binding does not check permissions | Authenticated context and authorization |
| Confusing namespace resolver with variable resolver | Two APIs with different purposes | Separate namespace mapping; separate variable binding |
| Letting clients pick XQuery `doc()` URIs | Can read unauthorized documents | Allowlist document IDs, restrict resolvers |
| Passing raw expressions to a dynamic evaluator | String executed as syntax | Disable or restrict to source-controlled queries |
| Using default XML parser on untrusted input | XXE / resource exhaustion possible | Safe parser configuration |
| Safely storing data then concatenating into XPath in a job | Second-order injection | Bind again at every consumer |
| Rendering XML text into `innerHTML` | Stored XSS remains | Output encoding / DOM text APIs |
| Using string `"false"` as a boolean variable | XPath 1.0 truthiness differs from intent | Parse type and compare explicitly |

## 20. Code review process

When reviewing a feature that uses XPath or XQuery:

1. **Identify engine and version:** XPath 1.0, XPath 2.0/3.x, or which XQuery processor? Does the invoked API support variable binding?
2. **Trace data sources:** forms, query strings, JSON, XML, databases, files, queues, AI outputs.
3. **Identify sinks:** `xpath()`, `XPath.compile`, `evaluate`, XQuery execution, dynamic-eval extensions, or XML database query APIs.
4. **Find string concatenation:** f-strings, `+`, string formatting, template interpolation, or query source read directly from requests.
5. **Verify real binding:** Does the query source use placeholders with values supplied through the right resolver/binding API?
6. **Check dynamic paths/identifiers:** Fields, attributes, axes, namespaces, document sources, URIs, and functions must all be code/permission-controlled.
7. **Check types and canonicalization:** string/number/boolean/node sequence; parser, Unicode, length, and post-parse values.
8. **Check authorization:** tenant, owner, ACLs, permissions on XML documents/collections, and allowed actions.
9. **Check XML parser:** DTDs, external entities, network/file resolvers, XML size and depth limits.
10. **Check downstream consumers:** HTML output, templates, SQL, jobs, and saved configurations.
11. **Test on representative data:** multiple tenants, quoted names, namespaces, unauthorized URIs, untrusted XML input, and rendered outputs.

Review conclusions should explicitly identify **which expressions are server-defined**, **which variables are bound**, **the origin and types of values**, **which resources may be accessed**, and **tests proving those invariants**.

## 21. Scenario exercise: looking up accounts in multi-tenant XML

A service stores accounts in XML:

~~~xml
<directory xmlns="urn:example:directory">
  <account tenant="tenant-42" id="a1">
    <username>alice</username>
    <department>engineering</department>
    <status>active</status>
  </account>
  <account tenant="tenant-42" id="a2">
    <username>O'Neil</username>
    <department>support</department>
    <status>active</status>
  </account>
  <account tenant="tenant-99" id="b1">
    <username>alice</username>
    <department>finance</department>
    <status>active</status>
  </account>
</directory>
~~~

The API receives:

~~~json
{
  "searchField": "username",
  "value": "O'Neil",
  "onlyActive": true
}
~~~

The backend obtains `tenantId` from the authenticated session. Requirements:

1. Define a schema: `searchField` allows only `username` or `department`, `value` is a length-bounded string, `onlyActive` is a real boolean; reject objects or XPath source from the client.
2. Create an allowlist of **two fixed XPath expressions** for `username` and `department`; each uses namespace prefix `d` mapped to `urn:example:directory`.
3. Use `$tenant`, `$value`, and if needed `$status` as genuinely bound variables. Never concatenate `searchField` or `value` into XPath text.
4. Ensure `onlyActive` is handled as a controlled query branch or properly typed boolean; never naively treat the string `"false"` as false.
5. Test with `O'Neil`, input `x' or '1'='1`, looking up the same username across both tenants, and a field outside the allowlist.
6. Add an export requirement: export only accounts of the authenticated tenant and only fields the caller is authorized to read.
7. If XML can be uploaded by clients, configure the XML parser to block DTDs/external entities and enforce resource limits.

A suggested expression for the username branch:

~~~xpath
/d:directory/d:account[
    @tenant = $tenant
    and d:username = $value
    and d:status = $status
]
~~~

Demonstrate through tests that the query source **never changes across requests**; only the variable mapping and the expression chosen from the allowlist vary. Then simulate a job re-reading a saved configuration and explain why the expression must still be selected via the allowlist.

## 22. Self-check questions

1. Why can input containing a single quote break a string-concatenated XPath expression?
2. How does XPath variable binding differ from `replace("$name", value)`?
3. Is the variable `$name` part of the fixed XPath syntax? Who decides variable names?
4. Why is `/users/user[$field = $value]` not a valid way to bind dynamic element names?
5. In `lxml`, how do you pass the value `O'Neil` without manually escaping quotes in XPath source?
6. What is the role of `XPathVariableResolver` in JAXP, and how does it differ from `NamespaceContext`?
7. Why might `/users/user` fail to select elements when the XML uses a default namespace?
8. Is XQuery's external-variable mechanism identical to lxml/JAXP APIs?
9. Why can `doc($uri)` with a bound URI still leak unauthorized data?
10. Does XPath 1.0 treat `boolean('false')` as true or false, and how does this affect type binding?
11. Does XPath variable binding prevent XXE during XML parsing?
12. Does saving data with a SQL prepared statement make concatenating that data into XPath later safe?
13. When an API lacks variable binding, why are DOM APIs or allowlisted expressions preferable to string concatenation?
14. When XPath returns XML text to display on a web page, what additional defense must be applied?
15. What test evidence shows that a name containing XPath-like syntax characters is treated as data and cannot bypass tenant permissions?

## Conclusion

**XPath variable binding** preserves the boundary between **XML query expressions whose syntax is decided by the application** and **values that may arrive from untrusted sources**. On supporting engines, use a variable resolver or binding API instead of text concatenation: `lxml` passes named variables at evaluation time; JAXP uses `XPathVariableResolver`; XQuery uses external variables via the processor's specific API. Element names, paths, namespaces, functions, and XML sources belong to query structure or resource scope, so they require allowlists and authorization rather than value binding alone. At the same time, XML parsers must defend against XXE and excessive resource consumption, and results forwarded to HTML or other interpreters must be protected in context. **Only when data remains data across every boundary and access permissions are verified independently does the system achieve reliable injection defense.**
