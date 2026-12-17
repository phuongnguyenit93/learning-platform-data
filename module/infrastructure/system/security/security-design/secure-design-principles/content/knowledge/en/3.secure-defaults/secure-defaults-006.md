# Do Not Enable Debug in Production

## 1. How a Developer Helper Setting Can Become an Attack Path

During API development, developers often turn on debug mode to inspect detailed errors, input variables, SQL queries, file paths, or program execution state. That helps pinpoint issues faster in a controlled development environment. However, if the same configuration reaches **production** (serving real users), information meant for developers may be returned to unintended users or expose extra attack surface.

For example, suppose a login API hits a database connection failure. In normal mode, the client might receive only:

```json
{
  "error": "INTERNAL_ERROR",
  "message": "Request could not be processed",
  "requestId": "req-7f2a"
}
```

If debug error pages are enabled, the response can include **stack traces**, table names, internal paths, configurations, or parts of the request payload. On some platforms, debug mode also activates an interactive debugger or diagnostic endpoints. When reachable from untrusted networks, these capabilities can significantly increase risk.

The design principle here is: **production starts with debug disabled; debugging helpers capable of leaking data or opening privileges must be off by default and never publicly accessible**. The system still needs observability to investigate incidents, but that capability must be purposely designed with appropriate permissions, data scope, and operational processes.

This lesson belongs to the **Secure defaults** chapter in module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. The topic applies **secure defaults**, **least privilege**, **defense in depth**, **fail secure**, **trust boundaries**, and **minimize attack surface** directly to production configuration and operations from the design phase onward.

### Learning Objectives

After this lesson, you can:

1. Distinguish framework debug mode, interactive debuggers, diagnostic endpoints, and logging levels.
2. Explain the risks of enabling debug in production, particularly for sensitive data and the attack surface.
3. Design secure defaults across environments and startup rejection when production configuration violates policy.
4. Organize observability, error tracking, and incident response without exposing public debuggers.
5. Propose checks across CI/CD, startup, and post-deployment to prove production exposes no debug interfaces.

## 2. "Debug" Is Not Just a Single `DEBUG=true` Variable

The word "debug" covers multiple distinct capabilities. During architecture reviews, identify each one rather than searching for a single config flag.

| Capability | Purpose | Risk If Left Open in Production |
| --- | --- | --- |
| **Framework debug mode** | Detailed error pages, auto-reload, dev helper tools | Leaks stack traces, config, paths, request details; sometimes enables dangerous features |
| **Interactive debugger** | Attach to process, pause at breakpoints, inspect variables, run diagnostic commands | Can read memory contents, alter state, or control the process if accessed without authorization |
| **Diagnostic endpoints** | View config, beans, metrics, threads, heap, environment, profiler | Exposes config, internal data, or triggers resource-heavy operations |
| **Detailed HTTP errors** | Helps developers identify root cause | Reveals schema, libraries, paths, or user-related data |
| **DEBUG/TRACE logging** | Records extensive execution details for tracing a path | Can capture tokens, cookies, payloads, personal info; increases storage cost and log volume |
| **Bundled dev tools** | Supports reload, console, mocks, inspector | Increases entry points, execution privileges, or unnecessary components |
| **Source maps or diagnostic artifacts** | Maps compiled code back to source for investigation | Can expose code structure and sometimes source code if published unintentionally |

Not every capability above carries the same severity or is forbidden in the same way. For instance, **safely designed INFO logs, metrics, and distributed tracing** are normal parts of production; conversely, interactive debugger ports or public debug consoles must be disabled or strictly isolated. Some source maps support error tracking via internal systems; the issue is **who can fetch the artifact and what it contains**, not merely whether source maps exist.

**Practical rule:** never assume setting `APP_DEBUG=false` finishes the job. Verify network ports, HTTP paths, error response formats, framework settings, process launch flags, and what gets written to observability stores.

## 3. Risk: What Can Happen When Debug Reaches Production?

### 3.1. Leaking Information That Aids Attackers

A verbose error page can expose package names, versions, system paths, SQL query structures, or internal variable names. These details help attackers understand system architecture and pick exploitation paths. Errors can also include input values, identifiers, or secrets if the application or framework embeds them in diagnostic output.

**Risk scenario:** an outsider submits input triggering an error; the app returns a debug page containing query details and config values, crossing the trust boundary from server to client.

### 3.2. Elevated Access into the Process

