# Template evaluation alert: monitoring and alerting when content is interpreted as a template

In web, email, reporting, CMS, and document-generation platforms, template engines are legitimate components: an application loads a **controlled template**, supplies **data values**, and renders HTML, text, or PDF output. Risk arises when an untrusted string shifts from **data** to **template source**, or when a template can access helpers, objects, and capabilities beyond business needs.

A **Template evaluation alert** is a mechanism for **collecting signals, detecting anomalies, and alerting** when an application evaluates or attempts to interpret a template out of policy. It helps detect **Server-Side Template Injection (SSTI)**, unauthorized template compilation, sandbox violations, forbidden helper/capability access, or abnormal render frequency shifts. However, alerting is **not** the sole injection prevention measure: template creation/rendering policies, authorization, sandbox boundaries, and strict data/template separation are the root defenses.

This lesson belongs to the **Monitoring** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. Its connection to injection is that untrusted data can be interpreted by an engine as **template syntax** rather than text; monitoring at this boundary tells operations *what behavior may have occurred*, *what scope was affected*, and *how to respond*, without replacing query parameterization, output encoding, authorization checks, or context-aware sandboxes.

> **Core principle:** Do not fire alerts merely because a request contains characters resembling template delimiters. Alerts carry value when measuring **decisions or actions at the template-evaluation boundary**, checking template provenance against policy, and linking endpoint, tenant, caller, engine, version, and confidence—**without excessively collecting raw secrets, template sources, or user data**.

Code snippets and events below support defensive design in systems owned by your engineering team. Example domains use **example.invalid**, and all IDs are hypothetical.

## 1. Learning objectives

After completing this lesson, you will be able to:

- Distinguish **template source**, **template data**, **compile/parse**, **render/evaluate**, and **output serialization**.
- Understand why a legitimate template render is not inherently a sign of SSTI.
- Identify reliable telemetry collection points across request pipelines, services, workers, and template engine adapters.
- Build a **trusted template registry** and policies governing who may create, edit, compile, or render templates.
- Design structured security events for **template_evaluation_allowed/blocked/failed/suspicious**.
- Leverage signals from template provenance, dynamic compilation, sandbox violations, helper access, policy decisions, spikes, unexpected engine versions, and resource budgets.
- Distinguish **preventive blocking**, **detective alerting**, and **forensic evidence**.
- Propose thresholds, severity levels, enrichment, correlation, suppression, and false-positive reduction.
- Avoid confusing validation errors, template syntax errors, HTML escaping, and WAF patterns with confirmed exploitation.
- Write an illustrative wrapper around template rendering and safely instrument it with loggers/metrics/tracing.
- Understand instrumentation patterns in Jinja2, Nunjucks, Handlebars, Thymeleaf, or other engines without assuming a shared API.
- Design alert rules, dashboards, incident runbooks, and tests for template source controls.
- Protect data across logs, traces, exception messages, output artifacts, emails, and reports.
- Measure detection effectiveness via coverage, latency, false-positive rates, noisy tenants, and replay tests.

## 2. What is template evaluation?

### 2.1. Legitimate template lifecycle

An email system may have a template:

~~~text
Hello {{ customer_name }},
Order {{ order_number }} has been received.
~~~

The application stores templates approved by the **product team**, then renders them with **customer_name** and **order_number** as data.

~~~mermaid
flowchart LR
  A["Approved<br/>template source"] --> C["Compile / parse"]
  C --> D["Compiled template"]
  B["Typed data values<br/>from request/DB"] --> E["Render"]
  D --> E
  E --> F["Output text/HTML/PDF"]
  F --> G["Output encoding / sanitizer<br/>per context"]
~~~

In this flow, high render volume is normal—potentially millions of renders per day. **Do not alert on every render**. Use aggregated metrics for baselines and emit security events only on policy deviations.

### 2.2. Data vs template source

| Property | Template source | Template data |
|---|---|---|
| Nature | Content containing engine control syntax | Values interpolated into a template |
| Create/edit rights | Code owner, publisher, or authorized editor feature | Request/DB/partner data per business logic |
| Processing | Parsed/compiled/evaluated by engine | Bound as values; escaped/output-encoded per sink |
| Core security focus | Provenance, helper/capability allowlist, sandbox | Validation, authorization, taint, output encoding |
| Primary risk | Turning untrusted text into privileged expressions | Misinterpreted as template source or raw HTML |
| Useful telemetry | Template ID/version/hash, trust tier, compile policy | Type, source category; avoid raw values |

A classic design flaw is passing request content into **compileString** or **renderFromString** for arbitrary users who only intended to display a message. That shifts privileges from **data** to a **program-like template language**.

### 2.3. Compile vs render, evaluate vs output encoding

- **Compile/parse**: engine interprets source into an intermediate form such as an AST or compiled template.
- **Render/evaluate**: engine combines the template and context to produce output; expressions may execute.
- **HTML escaping/output encoding**: placing output into HTML text, attribute, URL, or JS contexts without turning data into code.
- **Sanitize**: enforcing a policy on permitted HTML/rich text, not a general sandbox for template engines.

One application compiles templates once at deploy and renders many times; another compiles per request. **Baseline compile frequency according to architecture**, rather than using one fixed threshold across all systems.

### 2.4. Is template evaluation always dangerous?

No. Rendering a trusted template with validated/escaped data is normal operation.

SSTI risk depends on:

1. Does untrusted input reach a **template source** position?
2. Does the engine evaluate expressions/helpers within source?
3. Can templates access objects, methods, files, network, or command APIs?
4. Is source approved and scoped by tenant, role, and namespace?
5. Does a downstream parser/renderer reinterpret the output?
6. Are timeouts, memory, output sizes, and sandboxes enforced?

Seeing double curly braces in text is not enough to answer those questions.

## 3. Threat model for monitoring template evaluation

~~~mermaid
flowchart TD
  U["Client / partner / webhook / stored user text"] --> A["Input validation"]
  A --> B["Business service + authorization"]
  B --> C{"Template provenance<br/>verified?"}
  R["Trusted template registry<br/>ID, version, owner, policy"] --> C
  C -->|Allowed| D["Engine adapter / render boundary"]
  C -->|Denied| X["Block + security decision event"]
  D --> E["Sandbox/helper/budget checks"]
  E --> F["Output sink"]
  D --> T["Structured telemetry"]
  X --> T
  T --> M["Metric / trace / event stream"]
  M --> Q["Detection rules + correlation"]
  Q --> S["Alert + triage + response"]
  Z["Raw source / context / secrets"] -. "Never log automatically" .-> T
~~~

### 3.1. What attackers may control

- Form fields, comments, tickets, profile text.
- CMS rich text, email subjects/bodies, report titles.
- Search filters or user-defined variables.
- Webhook payloads and partner imports.
- Records persisted in databases.
- Uploaded files containing template-like content.
- URLs/queries/headers if services accidentally pass them as template source.
- Template names or paths supplied by clients.
- A restricted template editor, if supported by the product.

An actor may be a legitimate user authorized to submit data, yet unauthorized to author templates. **Monitoring must understand entitlements**, not merely authenticated vs unauthenticated status.

### 3.2. What the engine can touch

Depending on library and configuration, template evaluation can reach:

- Registered helpers and filters.
- Models and object properties.
- Environment-specific globals.
- Filesystem/URL/resource loaders.
- App-passed database/session references.
- HTTP clients or runtime objects if configured too broadly.
- Template includes/imports/partials.
- Resource consumption, CPU/memory/output size.
- HTML/URL/script output parsers.

**Do not assume every engine exposes all these capabilities.** Threat models must inspect the exact API and sandbox deployed.

### 3.3. Three distinct outcomes

| Status | Meaning | Typical action |
|---|---|---|
| **Allowed render** | Permitted render completing normally | Baseline metrics, optional trace sampling |
| **Blocked evaluation** | Policy stopped compile/render due to provenance, authz, or capability | Structured security event, alert per risk level |
| **Unexpected failure/violation** | Engine exception, sandbox/budget hit, or policy drift | Diagnostics, correlation, and alert when evidence supports |

A syntax error in a developer-authored template is likely a **quality incident**, not necessarily a security incident. An **untrusted source blocked by policy** can be a notable security signal even though zero code evaluated.

### 3.4. Never confirm “successful exploitation” from a single pattern

- Users may input template-like syntax as programming tutorial text.
- Authorized security scanners may send probes.
- Legitimate email template editors naturally contain placeholders.
- Escaped text can still contain delimiters.
- Compilers can report syntax errors from non-user sources.
- Template engines may log warnings when routine variables are missing.

Therefore, **delimiter-based** rules should remain low-confidence supporting signals unless combined with evidence from the **render boundary**.

## 4. Defining monitoring scope: inventory before writing alerts

### 4.1. Inventory of render paths

A useful inventory:

| Workload | Template source | Permitted roles | Renderer/sink | Required monitoring |
|---|---|---|---|---|
| Server-rendered web pages | Bundled code templates | Engineering team | HTML | Engine version, render failures |
| Transactional emails | Approved template registry | Authorized publishers | HTML/text email | Template ID/version, renderer, sender tenant |
| CMS template editor | Tenant-author templates | Tenant editors, restricted policy | HTML | Publish/compile decisions, sandbox, budgets |
| Reports/PDF | Trusted report templates | Report service | HTML→PDF | Render/outbound assets, resource limits |
| Notifications | Code-defined templates | Notification service | Text/HTML | Unexpected source changes |
| User-created dashboards | Controlled DSL/AST | Tenant owners per role | Dashboard | Grammar violations, AST validation |
| Background replays | Versioned queue templates | Worker service | Multiple sinks | Provenance/tenant context propagation |
| Migrations/legacy imports | Converted data | Dedicated migration role | DB/store | Unexpected compile, policy exceptions |

Do not instrument only HTTP controllers when template engines actually execute inside queue workers, cron jobs, or batch exports.

### 4.2. Basis for determining “allowed”

A trustworthy allowlist includes:

- Engine identifier and version family.
- Registered template ID, version, or content digest.
- Source origin: bundled, registry, reviewed tenant editor, external.
- Tenant/project/owner and publish/render permissions.
- Allowed operations: compile, render, preview, publish, export.
- Trusted helper/filter list and include/import policy.
- Max render time, recursion/depth, output size.
- Sink: HTML, text, email, PDF, JSON.
- Appropriate sandbox/capability restrictions.
- Policy state: active, deprecated, revoked.

**Filename-string allowlists alone are insufficient**, because files can be modified or path resolvers altered; use versions/digests/provenance and strict storage permissions.

### 4.3. “We have no dynamic templates” is an assumption that must be proven

A product may claim “we don't let users write templates”, yet code still contains:

- Rendering HTML emails from DB strings.
- Formatting notifications via interpolation helpers.
- Theme/config files parsed as templates.
- CMS preview APIs.
- Report builders using expression syntax.
- Error pages rendering dynamic fragments.
- Dependencies calling render-from-string by default.

Only inventories and runtime telemetry reveal all actual execution paths.

## 5. Event taxonomy and signal hierarchy

Name events after **what was observed**, without overstating certainty.

| Event | Meaning | Recommended level |
|---|---|---|
| **template.compile.allowed** | Compiled from permitted source | Baseline/metric |
| **template.render.allowed** | Rendered template within policy | Baseline/metric |
| **template.compile.denied** | Policy rejected source/capability | Security decision |
| **template.render.denied** | Insufficient rights to render template | Security decision |
| **template.sandbox.violation** | Sandbox/engine reported policy violation | High-confidence signal if sensor is trusted |
| **template.helper.denied** | Attempted disallowed helper/filter | Medium/high depending on editor/engine |
| **template.include.denied** | Include/import outside allowlist | Medium/high depending on provenance |
| **template.budget.exceeded** | Exceeded time/output/complexity | Reliability; security with context |
| **template.syntax.failed** | Parser/compile syntax error | Operational; escalate only when correlated |
| **template.render.failed** | Render threw unexpected exception | Operational; investigate if security signals exist |
| **template.source.changed** | Template version/hash changed out-of-workflow | Integrity, typically high |
| **template.policy.changed** | Policy/sandbox/helper registry changed | Audit/security change |
| **template.engine.changed** | Engine/plugin version changed | Change management |
| **template.evaluation.suspicious** | Correlation rule outcome | Alert decision, not a raw engine event |

