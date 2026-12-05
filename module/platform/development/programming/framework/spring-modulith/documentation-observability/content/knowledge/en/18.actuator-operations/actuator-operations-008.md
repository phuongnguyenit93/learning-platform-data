# Caching or Snapshotting the Graph When Needed

## 1. Problem: Not Every Request Needs to Re-Analyze the Module Graph

Spring Modulith can expose the application module structure via the `/actuator/modulith` Actuator endpoint. This graph describes detected modules, their base packages, and dependencies between them. In a Spring Boot application, that structure is primarily derived from source code, annotations, and module detection configuration.

Suppose `shop-service` has `order`, `payment`, `inventory`, and `notification` modules. The architecture team wants to display the module graph on an operations dashboard; monitoring systems may read the graph repeatedly; a deployment pipeline wants to archive snapshots to compare across versions.

Scanning the classpath and building the model from scratch on every read can consume more time and resources than necessary. Yet if a cache lacks expiration rules or snapshots are not tagged with the artifact version, viewers can end up reading a stale graph after the code has changed.

The lesson **"Caching or Snapshotting the Graph When Needed"** belongs to the **Actuator and Operations** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. This module guides you through using Spring Modulith to document application module boundaries and observe interactions across parts of a Spring Boot application via module graphs, Actuator, event metrics, tracing, and context propagation.

After this lesson, you can:

1. Understand when to use a module model initialized and held at runtime.
2. Distinguish caching an `ApplicationModules` object from a JSON snapshot of the graph.
3. Know that Spring Modulith provides `ApplicationModulesRuntime` and `ApplicationModulesEndpoint.precomputed(...)`.
4. Export the graph with `ApplicationModulesExporter` to store snapshots or compare versions.
5. Understand the role of AOT metadata `META-INF/spring-modulith/application-modules.json`.
6. Design cache keys, snapshot creation timing, and refresh rules without serving stale graphs.

## 2. Where Does the Module Graph Come From?

Spring Modulith builds `ApplicationModules` from package structure, Java types, module annotations, and module detection rules. For example:

```text
com.example.shop
├── ShopApplication.java
├── order/
│   └── OrderService.java
├── payment/
│   └── PaymentService.java
├── inventory/
│   └── InventoryService.java
└── notification/
    └── NotificationService.java
```

With default structure and detection rules, Spring Modulith analyzes module packages and static dependencies between them. The model can be constructed via:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

The graph reflects **structure analyzed from code**, not runtime behavior statistics. It does not change just because a request called the `payment` module or an event was published.

Changes that can alter the graph include:

- Adding, removing, or moving packages/classes to another module.
- Changing `@ApplicationModule`, named interfaces, or allowed dependencies.
- Changing the module detection strategy or additional packages.
- Adding module sources via an appropriate extension mechanism.
- Source code or dependency changes introducing new dependencies between modules.

Therefore, the graph fits **application/artifact lifecycle caching**. It is poorly suited to short-TTL caches like product prices or account balances, since the module structure itself is not designed to mutate continuously within a running process.

## 3. Distinguishing Three Layers: Runtime Cache, JSON Snapshot, and AOT Metadata

The three mechanisms below have related purposes yet differ from one another:

| Mechanism | Held Data | Timing | When to Use? |
| --- | --- | --- | --- |
| `ApplicationModulesRuntime` | `ApplicationModules` model object | During application runtime | Share the module model instead of initializing repeatedly |
| JSON snapshot | Graph exported as a JSON string | At startup, build, or via deployment workflow | Dashboards, version comparisons, architecture archiving |
| AOT metadata | Module metadata generated during AOT processing | Build/AOT | Support runtime and initializers from generated metadata |

```mermaid
flowchart TD
    A["Source code + module detection config"] --> B["ApplicationModules"]
    B --> C["ApplicationModulesRuntime"]
    B --> D["ApplicationModulesExporter"]
    D --> E["JSON snapshot"]
    B --> F["AOT processor"]
    F --> G["META-INF/spring-modulith/application-modules.json"]
    C --> H["Actuator endpoint"]
    E --> I["Storage / comparison / dashboard"]
    G --> J["Runtime metadata"]
```

**Do not lump all three together as one cache.** Runtime object caching reduces model construction inside the process; a JSON snapshot holds an immutable representation of the graph; AOT metadata is a resource generated during ahead-of-time builds.

## 4. Using the Default `ApplicationModulesRuntime`

