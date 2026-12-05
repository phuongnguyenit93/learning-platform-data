# Upgrading Spring AI and Verifying API and Configuration Compatibility

Upgrading Spring AI is not simply changing a dependency version number. An upgrade can simultaneously change Java and Spring Boot requirements, starter names, Java packages, model APIs, options, advisors, tool calling, and provider configuration. An application may compile cleanly yet still send requests to the wrong endpoint, use a different default model, map metadata incompletely, or change behavior in production.

In the **SPRING_AI_CORE** module, Spring Boot applications use abstractions such as **ChatModel**, **ChatClient**, **Prompt**, and **ChatResponse** to integrate AI models. An upgrade workflow should establish the target version and compatibility matrix first, manage dependencies under a single release train, audit APIs and provider configuration, and verify everything from compilation through live behavior. Then deploy incrementally with telemetry and a rollback plan.

After this lesson, learners will be able to:

- Build a compatibility matrix across JDK, Spring Boot, Spring AI, and provider integrations.
- Manage Spring AI versions consistently using a BOM in Maven or Gradle.
- Identify changes that can affect ChatModel, ChatClient, Prompt, ChatResponse, tool calling, and structured output.
- Audit starter artifacts, packages, model options, and configuration properties.
- Verify auto-configuration, bean wiring, secrets, and environment profiles.
- Build unit, context, adapter contract, integration, and regression tests.
- Compare quality, latency, token usage, and cost before and after upgrading.
- Execute a canary rollout, monitor, and roll back when regressions occur.

## 1. Why Does an Upgrade Require Multi-Layer Verification?

Spring AI sits between the Spring Boot application and the model provider's API. A change at one layer can affect the remaining layers.

| Layer | Components to check | Upgrade risks |
| --- | --- | --- |
| Java | JDK, compiler target, runtime image | New dependency requires a higher Java version or incompatible bytecode |
| Spring Boot | BOM, auto-configuration, property binding | Target Spring AI release is incompatible with the active Boot version |
| Spring AI core | ChatModel, ChatClient, Prompt, ChatResponse, converters, advisors | Method signatures, packages, or data types change |
| Provider integration | Starters, SDKs, HTTP clients, model options | Artifacts or properties renamed; request mapping changes |
| Model/provider API | Model ID, endpoint, tool schemas, media, metadata | Requests rejected or outputs differ from before |
| Application | Prompts, DTOs, retries, security, metrics, persistence | Outputs parse differently, tools loop, or usage/latency increases |

Treat an upgrade as a contract change across layers. The goal is not merely keeping the application bootable, but ensuring the right model is selected, requests hit the right endpoint, data converts properly, and results still meet business requirements.

## 2. Inventorying the System and Building a Compatibility Matrix

Before editing dependencies, record the current versions and target versions. In multi-module applications, check both root build configuration and modules containing provider integrations.

| Component | What to record | Verification source |
| --- | --- | --- |
| JDK | Versions used for build and runtime | Build toolchain, container image |
| Spring Boot | Current plugin/BOM and dependency management | Spring Boot release notes |
| Spring Framework | Version managed by Boot | Spring Boot dependency management |
| Spring AI | Current and target BOM/release train | Spring AI compatibility matrix, release notes |
| Provider starter | Active artifact and version | Provider integration reference |
| Provider SDK/HTTP client | Actual resolved version | Dependency tree |
| Model/API | Model ID, endpoint, API version, region | Provider documentation and contract tests |
| Features | Chat, tools, structured output, streaming, media, embeddings | Existing code and tests |

Verify that the target release supports your active JDK and Spring Boot versions. If the release train does not support the current Boot version, upgrade Boot in a controlled step or pick a compatible Spring AI release. Never infer compatibility simply because Maven or Gradle resolves dependencies successfully.

Record both build plugins and transitive dependencies. Avoid letting individual modules inside one application declare different Spring AI versions. For each provider, record the endpoint, model/deployment, credential source, region, and required capabilities.

## 3. Managing Versions with the Spring AI BOM

Spring AI publishes a BOM to keep versions consistent across core and provider integrations. Using the BOM prevents core modules and provider starters from being pulled from different release trains.

### 3.1. Maven

Example BOM declaration in dependency management:

~~~xml
<properties>
    <spring-ai.version>SPRING_AI_RELEASE</spring-ai.version>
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
~~~

