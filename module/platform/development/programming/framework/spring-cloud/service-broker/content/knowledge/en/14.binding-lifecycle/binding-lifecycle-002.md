# Implementing getServiceInstanceBinding() and returning permitted binding data

In the Open Service Broker API (OSB API), after creating a service binding, the platform may need to re-read the binding information previously issued by the broker. For example, the platform may be recovering data after a restart, resynchronizing consumer configuration, or verifying current credentials. A broker supports this operation through the **GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}** endpoint.

With Spring Cloud Open Service Broker (SCOSB), binding retrieval logic is implemented via the **getServiceInstanceBinding()** method of **ServiceInstanceBindingService**. The method looks up the existing binding, verifies access permissions, and returns the exact binding data permitted to be exposed for that binding. It does not create a new binding, randomly generate new credentials, or revoke access permissions.

This lesson belongs to the **SPRING_CLOUD_SERVICE_BROKER** module and focuses on the GET binding contract, the **bindings_retrievable** capability, SCOSB request/response models, how to securely store and read credentials, the scope of returned data, handling non-existent bindings, and testing.

## 1. When does a platform need to re-read a service binding?

When a platform creates a binding, the broker typically returns credentials or connection details for the application to use the service. During operational lifecycles, the platform may need to retrieve that data again. Some common scenarios include:

- The platform restores state after a restart or recovers control-plane data.
- An administrative component needs to resynchronize binding metadata previously issued by the broker.
- The platform needs to verify an existing binding before continuing a workflow.
- The platform wants to retrieve binding data via API rather than relying solely on the response saved from the previous bind call.

The OSB API defines the endpoint:

~~~http
GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}
~~~

Example:

~~~http
GET /v2/service_instances/instance-pg-100/service_bindings/binding-app-204
X-Broker-API-Version: 2.17
Authorization: Basic <broker-credentials>
~~~

Where:

- **instance_id** identifies the service instance to which the binding belongs.
- **binding_id** identifies a specific binding of that instance.
- **GET** is an operation to read existing binding data.
- The broker returns binding information according to the OSB API response contract and the capabilities advertised by the broker in its catalog.

A service instance can have multiple bindings for different applications or consumers. Therefore, looking up by instance ID alone is insufficient. The broker must identify the exact **instance_id + binding_id** pair and verify that the binding belongs to the right tenant, consumer, and service instance.

## 2. Distinguishing bindable and bindings_retrievable

In the OSB API catalog, two attributes have different meanings:

| Attribute | Meaning |
|---|---|
| **bindable** | Whether the offering supports creating service bindings |
| **bindings_retrievable** | Whether the broker supports re-reading a service binding via the GET endpoint |

A service may support creating bindings without supporting retrieving binding data again. For example, the broker might store only a hash of the credential after returning the initial response, having no way to retrieve the original password and no way to safely regenerate it. In that case, the broker can set **bindable=true** but **bindings_retrievable=false**.

If the broker fully implements GET binding capability, it can advertise:

~~~json
{
  "services": [
    {
      "id": "svc-postgresql",
      "name": "postgresql",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "bindings_retrievable": true,
      "plans": [
        {
          "id": "plan-pg-standard",
          "name": "standard",
          "description": "Standard PostgreSQL database"
        }
      ]
    }
  ]
}
~~~

**bindings_retrievable** is a service-offering-level capability. It informs the platform that the broker supports the GET binding endpoint for that offering. Do not enable this flag if the broker cannot yet retrieve the data fields that the binding response must provide.

### Declaring in Spring Cloud Open Service Broker

In the **ServiceDefinition** model, the capability can be declared using the corresponding builder:

~~~java
import java.util.List;

import org.springframework.cloud.servicebroker.model.catalog.Catalog;
import org.springframework.cloud.servicebroker.model.catalog.Plan;
import org.springframework.cloud.servicebroker.model.catalog.ServiceDefinition;

Catalog catalog = Catalog.builder()
        .serviceDefinitions(List.of(
                ServiceDefinition.builder()
                        .id("svc-postgresql")
                        .name("postgresql")
                        .description("Managed PostgreSQL database")
                        .bindable(true)
                        .bindingsRetrievable(true)
                        .plans(List.of(
                                Plan.builder()
                                        .id("plan-pg-standard")
                                        .name("standard")
                                        .description("Standard PostgreSQL database")
                                        .build()
                        ))
                        .build()
        ))
        .build();
