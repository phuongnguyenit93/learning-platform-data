# Query Depth Limits in GraphQL: Bounding Query Depth to Protect Resources and Execution Boundaries

> **Chapter:** GraphQL  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Direct Topic:** Query depth limit — defining, measuring, and enforcing GraphQL operation depth before execution; combined with complexity limits, list bounds, authorization, and injection prevention in resolvers.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain why a GraphQL schema with recursive or multi-level relationships allows clients to send resource-exhausting queries even when the query is **syntactically valid and schema-valid**.
2. Define **query depth** cleanly along field paths in the AST, accounting for nested selection sets, fragment spreads, inline fragments, aliases, and directives.
3. Distinguish **depth**, **breadth**, **alias count**, **expanded field count**, **list cardinality**, **query complexity**, **DB cost**, **execution time**, and **access permissions**.
4. Place depth validation **before execute/resolvers**, after parsing and validating the GraphQL document with standard rules.
5. Understand the risks of ignoring fragment spreads, measuring braces with regexes, counting each fragment only once, or checking only HTTP GET queries while missing batches/workers.
6. Implement a TypeScript example with `graphql-js` using the GraphQL AST to cap depth and post-expansion field count, failing with controlled errors.
7. Configure complementary limits for list args, aliases, pagination, batches, rates, timeouts, database queries, and per-resolver authorization.
8. Build a test suite covering valid queries, overly deep queries, fragment cycles, alias breadth, directives, introspection, variable list bounds, and multiple operations.
9. Evaluate how to choose thresholds from measured telemetry without treating a number like "`max depth = N`" as an absolute security guarantee.

## 1. What Is a Query Depth Limit?

**GraphQL** is an API query language that lets clients describe the structure of data they want to receive. The server exposes a schema with types and relationship fields; the client selects a **selection tree** of fields and nested selection sets.

Example:

```graphql
query GetTeam {
  team(id: "team-1001") {
    id
    name
    members(first: 10) {
      id
      manager {
        id
        name
      }
    }
  }
}
```

Such a query can be valid GraphQL, yet every nested field can trigger a resolver, query a database, call a service, or load additional data.

A **query depth limit** is a policy **capping the maximum number of nested field selection levels** an operation may request. Instead of letting clients construct arbitrarily long relationship paths, the server measures depth on the **parsed document** and **rejects operations exceeding the threshold before execution**.

### 1.1. Why does this fit the Injection Prevention module?

The overlap with injection is not that "GraphQL depth itself is SQL injection." The shared theme is **client-supplied data dictating the processing structure the server executes**:

- In SQL injection, data alters SQL syntax.
- In command/template injection, data is interpreted as commands or expressions.
- In GraphQL, clients are intentionally allowed to choose a selection tree **within the schema**, yet without **structural and resource limits**, the selection tree can force the server to do excessive work.

This is primarily a **resource exhaustion/denial of service (DoS)** risk, and sometimes amplifies authorization flaws or downstream resolver injection. **A depth limit is an execution-cost control**, not an encoder for SQL, not an authentication replacement, and not an XSS fix.

### 1.2. When a schema contains recursive relationships

Suppose a schema:

```graphql
type User {
  id: ID!
  name: String!
  manager: User
  reports(first: Int = 10): [User!]!
}

type Query {
  user(id: ID!): User
}
```

A `User` type can lead to another `User` via `manager` and `reports`. Recursive schemas are **not bugs themselves**; this pattern is common in org charts, comment trees, folders, product categories, and social graphs.

However, a client can send:

```graphql
query NestedManagers {
  user(id: "u-1") {
    manager {
      manager {
        manager {
          manager {
            id
          }
        }
      }
    }
  }
}
```

If each level performs an expensive resolver call, increasing depth increases latency, backend queries, or remote service calls. If fields return lists instead of single objects, item counts at each level can **multiply**.

### 1.3. Standard GraphQL validation is insufficient to protect cost

A GraphQL document can pass syntax checks and schema validation while still causing excessive work. Standard validation rules enforce structural and type properties, yet **do not impose an application-appropriate resource budget**.

You need **query depth limits** and other resource policies suited to your actual GraphQL server.

## 2. Exact Definition of Depth: Counting Fields Along the Longest Path

Frameworks have no single mandatory convention for counting depth. In this lesson we **define it explicitly**:

> **Operation depth = the maximum number of `Field` nodes along any path from a root field to a leaf field. A root field counts as 1; aliases do not add levels; fragments and inline fragments only splice selections without adding a level themselves.**

Example:

```graphql
query Example {
  viewer {
    id
    team {
      name
      owner {
        id
      }
    }
  }
}
```

Paths:

| Field path | Depth |
|---|---:|
| `viewer → id` | 2 |
| `viewer → team → name` | 3 |
| `viewer → team → owner → id` | **4** |

Under this convention, `Example` has **max depth = 4**.

### 2.1. Why specify root = 1 explicitly?

Some libraries or articles count **nested selection levels** differently, such as treating root = 0. When switching tools or versions, a threshold like `maxDepth = 8` is meaningless without knowing how it counts.

When implementing, document:

- The algorithm and how root/leaf fields are counted.
- Whether introspection fields are counted.
- How fragments, aliases, and directives are handled.
- Library version and plugin/rule configuration.
- Sample tests pinning down expected counts.

### 2.2. Leaf fields are still counted

In `viewer { id }`, `viewer` is level 1 and `id` is level 2. A leaf scalar field is still a `Field` node; by this lesson's definition, we count it.

Do not confuse this with **counting `{` curly braces**. Braces group selection sets; a leaf field has no opening `{` of its own. Counting braces easily drifts by one level and misses fragment logic entirely.

### 2.3. Sibling fields do not stack into depth

```graphql
query WideButShallow {
  viewer {
    id
    name
    email
    locale
    avatarUrl
  }
}
```

`id`, `name`, `email`, `locale`, and `avatarUrl` are **siblings**. Every path has length 2, so max depth = 2, **not 6**. Still, five fields can incur different costs; depth does not measure field count or breadth.

### 2.4. Aliases rename response keys, not levels

```graphql
query Aliases {
  first: user(id: "u-1") { id }
  second: user(id: "u-2") { id }
  third: user(id: "u-3") { id }
}
```

Depth = 2, regardless of having three aliases. Yet the server may have to run the `user` resolver multiple times. Therefore **alias count/field breadth** must be bounded separately; never set a depth limit and consider the job finished.

## 3. Fragment Spreads and Inline Fragments Must Be Expanded When Measuring

GraphQL allows reusing selection sets via fragments.

### 3.1. Named fragments

```graphql
query UserOverview {
  viewer {
    ...UserDetails
  }
}

fragment UserDetails on User {
  team {
    owner {
      id
    }
  }
}
```

If you inspect only AST nodes directly inside `query UserOverview`, depth might look like 1. Once `UserDetails` is expanded, the path is:

```text
viewer (1)
  → team (2)
    → owner (3)
      → id (4)
```

**Depth = 4**. A policy counting selection sets only inside the operation while ignoring `FragmentSpread` undercounts.

### 3.2. Inline fragments

```graphql
query SearchResult {
  node(id: "n-1") {
    ... on User {
      team {
        owner {
          id
        }
      }
    }
  }
}
```

`... on User` is a type condition/selection branch, **not a field**. Depth still counts `node → team → owner → id` = 4 under this convention.

### 3.3. Fragments used multiple times

```graphql
query Twice {
  first: user(id: "u-1") { ...UserName }
  second: user(id: "u-2") { ...UserName }
}

fragment UserName on User {
  id
  name
}
```

`UserName` is used under two root fields. Depth = 2, yet **post-expansion** field count is larger than a single occurrence of the fragment.

If you count field executions or expanded field occurrences for an additional budget, do not visit each **fragment definition only once per document**. Fragments must be accounted for at **each spread location**; meanwhile, memoization/caching can avoid excessive CPU work as long as context is not undercounted.

### 3.4. Fragment cycles are not valid queries with infinite depth

Example illustrating a cycle:

```graphql
fragment A on User {
  manager { ...B }
}
fragment B on User {
  manager { ...A }
}
```

A GraphQL document with such a **fragment cycle is invalid** per standard validation rules. A safe pipeline should:

1. Cap document size and tokens before parsing.
2. Parse and run **GraphQL validation rules**, including the no-fragment-cycles rule.
3. Run depth analysis only after validation.
4. Keep defensive guards/limits inside the depth walker to avoid hangs if invoked improperly.

Never handle a fragment cycle by "stopping traversal and returning a low depth" and then proceeding to execute.

### 3.5. Directives and runtime type conditions

```graphql
query Conditional($includeManager: Boolean!) {
  viewer {
    id
    manager @include(if: $includeManager) {
      team { id }
    }
  }
}
```

A safe **static depth policy** usually counts the `manager` branch even when the current variable is `false`, because the same operation text can be invoked with another variable and variable-dependent depth complicates caching and policy consistency.

Similarly, if an inline fragment has a type condition that does not match the runtime object, a static checker still counts that branch as worst-case. This is **intentional conservatism**: some lightweight queries may be rejected. If variable- or runtime-type-sensitive depth analysis is desired, design dedicated models and cache keys without accidentally loosening controls.


## 4. Why Can a Deep GraphQL Query Cause Overload?

### 4.1. Resolver chaining and N+1