Replace **SPRING_AI_RELEASE** with a release verified to be compatible with your project's JDK and Spring Boot. After importing the BOM, declare starters using the exact artifact IDs of that release train and typically omit individual versions for BOM-managed artifacts.

Do not manually pin a different version for a core module or provider SDK already managed by the release train unless the migration guide explicitly requires an override. Overriding transitive dependencies can cause runtime errors even when compilation succeeds.

### 3.2. Gradle

With Gradle Kotlin DSL, you can import the BOM via `platform`:

~~~kotlin
dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
~~~

Declare `springAiVersion` in a version catalog or centralized configuration. The artifact **spring-ai-starter-model-openai** illustrates the starter naming convention in newer release lines; older lines may use different artifacts. Always verify artifact IDs in the target release's documentation.

### 3.3. Inspecting Resolved Dependencies

After changing the BOM, inspect the dependency tree:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.ai
~~~

With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

You can use `dependencyInsight` to locate which dependency pulls a specific version. Watch out for:

- Multiple versions of Spring AI core or modules in the same group.
- Provider SDKs overridden by direct dependencies.
- Two starters unexpectedly producing the same kind of auto-configuration.
- Spring Framework or Spring Boot versions forced outside the BOM.
- HTTP/JSON libraries upgraded or downgraded unintentionally.
- Test runtime and application runtime using different API versions.

Save outputs before and after upgrading for review. Never resolve conflicts by forcing every dependency to the latest version; identify which modules are BOM-managed and override only with compatibility justification.

## 4. Reading Release Notes and Migration Guides

You do not need to audit every Spring AI feature if your application uses only a subset. First, list the APIs and capabilities actually in use:

- ChatModel.call(Prompt) and/or ChatModel.stream(Prompt).
- ChatClient builder, default system prompts, advisors, and fluent request API.
- Prompt, message roles, UserMessage, AssistantMessage, and Media.
- ChatResponse, generation, metadata, finish reason, and usage.
- Model options, sampling parameters, and model selection.
- PromptTemplate, output converters, and entity conversion.
- Tool calling, @Tool, @ToolParam, and tool execution callbacks.
- Embeddings, vector stores, document readers, or RAG if used.
- Streaming, observation, tracing, and metrics.
- Provider-specific properties, HTTP clients, and retry behavior.

For each item, record the current API, replacement API if any, behavioral changes, and tests to run.

| Change category | What to look for in the migration guide |
| --- | --- |
| API removed/deprecated | Whether the old method still exists, when it is removed, and its replacement |
| Package/class moved | New import, owning module, and required dependencies |
| Signature changed | Parameter types, return types, generic types, and exceptions |
| Default changed | Default model, timeouts, options, retries, or serialization |
| Behavior changed | Tool calls, finish reasons, usage, content mapping, or streaming |
| Configuration changed | Property prefixes, field names, data types, and precedence |
| Starter changed | Artifact IDs, auto-configuration, and transitive dependencies |
| Capability changed | Model/API support for modalities, structured output, or tool calling |

Look for `@Deprecated` annotations, compiler warnings, old imports, changed constructors/builders, properties no longer bound, and test fixtures relying on old signatures. If upgrading across multiple releases, read intermediate migration notes affecting the APIs you use. Never look only for removed methods: changed defaults or mappings can cause regressions without any compile error.

## 5. Auditing Core Spring AI APIs

| API | Role | What to verify |
| --- | --- | --- |
| ChatModel | Abstraction-level chat model invocation | `call`/`stream` signatures, model options, and response metadata |
| ChatClient | Fluent API for building chat calls | Builder, default prompts, advisors, tools, and response spec |
| Prompt | Carries request messages and options | Constructors, message collections, and how options are passed |
| ChatResponse | Model result with generations and metadata | Output, usage, finish reason, and response metadata |
| Message/UserMessage | Represents messages and user content | Role, media, constructors, and serialization |
| ChatOptions | Generation options | Generic options and provider-specific options |
| ToolCallback | Bridge for tool execution | Annotations, schemas, callback providers, and tool results |
| Advisors/ChatMemory | Adds behavior around chat calls | Advisor ordering, memory API, and repository configuration |

Example high-level calls:

~~~java
ChatResponse response = chatModel.call(prompt);

