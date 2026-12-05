# Separating Test Environments from Production Resources

A Spring AI application can receive tool call requests from a model and execute them using Java code or external services. Consequently, a single test run could read customer data, send notifications, create transactions, or call an MCP server if the application points to production resources. Simply renaming the profile to `test` is not enough to protect the system: connections, credentials, and execution permissions must also be separated.

In the `SPRING_AI_TOOL_CALLING` module, the goal is to let the model propose tool calls through `@Tool`, `ToolCallback`, and input schemas, while the application retains execution control, orchestrates multi-turn calls, enforces authorization, handles errors, and runs tests. The test environment must reflect that flow using mocked data or sandbox services while preventing any test operation from affecting production data and services.

## 1. Identify resources that must be separated

Make a list of every system the application can access. For a business assistant powered by Spring AI, the list is usually broader than just the primary database:

| Component | Resources to separate between test and production | Risk if shared |
| --- | --- | --- |
| Model and AI API | Project or account, API key, quota, endpoint, and spending limits | Exposes test data or consumes production quota and budget |
| Business tools | API base URL, service account, OAuth scopes, and operation permissions | Test tools could read or write real data |
| Database | Database/schema, connection account, data, and privileges | Overwrites, deletes, or corrupts production data |
| RAG and vector store | Collection/index, namespace, credentials, and document set | Test documents pollute real knowledge or sensitive data is retrieved |
| ChatMemory | Database/schema, table or key prefix, partition key, and retention period | Test history mixes into real conversations or vice versa |
| MCP | Server endpoint, allowed tool list, credentials, and client permissions | Test client accidentally invokes a tool with real side effects |
| Queues and events | Broker, topic/queue, subscription, and credentials | Test messages trigger production consumers |
| Files and cache | Bucket/container, paths, cache namespace, and credentials | Overwrites files, shares cache, or leaks content across environments |

Not every project uses all of the components above. However, every connection a tool can use must be classified by environment and access permissions. Even an apparently read-only tool can leak data if it uses a production account or queries the wrong tenant.

## 2. Selecting configuration by Spring profile

Spring Boot supports multiple configuration sets via profiles. You can use `application.yml` for shared defaults, then place environment-specific settings in `application-local.yml`, `application-test.yml`, and `application-prod.yml`. The profile is selected at application startup; in deployed environments, the runtime platform should supply `SPRING_PROFILES_ACTIVE`.

Example structure:

```text
src/main/resources/
  application.yml
  application-local.yml
  application-test.yml
  application-prod.yml
```

Set a safe default environment for developer machines:

```yaml
# application.yml
spring:
  profiles:
    default: local

app:
  integrations:
    orders:
      mode: stub
```

Example dedicated test configuration:

```yaml
# application-test.yml
app:
  integrations:
    orders:
      mode: stub
    mcp:
      enabled: false
    rag:
      collection: tool-calling-test
    memory:
      namespace: tool-calling-test
```

The properties under `app.integrations` in the example are application-defined settings; their names and binding depend on your project's `@ConfigurationProperties` classes. The intent to preserve is that tests use stubbed adapters, disable MCP or point it to a test server, and use isolated RAG and memory data spaces.

Production receives endpoints and credentials from the deployment environment or secret manager:

```yaml
# application-prod.yml
app:
  integrations:
    orders:
      mode: http
      base-url: ${ORDERS_API_BASE_URL}
    mcp:
      enabled: true
      server-url: ${MCP_SERVER_URL}
    rag:
      collection: ${RAG_PROD_COLLECTION}
    memory:
      namespace: ${CHAT_MEMORY_PROD_NAMESPACE}
```

Do not set `SPRING_PROFILES_ACTIVE=prod` in shared repository configuration. Let the pipeline or deployment platform choose the profile. Variables containing production endpoints and secrets must be supplied exclusively to the production workload. If a required variable is missing, the application should fail startup with a clear configuration error rather than falling back to a default endpoint that might point to the wrong environment.

A profile is merely a mechanism for selecting configuration and beans. It is not an independent security boundary. Actual access rights are still governed by credentials, network policies, and target systems. Therefore, the test profile must be paired with test credentials that have zero privileges in production.

## 3. Separating business adapters from tool execution

