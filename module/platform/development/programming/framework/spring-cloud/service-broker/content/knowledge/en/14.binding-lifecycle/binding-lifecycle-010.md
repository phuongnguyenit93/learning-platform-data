# Distributing new credentials and ending the transition window safely

Credentials for a service binding allow an application to access a database, cache, message broker, or other managed resource. Over time, credentials may need to be replaced due to scheduled rotation, personnel changes, suspected exposure, security policy updates, or provider requirements to revoke old keys. Revoking active credentials before the application receives and verifies the new credentials can cause the application to lose connectivity and disrupt service.

A safe rotation workflow must establish a controlled transition window: new credentials are issued and distributed, consumers switch over to using them, the broker verifies the new connection, and only then are the old credentials revoked. The transition window must be long enough for rollout and connection pool refresh, yet bounded so old credentials do not remain active indefinitely.

In the `SPRING_CLOUD_SERVICE_BROKER` module, credentials are typically generated during service binding and returned in the OSB API response. The broker manages the binding lifecycle and integrates with the backing service; the platform distributes binding details to applications through its own mechanism. This lesson shows how to coordinate those components to rotate credentials without breaking consumer access.

## Learning objectives

After this lesson, you will be able to:

- Explain why credential rotation is needed and why a transition window is required.
- Distinguish application credentials, broker administrative credentials, and platform authentication details.
- Design a workflow that issues new credentials concurrently with old credentials.
- Distribute and verify new credentials before revoking old credentials.
- Choose a grace period based on rollout, connection pools, token TTL, and consumer characteristics.
- Handle errors, retries, rollbacks, and reconciliation during rotation.
- Organize rotation logic in Spring Cloud Service Broker and integrate a secret manager.
- Understand the boundaries of the OSB API when updating existing binding information.

## 1. Binding credentials and reasons to rotate

When the platform calls bind for a service instance, the broker may create a dedicated principal or credential on the backing service and return access details to the platform. For example, a PostgreSQL binding might contain a URI, username, password, and TLS mode:

```json
{
  "credentials": {
    "uri": "postgresql://db.example.internal:5432/orders",
    "username": "orders_app_v1",
    "password": "<secret>",
    "sslmode": "require"
  }
}
```

`<secret>` is merely an illustrative placeholder. Real credentials must be randomly generated or obtained from the provider's secure provisioning mechanism. Never put real passwords into documentation, source code, logs, or shared examples.

Credentials may need rotation for many reasons:

- **Scheduled expiration:** policy requires rotating passwords, tokens, or certificates periodically.
- **Suspected exposure:** a secret appeared in logs, tickets, shell history, or an untrusted system.
- **Permission changes:** the application needs reduced privileges, a role change, or narrowed access scope.
- **Personnel or system changes:** old accounts must be revoked when consumers or owners change.
- **Provider requirements:** the provider forces replacement of keys, certificates, or authentication details.
- **Incident recovery:** old credentials may have been disabled or no longer satisfy policy.

### 1.1. Distinguishing three types of credentials

Inside a broker, multiple credentials with different permissions and lifecycles can coexist:

| Type | Principal using it | Examples | Management approach |
|---|---|---|---|
| Binding credentials | Application or consumer | Database user/password, queue access token | Rotate per binding; grant least privilege and revoke per consumer. |
| Provider credentials | Used by broker to call the backing service system | Database or cloud admin API token | Store in a secret manager; never return to applications. |
| Platform-to-broker credentials | Used by platform to authenticate when calling the broker | HTTP Basic credentials or configured broker auth mechanism | Manage independently from individual binding credentials. |

Never use a provider admin credential as a binding credential. If an application receives the administrative credentials the broker uses to provision databases, the application could affect multiple tenants or resources outside its scope.

## 2. Why is a transition window needed?

Suppose the `orders-api` application is using the database user `orders_app_v1`. The broker creates a new user `orders_app_v2` and revokes the old user immediately. If the application still holds the old password in environment variables, secret stores, connection pools, or un-restarted processes, new connections may be rejected.

