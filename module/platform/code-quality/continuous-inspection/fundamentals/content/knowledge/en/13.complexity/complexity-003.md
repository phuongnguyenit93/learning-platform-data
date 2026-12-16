# Distinguishing Measurements by Method, Class, and Module

Code complexity can be observed at multiple levels. At the method level, teams care about how many branches, nested conditions, and paths need testing in a function. At the class level, questions shift to the number of responsibilities, methods, dependencies, and how tightly data coheres with behavior. At the module level, it is necessary to examine the dependency structure between components, how changes propagate, dependency cycles, and the ability to understand one part of the system without grasping the entire rest of it.

These three levels complement one another. A short method can still sit inside a class with too many responsibilities; a simple class can still belong to a module depending on dozens of other components. Conversely, a method with many branches may sit inside a well-bounded class and module. Therefore, you cannot use a single complexity number to judge the quality of the entire codebase.

In continuous inspection, distinguishing measurement levels helps teams choose the right metrics, read the right scope, and decide where improvements are needed. Reports on commits, pull requests (PRs), and CI should specify whether a metric refers to a method, class, or module; how it is aggregated; and which findings actually require action.

## 1. Three Measurement Levels Answer Three Different Questions

You can start by identifying the unit the metric describes:

- **Method-level:** Is a method or function hard to understand, hard to test, and hard to change?
- **Class-level:** Does a class have too much behavior, data, or too many dependencies; do its methods serve a single responsibility?
- **Module-level:** Does a group of classes, package, or component have clear boundaries; are dependencies simple and directional?

| Measurement Level | Observed Unit | Commonly Identified Issues | Review Questions |
|---|---|---|---|
| Method | Function or method | Many branches, nested conditions, long function, many parameters | Can the function be understood and tested independently? |
| Class | Class | Too many methods/responsibilities, high dependencies, low cohesion | Do data and behavior in the class belong to the same role? |
| Module | Package, component, or group of classes | Widespread dependencies, cycles, inter-module coupling, blurred boundaries | Can the module be changed or tested with minimal impact on other parts? |

Level names do not always match directory structure. A module in a language may be a package, namespace, assembly, service, or a team-defined set of components. Before comparing metrics, agree on unit definitions within the project.

## 2. Method-Level Complexity: Complexity Inside a Method

Method-level metrics focus on control structure and the amount of information a reader must hold in mind while tracing a function. This is the level closest to line locations and is usually suitable for attaching findings directly to a PR.

### 2.1. Cyclomatic Complexity

Cyclomatic complexity estimates the number of independent paths in control flow. A general representation based on the control flow graph is:

\[
M = E - N + 2P
\]

Where E is the number of edges, N is the number of nodes, and P is the number of connected components of the graph. For a simple, connected function, the metric can usually be estimated as one plus the number of decision points recognized by the tool.

Example:

~~~typescript
function calculateShipping(weight: number, express: boolean): number {
  if (weight <= 0) {
    throw new Error("Invalid weight");
  }

  if (weight > 20) {
    return express ? 150 : 100;
  }

  if (express) {
    return 60;
  }

  return 30;
}
~~~

Decisions include the weight check, the heavy-weight branch, and the `express` conditional operator. Under simple counting, the function's complexity is higher than a linear function without branches. The exact number may differ by tool and how it counts logical operators, ternary operators, `switch`, or exceptions.

Cyclomatic complexity helps raise questions about the number of test paths to consider. It does not indicate whether every path has equal difficulty and does not by itself determine a complete business test suite.

### 2.2. Cognitive Complexity

Cognitive complexity estimates the effort required to read and understand code flow. It typically accounts for branching points and adds extra cost when structures are deeply nested. The goal is to partially reflect the difficulty a reader feels when tracking conditions and context.

Nested example:

~~~typescript
function canPublish(article: Article, user: User): boolean {
  if (article.isDraft) {
    if (article.hasPassedReview) {
      if (user.isEditor) {
        return true;
      }
    }
  }

  return false;
}
~~~

Guard clauses can be used to clarify rejection conditions:

~~~typescript
function canPublish(article: Article, user: User): boolean {
  if (!article.isDraft) return false;
  if (!article.hasPassedReview) return false;
  if (!user.isEditor) return false;

  return true;
}
~~~

Both versions may have equivalent cyclomatic complexity because the number of decisions does not change, but the guard-clause version reduces nesting depth and can be easier to read. Cognitive complexity is a tool-algorithm-dependent metric; read its specific definition before comparing across analyzers.

### 2.3. Nesting Depth

Nesting depth measures how deeply structures such as `if`, loops, `try/catch`, or blocks are nested according to the tool's definition. High depth can force readers to hold many active conditions simultaneously.

Nesting depth differs from cyclomatic complexity: a function with many sequential branches may have relatively high cyclomatic complexity yet low nesting; a function with few decisions that are deeply nested can be hard to read because conditions depend on one another.

Nesting can be reduced by:

- Guard clauses for early rejection cases.
- Extracting a processing block with a clear responsibility into a separate function.
- Naming long conditional expressions.
- Using data structures or decision tables when appropriate.
- Reducing the number of mutable states within the same function.

Do not move individual blocks into new functions merely to lower nesting counts. If the new function has a generic name or fragments the processing flow, overall understandability can decrease.

### 2.4. Method Size and Parameter Count

Some tools track lines of code (LOC), statement counts, parameter counts, or local variable counts of a method. These are typically indicators of size and information load, not complexity measurements in the control-flow sense.

A long function might simply contain many easy-to-understand sequential steps. A very short function might contain a complex logical expression. Similarly, many parameters may indicate a function receives too much context, yet could also be a reasonable contract for a mathematical operation or data transformation.

Use these metrics as signals for review:

- Does a long function contain multiple independent pieces of work?
- Can parameters be grouped into a meaningful object?
- Are any parameters merely forwarded through multiple layers unnecessarily?
- Do variable and function names clarify the role of each step?
- Is the function easy to test independently without excessive setup?

### 2.5. Example of Reading Metrics at the Method Level

Suppose a PR adds three methods:

| Method | Cyclomatic Complexity | Cognitive Complexity | LOC | Initial Observation |
|---|---:|---:|---:|---|
| normalizeCode | 2 | 1 | 12 | Few branches, small size |
| validateRequest | 7 | 11 | 38 | Multiple conditions and some nesting |
| processSubmission | 18 | 24 | 96 | Many paths; examine responsibilities and tests |

This table is not enough to automatically decide which method must be refactored. Reviewers need to open the code, examine business branches, existing tests, and criticality. However, `processSubmission` is a good candidate to investigate because multiple metrics signal at once.

## 3. Class-Level Complexity: Class Responsibilities, Dependencies, and Cohesion

At the class level, the focus is no longer only on the number of branches inside each method. Teams need to see whether a class has too much behavior, holds too much state, or depends on too many different components.

### 3.1. Weighted Methods per Class (WMC)

WMC is the weighted sum of complexities of the methods in a class. If cyclomatic complexity is used as the weight, an illustrative formula is:

\[
WMC(C) = \sum_{i=1}^{n} CC(m_i)
\]

Where n is the number of counted methods and CC(m_i) is the cyclomatic complexity of the i-th method.

A simpler approach may use a weight of 1 for each method; WMC then approximates the class's method count. Because definitions and weight choices can differ, reports must state the calculation method clearly.

For example, a class has four methods with complexities 1, 2, 3, and 14:

\[
WMC = 1 + 2 + 3 + 14 = 20
\]

Total WMC is 20, yet the last method accounts for most of the complexity. Looking only at the sum can cause the team to miss a specific hotspot. View WMC alongside the per-method metric distribution and method count.

### 3.2. Response for a Class (RFC)

RFC estimates the set of methods that can potentially be executed when an object receives a call, typically counting the class's own methods and methods called directly or as defined by the tool.

High RFC may indicate that one call into a class triggers many behaviors or interactions, making impact analysis and testing more complex.

