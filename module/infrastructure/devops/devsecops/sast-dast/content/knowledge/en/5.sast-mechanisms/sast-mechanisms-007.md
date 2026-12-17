# Intraprocedural and Interprocedural Analysis

In practice, untrusted data is rarely fed straight from an HTTP request into a dangerous operation on the very same line of code. A route may call a service, the service calls a helper to transform data, and then a repository sends the query to the database. If a SAST tool only inspects inside individual functions, an **untrusted data source → sensitive operation** path can be split into pieces and fail to be detected completely.

This lesson belongs to the **SAST Mechanisms** chapter of the **DEVSECOPS_SAST_DAST** module. We will explore **intraprocedural analysis** and **interprocedural analysis**, how control-flow graphs, call graphs, function summaries, and data/taint analysis are used; then connect them to Semgrep, CodeQL, verification with ZAP, and organizing checks in CI/CD.

The two approaches **do not simply correspond to “single-file scan” and “multi-file scan”**. The critical boundary is the **function call**, whereas files are merely a way of organizing source code.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **intraprocedural** and **interprocedural** scopes, even when multiple functions reside in the same file.
2. Explain the roles of **AST**, **CFG**, **call graph**, **data flow**, **taint analysis**, and **function summaries** in SAST.
3. Trace a value from an untrusted source through parameters, local variables, return values, and multiple call layers to a sink.
4. Recognize the effects of callbacks, dynamic calls, aliasing, exceptions, conditional branches, and external libraries on analysis accuracy.
5. Read and verify Semgrep/CodeQL alerts, identifying **false positives**, **false negatives**, or **insufficient evidence**.
6. Design regression checks and allocate analysis levels appropriately across pull requests, CI/CD, and DAST test environments.

## 2. Where Do the Two Analysis Scopes Differ?

### 2.1. Intraprocedural Analysis

Intraprocedural analysis examines statements, expressions, control paths, and value transformations **inside a single function or procedural unit being analyzed**. The tool can determine that variable `sql` receives a value from `req.query.id` and is then used in `db.query(sql)`, provided those steps lie in the same function and the data-flow model supports the syntax used.

Example:

```js
function listUsers(req, db) {
  const id = req.query.id;
  const sql = "SELECT * FROM users WHERE id = " + id;
  return db.query(sql);
}
```

All key steps appear inside `listUsers`: source `req.query.id`, assignment to `id`, SQL string construction, and sink `db.query`. An **intraprocedural** data-flow/taint analyzer with a suitable model can connect these steps without entering another function.

Now consider:

```js
function makeQuery(id) {
  return "SELECT * FROM users WHERE id = " + id;
}

function listUsers(req, db) {
  return db.query(makeQuery(req.query.id));
}
```

From inside `listUsers`, the tool sees the `makeQuery(...)` call, yet to know whether the return value embeds request data in SQL syntax, it must understand the **relevant behavior of `makeQuery`**. Some intraprocedural analyzers have built-in models for library functions; “intraprocedural” should not be taken to mean incapable of understanding any call whatsoever. However, **general data-path analysis across project-defined function bodies** is an interprocedural task.

### 2.2. Interprocedural Analysis

Interprocedural analysis brings call effects into the problem: how **arguments at the call site** relate to **parameters in the callee**, where **return values** go, and which objects, state, or sinks a function can modify or invoke.

In the `makeQuery` example, if analysis determines the value from `req.query.id` enters parameter `id`, passes through SQL concatenation, and returns to `db.query`, the tool can report a risky flow crossing function boundaries.

An interprocedural analyzer is also not automatically perfect: it still depends on library models, resolving dynamic calls, step bounds, context sensitivity, and whether the tool actually analyzes all relevant code.

### 2.3. Comparison Table

| Aspect | Intraprocedural (*intra*) | Interprocedural (*inter*) |
| --- | --- | --- |
| Primary analysis boundary | Inside a single function/procedure | Across calls and return points between functions |
| Data paths typically tracked | Variable assignments, operations, branches, loops in the same function | Parameters, return values, nested calls, sometimes state side effects |
| Typical components | AST, single-function CFG, local data flow/taint | Call graph, call/return modeling, function summaries, and global data flow |
| Complexity | Usually fewer states and faster | Usually handles more call paths, contexts, and cost limits |
| Risk of misses | `source → sink` path split across multiple functions | Dynamic call paths, unmodeled libraries, exceeding analysis budget |
| Risk of noisy alerts | Overly broad local models or missing controls | Conflating calling contexts, overly broad value/path approximations |
| Best fit | Fast feedback on new code, syntax rules, functions with clear local paths | Multi-layered codebases, wrappers, services/repositories, complex data propagation chains |

