# Checking Changes to the Module Graph JSON

Within **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**, Spring Modulith helps generate documentation for application module boundaries and observe interactions across a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation. When upgrading library versions or modifying source code, the **module graph JSON** can change due to module detection behavior, dependency classification, or metadata serialization.

In the **Versions** chapter, the goal of **"Checking Changes to the Module Graph JSON"** is to build a workflow to capture, normalize, compare, and classify changes in module graph data before and after an upgrade. The result must answer a critical question: **did the module architecture genuinely change, or did only the JSON representation and output environment change?**

## 1. What Does the Module Graph JSON Represent?

`ApplicationModules` analyzes application structure based on packages, public APIs, Java references, Spring components, event listeners, and module detection configuration. Spring Modulith can expose that model in **Spring Boot Actuator** as JSON via the `/actuator/modulith` endpoint.

```mermaid
flowchart LR
    A["Source code + module detection config"] --> B["ApplicationModules"]
    B --> C["Actuator: /actuator/modulith"]
    B --> D["Documenter: diagrams/C4/PlantUML"]
    C --> E["JSON snapshot"]
    E --> F["Normalize and compare"]
    F --> G["Classify architectural changes"]
    G --> H["Approve / block / accept change"]
```

This is an **architectural relationship model inferred from code**, not runtime call statistics. For example, a `billing` module listening to an `OrderCompleted` event type defined by `order` creates a dependency edge **billing → order**, while the runtime event flow runs **order publishes → billing receives**. Tracing, event metrics, and context propagation help verify live behavior, though they do not generate every edge in the static model.

A single JSON snapshot does not prove a listener succeeded, an event was emitted, or a span propagated across threads. For a complete evaluation, cross-check the module graph against architecture tests and corresponding telemetry.

## 2. Reading the Actuator JSON Structure Correctly

Minimal example of a `GET /actuator/modulith` response:

```json
{
  "inventory": {
    "basePackage": "com.acme.shop.inventory",
    "displayName": "Inventory",
    "dependencies": []
  },
  "order": {
    "basePackage": "com.acme.shop.order",
    "displayName": "Order",
    "dependencies": [
      {
        "target": "inventory",
        "types": ["USES_COMPONENT"]
      }
    ]
  },
  "billing": {
    "basePackage": "com.acme.shop.billing",
    "displayName": "Billing",
    "dependencies": [
      {
        "target": "order",
        "types": ["EVENT_LISTENER"]
      }
    ]
  }
}
```

Meaning of the fields:

| JSONPath | Meaning | How to evaluate when changed |
|---|---|---|
| `$.{moduleName}` | Key is the module's **technical identifier** | Module added, removed, or renamed; inspect packages and detection strategy |
| `$.{moduleName}.displayName` | Human-readable display name | May simply be a documentation label change |
| `$.{moduleName}.basePackage` | Root Java package of the module | Usually a structural/package change requiring review |
| `$.{moduleName}.dependencies[]` | Outgoing dependencies **from** the current module | Each entry indicates a target module the source depends on |
| `dependencies[].target` | Technical identifier of the target module | Architectural edge added, removed, or re-directed |
| `dependencies[].types[]` | Detected dependency types | Check the cause of the classification change |
| `$.{moduleName}.parent` | Parent module name, if nested | Determine whether hierarchy changed or schema differs |
| `$.{moduleName}.nested` | List of nested modules, if any | Verify nested module arrangement |

Officially documented dependency types include:

- `DEFAULT`: dependency based on ordinary type references.
- `USES_COMPONENT`: module uses a Spring bean/component from another module.
- `EVENT_LISTENER`: dependency arising from listening to an event provided by another module.

A single target may contain **multiple types**. For example, `["EVENT_LISTENER", "USES_COMPONENT"]` means both relationship types exist between those two modules. Do not treat them as two separate business edges merely because the `types` array has two elements.

This payload is **not an OpenAPI schema** and should not be assumed to be a long-term stable public API contract. When comparing across Spring Modulith releases, verify each version's actual behavior and know which fields matter to the architecture team.