However, RFC depends on how the analyzer builds the call graph and handles dynamic dispatch, callbacks, reflection, and interface calls. Two tools can produce different results. Use RFC as a signal of the breadth of triggerable behavior, not as an exact count of runtime execution paths.

### 3.3. Coupling Between Objects (CBO)

CBO measures the number of other classes to which a class has dependency or association relationships according to tool rules. High CBO can cause changes in this class to affect many other components, or make the class hard to test in isolation.

For example, an `OrderManager` class that accesses the database, calls a payment gateway, sends email, logs events, reads configuration, checks permissions, and generates reports may have many dependencies and be difficult to set up test fixtures for.

Coupling can be reduced by:

- Separating responsibilities by business roles.
- Using interfaces at boundaries that need substitution or isolation.
- Moving orchestration into an explicit component.
- Avoiding direct dependencies from business classes on infrastructure details.
- Avoiding creating abstractions solely to lower dependency counts on reports.

Lower CBO is not always better. A class may need to collaborate with several clear components to fulfill its responsibility. The goal is intentional, stable dependencies.

### 3.4. Lack of Cohesion of Methods (LCOM)

LCOM is a family of metrics aimed at evaluating how much a class's methods share data or serve a single common responsibility. There are multiple formula variants, so no single calculation applies to every tool.

If a class has groups of methods operating on completely different sets of attributes, the class may contain multiple independent responsibilities. For example, a `UserManager` class that handles user profiles, generates invoices, and sends notifications may have low cohesion.

High LCOM under a tool's definition is a signal to inspect class boundaries. It does not automatically prove the class is poorly designed: methods may coordinate over data through dependencies, or the tool may not fully understand how data is accessed.

### 3.5. Method Count, Field Count, and Class Size

Additional indicators include:

- Number of public/private methods.
- Number of attributes or data fields.
- Number of injected dependencies.
- Number of lines of code in the class.
- Number of interfaces the class implements.
- Number of classes or modules the class references.

A large class does not necessarily have a problem if it is a data model or schema with many fields and little behavior. Conversely, a small class can still hold unrelated responsibilities or circular dependencies.

Read size alongside cohesion, coupling, and business responsibilities.

### 3.6. Example of Reading Metrics at the Class Level

| Class | Methods | WMC | CBO | RFC | Signals to Inspect |
|---|---:|---:|---:|---:|---|
| MoneyFormatter | 4 | 5 | 2 | 7 | Few dependencies, relatively focused behavior |
| OrderCoordinator | 12 | 34 | 11 | 29 | Many behaviors and collaborations; check responsibilities and orchestration |
| UserAndBillingManager | 18 | 22 | 7 | 24 | Check cohesion and whether the class merges multiple roles |

Figures are only meaningful under the same measurement method and similar context. Do not rank framework classes, domain models, and infrastructure adapters using a single threshold.

## 4. Module-Level Complexity: Dependency Structure of a Group of Components

At the module level, the unit of analysis can be a package, namespace, assembly, library, service, or group of classes. The main question is whether the dependency structure causes changes to propagate, creates cycles, or makes module boundaries hard to understand.

### 4.1. Fan-in and Fan-out

**Fan-in** is the number of components that depend on the module under review. High fan-in shows the module is used in many places; changing its interface can have widespread impact.

**Fan-out** is the number of components the module depends on. High fan-out can mean the module needs many other components to operate, increasing complexity during testing, deployment, and modification.

Example:

- Module `SharedTypes` has high fan-in because many modules use common data types.
- Module `Reporting` has high fan-out because it calls multiple services and reads multiple data sources.
- A module with both high fan-in and high fan-out can become a central hub where changes easily ripple in multiple directions.

High fan-in is not automatically bad: stable foundational libraries are naturally used by many modules. High fan-out can also be reasonable for a composition layer responsible for orchestration. Examine stability, dependency nature, and module responsibility.

### 4.2. Afferent and Efferent Coupling

In certain architectural models:

- **Afferent coupling (Ca):** number of external modules that depend on the module under review.
- **Efferent coupling (Ce):** number of external modules that the module under review depends on.

