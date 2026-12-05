# Binding Applications with cf bind-service and Distributing Configuration via VCAP_SERVICES

In Cloud Foundry, applications do not need to store database passwords or per-service tokens directly in source code. An operator creates a service instance, binds the instance to an application using `cf bind-service`, and Cloud Controller coordinates with the service broker to create the binding. The broker returns credentials per the Open Service Broker API (OSB API); Cloud Foundry injects the binding data into the application's runtime environment via the `VCAP_SERVICES` variable.

The application reads `VCAP_SERVICES` on startup or when the platform stages the application, retrieves the credentials for the binding, and configures connections to the backing service. This separates access secrets from source code, supports multi-environment deployments, and lets the platform manage the binding lifecycle.

In the `SPRING_CLOUD_SERVICE_BROKER` module, it is important to understand both sides of the flow: the broker handles bind requests and returns contract-compliant credentials, while the Cloud Foundry application consumes the data via `VCAP_SERVICES` and uses it safely. This lesson walks through the workflow from CLI to a Spring Boot application, how to parse the environment variable structure, updates after bind/unbind, and common pitfalls.

## Learning Objectives

After this lesson, you will be able to:

- Explain the roles of `cf bind-service`, Cloud Controller, and the service broker.
- Describe how credentials from an OSB API response are distributed via `VCAP_SERVICES`.
- Bind, restage, inspect environment variables, and unbind a service instance.
- Parse the `VCAP_SERVICES` JSON structure without relying on array element positions.
- Integrate credentials into a Spring Boot application in a controlled way.
- Distinguish an application binding from a service key.
- Protect credentials from logs, source code, images, and management endpoints.
- Diagnose binding, restage, and backing-service connection errors.

## 1. Components in the Binding Flow

Suppose the `orders-api` application needs access to a PostgreSQL service instance named `orders-db`. An operator has already created the service instance from the broker's catalog. When running `cf bind-service`, Cloud Foundry orchestrates creating a binding between the application and the service instance.

Participating components:

| Component | Role |
|---|---|
| Cloud Foundry CLI (`cf`) | Sends bind/unbind requests to Cloud Controller. |
| Cloud Controller | Manages applications, service instances, and service bindings; calls the broker via the OSB API. |
| Service broker | Validates requests, creates bindings and credentials in the backing service. |
| Backing service | PostgreSQL, Redis, RabbitMQ, or the actual service used by the application. |
| Staging/runtime | Delivers binding details to the application in its runtime environment. |
| `VCAP_SERVICES` | JSON environment variable containing the list of service bindings and corresponding credentials. |

```mermaid
sequenceDiagram
    autonumber
    participant User as Operator
    participant CLI as cf CLI
    participant CC as Cloud Controller
    participant Broker as Service broker
    participant DB as Backing service
    participant App as orders-api

    User->>CLI: cf bind-service orders-api orders-db
    CLI->>CC: Bind app to service instance
    CC->>Broker: PUT service_bindings (OSB API)
    Broker->>DB: Create user/credentials
    DB-->>Broker: Credentials / resource result
    Broker-->>CC: Binding response with credentials
    CC-->>CLI: Binding accepted
    User->>CLI: cf restage orders-api
    CLI->>CC: Restage application
    CC->>App: Start with updated VCAP_SERVICES
    App->>App: Read credentials and connect to DB
```

Cloud Controller manages bindings and delivers data to the application. Applications generally do not call the broker's bind endpoint directly and do not invent their own `binding_id`. The broker receives requests carrying platform-managed identifiers, creates credentials, and returns a response per the OSB API.

## 2. Preparing the Service Instance and Application

Before binding, you need an already provisioned service instance and an application already pushed to Cloud Foundry.

Example creating a PostgreSQL service instance:

```bash
cf create-service postgresql standard orders-db
```

In this command:

- `postgresql` is the service offering name in the catalog.
- `standard` is the plan published by the platform.
- `orders-db` is the service instance name chosen by the operator.

Offering and plan names depend on the catalog of the broker registered with Cloud Foundry. Inspect options with:

```bash
cf marketplace
```

Check service instance status:

```bash
cf services
cf service orders-db
```

If provisioning is asynchronous, Cloud Controller may show a creation-in-progress status. Only bind once the instance is ready according to platform policy.

The application must reside in an org/space eligible with the service instance and Cloud Foundry's service sharing policy. If the application and service instance are in different scopes, check service instance sharing support and corresponding permissions before binding.

## 3. Running `cf bind-service`

Basic command:

```bash
cf bind-service orders-api orders-db
```

The first argument is the application name; the second argument is the service instance name. Cloud Controller receives the request, verifies permissions, and calls the service broker to create a service binding.

Some brokers support custom binding parameters. The Cloud Foundry CLI can pass JSON parameters via the `-c` option:

```bash
cf bind-service orders-api orders-db -c '{"access":"read-write","schema":"orders"}'
```

Keys in the JSON are defined by the service broker and must be published/documented by the broker. Do not send arbitrary self-chosen `username` or `password` assuming the broker will accept them; credentials are normally issued by the broker or backing service. If the service does not support binding parameters, omit `-c`.

Depending on the CLI version, additional options such as a binding name may exist. Check the syntax of your installed CLI:

```bash
cf help bind-service
```

After binding succeeds, Cloud Controller stores the binding relationship and credentials returned by the broker. A single service instance can have multiple bindings, each potentially having its own credentials if the broker is designed that way.

### 3.1. What Happens on the Broker Side?

Cloud Controller sends a create service binding request to the broker per the OSB API. The request typically contains:

- `service_id` and `plan_id` identifying the offering/plan.
- `instance_id` in the URL identifying the service instance.
- `binding_id` in the URL identifying the new binding.
- `app_guid` or application info inside `bind_resource` depending on version and binding type.
- `parameters` if the operator passed binding parameters.
- `context` describing the platform and environment.

The broker validates service/plan, instance, permissions, binding parameters, and the `bindable` capability. The broker then creates a principal or credentials in the backing service, persists a binding record, and returns a response containing `credentials` and appropriate metadata.

Simplified example response from the broker:

```json
{
  "credentials": {
    "uri": "postgresql://db.example.internal:5432/orders",
    "hostname": "db.example.internal",
    "port": 5432,
    "database": "orders",
    "username": "orders_app",
    "password": "<secret>",
    "sslmode": "require"
  }
}
```

This is an example of broker response data. The `credentials` structure is defined by the broker for its service offering; the OSB API does not force every broker to return the same set of keys. Never put real secrets in logs or documentation.

## 4. What Is `VCAP_SERVICES`?

`VCAP_SERVICES` is a JSON environment variable supplied by Cloud Foundry to an application to describe the service bindings attached to that application. Data is usually grouped by service label; each group is an array containing binding entries. Each entry may include instance name, label, plan, tags, credentials, and additional fields.

Simplified example:

```json
{
  "postgresql": [
    {
      "name": "orders-db",
      "label": "postgresql",
      "plan": "standard",
      "tags": ["postgresql", "relational"],
      "credentials": {
        "uri": "postgresql://db.example.internal:5432/orders",
        "hostname": "db.example.internal",
        "port": 5432,
        "database": "orders",
        "username": "orders_app",
        "password": "<secret>",
        "sslmode": "require"
      }
    }
  ]
}
```

Common illustrative fields:

| Field | Meaning |
|---|---|
| Top-level key (`postgresql`) | Service label used to group bindings. |
| `name` | Service instance name displayed in Cloud Foundry. |
| `label` | Label of the service offering. |
| `plan` | Selected plan name. |
| `tags` | Labels helping applications or libraries recognize the service. |
| `credentials` | Object returned by the broker containing connection data/secrets. |
| `syslog_drain_url` | Endpoint for log draining if supported by the service. |
| `volume_mounts` | Volume mount details if supported by the service. |

Not every binding has every field. A broker can return a custom credentials structure; Cloud Foundry places that data into `VCAP_SERVICES` without imposing a universal credentials schema across all service types. Applications must parse according to the specific service's contract and handle potentially missing fields.

### 4.1. An Application Can Have Multiple Bindings