~~~

Builder names and field serialization behavior must be verified against the SCOSB version in use. Contractually, **bindingsRetrievable(true)** corresponds to the **bindings_retrievable** capability in the catalog. If GET binding is not yet supported, keep it false or the model's default value.

## 3. Request and response of getServiceInstanceBinding()

SCOSB provides models for the binding retrieval operation:

- **GetServiceInstanceBindingRequest**: contains the service instance and binding identifiers, along with service/plan/context details that the framework may provide.
- **GetServiceInstanceBindingResponse**: represents the binding data returned to the platform, such as credentials and response attributes supported by the OSB API.

The method in **ServiceInstanceBindingService** has the form:

~~~java
Mono<GetServiceInstanceBindingResponse> getServiceInstanceBinding(
        GetServiceInstanceBindingRequest request);
~~~

This is a reactive method. When the repository or secret vault returns a publisher, lookup and response-building steps can be composed with Reactor without blocking threads.

The request typically provides the following key information:

| Information | Purpose |
|---|---|
| service instance ID | Locate the instance that owns the binding |
| binding ID | Locate the binding to retrieve |
| service definition | Identify the offering and related capabilities if provided by the framework |
| plan information | Identify the instance's plan |
| context/originating identity | Provide platform or caller context when available |

Specific accessor names may vary across versions. In the implementation, only extract the required data from the request model; tenant and permission details must be verified using a trusted authentication context.

The response may contain fields according to the binding contract:

| Response field | Purpose |
|---|---|
| **credentials** | Authentication details specific to the binding's consumer |
| **syslog_drain_url** | Log destination URL if the service provides syslog drain capability |
| **route_service_url** | Target URL if the service provides a route service |
| **volume_mounts** | List of volume mounts if the service supports them |
| **endpoints** | Endpoint metadata if supported by the API version and model in use |

Not every binding needs all fields. Return only the fields that the service actually provides and the platform is permitted to receive.

## 4. Distinguishing GET binding from create binding

GET binding is an operation to re-read the result of an existing binding. It differs from create binding in both side effects and responsibilities.

| Aspect | Create binding | Get binding |
|---|---|---|
| Goal | Create access permissions for a consumer | Re-read already issued binding data |
| Credential creation | May create new credentials | Does not create new credentials just because of GET |
| Data writes | Creates binding record and secret reference | Usually read-only |
| Provider call | May call provider to create user/role | No need to call provider if stored data is complete |
| Response | Returns newly created information | Returns current binding information |
| Retry | Requires idempotency to avoid creating duplicate credentials | Must be stable and side-effect-free |
| When binding does not exist | Creates a new one if request is valid | Returns not-found error per contract |

If every GET generated a new username/password, the platform could receive credentials different from the credentials the consumer is using. That causes connection failures and can unnecessarily expose multiple credentials. Credential rotation must be a separate, controlled workflow; GET only reads the current credential version associated with the binding.

## 5. Designing binding data for retrievability

To support GET binding, the broker must store enough information to reconstruct the response without guessing or creating new credentials. A binding record can have the structure:

| Field | Meaning |
|---|---|
| binding_id | Binding identifier sent by the platform |
| instance_id | Service instance owning the binding |
| tenant_id | Tenant/organization owning the binding |
| service_id, plan_id | Associated offering and plan |
| consumer_id | Consumer/app granted access |
| state | Binding state, e.g., ACTIVE or REVOKING |
| credentials_secret_ref | Reference to the securely stored secret |
| syslog_drain_url | Provisioned URL if applicable |
| route_service_url | Provisioned URL if applicable |
| volume_mounts | Volume mount metadata if applicable |
| credential_version | Current credential version |
| created_at, updated_at | Creation and update timestamps |

Example internal Java model:

~~~java
import java.time.Instant;
import java.util.List;

public record BindingRecord(
        String bindingId,
        String instanceId,
        String tenantId,
        String serviceId,
        String planId,
        String consumerId,
        BindingState state,
        String credentialsSecretRef,
        String syslogDrainUrl,
        String routeServiceUrl,
        List<VolumeMountInfo> volumeMounts,
        long credentialVersion,
        Instant createdAt,
        Instant updatedAt
) {
}

public enum BindingState {
    ACTIVE,
    REVOKING,
    REVOKED,
    FAILED
}
~~~

