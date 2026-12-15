# Startup security check — Specifying startup security checks

## 1. Objective and scope

An application can start up successfully in technical terms yet remain unsafe to serve. A running process, open HTTP port, and established database connection do not prove authentication is enabled, credentials match the environment, or authorization config loaded completely.

Startup security checks are a set of checks deciding whether an instance meets mandatory security conditions before being allowed to perform business work. Results must govern actual behavior rather than merely logging warnings and continuing.

In the **Configuration security** chapter, this lesson translates information security goals and threat models into concrete, measurable, and verifiable startup requirements. Requirements must link with configuration, identity, authorization, data, logging, recovery, architecture, and test criteria in the development lifecycle.

After this lesson, learners can:

- Identify mandatory security conditions before opening a business capability.
- Distinguish configuration checks, validity checks, and deployment-environment evidence.
- Design blocking gates for APIs, workers, schedulers, and initialization tasks.
- Specify timeouts, retries, undetermined states, and recovery when checks fail.
- Build a traceability matrix across risks, requirements, and verification tests.

Numbers and property names in examples are learning assumptions. Projects must re-determine them based on risk, architecture, and real enforcement mechanisms.

## 2. Safe startup conditions differ from "app is running"

### 2.1. Four distinct questions

| Question | Example evidence | What cannot yet be concluded |
| --- | --- | --- |
| Is the process alive? | Event loop still running | Process is ready or safe to serve |
| Are technical components initialized? | HTTP server and connection pools created | Configuration matches environment or permissions are right |
| Is the instance eligible for work? | Readiness conditions passed | All security invariants are verified if readiness omits them |
| Are mandatory security conditions met? | Check results with scope, revision, and expiration | State will stay valid forever after startup |

Startup security checks are one input to readiness decisions. They do not replace overall readiness, deployment tests, or runtime security monitoring.

### 2.2. Do not equate "checked" with "blocked"

The logic below emits only a signal without enforcing the requirement:

```text
if authenticationConfigurationIsInvalid:
    logWarning("Invalid security configuration")
startBusinessProcessing()
```

A proper requirement must state behavior:

> **START-GATE-01:** An instance must not accept or execute business work within protected scope before all mandatory security checks complete with valid outcomes. Failed, timed-out, or undetermined checks must not open business gates.

Protected scope includes APIs, queue consumers, schedulers, batches, internal tools, and initialization tasks with business impact. Keeping readiness unready alone is insufficient if consumers still pull messages.

### 2.3. Startup checks have bounded validity time

Credentials can be revoked, configuration reloaded, and network rules altered after checks pass. Therefore:

- Startup checks govern serving eligibility at startup time.
- Per-request or per-operation controls must still exist.
- Dynamically loaded config must be validated before taking effect.
- Drift and credential monitoring must continue throughout the instance lifecycle.

Never use a "passed startup check" outcome to skip authentication or authorization in later processing steps.

## 3. Threat model and running scenario

Suppose a payment service has a REST API, a webhook worker, and a reconciliation job. The service loads config from multiple sources, fetches credentials from a secret manager, and connects to a database plus a payment provider.

Security invariants include:

- All sensitive actions must be authenticated and authorized.
- Webhooks must be verified before making state changes.
- Production instances never use sandbox credentials or vice versa.
- Credentials must have appropriate scope and never appear in logs.
- Management surfaces must follow approved policy.
- Auditable side effects must not execute when mandatory audit recording is unavailable.

| Threat or flaw | Impact | What to check or block |
| --- | --- | --- |
| Env var overrides authentication value | API or webhook runs with controls disabled | Effective configuration and actual enforcement points |
| Wrong profile or environment used | Real data flows to test systems | Identity, endpoint, and environment bindings |
| Missing key causes code to use weak default | Accepts invalid messages or skips verification | Complete required config, data types, and crypto policy |
| Policy fails to load so app skips authz | Unintended permissions granted | Undetermined states must block related capabilities |
| Consumer starts before checks finish | Business side effects occur during startup window | Gate all side-effect-producing paths |
| Startup log prints full configuration | Exposes secrets and internal data | Filtered log data contract |
| Internal checks treated as proving external network safety | Admin endpoint remains open via proxy | Deployment evidence and tests from proper vantage points |
| Synchronized retries during dependency outage | Overloads secret manager or identity service | Deadlines, backoff, jitter, and concurrency limits |

