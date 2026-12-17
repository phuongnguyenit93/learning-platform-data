# Path, Context, and Field Sensitivity

When a SAST tool detects user data flowing to a dangerous function, the next question is usually: **can that data flow actually happen?** The answer depends on the precision of the static analysis model. Three key concepts are **path sensitivity**, **context sensitivity**, and **field sensitivity**.

In the **DEVSECOPS_SAST_DAST** module, we learn how to distinguish SAST from DAST, select techniques by risk, read evidence and handle false alerts, and integrate Semgrep, CodeQL, and OWASP ZAP into CI/CD. This lesson belongs to the **SAST Mechanisms** chapter: helping you understand why an analysis query might report an infeasible path or miss a dangerous one, and how to verify against source code and tests on the running application.

After this lesson, you can:

- Explain the three dimensions—path-sensitive, context-sensitive, and field-sensitive—independently.
- Distinguish them from **flow sensitivity**, **interprocedural analysis**, **taint tracking**, and paths displayed in CodeQL reports.
- Analyze examples with conditional branches, functions called from multiple sites, and objects holding both safe and untrusted fields.
- Identify common causes of **false positives** and **false negatives** stemming from analysis approximations.
- Evaluate Semgrep and CodeQL findings, verify with appropriate tests, and organize effective checks in CI/CD.

## 1. Foundation: What Does SAST Model?

**SAST (Static Application Security Testing)** analyzes source code or program artifacts without operating the entire application to observe responses like DAST. Many SAST tools leverage syntactic structures, control-flow graphs, call graphs, and **data-flow analysis** to recognize potentially risky behaviors.

When checking injection or XSS, a common interpretation is **taint analysis**: tracking the influence of an untrusted data source to a potentially dangerous consumption point.

| Component | Meaning | Example |
|---|---|---|
| **Source** | Origin of data that others may control or that is untrusted | Request query/body, cookies, external messages |
| **Propagation / flow step** | Assignment, parameter passing, function call, string concatenation, or operation preserving/spreading data influence | Variable `a` passed to `b`, returned from helper, written to object property |
| **Sink** | Operation that can be dangerous if data is not handled properly | Building SQL queries, rendering unescaped HTML, executing OS commands |
| **Sanitizer / barrier** | Processing or check that removes risk **for a specific sink kind and context** | Context-appropriate HTML output escaping, parameterized SQL queries |
| **Guard** | Condition deciding whether a branch containing a sink can be reached | Value check, role check, early return when data is invalid |
| **Finding** | Alert inferred by the tool for a rule violation or suspicious flow | Source can potentially reach sink without a recognized barrier |

Here **tainted** does not mean data already contains an attack payload. It means the data *may* be controlled by an untrusted entity.

Server-side JavaScript example:

~~~javascript
function findUser(req, db) {
  const name = req.query.name; // Source: query parameter
  const sql = "SELECT * FROM users WHERE name = '" + name + "'";
  return db.query(sql); // Sink: concatenated query
}
~~~

The code illustrates SQL injection risk if the query API executes SQL concatenated from input. The appropriate fix is usually **parameterized queries** supported by the driver/ORM, rather than arbitrarily stripping a few special characters.

In static analysis, the tool builds an abstract model of values and possible data transfers. The model may be intentionally conservative to avoid missing risks, sometimes accepting many **paths possible in the model that never occur in actual execution**.

### 1.1. Data-Flow Graph and Control-Flow Graph

Two graphs are commonly used together:

- **Control-flow graph (CFG):** describes statements and branches that can execute next.
- **Data-flow graph:** describes values or data influences that can transfer across expressions, variables, parameters, object fields, and functions.

~~~mermaid
flowchart LR
    S["Source: request.query"] --> A["Assigned to variable"]
    A --> B["Passed through helper"]
    B --> C["Field write / read"]
    C --> D{"Branch leading to sink?"}
    D -- "Possible" --> E["Sink: HTML / SQL / shell"]
    D -- "Impossible" --> F["No exploitable flow on this branch"]
~~~

A graph having an edge connecting source to sink **does not by itself prove** that all branch conditions are compatible. That is why path sensitivity matters.

### 1.2. Three Sensitivity Dimensions Are Three Distinct Questions

| Analysis dimension | Main question | If analysis is insufficiently sensitive |
|---|---|---|
| **Path sensitivity** | Can the conditions of branches leading to the sink hold simultaneously? | Wrongly combines mutually exclusive branches into a feasible flow |
| **Context sensitivity** | Which **call site** of the function does this value belong to? | Mixes inputs and outputs from different call sites |
| **Field sensitivity** | Which **field** of an object/record does the data affect? | Treats the whole object as tainted when only one field is affected |

The three dimensions can appear independently or together in one engine. A tool capable of interprocedural analysis does **not automatically** distinguish every call context, branch condition, or object field accurately.

## 2. Path Sensitivity