This is an illustrative internal model. The application may store the fields across multiple tables or combine a database with a secret manager. The key point is that each binding must have a clear relationship to its service instance, tenant, and consumer.

### Do not store plaintext credentials in the binding table

A secure design typically stores credentials in a secret manager or an encrypted store, while the database stores only the reference:

~~~text
binding record
  binding_id = binding-app-204
  instance_id = instance-pg-100
  tenant_id = org-42
  consumer_id = app-orders
  state = ACTIVE
  credentials_secret_ref = secret://broker/bindings/binding-app-204
  credential_version = 3

secret manager
  secret://broker/bindings/binding-app-204
    username = app_orders_204
    password = <encrypted secret>
    host = pg.internal.example
    port = 5432
    database = orders
~~~

If the broker stores only a password hash, it cannot return the original password via GET binding. Hashing is suitable for password verification, but cannot recover secrets. Therefore, if an offering requires **bindings_retrievable=true** and the response requires credentials, the broker must have a storage design or secure deterministic reconstruction mechanism that satisfies that requirement.

Do not encrypt secrets with a hardcoded key in source code or store the decryption key next to the ciphertext in the same table. Use a secret manager/KMS, least-privilege read permissions, rotation, and access auditing.

## 6. Implementing getServiceInstanceBinding() in Spring

Binding lookup should be separated from the controller and from binding creation logic. The service reads the binding record, verifies state and permissions, retrieves credentials from the secret vault, and transforms them into the response model.

Repository example:

~~~java
import reactor.core.publisher.Mono;

public interface BindingRepository {

    Mono<BindingRecord> findByInstanceIdAndBindingId(
            String instanceId,
            String bindingId);
}
~~~

Secret vault example:

~~~java
import java.util.Map;
import reactor.core.publisher.Mono;

public interface BindingSecretStore {

    Mono<Map<String, Object>> readCredentials(String secretReference);
}
~~~

Lookup handler component:

~~~java
import java.util.Map;

import org.springframework.stereotype.Service;

import org.springframework.cloud.servicebroker.model.binding.GetServiceInstanceBindingRequest;
import org.springframework.cloud.servicebroker.model.binding.GetServiceInstanceBindingResponse;

import reactor.core.publisher.Mono;

@Service
public class BindingLookupService {

    private final BindingRepository bindingRepository;
    private final BindingSecretStore secretStore;
    private final BindingAuthorizationService authorizationService;

    public BindingLookupService(
            BindingRepository bindingRepository,
            BindingSecretStore secretStore,
            BindingAuthorizationService authorizationService) {
        this.bindingRepository = bindingRepository;
        this.secretStore = secretStore;
        this.authorizationService = authorizationService;
    }

    public Mono<GetServiceInstanceBindingResponse> getServiceInstanceBinding(
            GetServiceInstanceBindingRequest request) {

        String instanceId = request.getServiceInstanceId();
        String bindingId = request.getBindingId();

        return authorizationService.authorizeRead(request)
                .then(bindingRepository.findByInstanceIdAndBindingId(
                        instanceId, bindingId))
                .filter(binding -> binding.state() == BindingState.ACTIVE)
                .switchIfEmpty(Mono.error(
                        new BindingNotFoundException(instanceId, bindingId)))
                .flatMap(binding -> secretStore
                        .readCredentials(binding.credentialsSecretRef())
                        .map(credentials -> toResponse(binding, credentials)));
    }

    private GetServiceInstanceBindingResponse toResponse(
            BindingRecord binding,
            Map<String, Object> credentials) {

        return GetServiceInstanceBindingResponse.builder()
                .credentials(credentials)
                .syslogDrainUrl(binding.syslogDrainUrl())
                .routeServiceUrl(binding.routeServiceUrl())
                .build();
    }
}
~~~

This is an illustrative lookup component. In a complete implementation, the **getServiceInstanceBinding()** method of the class implementing **ServiceInstanceBindingService** can delegate to this component; the adapter class still needs to implement the other lifecycle methods required by the SCOSB version in use.

Builder methods for syslog drain URL, route service URL, volume mounts, or extension fields may vary by model version. Only include fields supported by the framework and OSB API version in use.

### Processing flow analysis

1. Extract the instance ID and binding ID from the request model.
2. Verify read permission within the platform/caller context.
3. Query the binding by both instance ID and binding ID.
4. Accept only bindings in a retrievable state, typically ACTIVE.
5. Use the stored secret reference to read the current credentials.
6. Build **GetServiceInstanceBindingResponse** with only the permitted return fields.
7. Return the response without creating or revoking resources.