### 5.1. Observations and conclusions must stay separate

A **syntax.failed** event is a technical event. An **evaluation.suspicious** event is a detection engine conclusion based on evidence and policy. Never log every syntax error as “SSTI attack successful”.

### 5.2. How trustworthy is the data?

Rank signals in order of reliability:

1. **Policy blocks right at the compile/render boundary**, with provenance and roles.
2. **Sandbox/helper/loader denied events** emitted by a controlled engine adapter.
3. **Out-of-workflow template source changes**, with version/digest verification.
4. **Abnormal frequency patterns of syntax/validation failures** by route/actor/tenant.
5. **WAF or delimiter regex patterns** — low-context heuristics only.

A pattern can appear legitimately in template engine documentation. What matters is **whether it was compiled as template source**.

### 5.3. Severity classification based on risk, not volume alone

- **Critical/High:** A compile attempt from an untrusted source blocked by policy on an endpoint without user-template support, or a runtime sandbox hitting privileged capabilities; verify instrumentation trustworthiness.
- **High/Medium:** Production template source digest changed outside the approval pipeline; helper policy abnormally relaxed.
- **Medium:** Burst of compile failures tied to a confirmed user-controlled source.
- **Low/Informational:** Single syntax error during tenant editor preview; render warning on a newly deployed template.

Final severity also depends on data sensitivity, exposure, potential blast radius, and corroborating signals.

## 6. Structured telemetry: what to log and what not to log

### 6.1. Minimal yet investigable event schema

Example event when an unauthorized source reaches the compile boundary:

~~~json
{
  "schemaVersion": 1,
  "eventType": "template.compile.denied",
  "eventId": "evt-example-01",
  "timestamp": "2026-11-30T09:00:00Z",
  "service": "notification-service",
  "environment": "production",
  "routeId": "notifications.preview",
  "operation": "compile",
  "outcome": "blocked",
  "reasonCode": "untrusted_template_source",
  "policyId": "template-policy-v4",
  "engine": "nunjucks",
  "engineVersion": "approved-version-family",
  "templateId": "template-reference",
  "templateVersion": "v12",
  "templateSourceClass": "user-supplied",
  "templateTrustTier": "untrusted",
  "principalKind": "tenant-user",
  "tenantRef": "internal-scoped-tenant-id",
  "requestId": "server-generated-request-id",
  "traceId": "opaque-trace-reference",
  "renderDurationMs": null,
  "outputBytes": null
}
~~~

This is an *illustrative* schema, not a mandatory format. **tenantRef** and **principalKind** belong only in authorized channels; never return full internal events to end users. Engine version must come from runtime or release metadata, never client-supplied metadata.

### 6.2. Field table and sensitivity levels

| Field | Purpose | Risk/policy |
|---|---|---|
| **eventType** | Rule matching | Stable enum, server-owned |
| **eventId** | Dedup/correlation | ID carrying no secrets |
| **timestamp** | Ordering and detection window | Clock sync |
| **service/environment** | Owner/runbook routing | Do not expose topology publicly |
| **routeId / jobType** | Workload scope | Route template ID, not raw URL |
| **operation / outcome** | Compile, render, preview, block | Enum, never from request |
| **reasonCode** | Machine-readable detection reason | Allowlist; not raw error.message |
| **engine / engineVersion** | Policy and regression identification | From deployment |
| **templateId/version** | Locate related template | Registry ID; avoid user content |
| **sourceClass/trustTier** | Separate trusted/untrusted | Verified from provenance |
| **principalKind** | Role category | Do not use raw emails |
| **tenantRef** | Isolation and investigation | RBAC, retention, masking if needed |
| **requestId/traceId** | Log/trace lookup | Opaque; single ID safe to share |
| **duration/outputBytes** | Detect abuse/resource exhaustion | Bounded numeric measurements |
| **policyId** | Identify active rule set | Internal version |
| **stack/exception** | Deep debugging when truly needed | Internal channel only, redacted |
| **template source / context** | Rarely needed for detection | Do not capture by default |

### 6.3. Do not log raw template source

A template can contain:

- Private email content.
- Customer records, orders, monetary amounts, addresses.
- API keys accidentally embedded in source.
- Internal documentation or intellectual property.
- Sensitive helper names or query logic.
- Attacker-crafted CRLF, markup, or log-injection strings.
- Tenant B's data inside a mis-scoped render context.

Therefore, **never log full source into event logs just to check for template syntax**. Most detections work fine with **templateId/version, policy decisions, sourceClass, reason codes, and bounded counters**.

If evidence is required, use a separate approved collection flow with encryption, RBAC, retention, and minimal payload capture. Never let everyone with metrics access view raw template sources.

### 6.4. Hashes, HMACs, and fingerprints

Hashing a template detects source changes, but:

- Raw SHA-256 of a low-entropy template lets anyone with the log verify candidate templates via dictionary checks.
- A hash proves neither content safety nor publisher authorization.
- Matching a registry digest is only meaningful if the registry is protected from unauthorized writes.
- Hashing raw source vs normalized source carries different semantics.
- Never put private template digests in public error responses.

For private correlation needs, use a server-owned **keyed HMAC**, rotate keys per policy, and never log the key. For integrity verification, digests and origins must be protected by trusted signing/approval workflows.

Never use fingerprints as a substitute for tenant authorization or template source review.

### 6.5. Do not log full render contexts

A legitimate context can contain:

~~~json
{
  "customerName": "Sample Person",
  "shippingAddress": "Private Address",
  "paymentReference": "sensitive-value",
  "notificationPreference": "email"
}
~~~

Monitoring typically needs only **contextSchemaId**, bounded key count/size, and error category. Do not dump contexts to diagnose why a helper failed. For targeted debugging, use redacted test fixtures or a separate audited evidence channel.

### 6.6. Structured logging against log injection and cardinality blow-up

Events must never derive keys dynamically from raw template expressions or exception messages.

Poor design:

~~~javascript
// DO NOT DO THIS:
metrics.increment("template_error", {
  expression: rawUserValue
});
~~~

Proper direction:

~~~javascript
metrics.increment("template_evaluation_events_total", {
  engine: "nunjucks",
  operation: "compile",
  outcome: "blocked",
  reason: "untrusted_template_source",
  route: "notifications.preview"
});
~~~

Metric labels should use finite enums/route templates. **Never** put unbounded raw template IDs, `requestId`, user emails, raw paths, SQL, source hashes, or exception messages into Prometheus labels.

### 6.7. Event taxonomy versioning

When evolving schemas:

- Include **schemaVersion**.
- Maintain backward compatibility or migrate detection rules.
- Explicitly define enum additions.
- Never change the meaning of an existing `reasonCode` without versioning.
- Test parser/collector behavior on null or missing fields.
- Distinguish unavailable telemetry from genuine absence of violations.
- Record deployment releases to isolate regressions.

## 7. Instrumenting at the right point: where decisions happen

### 7.1. Why not monitor only HTTP requests?

A request may carry template-like text yet be stored and displayed as plain text—safe from template evaluation. Conversely, a worker may read stored text from the DB and compile it as a template with zero suspicious HTTP requests occurring at that moment.

Place instrumentation at:

- **Source acquisition:** was the template fetched from a registry or raw user data?
- **Authorization/publish:** is the caller permitted to select or author this template?
- **Compile/parse:** which API actually receives template source?
- **Render:** which compiled template ID renders, with which context class?
- **Helper/loader boundaries:** which includes/imports and capabilities are allowed?
- **Resource budgets:** execution time/CPU, output bytes, depth limits.
- **Output sinks:** do HTML/email/PDF/JSON sinks enforce policy escaping/sanitization?
- **Async handoffs:** do queue jobs preserve template provenance and tenant scope?

### 7.2. Ideal instrumentation point

A **central template service/adapter** is where you can:

1. Accept a template reference by ID/version.
2. Authorize principal, tenant, and operation.
3. Resolve source from the registry.
4. Verify origin and version/digest.
5. Select engine, sandbox, and helper allowlist.
6. Compile or retrieve a trusted cached compiled template.
7. Render with a typed/bounded context.
8. Emit bounded metrics and high-signal events.
9. Encode/sanitize when handing output to required sinks.
10. Return data or appropriate internal error classifications.

This is far more reliable than **regexes in web middleware**, because the adapter knows whether template evaluation actually occurred.

### 7.3. Code paths that can bypass the adapter

- Legacy direct calls from controllers.
- Internal cron scripts invoking the engine directly.
- CMS preview implementations.
- Email services rendered by vendor SDKs.
- Workers running stale code versions.
- Report-builder plug-ins.
- File/DB imports.
- Dynamic includes/loaders.
- Code paths invoking raw render-from-string methods.
- Implicit framework rendering on HTML error pages.

Part of monitoring is **counting bypass paths** and refactoring all template-evaluation entry points behind one controlled abstraction.

### 7.4. Instrumenting compile and render without double counting

One render can reuse a cached compiled template. Logging every render as a “compile attempt” creates alert noise. Use distinct **operations**:

~~~text
template.resolve
template.compile
template.render
template.include
template.helper
template.publish
template.preview
~~~

Depending on the engine, not every callback exposes an official hook API. Instrument points that are reliably observable; never claim full visibility without measuring coverage.

## 8. TypeScript pattern: policy gate and telemetry around a template adapter

This is an **architectural illustration**, independent of any specific template engine. It intentionally **does not implement parsing/compiling raw caller-supplied source**.

~~~typescript
type SourceClass =
  | "bundled"
  | "approved_registry"
  | "reviewed_tenant_template"
  | "user_supplied";

type Reason =
  | "allowed"
  | "untrusted_template_source"
  | "tenant_scope_denied"
  | "template_revoked"
  | "render_failed";

interface AuthorizedContext {
  principalRef: string;  // from authenticated authorization layer
  tenantRef: string;     // verified membership
  requestId: string;     // server-generated
}

interface TemplateRecord {
  id: string;
  version: number;
  tenantRef: string | null;
  sourceClass: SourceClass;
  active: boolean;
  engine: "nunjucks";   // illustrative only
  source: string;        // NEVER log into events/logs
}

interface TemplateEvent {
  eventType: string;
  operation: "render";
  outcome: "blocked" | "failed";
  reasonCode: Reason;
  templateId: string;
  templateVersion: number;
  sourceClass: SourceClass;
  engine: string;
  requestId: string;
  tenantRef: string;
}

interface Dependencies {
  getTrustedTemplate(
    id: string, version: number
  ): Promise<TemplateRecord | null>;

  renderTrusted(
    template: TemplateRecord,
    values: Record<string, unknown>
  ): Promise<string>;

  // These functions must be no-throw/bounded.
  // If telemetry is down, deny decisions must remain unchanged.
  tryEmitEvent(event: TemplateEvent): void;
  tryMetric(
    metric: string, labels: Record<string, string>
  ): void;
}

class TemplatePolicyError extends Error {
  constructor(readonly publicCode: string) {
    super(publicCode);
  }
}