A query:

```graphql
query OrgGraph {
  organization(id: "org-1001") {
    teams(first: 30) {
      members(first: 30) {
        manager {
          team {
            name
          }
        }
      }
    }
  }
}
```

Under the field-counting convention:

```text
organization (1)
  → teams (2)
    → members (3)
      → manager (4)
        → team (5)
          → name (6)
```

Depth = 6. Yet cost is not merely the number 6. If an organization has 30 teams and each team has 30 members, just two list levels can produce up to **900 member objects** before reaching the manager/team resolvers. If each resolver queries the database individually, N+1 amplifies total queries.

**Note:** `30 × 30 = 900` is an **illustrative upper bound of list cardinalities**, not a guaranteed cost. Actual data, pagination, caching, DataLoader, and resolver batching strongly affect real cost.

### 4.2. Nested list branching

Each traversal through a list field can multiply processed objects by the list size.

Suppose each list level holds at most `b` items and nests `d` levels deep; under a simple model the upper bound grows around `b^d`. At `b = 20`, `d = 4`, full leaf objects reach `20^4 = 160,000`.

This is a **risk model**, not an exact cost formula for a GraphQL server. Query depth limits bound one growth axis, yet you still need **pagination, list length bounds, query complexity, and execution quotas**.

### 4.3. Not all fields cost the same

Reading `id` from an already-loaded object is cheap; `relatedDocuments` may call object storage or an external API; `computeStatistics` may run heavy aggregations; `search` may scan many records.

Thus a depth-3 query can still exhaust resources if a field at depth 2 triggers an expensive task. Never treat "`depth ≤ 8`" as a CPU/DB safety guarantee.

### 4.4. DoS differs from sensitive data leaks and resolver injection

A deep query can expose more relationships if resolvers skip **field/object-level authorization**. Yet **depth limits do not replace authorization**: a depth-2 query can still read another tenant's data if resolver permissions are broken.

Likewise, a resolver can take `search(text: "...")` and concatenate it straight into SQL, LDAP, regex, or a shell command. That is downstream injection; fix it with **parameterization, allowlisted structures, or sink-safe APIs**.

## 5. Threat Model: What Does the Client Control?

A typical GraphQL endpoint receives:

- **Document source:** field names, relationship selections, fragments, aliases, directives, operation names.
- **Variables:** argument values whose types are declared in the GraphQL document.
- **Operation name:** selects which operation to execute if the document defines multiple operations.
- **Extensions:** e.g., persisted-query hashes, metadata, or server-specific protocol fields.
- **Transport:** HTTP GET/POST, WebSocket, multipart upload, or gateway/batch requests if enabled.

The GraphQL schema restricts which fields can be requested, yet **does not automatically enforce resource budgets** across all ways fields can be combined.

### 5.1. Bypass vectors when inspecting only `request.query`

| Easily missed vector | Why it matters |
|---|---|
| Fragments | Nested fields can reside inside fragment definitions. |
| Inline fragments | Do not add depth themselves, yet contain deep selections. |
| Aliases | Many shallow root fields can still be expensive. |
| Field arguments | `first: 100000`/`limit` can make each list level heavy. |
| Variables | `first: $n` can be huge while query source stays unchanged. |
| Multiple operations | Executed operation is chosen by `operationName`; validate the one actually executed. |
| HTTP batching | Each operation looks small, yet the batch total exceeds budget. |
| Persisted queries | Documents are fetched by hash/cache; policies and versions still apply. |
| WebSocket/subscriptions | Each subscription and each event incurs ongoing cost. |
| Introspection | Tooling has specific query needs; do not grant unlimited bypasses. |
| Federation/gateway | Gateway depth does not automatically measure downstream subgraph cost. |
| Multiple endpoints/workers | Hardening only the HTTP router does not protect other `execute` call sites. |

### 5.2. Depth is a structural property, not a JSON value

An operation with variable `$max: Int!` does not change depth when the client changes `max`. Yet that variable can change the **number of objects** a resolver returns, so the system needs two layers:

1. **Static structural depth** on the GraphQL document.
2. **Argument/list/complexity quotas** evaluated or enforced against variable values and user policies.

Do not merge both into one hard-to-explain "depth number."

### 5.3. Queries, mutations, and subscriptions

Depth policies can apply to **all operation types**, though impacts and thresholds may differ:

- **Query:** risk of loading many objects and traversing relations.
- **Mutation:** the response selection set can be deeply nested; mutation inputs can also cause side effects and need separate quotas.
- **Subscription:** the event selection set repeats across many messages; low depth is insufficient if active connections and event rates are unbounded.

Never let mutations or subscriptions bypass depth checks solely because they do not start with the `query` keyword.

## 6. GraphQL Pipeline Design: Blocking Before Resolvers Run

Ideal flow:

```mermaid
flowchart TD
    A["HTTP/WS request"] --> B["Authentication, body bytes, rate limit"]
    B --> C["Parse GraphQL source with token limit"]
    C --> D["GraphQL standard validation against schema"]
    D --> E["Select operation/operationName"]
    E --> F["Static depth check on AST"]
    F --> G["Alias/field count, complexity, list bounds"]
    G --> H["Variable coercion + argument validation"]
    H --> I["Context, object-level authorization"]
    I --> J["Execute resolvers with timeout/DB quotas"]
    D --> X["Syntax/schema error"]
    F --> X
    G --> X
    H --> X
    J --> K["Response and safe audit/observability"]
```

**This is a conceptual ordering model**, not a fixed API mandated across all frameworks. A GraphQL server may coerce variables or construct context at a different point; the essential invariant is **never execute resolvers unless required depth, cost, and authorization policies have passed**.

### 6.1. Run standard GraphQL document validation before depth traversal

GraphQL validation catches many errors, including:

- Nonexistent fields or fields invalid for a type.
- Incompatible fragment type conditions.
- Undefined fragment spreads.
- Fragment cycles.
- Invalid operation names or variable usages.

If a depth walker runs **on an unvalidated AST**, the code must guard itself against cycles, missing fragments, unusual nodes, and excessive expansions. The safe pattern is **standard validation first, defensive checks inside the walker**.

### 6.2. Size and token caps before parsing

Even when depth limits run before resolvers, an enormous GraphQL source can exhaust CPU/RAM during tokenizing, parsing, and validating. Therefore:

- Bound HTTP body and `query` source bytes at the gateway/framework.
- Consider a parser token cap if supported by your library/version.
- Bound operation count, fragment count, AST nodes, aliases, and variables size.
- Enforce request-handling time, memory, and concurrency limits.
- Never measure depth with regexes on raw source, because source contains comments, strings, fragments, and GraphQL-specific grammar.

### 6.3. Selecting the right operation

A document can contain multiple named operations:

```graphql
query Summary {
  viewer { id }
}

query Detailed {
  viewer {
    manager {
      manager {
        manager { id }
      }
    }
  }
}
```

If the request specifies `operationName: "Detailed"`, the depth checker must measure **Detailed** before execution. If no operation is specified in a multi-operation document, the server must follow GraphQL semantics and reject the ambiguous request.

Another policy option is **measuring every operation in the document**, even though only one executes. Either approach can be reasonable, provided it matches how the server selects the operation; never accidentally measure the first operation and execute the second.

### 6.4. Fail closed if validation fails to run

If a validation plugin errors out, the depth analyzer throws an exception, the operation document fails to resolve, or a framework upgrade stops invoking a hook, the application must not fall back to unguarded `execute` to "preserve availability." Always **fail closed**, emit alerts/correlation IDs, and test failure paths.

## 7. Depth Analysis Algorithm on the GraphQL AST

A baseline algorithm for one operation:

1. Build a map from named fragment names to `FragmentDefinitionNode`.
2. Start at `operation.selectionSet` with `currentDepth = 0`.
3. For each `Field`: increment depth by 1, update maximum, and traverse the field's `selectionSet` at the new depth.
4. For each `InlineFragment`: traverse `selectionSet` **without incrementing depth**.
5. For each `FragmentSpread`: look up its definition; traverse the fragment's selection **without incrementing depth**.
6. If a fragment cycle/missing definition occurs or the expansion budget is exceeded, **reject**.
7. Return the maximum across **all field paths** of the selected operation.

### 7.1. Why not increment depth for named fragments?

Fragments are a syntax-reuse mechanism, not resolver fields. They simply inline their selections into the query tree, so adding a level for a fragment would skew measurements compared to an inline query.

### 7.2. Why don't aliases add levels?

Aliases rename a field's **response name**; the underlying field stays at the same level. `first: user { id }` still has two fields along the path: `user → id`.

### 7.3. Why keep a guard against fragment cycles?

Standard GraphQL validation already rejects cycles, yet a depth helper called outside validation or after an upstream behavior change could hang in infinite recursion. The guard provides **defense in depth**, and any cycle must trigger rejection rather than returning a fake low depth.

### 7.4. What about excessive fragment expansion?

A small document can reuse fragments many times; the expanded field count can far exceed the original AST node count. Therefore the walker should enforce:

- An **expanded-field/visit budget**.
- A depth check enforced immediately upon descending.
- Prior caps on parser tokens and AST nodes.
- Runtime timeouts and resource caps.
- In high-throughput systems, consider memoizing by `(fragment, depth context)` or DAG analysis **without undercounting** field executions or aliases.

