# Auditing the Security Impact of Custom Providers and Plugins

Providers and plugins extend MyBatis at high-impact points: building SQL, substituting parameters, intercepting execution, reading results, and observing JDBC resources. A bug in a shared component can affect many mappers simultaneously, even mappers that look safe when inspected individually.

A security review must therefore trace the entire data path: where inputs originate, how they become SQL, where authorization predicates are preserved, and whether caches reuse results safely. Implementing a MyBatis interface correctly does not prove the component's behavior is secure.

This article focuses on providers and plugins supplied by the application or extension libraries. The goal is defining contracts, trust boundaries, and verification evidence before allowing them into the data-access path.

## 1. Understand the power of each extension point

| Component | What can it affect? |
|---|---|
| SQL provider | Generated SQL structure, conditional branches, table/column names, and placeholders |
| `Executor` interceptor | Query/update calls, results, exceptions, and cache/execution behaviors |
| `StatementHandler` interceptor | SQL/statements at preparation or corresponding execution phases |
| `ParameterHandler` interceptor | Values bound into JDBC statements |
| `ResultSetHandler` interceptor | Rows read and mapped from JDBC |
| Language driver or provider helpers | Script parsing, SQL generation, and binding |

Providers and plugins are Java code running inside the application process, not a self-restricting sandbox. They can perform I/O, open resources, or access other data if their code does so.

Therefore, control both library provenance and how they are configured/loaded. Never let requests pick arbitrary provider/plugin class names or load untrusted execution configurations.

## 2. Start with contract and scope

Before reading line by line, document clearly:

```text
What does the component do?
Which factories, statements, and command types does it apply to?
Does it merely observe or mutate behavior?
Which inputs can be influenced by users or external sources?
When context is missing or a case is unsupported, what does it do?
Which data and resources is it allowed to retain or emit externally?
```

For example, "tenant plugin" is not enough. You need to know which `SELECT`, `UPDATE`, and `DELETE` statements it applies to; whether it supports CTEs or subqueries; what happens when tenant is absent; and whether it modifies SQL before or after relevant cache keys are computed.

For observational plugins, the contract is usually preserving original results, exceptions, and data effects. For policy plugins, the contract also includes rejecting unauthorized calls. These two kinds do not share the same error-handling semantics.

## 3. Map all input sources

HTTP requests are not the only untrusted data:

| Source | What to evaluate |
|---|---|
| Path/header/body/query string | Can be chosen or altered by clients |
| Message/job payload | Who is permitted to publish or modify the data? |
| Values stored in the database | May have originated from a user during a prior write |
| Tenant configuration | Who manages it; can it contain identifiers or expressions? |
| Thread context | Has it been verified, and does it have a proper lifecycle? |
| Mapper metadata | Application-owned config, yet can be used out of scope |
| External libraries/plugins | Are their code and dependencies controlled? |

A `sortExpression` fetched from the database does not automatically become a trusted SQL fragment. If a user saved that content earlier, concatenating it into a later query can still create injection flaws or expose features outside permissions.

Trace data all the way to where it becomes SQL structure or an authorization decision, rather than stopping at an intermediate class labeled "internal".

## 4. Providers must keep values as placeholders

Providers receive no special protection merely because SQL is constructed in Java.

Unsafe when concatenating data:

```java
// Do not use with untrusted data.
return "SELECT id FROM account WHERE display_name = '"
    + displayName + "'";
```

The right approach for values is returning SQL with MyBatis placeholders:

```java
return "SELECT id FROM account WHERE display_name = #{displayName}";
```

The same principle applies to SQL builders. Calling an API named `WHERE(...)` does not make a string containing concatenated inputs safe inside.

Audit these sites:

- String concatenation or formatting SQL with data.
- `${...}` and raw SQL fragments.
- Identifiers such as table, schema, column, or sort directions.
- Expressions forwarded to DSLs or helpers without clear contracts.
- Scripts generated and then passed through a language driver.

