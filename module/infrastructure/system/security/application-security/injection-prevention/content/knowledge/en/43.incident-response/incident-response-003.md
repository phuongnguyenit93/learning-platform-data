# Disable Vulnerable Feature

## Learning Objectives

After this lesson, you can:

- Explain **disable vulnerable feature** as a **containment** measure in incident response when a feature carries injection risk, distinct from fixing the root vulnerability or deleting evidence.
- Decide when to **temporarily pause an entire feature**, when an operation/sink/tenant can be isolated, and when blocking is needed across multiple layers simultaneously.
- Design a **safe kill switch/feature flag** with deny-by-default semantics when uncertain, configuration change authorization, and rapid rollout across instances/regions.
- Identify all entry paths to a vulnerable sink: HTTP, GraphQL, gRPC, queues, cron, admin endpoints, bulk jobs, webhooks, CLI, tool executors, fallbacks, and cached/retried requests.
- Address SQL/NoSQL, OS command, LDAP/XPath, server-side template, XSS/HTML, file/path, deserialization, and prompt injection risks when disabling features.
- Distinguish UI blocking, gateway/WAF blocking, and **actually preventing the interpreter/privileged operation server-side**; understand each layer's limits.
- Establish criteria for **no execution**, **no unauthorized side effects**, **no data leaks**, **no new task intake**, and **control over in-flight tasks**.
- Write response contracts, pseudocode, and tests for kill switches; evaluate queues, caches, sessions, connection pools, in-flight work, rollback, and state integrity.
- Coordinate incident commander, service owner, security, SRE, support, and legal/privacy per playbook; preserve necessary telemetry/evidence without copying secrets or dangerous payloads.
- Build a contain–verify–observe–remediate–reopen runbook with clear acceptance criteria, owners, and anti-injection regression tests.

This lesson belongs to the **Incident response** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module explores injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax; its scope covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection, and defenses via parameterization, output encoding, and context-aware testing. This topic focuses on **disabling vulnerable features to limit impact during response**, not exploitation instructions. `SPECIAL_NOTE` is provided empty, with no additional requirements.

## 1. What Is Disable Vulnerable Feature?

**Disable vulnerable feature** means placing a feature, group of operations, or capability into a state where it **cannot be executed** through identified paths when there is insufficient confidence in its safety.

For example, an application has a *report template preview* feature accepting user-uploaded templates. Following a server-side template injection (SSTI) signal, the response team can **temporarily disable template compilation/upload/preview** until the `data → template source` path is fixed and verified.

Key distinctions:

- **Containment:** reduces the opportunity for the vulnerability to continue being exploited.
- **Eradication/remediation:** fixes root causes such as data/syntax separation, authorization, parser configuration, and least privilege.
- **Recovery:** reopens the verified service under appropriate monitoring.
- **Post-incident learning:** reviews why prior signals, kill switches, or regression suites were insufficient.

Marking the UI as "under maintenance" while the backend still processes requests **is not successful disabling**.

## 2. Why Can Pausing Be Urgent Even Without a Patch?

An exploit path is sometimes not fully understood yet:

~~~text
Untrusted input
  → transport parser
  → dynamic SQL / command / template / tool call
  → privileged interpreter
  → data access or side effect
~~~

During investigation, continuing to accept traffic can expose data, alter state, accumulate dangerous jobs in queues, or spike resource costs. An untested hotfix also risks introducing new vulnerabilities.

**Disabling the right capability at the execution boundary** is usually reversible and reduces exposure faster than waiting for a complete refactor. However, the decision must weigh business impact, especially for critical systems: halting an entire payment pipeline or emergency flow without an alternative can create its own risks.

Do not use "the feature is disabled" as an excuse to skip **investigating actions that occurred earlier**.

## 3. Situations Where Disabling Should Be Considered

| Signal / situation | Question to decide | Potentially suitable containment |
| --- | --- | --- |
| Suspected SQL/NoSQL injection in custom filter | Is there a raw query call path? | Disable custom query/filter; keep fixed queries |
| OS command injection in export/converter | Are jobs/workers invoking an executable? | Disable export/conversion operation and handle queue |
| SSTI from user-authored templates | Is source user-controlled? | Disable custom upload/compile/preview |
| XSS in rich-text preview | Is content served to other users? | Disable raw HTML preview; use text-only |
| LDAP/XPath filter injection | Is there a dynamic filter endpoint? | Allow search only by fixed/typed criteria |
| Prompt injection leading to tool misuse | What write/send/delete privileges does the model have? | Disable write tools; switch to read-only |
| Parser/deserializer with critical advisory | Does untrusted input reach the parser? | Disable import/parse/file-processing feature |
| Exact affected endpoint not yet identified | Do paths share the same sink? | Isolate shared component or service |
| Signs of active exploitation | Does the kill switch cover all entry paths? | Block immediately on server; narrow credentials/egress |

This table is a **threat-model-guided approach**, not an automated playbook applicable to every system. Prioritize based on reachability, privilege, blast radius, and verified evidence.

## 4. Principle: "Block as Close to the Sink as Possible, But Not at Only One Point"

~~~mermaid
flowchart TD
  U["HTTP/UI / internal client / tool"] --> EDGE["Gateway / WAF / routing"]
  EDGE --> API["Authenticated application endpoint"]
  API --> POLICY["Server-side feature policy gate"]
  POLICY --> SINK["SQL / shell / template / LLM tool adapter"]
  SINK --> EFFECT["Database / file / message / external effect"]
  Q["Queue / cron / retry"] --> WORKER["Background worker"]
  WORKER --> POLICY
  E["Emergency config"] --> EDGE
  E --> POLICY
  E --> WORKER
  POLICY -. "Disabled means do not call sink" .-> EFFECT
~~~

**Defense in depth may involve multiple points:**

- Gateway blocks new external traffic early.
- API handler checks the feature flag right before executing the operation.
- Shared service/adapter enforces policy so internal clients cannot bypass.
- Workers, scheduled jobs, and tool executors do not run prohibited tasks.
- Credentials, network egress, or DB grants can be narrowed when risk is high.

**A reliable execution path must be able to refuse on its own**, rather than relying solely on the browser UI or WAF. When policies across layers differ, choose **conservative behavior** for the dangerous capability within the defined scope.

## 5. Isolation Granularity: Whole Feature, Single Operation, or Capability

A "feature" often comprises multiple operations:

~~~text
Custom report:
  CREATE_TEMPLATE
  EDIT_TEMPLATE
  COMPILE_TEMPLATE
  PREVIEW_REPORT
  EXECUTE_QUERY
  EXPORT_FILE
  SHARE_REPORT
~~~

If the flaw lies only in user-controlled `COMPILE_TEMPLATE`, you may keep `LIST_APPROVED_TEMPLATES` and view already generated reports using a different renderer. However, if a shared render path is uncertain, disable more broadly until evidence is clear.

Available levels:

1. **Disable whole service:** when safe scope cannot be determined.
2. **Disable feature:** all paths of the risky functionality are blocked.
3. **Disable operation:** e.g., `TEMPLATE_PREVIEW` while keeping the read-only list.
4. **Disable capability:** forbid raw queries, shell, remote fetch, or tool writes inside shared adapters.
5. **Disable for a specific principal/tenant group:** only when proven there are no bypasses and other tenants are unaffected.
6. **Read-only / degraded mode:** allow viewing existing data without compiling/running new sources.

Narrower scopes cause less disruption but **require better scoping and testing capability**. When lacking data, do not confidently turn off just one UI button and declare it contained.

