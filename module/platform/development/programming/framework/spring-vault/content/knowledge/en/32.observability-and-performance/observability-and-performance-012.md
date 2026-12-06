# Shutting Down the Application in the Right Order to Stop Tasks and Revoke When Appropriate

## Goals and Context

In **Spring Vault** systems, Java applications typically use `VaultTemplate` via `VaultOperations` to access HashiCorp Vault. Workloads authenticate via Kubernetes Auth, AppRole, or an organization-approved mechanism, and use scoped policies to read KV secrets, fetch dynamic database credentials, encrypt via Transit, or issue PKI certificates. While running, some components also renew Vault tokens or dynamic secrets on schedules. Consequently, **shutting down the application** directly affects credentials actively used by running tasks.

The topic in the **Observability and Performance** chapter is **shutting down the application in the right order to stop tasks and revoke when appropriate**. The goal is not merely fast JVM exit: avoid interrupting transactions mid-flight, avoid revoking dynamic credentials while a connection pool is still using them, prevent schedulers from issuing new secrets after the app stops accepting work, and never accidentally revoke another workload's token or lease.

Running example: `orders-api` has HTTP endpoints, background workers consuming queues, a datasource using dynamic database credentials via Vault, `SecretLeaseContainer` managing renewals/rotations, and `LifecycleAwareSessionManager` managing the login token. When a Pod receives a termination signal, the application must let in-flight tasks finish gracefully and then release resources according to ownership scope.

After this lesson, you will be able to:

- Distinguish **stopping new intake**, **draining tasks**, **stopping** renewals/rotations, **destroying/revoking** leases, and **closing sessions**.
- Understand how `SecretLeaseContainer.stop()` differs from `SecretLeaseContainer.destroy()` and the boundaries of `LifecycleAwareSessionManager`.
- Choose a shutdown order fitting HTTP, message workers, schedulers, datasources, dynamic leases, and login tokens.
- Design shutdown budgets in Spring Boot/Kubernetes, revocation failure policies, and observability metrics.
- Test graceful shutdown, Vault failures, rollbacks/forced termination, and multi-instance shared credentials.

## 1. Shutdown Objectives and Prerequisites

First, distinguish five events:

| Event | What Definitely Happens | What Is **Not** Guaranteed |
|---|---|---|
| App receives `SIGTERM`/Spring context closes | Spring initiates lifecycle shutdown if handled normally | All requests/jobs have finished |
| HTTP server graceful shutdown | Stops accepting new requests and gives in-flight requests a window to finish | Queue workers and other scheduled tasks stop automatically |
| `SecretLeaseContainer.stop()` | Stops renewals, rotations, and container event publishing | **Does not revoke** active leases |
| `SecretLeaseContainer.destroy()` | Stops container and executes revocation logic for managed leases | Every external backend/provider definitely deleted resources in all cases |
| Session manager closes | Stops session management and may revoke eligible login tokens | All static/shared tokens should or can be revoked |

**Steps cannot be reordered freely.** If you revoke a database lease before workers finish, credentials become invalid while workers still need the database. If you revoke the login token before the lease container runs revocation, cleanup calls can be rejected due to missing valid credentials. If you stop schedulers after revoking, a rotation task might try requesting new credentials while the app is shutting down.

On the other hand, keeping tokens and secrets longer than needed widens the access window. Therefore, **verify ownership and bound each phase with timeouts**, rather than calling `revoke-self` or `close()` the instant `SIGTERM` arrives.

## 2. Target Shutdown Order

In a system with HTTP, queues, and dynamic database credentials, the **logical** order is usually:

1. **Mark terminating and shed new load:** readiness flips to not accepting traffic; HTTP graceful shutdown stops taking new requests; workers stop polling queues/accepting new jobs. Start no new long-lived Vault operations during shutdown.
2. **Drain accepted work:** wait for in-flight requests/jobs to finish up to a deadline. Complete commits, ack messages, or record `UNKNOWN`/pending-recovery state if a step was dispatched with an uncertain outcome.
3. **Stop application-owned periodic tasks:** stop custom schedulers, retry queues, and timers issuing new tokens/credentials. Keep renewals alive long enough for unfinished work; do not shut them down early while in-flight work still needs the lease.
4. **Close consumers and secret-using resources:** close connection pools/datasources, HTTP clients holding credentials, and pause handlers using private keys or dynamic secrets. Confirm no live component still needs those credentials.
5. **End secret lifecycles:** for secrets **owned by this instance**, let Spring destroy the container and revoke leases per policy, or run controlled manual cleanup if the application itself is the owner. Calling `stop()` alone does not mean leases were revoked.
6. **End the Vault authentication session:** destroy the session manager lifecycle per config so **login tokens** scoped to this instance are revoked when supported. Keep authentication valid through any cleanup steps that need Vault.
7. **Record shutdown outcomes:** emit result metrics/logs and close telemetry exporters/transports per lifecycle; persist reconciliation metadata if any cleanup step failed.

