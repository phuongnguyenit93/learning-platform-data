# XQuery Expression: Understanding Expressions and Preventing XQuery Injection

## 1. What is an XQuery expression?

**XQuery** is a language for querying and transforming structured data, particularly XML. XQuery is designed to select nodes, filter, sort, join, and construct new results from documents or datasets represented in the **XQuery and XPath Data Model (XDM)**. An XQuery program consists of **expressions**; each expression is evaluated in a context and produces a *sequence* of zero, one, or more items.

In the **XPath and XQuery** chapter of the **Injection Prevention** module, the security focus is separating:

- **XQuery expressions:** code that the engine must parse and execute, e.g., `$u/role = "admin"` or `for $u in ... return ...`.
- **Data values:** strings, numbers, nodes, or sequences provided by the caller for the expression to process.
- **Execution context:** XML documents, namespaces, external variables, resource-accessing functions, and application privileges.

If data from HTTP requests, uploaded files, external APIs, or stored XML is **concatenated into query source**, it can alter the expression's structure. This is **XQuery injection**, sharing the same root cause as SQL injection, XPath injection, LDAP injection, and template injection: low-trust data is interpreted as **authoritative syntax**.

Conversely, if the application keeps the query source fixed and **binds values into external variables**, supplied strings remain data inside the expression, even when they contain quotes, brackets, or XQuery keywords.

### Learning objectives

After this lesson, learners will be able to:

1. Read and explain common XQuery expression types, especially path expressions, predicates, comparisons, conditionals, and FLWOR.
2. Identify injection points when client data is interpolated into query source, node names, namespaces, function names, or dynamic expressions.
3. Use external variables or the XQuery processor's binding API instead of constructing literals via string concatenation.
4. Control structural choices that cannot be bound using server-side enums and mappings.
5. Restrict XML read permissions, resolvers, module imports, dynamic evaluation, execution time, and outputs.
6. Test to prove that data never becomes code and unauthorized resources are never exposed.

## 2. Which kinds of expressions does XQuery evaluate?

Suppose an application has a simple XML document. The names, IDs, and roles below are strictly dummy data for learning queries:

```xml
<users>
  <user>
    <id>u-100</id>
    <login>alice</login>
    <name>Alice</name>
    <role>viewer</role>
    <active>true</active>
  </user>
  <user>
    <id>u-200</id>
    <login>bob</login>
    <name>Bob</name>
    <role>editor</role>
    <active>true</active>
  </user>
</users>
```

### 2.1. Path expressions and predicates

XQuery can use XPath path expressions to select nodes:

```xquery
/users/user
/users/user[role = "viewer"]
/users/user[active = "true"]/name
```

In `/users/user[role = "viewer"]`, the part inside `[...]` is a **predicate** filtering users. If the application inserts raw input inside the predicate, it places data somewhere capable of interpreting comparisons and logical operators.

Paths can also use descendant axes, attribute axes, and functions:

```xquery
/users/user[@enabled = "yes"]
/users/user/name/text()
count(/users/user)
```

These expressions are defined in code; callers must never be allowed to send arbitrary XPath/XQuery strings to execute with service privileges.

### 2.2. Sequences and atomic values

XQuery does not return only a single node. An expression can evaluate to a *sequence* of multiple items:

```xquery
("alice", "bob", "carol")
(1, 2, 3)
for $u in /users/user return string($u/login)
```

Common atomic types include `xs:string`, `xs:boolean`, `xs:integer`, `xs:decimal`, `xs:date`, and `xs:dateTime`. Type checking matters because an external variable bound to a *sequence* or node is not equivalent to a single account string.

Some XQuery engines apply their own implicit type conversions or custom extension functions. When an API contract requires a string ID, declare the variable type and bind the exact type rather than relying on implicit coercion.

### 2.3. FLWOR expressions

**FLWOR** is a common expression pattern for iterating over and transforming data:

- `for`: iterates over each item.
- `let`: binds an intermediate value or sequence to a variable.
- `where`: filters by condition.
- `order by`: sorts results.
- `return`: constructs the result sequence.

Example:

```xquery
for $u in /users/user
let $login := string($u/login)
where $u/active = "true"
order by $login ascending
return <account>
         <id>{string($u/id)}</id>
         <login>{$login}</login>
       </account>
```

`<account>...` is an XQuery **direct element constructor**. Expressions inside `{...}` are evaluated and inserted into the new node. When constructed as text nodes and properly serialized as XML, characters like `<` and `&` are escaped per XML syntax; however, never inject XML output raw into HTML/JavaScript without encoding for the downstream sink.

### 2.4. Conditional, comparison, and quantified expressions

