# What Is XPath Injection? Mechanics, Impact, and Prevention

## 1. Concept of XPath injection

**XPath injection** is a type of injection vulnerability that occurs when an application takes **untrusted data** and concatenates it into the text of an **XPath** expression in a way that allows the data to become **query syntax**. When the XPath engine parses the concatenated expression, a value intended solely to match an XML node can alter the filter condition, search scope, or query result.

XPath (*XML Path Language*) is a language for selecting, traversing, and inspecting nodes in an XML document. XPath is used in XML processing, configuration systems, enterprise integration, SOAP, identity management, data validation, and XQuery/XSLT processors. It has its own operators, conditional expressions, functions, and syntax, similar in principle to how SQL has its own syntax, even though the two languages are not the same.

For example, suppose an application needs to find an account whose username is submitted by a user:

~~~xml
<users>
  <user>
    <username>alice</username>
    <role>member</role>
  </user>
  <user>
    <username>bob</username>
    <role>admin</role>
  </user>
</users>
~~~

A fixed XPath expression to find Alice might be:

~~~xpath
/users/user[username = 'alice']
~~~

However, when a developer uses string concatenation to replace `alice` with external input, a value containing characters with XPath syntactic meaning can cause the application to evaluate a **different expression** from the one originally intended.

In the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module, the overarching theme is separating **data** from **commands, queries, or executable syntax**, from SQL/NoSQL, OS commands, LDAP, XPath, templates, and XSS to prompt injection. The lesson **What Is XPath Injection?** belongs to the **XPath and XQuery** chapter and focuses on identifying XPath vulnerabilities, **variable binding**, data and authorization checks, the relationship with XQuery, and context-appropriate testing.

### Learning objectives

After this lesson, you will be able to:

1. Read basic XPath: paths, predicates, attributes, operators, and logical expressions.
2. Identify sources of untrusted data and the locations where they are concatenated into an **XPath expression**.
3. Explain why strings containing quotes or logical keywords can cause syntax errors or alter a query.
4. Choose safe mechanisms: **XPath variable binding** or expression/AST APIs with explicit contracts.
5. Distinguish **XPath injection**, **XQuery injection**, **XXE**, and XML authorization flaws.
6. Test search, authentication, tenant isolation, and error-handling behavior using dummy data.
7. Apply a code review checklist before deploying XPath functionality to production.

## 2. How does XPath work?

An XML document has a tree structure consisting of elements, attributes, text, and other node types. XPath selects nodes or computes values based on that structure.

Example:

~~~xml
<directory>
  <tenant id="a">
    <user id="101" active="true">
      <username>alice</username>
      <email>alice@example.test</email>
      <role>member</role>
    </user>
  </tenant>
  <tenant id="b">
    <user id="202" active="true">
      <username>alice</username>
      <email>alice.b@example.test</email>
      <role>admin</role>
    </user>
  </tenant>
</directory>
~~~

| XPath Expression | General Meaning |
| --- | --- |
| `/directory/tenant` | Selects `tenant` elements that are direct children of the root |
| `/directory/tenant/user` | Selects all `user` elements along the absolute path |
| `//user` | Selects `user` elements from any matching position |
| `/directory/tenant[@id='a']/user` | Selects `user` elements belonging to the `tenant` whose `id` attribute equals `a` |
| `//user[username='alice']` | Selects `user` elements whose `username` child element matches Alice |
| `//user[@active='true']` | Filters by the `active` attribute |
| `//user[role='member' and username='alice']` | Combines two conditions with AND |
| `//user[role='member' or role='admin']` | Combines conditions with OR |
| `count(//user)` | Returns the number of `user` nodes in the search context |

**Note:** The examples above follow common **XPath 1.0** interpretation. XPath 2.0/3.x introduce additional data types, operators, and capabilities. You cannot assume every engine implements the same version or the same set of extension functions; read the documentation for the specific processor in use.

### 2.1. Predicates are a common place for injection

Predicates are enclosed in square brackets `[...]` to filter nodes by condition:

~~~xpath
//user[username = 'alice' and role = 'member']
~~~

The segment `username = 'alice'` is only accurate when the application intends to compare against the value Alice. If the application concatenates input directly between quotes, the data has an opportunity to influence how the parser recognizes **literals, operators, functions, and brackets**.

### 2.2. XPath does more than string lookup

An XPath expression can:

- Access nodes and attributes via relative or absolute paths.
- Filter using logical conditions, comparisons, arithmetic, or functions.
- Return a **node set**, boolean, number, or string depending on the engine/version.
- Use namespaces, variables, and extension functions when supported by the processor.
- Be embedded inside other technologies such as XSLT, XQuery, or XPath-based routing.

Therefore, even an endpoint meant only to "look up a user" can have major consequences if the backend evaluates an uncontrolled XPath expression against a document containing sensitive information.

## 3. Data sources and trust boundaries

XPath injection can occur when an application receives:

- Usernames, email addresses, or employee IDs from login/search forms.
- HTTP query parameters that determine filter conditions or search ordering.
- XML/JSON from webhooks, imported file contents, message queues, or partner API responses.
- Values stored in a database and later used to construct an XPath expression (*second-order injection*).
- A filter expression generated by a user, a reporting system, or an LLM/agent.

The root cause lies in the application **inserting an input string into the expression source before the processor parses it**:

~~~mermaid
flowchart TD
    A["Untrusted input<br/>HTTP / file / webhook / LLM"] --> B["Parse + validate input contract"]
    B --> C{"How is the XPath built?"}
    C --> D["Concatenate input into XPath text"]
    C --> E["Fixed XPath + variable binding"]
    D --> F["XPath parser receives expression<br/>containing syntax from input"]
    E --> G["XPath parser receives fixed expression<br/>input is only a value"]
    F --> H["Evaluate against XML tree"]
    G --> H
    I["Permissions, tenant, XML scope, resource limits"] -.-> H
~~~

Ask four questions during review:

1. **Source:** Who controls the value being submitted?
2. **Transformation:** Is the value decoded, normalized, concatenated, or type-converted?
3. **Sink:** Which portion of text will `evaluate()`, `xpath()`, `XPath()`, or the XQuery processor parse as syntax?
4. **Authority:** What data does the XML tree contain, and does the processor have extension functions, file/network access, or data belonging to other tenants?

A value already stored in a database or signed by a webhook **does not automatically become a trusted XPath expression**. Source verification and query syntax control are two separate requirements.

## 4. Anti-pattern: concatenating input directly into XPath

An application might construct an expression like this:

~~~python
# UNSAFE example: used only for vulnerability identification.
def unsafe_find_user(xml_tree, raw_username):
    expression = (
        "/users/user[username = '" + raw_username + "']"
    )
    return xml_tree.xpath(expression)
~~~

Assuming `raw_username = "alice"`, the generated expression looks as expected:

~~~xpath
/users/user[username = 'alice']
~~~

However, if the value contains single quotes, brackets, or text resembling XPath operators, **the resulting XPath expression is no longer guaranteed to be a single literal comparison**. A string can cause a syntax error; in syntactically valid combinations, it can cause the logical condition to return additional unexpected nodes.

Here is an example illustrating a non-destructive boundary test value:

~~~text
Simulated input for boundary testing:
  ' or '1'='1

Security requirement:
  Treat the entire input above as a single literal username.
  If no user has that exact username, the result must be empty.
~~~

This is a simulated conditional-expression string, not an instruction to test against a live production system. You do not need to affect real data or perform unauthorized access to prove the principle.

### 4.1. Why does the vulnerability occur?

The flaw does not happen because users "enter strange characters," but because **developers build query syntax out of input**. Quotes are valid characters in many kinds of data, such as the name `O'Brien`. Having to ban all syntactically meaningful characters across all fields makes the application harder to use while still leaving it exposed in other contexts.

### 4.2. You cannot apply SQL escaping directly to XPath

SQL parameter binding and XPath variable binding share the goal of separating data from code, but **their syntax, literal grammar, and APIs differ**. SQL-style single-quote replacement, URL-encoding, or HTML-escaping input is not a general-purpose XPath defense.

In XPath 1.0, representing an arbitrary string literal containing both single and double quotes via text concatenation typically requires building a `concat(...)` expression, which is error-prone and hard to test. **Variable binding is better** because the value never needs to be represented as a fragment of expression source.

## 5. Impact of XPath injection

The actual impact depends on the XML document, the engine, and how the application uses the results:

| Consequence | When It Can Occur | Why It Matters |
| --- | --- | --- |
| **Returning the wrong result set** | The filter condition is altered | The endpoint returns unrequested records |
| **Authentication logic bypass** | The system treats a query hit as proof of login or places credential checks improperly in XPath | Identity/credential verification confusion |
| **Data exposure** | The document contains multiple users, tenants, or sensitive attributes | Results can exceed the user's scope |
| **Group/permission confusion** | XPath looks up roles or memberships and the application wrongly trusts the result | Incorrect privilege assignment |
| **Errors and information inference** | Parse errors, differing responses, or data disclosed in error messages | Can facilitate enumeration |
| **Resource exhaustion** | Overly broad expressions or searches, very large documents | Increased CPU, memory, and latency |
| **Extended impact via extensions** | Processor exposes extension functions or paths to privileged resources | Impact surface depends on processor configuration |

**Do not assume "XPath injection can always read system files or execute commands."** That capability is not an inherent property of XPath. Impacts beyond XML querying depend on additional processor features, XSLT/XQuery, extension functions, or application privileges.

### 5.1. XML authentication is a prominent risk example

A legacy application might store identities/roles in XML and build an XPath query to check username/password:

~~~python
# Anti-pattern: do not use as an authentication design.
expression = (
    "/users/user[username='" + username
    + "' and password='" + password
    + "']"
)
matched = xml_tree.xpath(expression)
is_logged_in = bool(matched)
~~~

There are **two problems**:

1. Username/password are concatenated into XPath syntax, causing injection.
2. Storing/comparing plaintext passwords in XML is itself an authentication design that must be replaced, independent of injection.

A better design uses a proven identity system, an appropriate password hashing algorithm, rate limiting, and session controls. If XML lookup is unavoidable, parameters must still be bound and identity verified, though **binding does not turn a weak authentication system into a strong one**.

## 6. Core defense: XPath variable binding

**Variable binding** allows an XPath query to keep a server-defined structure and reference **variables whose values are passed separately**. For example:

~~~xpath
/users/user[username = $username]
~~~

Here, `$username` is a **variable reference in the XPath expression**, not a raw string concatenated between quotes. The application passes the variable's value via the processor's API.

Comparison:

| Approach | Query Expression | Where Does User Data Go? |
| --- | --- | --- |
| String concatenation | `"...[username='" + input + "']"` | Enters XPath text **before** parsing |
| Variable binding | `"...[username = $username]"` | Enters as a **variable value** at evaluation time |
| Supported AST/expression API | Server-built expression node structure | Value is represented as a value node/binding |
| Character denylist | Still concatenates input after blocking some patterns | Does not guarantee separation of data from syntax |

Not every XPath library supports variable binding in the same way. You must **read the documentation for the actual engine and version**, distinguishing APIs that accept **expression source** from APIs that accept **variable values**.

### 6.1. Rules for dynamic structure

Placeholders/variables are meant for **values**; you cannot assume you can pass an element name, attribute name, namespace prefix, function, or complete XPath fragment and expect the processor to treat it as safe syntax.

For example, if a client can choose the search field: `username` or `email`, the server should maintain a mapping:

~~~python
# Server-defined expression structures; raw XPath is never accepted.
FIELD_EXPRESSIONS = {
    "username": "/directory/tenant/user[username = $value]",
    "email": "/directory/tenant/user[email = $value]",
}
~~~

If tenant filtering is required, you must also bind the tenant variable or select a **controlled XML subtree**; field mapping alone **does not solve authorization**.

A client requesting `field="//user/role"` or sending an entire `xpath_filter` must never be passed directly into expression source.

## 7. Python lxml example: fixed expressions and variables

The `lxml.etree` library supports evaluating XPath with variables. This example illustrates a **lookup** function, not a login system.

### 7.1. Preparing XML and a controlled parser

~~~python
from lxml import etree

# Simulated XML fixture; contains no real data.
xml_data = b"""
<directory>
  <tenant id="a">
    <user><username>alice</username><role>member</role></user>
    <user><username>O'Brien</username><role>member</role></user>
  </tenant>
  <tenant id="b">
    <user><username>alice</username><role>admin</role></user>
  </tenant>
</directory>
"""

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False,
)
root = etree.fromstring(xml_data, parser=parser)
~~~

These parser settings aim to reduce risk when receiving untrusted XML. **They do not replace input size/depth limits, resource management, or parser advisories for the version in use.** Even if the XML is purely server-managed data, you still need to know the exact origin and lifecycle of the document.

### 7.2. Compile XPath once, pass values separately

~~~python
from lxml import etree

# Server-defined expression. Both variables are strictly in value positions.
LOOKUP_USER = etree.XPath(
    "/directory/tenant[@id = $tenant_id]/user[username = $username]"
)

def find_user(root, authenticated_tenant_id, input_username):
    if type(authenticated_tenant_id) is not str:
        raise ValueError("Invalid tenant context")
    if type(input_username) is not str:
        raise ValueError("Expected username string")
    if not 1 <= len(input_username) <= 100:
        raise ValueError("Username out of range")

    matches = LOOKUP_USER(
        root,
        tenant_id=authenticated_tenant_id,
        username=input_username,
    )

    # A result count greater than one violates the single-user lookup contract.
    if len(matches) > 1:
        raise ValueError("Ambiguous user identity")
    return matches[0] if matches else None
~~~

**Why is this better than string concatenation?**

- The expression `/directory/tenant[@id = $tenant_id]/user[username = $username]` **never changes** based on characters in the username.
- `username` and `tenant_id` are values passed to the XPath engine via variable binding.
- The tenant constraint is inside the query; username input cannot replace or bypass that branch.
- Returning more than one entry is treated as anomalous under a single-user lookup contract.

**Important:** `authenticated_tenant_id` must come from an **authenticated, authorization-checked caller context**, not directly from a self-declared client parameter. For multiple user types with complex ACLs, resource-level authorization is still required.

### 7.3. Testing with special characters

~~~python
# A single quote in the username does not break XPath syntax.
person = find_user(root, "a", "O'Brien")
assert person is not None
assert person.findtext("username") == "O'Brien"

# A string resembling a logical expression is only a literal username.
looks_like_expression = "' or '1'='1"
assert find_user(root, "a", looks_like_expression) is None

# Same username in a different tenant is a separate entry.
person_a = find_user(root, "a", "alice")
person_b = find_user(root, "b", "alice")
assert person_a is not person_b
assert person_a.findtext("role") == "member"
assert person_b.findtext("role") == "admin"
~~~

