# Dependencies, Cycles, and Responsibility Concentration

## 1. Lesson Objectives

In the **Quality Metrics** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we explore how to use measurements of **dependencies**, **dependency cycles**, and **responsibility concentration (cohesion)** to spot areas of source code that may be hard to understand, hard to test, or hard to change.

The module aims to **understand the properties that determine whether source code is reliable, understandable, and easy to change**. Metrics help raise questions and track trends, without automatically pronouncing a design "good" or "bad." To interpret them accurately, you must define the **unit of measurement**, **dependency direction**, **data scope**, and **why a component exists**.

After this lesson, you will be able to:

- Explain **fan-in**, **fan-out**, incoming/outgoing dependency counts, and dependency instability metrics.
- Identify **cycles** in directed graphs, distinguishing class-level, package-level, and artifact-level cycles.
- Analyze **cohesion** (responsibility concentration) via behavioral groups and reasons to change, rather than relying only on method count or an LCOM score.
- Read, compare, and verify metrics before and after an architectural change.
- Use a Java 17 example to compute metrics on a small package graph and write JUnit 5 tests checking cyclic vs. acyclic cases.
- Propose design improvements grounded in **real risk**, rather than chasing scores.

## 2. Why Measure Relationships Between Code Parts?

Suppose a team maintains a commerce application with these components:

- **domain:** business concepts and rules.
- **application:** orchestrates use cases and defines required ports.
- **adapter:** implements ports using databases or external services.
- **web:** handles requests and returns responses.
- **bootstrap:** wires concrete implementations at startup.

A small edit to a data type in `domain` may require updates in several other places. That is not necessarily a flaw: other layers **need** to know the domain model. Conversely, if `domain` imports JDBC classes or an HTTP framework, an infrastructure upgrade can ripple into the core business logic—a clear sign worth investigating.

Dependency metrics help answer:

1. **Who depends on whom?** Which parts have many dependents, and which know about many external details?
2. **Are there circular dependency paths?** Can a part be isolated, built, tested, or replaced independently?
3. **Does a component hold cohesive responsibilities?** Or are unrelated reasons to change bundled together?
4. **Which areas carry high change-propagation risk?** Where should reviews, tests, or boundary splits focus?

These questions are far more useful than asking "How do we drive every metric to 0?".

## 3. Dependency Graphs Are the Foundation of Measurement

We represent structure as a **directed graph**:

- **Node (vertex):** a class, package, build module, or service—pick *one consistent type* per measurement.
- **Directed edge** `A -> B`: component `A` **depends on** component `B` per the chosen measurement rule.
- **Path:** a dependency chain, such as `web -> application -> domain`.
- **Cycle:** a directed path returning to its starting node, such as `application -> adapter -> application`.

```mermaid
flowchart LR
    W[web] --> A[application]
    A --> D[domain]
    X[adapter] --> A
    X --> D
    B[bootstrap] --> W
    B --> A
    B --> X
```

In this diagram, `application` depends on `domain`, while `adapter` depends on `application` to implement its contracts. At runtime, an application object can invoke methods on an injected adapter instance; **runtime call direction** does not mean `application` source code must **import adapter classes**.

### Measurement Scope Must Be Defined First

The same system admits multiple valid graphs:

| Node unit | Example dependency edge | Suitable for observing |
| --- | --- | --- |
| **Class** | Class A has a field, parameter, or call using Class B | Class-level coupling, risk of classes knowing too many types |
| **Package** | At least one class in package A uses a class in package B | Package boundaries, dependency direction across responsibility groups |
| **Build module/artifact** | Artifact A declares or uses Artifact B | Isolation and build/release cost |
| **JPMS named module** | A declares `requires B` | Module-path contracts and cross-module visibility |
| **Service** | Service A makes HTTP or messaging calls to Service B | Operational dependencies and distributed deployment risks |

A finding like "package A has fan-out 4" **cannot** be compared directly to "class X has fan-out 4" because they use different units. Likewise, declared build dependencies differ from compiled class links or runtime HTTP calls.

To track trends, keep **node definition, edge definition, source packages, data source, and tool version** identical across measurements.

## 4. Fan-In, Fan-Out, and the Meaning of Dependency Direction

In a directed graph, for a node `P`:

- **Fan-in(P):** number of **distinct nodes** with a direct edge pointing **into P**.
- **Fan-out(P):** number of **distinct nodes** to which `P` has a direct edge pointing **outward**.

In this lesson, we count **unique dependent nodes**: if package A has 12 classes using package B, the package graph still holds **one edge `A -> B`**. Other tools may count individual type references or participating classes and produce different numbers.

Using the five-package graph from Section 3:

| Package | Packages depending on it | Fan-in | Packages it depends on | Fan-out |
| --- | --- | ---: | --- | ---: |
| `domain` | `application`, `adapter` | **2** | None | **0** |
| `application` | `adapter`, `web`, `bootstrap` | **3** | `domain` | **1** |
| `adapter` | `bootstrap` | **1** | `application`, `domain` | **2** |
| `web` | `bootstrap` | **1** | `application` | **1** |
| `bootstrap` | None | **0** | `web`, `application`, `adapter` | **3** |

**Non-mechanical interpretation:**

- `domain` having higher fan-in than fan-out makes **sense** if it models stable concepts needed by many layers.
- `bootstrap` having high fan-out occurs because it must know concrete implementations to wire them. That is the **composition root's job**, not immediately a flaw.
- `application` has multiple dependents: changing its API carries broad potential impact, requiring compatibility care and strong tests.
- `adapter` depends on two other packages because it needs both application contracts and domain types. That count alone does not indicate flawed adapter design.

### Afferent and Efferent Coupling

In some package-level measurement models, you encounter:

- **Afferent coupling (Ca):** degree to which **external components depend on** the package.
- **Efferent coupling (Ce):** degree to which **components inside the package depend outward**.

Common definitions/implementations of `Ca` and `Ce` often **count participating classes**, not neighboring packages. Therefore, **package-level fan-in/fan-out** in the table above is a simplified graph metric and **not automatically identical** to `Ca`/`Ce` values reported by other tools. Compare numbers only when counting definitions match.

High fan-in indicates "many places know about P," while high fan-out indicates "P knows about many other things." Both need context: an orchestrator may legitimately touch multiple integration ports; a widely used value type can have high fan-in while staying simple.

## 5. Dependency Instability Ratio: Useful Yet Easy to Misinterpret

A metric commonly used in package analysis is:

\[
I = \frac{Ce}{Ca + Ce}
\]

Where `Ca` and `Ce` must be computed under the **same coupling definition** across the same analysis scope. When the sum exceeds 0, the ratio ranges from `0` to `1`:

- **Near 0:** more external components depend on the package than it depends outward; changing its contract may affect many consumers.
- **Near 1:** the package depends heavily outward with few dependents; it may be exposed to changes in the components it uses.
- **No edges:** `Ca = Ce = 0`, making `0/0` **undefined**. Never quietly fill in `I = 0` or `I = 1` to turn "no connection data" into a stability conclusion.

The word **"instability"** in the metric name describes **dependency structure**, not bug frequency, actual churn speed, or service uptime.

To illustrate on the **simple package graph** in Section 4, we can define a similar ratio:

\[
I_{\text{graph}}(P) =
\frac{\operatorname{fanOut}(P)}
{\operatorname{fanIn}(P) + \operatorname{fanOut}(P)}
\]

This is an **illustrative metric using package node degrees**, not to be mistaken for standard `Ca`/`Ce` output across all tools. From Section 4's table:

| Package | Fan-in | Fan-out | `I_graph` |
| --- | ---: | ---: | ---: |
| `domain` | 2 | 0 | **0.00** |
| `application` | 3 | 1 | **0.25** |
| `adapter` | 1 | 2 | **0.67** (rounded) |
| `web` | 1 | 1 | **0.50** |
| `bootstrap` | 0 | 3 | **1.00** |

There is no reason to "fix" `bootstrap` to `I_graph = 0.5` just because 1.00 looks extreme. Its job is depending on implementations to assemble the system. The metric prompts the question **"is this package depending on what its role requires?"**, rather than giving the answer.

### Do Not Confuse Direction of Causation

If splitting a module properly lowers fan-out, that change **may** narrow blast radius—yet the lower number alone does not prove correctness or performance improved. Conversely, introducing an abstraction can add a dependency edge while **reducing reliance on volatile technology**. Boundary quality matters more than raw edge counts.

