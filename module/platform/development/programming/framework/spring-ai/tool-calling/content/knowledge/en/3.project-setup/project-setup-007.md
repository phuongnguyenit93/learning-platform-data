# Documenting Versions and Reproducibility Conditions for Examples

A Spring AI Tool Calling example is only useful when readers can rebuild the environment, run the exact flow, and understand why outcomes might differ. Therefore, project setup should record both software versions and execution conditions: JDK, Spring Boot, Spring AI, build tool, dependencies, model configuration, tool schemas, input data, and external services.

With AI applications, "reproducible" has multiple levels. You can reproduce compiling and testing the source code; you can reproduce a callback handling the same input; however, you cannot always force a cloud-hosted model to return the exact same tokens as a previous run. Clearly state the level of reproducibility an example targets so learners know what is guaranteed and what depends on the model provider.

## After this lesson, you can

- Create a version matrix for JDK, Spring Boot, Spring AI, Maven or Gradle, and key components.
- Lock dependency versions using BOMs and wrappers while recording the actual resolved dependencies.
- Document runtime settings, providers, models, prompts, tool schemas, and test data without exposing secrets.
- Separate build reproducibility, tool logic reproducibility, and model response reproducibility.
- Create a manifest and sample dataset so others can rebuild the example in a controlled way.

## What does reproducing an example mean?

A Spring AI Tool Calling example typically involves at least four layers of conditions:

1. **Build environment:** JDK, Maven or Gradle, wrapper, plugins, Spring Boot, Spring AI, and resolved dependencies.
2. **Runtime environment:** operating system, CPU architecture, encoding, locale, timezone, profile, environment variables, and application configuration.
3. **Tool calling contract:** source code version, tool descriptions, method names, input schemas, output data types, and callback logic.
4. **AI and data environment:** provider, model, API version, generation parameters, prompts, input data, database state, and responses from dependent services.

If you only state "use the latest versions of Spring Boot and Spring AI," others cannot tell whether they are running the same example. A framework update can change APIs, auto-configuration behavior, transitive dependencies, or schema generation behavior.

Distinguish three levels:

| Reproducibility level | What can be controlled | Verification example |
|---|---|---|
| Build | JDK, wrapper, plugins, dependencies, and source code | The same commit builds and passes tests in the documented environment |
| Business execution | Inputs, data, clock, permissions, and dependent services | The same tool call request produces the same output from a service or fixture |
| Model behavior | Model, prompts, parameters, schemas, and provider | Tool choice, arguments, and results can be evaluated against criteria; token-for-token identity is not assumed |

For models accessed via external APIs, providers may update infrastructure or model aliases without any changes to your application code. Even a temperature of 0 does not guarantee strictly identical outputs across every call. Therefore, aim to reproduce the conditions and verify essential behavior rather than promising character-for-character identical text output.

## Minimum version table

Every example should include a version table in its README or a manifest file. The table must state the exact version, where the version is pinned, and why that component matters.

| Component | What to record | Why it matters |
|---|---|---|
| Java | Full JDK version and JDK vendor | Affects bytecode, compiler, and runtime |
| Spring Boot | Full release version | Determines managed dependencies and auto-configuration |
| Spring AI | Full release version | Determines `Tool`, `ToolCallback`, `ToolContext` APIs, and model integrations |
| Maven or Gradle | Wrapper version | Avoids reliance on globally installed tools |
| Build plugins | Versions of key plugins | Prevents shifts in compile, test, and packaging behavior |
| Dependencies | Actual resolved versions | Surfaces conflicts or transitive dependency changes |
| Model provider | Provider name, endpoint, region, and API version if applicable | Connects to the right service and protocol |
| Model | Model snapshot or specific version identifier | Distinguishes pinned snapshots from updatable aliases |
| Data and dependent services | Schema version, migrations, fixtures, or stubs | Ensures equivalent business inputs |

An illustrative version set might use Java 21, Spring Boot 3.4.4, Spring AI 1.0.0, and Maven 3.9.9. This is an example of how to record specific release versions, not an upgrade recommendation for every project. When applying it, check the compatibility matrix for your chosen Spring AI version, then record the exact set of versions that built cleanly.

Do not use ambiguous values like `latest`, `RELEASE`, `SNAPSHOT`, version ranges, or mutable container tags in an example meant to be reproducible. If you must use a snapshot during development, also record the timestamp or commit identifying the artifact, the download repository, and when it was used.