```mermaid
flowchart TD
    A["Pod/process receives shutdown"] --> B["Drop readiness, stop new work"]
    B --> C["Drain HTTP + queue jobs with deadline"]
    C --> D["Stop app-owned schedulers/retries"]
    D --> E["Close consumers, datasource, secret-using clients"]
    E --> F{"Instance owns dynamic leases?"}
    F -->|Yes| G["Let SecretLeaseContainer destroy/revoke"]
    F -->|No| H["Do not revoke shared leases"]
    G --> I["Close login session if token is owned"]
    H --> I
    I --> J["Record shutdown result / reconciliation"]
```

This diagram shows the **desired order**, not a claim that Spring automatically guarantees every ordering across arbitrary bean setups. `SmartLifecycle`, bean dependency graphs, auto-configuration, and web/messaging runtimes all influence actual order; verify using event traces and fault injection.

### Special Case: Renewals May Still Be Needed During Long Drains

If a worker is executing a transaction expected to run another 20 seconds while its dynamic lease expires in 10 seconds, halting all renewals at the start of shutdown can break the job mid-flight. Normally **stop accepting new jobs first, wait for current jobs to finish, and only then stop lease management**. For very short leases or long-draining workloads, tune lease TTLs/renewals and operational deadlines ahead of time rather than renewing indefinitely during shutdown.

### Shutdown Time Is a Budget, Not an Infinite Wait

Cap steps such as "wait for requests", "wait for message acks", "flush batches", "close datasource", and "call Vault revoke". When a deadline runs out, record unresolved work so another system can resume or reconcile it. Waiting forever causes Kubernetes or the runtime to send `SIGKILL`, bypassing all remaining Java callbacks.

## 3. Managing Leases with `SecretLeaseContainer`

Spring Vault's `SecretLeaseContainer` manages registered `RequestedSecret`s, fetches initial secrets, and performs renewals/rotations per policy. For example, `database/creds/orders-ro` returns **dynamic credentials** with `lease_id`/`lease_duration`/`renewable`—unlike static KV v2 secrets or Transit ciphertexts.

Two easily confused lifecycle APIs:

| Method | Effect Documented in Spring Vault Javadoc | When to Use |
|---|---|---|
| `start()` | Starts the container and acquires initial secrets/leases for registered requests | During lifecycle startup |
| `stop()` | **Stops renewals, rotations, and event publishing; active leases are not expired/revoked** | When pausing lifecycle without revoking yet |
| `destroy()` | Closes the container, disables renewals, and **revokes managed leases** | When the app truly shuts down and the owner permits cleanup |
| `requestRenewableSecret(path)` | Registers a dynamic secret for tracking/renewal | When retaining a resource by lease |
| `requestRotatingSecret(path)` | Registers a secret for rotation | When the app needs fresh secrets, not by default for every static secret |

**Never call `destroy()` while consumers still need credentials.** Conversely, a successful `stop()` call is **not enough** to claim a database user was revoked. In a standard Spring application context, a Spring-managed `SecretLeaseContainer` bean implements `DisposableBean`; when the context shuts down, Spring runs cleanup appropriately. If the app calls `destroy()` manually, ensure clear ownership and ordering and avoid duplicate or conflicting cleanup against Spring's managed container.

Example registering on a **DI-provided container** (snippet only; never create a new container per request):

```java
import org.springframework.stereotype.Component;
import org.springframework.vault.core.lease.SecretLeaseContainer;

@Component
final class DatabaseCredentialRegistration {

    DatabaseCredentialRegistration(SecretLeaseContainer leases) {
        leases.requestRenewableSecret("database/creds/orders-ro");
    }
}
```

