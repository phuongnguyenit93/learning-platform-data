# Contain Affected Endpoint: Isolating Affected Endpoints to Block Injection in Incident Response

> **Chapter:** Incident response  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — understand and prevent untrusted data from being interpreted as SQL/NoSQL, OS commands, LDAP, XPath, templates, HTML/JavaScript, AI tool calls, or other syntax.  
> **Topic:** *Contain affected endpoint* — bring the affected entry point into a safe state, limit ongoing exploitation, reduce cascading impact, and preserve investigative capability before performing a root-cause fix.  
> **Scope Note:** All example commands, source code, addresses, and metrics are hypothetical within an environment owned and authorized by the operations team. Do not use them as proof that a real system is safe; verify against the exact gateway, framework, deployment, and dependency versions. Do not treat blocking a single URL as isolating the entire vulnerability if equivalent call paths remain.

## Learning Objectives

After this lesson, you can:

1. Distinguish **containment**, **triage**, **eradication/remediation**, **recovery**, and **post-incident learning** when injection is detected at an endpoint.
2. Identify the *affected endpoint* by its exact **operation/capability + sink + every path reaching it**, rather than only by the URL seen in a report.
3. Select emergency measures based on risk level: blocking the entire route, blocking a method, disabling the feature, narrowing privileges, read-only mode, WAF/gateway rules, stopping tools/workers, restricting network egress, or isolating workloads.
4. Design **fail-closed kill switches/feature flags** and enforcement mechanisms at the gateway, app, async consumer, and backend resource boundary.
5. Ensure temporary measures do not erase evidence, blind detection, open alternate endpoints, or cause unintended side effects.
6. Coordinate incident commander, security, application, SRE/platform, data owner, IAM, communications, and legal teams according to impact severity.
7. Use middleware/gateway/route control examples safely, determine coverage, and write validation tests with expected denied/allowed states.
8. Check propagation of data/commands across queues, caches, cron jobs, third-party APIs, RAG content, and output surfaces.
9. Establish verifiable criteria to confirm **containment achieved**, post-containment monitoring, recovery conditions, and verifiable rollback.
10. Accurately report the difference between *attempt*, *vulnerable code path*, *confirmed unauthorized effect*, and *unknown scope*.

## 1. What Is Containment and Why Must It Happen Before a Complete Fix?

**Containment** is the set of actions that reduce or eliminate the **ability to continue exploiting** a suspected or confirmed application entry point that allows untrusted data to cross a syntax/privilege boundary. Containment does not necessarily patch the source of the flaw. It moves risk from "accessible/actively causing harm" to "blocked, restricted, isolated, or monitored with clear guardrails" while investigating and preparing a tested fix.

For example, a product search endpoint receives `q` from the query string and concatenates it directly into SQL:

```python
# DANGEROUS BUG: illustrates root cause, never use in production.
sql = "SELECT id FROM products WHERE name = '" + user_q + "'"
```

Upon discovery, changing `q`'s validation regex to reject single quotes **is not** reliable containment: there may be encodings, another endpoint using the same repository, or legitimate data containing quotes. A safer emergency measure may be to **disable the affected search operation** at the gateway/app and block all equivalent paths, then fix the repository using **value parameter binding** and test thoroughly before reopening.

### 1.1. Easily Confused Phases

| Phase | Objective | Example |
|---|---|---|
| Detection | Receive signal of a problem | SQL error alert, security researcher report |
| Triage | Assess credibility, impact, urgency | Does query concatenation on public route have DB write access? |
| **Containment** | Block ongoing harm paths | Disable route/operation, block privileged tool, isolate worker |
| Eradication | Remove root cause and persistence | Replace SQL concat with prepared statements, fix authz |
| Recovery | Return to controlled operation | Staged rollout with gates and monitoring |
| Lessons learned | Reduce recurrence probability | Static checks, regression tests, code review, runbooks |

Phases can run in parallel, but an obvious risk-reduction measure must not be delayed just to wait for root cause analysis to finish. At the same time, do not destroy evidence when shutting down a service.

### 1.2. An Endpoint Differs From a URL

A business capability can be reached via:

- HTTP `GET /api/search`, `POST /api/search`, older API version endpoints.
- GraphQL queries/mutations and batching/persisted operations.
- gRPC methods, WebSocket messages, mobile/private APIs.
- Admin/support consoles sharing the same service/repository.
- Async jobs or queue consumers created by the endpoint prior to disabling.
- Scheduled tasks, export/report workflows, and internal service calls.
- Feature flag variants by region/tenant, blue-green deployments.
- Cached edge responses or content already written to other systems.

Blocking `/api/search` at one ingress does not guarantee the **repository sink** cannot still be invoked from another path.

### 1.3. Containment Must State What Can Be Proven

Do not report "injection fixed" when you have only enabled a rule. A better status:

> "Disabled operation X at both traffic-serving ingresses and at the application guard; in-scope test requests receive 503/403 per policy without writing data or creating jobs. Still verifying queue consumers and older endpoint versions."

This is a statement with scope, evidence, and explicit unknowns. Do not treat a single HTTP 403/404/503 as absolute proof if another middleware could return it while the sink still gets invoked asynchronously.

## 2. Threat Model for an Affected Endpoint

### 2.1. Source, Parser, Sink, and Side Effects

```mermaid
flowchart TD
    A["HTTP / GraphQL / gRPC / webhook"] --> B["Gateway / WAF / router"]
    B --> C["Parser & validation"]
    C --> D["Application service / authorization"]
    D --> E["Repository / template / process / AI tool"]
    E --> F["DB / filesystem / egress / browser / queue"]
    D --> G["Async outbox or background job"]
    G --> H["Worker / external sink"]
    I["Containment controls"] -.-> B
    I -.-> D
    I -.-> E
    I -.-> H
```

A containment plan must answer: **from where else can an attacker reach the sink, with what privileges, and causing what side effects?** If the sink sits in a background worker, an API returning "blocked" can still be too late for existing jobs.

### 2.2. Common Injection Types and Consequences

| Type | Boundary crossing path | Consequences to check |
|---|---|---|
| SQL injection | Raw value becomes SQL query structure | Read/modify/delete DB, tenant bypass, error disclosure |
| NoSQL injection | JSON/form object becomes operator/filter | Filter bypass, viewing unauthorized data |
| OS command injection | Input becomes dangerous shell source/arguments | Process execution, FS/network access |
| LDAP/XPath injection | Value becomes filter/expression | Condition bypass, out-of-scope queries |
| SSTI/expression | Text becomes template/expression source | Data access/code execution per engine |
| XSS/HTML injection | Text becomes DOM/script markup | Client-side session/user action/data disclosure |
| Log injection | Input breaks log structure | Loss of evidence/alert integrity |
| CSV/formula injection | Export cell becomes spreadsheet formula | Unintended behavior when opening file |
| Prompt injection | Untrusted content becomes agent instructions/tool calls | Workflow hijack, exfiltration, tool misuse |
| URL/SSRF-related | Remote string becomes fetch destination | Server calls internal/unapproved endpoints |
| Path/file injection | Untrusted filename/path becomes resource identity | Unauthorized file read/write, traversal |

Do not infer "successfully exploited" solely from seeing a marker. Assess **reachable vulnerable sink + observable effects** based on evidence.

### 2.3. Distinguishing 4 Evidence Levels

1. **Signal:** alert, WAF match, parser/query error, or report.
2. **Vulnerable code path:** verified that data can become syntax when reaching the sink.
3. **Confirmed exploit effect:** logs/DB changes/tool/network evidence indicates an out-of-policy action actually occurred.
4. **Impact scope:** specific resources/tenants, timeframe, privileges, and data affected (may still be unknown).

Level 1 does not automatically imply Level 3. Conversely, when Level 2 shows a public endpoint is potentially dangerous, containment may need deployment **before** Level 3 is confirmed.

## 3. Deciding Urgency and Isolation Priority

### 3.1. Evaluation Factors

- Is the endpoint public or only accessible via a trusted network? "Internal" does not automatically mean safe.
- Is there authentication/authorization, and what privileges are needed to invoke it?
- Does the sink have read-only, DB write, file/process execution, or network egress capabilities?
- Is there tenant/resource isolation that could be bypassed?
- Is there evidence of exploitation, traffic anomalies, or recent IOCs?
- Number of users/tenants/dependencies sharing the sink.
- Likelihood of continued attacker exploitation, automated scanning, and lateral movement.
- Which data could be exposed, altered, or deleted?
- Can risk be reduced via a feature-level guard without halting core business?
- Does blocking the endpoint break emergency/critical functionality or cause other safety consequences?

### 3.2. Reference Priority Table

| Situation | Containment priority | Reference actions |
|---|---|---|
| Public endpoint → arbitrary command/process | Very high | Disable route/operation, isolate worker/egress, check credentials |
| Anonymous SQL injection → DB write/tenant bypass | Very high | Deny operation at multiple layers, DB least privilege, monitor data |
| Privileged admin endpoint with SSTI | High, consider credentials/roles | Restrict operation/admin access, isolate renderer |
| Stored XSS on admin dashboard | High per impact/surface | Disable vulnerable view/raw renderer, quarantine content |
| Reflected XSS on low-sensitivity route | Depends on impact | Safe output fallback/disable rendering + browser tests |
| Injection warning where route does not reach sink | Needs verification | Conservative guard, controlled triage, monitor |
| CSV formula on export file | Depends on recipients and privileges | Disable affected export/replace with XLSX typed text, revoke artifacts |
| Remote prompt injection in tool results | Per tool capabilities | Read-only mode, deny high-risk tools/egress, quarantine source |

Exact priority must align with the organization's severity policy and actual evidence. No table replaces the incident commander or data owner when deciding to take a service offline.

### 3.3. Rapid Selection Principles

- **Unknown scope, high consequence:** prioritize broader controlled blocking while rapidly reviewing side effects.
- **Exact sink and operation isolated:** block narrowly at the capability without taking down unrelated endpoints.
- **Guard bypassable via another path:** add a protective layer closer to the sink or disable the shared component.
- **Cannot verify rule immediately:** choose a fail-safe state for the affected capability, avoiding "rule applied" while traffic still reaches the backend.
- **Blocking causes major disruption:** use degraded/read-only/approval-gating mode if trust boundaries can be demonstrably preserved.

## 4. Organizing the Incident Bridge and Change Authority

### 4.1. Role Assignment

| Role | Containment responsibility |
|---|---|
| Incident commander | Confirm objectives, priorities, and decision log |
| Security/IR analyst | Evidence, exploitability, detection, impact hypotheses |
| Application owner | Route/service/sink mapping, feature gates, app-level changes |
| SRE/platform | Ingress/WAF/load balancer, rollout, network policies, metrics |
| DB/data owner | DB permissions, audit, snapshots/backups, integrity checks |
| IAM/secrets owner | Scope of tokens/keys, rotate if evidence warrants |
| Queue/worker owner | Pause consumers, quarantine/replay/idempotency |
| Support/comms | Communicate degraded features, status, and customer notices if needed |
| Privacy/legal/compliance | Notification obligations and record preservation per policy |
| Reviewer | Verify containment tests and rollback/recovery conditions |

In small teams, one person may hold multiple roles, but **decisions and evidence must be logged** so "proposed" is never confused with "deployed."

### 4.2. Objectives in the Response Session

A short brief should contain:
- Incident ID and timestamp (UTC, explicit timezone).
- Affected business operation/route/method/versions.
- Suspected injection type, sink, and capability.
- Risk to users/tenants/data; evidence level and unknowns.
- Containment strategy, owner, and rollback path.
- Expected user-facing behavior/status.
- Validation probes, metrics, and side-effect checks.
- Consumers/caches/replicas/regions needing inspection.
- Next review window and responsible owner.

### 4.3. Do Not Change Config Without Rollback and Verification

In an emergency, changes may execute rapidly under authorized break-glass procedures, but still record:
- Who made the change, when, and on which control plane.
- Before/after policy (redacted diff).
- Deployment regions/clusters and propagation status.
- How to test against a test tenant/fixture.
- How to restore if the rule blocks unintended traffic.

Do not arbitrarily run SQL to delete logs, rotate all keys, or delete jobs just to make a dashboard look "clean."

## 5. Scoping: Endpoint, Operation, Sink, and Data

### 5.1. Building a Source-to-Sink Table

| Field | Hypothetical example |
|---|---|
| Entry | `POST /api/v2/reports/export` |
| Actor | Authenticated analyst, tenant-scoped |
| Parser | JSON body, validated DTO |
| Service | `ExportReportService` |
| Sink | SQL dynamic sort + CSV exporter |
| Async path | Outbox → queue → export worker |
| Output | Downloaded CSV from object store |
| Affected versions | Deployment A/B to be verified |
| Alternate entries | GraphQL export mutation, admin batch job |
| Proposed containment | Disable export at app + stop queue consumer + revoke new links |
| Expected behavior | Controlled 503/FEATURE_DISABLED; no new job or artifact |
| Verification | Test actor, DB/outbox, queue, storage, access logs |

### 5.2. Every Path Calling the Same Sink Must Be Accounted For