**Depth limits do not equal expanded field count limits.** Both metrics can be measured together, but they serve different purposes.


## 8. TypeScript with `graphql-js`: Measuring Depth and Expanded-Field Budget

Example using the `graphql` (GraphQL.js) package. This is an **educational reference implementation**; verify library versions and integrate cleanly into your GraphQL server's lifecycle. It does not replace rate limits, complexity analysis, or authorization.

### 8.1. Error types and AST walker

```ts
import {
  Kind,
  type DocumentNode,
  type FragmentDefinitionNode,
  type OperationDefinitionNode,
  type SelectionSetNode,
} from "graphql";

type BudgetCode =
  | "QUERY_TOO_DEEP"
  | "QUERY_TOO_MANY_FIELDS"
  | "QUERY_FRAGMENT_INVALID";

class QueryBudgetError extends Error {
  constructor(readonly code: BudgetCode) {
    super(code);
    this.name = "QueryBudgetError";
  }
}

type Limits = {
  maxDepth: number;
  maxExpandedFields: number;
};

type DepthMetrics = {
  maxDepth: number;
  expandedFields: number;
};

export function measureOperationDepth(
  document: DocumentNode,
  operation: OperationDefinitionNode,
  limits: Limits
): DepthMetrics {
  const fragments = new Map<string, FragmentDefinitionNode>();

  for (const definition of document.definitions) {
    if (definition.kind === Kind.FRAGMENT_DEFINITION) {
      fragments.set(definition.name.value, definition);
    }
  }

  const activeFragments = new Set<string>();
  let deepest = 0;
  let expandedFields = 0;

  function walk(
    selections: SelectionSetNode,
    parentDepth: number
  ): void {
    for (const selection of selections.selections) {
      switch (selection.kind) {
        case Kind.FIELD: {
          const nextDepth = parentDepth + 1;
          expandedFields += 1;

          if (nextDepth > limits.maxDepth) {
            throw new QueryBudgetError("QUERY_TOO_DEEP");
          }
          if (expandedFields > limits.maxExpandedFields) {
            throw new QueryBudgetError("QUERY_TOO_MANY_FIELDS");
          }

          deepest = Math.max(deepest, nextDepth);

          // Fields without selectionSet are scalar/leaf fields.
          if (selection.selectionSet) {
            walk(selection.selectionSet, nextDepth);
          }
          break;
        }

        case Kind.INLINE_FRAGMENT:
          // Inline fragments are not Fields and do not add depth.
          walk(selection.selectionSet, parentDepth);
          break;

        case Kind.FRAGMENT_SPREAD: {
          const name = selection.name.value;
          const fragment = fragments.get(name);

          // Standard GraphQL validation must run first;
          // this guards against misusing the helper.
          if (!fragment || activeFragments.has(name)) {
            throw new QueryBudgetError("QUERY_FRAGMENT_INVALID");
          }

          activeFragments.add(name);
          try {
            // Spread reuses selections at the current depth context.
            walk(fragment.selectionSet, parentDepth);
          } finally {
            activeFragments.delete(name);
          }
          break;
        }
      }
    }
  }

  // Convention: root Field = depth 1.
  walk(operation.selectionSet, 0);

  return {
    maxDepth: deepest,
    expandedFields,
  };
}
```

### 8.2. What the algorithm gets right

- For `Field`, depth increases by **exactly one**. Leaf scalar fields are counted.
- For `InlineFragment`, type conditions add no level.
- For `FragmentSpread`, the referenced definition is traversed **at the current depth**.
- A fragment spread twice is visited twice; `expandedFields` reflects **field occurrences in the expanded tree**, not unique field names.
- `activeFragments` tracks only the **current recursion branch**, so valid sibling reuse of a fragment is never mistaken for a cycle.
- Exceeding depth or field count **throws before execution**.
- Aliases do not add levels. An alias is still one `Field` and contributes to the expanded-field count.

### 8.3. Exact limitations of `expandedFields`

This metric is **not a complete cost estimator**. It counts field nodes after static fragment expansion:

- Does not multiply by list object counts.
- Does not know which fields query a database or have cached resolvers.
- Does not assign different weights to `id` versus `exportStatistics`.
- Does not exclude branches skipped by `@skip`/`@include` or unmatched runtime type conditions.
- Does not model execution-engine field merging/duplicate selection behavior.
- Does not measure variable coercion, parsing, validation, or remote subgraph work.

It is useful as an **additional structural limiter**; production requires schema-aware complexity/cost algorithms and real telemetry.

### 8.4. Why validate the document before calling the helper?

`measureOperationDepth` assumes the operation AST conforms to a valid GraphQL document/schema. Without prior validation, an AST with fragment cycles or missing spreads could fail or waste work. Here cycles and missing fragments are rejected by the guard, yet **this does not replace** standard GraphQL validation rules (type conditions, fields, arguments, variable types, operation semantics, etc.).

## 9. GraphQL Request Preflight: Syntax → Schema → Budget

A preflight example combining `parse`, `validate`, `getOperationAST`, and the measurement function above:

```ts
import {
  parse,
  validate,
  getOperationAST,
  type GraphQLSchema,
  type DocumentNode,
} from "graphql";

const MAX_QUERY_BYTES = 16_384;
const MAX_PARSE_TOKENS = 5_000;

// Illustrative only; real limits must come from application measurements.
const LIMITS = {
  maxDepth: 8,
  maxExpandedFields: 300,
};

type PreflightResult = {
  document: DocumentNode;
  metrics: { maxDepth: number; expandedFields: number };
};

type PublicQueryCode =
  | "GRAPHQL_SYNTAX_INVALID"
  | "GRAPHQL_SCHEMA_INVALID"
  | "GRAPHQL_OPERATION_INVALID"
  | "GRAPHQL_QUERY_TOO_LARGE";

class PublicQueryError extends Error {
  constructor(readonly code: PublicQueryCode) {
    super(code);
  }
}

export function preflightGraphQL(
  schema: GraphQLSchema,
  querySource: string,
  operationName?: string
): PreflightResult {
  if (typeof querySource !== "string" ||
      Buffer.byteLength(querySource, "utf8") > MAX_QUERY_BYTES) {
    throw new PublicQueryError("GRAPHQL_QUERY_TOO_LARGE");
  }

  let document: DocumentNode;
  try {
    // maxTokens is available on GraphQL.js versions supporting
    // ParseOptions.maxTokens; verify your exact version.
    document = parse(querySource, {
      maxTokens: MAX_PARSE_TOKENS,
    });
  } catch {
    // Never reflect raw parser exceptions to clients.
    throw new PublicQueryError("GRAPHQL_SYNTAX_INVALID");
  }

  // Run full validation rules against the GraphQL schema.
  // Invalid fragments/fields/types must never execute.
  const errors = validate(schema, document);

  if (errors.length > 0) {
    throw new PublicQueryError("GRAPHQL_SCHEMA_INVALID");
  }

  const operation = getOperationAST(
    document,
    operationName
  );
  if (!operation) {
    // Multiple operations with none selected, or wrong name.
    throw new PublicQueryError("GRAPHQL_OPERATION_INVALID");
  }

  const metrics = measureOperationDepth(
    document,
    operation,
    LIMITS
  );

  return { document, metrics };
}
```

This is a **preflight check, not a complete GraphQL HTTP server**. Integrate it before the GraphQL engine calls `execute`; if a GraphQL framework runs `parse/validate/execute` inside a single opaque function, use the plugin, validation rule, or lifecycle hook supported by that framework.

### 9.1. Assumptions in this code

- `Buffer.byteLength` fits Node.js environments. HTTP gateways/frameworks must also bound **the entire JSON body and `variables`** before allocation, not just `querySource`.
- `parse` can throw both syntax errors and token-limit errors. This example maps both to public `GRAPHQL_SYNTAX_INVALID`; production may classify `QUERY_TOO_LARGE` separately per policy.
- `validate(schema, document)` runs standard rules; if supplying custom `rules`, never accidentally **omit `specifiedRules`**.
- `getOperationAST` selects the operation by name; pass **that exact `operationName`** into `execute`.
- `LIMITS.maxDepth = 8` and `maxExpandedFields = 300` **are neither standard values nor sufficient for every service**. Measure from workloads and field costs instead of copying blindly.
- Although preflight here takes `operationName?`, if your GraphQL transport supports multi-operation bodies or batching, guard **every executed operation** and the aggregate budget of the HTTP request.

### 9.2. Safe `execute` integration pattern

```ts
import { execute, type GraphQLSchema } from "graphql";

async function executeApprovedRequest(
  schema: GraphQLSchema,
  query: string,
  operationName: string | undefined,
  variables: Record<string, unknown>,
  trustedContext: object
) {
  const { document } = preflightGraphQL(
    schema, query, operationName
  );

  // Before execute, also enforce variable/list-arg limits,
  // rate/complexity budgets, and authentication/authorization context.
  return await execute({
    schema,
    document,
    operationName,
    variableValues: variables,
    contextValue: trustedContext,
  });
}
```

**Design note:** `trustedContext` should be constructed from a server-verified identity/session, never by copying raw `tenantId` from variables. `execute` still relies on resolvers checking permissions per object and field.

This snippet intentionally does not replace full business middleware; `preflightGraphQL` guarantees only that **syntax/schema validation and the defined depth/expanded-field budget have been checked**.