Spring Modulith provides runtime support via `ApplicationModulesRuntime`. This API implements `Supplier<ApplicationModules>` and guarantees that constructing an `ApplicationModules` instance happens only once per application class within runtime support.

When using the Actuator or Insight starter dependency, runtime support is pulled in automatically. There is no need to invoke `ApplicationModules.of(...)` anew each time the endpoint is called.

Sample Gradle dependencies with Spring Modulith 2.2.x:

```groovy
dependencies {
    // Module graph via Actuator only:
    runtimeOnly "org.springframework.boot:spring-boot-starter-actuator"
    runtimeOnly "org.springframework.modulith:spring-modulith-actuator"

    // Or use Insight if module observability is also needed:
    // runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"
}
```

The example above assumes compatible Spring Modulith and Spring Boot BOMs are managed in the project. Choose one dependency option; the Insight starter already includes Actuator and observability support, so do not redeclare Actuator just for the same endpoint.

### 4.1. Endpoint Using the Runtime Model

The Actuator endpoint has ID `modulith` and default HTTP path `/actuator/modulith`. Spring Modulith's auto-configuration creates `ApplicationModulesEndpoint` backed by runtime support. The `ApplicationModulesEndpoint.ofApplicationModules(Supplier<ApplicationModules>)` factory also lets you supply a lazily initialized model.

With default configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,modulith"
```

Read the graph:

```http
GET http://localhost:8080/actuator/modulith
```

Benefits of runtime model caching:

- The same process can reuse the initialized module model.
- The endpoint and other runtime components can share a single model source.
- No new classpath scan is triggered on every request.
- Cache lifetime aligns with the application context/process lifecycle, making deployment reasoning straightforward.

This is Spring Modulith's runtime caching behavior; it **does not mean** the HTTP JSON response is cached in reverse proxies, browsers, or CDNs. If HTTP-layer response caching is needed, configure it separately while accounting for access permissions, versioning, and cache headers.

## 5. When Should You Create a JSON Snapshot?

A snapshot is a point-in-time capture of the graph. Instead of parsing the object model whenever another system needs to read it, export JSON and store it alongside version metadata.

Suitable scenarios:

1. An architecture dashboard wants to display the current release's graph.
2. A deployment pipeline wants to archive the graph for pre/post-release diffs.
3. An audit team needs module structure records tied to released artifacts.
4. An external tool only consumes JSON and does not need to run Spring Modulith in its own process.
5. The endpoint is read very frequently and you want to return pre-built JSON content.

Snapshots are unsuitable if your goal is to observe recent module invocations. For runtime questions such as "which module is called most often?", use tracing/metrics. The module graph captures static structure, whereas traces and metrics reflect live activity.

### 5.1. Exporting JSON with `ApplicationModulesExporter`

Spring Modulith provides `ApplicationModulesExporter` to export the module model as JSON:

```java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.util.ApplicationModulesExporter;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

String graphJson = new ApplicationModulesExporter(modules).toJson();
String fullGraphJson = new ApplicationModulesExporter(modules).toFullJson();
```

- `toJson()` exports the application module structure.
- `toFullJson()` exports fuller details, such as named interfaces.

Pick the JSON format based on the consumer. Simple dashboards usually only need the basic graph; architecture tools requiring named interface details can use full JSON.

If snapshots are saved in artifacts or object storage, wrap or store them alongside metadata:

```json
{
  "application": "shop-service",
  "artifactVersion": "1.8.0",
  "gitCommit": "7ac91e2",
  "generatedAt": "2026-11-27T02:30:00Z",
  "springModulithVersion": "2.2.0",
  "graph": {
    "order": {
      "displayName": "Order Management",
      "basePackage": "com.example.shop.order",
      "dependencies": [
        {
          "target": "inventory",
          "types": ["USES_COMPONENT"]
        }
      ]
    }
  }
}
```

This is an **illustrative envelope for an external snapshot storage system**, not the raw JSON response of `/actuator/modulith`. Do not wrap extra fields like `application` or `generatedAt` into the Actuator response if clients expect the standard Modulith schema.

### 5.2. Never Store Snapshots Without Version Markers

Two snapshots can share the same filename while belonging to different builds. Store version metadata to know which snapshot is being served:

| Metadata | Purpose |
| --- | --- |
| Application/service name | Identify the application |
| Artifact version | Distinguish releases |
| Git commit/build ID | Trace back to source code |
| Creation timestamp | Determine snapshot age |
| Spring Modulith version | Explain schema/API differences |
| JSON hash | Detect graph content changes |

Do not use a timestamp as the sole cache key when systems must fetch the exact snapshot of a release. Prefer artifact version or commit ID combined with service name and environment.

## 6. Using a Precomputed Snapshot for the Actuator Endpoint

Spring Modulith provides the `ApplicationModulesEndpoint.precomputed(Supplier<String>)` factory since version 1.1. This factory creates the endpoint from precomputed Actuator content. Auto-configuration uses `@ConditionalOnMissingBean`, so an application can supply a custom endpoint bean if overriding default behavior is truly warranted.

Example for an application that prepares JSON once when the Spring context initializes:

```java
package com.example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.actuator.ApplicationModulesEndpoint;
import org.springframework.modulith.core.util.ApplicationModulesExporter;
import org.springframework.modulith.runtime.ApplicationModulesRuntime;