`VCAP_SERVICES` is not an object containing only a single database. An application can bind multiple service instances under the same label or different labels:

```json
{
  "postgresql": [
    { "name": "orders-db", "credentials": { "database": "orders" } },
    { "name": "audit-db", "credentials": { "database": "audit" } }
  ],
  "redis": [
    { "name": "orders-cache", "credentials": { "host": "redis.example.internal" } }
  ]
}
```

Therefore, do not take element `[0]` and assume it is the target database. Select by service label and instance name or binding name, or by a convention agreed upon with operators.

### 4.2. Binding Name vs. Service Instance Name

Some Cloud Foundry versions/configurations provide additional fields such as `instance_name` or `binding_name`. These fields are helpful when an application has multiple bindings to the same offering or service instance. Inspect the actual payload provided by the platform and your environment's documentation; do not assume optional fields are always present.

## 5. Inspecting `VCAP_SERVICES` with the Cloud Foundry CLI

After binding, you can inspect the application's environment with:

```bash
cf env orders-api
```

This command prints environment variables, including `VCAP_SERVICES` if the application has service bindings. Output may contain passwords, tokens, or sensitive URIs. Only authorized personnel should run this command; never paste output into tickets, chats, terminal recordings, or public logs.

If you just bound a service and the application has not picked up the new data, run:

```bash
cf restage orders-api
```

Restaging recreates/stages the droplet with current environment configuration and starts the application. Once restaging finishes, check app status and logs:

```bash
cf app orders-api
cf logs orders-api --recent
```

Logs should contain only connection success/failure messages and sanitized details; never log the full `VCAP_SERVICES`.

### 5.1. Binding Does Not Mean a Running Process Reloads Its Environment

Environment variables are provided to the process when the platform starts the application. A running process does not automatically re-read `VCAP_SERVICES` simply because a binding changed. Restaging/restarting per Cloud Foundry's workflow lets the workload receive the new configuration.

For a new service binding, the standard workflow is bind followed by restaging the application. For credential changes or unbinding, ensure app instances have been updated before revoking old credentials. Exact rollout details depend on app type, platform version, and deployment setup.

## 6. Reading `VCAP_SERVICES` in a Spring Boot Application

Spring Boot should not assume every broker returns the same credentials schema. An application can use a Cloud Foundry integration library suited to its Spring Boot version or parse the JSON directly with Jackson. Either way, provide an adapter layer that turns the platform structure into strongly typed internal configuration.

Java example using Jackson `JsonNode`:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class VcapServicesReader {

    private final JsonNode root;

    public VcapServicesReader(ObjectMapper objectMapper) throws IOException {
        String raw = System.getenv("VCAP_SERVICES");
        this.root = (raw == null || raw.isBlank())
                ? objectMapper.createObjectNode()
                : objectMapper.readTree(raw);
    }

    public JsonNode credentials(String serviceLabel, String instanceName) {
        JsonNode bindings = root.path(serviceLabel);
        if (!bindings.isArray()) {
            throw new IllegalStateException("Service label not found: " + serviceLabel);
        }

        for (JsonNode binding : bindings) {
            if (instanceName.equals(binding.path("name").asText())) {
                JsonNode credentials = binding.path("credentials");
                if (credentials.isMissingNode() || credentials.isNull()) {
                    throw new IllegalStateException("Binding has no credentials");
                }
                return credentials;
            }
        }

        throw new IllegalStateException("Binding not found: " + instanceName);
    }
}
```

This is a minimal adapter illustrating selection by service label and instance name. In a production application, you should:

- Detect malformed JSON and report configuration errors without printing raw JSON.
- Validate credential types and required fields per the service contract.
- Avoid keeping extra copies of credentials across multiple objects or unnecessary caches.
- Handle cases where multiple bindings share a name or `binding_name` differs from `instance_name`.
- Avoid assuming `credentials` always has a fixed structure across different brokers.
- Decouple Cloud Foundry data from domain services so the app can run locally, in tests, and on other platforms.

### 6.1. Mapping Credentials to Typed Configuration

Once the right binding is retrieved, the application can map it to a record:

```java
public record DatabaseBinding(
        String jdbcUrl,
        String username,
        String password,
        String sslMode
) {}
```

Mapping adapter example:

```java
JsonNode credentials = vcapServicesReader.credentials("postgresql", "orders-db");