### 9.3. Avoiding check–execute mismatches

Dangerous integration bugs:

```text
Preflight query A → execute query B
Preflight operation "Summary" → execute operation "Detailed"
Preflight persisted hash h1 → resolve a different document at execute time
Preflight schema version v1 → execute against unchecked schema version v2
Preflight only HTTP GET → bypassed via POST/WebSocket
```

To guarantee consistency, pass the **exact same parsed `DocumentNode`, `operationName`, and schema/policy context** between preflight and `execute`, or key analysis caches on all relevant components. If source or schema changes after checking, re-check.

## 10. Choosing Integration Point: Validation Rule, Plugin, or Gateway

### 10.1. Validation rules in GraphQL.js

GraphQL.js provides a `ValidationRule` extension point to walk the AST and report errors before execution. Many apps/frameworks also offer depth-limit plugins or libraries. When using them, verify:

- Is the rule registered for **every operation type** supported by the service?
- Does it traverse named fragments and inline fragments properly?
- Does its root/leaf/introspection counting differ from this lesson's convention?
- Are missing fragments and cycles rejected by standard validation?
- Does the rule run on the selected operation or the entire document?
- Is the rule invoked for persisted queries, request batching, WebSockets, and federation?
- Does the library evaluate resolver field cost/complexity or only depth?
- When the rule errors out, does the framework **fail closed**?

Writing a custom AST walker as above illustrates the algorithm, yet in production it must be maintained across tests and version upgrades. Even when adopting a maintained third-party library, audit its semantics rather than trusting a name like "`depthLimit`".

### 10.2. GraphQL server plugins

Frameworks such as Apollo Server, Yoga, or servers with plugins/hooks let you enforce request policies prior to execution. **Hook names and configurations vary by version**, so never assume a sample plugin works unchanged across versions.

Invariant to uphold:

```text
on incoming request:
  transport limits + authentication
  parse and validate GraphQL document
  calculate depth/complexity on executable operation
  reject on budget failure
  execute only if accepted
  enforce per-resolver authz and DB quotas
```

Never place depth checks inside a resolver like `Query.viewer`. By the time that resolver runs, execution has already begun; sibling or prior fields/resolvers may already have executed.

### 10.3. API gateway/federation

A GraphQL gateway can guard documents before planning/dispatching to subgraphs, yet:

- Subgraphs might be reachable directly if not protected by network/authn controls.
- A gateway query plan can turn one field into many remote requests.
- Depth on the public schema does not reflect database cost inside a subgraph.
- A subgraph schema update can raise a field's cost without changing public depth.
- The gateway must interpret aliases, fragments, and operation semantics accurately.

Combine **edge budgets** with **resolver/subgraph/backend quotas and authorization** as needed, rather than relying on a single layer.


## 11. Depth Does Not Replace Breadth, Alias, or Resolver Cost Limits

### 11.1. A shallow query can still be very wide

```graphql
query ManyAliases {
  a: user(id: "u-1") { id }
  b: user(id: "u-2") { id }
  c: user(id: "u-3") { id }
  d: user(id: "u-4") { id }
  e: user(id: "u-5") { id }
}
```

Depth is only **2**, yet the work done by the `user` resolver scales with the number of aliases and how the GraphQL executor groups response keys.

Therefore enforce one or more quotas:

- Maximum aliases.
- Maximum root fields / field nodes after fragment expansion.
- Total query complexity points.
- Maximum database calls / backend requests.
- Total response bytes or returned object count.
- Request rate / concurrency per actor/tenant.

### 11.2. Fragment repetition makes AST source look smaller than the execution tree

```graphql
query MultipleUsers {
  first: user(id: "u-1") { ...UserProfile }
  second: user(id: "u-2") { ...UserProfile }
  third: user(id: "u-3") { ...UserProfile }
}

fragment UserProfile on User {
  id
  name
  team {
    id
    name
  }
}
```

`UserProfile` appears once in definitions, yet is spread three times. If a cost analyzer counts a fragment definition's cost only once, it **undercounts**.

The `expandedFields` metric in our AST walker increments per spread. Still, when clients use aliases or repeated fields with identical arguments, GraphQL execution may behave differently from naive field counting; **query complexity should reflect real resolver behavior**.

### 11.3. A single large list field at low depth

```graphql
query ShallowButLarge {
  users(first: 100000) {
    id
  }
}
```

Depth = 2, yet `first: 100000` can overwhelm the database or produce huge responses. **Depth limits do not prevent this.**

Even `users { id }` without arguments can be huge if `users` returns the entire database lacking default pagination/limits. The server must **enforce bounds in schema + resolvers**, rather than hoping clients choose modest values.

## 12. Bounding List Arguments, Variables, and Pagination

### 12.1. Letting clients pick within a valid range

A GraphQL field:

```graphql
type Query {
  users(first: Int = 20, after: String): UserConnection!
}

type UserConnection {
  edges: [UserEdge!]!
  pageInfo: PageInfo!
}

type UserEdge {
  node: User!
  cursor: String!
}

type PageInfo {
  hasNextPage: Boolean!
  endCursor: String
}
```

GraphQL `Int` ensures the input is a valid integer in GraphQL's type system, yet **does not know** `first=100000` is too large for the server. Enforce a policy:

```text
first omitted -> default 20
first >= 1 and <= 50 -> accepted
first <= 0 or first > 50 -> rejected with appropriate code
```

**50 is illustrative only**. Thresholds must reflect field cost, workload, caller permissions, and database capacity.

### 12.2. TypeScript resolver enforcing bounds

```ts
type PageArgs = {
  first?: number | null;
  after?: string | null;
};

function requirePageSize(value: number | null | undefined): number {
  const result = value ?? 20;

  if (!Number.isSafeInteger(result) ||
      result < 1 ||
      result > 50) {
    throw new Error("PAGINATION_LIMIT_INVALID");
  }
  return result;
}

const resolvers = {
  Query: {
    users: async (
      _parent: unknown,
      args: PageArgs,
      context: TrustedContext
    ) => {
      const limit = requirePageSize(args.first);

      // DB method must enforce tenant scope and cursor validation;
      // never trust raw tenant IDs from GraphQL variables.
      return context.repositories.users.findPage({
        tenantId: context.identity.tenantId,
        limit,
        after: args.after ?? undefined,
      });
    },
  },
};
```

`TrustedContext`, the database repository, and the cursor contract are illustrative abstractions. The resolver must push `LIMIT`/pagination down to the storage layer, rather than fetching millions of rows and calling `slice(0, limit)` in memory.

### 12.3. Variables do not change depth, yet change cost

```graphql
query Users($n: Int!) {
  users(first: $n) {
    edges {
      node {
        id
        name
      }
    }
  }
}
```

Document depth stays identical whether `$n` is 5 or 50000, yet cost changes dramatically. Consequently, a complexity estimator may need **coerced/validated `variableValues`**, while the static depth rule measures the operation itself.

Do not assume declaring `$n: Int!` suffices; type checks know `Int`, not business value bounds.

### 12.4. Nested lists multiply together

```graphql
query TeamMembers($teams: Int!, $members: Int!) {
  organization(id: "org-1") {
    teams(first: $teams) {
      members(first: $members) {
        id
      }
    }
  }
}
```

If `teams <= 50` and `members <= 50`, up to a theoretical `50 × 50 = 2500` members can be selected before counting additional fields. Even a depth-4 query can be heavy.

Best practice: complexity analyzers should **multiply subtree cost by estimated/max list cardinality**, rather than adding 1 point per list field; apply tighter cost caps when multiple collections nest.

### 12.5. Bounding input lists and filter complexity

Beyond output lists, GraphQL arguments can be lists or nested input objects:

```graphql
query ManyIds($ids: [ID!]!) {
  usersByIds(ids: $ids) { id }
}
```

Type `[ID!]!` does not cap `ids.length`. Resolvers need max item counts, deduplication, total byte limits, per-ID validation, and tenant authorization. Filters supporting `or`/`and` combinators must also cap clause counts and never concatenate inputs into SQL query strings.

## 13. Query Complexity: A Cost Model Instead of a Single Depth Number

### 13.1. Schema-based complexity budget

**Conceptual** model example:

```text
cost(scalar field) = 1
cost(object field) = base weight + cost(child selections)
cost(list field) = base weight + maxListSize * cost(children)
total operation cost = sum of root selection costs
```

This is purely illustrative. Real schemas may factor in:

- Per-field weights.
- Maximum item counts from arguments and server policies.
- Cached resolvers or DataLoaders.
- Operation-type or role-specific budgets.
- Estimated database/cross-service fan-out.
- Actual execution time and operational telemetry.

Test complexity implementations against **fragments, aliases, directives, variables, repeated nested lists, field merging**, and the runtime schema.

### 13.2. Static estimates and actual runtime cost can diverge

A static query with `users(first: 50)` might return 0 users when filters match nothing, or 50 users in dense data. Cost estimates typically use **upper bounds or conservative weights** since results are unknown beforehand.

When enforcing runtime cost mid-execution, note that **some resolvers may already have caused side effects**. For read-only queries, runtime budgets remain valuable, yet static pre-execution validation is what blocks obviously over-budget operations upfront.

### 13.3. DataLoader and caching do not replace quotas

DataLoader/batched fetching cuts N+1 queries and DB roundtrips, yet does not limit **total objects** or query frequency. Never drop depth, complexity, or list caps merely because resolvers use DataLoader.