These assertions only demonstrate the behavior of **one XPath expression and one specific XML fixture**. The application must still verify the actor's permissions on the entry and ensure no unauthorized data leaks into the API response.

### 7.4. What if dynamic queries are still required?

If the client has a `lookup_by` field with enum `username`/`email`, select between two **fixed** compiled XPath expressions:

~~~python
XPATH_BY_FIELD = {
    "username": etree.XPath(
        "/directory/tenant[@id=$tenant]/user[username=$value]"
    ),
    "email": etree.XPath(
        "/directory/tenant[@id=$tenant]/user[email=$value]"
    ),
}

def lookup_by_field(root, field, tenant_id, value):
    expression = XPATH_BY_FIELD.get(field)
    if expression is None:
        raise ValueError("Unsupported lookup field")
    if type(value) is not str or len(value) > 320:
        raise ValueError("Invalid lookup value")

    return expression(root, tenant=tenant_id, value=value)
~~~

The column/element is selected from a **server-managed mapping**, while the value remains bound. If a product requires a query DSL, parse it against a restricted grammar, enforce node count/depth limits, allowlist paths and operators, and compile via a binding-capable API rather than executing raw XPath from the client.

## 8. Java JAXP XPath: using XPathVariableResolver

In Java JAXP, `javax.xml.xpath.XPath` supports `XPathVariableResolver`. The resolver supplies values when the processor evaluates an XPath variable. The example uses an `org.w3c.dom.Document` parsed with an appropriate security configuration:

~~~java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class UserSearch {
    public static NodeList findByUsername(Document document, String username)
            throws Exception {
        if (username == null || username.length() == 0
                || username.length() > 100) {
            throw new IllegalArgumentException("Invalid username");
        }

        XPath xpath = XPathFactory.newInstance().newXPath();

        xpath.setXPathVariableResolver((QName name) -> {
            if ("requested".equals(name.getLocalPart())
                    && (name.getNamespaceURI() == null
                        || name.getNamespaceURI().isEmpty())) {
                return username;
            }
            throw new IllegalArgumentException("Unexpected XPath variable");
        });

        // The expression contains no user-supplied username text.
        XPathExpression expression =
            xpath.compile("/directory/tenant/user[username = $requested]");

        return (NodeList) expression.evaluate(
            document, XPathConstants.NODESET
        );
    }
}
~~~

This example illustrates a **variable resolver**, not a complete authorization function. Before using the results, verify tenant/ACL rules for the actor; in production Java code, manage processor/resolver lifecycle and concurrency according to the API/version. In particular, **do not share a single `XPath` instance with mutable resolver state across requests** unless the library guarantees appropriate thread safety.

### 8.1. The Java XML parser still needs separate hardening

The `Document` passed into `findByUsername` must be parsed safely. When processing untrusted XML, evaluate:

- Namespace-aware mode matching the schema and lookup logic.
- Settings disabling DTDs/external entities when not needed.
- Limits on file size, node count, depth, timeouts, and resources.
- Blocking external resource resolution when unnecessary.
- Rules for parser error handling, encoding, and conversions.

Specific configuration details differ across `DocumentBuilderFactory`, `SAXParserFactory`, StAX, and other XML libraries. **XPath variable binding does not replace XML parser hardening** and does not prevent XXE on its own.

## 9. How does XPath injection differ from XXE?

**XPath injection** and **XML External Entity (XXE)** vulnerabilities can both appear in an application that processes XML, but different trust boundaries are crossed:

| Aspect | XPath Injection | XXE / XML Parser Issues |
| --- | --- | --- |
| Entry point | Data concatenated into XPath **expression source** | Externally supplied XML containing entity/DTD constructs that the parser may process |
| Mechanism | Data becomes an XPath predicate/path/operator/function | Parser expands entities or accesses external resources depending on configuration |
| Typical impacts | Querying wrong nodes, bypassing filters, data exposure, resource consumption | Reading unintended resources, SSRF/DoS depending on parser and privileges |
| Primary defense | Variable binding; server-controlled XPath structure | Parser hardening; blocking unneeded entities/resources; resource limits |
| Are they interchangeable? | **No** | **No** |

An application can use an XXE-safe parser and still be vulnerable to XPath injection if it concatenates usernames into XPath. Conversely, properly bound XPath queries do not protect an XML parser configured to allow entities from untrusted documents.

**XSLT** is also a distinct context: stylesheets can contain XPath expressions as well as resource-access capabilities or extension functions depending on the processor. Allowing users to supply arbitrary stylesheets introduces risks beyond injecting into a single XPath expression, requiring dedicated trust policies, sandboxing, and permissions.

## 10. XPath and XQuery: similar root cause, different capabilities

**XQuery** is a language for querying and transforming XML data that can embed XPath expressions within larger expressions. XQuery includes conditional constructs, variables, functions, `for`/`let`/`where`/`return` expressions, and in some engines the ability to read documents or invoke external extensions beyond the input data.

