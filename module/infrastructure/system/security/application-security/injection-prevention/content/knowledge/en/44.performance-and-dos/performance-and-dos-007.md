# GraphQL complexity limit: controlling query cost and preventing DoS

## 1. What is a GraphQL complexity limit?

A **GraphQL complexity limit** is a mechanism that estimates and caps the amount of work a GraphQL operation can generate **before execution**, preventing syntactically valid yet overly expensive queries from exhausting CPU, RAM, database connections, downstream APIs, or bandwidth. Unlike a typical REST endpoint with a relatively fixed response shape, GraphQL lets clients choose fields, nested relationships, repetitions via aliases, fragments, and pagination arguments. As a result, a tiny HTTP request does not necessarily correspond to a cheap operation.

This lesson belongs to the **Performance and DoS** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies injection vulnerabilities when untrusted data is interpreted as commands, queries, or executable syntax—including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—with defenses such as parameterization, output encoding, testing, and context-aware controls. In GraphQL, complexity limiting acts as a **resource and work-scope control** at the query boundary; it complements injection prevention, but **does not replace** GraphQL input injection defenses, SQL/NoSQL injection prevention, or object-level authorization.

A GraphQL operation can:

- Request excessive root fields and aliases in a single request.
- Traverse nested relationships, creating massive fan-out.
- Fetch paginated lists with `first`, `last`, or `limit` values exceeding budgets.
- Spread fragments repeatedly to obscure total field executions.
- Hit CPU-heavy fields (search, full-text, analytics), network calls, or database joins.
- Multiply total cost via HTTP batching, retries, or concurrent requests.
- Return a massive response even when the query AST is shallow.

**Core principle:** control both **estimated worst-case cost** before execution and **actual resource consumption** across resolvers, databases, networks, response serialization, and orchestration.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish **depth**, breadth, field count, alias count, estimated cost, and actual cost.
2. Explain why nested lists multiply workload exponentially.
3. Design **field weights**, list multipliers, pagination bounds, and cost budgets.
4. Analyze the GraphQL AST after parsing/validation rather than using regexes.
5. Handle aliases, fragments, inline fragments, variables, and multiple operations properly.
6. Enforce limits pre-execution alongside tenant authorization and rate limiting.
7. Build an illustrative fail-closed estimator in GraphQL.js for a bounded schema.
8. Organize resolver-specific timeouts, DataLoader batching, DB limits, and cancellation.
9. Audit batching, persisted queries, introspection, mutations, subscriptions, and incremental delivery.
10. Write regression tests with **both cost and side-effect oracles**.
11. Monitor drift between estimated cost and actual resource consumption.
12. Recognize the limitations of static complexity analysis.

## 2. At which boundaries does GraphQL generate cost?

```mermaid
flowchart TD
  A["Untrusted GraphQL document + variables"] --> B["Transport byte/JSON limits"]
  B --> C["Parse AST with token budget"]
  C --> D["Validate schema + authorization preconditions"]
  D --> E["Cost/depth/alias/list-size estimator"]
  E --> F{"Within budget?"}
  F -->|"No"| R["Reject safely: no resolver invocation"]
  F -->|"Yes"| G["Admission control: principal/tenant rate budget"]
  G --> H["GraphQL execution"]
  H --> I["Resolvers + DataLoader + DB/services"]
  I --> J["Bounded response + telemetry"]
  H --> K["Deadline/cancellation/resource quotas"]
  I --> K
```

There are at least five resource-consumption layers:

| Layer | Resource cost | DoS example |
| --- | --- | --- |
| Request parsing | Bytes, JSON/GraphQL tokens, memory/CPU | Oversized query text, giant AST |
| Schema validation | CPU, AST traversal, fragment/type analysis | Thousands of selections/variables |
| Query planning | Recursion/depth, cost calculation | Repeated fragment spreads |
| Execution | Resolver calls, DB queries, object allocations | Nested lists, aliases, N+1 |
| Output/downstream | Serialization, network bytes, logging, caching | Huge JSON payload, export/download |

**The complexity estimator itself must be bounded.** If you only enforce limits after parsing and validating a massive document, attackers can exhaust service resources **before the guard ever runs**.

### Do not equate complexity with injection

A low-cost query can still suffer SQL injection if a resolver concatenates input into SQL source. Conversely, a high-cost query can be completely legitimate and authorized if executed through a dedicated workflow with sufficient budget. Two axes require independent controls: **syntax/authorization** and **resource cost**.

## 3. Example of nested lists multiplying workload

Given a schema:

```graphql
type Query {
  viewer: User!
}

type User {
  id: ID!
  friends(first: Int = 10): [User!]!
}
```

An operation:

```graphql
query NestedFriends {
  viewer {
    friends(first: 20) {
      friends(first: 20) {
        friends(first: 20) {
          id
        }
      }
    }
  }
}
```

If each list actually returns 20 elements, the leaf `id` field alone can resolve up to:

\[
20 \times 20 \times 20 = 8{,}000
\]

times—before counting object allocations, database queries, serialization, and list loading costs. If resolvers fan out over network or DB calls without batching, the workload is vastly higher.

**Checking only `depth = 4` or query text length misses this cost.** You need per-field costs and **list-size multipliers**.

### Distinguish upper bounds from actual runtime counts

The `20^3` estimate is a **guaranteed upper bound**. If a resolver ignores the requested limit of 20 and returns 100 records anyway, the estimator's guarantee breaks. Therefore **resolvers must enforce pagination bounds** and actual output counts; the estimator cannot simply trust input arguments.

## 4. Depth, breadth, and cost do not substitute for one another

| Metric | What it measures | Example risk missed |
| --- | --- | --- |
| Query byte length | Source size | Short query with giant `first` |
| AST token count | Token count / parse complexity | Tiny AST with nested list fan-out |
| Depth | Nesting levels | Many root fields all at depth 2 |
| Field count | Requested selections | Cost differs drastically between `id` and `fullSearch` |
| Alias count | Aliases / field variations | Aliases with different arguments |
| Root field count | Operation entry points | Hundreds of root searches |
| List-size bounds | Upper-bound cardinality | Multiplicative nested pagination |
| Weighted cost | Policy-assigned total work | Cannot always predict actual DB plans |
| Actual work | Resolvers/DB/network/time/bytes | Query planner underestimates |

### Example: shallow depth yet wide breadth

```graphql
query ShallowButBroad {
  a: user(id: "demo_1") { id }
  b: user(id: "demo_2") { id }
  c: user(id: "demo_3") { id }
  d: user(id: "demo_4") { id }
}
```

Each selection is only two levels deep, yet every alias can trigger a separate DB lookup. Design schemas with appropriate batch lookups/dedup, and ensure estimators count **distinct selections** and resolver costs.

### Example: deep yet relatively cheap

A chain of simple object fields `viewer { profile { settings { theme } } }` may be cheap if objects are already in memory without triggering I/O. Thus **depth limits serve as guardrails**, whereas **weighted complexity** gives finer discrimination.

## 5. Scoring model: base cost plus child cost

An illustrative formula:

\[
C(f) = b(f) + m(f, args, context) \times C(children(f))
\]

Where:

- `b(f)` is the **base weight** of the resolver or field.
- `m(f, args, context)` is the **multiplier**: typically 1 for scalars/objects; the upper-bound item count for lists.
- `C(children)` is the sum of child field costs in the AST after expanding fragments/aliases.
- For operations with multiple root fields, cost is typically the sum of all roots.
- When a field incurs heavy I/O, its base weight must exceed an in-memory scalar's weight.

Example policy:

| Field | Base cost | Multiplier |
| --- | ---: | --- |
| `Query.viewer` | 2 | 1 |
| `User.id` | 1 | 1 |
| `User.name` | 1 | 1 |
| `User.friends(first)` | 3 | bounded `first` |
| `Query.search(first)` | 8 | bounded `first` |
| `Item.title` | 1 | 1 |
| `Query.reportAnalytics` | 50 | Separate policy |

### Worked example

```graphql
query Example {
  viewer {
    friends(first: 5) {
      id
      friends(first: 3) {
        name
      }
    }
  }
}
```

Using the policy above:

\[
\begin{aligned}
C(\mathrm{friends}(3)) &= 3 + 3 \times 1 = 6\\
C(\mathrm{friends}(5)) &= 3 + 5 \times (1+6)=38\\
C(\mathrm{viewer}) &= 2 + 38 = 40
\end{aligned}
\]

These are **application-defined cost units**, not 40 ms, 40 SQL queries, or 40 CPU instructions. To make costs meaningful, **calibrate** weights using telemetry and worst-case fixtures.

## 6. Cardinality: upper bounds must be enforced

Every list field must define the **maximum number of elements** it can emit per parent. Cardinality sources include:

- `first`/`last` in cursor pagination.
- Validated `limit`/`pageSize` arguments.
- Fixed counts guaranteed by schema/business contract.
- Hard caps per user, tenant, or role.
- Policies for unpaginated relationships.
- Proven upper bounds from database/business invariants.

### Anti-pattern

```graphql
type Query {
  orders: [Order!]!
}

type Order {
  items: [OrderItem!]!
}
```

Without limits on `orders` or `items`, cost analysis lacks a trustworthy upper bound. Assuming a tiny default inside the estimator while the resolver returns an unbounded list is **dangerous underestimation**.

### Adding a contract

```graphql
type Query {
  orders(first: Int = 20): [Order!]!
}

type Order {
  items(first: Int = 20): [OrderItem!]!
}
```

However, SDL `first: Int = 20` **does not enforce a maximum**. Resolvers must reject or clamp per an explicit policy, and the estimator must share **those exact bounds**. Silently clamping can confuse clients unaware their request was altered; for security-sensitive workloads, return a clear validation error.

### Scalars have costs too

