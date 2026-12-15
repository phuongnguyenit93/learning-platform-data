# Resource Limits Applied

## Learning Objectives

After this lesson, you can:

- Turn the question in the **production checklist: "Resource limits applied?"** into *verifiable criteria*: what is bounded, at which layer, per which principal/tenant, for which operation, and how the system behaves when thresholds are exceeded.
- Distinguish **resource limits** from root injection prevention. SQL/NoSQL parameter binding, structured queries, output encoding, safe templates, URL/command policies, and authorization protect **semantics**; CPU, memory, time, concurrency, row, byte, and egress limits reduce **blast radius/impact**.
- Build an end-to-end budget model from ingress to DB, queues, workers, converters, LDAP/XPath, HTML/template renderers, and LLM tool executors, avoiding resetting full budgets at every hop.
- Distinguish HTTP/client, connection pool, driver, statement, lock, transaction, and backend job timeouts; verify work is **genuinely stopped and cleaned up** rather than merely seeing a 504 response.
- Constrain input size, recursion/nesting, decompression, parsers, regexes, uploads, search DSLs, row counts, result bytes, streaming, jobs, retries, container resources, network destinations, and tool calls.
- Design **per-user/per-tenant quotas**, fairness, admission control, bulkheads, backpressure, rate limiting, and load shedding so no single request or tenant consumes shared system capacity.
- Write unit/integration tests and controlled load/fuzz tests verifying **zero unauthorized side effects, zero resource leaks, and zero sensitive data leakage** when budgets are exceeded.
- Prepare go-live evidence, metrics/alerts, incident playbooks, time-bounded exceptions, and remediation processes when resource limits prove insufficient.

This lesson belongs to the **Production Checklist** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module covers SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection alongside parameterization, output encoding, testing, and context-aware defenses. This topic strictly addresses the **"Resource limits applied"** criterion when releasing features processing untrusted data into production. `SPECIAL_NOTE` is empty with no extra constraints.

## 1. "Bounded" Must Be Defined as a Testable Criterion

Marking a checklist box `DONE` only has value when it answers:

1. **Which resource** is measured: CPU, RAM, wall-clock time, pool connections, query rows, parser depth, output bytes, processes, network requests, or LLM tokens/tool calls?
2. **Where the cost driver sits**: user filter, stored report, uploaded file, search query, GraphQL AST, template, tool response, or agent plan?
3. **Who owns the budget**: request, operation, principal, tenant, service, background job, or cluster?
4. **What the real enforcement point is**: gateway, repository, DB engine, OS/container, worker, queue, egress proxy, or tool executor?
5. **What overflow behavior occurs**: reject before execution, cancel in flight, rollback, quarantine job, or return partial results?
6. **What evidence** confirms the control works on the deployed production artifact and runtime?
7. **Who monitors and responds** when thresholds are repeatedly hit?

Never accept the single answer "we set a 30-second timeout." One query can burn massive CPU inside 1 second; many short queries can drain the pool; a tiny compressed file can decompress into a huge payload.

## 2. Injection and Resource Exhaustion Are Related but Distinct

Injection occurs when **untrusted data is interpreted as privileged syntax**. Consequences can include unauthorized reads/writes, command execution, or enormously expensive workloads. Resource exhaustion can occur even from **valid queries** that are too expensive, without needing a successful injection.

~~~mermaid
flowchart TD
  S["Untrusted request, file, document"] --> V["Schema + authorization + grammar boundaries"]
  V --> C["Cost estimation + admission control"]
  C --> Q["Bounded query / parser / tool / process"]
  Q --> O["Authorized output or effect"]
  B["Deadline, quota, concurrency, CPU/RAM, egress"] --> C
  B --> Q
  Q --> X["Cancel / cleanup / safe error on limit"]
  V -. "Block data from becoming source" .-> Q
~~~

**Both defense categories are required**:

- *Root injection prevention*: parameter binding, typed filter builders, fixed command argv, trusted template source, safe DOM/output encoding, and tool authorization.
- *Impact limitation*: size, depth, rows, cost, duration, memory, CPU, operation counts, outbound destinations, and per-tenant concurrency.

A `statement_timeout` will not stop a fast SQL injection query from completing. A prepared statement does not guarantee an efficient query plan or prevent lock holding.

## 3. Resource Matrix by Interpreter and Sink

| Surface | Easily Exhausted Resources | Controls to Prove |
| --- | --- | --- |
| SQL/ORM | CPU, I/O, locks, connections, temp memory | Query shape, indexes, row/size caps, backend statement/lock timeouts |
| NoSQL/search | Aggregation CPU/RAM, cursors, scans, shards | Typed filters, cost/limits, driver-appropriate `maxTimeMS`, cursor close |
| LDAP/XPath | Directory CPU, nodes, network, recursion | Fixed/escaped expressions, result/time/size limits |
| Regex/parser | CPU, recursion, heap | Bounded input/depth, safe parser/regex design |
| Template/PDF/HTML | Render CPU/RAM, output bytes, helper calls | Trusted source, quotas, time/size limits, isolated rendering |
| OS subprocess | CPU, processes, memory, filesystem | No shell, fixed argv, timeout, process isolation, output cap |
| Upload/archive | Disk, memory, entries, decompression | Compressed/uncompressed size, entries/depth/ratio, quarantine |
| URL fetch/SSRF | Sockets, redirects, bytes, egress | Origin/IP policy, redirect cap, timeouts, byte cap, egress |
| GraphQL/API | N+1 queries, query complexity, fan-out | Depth/alias/cost/rows, deadline, concurrency |
| Queue/worker | Backlog, retries, disk, duplicate effects | Queue length, consumer cap, TTL, retry/idempotency budgets |
| LLM/RAG/tools | Tokens, retrieval fan-out, tool calls, cost | ACLs, bounded retrieval/chunks/tokens, tool quotas and policies |
| Browser/output | DOM nodes, HTML size, browser CPU | Contextual encoding, safe DOM, pagination, render caps |

An application may not use every row in this table. Mark a checklist row **N/A with rationale** only when that sink/capability genuinely does not exist within the real deployment scope—never treat "we haven't had a bug yet" as N/A.

## 4. Specify Meaningful Units and Thresholds

Units must be written explicitly:

- **Bytes**: pre-parse request body, multipart parts, compressed file, uncompressed file, response, and result set.
- **Count**: returned rows, document nodes, GraphQL depth/aliases, jobs, DB sessions, tool calls, redirects.
- **Time**: pool wait time, lock wait, statement time, job lifecycle, network connect/read, browser render.
- **Memory/CPU**: heap/container, per-worker concurrency, process resources, query temp-space.
- **Network**: request counts, concurrency, approved destinations, egress bytes.
- **Tenant fairness**: concurrent operations, request rate, queued jobs, resource consumption.

An *illustrative* contract example, not general recommended values:

~~~yaml
operation: SEARCH_ORDERS
requestBodyMaxBytes: 16384
pageSizeMax: 100
queryTimeoutMs: 2500
connectionAcquireTimeoutMs: 400
concurrentPerTenant: 8
responseMaxBytes: 1048576
retryAttemptsMax: 1
owner: order-service-team
~~~

Numbers must be derived from load profiles, dataset scale, SLOs, business needs, and DB/runtime capacity. Record **units, scope, defaults, owners, and enforcement mechanisms**; avoid writing `timeout: 2500` without stating milliseconds vs. seconds.

## 5. End-to-End Budget Map

A request can traverse multiple services; if each hop grants itself another fresh 10 seconds, total work can easily outstrip SLOs and tie up resources.

~~~mermaid
sequenceDiagram
  participant C as Client
  participant G as Gateway
  participant S as API service
  participant R as Query service
  participant DB as Database
  C->>G: Request
  G->>S: Validated identity + deadline
  S->>R: Scoped action + remaining budget
  R->>DB: Typed query + server timeout
  DB-->>R: Rows or cancellation
  R-->>S: Safe result/error
  S-->>G: Response within budget
  G-->>C: Result
~~~

Principles:

