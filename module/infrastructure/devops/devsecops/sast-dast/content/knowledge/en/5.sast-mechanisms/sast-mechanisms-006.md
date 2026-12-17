# Distinguishing Pattern Matching from Semantic Analysis

## 1. Why Distinguish the Two Approaches to Bug Detection in SAST?

**SAST (Static Application Security Testing)** analyzes a program without running the application to locate structures and paths that may cause security flaws. Beginners often see a tool flag a dangerous line of code and assume it “understands the program”. Yet there are multiple analysis levels, from finding a character string in a file to determining whether untrusted input can propagate across multiple functions to a sensitive operation.

In the **DEVSECOPS_SAST_DAST** module, distinguishing **pattern matching** from **semantic analysis** helps select suitable techniques, read Semgrep/CodeQL results, verify false alerts, and complement checks with DAST via OWASP ZAP in CI/CD. Not all results from one SAST tool use the same mechanism; **Semgrep supports structural matching and taint analysis depending on configuration**, while **CodeQL can express semantic relationships, control flow, and data flow via queries**. Precision always depends on language, rulesets, library models, and actual configuration.

For example, searching for the string `query(` in a repository may hit both safely parameterized SQL queries and queries directly concatenating user input. A pattern match only proves **there is a structure worth inspecting**; assessing SQL Injection likelihood requires understanding input values, query construction, and how the SQL library handles parameters.

After this lesson, learners can:

- Distinguish text search, AST matching, and semantic-based analysis.
- Explain the roles of names/types, CFG, call graphs, data flow, taint, and calling context.
- Read a finding as a **hypothesis to verify**, identifying false positives or false negatives based on evidence.
- Choose fast rules for pull requests and deeper queries by risk, then cross-check with DAST/API testing.
- Design blocking criteria and evidence retention in a DevSecOps pipeline.

## 2. Three Analysis Levels Commonly Lumped Together as “Pattern Finding”

The term *pattern* can refer to regular expressions over text or syntactic structures in an AST. The two cases differ substantially.

| Level | Input the tool observes | What it can recognize | What is **insufficient** to conclude |
|---|---|---|---|
| **Text / regex search** | Characters in files | Keywords, function names, secret-like strings, text patterns | Whether syntax is actually a call or just in a comment/string; whether data is dangerous |
| **Syntactic structure matching (AST)** | Nodes representing statements, expressions, calls, arguments, code blocks | Structurally equivalent code patterns despite variable renames or formatting | Runtime constraints, indirect calls, data trustworthiness, and actual function effect |
| **Semantic analysis** | Syntax combined with name/type info, control flow, data propagation, calls, and program models | Source–sink links, branches and conditions, cross-function behavior, effects of certain checks | May still lack runtime info, business permissions, config, or unmodeled paths |

The boundary is not three isolated boxes. A **hybrid rule** might start from an AST pattern to locate sources/sinks and then run a taint-propagation algorithm, or use a CodeQL query finding call types constrained by data-flow analysis. *Semantic* is also not a single on/off switch: a tool may understand function names without interprocedural analysis, or have data flow without evaluating execution feasibility of all paths.

### 2.1. Searching Code-Like Strings Easily Mismatches

```js
// FIXME: review db.query using concatenated strings before release.
const example = "db.query(req.query.id)";

// A real parameterized call (per PostgreSQL driver):
const rows = await db.query('SELECT id FROM users WHERE id = $1', [id]);
```

Searching for `db.query(` as text can match **comments**, **string literals**, and valid calls. Regex can help find simple indicators across many files, yet by itself cannot tell which parts are executable code. These limits become clearer with multi-line code, aliasing, dynamic generation, or template strings.

### 2.2. AST Helps Recognize Statement Structure

Given code:

```js
const output = executeCommand(userInput);
```

A simplified AST looks like:

```text
VariableDeclaration
└── CallExpression
    ├── callee: Identifier(executeCommand)
    └── arguments[0]: Identifier(userInput)
```

