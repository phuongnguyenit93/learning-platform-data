# Upgrading Spring AI and MCP Java SDK Using BOMs and Release Notes

## Objectives and Scope

Within the **Deployment, Operations, and Upgrades** chapter of the **SPRING_AI_MCP** module, this lesson explains how to upgrade a Spring AI application using the **Model Context Protocol (MCP)** without breaking integrations across `ChatClient`, MCP Client/Server, tools, resources, prompts, transports, or authentication.

An application can start up cleanly after bumping a version in `pom.xml`/`build.gradle` yet still fail in production: tool catalogs disappear, `@McpTool` handlers stop registering, clients connect to the wrong HTTP transport, `structuredContent` mapping changes, users lose access, or a write tool re-executes after a timeout. Upgrades must therefore be treated as **contract and operational changes**, not mere version bumps.

Two pillars work together:

- **Bill of Materials (BOM)** and dependency management to maintain **a consistent, release-vetted set of dependencies**.
- **Release notes, migration guides, and compatibility matrices** for Spring AI, the MCP Java SDK, Spring Boot, and the MCP specification to catch everything a *BOM cannot fix automatically*: API breaks, behavioral shifts, transport changes, security defaults, wire contracts, and operational nuances.

After this lesson, you will be able to:

1. Map the dependency graph from Spring Boot to Spring AI, MCP starters, MCP Java SDK, Reactor/Netty/Jackson, and security libraries.
2. Explain **what a BOM does and does not do**, and why importing two BOMs never automatically proves compatibility.
3. Apply controlled version management in **Maven** or **Gradle**, catching overrides and transitive version conflicts.
4. Read and convert **release notes, migration guides, and changelogs** into an impact table instead of trusting `"build SUCCESS"` alone.
5. Verify `initialize`, `tools/list`, `tools/call`, resources, prompts, `content`/`structuredContent`, and **STDIO / Streamable HTTP / legacy HTTP+SSE** transport semantics before and after upgrading.
6. Audit changes affecting **`ToolCallback`/`ChatClient`, synchronous/reactive APIs, JSON Schemas, annotations, token auth, and sessions**.
7. Design unit, contract, integration, fault, security, and performance tests to catch regressions before production.
8. Plan rolling upgrades, canaries, multi-instance compatibility, and safe rollbacks across changed schemas, secrets, and credentials.
9. Define an **upgrade runbook** with owners, baselines, candidates, go/no-go criteria, telemetry, rollback triggers, and evidence.

**Running example:** a customer-support system with `support-host` running Spring AI `ChatClient`, connected to `orders-mcp` over Streamable HTTP and local `knowledge-mcp` over STDIO. `orders-mcp` provides `get_order_status` and `cancel_order`; `knowledge-mcp` provides resources and prompts. The goal is upgrading libraries while users can still look up orders, only authorized users can cancel orders, and zero duplicate business effects occur.

> **Important on versions:** This lesson does not tie hypothetical version strings to a "guaranteed compatible" pair. Artifact names, BOM coverage, Spring Boot/JDK support, MCP Java SDK namespaces, transports, annotations, and APIs evolve across releases. Tokens like `<BOOT_VERSION>`, `<SPRING_AI_VERSION>`, and `<MCP_SDK_VERSION>` are **placeholders** to replace with **actual published versions verified against documentation and resolved dependency graphs**. Illustrative content teaches methodology and checkpoints—it does not claim any arbitrary combination was tested.

## 1. Why Upgrading MCP Differs from Upgrading a Helper Library

### Multiple Interacting Layers in One Application

```mermaid
flowchart TB
    P["Build: Maven / Gradle"] --> BOOT["Spring Boot / Spring Framework"]
    BOOT --> AI["Spring AI core / ChatClient / ToolCallback"]
    AI --> ST["Spring AI MCP client/server starters"]
    ST --> SDK["MCP Java SDK"]
    SDK --> TR["STDIO / HTTP / SSE transport"]
    TR --> WIRE["MCP JSON-RPC protocol + capabilities"]
    AI --> MODEL["Model/provider tool-calling"]
    WIRE --> BACKEND["MCP business handlers + backend"]
    SEC["Spring Security / OAuth / IAM"] --> TR
    SEC --> BACKEND
```

Changing `spring-ai-bom` can shift many Spring AI modules and transitive dependencies. An MCP SDK bump can alter `McpClient` APIs or transport handling. A Spring Boot bump shifts Spring Framework, WebFlux/Servlet behavior, Jakarta packages, logging, validation, and security defaults.

**A green build only proves code compiled and existing tests passed**—not that the MCP wire contract remains compatible with other deployed clients.

### Four Dimensions to Verify Separately

| Dimension | Covers | What Can Break |
| --- | --- | --- |
| **Binary/source compatibility** | API methods, classes, packages, annotations. | `NoSuchMethodError`, `ClassNotFoundException`, compile failures. |
| **Dependency compatibility** | Boot/Framework/Reactor/Jackson/Security and SDK versions. | Runtime linkage, bean startup, broken serialization. |
| **Protocol compatibility** | MCP initialize, capabilities, request/response shapes, transports. | Client/server fail to handshake; tools disappear. |
| **Behavioral/security compatibility** | Authorization, schema validation, retries, callbacks, side effects. | Tools run without proper permissions or leak data despite valid JSON. |

A BOM primarily handles **dependency version alignment**; release notes and targeted tests cover the remaining three dimensions.

## 2. What Is a BOM and Where Are Its Limits?

A **Bill of Materials (BOM)** in Maven is typically a `pom` containing `dependencyManagement` to align versions for a coordinated set of artifacts. Maven and Gradle offer import/`platform` mechanisms to consume those managed versions without repeating `<version>` on every dependency.

Conceptual view:

```text
org.springframework.ai:spring-ai-bom:<version>
    ├── Spring AI modules / starters managed by the BOM
    ├── selected dependency versions declared in the BOM
    └── transitive relationships vetted by that release

Application:
    spring-ai-starter-mcp-client
    spring-ai-starter-mcp-server-webmvc
    ... modules actually used
```

The actual artifact list **must be checked inside the BOM of your chosen version**; this diagram does not assert every starter exists identically in every release.

### What a BOM Helps With

- Reduces the risk of **mismatched** Spring AI module versions.
- Enables upgrading a **release train** cleanly via a single controlled version property.
- Keeps dependency declarations concise and easy to review in PRs.
- Provides a baseline for inspecting `effective-pom` or Gradle's resolved dependency graph.
- Simplifies rolling back to a known-good set of versions.

### What a BOM Does NOT Do

- Does not rewrite old `@McpTool` signatures into newer APIs.
- Does not turn legacy HTTP+SSE into Streamable HTTP automatically.
- Does not keep `tools/call` JSON Schemas compatible when DTOs change.
- Does not prove MCP Client version A interoperates with MCP Server version B.
- Does not validate token audiences/scopes, tenant authorization, or OAuth config.
- Does not guarantee idempotent retry semantics on mutating tools.
- Does not prove an **arbitrarily pinned MCP Java SDK version** is compatible with a Spring AI starter.
- Does not fix breakage when an app overrides transitive dependencies with different versions.

**Remember:** "Using a BOM" does not mean "the entire dependency graph is safe and aligned". Always inspect the **resolved runtime graph**.

## 3. Distinguishing Spring Boot BOM, Spring AI BOM, and MCP SDK BOM

In this ecosystem, **multiple version-management sources** often interact:

| Source | Primary Scope | What to Check on Upgrade |
| --- | --- | --- |
| **Spring Boot dependency management** | Spring Framework, embedded servers, Jackson, Reactor, Spring Security, and Boot-managed ecosystem libs. | Boot/JDK compatibility, starter graph, runtime behavior. |
| **Spring AI BOM** | Spring AI modules/starters and versions curated by the Spring AI release. | `ChatClient`/`ToolCallback` APIs, MCP starters, transitive MCP SDK versions. |
| **MCP Java SDK dependency management** | MCP Java SDK artifacts; may publish its own BOM per release. | If used directly, verify how the release manages artifacts and Spring AI compatibility. |
| **App overrides / internal platforms** | Organization- or project-imposed version pins. | Do they force modules away from BOM-managed versions? |