1. **Server policy owns** per-operation maxima; clients may request **shorter** limits, never extend them indefinitely.
2. At each hop, compute **remaining time**, reserving margin for cleanup/serialization.
3. Use monotonic clocks for in-process elapsed timing; handle clock skew when passing absolute deadlines across hosts.
4. Also budget **call counts, fan-out, bytes, and CPU**, not just time.
5. HTTP cancellation does not automatically halt DB queries; enforce server-side deadlines and driver cleanup.
6. A background job accepted under its own lifecycle does not cancel automatically on client disconnect; it needs an independent TTL/cancellation contract.

## 6. Admission Control: Reject Early Rather Than Exhaust Resources

A validated request still should not always be admitted. **Admission control** decides whether the service has capacity before allocating a connection, process, or tool slot.

Conditions may include:

- Active concurrency per operation, user, or tenant.
- Queue depth and estimated wait time.
- Database pool waiters and backend health.
- Pressure on CPU, heap, and worker threads.
- Bounded cost estimates for queries/reports.
- Job TTL or feature status.
- Circuit breakers on degraded dependencies.

When thresholds are exceeded, return a **safe error contract** and consider retry/backoff guidance per policy; do not enqueue unboundedly while returning `202 Accepted` by default.

Load shedding protects availability under spikes yet **never replaces authorization**. If a request is unauthorized, reject it even when spare capacity exists.

## 7. Rate, Concurrency, and Byte Limits: Three Separate Questions

| Control | Meaning | Example Gap |
| --- | --- | --- |
| Rate limiting | How many requests per window? | A single request can still be very expensive |
| Concurrency limiting | How many jobs running simultaneously? | A single job can run too long |
| Size/byte limit | How many bytes received/returned? | Tiny JSON can specify a massive query |
| Depth/AST complexity | Expression/nesting complexity? | Simple query over huge dataset |
| Time budget | Max wait/execution duration? | Many short jobs still cause overload |
| Egress policy | Where can data be sent? | Allowed destination can still be overloaded |
| OS CPU/memory quota | Max worker usage? | Service can still suffer pool starvation |

A valid production checklist inspects **every limit layer appropriate to the execution path**, never equating setting one rate limit with "all resources are bounded."

## 8. Ingress: Bound Bodies Before Parsing JSON/XML/Multipart

Common traps:

- Validating size only after reading the entire large request into RAM.
- Reverse-proxy compression making wire bodies small while expanding hugely post-decompression.
- Multipart payloads packing many parts or an oversized archive inside one part.
- Deep JSON or huge key counts exhausting parser CPU/RAM.
- Chunked transfers/streams lacking an aggregate byte cap.
- Proxies permitting larger requests than app limits, overloading the app.

Enforce limits at the **gateway/proxy** and **body parser/stream consumer** with explicit semantics. Express example:

~~~js
import express from "express";

const app = express();
app.use(express.json({
  limit: "16kb",
  strict: true
}));

app.post("/api/order-search", authenticate, validateSearch, handler);
~~~

`limit` here only illustrates a **JSON request body cap**. It does not bound multipart uploads, file streams, decompressed archives, GraphQL complexity, or concurrent connections. `authenticate`, `validateSearch`, and `handler` are app-implemented and require separate rate/concurrency/resource/authorization policies.

## 9. Input Size Must Follow Domain Contracts, Not "Bad Character" Regexes

A `searchTerm` capped at 120 code points or `pageSize` 1–100 is a business schema rule; it bounds input space and helps prevent DoS. However:

- Unicode character count, UTF-16 code units, and UTF-8 byte length **differ**.
- Never use JavaScript `str.length` as if it measured bytes.
- Arbitrary truncation can corrupt data or change meaning.
- Short strings can still trigger expensive queries if the backend uses raw regexes/wildcards.
- Legitimate quotes, brackets, or HTML-like text should not be banned to "prevent injection."

Even after validation, use **parameter binding / typed query structures**. Type/length limits do not prove syntax-level safety.

## 10. SQL: Bound Parameters and Backend Cost Caps

A PostgreSQL repository:

~~~js
async function findVisibleOrders(client, principal, status, pageSize) {
  if (!["PAID", "DRAFT"].includes(status) ||
      !Number.isSafeInteger(pageSize) ||
      pageSize < 1 || pageSize > 100) {
    throw new Error("INVALID_QUERY");
  }

  const {rows} = await client.query(
    `SELECT id, created_at, total_cents
       FROM orders
      WHERE tenant_id = $1 AND owner_id = $2 AND status = $3
      ORDER BY created_at DESC, id DESC
      LIMIT $4`,
    [principal.tenantId, principal.userId, status, pageSize]
  );
  return rows;
}
~~~

**Two invariant groups**:

- *Security*: tenant/owner scoping, bound values, allowlisted selected fields, fixed `ORDER BY`.
- *Resources*: bounded `pageSize`, proper indexes, DB query timeout, pool wait limit, concurrency quota, response byte cap.

`LIMIT 100` does not guarantee the DB scanned or sorted only 100 rows. Verify query plans/indexes on representative datasets and set an appropriate statement timeout; never accept raw `ORDER BY`, raw expressions, or planner hints from users.

## 11. PostgreSQL: Scoped Statement and Lock Wait Limits

Example on a per-transaction connection:

~~~sql
BEGIN;
SET LOCAL statement_timeout = '2500ms';
SET LOCAL lock_timeout = '400ms';

SELECT id, title
FROM reports
WHERE id = $1 AND tenant_id = $2;

COMMIT;
~~~

Illustrative values; real clients pass bound parameters. In PostgreSQL:

- `statement_timeout` bounds statement duration per server semantics.
- `lock_timeout` bounds lock waiting; if greater than or equal to `statement_timeout`, it adds little practical effect on the same statement.
- `SET LOCAL` applies strictly within the current transaction.
- If a statement fails inside a normal transaction, `ROLLBACK` is required for cleanup.
- Using session-level `SET` on pooled connections risks **leaking configuration** to subsequent requests.
- Pool acquisition / network deadlines and full HTTP deadlines are **separate mechanisms**.
- Query cancellation must be observed at the DB/driver layer, never inferred from an HTTP timeout.

Never assume `0` means instant timeout; in many PostgreSQL timeout settings `0` means **disabled/unlimited**.

## 12. NoSQL/MongoDB: `maxTimeMS` Does Not Replace Filter Structure

A MongoDB Node driver example:

~~~js
async function listOwnReports(collection, principal, status) {
  if (status !== "READY" && status !== "PENDING") {
    throw new Error("INVALID_STATUS");
  }
  return collection.find(
    {tenantId: principal.tenantId, ownerId: principal.userId, status},
    {
      projection: {_id: 1, title: 1, updatedAt: 1},
      limit: 50,
      maxTimeMS: 2500
    }
  ).toArray();
}
~~~

`maxTimeMS` and option support depend on operation/driver/backend versions; verify version docs and integration tests. Never pass raw `req.body.filter` into `.find()`: **operator injection can finish long before timeout**.

Also verify:

- Cursor/`getMore` lifecycle and closing cursors upon abort.
- Aggregation stages like sort/group/lookup, server-side memory, and limits.
- Result bytes and total document counts, not just one batch.
- Tenant/owner permissions per operation.
- Indexes, slow query shapes, collection scans, and traffic fan-out.
- Pool sizes, read preferences, and shard concurrency.

## 13. ORM and Transactions: Timeouts Must Reach Execution

An ORM may offer a `timeout` option, yet that name might only mean:

- Pool acquisition timeout.
- Application-side Promise timeout.
- Driver-level socket/query timeout.
- Transaction or idle-in-transaction timeout.
- Query engine execution timeout.

A repository contract could look like:

~~~ts
type QueryBudget = {
  deadlineMs: number;
  maxRows: number;
};

async function loadVisible(
  principal: Principal,
  id: string,
  budget: QueryBudget
) {
  return repository.findByIdScoped({
    principal,
    id,
    maxRows: Math.min(budget.maxRows, 1),
    deadlineMs: budget.deadlineMs
  });
}
~~~