Key expressions to recognize when reviewing query logic:

```xquery
if (/users/user[login = "alice"])
then "found"
else "not-found"

some $u in /users/user satisfies ($u/role = "editor")
```

XQuery provides **general comparisons** (`=`, `!=`, `<`, `>` ...) and **value comparisons** (`eq`, `ne`, `lt`, `gt` ...). General comparisons follow sequence-matching semantics; value comparisons target single atomic operands. When a business field must hold exactly one value, convert/validate cardinality per contract rather than letting cardinality differences cause surprises.

Not every XPath expression captures all features of a full XQuery program, and not every processor supports the same version or extensions. Verify the XQuery/XPath version and enabled features in your actual runtime.

## 3. Mechanics of XQuery injection: data turning into query source

Suppose an API looks up a user by `login`. The following code is **unsafe** because it builds the XQuery via string concatenation:

```java
// UNSAFE: illustrative example of a flawed design.
String expression =
    "for $u in /users/user " +
    "where $u/login = '" + loginFromRequest + "' " +
    "return $u";

// xqueryCompiler.compile(expression) will parse input as code.
```

`loginFromRequest` is meant to be data. After concatenation, it sits inside a literal read directly by the XQuery parser. With input containing quotes and logical syntax, the generated query can take on a different meaning:

```text
Example value in a test environment:
' or true() or 'x'='x

Broken structure after concatenation:
where $u/login = '' or true() or 'x'='x'
```

This snippet is strictly for observing syntax alteration in a **lab with dummy data**. Real-world impact depends on the query, XQuery processor, permissions, and how the application consumes results. The key point is: **data became input to the compiler/parser instead of remaining data**.

### Common high-risk locations

| Location in XQuery | Anti-pattern | Potential Consequence |
| --- | --- | --- |
| Literal inside `where` | Splicing username into `'...'` | Quotes can alter the condition. |
| Predicate `[...]` | Splicing raw filters | Changes logical operators or node sets. |
| Path expression | Splicing raw node/attribute names | Accesses out-of-scope nodes or causes errors. |
| `order by` | Splicing raw sort expressions | Caller controls expressions and query cost. |
| Function/namespace names | Splicing raw QNames or imports | Calls unintended functions or expands engine surface. |
| `doc()` / `collection()` | Accepting arbitrary URIs or collection names | Can read out-of-scope resources if resolver/permissions allow. |
| Dynamic evaluation extension | Calling `eval` with a client string | Data becomes **a new XQuery program**. |
| XML output | Embedding output raw into HTML | Creates XSS risk independent of XQuery injection. |

**Note:** `doc($uri)` receiving a URI variable **is not necessarily XQuery injection** when the URI is a bound value. Still, if callers can pick any URI the engine has privileges to read, it creates **unauthorized resource access / SSRF / path traversal** risks. Defense must also consider the *privileges of the target function*, not only how the variable is bound.

## 4. Core defense: fixed queries and external variable binding

The safe approach is **keeping the query source constant** and passing values via the XQuery processor's API:

```xquery
declare variable $requestedLogin as xs:string external;

for $u in /users/user
where string($u/login) eq $requestedLogin
return <account>
         <id>{string($u/id)}</id>
         <name>{string($u/name)}</name>
       </account>
```

Here, `$requestedLogin` is an **external variable** bound by the application prior to evaluation. If the value contains `'`, `"`, `/`, `]`, or XQuery-like strings, the engine still sees an `xs:string` value in the variable slot; the value **is never re-parsed** as part of the program.

### Safe workflow

```mermaid
flowchart LR
    A["Client: raw login"] --> B["Parse / validate against schema"]
    B --> C["Bind external variable with explicit type"]
    D["Fixed query source"] --> E["XQuery compiler / evaluator"]
    C --> E
    F["Authorized XML source"] --> E
    E --> G["Check permissions and cap results"]
    G --> H["Serialize / encode per output sink"]
```

Two distinct boundaries must hold:

1. **Application to XQuery:** values are bound rather than concatenated into expression text.
2. **XQuery to resources:** the query may read only authorized XML/collections/modules with appropriate privileges.

Safe binding **does not replace authorization**. If a query filters by `userId` without tenant/owner constraints, a caller can still read another user's record using a valid ID. Likewise, binding does not automatically restrict which functions or URIs a fixed query may invoke.

## 5. Java example with Saxon s9api: binding variables instead of concatenating

This illustrates an XQuery processor with an **external-variable binding API**. Java/Saxon s9api is used to clearly show the boundary between query text and input data. API versions and XML parser policies must be verified against your project's dependencies.

