# Template resource limit: limiting resources during template compilation and rendering to prevent injection and DoS

> **Chapter:** Performance and DoS  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — preventing untrusted data from being interpreted as queries, commands, or executable syntax (SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection).  
> **Lesson:** *Template resource limit* — designing and verifying resource budgets when templates are parsed, compiled, evaluated, rendered, cached, or exported to HTML/email/PDF, especially when user data, template extensions, or user-authored templates are involved.  
> **Scope:** Examples are safe learning fixtures, not exploit proofs or universal production settings. Numeric thresholds are illustrative only; measure and select limits based on runtime, engine version, infrastructure, and business requirements.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **Server-Side Template Injection (SSTI)** from **template-driven denial of service** and recognize when both risks combine.
2. Enumerate resources requiring caps: template/input length, AST size, expression/include depth, iterations, recursion, output bytes, CPU, wall-clock time, heap, file descriptors, database/network calls, render concurrency, and cache memory.
3. Explain why **escaping, template sandboxes, regex blacklists, and HTTP client timeouts** do not automatically bound a renderer's CPU, memory, or output.
4. Separate **application-controlled templates** from **user-authored templates**, and design trust boundaries for data, source, helpers/filters, partials, and external adapters.
5. Build **render budgets** per request, tenant, and worker combining early rejection, admission control, execution isolation, cancellation, and output limits.
6. Implement output and iteration bounds using streaming APIs, finite template DSLs, or worker processes with time/memory limits.
7. Design unit, integration, concurrency, property-based, and fault-injection tests proving renderers respect quotas, avoid resource leaks, and never run unauthorized actions.
8. Operate caches, queues, rate limiting, autoscaling, and telemetry without inadvertently introducing amplification or DoS.
9. Plan incident response when template engine resource exhaustion degrades latency, availability, or confidentiality.
10. Summarize the core rule: **keep template sources trusted, keep data as data, use bounded evaluation, and isolate anything user-controllable**.

## 1. What is a template resource limit?

**Template resource limits** are execution and architectural constraints preventing a template engine from consuming excessive resources while handling a request. They ensure a render operation has a **predictable footprint**—or stops/rejects cleanly when over budget—rather than letting a malicious template, overly complex structure, or valid oversized input exhaust CPU, memory, file I/O, or network across the entire service.

Normal workflow example:

```text
POST /notifications/preview
  → validate templateId, recipient, variables
  → load server-owned template
  → bind user variables as data
  → render within budget
  → return bounded HTML preview
```

An API must never pass arbitrary user strings into `compileTemplate(raw)` with access to the filesystem, DB, or tooling while assuming autoescaping protects CPU and secrets.

### 1.1. Limits are about more than timeouts

A renderer can consume:
- **CPU:** loops, filters, sorting, regexes, and formatting in expressions.
- **Memory:** intermediate arrays, repeated strings, ASTs, output buffers, and caches.
- **Wall-clock time:** waiting on I/O, databases, network calls, locks, and queues.
- **I/O calls:** template helpers issuing repeated queries, URL fetches, or filesystem reads.
- **Output:** oversized HTML/email/CSV/PDF, plus downstream compression/serialization.
- **Concurrency:** multiple render jobs holding resources simultaneously.
- **Persistent resources:** compiled template caches, temp files, workers, and queue backlogs.
- **Context size:** input variables, depth, and nested object graphs driving costly engine traversals.

A 2-second timeout still allows each request to burn 2 seconds of CPU; under concurrency, system resources still collapse.

### 1.2. Two-dimensional risk matrix

| Scenario | Example | What must be protected |
|---|---|---|
| Trusted template source + large data | Server renders a 100,000-item list | Item/output/CPU caps, pagination |
| Trusted template source + costly helper | Template calls `lookupCustomer` N times | Bound I/O, batch prefetch, N+1 controls |
| User-authored template + restricted features | Custom email template with loops/partials | DSL/schema/quotas, compile + runtime limits |
| User-authored template + rich engine | Arbitrary expressions, functions, class access | Do not expose; sandbox/isolate or reject |
| Many small requests | 1,000 concurrent preview renders | Per-tenant rate/concurrency/budget limits |
| Unbounded caching | Every request generates a unique cache key | Cache-cardinality/memory DoS |
| File/PDF renderer | HTML → PDF with large content/remote assets | Isolation, file/CPU/egress limits |

### 1.3. The security goal is bounded operation, not "fastest possible"

An application may legitimately render long documents. Limits must **fit the contract**—a 20-page report differs from a 1-page notification. What matters is knowing the maximum content, time, and side effects any caller can trigger, with **deterministic, fail-safe** behavior when thresholds are crossed.

## 2. Distinguishing SSTI, XSS, DoS, and large data

### 2.1. SSTI: data promoted to template source

Text like `{{ 2 + 3 }}` inside a recipient name should render literally when the field is plaintext. If the app compiles that string as a template expression, data crossed a trust boundary.

```python
# AVOID: raw user text compiled as template source.
from jinja2 import Template
html = Template(user_supplied_text).render()
```

This is a **risk pattern**, not automatic proof of arbitrary code execution in every version/setting. SSTI impact depends on engine capabilities, environment, helpers/filters, sandboxing, and exposed objects.

### 2.2. XSS: output interpreted as browser markup

Even a server-controlled template source can cause XSS if plaintext is inserted unescaped into raw HTML contexts. **Autoescaping / context-appropriate output encoding** protects browser grammar, not template engine loops, sorting, or memory.

### 2.3. DoS: compute or resources exceeding budget

A syntactically valid template with no dangerous code execution can still:
- Loop over huge lists.
- Recurse or include deeply.
- Invoke I/O helpers repeatedly.
- Emit gigabytes of output.
- Run catastrophic regexes.
- Compile endless unique templates.
- Hold renderer locks or worker slots long-term.

This is an **availability/performance risk**. It can originate from user-authored templates or from server-owned templates lacking data bounds.

### 2.4. Both risks can combine

When users author template sources, an engine may allow both unauthorized data access (**SSTI**) and CPU/memory exhaustion (**DoS**). Sandboxes restrict object/callable access but **do not automatically close resource-exhaustion paths**; resource budgets cap damage but **do not authorize** malicious code/templates.

### 2.5. Template and expression grammars vary widely

Jinja2, Django templates, Twig, Handlebars, Mustache, Liquid, Thymeleaf, FreeMarker, Velocity, Razor, and others differ on:
- Whether full expression evaluators exist.
- Support for loops, recursion, macros, imports, includes, and helpers/filters.
- Arbitrary attribute/method access.
- Built-in sandbox capabilities.
- Streaming, compilation caches, and async helpers.

Never apply one generic setting across engines; verify against your **exact engine, version, and runtime**.

## 3. Threat model: who controls the template and its arguments?

### 3.1. Source-to-sink flow

```mermaid
flowchart TD
    A["User request / queue / CMS / API"] --> B["Parse + schema + size limits"]
    B --> C["Resolve authenticated actor + allowed operation"]
    C --> D{"Template source owner?"}
    D -->|"Application-owned"| E["Trusted template ID and fixed source"]
    D -->|"User-authored allowed"| F["Restricted DSL / validated AST"]
    E --> G["Bounded render coordinator"]
    F --> G
    G --> H["Sandbox / worker + budget"]
    H --> I["Bounded output serializer"]
    I --> J["HTML/email/PDF/export sink"]
    K["CPU/memory/time/IO/concurrency limits"] -.-> H
    L["Output bytes + destination policy"] -.-> I
```

### 3.2. Untrusted entry points

Untrusted data can originate from:
- HTTP bodies/queries/forms, user profile text, and product descriptions.
- CMS or email templates authored by non-admin contributors.
- Rich HTML/Markdown fields and document attachments.
- Database rows originally submitted by users.
- Third-party APIs/webhooks and queue events.
- Client-selected template IDs, partial names, locales, or themes.
- Collection sizes, nested relationships, and references.
- Helper arguments or external URLs.
- RAG/LLM outputs containing template-like syntax.

**Internal networks or databases never turn user data into trusted template source.**

### 3.3. Separating control over capabilities

| Capability | Who should own it | If client-controlled |
|---|---|---|
| Template source | App or privileged reviewed author | SSTI, unsafe code, CPU DoS |
| Template ID | Client picks from server allowlist | Unauthorized template access |
| Data variables | Client provides within typed schema | Oversized input / type confusion |
| Helper/filter registry | Server-only | File/DB/network execution, expensive calls |
| Partial/include paths | Server-managed IDs | Traversal, recursion, remote includes |
| Loop count | Derived from bounded collections | Unbounded iterations/output |
| Output format | Approved enum | Unexpected renderer/process invoked |
| Destination | Trusted workflow/recipient policy | SSRF / exfiltration |
| Resource budget | Operator policy | User bypass via `noLimit=true` |
| Compilation cache key | Server-validated identity + version | Cache flooding / tenant crossover |

### 3.4. Trust zones and actor privileges

A user allowed to set `displayName` is not allowed to supply `render_template` source. A tenant admin allowed to customize brand layouts should not automatically gain arbitrary Python/JVM/JS expression evaluation. Custom templates require a **dedicated role/capability** and narrow scope—never treat "user is an admin" as justification for broad runtime execution.

## 4. Resource classification and budgets

### 4.1. Resources to measure

| Resource | Why it can overflow | Primary control |
|---|---|---|
| Input bytes | Huge body/file | Ingress/body byte cap before parser |
| AST nodes | Source has many expressions/blocks | AST node/depth/length budget |
| Parse/compile time | Complex templates, many includes | Compile timeout/isolation/cache |
| Loop iterations | Large collections / nested loops | Loop budgets / capped collections |
| Recursion/include depth | Self-referential partials/macros | Include-graph acyclicity / depth limit |
| Output bytes/chars | Loops or huge string expansion | Streaming / output byte cap |
| CPU time | Expressions, filters, regexes | Process CPU quota, bounded ops |
| Wall-clock time | I/O, locks, slow helpers | Request/job deadline, interruptible deps |
| Memory/RSS | Intermediate objects, output buffers | Worker memory cap, streaming/chunking |
| DB queries | N+1 template helpers | Batch/prefetch and query-count cap |
| Network calls | URL/image helpers | Allowlisted destinations, call cap/timeout |
| File handles/temp | PDF/email attachments | OS/container/file quotas + cleanup |
| Concurrency | Many simultaneous render jobs | Admission control, per-tenant semaphore |
| Cache entries/bytes | Unique templates/partials | Bounded TTL/LRU/partitioned cache |
| Queue depth/retries | Async preview/export overload | Backpressure, max backlog, idempotency |
| Token usage | LLM-generated templates/docs | Prompt/output token caps, tool permissions |

### 4.2. Render budget as an explicit contract

*Conceptual* example for email preview:

```yaml
operation: "preview-notification"
template_source: "server-owned"
limits:
  input_bytes: 32768
  variable_count: 24
  max_collection_items: 200
  max_ast_nodes: 300
  max_include_depth: 4
  max_output_bytes: 65536
  wall_deadline_ms: 1200
  max_parallel_per_tenant: 3
  max_db_calls: 0
  max_network_calls: 0
policy:
  on_limit: "reject-with-safe-error"
  on_unknown: "deny"
```

These numbers are **not default recommendations**; derive them from load testing and business needs. `wall_deadline_ms` is ineffective unless the renderer supports safe cancellation or runs in isolation.

### 4.3. Segmented budgets

Allocate `B_total` across the entire request—fetch, parse, compile, render, postprocess, and export. Never grant each stage the full `B_total` when stages run sequentially or concurrently.

```text
B_total = request envelope
  ├─ parse + structural validation
  ├─ compile/cache lookup
  ├─ evaluate/render
  ├─ output formatting/sanitization
  └─ PDF/email/storage adapter
```

**Elapsed time, CPU, memory, and output bytes are distinct metrics** that cannot simply be summed into one number. Maintain independent limits and monitor aggregate workload.

### 4.4. Tenant and fairness budgets

A single tenant can saturate all render workers with jobs just under per-render thresholds. Add:
- Max concurrent jobs per tenant.
- Per-tenant queue depth and token buckets/rates.
- Fair scheduling, priority tiers, and bulkheads.
- Server-wide saturation controls and circuit breakers.
- Admission rejection prior to expensive compilation.
- Telemetry to detect noisy-neighbor starvation.

### 4.5. Do not block only long inputs

A 100-character template source can emit massive output via loops; a tiny JSON payload can reference an ID pointing to a huge DB collection. Thus **input byte limits are necessary but insufficient**. Account for expansion factors and enforce limits at every boundary.

## 5. Investigation table: which symptoms suggest resource exhaustion?

| Symptom | Possibilities to check | Do not jump to conclusions |
|---|---|---|
| CPU near 100% during render | Loops, filters, regexes, compile storms | Definitely an attacker |
| RSS climbs per preview | Output buffering, cache growth, leaks | Caused only by template source |
| Latency p99 spikes | Concurrency/I/O/query amplification | Timeout alone fixes it |
| Same template ID recompiled repeatedly | Cache misses, invalidation, per-request env | Caches should stay infinite |
| DB calls scale with output rows | Template N+1 helpers | SQL injection happened |
| Massive HTML/PDF output | Unbounded loops/streams | Only large inputs cause problems |
| Worker OOM kills | Memory limit works, workload exceeds it | Whole system is therefore safe |
| Queue backlogs and retry storms | Admission/retry/worker saturation | All requests are legitimate |
| Many unique cache keys | User-driven template compile/cache flood | Cache just needs more RAM |
| Client times out, CPU stays high | Non-cancellable render | Server render was "killed" |

