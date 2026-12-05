# Distinguishing Secret Renewal from Refreshing Beans That Use Secrets

A Spring Boot application can retrieve database passwords, API tokens, or dynamic credentials from HashiCorp Vault. These secrets have their own lifecycle managed by Vault; meanwhile, the Spring beans using them have a lifecycle managed by the application. The two lifecycles are related yet distinct.

**Lease renewal** extends the validity period of a dynamic secret. **Bean refresh** updates an object in Spring so that it uses new configuration values. A successfully renewed lease does not mean a bean must be recreated; conversely, refreshing a bean does not automatically renew a lease in Vault.

Clearly distinguishing these two operations avoids situations where an application uses expired credentials, recreates connection pools prematurely, or assumes a refresh endpoint has finished handling the secret lifecycle. This article explains dynamic secrets and KV secrets, lease renewal, secret rotation, Spring Cloud Vault, `@RefreshScope`, Config Server, connection pools, and the coordination workflow when credentials change.

## 1. Three Concepts with Different Lifecycles

You must distinguish three operations often loosely grouped together as “refreshing secrets”:

| Operation | Managing Component | What Changes? |
| --- | --- | --- |
| **Lease renewal** | Vault and the lease lifecycle manager | Extends the validity duration of the current lease; usually keeps credentials unchanged |
| **Secret rotation/reissue** | Vault secret engine or secret management workflow | Creates new credentials or updates the secret value; may produce a new lease |
| **Bean refresh** | Spring Cloud Context and the application | Refreshes Environment/rebinds or recreates the target bean so the application uses new configuration |

For example, with database credentials issued by Vault's Database Secrets Engine:

- Vault generates a temporary username/password along with a `lease_id`, lease duration, and `renewable` flag.
- If the lease is renewable, Vault extends the lifetime of the existing lease. The username/password usually remain unchanged.
- When new credentials are required, the application or integration requests a new secret; Vault issues a different credential pair and a new lease.
- If a bean or connection pool is holding the old credentials, the application needs an update workflow to adopt the new credentials and safely handle existing connections.

Lease renewal is not a password-changing operation. Bean refresh is not a lease-renewal command either. Both may be needed when a secret is rotated, but each operation solves a different part of the problem.

## 2. Overall Flow Between Vault and Spring

Vault manages secret lifetimes and usage permissions. Spring manages how values are loaded into the Environment, bound to beans, and used during requests.

~~~mermaid
flowchart TD
    V[Vault secret engine] -->|issue credential + lease| L[Lease lifecycle manager]
    L -->|renew lease| V
    L -->|rotation / new secret event| P[Secret property source]
    P --> E[Spring Environment]
    E -->|bind / rebind| B[Spring bean]
    R[Refresh event / Bus] --> E
    R --> S[@RefreshScope target invalidation]
    S -->|next invocation| B
    B --> D[DataSource / API client]
~~~

The flow can be viewed as two branches:

- Vault branch: issues secrets, manages leases, renews or issues new credentials.
- Spring branch: receives values, updates the Environment, and ensures running beans use the appropriate version.

If the application connects directly to Vault using Spring Cloud Vault, the application process can manage leases for the secrets it retrieves. If Config Server is the only component connecting to Vault, the lease lifecycle belongs to the Config Server process or server-side integration; Config Clients simply receive the configuration distributed by Config Server. You must clarify which component actually calls Vault before designing refreshes.

## 3. Dynamic Secrets and Leases in Vault

Dynamic secrets are generated on demand by Vault through a secret engine. For example, the Database Secrets Engine can create a dedicated database user for an application or workload. Vault returns data alongside lease metadata:

~~~json
{
  "lease_id": "database/creds/orders-service/<lease-id>",
  "lease_duration": 3600,
  "renewable": true,
  "data": {
    "username": "<generated-user>",
    "password": "<generated-password>"
  }
}
~~~

This is an illustrative response, not values for real use. `lease_duration` is the lease duration in seconds. `renewable` indicates whether the lease can be renewed. `lease_id` identifies the lease Vault uses for renewal or revocation.

When Vault generates dynamic credentials, the database is usually configured so those credentials carry appropriate privileges and lifetime. When the lease expires or is revoked, Vault can revoke the credentials in the database. Therefore, the application must track expiration times and avoid opening new connections with revoked credentials.

A lease can have a maximum limit. Even if a lease is renewable, Vault may reject renewal when hitting max TTL, when the authentication token expires, or when policies no longer permit it. Renewal does not guarantee a secret can live indefinitely.

