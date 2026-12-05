# Separating Development, Testing, and Deployment Profiles

> **Chapter:** Project Setup and Configuration  
> **Module:** `SPRING_AI_MCP`  
> **Context:** Spring AI implements the Model Context Protocol (MCP) so AI applications can access tools, resources, and prompts under a unified contract. This lesson focuses on separating **development**, **test**, and **deployment/production** configurations when building an MCP Server, MCP Client, and `ChatClient` integration.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Spring profiles** from **MCP protocol profiles/modes**, transports, and deployment environments.
2. Separate shared configuration from `dev`, `test`, and `prod` configurations in a Spring Boot project using Spring AI MCP.
3. Connect an MCP Client to different MCP Servers per environment without modifying Java code for each deployment.
4. Configure endpoints, model providers, API keys, tokens, and tool-call permissions safely, keeping secrets outside the repository.
5. Design unit and integration tests that do not accidentally depend on live MCP services or real AI models.
6. Catch misconfigured profiles, wrong transports, missing secrets, missing tools, and connection errors before deploying to production.

## 1. Why Separate Profiles When Using Spring AI MCP?

Consider an internal assistant named `support-assistant`. When a user asks "Where is order DH-42?", the application uses `ChatClient` to orchestrate the model and an MCP Client to invoke the `get_order_status` tool provided by `orders-mcp-server`.

Across environments, the request path differs:

| Aspect | Development (`dev`) | Testing (`test`) | Deployment (`prod`) |
|---|---|---|---|
| MCP Server | Local process or HTTP on `localhost` | Stub/in-process, fixture server in tests | Dedicated managed HTTPS endpoint |
| Data | Mock data or sandbox environment | Predictable fixtures | Real data, restricted by permissions |
| Model | Experimental model or restricted config | Stub `ChatModel`/mocked responses | Approved model/endpoint |
| API key/token | Environment variables or dev secret store | Dummy values if offline; dedicated test secrets when needed | Secret manager/workload identity |
| Logging | Selective DEBUG | Enough logs for assertions and diagnostics | INFO/WARN, masking secrets and sensitive data |
| Permitted tools | Mostly read tools, write actions isolated | Mock tools or explicit allowlist | Scoped by user role and context |
| Goal | Fast feedback loop | Reproducible, controlled failure testing | Secure, stable, observable |

If `http://localhost:8081/mcp` is hardcoded in source code, the application may build cleanly yet fail to connect inside a container or Kubernetes. If tests load `application-prod.yml`, a test suite could accidentally call live APIs. If dev uses a production token, a chatbot action could affect real data.

**Spring Profiles** handle environment-specific configuration. The profile layer does not enforce authorization or ensure tool-calling quality by itself; it supplies the right configuration to application code and MCP components.

## 2. Distinguishing Application Profiles from Protocol and Transport

Three similarly named concepts operate at different levels:

- **Spring profile** — a label activating Spring configuration and beans, such as `dev`, `test`, or `prod`. Determined by Spring Boot via `spring.profiles.active`, environment variables, or launch arguments.
- **MCP protocol mode** — the protocol mode that client and server must agree upon, such as `LEGACY` or `MODERN` in Spring AI versions supporting this setting.
- **MCP transport** — the communication channel, such as `stdio` or Streamable HTTP. A single Spring profile can connect to multiple servers over different transports.

For example, `prod` does not imply "MCP modern", and `dev` does not automatically imply "MCP stdio". Choose the protocol mode based on **the actual capabilities of both sides**, and choose the profile based on **the runtime environment**.

```mermaid
flowchart LR
    P["Spring profile<br/>dev / test / prod"] --> C["Loaded configuration<br/>URL, mode, secret, logging"]
    C --> A["Spring AI Application<br/>ChatClient + MCP Client"]
    A -->|"Chosen transport"| S["MCP Server"]
    S -->|"Business access control"| B["Backend"]
```

## 3. Configuration Structure Principles

A straightforward layout for an **MCP Client application**:

```text
support-assistant/
  src/
    main/
      java/.../SupportAssistantApplication.java
      resources/
        application.yml
        application-dev.yml
        application-prod.yml
    test/
      java/.../McpProfileTest.java
      resources/
        application-test.yml
```

A similar layout applies to an **MCP Server application**, though the server has its own settings for the transport and endpoint it exposes. Client and server may live in the same repository or separate deployments; each application loads **its own profiles**.