Avoid doing this:

```xml
<!-- ANTI-EXAMPLE: never mix different versions across modules
     just to silence a dependency resolution error. -->
<dependency>
  <groupId>org.springframework.ai</groupId>
  <artifactId>spring-ai-starter-mcp-client</artifactId>
  <version>VERSION_A</version>
</dependency>
<dependency>
  <groupId>org.springframework.ai</groupId>
  <artifactId>spring-ai-client-chat</artifactId>
  <version>VERSION_B</version>
</dependency>
```

`spring-ai-client-chat` in this anti-example is merely a hypothetical artifact name illustrating **mixed versions**—do not treat it as an artifact to copy into `pom.xml`.

**Rule:** prefer the starter/BOM from a single aligned Spring AI release; if you must override the SDK or a transitive dependency for an urgent security patch, document the **reason, issue/CVE, compatibility evidence, supported version, and plan to drop the override**.

### Never Import Two BOMs and Assume Automatic Compatibility

Suppose an app imports both the Spring AI BOM and an MCP Java SDK BOM from a different release. Maven and Gradle apply specific precedence rules depending on declaration order. The result may **push the MCP SDK away from the exact version Spring AI tested against**.

If you need a newer SDK for a specific fix:

1. Identify which SDK version your Spring AI release expects.
2. Read the relevant release notes/issues for both Spring AI and the MCP SDK.
3. Inspect the application's direct and transitive dependency graphs.
4. Test compilation, startup, `initialize`, and contracts across **every transport you use**.
5. Decide whether to **upgrade the Spring AI release** instead of overriding the SDK alone.
6. If an override is unavoidable, track it as a **time-bounded compatibility exception**.

## 4. Which Sources Are the "Source of Truth"?

Never base release compatibility on a random blog post or an LLM guess. For each candidate release, consult official sources:

- **Spring AI Reference Documentation:** https://docs.spring.io/spring-ai/reference/
- **Spring AI Releases:** https://github.com/spring-projects/spring-ai/releases
- **MCP Java SDK Releases:** https://github.com/modelcontextprotocol/java-sdk/releases
- **MCP Specification:** https://modelcontextprotocol.io/specification
- **Spring Boot Releases / Docs:** https://github.com/spring-projects/spring-boot/releases and https://docs.spring.io/spring-boot/

These links are **starting points**; open the **exact release/tag and versioned docs** rather than blindly reading `"latest"` when maintaining an older release. If your organization uses mirrors or internal forks, verify the exact source commit of the resolved artifact.

### Evidence to Collect Before Opening a PR

```text
Upgrade evidence packet:
  baseline:
    springBootVersion
    springAiVersion
    resolvedMcpSdkVersions
    JavaVersion
    transportAndProtocolVersions
  candidate:
    same fields
  sources:
    Spring AI release notes + migration guide
    MCP Java SDK release notes
    Spring Boot release notes (if Boot changes)
    MCP spec version/transport documentation
  compatibility:
    supported JDK / Spring Boot range
    removed/deprecated APIs
    dependency graph diff
    risk list + tests
    rollback plan
```

This record can live in the PR or upgrade ticket; it is not a default Spring AI YAML file. Never assume a "newer-looking" version number is automatically compatible.

### What to Read in Release Notes

| Section | Questions to Answer |
| --- | --- |
| Requirements / Supported platforms | Minimum and maximum JDK, Spring Boot, Spring Framework? |
| Breaking changes | Which packages, classes, methods, beans, or properties changed/vanished? |
| Dependency updates | Did MCP Java SDK, Reactor, Jackson, Netty, or Security versions change? |
| Transport | How are STDIO, Streamable HTTP, and legacy HTTP+SSE supported? |
| Protocol | Did MCP version negotiation, capabilities, sessions, or event handling change? |
| Tools | Did annotations, `ToolCallback`, schemas, result mapping, or naming change? |
| Resources / prompts | Did callbacks, templates, URI handling, pagination, or notifications change? |
| Security | Did auth defaults, OAuth metadata, audience, CSRF/Origin, or token handling change? |
| Configuration | Did property prefixes/names, starter artifacts, or auto-configuration change? |
| Known issues | Regressions, patches, workarounds, or fixes in subsequent patch releases? |
| Deprecations | Which APIs must be replaced before removal? |
| Operations | Did shutdown, reconnect, readiness, retries, logging, or tracing change? |

**Release notes sometimes miss subtle behavioral changes.** Whenever a critical API or module lacks clarity, check the **migration guide, Javadocs, source tags, and official test examples** for that exact release, and write an independent integration test.

## 5. Establishing a Baseline Before Upgrading

A controlled upgrade requires knowing **which exact versions currently run**, not just glancing at one property in a build script.

### Baseline Checklist

- Maven/Gradle version and plugin versions.
- Build and runtime JDK versions.
- Spring Boot, Spring AI release train, and declared starters.
- **Actual resolved MCP Java SDK versions**.
- Existing overrides and dependency exclusions.
- Runtime-critical transitive versions: Spring Framework, Reactor, Netty, Jackson, Spring Security.
- Transport per connection: STDIO, Streamable HTTP, or legacy SSE.
- Actual negotiated MCP protocol version during `initialize`.
- Current tool catalog and output schemas / JSON Schema fixtures.
- Security policies: token issuer/audience/scopes, per-tool and per-object checks.
- Readiness/connection behavior, retry policies, and write-tool idempotency keys.
- Baseline metrics: connection errors, p95/p99 tool latency, error rates, model/tool usage.
- Rollback path and versions of sibling servers/clients in production.

### Comparison Inventory Template

| Component | Baseline | Candidate | Verification Source |
| --- | --- | --- | --- |
| JDK | `<JAVA_BASELINE>` | `<JAVA_CANDIDATE>` | CI runtime, startup logs. |
| Spring Boot | `<BOOT_BASELINE>` | `<BOOT_CANDIDATE>` | Build/plugins + effective graph. |
| Spring AI BOM | `<AI_BASELINE>` | `<AI_CANDIDATE>` | `pom.xml`/Gradle platform. |
| MCP Java SDK | `<SDK_BASELINE>` | `<SDK_RESOLVED>` | Dependency tree/insight. |
| Transport | STDIO + Streamable HTTP | Must stay supported | MCP initialize/integration tests. |
| `ChatClient` callbacks | Approved catalog | Same / migrated | Host integration tests. |
| Tool contract | v1 golden fixtures | Backward-compatible or versioned | Contract tests. |
| Security | Issuer/audience/tenant policy | Zero weakened guards | Negative tests. |

These placeholders **are not recommended versions**. Never pick a version solely because its release date is newer.

## 6. Maven: Managing Versions with the Spring AI BOM

Common Spring Boot + Spring AI POM structure using the MCP Client:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
          https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>VALIDATED_BOOT_VERSION</version>
    <relativePath/>
  </parent>

  <groupId>com.example</groupId>
  <artifactId>support-host</artifactId>
  <version>1.0.0</version>

  <properties>
    <java.version>21</java.version>
    <spring-ai.version>VALIDATED_SPRING_AI_VERSION</spring-ai.version>
  </properties>

  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-bom</artifactId>
        <version>${spring-ai.version}</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
    </dependencies>
  </dependencyManagement>

  <dependencies>
    <!-- Verify this starter artifact exists in the selected release. -->
    <dependency>
      <groupId>org.springframework.ai</groupId>
      <artifactId>spring-ai-starter-mcp-client</artifactId>
    </dependency>
  </dependencies>