## 6. Dependency Cycles: A Different Risk From Dependency Count

A graph `A -> B -> C -> A` contains a **cycle** because a directed path returns to its starting node. Cycles can appear at multiple levels:

- **Class:** classes calling or holding type references to each other.
- **Package:** a closed dependency loop across packages.
- **Build module:** subprojects requiring each other circularly, potentially preventing the build tool from ordering builds.
- **Service/runtime:** services calling each other to complete one operation, risking cascading failures when one is unavailable.

A package cycle is worth investigating because **edits in one package can ripple across the entire group**. However, it **does not automatically imply** thread deadlocks or stack overflows: runtime failures depend on call behavior, synchronization, and actual state. Nor is a cycle between data types always a bug; evaluate responsibility boundaries and impact.

### One Wrong Edge Introduces a Cycle

Initially:

```text
application --> domain
adapter     --> application, domain
```

If someone makes `application` instantiate `JdbcOrderRepository` directly in `adapter`, the graph gains edge `application -> adapter`:

```mermaid
flowchart LR
    A[application] --> X[adapter]
    X --> A
    A --> D[domain]
    X --> D
```

Now `application` and `adapter` belong to the same multi-node **strongly connected component (SCC)**: from any node in the group, you can follow directed edges to any other node and return.

An SCC with two or more nodes contains a cycle. **A single-node SCC** also forms a cycle if that node has a **self-loop**. To gauge the scope of entangled components that cannot easily be separated, SCCs are more informative than merely checking "at least one cycle exists."

### Resolving by Responsibility

In this example, instead of letting `application` know `JdbcOrderRepository`:

1. Define an `OrderReader` interface within `application` or a contract `application` is allowed to depend on.
2. Have `JdbcOrderRepository` in `adapter` **implement** that interface.
3. Pass the concrete instance into the service via constructor or dependency injection in `bootstrap`.
4. Verify again: `adapter -> application` remains valid, while `application -> adapter` is gone.
5. Run behavioral and architectural tests; removing a cycle **does not automatically guarantee** use cases behave right.

A bad way to "lower the metric" is using reflection or class-name strings to hide imports while `application` logic still relies on `adapter`. Static graphs lose an edge, yet design coupling and change risk remain.

## 7. Responsibility Concentration (Cohesion): Look at Reasons to Change

**Cohesion** describes how closely the elements inside a class or module **serve one clear, unified purpose**. A cohesive class groups data and behaviors contributing to one expressible responsibility, rather than acting as a grab bag of unrelated utilities.

Consider this utility class mixing two unrelated policy groups:

```java
// Example of low responsibility cohesion.
public final class ShopHelpers {
    private ShopHelpers() {}

    public static long feeVnd(long subtotalVnd) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }
        return subtotalVnd >= 500_000 ? 0 : 30_000;
    }

    public static String normalizeContactName(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return name.strip();
    }
}
```

A product team may update the **free-shipping threshold** without ever touching **contact-name normalization**. Because these two policies change for different reasons, they belong in **two separate responsibilities**:

```java
// ShippingFeePolicy.java
public final class ShippingFeePolicy {
    public long feeVnd(long subtotalVnd) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }
        return subtotalVnd >= 500_000 ? 0 : 30_000;
    }
}
```

```java
// ContactNameNormalizer.java
public final class ContactNameNormalizer {
    public String normalize(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return name.strip();
    }
}
```

These are **two replacement classes** for the old `ShopHelpers`, not a call to spin up a new class for every tiny method. If two simple calculations truly belong to one shared domain concept, keeping them together makes sense. What matters is **reason to change**, not an arbitrary method-count limit.

### Two Practical Signs About Responsibilities

**1. Disconnected method clusters:** some methods only touch shipping fields while others only touch contact-profile fields, without serving a unified class goal.

**2. Change history driven by unrelated causes:** the same class is repeatedly edited for unrelated requests (pricing, email, permissions, persistence). This can signal mixed responsibilities, though it could also be a **composition root** or orchestrator coordinating multiple steps. Inspect both class purpose and change context.

"Single responsibility" does not mean "every class has only one method." A domain aggregate can hold multiple methods protecting **one shared set of invariants**; splitting them mechanically weakens encapsulation.