## 4. What Does Lease Renewal Do?

Lease renewal asks Vault to extend the validity period of an existing lease. With dynamic database credentials, this operation typically keeps the username/password unchanged and only updates the lease expiration.

Example:

- Vault issues credentials at 09:00 with a 60-minute lease duration.
- The lease lifecycle manager sends a renewal request before expiration.
- Vault accepts and grants additional usage time to the lease.
- The application continues using the same credentials; there is no need to recreate beans just because the lease duration was extended.

Renewal only succeeds when the lease is renewable, the caller has renew permissions, and TTL bounds allow it. If Vault rejects renewal, the system must prepare to obtain new credentials or stop using the credentials before they are revoked.

Do not record lease IDs or renew requests containing lease IDs in logs. A lease ID is sensitive data; depending on the lease type and Vault configuration, someone possessing it along with required permissions can perform operations on the lease.

## 5. What Does Rotation or Reissuing Credentials Do?

Rotation changes the credentials in use. For dynamic secrets, the common approach is requesting Vault to issue new credentials, then switching the application to use them. The new lease has its own ID and lifetime. Old credentials may remain valid during a transition window or be revoked per policy.

For static secrets, rotation may involve updating a password or token on the target system and writing the new value into Vault. This is a secret replacement workflow, not renewing a dynamic lease.

A safe rotation workflow needs to coordinate:

1. Generate new credentials and verify the target system accepts them.
2. Place the new secret into the configuration source used by the application.
3. Refresh the Environment or reload secrets.
4. Create new or update beans/clients/connection pools holding the credentials.
5. Verify new connections work.
6. Wait for in-flight requests and transactions using old credentials to finish.
7. Revoke the old credentials once no workload still needs them.

If old credentials are revoked before every instance switches over, requests opening new connections may fail. For databases, determine how the database handles existing sessions when a user is revoked or dropped.

## 6. KV Secrets Are Not Dynamic Secrets

Not every secret in Vault has a lease.

| Secret Type | Example | Has a lease like a dynamic secret? | Change Mechanism |
| --- | --- | --- | --- |
| KV v1/v2 | API keys, manually managed passwords | Normally no | Write a new version/value and trigger the application to reload |
| Dynamic database secret | Username/password generated by Database Secrets Engine | Yes | Renew the lease or request new credentials |
| Dynamic cloud credential | Temporary credentials from the corresponding secret engine | Possibly | Renew or reissue depending on engine and lease |
| Vault token | Token authenticating a workload | May have its own TTL and renewability | Renew token or issue a new token via auth method |

KV v2 creates a version for each write, but that version is not a lease. You cannot call lease renewal to extend a KV value like a dynamic database credential. To change a KV secret, write a new version; then you need a mechanism for the application's property sources and beans to pick up the new value.

Also distinguish a secret's lease from the TTL of the Vault token used for authentication. Token expiration can cause the application to lose permission to read or renew secrets; renewing the token does not mean renewing the secret's lease. Each credential type has its own policies and lifecycle.

## 7. How Does Spring Cloud Vault Manage Leases?

Spring Cloud Vault integrates with Spring Vault to read secrets and manage leases for leased sources. The lease lifecycle mechanism can track issued leases, renew renewable leases, and handle secret reissuance when needed, depending on backend type, version, and lifecycle configuration.

Example application configuration using Vault and the Database Secrets Engine:

~~~yaml
spring:
  application:
    name: orders-service
  cloud:
    vault:
      uri: https://vault.internal.example
      authentication: KUBERNETES
      kubernetes:
        role: orders-service
      database:
        enabled: true
        backend: database
        role: orders-service
        username-property: spring.datasource.username
        password-property: spring.datasource.password
      config:
        lifecycle:
          enabled: true
          min-renewal: 10s
          expiry-threshold: 1m
~~~

The illustrative properties show:

- The application authenticates to Vault via Kubernetes auth.
- The Database Secrets Engine is enabled using role `orders-service`.
- The username/password are mapped into the corresponding properties for Spring Boot to configure the datasource.
- Lifecycle management is enabled for the Vault configuration supported by the integration.

Structure and applicability of lifecycle properties may vary across Spring Cloud Vault/Spring Vault versions. Before use, verify against the exact release train and documentation of your deployed version; do not copy settings from a different major version without checking. If using Config Server's Vault backend instead of clients connecting directly to Vault, identify that the lifecycle manager runs on the server side and verify whether the backend supports lease lifecycles for the secret type in use.

