# Library, Policy Owner, Monitoring, and Audit Checklist

Input/output controls typically rely on multiple libraries and policies: HTTP/JSON/XML parsers, schema validators, URL parsers, canonicalizers, HTML sanitizers, output encoders, upload inspectors, serializers, and structured loggers. A strong library that is outdated, broadly configured, or invoked in the wrong context can still introduce vulnerabilities. A sound policy without an owner, post-change testing, or telemetry can also degrade over time.

The **Library, Policy Owner, Monitoring, and Audit Checklist** provides a lifecycle approach to managing these controls as part of the product. Organizations need visibility into which libraries are used, which policies govern each sink, who holds approval authority, how runtime behavior is monitored, and what evidence proves configurations are enforced. The goal is to keep validation, canonicalization, sanitization, and output encoding context-accurate from development through operations and upgrades.

A checklist does not replace threat modeling, code reviews, or security testing. Instead, it ensures that decisions already made have accountable owners, versions, acceptance criteria, and ongoing auditability.

## 1. Scope of Controls to Manage

First, catalog every component capable of interpreting or transforming untrusted data. The catalog should include direct libraries, transitive dependencies, middleware, gateways, and external services.

| Category | Examples | Risks to Manage |
|---|---|---|
| Protocol/request parser | HTTP server, reverse proxy, multipart parser | Parser differentials, request smuggling, header/body limits |
| Structured data parser | JSON, XML, YAML, CSV parsers | Duplicate keys, entity expansion, type confusion, resource exhaustion |
| Schema validator | JSON Schema, OpenAPI validator, DTO validator | Overly broad schemas, implicit coercion, unknown fields, and nested objects |
| Canonicalization/URL parser | URL APIs, path normalizers, Unicode normalization | Multiple decoding, host confusion, path traversal, inconsistent pre/post-normalization checks |
| HTML sanitizer | DOM-based sanitizer, rich-text policy | XSS, namespace handling, overly broad policies, or parser bugs |
| Output encoder/template engine | HTML, attribute, JavaScript, CSS, URL context encoders | Wrong-context encoding, raw HTML sinks, disabled template auto-escaping |
| File/content inspection | MIME detector, image decoder, antivirus/content scanner | Polyglot files, parser exploits, oversized uploads, active content |
| Serializer/deserializer | JSON, Protobuf, Avro, XML binding | Native object deserialization, polymorphic type loading, schema mismatches |
| Logging/telemetry | Structured logger, redaction filter, CSP report collector | Log injection, secret leakage, report spam, metric cardinality |
| Egress/client library | HTTP client, URL fetcher, webhook dispatcher | SSRF, redirect policies, response parsing, and output leakage |

Do not merely list packages from a manifest. A single library can be invoked in multiple places with different configurations; you must know the actual call sites, contexts, and policies in use.

## 2. Library and Policy Inventory

Every critical security library should have a searchable record. The objective is to answer: which library is used, where, which version, who owns it, and how quickly impact scope can be determined when an advisory is published.

### 2.1. Minimum Inventory Fields

| Field | Information to Record |
|---|---|
| Library/package | Exact package name and ecosystem |
| Version | Pinned version or actual version inside the artifact |
| Dependency path | Direct or transitive; which package pulls it in |
| Purpose | Parse JSON, sanitize HTML, validate URLs, encode output, etc. |
| Call sites | Services, modules, endpoints, workers, or frontend bundles using it |
| Configuration | Policy ID, allowlist, parser options, resource limits |
| Maintainer/support | Upstream project, support status, and advisory channels |
| License | License and distribution/notice terms |
| Owner | Accountable engineering team and policy owner |
| Risk classification | Criticality, data/contexts handled |
| Last review | Date of most recent review and next scheduled review |
| Evidence | SBOM, lockfile, test reports, approvals, or release records |

An SBOM helps identify packages and dependency relationships in an artifact; it does not prove a library is configured safely or that every call site uses it correctly. Combine SBOMs with source searches, runtime inventories, build metadata, and a policy registry.