### 13.4. Query complexity is not an absolute guarantee either

A field weighted at 10 can become 100× slower after data distributions shift. Combine:

- Pre-execution query/argument validation.
- Database statement timeouts, connection pool limits, and indexes.
- Backend request timeouts and circuit breakers.
- Rate/concurrency limits per user/tenant/IP per threat model.
- Response payload/streaming limits.
- Telemetry for p95/p99, slow fields, and query shapes.
- Access controls on expensive operations.

## 14. Request Batching, Aliases, and Persisted Queries

### 14.1. HTTP batching

Some GraphQL servers/gateways accept an HTTP request carrying an **array of multiple operations**. Depending on implementation, batching is an extension and not uniformly supported across GraphQL endpoints.

If batching is enabled, enforce:

1. **Per-operation depth/cost checks**.
2. Maximum operations per batch.
3. **Aggregate cost budget** for the entire batch.
4. Total request bytes, variables size, and response bytes.
5. Identical authentication/tenant scope per operation.
6. Concurrency/rate quotas per actor.

If batching is not needed, **disable** it at the transport layer rather than letting clients pack unlimited small queries into one request.

### 14.2. Alias quotas

```graphql
query AliasFanout {
  u1: user(id: "u-1") { id }
  u2: user(id: "u-2") { id }
  u3: user(id: "u-3") { id }
}
```

Aliases are valid GraphQL and helpful to clients, yet multiply resolver branches. Cap alias count/breadth separately rather than treating aliases as artificial depth.

### 14.3. Persisted queries and allowlisted operations

**Persisted queries** allow clients to send a hash/ID instead of the full document; the server retrieves the registered or cached document (semantics depend on implementation).

Security advantages:

- Allows **only reviewed operations** with known costs.
- Eliminates arbitrary query text in production when paired with a **persisted operation allowlist**.
- Enables caching preflight metrics per document/schema/policy version.

Distinctions to keep clear:

- **APQ (automatic persisted queries)** typically lets clients upload/register queries on cache miss; it is not by default a **security allowlist**.
- A matching document hash does not protect against `first=100000` in variables or missing user authorization.
- Prevent hash/key mismatches, cache poisoning, and stale schema/query versions.
- When caching depth/cost results, include **document content, schema version, analyzer version, and policy** in the cache key; when variables affect cost, evaluate the variable-dependent portion separately.
- Persisted IDs do not confer access rights; per-field/per-object authorization remains mandatory.

### 14.4. Introspection and tooling

GraphQL introspection supports IDEs, schema explorers, and code generation, often involving nested `ofType` selections. Too low a depth limit can break legitimate tooling.

Options include:

- Choosing a threshold high enough for tested tooling needs.
- Using a reviewed, persisted/allowlisted introspection operation restricted to specific identities/roles.
- Serving schema registries/documentation via a dedicated channel.
- Restricting introspection in production if unneeded, while remembering it is **not** a primary fix for depth or authorization flaws.

Never enable "unlimited depth for any query containing `__schema` or `__type`" as a crude bypass; callers can mix other fields or aliases into the same operation. Exceptions must bind to **an identified/approved operation**, never a substring match.

### 14.5. Subscriptions and long-lived cost

Subscriptions can have shallow selection depth yet run repeatedly across many events:

```graphql
subscription LatestEvents {
  newMessage {
    id
    sender { name }
  }
}
```

Bound:

- Active subscriptions per identity/tenant.
- Event rate and backpressure.
- Cost of processing each event.
- Duration and lifecycle cleanup.
- Depth/complexity of the selection set.
- Read permissions for each event and field per recipient.

Do not validate only once at connect time and neglect budgets for subsequent events.


## 15. Protecting Resolvers: Depth Limits Do Not Replace Parameterization and Authorization

### 15.1. GraphQL variables do not automatically parameterize SQL

GraphQL operation example:

```graphql
query SearchUsers($name: String!) {
  usersByName(name: $name) {
    id
    name
  }
}
```

Passing `$name` as a GraphQL variable conveys it safely as typed data over the GraphQL protocol, yet **does not parameterize SQL at the database**. This resolver remains vulnerable:

```ts
// DO NOT DO THIS: raw GraphQL argument concatenated into SQL.
async function usersByName(
  _parent: unknown,
  args: { name: string },
  ctx: Context
) {
  const sql = "SELECT id, name FROM users WHERE name = '" +
    args.name + "'";
  return ctx.db.query(sql);
}
```

Replace with prepared/parameterized queries and a tenant filter:

```ts
async function usersByName(
  _parent: unknown,
  args: { name: string },
  ctx: Context
) {
  const name = requireBoundedName(args.name);
  const tenantId = ctx.identity.tenantId;

  return ctx.db.query(
    "SELECT id, name FROM users " +
    "WHERE tenant_id = $1 AND name = $2 LIMIT 51",
    [tenantId, name]
  );
}
```

`ctx.db.query` here assumes a driver using `$1`/`$2` placeholder syntax (e.g., a PostgreSQL driver). Verify your real driver's API and placeholder syntax rather than copying blindly across backends.

### 15.2. Depth does not protect field-level permissions

```graphql
query SmallButUnauthorized {
  user(id: "other-tenant-user") {
    email
  }
}
```

Depth = 2, yet if the caller lacks permission to view that user's email, the query must be **denied or withhold unauthorized data**. Never enforce authz only at the root while letting nested resolvers fetch arbitrary object IDs.

Permissions to verify:

- Authentication: who is the caller?
- Tenant scope: which tenant owns the data?
- Object-level authorization: permitted to read this ID?
- Field-level authorization: permitted to read `email`, `salary`, or `privateNote`?
- Action-level authorization: which mutations are allowed?
- Data minimization: does the resolver return extra fields beyond selection and permissions?
- Rate/cost per role: do expensive fields require dedicated roles?

### 15.3. Aliases and introspection cannot bypass authz

A field invoked under an alias runs the same authorization policy. Never authorize by **response key** such as `a: salary` because clients choose alias names; bind policies to **field definitions and objects**.

Introspection helps clients discover schemas, yet even with introspection disabled, callers who know field names can query them; **never treat disabling introspection as a substitute for authz**.

### 15.4. Mutations need independent side-effect checks

A depth-1 or depth-2 mutation can cause major state changes:

```graphql
mutation DeleteFile($id: ID!) {
  deleteFile(id: $id) {
    success
  }
}
```

Depth = 2. The core security concerns are delete permissions, ID ownership, idempotency/transactions, and side effects. Depth budgets protect the response selection, not whether the mutation is authorized.

### 15.5. Resolvers can contain other injection sinks

| Resolver task | Independent risk | Control |
|---|---|---|
| Database search | SQL/NoSQL injection | Bound values, types/schemas, allowlisted operators. |
| Directory filtering | LDAP injection | Context-safe encoding/binding via LDAP API. |
| XML node lookup | XPath/XQuery injection | Parameter binding, static XPath. |
| Shell report generation | OS command/argument injection | Fixed executable, separated argv, option allowlist. |
| Rendering descriptions | XSS/template injection | Output encoding, fixed template sources. |
| Fetching URLs | SSRF | URL scheme/host/redirect/egress policy. |
| Reading files | Path traversal | Opaque IDs, root confinement, file permissions. |
| Calling AI/tools | Prompt/tool injection | Data/instruction separation, scoped tools, authz. |

**A query depth limit is a resource-abuse guardrail, not a universal "injection sanitizer."**

## 16. Designing Schemas to Reduce High-Cost Paths

### 16.1. Recursive relationship fields need clear goals

For a type pointing back to itself:

```graphql
type Category {
  id: ID!
  name: String!
  parent: Category
  children(first: Int = 10, after: String): CategoryConnection!
}
```

The schema is valid; pair it with:

- Query depth caps and list caps.
- Complexity weight on `children`.
- Pagination limits and stable sorts/cursors.
- Resolver batching/caching where appropriate.
- Authorization per node/category.
- Database indexes and statement timeouts.

For business workflows needing only 1–2 levels, consider **dedicated endpoints/fields** rather than exposing open-ended graph traversal with unpredictable cost.

### 16.2. Bounded connections instead of unbounded arrays

A field:

```graphql
users: [User!]!
```

returning every user in the database can be expensive right at depth 1. Alternative:

```graphql
users(first: Int = 20, after: String): UserConnection!
```

with the resolver enforcing a **max page size** even when `first` is omitted. Pagination can still be called repeatedly, so pair with rate and concurrency limits.

### 16.3. Do not expose expensive actions as generic fields

Fields like `calculateGlobalStats`, `exportAllRecords`, `deepSearch`, or `generateLargeReport` need resource-specific budgets and authorization. Do not rely on depth limits because a depth-1 field can still trigger heavy work.

Consider moving expensive operations to mutations/job endpoints with queues, quotas, audits, timeouts, and download authorization rather than executing synchronously inside a resolver.

### 16.4. Schema changes require budget review

Adding a new back-reference field such as `Project → Owner → Projects` lets clients construct deeper nested graphs. You should:

- Review new recursion possibilities.
- Test existing depth and complexity thresholds.
- Update field weights and list bounds.
- Test authorization along the new path.
- Measure latency and DB calls with representative queries.
- Update persisted-operation allowlists/versioning if used.

