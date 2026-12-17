# OpenAPI-Generated Clients and Controlling Generated Code Customization

When integrating an HTTP service with dozens of endpoints and DTOs, writing every URL, query parameter, JSON model, and invocation method by hand easily introduces drift against the contract. An **OpenAPI** document can serve as input to **generate an HTTP client**: API classes, DTOs, serialization, parameter binding, and part of authentication/error handling. However, generated code does not automatically guarantee the client operates reliably in production.

The decisive factor is **generated code governance**. If you edit generator-produced files directly, regenerating overwrites your edits. If generated model types leak into business logic, every partner schema change triggers system-wide refactoring. If the generator version changes without control, the exact same OpenAPI spec can produce different Java APIs and dependencies.

This lesson belongs to the **Contracts and Data** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. We will generate a Java client from OpenAPI, pin the generator version and configuration, isolate generated code behind an adapter, customize at the right layer, and integrate timeouts, TLS, authentication, retries, error handling, observability, and contract testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the relationship among an OpenAPI document, generator, generated APIs/DTOs, and HTTP runtime.
2. Select a Java generator library matching JDK HttpClient, Spring RestClient, or WebClient.
3. Author OpenAPI contracts with clear schemas, operationIds, status codes, and security semantics.
4. Pin generator, input spec, configuration, and templates for controlled regeneration.
5. Configure OpenAPI Generator via CLI or Gradle and keep generated code separate from handwritten sources.
6. Distinguish generator config, OpenAPI spec edits, custom templates, vendor extensions, and wrappers/decorators.
7. Prevent generated DTOs and exceptions from leaking into domain/application contracts.
8. Wire generated HTTP clients with TLS, proxies, secrets, deadlines, retry budgets, and observability.
9. Design CI checks for generation drift, compilation, schema evolution, and HTTP behavior.
10. Recognize cases where code generation should be avoided or supplemented with custom adapters.

## 2. OpenAPI and Code Generation Solve Two Different Problems

The **OpenAPI Specification (OAS)** describes an HTTP interface: paths, methods, parameters, requests/responses, data schemas, status codes, security schemes, and metadata. **OpenAPI Generator** transforms that description into code for a specific language and template set.

~~~text
             Partner OpenAPI contract
                partner-api.yaml
                        |
                        v
            Validate / lint / review
                        |
                        v
        Generator version + config + templates
                        |
                        v
              Generated Java client
              +------------------+
              | InventoryApi     |
              | InventoryDto     |
              | ApiClient        |
              | Transport config |
              +------------------+
                        |
                        v
             Handwritten adapter/mapper
                        |
                        v
              Domain / application port
                        |
                        v
                  Business logic
~~~

A generated client **can** handle:

- Building request URIs and encoding path/query parameters.
- Setting methods, `Content-Type`, `Accept`, and header/cookie parameters.
- Serializing requests and deserializing responses per generated schemas.
- Creating model classes, enums, and partial validation annotations.
- Exposing authentication hooks or helpers per chosen library.
- Representing some HTTP errors using runtime exceptions or response wrappers.

Things you **must not infer** simply because generated code compiles:

- Whether the OpenAPI document accurately matches real server behavior.
- Whether overall timeouts, pooling, TLS, proxies, and cancellation are configured.
- Whether retries are safe regarding idempotency and remaining deadlines.
- Whether response bodies are buffered into RAM or connections are properly released.
- Whether generated code models business semantics, nullability, or unknown enums properly.
- Whether credential refresh, secret rotation, tracing, and rate limiting actually work.

**Principle:** generators reduce boilerplate at the **technical interface**; handwritten adapters are responsible for protecting the **business contract**.

## 3. Four Artifacts That Must Be Managed Together

Generated output can be viewed as a function of its inputs:

\[
GeneratedCode = G(Spec,\ GeneratorVersion,\ Config,\ Templates,\ Toolchain)
\]

| Artifact | Example | Risk if uncontrolled |
| --- | --- | --- |
| OpenAPI spec | `partner-inventory.yaml` | Unknown which contract version produced the code |
| Generator binary/plugin | Pinned OpenAPI Generator 7.x | Silent updates alter APIs or dependencies |
| Generator config | `library`, packages, enum policy, nullable options | Developers and CI generate different outputs |
| Templates and extensions | Custom Mustache, vendor extensions | Hard-to-regenerate patches that break on upgrades |
| Toolchain and build dependencies | JDK, Gradle/Maven, Jackson/Spring | Generated code compiles locally yet fails in CI |

Never treat generated output as an independent "source of truth". The **source of truth** must be the verified spec and versioned generation configuration. You may choose whether or not to commit generated code, yet both approaches require regeneration procedures and drift checks.

## 4. Running Example: Partner Inventory API

Suppose the application needs to read indicative inventory counts from a partner. The illustrative contract uses OAS 3.0.3:

~~~yaml
openapi: 3.0.3
info:
  title: Partner Inventory API
  version: 1.0.0
servers:
  - url: https://inventory.partner.example
paths:
  /v1/inventory/{sku}:
    get:
      tags:
        - Inventory
      operationId: getInventoryBySku
      summary: Read an inventory snapshot
      parameters:
        - name: sku
          in: path
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 64
      responses:
        '200':
          description: Inventory snapshot
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/InventoryResponse'
        '404':
          description: SKU not found
        '429':
          description: Rate limited
          headers:
            Retry-After:
              description: Retry delay or HTTP date
              schema:
                type: string
        '503':
          description: Upstream temporarily unavailable
      security:
        - partnerBearer: []
components:
  securitySchemes:
    partnerBearer:
      type: http
      scheme: bearer
  schemas:
    InventoryResponse:
      type: object
      required:
        - sku
        - state
        - available_units
        - observed_at
      properties:
        sku:
          type: string
        state:
          type: string
          enum:
            - IN_STOCK
            - OUT_OF_STOCK
            - BACKORDER
        available_units:
          type: integer
          format: int32
          minimum: 0
        observed_at:
          type: string
          format: date-time
~~~

Sample JSON response:

~~~json
{
  "sku": "SKU-817",
  "state": "IN_STOCK",
  "available_units": 12,
  "observed_at": "2026-12-11T08:00:00Z"
}
~~~

In this example, the spec describes only a **read API**. It defines no ordering or inventory-reservation commitment. Never use quantities from this response to confirm mutations automatically unless the business contract permits it.

### Important declarations in the spec

| Declaration | Impact |
| --- | --- |
| `operationId: getInventoryBySku` | Usually determines the generated method name |
| `tags: [Inventory]` | Usually determines API class grouping |
| `required: true` on path | Required parameter on calls |
| `required` in schema | Mandatory fields of the representation |
| `enum` | Generates an enum/model with known values |
| `format: date-time` | Hints temporal type and codec |
| `securitySchemes` | Declares authentication type; does not provide tokens automatically |
| `responses` by status | Documents/generates status handling per generator |

