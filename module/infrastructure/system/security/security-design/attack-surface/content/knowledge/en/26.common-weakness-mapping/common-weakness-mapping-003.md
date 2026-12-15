# Injection

## Learning objectives

After this lesson, you can:

- Explain injection as a flaw occurring when untrusted data is interpreted as syntax or commands by a downstream processing component.
- Identify sources, transformations, trust boundaries, and sinks in data flows.
- Distinguish injection families and map them to the appropriate Common Weakness Enumeration (CWE).
- Identify SQL injection, OS command injection, code/eval injection, LDAP, NoSQL, XPath, template, expression-language, XSS, HTTP header, and CSV/formula injection.
- Distinguish injection from related weaknesses such as input validation, output encoding, XXE, and SSRF.
- Select prevention measures suited to the interpreter and output context: parameterized queries, safe APIs, contextual encoding, allowlists, and sandboxing.
- Assess risks of dynamic queries, shell invocations, template compilation, parsers, plugins, and third-party integrations.
- Design least privilege, error handling, logging, and monitoring to limit impact when flaws occur.
- Test injection using fixtures in approved environments, documenting CWE mappings and remediation evidence.

## 1. What is injection?

**Injection** is a class of weaknesses occurring when an application passes untrusted data into a statement, expression, query, template, or protocol structure that a downstream component interprets. Without separating data from syntax, part of the input can be treated as control instructions rather than data.

Examples of interpreters or processing components:
- Database engines interpreting SQL or query languages.
- Operating system shells interpreting commands and shell metacharacters.
- Runtimes interpreting source code or expressions.
- LDAP servers interpreting filters.
- XML/XPath engines interpreting expressions.
- Template engines interpreting directives and expressions.
- Browsers interpreting HTML, JavaScript, CSS, and URLs.
- HTTP clients/servers interpreting headers and protocol framing.
- Spreadsheets interpreting cell contents starting with formula markers.

A user-supplied character string may be harmless in one context yet carry control semantics in another. Therefore, evaluating injection requires examining the exact interpreter, insertion point, and output grammar.

### 1.1. How does data become syntax?

A typical flow:

1. A user submits input via a form, API, file, message, or webhook.
2. The application receives the input and may decode, normalize, concatenate, or transform it.
3. The input crosses a trust boundary.
4. The application splices the input into a query, command, code, template, or header.
5. The interpreter parses the resulting string and executes according to its grammar.
6. Outcomes may exceed intended permissions: reading, modifying, deleting, executing, or disclosing data.

### 1.2. Injection is not just special characters

The root cause is usually mixing data with control by design. A string containing quotes or parentheses is not automatically a vulnerability. A vulnerability arises when the application lets input alter the structure or semantics of instructions in unauthorized ways.

## 2. Why does injection belong to the attack surface?

Injection can occur wherever data enters an interpreter or parser. The attack surface is typically broader than login forms or search boxes.

Data sources can include:
- HTTP paths, query strings, headers, cookies, and request bodies.
- JSON, XML, YAML, CSV, multipart uploads, and file archives.
- Message queues, event streams, webhooks, and callbacks.
- Data retrieved from databases, caches, search indexes, or data warehouses.
- Metadata from cloud, containers, orchestration, and service discovery.
- Environment variables, command-line arguments, and configuration files.
- Data entered by administrators or operators.
- Content from SaaS, partner APIs, plugins, packages, or model outputs.
- Stored data from earlier requests reused in background jobs.

Sinks can include:
- SQL/NoSQL query execution.
- Shells, process launchers, or operating system commands.
- Dynamic code execution, `eval`, or script engines.
- HTML/JavaScript/CSS/URL rendering.
- Template or expression engines.
- LDAP, XPath, or search queries.
- HTTP headers, responses, redirects, or protocol messages.
- Spreadsheet exports or document generation.
- XML parsers, deserializers, and parsers supporting external resources.

### 2.1. Consequences

- Reading or modifying data beyond granted permissions.
- Bypassing authentication or authorization.
- Executing commands under the application's identity.
- Reading secrets, files, or process environments.
- Hijacking user sessions or manipulating user interfaces.
- Sending requests to internal systems via processing components.
- Corrupting responses, caches, or protocols.
- Creating malicious stored data triggered when others view it.
- Corrupting data or causing service disruption.

### 2.2. Module context

Reducing injection requires combining asset, entry-point, data-flow, and trust-boundary inventories. Each source must connect to its corresponding sinks and owners to prioritize hardening, scoped testing, and change tracking.

## 3. Source-to-sink model

Injection analysis starts at the **source** (data origin) and traces to the **sink** (where data is interpreted).

- **Source:** where data enters, such as request parameters, uploads, queues, or configurations.
- **Transformation:** decoding, normalization, concatenation, serialization, template rendering, or formatting.
- **Validation:** checking type, range, syntax, and business rules.
- **Sanitization/encoding:** converting data into a safe representation for a specific context.
- **Sink:** the API or interpreter consuming the data.
- **Trust boundary:** a point where identity, privilege, network, or trust level changes.
- **Evidence:** code paths, data flows, test cases, logs, and versions.

~~~mermaid
flowchart LR
    S[Untrusted source] --> N[Normalize and validate]
    N --> T[Application transformation]
    T --> B{Interpreter boundary}
    B -->|Unsafe concatenation| U[Query / command / template]
    B -->|Safe parameter or API| P[Data remains data]
    U --> X[Unexpected interpretation]
    P --> Y[Expected processing]
    X --> R[Security impact]
    Y --> O[Expected result]
~~~

This diagram illustrates the principle. Validation can catch invalid input, yet it does not replace parameterization or contextual encoding at the sink.

### 3.1. Sources are not always direct users

Data from databases, queues, or partners may originate from earlier users. Once stored and reused, data must still be treated as untrusted unless provenance and validation guarantees hold.

### 3.2. Sinks can reside in other services

An application may forward input over a message broker to a worker, which then invokes a shell or queries a database. Trace sources across asynchronous flows and downstream services.

### 3.3. One input can reach multiple sinks

A filename may be used in a filesystem path, log, SQL metadata, and HTTP header. Each sink requires its own control; HTML-safe encoding does not protect shells or SQL.

## 4. Common Weakness Enumeration and mapping approach

