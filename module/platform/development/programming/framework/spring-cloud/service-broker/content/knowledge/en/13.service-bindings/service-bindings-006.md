# CreateServiceInstanceAppBindingResponse and credentials structure

When an application needs to use a database, cache, or another service managed by a service broker, the platform sends a service binding creation request. The broker determines which resource the application is authorized to use, creates or grants the corresponding access permissions, and returns connection details in the response. With Spring Cloud Open Service Broker, the response type for an app binding is `CreateServiceInstanceAppBindingResponse`.

The most important part of the response is usually `credentials`: a JSON object containing the information the application needs to connect to the service. This structure is defined by the broker and service provider; OSB specifies the overall placement and shape of the object, while the meaning of each key must be agreed upon with the consuming application. Because `credentials` typically contain passwords, tokens, or access keys, the broker must manage them as secret data throughout the entire binding lifecycle.

## 1. App binding in the OSB lifecycle

A service instance represents a provisioned service, such as a PostgreSQL database. A binding represents the permission for a specific consumer, usually an application, to use that instance. One instance can have multiple bindings, and each binding can have its own credentials or permissions.

The platform sends a binding creation request to the broker:

~~~http
PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}?service_id={service_id}&plan_id={plan_id}
X-Broker-API-Version: 2.17
Content-Type: application/json
Authorization: Basic ...

{
  "app_guid": "app-7f31",
  "bind_resource": {
    "app_guid": "app-7f31"
  },
  "parameters": {
    "database": "orders"
  }
}
~~~

The identifying components have distinct meanings:

| Component | Meaning |
|---|---|
| instance_id | Service instance the application wants to use |
| binding_id | Binding identifier within the broker's scope |
| service_id, plan_id | Service and plan of the instance, which must match stored state |
| app_guid | Application identifier on the platform if sent |
| parameters | Binding configuration options, which must be validated per policy |

Binding is not synonymous with provisioning a new instance. Multiple applications can bind to the same instance, or a single application can have multiple bindings according to broker policy. Each binding needs its own identifier and lifecycle so one consumer's permissions can be revoked without affecting other consumers.

## 2. Role of CreateServiceInstanceAppBindingResponse

`CreateServiceInstanceAppBindingResponse` represents the result of creating an application binding. In Spring Cloud Open Service Broker, this type belongs to the binding model group and is typically returned from the `ServiceInstanceBindingService` extension point.

Fields commonly relevant to app bindings:

| Response field | Role |
|---|---|
| credentials | JSON object containing the authentication/connection details needed by the app |
| syslogDrainUrl | Log destination endpoint if the service provides log drain functionality |
| routeServiceUrl | URL of a route service if the broker provides this type of integration |
| volumeMounts | Volume mount descriptions if the service and platform support the corresponding capability |

Among these, `credentials` is the primary payload for most database/cache bindings. Fields such as `syslogDrainUrl`, `routeServiceUrl`, and `volumeMounts` are optional based on service type and platform capabilities; do not add them merely to make the response look richer.

OSB has a separate response type for route bindings. If the request is an app binding, use the application response model; if integrating a route service, use the framework's corresponding response type and capability. Do not place route service URLs or mount information inside `credentials` when they belong to dedicated fields of the contract.

## 3. Credentials structure as a JSON object

OSB defines `credentials` as an object in the binding response. The broker can choose keys appropriate for the service, for example:

~~~json
{
  "credentials": {
    "hostname": "postgres.service.internal",
    "port": 5432,
    "database": "orders",
    "username": "svc_orders_app",
    "password": "<secret>",
    "sslmode": "require"
  }
}
~~~

This is an illustrative example, not a mandatory universal schema for all brokers. For Redis, `credentials` may contain host, port, username, password, and TLS settings. For object storage, they may contain bucket, endpoint, access key, and secret key. Consuming applications must know the service's specific contract.

Design guidelines:

- Use stable, self-explanatory key names documented for consumers.
- Use simple JSON types that can be safely serialized; many platforms and client libraries expect string-typed credential values.
- Return only the values the application needs to use the service.
- Do not include shared system-wide administrative credentials in a binding when a per-binding user/token can be created.
- Do not embed passwords or tokens inside URLs if they can be separated into distinct fields; URLs may be written to logs or error histories.
- Avoid returning the same piece of information under multiple keys that might drift apart, such as both a URI containing a password and a separate password field that are not updated in sync.

If both a convenience URI and separate components must be provided, clearly define the URI as the canonical value and ensure the host, port, username, and database fields match that URI. Do not leave the consumer guessing which field is authoritative.

## 4. Building credentials in Java

`credentials` can be constructed as a `Map<String, Object>` and passed to the `CreateServiceInstanceAppBindingResponse` builder.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.cloud.servicebroker.model.binding.CreateServiceInstanceAppBindingResponse;

public final class PostgresBindingResponseFactory {

    private PostgresBindingResponseFactory() {
    }