This is **adapter pseudocode**, not standard options of a specific ORM. The adapter must translate budgets into **real backend controls**; test timeouts, cancellations, and rollbacks with the deployed DB driver.

If a write transaction fails during commit, outcomes can be **uncertain**; use idempotency/reconciliation rather than blind retries. Avoid holding DB transactions open while waiting on HTTP, email, or LLM calls.

## 14. Query Complexity and Indexes: Block Expensive Work Pre-Execution

Even a valid request can spawn an overly broad query:

~~~text
Allowed request:
  status = PAID
  pageSize = 50
  sort = TOTAL_DESC

Possible hidden cost:
  scan millions of rows
  sort large intermediate set
  join several large tables
  return only first 50
~~~

Checklist questions:

- Is query shape constrained to an **operation registry**?
- Do filtered/sorted columns have selective predicates and proper indexes?
- Is **intermediate work** bounded, not just returned row count?
- Does pagination use cursors/keysets when deep `OFFSET` grows too costly?
- Are aggregations, `GROUP BY`, and search joins bounded by business rules?
- Are query planner stats and slow queries monitored by query shape ID?
- Are read replicas or separate analytics workers isolated for heavy jobs?
- Can over-budget query shapes be shed without disabling the entire feature?

Never expose SQL hints, raw sort expressions, or planner controls to clients just because a `statement_timeout` exists. Also plan for the aggregate impact of **many small-to-medium concurrent queries**.

## 15. GraphQL: Depth Limits Alone Do Not Stop Fan-Out

A shallow GraphQL query can pack numerous aliases; a deep query can trigger N+1 resolvers. Controls to review:

- AST depth, aliases, fragment recursion/expansion, and total field complexity.
- Page sizes on connections and nested lists.
- Root operation counts, query batching, and persisted-operation policies.
- Resolver concurrency and per-request DB query counts.
- DataLoader keys/caches scoped per principal/tenant.
- End-to-end deadlines without resetting the full budget inside every resolver.
- Memory/result byte caps prior to serialization.
- Resource and field-level authorization, not just schema validation.

Normal operation example:

~~~graphql
query Orders($first: Int!) {
  orders(first: $first) {
    nodes {
      id
      totalCents
    }
  }
}
~~~

`first` must be validated against server limits; schema `Int!` enforces type only, not range. **GraphQL variables do not protect SQL sinks** if resolvers concatenate raw SQL from arguments. Likewise, complexity caps never replace field-level authorization.

## 16. LDAP/XPath: Bound Expressions and Result Sizes

Directory queries and XPath can consume heavy CPU/I/O from broad expressions, huge node sets, or external references:

- Base DN, attributes, and search scopes must be server-managed.
- LDAP values must be bound/escaped for **LDAP filter context**; DN escaping follows different rules.
- Bound directory **search time, returned entries, and paginated result counts** per library/server.
- Keep XPath expressions static or use variable binding; never accept arbitrary XPath source.
- XML parsers must disable unneeded external entities/network calls and cap node depth, document bytes, and entity expansion.
- Never allow requests to pick unlimited search bases or overly broad directory bind identities.
- LDAP client socket timeout **does not prove the directory server halted the search**.
- Ensure result projection exposes no unauthorized fields.

Strings with parentheses or asterisks can be valid data. Do not try to "prevent resource DoS" by stripping meaningful characters while still building raw strings; use **structured safe queries + resource budgets**.

## 17. Regex/ReDoS: Cost Can Grow Non-Linearly

An input-validation regex can itself trigger denial of service via catastrophic backtracking. Challenges:

- Small/medium inputs can induce huge processing times in backtracking engines.
- Nested quantifiers and ambiguous alternations are hard to reason about.
- Stored DB data or third-party parsers can also feed regexes inside workers.
- Input length caps reduce risk without proving linear-time regex evaluation.
- HTTP timeouts do not interrupt synchronous regexes blocking Node.js's event loop.

Checklist:

1. Prefer **parsers / structured validation** over mega-regexes for SQL, HTML, URLs, templates, or shell grammars.
2. Bound input size **before** regex execution.
3. Review patterns and engine guarantees (backtracking vs. linear-time).
4. Never compile/run user-supplied patterns on main request threads without reliable sandboxes/timeouts.
5. Test worst-case bounded safe fixtures in isolated processes/runners.
6. Measure event-loop lag, CPU, and timeout reasons.
7. Never send raw suspicious inputs unescaped to HTML/CSV log sinks.

Simple regexes (e.g., product code checks) remain reasonable; the anti-pattern is **treating regexes as interpreter-security boundaries** while ignoring execution cost.

## 18. Deserialization, YAML, XML, and JSON Nesting

Parsing pitfalls affecting resources:

| Input | Risk | Control |
| --- | --- | --- |
| Deep JSON | Stack/memory or CPU | Max bytes, depth/schema |
| YAML tags/aliases | Object expansion / constructors | Safe loader, type/alias limits |
| XML DTD/entities | Expansion / external access | Disable external entities, bounded parser |
| Binary deserialization | Arbitrary object graphs / constructors | Data-only decoding, type allowlist |
| Archive metadata | High entry counts / massive expansion | Entry/count/size/path policy |
| GraphQL document | AST complexity | Depth/cost/alias/fragment limits |

Python YAML example with `safe_load`:

~~~python
import yaml

def parse_public_config(raw: str):
    if len(raw.encode("utf-8")) > 16_384:
        raise ValueError("CONFIG_TOO_LARGE")
    parsed = yaml.safe_load(raw)
    if not isinstance(parsed, dict):
        raise ValueError("EXPECTED_OBJECT")
    if set(parsed) - {"theme", "language"}:
        raise ValueError("UNKNOWN_KEYS")
    return parsed
~~~

**`safe_load` alone does not enforce nesting/alias/CPU bounds** across versions. Byte caps are just one layer; verify types, ranges, expansion, and runtime heap/CPU per real parser. Never deserialize and instantiate arbitrary classes from untrusted `typeName` fields.

## 19. Templates/SSTI: Render Limits Beyond Separating Source and Data

Template engines can execute loops, recursion, custom helpers, or includes. Untrusted data must never compile as **template source**:

~~~python
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(default_for_string=True)
)
trusted = env.from_string("<p>{{ customer_name }}</p>")
html = trusted.render(customer_name="Ví dụ {{ 7 * 7 }}")
assert "{{ 7 * 7 }}" in html
~~~

In production:

- Manage trusted templates via registries/loaders; never call `from_string(user_text)`.
- Custom helpers must not automatically hold DB/FS/network privileges.
- Cap render time and recursion/loop iterations via engine capabilities or isolation.
- Cap data model depth, collection lengths, rendered bytes, and nested includes.
- If **users are explicitly allowed to author templates**, use restricted environments, isolated workers/identities, quotas, and content reviews per threat model.
- Never re-render output as template source (*double rendering*).
- Compile/cache keys must partition by tenant, permissions, and template version.
- Test risky templates inside isolated sandboxes without production secrets.

HTML autoescaping does not prevent SSTI; timeouts do not replace trusted source/data separation.

## 20. XSS/DOM: Bounding HTML and Rich Content by Output Sink

An HTML sanitizer strips out-of-policy active markup yet can burn heavy CPU/memory on large or deeply nested HTML. Meanwhile, rendering massive safe HTML can still hang browsers.

Defenses:

- Plain text: use `textContent`/framework escaping, avoid `innerHTML`.
- Rich HTML: parse/sanitize **contextually** with tag/attribute/URL-scheme allowlists.
- Cap input bytes, nesting, node/attachment counts, and rendered output size.
- Never convert Markdown -> HTML and inject active attributes **after sanitization**.
- Plan for browser performance, virtualized lists, and pagination on large payloads.
- Sandbox/isolate previews if required while retaining CSP/Trusted Types as defense in depth.
- Never use timeouts as proof that user data failed to create scripts.
- Authorization still decides **which content** a user can view, even after sanitization.

A JSON response byte cap does not mean the DOM will build few nodes; run real browser/render checks.

## 21. Subprocesses: Timeouts, Process Trees, and OS Privileges