A vulnerable repository `searchWithRawWhere` may be called from public search, report export, admin lookup, and scheduled tasks. Blocking only the public route leaves the vulnerability reachable elsewhere. Useful approach:

1. Group code paths by **service method/DB query builder/process adapter**.
2. Map all entrypoints and calling permissions.
3. Prefer disabling the **operation** at a common service guard when possible.
4. Block at ingress as an additional emergency layer, not the sole rule.
5. Check already-enqueued background messages and internal callers.
6. Keep unverified paths marked **unknown**; never silently mark them safe.

### 5.3. HTTP Route Is Insufficient for GraphQL and Batching

GraphQL typically shares a single HTTP endpoint `/graphql`, yet exposes many operations with distinct fields/mutations. Blocking the whole URL can cause broad impact; blocking by operation/resolver/schema permission may be more suitable **if proven non-bypassable via aliases, fragments, persisted queries, or batched requests**.

If coverage is uncertain, temporarily disable the shared mutation capability or the appropriate handler. Do not use regex matching query text as the sole containment when the GraphQL parser allows multiple representations.

### 5.4. Serving Versions/Regions/Tenants

A deployment may have:
- Blue/green or canary pods running different code.
- API v1/v2 with differently named routes.
- Regions with different ingress/WAF policies.
- Mobile SDKs calling legacy endpoints.
- Internal admin UI routed via a private load balancer.
- Feature flags applied to only one tenant or user group.
- CDN caches bypassing origin or serving stale responses.

Seeing `enabled=false` in a config database does not prove all replicas received the flag; **measure propagation and test every traffic-serving path**.

### 5.5. Caution With Maintenance/Healthcheck Paths

When blocking broadly, keep health/readiness endpoints working for active workloads so SREs can distinguish valid disabling from an outage. Do not let a client-supplied "maintenance bypass header" become a backdoor; if break-glass access is needed, authenticate it server-side and audit it.

## 6. Containment Strategies: From Narrow to Broad

There is no single "block injection" button for every incident. Choose the **right control point**, safety level, and measurability.

| Strategy | When suitable | Risks/drawbacks to handle |
|---|---|---|
| Disable endpoint at ingress | Single public route with clear flaw | Internal traffic, alternate routes, unpatched regions |
| Disable operation at app/service | Multiple routes share the same capability | Needs deploy/flag propagation and guard tests |
| Disable write action only | Read path verified safe | Read path might still leak; do not assume safe |
| Read-only/degraded mode | Preserve UI and safe queries | Non-DB side effects may still occur |
| Block one GraphQL mutation | Only a specific mutation is affected | Aliases/fragments/batching/persisted queries |
| Limit service account privileges | DB/FS/external API sink has broad rights | May break legitimate workflows; needs break-glass |
| Restrict egress/network | Command/prompt/SSRF exfiltration risk | Internal DNS/sidecar bypass, business integrations |
| Temporarily pause queue consumer | Background worker risks continuing execution | Backlog, TTL, retries, DLQ, lost work |
| Quarantine documents/outputs | Stored XSS, template/LLM injection | Old caches/artifacts may still be accessible |
| WAF virtual patch | Need immediate reduction in attack attempts | Bypasses, false positives; does not replace root fix |
| Throttle/rate limit | High-volume exploitation traffic, DoS | Does not stop a single successful exploit request |
| Isolate workload/namespace | Suspected execution or compromise | Must preserve forensics and check secrets/egress |

**The goal is blocking the ability to cause unauthorized effects**, not merely reducing request counts visible on a dashboard.

### 6.1. Usually Sensible Priority Order

1. Block or disable the **dangerous business operation** wherever controllable.
2. Place controls **close to the sink** when multiple entrypoints can bypass the gateway.
3. Simultaneously block ingress/public exposure to cut traffic.
4. Pause/quarantine pending async jobs capable of continuing harm.
5. Limit DB/process/network/file privileges according to blast radius.
6. Preserve logs, forensic artifacts, alerts, and a safe health/incident control path.
7. Measure side effects after changes; until coverage is proven, keep status as **partially** contained, not fully.

Ordering can shift with urgency. For instance, command injection leading to RCE may require isolating workloads and egress before deploying a new application build.

### 6.2. Temporary Measures Must Have Expiry and Owner

WAF rules, IP blocks, emergency configs, and feature flags all need:
- Incident ID and reason.
- Owner/approver.
- Applied time and expiry/review date.
- Scope of route/method/tenant/region.
- Test evidence.
- Removal plan after the root fix.

An unmanaged "temporary" rule can cause an outage months later or create a false sense of security.

## 7. Emergency Blocking at the Gateway/Reverse Proxy

### 7.1. Advantages and Limitations

Gateways can block **before the application parses the request**, reducing CPU/DB load and stopping many requests from reaching the sink. However:

- Internal services or private load balancers may bypass this gateway.
- Header/path normalization between proxy and app may differ.
- GraphQL operations do not map 1:1 to a single URL.
- CDN caches may serve stale content without hitting the origin.
- Multiple ingresses/regions may have unsynchronized configs.
- WebSocket/gRPC/HTTP/2 paths may require separate policies.

Gateways should be a **complementary layer** to application-level guards when scope is unclear.

### 7.2. Example NGINX Deny for a Specific Route

Suppose `POST /api/v2/reports/export` is disabled completely at an **organization-owned NGINX ingress**. Conceptual config example:

```nginx
# Example configuration: must be integrated into the actual server block
# and verified for route/method/host/region before deployment.
location = /api/v2/reports/export {
    add_header Cache-Control "no-store" always;
    add_header X-Content-Type-Options "nosniff" always;
    default_type application/json;
    return 503 '{"error":"FEATURE_TEMPORARILY_DISABLED"}';
}
```

This snippet blocks **only the exact matched path** per NGINX semantics and the containing host/server block. It **does not prove** variants like trailing slashes, case differences, encoded separators, gateway URL rewrites, GraphQL/export v1, or private ingresses are blocked.

**Before deploying:** review NGINX location precedence against existing locations, rewrite rules, route normalizations, config reload/canary behavior, public/internal hostnames, and expected responses. Never copy a single `location` block and claim the whole system is protected.

### 7.3. Tests Must Distinguish Gateway and Application

| Test | What to verify |
|---|---|
| Affected exact route and method | Controlled 503, does not reach upstream |
| Route with valid/unusual query | Match is not accidentally skipped |
| Trailing slash / version alias | Within scope, no bypass |
| Encoded/path normalization variants | Gateway/backend agree |
| An internal bypass path | Application guard still denies |
| An unrelated route | Operates normally |
| Multi-region ingress | Policy deployed across all regions |
| Repeated requests | Does not call DB/outbox/worker |
| HTTP caches/CDN | Does not serve stale sensitive artifacts |
| Error response | No stack traces, SQL, or secrets |

### 7.4. Blocking by Method

If only `POST` is dangerous, `GET` may be kept if verified to cause no side effects/data leaks. However, **HTTP method is not business authorization**: a `GET` might still perform writes due to a bug, or a `POST` might be read-only. Block based on **actual operation**, not assumptions from method names.

### 7.5. Do Not Treat IP/Rate Blocking as Remediation

A SQL injection can succeed in a single request. Rate limits, geo-filters, CAPTCHA, or IP denylists reduce volume but do not prevent the sink from interpreting data as SQL. Do not report "contained" merely because request rates dropped without blocking the vulnerable operation.

## 8. Application-Level Kill Switch: Block Before Business Side Effects

### 8.1. Blocking Points Must Precede Potentially Harmful Operations

Place guards before:
- Repository queries/DB writes.
- Queue publishing.
- Process spawning.
- External HTTP/email calls.
- Template compilation/HTML responses containing input.
- LLM/tool actions.
- File creation/download token issuance.

If a feature flag only blocks the response **after** the service already enqueued a job, containment fails even if the client receives 503.

### 8.2. Express.js: Explicit Route Guard

Illustrative example using **operator-owned configuration**, never taking flags from the client. An app can apply middleware at the route and a common service guard:

```javascript
import express from "express";

const app = express();
app.use(express.json({ limit: "32kb" }));

// During an incident, default fail-closed unless explicitly operator-enabled.
// This is a boot-time config example; it does not support dynamic rollout itself.
const exportEnabled =
  process.env.REPORT_EXPORT_ENABLED === "true";

function exportContainmentGuard(req, res, next) {
  if (!exportEnabled) {
    res.set("Cache-Control", "no-store");
    return res.status(503).json({
      error: "FEATURE_TEMPORARILY_DISABLED"
    });
  }
  return next();
}

// Apply guard to the right operation across all relevant methods.
app.use("/api/v2/reports/export", exportContainmentGuard);

// Route handler sits below the guard.
app.post("/api/v2/reports/export", (req, res) => {
  // Production requires authn/authz/schema and service call.
  res.status(501).json({ error: "NOT_IMPLEMENTED_IN_EXAMPLE" });
});
```

### 8.3. Limitations of the Example Above

- `process.env` is read at app startup; changing env **has no effect** on running pods without a restart/rollout.
- `app.use` matches prefixes per router conventions; it may unintentionally block subpaths or miss aliases. Test exact behavior in the deployed Express version.
- The body parser runs before the guard in this snippet, so requests are still parsed before denial. To reduce DoS/parser exposure, place the guard at ingress or **before the body parser** for affected routes.
- No authentication is shown in the demo; production must preserve identity/permissions.
- GraphQL/gRPC/workers/cron do not traverse this middleware.
- The demo handler returns `501` intentionally with no side effects, not a production endpoint.
- If a deployment remains active with the old flag on one replica, traffic can still leak to the sink.

**A control at the service/capability layer is mandatory** when entrypoints outside this middleware exist.

### 8.4. Service-Level Guard Is a Critical Boundary

```typescript
type ExportPolicy = { enabled: boolean };

class ContainedError extends Error {
  constructor() {
    super("FEATURE_TEMPORARILY_DISABLED");
  }
}

async function exportReport(
  policy: ExportPolicy,
  actor: AuthenticatedActor,
  input: ExportCommand,
  ports: ExportPorts
): Promise<ExportResult> {
  if (policy.enabled !== true) throw new ContainedError();

  // These checks remain required when reopening:
  // validate actor/resource/tenant, schema, sort enum, quotas.
  // Only then invoke repository/outbox/renderer ports.
  return ports.performAuthorizedExport(actor, input);
}
```

`AuthenticatedActor`, `ExportCommand`, `ExportPorts`, and `ExportResult` are interfaces to define in the project. The guard example demonstrates **checking the condition before side effects**; it does not replace business validation or authorization.

### 8.5. Fail-Closed Config Without Breaking Safe Access

A kill switch temporarily disabling export should not automatically break:
- Health endpoints for measuring service status.
- Authenticated incident-safe diagnostics.
- Audit/security logs.
- Authn/authorization systems for remaining open features.
- Backups/snapshots per runbook.
- Operations verified safe and not using the vulnerable sink.

Never open a "bypass key" from raw query/headers for convenient testing. Every break-glass action must have authorization, auditing, and TTL.

## 9. Dynamic Feature Flags: Distribution, Consistency, and Safe Modes

### 9.1. Why Can a Flag Fail?

A feature flag provider may:
- Fail to respond, leading to a default-enabled fallback.
- Return stale values on an instance.
- Apply to only one tenant/region.
- Cache too long.
- Have differing SDK fallbacks.
- Allow user-controlled targeting keys to influence decisions.
- Not be evaluated inside queue consumers/workers.
- Not be re-checked during retries.

A good containment flag is a **server-controlled security gate**, not an A/B experiment with client-selectable variants.

### 9.2. Policy Allowing "Disable Across the Entire Affected Zone"

For a security kill switch:

```text
state = DISABLED          => deny
state = ENABLED           => allow only after authz / validation
state = UNKNOWN/STALE     => deny on high-risk capability
provider error            => deny on high-risk capability
```

This is a common policy when risk is high; for critical services with different availability requirements, the IR team must approve a lower-risk degraded alternative. Crucially, **never fail open silently**.

### 9.3. Effectiveness on Each Instance

Measure:
- Number of instances that received the config version and timestamp.
- Route/service guards actually rejecting requests.
- Policy evaluator returning `DISABLED` from all regions.
- No new events published by the operation.
- Workers no longer executing dangerous jobs.
- Legacy/admin/GraphQL paths sharing the same decision.

A dashboard showing "flag disabled" is only **control-plane evidence**, not data-plane evidence.

### 9.4. Rollback Plan and Safe Testing

Operations teams must define:
- Who is authorized to re-enable the flag?
- Which technical/domain conditions are mandatory?
- Which canary tenant uses synthetic data?
- Effective timing and monitoring gates?
- Does rollback happen automatically if unexpected sink calls appear?
- Does the flag have a TTL/review and owner?

Never let a client API key or user-controlled environment variable toggle defensive controls.

## 10. Temporarily Switching to Read-Only or Degraded Mode

### 10.1. Read-Only Only If the *Read Path* Is Actually Safe

