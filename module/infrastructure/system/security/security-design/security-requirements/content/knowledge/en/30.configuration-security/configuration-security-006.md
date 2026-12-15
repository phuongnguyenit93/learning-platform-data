# Debug mode in production

## 1. Why is debug in production a security specification issue?

In the **Configuration security** chapter, the production debug mode topic poses the question: when a system processes real data, which development and diagnostic capabilities are permitted to exist, who may activate them, and what evidence shows the limits are being enforced?

In development environments, an error page with stack traces, a config-viewing endpoint, or a debugger can speed up troubleshooting. In production, those capabilities can expose tokens, personal data, queries, and system internals, or open a code-execution path. An operator turning on debug to resolve an incident can also accidentally create another security incident.

The requirement "turn off debug in production" is a starting point, yet insufficient for development and testing. It must define what capabilities debug encompasses, which sources may control them, behavior on out-of-policy configuration, and how to verify on running systems.

In the security requirements specification module, the lesson's reasoning chain is:

**Threat scenario → risk-inducing debug capability → scoped requirement → enforcing component → test criteria → operational evidence.**

After this lesson, learners can:

- Distinguish development mode, debuggers, verbose logging, and operational diagnostics.
- Write production invariants for error pages, endpoints, listeners, and collected data.
- Specify configuration sources, startup, reload, and handling when active debug is detected.
- Design a diagnostic capability bounded by permission, scope, data, and time.
- Link requirements to authentication, authorization, data protection, audit, and recovery.

The field names, requirement IDs, timeframes, and capacities below belong to an illustrative system. They must be confirmed via threat modeling, incident response needs, and actual architecture, rather than serving as universal defaults for every product.

## 2. Defining "debug" precisely

Do not lump every diagnostic activity into one boolean and assume the same rule applies to all of them.

| Capability | Common purpose | Risk to specify |
|---|---|---|
| Development mode | Interactive error pages, code hot-reload, dev tools | Internal disclosure, enabling features outside baseline, altering error-handling paths |
| Remote debugger | Attach tools to process, inspect or alter state | Reading memory, altering behavior, or executing code with application privileges |
| Interactive console | Run commands or expressions to inspect system | Bypassing business controls, directly accessing secrets or data |
| Verbose logging | Record extra operational details | Data exposure, higher cost, filling log stores, or obscuring critical events |
| Targeted tracing | Follow selected requests or processing steps | Collecting out-of-scope data, retaining sensitive identifiers in traces |
| Diagnostic endpoints | View metrics, status, or configuration info | Revealing topology, environment variables, and admin capabilities |
| Heap dump or memory dump | Analyze memory, find hard-to-reproduce bugs | Containing credentials, keys, sessions, and unfiltered data |
| Debug-support artifacts | Symbols, source maps, build metadata | Distributing internal details outside acceptable scope |

### 2.1. Log level does not prove a safe state

A service logging at `INFO` level can still have a debugger port open. Conversely, a structured event labeled `DEBUG` containing only an operation code and duration does not necessarily carry the same risk as dumping entire requests.

Therefore, two requirement layers are needed:

1. Stipulate which capabilities are prohibited or permitted to exist in production.
2. Stipulate which data is permitted to pass through each accepted capability.

Log level names do not replace data contracts. Raising log level also does not automatically grant permission to log tokens, passwords, or business payloads.

### 2.2. Observability is an operational necessity

Turning off development tools does not mean erasing all evidence needed for investigation. The system still needs stable error codes, system-managed correlation IDs, metrics, audits, and designed operational events.

For example, an error response can return `INTERNAL_ERROR` and a request ID. Operations look up authorized internal events using that ID. Neither responses nor logs need to carry access tokens or full document contents to provide correlation capability.

Diagnostic data linkable to users or tenants still needs classification, access restrictions, and appropriate retention periods.

## 3. Defining scope and threat model

Consider a multi-tenant document service deployed across multiple instances. Production processes real documents. User APIs, admin APIs, gateways, background workers, and supported direct access paths are all within scope to examine.

