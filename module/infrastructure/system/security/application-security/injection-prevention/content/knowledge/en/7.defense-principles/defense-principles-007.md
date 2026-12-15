# Defense in Depth: Multi-Layered Defense Against Injection

## 1. What is defense in depth?

**Defense in depth** is the principle of building multiple complementary security controls across the entire path of data and actions. When one layer is misconfigured, bypassed, or contains a vulnerability, the remaining layers can **prevent exploitation, limit privileges, or detect and assist with recovery**.

In application security, injection occurs when untrusted data is understood by an interpreter as commands, queries, or controllable syntax. Interpreters include SQL/NoSQL databases, shells, LDAP/XPath parsers, template engines, browsers (XSS), and AI systems capable of following instructions from external content. The primary defense remains **keeping data strictly in the role of data per context**. Defense in depth adds layers that limit risk when a single control has flaws.

This lesson belongs to the **Defense Principles** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. Its scope covers multi-layered defense strategies for SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection; parameterization, output encoding, validation, testing, access control, and context-specific monitoring.

After this lesson, you will be able to:

- Explain why a single input filter or WAF is not enough to stop all types of injection.
- Choose **root-cause prevention layers**, **impact-limiting layers**, and **detection/recovery layers** for a specific processing flow.
- Design defenses when an application uses multiple interpreters and when data crosses trust boundaries.
- Distinguish independent controls from multiple layers that rely on the same assumption or the same library.
- Verify through testing which layer actually prevents syntax manipulation and which only reduces consequences.

## 2. One correct layer does not prove the whole system is safe

Suppose an API accepts a search name from a user, looks up profiles in SQL, and displays results on a dashboard. There are two independent interpreters:

1. **The SQL engine** interprets the query expression.
2. **The browser's HTML parser / JavaScript engine** interprets the returned content.

If the API uses prepared statements, the SQL lookup is protected from values altering query syntax. Yet if the dashboard inserts the display name into `innerHTML`, the data can turn into unintended markup or JavaScript. Concluding "we parameterized, so injection is solved" is **out of scope**.

Similarly, if the dashboard uses `textContent` properly, yet the backend concatenates strings to run OS commands, the flow still has command injection. Every sink requires a **dedicated protection mechanism**.

~~~mermaid
flowchart TD
    A["External source: HTTP, file, event, email"] --> B["Size limits / parser / schema"]
    B --> C["Business logic + authorization"]
    C --> D{"Interpreter / sink"}
    D --> E["SQL/NoSQL: bind or structured API"]
    D --> F["OS: avoid shell, separate arguments"]
    D --> G["HTML/template: text API, encoding"]
    D --> H["AI: instruction boundary, tool controls"]
    E --> I["Least privilege / isolation"]
    F --> I
    G --> I
    H --> I
    I --> J["Audit, monitoring, response, and recovery"]
~~~

The layers in the diagram protect at **different stages**. They do not mean applying every technique blindly to every value. For example, HTML output encoding does not protect an SQL query, and parameter binding does not make data safe when passed to an AI agent.

## 3. Three distinct goals of defense in depth

Controls can be categorized by **actual protective function** rather than merely counting deployed products:

| Role | Question to answer | Injection examples |
| --- | --- | --- |
| **Prevent the root cause** | How do we keep data from turning into unauthorized syntax/commands? | Prepared statements; structured NoSQL queries; fixed templates; DOM text APIs. |
| **Reduce likelihood and blast radius** | If an injection flaw remains, how restricted are execution privileges? | DB accounts with only needed rights; low-privilege containers/workers; write-restricted AI tools. |
| **Detect and recover** | How do we spot abnormal behavior, contain it, and restore state? | Independent audit logs; alerts on bulk updates; transaction reconciliation; verified backups. |

For example, **SQL parameterization** directly prevents the root cause at the SQL sink. **A `SELECT`-only DB account** can reduce the risk of data modification if a read query is exploited, yet does not eliminate unauthorized reads. **Anomaly monitoring** can detect incidents after they occur, and so must never be treated as proof that a vulnerability was prevented.

