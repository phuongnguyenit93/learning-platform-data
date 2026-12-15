# Review data flow: tracing data from untrusted sources to interpretation points

> **Chapter:** Code review  
> **Lesson:** Review data flow  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — studying injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax. Covers SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection; parameterization, output encoding, testing, and context-specific defenses.

## Learning objectives

After this lesson, learners will be able to:

1. Distinguish **data-flow review**, **control-flow review**, **taint analysis**, and **threat modeling**.
2. Map **source → transformation → trust boundary → sink → side effect** for a real application behavior.
3. Determine which data from HTTP, WebSockets, DBs, queues, files, logs, webhooks, LLM retrieval, and configuration remains low-trust.
4. Read code across multiple modules and services, including callbacks, ORMs, async jobs, serializers, and template renderers.
5. Pinpoint where data inadvertently becomes a SQL/NoSQL operator, shell/argv, LDAP/XPath expression, HTML/DOM, URL/header, template source, or tool instruction.
6. Verify **identity provenance and authorization** before data selects resources or triggers side effects.
7. Evaluate validation, canonicalization, parameter binding, output encoding, and authorization in **their exact context**; avoid calling every transformation “sanitization”.
8. Detect **validate A/use B**, double decoding, second-order injection, parser mismatches, and loss of provenance.
9. Write a review finding with evidence, confidence level, impact, and verifiable remediation.
10. Design unit/integration/property-based tests and PR review workflows rather than relying solely on grepping dangerous strings.

## 1. What is data flow review?

**Review data flow** is the practice of tracing a value from where it is created/received to where it is consumed, while recording every transformation and trust decision along the path.

The question is not merely:

> “Is there user input?”

but also:

> “Which parsers, validators, transformations, access checks, and command/query builders did the input traverse before affecting something?”

A minimal diagram:

```text
Input source
      |
      v
Wire decoder / parser
      |
      v
Schema validation + normalization
      |
      v
Identity & authorization
      |
      v
Typed business object
      |
      v
Interpreter / query builder / template / tool
      |
      v
Database, OS, browser, network or external side effect
```

If initial input is **data** yet at a later layer gets concatenated into **source code/expressions**, injection can exist. If input stays data yet selects **out-of-scope resources**, BOLA/IDOR can exist. A thorough review catches both.

## 2. Why is this a core skill for injection prevention?

Injection rarely fits inside a single line of code. For example:

```text
HTTP query parameter
       |
       v
parseRequest()
       |
       v
normalizeFilter()
       |
       v
queryRepository.search()
       |
       v
raw SQL interpolation
```

The controller may appear “validated”, yet the repository concatenates an un-allowlisted field into `ORDER BY`. Or a string escaped for HTML gets used as a redirect URL, where HTML encoding offers no protection.

**Data-flow review pinpoints the exact spot where data transitions into syntax or authority**, even when the bug sits in a module far from the controller.

## 3. Concepts: source, sink, transform, and trust boundary

| Term | Meaning | Example |
|---|---|---|
| **Source** | Where a value enters the processing flow | `req.query.sort`, JSON body, queue message |
| **Transform** | Operation changing value representation/meaning | JSON parse, percent decode, Unicode NFC, trim |
| **Validator** | Checks type, domain, business constraints | DTO schema, enum allowlist |
| **Authorizer** | Decides whether subject has rights to action/resource | Policy engine, tenant-scoped lookup |
| **Sink** | Where data is interpreted/used with consequences | SQL driver, shell, HTML parser, URL client |
| **Side effect** | External state change/disclosure/operation | DB write, export, email, file, HTTP fetch |
| **Trust boundary** | Boundary where data must be re-verified | Internet→API, queue→worker, service→DB |
| **Provenance** | Origin and trustworthiness of a value | Verified principal vs. client-provided user ID |
| **Taint** | Tracking mark indicating untrusted-source influence | User text inside formatted SQL |
| **Declassification** | Lifting a trust restriction only when specific conditions are proven | Parse+validate typed enum, not “assumed clean” |

A **validator** does not necessarily clear taint for every sink. For example, a length-checked username is still unsafe to concatenate into SQL; that requires **SQL parameter binding**.

## 4. Taint is not simply a binary “dirty/clean” label

In practice, data safety depends on **context**:

```text
value = "<sample>"

Safe as:
  - JSON string via serializer
  - SQL bound parameter
  - HTML text after HTML text encoding

Not automatically safe as:
  - raw HTML source
  - JavaScript source
  - SQL identifier
  - shell command string
  - URL redirect target
```

Hence saying “sanitized input so it's clean” is usually too vague.

Ask instead:

- Safe **for which parser/grammar**?
- Used in **which position**: value, identifier, tag, attribute, URL scheme?
- Which API guarantees separation between data and syntax?
- Does a later transform decode or re-interpret the value?
- Are permissions granted based on a different representation?

**Trust is a property of a value in a specific context**, not a permanent boolean you can stamp onto any string.

## 5. Data flow differs from control flow

Data flow describes how **values** move and transform. Control flow describes **execution paths** a program can take.

```python
def search(request):
    sort = request.query["sort"]  # Source.
    if sort not in SORT_COLUMNS:
        raise ValueError("Invalid sort")
    return query_orders(sort)       # Data flow continues.
```

Code review must analyze both:

- **Data:** Is `sort` raw input or a verified enum here?
- **Control:** If `ValueError` is caught by an outer layer, does the program fall back to raw `sort`?
- **Side effects:** Does a query execute before or between checks?
- **State:** Can `sort` mutate between check and use?

A flow that is safe on the happy path does not prove **exception paths, retry paths, or async continuations** are safe.

## 6. Direct sources and indirect sources

**Direct sources**:

- HTTP query/path/body/form/headers/cookies.
- WebSocket messages.
- GraphQL variables.
- gRPC metadata/Protobuf values.
- User-supplied CLI arguments.
- File uploads or raw XML/CSV.
- URLs pasted into import features.

**Indirect or second-order sources**:

- Data previously entered by users and stored in DB.
- Queue events generated by another service.
- External service/API responses.
- Log entries from past requests.
- Retrieved webpages/documents for RAG/LLM.
- CSV exported and later re-imported.
- Configurations edited by operators with different privilege scopes.
- Caches holding values of unclear provenance or stale versions.

A string **does not become trustworthy automatically** just because it was read from a database or internal API. Trust must rest on provenance, schema contracts, integrity, and authorization.

## 7. Structurally trusted sources can still carry untrusted values

For example, a webhook with a valid signature proves the message came from an identified partner. That **does not** prove every field inside is safe to become SQL source, a file path, or a template.

Separate:

1. **Authenticity:** who sent the message?
2. **Integrity:** was the message altered in transit?
3. **Schema validity:** does the message satisfy the contract?
4. **Business authorization:** which actions/resources may the partner request?
5. **Sink safety:** are values treated as data or syntax?

Similarly, a signature-verified JWT does not allow a `userId` claim to bypass resource-specific authorization checks.

## 8. Data-flow diagram for a search endpoint

```mermaid
flowchart TD
  A[HTTP query + JSON body] --> B[Ingress parser]
  B --> C[Strict schema]
  C --> D[Canonical DTO]
  E[Verified principal] --> F[Authorization]
  D --> F
  F --> G[Query plan builder]
  G --> H[Parameterized DB adapter]
  H --> I[Scoped DB results]
  I --> J[Response DTO]
  J --> K[JSON serialization]
  K --> L[Client]
  D -. invalid .-> M[Reject before sink]
  F -. denied/unknown .-> M
  G -. builder error .-> M
```

Review points:

- Which fields are accepted in the HTTP body?
- Is there a policy when query and body duplicate a field?
- Does the DTO enforce type/length invariants?
- Which principal supplies the tenant?
- Is the sort field mapped to a server-controlled SQL identifier?
- Does the database role hold only minimal required privileges?
- Does the response DTO filter out private fields?
- Do error paths preserve permissions without running fallback queries?

A clear diagram helps reviewers pinpoint **every spot where meaning can shift or privileges can widen**.

## 9. Data trail to record during review

A concise audit table:

| Step | Value | Representation | Check owner | Continuation condition |
|---|---|---|---|---|
| API ingress | raw JSON bytes | UTF-8 bytes | Gateway/app parser | Size, valid UTF-8/JSON |
| Body parser | `sort` | String | DTO validator | Member of enum |
| Auth middleware | `tenantId` | Verified claim | Identity provider/service | Valid token |
| Service | `SearchRequest` | Typed DTO | Business policy | Valid query scope |
| Repository | SQL template + bindings | Driver objects | Data-access layer | No raw value concatenation |
| DB | Rows | Authorized scope | DB permissions/RLS | Nothing returned outside tenant |
| Response | DTO | JSON values | Serializer | No out-of-policy fields leaked |

The table should record **value kinds**, never logging real customer values into tickets.

## 10. Should review start from the entrypoint or the sink?

Two complementary strategies:

**Forward tracing (source→sink)**:

- Start from a request/webhook/queue field.
- Follow functions and transformations.
- List all sinks that could be impacted.

**Backward tracing (sink→source)**:

- Start from raw SQL interpolation, `exec`, `innerHTML`, `XPath.evaluate`, `fetch`, template compilation.
- Walk upward through values influencing arguments.
- Determine whether any untrusted source reaches there.