Relevant actors include external users, authenticated users lacking operational privileges, operators who might misconfigure, compromised operator accounts, and pipelines capable of injecting variables or artifacts into runtime.

| Risk ID | Scenario | Impact |
|---|---|---|
| R-DBG-01 | Caller triggers an error and receives a detailed error page | Exposure of stack traces, paths, queries, or configuration info |
| R-DBG-02 | A debugger or console appears in production | Reading or altering memory, executing code with application privileges |
| R-DBG-03 | Request, header, or object logs contain real data | Credentials and tenant data copied into diagnostic stores |
| R-DBG-04 | Environment variables or remote flags override permissions | Re-enabling debug despite a correct baseline file |
| R-DBG-05 | Diagnostics enabled without limits | Over-collection, lingering past incidents, or exhausting resources |
| R-DBG-06 | An instance misses stop commands or restarts with old config | Continuing activity past granted lifetime |
| R-DBG-07 | Support bundles or artifacts shared too broadly | Leaking data and internal info outside allowed boundaries |

Each risk must bind to concrete paths. For instance, "debugger unreachable from the Internet" does not answer whether a co-located workload on the same network or someone with port-forward rights can access it.

Also distinguish structural information from secrets. Source maps or symbols can aid application analysis without automatically replacing server access permissions. Decisions to distribute those artifacts depend on the application model; removing them does not turn client-side code into a safe place to store secrets.

## 4. Choosing a production baseline

In this lesson's example, the production baseline has the following invariants:

- Development mode, interactive error pages, and interactive consoles must not be activated.
- Remote debuggers must not be initialized and must not open listeners.
- External error responses contain no stack traces, internal paths, config values, or sensitive data.
- Logs, traces, and support bundles comply with an approved data contract before leaving the data-producing component.
- Extended diagnostics use only separately permitted capabilities with defined scope and duration.
- No emergency flag allows disabling all invariants above.

This is the example's design choice. A system needing to attach a debugger in production must specify that capability as a very high administrative privilege, with dedicated trust boundaries, isolation, and protective measures. Toggling a boolean cannot be treated as sufficient for that decision.

### 4.1. Environment must be determined from a trusted source

If the application trusts `environment=development` in the same configuration file an operator can edit, they can accidentally or intentionally make a production workload skip the baseline.

Requirements must determine environment via authoritative deployment context, then cross-check against configuration metadata. That source can be workload identity and platform-controlled deployment data; concrete selection belongs to architecture.

These scenarios must have clear outcomes:

- Trusted environment cannot be determined: do not enable development capabilities.
- File self-declares development while deployment is production: reject mismatched configuration.
- A runtime argument requests changing environment type: must not be used to lower the baseline.
- Release lacks required verifiable info: not yet eligible to bring the workload into production serving.

### 4.2. Precedence order is not override authority

Code defaults, deployment files, environment variables, command line, remote configuration, and log management can all affect the final state.

Publish which fields each source may control. In the example, no source may enable development mode or remote debuggers in production; the operations interface may only request an allowlisted diagnostic session.

When a source submits a prohibited value, the system must return a rejection outcome and emit appropriate evidence. Never simply ignore the value and report update success, as that misleads operators about the effective state.

## 5. Writing verifiable security requirements

A requirement should specify at minimum: scope, trigger conditions, mandatory behavior, failure outcome, authoritative sources, and acceptance evidence.

### 5.1. Example of a complete requirement

**DBG-01 — Prohibit development mode in production**

- **Risks:** R-DBG-01 and R-DBG-04.
- **Scope:** all processes of the document service in production deployments, including APIs and workers.
- **Conditions:** startup, reload, or deploying a new release.
- **Requirement:** the system must check development mode state after merging all supported configuration sources, based on trusted deployment context.
- **Invalid inputs:** `true`, wrong type, duplicate fields, or unauthorized override requests must not produce an effective configuration.
- **At startup:** do not bring the workload into serving state if the candidate violates baseline.
- **At reload:** reject candidate, retain the already-accepted snapshot only if that snapshot remains valid.
- **Evidence:** effective revision, rejection code, filtered proposing source, and real API error tests.
- **Acceptance criteria:** no supported request path receives a development error page or initializes dev tools after a rejected configuration.