This snippet illustrates **registering** a request; in real applications, registration must align with `SecretLeaseContainer`'s lifecycle and consumer code must listen to `SecretLeaseEvent`/matching events to adopt new credentials. Do not write a constructor like this if Spring Cloud Vault already creates a registration for the same path, as doing so can spawn two redundant request/renewal streams.

When Spring manages the container, prefer **letting the framework manage `start`/`stop`/`destroy`** and verify dependent beans shut down in compatible order. In manual setups, call lifecycle methods once per container contract, and never mistake `stop()` for revocation.

### Not Every Secret Is Leased

| Resource | Revoke on Shutdown? | Reason |
|---|---|---|
| Instance-specific dynamic DB credential with no remaining consumers | Usually **yes**, revoke exact lease ID via configured lifecycle | Shortens account exposure window |
| Dynamic credential **shared across instances/jobs** | **No**, do not revoke just because one instance stops | Other consumers would lose access abruptly |
| Static KV v2 secret | No dynamic lease to revoke like DB credentials | Never delete secrets when a Pod exits |
| Transit keys / ciphertexts | Do not revoke keys when a process stops | Keys serve multiple services with their own rotation workflows |
| PKI leaf certificate | Depends on certificate policy and revocation support | `NotAfter`/CRL/OCSP is a separate X.509 lifecycle; do not auto-revoke on Pod exit by default |
| Login token obtained by this instance via auth login | Usually let session manager lifecycle revoke if appropriately owned | Reduces lingering privileges after process exit |
| Externally issued static/shared token | Usually **no** automatic revocation | May be a shared credential governed by admin lifecycle policy |

## 4. SessionManager: Closing Sessions After Cleanup Operations

In Spring Vault, `SessionManager` supplies tokens for requests sent by `VaultTemplate` to Vault. `LifecycleAwareSessionManager` handles login/renewal by TTL and performs cleanup on bean destruction. Keep these distinctions in mind:

- **`LoginToken` returned from a login method:** Spring Vault manages its lifecycle and can revoke it when the session manager is destroyed, provided token type and auth method permit.
- **`VaultToken` supplied via `TokenAuthentication`:** typically an externally managed static token; Spring Vault does not revoke it automatically on shutdown.
- **Service tokens vs. batch tokens:** they have different renew/revoke semantics. Never assume every login returns a manually revocable token.

For a **workload-owned token**, revoking too early strips permission to call `sys/leases/revoke` or other cleanup endpoints. If the token is also a **parent of child tokens or leases**, revoking the parent can revoke dependent resources en masse. Always verify ownership, blast radius, and ordering before calling `revoke`.

In normal applications, **never call `sessionManager.revoke()` inside a controller's `@PreDestroy`**. An out-of-order `@PreDestroy` can cut off the token while `SecretLeaseContainer` or workers still need it. Let Spring manage bean lifecycles, or explicitly wire dependencies when using multiple `SessionManager`s; verify with integration tests that lease cleanup runs before the token becomes unusable.

Examples across token ownership models:

| Scenario | Appropriate Shutdown Handling |
|---|---|
| Each Pod logs in via Kubernetes Auth and gets its own service login token | Drain workload, clean up Pod leases, then let session lifecycle revoke the managed token |
| Vault Agent provisions and manages its own token; Java only uses that token | Agent/sidecar owns the token; Java app does not revoke it just because the Java container exits |
| Multiple Pods share one static token distributed via config management | Do not revoke when one Pod stops; use centralized rotation/revocation |
| Workload creates child tokens for short-lived jobs | Maintain an owner journal and explicit job/token revocation; do not rely solely on JVM exit |
| Root/admin token for Vault administration | Never give to runtime apps; never rely on app cleanup instead of privilege governance |

### Application Shutdown Does Not Mean "Revoke Everything"

Only **identifiable leases/tokens with no remaining consumers** should be revoked. If a dynamic secret is shared across services, revoking it on one instance's shutdown breaks the fleet. For static KV, Transit, and PKI, lifecycles differ from database leases; never call key/secret/certificate management endpoints just to make shutdown look "clean".

If a revoke call fails with HTTP 403, review **responsibility-scoped policies**. Never fix it by handing root tokens to every Pod or adding `sys/leases/revoke-prefix/*` to app policies. Some cleanup requires dedicated operator privileges executed with sufficient evidence.