**Common Weakness Enumeration (CWE)** is a classification system for software and hardware weaknesses. CWE helps group findings, describe root causes, compare findings, and track remediation.

Injection has a general weakness alongside specialized weaknesses per interpreter or context.

| CWE | Common weakness name | Context |
|---|---|---|
| CWE-74 | Improper Neutralization of Special Elements in Output Used by a Downstream Component (Injection) | General injection family |
| CWE-77 | Improper Neutralization of Special Elements used in a Command | Command construction |
| CWE-78 | Improper Neutralization of Special Elements used in an OS Command | OS command injection |
| CWE-79 | Improper Neutralization of Input During Web Page Generation (XSS) | HTML/browser output |
| CWE-89 | Improper Neutralization of Special Elements used in an SQL Command | SQL injection |
| CWE-90 | Improper Neutralization of Special Elements used in an LDAP Query | LDAP injection |
| CWE-93 | Improper Neutralization of CRLF Sequences | CRLF injection |
| CWE-94 | Improper Control of Generation of Code (Code Injection) | Dynamic code generation |
| CWE-95 | Improper Neutralization of Directives in Dynamically Evaluated Code | Eval injection |
| CWE-116 | Improper Encoding or Escaping of Output | Context encoding/escaping |
| CWE-643 | Improper Neutralization of Data within XPath Expressions | XPath injection |
| CWE-917 | Improper Neutralization of Special Elements used in an Expression Language Statement | Expression-language injection |
| CWE-943 | Improper Neutralization of Special Elements in Data Query Logic | NoSQL/query injection |
| CWE-1236 | Improper Neutralization of Formula Elements in a CSV File | CSV/formula injection |
| CWE-1336 | Improper Neutralization of Special Elements Used in a Template Engine | Server-side template injection |

CWE names and relationships can evolve across catalog versions. When creating formal findings, cross-check the CWE version adopted by your organization and choose the most specific weakness backed by evidence.

### 4.1. CWE-74 is the general category

CWE-74 describes improper neutralization in output interpreted by a downstream component. Use a specialized weakness whenever sufficient evidence exists for the interpreter, such as SQL, OS commands, or template engines.

### 4.2. CWE-20 and CWE-116 are related weaknesses

- CWE-20 (Improper Input Validation) relates when input is not checked per requirements.
- CWE-116 (Improper Encoding or Escaping of Output) relates when data is not encoded/escaped appropriately for its context.

Do not assign CWE-20 to every injection merely because input lacked validation. Identify the direct root cause and the weakness matching the sink.

### 4.3. Mapping is not based solely on payloads

Do not pick a CWE simply because a test string contained special characters. Prove that input can alter the interpreter's grammar or semantics and create a security impact.

## 5. Workflow for mapping an injection finding

Apply a consistent workflow to map from evidence to CWE.

### Step 1: Identify asset and behavior

Record the affected application, endpoint/job, data store, or resource and its expected behavior.

### Step 2: Identify source

Record the field, parameter, file, message, header, or configuration generating the data. Identify which principals can control the source.

### Step 3: Trace transformations

Record decoding, normalization, concatenation, escaping, serialization, and mapping across services. Identify where validation or encoding is applied.

### Step 4: Identify sink and interpreter

For example: database driver, shell, template engine, browser parser, LDAP server, or spreadsheet consumer. Record version and called API where possible.

### Step 5: Determine how data alters grammar

Compare behavior between valid input fixtures and safe test fixtures. Determine whether input alters query, command, markup, or expression structure.

### Step 6: Assess security impact

Evaluate confidentiality, integrity, availability, authorization boundaries, and blast radius. Never exaggerate impact without supporting evidence.

### Step 7: Select CWE

Pick the most specific weakness supported by evidence. Use the general CWE when details remain insufficient to classify deeper, and explicitly note uncertainty.

### Step 8: Document remediation

State sink controls, required validation, runtime privileges, regression tests, and accountable owner.

### 5.1. Sample finding record

| Field | Content |
|---|---|
| Finding ID | Finding identifier |
| Asset/component | Service, endpoint, or job |
| Source | Controllable input |
| Transformation | Processing steps |
| Sink/interpreter | API or parser receiving input |
| Trust boundary | Involved boundary |
| Evidence | Code path, test, and observed behavior |
| Primary CWE | Most specific weakness |
| Related CWE | Causal/related weakness if any |
| Impact | Affected data, privileges, or services |
| Root cause | Why data/control were mixed |
| Remediation | Parameterize, safe API, encode, or redesign |
| Regression test | Test preventing recurrence |
| Owner/status | Assignee and status |

## 6. SQL injection — CWE-89

SQL injection occurs when input alters the structure of a SQL query sent to a database. The cause is usually string-concatenating input into SQL or unsafely building query fragments.

### 6.1. Attack surface

- Search, filtering, sorting, and pagination.
- Login or account lookup.
- Report builders and exports.
- Admin consoles.
- Dynamic table/column selection.
- Stored procedures executing dynamic SQL.
- Background jobs and import pipelines.
- ORM raw queries or query-builder escape hatches.

### 6.2. Anti-pattern example

~~~java
String sql = "SELECT id, name FROM users WHERE email = '" + email + "'";
Statement statement = connection.createStatement();
ResultSet rows = statement.executeQuery(sql);
~~~

Input is concatenated directly into SQL text. If input can alter grammar, the database may interpret part of the data as a SQL expression.

### 6.3. Parameterized queries

~~~java
String sql = "SELECT id, name FROM users WHERE email = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, email);
ResultSet rows = statement.executeQuery();
~~~

Parameterization separates values from SQL syntax. The database driver handles values strictly as data per its protocol/API.

### 6.4. Dynamic identifiers

Parameters generally cannot substitute for table names, column names, or keywords. For sort fields or report dimensions:
- Use enums or allowlist mappings from input to fixed identifiers.
- Never interpolate arbitrary identifiers into queries.
- Check permissions on selected fields/datasets.
- Never let users control arbitrary SQL fragments.

### 6.5. ORMs do not automatically eliminate SQL injection

ORMs usually parameterize standard query APIs, yet raw SQL, string interpolation, dynamic order clauses, and custom expressions still carry risk. Review actual code paths.

### 6.6. CWE mapping

- Primary: CWE-89 when input alters SQL command structure.
- Related: CWE-20 if missing validation is an additional cause; CWE-116 if encoding/neutralization fails in relevant contexts.
- Never assign CWE-89 to every query bug; prove injection into SQL grammar.