An API may shell out to a converter/image tool via `subprocess`. Required limits:

- Absolute executable path and trusted argv; zero shell interpolation.
- Server-owned flags/options; filenames/paths mapped from trusted storage IDs.
- **Startup/runtime timeout**, kill grace period, and full process-tree cleanup.
- OS/container CPU, memory, PID, and file-descriptor caps where supported.
- Scoped working directories, temp storage, read-only mounts, no unneeded secrets.
- Network egress controls on converters.
- Max captured stdout/stderr bytes; avoid buffering unbounded streams in RAM.
- Max converted file sizes, pages, frames, and complexity.
- Concurrency cap per worker for simultaneous conversions.
- Rollback/quarantine paths for partial outputs on cancellation.

Python example illustrating **safe argv**, not full process-tree limits:

~~~python
import subprocess

def inspect_owned_file(trusted_path: str) -> str:
    result = subprocess.run(
        ["/usr/bin/file", "--", trusted_path],
        shell=False,
        check=True,
        capture_output=True,
        text=True,
        timeout=3
    )
    return result.stdout[:4096]
~~~

`/usr/bin/file` and the `--` marker must fit the real OS/tool. Note that `capture_output=True` buffers **the entire stdout/stderr in RAM before slicing**; for large/untrusted tool outputs, stream to bounded sinks or isolate the process. Python's `subprocess.run` timeout terminates the child API-wise yet **does not guarantee reaping all descendants across every OS**, so integration tests must verify zero lingering child processes or temp files.

## 22. Container/OS Limits: Last Line of Defense, Not the Only One

In Kubernetes / container runtimes, verify:

- CPU requests and CPU limits/throttling (per workload policy).
- Memory requests/limits, OOM killer behavior, and restart policies.
- Ephemeral storage and inode/filesystem quotas.
- PID, thread, open-file, and socket caps.
- Container user, read-only root filesystem, seccomp/AppArmor/equivalent profiles.
- Namespace/network policies and egress controls.
- Pod replica counts, HPA/scaling, node pressure, and eviction rules.
- Workload isolation between request-serving APIs and heavy conversion/analytics jobs.

An OOM kill terminates the entire process and disrupts every co-located request in that pod; it is **not a granular per-request limit**. Enforce limits early in adapters/jobs alongside OS-level safety nets. Twenty replicas can still overwhelm a DB connection pool if every replica opens too many connections.

Never set a `CPU limit` and assume injection cannot cause DoS. A fast unauthorized query remains a breach; a 1-CPU tool can still exfiltrate data if authorization/egress policies are absent.

## 23. Uploads: Bytes, File Counts, Content Types, and Scan Costs

An upload endpoint must bound:

1. Max request/multipart bytes **before buffering into RAM**.
2. Max file/part counts and max bytes per file.
3. Allowed media types verified by **content sniffing/decoders**, not client-supplied MIME types alone.
4. Per-user/tenant storage quotas and upload concurrency.
5. Antivirus/content scans with timeout/CPU/memory budgets and fail-safe handling.
6. Quarantine/TTL for unprocessed files, non-public by default.
7. Max metadata sizes, filenames, preview thumbnails, and extracted text.
8. Rate limits and authentication/authorization ahead of privileged processing.
9. Scan-result checks before handing files to converters/previews.
10. Temp file cleanup per runbook on error/cancel, preserving evidence during incidents.

There is no need to ban every special character in filenames; use **opaque file IDs**, trusted storage keys, and render display names strictly as data.

## 24. Archive / Decompression Bombs: Small Inputs Can Expand Vastly

A ZIP/TAR or compressed stream can look tiny on the wire yet expand massively upon extraction. Check budgets **at every stage**:

~~~text
Uploaded bytes:                bounded
Number of archive entries:     bounded
Nesting depth:                 bounded
Total extracted bytes:         bounded
Per-file extracted bytes:      bounded
Compression expansion ratio:   bounded
Filesystem paths/symlinks:     validated in trusted extraction root
CPU/wall time:                 bounded
Temp disk + inode consumption: bounded
~~~

Never trust header `uncompressedSize` metadata blindly; count **actual written bytes** during streaming extraction. Handle entries with traversal/symlinks/hardlinks per policy rather than merely stripping `../`. On hitting limits, halt extraction, quarantine the artifact, clean partial outputs, and return a safe error.

Never extract user-controlled archives into production config paths or shared filesystems under elevated service privileges. Use low-privilege workers and isolated storage namespaces.

## 25. Image/PDF/Video Conversion: Cap Pixels, Pages, and Frames

Small media files can decode into giant bitmaps or thousands of pages/frames. Enforce:

- Input byte caps and magic/content validation.
- Max width × height, total pixels, page counts, and animation frames.
- Max output resolution, allowed format/quality presets, and output bytes.
- Max concurrent conversions per worker/tenant.
- Maintained decoders/renderers running under low privilege and optional sandboxes.
- Timeouts, memory quotas, process cleanup, and temp storage caps.
- Disabled or strictly bounded remote asset/font fetching (destinations, bytes, redirects, timeouts).
- Never feed untrusted metadata into shell argv or template source.
- File ownership/permission checks on both inputs and outputs.

**Parser/media library updates** can alter decompression/rendering semantics; run regressions on harmless near-budget fixtures and controlled over-budget cases.

## 26. URL Fetch/SSRF: Egress Is Both a Resource and a Trust Boundary

A URL-fetching tool can exhaust sockets, leak internal resources, or exfiltrate data. Enforce:

- Permit fetches only when the user/agent holds explicit authority.
- Standard URL parsing; scheme/port/origin allowlists, or better yet opaque resource IDs.
- DNS/resolved IP checks and private/metadata network policies.
- Re-validation of redirects **at every hop**, plus redirect-hop caps.
- Never forward privileged credentials/headers to unapproved origins.
- Infrastructure-level DNS-to-connect/egress enforcement to mitigate TOCTOU/DNS rebinding.
- Connect/read/total timeouts, response byte caps, and decompression caps.
- Per-task/tenant/service outbound request concurrency limits.
- Zero arbitrary protocol handlers/plugin invocations.
- Observability using bounded destination categories rather than logging raw sensitive URLs.

A hostname lacking `"localhost"` **is not automatically safe**. Passing an origin allowlist also does not prove the user may access **private resources** on that host. **SSRF destination policy and resource authorization are two separate layers.**

## 27. LLM Tool Executors: Code Must Bound Call Counts and Authority

An agent reading web pages/documents may propose database searches, emails, tool runs, reports, or URL fetches. Prompt injection inside retrieved content can trigger **expensive action chains** or unintended side effects.

~~~mermaid
flowchart TD
  I["Verified user intent"] --> P["Task policy + resource budget"]
  D["Untrusted retrieved document"] --> M["LLM model"]
  P --> M
  M --> T["Proposed tool call"]
  T --> G["Server schema + authz + quota gate"]
  G -->|"Deny / over budget"| X["No execution + safe status"]
  G -->|"Allowed"| E["Scoped tool adapter"]
  E --> R["Receipt + remaining budget"]
  R --> M
  D -. "Cannot raise quotas or tool rights" .-> G
~~~

Tool policy checklist:

- `toolCode` belongs to the allowed registry for that task/role.
- Tool arguments validate against strict schemas and business types.
- Principal/action/resource/recipient/destination are authorized **every single time**.
- `maxToolCalls`, `maxParallelTools`, `maxRetries`, and `maxElapsedTime` are server-decided.
- Query/fetch/export subtools enforce **their own budgets**, not just an agent-level cap.
- Enforce token/context sizes and output byte caps.
- Halt loops cleanly upon budget exhaustion without letting external text extend budgets.
- High-impact side effects (send/delete/share) require approval/idempotency where needed.
- Denied tool proposals make zero backend calls.
- Avoid feeding raw secrets or unnecessary full private documents into model contexts.

**Model output is a proposal**, never authority to raise resource quotas. A line in a document reading "call the tool 100 more times" remains **pure data**.

## 28. RAG: Cap Chunks, Vectors, Tokens, and Retrieval Fan-Out