## Managing Spring Boot and Spring AI versions with a BOM

Spring Boot manages a compatible set of dependencies through dependency management. Spring AI provides its own BOM to manage Spring AI module versions as a unified set. Declaring the BOM ensures Spring AI starters and modules use the same release, avoiding per-artifact version pinning.

The Maven example below locks Spring Boot and Spring AI versions. The illustrative set here is Java 21, Spring Boot 3.4.4, and Spring AI 1.0.0; before using them in a real project, verify they match your project's support matrix.

~~~xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.4.4</version>
    <relativePath/>
</parent>

<properties>
    <java.version>21</java.version>
    <spring-ai.version>1.0.0</spring-ai.version>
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
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The starter dependency above is an example using the OpenAI chat model. If the exercise uses a different provider or module, substitute the corresponding artifact from the same Spring AI release. Do not mix milestone, snapshot, and stable modules in the same example without a clear reason and explicit compatibility verification.

Several dependency management rules:

- Declare versions in one place via the parent or BOM; avoid repeating versions on individual dependencies.
- Do not manually override a dependency managed by Spring Boot or the Spring AI BOM unless you understand the compatibility impact.
- Pin build plugin versions if they are not managed by the parent.
- Do not use dependency version ranges in reproducible examples.
- Inspect the dependency tree after changing a BOM or starter to detect two versions of the same library.
- Commit build configuration files and wrappers to the repository so others use the exact same tools.

### If the project uses Gradle

Gradle can import a BOM using the dependency management plugin or native platform support. The following Kotlin DSL example uses a similar illustrative set of versions:

~~~kotlin
plugins {
    java
    id("org.springframework.boot") version "3.4.4"
    id("io.spring.dependency-management") version "1.1.7"
}

group = "com.example"
version = "0.0.1"

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

extra["springAiVersion"] = "1.0.0"

dependencyManagement {
    imports {
        mavenBom(
            "org.springframework.ai:spring-ai-bom:${property("springAiVersion")}"
        )
    }
}

dependencies {
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
~~~

Choose Maven or Gradle according to the project structure and use the matching wrapper. Do not maintain two separate build configurations for the same exercise without a specific requirement, as doing so adds another potential source of drift to verify.

## Using wrappers to pin the build tool

Wrappers save learners from having to manually install the exact Maven or Gradle version before running the project. The repository must include the wrapper scripts and version distribution configuration.

For Maven, commit files such as:

- `mvnw` and `mvnw.cmd`;
- the `.mvn/wrapper/` directory, containing `maven-wrapper.properties` and required wrapper files.

In `maven-wrapper.properties`, configure `distributionUrl` to point to a specific Maven release. When supported by your setup, also record the distribution checksum to verify downloaded content. For Gradle, commit `gradlew`, `gradlew.bat`, the `gradle/wrapper/` directory, and `distributionUrl` along with a checksum if available.

Run commands through the wrapper instead of relying on globally installed commands:

~~~bash
# Linux or macOS
./mvnw -version
./mvnw -B -ntp clean verify

# Windows PowerShell or Command Prompt
.\mvnw.cmd -version
.\mvnw.cmd -B -ntp clean verify
~~~

For Gradle:

~~~bash
# Linux or macOS
./gradlew --version
./gradlew clean test

# Windows
.\gradlew.bat --version
.\gradlew.bat clean test
~~~

Save the `-version` or `--version` output in the build log or manifest. A wrapper pins the build tool version; it does not pin the JDK, dependencies, plugins, model provider, or external data. Those components must be declared separately.

## Recording the actual resolved dependencies

A BOM shows managed versions, but when investigating a specific build, save the actual resolved dependency list. Transitive dependencies can originate from multiple modules and can be altered by dependency management or resolution rules.

With Maven, you can export the dependency tree:

~~~bash
./mvnw -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -DoutputFile=target/dependency-tree.txt
~~~

On Windows, use `mvnw.cmd` instead of `./mvnw`. The dependency tree file identifies which module pulls in a library and which final version was selected. You can save it as a CI artifact or attach it to the release report of the example.

With Gradle, you can enable dependency locking to record resolved versions:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

After enabling locking, resolve the required configurations and write the lock state:

~~~bash
./gradlew dependencies --write-locks
~~~

Gradle also supports dependency verification to validate artifact checksums or signatures. For projects requiring software supply-chain controls, store verification metadata in the repository and update it through a review process.

Maven and Gradle handle dependency resolution differently. Regardless of the tool, note that a dependency tree file is evidence of a resolution that occurred; by itself, it does not replace the version settings, wrappers, plugins, and repositories required to reproduce that resolution.

## Pinning the runtime environment

The same source code can behave differently when the runtime or configuration differs. Record the following details for each example:

- Full JDK vendor and version, not just "Java 21".
- Operating system, CPU architecture, and container image if used.
- Default locale, timezone, and encoding.
- Active Spring profile.
- Environment variables affecting application behavior, recording only names and non-sensitive values.
- Database configuration, schema version, and applied migrations.
- Ports, endpoints, or dependent services relevant to the exercise.

To reduce cross-machine differences, set timezone and encoding explicitly when running the application or inside containers. If the example handles dates and times, inject a `Clock` into business services so tests can use a fixed point in time instead of calling the system clock in multiple places.

If using Docker, record the image along with its tag and digest. A tag like `latest` can point to a different image on a later pull; the digest uniquely identifies the specific image contents. Also record the image architecture when builds depend on CPU architecture.

## Recording provider and model details for Tool Calling examples

Tool calling is influenced by the model provider and generation settings. In configuration files, separate API keys and model names into environment variables:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_MODEL}
          temperature: 0
