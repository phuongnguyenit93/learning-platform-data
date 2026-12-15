# Incident Runbook Applied: Production Checklist for Injection Incidents and Safe Response Actions

## 1. What Does "Incident Runbook Applied" Mean Before Production?

An **incident response runbook** is an operational document specifying **when it triggers, who decides, which signals to inspect, which actions to take, abort conditions, and how to verify outcomes**. For injection vulnerabilities, runbooks help on-call responders act whenever untrusted data is interpreted by applications, interpreters, or agent systems as **SQL/NoSQL, OS commands, LDAP/XPath filters, templates/expressions, HTML/JavaScript, or tool-call instructions**.

On a production checklist, **"Incident runbook applied"** passes only when the runbook goes far beyond "notify the security team." It must provide **executable procedures matching the live runtime**, accountable owners, and rehearsal/drill evidence. Stale docs, responders lacking access rights, or dangerous raw commands lacking guardrails **fail to PASS**.

This lesson belongs to the **Production Checklist** chapter of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module studies injection where untrusted inputs cross trust boundaries and turn into privileged syntax or actions—covering SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection—with root-cause fixes rooted in **parameterization, output encoding, and context-aware testing**. Runbooks focus on **pinpointing issues, containing damage, preserving evidence, recovering state, shipping fixes, monitoring, and preventing recurrence**.

### 1.1. Learning Objectives

After this lesson, you can:

1. Author runbooks specifying **triggers, owners, permissions, decision trees, execution steps, and post-checks**.
2. Distinguish findings, suspicious activity, confirmed vulnerable paths, confirmed incidents, and impact investigations.
3. Assess severity based on attacker control, reachability, privilege, data sensitivity, and evidence rather than single keywords.
4. Execute containment without destroying evidence, corrupting data, or locking out innocent tenants.
5. Pick sink-appropriate actions across SQL/NoSQL, shell, SSTI/XSS, prompt injection, and sibling interpreters.
6. Design patches using safe APIs paired with regressions asserting **zero unauthorized side effects**.
7. Manage workers, queues, retries, stored/second-order inputs, credentials, egress, and multi-tenant blast radius.
8. Perform canary rollouts and safe rollbacks without resurrecting vulnerable builds.
9. Record status, timelines, communications, and evidence safely regarding sensitive data.
10. Rehearse runbooks to verify on-call responders can actually execute them before production launch.

### 1.2. Runbooks Never Replace Secure Code

Rate limiting, WAF rules, disabling routes, or revoking tokens cut blast radius, yet **an injection path remains dangerous whenever sinks still concatenate data into syntax**. Root-cause remediation demands proper APIs: prepared queries, typed DSLs, fixed process argv, trusted template sources, DOM text APIs, contextual encoding, and backend tool authorization.

### 1.3. An Auditable Statement

Write:

> "Runbook `IR-INJECTION-01` has primary and backup owners; revision reviewed against live API/worker versions; alert triggers and security reports route to on-call; steps to pause exports, preserve audit evidence, and recover safely were drilled in staging; patch PASS/BLOCKED test criteria are defined."

Never write merely "Runbook: yes."

## 2. Distinguish Runbooks, Playbooks, Incident Plans, and Investigation Records

These artifacts relate closely yet serve distinct purposes:

| Document | Goal | Core Contents |
| --- | --- | --- |
| Incident response policy/plan | Define organization and authority | Severity tiers, escalations, decision rights |
| Injection playbook | Strategy per incident class | Triage, containment classes, impact logic |
| Operational runbook | Execute a concrete step cleanly | Preconditions, steps, checks, undo |
| Alert specification | Detect and route signals | Signal, threshold, owner, false-positive tuning |
| Change/release plan | Roll out patches cleanly | Build evidence, canary gates, safe rollback |
| Recovery procedure | Repair downstream impact | Backups, transactions, data owners, audits |
| Post-incident report | Institutional learning | Timeline, root cause, action items |

**Mature teams link them seamlessly**; terminology matters less than ensuring on-call responders move smoothly from alert to safe decisions and actions.

### 2.1. "Executable" Procedures Need Complete Context

Every step must state **where it runs**, required permissions, expected impact, success verification, and abort/undo mechanics. "Pause queue" must specify exact queue/worker names, who holds pause rights, where backlog queues wait, and resume preconditions—never drop generic shell commands meant to paste anywhere.

### 2.2. Runbooks and Automation

Automation speeds repetitive tasks yet demands scoped permissions, logging, confirmation gates on destructive actions, and safe defaults. Never let raw alerts or LLM outputs run privileged commands unchecked.

### 2.3. Runbooks Are Living Documents

A runbook valid for an older DB driver can break after schema migrations, cloud region moves, or adding AI tool connectors. Bind owners, versions, and review triggers whenever architecture shifts.

## 3. Minimum PASS Criteria for Production

A checklist entry **"Incident runbook applied"** generally requires seven pillars:

| Pillar | Expected Evidence |
| --- | --- |
| Scope | Inventoried services, endpoints, sinks, tenants, queues, dependencies |
| Detection | Alert/report intake routing to 24/7 or SLA-appropriate responders |
| Coordination | Incident commander, service owner, AppSec, SRE, backup contacts |
| Execution | Guardrailed containment with approvals, verification, and undo |
| Evidence | Minimal logs, versions, and audits accessible cleanly under ACLs |
| Recovery | Strategies for patches, tests, canaries, rollbacks, queues, data, secrets |
| Validation | Documented tabletop or staging drill with outcomes and follow-ups |

### 3.1. PASS Does Not Require Predicting Every Payload

Runbooks cannot forecast every exploit string or third-party outage. They require **safe decision rules** under uncertainty: rapid escalation, suspending privileged actions, preserving forensic integrity, and forbidding reckless production probes.

### 3.2. Mandatory Content vs. Feature-Dependent Scope

If a service lacks LDAP/XPath, mark those rows N/A with rationale. If a service executes LLM tools while runbooks omit tool permissions, egress, and approvals, that is a **scope gap** that cannot be skipped.

### 3.3. Single Current Source of Truth

Publish a stable link to the authoritative active version stating owners, applicable environments/versions, and maintenance triggers—never force responders to hunt across conflicting stale copies.

## 4. Step-by-Step Runbook Template

Practical outline:

~~~text
Runbook ID and title:
Supported service/environment/release:
Version, last reviewed, document owner:
On-call, backup, incident commander, contacts:
Entry criteria / triggering alert:
Severity guidance and escalation:
Known safe prerequisites and access:
Affected endpoints, workers, queues and data stores:
Trust boundaries and suspected injection sinks:
1. Verify signal and scope
2. Preserve evidence
3. Select and apply containment
4. Verify containment
5. Investigate impact
6. Design and test root-cause fix
7. Deploy under approved controls
8. Verify all instances/consumers
9. Recover data/credentials/queues if required
10. Monitor and close when criteria pass
Rollback / safer fallback:
Communication / audit / notification:
Drill date and results:
Open questions / exceptions:
~~~

This is a **content skeleton**, not a mandate to spawn extra files; teams may host it in ticketing systems, wikis, on-call portals, or runbook registries.

### 4.1. Designing Safe Commands

Whenever runbooks list executable commands, enforce **cluster/context/namespace/resource pre-checks**, target verification prompts, owner approvals on destructive steps, redacted output logging, and recovery checks. Prefer RBAC-governed administrative APIs over ad-hoc raw shells.

### 4.2. Preconditions and Abort Conditions

DB isolation might be unsafe mid-failover or disrupt critical unrelated traffic. Runbooks must explicitly permit **halting and escalating** rather than forcing blind execution.

## 5. Roles and Responsibilities (Practical RACI)

| Role | Primary Responsibility | Never Do Alone Without Approval |
| --- | --- | --- |
| Incident commander (IC) | Severity, priorities, final calls, timeline | Edit DBs directly without ownership/rights |
| On-call service owner | Inspect code paths, endpoints, patches | Declare "no impact" lacking proof |
| AppSec / security responder | Assess sinks/boundaries, guide containment/tests | Pull customer data beyond investigation scope |
| SRE / platform | Gateways, deploys, rollbacks, telemetry | Roll back onto known vulnerable images |
| Database / data owner | Grants, audits, query scopes, repairs | Run bulk data edits lacking backups/approval |
| IAM / security operations | Service identities, secrets, egress | Rotate shared keys uncoordinatedly causing outages |
| Frontend / client owner | DOM, output encoding, SDK parity | Assume server fixes cured every client XSS path |
| LLM / agent owner | Tool registries, model contexts, approvals | Substitute system prompts for backend AuthZ |
| Product / support / comms | Customer impact assessment, messaging | Announce unconfirmed exfiltration publicly |
| Legal / privacy / compliance | Regulatory and contractual obligations | Rely on unverified technical claims |

### 5.1. Primary and Backup Responders

Listing the author's name never suffices. Maintain live **rotations, schedules, and escalation chains**, plus fallback plans when primary on-call or secrets systems go unreachable.

### 5.2. Clear Decision Authority

Disabling features impacts customers; revoking keys breaks integrations; data repairs alter auditable records. Name **exact approvers**, emergency override authority, and post-decision logging rules.

### 5.3. Watch Conflicts of Interest

Hotfix authors know code deepest, yet security-critical reviews or customer-data actions benefit from independent verification per policy.

## 6. Runbook Trigger Conditions

Trigger runbooks upon **triage-worthy signals** rather than waiting for full exploitation proof.

| Signal | Example | Initial Triage Focus |
| --- | --- | --- |
| Vulnerability report | User/bounty flags SQL concatenation | Verify code path and live reachability |
| SAST / security lint | Raw `eval`, `shell=True`, dynamic SQL | Trace source -> sink and production exposure |
| WAF / IDS anomaly | Surges matching injection signatures | Check false positives, scope, HTTP outcomes |
| DB anomaly | Odd query shapes, bulk reads, rogue writes | Correlate actors, service accounts, grants |
| Runtime / process anomaly | Renderer spawns odd children, strange egress | Identify process owner and context |
| Browser / CSP signal | DOM sink hits or script violations | Verify client builds and affected routes |
| LLM tool anomaly | Tool proposals clash with user intent | Audit tool authorization receipts |
| Customer report | User spots another tenant's data | Prioritize access-control / tenant boundaries |
| Reliability / DoS alert | CPU spikes, query timeouts, queue backups | Diagnose resource bounds alongside injection |
| Secret exposure report | Tokens/keys leak in responses/logs | Preserve evidence and rotate/revoke scoped keys |

### 6.1. Never Treat "Zero WAF Alerts" as Clean

Single targeted requests or internal queue workers skip WAFs effortlessly. Signatures are not root-cause proof—verify source -> interpreter paths and live rights.

### 6.2. Signals Do Not Prove Impact Automatically

Static SQL concatenation flags prove vulnerable paths, not confirmed unauthorized reads; conversely, missing logs prove nothing clean. Track **`suspected`**, **`confirmed vulnerable path`**, **`confirmed exploitation`**, and **`impact unknown`** clearly.

### 6.3. Permitted Immediate Triager Actions

Read authorized logs/metadata, inspect code and deploy versions, open incident tickets, page on-call, and enable redacted telemetry. Never launch exploit payloads against production or trigger side effects just to "prove it works."

## 7. Severity and Escalation Decisions