**Note:** a single file can contain dozens of functions; analyzing across two functions in that file **is still interprocedural**. Conversely, a very long function in its own file can still be analyzed completely **intraprocedurally**. “Interfile” refers to file/module boundaries; “interprocedural” refers to call boundaries. The two properties often appear together yet are **not synonymous**.

## 3. Program Representations to Understand

Depending on language and tool, static analysis may use the following representations. Each answers a different kind of question.

### 3.1. AST: Syntactic Components

An **Abstract Syntax Tree (AST)** describes constructs like variable declarations, function calls, expressions, operators, and conditional branches. It helps distinguish `db.query(sql)` as a function call from a string or comment that happens to contain the text `db.query`.

Given:

```js
const sql = prefix + req.query.id;
db.query(sql);
```

AST shows a string addition/concatenation expression assigned to `sql`, followed by a `db.query` call. However, a pure AST **does not by itself prove** `req.query.id` data reaches the sink; variable uses must be linked and data flow analyzed.

### 3.2. CFG: Executable Paths Within a Function

A **Control-Flow Graph (CFG)** represents statements/basic blocks and transitions that can happen during execution. With `if` branches, the CFG records distinct paths:

```js
function readOrder(req, db) {
  if (!req.user) return null;
  const orderId = req.params.id;
  return db.query("SELECT * FROM orders WHERE id = " + orderId);
}
```

The CFG shows the query lies only on the branch where `req.user` is truthy. That is information about **reachability**, not proof the SQL statement was safely handled. An authenticated user can still control `req.params.id`; authentication checks do not replace query parameterization or object-level authorization.

### 3.3. Call Graph: Which Function Can Call Which Function?

A **call graph** has nodes representing functions/methods and edges representing possible calls. Consider the flow:

```text
routeHandler
   └── userService.findUser
          └── queryBuilder.makeSql
                 └── ... returns SQL string to repository
   └── userRepository.execute
          └── db.query
```

Call graphs help find which function bodies need analysis, yet **knowing A calls B is insufficient**. The tool must know which arguments pass into B, which values/objects return to A, and which conditions send data to the sink.

Especially in JavaScript, methods chosen via object variables, callbacks, higher-order functions, dynamic imports, or dependency injection can give a single call **multiple possible targets**. Call graphs then must approximate or supplement with framework models.

### 3.4. Data Flow and Taint

**Data-flow analysis** studies how data or value information propagates across assignments and operations. **Taint analysis** is a security-oriented analysis: marking values from untrusted *sources*, tracking propagation, accounting for operations that render data safe for the checked context, and finding paths to sensitive *sinks*.

| Role | Example in a web app | Key question |
| --- | --- | --- |
| Source | `req.query.id`, `req.body.filter`, headers, uploaded file data | Is the value controlled by an untrusted actor? |
| Propagator | `const x = y`, concatenation, argument passing, returns, writing/reading object fields | Through which steps can source data spread? |
| Sanitizer/barrier | Parameterized queries, context-appropriate escaping, trusted allowlists | Does this measure genuinely cut the path to the sink **for the exact bug class**? |
| Sink | SQL statement, command execution, file path, HTML response, dangerous deserialization | Is data interpreted in a way that can cause insecurity? |

**Not every check is a valid sanitizer.** Checking that a user is logged in does not make input safe to concatenate into SQL; HTML escaping does not protect SQL; checking that an ID is an integer narrows input yet parameterization should still be used. Conversely, a variable holding request data **is not inherently dangerous** if passed as a **parameter value** into a safe API.

## 4. Intraprocedural Analysis Step by Step: From Source to Sink

Consider a compact program inside a single function:

```js
function search(req, db) {
  const raw = req.query.keyword;
  const keyword = raw.trim();
  const statement = "SELECT * FROM products WHERE name = '" + keyword + "'";
  return db.query(statement);
}
```

Hypothesize that **`req.query.keyword` is client-controlled data** and **`db.query(statement)` receives a SQL query to execute**. An intraprocedural taint analyzer can infer:

```text
Source: req.query.keyword
  │
  ▼
raw                [tainted]
  │ trim()          [does not inherently remove SQL injection risk]
  ▼
keyword            [tainted]
  │ concatenated with literal to build SQL
  ▼
statement          [tainted]
  │
  ▼
Sink: db.query(statement)
```

Here we have a **suspicious data path**. `trim()` only strips leading/trailing whitespace and does not neutralize special SQL syntax characters. The tool can emit a finding if a matching rule exists.

### 4.1. Role of Conditional Branches

Add input checking:

```js
function search(req, db) {
  const keyword = req.query.keyword;
  if (typeof keyword !== 'string' || keyword.length > 40) {
    throw new Error('Invalid keyword');
  }
  return db.query("SELECT * FROM products WHERE name = '" + keyword + "'");
}
```

The CFG helps verify the branch only continues if `keyword` is a short enough string. Yet limiting **type and length** alone does not prevent data from being interpreted as SQL syntax. For this kind of query, the appropriate handling is **parameterization**:

```js
function search(req, db) {
  const keyword = req.query.keyword;
  if (typeof keyword !== 'string' || keyword.length > 40) {
    throw new Error('Invalid keyword');
  }
  return db.query(
    'SELECT * FROM products WHERE name = $1',
    [keyword]
  );
}
```

In this PostgreSQL example with a driver supporting `$1` placeholders, client data enters the **parameter array** and does not become part of the SQL statement string. A rule alerting only when string concatenation enters the SQL statement argument should distinguish this from the previous snippet.

### 4.2. When Intraprocedural Analysis Is Enough

When source, transformation, and sink all reside in the same function, intraprocedural analysis usually has enough information to highlight the data path. It is useful for:

- Detecting dangerous calls appearing directly in a route or handler.
- Tracking local variables, string concatenation, certain branches, and loops.
- Checking safe-API conventions or banning deprecated functions.
- Early feedback when a developer edits one function in a pull request.

However, if `sanitize()`, `executeQuery()`, or `getInput()` are **project-defined** functions, an intraprocedural tool must rely on pre-declared models/summaries. Without knowing what those functions do, conclusions can be incomplete or uncertain.

## 5. Interprocedural Analysis: Connecting Call and Return Chains

Consider a Node.js scenario with application layers. Functions are placed in one snippet for readability, though in reality they may live in separate route, service, and repository files.

```js
function getUserId(req) {
  return req.query.id;
}

function makeUserSql(id) {
  return "SELECT id, email FROM users WHERE id = " + id;
}

function executeUserQuery(statement, db) {
  return db.query(statement);
}

function handleGetUser(req, db) {
  const id = getUserId(req);
  const sql = makeUserSql(id);
  return executeUserQuery(sql, db);
}
```

The risky data path **crosses three calls**:

```mermaid
flowchart TD
    A[req.query.id: HTTP source] --> B[getUserId(req): return value]
    B --> C[id in handleGetUser]
    C --> D[makeUserSql(id): parameter id]
    D --> E[SQL concatenation expression: return value]
    E --> F[sql in handleGetUser]
    F --> G[executeUserQuery(sql, db): parameter statement]
    G --> H[db.query(statement): SQL sink]
```

An analyzer inspecting each function separately would see:

| Function | Locally observable | Unknown without cross-call analysis |
| --- | --- | --- |
| `getUserId` | Returns `req.query.id` | Who receives the return value and where is it used? |
| `makeUserSql` | Concatenates a parameter into SQL | Does parameter `id` have an untrusted source? |
| `executeUserQuery` | Passes `statement` parameter into `db.query` | How was the SQL built and where did data originate? |
| `handleGetUser` | Calls three functions and passes variables between them | Do child functions forward request data unaltered to SQL? |

**Interprocedural analysis** stitches these pieces together by mapping arguments to parameters, return info, and models of function effects. It detects request data reaching a SQL sink even when no single line contains both source and sink.

### 5.1. Key Edges in an Interprocedural Graph

Visualize the flow:

```text
handleGetUser:
  req ───────► getUserId(req) ──return──► id
                                           │
                                           ▼
                    makeUserSql(id) ──return──► sql
                                                │
                                                ▼
                       executeUserQuery(sql, db)
                                    │ statement
                                    ▼
                              db.query(statement)
```

The tool must identify **call sites**, **actual arguments**, **formal parameters**, **return sites**, and potentially **heap/global side effects**. Inferring from function names like `getUserId` or `makeUserSql` alone is insufficient, because function names do not guarantee actual semantics.

### 5.2. Function Summaries

Re-analyzing an entire function body at every call site can be very expensive. One approach is generating an **analysis-relevant summary of effects** for each function:

```text
getUserId(req):
  return depends on property req.query.id

makeUserSql(id):
  return depends on id
  id is concatenated into a SQL string expression

executeUserQuery(statement, db):
  argument statement is passed to sink db.query(...)
```

When analyzing `handleGetUser`, the system can compose summaries instead of repeatedly expanding each function body. This is a **conceptual model**; summary formats, processing algorithms, context retention, and library extension depend on the tool.

### 5.3. Modeling Library Functions Without Source Code

Many data paths traverse frameworks, SDKs, ORMs, or compiled packages. For instance, if the body of `db.query` is absent from the codebase, the tool needs a model stating that the **first argument** is interpreted by the library as a SQL query, while the parameter-list argument is handled differently.

For project-written cleaning/transform functions, the tool must know whether the transform makes data safe **for the specific sink**. Do not mark a function as a sanitizer merely because its name contains `escape`, `safe`, or `validate`.

When models are missing, results can err in both directions: assuming all calls propagate taint creates **noisy alerts**; assuming calls do not propagate data causes **missed real paths**.

