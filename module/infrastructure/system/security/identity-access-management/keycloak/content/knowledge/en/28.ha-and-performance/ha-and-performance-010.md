# Load Testing Login, Refresh, and Administration

A Keycloak cluster may render the login page quickly yet still bottleneck when many applications refresh tokens concurrently or when administrative jobs create batches of users. Load testing must simulate accurate flows, data, and session states to establish serving capacity, degradation points, and recoverability.

Within the **HA and Performance** chapter, this lesson builds a testing methodology for three workload groups: login, token refresh, and administration. The content applies to Keycloak as a centralized identity management platform in general, without delving into Java or Spring programming.

## 1. Learning Objectives

After this lesson, learners can:

- Translate load targets into measurable and verifiable identity scenarios.
- Distinguish user counts, session counts, flow arrival rates, and HTTP requests/second.
- Design per-virtual-user data and tokens cleanly.
- Measure login success, refresh success, and accurate admin operation outcomes properly.
- Choose appropriate load generation models, test phases, and stop criteria.
- Correlate errors/latency to CPU, database, caches, pools, proxies, and linked systems.

No single requests/second number represents every deployment. Results carry meaning only alongside the version, artifacts, security configuration, topology, dataset, and workload mix used.

## 2. Define Questions Before Running

A test needs to answer specific questions, such as:

- Does the cluster handle peak hours within agreed error and latency limits?
- When one node is lost, is remaining capacity sufficient for target load?
- Do refresh tokens drive database load over budget?
- Do bulk admin operations degrade logins beyond acceptable bounds?
- After an overload wave, do queues and latency return to normal?

Specify acceptance criteria per flow. For instance, an organization might require separate p95 targets for login, refresh, and admin operations, alongside unexpected-error caps. Those thresholds are internal targets based on needs, not Keycloak defaults.

### Units of Measurement Must Be Clear

| Unit | Meaning |
|---|---|
| Users in dataset | Accounts available for the test |
| Active existing sessions | Session state the system must retain/serve |
| Active virtual users | Actors currently executing or waiting in a scenario |
| Logins started/second | Rate at which new login flows enter the system |
| Successful logins/second | Rate completing the entire flow under verification checks |
| HTTP requests/second | Total requests, potentially many per single login |
| Refreshes/second | Token refresh operations, distinct from login counts |
| Admin operations/second | Defined admin business units, potentially spanning multiple API calls |

50,000 users in the database does not mean 50,000 concurrent logins. A multi-step login also does not equate to a single POST to the token endpoint.

## 3. Build Three Separate Workloads, Then Test Mixed Load

| Workload | Purpose | Resources Typically Watched |
|---|---|---|
| Login | Capacity to run authentication flows and issue tokens | Credential-check CPU, database/cache, HTTP paths, IdP/LDAP if present |
| Refresh | Capacity to serve sessions and long-lived token renewal | Session data, database/cache, pools, token processing |
| Administration | Capacity to read/write configuration and identity data | Database, transactions, invalidation, permission checks, pagination |

Testing each workload isolates bottlenecks. Mixed testing reveals how they compete. A system meeting targets under refresh alone can degrade when password logins and user sync run concurrently.

The plan declaration below is solely a **test contract**, not a config file for a specific tool:

```yaml
workload:
  browser_login:
    model: arrival_rate
    target_flows_per_second: 40
  token_refresh:
    model: paced_sessions
    active_sessions: 30000
    refresh_interval_seconds: 300
    stagger_start: true
  administration:
    model: arrival_rate
    target_operations_per_second: 2
```

Numbers are illustrative. The 300-second refresh cycle must match the test's token/session policy; it is not derived automatically from a default lifespan.

## 4. Prepare a Representative Environment and Dataset

The environment must match production on traits affecting behavior: version, build options, providers/themes, authentication flows, password policies, TLS/proxies, database engine, cache mode, and topology.

| Data Group | Characteristics to Simulate |
|---|---|
| Realm/tenant | Count and load distribution |
| Users | Account count, attributes, credential types, federation if used |
| Roles/groups | Counts, composite relationships, and representative memberships |
| Clients/scopes/mappers | Capabilities, token sizes, and active mappers |
| Sessions | Online/offline per demand, age, and client session counts |
| External integrations | IdP, LDAP, SMTP with known latency and limits |

Do not loop on a single user and single client and treat that as load from tens of thousands of users. Ultra-hot caches, lock contention on the same row, and session-limit policies can make the workload behave totally differently from reality.

Use synthetic data, dedicated test credentials, and controlled external endpoints. Never send emails, SMS, or authentications to external partner production systems outside an authorized, tightly bounded plan.

### Separate Data Preparation from the Measurement Phase

Creating initial users, hashing passwords, clients, and sessions can consume heavy resources. If the goal is measuring steady-state refresh, do not mix dataset creation costs into the measurement window unrecorded.

