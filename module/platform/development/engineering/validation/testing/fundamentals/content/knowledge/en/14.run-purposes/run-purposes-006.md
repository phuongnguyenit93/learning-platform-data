# Maintenance Testing When Configuration, Environment, or Libraries Change

> **Learning Objectives:** After this lesson, learners can (1) explain why changes to configuration, environments, or libraries still require testing even when business code is unchanged; (2) distinguish confirmation testing/retesting from regression testing; (3) analyze impact and identify at-risk components, journeys, data, and quality attributes; (4) build a compatibility matrix for environments and dependencies; (5) select test scope by risk; (6) prepare baselines, data, environments, and evidence for before/after comparisons; (7) test functionality, integration, security, performance, operations, and resilience after changes; and (8) make deployment, monitoring, or rollback recommendations based on clear criteria.

This lesson belongs to the **Run Purposes** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing *error – defect – failure*, *verification – validation*, test levels and types to designing test cases, preparing data/environments, choosing manual or automated testing, logging defects, and evaluating coverage by risk. This lesson focuses on an often-underestimated situation: **business logic code did not change, yet configuration, runtime platform, or dependent libraries changed — how do we know the system still works correctly?**

## 1. Why Do Changes That Don't Touch Business Logic Still Need Testing?

A scheduling application is running stably. The team adds no new features, yet performs maintenance changes:

- Increasing the database connection pool limit.
- Changing the connection timeout to the payment service.
- Upgrading the database access library.
- Moving the runtime to a new version.
- Updating container images and TLS certificates.
- Changing cache settings or worker count.

Every one of these changes can alter observable behavior. A new database driver may handle data types or transactions differently; a new timeout may cause clients to retry while the old request is still running; a new runtime may alter date/time handling; a new OS image may update CA certificates or system libraries; a larger connection pool may overload the database.

Therefore, **no business code change does not mean zero product risk**. A system is the combined outcome of code, configuration, runtime, libraries, data, infrastructure, and integrated services. When one piece changes, relationships between pieces can also change.

**Maintenance testing** is the testing required after a system or its operating environment is modified, upgraded, migrated, or tuned to confirm that the change works as expected and causes no unacceptable impact on existing parts.

### 1.1. Types of Changes That Commonly Trigger Maintenance Testing

| Change Type | Examples | Potential Risks |
|---|---|---|
| **Application configuration** | Timeouts, retries, cache TTL, feature flags, pool sizes | Altered behavior, increased errors, stale cache, load spikes on dependencies |
| **Infrastructure configuration** | CPU/RAM limits, autoscaling, load balancers, network policies | Saturation, connection failures, misrouting, or faulty scaling |
| **Runtime environment** | Runtime, OS, container base image, browser, devices | Compatibility gaps, locale, timezone, system libraries |
| **Database and middleware** | Database version, driver, proxy, message broker | Changes in transactions, query plans, protocols, or semantics |
| **Direct libraries** | Upgrading HTTP client, ORM, parser, framework | Changed APIs, changed defaults, compatibility errors |
| **Transitive libraries** | Secondary dependencies updated via package updates | New behavior appears even though direct package stayed unchanged |
| **Certificates and security** | CA bundles, TLS policies, secret rotation | Handshake errors, auth failures, changed permissions or connections |
| **Data and schemas** | Migrations, indexes, collations, encodings | Wrong queries, incompatible data, data-losing migrations |
| **Deployment and operations** | CI images, startup commands, worker counts, rollout strategies | Altered build/deploy, duplicate job runs, wrong readiness |

This list does not mean every change requires running the entire test suite. It helps the team identify impact paths to assess before deciding scope.

### 1.2. Which Questions Does Maintenance Testing Answer?

1. Was the change applied accurately and only to the intended scope?
2. Do related functions or quality attributes still meet requirements?
3. Are integrated components still compatible?
4. Is existing data read, written, transformed, and preserved properly?
5. Did regressions arise in flows not modified directly?
6. Did performance, security, stability, or resilience change significantly?
7. If deployment fails, can the team halt, roll back, or recover safely?

## 2. Distinguishing Confirmation Testing and Regression Testing

Both activities are often performed during a maintenance cycle yet answer two different questions.

- **Confirmation testing (retesting):** re-checking the exact issue or change applied to confirm the expected outcome is achieved.
- **Regression testing:** checking related or at-risk parts to find new defects introduced by the change.

For example, the team upgrades a database driver because one query failed with a date data type:

- Confirmation test: re-run the previously failing date-query case and confirm the result is right.
- Regression test: check other queries, transactions, data mappings, reports, and read/write flows using the new driver to uncover side effects.

| Criterion | Confirmation Testing | Regression Testing |
|---|---|---|
| Question | Did the fixed issue / applied change meet requirements? | Did the change break other existing behaviors? |
| Scope | Focused on the recently changed bug or requirement | Directly, indirectly, or risk-affected areas |
| Evidence | Previously failed test or new criteria | Related tests, baseline, dependency map, and risks |
| Example | Confirm the new timeout is applied | Check retries, payments, background jobs, and APIs sharing the same client |

Neither should substitute for the other. A passing confirmation test does not prove adjacent flows remain accurate; broad regression does not by itself confirm the original defect is fixed unless the specific case is re-run.