### 2.2. Track Transitive Dependencies

Vulnerabilities can reside in parsers or utilities pulled in by another library. Therefore, preserve the dependency graph from lockfiles or build artifacts and know the exact versions deployed. Do not inspect only `package.json`, `pom.xml`, or direct declarations; inspect resolved dependencies and packages bundled into images or artifacts.

For frontends, check dependencies bundled into JavaScript and source maps if present. For containers, check runtime packages inside the image. For serverless functions or separately copied artifacts, the inventory must reflect the actual deployed artifact, not just the developer workspace.

### 2.3. Do Not Treat Library Names as Security Proof

A package named "sanitize", "secure", or "validator" does not guarantee suitability for every context. An HTML sanitizer does not replace URL validation; a JSON schema validator does not perform authorization; an HTML encoder does not safely encode JavaScript strings or CSS. The inventory must explicitly state the permitted purpose and contexts.

## 3. Criteria for Selecting and Maintaining Security Libraries

Before introducing a library into a system, evaluate both its technical quality and long-term operational maintainability.

### 3.1. Selection Criteria

- **Right fit:** handles the exact format and context requiring protection; never use one generic filter for multiple distinct grammars.
- **Actively maintained:** clear release cadence, issue handling, security advisories, and patching process.
- **Compliant parser:** adheres to relevant grammars with documented behavior on malformed inputs and edge cases.
- **Secure defaults:** disables external entities, dynamic class loading, unsafe evaluation, or broad coercion unless explicitly needed.
- **Resource limits:** supports bounds on bytes, depth, element counts, timeouts, or streaming where applicable.
- **Compatibility:** supports the product's target runtimes, browsers, frameworks, and platform versions.
- **Testing:** provides test suites, regression cases, fuzzing, or testing evidence proportional to risk.
- **Supply chain:** clear provenance/origin, checksums/signatures where supported by the ecosystem, and auditable dependency graphs.
- **Licensing and operations:** compatible license, adequate documentation, and team capability to upgrade and debug.

Never pick a library solely for benchmark speed or popularity. For HTML sanitizers, parser behavior and resilience against mutation XSS matter far more than a single microbenchmark. For XML parsers, the ability to disable DTDs/external entities and bound expansion are mandatory verification criteria.

### 3.2. Triggers for Re-Evaluation

- Upstream stops releasing or fails to respond to security issues over an extended period.
- A dependency has a CVE/advisory affecting the current version or usage pattern.
- The library requires enabling dangerous options to satisfy a use case.
- Resource limits cannot be enforced or the parser behaves ambiguously on malformed input.
- Licensing changes or becomes incompatible with product distribution.
- Actual deployed packages cannot be identified or builds are not reproducible.
- A safer modern replacement API exists and migration is feasible.

Do not automatically remove every dependency with a CVE without assessing exploitability and call paths; equally, never ignore an advisory simply because no public exploit is known. Document the decision, impact scope, compensating controls, and remediation deadline.

## 4. Policies Need Explicit Owners and Scopes

Security policies should not be unowned configuration files. Every policy must have an owner accountable for its intent, changes, testing, and periodic reviews.

### 4.1. Recommended Roles

| Role | Responsibilities |
|---|---|
| Policy owner | Defines purpose, scope, allowlists, risk tolerance, and acceptance criteria |
| Library maintainer/platform owner | Manages versions, wrappers, default configs, upgrades, and compatibility |
| Service owner | Integrates the proper APIs and ensures all call sites use approved policies |
| Security reviewer | Reviews threat models, exceptions, sensitive changes, and high-impact advisories |
| SRE/operations | Monitors metrics, alerts, incident runbooks, and rollback readiness |
| Product/data owner | Validates business needs, permitted data processing, and retention |
| Auditor/compliance | Verifies evidence, approvals, access logs, and exception expirations |

One individual may hold multiple roles in smaller teams, but it must remain clear who decides, who implements, and who independently reviews high-risk changes.

### 4.2. Context-Scoped Policies, Not Generic Field Names