**Path-sensitive analysis** uses condition information to separate execution paths across branches. The goal is avoiding concluding a bug from a sequence of statements whose actual conditions make that sequence **impossible to execute in a single run**.

### 2.1. Example: Two Mutually Exclusive Branches

Consider browser JavaScript:

~~~javascript
const params = new URLSearchParams(window.location.search);
const mode = params.get("mode");

let title;
if (mode === "fixed") {
  title = "System notice"; // Constant value, trusted in this example
} else {
  title = params.get("title");  // URL-controlled value
}

if (mode === "fixed") {
  document.getElementById("headline").innerHTML = title;
}
~~~

There are two notable paths here:

| Condition | Value of `title` | Reaches `innerHTML`? | Assessment in example |
|---|---|---|---|
| `mode = fixed` | Constant string | Yes | No flow from query `title` to sink |
| `mode != fixed` | Query `title` | No | Untrusted data does not reach this sink |

A **path-insensitive** analysis may compute `title` at the merge (join) point as “constant string **or** query data”. It then sees `innerHTML = title` and reports a potential XSS flow because it failed to retain the relationship between `title`'s value and `mode === "fixed"`.

Path-sensitive analysis recognizes:

- The branch assigning user-controlled data requires `mode !== "fixed"`.
- The branch executing the sink requires `mode === "fixed"`.
- These two conditions cannot hold simultaneously in normal single execution.

Thus, within the snippet and stated assumptions, **there is no path from query `title` to `innerHTML`**; an alert caused by merging the two branches is a **false positive** candidate.

**Engineering and maintenance note:** using `textContent` instead of `innerHTML` is still preferable when only displaying text. A small edit to conditions or assignment logic could turn safe example code into a real risk.

### 2.2. Representing Path Conditions

For the example program, the suspicious path simultaneously requires:

~~~text
mode != "fixed"    // for title to receive URL data
AND
mode == "fixed"    // to execute innerHTML = title
~~~

The expression above is **contradictory**. Some techniques use symbolic execution, constraint solving, or other logic models to refute infeasible paths. Real analyzers often combine approximations and time limits; **path-sensitive does not mean solving every condition of every program exactly**.

### 2.3. Compatible Branches: Do Not Dismiss the Alert

Change the final condition:

~~~javascript
if (mode !== "fixed") {
  document.getElementById("headline").innerHTML = title;
}
~~~

When `mode !== "fixed"`, `title` comes from the query and enters `innerHTML`. This is a feasible path under the example logic; without appropriate safeguards, investigate XSS.

**Lesson:** path sensitivity helps reduce false alerts when conditions are incompatible, yet should not be used to “prove safety” if dynamic behavior exists via callbacks, concurrency, aliasing, frameworks, or unmodeled branches.

### 2.4. Guards and Sanitizers Are Not Identical

Consider a backend handler:

~~~javascript
function handle(req, res) {
  const name = req.query.name;
  if (typeof name !== "string" || name.length > 40) {
    return res.status(400).end();
  }
  res.send("<h1>" + name + "</h1>");
}
~~~

The guard checks **type** and **length** yet **does not ensure HTML safety**. Path-sensitive analysis can prove the sink is reached only when `name` is a short string; it **must not** treat that as equivalent to context-appropriate HTML escaping.

A barrier is meaningful only when it eliminates risk for the evaluated sink class. For example, SQL parameterization prevents SQL injection via how queries are built, yet does not automatically make the same value safe when inserted into HTML; HTML text escaping is also not a universal sanitizer for SQL, file paths, or shell commands.

### 2.5. Why Cannot Every Path Be Preserved?

If a function has multiple independent conditions, theoretical path counts can explode rapidly. With $n$ independent binary conditions, up to **$2^n$ combinations** can exist. Loops, recursion, async operations, and library interactions make exhaustive path tracking even costlier.

Engines typically use depth bounds, state merging, function summaries, or approximations to keep analysis time practical. This is a **performance–precision trade-off**, not a guarantee that a tool with a path-sensitive algorithm reports with 100% accuracy.

## 3. Context Sensitivity

In static analysis, **context sensitivity** primarily refers to the **calling context of a function invocation**: where the same function is called from, with which inputs, and along which call chain. This is **not** “HTTP context” such as cookies, logged-in user, or URL path, though HTTP attributes may be modeled as data.

### 3.1. Example: One Helper, Two Different Calls

~~~javascript
function passthrough(value) {
  return value;
}

function handle(req, res) {
  const untrusted = passthrough(req.query.title);
  const trusted = passthrough("System notice");

  // Application only uses result from the second call.
  res.send("<h1>" + trusted + "</h1>");
}
~~~

The `passthrough` function is called twice:

- Call A receives query data; return value is `untrusted`.
- Call B receives a constant string; return value is `trusted`.

An **overly coarse context-insensitive** analysis may describe **all return values of `passthrough`** under one abstract value. Since query data passed through the function once, it infers `trusted` may also be tainted and flags `res.send`.

