# Redacting Data in Prompts, Inputs, and Outputs

Prompts, model responses, and tool outputs can carry personal data, internal documents, or credentials. Once AI application observability is enabled, this data can travel across multiple branches: model requests, telemetry spans, logs, quality evaluations, and experiment datasets. Masking one UI view does not prove every copy is controlled.

This lesson belongs to the **AI Application Observability** chapter and explains how to design data minimization and redaction for Datadog Agent Observability. It distinguishes pre-emit span processing, Sensitive Data Scanner, access controls, multimodal payloads, and the boundary with payloads sent to models. All data, markers, code, and scenarios are self-constructed for the lab. This article does not read real secrets, execute SDKs/models, or alter external data policies.

## 1. Identify Data to Protect and Where It Goes

Start with concrete questions: do you want content never to leave the process, never to be stored as raw content in telemetry, or only to be visible to a specific group? Those three goals require different controls.

| Data | Locations that may hold copies |
| --- | --- |
| User question | Request body, prompt messages, root span, logs |
| Retrieved documents | Context sent to model, retrieval span, tool output |
| Model result | Response stream, LLM span, logs, feedback |
| Tool arguments/results | Tool span, API call, errors, downstream service traces |
| Secrets | Headers, query strings, exception messages, metadata |
| Images/audio/files | Message parts, transcripts, inline payloads, or references |

These locations serve as a checklist, not a claim that every integration captures all of them automatically. Actual rights and schemas depend on SDK, framework, export path, and configuration.

Assign an owner for data and observability goals. If you only need latency, errors, and tokens for a cohort, you do not automatically have to store full conversations to achieve that goal.

## 2. Separate Application Payloads From Observability Payloads

```mermaid
flowchart LR
    U[Application input] --> APP[Business processing]
    APP --> MP[Payload sent to model or tool]
    APP --> TC[Data copy for telemetry]
    TC --> PRE[Minimize or redact before emit]
    PRE --> DD[Agent Observability]
    DD --> ACL[Access control and stored data]
    MP --> RES[Model or tool processes]
    RES --> APP
```

The diagram separates two data paths. Redacting a span does not prove the request sent to the provider was redacted. Conversely, sending sanitized content to a model does not guarantee the application did not log the original input beforehand.

If your goal is protecting content before sending it to a model, controls must live on that request path and pass the processed data onward. If your goal is keeping raw content out of Datadog, control the telemetry copy before that boundary.

Do not unintentionally mutate business application data merely because you are adding observability. Keep telemetry copies and processing boundaries distinct, especially when the app reuses input/output objects across steps.

## 3. Four Control Layers Solve Four Problems

| Layer | Goal | Limit to keep clear |
| --- | --- | --- |
| Do not collect or allow metadata only | Minimize data by design | Does not cover separate log/error branches |
| Redact/filter before emit | Edit or drop telemetry payloads before sending | Covers only configured spans/fields/paths |
| Scanner on selected data | Detect and apply rule actions | Cannot recognize every secret or context automatically |
| Access control and retention | Restrict who views and how long data persists | Does not replace minimizing captured content |

