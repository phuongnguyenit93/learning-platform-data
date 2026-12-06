# Pre-Deployment Checks

## Checking Connectivity to Databases and Dependent Services

An application can build cleanly and start up, yet still fail to serve requests if it cannot reach its database, cache, message broker, object storage, or external APIs. Failures often occur at an intermediate layer: DNS resolves incorrectly, routes or firewalls block traffic, TLS does not trust the certificate, the workload lacks permissions, protocols are incompatible, or a dependent service is not ready.

Pre-deployment connectivity checks catch these conditions before traffic is shifted to a new version. Checks must run from an environment and identity close to the real application, verifying both the network path and the ability to perform the operations the application requires. A successful ping or TCP connection proves only part of the path.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, a pre-deployment check acts as a verification gate before rollout. Check results must help the team decide whether to proceed with deployment, remediate an error, or continue in an accepted degraded mode.

### 1. Check Goals and Scope

First, know which services the application depends on and how critical each service is. Not every dependency has the same availability requirement.

- **Hard dependency:** the application cannot start or handle core functionality if the service is unavailable, such as the primary database or mandatory authentication system.
- **Soft dependency:** the application can still serve partial functionality when the service is unavailable, such as an email sender or an analytics service off the critical path.
- **Feature-gated dependency:** needed only when a specific feature flag or business flow is enabled.
- **Startup dependency:** needed to configure or initialize the application.
- **Runtime dependency:** called when serving requests or background jobs.

Preflight aims to confirm that dependencies needed by the version and configuration being deployed are reachable with appropriate permissions. Checks should not blindly call every service mechanically; prioritize core execution paths and new changes in the release.

A dependency matrix helps prevent omissions:

| Dependency | Role | Criticality | Required checks |
|---|---|---|---|
| Primary database | Stores orders and business state | Mandatory | DNS, TCP, TLS, authentication, schema permissions, and safe test query |
| Cache | Stores temporary data or sessions | Design-dependent | DNS, TCP/TLS, authentication, and appropriate test read/write |
| Message broker | Receives and emits events | Mandatory if business flows require events | Connectivity, authentication, publish/consume permissions, and topic/queue names |
| Object storage | Stores files or documents | Feature-dependent | Endpoint, TLS, read/write permissions on exact bucket and policy |
| External API | Verification or payment | Flow-dependent | DNS, TLS, authentication, endpoint, and API contract |
| Secret manager | Supplies runtime credentials | Mandatory if app fetches secrets at runtime | Workload identity, secret read permissions, and token refresh capability |

For each dependency, document the endpoint or service discovery name, protocol, port, TLS requirement, authentication method, required application operations, timeouts, owner, and handling when the service is unavailable.

### 2. Layered Connectivity Checks

An application connection typically traverses multiple layers. Checking them in order speeds up fault isolation.

| Layer | Question to answer | Failure examples |
|---|---|---|
| Configuration | Does the app have the right endpoint, port, and service name? | Wrong hostname or staging endpoint used in production |
| DNS/service discovery | Does the service name resolve to a valid address from the runtime environment? | Missing DNS record, wrong namespace, or broken resolver |
| Network and routing | Does the workload have a path to the destination address? | Route, subnet, NAT, or network policy block |
| Firewall and policy | Are the port and traffic source permitted? | Security group or firewall denies TCP |
| TCP | Can a connection be established to the target port? | Connection refused, timeout, or port not listening |
| TLS | Are the certificate, hostname, protocol version, and trust chain valid? | Expired certificate, untrusted CA, or hostname mismatch |
| Authentication | Can the workload prove its identity? | Expired token, wrong audience, or invalid credentials |
| Authorization | Does the identity have permission to perform needed operations? | Can connect, but denied schema read or queue publish |
| Protocol and contract | Does the service understand the app's request and API version? | Protocol, API version, or event schema mismatch |
| Business semantics | Do core operations return valid results? | Query executes, but data or business permissions are wrong |