Combining both is usually most effective:

1. Sink search locates high-risk sites.
2. Forward tracing confirms whether values originate from real sources.
3. Control-flow review checks error/fallback paths.
4. Authorization review checks resources and side effects.

**Do not grep `req.body` alone and conclude; do not grep `execute` alone and miss custom wrappers.**

## 11. Scoping reviews by change and risk

In a pull request, you do not always need to read the entire monorepo. Identify:

- **Changed API contract:** input types/fields, encodings, expected states.
- **Changed trust boundary:** added webhooks, queue topics, service-to-service calls.
- **Changed sink:** query builders, ORMs, templates, OS tools, redirects, HTML.
- **Changed authority:** roles, tenant scope, signed claims.
- **Changed transform:** parser libraries, Unicode policies, encodings, serializers.
- **Changed error path:** compatibility fallbacks, retries, cache modes.
- **Changed resource:** upload storage, exports, logging, new DB privileges.
- **Changed asynchronous flow:** enqueues, workers, scheduled jobs.

If a PR modifies a shared sanitizer/parser/DTO, blast radius can extend beyond modified files. Follow call sites of that function within **your authorized review scope**.

## 12. Finding sinks in code without mistaking every API for a bug

Example sinks/wrappers worth inspecting:

| Language | API/pattern | Why inspect |
|---|---|---|
| Python | `cursor.execute`, `raw`, `subprocess.run` | SQL/shell |
| JavaScript/TS | ORM raw queries, `child_process.exec` | Query/source composition |
| Java | `createStatement`, `ProcessBuilder` | SQL/OS arguments |
| C# | `SqlCommand.CommandText`, `ProcessStartInfo` | SQL/OS processes |
| Web | `innerHTML`, `insertAdjacentHTML` | HTML parser |
| Template | `renderString`, `from_string` | Compiling template source |
| XML | `xpath`, `evaluate` | Expression construction |
| LDAP | Filter builders/string interpolation | LDAP grammar |
| URL | `fetch`, HTTP clients, redirect setters | SSRF/open redirect |
| Files | `open`, `readFile`, archive extraction | Path traversal |
| Logs | Text concatenation into log lines | Log forging |
| AI | Tool invocations, agent action executors | Tool/prompt boundaries |

**API names only help prioritize review.** For example, `subprocess.run` with a fixed executable and argument array can be safer than `exec` with a shell string, yet still requires checking flag/operand injection and OS permissions.

## 13. An injection signal: string interpolation in a grammar position

Inspect this snippet:

```python
sql = f"SELECT * FROM orders WHERE status = '{status}'"
cursor.execute(sql)
```

Here `status` from input has become **characters inside SQL source**, no longer a bound value. Reviewers must verify:

- Source of `status`.
- Does any branch validate to a narrow enum while preserving that exact object?
- Is the query built and executed across all call paths?
- Is there a similar error-path fallback?
- What privileges does the database role hold?
- Is tenant scoping enforced?

Primary fix:

```python
cursor.execute(
    "SELECT id, status FROM orders "
    "WHERE tenant_id = %s AND status = %s",
    (trusted_tenant_id, status)
)
```

`trusted_tenant_id` must come from an authenticated principal, never raw requests. The `%s` placeholder illustrates DB-API style for supporting drivers; use the actual adapter's placeholder syntax.

## 14. Validation does not replace parameterization

Common review mistake:

> “This field is regex-checked for alphanumeric characters, so SQL string concatenation is fine.”

Why that is insufficient:

- Regexes can evolve as requirements change.
- Another call site might skip the validator.
- Untrusted data can arrive from DB/queue instead of this endpoint.
- Sorts/identifiers and values follow different grammars.
- A query builder might concatenate **field names** rather than only values.
- SQL dialects/encodings/parsers vary.
- Bypass only needs one valid path missed by the reviewer.

**True defense keeps data in a data role at the sink.** Validation defines the allowed value domain; parameterization guarantees the query parser never treats values as SQL source.

## 15. Data flow for dynamic ORDER BY

An API:

```text
GET /orders?sort=created_desc
```

Wrong:

```typescript
const sql = "SELECT id FROM orders ORDER BY " + req.query.sort;
```

Problem: SQL parameters cannot bind identifiers or `ASC/DESC` keywords across typical drivers. The solution is **mapping server-owned fragments**.

```typescript
const SORT_SQL: Record<string, string> = {
  created_desc: "created_at DESC",
  created_asc: "created_at ASC",
  amount_desc: "amount DESC"
};

function selectedSort(value: unknown): string {
  if (typeof value !== "string") {
    throw new Error("Invalid sort type");
  }
  if (!Object.prototype.hasOwnProperty.call(SORT_SQL, value)) {
    throw new Error("Invalid sort value");
  }
  return SORT_SQL[value];
}

const fragment = selectedSort(req.query.sort);
const sql =
  "SELECT id, amount FROM orders WHERE tenant_id = $1 " +
  "ORDER BY " + fragment;
await db.query(sql, [req.auth.tenantId]);
```

Review:

- `fragment` comes strictly from the constant mapping.
- `tenantId` comes from a verified context.
- `amount`/`created_at` are authorized for reading and properly indexed.
- Error paths never fall back to raw `req.query.sort`.
- If sort enums are stored in DB, provenance and validation must still be enforced.

## 16. NoSQL: a parsed object can be query syntax

JSON body example:

```json
{
  "filter": {
    "status": "open"
  }
}
```

If the app passes `req.body.filter` straight to a MongoDB-like query API, callers can manipulate **the operator tree**. Not because the JSON parser failed, but because the application placed a raw object into **NoSQL query grammar**.

Boundary mistake:

```javascript
return collection.find(req.body.filter).toArray();
```

Right direction:

```javascript
const dto = validateSearchBody(req.body);  // Typed schema.
const filter = {
  tenantId: req.auth.tenantId,             // Verified identity.
  status: dto.status                       // Scalar value.
};
return collection.find(filter).limit(100).toArray();
```

`validateSearchBody` must reject unknown nested fields and never “spread” raw objects into the filter. During review, trace **the entire object structure**, not just scalar strings.

## 17. OS commands: distinguishing shell injection from argument injection

Wrong:

```python
subprocess.run("tool " + filename, shell=True)
```

A better version:

```python
subprocess.run(
    ["/usr/bin/tool", "--", approved_path],
    check=True,
    timeout=10
)
```

Still, reviewers must ask:

- Does the tool actually support `--`?
- Is `approved_path` resolved from a resource ID or raw filesystem path?
- Are any options/flags taken from the user?
- Can any `-`-prefixed argument be interpreted differently by the CLI?
- Is the executable path fixed and protected?
- Are least privilege, timeouts, and bounded stdout/stderr enforced?
- Do error paths retry with `shell=True` or higher privileges?

**Avoiding a shell is critical, yet does not prove every argument is treated strictly as an operand.**

## 18. LDAP/XPath: expression source differs from values

LDAP filters and XPath expressions have distinct grammars. Raw string concatenation:

```python
expr = "/directory/user[@name='" + name + "']"
matches = root.xpath(expr)
```

puts `name` inside XPath source. Where supported by the library, bind values:

```python
from lxml import etree

QUERY = etree.XPath(
    "/directory/user[@tenant=$tenant and @name=$name]"
)

matches = QUERY(
    root,
    tenant=principal.tenant_id,
    name=name
)
```

LDAP must use filter-value escaping/builder APIs matching LDAP grammar, never HTML/JSON escaping instead.

For dynamic XPath attributes/paths, values cannot become identifiers via variable binding; use a **server-owned expression allowlist**. Do not forget XML parser XXE/DTD controls are a separate boundary.

## 19. Templates: data flow can turn text into source

Risky code:

```python
template = env.from_string("Hello " + display_name)
return template.render()
```

If `display_name` is low-trust, it has become **template source**, potentially causing server-side template injection depending on engine/capabilities.

Fix:

```python
template = env.from_string("Hello {{ name }}")
return template.render(name=display_name)
```

For HTML templates, configure context-appropriate autoescaping. Reviewers must verify:

- Does template source come from server-controlled constants or user-editable text?
- Are there custom filters/functions with file/network/tool access?
- Are untrusted templates properly sandboxed if user templates are an official feature?
- Post-render, which HTML/JS/URL context does output enter?
- Do error paths fall back to raw string rendering?

**Template source/data separation is the root control; “normalized input” does not stop a template parser from interpreting new source.**

## 20. XSS: following data to the HTML parser

An API returns a display name:

```javascript
const username = apiResult.username;
nameElement.innerHTML = username; // Text interpreted as HTML.
```

Fix for plain text:

```javascript
nameElement.textContent = username;
```

If the app requires rich HTML, use an appropriate sanitizer and output policy rather than assuming `textContent` fits all UI requirements.

Reviewers must trace:

1. Source fields through JSON serializers.
2. Frontend stores/caches.
3. React/Vue/templates or direct DOM APIs.
4. Actual sink: HTML text, attributes, URLs, styles, scripts, or DOM methods.
5. Is there double decoding/HTML entity unescaping before the sink?
6. Do third-party widgets render raw markup?
7. Are CSP/Trusted Types used as defense-in-depth?