A safe workflow keeps both credentials valid during the transition window:

```mermaid
flowchart LR
    A[Old credentials remain valid] --> B[Issue new credentials]
    B --> C[Distribute new secret]
    C --> D[Consumer switches to new secret]
    D --> E[Verify new connection]
    E --> F[Grace period]
    F --> G[Revoke old credentials]
    G --> H[Only new credentials remain valid]
```

During the overlap, older application instances can finish rolling out while newer instances already use the new credentials. Once sufficient evidence shows consumers have switched over, the broker revokes the old credentials and ends the rotation.

### 2.1. Principle of two coexisting credential sets

If the provider supports multiple principals or multiple concurrent secrets, create an independent new credential set. Do not overwrite the old user's password right when starting rotation. A parallel approach lets the broker:

- Keep running applications connected using the old credentials.
- Distribute the new credentials to the next application version.
- Verify permissions and connectivity of the new credentials before shifting traffic.
- Fall back to the old configuration if rollout fails while old credentials remain valid.

Not every provider supports two concurrent credentials. If only one secret can be replaced in place, the broker must coordinate a maintenance window or provider-specific rotation mechanism, and clearly communicate disruption risk. Zero downtime cannot be promised when the backing service does not support overlap.

### 2.2. A grace period is not infinite time

A grace period is the interval during which old credentials remain permitted after new credentials have been issued or distributed. This interval must have a clear start time, expiration time, owner, and termination condition.

Leaving old credentials active indefinitely significantly reduces the security benefit of rotation. Ending too soon can disconnect consumers that have not finished updating. Therefore, the grace period must be grounded in deployment characteristics and bounded by a deadline.

## 3. Boundaries of the OSB API during credential rotation

The OSB API defines standard operations such as catalog, provision, update service instance, deprovision, bind, and unbind. In particular, `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` creates a binding and the broker returns credentials in the binding response when the operation finishes.

The OSB API does not define a dedicated standard endpoint like "rotate credentials" or "update credentials of an existing binding." Therefore, the broker must not assume the platform will automatically receive new secrets simply because the broker changed a password at the provider or updated its internal database.

Common implementation approaches:

1. **Create a new binding:** generate new credentials under a different `binding_id`, distribute to the consumer, verify, and then unbind the old binding. This fits when the provider supports multiple principals and the platform allows multiple bindings on the same instance.
2. **Use the provider's rotation mechanism:** the provider creates a new secret version or allows multiple active keys. The broker coordinates consumer updates through the platform's own mechanism or secret manager.
3. **In-place rotation:** the provider replaces the credentials of an existing principal. This is safe only when consumers can update synchronously or the provider supports an overlap mechanism.

The OSB API includes the `bindings_retrievable` capability so the platform can re-fetch binding details via the fetch endpoint when needed. This capability supports recovering binding data per contract; it should not be treated as a push notification mechanism or a guarantee that every platform will automatically refresh application environments as soon as credentials change.

The platform may need to restart/re-stage applications, update secret references, or use a dedicated refresh mechanism. The broker must clearly establish how the platform receives new details before revoking old credentials.

## 4. Rotation state model

Rotation is a multi-step workflow, so store dedicated state rather than simply overwriting a password field in the binding record.

A reference internal state model:

| State | Meaning |
|---|---|
| `ACTIVE_OLD` | The current binding is using the old credentials. |
| `ROTATION_REQUESTED` | A rotation request was received and passed initial validation. |
| `NEW_CREDENTIALS_ISSUED` | The provider created the new credentials. |
| `NEW_CREDENTIALS_STORED` | The new secret is securely stored with a version/reference. |
| `DISTRIBUTING` | The platform or secret distribution mechanism is updating consumers. |
| `VERIFYING_NEW` | The broker/consumer is verifying connectivity and permissions with the new credentials. |
| `GRACE_PERIOD` | Both old and new credentials remain valid within the defined window. |
| `OLD_CREDENTIALS_REVOKED` | Old credentials have been revoked at the provider. |
| `COMPLETED` | Rotation finished and only the new credentials remain valid. |
| `FAILED` | Rotation ended in failure; actual state and next actions are recorded. |
| `RECONCILIATION_REQUIRED` | The broker is uncertain how far the provider or consumer has transitioned. |

