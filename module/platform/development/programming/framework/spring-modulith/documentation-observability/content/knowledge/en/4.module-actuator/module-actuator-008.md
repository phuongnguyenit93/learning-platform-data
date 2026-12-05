# Stabilizing the Endpoint Contract Across Versions

## Learning Objectives

After this lesson, you will be able to:

- Describe the **data contract** of the Spring Modulith Actuator `/actuator/modulith` endpoint and distinguish it from business APIs owned by your application.
- Identify the kinds of changes that occur when upgrading Spring Modulith, Spring Boot, or modifying application module structure.
- Design compatibility strategies for dashboards, architecture checkers, inventory tools, or automation reading JSON from the endpoint.
- Write checks for **schema, references, and module graph changes** to catch regressions before deployment.
- Decide when to consume the framework's endpoint directly versus when to build a **stable application-owned contract** with its own versioning.
- Maintain proper requirements for endpoint exposure, authorization, and runtime observability in Spring Boot.

## 1. Context: The Module Graph Can Become Input to Other Systems

In the **Spring Modulith Documentation & Observability** learning module, we use Spring Modulith to describe *application module* boundaries and observe interactions across parts of a Spring Boot application. Module graphs, Actuator, event metrics, tracing, and context propagation answer different architectural and operational questions. Among them, **Module Actuator** provides a way to read module structure from a running application.

For example, an e-commerce system has three modules:

- `orders`: creates orders and orchestrates state;
- `inventory`: reserves and deducts stock;
- `payments`: handles payment operations.

An internal tool periodically reads `GET /actuator/modulith` to detect new modules, unintended dependencies, or changes across releases. Initially, the tool is only used for observation. Over time, it can become an input to governance reports, CI checks, and deployment dashboards.

At that point, a seemingly simple change—renaming a module, changing a package, upgrading Spring Modulith, or extending the JSON—can break consuming applications. This is why **version-aware endpoint contract management** is necessary.

> **Main point:** `/actuator/modulith` is a framework-provided endpoint; **it is not by default a public API with `/v1`, `/v2` paths or compatibility guarantees controlled by the application team**. When consumers rely on the data, the development team must clearly define which parts of the contract they depend on, against which version, and verify those assumptions upon change.

## 2. Distinguishing Three Layers of Versioning

The word "version" in this context has at least three meanings:

| Version Layer | Who Controls It? | Example Change | Impact |
| --- | --- | --- | --- |
| **Spring Modulith version** | Spring Modulith project; application team selects the dependency version | A release adds a JSON field or changes how nested modules are modeled | The shape or semantics of endpoint data may differ. |
| **Spring Boot / Actuator version** | Spring Boot project; application team selects dependencies/config | Changes to endpoint exposure, security, or management paths | Consumers may lose access to the endpoint even when module metadata is intact. |
| **Internal tool contract version** | Team owning the dashboard/adapter/API | `v1` supports `id`, `dependencies`; `v2` adds module hierarchy | Can proactively guarantee compatibility and manage migrations. |

**Do not equate** library version with the version of an application-built API. A project running Spring Modulith 2.x does not mean `/actuator/modulith` automatically becomes `/actuator/v2/modulith`. Conversely, an internal adapter can keep `v1` stable across multiple dependency upgrades if it transforms the data compatibly.

You should record **Spring Boot version, Spring Modulith version, Java version, and module detection configuration** in release notes. A change in application source package structure can also alter the JSON even when neither dependency changes version.

## 3. The Actual Contract of Module Actuator

### 3.1. Enabling the Endpoint

Spring Modulith provides `spring-modulith-actuator`; if you already use `spring-modulith-starter-insight`, the Actuator component is typically included by the starter. Add Spring Boot Actuator accordingly if not using the Insight starter.

Maven example using a Spring Modulith BOM compatible with your project's Spring Boot version:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-actuator</artifactId>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
~~~

To permit HTTP access to the endpoint in a protected environment:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith
~~~

Spring Boot does not expose all management endpoints over HTTP by default; **only `health` is exposed by default** in standard Spring Boot configurations. Enabling `modulith` over HTTP must be paired with access control and network security.