A **context-sensitive** analysis preserves the relationship between calls: return value for A corresponds to input A; result for B corresponds to input B. In the example, the sink only uses result B, so **no source from query reaches the sink**.

| Calling context | Input to `passthrough` | Output | Used at sink? |
|---|---|---|---|
| Call site A | `req.query.title` | Potentially untrusted | No |
| Call site B | Constant string | Constant string | Yes |

Conversely, if changed to `res.send("<h1>" + untrusted + "</h1>")`, a real suspicious flow appears and must not be ignored.

### 3.2. How Does Interprocedural Differ from Context-Sensitive?

**Interprocedural analysis** can track flows across function boundaries. **Context-sensitive analysis** refines that tracking to separate distinct calling circumstances.

An engine may:

1. Analyze only within the same function (**intraprocedural**): skip or approximate helper calls.
2. Analyze interprocedurally yet **context-insensitively**: traverse helpers yet potentially merge results across call sites.
3. Analyze interprocedurally with **context sensitivity**: retain call-site or call-string info to a certain degree.

**Having interprocedural analysis does not mean infinite context sensitivity.** An engine may distinguish one call site yet merge after two or three levels, or apply only to non-dynamic calls.

### 3.3. Approaches to Bounding Context

Several approaches in program analysis research/tooling:

- **Call-site sensitivity:** analyzes a function per call site.
- **Call-string sensitivity:** tracks a sequence of recent calls, sometimes denoted **k-call-site** or **k-CFA** depending on model.
- **Object sensitivity:** in object-oriented systems, distinguishes by receiver object or allocation context.
- **Function summaries:** records input–output relations for reuse across call sites, attempting to avoid mixing unrelated calls.

Do not infer from commercial feature names that an engine uses an exact algorithm variant above, or assume all languages are analyzed identically. Check documentation for **version, engine, rules, and library models**.

### 3.4. Callbacks, Interfaces, and Dynamic Dispatch

In JavaScript/TypeScript, Java, C#, or similar systems, a function name may not point to a fixed implementation at analysis time:

~~~javascript
function transform(value, fn) {
  return fn(value);
}

const a = transform(req.query.title, value => value);
const b = transform("Hello", value => value.toUpperCase());
~~~

To know the result, analysis must determine **which callback `fn` actually points to at each call site**. Merging all callbacks can create false flows; skipping dynamic callbacks can miss real flows.

Similar issues arise with polymorphism, reflection, dependency injection, or libraries without source/models. Therefore, triage must inspect actual calls, not just function names in a path.

## 4. Field Sensitivity

**Field-sensitive analysis** distinguishes **individual properties or fields of an object, record, or data structure**. The question is: does untrusted input flowing into `record.fieldA` cause `record.fieldB` to be treated as untrusted?

### 4.1. Example: Object with Two Different Fields

~~~javascript
function renderCard(req, element) {
  const card = {
    trustedTitle: "Notice",
    submittedTitle: req.query.title
  };

  element.innerHTML = card.trustedTitle;
}
~~~

Request data sits in `card.submittedTitle`, whereas the sink reads `card.trustedTitle`, a constant. Under a **field-sensitive** model, the two fields are tracked separately and no flow goes from `req.query.title` to `innerHTML` in the example.

A **field-insensitive** model may merge all fields into an abstract state “object `card` contains tainted data”, then emit a false alert when `card.trustedTitle` is read.

If changed to:

~~~javascript
element.innerHTML = card.submittedTitle;
~~~

untrusted data genuinely enters the sink; **field sensitivity must preserve this flow**. An appropriate fix for plain-text display is `element.textContent = card.submittedTitle`, or context-appropriate encoding/sanitization when HTML is genuinely needed.

### 4.2. Access Paths to Fields

Objects can be nested across multiple levels:

~~~javascript
const documentModel = {
  owner: {
    publicName: req.query.displayName,
    role: "viewer"
  },
  report: {
    template: "default"
  }
};
~~~

A sufficiently precise analysis can distinguish **access paths**:

- `documentModel.owner.publicName` holds untrusted data.
- `documentModel.owner.role` is a constant in the example.
- `documentModel.report.template` is another field, unaffected by the assignment above.

Some analysis libraries set an **access-path length limit** to balance performance. For deeply nested objects, the engine may merge fields at distant depths. Do not expect analysis to retain every property of every object indefinitely.

### 4.3. Fields, Array Elements, and Map Keys Are Related Yet Distinct

~~~javascript
const values = ["ready", req.query.payload];
const first = values[0];
const second = values[1];
~~~

Distinguishing `values[0]` and `values[1]` requires **element/index** precision. This is not completely identical to field sensitivity for objects with fixed property names.

With **Maps**, **dictionaries**, dynamic array indices, or computed properties, resolving keys may depend on runtime:

~~~javascript
const key = req.query.key;
const selected = record[key];
~~~

If `key` is not statically known, analysis may have to assume multiple fields could be read. Over-broad guessing causes false positives; under-guessing causes false negatives.