The application needs appropriate Vault permissions for the secret paths and required lease operations. With Kubernetes auth, use a dedicated role and service account per workload; never use a root token in applications.

## 8. Lease Lifecycle and Bean Lifecycle Are Two Separate Mechanisms

Spring Cloud Vault/Spring Vault manages leases at the Vault access layer. Spring Cloud Context manages refreshing the Environment and beans. Conceptually:

- The lease manager is responsible for renewing/revoking or requesting new secrets per the lease.
- Property sources/Environment supply values to Spring.
- `@ConfigurationProperties` or `@Value` inject values into application objects.
- `@RefreshScope` enables recreating target beans when the scope is refreshed.
- The DataSource or API client must have its own workflow for swapping credentials and managing resources.

When a lease is renewed successfully and credentials do not change, you normally do not need to refresh beans just to update the lease expiration. The application keeps using the same username/password.

When a secret is rotated or reissued, the value in the property source must be updated and beans holding a copy of the credentials must be rebound or recreated. Do not assume every lease event automatically refreshes every bean. Environment update behavior depends on the integration, property source type, and version. Check actual events and design explicit bean refresh steps.

Conversely, calling `POST /actuator/refresh` is not a Vault lease renewal operation. It refreshes application-side configuration using Spring Cloud Context; if the Vault integration does not request or process a new lease, this endpoint does not replace lease management.

## 9. Singleton Beans Can Hold Stale Credentials

Example of a service receiving a password through its constructor:

~~~java
@Service
public class LegacyDatabaseClient {

    private final String username;
    private final String password;

    public LegacyDatabaseClient(
            @Value("${spring.datasource.username}") String username,
            @Value("${spring.datasource.password}") String password) {
        this.username = username;
        this.password = password;
    }

    public void executeQuery() {
        // Uses the credentials captured when the bean was created.
    }
}
~~~

A singleton bean is created once in the application context. If the Environment receives a new password but the bean is not rebound or recreated, the `password` field still holds the old value.

This is why you must distinguish “the secret source changed” from “the bean received the new secret.” Checking that Vault or Config Server returns the new value is not enough; verify that the component connecting to the database or API actually uses the new credentials.

For immutable configuration, `@ConfigurationProperties` can be used for grouped binding. If a property group needs dynamic updates, choose a rebind/refresh scope mechanism and control the replacement of resources built from those properties.

## 10. Using @RefreshScope When a Bean Can Be Recreated

Example of an API client built from an endpoint and token:

~~~java
@Configuration
public class ProviderClientConfiguration {

    @Bean
    @RefreshScope
    ProviderClient providerClient(Environment environment) {
        String baseUrl = environment.getRequiredProperty(
                "payment.provider.base-url");
        String token = environment.getRequiredProperty(
                "payment.provider.api-token");

        return ProviderClient.builder()
                .baseUrl(baseUrl)
                .apiToken(token)
                .build();
    }
}
~~~

The bean is injected through a scoped proxy. When the refresh scope is invalidated, the old target is evicted from cache; the next invocation constructs a new target and reads current values from the Environment.

For this mechanism to take effect, the Environment must be updated before or during the refresh cycle. For clients reading directly from Vault, verify the property source received the new secret. For clients reading via Config Server, Config Server must serve the new secret before the Config Client refreshes.

Not every bean is suited for `@RefreshScope`. Beans managing thread pools, sockets, connection pools, or long-lived resources must handle resource closing and in-flight requests. Recreating a target may close the old resource; verify library semantics and design graceful replacement.

## 11. Be Especially Careful with DataSource and Connection Pools

Database credentials are typically captured when the connection pool is created. When a new password arrives, changing fields on a properties bean does not automatically change the credentials the pool uses to open new connections.

You may need to create a new pool with the new credentials and route traffic to it. A safe sequence typically includes:

1. Keep the old pool running while creating the new pool.
2. Verify the new pool can acquire connections with the new credentials.
3. Route new requests to the new pool.
4. Wait for transactions and requests using the old pool to finish.
5. Close the old pool and revoke the old credentials after the cutover completes.

If using `@RefreshScope` directly on a DataSource, invalidating the target may invoke destroy methods and close the old pool. That can disrupt requests currently using connections. Never assume refresh scope automatically performs safe draining or handover.