How to split settings:

- `application.yml` holds shared, environment-independent values with no secrets.
- `application-dev.yml` points to local developer or sandbox services, controlled logging, and development conveniences.
- `application-test.yml` uses fixtures/mocks and stays independent of real networks, prioritizing speed and repeatability.
- `application-prod.yml` references deployment-supplied values: endpoints, timeouts, resource limits, and secret bindings, with no real tokens in the file.
- You may add `application-staging.yml` if staging is genuinely distinct; avoid turning every deployment variant into a meaningless profile.

**Configuration placement rule:** what is always true goes in common; what varies by runtime environment goes into its profile; what is secret is loaded from an external secret source.

## 4. Loading Configuration in Spring Boot

### 4.1. Shared Settings in `application.yml`

Minimal example for the assistant application:

```yaml
spring:
  application:
    name: support-assistant

management:
  endpoints:
    web:
      exposure:
        include: health,info

app:
  features:
    allow-write-tools: false
```

`app.features.allow-write-tools` is an **application-defined setting**. For it to actually block write operations, Java/authorization code in the MCP Server must read and enforce that value. Adding a YAML key does not create a security mechanism automatically.

In the examples below, assume the application already declares the **Spring AI MCP Client starter** matching its transport and uses the Spring AI BOM for dependency management. When using another Spring AI line, verify property prefixes, starter names, and `MODERN` support in that version's documentation.

### 4.2. `dev` Configuration — Connecting to Local MCP

Suppose an HTTP MCP Server runs on port 8081 speaking the modern protocol. `application-dev.yml`:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: http://localhost:8081
              protocol: MODERN

logging:
  level:
    org.springframework.ai.mcp: DEBUG

app:
  features:
    allow-write-tools: false
```

This illustrates Spring AI lines supporting `spring.ai.mcp.client.streamable-http.connections.<name>.protocol`. In some modern configurations, the default endpoint path is `/mcp`, so `url` is only the base URL. Before testing, verify whether the server serves `http://localhost:8081/mcp` or a custom configured path to avoid accidentally forming `/mcp/mcp`.

If the local server uses **legacy** or **stdio**, choose the server's actual transport and mode. You cannot simply set `protocol: MODERN` and expect a legacy server to understand the modern protocol.

Enabling DEBUG in dev does not mean dumping full prompts, tokens, customer data, or sensitive tool results into logs. Choose loggers, levels, and data filters intentionally.

### 4.3. `test` Configuration — Avoiding Unintended External Connections

`src/test/resources/application-test.yml`:

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: false

app:
  features:
    allow-write-tools: false
```

The configuration above illustrates **logic tests that do not need real MCP**. Tests can supply fake `ToolCallback` beans or fake services to verify application rules. If the application builds a `ChatClient` requiring a `ChatModel` or provider bean, tests must also configure or stub those dependencies; disabling the MCP Client does not create a fake model automatically.

For **MCP integration tests**, do not use this profile and then try calling a remote server. Use a dedicated integration-test profile (such as `mcp-it`) or override test properties to point to a fixture/Testcontainers server on a dynamic port. Ensure CI supplies a deterministic test endpoint and blocks production network access.

### 4.4. `prod` Configuration — Endpoints and Secrets from Infrastructure

`application-prod.yml`:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: ${MCP_ORDERS_BASE_URL}
              protocol: MODERN

logging:
  level:
    root: INFO

app:
  features:
    allow-write-tools: false
```

`MCP_ORDERS_BASE_URL` must be provided by the deployment environment, e.g., `https://orders-mcp.internal.example`; never configure a `localhost` fallback in production. Real deployments also require HTTPS/OAuth2 authentication or gateway policies; properties and customizer beans depend on your Spring AI/MCP SDK version.

**Important:** Securing an HTTP endpoint does not mean `url` in YAML carries authentication by itself. Tokens, client credentials, or workload identities must be configured on the client transport layer and verified on the MCP Server. Model API keys are also separate secrets and must not be mixed with MCP access tokens.

## 5. Precedence Order: Why the Same YAML Behaves Differently

Spring Boot merges multiple `PropertySource` inputs. In typical setups, think in layers:

1. `application.yml` defines defaults.
2. `application-<profile>.yml` overrides matching keys when that profile is active.
3. Environment variables, system properties, and command-line arguments can override further according to Spring Boot's precedence rules.