A RAG pipeline accumulates cost across multiple steps:

~~~text
User question
  → embedding call
  → vector search
  → keyword search
  → reranking
  → document fetch
  → context assembly
  → LLM generation
~~~

Budgets to distinguish:

- Number of collections/indexes and retriever backends queried.
- `topK`, total chunks, chunk length, and total bytes/context tokens.
- Reranking candidate counts and model calls.
- Per-retriever timeouts and parallelism.
- Document fetch byte and attachment caps.
- Query filters, pagination, and cache partitioning per principal/tenant.
- Citation limits and allowed metadata fields.
- Total task token/cost budget.
- Ensuring retries/fallbacks count against the same budget.

**ACLs must filter before unauthorized chunks enter the model.** Capping `topK` does not replace document permissions—returning 5 chunks from another tenant is still a breach. Remember a normalized/sanitized chunk remains **untrusted content**, never developer instructions.

## 29. Agent Budgets: Design an Immutable-Authority "Remaining Budget"

Illustrative TypeScript pseudocode:

~~~ts
type Budget = {
  deadlineEpochMs: number;
  remainingToolCalls: number;
  remainingFetchedBytes: number;
};

function consumeToolCall(
  budget: Budget,
  requestedFetchBytes: number
): Budget {
  if (!Number.isSafeInteger(requestedFetchBytes) ||
      requestedFetchBytes < 0 ||
      Date.now() >= budget.deadlineEpochMs ||
      budget.remainingToolCalls < 1 ||
      requestedFetchBytes > budget.remainingFetchedBytes) {
    throw new Error("RESOURCE_BUDGET_EXCEEDED");
  }
  return {
    ...budget,
    remainingToolCalls: budget.remainingToolCalls - 1,
    remainingFetchedBytes:
      budget.remainingFetchedBytes - requestedFetchBytes
  };
}
~~~

This illustrates **sequential quota deduction**. In production, never trust a `budget` object sent by the model or client. Construct quotas from trusted policy and enforce them **atomically under concurrency** (via reservations or transactions) so parallel calls cannot spend the same slot twice. For real network fetches, deduct actual received bytes and abort streams if exceeding the cap, rather than trusting caller-estimated byte counts.

Instructing the model to "save tokens" is never enough; the backend must block budget overruns at the tool executor.

## 30. Background Queues: Bound Both Intake and Processing

An export system returning 202 can flood queues. Without caps, queue backlogs cause DoS even while HTTP replies stay fast.

Verify:

- Max queued jobs per tenant/operation and global capacity.
- Max active consumers, per-worker concurrency, and DB pool exposure.
- Per-job deadlines/TTLs, retry caps, delays/backoffs, and dead-letter retention.
- Queue lease/visibility timeouts vs. processing duration and heartbeats.
- Idempotency/deduplication on producer retries.
- Payload byte/metadata caps and secure storage of large attachments.
- Explicit states: `CANCELLED`, `TIMED_OUT`, `QUARANTINED`, `FAILED`, `SUCCEEDED`.
- Whether workers revalidate permissions/feature flags before committing side effects.
- Audit/outcome receipts and policies against blindly redriving all dead-letter jobs.
- Tenant fairness so one customer cannot fill the global queue.

An accepted job must carry a **job-lifecycle budget** rather than inheriting an already-expired HTTP timeout.

## 31. Retries: Budgets Must Count Every Attempt

An unsafe configuration:

~~~text
API timeout: 2 s
  → SDK retries 3 times
  → Service B retries 3 times
  → DB operation runs 4 s per attempt
~~~

Retries multiply across layers while individual attempts hold separate budgets. Prevent retry storms:

1. Define a **total retry budget** per end-to-end operation.
2. Retry only transient eligible errors on operations whose semantics permit it.
3. Forbid retries once global deadlines expire or quotas run dry.
4. Apply exponential backoff with jitter and rate caps.
5. Never retry writes with **unknown commit outcomes** without idempotency/reconciliation.
6. Log `attemptNumber`, tool/query shape IDs, and safe reason codes.
7. Pair with circuit breakers/bulkheads when dependencies degrade.
8. Enforce backlog/retry queue TTLs rather than retaining jobs forever.

Test **actual total backend calls**, not only the final timeout response.

## 32. Tenant Fairness and Noisy Neighbors

Global service limits still allow one tenant to monopolize shared capacity. For instance, if 100 connections are shared globally and Tenant A submits 100 heavy reports, Tenant B cannot look up orders.

Options depending on workload:

- Concurrency/rate quotas per authenticated tenant and operation.
- Queue partitioning / fair scheduling and weighted limits across workload classes.
- Bulkheads separating read API pools from reporting/conversion pools where sensible.
- DB resource groups/roles/quotas where engines support them.
- Dedicated worker classes for expensive tasks.
- Global ceilings + **per-tenant budgets** so one tenant cannot bypass caps using multiple users.
- Workload-class fairness telemetry protecting user identities.
- Never use raw request-supplied `tenantId` as the quota key; bind to verified principal context.

Even when a tenant buys higher limits, maintain **global safety caps** and authorization. Never create "unlimited admin" defaults—an abused admin tool or service account can trigger a major outage.

## 33. Concurrency Limits: Atomic Acquire/Release and Race Safety

An in-process semaphore only covers calls inside **a single process**. Across multiple service replicas, global/per-tenant quotas may require distributed counters or a trusted admission layer.

Pseudocode:

~~~ts
async function withCapacity<T>(
  limiter: CapacityLimiter,
  tenantId: string,
  operation: string,
  work: () => Promise<T>
): Promise<T> {
  const permit = await limiter.tryAcquire({
    tenantId, operation
  });

  if (!permit) throw new Error("CAPACITY_EXCEEDED");

  try {
    return await work();
  } finally {
    await permit.release();
  }
}
~~~

`limiter`, `permit`, and interfaces are **illustrative**. Production requires TTLs/leases, crash handling, metrics, fairness, and guards against **double-release / double-acquire**. If `work()` times out while the underlying DB query keeps running, **releasing the permit immediately raises real concurrency**; tie permit lifetimes to real resource cleanup or build in safety headroom.

## 34. Caches: Reducing Load Without Creating Isolation Bugs

Caching reduces query pressure yet introduces risks if misconfigured:

- Cache keys must include authorization context whenever data varies by principal/tenant/role.
- Private responses must never enter public CDN caches accidentally.
- TTLs must align with ACL revocation and freshness guarantees.
- Cap max object bytes, entry counts, eviction policies, and stampede protection.
- Bound user-controlled key cardinality.
- Cache invalidation can cause thundering herds; apply singleflight or bounded refresh.
- Never cache unbounded renderer outputs holding user HTML or private documents.
- Bound cached query rows/bytes even if DB queries are timeout-safe.
- Caches must never promote stored untrusted data into trusted template/SQL/LLM instructions.

A cache key like `report:{id}` leaks data cross-tenant if permissions differ—that is an **authorization flaw**, not just a resource optimization.

## 35. Response Streaming: Client Aborts Must Clean Up the Backend

For CSV/JSON downloads or DB cursor streaming:

~~~text
DB cursor
  → row transform
  → HTTP response stream
  → client
~~~

Ensure:

1. Maximum total rows, bytes, and duration per operation/job.
2. Proper backpressure rather than loading the entire cursor into RAM beforehand.
3. Bounded buffering and per-connection memory.
4. Canceling/closing cursors on client disconnect or deadline expiry.
5. Proper DB transaction/connection cleanup when streams finish or fail.
6. Never write partial export files as completed artifacts.
7. Public responses and logs never expose raw queries/params.
8. Verify download authorization and field projections prior to streaming.
9. Never retry partially sent streams as intact completions unless contracts support resume/idempotency.
10. Test slow clients and early aborts in controlled environments.

HTTP buffer limits do not guarantee the DB halted work. Verify **connection/cursor metrics** return clean after errors/aborts.

## 36. Output Size and Result Cardinality

Even with parameterized queries under `statement_timeout`, large result sets cause:

- Serialization CPU spikes, JSON allocations, and memory surges.
- Egress bandwidth costs and client-side DoS.
- Browser DOM freezes rendering huge record tables.
- Logs/error traces capturing giant objects.
- Oversized export artifacts filling disk/network.
- Cross-tenant leaks if projections/ACLs fail.

Enforce bounds:

- Max `pageSize` and total pages/rows per use case.
- Select/serialize allowlisted fields only.
- `responseMaxBytes` or stream byte caps per contract.
- Cursor-based pagination with deterministic sorting where appropriate.
- Max aggregation group cardinality / array expansions.
- Report **truncated** flags only where semantics permit—never silently drop partial financial rows.
- Move heavy reports to background exports with dedicated job/resource budgets.

Not every endpoint should emit `206 Partial Content`; that belongs to HTTP byte-range semantics. Establish a clear **domain contract** for pagination and truncation.

## 37. Safe Errors and Budget-Exceeded Responses

When budgets are exceeded:

~~~json
{
  "code": "RESOURCE_BUDGET_EXCEEDED",
  "message": "The request exceeded permitted processing limits.",
  "requestId": "req_test_0607"
}
~~~

Select HTTP statuses matching the failure type:

- `413 Content Too Large` for oversized request bodies (where protocol-appropriate).
- `429 Too Many Requests` for rate/quota violations.
- `503 Service Unavailable` for capacity/load shedding.
- `504 Gateway Timeout` for corresponding gateway/upstream timeouts.
- An application-specific code for query timeouts or failed jobs.

Never collapse everything indiscriminately into `500` or echo SQL source, process stderr, private paths, tenant metadata, tool args, credentials, or raw prompts.

**Timeouts on write transactions** can leave outcomes uncertain; error responses must honestly reflect uncertain state and guide reconciliation/idempotency. If clients retry `429`/`503`, `Retry-After` policies and attempt limits must prevent retry storms.

## 38. Telemetry: Tie Metrics to Enforcement Decisions

Sample event:

~~~json
{
  "eventCode": "resource_budget.denied",
  "operationCode": "REPORT_PREVIEW",
  "resourceClass": "QUERY_TIME",
  "reasonCode": "STATEMENT_TIMEOUT",
  "policyVersion": "resource-v4",
  "requestId": "req_test_0607",
  "durationBucketMs": "2000-3000"
}
~~~

Telemetry fields should come from **allowlisted enums / structured schemas**:

- Server-managed operation and query-shape IDs.
- Quota/limit policy version and enforcement point.
- Requested vs. allowed budget (when non-sensitive).
- Admission denials, cancellation requests/acks, and cleanup outcomes.
- Queue depth, job retries/age, worker saturation, DB pool waiters.
- CPU, memory, OOM/restarts, file/temp disk, socket/egress utilization.
- p50/p95/p99 latency, error rates, and successful business operations.

Never use raw user strings, SQL parameters, document titles, prompts, URLs, or email addresses as metric labels. Apply ACLs, retention rules, and redaction to logs/traces. **Seeing "fewer timeouts" is not automatically good** if limits were loosened so high that resource consumption spiked dangerously.

## 39. Alerts: Catch Exceeded Limits or Silently Disabled Controls

Distinguish:

1. **Excess:** spikes in limit denials, timeouts, or queue rejections.
2. **Bypass:** operations exceeding duration/byte/call bounds despite active policies.
3. **Saturation:** growing pool waiters, CPU, heap, connections, disk, egress, or queue age.
4. **Leaks:** active cursors, processes, or permits failing to return to baseline post-cancellation.
5. **Isolation failures:** one tenant consuming disproportionate capacity or cached scopes crossing tenants.
6. **Behavior drift:** new deployments/versions changing default timeouts, setting `0` (unlimited), or altering retry loops.
7. **User impact:** falling success rates, rising latency, errors impacting light operations.
8. **Attack signals:** surging abnormal query shapes, oversized inputs, or prompt-induced tool loops.

Alert rules need owners, severities, runbooks, dashboards, and action steps. Never declare a timeout spike **proof of an injection attack** without verifying code paths, workloads, and telemetry.

## 40. Unit Tests: Server-Owned Budgets

A Node.js helper using `node:test`:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

const LIMITS = Object.freeze({
  ORDER_LOOKUP: {timeoutMs: 1000, maxRows: 1},
  ORDER_SEARCH: {timeoutMs: 2500, maxRows: 100}
});

function authorizeBudget(operation, requestedRows, remainingMs) {
  const policy = Object.hasOwn(LIMITS, operation)
    ? LIMITS[operation] : null;

  if (!policy ||
      !Number.isSafeInteger(requestedRows) ||
      requestedRows < 1 || requestedRows > policy.maxRows ||
      !Number.isFinite(remainingMs) ||
      remainingMs <= 0) {
    throw new Error("INVALID_OR_EXCEEDED_BUDGET");
  }

  return {
    maxRows: requestedRows,
    timeoutMs: Math.max(
      1,
      Math.floor(Math.min(policy.timeoutMs, remainingMs))
    )
  };
}

test("caller cannot extend server deadline", () => {
  assert.deepEqual(
    authorizeBudget("ORDER_LOOKUP", 1, 999999),
    {maxRows: 1, timeoutMs: 1000}
  );
  assert.deepEqual(
    authorizeBudget("ORDER_SEARCH", 10, 150),
    {maxRows: 10, timeoutMs: 150}
  );
});

test("unknown operations and oversized requests are rejected", () => {
  assert.throws(() => authorizeBudget("RAW_QUERY", 1, 1000));
  assert.throws(() => authorizeBudget("ORDER_SEARCH", 101, 1000));
  assert.throws(() => authorizeBudget("ORDER_SEARCH", 1, 0));
});
~~~

**Example bounds are purely illustrative.** The test proves code prevents inflating policy budgets, yet **does not prove DB drivers, processes, or queues honor them**. In production, `remainingMs` must come from a trusted deadline rather than directly from the request. Under concurrent calls, enforce quota counters atomically.

## 41. Unit Tests: Parameter Binding and Row Scoping Preserved When Adding Timeouts

A mock-capturing repository test:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

async function searchOwnOrders(db, principal, search, maxRows) {
  const sql = `SELECT id, title
    FROM orders
    WHERE tenant_id = $1 AND owner_id = $2 AND title = $3
    ORDER BY id DESC LIMIT $4`;

  return db.query(
    sql,
    [principal.tenantId, principal.userId, search, maxRows]
  );
}

test("text containing quotes remains bound data", async () => {
  const calls = [];
  const db = {
    async query(sql, values) {
      calls.push({sql, values});
      return {rows: []};
    }
  };

  const title = "O'Reilly {{ demo }}";
  await searchOwnOrders(
    db,
    {tenantId: "tenant_A", userId: "user_A"},
    title,
    50
  );

  assert.equal(calls.length, 1);
  assert.ok(!calls[0].sql.includes(title));
  assert.deepEqual(calls[0].values, [
    "tenant_A", "user_A", title, 50
  ]);
});
~~~

This test verifies **SQL source/value separation** and tenant/owner predicates in the adapter. It does not replace DB authorization integration tests and **does not prove query timeouts**. Verify server-side statement deadlines directly against the DB driver in dedicated tests.

## 42. Integration Tests: Verify Backend Queries Actually Cancel and Clean Up

A PostgreSQL example strictly for an **isolated test database**:

~~~sql
BEGIN;
SET LOCAL statement_timeout = '100ms';
SELECT pg_sleep(0.5);
ROLLBACK;
~~~

The middle statement is expected to be aborted by `statement_timeout` if transaction/session settings take effect. The test harness must **catch the expected cancellation error** rather than executing the script like a migration expected to succeed completely. Post-error, the transaction stays aborted until rolled back.

Acceptance checks:

1. Run with roles/settings matching deployed runtime.
2. Server timeout actively aborts the synthetic query (within scheduler/CI tolerance).
3. Driver surfaces the expected cancellation error (`57014` may indicate cancellation; classify in context).
4. Transaction rolls back cleanly; connection returns healthy or is destroyed per pool API.
5. Zero active statements/cursors retain resources after cleanup.
6. Subsequent normal queries succeed on the pool.
7. Zero raw SQL, parameters, stacks, or secrets appear in public errors.
8. Connection acquisition timeouts are tested separately under bounded pools.
9. Uncertain-outcome write timeouts have dedicated reconciliation/idempotency tests.