Cases may reflect genuine performance bugs or intentional abuse; never infer intent from one chart. Inspect **reachability, input provenance, runtime profiles, and actual effects**.

## 6. Designing defenses at the template source vs data boundary

### 6.1. Prefer application-owned templates

Instead of:

```python
# Unsafe when user_text becomes template source.
template = engine.from_string(user_text)
return template.render(context)
```

use:

```python
# Principle: application controls template source.
template = engine.get_template("notification.html")
return template.render(display_name=user_text)
```

In the second pattern, `user_text` is a **bound value**; it is never compiled as template source. When rendering HTML, you still need context-appropriate autoescaping and output/time/memory caps; using `get_template` does not stop all DoS by itself.

### 6.2. Accept template IDs, not arbitrary source

API contract:

```json
{
  "templateId": "welcome-email-v2",
  "variables": {
    "displayName": "O'Connor & Co."
  }
}
```

The service verifies:
1. Is the actor authorized to preview/send that template?
2. Is `templateId` in the operation/tenant allowlist?
3. Do input variables match **schema, count, type, and length**?
4. Have the template source and partials been reviewed and versioned?
5. Are render/output budgets and destination policies enforced?
6. Are attachment, recipient, and content policies checked before sending?

Never let clients send `{"templateSource":"...","disableLimits":true}` and honor those flags.

### 6.3. When products genuinely require user-authored templates

SaaS products may truly need custom email layouts, invoice templates, or document themes. Isolate them in a **separate trust tier** rather than sharing environments/capabilities with server-owned templates:

- Pick a **restricted template language** with just enough expressiveness for business needs.
- Parse source into an AST and validate allowed constructs.
- Never expose host runtime objects, arbitrary properties, class reflection, filesystem APIs, or process APIs.
- Allow loops only over **bounded collections**; restrict nested loops.
- Forbid includes/partials or bind them to a fixed registry.
- Expose only pure helpers/filters with measured cost.
- Prohibit arbitrary network/DB calls from templates.
- Compile and render inside an isolated worker with CPU/memory/time/output quotas.
- Separate template authoring permissions from actual send/export permissions.
- Verify HTML output encoding/sanitization independently of execution budgets.

**Keep actor/tenant approval and permissions enforced**: an engine sandbox does not replace authorization.

### 6.4. Never rely on operator blacklists

Blacklisting strings like `import`, `eval`, `__class__`, or brackets cannot cover full expression grammars and breaks legitimate text. Prefer a **finite-operator DSL**, bound values, and disabling capabilities at the API level.

### 6.5. Even "internal" template sources need review

Application-deployed templates can still:
- Loop over unbounded nested collections.
- Trigger lazy ORM queries inside templates.
- Recursively include partials.
- Render HTML/JSON from huge object graphs.
- Reference remote images fetched by PDF renderers.
- Emit huge batch outputs.

Thus data cardinality caps, query budgets, static template linting, and runtime resource limits **remain essential** even without SSTI.

## 7. Constraining inputs and variable graphs

### 7.1. Reject early, before parsing or rendering

Enforce in order:

```text
network bytes
  → body size / compression limits
  → parser type/depth/object quotas
  → typed field schema
  → source ownership/operation authz
  → bounded context collections
  → template compile/evaluate budget
  → bounded output/post-processing
```

A JSON body parser cannot tell how many DB rows a query ID will return later. Enforce limits at each boundary matching its resource type.

### 7.2. Enforce strict types on sensitive fields

For example, `limit` must be an integer in `[1, 200]`, rejecting lists/objects or booleans (`True` is an `int` subclass in Python).

```python
def bounded_page_size(raw: object, *, maximum: int = 200) -> int:
    if type(raw) is not int:
        raise ValueError("PAGE_SIZE_MUST_BE_INTEGER")
    if raw < 1 or raw > maximum:
        raise ValueError("PAGE_SIZE_OUT_OF_RANGE")
    return raw

assert bounded_page_size(25) == 25
```

Match the API contract; if an HTTP query param arrives as a string, parse and validate explicitly rather than relying on truthiness or implicit coercion.

### 7.3. Bound collections before looping

```python
def bounded_items(items: list[dict], maximum: int = 200):
    if type(items) is not list:
        raise ValueError("ITEMS_MUST_BE_LIST")
    if len(items) > maximum:
        raise ValueError("TOO_MANY_ITEMS")
    return items
```

This checks only the **top-level list**, not individual item depth or byte sizes. Production code needs schema validation per item plus total byte/string caps. For lazy iterables/generators, **never call `list(items)` unboundedly before counting**; cap at the data source/iterator before materialization.

### 7.4. Never pass ORM models or lazy relationships directly into template context

Instead of exposing an object graph that triggers DB queries on attribute access:

```text
account.customer.orders.items.product.owner...
```

build a **flattened, immutable, typed view model** containing only permitted fields/collections loaded via bounded, paginated, authorized queries. Templates must never decide which database relationships to traverse.

### 7.5. String growth and canonicalization

Free-text fields can hold multi-byte Unicode; **character** quotas differ from **UTF-8 byte** quotas:

```python
value = "Hello 🌿"
chars = len(value)
bytes_utf8 = len(value.encode("utf-8"))

assert bytes_utf8 >= chars
```

When capping output in bytes, measure in the sink's actual encoding. Never strip Vietnamese diacritics or emojis to ASCII in the name of DoS prevention; enforce explicit byte/character budgets and safe serializers.

### 7.6. Sizing structured inputs

A small JSON document can nest deeply; a short list can hold a giant string; a URL can point to a massive image/PDF. Enforce multiple quotas:
- Raw body bytes.
- JSON object/list depth and field counts.
- Individual string bytes (and grapheme counts if required by UX).
- Numeric/decimal ranges.
- Template variable count.
- Collection sizes and total items.
- Attachment count/bytes and URL fetch budgets.
- Maximum output bytes.

**No single quota captures all cost dimensions.**

## 8. AST and static analysis when custom templates are permitted

### 8.1. Constraining syntax constructs

When untrusted authors can edit template sources, parse into an AST and inspect:

- Total AST nodes.
- Expression depth and block nesting depth.
- Loop node count and nested loop depth.
- Imports, includes, partials, and dependency graphs.
- Macros, functions, and call expressions.
- Dynamic property/attribute lookups.
- Filters/helpers and their argument types.
- Large literals or string-multiplication/concatenation patterns.
- Recursive or self-referential constructs.

Allowed constructs depend on engine and use case. **Never claim "under 500 AST nodes is safe"**, since a single node calling a costly helper can still burn heavy CPU or network.

### 8.2. Blocking recursion and cyclic partial dependencies

Example dependency graph:

```text
invoice.html
 ├─ header.html
 ├─ line-items.html
 └─ footer.html
```

Verify:
- Partials exist only in a server-controlled registry.
- No cycles (`A→B→A`) unless bounded recursion is explicitly allowed by policy.
- Maximum include depth and total include count.
- Compatible template versions and tenant scopes.
- Compile cache cannot grow infinitely across combinations.
- Dynamic include names from users map strictly through an allowlist.

### 8.3. Static cost estimation is only a screening filter

In a custom DSL with `for item in items`, static analysis may know `items` is capped at 200, bounding two nested loops at 40,000 worst-case iterations. However:
- Helpers can generate additional collections.
- Sorting/filtering can have nonlinear complexity.
- Layout/PDF engines incur nonlinear rendering costs.
- Output per iteration may be large.
- Data sources may lazy-load.

Static analysis **rejects obvious high-risk structures**, while runtime quotas and isolation remain mandatory.

### 8.4. Never "clean" sources by stripping keywords

If custom templates should allow only placeholders and simple conditionals, write a strict parser for that DSL. Do not use regexes to strip `import`, `exec`, or `while` from a full-featured template grammar—that leaves bypasses and breaks valid text.

### 8.5. Phase separation

```text
trusted author/template source?
  → syntax parse
  → AST structural policy
  → dependency graph check
  → static cost estimate
  → compile under quota
  → render with bounded data under runtime quota
  → output serializer and destination policy
```

Any failure at any stage must return a **controlled error**, never falling back to an unrestricted interpreter.

## 9. Loop iteration budgets, nesting, and amplification

### 9.1. Complexity multiplies with loop depth

Two nested loops over collections of size \(n\) and \(m\) perform roughly \(n \times m\) iterations. Three loops reach \(n \times m \times k\) before counting filter or output cost.

Even when users supply only selection parameters, loading a huge DB collection can trigger massive computation.

### 9.2. Meter **operations**, not only output

A template can spin through thousands of loop iterations while emitting almost zero output. Thus output size caps **do not stop CPU exhaustion**.

A custom evaluator/DSL can track `remainingSteps`, decrementing on every:
- AST node evaluated.
- Loop iteration entered.
- Allowed helper/filter invoked.
- Partial/include resolved.
- Expensive field lookup (if applicable).
- Output chunk emitted.

**Step counters must live inside the trusted engine/evaluator**, never in template-modifiable variables.

### 9.3. Propagating budgets into nested partials

If every partial received an independent budget of `1000` and a parent called a partial 1,000 times, total work could reach 1,000,000 steps. Children must share **the same budget object and cancellation context** as the parent; never reset quotas per include.

### 9.4. Bound collections at the source

Prefer pre-bounding and pagination:
- Database queries enforce bounded `LIMIT`.
- Repositories project only needed columns/relationships.
- Services enforce per-report item caps.
- Templates iterate only over pre-bounded models.
- Longer outputs use batch exports/chunking under job quotas rather than rendering one giant HTTP response.

### 9.5. Amplification via helper calls

A 100-item loop calling an HTTP-fetching helper per item makes 100 outbound calls. Enforce an independent **I/O budget** even when loop counts are modest. Prefer batch prefetching, scoped memoization, or moving all data fetching outside the template.

## 10. Limiting output: size, streaming, and handling before committing responses

### 10.1. Why output caps are mandatory

A renderer can take 1 KB of input and generate hundreds of MB of HTML. If the server:
1. Renders the entire string.
2. Encodes it to bytes.
3. Checks length.
4. Returns an error if oversized.

then memory was already allocated **before the check ran**. Reject early via predictable budgets or **render into a bounded sink** inside an isolated runtime.

### 10.2. Bounded writer

Custom template evaluators should write into a sink tracking `remainingOutputBytes` that rejects **before appending an over-budget chunk**:

```python
class OutputLimitExceeded(Exception):
    pass

class BoundedBytes:
    def __init__(self, max_bytes: int):
        if type(max_bytes) is not int or max_bytes < 0:
            raise ValueError("INVALID_OUTPUT_BUDGET")
        self.max_bytes = max_bytes
        self.data = bytearray()

    def add(self, chunk: str) -> None:
        # Accepts only chunks produced by the engine/encoder.
        if not isinstance(chunk, str):
            raise TypeError("EXPECTED_TEXT")
        encoded = chunk.encode("utf-8", errors="strict")
        if len(encoded) > self.max_bytes - len(self.data):
            raise OutputLimitExceeded("OUTPUT_BUDGET_EXCEEDED")
        self.data.extend(encoded)

    def finish(self) -> bytes:
        return bytes(self.data)

def test_writer_rejects_oversize():
    writer = BoundedBytes(8)
    writer.add("Xin")  # 3 UTF-8 bytes
    try:
        writer.add(" chào")  # 6 UTF-8 bytes
    except OutputLimitExceeded:
        pass
    else:
        raise AssertionError("Output budget expected")
    assert writer.finish() == b"Xin"
```

**Example limitation:** the chunk string is constructed **before** `add` and encoded all at once, so if the engine builds a single giant chunk, memory can still spike before the writer rejects. A bounded writer is **one layer**, not a substitute for evaluator step budgets or process memory caps.

### 10.3. Stream while avoiding partial responses

Streaming lowers peak memory when engines emit small chunks. However:
- Never stream chunks directly to HTTP clients when business logic requires **all-or-nothing** semantics; once partial bytes are sent, they cannot be retracted if a quota trips later.
- For small/medium outputs, buffer in a bounded writer and commit the HTTP response after rendering succeeds.
- For intentionally large outputs, stream into quota-bounded object-storage temp artifacts with **atomic publish** after rendering/scanning passes; discard temp files on failure.
- Sum output bytes across **all partials**, never resetting per helper.
- Count bytes after final output encoding (UTF-8/HTML/PDF/CSV) and account for downstream format-converter overhead.

### 10.4. Chunking alone does not stop CPU DoS

A generator can hang **before its first yield**. A filter can build a giant list and yield one string. Combine streaming with CPU/wall deadlines, memory caps, and restricted operations.

### 10.5. Truncating output is not always safe

For HTML/PDF/JSON/CSV, arbitrary byte truncation can:
- Produce invalid UTF-8, unclosed HTML tags, or malformed JSON.
- Cut off closing delimiters inside escaping contexts.
- Mislead users into thinking a report is complete.
- Produce corrupt files or broken artifacts.