Misconfigurations can be accidental or adversarial. Designs must not rely on knowing the intent behind the bad state.

## 4. Specifying each check as a contract

Each check needs a description sufficient for development, testing, and operations teams to interpret outcomes identically.

| Attribute | Content to state |
| --- | --- |
| ID and goal | Which condition must hold, which risk is addressed |
| Scope | Which instances, environments, capabilities, or workloads |
| Evidence source | Effective config, identity metadata, policy, or deployment tests |
| Predicate | Exact pass or violation condition |
| Enforcement level | Block entire instance, block one capability, or alert only |
| Undetermined outcome | How missing data, timeouts, bad schemas, or untrusted sources are handled |
| Timeouts | Deadline, retries, and max evidence age |
| Check side effects | Whether it writes data, calls external ops, or needs special privileges |
| Response | Close gate, exit process, wait for recovery, or run restricted mode |
| Audit | Logged fields, alert recipients, and retention |
| Owner | Who fixes config, handles incidents, and approves exceptions |

Example requirement:

> **START-CFG-01:** Before enabling webhook processing in production, the instance must verify effective config requires signatures, key references belong to approved sources, and verification policy matches the integration contract. Missing fields, wrong types, or inability to determine effective config must keep webhook-processing capability blocked.

Acceptance criteria must intentionally supply missing fields, strings instead of booleans, wrong-environment key sources, and overriding environment variables. In each case, check both reported outcomes and absence of payment state changes.

A check reading only a template file is insufficient if the app uses overridden values from another source.

### 4.1. Check outcomes must have unambiguous meanings

Four logical states can be used:

- **PASS:** valid evidence exists and the predicate is satisfied.
- **FAIL:** evidence shows the predicate is violated.
- **UNKNOWN:** insufficient evidence, stale data, or unable to evaluate.
- **NOT_APPLICABLE:** check does not apply under a defined and approved scope.

For mandatory checks, UNKNOWN must never convert automatically to PASS. NOT_APPLICABLE is also not an arbitrary choice for instances to skip difficult controls.

A PASS outcome must bind to policy version, config revision, and environment context. When those inputs change, evaluate whether the result remains valid.

## 5. Security check groups to examine

### 5.1. Effective configuration and trusted sources

Check schema, data types, required fields, cross-field constraints, and configuration precedence. For example, production must not accept debug modes capable of bypassing controls or logging sensitive data.

> **START-CFG-02:** The instance must resolve effective configuration from permitted sources with matching revision and environment scope. Unrecognized values or invalid combinations must be handled per the defined blocking policy.

If using signed configuration, verify key source, signed content, environment, version, and freshness per contract. A valid signature does not itself prove it is the latest or safest config.

Locally cached configs may be used only when policy allows and provenance, compatibility, and expiration conditions hold. Never extend cache validity by resetting receipt timestamps upon reading from disk.

### 5.2. Workload identity, secrets, and credentials

Verify workloads obtain the right identity, receive credentials through approved paths, and use them for the right environment.

A successful authenticated connection proves the target accepted the credential without proving least privilege. Assessing least privilege requires evidence from policies or appropriate permission sources.

> **START-ID-01:** An instance must not open credential-requiring capabilities if credential source, environment, and validity status cannot be determined per policy. Never fall back to default credentials, embedded credentials, or unauthenticated modes.

Never log secret values or tokens to prove checks ran. Record source types, outcomes, and appropriately redacted references.

Connectivity checks should not execute real financial ops or create customer data to test permissions. Use approved zero-side-effect operations, permission metadata, or suitable integration test evidence.

If a workload lacks permission to read effective policies, never grant broad admin privileges solely for startup check convenience. Authenticated and independently checked deployment evidence can be used; clearly document each source's limitations.

### 5.3. Authentication, authorization, and tenant isolation

Applications must confirm mandatory components initialized: token or signature verifiers, trusted key sources, authorization policies, and tenant mappings.

Checks are not merely "a security bean exists." Confirm execution paths actually use those components with no control-bypassing fallback branches.

Example requirement:

> **START-AUTHZ-01:** Business-processing capabilities may open only after mandatory authorization policies are loaded, version-checked, and bound to the right environment. Failing to load policy must never trigger an allow-all mode.