@Configuration(proxyBeanMethods = false)
class ModulithSnapshotConfiguration {

    @Bean
    ApplicationModulesEndpoint applicationModulesEndpoint(
            ApplicationModulesRuntime runtime) {

        String snapshot =
            new ApplicationModulesExporter(runtime.get()).toJson();

        return ApplicationModulesEndpoint.precomputed(() -> snapshot);
    }
}
```

How it works:

1. Spring initializes the endpoint bean.
2. `ApplicationModulesRuntime` provides the initialized runtime module model.
3. `ApplicationModulesExporter.toJson()` builds the JSON string once.
4. The `precomputed(...)` supplier returns the same snapshot string on subsequent endpoint reads.

With this approach, each endpoint call avoids re-serializing the object graph to JSON. However, the performance benefit depends on graph size and request frequency; for small applications, the default endpoint already reuses the runtime model and may not need customization.

**Important note:** the bean above replaces the auto-configured endpoint. Use it only with a clear rationale and test the response schema on your exact Spring Modulith version. `ApplicationModulesExporter.toJson()` is the graph JSON export API; verify that the JSON received by clients matches the Actuator contract your system expects.

### 6.1. Snapshots Are Immutable for the Process Lifetime

In the example, `snapshot` is a string created during bean initialization. If config files, module detection, or the classpath somehow changed while the process was running, this string would not update automatically.

For module structures derived from an artifact, this behavior is usually desirable: to get a new graph, build a new artifact and deploy a new process. If a system uses a special dynamic module source mechanism, design an explicit refresh and define when snapshots remain valid.

Never call `ApplicationModules.of(ShopApplication.class)` inside the `precomputed(...)` supplier on every request. Doing so turns the snapshot back into a repeated scan, defeating the optimization.

## 7. AOT Metadata and `application-modules.json`

Since Spring Modulith 1.4, `ApplicationModulesFileGeneratingProcessor` implements `BeanFactoryInitializationAotProcessor`. This processor renders application module descriptions into the resource:

```text
META-INF/spring-modulith/application-modules.json
```

The file is generated during ahead-of-time processing when AOT builds are enabled. Runtime support can read this metadata via `ApplicationModuleMetadata`; its contents include module identifiers and the names of types implementing `ApplicationModuleInitializer`.

Distinction:

- **AOT metadata** is generated at build time and tied to the artifact.
- **Runtime model** is the `ApplicationModules` object used inside the process.
- **Actuator JSON snapshot** is the graph representation returned by the endpoint or a snapshot saved by the application.

Never manually edit `META-INF/spring-modulith/application-modules.json`. This resource is generated by the build/AOT process; changing source code or module detection config requires re-running the corresponding build to update metadata.

Do not assume that merely having the AOT resource automatically switches every endpoint response to a custom JSON cache. Endpoints and runtime support have their own APIs; consult the API/documentation for your exact version.

## 8. Where to Cache and Which Key to Use?

Depending on requirements, the graph can be held at different layers:

| Layer | Content | Lifecycle | Suitable For |
| --- | --- | --- | --- |
| Runtime object | `ApplicationModules` | Application context/process | Internal analysis and consumption |
| In-memory JSON | Graph JSON string | Application context/process | Endpoint snapshots, avoiding repeated serialization |
| Build artifact | `META-INF/spring-modulith/application-modules.json` or export file | Tied to artifact | AOT/runtime metadata, release records |
| External object storage | JSON + build metadata | Per retention policy | Graph history and release comparisons |
| HTTP/reverse proxy cache | Endpoint response | TTL/cache headers | Only when many clients read the same response and security policy permits |

When storing in an external cache, keys should reflect artifact identity:

```text
modulith-graph:{service-name}:{artifact-version}:{environment}
```

Or use the commit ID if the pipeline compares by source revision:

```text
modulith-graph:shop-service:7ac91e2:staging
```

Never use a mutable key like `modulith-graph:latest` without atomic update semantics. During multi-replica rollouts, an old pod and a new pod can overwrite each other's graph if keys are unversioned.

## 9. When to Refresh or Invalidate Snapshots?

The module graph has a lifecycle tied to the artifact. A straightforward policy:

1. Build the new artifact.
2. Generate the module graph from the same sources/config used in production.
3. Run architecture verification and JSON schema checks.
4. Save the snapshot with version/commit ID.
5. Deploy the artifact.
6. Promote the new snapshot as current only after rollout succeeds.
7. Retain older snapshots per retention policy for comparisons or rollbacks.

Invalidate or regenerate snapshots when:

- Packages/modules or module annotations change.
- Allowed dependencies, named interfaces, or detection strategies change.
- Additional package config or module source factories change.
- Upgrading Spring Modulith alters graph representation.
- Build profiles change classpath contents or module metadata.

**There is no need to refresh every request or every minute** when module structure changes only on artifact releases. Short TTLs do not make a static graph more accurate; they only increase cache generation and write work.

### 9.1. Using Hashes to Detect Graph Changes

After exporting JSON, you can compute SHA-256 and store it alongside metadata:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

static String sha256(String value) throws Exception {
    byte[] digest = MessageDigest.getInstance("SHA-256")
        .digest(value.getBytes(StandardCharsets.UTF_8));

    return HexFormat.of().formatHex(digest);
}
```