A string field like `content` or `description` can return megabytes. Alongside list counts, enforce **field output byte limits**, database row/materialization budgets, and response size quotas.

## 7. Pagination variables, defaults, null, and coercion

Easy-to-misestimate cases:

```graphql
query Paged($n: Int = 5) {
  viewer {
    friends(first: $n) { id }
  }
}
```

- If the client sends `{"n": 20}`, the cost must use 20, not the default 5.
- If `n` is omitted, the GraphQL variable definition supplies default 5.
- If the client sends `{"n": null}`, that is **not the same** as omitting the variable. Policy should reject null or define explicit semantics.
- If the field argument defaults to 20 and the operation omits the argument, the estimator must use the default **matching execution**.
- If a variable passes string `"20"` instead of an integer, reject rather than relying on loose coercion.
- Reject `-1`, `0`, floats, or out-of-range numbers per business contract.
- If the schema uses custom pagination scalars, ensure **estimator and resolver share the exact same parser/coercer**.

### Recommended sequence

1. Parse and validate the document against the schema.
2. Coerce variables/arguments per GraphQL schema and policy.
3. Reject missing/null/out-of-range values or apply defined defaults.
4. Compute cost from **effective coerced arguments**.
5. Run resolvers only after cost and admission pass.
6. Resolvers **re-enforce** the maximum page size to preserve the upper bound.
7. Never let an execution path bypass validation while still relying on the estimator.

**A raw variable map is not an authoritative validated input.** In production, use your framework's coercion/validation APIs or a verified validator.

## 8. Aliases: one field can be invoked many times

```graphql
query RepeatedLookup {
  first: user(id: "demo_a") { id }
  second: user(id: "demo_b") { id }
  third: user(id: "demo_c") { id }
}
```

Aliases let callers select the same field with different arguments inside one selection set. An AST estimator counting only **unique field names** will undercount. Every alias/selection can generate separate work.

### Key considerations

- Aliases are not injection merely because clients choose field names.
- Identical field selections may be **merged** by GraphQL execution if response keys, arguments, and types match. Summing every AST occurrence may **overestimate**, which is generally safer than undercounting.
- If counting aliases in the AST, enforce alias caps across the **selected operation and expanded fragments**, not just raw query text.
- Fragments can reuse the same selections in multiple places; cost algorithms must trace **execution paths**, not just fragment definition counts.
- Resolvers using DataLoader/caching may reduce actual runtime work, yet admission limits must never assume cache hits.
- Transport-level multi-query batching can multiply executions beyond aliases.

### Two distinct limits

**Alias counts** curb excessive variations and response-key overhead. **Weighted cost** estimates total work; neither replaces the other.

## 9. Fragments and inline fragments: do not count with regexes

```graphql
fragment BasicUser on User {
  id
  name
}

query ReuseFragment {
  viewer {
    friends(first: 10) {
      ...BasicUser
    }
  }
}
```

Counting `id`/`name` in raw text sees each field once, yet both fields execute across up to 10 users.

### AST fragment-handling checklist

1. Parse and validate the full document prior to estimation.
2. Build a registry keyed by fragment definition name.
3. At each fragment spread, traverse the fragment's selection set at **the call site**.
4. Handle inline fragments and type conditions on interfaces, unions, and concrete types.
5. Reject fragment cycles even though standard GraphQL validation catches them, as defense in depth.
6. Do not count unused fragment definitions as runtime execution work, unless tracking parse/validation overhead separately.
7. For mutually exclusive type conditions, a type-aware estimator can take the **max branch**, while a simpler estimator may **sum branches** conservatively.
8. Guard against expensive repeated-fragment traversal algorithms via AST/expansion/compute budgets.
9. Resolve `operationName`; multiple operations in one document do not mean all execute in one request.
10. If using GraphQL incremental delivery, count deferred/streamed fragments in total eventual cost.

**Never assume a fragment "counted once" is free everywhere else it is spread.**

## 10. Interfaces, unions, and type-conditioned selections

```graphql
interface Node {
  id: ID!
}

type User implements Node {
  id: ID!
  friends(first: Int = 10): [User!]!
}

type Article implements Node {
  id: ID!
  body: String!
}

type Query {
  nodes(first: Int = 10): [Node!]!
}
```

A client can query:

```graphql
query AbstractItems {
  nodes(first: 10) {
    id
    ... on User {
      friends(first: 10) { id }
    }
    ... on Article {
      body
    }
  }
}
```

### Cost policy

- Each item in the list can resolve to a concrete runtime type.
- A type-aware estimator can take the **maximum eligible branch cost** per item.
- Summing mutually exclusive type-conditioned branches overestimates, which can be acceptable if documented.
- Never underestimate just because the **schema type is an interface** while heavy fields sit inside `... on User`.
- When schemas use custom abstract types, ensure your estimator library understands GraphQL type semantics—otherwise **fail closed** or assume worst case.
- Authorization and field-level privacy checks must still run inside resolvers even when query cost passes.

## 11. Depth and recursion guardrails

Self-referential schemas allow deeply nested queries:

```graphql
type Category {
  id: ID!
  children(first: Int = 10): [Category!]!
}
```

### Why keep a separate depth limit?

- Prevents deep stack recursion and planner traversals.
- Easy to explain and relatively stable to measure.
- Reduces risk of a single query exhausting parser/validator/estimator recursion.
- Rejects absurdly deep nesting outside business use cases.

Define depth rules clearly:

- Does depth start at the **operation root** or the first field?
- Do fragment spreads add artificial depth or count only nested fields?
- How are `__typename`, introspection, and directives counted?
- Are fields skipped/included by variables still counted?
- For subscriptions, how are root fields treated?
- Are depth rules consistent across the cost tool and execution engine?

### Accompanying guardrails

- Max total AST tokens.
- Max selection nodes / field occurrences.
- Max expanded fragment visits.
- Max alias count.
- Max depth by **field nesting**.
- Max pagination per list.
- Max total estimated cost.
- Max response bytes and runtime execution limits.

Even a "safe" parser building a giant AST consumes heavy resources unless bytes and tokens are capped upfront.

## 12. Multi-operation documents, batching, and transport

A GraphQL document can hold **multiple operation definitions**, yet a single GraphQL request normally executes **one operation chosen by `operationName`**. If a document has multiple operations without a valid `operationName`, the GraphQL runtime must error rather than running them all.

```graphql
query Lightweight {
  viewer { id }
}

query Heavy {
  viewer {
    friends(first: 50) {
      friends(first: 50) { id }
    }
  }
}
```

### Scenarios to audit

- If an attacker specifies `operationName: "Heavy"`, the estimator must score **Heavy**, not the first operation in the document.
- If `operationName` is missing or invalid, never score one operation and execute another.
- For GraphQL **HTTP batching** (e.g., a JSON array of operations), score each item and cap the **aggregate batch cost**.
- A client can send many concurrent HTTP requests; per-request budgets alone do not stop parallel DoS.
- If using APQ/persisted queries, verify hashes, operations, and variables before execution.
- Deduplication, caching, and batching are performance optimizations, not replacements for hard quotas.

### Layered admission policy

```text
Per operation: cost <= 200
Per HTTP batch: sum(costs) <= 500
Per principal: cost-token budget / time window
Per tenant: aggregate cost-token budget
Per service: global concurrency + CPU/DB pool quotas
```

Numbers in this example are **not universal recommendations**; derive them from workload measurements, user needs, and actual capacity.

## 13. Introspection, persisted queries, and trusted clients

**Introspection** supports tooling and schema discovery, yet `__schema`/`__type` fields can generate heavy output and cost. Some deployments restrict introspection in production by policy; however, **disabling introspection alone does not stop DoS or injection**.

### Persisted queries

A strong pattern:

- The server maintains an **allowlist of reviewed operation texts/hashes**.
- Clients send only an operation ID/hash plus variables.
- The server resolves the hash to the exact persisted document and version.
- Operation cost can be precomputed, **though runtime multipliers from variables still require validation**.
- Enforce cache invalidation and versioning whenever schemas, resolvers, or cost policies change.
- Auth and field-level permissions still apply per execution.

### APQ is not automatically an allowlist

**Automatic Persisted Queries (APQ)** in some frameworks let clients **register new queries** by sending the full document when a hash is unknown. If any client can register arbitrary queries, APQ saves bandwidth without creating an **allowlist security boundary**. A true allowlist restricts **registration and approval** to server/CI pipelines.

### Caution on hashes

Query hashes identify specific canonical bytes/text; they do not prove the caller has authorization. Never treat a valid `sha256` hash as an authorization token.

## 14. GraphQL input injection does not disappear with complexity limits

Cost guards stop overly expensive queries, while injection boundaries still require protection:

| GraphQL input | Downstream risk | Required defense |
| --- | --- | --- |
| `userId`/`tenantId` | BOLA/IDOR, mass read | Authenticated principal + object ACLs |
| `search` | SQL full-text / query fragments | Parameterized SQL / typed query builders |
| `filter` object | NoSQL operator injection | Allowlisted fields and operators |
| `sort` enum/string | Raw SQL identifier | Map enum → server-owned column |
| `filePath` | Path traversal / command injection | Opaque ID + authorization + safe APIs |
| `url` | SSRF / open redirect | Resource registry / URL/DNS/egress policy |
| `html`/description | Stored XSS | Context-aware output encoding/sanitization |
| `template` | Server-side template injection | Trusted template source + data binding |
| `xml` | XXE / XPath injection | Hardened XML parser + XPath variable binding |
| `instructions`/tool output | Prompt injection | Broker, provenance, tool permissions |

**Two independent checks:** an operation costing `50` may be denied for lacking permissions; an operation costing `500` must be rejected for exceeding budget even when the caller is authorized to read every record.

### Ordering matters

