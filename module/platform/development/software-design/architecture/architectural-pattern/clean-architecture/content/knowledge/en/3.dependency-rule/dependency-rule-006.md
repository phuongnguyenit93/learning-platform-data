# Identifying Transitive Dependencies and Cycles Between Packages or Modules

> **Chapter:** Dependency Rule
> **Module:** `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`
> **Context:** Applying Clean Architecture to separate business policies from UI, databases, and frameworks under the Dependency Rule. Spotting indirect dependency paths and dependency cycles helps design entities, use cases, boundaries, adapters, composition roots, and architectural tests before refactoring a system.

## Learning Objectives

After this lesson, learners can:

1. Represent relationships between packages/modules as a directed graph, distinguishing **direct dependencies**, **transitive dependencies**, and **cycles**.
2. Trace indirect dependency paths to detect cases where business code ultimately depends on a database, UI, or framework.
3. Find cycles by reading graphs, running DFS traversal, or identifying **strongly connected components (SCCs)**.
4. Distinguish cycles at the file, package, and architectural levels; choose cycle-breaking strategies compatible with the Dependency Rule.
5. Set up automated rules to prevent invalid dependency relationships from reappearing.

## 1. Reading Dependency Arrows Correctly

In this lesson, the notation **`A → B`** means **A depends on B**: A's source code requires data types, functions, interfaces, or components provided by B. The arrow goes **from consumer to provider**; it is not HTTP call direction or runtime data flow.

Treat the architecture as a directed graph:

- **Vertex:** a file, package, project, or module, depending on the analysis level.
- **Edge `A → B`:** A has a dependency relationship to B according to the metric being measured, such as source-code `import` or build-configuration `dependencies`.
- **Path:** a consecutive chain of edges; for example `A → B → C`.
- **Reachability:** from A, one can follow arrows to reach B.

Example of a valid dependency flow in Clean Architecture:

```mermaid
flowchart LR
    UI["HTTP Adapter"] --> UC["Application / Use Case"]
    UC --> DOMAIN["Domain / Entity"]
    DB["Database Adapter"] --> PORT["Repository Port (Application)"]
    UC --> PORT
    ROOT["Composition Root"] --> UI
    ROOT --> DB
    ROOT --> UC
```

The use case knows the `Repository Port` contract, while the database adapter implements that contract. The adapter depends on the inside; the use case does not need to import a concrete `SqlRepository` class.

**Dependency Rule:** Source-code-level dependencies must point toward inner business policies. Inner-circle policies must not know outer-circle details like controllers, ORMs, database drivers, or frameworks. Therefore, you must examine **the entire path**, not stop at one obvious `import` edge.

## 2. Direct Dependencies and Transitive Dependencies

Suppose we have the graph:

```mermaid
flowchart LR
    A["Module A"] --> B["Module B"]
    B --> C["Module C"]
    C --> D["Module D"]
```

| Relationship | How to identify | Meaning |
| --- | --- | --- |
| **Direct** | Edge `A → B` exists | A directly references elements of B. |
| **Transitive** | Path `A → B → C` of at least two edges exists | A does not necessarily import C directly, yet A can be affected by changes at a link in the chain. |
| **Cycle** | Path `A → … → A` of at least one edge exists | A dependency loop exists; modules in the loop cannot be arranged in a strict linear dependency order. |

In the figure above, `A → B` is direct; `A → C` and `A → D` are transitive. A transitive dependency is **not inherently wrong**: `HTTP Adapter → Use Case → Domain` is a normal indirect path. It becomes a problem when the path crosses a forbidden architectural boundary or creates hard-to-control change coupling.

### 2.1. Example: Domain Pulled Outward Through a "Shared" Package

Consider a tax-calculation system with three packages:

```text
src/
├── domain/
│   └── pricing.ts
├── shared/
│   └── tax.ts
└── infrastructure/
    └── runtime-config.ts
```

```typescript
// domain/pricing.ts
import { calculateTax } from "../shared/tax";

export function grossAmount(netMinor: number): number {
  return netMinor + calculateTax(netMinor);
}
```

```typescript
// shared/tax.ts
import { runtimeConfig } from "../infrastructure/runtime-config";

export function calculateTax(netMinor: number): number {
  return Math.round(netMinor * runtimeConfig.taxRateBasisPoints / 10_000);
}
```

```typescript
// infrastructure/runtime-config.ts
export const runtimeConfig = {
  taxRateBasisPoints: Number(process.env.TAX_RATE_BPS ?? 1000),
};
```

In `pricing.ts`, no line directly imports `runtime-config.ts`. Yet the actual graph is:

```mermaid
flowchart LR
    D["domain/pricing"] --> S["shared/tax"]
    S --> I["infrastructure/runtime-config"]
```

Thus, there exists the path **`domain → shared → infrastructure`**. Domain transitively depends on the environment configuration lookup mechanism. This can force testing pricing rules, running business logic in another context, or changing configuration handling to pull in infrastructure code. Naming a package `shared` does not guarantee it is independent of infrastructure; you must inspect its outgoing edges.

One fix is to pass the **input value needed by the business policy** into the domain function:

```typescript
// domain/pricing.ts
export function grossAmount(
  netMinor: number,
  taxRateBasisPoints: number
): number {
  const taxMinor = Math.round(netMinor * taxRateBasisPoints / 10_000);
  return netMinor + taxMinor;
}
```

```typescript
// application/quote-price.ts
import { grossAmount } from "../domain/pricing";
import type { TaxPolicyPort } from "./ports/tax-policy-port";

export class QuotePrice {
  constructor(private readonly taxPolicy: TaxPolicyPort) {}

  async execute(netMinor: number): Promise<number> {
    const rate = await this.taxPolicy.currentRateBasisPoints();
    return grossAmount(netMinor, rate);
  }
}
```

```typescript
// application/ports/tax-policy-port.ts
export interface TaxPolicyPort {
  currentRateBasisPoints(): Promise<number>;
}
```

```typescript
// infrastructure/env-tax-policy.ts
import type { TaxPolicyPort } from "../application/ports/tax-policy-port";

export class EnvTaxPolicy implements TaxPolicyPort {
  async currentRateBasisPoints(): Promise<number> {
    return Number(process.env.TAX_RATE_BPS ?? 1000);
  }
}
```

The composition root (initialization code in the outer circle) creates `new QuotePrice(new EnvTaxPolicy())`. Domain knows only the tax data passed in; application knows the `TaxPolicyPort` port; the infrastructure adapter implements that port.

The graph after fixing has the directions:

```text
application/quote-price → domain/pricing
application/quote-price → application/ports/tax-policy-port
infrastructure/env-tax-policy → application/ports/tax-policy-port
composition-root → application/quote-price
composition-root → infrastructure/env-tax-policy
```

The `domain → infrastructure` path is gone. Placing an interface in the **inner circle** and having an adapter in the **outer circle** implement it is an application of Dependency Inversion.

### 2.2. Three Questions When Encountering a Transitive Path

1. **Which layer is the target vertex in?** Is the destination domain/application or infrastructure/framework/UI?
2. **Is there a path from an inner circle to an outer circle?** For example, `domain → shared → database` or `application → utility → web-controller` both need investigation.
3. **Does the dependency path genuinely originate from production source code?** If it only appears in test fixtures, bundling configs, or runtime wiring at the composition root, evaluation may differ.

Detecting a transitive path is a step in identifying **architectural relationships**; it does not mean every change in C will necessarily force A to recompile. Actual impact depends on public APIs, packaging, and implementation details.

## 3. Dependency Cycles: Signs and Consequences

A **cycle** occurs when a module can follow dependency edges back to itself. Both a two-vertex loop `A → B → A` and a three-vertex loop `A → B → C → A` are cycles.

```mermaid
flowchart LR
    O["orders"] --> I["inventory"]
    I --> P["payments"]
    P --> O
```

Suppose:

- `orders` needs `inventory` to check availability.
- `inventory` imports `payments` code to decide whether to hold stock.
- `payments` imports `orders` to update the order.

This is **a cross-package cycle**, even if no single file has an `import` pointing directly back to itself.

Cycles blur responsibility boundaries: they make testing each module independently difficult, obscure initialization order, and make replacing one module in isolation hard. In some environments, import cycles can also cause initialization errors from uninitialized values; in others, the build still succeeds while coupling increases. **Do not conclude that a program will definitely fail at runtime just because a cycle exists.**

### 3.1. Small Cycles Can Also Hide in Intermediate Layers

```text
packages/orders/service → packages/payments/client
packages/payments/client → packages/shared/events
packages/shared/events → packages/orders/service
```

Looking for mutual imports inside one file is not enough. When intermediate links are added, the cycle still exists at the graph level.

### 3.2. Identifying via Strongly Connected Components

An **SCC** is a group of vertices where every vertex has a path to every other vertex in the group. For a directed graph:

- An SCC with **two or more vertices** always contains at least one cycle.
- An SCC with **one vertex** is a cycle if that vertex has a self-loop `A → A`.
- After collapsing each SCC into a single vertex, the resulting graph **is acyclic**; this makes it easy to spot tightly coupled clusters.

