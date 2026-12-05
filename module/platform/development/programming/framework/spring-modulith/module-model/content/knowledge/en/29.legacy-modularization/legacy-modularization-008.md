# Legacy Modularization

## Measuring progress by violation count and graph clarity

When introducing Spring Modulith into a long-standing application, teams often uncover many cross-boundary dependencies, accesses to internal implementations, or cycles between modules. Looking at a single `verify()` run tells the team the architecture has problems, yet leaves three questions hard to answer: how big is the current problem, did recent changes improve things, and is the graph becoming easier to understand?

To track modularization progress, combine two sets of evidence: **the count and kind of violations** detected by Spring Modulith, together with **the clarity of the dependency graph** generated from the application module model. Numbers must be tied to a specific commit and a fixed analysis configuration so they remain comparable over time.

### 1. Creating a baseline before refactoring

A baseline is an initial snapshot of the architecture before the team begins making changes. It helps separate pre-existing issues from regressions introduced by new pull requests.

For example, a legacy application has modules `orders`, `inventory`, `customers`, and `billing`. Before moving classes or splitting packages, build the model with `ApplicationModules` and record violations:

```java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.Violations;

class ArchitectureInventory {

    void inspect() {
        var modules = ApplicationModules.of(Application.class);
        Violations violations = modules.detectViolations();

        System.out.println(violations);
    }
}
```

`detectViolations()` collects detected violations without forcing the team to treat the entire legacy state as passing. You can use this output to build an initial backlog, classify each violation, and plan remediation. Once the architecture satisfies the rules, `verify()` is the appropriate assertion to fail tests if violations exist.

A baseline should record at least:

- The source commit or tag analyzed.
- Spring Modulith version, JDK version, and module detection configuration.
- Number of detected modules and module names.
- Total violations and violation counts per category.
- The list of inter-module dependencies and known cycles.
- The PlantUML diagram generated at the same commit.

Do not compare two measurements if root packages, detection strategy, dependency versions, or source code scope changed without being noted. For example, switching from package-based detection to `explicitly-annotated` may change the number of detected modules; that is a change in measurement method, not necessarily an architectural improvement.

### 2. Counting violations in a useful way

A single total number is rarely enough to coordinate work. Classify violations by cause and by the module pair involved. In a Spring Modulith model, common categories include:

| Violation category | Meaning | Typical remediation |
|---|---|---|
| Dependency cycle | Modules depend on each other in a cycle | Clarify business dependency direction, extract a contract, or switch communication to events when appropriate |
| Access to internal package | A module accesses an unexposed package of another module | Move needed APIs to an exposed package or named interface |
| Disallowed dependency | A module depends on a module or named interface outside `allowedDependencies` | Confirm the contract and declare the permitted dependency if architecturally intentional |
| Dependency arising via event listener | A module listens to another module's event, creating a dependency even without direct service calls | Evaluate event ownership, dependency direction, and the event contract |

Violation counts should be viewed at least at two levels:

1. **Occurrence count**: the number of occurrences reported by the tool. A single module pair can have many violating call sites.
2. **Unique violation count**: the number of issues normalized by source module, target module, dependency kind, and accessed component. This metric avoids counting one root cause multiple times simply because there are multiple similar call sites.

When normalizing, retain source locations for creating tickets and reviews, while using a stable fingerprint for comparisons across commits. For instance, a fingerprint can be based on source module, target module, dependency kind, and the accessed package or type name. Do not use line numbers as a primary key because moving code changes the fingerprint even while the architectural issue remains.

Against the legacy baseline, distinguish:

- **Existing**: violations present in the baseline and still present.
- **New**: violations not present in the baseline.
- **Resolved**: violations present in the baseline that are absent in the current run.
- **Reintroduced**: violations previously resolved that have reappeared.

This lets a pull request be evaluated as introducing no regressions even before the entire application reaches zero violations. The long-term goal remains reducing and eliminating temporarily accepted violations, rather than treating the baseline as a permanent exemption list.

### 3. Using `verify()` as a quality gate

At the start of modularization, the team can use `detectViolations()` to survey and classify the current state. Once rules that must be honored are established, add `verify()` to the test suite:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`verify()` fails the test if the model contains violations. For a legacy codebase with many known issues, the team can roll this out in stages:

- Survey stage: establish the baseline and agree on how violations are classified.
- No-regression stage: CI compares current violations against the baseline, blocks new violations, and requires review for any baseline change.
- Architectural debt reduction stage: resolve one group of violations at a time and update the baseline once issues are fixed.
- Enforcement stage: once violations are resolved, use `verify()` as a mandatory gate for all changes.

If using a custom baseline comparison mechanism, make it clearly report new and resolved violations. Do not catch `verify()` exceptions and return a passing test, as that hides regressions. Likewise, do not auto-update the baseline whenever CI fails; update the baseline only alongside a reviewed architectural change.

### 4. Measuring the graph instead of counting errors alone

A dependency graph represents modules as nodes and dependency relationships as directed edges. Spring Modulith can generate PlantUML diagrams from the same model:

```java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentation {

    void generate() {
        var modules = ApplicationModules.of(Application.class);

        new Documenter(modules)
            .writeModulesAsPlantUml();
    }
}
```

Save the generated `.puml` file as a CI artifact or store rendered images alongside reports. Diagrams help reviewers spot which modules depend on too many places, which module is becoming a central hub, and which relationships need justification.

You can track several basic graph metrics:

| Metric | Interpretation | Architectural question |
|---|---|---|
| `N` — node count | Number of detected application modules | Are module boundaries clearly defined and stable? |
| `E` — edge count | Number of directed dependency relationships between modules | How many inter-module relationships must be maintained? |
| In-degree / out-degree | Number of modules depending on a module or modules it depends on, per chosen arrow convention | Which modules are shared dependencies? Which modules depend on too many others? |
| Cycle count | Number of cycles or strongly connected groups with multiple modules | Can modules be ordered into a clear dependency hierarchy? |
| Edge density | Graph density relative to maximum possible edges | Is the dependency graph becoming overly dense? |
| Named-interface usage | Edges passing through explicitly exposed named interfaces | Are contracts between modules expressed explicitly? |

For a directed graph with no self-edges and at most one edge per pair of modules, density can be computed as:

\[
Density = \frac{E}{N(N-1)} \quad (N > 1)
\]

If a pair of modules has multiple dependency kinds or multiple distinct relationships, agree beforehand whether to count edges as a simple graph (one edge per pair) or a multigraph (multiple edges). Use the same convention across every measurement.

**Do not treat low density as an absolute goal.** An application with many independent modules might have low density yet remain hard to understand due to vague module names or over-fragmented business boundaries. Conversely, a foundational module that many modules depend on is not necessarily bad design if it genuinely provides a stable shared capability.

### 5. Evaluating graph clarity

Clarity cannot be fully captured by a single number. Combine quantitative metrics with diagram reviews and the team's ability to explain the system.

An understandable graph typically shows these signs:

- Module names reflect business capabilities or domain language, such as `orders`, `inventory`, and `billing`.
- Every edge can be explained by a business need or an intentional technical contract.
- Dependency directions are reasonably consistent; business modules do not arbitrarily call back into each other's implementations.
- No cycles make it unclear which module owns a capability or data.
- Public APIs and named interfaces have clear names and do not expose internal packages.
- Modules with high incoming dependencies are recognized as shared capabilities with clear ownership.

During reviews, ask readers to pick any module and answer: what does this module provide, whom does it depend on, which modules depend on it, and through which APIs do key edges flow? If the diagram has many crossing lines or a node has too many unexplained edges, consider splitting the diagram by bounded context, module group, or generating dedicated canvases for modules under inspection.

### 6. Example tracking progress across two measurements

Suppose the application baseline has 8 modules, 17 edges, and 6 unique violations. After several changes, the team extracts a `pricing` module, removes direct dependencies into internal packages, and eliminates a cycle. The new measurement shows 9 modules, 13 edges, and 2 unique violations.

| Metric | Baseline | New measurement | Change |
|---|---:|---:|---:|
| Module count (`N`) | 8 | 9 | +1 |
| Edge count (`E`) | 17 | 13 | -4 |
| Edge density | 0.304 | 0.181 | Decreased |
| Unique violations | 6 | 2 | -4 |
| Dependency cycles | 1 | 0 | Eliminated |
| Edges accessing internal packages | 5 | 1 | -4 |