Interactive debuggers can allow inspecting memory state, evaluating expressions, or controlling program flow, depending on the language and tool. If a process-control port is exposed or weakly authenticated, the impact can exceed a stack trace leak.

**Risk scenario:** an inspector port meant only for developer workstations is accidentally mapped to a production network address; actors outside the admin domain reach the process diagnostics interface.

### 3.3. Data Leakage Through Logs and Monitoring

Verbose logging of entire requests/responses can push auth tokens, cookies, personal identifiers, financial data, or submission contents into log stores. Staff or systems permitted to read logs may not be authorized to view all business data.

**Risk scenario:** while investigating a login issue, a team logs all headers; `Authorization` headers and session cookies persist in a centralized log system with long retention.

### 3.4. Availability Impact

Excessive logging, heap dumps, continuous profiling, or pausing threads at breakpoints can increase latency and consume CPU, disk, and I/O. Heavy diagnostic endpoints can also be abused to generate load.

**Risk scenario:** logging every request payload at TRACE level fills log storage and slows the application under traffic spikes.

### 3.5. Divergence Between Test and Production Environments

Running a development server with auto-reload or dev tools can differ substantially from production app servers: process management, timeouts, resilience, and security mechanisms may not be equivalent.

**Risk scenario:** a team deploys using a dev launch command; debug settings and dev servers serve live traffic without intended operational controls.

### Risk → Principle → Control Guidance Table

| Risk | Related Principle | Design Control | Verification Evidence |
| --- | --- | --- | --- |
| Error pages leak internal details | Secure defaults, fail securely | Disable debug; return standardized public error responses | Test 4xx/5xx errors emit no stack traces or configs |
| Unauthorized access to debugger port | Minimize attack surface, least privilege | Do not run inspector/JDWP/debugger in production; open no diagnostic ports | Inspect process flags, listening sockets, and network configs |
| Logs contain tokens or personal data | Least privilege, defense in depth | Redact/mask sensitive data at source; limit log read rights and retention | Test logs with marked dummy data; review read permissions |
| Diagnostic endpoints expose config | Secure defaults, complete mediation | Expose only needed endpoints; require auth, authorization, and network segmentation | Probe from external clients and unprivileged accounts |
| Debug config slips into production | Fail securely, secure defaults | Validate config in CI/CD and at startup; reject policy-violating deploys | Test deploying with debug flag intentionally enabled |
| Heavy debug degrades availability | Defense in depth, minimize attack surface | Bound collection, sampling, quotas, and active duration | Load tests; monitor log volume/CPU/latency |

## 4. Trust Boundaries: Internal Data Must Not Leak Automatically

In production, at least three groups of people and systems carry distinct trust levels:

1. **Users / API clients:** may send requests and receive public responses, but must never see process internals, configs, logs, or others' data by default.
2. **Services and operational platforms:** require metrics, traces, status, and bounded diagnostics with controlled identities and permissions.
3. **Authorized operators:** may need access to logs or troubleshooting tools; access must be tied to need, duration, and accountability.

```mermaid
flowchart LR
    C["External user / client"] -->|"HTTP request"| A["Production API"]
    A -->|"Public error: error code + requestId"| C
    A -->|"Filtered logs / metrics / traces"| O[("Observability platform")]
    I["Authorized ops staff"] -->|"Authenticated & audited access"| O
    A -->|"Authorized operational calls"| S["Internal services"]
    X["Debuggers and dev consoles"] -.->|"Must not be exposed publicly"| A
```

The decision point in the diagram is the **relationship between where information originates and who may receive it**. A stack trace helps engineers, not end users. Logs may store investigative details within needed bounds, provided they pass filtering, permission policies, and retention limits; never copy raw requests unconditionally.

## 5. Configuring Production by Secure Defaults

### 5.1. Clearly Separate Environment Profiles

Distinguish environments using authoritative configuration sources managed by the deployment process. Never rely on developers remembering to flip a variable manually before release.

| Attribute | Local Development | Staging / Integration Testing | Production |
| --- | --- | --- | --- |
| Framework debug | May be enabled in isolated setup | Disabled by default; exceptions only in controlled test setups | **Disabled** |
| Interactive debugger | Only on permitted machines/clusters | Only when needed and isolated | **Disabled and unexposed** |
| Stack traces returned to client | Visible during development | No real data and not public | **Not returned** |
| Logs/traces | Detailed as needed | Filtered, bounded retention | Structured, secrets stripped, access-controlled, volume-bounded |
| Diagnostic endpoints | May open locally | Restricted access | Only truly needed items; auth, authorization, network isolation |
| Data | Synthetic or approved test data | Appropriate test data | Live data requiring protection |