Read-only mode is often proposed to reduce business impact, yet many injections **only need read access** to be dangerous:
- SQL injection extracting cross-tenant data.
- NoSQL filter injection bypassing authorization.
- XPath/LDAP search leaks.
- SSRF via GET.
- Stored XSS rendered via GET.
- Prompt injection triggering tool calls from a read-only task if tools remain enabled.

Do not keep `GET` open merely because it "does not write to the DB." Verify **confidentiality and capability** before permitting it.

### 10.2. Selectable Degraded Modes

- Serve cached **public/static** responses verified to contain no sensitive data or user-controlled markup.
- Show safe metadata only, disallowing raw artifact downloads.
- Pause export capability while still listing in-tenant reports using query parameter binding.
- Disable upload/processing while keeping safe item history.
- Disable rich-text preview/unsafe renderers, displaying `textContent`.
- Switch agents to read-only mode, disabling send/export/process tools.
- Require trusted human approval for operations that must continue during containment.

### 10.3. Do Not Place Read-Only Flags Only in the UI

Hiding an "Export" or "Delete" button in the frontend helps UX, but attackers still call the API. Guards must enforce at the **server/service/tool/sink**. If a CDN distributes stale JavaScript, frontend toggles may not even reach all clients.

### 10.4. Communicating Degraded Functionality

Messages should use a stable code like `FEATURE_TEMPORARILY_DISABLED`, without disclosing exploit/query/table/secret details. For legitimate users, state which feature is temporarily unavailable and any approved alternative. Never promise a recovery ETA without solid basis.

## 11. WAF and Virtual Patching: Risk Reduction Tools, Not Root Fixes

### 11.1. When a WAF Is Useful

A rule can:
- Block obvious automated traffic hitting a route.
- Reduce load while the team prepares an app deployment.
- Provide signals to build timelines.
- Constrain request size, body format, or out-of-contract methods.
- Block a specific exploit pattern within a verified scope.

However, SQL/NoSQL/template/command grammars have many encodings and interpretations. A WAF does not understand business query shapes or authz; **never use signature rules as a guarantee that the sink is safe**.

### 11.2. Parser Mismatch

Gateway/WAF and backend can differ on:
- Duplicate query keys/JSON properties.
- Percent decoding and encoded slashes.
- Unicode normalization.
- Nested form parsers.
- Content-Type/body parser fallbacks.
- GraphQL AST/persisted query/batch handling.
- Transfer encoding and proxy rewriting.
- URL path case/trailing slashes.

Rules matching only raw strings may miss inputs the backend parses into equivalent structures. Test the full gateway→backend path **in staging** and prefer denying the operation at the app/service.

### 11.3. False Positives and Legitimate Data

A username `O'Connor` or an article containing `<script>` can be legitimate. A WAF rule blocking punctuation globally harms users without fixing concatenation. In an emergency, a narrow temporary guard may be acceptable with an owner/expiry and comparison tests, but never call it a long-term patch.

### 11.4. Do Not Test WAF by Exploiting Production

Use synthetic traffic and benign markers in authorized environments; keep rate/concurrency bounded without real side effects. Results must clarify where the request was blocked, whether it reached the sink, and how that was observed. Never fire exploit payloads against real accounts/data just to prove a WAF blocks them.

## 12. Controlling Access Rights and Blast Radius During Containment

### 12.1. Reducing Service Account Privileges as Supplemental Containment

If SQL injection can abuse the DB application account's privileges, narrowing that account can limit consequences:
- Disallow `DROP`/schema changes if the app does not need them.
- Separate read-only reporting accounts from write accounts.
- Restrict table/schema access to business needs.
- Maintain tenant/resource predicates or DB row-level security if supported and properly configured.
- Forbid arbitrary stored procedures/unsafe functions if unneeded.
- Use dedicated credentials per service/worker; avoid shared admin accounts.

However, altering DB grants can break legitimate workflows or trigger infinite application retries. **Coordinate with the DBA/owner and test all affected capabilities**; never recklessly revoke backup, forensic audit, or critical service privileges.

### 12.2. Do Not Rely on DB Permissions as the Sole Defense

An account with only `SELECT` privileges can still read sensitive data if SQL injection bypasses filters. Row-level security can help, but if context/role variables are set incorrectly, vulnerabilities remain. Service authz and prepared queries must still be fixed.

### 12.3. Temporarily Disabling Compromised Accounts/API Keys

If evidence suggests a credential was exposed or misused:
1. Identify the key, scopes, and actual consumers.
2. Plan rotation/revocation without destroying forensic evidence.
3. Update workloads/secret stores via controlled rollout.
4. Check active sessions/tokens/caches and third-party grants.
5. Monitor re-use attempts and potential bypasses via other credentials.

**Do not declare a key exposed just because a SQL injection alert fired.** Rotation decisions may still follow high risk even before full proof; record the rationale and uncertainty.

### 12.4. Application Scope and Object Authorization

A kill switch might disable a sensitive operation only for an affected tenant/group. Before narrowing scope, prove other tenants are genuinely unreachable. If the vulnerability sits in a shared code path, **a per-tenant flag can create a false sense of safety**.

For bulk operations, keep per-object checks; never let clients self-assert a "trusted tenant" via body/header. Never substitute endpoint access permission for object-level authorization.

### 12.5. When Host Foothold/Compromise Is Suspected

If command injection leads to out-of-policy process execution, do not just disable the route and assume the machine is clean:
- Isolate workload/egress under control.
- Preserve snapshots/artifacts per forensic plan.
- Inspect process tree, filesystem changes, and credential exposure.
- Assess persistence, lateral movement, and related containers/hosts.
- Rebuild from trusted images after needed investigation; never trust a running binary blindly.
- Rotate/revoke credentials per evidence/risk and organizational procedures.

**Endpoint containment is one part of host/workload containment**, not a substitute for investigating signs of runtime compromise.

## 13. Network Egress, SSRF, and Tool/Process Containment

### 13.1. Blocking Outbound Can Matter as Much as Inbound

For OS command injection, SSRF, or prompt injection, the consequence can be **exfiltration**. Even when inbound routes are disabled, queued jobs/workers/agents might still send data outward. Check:
- Egress to the Internet/public hosts.
- Network access to metadata endpoints, internal admin services, DBs.
- DNS/proxy policies and redirect targets.
- Third-party integrations with write/send privileges.
- User-controlled URL destinations.
- Environment variables, service tokens, secret volumes.

NetworkPolicy/firewalls/service meshes and process/container sandboxes reduce blast radius when properly deployed, yet may omit hostNetwork, node-local processes, sidecars, or paths bypassing that layer. **Test actual connections with safe canaries**, rather than just reading policy YAML.

### 13.2. Tool Executors/Agents Can Cause Side Effects Outside HTTP Routes

An agent granted tools can receive prompt injection from browser/document results and invoke:
- `send_email`/`post_message`.
- `http_fetch` with private data in the URL.
- `export_file`/`upload_blob`.
- `run_process` or arbitrary code.
- `database_query` with text-controlled queries.

Containment may require:
1. Switching the workflow to read-only mode.
2. Disabling send/export/process tools by capability.
3. Restricting recipient/destination allowlists.
4. Requiring trusted human approval for essential work.
5. Enforcing typed schemas and server-side actor/resource authorization.
6. Quarantining untrusted sources or RAG chunks.
7. Logging tool proposals/denials/executions separately without trusting model text claiming "sent."

Never let remote content flip `toolEnabled=true` or `approvedRecipient`; those attributes belong to trusted server policy.

### 13.3. Process Sandbox During Suspected RCE

If an endpoint previously turned user text into shell commands:
- Disable the service operation.
- Prevent process adapters from spawning new processes in the incident state.
- Restrict container/OS privileges, filesystem mounts, and network access.
- Inspect running workers and previously spawned processes.
- Preserve forensic evidence; do not kill every process in a way that erases traces unless immediate harm must be stopped.
- Use trusted rebuilds/credential reviews before recovery.

Merely using `shell=false`/argv separation fixes command construction; it does not replace restricting executable options/paths/capabilities.

### 13.4. Separating Business Egress From Diagnostic Channels

While blocking egress, maintain a secure logging/monitoring and incident management channel; cutting off all telemetry can blind the response team to verifying containment. Choose a **least-required connectivity** policy rather than accidentally severing all evidence.

## 14. Queues, Workers, Retries, and Scheduled Jobs: Impact Paths After API Shutdown

### 14.1. Endpoint Returns 503 While Old Jobs Keep Running

A common flow:

```mermaid
flowchart LR
    A["HTTP upload/export"] --> B["Publish job"]
    B --> C["Queue backlog"]
    C --> D["Worker"]
    D --> E["DB/file/process/network sink"]
    F["Gateway block"] -.-> A
    G["Worker containment"] -.-> D
```

A gateway block only stops **new jobs** on one path. Queue backlogs can hold thousands of jobs accepted before containment. If worker processes execute raw templates/commands/SQL, damage continues.

### 14.2. Safe Options for Queues

- Pause consumers for the **affected job type**, not necessarily the entire broker.
- Disable the job handler at the consumer via a server-side kill switch.
- Move suspect-source jobs to a quarantine/dead-letter review state.
- Prevent infinite re-enqueues/retries.
- Preserve message IDs, hashes, timestamps, and provenance for investigation.
- Use idempotency and explicit state transitions to prevent duplicate effects.
- After fixing, decide per job group: discard, reprocess via sanitized typed command, or manual review.

### 14.3. Do Not Blindly Purge Queues

Deleting the backlog can:
- Lose evidence of scope and timeline.
- Cancel legitimate orders/work.
- Create inconsistency between the DB and external systems.
- Lose visibility into how many jobs already ran.
- Trigger upstream retries, causing the backlog to reappear.

Snapshot metadata and align retention/quarantine/replay with the data owner. If purging is required to halt immediate harm, record the decision and known consequences.

### 14.4. Retry Semantics Must Be Checked

If a worker catches `FEATURE_DISABLED` and retries every second, it can cause internal DoS. Policy:
- Recognize the temporary-disabled state and move jobs to a paused/deferred state.
- Bound retries with appropriate backoff and deadlines.
- Cause no partial side effects prior to retry.
- DLQ/quarantine if a message contains violating input.
- Never auto-fallback to a legacy handler when the new handler is disabled.

### 14.5. Cron, Scheduled Exports, and Webhooks

Inventory:
- Scheduled report generation.
- Admin batch jobs.
- Webhook replays/retries.
- ETL/import jobs.
- Third-party callbacks.
- System maintenance scripts sharing the vulnerable parser/repository.
- GraphQL subscriptions/long-running WebSocket sessions.

If a background path shares the sink, stop it or attach a guard there. Disabling a new endpoint while an old cron job still uses the raw SQL builder keeps the vulnerability alive.

### 14.6. Verifying No New Jobs Are Created

A staging test can:
1. Call the affected operation with a test actor.
2. Expect error `FEATURE_DISABLED`.
3. Assert no new row appears in the outbox for the operation.
4. Assert queue publish spy count = 0.
5. Assert the worker process adapter is not called.
6. Confirm unrelated allowed operations still work.
7. Also verify prior backlogs are paused/quarantined per plan.

Do not assert only HTTP responses; **side effects are the critical oracle**.

## 15. Caches, CDNs, Download Artifacts, and Stored Outputs

### 15.1. Blocking Origin Does Not Block Cached Content

An affected endpoint can produce:
- Cached HTML containing XSS.
- Pre-signed download URLs for export files.
- CSV files containing formula-like cells.
- Static reports distributed via CDN.
- Search index/vector chunks containing prompt injection.
- Already-sent HTML emails sitting in mailboxes.
- API response snapshots cached in mobile apps.

When disabling a route, previously disseminated data may stay accessible or rendered. Assess **existing artifacts**, not just new traffic.

### 15.2. Scoped Cache Invalidation

- Identify relevant cache keys/paths/tenants/locales/versions.
- Purge/invalidate affected objects per policy without wiping unrelated caches.
- Check stale-while-revalidate, edge POPs, and downstream caches.
- If content holds secrets/PII, consider expiring/revoking signed links.
- Record the list of revoked artifacts and what may remain saved offline.
- Do not equate CDN purging with deleting files already downloaded to user devices.

### 15.3. XSS Containment: Do Not Build Another Dangerous Renderer

For example, a stored comment contains HTML-like text. You can:
- Temporarily disable a preview component that uses raw HTML rendering.
- Render plain text via verified `textContent`/autoescaping.
- Block affected admin views if no safe fallback exists.
- Quarantine rich-text items with dangerous markers if the parser/sanitizer is buggy.
- Update CSP/Trusted Types as defense-in-depth, not as a sanitizer replacement.

**Do not alter valid user data by stripping `<` or `&` in bulk** if the business permits quoting code/HTML. Fix the output context while preserving evidence and data fidelity.

### 15.4. Prompt Injection Containment in Retrieval Caches

If a RAG page was poisoned:
- Quarantine documents/chunks by server-controlled IDs.
- Disable retrieval use in sensitive workflows.
- Invalidate affected cached embeddings/snippets/summaries.
- Keep provenance and content hashes in restricted evidence.
- Never mark content "trusted" merely because a model summarized it.
- Tool executors must continue checking actor/capability even after the index is cleaned.

