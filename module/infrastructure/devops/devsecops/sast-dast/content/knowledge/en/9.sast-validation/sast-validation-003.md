# Checking Whether the Path to Vulnerable Code Is Feasible

## 1. Why a SAST Alert Is Not Yet a Verified Bug

**SAST** (*Static Application Security Testing*) analyzes source code or program representations to find structures, paths, and data flows that may lead to unsafe behavior **without running the application**. A tool may highlight a sensitive call such as dynamic SQL execution, returning customer data, executing system commands, or logging secrets. Yet the crucial question during verification is:

> **Does the application actually reach the alerted location under valid operating conditions, with the corresponding data and access privileges?**

In the **DEVSECOPS_SAST_DAST** module, checking *path feasibility* bridges **reading SAST results from Semgrep/CodeQL**, **verifying false positives**, and **dynamic testing with ZAP or integration tests**. A path inferred by a tool helps form a hypothesis; the tester must prove the conditions leading to that path and the system's behavior in the version under test.

For example, code containing `db.execute(sql)` is a *sink* requiring attention. That alone does not prove SQL Injection if the SQL statement is always a constant and values are properly bound. Conversely, code checking `if (user == null)` is insufficient to prove safe access control if another branch still returns data before checking ownership.

After this lesson, learners can:

- Distinguish a **path existing on the CFG**, a **conditionally feasible path**, an **externally triggerable path**, and **potential security impact**.
- Read `if/else` branches, loops, exceptions, `return` statements, function calls, middleware/annotations, and environmental conditions.
- Document *path conditions* and identify contradictions making a branch impossible within assumed scope.
- Check sources, sinks, data propagations, and blocking steps in Semgrep/CodeQL taint/data-flow alerts.
- Build verification test cases on an authorized environment with synthetic data, accurately classifying `CONFIRMED`, `FALSE_POSITIVE`, `NEEDS_REVIEW`, or `BLOCKED`.

## 2. Four Levels to Separate When Saying “Can Happen”

| Level | Question | Suitable Evidence | Should Not Infer |
|---|---|---|---|
| **Reachable on CFG** | Is there a sequence of edges in the control-flow graph leading to the statement? | Modeled graph and code branches | That branch conditions can be satisfied simultaneously |
| **Feasible path** | Is there any value/state making all conditions along the path true simultaneously? | Type constraints, path condition, logic, and environment assumptions | That an external request can invoke it |
| **Triggerable in operations** | Are the entry point, authentication, route, feature flag, config, and required data present? | Configuration analysis, tests, and execution logs of the specific version | That the impact constitutes an actual vulnerability |
| **Has security impact** | Does the path cause privilege escalation, data leak, state change, or unintended execution? | Pre/post-condition tests, source–sink, permissions, assets | That every user can exploit it or every environment is affected |

**Path existence** is a necessary condition for many bug classes, yet **insufficient** to confirm a vulnerability. A logically feasible path might still belong exclusively to an admin tool disabled in production; an endpoint might be reachable yet incoming data is safely parameterized. Likewise, do not conclude “impossible” simply because one test case failed to reproduce it: the test case may lack the required role, condition, data, or configuration.

### 2.1. Easily Confused Terms

- **Control flow:** which statements the program can transfer to from which statements, including branches, loops, and exit points.
- **Data flow:** how a value can travel from its definition site to its use site.
- **Call graph:** how functions or methods can invoke one another.
- **Path condition:** the set of conditions that must hold to execute along a specific sequence of branches.
- **Taint path:** the propagation path of data deemed untrusted from *source* to *sink* according to the tool's model.
- **Path feasibility:** the existence of at least one state/input satisfying the path's constraints under the evaluated semantics.
- **Exploitability:** the ability to turn a path into behavior with security impact in a specific context; requires analysis broader than syntactic feasibility.

## 3. Starting from the CFG: Following Edges Does Not Mean It Can Run

A **Control-Flow Graph (CFG)** represents *basic blocks* and control transfer edges. The verifier identifies a path from **entry** to the **sink/suspected buggy code**, then records the condition at each edge.

Simplified Java example:

```java
void process(int quantity) {
    if (quantity > 100) {
        if (quantity < 0) {
            chargeCustomer(quantity); // Suspected location
        }
    }
}
```

The CFG has an edge to `chargeCustomer` if the true branch is taken at both `if` statements:

```mermaid
flowchart TD
    A([Entry]) --> B{"quantity > 100?"}
    B -- "False" --> X([Exit])
    B -- "True" --> C{"quantity < 0?"}
    C -- "False" --> X
    C -- "True" --> D["chargeCustomer(quantity)"]
    D --> X
```