A policy must specify precisely what data is processed and where. Examples:

- `comment-rich-text-v2`: HTML fragments for comment bodies; specific element/attribute and URL scheme allowlists.
- `profile-url-v1`: URLs used in profiles; dedicated scheme/host and redirect policies.
- `api-create-profile-v3`: request schema for profile creation; field allowlist and unknown-field policy.
- `upload-image-v4`: file types, byte limits, dimension limits, decoder, and storage destination.
- `audit-log-redaction-v2`: permitted log fields, redacted fields, and retention.

Never use a generic `sanitizeInput()` policy for HTML, URLs, SQL, shells, and logs alike. Each parser/sink has its own grammar. Policy names should reflect context so reviewers immediately know what they protect.

### 4.3. Policy Registry

A registry can live as repository config, a policy-management service, or version-controlled documentation. Regardless of format, every policy should capture:

- Immutable policy ID and version.
- Purpose, input format, and output context.
- Allowlists/denylists and canonicalization rules.
- Enforcing library and version.
- Resource limits and failure behavior.
- Owner, reviewer, and approval date.
- Test suite/corpus and latest test results.
- Consuming services and call sites.
- Review date, expiration date, or review triggers.
- Change history and active exceptions.

Illustrative manifest example:

```yaml
policyId: comment-rich-text
version: 2
context: html-fragment
purpose: Render formatted comment content
implementation:
  library: dompurify
  version: "pinned-version-from-lockfile"
rules:
  allowedElements: [p, br, strong, em, ul, ol, li, blockquote, code, a]
  allowedAttributes: [href, title]
  allowedUrlSchemes: [https, mailto]
  allowStyle: false
limits:
  inputBytes: 65536
  outputBytes: 65536
ownership:
  policyOwner: content-platform
  serviceOwner: comments-api
review:
  approvedBy: security-review
  nextReview: "YYYY-MM-DD"
```

This structure is illustrative, not a drop-in configuration for a specific library. Field names and semantics must be validated by adapters; never assume a sanitizer understands every key in a manifest. Never store credentials or user data in policy files.

## 5. Policy Change Management Workflow

Modifying allowlists, parser options, URL schemes, upload limits, or output sinks changes the attack surface. Manage these as security changes with code review and regression testing.

### 5.1. Before Making a Change

1. Describe the use case and rationale for the change.
2. Identify input sources, parsers, canonicalization steps, and output sinks.
3. Identify affected services, endpoints, tenants, or data types.
4. Assess the threat model and potential input privilege escalation.
5. Identify current library/version and active policy.
6. Create test cases for valid, malformed, and adversarial inputs.
7. Document owner, reviewer, rollout plan, and rollback plan.

### 5.2. During Review

- Check whether the change widens allowlists or disables secure defaults.
- Verify encoding/sanitization matches the exact context and final sink.
- Check unknown fields, nested objects, and server-owned fields if schemas change.
- Verify URL parsing occurs after canonicalization without regex/substring shortcuts.
- Check byte/depth/count/time limits and failure behaviors.
- Check transitive dependencies, licenses, and new advisories.
- Run the regression corpus and appropriate unit/integration/browser tests.
- Confirm telemetry is sufficient to detect post-deploy issues.

### 5.3. Rollout and Rollback

For policies affecting user content, consider canary rollouts or per-service deployment. Monitor sanitizer removal rates, parser rejections, response errors, and user-visible regressions. If a change introduces severe defects, roll back to the previous policy version; never disable sanitization/validation entirely to restore service.

If rolling back a policy causes older stored content to be re-rendered under weaker rules, assess stored-data risks separately. You may need to re-sanitize, invalidate caches, or fall back to safe text rendering during remediation.

## 6. Dependency Lifecycle and Supply-Chain Controls

Security libraries must be maintained as production dependencies, not installed once during initial development.

### 6.1. Pinning and Reproducible Builds