A syntactic pattern “call `executeCommand` with one argument” can match regardless of whitespace, line breaks, or argument variable name. Yet the AST of one line **cannot by itself answer** whether `userInput` came from a request or a constant, which `executeCommand` function is targeted when multiple definitions exist, or whether the call occurs on a reachable branch.

## 3. Pattern Matching: Mechanism, Benefits, and Boundaries

A pattern-based rule asks a question like: **“Does code with this structure exist?”** A pattern can specify a function call, expression, `if` block, or syntactic relationship between code parts. Pattern specificity determines result count and noise level.

### 3.1. Example from a Semgrep Pattern

Suppose a team wants to review uses of `exec(...)` in JavaScript because it is sensitive when arguments can contain untrusted data. A **simple structural** Semgrep rule is illustrated below:

```yaml
rules:
  - id: review-exec-call
    languages: [javascript]
    severity: WARNING
    message: Review exec call and source constructing the command.
    pattern: exec($COMMAND, ...)
```

The illustrative scan command below assumes the rule is saved in `rules/review-exec.yml`:

```bash
semgrep scan --config rules/review-exec.yml .
```

`$COMMAND` is a **metavariable** representing an expression; `...` represents possible additional arguments. The pattern spots a matching call name, yet does not prove injection:

```js
import { exec } from 'node:child_process';

exec('echo ready');             // Constant command: still matches pattern.
exec(req.query.command);        // Untrusted HTTP input: worth inspecting.
```

Because both match, this rule should create a **review task**, not mark every finding as a verified vulnerability by default. Furthermore, an alias like `const run = exec; run(input);` or framework-specific syntax may go unrecognized by a simple `exec(...)` name pattern. Modeling bindings and aliases depends on the analysis performed.

> The illustrative scope is a rule locating sensitive API usage sites, not a complete security ruleset for shell command injection. Real applications must distinguish standard `child_process.exec`, unrelated same-named functions, data sources, validation, permissions, and process-invocation mechanisms.

### 3.2. Combining Multiple Patterns to Increase Selectivity

Many tools let you combine conditions such as **required pattern**, **excluded pattern**, **inside a specific code block**, or **metavariable value satisfying a constraint**. For example, to audit SQL built with template strings and passed to a query function, you can restrict patterns to query modules instead of matching every `query(`. Adding constraints reduces false alerts, yet can also create **false negatives** if function names change, wrappers are used, or alternate call paths exist.

When authoring rules, use a small sample set of **cases that must match** and **cases that must be ignored**; verify the rule does not merely match the snippet used to write it. Version rules carefully because minor edits can alter alert counts across the whole repository.

### 3.3. When Is Pattern Matching Especially Useful?

- Banning or reviewing a clearly defined API, such as a deprecated cryptographic function.
- Detecting configurations or anti-patterns with stable code structure.
- Checking internal security conventions, such as every sensitive endpoint registering appropriate middleware (paired with review since patterns may miss dynamic flows).
- Fast feedback when developers open pull requests, helping fix issues close to the code.
- Finding triage starting points before running costlier semantic analysis.

Its strengths are explainability and typically fast execution on well-defined patterns. Its limitation is results being too broad if rules are vague, or too narrow if code is written in unexpected shapes.

## 4. Semantic Analysis: What More Must the Tool Know?

**Semantics** is information enabling understanding of which objects code references and which behaviors it can perform, beyond syntactic shape. Analysis layers typically cooperate:

| Analysis layer | Question | Role in security detection |
|---|---|---|
| **Name/binding resolution** | Which function does `query` or `exec` point to? | Reduces confusion over colliding names; finds calls through imports or aliases when supported |
| **Type inference / type info** | Is the value a string, number, object, or library type? | Distinguishes APIs, methods, and valid operations by type |
| **Control-Flow Graph (CFG)** | Which branches, loops, `return`, `throw` can be traversed? | Checks whether guards actually block paths to sensitive operations |
| **Call graph** | Which function can call which function? | Connects HTTP handlers, services, repositories, libraries, and callbacks |
| **Data flow** | Which values and transforms lead from point A to B? | Determines whether input affects a sink's parameter |
| **Taint analysis** | Can untrusted data reach a sink without safe handling? | Finds potential injections, data leaks, and dangerous flows |
| **Path/context sensitivity** | Are path conditions and function calling contexts distinguished? | Reduces infeasible paths and conflation across calls to the same function |
| **Library/framework modeling** | How does the tool understand `db.query`, routers, sanitizers, and custom APIs? | Recognizes sinks and behavior not written directly in project code |

Not every analyzer includes all layers, and each layer has varying degrees of detail. *Understanding semantics* does not mean fully reproducing a live execution. Programs using reflection, dynamic dispatch, native modules, plugins, or runtime-generated code can leave graphs missing edges or over-approximating.

### 4.1. CFG Helps Verify Guard Branches

Consider code intentionally missing `return`:

```js
async function getOrder(req, res) {
  const order = await repo.load(req.params.id);
  if (!order) return res.sendStatus(404);

  if (order.ownerId !== req.user.id) {
    auditDenied(req.user.id, order.id);
  }

  return res.json(order);
}
```

A syntactic pattern sees an `if` checking ownership, yet **control flow** shows both branches merge back at `res.json(order)`:

```mermaid
flowchart TD
    A([Entry]) --> B["Load order"]
    B --> C{"Order found?"}
    C -- No --> D["return 404"]
    C -- Yes --> E{"Different owner?"}
    E -- Yes --> F["auditDenied(...)"]
    E -- No --> G["res.json(order)"]
    F --> G
    D --> H([Exit])
    G --> H
```

The non-owner path can still return data. Fix by **terminating the request** in the denial branch, e.g., `return res.sendStatus(403)` per the API contract. However, the CFG alone does not know whether `req.user` is authenticated or `auditDenied` throws; inspect related functions and the runtime model.

### 4.2. Data Flow Tracks Values, Not Just Variable Names

Consider the following:

```js
const raw = req.query.userId;
const copied = raw;
const sql = `SELECT id FROM users WHERE id = ${copied}`;
await db.query(sql);
```

A pattern looking only for `db.query(req.query.userId)` will **not match**, because the code uses intermediate variables. Data-flow analysis can connect `req.query.userId → raw → copied → sql → db.query`. This is why a flaw can be detected even when not written in a direct form. Analysis still needs to understand how `db.query` processes SQL strings and the execution environment.

### 4.3. Taint Analysis Adds Sources, Sinks, and Sanitizers

In a common model:

- **Source**: where untrusted data enters, such as query params, body, headers, or values from external systems.
- **Propagation**: how data transfers through assignments, string concatenation, functions, properties, and return values.
- **Sink**: sensitive operation location, such as building dynamic SQL, running system commands, outputting HTML, or logging sensitive data.
- **Sanitizer/validator**: handling step trusted by the model as sufficient to make data safe **for a specific sink**, not a universal “cleaning” function for every context.

A data path from source to sink is called a **taint path** if the analysis determines untrusted input can still affect the sink under the model. Yet having a static path does not guarantee feasibility; having a validation step does not guarantee safety if validation fits the wrong context or is bypassed on another branch.

```mermaid
flowchart LR
    SRC["req.query.userId (source)"] --> A["raw"]
    A --> B["copied"]
    B --> C["Concatenated into SQL string"]
    C --> SINK["db.query(sql) (sink)"]
    B --> P["SQL parameter binding"]
    P --> SAFE["Parameterized query"]
```

The final two branches illustrate two ways of using the same input: **concatenating into query syntax** carries risk, while **passing as a parameter value** separates data from the SQL statement via the appropriate driver API.

## 5. End-to-End Example: Same API, Three Different Conclusion Levels