## 7. OS command injection — CWE-78 and CWE-77

Command injection occurs when untrusted data is spliced into a command parsed by a shell or command interpreter.

### 7.1. Attack surface

- Process launches from web applications.
- Image/document converters.
- Archive extraction and compression.
- Git, compilers, package managers, or backup tools.
- Diagnostic utilities and network tools.
- Automation scripts and CI jobs.
- Filenames or paths passed into commands.
- Admin features running tools based on input.

### 7.2. Distinguishing CWE-77 and CWE-78

CWE-77 describes improper neutralization in commands generally. CWE-78 focuses specifically on OS commands. Pick the specific mapping based on the command sink and catalog version.

### 7.3. Safe process APIs

~~~python
import subprocess

subprocess.run(
    ["/usr/bin/convert", "--", input_path, output_path],
    shell=False,
    check=True,
    timeout=20
)
~~~

This example passes executable and arguments separately without constructing a shell command string. Still verify paths, executables, file permissions, option behavior, and output directories per policy.

### 7.4. If a shell must be invoked

Avoid whenever an equivalent API exists. If unavoidable:
- Identify the specific shell and its grammar.
- Use a reliable quoting API tailored to that shell.
- Validate against an allowlist.
- Never let input dictate arbitrary executables or options.
- Run with least-privilege identity and filesystem permissions.
- Enforce timeouts, resource limits, and output caps.

### 7.5. PATH and executable resolution

Use absolute paths or a controlled `PATH` environment. Never place user-writable directories ahead of trusted binaries. Avoid inheriting untrusted runtime/loader environment variables.

## 8. Code injection and eval injection — CWE-94, CWE-95

Code injection occurs when data enters source code or runtime expressions and executes as code.

### 8.1. Attack surface

- `eval` or dynamic script execution.
- Expression engines.
- Plugin or rule engines.
- Dynamic query builders.
- Runtime compilation.
- Template expressions.
- User-defined formulas or workflows.
- Automation scripts and notebooks.

### 8.2. CWE-94

CWE-94 relates to improper control over code generation. Evaluate this CWE if input influences source or generated code that is then executed.

### 8.3. CWE-95

CWE-95 focuses on directives in dynamically evaluated code. Passing user-controlled expressions into `eval`-like APIs warrants investigation under this category.

### 8.4. Never use eval for data

Instead of evaluating strings as code:
- Use a parser for the specific data format.
- Use a constrained expression language with a strict grammar and function allowlist.
- Represent rules as ASTs or structured data.
- Disable file/network/process capabilities if the engine supports sandboxing.
- Cap CPU, memory, execution time, and recursion.
- Never grant broad-privilege secrets or identities to the evaluator.

### 8.5. Deserialization is a related weakness

Unsafe deserialization is usually classified separately, such as CWE-502. It can lead to code execution depending on runtime and gadget chains, yet should not automatically receive CWE-94 when the root cause is deserialization. Record the direct weakness and proven impact.

## 9. Cross-site scripting — CWE-79

Cross-site scripting (XSS) occurs when untrusted data enters a web page and the browser interprets it as HTML, script, or executable content.

### 9.1. Common forms

- Reflected XSS: request input is immediately echoed into the response.
- Stored XSS: input is persisted and displayed to other users.
- DOM-based XSS: client-side code writes input into an unsafe DOM sink.
- Context-specific XSS: flaws occurring inside HTML, attribute, URL, JavaScript, or CSS contexts.

### 9.2. Attack surface

- Search results and error messages.
- Comments, profiles, support tickets, and rich text.
- Admin dashboards and log viewers.
- HTML emails or reports.
- Client-side route/query parameters.
- Markdown renderers and syntax highlighters.
- Third-party widgets or message previews.

### 9.3. Contextual output encoding

Encoding must match the exact output position:
- HTML text nodes.
- HTML attributes.
- URL components.
- JavaScript strings/data.
- CSS values.
- DOM APIs.

Never apply one generic escape function across all contexts.

### 9.4. Safe DOM APIs

~~~javascript
const label = document.querySelector("#result");
label.textContent = untrustedValue;
~~~

`textContent` inserts data as a text node rather than asking the browser to parse markup. Avoid writing untrusted data to `innerHTML` without a sanitizer designed and tested for HTML contexts.

### 9.5. HTML sanitizers and Trusted Types

If business needs require rich HTML, use an actively maintained sanitizer enforcing element/attribute/protocol allowlists. Trusted Types help restrict dangerous sinks in supported applications. Content Security Policy provides defense-in-depth, not a replacement for output encoding.

### 9.6. CWE mapping

Primary is typically CWE-79. CWE-116 can describe the root cause of improper encoding/escaping. Add related CWEs only when backed by independent evidence.

## 10. LDAP injection — CWE-90

LDAP injection occurs when input alters the structure of an LDAP search filter or distinguished name (DN).

### 10.1. Attack surface

- Directory logins and user lookups.
- Group membership lookups.
- Search/filter endpoints.
- Provisioning and synchronization.
- Admin tools managing directories.

### 10.2. Prevention

- Use LDAP APIs supporting safe parameter/filter builders.
- Escape per exact context: filter assertion values differ from DN components.
- Never build filters via string concatenation.
- Restrict searchable attributes using an allowlist.
- Separate authentication and authorization.
- Run directory queries with a least-privilege read-only service account.
- Never return detailed directory errors to clients.

### 10.3. Mapping

CWE-90 fits when input alters LDAP query/filter structure. Specify whether the sink is a filter or DN since escaping and semantics differ.

## 11. NoSQL and query logic injection — CWE-943

NoSQL injection occurs when input alters query logic in document databases or other query engines.

### 11.1. Attack surface

- JSON requests passed directly as query objects.
- Client-supplied filter/sort expressions.
- Arbitrary query operators or selectors.
- Aggregation pipelines.
- Search query DSLs.
- Dynamic field paths.

### 11.2. Common causes

Applications assume JSON is harmless data and forward entire client objects straight to database drivers. However, query APIs can interpret special keys/operators as query logic.

### 11.3. Prevention

- Construct query objects server-side from schemas and field allowlists.
- Validate types and structures; reject arbitrary operators.
- Use safe driver APIs and query builders.
- Never pass raw request objects directly as filters.
- Restrict operators, aggregation stages, and collection access.
- Enforce authorization and tenant filters server-side.