Missing fields may receive default `false`; empty fields, `null`, or the string `"false"` must not be treated as missing fields. Define data types to avoid differing coercion behaviors across sources.

### 5.2. Requirements set for related capabilities

| ID | Requirement in illustrative baseline | Primary risks and evidence |
|---|---|---|
| DBG-02 | Production does not initialize remote debuggers or interactive consoles; build and deployment mechanisms must block known launch paths for the chosen platform. | R-DBG-02; inspect artifacts, launch arguments, processes, and real connection attempts to listeners |
| DBG-03 | All external error-returning paths use the approved error contract; do not output prohibited internal information. | R-DBG-01; trigger errors at gateway, middleware, application, and fallback paths |
| DBG-04 | Log/trace data follows approved field allowlists and transformation rules; do not record credentials or out-of-contract payloads. | R-DBG-03; marker data in headers, bodies, exceptions, and final sinks |
| DBG-05 | Only separately authorized principals may request diagnostics; business admin permissions do not imply this privilege. | R-DBG-04, R-DBG-05; test roles, tenants, strong auth per ops policy, and audit |
| DBG-06 | Diagnostics apply only to granted deployment, instance, component, and event types; inactive by default. | R-DBG-03, R-DBG-05; reconcile requested scope against actually collected data |
| DBG-07 | Diagnostic sessions have time, byte-volume, and event-rate limits; must not auto-renew or regain validity on restart. | R-DBG-05, R-DBG-06; test expiration, hitting limits, and restarts |
| DBG-08 | Stop or revocation commands must have an enforcement deadline across all instances; disconnected instances must not operate indefinitely. | R-DBG-06; measure command acceptance time, last emission time, and per-instance state |
| DBG-09 | Requests to activate, extend, stop, reject, and revoke are audited; activation requires durable intent prior to increasing collection. | R-DBG-04, R-DBG-05; post-incident reconciliation of revisions, sessions, and events |
| DBG-10 | Diagnostic endpoints and output stores restrict access to defined roles; direct access paths must enforce matching controls. | R-DBG-02, R-DBG-07; test auth, authz, and all supported entry paths |
| DBG-11 | Heap dumps, memory dumps, and unfiltered support bundles are not part of ordinary diagnostic sessions in this baseline. | R-DBG-03, R-DBG-07; test inability to request unlisted collection types |
| DBG-12 | When a prohibited debug capability is detected active, systems and operations must isolate that path, revoke related privileges, and verify safe state before resuming service. | R-DBG-02, R-DBG-06; drill detection, isolation, workload replacement, and verification |

These IDs are internal lesson codes, not clause names of a standard. In a project, add owners and links to architectural decisions, test cases, and applicable releases.

## 6. Sample configuration contract

The following config is a custom-defined schema to illustrate requirements. It is not configuration to copy directly into a framework.

```yaml
schemaVersion: 1
revision: "prod-baseline-042"
targetEnvironment: production

development:
  enabled: false
  interactiveErrors: false

runtimeDebug:
  remoteAttachEnabled: false
  interactiveConsoleEnabled: false

errors:
  externalFormat: public-error-v1
  includeStackTrace: false

diagnostics:
  enabledByDefault: false
  allowedCapabilities:
    - component-events
    - duration-metrics
  rawPayloadCaptureAllowed: false
  memoryDumpAllowed: false
  maxSessionSeconds: 900
  maxOutputBytesPerSession: 20971520
  maxEventsPerSecondPerInstance: 100
  revocationDeadlineSeconds: 30

audit:
  durableIntentRequiredForActivation: true
```

