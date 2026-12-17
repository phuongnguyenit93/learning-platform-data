# Control-Flow Analysis and Call Graphs

## 1. Why Must SAST Understand Program Paths?

A string-search rule might spot code containing `db.query(...)`, `exec(...)`, or `res.json(...)`. However, to assess security risk, we also must answer: **which branch leads to that call, where does the data come from, have security checks executed along every relevant path, and does the call pass through other functions?** These are the central questions of **control-flow analysis** and **call graphs** in SAST.

In the **DEVSECOPS_SAST_DAST** module, SAST is used to detect potential vulnerabilities directly in source code; DAST checks the behavior of the running application. Understanding both graphs helps learners read **Semgrep** and **CodeQL** results more accurately, distinguish actionable alerts from false alerts, and know when supplementary verification via **OWASP ZAP** or integration tests is needed. A path in a static graph represents **a possibility under the analysis model**, not automatic proof that the path occurs under specific runtime configurations and data.

Learning objectives are: construct a CFG for a short code snippet; identify branches that can bypass authentication/authorization checks; read call graphs with direct, indirect, and recursive calls; combine both graphs with data-flow analysis from *source* to *sink*; and interpret SAST results in a DevSecOps pipeline with verification steps and false-alert handling.

## 2. Control-Flow Graph (CFG)

A **CFG** describes the program locations execution can pass through and the valid transitions between them within a function or procedure. We typically represent a CFG as a directed graph `G = (V, E)`, where:

- **Vertices (`V`)**: a statement or a *basic block* — a sequence of statements with a single entry point and a single exit point in sequential flow.
- **Edges (`E`)**: possible transfers of control from one vertex to another, such as falling through, taking a true/false branch, looping, returning, or raising an exception.
- **Entry/exit**: start point and termination points. A function can have multiple `return`, `throw`, or error-exit paths.

Simple example:

```js
function discount(total, isMember) {
  if (isMember) {
    return total * 0.9;
  }
  return total;
}
```

The statement-level CFG for this function has two paths, depending on `isMember`:

```mermaid
flowchart TD
    A([Entry]) --> B{"isMember?"}
    B -- True --> C["return total * 0.9"]
    B -- False --> D["return total"]
    C --> E([Exit])
    D --> E
```

If we only read the word `return`, we do not yet know which statement executes. Looking at the CFG reveals the two outcomes are **mutually exclusive branches**. In code with security checks, a branch returning `401` or `403` must actually terminate; if it only logs and then falls through to the statement returning data, the check fails to block unauthorized access.

### 2.1. Common Control-Flow Patterns

| Code construct | Edges or vertices to consider | Significance for security review |
|---|---|---|
| Sequential statements | `A → B → C` | Do checks occur before the sensitive operation? |
| `if/else`, conditional operators | True/false conditional branches and merge points | Does any branch skip checks or data sanitization? |
| `switch` / `match` | Multiple value-based branches, possibly with default | Are unexpected values handled safely? |
| `for`, `while`, `do…while` | Back-edge to condition and loop-exit edge | Is there a zero-iteration path or early exit skipping checks? |
| `break`, `continue`, `return` | Jump to target or terminate current flow | Does code after the statement still execute on this path? |
| `try/catch/finally`, `throw` | Exception edges, handlers, and cleanup | Could an error lead to unsafe handling or skipped cleanup? |
| `await`, Promises, callbacks | Resumption after async steps and error branches | Are checks performed before or after the asynchronous operation? |

**Note:** CFG diagrams in this document are simplified models for explanation. Actual CFGs depend on language, runtime, analyzer frontend, and how thoroughly exceptions or async behavior are modeled.

## 3. Building a CFG to Detect Authorization-Bypass Paths

Consider an order-reading API in a Node.js/Express application. The snippet below is **intentionally flawed** for verification practice:

```js
async function getOrder(req, res) {
  if (!req.user) {
    return res.sendStatus(401);
  }

  const order = await repository.findById(req.params.id);
  if (!order) {
    return res.sendStatus(404);
  }

  if (req.user.role !== 'admin' && order.ownerId !== req.user.id) {
    auditDenied(req.user.id, order.id);
  }

  return res.json(order);
}
```