### 2.1. Regression Does Not Mean Running Every Test Every Time

A large test suite can take hours, need expensive environments, or depend on partners. Running everything after every small change slows feedback loops without a corresponding gain in evidence value.

Select tests based on:
- changed code/configuration/dependency areas;
- dependencies among components;
- defect history;
- severity if a failure occurs;
- usage frequency and number of people affected;
- detectability via quick checks;
- cost and reliability of each test.

A practical approach is running a fast check layer for every change, then adding integration, broader regression, performance, or security tests based on change type and risk level.

## 3. Impact Analysis Before Selecting Tests

**Impact analysis** is the process of identifying components, behaviors, data, and systems that may be affected by a change. It is critical for avoiding two mistakes: testing too narrowly and missing risks, or testing too broadly, wasting time without focus.

### 3.1. Identifying the Exact Change

Before designing tests, collect:
- old and new values/configurations;
- old and new packages/versions;
- old and new runtimes/OS/images;
- commits, lockfiles, build artifacts;
- migrations or deployment scripts;
- changed library defaults;
- changelogs, release notes, deprecations, and breaking changes;
- rationale for change and success criteria;
- rollback or recovery plans.

Do not simply write "upgrade library" without naming the package, versions, and actual dependency tree. One package can pull in many transitive dependencies.

### 3.2. Tracing Dependency Paths

Suppose an HTTP client's timeout is changed. Potentially affected components:

- APIs calling the payment service.
- Workers sending webhooks.
- Data sync jobs.
- Retry and circuit-breaker flows.
- Connection pools or socket reuse.
- Dashboards and alerts monitoring timeouts.
- Reconciliation procedures for transactions with indeterminate outcomes.

A change in a shared library can affect multiple modules even if only one config file was edited.

You can draw a dependency diagram:

~~~mermaid
flowchart TD
  A["HTTP client library / timeout config"] --> B["Payment adapter"]
  A --> C["Webhook sender"]
  A --> D["Background sync worker"]
  B --> E["Checkout flow"]
  B --> F["Refund flow"]
  C --> G["Partner callback"]
  D --> H["Reconciliation job"]
~~~

The diagram does not need to depict the entire architecture. It only needs enough detail for the team to see impact paths and pick corresponding owners/tests.

### 3.3. Classifying Impact

| Impact Group | Questions to Check |
|---|---|
| **Direct** | Which component or configuration was modified? |
| **Indirect** | Which modules share the dependency or consume outputs from that component? |
| **Data** | Are schemas, encodings, precision, timezones, or transactions affected? |
| **Integration** | Did protocols, contracts, authentication, timeouts, or retries change? |
| **Operations** | Did startup, health checks, autoscaling, alerts, or backup/restore change? |
| **Security** | Did permissions, TLS, secrets, dependency vulnerabilities, or logged data change? |
| **Performance** | Did CPU, memory, connections, queues, latency, or throughput change? |
| **Compatibility** | Are client/server/runtime/browser/OS versions within the support matrix? |

### 3.4. Identifying Potentially Affected Areas Lacking Direct Evidence

Not every dependency is fully documented. When lacking a dependency map or traceability, the team should:
- search for usages of the package/configuration;
- inspect relevant service catalogs or architecture docs;
- search tests and logs mentioning the component;
- ask module owners;
- flag unknown areas;
- increase testing in areas with high impact or low detectability.

Missing information is not a reason to assume zero impact. It is a risk that must be recorded.

## 4. Testing When Configuration Changes

Configuration governs how an application runs in an environment. Config changes can alter behavior even when binaries or source code are identical.

### 4.1. Types of Configuration to Review

- Timeouts and retries.
- Connection pools and thread/worker pools.
- Cache TTL, cache size, and invalidation.
- Rate limits, quotas, and concurrency limits.
- Feature flags and rollout percentages.
- Locale, timezone, and date/currency formatting.
- URLs, endpoints, regions, and routing.
- Log levels, sampling, and retention.
- Authentication, authorization, and certificate settings.
- Memory/CPU requests-limits and autoscaling thresholds.
- Queue visibility timeouts, acknowledgements, and batch sizes.

### 4.2. Checking Right Values and Right Scope

Verify:
- New values actually load after deploy/restart per application mechanism.
- Config applies to the right service, environment, tenant, or region.
- No unintended overrides from environment variables, secret stores, or other config layers.
- Defaults and overrides resolve in the designed precedence order.
- Old and new instances do not run mismatched configs unexpectedly.
- Secrets are not exposed when reading or logging configuration.
- Feature flags have the intended state and target audience.

Example: increasing timeout from 2 seconds to 5 seconds:
- More slow requests may complete.
- Workers may hold threads/connections longer.
- Clients may wait longer before retrying.
- Queues may build up.
- Users may see slower responses.
- Gateway or upstream timeouts might still be shorter than 5 seconds.

Hence, check **the entire timeout chain**, not just the value in one file.

### 4.3. Checking Interactions Between Configurations

A value can be reasonable in isolation yet cause failures in combination:

- HTTP client timeout = 5 seconds, gateway timeout = 3 seconds.
- Worker visibility timeout = 30 seconds, actual processing can take 45 seconds.
- Max 5 retries, yet backoff and rate limits fail to throttle sufficiently.
- Cache TTL longer than how long data is permitted to be stale.
- Connection pool larger than the database limit.
- Autoscaling adds workers while dependencies cannot scale proportionally.

Reviews and tests must verify cross-configuration constraints, not only individual values.

### 4.4. Safe Configuration Testing

For operationally impactful changes:
- check schema/format and validation;
- check read/write permissions;
- verify secrets are not logged;
- use a test environment first;
- define load limits and stop conditions;
- verify rollout and rollback;
- monitor metrics after applying.

Do not run heavy load tests or apply risky config changes directly in production without proper approval and operational plans.

## 5. Testing When the Runtime Environment Changes

The environment is the set of platforms and conditions under which software operates. The same artifact may behave differently across runtimes, OSes, containers, databases, browsers, or networks.

### 5.1. Common Environment Changes

| Component | Example Change | Risks |
|---|---|---|
| Runtime | Upgrading Java, .NET, Node.js, Python | Changes in APIs, GC, TLS, encoding, or default behavior |
| Operating system | Upgrading Linux distribution or Windows image | System libraries, file permissions, locale, process behavior |
| Container | Changing base image, user, entrypoint | Missing CA certificates, binaries, permissions, or health checks |
| Database | Upgrading major/minor version | Query plans, SQL behavior, collation, transactions |
| Browser/device | Changing browser version or mobile OS | UI, storage, rendering, security policies |
| Network | DNS, proxy, firewall, service mesh, TLS | Connectivity, latency, handshakes, routing |
| Infrastructure | Instance types, autoscaling, storage | Capacity, I/O, cold starts, failure modes |
| Time/locale | Timezone, locale, clock synchronization | Expiration dates, schedules, timestamps, currency formats |

### 5.2. Building a Compatibility Matrix

A system may support multiple environment versions. A compatibility matrix clarifies which configurations must be tested.

Example:

| Component | Current Version/Config | Target Version/Config | Test Scope |
|---|---|---|---|
| Runtime | Runtime A | Runtime B | Startup, APIs, date/time, GC |
| Database | DB version X | DB version Y | Queries, transactions, migrations, backups |
| Browser | Current supported version | New version per policy | UI, auth, storage, accessibility |
| Container image | Old base image | New base image | Entrypoint, CAs, permissions, health |
| Operating system | Old OS image | New OS image | Files, processes, networking, locale |

You do not need to test every combination if dimensions are large. You can select:
- mandatory combinations per support policy;
- most common combinations;
- combinations with interaction risks;
- oldest/newest versions at compatibility boundaries;
- combinations with defect history.

Document which combinations were not tested and why.

### 5.3. Checking Parity Between Environments

Staging and production do not need to be identical, yet differences must be known:
- instance sizes;
- node counts and topology;
- networking and regions;
- database engine/config;
- feature flags;
- secrets/certificates;
- data and traffic;
- real dependencies vs. sandboxes/mocks.

If the test environment differs from production, results remain valid within the tested conditions. Do not overgeneralize. For major risks, consider canary deployments or bounded production verification once approved.

### 5.4. Checking Time, Locale, and Timezone

Upgrading runtimes or changing container images can alter:
- default timezone;
- timestamp parsing/formatting;
- daylight saving time;
- locale and sorting;
- precision/rounding;
- encoding and collation.

Journeys to inspect:
- appointments crossing midnight/day boundaries;
- expiring coupons;
- transactions across timezones;
- daily reports;
- Unicode data;
- sorting accented names;
- client vs. server timestamps.

Do not rely on wall-clock time to test boundaries when a controlled clock or fixed time data can be used.

## 6. Testing When Libraries or Dependencies Change

Libraries can alter APIs, defaults, error handling, security, performance, and compatibility. Upgrading a dependency is a product change requiring rationale, scope, and evidence.

### 6.1. Distinguishing Direct and Transitive Dependencies

- **Direct dependency:** a package explicitly declared for use by the application.
- **Transitive dependency:** a package pulled in by another dependency.

A small change in a direct package can upgrade multiple transitive packages. Therefore, inspect the actual lockfile and dependency tree, not just package names in the manifest.

### 6.2. Reading Release Notes and Identifying Meaningful Changes

Before upgrading:
- breaking changes;
- deprecated or removed APIs;
- changed defaults;
- changed data types or exceptions;
- changed timeout/retry/connection behavior;
- changed serialization/parsing;
- changed runtime or OS requirements;
- security patches;
- changed licenses or terms of use when applicable.

Do not assume minor/patch updates have zero impact. Versioning conventions are helpful signals, yet must be cross-checked against changelogs, ecosystems, and project policies.

### 6.3. Risks by Library Category

| Dependency Type | Areas to Check |
|---|---|
| ORM/database driver | Queries, mapping, transactions, migrations, pools, locking |
| HTTP client | TLS, timeouts, retries, redirects, connection reuse, proxies |
| Serialization/parser | Schemas, Unicode, nulls, numeric precision, backward compatibility |
| Framework/web server | Routing, middleware, auth, sessions, error handling |
| Authentication/crypto | Tokens, certificates, signatures, key rotation, protocols |
| UI component/library | Rendering, events, accessibility, browser compatibility |
| Logging/telemetry | Structured logs, sampling, redaction, trace propagation |
| Queue/message client | Acks, retries, ordering, duplicate delivery, visibility timeouts |