In production environments, consider a pool manager capable of controlled pool replacement, rolling restarts per instance, or deploying two credentials with an overlap window. If the database only permits one active password at a time, coordinate the password change order and rollout to avoid connection gaps.

## 12. When Config Server Intermediaries Fetch Secrets from Vault

In a centralized architecture, Config Server can connect to Vault and Git and return an Environment to multiple Config Clients. In this case, distinguish which process owns the lease:

- Config Server is the process calling Vault, so Vault authentication, policies, and lease lifecycles belong to the server/backend scope.
- Config Clients do not hold a Vault lease ID if they only receive properties from Config Server.
- Clients only know Config Server provides a configuration value; they need to refresh their Environment and beans when that value changes.
- If Config Server uses a Vault backend supporting lease lifecycles, inspect how the backend handles renewal/rotation in your running version. Do not infer that every composite repository automatically emits refresh events to all clients whenever a lease changes.

For example, a composite Git and Vault setup can keep non-sensitive properties in Git and secrets in Vault. Config Server returns the merged result to clients. In this model, avoid issuing Vault tokens to every client unnecessarily; however, restrict Config Server read permissions by application/profile because the server can return plaintext secrets.

When Vault issues a new secret, there must be a mechanism for Config Server to see the new value before clients can fetch it. A Git webhook does not automatically notify of Vault KV or dynamic secret changes. For Vault-originated changes, a dedicated event/refresh or check mechanism for the Vault backend is needed.

## 13. Coordination Sequence When a Secret Is Replaced

A rotation workflow can be broken into milestones so leases and beans are never confused:

| Stage | Vault | Spring Environment | Bean / Connection |
| --- | --- | --- | --- |
| Initial | Issues credential A and lease A | Contains credential A | Using credential A |
| Renewal | Renews lease A | Value remains A | Continues using A |
| Reissue | Issues credential B and lease B | May not have received B yet | Still using A |
| Config update | Lease B is valid | Property source updates to B | Bean may still hold A |
| Bean refresh | Not necessarily any Vault operation | Already contains B | New target uses B |
| Cutover complete | Lease A can be revoked | Current value is B | New connections use B; old connections drained |

Practical steps:

1. Determine whether the secret is a dynamic lease or a KV static value.
2. Confirm whether the current lease is renewable, how much TTL remains, and what the max TTL is.
3. If only extending lifetime, let the lease manager renew; do not recreate beans unnecessarily.
4. If replacing credentials, request Vault to issue new secrets or update KV per procedure.
5. Confirm the property source used by the application has received the new value.
6. Validate configuration and create new beans/clients/pools.
7. Test connectivity using the new credentials.
8. Drain old requests/connections before revoking the old lease or credentials.
9. Record the lease/secret version and config revision used by each instance, without logging secret values.

If old credentials are nearing expiration and new credentials have not been applied yet, alert and enforce a fail-safe policy. Do not wait until Vault revokes credentials to start refreshing beans.

## 14. Multiple Instances and Staggered Cutover Timing

Spring Cloud Bus can broadcast refresh events to multiple instances, yet each instance processes them asynchronously. One instance may already use the new secret while another instance is still using old credentials.

With dynamic database credentials, revoking the old lease immediately after broadcasting a Bus event can prevent unconverted instances from opening new connections. Therefore:

- Use an overlap window if the secret engine and target system permit it.
- Track the revision or secret generation of each instance.
- Revoke old credentials only once enough instances confirm adoption of the new credentials.
- If credentials cannot overlap, use rolling restarts or traffic orchestration workflows to control cutover timing.
- Define behavior when an instance is offline during rotation; that instance must fetch current credentials upon returning rather than using expired secrets.

There is no cluster-wide transaction spanning Vault lease rotation, Spring Environment refresh, and connection pool replacement. Observe per-instance state instead of treating HTTP 200 from a Bus endpoint as confirmation that all applications have switched over.

## 15. Testing Lease Renewal and Bean Refresh Separately

The two mechanisms require two distinct test suites.

**Testing the lease lifecycle:**

1. Use Vault dev/test with the Database Secrets Engine or a lease-supporting secret engine.
2. Fetch a secret and record TTL, renewable flag, and safe metadata.
3. Confirm the lease manager renews before expiration.
4. Check the new TTL and confirm credentials do not change if the operation is only a renewal.
5. Test non-renewable leases or exceeding max TTL to verify fallback/rotation.
6. Confirm lease IDs do not appear in logs.

**Testing the bean lifecycle:**

