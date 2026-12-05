# Credentials Rotated but Application Still Uses Old Information

After an administrator rotates a password or creates a new credential for a service, an application may continue connecting with old information. This commonly occurs when the broker updated the credential at the provider, yet the platform has not redistributed binding data, a Kubernetes Secret has not synced to the Pod, the application only reads configuration at startup, or a connection pool still holds older connections.

With a Spring Cloud Service Broker following the Open Service Broker API (OSB API), determine which credential layer is involved before acting. Platform credentials used to call the broker, broker credentials used to call the provider, and credentials received by an application via a service binding have separate lifecycles. Confusing these three layers can lead operators to rotate the wrong secret, restart the wrong component, or revoke credentials actively used by workloads.

## 1. Distinguishing Three Types of Credentials

A service broker system typically has at least three groups of authentication information:

| Credential Type | Usage Flow | Examples | Component to Update on Rotation |
|---|---|---|---|
| Broker API credentials | Platform calls broker | HTTP Basic username/password | Platform's broker registration configuration |
| Provider credentials | Broker calls provider | Cloud API token, database admin account, Kubernetes service account | Broker and provider adapter secrets/configuration |
| Service binding credentials | Application calls provisioned service | Database username/password, Redis password, endpoint token | Binding data, platform environment or Kubernetes Secret, and application |

This lesson focuses on the scenario where service binding credentials have changed yet the application still sends old credentials. Nevertheless, the first step is always confirming the exact credential type:

- If Cloud Controller cannot call the broker and gets 401, inspect broker API credentials.
- If the broker fails when calling the provider, inspect provider credentials.
- If both the broker and binding report success yet the application cannot connect to the database or queue, inspect service binding credentials and how the application loads them.

Do not use a database password as the Basic Auth password for the broker. Do not rotate a provider token just because one consumer app gets an authentication error. Do not change broker registration credentials to fix an app's database login failure.

## 2. Understanding the Service Binding Credentials Path

When the platform creates a service binding, the broker returns connection details in the OSB response. For an application binding, the response typically includes a `credentials` object:

```json
{
  "credentials": {
    "hostname": "db.internal.example",
    "port": 5432,
    "database": "orders",
    "username": "orders_app_v2",
    "password": "<secret-issued-for-this-binding>"
  }
}
```

The platform stores or distributes these values to the application via its own mechanism. Cloud Foundry typically places binding details in the `VCAP_SERVICES` environment variable. A Kubernetes operator/controller may write credentials into a Kubernetes Secret and mount it into Pods or inject it as environment variables.

Overview of the flow:

```mermaid
flowchart LR
    APP[Application] -->|uses binding credentials| PLATFORM[Platform binding data]
    PLATFORM -->|OSB bind / retrieve| BROKER[Spring Cloud Service Broker]
    BROKER -->|creates or retrieves credentials| PROVIDER[Database / Redis / provider]
    BROKER -->|credentials response| PLATFORM
    PLATFORM -->|VCAP_SERVICES or Secret| APP
```

When credentials change at the provider or broker, that change does not automatically cause a running application process to reload the new values. Check each step:

1. Has the provider accepted the new credential?
2. Has the broker updated or can it retrieve the new binding credentials?
3. Has the platform received the new binding data?
4. Have the workload's environment variables or Secrets changed?
5. Has the application process reloaded its configuration?
6. Has the connection pool opened new connections using the new credential?

Any incomplete step can cause the application to keep using old information even though earlier steps succeeded.

## 3. OSB API and Limitations of Binding Rotation

The OSB API defines primary operations for creating and revoking bindings:

- `PUT` service binding to create a binding and obtain credentials.
- `DELETE` service binding to revoke a binding.
- `GET` service binding if the broker declares the `bindings_retrievable` capability.

The OSB API does not define a generic update-binding endpoint equivalent to `PATCH` service instance. Therefore, you cannot assume that changing a password at the provider or calling `cf update-service` will automatically rotate credentials for every existing binding.