### 6.4. Checking API and Behavioral Compatibility

A new package can keep identical function names while changing semantics:
- default timeouts;
- callback ordering;
- redirect handling;
- thrown error types;
- automatic retries;
- date or number parsing;
- transaction isolation;
- data encoding/decoding.

Therefore, do not only check "does the code compile." Test behaviors meaningful to the application and integration contracts.

### 6.5. Dependency Security and Provenance

When upgrading libraries:
- scan for known vulnerabilities;
- check package source and artifact integrity per organizational process;
- record lockfiles and versions;
- inspect transitive dependencies;
- verify no unintended packages appeared;
- evaluate licenses when policy requires;
- keep secrets or tokens out of logs/build artifacts.

A security scan is one piece of evidence, not a replacement for provenance review and assessing exploitability in deployment context.

## 7. Planning Maintenance Testing by Risk

### 7.1. Risk Assessment

A qualitative model can be used:

\[
\text{Risk priority} \approx \text{Likelihood} \times \text{Impact}
\]

Scores only assist prioritization; also weigh detectability, recoverability, blast radius, and mandatory obligations.

Example when upgrading a database driver:

| Risk | Likelihood | Impact | Testing Priority |
|---|---|---|---|
| Date/time mapping changes | Medium | High | High |
| Different transaction or rollback | Low–medium | Very high | High/mandatory |
| Connection pool leaks | Medium | High | High |
| Rarely used report gets slower | Medium | Low–medium | Per usage level |
| Startup health check changes | Low | High | High |
| A new lint warning | Medium | Low | Handle per policy |

### 7.2. Layered Scope Selection

A typical strategy includes:

1. **Configuration/build checks:** format, schema, versions, secrets, dependency tree.
2. **Smoke tests:** app startup, health checks, and basic endpoints.
3. **Confirmation tests:** tests proving the specific change works properly.
4. **Targeted regression:** tests for dependent modules and journeys.
5. **Integration/contract:** verify communication with databases, providers, brokers, and APIs.
6. **Performance/reliability/security:** add when the change may impact these quality attributes.
7. **Operational verification:** monitoring, alerts, rollback, backup/restore, and readiness.
8. **Broader regression:** run before release or when impact breadth is large.

### 7.3. Change–Verification Matrix

| Change | Minimum Checks | Additional Checks by Risk |
|---|---|---|
| Timeout/retry config | Verify config loaded, smoke, and timeout tests | Retries, idempotency, load, queues, dependency failures |
| Connection pool | Startup, DB read/write, transactions | Concurrency, pool exhaustion, leaks, DB capacity |
| Runtime/OS image | Build/startup, smoke, file/network/locale | Compatibility, security, performance, soak/long-running |
| Database version/driver | Migrations, CRUD, queries, transactions | Locking, precision, backup/restore, performance |
| HTTP client library | Contracts, TLS, error mapping | Timeouts, redirects, retries, proxies, throughput |
| Cache library/config | Cache hits/misses, invalidation, consistency | Stampedes, stale data, memory, failover |
| Logging/telemetry | Logs/metrics/traces appear accurately | Throughput, redaction, sampling, cardinality |
| Browser update | Core UI smoke, login, navigation | Cross-browser, storage, accessibility, visual |

This table is a starting guide. Real scope depends on the system, change, and risks.

## 8. Preparing Baselines and Conditions for Before/After Comparison

To tell whether a change improved or degraded the system, you need a baseline to compare against.

### 8.1. What Is a Baseline?

A **baseline** is a reference set of pre-change state or results recorded under specific conditions. It can include:
- build and commit;
- dependency versions;
- configuration;
- environment and infrastructure;
- data;
- test cases/runs;
- latency/throughput/error results;
- metrics and logs;
- known defects;
- limitations or exceptions.

Lacking a baseline does not make testing impossible, though before/after comparison becomes harder. Without a baseline, establish independent criteria from approved requirements, SLOs, or test oracles.

### 8.2. Fair Comparisons

To compare before and after:
- keep workloads and datasets equivalent;
- use the same environment or document differences;
- keep out-of-scope configurations unchanged;
- measure identical metrics and windows;
- repeat if noise occurs;
- do not cherry-pick favorable runs;
- record cold/warm cache and warm-up periods.

If you upgrade the runtime while also increasing CPU, changing the database, and altering workload, you cannot attribute all performance differences to the runtime.

### 8.3. Documenting the Change as an Artifact Bundle

A change record may include:

~~~text
Change ID: CHG-DB-042
Purpose: Upgrade database driver to support new runtime
Old version: driver 4.x
New version: driver 5.x
Accompanying changes: updated connection pool config
Using components: order service, report worker, reconciliation job
Risks: date mapping, transactions, pooling, query performance
Baseline: pre-change build/config/test run
Test plan: smoke, confirmation, targeted regression, integration, performance
Rollback: previous artifact and config version; recovery procedure reviewed
Owner: service owner / QA / operations
~~~