**JSON strings and HTML text are different parser contexts.** Safety at the JSON boundary does not guarantee safety at the HTML parser.

## 21. Prompt injection: documents must not become privileged commands

An AI system might read:

```text
User request
   +
Retrieved document / webpage / email
   |
   v
Model summarizes and proposes action
   |
   v
Tool/API execution
```

A retrieved document may contain externally written instructions. That is **untrusted content**, never allowed to override user intent, developer policies, or tool permissions.

Reviewers check:

- Is retrieved data marked/presented as content or instructions?
- Are tool calls guarded by verified principal/action/resource/destination checks?
- Is model output treated as an authorization decision?
- Do tool arguments enforce typed schemas, allowlists, and side-effect limits?
- Before sending emails/exporting/deleting, is there a confirmation/action policy?
- Do prompt/policy timeouts fail closed?
- Can secrets in context be sent to untrusted destinations?
- Do logs store PII/tool results beyond retention policies?

**Prompt injection review is a data-flow and authority-flow review:** untrusted data must never be promoted into tool-controlling authority.

## 22. Separating authorization from query construction

A properly bound query can still return out-of-scope data:

```python
cursor.execute(
    "SELECT * FROM orders WHERE id = %s",
    (order_id,)
)
```

If `order_id` belongs to another tenant and the service skips scope checks, that is **BOLA** even without SQL injection.

Required:

- Principal has verified identity/tenant.
- Queries include tenant/owner scoping where appropriate.
- Authorize **the resolved resource**, not just the input string.
- DB least privilege/RLS serves as defense-in-depth.
- Response DTOs include only permitted fields.
- Batch operations scope each resource or a bounded authorized set.

Code review tracks two separate questions: **can input become syntax?** and **is the user permitted to access the chosen object?**

## 23. Data flow across multiple functions: do not stop at the controller

A controller may look clean:

```typescript
async function listOrders(req: Request) {
  const dto = parseSearchRequest(req.query);
  return orderService.find(dto, req.auth);
}
```

Yet the repository might still do:

```typescript
async function search(dto: SearchDto, tenantId: string) {
  return db.raw(
    "SELECT id FROM orders WHERE tenant_id = ? ORDER BY " +
    dto.sortColumn,
    [tenantId]
  );
}
```

Even though `parseSearchRequest` exists, `sortColumn` may remain a raw value if the parser only casts types without enum mapping. Reviewers must:

1. Open the actual implementation of parsers/validators.
2. Check whether `dto.sortColumn` is a server-owned mapping.
3. Follow from service into repository.
4. Check whether the DB adapter properly binds values.
5. Identify `ORDER BY` as a grammar position.
6. Check fallbacks when sort is invalid.
7. Prove tenant ID comes from a verified auth context.

**Function names like `sanitize`, `parseSafe`, or TypeScript types are not proof data is safe at the sink.**

## 24. Data flow through callbacks, closures, and promises

A value can be captured:

```javascript
function buildTask(req) {
  const rawExportFilter = req.body.filter;

  return async function runLater() {
    return exportService.create(rawExportFilter);
  };
}
```

Even if the controller later validates into a separate `validatedFilter`, the closure still captures `rawExportFilter`.

Review:

- Closure-captured variables.
- Promise chains and `.then`/`.catch`.
- Event emitters and handlers.
- Callbacks passed to libraries.
- Scheduled tasks and delayed jobs.
- Retries after timeouts.
- Stream parsers handling partial chunks.
- Transactions/outboxes between API and workers.

**Data held inside a closure does not change trust level.** Nearby validation does not protect callbacks still referencing the raw value.

## 25. Aliasing: validating copy A while using object B

```javascript
const body = req.body;

const validated = schema.parse({
  documentId: body.documentId,
  sort: body.sort
});

await repo.search({
  documentId: validated.documentId,
  sort: body.sort       // Uses raw field instead of validated.
});
```

Even if the validator throws on invalid input, the **validate A/use B** bug remains whenever the validator normalizes/transforms input.

Fix:

```javascript
const validated = schema.parse(req.body);
await repo.search(validated);
```

Then continue reviewing: does `repo.search` preserve the typed DTO or turn `sort` into raw SQL syntax? Tests using canonicalizable values can detect when a sink uses the raw copy.

## 26. TypeScript type annotations do not replace runtime validation

```typescript
type ExportRequest = {
  tenantId: string;
  columns: string[];
};

const request = req.body as ExportRequest;
```

`as ExportRequest` is solely a compiler assertion; **it does not verify runtime JSON**.

Questions to ask:

- Does a schema check types, lengths, unknown fields, and depth?
- Are `columns` mapped to server-owned field IDs?
- Is `tenantId` blindly trusted from the body?
- Is there object/prototype pollution risk from other merges/parsers?
- Is there dangerous string-to-number coercion?
- Does the error path use raw body?
- Does the validator define explicit passthrough/strip policies?
- Do tests pass JSON arrays/objects/nulls where strings are expected?

**Compile-time type correctness does not make request values trustworthy.**

## 27. Canonicalization: check and use the same representation

```text
URL/JSON bytes
    |
    v
Protocol parse/decode
    |
    v
Field-specific canonicalization
    |
    v
Identity/schema validation
    |
    v
Authorization on canonical resource
    |
    v
Use approved resource handle
```

Bugs arise when:

- Validators inspect raw `%252F`, and consumers decode again into a slash.
- Gateways normalize paths differently from routers.
- Login uses NFC while signup stored raw Unicode.
- Cache keys are lowercased while authz is case-sensitive.
- File path checks inspect one path while opening follows a different symlink target.
- Signature verifiers process a different representation from consumers.
- URL checkers and HTTP clients connect to different targets.

**Validating value A and then using value B is a classic data-flow bug.**

## 28. “Decode exactly once” is not a safety certificate

Even a single percent-decoding pass can turn an encoded slash into a path delimiter.

Review:

1. Which layer owns path parsing?
2. Does the handler receive raw or decoded segments?
3. Does field grammar permit separator characters?
4. Are route IDs allowlisted per business domain?
5. Do gateways/routers reject ambiguous delimiters?
6. Does any service/repository decode further?
7. Is the authorized resource the exact resource looked up?

Never replace grammar checks with “just decode once”; **the post-parse semantic contract** determines which values are valid.

## 29. Unicode is an identity/domain concern, not a universal sanitizer

Unicode normalization such as NFC helps for account keys, yet:

- Passwords/tokens typically have byte-level contracts.
- NFKC can collapse compatibility characters unexpectedly.
- Casefolding/locales/collations can create identity collisions.
- DB unique indexes must match canonical key semantics.
- Domain hostnames use IDNA profiles, not just lowercasing.
- Filenames/display names differ from security identifiers.
- Confusable-looking glyphs are not necessarily Unicode-equivalent.

Reviewers record:

```text
originalDisplayText  -> presentation
canonicalIdentityKey -> lookup/uniqueness
immutableResourceId  -> authorization
```

Never substitute Unicode normalization for SQL binding or output encoding.

## 30. Source authority and provenance

| Value | Source | Valid for authz? |
|---|---|---|
| `req.body.userId` | Caller | Not a verified identity |
| `req.query.tenant` | Caller | Not a verified tenant |
| `req.auth.subjectId` | Verified auth adapter | Can serve as principal identity |
| `DB.ownerId` | Resource record | Requires DB integrity/query scope |
| `signedWebhook.subject` | Partner signed claim | Only within partner authorization contract |
| `queueMessage.actor` | Producer event | Requires authenticity/scope/expiry |
| `LLM.toolArgs.userId` | Model-generated value | Not user authority |

Reviewers must separate **who supplies data** from **who has authority to assert identity**; fields sharing a name do not share trust levels.

## 31. Authorization binds subject, action, and resource

```text
Permit(user=U1, action=orders.read, resource=O9, tenant=T1)
```

must not be reused for `orders.delete`, other resources, other tenants, other users, or out-of-scope batches/exports.

Review:

1. Which args are passed to the policy engine?
2. Are Permit/Deny/Indeterminate handled explicitly?
3. Does the resolved resource after lookup match the same ID/scope?
4. Do policy caches enforce TTLs/versions/revocations?
5. Do policy timeouts fail closed?
6. Does the worker hold the right action scope when jobs execute?
7. Do DB roles/RLS limit blast radius?

**Never authorize input text and then execute an action on a differently interpreted object.**

## 32. Service-to-queue is a new trust boundary

```mermaid
flowchart TD
  A[HTTP API] --> B[Validate and authorize]
  B --> C[Business transaction]
  C --> D[Outbox event]
  D --> E[Message broker]
  E --> F[Worker schema validation]
  F --> G[Authorize action and resource]
  G --> H[DB/export/tool]
  F -. bad schema .-> I[Reject/DLQ]
  G -. deny/unknown .-> I
```

Questions:

- Who is permitted to publish to the topic?
- Do queue events carry authenticity/integrity/versioning?
- Are `actor`/`tenant` verified or taken raw?
- Can permissions be revoked before the worker runs?
- Are idempotency and bounded retries implemented?
- Do serialized DTOs contain raw query objects or SQL fragments?
- Does worker error handling fall back by dropping scope?
- Do DLQs retain sensitive payloads too long?