These are internal states, not standard OSB API values. The state transitions can be represented as follows:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE_OLD
    ACTIVE_OLD --> ROTATION_REQUESTED
    ROTATION_REQUESTED --> NEW_CREDENTIALS_ISSUED
    NEW_CREDENTIALS_ISSUED --> NEW_CREDENTIALS_STORED
    NEW_CREDENTIALS_STORED --> DISTRIBUTING
    DISTRIBUTING --> VERIFYING_NEW
    VERIFYING_NEW --> GRACE_PERIOD: Consumer uses new secret
    VERIFYING_NEW --> FAILED: Verification failed
    GRACE_PERIOD --> OLD_CREDENTIALS_REVOKED: Expired and conditions met
    OLD_CREDENTIALS_REVOKED --> COMPLETED
    DISTRIBUTING --> RECONCILIATION_REQUIRED: Outcome unknown
    VERIFYING_NEW --> RECONCILIATION_REQUIRED: Consumer/provider timeout
    RECONCILIATION_REQUIRED --> DISTRIBUTING: Resume distribution
    RECONCILIATION_REQUIRED --> GRACE_PERIOD: New consumer verified
    RECONCILIATION_REQUIRED --> FAILED: Cannot recover
    FAILED --> [*]
    COMPLETED --> [*]