async function renderByAuthorizedTemplateRef(
  deps: Dependencies,
  actor: AuthorizedContext,
  templateId: string,
  version: number,
  values: Record<string, unknown>
): Promise<string> {
  // Template ID/version is a reference, not authorization.
  const record = await deps.getTrustedTemplate(
    templateId, version
  );

  const reason: Reason =
    !record || !record.active
      ? "template_revoked"
      : record.sourceClass === "user_supplied"
        ? "untrusted_template_source"
        : record.tenantRef !== null &&
          record.tenantRef !== actor.tenantRef
          ? "tenant_scope_denied"
          : "allowed";

  const eventBase = {
    operation: "render" as const,
    templateId: record?.id ?? "unresolved",
    templateVersion: record?.version ?? 0,
    sourceClass:
      record?.sourceClass ?? "user_supplied" as SourceClass,
    engine: record?.engine ?? "unknown",
    requestId: actor.requestId,
    tenantRef: actor.tenantRef
  };

  if (reason !== "allowed") {
    deps.tryEmitEvent({
      ...eventBase,
      eventType: "template.render.denied",
      outcome: "blocked",
      reasonCode: reason
    });

    throw new TemplatePolicyError("template_not_available");
  }

  // reason == allowed => record exists and is active.
  const approved = record!;

  try {
    const output = await deps.renderTrusted(
      approved, values
    );

    // Normal renders increment metrics only; do not fire alerts per request.
    deps.tryMetric("template_render_total", {
      engine: approved.engine,
      outcome: "allowed"
    });
    return output;
  } catch {
    deps.tryEmitEvent({
      ...eventBase,
      eventType: "template.render.failed",
      outcome: "failed",
      reasonCode: "render_failed"
    });

    // Public mapper translates code to appropriate 5xx/4xx;
    // never return raw error.message or stack to callers.
    throw new TemplatePolicyError("render_unavailable");
  }
}
~~~

### 8.1. Why does the example not accept raw template source over HTTP?

The API accepts a caller-chosen **templateId + version**, which the registry and authz verify. Passing raw strings into a compile/render engine belongs to a distinct use case: **an authorized editor** with dedicated sandboxing and schemas. Never expose raw source on normal endpoints merely because the engine has a render-from-string API.

### 8.2. `SourceClass` is provenance, not a self-declaration

`sourceClass` in the record must come from a trusted registry or deployment workflow. If a user posts JSON with `sourceClass: "bundled"`, the server must never trust that field as approval.

`reviewed_tenant_template` is also insufficient without author/publish permissions, tenant ownership, immutable versioning, sandboxing, and revocation. The code above illustrates only *part* of the policy.

### 8.3. Monitoring and authorization are two distinct layers

`tryEmitEvent` records denials, yet security comes from **not calling `renderTrusted` when policy fails**. If telemetry goes down, the service must still deny. Never equate “alert logged” with proof evaluation was prevented.

### 8.4. Limitations of the example

- Does not yet enforce per-action principal permissions beyond tenant scope.
- Does not yet enforce helper/include/capability allowlists.
- Does not yet bound render time, recursion, output bytes, or context depth.
- Does not yet verify record source integrity from the registry.
- Does not yet guard HTML/URL/JS output sinks.
- Lacks error classification across syntax, sandbox, or timeout.
- Lacks compile/cache/worker orchestration.
- Lacks multi-engine policies.
- Does not implement an **actual sandbox** via type unions alone.
- TypeScript **non-null assertions** are not a runtime security mechanism.

Production requires adding these layers and testing against the real engine.

### 8.5. What if telemetry fails?

- **Preventive policy gates** must continue operating when event pipelines fail.
- For deny decisions requiring strict audit trails, consider a local durable bounded queue; never bypass authorization to ensure event logging succeeds.
- Metrics for routine renders can be sampled/dropped under pipeline congestion.
- Fire a separate alert when sensors go unexpectedly silent.
- Never auto-retry renders that already had side effects simply because logging failed.
- Never dump raw data to uncontrolled fallback stdout.

## 9. Python/Jinja2: instrumenting at render without logging context

Jinja2 is widely used for HTML/email/text templates. Wrappers can time rendering and catch known error types. However, **standard Jinja2 is not a complete sandbox on its own**, and user-controlled template sources require dedicated sandboxing/capability policies.

### 9.1. Registry-only Jinja2 renderer example

~~~python
import logging
import time
from dataclasses import dataclass
from jinja2 import Environment, DictLoader, StrictUndefined
from jinja2.exceptions import (
    TemplateError,
    TemplateNotFound,
)

logger = logging.getLogger("template.monitor")

# Example registry: source owned by server/deployment.
TRUSTED_TEMPLATES = {
    "order_receipt_v1": (
        "Hello {{ customer_name }}. "
        "Order {{ order_number }} has been received."
    )
}

env = Environment(
    loader=DictLoader(TRUSTED_TEMPLATES),
    autoescape=True,
    undefined=StrictUndefined,
)

@dataclass(frozen=True)
class RenderContext:
    template_id: str
    request_id: str
    tenant_ref: str

def render_approved_template(
    meta: RenderContext,
    values: dict,
) -> str:
    # Template name is an immutable registry ref, not a path.
    if meta.template_id not in TRUSTED_TEMPLATES:
        logger.warning(
            "template.render.denied requestId=%s reason=%s",
            meta.request_id,
            "unknown_template_id",
        )
        raise ValueError("Template not available")

    started_ns = time.monotonic_ns()

    try:
        template = env.get_template(meta.template_id)
        result = template.render(**values)

        duration_ms = (
            time.monotonic_ns() - started_ns
        ) / 1_000_000

        logger.info(
            "template.render.completed requestId=%s templateId=%s durationMs=%.2f",
            meta.request_id,
            meta.template_id,
            duration_ms,
        )
        return result

    except (TemplateError, TemplateNotFound):
        # Never log raw template source, context, or traceback
        # in structured detection events.
        logger.warning(
            "template.render.failed requestId=%s templateId=%s reason=%s",
            meta.request_id,
            meta.template_id,
            "engine_error",
        )
        raise RuntimeError("Template unavailable") from None
~~~

### 9.2. What does this pattern guarantee?

- Calls `get_template` only with IDs in a fixed registry.
- Never passes user text into `from_string` as template source.
- Never logs raw context values.
- Emits distinct events for unknown IDs and render failures.
- Measures duration with a **monotonic clock**.

### 9.3. What does this pattern *not* guarantee?

- `autoescape=True` is HTML output escaping, not a template sandbox against arbitrary expression evaluation.
- The code does not verify per-user/tenant authorization: `RenderContext.tenant_ref` is example metadata that must be supplied and verified by an authz layer.
- `StrictUndefined` errors on missing variables; it does not block all SSTI.
- `DictLoader` is safe only with a protected registry; if the dict source becomes user-controlled, the trust assumption breaks.
- Catching `TemplateError` does not catch all runtime exceptions; generic failures still need a central error boundary.
- The text logger example requires a structured-field adapter, privacy controls, and retention in production.
- HTML output placed into JS/attribute/URL/rich-HTML sinks still needs context-appropriate policies.
- True tenant-authored templates require stronger sandboxing, isolation, and approval workflows.

### 9.4. Why not immediately tie syntax errors to an attacker?

If a new deploy renames `order_number` to `order_id` while an old template remains un-updated, `StrictUndefined` triggers render failures. That is a release compatibility bug, not SSTI. Correlate by release/templateVersion/contextSchemaId and provenance before escalating severity.

### 9.5. Application-side protection beyond the Jinja engine

A trusted template can render accurately while caller A chooses tenant B's template. Therefore, enforce:

- Tenant authorization when resolving template references.
- Data scoping on context values.
- Checks that the template is active/unrevoked.
- Output encoding matching HTML/email sinks.
- Keeping DB clients, filesystem access, or secrets out of template contexts.
- Workload budgets and logging free of sensitive contents.

## 10. Common engines and monitoring hook points

There is no universal callback/exception taxonomy across template engines. Effective instrumentation rests on app-owned adapters and official engine/framework hooks.

| Engine / family | Points to inspect | Notes |
|---|---|---|
| **Jinja2 / Flask** | Environment loader, `get_template`, `render`, undefined/sandbox failures | Autoescape is not a sandbox; Flask context globals need review |
| **Nunjucks / Node** | Environment, load/compile/render paths, custom filters/globals | Do not assume custom globals are safe for user-authored templates |
| **Handlebars / Node** | Precompiled templates, helper registry, partials, runtime render | Helper allowlists and prototype access policies vary by version |
| **Twig / PHP** | Loader, sandbox extension/policy, filters/functions | Track sandbox policy violations and cache changes |
| **Thymeleaf / Java** | Template resolver, expression evaluation, context objects | Never treat HTML escaping as an expression sandbox |
| **FreeMarker / Java** | Configuration, template loader, object wrapper, method exposure | Java object access requires very strict configuration |
| **Velocity / Java** | Engine configuration, context, directives, class/introspection | Separate trusted templates from data; restrict context privileges |
| **Liquid / Ruby and peers** | Tag/filter registry, parsing, drop objects, quotas | “Limited grammar” does not eliminate cost/authorization issues |
| **Django Templates** | Template loaders, filters/tags, render methods | Separate template source and request data |
| **Mustache-like engines** | Logic-limited syntax, custom callbacks/partials | Restricted expressions do not replace helper/loader permissions |
| **React server render + CMS** | Server components, raw HTML injection points, template/editor paths | Do not equate JSX expressions with arbitrary template sources |
| **AI/LLM prompt templates** | Prompt source ownership, variable interpolation, tool access | Prompt injection has a different threat model; do not treat prompt text as an OS template |

### 10.1. Never report “sandbox violation” if the engine cannot emit that signal

An engine without reliable sandbox hooks may only emit `render.failed`, adapter `policy.denied`, or resource-budget metrics. Never assume every engine exception is a sandbox violation.

### 10.2. Precompiled templates

If the build pipeline precompiles templates:

- CI/build signs/approves artifacts;
- Runtime renders only trusted compiled artifacts;
- Alert if runtime attempts to compile raw source outside the allowlist;
- Alert if artifact version/digest mismatches the registry;
- During rollouts, allow deploy/bootstrap compilation under a dedicated policy;
- Avoid false alerts on expected cold-start engine cache compilation.

### 10.3. User-editable templates require a different policy

A SaaS may legitimately provide an “email template editor”. Here, compiling tenant-admin text **is a feature**. Safeguards needed:

- Authorize editors vs renderers.
- Use a dedicated engine configuration/sandbox.
- Provide only a restricted data schema.
- Allowlist filters/helpers.
- Never expose runtime objects, filesystem/network/DB connections.
- Compile previews in isolated workers if risk is high.
- Cap execution time, memory, output size, and include depth.
- Versioned publish/approval workflows.
- Cross-tenant data access tests.
- Detect denied helper/include attempts instead of flagging every compile as an attack.

### 10.4. Sandboxing as part of defense in depth

Library sandboxes can suffer escape bugs or lack OS/network boundaries. For untrusted template authors, consider:

- Process/container isolation matching the threat model;
- Minimal runtime credentials;
- No outbound network beyond explicit needs;
- Read-only filesystems and resource quotas;
- Restricted data contexts;
- Library patching/updates;
- Auditing helper/capability changes;
- Isolation across tenants and workers;
- Kill switches/safe fallbacks.

Never rely solely on regexes “banning curly braces” or source scanning to declare a sandbox safe.

## 11. Detection rules: from raw events to valuable alerts

### 11.1. Rule one: untrusted source reaches compile boundary

If an endpoint is **not permitted** to compile user-supplied templates, a `template.compile.denied / untrusted_template_source` event carries far higher confidence than delimiters in a request body.

Baseline rule:

~~~text
WHEN
  eventType == "template.compile.denied"
  AND reasonCode == "untrusted_template_source"
  AND routeId IN non_template_editor_routes
THEN
  create security finding
  severity = medium/high by route sensitivity
  group by service + route + principal/tenant scope
  attach eventId + requestId
~~~

**Distinguish “blocked attempt” from “successful render”.** This rule catches an improper path reaching the policy gate; it does not prove the engine executed untrusted source.

### 11.2. Rule two: sandbox/helper/loader violation

When an authorized template editor and sandbox emit:

~~~text
template.helper.denied
template.include.denied
template.sandbox.violation
~~~