If the broker supports binding retrieval, a controller/platform can call `GET` service binding to fetch binding data per the corresponding capability and contract. That does not mean every platform automatically re-fetches the endpoint or updates the application environment. Verify the behavior of your platform.

Some brokers offer custom rotation workflows, such as issuing a new credential version, issuing a new service key, creating a replacement binding, or letting operators trigger rotation. This is implementation-dependent behavior. Read the broker contract and platform documentation before using it.

Do not re-call `PUT` bind with the same binding ID expecting the broker to generate a new password. OSB requires duplicate requests to follow idempotency semantics; the broker may return the existing binding. If you need a new credential, use a broker-supported rotation mechanism or a new binding identity via a cutover workflow.

## 4. Signs That the Application Is Still Using Old Credentials

Common indicators include:

- The application reports `authentication failed`, `password authentication failed`, or `invalid credentials` after a rotation.
- Some replicas work while other replicas consistently fail.
- Newly started Pods connect while older Pods fail to connect.
- Restarting the application temporarily fixes it, yet errors return after autoscaling.
- The Kubernetes Secret changed, yet container environment variables still hold old values.
- The Cloud Foundry service binding was updated at the broker, yet the app's `VCAP_SERVICES` does not reflect the change.
- Existing connections keep working, yet the connection pool fails when opening new connections.
- Long-running workers or batch processes still hold old configuration in memory.

Distinguish authentication errors from network or configuration errors:

| Symptom | Possibility to Check |
|---|---|
| Connection refused | Host, port, network policy, service availability |
| DNS resolution failed | DNS, endpoint, or search domain |
| TLS certificate error | CA, hostname, certificate rotation |
| Authentication failed | Username/password, credential version, secret injection |
| Permission denied after login | Roles, grants, database/schema permissions |
| Only some replicas fail | Uneven rollout, secret mount, or config cache |
| Old connections work, new connections fail | New credential not yet loaded or provider only allows a different credential |

Do not infer a stale credential solely from an HTTP 401 from the broker. Determine whether the response came from the broker, the provider, or the service the application is calling.

## 5. Layer-by-Layer Troubleshooting Workflow

### Step 1: Confirm Which Credential Was Rotated

Identify what changed:

- Broker API credentials updated in Cloud Foundry service broker registration or controller configuration.
- Provider credentials updated in the broker's secret store.
- Binding credentials replaced by the provider or broker for a specific service instance/binding.

Record the rotation timestamp, executing system, service instance, binding identity, and credential version. Never log passwords, tokens, or secret values into tickets or logs.

### Step 2: Verify the Provider Accepted the New Credential

Test authentication via a secure mechanism from a controlled client using a secret manager or secret injection. Do not put passwords directly on the command line, in shell history, or in CI logs.

Confirm:

- The new username/principal exists.
- The new credential was issued for the right provider, database, schema, or tenant.
- Required roles/grants are assigned.
- The old credential remains valid during transition if the workflow requires overlap.
- The provider is not enforcing an unexpected limit on concurrent connections or credential versions.

If the provider has not accepted the new credential, halt application rollout and fix rotation at the provider first. Do not force applications to switch to a non-working credential.

### Step 3: Verify the Broker Stored or Can Retrieve the New Binding

Determine which model the broker uses to store credentials:

- Storing binding records in the broker database.
- Storing secret references pointing to a secret manager.
- Retrieving credentials from the provider during binding retrieval.
- Generating dedicated credentials per binding.

Inspect the binding record via non-sensitive metadata: binding ID, instance ID, credential version, rotation status, and update timestamp. Never `SELECT` or print plaintext passwords to a terminal to compare.

If the broker only stores credentials at bind time, a change at the provider will not automatically update the binding record. Run the broker's rotation workflow to update binding metadata or create a replacement binding.

### Step 4: Verify the Platform Received the New Binding Data

Platforms may retain a copy of credentials after receiving the bind response. The broker having the new value does not guarantee the platform refreshed its copy.