### 4.4. Aliasing and Mutation: Same Object, Multiple Names

~~~javascript
const card = { trustedTitle: "Welcome", submittedTitle: "x" };
const alias = card;
alias.submittedTitle = req.query.title;

element.innerHTML = card.submittedTitle;
~~~

`alias` and `card` point to the same object. Despite different variable names, the assignment through `alias` affects the field read from `card`. Analysis must model **aliasing/heap mutation** to avoid missing the flow.

Field sensitivity does not guarantee accurate alias modeling. A tool might:

- Distinguish fields yet miss propagation through dynamic aliases.
- Merge objects from multiple allocation sites, creating false positives.
- Miss side effects of external libraries if suitable summaries are absent.

### 4.5. “Field” Does Not Mean Database Column Name

Field sensitivity here primarily refers to **object/record fields in the program's memory model**. Sophisticated models may extend to collection elements or serialized data, yet having columns `role` and `name` in a SQL table does not automatically mean SAST distinguishes every runtime effect per column. SQL, ORMs, serializers, and data mappers require dedicated models.

## 5. Further Distinctions: Flow Sensitivity, Alias Sensitivity, and Start–End Points

The three dimensions above are often confused with other concepts.

### 5.1. Flow Sensitivity: Respecting Statement Order

~~~javascript
let value = req.query.title;
value = "Static";
element.innerHTML = value;
~~~

**Flow-sensitive analysis** knows the second assignment overwrites the prior value before reaching the sink, so the value on the final line is a constant in the example.

**Flow-insensitive analysis** may see `value` assigned query data somewhere in the function and still treat it as tainted at the sink. This case mainly concerns **assignment order**, without requiring contradictory branches, call sites, or fields.

### 5.2. Comparison Table of Precision Dimensions

| Term | What does it distinguish? | Example issue |
|---|---|---|
| **Flow-sensitive** | Statement order and value overwrites | Value was replaced by a constant before sink |
| **Path-sensitive** | Conditions along paths through branches | Sink and tainted assignment sit in incompatible branches |
| **Context-sensitive** | Different calls to the same function | Identity function called once with input, once with constant |
| **Field-sensitive** | Different properties of the same object | `object.raw` is tainted, `object.title` is constant |
| **Index-sensitive** | Different elements of an array/collection | `arr[0]` is clean, `arr[1]` is tainted |
| **Alias/heap analysis** | Which variables point to the same object; mutation via references | `a` and `b` point to the same modified object |
| **Interprocedural** | Whether flows can cross function boundaries | Source in controller, sink in service |

**Core point:** these are related properties that **do not substitute for one another**. A statement-order analysis can still merge incompatible branches. An interprocedural analysis can still conflate calls. A field-sensitive analysis can still miss aliases.

## 6. Synthesis Example: All Three Dimensions in One Endpoint

Suppose a Node.js API receives a display title. The snippet is pedagogical and intentionally leaves one HTML-rendering branch unprotected:

~~~javascript
function wrapTitle(value) {
  return {
    fixedText: "Hello",
    submittedText: value
  };
}

function renderFragment(text) {
  return "<h2>" + text + "</h2>";
}

function route(req, res) {
  const mode = req.query.mode;
  const unsafeCard = wrapTitle(req.query.title);
  const safeCard = wrapTitle("Notice");

  if (mode === "preview") {
    res.send(renderFragment(safeCard.fixedText));
    return;
  }

  if (mode === "submit") {
    res.send(renderFragment(unsafeCard.submittedText));
    return;
  }

  res.status(400).send("Unsupported mode");
}
~~~

**Interpretation along the three dimensions:**

1. **Path sensitivity:** only requests with `mode = submit` run the branch sending `unsafeCard.submittedText` into HTML. The `mode = preview` branch does not use untrusted `title` data.
2. **Context sensitivity:** `wrapTitle` has two call sites, one with `req.query.title` and one with the constant `"Notice"`. Analysis should separate the two results rather than inferring `safeCard` is also tainted.
3. **Field sensitivity:** inside `unsafeCard`, `submittedText` holds the query value; `fixedText` is a constant. Fields must be distinguished to pinpoint where untrusted data resides.

**Real risk per example:** when `mode = submit`, query data can construct HTML through `renderFragment` and `res.send` without proper encoding. Depending on display context and app response, this warrants an XSS check. Using string interpolation to build HTML from untrusted input is a design that should be fixed.

**Remediation:** use auto-escaping templates / context-appropriate HTML escaping or redesign to pass content as text; verify actual responses and add tests for both `preview` and `submit` branches.

### 6.1. Path to Verify