The author intended only an admin or the order owner to view the data. Yet in the **non-admin and non-owner** branch, the code only calls `auditDenied(...)` and then proceeds to `res.json(order)`.

```mermaid
flowchart TD
    A([Entry]) --> B{"Has req.user?"}
    B -- No --> R401["401 and return"]
    B -- Yes --> C["repository.findById(id)"]
    C --> D{"Has order?"}
    D -- No --> R404["404 and return"]
    D -- Yes --> E{"Not admin and different owner?"}
    E -- Yes --> F["auditDenied(...)"]
    E -- No --> G["res.json(order)"]
    F --> G
    R401 --> X([Exit])
    R404 --> X
    G --> X
```

The problematic path: `Entry → has req.user → has order → not admin and different owner → auditDenied → res.json(order)`. If `auditDenied` does not throw an error or end the request, a valid but unauthorized account still receives another user's data. No complex exploit string is needed in the input: just **two synthetic accounts and an order not owned by the calling account** to verify the behavior.

Fix the flaw by making the denial branch **explicitly terminate**:

```js
async function getOrder(req, res) {
  if (!req.user) {
    return res.sendStatus(401);
  }

  const order = await repository.findById(req.params.id);
  if (!order) {
    return res.sendStatus(404);
  }

  if (req.user.role !== 'admin' && order.ownerId !== req.user.id) {
    auditDenied(req.user.id, order.id);
    return res.sendStatus(403);
  }

  return res.json(order);
}
```

In the fixed code, a request taking the denial branch cannot proceed to `res.json(order)` along **normal control flow**. Still, you must verify that `req.user` is populated by trusted middleware, `ownerId` accurately represents ownership, and the `admin` role is permitted to access this resource. The CFG helps verify **path structure**; it does not inherently know which business policy is right.

### 3.1. Reading Paths One by One

For a sensitive function, you can follow these steps:

1. Identify the **sink**: where data is returned, written to the database, written to files, passed to system commands, or updates state.
2. Trace paths backward in the CFG to entry. Pay special attention to early `return`s, error branches, and branch merge points.
3. Record conditions required to traverse each edge. Ask whether the path to the sink is feasible with valid inputs and state.
4. Mark authentication, authorization, and validation checks. Confirm they **take effect on every path needing protection**.
5. Create dynamic test cases corresponding to the suspected path; do not assert a bug with certainty solely because a tool inferred a path.

In the example above, the key test case is not just “logged in, GET order returns `200`”, but “account A requests an order belonging to account B, API rejects and does not return B's data”.

## 4. Concepts for Reading CFGs More Deeply

### 4.1. Reachability — Ability to Reach a Code Point

Vertex `B` is **reachable** from `A` if there exists a directed path from `A` to `B` in the graph. For CFGs, this is typically **possibility under the model**. A path connected in the graph that requires two contradictory conditions may never occur in practice; *path-sensitive* analysis can eliminate some such cases.

Example:

```js
if (value > 10) {
  if (value < 0) {
    dangerousOperation();
  }
}
```

A CFG without condition reasoning still has a path from entry to `dangerousOperation()`, yet for a normal numeric `value`, `value > 10` and `value < 0` cannot hold simultaneously. An alert based solely on reachability can be a **false positive** if logical constraints are not evaluated. In JavaScript, when analyzing non-numeric data cases, type-coercion rules and actual types also need checking; this example assumes a numeric value for illustration.

### 4.2. Dominator — A Point That Must Be Passed Before Another Vertex

In a single-entry CFG, vertex `D` **dominates** vertex `N` if every path from entry to `N` goes through `D`. If an authentication check truly dominates the data-return point, it indicates requests must pass that check location before reaching the sink. However, **a check statement dominating a sink does not prove it checks correctly or rejects invalid users**.

In the `getOrder` example, `if (!req.user)` sits on every normal path to `res.json(order)`. Yet the ownership check fails to block unauthorized branches because a `return` or `throw` is missing after `auditDenied`. Security conclusions require inspecting **the effect of the branch**, not just the presence of an `if` statement.

### 4.3. Post-Dominator and Exit Points