```java
import java.io.File;
import javax.xml.transform.stream.StreamSource;
import net.sf.saxon.s9api.*;

public final class SafeUserLookup {
    private static final String XQUERY = """
        declare variable $requestedLogin as xs:string external;

        for $u in /users/user
        where string($u/login) eq $requestedLogin
        return <account>
                 <id>{string($u/id)}</id>
                 <name>{string($u/name)}</name>
               </account>
        """;

    public static XdmValue search(String loginFromRequest)
            throws SaxonApiException {
        // Bound input per contract before evaluation.
        if (loginFromRequest == null
                || !loginFromRequest.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid login");
        }

        Processor processor = new Processor(false);
        XQueryCompiler compiler = processor.newXQueryCompiler();
        XQueryExecutable prepared = compiler.compile(XQUERY);

        // Fixed source file managed by the application.
        XdmNode doc = processor.newDocumentBuilder().build(
                new StreamSource(new File("/srv/app/data/users.xml")));

        XQueryEvaluator evaluator = prepared.load();
        evaluator.setContextItem(doc);
        evaluator.setExternalVariable(
                new QName("requestedLogin"),
                new XdmAtomicValue(loginFromRequest));

        return evaluator.evaluate();
    }
}
```

**Analysis:**

- `XQUERY` is a **constant** holding the entire XQuery code, with zero concatenation of `loginFromRequest` into query source.
- `declare variable ... as xs:string external` enforces a type contract for the external value.
- `setExternalVariable` passes data as an `XdmAtomicValue`. Even if username validation were relaxed to allow quotes, those characters would never be compiled as XQuery.
- The XML file is a fixed server path, not caller-chosen. The example assumes that file is trusted and permission-controlled. If XML comes from a low-trust source, configure a safe parser restricting DTDs/entities and size limits before building XDM.
- `XQueryExecutable` can be compiled once for a fixed query and reused with per-invocation evaluators/bindings; never recompile per-request concatenated source.

This illustrative code omits tenant result filtering, rate limiting, XQuery engine timeouts, and resolver configuration. Multi-user production systems must implement those layers in the actual request path.

### Why is "escaping quotes" not the preferred solution?

XQuery supports string literals with `'` or `"`; a literal can escape an embedded quote of the same kind by doubling it per language rules. Even so, manually building string literals remains error-prone across other constructs such as QNames, paths, function calls, or dynamic expressions. **External-variable binding separates code from data structurally at the API level**, making it far more reliable and testable than a custom "escape XQuery" helper.

If a processor lacks binding support in a given scenario, prefer switching APIs or redesigning the query. Never build a generic escaper and assume it holds in every position.

## 6. Dynamic XQuery structure: use only trusted enums and mappings

Binding is for **values**, not for substituting **function names, `order by` clauses, QNames, axes, or entire path expressions**. A reporting app sometimes lets users choose a sort column or aggregation type; that choice is a **business intent**, not permission to write XQuery.

Unsafe example:

```java
// UNSAFE: sortExpression is raw XQuery from the client.
String query = "for $u in /users/user order by " +
               sortExpression + " return $u";
```

Choose one of two designs:

**Approach A — Write a fixed query branching on an enum variable.** Every branch is a server-defined expression:

```xquery
declare variable $sortKey as xs:string external;

for $u in /users/user
order by
  (if ($sortKey eq "login")
   then lower-case(string($u/login))
   else lower-case(string($u/name))) ascending
return <user>
         <login>{string($u/login)}</login>
         <name>{string($u/name)}</name>
       </user>
```

The application must validate that `$sortKey` is only `"login"` or `"name"` before binding. The query never allows clients to inject an arbitrary `order by` clause.

**Approach B — Pick from a registry of fixed query sources.** When sort direction (`ascending`/`descending`) or output shape must vary, the service maps verified enums to **constant developer-authored XQuery templates**. Data used inside each template is still bound. Never let clients submit expressions and register them as arbitrary "query names."

| Dynamic Element | Proper Approach |
| --- | --- |
| `login` or `id` values | `xs:string` external variable via binding. |
| Max result count | Validate integer in range and bind `xs:integer`; e.g., `subsequence` per business semantics. |
| Field name selection | Business enum → fixed XPath/XQuery expression. |
| Sort direction | Enum → select among server-defined queries/branches. |
| Namespace/element names | Trusted QName registry; never concatenate raw QNames. |
| Document/collection selection | Map resource IDs to authorized URIs/handles; restrict resolvers. |
| Module/function selection | Never let clients supply imports or executable function names. |