When the application uses the default base path and port, the URL is typically:

~~~http
GET /actuator/modulith HTTP/1.1
Host: localhost:8080
~~~

The path can differ when the development team configures `management.endpoints.web.base-path`, a context path, a management port, or path mapping. **Do not hard-code the URL in consumers** if the application has multiple deployment environments; store the management URL in the consuming tool's configuration.

### 3.2. JSON Is a Map of Modules Keyed by Technical Name

Official Spring Modulith documentation describes JSON with **each module's technical name as a root-level key**. Illustrative example:

~~~json
{
  "orders": {
    "displayName": "Orders",
    "basePackage": "com.example.shop.orders",
    "dependencies": [
      {
        "target": "inventory",
        "types": ["USES_COMPONENT"]
      },
      {
        "target": "payments",
        "types": ["EVENT_LISTENER"]
      }
    ]
  },
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.example.shop.inventory",
    "dependencies": []
  },
  "payments": {
    "displayName": "Payments",
    "basePackage": "com.example.shop.payments",
    "dependencies": []
  }
}
~~~

This is **mock data** with e-commerce modules to illustrate the **structure** published by Spring Modulith; actual dependencies and directions depend on the source code.

| JSONPath | Meaning |
| --- | --- |
| `$.{moduleName}` | Technical module name key, also the target referenced by `dependencies[].target`. |
| `$.{moduleName}.displayName` | Human-friendly display name. |
| `$.{moduleName}.basePackage` | Java base package used by the module. |
| `$.{moduleName}.dependencies[]` | Outgoing dependency relationships from the current module. |
| `$.{moduleName}.dependencies[].target` | Technical name of the module being depended upon. |
| `$.{moduleName}.dependencies[].types[]` | Relationship types, such as `DEFAULT`, `USES_COMPONENT`, `EVENT_LISTENER`. |
| `$.{moduleName}.parent` | Parent module name, if present; in versions supporting nested modules. |
| `$.{moduleName}.nested` | Names of nested modules, if present; in versions supporting nested modules. |

**Version note:** Documentation for 1.3/1.4/2.1/2.2 describes the `parent` and `nested` fields for nested modules. For applications running older releases or without nested modules, **do not assume these two fields are always present**. During maintenance, consult the documentation for the exact deployed release.

Things you **should not assume**:

- That the root always has a `modules` field containing an array: the documented format uses an **object with dynamic keys**.
- That the payload includes `schemaVersion`, `apiVersion`, or `appVersion`: these are **not fields described** in the Module Actuator sample contract.
- That `dependencies[]` or `types[]` have a stable order suitable for string comparison.
- That every module always has the exact same set of optional fields.
- That `displayName` is immutable and suitable as a long-term identifier.
- That this JSON is a runtime interaction ledger: it is **module structural information**, not an execution timeline or business outcome data.

### 3.3. The Endpoint Does Not Guarantee Business Correctness

If the module graph confirms `orders` properly depends on `payments`' API, that helps understand **interaction design**, not whether money was charged accurately or an event was processed exactly once. To verify operations, combine Actuator with metrics, distributed traces, and context propagation; to prove business rules, you need tests, transactions, idempotency, and reconciliation.

In other words, **endpoint stability** is a problem of consuming metadata across versions. It is independent of the question **whether a business workflow is valid**.

## 4. What Changes Break the Contract?

Suppose a dashboard reads JSON from `/actuator/modulith`. We should distinguish:

| Change | Example | Risk to Consumer | Mitigation |
| --- | --- | --- | --- |
| **Shape change** | Root map becomes an array, `dependencies` renamed | Can break parsers immediately. | Treat as a breaking contract change; needs an adapter or controlled consumer upgrade. |
| **Data type change** | `types` changes from array to string | Deserialization failure or wrong type usage. | Schema tests catch before release. |
| **Required field removed** | Missing `basePackage` that tools rely on | Data loss or processing failure. | Check minimal contract and clear fallback rules. |
| **Optional field added** | `parent` added for nested module | Strict consumers may reject even though old fields still work. | Prefer parsers that tolerate unknown fields; adopt new capabilities later. |
| **Module identifier renamed** | `orders` becomes `sales-orders` | Dashboard loses history; graph diff sees node removed/added. | Build mapping/migration if IDs are persisted. |
| **Display name changed** | `Orders` becomes `Order Management` | UI changes; should not break references. | Use technical key for identity, `displayName` only for display. |
| **Path/exposure changed** | `/actuator` base path changed, endpoint not exposed | Returns 404/401/403 even though payload is unchanged. | Configure URL and permissions; test connectivity separately. |
| **New dependency type added** | Framework adds a new `types[]` value | Closed enum parser may fail. | Handle unknown values per policy; log for review. |
| **Graph restructuring** | `inventory` becomes a nested module; `basePackage` changes | May be an **intentional architectural change**, not a framework regression. | Review via architectural diff; decide whether to accept. |
| **Module model definition changed** | Module detection customization added | Payload changes even with unchanged framework version. | Inspect module detection config alongside source revision. |

The two axes—**data compatibility** and **architectural compatibility**—must be evaluated separately. Renaming a module may be right for a refactor yet still break a dashboard; conversely, JSON with a completely valid shape can still contain dependencies that violate intended boundaries.

## 5. Compatibility Policies by Consumer

Not every consumer needs the same level of commitment.

| Consumer | Goal | Recommended Policy |
| --- | --- | --- |
| **Operators inspecting directly via curl** | Investigate current state | Can read the running release's endpoint directly, consulting that release's docs. |
| **Internal dashboard sharing deployment cycle** | Display modules and relationships | Direct consumption with contract tests and synchronized deployment. |
| **CI tool checking architecture drift** | Compare source build against baseline | Normalize graph, validate schema, and review intentional changes. |
| **Multi-team system with independent release cycles** | Collect metadata across apps/version lines | Build an adapter to a stable schema owned by the platform. |
| **External customers or partners** | Long-term committed integration | Consider a dedicated API with versioning, auth, compatibility policy, and public docs; do not expose Actuator directly by default. |

### 5.1. When Is Direct Consumption Reasonable?

Consuming `/actuator/modulith` directly can be sufficient when:

- the tool and application are upgraded in the same release cycle;
- the number of consumers is small and ownership is clear;
- module keys are not stored as immutable identifiers across years;
- tests run against real deployable artifacts with a rollback path;
- access stays strictly within a protected management boundary.

Even in this case, consumers should **tolerate additional and optional fields**, validate only the required fields actually used, handle HTTP errors, and record the source application's version.

### 5.2. When Is a Dedicated Adapter Needed?

Create an adapter/facade layer when:

- a central dashboard reads data from multiple applications running different Spring Modulith releases;
- data is stored long-term to track architectural evolution;
- a public contract must be guaranteed across multiple independent teams;
- representation must change to suit another system, such as converting dynamic-key objects to a node array;
- `basePackage`, internal dependency details, or sensitive metadata must be hidden from user groups lacking viewing rights.

An adapter can run in an internal management gateway or metadata collector service without being embedded in the business application itself. The adapter reads the Modulith endpoint, **transforms it in a controlled manner**, and publishes a platform-defined API.

## 6. Example Design of a Stable Application-Owned Contract

Suppose we want to provide an internal endpoint:

~~~http
GET /internal/architecture/v1/modules HTTP/1.1
Host: architecture.example.internal
~~~

**Custom-designed** payload, not Spring Modulith's standard payload:

~~~json
{
  "schemaVersion": "1",
  "source": {
    "service": "shop-service",
    "springModulithVersion": "2.x",
    "applicationRevision": "abc123"
  },
  "modules": [
    {
      "id": "inventory",
      "name": "Inventory",
      "basePackage": "com.example.shop.inventory",
      "parentId": null,
      "dependencies": []
    },
    {
      "id": "orders",
      "name": "Orders",
      "basePackage": "com.example.shop.orders",
      "parentId": null,
      "dependencies": [
        {"targetId": "inventory", "kinds": ["USES_COMPONENT"]}
      ]
    }
  ]
}
~~~