Querying by the combination of both IDs prevents a binding belonging to instance A from being returned when the platform sends instance B. In a multi-tenant environment, include tenant scope in the query or ensure the authorization layer enforces tenant constraints before reading the record.

## 7. Returning only permitted binding data

Not every piece of data stored by the broker is permitted to be returned to the platform. The response must be built from an allowlist of fields belonging to the binding contract.

Example credentials for a PostgreSQL application:

~~~json
{
  "credentials": {
    "username": "app_orders_204",
    "password": "<binding-specific-secret>",
    "host": "pg.internal.example",
    "port": 5432,
    "database": "orders",
    "sslmode": "require"
  }
}
~~~

These are credentials dedicated specifically to binding **binding-app-204**. Do not return the database admin user, another binding's password, provider API tokens, or internal connection details not intended for the consumer.

A response may include additional metadata when supported by the service:

~~~json
{
  "credentials": {
    "username": "app_orders_204",
    "password": "<binding-specific-secret>",
    "host": "pg.internal.example",
    "port": 5432,
    "database": "orders"
  },
  "syslog_drain_url": "https://logs.example.internal/drain/orders",
  "route_service_url": "https://route.example.internal/orders"
}
~~~

The URL fields in the example are illustrative data only. Return **syslog_drain_url** or **route_service_url** only when the offering actually supports that capability and the URL has been validated against the broker's policy. For volume services, return only the mount entries provisioned for that binding.

### Do not return the entire binding record

The following fields are typically internal data and should not be included in the response:

- provider resource ID and provider account ID.
- internal tenant ID if not part of the response contract.
- secret reference or secret manager path.
- access tokens used by the broker to call the provider.
- administrative authentication details or credentials of another consumer.
- internal state, lock tokens, retry counters, and stack traces.
- administrative endpoints or network addresses not intended for the consumer.

The response DTO should be explicitly constructed from an allowlist. Avoid serializing database entities or provider objects directly because they may contain newly added internal fields in the future.

## 8. Ensuring consistent credentials across GET calls

The platform may call GET binding multiple times. For the same ACTIVE binding, the broker must behave stably and predictably.

Several principles:

- GET does not automatically generate a new username/password.
- Returned credentials must be the current credentials associated with the binding.
- If credentials were rotated through a separate workflow, the binding record must point to the current version.
- Do not return revoked credentials.
- Do not return data belonging to another binding even on the same service instance.
- If the secret store is temporarily unreachable, return an appropriate server error; do not substitute empty credentials or dummy secrets.
- Do not log response credentials.

If the provider only allows reading credentials once at user creation time, the broker must design in advance how to store them securely to support fetch. It can store ciphertext in a vault, or use a mechanism that deterministically and securely reproduces credentials. A one-way hash cannot be used to recover a password.

If the system cannot securely provide credentials again, do not advertise **bindings_retrievable=true**. The capability must accurately reflect the broker's actual abilities.

## 9. Handling non-existent or inactive bindings

Cases to distinguish:

| Scenario | Handling approach |
|---|---|
| Service instance does not exist | Return not-found error per OSB API mapping |
| Binding ID does not exist under the instance | Return not-found error |
| Binding exists but belongs to another instance | Do not return that binding's data |
| Binding is REVOKED | Do not return revoked credentials |
| Binding is REVOKING | Apply a consistent policy; usually do not return secrets again once access has been blocked |
| Secret reference does not exist | Record data/vault error; do not return empty credentials as if successful |
| Secret manager temporary failure | Return a retryable server error; do not create a new binding |
| Caller lacks permission | Return appropriate authorization error and do not disclose bindings of another tenant |

Do not return HTTP 200 with an empty credentials object when the binding does not exist. The platform may misunderstand that the binding is valid and needs no credentials. Use the exception mapping of SCOSB and the implemented OSB API version to return the appropriate status.

If the binding is not found, also do not automatically invoke create binding. GET is a read operation. Creating a new binding must go through the bind endpoint and its own validation flow.

## 10. Integrating with the bind and unbind lifecycle

GET binding only makes sense when the broker properly manages the binding lifecycle.