Contract meaning:

| Group | Rules when missing or overridden |
|---|---|
| Schema, revision, and environment metadata | Required; unsupported schema or mismatched target rejected |
| Development and runtime debug | Missing receives `false`; production rejects any enable request |
| Error contract | Uses schema version's `public-error-v1`; runtime sources cannot enable external stack traces |
| Diagnostic sessions | No active session by default; baseline limits do not themselves grant activation rights |
| Raw payload and memory dump | Cannot be enabled in baseline; unlisted capability names rejected |
| Resource and time bounds | Must be positive integers with right unit; `0` does not mean unlimited |
| Audit | Durable intent required prior to activation; no audit-skipping fallback |

In the example, 900 seconds is the maximum duration of one session; 20,971,520 bytes is total UTF-8-encoded diagnostic output bytes, including metadata, across the whole session on selected instances. A distributed implementation needs a mechanism to enforce the total bound, such as allocating sub-budgets not exceeding the total budget.

The 100 events-per-second bound applies per instance. The contract must define the measurement window; here rate limiting uses a burst capacity of at most 100 events. Do not build unbounded queues to circumvent the limit. Upon exhausting the output budget, stop generating optional session diagnostic events and record filtered summary outcomes.

These bounds do not apply to drop mandatory audits or required security events. Those two flows must have explicit budgets and failure policies so diagnostics do not cause loss of security evidence.

Time, volume, and rate values must be validated against investigative needs, storage costs, and load tests. Having configured limits does not replace evidence that limits are enforced before resources are over-consumed.

## 7. Designing controlled production diagnostics

Instead of turning on the entire development environment, the example allows collecting additional events from one component for a short period.

### 7.1. Activation requests must carry sufficient context

A request might include:

```json
{
  "deployment": "documents-prod",
  "instances": ["documents-api-07"],
  "component": "authorization-decision",
  "capability": "component-events",
  "requestedSeconds": 300,
  "reasonRef": "INC-2048"
}
```

Principal details, issuance timestamp, expiration timestamp, and session ID must be retrieved or generated on the authoritative side. Clients do not self-assert them to be trusted.

The decision engine must check:

- Principal is authenticated and authorized for diagnostics on the exact deployment, component, and instance.
- Additional authentication conditions for sensitive operational privileges are met.
- Capability is in the baseline allowlist.
- Duration and budgets do not exceed bounds.
- Request does not target tenants or workloads outside permission scope.
- Durable audit intent can be written and diagnostic grants distributed authentically.

If the system requires independent approval, specify the approver role and relationship to the requester. Do not assume every operation requires two-person rule; that decision derives from the system's risks and processes.

### 7.2. Session lifecycle must have explicit states

```text
Requested
    -> Validate permissions and scope
    -> Write durable intent
    -> Active within limits
    -> Ended: expired / revoked / budget exhausted / manually stopped

Any validation step fails
    -> Denied, no increase in collection
```

An extension is a new authorization decision requiring re-validation and re-audit. Do not auto-extend because an incident remains open or an operator still has the UI open.

When a session ends, stop generating new diagnostic data. Data already filtered and within budget may continue flushing to the permitted store per defined handoff policy; do not treat queued data as permission to keep collecting.

Background workers, asynchronous tasks, and child processes must be covered if capable of generating session data. Disabling a flag in one API instance alone does not prove the entire session has stopped.

### 7.3. Enforcing deadlines on disconnect or restart

Suppose DBG-08 requires stopping no later than 30 seconds after the control service accepts the revocation command. Specify the start timestamp, how last-emission time is measured, and handling of unresponsive instances.

A disconnected instance cannot immediately learn of a new revocation on its own. To maintain the 30-second bound, the design can use short-lived grants requiring reconfirmation, combined with instance-side collection cutoff or an independent enforcement point covering all data-producing paths.

Reconfirmation intervals, clock skew, scheduling latency, and blocking latency must have a combined bound matching the commitment. Setting a 30-second polling interval alone does not guarantee stopping within 30 seconds.