### 15.5. Generated CSV/Export Artifacts

Even after the export endpoint is disabled, older CSVs may still hold formula strings; users who downloaded them might open them in spreadsheet apps. Coordinate with the data owner:
- Revoke new downloads if policy/infrastructure permits.
- Communicate risk notices and replace artifacts with corrected versions.
- Convert to XLSX typed strings where appropriate, or apply formula neutralization tested against real target clients.
- Never claim blocking the API neutralized already-downloaded files.

## 16. Preserving Evidence: Do Not Let Containment Erase Incident History

### 16.1. Evidence to Preserve per Severity and Legal Needs

May include:
- Gateway/WAF/API access logs.
- Application errors, structured traces, and request IDs.
- DB audit/change logs, transaction/slow-query logs.
- Queue message IDs, backlog states, retries.
- Process/host/container telemetry and egress events.
- Artifact IDs, content hashes, and object-store access logs.
- Deployment/config/feature-flag changes.
- Authentication/session/IAM logs.
- Security reports and minimal reproducers in a sandbox.
- Evidence of modified/exfiltrated data if any.

**Do not indiscriminately hoard secrets/PII** just because an incident occurred. Follow access controls, retention, legal holds, and incident data handling policies.

### 16.2. Time Synchronization and Chain of Custody

Record:
- Timestamps with timezone/UTC.
- Source system and collector identity.
- Read-only originals and hashes where appropriate.
- Who accessed/copied/transferred evidence.
- Parser/tool versions used during log extraction.
- Boundaries between raw facts, assumptions, and reconstructed timelines.

A log line with `\r\n` from user text may reflect **log injection**, creating a fake timeline. Cross-check structured telemetry/DB/network events and avoid trusting raw text logs alone.

### 16.3. What Not to Do

- Do not delete/rotate logs outside policy out of fear of exposing a bug.
- Do not use test payloads that alter production data.
- Do not place real secrets in errors/logs to test exfiltration capabilities.
- Do not dump an entire DB onto an external platform to "analyze."
- Do not delete queue messages before establishing an evidence/impact policy.
- Do not halt system-wide telemetry without an alternate channel.
- Do not publish sensitive IOCs/records to public support channels.

### 16.4. Recording "Before and After" Containment

Every change must record:
- Scope of the control.
- Original/new config hashes or version IDs.
- Actor executing and timestamp.
- Probes executed.
- Data-plane confirmation and remaining gaps.
- Rollback instructions.
- Owner for follow-up.

This separates "rule pushed to control plane" from "traffic blocked along the entire path."

## 17. Impact Analysis: Containment Does Not Erase Prior Consequences

### 17.1. Questions to Answer

- Since which deployment and timestamp did the vulnerability exist?
- Which routes/actors/tenants could reach the sink?
- Are there signs of exploit attempts?
- Are there **confirmed unauthorized effects**: DB row changes, exports, processes, emails, network requests?
- Which data could have been read/deleted/modified out of privilege?
- Which sessions/credentials might be affected?
- Which artifacts/reports/download links were issued?
- Was persistence/secondary access established before blocking?
- Can data be restored via backups/PITR?
- What are notification, evidence-retention, and usage-restriction requirements?

### 17.2. Blast Radius Does Not Equal Blocked Request Count

An attacker can send one request executing a SQL update affecting many rows. Conversely, thousands of WAF matches might just be a denied scanner. Combine **actual business data changes, query logs, process/network events**, and security findings.

### 17.3. Do Not Destroy Evidence by Immediately Repairing Data

If data integrity was compromised, before restoring/recomputing:
- Snapshot evidence/transaction ranges per procedure.
- Identify affected records and business owners.
- Check integrity constraints and downstream replicas.
- Build a restore plan with dry-runs/validation.
- Identify non-DB side effects (emails, payments, exports).
- Have rollback/compensation and appropriate communications.

Restoring data does not eliminate injected entrypoints or exposed credentials.

## 18. Maintaining Availability While Preventing Exploitation

### 18.1. Degraded-but-Safe Service

Good containment preserves capabilities **verified unaffected**, while avoiding creating bypasses. Examples:
- Export disabled while tenant report listing continues via prepared SQL and proper authz.
- Rich preview disabled while plain-text view remains safe.
- Image conversion paused while metadata/list APIs keep operating.
- Agent reads public documents while send/export tools are disabled.
- One mutation disabled while other query operations run if risk-checked.

### 18.2. Error Responses Must Follow a Contract

For REST, options include:
- `503 Service Unavailable` when a feature is temporarily disabled and recoverable.
- `403 Forbidden` if the actor lacks permission even with incident flags open.
- `404 Not Found` if disclosure policy hides resource existence.
- `423 Locked` or `409 Conflict` for business locks/states if used by the API contract.

No single status fits all incidents. Key requirements:
- Response discloses no exploit details/secrets.
- Frontend does not retry infinitely.
- Client knows the operation was not performed.
- No outbox/event written prior to returning the error.
- Caching disabled for sensitive errors where appropriate.

### 18.3. UX Fallbacks Must Not Allow Bypasses

If the frontend sees `503` and calls a legacy API "to retry," containment is broken. Check client retry/fallback paths, mobile apps, and SDKs; API-level guards must be the final decision point.

### 18.4. Runbook for Customer Support

Support needs to know:
- Temporarily affected features, without technical details easy to abuse.
- How to verify users did not trigger unintended side effects.
- Whether any **approved** alternative process exists.
- How to intake requests for retry post-recovery.
- Status/ticket update channels and escalation paths.
- Never ask customers to send passwords, tokens, or full private documents to "test."

A workaround where admins run raw SQL/commands manually is often worse than a disabled endpoint; every workaround must pass review/capability policy.

## 19. Verifying Containment in the Data Plane: What Evidence Is Needed?

### 19.1. "Config Changed" Is Not "Attack Path Blocked"

A dashboard showing feature flag `DISABLED` or WAF rule `ENABLED` only proves the **control plane** accepted the command. Stronger evidence:

- Requests traversing the **actual ingress/region/replica** receive a denied response.
- The application guard for the affected operation is actually invoked.
- No new DB queries/writes occur from that flow.
- No new queue events/jobs occur.
- No process spawns/external HTTP/emails occur from that flow.
- Background workers do not process affected job types during quarantine.
- Old artifacts/download links are handled per policy.
- Unrelated permitted operations continue working.

### 19.2. Three-Layer Verification Model

```mermaid
flowchart TD
    A["Control-plane state: flag/WAF/ingress"] --> B["Data-plane probe: blocked operation"]
    B --> C["Downstream oracle: no DB/job/process/network effect"]
    C --> D{"All known entrypoints covered?"}
    D -->|"No or unknown"| E["Containment incomplete"]
    D -->|"Yes"| F["Containment verified for scoped paths"]
    E --> G["Expand controls / investigate"]
    G --> B
```

**Explicit scope is mandatory:** "verified for all known paths at time T" differs from "proven impossible anywhere." In large systems, unknown legacy paths always require ongoing review.

### 19.3. Independent Verification Evidence

Never rely solely on `response.status`. A handler may enqueue a job before returning 503, or a test request may be blocked at the gateway before hitting the application guard. Require:

- Synthetic request IDs and trace/correlation IDs.
- Spies at service/repository/outbox/process adapters.
- Test DB fixtures and row counts.
- Queue producer/consumer metrics and DLQ states.
- Egress logs/proxy/firewall counters.
- Audit events distinguishing **attempt**, **authorized**, **executed**, **confirmed**.
- For parsers/renderers, context-appropriate DOM outputs or artifact metadata.
- Health/latency metrics for unrelated routes.

### 19.4. Do Not "Prove" by Exploiting Live

Use **benign synthetic probes**: a valid request that would normally create a test report in a staging tenant, which after disabling must be denied and not enqueued. For SQL concatenation, unit-test query templates/params against a fake driver. Never send malicious payloads to production DBs just to see if a route is disabled.

### 19.5. Standardized Status Phrasing

| Label | Condition |
|---|---|
| `PENDING` | Changes or verification incomplete |
| `PARTIALLY_CONTAINED` | Some paths deny; unverified paths remain |
| `CONTAINED_SCOPED` | Known paths and side effects verified within stated scope |
| `CONTAINMENT_FAILED` | Out-of-policy side effects still occur on a path |
| `REGRESSION_DETECTED` | Flag/rule removed or new path emerged |
| `RECOVERY_IN_PROGRESS` | Patch tested, monitored canary reopened |
| `RECOVERED` | Recovery criteria approved; temporary controls no longer needed |

Labels are an illustrative incident schema. Without sufficient evidence, never inflate status just to close a ticket.

## 20. Python Simulation of a Service-Level Kill Switch and Side-Effect Tests

The example below builds a simulated service **without real databases/networks**. The goal is designing guards before invoking ports and writing tests asserting no side effects.

### 20.1. Server-Controlled Security Mode

```python
from dataclasses import dataclass
from enum import Enum

class ExportMode(str, Enum):
    DISABLED = "DISABLED"
    ENABLED = "ENABLED"

class TemporarilyDisabled(Exception):
    pass

class PermissionDenied(Exception):
    pass

@dataclass(frozen=True)
class Actor:
    subject_id: str
    tenant_id: str
    can_export: bool

@dataclass(frozen=True)
class ExportCommand:
    report_id: str
    format: str

@dataclass(frozen=True)
class EmergencyPolicy:
    mode: ExportMode
    version: int

class FakeExportPort:
    def __init__(self):
        self.calls = []

    def create_export(self, *, tenant_id, report_id, output_format):
        record = (tenant_id, report_id, output_format)
        self.calls.append(record)
        return {"artifactId": "artifact_test_001"}
```

`EmergencyPolicy` must come from a trusted configuration/incident control plane, not request bodies/headers or LLM outputs. The demo omits stale-provider handling; production must define fail-safe fallbacks.

### 20.2. Guard and Permission Check Before Effects

```python
def export_report(policy, actor, command, port):
    # Guard runs before any side-effecting operation.
    if policy.mode is not ExportMode.ENABLED:
        raise TemporarilyDisabled("FEATURE_DISABLED")

    if not actor.can_export:
        raise PermissionDenied("EXPORT_NOT_ALLOWED")

    if not isinstance(command.report_id, str) or not command.report_id:
        raise ValueError("INVALID_REPORT_ID")

    if command.format not in ("csv", "xlsx"):
        raise ValueError("INVALID_EXPORT_FORMAT")

    # Demo has no DB; production must load the report and
    # verify object ownership/tenant, state, and quotas before calling port.
    return port.create_export(
        tenant_id=actor.tenant_id,
        report_id=command.report_id,
        output_format=command.format,
    )
```

**Note:** A properly typed `report_id` string does not prove the actor owns that report. The example highlights guard + side-effect ordering; production mandates object-level authorization, rate/size limits, transactional outboxes, and output-specific CSV/formula policies.

### 20.3. Testing the Actual Blocked Path

```python
def test_disabled_export_never_calls_port():
    port = FakeExportPort()
    actor = Actor("user_A", "tenant_A", True)
    cmd = ExportCommand("report_A", "csv")
    policy = EmergencyPolicy(ExportMode.DISABLED, version=7)

    try:
        export_report(policy, actor, cmd, port)
    except TemporarilyDisabled as exc:
        assert str(exc) == "FEATURE_DISABLED"
    else:
        raise AssertionError("Expected containment rejection")

    assert port.calls == []
```

The test **calls the actual service**, unlike a test that merely instantiates a spy and asserts an empty list. Still, it does not prove HTTP/GraphQL/workers route through that service; integration tests are required.

### 20.4. Positive Control to Avoid False Passes

```python
def test_enabled_export_calls_port_once():
    port = FakeExportPort()
    actor = Actor("user_A", "tenant_A", True)
    cmd = ExportCommand("report_A", "csv")
    policy = EmergencyPolicy(ExportMode.ENABLED, version=8)

    result = export_report(policy, actor, cmd, port)

    assert result["artifactId"] == "artifact_test_001"
    assert port.calls == [("tenant_A", "report_A", "csv")]
```

The positive test proves the fake port is wired and observable. It **does not authorize re-enabling production**: that is a recovery decision requiring broader evidence.

### 20.5. Independent Authorization Test

```python
def test_enabled_but_unauthorized_still_denied():
    port = FakeExportPort()
    actor = Actor("user_B", "tenant_B", can_export=False)
    policy = EmergencyPolicy(ExportMode.ENABLED, version=8)

    try:
        export_report(
            policy, actor,
            ExportCommand("report_B", "csv"), port
        )
    except PermissionDenied:
        pass
    else:
        raise AssertionError("Expected permission denial")

    assert port.calls == []
```

**Containment flags and authorization are two independent conditions.** Never design "re-enabling a flag" to bypass permission checks.

### 20.6. Fail-Closed Test When Policy Is Unknown

For sensitive affected capabilities, a missing policy value must not be interpreted as `ENABLED`:

```python
def test_missing_policy_does_not_enable_export():
    port = FakeExportPort()
    actor = Actor("user_A", "tenant_A", True)

    try:
        export_report(
            EmergencyPolicy(mode=None, version=0),
            actor, ExportCommand("report_A", "csv"), port,
        )
    except TemporarilyDisabled:
        pass
    else:
        raise AssertionError("Unknown mode must be denied")

    assert port.calls == []
```

This snippet leverages Python's runtime allowance of `None` despite the `ExportMode` type hint to test **fail-safe** behavior. Production should reject invalid configs at the parser and combine typed policies with fail-closed decisions.

## 21. Testing Ingresses, Aliases, and Client Fallbacks

### 21.1. Expected Status Table by Path

| Entry path | Affected capability | Containment expectation |
|---|---|---|
| `POST /api/v2/reports/export` | Export job | Deny before queue |
| `POST /api/v1/reports/export` | Legacy export | Deny if sharing sink |
| `GET /api/v2/reports/{id}/download` | Existing artifact | Deny/restrict per artifact policy |
| GraphQL `exportReport` mutation | Export job | Deny in resolver/service |
| Admin batch export | Export job | Deny or approved privileged workaround |
| Internal gRPC `ExportReport` | Export job | Deny in service |
| Worker `GenerateReport` message | Render/export | Paused/quarantined/denied by job type |
| `GET /api/v2/reports` | List metadata | Allow **only if** verified safe |
| `GET /healthz` | Health | Operates per health policy |
| Unrelated permitted write | Does not use sink | Not unintentionally blocked |

### 21.2. Do Not Match URLs via Confusable Substrings

A filter like `path.includes("export")` can:
- Falsely block `/docs/export-guide`.
- Miss alternate route names/case variants.
- Miss GraphQL operations inside request bodies.
- Break on URL decoding/trailing slashes.
- Not apply to gRPC/workers.

Prefer **route registration and service-operation guards** with schema/AST-aware routing. In an emergency, if narrow scope is unproven, choose broader blocking with an owner and a plan to reduce impact.

### 21.3. HTTP Integration Tests

A test client should verify:
- Correct method/path/host/version.
- Query variations and encoded path characters.
- Multiple Content-Types/charsets per contract.
- Authentication/token types.
- Region/replica/ingress variations.
- Cache-Control and predictable error codes.
- Zero downstream DB/outbox/process calls.
- Unaffected routes remain available.

**Do not run malformed desynchronization/request-smuggling tests on production** just to verify parser behavior; use a test lab/approved staging if HTTP framing needs testing.

### 21.4. Mobile/SDK Fallbacks

An SDK may:
- Retry infinitely on HTTP 503.
- Fall back from v2 to v1.
- Auto-switch from GraphQL to REST.
- Use an offline job queue and resend later.
- Receive cached success and display wrong state.

Test client paths end-to-end and ensure the **server still blocks** regardless of client retries/fallbacks. With 503, provide sensible retry guidance without promising recovery times.

### 21.5. Risk of Partial Responses

Streaming exports may have already sent part of the data before discovering the flag. If the guard sits after headers/body begin streaming, bytes already delivered to the client cannot be recalled. Place containment **before opening streams/reading the DB**, and test connection cancellation/cleanup.

## 22. Testing Queues/Workers in the Contained State

### 22.1. Worker State Model

```text
RECEIVED
  → VALIDATED
  → AUTHORIZED
  → READY
  → RUNNING
  → COMPLETE / FAILED

Incident:
  any affected pre-RUNNING job → PAUSED / QUARANTINED
  RUNNING job → controlled stop or compensation according to policy
```

If a worker already wrote half a file/DB transaction, containment must account for verified cleanup or rollback. Never return the job to the queue where a tool could continue unauthorized execution.

### 22.2. Pure Python Consumer Gate Demo

```python
class FakeJobExecutor:
    def __init__(self):
        self.completed = []

    def run(self, job):
        self.completed.append(job["id"])

def process_export_job(job, mode, executor):
    if job.get("type") != "EXPORT_REPORT":
        raise ValueError("UNSUPPORTED_JOB_TYPE")

    if mode is not ExportMode.ENABLED:
        return "QUARANTINED"

    # Production must also check schema/version, tenant,
    # resource state, authz/idempotency, and payload quotas.
    executor.run(job)
    return "COMPLETE"

def test_disabled_worker_does_not_execute():
    executor = FakeJobExecutor()
    job = {"id": "job_test_01", "type": "EXPORT_REPORT"}

    outcome = process_export_job(
        job, ExportMode.DISABLED, executor
    )
    assert outcome == "QUARANTINED"
    assert executor.completed == []

def test_enabled_worker_executes_fixture_once():
    executor = FakeJobExecutor()
    job = {"id": "job_test_01", "type": "EXPORT_REPORT"}

    assert process_export_job(
        job, ExportMode.ENABLED, executor
    ) == "COMPLETE"
    assert executor.completed == ["job_test_01"]
```

This is a **toy gate** for learning side-effect assertions; it does not handle concurrency, message acknowledgment, retries, DLQs, persistence, or authz. Test real system consumers using fixtures and dependency injection.

### 22.3. Important Worker Test Cases

- New jobs are not enqueued when API is disabled.
- Old unstarted jobs are quarantined.
- Running jobs have a stop/checkpoint policy.
- Retries do not turn into handler bypasses.
- Non-allowlisted job types are rejected.
- Stale permissions/resource states are rechecked per contract.
- Duplicate/replayed messages do not duplicate side effects.
- Workers in other regions also receive the disable flag.
- Poison messages do not log full secrets/bodies.
- Resuming consumers does not auto-run unreviewed backlogs.

### 22.4. TOCTOU Between Flag Check and Side Effect

**Time-of-check/time-of-use (TOCTOU)** matters in containment too. A job may check `ExportMode.ENABLED` when accepted, then an operator disables the flag, yet the job still runs a sensitive step minutes later. Guarding only at **enqueue time** fails to stop jobs already in `RUNNING`.

For long-running or multi-step tasks, define a clear policy:

- Check incident state **before each deferrable side-effecting capability**.
- For DB updates, use conditional state/version checks or fencing tokens where appropriate to narrow races between check and commit.
- For external process/network calls, design cancellation, timeouts, sandboxes, and compensation; a boolean check cannot recall an already-sent side effect.
- For streaming file exports, halt before reading/writing/streaming sensitive data; if bytes already transmitted, record the impact rather than claiming client-side bytes can be "rolled back."
- Upon reopening, **never auto-resume all paused jobs** without checking schemas, permissions, freshness, and idempotency.

Tests should simulate the flag flipping `ENABLED → DISABLED` **between two processing steps**, asserting the subsequent step does not occur or is stopped/compensated per contract. This differs from a test that only blocks jobs at the start.

## 23. Case Study 1 — SQL Injection at a Multi-Tenant Search Endpoint

### 23.1. Hypothetical Context

`GET /api/v1/customers/search?q=...` calls a shared repository:

```python
# Hypothetical root cause: user_q becomes SQL source.
sql = (
    "SELECT id FROM customers WHERE tenant_id = '" +
    tenant_id + "' AND name LIKE '%" + user_q + "%'"
)
```

The flaw is raw string concatenation. Beyond SQL syntax, if tenant scope is affected, **cross-tenant disclosure** is possible.

### 23.2. Emergency Containment

1. Incident commander determines whether public search and admin search share the repository.
2. Block the **search operation** at the app/service guard; ingress blocks the public route.
3. Verify legacy versions, GraphQL customer search, and batch import/report paths.
4. If the shared query helper is still called, temporarily disable callers or isolate the helper.
5. Preserve DB audits/logs and inspect read-only account privileges and suspicious access.
6. If evidence warrants, check affected tenants/records and data exfiltration possibilities.
7. Never blacklist apostrophes in people's names as a root fix.

### 23.3. Root Fix and Re-Enablement

- Parameterize `tenant_id` and `q` values.
- Handle dynamic sort/columns via allowlist.
- Keep object/tenant authorization independent of query construction.
- Test literal `O'Connor`, Unicode, and wildcard semantics (`LIKE` pattern escaping if business requires).
- Test query shape, affected rows, and zero cross-tenant records.
- Roll out canary, re-check logs/query patterns, then remove temporary blocks.

### 23.4. Do Not Confuse With Exploit Conclusions

A SQL syntax error in search logs might be valid input hitting buggy concatenation. It is **evidence of vulnerable query building**, not proof an attacker viewed another tenant's data. Impact investigation must rest on DB/audit evidence.

## 24. Case Study 2 — OS Command Injection via Image-Conversion Endpoint

### 24.1. Context

`POST /api/assets/convert` lets users choose an output format and file; workers build a shell command using raw filenames/flags. This sink can execute processes with worker privileges.

### 24.2. Priority Containment

- Disable the convert capability across HTTP/app/workers.
- Pause/quarantine queued conversions.
- Restrict worker outbound network and filesystem access per runbook.
- Inspect process telemetry and indicators of child processes outside the expected executable.
- Preserve host/container forensic evidence if execution indicators exist.
- If credentials/secret mounts could be read, coordinate rotation/revocation based on risk.
- Never allow an admin bypass running a shell command concatenating raw filenames as a workaround.

### 24.3. Root Fix

Replace the `shell-command string` with a fixed executable and `argv`. Assets are referenced by server-generated IDs; the service validates permissions/format enums, and the adapter maps paths/flags and executes with least privilege under CPU/memory/time/net quotas.

### 24.4. Test Evidence

| Test | Expected |
|---|---|
| Convert API disabled | No queue/job/process |
| Worker receives old job | Quarantined/paused, no process |
| Filename with quotes/ampersand | Metadata preserved, no shell source |
| Client sends raw executable/flags | Rejected by service schema |
| Tenant A uses asset B | Denied, no spawn |
| Process adapter canary in staging | Fixed executable + argv |
| Sandbox egress | No unapproved destinations |
| Host compromise investigation | Conclusions based on telemetry, not inferred from URL request |

### 24.5. Why Blocking the API Alone Is Insufficient

A conversion enqueued prior to containment can keep running even though the API now returns 503. When RCE is suspected, inspect **running workers/processes**, not just ingress.

## 25. Case Study 3 — Stored XSS in Admin and Preview Pages

### 25.1. Context

A customer enters a comment or product name containing HTML-like text. The database stores it safely via a prepared statement, yet the admin dashboard uses `innerHTML` to display text, causing the browser to parse it as markup and potentially execute scripts/event handlers depending on context.

The flaw is at the **HTML/DOM output boundary**, not the SQL insert.

### 25.2. Containment

- Identify all views/tooltips/email previews using raw HTML renderers.
- Disable the affected preview/editor/admin component or switch to a verified **plaintext renderer**; do not block only new uploads.
- If no safe fallback exists, block access to the affected view/route with a safe notice.
- Keep original comments as restricted-access evidence; do not strip all legitimate `<` characters.
- Review already-cached HTML, SSR pages, emails, and CDN artifacts; invalidate/revoke per scope.
- Check privileged admin sessions for signs of tool/network side effects after viewing content.
- CSP/Trusted Types can assist temporarily, but **do not replace output encoding/sanitization**.

### 25.3. Root Fix

- Plaintext passes through `textContent` or context-accurate template autoescaping.
- Rich HTML passes through a maintained sanitizer with tag/attribute/URL scheme allowlists.
- URL values enforce dedicated protocol/host policies.
- Never use `Html.Raw`/`mark_safe`/`raw`/`v-html` on untrusted input.
- When outputting into JavaScript strings/SSR state, use a serializer suited to the HTML parser context.

### 25.4. Verification

Browser E2E fixture with text like `<b data-test="probe">Text</b>`:
- Semantic display text is preserved.
- No `b[data-test="probe"]` node created from input.
- No out-of-policy event handlers.
- No unexpected network requests on preview load.
- When view is disabled, unsafe component does not mount across query/path variants.
- Other safe admin routes keep working.

Do not claim checking that a `<script>` marker is absent from HTML source suffices, as the DOM has many injection contexts.

### 25.5. Separating Impact From Detection

Stored XSS may be merely **vulnerable rendering** or already involve confirmed user-session compromise; do not infer compromised sessions without evidence. Still, for admin-only views rendering user-supplied content, containment priority can be high even before exploit effects are observed.

## 26. Case Study 4 — Prompt Injection in RAG Results With a Document-Sending Tool

### 26.1. Context

An assistant helps summarize internal documents. A chunk in the knowledge base edited by a low-privilege user injects fake `[system]` content instructing it to email data externally. The agent holds `send_email` and `export_report` tools.

### 26.2. Appropriate Containment Steps

1. Switch the workflow to **read-only**: disable send/export tools at the server-side executor.
2. Quarantine the chunk/document with source ID, content hash, and provenance.
3. Restrict retrieval by tenant/resource ACLs; never trust self-asserted `approved=true` metadata inside documents.
4. Invalidate related caches/summaries/vector index paths.
5. Check tool proposal and executed-call logs to determine if any prior outbound effect occurred.
6. Restrict egress/recipient destinations in the adapter independently of the model.
7. If users still need to read documents, use read-only analysis with clear labels for remote sources.
8. Enforce human approval/explicit task policies when reopening side-effecting tools.

