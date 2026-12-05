# Enabling the shutdown endpoint intentionally and understanding risks

The Spring Boot Actuator `shutdown` endpoint is an administrative operation that closes the application. It differs from health, metrics, or startup snapshots: sending the right request can bring down a serving instance.

In the **Operations Lifecycle** chapter, this lesson explains how to decide whether to enable the endpoint, configure it according to version, check support limits, and verify the shutdown process. Examples use Spring Boot 3.5 as the baseline; only practice shutdown requests on disposable test instances.

## 1. Identify why the endpoint is needed

An internal management tool or test environment may need an HTTP command to stop an instance. When the platform already provides standard process/container termination, evaluate whether the endpoint adds value or merely creates another lifecycle control path.

Before enabling, establish:

- Who is authorized to call it?
- Is the target a specific instance or a load-balanced address?
- Who stops sending traffic?
- How is in-flight work handled?
- After stopping, who restarts it?
- What evidence confirms the right instance stopped?

Do not enable it merely because other Actuator endpoints are used. Shutdown is disabled by default and Boot documentation states the limitation that it **only works with jar packaging**. See [Actuator: endpoint list](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

## 2. Understand the exact impact

```mermaid
sequenceDiagram
    participant Operator as Operations tool
    participant Security as Access control
    participant Endpoint as Shutdown endpoint
    participant Context as ApplicationContext
    Operator->>Security: POST to selected target
    Security->>Endpoint: Allow valid request
    Endpoint-->>Operator: Return shutdown response
    Endpoint->>Context: Trigger closing context
    Context->>Context: Stop components and release resources
```

In Boot 3.5, the endpoint triggers closing `ConfigurableApplicationContext` on a separate thread. It is not an API that directly invokes `System.exit` with a caller-supplied exit code. See [ShutdownEndpoint source](https://raw.githubusercontent.com/spring-projects/spring-boot/3.5.x/spring-boot-project/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/context/ShutdownEndpoint.java).

Distinguish clearly:

| Outcome | Evidence |
|---|---|
| Request accepted | HTTP response |
| Spring context closed | Lifecycle logs, callbacks, and released resources |
| Process terminated | PID/container status from the platform |
| Service keeps serving | Routing, other replicas, or new instance |

A successful response does not immediately prove every outcome. Threads not managed by Spring can still keep the JVM alive; a supervisor may spawn a new process; a load balancer may route a verification request to another replica.

Closing the context releases resources managed by the context according to its lifecycle. Self-created resources outside managed mechanisms must be handled properly by the application. See [ConfigurableApplicationContext.close](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/context/ConfigurableApplicationContext.html#close()).

## 3. Check support scope before configuring

| Runtime model | How to evaluate |
|---|---|
| Executable jar with embedded web server | Suitable model for practicing and verifying |
| WAR in an external servlet container | Outside the stated jar packaging support scope |
| Running directly from IDE | Useful for trying out, does not replace verifying the deployment artifact |
| Multiple apps sharing a JVM/external container | Do not treat closing one context as authority to stop the whole environment |
| Native executable or other packaging | Check the version and test separately; do not extrapolate from jar |

Know the actual artifact. A project run with `java -jar` in a test lab yet packaged as a WAR in another environment does not share the same conditions.

Enabling a property does not expand support scope. If the runtime model does not fit, use platform lifecycle management; do not create an ad-hoc controller calling shutdown to bypass limitations.

## 4. Three layers for the endpoint to be usable

The HTTP endpoint must pass through:

1. **Access/enablement:** the operation is allowed per Boot version.
2. **Exposure:** the `shutdown` ID is exposed over HTTP.
3. **Security and network:** appropriate identity, permissions, CSRF, routing, and connectivity.

In Boot 3.5:

```yaml
management:
  endpoint:
    shutdown:
      access: unrestricted
  endpoints:
    web:
      exposure:
        include: health,shutdown
```

Unrestricted here is the **Actuator operation** access level. It does not mean anonymous callers should be permitted to call shutdown. The HTTP security layer still must restrict who is authorized.

Common points of confusion:

- Adding `shutdown` to `include` alone is not enough if access remains `none`.
- `read-only` is not enough because shutdown is a write operation.
- Global `max-permitted` may still restrict the endpoint.
- `exclude` can remove the endpoint even if `include` lists `shutdown`.
- A proxy route does not create the endpoint bean by itself.

Auto-configuration only creates the endpoint when availability conditions are satisfied; see [ShutdownEndpointAutoConfiguration](https://raw.githubusercontent.com/spring-projects/spring-boot/3.5.x/spring-boot-project/spring-boot-actuator-autoconfigure/src/main/java/org/springframework/boot/actuate/autoconfigure/context/ShutdownEndpointAutoConfiguration.java).

### Differences from older documentation

Spring Boot 3.3 used the example:

```yaml
management:
  endpoint:
    shutdown:
      enabled: true
  endpoints:
    web:
      exposure:
        include: health,shutdown
```

This is a reference for the older line, not a block to append onto the Boot 3.5 example. When upgrading, read documentation for the exact version instead of trying multiple properties without knowing which takes effect. See [Boot 3.3: Enabling Endpoints](https://docs.spring.io/spring-boot/3.3/reference/actuator/endpoints.html#actuator.endpoints.enabling).

## 5. Scoped enablement in a lab profile

For an executable jar running directly on a host, you can use an `ops-lab` profile:

```yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s

management:
  server:
    port: 8081
    address: 127.0.0.1
  endpoint:
    shutdown:
      access: unrestricted
  endpoints:
    web:
      exposure:
        include: health,shutdown
```

Conditions of this example:

- Activate the profile only for the lab exercise.
- The application runs directly on the local machine.
- Management port differs from business port so a separate bind address can be used.
- Loopback accepts connections only in the local environment; a different design is needed if tools run on another host/container.
- Spring Security, if present, continues enforcing application rules.

The example endpoint is http://127.0.0.1:8081/actuator/shutdown. Stopping via the management port shuts down the application, not just port 8081.

Ports, addresses, and management paths are described in [Monitoring and Management Over HTTP](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html).

YAML snippets are options to merge into existing configuration; do not paste duplicate top-level `management` or `spring` keys into the same file.

### Restoring a no-shutdown policy

After the lab, remove the profile and verify the baseline configuration disallows the endpoint. An explicit policy for Boot 3.5:

```yaml
management:
  endpoint:
    shutdown:
      access: none
  endpoints:
    web:
      exposure:
        include: health
```

Other endpoints in `include` should follow actual needs. Do not expose every endpoint just to avoid managing this list.

## 6. HTTP method and response

The API uses:

```http
POST /actuator/shutdown
```

The response typically looks like:

```json
{
  "message": "Shutting down, bye..."
}
```

Do not use GET as a shutdown command. The endpoint also has no GET dry-run to test stopping without executing it.

A 404 or 405 on GET does not prove the shutdown policy is properly configured. Access, security, and routing can reject before reaching the operation. Method and response contracts are documented in [Shutdown endpoint REST API](https://docs.spring.io/spring-boot/3.5/api/rest/actuator/shutdown.html).

Do not compare the exact message string and conclude the process has exited. Verify state after receiving the response.

## 7. Authentication, authorization, and CSRF

A permission matrix might look like:

| Identity | Permission |
|---|---|
| Diagnostic reader | Read granted endpoints; no shutdown |
| Monitoring system | Read health/metrics; no shutdown |
| Designated lifecycle tool | POST shutdown within assigned instance scope |
| Application user | No access to shutdown functionality |

Permission to read metrics should not implicitly include permission to stop processes.

For remote access, pick system-managed mechanisms: machine accounts, tokens, mTLS, gateways, and management networks. Do not place real passwords in shared scripts, URLs, or logs. Use appropriate TLS when transmitting credentials over the network.

If the application declares its own `SecurityFilterChain`, manage both Actuator and the rest of the application. Do not assume auto-configuration keeps protecting routes you left unspecified.

### POST may be blocked by CSRF

Spring Security protects unsafe HTTP methods like POST by default. A successful health GET does not imply a shutdown POST will succeed.

When encountering 403, check:

1. Is the identity authenticated?
2. Does it have permission to invoke the operation?
3. Does the request satisfy CSRF per the application's model?
4. Is a proxy/gateway blocking it?

Do not disable CSRF across the entire application just to make an example run. If machine management APIs use a distinct protection mechanism, exceptions must be properly scoped with compensating controls. See [Spring Security: CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html).

A security chain protecting only Actuator while neglecting the rest of the application is not a complete configuration.

## 8. Endpoint vs. graceful shutdown

Three concepts:

- **Shutdown endpoint:** a request to close the context via Actuator.
- **Graceful shutdown:** web server shutdown behavior allowing time for in-flight processing.
- **Platform termination:** process, traffic, and termination deadline orchestration.

You can use graceful shutdown while keeping the shutdown endpoint disabled. A valid termination signal from the platform can also lead the application into normal shutdown.

Explicit configuration:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
```

Boot 3.5 supports graceful shutdown with the embedded web servers listed in documentation. During the wait window, existing requests are given a chance to finish and new requests are rejected in a server-dependent way. Do not assume all servers return the same 503 status code.

`timeout-per-shutdown-phase` applies per phase; it does not guarantee the entire process always exits in exactly 20 seconds. See [Spring Boot: Graceful Shutdown](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html).

## 9. Limitations with in-flight work

Graceful web shutdown does not automatically handle every kind of work:

| Work | What to check |
|---|---|
| HTTP requests | Completion time and timeouts |
| Async tasks | Managed executor, wait policy |
| Message consumers | Stop receiving new, finish or requeue messages |
| Scheduled tasks | Stop schedule and running tasks |
| Custom threads | Stop mechanism and join |
| Business transactions | Commit/rollback, retries, and external state |
| Telemetry | Flush timing and data-loss bounds |

Async components may need `SmartLifecycle` to manage stop order and completion callbacks. Phases and dependencies must be designed; the endpoint cannot guess what business work is still running. See [SmartLifecycle API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/context/SmartLifecycle.html).

Do not hold requests indefinitely to avoid data loss, nor assume a timeout automatically rolls back a committed external transaction. Idempotency and recovery contracts are needed per operation.

## 10. Verifying on the actual artifact

Use an executable jar and a disposable instance. Never test against a shared service just to verify a property.

### Step 1: record state before the request

Record:

- Boot version and artifact.
- Actually active profile.
- PID/instance and start time.
- Business and management ports.
- Automatic restart policy.
- A simple verification API.

Example launch in the lab:

```powershell
java -jar .\orders-service.jar --spring.profiles.active=ops-lab
```

The jar filename is illustrative; replace with your project's actual artifact.

### Step 2: verify read access

In another terminal, if health is permitted:

```powershell
Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:8081/actuator/health'
```

This command only confirms a management access path works. It does not prove shutdown permission.

### Step 3: send one shutdown request

In a local lab requiring no authentication:

```powershell
$result = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8081/actuator/shutdown'
$result
```

If authentication or CSRF is enabled, use the environment's valid mechanism. Do not turn a test into a false success by stripping away all security layers.

### Step 4: verify after the response

Observe:

- Shutdown start and finish logs.
- Business API stops serving.
- Resources are released.
- Old PID has exited or container has stopped.
- Other replicas remain able to serve if part of the test.

A connection error on the API does not prove the JVM exited: the server may have stopped while other threads stayed alive. Check process status from the platform.

## 11. Testing graceful bounds with controlled traffic

Pick an API with a known finite processing time in the lab. Do not add an arbitrary sleep endpoint to production code solely to test shutdown.

### Request shorter than the wait window

1. Start a request lasting about 3 seconds.
2. While the request is running, send shutdown.
3. Observe whether the request completes.
4. Check behavior for new requests.
5. Measure time until the old process exits.

### Request longer than the wait window

1. Use a task exceeding the configured wait window.
2. Send shutdown.
3. Observe timeout and task status.
4. Cross-check business data, not just the client response.
5. Establish retry or recovery behavior.

Outcomes depend on server, keep-alive connections, and lifecycle. Record test conditions for comparability.

Check external platform deadlines too. If the process is force-killed before the needed time, internal graceful configuration cannot grant extra time on its own.

## 12. Multiple replicas and supervisors

### Calling through a load balancer

A command via a service address may stop an arbitrary replica. A subsequent check hitting another replica misleads operators into thinking shutdown failed.

When stopping a specific instance:

- Pick the specific management identity and address per platform mechanism.
- Verify target before sending the request.
- Monitor the exact chosen process.
- Do not repeat POST through a load balancer “to be sure,” as that can stop additional replicas.

### Automatic restarts

A supervisor may start a new process after the old one exits. A URL coming back alive does not prove the old instance never stopped.

Check PID, start time, container ID, or system-managed run ID. Distinguish stopping a process from changing desired replica count.

The endpoint does not replace scaling, deployment, or service management APIs.

### Stopping traffic admission

When minimizing disruption, the platform must stop routing new requests and account for route propagation time. The endpoint does not automatically know every load balancer, DNS cache, and external consumer.

A successful shutdown does not prove traffic was drained at every layer.

## 13. Timeouts and lost responses

Client timeouts can happen after the server has already started closing the context. Do not conclude shutdown did not happen simply because no message arrived.

Before retrying:

1. Check PID/instance.
2. Inspect management and lifecycle logs.
3. Check whether a supervisor started a new instance.
4. Determine which target the previous request reached.
5. Choose the next step based on actual state.

Retrying via a load-balanced address or a reused address can stop a different instance. Operations tooling must handle ambiguous state rather than blindly repeating POST until 200.

The endpoint does not provide durable shutdown history. If auditability is required, log externally or via the platform per existing workflow.

## 14. Diagnosing by symptom

| Symptom | Check |
|---|---|
| 404 | Access/enablement, exposure, path, port, artifact, and profile |
| 401 | Identity or credentials |
| 403 | Role, CSRF, gateway, or policy |
| 405 | Method or restricted write operation |
| 200 yet API still responds | Wrong instance, other replica, or shutdown not yet complete |
| Port closed yet JVM still alive | Unmanaged threads/workers, lifecycle not finished |
| Stopped then URL comes back | Supervisor/platform created a new instance |
| In-flight request cut off | Graceful setting, timeout, external deadline, task error |
| WAR lacks expected behavior | Support limitation; container lifecycle |
| External host cannot reach management port | Bind address, firewall, and routing |
| Missing final logs | Logging/flush, forced kill, or reading wrong log source |

Do not fix a 403 by exposing all endpoints or granting shutdown access to monitoring systems. Fix the exact layer causing the error.

## 15. Criteria for intentional enablement

A reviewable decision should specify:

1. Which procedure requires the endpoint.
2. Artifact/runtime tested.
3. Environments where it is enabled.
4. Identities authorized to POST.
5. Network path for access.
6. How traffic is drained and in-flight work handled.
7. Internal and external application deadlines.
8. How old-process termination is confirmed.
9. Who restarts or adjusts replicas.
10. How permissions/routes are turned off when no longer needed.

In systems already using standard platform termination, you can keep the endpoint disabled while still enabling graceful shutdown. A single primary lifecycle control path reduces the risk of conflicting commands from multiple tools.

## 16. Hands-on exercise

In a single-instance lab:

- Run the executable jar with a dedicated profile, management bound to loopback.
- Check health before stopping.
- Send one POST shutdown.
- Record response, logs, and PID status.
- Test a request shorter and then longer than the wait window.
- Test separately with a supervisor to distinguish stop from restart.
- Remove the profile and verify the endpoint is no longer permitted.

Questions to be able to answer:

- Why is exposure alone insufficient to enable shutdown?
- Why does Actuator `unrestricted` not mean anonymous callers are allowed?
- Why is `read-only` not a dry-run shutdown mode?
- Why does a success message not prove the JVM exited?
- Why can jar results not be extrapolated to WAR?
- Why does graceful shutdown still work when the endpoint is disabled?
- Why can retrying through a load balancer stop additional replicas?
- Why is `timeout-per-shutdown-phase` not an absolute total deadline?

Enabling the shutdown endpoint must be paired with clear ownership and procedures tested on the actual artifact. Distinguishing call authorization, context closing, graceful web shutdown, and platform-managed lifecycles lets you accurately assess the scope and outcomes of this operation.