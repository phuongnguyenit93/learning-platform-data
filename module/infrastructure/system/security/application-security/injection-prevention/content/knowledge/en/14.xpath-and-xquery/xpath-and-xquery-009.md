# XPath Error Response: Safe Error Handling When Querying XML with XPath and XQuery

> **Chapter:** XPath and XQuery  
> **Lesson:** XPath error response  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — studying injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax. Scope covers SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defense.

## Learning objectives

After this lesson, learners will be able to:

1. Distinguish **XPath syntax/compilation errors**, **expression evaluation errors**, **no-match results**, and **authorization failures**.
2. Explain why overly detailed XPath/XQuery error messages allow inferring **query structure, XML layout, namespaces, or system behavior**.
3. Recognize **error-based XPath injection** and separate ordinary application bugs from true injection evidence.
4. Design API error responses that are **consistent, minimal, and free of query/data leaks**, while retaining enough detail for internal operations.
5. Use **bound XPath/XQuery variables** or structured query APIs instead of concatenating user text into expressions.
6. Build tests covering special inputs, parser errors, runtime errors, empty results, timeouts, authorization, and resource limits.

## 1. What is an XPath error response?

**XPath** is a language for selecting and evaluating nodes/values in XML structures. **XQuery** is a broader XML query and transformation language that commonly embeds XPath expressions within its syntax. These languages are handled by parsers and evaluators according to each library's version and capabilities.

Example of an XPath expression looking up a user whose username is `alice`:

```xpath
/directory/user[username = 'alice']
```

When a program executes such an expression, several outcomes can occur:

- **Success, with results:** the XPath is valid and locates matching nodes.
- **Success, no match:** the XPath is valid, yet matches zero nodes.
- **Syntax or namespace-resolution error:** the expression violates grammar or namespace declarations.
- **Evaluation error:** type mismatch, missing context, function failure, resource error, or runtime exception depending on the XPath/XQuery engine.
- **Application/authorization failure:** the user is not permitted to read the queried document, region, or object.
- **Operational failure:** timeout, corrupted XML, unavailable document service, or resource limit exceeded.

**XPath error response** refers to how the XML engine layer, application layer, and HTTP/API layer **represent, classify, and return these outcomes**. It is a security topic because an exception from the parser or evaluator can contain the query expression, XML paths, node names, functions, stack traces, or implementation details that clients have no need to see.

Not every XPath error indicates injection. Yet whenever input controls **syntax parsed by the engine**, error details can act as a **feedback channel** helping an adversary understand the query and refine inputs.

## 2. From data source to error response: trust boundaries

```text
HTTP input / file / DB / queue / external XML
                       |
                       v
               Controller / service
                       |
             +---------+----------+
             |                    |
             v                    v
       Concatenate input     Fixed query +
       into XPath/XQuery     bind value variables
             |                    |
             v                    v
          XPath parser         XPath parser
             |                    |
             +---------+----------+
                       |
                       v
              XPath/XQuery evaluator
                       |
          +------------+-------------+
          |            |             |
          v            v             v
       Matches      No match    Exception/error
          |            |             |
          +------------+-------------+
                       |
                       v
                 API response
          - Leaks expression?
          - Leaks stack trace?
          - Creates error oracle?
          - Preserves access checks?
```

Three boundaries must be protected independently:

1. **Input → query language:** data must never become out-of-contract XPath/XQuery code.
2. **Engine exception → public response:** client-facing messages must not expose unnecessary internal details.
3. **Query results → authorized resources:** a valid query returning matches does not prove the caller is allowed to view that data.

Hiding error messages addresses only part of the second boundary; **it does not fix injection at the first boundary**. Likewise, binding XPath variables does not replace authorization at the third boundary.

## 3. How XPath injection leads to errors and anomalous responses

Consider an API looking up users in XML via Python and `lxml`:

```xml
<directory>
  <user>
    <username>alice</username>
    <role>reader</role>
  </user>
  <user>
    <username>bob</username>
    <role>editor</role>
  </user>
</directory>
```

Risky implementation:

```python
def find_user_unsafe(tree, username):
    expression = (
        "/directory/user[username = '" + username + "']"
    )
    return tree.xpath(expression)
```

With input `alice`, the expression becomes:

```xpath
/directory/user[username = 'alice']
```

Yet this uses **direct string concatenation**. If the input contains quotes or other XPath constructs, the query can:

- **Become syntactically invalid** and throw an exception.
- **Remain valid while changing the condition's meaning**.
- **Evaluate an expression unintended** by the API author.

As a bounded educational illustration on sample data, if input contains:

```text
' or '1'='1
```

then the concatenated expression becomes:

```xpath
/directory/user[username = '' or '1'='1']
```

The condition after `or` evaluates to true, so in a typical XPath 1.0 evaluator the predicate can match every `user` instead of only the requested one. This illustrates **altering expression semantics** without necessarily triggering a parser error.

Conversely, a value containing an unmatched quote can break expression syntax. If the application returns the exception message verbatim, the caller gains insight into how input was embedded into the query.

**Conclusion:** parser errors or anomalous results can signal an injectable sink; **the root defense** remains keeping data out of expression syntax. Never rely solely on terse error messages to conclude an endpoint is safe.

## 4. What is error-based XPath injection?

**Error-based XPath injection** describes leveraging **differences in error messages or failure responses** to infer query syntax, XML structure, or evaluator behavior. It parallels error channels in SQL injection, though grammar and capabilities differ.

An overly verbose response can disclose:

- **The complete XPath/XQuery expression** built by the application.
- **Element/attribute names**, namespace prefixes, paths, and document/collection names.
- **Unsupported function types or engine versions**, revealing the underlying implementation.
- **Character error offsets** and the token stream the parser was reading.
- **Stack traces**, class/library names, and application server file paths.
- **Messages distinguishing existing vs. non-existing data**, if the application throws different errors depending on results.

However, not every engine provides functions that raise data-bearing errors, and **an exception does not automatically dump XML content**. Always assess **actual response content**, data flows, and access privileges.

### 4.1. Error oracles vs. boolean oracles

An *error oracle* is an observable channel indicating whether a query hit a particular error class. It can exist even if the API never prints parser text verbatim, for example:

- Valid queries return `200`, while syntax errors return `500`.
- Two error categories return distinct status codes, bodies, or response lengths.
- One error branch performs a different redirect or logging side effect that is externally observable.

A *boolean oracle* relies simply on **presence vs. absence of results**; a *timing oracle* relies on differences in processing latency. **Hiding stack traces does not eliminate inference channels** if query construction still lets data alter syntax or predicates.

## 5. Classifying errors to prevent mishandling

An XML pipeline should classify errors **at the right layer** instead of catching every exception and returning one uncontrolled message.

| Scenario | Example | Meaning | Recommended Handling |
|---|---|---|---|
| **Input validation error** | Username exceeds length, wrong type | Request violates API contract | `400` with brief contract error message |
| **XPath syntax/static error** | Mismatched brackets; undeclared namespace in expression | Invalid query or configuration | For server-defined queries: internal error; never leak expression |
| **XPath dynamic/evaluation error** | Type error or runtime context error | Evaluator runtime failure | Log safely, handle as internal error |
| **XML parse error** | Input XML document is not well-formed | Invalid document payload | Separate import/document errors; do not conflate with injection |
| **No match** | Valid XPath matching zero users | Normal business outcome | Empty result / `404` / `401` per use case |
| **Authorization failure** | User lacks access to document/tenant | Insufficient permissions | `403` or non-disclosing response hiding existence |
| **Timeout / resource limit** | Query runs too long, document too large | Load or quota violation | Fail cleanly without unbounded retries |
| **Engine/dependency failure** | XML DB unavailable | Operational outage | Generic error response; correlation ID for investigation |

The HTTP status codes above are **design suggestions**, not a fixed standard for XPath. APIs need consistent feature-level contracts. On a login screen, for instance, return the same generic authentication failure whether the username is missing or the password is wrong, avoiding user enumeration.

If an XPath expression is a **server-controlled constant**, an `XPathSyntaxError` triggered by an apostrophe in a username indicates the query is being built improperly. Never treat it as "invalid user input, ask the user to remove quotes" while leaving string concatenation in place.

## 6. Static errors, dynamic errors, and XPath/XQuery versions

Do not assume every XML engine shares the same functions and syntax.

- **XPath 1.0:** node-set, string, number, and boolean expressions with specific type coercion rules.
- **XPath 2.0/3.x:** expanded type system and expressions, with a richer set of static and dynamic errors.
- **XQuery:** adds variable bindings, FLWOR, modules, and XML querying capabilities; collection/document access varies by engine.
- **Engine specifics:** extension functions, namespaces, collations, document lookups, and resource capabilities differ across processors.

In the XPath/XQuery 2.0+ ecosystem, certain error codes are standardized, for example:

| Example Error Code | Common Meaning | Caution |
|---|---|---|
| `XPST0003` | Static syntax error | Does not automatically mean injection; may be a bug in query code |
| `XPTY0004` | Type error in evaluation context | May stem from incompatible data or expression types |
| `XPDY0002` | Dynamic context / context item missing | Depends on expression and processor |
| Vendor-specific codes | Engine, function, document-access, or timeout errors | Never expose raw codes and diagnostics to default clients |