## 5. Spring Boot and Kubernetes: Allowing Enough Shutdown Time

Spring Boot supports graceful shutdown on compatible embedded web servers. In current Spring Boot versions, graceful shutdown is enabled by default; older versions may require `server.shutdown=graceful`. Declare intent and timeouts explicitly:

```yaml
# application.yml (Spring Boot example with graceful-shutdown-capable web server)
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

`spring.lifecycle.timeout-per-shutdown-phase` is the **budget per `SmartLifecycle` stop phase**, not necessarily the total JVM exit time. It does not guarantee `@PreDestroy`/destroy methods or hung Vault calls terminate strictly at 30 seconds. Configure HTTP client timeouts and drain deadlines so shutdown stays cleanly bounded.

Example on Kubernetes:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: orders-api
          image: registry.example.test/orders-api:1.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
```

This is a **minimal deployment excerpt**, assuming Spring Boot Actuator, appropriate health probes, and the image are already in place. Real deployments need security contexts, resource limits, Secrets/ServiceAccounts, Vault configs, and organizational settings.

Kubernetes starts the grace period when a Pod enters `Terminating` and forcibly kills any surviving process at the end. A `preStop` hook (if used) **also consumes the grace budget**, so avoid adding arbitrary long `sleep` commands out of habit. Terminating Pods are removed from Service endpoints by Kubernetes, yet propagation to load balancers or external clients takes time; the application itself must still shed new work.

Example team time-budget breakdown (not universal numbers for every service):

| Phase | Target Budget |
|---|---:|
| Propagate readiness / stop accepting new work | 10 seconds |
| Drain HTTP + queue jobs | 35 seconds |
| Stop schedulers and close connection pools | 15 seconds |
| Revoke owned leases/tokens | 15 seconds |
| Buffer and flush telemetry | 15 seconds |
| **Target total** | **90 seconds** |

In practice phases may overlap; this table is an **overall design budget**, not an automatic sum of Spring phases. If a job can run longer than the drain window, design queue checkpointing/ack/retry mechanisms instead of holding the process past its deadline.

## 6. Spring Example: Blocking New Work and Waiting for In-Flight Tasks

One way to actively manage **application-created tasks** is using `SmartLifecycle` to reject new operations and wait for accepted ones to finish. The example below uses a read/write lock: each task holds the read lock while needing secrets, while shutdown stops accepting work and waits for the write lock. This is **one component** of shutdown; Spring Boot still handles graceful HTTP shutdown, and messaging/lease containers keep their own lifecycles.

```java
import java.util.concurrent.Callable;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

import org.springframework.context.SmartLifecycle;
import org.springframework.stereotype.Component;

@Component
public final class VaultWorkGate implements SmartLifecycle {

    private final ReentrantReadWriteLock barrier =
        new ReentrantReadWriteLock(true);
    private final AtomicBoolean accepting = new AtomicBoolean();
    private final AtomicBoolean drained = new AtomicBoolean();

    @Override
    public void start() {
        drained.set(false);
        accepting.set(true);
    }

    public <T> T withinWork(Callable<T> operation) throws Exception {
        Lock read = barrier.readLock();
        read.lock();
        try {
            if (!accepting.get()) {
                throw new RejectedExecutionException(
                    "Application is shutting down");
            }
            return operation.call();
        } finally {
            read.unlock();
        }
    }

    @Override
    public void stop(Runnable callback) {
        accepting.set(false);
        boolean acquired = false;
        try {
            // Wait for tasks holding the read lock, bounded by timeout.
            acquired = barrier.writeLock().tryLock(15, TimeUnit.SECONDS);
            drained.set(acquired);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            drained.set(false);
        } finally {
            if (acquired) {
                barrier.writeLock().unlock();
            }
            // Notify Spring that this bean's stop step has finished.
            callback.run();
        }
    }

    @Override
    public void stop() {
        stop(() -> {});
    }

    @Override
    public boolean isRunning() {
        return accepting.get();
    }

    @Override
    public int getPhase() {
        return 0;
    }

    public boolean wasDrained() {
        return drained.get();
    }
}
```

In real services, route operations through the gate:

```java
// Service method with VaultWorkGate and business processor injected.
public Receipt processOrder(String orderId) throws Exception {
    return gate.withinWork(() -> {
        // Fetch/read secret and run all work that still needs credentials.
        // On return, the read lock is released.
        return orderProcessor.process(orderId);
    });
}
```

Here `gate` and `orderProcessor` are injected dependencies. Every execution path using credentials—including background jobs—must go through the same admission/drain gate; if a worker runs outside the gate, `wasDrained()` cannot prove that worker finished. Also, this example wraps the whole operation for simplicity; in large systems evaluate lock hold duration, task cancellation, and lock scope.

**Important limitation:** if operations still hold the read lock after 15 seconds, `wasDrained()` becomes `false`, yet Spring continues destroying other beans once `stop` returns. You must therefore **record unfinished work state, alert, and avoid assuming resources were freed**; no Java construct guarantees total safety once a hard deadline hits. Tune drain windows and incomplete-work recovery plans to real load.

With `SmartLifecycle`, higher phases generally **stop first**, and lower phases stop later. However, web servers, message listeners, and auto-configured beans use their own phases; **do not guess ordering from sample code alone**. Verify actual `stop()`/`destroy()` callback order on your exact Spring Boot version and starters. When strict bean teardown order is required, declare explicit dependencies or `@DependsOn` intentionally and test it (dependent beans destroy before their dependencies).

## 7. Conditional Revocation Policy and Handling Cleanup Failures

### Before Revoking, Answer Three Questions

Proper cleanup must determine:

1. **Who owns it?** Was the lease issued by and solely for this Pod, managed by a shared controller, or tied to an active job?
2. **Are any consumers left?** Is an HTTP request, worker, datasource, message handler, or other instance still using the resource?
3. **What can revoke safely?** Exact lease ID, token accessor, certificate serial, or a policy-permitted API; never revoke broad prefixes just because the exact ID wasn't tracked.

Example: `orders-api` uses per-Pod dynamic database credentials tracked by `SecretLeaseContainer`. During a rolling update, Pod A stops taking requests, waits for workers/transactions to finish, closes its datasource, and then its lease container bean is destroyed and attempts to revoke A's lease. Pod B keeps its own lease. **Never revoke all of `database/creds/orders-ro`** or revoke a Deployment-wide shared token.

Conversely, if A and B share **one** database account managed by an intermediary service, A **must not** revoke that shared lease when exiting. The intermediary owner or lifecycle coordinator decides when zero consumers remain.

### Revocation Errors Do Not Mean Resources Are Gone

| Shutdown Outcome | What You Can Conclude | Action |
|---|---|---|
| Revoke API returns success, no errors | Vault accepted the cleanup request | Record `REVOKE_REQUEST_ACCEPTED`; verify backend if business rules demand proof of disablement |
| HTTP 403 | Missing permission or invalid session | Log error code, investigate policy/teardown order; never widen permissions recklessly |
| HTTP 429 or 5xx | Vault rejecting/overloaded | Retry a bounded few times **before deadline** if exact ID is known |
| Timeout after sending revoke | Unknown whether Vault processed revoke | Log `REVOKE_UNKNOWN` and reconcile; never claim cleanup succeeded |
| No valid token left before lease revoke | Wrong shutdown/session ordering | Fix bean lifecycle order; let operators clean up if elevated rights are needed |
| JVM receives `SIGKILL` or node loses power | Java cleanup may not run at all | Rely on TTLs, Vault/backend cleanup, and post-incident reconciliation |
| Lease hits TTL yet backend revoke fails | External account/resource may persist | Alert, inspect Vault and downstream; never treat TTL alone as proof of deletion |

**Best effort does not mean silent.** When deadlines expire or revoke outcomes are ambiguous, emit/store **non-sensitive** operational metadata: owner ID, engine/role, timestamp, resource type, exit status, and correlation ID. If lease IDs or token accessors must be saved so operators can revoke exact targets, store them in access-restricted storage—never in public logs or metric labels.

Never run **infinite retries** during shutdown, and never keep the JVM alive waiting for Vault to recover. If revocation is mandatory for compliance, add an **external reconciliation worker outside Pod lifecycles** with dedicated audited permissions, or an operator-assigned procedure. Assess exposure risk during the window between Pod death and cleanup completion.

### When Can You Wait for TTL?