check:

- Could the denied capability touch sensitive data or objects?
- Is the template's `SourceClass` tenant-authored or bundled?
- Was the template ID/version already published/approved?
- Is this a preview or production render?
- Does the actor hold edit/publish rights?
- Are there repeated failures, policy changes, or related output artifacts?
- Is the sensor configured to emit trustworthy events?

A `sandbox.violation` from a genuinely controlled engine is usually a strong signal, yet still needs verification because sandbox implementations, configs, and hook semantics vary.

### 11.3. Rule three: source integrity drift

If a production compiled template's digest/version mismatches the registry:

~~~text
registeredVersion = v12
registeredDigest  = digest-reviewed
runtimeDigest     != registeredDigest
~~~

this could be an out-of-sync rollout, stale/corrupt cache, altered build artifact, out-of-workflow registry mutation, or a render path bypassing the registry.

Alert on **integrity mismatch** rather than immediately concluding an attacker injected a template. Use release metadata and deployment timelines to classify.

### 11.4. Rule four: burst template failures

A wave of syntax errors can come from scanning or a newly deployed bug.

Suggested correlation:

~~~text
template.compile.failed rate spikes
AND
sourceClass == "user_supplied" OR
route disallows dynamic templates
AND
affected principal/tenant count shifts noticeably
AND
does not align with a known migration/deploy release
~~~

Avoid a universal “10 errors/minute” threshold across systems. A template editor preview naturally generates many valid syntax errors; a public comment endpoint should never compile **any** user text.

### 11.5. Rule five: resource budget violations

Template loops, includes, or massive outputs can spike CPU/heap/output size. A good alert includes:

- Actual render duration/CPU/output bytes.
- Configured budget and policy version.
- Template trust tier.
- Engine/worker pool.
- Request/tenant context.
- Concurrency and queue lag.
- Correlation with sandbox-denied/helper events.

Exceeding a budget **does not prove injection**. It could be a large email template, unusual legitimate data, or a regression. Still, it raises severity if paired with a source-trust violation.

### 11.6. Rule six: unexpected template evaluation on new paths

An endpoint that previously stored plain text starts calling compile/render after a release. Alert when:

- Compile operations appear on routes absent from the allowlist.
- An uninventoried template engine appears.
- A template renderer builds from dynamic strings instead of the registry.
- New workers/crons lack policy instrumentation.
- New error pages/notifications use unsafe render paths.

Link events to release versions and code owners to distinguish reviewed changes from unintended drift.

### 11.7. Blocked vs executed states

The same untrusted source can lead to distinct states:

~~~text
Input data received
  -> no compilation attempted
  -> compile requested, policy denied
  -> compile passed, engine parsed
  -> render started
  -> render completed
  -> output consumed by sink
~~~

Never escalate a **blocked attempt** to **confirmed exploitation**. Proving real impact requires evidence the engine ran and touched capabilities/outputs/side effects, while adhering strictly to **not logging sensitive raw data**.

## 12. Metric and alert rule design

### 12.1. Metric taxonomy

A Prometheus setup can use illustrative names:

| Metric | Type | Low-cardinality labels |
|---|---|---|
| **template_evaluation_events_total** | Counter | service, route, engine, operation, outcome, reason |
| **template_render_duration_seconds** | Histogram | service, engine, trust_tier |
| **template_output_bytes** | Histogram | service, sink, engine |
| **template_policy_denials_total** | Counter | service, route, reason |
| **template_sandbox_violations_total** | Counter | service, engine, capability_class |
| **template_source_integrity_mismatch_total** | Counter | service, engine, release |
| **template_worker_timeouts_total** | Counter | service, pool |
| **template_telemetry_dropped_total** | Counter | service, reason |
| **template_render_inflight** | Gauge | service, worker_pool |
| **template_registry_resolution_failures_total** | Counter | service, reason |

Names are suggestions; follow organizational metric naming and unit conventions.

**Never put arbitrary tenant IDs, user IDs, or template IDs into every time series**: millions of tenants/templates explode cardinality, inflating cost or causing outages. Look up specifics by `requestId` in an access-controlled event store.

### 12.2. PromQL: alerting on high-confidence policy denials

Example assuming `template_policy_denials_total` with labels `service, route, reason` is genuinely instrumented:

~~~yaml
groups:
  - name: template-security
    rules:
      - alert: TemplateUntrustedCompilationDenied
        expr: |
          sum by (service, route) (
            increase(
              template_policy_denials_total{
                reason="untrusted_template_source"
              }[5m]
            )
          ) > 0
        for: 0m
        labels:
          severity: warning
          security_signal: template_source_policy
        annotations:
          summary: "Untrusted template source was denied"
          description: "Review template source provenance and request correlation in restricted telemetry."
~~~

Label values in the rule are fixed strings, never copying raw input. If an endpoint has many legitimate previews, filter by route/operation/trust tier or use a dedicated rule.

### 12.3. PromQL: burst compile syntax failures

Example assuming `template_evaluation_events_total` has `operation, outcome, reason`:

~~~yaml
- alert: TemplateCompileSyntaxFailureBurst
  expr: |
    sum by (service, route) (
      increase(
        template_evaluation_events_total{
          operation="compile",
          outcome="failed",
          reason="syntax_error"
        }[10m]
      )
    ) > 25
  for: 5m
  labels:
    severity: info
  annotations:
    summary: "Template compile syntax failures increased"
~~~

This is an **illustrative volume threshold**, not a universal safe cap. The value **25**, **10m** window, and **for: 5m** require tuning against your baseline, traffic, and SLOs. If syntax failures use a different reason code, match the actual taxonomy.

### 12.4. PromQL: adding ratios to curb false alerts on high traffic

Raw counts alone can be too noisy on high-preview services. Illustrative formula:

~~~promql
sum by (service, route) (
  rate(template_evaluation_events_total{
    operation="compile",outcome="failed",reason="syntax_error"
  }[10m])
)
/
clamp_min(
  sum by (service, route) (
    rate(template_evaluation_events_total{
      operation="compile"
    }[10m])
  ),
  0.001
)
> 0.2
~~~

Never use ratios alone on tiny sample sizes: 1 failure / 1 compile equals 100%. Pair with an **absolute count floor** and request volume/baselines. Test PromQL with sample data to avoid vector-matching or histogram errors causing false alerts.

### 12.5. When should a “silent sensor” alert fire?

If a continuous workload loses `template_render_total` completely post-deploy, instrumentation likely broke. Conversely, a weekly cron job staying quiet for thirty minutes is normal.

Approach:

- Compare against that workload's traffic/job baseline.
- Monitor pipeline/collector heartbeats.
- Track dropped event counts and queue lag.
- Record releases/feature flags.
- Separate legitimate idleness from visibility gaps.

**Never alert purely on `absent()` for a metric that legitimately emits zero events when idle.**

### 12.6. Separate security alerts from operational alerts

Rules for **template render failures** normally belong to SRE/reliability. Rules for **untrusted source denied** or **capability violations** belong to security. One incident can fire both; deduplicate/correlate so one root cause does not open twenty tickets.

### 12.7. Thresholds by route/trust tier

| Route/trust tier | Baseline | Suggested alert condition |
|---|---|---|
| Public comment form without template feature | Zero compiles | Any compile denial warrants investigation |
| Tenant email editor preview | Frequent compile/syntax failures | Unusual burst + policy/capability evidence |
| Production email render | Steady renders, rare request-time compiles | Unexpected compile or integrity drift |
| PDF export worker | Known render duration distribution | Budget hits + queue load or policy anomalies |
| Deployment/migration | Compile rates may rise in window | Release-aware baseline; never mute security-deny |
| Dev/test sandbox | Security scanners and syntax probes expected | Route/env-specific thresholds; never apply directly to prod |

### 12.8. Alerts require owners and runbooks

Alerts lacking **owning teams, urgency levels, linked dashboards, `eventId`/`requestId` lookup steps, and containment guidance** quickly become noise. Messages should contain **enough fixed metadata** for responders to know where to look immediately, without embedding user template sources or secrets.

## 13. Safe correlation and enrichment

### 13.1. One request can emit multiple events

A template preview request might emit:

~~~text
template.source.resolve
template.compile.denied
http.request.rejected
rate_limit.signal
~~~

These events belong to a single policy decision. Detection should correlate via `requestId/traceId` and event IDs instead of raising four separate alerts.

### 13.2. Cross-source correlation

Sources may include:

- Template adapter.
- AuthN/AuthZ services.
- WAF/edge logs.
- API gateway.
- Job queues/workers.
- Registry/publish audits.
- Deployment/release systems.
- Sandbox/OS resource monitors.
- Output storage access logs.
- Central tracing.

Correlation must rely on **stable source labels and trusted identifiers**, never raw attacker-controlled text as the primary join key.

### 13.3. Constraining correlation fields

A client-supplied request ID header is not inherently trustworthy. Systems may accept distributed trace contexts per policy, provided they:

- Normalize charset/length.
- Prevent internal collisions or impersonation if impactful.
- Never let clients dictate `tenantRef`/`principalRef`.
- Use trusted ingress IDs for auditing.
- Never log user-provided trace values as dynamic field names.
- Provide fallbacks when trace context is absent.

### 13.4. Combining with change events

A `helper.denied` immediately following a sandbox policy change may be a regression. A `source.changed` without an approved publish/deploy event is far more alarming.

Use deployment annotations to identify **when new versions started**, **how the template registry changed**, **who approved it**, and **which policy is active**.

### 13.5. Privacy-compliant session/principal correlation

An actor might probe many template IDs sequentially. Principal/tenant correlation surfaces abuse patterns, yet identity/tenant labels belong in access-controlled event stores rather than high-cardinality metric labels. Enforce retention, role access, and legal/compliance policies.

### 13.6. One alert per incident, not per request

Suggested grouping:

~~~text
service + route + engine + reason + trust tier
  within a time window
  -> count distinct requests
  -> affected tenant/principal count (internal)
  -> firstSeen/lastSeen
  -> representative eventIds
~~~

Do not lump tenants with vastly different data sensitivities into an opaque ticket, yet avoid flooding on-call with thousands of identical notifications.

## 14. Dashboards and signal-to-noise

### 14.1. Dashboard overview

A useful dashboard answers:

1. Where is template evaluation happening?
2. How many evaluations were allowed, denied, or failed?
3. Which engine/template releases are active?
4. Which dynamic source paths are legitimately permitted?
5. What is the rate of resource budget violations?
6. Is there registry/policy drift or source integrity mismatch?
7. What are sensor coverage and event-drop rates?
8. Are alerts being triaged on time?
9. Is there unauthorized tenant exposure or data egress?
10. After fixes, were security invariants re-tested?

### 14.2. Task-oriented dashboard panels

| Panel | Data | Purpose |
|---|---|---|
| Evaluation total | Count/rate by engine/route | Traffic baseline |
| Policy denials | Count/rate by reason | Spot unexpected paths |
| Sandbox violations | Count by capability class | Investigate high-confidence cases |
| Compile vs render | Counters by operation | Separate legitimate renders from dynamic compilation |
| Syntax failures | Ratio, count, route | Separate release bugs from probing |
| Render latency | p50/p95/p99 histograms | Detect resource pressure |
| Output bytes | Histograms by sink | Spot excessive output |
| Source integrity changes | Registry audit + digest mismatch | Catch unauthorized changes |
| Policy/engine version | Release metadata | Identify drift |
| Alert noise | Incidents per route, suppressed | Tuning |
| Telemetry health | Drops/lag/coverage | Detect blind spots |
| Response actions | Blocks, quarantines, rollbacks | Verify containment |

### 14.3. Dashboards must enforce access controls

A “Security” dashboard can display event metadata across multiple tenants. Never share internal links exposing tenant references, trace IDs, or engine configs with customers lacking authorization. Apply retention and export controls to dashboards as well as raw logs.

### 14.4. Ratio traps