## 6. Practical Example: Fixing Cross-Function SQL Injection Properly

Continuing the interprocedural example, change the function interface so a dynamic SQL string is not passed from service to repository.

**At-risk code:**

```js
function makeUserSql(id) {
  return "SELECT id, email FROM users WHERE id = " + id;
}

function findUser(req, db) {
  const query = makeUserSql(req.query.id);
  return db.query(query);
}
```

**Fixed code passing data as parameters:**

```js
function makeUserQuery(id) {
  return {
    text: 'SELECT id, email FROM users WHERE id = $1',
    values: [id],
  };
}

async function findUser(req, db) {
  const id = Number(req.query.id);
  if (!Number.isSafeInteger(id) || id <= 0) {
    throw new Error('Invalid user id');
  }

  const query = makeUserQuery(id);
  return db.query(query); // Query config object format of the pg library.
}
```

In this PostgreSQL `pg` driver example, `db.query({ text, values })` is a call form supporting parameterization. Request data still passes through `makeUserQuery`, yet is not **concatenated into the SQL string**. This is a key point when reading taint paths: **data flowing to a database does not automatically equal SQL injection**; what matters is **which position and driver handling mechanism** the data enters.

The example focuses solely on SQL injection risk. If `findUser` is an API returning another person's profile, the application still must enforce **object read authorization**. A safe fix at the SQL layer does not automatically add business-flow authorization.

### 6.1. Before-and-After Comparison

| Criterion | Before fix | After fix |
| --- | --- | --- |
| Request data | Passes through parameters and return values | Still passes through parameters and return values |
| SQL structure | Built via string concatenation with `id` | SQL string has fixed `$1` placeholder |
| Untrusted data placement | Directly inside SQL text | Inside separate `values` array |
| SAST behavior to check | Taint reaches **SQL text sink** across calls | Data flow still exists, yet sink receives parameters via safe mechanism |
| Supplemental verification | Review code and test behavior in authorized environment | Test functionality, data types, authorization, and regression scans |

### 6.2. Why Not Just Add a “Sanitize” Function?

Sometimes developers write:

```js
function sanitize(value) {
  return String(value).replaceAll("'", "");
}
```

When building SQL strings via concatenation, custom string replacement should not be treated as a general safety guarantee: SQL has varied syntax, data types, and parsing rules across drivers. If a SAST rule is configured to treat this `sanitize` as an **absolute barrier**, the tool can miss real risks. Prefer APIs with **context-appropriate parameterization**, input type constraints, and least-privilege DB accounts.

## 7. Situations Making Interprocedural Analysis Harder

### 7.1. One Function Called in Multiple Contexts

```js
function executeStatement(statement, db) {
  return db.query(statement);
}

function listActiveUsers(db) {
  return executeStatement('SELECT id FROM users WHERE active = true', db);
}

function findUser(req, db) {
  return executeStatement('SELECT id FROM users WHERE id = ' + req.query.id, db);
}
```

`executeStatement` receives both a constant SQL query and a SQL query containing untrusted input. If an analyzer **merges information from all call sites** without distinguishing contexts, it can wrongly associate the dangerous flow with `listActiveUsers` and generate inaccurate alerts.

**Context-sensitive analysis** attempts to separate calls to the same function based on call-site or state information. **Context-insensitive analysis** may run faster yet easily conflates distinct scenarios. This is a **performance ↔ precision** trade-off, not an absolute promise that one approach always outperforms in every case.

### 7.2. Conditional Branches and Path Conditions

```js
function safeOrUnsafe(req, db) {
  const id = req.query.id;
  if (req.user?.isAdmin) {
    return db.query('SELECT id FROM users WHERE id = $1', [id]);
  }
  return db.query('SELECT id FROM users WHERE id = ' + id);
}
```

The two branches handle input differently. A **path-sensitive** analyzer can preserve branch conditions to describe where risk exists. If a tool merges states too early, the report may lose context or describe a broader data path than reality.

On the unsafe branch, requiring the caller not to hold admin role **does not eliminate risk**; you must still verify whether requests can reach this branch and what privileges the DB account holds. Fix all handling paths rather than assuming users will always take the safe branch.

### 7.3. Aliasing and Object Mutation

```js
function attachFilter(options, req) {
  options.filter = req.query.filter;
}

function getOptions(req) {
  const opts = { filter: 'active' };
  attachFilter(opts, req);
  return opts;
}
```

The data path passes through **mutation on a shared object** rather than a direct return value. An analysis tracking only `return` can miss `opts.filter`. To handle this, the tool needs models for **heap/object fields**, aliasing, and side effects outside the function body. In languages with object references, pointers, or global state, this can be much harder than local variable assignments.

The object mutation example by itself **is not a vulnerability**. Check whether `filter` later enters a sensitive operation like a SQL query and whether it is handled safely.