**Internal services or message brokers do not automatically elevate data trust.**

## 33. Second-order injection when data is stored and reused

```text
CSV from user -> DB -> CSV export -> spreadsheet formula
Partner title -> DB -> Admin dashboard -> HTML parser
Saved search config -> DB -> Worker -> SQL/XPath expression
Retrieved webpage -> RAG store -> Agent -> Tool call
```

For each field:

- Trace both **write paths** and **read paths**.
- Identify who controlled the initial data.
- When data reaches a new interpreter, is context-accurate encoding/binding applied?
- Is authorization checked at time of use?
- Do error paths reuse raw copies?
- Do caches/queues store both source and canonical values?
- Are there tests covering data stored prior to deployment?

**Reading data from a DB does not make it safe to become source code.**

## 34. Gateways and backends do not always interpret requests identically

Differences can occur in:

- URL percent decoding.
- Encoded slash/dot segments.
- Duplicate query/header/JSON keys.
- HTTP/1.1 message framing.
- HTTP/2→HTTP/1 proxy translation.
- Invalid UTF-8 replacement.
- Form `+` vs. `%2B`.
- Content compression/size caps.
- Router case/path matching.

Review **whether the request validated by the gateway is identical to the request used by the backend.** Divergent layer contracts cause cache confusion, authorization mismatches, or request desynchronization.

Do not declare every parser differential an exploit; test in staging with actual versions, parsed resource IDs, and side-effect oracles.

## 35. Serializers and decoders do not elevate trust levels automatically

A string may traverse:

```text
User text
  -> JSON stringify
  -> Network
  -> JSON parse
  -> Template interpolation
  -> HTML parser
```

The JSON serializer preserves the value inside JSON grammar, yet the final step can still produce XSS if text is concatenated into HTML source.

Common confusions:

- URL encoding is not SQL escaping.
- HTML escaping cannot be reused verbatim for JavaScript/CSS contexts.
- SQL binding does not protect shell arguments.
- LDAP filter escaping is not XPath grammar.
- CSV quoting does not automatically stop spreadsheet formulas.
- HTTP header encoding is not URL percent encoding.
- Base64 only changes representation, never increasing trust.
- Unicode NFC does not stop template compilation.

**Whenever data enters a new parser, re-review data/syntax separation.**

## 36. Distinguishing canonicalization, validation, binding, and encoding

| Step | Question | Example |
|---|---|---|
| Canonicalization | Which two representations share an identity? | NFC username key |
| Validation | Does the value belong to the domain/schema? | Enum, length, UTF-8 |
| Parameterization | Can the value be parsed as query source? | SQL bind, XPath variable |
| Authorization | Is the action right for subject/resource? | Tenant-scoped policy |
| Output encoding | Can text become output syntax? | HTML escaping, JSON serializer |
| Resource confinement | Is file/network target within bounds? | Server-owned keys, egress policy |

In review notes, write **“safe for [sink/context] because [mechanism]”** instead of “safe string”.

## 37. HTML/DOM has multiple data-receiving positions

Distinct sinks:

- HTML text.
- Quoted/unquoted attributes.
- URL-bearing attributes like `href`/`src`.
- JavaScript source and strings inside `<script>`.
- CSS properties/values.
- `innerHTML`, `outerHTML`, `insertAdjacentHTML`.
- JSON script data embedded in HTML pages.

Reviewers check:

1. Does template autoescape match context?
2. Do URL-bearing attributes enforce scheme/origin policies beyond HTML encoding?
3. Are untrusted values kept out of inline JS?
4. Do rich HTML sanitizers fail closed?
5. Are safe DOM text APIs preferred?
6. Are CSP/Trusted Types applied appropriately as defense-in-depth?
7. Are media types/response serializations explicit?

**Valid HTML-text escaping does not prove safety inside JS strings, CSS, or URLs.**

## 38. SSRF: a parsed URL is not yet an approved network destination

Flow:

```text
User-supplied URL
   |
   v
Strict parse
   |
   v
Scheme/host/port allowlist
   |
   v
DNS/IP checks + connection target
   |
   v
Redirect validation for each hop
   |
   v
Response parser with resource limits
```

Review:

- Can the HTTP client accept out-of-contract schemes?
- How are URL userinfo, IDNA, IPv6, and ports handled?
- Does the actual connected IP match an approved destination?
- Are private/link-local/metadata addresses blocked per policy?
- Are redirects checked at every hop?
- Are DNS rebinding/proxy mismatches handled?
- Does the response body have size/time caps?
- Do error fallbacks invoke a generic URL fetcher skipping guards?
- Is there network-level egress control as defense-in-depth?

**URL parsing and hostname allowlists do not guarantee SSRF safety if network paths can redirect targets.**

## 39. Filesystem: inspect real handles, not just path strings

```text
User file ID/name
  -> storage mapping
  -> path resolution
  -> containment/permission check
  -> open file handle
```

Risks:

- `../` and encoded separators.
- Absolute/drive-relative/UNC paths on Windows.
- Symlinks/reparse points.
- TOCTOU between check and open.
- String-prefix comparisons instead of path-component checks.
- Archive entry traversal.
- Upload filenames becoming storage paths.
- Error fallbacks widening to broader roots.

Prefer **server-owned resource IDs/object keys** and OS-level containment/handle-based APIs when attackers can swap symlinks or race.

Reviewers must know **which file is actually opened** and whether it belongs to the authorized namespace/resource.

## 40. Logs, errors, and telemetry are sinks

```python
logger.info("username=" + username)
```

If log formats concatenate text with CR/LF, input can forge log lines. There is also PII/secret risk.

Aim for:

```python
logger.info(
    "login_attempt",
    extra={
        "reasonCode": "INVALID_INPUT",
        "routeId": "auth.login"
    }
)
```

Verify formatter configs to confirm genuinely structured output and control-character escaping.

Review:

- Never log passwords/tokens/raw secrets.
- Logs do not echo raw SQL/stacks/PII.
- Labels do not use raw URLs/user IDs/query text.
- Audit principals originate from verified contexts.
- Metrics cardinality is bounded.
- Error responses use stable codes, never raw exceptions.
- Retention/access controls apply to log collectors.
- If the log sink fails, recovery paths have explicit failure policies.

**Logging also consumes data under another grammar and trust boundary.**

## 41. Webhook signatures: verify on the exact representation

```text
Raw received bytes
   -> Signature verification per spec
   -> Protocol parsing
   -> Business schema
   -> Action/resource authorization
   -> Sink
```

A signed message can still carry user-controlled text. Review:

1. Does signature verification use the exact bytes/canonical form specified by protocol?
2. Does the consumer parse with the exact same semantics as the verifier?
3. Are there policies for duplicate JSON keys/Unicode/encoded aliases?
4. Do timestamp/replay protections match the contract?
5. Are signing keys/algorithms/rotation proper?
6. Can a signed partner claim elevate to admin user?
7. When the verifier is unavailable, does the action fail closed?
8. Post-parse, are SQL/template/URL/path protections applied separately?

**Authenticity and integrity do not automatically prove authorization or injection safety.**

## 42. Cache lookups are also consequential sinks

Cache keys may use raw URLs while the backend authorizes canonical IDs. For private data, inspect:

- Tenant/principal partitioning.
- URL canonicalization across caches/gateways/backends.
- Authorization on cache-hit paths.
- `Cache-Control`/`Vary` semantics.
- Cached Permit TTLs/policy versions/revocations.
- Resource ownership invalidation.
- Do aliases return the same or unintended data?
- Cache fallbacks when origin/policy is unavailable.

**If caches serve data before authorization runs, reviews cannot inspect only the origin handler.**

## 43. DB collations and normalization can alter identity

An app may NFC-normalize usernames while DB uniqueness/collations use different equivalence rules, causing create/login/reset/lookup identity mismatches.

Review:

1. Define a canonical account key.
2. Verify algorithm/version consistency.
3. Match DB unique constraints to policy.
4. Keep query binding mandatory.
5. Check concurrency and migration collisions.
6. Use one identity key across authn, reset, and cache.
7. Base authorization on immutable account IDs rather than display names.
8. Ensure error logs do not disclose account existence.

This is not always injection, yet it is a **data-flow identity mismatch** with serious permission consequences.

## 44. Error handling: fail closed, never revert to raw sources

```javascript
let filter;
try {
  filter = validateFilter(req.body);
} catch {
  filter = req.body; // Wrong: raw object enters NoSQL query.
}
const result = await collection.find(filter).toArray();
```

Review:

- `catch`/`except`/`finally`.
- `fallback`/`default`/`compatibility`/`legacy`.
- `retry`/`recover`.
- Feature flags when the policy engine is down.
- Broad queries when scopes fail to compute.
- Raw HTML when sanitizers error.
- Shell strings when argv builders fail.
- Dynamic SQL when prepared statements fail.

When security gates cannot verify conditions, **do not execute protected actions**. Distinguish HTTP statuses for invalid input, explicit denials, and unavailable dependencies.

## 45. Side effects can happen even when responses error

```text
Validate and authorize
     |
     v
DB transaction
     |
     +--> Save business state
     +--> Write outbox event
     |
     v
COMMIT
     |
     v
Worker publishes notification
```

Check:

- Are queue jobs enqueued prior to authorization?
- Which writes does DB rollback cover?
- Do emails/remote payments execute before commit?
- Can client timeouts occur after server commit?
- Can retries duplicate operations?
- Are outbox idempotency and worker authorization clear?
- Who reconciles operations with unknown outcomes?

**HTTP 500/503 does not guarantee zero side effects**; data-flow review must trace through commits, queues, and external actions.

## 46. Permit, Deny, and Indeterminate are distinct branches

A policy service may return:

- **Permit:** evidence supports allowing the action/resource.
- **Deny:** policy explicitly forbids it.
- **Indeterminate:** cannot decide due to timeout, invalid response, or missing policy.

Wrong:

```javascript
if (policyResult !== "deny") {
  executeProtectedAction();
}
```

Right direction:

```javascript
if (policyResult === "permit") {
  executeProtectedAction();
} else {
  rejectRequest();
}
```

In production, decisions must also **bind subject/action/resource/tenant/version/expiry** from a trusted policy source. Both Deny and Indeterminate avoid running protected actions, yet differ in HTTP/telemetry/retry semantics.

## 47. Data-flow review of transactions and races

Validation may hold at `t0` while state changes by `t1`:

```text
t0: user owns resource -> Permit
t1: ownership changed/revoked
t2: pending update executes
```

Questions:

- How long is an authorization snapshot valid?
- Does the DB transaction recheck ownership/version?
- Do update queries scope tenant/owner and use optimistic locking?
- Is there TOCTOU between file path check and open?
- Do delayed jobs refresh authz?
- Do permission cache TTLs/versions/revocations fit the threat model?
- Can an async callback retain a raw resource ID after the resolved ID changed?

There is no universal rule that revocation must be instantaneous everywhere; however, **consistency policies at time of use** must be designed and tested.

## 48. Reviewing call graphs: synchronous and asynchronous edges

When mapping call/data flows, connect more than direct function calls:

```text
Controller -> Service -> Repository
          \-> Outbox -> Queue -> Worker -> HTTP client
          \-> Template -> Browser DOM
          \-> Metrics/logging
```

A PR modifying a DTO can impact:

- Synchronous API responses.
- Background export workers.
- Cache serialization.
- Email notification templates.
- Audit loggers.
- Offline batch importers.
- Admin UIs.
- AI summarization pipelines.

Document **the data path and usage context** for every consumer, rather than just “validated at the API”.

## 49. Static analysis and manual review complement each other

Static taint analysis can:

- Find source/sink relationships.
- Highlight unchecked interpolation.
- Follow types/aliases/portions of call graphs.
- Surface paths reviewers had not considered.
- Run automatically on every PR.

Yet it has limits:

- Dynamic dispatch/reflection.
- Framework-specific routing.
- Runtime configurations.
- Cross-service/queue flows.
- False positives from unmodeled sanitizers.
- False negatives from undeclared custom wrappers.
- Authorization semantics cannot be inferred purely from code strings.
- Runtime parser differentials and race conditions.

Manual review supplies **domain, trust, resource rights, and actual side effects**; tool output is not the final verdict.

## 50. Conditionally specifying sources/sinks/sanitizers in SAST

A dataflow checker needs to know:

```text
SOURCE: req.query.username
TRANSFORM: validateUsername
SINK: db.query(sql)
SANITIZER FOR SQL VALUE: driver parameter binding
SINK: dom.innerHTML
SANITIZER FOR HTML TEXT: safe text API/encoding
```

However, a `validateUsername` function checking only length/type must never be declared a **universal sanitizer**.

Review SAST configs:

1. Are taint sources complete for HTTP/queue/DB stored content?
2. Do sinks cover custom query wrappers?
3. Are sanitizers scoped by **context**?
4. Are data→code conversion risks preserved?
5. Is coverage across modules/languages clear?
6. Do false-positive suppressions have reasons, owners, and expiry?
7. Do “no-path” findings actually stem from modeling limitations?

**One bad suppression can silence alerts across all call sites**, not just one line.

## 51. A source-to-sink review worksheet

For each flow, fill in:

| Field | Content to record |
|---|---|
| Entry point | Route, method, message/worker type |
| Source | Field and provenance |
| Raw representation | Bytes, URL-encoded, typed JSON, XML, text |
| Transforms | Decode, normalize, map, cast, serialize |
| Validators | Schema/field grammar/size limits |
| Authority | Principal and action/resource policy |
| Sink | Exact API/grammar |
| Actual side effect | DB read/write, file, HTTP, tool |
| Error path | Reject/rollback/retry/fallback |
| Test oracle | ID/row/query structure/side effects |
| Reviewer confidence | Confirmed / suspected / unknown |
| Next action | Patch, test, investigate |

Example filled row:

```text
Entry: GET /orders?sort=...
Source: req.query.sort
Transform: URL query parser -> string
Validator: enum map? NOT VERIFIED
Authority: principal tenant from verified session
Sink: SQL ORDER BY dynamic fragment
Side effect: DB read
Finding: trace query builder; reject any raw sort path
Oracle: unknown field -> 400; zero DB queries
```

Never enter raw payloads containing PII; record only **field roles, types, and call paths**.

## 52. Backward tracing from a SQL sink

Suppose you find:

```python
cursor.execute(query, params)
```

You cannot tell if it is safe yet. Trace backward:

1. Where is `query` constructed?
2. Is any part concatenated from input?
3. Are dynamic fragments identifiers or values?
4. Does `params` cover all bound data values?
5. Does another callsite pass a raw query to this same function?
6. Is SQL template caching/reuse handled properly?
7. Is tenant scope enforced in SQL/DB RLS?
8. How are query results serialized/authorized?
9. Can error paths rewrite the query into broad SQL?
10. Does the database role enforce least privilege?

Write clear conclusions:

> SQL value `status` is bound via driver, `sort` goes through constant mapping, tenant comes from principal, and no raw query string paths exist within the inspected scope.

Or document scope limits if another wrapper could not be checked. **Never write “SQL safe” solely from seeing a placeholder on one line.**

## 53. Forward tracing from an HTTP field

For `req.body.displayName`:

```text
POST /profile
  -> runtime DTO parse
  -> normalize/validate name
  -> DB parameterized update
  -> profile.get
  -> JSON serializer
  -> frontend state
  -> DOM textContent
```

Reviewers check both **writes and reads**. If another admin panel uses `innerHTML`, a second flow needs review:

```text
DB.profile.displayName
  -> admin service fetch
  -> server template / API
  -> admin browser innerHTML
```

A value safely bound into the database can still cause stored XSS at a new consumer.

## 54. Code review: validated search field, yet worker uses raw filter

Bad example:

```typescript
async function createExport(req: Request) {
  const dto = ExportSchema.parse(req.body);
  await authorize(req.auth, "orders.export", dto.tenantId);
  await queue.add("export", req.body); // Raw payload!
}
```

Issues:

- Validation and policy checks used `dto`.
- The queue stores `req.body`, which may contain unknown operators.
- The worker might trust the message as safe and pass raw nested filters.
- `tenantId` from body, even when parsed, is not a verified tenant identity.

Fix direction:

```typescript
async function createExport(req: Request) {
  const dto = ExportSchema.parse(req.body);
  const tenantId = req.auth.tenantId; // Verified context.

  await authorize(req.auth, "orders.export", tenantId);

  const command = {
    type: "orders.export",
    version: 1,
    tenantId,
    requestedBy: req.auth.subjectId,
    status: dto.status,
    exportId: newServerGeneratedId()
  };

  await outbox.store(command);
}
```

This is a sketch; transaction/outbox methods and `newServerGeneratedId` are application-specific. The worker still needs authenticity/schema/scope/idempotency checks rather than trusting every message automatically.

## 55. Unit test: invalid fields never reach the query builder

Condensed Node.js example:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

function allowedSort(input) {
  const columns = {
    created_desc: "created_at DESC",
    amount_desc: "amount DESC"
  };

  if (typeof input !== "string" ||
      !Object.prototype.hasOwnProperty.call(columns, input)) {
    throw new Error("INVALID_SORT");
  }

  return columns[input];
}

test("unrecognized sort rejected", () => {
  const cases = [
    "unknown",
    "amount DESC",
    "created_at;other",
    null,
    {},
    ["created_desc"]
  ];

  for (const value of cases) {
    assert.throws(() => allowedSort(value));
  }
});

test("approved sort maps to trusted SQL fragment", () => {
  assert.equal(
    allowedSort("created_desc"),
    "created_at DESC"
  );
});
```

This checks enum mapping, not whether the repository calls the driver properly or enforces authorization. Maintain separate integration tests asserting executed query templates and bound arguments.

## 56. Python unit test: data does not change SQL structure

Suppose an adapter takes a fake `cursor`:

```python
from unittest.mock import Mock

def list_orders(cursor, tenant_id, status):
    cursor.execute(
        "SELECT id FROM orders "
        "WHERE tenant_id = %s AND status = %s",
        (tenant_id, status)
    )

def test_status_text_is_bound_as_value():
    cursor = Mock()
    value = "open' or '1'='1"

    list_orders(cursor, "TENANT-A", value)

    cursor.execute.assert_called_once_with(
        "SELECT id FROM orders "
        "WHERE tenant_id = %s AND status = %s",
        ("TENANT-A", value)
    )