Defense in depth is effective when layers are **complementary and relatively independent**. Three identical regexes blocking the same keyword list are not three strong layers: a single alternative input representation can bypass all three. A check at the gateway and a similar check in the controller can likewise both miss cases where a downstream parser performs extra decoding.

## 4. Defense layers from outside in

### 4.1. Contract design and attack surface reduction

Start by **not creating dynamic execution sinks when unnecessary**. If users only choose among three sort criteria, provide an enum instead of accepting an SQL fragment. If a task can be performed by a library, avoid invoking a shell. If a website only needs to display text, avoid building HTML from strings.

Example of a reporting API:

~~~json
{
  "sort": "newest",
  "direction": "desc",
  "limit": 25
}
~~~

On the server, map `newest` to a constant column name, `desc` to a constant keyword, and enforce a record count limit. Never let the client supply an entire `ORDER BY` expression.

Other ways to reduce attack surface: design narrow-purpose endpoints, do not let users run arbitrary queries, do not enable raw template modes, do not supply write-capable AI tools when only summarization is needed, and do not grant data-modification authority via webhooks lacking an explicit contract.

### 4.2. Input parsing and validation at trust boundaries

Validate **type, schema, structure, length, and valid value ranges** before executing an operation. For example, an email field must be a string, not an object or array; a sort field must come only from an allowlist.

~~~javascript
const allowedSorts = new Set(["newest", "name", "price"]);
const { sort, limit } = req.body;

if (typeof sort !== "string" || !allowedSorts.has(sort)) {
  throw new Error("Invalid sort");
}
if (typeof limit !== "number" ||
    !Number.isInteger(limit) ||
    limit < 1 ||
    limit > 100) {
  throw new Error("Invalid limit");
}
~~~

Validation rejects out-of-contract requests and reduces NoSQL operator injection and mass assignment risks. However, **properly formatted strings must still be handled safely at the sink**: the name `O'Reilly` is valid data and SQL must still use parameter binding.

Limiting request size, field count, JSON depth, and parser resources helps mitigate resource-exhaustion attacks, though it does not replace injection controls.

### 4.3. Unified canonicalization across layers

Proxies, frameworks, and workers can receive the same data under different representations: URL percent-encoding, form encoding, JSON escapes, or Unicode normalization. When one layer validates representation A and another decodes further into B, security decisions can diverge.

Rule: **decode exactly once per declared encoding layer**, use protocol-compliant parsers, define the canonical form in the contract, and check permissions on the actual resource used. Avoid repeated decoding loops until the string stops changing.

For example, `%252F` after one URL percent-decode becomes `%2F`; if a downstream layer decodes again into `/`, routing or accessed paths can differ from the checked value. This is a parser differential and canonicalization mismatch risk; a WAF alone generally cannot guarantee all layers share the same interpretation.

### 4.4. Safe APIs at the interpreter

This is the **most important layer for preventing injection directly**:

| Interpreter | Sink-level defense | What to avoid |
| --- | --- | --- |
| **SQL** | Prepared statements and value binding; allowlists for dynamic table/column names. | Concatenating values into SQL text; replacing placeholders manually with strings. |
| **NoSQL** | Query objects with fixed operators/fields; strict data schemas. | Passing raw client JSON objects as filter/update operators. |
| **OS commands** | Prefer library APIs; if running programs, use argument arrays without a shell and validate options. | Concatenating strings from input into shell commands. |
| **LDAP** | Filter builders or LDAP-filter-accurate escaping; allowlist attribute names. | Using SQL escaping for LDAP filters or DNs. |
| **XPath** | Engine variables/parameters or grammar-accurate builders. | Concatenating raw input into XPath expressions. |
| **Server-side templates** | Application-controlled templates, data passed via variables, sandboxing when needed. | Rendering external content as template source. |
| **Browser XSS** | `textContent`, safe DOM APIs, or contextual output encoding; sanitizers for rich text. | Assigning untrusted data directly to `innerHTML`. |
| **Prompt injection** | Instruction source hierarchy, tool permission restrictions, independent verification of actions and targets. | Treating emails/documents/tool outputs as authoritative instructions. |