~~~mermaid
stateDiagram-v2
    [*] --> CREATING: Bind request
    CREATING --> ACTIVE: Credentials stored and response ready
    CREATING --> FAILED: Provider bind failed
    ACTIVE --> ACTIVE: GET binding
    ACTIVE --> ROTATING: Credential rotation workflow
    ROTATING --> ACTIVE: New credential version committed
    ACTIVE --> REVOKING: Unbind request
    REVOKING --> REVOKED: Provider access revoked
    REVOKING --> FAILED: Revoke failed
    FAILED --> REVOKING: Retry/reconcile revoke
    REVOKED --> [*]
~~~

When bind succeeds, the broker should persist the binding record and secret reference before or synchronously with returning the response so that GET can read it immediately afterward. If the bind response returns credentials before the database has persisted the secret, the platform could receive credentials that the broker cannot retrieve later.

When unbinding:

1. Transition the binding to REVOKING or an equivalent state.
2. Block new credential fetches according to security policy.
3. Call the provider to revoke the user, role, or credentials.
4. Verify that the credentials are no longer valid.
5. Delete or mark the secret unused per retention policy.
6. Mark the binding REVOKED and complete the operation.

After unbind completes, GET binding must not return revoked credentials. Race conditions between GET and unbind must be handled: for example, a GET request starts before unbind, but the secret is read after the credentials have been revoked. Use version/state checks, transactions, or re-check state right before building the response to avoid returning old secrets after access has been blocked.

## 11. Security and authorization

Credentials are sensitive data. The GET binding endpoint must be protected like a credential-issuing endpoint, not a public metadata read endpoint.

Measures to include:

- Authenticate the platform using the broker's configured mechanism.
- Verify access permissions to the service instance and binding by tenant/consumer.
- Look up the binding by instance ID, binding ID, and tenant scope.
- Return only credentials belonging to the exact binding.
- Use a secret manager or strong encryption when storing credentials.
- Restrict secret read permissions to the broker's service identity.
- Audit secret reads without writing the secrets themselves into audit logs.
- Do not include passwords, tokens, private keys, or secret references in descriptions or logs.
- Rate-limit retrieval to prevent binding ID enumeration.
- Use TLS for connections between the platform and the broker.
- Do not disclose the existence of bindings belonging to other tenants through overly detailed error messages.

If a binding was issued to app A, app B must not read app A's credentials simply because they share a service instance. A binding ID is not proof of authorization. The broker must bind the record to its consumer and verify the caller against the authenticated context.

## 12. Testing getServiceInstanceBinding()

Both the lookup component and the HTTP endpoint should be tested. Tests must prove that the broker returns the right data, does not leak secrets from other bindings, and produces no side effects.

Example unit test with JUnit, Mockito, and StepVerifier:

~~~java
import static org.mockito.Mockito.when;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

import org.springframework.cloud.servicebroker.model.binding.GetServiceInstanceBindingRequest;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class BindingLookupServiceTest {

    private final BindingRepository repository =
            Mockito.mock(BindingRepository.class);

    private final BindingSecretStore secretStore =
            Mockito.mock(BindingSecretStore.class);

    private final BindingAuthorizationService authorization =
            Mockito.mock(BindingAuthorizationService.class);

    private final BindingLookupService service =
            new BindingLookupService(repository, secretStore, authorization);

    @Test
    void returnsCredentialsForTheRequestedBinding() {
        var request = GetServiceInstanceBindingRequest.builder()
                .serviceInstanceId("instance-pg-100")
                .bindingId("binding-app-204")
                .build();

        var binding = TestBindings.active(
                "instance-pg-100",
                "binding-app-204",
                "secret://binding-app-204");

        when(authorization.authorizeRead(request))
                .thenReturn(Mono.empty());
        when(repository.findByInstanceIdAndBindingId(
                "instance-pg-100", "binding-app-204"))
                .thenReturn(Mono.just(binding));
        when(secretStore.readCredentials("secret://binding-app-204"))
                .thenReturn(Mono.just(Map.of(
                        "username", "app_orders_204",
                        "password", "test-secret",
                        "database", "orders"
                )));

        StepVerifier.create(service.getServiceInstanceBinding(request))
                .expectNextMatches(response ->
                        "app_orders_204".equals(
                                response.getCredentials().get("username")))
                .verifyComplete();
    }
}
~~~

The **TestBindings.active()** factory and repository model are hypothetical test components. Exact SCOSB builders/accessors must be verified against the actual dependency version.