**Conventions to state clearly in the adapter's documentation:**

1. `schemaVersion` is the **adapter's contract version**, managed by the application/platform team; Spring Modulith does not add this field to the original endpoint.
2. `source.springModulithVersion` and `source.applicationRevision` are metadata supplied by operations from build/deployment; sample values do not mean runtime can infer them automatically from Modulith JSON.
3. `modules` is an array **sorted by `id`**, avoiding dependence on property order in the original JSON object.
4. `dependencies` is sorted by `targetId`, and `kinds` by name, so snapshots and diffs stay stable.
5. `parentId: null` indicates no parent module in **adapter schema v1**; the adapter needs an explicit rule for interpreting an absent source field in older versions.
6. The `id` keys are the **source technical module names**, unless the team designs a dedicated ID mapping mechanism. If source names change, systems storing history need a migration.
7. API v1 has a clear policy when encountering an unknown `types[]` value: pass through verbatim, mark as unrecognized, or reject with a message, depending on the contract.

### 6.1. Responsibility Boundary Diagram

~~~mermaid
flowchart LR
    A["Spring Boot Application"] --> B["Spring Modulith\nGET /actuator/modulith"]
    B --> C["Adapter: validate schema\nand normalize graph"]
    C --> D["Internal API\n/v1/modules"]
    D --> E["Architecture Dashboard"]
    D --> F["CI Tools / Reports"]
    G["BOM + release notes"] --> A
    H["Contract tests"] --> C
    I["Baseline / diff"] --> F
~~~

The benefit of an adapter is keeping `/v1/modules` unchanged even if the framework endpoint evolves compatibly. In return, the adapter's owning team takes responsibility for versioning, testing, and handling bad data; an adapter cannot automatically turn every framework breaking change into a compatible one.

### 6.2. The "Tolerant Reader" Principle

Consumers should:

- read only the fields needed instead of assuming the whole JSON has a fixed set of properties;
- ignore unfamiliar new fields, yet **not silently ignore missing required fields**;
- distinguish `null`, an absent field, and an empty array according to the contract;
- not rely on module/dependency ordering from the raw JSON;
- validate data types, target references, duplicate or invalid technical names;
- track source releases to aid investigation when discrepancies arise.

**Tolerant reader does not mean swallowing every error.** For instance, if `dependencies[].target` cannot be found in the module list, the tool must report inconsistent data instead of producing a broken graph while still reporting pass.

## 7. Verifying the Contract with Real Data

A reliable verification pipeline should pass through three layers:

1. **Transport/access:** the endpoint exists, returns a valid response, and the caller is authorized.
2. **Schema/reference:** the JSON has the shape, types, and references expected by the consumer.
3. **Architectural drift:** how the module structure changed compared to an approved baseline.

These three layers need distinct error messages. Do not report "module deleted" when the request actually returned 401 or 404 due to Actuator misconfiguration.

### 7.1. Transport Layer: Fetching the Payload with Error Checking

Example run from a machine authorized to access the management endpoint in CI/staging:

~~~bash
curl --fail-with-body --silent --show-error \
  --header "Accept: application/json" \
  --output modulith.json \
  "http://localhost:8080/actuator/modulith"
~~~

If the endpoint is protected, CI must supply the appropriate authentication mechanism (token, mTLS, or gateway) per organizational policy; do not embed real credentials in scripts or repositories. Check both the HTTP status and error details. Port, base path, and scheme may vary by environment.

Note that the illustrative command uses `--fail-with-body` from curl versions that support it. In older environments, use an equivalent HTTP status check.

### 7.2. Schema Layer: Checking What the Consumer Requires

Here is an example with `jq` (a tool external to Spring Modulith) to validate the minimal structure. The example assumes every module has `displayName`, `basePackage`, and `dependencies` per the official JSON, with `parent` and `nested` optional.

~~~bash
jq -e '
  type == "object" and
  (to_entries | all(.[];
    (.key | type == "string") and
    (.value | type == "object") and
    (.value.displayName | type == "string") and
    (.value.basePackage | type == "string") and
    (.value.dependencies | type == "array") and
    ((.value.parent == null) or (.value.parent | type == "string")) and
    ((.value.nested == null) or (.value.nested | type == "array")) and
    (.value.dependencies | all(.[];
      (.target | type == "string") and
      (.types | type == "array") and
      (.types | all(.[]; type == "string"))
    ))
  ))