### 11.4. Mapping

CWE-943 is the general mapping for injection into data query logic. Explicitly document the engine, operators, input, and altered query structure.

## 12. XPath and XML-related weaknesses

### 12.1. XPath injection — CWE-643

XPath injection occurs when input alters an XPath expression used to query an XML document.

Prevention:
- Use APIs supporting variable binding where available.
- Avoid concatenating input into XPath expressions.
- Allowlist dynamic node names or paths.
- Restrict documents and access rights.
- Enforce authorization before returning nodes.

### 12.2. XML injection and parser behavior

XML can contain markup, entities, and nested structures. When applications concatenate XML strings unsafely, data can alter document structure. Use XML serializers instead of string concatenation and validate against appropriate schemas.

### 12.3. XXE is not synonymous with all XML injection

XML External Entity (XXE) is classified separately as CWE-611 (Improper Restriction of XML External Entity Reference). This occurs when parsers permit external entity resolution, potentially causing file reads or outbound requests. Disable DTDs/external entities per parser and use case; restrict network egress. Do not assign CWE-643 when the sink is an XML parser external entity rather than an XPath expression.

## 13. Template injection — CWE-1336

Server-side template injection occurs when untrusted data is processed as template source or directives rather than template data alone.

### 13.1. Attack surface

- Email/report template editors.
- CMSs and document generation.
- User-defined notifications.
- Invoice or PDF rendering.
- Workflow/rule templates.
- Plugins or extensions.
- Dynamic templates loaded from databases.

### 13.2. Template data versus template source

Template source should be controlled by developers or authorized authors. User data is passed through defined context variables.

Never concatenate user input into source strings and compile/render them as templates. If business requirements permit user-authored templates, apply a sandbox with function/object allowlists, resource caps, and no unneeded filesystem/network/process access.

### 13.3. Autoescaping

Autoescaping protects certain output contexts yet does not protect every context or every template engine. Identify engine, version, escaping mode, and filters. Never disable autoescaping to fix display issues without security review.

### 13.4. Mapping

CWE-1336 fits special elements inside a template engine being interpreted improperly. Expression-language injection may relate to CWE-917 depending on engine and root cause.

## 14. Expression-language injection — CWE-917

Expression-language injection occurs when input enters expressions evaluated by an engine capable of accessing runtime objects, functions, or contexts.

Examples include:
- Java Expression Language.
- Spring Expression Language.
- Unified Expression Language.
- Rule engines or workflow expressions.
- BI formulas or policy evaluators.

Prevention:
- Never evaluate user-submitted expressions in broad-privilege contexts.
- Use constrained expression grammars and type-checking parsers.
- Allowlist accessible properties/functions.
- Never expose application context, filesystem, network, or reflection unnecessarily.
- Cap CPU, memory, recursion, and execution time.
- Version expressions and audit creators/editors.

Choose CWE-917 when the weakness involves improper neutralization inside an expression-language statement. If the engine compiles template source or code, evaluate CWE-1336 or CWE-94 per exact root cause.

## 15. HTTP header and CRLF injection — CWE-93/CWE-113

CRLF injection occurs when carriage-return/line-feed characters are mishandled, altering header or line boundaries in a protocol.

### 15.1. Attack surface

- Response headers built from user input.
- Redirect locations.
- Cookies or filenames inside `Content-Disposition`.
- Proxy/header forwarding.
- Log formats and line-oriented protocols.
- Email headers or message metadata.

### 15.2. Prevention

- Use framework response/header APIs rather than string assembly.
- Reject CR/LF and control characters in header values per grammar.
- Validate URLs and redirect destinations.
- Never allow clients to set security headers directly.
- Use structured logging rather than line concatenation.
- Verify proxies and frameworks normalize headers properly.

CWE-93 maps general CRLF sequences; CWE-113 targets HTTP response splitting. Pick based on sink and observed behavior.

## 16. CSV and spreadsheet formula injection — CWE-1236

CSV injection occurs when exported CSV data contains cells interpreted as formulas rather than text by spreadsheet applications.

### 16.1. Attack surface

- Report exports.
- Transaction/customer list downloads.
- Admin audit exports.
- Data warehouse extracts.
- Files opened in spreadsheet tools.
- Integrations sending CSVs to partners.

### 16.2. Prevention

- Identify consumers and spreadsheet behavior.
- Encode/neutralize formula markers per consumer policy.
- Quote fields per CSV grammar; note that CSV quoting alone does not neutralize formulas.
- Prefix or convert cells to text as required for compatibility.
- Avoid corrupting legitimate data or creating false assurance.
- Test with supported spreadsheet consumers.
- Where possible, use formats with explicit cell typing and mark cells as text.

CWE-1236 applies to unneutralized formula elements in CSVs. Document exported data, consumers, and test verification.

## 17. Injection across other interpreters and parsers

Not every injection maps to one common specialized CWE. Identify the exact interpreter and find the matching catalog weakness.

Contexts can include:
- Search engine query syntax.
- Regular expressions (ReDoS is a distinct availability weakness, not automatically injection).
- Shell-like configurations.
- Build tools and CI expressions.
- Policy languages.
- URL/redirect parsers.
- Mail headers and MIME.
- Document formats or markup processors.
- Log queries and SIEM searches.
- GraphQL filters or custom query DSLs.

### 17.1. Search query injection

Use query-builder APIs and restrict fields, operators, and scopes. Never concatenate raw user query syntax into search backends without a strict parser/allowlist.

### 17.2. Regular expressions

User-controlled regexes can trigger catastrophic backtracking (ReDoS). That is an availability flaw requiring separate evaluation rather than blindly assigning an injection CWE. Use safe regexes, timeouts, length caps, and suitable engines.

### 17.3. Build/CI expressions

Pipeline expressions can access secrets, context, or commands. Never pass untrusted branch names, commit messages, or PR metadata into unescaped expressions/commands. Isolate untrusted jobs from secret-holding jobs.

### 17.4. Custom DSLs

If building a DSL, define a small grammar, formal parser, type system, and capability allowlist. Avoid implementing parsers via chained regexes or `eval`.

## 18. Injection and related weaknesses

A finding may involve multiple weaknesses, yet root causes must be separated from consequences.