Do not conclude "the service works" just because a port is open. For example, TCP to a database may succeed while the TLS handshake fails or the application account lacks schema permissions. Test down to the deepest appropriate layer without causing unintended side effects.

### 3. Preparing Connection Details for Each Dependency

Before running checks, gather information from managed configuration:

- Service name or hostname, port, and protocol.
- Relevant namespace, region, VPC/VNet, subnet, or network zone.
- TLS requirements, CA bundle, hostname/SNI, and protocol version.
- Workload identity and token or credential issuance method.
- Resource scope and permitted operations.
- Connection timeout, request timeout, and retry policy.
- Database, schema, topic, queue, bucket, or API path names to use.
- Service version and compatibility contract required by the application.

Never record password, token, or private key values in preflight documentation or logs. Record only secret reference names, the identity used for access, and error codes. If endpoints or hostnames are also considered sensitive in your organization, apply appropriate viewing permissions.

Checks must use the exact target environment's configuration. A passing result from a developer workstation does not prove production shares the same DNS, routes, firewalls, identities, or secrets. Staging may have different endpoints, data, and permissions from production; verify those differences are declared.

### 4. Checking Databases

Databases usually sit on the critical path, so verify more than just an open port.

**Routing and name resolution.** Confirm the database hostname resolves from the workload's network namespace to the right address. For private endpoints, check the environment's private DNS zones and routes.

**TCP and TLS.** Confirm the workload can establish a connection to the database port. If the database requires TLS, check the CA, certificate hostname, certificate expiration, and verification settings. Never disable certificate verification just to make preflight pass.

**Authentication and permissions.** Use the exact workload identity or credential the application will use. Verify the account can log in and holds the required least-privilege permissions on the database/schema. Connecting successfully with an admin account does not prove the application account is configured properly.

**Schema compatibility.** Confirm required migrations have already run or can run in the proper order. If the new version needs new columns, indexes, extensions, or privileges, preflight must verify those prerequisites. Never run destructive migrations or modify real data just to test connectivity.

**Safe test queries.** Use a lightweight, read-only query such as checking database identity, version, or a constant query. If you must verify write permissions, use a test transaction that rolls back on a dedicated test object; avoid writing real business data.

**Connection pools and limits.** Verify that the number of connections expected instances will open does not exceed database limits. A rolling or blue-green rollout can cause old and new versions to coexist, temporarily increasing connection counts. Account for each instance's max pool size, instance count, background workers, and administrative connections.

**Latency and load.** A connection that succeeds but takes several seconds to establish can cause application timeouts under traffic spikes. Record connection and test query times and compare them against the service's operational thresholds.

For example, a database preflight check can confirm:

1. Hostname and port match production configuration.
2. DNS resolves from the workload.
3. TCP and TLS handshakes complete, and the certificate is verified.
4. Workload identity or application credentials log in successfully.
5. The account can access the right database/schema and run a read-only query.
6. The schema is at a version compatible with the new application.
7. Projected connection pools stay within safe limits.

### 5. Checking Other Types of Dependent Services

Each service type requires a test reflecting the operations the application actually needs.

**Cache.** Check endpoint, TLS, authentication, and namespace or key-prefix access permissions. If write testing is needed, use a preflight-prefixed key with a short TTL to avoid overwriting live data. Verify the application handles cache misses or cache unavailability as designed.

**Message broker.** Check broker connectivity, TLS, identity, publish/consume permissions, and existence of required topics/queues. For consumers, verify the appropriate consumer group or subscription. Do not publish fake business events into production topics without a dedicated test channel; use a test topic or safe metadata operations.

**Object storage.** Check endpoint, DNS, TLS, identity, and permissions on the specific bucket/container. If only reads are needed, read metadata or a prepared test object. If writes must be verified, use a unique object name under a test prefix and clean it up per policy.

**HTTP APIs or SaaS services.** Check DNS, TCP, TLS, tokens, audience, endpoint paths, and API versions. An HTTP 200 on the root endpoint does not prove the business API works; call a health endpoint or a provider-supported read-only check operation.