For example, `orders → inventory → payments → orders` forms an SCC containing all three packages. When reporting architectural errors, listing the SCC group and a concrete cycle path is usually more helpful than simply saying "1 cycle found".

### 3.3. File Cycles and Package Cycles Differ

One package with multiple files importing each other in a loop can still be **a single vertex** if the graph is evaluated at the package level. Conversely, a file in `orders` importing `payments` and another file in `payments` importing `orders` creates a cycle **between two packages**, even if no two files import each other symmetrically.

Therefore, before drawing conclusions, state the **unit of analysis**:

| Analysis level | Vertices represent | Suitable for |
| --- | --- | --- |
| File | `.ts`, `.java`, `.cs`... | Finding circular imports, specific initialization issues. |
| Source package/module | `domain`, `application`, `orders`... | Checking responsibility boundaries and the Dependency Rule. |
| Project/workspace package | Build packages or published libraries | Finding cycles in build configurations, obstacles to independent publishing. |

## 4. Collecting Accurate Dependency Data

To build the graph, define **which edges count**. A practical setup should at least distinguish:

| Relationship source | Include in graph? | Notes |
| --- | --- | --- |
| `import`, `export ... from`, `require` | Yes, for source-code graph | Re-exports can obscure the true dependency path. |
| `import type` / type references | Yes, when measuring source-level coupling | May be stripped from runtime JavaScript yet still binds APIs/types during development. |
| Dynamic `import()` | Record if the analyzer supports it | May represent a conditional runtime edge. |
| Declared dependencies in `package.json`, Gradle, Maven... | Yes, but in a **separate build/package graph** | Installed or resolved dependencies do not always imply a source-code import. |
| Calling via injected interface/port | Record interface declaration side and implementing adapters | Do not infer that application imports concrete adapter classes. |
| String reflection, plugin discovery, runtime config | Supplement when runtime analysis is needed | Static import scanners can miss these. |
| Test mocks, fixtures, generated files | Depends on goal, usually label separately | Avoid polluting production code rules with test-only dependencies. |

**Distinguish two notions of "transitive":** A package manager may report that package A pulls in library C because A depends on B and B declares a dependency on C. That is a **transitive install/build dependency**. When auditing Clean Architecture, observe **reference paths between source-code modules** and classify them by architectural boundaries. The two graphs can be related but do not substitute for one another.

Import or module-graph analyzers (such as tools for TypeScript, Java `jdeps`, or build-system dependency inspection utilities) help extract edges. No specific tool name is required: the minimum useful output is a **list of vertices and directed edges**, along with source file paths for inspecting violations.

## 5. Procedure for Finding Transitive Dependencies and Cycles

### Step 1 — Choose Boundaries and Normalize Module Names

For example, a repository has `packages/domain`, `packages/application`, `packages/adapters/http`, `packages/adapters/postgres`, and `apps/server`. Normalize every file to its owning module; relative imports and path aliases must resolve to the same canonical path.

### Step 2 — Build the Graph's Adjacency List

For each module A, record the modules A directly depends on. Drop self-edges A → A when analyzing across packages, but keep them when investigating at the file level.

```text
http-adapter: [application]
postgres-adapter: [application, domain]
application: [domain]
domain: []
composition-root: [http-adapter, postgres-adapter, application]
```

The example graph has no cycles and no path from domain to adapters. An adapter is allowed to know domain or application interfaces; the reverse direction is the issue to find.

### Step 3 — Compute Paths to Find Transitive Reachability

For each module in the inner circles, check whether it can reach any vertex in a **forbidden group**. BFS (breadth-first search) returns the shortest path by edge count, helping the fixer see intermediate links.

The TypeScript snippet below illustrates checking an **extracted graph**:

```typescript
type Graph = Record<string, string[]>;

function findPath(
  graph: Graph,
  source: string,
  target: string
): string[] | undefined {
  const queue: string[][] = [[source]];
  const visited = new Set<string>([source]);

  for (let i = 0; i < queue.length; i++) {
    const path = queue[i];
    const current = path[path.length - 1];
    if (current === target) return path;

    for (const next of graph[current] ?? []) {
      if (visited.has(next)) continue;
      visited.add(next);
      queue.push([...path, next]);
    }
  }
  return undefined;
}

const graph: Graph = {
  domain: ["shared"],
  shared: ["infrastructure"],
  infrastructure: [],
};

const path = findPath(graph, "domain", "infrastructure");
console.log(path?.join(" -> "));
// domain -> shared -> infrastructure
```