An example XQuery expression using an external variable:

~~~xquery
declare variable $requested as xs:string external;

for $u in /directory/tenant/user
where string($u/username) = $requested
return $u
~~~

**Security key:** The application must **bind `$requested` via the XQuery processor's external-variable API**, rather than performing `replace("$requested", raw_user_input)` on the query text before compilation. External variable support, declaration syntax, and typing rules depend on the engine (e.g., Saxon, BaseX, eXist-db); check the documentation and version of the processor in use.

### 10.1. Comparing XPath and XQuery injection

| Aspect | XPath | XQuery |
| --- | --- | --- |
| Common purpose | Selecting/testing nodes in XML | Complex querying and result construction/transformation |
| Expressions prone to unsafe concatenation | Paths, predicates, functions, literals | XPath expressions, variable declarations, FLWOR, functions, modules |
| Keeping input as data | Variable binding or AST/API | External variable binding or parameterized query API |
| Dynamic structure | Paths/attributes/operators must be allowlisted | Query modules/functions/collections/URIs require even stricter control |
| Advanced impact | Depends on engine and extensions | Depends on processor, privileges, functions/modules, and extensions |

**XPath escaping** should not be treated as "a universal safe approach for all XQuery." The same string value can appear in different contexts: literal values, QNames, paths, URIs, XML constructors, or function arguments. For both languages, **prefer binding and server-controlled structure**.

### 10.2. Restricting XQuery processor privileges

If the processor can access external documents, import modules, invoke extension functions, or write resources, you should:

- Grant least privilege to the process and database.
- Restrict allowed file/network access and resources.
- Allow only reviewed modules and functions.
- Never treat query output from an AI or user as a trusted query source.
- Enforce timeouts, quotas, and auditing for resource-intensive queries.

These controls reduce blast radius if a query-construction bug occurs, but they do not replace **variable binding**.

## 11. XPath 1.0, 2.0, and engine-specific behavior

Differences between engines can turn seemingly sound filter logic into a bug:

- **XPath 1.0** uses the node-set model and type coercion rules in comparisons; comparing a node-set to a string has specific semantics.
- **XPath 2.0/3.x** have sequences, XPath/XQuery data types, operators, and newer capabilities; some expressions do not work on an XPath 1.0 engine.
- **Extension functions** and function namespaces vary by processor.
- An **XSLT processor** may pass context nodes and variable/function resolvers differently from a standalone XPath API.
- **XML namespaces** make an element with a namespace URI distinct from an unnamespaced element, even when their local names look identical.
- **Whitespace, Unicode, collation, and numeric coercion rules** can affect comparison outcomes.

Therefore, concluding "values are bound" only addresses **syntax injection**. The application must still define **query semantics** consistent with the XML schema, XPath version, identity requirements, and security policy.

### 11.1. Do not confuse string values with path names

Even if an engine supports binding a variable to the string `"email"`, an expression such as `/user/$field` does not mean every engine will evaluate that string as an element name. When dynamic field selection is needed, **mapping from an enum to fixed expressions/paths** is the most reviewable approach.

### 11.2. Namespaces must be controlled

Consider the following namespaced XML:

~~~xml
<d:directory xmlns:d="urn:example:directory">
  <d:user>
    <d:username>alice</d:username>
  </d:user>
</d:directory>
~~~

An XPath expression using the mapped prefix might be:

~~~xpath
/d:directory/d:user[d:username = $requested]
~~~

The application must configure namespace mappings in the processor, e.g., mapping `d` → `urn:example:directory`. **Do not take raw prefixes or namespace declarations from users and arbitrarily concatenate them into XPath**, unless an explicit grammar and allowlist have been defined.

### 11.3. Do not rely on error messages to mean "not found"

An expression parse error, variable resolver error, or XML parser error is completely different from a "no matching nodes" result. Do not treat every exception as a normal failed lookup and fall back to a broader query. In operations, return an appropriate generic error to the client while retaining internal error codes and safe traces for investigation.

## 12. Authentication and authorization: a matching node is not enough

When XPath is used for identity lookup, there are three independent steps:

1. **Lookup:** Find the matching entry/record from XML or a database.
2. **Authentication:** Verify that the user actually possesses the accepted credential, token, session, or identity.
3. **Authorization:** Determine which resources, tenants, and actions the user is permitted to access.

For example, the query:

~~~xpath
/directory/tenant[@id=$tenant]/user[username=$username]
~~~

may locate the right user, **but it does not prove the sender is authenticated**. If the backend trusts a result node and creates a session without verifying credentials, that is an authentication logic flaw. If the client can self-declare `tenant` without an authorization check, the query can still return another tenant's data even though `username` is bound.

### 12.1. Protecting tenant scope

A multi-tenant application might have two users named Alice. You should:

- Obtain the tenant from the **authenticated server context**.
- Constrain the readable XML nodes to the permitted subtree/collection.
- For large documents, consider separating data per tenant and enforcing authorization at the storage layer.
- Verify the **exact node ID and tenant ID**, not just the result count.
- Do not return an entire XML subtree if the API only needs a few fields.
- Enforce permissions at the endpoint/service layer; do not rely on the frontend merely hiding buttons.