- Use lockfiles or equivalent dependency managers to record resolved versions.
- Build in controlled, reproducible environments.
- Avoid unbounded version ranges for sensitive dependencies in production releases.
- Store artifact metadata and SBOMs linked to release/build IDs.
- Verify packages originate from trusted registries/sources; restrict publish rights for internal packages.
- Review install scripts and lifecycle hooks if packages can execute code during builds.

Pinning versions does not mean freezing old versions forever. Maintain an update cadence and emergency patching workflow. Stale lockfiles can retain exploitable parsers.

### 6.2. Vulnerability Monitoring

Scan dependencies at multiple stages:

- Pull requests or merges to catch newly added dependencies and known advisories.
- Build/release pipelines to inspect actual artifacts.
- Periodically post-deployment since advisories can be disclosed after release.
- Upon urgent security advisories or suspected package compromises.

Triage advisories by affected version, deployed components, call sites, input exposure, and exploitability. Record decisions to upgrade, work around, mitigate, or accept time-bound risk.

### 6.3. Parser/Sanitizer Upgrades Require Regression Testing

Newer parser versions can alter error recovery, canonicalization, or serialization. After upgrading:

- Run the saved malformed and adversarial test corpus.
- Compare output/DOM or parse trees before and after.
- Test duplicate keys, namespaces, URL schemes, and malformed encodings.
- Run browser tests for sanitizers and output sinks.
- Verify performance/resource limits with large inputs in lab boundaries.
- Check backward compatibility and previously stored data.

Never assume a higher version number is automatically safer. Read release notes/advisories and verify live configuration behavior.

## 7. Application Integration Controls

Libraries are effective only when invoked properly. Use centralized wrappers or service APIs rather than letting every controller craft its own configuration.

### 7.1. Purpose-Built Wrappers

Internal API examples:

```ts
sanitizeCommentHtml(untrustedHtml)
validateProfileUrl(rawUrl)
parseCreateProfileRequest(rawBody)
encodeHtmlText(value)
redactAuditFields(event)
```

These functions express concrete contexts and policies. Avoid generic APIs such as `sanitize(value, mode)` where `mode` can be picked arbitrarily or obscures the output sink. Wrappers must call maintained libraries, have tests, and prohibit callers from disabling controls via arbitrary flags.

### 7.2. Prevent Policy Bypasses

Audit for patterns such as:

- `innerHTML`, `dangerouslySetInnerHTML`, raw/safe template helpers.
- SQL string concatenation or shell command construction.
- `new URL()`/redirects/fetches targeting user-supplied URLs.
- Native object deserialization or polymorphic class instantiation from payloads.
- File uploads saved directly into public web roots.
- Loggers recording raw exceptions/bodies/headers.

Source searches locate call sites, but semantic review is required because function names do not reveal full data flows. Static analysis/SAST can help find sources and sinks; findings must be verified by context.

### 7.3. Failure Behavior Must Fail Closed at Critical Boundaries

If a sanitizer, parser, or schema validator errors or times out, never silently pass raw input to a renderer. If a URL policy fails to parse a URL, reject it. If file inspection cannot complete, keep the file quarantined or reject it per workflow. If logger redaction fails, never fall back to logging sensitive payloads. Every failure mode must be documented with appropriate status codes and telemetry.

Do not blindly apply "fail closed" to every auxiliary feature. For example, a temporarily unavailable telemetry backend may require bounded buffering or policy-based dropping; however, validation must never be skipped to allow dangerous input through.

## 8. Monitoring for Libraries and Policies

Monitor both technical health and policy effectiveness. A library can remain operational while policies widen, new call sites bypass wrappers, or parser errors spike post-deploy.

### 8.1. Recommended Metrics