Exact code names and raise timing vary across engines and versions. **Never use error codes as an authentication mechanism** or assume identical codes imply the same root cause across libraries.

The value of classification is helping **operators debug** and **tests verify error paths** while keeping public responses minimal.

## 7. Unsafe response pattern: leaking expressions and file paths

An error handler like the following readily leaks sensitive details:

```python
try:
    nodes = tree.xpath(expression)
except Exception as exc:
    return {
        "error": str(exc),
        "xpath": expression,
        "xml_path": "/opt/app/private/users.xml",
        "internal_hint": "Check predicate near username"
    }, 500
```

Problems:

1. `str(exc)` can expose parser or engine internals.
2. `expression` reveals the query, XML structure, fields, and potentially literals holding user data.
3. `xml_path` leaks internal filesystem layout.
4. Hints pointing near the predicate make it easier to infer how the query was assembled.
5. `except Exception` fails to separate programming bugs, parser errors, IO errors, and permission errors.
6. If clients influence `expression`, echoing it verbatim into logs or HTML responses can trigger **log injection or XSS at downstream sinks**.

This is **information disclosure via error responses**. Even without XPath injection, it exposes internal architecture unnecessarily.

## 8. Safer API responses: consistent messages and correlation IDs

Example generic response for an internal XPath error:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/json
Cache-Control: no-store

{
  "error": {
    "code": "INTERNAL_QUERY_ERROR",
    "message": "Unable to complete request.",
    "requestId": "srv-opaque-8f31"
  }
}
```

Here, `requestId` is an illustrative **server-generated** identifier allowing operators to correlate internal logs; never trust free-form client input as a correlation ID or log it unescaped.

For **contract-violating input**, return:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "error": {
    "code": "INVALID_SEARCH_INPUT",
    "message": "Search value format is invalid."
  }
}
```

In public responses, avoid returning:

- Raw XPath/XQuery expressions or server-generated filters.
- Filenames, filesystem paths, XPath library classes, or stack traces.
- XML nodes, attributes, document URIs, or parser diagnostics containing sensitive data.
- Detailed diagnostics revealing which predicate branch passed or failed when the caller lacks permission to know.
- Passwords/tokens, XML contents, or verbatim input strings unnecessarily.

**Principle:** responses communicate what happened at the **API contract level**, while engine diagnostics remain in permission-restricted operational channels.

## 9. Root defense: bind XPath variables instead of concatenating literals

Hiding errors is necessary yet insufficient. When an API accepts a username, the best defense is a **fixed XPath expression** with **username bound as a value**.

### 9.1. Python lxml: XPath variables

```python
from lxml import etree

def find_user(tree: etree._ElementTree, username: str):
    if not isinstance(username, str):
        raise ValueError("Username must be a string")
    if not (1 <= len(username) <= 80):
        raise ValueError("Invalid username length")

    expression = "/directory/user[username = $wanted]"

    return tree.xpath(
        expression,
        wanted=username
    )
```

In `lxml`, `$wanted` is passed via a keyword argument rather than inserted between quotes in XPath source. Values like `"a'b"` or `"a*b"` remain **a single comparison string** and never introduce extra tokens into the expression.

If the same XPath runs repeatedly, **compile the fixed expression**:

```python
from lxml import etree

FIND_USER = etree.XPath("/directory/user[username = $wanted]")

def find_user_compiled(tree, username):
    if not isinstance(username, str) or not (1 <= len(username) <= 80):
        raise ValueError("Invalid username")
    return FIND_USER(tree, wanted=username)
```

Verify thread-safety and tree/compiled-object lifetimes in your engine's documentation. The core safeguard is that **the application defines the expression source**, while `username` is bound at evaluation time.

### 9.2. Why not quote manually?

Code like the following lacks the security properties of binding:

```python
expression = (
    "/directory/user[username = '" + username + "']"
)
```

XPath 1.0 lacks string literal escaping rules shared across other languages. While some libraries offer safe XPath literal builders (e.g., using `concat(...)` when strings contain both quote types), they are easy to misuse across contexts.

**Prefer variable binding** whenever the engine supports it. Only use a verified literal builder if dynamic expression generation is unavoidable, and test against your exact XPath/query processor version—never substitute custom `replace("'", ...)` calls.

## 10. Java JAXP: XPathVariableResolver

Java JAXP provides `XPathVariableResolver` to map XPath variable names to program-supplied values. While not a SQL prepared statement, it achieves the goal of **keeping user data out of XPath source**.

Simple example assuming `Document` was parsed with a safely configured XML parser from an authorized source:

```java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class DirectoryXPath {
    public static NodeList findUsers(
            Document document, String username) throws Exception {

        if (username == null || username.isEmpty() ||
            username.length() > 80) {
            throw new IllegalArgumentException("Invalid username");
        }

        XPath xpath = XPathFactory.newInstance().newXPath();
        QName expected = new QName("wanted");
        xpath.setXPathVariableResolver(name -> {
            if (!expected.equals(name)) {
                throw new IllegalArgumentException("Unknown XPath variable");
            }
            return username;
        });

        XPathExpression expr = xpath.compile(
            "/directory/user[username = $wanted]"
        );

        return (NodeList) expr.evaluate(
            document,
            XPathConstants.NODESET
        );
    }
}
```

Key characteristics:

1. `expr` has a fixed structure; `username` is never concatenated into text.
2. `$wanted` is supplied as a **value** by the resolver at evaluation time.
3. Overlong or null values are rejected by contract; quotes in `username` never trigger XPath syntax errors.
4. If the XPath engine lacks support for a feature or return type, fail closed and log safely.
5. Never share `XPath` and mutable resolvers carelessly across requests with different usernames; avoid shared-state race conditions. The example creates per-call instances.
6. The code assumes the XML `Document` is authorized for search; XML parsing and document permissions still require separate handling.

In JAXP, failures surface as `XPathExpressionException` or provider-related exceptions. Never print `exception.getMessage()` verbatim into HTTP responses.

## 11. XQuery: external variables instead of string insertion

An XQuery engine supporting declarations and **external-variable binding** keeps the query fixed:

```xquery
declare variable $wanted external;

for $u in /directory/user
where $u/username = $wanted
return $u
```

The application passes `wanted` using the **specific processor's** binding API. This API differs across Saxon, BaseX, eXist-db, XML database drivers, and other engines; no single Java/Python call applies universally.

Avoid building queries like:

```text
"for $u in /directory/user where $u/username = '"
    + input +
"' return $u"
```

Alongside binding, also control:

- Which documents/collections the caller is authorized to access.
- URI resolvers, extension functions, and file/network access depending on the engine.
- Namespaces, module imports, allowed functions, and execution limits.
- Whether update extensions exist and whether data-modification privileges are properly restricted.
- When engines support dynamic string evaluation: **never accept arbitrary code/query strings from clients** when the product only needs a filter.

**Binding values** preserves the syntax boundary, yet does not automatically restrict engine privileges or context data.

## 12. When an API needs dynamic XPath, use structural allowlists

Some products let users choose a search field, such as `username` or `department`. There is no need to accept **raw XPath expressions**.

The contract can be:

```json
{
  "field": "department",
  "value": "engineering"
}
```

The server maps `field` to a **fixed** XPath expression:

```python
from lxml import etree

ALLOWED_EXPRESSIONS = {
    "username": etree.XPath(
        "/directory/user[username = $wanted]"
    ),
    "department": etree.XPath(
        "/directory/user[department = $wanted]"
    ),
}

def search_users(tree, field, value):
    if type(field) is not str or field not in ALLOWED_EXPRESSIONS:
        raise ValueError("Unsupported search field")

    if not isinstance(value, str) or not (1 <= len(value) <= 80):
        raise ValueError("Invalid search value")

    return ALLOWED_EXPRESSIONS[field](tree, wanted=value)
```

Only server-defined expressions execute. Disallowed fields (such as `passwordHash` or `internalNote`) never become XPath syntax even if those XML elements exist.

When more complex conditions are needed, design a **bounded DSL/AST** restricting fields, operators, AND/OR combinations, node counts, and depth, then compile it via a query builder or expression templates with bound values. Never pass client `req.body.xpath` or `queryExpression` straight to an evaluator merely because an XML parser "parsed cleanly."

## 13. Do not conflate validation errors with XPath engine errors

A frequent operational mistake is turning every exception into **HTTP 400** with the raw message, causing requests that break expression syntax to be misclassified as "user entered invalid input."

Proper classification:

**Input validation (client error):**

- Wrong type, missing required field, length out of bounds.
- Field, operator, or search mode outside allowed enums.
- Data violating the published business schema.

**XPath engine error (server error when queries are server-controlled):**

- Syntax error in a developer-authored expression.
- Missing namespace prefix in resolver due to misconfiguration or refactoring.
- Expression calling a function unsupported by the processor.
- Misconfigured dynamic context or variable resolver.
- Engine failure evaluating an expression due to anomalous internal data/resources.

When input is strictly a string variable, receiving `O'Reilly` or brackets should never cause a **syntax error** in the expression. If that happens, fix how the query is constructed rather than telling users to change their data.