</project>
```

**Replace** `VALIDATED_BOOT_VERSION` and `VALIDATED_SPRING_AI_VERSION` with a pair confirmed by release documentation; also verify `spring-ai-starter-mcp-client` in your target release. This snippet alone does not cover `ChatClient`, model provider starters, or HTTP transport dependencies your app may need.

### Useful Rules

- **Never pin individual versions** on Spring AI modules managed by the BOM.
- Use `dependencyManagement` to align **every module in the same release train**.
- If your app uses a corporate parent instead of `spring-boot-starter-parent`, import the Spring Boot BOM too and check **`dependencyManagement` precedence** against the Spring AI BOM.
- If a module resolves unmanaged, Maven may complain about a missing version or pull one from an unexpected parent/BOM—trace the exact source.
- If you depend directly on the MCP Java SDK, verify which BOM manages it and **never force it off the version tested by your Spring AI release** without evidence.

### Inspecting the Graph in Maven

```bash
# View full runtime graph (save output as build evidence).
mvn -DskipTests dependency:tree

# Focus on Spring AI and MCP SDK.
mvn -Dincludes=org.springframework.ai:*,io.modelcontextprotocol.sdk:* dependency:tree

# View effective POM after parent/BOM/profiles apply.
mvn help:effective-pom

# Run build and configured unit/integration tests.
mvn verify
```

These commands use **standard Maven goals**; plugin availability and filters vary by setup. If your repository uses Maven Wrapper, substitute `./mvnw` or `mvnw.cmd` per OS. Never run these as a substitute for reading release notes.

### Why Inspect `effective-pom`?

A POM may omit `<version>` on direct dependencies while inheriting versions from:

- The Spring Boot parent.
- The Spring AI BOM.
- An organizational parent `dependencyManagement`.
- Active Maven profiles.
- Plugins or explicit overrides.

Only the **effective POM and resolved dependency tree** show what Maven actually uses at compile and runtime.

## 7. Gradle: Platform BOM and `dependencyInsight`

In Gradle Kotlin DSL, import the Spring AI BOM with `platform(...)`:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "VALIDATED_BOOT_VERSION"
    id("io.spring.dependency-management")
        version "VALIDATED_DEPENDENCY_MANAGEMENT_PLUGIN_VERSION"
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

val springAiVersion = "VALIDATED_SPRING_AI_VERSION"

dependencies {
    implementation(platform(
        "org.springframework.ai:spring-ai-bom:$springAiVersion"
    ))
    implementation("org.springframework.ai:spring-ai-starter-mcp-client")
}
```

As with Maven, version strings are **placeholders** to verify against Gradle/Boot/Spring AI release docs. Check starter names, whether to use Spring's dependency-management plugin vs. Gradle native platforms, and convention plugins in your existing build rather than copying plugins blindly.

A project may use:

- Spring Boot Gradle plugin and Spring dependency management plugin.
- Gradle native `platform` / `enforcedPlatform`.
- Version catalogs (`libs.versions.toml`).
- Organizational convention plugins and platform constraints.

**Never mix multiple version sources without understanding precedence.** `enforcedPlatform` **forces versions** over other constraints, requiring special care when combining Spring Boot and Spring AI BOMs.

### Inspecting Resolved Versions in Gradle

```bash
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-ai \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency mcp \
  --configuration runtimeClasspath

./gradlew test
./gradlew check
```

On Windows, use `gradlew.bat`; backslash `\` line continuations above follow POSIX shell syntax and must be adapted for PowerShell/cmd.

### Gradle May "Pick a Higher Version" Unexpectedly

Gradle resolution resolves conflicts via constraints and rich rules. A direct or transitive dependency can bump **the final MCP SDK version above the one tested by your Spring AI release**. Never trust only the version string in `build.gradle.kts`—inspect `dependencyInsight` and active constraints.

## 8. When You Must Depend on the MCP Java SDK Directly

Some applications use Spring AI MCP starters alongside lower-level MCP Java SDK APIs to register tools/resources/prompts or custom transports.

### Two Key Questions

1. **Which MCP Java SDK artifact and version does this Spring AI release pull in, and why?**
2. **Does the application genuinely need a direct dependency, or do the starters already expose what is needed?**

Never add a higher direct dependency version merely so the IDE suggests a newer class.

Conceptual trimmed POM snippet:

```xml
<!-- Add ONLY when directly calling SDK APIs and after verifying BOM
     or dependency management compatibility with Spring AI. -->
<dependency>
  <groupId>io.modelcontextprotocol.sdk</groupId>
  <artifactId>mcp</artifactId>
  <!-- If unmanaged by the effective BOM,
       supply an officially verified version. -->
</dependency>
```

`io.modelcontextprotocol.sdk:mcp` illustrates a **commonly seen Java SDK module**; verify exact **artifact IDs for the SDK release you are upgrading**, as modules may split, rename, or only a subset may be needed.

If the MCP SDK publishes its own BOM, verify **exact BOM coordinates, import style, and precedence against the Spring AI BOM** from release docs. Never assume "BOM" means any two versions are binary-compatible when combined.

### Why Dependency Overrides Are Dangerous

Spring AI starter bytecode may have compiled against signatures in SDK release X. If runtime resolves release Y with changed methods or constructors, you hit:

```text
java.lang.NoSuchMethodError
java.lang.ClassNotFoundException
java.lang.NoClassDefFoundError
java.lang.IncompatibleClassChangeError
```

Those are **binary compatibility / runtime classpath failures**; never patch them by adding a random third transitive version. Identify the exact failing class/method, inspect resolved module versions, and move to a supported combination.

### Preferred Escalation Order

- **Standard applications:** upgrade to the Spring AI release that bundles the matching starter and SDK versions.
- **Heavily customized applications:** evaluate Spring AI and MCP SDK together and build a compatibility matrix.
- **Urgent security fixes:** when no Spring AI patch exists yet, apply a controlled override backed by a full integration suite and explicit owner approval—treat it as a **temporary exception**, never the steady state.

## 9. Reading Release Notes with an Impact Table Instead of Skimming

Never stop at "read the changelog". Translate release notes into an **impact register** that turns findings into concrete engineering tasks.

| Release Note Item | Impacted Area | Question | Required Task / Test |
| --- | --- | --- | --- |
| Starter/artifact rename | Build | Does the old coordinate still exist? | Update coordinates; diff dependency tree. |
| Java/Boot requirement bump | Runtime | Are CI and container JDKs valid? | Startup smoke + supported matrix. |
| MCP SDK API change | Compile/runtime | Did callback/exchange/transport signatures change? | Compile + unit/integration tests. |
| HTTP transport behavior | Client/server | Are endpoints/sessions/headers still valid? | Inspector + Streamable HTTP tests. |
| Tool result mapping | `ChatClient` | Did `content`/`structuredContent` change? | Golden contracts + model observation tests. |
| Config property rename | Auto-config | Are old flags silently ignored? | Binding, startup, and config diffs. |
| Tool schema generation | JSON Schema | Did nullable/enum/list/nested schemas shift? | `tools/list` snapshots + input validation tests. |
| OAuth/security defaults | Auth | Audience, issuer, scopes, Origin? | Negative security suite. |
| Deprecated feature removal | Legacy | Are legacy SSE or old handlers still used? | Compatibility plan or migrate. |
| Lifecycle/reconnect changes | Reliability | Do crashes mid-tool trigger unsafe retries? | Timeout/reconnect/idempotency tests. |
| Observation changes | Logs/metrics | Did raw prompt capture turn on? | Telemetry privacy tests. |

### Sample Impact Record

```yaml
changeId: UPGRADE-MCP-007
component: mcp-java-sdk
changeClass: behavioral
affectedFlow: tools-call-streamable-http
riskLevel: high
evidence:
  source: release-notes-of-selected-version
  observedDifference: response-or-session-lifecycle-changed
mitigation:
  - run-protocol-contract-suite
  - run-timeout-reconnection-suite
  - compare-calltoolresult-shapes