## 8. Cohesion Metrics: LCOM and Known Limitations

Some tools compute **LCOM — Lack of Cohesion of Methods**. LCOM variants measure how methods share instance fields or connect to one another; **there is no single LCOM formula implemented identically across all tools**.

Depending on the variant, high LCOM often signals **clusters of methods with weak links through shared state**. Yet concluding "high LCOM guarantees a class has too many responsibilities" lacks sufficient basis.

Misleading cases:

- A class with **only pure static methods** has no instance fields; field-sharing LCOM poorly reflects whether those functions belong to one domain concept.
- A **data transfer object** holding fields, or a `record` with accessors, should be judged by its value-carrying purpose.
- A **controller/facade** coordinating multiple use cases may share few instance fields while still having a clean boundary.
- A "god class" whose every method reads a `logger` or `config` field can look cohesive under field-sharing formulas despite mixing unrelated responsibilities.

Therefore, when using LCOM:

1. Specify the tool's exact **variant, scope, and interpretation**.
2. Evaluate **class naming, method clusters, invariants, and reasons to change** alongside it.
3. Do not compare scores across tools or versions using different formulas.
4. Do not enforce one threshold across all classes without distinguishing DTOs, adapters, services, domain aggregates, or generated code.

**Cohesion is a domain-meaningful design property**, whereas LCOM is a structural signal pointing out where to read closely.

## 9. Java 17 Example: Computing Metrics and Detecting Cycles on a Small Graph

To see how measurements work, let's build an illustrative utility taking a **package** dependency graph as `Map<String, Set<String>>`:

- Keys are package names included in the measured scope.
- Values are the **set of packages that the key directly depends on**.
- Every target node must exist as a key; blank names or `null` elements are disallowed.
- Each directed edge between two packages is counted once.
- Output reports fan-in, fan-out, `I_graph`, and a flag indicating whether the graph has a cycle.

This is an **educational utility operating on a prepared graph**, **not a bytecode analyzer or repository scanner**. For large systems, dedicated architecture tools gather graph inputs and identify SCCs efficiently.

### 9.1. Implementing the Metric Computation

```java
// PackageGraphMetrics.java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.OptionalDouble;
import java.util.Set;

public final class PackageGraphMetrics {
    private PackageGraphMetrics() {}

    public record NodeMetric(
            int fanIn, int fanOut, OptionalDouble instability) {}

    public record Report(
            Map<String, NodeMetric> nodes, boolean hasCycle) {}

    public static Report analyze(Map<String, Set<String>> dependencies) {
        Map<String, Set<String>> graph = normalize(dependencies);
        Map<String, Integer> incoming = new HashMap<>();
        for (String node : graph.keySet()) {
            incoming.put(node, 0);
        }
        for (Set<String> targets : graph.values()) {
            for (String target : targets) {
                incoming.merge(target, 1, Integer::sum);
            }
        }

        Map<String, NodeMetric> metrics = new HashMap<>();
        for (var entry : graph.entrySet()) {
            int fanIn = incoming.get(entry.getKey());
            int fanOut = entry.getValue().size();
            int total = Math.addExact(fanIn, fanOut);
            OptionalDouble instability = total == 0
                    ? OptionalDouble.empty()
                    : OptionalDouble.of((double) fanOut / total);
            metrics.put(
                    entry.getKey(),
                    new NodeMetric(fanIn, fanOut, instability));
        }
        return new Report(Map.copyOf(metrics), hasCycle(graph));
    }

    private static Map<String, Set<String>> normalize(
            Map<String, Set<String>> input) {
        Objects.requireNonNull(input, "input");
        Map<String, Set<String>> result = new HashMap<>();
        for (var entry : input.entrySet()) {
            String node = Objects.requireNonNull(entry.getKey(), "node");
            if (node.isBlank()) {
                throw new IllegalArgumentException("node must not be blank");
            }
            Set<String> targets = Set.copyOf(
                    Objects.requireNonNull(entry.getValue(), "targets"));
            for (String target : targets) {
                if (!input.containsKey(target)) {
                    throw new IllegalArgumentException(
                            "unknown dependency target: " + target);
                }
            }
            result.put(node, targets);
        }
        return Map.copyOf(result);
    }

    private static boolean hasCycle(Map<String, Set<String>> graph) {
        Map<String, Integer> state = new HashMap<>();
        for (String node : graph.keySet()) {
            if (state.getOrDefault(node, 0) == 0
                    && visit(node, graph, state)) {
                return true;
            }
        }
        return false;
    }

    private static boolean visit(
            String node,
            Map<String, Set<String>> graph,
            Map<String, Integer> state) {
        state.put(node, 1); // Visiting (on current DFS path).
        for (String target : graph.get(node)) {
            int next = state.getOrDefault(target, 0);
            if (next == 1 || (next == 0 && visit(target, graph, state))) {
                return true;
            }
        }
        state.put(node, 2); // All outgoing edges explored.
        return false;
    }
}
```