Suppose a Node.js API receives a user ID from a request and queries PostgreSQL. The examples below are solely for code analysis in a test environment.

### 5.1. Case A — Direct Concatenation into Query

```js
async function findUser(req, db) {
  const userId = req.query.id;
  const sql = `SELECT id, email FROM users WHERE id = ${userId}`;
  return db.query(sql);
}
```

A regex searching for `SELECT` or `db.query` sees a signal but has low selectivity. An AST pattern looking for **template strings passed directly** into `db.query(...)` may miss it because SQL is assigned to `sql`. Data-flow/taint analysis can trace `req.query.id → userId → sql → db.query` and form a **SQL Injection** hypothesis because input dictates part of SQL syntax. To confirm real impact, verify data types, driver, and whether the call path is enabled in the application.

### 5.2. Case B — Across Service and Repository Layers

```js
async function handleUser(req, res) {
  const rows = await userService.findById(req.query.id);
  return res.json(rows);
}

const userService = {
  findById(id) {
    return userRepository.runLookup(id);
  },
};

const userRepository = {
  runLookup(id) {
    return db.query(`SELECT id FROM users WHERE id = ${id}`);
  },
};
```

Here, a pattern looking for `req.query` directly inside the SQL command does not match; interprocedural analysis must connect `handleUser → userService.findById → userRepository.runLookup → db.query`, then propagate taint across arguments and return values. The **call graph** indicates which functions can be called, while **data flow** tracks which values cross each edge. Call graph alone is insufficient to conclude request input reaches SQL.

### 5.3. Case C — Proper Parameterization

```js
async function findUserSafe(req, db) {
  const raw = req.query.id;
  if (typeof raw !== 'string' || !/^[1-9]\d*$/.test(raw)) {
    throw new Error('Invalid user ID');
  }

  return db.query(
    'SELECT id, email FROM users WHERE id = $1',
    [raw]
  );
}
```

With a PostgreSQL driver supporting `$1` placeholders, data is passed as a **parameter value**, not concatenated into SQL syntax. A pattern matching only `db.query` or variable name `raw` can still alert, yet an analysis aware of API semantics distinguishes **bound values** from **dynamically constructed statement strings**. The code still needs to convert validation errors into valid API-contract responses and **check access permissions** for private data; parameterization does not satisfy those requirements.

| Case | Simple string/pattern result | What semantic analysis adds | Reasonable conclusion |
|---|---|---|---|
| A: input into SQL via variable | Sees `db.query`, may miss indirect string | Traces HTTP source and variable propagation | Risk needing verification and fix |
| B: input across two function layers | Easily missed if pattern inspects one function | Call graph + interprocedural data flow | Risk if call/SQL models fit |
| C: input bound via `$1` | Still sees `db.query` so may produce noise | Understands database API parameter positions | Parameterization eliminates this SQL-concatenation pattern |

**Do not assume** a specific tool always catches A/B or completely eliminates C. Actual findings vary by rule/query pack, version, config, and library support. The example also does not imply numeric-only input makes a concatenated query safe in all environments: **parameterization** remains the primary defense when passing values into SQL.

## 6. Conditions, Types, and Context Change Outcomes

### 6.1. Path Exists in CFG Yet Is Infeasible

```js
function check(value) {
  if (value > 100) {
    if (value < 0) {
      sensitiveOperation(value);
    }
  }
}
```

When `value` is guaranteed to be a normal number, no value can simultaneously be greater than `100` and less than `0`. A reachability-only CFG analysis may treat `sensitiveOperation` as reachable; **path-sensitive** analysis with condition reasoning can prune the contradictory path. In untyped JavaScript, type coercion and runtime types also must be examined to confirm numeric assumptions.

### 6.2. Same Function Name, Different Binding

```js
function exec(command) {
  return `Preview only: ${command}`;
}

exec(req.query.command);
```