When over budget, normally **abort and return a controlled error** rather than emitting partial structured output; if an API supports partial results, expose an explicit `truncated=true` contract and use format-safe serialization.

## 11. Jinja2: server-owned templates, typed context, and output budgets

### 11.1. Application-restricted template environment

Jinja2 example using **app-owned templates**, accepting no arbitrary user source:

```python
from jinja2 import DictLoader, Environment, StrictUndefined, select_autoescape

env = Environment(
    loader=DictLoader({
        "notice.html": (
            "<h1>Hello {{ name }}</h1>"
            "<ul>{% for item in items %}"
            "<li>{{ item }}</li>"
            "{% endfor %}</ul>"
        )
    }),
    autoescape=select_autoescape(
        enabled_extensions=("html",),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
    cache_size=64,
)
```

Details:
- `DictLoader` provides a static **code-defined registry**.
- `autoescape` protects HTML output grammar, **not** CPU/DoS limits.
- `StrictUndefined` catches missing variables, not all costly expressions.
- `cache_size` bounds certain internal caching **per Jinja2 version/config**, not total process heap or system-wide caches.
- Even with a fixed loop, the `items` collection must be **capped by the service**.

### 11.2. Validating context before rendering

```python
def validate_notice_context(payload: object) -> dict:
    if type(payload) is not dict:
        raise ValueError("INVALID_CONTEXT")
    if set(payload) != {"name", "items"}:
        raise ValueError("UNEXPECTED_CONTEXT_FIELDS")

    name = payload["name"]
    items = payload["items"]

    if not isinstance(name, str) or not (1 <= len(name) <= 100):
        raise ValueError("INVALID_NAME")

    if type(items) is not list or len(items) > 20:
        raise ValueError("TOO_MANY_ITEMS")

    for item in items:
        if not isinstance(item, str):
            raise ValueError("INVALID_ITEM_TYPE")
        if len(item.encode("utf-8", errors="strict")) > 256:
            raise ValueError("ITEM_TOO_LARGE")

    return {"name": name, "items": list(items)}
```

If business rules define name length in graphemes rather than code points, enforce that contract. This demo does not check every Unicode scalar/control character; apply field-specific policies without stripping legitimate Vietnamese diacritics or punctuation.

### 11.3. Rendering through a bounded output sink

```python
def render_notice_bounded(payload: object, max_output_bytes=16_384):
    context = validate_notice_context(payload)
    template = env.get_template("notice.html")
    writer = BoundedBytes(max_output_bytes)

    for chunk in template.generate(**context):
        writer.add(chunk)

    return writer.finish()
```

This demonstrates a **bounded output path** after context validation. It does **not** enforce true CPU/wall-clock/memory limits, since Jinja2 can burn time or build a giant chunk before yielding. To mitigate DoS from untrusted template sources, run inside an isolated worker/sandbox with real limits and cancellation. Even for app-owned sources, account for helper costs and concurrency.

### 11.4. Illustrative tests

```python
def test_html_escaping_and_unicode():
    html_bytes = render_notice_bounded({
        "name": "O'Connor & <b>Trà</b>",
        "items": ["Cam", "Táo"],
    })
    html = html_bytes.decode("utf-8")
    assert "O&#39;Connor" in html or "O&#x27;Connor" in html
    assert "&lt;b&gt;Trà&lt;/b&gt;" in html
    assert "<b>Trà</b>" not in html

def test_items_budget_before_render():
    try:
        render_notice_bounded({
            "name": "An",
            "items": ["x"] * 21,
        })
    except ValueError as err:
        assert str(err) == "TOO_MANY_ITEMS"
    else:
        raise AssertionError("Expected item budget rejection")

def test_output_budget():
    try:
        render_notice_bounded({
            "name": "An", "items": ["x" * 100] * 20,
        }, max_output_bytes=64)
    except OutputLimitExceeded:
        pass
    else:
        raise AssertionError("Expected output budget exceeded")
```

**Note:** Apostrophe escaping (`&#39;` vs `&#x27;`) varies by engine/version/context; the key invariant is that text stays HTML data without creating DOM nodes or scripts. For critical XSS regressions, pair with browser DOM tests and sink-specific assertions.

### 11.5. When users are allowed to edit template source

`Environment.from_string(user_template)` with `SandboxedEnvironment` **is not enough** to guarantee zero SSTI/DoS in every configuration. Jinja2's sandbox restricts certain attribute/callable access depending on version, but does not cap CPU, memory, or output and depends heavily on exposed helpers. Enforce DSL/source validation, isolation, resource budgets, and runtime tests.

### 11.6. User template sources can exhaust compile caches

Systems storing many custom template versions need quotas for:
- Templates per tenant.
- Compiled entries and total bytes.
- Source length and node counts.
- Compilation rate and timeouts.
- Version history/retention.
- Idle eviction.
- Preventing cache poisoning or trust crossover between tenants.

Never let arbitrary user-compiled templates accumulate in an unbounded API-process cache.

## 12. Timeouts, CPU limits, and cancellation: three distinct mechanisms

### 12.1. A wall deadline is not a CPU quota

A 1-second deadline measures **elapsed wall time**. Within that second, a renderer can saturate a CPU core; 100 concurrent renders still burn huge CPU.

Conversely, a render waiting 5 seconds on an external API uses little CPU while holding a worker slot, connection pool, and memory. Combine:
- Wall-clock deadlines.
- CPU budgets where supported.
- Memory/RSS caps.
- Concurrency/rate admission limits.
- External dependency timeouts.

### 12.2. HTTP client timeouts do not stop server rendering

If the browser or reverse proxy drops the connection after 5 seconds while the server keeps rendering, work continues. Never use request timeouts as the **sole** way to halt rendering.

Propagate cancellation to the render worker; if the engine lacks cooperative cancellation, use **process-level termination** in a quota-enforced environment.

### 12.3. JavaScript synchronous rendering and the event loop

`Promise.race([renderPromise, timeoutPromise])` cannot interrupt CPU-bound synchronous template rendering blocking the event loop. Timers cannot even fire on time while the event loop is blocked.

Worker threads isolate the main event loop, though thread termination, heap caps, native add-ons, and shared process behavior differ. For untrusted/high-risk templates, **separate processes/containers** with OS-level resource caps offer cleaner isolation.

### 12.4. Python async timeouts do not halt synchronous rendering

`asyncio.wait_for` cancels coroutines cooperatively. If a renderer executes synchronous/blocking code without yielding, the deadline does not free CPU or memory. Use supervised worker processes terminated/killed on deadline alongside I/O adapter timeouts.

### 12.5. Layered execution time boundaries

```text
request deadline
  ├─ parse/validation ≤ budget A
  ├─ template compile ≤ budget B
  ├─ renderer execution ≤ budget C
  └─ output finalize/persist ≤ budget D
```

Tasks can combine an overall request deadline with per-phase budgets. If downstream steps retry, total deadlines must include retries and backoff rather than resetting budgets indefinitely per attempt.

### 12.6. Deadline expiration must trigger cleanup

On timeout:
- Stop or terminate the render worker.
- Release semaphores and concurrency slots.
- Discard unpublished temp files/partial artifacts.
- Cancel downstream DB/network calls where APIs support it.
- Never immediately retry infinitely.
- Return stable error codes without leaking stack traces or secrets.
- Emit telemetry distinguishing deadline expiry from validation rejection.

**Never claim a timeout stopped a process** without actual worker lifecycle/termination evidence.

## 13. Process/container isolation for user-authored templates

### 13.1. Why isolate?

A template engine able to access host objects or expensive helpers can make a render process:
- Burn CPU indefinitely.
- OOM and crash the API process.
- Open excessive files/sockets.
- Read unauthorized data if sandboxing fails.
- Keep running after client disconnect.

Never run untrusted template sources inside the **same long-lived, privileged web worker** serving other tenants.

### 13.2. Supervisor → render worker architecture

```mermaid
flowchart LR
    A["Authenticated request"] --> B["Schema + source policy"]
    B --> C["Admission / tenant quota"]
    C --> D["Renderer supervisor"]
    D --> E["Short-lived isolated worker"]
    E --> F["Bounded result channel"]
    F --> G["Atomic publish or HTTP response"]
    H["CPU, RAM, pids, FD, network, FS caps"] -.-> E
    I["Deadline + termination"] -.-> D
```

The supervisor accepts typed jobs, enforces deadlines, monitors worker state, verifies output bytes, and publishes results only after contract validation. Workers must not set their own limits or open unauthorized network/FS paths.

### 13.3. Useful OS/container controls

- **CPU quota/limit:** stops one tenant from monopolizing CPUs.
- **Memory limit:** caps heap/RSS and shields the web API from shared OOMs.
- **Process/thread/FD quotas:** curbs fork/descriptor abuse.
- **Filesystem isolation:** read-only root, temp quotas, no unneeded secret mounts.
- **Network policy:** deny egress when rendering needs none; allowlist strictly when required.
- **Seccomp/AppArmor/least privilege** on Linux, or platform equivalents.
- **Resource deadline:** supervisor terminates/kills overrun workers and reaps cleanup.
- **Output channel limit:** bounded IPC/message sizes, never trusting the worker's self-reported `bytesGenerated`.

These mechanisms depend on OS/container runtimes and privileged setup; no template engine replaces infrastructure isolation.

### 13.4. Memory caps can cause OOMs, not graceful errors by themselves

An OOM kill limits blast radius in an isolated worker, yet still requires:
- Supervisor detection of abnormal worker exit.
- Blocking partial output publication.
- Releasing quotas and queue slots.
- Avoiding retry storms with the same payload.
- Recording bounded reason codes and metrics.
- Triaging repeated OOMs from a given source/tenant.

If the memory cap applies to the **entire API process** instead of an isolated worker, an OOM can drop many unrelated requests; assess failure domains carefully.

### 13.5. Keep secrets out of render workers

If the job renders a notification from a typed context, the worker needs zero cloud admin credentials, DB write access, internal API keys, or private mounts. **Least privilege** bounds damage if the engine has a sandbox escape or code-injection bug.

### 13.6. Block network access inside template renderers

Templates should never fetch remote URLs directly. If images/assets are needed, prefetch them via a URL-policy/asset service enforcing SSRF, size, and time limits, then pass **server-owned asset IDs or bounded blobs** to the worker. PDF/HTML-to-PDF converters can fetch remote links/resources when configured loosely; inspect and isolate them.

## 14. Helpers, filters, and extension points: hidden costs

### 14.1. Helpers are an execution API

Many engines support filters, helpers, and custom tags that can query DBs, run regexes, format dates, call APIs, or render nested templates. Left unconstrained, template authors can abuse them for resource exhaustion or unauthorized access.

Enforce:
- A **server-owned** registry.
- Finite, pure functions wherever possible.
- Typed arguments and range/size quotas.
- Per-helper wall/CPU budgets.
- Max helper invocations per render.
- Zero implicit network/DB access when unneeded.
- Structured failures and cancellation.

### 14.2. N+1 queries inside templates

Anti-pattern:

```text
for each item in invoice.items:
    render {{ lookupPrice(item.id) }}
```

If 1,000 items trigger 1,000 DB queries, the endpoint saturates the DB even with a trusted template source. Replace with service-layer batch prefetching and pass a permission-checked price map/flat view model.

### 14.3. Regex performance and complexity

A helper like `matches(pattern, text)` letting users pick arbitrary patterns incurs engine-specific worst-case regex costs. Defenses:
- Disallow untrusted regexes if prefix/exact/substring matching suffices.
- Use allowlisted operations and bounded input sizes.
- Pick a regex engine with linear-time guarantees where appropriate.
- Enforce timeouts/isolation if complex regexes are required.
- Test edge cases with short inputs in a sandbox, never huge payloads in production.

### 14.4. Sorting, formatting, and locales

`sort` on huge lists, high-precision arithmetic, and complex locale/currency/timezone formatting can be expensive. Cap collection sizes, numeric ranges, and output lengths; move heavy aggregation into services/repositories with query budgets instead of turning templates into unbounded analytics engines.

### 14.5. Include/import/helper chaining

Helper A invokes renderer B, which includes partial C, which invokes helper D. If each layer **resets its budget**, total work exceeds limits. Pass the same `RenderBudget` and cancellation token down the call graph, and audit all extension points.

## 15. Template caching: bounding both time and memory

### 15.1. Compile caches help speed yet can be abused

Without caching: users submitting many template IDs/versions cause CPU compilation storms.

With unbounded caching: users generating unique keys pin compiled templates/ASTs on the heap, causing OOMs or GC pauses.

Requirements:
- Maximum entries and bytes.
- Appropriate TTL or LRU/LFU eviction.
- Per-tenant partitions and quotas.
- Server-owned canonical cache keys.
- Include version/digest and engine/parser options in the key.
- Cache eviction telemetry.
- Revalidation when source or permissions change.

### 15.2. Avoid user-controlled cache keys

`cacheKey = req.body.templateText` explodes cardinality and can leak info through caches/logs. Derive keys from `tenant_id + approved_template_id + reviewed_version + engine_config_version`, ensuring zero cross-tenant sharing. Never embed secrets in loggable keys.

### 15.3. A "safe" cache entry does not replace authorization

A compiled template reviewed for tenant A is not automatically usable by tenant B. Enforce actor/template authorization on every render; cache entries store compiled artifacts, not permanent authorization tickets.