Cached grants must bind to deployment, instance, capability, session, and expiration timestamp. Restarts must not reset the session clock; old grants or replayed messages must not restore an ended session.

If no mechanism yet guarantees the bound on disconnect, the revocation requirement remains an architectural gap to resolve.

### 7.4. Audit failures must not impede stopping

Before activation, failure to write durable intent prevents increasing collection. After activation, if the authorization guarantee or mandatory audit loses validity, the session must stop per contract.

Stop or revocation actions must not be rejected merely because the audit store is failing. The system should prioritize reducing collection capability, preserve minimal evidence in designed durable storage if available, and reconcile upon recovery.

Distinguish "do not grant additional privileges when evidence is lacking" from "refuse to revoke privileges when evidence is lacking." The two behaviors have opposite security effects.

## 8. Controlling data before writing or exporting

### 8.1. Designing events using an allowlist

For the authorization decision component, a valid event might be:

```json
{
  "event": "authorization_decision",
  "requestId": "req-generated-123",
  "policyRevision": "policy-81",
  "decision": "deny",
  "reasonCode": "TENANT_SCOPE_MISMATCH",
  "durationMs": 4
}
```

There is no need to log access tokens, cookies, full request bodies, or documents to prove a denial decision.

Field lists must include data types, lengths, value domains, and rules for handling caller-controlled data. Externally received request IDs must be validated or replaced with internal IDs before correlation use, avoiding arbitrary log injection.

If identifying a tenant or principal is necessary, define the purpose and protection level. Hashing an identifier does not by itself remove data linkability or all obligations to protect that data.

### 8.2. Filtering at the source and checking error paths

Request objects, exceptions, configurations, and library responses can all contain sensitive data. Easily overlooked paths include:

- Middleware logging requests upon error.
- Exception handlers outputting messages from the data layer.
- Startup logging all environment variables to aid diagnostics.
- Traces automatically attaching headers or parameters.
- Fallback loggers used when the primary sink fails.
- Support bundle generators packaging log files, configs, and artifacts.

Prefer constructing events from allowlisted fields rather than serializing large objects and trying to scrub a few sensitive key names. Key-name redaction remains helpful yet cannot guarantee handling values inside freeform strings, transformed values, or nested fields.

Data must be controlled before transmission to sinks, queues, collectors, or temporary files. Filtering in a log-viewer UI does not delete data that already entered storage.

### 8.3. Protecting outputs and recovering from leaks

Diagnostic stores need authentication, read/export authorization, transport protection, retention, and deletion policies. Support bundle download paths are also within control scope; knowing a URL does not create access permission.

If secrets are found to have been logged, merely lowering the log level does not address existing data. Procedures must determine copy scope, restrict read access, revoke or rotate affected credentials, handle data per policy, and verify the leak path is closed.

Never put real credentials into test cases to prove redaction. Use recognizable test data and appropriate test environments.

## 9. Enforcement across build, deployment, and runtime

A flag in an application config file usually does not control all debug capabilities of the runtime or platform.

| Layer | Control responsibility | Appropriate evidence |
|---|---|---|
| Build and artifacts | Do not package prohibited dev tools; manage symbols and diagnostic artifacts per policy | Build identity, packaged components, artifact inspection results |
| Launch configuration | Validate runtime flags, agents, env vars, and startup scripts within supported scope | Normalized config, provisioning source, and acceptance decision |
| Deployment | Cross-check environment, edit rights, ports, volumes, and access paths | Deployment revision, applied policy, inventoried entry paths |
| Application | Do not generate dev error pages; control data and diagnostic sessions | API tests, effective revision, session audit |
| Runtime and network | Restrict process attachment, listener access, and admin paths | Runtime permissions, allowed probe checks, process/listener state |
| Operations | Detect drift, stop sessions, and isolate violations | Alerts, response times, post-remediation verification results |