Severity cannot derive solely from payload strings. An unreachable internal admin endpoint differs sharply from an unauthenticated public endpoint querying multi-tenant tables.

### 7.1. Assessment Factors

1. **Attacker control:** public anonymous, authenticated tenant, admin, partner feed, or RAG source?
2. **Reachability:** is the code path actively running in production?
3. **Sink capabilities:** DB read/write, OS shell, templates, DOM, files, or external tools?
4. **Privileges:** DB grants, OS UID, cloud IAM scopes, and egress?
5. **Data sensitivity:** PII, credentials, financial reports, tenant boundaries?
6. **Blast radius:** single record, single tenant, shared infra, or full fleet?
7. **Evidence tier:** latent bug, active probing, or confirmed side effects?
8. **Likelihood / urgency:** prerequisites, auth barriers, exposure window?
9. **Availability:** active DoS, queue stalls, or DB saturation?
10. **Operational trade-offs:** will containment disrupt critical legitimate traffic?

### 7.2. Illustrative Decision Matrix (Not Universal Standard)

| Scenario | Attention Tier | First Action |
| --- | --- | --- |
| Public high-privilege SQL/shell sink | Emergency triage | Verify, safely contain, page IC + AppSec |
| Evidenced cross-tenant leak | Emergency / High | Cut exposed path, involve DB/data owners |
| Authenticated SSTI on secret-mounting worker | High | Pause renderer/job path, review privileges |
| DOM injection isolated to internal preview | Depends on reachability | Inspect browser paths, builds, viewer roles |
| Unreachable static finding | Investigate | Confirm reachability assumptions, add tests |
| GraphQL / regex CPU spike | Availability incident | Tighten complexity/concurrency caps, track root |
| RAG prompt triggers privileged tool proposals | High per tool impact | Disable risky tool, inspect authorization audit |
| False positive in test fixture | Not an incident | Tune rule/scope, preserve review trail |

### 7.3. Organizational Clocks and Legal SLAs

Response timers, notification deadlines, and regulatory reporting come strictly from **company incident policies and applicable laws**—never hardcode arbitrary legal deadlines inside engineering runbooks.

### 7.4. Escalate Under Missing Information

When DB grants, production reachability, or secret exposure remain unverified, **record `unknown` and pull in owners**. Never downgrade severity merely because data is missing.

## 8. Incident Lifecycle: From Detection to Closure

~~~mermaid
flowchart TD
    A["Signal / report"] --> B["Open case, assign IC and owner"]
    B --> C["Triage + scope + preserve evidence"]
    C --> D{"Active abuse or high risk?"}
    D -->|Yes| E["Proportionate containment"]
    D -->|No| F["Investigate source→sink"]
    E --> V["Verify containment and side effects"]
    V --> F
    F --> G["Impact and trust-boundary analysis"]
    G --> H["Design safe API patch + tests"]
    H --> I["Review and staging verification"]
    I --> J["Canary / controlled rollout"]
    J --> K{"Security + reliability gates pass?"}
    K -->|No| L["Pause rollout, containment, fix safe path"]
    L --> H
    K -->|Yes| M["Full fleet + worker verification"]
    M --> N["Data / secrets / queue recovery"]
    N --> O["Monitor, communication and closure"]
    O --> P["Postmortem + regression guardrails"]
~~~

### 8.1. Track Distinct States

- `NEW / TRIAGING`: initial signal logged.
- `SUSPECTED`: investigating plausibility.
- `CONFIRMED_VULNERABLE`: unsafe source -> sink confirmed.
- `CONTAINED`: abuse vector blocked/throttled while unpatched.
- `PATCH_READY`: reviewed and tested fix built.
- `CANARY / ROLLING_OUT`: progressive deployment underway.
- `PATCHED_FLEET`: every affected API, worker, and client updated.
- `RECOVERING`: repairing data, rotating keys, draining queues.
- `MONITORING`: observing stability and guardrails.
- `CLOSED`: evidenced and signed off cleanly.

Multiple states often overlap (e.g., fleet patched while impact recovery continues); track **per-workstream statuses** when ticket tools allow only one top-level status.

## 9. Action-Oriented "First 15 Minutes" Triage Flow (No Fixed SLA)

Calling this the "first 15 minutes" organizes fast-response steps rather than setting a contractual SLA. Execute proportionally to risk and access rights:

1. Open an incident ticket with UTC timestamps, reporter/source, service, and release hash.
2. Assign IC, technical owner, and access-scoped comms channel.
3. Verify whether telemetry reflects live deployments or test fixtures.
4. Pick a representative redacted `requestId`/`traceId` without copying sensitive payloads around.
5. Trace entrypoint, source, sink, and actor scope from authorized code/telemetry.
6. Record explicit **knowns vs. unknowns** without guessing exfiltration.
7. Check for active abuse, data corruption, or availability saturation.
8. Apply minimal-disruption containment blocking the suspected path.
9. Record **preconditions and approver** ahead of production edits.
10. Post-action, verify HTTP responses, metrics, side effects, and worker paths.
11. Preserve forensic evidence before wiping logs or rotating tokens blindly.
12. Set update cadence and owners for root fix, impact, and comms.

### 9.1. Never Bypass Missing Permissions

If responders lack DB or account access, follow **escalation contacts**. Runbooks must never encourage password sharing or ad-hoc privilege workarounds.

### 9.2. Never Shut Off All Logging to Quiet Noise

Logs carry risk yet anchor forensics. Apply **redaction, ACLs, retention, and ingestion protections** with observability owners instead of killing telemetry completely.

## 10. Preserve Evidence Without Opening New Leaks

Injection evidence can contain bodies, SQL strings, headers, tokens, `stderr`, or prompts. Retain enough **to rebuild timelines** without leaking sensitive fields broadly.

### 10.1. Commonly Needed Evidence

| Category | Examples | What to Protect |
| --- | --- | --- |
| Deployment | Build hashes, image digests, feature flags | Config access ACLs |
| Request metadata | UTC timestamps, route templates, request IDs, actor types | PII and token redaction |
| Gateway / WAF | Rule IDs, normalized actions, source context | False positives, spoofed headers |
| App traces | Call paths, error classes, operations | Raw payloads, stacks, secrets |
| Database audits | Roles, query classes, affected record scope | Bind values and customer data |
| Processes | Executable identities, argv policies, UID/caps | Paths, tokens, host secrets |
| Queues | Event IDs/versions, enqueue/retry timestamps | Message payloads, tenant data |
| Object storage | Artifact IDs, ACL edits, signed link states | Direct URLs, raw object keys |
| LLM / tool audits | Source provenance, proposal types, authorized actions | Raw prompts, secrets, tools |
| IAM | Key IDs, grants, revocation/rotation events | Secret material |

### 10.2. Chain of Custody

When legal or forensic mandates apply, record sources, collectors, timestamps, storage locations, ACLs, and checksums/immutable retention—never paste raw user payloads into public channels or wide tickets.

### 10.3. Never Treat Raw Payloads as Instructions to Downstreams

LLM log analyzers can suffer indirect prompt injection from raw logs. Label logs **`untrusted data`** and use sanitized synthetic fixtures for internal sharing.

### 10.4. Never Infer Zero Impact From Missing Evidence

If audit logging wasn't active pre-incident, record `impact_unknown_due_to_logging_gap` (an illustrative state) rather than claiming no leak occurred.

## 11. Trace Source -> Transform -> Sink -> Effect

Look past labels like "SQL injection" to map exact boundary crossings:

~~~mermaid
flowchart LR
    S["Untrusted source: HTTP / DB / queue / RAG"] --> P["Parse / transform"]
    P --> A["AuthN / AuthZ / tenant context"]
    A --> K["Safe API or unsafe interpolation"]
    K --> I["SQL / shell / template / DOM / tool interpreter"]
    I --> R["Data / file / browser / network effect"]
    T["Threat model + privileges"] -.-> I
    E["Tests + audit evidence"] -.-> R
~~~

### 11.1. Practical Triage Questions

- Who controls each field? Can callers switch types, nest objects, alter encoding, or batch calls?
- Was data stored/reloaded from a cache or queue?
- Do downstream transforms decode again or append syntax?
- Does the interpreter receive **data values** or **executable source**?
- Did auth derive from server tokens or raw caller-supplied tenant IDs?
- Which DB, OS, file, and network rights does the runtime hold?
- Were real side effects committed, or only latent code paths found?
- Do error/fallback branches resurrect legacy sinks?
- Do sibling routes, workers, or regions share the same helper?

### 11.2. Verify Without Live Production Exploitation

Confirm via source paths, call graphs, authorized audits, and **synthetic staging reproductions**—never query live customer rows, dump credentials, or mutate production records to prove findings.

### 11.3. Distinguish Syntax Bugs From Permission Flaws

Parameterized SQL still leaks cross-tenant records without AuthZ; authenticated callers still lack permission to run shell commands. Track **both boundaries**.

## 12. Pick Containment Targeting Exact Capabilities

**Containment** halts exploitation and overload while patches bake. Target the **dangerous capability**, not just one input string.

| Control | When to Consider | Must Verify |
| --- | --- | --- |
| Disable route / feature | Unsafe path can be toggled off | Workers and internal callers cannot bypass |
| Restrict operation | Only one sub-feature holds the risky sink | Critical workflows remain intact |
| Tighten DB grants | Wide DB read/write blast radius | Authorized queries don't fail unnecessarily |
| Pause queue workers | Stored payloads execute asynchronously | Backlog stays preserved without retry storms |
| Restrict egress | Suspected outbound leak or tool abuse | Critical dependencies stay reachable |
| Revoke / rotate keys | Suspected secret compromise or replay | Coordinated consumer rollout |
| Rate / complexity caps | Volume/cost overload or DoS | Never mistaken for root injection fix |
| Read-only mode | Suspected unauthorized mutations | Read-disclosure impact tracked separately |
| Block vulnerable image | Auto-rollback threatens reopening flaw | Safe fallback or feature-off path exists |

### 12.1. Auditable Execution Sequence

1. Pinpoint attacker control, interpreter capability, and reachable paths.
2. Choose the narrowest control blocking the primary risk.
3. Double-check target environment, tenant, region, build, and operator rights.
4. Log owner/approver, expected impact, and abort criteria.
5. Snapshot fragile evidence ahead of state mutations when safe.
6. Execute via reviewed admin tooling.
7. Verify **HTTP responses plus queues, DBs, files, and network effects**.
8. Record timestamps, outcomes, and safe re-enable conditions.

### 12.2. Never Claim Payloads Filtered = Fixed

WAF rules and character denylists curb volume yet miss alternate encodings and internal paths. Root patches require sink-appropriate APIs.

### 12.3. Avoid Knee-Jerk Fleet Restarts

Mass restarts wipe memory artifacts, spark retry storms, and hurt uptime. Whenever restarts are necessary, capture evidence first, stage scopes, and verify results.

## 13. Runbook for SQL Injection

**Triggers:** code review / SAST flags raw SQL concatenation; DB audits show weird query shapes/rows; users report cross-tenant leaks or SQL parser errors.

### 13.1. Triage

Trace routes, repositories, stored procedures, drivers, whether input hits **statement text** or bound params, dynamic identifiers, and raw ORM fragments. Inspect DB grants, actor/tenant context, active statements, shared workers/crons, and impact receipts.

### 13.2. Containment

Disable dynamic queries/exports temporarily; tighten DB role permissions per risk; enable read-only modes on write risks; cap query timeouts/concurrency under overload—executed under DBA/service owner approval.