### 7.4. Callbacks, Promises, and Async Code

```js
async function getKeyword(req) {
  return req.query.keyword;
}

async function handle(req, db) {
  const keyword = await getKeyword(req);
  return db.query('SELECT * FROM products WHERE name = $1', [keyword]);
}
```

An analyzer must understand how values are wrapped and unwrapped across `Promise`/`await`. Similarly, callbacks or event APIs can pass data through functions stored in variables. Good interprocedural analysis must model these constructs; yet **asynchrony itself does not create a vulnerability**, and the example above still parameterizes SQL properly.

### 7.5. Dynamic Dispatch and Dependency Injection

```js
function deliver(input, handler) {
  return handler.process(input);
}
```

If `handler` can be several object types, the tool must determine which implementations `.process()` can point to. Picking too few targets causes **false negatives**; assuming any implementation can be called in every context can cause **false positives**.

In apps using route/middleware frameworks, call graphs may also need to model how the framework registers and triggers handlers. A static run reading only project-written code **without knowing framework contracts** can miss important call edges.

### 7.6. Recursion, Libraries, and Generated Code

Recursive functions, deeply nested calls, loops, reflection, `eval`, runtime-generated code, or packages without source increase cost and uncertainty. To avoid running infinitely, analyzers use **fixed points**, path limits, function summaries, or state pruning per their implementation.

When exceeding time/memory budgets or encountering unanalyzable code, a tool may return **incomplete results**. Never equate “no alerts seen” with “code path proven safe” if extraction, parsing, or analysis failed.

## 8. Analysis Sensitivity: Understanding Terms to Read Findings

The following terms may appear in SAST docs or query descriptions:

| Term | Practical meaning | Example consequence |
| --- | --- | --- |
| **Context-sensitive** | Distinguishes calls to the same function by specific context | Avoids mixing `executeStatement` calls with constant SQL vs. dynamic SQL |
| **Path-sensitive** | Considers branch conditions along each execution path to some degree | Knows whether data goes through a checking or non-checking branch |
| **Flow-sensitive** | Accounts for statement order updating values in control flow | Distinguishes value before/after reassignment |
| **Field-sensitive** | Distinguishes attributes/fields of an object | `obj.safe` and `obj.unsafe` are not merged unnecessarily |
| **Interprocedural** | Tracks relationships across functions | Connects `route → service → repository` |
| **Interfile** | Tracks/reads code across files or modules | Function in a service file separate from the route file |

These axes **do not replace each other**. An analysis can be interprocedural yet context-insensitive; or intraprocedural yet flow- and path-sensitive. Support levels vary by language, version, rule type, and analysis budget, so read the exact documentation for your tool.

## 9. Semgrep and CodeQL: Choosing by Data Path

### 9.1. Semgrep: Patterns and Taint Analysis

Semgrep is useful for finding **source-code structural patterns** and generating early alerts on pull requests. With **taint rules**, rule authors declare *sources*, *sinks*, and appropriate taint propagation/clearing steps. Depending on engine, version, language, and config, data tracking depth can vary.

For example, a **pattern-matching-only** rule can find SQL concatenation directly inside the call:

```yaml
rules:
  - id: demo-inline-sql-concatenation
    languages: [javascript]
    severity: WARNING
    message: "Review direct concatenation in SQL statement argument."
    pattern: $DB.query($LEFT + $RIGHT)
```

The rule above is meant to teach **structural matching**, not as a production rule. It can match `db.query('SELECT ' + value)` even when `value` is a safe constant; simultaneously it misses cases where data is concatenated in `buildSql()` and then passed via `db.query(statement)`.

When needing cross-function tracking, verify whether the **active engine and analysis mode** support specific interprocedural paths. Avoid blanket statements like “Semgrep always runs interprocedurally” or “Semgrep never analyzes across functions”: capability depends on product, mode, release, and configuration. With intraprocedural rules, do not expect automatic detection of all `route → helper → DB` paths.

### 9.2. CodeQL: Analyzing Data Within and Across Calls

CodeQL extracts a program into an **analysis database** and allows QL queries with language-specific analysis libraries. At the mechanism level, **local data flow** libraries track flows within local scope, while appropriate **global data flow or taint tracking** APIs/analyses can track paths across calls and returns across multiple functions, within provided model limits.

An interprocedural taint query typically needs to specify:

```text
Source: HTTP request data (framework/language-specific)
Sink: parameter interpreted by driver as SQL statement
Propagation: assignments, calls, return values, library models
Barriers/sanitizers: parameterization or appropriate handling in exact slot
Result: source -> ... -> sink, with locations and data path
```

This block is a **conceptual specification, not runnable QL syntax**. When writing real queries, use the classes and data-flow APIs matching your language and CodeQL version rather than assuming one API applies identically across JavaScript, Java, Python, or C#.