Conversely, if measuring first-login or provisioning, that cost is part of the workload and must stay in scope. Record warm/cold cache conditions so results are comparable.

Keycloak Benchmark includes a dataset provider for test environments. Documentation warns against installing this provider in production because data creation/deletion endpoints are not protected like standard operational endpoints. [Keycloak Benchmark — Dataset Guide](https://www.keycloak.org/keycloak-benchmark/dataset-guide/latest/).

## 5. Login Scenarios Must Complete Full Protocol Flows

For applications using Authorization Code, a scenario may cover:

```text
Generate state, nonce, and PKCE per client/flow
    → open authorization endpoint
    → handle cookies and required login steps
    → receive callback matching redirect URI
    → validate state and extract single-use code
    → exchange code at token endpoint
    → validate token and expected identity claims
```

Tools must maintain separate cookies and anti-forgery parameters per actor. Never hardcode a code, state, or action URL from one login and replay it across all users.

### HTTP `200` Alone Does Not Mean Login Succeeded

A wrong-password page or a fresh login prompt can still return `200`. Verify the callback, code exchange outcome, and token contents per target, such as expected issuer/audience, test user, and expected roles/claims.

Separate server processing time from user think time. A user pausing 20 seconds to enter an OTP is part of the experience flow, yet you cannot attribute all 20 seconds to Keycloak request latency.

### Match the Deployed Login Style

Do not swap browser Authorization Code for a simpler grant just to script easily and call it a benchmark of the same flow. If the system uses PKCE, MFA, WebAuthn, or brokering, document which parts are simulated and which are not automated by the tool.

A mock IdP isolates Keycloak load, yet it does not measure the real IdP's serving capacity. Two tests may be needed: component isolation and end-to-end within stakeholder limits.

Do not weaken password hashing strength or drop security checks for higher throughput while presenting it as production config. For bad-login tests, use a separate scenario and understand brute-force protection behavior rather than disabling it arbitrarily.

## 6. Token Refresh Is a Stateful Workload

Refresh scenarios must start from valid sessions or properly prepared session datasets. Each actor tracks its own tokens and state.

Pseudocode:

```text
session = login_or_obtain_test_session()

while scenario_is_running:
    wait_until_next_refresh_with_defined_pacing()

    response = refresh(session.current_refresh_token)
    check_expected_success_and_access_token(response)

    if configuration_expects_a_new_refresh_token:
        require response contains the expected refresh token
        session.current_refresh_token = response.refresh_token
    else:
        follow the configured protocol contract
```

If configuration issues a new refresh token, update the in-memory value for the next iteration. Never share one refresh token across multiple actors or fire parallel refreshes on the same session unless testing that specific race condition.

### Pacing by Client Behavior

With `S` active sessions, each refreshing once per realistic period `T` seconds evenly staggered:

```text
Average refreshes per second ≈ S / T
```

Example of 30,000 sessions on a 300-second cycle:

```text
30000 / 300 = 100 refreshes/second
```

`T` must reflect the interval clients actually use, consistent with access token and session lifetimes. Having all actors refresh simultaneously produces a burst distinct from staggered steady load. Both may need testing, under distinct names and goals.

### Classify Errors Properly

`invalid_grant` can stem from expired tokens, misused tokens, logged-out sessions, reuse/rotation policies, or script bugs. Do not lump all of these under "server overloaded."

If a request times out after the server may have processed it, retrying with the old token can carry different semantics. Simulate realistic client retries and record indeterminate outcomes rather than retrying until green and discarding errors.

Keycloak Benchmark provides an Authorization Code scenario supporting repeated refreshes at configured intervals and counts; check tool version and connection management behavior. [Keycloak Benchmark — AuthorizationCode scenario](https://www.keycloak.org/keycloak-benchmark/benchmark-guide/latest/scenario/authorization-code).

## 7. Administration Requires Defining Operations and Checking Side Effects

"Admin API load" can encompass very different tasks:

| Operation | What to Confirm |
|---|---|
| List/search users | Pagination, filters, record counts, and response sizes |
| Read client/role | Right resource, permissions, and cache state |
| Create user/client | Exactly one resource created, unique ID, no missed errors |
| Update attribute or permission | Re-read and verify the change actually took effect |
| Add/remove group membership | Accurate relationships, no unintended users touched |
| Delete test resources | Delete only resources owned by the run and confirm deletion |

One business operation may span multiple API calls. Report both operations/second and requests/second to avoid apples-to-oranges comparisons.

Use a dedicated automation identity with least-privilege permissions, separate from personal accounts. Do not grant full admin to every actor merely to avoid handling permission errors in scripts.

### Test Data Must Have Clear Ownership

Resource names can include prefixes and run IDs for lookup, yet cleanup tools still need explicit lists of created IDs and allowed scope. Do not delete all users matching a generic prefix in a shared environment.

Repeatedly creating/deleting the same name causes contention and behaves differently from provisioning thousands of new users. Conversely, creating without cleanup grows the dataset over time and alters results. Pick the model matching the goal and record data growth.

Cleanup can run outside the measurement phase if excluded from goals. If the benchmark is "create-and-delete," both parts are workload and should be measured individually alongside total operations.

Keycloak Benchmark offers admin scenarios such as creating/deleting users, clients, or roles. Pick scenarios matching target behaviors rather than assuming all CRUD operations cost the same. [Keycloak Benchmark — Scenario overview](https://www.keycloak.org/keycloak-benchmark/benchmark-guide/latest/scenario-overview).

## 8. Choose an Appropriate Load Generation Model

### Closed Model

A fixed number of actors perform an operation, wait for completion, pause per pacing, and repeat. When the server slows down, each loop stretches and new-arrival rates drop automatically.

This model suits questions like "what does a fixed group of concurrent users experience," yet can under-deliver target load when the goal is holding a constant arrival rate.

### Open/Arrival-Rate Model

New flows are scheduled at a defined rate, relatively independent of completion rate. Sufficient generator resources are needed to sustain concurrently waiting actors.

The distinction relates to coordinated omission: in a closed model, a slow server makes the tool inject less new work, making results look lighter than intended input load. [Grafana k6 — Open and closed models](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/).

| Question | Model to Consider |
|---|---|
| 2,000 concurrent users with think time | Closed model reflecting described user behavior |
| Sustain 50 new logins/second regardless of latency | Arrival-rate model with adequate spare actors |
| Sessions refreshing on individual schedules | Stateful actors with pacing and staggered schedules |
| Sync job creating users at a known rate | Arrival-rate or batch model reflecting source system |

Every model must report scheduled, actually started, completed, and generator-dropped operations. Never count unstarted operations as successes.

## 9. The Load Generator Can Also Be a Bottleneck

Monitor CPU, memory, bandwidth, sockets, DNS, TLS, and file descriptors on generator machines. Resource-starved generators can add client-side latency or miss target rates even when Keycloak has spare capacity.

Factors to keep steady and document:

- Network location and latency from generators to proxy/Keycloak.
- Generator count, user/session sharding, and avoiding duplicate token use.
- HTTP connection reuse, keep-alive, and TLS handshake policies.
- Static assets fetched in browser/protocol scenarios.
- Clock synchronization and measurement intervals across components.
- Script version, tool version, and workload-affecting parameters.

Do not reuse one persistent connection for the entire test if real clients open new ones; nor close every connection to inflate load if real clients reuse them. Keycloak Benchmark lets you tune refresh connection behavior; align it with the simulated scenario. [Keycloak Benchmark — Benchmark configuration](https://www.keycloak.org/keycloak-benchmark/benchmark-guide/latest/configuration).

Driving load for one user through a single cookie jar also does not simulate thousands of browsers. Each actor needs appropriate data, cookies, and state.

## 10. Run Purposeful Test Phases

| Phase | Purpose | What to Observe |
|---|---|---|
| Smoke | Verify scripts, data, permissions, and assertions | Zero logic bugs before ramping load |
| Warm-up | Stabilize components per warm-cache targets | Caches, pools, startup, and initial latency |
| Steady state | Test target load over an adequate window | Successful throughput, percentiles, resources |
| Ramp/step | Find onset of degradation | Rising queues, pool waits, latency, and errors |
| Burst | Test short spikes or synchronized refreshes | Load shedding and return-to-normal time |
| Soak | Test across multiple token/session cycles | Memory, connection churn, data growth, errors over time |
| Failure/recovery | Node loss or slow dependencies in lab | Remaining capacity, transient errors, and recovery |

Duration depends on the question and cycles to cover. A refresh run shorter than most sessions' refresh period fails to test that long-term behavior. A soak test must also run long enough to catch periodic jobs or relevant time bounds.

Record warm-up and measurement windows separately. Do not strip out bad intervals just to make percentiles look good; if a phase is excluded from steady-state stats, still report that phase's results.

### Stop Criteria

Pre-define stop conditions such as database hitting danger thresholds, unbounded memory/queue growth, errors crossing set limits, or test data leaking out of scope. Upon stopping, still collect evidence and record the last achieved phase/load.

## 11. Measure Success and Latency Accurately

Each scenario needs a business-meaningful definition of success:

| Scenario | Example Success Criteria |
|---|---|
| Login | Valid callback/state, code exchanged, accurate tokens and identity |
| Refresh | Valid access token per config; refresh token lifecycle handled properly |
| Create user | API succeeds and reading back the resource shows required attributes |
| Assign role | Relationship persisted; permission check reflects expected access |
| Search | Results and pagination match test data, not just non-empty body |

Separate metric buckets:

- Scheduled, started, and completed operations.
- Valid successes and unexpected errors.
- Intentional errors in negative scenarios.
- Timeouts or aborted requests with indeterminate outcomes.
- Operations dropped or unlaunched by the generator.

Measure p50/p95/p99 per scenario and per phase alongside sample counts. One combined percentile mixing multi-step logins with fast refreshes hides per-group problems.

For timeouts, do not report percentiles only over succeeded requests. Dropping all timeouts and plotting remaining durations understates degradation.

## 12. Correlate Results with System Observations

| Layer | Useful Signals |
|---|---|
| Per-instance Keycloak | CPU, memory, queues, error rates, processing time, and restarts |
| Database/pools | Active/idle/pending, waits, query/transaction latency, locks, and I/O |
| Cache/cluster | Misses, remote operations, state transfers, membership, and network |
| Outgoing HTTP/LDAP | Connect/read/pool waits, latency, and errors by dependency |
| Proxy/load balancer | Queues, backend distribution, timeouts, TLS, and load shedding |
| Generator | Actual arrival rate, waiting actors, dropped operations, and resources |

Hypotheses to cross-check:

- Slow login with high CPU yet light DB: check credential cost and compute resources.
- Slow refresh with DB pool waits: check session data, queries, and connection budgets.
- Admin writes degrading login: check transactions/locks, invalidation, and resource contention.
- Single slow node: check load distribution, affinity, network, or per-node resource limits.
- Target rate missed while server idle: check generators and load generation model.

Do not reflexively raise pools or threads just because timeouts occur. Identify the waiting layer and dependency capacity before changing settings.

Health `UP` does not prove SLO compliance. Successful metrics scraping also does not prove login flows are correct. Combine health, metrics, and generator functional verification.

## 13. Tools and Security Boundaries

Keycloak Benchmark offers scenarios and tools for reproducible benchmarking. Pick the tool release matching Keycloak; documentation separates released binaries from nightly development branches. [Keycloak Benchmark — Overview and compatibility](https://www.keycloak.org/keycloak-benchmark/).

Other load tools work too if they simulate protocols and state management accurately. Tool names do not substitute for verifying flows, arrival rates, and outcomes.

Data and permission requirements to maintain:

- Use test credentials and narrowly scoped automation admin identities.
- Never log passwords, client secrets, tokens, cookies, or sensitive responses.
- Control HTTP error logging features, as they may capture authentication data.
- Protect datasets, reports, traces, and artifacts at production-equivalent sensitivity.
- Separate load generation from permissions to alter configs outside the test.
- Never deploy unprotected data-generation providers into production.

If tools take credentials via CLI, assess how runners, process listings, and logs are protected in the environment. Never paste production secrets into example commands or repositories for convenience.

## 14. Report for Reproducibility and Review

A report should include:

| Section | Details to Record |
|---|---|
| Goals and acceptance criteria | Flows, load levels, latency/error targets, and fault scenarios |
| Deployment | Version/digest, features, node count, CPU/RAM, database/cache/proxy |
| Dataset | Realm/user/client/role/session counts and distributions |
| Scenarios | Sequences, pacing, retries, cookie/token handling, and connection reuse |
| Load generation | Model, target rate, actual rate, generators, and network placement |
| Results | Successes/second, errors by type, percentiles, and sample counts per phase |
| Observations | Resource signals and timestamps of state transitions |
| Limitations | Unsimulated flows, external mocks, small datasets, or environment differences |
| Artifacts | Script revisions, non-sensitive configs, and run IDs |

Never report "max RPS" without error rates, operation types, and load conditions. A system rejecting most requests instantaneously can post huge responses/second while delivering zero valid capacity.

Before/after comparisons hold meaning only when differences are controlled. If password policy, mapper count, or dataset size changed, note clearly that it is no longer the same workload.

## 15. Repeatable Execution Procedure

A complete test cycle can follow:

1. Define separate targets for login, refresh, and admin operations.
2. Build synthetic environment/dataset, pinning artifact and script revisions.
3. Run smoke tests to confirm every step and assertion works.
4. Measure each workload individually, then run a realistic mix.
5. Ramp load systematically to find degradation and confirm load shedding.
6. Run across adequate token/session cycles and test fault states in lab.
7. Verify generators are not the bottleneck; classify all error types.
8. Tune one parameter group with a clear hypothesis and re-run under equivalent conditions.
9. Report evidence, limitations, and accepted load levels.
10. Clean up run resources properly, secure reports, and revoke unused credentials.

Load testing adds value when it proves both serving capacity and protocol correctness. Login, refresh, and administration carry distinct resource profiles; simulating each flow accurately and measuring them together establishes Keycloak's true capacity, limits, and recovery behavior.