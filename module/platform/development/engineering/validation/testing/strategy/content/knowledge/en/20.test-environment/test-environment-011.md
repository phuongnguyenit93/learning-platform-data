# Establishing Contingency Plans When Test Environments or External Services Are Unavailable

Test environments and external services can go down right when the team needs to verify a change. A test database crashes, staging becomes unreachable, a payment provider enters maintenance, sandbox credentials expire, or a shared service overloads—any of these can interrupt testing.

Without a contingency plan, teams either wait indefinitely without knowing when work can resume, or arbitrarily skip tests to hit deadlines. Both choices create risk: development time is wasted, evidence goes missing, and decision-makers may falsely assume the system was thoroughly verified.

Contingency planning enables teams to safely continue independent activities, identify precisely which tests must wait for real dependencies, and restore complete evidence once environments or services recover. Plans must specify activation triggers, fallback options, limitations of each option, accountable owners, result labeling rules, and catch-up execution workflows.

The goal is maintaining momentum while preserving the integrity of test evidence. A mock can verify response-handling logic, yet never proves the real provider is healthy. A backup environment can enable running tests, yet yields equivalent evidence only when configuration, data, and versions meet required criteria.

## 1. Distinguishing Environment Outages from External Service Outages

A test environment is the collection of infrastructure, configuration, data, and services needed to run tests. It may include the application, databases, queues, networking, DNS, certificates, accounts, CI runners, observability tools, and supporting services.

External services are dependencies outside the direct control of the product team or organization. Examples include payment gateways, identity providers, email services, shipping platforms, data APIs, geolocation services, or partner-managed sandboxes.

Both types of issues can occur together. For instance, staging runs fine yet cannot reach the payment sandbox; or the sandbox is healthy yet DNS inside the test environment fails to resolve the provider's address.

### Common Forms of Unavailability

| Outage Type | Example | Impact on Testing |
|---|---|---|
| Application environment | Staging fails to start, broken build | Cannot execute application journeys |
| Database | Test database disconnected or wrong schema version | Cannot read, write, or verify data |
| Shared infrastructure | CI runners, broker, DNS, or network fails | Multiple test suites blocked simultaneously |
| Config and permissions | Expired secrets, wrong certificates, locked accounts | Connection or authentication fails |
| External services | Payment sandbox or partner API down | Cannot verify real interactions |
| Test data | Corrupted fixtures, incompatible snapshots | Scenarios lack valid initial state |
| Resource limits | Quota exhausted, rate-limited, or overloaded | Test timeouts or flaky outcomes |
| Version changes | Dependent API or schema changed | Contracts and data become incompatible |

Distinguish genuine dependency unavailability from product or test code bugs. For instance, an API returning 401 could indicate an expired secret, yet could also mean the application sent a malformed token. Do not trigger contingency fallbacks until evidence sufficiently classifies the root cause.

## 2. Goals and Principles of Contingency Planning

A sound plan balances four goals:

1. **Safety:** cause zero unintended side effects on real data, accounts, or systems.
2. **Continuity:** enable continuing tests that do not rely on the failing component.
3. **Evidential honesty:** clearly state what was verified using substitutes and what remains unproven.
4. **Recoverability:** provide a path back to standard environments, catch-up runs, and closing test gaps.

Principles to enforce:

- Prepare plans before incidents occur, especially for critical dependencies.
- Choose fallbacks based on risk type and test objectives.
- Never treat mock or stub outcomes as equivalent evidence to real dependencies unless proven equivalent.
- Never turn blocked status into passed just to keep pipelines green.
- Never use production data or real credentials as uncontrolled workarounds.
- Log the decision-maker, activation timestamp, and deactivation timestamp.
- Rerun tests requiring real dependencies once services recover.
- Conduct post-incident reviews to improve availability and reduce downtime.

Contingency plans do not eliminate dependencies. They intentionally govern what teams can proceed with and what must wait.

## 3. Inventorying Dependencies and Assessing Criticality

You cannot plan for a dependency the team has not identified. Inventory components required for each test layer and critical journey.

Information to record:

- Component or service name.
- Owning team and support contact.
- Purpose in testing.
- Related environments and endpoints.
- Criticality per flow.
- How unavailability is detected.
- Available fallback options.
- Evidence limitations of fallback options.
- Expected recovery time or service-level commitments if any.
- Recovery verification procedure.

### Classifying Criticality

Use three tiers:

| Tier | Meaning | Preparation |
|---|---|---|
| Release-critical | Cannot make a safe release decision without evidence | Maintain verified fallbacks and release-blocking rules |
| Schedule-critical | Partial work can proceed when dependency fails | Prepare mocks, alternate environments, or local runs |
| Supporting | Can be deferred or replaced briefly by manual checks | Document contacts and recovery instructions |

Criticality must tie to test objectives. An email service may be merely supporting during order calculation tests, yet release-critical when testing mandatory notification workflows.

### Dependency Mapping by Flow

For example, a checkout journey may depend on the web app, order API, database, inventory service, payment sandbox, webhooks or message broker, and notification service.

If the payment sandbox goes down, teams can still verify order creation, input validation, and partial state transitions using stubs. However, verifying live contracts and real vendor behavior must be flagged as missing.

## 4. Choosing Appropriate Contingency Options

No single workaround solves every outage. Select based on the test question.

### Backup Environment

Use a pre-prepared secondary environment with matching versions, configuration, and data. Useful when the primary environment suffers infrastructure outages or undergoes maintenance.

Before switching over, confirm the backup environment has not suffered schema drift, missing secrets, or data differences that alter outcomes.

### Local or Ephemeral Environments

Use containers, compose stacks, or ephemeral environments to run the application alongside instantiable dependencies. This reduces reliance on shared environments and suits unit, component, or select integration tests.

Verify differences in configuration, networking, resources, and versions relative to the target environment.

### Mocks, Stubs, and Fakes

Use to simulate a dependency when testing how your component handles known responses:

- Stubs return predefined responses.
- Mocks record or verify interactions.
- Fakes provide simplified implementations approximating required contracts.

They keep logic and error-branch testing moving, yet never verify real services are healthy.

### Service Virtualization

Simulate services with configurable scenarios including success responses, errors, latency, timeouts, rate limits, and malformed messages. Suits dependencies with hard-to-reproduce behaviors or unstable sandboxes.

Simulation models must be versioned and periodically reconciled with current contracts.

### Alternate Sandboxes or Vendors

If a second sandbox or approved equivalent provider exists, switch over when contracts and settings are compatible. Never arbitrarily swap providers or endpoints during testing since behavior, data, and limits may differ.

### Independent Dependency-Free Testing

Isolate tests needing none of the failing service and keep running them. For example, run unit tests, static checks, UI tests with mocked backends, or contract tests using stored schemas.

This is typically the lowest-risk choice when recovery timelines are unknown.

## 5. Fallback Selection Matrix by Test Objective

Fallbacks make sense only when aligned with the evidence needed.

| Objective | Usable Fallback | Missing Evidence |
|---|---|---|
| Test logic handling success responses | Stub or fake | Real service behavior |
| Test timeouts and retries | Service virtualization or fault injection | Real vendor characteristics |
| Test schemas and message structures | Contract tests with versioned schemas | Real endpoint availability and configuration |
| Test data persistence | Compatible ephemeral database | Target environment infrastructure differences |
| Test cross-service journeys | Full backup environment or service virtualization | Simulated dependencies |
| Test vendor integration | Verified backup sandbox | Differences between sandbox and production |
| Test UI | Local environment with fake backend | Real integration and real data |
| Post-deployment verification | Wait for target recovery or use equivalent staging | Evidence on the actual target environment |

Before choosing, answer:

1. What is the specific test question?
2. Which part of the system must execute for real?
3. Which dependencies can be substituted without altering test meaning?
4. Which assertions remain valid?
5. How must results be labeled?
6. Which tests must rerun once the dependency recovers?

If clear answers are lacking, run independent tests and mark dependent tests blocked.

## 6. Distinguishing Dependency Simulation from Product Fallback Testing

Two objectives are frequently confused.

**Testing contingency fallbacks** let teams keep testing when real environments or services go down. For instance, using a stub to check how the order service handles a payment decline.