Vertex `P` **post-dominates** vertex `N` if every path from `N` to the relevant exit passes through `P` in the graph model. This concept is useful when evaluating merge points and post-branch behavior, but caution is needed with **multiple exits, exceptions, non-terminating loops, and async code**. Do not treat post-dominance simply as proof that a cleanup operation always executes when exceptions occur or the process terminates.

### 4.4. Control Dependence and Data

A statement is control-dependent on a branch when whether it executes depends on the branch outcome. For instance, `auditDenied(...)` is control-dependent on the ownership condition, whereas `res.json(order)` sits **after the join point of both branches** and can be called regardless of whether the check evaluated true or false.

**Control flow** answers “which statement can run next?”, while **data flow** answers “which values can reach this location?”. Both are needed to explain many security flaws. Valid control flow does not mean data is handled safely; a value flowing from input to SQL is insufficient to conclude injection if it is properly parameterized.

## 5. How Loops, Exceptions, and Async Code Complicate Analysis

### 5.1. Loops and Fixed Points

A loop CFG has a back-edge, so infinitely many **execution traces** can exist even though the graph is finite. Static analyzers iteratively compute state information over loops until the result stabilizes in an abstract model (*fixed point*), rather than unrolling every iteration count.

```js
for (const item of items) {
  if (!item.approved) continue;
  processApprovedItem(item);
}
```

The `continue` branch ensures processing only runs for items satisfying the condition in the **current iteration**. During review, check whether `processApprovedItem` is actually guarded by the right criterion or only by a forgeable variable. If an update occurs **outside** the loop, per-item checks may not apply to that operation.

### 5.2. `try/catch/finally` and Exception Flow

```js
async function updateOrder(orderId, input) {
  const lock = await acquireLock(orderId);
  try {
    await validateAndUpdate(orderId, input);
  } finally {
    await lock.release();
  }
}
```

Along normal flow and when errors pass through `finally` per language semantics, lock release runs. Still, you cannot infer that the lock is guaranteed to be released in every scenario: process termination, lock acquisition failure, errors inside `release()`, or infrastructure failures can interfere. Analysis following only normal edges may miss `throw` and `catch` handling, yielding inaccurate security conclusions.

### 5.3. Callbacks and `async/await`

In JavaScript, a function can be passed as a callback, invoked in middleware, or executed after a Promise. Example:

```js
router.get('/orders/:id', authenticate, getOrder);
```

The application has no direct `getOrder(req, res)` line in the route registration module; the framework calls the callback on matching requests. The CFG of `getOrder` describes flow **inside the handler**, yet proving every request passes `authenticate` requires the analyzer to understand router/middleware semantics or the tester to verify runtime configuration. Seeing `authenticate` on the same route registration line does not replace authentication test cases.

## 6. What Is a Call Graph?

A **call graph** describes **which function can call which function**. In a directed graph, vertices represent functions/methods and an edge `F → G` indicates a possible call from `F` to `G` under the analysis model. While a CFG maps branches **inside a function**, a call graph maps relationships **between functions**.

Example order-reading API structure:

```js
router.get('/orders/:id', authenticate, getOrder);

async function getOrder(req, res) {
  const order = await orderService.load(req.params.id);
  return res.json(order);
}

async function loadOrder(id) {
  return orderRepository.findById(id);
}

async function findById(id) {
  return db.query('SELECT * FROM orders WHERE id = $1', [id]);
}
```

`loadOrder` and `findById` in the example would need to be attached to `orderService` and `orderRepository` respectively. This simulates module structure, not a complete immediately runnable JavaScript file.

```mermaid
flowchart LR
    R["Express router"] --> A["authenticate middleware"]
    R --> H["getOrder handler"]
    H --> S["orderService.load"]
    S --> Q["orderRepository.findById"]
    Q --> DB["db.query"]
    H --> RESP["res.json"]
```

The graph shows **potential call relationships**, without asserting execution order or that every request traverses all branches. Two edges from the router to `authenticate` and `getOrder` model framework dispatch of middleware/handler; **it does not mean the router calls them concurrently**. Call paths can also depend on `next()`, authentication failures, route matching, and framework configuration.

### 6.1. Direct, Indirect, and Recursive Calls