Verify per platform mechanism:

- Cloud Foundry: inspect the service binding and `VCAP_SERVICES` of a freshly started process following the appropriate workflow.
- Kubernetes: check the Secret's `resourceVersion` or metadata version, then verify whether Pods mount/inject the new version.
- Custom operators: inspect reconcile status, events, and the timestamp of the latest Secret sync.

Do not print the entire `VCAP_SERVICES` or Kubernetes Secret to logs. When verification is needed, check only binding names, Secret names, key presence, version/timestamp, and authentication test results from a test application.

### Step 5: Verify the Application Reloaded Configuration

Applications may read credentials once at startup:

- Spring Boot bindings via environment variables or application properties are typically loaded into configuration objects when the `ApplicationContext` initializes.
- A Kubernetes Secret injected as environment variables is populated only when the container is created.
- A Secret mounted as a volume can update later, yet the application must re-read the file; files mounted via `subPath` behave differently and typically do not receive automatic updates.
- Config clients or secret manager SDKs may cache credentials until refresh/lease expiration.

Check process start time, pod creation timestamp, config reload events, and the credential version loaded by the application. Do not log secret values to confirm.

### Step 6: Inspect Connection Pools and Client Caches

Even when an application has loaded the new credential, its connection pool may still hold connections opened with the old credential. Some providers do not re-check passwords on already-authenticated connections; errors appear only when the pool opens a new connection.

Check:

- Is the pool reusing old connections?
- Are connection creation failures occurring after rotation?
- Has the pool been recycled or drained?
- Does the client SDK cache an authentication token?
- Do workers/background threads hold a singleton client created with the old credential?

After loading the new credential, open a new connection and confirm a test query succeeds. For systems serving live traffic, use a rolling restart or controlled pool rotation to avoid dropping all connections at once.

## 6. Cloud Foundry: VCAP_SERVICES and Restart/Restage

Cloud Foundry delivers service binding credentials to applications through the `VCAP_SERVICES` environment variable. The platform injects this payload into the application instance environment when the instance starts.

Abbreviated structure example:

```json
{
  "postgresql": [
    {
      "name": "orders-db",
      "instance_name": "orders-db",
      "binding_name": null,
      "credentials": {
        "hostname": "db.internal.example",
        "port": 5432,
        "username": "orders_app_v2",
        "password": "<redacted>"
      }
    }
  ]
}
```

If binding credentials are updated while the application is already running, existing processes do not automatically change their environment variables. Refresh application instances per platform behavior:

- Verify the service binding was updated by the platform.
- Restart or restage the application as required by your process and how the platform distributes environments.
- For apps needing staging/buildpacks to read service data, use restage when re-staging is required.
- Confirm all new instances receive the same binding version.
- Monitor health and database connectivity before revoking the old credential.

Restart typically spawns new processes and loads the current environment; restage also re-runs the staging phase. Do not blindly run bulk restages if apps have long builds or staging steps. Choose the operation fitting the change and verify behavior for your Cloud Foundry CLI/platform version.

Useful commands:

```bash
cf services
cf service orders-db
cf env orders-api
cf restart orders-api
```

`cf env` can display sensitive data inside `VCAP_SERVICES`. Only authorized personnel should run it; never copy output into tickets, chat, or logs. When verification is needed, confirm only service names, binding presence, and non-sensitive metadata, or use an internal tool that masks secrets.

If the broker changed credentials yet the Cloud Foundry binding was not updated, restarting the application will only reload the old data. Fix the binding/rotation at the broker and platform first, then restart/restage.

## 7. Kubernetes: Secrets, Environment Variables, and Volume Mounts

A Kubernetes controller can take credentials from an OSB binding response and create a Secret:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db-credentials
  namespace: production
type: Opaque
stringData:
  username: orders_app_v2
  password: managed-outside-git