Afferent coupling is close to fan-in; efferent coupling is close to fan-out, though exact counting depends on the model and tool.

A module with high Ca needs to be stable because many other components rely on it. A module with high Ce needs careful dependency management because it is affected by many external components.

### 4.3. Instability

A common architectural metric is Instability:

\[
I = \frac{Ce}{Ca + Ce}
\]

Where Ca is afferent coupling and Ce is efferent coupling. Values range from 0 to 1 when the denominator is nonzero:

- Near 0: the module is depended on by many other components and depends little on external ones.
- Near 1: the module depends outward more and few other components depend on it.

If Ca + Ce equals 0, the module has no counted dependency relationships within scope and the formula is undefined; tools may handle this case separately.

Instability is not a quality score. An application module at the edge of the system can legitimately have high instability. A module containing core abstractions can have low instability because it needs to be stable for consuming components.

### 4.4. Dependency Cycles

A dependency cycle occurs when module A depends on B, B depends on C, and C depends back on A. Cycles make components hard to change or test independently because you must understand and possibly initialize the entire group.

Example:

~~~mermaid
flowchart LR
    A[Order] --> B[Billing]
    B --> C[Customer]
    C --> A
~~~

One way to address this is to identify interfaces belonging at the proper boundary, move shared types into a stable module, or invert dependencies so high-level modules depend on abstractions. Do not split a module just to remove a line in a diagram if the new boundary does not reflect business responsibilities.

### 4.5. Cohesion and Module Boundaries

A module with good cohesion groups components serving a single business goal or capability. If a module groups classes merely because they happened to be used together at one point yet change for different reasons, the boundary may not be appropriate.

Review questions:

- Do classes in the module serve a single capability or bounded context?
- Can the module be described with one clear responsibility?
- Does changing one rule frequently force edits across multiple other modules?
- Do components depend on each other's internal details?
- Does the module have a small and stable public interface?

Module-level cohesion is typically harder to measure automatically than dependency counts. Combine dependency diagrams, change history, ownership, and domain understanding.

### 4.6. Example of Reading Metrics at the Module Level

| Module | Fan-in | Fan-out | Cycle | Interpretation |
|---|---:|---:|---|---|
| DomainContracts | 18 | 2 | No | Used in many places; keep interfaces stable |
| Reporting | 3 | 14 | No | Depends on many sources; inspect adapter and orchestration boundaries |
| CustomerBilling | 7 | 9 | Yes | Cycle requires investigation as it may cause bidirectional coupling |
| Utilities | 22 | 16 | No | Name and scope may be too broad; check if the module bundles unrelated responsibilities |

Numbers are illustrative examples. Fan-in/fan-out depend on how the tool identifies modules and which dependency types are counted.

## 5. Do Not Confuse Metrics Across Levels

Some metrics have similar names or interpretations yet measure different things.

| Metric | Typical Level | What It Measures | Do Not Infer |
|---|---|---|---|
| Cyclomatic complexity | Method | Independent paths in control flow | Total difficulty of an entire class or module |
| Cognitive complexity | Method | Effort to read and understand control flow | Architectural design quality |
| Nesting depth | Method/block | Depth of nested structures | Number of class dependencies |
| LOC | Method, class, module | Code size within scope | Quality or difficulty at a fixed ratio |
| WMC | Class | Weighted sum of method complexities | Difficulty of each individual method |
| RFC | Class | Scope of methods callable in response to a request | Actual number of runtime requests |
| CBO | Class | Number of coupled classes | Inter-module coupling across all layers |
| LCOM | Class | Cohesion between methods and data per metric variant | Proof that a class violates a design principle |
| Fan-in / fan-out | Module | Number of incoming/outgoing dependencies of a module | Control-flow complexity inside functions |
| Instability | Module | Ratio of outgoing coupling to total incoming and outgoing coupling | Runtime stability or defect rate |
| Dependency cycles | Module/package | Cycles in the dependency graph | Quality of individual methods |