**No matches** is a third distinct outcome; it is a normal search result, not a syntax error or service failure.

## 14. Python example: centralized error handling without internal leakage

Example using `lxml` with a hypothetical HTTP handler. `ClientInputError` and `ServiceQueryError` are custom application exceptions.

```python
import logging
from lxml import etree

logger = logging.getLogger(__name__)

class ClientInputError(Exception):
    pass

class ServiceQueryError(Exception):
    pass

FIND_USER = etree.XPath("/directory/user[username = $wanted]")

def query_users(tree, username: str, request_id: str):
    if not isinstance(username, str) or not (1 <= len(username) <= 80):
        raise ClientInputError("Invalid username")

    try:
        return FIND_USER(tree, wanted=username)
    except (etree.XPathError, ValueError, TypeError) as exc:
        # Never log raw expressions, usernames, or raw exception messages.
        logger.error(
            "xpath_query_failed request_id=%s exception_type=%s",
            request_id,
            type(exc).__name__
        )
        raise ServiceQueryError("Internal query failure") from None

def endpoint_search(tree, payload, request_id):
    try:
        username = payload.get("username")
        nodes = query_users(tree, username, request_id)
        return {"count": len(nodes)}, 200
    except ClientInputError:
        return {
            "error": {"code": "INVALID_SEARCH_INPUT"}
        }, 400
    except ServiceQueryError:
        return {
            "error": {
                "code": "INTERNAL_QUERY_ERROR",
                "requestId": request_id
            }
        }, 500
```

In this example:

- `request_id` must be server-generated/controlled; `payload` must already be validated as an object before calling `payload.get`.
- The query expression is fixed; input is a variable.
- On engine failure, clients never see `exc` or `FIND_USER.path`.
- Logs record only the exception class and request ID; deeper debugging channels must enforce access control, retention, and masking.
- This snippet omits real-framework authentication, authorization, response schemas, and timeouts.

**Caution:** `ValueError` can arise from multiple code paths; production code should catch narrow exceptions right at the engine boundary and never swallow unexpected errors. Sensitive data can also surface in tracebacks or debug collectors, so govern error-monitoring tools carefully.

## 15. XML parser errors differ from XPath errors

Sometimes an application receives an **XML document** externally and queries it with XPath. That involves **two distinct parsers**:

```text
XML bytes
   |
   v
XML parser (document structure / entities / DTD)
   |
   v
DOM / XML tree
   |
   v
XPath parser (expression)
   |
   v
XPath evaluator (tree + variables)
```

- **XML parse error:** non-well-formed XML, invalid encoding/DTD/entities, oversized document.
- **XPath expression error:** malformed XPath query string or misconfigured namespace/context.
- **No match:** valid expression finding zero nodes.

Never return raw error messages from either parser to clients when they contain internal paths or sensitive data snippets.

### 15.1. Safe XML parser configuration for untrusted input

In `lxml`, construct a parser restricting entities, network, and DTDs:

```python
from lxml import etree

parser = etree.XMLParser(
    resolve_entities=False,
    no_network=True,
    load_dtd=False,
    huge_tree=False
)

# Example; enforce byte size limits prior to parsing.
tree = etree.ElementTree(
    etree.fromstring(xml_bytes, parser=parser)
)
```

Apply **byte limits, depth/node limits, and timeouts/resource caps** at appropriate layers. Exact configuration depends on the parser/version, and some workflows (e.g., DTD processing) have distinct policies. In Java JAXP, also configure XXE protections and fail closed if required security features are unsupported.

**XXE (XML External Entity)** and **XPath injection** are separate flaw classes. Disabling external entities does not fix string-concatenated XPath expressions; binding XPath variables does not stop XXE on an unsafe XML parser.

## 16. No matches is not an error, yet it can still disclose information

If an endpoint searches for users:

```xpath
/directory/user[username = $wanted]
```

an empty node-set is a **valid result**. However, revealing whether "user exists" or "does not exist" may violate requirements for certain workflows.

Examples:

- **Public directory:** an empty result can return an empty list.
- **Account management page:** may return `404` once object access permissions are checked; some applications must conceal object existence entirely.
- **Login screen:** typically returns a generic authentication error for both missing usernames and wrong passwords to prevent user enumeration.
- **Password recovery:** use neutral messaging like "If the information matches, instructions will be sent" and avoid leaking account existence via error codes or metadata.

Never deliberately manufacture a parser error for the no-match case. That complicates operations, breaks contracts, and can introduce a new error oracle.

Returning identical response bodies does not guarantee side channels (timing, outbound emails, rate limits, redirects) match; assess your threat model and test observable behavior.