| Call kind | Example | Challenge for static analysis |
|---|---|---|
| Direct | `calculatePrice(order)` | Usually easy to resolve the call target |
| Object method | `service.load(id)` | Needs to know the actual type/implementation of `service` |
| Callback / higher-order function | `items.map(validate)` | Function is invoked by a library, not syntactically written as `validate(...)` at registration |
| Dynamic dispatch | `handler = handlers[type]; handler(input)` | Call target depends on runtime values and functions stored in a table |
| Reflection / plugins / dynamic modules | Loading modules or functions from config | Tool may miss targets without runtime info |
| Recursion | `walk(node)` calls `walk(child)` | Call graph contains cycles; interprocedural analysis requires bounds and convergence |
| Library / framework | Router invokes middleware or callbacks | Requires models of libraries, frameworks, and registration mechanisms |

**Static call graphs** typically estimate possible call targets by reasoning over code. **Dynamic call graphs** can be collected from execution traces, yet only reflect paths actually run. Static graphs may have edges **that do not occur in a specific run**; dynamic graphs may **miss** untested branches. Both must be interpreted according to their scope and collection method.

### 6.2. Dynamic Call Example

```js
const handlers = {
  created: handleCreated,
  cancelled: handleCancelled,
};

function processOrder(order) {
  const handler = handlers[order.status];
  if (!handler) throw new Error('Unsupported status');
  return handler(order);
}
```

Without knowing `order.status` precisely, a static call graph may emit both edges `processOrder → handleCreated` and `processOrder → handleCancelled`. That is **conservative** behavior under uncertainty. If a tool assumes only one target while runtime values can pick another, a vulnerability in the remaining branch can be missed (*false negative*).

## 7. Combining CFG and Call Graph for Interprocedural Analysis

CFGs typically start within a single function; call graphs connect functions together. When understanding how data or privileges flow across `controller → service → repository → database`, the tool must perform **interprocedural analysis**. An interprocedural model connects call sites, callee entry points, parameter values, and return values. Analysis must also handle multiple calls under **different contexts**.

Example SQL Injection risk across three functions:

```js
// HTTP handler: untrusted data source.
async function getUser(req, res) {
  const result = await userService.findUser(req.query.id);
  return res.json(result.rows);
}

// Service forwards input.
const userService = {
  findUser(id) {
    return userRepository.loadById(id);
  },
};

// Repository: intentionally unsafe example.
const userRepository = {
  loadById(id) {
    return db.query(`SELECT id, email FROM users WHERE id = ${id}`);
  },
};
```

To detect the risk, the tool needs to combine:

1. **Call graph:** `getUser → userService.findUser → userRepository.loadById → db.query`.
2. **Data flow:** the value from `req.query.id` passes into parameter `id` across two calls, and is finally interpolated into a template literal constructing SQL.
3. **Control flow:** inspects check branches or early exits in each function. In the example, no step separates data from SQL syntax.
4. **Source/sink model:** `req.query.id` is caller-influenced data; a query built via string interpolation passed to `db.query` is a dangerous point requiring review.

```mermaid
flowchart LR
    SRC["HTTP query: req.query.id"] --> C["getUser"]
    C --> S["userService.findUser(id)"]
    S --> R["userRepository.loadById(id)"]
    R --> SQL["Build SQL via string interpolation"]
    SQL --> SINK["db.query(sql)"]
```

**Note:** the diagram above depicts **data flow across calls**, not merely a call graph. A call graph by itself lacks sufficient information about argument values and does not prove a dangerous input actually reaches a sink. Even when a tool reports a source–sink path, the analyst still must verify sanitizers, data types, runtime conditions, and the actual library API.

### 7.1. Fixing the Root Cause with Parameterization

With a PostgreSQL driver supporting `$1` placeholders, fix the repository to:

```js
const userRepository = {
  loadById(id) {
    return db.query(
      'SELECT id, email FROM users WHERE id = $1',
      [id]
    );
  },
};
```

Here, `id` still travels across interprocedural calls, yet is passed as a **query parameter** instead of part of SQL syntax. The API still requires type validation, account authorization checks, and contract-compliant error handling. If a library or wrapper fails to parameterize as assumed, check the real implementation. SAST may stop alerting after the fix, but concluding “remediated” should rest on code review, tests, and re-analysis.

### 7.2. Analysis Properties That Affect Results