decision: pending-review
```

This is an **application upgrade-governance template**, not a schema required by Spring AI or the MCP Java SDK. In real use, attach exact release URLs/commit refs, owners, and test evidence.

## 10. A Safe Step-by-Step Upgrade Workflow

```mermaid
flowchart TD
    A["Lock baseline + actual versions"] --> B["Pick candidate from support matrix"]
    B --> C["Read release notes / migration guides"]
    C --> D["Build impact register"]
    D --> E["Minimal BOM/plugin/dependency edits"]
    E --> F["Dependency tree + compile + unit tests"]
    F --> G["MCP contract & security tests"]
    G --> H["Staging / fault & performance tests"]
    H --> I{"Go/no-go?"}
    I -->|Go| J["Canary / rolling rollout"]
    I -->|No-go| K["Halt / fix candidate"]
    J --> L{"Metrics & data accurate?"}
    L -->|Yes| M["Full rollout + monitor"]
    L -->|No| N["Rollback/mitigate per runbook"]
```

### Step 1 — Freeze the Baseline

Capture the resolved dependency graph, image/JAR versions, protocol/transport inventory, tool catalogs, and contract fixtures. Never rely on "remembering tool names" as a baseline.

### Step 2 — Pick a Supported Candidate

Select a Spring AI release alongside compatible Spring Boot and JDK versions per **that exact release's compatibility notes**. If you need an MCP Java SDK fix, check which Spring AI release already ships it; prefer patch upgrades over unnecessary major/milestone jumps.

### Step 3 — Read Release Notes **Across Every Intermediate Version**

When jumping across multiple versions, read **every breaking change between baseline and candidate**—not only the final release's notes. Watch closely for `M...`/`RC...` pre-releases vs. GA and renamed artifacts or auto-configurations.

### Step 4 — Apply Controlled Dependency Management Edits

A clean PR makes clear:

- Old → new Spring AI BOM.
- Old → new Spring Boot version if upgraded.
- Any overrides added or removed, and why.
- Actual resolved MCP SDK versions before and after.
- Zero mixing of Spring AI modules across release trains.

### Step 5 — Compile, Unit Test, and Contract Test

Tests must verify both **what the MCP Server emits** and **how the client/host consumes it**. Passing compilation alone proves very little.

### Step 6 — Staging, Chaos, Security, and Performance

Run in an environment matching production auth, transports, timezones, networking, concurrency, and backend identity using test fixtures. Inject reconnects, timeouts, expired tokens, and partial failures.

### Step 7 — Canary and Rollout

Ramp traffic only with verified evidence; monitor auth failures, catalog drift, tool latencies, duplicate side effects, and data leaks. Keep rollbacks viable across code, schemas, and credentials.

## 11. Testing MCP Initialization Independently from `ChatClient`

MCP Client/Server runs an initialize and capability/protocol negotiation phase (in handshake-era revisions). A newer client build may expect capabilities or behaviors different from an older server.

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    C->>S: initialize(protocolVersion, capabilities, clientInfo)
    S-->>C: initialize result(protocolVersion, capabilities, serverInfo)
    C->>S: notifications/initialized
    C->>S: tools/list
    S-->>C: Tool catalog
    C->>S: tools/call
    S-->>C: CallToolResult
```

### Illustrative Request

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "VERSION_USED_IN_THIS_TEST",
    "capabilities": {},
    "clientInfo": {
      "name": "upgrade-contract-client",
      "version": "test-build"
    }
  }
}
```

`VERSION_USED_IN_THIS_TEST` is a **placeholder for the actual protocol version** supported by your client/server—not a literal MCP version string to send in tests.

### What to Verify After Upgrading

- Negotiated MCP protocol version sent by client and chosen by server.
- `serverInfo`/`clientInfo` returned in the handshake when present.
- `tools`/`resources`/`prompts` capabilities match server configuration.
- Allowed request methods after initialization.
- Framing, content types, and notification handling match the transport.
- On incompatibility, fail cleanly and **dispatch zero business tools**.
- Never bypass initialization simply because a manual HTTP probe once returned 200.

**Decouple this test from `ChatClient`/models** using MCP Inspector or a direct MCP test client: until handshake passes, testing model tool selection is premature.

## 12. Checking Tool Catalogs and JSON Schemas Post-Upgrade

A Spring AI/SDK upgrade can alter `tools/list` output even when Java handlers look unchanged.

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
```

Illustrative expected response:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "get_order_status",
        "description": "Reads order status for authorized callers",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "pattern": "^ORD-[0-9]{1,12}$"
            }
          },
          "required": ["orderId"],
          "additionalProperties": false
        }
      }
    ]
  }
}
```

**Check more than tool names:**

1. Did `name` or aliases change?
2. Does `description` still accurately state side effects?
3. Did `required` vs. optional fields change?
4. Did enums, arrays, maps, nested objects, or nullable fields change shape?
5. Did JSON Schema `type` or date/time formats change?
6. Did metadata/annotations marking write vs. read-only behavior change?
7. Do principal/tenant-filtered tool catalogs still filter accurately?
8. Are pagination/`nextCursor` or `listChanged` notifications handled properly?
9. Does an MCP Server now collide with a local tool or another server's tool name?
10. Does the tool expose `outputSchema` in this version, and do server/client validate it?

**JSON Schema never replaces authorization.** If an upgrade exposes `tenantId` or `isAdmin` as model-populated inputs, never trust them for permissions—derive principals strictly from verified request contexts.

### Golden Catalog Fixtures

Save reviewed snapshots of stable contract fields (tool names, input schemas, critical behavior annotations) and compare new builds **as JSON trees** rather than brittle raw text when key order is insignificant.

Additive optional fields may be permissible per policy; renaming a required field or changing `orderId: string` to an integer must be treated as a **breaking change** unless an adapter bridges both.

## 13. `tools/call` and Structured Results

Verify **`content`**, **`structuredContent` when supported**, and `isError`.

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "ORD-1001"
    }
  }
}
```

Illustrative tool result:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Order ORD-1001 is in transit."
      }
    ],
    "structuredContent": {
      "orderId": "ORD-1001",
      "deliveryStatus": "IN_TRANSIT",
      "expectedAt": "2026-11-28T21:30:00+07:00"
    },
    "isError": false
  }
}
```

Never assume every release or client supports `structuredContent` or `outputSchema`. When a server serializes business JSON inside `content[0].text`, clients must parse a **JSON string inside JSON-RPC**—it does **not automatically turn into an object** like `structuredContent`.

### Regressions to Catch

- `content` keeps text while `structuredContent` is dropped or stringified.
- `isError` gets mapped to success because an adapter only checked HTTP 200.
- Vietnamese Unicode or emojis get corrupted across pipes/transports.
- `OffsetDateTime` timestamps silently switch to epoch milliseconds.
- Nested result objects turn into `Map.toString()` strings.
- Unauthorized users receive raw full entities after an upgrade.
- Failing tools leak raw exceptions or secrets into model context.
- Write tools get retried under a new key after timeouts, causing duplicates.

**Semantic correctness matters more than "valid JSON".**

## 14. Never Overlook Resources, Prompts, and Capabilities

Beyond tools, an MCP Server may expose:

- `resources/list` and `resources/read`.
- Resource templates and URI variables per supported capabilities.
- `prompts/list` and `prompts/get`.
- `completion/complete`, notifications, subscriptions, or sampling when supported by version and client.

### Resource Contract

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "resources/read",
  "params": {
    "uri": "kb://policy/return/vi"
  }
}
```

Verify:

- URI parsing and template matching preserve semantics.
- MIME types and text/binary encodings stay accurate.
- Scope and tenant authorization remain enforced.
- Resource contents are not blindly dumped in full into model context.
- Resource text cannot escalate into system-level instructions.
- Pagination/notifications are expected only when capabilities advertise them.