Testing unauthorized requests along real processing paths provides vital evidence in integration or deployment verification. Startup checks should not generate unauthorized actions in production to test whether they get denied.

### 5.4. TLS, trust, and connection destinations

Depending on architecture, check:

- Communication targets belong to the approved set.
- Client configs do not skip certificate or hostname verification.
- Trust stores and identities are used for their intended purpose.
- Keys and certificates satisfy required validity conditions.
- Algorithm policies match the baseline.
- Where TLS terminates and how remaining segments are protected.

Do not treat all self-signed TLS connections as invalid: internal systems may use managed private trust anchors. What must be proven is that trust chains and peer identities satisfy policy.

One successful handshake does not prove all endpoints or redirect paths are controlled. Those requirements still need enforcement in HTTP clients, networks, and matching tests.

### 5.5. Management surfaces and diagnostic capabilities

Verify effective config opens no endpoints, ports, or diagnostic modes outside the approved catalog. Capabilities able to expose environments, configurations, or memory require separate assessment.

However, an instance cannot inspect only its bind config and conclude the Internet cannot reach the management port. Services, ingresses, reverse proxies, and network policies belong to deployment evidence.

> **START-SCOPE-01:** Every check conclusion must state the exact scope of evidence. Conditions needing off-instance evidence must not be marked passed solely from local checks.

If a network condition is mandatory before serving, deployment workflows must supply corresponding verification steps and link results to exact instances or deployment revisions.

### 5.6. Logging, audit, and data protection

Check log filtering mechanisms and mandatory audit write capability. Do not depend on every advanced observability feature if that causes unacceptable availability loss.

Distinguish:

- Dashboards temporarily fail yet mandatory audits still persist durably.
- Unable to record mandatory evidence for sensitive transactions.
- Diagnostic logs risk containing secrets or customer data.

A degraded mode is valid only with bounds and evidence meeting remaining requirements. For example, writing audits to an approved durable buffer may fit within a defined deadline; skipping audits while still processing transactions is not automatically acceptable.

Startup also needs a minimal data-filtered error reporting path for diagnostics when full logging systems are not yet ready.

## 6. Designing startup ordering and gates

### 6.1. Default state must disallow processing

An illustrative state machine:

```mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> CHECKING: Load inputs and policy
    CHECKING --> READY: All mandatory conditions valid
    CHECKING --> RETRY_WAIT: Transient error with budget left
    RETRY_WAIT --> CHECKING: Start new attempt
    CHECKING --> BLOCKED: Violation or deadline reached
    RETRY_WAIT --> BLOCKED: Budget exhausted
    BLOCKED --> CHECKING: Fixed valid input and retry permitted
    READY --> BLOCKED: Mandatory condition no longer valid
```

The transition from READY to BLOCKED belongs to runtime safety-maintenance mechanisms. It requires dedicated design rather than appearing automatically from having startup checks.

Systems with multiple capabilities can maintain separate gates. For example, allow eligible lookup APIs while keeping refund workers missing credentials blocked. This mode is valid only if separation neither breaks a shared security condition nor creates a side path into blocked operations.

### 6.2. Execution paths must obey the gate uniformly

| Execution path | Requirement to verify |
| --- | --- |
| HTTP API | No business side effects prior to capability opening |
| Queue consumer | Do not begin processing side effects while blocked; message intake/retention policy clear |
| Scheduler and batch | Do not start running ahead of gate merely because threads spawned |
| Initialization tasks | Execute no business modifications before corresponding conditions pass |
| Internal tools or APIs | Do not become gate-bypass paths |
| Minimal health | Provide only permitted signals, producing no business side effects |
| Emergency admin | Dedicated auth, permissions, and scope; never implicitly open because instance is failing |

Readiness typically steers routing without necessarily blocking direct connections or internal tasks. Hence enforce gates at the application or appropriate execution layer alongside deployment controls.

If the platform starts the HTTP server prior to check callbacks, ensure gates start closed from the beginning with zero window for requests to slip through. Never infer safe ordering from names like "startup runner" or "application ready" without checking the real lifecycle.

High-privilege migration or data-prep ops need separate lifecycles and identities. Never grant full database privileges to the application merely so it can both migrate and run checks.

### 6.3. Binding decisions to the exact snapshot

Checking config A then opening gates for config B is a check-to-use mismatch.