DatabaseBinding database = new DatabaseBinding(
        credentials.path("jdbcUrl").asText(),
        credentials.path("username").asText(),
        credentials.path("password").asText(),
        credentials.path("sslmode").asText("require")
);
```

Key names `jdbcUrl`, `username`, `password`, and `sslmode` depend on the illustrative broker response in this lesson. If a broker returns `uri` instead of `jdbcUrl`, the adapter must parse or map it according to the contract. Do not guess field names by probing multiple keys in production without validation.

### 6.2. Using Credentials to Configure a DataSource

In Spring Boot, you can create a `DataSource` from the mapped configuration. Conceptual example:

```java
@Configuration
public class DatabaseConfiguration {

    @Bean
    DataSource dataSource(DatabaseBinding binding) {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(binding.jdbcUrl());
        config.setUsername(binding.username());
        config.setPassword(binding.password());
        config.setMaximumPoolSize(10);
        return new HikariDataSource(config);
    }
}
```

This is a pool creation example; ensure the HikariCP dependency is present in the application and the JDBC URL matches the driver. In real projects, you can use Spring Boot configuration properties or a Cloud Foundry binding library to reduce boilerplate mapping code. Never include passwords in `toString()`, startup logs, or actuator endpoints.

### 6.3. Local Development and Environments Without VCAP_SERVICES

When running locally, `VCAP_SERVICES` usually does not exist. The application should have separate local configuration via environment variables or a developer secret store, never hardcoding production credentials in `application.yml`.

Environment check example:

```java
String vcap = System.getenv("VCAP_SERVICES");
if (vcap == null || vcap.isBlank()) {
    // Use separately provisioned local configuration or report missing binding.
}
```

Do not put a fake `VCAP_SERVICES` into production manifests to mask binding issues. If fixtures are needed for tests, use dummy data containing no real secrets and only within test profiles.

## 7. Distinguishing Application Binding from Service Key

Both application bindings and service keys can create credentials, but their distribution purposes differ.

| Mechanism | Purpose | Where Do Credentials Go? |
|---|---|---|
| `cf bind-service APP INSTANCE` | Associates a service instance with an application | Cloud Foundry supplies the binding in the app's environment, typically via `VCAP_SERVICES`. |
| `cf create-service-key INSTANCE KEY_NAME` | Creates standalone credentials for tools or users to access the service | Operators retrieve details with `service-key` commands; not automatically placed into an app's `VCAP_SERVICES`. |

Example creating a service key:

```bash
cf create-service-key orders-db reporting-key
cf service-key orders-db reporting-key
```

Service keys are useful for migration tools, out-of-band batch jobs, or administrative tasks. Output from `cf service-key` can also contain secrets; protect it just like `cf env`.

Do not create a service key merely to replace an application binding when the application runs in Cloud Foundry and needs binding lifecycle management. Bindings let the platform manage the relationship between the app and service instance, support environment updates on restage, and allow the broker to manage credentials per consumer.

## 8. Unbinding and Revoking Configuration

When an application no longer needs a service, an operator can unbind it:

```bash
cf unbind-service orders-api orders-db
```

Cloud Controller calls the broker to delete the binding per the OSB API. The broker revokes credentials or access permissions tied to that binding according to provider policy, then updates the binding record. If the broker uses a separate principal per binding, unbinding can revoke that principal. If credentials are shared across multiple bindings, the broker must not revoke a secret while other consumers still rely on it.

After unbinding, restage the application so new processes receive an environment without that binding:

```bash
cf restage orders-api
```

Before unbinding, verify the application no longer uses connections or credentials from that binding. In production deployments, roll out the application version that dropped the dependency first, then unbind and revoke credentials. Connection pools may hold old connections open for some time; removing a platform binding does not necessarily close already established connections.

### 8.1. Unbind Is Not Deprovision

- `cf unbind-service APP INSTANCE` removes the binding relationship between an application and a service instance.
- `cf delete-service INSTANCE` requests deleting the service instance and its provisioned resources.

A service instance may be bound to multiple applications. Unbinding one application should not delete a database shared by other applications. Only deprovision when the service instance is no longer needed and operators have confirmed the impact.

## 9. Updating Credentials and Restaging Applications

Credentials can change when a broker rotates secrets, when a binding is recreated, or when a provider requires key replacement. Cloud Foundry distributes binding details via platform mechanisms; running processes do not automatically reload an already initialized environment.

A safe credential replacement workflow may include:

1. The broker/provider creates new credentials with an overlap window if supported.
2. The platform receives or retrieves the new binding data through the implemented mechanism.
3. The application is restaged/restarted to receive the new environment.
4. Health checks confirm the application connects using the new credentials.
5. After the transition window, the broker revokes the old credentials.

The OSB API does not define a standard credential rotation operation for an existing binding. Therefore, the broker and operators must agree on the actual distribution/update mechanism—such as creating a new binding, secret versioning, or a platform-specific workflow. Never simply change a password on the provider and assume a running process's `VCAP_SERVICES` updates automatically.

## 10. Securing `VCAP_SERVICES` and Credentials

`VCAP_SERVICES` may contain passwords, tokens, private keys, or URIs carrying authentication details. Treat the entire variable as sensitive data.

Principles to apply:

- Never commit credentials to Git, Dockerfiles, buildpack configs, or manifests.
- Never log the full `VCAP_SERVICES` or `cf env` output.
- Never include secrets in exception messages, metric labels, trace attributes, or crash reports.
- Restrict which operators can read an app's environment.
- Use TLS when connecting to backing services and verify certificates per policy.
- Grant least-privilege permissions per binding; avoid shared admin accounts.
- Rotate credentials and revoke bindings when applications no longer need them.
- Protect actuator `/env`, heap dumps, thread dumps, and diagnostic endpoints that could expose configuration.
- Never pass secrets in URL query strings or command lines that could be captured in shell history.

Cloud Foundry may expose environment variables to users with appropriate administrative privileges. CLI and platform access must be governed by role; the fact that an application can read a secret in its process does not mean every platform user should be able to view that secret.

### 10.1. Do Not Print Credentials When Debugging

Instead of:

```java
log.info("VCAP_SERVICES={}", System.getenv("VCAP_SERVICES"));
```

log sanitized information:

```java
log.info("Loaded PostgreSQL binding for service instance {}", "orders-db");
```

Never log usernames/passwords or URIs containing credentials. When diagnostics are needed, log binding name, service label, parse status, and correlation ID.

## 11. Diagnosing Binding and VCAP_SERVICES Errors

| Symptom | Possible Cause | What to Check |
|---|---|---|
| `cf bind-service` reports service instance not found | Wrong instance name, different org/space, or provisioning incomplete | `cf services`, `cf service INSTANCE`, verify target org/space. |
| Broker returns error on bind | Plan not bindable, invalid parameters, quota/provider error | Inspect sanitized error description, broker operation/audit, and provider state. |
| Bind succeeds but app does not see service | App not restaged or binding not yet distributed | Run `cf restage APP`, check `cf env APP` with an authorized account. |
| `VCAP_SERVICES` lacks expected label | Service label differs from assumed name or app bound wrong instance | Check top-level keys and binding names in a protected payload inspection. |
| Multiple bindings share the same label | App picks the wrong first element | Filter by `name`, `instance_name`, or binding name per contract. |
| Credentials missing a field | Broker returns a different schema or invalid binding response | Compare the service contract and broker response; do not log secrets. |
| App reports authentication failed | Expired/wrong credentials, app hasn't picked up new version, or missing permissions | Verify binding version, restage, check provider and user privileges. |
| App connection times out | Network policy, routing, DNS, TLS, or provider unavailable | Check hostname/port, certificates, network, and provider health. |
| App keeps old connections after unbind | Old process/pool still running or not restaged | Restage/restart per rollout plan and close old connection pools. |

Basic diagnostic commands:

```bash
cf target
cf services
cf service orders-db
cf app orders-api
cf env orders-api
cf logs orders-api --recent
```

`cf env` can display secrets; run it only in a controlled terminal and never share raw output.

## 12. End-to-End Flow Testing

Test the broker, Cloud Controller, and consumer application together rather than testing only the bind handler.

| Scenario | Expected Result |
|---|---|
| Bind app to a valid service instance | Broker receives request, creates binding, and returns contract-compliant credentials. |
| Non-bindable broker or unsupported plan | Platform rejects binding; no unintended principal is created. |
| Bind with valid parameters | Broker validates and applies binding parameters properly. |
| Repeated bind with same binding ID | Broker returns an idempotent result without creating duplicate credentials. |
| App restaged after bind | `VCAP_SERVICES` contains the corresponding binding and the app connects. |
| App has multiple instances under same label | Adapter selects the right service instance by name/identifier. |
| Missing `VCAP_SERVICES` locally | Application uses separately provided local config or clearly reports missing configuration. |
| Unbind one app among multiple consumers | Only the corresponding binding is revoked; service instance stays active for other consumers. |
| Unbind followed by restage | New process no longer receives the deleted binding. |
| Credentials rotation | App switches to new credentials before old secret is revoked. |
| Logs/actuator/debug | No password, token, or full JSON credentials leaked. |

In integration tests, use synthetic `VCAP_SERVICES` fixtures and provider test doubles. Never use production credentials. Tests should also cover malformed JSON, missing keys, multiple bindings under one label, and mistyped credentials.

## 13. Common Design Mistakes

- **Hardcoding passwords in `application.yml`:** secrets travel with source code and leak easily.
- **Assuming `VCAP_SERVICES` contains only one binding:** the app can connect to the wrong service when multiple instances exist.
- **Picking the first element in the array:** binding order is not a stable identifier.
- **Logging the entire environment:** accidentally exposes credentials.
- **Forgetting to restage after binding:** running processes still use the old environment.
- **Confusing service keys with app bindings:** service keys do not automatically appear in an app's `VCAP_SERVICES`.
- **Deprovisioning immediately after unbind:** can delete resources still used by other applications.
- **Inventing a universal credentials schema:** different brokers return different fields; define clear contracts per service.
- **Rotating secrets at the provider without rolling out consumers:** apps keep old credentials and fail to connect after revocation.
- **Embedding `VCAP_SERVICES` in manifests:** creates a stale copy that overrides platform-managed data.

## 14. Implementation Checklist

- [ ] Service instance is provisioned and in a ready state.
- [ ] Application and service instance are within an org/space permitted to bind or validly shared.
- [ ] Catalog service/plan supports binding.
- [ ] Broker returns `credentials` matching the documented schema.
- [ ] `cf bind-service APP INSTANCE` completes successfully.
- [ ] Binding parameters contain only keys supported by the broker.
- [ ] Application is restaged to receive the new environment.
- [ ] Adapter reads `VCAP_SERVICES` by service label and instance/binding name.
- [ ] Application does not depend on array element ordering.
- [ ] Credentials are converted into strongly typed internal configuration and validated.
- [ ] Credentials are neither logged nor committed.
- [ ] Backing service connections use TLS and least-privilege access.
- [ ] Unbind is performed once a consumer no longer uses the binding.
- [ ] Unbinding does not trigger deprovisioning of the service instance if other consumers remain.
- [ ] A restage/rotation procedure exists for updating credentials.
- [ ] Tests cover multiple bindings, missing env, malformed JSON, and secret redaction.

## Conclusion

`cf bind-service` instructs Cloud Controller to create an association between an application and a service instance. Cloud Controller calls the service broker via the OSB API, receives credentials from the binding response, and delivers them to the application through `VCAP_SERVICES`. A Spring Boot application must look up the exact binding by service label and instance name, validate the credentials schema, and configure connections without exposing secrets. After binding, unbinding, or credential changes, restage/roll out so processes pick up the new configuration. By clearly separating application bindings, service keys, and deprovisioning while managing credentials across their lifecycle, Cloud Foundry applications can consume services safely and consistently.