~~~mermaid
flowchart TB
    I["req.query.title (source)"] --> W["wrapTitle: call site A"]
    C["'Notice' (constant)"] --> W2["wrapTitle: call site B"]
    W --> R["unsafeCard.submittedText (field)"]
    W2 --> R2["safeCard.fixedText (field)"]
    M{"mode?"}
    M -- "preview" --> P["renderFragment(safeCard.fixedText)"]
    M -- "submit" --> S["renderFragment(unsafeCard.submittedText)"]
    R --> S
    R2 --> P
    S --> X["res.send(HTML) — sink to inspect"]
    P --> Y["res.send(constant HTML)"]
~~~

The same function name `renderFragment` appears in two contexts. If a report only mentions `renderFragment → res.send` without showing where data came from, which branch it is on, and which field is passed, the reviewer lacks sufficient basis to confirm the alert.

### 6.2. Reasoning Test Matrix

| Input | Executed branch | Data source sent to HTML | Expected |
|---|---|---|---|
| `mode=preview`, `title=any string` | Preview | Constant `safeCard.fixedText` | No `title` source reaches HTML |
| `mode=submit`, `title=plain string` | Submit | `unsafeCard.submittedText` | User flow exists; encoding required |
| `mode=submit`, `title` with synthetic markup characters | Submit | `unsafeCard.submittedText` | Inspect output encoding and browser handling |
| `mode=unknown` | Returns 400 | Constant error message | `title` not used at this sink |

During live verification, send requests only to **authorized staging** with test accounts and data. DAST results on one branch do not represent all remaining branches.

## 7. Impact on False Positives and False Negatives

### 7.1. False Positive: Model Reports a Path That Cannot Occur in Practice

An alert can be a **false positive** when SAST:

- Merges two mutually exclusive branches due to **lack of path sensitivity**.
- Merges return values from two helper calls due to **lack of context sensitivity**.
- Merges clean and tainted fields of an object due to **lack of field sensitivity**.
- Misses an overwrite due to **lack of flow sensitivity**.
- Fails to recognize a valid sanitizer or guard, or uses an inaccurate library model.

However, **do not close a finding simply because the tool is capable of false positives**. Specify why the path is infeasible: which conditions contradict, which call sites differ, which field is actually read, and what test evidence supports it.

### 7.2. False Negative: Real Dangerous Path Is Missed

Increasing sensitivity often reduces certain false alerts, yet **false negatives** can still occur for other reasons:

- **Unmodeled source:** data from message queues, WebSockets, GraphQL, custom request wrappers.
- **Unmodeled sink:** custom helpers building HTML/SQL, ORMs, or bridges to native libraries.
- **Missing propagation:** library returns input-dependent data that the engine assumes is safe.
- **Unrecognized aliasing/mutation:** source passes through a differently named object or dynamic field.
- **Bounded analysis:** call depth, access-path length, timeout, or oversized data limits.
- **Overly broad sanitizer/guard model:** engine trusts data is safe for all sink types, causing missed flaws.
- **Dynamic dispatch/reflection/callbacks:** engine cannot resolve the real call or endpoint.

Separate **lack of sensitivity** from **missing source/sink/flow models**. These are distinct causes with distinct fixes.

### 7.3. Scanner Quality Cannot Be Reduced to “High Sensitivity”

Two engines both labeled “path-sensitive” can still differ in bounds and rules. A low-quality rule can false-alert despite a strong engine; conversely, a narrow rule can be very precise yet miss real variants.

Practical evaluation must check the **exact language, rules/queries, scope, config, library models, runtime, and bug class**.

## 8. Reading a Semgrep/CodeQL Finding Along the Three Dimensions

When encountering an alert, clarify **which flow the tool inferred** and **what conditions are needed for that flow to happen**.

### 8.1. Minimal Review Record

| Question | Evidence to find |
|---|---|
| Where is the source? | Expression receiving data, who can control the data |
| Where is the sink? | Executing function or render point and usage context |
| Is there an appropriate sanitizer? | Data handling lies **on the exact path**, effective for the exact sink |
| Which branches affect reachability? | `if/else` conditions, `return`, `throw`, feature flags |
| Which helper calls appear? | Call sites, specific arguments, return values |
| Which fields are written/read? | Field names, object identity, aliasing, mutation |
| Are there paths through external libraries? | Library models, callbacks, dynamic dispatch |
| Does the app actually execute that flow? | Tests, requests/responses, synthetic data, and environment |
| Did the tool cover this code? | Commit, rules/queries, language, config, and analysis errors |

### 8.2. Reading CodeQL Paths Correctly

CodeQL has **path queries** capable of displaying a path from source to sink in a **data-flow graph**. This is very useful for seeing how many calls and expressions taint traverses.

**Yet “path query” does not mean “path-sensitive analysis” in the sense of proving all CFG branch constraints are fully feasible.** A `source→sink` diagram displayed by the tool is evidence of flow *under the query model*; verifying a vulnerability still requires reading guards, callers, fields, and runtime behavior.

CodeQL distinguishes local and global data flow. **Local data flow** operates within a function; **global data flow** can track across functions and object properties depending on language and configured libraries. CodeQL documentation also describes **access paths** and **flow state** mechanisms for retaining finer details on which part of data is affected. These are precision-enhancing capabilities, not a promise that every query knows every business policy.