| Metric/Event | Meaning | Bounded Dimensions |
|---|---|---|
| `input_validation_rejected_total` | Requests rejected by schema/validation | Service, route, schema version, error category |
| `parser_errors_total` | Inputs rejected by parsers | Parser type, error code, component |
| `sanitizer_filtered_total` | Elements/attributes/URLs stripped by sanitizer | Policy ID/version, category, service |
| `unsafe_sink_attempt_total` | Attempts to reach untrusted sinks or Trusted Types violations | Component, sink category, release |
| `upload_inspection_rejected_total` | Files rejected/quarantined | File category, reason, service |
| `dependency_version_info` | Actual library versions running | Service, package, version (finite set per release) |
| `policy_change_total` | Policies modified/deployed | Policy ID, version, change type |
| `redaction_failure_total` | Redaction/serialization failures | Logger, service, error category |

Never put request IDs, raw URLs, usernames, emails, filenames, or payloads into metric labels. Use access-controlled events/logs for investigative detail; metric labels must remain bounded in cardinality.

### 8.2. Baselines and Alerting

Establish baselines by service, route, client version, and release. Example alerts to consider:

- Sudden spike in parser errors after a gateway or parser upgrade.
- Sanitizer suddenly stripping significantly more URLs/attributes after a policy change.
- Trusted Types violations appearing in a new component.
- Unusual spikes in upload quarantines by file type or endpoint.
- A service deploying a library version outside the approved catalog.
- Policy changes occurring without an approval/audit record.
- Redaction or structured logging errors causing dropped events or risking raw data writes.

Thresholds must reflect traffic patterns and risk levels. A high sanitizer filtering rate might reflect users submitting invalid content, a new editor release, or active probing; correlate route, source class, release, and handling outcome.

### 8.3. Health Checks and Drift Detection

Periodically compare live runtime/configurations against the policy registry:

- Do running library versions match the artifact/SBOM?
- Are active service policy IDs/versions in the approved catalog?
- Are any call sites calling raw APIs instead of centralized wrappers?
- Are any response headers/security configs missing after deployment?
- Were source maps, debug files, or internal artifacts exposed in public deployments?
- Are any expired exceptions still active?

Drift detection must generate findings with owners, severity, and remediation deadlines. Never merely send summary emails that no one owns.

## 9. Audit Trail and Evidence

Auditing answers who changed a policy/library, what changed, why, who approved it, and which release carried it into production.

### 9.1. Auditable Events

- Adding, removing, or upgrading security libraries.
- Modifying allowlists, parser options, schemas, sanitizers, or output encoding policies.
- Modifying CORS/CSP/referrer/header policies affecting browser boundaries.
- Modifying upload limits, content inspection, or quarantine workflows.
- Disabling security controls, granting exceptions, or enabling compatibility modes.
- Modifying access permissions for policy registries, artifact stores, logs, or source maps.
- Triaging security advisories, risk acceptances, incidents, and remediations.
- Running re-sanitization jobs or stored-data migrations.

### 9.2. Audit Record Contents

A change record should contain:

| Field | Purpose |
|---|---|
| Actor | User/service executing the change, from an authenticated identity |
| Action | Create/update/approve/revoke/exception/upgrade |
| Target | Policy ID, package, service, or environment |
| Before/after version | Precisely identifies old and new configurations |
| Reason/change ticket | Business justification and link to review/issue |
| Approver | Authorized reviewer per workflow |
| Timestamp | UTC timestamp from a trusted clock |
| Release/build ID | Artifact containing the change |
| Test evidence | Results of regression/security tests and compatibility checks |
| Exception/expiry | Exception scope, risk owner, and expiration date if applicable |

Never write secrets, raw inputs, or file contents into audit records. Where integrity assurance is needed, use access-controlled, append-only/WORM, or tamper-evident storage while also governing deletion, retention, and read access.

### 9.3. Separate Audit Logs from Debug Logs

Debug logs often have high volume, short retention, and filtered diagnostic details. Audit records require stable semantics, separate read/write permissions, and immunity to drops in normal log pipelines. Never share a single plain text file for both purposes.

An audit trail is also not a dumping ground for full payloads "just in case." Store only metadata necessary for accountability and investigation; sensitive payloads require a separate evidence workflow with approvals and retention limits.

## 10. Exception and Risk Acceptance Management

Some legacy integrations cannot immediately upgrade a parser or must temporarily retain an older format. Exceptions must be tightly controlled so they never become permanent bypasses.