TTL is an important safety net limiting credential lifetime when cleanup fails to run, but you must know **max TTL**, renewals, backend behavior, and real revocation timing. With database engines, Vault may queue cleanup retries when a database is unreachable; with PKI leaf certificates, `NotAfter` and CRL/OCSP revocation are a separate problem.

If a credential has a 1-hour TTL while the business tolerates at most 5 minutes of lingering access after a Pod exits, "waiting for expiration" does not meet requirements. Pick appropriate TTLs/revocation mechanisms alongside monitoring and fallback cleanup for network/Vault failures.

## 8. Spring Cloud Vault: Letting the Framework Manage Lifecycle

When using Spring Cloud Vault, lifecycle layers exist for **sessions/tokens** and **secret leases**. Depending on version, relevant settings include:

```yaml
spring:
  cloud:
    vault:
      # For Spring Cloud Vault versions supporting these properties:
      session:
        lifecycle:
          enabled: true
      config:
        lifecycle:
          enabled: true
```

In compatible Spring Cloud Vault versions, session/lease lifecycles are usually enabled by default. Setting `spring.cloud.vault.config.lifecycle.enabled=false` disables automatic lease management and can stop dynamic credentials from renewing/revoking automatically. Before changing properties, check documentation for your **exact Spring Cloud Vault release train**, as property names and auto-configuration scope evolve across versions.

Per Spring Cloud Vault docs, application shutdown revokes framework-managed login tokens and renewable leases **when conditions permit**; static tokens are not revoked. Core Spring Vault provides matching lifecycle APIs, yet manually instantiating a `VaultTemplate` bean **does not automatically enable** all lease/session management features. Inspect your application's actual configuration.

Limits to verify:

- If Spring Cloud Vault already auto-configures `SecretLeaseContainer` for datasource secrets, **do not add manual duplicate containers/registrations** for the same resource without a clear plan.
- If managing multiple Vault namespaces/clusters, separate ownership and lifecycles of `VaultOperations`/`SessionManager`. Never use cluster A's token to revoke cluster B's lease.
- If the session manager destroys before the lease container in custom setups, cleanup fails; verify ordering with proper dependency wiring and integration tests.
- If a custom secret cache sits outside `SecretLeaseContainer`, the application must provide its own owner/cleanup or rely on TTLs/operations. Spring cannot revoke leases it does not track.
- When using Vault Agent Injector or a sidecar, distinguish the **Java process lifecycle**, Vault Agent lifecycle, and Agent-managed tokens/secrets; ensure no Java work depends on the Agent after the Agent stops.

Never arbitrarily call `secretLeaseContainer.stop()` or `sessionManager.revoke()` inside a `@PreDestroy` trying to "clean up more proactively." The framework runs its own `stop` and `destroy` sequence, and revoking tokens early can break remaining cleanup steps.

## 9. Observing and Evaluating Shutdown Performance

Shutdown is a multi-phase operational transaction, so **measure duration and status of each phase**, not merely how many times the app "exited".

| Suggested Metric | Meaning | Recommended Labels |
|---|---|---|
| `app_shutdown_phase_duration_seconds` | Duration of intake stop, drain, pool close, and cleanup phases | `phase`, `outcome` |
| `app_shutdown_inflight_tasks` | Tasks still active during shutdown | `component` or job type |
| `app_shutdown_deadline_exceeded_total` | Shutdowns exceeding their phase budget | `phase` |
| `vault_lease_revoke_attempts_total` | Lease revoke requests during shutdown | `engine`, `outcome` |
| `vault_lease_revoke_unknown_total` | Revokes with lost/ambiguous confirmation | `engine` |
| `vault_login_token_cleanup_total` | Outcome of closing managed sessions/tokens | `auth_method`, `outcome` |
| `vault_renewal_after_shutdown_total` | Unexpected renewals firing after intake stop/cleanup | `engine` |
| `app_shutdown_pending_cleanup` | Resources not yet confirmed cleaned up | `resource_type` |

These are **application-suggested metric names**, not default metrics exported by Spring Vault. With Micrometer, build `Timer`/`Counter`/`Gauge` instruments in adapters and lifecycle coordinators using low-cardinality tags. Never use `lease_id`, tokens/accessors, usernames, passwords, certificate private keys, or business request IDs as tags.