`#{...}` is for values; identifiers must be chosen from system-controlled structures rather than attempting to bind a column name as a value.

## 5. Example provider with a bounded input surface

The following Java 17 example uses static SQL branches, keeps mandatory tenant/owner filters, and binds remaining values. The `LIMIT` clause illustrates PostgreSQL syntax.

```java
package example.account;

import java.util.Map;
import java.util.Set;

public final class AccountSqlProvider {
    public enum Sort {
        ID_ASC, NAME_ASC
    }

    public record Scope(long tenantId, long actorId) {
    }

    public record Search(String state, Sort sort, int limit) {
    }

    private static final Set<String> ALLOWED_STATES =
        Set.of("ACTIVE", "SUSPENDED");

    public String search(Map<String, Object> parameters) {
        Scope scope = (Scope) parameters.get("scope");
        Search search = (Search) parameters.get("search");

        if (scope == null || scope.tenantId() <= 0
                || scope.actorId() <= 0 || search == null
                || search.sort() == null
                || search.limit() < 1 || search.limit() > 100) {
            throw new IllegalArgumentException("Invalid search context");
        }
        if (search.state() != null
                && !ALLOWED_STATES.contains(search.state())) {
            throw new IllegalArgumentException("Unsupported state");
        }

        StringBuilder sql = new StringBuilder(
            "SELECT a.id, a.display_name, a.state "
            + "FROM account a "
            + "WHERE a.tenant_id = #{scope.tenantId} "
            + "AND a.owner_id = #{scope.actorId}"
        );

        if (search.state() != null) {
            sql.append(" AND a.state = #{search.state}");
        }

        switch (search.sort()) {
            case ID_ASC -> sql.append(" ORDER BY a.id ASC");
            case NAME_ASC -> sql.append(
                " ORDER BY a.display_name ASC, a.id ASC"
            );
        }

        sql.append(" LIMIT #{search.limit}");
        return sql.toString();
    }
}
```

The mapper uses matching parameter names:

```java
@SelectProvider(type = AccountSqlProvider.class, method = "search")
List<AccountSummary> search(
    @Param("scope") AccountSqlProvider.Scope scope,
    @Param("search") AccountSqlProvider.Search search
);
```

Key details to get right:

- `Scope` must be built from the application's authentication/authorization context, never accepted straight from a client body.
- Checking positive IDs does not prove the actor is permitted into the tenant.
- The threshold 100 is illustrative; choose based on real budgets.
- Sort maps to constant strings, never taking raw request expressions.
- State, tenant, actor, and limit values remain bound.
- `AccountSummary` mapping and property type support in your MyBatis/toolchain setup must be properly configured in the application.

This provider expresses one specific read policy. It is not a generic authorization layer for every mapper.

## 6. Scripts and expressions must come from trusted configuration

Providers can work alongside language drivers or produce dynamic SQL. When doing so, verify whether external data can become an interpreted script or expression.

Never allow clients to supply mapper templates, condition expressions, or `<script>` content to be evaluated as application config. An expression language capable of invoking objects/methods is not a plain data format.

Parts such as property names, conditional branches, expressions, and invoked classes must be application-owned or constrained to a clearly contracted language. User data continues flowing through placeholders and appropriate validators.

If custom filtering is needed, define allowed fields/operators, depth, node count, and value count. Never use "a parser exists" as justification to accept an unbounded executable expression language.

## 7. Verify the plugin's actual interception scope

Inspect `@Intercepts`, `@Signature`, `plugin(...)`, and registration paths:

| Question | Risk to catch |
|---|---|
| Which factory is the plugin added to? | Mappers on another datasource may be unprotected |
| Which methods/overloads are intercepted? | Some call paths may bypass the interception point |
| Are `Plugin.wrap` or equivalent wrappers used properly? | The interceptor may not be invoked as expected |
| Are statement ID filters accurate? | Overly broad prefixes or newly added mappers missed |
| Is it registered multiple times? | Policies, audits, or queries run repeatedly |
| Do cache hits pass through it? | Controls at a lower JDBC tier may not execute |
| Are sub-queries issued by the plugin re-intercepted? | Recursion, duplicated policies, or altered privileges |