    public static CreateServiceInstanceAppBindingResponse create(
            DatabaseBindingSecret secret) {

        Map<String, Object> credentials = new LinkedHashMap<>();
        credentials.put("hostname", secret.hostname());
        credentials.put("port", secret.port());
        credentials.put("database", secret.database());
        credentials.put("username", secret.username());
        credentials.put("password", secret.password());
        credentials.put("sslmode", "require");

        return CreateServiceInstanceAppBindingResponse.builder()
                .credentials(credentials)
                .build();
    }
}
~~~

`DatabaseBindingSecret` is an illustrative internal model, not a framework-provided class. The builder returns an app binding response for the framework to serialize into JSON per the OSB contract. `ServiceInstanceBindingService` method signatures and builders may vary across Spring Cloud Open Service Broker versions; match the exact dependency version of your application.

In the handler, the response can be returned via the parent type required by the extension point:

~~~java
public Mono<CreateServiceInstanceBindingResponse>
createServiceInstanceBinding(CreateServiceInstanceBindingRequest request) {

    return bindingApplicationService.createBinding(toCommand(request))
            .map(PostgresBindingResponseFactory::create);
}
~~~

This is an example reactive flow structure. `toCommand` must extract the appropriate identifiers and context from the request model, while `bindingApplicationService` handles permission checks, binding creation, and secret retrieval. Do not execute raw SQL statements or call cloud SDKs directly inside the response factory layer.

## 5. Separating binding data, credentials, and response

Do not store the raw JSON response as the binding record. Distinguish:

| Model | Content | Where used |
|---|---|---|
| Binding record | Binding ID, instance ID, consumer/app ID, tenant, state, creation time | Broker state store |
| Credential reference | ID or path referencing the secret in the secret manager | Application service and infrastructure adapter |
| Credential material | Actual username/password/token | Secret manager or access-controlled encrypted store |
| App binding response | Allowed returned credentials and optional OSB fields | OSB adapter returned to the platform |

Example binding record:

~~~java
public record ServiceBindingRecord(
        String bindingId,
        String instanceId,
        String tenantId,
        String appId,
        String credentialReference,
        String status,
        long version) {
}
~~~

The state store only needs to keep `credentialReference` if the secret manager can re-supply credentials per policy. This avoids storing plaintext passwords in the business database. If the system must store credential material directly, encrypt it at rest, restrict read permissions, and maintain a key rotation process.

Do not store passwords in `binding.parameters`, catalog metadata, logs, or exceptions. `parameters` is input data sent by the caller; `credentials` are secrets issued by the broker to the consumer. The two types of data have different origins and lifecycles.

## 6. Generating dedicated credentials per binding

A secure design usually creates a dedicated principal, user, or token for each binding. For example, two applications binding to the same PostgreSQL instance receive two different database users:

| Binding | Consumer | Principal | Permissions |
|---|---|---|---|
| binding-a | Orders API | svc_orders_app | Permissions on the orders database |
| binding-b | Reporting worker | svc_reporting | Read-only on permitted data |

When one application unbinds, the broker can revoke that binding's principal without disrupting the remaining application. If all bindings share one admin password, revoking a single binding safely becomes difficult, and leaking one credential compromises the entire instance.

Credentials should follow least privilege:

- Access only the database, schema, bucket, or resource granted to the binding.
- Allow only the required operations, such as read-only if the consumer only reads.
- Have no permission to create users, alter instance configuration, or access another tenant's resources.
- Be independently revocable on unbind or when a credential leak is detected.

If the backend does not support separate principals, the broker must evaluate the impact of shared credentials and provide an appropriate alternative, such as a credential proxy or consumer-scoped tokens.

## 7. Checking authorization before returning credentials

Credentials are sensitive data. Before creating a binding, the broker must verify:

1. The caller is authorized to invoke the OSB endpoint.
2. The service instance exists and is in a state that allows binding.
3. The instance belongs to a tenant or scope the caller is permitted to manage.
4. The service definition has `bindable=true`.
5. The service plan and tenant policy permit the requested binding feature.
6. The binding ID does not already belong to another binding with incompatible content.
7. The app/consumer context is valid per the platform's integration policy.
8. Binding parameters are valid and do not exceed instance permissions.

Do not trust `app_guid`, tenant ID, or role merely because they appear in the body. The broker must verify the originating identity or platform context against the configured trust boundary. If the consumer or tenant cannot be reliably identified, do not issue credentials granting resource access.

## 8. Idempotency when creating app bindings

The platform may resend a bind request after a timeout. If on the first attempt the broker already created the user and secret but the response was lost, the second attempt must not create another user or silently change the password.

The broker should use `binding_id` together with `instance_id` as the business identifier and apply these rules:

- If the binding does not exist yet, create the operation and binding record using a transaction or idempotency mechanism.
- If the binding already exists with the same consumer/configuration, return the same logical binding and corresponding credentials within the secret storage's retrieval capability.
- If the binding ID exists but belongs to a different consumer or instance, reject the conflict.
- If the previous creation is still running, continue or return the active operation per contract.
- Do not rotate the secret just because a request was resent; rotation is a separate controlled operation.