When `source !== target`, a returned path with **two elements** is direct; **three or more elements** is transitive. The function above finds a path between two distinct chosen vertices and does not detect cycles on its own when `source === target`: it immediately returns a length-0 path. Use a dedicated cycle algorithm in step 4.

When writing architecture tests, iterate over all domain/application vertices and search for paths to `infrastructure`, `framework`, or `web` per the design rule set. Report explicitly **source → intermediate steps → forbidden target**; a simple message like "domain depends on database" is not enough to locate the bug.

### Step 4 — Detect Cycles and Strongly Connected Components

Two common approaches:

- **Three-color DFS:** white (unvisited), gray (currently on traversal stack), black (finished). Seeing an edge from the current vertex to a **gray vertex** reveals a cycle; walk back up the stack to print the loop.
- **Tarjan or Kosaraju:** find all SCCs in `O(V + E)` time. For any SCC with multiple vertices (or one vertex with a self-loop), output the list of modules and a concrete loop inside it.

For finite graphs, **topological sorting** succeeds completely only if there are no cycles. It is useful as a quick check, though it does not identify which clusters need splitting; SCCs do.

### Step 5 — Compare Findings Against Boundaries and Re-Verify After Fixes

Classify each finding:

1. **Valid transitive path:** e.g., `http-adapter → application → domain`; keep as is.
2. **Transitive path opposing the Dependency Rule:** e.g., `domain → shared → postgres-adapter`; remove the link pulling policy outward.
3. **Cross-boundary cycle:** e.g., `application → infrastructure → application`; invert dependencies, extract contracts, or change coordination.
4. **Internal cycle:** inspect impact further; even without crossing Clean Architecture circles, it can signal components hard to change independently.

Re-run graph extraction **after modifying code**. Deleting one import line while another path to the adapter remains means the boundary is not yet restored.

## 6. Breaking Cycles While Preserving the Dependency Rule

Suppose `orders` calls `payments` to collect payment, and `payments` calls back to `orders` to update status:

```text
orders/service → payments/service
payments/service → orders/service
```

If both sides depend on each other's concrete service, we get a cycle and hard-to-test coupling. A common suitable design is to let a **use case orchestrate the workflow**, while core business logic keeps only its own policies:

```mermaid
flowchart TD
    ROOT["Composition Root"] --> CHECKOUT["Checkout Use Case"]
    CHECKOUT --> ORDER["Order Domain"]
    CHECKOUT --> PORT["Payment Gateway Port"]
    ADAPTER["Payment Provider Adapter"] --> PORT
    ROOT --> ADAPTER
```

Minimal example:

```typescript
// domain/order.ts
export interface Order {
  id: string;
  totalMinor: number;
}

export function canCheckout(order: Order): boolean {
  return order.totalMinor > 0;
}
```

```typescript
// application/payment-gateway.ts
export interface PaymentGateway {
  charge(orderId: string, amountMinor: number): Promise<boolean>;
}
```

```typescript
// application/checkout.ts
import { canCheckout } from "../domain/order";
import type { Order } from "../domain/order";
import type { PaymentGateway } from "./payment-gateway";

export class Checkout {
  constructor(private readonly paymentGateway: PaymentGateway) {}

  async execute(order: Order): Promise<boolean> {
    if (!canCheckout(order)) return false;
    return this.paymentGateway.charge(order.id, order.totalMinor);
  }
}
```

```typescript
// infrastructure/fake-payment-adapter.ts
import type { PaymentGateway } from "../application/payment-gateway";

export class FakePaymentAdapter implements PaymentGateway {
  async charge(_orderId: string, _amountMinor: number): Promise<boolean> {
    return true;
  }
}
```

```typescript
// bootstrap.ts: composition root
import { Checkout } from "./application/checkout";
import { FakePaymentAdapter } from "./infrastructure/fake-payment-adapter";

const checkout = new Checkout(new FakePaymentAdapter());
```

When swapping in the real adapter, `Checkout` and `Order` do not need to import concrete infrastructure classes. A production implementation would need payment results, idempotency, error handling, and appropriate state updates; this only models **dependency direction**.

If there is no single orchestrating use case, you can extract a **stable contract** in an appropriate circle or use **domain events** so other modules react without the emitter directly importing handlers. However, switching from direct calls to events **does not automatically** eliminate coupling: verify where the event lives, who owns its schema, and whether the publisher knows concrete consumers.