Two failures out of 10 renders is 20%—high percentage, tiny sample. 1,000 failures out of 10 million renders is a tiny percentage yet substantial volume. Evaluate all of:

- Absolute count.
- Denominator/traffic.
- Policy reason severity.
- Trust/source provenance.
- Affected tenants.
- Resource impact.
- Time window and baseline.

### 14.5. Never display raw expressions in charts

A “Top failing template expressions” panel showing raw user expressions risks PII leaks, log injection, and high cardinality. Use `reasonCode`, bounded registry `templateId`, `engine`, `sourceClass`, and `routeId`. To inspect source when needed, open an access-controlled evidence tool.

## 15. False positives, false negatives, and detection gaps

### 15.1. Common false-positive scenarios

- Users writing documentation about template syntax inside a CMS.
- Legitimate template editor previews generating frequent syntax errors.
- Authorized security scanners sending benign test probes.
- New deploys renaming context variables and breaking trusted templates.
- Cold-start engines recompiling trusted sources.
- Cache invalidation causing temporary compile spikes.
- Templates holding escaped delimiters that are never evaluated as source.
- Translator/localization files containing placeholder syntax.
- Engine sandboxes logging warnings unrelated to capability abuse.
- Workers missing data contexts during upstream latency spikes.

**Never disable all rules after one false positive.** Add provenance, role, release, and trusted-path context to sharpen signals.

### 15.2. Common false-negative scenarios

- Monitoring HTTP only while ignoring worker/stored-data paths.
- Scanning request bodies for delimiters without instrumenting render-from-string.
- Missing template engines invoked inside third-party dependencies.
- Legacy routes bypassing the central adapter.
- Security events dropped during collector congestion.
- Source persisted days earlier and compiled today.
- Privileged helpers invoked validly but scoped to wrong tenant data.
- Registry modified without authorization alongside uncontrolled baseline hash updates.
- Output artifacts containing out-of-scope data without triggering engine errors.
- Admin/support diagnostic paths bypassing normal policy.

### 15.3. Risks template events alone cannot detect

- SQL injection occurring after template rendering.
- Stored XSS when HTML output is unencoded/unsanitized.
- Cross-tenant leaks from misbuilt data contexts.
- Prompt injection inside retrieved text without tool privileges.
- Credential exposure via application logs.
- Path traversal inside asset loaders.
- Race/replay jobs bypassing authorization.
- Supply-chain compromise of the engine or plugins.

Combine separate controls and detections; **template evaluation alerts do not detect every injection family**.

### 15.4. Measuring detection coverage

Practical questions:

- How many template entry points are listed in the inventory?
- How many pass through a policy-enforcing adapter?
- Is there coverage for source resolve, compile, render, helper/include, and sink?
- Do tests prove deny events emit across real paths?
- Is there monitoring for silent event pipeline outages?
- Are event schemas and versions validated?
- Are alert rules and runbooks owned?

Never claim “100% coverage” from instrumenting one helper while frameworks and direct API calls remain unwrapped.

## 16. Alert severity, triage, and incident response

Alerts are valuable only if on-call staff know how to verify and mitigate risk without exposing template sources or causing outages.

### 16.1. Four investigation tiers

| Tier | Illustrative scenario | Initial action |
|---|---|---|
| **Informational** | Single syntax error in tenant preview | Record metric, support docs |
| **Warning** | Burst of compile failures on editor endpoint | Inspect source, release, traffic |
| **High** | Untrusted source hits compile gate on route disallowing templates | Check bypass paths, policy, actor, scope |
| **Critical** | Evidence engine executed unauthorized privileged capabilities or leaked secrets | Trigger incident response, urgent containment |

Severity names vary across organizations; align them with business impact and incident policies.

### 16.2. Initial triage runbook

1. **Validate signal:** Which sensor emitted it? Are schema/version valid? Any rule bug?
2. **Establish scope:** Service, route, engine, template trust tier, affected tenants, release, and time window.
3. **Determine prevention status:** Was compile/render blocked or executed? Any outputs/side effects?
4. **Check authorization:** Who has edit/publish/render rights? Does the template belong to the active tenant?
5. **Inspect safe metadata:** Request IDs, event IDs, reason codes, versions/digests, duration; never paste raw source into chat.
6. **Look for correlated evidence:** Source registry changes, sandbox violations, error spikes, worker outputs.
7. **Contain if needed:** Disable vulnerable paths, revoke template versions, block dynamic compilation, isolate workers, or roll back releases.
8. **Preserve evidence:** Use a secure incident store with RBAC/retention; never dump secrets into public issues.
9. **Fix root cause:** Enforce trusted template source boundaries, helper restrictions, output encoding, and authorization.
10. **Verify:** Positive/negative integration tests, telemetry coverage, alert firing, and output/side-effect checks.
11. **Recover:** Monitored rollout, revocation handling, cache invalidation.
12. **Review:** Document root cause, affected assets, post-incident improvements, and alert tuning.

### 16.3. Containment must not depend on alert transport

When template policy decides to deny, **the deny must happen synchronously at the boundary**. Never wait for the SIEM to receive an event before stopping evaluation. Public responses can return `template_not_available` with a `requestId`, revealing nothing about sandbox capabilities or engine internals.

### 16.4. When to disable a feature

If evidence shows raw untrusted source compiled on an unauthorized endpoint, containment options include:

- Feature flag disabling the preview/render endpoint.
- Revoking the template version.
- Switching to precompiled trusted templates.
- Restricting worker network/filesystem privileges.
- Rotating potentially exposed credentials per IR policy.
- Pausing exports/publishing if sensitive data is at risk.

Decisions must weigh business continuity and change authority. Never build a **kill switch** attackers can trigger via thousands of harmless syntax failures.

### 16.5. What should customers be told?

In a confirmed incident, customer communications follow incident/privacy/legal processes. Never send users full template sources, exception stacks, internal sandbox details, or other tenants' data. Communications must stick to verified facts, never claiming exploitation solely from seeing delimiters.

### 16.6. Benign scanners vs attack-like behavior

Authorized scanners can trigger many policy-denied events. Cross-check test windows, authenticated scanner identities, and allowlisted source IPs **when trustworthy**, without disabling enforcement or telemetry. You may suppress *notifications* for an approved window while continuing to log events.

Never trust a raw self-declared `User-Agent: SecurityScanner` header from callers.

## 17. Testing: do not just verify alerts, prove the boundary holds

### 17.1. Four test categories

| Category | Goal | Evidence |
|---|---|---|
| **Enforcement** | Wrong source/role blocked before engine | Engine mock not invoked |
| **Instrumentation** | Allowed/denied/failed decisions emit proper events | Structured event, reason, requestId |
| **Detection** | Rules ingest events and fire expected alerts | Rule tests with time-series fixtures |
| **Incident response** | Alerts reach right owner with usable runbook | Dry-runs, time-to-triage, containment |

Testing only that a rule matches a fake JSON event does not prove security if code paths can bypass the adapter.

### 17.2. Sample fixture with two tenants and multiple roles

~~~text
Tenant A:
  Viewer A1: may view rendered results, cannot edit templates
  Editor A2: may preview and submit templates for review
  Publisher A3: authorized to publish approved versions

Tenant B:
  Viewer B1: may view only B's data
  Template B-1: created in B's registry

Global service:
  Trusted bundled template T-1
  Restricted worker role, no isolation BYPASS

Unauthorized source:
  Unreviewed plain-text message
~~~

For each case, verify authenticated principal, `tenantRef`, and resource permissions. Having a valid registry template version ID does not let caller A use B's template.

### 17.3. Testing the engine is not invoked on policy denial

Pseudocode pattern:

~~~typescript
const fakeEngine = {
  calls: 0,
  async renderTrusted() {
    this.calls += 1;
    return "should not run";
  }
};

// Build deps with registry record sourceClass = user_supplied
// and unauthorized actor.
//
// Assert:
// - rejected with template_not_available
// - fakeEngine.calls === 0
// - exactly one bounded deny event
// - event reason == untrusted_template_source
// - event has requestId and no raw source/context
~~~

This test matters more than merely asserting the API returned **403**: business/security side effects could occur before the error returns.

### 17.4. Happy-path testing to prevent blind alerts

Use a valid bundled template and small context:

~~~text
Template:  "Hello {{ customer_name }}"
Context:   customer_name = "Mai & Team"
Expected:  render completes in approved context
           normal render metric increments
           no security alert
           output HTML/text uses correct sink encoding
~~~

In HTML sinks, ampersands must be properly output-encoded; in plain text, do not prematurely HTML-encode. Safe rendering depends on context as well as template provenance.

### 17.5. Testing malicious-looking text that is not template source

A user submits plain text:

~~~text
Guide: syntax {{ variable }} in some template engines
~~~

If the app stores and displays it via DOM text APIs, no template compile/render happens on that string. Alerts **must not** confirm SSTI solely because delimiters exist. Input-validation metrics may be recorded where relevant, without concluding exploitation.

### 17.6. Testing stored-text paths

A record saved yesterday can reach a worker today as template source. Test:

~~~text
API accepts text field
  -> DB stores semantic text
  -> queue job reads record
  -> template adapter receives untrusted source
  -> policy denies before compile
  -> event links jobId/requestId/provenance
~~~

Do not test HTTP ingress alone; verify events emit at the actual **evaluation boundary**.

### 17.7. Testing sandbox/helper denies where engine supports them

Using a **dummy template feature** in a test environment, invoke a capability outside the test allowlist. Engine/sandbox must:

- Block out-of-policy evaluation.
- Emit a taxonomy-compliant helper/include/capability event.
- Perform zero file/network/DB side effects.
- Log no raw template/source/context.
- Return no exception stack to clients.
- Prevent bypasses via partial/include paths.

You do not need real command-execution payloads; testing a fake `restrictedHelper` with an invocation counter suffices to prove the deny gate.

### 17.8. Testing telemetry failures

Simulate `tryEmitEvent` or metrics backend failures:

- Policy deny still denies.
- Engine is not invoked.
- Raw telemetry exceptions are not leaked.
- Telemetry drop counters/health checks reflect the gap.
- Renders with side effects are never retried.
- Requests are not blocked beyond defined budgets.

If audit policy mandates durable storage prior to sensitive actions, an outbox/transaction pattern may be needed; document exact semantics.

### 17.9. Testing detection rules on time-series data

A rule like `increase(counter[5m]) > 0` requires adequate sample points to compute rates/increases. Test rules with time-series fixtures:

~~~text
Series A:
  t=0m counter=0
  t=1m counter=1
  t=2m counter=1
Expected:
  alert becomes active inside evaluation window
~~~

With `for: 5m`, test pending→firing transitions. Test counter resets, varying scrape intervals, and missing data against real Prometheus semantics.

**Never claim alerts fire instantaneously** without verifying evaluation intervals, scraping, and Alertmanager delivery.

### 17.10. Testing false-positive suppression/classification

Seed test cases:

- Legitimate editor preview generating 20 syntax errors.
- Normal text containing delimiters.
- Trusted template compilation on cold start.
- New deploy breaking context schema.
- Approved automated scanner.

Expect alerts to classify by `sourceClass/route/role/release` rather than flagging everything high-severity.

### 17.11. Testing data minimization

Inject fake canary markers:

~~~text
CANARY_TEMPLATE_SECRET_DO_NOT_LOG
CANARY_CONTEXT_VALUE_DO_NOT_LOG
CANARY_COOKIE_DO_NOT_LOG
~~~

Pass them through test template sources/contexts in a controlled environment and assert:

- Structured security events contain zero canary strings.
- Prometheus labels contain zero canary strings.
- Alert notifications/tickets contain zero canary strings.
- Public responses contain zero canary strings.
- Internal traces follow policy without accidentally copying raw contexts.
- Sensitive evidence stores enforce RBAC/retention.

### 17.12. End-to-end tests ensuring no unauthorized side effects