Real setups may also include config server imports, test properties, and CLI flags; to debug a specific key, inspect the **final resolved value** and its property source. Never log secret values while tracing property sources.

Examples of activating profiles:

```bash
# Run the packaged app in the dev environment
java -jar support-assistant.jar --spring.profiles.active=dev

# Run in production (e.g., on Linux/container)
SPRING_PROFILES_ACTIVE=prod java -jar support-assistant.jar
```

On Windows PowerShell you can set:

```powershell
$env:SPRING_PROFILES_ACTIVE = "dev"
java -jar support-assistant.jar
```

In CI, set `SPRING_PROFILES_ACTIVE=test` in the environment or use `@ActiveProfiles("test")` on Spring tests.

**Do not place `spring.profiles.active` inside profile-specific documents** (such as `application-prod.yml` or YAML blocks guarded by `spring.config.activate.on-profile`). Spring Boot restricts where profile activation properties can appear to avoid self-referential configuration. Select profiles externally or in the appropriate shared configuration section.

### 5.1. Activating Multiple Profiles Together

Spring Boot allows `spring.profiles.active=prod,observability`. That is helpful when `observability` only adds tracing/metrics settings. However, enabling `dev,prod` simultaneously invites override bugs. To keep things predictable, maintain **one primary environment profile** (`dev`, `test`, `prod`) and add orthogonal feature profiles only under clear conventions.

Never rely on a value in `application.yml` to protect production if an external `PropertySource` can override it.

## 6. Profiles for the MCP Server: Separating Local and Deployed Servers

When an application is an **MCP Server**, it exposes tools/resources/prompts to other clients; server configuration has its own lifecycle.

### 6.1. HTTP MCP Server

Shared configuration example for `orders-mcp-server`:

```yaml
spring:
  application:
    name: orders-mcp-server
  ai:
    mcp:
      server:
        name: orders-mcp-server
        version: 1.0.0
```

In dev, if the server uses a WebMVC/WebFlux starter supporting modern mode:

```yaml
# application-dev.yml for orders-mcp-server
server:
  port: 8081

spring:
  ai:
    mcp:
      server:
        protocol: MODERN
```

In production:

```yaml
# application-prod.yml for orders-mcp-server
server:
  port: ${SERVER_PORT:8080}

spring:
  ai:
    mcp:
      server:
        protocol: MODERN
```

These examples **do not expose business tools by themselves**. The MCP Server still needs tool/resource/prompt provider implementations and the appropriate HTTP starter. When deployed behind a gateway, routes, TLS, and authentication must match the real endpoint; `server.port` is only the application listener port.

### 6.2. Stdio MCP Server for Development

An MCP Server operating over stdio is launched as a process by the MCP Client. In configurations supporting server stdio, you can use:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: "off"
  ai:
    mcp:
      server:
        stdio: true

logging:
  file:
    name: logs/orders-mcp-dev.log
```

With stdio, **stdout is reserved for protocol messages**. Never use `System.out.println`, print the Spring banner, or leave console logging enabled indiscriminately; direct logs to a file or stderr through a tested mechanism. The file setting above only illustrates redirecting logs to a file and does not guarantee every library stays silent on stdout.

With stdio, the client must configure the launch command, arguments, and environment per the SDK/starter guide. Do not use HTTP client YAML to try connecting to a stdio server.

### 6.3. Avoid Enabling Both Roles Unintentionally

A Spring Boot project can load both client and server starters intentionally, yet doing so easily pulls in unwanted auto-configuration and endpoints. Document clearly which application acts as **MCP Client** and which acts as **MCP Server**, configuring starters and profiles accordingly. In production, expose only the endpoints and tools genuinely required.

## 7. Profiles and `ChatClient` Integration

Finding tools with an MCP Client does not automatically make them available to the model. `ChatClient` must be supplied with `ToolCallback`/`ToolCallbackProvider` instances suited to your application and Spring AI version.

Illustrative wiring of MCP tools:

```java
@Configuration
class AssistantConfiguration {