String answer = chatClient.prompt()
        .user("Explain dependency injection in Spring.")
        .call()
        .content();
~~~

This is a conceptual example; verify methods, packages, and initialization for the target version. Check both API-calling code and test fixtures constructing `ChatResponse`, `Generation`, and `Message`. If the application uses `ChatModel` directly, review how `Prompt` is created and `ChatResponse` is read. If using `ChatClient`, verify builder defaults and request-level options.

### 5.1. Model Options Are Not Arbitrarily Interchangeable Across Providers

Providers may differ in parameter names, value ranges, or how they interpret temperature, top-p, token limits, stop sequences, and response formats. Never pass provider A's `ChatOptions` to model/provider B unless the integration supports that type.

Keep model-specific configuration close to the corresponding `ChatModel` bean. Prefer immutable configuration or per-request option creation; never mutate a shared options object before each request because concurrent requests can interfere with each other. Check default values because providers or Spring AI may change defaults after an upgrade.

## 6. Checking Provider Starters, Endpoints, and Auto-Configuration

Each provider integration may have its own starter artifact, configuration prefix, SDK, and capabilities. Verify:

- Current artifact ID and target release artifact ID.
- Auto-configuration classes/conditions and registered beans.
- Property names, property types, and default values.
- Model ID, endpoint/base URL, API version, and region.
- How credentials, organization/project, and deployments are passed.
- Timeouts, connection pools, retries, and HTTP client.
- Support for image/audio/video/document, structured output, and tool calling.

Some older Spring AI lines used artifacts like `spring-ai-openai-spring-boot-starter`; newer lines switched to the `spring-ai-starter-model-openai` convention. This is an example of a starter rename, not a guaranteed rule for every provider or release.

Do not infer that a starter rename means properties were renamed by the same rule. Artifact naming and configuration properties are independent contracts. Check the provider integration reference for the exact version.

After upgrading, inspect bean wiring:

- Which `ChatModel` beans are created and which bean is primary.
- Whether multiple providers create multiple beans of the same type.
- Whether `ChatClient.Builder` receives the right default model.
- Whether `@Qualifier` annotations still point to the intended beans.
- Whether Advisors, `ChatMemory`, `ToolCallbackProvider`, and vector stores initialize properly.
- Whether manual beans inadvertently cause auto-configuration to back off.
- Whether test, staging, and production profiles load the expected properties.

In multi-model applications, assign explicit bean names and inject via `@Qualifier`. Never rely on auto-configuration ordering or an unspecified default bean.

## 7. Auditing Property Binding, Profiles, and Secrets

Provider starters typically use distinct prefixes in `application.yml`. An example OpenAI configuration in a newer starter line might look like:

~~~yaml
spring:
  ai:
    openai:
      api-key: OPENAI_API_KEY_FROM_SECRET_STORE
      chat:
        options:
          model: OPENAI_CHAT_MODEL
~~~

The values above are illustrative placeholders, not live secrets or model IDs. Prefixes, property names, and option locations can change across releases or model types. Cross-check the target starter's property reference and verify with context tests.

Audit these configuration groups:

- API keys, endpoints/base URLs, and deployment/model IDs.
- Chat options such as temperature, token limits, response formats, and stop sequences.
- Embedding, image, audio, and transcription/speech options if used.
- Connection timeouts, response timeouts, proxies, and connection pools.
- Retries, backoff, rate limits, and quota handling.
- Advisors, `ChatMemory`, vector stores, and tool callbacks.
- Observability, tracing, and sensitive-content properties.

Deprecated or removed properties may be silently ignored while the application still starts using unexpected defaults. Verify the actual model and endpoint after binding.

You can group application-owned configuration with `@ConfigurationProperties` to validate internal policies:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.ai")
public record AiApplicationProperties(
        @NotBlank String defaultModel,
        @Positive int maxOutputTokens,
        @Positive int maxConcurrentRequests
) {}
~~~

This is application-defined configuration, not standard Spring AI properties. Register configuration properties with scanning or `EnableConfigurationProperties` and include a Bean Validation implementation. Validating `app.ai` does not replace checking provider starter properties; both layers must be verified.

Separate configuration by environment:

| Environment | Appropriate configuration |
| --- | --- |
| Local development | Local model or developer credentials with restricted permissions |
| Automated tests | Dedicated test secrets, small quotas, and fixed models |
| Staging | Near-production endpoint/model using test data |
| Production | Secret manager, approved endpoints, quotas, and full operational policies |

