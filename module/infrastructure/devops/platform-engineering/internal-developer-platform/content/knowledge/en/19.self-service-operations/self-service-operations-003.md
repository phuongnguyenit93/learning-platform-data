# Enabling Permissioned Log Viewing, Diagnostics, and Dependency Checks

## Lesson Objectives and Context

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the Internal Developer Platform (IDP) is built as **an internal product**: developers self-create services, provision resources, deploy along golden paths, and operate through a service catalog, templates, self-service APIs, policy guardrails, and developer-experience measurement tools. These capabilities only stay valuable long-term if, when failures occur, the owning team can **find evidence, isolate the cause, and decide on next steps** without requesting admin rights or filing tickets just to read logs.

The topic **“Enabling Permissioned Log Viewing, Diagnostics, and Dependency Checks”** belongs to the **Self-Service Operations** chapter. It focuses on low-impact or tightly scoped diagnostic actions rather than giving developers unrestricted command execution across the cluster. Three distinct needs require separate contracts:

1. **Log viewing:** finding application and platform events tied to a specific service, environment, deployment, or request while maintaining read permissions and data protection.
2. **Running diagnostics:** executing a predefined check with typed inputs, permissions, deadlines, data sources, and explainable outputs.
3. **Dependency checks:** verifying from the workload's perspective whether connectivity, identity, and responsiveness of databases, queues, caches, HTTP downstreams, DNS, or other capabilities are healthy.

These are not inherently harmless operations. Logs may contain personal data, tokens, keys, payment payloads, or sensitive operational details. A diagnostic check can generate traffic, consume quota, or unintentionally become an **SSRF/network scanning** vector if users can pass arbitrary URLs and ports. Unbounded log queries can overload the observability backend and leak another team's data. Therefore, **permissions, scoping, and guardrails** are part of the product design, not an afterthought layered onto a finished UI.

After this lesson, you will be able to:

- Translate “view logs,” “run a check,” and “test connectivity” requests into **jobs-to-be-done** with verifiable outcomes.
- Design the service catalog and resource resolver to select the right service, environment, version, and dependency.
- Create a **log access contract** covering authorization, filtering, retention, bounded queries, redaction, auditing, and export permissions.
- Build a **diagnostic action catalog** with allowlists, least-privilege execution, command-injection prevention, and time/resource limits.
- Design meaningful **dependency checks** without confusing network reachability with application readiness, authentication, or business correctness.
- Connect operation IDs, trace/correlation IDs, deployment timelines, logs, metrics, and runbooks to support incident investigation.
- Test permission errors, tenant isolation, query overload, SSRF, sensitive data, incomplete results, and observability outages.
- Measure effectiveness by time to isolate root cause and self-diagnosis success rate, not just dashboard opens.

**Running scenario:** The **inventory-api** service belongs to **team-inventory**, running across dev, staging, and production. After a deployment, some requests return HTTP 503; dashboards show elevated errors, but it is unclear whether the fault lies in new code, the database, DNS, or permission to call a dependent service. Developers need to locate the right logs and run permissioned checks. Separately, **notification-worker** demonstrates how investigating queue lag and consumer failures differs from an HTTP API.

APIs, configuration data, addresses, and timestamps in this lesson are **design examples**, not actual organizational configurations or permissions.

## 1. Self-Service Diagnostics Starts from User Questions

### 1.1. Distinguishing Observation Needs from Mutation Needs

A developer saying “I need SSH into the pod to see what happened” may not actually need a shell. They may need logs filtered by request ID, effective configuration values, or a database connectivity permission test.

| What Users Say | Actual Job | Evidence of Goal Achieved | Should Not Be Granted by Default |
|---|---|---|---|
| “Let me see production logs” | Find error events related to a request/deployment | Logs filtered to right service, time, and permission scope | Read access to all tenants' logs |
| “Let me run curl in the pod” | Verify whether an HTTP dependency is reachable with valid TLS/auth | Check results for a registered endpoint with clear timeout and status | Shell or arbitrary URL/port access |
| “I want to check the DB” | Know whether the service can connect to the DB using a valid identity | DNS/TCP/TLS/auth and capability-approved read-only probe | Database admin or arbitrary SQL queries |
| “The queue is stuck” | Inspect lag, consumer status, DLQ, and processing errors | Read backlog, offsets, retries, handler errors | Permission to purge/replay the queue |
| “I don't see any logs” | Know whether the log pipeline, permissions, or time range is the issue | Clear conclusion: source unavailable, permission denied, or no events | Unlimited query access |
| “I need to debug post-deploy errors” | Correlate releases, traces, logs, and dependencies | Timeline and evidence tied to the change | Immediate rollback/restart before scoping |

**Self-service diagnostics does not mean self-service remediation.** An action reading dependency status may be granted to developers; rotating credentials or restarting a database requires a different contract and authority.

### 1.2. Designing Around a Triage Journey

Example `inventory-api` returning 503:

1. Select the service and environment in the catalog.
2. Inspect **health, alerts, running version, and recent changes**.
3. Filter logs by error onset time, deployment ID, or trace ID.
4. Read **redacted** error messages and follow linked traces/metrics.
5. Identify which dependency sits on the failing request path.
6. Run **supported checks** on declared dependencies: service discovery, DNS, TLS, authentication probes, or capability health.
7. Receive layered results, understand conclusion limits, and see next action paths.
8. Record evidence/diagnostic IDs in tickets/incidents or invoke a separate recovery action if authorized.

**Definition of Done (DoD) for diagnostics** is not “viewed 300 log lines.” It can be “identified an evidenced cause” or “isolated the responsible dependency/service, confidence level, and next step”; if information is insufficient, the system must report **UNKNOWN/INCONCLUSIVE**.

### 1.3. Different Personas Need Different Experiences

| Role | Typical Need | Published Scope |
|---|---|---|
| Service developer | Debug code and staging/production errors per policy | Logs/traces/diagnostics for own service, with data protection |
| Service owner / tech lead | Correlate errors across deployments, manage team access | History, SLOs, dependency metadata, accountable permissions |
| On-call | Rapid production investigation and incident coordination | Audited access, incident context, escalation |
| SRE/platform engineer | Diagnose shared capabilities/platform | Platform permissions and scoped necessary data |
| Security/privacy owner | Investigate access and data leaks | Audits, data classification, policy findings |
| Support engineer | Support failed workflows or telemetry gaps | Operation logs, collector status, minimal permissions |

Never assume everyone on the same team can view all data types for a service. Payloads, customer records, and secrets may require **additional restrictions** even for team owners.

## 2. Catalog, Identity, and Access Boundaries

### 2.1. The Service Catalog Is an Entry Point, Not the Sole Authorization Source

A developer usually knows the name **inventory-api**, not its namespace, deployment UID, log index, or cluster. The service catalog should provide navigation through managed references:

- **serviceId, ownerTeamId, lifecycle, criticality**.
- Existing **environments** and corresponding resources.
- **goldenPathId/version, workload type, runtime mode**.
- **deployment/artifact ID, source commit, change timestamps**.
- **declared dependencies:** databases, queues, caches, downstream services.
- **log/metric/trace links**, observability backends, and telemetry contracts.
- **runbooks, on-call/escalation, support boundaries**.
- **data classification, retention class, security tags**.
- **lastVerifiedAt/resource revision** to detect stale metadata.

However, a catalog entry cannot replace **authorization at query and diagnostic execution time**. Seeing a service in the catalog must not implicitly allow reading its logs.

### 2.2. Target Selection Requires Verification

~~~mermaid
flowchart TD
    Developer["Developer selects service/environment"] --> Portal["Service catalog / Portal"]
    Portal --> Resolve["Resolve service ID, runtime resource, dependency refs"]
    Resolve --> Authorize["Authorization: actor + action + target + data"]
    Authorize --> Decide{"Authorized and within scope?"}
    Decide -- "No" --> Deny["Deny + instructions for valid access request"]
    Decide -- "Yes" --> Request["Typed log query or diagnostic request"]
    Request --> Broker["Scoped query / diagnostic broker"]
    Broker --> Evidence["Bounded results + redaction + provenance"]
    Evidence --> Link["Trace, release, runbook, and next action"]
~~~

The **resource resolver** should verify against service inventory, runtime adapters, or authoritative sources; a service that moved clusters must never cause a query to accidentally read another tenant's data due to a matching namespace name.

### 2.3. Access Policies Need Sufficient Attributes

An authorization check should evaluate:

~~~text
allow = policy.evaluate(
  verified_actor_identity,
  verified_team_and_role,
  action_id,
  service_id,
  environment,
  resolved_resource_id,
  data_classification,
  requested_fields_and_time_range,
  incident_or_change_context,
  policy_version
)
~~~

This is **illustrative pseudocode**, not a standard API. RBAC manages roles; ABAC adds team ownership, environment, data classification, purpose, and incident state. Permissions may vary by action:

| Action | Example Allowed Scope | What Must Be Protected |
|---|---|---|
| View aggregated metrics | Team's service dashboards | Dashboard permissions and environment limits |
| Read filtered application logs | Permitted service/team/environment | Redaction, sensitive fields, retention |
| View security/audit logs | Policy-authorized roles | Sensitive data, audit integrity |
| Download/export logs | Specific role and purpose if policy permits | Data exfiltration potential, link TTL |
| Run DNS/TLS probe | Registered dependency endpoint | Network scope, target allowlist, egress |
| Check DB connection | Capability reference, valid test principal | Never leak credentials or run arbitrary SQL |
| Run worker diagnostic | Controlled job/action | CPU/network cost, data isolation, side effects |

Never collapse these permissions into a single `isDeveloper=true` flag. If an action cannot guarantee required scoping or redaction, **do not expose it for production self-service**.

### 2.4. Time-Bound and Incident-Scoped Access

For production, distinguish:

- **Standing access** for non-sensitive telemetry supporting routine work.
- **Just-in-time access** scoped to a service/environment with duration and reason.
- **Incident-scoped access** for on-call responders handling a specific incident.
- **Break-glass** if organizational policy permits: strong auth, narrow scope, short TTL, audit/alerts, and post-use review.

Break-glass must not bypass mandatory data regulations or controls; it requires **its own contract and approval workflow**. Time-bound permissions must be enforced at the data/query service and executor, not merely by hiding/showing UI buttons.

## 3. Designing Log Viewing Around User Needs

### 3.1. “Viewing Logs” Spans Multiple Sources

| Log/Event Type | Examples | Typical Use |
|---|---|---|
| **Application logs** | Validation errors, exceptions, sanitized business events | Debugging code errors and request behavior |
| **Runtime/container logs** | Crash loops, startup errors, OOM/termination reasons | Separating runtime faults from app bugs |
| **Deployment/release events** | Rollouts, readiness, artifact versions, config changes | Correlating incidents with changes |
| **Platform API/provisioning events** | Operation accepted/rejected, policy/quota errors | Troubleshooting self-service operations |
| **Gateway/ingress logs** | Request status, latency, routing | Identifying errors before requests reach the app |
| **Security/audit logs** | Access denied, role changes, token usage metadata | Analyzing access and security events |
| **Dependency events** | DB connection pool errors, queue consumer rebalances | Isolating dependency failures |

Not everything belongs in one shared log index for all users. Retention policies, permissions, and sensitivity differ, requiring **federated links or a query broker** to route queries to the appropriate data source.

### 3.2. Metadata Fields for Filtering and Correlation

A log record should carry **controlled fields**:

- Standardized UTC or offset-aware timestamp, plus ingestion time if needed.
- Service ID/name; environment; deployment/version; runtime instance.
- Severity, normalized event name/code, error class.
- Request ID/trace ID/span ID, or message/job ID when applicable.
- Team/resource identity and tenant scope if policy allows.
- Related component/dependency reference and operation ID.
- Detailed message **filtered for sensitive data** per policy.

Illustrative JSON example:

~~~json
{
  "timestamp": "2026-12-01T09:15:20Z",
  "level": "ERROR",
  "serviceId": "inventory-api",
  "environment": "staging",
  "deploymentId": "dep-502",
  "traceId": "test-trace-placeholder",
  "eventCode": "DEPENDENCY_UNAVAILABLE",
  "dependencyRef": "managed-db/inventory-staging",
  "message": "Database connection checkout exceeded configured timeout",
  "requestId": "req-1047"
}
~~~

**Never log plaintext passwords, access tokens, credentials, private keys, session cookies, or sensitive payloads to “make debugging easier.”** The trace ID above is a placeholder; real systems must validate format and trace access permissions. Avoid high-cardinality labels in metrics; log fields and metric labels are not the same storage mechanism.

### 3.3. Log Search Operations Need Limits

A log viewer should provide:

1. Selecting service/environment/data source **from the catalog**, not typing arbitrary index names.
2. Sensible time ranges defaulting near the incident onset; maximum range limited by role.
3. Filtering by deployment ID, trace/request ID, severity, error code; controlled query expressions.
4. Pagination/cursors and limits on record count, byte size, and scan cost; query cancellation support.
5. Clear timezone display with original timestamps for correlation.
6. UI data protection: redaction, escaping, never rendering raw HTML/scripts from log text.
7. Distinct **loading / no data / permission denied / source unavailable / retention exceeded** states.
8. Links to related traces, dashboards, events, and runbooks.
9. Export when permitted, with auditing, clear scope, and link expiration.
10. Clear indicators when results are **truncated, sampled, or incomplete**.

An authorized query still must not run unbounded. Logging systems can enforce per-team read quotas and concurrency limits to protect multi-tenant stability.

### 3.4. Why “No Logs” Does Not Mean “No Errors”

An empty gap in results can result from:

- Wrong time range, timezone mismatch, or clock skew.
- Service ID/resource label mismatch across deployment changes.
- Failed log agents/collectors, network drops, or ingestion pipeline outages.
- Permission errors, expired retention, or lawful data deletion.
- Sampling/filtering, logger level omitting events, or unflushed buffers.
- Query timeouts, truncation, or unsynchronized indexes.

The UI must communicate **evidence completeness**. If the observability source is failing, report **DATA_UNAVAILABLE/INCONCLUSIVE**—never “No errors found, service healthy.”

## 4. Protecting Log Data: Authorization, Redaction, Retention, and Export

### 4.1. Defense from Source to Viewer

The safest approach is preventing sensitive data from entering logs during **application instrumentation**. Still, layered controls are needed:

1. **Application layer:** log only necessary fields; never log raw secrets/payloads.
2. **Ingestion layer:** detect and redact/mask policy-defined patterns; handle parser failures safely.
3. **Storage layer:** partition or permission indexes, enforce retention, encryption, and auditing.
4. **Query broker:** enforce service/environment/actor scope prior to querying; never trust client filters.
5. **Response/UI layer:** apply field-level redaction if needed, escape text, and restrict exports.
6. **Operations:** test for leaks; rotate/contain immediately if secrets appear in logs.

**Regex redaction does not guarantee catching every secret type.** Engineering teams must standardize logging conventions, data classification, and avoid logging raw payloads. Once data has been collected and backed up across stores, remediation may require a data-incident workflow rather than just hiding it in the portal.

### 4.2. Access Control by Sensitivity Tier

Hypothetical policy example:

| Classification | Authorized Viewers | Additional Rules |
|---|---|---|
| **Operational metadata** | Owning team, scoped on-call | No customer content exposed |
| **Application diagnostic logs** | Roles granted for service/environment | Mask/tokenize sensitive fields, enforce retention |
| **Customer-sensitive payload diagnostics** | Specialized access mechanism when strictly needed | Purpose, approval, strict redaction, and traceability |
| **Security/audit logs** | Security/authorized responders | Separate app log access from audit log access |
| **Secrets/raw credentials** | Never displayed | Block logging at source; trigger incident handling if leaked |

There is no universal rule that **developers always get to read all logs of their service**. Regulated logs may depend on data category and processing purpose.

### 4.3. Export/Download Is a Separate Permission

Downloading logs locally or creating share links moves data outside query access controls. If export is supported, enforce:

- Strict limits on service, environment, time range, record count, and data fields.
- Independent **export** permission separate from **view**.
- Block exporting restricted data or require policy approval.
- Files/URLs with TTL, access scoping, and encryption where needed.
- Audit requester, purpose, scope, timestamp, and download events.
- Link revocation and policy-compliant retention/deletion.
- Sensitive data warnings and internal sharing channel rules.

Never auto-send logs to email or chat without verifying channel policy and data scope.

### 4.4. Protecting the UI Against Log Injection

Logs emitted by applications or external users can contain HTML, ANSI escape codes, control characters, or strings mimicking system messages. Ensure:

- Render log content **as untrusted text**, escaping HTML and sanitizing ANSI sequences.
- Never execute code or generated links under user privileges.
- Visually separate system-provided metadata from app-written text messages.
- Guard against oversized records, multiline parser exploits, and UI load spikes.
- Never let log text steer automated diagnostic steps as instructions.

**Logs are data, never trusted instructions** for executors or triage assistants. Any “AI log summary” feature must preserve this boundary, respect scoped data permissions, and never autonomously invoke sensitive actions.

## 5. Catalog of Supported Diagnostics

### 5.1. Diagnostic Actions Are Typed Contracts, Not Shell Commands

A diagnostic action needs a **purpose, target, permissions, test semantics, resource limits, and output schema**. Never let users type an arbitrary command string to forward into a container or network agent.