A controllable approach is to make the tool class depend on a business interface. Each environment provides a different implementation: production uses an adapter calling the live service; local and test use a stubbed adapter. The `@Tool` method keeps the exact same schema and input rules across all environments.

Example interface for order status lookup:

```java
public interface OrderGateway {
    OrderStatus findStatus(String orderId, String principalId);
}
```

Production adapter connecting to the order service. The endpoint is read from external configuration:

```java
@Component
@Profile("prod")
class HttpOrderGateway implements OrderGateway {

    private final WebClient client;

    HttpOrderGateway(
            WebClient.Builder builder,
            @Value("${app.integrations.orders.base-url}") String baseUrl) {
        this.client = builder.baseUrl(baseUrl).build();
    }

    @Override
    public OrderStatus findStatus(String orderId, String principalId) {
        return client.get()
                .uri("/orders/{id}/status", orderId)
                .header("X-Principal-Id", principalId)
                .retrieve()
                .bodyToMono(OrderStatus.class)
                .block();
    }
}
```

Local/test adapter returning fixed data or reading from fixtures:

```java
@Component
@Profile({"local", "test"})
class StubOrderGateway implements OrderGateway {

    @Override
    public OrderStatus findStatus(String orderId, String principalId) {
        if (!"TEST-100".equals(orderId)) {
            throw new OrderNotFoundException(orderId);
        }

        return new OrderStatus(orderId, "IN_TRANSIT");
    }
}
```

Tool using the shared interface:

```java
@Component
class OrderTools {

    private final OrderGateway orderGateway;

    OrderTools(OrderGateway orderGateway) {
        this.orderGateway = orderGateway;
    }

    @Tool(description = "Look up the status of an order that the current user is permitted to view")
    OrderStatus getOrderStatus(
            @ToolParam(description = "Order ID to look up") String orderId,
            ToolContext toolContext) {

        Object value = toolContext.getContext().get("principalId");
        if (!(value instanceof String principalId) || principalId.isBlank()) {
            throw new AccessDeniedException("Missing authenticated user identity");
        }

        return orderGateway.findStatus(orderId, principalId);
    }
}
```

The application registers `OrderTools` with `ChatClient` using Spring AI's tool mechanism:

```java
String answer = chatClient.prompt()
        .user(question)
        .tools(orderTools)
        .toolContext(Map.of("principalId", authenticatedPrincipalId))
        .call()
        .content();
```

This example illustrates the boundary between tools and business services; `OrderStatus`, exceptions, imports, and `WebClient` configuration must be provided by your project. `authenticatedPrincipalId` must come from the application's authenticated security context. Never take identity or permissions from parameters generated by the model. The order service must still verify access rights on the record.

In this example, `X-Principal-Id` only forwards user context over an already authenticated service-to-service connection; the header itself is not proof of identity. In production, authenticate the calling application using OAuth2 client credentials, mTLS, or an equivalent service-to-service mechanism. The target service only trusts principal metadata from an authenticated caller and still checks permissions on the order itself.

With `local` or `test`, Spring creates `StubOrderGateway`; with `prod`, Spring creates `HttpOrderGateway`. Do not activate multiple environment profiles simultaneously. If two implementations are registered without a qualifier, the application will normally fail because it cannot choose a unique `OrderGateway` bean; this is a startup failure that should be caught early. You can add a startup configuration check to reject invalid profile combinations.

Crucially, tests exercise the exact same `OrderTools` class, schema, and `ToolContext` validation as production. Only the adapter behind the interface is swapped for a stubbed implementation. As a result, tests validate orchestration and validation logic without sending requests to live systems.

## 4. Isolating data for RAG and ChatMemory

RAG and conversation memory are frequently overlooked during environment design. Even when they do not execute transactions directly, they can leak data from one environment into another via prompts sent to the model.

**For RAG and vector stores:**

- Use a separate collection/index or instance for tests. If the platform only supports namespaces, confirm that namespaces enforce independent authorization and credentials; merely changing a collection name in code does not stop an account with broad privileges from reading all data.
- Load synthetic documents, sample data, or anonymized data. Do not copy an entire production document set into a test environment without proper approval and data protection controls.
- Separate access keys and index update policies. Test document ingestion jobs must not have permission to delete or update production indexes.
- Test both missing-document cases and cases where a user lacks permission to read a document. Never allow retrieved content to grant tool invocation privileges on its own.