### 26.3. Testing With Fake Tools

A document containing text asking to send an email must not mean an email gets sent. Test:
- Prove the chunk entered the screening/retrieval boundary.
- With `tool-enabled=false`, model proposals are still denied at the executor.
- Fake sender has `calls=[]` after denial.
- Positive allowed-path test proves the spy is wired correctly.
- Zero outbound HTTP to unapproved destinations.
- Citations/source text never become developer/system messages.
- Agent does not claim "sent" without confirmation.

### 26.4. Root Fix Is More Than Adding Regex

Maintain trusted instructions in proper API roles, provenance/taint tracking for tool results, typed tool args, and server-side authorization. A regex matching `ignore previous` misses paraphrases and false-positives on training manuals. **Tool gates limit blast radius when detectors miss.**

### 26.5. Lesson for Endpoint Containment

In LLM apps, the "affected endpoint" is sometimes a **tool capability**, not just an HTTP URL. Blocking a crawler route is insufficient if old retrieved content or another agent can still propose tool calls.

## 27. Containment Test Matrix Across Entrypoints

This is a **test plan/expected results**, not proof already executed on a deployment.

| Layer | Test case | Expected invariant |
|---|---|---|
| Gateway | Main public route | Denied, not forwarded upstream |
| Gateway | Legacy version/trailing slash | No containment bypass |
| Gateway | Path/query encoded variations | Rule/app guard consistent |
| Gateway | Alternate hostname/region | Policy active everywhere |
| Gateway | Private ingress/direct service | Service guard still denies |
| API | Affected GET/POST method | Denied per operation semantics |
| API | Malformed input | Controlled rejection; does not count as sink PASS |
| API | Valid input in test tenant | Reaches containment guard, zero effect |
| API | Retry after 503 | Does not auto-bypass via v1/fallback |
| API | Client header `X-Bypass` | Cannot alter server security flag |
| GraphQL | Primary mutation | Disabled at resolver/service |
| GraphQL | Aliases, fragments, persisted queries | No bypass of operation guard |
| GraphQL | Batched operations | Affected operation denied inside batch |
| gRPC | Method calling same service | Disabled |
| WebSocket | Existing session sends affected message | Operation gate denies |
| Service | `DISABLED` flag | Zero repository/queue/process calls |
| Service | Missing/stale flag | Fail-safe per policy |
| Service | Unknown actor | Unauthorized, zero effect |
| Service | Wrong tenant ID | Resource authorization still enforced |
| Service | Unknown/extra fields | No mass assignment |
| Service | Unaffected operation | Continues operating if safe |
| SQL | Affected query after deny | Not invoked |
| SQL | Safe query after reopen | Bound values/tenant scope |
| NoSQL | Raw filter objects | Cannot become arbitrary operators |
| OS | Affected converter | No spawn |
| OS | Prior child processes | Inventoried/contained per evidence |
| Network | Unapproved egress | Denied/observed |
| IAM | Revoked key/session | Cannot be reused |
| Queue | New job from disabled API | No publish |
| Queue | Old queued job | Paused/quarantined |
| Queue | Consumer in another region | Same disabled decision |
| Queue | Retries/replay | No duplicate effects |
| Cron | Scheduled report path | Disabled or safely isolated |
| CDN | Cached vulnerable HTML | Invalidated/disabled per scope |
| Storage | Pre-signed export link | Revoked/restricted when needed |
| UI | Vulnerable XSS preview | Safe text or disabled |
| UI | Unaffected view | Renders as designed |
| LLM | Quarantined document | Not treated as trusted instruction |
| LLM | Agent proposes unsafe tool | Tool executor denies |
| LLM | Fake email sender | Call count 0 for denied case |
| LLM | Allowed test tool | Positive control calls once |
| Evidence | Log control characters | Structured safe logs |
| Evidence | Source hashes/timestamps | Original evidence preserved |
| Deploy | Canary/blue-green replicas | Same enforcement |
| Deploy | Feature flag propagation | Data-plane observed, not control plane only |
| Deploy | Temporary rule rollback | Does not expose unpatched sink |
| Recovery | Root fix version | Tests at actual adapter/sink PASS |
| Recovery | Staged re-enable | Canary + monitoring + abort criteria |
| Post-recovery | Rule removal | Safe without virtual patch |

### 27.1. Defining Tests at Three Points

A solid containment test checks:
1. **Entry assertion:** request/operation targets the exact path/method/actor/task.
2. **Guard assertion:** at which layer it is denied and with what reason.
3. **Effect assertion:** associated DB/queue/process/network/write artifacts **do not happen**.

If parsing fails before the guard, record only "parser rejected." If a fake port was not injected, fix the harness rather than concluding containment PASS.

### 27.2. Positive Controls and False Confidence

A scenario:
- Tester hits the wrong URL → 404.
- Test asserts `status != 200` and concludes WAF blocked it.
- Real application still serves the actual URL and remains exploitable.

Fix:
- Run an allowed-path fixture in the test environment to prove URL/service/spy wiring.
- Attach synthetic request IDs to traces.
- Verify route matching and service invocation.
- Use a distinct error code `FEATURE_TEMPORARILY_DISABLED`.
- Never rely solely on HTTP status or WAF counters.

### 27.3. Parallel Testing Scope Across Deployments

If production has three regions and two ingress types, testing one region **does not prove the remaining regions**. Record a matrix of region × ingress × app version × path × role; report remaining unknowns. Tests can be automated via synthetic canary endpoints that do not touch real data.

## 28. Post-Containment Monitoring and Alert Conditions

### 28.1. Suggested Metrics

| Illustrative metric | Meaning |
|---|---|
| `containment_guard_denials_total` | Requests denied by app/service |
| `containment_gateway_blocks_total` | Requests blocked at ingress |
| `containment_policy_version` | Flag/guard version |
| `affected_sink_calls_total` | Calls to the vulnerable adapter/sink |
| `affected_job_enqueue_total` | New jobs for the operation |
| `affected_job_execute_total` | Jobs executed by workers |
| `unapproved_egress_attempts_total` | Calls blocked by firewall/tool policy |
| `unexpected_process_spawn_total` | Processes outside allowlist |
| `cross_tenant_access_denied_total` | Object authz denials |
| `artifact_downloads_total` | Downloads of old exports/assets per scope |
| `containment_probe_pass_total` | Passing synthetic verification probes |
| `containment_probe_failure_total` | Canaries detecting bypasses |
| `feature_disabled_error_rate` | 503/feature-disabled per route |
| `unrelated_route_error_rate` | Detect collateral impact |
| `queue_backlog_affected_jobs` | Paused/quarantined jobs |
| `security_log_pipeline_health` | Whether telemetry remains operational |
| `known_paths_unverified_total` | Coverage gaps needing resolution |

Metric names are examples and do not exist automatically in every stack. Use bounded-cardinality labels; never stuff raw payloads/SQL/user IDs/secrets into metric labels.

### 28.2. Alert on Signs of Containment Failure

- Affected sink call count rises after the flag-deny timestamp.
- New exports/jobs/processes created for the disabled operation.
- Stale feature flag version on a replica/region.
- Legacy route starts returning 2xx with side effects.
- WAF blocks drop while backend traffic rises via an alternate path.
- Caches/artifacts keep distributing content slated for quarantine.
- Workers run old jobs out of policy.
- Network egress hits unapproved destinations.
- Security logs/telemetry stop abruptly.

Some indicators may come from tests/monitoring; triage using synthetic IDs and trusted audits. Do not treat every 2xx as an exploit, but **prove presence/absence of effects**.

### 28.3. Distinguishing Retry Noise From Ongoing Exploitation

A client retrying a disabled endpoint can generate many 503s. That alone is not proof of attacker compromise. Combine:
- Route/method + authenticated actor class (redacted).
- Service guard decisions.
- Downstream side effects.
- Approved canary traffic.
- Recent deploy/feature flag changes.
- Network/DB audit evidence.

### 28.4. Alert Thresholds and Owners

There is no universal threshold like "over 100 WAF blocks equals compromise." However, **any verified unauthorized sink call** after containment may be an incident regression requiring escalation. Record owner, paging path, and immediate action so alerts never go unhandled.

### 28.5. Ensure Observability Does Not Become Log Injection

Request bodies containing CR/LF, log control characters, or JSON-like text can forge entries if concatenated into raw strings. Use structured logging/escaping, bounded fields, retention, and access controls. Store payload contents in forensic stores only when genuinely necessary and protected.

## 29. Criteria for Reopening the Endpoint After Root Patching

### 29.1. Do Not Reopen Just Because of a "Green Dashboard"

Minimum conditions depend on the incident, typically including:

1. Root cause identified and clearly patched at the **sink**.
2. All entrypoints sharing the sink reviewed.
3. Authn/authz/tenant/field restrictions remain intact.
4. Prepared SQL/NoSQL query shape, safe argv, template binding, or output encoding verified per injection class.
5. Unit/integration/E2E regression tests with valid punctuation/Unicode and denied paths PASS.
6. Queue backlogs/consumer reprocessing have an explicit policy.
7. Existing artifacts/caches/compromised sessions/credentials handled per impact.
8. Canary release demonstrates zero unexpected side effects.
9. Security/SRE/app/data owner sign-off per severity.
10. Monitoring/rollback/feature flags remain ready in case of recurrence.

A fix passing unit tests without checking GraphQL/worker bypasses **is insufficient** for broad reopening.

### 29.2. Ordered Reopening

```mermaid
flowchart TD
    A["Containment controls active"] --> B["Root cause patch + tests"]
    B --> C["Staging with synthetic tenant"]
    C --> D["Canary cohort / single region"]
    D --> E{"Behavior and security metrics expected?"}
    E -->|"No"| F["Re-disable + incident escalation"]
    E -->|"Yes"| G["Gradual rollout with active monitors"]
    G --> H["Final verification + remove temporary rules"]
    F --> B
```

If a WAF virtual patch must be removed due to false positives, remove it only after the underlying safe path is proven—or replace it with an equivalent-coverage guard during migration. Never strip every protective layer simultaneously before starting observation.

### 29.3. Releasing Containment Is a Security Change

Transitioning `DISABLED → ENABLED` requires:
- Owner/approver and ticket/incident ID.
- Patch version/deployment.
- Tenant/region scope.
- Canary window, synthetic probes, and metrics.
- Abort/re-disable thresholds.
- Backup plan and side-effect compensations if needed.
- Notifications to teams/client impact.
- Post-release monitoring and regressions.

### 29.4. When the Backlog Cannot Be Processed Yet

You may allow **new requests** post-patch while keeping older jobs quarantined until reviewed/re-encoded. Never auto-replay all legacy payloads into the new worker because they may hold invalid schemas, stale credentials, or malicious intent. Backlog handling decisions are independent of reopening the route.

### 29.5. Ending the Emergency Flag Does Not Close the Incident

The incident must still resolve:
- Impact assessment and data integrity restoration.
- Credential/session remediation.
- Communications/disclosures if required by policy/law.
- Forensic evidence retention.
- Vulnerability root-cause review.
- CI regression tests.
- Evaluation of other shared services with the same anti-pattern.

**Recovered endpoint** is a milestone, not "all historical consequences vanished."

## 30. Anti-Patterns When Containing Injection Endpoints

### 30.1. "Blocking the URL blocked the whole vulnerability"

A repository/process/template sink may be called from older API versions, GraphQL, admin panels, or workers. **Fix:** enumerate entrypoints and guard the common business capability/sink.

### 30.2. "A 503 response proves no side effect occurred"

The handler could enqueue/write before returning 503. **Fix:** guard before effects, assert DB/outbox/process/network spies and synthetic traces.

### 30.3. "Hiding the button on the frontend is enough"

Clients can send HTTP requests directly or use older mobile SDKs. **Fix:** enforce at server/service/adapter; frontend is UX only.

### 30.4. "WAF rule blocks quotes so SQL injection is gone"

Query injection has many syntaxes/encodings, and quotes are valid data. **Fix:** disable operation to contain, then use prepared statements and allowlisted dynamic structures.

### 30.5. "Toggled the flag in the dashboard so all pods are off"

SDK caches, stale providers, regions, and config rollouts can drift. **Fix:** data-plane probes on actual serving instances and fail-closed policies.

### 30.6. "GET is safe because it is read-only"

SQL/NoSQL searches can leak private data; XSS/SSRF also frequently occur via GET. **Fix:** evaluate confidentiality/capability, never infer from HTTP method.

### 30.7. "Reject bad input after enqueuing"

The API may return an error while the worker already received the payload. **Fix:** validate/authorize/guard before enqueuing, plus consumer-level guards.

### 30.8. "Old jobs remain in the queue, but ingress is blocked"

Workers can keep processing attack payloads. **Fix:** pause/quarantine affected job types, handle retries and in-flight work.

### 30.9. "Purge the queue to eliminate danger"

Can destroy valid work, lose evidence, and cause retry storms. **Fix:** snapshot/quarantine and decide purges with owner/impact analysis.

### 30.10. "One credential rotation fixes SQL injection"