The path on the graph has the condition:

```text
quantity > 100
AND
quantity < 0
```

For `quantity` as a Java `int`, the two conditions **contradict**. No value makes both true. An analysis concerned only with CFG edges might report this location as structurally *reachable*; **path-sensitive** analysis or a human reviewer can prove the branch infeasible and re-evaluate the alert.

Not every contradiction is obvious. They may involve nullable types, data transformation functions, conditions across multiple variables, database state, integer overflow arithmetic, or an assumption valid in only one environment.

### 3.1. How to Construct a *Path Condition* Yourself

1. Identify the entry point: HTTP handler, worker, scheduler, command-line entry, or callback.
2. Find every branch along the path to the reported site: `if`, `switch`, loop conditions, `return`, `throw`.
3. Explicitly record the true/false edge of each branch. Taking the false edge of `if (x > 5)` yields the condition `x <= 5` within the appropriate domain.
4. Record assumptions from types and contracts: can `x` be `null`, is the data parsed/normalized beforehand, what values can an enum hold?
5. Check whether an input/state exists that satisfies all conditions **simultaneously**.
6. Check whether the path requires a system-generated event or state that external users cannot control.

**Language semantics must not be ignored.** For example, conditions in JavaScript perform type coercion, Java distinguishes `int` from `Integer`, and integer addition can overflow; an “impossible” conclusion based on mathematical real numbers can be wrong if the program uses integers with different semantics.

## 4. Checking Blocking Points: Does the Deny Branch Really Terminate?

A major source of alerts is a **guard that is written yet fails to prevent the sensitive operation**. Consider a Spring API example returning orders; `repository` and `principal` are assumed to be properly supplied:

```java
public ResponseEntity<?> getOrder(long orderId, UserPrincipal principal) {
    if (principal == null) {
        return ResponseEntity.status(401).build();
    }

    Order order = repository.findById(orderId).orElse(null);
    if (order == null) {
        return ResponseEntity.notFound().build();
    }

    if (!order.getOwnerId().equals(principal.getId())) {
        auditService.recordDenied(principal.getId(), orderId);
    }

    return ResponseEntity.ok(order);  // Needs feasibility check
}
```

A possible execution path:

1. Valid `principal` exists.
2. `orderId` exists.
3. `order.ownerId` **differs** from `principal.id`.
4. Code logs `recordDenied(...)` but **does not `return` or `throw`**.
5. Control flow continues to `ResponseEntity.ok(order)`.

Assuming `recordDenied` only writes an audit log and returns normally, a logged-in user can retrieve someone else's order. This is a **Broken Object Level Authorization (BOLA/IDOR)** hypothesis with clear conditions. If `recordDenied` always throws an exception on this branch, the conclusion must change after reviewing its implementation; do not guess from the function name.

```mermaid
flowchart TD
    A([Entry]) --> B{"principal != null?"}
    B -- "No" --> R1["401 + return"]
    B -- "Yes" --> C["repository.findById(orderId)"]
    C --> D{"Order found?"}
    D -- "No" --> R2["404 + return"]
    D -- "Yes" --> E{"Different owner?"}
    E -- "Yes" --> F["auditService.recordDenied(...)"]
    E -- "No" --> G["200 + return order"]
    F --> G
    R1 --> X([Exit])
    R2 --> X
    G --> X
```

Fix by terminating explicitly on the unauthorized branch:

```java
if (!order.getOwnerId().equals(principal.getId())) {
    auditService.recordDenied(principal.getId(), orderId);
    return ResponseEntity.status(403).build();
}

return ResponseEntity.ok(order);
```

The system may choose `404` instead of `403` to avoid disclosing resource existence, depending on the API contract. Permission checks must also account for admins, tenants, or delegated permissions if business logic allows; the lesson uses a **single-owner** policy solely for illustration.

### 4.1. Does Dominator Prove a Check Cannot Be Bypassed?

A node `A` **dominates** node `B` in the CFG when every path from entry to `B` passes through `A`. If a check lies on every path to a sink, that is a good sign but **insufficient** to prove proper blocking:

- The `if` statement may check the wrong condition.
- The deny branch may log and then continue.
- The verified value may **differ** from the value used later.
- Another entry point may exist that does not go through the same middleware.

When inspecting access control, verify the guard's **presence**, **correctness**, **ordering**, and **failure behavior**.

## 5. Source–Sink Alerts: Both Data Flow and Control Flow Must Be Feasible

SAST may report a data path from a request to a database query API, yet path validation requires checking execution conditions too. For example:

```java
public List<Map<String, Object>> search(
        String accountId, boolean experimentalMode) {

    if (!experimentalMode) {
        return jdbcTemplate.queryForList(
            "SELECT id FROM accounts WHERE id = ?",
            accountId
        );
    }

    String sql = "SELECT id FROM accounts WHERE id = '" + accountId + "'";
    return jdbcTemplate.queryForList(sql); // Risky path
}
```

Two issues must be separated:

- **Data can affect SQL syntax:** in the experimental branch, `accountId` is concatenated directly into the SQL string; this query construction should be fixed using parameterization.
- **Whether the path is activated:** this branch requires `experimentalMode == true`. If this parameter comes from a feature flag, configuration, or route outside caller control, you must verify which environments enable the branch.

Even if a feature flag is currently off in production, problematic code is still worth fixing or removing, as configurations can change, other deployments may enable it, and the alert may still impact staging or internal flows. **Do not mark false positive merely because a flag is off**, without clearly determining target, version, scope, and re-enabling controls.

### 5.1. We Must Inspect *Source*, *Sink*, and Intermediate Handling

| Question | Example | Significance |
|---|---|---|
| Where is the `source`? | `@RequestParam accountId`, `req.getParameter("id")` | Is the data controlled by the caller? |
| Does data reach the sink? | Passed through controller → service → repository | Check aliases, calls, and return values |
| Is there a **sanitizer** matching the sink? | `PreparedStatement`, `JdbcTemplate` args, JPA `setParameter` | Separates values from SQL syntax |
| Is the sanitizer on every path? | One branch binds, the remaining branch concatenates | Cannot conclude overall safety |
| Does the sink receive the exact tracked variable? | Validate `idA` but execute with `idB` | Avoid confusing values |
| Can branch conditions hold simultaneously? | Flag, role, status, data type | Determines feasibility |
| Does the behavior bypass authorization? | Query returns another tenant's resource | Injection and authorization are two distinct bug classes |

Fix the injection path by using fixed statements and parameter binding. This **does not automatically fix authorization flaws**; you must verify whether the caller is authorized to read the chosen `accountId` data.

## 6. Reading Inter-Procedural Flows in Java/Spring Applications

A SAST alert may start from `@RequestParam` in a controller, pass through a service, and reach a repository. Simulated example:

```java
@RestController
@RequestMapping("/api/accounts")
class AccountController {
    private final AccountService service;

    AccountController(AccountService service) {
        this.service = service;
    }

    @GetMapping("/search")
    List<Map<String, Object>> search(@RequestParam String id) {
        return service.lookup(id);
    }
}

@Service
class AccountService {
    private final AccountRepository repository;

    AccountService(AccountRepository repository) {
        this.repository = repository;
    }

    List<Map<String, Object>> lookup(String id) {
        return repository.findByIdUnsafe(id);
    }
}

@Repository
class AccountRepository {
    private final JdbcTemplate jdbc;

    AccountRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    List<Map<String, Object>> findByIdUnsafe(String id) {
        String sql = "SELECT id FROM accounts WHERE id = '" + id + "'";
        return jdbc.queryForList(sql);
    }
}
```

A potential call path is:

```text
HTTP GET /api/accounts/search?id=...
  → AccountController.search(id)
  → AccountService.lookup(id)
  → AccountRepository.findByIdUnsafe(id)
  → JdbcTemplate.queryForList(sql)
```

To conclude **this path can happen**, the verifier needs to check:

1. **Is the endpoint registered** in the build version under review? Is the controller bean instantiated and the profile enabled?
2. **Is the route constrained** by the Spring Security filter chain, `@PreAuthorize`, or another mechanism?
3. **Does the `id` input** reach the repository without being replaced by another value, or returning an error earlier?
4. Does `JdbcTemplate.queryForList(sql)` receive a string containing the input portion or a fixed statement with parameters?
5. Which authorized users can send the request? Permission to call an endpoint does not imply permission to read all records.

A static **call graph** can link the controller to the service/repository. However, it may lack full awareness of bean wiring, dynamic proxies, AOP, annotation-driven security, or deployment configuration. **Data flow** also needs to track passing the `id` value across each parameter. Reading the method name `findByIdUnsafe` is not evidence; you must read its implementation.

## 7. Path Conditions and Constraint Reasoning

For complex paths, conditions can be expressed as logical expressions. For example:

```java
boolean canReview(String role, boolean enabled, int amount) {
    if (!enabled) return false;
    if ("AUDITOR".equals(role) && amount > 1000) {
        return true;
    }
    return false;
}
```

The condition to return `true` is:

```text
enabled == true
AND role == "AUDITOR"
AND amount > 1000
```