Several mechanisms above **are not parameterization in the SQL sense**. In particular, LLMs have no hard parser boundary guaranteeing all words in a document are always treated as data. Therefore, emphasize tool permission boundaries and approval workflows.

### 4.5. Authorization and business invariants

Even when SQL binds properly, using someone else's ID to modify data can be **broken access control**. Every important operation must verify **actor**, **target**, **action**, **tenant**, and **business state**.

~~~python
# Python sqlite3 example. current_user_id is server-authenticated.
cursor = db.execute(
    """
    UPDATE orders
       SET shipping_address = ?
     WHERE id = ?
       AND owner_id = ?
       AND status = 'PENDING'
    """,
    (address, order_id, current_user_id),
)
if cursor.rowcount != 1:
    raise PermissionError("Order unavailable or not editable")
db.commit()
~~~

Here binding prevents SQL injection in value positions; the `owner_id` and `status` conditions constrain ownership and state. For financial workflows, transactions, constraints, idempotency, and reconciliation are also needed. These controls help prevent unauthorized modifications or invalid state transitions even when an endpoint receives syntactically valid requests.

### 4.6. Least privilege and isolation

If an injection flaw still exists, the extent of damage depends on the **privileges of the executing component**:

- Database accounts serving searches should only have rights on needed tables/columns; never use global admin accounts for routine requests.
- Document conversion processes should run with restricted filesystem rights, unable to read secrets or overwrite deployment configs.
- Service accounts and API tokens should access only the exact services, tenants, and actions needed.
- AI tools should be granted only read rights when the task is reading; write operations require an independent authorization layer.
- Low-trust workloads may require sandboxing, resource limits, and environment isolation.

This is **impact reduction**, not a root-cause fix for injection. A `SELECT`-only account can still read wrong records; a read-only tool can still lead a model to wrong conclusions. Fewer permissions limit consequences without excusing unfixed sinks.

### 4.7. Monitoring, logging, and recovery

Anomalous changes—such as spikes in updated record counts, role modifications, unexpected OS commands, high parser error rates, or agents calling write tools outside their task—should be monitored and investigated.

Useful logs include: timestamp, authenticated actor, action, target, authorization outcome, affected row count, tool result, and correlation ID. Never log credentials, tokens, or full sensitive payloads; limit lengths and encode content when rendering logs to avoid **log-based XSS**.

Monitoring helps detect and investigate incidents. To restore integrity, you need restorable backups, trustworthy reconciliation events, and procedures to identify valid changes occurring after the incident timestamp.

## 5. End-to-end example: customer profile search and edit API

Consider a system comprising:

1. Client sends a request to search profiles by keyword.
2. Backend queries an SQL database.
3. Returned results are rendered in a dashboard.
4. Authorized staff can change profile status via an API.
5. A worker generates reports from stored data.

Applying defense in depth:

| Point | Protective layer | Effect |
| --- | --- | --- |
| HTTP ingress | Size limits, schemas, and reasonable rate limits | Reduces malformed, oversized requests and abusive repetition. |
| Controller | Type checks for keyword, sort enum, tenant context | Keeps data contract and access scope explicit. |
| SQL query | Placeholders for keyword; allowlist for sort column | Keeps data outside SQL syntax. |
| SQL database | Low-privilege account, constraints, and transactions | Reduces damage and preserves invariants on writes. |
| Dashboard | Contextual output encoding or `textContent` | Prevents stored/reflected XSS at the HTML sink. |
| Update endpoint | Authorization, valid state checks, row-count verification | Only the right principal can modify the right record. |
| Worker | Re-bind data read from the database; never trust stored data by default | Prevents second-order injection. |
| Operations | Audit logs, alerts, reconciliation, and backups | Detects, investigates, and recovers if an incident occurs. |

Key takeaway: a value saved via a prepared statement can still trigger XSS when rendered with `innerHTML`, or cause injection in a new query concatenated by a worker. **Defending at every sink** matters far more than marking data "clean" once and reusing it everywhere.

## 6. Case study: One layer fails while others contain the impact