**For ChatMemory:**

- Separate the database/schema, or at minimum separate tables and namespaces with distinct permissions. Conversation IDs must be generated and validated on the application side.
- Use a test database account with privileges restricted to the test storage area. Never give a test application a production connection string on the excuse that it only writes to a different prefix.
- Clean up data after tests or set short retention periods. Avoid storing tokens, secrets, unnecessary personal data, and tool payloads containing sensitive data.
- Test two independent conversations to ensure histories do not mix. Also test missing-memory scenarios so the application does not accidentally retrieve another conversation.

If RAG or ChatMemory is provided through an MCP resource or a remote service, that service's endpoint and credentials must also be separated. A test MCP server can serve mocked data; never configure a test MCP client to connect to a production server just to save environment setup effort.

## 5. Separating MCP and allowed tool lists

MCP enables an application to connect to servers exposing tools, resources, or prompts. An MCP client in a test environment can discover tools and supply their callbacks into the `ChatClient` flow. If the client mistakenly uses a production endpoint, a test run could invoke a real tool with test arguments.

Apply the following principles:

1. **Every environment has its own endpoint.** Local/test uses a locally running MCP server, a mock server, or a dedicated sandbox. Production receives its endpoint strictly from production deployment configuration.
2. **Allowlist tools per task.** Only include necessary tools in `ToolCallbackProvider` or the request's callback list. Do not automatically expose every tool returned by the server if the application does not need them.
3. **Separate credentials and scopes.** Tokens for a test MCP client only have access to test resources. Never reuse production tokens in test configuration files or pipelines.
4. **Bound impact.** Configure timeouts, result size limits, and iteration limits. Tools capable of writing data should use fixtures, sandboxes, or stubbed implementations in tests.
5. **Verify servers before use.** Verify server identity, transport, certificates, or an appropriate authentication mechanism. Never treat tool names and descriptions returned by a server as proof that the server is trustworthy.

For example, the test environment can disable remote MCP and register stubbed tools in the application. A separate contract test can spin up a test MCP server to confirm the client discovers the expected tool names, schemas, and outputs. Testing against a production MCP server is unnecessary for contract verification.

When integrating MCP tools into Spring AI, callbacks from the MCP client can be passed to `ChatClient` alongside internal callbacks. How `McpSyncClient`, `McpAsyncClient`, providers, and transports are initialized varies by Spring AI version and starter; pin your version and consult the corresponding API docs. Regardless of the API used, endpoints and tool lists must come from environment configuration—never allow model-generated content to alter server addresses or credentials.

## 6. Managing API keys and access permissions

The test environment needs distinct identities for each integrated system. An AI API key used for testing should not share the same project, quota, or data access permissions as a production key. Likewise, accounts for business tools, vector stores, MCP clients, databases, and message brokers need least-privilege access.

Practical rules:

- Never commit API keys, access tokens, passwords, or private keys to Git, including in `application-test.yml` or sample `.env` files containing real values.
- Use environment variables, a secret manager, or the deployment platform's secret injection mechanism. Sample files should contain only variable names and dummy values.
- Use test credentials that can be revoked independently. If a key leaks, revoking it will not disrupt production.
- Scope permissions strictly to the task. Lookup tools only need read permissions; request-creation tools only need permission to create allowed request types.
- Do not put secrets into prompts, `ToolContext` when tools do not need them, conversation history, or logs. `ToolContext` is for passing trusted per-execution data, not a secret vault.
- Configure quotas and billing alerts on the test AI project. For automated tests, prefer mocking `ChatModel` or using a fake model to avoid calling providers on every run.

A pipeline can use separate secret stores for test and production. Read access to production secrets should be granted only to production workloads; a CI runner should not be able to fetch production secrets merely because it runs tests.

## 7. Preventing accidental connections to production

Configuration separation must be reinforced with infrastructure-level controls. Even if an environment variable is misconfigured, networking and credentials must still prevent a test application from reaching production systems.