### 12.2. AND/OR and parentheses can still create authorization bugs

Suppose an expression combines multiple conditions in a predicate; if a developer places an `or` branch capable of bypassing the tenant constraint, the query can return out-of-scope data **without any injection**, because the syntax itself was written incorrectly in server code.

Like other query languages, **parameter binding prevents input from altering the expression source**, not from flaws in how the expression source encodes authorization rules.

## 13. Dynamic XPath: when is it needed and how should it be designed?

Some screens ask for "advanced XML filtering." Letting users submit raw XPath may seem easy to implement, but it dramatically expands the attack surface:

~~~json
{
  "xpath": "//user[role='admin']"
}
~~~

If the system evaluates this field directly on a document containing non-public data, the user has been granted the ability to construct queries in a full-featured query language. **That is not necessarily injection if the product intentionally offers an XPath editor**, but it is a **query-permission design** that demands strict sandboxing and data boundaries. A typical endpoint should never do this.

### 13.1. Build a restricted DSL instead of accepting raw XPath

Instead of accepting an XPath string:

~~~json
{
  "field": "username",
  "operation": "equals",
  "value": "alice"
}
~~~

The server can:

1. Allowlist fields such as `username`/`email` mapped to fixed XPath expressions.
2. Allowlist operations like `equals`, or restrict `contains` if supported by the product.
3. Validate `value` against a type/length and encoding contract.
4. Bind `value` through the variable API.
5. Limit the number of conditions, depth, and allowed target node set.
6. Enforce tenant/ACL checks independently and cap the result count.
7. Record audit metadata when unusual queries occur.

When a multi-branch expression tree is required, use the engine's official AST/expression API if available, rather than writing a custom string parser or matching XPath fragments with regex.

### 13.2. Denylists are insufficient

Blocking quotes, brackets, or the keyword `or` can cause false positives on legitimate usernames and fails to protect other paths such as axes, functions, or re-decoded values. **Never use a denylist in place of variable binding and query structure controls.**

## 14. Canonicalization and data crossing multiple layers

Input may undergo URL decoding, JSON parsing, Unicode normalization, XML parsing, and other transformations before reaching the XPath engine. If the validator and the sink observe **two different representations**, the program can make an incorrect security decision.

Check the following:

- Is input decoded **intentionally once** according to the input protocol?
- Is there any implicit extra decoding step after validation?
- Are JSON fields strictly strings, rejecting unexpected objects/arrays?
- Is Unicode/case normalization aligned with the **actual identifier rules**?
- Are comparison values preserved unchanged after parsing and prior to binding?
- Does the XML parser alter whitespace/entity/namespace semantics in a way that changes results unexpectedly?
- Is a value previously escaped for XML output being mistakenly treated as "safe for XPath concatenation"?

**There is no "sanitize once, use everywhere."** XPath variable binding protects data at the XPath sink; when results are later passed into SQL, HTML, shell, LDAP, or an agent prompt, each new sink requires its own corresponding protection.

## 15. Invariant-driven XPath injection testing

For XPath injection, a test must do more than check that "bad input is blocked." It must verify that **data stays data, the result set is exact, and no authorization boundary is bypassed**.

| Scenario | Input / Condition | Expected Result |
| --- | --- | --- |
| Normal lookup | `alice` | Returns only the authorized record |
| Contains single quote | `O'Brien` | No parse error; exact literal comparison |
| Contains double quote | `Anh "B"` | Grammar unchanged; finds exact match if present |
| Expression-like text | `' or '1'='1` | Treated as a string literal, does not broaden results |
| Brackets and slashes | Value containing `[`, `]`, `/` | Does not alter XPath path/predicate |
| Unicode | Vietnamese names or combining characters | Handled per schema and canonicalization policy |
| Empty input | `""` | Rejected or looked up per explicit contract |
| Wrong type | Object/array instead of string | Validator rejects before XPath |
| Multiple results | Two entries with the same username in scope | Ambiguity rejected, does not pick first node silently |
| Cross-tenant | Same username in two tenants | Never returns records outside the tenant |
| Dynamic field | Field outside allowlist | Field is never converted into raw XPath |
| Untrusted XML | DTD/entity or oversized document | Parser policy and resource limits enforced |
| Wrong namespace | XML with a different namespace | Does not fall back to a broad query just to find something |
| Extension function | Processor supports extensions | Input cannot trigger unauthorized calls |
| Error handling | XPath parse/evaluate failure | No sensitive data leakage or logic bypass |
| Second-order | Value from DB/webhook queried later | Still bound at the new XPath sink |
| Performance | Repeated queries, large documents | Rate/time/memory limits enforced |

### 15.1. Unit tests with fixed expression, varying values

For the `find_user` function in Section 7, several key assertions apply:

~~~python
# All calls use the same compiled XPath object.
assert find_user(root, "a", "alice") is not None
assert find_user(root, "a", "O'Brien") is not None
assert find_user(root, "a", "' or '1'='1") is None

# Tenant cannot be broadened via username input.
assert find_user(root, "c", "alice") is None

# Inputs violating the type contract are rejected before XPath.
try:
    find_user(root, "a", ["alice"])
except ValueError:
    pass
else:
    raise AssertionError("Unexpected input type accepted")
~~~

This test illustrates the **boundary**; it does not verify the entire XML parser configuration or authentication application. For production, testing must exercise the real engine, XML schema, namespaces, roles, and policies in an isolated environment.

### 15.2. Integration tests with real XML or an XML database service

Recommended workflow:

1. Create a dedicated XML fixture with at least two tenants and dummy data.
2. Initialize the parser with production-like settings, disabling unneeded features.
3. Call the application API with inputs containing quotes, expression-like text, and Unicode.
4. Assert **node IDs/tenants**, not just node counts.
5. Verify no unauthorized fields are serialized into the response.
6. Exercise permitted dynamic filter branches and prove the structure comes solely from server mappings.
7. Enforce size/rate limits and verify timeout/error handling.
8. Verify logs do not print secrets, sensitive XML, or detailed exceptions to clients.

A test returning HTTP 200 or XPath evaluating "without throwing an exception" **does not prove the absence of injection**. You must assert the exact result set and authorization invariants.

## 16. Case study: XML employee profile lookup endpoint

Suppose a legacy integration system stores employee profiles in XML and exposes an endpoint:

~~~text
GET /api/employees?username=<input>
~~~

### 16.1. Initial design

~~~python
def employee_lookup_bad(tree, username):
    xpath_expression = (
        "//employee[username='" + username + "']"
    )
    return tree.xpath(xpath_expression)[0]
~~~

Potential issues:

- `username` is concatenated into the XPath expression, creating an injection point.
- `//employee` searches anywhere in the document without tenant restriction.
- Indexing `[0]` fails to handle **zero or multiple matches** and skips record-level authorization.
- Exceptions from the XPath parser or list indexing can expose internal structure.
- If the XML contains sensitive attributes, returning the whole node can exceed the response contract.

### 16.2. Improved design

~~~python
from lxml import etree

EMPLOYEE_QUERY = etree.XPath(
    "/directory/tenant[@id=$tenant]/employee[username=$username]"
)

def employee_lookup(root, actor, raw_username):
    if type(raw_username) is not str:
        raise ValueError("Invalid username")
    if not 1 <= len(raw_username) <= 100:
        raise ValueError("Invalid username length")

    # Assumes an application helper verifies the actor's tenant.
    tenant = authorized_tenant_for_actor(actor)

    found = EMPLOYEE_QUERY(
        root,
        tenant=tenant,
        username=raw_username,
    )
    if len(found) != 1:
        return None

    employee = found[0]
    authorize_read_employee(actor, employee)
    return serialize_public_employee_fields(employee)
~~~

**The three helper functions** `authorized_tenant_for_actor`, `authorize_read_employee`, and `serialize_public_employee_fields` are **business-integration pseudocode**, not `lxml` APIs. They explicitly represent the controls that variable binding cannot provide on its own.

### 16.3. Testing expectations

- Usernames with quotes are treated strictly as values and do not alter query grammar.
- Alice in tenant A is never confused with Alice in tenant B.
- When multiple employees share a username within scope, the API handles ambiguity per contract.
- Callers cannot view profiles outside their permissions even when they know the username.
- Responses do not include sensitive attributes or entire XML trees unnecessarily.
- Parser/evaluator errors never fall back to an unconstrained `//employee` query.

## 17. Relationship to SQL/NoSQL, LDAP, template, and prompt injection

Although each technology has its own syntax, the shared risk is **allowing untrusted data to control an interpreter**.

| Context | Common Mistake | Primary Defense |
| --- | --- | --- |
| SQL | Concatenating input into query text | Prepared statements / parameter binding; identifier allowlists |
| NoSQL | Accepting raw filter/operator objects from clients | Server-controlled query structure, schema validation |
| LDAP | Concatenating input into LDAP filters or DNs | Filter-value escaping / binding API; context-appropriate DN builders |
| XPath | Concatenating input into XPath predicates/paths | **XPath variables** and expression allowlists |
| XQuery | Concatenating input into query modules/expressions | External variables, query policies, and processor privileges |
| OS command | Concatenating input into shell commands | Argument arrays; avoid invoking a shell when unnecessary |
| Template/XSS | Data becoming template source or HTML/JS | Trusted templates, context-specific output encoding |
| Prompt injection | External text becoming AI agent instructions | Tool authorization, provenance, server-side permission checks |

Data returned by XPath can still contain HTML, text masquerading as AI instructions, or strings hazardous to SQL if subsequently concatenated into those sinks. A "safe" mechanism is only meaningful **within the context it is designed to protect**.

## 18. Common misconceptions