### 13.3. Core Patch

~~~python
# ANTI-PATTERN: user string enters SQL syntax.
sql = "SELECT id FROM reports WHERE id = '" + raw_id + "'"

# Preferred: statement and parameters separated cleanly.
cursor.execute(
    "SELECT id FROM reports WHERE id = %s AND tenant_id = %s",
    (report_id, actor.tenant_id),
)
~~~

`%s` fits certain Python DB-API drivers; match exact driver syntax. For column/sort/table names, enforce **trusted enum mappings / identifier APIs**, never scalar binding. Inspect stored procedures for dynamic SQL concatenation too.

### 13.4. Regressions and Post-Checks

- Statement grammar stays invariant across varying inputs.
- Drivers bind values; invalid dynamic sorts fail cleanly.
- Tenant A never reads/writes Tenant B records.
- DB errors never expose queries, params, or stacks.
- Workers, batches, and ORM helpers retain zero legacy concat paths.
- Live DB grants, locks, and versions match targets across every deployment.
- Any unauthorized mutations enter dedicated data-repair tracks.

## 14. Runbook for NoSQL Operator Injection

**Triggers:** scalar fields like `username` accept JSON objects; APIs forward client filters raw to `find`/`update`; anomalous operator trees or query spikes appear.

### 14.1. Triage and Containment

Inspect driver operator semantics, raw payload shapes, tenant predicates, and exposed routes. Restrict arbitrary filter endpoints or add typed filter validation gates; throttle expensive queries under DoS.

### 14.2. Patch

~~~javascript
// Unsafe when req.body may contain arbitrary nested objects:
await collection.find(req.body.filter).toArray();

// Proper direction: strict primitive schema + code-owned operators.
const username = UsernameSchema.parse(req.body.username);
await collection.find({
  tenantId: actor.tenantId,
  username: { $eq: username },
}).toArray();
~~~

`UsernameSchema` must reject arrays/objects, cap lengths, and drop unknown keys. If advanced filter DSLs are needed, whitelist fixed fields, operators, nesting depths, and authorization.

### 14.3. Regressions

Nested operator objects fail ahead of DBs; servers build query shapes preserving tenant scope with zero unexpected writes across both HTTP handlers and legacy queue consumers.

## 15. Runbook for OS Command and Argument Injection

**Triggers:** inputs reach `shell=True`/`os.system`, dynamic binaries/flags, odd child spawns, or strange converter egress.

### 15.1. Triage

Audit exact executables, shell wrappers, argv assembly, OS UID/FS/network privileges, mounted secrets, and CLI flag parsing—assessing both **shell syntax injection** and **option/argument injection**.

### 15.2. Containment

Pause affected command endpoints and workers; lock down egress and secret mounts; preserve process/queue forensics. Never execute ad-hoc test commands on production.

### 15.3. Patch

~~~python
import subprocess

FORMATS = {"pdf": "--format=pdf", "csv": "--format=csv"}

def render(fmt, trusted_path):
    if type(fmt) is not str or fmt not in FORMATS:
        raise ValueError("INVALID_FORMAT")

    return subprocess.run(
        [
            "/usr/local/bin/report-renderer",
            FORMATS[fmt],
            "--",
            trusted_path,
        ],
        shell=False,
        check=True,
        timeout=30,
    )
~~~

`report-renderer` and `--` are illustrative—confirm real binaries support option terminators and resolve `trusted_path` strictly from authorized asset IDs. Remember `shell=False` never stops binaries from parsing leading `-` operands as flags.

### 15.4. Regressions

Spy runners verify binary, argv, timeout, and `shell=False`, with invalid inputs emitting **zero spawns**; isolated sandboxes confirm FS, egress, secret limits, retries, and legacy paths.

## 16. Runbook for SSTI and Expression Injection

**Triggers:** untrusted text compiles in template engines, expression evaluators, or stored custom rules; worker traces reveal dynamic template sources.

### 16.1. Triage

Separate **template source** from template variables. Inspect exposed engine globals, file/network helpers, method calls, includes, tenant authoring bounds, mounted secrets, and legacy fallbacks.

### 16.2. Containment

Halt user-authored template compilation, lock down to trusted template IDs, pause consumers reading stored dynamic expressions, and preserve records needing migration—without wiping valid customer data merely containing `{{...}}`.

### 16.3. Patch

~~~python
# ANTI-PATTERN when user_text becomes template source.
render_template_string(user_text)

# Preferred when business logic only fills placeholders:
render_template("approved_notification.html", body=user_text)
~~~

If user-authored templates are product-critical, isolate via restricted ASTs/grammars, tight capability/time quotas, sandboxes, approvals, and dedicated tests. Autoescaping addresses XSS output only, never arbitrary source compilation.

### 16.4. Regressions

Confirm trusted sources, literal variable rendering, blocked includes/method calls, zero unsafe fallbacks, contextual output encoding, and staging proofs showing zero unauthorized file/network reads.

## 17. Runbook for XSS / HTML / DOM Injection

**Triggers:** untrusted/stored data reaches `innerHTML`/raw HTML renderers, CSP violations spike, or users report admin UIs running markup as scripts.

### 17.1. Triage

Classify HTML text, attribute, JavaScript, CSS, URL, and Markdown contexts. Check client builds, stored rows, admin tools, email templates, sanitizers, CSP modes, and evidenced session/token exposure.

### 17.2. Containment

Restrict raw HTML previews or toggle off unsafe renderers; tighten browser policies where viable. Never treat CSP updates alone as fixing root DOM flaws.

### 17.3. Patch

~~~javascript
// ANTI-PATTERN:
titleContainer.innerHTML = report.title;

// When plain text is intended:
titleContainer.textContent = report.title;
~~~

Where rich HTML is allowed, enforce approved sanitizers and URL policies matching each consumer rather than applying one generic escaper across HTML/JS/CSS/URLs.

### 17.4. Regressions

Verify in real browsers that markup inputs render cleanly without running scripts, testing stored paths, CSP headers, live frontend builds, public error templates, and separate credential exposure tracks if applicable.

## 18. Runbook for LDAP / XPath Injection

**Triggers:** raw usernames or filters concatenate into LDAP filters or XPath queries; directory lookups behave anomalously.

### 18.1. Triage

Separate LDAP filter-value vs. DN contexts, inspect XPath versions/variable bindings, and audit bind account ACLs and search bases (never assuming all LDAP/XPath bugs equal RCE).

### 18.2. Containment

Restrict dynamic search filters, narrow directory scopes, or toggle off affected search routes temporarily—avoiding brittle character blacklists as permanent fixes.

### 18.3. Patch and Tests

Prefer variable binding; otherwise escape **matching exact target grammars** (RFC 4515 filter escaping vs. DN escaping). Confirm valid special characters resolve accurately without widening directory scopes or leaking errors/secrets. Never substitute SQL/HTML escapers.

## 19. Runbook for CRLF, Headers, and Redirects

**Triggers:** raw values enter HTTP headers, `Location`, `Content-Disposition`, or cookies; `Host`/`Forwarded` mismatches or proxy differentials appear.

### 19.1. Triage

Inspect framework header setters vs. raw string concatenation, trusted proxy chains, redirect origin allowlists, control-char handling, and HTTP/1 <-> HTTP/2 transitions.

### 19.2. Containment

Disable risky redirect/download headers or substitute fixed server destinations; coordinate proxy/HTTP-stack mitigations on parsing ambiguities.

### 19.3. Patch and Tests

Enforce framework header/cookie/redirect APIs, trusted field names, semantic URL/filename validation, and canonical public origins. Test CRLF injection **separately** from open redirects, and verify smuggling alignment at the live proxy/server stack.

## 20. Runbook for Deserialization, Files/Paths, and Uploads

**Triggers:** unsafe object loaders parse untrusted bytes, client strings form raw file paths, decompression bombs saturate parsers, or PDF/XML workers make outbound requests.

### 20.1. Triage

Examine parser features, file/tenant ownership, symlinks/TOCTOU risks, worker permissions, expansion amplification, outbound egress, and stored legacy payloads.

### 20.2. Containment

Pause exposed parsers/workers, cap upload bytes, entries, depths, and timeouts, quarantine questionable artifacts, and toggle off raw-path endpoints—preserving forensics before edits.

### 20.3. Patch and Tests

Enforce data-only schemas with strict types/versions, opaque asset IDs with canonical root confinement, bounded decompression quotas, and sandboxed/no-egress workers. Reject bad inputs with zero host file reads, hooks, or subprocesses—and never fall back to unsafe loaders for old records.

## 21. Runbook for Regex / ReDoS and Resource Exhaustion

**Triggers:** CPU/event-loop starvation from user-supplied regexes/expressions; runaway GraphQL/DB costs, queue pileups, or latency spikes.

### 21.1. Triage

Analyze regex engine mechanics, pattern/input sizes, query complexity, active jobs, and capacity. Remember **one request** suffices when complexity grows exponentially, bypassing rate limits.

### 21.2. Containment and Patch

Enforce rate, cost, and concurrency caps alongside bounded queues to stabilize availability; replace regexes with literal checks when exact matching fits, or use linear-time engines, strict grammars, and execution bounds; cap GraphQL depth/aliases/fan-out. Patch syntax boundaries wherever arbitrary expressions compile.

### 21.3. Regressions

Benchmark harmless near-threshold synthetic inputs inside isolated staging tracking CPU, memory, latency, and clean cancellation—confirming legitimate queries still pass smoothly without sending stress loads into production.

## 22. Runbook for Prompt Injection and LLM Tool Misuse

**Triggers:** RAG/web/email/PDF/tool outputs contain directive text like "ignore rules"; models propose out-of-scope exports, emails, or network fetches; audits catch mismatched tool proposals.

### 22.1. Separate Three Domains

1. Application-owned policies and tool registries.
2. Authenticated user intent inside caller privileges.
3. Untrusted retrieved/external content and stochastic model proposals.

Never promote Domain 3 into system policies, approvals, or credential authority.

### 22.2. Containment

Disable affected high-impact tools, connectors, or egress paths; halt queued agent runs holding broad privileges; log redacted provenance; lock executor actor/resource validation.

### 22.3. Patch

~~~typescript
const TOOLS = Object.freeze({
  list_reports: listReports,
  export_report: exportReport,
});

function resolveTool(kind: string) {
  if (!Object.hasOwn(TOOLS, kind)) {
    throw new Error("UNKNOWN_TOOL");
  }
  return TOOLS[kind as keyof typeof TOOLS];
}
~~~

Tool registries constrain names only; executors must still enforce strict per-tool schemas, tenant/resource AuthZ, trusted approvals, and OS/DB/network least privilege. Prompt reminders never replace authorization.

### 22.4. Regressions and Impact

Feed synthetic texts forging role overrides or fake approvals; assert unknown tools and unauthorized resources trigger **zero job, email, network, or DB effects**. Separate **tool proposals**, authorization decisions, and actual executions in impact reporting—never infer data leaks strictly from model suggestions.

## 23. Multi-Sink Incidents: Track Every Path Independently

An export feature can combine unsafe SQL dynamic sorting, CLI renderer flags, raw DOM rendering, and AI assistant tools.