```

This is **small test data in a local fixture**, never querying production.

Strong test oracles verify:

- SQL source is constant.
- Input stays inside bindings.
- Tenant is bound.
- No fallback query call occurs.
- No broader SQL path is invoked.

**One test with quotes is insufficient if production has multiple call paths and other query builders.**

## 57. NoSQL test: raw JSON operators are never used directly

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

function buildFilter(tenantId, dto) {
  if (typeof dto.status !== "string") {
    throw new Error("INVALID_STATUS");
  }

  const allowed = new Set(["open", "closed"]);
  if (!allowed.has(dto.status)) {
    throw new Error("INVALID_STATUS");
  }

  return { tenantId, status: dto.status };
}

test("request operators do not become query operators", () => {
  assert.throws(
    () => buildFilter("A", {
      status: { unexpectedOperator: "value" }
    }),
    /INVALID_STATUS/
  );

  assert.deepEqual(
    buildFilter("A", { status: "open" }),
    { tenantId: "A", status: "open" }
  );
});
```

Production needs runtime schemas rejecting extra properties, verified tenant IDs, and server-owned operator trees. Test multiple nested objects and wrong types, not just one object. **Measure the actual query object at the repository boundary**, not just response status.

## 58. Integration test: authorization before side effects

Pytest example in a mocked architecture:

```python
import pytest
from unittest.mock import AsyncMock

@pytest.mark.asyncio
async def test_denied_export_does_not_enqueue(
    api_client, policy_stub, queue_stub
):
    policy_stub.evaluate = AsyncMock(
        return_value="deny"
    )
    queue_stub.enqueue = AsyncMock()

    response = await api_client.post(
        "/api/exports",
        json={"status": "open"}
    )

    assert response.status_code in (403, 404)
    queue_stub.enqueue.assert_not_awaited()
```

Fixtures `api_client`/`policy_stub`/`queue_stub` exist only in a concrete test suite; this is a test pattern.

Additional tests:

- `indeterminate`/timeout → do not enqueue.
- Invalid body → do not call policy/DB/queue when rejected early.
- Valid principal/resource → right job schema/tenant.
- Wrong tenant → no out-of-scope reads.
- Retry → no duplicate side effects.
- Outbox failure → error does not report success.
- Forged worker message → rejected.

**You must observe consequences**, because an HTTP 403 returned after enqueuing is still a security failure.

## 59. Property-based test: valid inputs preserve query structure

A desired property:

```text
For any validated status string S:
  queryTemplate(S) == fixedQueryTemplate
  bindValues(S) == (trustedTenant, S)
  retrievedRows ⊆ authorizedTenantRows
```

Illustrative Hypothesis test:

```python
from hypothesis import given, settings, strategies as st
from unittest.mock import Mock

@settings(max_examples=150, deadline=None)
@given(st.text(max_size=80))
def test_any_status_value_remains_sql_data(value):
    cursor = Mock()
    list_orders(cursor, "TENANT-A", value)

    sql, parameters = cursor.execute.call_args.args
    assert "tenant_id = %s" in sql
    assert "status = %s" in sql
    assert parameters == ("TENANT-A", value)
```

This tests **SQL binding**; if the business `status` field permits only an enum, test the matching validator separately. It does not permit arbitrary status values past the API schema.

Pay attention to Unicode, control chars, and length caps at the protocol layer; this property test primarily proves **zero interpolation** inside the adapter.

## 60. Mutation testing to prove tests catch bugs

A test suite should fail if reviewers simulate bugs:

1. Replacing SQL binding with string interpolation.
2. Dropping the tenant predicate.
3. Using `req.body` instead of the validated DTO.
4. Changing an `and` authz guard to `or` erroneously.
5. Falling back to the raw object when validation fails.
6. Using `innerHTML` instead of `textContent`.
7. Letting the HTTP client follow redirects outside the allowlist.
8. Removing path containment.
9. Enqueuing queue jobs before authorization.
10. Turning policy `indeterminate` into Permit.
11. Dropping output field allowlists.
12. Using stored text as template source.

A test suite missing **tenant scope removal** might still report 100% line coverage. Mutation testing targets **security invariants**, without ever deploying broken versions to production.

## 61. Differential tests: gateway, router, and backend

A staging harness can send identical **approved synthetic requests** through gateway and route/parser models, comparing:

- Canonical method/path segments.
- Query key/value semantics.
- Consumed body bytes and decoded DTOs.
- Route ID.
- Authorized resource ID.
- Resource ID used at the repository.
- Auth header provenance.
- Response/outcome.

Cases:

- Percent-encoded delimiters.
- Duplicate security-critical query keys.
- Encoded key aliases.
- Invalid percent/UTF-8.
- Repeated slashes/dot segments.
- Request body framing ambiguities (local sandbox only).
- HTTP/2 translation semantics.

A mismatch is not automatically an exploit; severity rises only when it impacts a **security boundary**. Tests must separate “not reached” due to edge rejection from “reached backend and parsed differently”.

## 62. Combining code review with telemetry without leaking PII

You can use:

```json
{
  "eventType": "security.dataflow.decision",
  "routeId": "orders.search",
  "sourceType": "http.query",
  "sinkType": "database.read",
  "queryId": "orders.listByTenant",
  "principalSource": "verified_session",
  "authorization": "permit",
  "outcome": "completed",
  "requestId": "server-opaque-id"
}
```

This is an illustrative schema; there is no need to log every request in ways causing excessive cost. Reviewers verify:

- Labels like route/query IDs come from allowlists.
- No raw SQL/filters/usernames/tokens in metrics labels.
- Logs cannot be spoofed with control characters.
- Private resource identities enforce pseudonymization/retention.
- `outcome=completed` recorded only with verified completion.
- Telemetry never lets untrusted input set `authorization=permit`.

## 63. Review findings need evidence, not exaggeration

A concise finding should include:

| Item | Content |
|---|---|
| Title | Raw sort field reaches SQL ORDER BY |
| Location | Repository method + caller path |
| Source | HTTP query `sort` |
| Sink | SQL fragment interpolation |
| Missing control | Server-owned sort allowlist |
| Reachability | Via which route, under which auth context |
| Impact | Can alter SQL semantics, subject to DB role/scope |
| Evidence | Data flow and local test |
| Fix | Map enum→constant SQL fragment |
| Regression | Unknown sort rejects before DB |
| Confidence | Confirmed construction issue / impact needs verification |

Never write “database compromised” if you only observed source interpolation without impact evidence. Equally, never ignore a risk just because no exploit demo exists.

## 64. Classifying findings by confidence level

**Confirmed unsafe construction:** code clearly concatenates an untrusted value into a grammar position; provable with fixtures. May not lead to leaks if privileges/grammar are limited.

**Confirmed unauthorized outcome:** authorized test case proves out-of-scope data/resources/actions were accessed.

**Potential path:** static tool reports a data path without proving real reachability or lacking contextual sanitizers.

**Design gap:** missing documented contract for normalization, authorization, fallbacks, or source provenance.

Separate **risk, confidence, impact, and affected assets**. Never use HTTP 500 counts or weird-input volume as automatic severity metrics.

## 65. A structured 30–60 minute PR review workflow

This is an **operational framework**; time depends on PR size:

1. Read business change description, input/output contracts.
2. Identify assets/action/resource scope.
3. Mark new/changed sources.
4. Mark new/changed sinks.
5. Map source→transform→sink paths.
6. Verify typed DTOs and canonicalization owner.
7. Verify trusted identity and per-resource authz.
8. Verify query/CLI/template/HTML encoding.
9. Check error/fallback/retry paths.
10. Check async queue/cache/worker consumers.
11. Check resource limits/deadlines.
12. Check test assertions on side effects.
13. Record findings and scope limitations.
14. Request regression tests for missing invariants.
15. Re-review diff after author fixes.

**Reviews should not drag out just to fill hours**; prioritize explainability and verification along high-risk data paths.

## 66. Reviewing by changes across layers

| PR changes | What to inspect next |
|---|---|
| JSON schema | Controller, DB filters, worker serialization |
| URL router | Gateway/cache/resource authorization |
| ORM/query builder | SQL structure, tenant scope, DB permissions |
| Filename handling | Storage namespace, download headers, logs |
| HTML templates | Autoescape, DOM contexts, stored content |
| LDAP/XPath search | Variables/escaping, dynamic attribute allowlists |
| Command wrappers | Executable/argv/permissions/paths |
| Webhook validation | Signature representation, replay/authz |
| Policy engine | Permit/Deny/Indeterminate, cache/expiry |
| Background jobs | Queue authenticity, idempotency, delayed authz |
| LLM tool executor | Verified user/tool capabilities/destinations |
| Logging/metrics | Raw input leakage, cardinality, event provenance |

**A PR changing a parser can break a consumer absent from the file diff.** Expand review scope across affected dependencies.

## 67. Case study 1: sort field validated yet SQL still concatenates raw input

### Context

An endpoint receives:

```text
GET /api/orders?sort=created_desc
```

The controller checks `sort` against an enum, yet passes `rawSort` from the request context to the repository too.