A denied preview must never:

- Send a real email.
- Write a PDF/report to object storage.
- Query another tenant's data.
- Call external HTTP endpoints.
- Invoke restricted helpers.
- Generate signed download links.
- Inject secrets into LLM prompts.
- Write raw data to logs.
- Return a success response.

An alert emitting the **right event** after side effects already occurred indicates broken enforcement.

## 18. Real-world scenarios: separating security incidents from operational errors

### 18.1. Ticket viewer containing literal template delimiters

A customer types instructions for a colleague:

~~~text
Example uses placeholder {{ team_name }}.
~~~

The system renders via `textContent`. The WAF flags a delimiter pattern.

**Analysis:** No evidence of engine evaluation. This is harmless documentation. Alerting SSTI on delimiters alone yields high false positives. Monitor the compile/render boundary and avoid blocking normal prose unnecessarily.

### 18.2. Notification service receives raw template in request

An endpoint accepts only template IDs, yet incoming JSON includes a `templateSource` field. The validator rejects the unknown field and the template engine is never called.

**Analysis:** Contract violation. Record bounded validation metrics; no compile attempt occurred. Should application logic ever pass that field into a compile path, the adapter must block it and emit a high-value event. Separating both stages keeps incident severity accurate.

### 18.3. Legitimate SaaS email editor hits syntax errors

Tenant editor A2 enters an incomplete placeholder during preview. Compilation raises a syntax error, though the editor permits a constrained grammar subset.

**Analysis:** Error counts rise without indicating an attack. Check **user role, preview route, allowed source, and helper policy**. Surface operational UX feedback to the editor and track errors for product polish.

### 18.4. Sandbox helper denied

An approved registry template invokes a helper outside the capability allowlist. The sandbox emits `helper.denied`.

**Analysis:** Inspect version/publisher and policy changes. Could be an authoring mistake or unauthorized edit; higher confidence than input patterns, yet insufficient to declare a successful exploit. Security teams must confirm the helper never ran and produced no side effects.

### 18.5. Source digest changes without a publish event

A worker renders a registered template ID/version whose runtime digest differs from the approved digest.

**Analysis:** Indicates drift, unauthorized mutation, or cache corruption. **Integrity mismatch** alerts warrant high priority. Containment means failing closed/revoking the version rather than guessing contents via regex.

### 18.6. Render times climb during an email campaign

A valid email template sent to thousands of recipients spikes render queue lag.

**Analysis:** High render latency can reflect legitimate load. Inspect per-render budgets, volume, engine versions, and authorization; a busy service is not automatically SSTI.

### 18.7. A template editor queries many include paths

A tenant editor permitted partial includes requests a partial name absent from the registry.

**Analysis:** If the loader adapter blocks `include.denied`, that is a direct policy signal. It does not confirm path traversal, yet justifies reviewing loader/path policies, tenant scoping, and related attempts.

### 18.8. PDF export worker bypasses the central adapter

HTTP preview uses the instrumented adapter; the PDF export worker invokes the engine directly on a DB string.

**Analysis:** A dashboard showing “0 violations” gives false comfort due to missing visibility. Inventory and instrument the worker, prevent raw DB strings from acting as source, secure export outputs, and add regression tests.

### 18.9. Approved security scan triggers alerts

An announced security team test window generates numerous deny events.

**Analysis:** Never turn off policy. Suppress notifications scoped to the test window and trusted job identity while keeping event logging and enforcement intact.

### 18.10. Log pipeline clogs during an incident

During a failure burst, collectors drop events. Dashboards stop showing violations while requests keep arriving.

**Analysis:** Telemetry health alerts must flag the blind spot. Never conclude “no attack”. Policy gates must keep blocking, and incident reviews must record evidence gaps.

### 18.11. Engine upgrade alters exception taxonomy

A library upgrade renames exceptions or error messages.

**Analysis:** Rules matching raw messages break silently. Use adapters mapping typed internal reason codes and test event schemas across upgrades rather than relying on error wording.

### 18.12. Multi-tenant preview and cross-tenant leak

Editor A is authorized for template A, yet the context holds tenant B's data due to a missing query filter.

**Analysis:** Template evaluation passes grammar and sandbox checks with zero alerts. This is an authorization/data isolation failure requiring telemetry and tests at the data-context boundary, not just template events. Template engines do not infer tenant ownership for every field.

## 19. Relationship to other injection defense layers

### 19.1. Validation and input schemas

Input schemas must declare whether a field is plain text or a template reference. If an endpoint accepts only `templateId`, reject extra `templateSource`. When offering an editor, enforce roles, sizes, grammars, publish workflows, and block unsafe capabilities.

Never treat delimiter-matching regexes as general **schema validators**, since valid prose may contain template-like syntax.

### 19.2. SQL/NoSQL parameterization

Templates may produce SQL-like text, yet must never serve as query construction mechanisms from untrusted input. Queries require typed data binding/allowlists. Template evaluation alerts cover source/render policies and do not replace parameterized SQL/NoSQL.

### 19.3. OS command and path injection

Helpers or template loaders with filesystem/process privileges expand blast radius. Restrict capabilities at sandbox/OS boundaries rather than merely alerting on helper calls. Path loaders must use allowlisted registry IDs and confinement, never raw caller-supplied include paths.

### 19.4. HTML/XSS and output encoding

A trusted server-side template can still cause XSS if it renders user data raw into HTML source. Use framework autoescaping, HTML attribute/URL/JS context encoding, and rich-HTML sanitizers. **An allowed render event never proves output is XSS-safe**.

### 19.5. LDAP/XPath/expression injection

When template outputs feed LDAP/XPath filters or another expression evaluator, each engine enforces distinct grammars and privileges. Never pass raw template-produced expressions into secondary interpreters. Attach shared parent trace/event IDs while enforcing controls at each boundary.

### 19.6. Prompt injection and AI template workflows

A “prompt template” differs from a server-side template engine in execution model: it formats instructional text for an LLM; prompt injection centers on **instruction trust/authority**, not necessarily template AST execution.

Monitoring can track prompt template provenance and tool-call authorization; never label every unusual LLM output “SSTI”. Distinguish:

~~~text
Template source integrity
  -> prompt value interpolation
  -> retrieval of untrusted text
  -> model/tool decision boundary
  -> protected tool execution
~~~

If AI agents generate reports from templates, both **template evaluation policies** and **prompt/tool injection defenses** are essential.

### 19.7. Error handling

When engines throw syntax/sandbox exceptions, public responses must exclude stacks, raw expressions, contexts, and internal helper names. Structured events use reason codes, request IDs, and template provenance; diagnostic details stay in redacted internal logs.

### 19.8. Least privilege and tenant isolation

- The rendering role must not be a database superuser.
- Template contexts hold only data for the authorized resource.
- User-authored templates must not call external APIs arbitrarily.
- Tenant A cannot include/preview tenant B's templates.
- Registry storage/key management enforces separate write permissions.
- Jobs and exports preserve trusted tenant contexts.
- Output artifacts/signed URLs enforce authorization.

Effective alerting distinguishes **template security policies** from **data authorization** so harmful outcomes aren't missed when templates remain syntactically valid.

## 20. Matrix of 100 test cases for Template evaluation alerts

The matrix below uses **TEA-01..TEA-100** as test IDs. Outcomes reflect the documented contract: endpoints render only from the trusted registry unless an **authorized editor and appropriate sandbox** exist. For stacks lacking specific hooks, substitute equivalent mechanisms rather than assuming identical APIs.