Illustrative values `enabled=true`, `role="AUDITOR"`, `amount=1200` make the path **logically feasible**. Yet whether an HTTP user can become an `AUDITOR` cannot be deduced from this function alone. It also depends on role assignment, authentication, and the source of `amount`.

### 7.1. Symbolic Execution and Constraint Solvers

**Symbolic execution** can represent certain inputs as symbolic variables, accumulate branch conditions, and ask a **solver** (such as an SMT solver) if the conditions have a solution. If unsatisfiable per the model, the path is eliminated. If satisfiable, the solver can suggest a set of values matching the modeled conditions.

However, that **does not mean the tool proved exploitability**. Common limitations:

- Library, database, OS, and framework methods may only be approximated.
- Loops, recursion, and large state spaces cause *path explosion*.
- Values from network, cache, clocks, or external services may not be accurately modeled.
- A solver finds a solution for the expression, yet business rules and runtime configurations may prevent that solution from forming a valid request.
- Timeouts or `unknown` results do not prove a path is safe.

In practical SAST verification, running dedicated symbolic execution is unnecessary. Simply **writing down path conditions systematically**, spotting clear contradictions, and turning unknowns into scoped verification checks already significantly reduces misclassifications.

### 7.2. Distinguishing Types of Limitations

| Concept | Example | Interpretation Risk |
|---|---|---|
| **Path-insensitive** | Merging data from two branches before a sink | May report a path impossible in a single real execution |
| **Path-sensitive** | Preserving each branch's condition | More accurate, though resource-intensive |
| **Context-insensitive** | Mixing multiple calls to the same function with different arguments | Can propagate taint from call A into call B |
| **Context-sensitive** | Distinguishing certain calling contexts | Higher analysis cost; still has limits |
| **Flow-insensitive** | Ignoring statement assignment order | Can report an old value where it was already overwritten |
| **Flow-sensitive** | Tracking state before/after statements | Useful for validate, assignment, and normalization branches |

Not every Semgrep or CodeQL version has the same analysis depth across all languages, libraries, and query types. During triage, explicitly state **what the analysis is assuming** instead of inferring capabilities from the product name.

## 8. Exceptions, Loops, Callbacks, and Asynchrony

### 8.1. `return`, `throw`, and Exceptions

A `throw new AccessDeniedException(...)` branch can block normal flow to a sink. Yet you must inspect whether the exception is caught and how it is handled. For example:

```java
try {
    securityService.assertAllowed(user, order);
} catch (AccessDeniedException e) {
    auditService.recordDenied(user.getId(), order.getId());
    // Missing throw/return: execution continues below.
}

return ResponseEntity.ok(order);
```

A reviewer looking solely at the name `assertAllowed` might assume the resource is protected, yet the exception handler catches it and **does not stop**. Similarly, `finally`, resource cleanup, and error handlers can add CFG edges that normal-flow-only analysis overlooks.

### 8.2. Loops and State

```java
for (Order order : orders) {
    if (!permissionService.mayRead(user, order)) {
        continue;
    }
    exportService.write(order);
}
```

In each iteration, `write(order)` runs under normal flow only when `mayRead` returns true. To assess safety, verify where `orders` comes from, whether `mayRead` properly checks tenant/owner, and whether there is a data export path **outside the loop**. A loop can also execute 0 times; do not claim a sink definitely executes merely because it sits inside the loop body.

### 8.3. Queues, Callbacks, Scheduled Jobs

A function never called directly by any controller can still execute from:

- A message queue consumer.
- A cron/scheduled job.
- Event listeners or callbacks triggered by a library.
- Reflection, dependency injection, AOP, or runtime plugins.

Therefore, concluding “unreachable because no direct call is seen” is often premature. Find the **actual entry points** of the system under test and confirm how jobs/handlers are registered. If SAST fails to model callbacks or reflection, it can also **miss real bugs**.

### 8.4. Multi-Request Paths

One request may **store an untrusted value** in the database, and another request reads it back into a sink. This is an example of a multi-stage data flow (*second-order vulnerability*). Do not assume data read from a database is trustworthy or conclude a path is impossible simply because a single request alone does not send input to the sink. You must check **before–after state** and the origin of stored data.

## 9. How Do Environmental Conditions and Access Privileges Affect Feasibility?

**Feasibility is always tied to a specific scope**: commit, build artifact, environment, configuration, framework version, access privileges, data, and feature state.