| Diagnostic | Question Answered | Valid Input | Output and Limitations |
|---|---|---|---|
| **deployment-health** | Is the runtime ready or crash-looping? | Service/env/deployment ID | Status, timing, source; does not prove business correctness |
| **dns-resolution** | Does the registered dependency name resolve from the vantage point? | Dependency reference | DNS status; does not prove app connectivity |
| **tls-handshake** | Does endpoint TLS match policy? | Registered dependency, probe profile | TLS/hostname/cert metadata; never exposes keys |
| **tcp-connectivity** | Can a TCP connection open to the registered endpoint? | Dependency reference | Reachability; does not prove auth/queries |
| **http-dependency-health** | Does the approved health endpoint respond? | Registered health contract | HTTP status/latency, bounded response schema |
| **db-connection-check** | Can workload identity open a connection and read-only probe? | Managed DB capability reference | DNS/TLS/auth/probe result; no arbitrary SQL |
| **queue-consumer-health** | Are the broker and consumers active? | Queue capability reference | Lag, retries/DLQ; no purge/replay |
| **config-diff** | Is there drift between desired and effective config? | Service/env/config revision | Secret-masked diff; does not auto-fix |
| **artifact-provenance** | Where was the running build produced? | Deployment/artifact reference | Digest/commit/policy evidence; does not change image |
| **telemetry-pipeline-check** | Are logs/metrics/traces being ingested? | Service/environment | Collector status/freshness; does not prove app health |

Diagnostics must adapt to workload types. Batch jobs check completion and output validation; queue workers check ack/retry/DLQ; stream processors check checkpoints and lag. **Sharing an IDP does not force every application into one architecture.**

### 5.2. Illustrative Action Declaration

~~~yaml
# Example IDP contract, not a vendor schema.
apiVersion: platform.example/v1
kind: DiagnosticDefinition
metadata:
  id: dependency.http-health
  version: "1.0"
spec:
  description: "Check a registered HTTP dependency using a bounded probe"
  targetKinds: ["http-service", "queue-worker"]
  environments: ["dev", "staging", "production"]
  inputSchema:
    dependencyRef:
      type: registered-reference
    probeProfile:
      enum: ["tls-only", "health-readonly"]
  authorization:
    action: diagnostics.run
    requireServiceOwnershipOrExplicitGrant: true
  execution:
    location: approved-internal-probe
    timeoutSeconds: 5
    maxAttempts: 2
    maxResponseBytes: 2048
    allowRedirects: false
    readOnly: true
  safety:
    requireRegisteredDependency: true
    enforceDestinationPolicy: true
    doNotIncludeCredentialsInOutput: true
    auditRequired: true
  output:
    fields: [state, dnsStatus, tlsStatus, httpStatus, latencyMs,
             checkedAt, evidenceRef, limitations]
~~~

Values are **illustrative**. Read-only guarantees must be **enforced by identity, endpoint, and actual test mechanics**, not merely a boolean flag. Even an HTTP GET can cause side effects if poorly designed; only call health endpoints explicitly declared and certified by contract.

### 5.3. Service Owner Permissions Do Not Equal Dependency Owner Permissions

A service may share a database with multiple applications. The inventory team may be permitted to:

- Inspect connection status **from `inventory-api` to the dependency**.
- View capability metadata/health published for consumers.
- Run read-only connectivity checks using a managed, approved testing identity.
- View connection pool errors for their own service.

They are not automatically permitted to:

- Run arbitrary SQL on the production database.
- Read logs of other database consumers.
- View secret configurations, credentials, or global network rules.
- Modify database parameters, run backups/restores, or restart it.
- Port-scan hosts outside the dependency map.

**Permission to check a dependency is not permission to administer that dependency.** Permissions to read status, run probes, and mutate resources must remain distinct.

## 6. Safe Diagnostic Executor: From API to Execution

### 6.1. Logical Architecture

~~~mermaid
flowchart TD
    U["Portal / CLI / API"] --> R["Resolve service and dependency refs"]
    R --> A["Authn/Authz + tenant scope + data policy"]
    A --> V["Typed schema, target allowlist, budgets"]
    V --> O["Operation record + rate limit + audit"]
    O --> E["Diagnostic broker / bounded executor"]
    E --> P["Constrained probe adapter / approved agent"]
    P --> D["Registered dependency / runtime status"]
    P --> X["Structured result + source + timestamp"]
    X --> S["Sanitize, redact, annotate limitations"]
    S --> H["History, correlation, service timeline"]
    H --> U
~~~

Organizations can implement this as one service or multiple modules. The mandatory requirement is **never turning a privileged backend into an arbitrary command proxy for callers**.

### 6.2. Why Not Expose a “Run Shell” Endpoint?

An API accepting arbitrary commands to execute inside pods or management hosts introduces severe risks:

- **Command injection** when concatenating inputs into shell strings.
- Reading filesystems or secrets; accessing metadata endpoints; network lateral movement.
- Consuming CPU/memory or mutating workload state.
- Targeting the wrong namespace, container, or environment.
- Bypassing formal auditing, policy, and approval paths.
- Returning stdout/stderr containing sensitive data whose semantics the broker cannot parse.
- Encouraging manual edits outside GitOps or versioned config.

If an organization needs a debug console in exceptional cases, it must be a **scoped, approved, isolated capability with TTL, session auditing, and dedicated accountability**—never the implementation for routine self-service diagnostics.

### 6.3. Executing Through Typed Adapters and Trusted Destinations

Example request:

~~~json
{
  "serviceId": "inventory-api",
  "environment": "staging",
  "diagnosticId": "dependency.dns-resolution",
  "diagnosticVersion": "1.0",
  "parameters": {
    "dependencyRef": "managed-db/inventory-staging"
  },
  "reason": "Investigate HTTP 503 after deployment"
}
~~~

The adapter retrieves hostname/port/protocol from the **registered dependency**, never accepting arbitrary hosts from input. It verifies permissions, picks the probe source in the right zone/network, and constrains query types. If the reference is invalid, it returns **TARGET_NOT_REGISTERED** without guessing hosts from user strings.

### 6.4. Execution Budgets, Timeouts, and Output Limits

Repeated diagnostics can overload a dependency or logging pipeline. Enforce:

1. **Execution budget:** timeouts, retry counts, backoff, and total duration caps.
2. **Request budget:** concurrency/rate limits per actor, team, service, and target.
3. **Target budget:** prevent hundreds of simultaneous probes against a struggling database.
4. **Output budget:** byte/record caps with explicit truncation flags.
5. **Isolation:** least privilege, constrained network egress, filesystem, and runtime sandboxing.
6. **Cancellation:** stop only at safe points and record accurate state.
7. **Audit:** identity, reason, scope, action version, outcome; never log credentials.
8. **Fallback:** if the executor fails, return **EXECUTOR_UNAVAILABLE** with support links—never fall back to a less secure command channel.

A timeout alone does not prove the dependency is down: the probe agent or network path to the agent could be failing. Results must clearly state **where the check ran from**.

### 6.5. Preventing SSRF and Network Scanning

Allowing user-entered URLs for server-side fetching can be exploited to reach loopback, link-local, metadata endpoints, or internal networks. A safe model:

- Allow only **registered, authorized dependencies**.
- Resolve endpoints via authoritative sources; enforce scheme/host/port/destination policies.
- Restrict redirects (typically disabled by default), proxy behavior, and arbitrary headers.
- Pin actual resolved destinations against DNS changes to prevent **DNS rebinding** and off-allowlist IPs.
- Use dedicated network egress and identity for the diagnostic executor, never a network-wide admin account.
- Block control planes, metadata services, and policy-prohibited addresses.
- Bound response bodies, timeouts, frequency, and concurrency.
- Never return raw sensitive response bodies; return status, timings, and defined fields.

If an external partner endpoint needs checking, the owner should register it as a **reviewed dependency** with allowed domain/port/path and business justification. Never turn a diagnostic API into a general-purpose HTTP proxy.

### 6.6. Results Must Be Honest About Scope

| State | Meaning | Do Not Infer |
|---|---|---|
| **PASS** | The specific check passed from the stated source/target/time | Entire business flow is healthy |
| **FAIL** | Evidence of failure at the tested layer | That this is the sole root cause |
| **INCONCLUSIVE** | Insufficient data or conflicting signals | System is safe and problem-free |
| **DENIED** | Permissions/policy rejected the request | Dependency is broken |
| **UNSUPPORTED** | No action/adapter exists in the support matrix | Workload is down |
| **TIMEOUT** | No result within time budget | Endpoint is permanently unreachable |
| **EXECUTOR_UNAVAILABLE** | Diagnostic subsystem failed to run | Dependency is down |
| **PARTIAL** | Some checks passed while others failed/unknown | Can be rolled up into an overall PASS |

Result schemas should include **checkedAt, vantagePoint, per-layer checks, evidenceRef, limitations, and suggestedNextSteps**.

## 7. Layered Dependency Checks: DNS, Network, TLS, Auth, and Application

### 7.1. “Dependency Healthy” Is Not a Single Bit

Suppose `inventory-api` cannot connect to its database:

~~~mermaid
flowchart TD
    S["Select managed-db dependency from catalog"] --> Z["Check policy and vantage point"]
    Z --> DNS{"DNS resolves?"}
    DNS -- "No" --> D["DNS/config issue; evidence and owner"]
    DNS -- "Yes" --> TCP{"Network connection to approved port?"}
    TCP -- "No" --> N["Network/egress/firewall/capacity issue"]
    TCP -- "Yes" --> TLS{"TLS and endpoint identity valid?"}
    TLS -- "No" --> T["Certificate/TLS mismatch; do not disable verify"]
    TLS -- "Yes" --> Auth{"Workload identity/auth probe valid?"}
    Auth -- "No" --> I["IAM/credential/permission issue"]
    Auth -- "Yes" --> APP{"Read-only health probe responds?"}
    APP -- "No" --> A["DB saturation/timeout/read-only health fail"]
    APP -- "Yes" --> P["Probe PASS; app still needs self-verification"]
~~~

Note: a dependency might use a different protocol, not use TLS in this way, or not support a read-only probe. This decision tree is **contract-driven**; inapplicable layers must be marked `NOT_APPLICABLE`, never faked as `PASS`.

### 7.2. Network Reachability Differs from Authentication

A passing TCP connect shows a connection can open at that layer, yet does not prove:

- The server is the trusted real endpoint.
- The TLS certificate matches the hostname.
- The principal has database/queue access permissions.
- Business queries or transactions will succeed.
- Connection pools/throughput suffice for production load.
- Another time or another instance can still connect.

Similarly, passing DNS resolution does not prove the port is reachable. Results should separate **DNS/TCP/TLS/AUTH/APPLICATION** and mark **SKIPPED/NOT_TESTED** for unexecuted steps.

### 7.3. Choosing Meaningful Vantage Points

A test from a developer's laptop rarely reflects the application's network policies. A probe from the control plane might traverse routes blocked to application pods, or vice versa.

Vantage point options:

| Probe Source | What It Can Prove | Limitations |
|---|---|---|
| **Developer's client** | Local machine to permitted endpoint | Does not represent workload networking |
| **Platform control plane** | API/capability from management network | May have different permissions and routes |
| **Bounded agent in application network** | Path from matching zone/namespace | Agent, identity, and egress must be protected |
| **In-process health telemetry** | How the real application sees the dependency | Requires instrumentation and secret filtering |
| **Capability-specific managed checker** | Provider health and contract-level permissions | Does not reflect every client/application |

Results must record **execution source, zone/scope, and timestamp**. Avoid running a fully privileged probe agent inside production pods when a managed checker meets the goal.

### 7.4. Safe Database Connection Checks

A self-service DB diagnostic can provide:

- **Capability reachability:** endpoint, DNS, and TLS validity.
- **Managed identity validity:** authentication succeeds with an approved check mechanism.
- **Read-only minimal probe:** e.g., an adapter-defined fixed operation, never arbitrary SQL.
- **Pool/connection health metrics:** if authorized and exported.
- **Storage/backup status:** consumer-facing metadata, not private data.

If reading internal metadata could expose table or customer names, filter appropriately. Never allow diagnostic checks to create/modify/delete data or run user-entered queries with production credentials.

### 7.5. Queue and Event Dependencies

A queue consumer needs to know:

- Are the broker/queue reachable and authentication/authorization valid?
- Are consumer groups active, and what are lag and partition assignments?
- Are retries/backoff and dead-letter queues growing?
- Are producers publishing messages with compatible schemas?
- Are there deserialization errors, poison messages, or processing timeouts?
- Are messages duplicated or out-of-order per broker semantics?

Safe checks typically **read metadata and metrics**, never **purging queues, mass-replaying, or publishing production messages**. Any **synthetic canary event** requires a sandbox/test topic or contract guaranteeing zero business impact; never inject fake data into live transaction streams.

### 7.6. HTTP/gRPC Dependencies

For HTTP or gRPC downstreams, the health contract must consider:

- Registered endpoints and approved network zones.
- DNS, TLS/mTLS, hostname/certificate validation.
- Authentication via approved identity without exposing tokens in the UI.
- Side-effect-free health routes with rate limits.
- Status/latency/timeout and response body caps.
- Distinguishing **overall service health** from **a specific failing capability**.
- Policy-compliant redirects, proxies, service discovery, and connection pooling.

An HTTP 200 at `/health` may only mean the process is alive; verifying “`inventory-api` can create orders” requires separate functional checks in an appropriate environment. Never turn dependency probes into covert write-capable functional tests.

## 8. Designing Self-Service APIs for Log Queries and Diagnostics

### 8.1. Scoped Log Queries

~~~http
POST /platform/v1/services/inventory-api/logs/query
Content-Type: application/json

{
  "environment": "staging",
  "timeRange": {
    "from": "2026-12-01T09:00:00Z",
    "to": "2026-12-01T09:30:00Z"
  },
  "filters": {
    "deploymentId": "dep-502",
    "severity": ["ERROR", "WARN"],
    "requestId": "req-1047"
  },
  "maxRecords": 200
}

HTTP/1.1 200 OK
Content-Type: application/json

{
  "queryId": "lq-771",
  "scope": {
    "serviceId": "inventory-api",
    "environment": "staging",
    "redactionPolicy": "operational-logs-v2"
  },
  "records": [
    {
      "timestamp": "2026-12-01T09:15:20Z",
      "eventCode": "DEPENDENCY_UNAVAILABLE",
      "message": "Database connection checkout timed out"
    }
  ],
  "pageCursor": null,
  "truncated": false,
  "sourceStatus": "AVAILABLE"
}
~~~

**The API above is an illustrative model, not an out-of-the-box endpoint.** Service/environment must be validated via identity and resource resolver; the query broker must **enforce scope server-side** rather than trusting the client. High-cost queries may return 202 with a status URL without letting the UI lose track of the query.

### 8.2. Asynchronous Diagnostic Execution

~~~http
POST /platform/v1/services/inventory-api/diagnostics
Idempotency-Key: inventory-staging-db-probe-441
Content-Type: application/json