' modulith.json
~~~

This check is the **example's minimal contract**. It does not attempt to freeze the entire JSON structure and does not assume only exactly three `types[]` values exist, so consumers can recognize new values without crashing immediately.

Add a **reference check** step: every `dependencies[].target` must point to an existing module key; every non-null `parent` must also be a valid key; names in `nested` should match parent-child relationships if system policy requires.

Example checking `target` for every dependency:

~~~bash
jq -e '
  . as $graph
  | all(to_entries[];
      all(.value.dependencies[];
        .target as $target
        | $graph | has($target)
      )
    )
' modulith.json
~~~

These checks catch **non-conforming** payloads. They do not yet prove dependencies are permitted under architectural rules; that requires a dedicated rule set, such as verifying directly with Spring Modulith in tests.

### 7.3. Drift Layer: Normalize Before Comparing

Do not store snapshots by verbatim full-JSON comparison, because property order, module order, or array ordering can create noisy diffs. With `jq`, you can normalize the data as follows:

~~~bash
jq '
  to_entries
  | map({
      id: .key,
      displayName: .value.displayName,
      basePackage: .value.basePackage,
      parent: (.value.parent // null),
      nested: ((.value.nested // []) | sort),
      dependencies: (
        .value.dependencies
        | map({
            target: .target,
            types: (.types | sort)
          })
        | sort_by(.target)
      )
    })
  | sort_by(.id)
' modulith.json > module-graph.normalized.json
~~~

Then compare `module-graph.normalized.json` against the approved baseline in the repository or artifact store. When changes occur:

- If a valid module was added as required, review and update the baseline.
- If an unintended new dependency appears, block the merge or require the architecture owner to explain.
- If a required field disappeared due to a version upgrade, flag a **contract break** and fix the adapter first.
- If a base package changed due to refactoring, confirm the rename was intentional and update mappings/history if needed.

**Do not automatically overwrite the baseline after every build**, because then the check merely confirms that "the current state equals itself." A baseline requires a review step and justification for architectural changes.

### 7.4. Avoiding Overly Brittle Snapshot Tests

Separate testing levels:

| Testing Level | What to Keep Stable | What Not to Assert |
| --- | --- | --- |
| **Smoke** | Endpoint reachable in an authorized environment. | Do not require a fixed full module list if only smoke testing. |
| **Schema** | Properties, types, and references the consumer actually needs. | Do not assume "forbid all unknown properties." |
| **Semantic** | Target references point validly; organization's module rules. | Do not infer correct business workflows from the graph alone. |
| **Baseline/diff** | Architectural changes must be reviewed. | Do not compare raw JSON strings by order. |
| **Adapter contract** | `/v1/modules` preserves committed schema and semantics. | Do not expect the framework to maintain v1 on behalf of the adapter team. |

## 8. Upgrade Workflow for Spring Boot and Spring Modulith

A change-control workflow can be structured as follows:

~~~mermaid
flowchart TD
    A["Pin current versions\nand graph snapshot"] --> B["Read release notes\nand version-matched docs"]
    B --> C["Upgrade BOM / dependencies\nin feature branch"]
    C --> D["Run module structure tests"]
    D --> E["Start application\nin staging"]
    E --> F["Check HTTP/exposure/security"]
    F --> G["Verify schema and targets"]
    G --> H["Diff normalized graph"]
    H --> I{"Breaking change?"}
    I -->|"Yes"| J["Update adapter/consumer\nand plan migration"]
    I -->|"No"| K["Review architectural diff"]
    J --> K
    K --> L["Deploy with monitoring\nand rollback ready"]
~~~

### Step 1: Lock Versions and Baseline

- Record Spring Boot, Spring Modulith, and the actual dependency tree; use a BOM/dependency locking to prevent hard-to-spot version drift.
- Save a normalized snapshot from the running artifact **or** the test suite generating the module model at the same revision.
- Document the URL, authentication method, role, management port, base path, and deployment profile.

### Step 2: Read Version-Specific Documentation

Official documentation lets you browse pages by release branch (e.g., `/reference/1.4/`, `/reference/2.1/`, `/reference/2.2/`). When upgrading, compare release notes/migration guides of **both source and target versions** to spot differences in core module discovery, nested modules, and Actuator.

A useful historical point: Spring Modulith documentation notes that nested application modules have been supported since **1.3**; in the Modulith Actuator contract in newer docs, `parent` and `nested` are the corresponding fields. This is a concrete example of **module modeling capabilities expanding across releases**. You should not claim the schema changed forcibly across every application: when nested modules are not used, payloads may omit this information.

### Step 3: Test with Real Artifacts

- Run module boundary tests from the exact source revision to be deployed (e.g., `ApplicationModules.of(ShopApplication.class).verify()` in an appropriately configured test).
- Start the build in a staging environment sufficiently close to production.
- Send requests through the exact management route and permissions the collector will use.
- Validate schema and graph from the **real** payload; do not rely solely on sample JSON in docs.
- Also test error paths when the endpoint returns `401`, `403`, `404`, times out, or returns missing fields, so dashboards/CI report clear failures.

### Step 4: Evaluate Rolling Deployments and Multi-Version Data

During rolling or blue-green deployments, two application versions may simultaneously return **two different module graphs**. If a collector queries through a load balancer, two consecutive calls may receive two different snapshots.

Recommendations:

1. Attach release/build information to **records stored by the collector** or the adapter API.
2. Collect data per instance/deployment revision when exact comparisons are required.
3. Avoid comparing data from old and new builds against a single baseline simultaneously without distinguishing revisions.
4. Update the approved architectural baseline only after confirming results from the target version.

This is a **topology and deployment lifecycle** issue, not just a JSON parser concern.

### Step 5: Deployment and Rollback

When adapters/consumers must change, deploy consumers capable of reading both data formats first, then upgrade producers. For major breaking changes, maintain two versions of the **application-owned** API during a transition period. Keep a rollback plan to the previous dependency/build if an unhandled schema emerges.

Do not turn the framework endpoint into `/v2` merely by changing the path in Actuator config and consider it versioned: changing the path **does not provide parsers, mappings, or data compatibility policies**.

## 9. Common Mistakes

### 9.1. Hardcoding the Entire JSON as a String

**Wrong:** testing `assertEquals(expectedString, responseBody)`.

Because JSON objects have no meaningful property order, string comparison causes false failures. Parse the JSON, check required fields, and normalize before diffing.

### 9.2. Using Display Name as the Key in an Architecture Database

**Wrong:** storing `displayName` as the module identifier key to join data across releases.

Display names can change due to business terminology or localization. If using source identity, the technical key `moduleName` is more suitable; if IDs must survive refactors, define a separate stable ID in an adapter and manage migrations.

### 9.3. Treating a Newly Added Module as a Schema Error

A new module added to the root object does not by itself break the JSON contract. It may be an architectural change worth reviewing. Evaluate it via **architectural diff**, rather than rejecting it by default in the parser layer.

### 9.4. Equating HTTP Status with Schema

`404 Not Found` may be due to an unexposed endpoint, missing dependency, changed base path, or routing not reaching the management server. `401/403` relates to authentication/authorization. Do not assume the framework "removed module fields" before receiving a valid JSON response.

### 9.5. Exposing `modulith` Publicly Because a Dashboard Needs to Read It

Metadata can reveal packages, module names, and internal dependency structures. Enable the endpoint only for authorized actors, prefer a management network or suitable gateway, enforce TLS, and follow least privilege. Public tools can consume a filtered adapter instead.

### 9.6. Expecting Actuator to Be a Formal Versioned Third-Party API

Module Actuator is an **application management/observability** interface. Documentation describes the response structure, yet development teams should not infer semantic versioning commitments typical of an organization-owned public business API. When an independent contract is required, the team must design and test it themselves.

### 9.7. Confusing Module Structure with Runtime Tracing

The `/actuator/modulith` payload is a structural model; it does not contain all spans, event publication counts, or transaction outcomes. When investigating lost traces/context, inspect Micrometer/observability/exporters and propagation across async boundaries; do not invent custom fields on the Modulith endpoint expecting the framework to populate them.

## 10. Sample Contract Policy for a Development Team

A concise policy can be set for an `architecture-catalog` tool:

> **Source:** `GET /actuator/modulith` is collected only inside the management network, from registered applications.  
> **Source of truth for versions:** each application's dependency tree + build revision.  
> **Stable format for consumers:** adapter-owned `GET /internal/architecture/v1/modules`.  
> **V1 guarantees:** includes `schemaVersion`, module list with `id`, `name`, `dependencies`, and deterministic ordering; new fields may be added without removing existing ones.  
> **Contract breaks:** removing required fields, changing semantics, or changing data types such that existing v1 consumers break must go through a new version or migration plan.  
> **Release process:** contract tests and graph diff prior to approval; store comparison artifacts with revision; rollback ready.  
> **Security process:** internal roles and access auditing; do not copy sensitive metadata to public systems.

This is an **example organizational policy**. It is **not** an automatic configuration, nor a built-in guarantee from Spring Modulith.

## 11. Review Questions and Exercises

1. A dashboard expects the root JSON to have a `modules` array, but `/actuator/modulith` returns an object keyed by module name. Does this mismatch belong to the **schema** layer or the **architectural drift** layer? Where would you fix it?
2. After upgrading Spring Modulith, some modules gain a `parent` field. An older consumer rejects the JSON due to an unknown property. Which direction of compatibility error is this? How should a tolerant reader behave?
3. The team renames `com.example.shop.inventory` to `com.example.shop.stock` and renames module `inventory` to `stock`. Which components are affected if the system uses `moduleName` as the historical key?
4. During a rolling deployment, a collector receives two different module graphs sequentially, both valid. What metadata must be attached before concluding this is a regression?
5. Write a check verifying that every `dependencies[].target` references a module present in the root JSON.
6. Why are both `ApplicationModules.verify()` tests and endpoint schema tests necessary, yet unable to replace each other?
7. Given a requirement to provide module graphs to an external partner over multiple years, should you consume Actuator directly or build a dedicated versioned API? State the decision criteria, security mechanisms, and data transformation approach.

## 12. Summary

To stabilize the Spring Modulith endpoint contract across versions, master four principles:

1. **Know the source contract clearly:** `/actuator/modulith` returns application structural metadata following Spring Modulith's schema; the endpoint does not apply business-API versioning on your behalf.
2. **Distinguish types of change:** schema/transport, dependency versions, application module structure, and deployment schedules can all cause consumers to observe different outputs.
3. **Verify instead of guessing:** validate HTTP, check schema and references, normalize graphs before comparing, review baselines, and check permissions and release sources.
4. **Proactively own long-term contracts:** when multiple independent consumers exist, build a versioned adapter/API with a compatibility policy; keep Actuator within an appropriate management boundary.

Applying these principles helps a Spring Boot system continue providing **reliable module graphs and architectural metadata** when upgrading Spring Modulith, while supporting correlation of structural data with metrics, tracing, and context propagation to observe operational behavior. Structurally stable metadata improves detection of architectural changes; business correctness still requires separate evidence.

### References

- [Spring Modulith — Production-ready Features: Application Module Actuator, JSON schema, and Insight](https://docs.spring.io/spring-modulith/reference/production-ready.html).
- [Spring Modulith — Fundamentals: Application Modules and Nested Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html).
- [Spring Modulith — Reference 1.3: Production-ready Features](https://docs.spring.io/spring-modulith/reference/1.3/production-ready.html).
- [Spring Modulith — Reference 2.1: Production-ready Features](https://docs.spring.io/spring-modulith/reference/2.1/production-ready.html).
- [Spring Modulith — Reference 2.2: Production-ready Features](https://docs.spring.io/spring-modulith/reference/2.2/production-ready.html).
- [Spring Boot — Actuator Endpoints, HTTP Exposure, and Security](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).