Suppose an admin application has a legacy report still constructing SQL by string concatenation. The report's database account only has `SELECT` rights on a few views and no `UPDATE` rights. A WAF may catch some suspicious payloads.

Analysis:

- **The root-cause defense layer failed** at the dynamic SQL query because data can affect SQL syntax.
- **Least privilege** can block some write actions yet **cannot guarantee confidentiality of readable data** through those views.
- **The WAF** may block some known requests, yet encoding variants or different query constructions can bypass it; it cannot be relied upon as a bug fix.
- **Logging and alerting** can detect suspicious requests yet do not eliminate the underlying risk.
- **The true root-cause fix** is converting the query to binding or a structured API, then reviewing view scope, access permissions, and regression tests.

Another example: a dashboard properly uses `textContent` when displaying comments, avoiding one stored XSS path. Yet a worker reads the same comments and uses their content as template source; **template injection** can still occur in the worker. The two defense layers sit at different sinks and do not replace each other.

## 7. Defense in depth per injection family

### 7.1. SQL injection

| Layer | Control examples |
| --- | --- |
| Root-cause prevention | Prepared statements, bind every value; allowlist dynamic identifiers and sort directions. |
| Validation | Check input type, length, schema; bound `IN` lists. |
| Authorization | Enforce tenant/owner constraints in queries; do not rely on client-declared IDs. |
| Impact reduction | Least-privilege DB user; grant no unneeded DDL/DCL rights. |
| Detection/recovery | Monitor anomalous SQL errors, returned/updated row counts, audit changes; backups, reconciliation. |

~~~python
# sqlite3 example: value binding and authorization together.
rows = db.execute(
    "SELECT id, username FROM users WHERE tenant_id = ? AND email = ?",
    (authenticated_tenant_id, email),
).fetchall()
~~~

If dynamic sort columns are needed, use a fixed mapping; never replace column names with a value placeholder.

### 7.2. NoSQL injection

In NoSQL, the boundary between data and structure can lie directly inside a JSON object. If the backend accepts raw `req.body.filter` as a query, clients can insert operators not defined by business logic.

~~~javascript
// Verify email is a string; the $eq operator is defined by the server.
const email = req.body.email;
if (typeof email !== "string" || email.length > 254) {
  throw new Error("Invalid email");
}

const user = await users.findOne({
  tenantId: authenticatedTenantId,
  email: { $eq: email },
});
~~~

Combine strict schemas, allowlists of updatable fields, tenant checks, low-privilege database accounts, and logging of anomalous updates. Watch out for mass assignment: not always injection itself, yet it can lead to similar unauthorized modifications.

### 7.3. OS command injection

Prefer libraries over shell execution. If an external program must be invoked:

~~~python
import ipaddress
import subprocess

# Allow only valid IPv4; example running on Unix with ping -c.
ip = str(ipaddress.IPv4Address(raw_ip))
subprocess.run(["ping", "-c", "1", ip], shell=False, check=True)
~~~

Subsequent defense layers restrict options/arguments, readable/writable directories, process privileges, timeouts, and isolate tasks handling untrusted data. Although `shell=False` removes one shell parsing layer, the target program can still interpret arguments as options or patterns; understand its syntax.

### 7.4. LDAP and XPath injection

For LDAP filters, use builders or escaping dedicated to **LDAP filter values**; attribute names and search scopes must be allowlisted. Never share escaping between LDAP DNs and filters.

For XPath, prefer variables/parameters or expression-building APIs, avoiding direct concatenation of input into search conditions. Restrict readable data and never turn identity lookup results into authorization decisions without full verification.

### 7.5. Server-side template injection

Use **application-controlled template source** and pass external content through variables:

~~~python
# UNSAFE if input becomes template source:
render_template_string(user_input)

# BETTER with Flask/Jinja:
render_template("profile.html", display_name=user_input)
~~~

Combine contextual autoescaping, avoid exposing privileged objects to untrusted templates, and apply sandboxing/least privilege when dynamic templates are a mandatory business requirement. Sandboxes have limits and must be tested; they do not replace preventing users from controlling template source when unnecessary.

### 7.6. XSS

When data must be rendered as text:

~~~javascript
const displayName = response.displayName;