Actual method names, constructors, return types, and exceptions **depend on library, generator version, and config**. Always inspect generated output rather than assuming all Java clients expose identical APIs.

## 5. Choosing Generator Library and Transport Before Generating

OpenAPI Generator is a popular option, though not the only one. Any tool meeting your OAS version, HTTP transport, data types, and reproducibility requirements can work—always pin its version and test the output.

For OpenAPI Generator's `java` generator, common `library` choices include:

| Library | Primary HTTP runtime | When appropriate | Things to verify |
| --- | --- | --- | --- |
| `restclient` | Spring `RestClient` | Modern synchronous Spring applications | Spring Framework/Jackson compatibility, request factory, timeouts |
| `webclient` | Spring `WebClient` | Reactor pipelines and backpressure | Reactive vs. blocking methods, connector, `DataBuffer` release |
| `native` | `java.net.http.HttpClient` | Java 11+ apps minimizing HTTP framework deps | `BodyHandlers`, TLS context, pooling, and cancellation |
| `apache-httpclient` | Apache HttpClient 5 | Need Apache transport, routing/proxy/pooling | Apache version, TLS strategy, cleanup |
| `okhttp-gson` | OkHttp and Gson | Projects standardized on OkHttp | Object model, interceptors, TLS, and streaming |
| `feign` / `feign-hc5` | OpenFeign | Projects using Feign declarative HTTP | Encoder/decoder, retryer, client engine |

These library names are **configuration values**, not interchangeable APIs. A client generated with `restclient` cannot switch to `webclient` simply by swapping a runtime bean; output must be regenerated and tested.

### Questions to answer before choosing

1. Does the project use Java 11, 17, or newer? Spring Boot 3 or 4?
2. Is the system synchronous or end-to-end reactive?
3. Do you want Jackson, Gson, or JSON-B, and which version aligns?
4. Do you need file/multipart streaming, HTTP/2, SSE, or unusual pagination?
5. Do you need mTLS, corporate proxies, token refresh, or OAuth client credentials?
6. Does the error model map 4xx/5xx accurately per contract?
7. Will the generated SDK run in one app or be published to multiple consumers?

**Never pick a library simply because it sounds "newest".** Choose the runtime matching your architecture and real dependencies, then lock a generator version that compiles and passes tests cleanly.

## 6. Pin the Generator Version; Never Float on `latest`

Examples below use **OpenAPI Generator 7.28.0** as an illustrative version. That does not mean every project must use this exact version; confirm your organization's approved release and pin a specific version number.

~~~text
Tool version: 7.28.0
Input spec: specs/partner-inventory.yaml
Generation config: config/openapi-partner.yaml
Custom templates: config/openapi-templates/ (if any)
Output directory: build/generated/openapi/partner
Java runtime: exact version supported in CI and production
~~~

Changing generator versions can alter:

- Data types (`OffsetDateTime`, `LocalDate`, `JsonNullable`…).
- `javax`/`jakarta` package imports and annotation versions.
- Constructors, accessors, setters, return types, or exceptions.
- Default behavior for `nullable`, `additionalProperties`, and `oneOf`/`allOf`.
- Transitive dependencies (Spring, Jackson, validation, JSON libraries).
- Supporting files and template-generated build scripts.
- Unknown-enum, date-serialization, or response-handling behavior.

Therefore, **upgrading a generator is a code change requiring review**, not an automatic "refresh everything" pipeline step.

## 7. Config File: A Single Place Recording Codegen Decisions

Example `config/openapi-partner.yaml` for Spring `RestClient`:

~~~yaml
library: restclient
apiPackage: example.integration.partner.generated.api
modelPackage: example.integration.partner.generated.model
invokerPackage: example.integration.partner.generated.invoker
dateLibrary: java8
hideGenerationTimestamp: true
useJakartaEe: true
enumUnknownDefaultCase: true
disallowAdditionalPropertiesIfNotPresent: false
~~~

Explanation:

| Option | Meaning |
| --- | --- |
| `library` | Selects HTTP client/runtime templates |
| `apiPackage` | Package for generated API classes |
| `modelPackage` | Package for generated DTOs/models |
| `invokerPackage` | Package for HTTP invocation/client infrastructure |
| `dateLibrary: java8` | Selects `java.time` date-time types where supported |
| `hideGenerationTimestamp` | Omits generation timestamps to reduce noisy diffs |
| `useJakartaEe` | Selects `jakarta.*` namespace for Jakarta-based stacks |
| `enumUnknownDefaultCase` | Adds fallback constant for decoding unknown enums |
| `disallowAdditionalPropertiesIfNotPresent` | Controls how the generator handles omitted `additionalProperties` |

**Not every option applies to every generator, library, or version.** Before relying on options, run:

~~~bash
openapi-generator-cli config-help -g java
~~~