| Property | Meaning | Common trade-off |
|---|---|---|
| **Flow-sensitive** | Distinguishes data state before/after each statement | More expensive than order-insensitive analysis |
| **Path-sensitive** | Considers conditions of different branches | Reduces infeasible paths, prone to case explosion |
| **Context-sensitive** | Distinguishes calling contexts of the same function | More precise, higher analysis cost |
| **Field-sensitive** | Distinguishes data across different object fields | Useful for code using complex objects/structs |
| **Points-to/alias analysis** | Estimates variables/references that may point to the same object | Needed for dynamic calls and values mutated via aliases |
| **Function summary** | Summarizes a function's effect without re-analyzing it completely every time | Speeds up analysis, depends on function/library model quality |

For example, if `sanitize()` is only called in an `if (isTrusted)` branch, path-insensitive analysis may conflate sanitized and unsanitized values. Conversely, overly conservative analysis may report an infeasible path. Not every SAST tool supports all of these properties for every language and framework.

## 8. When Do CFGs and Call Graphs Cause False Alerts or Misses?

### 8.1. False Positive: Graph Allows a Path That May Not Be Feasible

A SAST alert can originate from **overly broad call-target estimation**, contradictory branch conditions, unrecognized sanitizers, or library wrappers already enforcing proper controls. For example, a call graph assumes an interface can invoke every implementation, while deployment config instantiates only a safe implementation. Closing a false alert requires proving **configuration, call paths, data, and tool assumptions**, not merely writing “could not reproduce”.

### 8.2. False Negative: Model Missing Edges or Sources/Sinks

SAST can miss flaws if calls go through reflection, callbacks, dynamically generated code, unmodeled libraries, uncovered rules, or data flows through mechanisms the tool does not understand. A CFG built only over normal edges can miss `catch` handling or async branches. Therefore, **absence of alerts is not proof that all paths are safe**.

### 8.3. Issues in Data or Business Authorization

A tool can see code calling `authorize(order, user)` before returning data without knowing whether `authorize` enforces the policy “order owner or admin may view”. **Unit/integration tests with synthetic users, roles, and resources** are needed to verify. For multi-tenant authorization, test at least two tenants within scope. DAST provides runtime behavioral evidence, while checking root causes in code still relies on code review and static analysis.

## 9. Reading Semgrep and CodeQL Results Related to Program Flow

### 9.1. Semgrep

**Semgrep** supports syntactic pattern checks and, with appropriate rules/configurations, data-flow analysis. In a repository with the CLI installed, an illustrative JSON report can be generated with:

```bash
semgrep scan --config auto --json --output semgrep-report.json .
```

`--config auto` selects rules automatically and **does not guarantee** rules exist for all CFGs, call graphs, injections, or authorization checks in the project. In CI, pin versions, rulesets, and scan scopes so results are reproducible. When reading alerts, record **rule ID, file, line, pattern context, confidence (if present), source/sink kind, and remediation guidance**. A simple rule might only detect a `db.query` pattern using a template literal; it must not be presented as proof of full interprocedural analysis.

### 9.2. CodeQL

**CodeQL** has code models and a query language for many static problems, including control flow and data flow for supported libraries/languages. Results of data-flow queries can display a **sequence of steps from source to sink** so readers can trace calls. In GitHub code scanning, alerts can link commits, locations, and triage status.

Conceptual flow of a CodeQL job:

```text
Checkout exact commit
    → set up environment and target language(s)
    → create/extract appropriate CodeQL database
    → run selected security query suite
    → collect SARIF / alerts with data paths
    → triage → fix → re-analyze
```

If integrating via GitHub Actions, choose supported `github/codeql-action` versions, languages, and build modes appropriate at deployment time. Do not assume CodeQL automatically understands every reflection, callback, or framework; result quality depends on models and queries. For interprocedural paths, inspect each argument pass, return value, wrapper function, and blocking condition rather than only the underlined sink line.

### 9.3. How to Read a Path-Based Alert