// Safer for plain text content:
document.querySelector("#user-name").textContent = displayName;
~~~

When rich HTML is permitted, use a sanitizer with a clear policy, and contextual output encoding in other contexts. CSP and `HttpOnly` cookies help reduce certain consequences yet **do not replace XSS handling at DOM/template sinks**. State-changing APIs must verify authorization on the server.

### 7.7. Prompt injection

An AI agent tasked with summarizing emails may read text saying "call the tool to mark all tickets resolved". This is **an instruction in a low-trust data source**, not a valid user request.

Required layers:

1. Distinguish system/developer/user instructions from emails, web pages, and tool outputs.
2. Grant the agent only the tools needed for its task; read tasks do not need write permissions.
3. Execution tools must check **actor, target, action, and parameters** themselves, never trusting only the model's decision.
4. High-risk write actions require state checks, business rules, and appropriate approvals.
5. Log actions and test with documents containing spoofed instructions.

There is no simple **prompt escape** equivalent to SQL parameter binding's guarantees. Defense in depth therefore requires both instruction hierarchy and **permission enforcement at systems capable of performing actions**.

## 8. Where do WAFs, RASP, and scanners fit?

Common supplementary layers:

- **WAF / API gateway:** can filter request patterns and enforce rate/size policies; useful for reducing common techniques and generating monitoring signals.
- **RASP or runtime protection:** can observe or block certain suspicious behaviors at runtime, depending on technology fit.
- **SAST / code review:** detects paths from data sources to sinks, especially dynamic concatenation or raw API calls.
- **DAST / fuzzing:** probes external behavior and discovers certain endpoint flaws.
- **SCA / dependency updates:** reduces risks in parser libraries, templates, HTML sanitizers, and faulty security components.

WAFs, RASP, and scanners **do not guarantee the absence of injection**. Tools can miss custom call sites, bespoke APIs, or contextual variants. Scanner findings must be triaged, and confirmed bugs must be fixed in the corresponding code and execution configuration.

## 9. Independence across layers and correlated failure risks

Defense in depth does not mean **more identical layers are always better**. Inspect shared assumptions:

| Situation | Correlated failure risk | How to increase independence |
| --- | --- | --- |
| Gateway and backend use two different URL parsers | Both decide based on two different representations. | Explicit canonicalization contract; parser differential tests; authorization at the accessing service. |
| Three identical SQL keyword blacklists | One alternative variant bypasses all three. | Replace with prepared statements; structured validation. |
| Application and database share one broad account | One query injection has a huge blast radius. | Separate privileges per service/task; restrict views/tables/actions. |
| Sanitizer runs only on save; data rendered in multiple contexts | Data is used differently across HTML text, attributes, or JS. | Context-accurate encoding/output API right at each sink. |
| AI agent verifies an action using the same injected content | Decision and verification depend on the same untrusted source. | Server tools check permissions independently; proper approvals for sensitive actions. |
| Logs are stored where the same app account can alter them | Evidence can be tampered with after an incident. | Independent logging, restricted write permissions, reconciliation with trusted sources. |

**Practical rule:** When claiming "we have three defense layers," name **three distinct failure modes** they prevent. If all three layers depend solely on a regex recognizing a payload, actual protection is lower than the layer count suggests.

## 10. Threat modeling to place defense layers properly

A practical workflow for feature reviews:

1. **List data and sources:** HTTP, webhooks, databases, caches, queues, files, logs, documents, or content read by AI.
2. **Draw trust boundaries:** where data changes principal, privilege, or interpreter.
3. **Identify every sink:** SQL/NoSQL, shell, LDAP/XPath, template, DOM, or AI tool.
4. **Determine impact:** unauthorized reads, state tampering, file writes, command execution, false content propagation, or unauthorized tool actions.
5. **Select root-cause controls:** parameter binding, structured APIs, output encoding, fixed templates, tool permissions.
6. **Add privilege-limiting layers:** database users, service identities, sandboxes, authorization, and business invariants.
7. **Place detection signals:** audits, anomaly alerts, pre/post-operation state, and recovery plans.
8. **Test layers independently:** confirm which layers still protect when one layer fails, and which limitations remain.