Never execute any resolver before complexity estimation, authorization admission, and variable coercion pass. If your framework uses custom directives, hooks, or validation rules that trigger side effects, audit them separately to guarantee zero pre-execution I/O.

## 15. Designing cost policies tied to the schema, not raw query text

Rather than estimating from raw keywords, bind cost rules to **type + field names**:

```graphql
type Query {
  viewer: User!
  search(first: Int = 10): [Item!]!
}

type User {
  id: ID!
  name: String!
  friends(first: Int = 10): [User!]!
}

type Item {
  id: ID!
  title: String!
}
```

Example application-defined policy:

```json
{
  "Query.viewer": { "base": 2 },
  "Query.search": {
    "base": 8,
    "list": true,
    "arg": "first",
    "default": 10,
    "max": 50
  },
  "User.id": { "base": 1 },
  "User.name": { "base": 1 },
  "User.friends": {
    "base": 3,
    "list": true,
    "arg": "first",
    "default": 10,
    "max": 50
  },
  "Item.id": { "base": 1 },
  "Item.title": { "base": 1 }
}
```

**Policy contract:**

- Every queryable field must have an explicit rule. Unknown rules must **reject before execution**, never default to cost 0.
- List field costs use the upper bound `first`, and **resolvers must enforce max 50**.
- Estimated cost is independent of cache hits/misses; any cache discount requires proven guarantees and telemetry.
- Update the policy whenever adding fields, moving resolvers to remote calls, or changing DB plans/pagination.
- Root queries, mutations, and subscriptions require separate cost models.
- Never let clients pass custom cost weights or raise `max` via GraphQL variables.
- For abstract types, directive-driven selections, and multi-runtime setups, use verified estimator libraries/schema annotations rather than copying a simplified snippet.

### Multi-layer limits

A policy can include `maxCost`, `maxDepth`, `maxSelections`, `maxAliases`, `maxTokens`, and `maxInputBytes`. **Cost is a composite score; structural limits protect the estimator itself.**

## 16. GraphQL.js: preparing the example schema and policy

The following code uses public **GraphQL.js** concepts (`parse`, `validate`, `getOperationAST`, `getNamedType`, `valueFromASTUntyped`). This is an **academic estimator** supporting only concrete object types in a small schema, query operations, fragments on matching concrete types, and `@include`/`@skip` by **summing all branches**. Other cases must fail closed or use a full-featured verified estimator library.

```js
// complexity.js
import {
  buildSchema,
  getNamedType,
  getOperationAST,
  isObjectType,
  Kind,
  parse,
  validate,
  valueFromASTUntyped,
} from "graphql";

export const schema = buildSchema(`
  type Query {
    viewer: User!
    search(first: Int = 10): [Item!]!
  }

  type User {
    id: ID!
    name: String!
    friends(first: Int = 10): [User!]!
  }

  type Item {
    id: ID!
    title: String!
  }

  type Mutation {
    noop: Boolean!
  }
`);

const RULES = Object.freeze({
  "Query.viewer": { base: 2 },
  "Query.search": {
    base: 8, list: true, arg: "first",
    defaultFirst: 10, maxFirst: 50,
  },
  "User.id": { base: 1 },
  "User.name": { base: 1 },
  "User.friends": {
    base: 3, list: true, arg: "first",
    defaultFirst: 10, maxFirst: 50,
  },
  "Item.id": { base: 1 },
  "Item.title": { base: 1 },
});

const LIMITS = Object.freeze({
  maxSourceBytes: 16 * 1024,
  maxTokens: 1000,
  maxDepth: 8,
  maxSelections: 120,
  maxAliases: 24,
  maxCost: 200,
});

export class QueryRejected extends Error {
  constructor(code) {
    super(code);
    this.name = "QueryRejected";
  }
}

function fail(code) {
  throw new QueryRejected(code);
}
```

**Note on template literals:** JavaScript backticks above define a static SDL string literal, unrelated to dynamic SQL or template injection; the schema is a **trusted constant**. Ensure `graphql` imports match your deployed framework version.

### Fail-closed rule

Because this estimator **does not support mutations, subscriptions, or abstract type selections**, it rejects those operations explicitly. Production systems **must never fall back to unguarded execution** when encountering an unsupported construct.

## 17. GraphQL.js: reading page sizes and variables consistently

Before estimating, determine **effective variables**. This snippet reads operation variable defaults and **rejects undeclared or missing variables**. It does not replace full GraphQL variable coercion; production systems should use the framework's validation/coercion APIs.

```js
// Append to complexity.js

function effectiveVariables(operation, supplied) {
  if (supplied === null || typeof supplied !== "object" ||
      Array.isArray(supplied)) {
    fail("INVALID_VARIABLE_MAP");
  }

  const result = Object.create(null);
  const definitions = operation.variableDefinitions ?? [];
  const known = new Set();

  for (const def of definitions) {
    const name = def.variable.name.value;
    known.add(name);

    if (Object.hasOwn(supplied, name)) {
      result[name] = supplied[name];
    } else if (def.defaultValue != null) {
      result[name] = valueFromASTUntyped(def.defaultValue);
    } else {
      // Conservative: reject omitted nullable variables as well.
      fail("VARIABLE_NOT_PROVIDED");
    }
  }

  for (const key of Object.keys(supplied)) {
    if (!known.has(key)) {
      fail("UNKNOWN_VARIABLE");
    }
  }

  return result;
}

function pageMultiplier(node, rule, vars) {
  const argument = node.arguments?.find(
    (arg) => arg.name.value === rule.arg
  );

  let requested = rule.defaultFirst;

  if (argument != null) {
    const valueNode = argument.value;
    if (valueNode.kind === Kind.VARIABLE) {
      const variableName = valueNode.name.value;
      if (!Object.hasOwn(vars, variableName)) {
        fail("VARIABLE_NOT_PROVIDED");
      }
    }
    requested = valueFromASTUntyped(valueNode, vars);
  }

  if (!Number.isSafeInteger(requested) ||
      requested < 1 || requested > rule.maxFirst) {
    fail("PAGE_SIZE_OUT_OF_RANGE");
  }
  return requested;
}
```

### Intentionally rejected cases

- `first: null`, `first: 0`, negative numbers, floats, over-limit values.
- Missing pagination variable without an operation default.
- Extra undeclared variables, preventing caller/estimator mismatches.
- Booleans, strings, or objects passed instead of integers.

### Known limitations

1. Disallowing omitted nullable variables is a **conservative policy**, not a GraphQL specification requirement.
2. If the schema uses a different default argument than `defaultFirst` or a resolver enforces a different max, synchronize them; both are 10 and 50 here.
3. Full GraphQL variable coercion handles input objects, custom scalars, and enums; this snippet illustrates only `Int` pagination in a minimal schema.
4. `valueFromASTUntyped` produces untyped values; production code should use **effective coerced variable values** from GraphQL execution/validation.
5. Non-pagination arguments may still need separate schema and authorization checks.
6. `Number.isSafeInteger` is a JS runtime invariant; never substitute truthiness checks.

**When an estimator cannot determine a multiplier safely, use the upper bound or reject—never use zero or a low default that underestimates cost.**

## 18. GraphQL.js: bounded traversal and fragment handling

Continuing `complexity.js`. This **sums the cost of all selections** (including fields potentially skipped at runtime by `@skip` or `@include`), intentionally overestimating rather than relying on unevaluated directive conditions.

```js
// Append to complexity.js

function addCost(a, b) {
  if (!Number.isSafeInteger(a) ||
      !Number.isSafeInteger(b) ||
      a < 0 || b < 0 ||
      a > LIMITS.maxCost ||
      b > LIMITS.maxCost - a) {
    fail("COMPLEXITY_LIMIT");
  }
  return a + b;
}

function multiplyCost(n, childCost) {
  if (!Number.isSafeInteger(n) || n < 1 ||
      !Number.isSafeInteger(childCost) || childCost < 0 ||
      childCost > Math.floor(LIMITS.maxCost / n)) {
    fail("COMPLEXITY_LIMIT");
  }
  return n * childCost;
}

function estimateSelectionSet(
  set, parentType, fragments, vars, state, depth, stack
) {
  if (!isObjectType(parentType)) {
    fail("UNSUPPORTED_ABSTRACT_OR_NON_OBJECT_TYPE");
  }

  let cost = 0;

  for (const selection of set.selections) {
    state.visited += 1;
    if (state.visited > LIMITS.maxSelections) {
      fail("SELECTION_LIMIT");
    }

    if (selection.kind === Kind.FIELD) {
      const fieldName = selection.name.value;
      const nextDepth = depth + 1;
      if (nextDepth > LIMITS.maxDepth) {
        fail("DEPTH_LIMIT");
      }

      if (selection.alias) {
        state.aliases += 1;
        if (state.aliases > LIMITS.maxAliases) {
          fail("ALIAS_LIMIT");
        }
      }

      if (fieldName === "__typename") {
        if (selection.selectionSet) {
          fail("INVALID_TYPENAME_SELECTION");
        }
        cost = addCost(cost, 1);
        continue;
      }

      const def = parentType.getFields()[fieldName];
      const rule = RULES[parentType.name + "." + fieldName];
      if (def == null || rule == null) {
        fail("NO_COST_RULE");
      }

      let childCost = 0;
      if (selection.selectionSet) {
        const childType = getNamedType(def.type);
        if (!isObjectType(childType)) {
          fail("UNSUPPORTED_CHILD_TYPE");
        }
        childCost = estimateSelectionSet(
          selection.selectionSet, childType,
          fragments, vars, state, nextDepth, stack
        );
      }

      const multiplier = rule.list
        ? pageMultiplier(selection, rule, vars)
        : 1;

      cost = addCost(
        cost,
        addCost(rule.base, multiplyCost(multiplier, childCost))
      );
      continue;
    }

    if (selection.kind === Kind.FRAGMENT_SPREAD) {
      const name = selection.name.value;
      const fragment = fragments.get(name);
      if (fragment == null || stack.has(name)) {
        fail("INVALID_FRAGMENT");
      }

      // Scope intentionally supports only exact concrete types.
      if (fragment.typeCondition.name.value !== parentType.name) {
        fail("UNSUPPORTED_FRAGMENT_TYPE_CONDITION");
      }

      const nextStack = new Set(stack);
      nextStack.add(name);
      cost = addCost(cost, estimateSelectionSet(
        fragment.selectionSet, parentType, fragments,
        vars, state, depth, nextStack
      ));
      continue;
    }

    if (selection.kind === Kind.INLINE_FRAGMENT) {
      if (selection.typeCondition &&
          selection.typeCondition.name.value !== parentType.name) {
        fail("UNSUPPORTED_INLINE_FRAGMENT_TYPE");
      }
      cost = addCost(cost, estimateSelectionSet(
        selection.selectionSet, parentType,
        fragments, vars, state, depth, stack
      ));
      continue;
    }

    fail("UNSUPPORTED_SELECTION");
  }

  return cost;
}
```