Hashes detect graph content differences between two builds even when an artifact version or filename was not updated properly. If JSON element ordering varies across versions/serializers, normalize the data before hashing or only compare hashes generated by the same serializer version.

A hash does not replace a commit ID or artifact signature; it is purely a content checksum.

## 10. Ensuring Snapshots Accurately Reflect Production

Spring Modulith emphasizes that if an application customizes module detection, those customizations must reside in production sources so production-ready features like Actuator and observability see one consistent model.

For instance, tests might use a different detection strategy or package exclusion predicate than production. Generating a snapshot from the test model while deploying a different runtime model means the archived graph will not match the live endpoint.

Pre-snapshot checklist:

- Use the artifact's actual application main class.
- Use the same module detection strategy as production.
- Place module annotations and metadata in production sources.
- Do not extract graphs from a test-only classpath when targeting production snapshots.
- Verify whether build profiles/variants alter packages or module sources.
- Verify the dependency graph with `ApplicationModules.verify()` in the pipeline if required by project policy.

Example architecture verification before exporting:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

modules.verify();

String snapshot = new ApplicationModulesExporter(modules).toJson();
```

`verify()` checks configured module rules and throws an error on violations. Export snapshots only after verification passes if the pipeline requires a valid graph. Do not treat a successful export as proof of valid dependencies; exporting describes the graph, whereas `verify` enforces rules.

## 11. Verifying the Endpoint and Snapshot

### 11.1. Checking the Default Endpoint

With the endpoint exposed:

```powershell
curl.exe -i http://localhost:8080/actuator/modulith
```

Verify:

- HTTP status is `200` for authorized callers.
- JSON contains the expected module identifiers.
- Each module has the right `basePackage` and `displayName`.
- `dependencies[].target` points to valid module identifiers.
- `dependencies[].types` reflects the expected dependency types.

### 11.2. Comparing the Snapshot Against the Endpoint

In a pipeline or integration test:

1. Generate the JSON snapshot from the same artifact.
2. Call the Modulith endpoint on the running application.
3. Parse both JSON payloads into structured objects.
4. Compare module lists, packages, display names, and dependencies.
5. Fail the check if the build snapshot disagrees with the runtime graph.

Compare JSON structurally rather than by raw string equality to avoid false diffs from key order or whitespace.

### 11.3. Tracking Graph Versions

Dashboards or snapshot readers should display:

| Field | Example Value |
| --- | --- |
| Service | `shop-service` |
| Artifact | `1.8.0` |
| Commit | `7ac91e2` |
| Generated at | `2026-11-27T02:30:00Z` |
| Graph hash | `sha256:ab12...` |
| Module count | `4` |

This lets viewers know which release the displayed graph belongs to. Avoid showing only "Latest graph" when multiple versions are rolling out concurrently.

## 12. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Every endpoint read takes long graph initialization time | Calling `ApplicationModules.of(...)` in the request path | Use `ApplicationModulesRuntime` or cache the model at application scope |
| Snapshot stays unchanged after deploying new code | Fixed cache key or snapshots not generated per artifact | Tag with artifact version/commit and update snapshots on release |
| Endpoint returns a different graph from snapshot file | Snapshot generated from a test model/profile differing from production | Use the same main class, detection strategy, and production sources |
| Endpoint lacks precomputed data | Custom bean not registered or auto-configuration still creates default endpoint | Check bean override, dependencies, and endpoint exposure |
| JSON snapshot misses named interfaces | Used `toJson()` while consumer expects full details | Consider `toFullJson()` and verify schema |
| Dashboard still displays old graph | External cache not invalidated or client cached response | Use versioned keys and update current pointer atomically |
| Old pod overwrites new pod's snapshot | Multiple versions share one cache key | Include artifact version/commit in the key |
| AOT snapshot is stale | AOT build was not re-run after changing modules | Re-run the build/AOT process and package updated resources |
| Snapshot exists yet dependencies are invalid | Export ran without architecture verification | Run `ApplicationModules.verify()` before exporting |
| Snapshot differs from endpoint across Modulith versions | Serializer/schema or detection behavior changed across versions | Record Modulith version and check schema compatibility |

### Troubleshooting Flow

```mermaid
flowchart TD
    A["Cached/snapshot graph mismatch"] --> B{"Do artifact version and commit match?"}
    B -- "No" --> C["Read the right snapshot for the release"]
    B -- "Yes" --> D{"Does detection strategy match production?"}
    D -- "No" --> E["Regenerate snapshot from production model"]
    D -- "Yes" --> F{"Is runtime model initialized once?"}
    F -- "No" --> G["Use ApplicationModulesRuntime"]
    F -- "Yes" --> H{"Is endpoint using snapshot or model?"}
    H -- "Snapshot" --> I["Check custom endpoint bean and cache invalidation"]
    H -- "Model" --> J["Compare ApplicationModules with JSON exporter"]