Every exception requires:

- Description of the unmet control and business rationale.
- Explicit scope: service, endpoint, data type, environment, and traffic sources.
- Threat/risk assessment and compensating controls.
- Authorized risk owner accepting the risk.
- Security reviewer and approval timestamp.
- Expiration date, remediation milestones, and accountable owner.
- Dedicated monitoring to detect usage exceeding approved scope.
- Early-revocation conditions if new exploits/advisories emerge or the threat model changes.

Never permit indefinite exceptions or system-wide wildcards when only a single legacy endpoint requires one. Upon expiration, systems should alert and revert to the secure baseline per agreed procedure.

## 11. Handling Library Advisories or Incidents

When a CVE, security advisory, or suspected library compromise occurs:

1. Identify affected packages/versions via SBOMs, lockfiles, and running artifacts.
2. Locate all affected services, images, bundles, functions, and call sites.
3. Read the advisory to understand exploitation preconditions, input sources, parser modes, and affected versions.
4. Determine whether untrusted data can reach that component.
5. Assess exposure and apply interim mitigations such as disabling features, tightening parser options, bounding inputs, or isolating endpoints.
6. Upgrade to a patched release or replace the library via the build/review pipeline.
7. Run the regression corpus, integration/browser tests, and performance checks.
8. Deploy via canary while monitoring parser errors, response errors, sanitizer events, and resource usage.
9. Update inventories, SBOMs, policy registries, and audit records.
10. If disclosure or compromise is possible, rotate secrets, revoke credentials, and handle data per the incident plan.

Never merely bump a version while skipping configuration migration checks. A new release can alter defaults or APIs; policies must be re-verified after upgrading.

## 12. Periodic Reviews and Audit Evidence

Review frequency depends on risk, rate of change, and component exposure. A sample schedule:

| Suggested Cadence | Activities |
|---|---|
| Every pull request | Review dependency diffs, policy changes, schemas, and security tests |
| Every build/release | Generate SBOM, scan advisories, verify artifact and policy versions |
| Weekly or per advisory feed | Triage new vulnerabilities and affected packages |
| Monthly | Review expiring exceptions, drift, and alert health |
| Quarterly | Owners attest inventories, policy scopes, library support, and access rights |
| Post-incident/major upgrade | Re-review threat models, regression corpus, runbooks, and policy owners |

This schedule is a reference baseline. High-risk systems or those processing public inputs may require shorter cycles. Audits should verify actual evidence from releases and runtime rather than merely checking that documents were filled out.

## 13. Phased Deployment Checklist

### 13.1. Before Development

- [ ] Input sources, parsers, transformations, and output sinks are identified.
- [ ] Libraries are chosen for the exact grammar/context and have upstream support.
- [ ] Licenses, dependency graphs, advisories, and distribution sources are verified.
- [ ] Policy owner, service owner, and security reviewer are assigned.
- [ ] Policy ID/version, allowlists, resource limits, and failure behaviors are defined.
- [ ] Validation, canonicalization, sanitization, encoding, and authorization are clearly separated.

### 13.2. During Development

- [ ] Code invokes context-specific wrappers/APIs instead of generic helpers without defined sinks.
- [ ] Request DTOs/schemas never bind directly into entities or server-owned fields.
- [ ] Parsers do not enable unnecessary external entities, dynamic class loading, or unsafe deserialization.
- [ ] HTML sanitizers use parser-based allowlists; URLs have dedicated policies.
- [ ] Output encoding matches context; raw HTML sinks are restricted and reviewed.
- [ ] File uploads enforce byte/type/content inspection, quarantine, and storage policies.
- [ ] Log/telemetry redaction is applied prior to writing or forwarding.
- [ ] Malformed input, boundary, regression, and appropriate integration/browser tests exist.

### 13.3. Before Release