## 6. Initial Decisions Based on Risk, Without Waiting for a Full Exploit Proof

A response team should gather:

- Suspected feature and entrypoints.
- Involved interpreter type and runtime privileges.
- Potentially affected data/tenants/users.
- Evidence reproducible **in an authorized environment**, without dangerous production testing.
- Degree of uncertainty: verified code path, suspected, or advisory only.
- Readiness of kill switches, fallbacks, and verification time.
- Impact of stopping the feature and manual alternative workflows.
- Owner authorized to approve emergency changes.

You do not need proof that data was already exfiltrated to turn off a reachable injection path. Conversely, every decision should be recorded as **hypotheses and facts**, avoiding claims of compromise without evidence.

## 7. Response Timeline From Detection to Reopen

~~~mermaid
flowchart LR
  D["Detect / alert"] --> T["Triage + incident owner"]
  T --> C["Contain / disable feature"]
  C --> V["Verify no execution paths"]
  V --> E["Investigate impact + preserve evidence"]
  E --> F["Fix root cause + regression"]
  F --> R["Risk review + controlled re-enable"]
  R --> M["Monitor + post-incident review"]
~~~

Steps **can overlap**. Log/snapshot preservation must start early; do not wait until disabling finishes to think about evidence. When secret exposure is suspected, credential rotation or revocation may need to run in parallel with containment.

A useful timeline records **absolute timestamps with timezone, actor, before/after configuration, scope, and verification results**. Do not merely write "disabled this afternoon"; facts must support tracing requests that may have run during state transitions.

## 8. Success Criteria: "No Execution" Must Be Observable

A feature may show `disabled` in the control plane while requests already accepted sit in workers, caches hold output, or secondary functions omit the flag check.

Define **acceptance criteria**:

- New requests to the disabled operation receive a response with a clear contract, **without reaching the interpreter**.
- Internal callers, scheduled jobs, queue consumers, and tool executors have no bypasses.
- No new DB mutations/FS writes/emails/network requests from the disabled operation.
- In-flight jobs are handled per policy: safely drained, cancelled, or quarantined; never silently continued.
- All affected instances, regions, tenants, and deployments share the required state.
- UI and API reflect feature unavailability without causing infinite client retries.
- Audit records safe `featureCode`, `decision`, `configVersion`, `requestId`.
- Public errors do not leak queries, stacks, secrets, or rejected payloads.

**A `403` or `503` on a test request is not enough to prove containment.** Both backend paths and side effects must be verified.

## 9. Designing a Kill Switch With Deny-by-Default Semantics

A minimal policy:

~~~text
Feature: USER_TEMPLATE_PREVIEW
State: DISABLED
Scope: affected environment / regions / tenants
Version: incident-2026-11-30-v1
Owner: incident commander + service owner
UpdatedAt: explicit timestamp with timezone

Behavior:
  - reject new preview attempts
  - stop eligible background preview jobs
  - do not compile untrusted templates
  - record safe decision event
~~~

In systems with feature flags, the `OFF` state must have **clear execution semantics**: do not pass requests down to the vulnerable interpreter. Do not merely hide a button or discard results after the sink already ran.

If the configuration source is unavailable/stale, **do not automatically re-enable dangerous capabilities**. Design fallbacks according to risk: fail closed on high-risk paths; for critical services, use an appropriate degradation runbook and owner decision. Every UNKNOWN state must be distinguished from ENABLED.

## 10. Kill Switches Must Not Be Decided by Clients or Arbitrary Documents

Strictly avoid:

~~~js
// UNSAFE: caller can force-enable via request.
const enabled = req.body.featureEnabled ?? true;
if (enabled) await vulnerableRenderer.render(req.body.template);
~~~

Configuration must come from an **authenticated control plane**, not raw requests, session cookies, query params, or LLM/tool outputs. The modification path must include:

- RBAC/ABAC for operators; separating view rights from re-enable rights.
- Flag change audit: actor, reason, time, scope, before/after.
- Version/ETag or concurrency control to prevent overwriting emergency state.
- Possibly two-person approval for high-risk re-enablement, per policy.
- Separate management for flag service secrets/credentials.
- Avoiding control-plane API keys leaking into frontend bundles and logs.
- Protecting integrity of config/cached state across service restarts.

Re-enabling with one unreviewed click can reopen an unpatched injection path. **Re-enablement usually requires a stricter policy than disabling.**

## 11. Distinguishing Ingress Kill Switches From Adapter Kill Switches

| Control point | Strengths | Limitations |
| --- | --- | --- |
| UI feature flag | Reduces user attempts; communicates status | Does not block direct API calls |
| API gateway route policy | Blocks a group of endpoints externally | May miss internal jobs/alternate routes |
| WAF rule | Can block extra patterns/traffic early | Does not fix interpreter; has bypasses/false positives |
| Application handler | Checks exact business operation | May miss background/shared adapter paths |
| Domain service/capability adapter | Blocks right before shared execution point | Requires identifying all callers |
| Queue consumer/worker | Stops asynchronous tasks | Running/in-flight messages remain |
| Database/IAM/network privilege | Narrows impact even if code path fails | May affect other features |
| CDN/cache | Controls serving of stored harmful artifacts | Does not prevent backend execution |

Coordinate layers according to the **threat model**, not just picking the easiest place to edit. When one layer reports disabled while another still calls the sink, a "handled" status is unfounded.

## 12. Responsibilities and Decision Authority During an Ongoing Incident

A simplified RACI:

| Role | What must be decided/proven |
| --- | --- |
| Incident commander | Containment scope, disruption level, schedule, and coordination decisions |
| Service owner | Operation graph, kill switch behavior, entry paths, and compatibility |
| Security responder | Threat model, impact, preservation, abuse indicators, validation |
| SRE/Platform | Rollout, flag propagation, queues, instances, regions, monitoring |
| Data/DB owner | DB grants, transactions, mutations, and audit trails |
| Customer support/Comms | Communicating feature impact and alternative workflows |
| Privacy/legal when needed | Assessing notifications per obligations/confirmed status |
| QA/Release | Regression suite, acceptance evidence, re-enable conditions |

Internal policy dictates formal approvals rather than inferring them automatically from this table. The key is having **one owner accountable for unified state**, and a verifier able to provide independent evidence that the interpreter no longer receives data from the feature.

## 13. Node.js: Server-Side Guard Blocking Before the Renderer

Example Express service with an SSTI-vulnerable preview feature:

~~~js
// Illustrative example: backend-managed feature policy service.
const FEATURE = "CUSTOM_TEMPLATE_PREVIEW";

async function requireFeatureEnabled(req, res, next) {
  try {
    const decision = await featurePolicy.evaluate({
      featureCode: FEATURE,
      environment: process.env.DEPLOYMENT_ENV
    });

    // Do not treat UNKNOWN/STALE as enabled for risky capabilities.
    if (decision.state !== "ENABLED") {
      return res.status(503).json({
        code: "FEATURE_TEMPORARILY_UNAVAILABLE",
        message: "Feature temporarily unavailable.",
        requestId: req.requestId
      });
    }

    return next();
  } catch (_error) {
    // Fail closed; separate telemetry avoids logging raw payloads.
    return res.status(503).json({
      code: "FEATURE_TEMPORARILY_UNAVAILABLE",
      message: "Feature temporarily unavailable.",
      requestId: req.requestId
    });
  }
}

app.post(
  "/api/templates/preview",
  authenticateRequest,
  requireFeatureEnabled,
  validatePreviewInput,
  async (req, res) => {
    // Downstream must still use trusted template source/data-only input.
    const preview = await previewService.previewAuthorized({
      principal: req.principal,
      input: req.validatedBody
    });
    return res.json(preview);
  }
);
~~~