**Note on node/namespace names:** XQuery uses **QNames**. A namespace prefix belongs to the static context and does not necessarily indicate the real namespace URI. A client-supplied prefix cannot be treated as a safe business field name merely via an alphanumeric regex. Use server-side namespace declarations and stable mappings.

## 7. Dynamic evaluation and resource access

### 7.1. Dynamic evaluation is a dangerous boundary

Many XQuery processors offer **extension functions** to evaluate a query string at runtime (for example, functions named `eval` in various products). This is not a standardized API across all XQuery implementations. If callers can control the source passed into such a function, data becomes **a new program**.

```text
Unsafe:

HTTP request (expression/rawQuery)
    → API service
    → query = input
    → engine dynamic-eval(query)
    → executes under the service's context/privileges
```

Defensive principles:

- Never expose an "evaluate arbitrary XQuery" endpoint to regular users.
- Use an approved template registry when multiple query types are needed.
- Disable or restrict unneeded extensions and host-language interop.
- If a product genuinely requires user-authored queries, isolate execution in a sandboxed environment with per-user dataset permissions, restricted resolvers, CPU/memory budgets, and dedicated auditing. Input escaping cannot solve the "users allowed to write code" problem.

### 7.2. `doc()`, `collection()`, and module imports

Even a statically compiled query source can accept a variable that controls a URI:

```xquery
declare variable $targetUri as xs:string external;
doc($targetUri)//user
```

Here, `$targetUri` is still a **bound value**, yet that data dictates **which resource** the engine accesses. If the processor allows `file:`, `http:`, or internal paths under service privileges, this enables unauthorized resource access, SSRF, or arbitrary file reads.

Never consider a query safe solely because the variable is bound. Instead, accept a **resource ID**, verify permissions, and map it to an allowed data source. Restrict URI resolvers, base URIs, module resolvers, file/network access, and OS privileges per engine capabilities. Prefer passing a trusted XDM context/document handle from the application rather than letting input dictate URIs directly.

### 7.3. XML parsers and XXE are a separate risk layer

XML arriving via file uploads or partner APIs may contain DTDs and entities. If the parser is configured insecurely, **XML External Entity (XXE)** or unintended resource fetching can occur while building the XML tree before XQuery even runs. This is not XQuery injection, though it sits on the same pipeline:

1. Limit XML byte size, depth, and node counts.
2. Disable DTDs/external entities or configure safe resolvers per library.
3. Restrict file/network access on both XML and XQuery processors.
4. Post-parse, validate schemas and data permissions before querying.
5. Cap engine results and execution resources.

Never assume XQuery variable binding protects the upstream XML parsing step.

## 8. XQuery output, XML constructors, and downstream sinks

A `return` clause can construct new XML nodes:

```xquery
declare variable $displayName as xs:string external;

<profile>
  <name>{$displayName}</name>
</profile>
```

When the engine handles the variable as string data and serializes XML, characters requiring escaping in text nodes are encoded per XML rules. Yet the output may flow onward to HTML templates, JavaScript, SQL, logs, or LLM prompts.

| Downstream Target | Additional Defense |
| --- | --- |
| XML output | Use XDM node constructors/serializers properly; never concatenate raw markup from input. |
| HTML text | Context-appropriate HTML output encoding or `textContent` assignment. |
| HTML attribute | Attribute auto-escaping/encoding, quoting, and URL validation if used in `href`. |
| SQL query | Database parameter binding; XML escaping does not prevent SQLi. |
| Logs | Avoid leaking PII/secrets; sanitize control characters. |
| LLM prompt | Keep XML data and search outputs untrusted; restrict tools and permissions. |

**Separate the two layers:** protect XQuery expressions from injection during compilation/evaluation, and protect returned data at the *final sink*. A value stored in XML or returned by XQuery does not automatically become safe for every downstream system.

## 9. Testing XQuery expressions and injection prevention

Test against dummy XML on a development/QA processor. The goal is not merely that a query runs "without error," but that **query source never changes with input values**, **bindings preserve types**, and resources/results remain within authorized bounds.