> **START-ATOM-01:** Decisions to open capabilities must bind to the exact checked configuration snapshot, policy, and context. If inputs change prior to publishing state, stale results must not authorize new inputs.

Use immutable snapshots, revisions, and conditional state publication. Dynamically loaded configuration must undergo matching checks before replacing active versions.

External sources can still change later, such as revoked credentials. Snapshots do not eliminate per-interaction verification and lifecycle monitoring.

### 6.4. Orchestrator pseudocode

```text
startup():
    businessGates.closeAll()
    epoch = beginNewStartupEpoch()
    deadline = createGlobalDeadline()

    snapshot = loadAndValidateInputSnapshot(deadline)
    policy = loadTrustedPolicyFor(snapshot.scope, deadline)

    results = runBoundedChecks(
        snapshot,
        policy,
        deadline,
        cancellationToken = epoch.token
    )

    if requiredChecksPassAndEvidenceIsFresh(results):
        committed = publishValidatedStateIfInputsUnchanged(
            epoch,
            snapshot.revision,
            policy.revision,
            permittedCapabilities(results)
        )
        if committed:
            openOnlyPublishedCapabilities(epoch)
            publishSafeReadinessState()
            return

    businessGates.closeAll()
    publishFilteredFailureSummary(results)
    followBlockedOrExitPolicy()
```

This describes responsibilities, not built-in framework APIs. Checking and gate opening need matching synchronization; never implement them as scattered booleans unprotected against race conditions.

Results from a timed-out or canceled attempt must not arrive late and open gates. Tie callbacks to epochs or check-cycle IDs to reject stale outcomes.

Orchestrators also must not rely solely on an unattributed PASS field. Outcomes must belong to the exact check, version, snapshot, and required timeframe.

## 7. Timeouts, retries, and failure policies

### 7.1. Classifying failures to pick responses

| Outcome type | Example | Illustrative response |
| --- | --- | --- |
| Definite violation | Config permits disabling auth in production | Block capability and require config fix |
| Recoverable transient error | Secret provisioning service unresponsive | Bounded retry, gate stays closed |
| Undetermined | Unable to read policy or unrecognized schema | Do not mark passed; report accurate reason |
| Permitted warning | Dashboard system failing yet mandatory audit works | Run approved mode and emit alert |
| Valid not-applicable | Corresponding capability not deployed under approved profile | Document scope and rationale |

Classification must match real contracts. Never treat all HTTP errors as transient, and never retry indefinitely on bad configs or wrong credentials.

TLS errors must not be "resolved" by disabling certificate checks. Failure to load verification keys must not switch to accepting all signatures.

### 7.2. Time budgets must have an overall bound

Example for an illustrative service:

- Local checks share a total budget of 5 seconds.
- Remote-dependency check group shares a max budget of 45 seconds.
- Full workflow, including orchestration and state publication, does not exceed 60 seconds.
- Each remote check retries at most 2 times after the first attempt if error type allows and budget remains.
- Backoff and jitter sit inside the deadline, never added past the deadline.

Values must be tuned from testing. Setting timeouts too high prolongs rollouts; too low causes many instances to block on brief blips.

> **START-TIME-01:** Every check must have execution limits and obey the total deadline. Expiration keeps gates closed, emits diagnosable results, and prevents late callbacks from permitting processing.

Setting caller timeouts does not guarantee underlying work stops. Check client cancellation capability, retained resources, and concurrency. Checks should avoid causing side effects upfront so timeouts leave no ambiguous business transactions.

### 7.3. Avoiding restart loops that worsen incidents

When many instances fail together due to a shared dependency, continuous restarts add extra load to that dependency.

Specify:

- When processes exit vs. remain in a blocked observable state.
- Restart mechanism backoff and retry attempts.
- Concurrency caps for instances initializing or calling credential services simultaneously.
- Load shedding, alerting, and manual handling when thresholds are exceeded.
- Conditions allowing retries after configuration fixes.

Platform startup, liveness, and readiness probes must align with initialization deadlines. Never use liveness to restart an instance solely because an external dependency failed when restarts cannot fix it.

Extending probe windows must not turn into skipping startup security checks. Even while processes stay alive waiting, business capabilities stay blocked while mandatory conditions are unmet.

## 8. Logging, alerting, and evidence