## 17. Choosing Depth Thresholds: Measure Workloads, Do Not Copy Numbers

`maxDepth = 8` in our snippet is an **illustrative value**, not a "GraphQL standard limit" or an OWASP mandate for every API.

### 17.1. Measuring legitimate workloads

Implementation workflow:

1. Record real operations used by official, authorized clients without storing PII in telemetry.
2. Measure depth with the **exact same algorithm** planned for production.
3. Analyze depth distributions by operation kind, role, client/app version, and use case.
4. Simultaneously measure aliases/expanded fields, list arguments, complexity scores, p95/p99 latency, and DB calls.
5. Pick a threshold covering legitimate workflows while blocking anomalous queries, with a controlled exception-review process.
6. Test in **observe-only** mode in a safe environment to spot false positives before enforcing.
7. Test edge cases, persisted queries, introspection, and batching through the real framework.
8. Monitor policy impact post-deploy and whenever schema fields are added.

### 17.2. Never exempt by raw `operationName`

GraphQL operation names are client-supplied:

```graphql
query AdminApprovedQuery {
  ...
}
```

Any caller can rename an arbitrary query to `AdminApprovedQuery`. Never grant unlimited depth just because `operationName` matches a string.

Exceptions must rely on **reviewed document hashes/allowlisted operations**, trusted identity/role, and policy versions—never a client-chosen label. Validate variables, cost, and authorization separately.

### 17.3. Tiered limits by role

Illustrative policy table:

| Caller | Depth | Complexity | Notes |
|---|---:|---:|---|
| Public/anonymous | 5 | Low budget | Public data only, tight rate limits. |
| Authenticated user | 8 | Quota-based budget | Mandatory tenant/field authz. |
| Internal report worker | 10 | Dedicated budget | Approved persisted operations only, job quotas. |
| Admin tooling | Per allowlist | Per approved operation | Never exempt all raw admin queries. |

Numbers in this table are **hypothetical examples**, not recommendations to copy verbatim. Depth 5 may fit simple APIs, while Relay connection schemas (`edges → node`) require extra levels. Depth 10 can still be too high if list fan-out is large.

### 17.4. Never trade safety for an unlimited fallback

When legitimate clients get rejected for overly deep queries, better fixes are:

- Replace deep traversal with pagination and flatter queries.
- Add purpose-built fields optimized for the use case.
- Use server-owned aggregation/reporting endpoints.
- Register tested persisted operations with scoped policies.
- Adjust thresholds based on real metrics and permissions.

Never disable limits globally whenever one client fails; that is an **operational security downgrade**.

## 18. Error Responses, Logging, and Telemetry

### 18.1. Stable public errors

GraphQL error responses can include `errors` and `extensions.code`. Illustrative example:

```json
{
  "errors": [
    {
      "message": "Query exceeds the maximum supported depth.",
      "extensions": {
        "code": "QUERY_DEPTH_LIMIT_EXCEEDED",
        "requestId": "req-demo-001"
      }
    }
  ]
}
```

GraphQL over HTTP varies in **HTTP status** depending on media type, whether failure happens at parse/validation/execute, and framework version. Some pre-execution rejections use 4xx; older GraphQL APIs may return HTTP 200 with `errors`. Follow your **real GraphQL-over-HTTP/framework contract** and test it, rather than asserting every depth violation returns one fixed HTTP code.

### 18.2. Do not reflect internal details

Never include in public responses:

- Full GraphQL documents containing variables or PII.
- Stack traces, non-public schema internals, database SQL, or query plans.
- Internal field names or sensitive permissions outside the public contract.
- Tenant IDs or unauthorized object data.
- Implementation or caching policy details that aid abuse.

`maxDepth` and `actualDepth` can be returned to clients in APIs with explicit contracts, depending on your threat model. When detail is unnecessary, return a stable code and message.

### 18.3. Structured audit and metrics

Minimized log event example:

```json
{
  "event": "graphql_query_rejected",
  "requestId": "req-demo-001",
  "operationKind": "query",
  "reason": "QUERY_DEPTH_LIMIT_EXCEEDED",
  "measuredDepth": 11,
  "policyMaxDepth": 8,
  "expandedFieldCount": 72,
  "accepted": false
}
```

Log `measuredDepth`/`expandedFieldCount` only if the analyzer actually computed them. Never emit placeholder values in production, and never log full queries containing sensitive data just to "enrich" metrics.

Useful metrics:

| Metric | Meaning |
|---|---|
| `graphql_request_total{result}` | Success vs. rejection rates. |
| `graphql_rejected_total{code}` | Rejection reason: depth, size, cost, authz. |
| `graphql_depth_observed` | Depth distribution of analyzed operations. |
| `graphql_complexity_estimate` | Cost estimate distribution per schema policy. |
| `graphql_expanded_fields` | Field occurrences after fragment expansion. |
| `graphql_operation_duration_ms` | p95/p99 execution latency. |
| `graphql_db_queries_per_operation` | N+1 / DB fan-out indicator. |
| `graphql_active_subscriptions` | Count of active subscriptions. |

Never use raw query text, variables, user-supplied `operationName`, or arbitrary field strings as **metric labels**, due to high cardinality and PII exposure. Use normalized enums, error codes, and trusted operation IDs.

### 18.4. Meaningful alerts

- Sudden spike in depth rejections: possible abuse or a newly deployed inefficient client query.
- Rising complexity while depth stays flat: inspect aliases, lists, and heavy resolvers.
- High p99 latency: check N+1 queries, backend hotspots, and query shapes.
- High validation error rate: incompatible clients or schema probing.
- Rule/plugin failing to execute after an upgrade: **fail closed** or fail health checks rather than silently allowing requests.

## 19. Case Study: GraphQL for an Org Chart

Suppose an HR platform exposes:

```graphql
type Query {
  organization(id: ID!): Organization
  user(id: ID!): User
}

type Organization {
  id: ID!
  name: String!
  departments(first: Int = 20): [Department!]!
}

type Department {
  id: ID!
  name: String!
  members(first: Int = 20): [User!]!
}

type User {
  id: ID!
  name: String!
  manager: User
  directReports(first: Int = 20): [User!]!
  department: Department
}
```

Users want to display an org chart; multiple relationships link `User` to `User`, or `User → Department → members → User`.

### 19.1. Valid query that can grow too deep

```graphql
query OrganizationPeople {
  organization(id: "org-1") {
    departments(first: 20) {
      members(first: 20) {
        manager {
          department {
            members(first: 20) {
              manager {
                id
              }
            }
          }
        }
      }
    }
  }
}
```

Under root = 1, the longest path is:

```text
organization (1)
  → departments (2)
    → members (3)
      → manager (4)
        → department (5)
          → members (6)
            → manager (7)
              → id (8)
```

Depth = 8. If policy allows depth 8, this operation **is not blocked by depth**. Yet the nested `departments`, `members`, and `members` lists can multiply cost dramatically.

### 19.2. Raising the depth limit alone does not solve the problem

If a client asks for depth 9 to add `manager.name`, raising the limit from 8 to 9 might fit the use case, provided you verify:

- Maximum values allowed for `departments(first)` and `members(first)`.
- Whether GraphQL complexity scoring multiplies by list cardinality.
- Whether DataLoader cuts DB roundtrips.
- Whether user/manager records belong to the same tenant and caller permissions.
- Whether aliases and operations per request are bounded.
- Whether the UI really needs all relationships loaded in one operation.

### 19.3. Redesigning around what the UI actually needs

Instead of one deep query, the UI can fetch:

```graphql
query DepartmentOverview($orgId: ID!) {
  organization(id: $orgId) {
    id
    name
    departments(first: 20) {
      id
      name
    }
  }
}
```

When the user selects a department, the client runs another operation:

```graphql
query DepartmentMembers($id: ID!) {
  department(id: $id) {
    id
    name
    members(first: 20) {
      id
      name
      manager { id name }
    }
  }
}
```

To use the second query, the actual schema needs `Query.department(id: ID!)`; that is an **intentional API design change**, not assumed to exist in the initial schema.

Benefits: the UI loads data incrementally on interaction, pagination and caching become straightforward, deep fan-out vanishes, and cost is easy to measure per operation.

### 19.4. Controlling HR data access

Even a depth-2 operation `user { salary }` is a violation if the caller is unauthorized to view salaries. Depth constrains only **request structure**, not tenant, role, or field-level authorization. In this case study, read permissions for `manager`, `directReports`, and sensitive HR attributes must be enforced in resolvers or the data-access layer.


## 20. Query Depth Limit Test Matrix

Tests should verify **structural counting**, **pre-resolver rejection timing**, and consistency across all transports.