A minimal secret-free shutdown log sequence:

```text
shutdown_started instance=orders-7c4 phase=admission
shutdown_phase_done phase=http_drain duration_ms=8350 inflight=0
shutdown_phase_done phase=workers duration_ms=24120 inflight=0
shutdown_phase_done phase=pool_close duration_ms=1120
vault_cleanup_result resource=database_lease outcome=accepted count=1
vault_session_cleanup_result kind=owned_login_token outcome=accepted
shutdown_completed duration_ms=36100 pending_cleanup=0
```

Never emit `pending_cleanup=0` solely because an HTTP revoke request was sent: if the system requires **proof the backend resource is gone**, separate `revoke request accepted` from `backend cleanup verified`. Likewise, when a Pod receives `SIGKILL`, `shutdown_completed` never appears; track force-kills, timeouts, exit codes, and external resource state using operational tooling.

### Tracing the Shutdown Path

You can emit spans for `shutdown.drain`, `shutdown.pool_close`, and `shutdown.vault_cleanup` carrying only `roleAlias` and normalized outcomes. Ensure exporters stay alive long enough to flush final spans, bounded by a deadline so shutdown never hangs. Vault audit logs help verify which identity issued revoke requests; audit does not replace secret-protection policies or backend reconciliation.

### Decisions That Affect Performance

- Too short a drain increases failed requests and redelivered jobs; too long risks `SIGKILL` and slows rolling deployments.
- Per-lease revocation can add load to Vault/backends; bound concurrency and estimate per-instance lease counts upfront.
- Never issue new Vault queries just to "list for cleanup" during shutdown unless required by procedure, since some dynamic engine `read` endpoints **mint additional secrets**.
- Connection pools may wait on slow queries; shutdown design must know transaction timeouts, HTTP timeouts, in-flight message counts, and queue requeue behavior.
- Short TTLs shrink leftover resource risk at the cost of more frequent renewals; measure the tradeoff between Vault load and credential validity windows.

## 10. Integration Testing and Incidents to Reproduce

Use an **isolated dev/test Vault**, a test database for dynamic roles, and a Spring Boot app with HTTP or message workers. Verify ordering via logs/audit/metrics. Never use production root tokens or real database resources to test revocation.

| Test Case | What to Verify |
|---|---|
| Send `SIGTERM` while short HTTP requests run | Server stops taking new requests gracefully; in-flight requests drain within deadline |
| Queue worker uses DB credentials during shutdown | Stops taking new jobs; running job completes or checkpoints before closing pool/revoking lease |
| Call `SecretLeaseContainer.stop()` in test with live lease | Renewals/rotations stop; **lease still remains**, not mistakenly treated as revoked |
| Destroy owned container after consumers close | Container attempts lease revocation; verified against test Vault/database |
| Workload-login-managed token | Session manager cleans up eligible token after the final Vault call |
| Externally issued static token | Shutdown does not revoke shared token |
| Two Pods share an operator-managed credential | Stopping Pod A does not break credentials Pod B still uses |
| Vault returns 403 on revoke | Reports cleanup error, records pending state, never widens permissions |
| Timeout after sending revoke request | Records ambiguous state and reconciliation need; never fakes success |
| Vault down during shutdown | Never hangs infinitely; telemetry and pending-cleanup records written if possible |
| Send `SIGKILL`/kill -9 | Java cleanup may not run; TTLs and external reconciler catch surviving resources |
| Readiness already rejects traffic | No new dynamic secrets/tokens issued for incoming work during shutdown |
| Task runs past drain deadline | Overrun flagged; incomplete work handled per recovery policy |
| Rolling deployment with 2+ replicas | No widespread auth errors from revoking another replica's token/lease |

### Time-Ordered Fault Injection

Example test timeline when Pod `orders-A` holds dynamic database lease `lease-A`:

```text
T0  orders-A is serving requests; lease-A is valid.
T1  Kubernetes sends SIGTERM; app flips readiness to not ready.
T2  HTTP stops accepting new requests; queue consumer stops polling.
T3  Last request/job commits and acks; zero consumers remain for lease-A.
T4  DataSource/connection pool on A closes.
T5  SecretLeaseContainer destroys: attempts to revoke lease-A.
T6  Session manager closes A's owned login token.
T7  App logs shutdown result and exits within deadline.
```