**The product's own fallback mechanisms** are behaviors the system must execute when real dependencies fail. For instance, moving a transaction to pending reconciliation, showing proper user messaging, or failing over to a backup vendor.

Using stubs to continue testing does not prove the product's fallback mechanisms work. Verifying those mechanisms requires controlled fault injection in a suitable environment to observe real application behavior.

For example, if the product includes a circuit breaker, tests must verify the error threshold opening the circuit, handling of subsequent requests, wait durations before retrying, half-open state transitions, closing criteria upon recovery, and corresponding logs, metrics, and alerts.

Mocks can check this logic at component level. Integration or controlled chaos tests must verify behavior with real connections and dependencies within safe boundaries.

## 7. Defining Activation Triggers for Contingency Plans

Do not switch modes over a single failed request. Isolated failures may stem from data, test code, or config. Enforce explicit detection criteria and thresholds.

Signals may include:

- Consecutive health check failures over a defined window.
- Inability to establish connections to endpoints.
- Timeout or error rates exceeding thresholds.
- Runners or environments failing to provision.
- Databases failing basic probe queries.
- Sandboxes returning maintenance notices or locked quotas.
- Expired certificates, tokens, or secrets.
- Dependency owners confirming an outage.
- Wait durations exceeding agreed pipeline limits.

### Distinguishing Transient Glitches from Prolonged Outages

Define three operational states:

| State | Reference Criteria | Action |
|---|---|---|
| Healthy | Health checks and probe transactions pass | Use standard environment |
| Degraded | Intermittent errors, high latency, or partial unavailability | Bounded retries, reduce load, and notify |
| Unavailable | Consecutive check failures or confirmed outage | Activate approved contingency plan |

Thresholds must reflect dependency traits. An API may tolerate several seconds of latency; a database used for concurrency tests may enforce stricter readiness criteria.

### Avoiding Unbounded Retries

Retries help bridge brief network blips, yet excessive retries bloat pipelines and hammer struggling services. Enforce timeouts, max attempt caps, and appropriate backoff. If failures persist, transition to blocked or trigger fallbacks per rules.

## 8. Preparing Backup Environments Before Needed

Backup environments work only if tested periodically. An environment existing only on paper—unable to boot, missing data, or running stale versions—is no reliable fallback.

Preparation checklist:

- Designated owner and operational contact.
- Activation instructions and usage criteria.
- Defined application and schema versions.
- Safe test data seeding mechanisms.
- Managed secrets, certificates, and access permissions.
- Resource limits and concurrency caps.
- Cleanup and reset mechanisms.
- Logs, metrics, and diagnostic tooling.
- Criteria verifying sufficient parity.
- Periodic check schedules with recorded outcomes.

### Periodic Failover Drills

Run brief drills confirming the backup environment boots, connects to required dependencies, holds matching schema/data versions, passes sample suites, supports switching back to the standard environment, and cleans up data and resources safely.

Drills uncover stale settings early and prevent discovering a broken fallback while a release is blocked.

## 9. Designing Contingencies for Shared Environments

Shared environments face multi-team traffic, deployment schedules, and accumulated data. During outages, prevent teams from applying conflicting fixes simultaneously.

### Tracking Environment Status

Track environments through states: ready, deploying, under maintenance, degraded, unavailable, recovering, and awaiting post-recovery verification.

Broadcast status somewhere teams inspect before launching pipelines or test sessions.

### Steps When Shared Environments Fail

1. Confirm failure via health checks and an independent probe.
2. Record timestamp, impact scope, and active users.
3. Pause tests likely to corrupt data or pile on load.
4. Shift independent tests to local environments or dedicated runners where suitable.
5. Preserve logs, state, and data needed for debugging.
6. Hand recovery to the environment owner.
7. Inspect schemas, data, and configuration post-recovery.
8. Run smoke tests before reopening to teams.
9. Announce status and resume in priority order.

Never wipe a shared environment before assessing cross-team impact or preserving necessary debugging evidence.

### Shared Data and Snapshots

For rapid recovery, snapshots help recreate state. Record schema versions, creation timestamps, data provenance, and applied migrations. Outdated snapshots may conflict with newer applications.

When resetting data, specify who holds reset authority, deletion scope, and restoration procedures. Never use unprotected production data as test snapshots.