| Dependency | Example | How to Verify |
|---|---|---|
| **Profile/feature flag** | `@Profile("dev")` or a flag enabling a special route | Inspect deployed configs, how flags change, and relevant environments |
| **Spring Security filter chain** | Endpoint requires login/role | Review matchers, annotations, and test cases with/without privileges |
| **Bean wiring/conditional bean** | Two implementations of a repository exist | Confirm which implementation is injected in the running artifact |
| **Database state** | Branch runs only when an order is in `PAID` state | Use synthetic fixtures to create the required condition |
| **Network/egress** | Service is permitted to call internal hosts | Verify routes, DNS, network policies; do not infer from source |
| **Dynamic config and secrets** | Keys or flags supplied by a secret manager | Verify permissions/policies do not leak secret values |
| **Role and tenant** | Only tenant A admins can invoke the feature | Use test accounts across multiple roles and tenants |
| **Deployed version** | Code on a branch has not been deployed yet | Match commit SHA, image digest, and deployed configuration |

A finding may **not be triggerable in current production** yet remain security debt worth fixing. For a temporary exception, document why the branch cannot trigger, which conditions could change that conclusion, and when to re-evaluate.

**Do not infer mechanically from HTTP status codes.** For example, a `403` may come from a reverse proxy rejecting requests before reaching the app, while a dangerous path inside the app still exists if the proxy is reconfigured or another entry point exists. Conclusions must record the actual test scope.

## 10. Distinguishing Infeasible Paths, False Positives, and Insufficient Evidence

A **false positive** alert is a finding that does not hold for what the rule asserts within the defined analysis scope. However, **a single failed reproduction** is not enough to close it.

| Finding | Possible Conclusion | Evidence to Record |
|---|---|---|
| Two branches require `int x > 100` and `x < 0` simultaneously | **Infeasible path** per verified types/conditions | Code snippet, contradicting expressions, `int` type, and range |
| Role check exists, yet deny branch only logs | **Real risk** if sink still runs and authorization is missing | CFG, log function semantics, tests with different roles |
| Query built with fixed SQL and bound parameters | Possible **false positive** of an overly broad injection rule | Query string, driver/provider API, bound values |
| Route is not deployed in one environment | **Not applicable in that environment**, not necessarily project-wide FP | Artifact/config, version, environments, and activation paths |
| Test returns `403` but lacks an admin account or sufficient seeded data | **Insufficient evidence** | Role/test data limitations; missing test cases |
| ZAP fails to discover authenticated endpoints | **No coverage** for that endpoint | Scope/context, authentication, URL discovery |
| SAST tool times out or fails to build a module | **BLOCKED/INCOMPLETE** | Scan logs, skipped modules, remediation action |
| Taint path goes through an unclear helper | **NEEDS_REVIEW** | Source/sink, helper implementation, assumptions, and further testing |

Do not force every alert into two labels: “true bug / false bug.” Intermediate statuses help preserve clarity around **evidence gaps** and avoid missing bugs due to premature closure.

## 11. Using Semgrep to Find Paths Worth Reviewing and Understanding Result Limits

**Semgrep** can match AST patterns and, when appropriately configured, run taint analysis. The simple rule below finds usages of `JdbcTemplate.queryForList(...)` with one argument:

```yaml
rules:
  - id: java-review-single-arg-jdbc-query
    languages: [java]
    severity: WARNING
    message: Check whether the SQL statement contains untrusted data.
    pattern: $JDBC.queryForList($SQL)
```

When saved in `rules/java-query-review.yml`, run:

```bash
semgrep scan --config rules/java-query-review.yml --json \
  --output semgrep-review.json .
```

This is a **review rule** for a specific call form, not a complete SQL Injection scanner. It can match calls using constant SQL and may miss other overloads, aliases, or wrappers. To verify an alert, go back to the code, inspect how `$SQL` is built, which branches lead to the statement, and what input actually controls the data.

### 11.1. Taint Configuration Is Only a Hypothesis When the Model Is Incomplete

Conceptual rule example for an HTTP source leading to query execution:

```yaml
rules:
  - id: java-request-to-query-review
    languages: [java]
    mode: taint
    severity: ERROR
    message: Check whether HTTP input enters dynamic query strings.
    pattern-sources:
      - pattern: $REQ.getParameter(...)
    pattern-sinks:
      - pattern: $JDBC.queryForList($SQL)
```

This illustrative rule **does not cover** `@RequestParam` sources, all JDBC/JPA APIs, or ways queries are built inside helpers. Nor does it inherently know how values are bound, nor prove path feasibility across all branches or an exploitable vulnerability. In practice, models must be extended per framework, backed by **positive/negative test cases**, with pinned rule versions and documented limitations in reports.

### 11.2. Process for Reading Semgrep Results