An AST pattern matching `exec(...)` may alert as if it were a shell command, yet here `exec` is a local function merely returning a string without executing OS commands. **Name resolution** reduces this confusion when the tool resolves the true definition. Conversely, if `exec` is actually imported from `node:child_process`, risk must be evaluated differently. Local functions can change over time, so triagers still inspect bindings on the scanned commit.

### 6.3. Same Function Called in Different Contexts

```js
function render(value) {
  return `<span>${value}</span>`;
}

render('public status');
render(req.query.message);
```

Two calls to the same `render` function have different data sources. **Context-sensitive** analysis can distinguish call contexts and inputs when finding paths to sinks, avoiding applying one verdict to all calls. Still, evaluating real XSS requires knowing how the HTML string enters the DOM, whether context-appropriate escaping exists, and whether the browser executes the content.

### 6.4. No Single Sanitizer Fits Every Sink

A value safe when bound as a SQL parameter is not automatically safe when embedded in HTML, URLs, shell commands, or file paths. For instance, `encodeURIComponent(value)` serves URL-component encoding, not shell command escaping. Likewise, `escapeHtml(value)` does not replace SQL query controls. Static rules declaring the wrong sanitizer can create **dangerous false negatives**; models must match each sink and framework.

## 7. Limits, Costs, and Trade-Offs of Deeper Analysis

| Aspect | Structural pattern matching | Semantic analysis with data/control flow |
|---|---|---|
| Direct question | Where do notable code structures appear? | Which branches and functions can values/behaviors traverse? |
| Rule authoring effort | Often fast for simple patterns | Requires source/sink models, framework models, and queries or config |
| Speed and resources | Generally lighter for local patterns | Can cost more CPU/memory for interprocedural and large paths |
| Context | Mainly around the matched structure | Can connect multiple statements, functions, and constraints when supported |
| False positives | Likely when same syntax means different things | Reduces some noise; still has infeasible paths and model errors |
| False negatives | Misses alternative syntax/aliases/intermediate variables | Misses when sources/sinks, libraries, call edges, or analysis bounds are lacking |
| Result explanation | Easy to show code snippet and matched pattern | Must present paths, assumptions, and transforms for human verification |
| Best fit | Fast guardrails, anti-patterns, deprecated APIs | Multi-layer injections, data leaks, multi-step dependent logic |

**Complexity does not guarantee absolute accuracy.** A poorly modeled semantic query can miss flaws; a structural pattern tailored to a concrete anti-pattern can be highly effective. Conversely, an interprocedural security rule lacking framework models may both false-alert and miss bugs. Confidence must be evaluated through **test cases, false-positive rate, coverage, and triage experience** on your codebase.

### 7.1. “Sound” and “Complete” Analysis in Practice

In theory, an analysis **sound** for a property class may require never missing violations defined by the model, typically trading off excess results. **Complete/precise** in the sense of zero false alerts is a different goal. On real languages and frameworks, tools must bound time, scope, runtime models, and cost, so **never equate “semantic analysis” with a guarantee of zero false positives/false negatives**.

For application security, what matters more is knowing the **analysis assumptions**: language version, whether dependencies are analyzed, whether callbacks are recognized, which build configuration is used, and which source/sink kinds are supported.

## 8. Semgrep and CodeQL in This Picture

### 8.1. Semgrep: From AST Patterns to Taint Mode

Semgrep is widely known for readable **syntactic patterns with metavariables**. Depending on product, mode, version, and config, it also offers data-flow analysis, including **taint mode**. Therefore, avoid saying “Semgrep is just regex” or “every Semgrep rule understands full semantics”.

An illustrative taint rule can declare sources from query parameters and a sink at a sensitive function call:

```yaml
rules:
  - id: review-user-input-to-exec
    languages: [javascript]
    mode: taint
    severity: ERROR
    message: Request data may reach exec; verify.
    pattern-sources:
      - pattern: req.query.$FIELD
    pattern-sinks:
      - pattern: exec($COMMAND, ...)
```