## 17. Authorization errors: valid XPath returning out-of-scope data

Even a properly bound expression can query an XML document containing multiple tenants:

```xml
<directory>
  <tenant id="a">
    <user><username>alice</username></user>
  </tenant>
  <tenant id="b">
    <user><username>bob</username></user>
  </tenant>
</directory>
```

If the application runs:

```xpath
/directory/tenant/user[username = $wanted]
```

it can locate entries across tenants if `tree` contains all data. That is not necessarily injection; it can be a **missing object-scoping flaw**.

One approach is **selecting the XML tree/document belonging to the authenticated tenant** prior to querying, or binding a tenant ID **sourced from the authorization context**, for example:

```python
query = etree.XPath(
    "/directory/tenant[@id = $tenant]/user[username = $wanted]"
)

nodes = query(
    tree,
    tenant=authorized_tenant_id,
    wanted=username
)
```

The tenant constraint holds only if `authorized_tenant_id` is authorization-checked and the XML data uses a trusted structure. Never trust an unauthorized user supplying `tenant` in the request body.

When returning errors, do not emit `FORBIDDEN_DOCUMENT`, tenant names, or document paths that let callers infer data they lack permission to know when policy requires hiding existence.

## 18. Resource errors and timing inference

A syntactically valid query can still be resource-intensive:

- Broad searches across massive XML trees.
- Nested filters and repeated traversals.
- Repeated evaluations or type conversions.
- Expensive extension functions, if enabled by the engine.
- Loading documents or collections from slow sources.
- XQuery joins, sequence construction, or large collection operations.

A request causing unusually slow queries can trigger **denial of service** or create a **timing side channel**. Do not automatically equate slow responses with injection: data volume, XML DB indexes, network latency, and caches also affect timing.

Defenses:

1. Refuse arbitrary client-supplied XPath/XQuery source unless required by the feature.
2. Bound query templates/DSLs and condition counts.
3. Limit document size, node count, and returned results.
4. Enforce engine timeouts where supported alongside request/network timeouts.
5. Apply quotas and rate limits per account, tenant, and endpoint.
6. Avoid infinite automatic retries when evaluators fail or time out.
7. Monitor latency, evaluator exception rates, and query template **internal IDs**, without logging raw sensitive inputs.

A generic timeout error limits information leakage; it does not fix why a query had overly broad capabilities.

## 19. Namespace and context errors can expose XML structure

XPath uses namespaces in XML documents. An expression referencing an unregistered prefix can cause the evaluator to throw an error even when the XML is completely valid.

Example document:

```xml
<d:directory xmlns:d="urn:example:directory">
  <d:user><d:username>alice</d:username></d:user>
</d:directory>
```

The XPath expression needs a resolver/namespace mapping:

```python
from lxml import etree

query = etree.XPath(
    "/d:directory/d:user[d:username = $wanted]",
    namespaces={"d": "urn:example:directory"}
)

nodes = query(tree, wanted="alice")
```

If `namespaces` is omitted, the engine can throw an undefined-prefix exception. That is typically a **server configuration/query bug**, not username injection.

Avoid sending internal namespace URIs, expressions, or prefix lists to clients. During debugging, store namespace mappings in version-controlled configuration, test templates pre-deployment, and log error categories safely.

Never pull arbitrary namespace URIs/prefixes from requests into XPath unless explicitly required; namespace selection is **structural control**, distinct from value binding.

## 20. XQuery error responses: added risks from resource access

Compared to standalone XPath, XQuery engines may run alongside XML databases, collection APIs, document lookups, module imports, or extension functions. Errors can therefore expose even more internal context:

- Accessed collection/document URIs or names.
- Module or function namespace names.
- Data types and index/storage access errors.
- Collection access permissions or downstream connections.
- Query plans and runtime details depending on processor/configuration.

An unsafe error handler can dump raw vendor exceptions straight to the client. Safer practices:

- Expose only published **application error codes**.
- Run the XQuery engine under a **least-privilege principal**, restricting module/resource resolvers.
- Use external variables or query builders; never evaluate client-authored query source.
- Protect XML documents/collections by user and tenant permissions.
- Enable only essential extension functions and audit engine capabilities.
- Classify internal failures by known template/processor version without exposing raw query text in responses.

Because XQuery implementations vary widely, verify binding APIs, IO functions, error codes, and security configuration for your **exact engine and version**. Never assume a Saxon, BaseX, or eXist-db example behaves identically on another engine.

## 21. Systematic testing of error responses

Test suites should measure **actual API behavior** rather than merely asserting that an exception was caught.

### 21.1. Testing matrix