### 8.1. Actionable failure reporting

A check outcome should record:

- Check ID and policy version.
- Environment, service, instance, and startup attempt.
- Configuration revision or appropriate reference.
- Outcome, error type, timestamp, and duration.
- Blocked capabilities.
- Remediation action or runbook reference.
- Evidence source and conclusion limits.

Filtered record example:

```json
{
  "event": "startup_security_check",
  "checkId": "START-CFG-01",
  "environment": "production",
  "result": "FAIL",
  "reasonCode": "REQUIRED_WEBHOOK_VERIFICATION_NOT_ENABLED",
  "blockedCapability": "webhook-processing",
  "configRevision": "release-config-42"
}
```

Never log raw tokens, connection strings with passwords, signing keys, secret contents, or full configs. Library exceptions can contain URLs, headers, or input values; filter error log paths as well.

Non-diagnostic health APIs or status pages should return minimal info only. Detailed check output belongs in appropriately authorized channels.

### 8.2. Distinguishing audits from metrics

Metrics help track instance startup failure rates, per-check-group durations, and blocked capability counts. Avoid full secret references, user IDs, or unbounded error texts as labels.

Audits must link startup attempt, policy, config, and gate-opening decisions. For emergency overrides or exceptions, identify actor, scope, rationale, and expiration.

If mandatory audits cannot be recorded, policy must specify whether an alternate durable store is permitted or blocking must continue. Never mark "evidence saved" merely because a log call was invoked.

### 8.3. Alerts must reach the right destination

Example project requirement:

> **START-OBS-01:** When a production instance is blocked due to a definite security violation, the system must alert on-call responders within the specified deadline with check ID and filtered metadata. Prolonged transient errors exceeding thresholds must also trigger alerts under a separate policy.

Deadlines, thresholds, and recipients must be filled in concretely in the specification. Instances sharing a root cause can be grouped to reduce noise while still showing blast radius.

If the application fails before full logging initializes, minimal error reporting and deployment monitoring must produce an alternate signal. Never let check results vanish with the process.

## 9. Recovery and exceptions

### 9.1. Fix root cause then re-verify

After fixing configuration or credentials, re-run relevant checks with fresh inputs and valid evidence. A stale PASS result must not be reused if dependencies or policies changed.

> **START-REC-01:** Capabilities may open post-recovery only when valid outcomes bind to current configuration. Clearing alerts, marking tickets done, or receiving update confirmations from the control plane does not open gates automatically.

If processes require restarts to apply configuration, runbooks must reflect that. Never conclude a fix succeeded from files on disk while processes hold stale caches.

### 9.2. Exceptions must not become disabling security

A check may receive an approved exception once risks and compensating measures are clear. Exceptions must bind to check ID, environment, scope, accountable owner, and expiration.

Mandatory invariants must not become optional merely because an incident is underway. If unmeetable yet, keep one capability blocked while serving isolated, evaluated capabilities.

Never provide a blanket flag like "skip all production checks." If emergency paths exist, bound actions, require matching strong auth, audit, and set clear end conditions.

Exception expiration must trigger policy re-evaluation. Never auto-renew and never promote running configurations into a new baseline without approval.

### 9.3. Rollback must consider data and credentials

Reverting to an older app version may be incompatible with new schemas, policies, or credentials. Do not use rollback as an automatic reflex.

Determine:

- Does the old version still satisfy the current baseline?
- Is already-written data compatible?
- Are old credentials still permitted or already revoked?
- How will queued tasks be kept or handled?
- Which side effects occurred before the instance blocked need reconciliation?

Old versions' startup checks must also be verified. Having run safely in the past does not prove safety in the current environment.

## 10. Requirement — risk — verification matrix