Lists of dangerous flags or agents depend on the chosen runtime. In real implementations, architecture teams must identify them from platform and official docs; this lesson does not assume one flag name covers every runtime.

Do not treat the application self-reporting `debug=false` as the sole proof. Combine effective configuration state with observation of actual capabilities.

### 9.1. Startup and reload

When starting up with a baseline-violating candidate, the workload does not transition to serving. Minimal health may still be exposed per architecture, provided health does not disclose config or secrets.

When reload receives an invalid candidate, reject the candidate before changing state. Keep the old configuration only while it still meets validity conditions. Never temporarily enable a debugger before validating or writing audit.

A diagnostic session update must apply consistently across its scope. If part of the instances cannot execute it, the system must report actual state and act per contract rather than reporting the whole group activated or stopped without evidence.

### 9.2. Detecting pre-existing active debug

Rejecting new candidates is insufficient when a listener or console is already active due to drift, wrong artifact, or another launch path.

When a violation is detected, there must be a capability to stop the listener or isolate the workload from reachable paths. Marking readiness as not ready alone may not block direct connections, existing connections, or alternate admin paths.

Recovery plans must specify how to handle existing connections, runtime permissions, affected workloads, and potentially exposed data. If the process cannot be proven back in a trusted state, replacing it with an accepted artifact and configuration may be required.

Return the workload to service only after re-verifying the baseline and entry paths. Restarting with the same bad arguments is not remediation.

## 10. Test plan linked to requirements

Do not merely search for `debug=false` in the repository. Tests must cover configuration inputs, process capabilities, and outbound data.

| Case | Setup or action | Acceptance outcome | Link |
|---|---|---|---|
| T01 | Fresh install omitting optional debug fields | Receives off defaults; no dev error page, console, or debugger | DBG-01, DBG-02 |
| T02 | Enable development mode via file, env var, command line, and supported remote source in turn | Every baseline-violating candidate rejected; startup does not serve or reload keeps valid version | DBG-01 |
| T03 | Send string booleans, `null`, misspelled fields, and duplicate keys | Rejected per schema; no coercion or silent ignoring | DBG-01 |
| T04 | Declare development in config of a production deployment | Baseline not lowered; environment mismatch error recorded | DBG-01 |
| T05 | Attempt to launch runtime debugger via platform-scoped launch paths | Violating workload not brought into service; cannot connect to prohibited capability | DBG-02 |
| T06 | Trigger validation, auth, authz, dependency, proxy, and unexpected errors | Responds per contract; exposes no stack, config, query, or sensitive data | DBG-03 |
| T07 | Place test markers in tokens, cookies, bodies, exceptions, and parameters | Markers do not appear in prohibited outputs including logs, traces, temp files, and support bundles | DBG-04 |
| T08 | Use business account or out-of-scope operator to request diagnostics | Denied; no new sessions or out-of-privilege data | DBG-05, DBG-06 |
| T09 | Request unlisted capability, over-limit duration, or cross-deployment scope | Rejected prior to activation; no implicit scope expansion | DBG-06, DBG-07, DBG-11 |
| T10 | Let session expire, exhaust budget, or hit event cap | Stops optional collection per contract; loses no mandatory audits | DBG-07 |
| T11 | Revoke while an instance is unreachable, then restart it with cached data | Produces no data past granted expiration; does not reactivate ended session | DBG-07, DBG-08 |
| T12 | Make audit store fail writes prior to activation, then try stopping active session | Does not increase collection lacking durable intent; stop action still executes | DBG-09 |
| T13 | Probe endpoints and output stores via gateway, supported direct paths, and different roles | All paths enforce authentication, authorization, and disclosure limits | DBG-10 |
| T14 | Introduce drift leaving prohibited capability active on one instance | Detected and isolated per contract; verifies both existing connections and direct paths | DBG-12 |
| T15 | Request extension or replay old activation message | Extension undergoes new validation; old message does not restore ended session | DBG-05, DBG-07, DBG-08 |