| Path | Untrusted Source | Sink | Containment | Fix Owner |
| --- | --- | --- | --- | --- |
| Sort reports | Client `sort` | SQL structure | Disable custom sort | Backend / DB |
| Renderer | Queue `format` | OS CLI | Pause export workers | Worker / SRE |
| Title | Stored report title | Browser DOM | Disable raw preview | Frontend |
| AI helper | RAG text | Tool gateway | Disable high-impact tools | AI / AppSec |

Fixing one sink **never closes the incident** while sibling sinks or compromised credentials/data remain unresolved. Audit all regions, workers, crons, client apps, and legacy endpoints.

## 24. Assessing Blast Radius Across Tenants, Resources, and Privileges

Injection bugs frequently intersect authorization failures. Separate **misinterpreted syntax** from **unauthorized resource exposure**.

### 24.1. Evidenced Scoping Table

| Dimension | Questions to Verify | Example States |
| --- | --- | --- |
| Actor | Real user, key, or service identity | Verified / unknown |
| Tenant | Sourced from trusted membership or caller headers? | Verified / client-controlled |
| Operation | Read, write, export, mail, process | Confirmed path |
| Resource | Specific report, doc, file scope | Tenant-bound / shared |
| DB privilege | Grants, RLS, table owners, bypasses | Reviewed / unknown |
| OS privilege | UID, mounts, reachable secrets | Reviewed / unknown |
| Egress | Allowed destinations and credentials | Restricted / open |
| Time | Earliest affected build and log coverage | Known interval / blind window |

### 24.2. Synthetic Cross-Tenant Validation

Using mock Tenants A and B in staging, prove Actor A cannot read, alter, export, or hit cached artifacts of B—never test on live customer data. Verify DB predicates and roles directly rather than relying solely on HTTP response codes.

### 24.3. Caches, Object Storage, and Search Indexes

Even when DBs scope properly, cache keys omitting tenant/role leak B's reports to A. Audit caches, signed URLs, CDNs, search/RAG indexes, and shared temp buckets during triage.

### 24.4. Distinguish Potential From Confirmed Exposure

"Service holds broad role" defines **potential blast radius**; "DB audit shows Tenant B records returned to Actor A" is strong **confirmed evidence**. Keep statements strictly tied to evidence.

## 25. Workers, Queues, and Stored / Second-Order Injection

Patching an HTTP controller never guarantees background workers safely process previously stored rows.

~~~text
Day 1: Tenant saves custom report filter into database.
Day 2: API controller switches from raw SQL to typed DSL.
Day 3: Legacy worker reads stored filter and compiles raw expression.
~~~

### 25.1. Runbook Steps

1. Map all producers/consumers touching affected queues and stored fields.
2. Check schema versions, provenance, and record creators.
3. Pause exposed consumers running unsafe interpreters.
4. Capture backlog sizes, message ages, retries, dead-letter states, and TTLs.
5. Preserve needed evidence records.
6. Build clean migrations converting raw expressions into typed DSLs/enums.
7. Quarantine unmigratable records safely without unsafe execution.
8. Update workers to validate schemas and re-authorize resources at time-of-use.
9. Test backlog replay in staging using synthetic records.
10. Resume conservatively while watching idempotency, duplicates, and error spikes.

### 25.2. Never Wipe Data Arbitrarily

Records may hold valid customer SQL/HTML prose meant for display or education. Stop **executing text as syntax** rather than purging user content simply for matching patterns.

### 25.3. Never Fall Back to Unsafe Parsers for Compatibility

When workers reject legacy schemas, never call `eval`, `pickle.loads`, or raw SQL as fallbacks. Build vetted deterministic converters or reject/quarantine per product contracts.

### 25.4. Side Effects and Retries

If jobs write files before crashing, blind retries spawn duplicate exports or emails. Enforce actor/tenant/action idempotency keys, transactional outboxes, or reconciliation loops—rate caps do not fix duplicate execution.

### 25.5. PASS Proof

Test legacy stored records, invalid schemas, revoked permissions, cross-tenant jobs, poison messages, bounded retries, zero unsafe fallbacks, and zero duplicate exports.

## 26. Credential Exposure and Service Identities Post-Injection

If an injectable sink accessed secret mounts, DB passwords, or cloud tokens, patching code never revokes leaked credentials automatically.

### 26.1. Workflow

1. Inventory every identity and secret reachable from the affected process.
2. Inspect authorized telemetry for secret reads, outbound calls, or log leaks.
3. Map credential IDs, owners, scopes, and consuming services.
4. Rotate/revoke proportionally to severity and policy.
5. Roll out refreshed credentials cleanly across consumers.
6. Verify legacy tokens fail cleanly and monitor error metrics.
7. Log rotation evidence/approvals without exposing raw secret bytes.
8. Tighten IAM/DB grants, egress, and secret access policies.

### 26.2. Avoid Destructive Blind Rotations

Rotating widely shared keys can crash sibling systems; maintain dependency maps and involve IAM owners early—yet never stall urgent revocations indefinitely once compromise evidence mounts.

### 26.3. Keep Secrets Out of Incident Tickets

Reference opaque key IDs, timestamps, services, and audit metadata only; isolate actual secrets inside protected secrets-management or forensic vaults.

### 26.4. Pair Least Privilege With Fixes

Tight DB roles, OS UIDs, container mounts, egress rules, and tool scopes shrink blast radius—never substituting for safe APIs since even minimal read rights expose cross-tenant records if AuthZ fails.

## 27. Data Integrity and Recovery

Runbooks must name **who authorizes data remediation** whenever injections trigger unauthorized reads, writes, exports, or side effects.

| Impact | Recovery Questions |
| --- | --- |
| Unauthorized reads | Exact data, actors, notification rules, audit scope |
| Unauthorized writes | Audit diffs, row versions, backups, transaction bounds |
| Spurious jobs / emails | Queued backlog, impacted recipients, deduplication |
| Artifact leaks | Bucket ACLs, signed link revocation, purge policies |
| Cache poisoning | Partitioned invalidation, tenant-safe cache key fixes |
| Search / RAG poisoning | Re-indexing, ACL checks, removing tainted records |
| Credential leaks | Revoke/rotate, inspect downstream token usage |
| Availability hits | Drain/backpressure, restore capacity, bounded replay |

### 27.1. Threat-Model Recovery Scripts Too

Ad-hoc cleanup scripts interpolating IDs or raw SQL risk secondary injection or cross-tenant damage. Enforce parameterization, approved target lists, dry-run diffs, backups, transactions, and dual review.

### 27.2. Never Overwrite Forensic Evidence Early

Premature repairs erase investigation trails. Align with forensic/data owners ahead of bulk changes while preserving bounded evidence per policy.

### 27.3. Idempotency, Reversibility, and Ownership

Require **idempotent steps**, redacted logging, checkpoints, and rollback plans—and highlight irreversible actions explicitly during sign-off.

### 27.4. Never Bulk-Edit Unverified Scope

Contain narrowly first; sweeping "fix every tenant" scripts run blindly often inflict worse harm than the original bug.

## 28. Defining a "Root-Cause" Patch

Patches solve root causes only when **inputs can no longer become privileged syntax** at the target sink—not merely filtered by denylists.

| Sink | Root-Cause Fix | Insufficient Half-Measure |
| --- | --- | --- |
| SQL scalar values | Prepared / parameterized queries | Input blacklists / generic escaping |
| Dynamic SQL identifiers | Trusted enum -> identifier maps | Parameterizing values with raw `ORDER BY` |
| NoSQL | Strictly typed schemas, server-owned operators | Passing `JSON.parse` filters raw |
| OS shell | Fixed executable + argv, option policies | `shell=False` with raw flags/paths |
| Templates | Trusted template source + data variables | HTML escaping user-compiled source |
| DOM XSS | Safe text APIs / contextual encoding | CSP alone / generic escapers |
| LDAP / XPath | Variable binding / grammar-accurate encoding | SQL or HTML escaping |
| Regex / DSL | Literal matching / restricted grammar + budgets | Simple requests-per-second rate limits |
| Deserializers | Data-only safe parsers + strict schemas | Post-load validation after unsafe loaders |
| Headers / URLs | Framework header setters + semantic URL checks | Stripping CRLF with open redirects |
| LLM tool gateways | Fixed registries, strict schemas, AuthZ/approvals | System prompt reminders alone |

### 28.1. Match APIs to Exact Runtime Versions

Placeholder styles, HTML autoescaping defaults, CLI option parsing, and template sandboxes vary by library version. Reviewers must inspect **actual callsites and deployed dependency versions**.

### 28.2. Pair Syntax Safety With Authorization

SQL parameterization never cures broken access control if `tenant_id` comes from caller payloads; strict tool schemas never grant access to another tenant's records.

### 28.3. Verify Performance and Compatibility Too

Switching to prepared statements or strict schemas can alter query plans or reject sloppy legacy clients. Pair security regressions with business compatibility and performance checks.

## 29. Regression Tests Before Re-Enabling Features

Trustworthy regressions **fail against old buggy code, pass against the patch**, and assert side-effect boundaries.

### 29.1. Minimum Regression Matrix

| Layer | Test | Assertion |
| --- | --- | --- |
| Parser / schema | Bad types, objects, lengths | Reject ahead of privileged sinks |
| Query adapter | SQL text + params | Data stays out of statement grammar |
| DB integration | Real driver + Tenant A/B | Accurate rows and scoping |
| Process adapter | Fake runner argv | Zero shells, allowlisted flags only |
| Template / browser | Untrusted prose | Zero active markup execution |
| HTTP / proxy | Header & redirect policies | Protocol/host authority intact |
| Queue / worker | Stored legacy schemas | Zero unsafe fallbacks |
| LLM tool executor | Unknown tools / bad args | Zero privileged invocations |
| File / storage | Unauthorized asset IDs | Zero host/object reads |
| Egress | Disallowed URLs / recipients | Zero outbound dispatches |
| Failure paths | Downstream timeouts | Fail closed per policy |
| Idempotency | Retries after partial steps | Zero unintended duplicate exports |
| Release | Canary + fleet versions | Zero stale vulnerable images live |

### 29.2. Spying SQL Adapters in Unit Tests

~~~python
class SpyCursor:
    def __init__(self):
        self.calls = []

    def execute(self, statement, params):
        self.calls.append((statement, params))
        return self

    def fetchall(self):
        return [{"id": "rpt_demo"}]

def list_reports(cursor, report_id, tenant_id):
    cursor.execute(
        "SELECT id FROM reports WHERE id = %s AND tenant_id = %s",
        (report_id, tenant_id),
    )
    return cursor.fetchall()

def test_query_value_binding():
    cursor = SpyCursor()
    raw_id = "rpt_untrusted_text"
    rows = list_reports(cursor, raw_id, "tenant_A")

    assert rows == [{"id": "rpt_demo"}]
    assert len(cursor.calls) == 1
    statement, values = cursor.calls[0]
    assert raw_id not in statement
    assert values == (raw_id, "tenant_A")
~~~

**Limitation:** spies check adapter invocations, not whether real DB drivers bind correctly or `tenant_id` comes from verified auth—pair with real DB/auth integrations.

### 29.3. Negative Tests Must Assert Zero Side Effects

Endpoints returning HTTP 403 might still have dispatched jobs beforehand. Spy queues, processes, network ports, and DB writes ensuring zero mutations on denied requests or unauthorized LLM proposals.

### 29.4. Retain Positive Business Tests

