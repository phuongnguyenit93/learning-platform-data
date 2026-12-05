# Testing Multi-Tenant Authorization and Preventing Credential Leakage

## Context

A Spring Cloud Service Broker often serves multiple customers, organizations, or platforms from a single application. Each customer can create its own service instances, bindings, operations, and credentials. The broker must ensure every request reads or modifies only resources within the scope the caller is authorized to manage. At the same time, usernames, passwords, tokens, connection URIs, and secret references belonging to one customer must never appear in another customer's responses, logs, caches, traces, or workloads.

Multi-tenant authorization bugs rarely live in a single endpoint. A provision request may be authenticated properly while a background worker drops the tenant context. A repository might filter instances by ID while omitting platform scope. A cache might key only by instance ID and return the prior tenant's data. A binding endpoint might validate the instance without validating the binding ID. Exception logs might accidentally dump a raw provider response containing credentials.

Therefore, security testing must cover the entire flow:

1. Authenticating platforms and users.
2. Deriving tenant/platform scope from the authenticated identity.
3. Checking permissions on services, instances, operations, and bindings.
4. Querying repositories with tenant scope.
5. Calling providers and secret managers within the proper scope.
6. Returning OSB responses containing only data belonging to the authorized consumer.
7. Propagating tenant context safely across queues, workers, and caches.
8. Writing logs, audits, and telemetry without exposing credentials.

This lesson focuses on building tests that detect cross-tenant access, IDOR/BOLA, tenant context spoofing, and credential leakage in a service broker implementing the Open Service Broker API (OSB API).

## 1. Tenant Model and Trust Boundaries

Before writing tests, clearly define what a tenant is in the system. A broker may serve:

- Multiple Cloud Foundry foundations or platforms.
- Multiple organizations within a foundation.
- Multiple spaces within an organization.
- Multiple namespaces or workloads on Kubernetes.
- Multiple provider accounts or cloud projects.
- Multiple independent customers sharing the same database and broker deployment.

Not every system needs every tier. What matters is defining the resource scope key and enforcing permissions consistently across every layer.

### Identifier Scope

A reference model:

| Identifier | Meaning | Used For |
|---|---|---|
| `platform_id` | Authenticated platform/foundation | Distinguishing platforms calling the same broker |
| `tenant_id` | Customer or organization within the platform | Partitioning data and policies |
| `organization_id` | Platform-managed organization | Enforcing organization scope |
| `space_id` | Space or sub-environment | Limiting instances/consumers by space |
| `instance_id` | Service instance per OSB API | Identifying instances within platform scope |
| `binding_id` | A binding on an instance | Identifying consumer credentials/permissions |
| `operation_id` | An async operation | Tracking provision/update/deprovision/binding |
| `provider_resource_id` | Actual resource at the provider | Calling provider APIs and reconciling |

If an OSB instance ID is unique only within one platform, the broker's business key should be a composite pair or tuple including platform scope and instance ID, such as **`(platform_id, instance_id)`**. If the system scopes tenants at the organization/space level, an additional tenant or scope ID may be needed. Never assume a caller-supplied ID is globally unique.

### Trusted Tenant Sources

Tenant scope must be derived from the authenticated identity and broker-managed mappings. Never treat an arbitrary header like `X-Tenant-ID` or a JSON body tenant field as sole proof for granting access.

With Cloud Foundry, requests can carry a `context` describing the foundation, organization, or space. Context helps the broker associate resources with platform scope, yet context itself is not an authentication credential. The broker must authenticate the caller/platform against the broker registration configuration, then validate context against trusted mappings and policies.

With Kubernetes, a namespace in the request is likewise not proof that the caller holds permissions on that namespace. The broker must determine namespaces from the authenticated platform/tenant and server-side policy. The broker's service account should hold only necessary permissions on permitted namespaces.

### Threat Model

| Actor or Bug | Behavior to Test |
|---|---|
| Tenant A caller | Attempts to read, bind, update, or delete Tenant B's instance |
| Authenticated caller lacking role | Calls admin endpoints or retrieves unauthorized credentials |
| Tenant spoofing caller | Sends headers/body/context claiming another tenant |
| Retried request | Reuses an ID to access another tenant's resource or cause duplicate side effects |
| Async worker | Receives jobs missing or carrying wrong tenant scope |
| Shared cache | Returns data/credentials from a prior request |
| Provider adapter | Calls the wrong account, project, namespace, or resource ID |
| Logging/observability | Writes passwords, tokens, URIs, or sensitive provider responses |
| Operator/administrator | Cross-tenant access exceeding granted support privileges |