| Weakness | Relation to injection | Notes |
|---|---|---|
| CWE-20 Input Validation | May be a contributing cause | Validation does not replace parameterization |
| CWE-116 Output Encoding/Escaping | May be root cause or missing control | Encoding must fit the exact context |
| CWE-74 Injection | General category | Use when details are insufficient or per mapping policy |
| CWE-502 Deserialization of Untrusted Data | Related to interpreters/object construction | Classify separately if deserialization is the root cause |
| CWE-611 XXE | Parser external entities | Distinct from XPath injection |
| CWE-918 SSRF | Server-side requests to unintended destinations | Usually a separate weakness; may co-occur in URL flows |
| CWE-400 Uncontrolled Resource Consumption | Availability impact/weakness | E.g., queries or regexes exhausting resources |
| CWE-862 Missing Authorization | May combine with injection | Injection may bypass controls; log separately if authz is independently absent |
| CWE-287 Improper Authentication | May be an impact | Assign only with independent authentication weakness evidence |

### 18.1. Primary and related weaknesses

The primary CWE describes the direct root cause. Related CWEs are added only for distinct or clearly contributing weaknesses. Avoid stacking CWEs merely to make findings look more severe.

### 18.2. CWE, CVE, and CVSS

- CWE classifies weakness types.
- CVE identifies a specific vulnerability in a product or version.
- CVSS estimates vulnerability severity per vector and standard version.

Never treat CWE IDs as CVE IDs or severity scores.

## 19. Common root causes

- Concatenating input into queries or commands.
- Using raw-expression APIs when safe APIs exist.
- Failing to separate data from control.
- Choosing wrong-context encoding or encoding too early/late.
- Validating solely with character blocklists.
- Trusting data from databases or internal services.
- Failing to control dynamic identifiers, sort keys, or field names.
- Letting users supply templates/source/expressions in broad-privilege runtimes.
- Disabling autoescaping or parser hardening.
- Invoking shells when direct process APIs suffice.
- Using overly privileged shared service accounts.
- Lacking regression tests for sinks.
- Failing to track library/framework versions and security advisories.

### 19.1. Why blocklists usually fail

Blocklists try to guess every way input can express dangerous syntax. Differences in encoding, Unicode, nested parsing, normalization, and parser versions leave blocklists incomplete. Grammar-based allowlists and safe APIs hold up far better.

### 19.2. Decode/normalize order

One layer may validate before another layer decodes or normalizes, creating discrepancies between the validated string and what the interpreter receives. Define clear canonicalization and validate at the right boundary.

### 19.3. Double encoding

Data may be encoded multiple times and decoded downstream. Never assume an escaped string stays safe across all components. Each sink must receive a representation suited to its exact context.

## 20. Prevention by design principles

### 20.1. Separating data from control

Prefer parameterized APIs, prepared statements, process argument arrays, ASTs, or structured APIs. Never assemble source code/queries/commands via string concatenation with untrusted input.

### 20.2. Contextual encoding

Encode immediately prior to the sink according to exact grammar: HTML text, HTML attribute, JavaScript, CSS, URL, shell, or protocol. Never reuse encoded values in a different context.

### 20.3. Allowlists

For fields, identifiers, operations, sort keys, template functions, and destinations, define permitted sets. Reject anything outside business grammar.

### 20.4. Schema and type validation

Verify types, lengths, ranges, encodings, nesting depth, enums, and business rules. Validation cuts down invalid input yet does not replace safe sink APIs.

### 20.5. Safe APIs

Use database driver parameters, DOM text APIs, non-shell process APIs, XML serializers, and template data binding. Verify that the API genuinely parameterizes/encodes your target context.

### 20.6. Least privilege

Database accounts, process identities, template runtimes, and service accounts hold minimum rights. Should injection occur, limited privileges reduce blast radius.

### 20.7. Defense in depth

Combine validation, safe APIs, authorization, network restrictions, sandboxes, monitoring, and regression tests. Never rely on a single filter or WAF in place of fixing root causes.

## 21. Context-specific encoding and escaping

Encoding makes sense only when the output context is known.

| Context | Handling approach |
|---|---|
| SQL value | Parameterized query |
| SQL identifier | Allowlist mapping; driver-specific identifier API if supported |
| Shell argument | Process API with argument array; avoid shells |
| HTML text | HTML text encoding or `textContent` |
| HTML attribute | Attribute encoding and attribute allowlist |
| JavaScript data | Serialize via JSON-safe mechanism; avoid string concatenation |
| URL component | URL component encoding and destination validation |
| CSS value | Property/value allowlist; avoid dynamic stylesheet source |
| LDAP filter | Grammar-accurate LDAP filter escaping/API |
| XPath | Variable binding or safe query API |
| Template | Trusted template source, data binding, and sandbox |
| HTTP header | Framework API and validation per header grammar |
| CSV | CSV quoting plus formula neutralization per consumer |

### 21.1. Encode at point of use

Never pre-encode every input upon receipt. One value may be stored as raw data and rendered across multiple contexts. Encode at the exact output sink and keep canonical data separate.

### 21.2. Never use HTML escaping for SQL or shells

Encoding does not transfer across contexts. HTML entities do not make SQL parameters safe; shell quoting does not protect HTML.

### 21.3. Sanitization has limits

Sanitizers require defined grammars, allowed constructs, and consumers. An HTML sanitizer is not a sanitizer for JavaScript, CSS, SQL, or template sources.

## 22. Controlling authorization and blast radius

Injection often leverages application privileges. Therefore, prevention ties closely to access control.

- Database roles access only required schemas/tables.
- Queries enforce tenant scoping server-side.
- Service processes run non-root whenever possible.
- Shell/process tools lack write access across the entire filesystem.
- Template engines lack unneeded filesystem/network capabilities.
- Egress allowlists constrain workloads.
- Secrets are scoped per workload and short-lived where appropriate.
- Exports and bulk reads enforce scope, quotas, and audits.
- Error responses never disclose queries, paths, or secrets.

### 22.1. Database privileges

Separate read, write, migration, and admin roles. Runtime applications do not need `CREATE USER`, `DROP DATABASE`, or instance-wide admin rights unless business needs demand them.

### 22.2. Process isolation

Run processes in dedicated containers/users, restricting filesystems, syscalls, networks, and resources per platform. Sandboxing limits impact rather than replacing injection removal.