### 15.4. Cache poisoning and stale sources

If a user edits source or permissions change while the cache serves stale artifacts, output diverges from policy. Use immutable version IDs, content hashes, invalidation policies, and canary checks. Never let source text declare `trusted=true` to select a privileged cache slot.

### 15.5. Output caching can leak tenant data

An HTML/PDF output containing tenant data served under a cache key missing tenant/resource/actor scope leaks data across tenants. That is an **authorization/data isolation** flaw, not merely memory DoS. PII-bearing cache entries need strict access controls, TTLs, and redaction policies.

## 16. Admission control, concurrency, and rate limiting

### 16.1. Per-render limits do not replace concurrency quotas

Suppose each render has a 1-second limit and peaks around 200 MB. Ten concurrent renders can consume ~2 GB before server overhead. Under steady arrival, queues and retries multiply load.

Combine:

1. **Admission control:** accept jobs only while capacity remains.
2. **Per-render budget:** CPU, wall time, memory, steps, output.
3. **Concurrency limit:** max active renders per pool and tenant.
4. **Queue limit:** max pending jobs and max wait time.
5. **Rate limit:** requests/tokens/jobs per actor and tenant.
6. **Backpressure:** reject/defer before queues bloat.
7. **Cancellation/cleanup:** free slots promptly on failure.
8. **Fairness:** prevent one tenant from monopolizing workers.

### 16.2. In-process semaphores cover only one process

An in-memory semaphore bounds renders inside **one process**. Across 10 pods capped at 10 each, total concurrency reaches 100. Enforce service/tenant-wide limits coordinated across queues/worker pools/infrastructure.

### 16.3. Bounded queues and controlled rejection

When all slots are busy:
- Return `429 Too Many Requests` for rate-quota breaches.
- Return `503 Service Unavailable` when out of capacity.
- Enqueue to a background queue if supported, enforcing **max depth/TTL**.
- Return a job ID and `QUEUED` state with bounded polling.
- Apply priority/tenant-SLO admission rules.

Never push infinitely into Redis/brokers and assume "fast HTTP routes" mean no DoS.

### 16.4. Retries/backoff must not trigger storms

Retries can turn 1 failing request into 10 jobs. For template rendering:
- Distinguish transient dependency failures from deterministic invalid templates.
- **Never retry** budget violations (AST/output/iteration) with identical inputs and limits without valid changes.
- On worker crash/OOM, cap retries and quarantine repeat offenders.
- Use idempotency keys for export/send jobs.
- Trip circuit breakers when downstream renderers degrade.
- Respect `Retry-After` per API contract to prevent synchronized retry bursts.

### 16.5. SLOs and capacity planning

Mean render time is insufficient: monitor p95/p99 latency and peak memory/CPU by template class, input cardinality, and tenant tier without putting raw secrets in metric labels.

A capacity plan specifies:
- Worker resource quotas.
- Expected arrival/peak rates.
- Per-render size/complexity caps.
- Queue max depth/TTL.
- Per-tenant concurrency caps.
- Distinct SLOs for previews vs background exports.
- Headroom for worker OOMs/terminations.
- Triggers for circuit breakers/degraded modes.

### 16.6. Autoscaling has limits

Autoscaling absorbs legitimate spikes, but unbounded workloads let attackers drive runaway cloud spend. Cap max replicas, cost budgets, and rates, scaling on appropriate signals. **Never treat autoscaling as injection or DoS prevention.**

## 17. Background rendering, jobs, and idempotency

### 17.1. Large renders belong in a separate workflow

A 16 KB email preview can return synchronously. Multi-page PDF reports should:
- Submit a typed export command.
- Authenticate the actor and check object permissions.
- Estimate/validate complexity.
- Enqueue under per-tenant quotas.
- Execute in an isolated worker with deadline/memory/output/file limits.
- Publish completed artifacts atomically.
- Enforce download authorization and retention.
- Enforce retry/cancellation/idempotency policies.

Moving work to the background **does not bound resources**; it shifts CPU/heap load to workers.

### 17.2. Sample state machine

```text
NEW
  → VALIDATED
  → AUTHORIZED
  → QUEUED
  → RUNNING
  → FINALIZING
  → COMPLETED

Any state → REJECTED / FAILED / CANCELLED
Repeated deterministic budget failure → QUARANTINED
```

Use atomic transitions recording `job_id` and policy version. On worker timeout or OOM, message ack/requeue must never send duplicate emails or exports.

### 17.3. Never publish partial output automatically

If a worker writes `report.tmp` and OOMs, never expose a download URL for the partial file. Use byte-bounded temp storage, checksum/schema verification, and atomic rename/object-store commit, deleting temp artifacts on failure.

### 17.4. Permissions can change while a job waits in queue

An actor authorized at enqueue time might lose access before the worker runs. Decide explicitly:
- Re-check at execution time when confidentiality demands it.
- Or use an approved time-bounded snapshot per business contract.
- Never trust `authorized=true` carried inside an untrusted queue payload as proof.

Job payloads also need schema, version, and tenant provenance, with zero arbitrary client template/source/helper flags.

### 17.5. Canceling long-running jobs

Cancellation requires:
- Verifying the actor is authorized on the job.
- Atomic state updates and idempotent handling.
- Supervisor signaling/terminating the worker.
- Cleaning temp files, IPC, and DB connections.
- Blocking partial artifact publication.
- Telemetry separating canceled vs failed vs timed out.
- Preventing phantom slot leaks from races.

If an external side effect already occurred (email, HTTP, storage), a cancel flag cannot undo it—run business compensation/auditing.

## 18. Different output formats have different resource profiles

### 18.1. HTML previews

Risks:
- Huge HTML strings.
- Costly escaping/sanitization.
- Large DOMs freezing browsers.
- Stored/reflected XSS via raw HTML escape hatches.
- Remote images/scripts if viewers allow them.
- Oversized SSR hydration payloads.

Enforce output byte caps, HTML-safe rendering, CSP/Trusted Types where appropriate, safe viewers, and browser performance tests. Client browsers have their own **resource budgets**, not just servers.

### 18.2. Email templates

Emails combine HTML, plaintext alternatives, attachments, and inline images. Budgets must cover:
- Total HTML/text bytes.
- Recipient, callout, and image counts.
- Attachment counts/bytes.
- External asset fetches.
- Downstream email API latency/rate limits.
- Per-tenant sending budgets.
- Zero sends before rendering and approval succeed.

Never call the email provider if rendering fails mid-way. If a provider call already happened, retries must be idempotent or deduplicated.

### 18.3. PDF generation

HTML-to-PDF invokes headless browsers or layout engines: CSS, fonts, images, pagination, and JavaScript (if enabled) carry vastly higher CPU/memory footprints than HTML rendering. Risks include SSRF via remote assets, local file access, and font/resource downloads.

Controls:
- Separate worker/container.
- Cap pages, images, bytes, and time.
- Disable unneeded scripts and network access.
- Allow only approved local assets and safe URL resolution.
- Enforce memory/CPU/file quotas.
- Clean up temp files.
- Cap output file size and validate completion.
- Never feed raw untrusted HTML into a privileged PDF renderer.

### 18.4. CSV/spreadsheet exports

Template exports can emit millions of rows. Enforce row/cell/byte caps, streaming with backpressure, concurrency limits, and download authz. CSV quoting protects record structure; **spreadsheet formula injection** needs its own policy for cells starting with formula-significant prefixes in target clients. Never let user data turn into spreadsheet expressions—size caps alone do not fix that.

### 18.5. XML/Markdown and secondary-parser formats

Templates can generate XML with entities/links, Markdown containing HTML, or YAML/JSON re-parsed downstream. Enforce serializer/context constraints and parser security at the next sink. Output well under 64 KB can still cause injection when interpreted by another language.

### 18.6. Multimodal and LLM-driven templates

AI can generate template sources or HTML/PDF content passed to renderers. LLM output **does not become trusted template source** because of a system prompt. Enforce schemas, approved template IDs, restricted tools, source-labeled data, AST/size budgets, and human review where needed, keeping token quotas separate from render CPU/heap budgets.

## 19. Engine comparison and control points

These notes offer **architectural guidance**, not verified feature/default matrices across all releases. Check official docs and test on your exact version.

| Engine/family | Resource/security surface to review | Core controls |
|---|---|---|
| Jinja2 | Loops, macros, filters, includes, Python objects | Trusted loader, sandbox where appropriate, bounded context/output, process isolation |
| Django templates | Loop/filter/custom tags, lazy ORM queries | Query prefetch, caps, custom tag review, worker limits |
| Twig | Includes/macros/filters, sandbox extension | Approved loader, safe filters, budgets, isolated rendering |
| Handlebars | Helpers/partials, block helpers, compile rate | Safe helpers only, bounded inputs, precompile/cache limits |
| Mustache | Section expansion, lambdas (if supported) | Cap collections/partials, review callbacks, output quotas |
| Liquid variants | User templates, loops, includes/filters | Verify version iteration/usage limits, restrict tags |
| FreeMarker | Expressions, loops, includes, object-wrapper exposure | Safe model/wrapper, restricted builtins, runtime quotas |
| Velocity | Directives, macros, method/property access | Restricted context/events, engine config, isolation |
| Thymeleaf | Expressions, fragment processing, view data | Trusted templates, restricted expressions, bounded models |
| Razor | Compiled views/C# code depending on setup | Never treat arbitrary user code as a template; isolate render service |
| Custom email/PDF engines | Remote assets, layout, partials, file output | Network sandbox, output/page/memory quotas |

### 19.1. Jinja2 sandbox is not a resource sandbox

A sandbox restricts many attribute/callable paths, yet still allows:
- Costly evaluation using permitted features.
- Loops over large collections.
- Output growth.
- Expensive allowed filters.
- Cache and memory pressure.

Use OS process quotas and constrained DSLs when template sources are untrusted. **Never treat `SandboxedEnvironment` as a one-line guarantee against DoS.**

### 19.2. Handlebars/"logic-less" does not mean DoS-free

Even with minimal expression syntax, custom helpers/partials can be powerful, and `each` over huge inputs amplifies output. Review custom helpers, prototype/property access in your exact package/version, and collection/output limits.

### 19.3. FreeMarker/Thymeleaf/Velocity and object exposure

Java template engines can invoke methods/properties depending on wrappers and settings. Never pass raw domain/service/ORM object graphs or objects exposing file/network/DB operations. Use safe view models and version-appropriate wrapper configs. For user-authored sources, combine **capability restrictions with OS process isolation**.

### 19.4. Razor and code-compilation boundaries

Letting users submit Razor/C# or arbitrary template code carries a fundamentally different threat model from compiled server-owned views. Never call untrusted code "just a template"; apply full code-execution isolation and privileges, or replace it with a restricted DSL.

### 19.5. Verify against your exact version

Frameworks change defaults for autoescaping, loaders, caching, strict variables, and sandboxes across releases. Never copy snippets online assuming they match. Pin engine/runtime versions, keep regression corpora, and audit every installed extension/helper.

## 20. Error responses and data boundaries

### 20.1. Resource-limit errors need stable codes

| Error | Meaning | Action |
|---|---|---|
| `TEMPLATE_TOO_LARGE` | Source exceeds byte/node budget | Reject before compile |
| `CONTEXT_TOO_LARGE` | Variables/list/depth exceed quota | Reject before render |
| `TEMPLATE_NOT_ALLOWED` | Disallowed template source/ID | Permission denial |
| `INCLUDE_DEPTH_EXCEEDED` | Dependency graph exceeds limit | Reject/quarantine template |
| `RENDER_STEP_LIMIT` | Evaluation exceeds step budget | Abort isolated render |
| `RENDER_OUTPUT_LIMIT` | Output bytes exceed quota | Abort, never publish |
| `RENDER_CPU_LIMIT` | CPU quota exceeded | Terminate worker, audit |
| `RENDER_TIMEOUT` | Wall deadline reached | Cancel/kill, cleanup |
| `RENDER_MEMORY_LIMIT` | Worker OOM/limit reached | Fail job, no partial output |
| `RENDER_CAPACITY_EXCEEDED` | Worker/queue slots full | 429/503/defer |
| `DEPENDENCY_CALL_LIMIT` | Too many DB/network/helper calls | Abort, no retry storm |
| `RENDER_FAILED` | Unexpected engine/adapter fault | Safe generic error; redacted internal trace |

Exact codes are system-specific, not universal engine standards. Never echo raw template source, expression stacks, filesystem paths, DB queries, or secrets in responses.

### 20.2. HTTP statuses per contract

- `400`/`422` for template/input violating contract.
- `403`/`404` when actor lacks template/resource access (per disclosure policy).
- `413` for oversized payloads.
- `429` when exceeding actor/tenant rate quotas.
- `503` when capacity is exhausted or the renderer is temporarily disabled.
- `500` for unexpected internal faults; never expose stacks.
- `504` may come from gateways on downstream timeouts, though it never proves job cancellation.

**No HTTP status code alone guarantees zero side effects**; audit processes, jobs, and outputs.

### 20.3. Fail closed with helpful degraded modes