## 10. Fallbacks When External Services Are Unavailable

External services experience maintenance windows, quotas, rate limits, unstable sandboxes, or contract changes. Maintain tailored fallbacks per critical dependency.

### Payment Gateways

Use stubs or service virtualization to test approved payments, declined transactions, timeouts before and after vendor processing, duplicate or delayed webhooks, rate limits, auth failures, and ambiguous transaction states.

When sandboxes recover, rerun contract and real integration tests to verify endpoints, authentication, payloads, webhooks, and reconciliation.

### Email or SMS Services

Use test mail catchers or stubs to verify content, recipients, and trigger rules. Test live vendor integration, send caps, delivery statuses, and error handling separately.

Never route test notifications to real users while running temporary fallbacks.

### Identity Providers

Use simulated identity providers to verify logic handling valid, expired, or under-scoped tokens. However, verifying issuer settings, signatures, key rotation, metadata, and real login flows still requires real dependencies or validated equivalent environments.

### Data or Shipping APIs

Use controlled response fixtures to check mapping and business rules. Log payload versions and sources. Once services recover, re-verify schemas, error codes, rate limits, and live behavior.

## 11. Managing Mocks, Stubs, and Fallback Response Data

Simulations are useful only if they reflect contracts the application must handle. A stub hardcoded around stale assumptions can pass tests even after live integrations changed.

Manage:

- Contract or schema versions represented by the simulation.
- Provenance of request/response examples.
- Success and failure scenarios.
- Response times and timeout behaviors.
- Boundary values and anomalous payloads.
- Last compatibility verification date.
- Simulation model owner.

### Simulate More Than Happy Paths

Effective simulations must cover valid responses, missing fields or malformed payloads, business error codes, auth/permission errors, timeouts and dropped connections, slow responses, duplicate or out-of-order messages, rate limits, and indeterminate outcomes after request processing.

### Checking Divergence Between Simulations and Real Services

Once dependencies recover, run contract tests or comparison suites to catch stale simulations. If schemas shifted, update models and identify tests needing reruns.

Never reuse recorded responses from old runs without checking for sensitive data, contract versions, and age. Recorded data must be sanitized, sourced, and stripped of tokens or real user identifiers.

## 12. Classifying Results When Contingency Plans Activate

Test results must honestly reflect what transpired. A passing test using a mock carries different meaning from one passing against real dependencies.

Use explicit statuses:

| Status | Meaning |
|---|---|
| Passed | Executed under intended conditions and all assertions passed |
| Failed | Executed and at least one assertion failed |
| Blocked | Could not run or finish due to environment/dependency unavailability |
| Skipped | Intentionally bypassed under documented rules |
| Passed with substitute | Passed using mocks, stubs, fakes, or alternate environments |
| Inconclusive | Ran yet evidence is insufficient to conclude |
| Not run | Not executed during this evaluation |

If tooling supports only Passed/Failed/Skipped, log dependency types and active fallbacks in metadata or reports. Never fold Passed with substitute into Passed silently.

### Never Convert Blocked into Passed

If a test cannot run because a sandbox is down, mark it blocked. If a separate test uses a stub to verify handling logic, that test passes within simulation scope. Report both outcomes distinctly.

### Distinguishing Skipped and Blocked

- **Skipped:** the team intentionally bypassed execution per rules—e.g., scheduled-only tests or out-of-scope platforms.
- **Blocked:** the test needed to run yet could not execute due to dependency or environment conditions.
- **Passed with substitute:** executed via fallback options, carrying bounded evidence.

This distinction shows decision-makers precisely where test coverage remains incomplete.

## 13. Defining Pipeline and Release Blocking Rules

Not every dependency outage warrants halting entire pipelines. Categorize tests by criticality and pre-define responses before outages strike.

### Tests That Can Continue

Examples: unit tests requiring no external environments; static checks and code analysis; component tests using verified fakes; contract tests using managed schemas; UI tests against fake backends when testing UI behavior alone.

### Tests That Must Wait for Real Dependencies

Examples: verifying payment vendor integration; testing real callbacks or webhooks; checking identity provider authentication settings; performance testing on target infrastructure; verifying migrations on target database versions; post-deployment smoke tests in target environments.