### 8.3. Reading Semgrep Findings Within Scope

Semgrep offers syntactic pattern matching and **taint mode** with sources, sinks, sanitizers, and propagation rules. Interprocedural/interfile capabilities depend on **engine, product tier, language, rules, and version**. Therefore, avoid absolute claims like “every Semgrep run is context-sensitive” or “Semgrep never looks across functions”.

When inspecting a Semgrep alert:

1. Read the **rule ID, message, severity**, and matched location.
2. Check **sources/sinks** actually matched by the rule; inspect sanitizers/propagators for taint rules.
3. Inspect the specific **call site**, branch conditions, and fields along the path.
4. Check whether the rule treats a helper as an overly broad sanitizer or lacks knowledge of a helper's effect.
5. Check whether results differ when running a deeper analysis config/engine, if within the team's licensing and resources.
6. Cross-check against reproducible tests rather than relying solely on rule names.

### 8.4. Classifying with Evidence

| Disposition | When to use | Action |
|---|---|---|
| **Confirmed / true positive** | Genuinely feasible path and relevant risk impact | Fix code, add tests, rescan |
| **False positive** | Proven infeasible path or no risk in evaluated context | Document conditions/call site/field; consider tuning rule |
| **Needs investigation** | Missing source code, library model, or verification data | Keep finding open, add tests/models |
| **Not applicable** | Rule does not apply to app type or deployment context | Document rationale and scope |
| **Accepted risk** | Verified risk with time-bound exception decision | Record owner and re-evaluation conditions |

A finding marked **false positive** should have a **specific technical argument**, not just a note saying “this code runs fine”. Failing to reproduce via a runtime test is not necessarily enough to close; required state, privileges, or inputs may have been missing.

## 9. Code-Reading Practice: Predict Alerts and Reasons

The exercises below are academic and do not depend on a specific scanner version. Do not run code with external effects; evaluate data paths on paper or in isolated unit tests.

### Exercise A — Path Sensitivity

~~~javascript
function demoA(req, res) {
  const mode = req.query.mode;
  let value;
  if (mode === "fixed") value = "safe";
  else value = req.query.input;

  if (mode === "fixed") {
    res.send("<p>" + value + "</p>");
  }
}
~~~

**Question:** can data from `req.query.input` reach `res.send`?

**Analysis:** no, because the input-assigning branch requires `mode !== "fixed"`, while the sink requires `mode === "fixed"`. An analyzer merging state at the join point may false-alert. Even so, keep safe output-encoding design in case logic changes later.

### Exercise B — Context Sensitivity

~~~javascript
function id(v) { return v; }

function demoB(req, res) {
  id(req.query.input);
  const answer = id("constant");
  res.send("<p>" + answer + "</p>");
}
~~~

**Question:** the same helper receives tainted input on the first call, so is `answer` automatically tainted?

**Analysis:** no, when the two calls are independent as written. Context-sensitive analysis can separate outputs by call site. An overly coarse function summary might conflate the two calls.

### Exercise C — Field Sensitivity

~~~javascript
function demoC(req, res) {
  const item = { safe: "fixed", raw: req.query.input };
  res.send("<p>" + item.safe + "</p>");
}
~~~

**Question:** does `item` containing an untrusted `raw` field make `safe` untrusted too?

**Analysis:** no. Field-sensitive analysis distinguishes `item.safe` and `item.raw`. If changed to `item.raw`, the flow to the sink is real and needs appropriate handling.

### Exercise D — Flow Sensitivity and Aliasing

~~~javascript
function demoD(req, res) {
  const obj = { raw: "constant" };
  const alias = obj;
  alias.raw = req.query.input;
  let text = obj.raw;
  text = "safe";
  res.send("<p>" + text + "</p>");
}
~~~

**Question:** at the sink, does `text` still depend on the request?

**Analysis:** not in this example because `text` is overwritten with a constant before the sink. However, `obj.raw` genuinely receives request data via `alias`. If `text = "safe"` is removed, mutation/aliasing must be recognized to trace source to sink.

### Post-Practice Self-Check

| If code changes | Risk or sensitivity to re-examine |
|---|---|
| Remove `mode` guard in Exercise A | Can create a real `source→sink` path |
| Use output of `id(req.query.input)` at sink | Real tainted flow through helper |
| Read `item.raw` instead of `item.safe` | Affected field flow |
| Remove overwrite of `text` in Exercise D | Must track mutation via alias |
| Put HTML escaping after concatenation in a SQL context | Does not solve SQL injection |
| Add callbacks/libraries without source | Check interprocedural models and miss potential |

## 10. Balancing Precision with Performance

Increasing sensitivity can reduce false positives in many cases, yet increases the number of tracked states and compute resources.