| ID | Primary risk | Enforcement point | Representative acceptance criteria |
| --- | --- | --- | --- |
| START-GATE-01 | Processing business work before safe | API, workers, schedulers, and init tasks | While checks are slow or failing, protected paths produce zero side effects |
| START-CFG-01 | Missing webhook verification | Config loader and capability gate | Missing fields, mistyped values, and dangerous overrides block processing |
| START-CFG-02 | Wrong environment or untrusted config | Snapshots and schema validator | Wrong scope, unaccepted revision, or stale config never used |
| START-ID-01 | Wrong credentials or weak fallbacks | Identity source and integration adapters | Missing or wrong-env credentials open no capabilities; logs hide secrets |
| START-AUTHZ-01 | Skipping authz on missing policy | Policy loader and enforcement layer | Unloadable policy never lets unauthorized requests succeed |
| START-SCOPE-01 | Conclusions exceeding evidence | Deployment workflow and test reports | Network conditions carry evidence from right locations; local self-checks cannot claim Internet is blocked |
| START-ATOM-01 | Check A yet run B | Snapshot publication and gates | Editing config before opening gates invalidates stale outcomes |
| START-TIME-01 | Startup hangs or late callbacks open gates | Orchestrator and dependency clients | Timeout keeps blocked; results from old attempts open no business capabilities |
| START-OBS-01 | Unnoticed failures or data leaks | Minimal logs, audits, and alerts | Alerts reach right recipients; test secret markers absent from logs |
| START-REC-01 | Reopening without effective fix | Runbooks and re-evaluation workflow | Update confirmation with unchanged runtime is not treated as recovered |

In implementation specifications, each row needs an owner, concrete deadline, priority, and evidence location. Groups such as TLS, management surfaces, and audit must be broken into separate requirements when applicable rather than left in generic descriptions.

## 11. Verification in the development lifecycle

### 11.1. Prior to deployment

From the threat model, identify invariants and capabilities needing protection. For each check, clarify which evidence sits inside the instance and which must come from pipelines or platforms.

Pre-deployment config review catches issues early without replacing effective config checks. Conversely, startup checks do not replace code security testing, dependency controls, or full infrastructure assessment.

Pipeline attestations or outcomes must bind to the exact artifact, configuration, and scope. A passing check on a prior release does not carry over automatically to a new release.

### 11.2. Meaningful test scenarios

1. Delay checks and send requests the instant the listening port opens.
2. Let consumers or schedulers initialize prior to check completion.
3. Use an env var to override a security property that was right in the file.
4. Supply policies with wrong version, wrong environment, or unreadable content.
5. Supply sandbox credentials in production configuration.
6. Simulate timeouts, exhausted retry budgets, and late-arriving responses.
7. Swap snapshots between checking and opening gates.
8. Restart multiple instances while the credential service is down.
9. Have control plane report update complete while delaying process reload.
10. Test a lost observation source or expired evidence.
11. Use identifiable test secrets to confirm logs and alerts are redacted.
12. Attempt recovery and verify only eligible capabilities open.

Tests producing side effects or altering permissions must run in properly isolated environments. Never create real transactions or leak real secrets to prove blocking mechanisms.

Testing one validator function verifies only local logic. To prove zero early-processing windows exist, run integration tests across the real lifecycle of the app, listeners, consumers, and schedulers.

### 11.3. During change and operations

Re-evaluate design when adding config sources, changing initialization order, swapping frameworks, adding consumers, changing secret managers, or changing network models. Such changes can leave gates no longer preceding every side-effect path.

Monitor startup times and failure frequencies to tune capacity, without weakening mandatory checks merely to hit rollout targets. If a check creates excessive coupling, revisit evidence architecture or split capabilities per business need.

Continuous post-startup controls must detect configuration drift, expired credentials, and lost mandatory conditions. Startup checks provide a verified starting point; maintaining a safe state requires runtime controls.

## 12. Practice exercise

A customer-data export service has an API creating requests, a worker writing files to storage, and a scheduler deleting expired files. At startup, the service fetches tenant policies, storage credentials, and encryption keys from different sources.

Build a specification containing:

1. List of security invariants and capabilities that must stay blocked until conditions are met.
2. Startup ordering diagram for the API, worker, scheduler, and minimal health channel.
3. Six checks with IDs, evidence sources, predicates, and UNKNOWN handling.
4. Timeout, retry, and response policies when shared dependencies fail.
5. Rules binding outcomes to config snapshots and startup attempts.
6. Traceability matrix to risks, components, and test evidence.
7. Recovery runbook when the control plane updated yet processes hold old configuration.
8. Two tests proving zero business side effects occur prior to gate opening.

The specification must explain why a live process is insufficient to accept work, why missing evidence never counts as passed, and what confirms all execution paths obey startup decisions. Answers with measurable behavior, enforcement points, and clear evidence turn startup security checks into security requirements usable in design, development, and operations.