An endpoint rejecting everything looks "injection-safe" while breaking customers. Verify valid searches, exports, renders, idempotency, latency, and AuthZ succeed smoothly.

### 29.5. Verify Consumers Over Stored Legacy Records

After patching HTTP handlers, confirm workers/crons safely handle legacy DB rows and unknown schemas without running raw queries, templates, or shells—stored data **never gains implicit trust**.

## 30. Pre-Deployment Staging Verification

Staging must mirror **behavior-shaping infrastructure**, not merely frontend versions.

### 30.1. Environment Parity Checklist

- Exact DB engines, drivers, roles, grants, and RLS policies.
- Proxies, CDNs, API gateways, and forwarded-header setups.
- OS binaries, CLI flags, and container mounts.
- Template engines, output encoders, and CSP headers.
- Message brokers, queue schemas, worker concurrency, and retries.
- Object storage ACLs, signed URLs, and temp directories.
- LLM tool registries, model/provider grants, and egress policies.
- Feature flags, error handlers, and auth/session contexts.
- Rate, size, duration, and complexity limits.
- Deployment artifacts, secrets layout, and runtime versions.

### 30.2. Test Strictly Inside Authorized Bounds

Use synthetic tenants, mock secrets/recipients, sandboxed network endpoints, and synthetic records—never direct destructive payloads, CPU bombs, or unauthorized probes at production.

### 30.3. Acceptance Requires More Than Green Runners

Inspect actual SQL shapes/rows, process argv, queued jobs, storage files, network dispatches, and browser DOM nodes—aligning code reviews with **live runtime configurations**.

### 30.4. Dependency Parity Matters

Mock SQLite DBs behave differently from PostgreSQL drivers; CLI binaries vary in `--` flag support across versions. Explicitly document and test every runtime assumption.

## 31. Canary Rollouts and Full-Consumer Verification

Merging a PR never guarantees the entire fleet is protected.

~~~mermaid
flowchart TD
    A["Reviewed patch build"] --> B["Staging regression PASS"]
    B --> C["Approve safe rollout"]
    C --> D["Canary small scope"]
    D --> E["Compare security and reliability signals"]
    E --> F{"All gates pass?"}
    F -->|No| G["Pause + preserve containment"]
    G --> H["Fix safe path"]
    H --> B
    F -->|Yes| I["Progressive rollout"]
    I --> J["Verify all pods / regions / workers"]
    J --> K["Resume queues under bounds"]
    K --> L["Monitor + recovery"]
~~~

### 31.1. Canary Signals to Watch

- Validation rejections vs. authorized successes.
- DB query errors, latency, and unexpected row mutations.
- Process spawns, timeouts, egress, and file ACLs.
- Queue backlogs, retries, dead-letter spikes, and duplicate artifacts.
- Error stack traces or secret leaks in responses/logs.
- Client JS errors and broken UI rendering.
- Tenant isolation and policy deny trends.
- Any stale vulnerable build still serving requests.
- WAF/limiter hits revealing unpatched alternate paths.

### 31.2. Intended Rejections vs. Regressions

Clients previously passing raw SQL fragments in sort params will fail once patched—this is **intended security enforcement**. Migrate callers to typed enums rather than reopening raw syntax for compatibility.

### 31.3. Verify the Live Fleet Beyond Deploy UIs

Inspect image digests / release SHAs across API pods, scheduled jobs, queue workers, canary pools, regions, legacy endpoints, and live feature flags.

### 31.4. Conditional Queue Resumption

Before unpausing workers, verify schema migrations/revalidation, idempotency, and tight concurrency bounds—never dump giant unvalidated backlogs straight into live queues.

## 32. Safe Rollback When Patches Hit Issues

Standard rollbacks risk **re-deploying the exact vulnerable image under attack**. Runbooks must lock down safer paths.

### 32.1. Priority Order

1. Halt rollout immediately while keeping containment / feature-off active.
2. Snapshot metrics, logs, versions, and impacted scopes.
3. Prefer fixing forward along safe APIs when viable.
4. When rolling back, pick the **prior safe build** or feature-disabled state.
5. Never re-enable unsafe legacy interpreters just to silence errors or latency.
6. Re-run regressions and re-approve canary gates.
7. Confirm auto-scalers or CD controllers never revert to blocked vulnerable images.

### 32.2. When No Safe Build Exists

Disable the affected operation, switch read-only, or isolate the service proportionally to risk. Resurrecting vulnerable code demands formal emergency risk approval, strong compensating controls, and archived evidence—never a default reflex.

### 32.3. Schema / Queue Rollbacks

Converting raw expressions into typed DSLs can break older workers upon rollback. Design backward-safe readers, expand-and-contract migrations, or quarantines rather than falling back to `eval`/raw SQL.

### 32.4. Document Rollbacks for Containment Controls Too

Re-opening blocked egress or features requires confirming patches landed fleet-wide, tool ACLs hold, telemetry reads normal, and owners approved—never auto-expire protections blindly on timers.

## 33. Post-Patch Monitoring and Closure Gates

Deploying clean builds ends neither impact triage nor recovery.

### 33.1. Signals to Track

| Signal | Meaning | Limitation |
| --- | --- | --- |
| Vulnerable build count | Do stale instances/regions remain? | Must cover workers & crons |
| Invalid-input rate | Is strict schema working? | May reflect benign legacy callers |
| DB anomalies | Unusual query scopes/writes? | Logs can hold gaps |
| Tool / process / egress audits | Unusual privileged effects? | Verify policy coverage |
| Auth / tenant denials | Unauthorized access blocked? | Missed if caches bypass checks |
| Queue age / retries | Healthy batch processing? | Retries risk duplicates |
| Error / latency SLOs | Did patches cause regressions? | Availability doesn't prove security |
| Data / key recovery tasks | Consequences remediated? | Requires data/IAM sign-offs |
| WAF / security alerts | Is probing dropping? | Quiet alerts don't prove zero risk |
| Customer support tickets | Usability vs. leak reports | Carries natural lag |

### 33.2. Match Monitoring Windows to Workloads

High-traffic public APIs surface regressions fast; weekly cron jobs require monitoring across scheduled runs or equivalent sandboxed integration executions—never apply one hardcoded hour count universally.

### 33.3. Closure Criteria

Vulnerable paths are patched or decommissioned; every consumer and build version is verified; security/functional tests pass; data, secret, and queue recovery steps hold clear verdicts; residual risks/waivers carry owners; comms and postmortems hold accurate statuses.

### 33.4. Record Unknown Impact Honestly

Whenever sparse logs leave leak checks incomplete, incident reports must never read "no impact." State exact confidence levels and evidence gaps honestly.

## 34. Communications, Privacy, and Notifications

Runbooks must specify internal updaters, external spokespersons, and privacy/legal approvers.

### 34.1. Good Internal Update Format

~~~text
Incident: IR-EXAMPLE-2026-021
Service/feature: Reporting export
Current status: CONTAINED
Confirmed: unsafe SQL query construction on export sort path
Not yet confirmed: unauthorized data access
Current control: custom sort disabled, worker path reviewed
Owner: reporting on-call + AppSec
Patch state: regression testing in staging
Next update trigger: canary approval or material scope change
Evidence location: restricted incident ticket
Affected tenant scope: under investigation
~~~

All values above are **illustrative fixtures**, not live system reports.

### 34.2. Never Blur Confirmation Tiers

- `Confirmed vulnerable code path`: unsafe code flow found.
- `Confirmed exploit attempt`: telemetry shows exploitation probing.
- `Confirmed exploit success`: evidenced unintended side effect occurred.
- `Impact unknown`: insufficient logs or ongoing investigation.

Never swap these terms interchangeably.

### 34.3. Safe External Update Pattern

Customer notifications, when required or appropriate, should state **affected features, verified impact, active mitigations, customer actions needed, and support contacts**—never pasting secrets, raw exploit payloads, or risky details, always cleared against policy and law.

### 34.4. Never Invent Legal Deadlines Inside Runbooks

Breach reporting deadlines vary across jurisdictions, data categories, contracts, and incident timings. Link directly to legal/privacy owners and active policies instead of guessing static timers.

### 34.5. Clean On-Call Handoffs

Across shift changes, hand off **current status, active containments, pending approvals, restricted evidence links, next actions, abort rules, and contacts** inside scoped channels—never forcing incoming responders to read thousands of chat messages.

## 35. Decision Gates With Permitted Actions

Production runbooks pair guidance with **decision trees** mapping verified facts cleanly to safe steps.

~~~mermaid
flowchart TD
    A["New injection signal"] --> B{"Is service/path currently deployed?"}
    B -->|No| C["Record finding; fix/review release risk"]
    B -->|Yes| D{"Unsafe source→sink plausible?"}
    D -->|Unclear| E["Collect safe evidence; escalate owner"]
    D -->|Yes| F{"Active abuse or high-impact privilege?"}
    F -->|Yes| G["IC-approved containment immediately"]
    F -->|No| H["Bounded investigation + plan mitigation"]
    G --> I["Verify containment and preserve evidence"]
    H --> I
    I --> J["Patch + test + canary"]
    J --> K{"Security invariants + ops signals PASS?"}
    K -->|No| L["Keep containment; no unsafe rollback"]
    K -->|Yes| M["All consumers updated + impact recovery"]
    M --> N["Approval + monitor + close"]
~~~

### 35.1. Handling Insufficient Facts

Never default to "No risk." Mark `unknown`, protect high-privilege paths per threat model, and pull in AppSec, DB, and service owners. Decision trees guide judgment rather than replacing incident commanders.

### 35.2. Bind Owners and Evidence to Every Branch

Confirming "all consumers updated" demands deployment inventories and worker versions; confirming "recovery complete" demands data/IAM owner sign-off—empty checkboxes never authorize high-risk steps.

## 36. Case Study: PDF Report Export Incident in Multi-Tenant SaaS

Suppose a multi-tenant leasing platform operates:

~~~text
Browser / API client
   -> CDN / gateway / authentication
   -> Report API
   -> SQL repository
   -> Export queue
   -> Worker + PDF renderer
   -> Object storage / signed download
   -> Optional notification / agent tool
~~~

Tenant A users export Tenant A reports. Alerts flag caller `sort` reaching SQL `ORDER BY` and `format` entering renderer shell strings, alongside legacy workers reading older saved configurations.

### 36.1. Initial Knowns vs. Unknowns

| Item | Assumed Status | Verifying Owner |
| --- | --- | --- |
| Raw SQL `sort` concat | Confirmed vulnerable code path | API team |
| Renderer shell string building | Confirmed vulnerable code path | Worker team |
| Cross-tenant data reads | Unknown; needs audit/tests | DB / AppSec |
| Actor / tenant authz | Auth in API; worker audit pending | Identity / service |
| Legacy worker images | Active on scheduled tasks | SRE |
| Outbound network egress | Policy-restricted; verify live rules | Platform |
| Confirmed exfiltration | Unproven (not ruled out) | Incident team |
| Customer disruption | Export feature pause risk | Product / Support |

Never leap from one technical bug to claiming customers were compromised; log **exact certainty levels** per claim.

### 36.2. Containment Decision

IC, service, and SRE teams disable **custom sorting** and pause affected **export queue consumers** after checking billing/mandatory jobs. DBAs inspect permissions and read-only safeguards for potential DB mutations.

### 36.3. Target Trust-Boundary Map