```

## 13. Practice Checklist

- [ ] Understood that the graph is derived from source code and module detection configuration.
- [ ] Distinguished runtime model cache, JSON snapshot, and AOT metadata.
- [ ] Used `ApplicationModulesRuntime` instead of re-initializing the model per request.
- [ ] Knew `ApplicationModulesEndpoint.precomputed(Supplier<String>)` is for prebuilt endpoint content.
- [ ] Used `ApplicationModulesExporter.toJson()` or `toFullJson()` as needed.
- [ ] Did not confuse a custom JSON snapshot envelope with Actuator's raw response schema.
- [ ] Stored artifact version, commit ID, creation timestamp, and hash with snapshots.
- [ ] Invalidated snapshots whenever module structure or detection config changes.
- [ ] Understood the role of AOT resource `META-INF/spring-modulith/application-modules.json`.
- [ ] Generated graphs from production sources/configuration rather than test-only models.
- [ ] Ran `ApplicationModules.verify()` before exporting when architecture verification is required.
- [ ] Tested that the JSON snapshot and runtime endpoint report identical modules/dependencies.

## 14. References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Modulith endpoint, JSON schema, and enabling Actuator/Insight.
- [Spring Modulith — ApplicationModulesEndpoint API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/actuator/ApplicationModulesEndpoint.html): `ofApplicationModules(...)` and `precomputed(...)`.
- [Spring Modulith — ApplicationModulesRuntime API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/runtime/ApplicationModulesRuntime.html): initializing the module model once per application class.
- [Spring Modulith — ApplicationModulesExporter API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/util/ApplicationModulesExporter.html): exporting basic and full JSON graphs.
- [Spring Modulith — Runtime Support](https://docs.spring.io/spring-modulith/reference/runtime.html): runtime module support and application module initializers.
- [Spring Modulith — ApplicationModulesFileGeneratingProcessor API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/runtime/autoconfigure/ApplicationModulesFileGeneratingProcessor.html): generating the AOT resource `META-INF/spring-modulith/application-modules.json`.
- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html): creating and verifying the application module model.