### Decision Rules

| Situation | Pipeline Action | Release Condition |
|---|---|---|
| Independent tests pass | Continue | Supports only risks covered by those tests |
| Substitute tests pass | Continue with separate label | Cannot replace real integration evidence if risk requires it |
| Critical tests blocked | Mark blocked and notify | Never treat as passed; requires catch-up run or authorized risk decision |
| Unstable environment | Halt affected suites or switch to verified environment | Assess impact on evidence reliability |
| Confirmed product defect | Fail and file issue | Resolve per release criteria |
| Only supporting dependency down | Continue independent suites | Document unverified functional areas |

Blocked critical tests can hold up releases. If the organization approves an exception, document the authorized approver, rationale, risk, mitigations, and review date. Testers must never unilaterally flip blocked statuses to pass.

## 14. Designing Pipelines to Isolate Dependencies

Pipelines should partition tests into groups by dependency footprint so one service outage does not discard all results.

Reference structure:

- **Fast group:** static checks, unit, and component tests.
- **Contract group:** schema and producer–consumer compatibility checks.
- **Simulated integration group:** service virtualization for fault scenarios.
- **Real integration group:** requires real environments or sandboxes.
- **E2E group:** requires collaborating components in equivalent environments.
- **Post-deployment group:** runs on target environments when eligible.

### Readiness Gates

Prior to launching environment-dependent groups, pipelines can verify endpoint reachability, exact service versions, database queryability, matching schema revisions, valid accounts and permissions, required seed data availability, and available rate/quota headroom.

If gates fail, stop that dependent group with a clear reason while permitting independent groups to proceed if policy allows.

### Never Rely on a Single Health Check as Full Evidence

A health endpoint returning 200 proves only basic readiness. It does not prove business transactions, permissions, data, or integrations work. A lightweight read-only or safe test-transaction smoke check may be needed to verify readiness for a suite.

### Separating Retries and Reruns

Retries repeat within the same execution under defined rules. Reruns re-execute a group or pipeline after conditions change. Keep full history so initial failures are never erased.

## 15. Protecting Data and Credentials During Switchover

Outages create pressure to find the fastest workaround. Yet switching to backup environments or services must never weaken data and access controls.

Ensure:

- Never use production accounts or secrets casually in test environments.
- Never copy real personal data into backup environments without authorization and safeguards.
- Use suitable synthetic or anonymized data.
- Manage backup environment secrets separately with expiration dates.
- Enforce least-privilege access.
- Keep logs and artifacts free of tokens, passwords, or sensitive data.
- Enforce access control and retention caps on snapshots.
- Clean up test data once runs finish.

If fallbacks alter endpoints, verify certificates, hostnames, permissions, and service identities. Never disable TLS checks or bypass authentication just to force connectivity.

## 16. Incident Activation and Coordination Workflow

A brief, role-clear workflow prevents ad-hoc decisions under time pressure.

### Step 1: Detect and Confirm

Collect connection errors, health checks, logs, and onset timestamps. Verify via an independent check rather than acting on a single failing test.

### Step 2: Scope Impact

List affected environments, services, test suites, development teams, and release milestones. Determine whether independent tests can proceed.

### Step 3: Notify and Assign Leads

Broadcast status, coordinator, recovery team, and next update time. Do not wait for final root-cause analysis before notifying teams that testing is impacted.

### Step 4: Select Fallback

Based on test objectives, pick backup environment, local stack, stubs, service virtualization, or test deferral. Explicitly document missing evidence.

### Step 5: Activate and Verify Fallback

Check versions, schemas, data, configuration, permissions, and smoke tests before running. Label results distinctly from standard runs.

### Step 6: Monitor and Reassess

Track outage duration, new errors, fallback limits, and recovery progress. If the fallback loses reliability, halt and pivot.

### Step 7: Restore Standard Environment

Once dependencies return, verify health checks, versions, schemas, data, and configuration. Run smoke tests before reopening full test suites.

### Step 8: Run Catch-Up Tests and Close Incident

Execute blocked or substitute-only tests, update reports, resolve discrepancies, and document lessons learned.

## 17. Defining Roles and Decision Authority