When the renderer is out of quota, you may offer:
- Metadata/plaintext previews instead of full PDFs if permitted.
- Background exports with dedicated quotas/approvals.
- Contract-compliant pagination/chunked rendering.
- Clear guidance to reduce item/template counts.
- Re-runs after fixing inputs with limits still enforced.

Never fall back to an unrestricted/legacy renderer to "save UX." Fallbacks must be safer, never less restricted.

### 20.4. Logging without amplifying risk

User templates may contain secrets, tokens, control characters, or HTML. Log:
- Server-defined operation/template IDs.
- Tenant class/hashed IDs per privacy policy.
- Limit type/metric, actual vs maximum.
- Parse/render durations and worker exit reason.
- Source hash and policy version.
- Controlled correlation/trace IDs.

Never log raw templates or user variables to stdout or external monitoring without data-governance approval. Use structured logging to prevent log injection.

## 21. Resource monitoring and limit health

### 21.1. Recommended metrics

| Illustrative metric | Purpose |
|---|---|
| `template_render_total` | Render volume by operation/engine |
| `template_render_failures_total` | Errors by reason code |
| `template_render_wall_seconds` | p50/p95/p99 latency |
| `template_render_cpu_seconds` | Worker CPU consumption |
| `template_render_peak_rss_bytes` | Peak memory usage |
| `template_render_output_bytes` | Output sizes |
| `template_render_input_bytes` | Source/context sizes |
| `template_render_iterations_total` | Steps/loops if DSL instrumented |
| `template_render_include_depth` | Observed include nesting |
| `template_render_helper_calls_total` | Helper calls by class |
| `template_render_db_queries_total` | Query amplification |
| `template_render_network_calls_total` | Network helper usage |
| `template_render_concurrent_jobs` | Active render slots |
| `template_render_queue_depth` | Pending jobs |
| `template_render_queue_wait_seconds` | Queue wait latency |
| `template_compile_cache_entries` | Cache cardinality |
| `template_compile_cache_bytes` | Cache memory footprint |
| `template_compile_cache_evictions_total` | Eviction rate |
| `template_render_oom_total` | Worker OOM/terminations |
| `template_render_timeout_total` | Exceeded render deadlines |
| `template_render_worker_health` | Isolation pool health |

Names are examples, not built into every framework. Use **bounded labels** such as operation, template class, tenant tier, and engine version; never use template text, raw variables, document IDs, or emails as metric labels.

### 21.2. Correlations to watch

- Does p99 CPU rise alongside template compile misses?
- Do output bytes jump in a new template version?
- Does queue depth grow while worker counts stay flat?
- Does one tenant run many jobs near the deadline?
- Do worker OOMs also restart the web/API process?
- Does each rendered item trigger an extra query?
- Does cache memory climb continuously with unique user templates?
- Do 429/503 responses trigger client SDK retry amplification?
- Are metric sensors/exporters still alive rather than silently dropping data?

### 21.3. Observability separates attempts from effects

A rejection for `TEMPLATE_TOO_LARGE` does not mean the renderer compiled anything. `RENDER_TIMEOUT` does not prove the worker exited. An OOM does not identify an attacker. Track lifecycle events:

```text
render_requested
render_validated
render_admitted
render_started
render_limit_exceeded
render_cancel_requested
render_worker_terminated
render_artifact_published
```

Never report "render finished" until artifacts commit or responses deliver per contract.

### 21.4. Alerting and ownership

Alert triggers:
- Spikes in render worker OOMs or crashes.
- API p99 breaches paired with queue growth.
- Repeated limit denials by bounded tenant class.
- Anomalous compile cache evictions/misses.
- Unexpected network calls from supposedly offline renderers.
- Unexpected helper/DB call counts.
- Any output artifact exceeding size/page limits.
- Worker termination failing to release concurrency slots.
- Metric sensors stopping updates.

Calibrate thresholds against real SLOs and traffic rather than copying universal magic numbers. Assign owners and runbooks, distinguishing abuse from software regressions.

## 22. Testing: verify correctness, security, and performance together

### 22.1. Test pyramid

| Level | What it checks | Oracle |
|---|---|---|
| Schema unit | Input bytes/types/list depth | Rejected before compile |
| AST analyzer unit | Nodes/includes/helpers/depth | Disallowed grammar rejected |
| Renderer unit | Loop/output quotas | Bounded bytes, deterministic errors |
| Isolation integration | Timeout/OOM/worker crash | Worker terminated, API survives |
| Concurrency integration | Multi-tenant/jobs | Fairness, bounded slots and queue |
| DB adapter integration | N+1 and query counts | Bounded queries, tenant authz |
| PDF/email integration | External links/files/sending | No unauthorized egress, no partial publish |
| Browser E2E | HTML escaping/display | No unexpected DOM/scripts, bounded pages |
| Cache/upgrade regression | Source/version/cache keys | No stale cross-tenant leaks |
| Resilience test | Cancel/retry/provider faults | No leaks or retry storms |
| Observability test | Event semantics | Attempt vs executed/published accurate |

### 22.2. Positive controls and negative assertions

A test asserting only "renderer returned no file" can pass because the renderer was never invoked. Verify:
- Valid small templates/contexts produce expected text.
- Valid output reaches the bounded sink.
- Oversized context is rejected prior to the template engine.
- Output-limit tests actually stream chunks up to the cap.
- Timeout tests actually spawn the render worker in isolated staging.
- Zero partial artifacts publish on failure/limit.
- Concurrency slots/resources release after errors.
- Cross-tenant cache/authz tests populate real data in the other tenant.

### 22.3. Performance tests require controlled environments

Never run stress tests with large, cyclic, or CPU-heavy templates against production or real customer tenants. Use:
- Sandboxes/test tenants and synthetic data.
- CPU/memory/time caps.
- Gradual concurrency ramps.
- Kill switches and active monitoring.
- Reproducible fixtures, seeds, and engine versions.
- Low caps for logic tests, reserving full-scale limits for authorized performance labs.
- Zero real emails, network calls, or filesystem writes outside the sandbox.

### 22.4. Do not conflate test evidence across metrics

- `INPUT_REJECTED`: parser/schema cap worked; runtime renderer was not exercised.
- `RENDER_REJECTED`: renderer budget tripped.
- `WORKER_TERMINATED`: isolation supervisor killed the worker.
- `OUTPUT_NOT_PUBLISHED`: artifact commit did not run.
- `VALID_RENDER_PASSED`: allowed path succeeded with accurate data/encoding.

Every claim needs matching evidence. An HTTP 413 at the controller **does not** prove process CPU quotas work.

## 23. Template resource budget test matrix

This table is a **test plan**, not executed results.

| Category | Input / scenario | Expected boundary / oracle |
|---|---|---|
| Source trust | User submits raw template source to preview-only API | Unauthorized source never compiled |
| Source trust | Template ID outside allowlist | Rejected before loader |
| Source trust | Template belonging to another tenant | Object-level authz denies |
| Source trust | LLM proposes a new source expression | Typed template-ID policy denies |
| Parser | Source exceeds byte quota | `TEMPLATE_TOO_LARGE`, no compile |
| Parser | Unsupported syntax/tag | Compile rejects, no fallback engine |
| AST | Too many nodes | Static budget rejects |
| AST | Deeply nested blocks | Nesting budget rejects |
| AST | Recursive include cycle | Rejected pre-execution |
| AST | Unapproved dynamic include name | No arbitrary file/template load |
| Variables | Missing required context | Controlled schema error |
| Variables | Unknown privileged fields | No privilege escalation |
| Variables | String passed where list expected | Type confusion rejected |
| Variables | 201 items against max 200 | Rejected before render |
| Variables | Unbounded lazy generator | Capped prior to materialization |
| Variables | Deeply nested input object | Parser/schema depth rejects |
| Variables | UTF-8 Vietnamese/emoji | Data preserved, bytes counted accurately |
| Variables | Quotes, ampersands, brackets | Remain data; autoescaping accurate |
| Execution | Single small valid template | Renders cleanly; positive control |
| Execution | Nested loops exceeding step budget | Aborted within quota, zero side effects |
| Execution | Allowed filter called repeatedly | Helper call cap enforced |
| Execution | Include depth at exact limit | Supported boundary succeeds |
| Execution | Include depth past limit | Controlled error |
| Execution | Slow synchronous helper | Worker deadline/termination acts |
| Execution | Slow async I/O | Timeout/cancellation, no orphan calls |
| Execution | CPU-bound render | CPU cap, isolated failure domain |
| Memory | Large intermediate object | Worker memory cap stops it; parent survives |
| Output | Exact max UTF-8 bytes | Accepted per policy |
| Output | One byte over max | Rejected; zero partial publish |
| Output | Single giant emitted chunk | Process memory cap catches spike |
| Output | Multi-byte Unicode boundary | No split mid-character |
| Output | Invalid HTML/JSON on abrupt cut | Aborted, corrupted partial never returned |
| Output | Huge HTML DOM | Browser-safe degradation, node budget |
| Output | Multi-page PDF | Page/file/CPU caps enforced |
| Output | Email with attachments | Attachment/recipient/byte caps before send |
| I/O | Lazy ORM property per loop iteration | Query cap / batch prefetch prevents N+1 |
| I/O | Template-embedded URL | No unrestricted fetch/SSRF |
| I/O | SVG/XML external resource | Denied if unneeded, parser isolated |
| Queue | Saturated render worker pool | Reject/defer before unbounded backlog |
| Queue | One tenant floods short jobs | Per-tenant quota/fairness preserves others |
| Queue | Retrying deterministic budget fail | No repeated job storm |
| Queue | Job canceled mid-render | Worker stopped + cleaned up |
| Queue | Job timed out after temp output | Artifact never published |
| Queue | Permissions revoked while queued | Re-checked per policy |
| Cache | Many unique template IDs | Bounded cache entries/memory |
| Cache | Source version updated | Cache invalidated/recompiled safely |
| Cache | Tenant A context reused by B | Zero cross-tenant output leaks |
| Deployment | Mixed pods with stale limit config | Drift detected, fails safe |
| Security | Template data looks like SSTI syntax | Never evaluated as source |
| Security | Source invokes forbidden helper | Denied; zero DB/network/process calls |
| Security | Standard HTML escaping enabled | No XSS; independent resource checks |
| Telemetry | Worker OOM/timeout | Distinct reason and lifecycle evidence |
| Telemetry | Metrics exporter down | Sensor health flagged; not assumed safe |
| Recovery | Render after limit config fix | Allowed path works with no surprise side effects |

### 23.1. PASS / FAIL / INCONCLUSIVE verdicts

- **PASS — valid:** Valid template and data render cleanly, output matches contract, and CPU/memory/time/IO stay under quota.
- **PASS — expected rejection:** Out-of-policy source/data/quotas reject at the intended boundary with zero side effects.
- **PASS — isolation:** Render worker terminates on overrun while supervisor/web API stay healthy and publish no partial artifacts.
- **FAIL:** Untrusted source executes as template code, renderer exceeds quotas unstopped, cross-tenant output leaks, unauthorized process/DB/network calls run, or retry storms occur.
- **INCONCLUSIVE:** Test never reached the renderer, worker spy disconnected, memory/time telemetry missing, or only an upstream parser rejected.

### 23.2. Know how far a test actually reached

Suppose an HTTP request with an invalid `Content-Type` gets 415 at ingress. That proves Content-Type enforcement, **not** template output limits. Send a valid request that reaches the renderer in a sandbox and assert the exact `RENDER_OUTPUT_LIMIT` error.

### 23.3. Use low caps in unit tests

You do not need gigabytes to test a 64 KiB quota. Configure `max_output_bytes=8`, write chunks of 3 and 6 bytes, and assert rejection. Reserve full-scale limits for controlled performance labs.

### 23.4. Separate deterministic assertions from noisy wall-clock timing

Wall-clock measurements vary with OS scheduling, runtimes, and CI noise. Test deterministic steps, bytes, and iterations in unit tests. Test bounded service behavior and worker termination in integration environments with proper observers—avoid brittle CI assertions like "every render must finish under 100 ms" on noisy shared runners.

## 24. Case study 1 — Email preview with customer-authored template source

### 24.1. Hypothetical context

A SaaS offers `POST /email/preview` allowing customer admins to customize email layouts. Initially the code compiles raw source directly:

```python
# Anti-pattern: user source passed into full-power engine without isolation.
preview = Template(request_json["template"]).render(
    customer=request_json["customer"]
)
```

Even without arbitrary code execution, users can craft expensive loops/filters, huge outputs, or expressions far beyond email formatting. Because the endpoint runs inside the shared API process, one slow request stalls other tenants.

### 24.2. Crossed boundaries

- Template source is not fixed code.
- Context may expose domain objects or ORM relationships.
- Engine capabilities exceed business DSL needs.
- Output, CPU, compile, AST, and step quotas are missing.
- Shared worker has zero isolation.
- Previews could trigger external fetches during render/send if helpers permit.

### 24.3. Emergency containment if abuse is suspected

1. Disable user-authored template previews or switch to server-owned templates.
2. Keep trusted templates running if verified safe.
3. Rate-limit and queue-limit preview jobs.
4. Isolate the render worker pool and egress.
5. Audit suspicious template versions and logs per privacy policy.
6. Avoid deleting legitimate user content; preserve authorized evidence.
7. Monitor latency and worker OOMs by template ID and tenant tier.

### 24.4. Long-term fix