- [ ] Lockfiles, SBOMs, and artifact versions are generated and archived.
- [ ] Dependency scans have no unresolved findings or have valid, unexpired risk acceptances.
- [ ] Policy registry matches the versions/configurations inside the artifact.
- [ ] Review approvals and audit metadata are complete.
- [ ] Parser/sanitizer/encoder regression tests pass.
- [ ] Monitoring, dashboards, alerts, and runbooks are verified.
- [ ] Canary/rollback plans have owners and stop criteria.
- [ ] Public artifacts contain no unintended source maps, debug files, or secrets.

### 13.4. Post-Release and in Operations

- [ ] Monitor parser rejections, response errors, sanitizer filtering, and unsafe sink signals.
- [ ] Monitor dependency advisories and runtime version drift.
- [ ] Review exceptions, owners, and expirations on schedule.
- [ ] Audit policy changes, library upgrades, access changes, and incident responses.
- [ ] Verify telemetry retention/redaction and access permissions.
- [ ] Run regressions after parser/library upgrades or policy changes.
- [ ] Update inventories/SBOMs/policy registries when services or call sites change.

## 14. Common Governance Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Maintaining only a package list | Unknown call sites, configs, or owners | Inventory linked to libraries, policies, services, and runtime |
| Using one sanitizer across all contexts | Wrong grammar/sink encoding or sanitization | Separate policies for HTML, URL, JSON, shell, logs, and files |
| No policy owner | Allowlist changes lack accountability | Assign owners, reviewers, and review schedules |
| Broad version ranges or no lockfiles | Inconsistent builds; hard to identify affected artifacts | Pin/lock versions, SBOMs, and reproducible builds |
| Ignoring transitive dependencies | CVEs in underlying parsers go undetected | Scan full dependency graphs and live artifacts |
| Upgrading without regression tests | Parser behavior shifts, introducing bypasses or breakage | Run corpus and integration tests post-upgrade |
| Non-expiring exceptions | Temporary bypasses become permanent | Approvals, compensating controls, expiry dates, and alerts |
| Keeping only debug logs | Lack of accountability for who changed policies | Independent, tamper-evident audit trail |
| Logging raw input for debugging | Telemetry becomes a data-leak vector | Category/error codes, redaction, and controlled evidence workflows |
| Failing to monitor runtime drift | Production runs unreviewed configs/versions | Drift detection and release attestation |
| Treating SBOMs as security certification | Does not prove proper configuration or call sites | Combine SBOMs, source reviews, tests, and runtime monitoring |

## 15. Audit Checklist for Reviewers

Reviewers or auditors can sample services/policies and verify:

1. Inventories match actual dependencies in artifacts and runtime.
2. Every critical parser/sanitizer/encoder has a documented purpose and context.
3. Policies have owners, versions, approvals, and review dates.
4. Call sites invoke approved wrappers/policies with no uncatalogued bypasses.
5. Dependency advisories are triaged with remediation evidence or unexpired exceptions.
6. Regression tests cover malformed inputs, boundaries, and relevant browser/parser behaviors.
7. Metrics/alerts have owners, baselines, runbooks, and no sensitive data.
8. Audit trails record actor, action, before/after state, approvals, and release IDs.
9. Exceptions define scope, risk owner, compensating controls, and expiration.
10. Library/policy incident workflows cover finding affected artifacts, patching, rolling back, and rotating secrets when needed.

Audit outcomes should record findings, severity, evidence, owner, and due date. If a control cannot be verified, mark it as lacking evidence rather than defaulting to pass.

## 16. Operational Conclusion

Libraries, policies, owners, monitoring, and auditing form a continuous lifecycle. Inventories identify which components process data; policy registries specify context-specific handling; owners remain accountable for changes; dependency lifecycles keep libraries patched; monitoring detects drift and anomalies; and auditing provides proof of decisions and enforcement.

Never treat an installed package, a signed checklist, or a green dashboard as sole proof that input/output security is sound. Verify live artifacts and call sites, keep policies small and versioned, test after every change, constrain telemetry, and require every exception to carry an owner and an expiration date. This approach ensures untrusted-data controls remain accurate throughout development and operations.