```

This manifest illustrates structure only. Never commit real secrets to Git or a GitOps repository. Use an external secret manager, sealed/encrypted secret workflows, or appropriate protection mechanisms. Kubernetes Secrets are Base64-encoded in the API representation; Base64 is not encryption.

### 7.1. Secret Injected via Environment Variables

Deployment example:

```yaml
env:
  - name: DB_USERNAME
    valueFrom:
      secretKeyRef:
        name: orders-db-credentials
        key: username
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-db-credentials
        key: password
```

Environment variables are attached to the container when it is created. When the Secret changes, a running container's environment does not auto-update. New Pods must be created to load the new values, typically via a rollout restart or a controller that restarts Pods when the Secret version changes.

Operational commands:

```bash
kubectl rollout restart deployment/orders-api -n production
kubectl rollout status deployment/orders-api -n production
```

Restart only after confirming the new Secret is synced and the provider accepts the new credential. Monitor rollout status and readiness before revoking the old credential.

### 7.2. Secret Mounted as a Volume

When a Secret is mounted as a regular volume, kubelet can update projected files after a delay. However:

- The application must re-read the file to pick up new values.
- If the application only reads the file at startup, a restart or config reload is required.
- Mounts using `subPath` do not receive Secret updates via normal volume projection.
- Propagation timing depends on kubelet sync and caching strategy.

Example:

```yaml
volumes:
  - name: db-credentials
    secret:
      secretName: orders-db-credentials
containers:
  - name: orders-api
    volumeMounts:
      - name: db-credentials
        mountPath: /var/run/secrets/orders-db
        readOnly: true
```

The application can read username/password from files under `/var/run/secrets/orders-db`. If a reload mechanism exists, verify it watches the file projection and replaces the connection pool/client properly. Do not assume a file update means the client already uses the new credential.

### 7.3. External Secrets Operator or Secret Sync Controller

If using External Secrets Operator or a similar controller, there is an additional sync step from the secret manager into the Kubernetes Secret. Check:

- Did the external secret resource reconcile successfully?
- Has the refresh interval elapsed?
- Is the secret store provider returning the new version?
- Did the Kubernetes Secret `resourceVersion` change?
- Which policy triggers Pod restart/reload?

If the secret manager has the new version while the Kubernetes Secret has not changed, the fault lies in the secret sync layer. If the Secret changed while the Pod environment is stale, the fault lies in the Pod lifecycle. If the Pod received the new values yet connections still fail, inspect the application and provider.

## 8. Spring Boot Applications and Cached Configuration

Spring Boot applications typically load configuration when the `ApplicationContext` initializes. Example:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal.example:5432/orders
    username: "${DB_USERNAME}"
    password: "${DB_PASSWORD}"
```

In this example, `DB_USERNAME` and `DB_PASSWORD` represent values injected from the environment or a secret source. If the secret source changes, values inside the running process do not update automatically. Already-instantiated beans like `DataSource`, `HikariDataSource`, or client SDKs may retain old configuration.

There are three common approaches:

1. **Process restart:** the simplest and easiest to verify when configuration is read only at startup.
2. **Controlled refresh:** use a configuration refresh mechanism if the application is designed to refresh the datasource/client and close old connections safely.
3. **Dynamic credential provider:** use an SDK or secret manager client supporting refresh/leases with callbacks to update the connection pool.

Do not expose a public refresh endpoint to handle rotation. If using Spring Cloud refresh, secure the management endpoint, identify which beans are refreshable, and test replacing the `DataSource`/connection pool. Refreshing an `Environment` property alone does not guarantee the connection pool switched credentials.

With HikariCP or similar pools, consider:

- Creating a new pool/client with the new credential.
- Shifting traffic to the new pool.
- Draining the old pool and closing old connections.
- Monitoring connection creation failures.
- Revoking the old credential only when no consumers remain.

Do not set `maxLifetime` ultra-low as the sole measure. Pool lifetime recycles connections, yet it does not guarantee configuration objects are reloaded. The old credential inside the datasource will still be used when the pool opens new connections.