1. Read the `rule ID`, file, line, message, and config version.
2. Distinguish a **pattern match** from an actual provided **data-flow path**.
3. Identify which API, overload, and library the invoked method belongs to.
4. Trace branches backward from the sink to the entry; note `return`, `throw`, guards, flags, and data types.
5. Check whether an input/state satisfies the branches; if unknown, record the unverified items.
6. Propose specific runtime test cases if the bug depends on configuration or data; do not use an under-covered “could not reproduce” result to auto-suppress a rule.

## 12. Reading CodeQL Paths and Checking Step-by-Step

**CodeQL** can represent syntactic/semantic relationships and provide *path queries* for certain types of data-flow analysis, helping reviewers follow source–sink paths across functions. Yet a path in CodeQL results is **an output per its defined model**; it is not an execution log of a real request.

Process for inspecting a CodeQL alert:

```text
Alert (file, rule/query, commit)
  → Source (request, event, external input)
  → Step 1 / Step 2 / ... (argument, assignment, return, field)
  → Guard / sanitizer / conditional branch
  → Sink (SQL, command execution, sensitive response)
  → Path condition + framework/config assumptions
  → Test or feasibility / infeasibility evidence
  → Triage conclusion and regression test
```

Ask at **every step**:

- Is the passed argument actually the value from the source or another constant?
- Is any encoding/validation function modeled? Does that function genuinely make the data safe for the specific sink?
- When there are two calls to the same helper, is the tool mixing data from two different **calling contexts**?
- Does a branch condition exclude the reported path?
- Does the query/model understand proxies, annotations, dependency injection, or custom libraries?
- Does the viewed code match the exact **commit** analyzed by the report and deployed in staging?

In CI, record the CodeQL CLI/action version, query pack, database extraction, language, and scope. If a module was not extracted or a framework lacks models, **0 alerts does not prove no path exists**.

## 13. Verifying with Dynamic Tests Without Equating DAST with SAST

**DAST** observes the running application. It can help confirm certain behaviors suggested by static paths, yet **a single ZAP Baseline scan does not guarantee sufficient accounts, sessions, inputs, and states to trigger every branch**.

### 13.1. Choosing Minimal Fixtures to Distinguish Branches

For the order-returning example:

| Fixture | Role | Expected Result |
|---|---|---|
| `customer-a` owns `order-a` | Resource owner | Can read `order-a` per contract |
| `customer-b` owns `order-b` | Another resource owner | `customer-a` cannot read `order-b` |
| Unauthenticated guest | No principal | Rejected by authentication |
| `admin-test` if business has admins | Special role | Allowed only per explicit policy |
| Non-existent order | No record | Returns `404` or defined response |

All accounts, orders, and tokens must belong to an **authorized staging environment with synthetic data**, never copying real customers. Tests must identify the **artifact version, permission configuration, and fixture values**.

### 13.2. Gherkin Scenario to Verify the BOLA Path

```gherkin
Feature: Do not take the branch returning an unauthorized order

  Scenario: Customer A reads their own order
    Given account A is logged in and owns orderA
    When A calls GET /api/orders/orderA
    Then the API returns permitted data of orderA

  Scenario: Customer A accesses order B
    Given account B owns orderB
    And account A lacks permission to read orderB
    When A calls GET /api/orders/orderB
    Then the API denies access per the authorization contract
    And the response contains no private data of orderB
    And orderB data remains unchanged

  Scenario: No principal
    Given the request is unauthenticated
    When the request calls GET /api/orders/orderA
    Then the API denies access
```

When running actual tests, choose **specific status codes per contract** (usually `401` for missing authentication, `403` or `404` per unauthorized policy), verify the body, and check impacts on data state. A test asserting only `status != 200` is too weak if the service leaks data in logs or causes side effects before returning an error.

### 13.3. Integration Test in Pseudocode

```python
# Pseudocode: client and fixtures provided by the test project.
def test_user_cannot_read_foreign_order(client, fixtures):
    token_a = fixtures.token_for("customer-a")
    order_b = fixtures.order_for("customer-b")
    before = fixtures.snapshot(order_b.id)

    response = client.get(
        f"/api/orders/{order_b.id}",
        headers={"Authorization": f"Bearer {token_a}"}
    )

    assert response.status_code == 403  # Project API contract example
    assert order_b.private_marker not in response.text
    assert fixtures.snapshot(order_b.id) == before
```

To increase confidence, tests should save request IDs, before/after DB states, and sanitized logs. Receiving a `403` from a proxy where the handler never ran proves the path is untriggerable via **that access path**, without ruling out other paths reaching the handler.

### 13.4. Where Should ZAP Be Used?

**OWASP ZAP** aids HTTP discovery and testing on deployed applications. Use it within authorized scope, with test accounts and a resettable environment; **active scans** can generate load or alter state and thus require approval. For alerts concerning resource ownership, API tests using a user/role matrix are a mandatory supplement when automated scans fail to model policies. Do not close SAST alerts merely because ZAP reported no finding.