    @Bean
    ChatClient assistant(ChatClient.Builder builder,
                         ToolCallbackProvider mcpToolProvider) {
        return builder
                .defaultToolCallbacks(mcpToolProvider)
                .build();
    }
}
```

Per profile, the provider can supply a different set of tools:

| Profile | `ToolCallbackProvider` Source | Purpose |
|---|---|---|
| `dev` | MCP Client connected to sandbox/local | Test model → tool → mock backend flow |
| `test` | Fake provider/mocks with fixed results | Test tool-selection logic and response handling |
| `prod` | Authenticated remote MCP Client | Invoke real tools under user permissions |

You can define profile-specific beans using `@Profile("test")`, `@Profile("!test")`, or property conditions. Avoid declaring **two beans of the same type** when multiple profiles can be active simultaneously. When integrating the MCP Client via a starter, how it generates providers, handles sync/async, and names beans can vary across releases; check the API and actual registered beans.

Example fake provider used only in tests:

```java
@TestConfiguration
@Profile("test")
class TestToolsConfiguration {

    @Bean
    ToolCallbackProvider fakeOrderToolProvider() {
        return MethodToolCallbackProvider.builder()
                .toolObjects(new FakeOrderTools())
                .build();
    }
}
```

`FakeOrderTools` is a fixture class supplied by the test suite. Adapter names and constructors are shown using common Spring AI APIs; use the exact packages and locked version in your project. A `@SpringBootTest` may need `@Import(TestToolsConfiguration.class)` because `@TestConfiguration` is not automatically component-scanned like normal components.

**Safety boundary:** Profiles can limit which tools are exposed, yet the server/backend must enforce real authorization. Even in `prod`, the model should receive only the tools necessary for the request, and outputs must be checked against the user's permissions.

## 8. Managing Secrets and Sensitive Configuration

A Spring AI MCP application can use several types of credentials:

| Secret | Where Used | Appropriate Storage Location |
|---|---|---|
| Model provider API key | `ChatModel` client | Secret manager, workload identity, or environment injection |
| Remote MCP Server access token | MCP HTTP transport | Secret manager/token provider; attached via client auth mechanism |
| Backend credentials | MCP Server calling orders, inventory, DB | Dedicated MCP Server secret with least privilege |
| TLS/mTLS certificates | HTTP client/server/gateway | Secret mount or certificate management infrastructure |
| Signing/encryption keys | Auth and sensitive data | Secret manager with rotation workflow |

Never place real tokens in `application-prod.yml`, test fixtures, stack traces, screenshots, or logs. In Kubernetes, ConfigMaps fit **non-secret** settings while Secrets/external secret managers supply credentials; Kubernetes Secrets also require proper RBAC and encryption at rest—simply using a Secret is not complete protection.

Example of a required property supplied outside the repo:

```yaml
app:
  downstream:
    base-url: ${ORDERS_API_BASE_URL}
```

When a variable is missing, startup or property binding should fail clearly. Depending on `@ConfigurationProperties` and validation usage, a placeholder might not resolve until a bean is created; to fail fast, validate required properties at startup.

**Do not confuse MCP authentication with `spring.profiles.active`.** Profiles only determine configuration values; they neither authenticate the caller of a tool call nor propagate end-user identity to the backend. Authorization must happen in the MCP Server/backend, even when a service account is allowed to reach the endpoint.

## 9. Testing by Layer and Profile

### 9.1. Unit Tests — No Model or Real MCP Server Needed

For `get_order_status` data mapping, test parsers, validation, policies, and error handling using fixed inputs. Do not call live models or real systems. For plain Java classes, unit tests do not even need a Spring context.

### 9.2. Spring Context Tests — Verifying the Test Profile Is Active

Example:

```java
@SpringBootTest
@ActiveProfiles("test")
class ProfileIsolationTest {

    @Autowired
    Environment environment;