Plans must designate who activates fallbacks, who supports recovery, and who holds release risk authority.

| Role | Responsibility |
|---|---|
| Test coordinator | Assess impacted suites, pick approved fallbacks, and track evidence |
| Environment owner | Confirm outages, restore environments, and verify versions and data |
| External service owner | Contact vendors, track status, and confirm service recovery |
| Development team | Distinguish product vs. dependency defects and adjust tests/apps if needed |
| Platform team | Support networking, runners, secrets, containers, and infrastructure |
| Product owner or approver | Decide risk acceptance when critical evidence is missing |
| Test owner | Update labels, configuration, fixtures, tests, and catch-up plans |

RACI matrices help when multiple teams collaborate. For every release-impacting choice, designate final accountability. Test coordinators can flag gaps and propose options, yet business risk acceptance belongs to authorized decision-makers.

## 18. Recovery and Catch-Up Testing After Service Restoration

An environment outage does not end when health checks turn green. Teams must close evidence gaps.

### Verifying Environment Recovery

- Confirm endpoints and services are ready.
- Verify application and schema versions.
- Inspect data, fixtures, and initial states.
- Verify secrets, certificates, and permissions.
- Run representative smoke tests.
- Confirm zero leftover partial data from interrupted runs.
- Broadcast readiness timestamp to teams.

### Compiling Catch-Up Test Lists

Include tests marked blocked and unexecuted; tests run with mocks or stubs needing real verification; tests failed due to the environment needing reruns; tests whose data suffered outage interference; and regression checks touching restored components.

Rerunning entire suites is unnecessary when impact boundaries are proven. However, if unaffected scope cannot be proved, widen catch-up coverage.

### Preserving History

Never delete original blocked or failed outcomes. Reports should show which runs suffered outages, which temporary fallbacks ran, and subsequent catch-up outcomes. This preserves complete auditability and avoids creating the illusion that everything passed on the first attempt.

## 19. Example: Payment Sandbox Unavailable

Suppose the team is testing checkout flow changes. The vendor sandbox returns 503 errors with no guaranteed ETA.

### What Can Continue

Teams can run unit tests for amount calculations and state transitions; use stubs for success, decline, and timeout responses; use service virtualization for duplicate or delayed webhooks; run contract tests against managed schemas; test UI against fake backends; and verify internal idempotency handling.

Record these results as passed within simulated or contract scope.

### What Must Wait

Teams still need the live sandbox to verify current endpoints and credentials, real payloads and response codes, webhook signatures, real vendor delivery ordering and behavior, live rate limits and retry rules, and transaction reconciliation with the vendor.

### Closing the Gap

Once the sandbox recovers, run safe smoke tests, verify contracts, execute an approved test transaction, inspect webhooks, and verify reconciliation. Update reports, link outcomes to application versions, and clear blocked test statuses with real evidence.

If real integration checks are mandatory release criteria, teams must never substitute stub results. Authorized owners must decide to wait, narrow release scope, or formally accept risk per process.

## 20. Example: Shared Staging Environment and Database Failure

Suppose staging becomes unreachable due to database overload. Multiple teams are running E2E tests and some left mid-flight data behind.

An appropriate response:

1. Coordinator announces staging degradation and pauses write-heavy E2E suites.
2. Environment owner inspects the database, load, connections, and recent migrations.
3. Teams continue unit tests, static checks, and local component tests.
4. Teams needing integration verification may spin up compatible ephemeral databases if objectives permit.
5. Preserve logs and identifiers of interrupted sessions.
6. After database recovery, inspect migrations, data, and incomplete transaction states.
7. Run smoke tests and confirm staging readiness.
8. Execute catch-up runs for critical E2E flows and update results.

Never restart databases or wipe data unilaterally without coordinating with the environment owner. Doing so destroys evidence and impacts other teams.

## 21. Tracking Contingency Plan Effectiveness

Metrics show whether plans genuinely reduce downtime and preserve quality.

Track:

- Frequency of environment or service unavailability.
- Time from detection to fallback activation.
- Time to restore standard environments.
- Percentage of tests able to continue via substitutes.
- Blocked test counts and backlog duration.
- Substitute test counts awaiting catch-up.
- On-time catch-up completion rate.
- Fallback failure or unusability counts.
- Bugs caused by backup environment version or data drift.
- Effort lost waiting, reconfiguring, or recovering.