Datadog provides in-app span processors to edit inputs/outputs or prevent emit, alongside Sensitive Data Scanner and Data Access Control for Agent Observability. See [Data Governance](https://docs.datadoghq.com/llm_observability/data_governance/).

Choose layers matching requirements. If raw content must never leave the environment, prove the control operates before that boundary; never use a masked UI screenshot as proof that content was never transmitted.

When combining layers, document roles and ordering. Two coexisting controls do not mean every field flows through both, especially when separate pipelines exist for logs, APM, or HTTP APIs.

## 4. Classify Before Writing Regex

A self-constructed lab policy:

```text
Always exclude from telemetry:
  API keys, passwords, authorization/cookies, and tool secrets

Exclude raw content by default:
  User prompts, private documents, tool args/results that may contain real user data

May retain by purpose:
  Model/provider, duration, sanitized error status, actual usage
  App/prompt/knowledge versions and stable policy labels

Permitted in lab:
  Synthetic content sufficient to test mechanisms and assess tradeoffs
```

This is an illustrative policy, not a Datadog default or legal regulation. Each organization must define data categories and collection levels fitting its real applications.

Prefer field allowlists when schemas are clear. If you know `access_token` is always a secret, do not wait for regex to guess value shapes. For free-form text, pattern detection supplements—but never replaces—knowing data sources.

An email address, order code, or internal ID can be sensitive depending on context. Do not protect only strings shaped like passwords and treat everything else as public data.

## 5. Pick Actions Based on What Remains Needed for Investigation

| Design action | Synthetic output example | Tradeoff |
| --- | --- | --- |
| Drop content completely | Omit field or suppress span per policy | Reduces investigative detail |
| Redact full value | `[REDACTED]` | Preserves position while removing semantic detail |
| Partial redaction | Retain only policy-permitted portion | Remaining characters can still identify |
| Replace ID with synthetic alias | `subject_lab_01` | Requires managing mapping and scope |
| Keep structure/counts only | Roles, tool call count, or sizes | Cannot fully inspect answer content |

"Redacting" here is a general concept. The **Mask** action in a specific product carries different semantics from redaction; do not treat the two terms as interchangeable as if both were reversible or supported across every source.

Plain hashing does not automatically make data strictly anonymous. Low-entropy values, small ID sets, or stable identifiers can still be guessed or correlated. If controlled pseudonymous IDs are needed, design an owner-approved application-side mechanism rather than assuming every scanner hash equals a dedicated identity-protection scheme.

For credentials, prefer full removal over partial retention or hash debugging labels. You do not need the first/last characters of an API key to track credential versions when proper management metadata exists.

## 6. Span Processors Modify Telemetry Copies Before Emit

The Agent Observability SDK lets processors inspect a span, modify its input/output and return it, or return `None`/`null` to suppress emitting the span. Tags can be used for conditional selection. See [SDK Reference: Span Processing](https://docs.datadoghq.com/llm_observability/instrument/sdk/#span-processing).

Decisions required before implementation:

1. Which apps/processes and span kinds the processor applies to.
2. Input/output schemas for each kind and SDK version.
3. What to keep, edit, or drop when encountering unknown fields or types.
4. Where metadata, tags, span names, errors, and media are governed.
5. How the emit path behaves if the processor does not run or raises an error.

Do not assume a processor built for LLM text messages automatically handles retrieval documents, tool JSON, or audio/image parts. Skipping unfamiliar schemas can strip protection right when an integration upgrades.

Do not promise the SDK defaults to "fail closed" when a processor throws an exception without verifying your exact version's behavior. Application policies must be explicit and tested in the lab.

## 7. Lab Processor Example Accepting Only Simple Text Messages

The Python snippet below illustrates a narrow policy for a lab with a compatible SDK already initialized. It allows emitting only spans tagged with the matching policy whose input/output are lists of messages containing solely text `role` and `content`. Everything else is dropped in this example rather than silently retaining raw content.

```python
from ddtrace.llmobs import LLMObs


def redact_lab_text_span(span):
    if span.get_tag("lab_capture_policy") != "redact_text":
        return None

    allowed_roles = {"user", "assistant", "system", "tool"}
    for messages in (span.input, span.output):
        if not isinstance(messages, list):
            return None
        for message in messages:
            if not isinstance(message, dict):
                return None
            if set(message) != {"role", "content"}:
                return None
            if not isinstance(message["role"], str):
                return None
            if message["role"] not in allowed_roles:
                return None
            if not isinstance(message["content"], str):
                return None
            message["content"] = "[REDACTED]"
    return span


# Register only in a lab process with a prepared policy.
LLMObs.register_processor(redact_lab_text_span)
```

Selected lab spans must carry `lab_capture_policy=redact_text` using SDK-supported annotation. This code performs no model calls and has not been executed in this lesson.

This is not a complete production filter: it does not scrub errors, tags, metadata, or separate log/APM pipelines; those data items must independently satisfy lab policy. It also drops all unselected spans or out-of-scope schemas, which can break trace trees. Do not copy this into a live serving process expecting unchanged observability coverage.

The example's goal is to make explicit selection of permitted data, content replacement, and dropping unsupported shapes clear. Before real use, check span schemas in your SDK, verify emitted payloads, and design specifically for the kinds you need to keep.

## 8. Cover the Entire Trace Tree, Not Just the Final LLM Span

User input can appear on the root workflow, LLM inputs, retrieval queries, and tool arguments. Output can be recorded on both the LLM span and the root response. Redacting only the final copy leaves the rest exposed.

Map out the concrete data paths:

| Span or source | Fields to inspect | Goal |
| --- | --- | --- |
| Agent/workflow root | Input/output and metadata | Do not retain raw conversations out of scope |
| LLM | Messages, prompt variables, completions | Enforce policy on both input and output |
| Retrieval | Queries and document text/titles | Do not collect private sources beyond purpose |
| Tool | Arguments, results, nested JSON | Control data from tools and callers |
| Errors | Messages, tracebacks, provider responses | Avoid echoing inputs or credentials |
| Logs/APM | Payloads and matching attributes | Prevent parallel branches from keeping raw content |

You do not need to keep full raw content on every node to understand timing. You can preserve operation names, status, duration, model/provider, actual usage, and a stable policy label.

If using multiple SDKs, OpenTelemetry, or HTTP API paths, verify controls on every path. A processor registered in one SDK does not apply to payloads sent directly by other code or downstream service logs.

An instrumentation update can introduce new spans or fields. Treat it as a data-coverage change: update your inventory and re-verify policies before expanding traffic.

## 9. Agent Observability Sensitive Data Scanner

Agent Observability has dedicated scanning configuration managed inside Sensitive Data Scanner, with rules configurable for this source. Supported actions include **Redact**, **Partially Redact**, and **Hash**; **Mask** is not supported for Agent Observability per the current product table. See [Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/).

That means you must not design an "unmask original prompt" workflow assuming logs/APM/RUM Mask capabilities transfer to Agent Observability. Check exact actions and exact data sources for configured rules.

A design workflow in the lab:

1. Select Agent Observability data for the lab app and identify rules to test.
2. Use suitable library rules or custom patterns targeting synthetic markers.
3. Choose policy-permitted actions and replacement text.
4. Test matches, non-matches, multiple occurrences, and varying schemas.
5. Verify actual results before expanding scope.

Library rules do not automatically know every internal ID or custom phrasing. Overly broad custom regex can also redact important technical context or strip facts needed by evaluations.

If data must never leave the process/infrastructure, confirm where controls execute relative to that boundary. Seeing a scanner replace content afterward is not enough to prove raw payloads never crossed the wire earlier.

## 10. Detection Differs From Data-Modifying Actions

A finding states the system detected a pattern matching a rule. A redact/hash action states data was transformed per configuration. A sensitivity label from an evaluator does not prove the field was edited everywhere.

When inspecting configuration, record both:

```text
Rule: Which marker or data type does it detect?
Scope: Which apps/spans/fields actually pass through the rule?
Action: Detect only, full replace, partial replace, or hash?
Result: What remains in actual output data?
Exceptions: Which fields are out of scope or unsupported?
```

Never copy the matched value into notifications to prove the scanner caught it. Log the finding type, rule name, policy version, and authorized links without duplicating sensitive content.

When detection checks rely on sampling or selected span subsets, do not infer every input of every request is protected. Detection coverage and transformation coverage must be evaluated against the actual controls in place.

Rule updates must be assessed for new data versus already-stored data. Never promise that editing a rule retroactively scrubs all historical copies unless the product/workflow explicitly guarantees it.

## 11. With AI Gateway, Capture Modes Have Their Own Scope

AI Gateway provides **Metadata only** and **Full capture** for content recorded in Agent Observability. Metadata only does not record prompt/response text; optional capture items add structure or counts. Full capture adds content as supported. See [Security and Data Capture in AI Gateway](https://docs.datadoghq.com/ai_gateway/security/).

This is an AI Gateway control, not a global environment variable stopping every Agent Observability SDK from capturing content. Features and permissions must be checked against current site/support status; do not introduce a Gateway merely to enforce a policy an SDK already solves.

Metadata only also does not mean every remaining field is harmless. Documentation notes tags, caller emails, and provider errors can still be recorded on this path. Do not stuff raw prompts/secrets into custom tags expecting the mode name to strip them.

Keep defaults and overrides cleanly governed. A Full capture override on a test app can alter captured content even when application code stays untouched. Who can edit capture policies and who can view data must both sit inside your defined permission design.

Capture controls govern what gets recorded. They do not decide who may read recorded content; data access control is a separate layer.

## 12. Redacting Telemetry Does Not Redact Content Sent to Models

If your goal is preventing sensitive data from reaching providers or tools, transform the request on the business path and pass the transformed result to subsequent calls. Never infer from a redacted trace that the original model request was also sanitized.

Datadog AI Guard distinguishes automatic integrations reporting findings from direct SDK/API paths returning redacted content for the application to use. See [AI Guard: Redact Sensitive Data](https://docs.datadoghq.com/security/ai_guard/sensitive_data_redaction/). That mechanism has its own support conditions and is not a default effect of span processors.

Mental model:

```text
Goal A: Do not store raw prompts in telemetry
  -> Control span/export copies and every parallel observability branch

Goal B: Do not send raw prompts to models
  -> Control model call payloads and conversation state reused on later turns
```

If you sanitize only the latest turn while the app keeps original input in history and resends it on the next turn, Goal B is unmet. If you sanitize only the model payload while debug logs retain the original, Goal A may still fail.

This lesson does not implement runtime guardrails or rewrite application logic. It only requires specifying boundaries accurately when designing redaction policies and verification evidence.

## 13. Tool Data, Retrieval, and Prompt Templates Can Carry Unexpected Content

Tool outputs are often JSON or text from other systems. Even a read-only tool can return personal info or secrets accidentally embedded in responses. Retrieval can pull full document sections unnecessary for the question.

Prefer selecting specific fields and minimal data for telemetry. If you only need to know how many results a tool returned and its status, avoid logging the entire object out of debugging habit.

For prompt templates, separate static templates from runtime variables. Saving prompt versions helps compare changes, yet does not replace policy for values injected into templates. Template names themselves should never carry user data.

A field-level policy might look like:

```text
Tool result:
  Keep status and count of synthetic result set
  Exclude access_token, cookies, raw customer objects

Retrieval:
  Keep knowledge version and selected document count
  Capture excerpts only when source and purpose are authorized

Prompt:
  Keep necessary template/version metadata
  Minimize runtime variables per separate policy
```

Do not assume content is "safe" merely because a tool or internal document returned it. Classify by data content and permissions, not by whether it appeared before or after a model call.

## 14. Multimodal and Structured Data Need Policies Beyond Flat Text

Agent Observability supports images/audio on messages depending on SDK/integration. See [Multimodal Support](https://docs.datadoghq.com/llm_observability/instrument/multimodal/). A processor replacing only string `content` will not handle media, content blocks, or transcripts in other fields.

Base64 is encoding, not encryption or redaction. Screenshot files can hold private details; audio can carry speech and identifiers; media URLs can carry query parameters or short-lived credentials.

Do not assume text regex will detect contents inside images or audio. Identify media types, transcripts, message parts, URL references, and inline payloads captured on active paths.

For structured data, inspect nested fields and values serialized into JSON strings. A rule looking only at top-level `email` will miss the same field inside a nested object or a tool error string.

When no suitable processor exists for a payload type, opt not to collect it or drop the span per agreed policy rather than leaving raw data intact for convenience. Document the visibility loss so investigators understand limits.

## 15. Designing Rules and Testing Edge Cases

A useful rule specifies scope, action, and proof of outcome. "Redact email" is incomplete unless you know whether the rule checks messages or metadata too, which inputs/outputs it covers, and which collection paths it guards.

Use this design template per data category:

| Question | Example lab policy |
|---|---|
| Why is control needed? | Customer support text may contain identifiers |
| Which fields may be collected? | Only text messages matching a defined schema |
| What is the scope? | Lab app, both input and output of supported kinds |
| What is the action? | Replace full message text with a fixed marker |
| What if the schema is unrecognized? | Suppress emitting the span per lab policy |
| Who is accountable? | Instrumentation path owner and data policy reviewer |
| Where is it verified? | Post-processor payloads, ingested spans, and separate log branches |

Replacing full messages lowers exposure risk through that text field yet reduces diagnostic value. Partial redaction preserves more context; in exchange, it depends on detection quality and where data appears. Base the choice on approved usage goals.

For pattern-based rules, test varied fixtures: uppercase/lowercase, whitespace, Unicode characters, newlines, escaped JSON, and content embedded in error strings. Matching one sample string does not prove every representation is covered.

If a rule strips too broadly, technical diagnostics vanish; if too narrowly, sensitive data leaks. Avoid patching gaps by piling on ad-hoc exceptions without clear intent. Document accepted cases and unsupported cases so a brief rule never turns into a promise of "filtering all sensitive data".

With partial redaction, review whether remaining visible characters are still needed. Keeping a few characters for comparison does not strip identifiability when combined with timestamps, service names, or other context.

## 16. Verifying With Synthetic Markers on Both Sides of the Boundary

Use self-constructed data with distinct markers per location. Never feed real credentials or real user data into systems merely to test redaction.

Example fixture set:

```text
Input user message:    LAB_PRIVATE_INPUT_007
Output assistant:      LAB_PRIVATE_OUTPUT_007
Tool result:           LAB_PRIVATE_TOOL_007
Retrieval excerpt:     LAB_PRIVATE_DOCUMENT_007
Error string:          LAB_PRIVATE_ERROR_007
Metadata value:        LAB_PRIVATE_METADATA_007
Fake email:            person-lab@example.invalid
```

These markers do not automatically match every built-in detector library. If testing a specific scanner, configure a lab rule recognizing the marker or use synthetic samples matching the detector type per provider docs. Never treat "scanner did not flag an arbitrary marker" as proof of malfunction or safety.

Define expected outcomes before testing:

| Scenario | Expected outcome per example policy |
|---|---|
| In-scope text input to processor | Content replaced with redaction marker |
| In-scope text output to processor | Content replaced with redaction marker |
| Message with unsupported content blocks | Span not emitted per lab policy |
| Marker inside tool span in another process | Checked by that path's control |
| Marker inside unfiltered metadata | Fixture must be blocked or field stripped before emit |
| Separate log containing marker | Handled by separate log policy |
| Content is a permitted technical error code | Enough diagnostic info preserved |

Check at least three checkpoints when the lab environment allows:

1. **Before control:** fixture carries the exact marker along the intended path.
2. **After control, before outbound boundary:** data is replaced or dropped per design.
3. **After collection:** actual fields visible in Datadog match expected outcomes across root, child, metadata, and errors.

If checking only the UI, the valid conclusion is "no marker appeared in inspected fields." Proving content never left the application requires evidence at the pre-transmit boundary. In both checks, use synthetic data so verification logs never create a new leak.

Viewing an empty span does not prove redaction caused it: it could be a wrong filter, wrong environment, uncaptured span, or delayed delivery. Use permitted technical info like lab run IDs, timestamps, and policy versions to tell these cases apart.

## 17. Keep Operational Signals and Document Lost Analysis

Redacting content changes which questions telemetry can answer. If every input/output is replaced, investigators will struggle to reproduce wrong answers or evaluate grounding from stored text.

Design permitted metadata so operations stay observable, such as service name, environment, deployment version, operation kind, status, and latency measurements. Keep model/provider or token/cost data only when supported by the collection path and allowed by policy; never infer missing figures from dropped content.

Do not stuff prompts, tool arguments, or user identifiers into tags to compensate for redacted messages. Doing so simply moves data into another field and can bloat tag cardinality. Consider both data meaning and aggregation purpose when designing tags.

Example question mapping:

| Operational question | Minimum helpful data |
|---|---|
| Did the new deploy increase latency? | Version, timestamp, duration, observed count |
| Which tool fails most often? | Categorized tool name, status, normalized error group |
| Did a new policy drop many spans? | Policy version, counts of processed/dropped spans by category |
| Did answers disclose private content? | Requires dedicated evaluation method and authorized dataset |

Filter activity counts should also minimize data: record "unsupported schema" or "dropped field" rather than logging the original value to explain why it was masked.

Redacting telemetry does not lower the tokens a model actually processed. To reduce data sent to models or lower usage, change application payloads/flows appropriately and remeasure. Do not treat shorter-looking inputs on a screen as proof that model spend dropped.

## 18. Access Control, Retention, and Copies for Evaluation

Content policies and access controls reinforce each other. Even for data permitted for retention, define which groups may read it, through which UI or APIs, and for how long. Datadog describes restrictions by ML application and project in [Data Access Control](https://docs.datadoghq.com/llm_observability/data_governance/access_control/).

Select and verify the exact app/project when configuring; never treat a name typed in documentation as proof a restriction is active. Verify using lab identities holding the corresponding roles, including API or export paths if part of workflows.

When scope includes SDK-driven experiments, review current limitations on project restrictions and confirm which controls cover those spans. Never extrapolate permissions from one project screen to all collection paths and data objects.

Traces inspected during investigations can be copied into annotations, datasets, or experiments via separate actions. Before copying examples into those objects, check how minimized the data is and whether storing it for the new purpose is permitted. New redaction rules do not prove earlier copies were sanitized.

Retention also differs across object types. Check [Data Governance](https://docs.datadoghq.com/llm_observability/data_governance/) for the data types used and organizational policies. Never infer dataset, annotation, or exported-file lifetimes from trace retention.

Screenshots, downloaded files, ticket excerpts, and experiment logs sit under separate governance for the workflows creating them. When inventorying data, include those sharing steps rather than stopping at initial capture config.

## 19. When Exposed Data Has Already Been Emitted

Set realistic goals: stop further emission, scope existing copies, and route cleanup to authorized owners. Do not widen read access or copy entire payloads "just to inspect thoroughly".

An internal response workflow might include:

1. Record environment, instrumentation path, timestamp, and affected fields using minimal details.
2. Contact the owner to restrict or halt the offending capture per operational procedures.
3. Determine where the data landed across telemetry and whether it moved to datasets, exports, or other shares.
4. If real credentials were exposed, hand off revocation/rotation to the credential owner via that system's process.
5. Handle stored copies using authorized roles and actual capabilities; never assume editing a current rule deletes history.
6. Verify the fixed collection path with synthetic fixtures before closing remediation.

This is a coordination framework, not a command executing data deletion or credential rotation. Specific decisions and actions belong to the appropriate owners, tools, and active processes.

In incident reports, favor timestamps, field names, scope, and permitted reference IDs. Avoid pasting raw prompts, outputs, or sensitive values into tickets to describe the issue. When proving a rule failed, reconstruct an equivalent synthetic sample whenever possible.

## 20. Policy Changes Must Accompany Collection Path Verification

An application may add tools, upgrade SDKs, switch providers, or enable new content types. Those changes can break assumptions built into earlier fixture sets. Version policies and state clearly which paths have been verified.

For processors, verify actual behavior when callbacks meet unfamiliar data or raise errors. Never assume an exception safely halts the entire export pipeline. The Section 7 example explicitly returns `None` for unsupported shapes; it is not a general description of how every SDK handles errors.

Roll out changes in a small authorized scope using synthetic data while watching visibility loss. If rollback is needed after a broken change, decide fallback options in advance: tighten capture, drop unsupported parts, or revert to an approved policy. Never default to enabling full capture just to restore debugging screens.

Count categories such as "redacted", "dropped for schema", and "processor error" where measurable. Counts reveal operational gaps; they do not replace inspecting payloads and do not prove every sensitive type is detected.

For service-side scanners, track active rule scopes, edit permissions, and config changes. A period with zero findings can reflect absent sensitive data or missing coverage; interpret alongside actual collection context.

## 21. Hands-On Exercise With Self-Constructed Data

The exercise below is designed for learners in an authorized lab. It does not claim SDKs, scanners, or models were executed while authoring this lesson.

**Step 1 — Draw data paths.** Pick a lab app with one model call and one tool returning a synthetic object. Separate model payloads, spans, logs, and data eligible for evaluation. Label the process and collection mechanism on each branch.

**Step 2 — Define policy.** Choose which text messages get replaced entirely, which metadata is allowed, and which payload types must be dropped. Write expected outcomes for inputs, outputs, tools, errors, and nested fields.

**Step 3 — Prepare fixtures.** Use the distinct synthetic markers from Section 16 and add one technical sample permitted to remain. If testing a scanner, ensure lab rules are designed to match those markers.

**Step 4 — Apply controls on the right path.** Use only span processors, scanners, or capture modes matching existing integrations. If you do not use AI Gateway, do not add it merely for another redaction option. If you lack permission to configure scanners, mark that part unverified.

**Step 5 — Observe results.** Trace a lab run using permitted technical metadata. Inspect before/after controls at the boundary to prove and inspect actual fields captured in Datadog. Never feed real data into tests.

**Step 6 — Record limits.** State untested span kinds, processes, media, logs, or API paths. For controls modifying application payloads, inspect actual content sent to the model separately; never use telemetry UI views as a substitute.

A sufficiently concrete result reads: "In lab run X, processor Y replaced text input/output on spans matching policy Z; tool markers in another process were handled by control T. Media was not captured in this test." Avoid sweeping claims like "the system contains no sensitive data" from a narrow test.

## 22. Policy and Evidence Handoff Template

```text
Application/environment:
Collection path owner:
Observability purpose to preserve:
Policy version:

Collection paths and control placement:
Supported span kinds/schemas:
Permitted inputs/outputs/metadata/errors:
Action on unsupported payloads:
Scanner scope or capture mode if any:

Synthetic fixture set and expected outcomes:
Pre-transmit verification checkpoint:
Post-ingest verification checkpoint:
Executed, unexecuted, and limited items:

Access control scope:
Retention by object type:
Datasets/exports/copies requiring governance:
Escalation owner for out-of-policy emissions:
```

Protecting data in AI applications requires explicit decisions per data branch: what gets sent for the app to function, what may be observed, and what may be retained for evaluation. Place controls at the boundaries needing protection, verify with synthetic data at those boundaries, and document uncovered paths. That keeps needed signals available without turning observability into storing every prompt and output by default.
