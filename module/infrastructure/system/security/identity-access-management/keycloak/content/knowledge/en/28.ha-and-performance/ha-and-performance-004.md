# Session Data and Behavior When an Instance Fails

## Objectives and Scope

A Keycloak cluster with multiple instances does not automatically guarantee every request succeeds when an instance stops. There is persisted data, data in caches, incomplete authentication state, and responses that may be lost on the way back to the client. To evaluate HA, you must know which step the user is at and where the state required for that step is stored.

This lesson is part of the **HA and Performance** chapter, helping you:

- Distinguish in-progress authentication sessions, SSO sessions, client sessions, offline sessions, and application tokens.
- Explain the conditions for another instance to continue processing.
- Recognize limits of caches, databases, routing cookies, and sticky sessions.
- Distinguish graceful shutdown, abrupt failure, and shared dependency failure.
- Design failover tests that measure both session recovery and request failures.

Examples use a single-site cluster with three instances `K1`, `K2`, `K3`, sharing public endpoint `https://sso.example.org`, database, and appropriate cluster configuration. This is an analytical model, not a replacement for a specific release's HA blueprint. The content applies to general security/operations, independent of application language or framework.

## 1. "Session" Encompasses Multiple State Types

### 1.1. Separate Keycloak Sessions from Application Sessions

| State | Function | Who Needs It |
|---|---|---|
| Authentication session | Holds progress of the authentication process, e.g., entering password, MFA, or waiting for IdP callback | Requests in the login flow |
| User SSO session | Records that the user has authenticated and can continue SSO per policy | Keycloak and related flows |
| Client session | State binding a client to a user's session | Token issuance/refresh flows and protocol-level client management |
| Offline session | State serving granted offline access | Tasks using offline tokens per policy |
| Application session | Login state managed independently by the portal/backend | That application itself |
| Held access token | Time-bounded credential sent to APIs | Token-verifying APIs |

A portal continuing to render pages when `K1` fails does not prove the SSO session recovered on `K2`. The portal may be using its own session or an unexpired access token without calling Keycloak yet.

### 1.2. Cookies Are Not Full Copies of Server State

Cookies can carry protocol-required identifiers/state or a routing hint. They do not replace all server-side data on their own.

If a cookie remains present but the required state is lost or expired, another instance may be unable to continue the flow. Conversely, server data remaining intact while the cookie is not sent due to mismatched hostname/path/TLS can also force the user to re-authenticate.

Therefore, verify data, reachability, and consistent endpoint/cookie configuration together.

## 2. Persistent Data and Caches in Keycloak

### 2.1. Choose the Model Based on the Actual Version