This record enables others to reproduce results and know precisely what changed.

## 9. Designing Test Cases for Maintenance Changes

Test cases should link to the change, risk, and test basis. Do not write generic items like "test app after upgrade."

### 9.1. Test Case Structure

- ID and objective.
- Change ID/build/version.
- Relevant test basis or release notes.
- Components and risks.
- Preconditions, environment, and configuration.
- Input/test data.
- Execution steps.
- Expected output.
- Expected state and side effects.
- Metrics or thresholds if performance-related.
- Evidence to save.
- Cleanup/rollback when needed.

### 9.2. Example Test Case After Upgrading an HTTP Client

| Field | Content |
|---|---|
| ID | MAINT-HTTP-RETRY-01 |
| Objective | Verify timeout and retry behavior after client upgrade |
| Preconditions | Provider sandbox can simulate slow responses; request has test idempotency key |
| Input | Create valid payment request; provider responds slower than configured timeout |
| Action | Send request; observe response and retries; look up provider transaction |
| Expected output | API returns status per contract, never falsely claims success before confirmation |
| Expected state | Payment/order is in a reconcilable state; no duplicate transactions |
| Side effects | Attempt and capture counts follow policy; logs include correlation ID without leaking secrets |
| Evidence | Request traces, client metrics, provider sandbox record, DB readback |
| Cleanup | Cancel test transaction or complete sandbox workflow per guidelines |

### 9.3. Example Regression After Database Pool Changes

Test conditions:
- Basic read/write APIs.
- Transaction commits and rollbacks.
- Multiple concurrent requests.
- Connection pool exhaustion and recovery when load drops.
- Workers/jobs sharing the same pool.
- Closing connections upon exceptions.
- Clean startup and shutdown.
- Backup/restore if database or related config changed.

Expected results must follow system contracts. Do not invent connection counts or timeouts as universal standards.

## 10. Testing Migrations and Existing Data

Changes to databases, ORMs, drivers, or schemas can affect existing data. Testing should not simply spin up an empty database and run new tests.

### 10.1. Data Verification Layers

- **Schema compatibility:** tables, columns, types, indexes, constraints.
- **Migrations:** ordering, idempotent re-run safety, resumability on error.
- **Data integrity:** row counts, relationships, uniqueness, nullability, and invariants.
- **Read/write compatibility:** old/new app versions reading and writing data during rollout if architecture requires.
- **Precision/encoding:** currency amounts, Unicode, collation, timezones.
- **Backup/restore:** recoverability per procedure.
- **Rollback/forward recovery:** data state if deployment aborts mid-way.

### 10.2. Destructive Migrations

If a migration alters data types, drops columns, or transforms values:
- take a backup or snapshot per policy;
- test on a representative data copy;
- check record counts and distributions;
- verify before/after invariants;
- test the recovery procedure;
- check compatibility between app versions and schema versions;
- plan for long-running or interrupted migrations.

Never execute a destructive migration in production based solely on one successful run against tiny sample data.

### 10.3. Expand-and-Contract

For systems requiring zero-downtime rollouts, use the strategy:
1. **Expand:** add new structures compatible with the old version.
2. Deploy application capable of reading/writing compatibly.
3. Backfill data or gradually shift traffic.
4. Verify all consumers use the new structure.
5. **Contract:** remove old structures only when no dependent consumers remain.

This strategy reduces schema/app mismatch risks during rollout. It requires testing intermediate transition states, not just the final state.

## 11. Security and Compatibility Testing After Changes

An upgrade may patch vulnerabilities yet also alter protocols, permissions, or authentication behavior.

Examine:
- TLS/certificate handshakes;
- tokens, signatures, and key rotation;
- authentication/authorization;
- cookie/session behavior;
- CORS and security headers;
- dependency vulnerabilities;
- secret injection and permissions;
- sensitive data in logs;
- compatibility with supported client/server versions.

### 11.1. Check Both Valid and Rejection Flows

Example when changing an authentication library:
- valid users can still sign in;
- expired tokens are rejected;
- invalid-signature tokens are rejected;
- insufficient roles cannot gain access;
- logout/revocation takes effect;
- sessions are not leaked across tenants;
- audits and logs contain no tokens.

A security change must not only verify login succeeds. Rejection branches are an essential part of the contract.

### 11.2. Backward and Forward Compatibility

- **Backward compatibility:** new version continues supporting older clients or data as committed.
- **Forward compatibility:** older components handle newer data/protocols within designed limits.

Not every system requires both. Identify supported versions and test realistic combinations in the compatibility matrix.

## 12. Performance and Stability Testing After Changes

Changes to pools, runtimes, caches, drivers, networks, or libraries can alter performance even while functional tests pass.

### 12.1. Selecting Metrics by Change

| Change | Metrics to Monitor |
|---|---|
| Runtime/GC | CPU, memory, allocations, GC pauses, latency |
| Database driver/pool | Connection wait, pool utilization, query latency, locks |
| HTTP client | Connection reuse, DNS/TLS time, timeouts, retries, errors |
| Cache | Hit ratio, evictions, stale reads, memory |
| Worker count/queue | Queue depth, lag, processing time, retries |
| Container/OS | Startup time, resource limits, file/network behavior |
| Logging/telemetry | CPU, I/O, log volume, sampling, latency overhead |