1. Start the application with credential A.
2. Confirm the bean/client/pool is using A.
3. Update the property source to credential B.
4. Broadcast a refresh event or invoke the appropriate refresh endpoint.
5. Confirm the new bean uses B.
6. Verify in-flight requests using the old bean complete safely.
7. Confirm old resources are closed after draining.
8. Verify invalid new configuration does not unexpectedly destroy active snapshots/connections.

You can use a diagnostic bean returning only a generation number or non-reversible fingerprint of credentials to confirm changes instead of printing passwords. Fingerprints must also be handled carefully if secrets have low entropy; using a revision ID issued by the pipeline or secret manager is preferable.

## 16. Troubleshooting Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Lease renewal fails | Non-renewable lease, expired token, missing policy capability, or hit max TTL | Check lease metadata, Vault auth, and policies; prepare new secret issuance |
| Vault renewed, yet bean still fails | Bean holds stale credentials or error is unrelated to TTL | Verify credentials, connectivity, and bean lifecycle; do not refresh solely on renewal |
| Lease expired, new connections fail | Application failed to obtain new credentials before Vault revoked old ones | Add TTL-based alerts and test rotation early |
| Vault issued new secret, yet client uses old value | Property source not updated or client not refreshed | Check backend, Environment, and refresh events |
| Refresh succeeds, yet datasource errors | Old pool not safely replaced or new credentials lack permissions | Check pool lifecycle and test new connectivity before shifting traffic |
| Some replicas still use old secret | Bus event missed or instance was offline | Track per-replica generation and force instances to fetch current config |
| KV secret does not rotate automatically | KV lacks dynamic secret lease lifecycles | Write a new version and trigger reload/refresh mechanisms |
| Config Server reads Vault, yet client misses new secret | Server has not refreshed backend or client has not fetched updated Environment | Check server and client states independently |
| Revoking old credentials disrupts requests | Revoked before old connections/requests completed | Use overlap, drain, and revoke only after verification |

Diagnose via two independent questions: is Vault still keeping the secret valid; and is the bean serving requests currently using the active credentials. Answer both using metadata, revisions, and connection status—never by printing secrets.

## 17. Securing and Observing the Secret Lifecycle

Lease metadata, lease IDs, Vault tokens, and secret values must all be protected. Key principles:

- Never log secrets, Vault tokens, lease IDs, or Vault API request/response bodies.
- Grant least-privilege policies: workloads only read needed paths and only renew/revoke leases within permitted bounds.
- Use Kubernetes auth, AppRole, or workload identity instead of root tokens.
- Protect connections to Vault with TLS and certificate verification.
- Monitor remaining TTL, failed renewals, secret rotations, and bean cutover durations.
- Attach non-sensitive revisions/generations to logs and metrics for traceability.
- Protect Actuator `env`, `configprops`, `refresh`, and Bus endpoints with authentication/authorization.
- Never store plaintext in Git, images, logs, crash dumps, or CI artifacts.
- Maintain emergency revocation procedures and verify instances still holding old credentials.

Do not grant broad revoke permissions to every application simply because they consume secrets. Normally, only the lease lifecycle manager or a dedicated workload identity needs renew/revoke capabilities. Clients should only hold the permissions required to read or consume secrets under the chosen architecture.

## 18. Design Principles

- Identify whether a secret is a dynamic lease, KV static value, Vault token, or externally managed credential.
- Use renewal to extend an existing lease; use rotation/reissue when new credentials are needed.
- Do not recreate beans merely because a lease was renewed if credentials did not change.
- Do not treat `@RefreshScope` or `/actuator/refresh` as a Vault lease renewal mechanism.
- Only refresh/rebind beans after the Environment has received the new secret.
- For DataSources and connection pools, design pool replacement, draining, and revocation in sequence.
- Track per-instance state when refreshing via Bus; do not assume cluster-wide cutover is synchronous.
- Record lease TTL, secret version, and config generation, but never log secret values.
- Test renewal failures, rotation, bean refresh, and rollbacks independently.
- Clearly define which process connects to Vault: Config Server or each Config Client.

Lease renewal ensures dynamic secrets remain valid per Vault policy; bean refresh ensures Spring objects use updated configuration values. When only renewing a lease, credentials typically stay unchanged and beans do not need recreation. When a secret is rotated or reissued, update the property source, refresh beans/clients, and safely transition connections before revoking old credentials. Managing these two lifecycles separately helps applications avoid expired secrets and prevents disruptions when changing credentials across multi-instance environments.