### Critical invariants

- Every field occurrence and fragment expansion is counted; repeated aliases are never free.
- `state.visited` caps traversal steps **after fragment expansion**, in addition to parse-time token limits.
- Fragment cycles are rejected; standard GraphQL schema validation also runs beforehand.
- Only fragment type conditions matching concrete `parentType.name` are permitted.
- Interfaces, unions, and conditional abstract branches **reject** rather than undercounting.
- `__typename` costs 1, while introspection fields `__schema` and `__type` lack rules and are rejected under this sample policy.
- `@include`/`@skip` **do not reduce cost** in the estimator (conservative overestimation).
- Duplicate field selections may merge during GraphQL execution; counting each occurrence overestimates safely instead of undercounting.
- `addCost` and `multiplyCost` prevent **integer overflow** and cost overruns via bounded arithmetic.
- A list field may return fewer items at runtime than its multiplier; cost acts as an **upper-bound budget**.
- `state` must be created **fresh per operation**—never share mutable global counters across requests.

**Do not copy this algorithm as a universal estimator for arbitrary GraphQL schemas.** Type conditions, custom directives, custom scalars, `@defer`/`@stream`, schema evolution, and resolver nuances require tailored solutions or verified libraries.

## 19. GraphQL.js: gatekeeping before execution

Only after document parsing, GraphQL validation, and cost estimation pass should the system **consider** admitting execution. The broker/HTTP layer still enforces user/tenant cost budgets, authentication, and other quotas.

```js
// Append to complexity.js

export function estimateQueryCost(
  source, suppliedVariables = {}, operationName = undefined
) {
  if (typeof source !== "string" ||
      Buffer.byteLength(source, "utf8") === 0 ||
      Buffer.byteLength(source, "utf8") > LIMITS.maxSourceBytes) {
    fail("SOURCE_SIZE_LIMIT");
  }

  let document;
  try {
    document = parse(source, {
      maxTokens: LIMITS.maxTokens,
    });
  } catch {
    fail("INVALID_DOCUMENT");
  }

  // Guard AST shape before running CPU-heavy schema validation.
  assertAstShapeBudget(document);
  const validationErrors = validate(schema, document);
  if (validationErrors.length !== 0) {
    fail("GRAPHQL_VALIDATION_FAILED");
  }

  const operation = getOperationAST(document, operationName);
  if (operation == null) {
    fail("MISSING_OR_AMBIGUOUS_OPERATION");
  }
  if (operation.operation !== "query") {
    fail("ONLY_QUERY_SUPPORTED");
  }

  const vars = effectiveVariables(operation, suppliedVariables);

  const fragments = new Map();
  for (const definition of document.definitions) {
    if (definition.kind === Kind.FRAGMENT_DEFINITION) {
      fragments.set(definition.name.value, definition);
    }
  }

  const state = { visited: 0, aliases: 0 };
  const cost = estimateSelectionSet(
    operation.selectionSet,
    schema.getQueryType(),
    fragments,
    vars,
    state,
    0,
    new Set()
  );

  return Object.freeze({
    cost,
    visits: state.visited,
    aliases: state.aliases,
  });
}
```

### Placing it at the right spot in the pipeline

```js
// Orchestration pseudocode: illustrates ordering,
// not a complete server implementation.
const assessed = estimateQueryCost(
  request.query, request.variables, request.operationName
);

await costLimiter.reserve({
  principalId: trustedPrincipal.id,
  tenantId: trustedPrincipal.tenantId,
  units: assessed.cost,
});

await enforceApplicationAuthorization(trustedPrincipal);
const result = await executeGraphqlWithDeadline(request);
```

`costLimiter`, `enforceApplicationAuthorization`, and `executeGraphqlWithDeadline` are **hypothetical interfaces**. Real code must ensure GraphQL execution runs on the **exact document, operation, and variables inspected**, rather than re-parsing a different request afterward.

### Cases intentionally rejected

- Unknown schema fields or invalid GraphQL syntax.
- Multiple operations without a valid `operationName`.
- Mutations and subscriptions (require separate policies).
- Introspection fields without assigned cost rules.
- Fragment type conditions differing from the current concrete object type.
- Abstract child types or fields missing cost rules.
- Out-of-range pagination or invalid/missing variables.
- Cost, depth, selection, or alias count exceeding budget.

### Specific limitations of this example

- No resolver implementation; this code only **estimates the AST**.
- Does not support `@defer`/`@stream` or extension directives altering execution semantics.
- Does not enforce authorization, SQL parameterization, response byte caps, or timeouts on its own.
- Does not implement a real token bucket, distributed concurrency control, or atomic counters.
- Does not guarantee every GraphQL library version exposes identical APIs; pin and test against your exact version.
- **Validation itself consumes CPU**; enforce ingress limits and concurrency guards before parse/validate.

## 20. GraphQL.js: testing cost, aliases, fragments, and variables

After saving the estimator in `complexity.js`, you can write Vitest unit tests. This is an **academic example**, not executed in Step 4.

```js
// complexity.test.js
import { describe, expect, it } from "vitest";
import { estimateQueryCost } from "./complexity.js";

describe("GraphQL complexity limit", () => {
  it("calculates nested list cost", () => {
    const source = `
      query Example {
        viewer {
          friends(first: 5) {
            id
            friends(first: 3) { name }
          }
        }
      }
    `;

    expect(estimateQueryCost(source).cost).toBe(40);
  });

  it("rejects nested fan-out exceeding budget", () => {
    const source = `
      query Expensive {
        viewer {
          friends(first: 50) {
            friends(first: 50) { id }
          }
        }
      }
    `;
    expect(() => estimateQueryCost(source))
      .toThrow("COMPLEXITY_LIMIT");
  });

  it("counts aliases as separate selections", () => {
    const source = `
      query Aliases {
        a: viewer { id }
        b: viewer { id }
        c: viewer { id }
      }
    `;
    expect(estimateQueryCost(source).cost).toBe(9);
  });

  it("counts spread fragments at each use site", () => {
    const source = `
      fragment Basic on User { id }
      query ViaFragment {
        viewer {
          friends(first: 5) { ...Basic }
        }
      }
    `;
    expect(estimateQueryCost(source).cost).toBe(10);
  });

  it("uses supplied variable value instead of default", () => {
    const source = `
      query Paged($n: Int = 5) {
        viewer { friends(first: $n) { id } }
      }
    `;

    expect(estimateQueryCost(source, { n: 12 }).cost)
      .toBe(2 + 3 + 12);
    expect(estimateQueryCost(source, {}).cost)
      .toBe(2 + 3 + 5);
  });

  it.each([0, -1, 51, null, "20", 2.5])(
    "rejects out-of-contract page size: %s",
    (n) => {
      const source = `
        query Paged($n: Int) {
          viewer { friends(first: $n) { id } }
        }
      `;
      expect(() => estimateQueryCost(source, { n }))
        .toThrow();
    }
  );

  it("does not score the first operation and run another", () => {
    const source = `
      query Cheap { viewer { id } }
      query Selected { viewer { friends(first: 3) { id } } }
    `;

    expect(() => estimateQueryCost(source))
      .toThrow("MISSING_OR_AMBIGUOUS_OPERATION");
    expect(
      estimateQueryCost(source, {}, "Selected").cost
    ).toBe(8);
  });

  it("rejects introspection without a policy rule", () => {
    const source = `
      query SchemaInfo {
        __schema { queryType { name } }
      }
    `;
    expect(() => estimateQueryCost(source))
      .toThrow("NO_COST_RULE");
  });

  it("rejects valid mutation because policy allows queries only", () => {
    const source = "mutation { noop }";
    expect(() => estimateQueryCost(source))
      .toThrow("ONLY_QUERY_SUPPORTED");
  });
});
```

### Checking test oracles

- Nested `first` `5` and `3`: `2 + (3 + 5 × (1 + 3 + 3 × 1)) = 40`.
- 3 aliases: `3 × (2+1) = 9`.
- `Basic` fragment over 5 users: `2 + (3 + 5 × 1) = 10`.
- Variable `n=12`: `2 + 3 + 12 = 17`.
- Missing `operationName` with two operations: rejected.
- Introspection: GraphQL schema validation accepts introspection, yet **the cost policy has no rule**, so it rejects.
- Mutation example uses the valid `noop` field in the demo schema, confirming the **operation-type policy** rejects prior to execution with `ONLY_QUERY_SUPPORTED`, distinct from a GraphQL syntax/validation error.

**Never treat these tests as proof that every schema/operation is protected.** They test only the small estimator, not resolver integrations or real workload budgets.

## 21. Checking output size and response serialization

Even a low-cost query can return massive text if field lengths are unbounded. Example:

```graphql
query BigText {
  viewer {
    name
  }
}
```

If `name` returns a multi-megabyte string due to a bug or legacy data, a field cost of 1 fails to capture network bytes or serialization cost. Therefore:

- Bound field data sizes in business/schema contracts.
- Paginate or truncate long-form content per contract.
- Enforce response byte budgets before/during serialization where supported.
- Cap `errors[].message` and GraphQL `extensions`; never echo raw SQL, stack traces, or secrets.
- When partial bytes have already been flushed, address **cancellation and error semantics** per transport.
- For file exports, use dedicated job workflows with quotas rather than "returning all bytes from a GraphQL query" in memory.
- If using compression, cap both compressed and uncompressed bytes; small gzip size does not mean cheap work.

### Error envelopes are also output sinks

```json
{
  "errors": [
    {
      "message": "GraphQL operation exceeds the permitted cost.",
      "extensions": {
        "code": "QUERY_COMPLEXITY_LIMIT"
      }
    }
  ]
}
```

Never leak raw query text or PII-bearing variables in public errors or logs. HTTP statuses and GraphQL error shapes depend on server implementation and protocol contract; keep **internal reason codes** stable and avoid revealing sensitive field names.

## 22. Rate limiting by estimated cost, not just request count

An HTTP request with cost 180 and one with cost 3 consume vastly different resources. Hence **pure request-count rate limiters fail to protect against costly operations**.

### Cost-token bucket (conceptual)

```text
Principal budget: 4000 cost units / minute
Tenant budget:    20000 cost units / minute
Global capacity:  concurrent execution slots

Request:
  estimatedCost = 150
  authenticate principal and tenant
  reserve 150 units atomically
  if budget insufficient -> reject before resolver
  else execute within deadline and per-resource limits
```

### Operational considerations

1. Key rate budgets by **principal and tenant**, not IP alone (NAT/shared proxies distort IP limits).
2. Enforce **global concurrency/backpressure** so thousands of cheap concurrent requests cannot overwhelm the service.
3. Distributed limiters need atomic reservations or anti-overspend safeguards to avoid races across replicas.
4. A low-cost query can still stall on backend faults or cache misses; keep timeouts and DB quotas.
5. Role/plan-based dynamic quotas are fine, provided **roles come from trusted auth**, never GraphQL variables.
6. Define how reserved cost behaves on failures/cancellations; never refund recklessly in a way that lets attackers spam free heavy queries.
7. If reconciling actual cost post-execution, never let clients report `actualCost`.
8. Never treat query hashes as principal identities.
9. Keep separate quotas for introspection, tracing, or exports where exposed.
10. Use circuit breakers and retry policies for downstream dependencies.

**Per-request caps + per-tenant cost rates + concurrency quotas + timeouts** reinforce each other; none replaces the rest.

## 23. Resolver execution: DataLoader and the N+1 query problem

Nested GraphQL fields can trigger N+1 database calls:

```graphql
query Orders {
  orders(first: 50) {
    id
    customer { name }
  }
}
```

If the `customer` resolver queries the DB per order, one request fires dozens of queries. **DataLoader batching** coalesces loads per execution tick and caches within a request, yet:

- Never cache across tenants unless keys carry explicit authorization scopes.
- Never rely on cache hits as an absolute guarantee to lower cost upper bounds.
- Batched DB calls can still return massive rows/bytes.
- Complex filters, joins, and sorts still produce expensive query plans.
- Resolvers calling downstream HTTP services still need timeouts, retry budgets, and circuit breakers.
- Resolver code must still use parameterized SQL/typed NoSQL predicates; cost limits do not fix injection.
- Nested list caps must be enforced inside resolvers, not only in the estimator.
- DB accounts should be least-privileged with statement, lock, and query timeouts.
- Request contexts should propagate deadlines and cancellation downstream where supported.

### Request-scoped DataLoader example (pseudocode)

```js
function makeRequestLoaders({ db, trustedTenantId }) {
  return {
    userById: new DataLoader(async (ids) => {
      // Query with typed IDs and tenant scope.
      // Return results in the exact key order expected by DataLoader.
      return batchFetchUsers(db, trustedTenantId, ids);
    }),
  };
}
```

`DataLoader` and `batchFetchUsers` are **illustrative dependencies/helpers**; this snippet is not standalone runnable code. The core takeaway is **instantiating fresh loaders per request** while enforcing tenant scope inside every query.

### Measuring actual cost

Track resolver invocation counts, DB query counts/durations, remote call counts/durations, and response bytes. If estimated cost is 20 while actual DB calls hit 500, that signals **policy drift or an N+1 bug** to fix—never simply raise `maxCost` to mask it.

## 24. Protecting the parser and schema validator before scoring cost

In section 19, after `parse` returns the AST, the app calls `validate(schema, document)`. Validation itself can consume heavy CPU/memory if a document holds excessive selections. Therefore add a **pre-validation structural guard** that avoids type/fragment resolution and simply caps AST shape prior to GraphQL schema validation.

```js
// Append to complexity.js.
// Function declarations are hoisted so estimateQueryCost()
// above can invoke this helper.
function assertAstShapeBudget(document) {
  let selectionCount = 0;
  let aliasCount = 0;

  for (const definition of document.definitions) {
    if (!definition.selectionSet) {
      continue;
    }

    const pending = [{
      set: definition.selectionSet,
      depth: 0,
    }];

    while (pending.length !== 0) {
      const { set, depth } = pending.pop();

      for (const selection of set.selections) {
        selectionCount++;
        if (selectionCount > LIMITS.maxSelections) {
          fail("AST_SELECTION_LIMIT");
        }

        if (selection.kind === Kind.FIELD) {
          const fieldDepth = depth + 1;
          if (fieldDepth > LIMITS.maxDepth) {
            fail("AST_DEPTH_LIMIT");
          }

          if (selection.alias) {
            aliasCount++;
            if (aliasCount > LIMITS.maxAliases) {
              fail("AST_ALIAS_LIMIT");
            }
          }

          if (selection.selectionSet) {
            pending.push({
              set: selection.selectionSet,
              depth: fieldDepth,
            });
          }
          continue;
        }

        if (selection.kind === Kind.INLINE_FRAGMENT) {
          // Fragment wrappers do not add field depth themselves.
          pending.push({
            set: selection.selectionSet,
            depth,
          });
          continue;
        }

        if (selection.kind === Kind.FRAGMENT_SPREAD) {
          // Count the spread at preflight only. Expanded visits
          // are bounded by the post-validation estimator.
          continue;
        }

        fail("UNSUPPORTED_AST_SELECTION");
      }
    }
  }
}
```

### What this guard protects

- Caps total **selection occurrences** across the entire parsed document, including unused fragments and operations.
- Caps direct nesting depth in selection sets prior to schema validation.
- Caps alias occurrences.
- Uses **iterative traversal** so the guard itself cannot blow the call stack.
- Runs zero resolvers, network calls, or DB queries.
- Post-validation estimation still enforces **fragment expansion** guards separately.

### What remains unprotected

- The parser still runs before producing the AST; enforce `maxSourceBytes` and `maxTokens` prior to/during `parse`.
- This guard does not deeply inspect **argument values**, nested input literals, or directive complexity; token budgets cap total size but do not replace CPU/memory limits.
- Fragment spreads are not expanded during preflight; post-validation estimation handles expansion costs.
- Very large GraphQL schemas still incur validation cost; enforce concurrency and admission quotas.
- Custom validation rules performing network/DB I/O represent a **design flaw to remove**, not something an estimator prevents.
- If GraphQL.js/framework versions change parser options, verify exact APIs before deploying.

**Preflight AST guards + schema validation + cost estimation** protect three distinct layers; never keep only the last one.

## 25. Mutations and side-effect workloads need separate policies

Mutations carry different costs and impacts from read queries:

```graphql
type Mutation {
  createOrders(input: [CreateOrderInput!]!): [Order!]!
  sendNotifications(userIds: [ID!]!): NotificationReceipt!
}
```

A mutation accepting a 1,000-item input list can trigger 1,000 DB writes or outbound messages even when returning a single scalar field.

### Mutation cost models need

- Caps on **input list lengths** and nested input object sizes.
- Weights reflecting write types, DB statements/rows, external calls, and downstream jobs.
- Clear distinction between atomic transactions and partial-success semantics.
- Permission and approval checks before any write executes.
- Limits on **retries and idempotency** to prevent duplicate writes.
- Separation of high-impact actions from generic query budgets (requiring queues, background jobs, or approvals).
- Awareness that multiple root mutation fields run **sequentially** in GraphQL, yet total side effects and costs still accumulate.
- **Batch-level admission** when HTTP batching submits multiple mutations.
- Per-record field permissions and authorization even after mutation cost passes.

### Why sections 16–19 reject mutations

The demo schema covers only read `Query` fields. Accepting mutations without dedicated rules would let the estimator misprice side effects. Production systems must implement dedicated mutation cost paths or **disallow mutations** on read-only endpoints.

## 26. Subscriptions and WebSockets: do not score only initial setup

A subscription holds an open connection and emits streams of events:

```graphql
type Subscription {
  messageAdded(roomId: ID!): Message!
}
```

Cheap registration **does not mean** cheap lifetime execution. Account for:

| Cost | Control |
| --- | --- |
| Connection setup/auth | Connection limits, authentication |
| Subscription count | Per-principal / per-tenant quotas |
| Event fan-out | Max recipients/events per interval |
| Per-event resolver | Bounded execution cost and deadlines |
| Payload size | Output bytes/event and stream quotas |
| Backpressure | Bounded buffers, slow-consumer disconnects |
| Connection lifecycle | Idle timeouts, heartbeats, expiry/re-auth |
| Authorization changes | Invalidate subscriptions when access is revoked |
| Retry/reconnect | Rate limits and replay budgets |
| Storage/queues | Lag, retention, and dead-letter policies |