A metric can be aggregated to a higher level, but the aggregation method must be stated. For instance, the sum of cyclomatic complexities of methods in a class can be WMC under the appropriate weight definition; it is not the cyclomatic complexity of the entire class under a universal definition.

## 6. Why Can Totals and Averages Hide Hotspots?

When aggregating metrics, an average can obscure a high-risk method or class.

Suppose a class has methods with complexities 1, 2, 3, and 18:

\[
WMC = 1 + 2 + 3 + 18 = 24
\]

The average is 6, yet the last method has a complexity of 18. If only the average is reported, the team may miss the hotspot needing review.

Track multiple perspectives:

- **Total:** scale of accumulated complexity within scope.
- **Mean (Average):** average complexity per unit.
- **Median:** reduces the distortion of a few extreme values.
- **Maximum:** finds hotspots.
- **Percentiles:** understands the tail of the distribution, such as the top 10% most complex methods.
- **Distribution by module:** identifies where complexity is concentrated.
- **Trend:** checks whether metrics rise or fall across commits.

Not every report needs every statistic. Choose aggregations suited to the decision at hand and keep them consistent across measurements.

## 7. Reading Levels Together to Find Root Causes

The three measurement levels help distinguish local issues from structural issues.

| Observed Signal | Possible Investigation Target | Review Direction |
|---|---|---|
| One method has high complexity; rest of class is focused | One operation has too many branches | Split by responsibility, name conditions, add tests |
| Multiple methods in one class are all complex | Class may be bundling multiple use cases | Review separating responsibilities and cohesion |
| Methods are simple, but class CBO is high | Class depends on many services or adapters | Clarify boundaries, dependency injection, and interfaces |
| Individual classes look fine, but module fan-out is high | Module depends on many other modules | Separate adapters, remove unnecessary dependencies |
| Multiple modules form a dependency cycle | Architectural boundaries are intertwined | Analyze dependency direction and shared interfaces |
| High WMC but low max method complexity | Class has many moderately sized methods | Review number of responsibilities and class size |
| One very complex method, but module is stable | Local hotspot | Targeted refactor; no need to restructure entire module |

For example, a class with 25 methods does not necessarily need splitting if they together manage one aggregate and share invariants. However, if half the methods process reports, some process payments, and the rest send notifications, low cohesion may signal the class has accumulated multiple responsibilities.

## 8. Applying Measurements in Commits, PRs, and CI

Continuous inspection should collect metrics at multiple levels while presenting the right scope so developers can act within short feedback loops.

### 8.1. While Coding

IDEs or linters can warn on method complexity, nesting depth, parameter count, and function size right as code is edited. Local feedback helps authors see whether new branches make a function harder to test.

Class and module metrics may require broader analysis, call graphs, or dependency graphs, so they are usually better suited for CI steps.

### 8.2. In Pull Requests

PRs should prioritize diff impact:

- Do new or modified methods show a sharp increase in complexity?
- Does a class gain many new dependencies or responsibilities?
- Does the PR introduce a new dependency between two modules or create a cycle?
- Does changing a public interface affect many consumers?
- Do tests cover new branches and critical boundaries?

If an old method already had high complexity and a PR only edits one small line, findings should clearly distinguish whether it is a pre-existing issue or a new one. Gating on new code avoids forcing every PR to solve all architectural debt.

### 8.3. In CI on the Main Branch

CI can run repository-wide analysis to track:

- Distribution of method complexity by module.
- Classes with high WMC, CBO, or RFC.
- Modules with high fan-out or dependency cycles.
- Trends in LOC and component counts.
- Areas with both high complexity and frequent changes or high bug counts.

Results should be stored with commit, analyzer version, and metric configuration. When a tool changes its algorithm, mark the point so figures with different definitions are not compared directly.

### 8.4. Putting Metrics into Quality Gates

Gates can set conditions at multiple levels:

| Level | Illustrative Condition | Appropriate Feedback |
|---|---|---|
| Method | New methods do not exceed the calibrated complexity threshold | Display method name, location, metric, and involved branches |
| Class | No sharp increase in WMC/CBO or no off-policy dependencies added | Display class and newly added dependencies |
| Module | No new dependency cycles created; fan-out does not exceed review threshold | Display dependency path and involved modules |