An intent-describing configuration can look like:

```yaml
# Conceptual configuration model, not universal syntax for all frameworks.
environment: production
application:
  debug: false
  showDetailedErrors: false
diagnostics:
  interactiveDebugger: false
  publicDiagnosticEndpoints: false
logging:
  level: INFO
  redactSensitiveFields: true
```

These YAML keys take effect only if the app and infrastructure **actually read, validate, and enforce** them. Never assume writing `debug: false` in an arbitrary file automatically disables runtime debuggers.

### 5.2. Default Off and Validate Values Explicitly

A frequent bug when reading environment variables is treating any non-empty string as `true`. For instance, `"false"` is truthy in JavaScript. Parse strictly and reject invalid values.

```ts
// TypeScript example illustrating startup configuration validation.
type Profile = "development" | "staging" | "production";

function readProfile(raw: string | undefined): Profile {
  if (raw === "development" || raw === "staging" || raw === "production") {
    return raw;
  }
  throw new Error("DEPLOYMENT_PROFILE is invalid or missing");
}

function readBoolean(raw: string | undefined): boolean {
  if (raw === undefined || raw === "false") return false;
  if (raw === "true") return true;
  throw new Error("APP_DEBUG must be 'true' or 'false'");
}

const profile = readProfile(process.env.DEPLOYMENT_PROFILE);
const debugEnabled = readBoolean(process.env.APP_DEBUG);

if (profile !== "development" && debugEnabled) {
  throw new Error("APP_DEBUG is not allowed in staging/production");
}

export const securitySettings = Object.freeze({
  profile,
  debugEnabled
});
```

Three important points in this design:

- `APP_DEBUG` defaults to `false`; unrecognized strings never enable debug automatically.
- The deployment profile must be validly declared; missing config never silently defaults to development.
- When the profile prohibits debug yet the flag is enabled, **the app refuses to start** instead of silently continuing with a dangerous combination.

This remains **only one application-layer control**. The runtime might still be launched with standalone debugger flags, containers might publish unintended ports, and ingress might expose admin endpoints publicly. Production policy must therefore also be enforced in deploy manifests, process arguments, network infrastructure, and post-deployment checks.

### 5.3. Never Let Clients Control Debug

Parameters such as `?debug=true`, header `X-Debug: 1`, or browser cookies must never automatically unlock stack traces, SQL queries, or configurations in production. Client-supplied data crosses the trust boundary; such a "shortcut" turns diagnostics into an unguarded API.

If an internal diagnostic capability is genuinely required, design it separately: verified identity, specific permissions, narrow scope, network isolation, time limits, and action logs. Never substitute a public parameter for authorization.

## 6. Platform-Specific Controls

### 6.1. Django (Python)

In Django, configure `DEBUG = False` in production, set valid allowed hosts, protect secret keys, and establish proper error reporting.

```python
# settings/production.py — abbreviated, illustrative.
import os

DEBUG = False
ALLOWED_HOSTS = ["learning.example.com"]
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
```

Never place `SECRET_KEY` in source code or public config files. Beyond `DEBUG`, review the full deployment configuration, data authorization, and HTTP security settings. Disabling debug does not replace authentication, authorization, or input handling.

### 6.2. Flask (Python)

Never use the Flask/Werkzeug development server or interactive debugger to serve production traffic. Disable debug and run the app behind a production-ready server.

```python
# Example configuration in a Flask application.
app.config["DEBUG"] = False
```

Also verify **how the process is actually launched** and related environment variables; a config line in code is not enough if another entrypoint starts development mode. Never allow the debugger interface to be reachable over public networks.

### 6.3. Express / Node.js

On Node.js, distinguish application debug flags from runtime inspector ports (such as `--inspect`). Suppressing verbose error messages in Express **does not close the inspector port** if the process was launched with that flag.

API error handling should avoid returning stack traces or raw `error.message` to clients on internal errors:

```ts
// Express pseudocode; logger and requestId are configured separately.
app.use((error, request, response, next) => {
  const requestId = request.id;

  // Log only safe fields; never log raw headers, tokens, or bodies.
  logger.error({
    event: "UNHANDLED_REQUEST_ERROR",
    requestId
  });

  response.status(500).json({
    error: "INTERNAL_ERROR",
    message: "Request could not be processed",
    requestId
  });
});
```