A client can open duplicate subscriptions on one WebSocket or across many connections. **Per-operation query complexity** does not replace **connection/subscription lifecycle budgets**.

### Live queries and GraphQL over SSE

For live queries or incremental transports, bound re-execution frequency, emitted events, and buffered memory rather than estimating only a single initial read.

## 27. `@defer`, `@stream`, and incremental response delivery

Frameworks supporting **incremental delivery** via `@defer` or `@stream` alter **when and how responses arrive**, not **total backend work**.

### Required policies

1. Calculate **total eventual cost**, not only the initial chunk.
2. Cap `initialCount`, total streamed items, and concurrent patches.
3. Enforce max duration, patch count, and cumulative response bytes.
4. Charge deferred fragments when evaluated; arriving later does not make them free.
5. Propagate cancellation to pending resolvers/jobs on client disconnect where supported.
6. Audit response caching, memory buffers, and transport backpressure.
7. Verify introspection and cost libraries understand directive semantics.
8. If your estimator does not support incremental directives, **fail closed** on that endpoint or adopt a verified library.

**The GraphQL.js example in sections 16–19 does not support incremental delivery policies.** Never enable `@defer`/`@stream` while leaving an unaware cost guard in place.

## 28. GraphQL federation and multiple subgraphs

In GraphQL federation or schema stitching, a gateway fans a single operation out across multiple subgraphs. Gateway complexity does not equal total downstream resource cost.

### Specific risks

- One gateway field may require calls to several subgraphs to resolve representations.
- Cross-network N+1 during entity resolution.
- Query planners generating many fetch groups.
- Inconsistent field cost metadata across teams.
- A subgraph returning a list larger than the gateway's bound.
- Gateway errors/retries causing duplicate downstream calls.
- Gateway caching skewing latencies, complicating static weights.
- Clients seeing one HTTP request that spawns dozens of downstream RPCs.

### Hierarchical budget design

```text
Client operation
  -> gateway AST cost / tenant admission
  -> query plan cost budget
  -> subgraph A: its own depth + DB/CPU quotas
  -> subgraph B: its own request/timeout quotas
  -> gateway aggregate timeout and output byte limit
```

Never **rely on gateway cost in place of subgraph local limits**. Subgraphs may be called by other services or clients directly. Each resource-owning service needs its own authorization, validation, and execution budgets.

### Managing cost metadata

When schema annotations encode field weights, version them alongside the schema and review whenever resolver implementations change. Gateways must never accept client-supplied `"cost: 0"` metadata.

## 29. Resource budgets: database, process, HTTP, and caching

Complexity estimators provide admission control; once execution begins, **hard runtime controls** remain essential.

| Resource | Example control |
| --- | --- |
| HTTP request | Body/header sizes, read timeouts |
| GraphQL parser | Max source bytes/tokens/AST nodes |
| Cost analyzer | Depth/alias/fragment expansion/compute budgets |
| Query execution | Deadlines/cancellation, concurrency |
| Database | Statement timeouts, connection pool caps, row limits |
| NoSQL | `maxTimeMS` or driver-specific limits, bounded pipelines |
| External services | Request timeouts, retry budgets, circuit breakers |
| Cache | Key size, TTL, stampede protection, per-tenant scope |
| Memory | Worker limits, response sizes, pagination |
| CPU | Process/container CPU quotas, bounded algorithms |
| Logging | Log bytes and label cardinality caps |
| Queues | Job concurrency, retry, and backlog quotas |

### Key points to remember

- **HTTP gateway timeouts do not guarantee** a DB query or background task stopped.
- GraphQL.js context cancellation depends on server frameworks; forward deadlines to downstream APIs and DB drivers where supported.
- Dropping a connection does not automatically roll back mutation side effects.
- Parameterized ORM queries can still trigger expensive scans/joins.
- DataLoader curbs N+1 but does not replace query cost limits.
- Query-plan caches speed execution without enforcing authorization.
- Queries rejected for cost must trigger zero resolver calls beforehand.

## 30. Multi-tenancy and resource fairness

One tenant may run legitimate heavy analytics while another needs fast interactive lookups. Sharing databases and worker pools without isolation enables **noisy-neighbor DoS**.

### Quota design

1. Authenticate principal and tenant **before charging per-tenant budgets**.
2. Per-principal limits stop single users from flooding operations.
3. Per-tenant aggregate limits stop many users inside one tenant from saturating capacity.
4. Global concurrency limits protect the app and DB under all conditions.
5. Separate budgets for queries, mutations, subscriptions, and exports.
6. Define fairness/priority lanes for critical or system traffic.
7. Route low-priority heavy jobs to queues with isolated worker pools.
8. Never let GraphQL variables choose the limiter's `tenantId`.
9. Even high-quota admins need **hard per-operation caps** and timeouts.
10. Monitor per-tenant saturation with **cardinality controls** to avoid leaking IDs or DoSing metric backends.
11. Avoid granting unlimited quotas to internal services just because they sit on a private network.
12. Across multiple gateway replicas, use distributed coordination to prevent double-spending cost tokens.

### Case

A `search(first:50)` query costs 58; 100 concurrent requests total 5,800 estimated cost. Checking only `cost <= 200` per request lets all 100 pass. **Concurrency admission** and tenant/global budgets handle the aggregate load.

## 31. Calibrating field weights from telemetry instead of guessing

Static weights like `User.id=1` and `search=8` are starting points. Validate them against **actual resource measurements**.

### Signals to measure

| Signal | Explanation |
| --- | --- |
| Estimated cost | Pre-execution score |
| Resolver calls | Executions per field |
| DB statements | Actual queries issued |
| DB execution time | Database latency, not only client time |
| Returned rows/items | Actual cardinality vs upper bound |
| External HTTP calls | Fan-out and retries |
| Serialized response bytes | Memory/network footprint |
| CPU time | Actual compute estimate |
| Peak heap/memory | Outliers |
| End-to-end latency | p50/p95/p99 |
| Timeouts/cancellations | Resource limit hits |
| Query fingerprint | Operation grouping without leaking raw values |
| Tenant/role tier | Fairness analysis without exposing identities |

### Tuning workflow

1. Collect metrics from **legitimate** traffic and worst-case test fixtures.
2. Group by **operation shape/fingerprint**, never raw PII-bearing variables.
3. Flag operations with abnormal **actual cost / estimated cost** ratios.
4. Audit resolver implementations for N+1s, missing pagination, cache misses, or slow joins.
5. Fix code and DB indexes before simply raising allowed cost.
6. Update field weights/policy versions and run regression suites.
7. Track false rejections hitting legitimate users.
8. Run load/soak tests in staging using realistic quotas and concurrency models.
9. On schema changes, mark new fields **review-required** rather than defaulting to cost 0.
10. Keep **hard upper bounds** even when average telemetry looks low.

### Do not equate cost units with milliseconds

A query costing 100 may finish quickly on cache hits and stall under DB contention. Weight tuning is **capacity/risk calibration**, not a strict linear conversion to milliseconds.

## 32. Observability for complexity limits

A "too complex" error is useful only when telemetry reveals what was blocked and whether legitimate users are affected.

### Recommended metrics

| Metric | Meaning |
| --- | --- |
| `graphql_operations_received_total` | Volume by operation type |
| `graphql_parse_rejected_total` | Source/token/AST errors |
| `graphql_validation_rejected_total` | Schema/variable errors |
| `graphql_complexity_rejected_total` | Cost/depth/alias/selection rejections |
| `graphql_estimated_cost` histogram | Distribution of predicted costs |
| `graphql_actual_resolver_calls` | Real work post-admission |
| `graphql_db_query_count` | N+1 / fan-out indicator |
| `graphql_response_bytes` | Output sizes |
| `graphql_operation_duration_seconds` | p50/p95/p99 latency |
| `graphql_timeout_total` | Deadline/rate/resource violations |
| `graphql_rate_budget_rejected_total` | Principal/tenant/global admission rejections |
| `graphql_subscription_count` | Long-lived subscriptions |
| `graphql_batch_operation_count` | Operations per transport request |
| `graphql_policy_version` metadata | Drift/rollback tracking |

### Minimal structured log

```json
{
  "event": "graphql_query_rejected",
  "requestId": "req_demo_07",
  "operationName": "NestedFriends",
  "operationType": "query",
  "reasonCode": "COMPLEXITY_LIMIT",
  "estimatedCost": 260,
  "allowedCost": 200,
  "queryFingerprint": "sha256:synthetic-example",
  "policyVersion": "graphql-complexity-v3",
  "durationMs": 2
}
```

These are **synthetic values**, not output captured from running code. Never log raw GraphQL variables, auth tokens, PII, or secret-bearing query texts. Compute query fingerprints over a deterministic canonical representation, and **never treat fingerprints as access tokens**.

### Alert triggers

- Sudden jump in cost rejections after a schema release.
- Resolver calls or DB statements climbing per cost unit.
- Rising timeouts/slow operations despite low estimated costs.
- Out-of-policy introspection or batched operations appearing.
- Burst of operations hovering just below the cost cap.
- Rising legitimate rejections in a tenant tier.
- Response bytes exceeding budgets despite low operation costs.
- Cost analyzer failing on unsupported fields/types after schema updates.

**A cost rejection alone does not prove malicious intent.** Correlate user workflows, request rates, auth context, and performance metrics.

## 33. Security regression tests for complexity guards

Suites must cover both **positive paths** and **negative paths**:

| Fixture | Expected result |
| --- | --- |
| Small authorized query | PASS cost, execution permitted |
| Large nested list fan-out | Rejected before resolvers run |
| Many aliases | Alias/cost guard rejects |
| Repeated fragment spreads | Expanded cost accumulates |
| Fragment cycle | GraphQL validation rejects |
| Unknown field | GraphQL validation rejects |
| Missing `operationName` with multi-ops | Rejected |
| `operationName` selects heavy op | Heavy op scored, not cheap op |
| Giant source document | Byte/token limit rejects |
| Deep fields | Depth preflight rejects |
| Many root fields | Selection/cost limit rejects |
| Over-limit `first` | Argument policy rejects |
| `first` is null/float/string | Type/range check rejects |
| Variable default vs supplied value | Cost uses effective value |
| Giant mutation input list | Separate mutation policy rejects |
| Unsupported `@defer`/`@stream` | Fails closed |
| Unsupported abstract type branch | Rejected / no silent execution |
| Unsupported introspection | Policy rejects |
| HTTP batch of many queries | Aggregate batch budget rejects |
| Many concurrent cheap queries | Principal/global admission limit acts |
| Cross-tenant field | Authz denies despite cost PASS |
| SQL/NoSQL filter injection | Query builder binds / typed predicates |
| Slow resolver / DB timeout | Deadline/cancellation enforced |
| Giant text/response field | Output byte limit enforced |
| Query cache hit/miss | Cost policy never relies on lucky cache hits |
| Repeated subscription events | Stream/connection budgets enforce |
| Estimator throws / unsupported type | Zero execution fallback |

### Mandatory oracles

A test asserting only `throws QueryRejected` can pass due to invalid syntax, **proving nothing about the cost guard**. Assert the **exact `reasonCode`** matching the intended check. For pre-execution rejections, use fake resolvers or spies to assert **`resolverInvocations === 0`**.

### Unit vs integration differences

- Unit estimator tests verify math, AST traversal, and code paths.
- HTTP integration tests verify the guard runs **before GraphQL execution**.
- Database integration tests verify SQL/NoSQL binding and resource caps.
- Staging load tests verify concurrency, p95/p99, pool saturation, and cancellation.
- Security tests verify auth/tenant boundaries and zero unauthorized side effects.

**Never run heavy stress tests against production or unauthorized shared environments.**

## 34. Benchmarking cost without causing self-DoS

### Testing approach

1. Pick representative query shapes and synthetic test tenants.
2. Prepare a test environment with synthetic DB snapshots and stubbed queues/remotes.
3. Enforce **hard stops**: time, concurrency, operations, memory, and cost budgets.
4. Run one operation at a time to establish baselines.
5. Scale aliases, list bounds, and concurrency smoothly—**never generate unbounded payloads**.
6. Capture estimated cost, resolver calls, DB time, bytes, and memory.
7. Inspect outliers for N+1 queries, cartesian joins, missing indexes, or cache issues.
8. Tune weights/limits, then re-run positive workflows and negative fixtures.
9. Stop near quotas rather than pushing nodes to OOM.
10. Keep all test traffic isolated from production databases and external services.

### Comparing synthetic operations

| Shape | Estimated | Resolver calls observed | Notes |
| --- | ---: | ---: | --- |
| Viewer ID | 3 | 2 | Lightweight |
| 5 friends with ID | 10 | 7 | Acceptable |
| Nested friends 5×3 | 40 | 20 | Growing cost |
| Nested friends 50×50 | >200 | 0 (rejected) | Blocked pre-execution |

Observed resolver counts are **illustrative only**, varying by implementation and data; they are not fixed constants of the GraphQL spec.

### Align benchmarks and budgets

If benchmarks show an essential legitimate operation costs 220, do not blindly raise the system-wide limit from 200 to 500. Consider a **trusted persisted operation** with its own budget/authz, tighter pagination, or an async export job.

## 35. Example resolver: enforcing pagination and parameterization in practice

The estimator in sections 16–19 uses `first` only to **predict** record counts. Resolvers must enforce the **same upper bound** and authorization—otherwise the cost model's assumptions break.

```js
// Illustrative resolver for Query.search in GraphQL.js.
// ctx.db is a trusted DB adapter; ctx.tenantId comes
// from a verified authentication context.
export const resolvers = {
  Query: {
    search: async (_parent, args, ctx) => {
      if (!ctx?.authenticated || !ctx?.tenantId) {
        throw new Error("UNAUTHENTICATED");
      }

      if (args.first === null) {
        throw new Error("INVALID_PAGE_SIZE");
      }
      const first = args.first ?? 10;
      if (!Number.isSafeInteger(first) ||
          first < 1 || first > 50) {
        throw new Error("INVALID_PAGE_SIZE");
      }

      const result = await ctx.db.query(
        "SELECT id, title FROM items " +
        "WHERE tenant_id = $1 " +
        "ORDER BY created_at DESC LIMIT $2",
        [ctx.tenantId, first]
      );

      return result.rows;
    },
  },
};
```

### Example limitations

- `resolvers` follows standard GraphQL resolver-map shape; exact registration hooks vary by framework.
- This is only a **read-only search**; `Query.viewer` and `User.friends` implementations are omitted.
- `ctx.tenantId` must be trusted auth state; checking `ctx?.tenantId` alone does not authenticate a tenant.
- Never let users supply raw SQL `WHERE`/`ORDER BY` clauses.
- `LIMIT $2` assumes PostgreSQL parameter syntax; placeholder syntax and limit semantics vary across DBs.
- Large tables still require indexes, query timeouts, stable pagination, and row/byte caps.
- `first = args.first ?? 10` treats `null` like missing, so `args.first === null` is checked explicitly first; align this with the estimator.
- A resolver may return fewer items than `first`, never more than the policy cap.
- Checking once here does not remove the need for resource bounds in nested resolvers, DBs, and serialization.

### Policy synchronization matters

If the estimator rejects `first = null` while a resolver defaults it to 10, the system stays safe if the guard always runs first, yet **semantics diverge**. In production, unify schema defaults, variable coercion, estimator, and resolvers, and test absent, null, zero, and over-limit cases.

## 36. Case study: social network API hit by nested-list fan-out

### Context

A GraphQL API returns user profiles and friend lists. Originally tuned for simple UI views, the schema allows `friends` to recurse back to `User`:

```graphql
type Query {
  viewer: User!
}
type User {
  id: ID!
  friends(first: Int = 10): [User!]!
}
```

A valid UI query fetches 5 friends' IDs. Nesting `friends` three levels deep with `first: 50` creates massive potential fan-out. When each item resolver runs its own DB lookup, latency spikes and pools saturate with zero SQL injection or malformed syntax.

### Threat model

- Attacker holds valid minimal GraphQL access.
- Attacker controls selection sets, aliases, list sizes, and variables.
- Endpoint shares worker and DB pools across tenants.
- One heavy request or concurrent bursts degrade availability.
- Expensive queries need not violate authorization to cause DoS.

### Control plan

```mermaid
flowchart TD
  A["GraphQL request"] --> B["Bound bytes + tokens + AST shape"]
  B --> C["GraphQL schema/variables validation"]
  C --> D["Cost model: field weights + fan-out"]
  D --> E{"Cost <= operation cap?"}
  E -->|"No"| R["Reject, no resolvers invoked"]
  E -->|"Yes"| F["Per-user/tenant cost tokens + global slots"]
  F --> G["Execute: bounded list + DataLoader"]
  G --> H["DB timeout + row/connection budgets"]
  H --> I["Bounded JSON response"]
  I --> J["Estimated vs actual telemetry"]
```

### Illustrative policy

| Protection | Illustrative cap |
| --- | --- |
| Raw GraphQL document | Max 16 KiB |
| Parse tokens | Max 1,000 |
| AST field nesting | Max depth 8 |
| AST selection visits | Max 120 |
| Aliases | Max 24 |
| Pagination | `1 <= first <= 50` |
| Estimated cost | Max 200 |
| User/tenant cost | Token budget per time window |
| DB query | Statement timeout and pool cap |
| Response | Max bytes/chars per endpoint |

Illustrative figures must be calibrated from measurements on the actual service.

### Two non-negotiable tests

1. **Negative:** nested `friends(first:50)` is rejected by the estimator **before resolvers or DB calls run**, recording `COMPLEXITY_LIMIT`.
2. **Positive:** valid UI query `friends(first:5) { id }` runs and returns authorized results—never block everything just to turn security tests green.

Post-deployment, track latency, DB statement counts, and false rejections. If legitimate users need deep analytics, route them to **background exports/aggregations** with separate budgets rather than permitting unbounded nested GraphQL reads.

## 37. Incident response for suspected GraphQL complexity DoS

### Symptoms

- Rising p95/p99 latency on the GraphQL endpoint.
- DB pool wait spikes or connection exhaustion.
- Burst of queries with aliases, nested `friends`/`search`, and max pagination.
- High CPU/heap during parse/validate or response serialization.
- Clients firing concurrent cheap queries past global budgets.
- Resolver/DB call counts climbing relative to HTTP request counts.
- Rate-limiter logs missing query cost.

### Safe triage

1. Identify route, operation names/fingerprints, account/tenant tiers, and time window.
2. Compare estimated cost against actual work, not just request counts.
3. Verify the **cost guard is actually invoked before execution**.
4. Check for mutation, subscription, or HTTP batching bypasses.
5. Pinpoint the driver: nested lists, aliases, N+1, missing pagination, slow DB, retries, or giant payloads.
6. For containment, lower concurrency, tighten hard page caps, or block verified offending operations via operational runbooks.
7. Never log/share raw variables containing secrets or PII for debugging.
8. Never replay the exact high-load query against production to reproduce.
9. Reproduce with synthetic fixtures in staging/test tenants using low caps and hard budgets.
10. Fix root cause, add regression tests, canary roll out, and monitor false rejections.

### Caution on conclusions

A rejected `cost > cap` query is a **policy violation**, not proof of malicious DoS intent. A `cost 20` query running slowly may reflect an N+1 bug or DB outage rather than a complexity attack. Separate root causes from observed evidence in reports.