| Granularity | Typical benefit | Cost/limit |
|---|---|---|
| Flow-sensitive | Eliminates flows overwritten before sink | Requires order modeling and CFG |
| Path-sensitive | Eliminates branches with contradictory conditions | Path explosion risk, needs approximation |
| Context-sensitive | Avoids mixing different call sites | Increases contexts and summaries |
| Field-sensitive | Avoids treating all properties as equally affected | Increases heap/access-path info stored |
| Interprocedural/global | Catches flows across controllers, services, helpers | Time/memory intensive, relies on library models |

Sensible practical allocation:

- **Fast scan on pull requests:** high-quality rules, changed scope, and stably executing checks.
- **Deep scan for releases or scheduled runs:** global/cross-file analysis, broader query/rule sets, explicit resource bounds.
- **Prioritized finding triage:** verify high-impact cases individually, especially long paths or multi-condition flows.
- **Learn from false positives:** add valid summaries/sanitizers or narrower rules rather than disabling all alerts over one false case.
- **Learn from false negatives:** add sources/sinks/propagators and regression tests for observed bug classes.

“Running deeper” is not always “more accurate in every situation”: if sanitizer models are wrong or rules lack required sinks, high sensitivity can still yield inaccurate results.

## 11. Applying Semgrep, CodeQL, and ZAP in CI/CD

### 11.1. SAST at Pull Requests

Fast Semgrep and CodeQL checks can be configured per repository languages. When findings occur:

- Retain **rule/query ID, commit, file, line, data path**, and engine config.
- Classify alerts potentially caused by branch merges, call-site merges, field merges, or missing models.
- Prioritize fixing verified flaws and adding regression tests.
- Do not treat results from a single engine as sole proof all branches are safe.

Example Semgrep command when the repository **already contains a valid `security-rules` directory** and CLI is pre-installed:

~~~bash
semgrep scan --config ./security-rules --json \
  --output semgrep-results.json .
~~~

The JSON file can be archived as an artifact. In CI, job failure policies, severity thresholds, rule scopes, and engine permissions must be configured separately. **Do not** assume every untriaged rule alert must block every release, yet never ignore verified severe findings.

With CodeQL, ensure database extraction/build succeeds, select suitable query suites and languages, and store code scanning results. When reviewing a **path query**, re-check source, sink, every call, object fields, and branch conditions. If CodeQL fails to analyze a component, record a **coverage gap** instead of “no vulnerabilities found”.

### 11.2. Staging DAST to Verify Hypotheses

ZAP or HTTP/browser tests can verify behavior **while the app runs**, especially issues tied to HTML responses, permissions, and configuration. Sample workflow:

1. Build or deploy the candidate release to isolated, authorized staging.
2. Set **host, paths, accounts, and limits** for DAST, avoiding crossing scope.
3. For a SAST alert, craft a valid request targeting the exact branch, call site, and input.
4. Observe response, status, DOM effects, and affected data; archive evidence with secrets redacted.
5. If results do not reproduce, re-check conditions and test coverage before concluding false positive.
6. Fix root cause in code, add unit/integration tests, and rerun SAST/DAST.

ZAP **does not automatically prove** every path-sensitive finding true or false. The scanner may fail to reach authenticated routes, lack prerequisite data, or miss rare conditions. DAST is a supplemental source of evidence for SAST models.

### 11.3. Illustrative Pipeline

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Build, unit tests"]
    B --> C["Semgrep + CodeQL"]
    C --> D["Analyze findings and priority"]
    D --> E{"Verified severe flaw?"}
    E -- "Yes" --> X["Fix root cause + regression test"]
    X --> A
    E -- "No" --> F["Deploy authorized staging"]
    F --> G["ZAP / behavioral tests by branch, account"]
    G --> H["Reconcile source, branch, call site, field"]
    H --> I{"Meets policy?"}
    I -- "Not yet" --> X
    I -- "Pass" --> J["Archive artifacts, triage status, and coverage"]
    J --> K["Release quality gate"]
~~~

| Stage | What to retain | Problem to prevent |
|---|---|---|
| PR SAST | Commit, rule/query, data path, exit status | Alerts lacking context, failed scans treated as PASS |
| Triage | Source/sink, branch conditions, caller, field, sanitizer | Closing findings by guessing false positive |
| Unit/integration tests | Positive and negative cases for each branch/caller/field | Bugs regressing after refactoring |
| Staging DAST | Requests/responses, accounts, routes, scope | Out-of-scope scanning, missing sessions, or hitting only login page |
| Release gate | Verified findings, exceptions, coverage gaps | “Zero alerts” misread as “absolute safety” |

### 11.4. Three-Dimensional Regression Corpus

To improve rule quality, keep small cases with known answers:

- **Path:** one case with mutually exclusive branches, one case with a real branch sending source to sink.
- **Context:** two independent helper calls, one with untrusted input, one with a constant; plus a case where a sink receives untrusted output.
- **Field:** object with one tainted field and one clean field; plus a case reading the tainted field.
- **Alias/flow:** mutate via reference then read; plus a case overwriting with a constant before sink.
- **Sanitizer:** one case handled for the exact context and one handled for the wrong context.