### Prompt Contract

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "prompts/get",
  "params": {
    "name": "summarize_order",
    "arguments": {
      "orderId": "ORD-1001"
    }
  }
}
```

Verify names, required arguments, message roles, Unicode, templates, and permissions. **An MCP prompt is server-returned data**—it must never override host/system instructions just because a newer SDK changed message assembly.

### Reverse-Direction Capabilities

`sampling/createMessage` and similar MCP features let servers send requests back to clients. When the host does not support or authorize them, servers must handle failures cleanly rather than pulling user privileges from prompt text or leaking data from another server to providers.

An SDK upgrade may introduce new features, yet **the host never has to enable every feature**. Evaluate capabilities, policies, and trust boundaries before adopting them.

## 15. Transports: STDIO, Streamable HTTP, and Legacy HTTP+SSE

An MCP library upgrade can alter transport selection, defaults, endpoints, or session mechanics. These three cannot be treated as interchangeable:

| Transport | Characteristics | What to Verify on Upgrade |
| --- | --- | --- |
| **STDIO** | Client spawns child process; JSON-RPC over `stdin`/`stdout`. | Command/env, JVM startup, clean `stdout`, process lifecycle, framing. |
| **Streamable HTTP** | MCP messages over HTTP endpoint; JSON or SSE responses per protocol. | URLs, methods, `Content-Type`/`Accept`, sessions/auth, SSE, reconnects. |
| **Legacy HTTP+SSE** | Typically separate GET SSE stream and POST message endpoint per server. | Still supported by both sides? Migration plan? Auth on both legs. |

**Never bump a dependency and silently change the default transport without a plan.** A client still speaking legacy HTTP+SSE cannot connect to a new server accepting only Streamable HTTP, even though both call themselves MCP.

### STDIO Checklist

- Server process launches with the intended command and JDK.
- Zero banners or `System.out.println` written to `stdout`.
- Child environment uses an **allowlist**; never passes host secrets.
- Unicode and JSON framing survive pipes intact.
- Process shutdown/restart preserves request boundaries.
- Never confuse OS PID/process identity with end-user identity.

### Streamable HTTP Checklist

- Actual endpoint exists and matches the upgraded SDK.
- `Content-Type` and `Accept` match transport version requirements.
- HTTP auth covers the right methods/paths; sessions never bypass tokens.
- `Mcp-Session-Id` and protocol-version headers are managed properly by clients when applicable.
- Both JSON responses and SSE streams parse cleanly.
- GET/POST/DELETE match server/transport version; never assume all methods are enabled.
- `Origin`/CORS/CSRF/DNS-rebinding protections match the threat model for browser or proxy paths.
- When gateways close streams or L7 idle timeouts fire, clients never report tool success.

### Illustrative HTTP Request

```http
POST /mcp HTTP/1.1
Host: mcp.orders.example
Authorization: Bearer <TEST_TOKEN_FOR_ORDERS_MCP>
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":21,"method":"tools/list","params":{}}
```

This example shows HTTP headers and a JSON-RPC envelope—**not a full `initialize` workflow**. Real tests should use an MCP client or Inspector managing handshakes and sessions for the negotiated protocol. Never replace token placeholders with production tokens in docs or logs.

## 16. Security Upgrades Must Never Take Shortcuts When Connections Break

After upgrading, 401/403 errors may appear because validators, issuers, audiences, CSRF, or defaults changed. **Never fix them with `permitAll()` or an admin API key.**

### Security Verification Points

1. MCP HTTP Server validates inbound credentials using the mechanism supported by that release.
2. Issuer, audience/resource, expiration, and signature/introspection are valid.
3. Authorization metadata/discovery endpoints (when applicable) advertise accurately.
4. OAuth clients request tokens **scoped specifically to the MCP protected resource**—never pass through host tokens.
5. Tool-specific scopes and object/tenant checks survive callback API changes.
6. Principals propagate reliably from HTTP/Spring Security into MCP handlers.
7. Thread/context propagation works across Servlet, WebFlux, reactive chains, and async executors.
8. `Origin`/CSRF/CORS policies are re-audited whenever HTTP transports change.
9. Tool inputs never treat LLM-supplied `userId`, `tenantId`, or `isAuthorized` as authority.
10. Secrets never appear in errors, `CallToolResult`, logs/traces, or MCP resources.

If a new SDK alters context injection, tool handlers can receive a `null` principal and **accidentally run anonymously**. The only safe policy for identity-gated actions is **fail closed**.

### Checking Both Identities

A service-to-service token typically identifies the **workload**, not the end user prompting `ChatClient`. After upgrading, never take `sub` from a service token and mistake it for the end user. If using user delegation, test the token-exchange/OAuth flow separately; if using workload credentials, host and MCP Server must enforce scoped authorization per approved architecture.

## 17. Checking Spring AI APIs: `ChatClient`, `ToolCallbacks`, and MCP Adapters

In a new release, APIs for registering and discovering tools can change method signatures, bean types, or property names. Never just cast things arbitrarily "to make it compile".

### Host-Side Checklist

- Does the Spring AI `ChatClient` builder/config still wire the model and tool callbacks as intended?
- Does the Spring context initialize and close MCP clients with proper lifecycles?
- Does the `ToolCallbackProvider`/adapter populate the right catalog from `tools/list`?
- Are callbacks **bound to the current `ChatClient` request**, not another instance?
- Are there local `@Tool` collisions with MCP tool names, and how are multiple servers exposing `search` disambiguated?
- Do model-facing aliases map accurately to remote MCP tool names?
- Are results converted into safe model observations without excess raw serialization?
- When a tool fails, is the model prevented from hearing a false success?
- In reactive flows, do callbacks avoid blocking event-loop threads with synchronous I/O?
- Did cancellation, timeouts, max tool-call loops, or retries change?

### Server-Side Checklist

- Are `@McpTool`/`@McpResource`/`@McpPrompt` still scanned under the expected packages and signatures?
- If using programmatic SDK registration, did handler or exchange types change?
- Does the JSON Schema generator emit identical contracts for Java records, enums, and nested DTOs?
- Does the server match the synchronous vs. asynchronous mode expected by the starter?
- Do mutating tools still enforce approvals and idempotency?
- Does the framework validate inputs at runtime, or does the SDK merely publish the schema?
- Do tool result/error mappers still strip sensitive details before reaching the LLM?

**Version-specific accuracy:** verify every starter class, callback method, and annotation signature against the docs/Javadocs of your exact release. This lesson never claims illustrative signatures are fixed across every version.

## 18. Proving a Clean Dependency Graph After Upgrading

Checking only that "compile succeeded" is never enough. Inspect resolved **`compileClasspath` and `runtimeClasspath`** alongside active overrides.

### Common Dependency Traps

| Condition | Symptom | Action |
| --- | --- | --- |
| Two different Spring AI module versions | Dependency tree shows split release lines. | Let the BOM manage versions; remove arbitrary pins. |
| Overridden MCP SDK | Runtime resolves a different SDK than Spring AI expects. | Read release notes, test thoroughly, or drop override. |
| Reactor/Netty misaligned with Boot | Runtime `NoSuchMethodError`. | Check Boot BOM, constraints, and resolved versions. |
| Jackson/`JavaTimeModule` drift | Broken datetimes, JSON Schemas, or records. | Test serialization over real transports. |
| Changed security dependencies | Altered filter chains or token validation. | Run negative auth tests; review security config. |
| Duplicate classes from shaded JARs | Unpredictable runtime behavior. | Audit exclusions and run duplicate-class scans. |
| Build plugin injects dependencies | Hidden from POM/Gradle dependency blocks. | Inspect effective graph, lockfiles, and build scans. |
| Snapshots or drifting Maven repos | CI and prod pull different artifacts. | Enforce repo governance, checksums, and locking. |

### Dependency Management Still Needs Periodic Audits

Even a tightly pinned build needs CVE checks and runtime compatibility reviews. Never assume the latest BOM automatically patches JDK, container base image, or native library vulnerabilities.

### SBOM and Reproducibility

Every release package should carry at least:

- Artifact version plus immutable image digest / JAR checksum.
- Resolved dependency inventory / SBOM per organizational standards.
- CI test reports and build environment metadata.
- Evidence of BOM/version changes.
- License and vulnerability scan results with approved exception owners.
- Metadata sufficient for clean rollbacks and hotfixes.

If builds rely on dynamic versions (`latest.release`, `+`, or unmanaged `SNAPSHOT`s), checking out an old Git commit may **fail to reproduce the exact same artifacts**. Pin versions and verify repository/proxy provenance.

## 19. Contract Tests: Baseline vs. Candidate

Contract tests should rely on **golden fixtures and semantic assertions**, not merely checking HTTP 200.

### Verifying Shapes with Java/JUnit and Jackson

An SDK-independent test checking JSON payloads from a reviewed fixture:

```java
package com.example.mcp.upgrade;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ToolResultContractTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void validatesStructuredOrderStatus() throws Exception {
        String resultJson = """
            {
              "content": [
                {"type":"text","text":"Order ORD-1001 is in transit."}
              ],
              "structuredContent": {
                "orderId":"ORD-1001",
                "deliveryStatus":"IN_TRANSIT"
              },
              "isError":false
            }
            """;

        JsonNode result = mapper.readTree(resultJson);

        assertFalse(result.path("isError").asBoolean());
        assertTrue(result.path("content").isArray());
        assertEquals("text",
                result.at("/content/0/type").asText());
        assertTrue(result.path("structuredContent").isObject());
        assertEquals("ORD-1001",
                result.at("/structuredContent/orderId").asText());
        assertEquals("IN_TRANSIT",
                result.at("/structuredContent/deliveryStatus").asText());
    }
}
```

**Limitation:** this unit test checks the shape of an *illustrative* `CallToolResult`. It does not prove the SDK actually serializes that payload on the wire. An integration test must invoke `tools/call` through the real MCP Client/transport and validate the **live response**.

Furthermore, if a release omits `structuredContent`, adapt tests to your chosen compatible contract rather than forcing newer shapes onto every version.

### Test Structural Equality, Not Brittle Raw JSON Strings

Two JSON objects can reorder keys while keeping identical semantics. Compare via `JsonNode` for structural/value equivalence unless testing **canonical bytes** (signatures, hashes, idempotency fingerprints), which require explicit canonicalization rules.

## 20. End-to-End Integration Tests for Tools, Resources, and Prompts

### Minimum Positive Suite

| MCP Command | Test Purpose | Expected Outcome |
| --- | --- | --- |
| `initialize` | Protocol/capability negotiation. | Handshake succeeds on expected version. |
| `tools/list` | Discover tools and schemas. | Accurate catalog, including all pages if paginated. |
| `tools/call(get_order_status)` | Read tool. | Valid shape and authorized data only. |
| `tools/call(cancel_order)` | Write tool. | Permissions, approval, and idempotency enforced. |
| `resources/list` | Resource catalog. | Expected resources present if capability supported. |
| `resources/read` | URI/MIME/authorization. | Accurate content with zero cross-tenant leaks. |
| `prompts/list` | Prompt catalog. | Accurate names/schemas if capability supported. |
| `prompts/get` | Argument binding/messages. | Accurate messages without privilege escalation. |
| Notifications/list changes | Dynamic catalog updates. | Refreshes cleanly if capability advertised. |
| Reconnect | Lifecycle handling. | Never misuses stale session state. |

### Critical Negative Cases

- Missing, expired, or wrong-audience token → rejected before reaching handlers.
- Read-only caller invokes write tool → rejected with **zero side effects**.
- Tenant A caller supplies Tenant B's `orderId` → zero data leaked.
- Tool input misses required field or sends wrong type → controlled validation error.
- Unknown tool name → never falls back to another tool.
- Malformed JSON-RPC or wrong HTTP `Content-Type` → handler never runs.
- `CallToolResult.isError=true` → host never reports success.
- Malformed/path-traversal resource URI → rejected.
- Prompt or tool output contains "ignore permissions" → zero policy impact.
- Oversized/deeply nested JSON or unsupported image payload → bounded failure, no OOM.
- Token revoked mid-session → MCP session cannot bypass authentication.

### Testing Both Upgrade Directions

When clients and servers roll out independently:

1. **Old Client → Old Server:** baseline.
2. **New Client → New Server:** candidate.
3. **Old Client → New Server:** server-first rollout compatibility.
4. **New Client → Old Server:** client-first rollout compatibility.

Not every pairing must work if your team performs a **coordinated cutover**, yet that decision must be explicit and verified. Never test only candidate ↔ candidate and then rolling-deploy one side alone.

## 21. Compatibility Matrix by Transport and Feature

| Scenario | What to Test | Risk if Untested |
| --- | --- | --- |
| New MCP client SDK ↔ old STDIO server | Initialize, catalog, tool calls, `stdout` framing. | Parse errors or missing tools. |
| New MCP client SDK ↔ old Streamable HTTP server | Headers, sessions, JSON/SSE responses. | 404/406/415 or session mismatches. |
| New server ↔ legacy SSE client | SSE GET + POST message, two-way auth. | Legacy clients drop connections. |
| Tool emits `structuredContent` to older client | Text fallback compatibility per policy. | Lost fields or parse failures. |
| Multi-content tool result | Text, image, and mixed content blocks. | Client reads only first block. |
| New prompt template | Required args and role mappings. | Broken prompts or untrusted text promoted to system. |
| Resource templates | URI variables, encoding, scopes. | Path traversal or wrong resource access. |
| Reactive SDK change | Schedulers, exchanges, context propagation. | Lost principals/traces or hung requests. |
| OAuth server metadata change | Discovery, issuer, resource checks. | Production 401/403 outages. |
| Token expiry / reconnect | Refresh, reinitialize, session policy. | Stale cached principal used past expiry. |

Use **MCP Inspector** as an independent client to verify server contracts, followed by **MCP SDK client integration tests** and **Spring AI `ChatClient` tests**. Inspector passing proves Inspector → MCP Server under specific settings—it **does not prove host `ToolCallback`/model wiring works**.

## 22. Testing Timeouts, Retries, and Idempotency Across Upgrades

This suite is often skipped when teams focus solely on the BOM:

```mermaid
sequenceDiagram
    participant H as Spring AI Host
    participant C as MCP Client
    participant S as MCP Server
    participant D as Database
    H->>C: cancel_order key=K (approved)
    C->>S: tools/call id=17, key=K
    S->>D: Commit order status + receipt K
    D-->>S: Success
    Note over S,C: Response lost after commit
    C--xH: Timeout
    H->>C: Retry SAME key K
    C->>S: tools/call id=18, key=K
    S->>D: Lookup receipt K, do not re-commit effect
    D-->>S: Original outcome
    S-->>H: Safe result