## 14. Standards for Recording Evidence and Triage Decisions

A verifiable decision requires **conditions, scope, and supporting data**, not just a result label:

| Field | Content to Record |
|---|---|
| `finding_id` | Semgrep/CodeQL alert ID and rule/query |
| `commit/build` | Commit SHA, artifact/image, and environment configuration |
| `entry_point` | HTTP route, job, event, or callback able to invoke it |
| `source_to_sink` | Source, propagation steps, sink, and actual API |
| `path_condition` | Branch conditions, data types, flags, roles, data state |
| `assumptions` | Framework/library/runtime models, uncertain points |
| `test_evidence` | Test cases, fixtures, redacted requests/responses, logs, and before/after states |
| `decision` | `CONFIRMED`, `FALSE_POSITIVE`, `NEEDS_REVIEW`, `BLOCKED`, or defined internal status |
| `action` | Patch, regression test, assignee, time-bound exception, and review date |

### 14.1. Short Report Template

```text
Finding: SAST-ORDER-017
Rule: possible-missing-object-authorization
Commit: <commit-sha>
Entry: GET /api/orders/{id}
Sink: returns Order object
Path condition:
  principal != null
  order != null
  principal.id != order.ownerId
  auditDenied(...) returns normally
Observed:
  Staging build <id>; customer-a calls order-b
  Response: <documented status + sanitized evidence>
Conclusion:
  CONFIRMED / FALSE_POSITIVE / NEEDS_REVIEW / BLOCKED
Next action:
  <fix + test owner + reviewer + due date>
```

The `<...>` entries in the template above are placeholders, not real data. **Do not include cookies, tokens, passwords, PII, or sensitive payloads** in reports without access controls.

### 14.2. How to Close a False Positive?

Close only once you have verified **the path assumed by the rule does not exist in the evaluated scope**, or the rule's condition does not apply due to a proven handling mechanism. Examples of strong evidence:

- Contradicting branch conditions for a confirmed type, clearly demonstrated by code analysis.
- Sink uses a constant query with parameter binding; the rule misidentified every `queryForList` call as injection.
- The tool mislinked a call path due to an alias/implementation that cannot be selected in the inspected artifact, backed by configuration data and confirming tests.

If you only know a flag is currently off or test cases are missing, use **NEEDS_REVIEW** / “not applicable in evaluated environment” and note a review date. Every suppression must be **narrowly scoped to rule/location** and include an owner, rationale, evidence, and expiration date; do not disable rules repository-wide.

## 15. Integrating Path Verification into CI/CD

To catch issues early without blocking releases over poorly understood alerts, layer the pipeline:

```mermaid
flowchart TD
    A["Commit / pull request"] --> B["Semgrep and unit tests"]
    B --> C["Triage new findings by path"]
    C --> D{"Confirmed blocking bug?"}
    D -- "Yes" --> E["Fix root cause and add regression test"]
    E --> A
    D -- "No" --> F["CodeQL / deep analysis per policy"]
    F --> G["Deploy staging with synthetic fixtures"]
    G --> H["API authorization tests and scoped DAST"]
    H --> I{"Sufficient evidence per security criteria?"}
    I -- "No" --> J["NEEDS_REVIEW or BLOCKED and handle"]
    J --> C
    I -- "Yes" --> K["Evaluate / approve release"]
```

| Stage | Check | Gate and Outcome |
|---|---|---|
| **PR** | Semgrep and tests for new/modified guard branches | Generate alerts with IDs, do not equate `0 alerts` with safety |
| **Deep analysis** | CodeQL, source–sink queries, call graph/CFG review | Record path conditions, models, and coverage gaps |
| **Staging** | Integration tests with synthetic roles/tenants/states | Must execute mandatory cases; compare body and data state |
| **DAST** | ZAP and HTTP/API tests within permitted scope | Store secret-redacted responses/traces, restrict scan and hosts |
| **Release gate** | Aggregate findings and retest evidence | Block confirmed vulnerabilities per policy; `BLOCKED` is not `PASS` |
| **Scheduled** | Review false positives, exceptions, and rarely executed branches | Include owner, SLA, and re-verification plan |

A *baseline* for legacy code helps distinguish **new findings** from existing debt, yet does not exempt prior high risks. When increasing coverage or upgrading rule/query packs, alert counts may change because **detection changed**, not because the code suddenly became less secure.

**Scope must be reproducible:** record commit SHA, Java/Spring version, tool/rule version, scanned modules, build type, staging build, test accounts, fixtures, configuration assumptions, and skipped checks. A failed, timed-out, or module-missing SAST job must be **INCOMPLETE/BLOCKED**, never converted to `PASS`.