### 22.3. Authorization before and after queries

Check permissions before performing actions; queries must also bind resources/tenants accurately. Never rely solely on a user being logged in or knowing an object ID.

## 23. Error handling and observability

Errors can expose queries, commands, templates, filesystem paths, schemas, or library versions. Logging itself can also create additional injection sinks.

### 23.1. Client responses

Return generic messages and correlation IDs. Never return stack traces, SQL text, command lines, template source, or internal paths to clients.

### 23.2. Internal logs

Log component, operation, outcome, principal, resource, and correlation ID. Redact sensitive inputs and never log raw secrets.

### 23.3. Log injection

Inputs containing CR/LF or control characters can corrupt log structure. Use structured logging and encode fields for the log format; this is a distinct context from HTTP header injection.

### 23.4. Alerts

Monitor anomalous parser/query errors, query syntax errors, unexpected process spawns, template compilation errors, abnormal egress, and repeated validation failures.

### 23.5. WAF and runtime protection

WAF/IAST/RASP can catch certain patterns or execution paths yet suffer false positives/negatives. Use them as defense-in-depth and verify coverage; remediation still requires fixing source/sink paths.

## 24. Static analysis, taint analysis, and code review

Static Application Security Testing (SAST) finds source-to-sink paths and dangerous APIs. Taint analysis tracks untrusted data from sources through transformations to sinks.

### 24.1. Taint sources

- Request parameters/headers/cookies/bodies.
- File uploads and archive metadata.
- Queue/event payloads.
- Attacker-controllable environment/configuration settings.
- Database fields of untrusted origin.
- External API responses.
- User-generated content.

### 24.2. Taint sinks

- SQL query execution.
- Shell/process execution.
- `eval`/script engines.
- HTML/DOM insertion.
- Template compilation/rendering with untrusted sources.
- LDAP/XPath/search queries.
- HTTP headers/redirects.
- CSV exports.

### 24.3. Sanitizers and safe transformations

Verify which sanitizers and contexts the tool recognizes. A sanitizer for HTML text must never be marked safe for JavaScript or SQL.

### 24.4. Code review

Inspect call sites, wrappers, framework helpers, and downstream APIs. An abstraction named "safe" does not prove its implementation actually is; inspect parameter binding and escaping behavior.

### 24.5. False positives/negatives

- False positives: tools miss parameterization or uncontrollable data.
- False negatives: sources passing through queues/databases, custom wrappers, or dynamic calls left unmodeled.
- Verify via code paths and tests; document suppression rationale and reviewers.

## 25. Dynamic testing and verification

Dynamic Application Security Testing (DAST) and integration testing confirm runtime behavior. Test strictly in labs, staging, or approved targets.

### 25.1. Preparation

- Scope hosts, endpoints, accounts, and testing windows.
- Test principals and synthetic data fixtures.
- Backups/rollbacks for test data.
- Rate limits and request caps.
- Logging and points of contact.
- Never use real secrets or customer data as payloads.

### 25.2. Test cases

- Valid inputs continue working properly.
- Inputs with special characters are treated strictly as data.
- Query structures do not change based on input.
- Process launchers never invoke shells or executables outside allowlists.
- Template inputs are never compiled as source.
- HTML outputs produce no executable markup.
- LDAP/XPath/NoSQL queries preserve intended structures.
- Headers reject control characters violating policy.
- CSVs open safely as text in supported spreadsheets.
- Errors never disclose implementation details.

### 25.3. Regression

Each fixed finding needs tests reproducing the root cause alongside valid input tests. Check all code paths sharing the same wrapper or helper.

### 25.4. Fuzzing

Fuzz input parsers and boundaries under resource caps. Watch for crashes, timeouts, parser divergence, and unexpected execution. Fuzzing requires isolation and corpora free of real data.

## 26. Common weakness mapping matrix

The table below gives starting points for CWE selection. Final mappings must rest on evidence, catalog version, and root cause.

| Injection family | Suggested CWE mapping | Sink to prove | Primary control |
|---|---|---|---|
| Generic injection | CWE-74 | Downstream interpreter | Separate data/control |
| Command construction | CWE-77 | Command parser | Safe process API |
| OS command | CWE-78 | Shell/OS command | No shell, separate args |
| Cross-site scripting | CWE-79 | Browser HTML/JS context | Contextual encoding, safe DOM |
| SQL injection | CWE-89 | SQL execution | Parameterized query |
| LDAP injection | CWE-90 | LDAP filter/DN | LDAP-safe API/escaping |
| CRLF injection | CWE-93 | Line/header parser | Reject control chars, structured API |
| HTTP response splitting | CWE-113 | HTTP response headers | Header API, validation |
| Code injection | CWE-94 | Runtime code generation | Do not generate code from input |
| Eval injection | CWE-95 | Dynamic evaluation | Avoid eval, restricted DSL |
| Output encoding weakness | CWE-116 | Output context | Contextual encoding |
| XPath injection | CWE-643 | XPath evaluator | Variable binding |
| Expression-language injection | CWE-917 | EL interpreter | Restricted expression API |
| NoSQL/query injection | CWE-943 | Query logic | Server-built query schema |
| CSV formula injection | CWE-1236 | Spreadsheet formula parser | Formula neutralization |
| Template injection | CWE-1336 | Template engine | Trusted source, data binding |

### 26.1. Mapping examples

**Finding A:** An API accepts an email and concatenates it straight into a SQL `WHERE` clause. The sink is SQL execution; primary CWE is CWE-89.

**Finding B:** A worker splices a filename into a shell command and spawns a process. The sink is an OS command interpreter; primary CWE is CWE-78, or CWE-77 per organizational taxonomy.

**Finding C:** Comments are stored and rendered via raw HTML insertion. The sink is the browser HTML parser; primary CWE is CWE-79.

**Finding D:** Users can edit template source rendered server-side at runtime. The sink is a template engine; evaluate CWE-1336 or CWE-917 depending on engine and root cause.

**Finding E:** Report exports contain cell values interpreted as formulas by spreadsheets. The sink is the spreadsheet consumer; evaluate CWE-1236.

### 26.2. Avoiding over-mapping

One input may flow to multiple sinks, yet each finding requires specific description. Never attach every injection CWE to one bug without corresponding evidence.

## 27. Risk prioritization