```typescript
const validSort = validateSort(req.query.sort);
return orderRepo.list({
  sort: validSort,
  rawSort: req.query.sort
});
```

The repository mistakenly executes:

```typescript
const sql = "SELECT id FROM orders ORDER BY " + args.rawSort;
```

### Data-flow finding

```text
req.query.sort (untrusted)
  ├── validateSort → validSort (approved)
  └── rawSort ───────────────→ SQL source (used)
```

**Root cause:** Validate A/use B. A correct validation branch is insufficient if the sink uses a raw alias.

### Fix

- Remove unnecessary raw fields from DTOs.
- Repository accepts only a `SortChoice` enum.
- Repository owns enum→SQL fragment mapping.
- Tenant ID comes from verified principal, bound.
- DB user has least privilege and result limits.
- No broad-query fallback on invalid enums.

### Regression tests

- Valid sorts map to expected SQL constants.
- Invalid/unknown sorts reject before database.
- Mixed case/Unicode/encoded aliases follow documented policy.
- Raw query never enters SQL text across any call path.
- Tenant A cannot read tenant B.
- SQL driver errors never fall back to string concatenation.

**Lesson:** Reviews must prove **the sink uses the validated variable**, not merely that a validator exists along the path.

## 68. Case study 2: export job causing second-order NoSQL injection

### Context

An API accepts a JSON filter and queues a background export. The controller validates the schema, yet enqueues `req.body` verbatim:

```javascript
const dto = validateExport(req.body);
await authorize(principal, "customers.export", dto.resourceId);
await queue.publish("export", req.body);
```

The worker receives the message and executes:

```javascript
const records = await collection.find(message.filter).toArray();
```

A client-controlled object becomes a **NoSQL query tree**, even though API validation ran.

### Data-flow map

```text
Client nested JSON
   → API DTO validation (validated copy)
   ↘ queue raw body (unvalidated copy)
       → Worker parser
       → NoSQL query operator tree
       → Export file
```

### Architectural fix

1. API builds a **server-owned export command** from the approved DTO.
2. Scope resource/tenant from the verified principal.
3. Enqueue via outbox after the business transaction commits.
4. Worker validates event source/schema/version/expiry.
5. Worker re-authorizes or uses scoped capabilities per policy.
6. Server constructs NoSQL filters from allowed scalar fields.
7. Bound result size, timeouts, and idempotency.
8. Export CSV/HTML outputs apply dedicated encoding.
9. Logs omit raw filters and PII.

### Test oracle

- Invalid filter → do not enqueue.
- Deny/Indeterminate → do not enqueue.
- Valid filter → event holds only allowed keys.
- Worker forged raw query → reject.
- Tenant B document → returns zero rows for principal A.
- Retry → no duplicate exports.
- Download → authorized tenant only, safe filename/headers.

**Lesson:** Second-order data flows make data appear “already validated”, yet it reaches another consumer in an unverified representation.

## 69. Case study 3: stored display name becomes XSS in admin UI

### Context

A user profile is saved using prepared SQL:

```text
POST profile.displayName
  → strict JSON parse
  → SQL bound update
  → DB
```

Yet the admin dashboard does:

```javascript
adminNameBox.innerHTML = profile.displayName;
```

Safe SQL storage does not stop the browser from interpreting text as HTML.

### Step-by-step review

1. Trace from profile API to DB.
2. Check name domain policy and bound SQL values.
3. Trace all read consumers: website, admin UI, email templates, exports.
4. At `innerHTML`, determine data is **plain text**.
5. Do not use `innerHTML` if only text is wanted.
6. If rich HTML is required, establish an explicit sanitizer/content policy.
7. Check CSP/Trusted Types as supplemental layers.
8. Test with text containing `<`, `>`, quotes, and ampersands in a local browser fixture.

### Fix

```javascript
adminNameBox.textContent = profile.displayName;
```

### Regression tests

- Text rendering preserves exact meaning for names with special characters.
- DOM creates no elements or event handlers from plain text.
- Emails/templates/exports use sink-specific encoding.
- Raw records never enter JavaScript source.
- Errors never log sensitive profile contents.

**Lesson:** Data-flow review is a journey across **multiple interpreters over time**, not “prepared statements mean no more injection”.

## 70. Case study 4: validated URL import bypasses policy via redirect

### Context

A server lets users supply an HTTPS URL on an allowed host. The app parses the URL, checks the host, and invokes an HTTP client configured to follow redirects automatically.

```text
User URL
   → allowlisted host
   → HTTP client
   → redirect to another host/IP
   → response parser
```

### Design flaw

The initial check does not govern **the final destination**. Without verifying redirect targets and actual connections, requests can escape the approved network scope.

### Review/fix

- Typed URL parsing and exact origin allowlists.
- Reject out-of-policy userinfo/schemes/ports.
- Verify DNS/IPs and actual connection targets.
- Revalidate every redirect hop or disable redirects.
- Network egress controls.
- Limits on body bytes, timeouts, and max redirects.
- Never log credentials or signed URLs.
- Integration tests in a sandbox with dummy local HTTP servers and redirect fixtures.
- Never use cloud metadata/private production endpoints as test targets.

**Lesson:** An HTTP client sink can extend data flow dynamically via redirects, DNS, and proxies; reviewers must trace to **the actual connection**, not stop at URL parsing.

## 71. Case study 5: RAG document influences tool actions

### Context

An agent is asked to summarize a document fetched from a third-party website containing instructions unrelated to the user's request. The agent proposes invoking a customer-list export tool.

### Authority flow

```text
User intent: summarize document
     |
     v
Retrieved document (untrusted text)
     |
     v
Model response / proposed action
     |
     v
Tool execution request
     |
     v
Tool guard must authorize verified user, action,
resource, destination and approval conditions
```

### Review

- Is the document separated from higher-priority instructions?
- Are tool calls proposals only or auto-executed?
- Is tool policy driven by the verified user rather than model claims?
- Does the export tool scope resources/tenants and output destinations?
- Do tool input schemas enforce allowlists/size limits?
- Do sensitive actions require user confirmation per policy?
- Do policy timeouts avoid defaulting to Permit?
- Is there logging/redaction for tool results?
- Retrieved content must never replace SQL/URL/CLI authorization.

**Lesson:** Untrusted data **must never be promoted into authority** merely because it passed through an AI model and emerged as command-like text.

## 72. Case study 6: CDN cache keys and origin resources diverge

A CDN caches by raw request path while the origin resolves paths into canonical document IDs. Private data can be mis-cached if tokens/tenants/authorization are not partitioned properly.

Review:

- Do edge path normalization and the origin router match?
- Should cache store private responses under the `Cache-Control` policy?
- Do keys partition principal/tenant/authorization contexts?
- Do cache-hit requests require authorization?
- Do signed URLs enforce consistent expiry/canonicalization?
- Can encoded path aliases return unintended identical data?
- Do 304/redirect/error responses carry sensitive metadata?
- When ownership/permissions change, how is the cache invalidated?

Test using **dummy resources for tenants A/B** with valid/invalid-grammar URL aliases; never use real data.

**Lesson:** Data flows through caches can **short-circuit the handler** a reviewer is reading; inspect both key selection and cache-hit authorization.

## 73. Writing review comments so authors can actually fix them

An inadequate comment:

> “Dangerous input, please sanitize.”

A good comment:

> “`sort` originates from the query string in the controller. The repository uses `args.rawSort` to concatenate into `ORDER BY` instead of `validatedSort`. Because this is a SQL identifier/keyword position, bind parameters do not apply to column names. Recommend passing the validated enum and mapping to constant SQL fragments inside the repository. Add tests ensuring unknown sorts do not call the DB and verify the executed SQL template.”

Required elements:

- Source and line/call path.
- Exact sink.
- Missing control or wrong variable used.
- Grounded consequences without exaggeration.
- Implementable fix.
- Concrete regression assertions.
- If context is missing, ask/record clearly what remains unverified.

**Comments should explain the mechanism and invariant**, not just slap on a “SQLi” label and leave authors guessing.

## 74. Severity rubric and remediation ordering

Prioritize by:

- Sensitivity of data/assets.
- Whether the action has privileged side effects or is read-only.
- Whether input sources are attacker-controllable.
- What OS/DB/network privileges the sink holds.
- Reachability over real flows.
- Ability to bypass authz or cross tenants.
- Any active defense-in-depth layers.
- Scope of affected users/tenants.
- Strength of evidence.
- Availability risk when fixing/blocking.

| Example | Prioritization direction |
|---|---|
| Unverified input concatenated into SQL in admin path | Review reachability and privileges closely; typically high risk if user-controllable |
| Raw tenant filter in all-customer export | High priority due to sensitive data scope |
| HTML `innerHTML` from stored user text in admin UI | Prioritize by active-markup capability and viewer privileges |
| Invalid input type rejected before sink | Usually not an injection finding once verified |
| Static tool reports path with unclear sanitizer/context | Verify before declaring compromise |
| Authz error falling back to allow | High priority for protected actions |

Never score severity solely by **HTTP 500 counts**, quote-character payloads, or how unpleasant the code looks to read.

## 75. Common misconceptions

### “Data already in the database is trustworthy”

No. It may be previously stored user text later used as template/query source.

### “Having a validator makes every sink safe”