| ID | Layer | Scenario | Expected outcome |
|---|---|---|---|
| TEA-01 | Baseline | Bundled template rendered normally | Allowed metric, no security alert |
| TEA-02 | Baseline | 1,000 valid renders | No alert storm, bounded metrics |
| TEA-03 | Baseline | Trusted template compiled at deploy | Matches route/operation policy |
| TEA-04 | Baseline | Compiled template served from cache | Renders not miscounted as compiles |
| TEA-05 | Baseline | Data holds literal delimiters | No SSTI alert without evaluation |
| TEA-06 | Baseline | User submits curly-brace text | Insufficient evidence to claim attack |
| TEA-07 | Baseline | HTML template output escaped | Render allowed and sink safe |
| TEA-08 | Baseline | Plain-text template output | Not erroneously HTML pre-encoded |
| TEA-09 | Baseline | Transactional email template v1 | Correct registry ID/version |
| TEA-10 | Baseline | Background job render within policy | Trusted tenant scope, metrics |
| TEA-11 | Source | Raw request body passed as template source | Policy denies prior to compile |
| TEA-12 | Source | Unknown `templateSource` field on ID-only API | Schema rejects, no compilation |
| TEA-13 | Source | Stored user text fed to worker as source | Deny + provenance event |
| TEA-14 | Source | Partner webhook text fed as source | Denied at trust boundary |
| TEA-15 | Source | CMS text rendered strictly as text | No false security alert |
| TEA-16 | Source | Client declares `sourceClass: bundled` | Self-claim ignored, denied if untrusted |
| TEA-17 | Source | Template registry returns inactive version | Denied, reasonCode `revoked` |
| TEA-18 | Source | Template ID missing from registry | Denied, no dynamic path fallback |
| TEA-19 | Source | Runtime digest mismatches approved digest | Integrity alert |
| TEA-20 | Source | Digest matches yet registry tampered | Caught by change/audit controls |
| TEA-21 | Auth | Viewer requests template publish | Denied, audited |
| TEA-22 | Auth | Editor previews own tenant template | Allowed under restricted policy |
| TEA-23 | Auth | Tenant A previews tenant B template | Denied, no render |
| TEA-24 | Auth | Revoked editor attempts preview | Denied per current authz |
| TEA-25 | Auth | Caller-supplied `requestId` controlled | Raw value never trusted for correlation |
| TEA-26 | Auth | Valid template ID, unauthorized action | Denied |
| TEA-27 | Auth | Tenant admin requests raw infra traces | Requires separate operator RBAC |
| TEA-28 | Auth | Partner supplies unauthorized `tenantId` | Does not establish trusted tenant context |
| TEA-29 | Auth | Worker receives job from untrusted producer | No evaluation capability granted |
| TEA-30 | Auth | Registry object transfers tenant ownership | Permissions invalidated/rechecked |
| TEA-31 | Engine | Approved template helper | Allowed if registered |
| TEA-32 | Engine | Helper outside allowlist | Denied + helper-class event |
| TEA-33 | Engine | Include partial within same registry scope | Allowed |
| TEA-34 | Engine | Include partial outside registry/tenant | Denied + include event |
| TEA-35 | Engine | Invalid source syntax in editor | Syntax event, no attack assumption |
| TEA-36 | Engine | Render missing context variable | Operational error, correlate release |
| TEA-37 | Engine | Sandbox denial with verified hook | Medium/high signal |
| TEA-38 | Engine | Engine lacks sandbox hook | Never emit fabricated violation |
| TEA-39 | Engine | Engine version changes post-deploy | Change metadata and regression |
| TEA-40 | Engine | Autoescape disabled out of policy | Policy/config audit catches it |
| TEA-41 | Engine | Raw compilation API appears on new route | Unexpected-evaluation alert |
| TEA-42 | Engine | Direct engine call bypasses adapter | Caught by inventory/static/integration tests |
| TEA-43 | Engine | Runtime source digest drift in cache | Integrity alert |
| TEA-44 | Engine | Safe helper receives cross-tenant data | Authz/data-isolation test fails |
| TEA-45 | Engine | Syntax error message contains secret | Raw detail omitted from logs |
| TEA-46 | Resource | Render exceeds time budget | Timeout + bounded resource event |
| TEA-47 | Resource | Rendered output exceeds max bytes | Blocked/truncated per policy |
| TEA-48 | Resource | Deep recursive partial include | Stopped by budget/loader policy |
| TEA-49 | Resource | 1,000 concurrent preview requests | Quotas and no event storm |
| TEA-50 | Resource | Engine process memory pressure | Worker isolated / accurate alert |
| TEA-51 | Telemetry | Denied event includes all reason fields | Valid structured event schema |
| TEA-52 | Telemetry | Event includes raw template source | Privacy validation fails |
| TEA-53 | Telemetry | Event includes raw context value | Privacy validation fails |
| TEA-54 | Telemetry | Event contains full exception stack | Isolated to restricted log, excluded from metrics |
| TEA-55 | Telemetry | Server-generated `requestId` | Accurate correlation |
| TEA-56 | Telemetry | `sourceClass` taken from raw HTTP | Client field never trusted |
| TEA-57 | Telemetry | `schemaVersion` incremented | Collector/detector compatible |
| TEA-58 | Telemetry | Telemetry serializer fails | Policy still denies |
| TEA-59 | Telemetry | Telemetry collector down | Evaluation never fails open |
| TEA-60 | Telemetry | Event queue congested | Bounded drops / health signal |
| TEA-61 | Telemetry | Millions of template IDs | No metric-label cardinality explosion |
| TEA-62 | Telemetry | User input used as event field key | Rejected |
| TEA-63 | Telemetry | Raw text contains CRLF | Log viewer/collector handles safely |
| TEA-64 | Telemetry | Canary secret in template context | Absent from events/alerts/public responses |
| TEA-65 | Telemetry | Canary secret in URL header | Redacted/not captured |
| TEA-66 | Detection | Compile denied on non-editor route | Alerts per rule |
| TEA-67 | Detection | Single syntax error in valid preview | No high-severity incident |
| TEA-68 | Detection | Burst of compile syntax errors | Threshold/correlation fires properly |
| TEA-69 | Detection | 1 error / 1 request low volume | Ratio-only rule does not false-critical |
| TEA-70 | Detection | 10,000 failures high volume | Count/rate panels reflect accurately |
| TEA-71 | Detection | Counter resets after restart | PromQL continues working accurately |
| TEA-72 | Detection | Scrape intervals shift | `increase`/`rate` semantics tested |
| TEA-73 | Detection | Alert `for: 5m` | Pending→firing transitions accurately |
| TEA-74 | Detection | Delayed events arrive | Handled by time window/dedup |
| TEA-75 | Detection | Duplicate `eventId` from retry | No duplicate incidents |
| TEA-76 | Detection | Request emits 3 events for one cause | Single grouped alert |
| TEA-77 | Detection | Alert from approved security scan | Enforcement stays on, notification follows policy |
| TEA-78 | Detection | Completely idle endpoint | No false “sensor silent” alert |
| TEA-79 | Detection | Live workload loses telemetry | Blind-spot alert fires |
| TEA-80 | Detection | Legitimate deployment source changes | Release-aware baseline; unauthorized edits still caught |
| TEA-81 | Response | Template compilation blocked | Public HTTP/API error exposes no raw source |
| TEA-82 | Response | Engine exception in GraphQL | No raw `error.extensions` stack |
| TEA-83 | Response | Worker status failed | No `workerException.stack` |
| TEA-84 | Response | HTML error page includes user text | Text-safe, no XSS |
| TEA-85 | Response | Preview allowed yet HTML unsafe | Independent output sanitizer/encoding test catches it |
| TEA-86 | Response | PDF generation fails mid-stream | No raw stack in output artifact |
| TEA-87 | Storage | Tenant A output artifact | A-only permissions |
| TEA-88 | Storage | Signed URL from template export | Accurate scope/expiry |
| TEA-89 | Storage | Template registry backup | ACL/encrypted, never public |
| TEA-90 | Storage | Revoked template with stale cache | Revoked source never rendered |
| TEA-91 | IR | Alert owner missing | Preflight rule validation fails |
| TEA-92 | IR | Sandbox violation event | Triage provenance + scope |
| TEA-93 | IR | High-confidence attempt blocked | Distinguishes deny from execution |
| TEA-94 | IR | Trusted template drift | Revoke/roll back to approved version |
| TEA-95 | IR | Multi-tenant incidents | Scope audit and communication policy |
| TEA-96 | IR | Telemetry unavailable during incident | Document evidence limitations |
| TEA-97 | IR | Post-fix rollback | Monitors/tests stay active |
| TEA-98 | IR | Alert screenshot shared publicly | Exposes no private metadata |
| TEA-99 | Regression | Framework/engine/plugin upgrade | Instrumentation and policy tests PASS |
| TEA-100 | E2E | Request → gate → engine → event → rule → triage | Accurate prevention, telemetry, and response |

### 20.1. Adapting the matrix to real architecture

If a product disallows tenant-authored templates, replace editor-preview cases with “unaccepted source” tests. If an editor and sandbox exist, fully test roles, publishing, helpers, and quotas rather than applying a blanket compile-deny rule suited only to bundled-template apps.

### 20.2. Test with dummy resources instead of dangerous helpers

To prove helper allowlisting, create a dummy helper that simply increments a counter. When disallowed, the counter stays 0, the engine returns a policy denial, and events contain no raw content. You never need real command execution or file reads to test defense gates.

### 20.3. Test each stage independently

A test case should assert all of:

~~~text
policy decision:
  correct allowed/blocked/failed

engine effect:
  no invocation on denial

event:
  correct reason, operation, requestId, bounded fields

detection:
  alert or no alert as expected

public response:
  safe code; no source, context, stack, secret

storage:
  no unauthorized output artifacts or jobs
~~~

A rule may fire properly while the policy gate fails; a sound policy gate can still drop telemetry. Test both layers independently before end-to-end tests.

### 20.4. Conformance testing when monitoring changes

After changing event schemas, PromQL labels, template registries, engine plugins, or routing:

- Rerun representative positive/negative cases.
- Verify alert routing to the right owner.
- Verify zero alerts on benign inputs.
- Check sample-rate/event drops.
- Check data minimization/canary leaks.
- Confirm dashboards still reflect accurate numbers.
- Ensure migrations do not reopen raw dynamic compilation.

## 21. Common pitfalls when designing alerts

### “Seeing double curly braces means SSTI”

No. They may be valid placeholders, programming tutorial text, or plain text. Require evidence the engine actually received untrusted source, emitted a policy denial, or raised a sandbox event.

### “Every template render must fire a security alert”

No. Rendering trusted templates is normal application work. Logging every render fully into the SIEM causes overload; use low-cardinality metrics and sampling, alerting only on policy deviations or contextual anomalies.

### “Having an alert prevents injection”

No. Alerts are detective controls; **policy denials before compile/render**, sandboxing, and least privilege are preventive controls. Once an engine executes side effects before an alert arrives, notifications cannot undo them.

### “All syntax errors mean an attacker is probing SSTI”

No. Editor previews, context-schema deploy bugs, localization placeholders, and template version mismatches also cause syntax/render errors. Check provenance, route, release, and actor before classifying.

### “Returning 500 and logging the stack is enough monitoring”

No. Generic stacks obscure **policy decisions**, **sourceClass**, **operations**, and **tenant authorization**; raw stacks can also leak secrets. Use bounded structured security events and controlled internal diagnostics.

### “Template engine autoescape prevents SSTI”

No. Autoescape primarily keeps HTML output from being interpreted as markup. It does not prevent untrusted source from being evaluated by the template interpreter. Control source provenance and engine capabilities.

### “A sandbox labeled 'sandbox' cannot run unintended actions”

No. Inspect engine version, permissions, helpers, includes, exposed objects, OS/process isolation, and security patches. A sandbox violation signal does not replace real policy and capability testing.

### “Template source stored in the database is trusted”

No. Databases can store user/partner content, legacy imports, or unauthorized modifications. Provenance must come from registry/publish workflows and authorization, not storage location.

### “A registry record saying `sourceClass=bundled` is guaranteed bundled”

Not if clients can write or forge that field. Provenance must be server-controlled, bound to immutable versions/digests, and verified by the service.

### “A template hash proves the template is safe”

No. Digests verify identity/integrity when baselines are protected, not security semantics. Digests do not replace code reviews, sanitizers, or helper allowlists.

### “Zero alerts means zero vulnerabilities”

No. Instrumentation may be missing, workers may bypass adapters, collectors may be down, false negatives may exist, or authz/output-sink flaws may lie outside template event visibility.

### “Log every template source for easier investigation”

No. Sources and contexts can carry PII, secrets, and proprietary logic. Data minimization and restricted evidence channels take priority over raw payload capture.

### “Just block delimiter-like characters”

No. Delimiters vary by engine, escaped text is harmless, and template injection spans beyond one pattern. Regexes create both false positives and false negatives.

### “Instrument only HTTP controllers”

No. Workers, queue consumers, scheduled jobs, PDF/email renderers, and stored-data paths can evaluate source outside HTTP ingress. Instrument engine adapters and inventory all entry points.

### “Alerting on raw `exception.message` is easier”

No. Messages change across versions, contain user inputs/secrets, and cause log injection or high cardinality. Use typed reason codes and keep raw exception details in restricted diagnostics.

### “One absolute threshold fits every route”

No. Preview routes experience very different syntax error rates than production render routes. Baseline by workload, trust tier, volume, release, and data sensitivity.

### “High error ratios are always critical even for one request”

No. Enforce an absolute sample floor. One error out of one request yields 100% without proving an incident.

### “Disable all alerts and policies during security scans”

No. Scope-bound notification muting during approved test windows is fine, while keeping policy enforcement and telemetry active. Scanners must never unlock extra engine runtime capabilities.

### “If monitoring is down, let renders pass to preserve features”

Never apply that broadly to security decisions. When registry/authz is unavailable, critical policies must fail closed; telemetry outages must never bypass enforcement. Separate monitoring availability from policy enforcement.

### “Passing 100 test cases means 100% coverage”

No. Coverage measures **real entry points, trust boundaries, engines, worker paths, and policies**, not row counts in a test spreadsheet.

### “One sandbox denial confirms compromise”

No. It could be a blocked attempt or editor mistake. Verify whether code ran, capabilities/outputs were affected, and data leaked before concluding.

### “If GraphQL/REST denied it, PDF/email exports will too”

Not automatically. Separate services/queues maintain distinct authz, runtime roles, and template adapters. Test every output pipeline.

### “Output encoding isn't needed if template source is trusted”

No. Trusted templates can still render untrusted data into HTML/URL/JS/CSS sinks; XSS still happens when output lacks context-appropriate encoding.

### “Prompt templates are identical to server-side template injection”

No. Prompt injection concerns instruction authority across models/tools; SSTI concerns template parser/evaluation capabilities. Workflows may combine both, requiring distinct threat models and detections.

### “Notifications alone suffice without runbooks”

No. Alerts lacking owners, scope, triage/containment steps, and log access guidance get ignored. Treat detection rules as operational code.

### “Just fire alerts; measuring false positives isn't necessary”

No. Noisy alerting drowns critical signals. Measure precision, coverage, triage latency, drop rates, and responder feedback to tune continuously.

## 22. Design, implementation, and review checklist

### 22.1. Threat model and preventive boundary

- [ ] Template source and template data are clearly separated in every use case.
- [ ] All compile/render entry points across HTTP, workers, and batch jobs are inventoried.
- [ ] A server-owned registry or provenance mechanism exists.
- [ ] Template ID/version acts as a reference, never as authorization.
- [ ] AuthN/AuthZ verify who may edit, preview, publish, render, and include.
- [ ] Tenant scoping is enforced for both templates and data contexts.
- [ ] Plain-text APIs never pass user strings into compile/render-from-string.
- [ ] Dynamic user-authored templates have an explicit use case and sandbox policy.
- [ ] Helper, filter, partial/include, and loader allowlists are defined.
- [ ] Template runtimes lack unneeded DB/filesystem/network/process permissions.
- [ ] Runtime engine versions/dependencies follow a patch/update process.
- [ ] Contexts contain only needed fields, never entire environments/secrets.
- [ ] Max render time, output bytes, depth, concurrency, and worker quotas are enforced.
- [ ] HTML/URL/JS/CSV/PDF outputs enforce sink-appropriate encoding/sanitization.
- [ ] Registry changes enforce approval/audit/version/digest policies.
- [ ] Missing authz/provenance triggers deny, never falling back to untrusted compilation.

