# Security Review for New Outputs and New Integrations

Every new output and every new integration introduces an additional path for data. An endpoint returning JSON, a screen displaying user-submitted content, a webhook calling a partner service, a CSV export feature, or a command-running job can pass data across a new parser or trust boundary. Therefore, security reviews must be performed during change design, before real data flows through the new path.

Security reviews within input-output security center on three questions: where data originates and whether it is trustworthy; how the application transforms, stores, or transmits the data; and where the data is ultimately interpreted. Reviews must distinguish validation, canonicalization, sanitization, and output encoding, while also examining access controls, secrets, logging, errors, replay protection, and data lifecycles across integrations.

## 1. When Is a Security Review Needed?

Initiate a review whenever a change introduces a new data source, destination, parser, format, or trust boundary. Do not review only brand-new features; minor changes to templates, headers, serialization libraries, proxies, schemas, or partner configurations can alter how data is interpreted.

Scenarios that typically require review:

- Adding pages or components displaying content provided by users, partners, or external systems.
- Adding API requests/responses, GraphQL fields, exports, imports, reports, or file upload endpoints.
- Adding webhooks, callback URLs, SaaS connectors, message brokers, queues, or event consumers.
- Adding integrations with filesystems, object storage, databases, search engines, email, shell commands, or document processing services.
- Changing how URLs, redirects, HTML, JavaScript, JSON, CSV, XML, logs, or error messages are constructed.
- Adding rich text, Markdown renderers, template engines, sanitizers, parsers, or format conversion libraries.
- Modifying authentication, authorization, tenant routing, proxy headers, secret handling, or retry/replay mechanisms.
- Expanding accepted data types, sizes, file formats, field counts, or allowed origins.

Not every change carries the same risk. Initial triage can determine review depth, but low perceived risk must never justify skipping checks when data reaches a dangerous sink or crosses a trust boundary.

## 2. Gathering Information Before Review

The change proposer must supply sufficient detail for reviewers to trace data flows. A description that simply says "add integration with system X" is insufficient for evaluation.

Document at minimum:

| Information | Details to describe |
|---|---|
| Purpose | What problem the feature solves, who uses it, and what happens on failure. |
| Data sources | Users, browsers, internal services, partners, queues, files, databases, or external systems. |
| Data destinations | HTML, DOM, JavaScript, URLs, JSON APIs, logs, shells, filesystems, databases, email, or other services. |
| Formats and parsers | Content types, charsets, schema versions, encodings, multipart, serialization, and involved parsers. |
| Sensitive data | Personal data, credentials, tokens, payment information, tenant data, or business secrets. |
| Trust boundaries | Proxies, gateways, browsers, service accounts, tenants, partners, network zones, and storage tiers. |
| Existing controls | Validation, canonicalization, sanitizers, output encoding, authorization, encryption, logging, and retention. |
| Impact and recovery | Side effects, retries, replays, idempotency, rollbacks, and handling of malformed transmitted data. |

Draw a concise data flow diagram illustrating transformation steps. Mark points of decoding, normalization, validation, storage, serialization, and rendering. If a value traverses multiple parsers, indicate the order and which actor executes each step.

```mermaid
flowchart LR
    S[Untrusted data source] --> P[Parser at ingress]
    P --> V[Validation and canonicalization]
    V --> B[Business logic and authorization]
    B --> T[Storage or integration]
    B --> E[Context-specific output encoding]
    E --> O[Browser, API, or client]
    B --> L[Filtered logs and audit]
```

This diagram is a reference frame. Real flows may involve multiple sources, multiple destinations, or repeated parsing. Crucially, never assume data processed by an internal service is automatically trustworthy at every subsequent step.

## 3. Evaluating Data Sources and Trust Boundaries

Reviews must identify who controls each data field. Data arriving from browsers, file uploads, webhooks, message queues, partners, and internal services can all be malformed or manipulated. An internal system may be compromised, misconfigured, or emitting messages using an older schema version.

For each source, ask:

- How is the sender's identity authenticated? Does TLS authenticate the peer properly or merely encrypt transport?
- Is the sender authorized to submit this data type for the target tenant or resource?
- Are schemas, sizes, counts, charsets, and encodings bounded?
- Are any fields used directly as paths, URLs, filenames, topic names, queries, or commands?
- Can duplicate fields, duplicate headers, truncated payloads, or mismatched versions be sent?
- When upstream fails, is data retried, staged temporarily, or replayed later?

For integrations, distinguish transport authentication, message authentication, and business authorization. A webhook signature proves a message came from the holder of the corresponding key and was unaltered in transit; it does not prove the sender is authorized to trigger every action described in the payload. The application must still check tenant, target object, business state, timestamps, and replay protection as required.

Never trust headers like `X-Forwarded-Host`, `X-Forwarded-Proto`, tenant IDs, or user IDs simply because they resemble internal metadata. Identify which proxies or gateways are trusted, how client-supplied values are stripped, and where authenticated identities are minted.

## 4. Reviewing Each Input and Output Control Layer

Four distinct operations are frequently lumped together under "sanitize input," yet each solves a different problem. Reviewers must verify where each operation is applied and its specific goal.

| Control | Purpose | Review question |
|---|---|---|
| Input validation | Determine whether data conforms to business and schema contracts. | Are types, lengths, ranges, counts, formats, and cross-field relationships allowlisted? |
| Canonicalization | Convert data to a canonical representation before comparison or policy checks. | Does decoding/normalization happen the right number of times, in the right order, and consistently across proxy, framework, and app? |
| Sanitization | Strip or transform dangerous structures in content needing partial allowance. | Are appropriate libraries, allowlist configurations, and post-parse checks in place? |
| Output encoding | Represent data safely for the parser at the final destination. | Is encoding tailored to HTML, attribute, JavaScript, URL, JSON, CSV, or shell contexts? |

Validation does not replace output encoding. A valid username can still contain special characters when rendered inside HTML. Canonicalization is not sanitization: normalizing a URL reveals its true scheme and host, but does not determine whether that destination is permitted. Sanitization does not replace authorization and does not render the original data inherently trustworthy.

### Reviewing by Sink

**HTML and DOM:** Prefer auto-escaping templates or text-setting APIs like `textContent`. When rich HTML is required, review the sanitizer's tag, attribute, and URL scheme allowlists; inspect the final DOM inside browsers. Never pass untrusted data to `innerHTML`, event handlers, or active content attributes.

**JavaScript:** Never concatenate user strings into source code. Prefer passing data via JSON endpoints or framework data bindings. If embedding JSON inside HTML, the serializer must also protect the HTML script context; valid JSON alone does not prevent a `</script>` sequence from terminating the script element.

**URLs and redirects:** Parse URLs with a standard parser, then validate scheme, hostname/origin, port, userinfo, and final destination. Do not rely on substring checks or prefix-only matching. For server-side URL fetches, review DNS resolution, private/loopback IP blocking, redirects, and network egress restrictions to mitigate SSRF.

**JSON APIs:** Use framework serializers, explicit schemas, and proper content types. JSON serialization protects JSON syntax, but does not mask sensitive fields or guarantee strings remain safe if later injected into HTML or JavaScript.

**CSV and exports:** Evaluate spreadsheet formula injection when untrusted fields may be opened in spreadsheet applications. Define how cells starting with formula-triggering characters are handled while preserving data meaning and testing with actual consuming tools.

**Logs and audits:** Use structured logging with field allowlists. Never log tokens, cookies, passwords, multipart payloads, or raw exceptions that may carry input data. Strip or encode control characters to prevent log injection; configure retention and read access according to sensitivity.

**Shell and processes:** Avoid building commands via string concatenation. Use process APIs with fixed executables, separated arguments, and parameter allowlists. Check paths, file permissions, working directories, environments, and timeouts.