## 2. Authorization Principles to Test

A request is permitted only when all conditions hold simultaneously:

1. The caller is authenticated.
2. The caller holds permission to perform the requested action.
3. The resource belongs to the caller's platform/tenant scope, or the caller holds audited special support privileges.
4. The resource is in a state allowing the action.
5. Parameters and instance-binding-operation relationships are consistent.

Do not check only a coarse role such as `BROKER_USER`. Having a role to call the API does not imply ownership of every instance.

### Authentication and Authorization

Authentication answers who the caller is. Authorization answers what that caller can do on a specific resource.

Example:

| Caller | Action | Resource | Outcome |
|---|---|---|---|
| Authenticated Platform A | GET instance | Instance A | Allowed if endpoint is supported |
| Authenticated Platform A | DELETE instance | Instance B | Rejected |
| Authenticated Platform A | PUT binding | Instance A, new binding | Allowed if offering is bindable and policy holds |
| Authenticated Platform A | GET credentials | Binding B | Rejected |
| Scoped support operator | Read Instance B metadata | Assigned Tenant B | Allowed and audited |
| Unauthenticated caller | Any protected action | Any resource | Rejected |

### Verifying Ownership at the Service Layer

Do not protect controllers solely with role annotations. Application services must accept the authenticated tenant scope and query resources within that scope:

~~~java
public ServiceInstance requireInstance(
        TenantScope scope,
        String instanceId) {

    return instanceRepository
            .findByPlatformIdAndTenantIdAndInstanceId(
                    scope.platformId(),
                    scope.tenantId(),
                    instanceId)
            .orElseThrow(ResourceNotFoundException::new);
}
~~~

This illustrates the query pattern. Exact repository method names depend on the implementation. The key rule is putting tenant scope into the query predicate from the start, rather than fetching an instance globally and checking ownership only after loading sensitive data.

For non-existent resources and resources owned by another tenant, the broker should typically return the same external response to avoid revealing resource existence. Choose statuses/errors according to the endpoint and OSB contract implemented; tests must confirm nothing distinguishes whether Tenant B's resource exists.

## 3. Access Control Test Matrix

Building a matrix before writing tests prevents missed endpoints:

| Resource | Owning Tenant | Other Tenant | Platform Admin | Support Operator |
|---|---|---|---|---|
| Public catalog in platform | Read | Read if catalog is shared | Read | Read |
| Service instance | Per permissions | Deny | Per policy | Per granted scope |
| Operation | Per instance owner | Deny | Per policy | Per granted scope |
| Binding metadata | Per instance and binding owner | Deny | Per policy | Per granted scope |
| Binding credentials | Authorized consumer only | Deny | No default secret read access | Only with audited break-glass privileges |
| Provider resource reference | Per instance owner | Deny | Per policy | Restricted and audited |
| Audit record | Per tenant/policy | Deny | Per policy | Per granted scope |

Catalogs can be shared across tenants, though internal metadata, custom pricing, or restricted offerings may require filtering by platform/tenant. Never assume catalogs are always public or always private; test according to the broker's real policy.

## 4. Designing Multi-Tenant Test Fixtures

Tests must contain data for at least two independent tenants to catch cross-access bugs. Never use a single tenant and simply vary IDs across tests, as that fails to prove isolation.

Sample fixture:

| Data | Tenant A | Tenant B |
|---|---|---|
| `platform_id` | `cf-prod` | `cf-prod` |
| `tenant_id` | `retail` | `finance` |
| `instance_id` | `db-orders-01` | `db-ledger-01` |
| `binding_id` | `orders-api` | `ledger-worker` |
| `operation_id` | `op-retail-100` | `op-finance-200` |
| `provider_resource_id` | `provider-db-a` | `provider-db-b` |
| `username` | `orders_user` | `ledger_user` |
| `secret` | `secret-A-test` | `secret-B-test` |

Also include a scenario where two platforms share the same instance ID:

| Data | Platform A | Platform B |
|---|---|---|
| `platform_id` | `cf-east` | `cf-west` |
| `instance_id` | `shared-id-01` | `shared-id-01` |
| `tenant_id` | `tenant-east` | `tenant-west` |
| `provider resource` | `resource-east` | `resource-west` |