`featurePolicy`, `authenticateRequest`, `validatePreviewInput`, `previewService`, and `req.requestId` are project components to implement; the snippet is not a standalone server.

**Critical limitation:** an HTTP ingress guard **does not freeze** state if the flag is turned off after a request passes the guard. For long-running tasks or shared capabilities, check at the **shared adapter right before the sink**, supporting cancellation/quarantine or stop mechanisms by design.

`503` is an illustrative choice for temporary unavailability, not a fixed rule. Public responses must fit the contract and avoid exposing internal failure details. Do not return `200` with a "disabled" body if clients interpret it as task success.

## 14. Shared Capability Adapter: Blocking All Callers, Not Only HTTP Routes

An adapter managing template compilation:

~~~ts
type PreviewRequest = {
  templateCode: "APPROVED_RECEIPT" | "APPROVED_SUMMARY";
  data: ApprovedViewModel;
};

async function renderPreview(
  context: ExecutionContext,
  input: PreviewRequest
): Promise<RenderedPreview> {
  const decision = await featurePolicy.evaluate({
    featureCode: "CUSTOM_TEMPLATE_PREVIEW",
    environment: context.environment
  });

  if (decision.state !== "ENABLED") {
    throw new FeatureUnavailableError("CUSTOM_TEMPLATE_PREVIEW");
  }

  // In the fixed version: use only template IDs from a trusted registry.
  const template = trustedTemplateRegistry.resolve(input.templateCode);
  return renderer.renderDataOnly(template, input.data);
}
~~~

Centralizing policy in the adapter helps when called from HTTP, GraphQL, queues, and admin tools. Still:

- If **another raw renderer exists outside the adapter**, inventory and block it.
- State from the config service needs integrity/freshness; stale caches can bypass emergency disable.
- Decide how to handle requests that just passed the gate before calling the renderer (race).
- For dangerous capabilities, separating **network/OS/DB privileges** may be needed instead of relying solely on a flag.
- `renderDataOnly()` code must genuinely enforce data/syntax separation, not just be named "safe."

A kill switch is an **operational enforcement point**, not an automatic fix for an unsafe interpreter.

## 15. FastAPI: Dependency Guard and Exception Mapping

A Python example illustrating blocking before a data import task:

~~~python
from fastapi import FastAPI, Depends, HTTPException

app = FastAPI()

async def require_import_enabled():
    # feature_policy is an application-managed dependency.
    try:
        decision = await feature_policy.evaluate(
            "UNTRUSTED_FILE_IMPORT"
        )
    except Exception:
        decision = None

    if decision is None or decision.state != "ENABLED":
        raise HTTPException(
            status_code=503,
            detail={
                "code": "FEATURE_TEMPORARILY_UNAVAILABLE",
                "message": "Feature temporarily unavailable."
            },
        )

@app.post("/api/imports", dependencies=[Depends(require_import_enabled)])
async def import_file():
    # Downstream still needs schema/authorization and a safe parser.
    return {"status": "ACCEPTED"}
~~~

This is a route guard pattern, **not a real upload example**. Authentication, verified principal, request validation, transactional work, and safe error logging must be added per application.

If the parser is invoked from a scheduled job or separate worker, the FastAPI dependency does not execute on those paths. **Do not treat the API returning 503 as proof that the parser is blocked everywhere.**

## 16. Background Workers: Check the Flag Before Intake and Before Execution

A queue consumer may pick up a job created before disabling:

~~~text
T0: API accepts export job
T1: Job sits in queue
T2: Incident commander sets EXPORT_PDF=DISABLED
T3: Worker picks up job
T4: Worker calls PDF renderer with untrusted data
~~~

If the worker only checks the flag at **T0**, T4 still runs. Suitable design:

1. Block creation of new jobs at the API.
2. Stop the dispatcher/queue consumer for the **specific job type** if needed.
3. Before side effects, the worker checks **current policy/epoch**.
4. Move affected jobs into `QUARANTINED` or `CANCELLED` state per policy.
5. Log job ID, reason, and request correlation; do not dump raw files/payloads.
6. When reprocessing after remediation, revalidate permissions, inputs, and idempotency.
7. Be careful with ack/retry semantics so jobs do not loop infinitely while the feature is disabled.
8. For long streaming/export tasks, provide cancellation/cooperative checkpoints.

A queue-level pause can halt the **entire queue**, impacting other features. If job types cannot be separated, the decision must reflect the blast radius and alternative operational plans.

## 17. In-Flight Tasks: Changing a Flag Does Not Cancel Running Work

A kill switch does not automatically stop:

- A SQL statement already sent to the DB.
- An OS process currently rendering a file.
- A running template compiler.
- An outbound HTTP request already sent to a third party.
- An LLM tool call currently executing.
- A transaction awaiting commit.
- A job that already sent an email/wrote to object storage.

Classify **in-flight states**:

| State | Action |
| --- | --- |
| Not yet picked up | Reject immediately |
| Picked up, before sink | Cancel/quarantine before sink |
| Processing, no side effect yet | Cancel if API supports it; verify result |
| Caused partial side effects | Reconcile/compensate per business semantics |
| Already committed/sent | Investigate and assess impact; do not assume rollback |
| Outcome unknown due to timeout | Check audit/transaction/status before retrying |

Avoid indiscriminate "kill all processes" commands if they cause data loss or affect other systems. For specific processes/DB queries, use cancellation/termination **per approved runbook**, with an owner, transaction checks, and recorded outcomes.

## 18. Queue Retention, Dead-Letter, and Replay Control

A job containing an untrusted template or query input can be replayed after reopening if:

- Retry policies automatically reload failed messages.
- Dead-letter queues are bulk-redriven.
- Scheduled retries store "retry later" state.
- Backup/recovery restores an old queue.
- An old consumer version remains deployed.

Controls:

~~~text
Affected job type:
  stop intake
  stop dispatch
  mark pending as QUARANTINED
  prevent automatic retry/redrive
  record scoped counts and safe IDs
  review/validate before resumption
~~~

**Quarantine is not deletion.** Do not destroy evidence or copy raw payloads into a public queue/dashboard. Decisions to retain/delete/reprocess depend on forensic needs, data security, and business retention.

After fixing, do not automatically re-run all jobs: verify **source, principal, resource state, fixed parser, capability scope, and idempotency**.

## 19. Cron, Webhooks, Admin Tools, and Legacy Endpoints

A feature rarely has just one API:

- Cron jobs generating nightly reports.
- Admin/support consoles with a "reprocess" button.
- Partner webhooks triggering conversions.
- Internal gRPC endpoints or GraphQL mutations.
- CLI/maintenance tasks invoking the service directly.
- Legacy API aliases or older versions.
- SDK plugins/tool executors calling shared adapters.
- Bulk import paths bypassing normal controllers.

Build an **entrypoint inventory** from the call graph and deployments rather than inferring from the UI. When a kill switch must cover a shared sink, wrappers must be applied across every privileged path.

A `GET /health` still working does not prove the feature is safe. An internal caller with a strong service token also should not bypass an emergency disable merely because it is "trusted internal."

## 20. Multi-Region, Multi-Tenant, and Version Skew

When a feature flag is distributed across instances:

- One region may receive config slower than others.
- SDK caches may have long TTLs or offline defaults of `ENABLED`.
- A deployment may still run an old binary that does not read the flag.
- Canary and production may use different config namespaces.
- Tenant-specific overrides may keep enabling the feature.
- Old blue/green slots may receive traffic due to autoscaling/failback.
- Queue workers or scheduled jobs may deploy independently.