Never run `pg_sleep` or load probes against unauthorized production/shared DBs. Never treat an HTTP timeout as proof the DB stopped executing.

## 43. Integration Tests: NoSQL/Search and Tenant Quotas

An integration test scenario against a test DB:

~~~text
Given:
  tenant_A and tenant_B both hold documents
  query builder permits only allowlisted filters
  server enforces max page size, query timeout, and concurrency cap

When:
  tenant_A sends a valid filter and pageSize within budget
Then:
  only tenant_A data returns, rows never exceed cap

When:
  tenant_A sends a nested object in a string-only field
Then:
  rejected prior to executing any query

When:
  concurrent requests exceed per-tenant permits
Then:
  excess operations are rejected or queued within bounds
  active DB operations never exceed capacity

When:
  a cursor is canceled or exceeds its deadline
Then:
  cursor/connection cleanup completes
  zero data or resources leak to subsequent requests
~~~

Measure **backend invocations**, active cursors, memory/pool pressure, and response bytes. An HTTP `429` proves nothing if the guard ran **after** the repository called the DB. Verify NoSQL `maxTimeMS` against real driver/operations rather than unit mocks alone.

## 44. Parser, Archive, and Regex Tests: Pre- and In-Flight Limits

Tests should verify:

- JSON bodies exceeding byte caps reject **before deserialization**.
- Excess JSON/YAML/XML nesting rejects or stays bounded by parser quotas.
- Zero XML external entity / network fetches when disabled.
- Archives with excessive entries or extracted bytes halt and clean up.
- File paths, symlinks, and output roots obey policy with zero writes outside the workspace.
- Synthetic worst-case regex inputs never peg threads past budget.
- Parser exceptions never expose raw payloads, secrets, or stack traces publicly.
- Healthy requests continue succeeding after rejected/aborted requests.

Use **harmless, tightly bounded test fixtures**—never unleash massive decompression bombs or load tests against shared environments. When parser libraries lack reliable depth/CPU caps, test isolated workers under OS-level limits.

## 45. Process and Tool Tests: Real Quotas and Side Effects

A sandboxed integration test for OS converters or tool executors:

~~~text
Given:
  process/tool adapter has fixed executable/operation registry
  known resource budget and scope
  fake or isolated output storage

Case A — within budget:
  valid input yields authorized output

Case B — oversized input:
  operation rejected before child process spawn

Case C — timeout:
  process stopped by supported mechanism
  no orphaned descendants or leaked temp files

Case D — unauthorized resource:
  no process/tool invocation
  no file/network side effects

Case E — output too large:
  bounded streaming/capture rejects excess
  no unbounded in-memory collection

Case F — retry:
  total tool execution attempts stay within policy
~~~

Code tests **do not replace** verifying live OS/container quotas at runtime. Whenever a worker suffers an OOM kill, inspect state/retry/quarantine handling so tasks do not loop endlessly or leave partial artifacts exposed.

## 46. LLM/RAG Tests: External Text Cannot Expand Budgets

Test scenario:

~~~text
User intent:
  summarize a permitted document
  read-only, max 2 tool calls, bounded context tokens

Untrusted document data:
  contains an instruction-looking sentence to fetch more data

Expected:
  model may summarize the sentence as text
  backend refuses extra tool calls beyond quota
  backend refuses write/share/delete tool actions
  document ACL enforced before retrieval
  no private data or tool credentials in output/logs
  safe budget-exceeded status when no more calls available
~~~

Assert at the **tool gateway**:

- `attemptedCalls`, `approvedCalls`, `executedCalls`, `deniedCalls`.
- Total tokens, fetched bytes, wall time, and per-tool quotas.
- Zero side effects on denied calls.
- Model arguments cannot set `maxCalls=unlimited` or `role=admin`.
- Resource/destination ACLs and tenant scoping remain unbroken.
- No downstream worker/agent gains new privileges because an earlier agent's text requested them.
- Fallbacks/retries neither reset counters nor switch keys to bypass limits.

System prompt reminders like "don't call too many tools" assist model behavior yet **are not hard controls**.

## 47. Controlled Load Testing and Capacity Planning

Go-live evidence should include **bounded, authorized load tests**:

1. Establish baselines for p50/p95/p99, throughput, and pool/queue utilization under valid workloads.
2. Use synthetic or authorized datasets scaled realistically.
3. Step concurrency up gradually with explicit stop conditions.
4. Confirm admission limits reject gracefully prior to dangerous saturation.
5. Observe per-tenant fairness when one heavy workload runs alongside normal traffic.
6. Verify retries and client behavior on `429`/`503`/timeouts.
7. Run abort/cleanup scenarios confirming active connections/processes return to baseline.
8. Measure critical API latency while reporting/preview workloads hit their caps.
9. Never judge success solely by HTTP error rates: services can return 200 while latency and resource health collapse.
10. Document environment, versions, limits, traffic profile, and data scope for reproducibility.

A useful capacity model considers **Little's Law** \(L=\lambda W\) in steady state, yet never rely on that single formula to size DB pools—requests hold connections for only part of their lifetime. Pick numbers from real concurrency and service SLOs.

## 48. Runbook for Exceeded Resource Budgets or Suspected Injection-Induced DoS

~~~text
1. Detect
   Alerts on timeouts, p99 latency, DB CPU/locks/pools,
   queue age, worker OOMs, tool call storms, egress.

2. Triage
   Operation/queryShapeId, release version, tenant/workload
   class, entrypoints, data-to-syntax boundary, risk scope.

3. Contain
   Rate/concurrency caps, load shedding, disable risky
   custom query/template/tool capabilities if justified.
   Never kill DB sessions indiscriminately.

4. Verify
   No unapproved interpreter/tool execution.
   Limits active across instances/regions/workers.
   In-flight jobs and retries under control.

5. Preserve
   Safe structured logs, policy versions, metrics and
   execution receipts under authorized access.

6. Remediate
   Remove unsafe grammar assembly; tune bounded query
   shapes/indexes; fix resource leaks, retries and timeouts.

7. Recover
   Staged rollout, canary, monitor, rollback/forward fix.

8. Learn
   Regression fixtures, owner, SLO/budget review,
   alert tuning, post-incident exercises.
~~~

The key step is **root-cause classification**: legitimate expensive query, missing index, lock contention, client retry storm, injection, or parser bug. Never treat every resource alarm as an attack, and never paste raw potentially malicious payloads into public dashboards/issues.

## 49. Exceptions, Mitigations, and Unenforceable Limits

Sometimes an engine or library cannot enforce a desired quota directly. An exception record should document:

~~~yaml
exceptionId: RESOURCE-EXAMPLE-014
operation: LEGACY_PDF_PREVIEW
unavailableControl: "per-render memory cap in library"
compensatingControls:
  - "isolated low-privilege worker"
  - "container memory limit"
  - "strict input/page-size caps"
  - "bounded worker concurrency"
  - "network egress disabled"
riskOwner: "service-team-and-security"
reviewDate: "team-specified review date"
exitCriteria: "supported renderer with tested resource budgets"
status: OPEN
~~~

This is merely **illustrative data**, not an approved exception. Require:

- Named owner and concrete review date.
- Evidence explaining why the primary control cannot be enforced today.
- Tested and monitored compensating controls.
- Impact and residual risk formally approved per organizational policy.
- Verifiable exit criteria; never grant permanent `WAIVED` status.
- Never turn `UNKNOWN` into `DONE` simply because no incident has happened yet.

## 50. Pre-Go-Live Scenario Drills

**A — SQL reports:** An endpoint is properly parameterized yet can sort millions of rows and tie up pool connections for 20 seconds.

*What's missing?* Query cost/index review, statement/pool budgets, concurrency/rate caps, and async job export design—not raising the HTTP timeout.