This rule **illustrates a source–sink model**, with clear limits: it does not yet handle all ways of reading request parameters, aliases, other execution functions, callback patterns, or verifying the identity of `exec`. It is not a complete production config and does not by itself prove exploitable risk. In particular, selecting sanitizers must rest on **semantics matching the sink**, not tossing any function named `sanitize` into the list and assuming data is always safe.

Illustrative run command on a repository with the rule saved in `rules/taint-exec.yml`:

```bash
semgrep scan --config rules/taint-exec.yml --json --output semgrep-report.json .
```

Pin Semgrep and ruleset versions in CI, test rules against **samples expected to alert and samples expected not to alert**, and inspect how the tool actually interprets patterns/taint. Features and behavior can differ across versions, languages, and configurations.

### 8.2. CodeQL: Semantic Models and Queries

**CodeQL** builds queries over a database representing source code. With appropriate languages and query libraries, it can find structures, call relationships, or data flows from source to sink, and emit paths aiding triage. Results also depend on how **query packs** define sources, sinks, propagation, barriers, and framework models.

A **conceptual** SQL Injection query (not directly runnable QL code) can be described as:

```text
SOURCE:  input obtained from HTTP request
FLOW:    assignments, concatenation, parameter passing, returns, intermediate calls
SINK:    dynamic SQL construction argument passed to query API
GUARD:   recognize valid parameterization or control operations
REPORT:  source → sink paths not proven safe
```

In GitHub code scanning, CodeQL alerts can include data paths, file info, locations, and analysis version. When using GitHub Actions or CodeQL CLI, choose versions and database-creation modes suited to the current repository; do not assume CodeQL automatically understands every framework, plugin, or custom query layer without models.

### 8.3. Do Not Pick Tools Solely by “Pattern” vs. “Semantic” Labels

Tool choice should depend on **project languages, bug classes, rule/query quality, integration fit, and triage capacity**. You can use Semgrep for fast anti-pattern guardrails on PRs, CodeQL for deep data-flow queries, and custom rules when monitoring internal APIs. Depending on bug class, a Semgrep taint rule may also provide the needed analysis; do not assume every interprocedural requirement forces switching tools.

## 9. Triaging Alerts: From Tool Output to Evidence-Backed Conclusions

When SAST emits a finding, owners should proceed in order:

1. **Record context:** commit SHA, file/line, rule ID, tool version, framework, target environment, and initial priority.
2. **Read hypothesis:** which pattern matched, or which source/sink formed the suspected flow? Is a data path provided?
3. **Check binding and types:** which function is called, where is it imported from, are there wrappers/aliases or overloads?
4. **Check path:** inspect CFG branches, conditions, intermediate calls, validation, and early exits. Is the reported path feasible under data/contracts?
5. **Verify impact:** code review, unit/integration tests, and when needed, controlled DAST on staging with synthetic data.
6. **Decide:** verified flaw, false alert, insufficient evidence, or bounded accepted risk. Assign owner, rationale, and SLA.
7. **Close the loop:** fix root cause, add regression tests, rescan exact build, retain post-fix evidence.

### 9.1. Two False-Positive Examples

**Example 1: colliding function name.** Rule catches `exec(...)` yet actual binding is an internal preview function that does not invoke a shell. Once the definition and all relevant call paths are verified, the name-based rule alert may not apply.

**Example 2: path lacking feasible conditions.** Tool shows branch `value > 100` then `value < 0` reaching a sink, yet value is guaranteed numeric with no path bypassing those bounds. Record type assumptions and branch checks explicitly before closing as false alert.

### 9.2. Two False-Negative Examples

**Example 1: alias.** Rule only matches `exec(value)`, whereas real code runs `const run = exec; run(value)` and the rule lacks binding analysis. Finding is missed due to an overly narrow pattern.

**Example 2: missing framework model.** HTTP request data passes through an adapter or callback unmodeled by the tool; taint breaks even though runtime input reaches the sink. Add queries/rules/library models and targeted tests.