## 38. Common anti-patterns

| Anti-pattern | Why it is insufficient | Replacement |
| --- | --- | --- |
| Setting only max depth | Misses aliases and nested list breadth | Depth + weighted cost + quotas |
| Capping only HTTP bytes | Short queries can cause huge fan-out | List multipliers + resolver caps |
| Counting unique AST field names | Misses aliased variations | Count all field occurrences/executions |
| Scoring a fragment definition once | Spreads multiply across sites | Expand/score per use site |
| Ignoring inline fragments | Heavy fields hide on abstract branches | Type-aware conservative cost |
| Trusting client `first` without resolver enforcement | Resolver may return more than max | Enforce page caps at both layers |
| Ignoring `operationName` | May score wrong operation | Select exact operation |
| Scoring only one item in a batch | Total batch exceeds capacity | Sum costs + batch cap |
| Treating cache hits as free | Cache misses trigger heavy load | Conservative weights + runtime limits |
| Equating APQ with an allowlist | Clients can register arbitrary queries | Trusted registration / allowlist |
| Assuming disabling introspection suffices | Normal fields still fan out | Cost/depth/alias limits |
| Treating complexity PASS as ACL | Cross-tenant leaks still happen | Resolver auth + field privacy |
| Treating cost scores as SQL binding | Low-cost queries can still SQLi | Parameters / typed builders |
| Assigning unknown fields cost 0 | New resolvers bypass guards | Fail closed until cost assigned |
| Leaving the parser unbounded | DoS happens before the estimator | Byte/token/AST guards |
| Disabling runtime deadlines due to cost guards | Actual cost can exceed estimates | DB/time/CPU/byte limits |
| Rate limiting by IP alone | NAT/shared IPs, tenant fan-out | Principal/tenant/global budgets |
| Omitting concurrent operation caps | Many cheap requests still DoS | Global slots / backpressure |
| Sharing DataLoader caches across tenants | Data leakage | Request-scoped loaders + auth |
| Applying read query costs to mutations | Thousands of writes per mutation | Mutation-specific budgets |
| Scoring only subscription setup | Infinite event streams | Connection/event/byte quotas |
| Treating `@defer` as free | Total work still runs | Full eventual cost + patch limits |
| Scoring federation only at the gateway | Subgraphs still overload | Local subgraph budgets |
| Logging raw queries/variables | PII/secret exposure | Fingerprints / reason codes |
| Skipping guard when tool/framework lacks support | Total guard bypass | Fail closed |
| Testing only generic `throws` | Syntax errors pass without testing cost | Exact reason code + zero resolver calls |
| Raising limits on every false reject | Hides N+1s and slow queries | Calibrate and fix code first |
| Leaving parser/policy versions unpinned | Policy drift and weak audits | Versioned rules + regressions |
| Load testing production | Self-inflicted DoS | Isolated benchmarks + quotas |

**Never assign severity from a keyword alone** like `friends` or `alias`. Inspect cost paths, runtime controls, reachability, and actual impact.

## 39. CI/CD and safe rollout for complexity policies

### Checks on schema/resolver changes

- Do new fields have cost rules, list bounds, and authorization?
- Did an existing field switch from in-memory lookup to a DB or network call?
- Did pagination defaults/maxes change in SDL, validators, or resolvers?
- Did estimator support for fragments or abstract types change?
- Were introspection or incremental directives enabled without cost-engine support?
- Do new mutation input lists or subscription streams carry budgets?
- Are client persisted operation hashes and schema versions updated?
- Do tests assert `reject before execution` and positive paths?
- Did DB query plans change, increasing row scans or latency?
- Do backend consumers keep response byte ceilings and timeouts?

### Rollout phases

1. **Observe:** run the estimator in shadow mode, logging aggregate costs to measure false rejections.
2. **Warn:** flag operations approaching budget and guide teams on pagination.
3. **Enforce:** block over-budget operations while keeping rate and concurrency budgets active.
4. **Canary:** monitor latency, errors, cost distributions, and user journeys per policy version.
5. **Tune:** calibrate weights from actual work without weakening security boundaries arbitrarily.
6. **Maintain:** run scheduled cost corpora/benchmarks after dependency upgrades and incident fixes.

### Shadow mode is not defense

During observation, expensive queries **still execute**; keep baseline runtime quotas active. Never mark "complexity protected" just because a shadow estimator emits metrics.

### Tests on policy changes

Pin schema version, estimator/cost-rules version, query fixtures, effective variables, expected reason codes, resolver/DB test doubles, and benchmark thresholds. High-cost exceptions require an owner, expiry, approval, and a **dedicated budget**—never loosen global caps arbitrarily.

## 40. GraphQL complexity limit implementation checklist

1. Are raw GraphQL document bytes capped before parsing?
2. Are JSON request bodies, variable sizes/nesting, and decompression budgets capped?
3. Does the GraphQL parser enforce token budgets and bounded error handling?
4. Is there an AST preflight guard before CPU-intensive schema validation?
5. Does the AST guard cap depth, selections, and aliases?
6. Does the estimator use schema-aware AST traversal instead of regexes?
7. Does GraphQL document schema validation run before execution?
8. Is the **exact `operationName`** selected rather than defaulting to the first operation?
9. Are multi-operation documents without an unambiguous selection rejected?
10. Do HTTP batches enforce aggregate cost and operation-count budgets?
11. Are aliases counted per field occurrence/execution semantics?
12. Are fragment spreads scored at every usage site, not just per definition?
13. Are fragment cycles and invalid spreads rejected?
14. Are inline fragments, interfaces, and unions scored conservatively without undercounting?
15. Do `@include`/`@skip` directives follow an explicit estimation policy?
16. Do incremental `@defer`/`@stream` operations score full eventual work with limits?
17. Does every field have an explicit cost rule so unknown fields/types fail closed?
18. Do list multipliers match actual enforced upper bounds?
19. Do pagination arguments enforce explicit min, max, and default policies?
20. Are omitted variables, defaults, explicit nulls, and wrong types distinguished?
21. Do the estimator and resolvers share identical coercion and pagination semantics?
22. Do resolvers actively **enforce max items**, rather than trusting the estimator alone?
23. Does cost arithmetic guard against integer overflow and wrap-around?
24. Does the cost estimator bound its own fragment-expansion and compute time?
25. Are expensive fields weighted according to DB, network, and CPU behavior?
26. Is a max total cost enforced per operation?
27. Do mutations and input-list writes have dedicated budgets?
28. Do subscriptions enforce connection, event fan-out, and backpressure budgets?
29. Does introspection follow an explicit policy without relying on disabling it alone?
30. Are persisted queries allowlist/registration-controlled rather than mistaking APQ for authz?
31. Are per-principal and per-tenant cost rate quotas derived from trusted auth contexts?
32. Do global concurrency and backpressure protect against floods of cheap requests?
33. Do distributed rate reservations prevent races and double-spending?
34. Are DB statement timeouts, row caps, and connection pools bounded?
35. Do external resolver HTTP calls enforce timeouts, retries, and circuit breakers?
36. Are response bytes, serialization, and error logging bounded?
37. Are request/operation deadlines and downstream cancellation propagated where supported?
38. Are DataLoaders/caches request- and tenant-scoped without leaking private data?
39. Do SQL/NoSQL resolvers enforce bound parameters/typed predicates independently of cost guards?
40. Does field/object authorization verify principal and tenant for every resource?
41. Do federation subgraphs enforce independent local budgets and auth?
42. Do tests verify both legitimate UI positive paths and negative high-cost queries?
43. Do rejection tests assert exact reason codes and zero resolver invocations?
44. Do tests cover aliases, fragments, multi-operations, pagination vars, introspection, and batches?
45. Are actual resolver/DB/network workloads measured against estimated costs?
46. Do regressions and benchmarks run after schema, driver, and parser upgrades?
47. Do logs record query fingerprints and reason codes without leaking raw variables or PII?
48. Do rollouts keep runtime quotas active during shadow/canary phases?
49. Do exceptions carry owners, approvals, expiries, and dedicated budgets?
50. Are coverage gaps, residual risks, and estimator-library limits documented?

## 41. Summary: bounding query cost before resources are spent

A GraphQL operation can be syntactically valid and ACL-authorized yet still cause **denial of service** through broad selections, aliases, nested lists, or heavy resolvers. Controlling that risk requires combining:

1. **Bounded parsing:** cap bytes, tokens, AST depth/selections, and validation load.
2. **Schema-aware cost analysis:** field weights, list multipliers, fragments, aliases, variables/defaults, and exact operation selection.
3. **Fail-closed admission:** reject unsupported operations/types/directives; invoke zero resolvers when cost, depth, or aliases exceed limits.
4. **Fairness budgets:** per-principal and per-tenant quotas, aggregate HTTP batch caps, and global concurrency limits.
5. **Runtime enforcement:** max list sizes, DB statement timeouts, row/output byte caps, resolver deadlines, cancellation, and backpressure.
6. **Independent security controls:** SQL/NoSQL parameterization, authorization, and safe URL/OS/template/HTML sinks—never treating cost guards as injection fixes.
7. **Verification and operations:** unit/integration/load tests, exact rejection reasons, actual-work telemetry, policy calibration, and controlled rollouts.

**Core principle:** **estimate cost before GraphQL execution starts, and do not stop defending there.** An estimate only holds when every resolver enforces its assumed upper bounds and the runtime caps concurrency, databases, networks, memory, and responses. **Depth limits, introspection toggles, persisted query hashes, or "valid queries" do not prevent DoS on their own.** Prove through testing that over-budget queries stop **before side effects**, valid queries succeed, and estimated costs stay calibrated against actual work as schemas and runtimes evolve.