Never commit API keys into YAML, Docker images, or build files. When property names change, update manifests, Helm values, Kubernetes Secret references, and CI variables together. Never enable debug configuration in a way that leaks secrets into logs or unprotected Actuator endpoints.

## 8. Checking API-Dependent Features

### 8.1. Tool Calling and Advisors

For tool calling, verify annotations/packages, tool registration, tool names, descriptions, and parameter schemas. Verify arguments parse into the right types, tool callbacks execute the expected number of times, tool results return to the conversation with the right role/type, and the target provider/model still supports tool calling.

Tools with side effects must still be protected by authorization, idempotency, and auditing. An adapter change can alter tool schemas or execution cycles even when code still compiles.

For advisors, verify execution order, context keys/types, memory/retrieval tenant filters, and exception propagation. Ensure advisors do not inadvertently log sensitive content.

### 8.2. Structured Output and PromptTemplate

Structured output depends on schemas, provider capabilities, output converters, JSON parsers, and application validation. Verify:

- The `entity(...)` API or converter in use.
- Package and constructor of the output converter.
- How schema/format instructions are generated.
- Which JSON Schema keywords the provider supports.
- Jackson configuration, enum mapping, date/time handling, and numeric coercion.
- Whether optional, nullable, and required fields retain the same semantics.
- Whether Bean Validation and domain validation continue running after conversion.

For `PromptTemplate`, verify placeholder syntax, renderers, delimiters, and handling of missing/null variables. If templates contain JSON literals or code snippets with braces, verify the renderer does not misinterpret them as placeholders. Keep tests for quotes, backslashes, newlines, Unicode, and user-supplied content.

Do not treat `entity(MyDto.class)` returning an object as proof the object is valid. Parsing/conversion and validation are two separate stages. Test malformed JSON, missing fields, unknown enums, out-of-range values, and domain invariants.

### 8.3. Streaming and Metadata

Streaming must be tested separately from synchronous requests:

- Return type and generic type of `stream()`.
- Whether emitted items are tokens, text chunks, or `ChatResponse` deltas.
- Whether metadata arrives in chunks or only on the final event.
- Whether finish reasons are provided and mapped.
- Whether cancellation propagates to the HTTP client/provider.
- How errors after partial chunks are handled.
- Whether client disconnects cancel the subscriber.
- Whether proxies/gateways buffer responses.

If the application measures TTFT/TTFC, verify the exact event measured after upgrading. "First chunk" does not necessarily equal the first token. Measure model stream completion and HTTP/client completion separately.

For `ChatResponse` metadata, check usage, finish reason, model ID, and response ID. If a provider stops returning a field, record unavailable/unknown per the telemetry contract rather than assigning misleading defaults on dashboards.

### 8.4. Media and Other Capabilities

If using image, audio, video, or document inputs, verify MIME types, serialization, payload limits, and capabilities of the exact model/provider. Never assume a new model supports a modality simply because the Spring AI abstraction did not change. For embeddings and vector stores, verify the embedding model/version, vector dimensions, distance metrics, and compatibility with existing indexes.

## 9. Building the Post-Upgrade Test Suite

Layer tests to catch issues early without relying entirely on live providers.

| Test layer | Scope | Goal |
| --- | --- | --- |
| Dependency resolution | BOM, starters, and provider SDKs | No unintended version conflicts |
| Compile/API tests | Main source and test source | Detect changed methods, packages, or signatures |
| Unit tests | Prompt factories, options mapping, policies, converters, exception mapping | Verify application logic independently of providers |
| Configuration/context tests | Application context, profiles, and properties | Verify beans, property binding, and auto-configuration |
| Adapter contract tests | HTTP mock server or provider test endpoint | Verify paths, headers, payloads, responses, and error mapping |
| Provider smoke tests | Real model/provider or local model | Confirm real capabilities and runtime behavior |
| Regression/evaluation | Representative prompts, tools, DTOs, and media | Compare quality, finish reasons, usage, and errors |
| Load/performance tests | Equivalent before/after workload | Measure latency, concurrency, throughput, and cost |

Do not use live-model integration tests for unit-level cases. Mocks/HTTP stubs are ideal for testing mapping, timeouts, status codes, and retries; live providers are needed to verify real capabilities and API contracts.