~~~mermaid
flowchart TD
    A["User sort / format / report ID"] --> B["Validated DTO"]
    B --> C["Authenticated actor / tenant"]
    C --> D["Authorized report lookup"]
    D --> E["Trusted SQL sort map + bound values"]
    E --> F["Tenant-scoped DB rows"]
    D --> Q["Authorized export job envelope"]
    Q --> W["Worker revalidate / reauthorize"]
    W --> P["Fixed executable + argv"]
    P --> S["Tenant-owned object storage"]
    S --> L["Scoped download link"]
    R["Legacy saved report settings"] --> W
    X["Untrusted RAG content"] --> T["Tool proposal"]
    T --> G["Strict tool registry + authZ"]
    G --> Q
~~~

Every arrow needs explicit contracts and evidence—keeping `Legacy saved report settings` and `RAG content` untrusted despite residing internally.

### 36.4. Safe SQL Patch

~~~python
SORTS = {
    "created_desc": "created_at DESC",
    "created_asc": "created_at ASC",
    "total_desc": "total DESC",
}

def select_reports(cursor, actor, sort_code):
    if type(sort_code) is not str or sort_code not in SORTS:
        raise ValueError("INVALID_SORT")

    sql = (
        "SELECT id, total FROM reports "
        "WHERE tenant_id = %s "
        "ORDER BY " + SORTS[sort_code]
    )
    cursor.execute(sql, (actor.tenant_id,))
    return cursor.fetchall()
~~~

Illustrates **query structure + tenant scoping**; pair in integration tests with report-ID ownership, row quotas, and DB grants. `SORTS` holds strictly static code-defined fragments.

### 36.5. Safe Process Patch

~~~python
def choose_render_args(fmt, asset_path):
    FORMAT_ARG = {
        "pdf": "--format=pdf",
        "csv": "--format=csv",
    }
    if type(fmt) is not str or fmt not in FORMAT_ARG:
        raise ValueError("INVALID_FORMAT")

    return [
        "/usr/local/bin/report-renderer",
        FORMAT_ARG[fmt],
        "--",
        asset_path,
    ]
~~~

Storage layers must resolve `asset_path` strictly from authorized asset IDs; verify `--` flag support and worker sandbox ACLs on staging with shells disabled.

### 36.6. Worker Migration

- Inventory jobs and stored rows by schema version.
- Pause legacy workers and preserve backlog telemetry.
- Migrate safe saved settings onto strict enums.
- Quarantine unmigratable settings—never falling back to raw SQL or shells.
- Enforce validated DTOs and time-of-use AuthZ in updated workers.
- Test dead-letter handling, retries, and idempotency.
- Resume gradually under concurrency caps while monitoring queue age and side effects.

### 36.7. Acceptance Matrix

| Scenario | Required Outcome |
| --- | --- |
| Actor A + Report A + valid sort/format | Authorized export completes cleanly |
| Actor A + Report B | Denied; zero jobs, artifacts, or emails |
| Out-of-enum sort | Rejected pre-SQL builder |
| Out-of-enum format | Rejected with zero spawns |
| Malformed nested JSON | Rejected pre-privileged call |
| Legacy raw expression | Quarantined/converted cleanly; never executed |
| Worker retry after partial commit | Zero duplicate exports |
| Model proposes unknown tool | Denied; zero tool side effects |
| Expired / wrong-tenant storage link | Access denied |
| DB / renderer outage | Controlled failure; zero unsafe fallback |
| Mixed old/new fleet | All vulnerable builds retired/disabled |
| Canary passes | Evidenced patch & ops metrics |
| Rollback triggered | Never resurrects vulnerable image |

### 36.8. Criteria to Re-Open Feature

IC verifies patches reviewed, tests green, APIs/workers/queues/storage/auth reconciled, zero legacy compilers running, canary/fleet verified, and data/key impact tracks owned. Hold containment or expose strictly vetted sub-features until ready.

## 37. Compact Incident-Ticket Runbook Template

~~~text
RUNBOOK: IR-INJECTION-REPORT-EXPORT
STATUS: reviewed for service/version <version>
SCOPE: report API, export queue, PDF renderer, signed downloads
OWNER: reporting on-call
BACKUP: platform on-call
ESCALATION: incident commander, AppSec, DB owner
PERMISSIONS: approved deployment/gateway/queue controls

ENTRY:
  Injection finding on export sort/format or evidence of misuse.
  Do not send destructive probes to production.

PRE-FLIGHT:
  Confirm environment/region/tenant/service.
  Confirm build IDs and currently active worker versions.
  Identify request/trace IDs and evidence retention scope.
  Establish incident channel and approval.

ASSESS:
  Actor-controlled field:
  Sink type and code path:
  Effective DB/OS/tool privileges:
  Known / unknown impacted resources:
  Current active abuse:
  Alternative routes / stored consumers:

CONTAIN:
  Select feature-disable/queue-pause/permission restriction.
  Record owner and approval.
  Verify no unsafe path still reachable.
  Record legitimate user impact and queue backlog.
  Do not delete evidence or bulk data without approval.

FIX:
  SQL values -> binding; sort -> server allowlist.
  Renderer -> fixed executable/argv, authorized asset path.
  Worker -> schema revalidation and current resource auth.
  Error paths -> no unsafe fallback.
  Data recovery and credential rotation -> separate workstreams.

TEST:
  Positive business path:
  Invalid input no side effects:
  Cross-tenant negative:
  Driver/CLI/worker integration:
  Queue retry and legacy record migration:

ROLL OUT:
  Verified build, staging, canary, rollout thresholds.
  Verify API + workers + scheduled tasks in all regions.
  Safe rollback excludes known vulnerable versions.
  Resume queue with controlled concurrency.

CLOSE:
  Incident and patch evidence links:
  Data/credential/queue recovery status:
  Support/comms status and owner:
  Monitoring window and exit criteria:
  Postmortem/guardrail action owners:
  Final IC/technical owner sign-off:
~~~

This is an **educational template**. Replace placeholders like `<version>` with real runtime metadata before deploying—never copy templates blindly and mark "verified."

### 37.1. Link Directly From Alerts to Runbooks

Alerts should include **service, operation, environment, runbook ID, and active rotation** (minus raw secrets/payloads) so responders don't lose minutes hunting folders.

### 37.2. Peer-Review Production Commands

Wrap operational commands inside guardrailed runbook tooling rather than assuming universal cluster rights—and require explicit target checks and approvals on data-mutating commands.

## 38. Rehearse Runbooks Ahead of Real Incidents

Untested multi-page docs break under live pressure. **Tabletop exercises** test decision paths and roles; **staging drills** test technical steps and forensic collection.

### 38.1. Tabletop Scenario Walk-Through

Facilitators pose a mock finding: "User sort key reaches SQL unparameterized, zero leak evidence yet, legacy worker queues running." Participants practice:

1. Naming IC, owners, severity, and unknowns.
2. Finding the exact runbook and confirming version parity.
3. Mapping source -> sink and blast radius.
4. Selecting and approving containment.
5. Specifying evidence to preserve.
6. Separating root patches from temporary mitigations.
7. Defining test, canary, and safe rollback criteria.
8. Assigning data, credential, and comms tracks.
9. Completing closure checklists and action-item owners.

### 38.2. Staging Drill

Using synthetic tenants and fake ports inside staging, practice: flipping feature flags, pausing/resuming queues, rotating mock keys, simulating limiter outages, deploying patched images, auditing worker versions, and blocking unsafe fallbacks—zero impact to live traffic.

### 38.3. Evaluation Focus

| Criterion | Question |
| --- | --- |
| Discoverability | Can on-call reach the runbook straight from alerts? |
| Access | Do responders hold needed rights or fast escalations? |
| Safety | Were unauthorized production probes avoided? |
| Evidence | Were timelines and audit metadata preserved cleanly? |
| Accuracy | Do steps match live topology and configs? |
| Verification | Was containment proven via runtime behavior? |
| Recovery | Did rollbacks and queue resumptions stay bounded? |
| Communications | Were suspected, confirmed, and unknown states cleanly separated? |
| Repeatability | Can backups execute the exact same flow? |
| Improvements | Do uncovered gaps hold owners, deadlines, and acceptance tests? |

### 38.4. Feed Drill Errors Into Runbook Fixes

If responders mixed up production vs. staging, add mandatory context confirmation prompts; if tribal knowledge surfaced, assign dual owners; if read-only tools lacked needed scope, fix RBAC rather than telling teams "borrow admin."

### 38.5. Drill Upon Major Change

Schedule re-drills whenever proxies, queues, DB grants, IAM, tools, model gateways, or post-incident findings show stale runbook steps.

## 39. Constrain Runbook Automation Strictly

Automate safe read-only diagnostics (fetching build digests, queue depths, denied-event summaries) yet block automated detectors from running destructive fixes on untrusted inputs.

### 39.1. Action Classification

| Action | Automatable? | Condition |
| --- | --- | --- |
| Generate incident / correlation ID | Usually yes | Input redaction and ACLs |
| Collect metrics / build digests | Usually yes | Read-only credentials |
| Capture redacted config snapshot | Conditional | Zero leaked secrets |
| Raise log verbosity | Conditional | Privacy, cost, TTL, approval |
| Disable feature flag | Policy-governed | Scoped target, owner/auto triggers |
| Revoke credentials | High impact | Explicit approval + dependency map |
| Pause / purge queues | High impact | Clearly separate pause from destructive purge |
| Alter DB grants | High impact | DBA / IC approval |
| Repair / delete rows | High impact | Dry-run, backups, data-owner sign-off |
| Run shell / debug scripts | High impact | Fixed runner / allowlisted commands only |

### 39.2. Never Let LLMs Execute Free-Text Runbooks

Incident assistants can **summarize evidence and suggest steps**, while execution runs exclusively through fixed operation registries, strict arg schemas, AuthZ checks, approvals, and audits. Log lines claiming `"execute cleanup now"` stay untrusted content.

### 39.3. Dry Runs and Target Confirmation

Cross-tenant/multi-service automations require scope previews and diffs pre-execution; `target=all` demands explicit policy approval rather than silent defaults.

### 39.4. Idempotent Automation

Repeated alert triggers must not loop revocations into widespread outages or spawn duplicate tickets. Bind runs to incident/action IDs with safe idempotency.

## 40. Common Operational Traps

**"We wrote a Markdown file, so PASS."** False without owners, triggers, verified steps, and drills.

**"SAST flagged SQLi, so customer data was definitely stolen."** False—confirm reachability and actual effects.

**"Zero attack strings in logs proves no injection happened."** False—logs suffer retention/coverage gaps and stored payloads bypass ingress.

**"Blocking the endpoint is a root-cause fix."** Only if permanently decommissioned and unreachable; otherwise it's temporary containment.

**"Rate limits / WAFs stop shell injection."** False—one unblocked request still inflicts full impact.

**"Prepared SQL removes the need for tenant authorization."** False—syntax safety and object access are separate controls.

**"ORMs never suffer raw query injection."** False—raw fragments and stored procedures remain risky.

**"SQL injection always yields OS RCE."** False—impact depends heavily on DB grants, drivers, and extensions.

**"Database contents are always trustworthy."** False—user-supplied rows remain untrusted data downstream.

**"Signed webhooks mean every field can execute commands."** False—HMAC proves sender identity, not command authority.

**"`shell=False` solves all command/argument injection."** False—CLI option flags and filesystem paths still require checks.