An internal call on the target object itself does not necessarily go back through an external proxy. Never assume adding a signature for one method intercepts every internal path leading to it.

If a plugin carries mandatory security responsibility, uncovered cases must be rejected or handled by another explicitly defined mechanism. Never treat unsupported cases as an excuse to silently skip policy.

## 8. Preserve exact results, exceptions, and invocation counts

Review every branch of `intercept(...)`:

```text
Does it call proceed?
How many times?
What result does it return?
Does it catch and swallow errors?
Does it issue extra queries or retries?
```

For typical observational plugins, `proceed()` should be called exactly once and the result returned per the original contract. Calling twice on a write path can cause duplicate effects. Returning `null` or a fake row count can mislead services about real state.

Retries inside a plugin are not simply "try again to be safe". They involve idempotency, whether failure occurred before or after the database received the command, and transaction state. Never apply generic retries across all updates.

If a plugin denies an operation for lack of permission, it must never catch that exception and call `proceed` as a fallback. Conversely, failures in an observational hook need explicit policies so they do not unintentionally alter transaction outcomes outside design.

## 9. Distinguish policy error handling from observability error handling

| Processing type | When an error occurs, what must be decided? |
|---|---|
| Mandatory tenant/permission check | Never run a broader query when scope cannot be determined |
| Mandatory SQL transformation | Never fall back to original SQL if that drops policy predicates |
| Observational metrics | Define whether to proceed if the metric sink fails |
| Mandatory auditing | Define transaction relationship, durability, and behavior when audit logging fails |
| Optional diagnostic logging | Prevent logging errors from masking business or database exceptions |

Never use a broad `catch (Exception)` to assume all extension errors are ignorable.

`finally` handles cleanup, yet code inside it can still throw and mask the original exception. Audit logging hooks, context restoration, and resource closing for proper ownership.

A mapper call returning normally does not mean the transaction committed. An "operation completed" audit belongs at the right lifecycle hook; emitting it right after `proceed` can misreport a transaction that rolls back later.

## 10. Plugins modifying SQL must keep bindings and caches consistent

Modifying a SQL string affects multiple pieces of metadata:

- Placeholder ordering.
- `ParameterMapping` list.
- Parameter object.
- Additional parameters created by `foreach` or `bind`.
- `TypeHandler` and JDBC types.
- `RowBounds` or pagination metadata.
- Relevant cache keys.
- Auxiliary queries such as count queries.

For instance, adding a tenant predicate without adding/binding the value properly can fail or filter inaccurately. Constructing a new `BoundSql` while dropping additional parameters can cause failures only in dynamic SQL while static queries pass tests.

More dangerously, SQL differentiating tenants while cache keys reflect the old scope can return stale data to the wrong tenant. Reordering a logging plugin will not fix that inconsistency.

During review, require an explanation of when each piece of metadata is created and consumed. A single SQL string `replace` is not proof that joins, CTEs, `UNION`s, comments, literals, and supported dialects are handled properly.

## 11. Caches can bypass low-level checkpoints

A plugin on `StatementHandler.prepare` or `ResultSetHandler` does not automatically run when results are served from cache.

Therefore:

- Never enforce authorization exclusively at a stage that a valid cache hit can bypass.
- Cache keys must fully distinguish tenant/permission scopes that change results.
- Putting tenant into a map without it participating in SQL/mapping does not guarantee cache keys include it.
- Caches outside MyBatis, such as service caches, must also be audited.
- Permission revocation needs invalidation/freshness policies matching the contract.

If a plugin masks columns by role after reading the result set, check whether cached results are shared across roles. Never mutate a shared cached object per request to hide/show fields assuming other requests remain unaffected.