### 9.1. Testing Configuration with Spring Boot Tests

A context test can verify beans and internal configuration are created properly:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest(properties = {
    "app.ai.default-model=test-model",
    "app.ai.max-output-tokens=800",
    "app.ai.max-concurrent-requests=4"
})
@ActiveProfiles("test")
class AiConfigurationTest {

    @Autowired
    AiApplicationProperties properties;

    @Test
    void bindsApplicationAiProperties() {
        assertThat(properties.defaultModel()).isEqualTo("test-model");
        assertThat(properties.maxOutputTokens()).isEqualTo(800);
        assertThat(properties.maxConcurrentRequests()).isEqualTo(4);
    }
}
~~~

This example tests application-defined properties. If the context requires provider beans without making network calls, use mocks/disabled auto-configuration or an appropriate test provider configuration. Never put production API keys into tests. Add tests for missing required properties and out-of-range values.

### 9.2. Testing Provider Adapters with HTTP Mocks

Use `MockWebServer`, WireMock, or a suitable HTTP test server to verify:

- URL/path and HTTP method.
- Auth headers and content types, without printing secrets in assertion output.
- Model name and model options.
- Message roles, tool schemas, and media payloads.
- Parsing of content, usage, finish reason, and response ID.
- Mapping of 400, 401, 403, 429, 5xx errors, and timeouts.
- Retry/`Retry-After` and cancellation behavior if supported by the adapter.

Mock servers keep tests deterministic and cost zero tokens. They prove only that the application sends/reads the contract defined by the test—not that the real provider still accepts the payload. Controlled smoke tests against the real endpoint remain necessary before rollout.

## 10. Provider Smoke Tests and Regression Evaluation

Provider smoke tests should use dedicated credentials, a fixed model ID, short prompts, and capped output. Verify requests are accepted and responses contain expected content and metadata. If using a local model, verify the server is running, the base URL is accurate, and the model is loaded.

The same prompt can yield different outputs after upgrading because models, API defaults, serializers, prompt rendering, or provider behavior changed. Compare:

- Valid response rate and conversion failure rate.
- Finish reasons such as stop, length, refusal/content filter, or tool call.
- Structured output schema validation pass rate.
- Tool selection accuracy, argument validity, and invocation counts.
- TTFT, total completion latency, and end-to-end HTTP latency.
- Input/output token usage and estimated cost.
- Rate limits, timeouts, retries, and provider error rates.
- Results across representative languages, modalities, and task groups.

Use a fixed prompt set with evaluation criteria rather than expecting character-for-character identical output. Run multiple trials for high-variance tasks and evaluate against schemas, rubrics, reference sources, and business rules. Keep development data separate from holdout sets when using results for rollout decisions.

Real-provider tests need bounded quotas and budgets. When secrets are absent, report tests as skipped/unconfigured; never report the whole integration suite as passing.

## 11. Phased Rollout and Rollback

A practical upgrade sequence:

1. **Inventory:** record active JDK, Spring Boot, Spring AI BOM, starters, model IDs, properties, and APIs.
2. **Compatibility check:** verify the target release supports required JDK/Boot versions and provider integrations.
3. **Migration review:** list breaking changes, deprecations, property renames, starter renames, and default changes.
4. **Dependency update:** update the BOM in one place and remove unnecessary version overrides.
5. **API migration:** update imports, signatures, constructors, options, and tool/structured output integrations.
6. **Configuration migration:** update properties per documentation and verify profiles and secret mappings.
7. **Verification:** run compile, unit, context, adapter contract, integration, and regression tests.
8. **Comparison:** compare latency, usage, quality, finish reasons, and error rates.
9. **Canary rollout:** deploy to a slice of traffic or limited environment and watch dashboards and logs.
10. **Expand or rollback:** expand once criteria are met; revert to the previous artifact/config if severe regressions occur.

Keep a record of the commit, BOM version, provider model, and config version for every deployment to pinpoint changes causing incidents.

### 11.1. Preparing for Rollback

Rollback is not merely reverting a dependency version. Examine:

- Whether artifacts and configs of the prior application version remain available.
- Whether new properties are still understood by the old version.
- Whether DTOs/schemas or persisted data changed formats.
- Whether prompt/template versions were recorded for reprocessing.
- Whether model IDs or provider endpoints changed.
- Whether already-executed tool side effects require compensation.
- Whether metric/log formats remain compatible with existing dashboards.
- Whether cache keys include model/config versions to prevent serving incompatible results.

