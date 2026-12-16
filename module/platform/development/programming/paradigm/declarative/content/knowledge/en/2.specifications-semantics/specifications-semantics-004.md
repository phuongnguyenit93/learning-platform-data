# Inputs, Environment, and Specification Assumptions

## 1. A Specification Is Always Interpreted in Context

Declarative programming describes desired results, rules, or states. Yet a statement or set of constraints does not fully determine its meaning without input data and an interpretation context. The same specification can yield different results when data changes, the engine upgrades, the timezone differs, or an assumption about missing values no longer holds.

Executing a specification can be modeled as:

\[
\operatorname{Result} = \llbracket S \rrbracket_{E,A}(I)
\]

Where:

- \(S\) is the specification: query, expression, rule, constraint set, or target-state configuration.
- \(I\) is the input: data, parameters, events, or current state.
- \(E\) is the environment: engine, version, configuration, permissions, resources, and related services.
- \(A\) represents the assumptions used when interpreting the specification.
- `Result` is the outcome or solution set under system semantics; execution can also fail, time out, or produce no solution.

This notation emphasizes that the outcome depends on all four components. Storing only the specification without recording critical inputs, environment, and assumptions can make results difficult to reproduce or explain later.

## 2. Inputs Are a Data Contract

An input is not just a file or a table. It encompasses structure, types, value domains, and data interpretation rules. A clear input contract ensures the specification author, engine, and data provider share the same understanding of what is permitted to appear.

### Structure and Data Types

Specify field names, data types, required fields, optional fields, nested structures, and version compatibility rules. For instance, is `amount` an integer in Vietnamese dong, a decimal in dollars, or a string containing a currency symbol? Is `created_at` an absolute instant or local time without timezone? Without clarification, two components may read the same value in two different ways.

Data types also determine valid operations. Comparing integers with floating-point numbers, decimal rounding, integer overflow, floating-point precision, and implicit casting can all affect results. For currency or quantities requiring exact precision, specify the unit and representation, such as integers in minor units or a decimal type with defined precision and rounding rules.

### Value Domains and Validity

A numeric field can still receive values that are invalid from a business perspective. Non-negative age, quantity not exceeding warehouse capacity, end date not preceding start date, and status codes belonging to a defined set are domain validity conditions.

A contract can be summarized in a table:

| Field | Type and Valid Domain | Rules to Clarify |
| --- | --- | --- |
| `quantity` | Non-negative integer | Is 0 allowed? What is the maximum limit? |
| `amount` | Decimal in currency units | Precision, rounding rule, and currency type |
| `status` | One of published status codes | Are unknown codes rejected or treated as unknown status? |
| `created_at` | Timestamp with timezone | Source timezone and normalization method |
| `customer_id` | String or UUID | Uniqueness rule, case sensitivity, and identifier scope |

Validate the contract at the data ingestion boundary. If data is invalid, the system needs a clear policy: reject the record, quarantine it for inspection, log an error, or apply a published default value. Silently fixing data can hide upstream bugs.

### Missing Values, Null, and Default Values

Three states are frequently confused:

- **Missing field:** the sender did not provide the attribute.
- **Null:** the attribute is present but denotes no value according to format or system conventions.
- **Default value:** the system automatically assigns a value when input is missing or invalid.

They can carry different meanings. For example, missing `discount` might mean using the default policy; `discount: null` might mean the discount rate is unknown; while `discount: 0` means confirmed zero discount.

SQL clearly illustrates part of the difference: the expression `column = NULL` does not check for null values under SQL's three-valued logic. `IS NULL` must be used. A `WHERE` predicate retains only rows whose condition evaluates to TRUE; FALSE and UNKNOWN are both excluded. Therefore, you must understand how the engine handles nulls when writing filters, joins, and aggregations.

### Multiplicity, Ordering, and Identity

A specification should state whether data can be empty, duplicated, or unordered. A set, a list, and an event stream do not share the same semantics:

- Sets typically ignore order and do not keep duplicates.
- Lists preserve order and can contain duplicates.
- Event streams may depend on arrival order, emission timestamps, or watermarks.

A SQL query without `ORDER BY` does not guarantee returned row order. If the application needs stable ordering, specify sort criteria and a tie-breaker key. Similarly, if deduplication is needed, define the identity key and uniqueness scope; do not assume two records matching a few fields represent the same entity.