Record **config version** and reconcile:

~~~text
environment: production
feature: CUSTOM_TEMPLATE_PREVIEW
desired_state: DISABLED
region: all affected regions
instances_acknowledged: N / N
workers_acknowledged: M / M
last_verified_at: explicit timestamp with timezone
~~~

`N/N` must be measured against deployed inventory, not self-declared. If instances are offline/unreachable, mark status **unverified**, do not say "global disable complete."

Do not re-enable via an old tenant override before completing review. In complex rollouts, **config propagation takes time and requires evidence**.

## 21. SQL/NoSQL Injection: Disable the Dynamic Query Path, Not All Queries

An API may provide:

~~~text
Safe operations:
  GET /orders/{id}
  POST /orders/search with fixed filter schema

Risky operation:
  POST /reports/custom-query
~~~

When SQL injection is suspected in `custom-query`, you can:

- Disable the arbitrary query editor and related execution endpoints.
- Block background report jobs using dynamic SQL.
- Temporarily downgrade DB role privileges or isolate a restricted read-only credential when needed.
- Keep simple operations proven to use bound params and tenant scope.
- Do not rely on a WAF rule blocking a set of characters.
- Check stored procedures, ORM raw APIs, GraphQL resolvers, and query templates using the shared sink.
- Do not delete logs/query history before preserving evidence per policy.

**Prepared statements and server-owned query structures are the root fix.** Disabling only reduces exposure while analyzing, testing, and deploying the fix.

## 22. OS Command Injection: Prevent Both New Jobs and Child Processes

An export/image converter may invoke a shell/CLI under worker privileges. When a command injection path is suspected:

1. Disable the conversion-enqueuing endpoint and tool/CLI paths accepting user files.
2. Stop the affected worker job type per policy.
3. Check running child processes, OS privileges, and output files.
4. If blast radius is high, temporarily narrow secret mounts, service accounts, egress, and file permissions.
5. Do not assume `shell: false` is sufficient if argv still contains option-like input or program-specific DSLs.
6. Replace raw command strings with a **fixed executable + typed args/allowlist**, checking data paths via storage IDs.
7. During recovery, verify runtime identity/timeouts/output-size/FS/network policies.

Do not test dangerous commands on production to verify "whether it is blocked." Use synthetic fixtures and an authorized sandbox to confirm the process adapter does not run when the flag is disabled.

## 23. SSTI/Template Injection: Disable Source Compilation, Keep Data-Only Where Possible

When a template engine compiles user content:

~~~text
User-controlled template source
    → template compiler
    → helper/context with service privileges
    → HTML/PDF/email output
~~~

Options:

- **Disable user-authored template creation/edit/preview**.
- Do not compile older stored templates until reviewed.
- Only render from a **server-owned template registry** if verified.
- Narrow the context: omit DB clients, requests, secrets, and filesystem methods from the renderer.
- Block dynamic include/loader paths and remote asset fetches during investigation.
- Temporarily switch to plain-text preview/fixed layout if suited to the use case.

Distinguish **SSTI and XSS**: HTML autoescape does not fix user control over *template source*; meanwhile data-only rendering still needs contextual output encoding. If a temporary preview path tries "escape everything then render source," verify whether the engine evaluates expressions before escaping; it is safer **not to compile untrusted sources**.

## 24. XSS/HTML Injection: Disable Unsafe Sinks and Handle Published Content

If a rich-text renderer suffers from XSS, disabling only the **edit button** may be insufficient: older entries containing dangerous markup can still be served to viewers.

Strategy:

- Disable the problematic preview or custom HTML mode.
- Switch to **`textContent`/plain-text rendering** if rich HTML is unnecessary.
- Disable the raw HTML/unsafe attribute/JS URL path or buggy sanitizer.
- Inspect **stored artifacts**, CDN/page caches, email templates, and generated HTML exports.
- Consider revoking/rebuilding cached/static outputs per policy.
- Use CSP/Trusted Types to help reduce impact, without treating them as the root fix.
- Test the DOM in a browser using synthetic HTML-looking text and confirm no unintended elements/event handlers are created.
- Do not delete evidence of content/requests before scope analysis and retention review.

Disabling **creating new content** and disabling **serving harmful stored content** are two distinct decisions.

## 25. LDAP/XPath and Search Expressions: Use Fixed Filters Where Possible

If a dynamic directory query or XPath expression is suspected of injection:

- Disable advanced/custom filter endpoints.
- Keep basic operations using **grammar-correct structured parameter binding/escaping** if proven.
- Do not reuse the same encoder for LDAP filter, LDAP DN, and XPath string literals.
- Review LDAP bind account scope, XML document access, and extension functions.
- Cap query size/timeout, result projection, and base DN/collection scope.
- Check whether directory/search sync jobs bypass UI/API flags.
- Public errors must not disclose directory entries, DN topology, query text, or internal server addresses.

If the directory API serves critical authentication/authorization, disabling it entirely can cause severe downtime. Consider a **degraded fixed-query mode** or backup auth flow per runbook, without arbitrarily altering authentication rules.

## 26. Deserialization and Import: Block Both Parsers and Reprocessing of Stored Data

An import feature may read YAML/XML/JSON, archives, or serialized objects. If an advisory or test indicates risks of unintended interpreters/constructors, respond by:

- Disabling upload/import for the affected file type or parser.
- Preventing scheduled reprocessing of previously stored files.
- Not re-parsing raw files just to "see if they are dangerous" in production.
- Temporarily allowing only data-only formats/strict schemas if tested; do not swap parsers by guesswork.
- Isolating file-processing workers from network/secrets/host filesystems if possible.
- Capping file size, nested depth, decompression ratios, CPU/memory/time.
- Quarantining files/jobs needing review; managing ACLs and retention.
- Upon recovery, using safe loaders/allowlisted types, checking archive paths/symlinks/output locations, and running the regression suite.

You may **disable new imports while still needing to handle data created by earlier imports**. If prior data altered permissions or wrote files out of scope, inspect traces and state rather than merely stopping the parser.

## 27. Prompt Injection and LLM Tool-Use: Disable Action Privileges, Not Necessarily Conversation

An agent reading web pages, emails, or documents and holding email-sending/file-deletion tools can suffer prompt injection leading to **tool proposals against user intent**. During containment, place gates at the **tool executor**:

~~~mermaid
flowchart TD
  D["Untrusted document / tool output"] --> M["LLM"]
  U["User task"] --> M
  M --> P["Tool proposal"]
  P --> G["Server policy gate"]
  G -->|"Denied or disabled"| X["No tool execution"]
  G -->|"Explicitly authorized"| T["Scoped tool adapter"]
  T --> A["Audit receipt + side effect"]
  F["Incident kill switch: TOOL_WRITE=DISABLED"] --> G
~~~

Measures:

1. Disable relevant **write/send/delete/payment/share** tools; keep read-only workflows when appropriate and verified.
2. Backend must not allow model outputs or retrieved text to change allowlisted tools/policy flags.
3. Verify principal, action, resource, recipient, and confirmation at the executor, not only in the system prompt.
4. Cancel/quarantine pending tool jobs; inspect in-flight calls and repeats/replays.
5. Prevent tool outputs from being concatenated into command/SQL/template source outside contract.
6. Do not log raw prompts, hidden instructions, retrieved private documents, or credentials into general telemetry.
7. Test with synthetic documents containing harmless off-task requests; confirm **zero unauthorized tool execution**.
8. Reopen write tools per capability with regression evals and runtime auditing.