- Restricted grammar: placeholders and approved conditionals/loops over capped arrays.
- AST validation and include dependency checks.
- Static template source caps, versioning, and review.
- Typed context/flattened view models, never raw ORM objects.
- Bounded output writers and step/iteration counters.
- Separate OS-limited workers with deadlines, memory quotas, and zero network access.
- Independent HTML escaping/rich sanitization plus recipient/attachment policies.
- Per-tenant concurrency and cache quotas.

### 24.5. Test oracle

| Test | Expected |
|---|---|
| User template "Hello name" | Renders accurately, preserves Unicode |
| `{{ 2 + 3 }}` inside display name | Literal data, never evaluated a second time |
| Excess loops/includes | AST/step budget rejects |
| Oversized output | Aborted, zero email sent |
| Slow filter/helper | Deadline/worker termination acts |
| Over-quota tenant | 429/503/deferred; preserves slots for others |
| User template tries network helper | Zero arbitrary network access |
| Other tenant valid preview | Succeeds within normal SLO |

### 24.6. Lesson

**Template DSLs must be narrower than the host runtime**, and **validated requests must never consume unlimited resources**. Performance limits, sandboxing, and output encoding are three independent defenses.

## 25. Case study 2 — Nested loops and N+1 database helpers in reports

### 25.1. Context

A reporting service uses a server-owned template:

```text
for each customer:
  for each order:
    render customer name
    lookup latest status
    render order total
```

Customer data is legitimate, yet order counts are huge. The lookup helper queries the DB per order. Under nested loops, execution time and DB queries explode even though the template source is not attacker-controlled.

### 25.2. Root cause

- The app failed to cap max customer/order counts.
- Domain entities exposed lazy DB relationships.
- The template controlled when queries ran.
- No query-count budget or DB statement timeout existed.
- Output buffers grew with row count.
- Concurrent reports shared the DB connection pool with critical operations.

This may be **algorithmic complexity DoS** or a severe performance bug rather than SSTI.

### 25.3. Containment and remediation

- Temporarily cap report size/tenant concurrency or disable the affected export.
- Move heavy reports to dedicated workers/queues with quotas.
- Fetch data in the service via bounded batch queries/pagination + permissions.
- Flatten view models before rendering.
- Remove DB/network calls from template helpers.
- Cap rows/pages and enforce deterministic output limits.
- Add DB query timeouts and connection-pool bulkheads.
- Test report accuracy on small valid datasets and quota rejection on oversized datasets.

### 25.4. Oracle

Suppose 10 orders:
- The renderer generates zero extra per-item DB queries.
- The repository prefetches in a bounded number of queries by design.
- Output size stays under the declared limit with exact rows.
- Actors never see another tenant's data.
- 201 items against a 200 cap → rejected before rendering.
- Rejected jobs publish zero PDF artifacts.
- Core service DB pools stay healthy.

### 25.5. Lesson

Enforce resource budgets in **repositories and renderers**, not only template parsers. Server-owned templates still amplify data and I/O when contexts are unnormalized.

## 26. Case study 3 — Template cache flooding in a multi-tenant system

### 26.1. Context

An API supports custom notification themes. Each request can submit a new `templateVersion`; the service compiles and caches infinitely by user-supplied key. Each template is tiny, yet thousands of unique keys drive heap/GC pressure.

### 26.2. Root cause

- Unbounded cache size.
- Untrusted actor controls cache key cardinality.
- No max compiled templates per tenant.
- Compilation cache shared across all tenants.
- Missing TTL/version invalidation or memory monitoring.
- Compile CPU + heap retention scale with requests.

### 26.3. Containment

- Rate-limit template creation/compilation.
- Cap max versions and entries per tenant.
- Temporarily disable dynamic template creation if necessary.
- Recycle caches/workers cleanly without destroying audit evidence.
- Monitor memory, GC, cache entries, and evictions.
- Isolate compilation from the main API process.

### 26.4. Remediation design

```text
cache key =
  trusted tenant ID
  + approved template ID
  + immutable reviewed content version
  + engine options version
```

Cache policy:
- Total entry and memory caps.
- Per-tenant quotas.
- LRU/TTL with observable evictions.
- Compile rate limits.
- Re-check ACLs at render time.
- Never share output caches across tenants without explicit scope.

### 26.5. Test

- Compiling the same version repeatedly → cache hits per contract.
- Many unique keys → bounded entries and bytes.
- Eviction → zero stale unauthorized template access.
- Tenant A cache entries never serve Tenant B templates/contexts.
- Policy/version updates invalidate affected entries.
- API process memory stays within budget during renderer cache churn.

### 26.6. Lesson

Resource exhaustion can strike during **compilation/caching**, not just rendering. Post-render output caps do not protect heaps retaining compiled artifacts.

## 27. Case study 4 — HTML-to-PDF renderer fetching remote assets

### 27.1. Context

An invoicing service renders HTML templates to PDF. Invoices include a logo URL from metadata, and the converter fetches external resources using a browser layout engine.

Even with a fixed HTML template source, tenant-entered URLs can trigger SSRF or oversized downloads, plus heavy CPU and disk usage.

### 27.2. Attack surface and side effects

- HTTP GET to internal hosts/IPs.
- Redirects to unauthorized destinations.
- Remote images, stylesheets, and fonts.
- Browser scripts if enabled.
- Page/layout expansion.
- Temp files and storage artifacts.
- Elevated converter process privileges.
- CPU/RSS/FD exhaustion.

### 27.3. Containment

If converters are fetching out-of-scope URLs:
1. Temporarily disable remote asset loading.
2. Lock down PDF worker egress and filesystem rights.
3. Allow only approved logos from a server-managed asset store.
4. Remove raw source URLs from template contexts; switch to opaque asset IDs.
5. Cap pages, total input bytes, and output bytes.
6. Preserve audits of prior fetches and artifacts per IR policy.

### 27.4. Fix

- Prefetch approved assets via a dedicated URL-policy/SSRF-safe service or require uploads.
- Scan and cap image dimensions and byte sizes.
- Pass local server-owned resource handles to the PDF renderer.
- Disable unneeded JavaScript and remote resource resolution.
- Run an isolated worker with CPU/memory/deadline/page/output limits.
- Use atomic artifact publishing and cleanup on error.
- Enforce user/tenant invoice authorization.
- Apply HTML/PDF content encoding and sanitization for rich HTML.

### 27.5. Test

- Remote URL injection → never fetched.
- Approved logo ID → renders cleanly within budget.
- Redirect/private IP URL → blocked by network policy.
- Oversized/unsupported image → rejected before converter.
- PDF exceeding page/file caps → zero artifact published.
- Worker timeout/OOM → supervisor stays healthy; temp cleaned.
- Cached old PDFs → tenant-scoped with expiry and authorization.

### 27.6. Lesson

"Template resource limits" go beyond loop syntax. **External rendering resources** (remote assets, layout processes, network egress) sit inside the blast radius too.

## 28. Case study 5 — LLM generates notification text that gets compiled as a template

### 28.1. Context

An AI assistant drafts customer messages. The backend passes the LLM output into `templateEngine.compile(llmText)` with a customer data context. If the output contains template delimiters or pseudo-instructions, a **source boundary** has been breached: model output is data, not reviewed template source.

### 28.2. Risks

- Template expression injection if the engine treats output as code.
- DoS from long content or repeated expressions.
- Template helpers accessing unauthorized data.
- Prompt injection from retrieved documents "laundered" through model output.
- Email HTML/XSS or recipient/attachment redirection if the backend trusts the model.
- Repeated LLM/tool retries amplifying compute cost.

### 28.3. Safe design

```text
User-approved task
  → trusted notification template ID
  → LLM returns typed text fields only
  → schema/length/encoding validation
  → bind as template variables (data)
  → bounded HTML/email render
  → recipient + actor authorization
  → send only after approved workflow
```

If a product genuinely needs LLMs to generate templates, route outputs through **source review, a restricted DSL, AST validation, and an isolated renderer**—never a full-power engine by default.

### 28.4. Test

- LLM string containing `{{ 2 + 3 }}` renders literally.
- Oversized LLM output → context size check rejects.
- LLM output requesting limit bypass → ignored as text, never alters server policy.
- Missing/extra fields → strict schema error.
- Tool proposal altering recipient → authorization denies.
- Bounded HTML output and zero emails sent on render failure.
- Positive control using a fake sender confirms the harness observes the send path.

### 28.5. Lesson

Model-generated output is **untrusted data to both template compilers and tool executors**. Preventing data→source promotion alongside resource caps mitigates SSTI, DoS, and prompt/tool injection simultaneously.

## 29. Incident response when template rendering causes overload

### 29.1. Triage: symptoms, causes, and impact

CPU/RSS spikes in render workers can stem from:
- Legitimate batch workloads or traffic growth.
- A new template version introducing nested loops or query amplification.
- Cache configuration regressions.
- Client retry storms.
- User-authored templates exceeding complexity budgets.
- Template parser/engine bugs.
- PDF converters fetching assets uncontrollably.
- Worker leaks failing to release references/temp files.
- Multi-tenant pool sharing without fairness.

Never declare an attack from a single metric. Investigations need authorized source/operation IDs, versions, input size bands, and timelines.

### 29.2. Containment by scope

| Scope | Action |
|---|---|
| One costly template ID | Disable/quarantine that template version, limit rerenders |
| One tenant over quota | Enforce per-tenant concurrency/rate while keeping other tenants served |
| Preview service OOMing | Pause affected capability, isolate render workers, restart safely |
| PDF worker fetching remotes | Deny egress, disable remote resolution, audit artifacts |
| Cache explosion | Cap/evict cache, pause dynamic compilation, inspect heap |
| Queue retry storm | Pause affected job type, enforce bounded retries/DLQ |
| Suspected SSTI/code execution | Disable untrusted source compilation, isolate hosts/secrets, start forensics |
| Browser XSS / rich HTML issue | Disable affected view/output, serve text-safe fallback, invalidate caches |

**Containment does not replace a root-cause fix.** An API returning 503 may leave workers chewing through a backlog. Verify both active render jobs and external side effects.

### 29.3. Preserving evidence

Store cleanly with access controls:
- Template ID, version, source hash, and operator policy version.
- Engine, runtime, loader, and filter registry versions.
- Render job IDs, start/end timestamps, and error codes.
- CPU/RSS/wall/output/AST/loop/helper/DB statistics.
- Queue, process, egress, and artifact commit events.
- Deployment/config change timelines.
- Minimal synthetic reproductions without copying raw secrets.
- Actor/tenant scope per privacy/IR policy.

Never dump customer emails, data, or raw templates into public logs. If code execution is suspected, gather host/container evidence under forensic procedures rather than inspecting HTTP logs alone.

### 29.4. Separate attempts from observed effects

- Template source contains suspicious expressions: **potential injection attempt**.
- Parser compiled the expression: **engine reached**.
- Helper/callable executed: **side effect or costly operation occurred**.
- Worker OOM: **actual worker availability impact**.
- Downstream DB/HTTP calls: **verify with trusted downstream telemetry**.
- Secrets leaked: **conclude only with direct evidence**.

Report each evidence tier accurately; never claim "secrets leaked" merely because rendering timed out.

### 29.5. Criteria before re-enabling

Requirements:
- Root cause and affected template sources/AST/adapters are fixed.
- Engine permissions, filters, and helpers are reviewed.
- Per-render budgets are enforced with negative tests.
- Isolation and worker termination pass in staging.
- Concurrency, cache, retry, and queue limits are verified.
- Partial outputs, artifacts, and credentials are reconciled per impact.
- Canary shows CPU/RSS/latency well within SLOs.
- Rollback/kill-switch paths and owners are explicit.
- Benign punctuation and Unicode still render properly (no blacklist regressions).

## 30. Anti-patterns to recognize

### 30.1. "Autoescaping is enabled so templates cannot cause DoS"

Autoescaping protects HTML output syntax, not CPU, loops, memory, or helpers. **Fix:** typed data, bounded renderers, and worker resource policies.

### 30.2. "The engine sandbox is a resource sandbox"

Engine sandboxes mostly restrict object/function access via APIs; an allowed loop can still burn unbounded CPU. **Fix:** AST/step/output quotas and OS process isolation.

### 30.3. "Browser/proxy timeouts will stop rendering"

Client disconnects rarely cancel server compute. **Fix:** supervisor deadlines, cancellation/termination, and cleanup.

### 30.4. "`Promise.race` stops synchronous CPU work"

While the event loop is blocked, timers cannot interrupt synchronous rendering. **Fix:** isolated workers/processes and bounded operations.

### 30.5. "Input is only 1 KB so output cannot reach 100 MB"

Loops and helpers amplify output. **Fix:** count iterations/output bytes and cap data cardinality.

### 30.6. "Checking output length after rendering is enough"

A giant string/array was already allocated before the check. **Fix:** bounded output writers in isolated workers plus preflight cardinality caps.

### 30.7. "Streaming automatically stops memory/CPU DoS"

Generators can emit massive chunks or hang before the first yield. **Fix:** engine step limits and process quotas.

### 30.8. "Max items check protects generators materialized unboundedly"

`list(generator)` can exhaust memory before `len` runs. **Fix:** cap iteration/pagination at the source.

### 30.9. "Per-partial loop limits are enough"