Filtering authorization and choosing projections before fetching data is generally easier to verify than loading sensitive data and hoping a late hook strips it consistently.

## 12. Plugin ordering is part of the security model

For standard wrapping plugins intercepting the same method, the later-registered plugin wraps on the outside and runs its pre-processing first.

Example:

```text
Registered: Policy, Timing

Timing starts
  Policy checks
    target executes if permitted
  Policy returns
Timing ends
```

Reversing registration can cause calls rejected by `Policy` to bypass `Timing`. Metric meanings shift; for SQL-transforming plugins, what downstream plugins observe changes as well.

Document concrete ordering constraints:

```text
Which policies must apply before cache keys are created?
In what state must pagination/count plugins receive SQL?
Where does the final SQL logger observe statements?
Should denied calls be audited at the outer layer?
```

When plugins intercept different target object types, do not mechanically apply single-object proxy ordering to the whole flow. Verify the actual execution path.

## 13. Avoid global mutation and per-request state in fields

Plugins can be invoked concurrently by multiple sessions/threads. Fields like these are red flags requiring careful inspection:

```java
private String currentTenant;
private Object currentParameter;
private Connection currentConnection;
private long startedAt;
```

Per-invocation data should generally live in local variables. Shared configuration should be initialized at startup and remain immutable while serving requests.

Also check for mutating shared `MappedStatement`, result maps, or `Configuration` structures per tenant/request. Doing so can expose modified configuration to other requests.

Using reflection to mutate internal fields adds version fragility and makes mutation harder to trace. When unavoidable, scope, compatibility, and concurrency must be explicitly justified and tested; never treat it as a stable default customization API.

## 14. `ThreadLocal` and connections need strict lifecycles

Tenant/actor context in a thread-local must be set from verified sources and restored/cleared in `finally`. Nested calls must restore the prior context; thread pools and async work need dedicated policies.

Seeing a `Connection` or `Statement` inside a plugin does not mean the plugin owns that resource. Committing, rolling back, closing, or retaining a connection for reuse can break transactions and leak data across requests.

If database policies rely on session/connection state, verify:

- Context is set on the exact physical connection.
- It persists long enough for the query without leaking to the next borrower of the connection.
- Error, timeout, and cancellation paths are handled.
- Caches never serve results before the database re-evaluates the policy.

Never use shared state on a plugin as a substitute for transaction/session lifecycle management.

## 15. Logging and auditing can become data-leak paths

Providers and plugins often see SQL, parameters, and results. Having technical access to read them does not mean all data should be logged.

Audit:

| Content | Question |
|---|---|
| Parameters | Do they include passwords, tokens, identifiers, or personal data? |
| Interpolated SQL | Does it push sensitive values into long log strings? |
| Results | Does it dump entire rows or collections? |
| Exceptions | Do they expose SQL/schema to clients? |
| Metric labels | Do individual IDs/values cause unbounded cardinality? |
| Destinations | Where is data sent, and who has read access? |

An audit plugin invoking an audit mapper inside `intercept` can re-enter the same interceptor chain and cause recursion. It can also alter transactions, locks, or latency of the original query.

If auditing requires durability or atomicity with business actions, design that relationship explicitly. Never insert a mapper call inside a plugin and treat it like a side-effect-free log line.

## 16. Resource budgets for extensions

An extension also needs budgets for:

- Filter sizes and bind parameter counts.
- Sub-queries or retries.
- SQL/expression-tree processing depth.
- Internal cache memory and retained key counts.
- Log/audit/metric queues.
- I/O time and concurrent operations.

For instance, an unbounded SQL-parse cache can grow per dynamic SQL variant. Serializing every result for logging defeats cursors and retains large payloads in heap.

Enforce bounds before heavy work whenever possible. A database timeout does not automatically bound Java-side SQL parsing, logging, or mapping costs.

## 17. Configuration and supply chain also require control