**Secret manager and identity provider.** Verify the workload can obtain valid tokens, access the right secret references, and refresh tokens before expiration. Never print tokens or secrets into logs. If the application fetches secrets at startup, a failure here can prevent the workload from becoming ready.

**Other internal services.** Check service discovery, cross-namespace policies, mTLS, invocation permissions, and version compatibility. With a service mesh, verify both the sidecar/proxy and routing policies if requests traverse that layer.

### 6. Running Checks from the Right Execution Environment

A check is meaningful only when it reproduces the workload's actual conditions:

- Run in the same cluster, subnet, network namespace, or deployment slot whenever possible.
- Use the same service account, managed identity, or workload identity the application will use.
- Use the same DNS resolver, proxy, sidecar, egress gateway, and trust store.
- Read configuration and secret references from the exact target environment.
- Test the exact endpoint, port, API version, and resource scope.
- Use timeouts comparable to the application's, avoiding infinite waits.

A CI job on a public runner may reach the internet while being unable to reach a private production database. Likewise, a command run from a privileged admin machine may succeed while an application pod is blocked by a network policy or lacks IAM permissions. Therefore, never use results from a differently privileged location as a substitute for checks from the workload.

When running directly from the workload context is not yet possible, clearly document the test's limitations. You may run partial checks from a runner or bastion, but final verification must occur from the execution environment or a probe sharing the same network and identity.

### 7. Useful Connectivity Diagnostic Commands

The following commands help isolate each layer. Replace hostnames and ports with approved target environment values. These are diagnostic tools; run them in a shell or container sharing the application's network path.

**DNS check:**

~~~bash
getent hosts db.internal.example
~~~

In environments without `getent`, use an appropriate DNS tool such as `nslookup` or `dig`.

**TCP check:**

~~~bash
nc -vz db.internal.example 5432
~~~

Port `5432` is only a common PostgreSQL example; use the actual port. A successful TCP connection does not verify TLS, login, or access permissions.

**TLS and certificate check:**

~~~bash
openssl s_client -connect api.internal.example:443 -servername api.internal.example -verify_return_error
~~~

Evaluate results against the CA trust store used by the application. If the application uses a custom trust bundle, testing against the shell's default trust store may yield different results.

**HTTP endpoint check:**

~~~bash
curl --fail --show-error --silent --connect-timeout 3 --max-time 10 https://api.internal.example/health/ready
~~~

The endpoint must be a designed safe health check or probe. Never pass tokens directly on the command line, as shell history and process listings can expose credentials. Use the environment's identity mechanism or secure token tooling.

**Database check using an official client:**

~~~bash
psql "host=db.internal.example port=5432 dbname=orders sslmode=verify-full" -c "SELECT 1"
~~~

This example uses PostgreSQL and a read-only query. Credentials should be supplied through secure mechanisms such as service identity, password prompt, or the environment's secret integration; never place passwords in URIs or on the command line. For other databases, use the official client and corresponding test command.

Do not run these commands from a different environment and conclude the production workload can connect. Test within the same network context and application identity.

### 8. Timeouts, Retries, and Unready Services

Dependencies can start slowly or become temporarily unresponsive during deployment. Both the application and preflight checks need explicit timeouts to avoid hanging indefinitely.

- **Connection timeout:** limits the time to establish a TCP or socket connection.
- **TLS/authentication timeout:** limits handshake or token acquisition time.
- **Request/query timeout:** limits operation duration after connecting.
- **Retry with backoff:** retries transient errors with increasing wait intervals, jitter, and a maximum attempt count.
- **Circuit breaker:** stops calling a failing dependency for a period to avoid amplifying an incident.

Never retry indefinitely or retry every error. Transient DNS failures or connection resets can be retried within limits; authentication failures, invalid certificates, or missing permissions typically require configuration fixes and will not disappear on retry. Concurrent retries across many instances can also place heavier load on an already struggling service.

If a mandatory dependency is not ready, the rollout should wait within a defined limit or stop and report a clear error. If an optional dependency is unavailable, the application may proceed only when a designed, observable, and accepted degraded mode exists. Never ignore authentication or TLS failures just to make preflight pass.