## 3. Differences Across Release Lines

Official documentation highlights important history regarding endpoint names and published metadata fields:

| Documentation line | What to remember |
|---|---|
| Spring Modulith **0.2.x** | Legacy docs describe `/actuator/applicationmodules`; do not assume the modern URL when checking very old releases |
| Spring Modulith **1.0.x – 1.3.x** | Docs describe `/actuator/modulith` and core fields: module name, `displayName`, `basePackage`, `dependencies`, `target`, `types` |
| Spring Modulith **1.4.x** | The official JSON table also documents `parent` and `nested`; note this reflects a change in the **documentation table** versus 1.3, not proof of the exact runtime version that first added those fields |
| Spring Modulith **2.x** | Current docs continue describing `parent`, `nested`, and the dependency types above; always verify the payload of the running build |

Do not infer from the table that all 1.3 releases definitely **lack** `parent`/`nested`: nested modules were supported starting in 1.3, whereas published documentation across versions varies. Check the live JSON or release notes/changelog of the target release to verify transition details.

`/actuator` is the **discovery endpoint** returning `_links`; `/actuator/modulith` is what returns the module map. Do not capture `/actuator` JSON as a module graph baseline. If the application uses a custom management base path, the URL differs; obtain it from Actuator config or the discovery response.

To upgrade the library, check the **compatibility matrix** between Spring Boot and Spring Modulith and use a BOM from the same release line. Do not upgrade only `spring-modulith-actuator` while leaving `spring-modulith-core`, docs, and observability on incompatible versions.

## 4. Preparing Environments for Two Comparable Snapshots

For reliable comparisons, separate changes caused by the **upgrade** from changes caused by **configuration or source code**. Each snapshot should record:

| Field | Example | Why it is needed |
|---|---|---|
| `gitCommit` | `8ac7d31` | Pinpoints exact source code |
| `springBootVersion` | Build value | Controls for Actuator and module discovery differences |
| `springModulithVersion` | Resolved dependency value | Cross-checks the exact release line documentation |
| `applicationProfile` | `architecture-test` | Different profiles can start the app in different contexts |
| `moduleDetection` | `direct-subpackages` or `explicitly-annotated` | Can change recognized module count and packages |
| `endpointPath` | `/actuator/modulith` | Tracks URL or base path changes |
| `captureTime` | UTC ISO-8601 | Enables auditing captured artifacts |
| `artifactHash` | SHA-256 of JAR/image | Prevents comparing a stale image against a new build |

Example configuration to access `modulith` in a verification environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith
```

In Gradle, you can use the Spring Modulith insight starter if the app also needs observability, or just actuator support when only reading the JSON:

```groovy
dependencies {
    // Spring Modulith and Spring Boot BOMs are configured in the project build.
    runtimeOnly("org.springframework.modulith:spring-modulith-actuator")
    runtimeOnly("org.springframework.boot:spring-boot-starter-actuator")
}
```

If `spring-modulith-starter-insight` is already present, there is no need to re-declare standalone actuator support just to view the graph. The runtime environment needs the right dependencies and endpoint exposure configuration; in production, protect the endpoint behind a management network and proper authentication because the graph reveals internal structure.

Capture snapshots in controlled environments using the same procedure, for example against a local application:

```bash
# Run once against the pre-upgrade version.
curl --fail --silent --show-error \
  --header 'Accept: application/json' \
  --output baseline.json \
  http://localhost:8080/actuator/modulith

# Run after deploying the upgraded build into an equivalent test environment.
curl --fail --silent --show-error \
  --header 'Accept: application/json' \
  --output candidate.json \
  http://localhost:8080/actuator/modulith