Record versions of custom providers/plugins, their source code, and the dependencies they pull in. When upgrading MyBatis, drivers, or extensions, re-test paths that interact with them.

Points to review:

- Which classes are loaded from config, and who can edit that config?
- Does a plugin add datasources, HTTP clients, or external data sinks?
- Do configs hold credentials or URLs outside needed scope?
- Do duplicate/conflicting dependencies make runtime differ from compile time?
- Are internal-API dependencies re-verified on upgrades?
- Could registration create duplicate instances or attach to unintended factories?

Pinning versions and reviewing changes helps reproduce behavior, yet does not replace code inspection and security tracking in the project's dependency management workflow.

Never assume a library "is just a MyBatis plugin" and therefore cannot affect anything outside SQL.

## 18. Test along risky data paths

A minimum verification matrix tailored to application scope can include:

| Scenario | Evidence needed |
|---|---|
| Strings with quotes / test syntax | Values never become SQL structure |
| Unsupported sort/field/operator | Rejected or falls back to designed choice; never raw-concatenated |
| Missing tenant/context | Never runs an unintentionally broad query |
| Two tenants with colliding keys | Zero cross-contamination in queries and caches |
| Dynamic SQL `foreach`/`bind` | Mappings and additional parameters remain accurate |
| CTE/join/`UNION` within supported scope | Policy applied accurately, or rejected explicitly if unsupported |
| Cache hit | Permissions and data remain correct even without creating a JDBC statement |
| Multiple plugins | Ordering and intermediate metadata remain valid |
| Batch/cursor/reuse modes | Phases and lifecycles are never conflated |
| SQL/plugin/log error | Exceptions, rollbacks, and cleanup adhere to contract |
| Multithreading | Zero tenant/parameter/resource leaks |
| Sub-queries/audits | No recursion or unintended duplicate writes |

For permission-denied branches, verify the inner target/mapper never executes. For write operations, inspect database state after commit/rollback rather than merely counting calls to a mocked method.

Adversarial testing should use isolated schemas and fixtures. Use distinctly identifiable data across tenants/roles so misreturned results stand out immediately.

## 19. Inspect final SQL, yet do not look only at the SQL string

A review or test should connect:

```text
Statement ID
  -> permission context
  -> SQL after transformations
  -> corresponding metadata and bound values
  -> database outcomes/effects
  -> cache and transaction behavior
```

SQL containing a tenant predicate does not prove cache keys isolate tenants. SQL containing `?` does not prove an underlying procedure does not build new SQL. Correct cache-miss results do not prove cache hits behave correctly.

Also never replace every `?` with literals and treat that string as binding proof. Nulls, timestamps, JSON, and additional parameters require inspection aligned with real JDBC/`TypeHandler` execution.

Security conclusions must rest on both code paths and verified behavior, not merely a log snapshot of one successful request.

## 20. Document findings by impact and scope

Findings can be documented concisely using this structure:

```text
Affected extension point and statements/factories:
Reachable data sources:
How the value/permission/resource boundary is broken:
Preconditions for the issue to occur:
Observable impact:
Fix at the right layer:
Regression test proving intended behavior:
```

For instance, "provider uses string concatenation" is insufficient. Concatenating constant strings may be harmless; show which untrusted data enters SQL structure.

Similarly, "plugin does not run at prepare during cache hit" is merely a mechanism description. It becomes a security flaw when a mandatory policy is enforced only there and the cache can return out-of-scope data. Stating the exact chain of conditions enables fixing the root cause.

## 21. Practical guiding rules

Treat providers and plugins as infrastructure code with authority over many queries. Keep inputs as bound values, keep SQL structure from trusted sources, keep permission scopes explicit, and handle errors according to the extension's actual responsibility.

Review SQL, caching, ordering, shared state, resource lifecycles, and observability together. Test denial paths, cache hits, and concurrent errors alongside happy paths to prove extensions maintain security boundaries under real application usage.