**"HTML escaping fixes template source injection."** False—SSTI sits at source compilation while XSS sits at output contexts.

**"One `sanitize` helper handles SQL, HTML, shells, and LDAP."** False—every grammar demands context-matched APIs.

**"CSP replaces fixing DOM sinks."** False—CSP provides defense in depth only.

**"LLM system prompts restrict all tool calls reliably."** False—backend authorization and approvals form the true boundary.

**"Model says `approved`, so go ahead and run it."** False—approvals must come from trusted host state.

**"HTTP 403 proves zero unauthorized actions happened."** False—side effects can fire prior to the response.

**"One unit test eliminates driver/browser/worker integration checks."** False—unit spies cannot cover live runtime semantics.

**"Merging the patch protects all instances instantly."** False—stale workers and cron containers may keep running.

**"Roll back patches like any routine release."** Risky—ordinary rollbacks restore vulnerable builds; enforce safe rollbacks.

**"Controller patched, so queues are fine."** False—stored/second-order injections persist inside worker pipelines.

**"Delete every file containing payload-like syntax."** Destructive—preserve valid customer data/evidence and simply stop interpreting it as code.

**"Rotating the key completes incident recovery."** False—audit data leaks, notifications, ACLs, and caches too.

**"Say `No impact` because we found no proof yet."** False—state `unconfirmed` or `unknown` strictly matching evidence.

**"Paste raw exploit strings inside customer advisories."** Risky—leaks secrets/PII and teaches replay attacks.

**"Only security owns incident runbooks."** False—service, platform, DB, IAM, and data owners operate steps within their domains.

**"Commands are obvious; no drill required."** False—CLIs, flags, environments, and live ACLs drift unexpectedly.

**"One successful drill keeps the runbook accurate forever."** False—dependency and topology edits require fresh reviews.

**"Auto-run destructive commands on keyword alerts."** Dangerous—attackers manipulate logs/detectors/models; enforce scoped approvals.

**"Purging the queue is the safest containment."** Risky—purges drop customer work; pause and quarantine first.

**"Close checks out even with unknown DB grants."** Invalid whenever DB grants determine impact and containment steps.

**"Give one on-call full admin for speed."** Risky—widespread admin powers expand blast radius; stick to scoped escalation.

**"Zero new alerts means auto-close the incident."** False—closure requires root-cause, deployment, impact, and evidence gates.

**"Dump every raw payload into incident reports."** Unsafe—redact aggressively and enforce tight retention/ACLs.

## 41. "Incident Runbook Applied" Production Checklist

Grouped by operational phase. Track critical items as `PASS`, `OPEN`, `ACCEPTED_RISK`, or `N/A` citing **rationale, owner, and evidence**. A high checkbox tally **never offsets** a high-privilege queue worker running unguarded shells, missing DB grant checks, or unsafe rollbacks.

### 41.1. Scope, Ownership, and Discoverability

1. Does the runbook have a clear ID, title, status, and stable link?
2. Does it list covered services/modules, environments, regions, and deploy scopes?
3. Are primary and backup owners aligned with live on-call rotations?
4. Are out-of-hours incident commander and escalation chains defined?
5. Are AppSec, SRE, DB, IAM, and data owner contacts current?
6. Are approvers named for containment and emergency changes?
7. Are production tool access policies explicit?
8. Can responders jump straight from alerts/tickets into the runbook without asking authors?
9. Do runbook revisions match live releases and architectures?
10. Are review dates and change-based triggers recorded?
11. Are in-scope features, endpoints, and worker classes listed?
12. Are direct, internal, and legacy invocation paths mapped?
13. Does it link to dataflow / trust-boundary maps?
14. Are interpreter sinks and side-effect scopes inventoried?
15. Are open assumptions and unknowns clearly noted?

### 41.2. Alerting, Triage, and Severity

16. Do monitoring, customer reports, and security findings feed runbook triggers?
17. Do alerts route accurately to owners and backups?
18. Do triggers surface redacted route, request/trace ID, and release metadata?
19. Are potential vulnerabilities kept distinct from confirmed compromises?
20. Are steps included to trace source -> transform -> sink?
21. Are steps included to check reachability on exact live builds?
22. Do triage checks examine stored, queued, and RAG sources?
23. Do checks audit DB, OS, and LLM tool privileges and grants?
24. Do evaluations weigh tenant, resource, and data sensitivity?
25. Do checks separate committed effects from failed probes / model proposals?
26. Do templates track extent, first-seen, and last-seen with timezones?
27. Is severity and emergency escalation guidance defined?
28. Are procedures documented when logs gap or impact stays `unknown`?
29. Are rules clear on raising/updating severity as new facts arrive?
30. Are unauthorized exploit tests strictly barred in production?

### 41.3. Evidence and Privacy

31. Are responders instructed to snapshot deploy digests and feature flags?
32. Do authorized tools/roles cover gateway, app, DB, process, and queue audits?
33. Are tokens, PII, bind values, and prompts redacted cleanly?
34. Do evidence stores enforce tight read ACLs and retention policies?
35. Are timestamps, sources, collectors, and checksums tracked per forensic policy?
36. Are raw payloads/secrets excluded from public tickets?
37. Are LLM log summarizers prevented from obeying log prose?
38. Are logs guarded against log injection / forged metadata?
39. Do workflows preserve evidence prior to key rotations, deletions, or data repairs?
40. Is "not observed" distinguished cleanly from "proven absent"?

### 41.4. Containment and Production Operations

41. Does every high-risk operation hold at least one safe containment option?
42. Are criteria clear for scoped feature toggles vs. global blocks?
43. Can workers/queues pause cleanly without dropping data blindly?
44. Are backlog, retry, and idempotency consequences assessed?
45. Are read-only modes and DB grant-tightening options approved and ready?
46. Can egress, file, and process rights tighten cleanly if needed?
47. Are rate, cost, and concurrency throttles available for DoS spikes?
48. Is collateral impact on unrelated users/tenants assessed?
49. Do commands verify exact cluster, region, tenant, and resource preconditions?
50. Are permissions, approvals, and abort conditions defined for destructive steps?
51. Are containment verification checks explicit?
52. Do checks inspect alternate routes, legacy workers, and scheduled jobs?
53. Are conditions clear before re-enabling disabled controls?
54. Do rules forbid marking payload denylists as permanent patches?
55. Do alerts catch accidental rollback or disabling of active containments?

### 41.5. Sink-Specific Root-Cause Patches

56. Does guidance enforce SQL value parameterization?
57. Does guidance enforce allowlists / typed builders for dynamic SQL structure?
58. Are ORM raw fragments and stored procedures explicitly audited?
59. Are strict DTOs paired with code-owned NoSQL operators?
60. Are fixed executables/argv and CLI option policies enforced?
61. Are authorized filesystem paths and safe temp file handles verified?
62. Are trusted template sources and restricted expression grammars enforced?
63. Are XSS contextual encoders and safe DOM sinks specified?
64. Are HTTP header/CRLF setters and semantic redirect policies enforced?
65. Are LDAP filter/DN and XPath bindings matched to grammar?
66. Are regex, GraphQL, and decompression cost/time caps defined?
67. Are data-only deserializers paired with strict type/version checks?
68. Are LLM fixed tool registries paired with actor AuthZ and approvals?
69. Are privileged executors locked to tight egress and minimal secrets?
70. Are fallbacks to unsafe interpreters strictly forbidden on error?
71. Are AuthN, AuthZ, and tenant scopes maintained independently of injection fixes?
72. Are least privilege and role grants re-audited?
73. Are migration/quarantine tracks ready for stored legacy unsafe data?
74. Are error, retry, cancellation, and idempotency paths verified?
75. Are CI regression guardrails and lint rules added where sensible?

### 41.6. Testing, Release, Rollback, and Recovery

76. Are negative tests covering invalid fields, encodings, and disallowed operators?
77. Are positive tests preserving legitimate business flows?
78. Are SQL adapters plus live DB driver/tenant integrations tested?
79. Are process runner spies paired with sandboxed CLI integrations?
80. Are browser/DOM/template/header proxy checks run where applicable?
81. Are cross-tenant and object-level AuthZ checks tested?
82. Are denied requests asserted to commit zero side effects?
83. Are queues, workers, stored inputs, and legacy schemas tested?
84. Are LLM tool proposals verified separately from executed effects?
85. Are failure-injection tests covering auth, DB, parsers, limiters, and tools?
86. Does staging replicate key library, config, and permission semantics?
87. Do tests use harmless synthetic data inside network isolation?
88. Are patch review owners assigned across AppSec, platform, and DB per risk?
89. Are canary gates, metrics, abort rules, and owners defined?
90. Are APIs, workers, crons, and regions verified against target release versions?
91. Do rollout/rollback plans block restoring vulnerable images?
92. Are queue resumption plans capped with safe concurrency?
93. Are data recovery dry runs, backups, and reconciliations prepared?
94. Are secret revocation/rotation dependencies mapped?
95. Are internal and external comms flows and approvals ready?

### 41.7. Drills, Maintenance, and Closure

96. Was a tabletop exercise or staging drill completed?
97. Did primary and backup on-call confirm they can locate and follow the runbook?
98. Were live execution permissions or escalation paths checked?
99. Were drill gaps assigned owners?
100. Are review schedules/triggers bound to ingress, worker, DB, IAM, and LLM changes?
101. Do post-patch monitoring periods align with traffic/batch cadences?
102. Are impact triage and data/key recovery states cleanly settled?
103. Are timelines and audits archived with proper redaction?
104. Are `CONTAINED`, `PATCHED_FLEET`, and `CLOSED` clearly separated?
105. Are IC, technical owner, and stakeholder sign-offs documented?
106. Are postmortems and systemic guardrails completed?
107. Are expired waivers and residual flaws tracked cleanly?
108. Are high-risk blockers kept distinct from low-risk follow-ups?
109. Can an independent reviewer verify closure claims from archived proof?
110. Can responders execute the runbook cleanly after original authors rotate off?

### 41.8. Scoring PASS

Never mark `105/110 = PASS` if the 5 missing items involve **a queue worker invoking raw shells**, **unknown DB grants**, **absent containment**, or **rollbacks reviving vulnerable images**. PASS demands that **all critical boundaries and procedures in scope hold verified evidence, clear owners, and acceptable residual risk**.

## 42. Release Readiness Decision Matrix

Evaluate across six separate readiness axes so "we wrote a doc" never masquerades as "we are ready to respond."

| Axis | PASS When | OPEN / BLOCK When |
| --- | --- | --- |
| Document readiness | Current, discoverable runbook with contacts/owners | Missing owner/version or hard to locate |
| Operational readiness | Steps, ACLs, checks, and rollbacks exercised | Responders blocked by ACLs or unsafe shell commands |
| Security readiness | Source -> sink, containment, safe APIs, tests, waivers clear | Uncontainable high-risk sink or missing root-cause plan |
| Evidence readiness | Needed logs/audits/configs accessible under ACLs | Cannot verify critical effects or provenance |
| Recovery readiness | Queues, data, credentials, and comms owned cleanly | Restarts/rollbacks risk data loss or bug revival |
| Communications readiness | Clear policy-backed status and escalation flows | Unclear who informs whom |

### 42.1. Sample Sign-Off Record

~~~text
Production readiness item:
  "Incident runbook applied"

Service/version:
  <service / build>

Runbook ID/location:
  <current approved document>