    @Test
    void doesNotEnableRemoteMcpClient() {
        assertThat(environment.getProperty("spring.ai.mcp.client.enabled"))
                .isEqualTo("false");
    }
}
```

This test requires JUnit, AssertJ, and appropriate test dependencies. If the application context requires a `ChatModel`, database, or `ToolCallbackProvider`, supply corresponding fakes/mocks so the test focuses purely on profile isolation. The goal here is **preventing unintended external connections**, not proving the MCP protocol works.

### 9.3. Integration Tests — Verifying Real MCP Protocol in Isolation

A true integration test starts an actual test MCP Server (process/container or fixture app), a client matching the transport, and isolated connection settings. You can use a dynamic port and inject the URL via `@DynamicPropertySource` or another dynamic property mechanism supported by your Spring Boot version.

Test cases should include:

1. MCP Client connects/initializes successfully under the chosen revision.
2. `tools/list` exposes the exact name and schema of `get_order_status`.
3. `tools/call` returns deterministic data for valid arguments.
4. Invalid arguments are rejected with a diagnosable message.
5. Unauthorized access to an order is rejected by the server even though the tool is advertised.
6. Server closes connection, errors, or times out: the application does not fabricate results.
7. If applicable, test `resources/read` and `prompts/get`, as resources/prompts do not automatically become tool calls.
8. Verify at runtime that `ChatClient` routes tool requests through the MCP Client and returns results to the model using a controllable fake model.

Do not use paid model APIs or production data in default test suites. If end-to-end tests with a real model are needed, isolate them under a dedicated profile and test credentials with tight limits on cost, time, and data scope.

### 9.4. Deployment Verification and Smoke Tests

In staging/production, a smoke test should verify at minimum:

- The app activates the right Spring profile and endpoint; the endpoint does not contain `localhost` if the server runs elsewhere.
- MCP transport, revision/mode, and capabilities match the peer server.
- Health endpoints reflect application liveness; add readiness checks for critical dependencies as required.
- Credentials carry the right scopes; an under-privileged request cannot read data.
- Tools can be invoked via `ChatClient`; when the backend fails, the assistant returns a sensible error.
- Logs and traces contain no secrets, personal data, or sensitive prompt contents.

## 10. Restricting Side-Effecting Operations by Environment

MCP tools can read data, yet they can also create orders, issue refunds, or send notifications. Tool exposure and execution should reflect risk level:

```mermaid
flowchart TD
    U["User request"] --> A["ChatClient selects tool"]
    A --> G{"Tool permitted<br/>by policy?"}
    G -->|"No"| X["Reject and explain"]
    G -->|"Yes"| H{"Write action?<br/>Needs confirmation?"}
    H -->|"Yes"| C["Request valid confirmation"]
    H -->|"No"| M["MCP Client calls server"]
    C --> M
    M --> S["MCP Server checks permissions + data"]
    S --> B["Backend executes"]