| Information | Questions to ask |
|---|---|
| Entry point | Which request, event, job, or public API can trigger the flow? |
| Source | Which value is untrusted? Is it actually controlled by users/partners? |
| CFG branches | Which conditions must hold to reach the sink? Are any paths infeasible? |
| Call graph | Which intermediate functions, callbacks, adapters, and libraries participate? |
| Data flow | Which parameters/returns/fields does data pass through? Is it modified or cleaned? |
| Guard/sanitizer | Does the check take effect on **every path needing protection**? Is it the right mechanism for the sink? |
| Sink/impact | What sensitive operation executes and with what privileges/data? |
| Runtime evidence | Do tests or DAST confirm the behavior in staging? |
| Decision | Fix, mark insufficient evidence, or false positive with rationale? |

**Do not equate “a path was found” with “proven exploitable”.** Static paths help form vulnerability hypotheses; dynamic testing, code review, and configuration verification assess real-world impact.

## 10. Supplementing Dynamic Verification with DAST and Integration Tests

**DAST** tests the running application over HTTP/APIs. For the authorization-bypass example in section 3, a test scenario with two synthetic accounts can verify expected behavior:

```gherkin
Feature: Order read authorization control

  Scenario: Order owner can read their own resource
    Given A is logged in and owns orderA on staging
    When A sends GET /api/orders/orderA
    Then the API returns 200 with allowed data for orderA

  Scenario: Customer cannot read another user's order
    Given A and B are two distinct accounts
    And B owns orderB
    When A sends GET /api/orders/orderB
    Then the API rejects per authorization contract
    And the response contains no private data of orderB
    And orderB is not modified
```

A pseudocode implementation:

```python
def test_cannot_read_foreign_order(api_client, fixture):
    token_a = fixture.token_for("customer-a")
    order_b = fixture.order_for("customer-b")

    response = api_client.get(
        f"/api/orders/{order_b.id}",
        headers={"Authorization": f"Bearer {token_a}"},
    )

    assert response.status_code in (403, 404)  # Per actual API contract
    assert order_b.private_marker not in response.text
```

This is pseudocode; `api_client` and `fixture` must be provided by the project. In a real test case, assert **one** status code matching the API contract, check all sensitive fields, and verify data state. With an HTTP client, the API returning `403` for A/B is behavioral evidence of the **running staging version**; it does not by itself guarantee all other branches and endpoints are safe.

**OWASP ZAP** is helpful for various web and API issues, yet a ZAP Baseline scan does not automatically understand an order-ownership permission matrix. You must configure accounts, contexts, endpoints, and dedicated scenarios for authenticated checks. Run scans in **authorized environments**, use synthetic data, limit load, and redact requests/responses that may contain tokens. DAST adds behavioral evidence for executed paths; it does not replace reading CFGs/call graphs to find untested branches.

## 11. Bringing CFG/Call-Graph Checks into CI/CD

Each verification layer should answer a specific question and retain evidence:

| Pipeline stage | Check | Evidence/artifacts to store |
|---|---|---|
| Development or pull request | Semgrep with codebase ruleset; review guards before sinks | File/line, rule, commit, new findings needing triage |
| Deep analysis on main or scheduled | CodeQL with queries for appropriate source–sink/call paths | SARIF, call/data-flow paths, database/query versions |
| Unit tests | Test `if`, `return`, and exception branches in sensitive functions | Test results by case ID; denied and allowed cases |
| Staging integration tests | Multiple accounts/tenants/roles for endpoints holding private data | HTTP responses, data state, build/fixture version |
| Staging DAST | ZAP/HTTP tests within authorized scope, accounts, and limits | Dynamic report, URLs, config, alert disposition status |
| Release gate | Reconcile verified findings and mandatory tests | PASS/FAIL/BLOCKED/NEEDS_REVIEW, owner, time-bound exceptions |

```mermaid
flowchart TD
    A["PR / commit"] --> B["Semgrep: rules on changed code"]
    B --> C["Review dangerous branches"]
    C --> D{"Verified flaw?"}
    D -- Yes --> E["Fix code and add regression tests"]
    E --> A
    D -- No --> F["Build and integration tests"]
    F --> G["Deploy staging with synthetic data"]
    G --> H["DAST + role-based authorization tests"]
    H --> I["CodeQL/deep tracing and triage"]
    I --> J{"Sufficient evidence per policy?"}
    J -- No --> E
    J -- Yes --> K["Release evaluation"]
```