| Test Case | Safe Expectation |
|---|---|
| Valid username string with match | Finds the right node within authorized scope |
| Valid username with no match | Returns business status, not an XPath syntax error |
| Username with single quote | Fixed expression unchanged; value is bound |
| Username with double quote | Does not alter XPath syntax; compared as string |
| Username with `[`, `]`, `(`, `)`, `/` | Never creates new predicates or paths |
| XPath-like username string | Never interpreted by evaluator as source code |
| Overlong/mistyped/null username | `400` or stable validation error code |
| Search field outside allowlist | Rejected prior to evaluation |
| Fixed expression has syntax regression | Internal error logged safely; response hides expression |
| Unregistered namespace prefix in query | Never exposes namespace URIs or stack traces to clients |
| Non-well-formed XML on import | Handled by dedicated XML parse error flow |
| XML parser receives external entity | Rejected / not resolved per XXE policy |
| Valid query targeting another tenant | Never leaks out-of-scope data |
| Engine timeout or oversized document | Controlled failure without infinite retries |
| Invalid XQuery extension/module | Never exposes internal resources or filenames |
| Two distinct engine errors | Avoids overly verbose or unnecessarily divergent diagnostics |
| Query config reloaded from DB/queue | Never executes untrusted raw XPath/XQuery strings |
| Logs/monitoring receive newlines or markup | No log injection/XSS; structured and bounded logging |
| Login checking nonexistent username | Never leaks account existence via error messages |
| Error response with correlation ID | Server-controlled ID searchable in authorized logs |

### 21.2. Unit test: bind values instead of rebuilding expressions

```python
from lxml import etree

TREE = etree.ElementTree(etree.XML(b"""
<directory>
  <user><username>alice</username></user>
  <user><username>bob</username></user>
</directory>
"""))

QUERY = etree.XPath("/directory/user[username = $wanted]")

def search(username):
    return QUERY(TREE, wanted=username)

def test_value_is_not_xpath_source():
    assert len(search("alice")) == 1
    assert len(search("bob")) == 1
    assert search("O'Reilly") == []
    assert search("' or '1'='1") == []
    assert search("a[b]/c") == []

def test_no_match_is_not_parser_failure():
    assert len(search("does-not-exist")) == 0
```

This test verifies that strings containing XPath characters are treated as **search values**, never altering expression meaning or raising syntax errors.

Do not treat this small test as a substitute for testing with real XML schemas, namespaces, evaluators, data, and permissions.

### 21.3. Testing the HTTP error contract

For a server exposing a user lookup endpoint, verify:

- When input has the wrong type, the response carries the right status/error code and **excludes** raw expressions, stack traces, file paths, or XML content.
- If a broken XPath template is intentionally injected in test/staging, the response falls into the internal-error class with a request ID and correlated log entry.
- There is no fallback branch like "if binding fails, concatenate strings and retry."
- Unauthorized users cannot infer sensitive data from overly detailed out-of-policy error messages.
- Response latency and body sizes avoid unnecessary differences on sensitive paths.

In production, never intentionally send destructive payloads or stress-test systems without authorization; use dedicated test environments and appropriate quotas.

## 22. Process for investigating XPath/XQuery errors in a codebase

When an endpoint exhibits strange XPath errors, follow this sequence:

1. **Identify sources:** request path/query/body, XML uploads, DB, message queues, external feeds, or agent outputs.
2. **Identify sinks:** `tree.xpath(expr)`, `etree.XPath(expr)`, `XPath.compile(expr)`, `XPath.evaluate`, XQuery evaluators, or XML DB query APIs.
3. **Inspect expression construction:** fixed constants, variable binding, AST/builders, or concatenation/interpolation of input text?
4. **Classify errors:** XML parse, XPath static/evaluation, no match, authorization, dependency, or resource exhaustion.
5. **Inspect responses and logs:** are raw queries, XML snippets, namespaces, paths, vendor errors, or secrets exposed to clients?
6. **Verify permissions:** are documents/collections/tenants scoped to the caller? Under what privileges does the engine run?
7. **Fix root cause:** bind variables or migrate to finite expression templates/DSLs, removing string-concatenation paths.
8. **Fix error channel:** expose stable application error codes, log with request IDs, and restrict sensitive data and log access.
9. **Add regression tests:** special inputs, server-broken queries, no-match, wrong tenant, namespaces, and timeouts.
10. **Monitor post-deployment:** XPath parser exception rates should drop; if they spike, investigate internally without re-enabling public debug responses.

A regex search for `xpath(` or `compile(` is only a **starting point for review**. Wrappers/helpers and stored XPath expressions can conceal sinks; conversely, using XPath with constant expressions and proper binding is not a flaw merely because an evaluator is called.