| Symptom | Resolution direction | What to verify |
| --- | --- | --- |
| `domain → shared → database` | Keep pure calculations in domain; move config or data access into ports/values passed from outside | After fixing, domain has no path to infrastructure. |
| `application ↔ adapter` | Place interface/port in application; adapter implements, composition root wires | Application imports no concrete adapter. |
| Two feature services call each other | Extract orchestration into a use case or extract an independent contract | Do not create a `common` package that imports both features back. |
| Cycle caused by shared data types | Move stable types or contracts to a module both depend on | The new module does not import the two consuming modules back. |
| Cycle caused by `index.ts` re-exports | Clarify public API boundaries and import only allowed modules | Re-check the dependency graph after editing barrel exports. |

**Do not "cure" a cycle by turning static imports into dynamic imports, service locators, or string class names just to silence the checker.** The true dependency relationship may remain and become harder to observe.

## 7. Setting Up Architecture Checks in CI

A useful check needs three components:

1. **Graph source:** scan imports/source references across main source code, resolve aliases, and map files to owning packages; retain edge-creating file paths.
2. **Policy:** define forbidden paths—for example, `domain` must not reach `application`, `adapters`, `framework`; `application` must not reach `adapters` or `framework`. Check both direct edges and transitive paths.
3. **Reporting:** list the minimal offending dependency path and cross-package SCCs/cycles. Fail CI on new violations.

Example rules in natural language:

```text
RULE-1: domain must not depend directly or transitively on application/adapters/framework.
RULE-2: application must not depend directly or transitively on adapters/framework.
RULE-3: no SCC may contain two or more top-level packages.
RULE-4: every adapter communicates with use cases via contracts in an inner circle.
```

Depending on the system, a "forbid all cycles" rule may be applied at the **architectural package** level rather than every file; do not equate mutually referencing types inside one package with cross-boundary cycles that carry higher risk.

To make reports actionable, do not just print "RULE-2 failed"; print:

```text
RULE-2 FAILED
application/checkout
  -> shared/telemetry
  -> adapters/postgres

Edge to inspect first: shared/telemetry -> adapters/postgres
```

If the system is split into multiple publishable packages, run a separate check on the **package/build dependency graph**. That catches build cycles even when source import scanners cannot observe them.

## 8. Practice Exercise with Solution

Given the following package dependency graph (each line lists the vertices that the left-hand package depends on):

```text
web:         [application]
application: [domain, shared]
domain:      []
shared:      [infra]
infra:       [application]
```

Tasks:

1. Name one direct dependency and one transitive dependency starting from `application`.
2. Identify the SCC containing a cycle, and write out at least one cycle path.
3. Under the Dependency Rule, which package is causing `application` to depend on infrastructure, even though application does not import infra directly?
4. Propose a refactoring direction, then redraw the relevant edges.

**Self-check hint before viewing the answer:** Start from `application → shared`, then follow outgoing edges from `shared` and `infra`.

<details>
<summary><strong>Answer and Explanation</strong></summary>

1. `application → domain` is direct. `application → shared → infra` is transitive.
2. `application → shared → infra → application` is a cycle. The SCC consists of three vertices: `application`, `shared`, `infra`. `web` and `domain` are not in this SCC.
3. The `shared → infra` edge pulls `application` to infrastructure; meanwhile, the `infra → application` edge closes the loop. Renaming `shared` alone will not solve the problem.
4. If `shared` uses the database to look up a value, move the lookup contract to `application/ports/value-source`. Let `infra` implement the port; application consumes the port via injection, and any remaining utilities in shared perform pure work only. The desired graph can be:

    ```text
    web → application
    application → domain
    application → shared-pure
    infra → application
    composition-root → infra
    composition-root → application
    ```

   There is no longer `application → infra` and no longer the `application → shared → infra → application` cycle. Re-run graph checks to ensure no other indirect path exists.

</details>

## 9. Pull Request Review Checklist

- [ ] Confirmed clearly that arrow `A → B` means **A depends on B**, consistent at file/package/project level.
- [ ] Inspected **transitive paths** from domain/application to external modules, not only direct imports.
- [ ] Identified SCCs and concrete cycle paths, including cycles of three or more packages.
- [ ] Separated source-code graph, build graph, and runtime relationships during analysis, avoiding conclusions from an incomplete source.
- [ ] When extracting interfaces/ports, contracts sit in the inner circle, while adapters and composition roots sit in the outer circle.
- [ ] After edits, the graph has no forbidden paths or cross-boundary SCCs; CI has rules to catch regressions.

**Key takeaway:** To protect the Dependency Rule, ask not only "who does this module import?" but also **"from this module, if I follow every arrow, who can I eventually reach?"**. Transitive paths reveal indirect coupling; cycles reveal modules coupling back to one another. Both must be analyzed at the **right graph level** and **right architectural boundaries**.