Nested includes resetting budgets create multiplicative amplification. **Fix:** share one per-render budget and cancellation context across the entire call tree.

### 30.10. "Server-authored templates are always safe"

N+1 DB queries, huge collections, and remote image fetches still cause DoS. **Fix:** view models, query budgets, code review, and production metrics.

### 30.11. "Clients cannot edit helpers, so any helper is fine"

Exposed helpers can query DBs, hit networks, or build huge buffers. **Fix:** allowlisted pure helpers with typed args and quotas.

### 30.12. "Let users edit templates in the same environment as server templates"

User sources may reach powerful context, filters, and partials, causing SSTI/DoS. **Fix:** separate low-trust DSL/runtime with independent permissions.

### 30.13. "Regex blacklists on source are safer than AST policies"

Blacklists have bypasses and corrupt valid text. **Fix:** restricted grammars, static/semantic validation, and sandboxing.

### 30.14. "Cap CPU only; output size doesn't matter"

Renderers can emit huge output quickly or fill disks with temp files. **Fix:** output, page, file, and disk quotas.

### 30.15. "Cap memory only; concurrency doesn't matter"

Many workers each below their individual caps still exhaust host RAM. **Fix:** admission control, tenant quotas, and global capacity caps.

### 30.16. "CPU quota equals wall deadline"

CPU time and elapsed time differ; I/O stalls tie up workers without burning CPU. **Fix:** separate budgets and lifecycle cancellation.

### 30.17. "OOM kill means the service failed gracefully"

When co-located with the API, an OOM takes down all requests in that process. **Fix:** isolated failure domains and supervisor exit handling.

### 30.18. "Keep caches unbounded to avoid compilation cost"

Compiled artifacts fill the heap and unique keys enable cache flooding. **Fix:** bounded entries, bytes, TTLs, and tenant partitions.

### 30.19. "Cached entries are already safe so authz isn't needed"

Permissions change and caches can leak cross-tenant. **Fix:** object authorization on every render and scoped cache keys.

### 30.20. "Passing ORM entities into context is more convenient than view models"

Lazy fields cause unexpected queries and expose methods. **Fix:** typed flattened view models with batch prefetching.

### 30.21. "Template renderers may fetch arbitrary URLs"

Remote assets cause SSRF and network DoS. **Fix:** approved asset IDs and default-deny egress.

### 30.22. "Returning 500 after streaming partial HTML is fine"

Bytes already sent to clients can be invalid or dangerous. **Fix:** bounded buffering, atomic publishing, and clear error contracts.

### 30.23. "Retrying budget failures will eventually succeed"

Deterministic complexity failures never heal on retry. **Fix:** quarantine and require user correction instead of retry storms.

### 30.24. "All tenants can share one un-prioritized queue"

Noisy neighbors starve other users into timeouts. **Fix:** per-tenant quotas, priority lanes, and bulkheads.

### 30.25. "Autoscaling handles every render spike"

Cloud costs can spike unchecked while DB/network bottlenecks worsen. **Fix:** request/tenant budgets and max scale caps.

### 30.26. "Parser unit tests are enough without isolation tests"

Parsers may pass while worker OOMs/crashes still take down the API. **Fix:** staging integration tests covering supervisor/worker exits and zero partial artifacts.

### 30.27. "An HTTP 413 proves the output limit works"

413 came from ingress body caps; the renderer never ran. **Fix:** feed valid inputs into the renderer to exercise output budgets directly.

### 30.28. "AI-generated templates are trustworthy"

LLM output remains untrusted data capable of carrying expressions or prompt/tool injection. **Fix:** bind as variables or validate against restricted template IDs/sources.

### 30.29. "Strip quotes, emojis, or Unicode to optimize cost"

Corrupts legitimate data without fixing loops or DB costs. **Fix:** byte/cardinality budgets and safe context encoding.

### 30.30. "Zero OOM logs means zero risk"

Metrics/sensors may be broken or traffic shifted to queues/other routes. **Fix:** monitor worker health/probes/observability coverage and test variants.

## 31. Self-check exercises and answers

### Exercise A — Name containing template braces

A user sets `displayName = "{{ 2 + 3 }}"` in a form. The API sends a welcome email.

**Answer:** When a field is plaintext, bind it strictly as **data** into a server-owned template rather than passing it to a compiler. Enforce context-appropriate HTML/email output encoding while keeping template syntax immutable.

### Exercise B — Small output, high CPU

A template loops thousands of times without printing anything; `maxOutputBytes` never triggers.

**Answer:** Output caps do not meter compute. Enforce step/iteration limits and CPU/wall-time isolation rather than capping HTML size alone.

### Exercise C — Huge output checked too late

The app calls `render()`, gets a 200 MB string, and then checks `len(result) > max`.

**Answer:** Memory was already allocated. Use a bounded writer/streaming inside an isolated worker, preflight cardinality caps, and abort before publishing.

### Exercise D — Jinja2 with autoescape enabled

A user-authored Jinja2 template drives heavy computation; a developer claims "`autoescape=true` protects us."

**Answer:** Autoescaping addresses HTML injection, not CPU, memory, or loops. Require restricted sources/AST/helpers and render budgets.

### Exercise E — Looping over a generator

A service validates `len(items)`, but `items` is a lazy generator without a length, so code materializes it all to count.

**Answer:** That can exhaust memory before validation. Fetch bounded rows from the DB/producer, stream under caps, or iterate up to `max+1` and stop/reject.

### Exercise F — Include cycle

Template A includes B; B includes A.

**Answer:** Reject cycles and excess depth in the dependency graph before rendering; enforce runtime include budgets and process isolation.

### Exercise G — Partial with its own budget

Parent includes child 200 times; child has `maxSteps=1000`, so each call passes.

**Answer:** Share a single total render budget across parent and children; never reset quotas per include.

### Exercise H — Filter querying the database

A template iterates 100 users and calls `getBalance(user.id)` on each item.

**Answer:** Classic N+1 DB amplification. Batch/prefetch in the service, enforce query caps and tenant authz, and remove arbitrary DB helpers from templates.

### Exercise I — Client timeout after 2 seconds

The browser closes the request, yet server CPU stays at 100% for 30 seconds.

**Answer:** Client timeouts do not cancel synchronous renders. Propagate cancellation or let a supervisor terminate isolated workers and verify lifecycles.

### Exercise J — JavaScript `Promise.race`

A developer wraps `Promise.race(renderSync(), delay)` assuming CPU work is aborted.

**Answer:** Synchronous calls run immediately before `Promise.race` even awaits, and timers cannot preempt a blocked event loop. Isolate into workers/processes with real quotas.

### Exercise K — Worker OOM

API and renderer share a process; renderer OOMs and drops all API requests.

**Answer:** Failure domain is too wide. Move to separate processes/containers with memory caps, supervisors, cleanup, and zero partial artifacts.

### Exercise L — One tenant creates 100 small previews

Each preview stays below resource caps, yet queues grow and other tenants time out.

**Answer:** Per-render caps alone fail under concurrency. Add per-tenant concurrency/rate limits, bounded queues, fairness, global capacity caps, and backpressure.

### Exercise M — Raw template as cache key

Every request sends unique text, and the cache retains compiled sources forever.

**Answer:** Cache/cardinality DoS. Use server-owned template IDs/versions, bounded entries/bytes, quotas, and eviction.

### Exercise N — Cross-tenant cache leak

Tenant B receives cached HTML rendered for Tenant A.

**Answer:** Authorization/data isolation failure. Scope cache keys by tenant, resource, and permissions where needed; enforce authz per request, not just output size.

### Exercise O — HTML-to-PDF fetches remote images

An invoice includes a user-entered logo URL and the converter hits an internal host.

**Answer:** SSRF/egress boundary failure. Use approved asset IDs, fetcher policies + network sandboxes, and render resource limits.

### Exercise P — Very long PDF

A valid input has thousands of rows and the PDF converter runs out of memory.

**Answer:** Enforce report pagination, page/row caps, background workers, memory/CPU/file budgets, and atomic publishing—never just add RAM.

### Exercise Q — Canceled job leaves temp files behind

A render job times out and leaves temporary PDFs on storage.

**Answer:** Cleanup/retention bug. Ensure supervisors clean up temp storage, enforce temp quotas and lifecycle tests, and never publish partial output.

### Exercise R — Render test never reached the engine

Malformed JSON gets HTTP 400, and the tester logs `RENDER_OUTPUT_LIMIT PASS`.

**Answer:** Wrong boundary tested; the JSON parser rejected it. Feed valid input that reaches the renderer past a low configured output budget and assert exact error/bytes.

### Exercise S — Fake writer test covers only the negative path

The test never calls the template generator and asserts only that output is empty.

**Answer:** False PASS. Positive controls must render valid data and verify byte outputs; negative paths must actually write through the sink.

### Exercise T — LLM proposes disabling limits

Model output includes `{"disableRenderLimits":true}`.

**Answer:** Model output is untrusted data; server-owned policy sets limits, never client/model flags. Strict schemas strip or reject unknown fields.

### Exercise U — Regex denial on names

A developer blacklists `'` and `<` in Vietnamese names to stop SSTI/DoS.

**Answer:** Does not fix template compilation or loops while corrupting valid user data. Bind values, use safe output encoding, and enforce compute budgets.

### Exercise V — DB query cap enforced only in HTTP layer

HTTP requests are capped, yet queue workers render through a separate method lacking quotas.

**Answer:** Both services and workers must enforce resource limits and authorization; controller-only checks invite bypasses.

### Exercise W — Template fails after sending email

The system sends an email before final render validation finishes, then sees output exceeded maximums.

**Answer:** Broken side-effect ordering. Render and validate outputs completely before sending; enforce recipient authz and idempotency.

### Exercise X — OOM turns into a retry storm

Workers restart and endlessly retry the same failing template.

**Answer:** Quarantine deterministic/quota failures, use bounded retries with backoff, DLQs, circuit breakers, and root-cause triage.

### Exercise Y — "100% tests PASS" using tiny files

All tests use 1–3 items while production renders 500,000 rows.

**Answer:** Missing boundary, property, and concurrency tests. Test quotas with low configured caps in unit suites and synthetic size-class tests in performance labs.

### Exercise Z — Source upload blocked, yet cached version still runs

Untrusted custom templates are disabled, yet a previously compiled cached version still renders via a legacy path.

**Answer:** Invalidate scoped caches, guard **service capabilities** rather than only upload routes, and audit legacy, admin, and worker paths.

## 32. Code review and operations checklist for Template resource limits

### A. Template source and privileges

- [ ] Server-owned templates, user-authored templates, and LLM-generated text are clearly separated.
- [ ] Plaintext fields are never compiled/evaluated as template sources.
- [ ] Users select only allowlisted `templateId`s unless custom authoring is required.
- [ ] Custom authoring has dedicated roles/capabilities, review, and versioning.
- [ ] Raw host objects, ORM entities, and filesystem/process/network APIs are never exposed.
- [ ] Filters, helpers, and custom tags are server-registered with narrow permissions.
- [ ] Template IDs and partial paths never map directly to arbitrary filesystem paths.
- [ ] Template sources and compiled artifacts carry owner/tenant ACLs and provenance.
- [ ] Engine, library, runtime, and plugin versions are documented.
- [ ] Engine sandboxes are treated as **partial** defense, not resource quotas.

### B. Input, AST, and context

- [ ] Raw bodies and template sources enforce byte limits prior to parsing.
- [ ] Parsers enforce depth, node, tag, and expression quotas for custom sources.
- [ ] Unneeded dynamic evaluation, imports, macros, and helpers are disabled.
- [ ] Template include graphs are acyclic or follow bounded recursion policies.
- [ ] Max include depth and total includes are enforced across partials.
- [ ] Context DTOs enforce strict types, reject unknown fields, and cap field sizes.
- [ ] Collections use bounded queries/page sizes prior to rendering.
- [ ] Lazy generators are never materialized unboundedly just to count items.
- [ ] Nested objects/relations flatten into immutable view models.
- [ ] Valid Unicode text and punctuation preserve semantic fidelity.
- [ ] Context enforces tenant/object authorization before rendering.
- [ ] LLM/tool/remote inputs cannot set `disableLimits` or `trusted=true`.

### C. Runtime/resource budgets

- [ ] Per-render wall deadlines have explicit owners and monitoring.
- [ ] CPU quotas are enforced for high-risk rendering.
- [ ] Worker memory/RSS limits avoid sharing failure domains with core APIs when risky.
- [ ] Runtime step/iteration budgets are enforced where supported by engines/DSLs.
- [ ] Per-helper, DB, and network call counts and timeouts are capped.
- [ ] Budgets are shared across nested loops, includes, partials, and helpers.
- [ ] Output bytes are capped at the render sink **before publishing**.
- [ ] Giant single chunks and intermediate allocations are caught by OS memory caps.
- [ ] File/temp/page/attachment quotas apply to PDF/email/exports.
- [ ] Worker processes enforce FD, PID, network, and FS restrictions where needed.
- [ ] Cancellation/timeouts genuinely interrupt work or terminate workers.
- [ ] Failures, cancels, and OOMs clean up and release slots cleanly.
- [ ] No unrestricted render fallback triggers when budgets trip.

### D. Queues, concurrency, and caching