### 22.2. Telemetry event design

- [ ] Explicit taxonomy exists for allowed/denied/failed/sandbox/budget/source-changed events.
- [ ] Events log actual policy decisions, not delimiter regex matches alone.
- [ ] Compile and render are measured separately.
- [ ] Engine/route/sourceClass/trustTier come from trusted runtime metadata.
- [ ] `schemaVersion` and server-controlled `reasonCode` enums are used.
- [ ] `requestId`/`traceId` support correlation without trusting raw client fields.
- [ ] `templateId/version` or bounded registry references are recorded where appropriate.
- [ ] Tenant/principal references live only in RBAC-protected channels.
- [ ] Raw template sources, render contexts, and user inputs are omitted by default.
- [ ] Exception stacks/causes stay in redacted internal diagnostics when needed.
- [ ] SQL/passwords/tokens/Authorization/Cookies are excluded from events.
- [ ] Structured log field names cannot be controlled by raw inputs.
- [ ] Prometheus labels have bounded cardinality.
- [ ] Event bodies/error values enforce length caps.
- [ ] Collectors, queues, and exporters enforce encryption, access controls, and retention.
- [ ] Sensor health, event drops, and lag are monitored separately.
- [ ] Telemetry outages cannot bypass authorization/policy gates.
- [ ] Canary secret tests verify raw values never leak.

### 22.3. Detection logic and alert routing

- [ ] Rules distinguish policy denials, sandbox violations, syntax failures, and source drift.
- [ ] Delimiter patterns alone never declare confirmed SSTI.
- [ ] Route/trust-tier/role and release context reduce false positives.
- [ ] High-confidence rules rely on compile/render policy events.
- [ ] Source integrity mismatches have independent alerts.
- [ ] Sandboxed helper/include violations map to typed reason codes.
- [ ] Resource budget alerts account for load baselines and trust tiers.
- [ ] Compile syntax errors have separate baselines for editors vs production.
- [ ] Count thresholds pair with ratio/sample floors where appropriate.
- [ ] PromQL rules are tested with fixtures and counter resets.
- [ ] Alert grouping/dedup prevents incident storms.
- [ ] Security vs reliability alerts route separately while sharing correlation.
- [ ] Alert severity aligns with business impact, not error counts alone.
- [ ] Alerts include owners, escalation paths, and internal runbook links.
- [ ] Notifications exclude raw sources/contexts/secrets.
- [ ] Approved scanner windows use scoped notification suppression.
- [ ] Enforcement stays active while muting an authorized security scan.
- [ ] Dashboards expose blind spots and policy/engine releases.
- [ ] Alert silences/mutes/acknowledgements are audited with expirations.
- [ ] All rule changes undergo review and regression testing.

### 22.4. Testing, incident response, and lifecycle

- [ ] Unit tests verify policy denials occur before engine invocation.
- [ ] Allowed-render tests produce no security alerts.
- [ ] Benign text with delimiters creates no false positives.
- [ ] Stored-data-to-worker evaluation denial is tested.
- [ ] Cross-tenant template references and context isolation are tested.
- [ ] Helper/include/loader denials are tested using harmless dummy capabilities.
- [ ] Source digest mismatches and version revocation are tested.
- [ ] Time/output/depth budgets and overload behavior are tested.
- [ ] Telemetry pipeline disconnects are tested.
- [ ] Collector drops, counter resets, and time-series rules are tested.
- [ ] Alert grouping and owner routing are tested.
- [ ] Canary privacy tests cover events, metrics, and notifications.
- [ ] Public error responses are tested to exclude raw stacks/template sources.
- [ ] Tests verify no output artifacts are produced on policy denials.
- [ ] E2E tests span proxy → service → adapter → engine → SIEM.
- [ ] Inventory/coverage reports cover all template engines in use.
- [ ] Runbooks separate blocked attempts from confirmed impact.
- [ ] Containment paths support version revocation, feature disabling, and safe rollback.
- [ ] Evidence is collected into restricted incident stores with defined retention.
- [ ] Post-incident reviews cover root-cause fixes, regressions, and alert tuning.
- [ ] Authoring (Step 4) is tracked separately from Content QA (Step 6).

## 23. Self-check questions

**Q1. What is a Template evaluation alert?**

**A:** An alert driven by telemetry at parse/compile/render or sandbox/policy boundaries to catch abnormal template evaluation, unauthorized sources, helper/include violations, or correlated risk signals. It does not replace preventive controls.

**Q2. Why not alert on every template render?**

**A:** Rendering trusted templates with valid data is routine operation. One-to-one alerts create overwhelming noise; use aggregate metrics, sampling, and rules targeting policy deviations.

**Q3. How do template source and template data differ?**

**A:** Source holds engine syntax that gets parsed/evaluated; data consists of values bound into the template requiring sink-specific output encoding. Turning data into source crosses a critical trust boundary.

**Q4. Does text containing `{{ value }}` prove SSTI?**

**A:** No. It may be normal prose or an escaped placeholder. You must check whether an engine processed that text as source and whether evaluation/permission violations occurred.

**Q5. Why is source provenance more important than delimiter regexes?**

**A:** Provenance determines whether source came from bundled code, an approved registry, or untrusted input, alongside publish/render permissions—far closer to security policy than string characters.

**Q6. What should an endpoint without template-editor support do upon receiving raw source?**

**A:** Reject at input schema or policy boundaries without compiling. If raw source reaches the compile adapter, emit a structured deny event with reason `untrusted_template_source`.

**Q7. How do blocked attempts differ from successful exploitation?**

**A:** Blocked means policy stopped evaluation beforehand. Successful exploitation requires evidence the engine performed unauthorized actions or affected data. Never conflate the two states.

**Q8. Does a `render.allowed` event prove output is XSS-safe?**

**A:** No. Trusted templates can still render untrusted data into unsafe HTML/JS/URL contexts. Output escaping/sanitization must be verified separately.

**Q9. Does Jinja2's autoescape make untrusted template sources safe?**

**A:** No. Autoescape targets HTML output escaping; arbitrary expression evaluation, object/helper access, and loader permissions are separate risks.

**Q10. Can an authorized template editor compile tenant-user templates?**

**A:** Yes, if designed explicitly with sandboxing/capability limits, authorization, tenant isolation, versioned publishing, resource budgets, and monitoring. Do not blanket-deny every compile in that use case.

**Q11. Why avoid logging raw template source?**

**A:** Templates can contain PII, secrets, business rules, or user-controlled log injection strings. Registry ID/version, trust tier, policy decision, and `requestId` usually suffice for triage.

**Q12. Should the entire render context be logged for diagnostics?**

**A:** Not by default. Contexts may contain emails, addresses, payment references, or cross-tenant data. Use `contextSchemaId`, bounded metadata, and dedicated evidence workflows when truly needed.

**Q13. Does a template hash/digest prove a template is safe?**

**A:** No. Digests verify identity/integrity when baselines are trusted, not semantic security. Source reviews, sandboxes, and authorization remain required.

**Q14. When does a `helper.denied` event warrant investigation?**

**A:** When a trusted sandbox/adapter blocks an out-of-allowlist helper, especially one with sensitive capabilities or from an untrusted source. Check publish workflows, versions, and side effects.

**Q15. Is a syntax failure in an editor preview definitely an attack?**

**A:** No. It could be an authoring mistake. Correlate with role, preview route, trust tier, frequency, deployment, and other policy violations.

**Q16. Why instrument workers and queues too?**

**A:** Stored user text or job payloads can be compiled long after the HTTP request finished, outside ingress visibility. Instrument the engine adapter and all async entry points.

**Q17. Why avoid raw template IDs as metric labels when millions of templates exist?**

**A:** It causes high cardinality, inflating memory/costs and potentially leaking identifiers. Keep labels fixed and query specifics via `requestId/templateRef` in an authorized event store.

**Q18. Should a policy-denial alert rule fire immediately?**

**A:** On routes disallowing dynamic compilation, even one denied event merits investigation. Still, severity and routing depend on asset sensitivity, false-positive baselines, and sensor reliability; an alert never inherently proves successful exploitation.

**Q19. Why are syntax error ratios alone insufficient?**

**A:** One error out of one compile yields 100% on tiny volume. Pair with a sample floor, absolute counts, route baselines, and complementary policy signals.

**Q20. If telemetry is unavailable, should the policy gate be skipped?**

**A:** No. Enforcement and observability must remain decoupled. Policy denials still block when loggers/SIEMs fail, while telemetry health alerts surface the coverage gap.

**Q21. Is a silent sensor always a failure?**

**A:** No. An idle workload emits no events. Cross-check traffic/job baselines, health heartbeats, drop counters, and releases to separate broken sensors from idle periods.

**Q22. Why separate compile and render telemetry?**

**A:** Engines can compile once and render many times from cache. Counting renders as compile attempts skews baselines and creates false alerts.

**Q23. What does a source digest mismatch indicate?**

**A:** Possible unauthorized source mutation, cache drift, or deployment mismatch. Trigger containment/integrity checks and change audits without assuming an attacker injected code.

**Q24. Why not disable all alerts when security scanners run?**

**A:** Authorized testing must not weaken policies. Mute notifications for the approved window and identity while preserving event logging and enforcement.

**Q25. What information makes a good alert?**

**A:** Service/route, reason code, severity, trust tier, classified affected scope, `eventId/requestId`, time window, owner, and runbook. Exclude raw sources/contexts, secrets, and stack traces.

**Q26. Why test that the engine was not called on a deny?**

**A:** If denials happen after evaluation, side effects may already have occurred. Mock counters prove policy blocks execution beforehand.

**Q27. Does a template engine sandbox replace OS/network least privilege?**

**A:** No. Library sandboxes can lack capability bounds or suffer escapes; process isolation, restricted credentials, outbound network policies, and resource budgets remain vital.

**Q28. Can cross-tenant leaks happen even if templates obey every policy?**

**A:** Yes. A valid template given another tenant's data context will leak data; enforce and test data-context authorization separately.

**Q29. Why is template evaluation monitoring different from prompt injection detection?**

**A:** Template engines parse/evaluate a formal language with concrete capabilities; prompt injection concerns instruction provenance and model/tool authority. Products may combine both, yet each needs distinct enforcement and detection boundaries.

**Q30. What are the core invariants of Template evaluation alerts?**

**A:** Only authorized sources evaluate; user data never silently becomes template code; denials enforce before the engine runs; telemetry describes events accurately without leaking data; rules use provenance/context to curb noise; and every incident supports correlation, triage, containment, and regression testing.

## Conclusion

**Template evaluation alerts are the observable link around a security boundary**, not regexes hunting curly braces in requests. Sound design begins with **trusted template sources and compile/render permissions**, instruments resolve/compile/render/helper/include boundaries, emits policy-aligned structured events, and produces alerts with clear severity, owners, runbooks, and evidence.

Monitoring must distinguish **legitimate renders**, **policy denials**, **sandbox/helper violations**, **syntax/reliability failures**, and **source integrity drift**. Rules should blend volume, ratios, `sourceClass`, routes, trust tiers, release context, and telemetry health—while avoiding alert fatigue, false positives, and leaking raw templates/contexts/secrets into logs or notifications.

Above all, **alerting never replaces preventing injection at the source**. Keep untrusted input strictly as data; where user-authored templates exist, enforce sandboxes, capability caps, tenant authorization, resource budgets, and sink-specific output encoding. End-to-end tests must prove **unauthorized evaluation was blocked**, **telemetry recorded it without data leaks**, and **responders can act effectively without mistaking a blocked signal for a confirmed exploit**.