Try swapping **T5 before T3** in a test environment to observe jobs failing due to premature database credential revocation. Inject network errors at T5 and `SIGKILL` at T3 to see why cleanup needs deadlines, alerts, and external reconciliation. This timeline illustrates **configured and tested expectations**, not behavior guaranteed automatically merely by enabling HTTP server graceful shutdown.

### Self-Assessment Exercises

1. **Why is `SecretLeaseContainer.stop()` insufficient to ensure a database user is deleted?** Because `stop()` halts renewals/rotations and events while **active leases are not revoked**; cleanup happens in `destroy()` or another explicit revocation step.
2. **Should a static token shared by an operator across three Pods be revoked when the first Pod stops?** No; follow ownership and shared-token policy, otherwise the remaining two Pods lose access.
3. **If datasource closing succeeds yet Vault revoke times out, can you log `cleanup=SUCCESS`?** No; revocation outcome is unknown—mark unconfirmed/pending reconciliation and rely on TTL where appropriate.
4. **What if a job still uses a lease when `spring.lifecycle.timeout-per-shutdown-phase` expires?** Do not assume the lease is safe to revoke; record incomplete job state, support resume/retry, and monitor risk if the process is force-killed.
5. **Why can you not rely solely on `@PreDestroy`?** The JVM can receive `SIGKILL` or crash so callbacks never run; TTLs, clear ownership, and reconcilers are still needed.

## 11. Production Readiness Checklist

1. **Define ownership:** know which tokens/leases are instance-owned, which are shared, and which are managed by Agents/operators.
2. **Stop intake:** halt new requests/jobs and new secret/token issuance schedules before closing components they depend on.
3. **Drain with deadlines:** finish or checkpoint running requests/jobs; never wait forever.
4. **Close consumers:** stop schedulers, queue handlers, datasources, and TLS/HTTP clients once no tasks need secrets.
5. **Know the lifecycle:** `SecretLeaseContainer.stop()` stops renewals, `destroy()` handles revocation; session managers close only owned, eligible login tokens.
6. **Keep tokens alive for cleanup:** verify bean/lifecycle ordering so leases clean up before authentication tokens expire or revoke.
7. **Avoid broad revokes:** revoke by authorized lease/accessor/serial; avoid revoking parent tokens or shared static tokens.
8. **Align grace budgets:** Spring Boot graceful shutdown, lifecycle timeouts, Kubernetes grace periods, HTTP timeouts, and job deadlines must all align.
9. **Observe outcomes:** drain/revoke metrics, secret-free logs, `UNKNOWN`/pending-cleanup states, and off-Pod reconciliation workflows.
10. **Inject failures:** test Vault outages, 403 revocations, timeouts, `SIGKILL`, and multi-replica rolling updates before production.

**Core principle:** Safe application shutdown means **stopping new work, finishing active credential-using work, closing consumers, revoking only what should and can be revoked, and then closing the Vault session**. Whenever shutdown is unclean, TTLs, monitoring, and reconciliation serve as the remaining safety net.

## Official References

1. [Spring Vault — SecretLeaseContainer Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html): differences between `stop()`, `destroy()`, renewal/rotation, and lease management.
2. [Spring Vault — Authentication and Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html): `LoginToken`, `VaultToken`, and `LifecycleAwareSessionManager`.
3. [Spring Vault — LifecycleAwareSessionManager Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html): token lifecycle and `destroy()`/`revoke()`.
4. [Spring Cloud Vault — Lease Lifecycle Management](https://docs.spring.io/spring-cloud-vault/reference/advanced-topics.html): session/lease lifecycle settings and cleanup on shutdown.
5. [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): web server shutdown and `spring.lifecycle.timeout-per-shutdown-phase`.
6. [Spring Framework — SmartLifecycle](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/SmartLifecycle.html): phases, stop callbacks, and lifecycle ordering.
7. [HashiCorp Vault — Lease, Renew and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease): lease TTL, renewal, revocation, and dynamic secret lifecycles.
8. [HashiCorp Vault — Token Concepts](https://developer.hashicorp.com/vault/docs/concepts/tokens): service/batch tokens, parent-child tokens, and lifetimes.
9. [Kubernetes — Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/): `SIGTERM`, `terminationGracePeriodSeconds`, and terminating Pod handling.