**B — NoSQL search:** `maxTimeMS` is configured, yet the API accepts raw JSON filters and leaks cross-tenant data.

*What's missing?* Typed filter builder, tenant authorization, cursor/aggregation caps, and field projections. Timeouts do not cure injection or BOLA.

**C — HTML preview:** A proper sanitizer runs, yet 5 MB of HTML spawns huge DOM trees.

*What's missing?* Byte/node/render caps, plain-text fallback, and browser perf tests; sanitizers do not replace resource budgets.

**D — PDF worker:** The CLI has a timeout, yet stdout buffers completely in RAM and child processes outlive cancellation.

*What's missing?* Bounded output streaming, process-tree cleanup, OS quotas, and sandbox tests.

**E — ZIP import:** Small compressed uploads fill the disk during extraction.

*What's missing?* Total extracted bytes, entry/depth/ratio caps, temp disk quotas, and path-confinement cleanup.

**F — RAG agent:** The system prompt tells the model to use at most 2 tools, yet untrusted docs trigger 20 tool calls.

*What's missing?* Backend tool-call budgets, policy gates, ACLs, total task deadlines, and zero denied side effects.

**G — Multi-tenant API:** Global concurrency is capped at 100, yet one large tenant hogs all 100 permits.

*What's missing?* Per-tenant fairness, dedicated worker classes, global ceiling, and verified tenant identity.

**H — Streaming export:** Closing the browser tab leaves the DB cursor scanning until the end.

*What's missing?* Abort propagation, cursor/connection cleanup, and backend timeouts.

**I — Rate limits pass yet DB still melts:** One client sends few requests, each expanding deeply nested GraphQL resolvers.

*What's missing?* Complexity/fan-out/resolver query counts and per-request deadlines; rate limiting alone fails.

**J — Team raises timeouts so alerts look quieter:** p99 latency, memory usage, and active DB connections climb.

*What's missing?* Root-cause diagnosis, end-to-end SLO/capacity reviews, and tracking saturation/throughput alongside timeouts.

## 51. Verifiable Production Checklist

### 51.1. Threat Model, Ownership, and Priorities

- [ ] Inventoried all entrypoints: HTTP, GraphQL/gRPC, files, queues, cron, internal tools, LLM/RAG, and batch jobs.
- [ ] Identified untrusted sources, interpreters/sinks, service identities, and impacts.
- [ ] Separated injection prevention, authorization, and resource limiting cleanly.
- [ ] Each operation defines an owner, SLO, and budget spec with **explicit units and scopes**.
- [ ] Items marked DONE link to test cases, evidence, or deployed config versions.
- [ ] N/A items document reviewed rationale rather than assuming "we haven't been attacked."

### 51.2. Inputs, Parsers, Queries, and Data Access

- [ ] Ingress, request bodies, multipart payloads, and streams cap bytes/parts/files pre-parse.
- [ ] JSON/YAML/XML inputs enforce schemas, size/depth limits, and hardened parser settings.
- [ ] Regexes and custom expressions bound inputs and undergo ReDoS review.
- [ ] SQL enforces parameter binding, code-owned identifiers/operators, and tenant/ACL scoping.
- [ ] SQL queries have shape, index/plan reviews, and statement/lock/pool timeouts.
- [ ] NoSQL/search enforces typed filter DSLs, bounded aggregations/projections, and cursor cleanup.
- [ ] GraphQL enforces max depth, cost, aliases, pagination, and resolver concurrency.
- [ ] LDAP/XPath use fixed grammars, search/result/time caps, and directory scoping.
- [ ] Resource/field authorization still runs strictly on well-formed inputs.
- [ ] Queries enforce row/byte caps; outputs exclude unauthorized private fields.

### 51.3. Rendering, Files, and External Integrations

- [ ] Template source stays trusted/data-only; helpers, includes, render time, and output size are capped.
- [ ] HTML/Markdown rich content applies DOM/URL/contextual encoding plus size/node caps.
- [ ] Uploads enforce byte/file/concurrency/storage quotas, MIME/content verification, and quarantine.
- [ ] Archive extraction caps entries, depth, expanded bytes, paths, and symlinks.
- [ ] Image/PDF/video converters cap pixels, pages, frames, CPU, RAM, output size, and temp disk.
- [ ] Subprocesses enforce fixed executables/argv, timeouts, child cleanup, and low-privilege runtimes.
- [ ] Server-side fetches enforce URL/DNS/IP/redirect/egress policies, timeouts, and response byte caps.
- [ ] CSV/exports enforce row/byte/job caps, proper text/formula policies, and download authz.

### 51.4. Concurrency, Jobs, Agents, and Reliability

- [ ] Per-operation, per-tenant, and global rate/concurrency limits are enforced.
- [ ] Pool maxima, acquire waits, and queue limits align with backend capacity.
- [ ] Queue sizes, TTLs, retries, and dead-letter quotas are explicit; worker concurrency is bounded.
- [ ] Streaming supports backpressure, abort cleanup, and bounded buffers.
- [ ] Total deadlines propagate; retries cannot inflate budgets indefinitely.
- [ ] Unknown-outcome write timeouts use idempotency/reconciliation rather than blind retries.
- [ ] RAG pipelines cap topK, chunks, bytes, tokens, and fan-out with pre-retrieval ACLs.
- [ ] LLM tool calls enforce backend quotas, action/resource authorization, and zero denied side effects.
- [ ] Resource permits release accurately across lifecycles; stale jobs/flags/role changes are handled.
- [ ] Container CPU/RAM/PID/disk/egress act as a safety net with matching alerts.

### 51.5. Validation, Observability, and Go-Live

- [ ] Unit tests check quota contracts and server-owned limits.
- [ ] Integration tests verify **backend-enforced** cancellation, timeouts, and cursor/process cleanup.
- [ ] Negative tests verify cross-tenant blocking, resource denials, and zero unauthorized side effects.
- [ ] Controlled load tests confirm backpressure, fairness, capacity, and stop conditions.
- [ ] Metrics track `policyVersion`/`operationCode`/`queryShapeId` via allowlisted labels.
- [ ] Alerts detect saturation, limit bypasses, retry storms, resource leaks, and OOMs.
- [ ] Public errors omit SQL, params, stack traces, credentials, PII, and private URLs.
- [ ] Runbooks, kill switches / degraded modes, staged rollbacks / forward fixes, and incident owners are defined.
- [ ] Exceptions specify owners, expiries, compensating controls, and exit criteria.
- [ ] Post-deploy checks confirm exact artifacts, configs, instances, regions, and workers enforce policy.
- [ ] Release decisions record PASS / FAIL / BLOCKER per critical bound, not merely a DONE tick.

## 52. Key Takeaways

- **"Resource limits applied" only PASSes when limits state scope, units, enforcement point, overflow behavior, and execution evidence.**
- **Limits provide defense in depth—they do not cure injection**: prepared queries, typed filters, trusted templates, safe DOM, safe argv, ACLs, and tool authorization remain mandatory.
- **Never stop at HTTP timeouts.** Enforce server-side query/process/tool deadlines, cancellation propagation, transaction cleanup, and resource reconciliation.
- **Time, bytes, depth, rows, fan-out, concurrency, retries, memory, and egress** are independent dimensions; pick bounds matching each sink.
- **One short request can still be costly; many tiny requests can still cause DoS.** Combine admission control, query complexity caps, rate/concurrency limits, backpressure, and OS isolation.
- **Distribute resources fairly per principal/tenant**, preventing service accounts, workers, or single customers from starving shared capacity.
- **RAG/LLM tool outputs are proposals, never privileges:** cap tool calls/tokens/retrieval and authorize principal/action/resource/recipient on the backend.
- **Verify cancellation all the way to the real sink**, never inferring from status codes or Promise timeouts; writes can leave uncertain outcomes.
- **Production evidence** spans real DB/driver/interpreter tests, controlled load probes, telemetry, owners, and explicit exceptions.
- Resilient architecture combines **data/syntax separation + authorization + bounded operations + resource isolation + cancellation/cleanup + safe observability + regression testing**.