```

Do not transition to `COMPLETED` merely because the provider created a new secret. Rotation completes only when the consumer has switched to the new secret, old credentials have been revoked, and the broker has recorded the terminal state.

## 5. Step-by-step safe rotation workflow

### Step 1: Identify the affected binding and consumer

The broker needs to know which binding uses credentials that are expiring or need replacement. At minimum, identify:

- `instance_id` and `binding_id`.
- Service, plan, and associated provider resource.
- Consumer/application or secret reference using the binding.
- Current credential version.
- Permissions of the old credentials and resources they can access.
- Whether other consumers share the same principal.

Prefer dedicated credentials per binding. If multiple applications share a single database user, it is hard for the broker to know which consumers have switched over, and revoking the secret can disrupt multiple applications at once.

### Step 2: Check rotation preconditions

Before creating a new secret, check:

- Whether the provider supports multiple credentials or overlap.
- Whether the current binding is active and the consumer is still operating.
- Whether another update, unbind, or rotation operation is running on the same binding.
- Whether the consumer has a mechanism to receive the new secret and reload/restart.
- Whether the secret manager is available and has permission to write a new version.
- Whether provider quotas or principal limits allow another principal.
- Whether the grace period and deadline fit the deployment schedule.

If there is no way to distribute or verify new credentials, do not revoke old credentials on an automated schedule. Switch to a controlled operational procedure or schedule a change with downtime.

### Step 3: Issue new credentials

The provider adapter creates a new principal or secret with the minimum required permissions. For example, instead of changing the password of `orders_app_v1`, the broker creates `orders_app_v2` and grants permissions on the exact database/schema the application needs.

If the provider supports secret versioning, you can keep the same principal and create a new password/key version per the provider's mechanism. However, verify that the old version stays active during the transition window. Do not assume creating a new version automatically preserves the validity of the old version.

### Step 4: Store the new secret securely

The broker stores the secret in a secret manager or encrypted store. The binding record should keep only the required reference/version, for example:

```json
{
  "binding_id": "orders-binding-02",
  "credential_version": 2,
  "secret_reference": "secret://broker/bindings/orders-binding-02/v2",
  "rotation_state": "NEW_CREDENTIALS_STORED"
}
```

This is illustrative internal metadata, not an OSB API response. Never store raw passwords in operation tables, logs, event payloads, or unprotected databases. If a worker needs to read the secret, it should fetch it from the secret manager using least privilege and only for as long as needed.

### Step 5: Distribute the new credentials

Distribution delivers the new secret to the consumer via a mechanism supported by the platform. This can be:

- Creating a new binding and letting the platform supply the new credentials to the application.
- Updating the secret reference in the secret manager used by the application or deployment system.
- Emitting an event/new version to the controller or agent responsible for updating workloads.
- Performing a rollout/restart following the platform's deployment process.

Never send passwords via email, chat, logs, or an unprotected event bus. Events should contain the secret reference/version, not the raw secret.

### Step 6: Verify the consumer uses the new credentials

Verify from the consumer side or via an equivalently scoped health probe:

- Connection to the right endpoint succeeds using the new credentials.
- Read/write or queue access permissions match requirements.
- TLS and certificate validation work.
- Connection pools have established new connections and no longer depend on the old secret.
- Application replicas or instances have finished rolling out.
- Error rates, authentication failures, and latency do not spike abnormally.

Checking only that the secret was written to the secret manager is insufficient. Consumers may still hold old environment variables or old connection pools. The broker needs a meaningful verification signal before starting revocation.

### Step 7: Start and monitor the grace period

After verifying the new consumer, the broker records `grace_period_started_at` and `grace_period_ends_at`. During this time:

- New credentials are used for new connections.
- Old credentials keep working so any straggling consumers can finish switching over.
- The broker monitors authentication events using the old secret if the provider supplies auditing.
- Do not extend the grace period indefinitely without justification and an accountable owner.

If there are multiple consumers, start the grace period clock only after the last consumer has received the new secret or after a confirmed rollout milestone. An overall deadline is required so an unreachable consumer does not keep old credentials active forever.

### Step 8: Revoke the old credentials

When the grace period ends and all termination conditions are satisfied, the broker calls the provider to revoke the old principal/key. Then verify:

- Old credentials cannot establish new connections.
- New credentials continue working.
- Other bindings/consumers are unaffected.
- The provider no longer has the old principal or secret version in an active state.
- The old secret is deleted or retained per retention/forensics policy.

Only after verifying successful revocation should rotation be marked `COMPLETED`.

## 6. Determining a reasonable grace period

There is no single grace period duration that fits every system. Duration should be based on the longest time a consumer may need to receive and start using the new secret.

| Factor | Why it matters |
|---|---|
| Rollout duration | Replicas may update in waves and not restart simultaneously. |
| Connection pools | Existing connections may stay open after secret configuration changes. |
| Token TTL | Already issued tokens may remain valid until TTL expiry even after signing secret changes. |
| Long-running jobs | Workers or batch jobs may hold old connections for extended durations. |
| Offline consumers | A paused workload may not yet have received the new secret. |
| Secret caching | Secrets may be cached in processes, sidecars, or agents. |
| Deployment schedule | Some environments allow rollouts only inside maintenance windows. |

For example, an application has 8 replicas, rollout takes up to 15 minutes, connection pools can hold connections for 20 minutes, and background jobs run up to 30 minutes. The grace period must account for these durations plus buffer time, rather than relying only on when the secret was updated in the store.

### 6.1. Setting both minimum and maximum bounds

A policy may define:

- **Minimum duration:** do not revoke old credentials before the new consumer is verified and old connections have had a chance to finish.
- **Maximum duration:** past the deadline, if consumers still have not switched over, raise an alert and require an operational decision; do not silently extend indefinitely.
- **Early termination condition:** if old credentials are suspected compromised, immediate revocation under incident response may be required, accepting an evaluated service impact.

### 6.2. Do not rely on the clock alone

Elapsed time does not prove consumers have switched over. Whenever possible, combine the deadline with verification signals: active secret version in use, health check results, provider audit logs, or platform rollout status. If consumer signals cannot be collected, document the level of uncertainty and apply a time policy approved by an accountable owner.

## 7. Error handling and rollback during transition

Rotation can fail at any step. Recovery behavior depends on whether the new credentials have been issued, distributed, or used.

| Failure point | Safe action |
|---|---|
| Provider fails to create new credentials | Keep old credentials; terminate attempt or retry per error classification. |
| Secret manager fails to save new secret | Do not distribute; check whether provider secret needs deletion/compensation. |
| Platform fails to distribute new secret | Keep old secret; retry distribution or switch to manual deployment procedure. |
| Consumer fails to connect with new secret | Keep old secret; inspect permissions, endpoint, TLS, and secret format. |
| Only some replicas switched over | Continue rollout or roll back switched replicas; do not revoke old secret yet. |
| Provider times out revoking old secret | Query actual state before retrying; do not assume secret is revoked. |
| Old secret exposed during grace period | Trigger incident response; evaluate shortening overlap and impact mitigation options. |

### 7.1. Rollback before revoking old credentials

If the new consumer fails to work and old credentials remain valid, the broker can ask the platform to revert to the old secret reference/version. After verifying the old consumer works, the broker can revoke the unused new credentials and mark the rotation failed.

Do not delete the new secret before confirming no consumer is using it. If part of the workload already switched over, coordinate a rollback rollout or fix forward rather than revoking immediately.

### 7.2. Cannot roll back after old credentials are revoked

Once the provider has invalidated the old credentials, do not assume they can be restored. If the new credentials fail, fix or issue another credential set, redistribute, and verify. That is a new rotation or new recovery operation, not merely resetting the old rotation state back to the start.

### 7.3. Unknown outcomes require reconciliation

If the broker times out calling the provider to create or revoke a secret, the outcome may be unknown. The broker must query the provider using the stored principal ID, key ID, or operation ID. If the new secret was created but the broker failed to save the reference, locate and re-attach that resource or revoke it cleanly. If the revoke command succeeded but the response was lost, do not continue treating the old credentials as active.

## 8. Idempotency and synchronizing multiple rotations

A binding may receive multiple rotation requests due to schedules, incidents, or retries. The broker must avoid running two concurrent workflows that cause consumers to receive inconsistent secret versions.

### 8.1. Locking by binding and version

Each rotation needs a `rotation_id`, `binding_id`, `old_credential_version`, and `new_credential_version`. New versions increase monotonically or use unique IDs issued by the secret manager.

The broker should ensure at most one active rotation per binding via transactions, unique constraints, or optimistic locking. If a request repeats the same `rotation_id`, return the state of the current rotation instead of issuing another new secret.

### 8.2. Idempotency in the provider adapter

If the provider supports idempotency keys, pass a stable key tied to the creation or revocation step. Otherwise, the adapter must look up the principal/key before creating again. For example, when a worker restarts after the provider already created user `orders_app_v2`, the worker must find that user rather than creating a third user.

### 8.3. Do not mix credential versions

New secret references must tie to an explicit version. Do not overwrite a shared secret path without retaining history or having an atomic switch mechanism. If a consumer reads username and password fields from two different versions, it can construct an invalid credential pair. Distribute an atomic secret object/version containing all required fields.

## 9. Integration with Spring Cloud Service Broker

Spring Cloud Open Service Broker provides models for binding requests/responses and service interfaces to implement bind/unbind. Credential rotation is usually additional broker or provider-adapter business logic, because the OSB API lacks a standard rotate binding operation.

An architecture may include:

| Component | Responsibility |
|---|---|
| `BindingRepository` | Stores binding ID, consumer, secret reference/version, and state. |
| `CredentialRotationService` | Orchestrates the rotation workflow and controls state transitions. |
| `ProviderCredentialAdapter` | Creates, verifies, and revokes credentials on the backing service. |
| `SecretManagerClient` | Securely stores and reads secret versions. |
| `DistributionAdapter` | Updates secret references or requests platform/controller rollout. |
| `CredentialHealthChecker` | Verifies connectivity and permissions using new credentials. |
| `RotationWorker` | Executes background steps, retries, and reconciliation. |

Example internal model:

```java
public record CredentialRotation(
        String rotationId,
        String bindingId,
        int oldVersion,
        int newVersion,
        RotationState state,
        Instant gracePeriodEndsAt
) {}
```

This model is solely an illustrative internal structure. It is not a standard request/response class of Spring Cloud Open Service Broker.

### 9.1. Orchestrating the workflow

A business service can implement logic as a pipeline:

```java
public Mono<RotationResult> rotate(BindingRecord binding) {
    return providerAdapter.issueNextCredential(binding)
            .flatMap(issued -> secretManager.storeVersion(binding.id(), issued)
                    .flatMap(secretRef -> distributionAdapter.publish(binding, secretRef))
                    .then(healthChecker.verify(binding, issued))
                    .then(rotationRepository.markGracePeriod(binding.id())));
}
```

This is pseudocode illustrating the steps, not exact Spring Cloud Open Service Broker APIs. A real implementation must persist state after each step, avoid holding raw secrets in closures/logs, and handle errors at each stage. Do not wrap the entire pipeline in a single database transaction because the provider, secret manager, and platform are independent systems.

### 9.2. Workers, operations, and durability

Rotation can span multiple rollouts and a grace period, so do not keep an HTTP request open for the entire duration. Use durable jobs/workers or schedulers to continue steps over time. Persist `next_action_at`, state, attempts, provider request ID, and deadlines.

The OSB API provides async operation tracking for operations defined by the contract. If rotation is initiated via a broker-specific mechanism, do not invent a non-standard OSB endpoint and assume every platform understands it. Use a dedicated administrative/automation API or an agreed platform mechanism. If rotation is tied to a new bind, follow the binding contract and actual async capabilities of the implemented OSB API version.

### 9.3. Distribution does not mean consumers reloaded

The broker may write a new secret version successfully while application processes still use old configuration. For example:

- Environment variables are usually read only at process startup; updating environment variables does not automatically change values inside a running process.
- Secret volumes may be updated by the platform, but the application must re-read the file or be restarted per deployment mechanics.
- Connection pools may hold connections authenticated with old credentials until the pool creates new connections or reaches max lifetime.

Therefore, `DistributionAdapter` must explicitly report whether the update was sent, rolled out, or verified. Use a "secret updated" signal to start the grace period only if policy has determined that signal is sufficiently reliable.

## 10. Practical example: rotating a PostgreSQL user

The `orders-api` application currently uses user `orders_app_v1` with permissions on the `orders` database. The broker needs to rotate the password due to expiration.

1. The broker reads the current binding and confirms no other rotation is running.
2. The provider adapter creates user `orders_app_v2` with equivalent least-privilege permissions.
3. The secret manager saves a new version containing the new user's URI, username, and password.
4. The platform/deployment controller updates the secret reference for `orders-api` replicas.
5. Replicas roll out; the health checker attempts connections and runs a permission check query with the new user.
6. The broker records that all consumers switched to the new version and begins the grace period.
7. During the transition window, PostgreSQL audits are monitored to detect connections still using the old user.
8. Once the grace period ends and conditions are met, the broker revokes or drops user `orders_app_v1`.
9. The broker verifies the old user can no longer log in, the new user continues working, and marks rotation complete.

If a replica has not rolled out yet, the broker keeps the old user during the grace period and raises an alert. If rollout fails, deployment can revert to the old secret version while the old user remains valid. If the old user is suspected compromised, operators can decide to revoke early and accept controlled downtime.

## 11. Security and auditing throughout rotation

Rotation is sensitive because it creates and revokes access permissions. Ensure:

- Only authorized principals/workers can initiate or approve rotation.
- Secrets are generated with sufficient entropy and never reused across bindings.
- New secrets are stored in a secret manager or encrypted store with access controls.
- Events, queue messages, and operation records contain only secret references/versions, never passwords/tokens.
- Request bodies, provider responses, and full `credentials` are never logged.
- Auditing captures the initiator, affected binding, old/new versions, distribution time, and revocation time.
- Revocation is verified at the provider; do not merely mark `REVOKED` in the broker database.
- Old secrets are purged per retention policy after completion and once no longer needed for incident investigation.
- Credentials follow least privilege and are not shared across consumers when avoidable.

If a secret exposure is detected, incident response may prioritize immediate revocation over maintaining overlap. Record the decision, evaluate affected consumers, and provide a recovery path; never automatically extend the grace period merely to avoid application errors.

## 12. Observability and alerting

Useful metrics:

- Number of bindings with expiring credentials.
- Number of rotations by state: `DISTRIBUTING`, `VERIFYING_NEW`, or `GRACE_PERIOD`.
- Rotation age and count of deadline breaches.
- Success rate of new connection verification.
- Authentication failure counts by credential version.
- Number of old credentials still active past the grace period.
- Retry counts, provider timeouts, and reconciliations requiring intervention.

Logs should include `binding_id`, `rotation_id`, permitted provider resource ID, version, and correlation ID. Never put secrets or tokens in metric labels because metrics are typically retained long-term and accessible by many teams.

Alert when a rotation nears the end of its grace period without consumer verification, when old credentials are still in use past the deadline, or when provider revocation fails. A rotation stuck in an intermediate state too long must have an accountable owner and clear next action.

## 13. Testing the rotation workflow

| Scenario | Expected outcome |
|---|---|
| Provider creates new credentials successfully | New secret stored as a separate version; old secret remains valid. |
| Secret manager failure | Unsafely stored secret is not distributed; old credentials preserved. |
| Distribution succeeds but consumer has not reloaded | Not marked verified; old secret not revoked yet. |
| One replica rollout fails | Keep overlap, retry, or roll back per policy. |
| Consumer connects with new secret | Verify permissions and health before starting grace period. |
| Grace period expires | Revoke old credentials only when all conditions are met. |
| Provider times out on revoke | Query state before retrying; do not assume revoke succeeded. |
| Worker restarts between steps | Resume from durable state without creating extra unintended credentials. |
| Two concurrent rotations for same binding | Only one rotation is claimed; the other receives appropriate state/conflict. |
| Old credentials revoked | Connections with old secret fail; new secret keeps working. |
| Provider does not support overlap | Switch to maintenance window or workflow with announced downtime. |

Test simulated provider results, secret manager behavior, binding state, and consumer behavior. A test that only verifies `storeVersion()` returns success is insufficient to prove the application switched to the new credentials.

## 14. Checklist for ending the transition window

Before revoking old credentials, confirm:

- [ ] New credentials have been issued and stored in the secret manager.
- [ ] The new secret version has been distributed to the exact consumer.
- [ ] All required replicas/jobs have reloaded or rolled out.
- [ ] Connections using the new credentials succeed.
- [ ] Permissions of the new credentials satisfy application needs.
- [ ] Connection pools and existing sessions have had adequate time to switch over.
- [ ] The grace period met termination criteria and has not exceeded policy deadlines.
- [ ] No valid consumer still requires the old credentials, or an explicit incident response decision exists.
- [ ] The provider confirms the old credentials can be revoked.
- [ ] After revocation, old credentials cannot establish new connections.
- [ ] New credentials continue working after old credentials are revoked.
- [ ] Binding record, secret reference, auditing, and rotation state are updated.
- [ ] Old secret is handled per retention policy and absent from logs/events.

## Conclusion

Safe credential rotation requires establishing a controlled overlap between the old secret and the new secret. The broker issues and stores new credentials, distributes them through platform mechanisms, verifies that consumers switched over, maintains a bounded grace period, and only then revokes old credentials. The OSB API standardizes bind/unbind and binding retrieval, but does not define a generic rotate-credentials endpoint; thus, the broker must coordinate the provider adapter, secret manager, and platform rollout mechanics. With durable state, idempotency, reconciliation, and verification evidence prior to revocation, a service broker can reduce disruption risk while ending the transition window on time.