**Understanding the algorithm:**

- `fanOut` equals the size of a node's target set.
- `fanIn` increments by 1 for each target of every directed edge.
- When there are no incoming or outgoing edges, return `OptionalDouble.empty()` instead of defaulting the ratio to 0.
- DFS marks `state = 1` for nodes currently on the active traversal stack and `state = 2` for completed nodes. Reaching a `state = 1` node proves a **back edge in the directed dependency chain**.

For an in-memory graph with `V` vertices and `E` edges, degree counting and DFS take **`O(V + E)`** time and **`O(V + E)`** extra space for defensive copies and visit states. Recursive DFS can overflow the stack on extremely deep graphs; this example is built for small graphs, not a production analyzer for arbitrary scale.

This algorithm returns **cycle present or absent**, without listing individual SCCs. When you need to know **which packages are locked together**, use Tarjan's or Kosaraju's algorithm or features built into architecture analysis tools.

### 9.2. JUnit 5 Tests for Metrics and Cycles

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

class PackageGraphMetricsTest {
    private static Map<String, Set<String>> validGraph() {
        return Map.of(
                "domain", Set.of(),
                "application", Set.of("domain"),
                "adapter", Set.of("application", "domain"),
                "web", Set.of("application"),
                "bootstrap", Set.of("web", "application", "adapter"));
    }

    @Test
    void countsIncomingAndOutgoingPackageDependencies() {
        var report = PackageGraphMetrics.analyze(validGraph());
        assertFalse(report.hasCycle());

        var domain = report.nodes().get("domain");
        assertEquals(2, domain.fanIn());
        assertEquals(0, domain.fanOut());
        assertEquals(0.0,
                domain.instability().orElseThrow(), 0.000001);

        var application = report.nodes().get("application");
        assertEquals(3, application.fanIn());
        assertEquals(1, application.fanOut());
        assertEquals(0.25,
                application.instability().orElseThrow(), 0.000001);

        var bootstrap = report.nodes().get("bootstrap");
        assertEquals(0, bootstrap.fanIn());
        assertEquals(3, bootstrap.fanOut());
        assertEquals(1.0,
                bootstrap.instability().orElseThrow(), 0.000001);
    }

    @Test
    void detectsAnAccidentalReverseDependencyCycle() {
        var graph = Map.of(
                "domain", Set.<String>of(),
                "application", Set.of("domain", "adapter"),
                "adapter", Set.of("application", "domain"));

        assertTrue(PackageGraphMetrics.analyze(graph).hasCycle());
    }

    @Test
    void isolatedPackageHasNoInstabilityRatio() {
        var report = PackageGraphMetrics.analyze(
                Map.of("standalone", Set.<String>of()));

        assertFalse(report.hasCycle());
        assertTrue(report.nodes().get("standalone")
                .instability().isEmpty());
    }