| Group | Input/scenario | Expectation |
|---|---|---|
| Root scalar | `query { health }` | Depth 1 under root = 1 convention. |
| Root object + scalar | `viewer { id }` | Depth 2. |
| Nested object | `viewer { team { owner { id } } }` | Depth 4. |
| Sibling fields | `viewer { id name }` | Depth 2, siblings do not stack. |
| Aliases | `a: user { id }`, `b: user { id }` | Depth 2; field occurrences increase. |
| Named fragment | Fragment with nested selection | Full field depth counted through spread. |
| Fragment reuse | One fragment spread multiple times | Not counted only once across all occurrences. |
| Inline fragment | `... on User` containing selection | Fragment not counted as a Field. |
| Nested fragment spreads | Fragment A spreads B | Selections expanded at proper depth context. |
| Fragment cycle | A spreads B, B spreads A | GraphQL validation rejects; never hangs. |
| Missing fragment | Spread references undefined fragment | Standard validation rejects. |
| Unknown field | Field absent from schema | Standard validation rejects. |
| Missing argument | Field missing required arg | Standard validation rejects. |
| Invalid selection | Scalar field has subselection | Standard validation rejects. |
| `@include` | Variable disables deep branch | Static depth still counts worst-case. |
| `@skip` | Variable skips deep branch | Static depth still counts worst-case. |
| Type condition | Inline fragment for another runtime type | Static policy still counts branch. |
| Boundary | Depth equals `maxDepth` | Allowed if other budgets pass. |
| Over limit | Depth = `maxDepth+1` | Rejected before execute. |
| Alias fanout | Hundreds of shallow aliases | Rejected by alias/expanded-field/cost limit. |
| Oversized list | `first: 100000` | Argument quota rejects despite low depth. |
| Large variables | `first: $n` with huge n | Variable-dependent limit rejects. |
| Nested lists | `teams → members` | Complexity accounts for fanout. |
| Multi-operation | Document has 2 named operations | Checks the exact `operationName` executed. |
| Missing operationName | Multi-operation document | Rejected for ambiguity. |
| Persisted query | Document loaded by hash | Same depth/cost policy and cache version. |
| HTTP batch | Multiple operations in one request | Per-operation + aggregate budgets. |
| Introspection | Multi-level `__schema`/`ofType` | Explicit policy/tooling allowlist, no broad bypass. |
| Mutation | Low depth but heavy action | Separate authz/quota/transactions. |
| Subscription | Event streaming subscription | Depth + active-connection/event budgets. |
| Federation | Gateway and subgraph | Edge checks + downstream budgets. |
| Oversized source | Many bytes/tokens in document | Capped before expensive parse/validate. |
| Excessive spreads | Heavy fragment reuse | Expanded-field/time budgets. |
| Analyzer failure | Hook/plugin throws or is skipped | Fail closed, alert, do not execute. |
| Cross-tenant ID | Depth-2 request for another's resource | Field/object authorization denies. |
| SQL sink | GraphQL string passed into DB | Parameterization independent of depth. |
| Errors/logs | Query contains sensitive input | No raw query/variables/stack trace leaked. |

### 20.1. GraphQL.js unit test: field depth

Example using `measureOperationDepth` and `QueryBudgetError` defined in Section 8.

```ts
import assert from "node:assert/strict";
import {
  buildSchema,
  getOperationAST,
  parse,
  validate,
} from "graphql";

const schema = buildSchema(`
  type Query {
    viewer: User
    user(id: ID!): User
  }
  type User {
    id: ID!
    name: String!
    team: Team
    manager: User
  }
  type Team {
    id: ID!
    name: String!
    owner: User
  }
`);

function checkedDepth(
  source: string,
  maxDepth = 8,
  maxExpandedFields = 300
) {
  const document = parse(source);
  const errors = validate(schema, document);
  assert.equal(errors.length, 0);

  const operation = getOperationAST(document);
  assert.ok(operation);

  return measureOperationDepth(document, operation, {
    maxDepth,
    maxExpandedFields,
  });
}

const shallow = checkedDepth(`
  query Shallow {
    viewer { id name }
  }
`);
assert.equal(shallow.maxDepth, 2);

const nested = checkedDepth(`
  query Nested {
    viewer {
      team {
        owner { id }
      }
    }
  }
`);
assert.equal(nested.maxDepth, 4);

const reused = checkedDepth(`
  query Reuse {
    first: user(id: "a") { ...UserName }
    second: user(id: "b") { ...UserName }
  }

  fragment UserName on User {
    id
    name
  }
`);
assert.equal(reused.maxDepth, 2);
assert.equal(reused.expandedFields, 6);

const inline = checkedDepth(`
  query Inline {
    viewer {
      ... on User {
        team { owner { id } }
      }
    }
  }
`);
assert.equal(inline.maxDepth, 4);

assert.throws(
  () => checkedDepth(`
    query TooDeep {
      viewer { manager { manager { id } } }
    }
  `, 3),
  (error: unknown) =>
    error instanceof QueryBudgetError &&
    error.code === "QUERY_TOO_DEEP"
);
```

`expandedFields = 6` because two root `user` aliases each include `id` and `name` via the spread: `2 + 2×2 = 6`. This counts field occurrences after fragment expansion, **not DB call count**.

### 20.2. Fragment cycles and unknown fields must be rejected by validation

```ts
const cyclic = parse(`
  query Cyclic {
    viewer { ...A }
  }
  fragment A on User {
    manager { ...B }
  }
  fragment B on User {
    manager { ...A }
  }
`);

assert.ok(validate(schema, cyclic).length > 0);

const unknown = parse(`
  query InvalidField {
    viewer { secretInternalField }
  }
`);

assert.ok(validate(schema, unknown).length > 0);
```

Never invoke a depth walker to "patch up" an invalid GraphQL document. Every syntax, schema, and fragment-cycle error must be blocked **before execution**.

### 20.3. Static depth with directives

```ts
const conditional = checkedDepth(`
  query Conditional($include: Boolean!) {
    viewer {
      manager @include(if: $include) {
        team {
          owner { id }
        }
      }
    }
  }
`);

assert.equal(conditional.maxDepth, 5);
```

The static analyzer still counts `manager` even when the runtime variable is `false`. If a product chooses different logic, document caching, versioning, and tests clearly so one preflight check cannot under-measure another execution.

### 20.4. Checking the right `operationName`

```ts
const multi = parse(`
  query Summary {
    viewer { id }
  }
  query Detailed {
    viewer {
      manager {
        manager { id }
      }
    }
  }
`);

assert.equal(validate(schema, multi).length, 0);

const summary = getOperationAST(multi, "Summary");
const detailed = getOperationAST(multi, "Detailed");

assert.ok(summary);
assert.ok(detailed);

const limits = { maxDepth: 8, maxExpandedFields: 300 };
assert.equal(
  measureOperationDepth(multi, summary, limits).maxDepth,
  2
);
assert.equal(
  measureOperationDepth(multi, detailed, limits).maxDepth,
  4
);
assert.equal(getOperationAST(multi), null);
```

The critical point is using **the same `operationName`** for both preflight and execute. Never measure the first operation and run the second.

### 20.5. Expanded-field budget catches shallow-but-wide queries

```ts
const manyAliases = parse(`
  query Repeated {
    a: user(id: "a") { id }
    b: user(id: "b") { id }
    c: user(id: "c") { id }
  }
`);

assert.equal(validate(schema, manyAliases).length, 0);
const operation = getOperationAST(manyAliases);
assert.ok(operation);

assert.throws(
  () => measureOperationDepth(manyAliases, operation, {
    maxDepth: 3,
    maxExpandedFields: 5,
  }),
  (error: unknown) =>
    error instanceof QueryBudgetError &&
    error.code === "QUERY_TOO_MANY_FIELDS"
);
```

This query has depth 2, yet `expandedFields = 6` exceeds the budget of 5. This illustrates why depth limits alone are not enough.

### 20.6. Testing zero resolver calls on rejection

An integration test should put a counter in a resolver, send an **overly deep query through the real endpoint**, and verify:

```ts
let resolverCalls = 0;

// Pseudocode test harness, not a runnable standalone server.
const resolvers = {
  Query: {
    viewer: () => {
      resolverCalls += 1;
      return demoUser;
    }
  }
};

// Send depth-exceeding request through the HTTP adapter/framework.
// After receiving QUERY_DEPTH_LIMIT_EXCEEDED:
assert.equal(resolverCalls, 0);
```

This is **pseudocode** and does not run standalone. End-to-end tests should also verify DB queries, outbound HTTP calls, logs/responses, and fail-closed behavior when plugins error out. An HTTP 400 status alone does not prove resolvers never ran.

### 20.7. Test every transport supported by the server

- HTTP POST body carrying query, variables, and operationName.
- HTTP GET if enabled.
- Persisted query/APQ lookup and registration.
- HTTP batching if enabled.
- WebSocket subscriptions if enabled.
- Gateway/federation/subgraph routes.
- Internal jobs invoking GraphQL execution directly.

Every execution path must enforce **equivalent controls** matching permissions and resource budgets. Never assume an "internal" entrypoint is trusted if producers can control documents.


## 21. Self-Assessment Exercises

### Exercise A — Counting depth per convention

```graphql
query Account {
  viewer {
    id
    team {
      owner {
        manager {
          name
        }
      }
    }
  }
}
```

**Question:** Under the root field = 1 convention, what is the max depth?

**Answer:** The longest path `viewer → team → owner → manager → name` has **5 fields**, so depth = 5. `id` is a sibling leaf at depth 2; depths across branches are not summed.

### Exercise B — Do fragments increase depth?

```graphql
query UserWithTeam {
  viewer {
    ...Details
  }
}

fragment Details on User {
  team {
    owner {
      id
    }
  }
}
```

**Question:** What is the depth? Why can't we just count braces in the operation?

**Answer:** `viewer → team → owner → id` gives depth = **4**. Named fragments merely hold selections expanded into the operation without creating an extra level. A checker inspecting only the operation without expanding `Details` would undercount.