## 9. Safe Rotation Workflow with an Overlap Window

For production systems, design rotation so old and new credentials both work during a transition window if the provider supports multiple principals or simultaneous passwords.

Recommended workflow:

1. **Prepare:** identify every service instance, binding, application, batch job, and consumer using the credential.
2. **Create new:** create the new principal/credential version at the provider with least privilege required.
3. **Verify:** authenticate with the new credential from a controlled client.
4. **Update broker:** persist the new version in the binding store or trigger the broker's rotation workflow.
5. **Distribute:** update platform binding data, Kubernetes Secrets, or the secret manager.
6. **Roll out:** restart/reload each application instance or Pod using a rolling strategy.
7. **Verify:** confirm new instances open connections with the new credential and health/traffic remain stable.
8. **Drain:** wait for old connection pools and background workers to switch to the new credential.
9. **Revoke:** revoke the old credential once the overlap window ends and no legitimate consumer still uses it.
10. **Audit:** record credential version, timestamps, operator, scope, and outcome; never store secret values.

If the provider allows only one password per user, consider creating a second user with equivalent least-privilege permissions, migrating applications to the new user, and then disabling the old user. This is usually safer than changing the password in place on a user shared by multiple consumers.

The overlap window must have a clear expiration. Never leave old credentials active indefinitely, as doing so defeats the purpose of rotation.

## 10. Cutover When an OSB Broker Does Not Support Direct Binding Updates

When a broker lacks a rotation extension and the platform does not automatically refresh binding credentials, creating a replacement binding may be necessary. The exact procedure depends on platform capabilities:

**Parallel binding model:**

1. Create a new credential or a new binding with a separate binding ID if platform and broker permit.
2. Deliver the new credentials to the application via a new Secret/configuration.
3. Have the application open new connections and shift traffic.
4. Confirm no requests still use the old binding.
5. Unbind the old binding and revoke the old credential.

If the platform does not allow two equivalent bindings for the same consumer, you can use a service key, a replacement service instance, or a maintenance/cutover workflow supported by the platform. Do not assume a CLI command or OSB endpoint can create parallel bindings.

Service keys are usually intended for clients outside platform-managed applications; they do not automatically replace `VCAP_SERVICES` or Kubernetes Secrets used by workloads. Determine explicitly how the new credential will reach the right consumer.

For databases, another strategy is creating a new user on the same database, granting equivalent privileges, switching the application to the new user, and revoking the old user. This avoids provisioning a new database and minimizes disruption.

## 11. Specific Scenarios and Resolutions

| Scenario | Common Cause | Resolution |
|---|---|---|
| Provider password changed, broker still returns old credentials | Binding record not updated | Run rotation flow or update binding store per broker design |
| Broker returns new credentials, Cloud Foundry app still fails | Process still holds old `VCAP_SERVICES` | Verify binding state then restart/restage per platform |
| New Kubernetes Secret yet Pod still uses old password | Credentials injected via environment variables | Run rollout restart on workload |
| Secret volume updated yet app fails | Application does not re-read file | Enable safe reload or restart |
| Some Pods updated, some Pods old | Incomplete rollout or replicas outside Deployment | Check all workloads, Jobs, CronJobs, and workers |
| Pod uses new Secret yet connections still fail | `DataSource`/client cache or pool unchanged | Recreate client/pool and test new connections |
| New credential logs in yet queries fail | Missing grants/roles or wrong database/schema | Grant proper permissions and verify scope |
| Rotation breaks all apps simultaneously | Old credential revoked before rollout | Restore/issue new credential, use overlap and rolling cutover |
| Restart completed yet old value still used | Secret source un-updated or config precedence override | Trace secret source, env, config files, and mounted paths |
| Only batch jobs fail | Long-running Job or Pod not rolled out | Update CronJob template and handle running Jobs |

## 12. Checking Overridden Configuration Sources

Spring Boot can receive the same property from multiple sources: command line, environment variables, system properties, config files, Config Server, or a secret manager. A higher-precedence source can override a value updated elsewhere.