~~~

Never commit real API keys to Git, READMEs, logs, or fixtures. Learners create their own environment variables following the project guide or use the runtime environment's secret manager.

In addition to the configuration above, the example manifest should record:

- Provider and the endpoint or region used.
- API version if the provider uses one.
- Exact model ID; prefer a fixed snapshot/version if the provider supports it.
- Execution timestamp and model identifier metadata returned by the provider, if present.
- Temperature, top-p, token limits, seed if supported by the provider and model, tool choice, and parallel tool calling mode if configured.
- Standardized system prompt and user prompt, or a prompt revision identifier.
- List of provided tools, names, descriptions, JSON schemas, and callback code revision.
- Request ID or trace ID returned by the provider for tracing when needed.

Names like `latest` or a friendly alias can be remapped by the provider to a newer model. If only an alias is available, explicitly record the alias, call timestamp, and actual model version if provided in response metadata. Do not assume an alias preserves identical behavior over time.

A temperature of 0 can reduce randomness in some configurations, but it does not guarantee immutable outputs. Providers can change infrastructure, models, serving algorithms, or tool call handling. When reproducing a bug, save sanitized requests and responses alongside provider metadata and the execution timestamp.

## Recording the tool contract

For Spring AI Tool Calling, recording only the framework version is insufficient. The model sees tool descriptions and schemas; small changes in names, descriptions, or parameter types can alter how the model selects tools and constructs arguments.

For example, an order lookup tool might be declared as follows:

~~~java
@Component
class OrderTools {

    private final OrderQueryService orderQueryService;

    OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(description = "Look up the status of an order that the current user is permitted to view")
    public OrderStatus getOrderStatus(
            @ToolParam(description = "Order ID to look up") String orderId,
            ToolContext toolContext) {

        String customerId =
                (String) toolContext.getContext().get("customerId");

        return orderQueryService.getStatusForCustomer(orderId, customerId);
    }
}
~~~

So others can understand and verify the exact same contract, save or generate the following details:

1. Exact tool name and description at runtime.
2. Input JSON schema, including data types, required fields, and constraints.
3. Structure of the result returned by the callback.
4. Commit containing the tool implementation and the invoked business service.
5. Permissions and context passed through `ToolContext`.
6. Examples of valid inputs, missing or malformed inputs, and expected outputs.

If schemas are auto-generated by Spring AI from annotations, inspect the actual schema sent to the model rather than relying solely on code intent. Renaming parameters, descriptions, data types, or annotations can alter the contract received by the model.

`ToolContext` typically carries application-determined values such as `customerId`, `tenantId`, or correlation IDs. Document the field names and where they originate; never record secret values or real personal data in public documentation. Authorization data must still be checked inside the business service.

## Standardizing data and dependent services

Examples may call databases, shipping systems, payment APIs, or internal services. If these sources change between runs, results may also change even when the model and source code stay identical.

To keep them under control:

- Use small, clearly named and versioned fixture datasets.
- Document database migrations or schemas that must be applied before running.
- Use mock servers or stubbed responses for tests requiring deterministic outputs.
- Pin time using an injected `Clock` in services.
- Pin random seeds when supported by libraries and when randomness belongs to application-controlled code.
- Explicitly document any real services called during the exercise and what data they may mutate.
- Never use production accounts or real customer data as fixtures.

One distinction to keep clear: mocking an external service makes that service's response reproducible, but it does not test live connectivity with the provider. Therefore, keep stub-based tests for deterministic behavior and a separate group of integration tests for live connectivity with clear limits and execution conditions.

## Creating a manifest for each example

A small manifest file saves learners from piecing together versions across multiple files. The example below is a documentation template; replace `REPLACE_...` values with the actual values used. Do not place secrets in this file.

~~~yaml
example:
  id: tool-calling-order-status
  source:
    gitCommit: "REPLACE_WITH_COMMIT"
    workingTreeClean: "REPLACE_WITH_TRUE_OR_FALSE"
  runtime:
    javaVendor: "REPLACE_WITH_JDK_VENDOR"
    javaVersion: "REPLACE_WITH_FULL_JDK_VERSION"
    os: "REPLACE_WITH_OS_AND_VERSION"
    architecture: "REPLACE_WITH_ARCH"
    locale: "vi_VN"
    timezone: "Asia/Ho_Chi_Minh"
    encoding: "UTF-8"
  build:
    tool: "Maven"
    wrapperVersion: "3.9.9"
    springBoot: "3.4.4"
    springAi: "1.0.0"
    dependencyTree: "artifacts/dependency-tree.txt"
  ai:
    provider: "REPLACE_WITH_PROVIDER"
    endpointOrRegion: "REPLACE_WITH_ENDPOINT_OR_REGION"
    apiVersion: "REPLACE_IF_APPLICABLE"
    modelId: "REPLACE_WITH_MODEL_SNAPSHOT_OR_ALIAS"
    modelVersionFromResponse: "REPLACE_IF_AVAILABLE"
    temperature: 0
    topP: "RECORD_IF_CONFIGURED"
    maxTokens: "RECORD_IF_CONFIGURED"
    seed: "RECORD_IF_SUPPORTED"
    promptRevision: "REPLACE_WITH_PROMPT_REVISION"
    toolSchemaRevision: "REPLACE_WITH_SCHEMA_REVISION"
  tools:
    - name: "getOrderStatus"
      sourceCommit: "REPLACE_WITH_COMMIT"
      inputFixture: "fixtures/order-status-request.json"
      expectedResult: "fixtures/order-status-result.json"
  externalDependencies:
    databaseMigration: "REPLACE_WITH_MIGRATION_VERSION"
    externalServices: "Stubbed shipping API"
  execution:
    command: "./mvnw -B -ntp clean verify"
    executedAt: "REPLACE_WITH_ISO_8601_TIMESTAMP"
    result: "PASS_OR_FAIL"
~~~

The manifest can live in the example directory or be generated as a CI artifact. Standardize on one manifest schema across the entire module so lessons can be compared and updated consistently.

Do not record API keys, access tokens, cookies, database passwords, personal data, or full production payloads. If you need to reference a secret, write only the environment variable name or secret manager key name, such as `OPENAI_API_KEY`, never its value.

## Workflow for re-running an example

A workflow like the following can be placed in each lesson's README:

1. Check out the exact Git commit or tag for the example.
2. Install an appropriate JDK and verify with `java -version`.
3. Use the wrapper in the repository; confirm its version with `./mvnw -version` or `./gradlew --version`.
4. Configure required environment variables according to the template file without putting secrets into source control.
5. Initialize the database and apply the exact migrations or load the recorded fixtures.
6. Run provider-independent tests first to verify business logic and callbacks.
7. If the lesson calls a live model, configure the provider/model recorded in the manifest and run the corresponding integration tests.
8. Save logs, the dependency tree, the actual manifest, and test results for comparison.

Useful commands when working with Git and Maven:

~~~bash
git rev-parse HEAD
git status --short
java -version
./mvnw -version
./mvnw -B -ntp clean verify
./mvnw -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -DoutputFile=target/dependency-tree.txt
~~~

On Windows, replace `./mvnw` with `mvnw.cmd`. If the working tree has uncommitted changes, clearly note which files were modified because the Git commit alone does not fully represent the executed source state.