In real applications, standardize valid 4xx responses and distinguish business errors from unexpected failures. Crucially, **every internal error path must withhold sensitive details from the client**, including errors from middleware or downstream services.

### 6.4. Spring Boot / Java

With Spring Boot, limit public error details and management endpoint surface using settings matching your version:

```yaml
# Illustrative Spring Boot config; verify against your version.
server:
  error:
    include-message: never
    include-stacktrace: never
management:
  endpoints:
    web:
      exposure:
        include: health
```

The `health` endpoint must also restrict what it displays; detailed health indicators belong only to authorized callers. Avoid exposing endpoints that display environment variables, config, or memory publicly. Simultaneously check JVM arguments to ensure no remote debugger/JDWP is unintentionally enabled.

### 6.5. Frontend and Released Artifacts

For web frontends, build flags, dev servers, and source maps are also production decisions. Confirm:

- Builds use the production profile and exclude unneeded dev tools.
- Dev servers, hot reload, and dev-support endpoints are not exposed externally.
- Source maps follow policy: if used for error symbolication, store and restrict access; if not meant to be public, do not publish publicly.
- No tokens, secret API keys, or sensitive info are hardcoded in bundles. **Disabling source maps does not hide secrets embedded in frontend code**.

## 7. Observing Production Without Opening Debuggers

Keeping debug off does not mean flying blind during incidents. Design **observability** as a product capability with explicit permission boundaries.

| Operational Need | Production Support Mechanism | Safety Boundary |
| --- | --- | --- |
| Know which request failed | Correlation `requestId` or trace ID in responses and logs | IDs contain no tokens or private info |
| Understand failure type | Structured error codes, counts, component type, timestamp | Never return stack traces or configs to clients |
| Trace failing path | Distributed tracing with sampling and controlled attributes | Avoid writing sensitive bodies/headers into spans |
| Inspect performance | Latency, error rate, throughput, saturation metrics | Never put personal info in metric labels |
| Investigate hard bugs | Structured logs, appropriate detail level, access restricted to those who need it | Strip secrets, enforce retention and access reviews |
| Pinpoint breaking change | Correlate errors with deployment version and release time | Do not disclose unnecessary internal details |

### Public Error Responses and Internal Logs Are Separate Channels

A sound model:

```mermaid
sequenceDiagram
    participant User as Client
    participant API as Production API
    participant Logs as Controlled logs/tracing
    participant Ops as Authorized operator
    User->>API: Send request
    API->>API: Internal error occurs
    API->>Logs: Write event + requestId + filtered error code
    API-->>User: HTTP 500 + error code + requestId
    Ops->>Logs: Look up by requestId with proper permissions
```

At the log emission point, define an **allowlist of logged fields** or apply effective redaction. Items like `Authorization`, session cookies, secret keys, passwords, ID numbers, and sensitive payloads must be sanitized before reaching log storage. Filtering at the source helps because records propagated to log pipelines are hard to purge completely.

Do not dump full exceptions with all local variables into production logs by default. Stack traces can help authorized personnel in private channels, yet still require review for sensitive content, read permissions, and retention limits.

## 8. Designing Multi-Layer Guardrails

An application setting `debug=false` is easily undermined by packaging or deployment mistakes. **Defense in depth** calls for complementary checkpoints:

1. **Source and config:** production profile disables debug by default; invalid config fails startup.
2. **Build:** produce production builds, stripping unneeded dev packages/tools; manage source maps.
3. **CI:** validate intended deployment config; reject artifacts/manifests with prohibited debug flags, inspector ports, or diagnostic endpoints.
4. **CD / infrastructure policy:** restrict container ports, security groups, ingress, admin endpoints, and deploy account privileges.
5. **Startup checks:** verify profile, debug flags, and related invariants; reject policy-violating states.
6. **Post-deploy verification:** run black-box checks on live paths and inspect runtime/listeners to catch gaps between intent and reality.
7. **Change monitoring:** detect config drift, new ports, new endpoints, or sensitive data suddenly appearing in logs.

### Release Policy Check Example

Suppose a production deployment contains:

```yaml
environment: production
app:
  debug: true
runtime:
  inspectorEnabled: false
```

The pipeline must **block the release** because `app.debug=true`, even with inspector off. Another deployment with `app.debug=false` but an open inspector port must also be blocked. Each debug vector is a separate condition requiring its own check.

Never grep for `debug: true` across a repository and conclude it is safe: different flag names, runtime flags, startup overrides, or infrastructure-opened ports can exist. Base checks on the final rendered configuration, entry-point inventory, and how the process actually starts.