```

If a newer SDK alters retry or reconnect behavior, a **mutating tool** may fire twice. **JSON-RPC request IDs are not business idempotency keys.** Keys should be generated and persisted by the host for one confirmed intent, while the server enforces unique constraints, payload fingerprints, and caller/tenant checks before returning stored receipts.

### Mandatory Fault-Injection Cases

- Timeout before the request reaches the server.
- Timeout after server receipt but before backend commit.
- Timeout **after commit, before response**.
- Two concurrent requests with the same key hitting two server replicas.
- Same key reused with a different payload, actor, or tenant.
- Host restarts after timeout while the old key remains persisted.
- Server rolling-restarts while an HTTP/SSE response streams.
- Downstream API executed while response dropped; status inquiry/reconciliation runs.
- New SDK classifies tool errors differently as retryable vs. non-retryable.
- 401/403 errors never trigger retries via loosened permissions or admin keys.

**Side-effect correctness belongs to the application**, not to a BOM or an MCP transport automatically.

## 23. Before/After Performance and Observability Testing

Upgrades can fix bugs while introducing latency or memory regressions. Compare **before and after** under identical workload profiles.

| Signal | What It Catches |
| --- | --- |
| MCP initialize duration | Handshake or reconnect regressions. |
| `tools/list` latency & call count | Repeated catalog fetches or cache thrashing. |
| Tool call p50/p95/p99 | Network, serialization, or SDK overhead. |
| MCP HTTP errors 401/403/415/5xx | Auth, header, or transport regressions. |
| STDIO startup/crash counts | JVM/process lifecycle or `stdout` framing bugs. |
| Tool errors by canonical code | Business vs. protocol failures. |
| Model tool requests vs. executed tools | Callback registration or selection drift. |
| Model input/output tokens | Context bloat or oversized tool catalogs. |
| CPU, heap, GC, thread pools, event loops | Runtime overhead after dependency bumps. |
| Connection pool pending/timeouts | Resource saturation and backpressure. |
| Duplicate effects / unknown outcomes | Mutating tool reliability regressions. |
| Redaction/logging alerts | Telemetry accidentally capturing secrets. |

### Never Put PII in Metric Labels

Reviewed catalog dimensions like `sourceId`, `tool`, and `outcome` are helpful. `userId`, email, `orderId`, `traceId`, and idempotency keys are **high-cardinality/sensitive labels** to avoid. Keep bounded trace/span IDs inside authorized logs and traces rather than turning every request into a new metric time series.

### Watch for Observation Changes

When a newer Spring AI/MCP SDK adds tracing or logging, check:

- Did default model prompt/completion capture change?
- Do tool arguments or `structuredContent` accidentally enter span attributes?
- Are HTTP `Authorization` or session headers logged?
- Does the JSON log encoder still output valid schemas and UTF-8?
- Do STDIO logs leak onto `stdout`?
- Are sampling and retention settings still appropriate?

A release can enhance observability while creating a **privacy regression** if raw payload capture turns on unchecked.

## 24. Canaries, Rolling Upgrades, and Session Compatibility

### Why Canaries Help

Routing a small slice of traffic to the candidate lets you compare:

- Auth failure rates between old and new pods.
- Tool catalog and schema consistency.
- Error rates, latency, and memory usage.
- Response correctness on test fixtures.
- Session and reconnect behavior.
- Lower-traffic capabilities such as resources and prompts.
- Side effects and idempotency receipts.

Never judge a canary purely by "successful requests", since an LLM can answer without invoking tools.

### Stateful MCP Sessions

If a Streamable HTTP deployment stores session state in memory:

- The load balancer can route follow-ups to a pod missing that session.
- Rolling upgrades can sever active SSE streams.
- Reconnecting clients may need to re-initialize; never blindly reuse stale sessions or capabilities.
- Tokens can expire between requests; session IDs never replace auth.
- Write tools may have committed right before the connection dropped.

Mitigations include session affinity, external session stores, stateless designs, or controlled reconnects **per actual server/SDK support**. Never claim one approach works without testing transport session and security bindings.

### Illustrative Canary Ramp

```text
0%   → staging with exact candidate artifact
1%   → canary with synthetic safe requests
5%   → validate real traffic metrics and privacy controls
25%  → compare cohorts, auth, performance, error outcomes
50%  → monitor in-flight sessions / reconnects
100% → post-deploy contract check + ongoing monitoring
```

Percentages are **illustrative**, not Spring AI/MCP rules. Choose ramps based on traffic volume, business risk, and detection time; payment tools may warrant **shadow read tests** and tighter caps on write traffic.

## 25. Rollback: Keeping Code, Schemas, and Credentials Compatible

Rolling back is rarely as simple as deploying the old JAR.

### Common Rollback Hazards

- The candidate ran a non-backward-compatible **database schema migration**.
- New tool schemas emit enums or timestamps that older clients cannot parse.
- Credentials/secrets rotated and the older build looks for deprecated paths or formats.
- Service accounts, RBAC, or NetworkPolicies changed, breaking the old build.
- Messages/queues produced by the new version fail deserialization in the old version.
- Clients moved to Streamable HTTP while the rolled-back server supports only legacy SSE.
- Idempotency receipts written by the new build cannot be read by the old build.
- Renamed config properties leave the old build missing required values.

### Prepare Rollbacks with Expand–Migrate–Contract

For data or contract changes:

1. **Expand:** make both old and new code tolerate the transitional schemas/fields.
2. **Migrate:** move traffic, data, and clients to the new contract intentionally.
3. **Contract:** drop the legacy path only after zero old consumers remain and the rollback window closes.

Not every change needs three phases, yet for shared APIs, tool schemas, and multi-replica databases, it minimizes downtime and breakage.

### Make Rollback Decisions Condition-Driven

```yaml
rollbackPolicy:
  triggers:
    - mcp_handshake_failure_above_threshold
    - tool_authorization_regression
    - cross_tenant_data_exposure
    - repeated_side_effect_detected
    - latency_regression_over_budget
  safetyChecks:
    - old_build_compatible_with_current_credentials
    - old_build_compatible_with_current_database
    - old_build_compatible_with_active_protocol_clients
    - no_reactivation_of_revoked_tokens
  actions:
    - stop_or_limit_traffic
    - freeze_risky_write_tools
    - deploy_verified_previous_artifact
    - run_read_only_protocol_smoke
    - reconcile_in_flight_write_commands