When an application still uses old credentials after restarting, check:

- Is an environment variable set from a different Secret?
- Does the Deployment declare an explicit `env` overriding `envFrom`?
- Does a ConfigMap or `application.yml` contain the old value?
- Are Helm values or GitOps manifests reconciling back to the old secret reference?
- Is Config Server serving an older version?
- Are there multiple profiles such as `dev`/`staging`/`prod` and is the active profile pointing to the wrong secret?
- Does the container image accidentally bake in a config file with old credentials?

Do not print the entire environment or Actuator `env` endpoint to logs. Use non-sensitive metadata such as source name, key reference, secret version, and load timestamp to determine precedence.

## 13. Verifying All Replicas Use the New Credential

An application with multiple Pods/instances can roll out unevenly. Checking only one Pod is insufficient.

Checklist:

- Desired replicas equal available replicas.
- No old Pods or old ReplicaSets are still receiving traffic.
- CronJob templates reference the new Secret.
- Long-running Jobs have been handled according to plan.
- Worker deployments and consumer deployments have been rolled out.
- The same Secret version is mounted/injected across every replica.
- Each replica has successfully opened at least one new connection.
- Authentication failure metrics have returned to baseline.

You can log a non-secret credential version metadata at startup, e.g., `credential_version=v7`. Never log weak password hashes or plaintext passwords for comparison. If a fingerprint is needed, use a version ID provided by the secret manager rather than hashing the secret value yourself.

## 14. Rollback and Recovery When the Old Credential Was Already Revoked

If the old credential was revoked before applications switched over, rolling back is not as simple as restoring the old environment. The provider will continue rejecting that credential.

Recovery workflow:

1. Create another new credential or restore the old principal per provider policy.
2. Grant the minimum required permissions.
3. Test the new credential with a test client.
4. Update the broker/platform secret source.
5. Roll out/reload applications and connection pools.
6. Monitor authentication errors and service availability.
7. Once stable, analyze rotation ordering to prevent recurrence.

Do not re-enable a compromised old credential just to speed up recovery without a risk assessment. If rotation was in response to a security incident, prioritize issuing a new credential and reviewing audit logs.

## 15. Logging, Auditing, and Security

Credential rotation requires traceability without storing secret values.

Audit records should include:

- Service instance ID and binding ID.
- Platform/namespace/consumer identity.
- Old and new credential versions (version IDs only).
- Actor or automation initiating rotation.
- Start, cutover, and revocation timestamps.
- Step statuses: provider updated, broker updated, platform synced, app rolled out, old credential revoked.
- Connection test results and count of consumers still on the old version.

Do not log:

- Passwords, API tokens, or private keys.
- `Authorization` headers.
- Full `VCAP_SERVICES`.
- Kubernetes Secret data.
- Raw bind responses or provider responses containing credentials.
- Environment dumps or full connection strings.

If usage of the old credential is detected after revocation, treat it as an investigation signal: there may still be an un-updated replica, worker, cron job, or external consumer.

## 16. Metrics and Alerts for Credential Rotation

Rotation progress can be tracked using bounded-label metrics:

| Metric | Meaning |
|---|---|
| `broker.binding.rotation.started` | Number of rotations started |
| `broker.binding.rotation.completed` | Number of rotations completed |
| `broker.binding.rotation.failed` | Number of failed rotations |
| `broker.binding.rotation.pending` | Number of non-terminal rotations |
| `broker.binding.credential_version_active` | Bindings per normalized version if cardinality is controlled |
| `application.auth.failures` | Consumer authentication errors |
| `provider.auth.failures` | Broker-to-provider authentication errors |

Do not include binding ID, application ID, username, or secret values in metric labels. Use controlled logs/traces to query individual rotations.

Useful alerts:

- Rotation has not completed past the expected deadline.
- Authentication failures spike after cutover.
- Consumers still use the old credential version near revocation time.
- Provider rejects the new credential.
- A group of Pods fails to complete rollout.
- Secret sync controller reports errors or version does not advance.