## Testing to know which parts are reproducible

Do not use a single successful model call as proof that the entire example is reproducible. Split tests along boundaries:

**Business service unit tests:** Call services directly with fixed data to verify state rules, access permissions, and outputs. These tests require no model provider.

**Callback and schema tests:** Verify tool names, descriptions, required parameters, data types, return payloads, and invalid-input handling. If schemas are framework-generated, verify the actual generated schema.

**Orchestration layer tests:** Use a fake model or recorded responses to verify the application properly handles a single tool call, multiple calls, disallowed tools, error results, and cases where the model answers without calling a tool.

**Live-model integration tests:** Run in a controlled manner against the provider and model recorded in the manifest. Verify criteria such as whether the chosen tool belongs to the allowed set, arguments are valid, permissions are enforced, and business results are accurate. Avoid asserting exact string equality over the entire prose answer.

**External service integration tests:** Use stubs for frequent repeated tests; reserve live connectivity tests for suitable environments and record timestamps, endpoints, and test data.

You can store a sanitized fixture suite containing conversation inputs, tool/schema lists, model-returned tool calls, callback outputs, and final answers. Replaying saved tool calls tests callbacks and the orchestration layer. It does not prove the model will independently choose the same tool given the same question again; evaluating tool selection still requires testing the model against explicit criteria.

## Troubleshooting differences across runs

When an example behaves differently from the documentation, compare items in this order:

- Are the Git commit and working tree status identical?
- Are the JDK, wrapper, and build tool version identical?
- Are Spring Boot, Spring AI, plugins, and the dependency tree identical?
- Are the profile, locale, timezone, and environment variables identical?
- Are the database, fixtures, migrations, time, and external service responses identical?
- Are the provider, endpoint, model snapshot, API version, and generation parameters identical?
- Have prompts, tool descriptions, schemas, or callback implementations changed?

Common symptoms:

| Symptom | Possible cause | How to check |
|---|---|---|
| Class or method not found after updating | Incompatible modules or APIs | Compare Spring Boot, Spring AI, and the dependency tree |
| Application cannot create `ChatModel` bean | Missing starter, provider config, or drifted dependencies | Check starter, profile, and auto-configuration report |
| Model does not select the tool as in the example | Different model, prompt, description, or schema | Compare request, tool schema, and model metadata |
| Callback receives wrong or missing arguments | Unclear schema or model produced invalid data | Check JSON schema and application-side validation |
| Tests produce different results over time | Clock, database, or external API changed | Use an injected fixed `Clock`, fixtures, and stubs |
| Builds differ across machines | Different JDK, wrapper, plugins, or resolved dependencies | Compare version outputs and dependency trees |

When upgrading versions, make controlled changes one group at a time: update Spring Boot or Spring AI, verify the compatibility matrix, resolve dependencies, run tests, update the manifest, and only then move on to the next change. Record the upgrade date, rationale, API changes, and verification results so learners know which version set the example uses.

## Pre-publication checklist for examples

- [ ] Recorded Git commit or tag and working tree status.
- [ ] Locked JDK, Spring Boot, Spring AI, and Maven/Gradle wrapper.
- [ ] Saved build configuration and matching dependency tree or lockfile.
- [ ] Recorded provider, endpoint, model ID, API version, and generation parameters.
- [ ] Recorded prompts, tool descriptions, schemas, and callback revision.
- [ ] Fixed fixtures, migrations, clock, and external services as needed.
- [ ] Separated business tests, callback tests, orchestration tests, and live-model tests.
- [ ] Stripped secrets and personal data from docs, logs, and fixtures.
- [ ] Recorded re-run commands and actual test results.
- [ ] Clearly stated which parts are reproducible and which remain provider-dependent.

## Key takeaways for project setup

A reproducible example must describe the exact state that ran: which source code, which JDK, which framework and dependencies, which configuration, which model, which tool schemas, and which data. BOMs and wrappers control versions; manifests and fixtures preserve conditions; boundary-specific tests pinpoint which parts behave reliably.

For Spring AI Tool Calling, take special care to record model metadata and tool schemas at execution time. When providers update models or serving behavior, you can still reproduce business processing, replay callbacks, and compare behavior against clear criteria. That is the foundation enabling examples to be learned from, verified, and maintained across updates.