### Time, Language, and Representation

Time requires distinguishing calendar dates, local wall-clock times, and absolute instants. `2026-12-09 09:00` is insufficient to identify an instant without a timezone. Daylight saving rules, date formats, historical timezone changes, and second vs. millisecond precision can all affect comparisons.

Beyond time, consider character encodings, Unicode normalization, string comparison rules, locales, and decimal separators. For example, case-insensitive comparison or linguistic sorting can yield different results across collations. When data comes from multiple systems, define normalization rules before comparing or merging data.

## 3. Execution Environment Determines How Specifications Are Interpreted

The environment includes components outside the specification text that can affect results or executability.

### Engine, Runtime, and Version

Database engines, Stream libraries, rule engines, solvers, and controllers each have their own semantics, limits, and execution strategies. A newer version can add syntax, alter optimizer plans, or fix bugs. Therefore, record engine name, runtime version, library versions, and enabled features when results require reproducibility.

Do not assume two engines supporting the same syntax share identical behavior everywhere. Rely on the language contract and specific version documentation, especially regarding null behavior, type casting, ordering, error handling, transaction isolation levels, and parallel optimization.

### Configuration and External State

Settings such as default timezone, locale, collation, numeric precision, memory limits, timeouts, thread counts, parallelism mode, permissions, and feature flags can change results or determine whether execution completes.

Data state also matters. A query running on a data snapshot at time T can differ from one running after another transaction updates data. In distributed systems, determine whether reads are consistent, what synchronization lag is acceptable, and how late-arriving records are handled.

### Clocks, Randomness, and External Services

A specification can implicitly depend on the system clock, random number generators, remote APIs, DNS, credentials, or periodically updated reference data. If these dependencies are not surfaced, the same stored input can yield different results on subsequent runs.

For example, a filter for "orders in the last 24 hours" depends on evaluation time and timezone handling. An allocation calculation with a random factor depends on the seed and RNG algorithm. An exchange-rate validation rule depends on the rate source and retrieval timestamp. When reproducibility is needed, make these values explicit inputs or record the source, version, and retrieval time.

### Permissions and Resource Limits

A syntactically valid specification can still fail to execute if the runner lacks permission to read tables, call services, or mutate resources. Solvers can time out; queries can exceed memory limits; controllers can hit API quotas. Distinguish "no solution exists" from "no solution found within limits," and distinguish "no data" from "no permission to access data."

## 4. Assumptions Must Be Stated Explicitly

An assumption is something the specification or engine relies on without necessarily checking it directly. An assumption may be valid in one environment yet false in another. Documenting assumptions turns implicit knowledge into verifiable conditions.

Assumptions can be grouped into the following categories:

1. **Data assumptions:** data is complete, has no duplicate keys, is normalized, is sufficiently fresh, or always includes required fields.
2. **Business domain assumptions:** quantities are non-negative, each order belongs to one region, time intervals share the same timezone, or one resource cannot be allocated to two tasks simultaneously.
3. **Semantic assumptions:** null means unknown; unmentioned facts are treated as false; input order is preserved; all solutions are equally valuable.
4. **Environment assumptions:** the engine supports required features, transactions see a consistent snapshot, the controller keeps running, or external services are reachable.
5. **Operational assumptions:** inputs do not mutate during processing, operations can be retried safely, results are consumed once, or the system tolerates duplicate processing.

A good assumption has a scope, rationale, and verification method. For example: "Each `customer_id` is unique within a tenant" can be enforced by a unique constraint in the database. "All input timestamps are normalized to UTC" can be validated at the ingestion layer. "The controller will converge if external APIs are healthy" must be verified via monitoring and failure testing, not merely config syntax validation.

## 5. Common Assumptions in Declarative Models

### SQL and Relational Data

A SQL query is interpreted against a schema, data, and DBMS rules. Authors must clarify column types and nullability, keys, joins, collation, timezones, transaction isolation levels, and result ordering. For example, a join can multiply rows if the joined side's key is not unique as assumed. `ORDER BY` sorts only by the stated keys; if keys tie and there is no tie-breaker key, the relative order among those rows is undefined.

Example query:

```sql
SELECT order_id, created_at
FROM orders
WHERE created_at >= :from_time
  AND created_at < :to_time
  AND payment_status = 'PAID'
ORDER BY created_at, order_id;
```