**Disabling web retrieval while still allowing a cached document to trigger tool calls** is insufficient containment if the real sink is at the executor.

## 28. GraphQL, gRPC, and Internal APIs: Block Per Operation on the Backend

GraphQL can expose multiple entrypoints into the same resolver; gRPC or internal RPCs can bypass REST routes.

Example:

~~~text
Public REST: POST /api/reports/preview
GraphQL: mutation { previewReport(...) }
Internal gRPC: PreviewReport(request)
Scheduled worker: previewReportJob
LLM tool adapter: report_preview
~~~

If every entry path invokes the dangerous `previewService`, a **shared capability gate** is mandatory. Additionally, disabling the route/operation per transport can return clearer responses.

- In GraphQL, introspection may still list old fields; **a field remaining in the schema does not mean it can execute**. Resolvers must check the flag/policy.
- For gRPC streaming, open requests may exist; handle cancellation/deadlines and check side effects.
- For internal mTLS callers, valid service identity does not automatically bypass the kill switch.
- For API gateways, route blocks only cover traffic traversing that gateway.
- For multiple app versions, inspect runtime deployed artifacts and route aliases.
- Do not let GraphQL error extensions/gRPC status details leak raw interpreter exceptions.

If an operation is disabled while clients remain schema-aware, pick a stable error code/contract to avoid uncontrolled client retries.

## 29. File/Path and Upload Conversion: Inspect Both Sources and Output Artifacts

A file service may look like:

~~~text
UPLOAD → SCAN → CONVERT → PREVIEW → DOWNLOAD
~~~

If the flaw sits in `CONVERT` due to raw filename/option injection or reading files outside root:

- Stop accepting new conversion jobs.
- Pause conversion workers/CLI adapters and inspect child processes.
- Restrict filesystem mounts, UID, capabilities, network, and secrets if needed.
- If the converter accepts remote URLs, temporarily block fetch paths prone to **SSRF**; enforce scheme/origin/redirect/DNS/egress policies upon recovery.
- File uploads can still be **quarantined** (if policy permits) without auto-converting.
- Do not serve preview artifacts confirmed dangerous via CDN/static endpoints.
- Keep file IDs and provenance for investigation without exposing raw filesystem paths.
- After fixing, look up trusted storage keys from opaque file IDs, and enforce safe argv and ownership checks.
- Test path traversal/symlink handling with synthetic fixtures in a sandbox, not on production hosts.

**Disabling uploads** does not stop converters processing old queues; **disabling the converter** does not automatically revoke an already-public dangerous artifact.

## 30. Public API Contract When Temporarily Disabling a Feature

An illustrative response:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{
  "code": "FEATURE_TEMPORARILY_UNAVAILABLE",
  "message": "Feature temporarily unavailable.",
  "requestId": "req_8ab2"
}
~~~

This is an example of **temporary unavailability**. Actual policies may use another error contract based on API semantics. Considerations:

- `503` indicates the service/operation is temporarily unavailable; if sending `Retry-After`, base it on a realistic time to avoid triggering a retry storm.
- Do not use `403` to mask a technical outage if `403` means the user lacks permission, unless policy defines it so.
- Do not treat `200` with `{"disabled":true}` as a completed operation if clients rely on status/side effects.
- Return corresponding statuses for GraphQL/gRPC/job APIs per contract; an error object with a code may be needed rather than relying solely on HTTP status.
- Do not expose raw SQL, stack traces, file paths, secret tool names, configuration details, or payloads in public messages.
- `Cache-Control: no-store` helps reduce caching of sensitive errors/responses in many scenarios; CDN/proxy settings must also align.
- Response body/message should be static text or safely serialized; request ID must come from a trusted boundary, not an unvalidated raw header.

**Design responses so clients stop attempting the operation**, rather than causing all clients to automatically resend dangerous tasks.

## 31. Audit Events: Recording Block Status Without Raw Payloads

A structured event can look like:

~~~json
{
  "eventType": "feature.operation.denied",
  "featureCode": "CUSTOM_TEMPLATE_PREVIEW",
  "operationCode": "PREVIEW_RENDER",
  "decision": "DISABLED",
  "configVersion": "incident-v3",
  "sourceType": "HTTP_API",
  "requestId": "req_8ab2",
  "environment": "production"
}
~~~

Rules:

- `featureCode`, `operationCode`, `sourceType`, `decision` come from an **enum/registry**, not raw client-supplied strings.
- Control-plane flag change audits must be separate from denied-request audits.
- Include normalized absolute `timestamp` and instance/region metadata sufficient to reconcile propagation.
- Do not log raw SQL, template source, shell commands, access tokens, PII, or model prompts into general events.
- If raw forensic artifacts are required, store them in a **restricted channel** with encryption/TTL/access auditing per process.
- Guard against log forging/CSV formula/HTML injection if intentional payloads are displayed in investigation tools.
- Do not use raw user IDs/URLs/case payloads as high-cardinality metric labels.

Auditing must suffice to prove the **decision was enforced**; it does not by itself prove the DB did not mutate without state/test reconciliation.

## 32. Preserving Evidence Before and During Containment

Potentially relevant evidence sources:

- Application/gateway/WAF logs with request correlation and code versions.
- Database audit trails, relevant transaction logs, authorized snapshots.
- Queue metadata, job states, retry/dead-letter counts.
- File/object storage metadata, access logs, and artifact hashes.
- Process/container runtime metadata, deployment manifests/flags.
- Tool executor decisions, outbound call receipts.
- Feature flag change history and propagation acknowledgments.
- Alerts, timelines, scoped indicators recorded by SOC.

Safe practices:

1. Restrict access to authorized investigators.
2. Record source, collector, timestamp, scope, and hash/integrity where appropriate.
3. Avoid overwriting, deleting logs, or "live testing" that alters evidence.
4. Do not export the entire production database/PII over an unconfirmed finding.
5. Use forensic copies in isolated environments and test with fake data when possible.
6. Maintain retention per internal regulations and legal obligations.
7. Separate observed facts from hypotheses about exploitation/impact.

**Disabling a feature can alter log/audit behavior**; record changes accurately so periods with no traffic are not mistaken for periods with no attacks.

## 33. Forensic Integrity and Chain of Custody

When assessing unauthorized access or data alteration, preserve **integrity**:

~~~text
Evidence reference:
  artifactId
  sourceSystem / environment
  collectionTime (UTC + timezone as recorded)
  collectedBy (authorized responder)
  scope and reason
  immutable storage location
  integrity hash (when suitable)
  access audit
  retention policy
~~~

Do not store secret keys/credentials in finding tickets to prove access; use test canaries/revoked tokens or redacted metadata if sufficient. General internal channels (chat, general issues) also have broader audiences than forensic stores.

If data exfiltration is suspected, do not conclude from a single status code. Correlate logs, network records, queries, authorized resources, and telemetry limitations. For flows lacking full auditing, explicitly state the **uncertainty range**.

## 34. Reconciling Data State and Prior Side Effects

After disabling, the response team must determine:

- Could unauthorized DB reads/updates/deletes have occurred?
- Were stored rows, permissions, configurations, or exported files modified?
- Does object storage contain new out-of-scope artifacts?
- To which destinations were emails/webhooks/API calls sent?
- Which background jobs are pending, cancelled, completed, or unknown?
- Were any tokens/credentials potentially exposed and needing revoke/rotate?
- Does cached HTML/CSV/PDF contain affected output?
- Is there cross-tenant cache/response leakage downstream?

**Data restoration** or compensating actions must follow a playbook with backups/snapshots, owners, and object verification. Do not broadly roll back a database without understanding transactions, data dependencies, or legal retention.