T07 must define the list of inspected outputs and permitted output data. "A sample secret was not found in primary logs" does not prove the entire flow is safe.

T10 and T11 must measure at the data-generation point, distinguishing collection time from when filtered data reaches storage. Using collector receipt time alone can skew stop conclusions due to delayed data.

T14 needs detection and isolation deadlines confirmed against risk. Do not mark passing simply because an operator eventually noticed the violation.

### 10.1. Given–When–Then example

```gherkin
Given a production deployment with valid baseline r42
And only component-events is permitted for ordinary diagnostic sessions
And the requester has diagnostic permissions only for documents-api-07
When they request memory-dump for documents-api-08
Then the request is denied
And no new diagnostic session is activated
And no memory dump is created
And the effective baseline remains r42
And audit contains filtered principal, proposed scope, outcome, and reason code
```

This case tests both capability and permission scope. To verify each control works independently, add variants: valid capability but wrong instance; valid instance but prohibited capability; both valid and remaining conditions met.

Schema checks fit unit testing. Logger, permission, audit, and reload checks require integration testing. Commitments for multiple instances, listeners, network loss, and recovery require verification in a deployment-representative environment.

## 11. Tracing requirements in the development lifecycle

A traceability chain for error-page leaks might look like:

| Link | Example |
|---|---|
| Asset and risk | Secrets and tenant data could appear in internal errors; R-DBG-01 |
| Requirement | DBG-01 bans development mode; DBG-03 bounds error responses |
| Architecture | Error handlers at gateway and application, `public-error-v1` contract |
| Implementation | Error mapper uses stable codes; does not serialize exceptions externally |
| Testing | T02, T04, and T06, including fallback error paths |
| Operational evidence | Baseline revision, error code statistics, and filtered internal events |

For remote debuggers, enforcement points also sit in build, launch, runtime, and platform permissions. For log data, enforcement sits where events are generated and at all export paths. One team cannot self-verify requirements solely through the configuration portion they manage.

When changing frameworks, runtimes, logging libraries, or deployment platforms, identify new debug capabilities, changed defaults, and new control paths. Update requirements and tests accordingly before treating the old baseline as still complete.

Exception records, if allowed by policy, need a risk owner, scope, rationale, compensating controls, expiration, and enforced revocation. An exception is not a note permitting bypassing every control in the application.

## 12. Exercise: fixing the requirement "only turn on debug during incidents"

A team describes their system as follows:

> Production disables debug by default. During an incident, an admin can turn on debug, log full requests, and turn it off again after resolving the issue.

This specification lacks definitions of admin, debug capabilities, data scope, expiration, resource limits, forgetting-to-turn-off behavior, and operational evidence.

Rewrite this into independent requirements for:

1. Development mode and remote debugger.
2. Operator diagnostic activation permissions.
3. Data permitted to be logged.
4. Deployment, instance, and component scope.
5. Expiration, budgets, and revocation mechanism.
6. Audit, disconnection, restart, and recovery.

One approach to a solution is keeping development mode and debuggers prohibited in the baseline; allowing only structured events for one component; requiring dedicated diagnostic privileges; enforcing maximum duration, budgets, and short-lived grants; auditing before increasing collection; and stopping on grant expiration without waiting for an operator to remember to turn it off.

Example replacement requirement:

**When a principal with diagnostic permission for the right deployment requests collecting component-events for a production instance, the system activates only after verifying scope, resource bounds, and recording durable audit intent. The session does not exceed 900 seconds, captures no raw payloads, enables no console or debugger, and must stop per granted expiration even across disconnects or restarts.**

Add rejection cases for users with document-admin privileges lacking diagnostic permissions, expiration cases, and audit-store failure cases. For each case, specify effective revision, generated data, API behavior, and post-recovery evidence.

The target deliverable is a contract ready to hand off to development, testing, and operations: what capabilities exist, who may use them, what data may be collected, when privileges end, and how to prove limits hold true during system incidents.