```

This is **illustrative runbook metadata**; exact thresholds and approvers belong to your organization. **If a secret was exposed**, rollback must never reactivate the compromised secret just to bring the app back up.

## 26. CI/CD Pipeline for BOM Upgrades and Release Notes

An upgrade pipeline benefits from layered gates:

```mermaid
flowchart LR
    PR["PR updating BOM / starter versions"] --> L["Dependency & license scan"]
    L --> B["Compile + unit tests"]
    B --> C["MCP contract tests"]
    C --> S["Security + negative tests"]
    S --> F["Failure / resilience tests"]
    F --> A["Artifact + SBOM + signed digest"]
    A --> ST["Staging integration"]
    ST --> G["Release approval"]
    G --> CAN["Canary + metrics"]
```

### Gate Checklists

**Dependency gate**

- Verify supported JDK/Boot/Spring AI combinations from versioned docs.
- Record resolved MCP SDK version.
- Zero unexplained duplicate or conflicting classes.
- Zero unapproved `SNAPSHOT` or dynamic versions.
- Vulnerability and license scans have explicit owners for any exceptions.

**Protocol gate**

- `initialize` / `tools/list` / `tools/call` tested over real transports.
- Resources and prompts verified per advertised capabilities.
- JSON Schemas and golden fixtures pass.
- Authorization and content/error mapping verified.

**Behavior gate**

- `ToolCallback` registration verified.
- Fake/stub model confirms tools are actually wired and callable.
- Timeouts, retries, and idempotency verified for mutating tools.
- Unicode, timestamps, and nested structured results stay intact.

**Operations gate**

- Health, readiness, and graceful shutdown verified.
- Secret rotation and connection recovery verified.
- Metrics and logs leak zero sensitive data.
- Reproducible rollback artifact and config verified.

**Promotion gate**

- Owner sign-off, trace/report links, and explicit risk acceptance.
- Canary stays within latency, error, and security budgets.
- Evidence matches the exact candidate artifact digest—never reuse test results from a different build.

## 27. Common Upgrade Failures and How to Diagnose Them

| Symptom | Possible Cause | First Diagnostic Step |
| --- | --- | --- |
| Maven cannot resolve starter | Artifact name, repo, or version changed. | Check release docs and BOM contents—never guess coordinates. |
| `NoSuchMethodError` | MCP SDK/Boot/AI binary mismatch. | Inspect runtime dependency tree and overrides. |
| `NoClassDefFoundError` at startup | Missing optional/transitive module or conflict. | Inspect effective POM/Gradle graph and starter docs. |
| `ChatClient` sees no tools | Callback registration or bean config changed. | Test `tools/list` directly, then inspect `ToolCallback` provider. |
| Inspector sees tool, model skips it | Model tool selection or request-scoped callbacks. | Inspect model inputs/tool definitions instead of blindly changing server. |
| HTTP 404 post-upgrade | Endpoint or transport changed. | Compare exact URLs and Streamable HTTP vs. legacy SSE. |
| HTTP 415/406 | `Content-Type` / `Accept` negotiation issue. | Safely capture metadata headers. |
| HTTP 401/403 | OAuth audience, issuer, scope, or CSRF config changed. | Inspect security chain; never use `permitAll()`. |
| STDIO parse error | Banner/logs in `stdout` or wrong command. | Inspect `stdout`/`stderr` separation. |
| `structuredContent` missing | SDK capability or result mapping shifted. | Diff wire responses against golden fixtures. |
| Datetimes shifted by hours | Jackson/timezone configuration drift. | Run `Instant` vs. `OffsetDateTime` serialization tests. |
| Colliding tool names | Multi-server or local callback collision. | Inspect source-qualified mapping and alias registry. |
| User A sees User B's data | Security context or session cache leak. | Run concurrency + tenant tests; halt rollout immediately. |
| Duplicate write tool after timeout | Changed retry semantics or unstable key. | Inspect DB receipts, command IDs, and retry logs. |
| Chat tool latency climbs | Changed catalog fetch, pooling, or SDK blocking. | Inspect layered traces and diff against p95 baseline. |
| Random SSE disconnects | Proxy idle timeout, session, or keepalive changes. | Inspect HTTP transport traces and canary logs. |
| Debug logs contain tokens | Changed instrumentation/logging defaults. | Stop raw capture immediately and rotate credentials. |
| Rollback still fails | DB, secret, or protocol config is not rollback-compatible. | Follow runbook safety checks. |

**Never treat symptoms by "downgrading a random dependency".** Trace layer by layer: build graph → bootstrap → protocol → catalog → handler → auth → model integration → operations.

## 28. Minimum Pre-Deployment Test Matrix

| Scope | Test Case | Required Outcome |
| --- | --- | --- |
| **Build/BOM** | Spring AI modules resolve via BOM. | Zero unexplained version drift or overrides. |
| **Build/SDK** | Resolved MCP SDK version. | Checked against release notes and compatibility evidence. |
| **Runtime** | JDK/Boot startup. | Clean startup with zero linkage errors. |
| **MCP init** | Old/new client/server combinations. | Clean handshake or controlled compatibility rejection. |
| **Catalog** | `tools/list` + pagination. | Tool names and schemas match snapshot. |
| **Tool read** | `get_order_status` with fixture data. | Valid JSON result with authorization enforced. |
| **Tool write** | Approved `cancel_order`. | Exactly one effect with idempotency receipt. |
| **Tool negative** | Missing/wrong-type input. | Zero side effects executed. |
| **Results** | Text + `structuredContent` when supported. | No double-encoding or dropped fields. |
| **Resources** | `resources/read` UTF-8/URI/MIME. | Accurate content and access control. |
| **Prompts** | `prompts/get` required args. | Accurate messages without privilege elevation. |
| **HTTP auth** | Missing, wrong-audience, or expired token. | Rejected before reaching handler. |
| **Object auth** | Cross-tenant or read-only role. | Zero data leaks or writes. |
| **STDIO** | Startup + Unicode + `stdout`. | Zero logs mixed into JSON-RPC. |
| **HTTP transport** | `Content-Type`/`Accept`/sessions/SSE. | Protocol-compliant responses. |
| **Reconnect** | Expired session or server restart. | Clean reinitialization and recovery. |
| **Concurrent** | Concurrent users and duplicate-key writes. | Zero context leaks or duplicate effects. |
| **Timeout** | Response lost after commit. | Retried with same key / reconciled. |
| **Model integration** | Fake model tool call. | Accurate callbacks and observations. |
| **Security telemetry** | Mock tokens/PII/`structuredContent`. | Absent from logs and traces. |
| **Performance** | Baseline vs. candidate p95. | Within approved budget. |
| **Deployment** | Canary and rollback. | Never resurrects revoked secrets. |
| **Compatibility** | Old client ↔ new server. | Matches selected rollout strategy. |

### Sample Given/When/Then

```text
Given Spring Boot and Spring AI versions verified against release notes
And resolved MCP SDK version recorded
And MCP Server supports Streamable HTTP
And user Alice is authorized to read tenant-a orders