Blocking rules must be transparent: **do not let a newly verified high-risk finding pass**, yet do not block indefinitely solely on an unverified alert or an infeasible path. Unverified results need an owner and triage SLA. Tests failing due to environment/missing-data issues should record `BLOCKED` rather than `PASS`. Risk-acceptance exceptions must specify scope, approver, rationale, and expiration.

To avoid *false green*, the pipeline must store **commit SHA, tool versions, rule/query packs, build config, tested branches/endpoints, fixture versions, skipped tests, and reasons**. If reports contain HTTP requests/responses, redact tokens, cookies, and sensitive data before archiving artifacts or sharing for triage.

## 12. Practice Exercise: Build Graphs and Verify an Alert

Read the simulated order-status update handler below:

```js
async function changeStatus(req, res) {
  if (!req.user) return res.sendStatus(401);

  const order = await orderService.load(req.params.id);
  if (!order) return res.sendStatus(404);

  if (order.ownerId !== req.user.id && req.user.role !== 'admin') {
    auditDenied(req.user.id, order.id);
  }

  await orderService.setStatus(order.id, req.body.status);
  return res.sendStatus(204);
}
```

**Tasks:**

1. List the branches from entry to the `orderService.setStatus(...)` call; pinpoint the non-terminating denial path.
2. Draw a function-level call graph with `changeStatus`, `orderService.load`, `auditDenied`, and `orderService.setStatus`.
3. Identify **sources** `req.params.id` and `req.body.status`; distinguish the fact that these values enter the service from whether they can cause SQL Injection or unauthorized status updates. Call graph alone cannot answer those two questions.
4. Propose a code change so the unauthorized branch stops before updating; add tests for customer A modifying B's order and for invalid order statuses.
5. Design a DAST/API test scenario on staging using **synthetic data**, stating success criteria and evidence to store.

**Solution hint:** the branch `order.ownerId !== req.user.id && req.user.role !== 'admin'` logs an audit entry and still allows `setStatus`. Add `return res.sendStatus(403)` in the denial branch, then validate allowed status transitions per business policy before calling `setStatus`. For update operations, do not check HTTP status alone: compare **before/after order state** to verify an unauthorized user did not alter data. If `setStatus` accepts unvalidated status values or constructs dynamic SQL, further assess data flow and query construction; that conclusion **cannot be derived solely from a call diagram**.

## 13. Checklist for Analyzing a SAST Finding

- [ ] Identify the **entry point**, **sink**, and behavior needing protection.
- [ ] Build the CFG or read relevant branches: `if/else`, `return`, `throw`, loops, and error handling.
- [ ] Inspect all paths potentially reaching the sink; mark conditions, guards, and merge points.
- [ ] Confirm calls can pass through controllers, services, repositories, callbacks, or framework middleware.
- [ ] Distinguish **call graph** from **data-flow path**; inspect arguments, returns, and sanitizers when conclusions depend on data.
- [ ] Check whether paths are actually feasible or constrained by contradictory conditions.
- [ ] Assess whether the tool models exceptions, async code, libraries, and dynamic dispatch.
- [ ] Read the full rule ID, location, version, source/sink, and conditions of the Semgrep/CodeQL alert.
- [ ] Create risk-appropriate dynamic test cases; use synthetic accounts/data and authorized staging scope.
- [ ] Record triage outcome, false-positive rationale, fix commit, and regression tests; do not disable rules recklessly.
- [ ] Feed evidence-backed outcomes into CI/CD with clear `PASS/FAIL/BLOCKED/NEEDS_REVIEW` states.

## 14. Summary

**CFGs** show which branches and exit points a function can traverse; **call graphs** show call relationships between functions. When combined with **data flow**, SAST can detect issues such as authorization checks failing to block paths to sensitive operations, or request data flowing across layers into unparameterized SQL. These models always have limits due to dynamic code, libraries, runtime conditions, and complex business rules.

In **DEVSECOPS_SAST_DAST**, learners should use **Semgrep/CodeQL** to form code-based hypotheses, read and verify each path, use **ZAP alongside API tests** to verify deployed behavior, and record results and regression tests in CI/CD. Understanding CFGs and call graphs leads to more defensible conclusions, both handling false alerts appropriately and reducing the risk of missing real security flaws.