CodeQL helps investigate multi-layer data chains, yet also has limits: unextracted functions, hard-to-resolve dynamic calls, unmodeled frameworks/SDKs, or precision reductions for cost. A finding with a path is **a static-model argument**; still read code and verify real conditions.

### 9.3. Choosing Tools by Goal

| Need | Preferred direction | Additional checks needed |
| --- | --- | --- |
| Ban a dangerous API in routes | Semgrep pattern with clear rule | Valid exceptions and wrapper call paths |
| Find direct SQL concatenation at sink | Semgrep pattern or taint rule | Safe constants, ORMs/drivers, and positional arguments |
| Trace HTTP source through helper/service/repository | CodeQL global data flow/taint or Semgrep engine with corresponding support | Source/sink models, scope, step count, runtime reachability |
| Check object/tenant-level authorization | Code review, multi-identity API tests; SAST assists locating policies | Real resources, ownership relations, effects, and roles |
| Verify live application behavior | DAST (ZAP) and context-aware integration tests | Scope, sessions, scan permissions, synthetic data, endpoint coverage |

No single tool suffices to assert all security flows are safe. Choose **which evidence to gather** first, then select analysis depth and tools.

## 10. From SAST Finding to DAST Verification

Suppose CodeQL reports a data path:

```text
req.query.id
  → getUserId(req)
  → makeUserSql(id)
  → executeUserQuery(statement)
  → db.query(statement)
```

This is evidence that **the analysis model found a possibility for request data to affect the SQL argument**. To classify accurately:

1. Verify those functions/call paths belong to the **commit and deployment** under inspection.
2. Check whether `db.query` receives raw SQL or a wrapper applying parameterization deeper down; identify driver type and meaning of each argument.
3. Inspect route access conditions, roles, and controllable inputs; separate **reachability** from whether the code has a weakness.
4. If runtime verification is needed, use an **authorized environment and synthetic data**, confirm the route operates, and gather minimal evidence of relevant behavior.
5. Assign a justified status: **confirmed**, **needs review**, **false positive**, or **not applicable**; record verified scope.

**ZAP** is a DAST tool observing requests/responses from a running application. It does not read call graphs or function bodies the way SAST does; it only sees paths discovered and exercised in the configured environment. If lacking login privileges or failing to reach the endpoint under test, ZAP not reporting SQL injection is **insufficient** to refute a SAST taint path.

Conversely, an HTTP `500` response or unusual response time on a test request **does not by itself prove SQL injection**; check context, reproducibility, and impact evidence. For authorization tests, you normally must use **at least two principals with different privileges** and synthetic resources with clear owners; an admin account scanning everything can miss BOLA flaws.

## 11. Classifying Cross-Function False Positives and False Negatives

### 11.1. False Positive Example Due to Context Conflation

An `executeStatement` function is called both with constant SQL and with request-built SQL. If analysis is **context-insensitive**, results may wrongly tie the dangerous data path to the constant-SQL call. Check each call site and argument to see whether the source actually traverses the **exact reported call path**.

### 11.2. False Positive Example Due to Unmodeled Safe Wrapper

A `queryWithParams(sql, values)` function executes parameterized queries, yet a simple rule sees request data “reaching a query function” and alerts. Check whether data enters **SQL text** or **parameter values**, and whether the wrapper uses the driver properly. If protections are proven effective, refine sinks/barriers or document an evidence-backed false positive.

### 11.3. False Negative Example Due to Lost Call Path

If `source()` returns user data and `service()` passes it through helpers and libraries, an analyzer not modeling return values or dynamic calls may miss it. The right check is comparing findings against **manually traced data paths**, extending models if supported by the tool, and adding tests for real variants.

### 11.4. Do Not Confuse Low Risk with False Positive

A real dynamic-SQL path on an admin-only route may be **harder to exploit**. Yet exploit difficulty **does not make the static data path false**. Prioritization must be separated from “is the finding accurate?”. A high-privilege flaw can still be severe when chained with other weaknesses.

### 11.5. Short Verification Workflow

| Question | How to gather evidence | If undetermined |
| --- | --- | --- |
| Is source controlled by an untrusted actor? | Read routes, middleware, request/message inputs | Mark `needs review`, do not assert source is dangerous |
| Does each parameter/return connect the right call site? | Cross-check call chain in path and actual functions | Check context/call graph; path may be an approximation |
| Does data reach the exact sensitive sink? | Inspect implementation, driver, argument position | Verify or supplement sink model |
| Is there a context-valid barrier/sanitizer? | Check parameter APIs, escaping, policy, and order of operations | Never mark safe just because a function is named “sanitize” |
| Is the code deployed and reachable? | Check commit, feature flags, routes, and permissions | Separate exploitability from source-code finding accuracy |
| Is there runtime evidence? | API/ZAP tests within authorized scope | Record “not runtime-verified” rather than “no vulnerability” |