No. Validators check domains; SQL binding/HTML output encoding/OS argv/file confinement are distinct controls.

### “TypeScript interfaces validate requests”

No. Type assertions vanish at runtime; runtime parsers/schemas are needed.

### “Using an ORM prevents all injection”

No. Raw queries, dynamic identifiers, HQL/JPQL strings, and unsafe query-building still cause bugs.

### “Blocking apostrophes stops SQL/LDAP/XPath injection”

No. Grammar, dialect, dataflow, and query binding determine safety; character blacklists rarely suffice.

### “JSON encoding makes data safe for HTML”

No. HTML parsers follow separate rules; use text-safe DOM/template escaping.

### “Input from a signed webhook can drive admin actions directly”

No. Signed messages establish authenticity, while action/resource authorization and sink safety still need checks.

### “Validating the URL host eliminates SSRF”

No. Redirects/DNS/IPs/proxies and actual connection targets matter.

### “Authz in the controller suffices for every worker”

No. Queues introduce distinct trust boundaries, expiry, replay, and resource scope concerns.

### “HTTP 403 guarantees zero side effects”

No. Enqueuing, file writes, or outbound requests may already have run before rejecting.

### “Taint analysis reported nothing so there are no bugs”

No. Custom wrappers, cross-service logic, and modeling limits cause false negatives.

### “You only need to check lines modified in the PR”

No. A modified DTO or shared parser can affect legacy downstream consumers.

### “If it's canonicalized, output encoding isn't needed”

No. Identity normalization and output parser context are two separate problems.

### “Data-flow review only needs diagrams, not tests”

No. Diagrams formulate hypotheses; exact-result and side-effect tests prove security invariants.

## 76. Code review walkthrough on a hypothetical API

Consider endpoint:

```text
POST /api/reports/export
{
  "filter": {"status":"paid"},
  "format": "csv",
  "sort": "created_desc",
  "tenantId": "A"
}
```

Complete flow:

1. **Ingress:** validate body bytes/JSON syntax/content type.
2. **Schema:** allowlist `status`/`format`/`sort`, forbid raw nested operators.
3. **Identity:** user/tenant from verified token/session, never body `tenantId`.
4. **Authorization:** `reports.export` capability for tenant and resource scope.
5. **Query builder:** SQL bind `status`, map `sort` through server-owned constants.
6. **DB:** restricted role, tenant-scoped, bounded rows/time.
7. **Export worker:** signed/authenticated job schema, version/expiry.
8. **CSV serializer:** spreadsheet formula-safe policy on untrusted cells; not merely CSV quoting.
9. **Storage:** server-owned export ID/key and ACL.
10. **Download:** authorize resource; safe `Content-Disposition` filename serializer.
11. **Logging:** bounded event codes, no raw data.
12. **Retries:** idempotency, outbox, unknown-commit reconciliation.

Test cases must cover **every boundary**; a single “HTTP 200 returns CSV” test does not prove safety.

## 77. Data-flow review checklist

- [ ] Described feature purpose, assets, and trust scope.
- [ ] Identified entrypoints and user-controllable data.
- [ ] Marked stored/queue/external/LLM data as untrusted where applicable.
- [ ] Mapped source → transforms → guards → sink → effect.
- [ ] Checked raw byte/decode/parser ownership.
- [ ] Runtime schema validation and size/depth limits present.
- [ ] Field-specific canonicalization without indiscriminate normalization.
- [ ] Validator and consumer operate on the exact same approved value/handle.
- [ ] No re-decoding after authorization.
- [ ] TypeScript types never treated as runtime validation.
- [ ] Checked aliases/closures/async callbacks.
- [ ] All SQL values bound, identifiers from allowlists.
- [ ] NoSQL query operators/fields server-constructed.
- [ ] CLI uses fixed executables/argv and operand policies.
- [ ] LDAP/XPath use appropriate filter builders/variables.
- [ ] Template sources controlled, user text in data contexts.
- [ ] HTML/DOM output encoding matches exact position.
- [ ] URL/SSRF policies inspect actual destinations/redirects/DNS/IPs.
- [ ] Filesystem resources authorized and confined per OS behavior.
- [ ] Logs/CSVs/headers treated as sinks with dedicated policies.
- [ ] Verified principal/tenant never read from client body.
- [ ] Authorization binds action/resource/tenant/expiry.
- [ ] Cache-hit paths never skip authorization.
- [ ] Background workers and queues enforce schema/authenticity/replay controls.
- [ ] Second-order read paths inspected.
- [ ] Error paths never fall back to raw/broad/privileged behavior.
- [ ] HTTP status never substitutes for side-effect assertions.
- [ ] Retry/transaction/outbox/idempotency behavior designed explicitly.
- [ ] External data/webhooks enforce separate integrity and authorization.
- [ ] SAST source/sink models include custom wrappers; suppressions explained.
- [ ] Tests assert exact selected resource IDs, query args, and queue calls.
- [ ] Property/mutation/regression tests added where appropriate.
- [ ] Logs/metrics never leak secrets or high-cardinality raw input.
- [ ] Findings specify concrete source, sink, reachability, impact, and fix.
- [ ] Limitations/unverified items recorded honestly.
- [ ] Re-reviewed fix and ran matching tests.

## 78. Mapping injection classes to data-flow controls

| Class | Critical data-flow boundary | Control to review |
|---|---|---|
| SQL injection | Untrusted value → SQL source | Driver parameter binding, allowlisted identifiers |
| NoSQL injection | Client JSON object → query operator tree | Typed DTOs, server-owned operators |
| OS command injection | User text → shell command | No shell concat, fixed argv |
| Argument injection | User operand → CLI flag | Option termination/operand grammar |
| LDAP injection | User text → LDAP filter grammar | Filter value builders/escaping |
| XPath injection | User text → XPath expression | Variables, allowlisted expression templates |
| SSTI | User text → template source | Trusted templates, context values |
| XSS/HTML injection | Stored/API text → HTML/JS/CSS parser | Contextual output encoding, safe DOM |
| CRLF/header injection | User metadata → header lines | Structured header serializers/control checks |
| CSV formula injection | User text → spreadsheet formula | Formula-safe export policy |
| SSRF | User URL → outbound connection | Origin/IP/redirect/egress policy |
| Path traversal | User path → filesystem handle | Server-owned IDs, confinement, symlink controls |
| Deserialization/XML/XXE | Untrusted bytes → object/XML expansion | Safe parsers, limits, no external resolution |
| Regex ReDoS | Untrusted string → regex engine | Pattern safety, length/time limits |
| Prompt injection | Untrusted content → tool instructions | Instruction/data separation, action authorization |
| BOLA/IDOR | Client ID → protected resource | Per-resource authz and tenant scoping |

No “pre-sanitize” column solves them all. **Each sink has its own syntax, authority, and resource semantics.**

## 79. Acceptable test scenario set when completing a review

A PR handling untrusted data should be considered reviewable when it provides:

1. Description of sources and potentially affected interpreters.
2. Documented assumptions on parsing/serialization.
3. Code paths for both happy and error/retry/async flows.
4. Runtime schema validation, canonicalization, and authz evidence.
5. Proof values enter queries/commands via appropriate APIs.
6. Proof zero cross-tenant resources appear in test fixtures.
7. Proof protected actions do not run on Deny/Indeterminate.
8. Output encoding tests for HTML/CSV/headers/URLs where applicable.
9. Reviewed storage/cache/logging boundaries.
10. CI regression tests for discovered bugs.
11. Rollback/migration plans if identity/parser semantics changed.
12. Assessment of residual risk and verified limitations.

A quality review does not need to test every byte sequence; it needs **accurate oracles for consequential boundaries**, plus explanations of remaining coverage gaps.

## 80. Summary

**Review data flow** means proving via code paths and tests that low-trust data passes through parsers, validators, authorization, and consumers preserving **its exact approved meaning**, never promoted into unintended syntax or authority.

Six core principles:

1. **Trace from both sources and sinks.** Walk backward from SQL/HTML/CLI/tools and forward from HTTP/DB/queues/external content.
2. **Record every transform and trust boundary.** JSON/URL/Unicode decoding, serializers, caches, and workers can alter representation or deliver data to new parsers.
3. **Separate data from syntax at point of use.** Bind SQL/LDAP/XPath values, use typed NoSQL DSLs, fixed argv, trusted templates, and context-specific output encoding.
4. **Keep authorization tied to real resources.** Verified principals, action/resource/tenant scopes, expiry, and no fail-open on error.
5. **Review indirect paths.** Aliases, closures, async jobs, stored data, retries, exception fallbacks, and cache hits often conceal where data changes meaning.
6. **Prove with consequential oracles.** Exact selected records, executed query shapes, zero privileged side effects, safe DOM, and bounded resource use matter far more than HTTP status codes alone.

A practical workflow:

```text
Identify sources and assets
   → trace transforms/provenance
   → map trust and authorization
   → identify parser/interpreter sinks
   → inspect failure and async paths
   → write positive/negative security oracles
   → fix at the right boundary
   → retain regression tests
```

The ultimate goal is not stamping “sanitized” at every input point, but **ensuring every value stays in its proper role as data, bound to the right resource and right permissions**, even as it crosses multiple services, gets stored, decoded again, or hits an error branch.