## 17. Incident Resolution Checklist

When an application still uses old credentials, follow these steps in order:

1. Confirm this is a service binding credential, not a broker API or provider credential.
2. Confirm the provider accepts the new credential.
3. Confirm the broker binding store or retrieval flow returns the new credential version.
4. Confirm the platform received the binding update or Secret sync succeeded.
5. Confirm new Pods/processes were created after the update timestamp.
6. Confirm the application reads the right secret source, keys, and profile.
7. Confirm all replicas, workers, Jobs, and CronJobs were updated.
8. Recreate connection pools/clients and test new connections.
9. Monitor authentication errors and traffic during the overlap window.
10. Revoke the old credential only when no legitimate consumer still uses it.
11. Record the audit outcome and close the rotation.

## 18. Testing Before Production Rotation

Have integration tests covering the full flow:

1. Create a service instance and initial binding.
2. Verify the broker returns the initial binding credential version.
3. Rotate the provider credential and trigger the broker rotation flow.
4. Verify binding retrieval or replacement returns the new version per contract.
5. Verify the platform/controller updates `VCAP_SERVICES` or the Kubernetes Secret.
6. Verify environment variables change only after creating a new process.
7. Verify Secret volume updates and application reloads when using file mounts.
8. Verify connection pools open new connections with the new credential.
9. Keep the old credential during overlap and verify rolling consumers experience no disruption.
10. Revoke the old credential and verify no consumer still needs it.
11. Verify missed old Pods/workers are detected via metrics or audits.
12. Test rollback when the provider rejects the new credential.
13. Verify responses/logs/events contain no secrets.
14. Verify repeated rotations do not create duplicate bindings or credential resources.

Tests should cover a long-running consumer, a newly created Pod, a background worker, and a scheduled Job. These groups have different lifecycles and are easily missed during rotation.

## 19. Design Mistakes to Avoid

| Mistake | Consequence | Fix |
|---|---|---|
| Changing provider password without updating binding record | Broker keeps returning old credentials | Implement a rotation workflow synchronizing provider and binding store |
| Assuming OSB has a generic update-binding endpoint | Calling wrong API or unsupported operation | Use retrieval/rotation extensions or binding replacement |
| Calling `PUT` bind on the same binding ID for a new password | Broker may idempotently return the old binding | Use a rotation mechanism or new binding ID per contract |
| Revoking old credential immediately after creating the new one | Old Pods/processes lose connectivity | Use an overlap window and rolling cutover |
| Only updating the Kubernetes Secret | Pod environment variables stay stale | Roll out Pods or use proper volume reload |
| Restarting only one replica | Other replicas still use old secret | Track all Deployments, Jobs, and workers |
| Refreshing Spring Environment while keeping old `DataSource` | Connection pool keeps using old credential | Recreate pool/client and drain old connections |
| Verifying by printing passwords | Secrets leaked via logs and terminals | Check version metadata and authentication outcomes |
| Checking only login without checking permissions | Application logs in yet queries are denied | Check roles/grants/database scope |
| Lacking credential version audits | Hard to find consumers that have not cut over | Track versions and rotation status |

## 20. Conclusion

When credentials have rotated yet an application still uses old information, trace from the provider to the broker, platform binding, secret injection, process configuration, and connection pool. The OSB API provides bind, unbind, and binding retrieval when advertised by the broker; there is no universal update-binding operation across all platforms to swap credentials automatically. Cloud Foundry may require restarting or restaging applications to reload `VCAP_SERVICES`. Kubernetes requires creating new Pods if Secrets are injected via environment variables; Secret volumes require applications to re-read files, and connection pools still must be replaced or drained. A safe rotation workflow creates the new credential, verifies it, distributes it, rolls out workloads, verifies every consumer, and only then revokes the old credential. This approach lowers disruption risk and pinpoints exactly which layer has not picked up the new credential.