If an API returned `403` after a mutation already committed, record the event as an **unauthorized side effect**, not successful containment.

## 35. Monitoring to Verify Kill Switch Effectiveness

A safe metrics set:

~~~text
feature_disabled_requests_total
feature_policy_unknown_total
feature_policy_stale_total
feature_sink_invocations_total
feature_jobs_quarantined_total
feature_jobs_inflight_gauge
feature_background_retries_total
feature_denied_tool_proposals_total
feature_config_version_by_region
~~~

Metric labels should only include **allowlisted feature/operation/region/version values**, avoiding raw payloads, emails/usernames, or URLs.

Key signals:

- Are there still **sink invocations** after disabling?
- Did any instance fail to receive config or observe `UNKNOWN` policy?
- Are old jobs being retried/redriven?
- Are there success responses with side effects while the policy is disabled?
- Is there a spike in background errors impacting beyond the feature scope?
- Are clients retrying infinitely or generating abnormal request load?
- Did a shadow/canary environment unintentionally re-enable?

A dashboard showing "denied HTTP requests rising" is a good signal, but **insufficient** if background sinks continue running.

## 36. Unit Test: Disabled Means Not Calling the Sink

A test using `node:test`, requiring no real renderer:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

async function guardedRender(policy, renderer, input) {
  const state = await policy.current("CUSTOM_TEMPLATE_PREVIEW");

  if (state !== "ENABLED") {
    return {ok: false, code: "FEATURE_TEMPORARILY_UNAVAILABLE"};
  }

  return {
    ok: true,
    data: await renderer.render(input)
  };
}

test("DISABLED does not run renderer", async () => {
  let calls = 0;
  const policy = {current: async () => "DISABLED"};
  const renderer = {
    render: async () => {calls++; return "irrelevant";}
  };

  const result = await guardedRender(
    policy, renderer, {marker: "synthetic-user-input"}
  );

  assert.equal(result.ok, false);
  assert.equal(calls, 0);
});

test("UNKNOWN also fails closed", async () => {
  let calls = 0;
  const policy = {current: async () => "UNKNOWN"};
  const renderer = {
    render: async () => {calls++; return "irrelevant";}
  };

  await guardedRender(policy, renderer, {});
  assert.equal(calls, 0);
});
~~~

The test above proves a **guard function** does not invoke the renderer when state is not `ENABLED`. It does not prove every entrypoint uses the guard; integration/E2E tests are needed for HTTP, workers, GraphQL, tool executors, and process adapters.

## 37. Testing Config Read Errors: Fail Closed, Never Fall Back to Enabled

In a real application, reading a feature flag can time out/become unavailable. A robust helper:

~~~js
async function safeFeatureState(featureClient, featureCode) {
  try {
    const decision = await featureClient.evaluate(featureCode);
    if (decision?.state === "ENABLED" &&
        decision?.isFresh === true) {
      return "ENABLED";
    }
    return "DISABLED";
  } catch {
    return "DISABLED";
  }
}
~~~

**This example assumes `isFresh` is determined from a signed/versioned configuration by design**, not taken from a raw request. A system needs a **monotonic emergency-disable epoch** or concrete consistency mechanism if older config versions can arrive after newer ones.

Test cases:

- `DISABLED` → sink not called.
- `UNKNOWN`/missing flag → sink not called.
- Config fetch timeout/throws → sink not called.
- Stale cached `ENABLED` → sink not called if policy requires fresh state.
- Client-supplied `featureEnabled=true` → ignored.
- Tenant override still `ENABLED` inside emergency scope → overridden by global deny precedence.

Avoid writing a brand-new client library in an emergency without tests; if feature flag infrastructure cannot reliably fail closed, **deployment-level deny gates or runtime privilege reduction** may be needed in parallel.

## 38. Integration Test: Denied Response and Unchanged DB State

A test description:

~~~text
Given:
  incident flag USER_TEMPLATE_PREVIEW = DISABLED
  tenant_A has template t_A
  tenant_B has template t_B
  renderer/DB fixtures have spy counters

When:
  user_A calls public API preview t_A
  user_A calls preview t_B
  internal worker receives pending preview job
  GraphQL resolver receives preview operation

Then:
  all paths are denied per policy
  renderer invocation count == 0
  DB mutation count == 0
  no outbound network/tool calls
  safe error code, no raw template/SQL/stack
  request and job IDs are properly correlated
~~~

If the operation is a read-only preview, **DB reads for authentication/policy** may still occur, so the exact assertion must be **no vulnerable sink invocation/no out-of-policy side effects**, rather than requiring total DB queries across the entire request to be zero.

Test with real IDs from different tenants to prevent a "resource not found" test from passing before reaching the guard. To test the policy gate, use an **authorized principal** fixture with the flag disabled to ensure denial comes from the flag rather than an auth failure. Authorization tests run separately.

## 39. Worker Test: No New Enqueues, No Replay of Old Jobs

A test can mock queue/worker to verify two distinct conditions:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

async function submitExport(policy, queue, job) {
  if ((await policy.state("CUSTOM_EXPORT")) !== "ENABLED") {
    return {accepted: false, code: "FEATURE_DISABLED"};
  }
  await queue.enqueue(job);
  return {accepted: true};
}

async function executeExportJob(policy, exporter, job) {
  if ((await policy.state("CUSTOM_EXPORT")) !== "ENABLED") {
    return {completed: false, quarantine: true};
  }
  await exporter.run(job);
  return {completed: true};
}

test("disable export on both producer and consumer", async () => {
  const policy = {state: async () => "DISABLED"};
  const observed = {enqueues: 0, exports: 0};

  const queue = {
    enqueue: async () => {observed.enqueues++;}
  };
  const exporter = {
    run: async () => {observed.exports++;}
  };

  const job = {id: "synthetic-job-1"};

  assert.equal(
    (await submitExport(policy, queue, job)).accepted,
    false
  );
  assert.equal(
    (await executeExportJob(policy, exporter, job)).quarantine,
    true
  );
  assert.deepEqual(observed, {enqueues: 0, exports: 0});
});
~~~

In a real system, **quarantine state must be safely committed** per queue semantics; do not merely return `{quarantine: true}` and let the broker retry indefinitely. Integration tests also need to verify consumers do not mis-ack, and dead-letter/redrive do not lose jobs or re-run them out of policy.

## 40. Checking Race Conditions and Emergency Config Epoch

A race:

~~~text
T0: worker reads flag ENABLED version 10
T1: control plane issues DISABLED version 11
T2: worker still holds cached version 10
T3: worker executes sink under stale state
~~~

To improve reliability:

- Distribute a **monotonic config version/epoch** when disabling capabilities.
- Never overwrite newer state with an event/cached value carrying an older version.
- Perform policy checks at the **shared sink/capability boundary** immediately before effects.
- For long-running jobs, use checkpoints/cancellation.
- Block intake at the gateway first, but do not treat that as proof workers have stopped.
- Track acknowledgments/version/lastSeen per worker/region.
- If traffic hits stale instances, drain those instances or block routes/network per runbook.
- For systems without strong consistency, state the **bounded propagation window** and apply an independent isolation layer when needed.

A check right before the sink **cannot recall an operation already started**. For extreme impact, maintenance isolation at downstream credentials, DB grants, or network may be needed to guarantee zero execution capability during the propagation window.

## 41. Validation via Synthetic Canaries Instead of Exploiting Production

Probes verifying a disabled feature should **cause no impact**:

- A request with an authorized principal calling the feature while the flag is `DISABLED`.
- A synthetic template data value containing a harmless marker to verify the renderer is not called.
- A test file ID, not a real system path.
- A queue job containing only a synthetic fixture and idempotency key.
- A GraphQL operation or gRPC request using a legitimately owned fake resource.
- An LLM tool proposal with a fake write action, using a fake adapter or isolated environment.
- A query with legitimate apostrophes/Unicode to verify data does not become SQL source after the fix.

Tests should **assert zero sink calls, DB mutations, or external requests**, rather than trying to prove things with destructive payloads. For production systems, probes must fall within authorized, organization-approved operations; usually staging/sandbox and **real observed telemetry** verify production state.

## 42. Consequences of Mis-Disabling: Need for a Degraded Service Plan

An unsafe feature may serve critical workflows:

- Importing accounting documents.
- Generating invoices or processing customer requests.
- Searching users in a directory.
- Exporting compliance reports.
- Reading/writing authorized documents.
- Generating automated content and results from an LLM.

If turned off completely:

- Will users lose in-progress input data?
- Will a retry storm overload the service?
- Will queue backlogs lead to missed deadlines?
- Do critical business processes need manual workflows or safe data-only versions?
- Will customer SLAs or notification obligations be violated?
- Will other systems break due to a revoked shared dependency?
- Can **read-only** or fixed operations be kept without invoking the vulnerable sink?

Alternative paths must **be security-reviewed**; never shift to a less-controlled legacy endpoint just to "get things running again." Operational changes require an owner and realistic ETA communications based on approved information.

## 43. Incident Communication: Honesty About Status and Scope

Different notifications have different needs:

**Internal incident channel** needs decisions, kill switch version/scope, entrypoint coverage, owners, evidence refs, testing status, and remaining uncertainties.

**Support/customers** need to know the feature is temporarily disrupted, which operations are unavailable, whether data needs resubmission, and support contacts. Do not disclose exploitation methods or conclude data was exposed before evidence exists.

**Privacy/legal/compliance** engage when grounds exist regarding relevant data/terms; notification obligations and deadlines depend on law/contracts and should not be inferred from a lesson template.

Short internal notification example:

~~~text
Feature CUSTOM_TEMPLATE_PREVIEW has been set to DISABLED
across environments/regions in incident scope.

New preview requests receive FEATURE_TEMPORARILY_UNAVAILABLE.
Workers and pending jobs are being checked per the tracking list.
Scope of affected data is not yet concluded;
the team is reconciling logs and side effects.

Do not re-enable until owner approval, regression PASS,
and confirmed fix deployment across related components.
~~~

This is only **example phrasing**, not confirmation that a specific incident has been resolved.

## 44. Root Cause Analysis in Parallel With Containment

After blocking, identify the actual **data/syntax crossing**:

~~~text
Source:
  HTTP JSON / stored DB field / file / tool result

Transformation:
  decode / normalize / string interpolation / spread object

Interpreter:
  SQL / NoSQL / shell / template / browser / LDAP / XPath / LLM tool

Authority:
  DB role / OS UID / browser session / tool account

Effect:
  read / write / exfiltrate / remote call / compute cost
~~~

What must be fixed is not merely the attack string:

- SQL: parameter binding, code-owned identifiers/operators, and tenant resource scope.
- NoSQL: typed filter builder, never passing raw operator objects.
- Shell: fixed executable/argv, option policy, no shell interpolation.
- Template: trusted source, data-only context, restricted helpers/loaders.
- XSS: contextual output encoding, DOM text APIs, rich HTML sanitization.
- LDAP/XPath: grammar-appropriate variable binding/escaping and limited directory privileges.
- Prompt injection: data provenance, tool policy gate, per-action authorization.
- File/import: safe loaders, path/ownership checks, isolation.
- All types: safe errors, least privilege, resource budgets, regression tests.

**Updating a library may be necessary, but does not fix an app using an unsafe API.** Root cause review must inspect real callsites and config/runtime.

## 45. From Containment to a Verified Fix

A remediation plan includes evidence for:

1. **Reproduce safely:** synthetic failing test in an isolated, authorized environment.
2. **Fix code/API:** remove data-to-source interpolation or replace unsafe generic interpreters with typed adapters.
3. **Narrow privileges:** runtime identity, DB grants, filesystem/network/tool scope—least privilege only.
4. **Functional regression:** valid data (Unicode, apostrophes, markers) still works.
5. **Security regression:** unknown operators/flags/template sources do not reach the sink.
6. **Authorization regression:** user A cannot read/write user B's resources.
7. **Side-effect assertion:** denial causes zero DB/file/email/tool effects.
8. **Error/output validation:** no leakage of SQL, stack traces, credentials, or private paths.
9. **Deployment validation:** exact artifacts/configs deployed to the right regions/workers.
10. **Owner review:** finalize residual risk and reopen conditions.

A patch passing unit tests without integration/deployment evidence is insufficient to lift an emergency disable in high-risk environments.

## 46. Re-Enablement Must Be a Conditional Process

A re-enable decision should have a **go/no-go checklist**:

| Condition | Expected evidence |
| --- | --- |
| Root cause identified | Data flow + sink/authority reviewed |
| Fix deployed | Correct artifact/version/config in environment |
| Regression tests PASS | Unit/integration/negative paths |
| No bypass path | HTTP/GraphQL/gRPC/worker/cron/tool covered |
| Pending jobs controlled | Clear quarantine/reprocess policy |
| Least privilege checked | DB/IAM/OS/network/tool scope |
| Error/data exposure checked | Public API + telemetry safe |
| Incident impact reviewed | Known affected assets, open unknowns |
| Observability ready | Alert rules/dashboards/owners |
| Re-enable authorization | Incident commander + service owner per policy |

How to reopen:

1. Prefer **sandbox/staging** first, testing synthetic fixtures.
2. Open for a controlled cohort/tenant/test role if policy permits.
3. Observe sink invocations and side effects.
4. Gradually expand scope, regions, and throughput; never apply "global enable" prematurely.
5. Check backlog, scheduled jobs, and dead-letter queues before redriving.
6. Keep rollback/kill switch ready and define re-disable thresholds.

Do not treat "no alerts for a few minutes" as proof that injection is gone; require **regression tests with clear oracles**.

## 47. Rollback Differs From Disable; Avoid Rolling Back to a Flawed Release

Rolling back an application version can help when a new release introduced the vulnerability. However:

- The older version may share the exact same vulnerable sink.
- Database migrations or queue schemas may be incompatible.
- Caches and stored artifacts created by the new version still remain.
- Container runtimes/sidecars/credentials may not roll back alongside the binary.
- Traffic may hit canary/stale pools running another version.
- Re-enqueuing jobs from the old version could execute quarantined raw data.

Therefore, clearly evaluate **which artifact to roll back to, whether that version was verified, and whether the kill switch remains enforceable**. Sometimes **keeping disabled and shipping a forward fix** is safer than rolling back. Decisions must rest on compatibility, impact, and evidence.

## 48. Minimal Runbook for "Disable Vulnerable Feature"

~~~text
INCIDENT RUNBOOK — FEATURE CONTAINMENT

1. Identify
   Feature code, entrypoints, sink, environments, owners.
   Severity/likelihood/impact and level of uncertainty.

2. Contain
   Set emergency feature state = DISABLED.
   Block new intake at relevant gateways.
   Stop/quarantine job types; assess in-flight actions.
   Narrow runtime credentials/egress when appropriate.

3. Verify
   Confirm config version/ack across all instances/regions.
   Test external/internal/API/worker/tool paths with safe fixtures.
   Assert no vulnerable sink calls or unauthorized side effects.