Current Keycloak documentation describes user sessions, client sessions, and offline sessions as stored in the database, with caches serving fast access. Authentication sessions in standard cluster models have their own distributed state. Some newer features/modes alter how these states are stored. See [Keycloak: Configuring distributed caches](https://www.keycloak.org/server/caching).

When designing, record the release, feature flags, and topology. Do not use a session diagram from an old version to assert behavior of a new version, or enable a new mode just because its name sounds helpful for HA.

### 2.2. Classify State to Ask the Right Questions

| Data Type | Primary Question When a Node Is Lost |
|---|---|
| Persisted and cached realm/client/user | Can remaining nodes read accurate data, receive invalidations, and access the database? |
| Persisted user/client/offline sessions | Has required data been saved per the deployment's mechanism, and can other nodes load it? |
| Distributed-cache-only state in the active mode | Are valid copies/owners left, and can the cluster recover? |
| In-flight work within a request | How far did processing get, did the transaction commit, and did the response reach the client? |
| External application or IdP state | Can that party continue and preserve protocol correlation? |

A cache miss differs from data loss. For state with a durable source, another node can reload it; that increases latency but does not necessarily lose the session. For state existing only in cache when all necessary copies are lost, the database cannot reconstruct content never saved there.

### 2.3. Do Not Equate Node Count with Copy Count

Having three nodes does not mean every entry is stored on all three. Caches can be local, replicated, or distributed with different owner rules depending on type and mode.

Also avoid blindly increasing owner counts "to be safer" without understanding which data is already persisted and the network/memory costs. Use options supported by the release; do not tweak internal configs from an old example and assume it remains within support scope.

For distributed state, owner placement across hosts/racks/zones also matters. Two copies on the same physical server provide no tolerance against losing that server.

## 3. Conditions for Requests to Fail Over to Another Instance

```mermaid
flowchart LR
    C[Browser / Client] --> L[Load balancer]
    L --> K1[K1 - failed]
    L --> K2[K2 - healthy]
    L --> K3[K3 - healthy]
    K2 --> D[Database]
    K3 --> D
    K2 <-->|Cluster state / invalidation| K3
```

For `K2` or `K3` to continue, at least the following are required:

1. The load balancer detects/removes `K1` and has paths to healthy nodes.
2. Receiving nodes have matching configuration, providers, keys, and secret sources for the same deployment.
3. Nodes can reach the database and shared components needed for the request.
4. The active cluster/state store supplies accurate state per the architecture.
5. Clients send requests to the same stable issuer/endpoint, preserving correct cookies and protocol correlation.
6. Remaining nodes have sufficient capacity to absorb the increased load.

If one condition is wrong, the situation can look like "session loss" even when no data was deleted. For example, node `K2` using a different hostname causes a broken redirect, or missing a CA prevents calling the IdP at the next step.

## 4. Behavior When Failure Occurs at Different Moments

### 4.1. APIs Using Existing Access Tokens

If an API verifies JWTs locally using already-fetched keys and the token remains valid, `K1` stopping does not invalidate the token's signature or expiration. The API can continue serving without calling Keycloak for that request.

However, there are exceptions to check:

- The API requires introspection or an online check.
- The API does not yet hold the key for the current `kid` and needs to fetch JWKS.
- The token expires, requiring the application to refresh.
- Policy requires checking session/revocation state at another system.

Continuing to call APIs for the first few minutes does not prove the identity system suffered no disruption. Test across refresh boundaries and flows that must contact the server.

### 4.2. Users with an Existing SSO Session

The user returns to Keycloak via the stable endpoint. If the session remains valid, required data is reachable, and `K2` handles it properly, the system can continue SSO without prompting for credentials again.

Zero HTTP errors cannot be guaranteed across all cases: a request in flight to `K1` may drop its connection before the load balancer reroutes. This is the difference between **preserving session state** and **individual request success**.

If the session exceeded idle/max timeout or policy requires re-authentication, prompting for credentials again is valid behavior, not necessarily a failover bug.

### 4.3. During Token Refresh

Refresh requests can be routed to a remaining node and processed if the session/grant, client credentials, and required dependencies remain valid. Refresh tokens must not be treated as usable only on the issuing node.

However, if `K1` processed the refresh but the response was lost, the client does not know the outcome. Refresh token rotation/reuse policies may cause retrying the same value to fail or create conflicts. Multiple workers concurrently refreshing with one token set can also fail independently of HA.

Clients need safe storage for returned tokens, synchronized updates, and protocol-compliant error handling. Do not infinitely retry credential errors or `invalid_grant` as if they were always transient network glitches.

### 4.4. Login or MFA in Progress

A user may have just entered a password and be awaiting OTP when `K1` fails. To continue on `K2`, the authentication session state and required flow data must survive and be accessible to the new node.

If required state copies were lost, the user may have to restart authentication. That differs from a completed user session that has been persisted.

For custom flows, do not store critical state solely in an extension's local memory and expect the cluster to replicate it automatically. Use supported mechanisms, test node switching, and protect flow data.

### 4.5. IdP Callback or Authorization Code Exchange

A callback may arrive at a different node than the one that initiated login. The flow must preserve accurate state, nonce, and request correlation. Do not bypass checking those values to "fix failover."

Authorization codes are single-use per the flow. If the server processed it once but the response was lost, replaying the same code may fail. When the result is indeterminate, the client must follow protocol handling, potentially restarting the flow, rather than asking the server to accept the code again to mask errors.

With SAML, also test request/response correlation, validity windows, and replay protection. OIDC success does not prove an in-progress SAML flow behaves the same when switching nodes.

### 4.6. Offline Access

Offline sessions have their own lifecycle and policies. Losing an instance must not be equated with revoking an offline grant. Continued usability depends on persisted data, grant status, and client credentials.

Offline jobs may run infrequently, so failures may surface days later: a new node missing a secret, a grant hitting idle timeout, or an application still holding an old token. Include them in testing rather than only testing an active continuous browser session.

## 5. In-Flight Requests: Persistence Alone Cannot Promise "Zero Loss"

### 5.1. Three States Seen from the Client

```text
A. Request has not yet been processed by the server.
B. Server processed it, but client did not receive the response.
C. Client received a successful response.
```

When a connection drops, the client may be unable to tell A from B. This is why HA does not automatically provide "exactly-once" semantics for every operation.

Examples:

| Operation | Risk When Retrying Without Knowing the Result |
|---|---|
| Credential change | May have changed while the client thinks it failed |
| Sending action email | May generate multiple emails or multiple requests |
| Code exchange | Code may already have been consumed |
| Refresh with rotation | Old token may no longer be usable per policy |
| Creating admin resource | May create duplicates or fail because the resource already exists |

Do not blindly add retries to every POST. Understand idempotency, result queryability, and recovery paths for each operation.

### 5.2. Incomplete Transactions Differ from Saved Data

Persisting sessions in the database allows recovering state written per the deployment's mechanism. It does not finish a request killed mid-execution, resend lost responses, or recover data outside transaction boundaries.

If a flow calls an IdP, SMTP, or an external system, an external side effect may have occurred while the next step in Keycloak did not complete. Design testing and observability to distinguish these cases rather than blaming every post-crash error on "cache data loss."

## 6. Load Balancers, Affinity, and Stable Endpoints

### 6.1. Sticky Routing Is Not a Data Copy

Sticky sessions can route related requests to the same backend per proxy design. It creates no replicas and cannot rescue a dead node. Proxies must have a fallback path when a backend becomes unavailable.

Recommendations on affinity and cookie usage have changed across releases. Current proxy guidance favors even load distribution rather than treating sticky routing as mandatory; older configurations must be checked against the version. See [Keycloak: Configuring a reverse proxy](https://www.keycloak.org/server/reverseproxy).

Do not hardcode parsing a node suffix out of a cookie without confirming it remains supported. In particular, refreshes and backchannel calls typically do not rely on browser cookies the same way, so browser affinity does not govern all traffic.

### 6.2. Hostname and Issuer Do Not Change per Node

Clients should use the configured stable logical endpoint. Do not let applications store `K1`'s URL while changing the load balancer only for browsers.

Nodes must agree on necessary values for the same deployment: issuer, protocol paths, data sources, keys/providers, and policies. Do not assign each node a separate issuer and expect clients to treat them as one cluster just because the database is shared.

### 6.3. Measuring Failure Detection Time

Break down components for observation:

- Time for health check/load balancer to detect the failed node.
- Time to update routing and drain old keep-alive connections.
- Time for the cluster to detect the lost member and recover state distribution.
- Time for surviving nodes to load data/cold caches from the persistent store.
- Time for clients to retry or restart the appropriate flow.

These phases may overlap; do not mechanically add them into a guaranteed formula. Measure from fault injection until target flows return to desired service levels.

## 7. Health Checks and Controlled Shutdown

### 7.1. Liveness vs. Readiness

- Liveness answers whether the process needs to be restarted per the designed mechanism.
- Readiness answers whether the node is ready to receive required traffic.
- Startup checks serve initialization phases if the platform and version use that mechanism.

Do not just check whether a TCP port opens. A listener may be open while the node is still initializing or unable to reach critical dependencies.

Keycloak provides guidance on health checks and conditions for each check in [Tracking instance status with health checks](https://www.keycloak.org/observability/health). Configure probe interfaces, TLS/mTLS, and network permissions properly; do not expose sensitive metrics/health to the Internet just for convenience.

### 7.2. Graceful Shutdown vs. Crash

In a controlled stop, the goal is:

```text
Mark as not accepting new requests
    -> allow load balancer to update and drain connections
    -> finish in-flight requests within limits
    -> let state/caches stabilize per supported mechanism
    -> stop process
```

Versions supporting shutdown delays/timeouts need configuration aligned with proxy detection times and orchestrator shutdown budgets. Detailed guidance is in the graceful HTTP shutdown section of the [reverse proxy guide](https://www.keycloak.org/server/reverseproxy).

Do not copy a default timeout value into every environment. If a load balancer needs multiple check intervals or uses TLS passthrough, drain timing can differ from a proxy updated instantaneously.

### 7.3. Shutdown Budget and Remaining Capacity

The platform's forced termination limit must cover the chosen stop sequence plus necessary external steps. If the grace period expires before draining completes, a rollout test can effectively turn into a crash test.

Simultaneously, remaining nodes must have headroom. Three nodes running near peak load cannot tolerate losing one node. Traffic shifting onto two nodes can saturate the database/pool/CPU and cause cascading failures.

Do not use overly sensitive probes to restart nodes en masse just because a shared dependency is briefly slow. Design thresholds based on the architecture's recovery capability.

## 8. Single-Node Loss Differs from Larger Scenarios

| Scenario | Points to Analyze |
|---|---|
| Single process crash | In-flight requests, routing, state remaining in durable store/other caches |
| Host containing multiple instances fails | Are state copies/instances genuinely in different failure domains? |
| Full cluster restart | Which state is persisted, and which exists only in memory in that mode? |
| Database failure | Data may remain intact, but nodes cannot read/write; multiple instances affected simultaneously |
| Cluster network partition | Membership, consistency, and topology behavior per blueprint |
| Zone/site loss | Copy placement, database, network, and broader failover procedures |
| Live but slow node | Do timeouts, queues, and routing detect degraded serving in time? |

Do not extrapolate "losing one pod still allows refresh" into "survives database loss" or "multi-site is safe." Failure domains and state sources differ.

Caches are not backups. Persistent sessions do not replace database backups. Replicas do not replace recovery procedures when data is wrongly deleted/updated.

## 9. Controlled Fault Injection Plan

### 9.1. Prepare Scope and Data

Use an authorized environment with bounded load and test accounts. Record release/feature flags, node count, topology, state sources, artifact version, and proxy configuration.

Prepare cohorts:

- Users already logged in with an access token.
- Users with an active SSO session who have not yet opened a second client.
- Users mid-way through password/MFA steps.
- Clients refreshing tokens per real policy.
- OIDC or SAML broker flows if used.
- Representative offline access jobs.

Do not log full cookies, authorization codes, refresh tokens, or access tokens. Use correlation IDs, node, timestamp, flow type, and outcome.

### 9.2. Test Controlled Shutdown First

1. Establish test sessions/flows and record baseline state.
2. Initiate graceful shutdown on one node.
3. Observe readiness, load balancer decisions, and in-flight requests.
4. Execute subsequent steps of each flow through remaining nodes.
5. Measure success rate, re-login rate, and recovery time.
6. Add a new node, verify it joins/receives configuration properly, and takes traffic.

This test verifies maintenance procedures. It does not replace abrupt failure testing because the node has time to drain/transition state.

### 9.3. Test Crashes and Boundary Timing

Repeat with abrupt failure on the chosen node, including these timings:

| Fault Timing | What to Observe |
|---|---|
| Before processing a new request | Proxy rerouting and client handling of failed connection |
| Mid login/password/MFA | Does authentication state survive, or must it restart? |
| Before/after IdP callback | Correlation, replay protection, and flow validity |
| During token refresh | Indeterminate outcome, rotation, storing new token, and retry |
| When user already has SSO session | Continues SSO without re-entering credentials when policy permits |
| When cache is cold or state owner was on failed node | Reload/recovery latency and pressure on database |
| When surviving nodes absorb extra load | Queues, pools, CPU, and cascading failures |

Do not inject failures on additional nodes before the cluster recovers if the scenario only commits to single-node fault tolerance. To test consecutive failures, define separate conditions and stop criteria.

### 9.4. Evaluate with Separate Criteria

Example result record:

```text
Time to remove failed node from routing
Percentage of requests disrupted during transition window
Percentage of SSO sessions still usable when expected valid
Percentage of in-flight logins forced to restart
Refresh success rate and rotation/invalid_grant error rate
p95/p99 latency of surviving nodes and database
Time to return to target service level
Evidence that state/nonce/MFA/permission checks were not bypassed
```

A test may preserve most sessions while still failing a few requests. Or APIs may keep working with old tokens while refresh is broken. Separating metrics avoids reporting an under-scoped "HA passed" result.

## 10. Diagnosing "Session Loss" Symptoms

| Symptom | Questions to Check |
|---|---|
| Fails only when switching nodes | Do nodes share identical configuration, key providers, secrets, and provider versions? |
| Browser redirect loop | Are hostname/path/TLS/cookies and forwarded headers consistent? |
| In-flight login lost, logged-in session survives | Where are the two state types stored, and can caches retain required copies? |
| Access token calls API, but refresh fails | API validates locally; what failed in grant/session/credential or token endpoint routing? |
| Only one client must re-login | What are that client's timeout overrides, application session, or custom flows? |
| All nodes fail simultaneously | Are shared database, IdP, LDAP, DNS, or secret sources failing? |
| Errors spike after node crash | Were remaining capacity, cold cache, queues, and reconnect storms accounted for? |
| Session rejected after long interval | Did idle/max/offline timeout actually expire rather than an HA bug? |
| New node joins, but cannot continue flows | Are cluster membership, state store, and effective configuration correct? |

Do not "fix" issues by extending timeouts indefinitely, disabling MFA, dropping nonce/state, or skipping token validation. Such changes can make flows appear to succeed while breaking security properties required during failover.

## 11. Applied Exercise

A three-instance cluster uses the database to persist sessions per the chosen configuration. An operator forcibly stops `K1`. Afterward:

- The portal continues calling APIs for three minutes.
- Some users entering OTP have to start over.
- One client receives `invalid_grant` after retrying a refresh.
- The two remaining nodes show sharply increased latency.
- The load balancer still sends requests to `K1` for a while because health checks are slow.

**Task:** explain why these symptoms cannot be lumped into a single cause of "the database did not keep sessions."

**Analysis approach:**

1. The portal may be using valid access tokens with APIs verifying locally. Test refresh and new SSO to evaluate Keycloak.
2. Users on OTP need the authentication session of an incomplete flow. Check where it is stored, remaining state copies, and node-switching capability in the active mode.
3. The refresh may have been processed while the response was lost; retrying the same token can conflict with rotation policy. Analyze timing and client behavior rather than removing reuse controls.
4. Surviving nodes absorb higher load and may load data into cold caches. Measure CPU, database, pools, and queues, not just session counts.
5. Slow health checks create a window sending requests to a dead backend, independent of session data durability.
6. Test graceful shutdown separately to verify draining, then crash-test to determine actual disruption levels.

Design record template:

```text
Release and feature flags:
Session/state types and corresponding storage sources:
Cluster/failure domains and data policies:
Endpoints/issuer/cookies to keep consistent:
Routing, affinity if any, and fallback:
Health checks, draining, and shutdown budget:
Capacity after losing one node:
Retry/recovery per client/flow:
Fault injection scenarios and results:
Known limits and conditions requiring re-login:
```

Session fault tolerance is determined by **state type**, **failure timing**, **access path to state**, and **client behavior**. HA design must preserve both continuity and security checks while clearly stating which requests may need to be retried or restarted when an instance is lost.