A suppression should be **narrow** by rule and location, with rationale, owner, and review date. Do not disable an entire ruleset just to avoid noise. When reporting “no issues found”, record the **analyzed scope** rather than treating it as proof the whole application is safe.

## 10. What Does DAST Verify That SAST Cannot Be Certain Of?

SAST observes code and models, while **DAST (Dynamic Application Security Testing)** exercises the running app and inspects responses. For path-sensitive issues, DAST helps test whether runtime conditions actually produce faulty behavior. However, a routine automated scan does not guarantee coverage of all endpoints, login sessions, or business flows.

Recall the authorization flaw from section 4: to verify, create completely synthetic **customer A**, **customer B**, and **order B** on staging. Send a request with A's token to order B's ID and verify the API rejects it without leaking B's data. If the app was configured so ZAP only scanned unauthenticated URLs, **zero alerts** says nothing about this authorization case.

```gherkin
Feature: Order read authorization

  Scenario: Resource owner can read their own order
    Given account A is logged in and owns orderA
    When A sends GET /api/orders/orderA
    Then the API returns 200 with allowed info of orderA

  Scenario: Another user is denied
    Given B owns orderB and A lacks permission to read orderB
    When A sends GET /api/orders/orderB
    Then the API rejects per authorization contract
    And the response contains no private data of orderB
    And orderB state is unchanged
```

**OWASP ZAP** is suitable for checking many HTTP behaviors and staging configurations. ZAP Baseline can serve as initial passive observation, yet flows requiring sessions/accounts and authorization tests must be configured or scripted separately. Active scans run only on authorized targets, with load limits and synthetic data. SAST findings tell you **where to investigate in code**; runtime tests tell you **what behavior is observed on the deployment**. The two forms of evidence complement each other.

## 11. Bringing Both Analysis Mechanisms into CI/CD

A pipeline can combine the speed of local rules with deep analysis and dynamic checks:

```mermaid
flowchart TD
    A["Pull request / commit"] --> B["AST pattern matching and fast security rules"]
    B --> C{"New finding needing review?"}
    C -- Yes --> D["Triage, fix, and add tests"]
    D --> A
    C -- No --> E["Build, unit and integration tests"]
    E --> F["Semantic/data-flow analysis per policy"]
    F --> G["Deploy staging with synthetic data"]
    G --> H["ZAP DAST and risk-based API tests"]
    H --> I{"Sufficient evidence for release gate?"}
    I -- Not yet --> D
    I -- Yes --> J["Review and approve release"]
```

The diagram is **an illustrative layout**; in real systems, CodeQL may run alongside builds or on a separate schedule depending on compute budget and language support. Not every new alert must fail a build immediately; blocking policies should align with **impact, confidence, verified evidence, and release requirements**.

| Step | Work performed | Criteria/evidence |
|---|---|---|
| **Fast PR** | Semgrep pattern/AST, secret checks, and new-rule tests | Rule, location, commit; new alerts have owners |
| **Deep analysis** | Semgrep taint or CodeQL data/control flow by risk type | Propagation path, source/sink, query/rule version, and library models |
| **Unit tests** | Test guard branches, error handling, and boundary values | Deterministic test cases separating valid/denied behavior |
| **Staging** | API integration tests and DAST on authorized endpoints | Report linked to URLs, test accounts, and build; redacted HTTP responses |
| **Release gate** | Aggregate verified findings, exceptions, and gaps | `PASS`, `FAIL`, `BLOCKED`, `NEEDS_REVIEW` with rationale and approver |

To avoid “false green” pipelines, store **commit SHA, tool versions, rule/query config, code scope, skipped test counts, environment, and re-verification evidence**. If a tool crashes or fails to parse files, the job must report **BLOCKED** or corresponding failure, never turning into 0 findings. Reports containing HTTP traces, tokens, or cookies must be sanitized and access-restricted.

### 11.1. Choosing Depth by Risk