Thresholds are policy examples, not universal standards. Teams need to calibrate by language, analyzer, architecture, risk level, and codebase history.

A gate should not check only a single total threshold. Consider new findings, the largest hotspot, and structural changes. A PR could keep total WMC unchanged while raising one method from 5 to 20 and lowering complexity in other methods; the total does not fully reflect the new risk.

## 9. Choosing Improvements Matched to the Measurement Level

Refactoring needs to address the root cause at the right level. Trying to lower a method-level metric by moving code to another class or module may merely relocate the problem.

### 9.1. When the Issue Is at the Method Level

Consider:

- Extract Method when a block has a clear responsibility and name.
- Guard clauses to reduce nesting.
- Replacing long conditional chains with decision tables or strategies when the domain fits.
- Separating data validation from executing side effects.
- Reducing local state and parameter counts.
- Writing tests for each branch before changing structure.

Do not create many one-line functions solely to lower the original function's complexity. New functions must express meaningful concepts and make the reading flow easier to follow.

### 9.2. When the Issue Is at the Class Level

Consider:

- Separating responsibilities by business roles.
- Moving behavior to the class that owns the related data.
- Pushing infrastructure dependencies out into adapters.
- Keeping constructors and public APIs focused.
- Replacing oversized orchestrator classes with collaborators having clear contracts.
- Re-checking cohesion after splitting.

Do not split classes solely by method count. An aggregate may need many operations to maintain shared invariants; splitting incorrectly can cause loss of state control.

### 9.3. When the Issue Is at the Module Level

Consider:

- Breaking dependency cycles by adjusting dependency direction.
- Placing interfaces on the consuming side or at a stable boundary.
- Separating adapters from domain logic.
- Grouping components that change for the same reason into the same module.
- Reducing cross-layer imports and unnecessary dependencies.
- Establishing small, versioned public APIs with clear ownership.

Do not split modules merely to lower fan-out if the result creates many tiny mutually dependent modules. Increasing module count can make the architectural graph more complex.

## 10. End-to-End Example: Analyzing an Order-Processing Feature

Suppose a repository has an `OrderService` class with a `submitOrder` method. A PR adds inventory checks, shipping fee calculation, coupon application, payment calls, and notifications.

### 10.1. Observations at the Method Level

The analyzer shows `submitOrder` has increased cyclomatic and cognitive complexity. The code has many branches for inventory, customer tier, shipping method, coupon codes, and payment errors.

The first action is to identify independent business rules and add tests for each critical branch. Afterward, price calculation, inventory checks, and payment orchestration can be separated into operations with clear contracts.

### 10.2. Observations at the Class Level

`OrderService` begins accumulating dependencies on `InventoryRepository`, `PricingService`, `ShippingProvider`, `PaymentGateway`, `EmailClient`, `AuditLogger`, and `CustomerRepository`. CBO increases and the class has multiple reasons to change.

`OrderService` can be kept as the submit-flow orchestrator, while pricing logic, shipping selection, and notifications live in components with distinct responsibilities. Separation must preserve transaction boundaries and proper business ordering.

### 10.3. Observations at the Module Level

The `Orders` module depends directly on `Inventory`, `Billing`, `Shipping`, `Messaging`, and `Customer`. If `Billing` also imports `Orders` back to fetch order status, the graph can form a cycle.

The team needs to define the contract between `Orders` and `Billing`. Events or an interface belonging to an appropriate boundary can be used to remove the reverse dependency. After changes, run dependency analysis to confirm the cycle has disappeared and contract tests to protect communication.

### 10.4. Verification After Refactoring

After changes:

- Compare method complexity before and after.
- Inspect WMC, CBO, and cohesion of involved classes.
- Check module fan-in, fan-out, and dependency cycles.
- Run unit, integration, and contract tests.
- Compare observable behavior, not just metrics.
- Review whether the PR introduced unnecessary abstractions or modules.