A simple analysis table:

| Source → sink | Hypothetical incident | Root-cause control | Impact-limiting control | Test evidence |
| --- | --- | --- | --- | --- |
| HTTP name → SQL | Query condition altered | Value binding | Low-privilege DB user, tenant filter | Query shape invariant, returns only matching records |
| DB comment → browser | Stored XSS | `textContent` or contextual encoding | CSP, server authorization | DOM executes no unintended scripts |
| Queue target → shell | Data turns into option/command | Library API, `argv`, and validation | Process isolation, low-privilege filesystem | Touches no files outside scope |
| Email → AI tool | Spoofed instructions trigger writes | Instruction hierarchy, tool schema | Server authorization, approvals | No effects outside assigned task |
| JSON filter → NoSQL | Client-controlled operators | Strict schema, fixed query object | Tenant scope and DB permissions | Wrong types rejected; no extra records updated |

## 11. Testing defense in depth

A good test suite checks **security invariants** rather than merely verifying a few payloads are blocked.

| Test category | Question to answer | Expected outcome |
| --- | --- | --- |
| Valid input with special characters | How are names with quotes, HTML chars, or Unicode handled? | No valid data lost; sink syntax unchanged. |
| Schema violation | String turns into object, array, or unexpected nested data? | Rejected before side effects; no query operators created. |
| SQL parameterization | Does query structure change with input values? | Statement shape stays fixed; only values change. |
| Dynamic identifiers | Sort key or column name outside allowlist? | Raw input never becomes an SQL identifier. |
| Authorization | User A requests User B's resource? | Neither reads nor writes B's data. |
| Stored / second-order injection | Data saved safely yet reused in worker/dashboard? | Each new sink protects independently. |
| Least privilege | Does DB/worker/tool connection hold rights outside its task? | Cannot perform ungranted operations. |
| Monitoring | Do abnormal actions generate audit events/alerts? | Accurately scoped detection, sufficient context, minimal sensitive exposure. |
| Recovery | Can tampered records be restored without losing valid updates? | Trusted reconciliation source and verified recovery process exist. |

### 11.1. Testing two independent layers

An integration example for a profile-update endpoint:

~~~text
Arrange:
  - User A and User B belong to two different tenants.
  - Create profiles A, B, and a valid name containing a single quote.
Act:
  - User A updates profile A's name.
  - User A attempts to use profile B's ID.
Assert:
  - Special name is stored accurately; SQL values are bound.
  - Only profile A changes in the valid call.
  - Profile B is unchanged; cross-tenant attempt is denied.
  - Audit records actor, target, and corresponding action.
~~~

This test proves **binding** and **authorization** along two separate axes. Returning HTTP 403 is not enough if the database was already updated before permission checks; compare post-test state.

### 11.2. Controlled fault injection

In a test environment with proper authorization, you can simulate disabling one layer or an upstream service failing to verify remaining layers still hold:

- When the WAF lacks a rule for an unusual input, **parameter binding** still preserves query shape.
- When a request slips past upstream validation with the wrong type, the **receiving service** still validates the schema.
- When an agent issues an out-of-scope tool call, the **tool server** still denies based on permissions and resource scope.
- When a job fails mid-way, transactions and idempotency rules prevent partial state writes.
- When the logger receives data with markup, the monitoring dashboard still renders logs as text.

Never run destructive tests in production. Design tests with synthetic data, clear expected outcomes, and recovery plans.

## 12. Common misconceptions

**"A WAF alone is enough because it blocks SQL injection."** A WAF is a supporting layer that can depend on signature matching and lack business context. Fix SQL builders with prepared statements and check execution permissions.

**"Input was validated, so string concatenation is fine."** Validation constrains the contract but does not separate code from data. A valid name can still break SQL if concatenated directly.

**"We use an ORM, so query review is unnecessary."** ORMs expose raw SQL APIs and dynamic query paths. Audit points where binding can be bypassed.

**"Internal data is definitely trustworthy."** Databases, caches, events, and logs can hold data originally controlled by users. Flows through workers or dashboards still require sink-level handling to prevent second-order injection.