The numbers show a sparser dependency graph, fewer violations, and the cycle eliminated. However, one edge accessing an internal package still remains; the team must keep it in the backlog and define an appropriate API. Increasing modules from 8 to 9 is not a regression in itself: the new module can separate a capability previously mixed inside an older module.

Every report should also explain the changes: which modules were split, which edges were removed, which named interfaces were created, which violations were resolved, and which risks remain. Numbers provide direction; architectural explanations help reviewers judge whether changes made the system more maintainable or merely made the graph look sparser.

### 7. Organizing reports in CI

For each commit or pull request, store together:

1. Output from `ApplicationModules.verify()` or the violation list from the survey step.
2. Violation counts by category, including new, existing, and resolved.
3. The PlantUML file and rendered diagram image if the pipeline supports it.
4. Node, edge, density, and cycle counts under the agreed counting convention.
5. Commit SHA, tool versions, and detection strategy configuration.

A tracking table over time might look like:

| Commit | Modules | Edges | Unique violations | New | Resolved | Cycles |
|---|---:|---:|---:|---:|---:|---:|
| `baseline` | 8 | 17 | 6 | 6 | 0 | 1 |
| `feature-a` | 8 | 15 | 4 | 0 | 2 | 1 |
| `feature-b` | 9 | 13 | 2 | 0 | 2 | 0 |

For pull requests, prioritize reporting the delta against the base branch so reviewers see the impact of the current change. Full-graph reports remain useful as artifacts for inspecting long-term trends.

### 8. Pitfalls to avoid when interpreting metrics

- **Reducing violations by dropping module detection:** changing the detection strategy or excluding packages from analysis can lower violation counts without improving architecture. Record every configuration change and treat it as a new measurement epoch.
- **Reducing edges by merging everything into one module:** inter-module edges drop, yet modules grow bloated and lose boundaries. Monitor module count, business responsibilities, and module size together.
- **Treating all dependencies as bad:** dependencies through public APIs are a normal part of a modular monolith. The goal is intentional, directional dependencies honoring contracts.
- **Treating named-interface coverage as an absolute score:** root API packages are also valid public contracts. Named interfaces help when a module has distinct API groups to differentiate.
- **Measuring only once:** a single snapshot shows no trend. Keep history to verify whether new violations are addressed and whether the graph stabilizes across changes.
- **Inconsistent counting:** if one run counts edges per module pair and another counts per class dependency, the metrics cannot be compared directly.

### 9. Iterative improvement workflow

```mermaid
flowchart TD
    A[Analyze ApplicationModules] --> B[Collect violations and dependency graph]
    B --> C[Compare against baseline]
    C --> D[Pick one violation group or module]
    D --> E[Refactor APIs and dependencies]
    E --> F[Re-run verify and generate graph]
    F --> G{New violations?}
    G -->|Yes| H[Investigate regression and fix]
    H --> F
    G -->|No| I[Update report and reviewed baseline]
    I --> D
```

Keep each iteration narrowly scoped, such as resolving all `orders` accesses into `inventory`'s internal packages. When complete, update metrics and diagrams so the team sees tangible progress. This makes legacy migration measurable, reviewable, and avoids massive refactors with unclear impact.

### Progress assessment checklist

- [ ] Baseline is tied to a commit, tool version, and detection strategy.
- [ ] Violations are categorized and have stable fingerprints.
- [ ] Reports separate occurrence counts from unique violation counts.
- [ ] New violations are never masked by the legacy baseline.
- [ ] PlantUML is generated from the same model and saved as an artifact.
- [ ] Counting conventions for nodes, edges, cycles, and density stay consistent across runs.
- [ ] Graphs are reviewed for business meaning, APIs, and dependency direction.
- [ ] Each measurement notes split modules, removed dependencies, and remaining issues.

Measuring progress with violations and graphs turns modularization from an abstract goal into an evidence-driven series of changes. Violation counts show which rules are still broken; the graph shows how modules relate to one another. By keeping measurements consistent and explaining each change, the team can pay down architectural debt step by step while preserving the legacy system's ability to evolve.

### References

- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Spring Modulith API — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith API — `Violations`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/Violations.html)