The test suite should also cover:

| Test case | Expected result |
|---|---|
| Binding ACTIVE and secret exists in vault | Returns the exact credentials of the binding |
| Binding ID does not exist | Returns not-found error |
| Instance ID does not match binding | Does not return data |
| Caller lacks permission | Denies access before reading the secret |
| Binding REVOKED | Does not return credentials |
| Binding REVOKING | Applies defined fetch-blocking policy |
| Secret store timeout | Returns appropriate server error, does not return dummy credentials |
| Missing secret reference | Records data error, does not return empty object |
| Multiple GET calls | Does not create new credentials and does not call provider bind |
| Two bindings on the same instance | Each binding receives only its own credentials |
| Rotated credentials | Returns the current version according to the binding record |
| GET running concurrently with unbind | Does not return credentials after access is revoked |
| Response serialization | No provider ID, secret reference, or internal fields present |

HTTP integration tests should call the GET binding endpoint directly through the SCOSB controller, verifying the path, status, response JSON, catalog capability, and exception mapping. An important test is verifying that a service offering only advertises **bindings_retrievable=true** when GET binding actually works.

## 13. Common implementation mistakes

**Enabling bindings_retrievable while storing only password hashes.** Hashes cannot recover credentials to return them. Design secret storage before advertising the capability.

**Looking up only by binding_id.** A binding may be mistakenly retrieved through another instance. Query by both instance ID and binding ID, plus tenant scope.

**Creating new credentials inside GET.** The platform could receive a password that does not match the credentials the consumer is using. GET must return the binding's current data.

**Serializing database entities directly.** The response could leak tenant ID, provider resource ID, or secret references. Use a response DTO and field allowlist.

**Returning service instance credentials instead of binding credentials.** An instance has multiple consumers; each binding needs its own credentials and permissions. Do not use a single shared admin credential for all applications.

**Not coordinating GET with unbind.** GET could return secrets that have already been revoked or are about to be revoked. Perform state checks and handle race conditions.

**Returning HTTP 200 with empty credentials when not found.** The platform may misinterpret that the binding is still valid. Return an error compliant with the OSB API.

**Logging credentials for debugging.** Logs often have broad access scope and long retention. Only log binding ID, correlation ID, outcome, and standardized error codes.

## 14. Practical implementation workflow

When adding binding retrieval capability, you can implement in this order:

1. Determine whether the service offering needs to support GET binding.
2. Enable **bindings_retrievable** only when the broker can return current binding data.
3. Design the binding record with relationships to instance, tenant, consumer, and secret reference.
4. Choose a secret manager or encryption mechanism that satisfies credential recovery requirements.
5. Build a repository querying by instance ID and binding ID.
6. Build authorization checks before reading secrets.
7. Implement **getServiceInstanceBinding()** in **ServiceInstanceBindingService** or delegate to a lookup component.
8. Construct the response from an allowlist of permitted credentials and metadata fields.
9. Synchronize fetch with rotate/unbind state and retention policy.
10. Test unit behavior, HTTP integration, authorization, secret handling, and race conditions.
11. Verify that the target platform supports the capability and advertised OSB API version.

## Conclusion

**getServiceInstanceBinding()** allows the platform to re-read data for an existing binding via the **GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}** endpoint. In Spring Cloud Open Service Broker, implement this method via **ServiceInstanceBindingService**, query the right binding by instance ID and binding ID, check permissions, read credentials from the secret vault, and build a response containing only permitted fields. The **bindings_retrievable** capability in the catalog must accurately reflect the broker's ability to store and recover data. When GET has no side effects, credentials are protected, and binding state is synchronized with rotate/unbind, the platform can recover binding details without distorting consumer access permissions.

## References

- [Open Service Broker API Specification](https://github.com/openservicebrokerapi/servicebroker/blob/master/spec.md) — GET service binding, bindings_retrievable, and binding responses.
- [Spring Cloud Open Service Broker Reference Documentation](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/reference/) — ServiceInstanceBindingService and request/response models.
- [Spring Cloud Open Service Broker — ServiceInstanceBindingService API](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/service/ServiceInstanceBindingService.html) — binding lifecycle handling contract.
- [Spring Cloud Open Service Broker — GetServiceInstanceBindingResponse API](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/model/binding/GetServiceInstanceBindingResponse.html) — response model when retrieving a binding.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — storing, accessing, rotating, and auditing secrets.