## 23. Case study: XML lookup API for a multi-tenant system

### Context

A service stores profile records in XML and lets users search accounts by `username`. An older version concatenated `username` into XPath; when quotes appeared, the evaluator threw exceptions. The HTTP handler returned `str(exception)` and the raw expression straight to the client.

### Weaknesses

```text
username from client
     |
     v
Concatenated into XPath predicate
     |
     +----> Query valid but meaning altered
     |
     +----> Query syntactically invalid
                     |
                     v
          Exception contains parser details
                     |
                     v
          API returns raw XPath and diagnostics
```

A caller could observe error types to deduce how the expression was built. If the XML tree held multiple tenants, there was also risk of reading across scopes.

### Design changes

1. **API contract:** accept only a length-bounded username string; never accept raw XPath.
2. **Fixed query:** `/directory/tenant[@id=$tenant]/user[username=$wanted]`.
3. **Variable binding:** `tenant` from authorization context, `wanted` from type-checked input.
4. **Permissions:** XML tree/document scoped per tenant; callers never choose out-of-scope collections or file paths.
5. **Error handling:** return `INVALID_SEARCH_INPUT` for contract errors and `INTERNAL_QUERY_ERROR` for server evaluator failures; never return raw expressions.
6. **Observability:** log template ID, exception class, and request ID; avoid logging usernames or sensitive XML paths without clear justification and authorization.
7. **Limits:** size/time limits, projection of only necessary fields, timeouts, and rate limits.
8. **Tests:** quoted usernames, XPath-like strings, nonexistent usernames, other tenants, broken query templates, XML parser errors, and engine timeouts.

### Expected outcomes

- Special values never become XPath syntax.
- Valid usernames containing quotes never cause parser errors.
- Internal engine errors never disclose queries or XML.
- Queries enforce tenant scope and contract-compliant outputs.
- Operators retain sufficient context to correlate responses with internal logs.

This demonstrates separating **three security goals**: preventing injection, controlling information leakage through error responses, and scoping data permissions.

## 24. Safe XPath error response implementation checklist

- [ ] Identified everywhere XPath/XQuery source is compiled and evaluated in the application.
- [ ] User input is never concatenated into expression strings; uses XPath variable binding or a bounded query builder/DSL.
- [ ] Dynamic fields/operators/paths use only server-defined expression templates/allowlists.
- [ ] Types, lengths, schemas, and null/missing values are validated before querying.
- [ ] Clear separation among **no match**, **validation errors**, **XPath/XQuery engine errors**, **XML parse errors**, and **authorization errors**.
- [ ] Public responses never return raw queries, sensitive namespace URIs, file paths, XML nodes, stack traces, or vendor exception messages.
- [ ] Error responses carry stable codes, concise messages, and server-managed request IDs when needed.
- [ ] Error logs avoid secrets/raw XML and enforce access controls, retention limits, and output encoding in log viewers.
- [ ] Never falls back to string concatenation if XPath variable binding or parsing fails.
- [ ] XML parsers handling untrusted data enforce XXE protections and appropriate resource limits.
- [ ] Data/documents/collections are scoped by caller/tenant permissions rather than relying on expression validity.
- [ ] Login/recovery flows never leak user existence through errors or unnecessary metadata.
- [ ] Engines enforce execution time, XML size, node count, and result limits, with contract-defined timeout handling.
- [ ] XQuery extension functions, module imports, and resource resolution are restricted per actual privileges.
- [ ] Tests cover inputs with quotes, brackets, path characters, Unicode, expression-like strings, and namespaces.
- [ ] Integration tests target parser/evaluator and XML/XQuery engine versions matching production.
- [ ] Tests verify server errors do not leak details and server syntax bugs are not misreported as user validation errors.
- [ ] Audited stored data sources in DBs, jobs, queues, imported configs, and AI-generated content.

## 25. Summary

**XPath error responses** sit at the intersection of how an application runs XPath/XQuery and how it surfaces failures to callers. A syntax error may simply stem from misconfiguration, yet if external data was concatenated into the expression, error responses can become an **error oracle** or leak queries, XML structure, and implementation details.

Sustainable defense requires **never concatenating data into XPath/XQuery**, binding variables or using server-controlled structured expressions; **separating no-match, validation, engine errors, and authorization**; and returning minimal public messages paired with safe correlation-ID logging. Finally, XML parsers, resource limits, document/tenant authorization, and integration tests must all be handled independently. An API is not safe merely because it hides stack traces; it is safer when **data cannot become arbitrary queries, errors never leak internals, and results never exceed caller permissions**.