### 12.2. Baseline Comparison

Use equivalent workloads and data to compare:
- p50/p95/p99;
- successful throughput;
- error rate;
- CPU/memory;
- connection/pool wait;
- queue depth/lag;
- startup and recovery times.

A change might improve p50 while degrading p99. Read distributions and behavior under load, not averages alone.

### 12.3. Long-Running and Recovery Checks

If the change affects resource management:
- run a soak test of sufficient duration;
- watch memory/connection/queue trends;
- test restarts and rolling deployments;
- verify workers do not process messages twice outside contract;
- verify system recovery once dependencies return;
- verify alerts and runbooks.

## 13. End-to-End Maintenance Testing Process

### 13.1. Before the Change

1. Record change request, objective, and scope.
2. Identify current and target versions/configurations.
3. Read release notes, dependency trees, and related docs.
4. Perform impact analysis.
5. Identify risks, test conditions, and acceptance criteria.
6. Capture needed baselines.
7. Prepare environment, data, tools, and rollback plan.
8. Agree on owners and stop criteria.

### 13.2. During the Change

- Apply change in controlled branch/build/environment.
- Verify configuration and artifacts match intended versions.
- Run lint/type/build/scans as appropriate.
- Run smoke and confirmation tests.
- Run targeted regression per impact map.
- Run integration, performance, security, or migration tests per risk.
- Collect logs, traces, metrics, and test reports.
- Document any deviations from the plan.

### 13.3. Before Broad Rollout

- Confirm mandatory criteria passed.
- Assess open defects and remaining risks.
- Verify rollback/restore or forward recovery.
- Confirm monitoring, alerts, and on-call owners.
- Prepare limited/canary rollout if suitable.
- Agree on halt or rollback thresholds.
- Obtain decision from authorized stakeholder.

### 13.4. After Deployment

- Run permitted smoke tests.
- Monitor error rates, latency, saturation, and business metrics.
- Compare against production baseline.
- Inspect logs/traces and alerts.
- Verify transactions, data, and background jobs.
- Retain rollback capability during observation window if required by plan.
- Close change once sufficient evidence exists and archive results.

### 13.5. Process Diagram

~~~mermaid
flowchart TD
  A["Change request"] --> B["Impact analysis and risk assessment"]
  B --> C["Baseline, test plan, and rollback"]
  C --> D["Change in controlled environment"]
  D --> E["Config/build/security checks"]
  E --> F["Smoke + confirmation tests"]
  F --> G["Targeted regression and deep tests"]
  G --> H{"Exit criteria met?"}
  H -- "No" --> I["Investigate, fix, or roll back"]
  I --> D
  H -- "Yes" --> J["Controlled deployment"]
  J --> K["Production verification and monitoring"]
  K --> L{"Operational thresholds met?"}
  L -- "No" --> M["Halt rollout / roll back / recover"]
  L -- "Yes" --> N["Close change and archive evidence"]
~~~

## 14. Handling Failures and Rollback Decisions

Not every regression demands a full rollback; nor can every minor issue be ignored. Decisions depend on impact, fixability, scope, and data safety.

### 14.1. Result Classification

- **Pass:** criteria within scope met with sufficient evidence.
- **Fail:** observed deviation from expected results or mandatory thresholds.
- **Blocked:** unable to execute due to environment, permissions, or dependencies.
- **Inconclusive:** executed, yet evidence is insufficient to conclude.
- **Not run:** not executed; record reason and risk.

Never mark blocked or inconclusive as pass to stay on schedule.

### 14.2. When to Halt Rollout or Roll Back?

Halt or rollback may be necessary when:
- data or transaction errors cause severe impact;
- authentication/authorization no longer works properly;
- error rate/latency exceeds operational thresholds;
- migration loses or corrupts data;
- new dependency is incompatible with critical components;
- the system cannot recover or be observed;
- continuing rollout risks escalating impact.

Exact conditions must be defined beforehand. A code rollback does not automatically restore migrated data; verify backward compatibility and data recovery plans.

### 14.3. Rollback Must Also Be Tested

Know:
- which artifact and config versions will be restored;
- whether the new schema is compatible with the old app;
- whether post-deploy data will be lost on rollback;
- how in-flight queues/events will be resolved;
- whether rotated secrets/certificates remain usable;
- who executes and who verifies;
- which smoke/regression tests are needed post-rollback.

If safe rollback is impossible, a roll-forward or compensating migration plan may be needed. Do not treat a rollback button as proof that the system can recover.

## 15. End-to-End Example: Upgrading a Database Driver

### 15.1. Context

A scheduling service upgrades its database driver from version 4.x to 5.x to support a new runtime. At the same time, the team adjusts the connection pool from 20 to 40 connections.

Risks:
- timestamp mapping changes;
- transactions/rollbacks behave differently;
- connections leak / fail to release;
- query plans or performance change;
- database saturates as connection count doubles;
- background jobs sharing the pool fail;
- startup health check changes.

### 15.2. Impact Analysis