For example, when the broker creates a database user successfully but times out before writing the credential reference, the retry must reconcile by binding ID or ownership metadata. Simply creating a new user leaves orphan users in the backend and may cause the broker to return credentials inconsistent with stored state.

If the secret manager allows reading a secret only once, the broker must consider how to recover the response on duplicate requests. You can store an encrypted secret for an appropriate retention window, or design a dedicated recovery/rotation operation. Never assume the broker can reproduce the same password by re-running random generation.

## 9. Additional app binding fields

Beyond `credentials`, an app binding response can carry specialized fields when the service provides the corresponding functionality:

| Field | Example purpose | When to use |
|---|---|---|
| syslog_drain_url | URL for the platform to forward application logs to the service | The service actually provides a log drain |
| route_service_url | Endpoint URL of a route service | The broker implements route service binding and the platform supports it |
| volume_mounts | List of volume mounts and mount configurations for the app | The service provides a volume service under a supported capability |

Do not confuse `route_service_url` with a database connection URL. Do not put volume mounts inside `credentials` when OSB/the framework provides a dedicated structured field. Advertise capabilities in the catalog only when the broker can actually perform the corresponding binding.

## 10. Protecting credentials in responses and operations

The binding response may be stored by the platform and delivered to applications. Therefore, protect both transit and stored copies:

- Use TLS between platform and broker; authenticate callers per broker configuration.
- Do not write response bodies, passwords, tokens, or private keys to logs.
- Do not include credentials in exception messages, tracing tags, metric labels, or audit events.
- Log only binding ID, instance ID, operation ID, and normalized outcome codes.
- Restrict secret manager read access by service account and resource scope.
- Encrypt secrets at rest and maintain a rotation/revocation workflow.
- Set expiration or rotation policies for tokens if supported by the backend.
- When returning errors, do not echo caller-submitted parameters or secrets.

A secret cannot be revoked merely by deleting the binding record if the credential remains active in the backend. Unbind must revoke the principal/token or update permissions before marking the binding as revoked.

## 11. Unbind and credential lifecycle

When the platform sends `DELETE` binding, the broker must revoke the consumer's permissions and clean up associated data. The flow typically includes:

1. Look up the binding by binding ID and instance ID.
2. Verify the caller and permissions on the binding.
3. If the binding is already unbound, return the appropriate result per idempotent semantics.
4. Mark the binding as revoking to block competing operations.
5. Revoke the database user, token, or access grant owned by the binding.
6. Delete the secret or mark the secret reference as revoked.
7. Update binding state and audit records.

If backend cleanup is asynchronous, persist an operation and use the last-operation mechanism as supported by the API. Do not delete the secret reference from state before the worker has enough information to revoke the credentials. If the worker retries, the revocation step must be idempotent; a principal that no longer exists can be treated as having met the goal after confirming it was the binding's exact principal.

## 12. Testing responses and credentials

Both JSON structure and secret lifecycle should be verified:

| Test case | Expected result |
|---|---|
| Successful app binding | Response contains `credentials` object matching the published schema |
| Missing required field when creating credentials | Broker does not return a response missing connection data |
| Binding for non-bindable plan | Request rejected before issuing credentials |
| Two bindings on the same instance | Credentials and permissions are isolated per binding |
| Duplicate bind request with same binding ID | No duplicate user/token or unintended secret rotation |
| Binding ID conflicts across instance/consumer | Returns conflict error per contract |
| Secret filtering | Passwords/tokens do not appear in logs, metrics, or error bodies |
| Successful unbind | Credentials revoked and binding state updated |
| Unbind retry | No spurious error when principal is already revoked |
| Secret manager temporarily unreachable | Does not return incomplete or unverified credentials response |
| Optional response fields | `syslog_drain_url`, `route_service_url`, or `volume_mounts` present only when supported |

Contract tests should verify that the JSON response places `credentials` in the right location and uses the exact OSB names for optional fields. Mapper unit tests should check keys, data types, missing values, and ensure internal fields are not accidentally added. Integration tests should simulate timeouts between creating the principal, saving the secret, and returning the response.

## 13. Common mistakes

- Returning the entire backend configuration or persistence object inside `credentials`.
- Sharing admin credentials across all bindings.
- Storing plaintext passwords in the binding table or logs.
- Treating binding ID as proof that the caller is authorized to bind.
- Creating new credentials every time the same bind request is received.
- Deleting the binding record without revoking the actual credentials.
- Putting route service URLs or volume mounts into the `credentials` map even though the response has dedicated fields.
- Advertising `bindable=true` without fully implementing bind/unbind.
- Returning credentials inconsistent with the stored secret when requests are retried.

## Conclusion

`CreateServiceInstanceAppBindingResponse` is Spring Cloud Open Service Broker's response model for app bindings. `credentials` inside the response is a broker-defined JSON object delivering the exact connection information an application needs. A sound design separates binding records from credential material, creates per-binding permissions, verifies caller and tenant before issuing secrets, and preserves idempotency so duplicate requests do not spawn unintended new credentials. Combining a credentials allowlist, a secret manager, real revocation on unbind, and contract tests lets the broker expose a clear connection contract while protecting customer resources.