For the query to have stable meaning, the contract must clarify that `:from_time` and `:to_time` share the same timezone and boundary conventions; `created_at` is stored under the same standard; `order_id` provides a stable tie-breaker order; `payment_status` has controlled type and status codes; and which data snapshot the query runs against.

### Java Stream and Data Transformations

A Stream pipeline depends on the data source, encounter order characteristics, sequential vs. parallel execution, and properties of passed functions. If functions inside `map`, `filter`, or `forEach` have side effects, results can depend on order or parallel execution. Parallel reductions require associative combiners; if the combiner fails this requirement, results can be wrong or vary across partitioning strategies.

```java
List<Integer> totals = orders.stream()
    .filter(order -> order.isPaid())
    .map(Order::totalCents)
    .toList();
```

This code assumes `orders` is a stable source during traversal, `isPaid` and `totalCents` return consistent results, and the unit of `totalCents` is cents. If switching to `parallelStream`, re-evaluate assumptions about shared state, ordering, and thread safety.

### Logic and Rule Systems

Logic systems must clarify the knowledge domain, inference rules, and assumptions about unknown facts. Under the closed-world assumption, what cannot be proven is generally treated as false within the database under consideration. Under the open-world assumption, lacking information is insufficient to conclude falsehood.

These two interpretations lead to different decisions. If a system grants resource viewing permission when fact `authorized(user, resource)` exists, failing to find the fact may be interpreted as unauthorized under a closed-world model. Under an open-world model, the status might simply be unknown and require querying another source. Choose the interpretation fitting the business and specify how missing, conflicting, or unsynchronized data is handled.

### Constraints and Solvers

A constraint model must define variable types, value domains, precision, mandatory conditions, and objective functions if any. For example, integer variables vs. real variables produce different solution spaces; constraint `x < 10` differs from `x <= 10`; minutes differ from seconds.

If multiple optimal solutions tie, determine whether any is acceptable or a stable tie-breaking rule is needed. When a solver stops due to timeout or resource limits, the returned status may be unknown or a feasible solution not yet proven optimal. Do not interpret "not yet proven feasible" as "infeasible," or "found a solution" as "found an optimal solution."

### Desired-State Configurations and Controllers

A desired-state configuration file assumes the controller has permission and capability to observe, create, or update the corresponding resources. Clarify field ownership, handling of manual edits, reconciliation intervals, retry policies, and error reporting when desired state cannot be reached.

For example, declaring three service replicas does not guarantee three ready replicas at all times. Resources may be scarce, quotas exhausted, images unpullable, or nodes under-provisioned. Target-state specifications must be accompanied by operational conditions and observability signals to distinguish desired state from actual state.

## 6. Turning Assumptions into Verifiable Contracts

A specification contract should distinguish at least four layers:

- **Preconditions:** what must hold before evaluating the specification, e.g., data has passed schema validation and start time is before end time.
- **Invariants:** what must always hold throughout the process or across all accepted states, e.g., a resource is never allocated to two conflicting tasks.
- **Postconditions:** what must hold for the result, e.g., every assigned order has a valid worker and total load does not exceed capacity.
- **Environmental assumptions:** conditions outside the specification, e.g., supported solver version, consistent data snapshot, and reachable provisioning API.

A concise description template might look like:

```yaml
specification:
  purpose: Assign orders to qualified workers
  inputs:
    orders:
      schema_version: 2
      required_fields: [order_id, zone_id, required_capacity]
      assumptions:
        - order_id is unique within a single run
        - required_capacity is a non-negative integer
    workers:
      required_fields: [worker_id, zone_id, available_capacity]
      assumptions:
        - available_capacity uses the same unit as required_capacity
  preconditions:
    - Every zone_id belongs to the active zone catalog
  constraints:
    - Assign only workers in the same zone as the order
    - Total worker load does not exceed available_capacity
  result:
    - Each order is assigned or has an unassigned reason
  environment:
    solver_version: Pinned to deployment version
    timeout_seconds: 10
  failure_policy:
    invalid_input: Reject
    timeout: Return best known status with timeout indicator
```

This is an illustrative template, not a standard YAML schema. The key point is that assumptions are tied to specific data fields, conditions, and error policies. In real systems, use automatically validated schemas so documentation and execution configs do not drift apart.