- For clearly prohibited code patterns, fast AST rules on every PR can suffice for **actionable findings**.
- For input crossing multiple layers, interprocedural taint analysis adds more value than matching a single statement.
- For access rights depending on roles, tenants, or business state, add **tests with suitable accounts and data**, since syntax/data flow alone cannot capture entire policies.
- For reverse proxy config, CORS, cookies, or HTTP security headers, DAST/real config inspection reveals behavior of the deployed build.

There is no formula where “semantic analysis is always better”; choices depend on the question to prove, feedback latency, coverage, and the team's verification capacity.

## 12. Practice Exercise: Predict Results Before Running Tools

Examine these three JavaScript snippets:

```js
// Snippet 1: direct structure.
db.query(`SELECT id FROM users WHERE id = ${req.query.id}`);

// Snippet 2: data passed through a function.
function buildQuery(id) {
  return `SELECT id FROM users WHERE id = ${id}`;
}
db.query(buildQuery(req.query.id));

// Snippet 3: parameterized.
db.query('SELECT id FROM users WHERE id = $1', [req.query.id]);
```

**Practice questions:**

1. How many snippets will a keyword-only rule matching `db.query` hit? Can it conclude SQL Injection?
2. Which snippet might an AST pattern looking for **template literals passed directly** to `db.query(...)` miss?
3. To analyze snippet 2, what call graph and data flow must be known? If `buildQuery` is changed to return a parameterized query object, does the conclusion change?
4. Why does snippet 3 contain `req.query.id` yet should not be equated with concatenating input into SQL syntax? What conditions make using `$1` valid?
5. Write at least one API test case with invalid input and one authorization case to supplement SAST evidence; record the commit and running application version.

**Answer guidance:** the keyword pattern matches all three and cannot prove a bug. An AST pattern matching only template literals as direct arguments can catch snippet 1 yet miss snippet 2; it may not treat snippet 3 as dynamic SQL. Interprocedural analysis of snippet 2 must follow `req.query.id → buildQuery(id) → returned SQL string → db.query`, while snippet 3 passes values separately from SQL structure thanks to an appropriate parameterized driver API. Dynamic verification needs specific inputs and expected outputs; a response without a SQL error is insufficient to prove the entire endpoint is safe.

## 13. Checklist When Evaluating a SAST Rule

- [ ] Is the rule checking **text strings, AST structures, or semantic relationships**?
- [ ] Does it understand actual API names/types, or only match a colliding identifier?
- [ ] Do source, sink, and propagation match the framework and library version?
- [ ] Are there unmodeled guard branches, exceptions, callbacks, or interprocedural calls?
- [ ] Were positive and negative samples tested when authoring/tuning the rule?
- [ ] Does the sanitizer fit the **exact sink context**, rather than relying on a suggestive function name?
- [ ] Can impact be reproduced and assessed on staging using test data/accounts?
- [ ] Do triage records capture rationale, commit, owner, and fix evidence?
- [ ] Does a `0 findings` result state scan scope, tool version, and skipped cases?
- [ ] Does the pipeline distinguish verified flaws, false alerts, insufficient evidence, and blocked jobs?

## 14. Summary

**Pattern matching** answers whether code has a noteworthy structure; **semantic analysis** goes further by reasoning about names, conditions, paths, and data propagation. AST is a major step up from text regex, yet still does not equal full behavioral understanding. Semantics helps catch bugs spanning multiple variables/functions and reduces some false alerts, while having limits from models, complexity, and unknown runtime info.

In **DEVSECOPS_SAST_DAST**, an effective approach is choosing **Semgrep/CodeQL** based on bug class, rule quality, and feedback needs, carefully reading source–sink evidence or matched patterns, and adding **DAST/API testing with ZAP alongside authentication/authorization scenarios** when needed. The goal of DevSecOps is a verifiable chain of decisions — **detect, verify, fix, regression-test, and integrate into CI/CD** — rather than accumulating alerts or assuming a clean scan equals a safe application.