### 9. Readiness, Liveness, and Dependency Health

These three concepts serve different purposes:

- **Liveness:** is the process still alive and able to continue running? Liveness should not fail merely because an external dependency is temporarily slow.
- **Readiness:** is the instance ready to receive traffic? Readiness may check mandatory dependencies required to serve requests.
- **Dependency health:** the dedicated health state of the database, broker, cache, or API the application relies on.

If the primary database is unreachable, the readiness probe of an API strictly dependent on that database can report unready so the load balancer stops sending new traffic. Meanwhile, liveness can remain passing to avoid continuously restarting all instances during database maintenance.

Do not include every optional dependency in readiness. For instance, if the email service fails but the API can still create orders and enqueue emails, readiness can remain passing while the system records an email-degraded alert. Probe design must reflect actual serving capability and avoid restart loops.

### 10. Placing Preflight Gates in the Deployment Workflow

Preflight can run before creating new instances, before shifting traffic, or at both points. A useful gate requires clear pass criteria and auditable outputs.

| Gate | Checks | Pass criteria |
|---|---|---|
| Configuration | Endpoints, ports, secret references, identities, and timeouts | Values are valid and belong to the right environment |
| Network | DNS, routes, firewalls, and TCP | Reaches the right endpoint within timeout |
| TLS | Certificate, hostname, CA, and protocol | Handshake succeeds with full verification |
| Identity/access | Tokens, credentials, roles, and resource scope | Workload authenticates and holds required permissions |
| Protocol | Database handshake, HTTP API, broker protocol | Version and endpoint are compatible |
| Application smoke test | Safe test query or operation | Essential functionality works |
| Capacity | Connection pools, quotas, rate limits, and projected load | Within operational limits |

Gate outcomes should take one of these statuses:

- **PASS:** all mandatory conditions succeed.
- **FAIL:** a mandatory condition fails; halt rollout or do not shift traffic.
- **DEGRADED/WAIVED:** an optional dependency is unavailable or an approved exception applies, with explicit scope and expiration.
- **UNKNOWN:** reliable evidence could not be collected; never treat UNKNOWN as PASS.

Each run should store the release identifier, artifact digest, environment, timestamp, checked dependencies, per-layer results, response times, error codes, and probe version. Do not store secrets or sensitive business data in evidence records.

### 11. Example: Preflight for `orders-api`

Suppose a team is preparing to deploy a new version of `orders-api`. The application depends on PostgreSQL for storing orders, Redis for caching, a broker for emitting events, and an external payment API.

**Before rollout**, the pipeline verifies production endpoints and secret references are correct. A preflight job runs in the same network zone using the corresponding workload identity. The job checks DNS and TCP to PostgreSQL, TLS with hostname verification, and then executes a read-only query using the application identity. It confirms the schema is at a compatible version and calculates that the combined connection pools of new instances and old versions stay within limits.

Next, the job checks Redis using a safe operation inside a probe-dedicated key prefix, verifies the broker allows publishing to the required topic without emitting real order events, and calls the payment API health endpoint using an appropriately scoped token. If the payment API is only needed for an optional flow, policy may allow the app to run in a degraded state during an outage; if payments are core to the release, the gate must block rollout.

Once all mandatory dependencies pass, the system creates the new revision and runs smoke tests before shifting traffic. After shifting a portion of traffic, the team continues monitoring connection errors, database latency, connection pools, publish success rate, and payment outcomes. If errors exceed thresholds, stop increasing traffic and execute the prepared recovery plan.

This example shows that checks must reflect dependency criticality and real workload permissions. A probe using an admin account or running from an admin network can yield false-positive results.

### 12. Handling Check Failures

When a check fails, identify the failing layer before changing configuration:

| Observed result | Possible cause | Remediation path |
|---|---|---|
| Hostname fails to resolve | Wrong DNS record, private zone, or resolver | Check service name, zone, and workload DNS context |
| TCP timeout | Route, firewall, network policy, or unresponsive endpoint | Check source/destination, port, routes, and policies |
| Connection refused | Service not listening or wrong port | Check service status, port, and endpoint |
| TLS handshake error | CA, hostname, expired certificate, or TLS version | Check certificate chain, SNI, trust bundle, and TLS config |
| Authentication failed | Wrong or expired token, secret, or credential | Check identity, secret version, and expiration; do not print values |
| Permission denied | Principal lacks permissions on database, topic, bucket, or API | Check IAM/roles and resource scope |
| Protocol/API mismatch | Client and server versions incompatible | Check version contract and upgrade plan |
| Query or request timeout | Load, locks, latency, or overly low timeout setting | Check service metrics, query plans, pools, and timeout thresholds |
| Probe passes but business logic fails | Probe is too shallow or unrepresentative | Add safe smoke tests for critical flows |

If failures appear after the new version starts, compare configuration and logs between the old and new revisions. If all versions fail identically, the problem likely lies in the dependency or environment. Avoid changing multiple layers simultaneously, as this obscures root cause.

### 13. Common Mistakes

**Pinging a hostname and assuming the dependency is ready.** ICMP may be blocked while TCP works, or ping may succeed while TLS and application permissions still fail. Check the exact protocol and operations the application requires.

**Running checks from personal machines or overly privileged runners.** Results do not represent the workload's network and identity. Run from the right environment or a probe sharing the same conditions.

**Using admin accounts to test connectivity.** An admin account may connect successfully even when the runtime account lacks permissions. Use the application identity with least privilege.

**Disabling TLS verification on certificate errors.** This masks trust issues and can allow connections to spoofed endpoints. Fix the CA, hostname, or certificate.

**Using probes that write real data.** A preflight check could create fake orders, send emails, or emit real events. Use read-only probes, rolled-back transactions, or isolated test namespaces.

**Infinite retries.** Unlimited retries prolong pipelines, load dependencies, and mask configuration errors. Enforce timeouts, max attempt counts, and backoff.

**Putting all dependencies into readiness.** A failing optional service can knock all instances out of traffic rotation. Include only dependencies necessary for serving capacity in readiness, and track degraded states separately.

**Ignoring rollout connection load.** Old and new versions running concurrently can double connection pools or consumer counts. Account for total load during the transition phase.

### 14. Pre-Deployment Checklist

Before allowing rollout, the team should confirm:

- [ ] Dependencies are classified as mandatory, optional, and feature-gated.
- [ ] Endpoints, ports, protocols, timeouts, and API/database versions match the target environment.
- [ ] DNS resolves properly from the execution environment.
- [ ] Routes, firewalls, network policies, and egress allow the required connection paths.
- [ ] TCP and TLS handshakes succeed; certificates are fully verified.
- [ ] Workload identity or runtime credentials are valid and have required least-privilege permissions.
- [ ] Database/schema is compatible; test queries do not mutate real data.
- [ ] Dependent caches, brokers, object storage, and APIs are tested using the operations the application needs.
- [ ] Secret manager can supply needed secrets or tokens without exposing values.
- [ ] Connection pools, quotas, rate limits, and rollout transition load stay within limits.
- [ ] Timeouts and retries are bounded; authentication/TLS errors are never bypassed.
- [ ] Readiness reflects mandatory dependencies; liveness does not restart on transient dependency failures.
- [ ] Preflight results are stored with release identifier and artifact digest, without secrets.
- [ ] Criteria for PASS, FAIL, DEGRADED, and authorized exception approvers are clear.

### Conclusion

Pre-deployment connectivity checks must verify the entire path from configuration and DNS through networking, TCP, TLS, authentication, authorization, and application-level protocols and operations. For databases, verify schema, permissions, safe queries, and connection limits; for caches, brokers, storage, and APIs, probes must mirror the exact behaviors the application requires. Running probes from the right environment and identity prevents false positives. When preflight includes timeouts, retries, PASS/FAIL/DEGRADED criteria, and evidence tied to a specific artifact, teams can make rollout decisions based on the actual state of dependencies.