## 16. Exercise: Analyzing Three Paths and Drawing Conclusions

Inspect the three hypothetical snippets below; there is no need to run them on a real system.

### 16.1. Snippet A — Conditions Cannot Simultaneously Hold

```java
void inspect(int score) {
    if (score >= 90) {
        if (score < 0) {
            writeSensitiveReport(score);
        }
    }
}
```

**Questions:** is `writeSensitiveReport` reachable per the CFG? What is the path condition? For Java's `int` type, can this path occur?

### 16.2. Snippet B — Non-Blocking Guard

```java
ResponseEntity<?> download(UserPrincipal principal, Document document) {
    if (!document.ownerId().equals(principal.id())) {
        audit.recordDenied(principal.id(), document.id());
    }
    return ResponseEntity.ok(document.contents());
}
```

**Questions:** assuming `principal`/`document` are non-null and `audit.recordDenied` returns normally, which condition leads to the document being returned to a non-owner? Fix the code and design test cases with two synthetic users.

### 16.3. Snippet C — Data Reaches SQL, Branch Must Be Checked

```java
List<Map<String, Object>> query(String id, boolean useLegacy) {
    if (useLegacy) {
        String sql = "SELECT id FROM accounts WHERE id = '" + id + "'";
        return jdbc.queryForList(sql);
    }
    return jdbc.queryForList(
        "SELECT id FROM accounts WHERE id = ?", id);
}
```

**Questions:** which branch risks SQL Injection? Where can the `useLegacy` condition originate? If production config currently disables `useLegacy`, what should be concluded, and what is the most reliable fix?

### 16.4. Solution Guide

1. **A:** The CFG has edges to the call, yet the path condition `score >= 90 AND score < 0` has no solution for `int`; the location is infeasible given the code snippet.
2. **B:** when `document.ownerId != principal.id`, the audit-logging branch does not stop, then returns `document.contents()`. Fix by adding `return` or `throw` on the deny branch and test that account A cannot download B's document; also verify the actual behavior of the audit helper.
3. **C:** the `useLegacy=true` branch concatenates input into SQL, while the other branch uses a placeholder. Feasibility of the legacy branch depends on the flag source and environment, yet you should **remove the unsafe branch or parameterize both branches**; the flag being off in one environment is insufficient to declare the alert false product-wide.

Good results must document **code snippets, branch constraints, assumptions, evidence, and limitations**; do not merely answer “true/false.”

## 17. Checklist for Verifying a SAST Alert

- [ ] Identified the reported sink or code snippet, impact type, and source if applicable.
- [ ] Found **real entry points**: controllers, jobs, callbacks, consumers, or tasks.
- [ ] Constructed relevant CFG branches and listed `return`, `throw`, `catch`, and loops.
- [ ] Recorded **path conditions**, data types, and assumptions about values/states.
- [ ] Checked whether guards **execute on every path needing protection** and actually halt execution upon failure.
- [ ] For data flow, checked value propagation across functions, variables, fields, sanitizers, and sinks.
- [ ] Inspected Spring Security configuration, beans/profiles, feature flags, and deployed artifacts.
- [ ] Did not miss indirect entry points via callbacks, queues, schedulers, reflection, or subsequent requests.
- [ ] Created test accounts/data sufficient to trigger suspected branches on authorized staging.
- [ ] Tested **allowed**, **denied** behaviors, bodies/secrets, and before/after data changes.
- [ ] Distinguished **proven infeasible paths** from **non-reproduction due to coverage gaps**.
- [ ] Recorded triage status, evidence, owner, fix, regression tests, and re-scan.
- [ ] Blocked verified security-gate issues; did not mark failed or `BLOCKED` jobs as `PASS`.

## 18. Summary

**Checking whether the path to vulnerable code is feasible** is a multi-layered verification process: whether a path exists on the **CFG**, whether branch conditions are **satisfiable**, whether the entry point can be **triggered** under the evaluated configuration, and whether the final behavior has **security impact**. A SAST alert is a good starting point yet insufficient to confirm a bug; conversely, a non-reproducing DAST run does not prove code is safe.

In **DEVSECOPS_SAST_DAST**, use **Semgrep/CodeQL** to pinpoint code patterns, source–sink relationships, and paths to inspect; use constraint reasoning, framework review, and **integration tests/ZAP on staging** to verify behavior. Conclusions must be tied to assumptions, versions, test data, evidence, and remaining gaps. This approach reduces false positives, prevents missing dangerous paths, and turns check results into **traceable decisions in CI/CD**.