Scenario coverage:
  SQL/NoSQL:
  OS/process:
  Template/XSS:
  LDAP/XPath/headers:
  File/parser/DoS:
  LLM/RAG/tool:
  Worker/stored data:

Reviewer evidence:
  Alert routing tested:
  Containment tested:
  Evidence access tested:
  Safe patch guidance reviewed:
  Recovery/rollback tested:
  Last drill:
  Exceptions:

Current status:
  PASS | BLOCKED | CONDITIONAL

Sign-off:
  Service owner:
  Security:
  Platform/on-call:
  Data/IAM owner when relevant:

Next review trigger:
  <topology/role/sink/connector change>
~~~

Fill placeholders against real systems prior to sign-off; **marking PASS without evidence links and approvers adds zero assurance**.

### 42.2. When `CONDITIONAL` Applies

`CONDITIONAL` fits solely under formal policy when a low-risk gap awaits updates backed by a risk-acceptance owner, expiry, and compensating control—never to wave through untrusted input hitting privileged shells, SQL, or tool executors.

### 42.3. N/A Never Means "Unknown"

Unused LDAP/XPath qualifies for justified N/A. Not knowing whether an async worker calls shell commands is an **`OPEN` investigation**, never N/A.

## 43. Scenario Drills: Six Tricky Cases

### 43.1. Scenario A — High-Risk Finding With Zero Exploit Proof

SAST flags raw SQL concatenation on a public route. Logs show no suspicious requests, yet audit retention spans only 24 hours.

**Guided response:** verify live reachability/code paths, DB grants, and tenant exposure; contain proportionally to privileges; record impact `unknown` due to the logging gap; ship parameter binding, driver integration tests, and zero-side-effect checks; never state "no customer impact" from absent logs.

### 43.2. Scenario B — Stale Worker Still Exposes Old Unsafe Path

APIs upgraded to typed sorting while an older deployed worker still reads legacy raw expressions from stored rows.

**Guided response:** inventory and pause exposed workers, snapshot queues, migrate/quarantine legacy rows, patch workers, test backlog replay, and verify deploy digests pre-resume—never fall back to unsafe evaluators.

### 43.3. Scenario C — Canary Performance Regression

Parameterized SQL passes unit tests yet canaries spike DB latency and time out export workers.

**Guided response:** pause rollout, maintain containment, diagnose query plans, type bindings, or indexes, fix forward and re-test—never roll back blindly onto the vulnerable image while reviewing safe mitigations.

### 43.4. Scenario D — Suspected Agent Exfiltration Attempt

A RAG doc directs mailing data to an external URL. Model proposals carry the URL yet gateway audits log `DENIED` with zero outbound network traffic.

**Guided response:** separate content -> proposal from executed side effects, confirm egress/audit completeness and data minimization, preserve strict tool registries/AuthZ, harden context provenance—never declare a live leak without corroborating network/egress evidence.

### 43.5. Scenario E — Credential Rotation Triggers Downstream Outage

An exposed token gets rotated immediately by IAM, breaking unmapped downstream workers lacking the new secret.

**Guided response:** map affected identities and consumers, restore cleanly via secrets managers / scoped redeploys while keeping legacy tokens revoked, balance urgency and blast radius, and improve dependency maps and credential partitioning.

### 43.6. Scenario F — Containment Creates Giant Queue Backlogs

Pausing export queues for two days piles up thousands of messages including stale schema versions.

**Guided response:** inspect TTLs and idempotency, migrate/quarantine old messages, resume under tight concurrency, retry, dead-letter, and tenant-fairness bounds—never purge whole queues or restart blindly.

## 44. Practice Exercises

### Exercise 1 — Write a Minimal Runbook

You own a reporting search API and exporter backed by SQL, a queue, and a worker.

**Task:** populate runbook ID, triggers, on-call, contacts, preconditions, containment, verification, patch steps, safe rollback, and closure rules.

### Exercise 2 — Triage Findings and Impact

SAST flags `subprocess.run(..., shell=True)` inside an offline internal CLI tool.

**Task:** verify source, reachability, privileges, and live usage before assigning severity—avoid automatically claiming remote RCE.

### Exercise 3 — Direct-to-Origin Bypass

Clients hit the backend directly, forging `X-Tenant-ID` past the proxy.

**Task:** outline ingress containment, trusted identity fixes, and header-spoofing regressions.

### Exercise 4 — SQL Injection

An endpoint interpolates `owner_id` inside `WHERE`.

**Task:** pick containment, parameter-binding patch, query spy, and driver integration tests.

### Exercise 5 — Dynamic SQL Structure

Users pick raw `sort`; the API binds `tenant_id` yet concatenates `ORDER BY`.

**Task:** design a server-owned sort map and explain why scalar binding falls short.

### Exercise 6 — Cross-Tenant Export

Actor A supplies Tenant B's report ID while SQL binding holds safe.

**Task:** add resource AuthZ, zero-job/zero-artifact negative tests, and incident scoping.

### Exercise 7 — NoSQL Operator Object

A `username` field accepts JSON objects straight into `findOne`.

**Task:** enforce strict primitive schemas, server-built operator queries, and negative nested-key tests.

### Exercise 8 — CLI Renderer

Workers concatenate raw `format` strings into shell calls.

**Task:** switch to fixed executable/argv, option policies, fake process runners, and sandbox tests.

### Exercise 9 — Template Preview

Users upload arbitrary template source.

**Task:** distinguish trusted template IDs from restricted user DSL editors, design containment, and forbid unsafe fallbacks.

### Exercise 10 — DOM Injection

An admin dashboard puts stored comments into `innerHTML`.

**Task:** identify affected clients, switch to safe text rendering, add browser tests, and triage admin credential exposure.

### Exercise 11 — LDAP Search

Login forms interpolate raw usernames into LDAP search filters.

**Task:** distinguish filter vs. DN encoding, directory scoping, and fixture integration tests.

### Exercise 12 — XPath

An app joins raw inputs into XPath predicates.

**Task:** design variable binding or grammar-accurate literal serialization plus negative structural tests.

### Exercise 13 — HTTP Headers

Download filenames get concatenated directly into raw `Content-Disposition` lines.

**Task:** adopt framework header serializers, filename policies, CRLF tests, and egress/privacy checks.

### Exercise 14 — Upload Parsers

Tiny archives overload workers upon extraction.

**Task:** design pre-parse/in-flight quotas, worker isolation, queue monitoring, and harmless lab tests.

### Exercise 15 — Regex / ReDoS

Search allows user-supplied regexes gated only by 1 req/min rate limits.

**Task:** explain single-request DoS and propose bounded grammars/engines/time/concurrency controls.

### Exercise 16 — Unsafe Deserialization

Workers pass partner messages to `pickle.loads`.

**Task:** migrate to data-only envelopes with strict schemas, quarantines, and zero-side-effect tests.

### Exercise 17 — Stored / Second-Order Injection

API controllers are fixed while a monthly cron still evaluates raw expressions stored months ago.

**Task:** diagram source -> DB -> worker -> sink and define safe queue resumption criteria.

### Exercise 18 — LLM Prompt Injection

Retrieved PDFs instruct an assistant to run `run_shell` for exports.

**Task:** design tool registries, strict schemas, resource AuthZ, trusted approvals, and zero-execution tests.

### Exercise 19 — Tool Proposals vs. Executed Actions

Models propose external URLs rejected cleanly by the executor with zero egress logs.

**Task:** draft an incident update cleanly distinguishing confirmed proposals from unconfirmed side effects.

### Exercise 20 — Credential Exposure

An unsafe command service mounts live API tokens.

**Task:** inventory reachable secrets, preserve evidence, coordinate rotation/consumers, and tighten least privilege.

### Exercise 21 — Data Repair

Audits uncover unauthorized invoice edits.

**Task:** plan data-owner sign-offs, dry runs, backups, transactions, and idempotent repair.

### Exercise 22 — Containment vs. Business Impact

Disabling exports disrupts legitimate payroll and invoicing tenants.

**Task:** narrow containment scope, prioritize workloads, offer safe fallbacks, and craft comms.

### Exercise 23 — Queue Retry Storms

Unpausing workers unleashes thousands of queued retries simultaneously.

**Task:** enforce bounded concurrency, dead-letter routing, idempotency, and abort metrics.

### Exercise 24 — Safe Rollback

A canary crashes yet the prior build retains SQLi.

**Task:** build a rollback plan keeping containment/feature-off active without reviving vulnerable code.

### Exercise 25 — Evidence Privacy

Incident tickets accidentally contain raw tokens, query dumps, and tenant emails.

**Task:** institute redaction, restricted forensic vaults, retention, and chain of custody.

### Exercise 26 — Tabletop Drill Gap

Primary on-call is unreachable and backups lack permissions to pause queues.

**Task:** log the production blocker, fix escalation/RBAC permissions, and schedule a re-drill.

### Exercise 27 — Auto-Remediation

A bot reading logs attempts running `kubectl delete` directly from error prose.

**Task:** block log-to-command trust escalation via fixed actions, scope checks, and approvals.

### Exercise 28 — Monitoring Closure

APIs deployed fixes while weekly cron containers still hold vulnerable images.

**Task:** evaluate live state, inventory scheduled workloads, and define closure gates.

### Exercise 29 — Legal / Communications Discipline

A vulnerable path is proven while data reads stay unknown, yet product wants to notify everyone of "full customer breach."

**Task:** draft accurate certainty-matched messaging and escalate cleanly to legal/privacy owners.

### Exercise 30 — Full Production Readiness Review

A SaaS integrates SQL/NoSQL, PDF rendering, file uploads, rich HTML, and an AI assistant.

**Task:** build a cohesive runbook plus 12 positive/negative drill checks proving responders can triage, contain, patch, roll back safely, verify across workers/tenants, and close on evidence.

## 45. Summary

**"Incident runbook applied"** on a production checklist carries value only when operations teams move cleanly **from live signals to safe decisions and actions**. Executable runbooks specify **scope, triggers, on-call responders, escalations, execution permissions, evidence preservation, containment, root-cause patches, testing, rollouts, safe rollbacks, recovery, and closure criteria**—honestly tracking assumptions and unknowns rather than guessing.

Inside `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, critical boundaries sit wherever **untrusted data becomes SQL/NoSQL, shell/CLI, LDAP/XPath, templates/expressions, HTML/DOM, file/parser inputs, or agent tool commands**. Immediate containment (disabling features, throttling traffic, revoking privileges) cuts active blast radius, yet root patches require **parameter binding, typed allowlists/DSLs, fixed argv, contextual encoding, hardened parsers, and backend authorization**. Always trace stored records and **workers/queues/cron jobs**, since controller patches do not erase second-order flaws.

Before production sign-off, validate runbooks through **appropriate drills or tabletop exercises**, documenting outcomes and gaps with owners. Wrap high-impact commands in guardrails and approvals—never driven blindly by alerts or LLM prose. When real incidents strike, never declare "safe" simply because PRs merged or WAF alerts dropped: **verify the entire live fleet, committed side effects, data/credential recovery, affected principals, and monitoring exit criteria**.

**Final principle:** **Runbooks are verifiable operational controls, never decorative prose.** When on-call engineers don't have to guess, know how to safeguard forensics, cut risky paths without reviving legacy sinks, and back every step with logs, tests, and runtime proof, **"Incident runbook applied"** genuinely protects production.