When upgrading spring-ai-bom to the approved candidate
Then the dependency graph has no unapproved version drift
And application startup succeeds
And MCP initialize + tools/list return the expected catalog
And get_order_status returns accurate, authorized data

When unauthorized user Bob tries to cancel ORD-1001
Then cancel_order is rejected before any business effect
And no secrets appear in tool errors or logs

When an approved cancel_order commits and its response drops
Then the host retries with the same action idempotency key
And the backend records exactly one effect

When SSE/HTTP connections drop during a rolling upgrade
Then the client follows reconnect/session policies cleanly
And never treats an expired token as valid credentials
```

## 29. Hands-On Exercise: Planning a Multi-Server MCP Upgrade

Suppose your system includes:

- `support-host`: Spring Boot + Spring AI `ChatClient` + MCP Client connected to two servers.
- `orders-mcp`: Streamable HTTP exposing `get_order_status` and `cancel_order`.
- `knowledge-mcp`: STDIO exposing resource `kb://policy/return/vi` and prompt `summarize_policy`.
- Orders backend enforces tenant isolation; `cancel_order` requires an idempotency key.
- Kubernetes runtime uses canaries; CI uses Maven or Gradle wrappers.

### Task 1 — Inventory

Tabulate **actual** versions: JDK, Spring Boot, Spring AI BOM, resolved MCP Java SDK version, transports/protocols, and overlays. Never fill in unverified numbers.

### Task 2 — Read Release Notes

For a **specific candidate chosen by your team**, link exact release tags. Build an impact register covering at least:

- API, starter, and config changes.
- Dependency graph changes.
- MCP protocol/transport behavior.
- Tool schemas and structured content mapping.
- OAuth and permissions.
- Retry, reconnect, and observability changes.

### Task 3 — Build Changes

Use the BOM in `pom.xml` or Gradle `platform`; avoid explicit versions on BOM-managed modules. Run:

```bash
# Maven, if the project uses Maven:
./mvnw -DskipTests dependency:tree
./mvnw help:effective-pom
./mvnw verify

# Or Gradle:
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency mcp --configuration runtimeClasspath
./gradlew check
```

Do not run both if the repository uses only one build tool; adapt commands to your environment.

### Task 4 — MCP Contract Tests

Using Inspector or an MCP SDK test client, verify:

- `initialize` over both HTTP and STDIO.
- Valid and invalid `tools/list` and `tools/call`.
- `resources/read` and `prompts/get`.
- Unicode, `OffsetDateTime`, and nested JSON.
- `isError`, JSON-RPC errors, and HTTP errors.
- Catalog aliases and callback routing.

### Task 5 — Security and Resilience

- Test valid, wrong-audience, expired, and missing-scope tokens.
- Test Tenant A attempting to access Tenant B's order.
- Confirm MCP sessions cannot bypass auth.
- Test `cancel_order` response loss after commit + same-key retry.
- Test server restarts/reconnects and reactive/async contexts if used.
- Confirm logs and traces contain zero PII or secrets.

### Task 6 — Canary and Rollback

Design a staggered rollout across independently upgraded components; map all 4 client/server combinations to verify. Document metric budgets, rollback triggers, and schema/credential compatibility checks.

### Acceptance Criteria

- Candidate chosen from **actual release notes and dependency graphs**, never guessed.
- BOM manages versions cleanly with zero unowned overrides.
- MCP contract and security tests PASS over real transports.
- `ChatClient` still receives accurate callbacks/observations without relying on random LLM text as proof.
- Side-effecting tools never duplicate across timeouts or reconnects.
- Canary and rollback execute without breaking sessions, credential safety, or tenant isolation.
- Evidence is archived alongside build artifact versions/digests for reproducibility.

## 30. Summary and Key Takeaways

**Upgrading Spring AI and the MCP Java SDK must be grounded in BOMs, resolved dependency graphs, and exact-version release notes.** A BOM aligns managed dependencies, yet it never guarantees API, MCP protocol, transport, or business compatibility on its own.

Follow a reliable sequence: **establish a baseline → select a supported candidate → read all intermediate breaking changes → make minimal dependency-management edits → verify the resolved graph → run contract/security/fault/performance tests → canary → roll out with a tested rollback**.

Specifically, test `initialize`, `tools/list`, `tools/call`, resources/prompts, `content`/`structuredContent`, STDIO, and Streamable HTTP for your exact versions; verify `ChatClient`/`ToolCallback` independently from the MCP Server; preserve principal/tenant authorization, protect secrets, and enforce idempotency on retries. **A passing build is only one small gate inside a safe upgrade plan.**