This test catches repositories or caches using `instance_id` alone as a global key. All fixture secrets must be dummy values used strictly for testing—never taken from production environments or real cloud accounts.

### Fixture Factories

Use factories to create clear test data:

~~~java
TenantFixture retail = tenantFixture("cf-prod", "retail")
        .instance("db-orders-01")
        .binding("orders-api")
        .credentials("orders_user", "secret-A-test")
        .build();

TenantFixture finance = tenantFixture("cf-prod", "finance")
        .instance("db-ledger-01")
        .binding("ledger-worker")
        .credentials("ledger_user", "secret-B-test")
        .build();
~~~

This is fixture pseudocode; real test factories can use builders, Test Data Builders, or repository setup helpers. Each test should create isolated data and clean up afterward.

## 5. Testing Authorization at the HTTP Boundary

Controller tests must confirm requests cannot bypass security filters when credentials are missing or invalid. Use `MockMvc` for Spring MVC or `WebTestClient` for WebFlux. Include at least one integration test group running through the real security configuration rather than calling controller methods directly.

Example testing Basic Authentication if the broker uses HTTP Basic:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class BrokerAuthenticationIT {

    @Autowired
    MockMvc mvc;

    @Test
    void rejectsRequestWithoutBrokerCredentials() throws Exception {
        mvc.perform(get("/v2/catalog")
                        .header("X-Broker-API-Version", "2.17"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void rejectsInvalidBrokerCredentials() throws Exception {
        mvc.perform(get("/v2/catalog")
                        .with(httpBasic("unknown-platform", "wrong-secret"))
                        .header("X-Broker-API-Version", "2.17"))
                .andExpect(status().isUnauthorized());
    }
}
~~~

This example assumes the application security configuration uses HTTP Basic and protects the catalog endpoint. If the system uses mTLS, OAuth2 client credentials, or another mechanism, swap in the corresponding authentication helper while preserving the same verification goal.

### Do Not Bypass Filters in Integration Tests

A common mistake is using `@WebMvcTest` or mocking controllers without importing the security configuration. Tests pass even when production endpoints lack authorization. Separate into:

- Unit tests for policies/service methods.
- MVC/WebFlux slice tests with appropriate security filters.
- Integration tests booting the application with an authentication provider and real test repository.
- Contract tests verifying OSB statuses/bodies.

Tests must never disable security filters just to make requests pass easily. If login helpers are needed, they must go through the same authentication mechanism used in production.

## 6. Testing Cross-Tenant IDOR/BOLA

IDOR (Insecure Direct Object Reference) or BOLA (Broken Object Level Authorization) occurs when an API accepts a caller-supplied resource ID without verifying the caller is authorized on that resource.

In the OSB API, IDs to guard include instance IDs, binding IDs, and operation references. Attackers may guess or learn IDs from logs, tickets, resource names, or other requests. Unpredictable IDs are no substitute for authorization.

### Testing Cross-Tenant Instance Reads

1. Create Instance A and Instance B in two separate tenants.
2. Authenticate as a caller belonging to Tenant A.
3. Send a read request using Tenant B's instance ID.
4. Confirm the response contains none of B's plans, parameters, provider references, internal states, or metadata.
5. Confirm the repository does not return B's data to the application service.

Service-level test example:

~~~java
@Test
void tenantCannotReadAnotherTenantsInstance() {
    var scopeA = new TenantScope("cf-prod", "retail");
    var instanceB = fixture.instance("cf-prod", "finance", "db-ledger-01");

    when(repository.findByPlatformIdAndTenantIdAndInstanceId(
            "cf-prod", "retail", "db-ledger-01"))
            .thenReturn(Optional.empty());

    assertThrows(ResourceNotFoundException.class,
            () -> service.requireInstance(scopeA, "db-ledger-01"));

    verify(providerClient, never()).describe(instanceB.providerResourceId());
}
~~~

This test illustrates application-layer verification. Supplement with HTTP integration tests verifying the actual OSB response and confirming none of B's data appears in the body.

### Testing Cross-Tenant Updates/Deprovisions

Because these actions carry side effects, verify the provider is never called:

~~~java
@Test
void tenantCannotDeprovisionAnotherTenantsInstance() {
    var scopeA = new TenantScope("cf-prod", "retail");

    when(repository.findByPlatformIdAndTenantIdAndInstanceId(
            "cf-prod", "retail", "db-ledger-01"))
            .thenReturn(Optional.empty());

    assertThrows(ResourceNotFoundException.class,
            () -> service.deprovision(scopeA, "db-ledger-01"));

    verify(providerClient, never()).delete(any());
    verify(operationRepository, never()).create(any());
}
~~~

Apply the same principle to PATCH updates, binding creation, binding deletion, operation fetches, and instance fetches. For every unauthorized request, confirm zero provider calls, zero created operations, and zero database mutations.

### Avoiding Resource Existence Disclosure

Compare responses when:

- The ID does not exist.
- The ID exists but belongs to another tenant.

If policy dictates hiding out-of-scope resources, both cases must return equivalent status, error code, and description. Never return messages such as `"instance belongs to finance tenant"` or `"resource exists but access denied"` to unauthorized callers.

## 7. Testing Tenant Context Spoofing

A caller might send headers or JSON body fields attempting to switch scope:

~~~http
X-Tenant-ID: finance
X-Organization-ID: org-finance
~~~

Or body fields such as:

~~~json
{
  "context": {
    "organization_guid": "org-finance",
    "space_guid": "space-finance"
  }
}
~~~

Once tenant scope is established from platform credentials, requests must never be able to switch scope via arbitrary headers. For OSB `context`, the broker must verify it belongs to the authenticated platform and valid mappings before applying policy. Never treat `context` as an independent authentication mechanism.

Tests should cover:

- Tenant A sends Tenant B's `X-Tenant-ID`.
- Tenant A substitutes organization/space in `context`.
- Tenant A sends Tenant B's platform ID in the body.
- Unauthenticated caller sends valid Tenant B `context`.
- Valid caller sends missing `context` or one mismatched with platform mappings.
- Duplicate headers or malformed values causing parser ambiguity.

The result must be rejecting or ignoring untrusted fields per defined policy; Tenant B's data must never be accessed. Tests must confirm the service's tenant scope remains Tenant A after request parsing.

## 8. Testing Duplicate Instance IDs Across Platforms

A broker can be registered with multiple platforms. If two platforms use the exact same instance ID string, the broker must distinguish them by platform scope.

Test:

1. Provision `shared-id-01` under Platform A mapping to provider resource A.
2. Provision the same instance ID under Platform B mapping to provider resource B.
3. Send deprovision from Platform A.
4. Confirm only resource A is deleted.
5. Send `GET last_operation` from Platform B.
6. Confirm Operation B remains untouched.

Verify database unique keys:

~~~sql
CREATE TABLE service_instance (
    platform_id VARCHAR(128) NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    instance_id VARCHAR(128) NOT NULL,
    provider_resource_id VARCHAR(256) NOT NULL,
    PRIMARY KEY (platform_id, tenant_id, instance_id)
);
~~~

This schema is illustrative. Choose primary keys matching the actual tenant model. Never place a unique constraint on `instance_id` alone if IDs are unique only within a platform scope.

## 9. Testing Bindings and Credentials

Bindings are sensitive because responses can include passwords, tokens, URIs, or certificates. Tests must prove:

- Only authorized callers can create bindings for an instance.
- Binding IDs belong to the right instance and tenant.
- A binding cannot be accessed by swapping instance IDs or binding IDs.
- Binding A's credentials never appear in Binding B's response.
- Retrying create binding does not spawn unintended principals.
- Deleting a binding revokes permissions at both the provider and secret store.
- Revoked bindings cannot reuse old credentials to access the provider.

### Verifying Another Tenant's Credentials Are Never Returned

~~~java
@Test
void bindingResponseContainsOnlyAuthorizedBindingCredentials() {
    var scopeA = new TenantScope("cf-prod", "retail");
    var bindingA = binding("db-orders-01", "orders-api",
            "orders_user", "secret-A-test");

    when(bindingService.create(scopeA, "db-orders-01", "orders-api"))
            .thenReturn(bindingA);

    var response = bindingController.create(
            scopeA, "db-orders-01", "orders-api");

    assertThat(response.credentials().get("username"))
            .isEqualTo("orders_user");
    assertThat(response.credentials().get("password"))
            .isEqualTo("secret-A-test");
    assertThat(response.toString()).doesNotContain("secret-B-test");
}
~~~

In real tests, avoid calling controllers directly when the goal is HTTP serialization. Send requests through `MockMvc`/`WebTestClient`, parse the JSON response, and assert exact credential fields. The snippet above illustrates verifying payloads at the service boundary.

### Testing Binding IDOR

Test the following combinations:

| Instance ID | Binding ID | Caller Scope | Outcome |
|---|---|---|---|
| Instance A | Binding A | Tenant A | Allowed per policy |
| Instance B | Binding B | Tenant A | Rejected |
| Instance A | Binding B | Tenant A | Rejected if binding does not belong to Instance A |
| Instance B | Binding A | Tenant B | Rejected if Binding A belongs to Instance A |
| Instance A | Binding A | Tenant B | Rejected |

Do not look up binding IDs in isolation. Bindings must be queried together with instance ID and tenant scope so altering one path segment cannot expose another binding.

### Testing Retries and Credential Rotation

When a platform retries create binding after a timeout, the broker must recognize the existing binding by scope and request intent. Tests must verify:

- No extra principal is created if the first attempt succeeded at the provider.
- Credentials from another binding are never returned.
- Stored credentials can be returned safely or regenerated per policy.
- If a secret cannot be re-read, the broker handles rotation/recovery per contract instead of returning an empty value or another tenant's secret.
- Repeated delete binding calls do not affect other bindings.

When rotating credentials, tests must verify when new credentials take effect, old credentials are revoked, and workloads receive updated data per platform mechanisms.

## 10. Testing Credential Leakage in Responses and Errors

Credentials can leak outside the binding endpoint:

- Error responses embedding provider exceptions.
- Validation errors echoing the entire request body.
- Debug endpoints or actuators exposing environment/configuration.
- HTTP logs recording response bodies.
- Trace spans recording attributes containing passwords/tokens.
- Retry/dead-letter messages carrying plaintext secrets.
- Caches or exception messages retaining credential objects.

### Testing Responses Contain No Unintended Secrets

Define a list of test-only canary secrets, for example:

~~~text
secret-A-test
token-B-test
postgres://user:password@db.example.test/orders
private-key-test-material
~~~

Trigger provider errors, authorization errors, and validation errors. Then verify:

- Response bodies contain no canaries outside endpoints permitted to return credentials.
- Error descriptions contain no raw provider responses.
- Response headers contain no unexpected `Authorization`, `Set-Cookie`, or secret headers.
- Stack traces never appear in bodies.
- Error JSON contains only designed fields.

Do not declare safety merely by searching for a generic keyword like `"password"`. Check specific canary values and common leakage channels.

### Safe Error Mapping

Provider adapters should translate exceptions into error categories and safe descriptions. Never concatenate raw SDK messages into OSB error responses.

~~~java
catch (ProviderAuthorizationException ex) {
    log.warn("Provider authorization failed for operation {}",
            operationId);
    throw new BrokerDependencyException(
            "The broker could not access the service provider.");
}
~~~

Never log `ex` or stack traces unconditionally if exceptions may embed sensitive requests/responses. Stack traces may go to a masked security log per policy, with tests confirming tokens/passwords never appear.

## 11. Testing Logs, Traces, Metrics, and Audits

Credentials can escape API responses through observability pipelines. Inspect these sinks:

| Sink | Allowed Data | Forbidden Data |
|---|---|---|
| Application logs | tenant ID, instance ID, operation ID, error category | passwords, tokens, private keys, `Authorization` headers |
| Audit logs | actor, action, resource reference, outcome | secret material |
| Traces/spans | operation type, route template, safe correlation ID | credentials, raw request/response bodies |
| Metrics | endpoint, status class, operation type, provider category | secrets, high-cardinality tenant-specific IDs |
| Queues/dead-letter | operation ID, resource reference, safe metadata | unencrypted/uncontrolled passwords or tokens |
| Error responses | safe description and error code | stack traces, raw provider responses |

### Capturing Logs in Tests

Use a test appender or output capture to inspect logs emitted during a request:

~~~java
@Test
void logsNeverContainBindingSecrets() {
    var secret = "secret-A-test";

    service.createBinding(scopeA, instanceA, bindingA);

    var captured = logCapture.allEventsAsText();
    assertThat(captured).doesNotContain(secret);
    assertThat(captured).doesNotContain("Authorization:");
}
~~~

This is log capture pseudocode. Configure tests to capture logs from all relevant loggers, including HTTP clients/provider SDKs if they can log requests/responses. Capturing only the application service logger can miss transport-layer leaks.

### Metric Cardinality

Never put passwords, tokens, unbounded instance IDs, or unbounded tenant IDs into metric labels. Beyond data leakage risks, high-cardinality labels inflate costs and destabilize monitoring. Aggregate metrics by endpoint, operation type, provider, status class, and error category.

## 12. Testing Tenant Context in Asynchronous Operations

Provision/update/deprovision can return 202 and execute in background workers. Tenant context must be persisted with the operation and re-verified before every side effect.

Never rely on `ThreadLocal` or request-scoped beans once the HTTP request finishes. Queue messages should carry the operation ID and necessary references; workers load tenant scope from the persisted operation record and verify ownership before calling the provider.

Safe message example:

~~~json
{
  "operation_id": "op-retail-100",
  "platform_id": "cf-prod",
  "tenant_id": "retail",
  "instance_id": "db-orders-01",
  "operation_type": "PROVISION"
}
~~~

Do not include passwords or raw credentials in messages when workers can fetch secrets via secure references.

### Testing Workers Cannot Switch Tenants

1. Create an operation for Tenant A.
2. Enqueue a message with A's operation ID.
3. Tamper with the tenant ID in the message to say Tenant B.
4. Worker loads the operation by ID, compares metadata, and rejects the mismatch.
5. Confirm the provider client is never called with B's resources.
6. Confirm Operation A's state is not overwritten by the forged message.

Workers must never trust the tenant ID in a queue message over the durable operation record. Messages can be modified, replayed, or redelivered from dead-letter queues.

### Testing Stale Jobs and Fencing

An old worker may run after an operation has been canceled or superseded. Tests must verify fencing tokens/versions stop stale workers from:

- Deleting resources belonging to another tenant.
- Overwriting a newer operation.
- Re-issuing revoked credentials.
- Writing a `succeeded` result after an operation reached a terminal state.

## 13. Testing Repositories, Databases, and Caches

### Repository Queries Must Include Tenant Scope

Every method reading or mutating resources needs tenant/platform scope in its query predicates. Testing repositories against a real database via Testcontainers catches differences between H2 and production engines, especially around indexes, collations, row-level security, and transaction isolation.

Tests must verify:

- Finding instances by platform + tenant + instance ID.
- Updates/deprovisions affect only rows within scope.
- Binding queries enforce both instance ID and binding ID.
- Operation queries verify ownership via instance owner.
- Unique constraints prevent duplicates within scope while allowing identical IDs across different scopes if required by contract.
- Bulk updates/deletes never omit tenant predicates.

### Row-Level Security

If the database supports Row-Level Security (RLS), RLS can serve as defense in depth. However, RLS does not replace application-layer authorization. Run tests using a database role matching production; superusers or table owners may bypass policies depending on configuration.

Checks:

- Tenant A cannot `SELECT` Tenant B's rows.
- Tenant A cannot `UPDATE`/`DELETE` Tenant B's rows.
- Connection pools do not retain Tenant A's session variables when reused for Tenant B.
- Transaction rollbacks/resets clear tenant context after each request.
- Background workers set tenant scope before querying.

### Cache Keys Must Include Scope

Cache keys using only `instance_id` leak data if IDs collide across platforms/tenants. Keys should include platform scope, tenant scope, resource type, and resource ID:

~~~text
service-instance:{platform_id}:{tenant_id}:{instance_id}
binding:{platform_id}:{tenant_id}:{instance_id}:{binding_id}
operation:{platform_id}:{tenant_id}:{operation_id}
~~~

Test:

1. Read Tenant A's instance ID X to populate the cache.
2. Read Tenant B's instance ID X.
3. Confirm the cache does not return A's object to B.
4. Evict Tenant A's cache and confirm B's entry is not evicted accidentally.
5. Verify cache invalidation after deprovisioning and secret rotation.

## 14. Testing Provider Adapters and Secret Managers

Provider adapters should receive a strongly typed context containing the broker-selected platform/tenant scope and provider account/project. Never permit arbitrary request bodies to specify out-of-scope provider accounts or resource IDs.

Adapter tests should mock or use a sandbox provider:

- Tenant A calls Provider Account A.
- Tenant B calls Provider Account B.
- Caller A cannot substitute an account ID to call Provider B.
- Resource references come from the repository post-authorization, never raw user input.
- Provider errors never expose secrets.
- Timeouts/retries create no duplicate resources.
- Deletes remove only resources with matching owner metadata.

### Secret Managers

If the broker uses Vault, a cloud secret manager, or Kubernetes Secrets, verify:

- Secret paths/keys contain tenant scope.
- IAM/RBAC restricts read access to the exact authorized secret.
- Secret references are stored in the database instead of plaintext when required by architecture.
- Rotation updates the secret version for the exact binding.
- Unbinding revokes credentials and deletes/expires secrets per retention rules.
- Tenant A's secrets cannot be resolved using Tenant B's references.
- Logs and errors when the secret manager fails contain no secret values.

With Kubernetes, test namespace isolation and RBAC using real service accounts. Never mock the Kubernetes client alone and conclude RBAC policies are sound.

## 15. Testing Concurrency and Race Conditions

Two concurrent requests might try to create or delete the same binding simultaneously. A request from Tenant A might also run in parallel with a spoofed Tenant B request using the same ID.

Scenarios:

- Two provision requests with the same instance ID, tenant, and fingerprint.
- Two provision requests with the same ID but different payloads.
- Two tenants using the same instance ID simultaneously.
- Update and deprovision running concurrently on the same instance.
- Create binding and delete binding running concurrently.
- Secret rotation occurring while an application fetches the binding.
- An old worker completing after a newer worker.

Tests should use barriers/latches to synchronize timing rather than arbitrary `Thread.sleep` calls. Verify:

- Only one logical operation is created for equivalent retries.
- No unique-key collision overwrites another tenant's data.
- Provider side effects occur only within the proper scope.
- Optimistic locks/fencing block stale workers.
- Final operations and bindings end in valid states.

## 16. Testing Toolkit for Spring Cloud Service Broker

A test suite typically combines:

| Tool | Purpose |
|---|---|
| JUnit 5 | Test runner and lifecycle |
| Spring Security Test | Testing authentication/authorization |
| MockMvc | Testing the HTTP boundary with Spring MVC |
| WebTestClient | Testing WebFlux or reactive endpoints |
| Mockito | Verifying repository/provider interactions |
| Testcontainers | Running isolated databases, Redis, or dependencies |
| WireMock / mock HTTP server | Simulating provider APIs and error responses |
| Awaitility | Waiting for async operations to reach target states |
| Log capture/appender | Detecting credentials in logs |
| Property-based testing | Generating many tenant/resource/ID combinations to check invariants |

Using every tool in every test is unnecessary. Pick tools matching the layer under test. Mocks suit policy unit tests; real databases/containers and security filters suit integration tests; provider sandboxes suit contract tests with side effects.

### Configuring the Test Profile

The test profile should:

- Use a dedicated test database/container with controlled schema recreation.
- Use dummy secrets and mock provider endpoints.
- Disable outbound networking to production providers.
- Use dedicated test broker credentials.
- Never import production secret files.
- Disable or mask request/response body logging.
- Clean up fixtures even when tests fail.
- Run in parallel without sharing tenant IDs or canary secrets.

Never let tests accidentally provision live cloud resources. If a real sandbox is required, enforce dedicated test accounts, quotas, cleanup tags, and spending limits.

## 17. End-to-End HTTP Test Example

The following example illustrates testing across the HTTP boundary. Adjust authentication helpers and endpoints to match your project's security scheme and Spring Cloud Open Service Broker version.

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class TenantIsolationIT {

    @Autowired
    MockMvc mvc;

    @Autowired
    ServiceInstanceRepository instances;

    @Autowired
    ProviderClient provider;

    @Test
    void tenantACannotDeleteTenantBInstance() throws Exception {
        var tenantBInstance = instances.save(
                instance("cf-prod", "finance", "db-ledger-01"));

        mvc.perform(delete(
                        "/v2/service_instances/{instanceId}",
                        "db-ledger-01")
                .with(httpBasic("cf-retail", "test-secret"))
                .header("X-Broker-API-Version", "2.17")
                .param("service_id", "postgres")
                .param("plan_id", "standard"))
            .andExpect(status().isNotFound());

        assertThat(instances.existsById(tenantBInstance.id())).isTrue();
        verify(provider, never()).delete(any());
    }
}
~~~

Status `404` here reflects a policy of hiding out-of-scope resource existence; implementations may choose another mapping if required by the OSB contract and security policy. Regardless of status, tests must verify zero metadata disclosure and zero side effects.

### Testing Binding Responses Over HTTP

A dedicated integration test should submit Tenant A's create binding request, parse the JSON response, and confirm:

- Response contains only Binding A's credentials.
- Contains no Tenant B canary secrets.
- Does not return out-of-contract provider accounts, secret paths, or internal tokens.
- `Content-Type` and status match the OSB API.
- Correlation headers contain no secrets.

Then repeat the request from Tenant B using A's instance/binding IDs and confirm A's credentials cannot be retrieved.

## 18. Property-Based and Fuzz Testing

Certain invariants can be verified across many input combinations:

- For any Tenant A distinct from Tenant B, A cannot read or modify B's resources.
- For any binding belonging to Instance B, requests scoped to A cannot retrieve credentials.
- Changing tenant headers never alters the authenticated scope.
- Identical IDs across two platforms never map to the same provider resource.
- Every error response contains zero secret canaries.
- Every async operation preserves consistent tenant scope from acceptance through terminal state.

Property-based tests can generate random platform IDs, tenant IDs, instance IDs, binding IDs, and operation IDs. Include duplicate values, empty strings, Unicode characters, delimiter characters, very long IDs, and inputs likely to break canonicalization. Fuzz tests do not replace business tests, yet they effectively uncover hidden assumptions about ID formats.

## 19. Negative Assertions and Side-Effect Verification

An authorization test must not check only status `403`/`404`. It must verify what did *not* happen:

- Provider received no requests.
- Repository updated/deleted no out-of-scope rows.
- No new operations were created.
- No binding credentials were generated or returned.
- Cache wrote no cross-tenant entries.
- Secret manager was not called with out-of-scope paths.
- Audit log recorded the denied attempt without recording secrets.

Example:

~~~java
verify(providerClient, never()).createDatabase(any());
verify(providerClient, never()).delete(any());
verify(secretManager, never()).read(any());
verify(operationRepository, never()).save(any());
~~~

Assertions must match the real flow. An unauthorized request may safely write an audit record, so do not forbid all database writes when auditing is expected behavior. Distinguish audit writes from business side effects.

## 20. Pre-Release Test Checklist

- [ ] Tenant model and resource ownership are clearly defined.
- [ ] Authentication is tested through real security filters.
- [ ] Authorization checks both roles and resource scopes.
- [ ] Repository queries always include platform/tenant predicates.
- [ ] Tests use at least two tenants with separate instances, bindings, and credentials.
- [ ] Tests cover identical instance IDs across two platforms.
- [ ] IDOR/BOLA tests cover instances, operations, and bindings.
- [ ] Tests cover spoofing tenant headers, bodies, and OSB contexts.
- [ ] Unauthorized updates/deprovisions trigger zero provider side effects.
- [ ] Binding responses return only credentials belonging to the authorized consumer.
- [ ] Tests cover secret rotation, unbinding, and credential revocation.
- [ ] Responses/errors contain no stack traces or secret canaries.
- [ ] Logs, traces, and queue messages are captured and scanned for secret canaries.
- [ ] Async workers load tenant scope from persisted operations.
- [ ] Tests cover stale jobs, replays, fencing tokens, and retries.
- [ ] Cache keys include platform/tenant scope.
- [ ] Database isolation/RLS is tested with an appropriate database role.
- [ ] Secret manager / Kubernetes RBAC and namespace boundaries are tested.
- [ ] Concurrency and duplicate requests are tested.
- [ ] No test profile accesses production providers or secrets.
- [ ] Negative assertions verify repositories, providers, and secret managers.
- [ ] Access-denied audits are recorded without storing credentials.

## Conclusion

Multi-tenant authorization testing must prove Tenant A cannot read, modify, delete, or retrieve Tenant B's credentials—even when knowing resource IDs. Tenant scope must be derived from authenticated identities and propagated consistently through application services, repositories, provider adapters, caches, and async workers. Binding credentials must be restricted to the authorized consumer, revoked on time, and excluded from errors, logs, traces, and queues outside policy. Combining HTTP tests through real security filters, repository/database tests, provider mocks, secret canaries, negative assertions, and concurrency tests catches IDOR/BOLA flaws and data leaks before a service broker enters multi-tenant environments.

## References

- [Open Service Broker API Specification](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md)
- [Spring Security Reference — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html)
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/)
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [Testcontainers Documentation](https://testcontainers.com/)