## 12. Designing Tests for the Analyzer Itself

When writing or tuning SAST rules, maintain **positive**, **negative**, and **edge** test cases to prove rules catch intended paths without alerting too broadly.

### 12.1. Sample Case Set for SQL Injection

| Case | Code/flow snippet | Expectation for rule detecting request source to SQL text |
| --- | --- | --- |
| **A — direct same-function** | `db.query('SELECT ' + req.query.id)` | Alerts when source/sink are modeled accurately |
| **B — via same-function variable** | `const sql = 'SELECT ' + req.query.id; db.query(sql)` | Alerts with intraprocedural taint |
| **C — via returned function** | `const sql = makeSql(req.query.id); db.query(sql)` | Alerts if interprocedural analysis/wrapper model supports it |
| **D — across multiple layers** | `route → service → repository → db.query` | Alerts if call path, data, and sink fall within analysis scope |
| **E — parameterized SQL** | `db.query('SELECT ... WHERE id = $1', [req.query.id])` | Does not alert on **SQL injection from concatenating into SQL text** |
| **F — constant data** | `db.query('SELECT ' + '1')` | Not treated as untrusted HTTP data despite concatenation |
| **G — safe wrapper** | `queryWithParams(sql, [req.query.id])` | Does not alert if wrapper parameterizes properly and is modeled |
| **H — missing library model** | Execution via ORM or custom driver | Document limit or add model; do not default to PASS |

All examples are **tests for SAST rules**, not proof of exploited vulnerabilities. Several snippets above omit declarations for brevity; when automating, build **valid fixtures** matching the actual language and tool.

### 12.2. Checking Results at the Evidence Level

Do not just compare alert counts. For cases A–D, check whether the tool pinpoints the **right source, right sink, and plausible propagation path**. For E–G, verify the absence of findings is due to **recognized safeguards**, not the analyzer skipping files, failing extraction, or failing to load rulesets.

If the tool lacks interprocedural support in the current config, mark cases C/D as **known coverage gaps**. Do not treat missing alerts on case D as a successful security check; combine other rules, appropriate CodeQL analysis, or context-aware application testing.

## 13. Placing Analysis Depth Reasonably in CI/CD

A DevSecOps pipeline should allocate analysis according to value gained and execution cost:

```mermaid
flowchart TD
    PR[Pull request / commit] --> LOCAL[Semgrep: suitable pattern / taint rules]
    PR --> UNIT[Unit & integration tests for security logic]
    LOCAL --> TRIAGE[Triage new findings]
    UNIT --> TRIAGE
    TRIAGE --> DEEP[CodeQL or deep interprocedural analysis scheduled / on critical PRs]
    DEEP --> BUILD[Build and deploy staging with synthetic data]
    BUILD --> API[Authorization and state API tests]
    BUILD --> ZAP[ZAP within authorized scope]
    API --> REVIEW[Reconcile evidence & decide remediation]
    ZAP --> REVIEW
```

This is a layout suggestion, **not a requirement that every team run steps strictly in this sequence**. CodeQL can run on every PR when infrastructure supports it; large projects may need fast PR analyzers and deep scans on main or scheduled runs. The core principle is **understanding coverage limits of each layer**, rather than treating a fast scan as complete.

### 13.1. Concrete Operational Strategy

1. **Record scope:** commit, languages, modules, scanned files, ruleset/query pack, and engine version.
2. **Validate analysis execution:** parser/extractor/analysis database build must complete; if extraction fails or times out, status is **analysis incomplete**, not “no vulnerabilities”.
3. **Fast PR scanning:** use structural, intraprocedural, or suitable interprocedural rules to catch new flaws while developers retain context.
4. **Focused deep scanning:** prioritize `source→sink` across route/service/repository tiers, sensitive-resource operations, and heavily changed areas.
5. **Verify findings:** read data-flow paths, check sources, call sites, sinks, and context-appropriate controls. Assign owners to unverified findings.
6. **Fix and regression test:** use parameterized APIs, fix authorization, validate inputs, and write tests reproducing the prevented misbehavior.
7. **Authorized DAST:** test runtime on staging/lab with synthetic data and proper login sessions. ZAP active scans require clear scope, intensity, and authorization.
8. **Record decisions:** block releases per policy for verified severe flaws or failed critical security tests; do not equate every WARNING-level alert with a real vulnerability.

### 13.2. Interprocedural Report Template

```text
Finding ID / Rule ID:
Commit / module / language / engine version:
Source: where data enters, how actors control it
Call chain: route -> service -> helper -> repository
Parameter & return mapping: arguments, parameters, return values
Sink: sensitive operation and exact argument position
Barriers: actual existing controls, where they take effect
Reachability: whether/where code is deployed and invoked
Evidence: static trace + runtime tests (if executed)
Classification: confirmed | needs review | false positive | not applicable
Owner / fix / regression test / rescan:
```