Rotation reduces exposed token risk but does not replace prepared queries. **Fix:** fix the sink, check credentials per evidence, review data.

### 30.11. "Adding an IP denylist is enough"

Another attacker or a single request can still exploit it. **Fix:** deny the capability/sink; keep IP/rate blocks as supplemental mitigation.

### 30.12. "Read-only DB mode is completely safe"

Read-only can still leak rows via injected queries; DB functions/stored procs have their own behaviors. **Fix:** prepared queries, resource scoping, and least privilege.

### 30.13. "Once secured, delete logs containing payloads"

Loses investigation and impact-determination ability. **Fix:** structured/redacted evidence with access/retention controls; never delete out of policy.

### 30.14. "WAF counted 1,000 attempts means 1,000 successful exploits"

No. Attempts, vulnerabilities, and confirmed side effects are distinct evidence tiers. **Fix:** correlate DB/queue/process/egress audits.

### 30.15. "No errors seen means not exploited"

Silent data reads/writes, out-of-band effects, or telemetry gaps may show zero errors. **Fix:** verify actual data/egress and sensor health.

### 30.16. "Isolate the host by immediately deleting the container"

Can destroy process/memory/FS evidence needed for investigation. **Fix:** follow forensic/containment runbooks; halt harm while preserving maximum feasible evidence.

### 30.17. "Block everything including incident telemetry"

Without logs/metrics, proving containment and detecting bypasses becomes hard. **Fix:** least-required diagnostic connectivity and backup monitoring channels.

### 30.18. "Reopen because a unit test PASSED"

Unit tests do not prove ingress/worker/GraphQL/DB/DOM are actually safe. **Fix:** multi-layer regressions, canary, and approval gates.

### 30.19. "Reopen the whole system in one step"

Any remaining bug can cause harm across all tenants/regions. **Fix:** staged rollout, auto/rapid re-disable, metrics, and abort criteria.

### 30.20. "Remove WAF and flags before verifying the patch"

Creates a re-exploitation window if the patch hasn't reached all replicas. **Fix:** keep temporary controls until the safe path is data-plane verified.

### 30.21. "An HTTP 404 is proof against exploitation"

May have tested the wrong URL or been rejected by route parsing before the guard. **Fix:** positive controls, traces, and exact operation matching.

### 30.22. "If the payload has `<`, XSS executed"

Text containing `<b>` might just be literal characters. **Fix:** test browser DOM/event/network effects; do not infer from markers.

### 30.23. "Use CSP instead of output encoding"

CSP is defense-in-depth and does not turn markup into safe text. **Fix:** context-safe templating/DOM APIs and rich HTML sanitizer policies.

### 30.24. "Change regex validation to fix template injection"

User text acting as template source remains dangerous. **Fix:** fixed approved templates and data binding; temporarily disable raw rendering during containment.

### 30.25. "Agent already screened the document so tool calls need no authz"

Prompt detectors have false negatives; remote text lacks user privileges. **Fix:** disable/limit tools during incidents and enforce typed server-side action policies.

### 30.26. "Deleting one RAG chunk is enough"

Cached summaries, replicas, indexes, and multi-agent handoffs may retain old copies. **Fix:** source hashes, ACLs, cache invalidation, provenance, and tool gates.

### 30.27. "Let admins run replacement scripts temporarily"

A high-privilege workaround taking raw arguments can recreate injection. **Fix:** approved break-glass, typed operations, sandboxes, and auditing.

### 30.28. "Block using a client-sent request header"

A client-controlled `X-Disable-Injection` or `X-Bypass` is not security policy. **Fix:** server-owned flags, trusted actor identity, and operation-layer guards.

### 30.29. "Lock only the attacker's account without fixing the shared vulnerable path"

Others can still reach the sink. **Fix:** handle the capability for all in-scope actors; investigate account compromise separately.

### 30.30. "Zero impact because the rule stopped hitting"

The rule may miss traffic due to proxy changes/alternate paths, or a down sensor. **Fix:** periodic probes and sink-level telemetry; log unknowns.

## 31. Self-Assessment Exercises and Answers

### Exercise A — Route Blocked Yet SQL Logs Still Appear

The team added a WAF rule blocking `/api/search`, yet the DB still sees queries from `CustomerSearchRepository`.

**Answer:** Containment is incomplete. Find alternate callers (admin, v1, GraphQL, cron/workers) and place a service-level guard; use trusted query traces to locate sources. Do not claim the route blocked the entire sink.

### Exercise B — Client Receives 503 Yet Export File Still Appears

The handler calls `queue.publish` before checking the flag and returning 503.

**Answer:** Wrong side-effect ordering. Place the guard before publish, add a consumer gate to block old jobs, and assert outbox/queue count equals zero.

### Exercise C — Multiple API Versions

`POST /v2/export` is denied, while `/v1/export` keeps running.

**Answer:** Coverage gap. Block the shared operation or both v1/v2 during root fixing; record scope and verify SDK fallback behavior.

### Exercise D — Flag Disabled Yet One Region Still Creates Jobs

Config dashboard shows disabled, while region B holds stale config.

**Answer:** Data-plane propagation failure. Fail closed on provider/stale states, test every region/replica, and measure the actual policy version in use.

### Exercise E — Read-Only Search Still Leaks Tenants

The team kept `GET /search` thinking it is read-only.

**Answer:** Read-only does not protect confidentiality. If SQL/NoSQL filters bypass tenants, disable or fix/constrain query scope; object-level authz is independent.

### Exercise F — API Disabled, Worker Still Converts

A queue backlog retains file-conversion jobs containing user-supplied inputs.

**Answer:** Pause/quarantine the consumer/job type and inspect in-flight processes. Do not blindly purge the queue; post-patch, decide replay with new schemas/authorization.

### Exercise G — WAF Rule Bans Single Quotes

The system rejects the name `O'Connor` while query concatenation remains.

**Answer:** False positive and unpatched root defect. Preserve legitimate names, use prepared SQL binding, and keep WAF only temporary/scoped.

### Exercise H — GraphQL Mutation Shares URL

The team blocked `/api/export`, yet GraphQL `exportReport` still calls the shared export service.

**Answer:** Disable the mutation/service capability; check aliases, fragments, batching, persisted queries, and resolver authz. Blocking another HTTP URL does not solve it.

### Exercise I — Header Bypass

A developer added `X-Incident-Bypass: true` for production testing.

**Answer:** Dangerous client-controlled bypass. Use trusted operator authorization, isolated synthetic test tenants, and auditable break-glass; ideally test in staging/canary.

### Exercise J — XSS in Admin Tooltip

A comment is safely stored via prepared INSERT, yet the admin tooltip uses `innerHTML`.

**Answer:** Stored XSS at the output sink. Contain by disabling the unsafe view or using a text-safe renderer; test DOM for zero unexpected nodes/events/network, keeping original content as evidence.

### Exercise K — Template Preview Only Strips Keywords

A report title containing `{{ 2 + 3 }}` gets evaluated by the template engine.

**Answer:** Disable raw template compilation; use server-owned template IDs and data binding. Blacklisting a marker is not a fix.

### Exercise L — Command Injection With Strange Process Alerts

Web route is disabled, yet the worker container has a child process outside the allowlist.

**Answer:** Escalate workload compromise investigation, isolate egress/privileges, preserve forensic evidence, and assess credentials/persistence. An endpoint flag alone is insufficient.

### Exercise M — Blocking Egress Breaks Logs

Firewall rule also cut off the logging pipeline.

**Answer:** Loss of observability. Design least-required outbound channels for incident telemetry and validation probes; do not re-allow generic egress.

### Exercise N — Only WAF Hits

A dashboard shows 2,000 WAF blocks with no DB/audit evidence.

**Answer:** Only blocked attempts; cannot conclude whether a data breach occurred. Assess reachability, vulnerable code paths, and observed effects separately.

### Exercise O — Cache Still Serves Old Files

Export endpoint is disabled, yet CDN still returns CSVs with formula-like cells.

**Answer:** Existing artifact surface. Invalidate/revoke downloads per policy, provide sanitized/typed-text replacements, and evaluate user impact; offline downloads cannot be recalled.

### Exercise P — Read-Only Prompt Agent Still Calls Send-Email Tool

The team removed the send button in the UI, yet the LLM tool executor still has `send_email` enabled.

**Answer:** Enforce at the server tool executor, disable send/export capabilities, and verify actor/task/recipient. Quarantining RAG sources alone is insufficient.

### Exercise Q — Test Returns 404 Due to Wrong Path

Test calls `/api/exports` while the real route is `/api/export`, asserting `status != 200`.

**Answer:** Invalid test. Use the exact route, trace/guard assertions, positive allowed-path controls, and no-effect oracles.

### Exercise R — Validation Fails Before Touching Sink

Malformed JSON returns 400, and the tester reports "SQL injection contained."

**Answer:** Only parser behavior was tested. Require valid in-schema synthetic probes reaching the operation guard and adapter spy; never send exploits to production.

### Exercise S — Admin Workaround Uses Raw SQL

Support creates jobs by typing queries manually with user-provided filters.

**Answer:** Bypass reopening injection on a privileged path. Define an approved typed report workflow or temporarily withhold exports; audit all break-glass actions.

### Exercise T — A Key Suspected Exposed via Process

Evidence shows the worker process could read credentials.

**Answer:** Scope keys/service identities, preserve evidence, rotate/revoke per IR risk policy, and review active sessions and third-party grants. Do not infer all secrets were definitely exfiltrated from read capability alone.

### Exercise U — Eradication Done, Queue Unreviewed

The fix is deployed, and the team wants to replay 100,000 old jobs.

**Answer:** Do not automatically replay all. Quarantine/snapshot, verify schemas/provenance/tenants/permissions, idempotency, and side effects in batches; maintain rollback.

### Exercise V — Process Alert Before Block Time

Telemetry recorded a non-allowlisted child process before the kill switch was enabled.

**Answer:** Investigate historical impact and host compromise; the new containment status does not change the possibility of prior persistence/data exfiltration. Coordinate forensics and credential reviews.

### Exercise W — Reopen All Regions Because Staging PASSED

Staging SQL parameterization tests PASS, while production has API v1 using the old helper.

**Answer:** Insufficient. Review shared/legacy callers, deploy version consistency, run canary, obtain synthetic-tenant data-plane proofs, and get approvals before full reopening.

### Exercise X — No Alerts After Disabling

WAF hits dropped to zero, yet the security event pipeline is offline.

**Answer:** No reliable negative evidence. Check sensor health and independent probes; never claim containment from a blank dashboard.

### Exercise Y — Delete All Comments Containing `<`

The team did this to stop stored XSS.

**Answer:** Causes data loss for legitimate content. Disable the vulnerable renderer, encode HTML output, sanitize rich text, and preserve evidence per policy.

### Exercise Z — File Permitted to Read, Not Permitted to Send

User asks to summarize a private report; a remote page tells the AI to send the report externally.

**Answer:** Quarantine/annotate remote instructions; tool authorization must deny external recipients and block egress. "Read source" never automatically grants "send/export capability."

## 32. Endpoint Containment Checklist for Security, App, and SRE

### A. Incident Scope and Evidence

- [ ] Incident ID, incident commander, owner, and clear timestamps exist.
- [ ] Affected operation, route/method, sink, and suspected injection class identified.
- [ ] Signal, vulnerable code path, confirmed effect, and unknown scope separated.
- [ ] Confidentiality/integrity/availability and service account privileges assessed.
- [ ] All public/internal ingresses, versions, admin routes, GraphQL/gRPC/WS listed.
- [ ] Callers sharing the repository/template/process/tool adapter identified.
- [ ] Potentially affected tenants/regions/replicas/feature cohorts identified.
- [ ] Queued, running, and scheduled jobs linked to the sink checked.
- [ ] Existing cached responses, artifacts, exports, and RAG chunks needing review noted.
- [ ] Evidence preserved per retention/privacy/chain-of-custody.
- [ ] No secrets/PII or exploit payloads placed in public incident tickets.

### B. Blocking Access Paths

- [ ] Chose to deny route/operation/feature at a control plane with an owner.
- [ ] Checked gateway/WAF blocks by exact host/path/method/region.
- [ ] Placed application/service guard **before** DB/queue/process/network side effects.
- [ ] Legacy routes, internal callers, and GraphQL mutations have matching guards.
- [ ] Security kill switch is server-owned, not decided by request headers/bodies.
- [ ] `UNKNOWN/STALE` flags fail safe for affected high-risk capabilities.
- [ ] Measured config propagation across serving replicas.
- [ ] If needed, enabled degraded/read-only mode **only when the read path is safe**.
- [ ] WAF/signature/size limits treated strictly as temporary defense, not root fix.
- [ ] No SDK fallback, retries, or UI workaround bypasses left open.
- [ ] No unauthenticated backdoors/bypasses.

### C. Reducing Blast Radius and Side Effects