## 7. Verifying Assumptions and Detecting When They Break

Assumptions are only useful when there is a way to verify them. Multiple verification layers can be combined:

1. **Boundary checks:** validate schema, types, value domains, time formats, units, and unique keys as data enters the system.
2. **Pre-run checks:** verify engine/version, permissions, configuration, required parameters, and dependency availability.
3. **Runtime checks:** monitor timeouts, quotas, access errors, late data, state changes, and convergence conditions.
4. **Result checks:** verify postconditions, invariants, and business bounds on returned results.
5. **Checks over time:** track violation rates, schema drift, version changes, sync lag, and expired assumptions.

Not every assumption can be fully proven by automated checks. Some assumptions must be backed by contracts with other systems, operational monitoring, or data governance processes. When direct verification is impossible, state the source of assurance and the responsible owner.

## 8. Testing Across Multiple Inputs and Environments

Testing one happy-path example on one machine proves only one specific case. To evaluate specification reliability, test scenarios that expose assumptions:

- **Data boundaries:** empty input, zero quantity, values right at limits, Unicode strings, timestamps at day boundaries or DST transitions.
- **Anomalous data:** nulls, missing fields, duplicate keys, unknown status codes, mismatched units, and late-arriving events.
- **Environment shifts:** engine upgrades, collation changes, timezone changes, sequential vs. parallel execution, resource limit changes.
- **Concurrent state:** data updated during a query, two controllers processing simultaneously, or slow external service responses.
- **Failures and recovery:** timeouts, dropped connections, retries, mid-run process restarts, and repeated operations.

Property-based testing can generate diverse inputs to check invariants. Metamorphic testing checks relationships between runs—for example, adding an unrelated record must not change the result of a query filtering for a different customer. Integration tests verify assumptions between the engine and external systems. For non-deterministic or multi-solution specifications, verify result validity conditions rather than hardcoding against a single solution.

## 9. Reproducibility and Explainability

When an outcome needs investigation, enough information must be retained to reconstruct the context used. Depending on system criticality, this information may include:

- Versions of the specification, schema, and reference data.
- Input parameters, data snapshot timestamp, and data source.
- Engine, runtime, libraries, and solver/controller versions.
- Relevant configurations such as timezone, locale, collation, timeout, and parallelism mode.
- Random seeds, logical clocks, or evaluation timestamps if they affect results.
- Validated assumptions, checks executed, warnings, and error states.

Not every system needs to store all input data. Version identifiers, checksums, controlled snapshots, or trace metadata aligned with security and retention requirements may suffice. The goal is enough evidence to explain how the result was produced without introducing additional data risk.

A small change in input or environment can alter results. Therefore, when deploying a new specification version, record before and after versions, test on representative data, compare results, and watch for invalidated assumptions.

## 10. Practical Workflow for Building a Specification

The following sequence applies to queries, pipelines, rule systems, constraint models, or desired-state configurations:

1. **State the goal:** define the target result or state and how to recognize success.
2. **Describe inputs:** declare schemas, types, value domains, units, nulls, duplicates, ordering, and data sources.
3. **Lock down semantics:** specify how missing data, time, string comparisons, multiple solutions, and unknown cases are interpreted.
4. **Record environment:** specify engine, version, configuration, permissions, data state, dependencies, and relevant resource limits.
5. **List assumptions:** write preconditions, invariants, postconditions, and environmental assumptions; attach a verification method to each.
6. **Define failures:** distinguish invalid data, no results, no solution, unknown, timeout, and infrastructure errors.
7. **Test and observe:** test boundary data, environment variations, partial failures, and check postconditions; add logs/metrics to detect broken assumptions.
8. **Manage changes:** version specifications, schemas, and configurations; re-evaluate assumptions when upgrading engines or changing data sources.

## Conclusion

A specification has precise meaning only when placed in the context of its inputs, environment, and assumptions. The data contract defines what enters; the environment defines the engine and interpretation conditions; assumptions clarify what is believed to hold; and checks and observability tell us whether those beliefs remain true in operation.

When these factors are clearly documented, declarative specifications become easier to test, explain, reproduce, and evolve safely. When left unstated, an apparently simple statement can still yield surprising results because different components are applying different interpretations to the data or context.