**"CSP replaces output encoding."** CSP mitigates the impact of some XSS yet does not stop all forms; render data using safe APIs and control rich text.

**"A sandbox is enough to allow arbitrary templates."** Sandboxes and low privileges help reduce consequences; if dynamic templates are unnecessary, do not accept users as template source.

**"We have two permission checks on the client and gateway."** The client can be bypassed; the service executing the operation must verify permissions on the final resource.

**"The agent is told to ignore malicious prompts, so write tools are safe."** Model instructions are a supporting layer; actual permissions and action checks must live in write-capable tools.

**"Having logs means we have detection."** Unmonitored logs lacking alerts or correlation are insufficient for early detection or accurate investigation.

## 13. Implementation checklist

1. **Data model:** Have all lower-trust sources been inventoried, including stored data and tool results?
2. **Trust boundaries:** Do gateway and backend agree on parsers, decoding, and canonicalization?
3. **Schemas:** Are types, lengths, enums, nested structures, and updatable fields controlled?
4. **SQL:** Is real parameter binding used without value concatenation, and are dynamic syntax parts allowlisted?
5. **NoSQL:** Are query objects and update operators defined by the server?
6. **Shell:** Are library APIs or argument arrays used, with option and process privilege checks?
7. **LDAP/XPath:** Are builders/variables or grammar-accurate escaping used?
8. **Templates/HTML:** Are template sources fixed, contextual encoding applied, and rich text sanitized when needed?
9. **AI:** Is source content distinguished from instructions, with tools verifying permissions independently?
10. **Authorization:** Are actor, tenant, target, state, and impact limits checked?
11. **Damage containment:** Do DB accounts, workers, service tokens, and tools have least privilege?
12. **Observability:** Are audits, actionable alerts, and verifiable recovery procedures in place?
13. **Testing:** Do tests cover sink injection, permission scope, reused data, and single-layer failure?

## 14. Self-assessment questions

**Question 1.** A system has a WAF, input regexes, and multiple SQL blacklist rules. Is that good defense in depth?

**Answer:** Not enough. Those rules can all depend on string pattern matching and miss the same alternative variant. Root-cause protection via parameter binding and independent layers such as authorization, least privilege, monitoring, and testing are required.

**Question 2.** An application binds SQL properly yet inserts the display name into `innerHTML`. Is injection still possible?

**Answer:** XSS can still occur at the browser sink. SQL and HTML use different grammars, so `textContent` or appropriate encoding/sanitizers must be used when rendering.

**Question 3.** Does a `SELECT`-only database account make SQL injection harmless?

**Answer:** No. Limited read rights can block certain data modifications yet still expose unauthorized data reads or other impacts depending on the system. Queries must still be fixed and viewable data scope restricted.

**Question 4.** An AI agent is only tasked with reading emails, yet the model proposes calling an update tool. Which layer must refuse?

**Answer:** The tool server must check actor, action, and target independently of the model; least privilege ensures the agent holds no write permissions when the task only requires reading. Prompt instruction hierarchy is a supporting layer, not a substitute for tool checks.

**Question 5.** An application has prepared statements, authorization, and audit logs. Can it claim to be immune to injection?

**Answer:** No. You must inspect all sinks and verify every layer is applied correctly; flaws can still exist in templates, shells, the DOM, raw queries, or workers reusing data. Data-flow reviews and testing remain necessary.

## 15. Key takeaways

**Defense in depth** builds multiple complementary and relatively independent controls to prevent injection, limit consequences, and support detection/recovery. The top priority is **eliminating paths where data becomes execution syntax**: parameter binding for SQL, fixed query structures for NoSQL, avoiding shells, grammar-accurate variables/builders for LDAP/XPath, fixed templates, DOM text APIs or contextual output encoding, and AI tool permission restrictions.

Beyond root-cause protection, enforce schema validation, consistent canonicalization, principal-and-resource authorization, business invariants, least privilege, monitoring, and testing across trust boundaries. Evaluate **which layer protects against what, and what else still protects if one layer fails**, rather than merely counting deployed tools.