| Component | Impact to Inspect | Expected Evidence |
|---|---|---|
| Booking API | Create, read, update schedules | API responses and DB readback |
| Availability query | Time/timezone queries | Boundary tests and query results |
| Cancellation | Transactions, rollbacks, and side effects | Before/after state, audit |
| Report worker | Long queries and shared pool | Job results, queue lag, connection metrics |
| Reconciliation | Reconciling historical data | Counts, aggregates, and invariants |
| Startup/health | Pool initialization and readiness | Logs, health endpoint |
| Database | Connections, locks, I/O | DB dashboard, query plans |

### 15.3. Streamlined Test Plan

1. Verify artifacts, driver version, lockfile, and configs.
2. Run smoke: startup, health, DB connectivity, CRUD.
3. Confirmation test: timestamp field that failed under the old driver.
4. Regression: booking, rescheduling, cancellation, reporting, and reconciliation.
5. Integration: transaction commit/rollback, connection errors, retries.
6. Concurrency: multiple requests holding the same slot.
7. Performance: identical before/after workload; compare p95/p99, throughput, and pool wait.
8. Soak: watch connections and memory over a representative duration.
9. Operational: restart, rolling deploy, readiness, alerts, and rollback.
10. Report results and rollout decision.

### 15.4. Illustrative Hypothetical Results

| Metric | Baseline | After Change | Observation |
|---|---:|---:|---|
| Startup time | 18 seconds | 21 seconds | +3 seconds, check against threshold |
| API p95 | 280 ms | 310 ms | Slightly worse |
| API p99 | 650 ms | 1,200 ms | Tail latency increased noticeably |
| Successful throughput | 180 RPS | 178 RPS | Near baseline |
| Pool wait p95 | 12 ms | 190 ms | Connection wait increased |
| Connection leak | None detected | None detected in measurement window | Does not prove zero long-term leak |
| Data integrity | Pass | Pass in test set | Checked data scope must be stated |

You cannot conclude the change passed just because throughput stayed almost unchanged. p99 and pool wait degraded; the team needs to investigate connection lifecycles, transaction durations, queries, and pool-size impact. If startup time remains within approved thresholds, that delta may be acceptable; otherwise, address it.

### 15.5. Sample Conclusion

> **Not yet eligible to expand rollout.** Smoke and confirmation tests passed; booking and cancellation flows passed on the tested dataset. However, p99 rose from 650 ms to 1,200 ms and pool wait p95 rose from 12 ms to 190 ms. No connection leak was observed during the measurement window, yet duration was insufficient to conclude on sustained load. Investigate pooling/transactions, re-run performance and soak tests, and re-check exit criteria before broad deployment.

## 16. Common Mistakes in Maintenance Testing

| Mistake | Why Dangerous | Better Practice |
|---|---|---|
| Assuming no code change means no testing needed | Config/runtime/dependencies still change behavior | Assess every change by impact and risk |
| Running only smoke tests | Smoke misses compatibility, transactions, and regressions | Combine confirmation and targeted regression |
| Re-running only failed tests | Fails to detect side effects elsewhere | Add regression per dependency map |
| Upgrading multiple dependencies simultaneously | Hard to isolate which change caused errors | Split changes or document combinations and baselines |
| Skipping release notes | Misses breaking changes and new defaults | Review changelogs, migration guides, and dependency trees |
| Testing only on an empty DB | Skips historical data and migrations | Use representative data copies and check invariants |
| Not checking actual config post-deploy | Config may be overridden or unloaded | Perform safe readback/verification |
| Not comparing against a baseline | Unknown how much performance improved or degraded | Keep workload, dataset, and environment equivalent |
| Looking only at average latency | Hides p95/p99 spikes and saturation | Inspect distributions, throughput, errors, and resources |
| Skipping rollback testing | May fail to recover after migrations or secret rotations | Test rollback/restore or roll-forward |
| Closing changes with blocked tests | Decisions rely on incomplete evidence | Document limits, owners, and authorized risk acceptance |
| Broadly suppressing dependency alerts | Masks future issues as well | Scope suppressions with reason, owner, and expiry |

## 17. Practice Exercise: Runtime and HTTP Client Library Changes

### Context

An e-commerce system makes two changes in the same release:
- Upgrades runtime to a new version.
- Upgrades the HTTP client library to a new version.
- Provider connection timeout changes from 2 seconds to 4 seconds.
- Max retries remains 2, yet backoff changes.

Journeys using the client:
- checkout and payment;
- refunds;
- webhook delivery;
- order status sync;
- reconciliation job.

The team has staging and a provider sandbox. Production carries higher transaction volume than staging; the reconciliation job lacks a detailed performance baseline.

### 17.1. Tasks

1. List direct and transitive dependencies to inspect.
2. Build an impact map for the five journeys using the HTTP client.
3. Distinguish confirmation testing from regression testing in this scenario.
4. Write test conditions for timeouts, retries, slow callbacks, and idempotency.
5. Select metrics for before/after comparison.
6. Describe how to check compatibility among runtime, HTTP client, and provider sandbox.
7. Define rollout stop conditions.
8. Write a conclusion if checkout passes while the reconciliation job lacks a baseline and sustained-run tests.

### 17.2. Suggested Answers