These fields help handlers separate **real data paths in code**, **environmental exploitability**, and **remediation priority**. For deep-analysis findings, reports are far more useful when showing **intermediate call steps**, not just the final sink line.

## 14. Practical Exercises

### Exercise 1. Determine Minimum Scope

Given program:

```js
function getValue(req) {
  return req.body.value;
}

function output(req, logger) {
  const value = getValue(req);
  logger.info(value);
}
```

**Question:** if the goal is detecting sensitive request data that might be logged, can purely intraprocedural analysis of `output` prove `value` came from the request? Is this guaranteed to be a vulnerability?

**Answer:** `output` only sees `getValue(req)` returning a value, so concluding it originates from `req.body.value` requires a model of `getValue` or interprocedural analysis. Request data being logged **is not automatically a vulnerability**: you need to know whether the data contains secrets/PII, logging policy, redaction, and who can read logs.

### Exercise 2. Safe Data Path Across Functions

```js
function readId(req) {
  return req.query.id;
}

function makeSafeQuery(id) {
  return { text: 'SELECT * FROM users WHERE id = $1', values: [id] };
}

function find(req, db) {
  return db.query(makeSafeQuery(readId(req)));
}
```

**Question:** does taint still travel through `readId` and `makeSafeQuery`? Why should SQL injection not be reported just because client data reaches `db.query`?

**Answer:** request data still passes through parameters and return values, yet enters the `values` field of a parameterized query structure for the `pg` driver. Distinguish **SQL text** from **parameter values**; context-appropriate parameterization prevents data from being interpreted as SQL syntax. Data-type validation and business authorization still need checking.

### Exercise 3. Why Context Merging Causes Wrong Conclusions

```js
function runSql(text, db) {
  return db.query(text);
}

function healthy(db) {
  return runSql('SELECT 1', db);
}

function suspicious(req, db) {
  return runSql('SELECT * FROM users WHERE id = ' + req.query.id, db);
}
```

**Question:** where might a context-insensitive analysis emit noisy alerts? What is needed to distinguish the two call sites?

**Answer:** if the tool merges the data source from `suspicious` into every invocation of `runSql`, it may falsely implicate `healthy`. Inspect **call sites**, argument mappings, and calling contexts; `healthy` passes constant SQL, whereas `suspicious` passes SQL concatenated with request input.

### Exercise 4. Spot the Testing Gap

A repo uses a Semgrep pattern looking for `db.query('SELECT ...' + input)`. CI passes with zero alerts. A developer moves SQL concatenation into `makeSql()` and leaves only `db.query(makeSql(req.query.id))` in the route.

**Question:** why is a clean report insufficient? What checks would you add?

**Answer:** the syntactic pattern only checks concatenation expressions directly in `.query()` arguments and therefore **misses cross-function data paths**. Extend taint rules with suitable analysis capability or use CodeQL global data flow with source/sink models, add a positive test for `makeSql()`, and verify behavior in an authorized environment when needed. Verify CI scanned the right files and rulesets before interpreting results.

## 15. Checklist When Reading an Interprocedural Finding

- [ ] Have the **untrusted data source**, actor control, and entry point been identified?
- [ ] Do **call sites, arguments, parameters, and return values** connect cleanly along the path?
- [ ] Does the data path pass through **object fields, global state, callbacks, promises**, or wrappers the tool may not model?
- [ ] Is the **sink** genuinely sensitive in the active driver, ORM, or framework? Which argument is interpreted as dangerous syntax?
- [ ] Is there **context-appropriate** data handling, such as SQL parameterization, or just variables/functions named “safe”?
- [ ] Have **branch paths, calling contexts, tenants, roles, and deployment config** been considered?
- [ ] Is there a risk the analysis **merged multiple call sites** and created a false positive?
- [ ] Is there a risk the tool **missed dynamic/library calls** and created a false negative?
- [ ] Did parsers, extractors, databases, rulesets/query packs, and analysis budgets operate completely?
- [ ] Does the report separate **suspicious pattern**, **verified vulnerability**, and **real-world exploitability**?
- [ ] Are there test cases for direct, variable-based, helper-based, multi-tier, and safely parameterized queries?
- [ ] Is the finding linked to a commit, owner, regression test, and verification rescan?

**Key takeaway:** **intraprocedural** analysis tracks structure and data inside one function, while **interprocedural** analysis links effects across calls, parameters, and return values. AST, CFG, call graphs, and taint analysis collaborate to find suspicious data paths; accuracy depends on library models, context, and analysis limits. Understanding this helps apply **Semgrep, CodeQL, and DAST testing with ZAP** for the right goals, verify evidence, reduce false alerts, and build reliable DevSecOps pipelines.