```

Preserve the artifact and corresponding build metadata for each run. Store outputs in access-controlled CI artifacts; avoid committing internal topology/packages directly to public repositories. Never embed tokens in scripts or commit credentials. `curl --fail` must exit cleanly and the response file must be a valid JSON module map before using it as a baseline.

## 5. Change Example: Raw JSON Is Easy to Misread

Suppose before upgrading there are two modules, `order` and `billing`:

**Before snapshot:**

```json
{
  "order": {
    "displayName": "Order",
    "basePackage": "com.acme.shop.order",
    "dependencies": []
  },
  "billing": {
    "displayName": "Billing",
    "basePackage": "com.acme.shop.billing",
    "dependencies": [
      { "target": "order", "types": ["EVENT_LISTENER", "USES_COMPONENT"] }
    ]
  }
}
```

**After snapshot:**

```json
{
  "billing": {
    "basePackage": "com.acme.shop.billing",
    "displayName": "Billing",
    "nested": [],
    "dependencies": [
      { "types": ["USES_COMPONENT", "EVENT_LISTENER"], "target": "order" }
    ]
  },
  "order": {
    "basePackage": "com.acme.shop.order",
    "displayName": "Order",
    "nested": [],
    "dependencies": []
  }
}
```

`git diff` across these two files reports numerous changed lines: inverted key order, reordered `types`, added `nested: []`, reordered properties. Yet **both snapshots share identical module identifiers, packages, display names, and dependency sets**. If project policy treats absent `nested` and an empty array as equivalent, this represents **no architectural change**.

Conversely, if the new snapshot changes `billing.dependencies` to `[]`, the `billing → order` edge has vanished. That is a change requiring code and design review, even if the application builds and `ApplicationModules.verify()` still passes.

## 6. Normalizing for Semantic Comparison

When writing regression checks for the module graph, include **two verification layers**:

1. **Schema check**: input is a map of modules, each module has properly typed `basePackage` and `dependencies`, and each dependency has a valid `target` and `types` array. If a required field is missing, fail immediately rather than silently defaulting to an empty array.
2. **Architecture check**: normalize key/module/dependency/type ordering; compare identifiers, `basePackage`, `parent`/`nested`, and typed edges.

Recommended normalization rules:

| Property | Normalization approach | Why |
|---|---|---|
| Module object keys | Sort by identifier | Key ordering in a JSON object carries no architectural meaning |
| `dependencies[]` | Sort by `target` | Different module traversal orders must not count as changes |
| `types[]` | Sort and detect duplicates if any | `["DEFAULT","EVENT_LISTENER"]` and its reverse mean the same thing |
| `nested[]` | Sort child names; consider `undefined` ≈ `[]` | Apply only once agreed that no nested modules equals empty |
| `parent` | Normalize absent to `null` if semantically equivalent | Avoid false diffs when a release omits an optional field |
| `displayName` | Compare in a separate metadata group | Label changes carry different risk than dependency changes |
| Unrecognized JSON fields | Emit a schema evolution warning | Should not be silently ignored during version upgrades |

Do not normalize `module identifier` or `basePackage` case-insensitively. Module names and packages are significant for references. Likewise, do not collapse all dependency types into a boolean "edge exists": if `EVENT_LISTENER` becomes `USES_COMPONENT`, the coupling model fundamentally changed even though the target stayed the same.

## 7. A JSON Comparison Tool with Structural Validation

The Node.js script below can run standalone on two snapshot files. It normalizes ordering, compares modules/packages/hierarchy/edges/types, catches invalid schemas, and returns exit codes for CI. This is an **illustrative project-built tool**, not an official Spring Modulith command.

Save the script as `compare-modulith-graph.mjs` in your project:

```javascript
import { readFileSync } from "node:fs";

const [beforePath, afterPath] = process.argv.slice(2);

if (!beforePath || !afterPath) {
  console.error("Usage: node compare-modulith-graph.mjs before.json after.json");
  process.exit(1);
}

function fail(message) {
  throw new Error(message);
}