    @Test
    void selfDependencyAndUnknownTargetAreNotSilentlyIgnored() {
        assertTrue(PackageGraphMetrics.analyze(
                Map.of("self", Set.of("self"))).hasCycle());
        assertThrows(IllegalArgumentException.class,
                () -> PackageGraphMetrics.analyze(
                        Map.of("application", Set.of("missing"))));
    }
}
```

These cases illustrate **verifying the measurement logic**, not proving repository input data was collected completely. If a scanner omits packages or misses reflection/config-driven links, both the analyzer and these tests pass while the architectural report remains incomplete.

Notice the cycle test: adding `application -> adapter` breaks **a structural rule**. That warns about a dependency boundary violation; it does not confirm the program deadlocks or that business behavior is broken.

## 10. Measuring Responsibility Concentration With Proper Evidence

No single metric completely captures "this class does too much." Instead of picking arbitrary numbers and forcing design edits, combine perspectives:

| Perspective | Useful signal | Requires further verification |
| --- | --- | --- |
| **Disconnected method clusters** | Methods split into independent groups by data/behavior | Do those clusters have distinct reasons to change? |
| **LCOM under a defined variant** | Many methods do not share internal fields | Does the class category fit that formula? |
| **Change history** | One class is edited repeatedly for unrelated requests | Is it multiple responsibilities or an intentional orchestrator? |
| **Size and complexity** | Many branches and hard-to-follow methods | Is it one genuinely intricate domain rule? |
| **Class fan-out** | Class knows about many types/collaborators | Is it an orchestrator coordinating steps or absorbing details? |
| **Cross-layer dependencies** | One class mixes database, HTTP, formatting, and pricing rules | Are architectural boundaries being crossed? |

### Distinguishing Low Cohesion From Valid Orchestration

A `CheckoutService` may depend on inventory, pricing, and order creation because its responsibility is **orchestrating checkout**. It has relatively high fan-out while staying focused on **one use case**.

By contrast, a `CommonManager` handling user accounts, tax calculation, notifications, and report queries likely has many independent reasons to change. A generic name and high fan-out are clues, while stronger evidence lies in **independent behavioral clusters, separate change drivers, and crossed boundaries**.

Splitting classes merely to lower LCOM can spawn forwarding wrappers without clarifying responsibilities. Grouping unrelated methods just to share a `config` field lowers LCOM while worsening responsibility clarity.

## 11. Using Measurement Tools: Read Labels and Scope Accurately

Static, architecture, and quality tools can output:

- Counts of classes/packages a component depends on or is depended upon by.
- Cycle or SCC counts within the analyzed scope.
- Cohesion/lack-of-cohesion under a specific LCOM definition.
- Cross-module dependencies, layer violations, or change-impact metrics.
- Metric changes across commits, releases, or code areas.

Before trusting a dashboard, verify:

1. **Metric definition:** does fan-out count distinct types or every reference? Do Ca/Ce count classes, packages, or edges?
2. **Measured unit:** class, package, build module, service; are subpackages rolled up into parents?
3. **Scanned dataset:** are production sources, tests, generated code, third-party libraries, and independent modules included?
4. **Data source:** source files, bytecode, build descriptors, JPMS descriptors, or runtime traces?
5. **Blind spots:** are reflection, `ServiceLoader`, configs, HTTP/messaging, annotation processors, or uncompiled code missed?
6. **Comparability:** do two runs share tool version, grouping rules, and module set?

A cycle disappearing from a report can be a genuine design win. Or it could simply mean a package was renamed, tests no longer scan the path, or a dependency moved into a config string. **A green report alone does not prove real boundaries were fixed.**

## 12. Using Trends and Warning Thresholds Carefully

Measured metrics are most valuable when tied to **specific questions**:

| Observation | Hypothesis to check | Potential suitable action |
| --- | --- | --- |
| Core module fan-out rises steadily | Core is absorbing details outside its role | Review new imports; wrap dependencies behind stable contracts if justified |
| High fan-in API package changes often | Many consumers face breakage on contract edits | Check compatibility, review APIs, run contract tests, version properly |
| New SCC appears between application and adapter | Reverse dependency from domain logic to infra | Trace the edge; invert via port/adapter if policy requires |
| Class has high LCOM and distinct method groups | Independent responsibilities may be mixed | Check edit history; split by reason to change if warranted |
| Large class models one complex rule set | Complexity may be intrinsic to the problem | Clarify invariants, naming, and tests instead of chopping by line count |
| Architecture violations drop yet integration bugs rise | Structural cleanup missed runtime behavior protection | Add integration tests and revisit refactor goals |

**Warning thresholds** should trigger review, not an automatic verdict. If a team picks "fan-out above 8 triggers review," document it as a **local convention** with clear exceptions like composition roots, facades, or generated code. There is no universal magic number 8 for every Java module.

A practical gate policy might be:

- **Reject new cycles** between layers defined as strictly independent.
- **Warn and request explanation** when fan-out spikes or an API adds dependencies on volatile tech.
- **Track existing debt** via an owned baseline instead of disabling checks just because legacy violations exist.
- **Do not enforce a rigid LCOM cutoff** without assessing the formula and class role.

The destination is **lower change risk**, not turning design into a scoreboard game.

## 13. Checklist for Evaluating a Metric Report

When a pull request shifts dependency and cohesion metrics, review in this order:

1. **Context:** what change was made, and which domain boundaries must hold?
2. **Scope:** do numbers reflect classes, packages, or artifacts? Are all relevant classes included?
3. **Definitions:** how exactly are fan-in/fan-out, Ca/Ce, `I`, and LCOM calculated?
4. **Dependency direction:** do edges point from stable parts toward volatile details or violate agreed architecture?
5. **Cycles:** are there new SCCs? Which exact nodes and edges form them?
6. **Cohesion:** do methods serve one responsibility? Are unrelated change drivers mixed?
7. **Impact:** how are public contracts, tests, infrastructure swappability, and refactor scope affected?
8. **Evidence:** are there behavioral tests, architecture tests, and appropriate operational checks?
9. **Tradeoffs:** did lowering a metric introduce unnecessary wrappers, network hops, or operational cost?
10. **Follow-up:** if deferred, what residual risk, owner, and revisit condition are recorded?

Including a **"new dependency edges and rationale"** note in large PR descriptions moves reviews straight to design decisions instead of arguing over why a count ticked up by 1.

## 14. Self-Check Exercises

### Exercise 1 — Reading a Graph

Given this package graph:

```text
api       --> domain
service   --> api, domain
persistence --> api, domain
bootstrap --> service, persistence
domain    --> (no outgoing edges)
```

Answer:

1. What are `domain`'s fan-in and fan-out?
2. What is `bootstrap`'s `I_graph` ratio? Can we conclude it is poorly designed from that ratio alone?
3. If edge `api -> persistence` is added, what cycle appears?

*Hint:* `domain` receives edges from `api`, `service`, and `persistence`, so fan-in is **3** and fan-out is **0**. `bootstrap` has 0 incoming and 2 outgoing edges, giving `I_graph = 1`; evaluate its wiring role before judging. Adding `api -> persistence` alongside `persistence -> api` creates a **two-node** cycle.

### Exercise 2 — Evaluating Responsibilities

A `ReportService` class has 14 methods. Nine query data to build statistical reports; the other five reset passwords and manage user permissions. A tool reports high LCOM.

Analyze:

- What makes you suspect the class holds too many responsibilities?
- Why is high LCOM alone insufficient to decide how to split it?
- If split into `ReportService` and `AccessAdministrationService`, which contracts, tests, and boundaries must be preserved?

*Hint:* The two behavioral groups have **different reasons to change** and distinct domain responsibilities—far stronger evidence than method count. Check the LCOM variant and class role; after splitting, preserve authorization, error behavior, correctness, and tests.

### Exercise 3 — Better Metric, Worse Design

Someone replaces an import of `JdbcOrderRepository` with `Class.forName("...JdbcOrderRepository")`. Static coupling reports show `application` no longer has an edge to `adapter`.

**Question:** Which metric changed? Why is this not proof the architectural dependency was fixed? Which extra checks would you run?

*Hint:* The edge visible to static analysis vanished, yet dynamic coupling persists. Review design, inspect configs/reflection, and run integration tests; eliminate bad dependencies through clear contracts rather than hiding them from tools.

## 15. Key Takeaways

**Dependencies, cycles, and responsibility concentration** provide three complementary lenses for evaluating design quality. **Fan-in/fan-out** show what a component knows and what depends on it; **cycles/SCCs** highlight tightly locked groups; **cohesion** asks whether behaviors share a single reason to change. Metrics are trustworthy only when units, definitions, scopes, and limitations are stated clearly. Use them to **ask questions, locate risks, guide reviews, and gauge change impact**, checking business contracts, tests, and architectural goals before drawing conclusions. Quality source code has **clear boundaries, intentional dependencies, and responsibilities structured for safe change**.