## 9. Verification: Which Tests Prove Production Has Debug Disabled?

### 9.1. Configuration Tests

- **Case 1:** `DEPLOYMENT_PROFILE=production`, `APP_DEBUG=false` → app starts if remaining conditions are valid.
- **Case 2:** `DEPLOYMENT_PROFILE=production`, `APP_DEBUG=true` → app refuses to start.
- **Case 3:** invalid `APP_DEBUG` value → app does not interpret it as debug enabled.
- **Case 4:** missing or unknown profile → config rejected per policy, never defaulted to development.
- **Case 5:** runtime started with debugger flags or manifest opens forbidden diagnostic port → pipeline or deploy policy detects and blocks it.

### 9.2. Live Network Path Response Tests

In a production-equivalent test environment, trigger **controlled errors** via test endpoints without impacting real users. Verify:

- Responses contain no stack traces, SQL queries, host paths, tokens, or environment variables.
- Users receive error codes, correlation IDs, and messages matching the API contract.
- An error request does not re-enable debug UIs or dev helper endpoints.
- 4xx denials do not disclose existence of out-of-scope resources when policy requires hiding them.

### 9.3. Diagnostic Entry-Point Checks

Reconcile listening ports, ingress, firewalls, application endpoints, health/metrics, and process launch arguments. Requests from non-admin client perspectives must **not be able** to reach internal consoles or debuggers. Never treat "hard-to-guess paths" as protection.

### 9.4. Log Content Tests

Use clearly marked synthetic test data representing tokens or sensitive fields; trigger requests and inspect records at each log/trace destination. Verify masked fields are removed or obscured per policy. Never use real secrets in tests.

### 9.5. Failure and Config-Change Tests

Test missing configs, dependency outages, log-level changes, deployment rollbacks, and autoscaling new instances. The goal is preventing any instance from booting in dev profile or opening diagnostic ports during recovery.

| Evidence | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| Production file has `debug: false` | Configuration intent of one component | That runtime, overrides, and all endpoints are safe |
| Pipeline blocks debug flags | Pre-release gate works | That no post-deploy out-of-band changes occurred |
| Production port & endpoint check | Current entry points match policy at check time | That the app has no other authorization flaws |
| Error test emits no stack trace | One or some error paths are protected | That every error branch and dependency behaves identically |
| Destination log redaction test | One log flow drops test markers | That every other sensitive field is fully filtered |

**Test conclusions must stay within the scope of evidence.** A passing test is a positive signal, not a substitute for reviewing every debug vector as architecture and environments evolve.

## 10. What to Do When Investigating Production Incidents?

Some incidents appear only under live load and real data. Investigation needs are legitimate, yet enabling framework debug mode or exposing debuggers in production adds risk right when the system is unstable.

Preferred order of operations:

1. **Correlate IDs, filtered logs, metrics, and traces** to narrow down the failing feature, timeframe, and component.
2. **Compare recent changes**: configuration, releases, infrastructure, dependencies, and traffic patterns.
3. **Reproduce in an isolated environment** with equivalent versions and configs, using test data or properly sanitized data.
4. **Increase observability within tight bounds**, such as sampling a single flow or request group, ensuring no sensitive data is logged and configuring auto-expiration.
5. **Apply specialized diagnostics only when truly necessary**, through dedicated privileges, approvals, network scopes, and operational procedures; evaluate performance impact and retain evidence.

### Can Emergency Diagnostic Modes Be Used?

Some systems permit targeted tracing or deeper data capture under incident-response policy. This **differs from publicly enabling framework debug mode**. If an emergency diagnostic mechanism exists, ensure:

- Only authorized people or workflows can activate it; actions are audited.
- Scope is limited to the required service, requests, and duration.
- No tokens, personal data, or internal details leak into public responses.
- No debugger ports open to public networks; enforce network and identity controls.
- Expiration, automatic reset, and post-incident verification exist.
- An owner assesses availability and data risks.

Without those safeguards, keep debuggers off and gather evidence through channels built for production.

## 11. Practice Scenario: A Release That Looked Safe

A submission management service has these components:

- Node.js API handling requests and returning JSON errors.
- Java worker generating grade reports with an admin endpoint.
- Centralized logging platform receiving request logs and exceptions.
- CI/CD running tests and deploying containers to production.

The dev team confirms `APP_DEBUG=false` on the API. During review, further findings emerge:

1. The Node.js launch command still includes the inspector flag.
2. The worker's admin endpoint is publicly proxied for "easy monitoring."
3. The logger captures all headers when requests fail.
4. The pipeline checks only `APP_DEBUG`, ignoring ports or worker configs.

### Risk → Principle → Control Analysis

| Finding | Risk | Principle | Required Design Measure |
| --- | --- | --- | --- |
| Inspector enabled | Unauthorized access to process control | Minimize attack surface, least privilege | Remove inspector flags in production; inspect launch commands and ports |
| Public admin endpoint | Leaks diagnostic info or unauthorized admin actions | Secure defaults, complete mediation | Expose only needed endpoints; isolate admin network, auth, and authorization |
| Full headers logged | Tokens/cookies stored outside business processing scope | Least privilege, defense in depth | Log only permitted fields; filter secrets at source; enforce read rights and retention |
| Pipeline checks one flag | Other debug paths bypass release gate | Defense in depth, fail securely | Add policy checks for manifests, runtime, endpoints, and post-deploy verification |

**Architectural decision:** apply the production policy across all components, not only the API. Any release violating critical rules must be blocked, alongside post-deploy checks on the live environment to catch effective configs differing from intent.

**Acceptance criteria:** no unauthorized debugger ports; admin endpoints unreachable externally; error responses leak no internal info; logs store no sensitive headers; CI/CD rejects deployments intentionally enabling any prohibited debug feature.

## 12. Self-Assessment Exercises

### Exercise 1 — Spot Gaps in Configuration

A production app has:

```yaml
environment: production
application:
  debug: false
logging:
  level: TRACE
diagnostics:
  publicConsole: true
```

**Question:** Can you conclude this environment is safe merely because `debug: false`? Identify at least two risks, corresponding principles, and needed verifications.

**Hint:** `TRACE` does not automatically equal a data leak, yet increases the risk of logging payloads/secrets and adds load. `publicConsole: true` is an administrative surface that must be removed or isolated. Inspect logging policies, console access controls, and actual ports/runtime. You cannot infer a YAML key's effect without knowing whether the app enforces it.

### Exercise 2 — Design a Safe Error Response

An endpoint returns:

```json
{
  "error": "DatabaseError",
  "detail": "query failed on table student_grades",
  "stack": "Internal module / application path ..."
}
```

**Question:** Design an appropriate response for the client and determine what should go to a controlled observability platform.

**Hint:** The client receives a stable error code, generic message, and request ID; internally, filtered technical events can be logged for lookup. Do not return stack traces, queries, or internal paths directly. Observability permissions and retention also need design.

### Exercise 3 — Select Release Evidence

Policy requires: "No interactive debuggers or public debug consoles in production."

**Question:** Write three independent checks at the **build/CI**, **deployment/infrastructure**, and **post-deploy runtime** layers.

**Hint:** CI inspects launch flags and port configs; infrastructure permits only approved ports with no diagnostic console routing; post-deploy inspects live listeners/routes from appropriate vantage points. Each step needs evidence and an owner.

## 13. Production Deployment and Review Checklist

- [ ] Production profile is explicitly declared and never falls back to development on missing config?
- [ ] Framework debug mode, auto-reload, and interactive debuggers are disabled?
- [ ] Runtime does not launch with inspector or unapproved debug flags?
- [ ] Unneeded diagnostic endpoints, consoles, or ports are not exposed publicly?
- [ ] Public error responses contain no stack traces, configs, tokens, or internal paths?
- [ ] Logs/traces/metrics enforce sensitive-data filtering, authorization, and retention policies?
- [ ] Build artifacts, source maps, and dev tools follow data-release policies?
- [ ] CI/CD blocks policy-violating debug configs and validates final manifests?
- [ ] Live post-deploy checks cover ports, endpoints, HTTP errors, and logs?
- [ ] Drift monitoring catches config shifts during new deploys or incident recovery?
- [ ] Approved, scoped, reversible production diagnostics procedures exist?
- [ ] Residual risks and ownership for maintaining controls are recorded?

## 14. Key Takeaways

**Not enabling debug in production** is an architectural and operational **secure defaults** decision, not simply setting `DEBUG=false`. Fully inventory framework debug modes, interactive debuggers, diagnostic endpoints, overly verbose logs, and dev artifacts; evaluate what crosses trust boundaries; apply least privilege and attack-surface reduction; design safe error responses; and control configs from build to runtime. When incident investigation is needed, use purpose-built, access-controlled observability with recorded verification evidence rather than turning on debug tools for production traffic.