Never optimize continuation rates by mocking everything. Good plans cut wait time while keeping missing evidence explicit.

### Post-Incident Review

After major outages, examine root causes, whether detection signals fired early enough, whether chosen fallbacks fit, whether any tests got mislabeled, whether data or evidence was lost, whether catch-up finished, whether environments, contracts, or service virtualization need upgrades, and who owns preventive actions and deadlines.

Focus on improving systems and workflows rather than blaming individuals handling unexpected outages.

## 22. Dependency Inventory and Contingency Plan Template

~~~text
DEPENDENCY NAME:
TYPE:
OWNING TEAM:
CONTACT:
PURPOSE IN TESTING:
AFFECTED FLOWS / SUITES:

CRITICALITY LEVEL:
UNAVAILABILITY SIGNALS:
ACTIVATION THRESHOLD:
TIMEOUT / RETRY:

CONTINGENCY OPTIONS:
- Backup environment:
- Local / container:
- Mock / stub / fake:
- Service virtualization:
- Independent tests able to continue:

EVIDENCE LIMITATIONS:
TESTS THAT MUST WAIT:
TESTS ABLE TO CONTINUE:
RELEASE BLOCKING CONDITIONS:

FALLBACK VERIFICATION METHOD:
RECOVERY PROCEDURE:
CATCH-UP TESTS NEEDED:
EXCEPTION APPROVER:
LAST DRILL DATE:
NEXT REVIEW DATE:
~~~

## 23. Activation and Recovery Runbook Template

~~~text
INCIDENT:
DETECTION TIME:
ENVIRONMENT / SERVICE:
COORDINATOR:
RECOVERY TEAM:

1. CONFIRMATION
- Health checks:
- Logs / errors:
- Impact scope:
- Known cause:

2. DECISION
- Status: Degraded / Unavailable
- Chosen fallback:
- Rationale:
- Approver:
- Activation time:

3. TESTING
- Continuing suites:
- Blocked suites:
- Substitute suites:
- Evidence limitations:
- Result labels:

4. RECOVERY
- Healthy environment criteria:
- Versions / schemas / data:
- Smoke tests:
- Verifier:
- Reopen time:

5. CATCH-UP
- Tests to run:
- Priority order:
- Outcomes:
- Remaining gaps:

6. CLOSURE
- Root cause:
- Impact:
- Lessons learned:
- Preventive actions:
- Owner:
- Deadline:
~~~

## 24. Common Mistakes

- **Not planning ahead:** scrambling to find endpoints, accounts, and support contacts only after outages hit.
- **Using mocks to replace all testing:** pipelines look green while real integration remains unverified.
- **Marking blocked tests as passed:** falsifies evidence and skews release decisions.
- **Switching environments without checking versions:** differing schemas, settings, or data render outcomes untrustworthy.
- **Infinite retries:** bloats pipelines and piles load onto failing services.
- **Using unapproved alternate endpoints:** risks data leaks, security breaches, or contract mismatches.
- **Disabling auth or TLS checks:** masks config errors and voids validation criteria.
- **Failing to tag substitute-backed tests:** readers remain unaware of evidence limits.
- **Skipping catch-up runs:** test gaps linger all the way into release.
- **Uncoordinated environment resets:** destroys data and disrupts neighboring teams.
- **Never drilling backup environments:** discovering fallbacks are broken only when urgently needed.
- **Lacking exception decision-makers:** leaving testers to shoulder business risk decisions beyond their authority.

## Conclusion

Contingency plans for unavailable environments and external services must specify critical dependencies, activation signals, fallback choices, evidence limitations, accountable owners, and recovery workflows. Teams can continue independent tests or leverage mocks, stubs, fakes, and service virtualization where suitable, provided simulated outcomes remain strictly separated from real-dependency evidence.

Once standard environments recover, verify versions, schemas, data, and configuration, execute smoke tests, and run catch-up suites for blocked or substitute-tested cases. Rehearsed plans with clear ownership minimize disruption while keeping quality decisions grounded in honest evidence.