Severity depends on more than injection type. Evaluate exploitability, required privileges, exposure, impact, and blast radius.

| Factor | Question |
|---|---|
| Reachability | Which networks or users can invoke the sink? |
| Controllability | How much of the input can attackers control? |
| Interpreter | Does the sink execute code/commands or only parse data? |
| Privilege | What permissions does the process/database identity hold? |
| Data sensitivity | Which data can be read or altered? |
| Scope | Single tenant or multi-tenant? |
| Network | Can internal systems be reached? |
| Persistence | Can payloads be stored to trigger later? |
| Detectability | Are audits and alerts adequate? |
| Compensating controls | Do sandboxes, allowlists, or isolation exist? |

### 27.1. Context matters

SQL injection on an internal endpoint can still be critical if the process holds read rights across multiple tenants. XSS in an admin console can carry high impact if privileged users view attacker-controlled content.

### 27.2. Do not judge solely by payloads

A benign test string failing to trigger impact does not prove the sink is safe. Inspect grammar, paths, identities, and interpreter behavior.

## 28. Remediation workflow

### Step 1: Confirm root cause

Identify source, transformation, sink, interpreter, and CWE. Record code paths and versions.

### Step 2: Select root control

- SQL: parameterized queries.
- Command: process APIs with argument arrays and shell disabled.
- XSS: contextual output encoding, safe DOM APIs, and suitable sanitizers.
- LDAP/XPath: variable binding or grammar-accurate escaping APIs.
- NoSQL: server-built query objects.
- Template/EL: trusted sources, data binding, and sandboxes.
- HTTP headers: framework APIs and validation.
- CSV: formula neutralization matched to consumers.

### Step 3: Reduce privileges and exposure

Narrow database roles, process identities, filesystems, network egress, template capabilities, and data access.

### Step 4: Handle persisted copies and downstream consumers

If payloads were stored, locate records, events, caches, logs, exports, and reports that could trigger when read/rendered. Clean or delete per retention and incident policies.

### Step 5: Add regression tests

Test both simulated malicious inputs and valid inputs. Test shared wrappers and downstream consumers.

### Step 6: Deploy and verify

Monitor error rates, latency, query behavior, process spawns, output encoding, and security alerts. Confirm remediation on the exact running version.

### Step 7: Update mappings and inventory

Record CWE, root cause, affected flows, owner, fix version, test evidence, and residual risk.

## 29. Real-world example: product search API

An API receives `searchTerm`, `sortBy`, and `pageSize` from clients. The backend queries a database and returns results to the frontend.

Assessment:
1. **Source:** JSON body from browser.
2. **Identity:** authenticated user; tenant derived from verified token.
3. **Validation:** `searchTerm` has type/length caps; `pageSize` is range-checked; `sortBy` matches an allowlist.
4. **Sink:** database query constructed via prepared statements or parameterized query builders.
5. **Dynamic identifier:** `sortBy` maps to fixed column names; never raw string concatenation.
6. **Authorization:** query enforces server-side tenant scoping and returns only permitted fields.
7. **Output:** response DTO does not serialize raw database entities.
8. **Browser:** frontend renders product names via text APIs, never raw HTML.
9. **Logging:** log query ID and duration; never log raw payloads or secrets.
10. **Testing:** fixtures test inputs containing quotes, special characters, oversized lengths, and non-allowlisted sort keys.
11. **CWE mapping:** if SQL grammar can be altered by input, record CWE-89; if HTML responses can execute script, assess CWE-79 separately.
12. **Monitoring:** alert on unusual query errors, bulk reads, and rate limit breaches.

The expected result is that input supplies only permitted values without controlling query structure or browser parsing.

## 30. Preventive code examples by context

### 30.1. SQL parameters

~~~python
cursor.execute(
    "SELECT id, display_name FROM customer WHERE email = %s",
    (email,)
)
~~~

Placeholder syntax depends on the database driver. Never string-format SQL values.

### 30.2. Process invocation

~~~python
import subprocess

subprocess.run(
    ["/usr/bin/report-tool", "--input", input_file],
    shell=False,
    check=True,
    timeout=15
)
~~~

Fixed executable, separated arguments, and finite timeout. Still validate `input_file`, file permissions, and the tool's option parsing.

### 30.3. Browser text output

~~~javascript
const output = document.querySelector("#message");
output.textContent = messageFromServer;
~~~

Data renders strictly as text. If rich HTML is required, use an evaluated sanitizer with an explicit allowlist.

### 30.4. Dynamic sort keys

~~~python
SORT_COLUMNS = {
    "created": "created_at",
    "name": "display_name",
    "amount": "total_amount",
}

column = SORT_COLUMNS.get(sort_key)
if column is None:
    raise ValueError("Unsupported sort field")

query = "SELECT id FROM orders ORDER BY " + column
~~~

Identifiers come from a fixed mapping. Sort directions require a separate allowlist as well; parameter binding typically covers values, not identifiers.

## 31. Controlled injection testing process

### Step 1: Scope

Record assets, endpoints, sources, sinks, environments, test accounts, windows, request caps, and allowed actions. Never test out-of-scope systems.

### Step 2: Data fixtures

Use synthetic data and canary values. Never put real credentials, PII, or customer data inside payloads.

### Step 3: Source mapping

Record where inputs enter and which principals control them. Trace inputs across APIs, queues, databases, and background jobs.

### Step 4: Sink mapping

Identify exact interpreters and APIs. Record frameworks, drivers, parsers, and versions.

### Step 5: Safe behavior tests

Confirm inputs are handled as data without altering grammar. You do not need to execute commands or access real data to prove lack of controls.

### Step 6: Authorization tests

Use test principals to verify queries and processes access only in-scope resources.

### Step 7: Error/log review

Verify responses do not leak queries/commands and logs omit sensitive payloads. Verify log structure cannot be altered by control characters.

### Step 8: Regression

Post-remediation, run positive and negative tests against exact code paths and versions.

### Step 9: Evidence

Retain redacted request fixtures, trace IDs, code locations, CWE mappings, test results, and fix versions. Never save harmful payloads or real secrets inside tickets.

## 32. Monitoring and detection

Monitoring helps detect attempted injection, successful exploitation, or misconfigurations.

### 32.1. Signals to monitor