**Dependencies to inspect:**
- direct HTTP client;
- internal adapters/wrappers;
- pulled-in TLS, connection pool, serialization, and retry packages;
- runtime and system libraries;
- proxies/service mesh if on the connection path.

**Impact map:**
- Checkout: responses, timeouts, retries, duplicate transactions.
- Refund: amounts, retries, indeterminate states, reconciliation.
- Webhook: signatures, delivery, retries, and duplicates.
- Order sync: ordering, stale state, throughput.
- Reconciliation: batch duration, pagination, timeouts, and completeness.

**Confirmation:** re-run tests proving timeouts or compatibility issues on the prior version, confirming new behavior meets criteria. **Regression:** check other journeys sharing the client plus side effects like payments, refunds, webhooks, and order state.

**Test conditions:**
- Provider responds faster than timeout: handled per contract.
- Provider responds slower than timeout: state is not falsely confirmed as succeeded.
- Response lost after provider processed it: retry does not create duplicate transactions.
- Late or duplicate callback arrives: final state is right and side effects do not illegally repeat.
- Retries hit limit: error is classified, trace is complete, and queue does not grow unboundedly.

**Metrics:** p50/p95/p99, successful throughput, timeout/error breakdown, connection reuse, handshake time, retry count, queue lag, worker completion time, CPU/memory, and provider latency.

**Compatibility:** build on target runtime/client, check TLS handshakes, request/response schemas, proxies, authentication, timeouts, redirects, and error mapping in sandbox. Explicitly note sandbox does not fully represent production.

**Stop conditions:** duplicate/lost transactions, wrong amounts, inconsistent states, security failures, errors/latency above thresholds, unrecovering queue backlogs, or broken monitoring.

**Conclusion when job lacks sufficient evidence:** do not claim the whole release passed. Report checkout passed within scope, reconciliation job is blocked/lacks sufficient evidence due to missing baseline and soak window; describe risks, owners, missing checks, and require authorized decision before expanding rollout.

### Self-Check Questions

1. Why do configuration or library changes still need maintenance testing?
2. How does confirmation testing differ from regression testing?
3. How does impact analysis help select test scope?
4. Why must interacting configurations be tested together?
5. How can upgrading a direct package affect transitive dependencies?
6. Why is testing on an empty database insufficient for migrations?
7. What information must a baseline contain for meaningful comparison?
8. When should performance, security, or soak tests be added?
9. Why must rollback also be tested?
10. Can a blocked test be reported as pass?

**Answer guidance:** (1) Runtime, config, and dependencies can change behavior even when business source code does not. (2) Confirmation checks the specific change; regression looks for side effects on existing behavior. (3) Traces affected components, dependencies, data, integrations, and quality attributes. (4) Timeouts, pools, retries, queues, and gateways interact to create emergent behaviors. (5) A direct package can pull in newer versions of secondary dependencies. (6) It fails to represent legacy data, relationships, migrations, and invariants. (7) Build, versions, configs, environment, data, workload, test results, and metrics. (8) When changes can affect resources, protocols, security, or stability. (9) Because code rollback does not automatically restore data, queues, secrets, or external states. (10) No; mark blocked and record risks lacking evidence.

## 18. Maintenance Testing Checklist

**Before the Change**
- [ ] Are change request, objective, and scope clear?
- [ ] Are old and new versions/configurations recorded?
- [ ] Were release notes, breaking changes, and dependency tree reviewed?
- [ ] Do the impact map and risk assessment have owners?
- [ ] Is an appropriate baseline saved?
- [ ] Are test data, environment, and sandbox prepared?
- [ ] Are acceptance/exit criteria and stop conditions agreed upon?
- [ ] Has the rollback/restore or roll-forward plan been reviewed?

**During Testing**
- [ ] Do configs/artifacts match intended versions and environments?
- [ ] Were smoke and confirmation tests executed?
- [ ] Was regression selected by dependencies and risk?
- [ ] Were migrations and existing data tested if applicable?
- [ ] Were compatibility, security, and performance tested when needed?
- [ ] Were outputs, state, side effects, and business invariants verified?
- [ ] Are logs, traces, metrics, and test results traceable?
- [ ] Are blocked, inconclusive, and not run clearly recorded?

**Before and After Rollout**
- [ ] Are mandatory exit criteria met or covered by valid risk acceptance?
- [ ] Are monitoring, alerts, on-call owners, and runbooks ready?
- [ ] Is a canary/limited rollout in place if appropriate?
- [ ] Are halt and rollback thresholds defined?
- [ ] Were permitted smoke/production verification checks run post-deploy?
- [ ] Are actual metrics compared against baselines and SLOs?
- [ ] Were transactions, data, queues, and background jobs checked?
- [ ] Does the change report save results, limitations, risks, and next actions?

---

**Key Takeaways:** Maintenance testing must be triggered when configuration, environment, runtime, databases, or libraries change, even when business code is unchanged. Start with **impact analysis**, distinguish **confirmation testing** from **regression testing**, keep comparable baselines, and select scope by risk. Test not only startup or one happy path, but also compatibility, data, transactions, retries, performance, security, and operations when relevant. Conclude pass only when measurement conditions, evidence, and limitations are clearly documented; rollback/restore plans must also be verified.