or consult the [Java generator documentation](https://openapi-generator.tech/docs/generators/java/). If an option is unsupported or changes semantics in your pinned version, adjust the config and test generated code before merging.

### Understand two potentially dangerous options carefully

**Unknown enums:** `enumUnknownDefaultCase=true` lets older clients **deserialize** new enum values. It does not mean an unknown value may become `IN_STOCK`. The adapter must map unknown states to a contract error or a domain-permitted `UNKNOWN` state per business policy.

**Additional properties:** `disallowAdditionalPropertiesIfNotPresent=false` aligns generator behavior more closely with OAS/JSON Schema semantics when schemas omit explicit `additionalProperties`. If security requires rejecting unknown fields, specify it in the schema and test the deserializer rather than relying on defaults that may shift across versions.

## 8. Running the CLI to Generate a Java Client

Once OpenAPI Generator CLI is installed and pinned:

~~~bash
openapi-generator-cli validate \
  -i specs/partner-inventory.yaml

openapi-generator-cli generate \
  -g java \
  -i specs/partner-inventory.yaml \
  -c config/openapi-partner.yaml \
  -o build/generated/openapi/partner
~~~

`validate` checks syntax and certain OpenAPI rules. It **does not prove** the real server returns compliant data, all examples are valid, or the client supports every feature.

After generation, inspect:

- API classes/methods by `tags` and `operationId`.
- DTO types, required/nullable handling, enums, and unknown fallbacks.
- Generated `ApiClient`, authentication hooks, and exception classes.
- HTTP runtime and dependencies required by the generator.
- Generated tests/examples/README/supporting files you do not want to commit.
- Compilation against your exact chosen JDK, Spring, and Jackson versions.

**Note:** the executable is `openapi-generator-cli` when using that CLI launcher. Some installations expose `openapi-generator` or invoke the JAR directly. Document the command matching **one pinned installation method** in team docs rather than relying on uncontrolled global commands.

## 9. Integrating Code Generation with Gradle

A Gradle plugin makes generation a repeatable build step. Illustrative **Gradle Groovy DSL**:

~~~groovy
plugins {
    id 'java'
    id 'org.openapi.generator' version '7.28.0'
}

openApiGenerate {
    generatorName.set('java')
    inputSpec.set(file('specs/partner-inventory.yaml').absolutePath)
    outputDir.set(layout.buildDirectory.dir(
            'generated/openapi/partner').get().asFile.absolutePath)

    apiPackage.set('example.integration.partner.generated.api')
    modelPackage.set('example.integration.partner.generated.model')
    invokerPackage.set('example.integration.partner.generated.invoker')

    configOptions.set([
        library: 'restclient',
        dateLibrary: 'java8',
        hideGenerationTimestamp: 'true',
        useJakartaEe: 'true',
        enumUnknownDefaultCase: 'true',
        disallowAdditionalPropertiesIfNotPresent: 'false'
    ])
}

sourceSets {
    main {
        java {
            srcDir(layout.buildDirectory.dir(
                    'generated/openapi/partner/src/main/java'))
        }
    }
}

tasks.named('compileJava') {
    dependsOn(tasks.named('openApiGenerate'))
}
~~~

This is an illustrative **build design**, not an executed build configuration in this lesson. Verify `sourceFolder`, Java toolchains, runtime dependencies, and OpenAPI plugin DSL against your specific plugin version, Gradle version, and actual output layout. Never skip CI compile and test gates.

### Why not generate directly into `src/main/java`?

When generated output mixes with handwritten code:

- Ownership of generated files becomes unclear.
- Regenerating overwrites manual edits.
- New developers are tempted to "quick-fix" generated code and lose changes on the next build.
- Build caching and cleanups become error-prone.

Generate under `build/generated/...` by default, or in a dedicated source tree reserved strictly for generated code. Even if you commit generated outputs, keep strict directory boundaries and forbid **direct manual edits**.

## 10. CLI, Gradle, and Maven Use Slightly Different Option Names

OpenAPI Generator separates:

- **Generator config options:** `library`, `dateLibrary`, `enumUnknownDefaultCase`…
- **Global properties:** selecting subsets of APIs, models, or supporting files to generate.
- **Additional properties:** template parameters; several config options also pass through here.
- **Tool-specific options:** `inputSpec`, `outputDir`, `configFile`, `skipValidateSpec`, `templateDir`…

For instance, CLI uses `-c` or `--additional-properties`; Gradle uses `configOptions`; Maven uses `<configOptions>` in XML. **Never copy Gradle syntax verbatim into CLI commands.**

### Maven plugin — reference skeleton

~~~xml
<plugin>
  <groupId>org.openapitools</groupId>
  <artifactId>openapi-generator-maven-plugin</artifactId>
  <version>7.28.0</version>
  <executions>
    <execution>
      <id>generate-partner-client</id>
      <phase>generate-sources</phase>
      <goals>
        <goal>generate</goal>
      </goals>
      <configuration>
        <inputSpec>specs/partner-inventory.yaml</inputSpec>
        <generatorName>java</generatorName>
        <output>target/generated-sources/partner</output>
        <apiPackage>example.integration.partner.generated.api</apiPackage>
        <modelPackage>example.integration.partner.generated.model</modelPackage>
        <invokerPackage>example.integration.partner.generated.invoker</invokerPackage>
        <configOptions>
          <library>restclient</library>
          <dateLibrary>java8</dateLibrary>
          <useJakartaEe>true</useJakartaEe>
          <hideGenerationTimestamp>true</hideGenerationTimestamp>
        </configOptions>
      </configuration>
    </execution>
  </executions>
</plugin>
~~~

The Maven plugin typically registers the generated source directory in the build, yet still verify the output path and runtime libraries declared in your POM. This is an alternative to Gradle, not a requirement to run both build tools.

## 11. Generated Code Is Read-Only by Process

Enforce this rule:

> **Never edit generated files directly to fix production logic.** Contract fixes belong in the spec; global generator tweaks belong in config/templates; application behavior belongs in handwritten adapters/decorators.

~~~text
specs/
  partner-inventory.yaml          # Input controlled by integration team
config/
  openapi-partner.yaml           # Generator decisions
  openapi-templates/             # Only when template overrides are needed
src/main/java/
  example/integration/partner/
    InventoryGatewayAdapter.java # Handwritten
    InventoryMapper.java         # Handwritten
src/test/
  ...                            # Contract + integration tests
build/generated/openapi/partner/
  src/main/java/...              # Generated; no manual edits
~~~

### What if the generator itself has a bug?

Escalate in order of safety:

1. Verify the spec is valid and avoids unsupported features.
2. Look for official config/options instead of editing output.
3. Isolate workarounds inside adapters or tested custom serializers.
4. Apply minimal template overrides only if all prior steps fall short.
5. For broad systemic bugs, contribute an upstream fix or use a custom generator.

If you temporarily edit a generated file while investigating an incident, treat it strictly as a **temporary experiment**; convert it into a reproducible input, template, or adapter change before merging.

## 12. Controlling Generated Code Scope

A large spec may define dozens of APIs while your application needs only a subset. You can:

- Split contracts by bounded context or per SDK.
- Select APIs/models via global properties where supported.
- Disable unneeded docs, tests, or supporting files via config.
- Isolate generated packages/modules per partner or API version.

CLI example generating only APIs:

~~~bash
openapi-generator-cli generate \
  -g java \
  -i specs/partner-inventory.yaml \
  -c config/openapi-partner.yaml \
  -o build/generated/openapi/partner \
  --global-property apis
~~~

**Warning:** selective generation can omit dependent DTOs, `ApiClient`, or supporting files required for compilation. When selecting an API subset, include dependent models and supporting code as needed. Never treat selective generation as a security boundary: omitting generated methods does not substitute for server-side access control.

### Generator ignore file

OpenAPI Generator supports `.openapi-generator-ignore` inside the output directory. Example:

~~~gitignore
# Skip unmanaged supporting files in output:
README.md
docs/**
pom.xml
build.gradle
~~~

Ignoring prevents the generator from **writing or overwriting** listed files; it is not a safe way to add handwritten business logic inside generated files. Avoid ignoring a generated API class just to edit it manually—future spec updates will drift silently.

## 13. Five Levels of Customization — Prefer Low-Risk Solutions

When generated code falls short, **do not jump straight to editing templates**. Follow this priority order:

| Level | Where to change | Example | Risk |
| --- | --- | --- | --- |
| 1 | **Edit OpenAPI spec** | `operationId`, required schema, response codes | Low if accurately reflecting server contract |
| 2 | **Generator config** | `library`, packages, `dateLibrary`, enum policy | Low/medium; depends on generator version |
| 3 | **Wrappers, mappers, decorators** | Timeouts, rate limits, domain conversion, auth | Low when using only public generated APIs |
| 4 | **Vendor extensions / custom templates** | Generated annotations, standard headers, custom methods | Medium/high; couples to generator internals |
| 5 | **Custom generator / fork** | Altering global type-mapping logic | High; costly maintenance on upstream upgrades |

### Classifying common customization requests

- "Method names are too long": refine `operationId` if the contract allows, or expose cleaner names in a wrapper.
- "Generated DTO uses the wrong date type": check schema `format` and `dateLibrary` first.
- "Need a fresh auth token before each call": wire a token provider/interceptor outside generated code.
- "Need retries with jitter": place in transport/decorators per policy rather than patching every generated method.
- "Need an annotation on every generated model": check built-in generator options/additional properties before writing templates.
- "Need partner-specific error translation": write an adapter error translator.

**Customization rule:** the closer your change sits to internal generator templates, the harder version upgrades become. Business logic and resilience policies belong outside generated code where they can be tested independently.

## 14. Custom Templates: Only When Official Options Are Insufficient

OpenAPI Generator uses templates (commonly Mustache) to emit APIs, models, and supporting files. Specify a template override directory via CLI:

~~~bash
openapi-generator-cli generate \
  -g java \
  -i specs/partner-inventory.yaml \
  -c config/openapi-partner.yaml \
  -t config/openapi-templates \
  -o build/generated/openapi/partner
~~~

Depending on the build tool, Maven uses `templateDirectory` and Gradle uses `templateDir`. Template filenames and context variables differ across libraries and versions. **Never assume** a template from `okhttp-gson` drops cleanly into `restclient`.

### Safe template override workflow

1. Pin the generator version and exact `library`.
2. Extract the original template from **that exact version**.
3. Copy **only** the file(s) needing edits into `templateDir`.
4. Make the smallest change possible and add comments explaining why it was overridden.
5. Generate into a clean directory and inspect the diff.
6. Compile and run contract tests, covering 4xx/5xx, encoding, nullability, and auth.
7. When upgrading the generator, diff your overridden template against the new upstream template.
8. Remove the override whenever the generator introduces an official option solving the need.

~~~text
Generator 7.28.0 built-in templates
               |
               +--- api.mustache (built-in)
               |
               +--- model.mustache (built-in)
                           ^
                           |
                 Custom override (only if needed)
            config/openapi-templates/model.mustache
                           |
                           v
                      Generated code
~~~

This diagram illustrates the override mechanism only. Exact template filenames and paths depend on the library; consult [templating documentation](https://openapi-generator.tech/docs/templating/).

### User-defined templates vs. overriding built-in templates

OpenAPI Generator also supports adding custom supporting files or templates via external config and `files`. Distinguish clearly:

- **Override:** replaces how a built-in file/class is generated.
- **Additional file:** generates extra READMEs, metadata, or helper classes.
- **Custom generator:** alters generator logic, template variables, or broader output layout.

Never confuse `files` in config with `.openapi-generator-ignore`: one declares extra/overridden outputs, while the other restricts which files the generator may write.

## 15. Vendor Extensions, Type Mappings, and Model Naming

OpenAPI permits extension fields prefixed with `x-`. Specific generators/libraries recognize certain extensions to tailor output.

~~~yaml
paths:
  /v1/inventory/{sku}:
    get:
      x-internal-owner: integration-team
      tags:
        - Inventory
      operationId: getInventoryBySku
~~~

Here, `x-internal-owner` is **team-defined metadata** and does not guarantee any built-in Java generator behavior. It takes effect only when a template or custom tooling reads it.

Key type/name customization mechanisms:

| Mechanism | Purpose | Caveats |
| --- | --- | --- |
| `typeMappings` | Maps schema types to language types | Often requires matching `importMappings` and serializers |
| `importMappings` | Specifies imports for mapped generated types | Does not automatically change JSON codecs |
| `schemaMappings` | Maps schemas to external types where supported | Inspect every reference site |
| `modelNameMappings` | Controlled model renaming | Affects generated APIs and compilation |
| `nameMappings` | Renames awkward/keyword-colliding identifiers | Semantics and support vary by generator/version |
| `x-...` extensions | Custom metadata for templates | Not portable across tools |

Mapping "string date-time → `Instant`" sounds simple yet breaks compatibility if Jackson's runtime configuration does not serialize/deserialize `Instant` per the server's contract. **Type overrides must always be paired with codec tests.**

### Never use vendor extensions to hide a wrong contract

If the server actually returns a string while the spec states a number, fix the **spec** and coordinate with the provider; never add template hacks to coerce types silently without validation. Vendor extensions serve code generation needs, not compensating for inaccurate contracts.

## 16. Isolating Generated DTOs with an Adapter/Anti-Corruption Layer

Place generated models in a dedicated package, such as:

~~~text
example.integration.partner.generated.api.InventoryApi
example.integration.partner.generated.model.InventoryResponse
example.integration.partner.generated.invoker.ApiClient
~~~

These classes **must not** appear in signatures of domain services, application ports, JPA entities, or public API DTOs.

~~~text
                  Application use case
                          |
                          v
                 InventoryGateway (port)
                          |
                          v
                  InventoryHttpAdapter
                    /             \
                   /               \
                  v                 v
           Generated InventoryApi  Generated response DTO
                  |                 |
                  v                 v
               HTTP call          Mapper
                                    |
                                    v
                               StockSnapshot
                                (domain)
~~~

### Domain model and port have zero generator dependencies

~~~java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public record StockSnapshot(
        String sku,
        int availableUnits,
        Instant observedAt) {
    public StockSnapshot {
        Objects.requireNonNull(sku);
        Objects.requireNonNull(observedAt);
        if (sku.isBlank() || availableUnits < 0) {
            throw new IllegalArgumentException("Invalid StockSnapshot");
        }
    }
}
~~~

~~~java
package example.application.port;

import example.domain.StockSnapshot;

public interface InventoryGateway {
    StockSnapshot load(String sku);
}
~~~

### Mapper verifies semantics before returning domain values

~~~java
package example.integration.partner;

import example.domain.StockSnapshot;
import example.integration.partner.generated.model.InventoryResponse;
import java.time.OffsetDateTime;

public final class InventoryMapper {

    public StockSnapshot toDomain(
            InventoryResponse dto, String requestedSku) {

        if (dto == null || dto.getSku() == null
                || !requestedSku.equals(dto.getSku())) {
            throw new PartnerContractException(
                    "Body SKU does not match request");
        }
        if (dto.getAvailableUnits() == null
                || dto.getAvailableUnits() < 0) {
            throw new PartnerContractException(
                    "available_units missing or negative");
        }

        // Match actual enum/accessor type from generated sources.
        Object rawState = dto.getState();
        if (rawState == null) {
            throw new PartnerContractException("state missing");
        }
        String state = rawState.toString();
        switch (state) {
            case "IN_STOCK", "OUT_OF_STOCK", "BACKORDER" -> {
                // Approved v1 contract states.
            }
            default -> throw new PartnerContractException(
                    "Unsupported partner state");
        }

        OffsetDateTime observedAt = dto.getObservedAt();
        if (observedAt == null) {
            throw new PartnerContractException("observed_at missing");
        }
        return new StockSnapshot(
                requestedSku,
                dto.getAvailableUnits(),
                observedAt.toInstant());
    }
}
~~~

This snippet illustrates generated models using `dateLibrary: java8` and getter conventions. **Verify the exact generated `InventoryResponse` types**: some versions emit `Instant` or different enum types. The mapper accepts only the three known states; any other value—including `unknown_default_open_api` fallback—is rejected. If the domain needs to represent stock status, translate these three values into a dedicated domain enum; this simplified example returns only the quantity snapshot.

`PartnerContractException` is an internal adapter-defined exception:

~~~java
package example.integration.partner;

public final class PartnerContractException extends RuntimeException {
    public PartnerContractException(String message) {
        super(message);
    }
}
~~~

### Adapter exposes only domain types

~~~java
package example.integration.partner;

import example.application.port.InventoryGateway;
import example.domain.StockSnapshot;
import example.integration.partner.generated.api.InventoryApi;
import example.integration.partner.generated.model.InventoryResponse;

public final class InventoryHttpAdapter implements InventoryGateway {
    private final InventoryApi generatedApi;
    private final InventoryMapper mapper;

    public InventoryHttpAdapter(
            InventoryApi generatedApi, InventoryMapper mapper) {
        this.generatedApi = generatedApi;
        this.mapper = mapper;
    }

    @Override
    public StockSnapshot load(String sku) {
        // Method signature verified against generated sources.
        InventoryResponse wire = generatedApi.getInventoryBySku(sku);
        return mapper.toDomain(wire, sku);
    }
}
~~~

`getInventoryBySku` is the expected name from the example `operationId`, yet overloads, return types, checked exceptions, and `ApiClient` constructors vary by library, version, and config. In real code, instantiate `InventoryApi` using the constructors or dependency injection **actually produced by generation**; never edit generated classes to force a desired constructor.

### Why is mapping still necessary when generated models already carry validation?

Validation annotations cover only partial schema checks and are not automatically executed by the runtime for responses. For example:

- The server returns a different SKU than requested.
- An unknown enum deserializes into a fallback constant.
- `available_units` is non-negative, yet the timestamp is too stale to trust.
- Request security scope/tenant differs from the response.
- The domain uses `AVAILABLE`/`UNAVAILABLE` rather than partner enum names.

These are semantic business rules. Enforce them at the boundary before data enters the domain.

## 17. Controlling Authentication, TLS, and Proxies at Runtime

OpenAPI specs can declare Bearer, OAuth2, or API key schemes. Generators may emit helpers to attach `Authorization`/headers, yet **never solve secret lifecycles**.

A production client requires:

- Token providers handling expiration, refresh, and synchronized refresh where needed.
- Zero hardcoded tokens or API keys in generated sources or committed configs.
- No logging of `Authorization` headers or client certificate private keys.
- Per-dependency base URL allowlists, TLS truststores, and mTLS identities.
- HTTP/HTTPS proxies configured at transport, never hardcoded in OpenAPI specs.
- TLS hostname verification and certificate chain validation enabled.
- When using Spring Boot SSL bundles, wiring the bundle straight into the generated client's transport.
- Per-environment secret injection, URLs, proxies, and CAs without editing generated files.

~~~text
                      Application config
                          |       |
                       Secret   TLS/proxy
                          |       |
                          v       v
                      ApiClient / HTTP transport
                                  |
                                  v
                             Generated API
                                  |
                                  v
                             Remote service
~~~

**Security warning:** some generator variants have options generating **hooks that disable certificate verification** (e.g., certain Jersey/OkHttp libraries). Where supported, set `generateInsecureTlsHook=false` to omit that hook. Never assume that option exists across all libraries; in any runtime, never invoke trust-all or disable hostname verification to work around TLS errors.

### Base URLs and redirects

Never let user input directly control the generated client's base URL. If the client follows redirects, enforce credential-forwarding policies across hosts. An OpenAPI `servers` entry is endpoint documentation, never a substitute for SSRF, egress, DNS/TLS, or tenant isolation policies.

## 18. Timeouts, Retries, and Circuit Breakers Belong in Application Policy

Generated methods know GET vs. POST, yet cannot infer whether an operation is safe to retry or how much caller deadline remains.

A sound operational policy covers:

1. **Connect timeout:** bounds TCP/TLS setup at the HTTP transport.
2. **Response timeout:** bounds waiting for headers/body per library.
3. **Total deadline:** bounds end-to-end execution including retries and fallbacks.
4. **Retries:** only for permitted errors and operations, with exponential backoff, jitter, and attempt caps.
5. **Retry-After:** honored on 429/503 per semantics; never retry early.
6. **Circuit breakers:** observe raw upstream errors; never count fake fallbacks as successes.
7. **Connection pools:** manage acquire timeouts, pool sizes, and connection lifecycles.
8. **Cancellation:** abort in-flight work when callers cancel.

| Operation | Retryable? | Conditions |
| --- | --- | --- |
| GET inventory | Yes | Availability failures, remaining deadline/budget |
| HEAD metadata | Yes | Transport/5xx failures, no side effects |
| POST create order | Not by default | Only with idempotency keys or reconciliation |
| PUT update resource | Contract-dependent | HTTP-idempotent, yet check side effects/callbacks |
| Chunk upload | Per upload protocol | Session ID, chunk offset, checksum, and status reconciliation |

**Never layer retries independently across two tiers** (generated client retry + Spring Retry + gateway proxy retry) without accounting for total attempts. 3 client attempts × 3 gateway attempts produces 9 upstream requests and amplifies outages.

### Decorator ordering changes metric semantics

~~~text
Caller
  |
  v
Overall deadline
  |
  v
Rate limit / bulkhead
  |
  v
Retry policy (budgeted)
  |
  v
Circuit breaker
  |
  v
Generated API -> HTTP transport -> Upstream
  |
  v
Map + domain validation
  |
  v
Optional fallback (business-approved)
~~~

This diagram is illustrative, **not a fixed order** for every system. Placing a circuit breaker outside vs. inside retries changes whether it tracks individual attempts or whole operations; choose intentionally, measure metrics, and test. Fallbacks must distinguish HTTP 401/403, contract violations, and cancellations from availability errors.

## 19. Generated Client Error Handling Must Preserve Semantics

Generated HTTP clients throw library-specific exceptions or return response wrappers. Never expose generated `ApiException` or `RestClientResponseException` directly into the domain.

| Error source | Example | Suggested internal error |
| --- | --- | --- |
| DNS, connect, reset | Cannot reach server | `DependencyTransportFailure` |
| Timeout | Response not received in time | `DependencyTimeout` |
| HTTP 400/422 | Bad request contract | `PartnerRequestRejected` |
| HTTP 401/403 | Invalid integration credentials/scope | `PartnerAuthFailure` |
| HTTP 404 | SKU missing | `InventoryNotFound` if contract specifies |
| HTTP 429 | Rate limited | `PartnerRateLimited`, with parsed `Retry-After` |
| HTTP 502/503/504 | Upstream unavailable | `PartnerUnavailable` |
| JSON decode error | Malformed body structure | `PartnerDecodeFailure` |
| Schema/domain violation | Negative quantity, missing required | `PartnerContractException` |
| Cancellation | Caller aborted | Propagate cancellation; no casual fallbacks |

An HTTP 200 can still be an **integration error** if the body fails parsing or violates the contract. An HTTP 403 from a partner usually stems from integration credentials/scopes, not necessarily an end-user permission denial.

### Never collapse all errors into "no data"

~~~java
// Wrong: erases distinction among transport, auth, contract, and not-found.
try {
    return generatedApi.getInventoryBySku(sku);
} catch (Exception ignored) {
    return null;
}
~~~

Instead, adapter error translators should maintain clear mapping tables, preserve statuses, error codes, and retry hints, and log causes safely. Never expose raw tokens, signed URLs, PII-bearing error bodies, or partner stack traces in public APIs.

## 20. When the Server Changes Its Contract: Regenerating Alone Is Not Enough

Suppose the partner adds `RESERVED` to the enum:

~~~yaml
state:
  type: string
  enum:
    - IN_STOCK
    - OUT_OF_STOCK
    - BACKORDER
    - RESERVED
~~~

Regeneration updates the generated enum, yet the domain must decide whether `RESERVED` is sellable. **Regenerating code cannot make business decisions.**

| Contract change | What generated code may change | What the adapter must verify |
| --- | --- | --- |
| Add optional field | DTO gains property | Do not leak field into domain or public API |
| Add enum value | New enum constant or unknown fallback | Safe mapping; fail closed if unverified |
| Rename `operationId` | API method name changes | Wrapper compiles/passes tests; avoid gratuitous renames |
| Change required/nullability | Constructor/annotations/types | Missing vs. null and default semantics |
| Change number to string | Codec/model type | Explicit conversion and range checks |
| Change money/measurement unit | Generated type may not change | Mapping logic must adjust to new semantics |
| Remove field | Model/method compilation changes | Never substitute fake defaults |
| Change 404 to 200 empty | Generated error path shifts | Verify business meaning |
| Change pagination | Cursor/page model changes | Prevent infinite loops; verify completeness |
| Change auth scheme | Generated auth helpers change | Credential providers, scopes, TLS configs |

### Nullability and PATCH concerns

OpenAPI 3.0 uses `nullable` in schemas. Generators/libraries represent optional/nullable differently: `null`, `Optional`, `JsonNullable`, or wrappers. For PATCH, distinguish:

- Field **absent**: leave unchanged.
- Field **explicit null**: clear if allowed by contract.
- Field with value: update.

Never disable `openApiNullable` or swap `JsonNullable` for `String` just to simplify code before verifying payload semantics. Under OAS 3.1, JSON Schema semantics differ; verify actual support in your **pinned generator version**, not only the OAS specification.

### `oneOf`, `anyOf`, `allOf`, and `discriminator`

Schema composition frequently produces surprises:

- `oneOf` requires exactly one valid sub-schema per JSON Schema semantics.
- `anyOf` permits one or more valid sub-schemas.
- `allOf` requires satisfying all sub-schemas.
- `discriminator` guides subtype selection yet does not replace all validation rules.

Generated code models subtypes differently depending on library and config. Test ambiguous payloads, unknown discriminators, missing required fields, and nested compositions; never disable validation for speed when the contract requires accuracy.

## 21. Generated DTOs Do Not Replace Domain Models

A sustainable structure:

~~~text
partner OpenAPI
      |
      v
generated InventoryResponse (wire contract)
      |
      v
PartnerInventoryMapper (validation + semantic conversion)
      |
      v
StockSnapshot (domain)
      |
      v
Application service
      |
      v
StockSummaryResponse (public API DTO)
~~~

**Never return generated DTOs directly from controllers** if your application's public API needs independent versioning. Doing so turns partner field additions or enum changes into unintentional public API shifts. Likewise, never annotate generated models with `@Entity`/JPA annotations for persistence.

If a service acts purely as a thin proxy intentionally exposing the exact partner contract, reusing generated models as inbound responses can be an explicit trade-off with accepted coupling—backed by an owner and backward-compatibility tests, never by accident.

## 22. Contract Testing Both Schema and Runtime Behavior

Validating the spec is necessary but insufficient. Generated clients require multi-layer testing:

| Test layer | Objective | Example |
| --- | --- | --- |
| **Spec lint/validate** | Contract structure is sound | Unique `operationId`, valid `$ref`/schemas |
| **Generation test** | Code generates from pinned inputs | CLI/Gradle task emits expected packages |
| **Compile test** | Generated code fits runtime/deps | Java + Spring + Jackson |
| **Serialization test** | Request/response codecs match JSON | `snake_case`, enums, date-time, nulls |
| **Mock HTTP server** | URI, headers, method, status, body | 200, 404, 429/`Retry-After`, 503 |
| **Mapper unit test** | Generated DTO → domain accurate | Missing fields, unknown enums |
| **Provider contract test** | Spec matches real server | Sandbox/staging and contract fixtures |
| **Resilience integration test** | Timeouts, retries, breakers, cancel | Slow bodies, connection resets, 503 |
| **Security integration test** | Auth/TLS/proxies enforced | 401/403, SAN mismatch, expired certs |
| **Upgrade compatibility test** | Upgraded generated code keeps adapter intact | Compilation + behavior + diff |

### Mock server: what to verify

~~~text
GET /v1/inventory/SKU-817
Accept: application/json
Authorization: Bearer <redacted>

Response: HTTP 200 + InventoryResponse
Expected:
- Path sku properly URI-encoded
- Auth header sent exactly once
- JSON decodes into generated DTO
- Mapper produces exact StockSnapshot
~~~

Never log raw Bearer tokens in test reports. For error cases, verify **HTTP bodies are consumed/closed**, no connections leak, and no retries follow cancellation.

### Recommended test matrix

| Case | Expectation |
| --- | --- |
| 200 response with required fields | Maps to domain successfully |
| Missing/null required field | Contract or decode error per config |
| New unknown field | Does not distort business semantics |
| Unknown enum | Never defaults to `AVAILABLE` |
| Malformed `OffsetDateTime` | Decode/contract error |
| HTTP 404 | Not-found per agreed contract |
| HTTP 429 with `Retry-After` | Rate-limit policy respects deadline |
| HTTP 503 on GET | Bounded retry or approved fallback |
| HTTP 401/403 | No infinite retries, no token leakage |
| Connection reset / slow body | Body released and closed/cancelled cleanly |
| Wrong mTLS client cert | TLS handshake fails; verification stays on |
| Cross-origin redirect | Authorization never forwarded to untrusted host |
| Repeating pagination cursor | Stops and fails instead of looping infinitely |
| POST mutation timeout | Never auto-retried without idempotency |
| Generator version upgrade | Adapter compiles with zero behavioral regression |

## 23. CI Checks for Reproducibility and Generation Drift

Two common strategies for managing generated outputs:

### A. Do not commit generated sources

CI runs:

1. Validate/lint the spec.
2. Generate using pinned generator version and config.
3. Compile generated sources.
4. Run codec, adapter, HTTP contract, and resilience tests.
5. Package the application/SDK.

Pros: lean repository without thousands of generated diff lines. Cons: builds depend on generator runtime/artifact caches, and inspecting diffs across versions requires regenerating in a standard environment.

### B. Commit generated sources

CI runs:

1. Regenerate into a **clean** directory with identical inputs/toolchain.
2. Diff fresh output against committed output.
3. Fail if unreviewed drift exists.
4. Compile and test normally.

Pros: reviewers see exact generated code changes. Cons: huge PRs, merge conflicts, and risk of manual edits unless rules block them.

### Reference CI flow

~~~text
Checkout
  |
  v
Pin JDK + OpenAPI Generator
  |
  v
Validate + lint OpenAPI spec
  |
  v
Clean generated output
  |
  v
Generate from spec + config + templates
  |
  v
Compare drift (if committing output)
  |
  v
Compile + unit tests + mock HTTP tests
  |
  v
Dependency/security checks
  |
  v
Publish artifact (when all gates pass)
~~~

### What does determinism require controlling?

- Exact **generator/plugin version**, never dynamic `latest`.
- Input spec and every `$ref` file under version control or digest pinning.
- Custom templates from reviewed, versioned sources.
- Identical config options across environments.
- Controlled Java/Gradle/Maven runtimes and dependencies.
- Ensuring timestamps or build paths do not alter outputs arbitrarily.
- Generating into a clean directory, independent of stale ignored files.
- Comparing **file contents**, not merely file existence.

`hideGenerationTimestamp=true` removes one common diff noise source, yet **is not enough** to guarantee byte-for-byte reproducibility. Path differences, ordering, template conditionals, or dependency shifts can still change outputs.

## 24. Controlled Process for Upgrading Generator Versions

Process:

1. Create an upgrade branch keeping spec and config pinned.
2. Read release notes and breaking changes for the chosen Java library.
3. Generate **the same spec** with old and new versions into two separate outputs.
4. Diff generated API classes, models, auth helpers, imports, dependencies, and templates.
5. Inspect changes affecting Java, Jakarta, Jackson, nullability, enums, and `oneOf`.
6. Rebase or diff custom templates against the new built-in templates.
7. Run compilation, serialization, mapper, contract, TLS, and resilience tests.
8. Verify real requests in staging or provider sandboxes where available.
9. Assess risk and roll out per dependency with a generator/artifact rollback plan.

### Red flags that must halt an upgrade

- DTOs unexpectedly switch `Integer` to `int`, losing missing/null detection.
- String enums gain unknown fallbacks unchecked by the mapper.
- Generated methods switch between synchronous and `Mono` or vice versa.
- Serialization switches between Gson and Jackson or across Jackson major versions.
- Jakarta/Javax imports break Spring runtime compatibility.
- Old TLS, proxy, or custom connector hooks stop being applied.
- 4xx/5xx operations start returning `null` instead of exceptions assumed by the adapter.
- Generated upload/download routes start buffering full bodies.

Until these are resolved, never merge merely because generation succeeded.

## 25. When Not to Generate the Entire Client

Code generation shines when schemas are clear and evolve frequently. Other scenarios favor handwritten HTTP clients or generated DTOs paired with custom transports:

| Scenario | Recommended approach |
| --- | --- |
| Small API with one GET and stable schema | Handwritten `RestClient`/JDK `HttpClient` may be simpler |
| Missing or severely inaccurate OpenAPI spec | Clarify contract first; generating from a wrong spec multiplies bugs |
| Complex streaming, SSE, or multipart poorly supported by library | Write custom transport adapter; keep generated DTOs if helpful |
| Protocol requiring custom per-request HTTP signing | Custom wrapper or transport checking canonicalization |
| Heavy reliance on proprietary vendor extensions | Weigh template/generator maintenance costs |
| Public SDK distributed across many stacks | Pick per-platform generators/runtimes and add contract tests |
| Need only a few schema types | Generate models selectively while keeping builds and versioning clean |

**Never force every integration through code generation.** The goal is lowering total change cost and risk, not maximizing generated line counts.

## 26. Hands-On Exercise

**Scenario:** Partner Inventory API publishes version 1.1:

- Adds optional `warehouse_zone`.
- Adds enum `RESERVED` to `state`.
- 429 responses include `Retry-After: 30` seconds.
- 200 responses occasionally omit `observed_at` due to a server bug.
- Your company runs Spring Boot 3, Java 17, and must connect through a corporate proxy.

**Requirements:**

1. Identify what changes in spec, config, generated output, adapter, and application/domain.
2. Propose an appropriate Java generator configuration and version-pinning strategy.
3. Define behavior for `RESERVED` and missing `observed_at`.
4. Propose a retry policy for 429 when only 5 seconds remain in the caller's deadline.
5. Explain how to wire proxy/TLS and token providers without editing generated code.
6. Design a test matrix covering at least eight scenarios.
7. Outline CI gates preventing silent regeneration drift.

**Solution guide:**

- Update the spec if it reflects real server behavior; keep `operationId` stable to avoid needless method renames.
- Pin a verified OpenAPI Generator version, choose `java` + `restclient`, isolate generated packages, and forbid direct edits.
- Optional `warehouse_zone` needs no domain changes if unused by business rules.
- `RESERVED` must be explicitly understood by the domain/mapper; until rules exist, reject or map to `UNKNOWN` safely—**never map to `IN_STOCK`**.
- Missing `observed_at` is a contract violation; never substitute `Instant.now()` as it fabricates timestamps.
- `Retry-After` 30s exceeds the remaining 5s deadline, so do not retry; report rate-limited or fall back **only if** cached snapshots are fresh enough and permitted.
- Wire proxy, CA/mTLS, and token providers at HTTP transport/`ApiClient` wiring, separating production and sandbox secrets.
- CI enforces spec validation, deterministic generation, compilation, contract tests, unknown-enum/required-null tests, HTTP 429/503, and TLS/proxy tests.

## 27. Common Mistakes

| Mistake | Consequence | Recommendation |
| --- | --- | --- |
| Editing generated `ApiClient` directly | Overwritten on regeneration | Use wrappers or versioned config/templates |
| Not pinning generator version | Unexplained diffs, surprise dependencies | Pin exact version |
| Leaking generated DTOs into domain | System-wide coupling to partner schema | Adapter + mapper |
| Validating spec without testing server | Wrong spec still generates compiling code | Contract tests against provider |
| Treating unknown enums as available | Wrong business decisions | Business-driven validation / fail closed |
| Disabling validation/TLS to make it run | Security vulnerabilities | Fix contracts, CAs, or certificates |
| Using ignore file to keep manual edits | Drift masked, stale code | Never edit generated files; check clean builds |
| Overriding the entire template tree | Upgrades become painful | Override only minimal required files |
| Retrying every generated method | Duplicate mutations | Idempotency and retry-budget policies |
| Assuming all generated clients behave alike | Misconfigured transport | Inspect actual generated library/runtime |
| Updating provider spec unreviewed | Breaking renames in fields/methods | Diff + compile + tests |
| Generating straight into handwritten tree | Overwrites, unclear ownership | Dedicated generated directory |
| Exposing generated exceptions publicly | Leaks partner internals | Error translator |
| Buffering huge file bodies | OOM/connection pressure | Streaming/size caps + tests |
| Failing to close HTTP bodies on error | Connection/buffer leaks | Test cleanup and cancellation |

## 28. Production Checklist

- [ ] OpenAPI spec is versioned, owned, validated, and reconciled with the provider.
- [ ] Generator, plugin, and CLI pin exact versions; config, templates, and all `$ref`s are managed.
- [ ] Java library aligns with real JDK/RestClient/WebClient architecture.
- [ ] Generated code lives in a separate package and directory without manual edits.
- [ ] Domain and application ports never import generated APIs, DTOs, or exceptions.
- [ ] Mappers verify required fields, nulls, identifiers, enums, timestamps, units, and business invariants.
- [ ] Nullability, `JsonNullable`, `oneOf`/`allOf`, and unknown enums are tested per contract.
- [ ] API auth, token refresh, TLS/mTLS, proxies, and base URLs are configured outside generated files.
- [ ] Zero trust-all hooks are present in production.
- [ ] Connect/response/overall deadlines, retries, jitter, `Retry-After`, and circuit breakers have explicit policies.
- [ ] HTTP 4xx/5xx, transport, decode, contract errors, and cancellations are classified separately.
- [ ] Side-effecting operations never retry without idempotency guarantees.
- [ ] Large responses, uploads, and streams enforce memory bounds, body cleanup, and resource lifecycles.
- [ ] CI enforces validation/linting, clean generation, drift checks, compilation, and tests.
- [ ] Generator upgrades include diff review, template review, compatibility tests, and rollback plans.
- [ ] Logs/metrics use endpoint templates and error categories without exposing tokens or PII.

## 29. Self-Check Questions

1. How do the roles of an OpenAPI document and a generated client differ?
2. Why pin the generator version in addition to pinning the spec?
3. How do `restclient` and `webclient` differ at runtime?
4. When should you fix the spec rather than writing a custom template?
5. Why not hand-edit generated `ApiClient` to add timeouts?
6. Is `.openapi-generator-ignore` meant for maintaining custom handwritten logic?
7. If a generator adds an unknown enum fallback, may the domain treat it as available by default?
8. Why does schema `required` not replace domain validation?
9. Do generated API clients automatically refresh OAuth tokens?
10. On GET 429 with `Retry-After: 60` seconds and a 2-second deadline, should you retry right away?
11. Why must adapters translate generated exceptions into internal errors?
12. Why should generated DTOs not double as JPA entities?
13. What must CI do to catch drift when generated sources are committed?
14. When upgrading a generator from version A to B, which changes must be compared?
15. Why might a streaming endpoint need a handwritten transport despite a valid OpenAPI spec?
16. If a spec uses complex `oneOf`, what extra testing is needed?
17. How should missing timestamps be handled when business requires freshness?
18. Can selective generation serve as a security boundary stopping users from calling other endpoints?

**Suggested answers:** (1) The spec describes the contract; the generated client implements calls and codecs for a runtime. (2) Generator versions change outputs, codecs, and dependencies. (3) RestClient is synchronous whereas WebClient is reactive. (4) When the spec lacks or misstates real semantics. (5) Regeneration overwrites edits and hinders review. (6) No; it only controls which files the generator writes. (7) No. (8) It does not check cross-field relationships or business semantics. (9) No automatically guaranteed refresh; configure providers/hooks. (10) No; insufficient deadline. (11) Avoids coupling and leaking partner errors. (12) Entities own independent persistence lifecycles and schemas. (13) Regenerate cleanly and diff/fail on unreviewed changes. (14) API signatures, types, nullability, deps, auth, transports/templates. (15) Generators/libraries may buffer whole bodies or lack backpressure. (16) Unknown subtypes, ambiguous validation/discriminators. (17) Contract violation; never substitute `now`. (18) No; authorization is enforced by servers and security policies.

## References

- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): defining contracts, operations, schemas, and security schemes.
- [OpenAPI Generator — Java Generator](https://openapi-generator.tech/docs/generators/java/): supported Java libraries and configuration options.
- [OpenAPI Generator — Configuration](https://openapi-generator.tech/docs/configuration/): distinguishing generator config, additional properties, global properties, and tool-specific options.
- [OpenAPI Generator — CLI Usage](https://openapi-generator.tech/docs/usage/): generate, validate, templates, type/import mappings, and `config-help`.
- [OpenAPI Generator — Gradle/Maven Plugins](https://openapi-generator.tech/docs/plugins/): integrating generation into builds.
- [OpenAPI Generator — Templating](https://openapi-generator.tech/docs/templating/): overriding Mustache templates and template directories.
- [OpenAPI Generator — Customization](https://openapi-generator.tech/docs/customization/): user-defined templates, supporting files, and ignore mechanisms.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient/WebClient and HTTP message conversion.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): responses/codecs, non-blocking pipelines, and error handling.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status codes, idempotency, and `Retry-After`.

**Takeaway:** OpenAPI-generated clients eliminate boilerplate and align with schemas, yet are safe only when **spec + generator version + config + templates + build toolchain** are managed as a single unit. Business logic, authentication lifecycles, TLS/proxies, timeouts, retries, mappings, and error policies need explicit ownership inside adapters and transports. **Never hand-edit generated code, never let generated DTOs leak into the domain, and never mistake successful code generation for a verified real-world contract.**