{
  "environment": "staging",
  "diagnosticId": "dependency.db-connection-check",
  "diagnosticVersion": "1.0",
  "parameters": {
    "dependencyRef": "managed-db/inventory-staging",
    "probeProfile": "read-only-connectivity"
  },
  "reason": "Investigate elevated HTTP 503"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/diagnostics/diag-441
Content-Type: application/json

{
  "diagnosticRunId": "diag-441",
  "state": "QUEUED",
  "statusUrl": "/platform/v1/diagnostics/diag-441"
}
~~~

**202 Accepted means the system accepted the request**, not that the dependency is healthy. On client timeout, resend the same idempotency key/payload or poll the run ID to avoid firing uncontrolled duplicate probes.

### 8.3. Detailed Response with Confidence Boundaries

~~~json
{
  "diagnosticRunId": "diag-441",
  "state": "COMPLETED",
  "diagnosticId": "dependency.db-connection-check",
  "serviceId": "inventory-api",
  "environment": "staging",
  "dependencyRef": "managed-db/inventory-staging",
  "checkedAt": "2026-12-01T09:20:12Z",
  "vantagePoint": "approved-agent/inventory-staging-zone",
  "result": "PARTIAL",
  "checks": [
    {"name": "dns", "status": "PASS"},
    {"name": "tcp", "status": "PASS"},
    {"name": "tls", "status": "PASS"},
    {"name": "authentication", "status": "FAIL",
     "reasonCode": "WORKLOAD_IDENTITY_PERMISSION_DENIED"},
    {"name": "readOnlyProbe", "status": "NOT_TESTED"}
  ],
  "limitations": [
    "Application business behavior was not tested",
    "Result applies to the stated vantage point and time"
  ],
  "nextActions": [
    "Review workload identity grant via approved access workflow",
    "Compare recent policy/config changes for the service"
  ],
  "evidenceRef": "evidence/diag-441"
}
~~~

**Workflow `COMPLETED` does not equal dependency `PASS`.** This is a crucial distinction: the request ran and returned evidence, yet the authentication step failed. The UI should display “Diagnostic completed — permission error detected” rather than a green “Completed” badge.

### 8.4. Operation States

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> DENIED: Insufficient permission / policy
    VALIDATING --> REJECTED: Invalid target/schema/limit
    VALIDATING --> QUEUED: Permitted
    QUEUED --> RUNNING: Executor acquires lease
    RUNNING --> NORMALIZING: Probe returns result
    RUNNING --> EXECUTION_FAILED: Agent/crash/timeout
    NORMALIZING --> COMPLETED: Structured result filtered
    NORMALIZING --> INCONCLUSIVE: Insufficient evidence
    QUEUED --> CANCELLED: Safe cancellation
    DENIED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
    COMPLETED --> [*]
    INCONCLUSIVE --> [*]
    EXECUTION_FAILED --> [*]
~~~

Operation state, diagnostic result, and application health state must be **three separate concepts**. A run can be `COMPLETED` with result `FAIL`; the service can still be healthy in other respects; a log query can succeed yet return zero matching events.

### 8.5. Idempotency, Versioning, and Auditing

For repeated diagnostics, idempotency prevents timeout-induced spam. Scope keys by actor/team, diagnostic ID/version, target, and payload fingerprint; reusing a key with a different payload must be rejected. Never treat an idempotency key as authorization proof.

History must store:

- Verified actor/team, resolved service/env/dependency.
- Diagnostic ID/version and sanitized parameters.
- Reason, timestamp, probe vantage point, and policy evaluation.
- State transitions, per-check results, errors/timeouts.
- Output redaction policy, truncation flags, and evidence references.
- Correlation IDs, incident links, or release links when applicable.

Never store raw authentication headers, credentials, database contents, or sensitive data payloads in diagnostic history.

## 9. Connecting Logs, Traces, Deployments, and Dependencies into One Investigation Journey

### 9.1. Consistent Correlation Keys

| Entity | Recommended Keys | Investigative Role |
|---|---|---|
| **Service** | `serviceId`, `ownerTeamId` | Establishes scope and permissions |
| **Runtime instance** | resource ID/pod UID/task ID | Identifies which instance emitted logs |
| **Deployment** | deployment ID, artifact digest, commit | Ties errors to a version change |
| **Request** | request/trace/span ID | Follows call paths and related errors |
| **Background job/message** | job ID/message correlation ID | Debugs processing/retries/lag |
| **Dependency** | registered `dependencyRef` | Identifies owner and capability |
| **Diagnostic run** | `diagnosticRunId` + `checkedAt` | Traces executed tests and findings |
| **Platform operation** | operation ID, policy evaluation | Reveals config/rollout/permission changes |
| **Incident** | incident ID and time window | Links evidence and next steps |

Avoid using **pod names or hostnames** as unique identities since instances are recreated. Also never embed request IDs containing sensitive information in publicly shareable URLs; links should carry scoped tokens or re-authenticate on open.

### 9.2. An Incident Timeline Is More Valuable Than Disconnected Logs

Example:

~~~text
Inventory API / staging — Investigation timeline

09:00  Deployment dep-502 started (artifact digest recorded)
09:04  Deployment health checks passed
09:11  HTTP 503 rate increased; alert fired
09:15  Logs show DEPENDENCY_UNAVAILABLE for managed-db ref
09:18  Diagnostic diag-440: DNS/TCP/TLS PASS; AUTH FAIL
09:19  Policy change on workload identity identified
09:22  Owner reviews identity grant via separate approved workflow
09:27  Connection health returns; error rate falls
09:35  Incident notes link evidence and corrective follow-up
~~~

This scenario is **hypothetical**. Root-cause conclusions require real evidence—never assume “deploy broke it” from temporal proximity alone. A timeline lets responders see changes, signals, and diagnostics in one flow without hunting across uncorrelated tools.

### 9.3. Runbooks and Next Actions Must Match Results

A passing diagnostic should not recommend “restart the entire service.” Findings should guide appropriately:

- **DNS FAIL:** inspect service discovery/dependency configuration and network owner.
- **TCP FAIL:** inspect network policy, firewall, endpoint, capacity, and network path.
- **TLS FAIL:** inspect certificate, trust configuration, hostname; never suggest disabling TLS verification.
- **AUTH FAIL:** inspect workload identity and permission grants; never print credentials or suggest admin rights.
- **READ-ONLY PROBE FAIL:** inspect DB health, pool saturation, permissions, and provider status.
- **All checks PASS while app errors persist:** investigate application-level protocol, queries, timeouts, concurrency, code, and data; probes do not replace application tests.
- **INCONCLUSIVE:** check telemetry source, permissions, or executor; gather more evidence before mutating state.

**Recovery or permission-repair paths** are separate actions with guardrails. Diagnostics only provide evidence and recommendations—never rewrite network policies or issue IAM grants under the guise of “checking.”

## 10. Case Study: `inventory-api` HTTP 503 After Deployment

### 10.1. Context

`inventory-api` was built from the HTTP API golden path, uses a managed relational database, and calls `pricing-api` over an internal API. After deploying to staging, some requests return 503. The owning developer has permissions to read application logs, view deployment metadata, and run registered dependency checks in staging, without DB admin privileges or access to `pricing-api` logs unless separately granted.

### 10.2. Step 1 — Inspect Status and Impact Scope

In the service catalog:

1. Select the exact **inventory-api/staging**.
2. Review deployment ID, rollout timestamp, and error/latency/saturation metrics.
3. Check workload health, instance restarts, and alerts.
4. Confirm service owner, support boundary, and registered dependencies.
5. Choose a time range near when 503s started, rather than pulling all logs.

A valid log query retrieves only `inventory-api/staging` data and policy-allowed fields, never querying similarly named namespaces.

### 10.3. Step 2 — Correlate Logs and Traces

Suppose a request trace shows:

~~~text
trace req-1047:
  gateway -> inventory-api                     503
  inventory-api -> inventory-db connection      failed
  inventory-api -> pricing-api                  not invoked

application log:
  eventCode=DEPENDENCY_UNAVAILABLE
  dependencyRef=managed-db/inventory-staging
  errorClass=connection-checkout-timeout
  deploymentId=dep-502
~~~

No SQL payloads, customer identifiers, or secrets appear. From this signal, the team prioritizes checking database connectivity and workload identity rather than prematurely requesting logs for every downstream service.

### 10.4. Step 3 — Run Scoped Dependency Checks

The user selects **managed-db/inventory-staging** from the list. The system:

- Verifies the actor belongs to a team authorized to check dependencies in staging.
- Resolves the registered endpoint/network zone; rejects user-entered hostnames.
- Executes the diagnostic within timeout, retry, and egress limits.
- Returns statuses across DNS/TCP/TLS/auth/read-only probe.
- Records `diagnosticRunId` correlated to the deployment and logs.

Suppose DNS, TCP, and TLS pass while auth fails. This narrows the investigation to identity/permissions and **does not automatically imply the database is broken**.

### 10.5. Step 4 — Accountable Diagnosis

If an IAM policy change occurred around the same time, the team can contact the **workload identity owner/platform capability team** via the runbook link. Team inventory remains accountable for application connectivity and config references. Re-issuing grants must follow a separate policy-governed action/approval, never the diagnostic workflow.

After permissions are fixed, the team:

1. Re-runs the connection check with the same probe, producing a new run without logging credentials.
2. Verifies `inventory-api` HTTP smoke tests/SLIs have recovered.
3. Records evidence/logs/traces and the resolving change.
4. Updates incident notes and proposes pre-deploy grant-drift tests.

### 10.6. When Results Point the Other Way

If DNS/TCP/TLS/AUTH all pass while `inventory-api` still returns 503, pivot investigation to:

- Connection pool saturation under heavy load.
- Locked or timing-out queries/transactions.
- New code misusing APIs/drivers.
- Application resource limits, thread pools, or retry logic.
- Another dependency not covered by the probe.

A `PASS` diagnostic only states that the specific probe passed at that moment. **Never stop investigating merely because a screen displays PASS.**

### 10.7. Another Example: `notification-worker` Experiencing Queue Lag

For `notification-worker`, the symptom is rising message processing lag rather than HTTP 503s. The portal should offer:

- Safe logs filtered by consumer group, event code, and message correlation ID.
- Metrics on lag, processing duration, retries, and DLQ.
- Consumer status, partition assignment, broker connectivity, and permission checks.
- Contract-governed read-only schema compatibility/metadata if supported.
- Runbooks distinguishing poison messages, downstream timeouts, rebalances, and quotas.

Never allow **queue purge/replay** through a read-only diagnostic. Handling DLQs requires a separate action with its own permissions, preview, idempotency, data controls, and recovery.

## 11. User Experience: From Raw Data to Responsible Next Steps

### 11.1. A Diagnostic Page Must Answer Four Questions

A well-designed self-service diagnostics page helps developers answer:

1. **What is happening?** Service health, alerts, logs, and recent changes.
2. **Am I looking at the right scope?** Service, environment, time range, runtime/deployment, data scope.
3. **What does the evidence prove—and what doesn't it prove?** PASS/FAIL/INCONCLUSIVE, source, timestamp, and limitations.
4. **What is the safe next step?** Runbook, dependency owner, access request if needed, or a separate contract-bound recovery action.

Avoid cramming every observability tool onto one screen. Use **progressive disclosure**: start with an overview, drill into correlated logs/traces, then run scoped diagnostics. Experienced developers still need deep links to underlying log stores within their permissions.

### 11.2. Sample UI Content Layout

~~~text
Service: inventory-api                   Environment: staging
Owner: team-inventory                     Path: HTTP API
Current release: dep-502                  Incident: none
Data scope: Operational logs (redacted)

Recent symptom
  HTTP 503 rate increased after 09:11 UTC
  Error code: DEPENDENCY_UNAVAILABLE
  Related dependency: managed-db/inventory-staging

Available actions
  [View filtered logs]    [Open trace]    [Check DB connectivity]

Last diagnostic
  diag-441 | COMPLETED | Result: PARTIAL
  DNS: PASS | TCP: PASS | TLS: PASS | AUTH: FAIL
  Vantage: approved-agent/inventory-staging-zone
  Checked: 09:20:12 UTC
  Limitation: No business query was executed

Next steps
  Review workload identity grant via approved workflow
  Contact capability owner if permission remains denied
  Open linked runbook or attach evidence to incident
~~~

Buttons above are **UX illustrations**. When a caller lacks permission to run the DB check, the UI must clearly state “no permission on this dependency” and point to the access workflow; the backend still enforces authorization on direct API calls.

### 11.3. Clearly Distinguishing Unsuccessful States

Never use a single “No data” message for every failure:

| UI State | Interpretation | Next Action |
|---|---|---|
| **No matching events** | Valid query returned zero records in scope | Widen valid time range or adjust filters |
| **Log source unavailable** | Collector/index failed to respond | Check ingestion status and contact platform team |
| **Permission denied** | Caller lacks permission for scope or fields | Request access via valid workflow |
| **Retention expired** | Data aged past retention period | Use another evidence source; do not fabricate data |
| **Query truncated** | Results cut off by budget limit | Narrow filters, paginate, or request authorized export |
| **Diagnostic unsupported** | Runtime/dependency lacks a supported action | Follow runbook or request new capability |
| **Diagnostic inconclusive** | Test lacked sufficient signal | Gather more evidence, verify vantage/agent |

Avoid turning diagnostic-subsystem failures into “application error” conclusions. They are two separate **failure domains** and must be displayed and monitored independently.

### 11.4. Getting Help Without Admin Privileges

When users cannot resolve an issue, a “Request help” action should attach **safe metadata**:

- Service/environment, owner, incident link.
- Diagnostic IDs, states, error codes, and `checkedAt`.
- Deployment/correlation IDs.
- Permission-checked log links; **never paste raw sensitive logs** into public tickets.
- Steps already attempted and unverified items.

This lets support engineers pick up context without forcing developers to paste hundreds of log lines into chat or take screenshots containing sensitive data.

## 12. Security and Correctness Testing for Log Viewing and Diagnostics

Read-only actions can still cause harm if they leak data or serve as an infrastructure pivot. Test **permissions, tenant isolation, target validation, output sanitization, query limits, operations, and outcomes**.

### 12.1. Test Matrix

| Layer | Happy Path | Negative/Failure Test | Expected Evidence |
|---|---|---|---|
| **Authentication** | Verified actor calls API | Missing/expired token, another user's token | 401 or equivalent, no source query |
| **Authorization** | Owning team reads allowed service/env | Another team queries production logs | Denied at broker, zero records leaked |
| **Tenant isolation** | Service ID maps to right index/resource | Tampering with `serviceId`/filter/namespace | Server enforces scope from resource resolver |
| **Data classification** | Redacted logs display properly | Synthetic sensitive fields/secrets | No raw values in UI/API/exports |
| **Time/query limits** | Bounded query succeeds | Large wildcards, over-policy time range | Limited/rejected with clear error code |
| **Pagination** | Cursor returns within scope | Reusing another actor's cursor | Rejected; no cross-tenant records |
| **Injection resistance** | Structured query parsed safely | Malicious query expression, HTML/ANSI log content | Escaped, unexecuted, no bypass |
| **Registered target** | Probes registered dependency | Uncatalogued host/URL/port | Rejected before network execution |
| **Network isolation** | Probe calls only approved destinations | Loopback, metadata endpoint, DNS rebinding/redirect | Egress/target policy blocks |
| **Command handling** | Typed diagnostic adapter | Input containing shell metacharacters | No shell execution; validation fails |
| **Read-only semantics** | Health check causes no mutation | Side-effecting or write-requiring endpoint | Not published/blocked in path |
| **Resource budget** | Probe within timeout and concurrency | High concurrency burst, huge output | Rate-limited/truncated/cancelled without overload |
| **Audit** | Query/probe logs actor/scope/time | Result with secret or missing audit | Action disabled until auditing is complete |
| **Source availability** | Collector/probe agent healthy | Agent timeout, ingestion outage | `INCONCLUSIVE`/`EXECUTOR_UNAVAILABLE` |
| **Correlation** | Result tied to right deployment/time | Deployment changes mid-probe | Records revision/vantage to prevent misattribution |

### 12.2. Priority Negative Tests

1. Developer in **team-orders** opens `inventory-api/staging` logs without a grant → returns **DENIED**, never fetches records just to hide them in the UI.
2. Team inventory has staging log access but changes `environment` to production in the query → backend rejects even if the UI locks the dropdown.
3. User can view logs but lacks **export** permission → download endpoint rejects even with a valid query ID.
4. Log contains HTML/script tags or prompt-like directives → UI renders plain text only, never executes or feeds directives to an executor.
5. Record contains a synthetic/test secret → ingestion/query redaction and exports do not expose it; test multiline and structured fields appropriately.
6. User adds over-budget wildcards/time ranges → query throttled/rejected without degrading the log backend.
7. User passes another team's cursor/query ID → receives no next page.
8. DNS probe requested for an arbitrary hostname outside registered refs → **TARGET_NOT_REGISTERED**.
9. Registered dependency resolves to a blocked IP range → executor refuses to send request and logs policy denial.
10. HTTP endpoint redirects toward a control-plane/metadata endpoint → redirects outside contract are not followed.
11. Caller injects shell fragments into an input field → zero arbitrary shell activity occurs.
12. Database check attempts arbitrary SQL or writes → schema/adapter rejects.
13. Dependency health endpoint stops responding → `TIMEOUT` with source/vantage, never “DB definitely down.”
14. Probe agent is down while app is healthy → **EXECUTOR_UNAVAILABLE**, never marks dependency `FAIL`.
15. Service changes owner or moves resources while request is pending → target and permissions revalidated before execution.
16. Two users spam the same diagnostic → rate limits/budgets and dedupe handle it appropriately.
17. Production log retention expired → reports expiration rather than querying backups or unauthorized sources.
18. Diagnostic output partially fails → `PARTIAL`/`INCONCLUSIVE` state, never judging solely by the first passing step.

Attack or fault-generation tests must run in **authorized, isolated environments**, never scanning real networks or probing unauthorized infrastructure.

### 12.3. Testing Permission Changes Across Ownership and Environment Updates

Permissions change over time. An action might be approved before a service changes teams or before an actor's access is revoked. Verify:

- Permissions on the **target at submission**, plus revalidation when the executor prepares to run when appropriate.
- Tokens/sessions stop granting access once expired or revoked per policy.
- Query cursors/export links are bound to scope, user, and TTL; never broaden access.
- Shared dependencies may have separate owners; service ownership never implies DB ownership.
- Environment labels are insufficient; resolve the real underlying resource identity.

### 12.4. Testing “Do No Harm to the Workload”

A diagnostic must never damage the system under investigation. Test:

- How many connections and requests does a probe open? Are pools/rate limits enforced?
- Does it generate log/metric noise or false alerts?
- When a dependency is saturated, does the diagnostic add dangerous load?
- Are read-only endpoints genuinely side-effect free?
- Do probe sources use dedicated resources isolated from the application?
- Could timeouts/retries trigger amplification or retry storms?

**Sometimes the safest choice is not running a probe** while a dependency is in a severe incident, relying on existing telemetry instead. Encode that rule into eligibility/policy and explain it to developers.

## 13. Operations and Lifecycle of the Diagnostic Capability Itself

### 13.1. The Diagnostic Platform Is Also a Supported Service

The IDP's diagnostic capabilities can fail too. Define the **diagnostic broker's service owner**, on-call, SLOs/SLIs, and incident procedures for:

- API availability and authorization correctness.
- Log query success/error/timeout rates by backend.
- Probe scheduling/queue latency, executor capacity, and cancellations.
- Redaction policy conformance and security incidents.
- Data ingestion freshness, loss/truncation counters.
- Diagnostic version distribution and support windows.
- Audit delivery/completeness.
- Support tickets tied to platform diagnostic failures.

A log backend outage must not be misinterpreted as all applications having zero errors. The portal should display an **observability subsystem** notice during related outages and provide approved support channels.

### 13.2. Every Diagnostic Needs Versioning and a Support Contract

A diagnostic marked **Supported** needs:

1. Clear job description, input/output schemas, target kinds, and environments.
2. Adapters tested across supported runtimes/versions in the support matrix.
3. Appropriate permissions, destination policies, and redaction.
4. Timeouts, retries, rate limits, bounded outputs, and recovery.
5. Positive/negative tests, auditing, and evidence verification.
6. Quickstarts, runbooks, common errors, and a support owner.
7. Versioning, changelogs, deprecation, and client migration guidance on contract changes.

For example, changing a DB check from “TCP connect” to “TLS+auth” changes the meaning of **PASS**. Keeping the same name without announcing the change leads users to miscompare before/after metrics. Version semantics and communicate changes in UI and API.

### 13.3. Incident Mode and Exception Workflows

During incidents, developers/on-call need fast triage without gaining carte blanche to read all customer logs or scan networks. You can provide:

- Deep links from alerts to service logs/traces within verified scope.
- Preset time ranges and filters by deployment/request IDs.
- Pre-approved low-risk diagnostics with short timeouts.
- Audited JIT/incident-scoped access if policy permits.
- Clear escalation to platform/data/security owners for sensitive data.
- Safe evidence recording in incident records without copying credentials.

**Break-glass**, if it exists, must enforce TTL, scope, reason, auditing, and post-use review—never as the default way to debug 503s.

### 13.4. Retention and Data Residency Policies

Log retention, storage location, exportability, and access must comply with organizational and data-subject policies. Never promise infinite log retention. Non-production retention may differ from production and should be surfaced to developers when relevant to diagnostics.

When regional telemetry cannot leave a jurisdiction, the IDP can use **regional brokers/probes** returning sanitized results rather than centralizing raw logs in violation of policy. Specific implementations require sign-off from data/legal/security owners.

## 14. Measuring Diagnostic Experience by User Outcomes

### 14.1. Do Not Confuse View Counts with Troubleshooting Effectiveness

Numbers like “10,000 log queries,” “500 diagnostic runs,” or “80% probes PASS” only measure **activity/output**. A user running 20 fruitless probes has a worse experience than someone getting one accurate piece of evidence that points to the right next step.

Choose job-based outcomes:

| Metric | Suggested Definition | Notes |
|---|---|---|
| **Time to relevant evidence** | From triage start to finding useful log/trace/diagnostic | Requires task studies to validate “useful” |
| **Time to isolate failure domain** | From alert to identifying the right layer/service/owner | Not always identical to final root cause |
| **Self-service diagnostic completion** | Share of triage jobs reaching DoD without operator log/probe retrieval | Segment by incident type and permissions |
| **Correct next-action rate** | Users picking the right next step in tested scenarios | Measurable via task studies, not clicks alone |
| **Unauthorized requests blocked** | Permission/policy denials by reason | Assesses security and permission friction |
| **Inconclusive rate** | Probes lacking data/vantage or unable to conclude | Often signals telemetry/contract gaps |
| **Log query quality** | Query latency, errors, truncation, empty results, permission mismatches | Not equal to task success |
| **Diagnostic executor reliability** | Queue wait, timeouts, agent failures | Platform quality |
| **Sensitive data exposure** | Data leak incidents or policy violations | Top-priority guardrail, never traded off |
| **Support-assisted diagnosis** | Share of jobs needing operators to pull logs or run checks | Drives self-service improvements |
| **Developer confidence** | Do users understand results, limits, and next steps? | Task-based interviews/surveys |

**Never optimize to maximize the diagnostic PASS rate:** in real systems, a failing check is valuable when it pinpoints a real fault and leads to safe recovery. Optimize for **delivering trustworthy, actionable conclusions**, not “all-green screens.”

### 14.2. Numerator and Denominator Definitions

~~~text
self_service_diagnosis_rate =
  valid_triage_jobs_reaching_verified_investigation_outcome_without_operator_assistance
  / valid_triage_jobs_with_full_observation_window

time_to_relevant_evidence =
  time_user_identifies_useful_evidence
  - triage_job_start_time

inconclusive_diagnostic_rate =
  completed_diagnostic_runs_lacking_reliable_conclusion
  / valid_diagnostic_runs_with_full_observation_window
~~~

Depending on the incident, the exact moment “useful evidence” is found may not be automatically logged. Use task studies, incident reviews, or journey-linked feedback within privacy rules instead of guessing that opening a log equals success. When data is missing, state **UNKNOWN** or measurement limits.

### 14.3. Hypothetical Evaluation Example

Suppose 80 valid triage jobs occurred in a period with full observation windows. Data is entirely **hypothetical**:

| Outcome | Job Count |
|---|---:|
| Self-found evidence and isolated right failure domain | 46 |
| Completed, but required platform/SRE access assistance | 18 |
| Failed to isolate within observation window | 16 |
| **Total** | **80** |

Investigation completion rate is (46 + 18) / 80 = **80%**. Self-service rate is 46 / 80 = **57.5%**. That 80% does not mean 80% of incidents were fixed: this metric measures **isolation and evidence**, not full service recovery.

A dashboard showing “96% of diagnostic HTTP requests returned 2xx” cannot replace the table above, since 2xx may only mean a valid request. Separate execution completion, probe PASS/FAIL, and user diagnostic success.

### 14.4. Qualitative Feedback

Interview/task-study prompts:

- When an alert fires, do you know how to **pick the right service and environment**?
- Do log filters and timestamps help you find the needed events?
- When results are empty, can you tell **no events from missing permissions or source outages**?
- Do diagnostic results clearly state **which layer passed and from which vantage point**?
- Do you know who owns a dependency and how to request appropriate permissions?
- Have you had to ask a platform engineer for logs simply because the UI lacked the right filter?
- Do you feel confident the logs you view do not expose out-of-scope sensitive data?

Analyze at the journey/cohort level and respect privacy. Never use individual failed query counts to judge developer competence.

## 15. Roadmap for Rolling Out Self-Service Log/Diagnostic Capabilities

### Phase 1 — Choose Jobs and Define Scope

1. Collect top triage tickets and requests for log access.
2. Pick a suitable path/service reference, e.g., staging HTTP APIs.
3. Classify log data by sensitivity and retention.
4. Publish service/dependency ownership and runtime metadata in the catalog.
5. Pick a few low-risk diagnostics: deployment health, config diff, registered DNS/TLS checks.
6. Write DoDs around finding evidence and determining next actions.

**Deliverable:** user journeys, log access policies, and owned diagnostic definitions.

### Phase 2 — Connect Authorization and Data Sources

1. Integrate SSO/identity and verify team ownership/resource refs.
2. Build a query broker with server-enforced scope, field redaction, and time/query budgets.
3. Link the catalog to logs/traces/metrics/deployment history.
4. Create an action registry with typed schemas, registered dependency refs, and support scope.
5. Build an isolated executor with egress/SSRF controls, timeouts/rate limits, and auditing.
6. Standardize structured results/evidence refs and error messages.

**Deliverable:** sandbox viewer/probes verified for authorization and scope enforcement.

### Phase 3 — Test Boundaries and Experience

1. Run positive/negative tests across teams, environments, and data classifications.
2. Test redaction, log injection, query budgets, export permissions, and cursor scoping.
3. Test unregistered dependencies, redirects, DNS/target changes, and executor failures.
4. Test log backend outages, missing data, truncated queries, and timeouts.
5. Run task studies: can users locate the right logs and interpret results accurately?
6. Write runbooks, support boundaries, documented limitations, and incident escalation paths.

**Deliverable:** test evidence and per-environment Supported/Preview decisions.

### Phase 4 — Controlled Expansion and Outcome Measurement

1. Roll out to a cohort of teams/services with clear permissions.
2. Monitor access, audits, data exposure incidents, and query budgets.
3. Measure time to relevant evidence, self-service diagnosis, and support-assisted cases.
4. Add capability-specific dependency checks with support owners.
5. Improve log correlation, error messages, and runbooks from feedback.
6. Version schemas and publish deprecations/migrations when diagnostic behavior changes.
7. Review production/JIT access based on policy and evidence—never auto-expand.

**Deliverable:** a reliable day-2 self-service capability with a full product lifecycle.

## 16. Anti-Patterns and Alternatives

| Anti-Pattern | Impact | Alternative |
|---|---|---|
| “Give developers `kubectl logs` across all namespaces” | Leaks other teams'/tenants' data | Catalog-scoped log queries with auth and redaction |
| Portal only hides buttons by role | Backend API/queries remain exposed | Enforce permissions at query/adapter and data store |
| Querying logs by user-entered index name | Can escape tenant scope | Server resolves index/resource from service ID |
| Unlimited time ranges and regexes | Overloads storage/query clusters | Budgets, pagination, timeouts, rate limits |
| Treating zero logs as healthy app | Misses collector/retention/permission errors | Distinguish no events from source unavailable |
| Redacting secrets only in UI | Raw API/exports still leak | Block/redact at source, ingestion, query, and export |
| Pasting raw logs into public tickets | Leaks sensitive data | Permissioned links and sanitized evidence metadata |
| Letting log text drive automated actions | Prompt/log injection, erroneous actions | Treat logs as untrusted data; human/policy gates |
| Diagnostic accepts arbitrary shell commands | Command injection, privilege escalation | Typed action catalog with constrained adapters |
| Diagnostic accepts arbitrary URL/port | SSRF, metadata access, network scans | Registered dependency refs + egress policy |
| Health check has write permissions | Causes production side effects | Certified read-only capability-specific probes |
| Using control-plane probes to infer pod reachability | Wrong vantage point/network | State vantage point and probe from matching zone |
| Reporting TCP PASS as “DB healthy” | Skips TLS/auth/query checks | Layered results and explicit limitations |
| Treating diagnostic API 200 as dependency PASS | Conflates workflow with test outcome | Separate operation state from check result |
| Blaming agent timeouts on dependency downtime | Wrong failure domain | `EXECUTOR_UNAVAILABLE`/`TIMEOUT`/`INCONCLUSIVE` |
| Infinite probe retries when DB is saturated | Further degrades dependency | Bounded rate/timeouts and incident-aware eligibility |
| Unowned dependencies | No clear escalation path | Catalog dependency graph and support boundaries |
| Counting log views as success | Developers still fail to find root causes | Measure time to evidence and self-service diagnosis |
| JIT access without TTL/audit | Lingering access, poor traceability | Scoped access, TTL, justification, post-use review |

## 17. Implementation Checklist for Logs, Diagnostics, and Dependency Checks

### Needs and Navigation

- [ ] Clearly defined jobs-to-be-done: viewing evidence, isolating faults, or checking dependencies.
- [ ] Catalog records owners, workload types, environments, and registered dependency refs.
- [ ] Service/deployment/runtime IDs resolve from authoritative sources.
- [ ] Users clearly see active service, environment, time range, and current permissions.
- [ ] Logs/traces/metrics/deployment timelines share consistent links and correlation keys.
- [ ] UI distinguishes no events, denied, timeout, inconclusive, and source unavailable.

### Permissions and Data Protection

- [ ] Authn/authz enforced at backend/query/adapter, not just portal.
- [ ] Policies evaluate actor, team, service, environment, sensitivity, and specific action.
- [ ] Log queries are server-scoped; cursors/query IDs cannot cross tenants.
- [ ] Log messages are treated as untrusted data and escaped on render.
- [ ] Redaction, retention, data classification, and leak tests are in place.
- [ ] Export is a separate permission with bounded scope/TTL and auditing when enabled.
- [ ] No plaintext credentials, tokens, or sensitive payloads in outputs/history.
- [ ] Break-glass/JIT access (if any) enforces scope, TTL, justification, and post-use review.

### Diagnostics and Dependencies

- [ ] Typed diagnostic ID/version, schema, and support owner exist.
- [ ] Targets are registered dependency references, never arbitrary hosts/URLs.
- [ ] Executor enforces network egress, identity, timeout, rate, and output budgets.
- [ ] No arbitrary shell, arbitrary SQL, or out-of-contract side-effecting endpoints.
- [ ] SSRF, unexpected redirects/destination changes, and command injection are mitigated.
- [ ] Results state vantage point, `checkedAt`, per-layer statuses, and limitations.
- [ ] Distinguishes workflow `COMPLETED` from diagnostic `PASS`/`FAIL`.
- [ ] Supports partial/inconclusive/agent-unavailable states and linked runbooks.
- [ ] Positive/negative/failure tests run in authorized environments.
- [ ] Probes do not add dangerous load to struggling dependencies.

### Product Maintenance and Outcome Measurement

- [ ] Support matrix covers runtime, environment, and data classification.
- [ ] Operation/query history records actor, scope, and error codes.
- [ ] Runbooks and docs are verified against diagnostic versions.
- [ ] Availability/latency of the log broker and diagnostic executor are monitored.
- [ ] Measures self-service diagnosis, time to evidence, support-assisted rate, and data risk.
- [ ] Owner reviews incomplete triage jobs to remove friction.
- [ ] Versioning, deprecation, and migration rules exist for schemas and actions.
- [ ] Unknown data limits and confidence bounds are published.

## 18. Practical Exercises and Self-Check Questions

### Exercise A — Designing a Permissioned Log Viewer

An IDP hosts **inventory-api** and **billing-api** in the same cluster for two different teams. `inventory-api` logs occasionally contain a masked customer reference; `billing-api` handles more sensitive data. An `inventory-team` developer wants to view staging errors.

Design:

1. Service/environment/owner resolution when opening the viewer.
2. Rules permitting/denying `billing-api` and production logs.
3. Field redaction at ingestion, query, and UI; which fields must never be exported.
4. Filters, time range, pagination, query budgets, and truncated-response handling.
5. Missing logs vs. permission denied states.
6. View vs. export permissions and auditing.
7. Tests for tenant isolation, log injection, and synthetic secrets.

**Passing criteria:** a user-modified URL, cursor, or filter cannot read unauthorized data.

### Exercise B — Writing a Diagnostic Contract for an HTTP Dependency

`inventory-api` calls **pricing-api** and is hitting timeouts. Write a diagnostic definition covering:

- Registered dependency reference and owner.
- Input schema (probe profile) rejecting arbitrary URLs.
- Production permissions and time/frequency limits.
- Probe vantage point matching `inventory-api`'s network path.
- DNS/TLS/HTTP checks, redirect blocking, and response body limits.
- `PASS`, `FAIL`, `TIMEOUT`, `INCONCLUSIVE`, and `EXECUTOR_UNAVAILABLE` semantics.
- Output with `checkedAt`/`vantagePoint`/`evidenceRef`/`nextActions`.
- Negative tests against SSRF, DNS destination shifts, and unauthorized actors.

### Exercise C — Investigating Database Connectivity

An app returns HTTP 503. The diagnostic returns:

~~~text
DNS: PASS
TCP connect: PASS
TLS: PASS
Authentication: FAIL
Read-only query: NOT_TESTED
Vantage point: managed agent in application network
CheckedAt: 2026-12-01T09:20:12Z
~~~

Answer:

1. Which layers have been partially ruled out, and what cannot yet be concluded?
2. Should you declare the database down? Why or why not?
3. What evidence about workload identity, policy changes, and deployments is needed next?
4. How do you suggest next steps **without granting database admin**?
5. Why should you never bypass TLS or print credentials to logs?
6. What criteria verify the business service has recovered?

### Exercise D — Diagnosing Queue Lag Within Permissions

A queue worker shows rising lag, consumer errors, and a growing DLQ. The team wants to run diagnostics and then purge the entire DLQ.

Distinguish:

- **Read-only diagnostics** suitable for self-service.
- State-changing operations requiring separate contracts and approvals.
- Signals separating broker issues, consumer overload, and poison messages.
- Permission controls when a queue is shared across services.
- When a diagnostic should return `PARTIAL` or `INCONCLUSIVE`.
- How to attach support owners and runbooks so “view logs” never turns into “purge queue.”

### Exercise E — Analyzing Outcome Data

Suppose 80 valid triage jobs occurred with full observation windows: 46 were isolated by developers themselves, 18 required SRE/platform retrieval or probes, and 16 failed to isolate the failure domain. The dashboard shows 600 log queries and 120 diagnostic runs.

Calculate:

- Overall diagnostic completion rate.
- Self-diagnosis rate.
- Manual-assisted and incomplete rates.
- Why 600 queries and 120 runs cannot replace these metrics.
- Three reasons self-service could be low despite a working diagnostic API.
- An experiment to improve time to relevant evidence without weakening permissions or redaction.

*Hint:* 64/80 = **80%** jobs isolated the failure domain, 46/80 = **57.5%** self-service, 18/80 = **22.5%** assisted, 16/80 = **20%** incomplete.

### Self-Check Questions

1. Why does reading logs also require authorization and auditing?
2. How does a log viewer differ from full access to the log backend?
3. Why does the service catalog not replace query-time authorization?
4. When does seeing zero log records fail to prove zero errors?
5. Why must log export be a separate permission from viewing?
6. Is frontend redaction enough to prevent API secret leaks?
7. Why must log messages be treated as untrusted data?
8. How does a diagnostic action catalog differ from arbitrary shell commands?
9. Why must dependency references be registered before running probes?
10. How can SSRF and DNS rebinding impact a diagnostic API?
11. Does passing TCP connect mean database authentication passes?
12. Why must vantage point be recorded in dependency check outputs?
13. When can a diagnostic workflow be `COMPLETED` while the diagnostic result is `FAIL`?
14. When should the system report `INCONCLUSIVE` instead of `FAIL`?
15. What must cross-tenant log viewing tests verify across both queries and cursors?
16. How do you investigate queue lag without granting purge/replay permissions?
17. Why is log query volume not a measure of developer outcomes?
18. Which fields help responders correlate error logs with deployments and incidents?

**Passing criteria:** designs connect **right actor → right service/environment → right data/target → bounded checks → sourced evidence with limitations → responsible next action**.

## Conclusion

**Enabling permissioned log viewing, diagnostics, and dependency checks** is an essential pillar of **Self-Service Operations** in an Internal Developer Platform. Developers need to gather evidence, correlate errors with releases, and isolate failing dependencies—yet **do not need and should not routinely receive admin access, arbitrary shells, network scanning, or unrestricted log visibility**.

A trustworthy IDP connects the service catalog and identity to resolve accurate targets; runs a log query broker enforcing scoping, redaction, retention, and auditing; exposes typed diagnostics with allowlists, timeouts, and execution budgets; and reports clear DNS/TCP/TLS/auth/application checks with vantage point, timestamps, and confidence bounds. When data is insufficient, the system reports **INCONCLUSIVE** rather than creating a false sense of security.

Product value lies in enabling developers to **self-isolate root causes and pick safe next actions** with fewer manual tickets, while safeguarding data, preserving tenant isolation, and keeping the whole platform supportable long-term.