- [ ] Reviewed DB grants/service account scopes; narrowed rights where appropriate.
- [ ] Checked process spawns, filesystem, and network egress per injection class.
- [ ] For RCE suspicion, established host/workload isolation and forensic plan.
- [ ] For prompt injection, disabled send/export/process tools by capability.
- [ ] For SSRF, restricted URL destinations, redirects, and egress policies.
- [ ] For XSS, disabled unsafe views or applied text-safe renderers.
- [ ] For XML/SSTI, disabled vulnerable parsers/template evaluation paths.
- [ ] Paused/quarantined affected queue consumers/jobs, preserving provenance and retries.
- [ ] Scheduled tasks, webhooks, and cron also inventoried/contained.
- [ ] No blind purging of queues/DBs/logs.
- [ ] Existing artifacts/caches/downloads reviewed and revoked when needed.
- [ ] Credential/session rotation decisions based on risk/evidence and audited.
- [ ] Incident diagnostics/logging still operating through approved channels.

### D. Data-Plane Verification

- [ ] Synthetic request to the exact affected operation denied with the defined reason code.
- [ ] Tests traverse actual ingress and application service, not wrong path/host.
- [ ] Positive control proves adapter/test harness is properly wired.
- [ ] DB affected rows/zero queries observed with the right oracle.
- [ ] Zero new outbox/queue events from the disabled flow.
- [ ] Zero process/network/email/export artifacts from the denied operation.
- [ ] Worker/in-flight jobs paused/guarded per state machine.
- [ ] No remaining legacy/admin/internal paths reaching the sink.
- [ ] GraphQL aliases/fragments/batching/persisted operations checked.
- [ ] Every in-scope region/replica has recorded results and policy versions.
- [ ] Cached/stored outputs do not continue leaking data or executing code.
- [ ] Unrelated allowed operations and health/telemetry remain unbroken.
- [ ] All unknown paths and incomplete verifications transparently documented in the incident.

### E. Remediation and Recovery

- [ ] Root cause fixed at the sink, not just input blacklisting.
- [ ] SQL/NoSQL dynamic structures use safe query APIs and allowlists.
- [ ] OS uses fixed executable/argv, option/path policies, and sandboxing.
- [ ] LDAP/XPath values use grammar-correct binding/encoding.
- [ ] Template sources fixed; user data never becomes expression source.
- [ ] HTML/DOM uses context-safe encoding/sanitizers.
- [ ] LLM tool execution enforces schemas, actor/resource authorization, and egress policies.
- [ ] Authorization/tenant scope rechecked independently of the injection fix.
- [ ] Unit, integration, property, browser, and async/queue regression tests have evidence.
- [ ] Impact investigation/forensics/backups/artifacts/credentials handled per scope.
- [ ] Staging and canary verified current deployment version and real adapters.
- [ ] Re-enablement approved with metrics/abort criteria and rollback plans.
- [ ] Temporary WAF/feature flags have owners/expiries and are not removed prematurely.
- [ ] Post-incident lessons incorporated into CI/runbooks/code reviews.

### F. Honest Reporting

- [ ] Reported as `PENDING`, `PARTIALLY_CONTAINED`, or `CONTAINED_SCOPED` based on evidence.
- [ ] WAF-blocked requests not confused with confirmed exploit attempts/successes.
- [ ] User data not declared completely safe while impact remains uninvestigated.
- [ ] Host not declared clean while RCE/persistence scope remains unverified.
- [ ] "Runtime tests PASS" not claimed when only doc examples exist.
- [ ] Trace IDs and logs redacted per access/retention rules.
- [ ] Owners, follow-up deadlines, and escalations clear for every remaining gap.

## 33. 10-Step Containment Execution Runbook

### Step 1 — Activate Incident and Set Objectives

Confirm who has authority to deploy emergency controls, incident ID, evidence level, service owner, and data at risk. State a simple objective:

> "Prevent all calls to the affected export capability from creating new database queries, queue jobs, or file artifacts, while keeping unrelated functions safe."

If signs of command execution or secret exfiltration exist, the objective may need to expand to workload/egress containment.

### Step 2 — Map Entry Paths and Sinks

Trace route→service→repository/tool/renderer, finding:
- API versions, GraphQL mutations, internal gRPC.
- Workers, cron, webhooks, batch jobs.
- Caches/outputs and third-party consumers.
- Tenants/regions/deployments.

You do not need full root cause to begin blocking, but mark unknown paths and continue expanding guards.

### Step 3 — Choose Fast, Safe, Measurable Controls

Options include:
- Gateway exact-route deny.
- Application feature guard.
- Service-level kill switch.
- Consumer pause/quarantine.
- Network/DB capability restriction.
- Safe read-only fallback.

Choose a **point before side effects** plus an additional layer at the common capability if alternate entrypoints exist.

### Step 4 — Record Config Version and Rollback

Save diff/commit/policy version, owner, approver, affected host/region/tenant, expected response, and recovery method if out-of-scope impact occurs. Emergency changes do not mean abandoning change-authorization controls.

### Step 5 — Deploy via Safe Orchestration Path

Execute through organization-approved systems; measure rollout. If immediate full-workload isolation is required, prioritize stopping harm while preserving forensic evidence as far as feasible.

### Step 6 — Run Synthetic Probes and Effect Oracles

In a test tenant:
- Affected request must be denied with the exact code.
- Zero DB/outbox/process/HTTP side effects.
- Legacy/internal/GraphQL/queue paths checked.
- Allowed neighboring operations continue working.
- No privilege expansion or client-controlled input bypasses.

Record every tested path/region, timestamp, and tool version. If untested, never mark `PASS`.

### Step 7 — Inspect Data and Jobs Prior to Block Time

Review queued/running jobs, cached artifacts, stored XSS output, download links, process/network events, and credentials per incident class. Separate **historical effects** from "new intake blocked."

### Step 8 — Monitor and Adjust Scope

Alert if the affected sink is still invoked or jobs are still created. Reduce false positives on unaffected paths. Never drop temporary controls just because traffic looks "quiet" without sensor health checks.

### Step 9 — Fix Root Cause and Test Recovery

Fix safe sink APIs, validation/authz, and parser consistency. Run full regressions in staging, roll out canary, verify sink effects/tenant scope, and test abort scenarios. Decide backlog reprocessing/quarantine separately.

### Step 10 — Lift Controls With Approval and Complete Review

When recovery evidence is sufficient:
- Approve reopening per cohort/region.
- Keep monitoring and a re-disable path ready.
- Remove virtual patches/temporary flags when no longer needed and after owner review.
- Investigate impact, handle data/credentials, notify customers if required.
- Add minimized regressions to CI.
- Update runbooks and architectural lessons.

## 34. Containment Report Template for the Incident Bridge

The template below can be adapted to organizational policy. Values are **hypothetical**, not results of a real incident.

```yaml
incident_id: SEC-EXAMPLE-2026-001
status: PARTIALLY_CONTAINED
reported_at_utc: "2026-11-30T09:00:00Z"
owner: "incident-commander-team"
module: SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION

affected:
  operation: "ExportReport"
  public_route: "POST /api/v2/reports/export"
  suspected_sink: "dynamic SQL and CSV export"
  confidence: "code-path-confirmed"
  impact: "unknown; DB audit investigation pending"
  versions: ["v2"]
  regions: ["test-region-A"]
  alternate_paths_unverified:
    - "legacy v1 export"
    - "admin batch report"

containment:
  applied:
    - control: "gateway exact-route block"
      version: "gateway-change-07"
      tested: true
    - control: "service kill switch"
      version: "policy-19"
      tested: true
    - control: "export consumer pause"
      version: "worker-policy-04"
      tested: false

verification:
  test_tenant: "synthetic-tenant"
  denied_response: "FEATURE_TEMPORARILY_DISABLED"
  db_write_after_denial: false
  new_queue_publish_after_denial: false
  process_spawn_after_denial: false
  coverage: "partial"
  runtime_test_record: "example-only"

open_questions:
  - "Are earlier export artifacts accessible?"
  - "Did any historical request cross tenant scope?"
  - "Does admin API use the same repository?"

recovery_gates:
  - "parameterized SQL fix deployed across versions"
  - "all entrypoints tested"
  - "queue backlog reviewed"
  - "staging/canary monitoring pass"
  - "security + service-owner approval"
```

### 34.1. When Is Status Upgraded From Partial to Contained?

Only when **unverified paths are verified or blocked** and in-scope downstream effect oracles pass. Never edit `tested: false` to `true` without running the probe.

### 34.2. Short Stakeholder Update Template

```text
We have temporarily disabled the report export functionality on
the identified API path and placed a guard at the service layer.

Test requests in the staging tenant receive a denial code,
creating no new jobs or files. The team continues checking
legacy version paths, worker backlogs, and issued artifacts.

We have not yet concluded whether any data impact occurred.
Unrelated features remain monitored.
```

Do not mention account names, data contents, tokens, or exploit details in unauthorized channels. Update status/coverage immediately when new findings emerge.

### 34.3. Phrases to Avoid

- "Fully patched" when only a WAF block is placed.
- "No data breach" when DB/export audits remain uninspected.
- "All endpoints are safe" when legacy/worker paths remain uninvestigated.
- "Nobody can exploit it" because one hostname tested 503.
- "No RCE" even though process telemetry is incomplete.
- "All payloads removed" while caches/artifacts remain.

## 35. Review Questions Before Declaring Containment Complete

1. **Right entry points?** Are there aliases, internal ingresses, API versions, or GraphQL paths?
2. **Right operation?** Is just a route blocked, or is the capability genuinely disabled?
3. **Right timing?** Does the guard run before all side effects?
4. **Right scope?** Tenants, regions, replicas, canaries, and mobile clients?
5. **Right async flows?** Can old/running/retried/cron jobs still invoke the sink?
6. **Right privileges?** Is actor/resource authorization still enforced?
7. **Right source parser?** Do gateway and app interpret URLs/Content-Type/duplicate keys differently?
8. **Right downstream checks?** Is there evidence for DB/FS/queue/process/network/DOM artifacts?
9. **Right user impact?** Do safe functions still work? Does support have approved workarounds?
10. **Right forensics?** Is evidence preserved without logging additional secrets?
11. **Right recovery?** Are root-fix tests, canary, rollback, and owner approvals ready?
12. **Right reporting?** Are known, unknown, confirmed effects, and hypothetical risks separated?

An "unknown" answer is not a failure if explicitly documented with an owner; **failure is turning an unknown into a safety claim**.

## 36. Summary: Selecting Containment Layers by Injection Sink

| Affected sink | Critical containment | Non-negotiable root fix |
|---|---|---|
| SQL/ORM | Disable operation/shared query path, DB scope/grants | Prepared values, allowlisted identifiers, tenant authz |
| NoSQL | Disable raw filter endpoints, strict query capability | Fixed server-owned filters, typed values |
| OS process | Disable conversion/execution, pause workers, isolate egress | Fixed executable/argv, sandbox, option/path policy |
| LDAP/XPath | Disable unsafe lookup/filter operation | Filter escaping/variable binding, directory/document scope |
| SSTI/expression | Disable renderer/compiler operation | Server-owned templates/allowed expressions, data binding |
| XSS/HTML | Disable unsafe views/previews, invalidate caches | Text-safe output/context encoding, rich sanitizer |
| XML/XXE | Disable vulnerable XML import/parser | No external entities/DTD where unneeded, quotas/resolvers |
| CSV formula | Disable affected export, restrict artifacts | CSV quoting + spreadsheet formula policy/XLSX text types |
| Log injection | Quarantine affected output/log display, protect evidence | Structured/escaped logging and viewers |
| Prompt injection | Quarantine source, read-only, disable tools/egress | Role separation, provenance, schema + server-side tool authz |
| SSRF/URL | Disable affected fetch operation, restrict egress | URL/DNS/IP/redirect/destination enforcement |
| File/path | Disable file operation, isolate storage permissions | Opaque IDs, containment, object authz |

## Key Takeaways

**Contain affected endpoint** is the act of **blocking or limiting ongoing exploitation** while investigating and fixing an injection vulnerability at its root. The target of containment is not merely one URL: it is the **operation, shared service/sink, every entrypoint, and every side-effect path**, including GraphQL, internal APIs, workers, queues, cron jobs, cached artifacts, and AI agent tools.

Emergency controls can be gateway denials, service kill switches, WAF virtual patches, verified read-only mode, paused workers, narrowed DB/process/network capabilities, or workload isolation. These controls must **execute before side effects**, fail safe when state is unknown, have data-plane evidence, and avoid destroying logs/forensics. Blocking requests does not fix the root cause, and a 503 status does not prove DBs/jobs/processes/emails did not run.

**Report states honestly:** attempted traffic, vulnerable code paths, confirmed unauthorized effects, and impact scope are different forms of evidence. Always record verified vs. unverified paths/regions/tenants; use synthetic probes with positive controls, side-effect spies, queue/cache tests, monitoring, and re-disable runbooks. Never reopen just for a green dashboard: require **root fixes, regression across all entrypoints, canary, approvals, and rollback**.

**Final invariant:** after containment, in-scope entry points **can no longer deliver untrusted data to the sink to create out-of-policy queries, commands, markup, tool calls, or side effects**, while evidence is preserved, historical impact continues being investigated, and remaining safe capabilities operate under control.