Refactoring only adds value when it lowers the cost of understanding and change while preserving business contracts. A lower metric accompanied by higher coupling or harder testing is not an overall improvement.

## 11. Limitations When Comparing Complexity

Complexity metrics depend on language, analyzer, version, and configuration.

- **Different definitions:** two tools may count logical operators, exceptions, or dispatch differently.
- **Different scopes:** one tool measures methods, while another includes lambdas or generated code.
- **Different architectures:** an orchestration module may naturally require more dependencies than a pure library.
- **Different business domains:** a rule that inherently has many states cannot always be simplified by splitting functions.
- **Metrics do not reflect all factors:** naming, documentation, runtime coupling, concurrency, and domain knowledge may not appear in reports.
- **Configuration changes:** upgrading an analyzer or switching profiles can shift numbers even when code does not change.

Therefore:

1. Compare the same metric, same tool, and same configuration.
2. Record the analyzer version and measurement scope.
3. Use baselines for existing repositories.
4. Prioritize trends and new findings over looking only at total scores.
5. Combine with reviews, tests, and actual defect data.
6. Never use complexity alone to rank individual productivity.

## 12. Common Mistakes When Reading Metrics by Level

| Misinterpretation | Why It Is Wrong | Correct Reading |
|---|---|---|
| Using cyclomatic complexity of one method to conclude a module is complex | The metric only measures method control flow | Check dependency graph, fan-in/out, and cycles at the module level |
| Summing complexity and looking only at the total | A single hotspot can be masked by simple methods | Inspect total, distribution, median, and maximum |
| Treating WMC as individual method complexity | WMC aggregates weighted complexities of methods in a class | Drill down into high-contributing methods |
| Treating high CBO as always bad design | Some orchestrators or adapters require multiple collaborators | Check responsibility, stability, and testability |
| Treating LCOM as an absolute verdict on cohesion | Multiple variants and analysis limits exist | Use as a signal to review responsibilities |
| Splitting classes to reduce method counts | May create many tiny mutually dependent classes | Split by responsibilities and owned data |
| Splitting modules to reduce fan-out | May create additional cycles and intermediary layers | Redesign dependency direction and boundaries |
| Using one threshold for all languages | Metrics and code constructs differ | Calibrate by analyzer and architecture |
| Checking only repository totals | New issues in critical modules can be masked | Track new code and specific measurement levels |

## 13. Checklist for Measuring and Using Complexity by Level

- [ ] Clearly defined method, class, and module according to project structure.
- [ ] Method metrics are clearly defined, including cyclomatic, cognitive, and nesting if available.
- [ ] Distinguished complexity metrics from size indicators like LOC and parameter count.
- [ ] Class-level reports specify how WMC is calculated and definitions of RFC, CBO, and LCOM.
- [ ] Module-level reports identify fan-in, fan-out, coupling, and dependency cycles.
- [ ] Do not compare figures across tools or versions with different definitions without calibration.
- [ ] Reports display distribution, maximum values, and hotspots, not just averages.
- [ ] Findings are attached to the right method, class, or module.
- [ ] PRs focus on new complexity and diff impact.
- [ ] CI tracks baselines and trends across the repository.
- [ ] Quality gates use thresholds matched to measurement level and risk.
- [ ] Refactoring addresses root causes at the right level rather than shifting metrics elsewhere.
- [ ] Tests verify behavior before and after refactoring.
- [ ] Dependency cycles and dependency-direction changes are reviewed.
- [ ] Complexity is combined with defect history, change frequency, and business context.

Distinguishing measurements by method, class, and module helps teams understand whether complexity lies in local control flow, class responsibilities and dependencies, or architectural structure between components. Cyclomatic and cognitive complexity help locate hard-to-understand methods; WMC, RFC, CBO, and LCOM provide signals about classes; fan-in, fan-out, instability, and dependency cycles help observe modules. By reading the right unit, aggregation method, and limitations of each metric, teams can choose refactoring at the right scope, verify with tests, and track improvements across commits, PRs, and CI without chasing a single isolated number.