Verify the expectation **does the rule flag positives accurately and avoid false-alerting negatives**. Do not write tests simulating the entire engine logic; focus on decisions likely to regress across rule changes or version upgrades.

## 12. Common Misconceptions

| Claim | Accurate understanding |
|---|---|
| “Having a data-flow path proves an exploitable execution path.” | Data-flow paths are modeled flows; verify feasibility and real impact. |
| “CodeQL path queries are definitely path-sensitive.” | Path queries show paths in the data-flow graph; they do not automatically guarantee all branch constraints are feasible. |
| “Context sensitivity means understanding user role/HTTP context.” | In static analysis, it primarily means function call context; roles/HTTP are business data that can be analyzed additionally. |
| “Interprocedural means context-sensitive.” | Interprocedural means crossing functions; context sensitivity means distinguishing calls/call chains. |
| “Field sensitivity means the scanner understands all database columns.” | Focus is object/record fields in memory models; SQL/ORM require extra models. |
| “If one field is tainted, all fields of the object are dangerous.” | Depends on flow; field-sensitive analysis can separate them. |
| “Validation is a sanitizer for every sink.” | Safeguards must fit the specific usage context. |
| “Smarter tools have zero false positives.” | Every tool has model, time, language, and rule limits. |
| “DAST could not reproduce it, so SAST is wrong.” | DAST might not have reached the right endpoint, branch, state, or privilege. |
| “Enabling an advanced analysis feature is enough.” | Still check source/sink coverage, libraries, rules, branches, and how the app actually runs. |

## 13. Self-Check Questions

**Question 1.** A variable is assigned user input in branch `mode = edit`, yet the sink runs only in branch `mode = view`. Which sensitivity avoids a false conclusion?

**Answer:** **Path sensitivity**, because it must evaluate whether both conditions can hold simultaneously.

**Question 2.** The same `identity` function is called with request input and a constant string; the sink only uses the second call's output. Which sensitivity matters?

**Answer:** **Context sensitivity** by call site; interprocedural analysis merging calls can produce false positives.

**Question 3.** An object has `body.raw` from request and `body.safe` from a constant; the sink reads `body.safe`. Which analysis helps distinguish them?

**Answer:** **Field sensitivity**. For deep structures, consider access paths; if objects are aliased, consider heap/alias analysis too.

**Question 4.** A tainted variable is reassigned to a constant before reaching the sink. Is this primarily path sensitivity or flow sensitivity?

**Answer:** **Flow sensitivity**, because statement assignment order must be tracked.

**Question 5.** CodeQL displays a `source→sink` path. Can we declare the vulnerability is definitely exploitable?

**Answer:** **Not yet.** Check branch conditions, call context, fields, sanitizers/guards, and runtime behavior; a data-flow path is not exploit proof.

**Question 6.** SAST rule does not alert on a custom helper processing input, yet ZAP shows unescaped HTML responses. What could this be?

**Answer:** **False negative** or a gap in source/sink/propagation models. Inspect the rule and helper, verify with tests, add coverage, and rescan.

**Question 7.** Why can increasing path/context/field sensitivity slow down scans?

**Answer:** Tools must track more path states, calling contexts, and field/heap info; state counts grow with program complexity, so bounds or approximations are typically needed.

## References

- [CodeQL — About data flow analysis](https://codeql.github.com/docs/writing-codeql-queries/about-data-flow-analysis/) — data-flow graphs, local/global data flow, and taint tracking.
- [CodeQL — Analyzing data flow in JavaScript and TypeScript](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-javascript-and-typescript/) — configuring sources/sinks and modeling interprocedural flows.
- [CodeQL — Using flow state for precise data flow analysis](https://codeql.github.com/docs/codeql-language-guides/using-flow-labels-for-precise-data-flow-analysis/) — retaining detailed info on affected parts of data.
- [CodeQL — Analyzing data flow in Java and Kotlin](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-java/) — access path examples and length limits.
- [Semgrep — Taint analysis](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/) — sources, sinks, sanitizers, and propagation in taint rules.
- [Semgrep — Pro Engine](https://semgrep.dev/products/pro-engine/) — deep, interprocedural/interfile analysis capabilities depending on edition and language.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — verifying web/API behavior through dynamic testing.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — planning checks and evaluating evidence for web application vulnerabilities.

**Key takeaway:** **path sensitivity** distinguishes *which branches can execute together*, **context sensitivity** distinguishes *which function invocation*, and **field sensitivity** distinguishes *which property of the data*. The three dimensions explain many SAST false alerts, yet do not replace understanding sources/sinks, sanitizers, aliases, library models, and live application verification. When analyzing Semgrep or CodeQL findings, seek evidence of **feasible paths, exact call sites, and exact fields** before concluding and deciding CI/CD quality gates.