- Database syntax errors or anomalous query patterns.
- Process spawns outside baselines.
- Command tools invoked with unusual arguments or paths.
- Template compilation/evaluation errors.
- Spikes in parser errors.
- HTML output sanitizer failures.
- Unusual LDAP/XPath/NoSQL query errors.
- HTTP header rejections or CRLF validation failures.
- Unusual CSV exports or files flagged by endpoint protection.
- Spikes in bulk reads, exports, or egress.
- Repeated requests from the same principal/IP or targeting the same endpoint.

### 32.2. Never log raw payloads in alerts

Log event type, source field, sink, principal, request ID, outcome, and candidate CWE. Redact inputs and secrets; store sensitive evidence in access-controlled systems when needed.

### 32.3. Detection does not replace prevention

WAFs or signatures can miss encodings, parser quirks, and business logic. Use detection to complement safe APIs and code fixes.

## 33. Incident response when injection is exploited

When evidence shows injection led to unauthorized access or execution:

### Step 1: Determine scope

Record applications, endpoints/jobs, sources, sinks, principals, timeframes, versions, data stores, and downstream dependencies.

### Step 2: Preserve evidence

Collect redacted request metadata, application/database audits, process events, network flows, trace IDs, and deployment history. Protect evidence from tampering/deletion.

### Step 3: Containment

Per incident commander:
- Pause affected endpoints/jobs if needed.
- Narrow or revoke potentially abused credentials.
- Block unneeded egress or process capabilities.
- Isolate suspected compromised workloads.
- Disable integrations or features with dangerous sinks per change/incident procedures.
- Preserve logs and copies needed for investigation.

### Step 4: Assess impact

Check which data was read/altered/deleted, which commands/processes executed, affected tenants/resources, and potentially exposed secrets. Never infer total impact from one request alone.

### Step 5: Remediate

Fix source-to-sink paths, adopt safe APIs, parameterize, apply contextual encoding, narrow privileges, and handle persisted payloads/copies per policy.

### Step 6: Recover

Deploy reviewed fixes, rotate potentially exposed credentials, verify data integrity, authorization, and monitoring. Monitor for regressions and downstream effects.

### Step 7: Lessons learned

Update CWE mappings, DFDs, test suites, secure coding guidelines, dependency inventories, and remediation owners.

## 34. Injection review checklist

- [ ] Sources, transformations, trust boundaries, and sinks are inventoried.
- [ ] Interpreters and grammars at every sink are identified.
- [ ] Data from users, queues, databases, and third parties is treated as untrusted appropriately.
- [ ] SQL values use parameterized queries/prepared statements.
- [ ] Dynamic SQL identifiers are selected from allowlists.
- [ ] ORM raw queries and stored procedures are reviewed.
- [ ] Process invocations avoid shells and pass arguments separately.
- [ ] Executable paths, `PATH`, working directories, and process identities are controlled.
- [ ] `eval` or dynamic code execution is never used with untrusted input.
- [ ] Template sources are controlled; user data binds separately.
- [ ] Expression engines enforce function/object allowlists and resource limits.
- [ ] LDAP filters/DNs use safe APIs or grammar-accurate escaping.
- [ ] XPath uses variable binding or safe APIs.
- [ ] XML parser hardening and XXE are evaluated separately.
- [ ] NoSQL queries are constructed server-side from schemas/allowlists.
- [ ] HTML/DOM output uses contextual encoding or safe DOM APIs.
- [ ] Rich HTML uses sanitizers with explicit allowlists and policies.
- [ ] Input-derived HTTP headers/redirects are validated against grammar.
- [ ] CSV exports neutralize formula markers per consumer.
- [ ] Logs use structured formats and handle control characters.
- [ ] Error responses never disclose queries, commands, templates, or paths.
- [ ] Database/process/template identities follow least privilege.
- [ ] Tenant and object authorization are enforced server-side.
- [ ] Egress, filesystems, and process capabilities are restricted.
- [ ] SAST/taint analysis and code reviews cover source-to-sink paths.
- [ ] DAST/fuzz tests use approved fixtures and scope.
- [ ] Each finding has an evidence-backed primary CWE and related CWEs.
- [ ] Regression tests are added per root cause.
- [ ] Monitoring detects anomalous parser/query/process behaviors.
- [ ] Incident response and evidence handling are defined.

## 35. Conclusion

Injection occurs when untrusted data can alter the syntax or behavior of a downstream interpreter. Accurate mapping requires tracing sources through transformations and trust boundaries to sinks, identifying affected grammars, and selecting the most specific evidence-backed CWE. CWE-74 covers the general family; SQL, OS commands, XSS, LDAP, XPath, expressions, templates, CRLF, and CSV have specialized weaknesses.

Durable prevention separates data from control via parameterized queries, safe process APIs, template data binding, contextual output encoding, and appropriate parser/query APIs. Allowlists and schema validation reinforce safe APIs; least privilege, isolation, egress controls, and monitoring shrink blast radius. Each finding should document root cause, primary CWE, impact, remediation, and regression tests. Scoped testing with fixtures verifies behavior without exposing data or disrupting production.

## Key terms to remember

- **Injection:** a flaw causing untrusted data to be interpreted as syntax or commands.
- **Source:** point where data enters the system.
- **Sink:** API or interpreter consuming the data.
- **Taint analysis:** tracking untrusted data from source to sink.
- **CWE:** Common Weakness Enumeration, a weakness classification system.
- **CVE:** Common Vulnerabilities and Exposures, identifiers for specific vulnerabilities.
- **Parameterized query:** query separating statements from input values.
- **Contextual encoding:** encoding tailored to the grammar of the output context.
- **SQL injection:** input altering SQL query structure.
- **OS command injection:** input altering commands processed by OS interpreters.
- **XSS:** data interpreted by browsers as executable content.
- **LDAP injection:** input altering LDAP filters or DNs.
- **NoSQL injection:** input altering data store query logic.
- **XPath injection:** input altering XPath expressions.
- **Template injection:** input interpreted as template source/directives.
- **Expression-language injection:** input evaluated as expressions capable of accessing runtime context.
- **CRLF injection:** control characters altering line/header boundaries.
- **CSV injection:** spreadsheets interpreting cell data as formulas.
- **XXE:** XML parser resolving external entities outside policy.
- **SSRF:** server sending requests to unauthorized destinations.
- **Least privilege:** granting strictly minimum required permissions.