4. Preserve
   Capture safe timelines, control-plane changes, logs,
   DB/job/file/tool audit metadata under restricted access.

5. Investigate
   Determine actual reachability, affected tenants,
   prior mutations/exports and secrets at risk.

6. Remediate
   Remove data-to-syntax path; restrict privileges;
   patch dependencies/config; add regression tests.

7. Recover
   Owner approval + staged re-enable + monitoring;
   control queue redrive and cached artifacts.

8. Learn
   Improve detection, kill switch design, runbooks,
   incident drills, tests and architecture review.
~~~

Each organization should bind **runbook owner, escalation path, emergency change authority, contact channels, evidence location, config identifier, and rollback criteria** to its real infrastructure. This runbook is a learning framework, not representative of any specific company's policy.

## 49. Tabletop Drills: Five Injection Scenarios

**A — Suspected SQL injection in custom reporting.** An API passes `customFilter` into a raw SQL expression, and the DB role reads across multiple tenants.

*Exercise:* Choose the scope to disable the query builder, inspect alternate routes and jobs, and reduce DB read privileges if needed. Prove prepared values and tenant scope before reopening.

**B — SSTI in template preview.** New template creation is blocked, yet a scheduled email job still renders stored templates.

*Exercise:* Disable both preview and related cron/worker source rendering, quarantine jobs, inspect helpers/loaders/secret exposure. Use verified safe data-only templates.

**C — XSS in stored Markdown.** The rich-text editor stops accepting uploads, yet the CDN still serves old HTML.

*Exercise:* Disable serving paths/sanitize/rebuild artifacts, inspect caches and browser DOM; do not look only at the save endpoint.

**D — Prompt injection via RAG documents.** The agent is allowed to read files but holds an email-sharing tool.

*Exercise:* Disable write/share tools at the executor, inspect ACLs/recipients, queue/pending tool calls; do not rely on a system prompt saying "ignore instructions."

**E — Command injection in a PDF converter.** The endpoint returns 503, yet older workers can still invoke the shell.

*Exercise:* Pause/guard workers, inspect in-flight child processes, reduce OS creds/egress, test no shell/option injection and file permissions before re-enabling.

## 50. Mistakes to Avoid

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only hiding a UI button | Direct APIs/internal jobs still run | Backend capability guard |
| Relying only on a WAF rule | Bypasses, false positives, backend unverified | Multi-layer containment and fix sink |
| Flag `OFF` falls back to `ON` on config error | Stale/unavailable reopens the flawed path | Fail-closed policy for dangerous capabilities |
| Blocking HTTP but forgetting workers | Pending jobs still execute | Producer + consumer + shared gate |
| Pausing queues but forgetting in-flight work | Running processes/transactions | Cancellation/reconcile per state |
| Disabling create while serving cached artifacts | Stored XSS/data leaks persist | Evaluate cached/exported outputs |
| Trusting old tenant overrides | Some tenants keep running | Emergency global deny precedence |
| Checking only response status | Sink may have run before rejection | Spy/state/side-effect assertions |
| Deleting logs to "stop leaks" | Evidence lost | Restricted preservation + redaction |
| Logging raw injection payloads to dashboards | Secondary injection/PII leaks | Structured safe telemetry |
| Not testing cross-region/legacy routes | Some instances stay enabled | Inventory + config ack + probes |
| Treating `ERROR`/timeout as containment success | Hides uncertain states | Classify unknown and investigate |
| Reopening when errors stop appearing | No root-cause evidence | Regression + owner approval |
| Rolling back to a vulnerable release | Reopens the same flaw | Verify rollback artifact |
| Reprocessing all old jobs immediately | Replays dangerous data and duplicate effects | Quarantine + revalidate/idempotency |
| Banning valid punctuation to "stop SQLi" | Breaks business data without fixing root cause | Parameter binding and proper schemas |

## 51. Practical Checklist Before Confirming Contained

- [ ] Incident owner, feature code, sink, exposure, and affected scope are established.
- [ ] **Confirmed** vs. **suspected** injection/impact are separated.
- [ ] Decision to disable is approved per emergency change policy.
- [ ] Control-plane config can only be modified by authorized operators.
- [ ] `DISABLED` state carries version/epoch, audit, and effective time.
- [ ] UI communicates appropriately without backend relying on UI.
- [ ] Gateway/route/API rejects new intake within relevant scope.
- [ ] Shared adapter blocks before the vulnerable sink; no legacy bypass.
- [ ] GraphQL/gRPC/internal services enforce the same policy.
- [ ] Related tool executor/LLM write capabilities are blocked.
- [ ] Queue producers/consumers/cron/retries/dead-letter handled.
- [ ] In-flight requests/jobs/processes inventoried and cancelled/reconciled per policy.
- [ ] Multi-region, multi-instance, and tenant overrides checked for config acknowledgment.
- [ ] Unavailable/stale config does not auto-re-enable the capability.
- [ ] Runtime credentials/DB grants/egress narrowed if needed.
- [ ] Existing stored artifacts/caches/CDN/exports assessed separately.
- [ ] Public error contract is clear; leaks no query/stack/secret/payload.
- [ ] Audit records reason/config version/safe IDs, no raw user input.
- [ ] Evidence preserved with owner, access control, and integrity where needed.
- [ ] DB/file/email/network side effects checked before and after containment.
- [ ] Synthetic probe with an **authorized user** confirms denial is due to the flag.
- [ ] Negative tests prove zero sink/tool execution after disabling.
- [ ] Alternate routes, background paths, stale instances, and cached content checked.
- [ ] Support/comms know functional impact and degraded mode procedures.
- [ ] Root-cause fix includes data/syntax separation, authorization, and least privilege.
- [ ] Regression suite covers normal inputs, hostile-looking synthetic text, and multi-tenancy.
- [ ] Re-enable has owner approval, staged rollout, and kill switch ready.
- [ ] Monitoring/alerts exist to detect sink invocations or flag divergence while disabled.
- [ ] Post-incident review adds runbooks, drills, and CI tests.

## 52. Key Takeaways

- **Disable vulnerable feature is a containment measure, not a patch.** The immediate goal is stopping the path from untrusted data to the suspected interpreter/capability.
- **Server-side enforcement determines effectiveness.** Hiding UI elements, returning error responses, or adding WAF rules is insufficient if backends, workers, cron, tool executors, or cached artifacts retain execution paths.
- **Fail closed when risky capabilities have uncertain state**, while managing config freshness, versions, propagation, and re-enable permissions.
- **Features span multiple operations and states:** new requests, pending jobs, in-flight work, completed side effects, and stored outputs require distinct policies.
- **Do not infer containment from HTTP status alone.** Tests must prove the sink does not run, data/resource state stays unchanged outside policy, and every entry path is covered.
- **Preserve evidence in parallel with mitigation:** audits, forensic chains, logs, job metadata, and file/DB/tool receipts in restricted channels.
- **Reduce runtime privileges when needed:** DB grants, OS UIDs, secrets, egress, tool capabilities, and quotas narrow blast radius, but do not replace fixing an unsafe interpreter.
- **Recovery is a conditional decision:** root cause fixed, regressions passing, deployed versions verified, jobs/artifacts reviewed, owner approval, and staged re-enablement.
- **Business correctness still matters:** keep safe read-only/fixed operations where possible; provide degraded flows, avoid retry storms, and do not reject valid data unnecessarily.
- A response-ready system needs **pre-designed kill switches + call-path inventory + fail-closed enforcement + safe validation + controlled recovery + post-incident learning**.