```

For instance, profile-based feature flags can **hide write tools from the model** in dev/test. However:

- Code must enforce feature flags; declaring YAML alone is insufficient.
- Protection at the `ChatClient` layer is insufficient if another client can call the MCP Server directly.
- Authorization and impact checks must reside on the MCP Server/backend.
- For write actions, evaluate duplicate-call protections on retries/timeouts, such as idempotency keys.
- Avoid putting an "allow everything in production" policy into profiles; production usually requires stricter controls.

## 11. Common Configuration Mistakes and Diagnostics

| Symptom | Likely Cause | Check / Fix |
|---|---|---|
| Tests run yet call production MCP | `prod` accidentally active, or env vars override `test` | Print **non-secret** active profile, check `@ActiveProfiles` and resolved URL; block prod network in CI |
| Client fails to connect despite right URL | Wrong protocol revision, transport, or endpoint | Compare both sides' config; check `/mcp`, legacy/modern mode, and server logs |
| Works in dev yet fails in container | `localhost` used inside container, different DNS/service | Supply service hostname via deployment env/config |
| `ChatClient` has no tools | Provider unregistered, tools filtered, or client skipped discovery | Check `tools/list`, then inspect `ToolCallbackProvider` and tool definitions passed to model |
| Tests fail due to missing model bean | Disabled MCP Client while starting `ChatClient` needing `ChatModel` | Declare compatible fake model/test configuration |
| Startup fails due to missing secret | Env var missing or required binding failed | Inject secret via infrastructure; never add real tokens to YAML |
| Stdio server corrupts JSON-RPC | Banner/logs written to stdout or wrong process command | Redirect logging, disable banner, verify command/args/env |
| Production logs sensitive data | Copied DEBUG level or HTTP dump from dev | Restrict log levels, mask tokens/prompts/results, audit log sinks |
| Profile enabled yet different config used | Multiple profiles active, higher-precedence property source | Inspect env/CLI/config imports and source precedence |
| Tool returns `403` | Missing token, wrong scope, or record belongs to another user | Distinguish connection failure from MCP Server/backend authorization |

### Ordered Diagnostics

When an issue occurs, inspect in order: **active profiles → resolved config values → dependencies/transport → endpoint/network/auth → MCP discovery → tool callbacks and `ChatClient` → business logic**. Following boundaries prevents mistaking a connection error for a model issue.

## 12. Practice: Three Configurations for an Order Assistant

**Context:** `support-assistant` has an MCP Client, and `orders-mcp-server` exposes `get_order_status(orderId)`.

### Step 1 — Create Shared Configuration

In `application.yml`, set the application name, minimal observability config, and lock `allow-write-tools=false`. Keep common config free of environment-specific hostnames or credentials.

### Step 2 — Configure Dev

- Run `orders-mcp-server` locally over the agreed transport.
- Point `application-dev.yml` to the local address; verify mode compatibility.
- Send the request "Check order DH-42" and verify traces show `tools/list`, `tools/call`, and business results.
- Intentionally stop the MCP Server and observe the failure; the assistant must state it cannot retrieve the status instead of guessing.

### Step 3 — Configure Test

- Use `@ActiveProfiles("test")` for context tests.
- Disable the remote MCP Client when tests do not need the protocol; use fake tool providers/models.
- For integration tests, launch a fixture MCP Server and inject its dynamic URL.
- Test one unauthorized case, one invalid-argument case, and one timeout case.

### Step 4 — Configure Production

- Supply `MCP_ORDERS_BASE_URL` from deployment configuration and provide tokens via a secret system.
- Verify HTTP/TLS transport; enforce per-user authorization and backend permission limits.
- Ensure `prod` is the primary environment profile; never enable `dev` alongside it.
- Run smoke tests using only test orders or permitted data; verify observability and error rules.

### Step 5 — Compare Behavior

| Check | Dev | Test | Production |
|---|---|---|---|
| Appropriate MCP endpoint | `localhost`/sandbox | Fixture or disconnected | Internal DNS/HTTPS |
| Right data/secret type | Mock/sandbox | Fake/test secret | Deployment secret |
| Tool discovery | PASS | PASS in integration tests | PASS in smoke tests |
| Timeout testing | Manual or fault injection | Automated, repeatable | Planned with alerting |
| Access control | Fixed to sandbox | Allow and deny cases | Checked by identity, role, resource |
| Tool calls via `ChatClient` | Inspect dev logs | Assert with fake model | Sanitized tracing/metrics |

Expected outcome: **the exact same application code** runs properly per environment while each profile controls endpoints, connection components, and appropriate protections.

## 13. Pre-Merge / Pre-Deployment Checklist

- [ ] `application.yml` contains only shared settings, with no secrets.
- [ ] `dev`, `test`, and `prod` have clear roles; build/test environments never load production endpoints.
- [ ] `application-prod.yml` uses environment variables/secret managers; missing required variables fail clearly.
- [ ] Both client and server use matching MCP protocol modes and transports; actual URLs/endpoints are verified.
- [ ] `ChatClient` receives appropriate tool callbacks without accidentally exposing over-privileged tools.
- [ ] The MCP Server enforces per-user and per-resource authorization; feature flags are never treated as authorization.
- [ ] Stdio never logs to stdout; production HTTP uses secured connections and authentication.
- [ ] Unit tests do not depend on live models/MCP; integration tests use explicit fixtures and timeouts.
- [ ] Smoke tests verify discovery, tool calls, invalid arguments, missing permissions, and connection failures.
- [ ] Logs, metrics, and traces contain no secrets or sensitive customer data.
- [ ] Versions of Spring Boot, Spring AI BOM, MCP Java SDK, protocol revision, and config properties are documented for the release.

## Conclusion

In `SPRING_AI_MCP`, separating Spring profiles manages **where the application runs and which dependencies it may access**. Shared configuration keeps core logic stable; `dev` supports sandbox development, `test` ensures repeatable testing, and `prod` injects real endpoints and access controls from deployment infrastructure. The MCP Server and Client must still match in **protocol and transport**; `ChatClient` still needs tool callback wiring; and the MCP Server and backend must still enforce permissions independently of profiles.

References to verify against the **exact version in your project**:

- [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): activating profiles, profile-specific files, and configuration rules.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property source precedence and externalized settings.
- [Spring AI — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): MCP Client connection properties and transports.
- [Spring AI — MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html): server starters and transport exposure properties.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallback`, `ToolCallbackProvider`, and model integration.
- [Model Context Protocol Specification](https://modelcontextprotocol.io/specification/): MCP contract and changes across protocol revisions.