function isObject(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function sortedUnique(values, where) {
  if (!Array.isArray(values) || values.some((v) => typeof v !== "string")) {
    fail(where + " must be a string array");
  }
  if (new Set(values).size !== values.length) {
    fail(where + " contains duplicate entries");
  }
  return [...values].sort();
}

function normalize(json, fileName) {
  if (!isObject(json)) fail(fileName + ": expected a module map");
  const modules = new Map();

  for (const [id, module] of Object.entries(json)) {
    if (!isObject(module)) fail(id + ": expected module object");
    if (typeof module.basePackage !== "string" || !module.basePackage) {
      fail(id + ": missing basePackage");
    }
    if (!Array.isArray(module.dependencies)) {
      fail(id + ": missing dependencies array");
    }
    if (module.parent != null && typeof module.parent !== "string") {
      fail(id + ": parent must be a string or absent");
    }
    if (module.nested != null && !Array.isArray(module.nested)) {
      fail(id + ": nested must be an array or absent");
    }

    const deps = new Map();
    for (const dep of module.dependencies) {
      if (!isObject(dep) || typeof dep.target !== "string"
          || !dep.target || !Array.isArray(dep.types)) {
        fail(id + ": invalid dependency");
      }
      if (deps.has(dep.target)) {
        fail(id + ": duplicate target " + dep.target);
      }
      deps.set(dep.target, sortedUnique(
        dep.types, id + " -> " + dep.target + " types"
      ));
    }

    modules.set(id, {
      basePackage: module.basePackage,
      displayName: module.displayName ?? id,
      parent: module.parent ?? null,
      nested: sortedUnique(module.nested ?? [], id + ".nested"),
      dependencies: Object.fromEntries(
        [...deps.entries()].sort(([a], [b]) => a.localeCompare(b))
      )
    });

    // When a new field appears in the schema, reviewers should inspect its meaning.
    const known = new Set([
      "basePackage", "displayName", "parent", "nested", "dependencies"
    ]);
    const unknown = Object.keys(module).filter((key) => !known.has(key));
    if (unknown.length) {
      console.warn(fileName + ": " + id
        + " has additional fields: " + unknown.join(", "));
    }
  }

  for (const [id, module] of modules) {
    for (const target of Object.keys(module.dependencies)) {
      if (!modules.has(target)) {
        fail(id + ": unknown dependency target " + target);
      }
    }
  }
  return Object.fromEntries(
    [...modules.entries()].sort(([a], [b]) => a.localeCompare(b))
  );
}

function compare(before, after) {
  const findings = [];
  const ids = [...new Set([
    ...Object.keys(before), ...Object.keys(after)
  ])].sort();

  for (const id of ids) {
    const a = before[id];
    const b = after[id];

    if (!a) {
      findings.push("ADDED MODULE " + id);
      continue;
    }
    if (!b) {
      findings.push("REMOVED MODULE " + id);
      continue;
    }

    for (const field of ["basePackage", "displayName", "parent", "nested"]) {
      if (JSON.stringify(a[field]) !== JSON.stringify(b[field])) {
        findings.push("CHANGED " + id + "." + field
          + ": " + JSON.stringify(a[field])
          + " -> " + JSON.stringify(b[field]));
      }
    }

    const targets = [...new Set([
      ...Object.keys(a.dependencies),
      ...Object.keys(b.dependencies)
    ])].sort();

    for (const target of targets) {
      const oldTypes = a.dependencies[target];
      const newTypes = b.dependencies[target];
      if (!oldTypes) {
        findings.push("ADDED EDGE " + id + " -> " + target);
      } else if (!newTypes) {
        findings.push("REMOVED EDGE " + id + " -> " + target);
      } else if (JSON.stringify(oldTypes) !== JSON.stringify(newTypes)) {
        findings.push("CHANGED EDGE TYPES " + id + " -> " + target
          + ": " + oldTypes.join(",")
          + " -> " + newTypes.join(","));
      }
    }
  }
  return findings;
}

try {
  const before = normalize(
    JSON.parse(readFileSync(beforePath, "utf8")), beforePath
  );
  const after = normalize(
    JSON.parse(readFileSync(afterPath, "utf8")), afterPath
  );

  const findings = compare(before, after);
  if (findings.length) {
    console.log(findings.join("\n"));
    process.exitCode = 2; // Changes detected that require review.
  } else {
    console.log("No normalized module graph changes.");
  }
} catch (error) {
  console.error("Invalid module graph: " + error.message);
  process.exitCode = 1; // Input/schema/JSON syntax error.
}
```

How to run once both snapshot files are saved:

```bash
node compare-modulith-graph.mjs baseline.json candidate.json
```

Exit code convention: **0** = no changes across checked fields; **1** = input/schema error; **2** = changes detected requiring review. The pipeline can block exit codes 1 or 2, requiring a reviewer to confirm intentional differences. The script can be extended to **fail on new fields** instead of only warning, suited for projects enforcing strict schema checks.

**Illustrative limitations:** this script requires `target` to exist in the module map; if your system uses a different representation (such as a filtered snapshot or custom nested module representation), write an adapter matching your real data rather than disabling validation. In this example, an absent `displayName` defaults to the identifier; when a release switches from omitting `displayName` to emitting a label differing from the identifier, that surfaces as a metadata change worth reviewing. To strictly distinguish "absent field" from "present field," replace the default with a distinct sentinel value.

## 8. Classifying Pre/Post-Upgrade Changes

Not all diffs carry the same severity. A review table helps the development team decide:

| Category | Example | Recommended review level |
|---|---|---|
| **Formatting-only** | Reordered modules, reordered `types` | Ignore after normalization |
| **Optional field/schema** | Added `nested: []` or new metadata field | Check parser and API consumer compatibility |
| **Display metadata** | `displayName` changed | Review display labels in docs/dashboards |
| **Module added/removed** | Added `shipping`, removed `legacyReports` | Review ownership, APIs, migration |
| **Module identity/package** | Technical key or `basePackage` changed | Review references, detection, boundaries |
| **Edge added** | New `billing → inventory` | Review coupling and architecture rules |
| **Edge removed** | `billing → order` vanished | Verify intentional refactor vs. detection issue |
| **Edge type changed** | `EVENT_LISTENER` became `USES_COMPONENT` | Review switch from event to direct bean call and coupling change |
| **Hierarchy changed** | Module moved into/out of `parent`, `nested` | Review nested module visibility and access |
| **Endpoint unavailable** | 404/401/403 or HTML response | This is an HTTP/config/auth issue, **not** an empty JSON graph |

An **edge removed** change is not automatically a bug: it can be the positive outcome of reducing coupling. What matters is evidence of an intentional refactor, updated architecture tests, and preserved business interactions.

### Example Reviewable Report

```text
Before build: commit a1b2c3, Spring Modulith 1.x, profile architecture-test
After build:  commit d4e5f6, Spring Modulith 2.x, profile architecture-test

NO CHANGE:    billing -> order, EVENT_LISTENER
NEW MODULE:   notifications
ADDED EDGE:   notifications -> order, EVENT_LISTENER
REMOVED EDGE: billing -> inventory, USES_COMPONENT
METADATA:     order.displayName "Orders" -> "Order Management"
SCHEMA:       order.nested [] appeared in new payload

Technical conclusion:
- Review 2 dependency changes and module addition;
- Verify displayName in docs;
- nested [] is likely a representation change rather than adding nested modules.
```

This is solely an **illustrative mock report**, not test output from the module under study.

## 9. Separating Schema Errors from Architectural Changes

In CI, separate two distinct checks to isolate root causes quickly:

**Group A — schema compatibility:**

- Endpoint returns `2xx` and an appropriate `Content-Type`; payload parses as a JSON object.
- Top-level module map is present—not an error page, `_links` list, or log payload.
- Every module has properly typed `basePackage` and `dependencies[]` (matching the active release structure).
- Every `dependencies[].target` is a valid module name within the snapshot; every `types[]` is a string array.
- New fields or new dependency types are reported rather than silently ignored.

**Group B — architecture assertions:**

- Core modules (e.g. `order`, `billing`) exist with expected identifiers.
- No cycles or unauthorized module boundary violations exist.
- Mandatory edges agreed upon by the architecture team remain present.
- Sensitive new edges (e.g. a domain module directly depending on another module's adapter) require approval.
- Before/after snapshots use the same module detection strategy to avoid false positives.

Example architecture test in JUnit:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    private final ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

    @Test
    void architectureIsValid() {
        modules.verify();
    }

    @Test
    void criticalDependencyStillExists() {
        var billing = modules.getModuleByName("billing").orElseThrow();

        assertThat(billing.getDirectDependencies(modules)
                .containsModuleNamed("order"))
                .as("billing listens to the event contract exposed by order")
                .isTrue();
    }
}
```

`verify()` detects cycles and boundary violations **across existing dependencies**; by itself it does not guarantee every expected edge still exists. The second assertion explicitly guards a **direct** dependency the team decided to retain. Omit that assertion if the real integration happens dynamically over a message broker or adapter without a static Java type dependency.

## 10. Diagnosing Unusual Diffs

### 10.1. All Modules Disappear After Upgrade

Check the root class passed to `ApplicationModules.of(...)`, package layout, `spring.modulith.detection-strategy`, `@Modulithic(additionalPackages = ...)`, and the new build's classpath. With a custom `ApplicationModuleDetectionStrategy`, placing its code and registration in `src/test` may affect only test-generated docs while runtime Actuator falls back to the default strategy. Runtime configuration must reside in production sources.

### 10.2. Only Edge Types Changed

If `billing → order` remains present yet `EVENT_LISTENER` disappears, check `@EventListener`/`@ApplicationModuleListener` signatures, event type ownership, Spring bean injection patterns, and API changes across versions. Never conclude events stopped running solely from a static diff; verify with integration tests and tracing.

### 10.3. Same Code Produces Different JSON in Test vs. Production

Compare Git commits, resolved dependencies, image digests, profiles, auto-configuration, and module detection. `ApplicationModules` tests may scan different sources than the runtime endpoint. Do not pull JSON from an old staging environment, compare it against current `main`, and blame Spring Modulith.

### 10.4. Endpoint Returns 404, 401, or 403

404: check `spring-modulith-actuator`, endpoint exposure, management base path, and whether an older release used `applicationmodules`. 401/403: check authentication and authorization. With Spring Boot Actuator, HTTP exposure must be explicitly enabled, and production should restrict access to authorized management networks.

### 10.5. Diagram Changed While Normalized JSON Is Unchanged

`Documenter` offers options for diagram style, dependency depth, dependency type filters, and rendering; renderers may adjust layout. When semantic JSON diff is zero yet C4/PlantUML visuals differ, inspect `DiagramOptions`, PlantUML/Mermaid renderers, docs versions, and templates before altering architecture.

### 10.6. JSON Unchanged While New Runtime Interactions Appear

The module graph is a static model. Events routed dynamically via a broker or HTTP, reflective calls, or new adapters without explicit Java type dependencies may leave the graph unchanged. Inspect metrics, traces, integration tests, and message schemas; add integration diagrams alongside the module graph if needed.

## 11. CI Strategy and Version Migration

A pre-upgrade verification pipeline can follow this sequence:

```mermaid
flowchart TD
    A["Lock baseline from old version"] --> B["Record commit, dependencies, config"]
    B --> C["Capture candidate JSON from new build"]
    C --> D{"Endpoint + JSON schema valid?"}
    D -->|"No"| E["FAIL: analyze exposure/schema error"]
    D -->|"Yes"| F["Normalize modules, edges, types"]
    F --> G{"Semantic diff present?"}
    G -->|"No"| H["PASS structure, proceed to runtime tests"]
    G -->|"Yes"| I["Review modules/edges/types/hierarchy"]
    I --> J{"Accepted?"}
    J -->|"No"| K["Fix code/config, re-compare"]
    J -->|"Yes"| L["Update baseline + regression tests"]
    L --> H
```

Suggested gate layout:

1. **Build compatibility gate:** Spring Boot and Spring Modulith belong to a supported matching line; dependency tree does not mix core/actuator/observability versions.
2. **Schema gate:** endpoint returns valid data, parser recognizes core schema; new fields are reviewed.
3. **Architecture gate:** `modules.verify()` and critical module/edge assertions pass; semantic diffs are reviewed.
4. **Runtime gate:** HTTP, event listener, publication registry, and tracing/context propagation tests pass; the JSON graph cannot replace these checks.
5. **Documentation gate:** regenerate diagrams/module canvas and update release notes and baseline once changes are accepted.

**Baseline management:** never automatically overwrite `baseline.json` with `candidate.json` when CI detects a diff. Architecture owners review changes first; archive old baseline artifacts with their version/commit for comparison and rollback. For large module graphs, summarize changed edges alongside attached normalized snapshots so reviewers can trace details.

## 12. Hands-On Exercise Across Versions

You can create two modules, `ordering` and `notification`, in a sample application and walk through:

1. Create `OrderPlaced` in `ordering`; give `notification` an `@EventListener` handling that event. Run `ApplicationModules.of(...)` tests to confirm the `notification → ordering` dependency.
2. Capture `baseline.json` from `/actuator/modulith` and save build metadata. Verify actual module count, identifiers, and dependency types.
3. On a candidate with identical source, reorder only JSON keys and `types[]` (in a copy used for the demo); the normalization script must report **No normalized module graph changes**.
4. Add a real constructor-injected dependency to another module, rebuild, and capture a new snapshot; the script must report **ADDED EDGE** or **CHANGED EDGE TYPES** depending on prior edges.
5. Replace `@EventListener` with a dynamic bridge that does not reference the event type (for demo purposes only), capture a snapshot, and compare the static graph against runtime behavior.
6. Enable or switch the detection strategy in an experimental build; identify why module identifiers and edges change. Restore the proper configuration before concluding.
7. Test an invalid schema payload (`dependencies` removed, invalid JSON) in a data copy; the script must return exit code **1** rather than printing "no changes."
8. Update architecture assertions once an intentional change is confirmed and regenerate the graph/documentation.

**Completion criteria:** distinguish false diffs caused by ordering or optional schema fields from real module/edge changes; diagnose root causes before fixing; use Actuator, `ApplicationModules`, `Documenter`, metrics, and tracing according to each tool's role.

## 13. Pre-Approval Upgrade Checklist

- [ ] Verified Spring Boot/Spring Modulith versions, BOM, artifact hash, root package, and detection strategy.
- [ ] Used the correct endpoint for each version: `applicationmodules` when comparing legacy versions; `modulith` for modern releases.
- [ ] Confirmed snapshot is a valid JSON module map—not `/actuator`, an error page, or output from a different build.
- [ ] Normalized key order, `dependencies[]`, and `types[]`.
- [ ] Defined clear handling for absent, empty, or differing `parent`/`nested` values.
- [ ] Tracked metadata/schema changes separately from module identifier and dependency changes.
- [ ] Confirmed all added/removed/repackaged modules and added/removed/retyped edges are intentional.
- [ ] Kept `ApplicationModules.verify()` tests alongside assertions for mandatory constraints.
- [ ] Verified module canvas/diagrams and runtime tracing/metrics for behavior-related changes.
- [ ] Updated baseline through review, traceable to commit, version, and approval rationale.
- [ ] Secured the internal architecture endpoint against unintended public network exposure.

### Official References

- [Spring Modulith 2.2 — Production-ready Features: Application Module Actuator](https://docs.spring.io/spring-modulith/reference/production-ready.html)
- [Spring Modulith 1.4 — JSON structure in Production-ready Features](https://docs.spring.io/spring-modulith/reference/1.4/production-ready.html)
- [Spring Modulith 1.3 — JSON structure in Production-ready Features](https://docs.spring.io/spring-modulith/reference/1.3/production-ready.html)
- [Spring Modulith 0.2 — Reference documentation (legacy `applicationmodules` endpoint)](https://docs.spring.io/spring-modulith/docs/0.2.0/reference/html/)
- [Spring Modulith — Fundamentals: ApplicationModules and module detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Spring Boot compatibility](https://docs.spring.io/spring-modulith/reference/)