**"Once XML is parsed validly, XPath cannot be injected."** False. The XML parser reads the source data, whereas the XPath expression is a separate language. An expression can still be assembled from untrusted input.

**"XML-entity or HTML encoding makes it safe to concatenate into XPath."** False. XML/HTML escaping has no contract protecting XPath expression grammar. Prefer variable binding.

**"XPath only reads data, so it has no impact."** A query can still expose sensitive data, bypass authorization logic, overload resources, or undermine authentication. Processors with extensions can introduce further attack surface.

**"Blocking single quotes is enough."** Denylists fail to cover the full grammar, type coercion, dynamic paths, and engine versions, while breaking valid data.

**"An XPath query compiling successfully means it is safe."** Compilation only confirms syntactic validity; it does not prove input failed to influence the expression or that search permissions are correct.

**"XPath variables can replace any node name or operator."** Variables are generally **values**, not path names or operators. Use server-controlled mappings for structural elements.

**"Variable binding also solves XXE."** No. XXE is an XML parser entity/resource-handling issue requiring independent parser hardening.

**"Binding username prevents users from reading other tenants."** Binding only preserves query grammar; tenant/ACL rules must be independently verified and enforced.

**"Data fetched from a database or AI is trusted enough to become XPath."** No. At the XPath sink, external data must still be treated as a value, never as expression source.

## 19. Code review checklist for an XPath feature

1. **Source:** Does the value originate from HTTP, XML, webhooks, stored DB records, or an LLM?
2. **Sink:** Does the code invoke `evaluate`, `xpath`, `XPath`, an XQuery processor, or a library using XPath internally?
3. **Expression source:** Is string concatenation or interpolation used prior to compilation/evaluation?
4. **Variable binding:** Are literal values passed via the processor's version-appropriate variable API?
5. **Dynamic structure:** Do elements/attributes/paths/functions come from a server-controlled allowlist or AST?
6. **Input contract:** Are type, length, Unicode, null/empty values, and encoding explicitly specified?
7. **Parser safety:** Are unneeded DTDs/external entities/resource access restricted in the XML parser?
8. **Namespaces:** Are URIs/prefixes properly configured, avoiding tree-wide wildcard fallbacks?
9. **Identity/authorization:** Are tenant, ACL, group/role, and identity verified independently?
10. **Return semantics:** Are 0, 1, and multiple results handled properly, without confusing node-set/boolean/string types?
11. **Error handling:** Do parse/evaluation errors leak details or widen the query on fallback?
12. **Least privilege:** Are file/network/extension/collection privileges restricted on the processor/XML DB?
13. **Resource limits:** Are XML size, depth, result count, timeouts, and request rates bounded?
14. **Testing:** Are quotes, Unicode, expression-like text, dynamic fields, cross-tenant, error, and second-order cases covered?
15. **Downstream sinks:** Is XML data passed to HTML/SQL/shell/agents protected according to each new context?

## 20. Self-check exercises

### Exercise 1 — Identifying the injection point

~~~python
expr = "/users/user[email='" + request_email + "']"
result = xml_tree.xpath(expr)
~~~

**Task:** Identify the trust boundary, explain why an email containing quotes can alter the expression, and rewrite it using variable binding for your engine.

### Exercise 2 — XML parser and XPath

An application disables external entity resolution when parsing XML, yet still builds XPath via string concatenation with `username`.

**Question:** Has XPath injection been prevented? Why are XML parser hardening and XPath variable binding two distinct controls?

### Exercise 3 — Querying by user-selected field

An API receives `{"field":"username","value":"alice"}` and allows `username` or `email`. Design a fixed-expression mapping without concatenating raw `field` into XPath, and explain why parameter/value binding cannot substitute element names.

### Exercise 4 — Tenant and permissions

An XML document has two tenants both containing a user named Alice. A query uses variable binding properly, yet searches `//user[username=$name]`.

**Question:** Is this query fully secure? What additional condition is needed so an actor only sees authorized records?

### Exercise 5 — XQuery

An engineering team uses XQuery to generate XML reports and receives filter values from an API. They build the query using string replacement inside the `where` clause.

**Task:** Outline a remediation using **external variable binding**, allowlisting dynamic structural components, and restricting XQuery processor privileges.

## 21. Summary

**XPath injection is the flaw of turning external data into the syntax of an XPath expression**, typically by concatenating raw input into a predicate or path before the XPath parser runs. The vulnerability can alter the result set, trigger errors, expose data, or undermine authentication/authorization logic; concrete consequences depend on the engine, XML document, and application privileges.

The central defense is **using server-controlled expressions and passing input strictly as values via XPath variable binding**, paired with contract validation, allowlisting dynamic structure, restricting XML/tenant scope, and testing actual outputs. In addition, you must harden XML parsers separately against XXE/entity issues, restrict XPath/XQuery processor privileges and resources, verify identity/ACLs, and protect all downstream sinks.

When designing or reviewing code, always ask: **"Is the user's value being treated as data for comparison, or is it being assembled into part of the query language?"** Answering that question accurately is the foundation of XPath injection prevention.