**Filesystem and uploads:** Never use filenames directly as storage paths. Canonicalize and verify containment, defend against symlinks/race conditions where relevant, cap sizes and counts, verify content types, store outside web roots, and enforce scanning or processing policies.

## 5. Reviewing Integrations and Data Contracts

Integrations increase the number of parties capable of sending, receiving, or storing data. Integration contracts must define both structural schemas and security behaviors across success and failure paths.

### APIs and Webhooks

- Use TLS with proper peer verification; manage secrets, certificates, and rotation workflows.
- Verify webhooks via signatures over raw bodies per provider specifications; use constant-time signature comparison and validate timestamps or nonces for replay defense where supported.
- Validate schemas, versions, content types, sizes, and required fields before causing side effects.
- Enforce per-tenant and per-object authorization; never treat a valid API key as blanket access to all data.
- Bound retries, timeouts, redirects, and outbound destinations. Never allow input to control outbound request URLs or headers without explicit policy.
- Return errors with stable codes and minimal detail; never expose stack traces, credentials, or internal partner details.

### Message Brokers and Events

- Authenticate producers and consumers with distinct identities; scope ACLs per topic/queue.
- Validate schema versions and handle outdated or incompatible messages safely.
- Define idempotency, ordering, retries, dead-letter queues, and replay behavior. Replays must re-verify authorization and validation against current state.
- Avoid copying credentials or sensitive payloads unnecessarily into DLQs, logs, metric labels, or trace spans.
- Ensure data inside queues, DLQs, and exports has appropriate retention, encryption, and auditing.

### Files, Storage, and Content Processing Services

- Verify file types using actual content and appropriate parsers; never trust client-sent filenames or MIME types.
- Limit upload sizes, part counts, decompressed sizes, processing durations, and parser resources.
- Store objects under server-generated keys; buckets/containers must not be public by default, and read access must tie to authorized users or tenants.
- Validate callbacks or URLs invoked by document processing services; never let file contents dictate arbitrary destinations.
- Define deletion, retention, backup, versioning, and replica cleanup when data deletion is requested.

### Data Synchronization and Partners

- Share only necessary fields; classify data and establish the basis for sharing.
- Define mappings, canonical formats, timezones, null semantics, duplicate handling, and versioning.
- Identify the authoritative source of truth when two systems hold conflicting values.
- Inspect service account privileges, token scopes, and tenant boundaries.
- Define handling when partners go offline, return malformed data, send duplicates, or request replays.

## 6. Risk Assessment and Review Depth

Review depth should match the impact if data is misinterpreted or routed to the wrong destination. A practical tiering approach:

| Tier | Indicators | Minimum review |
|---|---|---|
| Low | Low-sensitivity data, simple sinks, no side effects or new boundaries. | Owner self-check via checklist with retained test evidence. |
| Medium | User data, new APIs, new parsers, storage, or external services. | Peer review, data-flow review, negative tests, and access control verification. |
| High | Credentials, sensitive personal data, rich HTML, file processing, server-side URL fetches, shells, or multi-tenant boundaries. | Security reviewer involvement; threat model, integration tests, config checks, and rollout/rollback plan. |
| Critical | Potential for widespread unauthorized access, code execution, major data leaks, or severe financial/business impact. | In-depth review and formal approval per organizational risk procedures prior to release. |

This classification is a starting point. When uncertain, choose the higher review tier until sufficient facts are established. Changes to shared components—such as template engines, sanitizers, API gateways, or serialization libraries—can affect numerous flows and require broader assessment than a single endpoint.

## 7. Required Evidence Before Approval

Reviews must rely on verifiable evidence rather than mere claims of "sanitized" or "tested." Depending on the change, evidence may include:

- Data flow diagrams and lists of sources, sinks, and trust boundaries.
- Schemas or API contracts, content types, size limits, and canonicalization rules.
- Configurations for sanitizers, output encoders, URL allowlists, CORS policies, ACL/IAM rules, or secret scopes.
- Unit tests for validation and canonicalization; integration tests for middleware, parsers, storage, and outbound calls.
- Browser tests for HTML/DOM/URLs and tests through ingress when proxies may normalize requests.
- Negative tests for malformed data, boundary values, duplicate headers, broken multipart requests, redirects, and replays.
- Evidence that logs exclude secrets, audits capture required fields, and retention is configured.
- Rollout plans, feature flags, monitoring, rollbacks, and incident ownership.

Do not attach real payloads or credentials to review tickets. Use synthetic data, harmless fixtures, scrubbed requests, and secret-free configuration captures. Evidence must enable reviewers to verify decisions without creating extra copies of sensitive data.

## 8. Review Workflow and Exception Handling

A streamlined workflow can follow these steps:

1. **Intake:** the proposer documents purpose, sources, destinations, sensitive data, and target release timing.
2. **Triage:** the owner or security champion classifies risk, assigns reviewers, and specifies required evidence.
3. **Design review:** examine data flows, trust boundaries, parsers, sinks, authorization, retention, and failure modes.
4. **Implementation review:** inspect code, configurations, dependencies, secret handling, and tests.
5. **Decision:** record findings, required follow-ups, owners, and deadlines. Approve only when mandatory controls have evidence.
6. **Release verification:** deploy within controlled scope, monitor signals, and confirm rollback readiness.
7. **Post-release:** review logs, alerts, partner errors, and schema shifts; trigger a fresh review whenever data flows or trust boundaries change.

If residual risk must be accepted, exceptions must specify the risk, rationale, blast radius, compensating controls, accountable owner, authorized approver, and expiration date. Never use exceptions to bypass legal requirements or mandatory policies. Upon expiration, bring the system back into compliance or re-review before continuing.

## 9. Release-Blocking Red Flags

Halt the release and route back to the owner or security reviewer if any of the following appear:

- Unknown data sources or unclear which parsers transform the data.
- Untrusted data reaching `innerHTML`, JavaScript source, shell commands, or filesystem paths without proper controls.
- Redirects or server-side fetches permitting user-controlled destinations without allowlists and network controls.
- Integrations relying on shared credentials, overly broad privileges, or lacking rotation/revocation workflows.
- Missing tenant boundaries during reads, writes, exports, replays, or object retrieval.
- Logs, traces, error responses, or DLQs capturing tokens, sensitive payloads, or unnecessary internal details.
- Uploads lacking resource limits, format verification, or error cleanup.
- Tests covering only the happy path while omitting malformed inputs and side effects.
- Missing owner, audit trail, rollback plan, or revocation mechanism if a partner is compromised.

## 10. Pull Request Review Checklist

- [ ] Purpose, owner, data sources, destinations, and trust boundaries are documented.
- [ ] Sensitive data is classified and collected/shared only as strictly needed.
- [ ] Validation, canonicalization, sanitization, and output encoding serve distinct goals in the right order and context.
- [ ] HTML, JavaScript, URLs, JSON, CSV, logs, shells, and filesystems are reviewed against real sinks.
- [ ] APIs or integrations enforce authentication, authorization, schema/version checks, timeouts, retries, and limits.
- [ ] Secrets, tokens, certificates, service identities, and tenant permissions are tightly scoped.
- [ ] Negative tests and integration tests exist for parsers, proxies, browsers, uploads, or outbound requests where relevant.
- [ ] No credentials or sensitive payloads appear in logs, traces, error responses, exports, or DLQs without approved need.
- [ ] Retention, deletion, backup, auditing, and incident handling are defined.
- [ ] Review evidence, approvals, owners, rollout plans, and rollback plans are present.
- [ ] Exceptions (if any) document scope, compensating controls, approvers, and expiration dates.

Security reviews deliver value when they trace data from source to sink and prove every control sits at the right layer. Require data flow diagrams, integration contracts, negative tests, and operational evidence proportional to risk. Whenever outputs or integrations change, re-review parsers, trust boundaries, and every place data may be stored, rendered, or forwarded.