### Exercise C — Why do shallow queries still overload servers?

```graphql
query TooMany {
  users(first: 100000) {
    id
  }
}
```

**Answer:** Depth is only 2, yet the list argument can request huge numbers of records. Enforce a `first` maximum, complexity/cost budgets, DB limits, and auth/rate quotas.

### Exercise D — Alias fanout

```graphql
query AliasFanout {
  a: user(id: "u-1") { id }
  b: user(id: "u-2") { id }
  c: user(id: "u-3") { id }
}
```

**Question:** If `maxDepth = 2`, would this query pass the depth check? What risk remains?

**Answer:** Yes, depth = 2 under the convention. However, aliases can trigger multiple resolver/DB reads. Enforce separate alias/expanded-field/cost limits.

### Exercise E — Skip `@include` branches?

```graphql
query MaybeDeep($show: Boolean!) {
  viewer {
    manager @include(if: $show) {
      manager {
        manager { id }
      }
    }
  }
}
```

**Question:** With `$show=false`, should a static depth checker count the branch?

**Answer:** Under this lesson's policy, **yes**. Static worst-case measures depth from the AST independently of variables, keeping caches and analyzers consistent. A variable-aware analyzer can also be designed, provided it measures accurately per execution and avoids cache mismatches.

### Exercise F — Do GraphQL variables prevent SQL injection?

A resolver receives `$name` typed as `String!` and concatenates `args.name` into a SQL string.

**Answer:** No. GraphQL variable parsing/typing does not replace **SQL prepared statements** in resolvers. Use bind parameters, validate field constraints, and enforce tenant scope.

### Exercise G — Two operations, only one measured

A request contains `Summary` (depth 2) and `Detailed` (depth 9). The framework executes `Detailed` while custom middleware measures `Summary`.

**Answer:** This is a check–execute mismatch. Select the exact operation via `operationName` and share the same document/schema/operation between preflight and execute; reject if the selected operation exceeds the threshold.

### Exercise H — Are persisted queries inherently safe?

The server caches documents by hash yet lets clients pass arbitrary `first` values.

**Answer:** No. A persisted document may have reviewed structure, yet variables can still drive up list sizes and cost. APQ is usually not a security allowlist; distinguish modes and keep enforcing authz and list quotas.

### Exercise I — Low-depth mutation

A resource-deletion mutation has response field `success`, depth 2.

**Answer:** Depth does not determine whether the user is allowed to delete. Enforce object-level authorization, tenant scope, concurrency/transactions, and idempotency as needed.

### Exercise J — Impact of `maxDepth = 8` in production

A team proposes `maxDepth = 8` for every GraphQL API without measuring workloads.

**Answer:** There is no universal threshold. Define the counting convention, measure legitimate query depth distributions, connection patterns, list/alias complexity, introspection/tooling needs, operation types, and role-based budgets; then pick and test thresholds.

### Exercise K — GraphQL fragment cycle

A depth-calculating AST helper is called before standard validation on a document where fragment A spreads B and B spreads A.

**Answer:** Risk of infinite recursion or wrong depth. Run **GraphQL standard validation** first while keeping a defensive fragment-cycle guard in the helper; reject on cycle instead of returning a fake depth.

### Exercise L — Federation

The gateway enforces max depth, yet another team's subgraph exposes a `recommendations` field running heavy DB queries.

**Answer:** Public depth limits do not fully capture backend cost. Enforce gateway complexity budgets, subgraph resolver quotas, backend timeouts, role/field authorization, per-field monitoring, and schema-change reviews.

## 22. Code Review Checklist: Query Depth Limits

### Context and counting definition

- [ ] Documented explicitly whether **root `Field` = depth 1** (or equivalent), defining leaf/field/fragment/alias rules.
- [ ] Identified all recursive relations, cyclic object relationships, or nested lists in the schema.
- [ ] Inventoried all GraphQL execution entrypoints: HTTP GET/POST, batch, persisted, WebSocket, gateway, workers.
- [ ] Selected `maxDepth` from legitimate workloads rather than copying a generic sample number.
- [ ] Tested named fragments, inline fragments, and fragment reuse in the depth analyzer.
- [ ] Handled fragment cycles and missing spreads via standard validation plus defensive guards.
- [ ] Measured the exact **executed `operationName`**, not blindly taking the first operation.
- [ ] Depth limit enforced **before executing any resolver** in the protected operation.
- [ ] Directives and type conditions evaluated under clear static/dynamic policies with regression tests.

### Complementary resource limits

- [ ] Quotas set for query source/body bytes, variables bytes, parser tokens/AST nodes, fragment count, and runtime memory/CPU.
- [ ] Independent caps on aliases, root fields, and expanded field occurrences where needed.
- [ ] Query complexity model incorporates field weights, list fanout, arguments/variables, and an appropriate threshold.
- [ ] List arguments like `first`/`limit` validated within bounds and enforced at the database.
- [ ] Input lists, filter ASTs, sorts, and search arguments have length and complexity caps.
- [ ] DataLoader/batching/caching used properly without replacing rate, page, or cost budgets.
- [ ] Database statement timeouts/connection pools, external API timeouts, response size quotas, and concurrency controls active.
- [ ] HTTP batches enforce per-operation and aggregate limits, or batching is disabled if unneeded.
- [ ] Subscriptions cap selection depth, active subscription count, event rate, backpressure, and lifetime.
- [ ] Expensive fields or report operations have dedicated permissions and job quotas.

### Protecting other trust boundaries

- [ ] Authentication and tenant identity constructed from verified sources, never raw variables.
- [ ] Resolvers enforce object-level and field-level authorization, even when accessed via aliases.
- [ ] Mutation actions enforce action-level permissions, transactions, and idempotency as needed.
- [ ] GraphQL variables are **never treated as SQL parameterization**; DB/LDAP/XPath/shell/template sinks are protected per context.
- [ ] Introspection/tooling cannot grant unlimited-depth bypasses via substrings or raw `operationName`.
- [ ] Persisted query caches key on schema/policy/analyzer versions so hashes cannot bypass validation.
- [ ] APQ registration and arbitrary source documents still pass through the same limits when permitted.
- [ ] Gateway, subgraphs, and backends enforce appropriate resource quotas and authz, never assuming the gateway alone protects everything.
- [ ] Role-based or allowlisted-operation exceptions rely on verified identity and approved documents, never client-chosen operation names.

### Errors, testing, and maintenance

- [ ] Depth/cost errors return stable codes without reflecting raw variables, SQL, stack traces, or non-public schema details.
- [ ] Metrics use normalized codes rather than high-cardinality labels like raw queries or `operationName`.
- [ ] Unit tests cover depth boundaries, siblings, aliases, named/inline fragments, reuse, cycles, and directives.
- [ ] Integration tests verify **`resolverCalls = 0`** when operations are rejected in preflight.
- [ ] Tests cover variable/list bounds, nested list fanout, and query cost at low depth.
- [ ] Tests cover actual request batching, persisted/HTTP/WebSocket paths if supported.
- [ ] Regression tests run when adding schema relationships, plugins/subgraphs, or upgrading GraphQL libraries.
- [ ] When depth analyzers/plugins fail or fail to register, **fail closed** and alert operations.
- [ ] Monitor p95/p99 latency, DB calls, depth/cost rejection rates, and false-positive reports.
- [ ] Never mark writing Step 4 as having run tests or academic QA; subsequent specialist verification rounds must follow the process.

## 23. Summary: Three Invariants to Uphold

1. **Depth must be measured accurately on the GraphQL AST.** Count `Field` nodes along the longest path across named and inline fragments; aliases do not add levels; standard GraphQL validation eliminates cycles beforehand. Document both threshold and counting rules.

2. **Never let an over-budget operation reach resolver execution.** Place depth/cost checks after parse/validation and before `execute`; handle `operationName`, persisted documents, batches, and all transports consistently. Fail closed rather than relaxing protections if a policy or hook fails.

3. **Depth is only one axis of a safety budget.** Large lists, aliases, expensive fields, N+1 queries, mutation side effects, backend load, and data permissions are not solved by a depth number alone. Combine list/complexity/rate/time/DB budgets with object/field authorization and parameterization at every downstream sink.

## Key Takeaways

**A query depth limit bounds GraphQL query structure, rejecting overly deep nested field paths before the server executes them.** It is especially valuable for schemas with recursive relationships such as `User.manager`, `Category.children`, or nested organization/member graphs. Even a syntactically valid, schema-valid document can overload resolvers and databases.

A reliable implementation measures the exact operation being executed, expands named and inline fragments, counts aliases as fields rather than levels, and never relies on regexes or brace counting. Yet **low depth does not imply low cost**: a `first: 100000` list or hundreds of aliases can still be expensive. Pair depth limits with query complexity, list quotas, rate/concurrency/timeouts, authorization, and monitoring.

Within **Injection Prevention**, keep the principle clear: **clients may select data within schema bounds, but must never create unbounded work or drive execution sinks without authorization**. Depth limits do not make SQL/NoSQL/LDAP/XPath/shell/templates safe; resolvers must still use sink-appropriate APIs, encoding, parameterization, and permission checks.

**Final invariant:** a GraphQL operation violating structural or resource policies **must never reach resolvers**, and an operation accepted for depth must still obey all cost limits, data permissions, and injection defenses at every processing step.