- [ ] Admission checks capacity before costly compilation/rendering.
- [ ] Global and per-tenant concurrency quotas hold across **all replicas**.
- [ ] Queue depth, wait time, and job TTLs are capped.
- [ ] Fair scheduling and bulkheads protect tenants and critical services.
- [ ] Retries/backoff are bounded; deterministic budget violations never cause retry storms.
- [ ] Job IDs, idempotency, cancellation, and workflow state machines are explicit.
- [ ] Workers re-check actor/resource permissions at execution time if required by policy.
- [ ] Template compile caches bound entries, bytes, and TTLs.
- [ ] Cache keys are server-owned and scoped by tenant, version, and engine options.
- [ ] Source/config updates invalidate relevant caches cleanly.
- [ ] Rendered output caches never leak private data across tenants.
- [ ] Autoscaling enforces max capacity and cost guardrails.

### E. Context and output security

- [ ] HTML text, attributes, URLs, JS, and CSS apply context-appropriate output protection.
- [ ] Plaintext never enters `innerHTML` or raw helpers.
- [ ] Rich HTML passes a reviewed sanitizer policy.
- [ ] External assets in HTML/PDF follow URL/SSRF/egress policies.
- [ ] PDF converters do not run unrestricted scripts or network access unnecessarily.
- [ ] CSV exports preserve record/cell integrity and spreadsheet-formula policies.
- [ ] Partial outputs/artifacts never publish on render failure.
- [ ] Emails send only after rendering, approval, and recipient authorization.
- [ ] Unneeded secrets are absent from render contexts and worker environments.
- [ ] Logs and errors never echo raw templates, queries, credentials, or PII.

### F. Testing, telemetry, and recovery

- [ ] Positive controls cover valid renders.
- [ ] Input size/type/list caps are tested with rejection-before-render assertions.
- [ ] AST/include/loop/step budgets are tested in sandboxes.
- [ ] Output caps are tested with exact UTF-8 bytes without splitting characters mid-sequence.
- [ ] Worker timeout/OOM tests prove failure isolation.
- [ ] Zero partial publish, cleanup, and no-retry-storm assertions exist.
- [ ] N+1 query and network helper budgets have integration tests.
- [ ] Per-tenant concurrency, fairness, and cache exhaustion are tested.
- [ ] Browser DOM, HTML output, and remote asset tests run where relevant.
- [ ] User-authored template tests include expression-like data and benign quoted examples.
- [ ] Parser-only rejections are not miscounted as renderer quota PASS results.
- [ ] Metrics cover wall time, CPU, RSS, output, cache, queue, and worker lifecycles.
- [ ] Alert severities, owners, runbooks, and rollbacks are defined.
- [ ] Engine/runtime upgrades re-run regression suites and invalidate caches.
- [ ] Runtime PASS is reported only when tests actually ran in the target environment.

## 33. Process for rolling out resource limits into a live system

### Phase 1 — Inventory and trust classification

1. List HTTP endpoints, queue workers, cron jobs, email/PDF/export renderers, and template engines.
2. Classify sources: app-owned, admin-reviewed, or untrusted user-authored.
3. Inventory all helpers, filters, custom tags, imports/includes, and remote asset loading.
4. Identify contexts holding lazy ORM relations or third-party/LLM data.
5. Document actor/template/tenant permissions and shared deployment regions.

**Output:** source-to-render-to-sink map and risk tiers per operation.

### Phase 2 — Performance and resource baseline

1. Measure input/context size distributions.
2. Measure render p50/p95/p99 durations, peak CPU, peak RSS, and output bytes.
3. Measure cache hit/miss/entry bytes, queue depth, and worker saturation.
4. Count helper, database, and network calls per render.
5. Separate small previews from large exports/PDFs.
6. Record baselines per template class without logging sensitive raw content.

**Output:** business-informed budgets and headroom; never copy example limits blindly.

### Phase 3 — Block data→source injection

1. Migrate APIs to server-owned `templateId` where possible.
2. Pass only typed values via context.
3. For custom sources, enforce restricted DSL/AST validation and permissions.
4. Disable/restrict unsafe expressions, reflection, and side-effecting helpers.
5. Keep output escaping/sanitization independent of compute limits.

**Output:** zero paths letting untrusted data reach full-power compilation outside policy.

### Phase 4 — Layered budgets

```mermaid
flowchart TD
    A["Transport input cap"] --> B["Typed schema + source ownership"]
    B --> C["AST/dependency/complexity policy"]
    C --> D["Admission / tenant concurrency"]
    D --> E["Isolated render worker"]
    E --> F["CPU/RSS/wall/step/helper limits"]
    F --> G["Bounded output writer"]
    G --> H["Validate + atomic artifact publish"]
    E --> I["On quota failure: abort + cleanup"]
```

Early rejection sheds load; runtime isolation contains blast radius if estimators/rules miss an edge case.

### Phase 5 — Side effects and external dependencies

- Prefetch DB data under tenant/permission scopes and bounded queries.
- Route remote assets through approved asset/egress services.
- Enforce recipient, attachment, URL, page, and file limits for email/PDF.
- Ensure render failures never trigger send/publish.
- Scope cache keys and invalidation by tenant and version.
- Enforce backpressure and queue retry policies.

### Phase 6 — Staging, canary, and CI gates

- Unit tests for schemas, ASTs, writers, and budget counters.
- Integration tests for worker timeouts, OOMs, cancellations, and cleanup.
- Load tests with synthetic fixtures and resource caps.
- Cross-tenant fairness, cache cardinality, and authz tests.
- Output fidelity and HTML escaping tests.
- Canaries per template class/tenant/region with rollback plans.
- Alerts on quota breaches, worker health, and capacity.
- Re-run regressions and audit helpers on engine upgrades.

### Phase 7 — Maintenance, review, and incidents

- Review new templates/helpers for risk and cost.
- Require owners, expiries, and approvals for budget exceptions.
- Track p99, OOM, CPU, cache, and queue trends.
- Triage false positives where legitimate requests hit quotas.
- Disable abused capabilities/sources while preserving evidence.
- Never raise budgets just to silence errors without root-cause verification.
- Fix anti-patterns in code and add minimized regression fixtures.

## 34. Sample `RenderPolicy` and decision contract

A clean design passes a **server-owned policy** and **typed command** to the renderer, never letting clients choose quotas.

```typescript
type RenderPolicy = Readonly<{
  templateTier: "server-owned" | "reviewed-custom";
  maxInputBytes: number;
  maxItems: number;
  maxOutputBytes: number;
  wallDeadlineMs: number;
  maxActivePerTenant: number;
  allowExternalFetch: false;
}>;

type RenderCommand = Readonly<{
  templateId: string;
  actorTenantId: string;  // derived from trusted server context
  variables: {
    displayName: string;
    itemTitles: string[];
  };
}>;
```

**This is an illustrative type contract.** TypeScript types do not enforce shapes at runtime. Input parsers must validate fields, and server authorization must resolve `templateId` and actor tenant. `RenderPolicy` must load from trusted configuration, never from `req.body.policy`.

### 34.1. Pseudocode workflow

```text
function renderOperation(actor, rawRequest):
    command = parseStrictCommand(rawRequest)
    policy = lookupServerPolicy(actor, command.templateId)

    authorize(actor, command.templateId, "preview")
    verifyAllowedTemplateTier(policy)
    validateContextShapeAndSize(command.variables, policy)

    if not capacityAvailable(actor.tenant, policy):
        return safeCapacityError

    reserveTenantCapacity()
    try:
        worker = startIsolatedWorker(policy)
        result = worker.render(
            approvedTemplateId=command.templateId,
            context=command.variables,
            sharedBudget=policy
        )
        verifyOutputBytesAndFormat(result, policy)
        return publishOrRespondAtomically(result)
    finally:
        releaseCapacityAndCleanupWorker()
```

Production also requires transaction/idempotency handling, cancellation races, artifact scoping/expiry, real OS CPU/RSS limits, network policies, and structured telemetry. Pseudocode does not prove the system has been tested.

### 34.2. Decision tree on render request

```mermaid
flowchart TD
  A["Render requested"] --> B{"Template ID & source trusted?"}
  B -->|"No"| X["Deny / require reviewed DSL"]
  B -->|"Yes"| C{"Actor + context schema allowed?"}
  C -->|"No"| X
  C -->|"Yes"| D{"Input / AST / data budget pass?"}
  D -->|"No"| Y["Reject before render"]
  D -->|"Yes"| E{"Capacity available?"}
  E -->|"No"| Z["429/503 or bounded queue"]
  E -->|"Yes"| F["Isolated render with runtime budget"]
  F --> G{"Complete and output within quota?"}
  G -->|"No"| H["Abort + cleanup; no publish"]
  G -->|"Yes"| I["Context-safe serialize + atomic publish"]
```

When `E` or `F` fails, never fall back to an unrestricted engine. Raising budgets for business-critical reports is a **change-management decision** requiring scoped resource isolation and dedicated tests.

## 35. Review invariants

| Invariant | How to prove |
|---|---|
| User text never becomes template source | Source ownership / typed binding tests |
| Only authorized templates are used | Actor/template/tenant authorization tests |
| Context has bounded size | Schema/depth/list/byte cap tests |
| AST/include complexity is finite | AST/dependency analyzer tests |
| Runtime work is finite | Step/CPU/wall quotas + isolation |
| Output always has an upper bound | Bounded writer / size / page limits |
| Expensive helpers cannot amplify infinitely | Helper/query/network call budgets |
| Renderer cannot take down the entire API | Isolated worker failure tests |
| One tenant cannot monopolize capacity | Per-tenant rate/concurrency/fairness |
| Caches cannot grow unboundedly | Bounded entries/bytes/eviction tests |
| Caches never leak cross-tenant data | Scoped keys and authz tests |
| Failed renders never publish partial output | Atomic commit / zero partial artifact assertions |
| Timeouts lead to real cleanup | Supervisor lifecycle / worker telemetry |
| Retries do not amplify DoS | Bounded retries, invalid-job quarantine |
| HTML/PDF/email stay syntactically safe | Context encoding / SSRF / recipient policies |
| Logs never leak input | Redacted structured telemetry |
| Post-incident re-enable has rollback | Canary + approvals + monitoring gate |

### 35.1. Layered risk expression

A simple mental model:

```text
Resource risk =
  exposure
  × work amplification per request
  × concurrency
  × downstream fan-out
  × failure-domain breadth
```

This is **not a formal quantitative equation**, as factors lack matching units; it guides design questions. Shrink each factor via authz/admission, bounded data/AST/steps, quotas, batched helpers, and worker isolation.

### 35.2. Dual protection for data and performance

A template can simultaneously:
- Have zero SSTI because source is fixed.
- Have proper HTML encoding so zero XSS.
- Yet still cause DoS by looping over 1 million items.

Or:
- Stay under every CPU/output limit.
- Yet still leak secrets because a helper read unauthorized data.

Therefore reviews must separate **input/source trust**, **authorization**, **sink-specific encoding**, and **resource limits**. Passing one layer never implies the others pass.

## 36. Summary of architectural choices

| Scenario | Preferred choice |
|---|---|
| Simple notification | Server-owned template + typed variables + bounded output |
| Custom customer-branded email | Restricted DSL, reviewed templates, tenant quotas |
| Public preview endpoint | Strict input limits, rate/admission, isolated rendering where needed |
| Multi-row report | Paginated data, batch prefetch, background job quotas |
| HTML-to-PDF | Sandboxed converter, local approved assets, page/file/egress limits |
| AI-generated message | Bind LLM text as data, never compile as template source |
| Many template versions | Bounded tenant-scoped compilation cache |
| Slow/suspicious helper | Remove side effects; typed pure helpers with budgets |
| Template parser/worker outage | Fail-safe disabled/degraded mode, no unsafe fallback |
| Unexpected OOM/DoS | Isolate affected capability, preserve evidence, fix and test |

## Takeaways

**Template resource limits** govern **both syntactic structure and execution cost**: input/source sizes, AST/depth/includes, loop/step/helper calls, CPU/wall time, memory, output bytes, file/network/DB I/O, queue/cache/concurrency, and renderer/PDF/email adapter resources. Each limit addresses a specific risk; **no single timeout, autoescape setting, sandbox, or regex replaces all the others**.

First, keep **template sources application-controlled** and pass user values strictly as **data** through typed contexts. Where products require user-authored templates, enforce a **DSL/AST allowlist**, withhold powerful runtime objects and helpers, and run inside **isolated workers** with OS/resource limits. Count output bytes before publishing, cap collections/iterations at the data source, batch expensive helpers, enforce per-tenant queue/cache/concurrency quotas, and ensure cancellations genuinely clean up resources.

**Tests must prove exact boundaries:** valid renders produce expected output; invalid sources/contexts reject before compile; runtime budgets stop work inside sandboxes; zero partial email/file/network artifacts leak; and other workers/tenants stay served. Track peak CPU/RSS, wall p99, output sizes, queues, caches, retries, and lifecycles—distinguishing parser rejections, quota rejections, worker terminations, and confirmed artifact publications.

**Final invariant:** a valid input or template **must never consume unbounded resources, starve other tenants, promote data into unauthorized code/templates, or leave unchecked side effects**—even across loops, includes, filters, DB helpers, background workers, PDF converters, caches, or AI-generated content.