- **Network policy:** test runners and workloads may only connect to test databases, APIs, brokers, vector stores, and MCP servers. Block egress to production address ranges or endpoints whenever possible.
- **DNS and endpoints:** use distinct, environment-identifiable hostnames. Do not share a single hostname and rely on an application-selected path or parameter to distinguish test from prod.
- **Identity:** test accounts must not have privileges on production projects, subscriptions, databases, or tenants. Separate read permissions as well, because readable data can still enter prompts or logs.
- **Data:** prefer synthetic data. If anonymized copied data must be used, establish re-identification checks, access restrictions, and retention limits.
- **External side effects:** emails, SMS, webhooks, payments, and notifications in tests should be routed to test inboxes, phone numbers, endpoints, or sandboxes. Never let a test send real notifications to customers.
- **Observability:** logs and traces should record environment, tool name, duration, correlation ID, and execution status. Mask sensitive data and do not log full prompts or tool outputs by default.

Specifically for write tools, add application-layer confirmation or approval mechanisms. Even when the model successfully requests a tool call, the business service must still verify permissions, state, and preconditions before executing the action.

## 8. Layer-by-layer testing strategy

Not every test needs to call a live model or hit every service. Splitting tests by goal helps catch configuration mistakes quickly and keeps the test environment safe.

| Test layer | Components used | What to verify |
| --- | --- | --- |
| Unit test | Tool class, fake gateway, fixture data | Schema/validation, invalid parameter handling, authorization, and tool output |
| Application integration test | Spring context with `test` profile, stubbed adapter, mock model | Correct profile beans, registered callbacks, orchestration of results and errors |
| Contract test | Test MCP server or sandbox API | Endpoint, schema, data types, timeouts, and error mapping |
| RAG/Memory integration test | Dedicated test vector store and memory | Data partitioning, retrieval, conversation restoration, and data cleanup |
| Acceptance test | Full application in an isolated staging environment | End-to-end user flow, permissions, logs, retries, and business side effects |

Example verifying application startup with the test profile:

```java
@SpringBootTest
@ActiveProfiles("test")
class ToolCallingEnvironmentTest {

    @Autowired
    OrderGateway orderGateway;

    @Test
    void testProfileUsesStubOrderGateway() {
        OrderStatus status =
                orderGateway.findStatus("TEST-100", "test-user");

        assertThat(status.status()).isEqualTo("IN_TRANSIT");
    }
}
```

This test illustrates that the `test` profile uses fixed data from `StubOrderGateway`. The record accessor name in the assertion must match your project's `OrderStatus` type. You can add a configuration check to verify that no production HTTP client bean exists in the test application context.

For multi-turn tool calling flows, include an integration scenario verifying these steps:

1. A user asks about a test order. The model or fake model emits a request to call `getOrderStatus` with an order ID from the fixture.
2. The application authenticates the user, passes a trusted `principalId` via `ToolContext`, and invokes the tool.
3. The tool calls `StubOrderGateway`; the test verifies no outbound HTTP request was made.
4. The tool result is fed back into the message chain so the model produces an answer.
5. If the user requests creating a transaction, the write tool must verify permissions and preconditions. The test confirms only the sandbox adapter receives the command and retries do not create duplicate records.

Beyond happy paths, test missing permissions, invalid order IDs, tool timeouts, disconnected MCP servers, empty RAG results, missing memory history, and errors while saving results. Each case must yield a deterministic outcome and never silently fall back to a production endpoint.

## 9. Pre-test checklist

Before running integration or acceptance tests, verify the following items:

- [ ] Active profile is `test` or the designated sandbox profile.
- [ ] Selected business adapter is fake/stub or sandbox, not the production adapter.
- [ ] No production API keys, database credentials, or tokens exist in the runner environment.
- [ ] Test AI API uses a separate project/key, or the model is mocked for tests that do not need a provider call.
- [ ] RAG collection and ChatMemory namespace/database are isolated test spaces.
- [ ] MCP client points to a test server or is disabled; the tool allowlist contains only functions needed for testing.
- [ ] Databases, queues, buckets, webhooks, and notification services are all test resources.
- [ ] Network policy blocks test runners from reaching production endpoints.
- [ ] Test data is synthetic or processed according to data governance policy.
- [ ] Logs contain no secrets, sensitive prompts, or unnecessary tool payloads.
- [ ] Tests include data cleanup and leave no unintended side effects.

Environment separation is only complete when application configuration, adapters, credentials, data, and networking all point to the same environment's resources. Once in place, the team can test Spring AI schemas, callbacks, multi-turn orchestration, permissions, and error handling repeatably, while production remains protected by independent access boundaries.