| Test Case | Input / State | Expectation |
| --- | --- | --- |
| Valid login | `alice` | Returns only the entry matching conditions and permissions. |
| Single quote | `O'Reilly` when schema permits | `xs:string` variable holds the exact quote without breaking query source. |
| Expression-like string | `' or true() or 'x'='x` | Rejected if outside contract; if permitted, treated strictly as string without altering `where`. |
| Double quotes/brackets | `"])}` | Does not close expressions or constructors when bound. |
| Path-like text | `/users/user` | Never turns into a path expression. |
| Function-like text | `doc('file:///...')` | Never invokes `doc()` when passed as a string. |
| Arbitrary sort field | `sort=doc(...)` | Rejected by enum; never compiled into `order by`. |
| Unfamiliar namespace | Prefix/URI not in registry | Callers cannot control namespace declarations. |
| Variable count/type | Array when single login expected | Schema/binding rejects wrong type or cardinality. |
| Query matches multiple entries | Test data has duplicate login | Never arbitrarily picks the first entry as authenticated user. |
| Unauthorized resource | Document ID of another tenant | Cannot be resolved/read without authorization. |
| Out-of-allowlist URI | Caller-supplied `file:` or `http:` | Blocked by policy before resolver; no outbound request fired. |
| XML with DTD/entity | Untrusted test document | Parser enforces policy blocking external entities/DTDs. |
| Output with HTML chars | `<b>test</b>` as text value | XML serializer / HTML sink never turns it into unintended tags. |
| Second-order data | XQuery-like string stored in XML | Remains data when read back; never fed to dynamic-eval. |
| Large input or costly query | Long strings, many nodes, huge results | Bounded by size, result, and time limits. |

### Unit testing external variables

In tests, run a real processor with a fixed query and in-memory XML fixture. Vary external-variable values across evaluations and assert **the exact same query text** is executed, with results changing solely by data comparison. Pseudocode example:

```text
querySource = FIXED_XQUERY
values = ["alice", "O'Reilly", "' or true() or 'x'='x", "/users/user"]

for each value:
    evaluator = compiledQuery.load()
    evaluator.bindExternalVariable("requestedLogin", value)
    result = evaluator.evaluate(allowedXmlDocument)

    assert compiledSource == FIXED_XQUERY
    assert no new query/function/resource execution
    assert results satisfy authorization and expected equality semantics
```

The pseudocode only clarifies the criteria. In Java/Saxon s9api, real tests bind `QName` variables, call `evaluate`, and verify returned nodes/values against the fixture. For resource access, tests must verify resolver configuration and effective privileges, not merely assert empty output.

## 10. Common mistakes

- **"XQuery only reads XML, so there's no injection."** Query source is still code; some processors also expose extensions, URI-access functions, and update capabilities depending on configuration.
- **"Escaping quotes is enough."** XQuery involves many expression forms and contexts including paths, QNames, functions, namespaces, and dynamic evaluation.
- **"External variables can bind XPath fragments."** Variables hold XDM values, never path syntax or function names.
- **"`doc($uri)` is bound, so no URI check is needed."** Binding prevents query-source injection, not unauthorized resource reads.
- **"Stored XML data is trustworthy."** A stored string can be spliced back into query source in a later step (*second-order injection*).
- **"XQuery output is automatically safe for HTML."** XML escaping differs from context-specific HTML/JS/URL encoding.
- **"Regex input validation alone is enough."** Validation helps, yet cannot replace binding boundaries.
- **"The processor automatically blocks all file/network access."** Audit and configure URI, module, and XML resolvers for your specific platform.
- **"No write permissions means no serious risk."** Unauthorized reads, enumeration, and denial-of-service remain critical.
- **"Using a wrapper library is safe by default."** Inspect whether the wrapper passes values via external-variable binding or builds code via concatenation.

## 11. Checklist when reviewing an XQuery feature

1. Is query source ever constructed by concatenating data from HTTP, XML, databases, files, external APIs, or low-trust configs?
2. Are filter/login/ID values declared as external variables with matching types and cardinality and bound via the processor API?
3. Can clients control whole expressions, paths, QNames, function names, namespaces, sort expressions, or module imports? When choices are needed, are enums/mappings enforced?
4. Are unneeded dynamic-eval or host-language extensions disabled so client strings can never reach them?
5. Does the query use `doc()`, `collection()`, `unparsed-text()`, module imports, or URI resolvers? Are data sources and URIs permission-checked and allowlisted?
6. For untrusted XML inputs, does the parser restrict DTDs/entities/files/network as well as document size?
7. Are effective roles, tenant boundaries, and node/attribute read permissions verified independently of query injection checks?
8. Are limits enforced on inputs, document depth, result counts, execution time, memory, rate, and concurrency?
9. Will outputs flow to XML, HTML, SQL, templates, logs, or LLMs? Is each sink protected in context?
10. Do tests prove query source stays fixed as inputs vary, data stays in variable bindings, and unauthorized resource access is blocked?

**Core principle:** **An XQuery expression is code, while user-supplied data must remain data.** Keep query source fixed or select from approved templates; bind values using external variables; restrict every structural choice, document privilege, and processor extension. That way, applications can leverage XQuery's power without turning low-trust input into authoritative query commands.