For storage schema changes, use planned migrations and ensure old and new versions cannot corrupt each other's data during rollout. Never roll back blindly if side effects or incompatible data changes already occurred; check state and domain-level compensation mechanisms.

### 11.2. Post-Release Monitoring

Compare against the pre-release baseline:

- Request success and error rates by provider/model.
- p50/p95/p99 latency and time to first token.
- Input/output tokens and estimated costs.
- Structured output parse/validation success rates.
- Tool call failures, moderation blocks/reviews, and context overflows.
- Rubric-based answer quality and human-review escalation rates.
- Property binding errors, timeouts, rate limits, or connection pool issues.

Define rollback/canary-stop thresholds before deploying. If quality drops even when latency improves, never automatically treat the upgrade as successful; base decisions on SLAs and business requirements.

## 12. Diagnosing Common Post-Upgrade Failures

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Class/method not found at compile time | Package or API changed, missing module dependency | Read migration guide and check artifact containing the API |
| Application missing `ChatModel` bean | Wrong starter artifact, unmet auto-config condition, or missing property | Inspect dependency tree, condition report, and provider config |
| Default model differs from before | Default model or property precedence changed | Configure model explicitly and inspect outbound requests |
| Provider returns 400 | Payload, endpoint, API version, or options mapping changed | Compare request contract using mocks/redacted traces |
| Structured output parse errors spike | Converter/schema/serializer or model behavior changed | Inspect responses safely, finish reasons, and validation metrics |
| Tools not called or called incorrectly | Tool schema/annotation/callback mapping changed | Check tool definitions and integration contracts |
| Old properties ignored | Property prefix/name or type binding changed | Migrate properties per target release reference and write context tests |
| Latency or cost increases | Model/default options, retries, token usage, or HTTP client changed | Compare model/options/usage and per-attempt metrics before/after |
| Streaming does not terminate as expected | Publisher semantics, metadata, or cancellation changed | Test complete/error/cancel and check clients/proxies |
| Runtime dependency conflicts | Mixed BOMs or overridden SDKs | Use a single release train and inspect the dependency tree |

## 13. Spring AI Upgrade Checklist

- [ ] Recorded current JDK, Spring Boot, Spring AI, and provider starters.
- [ ] Confirmed target version compatibility via release notes/migration guide.
- [ ] Managed the Spring AI BOM centrally without mixing release trains.
- [ ] Verified dependency tree has no unintended version conflicts.
- [ ] Verified starter artifacts and auto-configuration.
- [ ] Audited `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse` APIs.
- [ ] Regression-tested tool calling, advisors, and structured output.
- [ ] Verified `PromptTemplate`, converters, and DTO validation still pass.
- [ ] Verified provider properties, model IDs, endpoints, regions, and API versions.
- [ ] Confirmed secrets remain server-side injected and absent from logs.
- [ ] Verified timeout, retry, rate-limit, and cancellation behavior.
- [ ] Compared usage, finish reasons, latency, and cost before/after.
- [ ] Executed unit, context, adapter contract, and integration tests.
- [ ] Established canary rollout, stop criteria, and a rollback plan.
- [ ] Accounted for schemas, caches, and tool side effects in rollback planning.

## 14. Self-Check

1. Why must you check the JDK, Spring Boot, and Spring AI matrix before upgrading?
2. Which dependency problems does the Spring AI BOM prevent?
3. Why can starter names and configuration properties change independently?
4. Which core APIs should be audited after an upgrade?
5. Why should `ChatOptions` from different providers not be swapped arbitrarily?
6. How do you detect when an old property is no longer being bound?
7. Why are context tests, adapter contract tests, and provider smoke tests all necessary?
8. Which metrics help detect regressions in quality, latency, and cost?
9. Why are canary rollouts, baseline monitoring, and rollback preparation necessary?

Upgrading Spring AI safely requires aligning the Java/Spring Boot foundation, BOM, core modules, provider starters, and configuration. Read the migration guide for the exact release, verify bean wiring and request/response mappings, run layered tests, and deploy under controlled rollout. A clean compile is only one gate; operational compatibility and model quality must be verified independently.
