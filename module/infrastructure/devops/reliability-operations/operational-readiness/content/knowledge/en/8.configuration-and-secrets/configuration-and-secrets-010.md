# Preventing Secret Leaks via Logs, Diagnostic Screens, and Packaging Artifacts

A secret can be well protected inside a secret manager yet still leak when an application logs requests, an engineer screenshots a config page, a pipeline prints environment variables, or a Docker image retains a credential file in an earlier layer. These copies often outlive the original incident: logs ship to multiple backends, screenshots attach to tickets, artifacts live in registries, and support bundles are sent to vendors.

In `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, configuration and secrets management must span the entire usage lifecycle and diagnostic data handling. ORR must verify that teams know which data must stay confidential, which channels can accidentally capture it, how to prevent logging or bundling it, how to test redaction filters, and how to respond if a secret surfaces. The goal is keeping logs, diagnostic screens, and packaging artifacts operationally useful without turning them into credential or sensitive-data stores.

## 1. Identifying secrets and sensitive data

A secret is information a person or system can use to authenticate, authorize, decrypt, sign, or access resources. If exposed, secrets let outsiders impersonate workloads, read data, alter infrastructure, or execute transactions.

Common types:

- Passwords, database credentials, and connection strings containing usernames/passwords.
- API keys, access tokens, refresh tokens, bearer tokens, and session cookies.
- Private keys, signing keys, SSH keys, certificates bundled with private keys, and encryption keys.
- Cloud credentials, service account keys, kubeconfigs with tokens, or client certificates.
- Webhook secrets, signing secrets, OAuth client secrets, and third-party provider credentials.
- Recovery codes, bootstrap tokens, temporary passwords, and emergency credentials.
- URLs containing userinfo, tokens in query strings, or pre-signed access paths.

Some data is not an authentication secret yet still requires protection: personal data, payment details, business payloads, customer identifiers, internal addresses, network topology, vulnerability details, and customer support data. Logs and diagnostic packages can contain both secrets and sensitive data simultaneously, so classification policies must cover both.

### Classifying by consequence of exposure

| Group | Examples | Potential consequence |
|---|---|---|
| High-privilege secrets | Cloud admin keys, signing keys, database owner credentials | Broad privilege escalation, reading/altering data, or forging signatures |
| Workload secrets | API tokens, service account credentials, webhook secrets | Service impersonation, API access, or unauthorized requests |
| Session secrets | Session cookies, refresh tokens, temporary access tokens | Hijacking user or workload sessions within token lifetimes |
| Sensitive business data | Transaction payloads, personal info, payment data | Privacy, contractual, or regulatory compliance violations |
| Internal operational data | Hostnames, topology, admin endpoints, stack traces | Aids reconnaissance, exploitation, or attack expansion |

Never assume an expired token is harmless immediately. Tokens may remain valid in other systems, be exchanged for fresh credentials, or expose configuration patterns and internal identities. Whenever secret exposure is suspected, follow incident and rotation workflows rather than assuming the value no longer matters.

## 2. Channels prone to leaking secrets

Secrets can appear anywhere runtime data is recorded, displayed, copied, or persisted. Inventory channels based on how the application is built, deployed, supported, and packaged.

| Channel | Leak examples | Why easily missed |
|---|---|---|
| Application logs | Authorization headers, cookies, request bodies, SQL with sensitive parameters | Logs generate automatically across many layers |
| Access logs / gateways | Query strings with tokens, pre-signed URLs, auth headers | Middleware or proxies log requests before the app processes them |
| Traces / APM | Span attributes, baggage, exceptions, captured requests/responses | Agents auto-collect data invisible to app teams |
| Metrics / labels | Tokens or emails placed in labels, high-cardinality identifiers | Labels persist long-term and replicate across backends |
| Exceptions / crash dumps | Objects holding credentials, environments, memory, request context | Dumps capture in-memory data at failure time |
| Diagnostic screens | Environment/config pages, debug endpoints, admin consoles | May render resolved values rather than variable names |
| Terminals / shells | `printenv`, `set -x`, command history, process arguments | Content appears on screen, transcripts, or session audits |
| CI/CD outputs | Build logs, test reports, deploy outputs, masked variables | Masking misses transformed variants of secrets |
| Screenshots / recordings | Dashboards, consoles, DevTools, tickets, or meetings | Images easily get downloaded, forwarded, and stored outside origin systems |
| Support bundles | Config dumps, log archives, heap dumps, thread dumps | Bundles sweep data from multiple directories and services |
| Artifacts / packages | `.env`, kubeconfigs, private keys, rendered manifests, build caches | Files deleted later may remain in layers or archives |
| Registries / caches | Container layers, package caches, CI caches, artifact retention | Other users or pipelines can pull older copies |

Assessments must cover data generated by the application as well as data collected by platforms, agents, deployment tools, or operators. An application refraining from logging tokens is insufficient if reverse proxies, APM agents, or diagnostic commands still record them.

## 3. Design principle: do not collect secrets unnecessarily

Redaction matters, yet a stronger measure is keeping secrets out of diagnostic data from the start. Once a log or screenshot is created, purging every copy is difficult because data gets forwarded, backed up, or indexed.

Apply these principles:

1. **Never log secrets directly:** never log passwords, tokens, private keys, cookies, authorization headers, or resolved secret values.
2. **Prefer allowlists:** log only fields verified safe; avoid dumping entire objects and trying to scrub sensitive fields afterward.
3. **Minimize data:** collect only what diagnostics require; avoid logging full requests/responses or dumping full environments.
4. **Use surrogate identifiers:** use request IDs, trace IDs, or non-privileged reference IDs instead of tokens or sensitive identifiers.
5. **Restrict access and retention:** apply appropriate read permissions, defined retention, and audits to logs, traces, images, and artifacts.
6. **Inspect before sharing:** redact and review support bundles, screenshots, test reports, and artifacts before external sharing.
7. **Test with synthetic data:** use identifiable canary/test secrets—never production credentials—to verify redaction.

Redaction is an added layer of defense. It does not replace secure logging design, access controls, and incident response when data actually leaks.

## 4. Logging safely

Logs should focus on events, state, and data sufficient for investigation. A good log record tells what happened, when, in which component, and links related requests via reference IDs. It does not need credentials or full message payloads.

### Selecting log fields via allowlist

For example, for a payment request, useful fields might include:

| Field | Log it? | Safe logging approach |
|---|---|---|
| Timestamp | Yes | Standardized format with explicit timezone |
| Request/trace ID | Yes | Random ID or non-privileged correlation identifier |
| Service and operation | Yes | Service name, route template, or operation code |
| HTTP status / error class | Yes | Status code and normalized error category |
| Duration | Yes | Processing time in uniform units |
| Dependency name | Yes | Logical name, avoiding credentials in endpoints |
| User identifier | Per policy | Pseudonymized ID or de-identified value |
| Request body | Usually no | Log only classified allowlisted fields |
| Authorization / Cookie | No | Omit completely |
| Password / API key / private key | No | Never log at any log level |
| Full connection string | No | Log datasource name or connection pool ID |
| Query string | Not by default | Strip or keep only permitted non-sensitive parameters |

Avoid "log everything then blacklist a few field names" rules. Request schema changes can introduce new sensitive fields unknown to filters. Allowlists prevent new fields from automatically entering logs.

### Structured logging and error data

Structured logging makes allowed fields explicit and machine-verifiable. Example of a safe log entry:

~~~json
{
  "timestamp": "2026-12-01T09:15:30Z",
  "level": "ERROR",
  "service": "order-api",
  "operation": "create-order",
  "request_id": "req-8f3c2a",
  "dependency": "payment-provider",
  "error_code": "DEPENDENCY_TIMEOUT",
  "duration_ms": 1800,
  "retry_count": 1
}
~~~

Never put access tokens, session cookies, raw payloads, or connection strings in log entries. When investigating a transaction, use the request ID or classified transaction ID to inspect data inside dedicated access-controlled systems.

Exceptions can embed URLs, queries, headers, SQL parameters, or object dumps. Never assume exception messages, `toString()`, or stack traces are always safe. Normalize errors to safe codes and messages; log stack traces only where access permissions and retention are appropriate, after confirming frameworks do not embed secrets inside messages.

### Access logs, proxies, and query strings

Web servers, API gateways, ingresses, and reverse proxies can log full URLs. Putting tokens or signatures into query strings exposes them in access logs, browser history, analytics, and referrers. Avoid credentials in URLs. Use appropriate headers and configure access logs to record route templates or paths stripped of sensitive parameters.

For pre-signed URLs or links carrying temporary tokens, treat the entire URL as a secret throughout its validity window. Do not paste them into tickets or chats; if referencing is needed, generate a non-privileged transaction ID.

### Debug and SQL logs

Debug logging typically increases verbosity and may capture requests/responses, objects, SQL bind parameters, or resolved configurations. Never enable global debug logging in production just for quick troubleshooting. If elevated logging is needed:

- Restrict by service, component, duration, and request scope.
- Keep the production-safe log schema.
- Disable unnecessary body/header capture.
- Verify log sink access permissions and retention.
- Enforce automatic expiration or assign an owner to turn it off.
- Record the change per production workflows.

SQL logs can expose emails, account numbers, tokens, or business values. Prefer query fingerprints, operation names, durations, and affected row counts; avoid logging bind values unless specifically approved.

## 5. Traces, APM, metrics, and telemetry

Observability agents can automatically capture data beyond what teams write in application logs. Distributed traces, error trackers, and APMs may capture headers, URLs, request bodies, SQL statements, exception local variables, or baggage. Inspect actual configurations of agents, exporters, and backends.

### Trace and span attributes

Attach only diagnostically valuable attributes free of secrets to spans. Fields like `http.route`, `http.request.method`, `http.response.status_code`, normalized `server.address`, and service name are typically useful. Avoid storing:

- `Authorization`, `Cookie`, `Set-Cookie`, or token headers.
- Full URLs with token-bearing query strings.
- Unclassified request/response bodies.
- Database connection strings or sensitive bind parameters.
- Secrets inside baggage or custom span attributes.

Baggage propagates across multiple services. A sensitive value added at an upstream service can appear in traces across the entire call chain. Propagate only correlation IDs and non-sensitive attributes; cap sizes and validate allowed keys.

### Metrics and labels

Metric labels are stored long-term and replicated across systems. Never put tokens, emails, session IDs, customer names, or raw URLs in labels. Beyond leak risk, per-request unique values explode cardinality, driving up memory usage and costs.

Prefer bounded-value labels like service, environment, route template, status class, and dependency name. To inspect a specific request, trace IDs belong in controlled logs/traces, never in metric labels.

### Checking agent configurations

During ORR, reviewers should inspect:

- Auto-instrumentation and request/response capture configs.
- Allowed or stripped header lists.
- Scrubbing rules for exceptions, SQL statements, and span attributes.
- Sampling, retention, access permissions, and data residency.
- Exporter, collector, and vendor forwarding configurations.
- Test results using synthetic canary secrets.

Do not inspect only initial config files. Agents can also be configured via environment variables, remote config, or admin dashboards; verify effective active settings.

## 6. Diagnostic screens, admin consoles, and terminals

Diagnostic screens accelerate troubleshooting yet often hold broad access and render resolved runtime values. A configuration page can inadvertently reveal passwords, tokens, private endpoints, or environment variables. Design these interfaces under least-display principles.

### Diagnostic endpoints and pages

Review endpoints such as environment/config dumps, debug pages, actuator endpoints, admin consoles, or request context viewers:

- Enable only endpoints genuinely needed for operations.
- Require strong authentication and role-based authorization.
- Never return resolved secret values; show only reference names or present/absent status.
- Never display environment variables, system properties, credentials, or tokens.
- Restrict network access, log audits, and apply rate limits.
- Disable unnecessary debug routes and diagnostic dumps in production.
- Require approvals and auto-expiration timers for temporarily enabled diagnostics.

Examples of safe display:

| Unsafe | Replace with |
|---|---|
| `DB_PASSWORD = actual value` | `DB_PASSWORD: configured (value hidden)` |
| `PAYMENT_TOKEN = actual value` | `PAYMENT_TOKEN: present; source=secret-manager` |
| Full connection string | `datasource=orders-primary; connection=available` |
| PEM private key contents | `signing-key: key-id=orders-signing-v3; status=available` |

Avoid static asterisk masking paired with a "show value" toggle accessible to general roles. If an operational task genuinely requires reading a secret, use controlled, audited, time-bounded secret manager access workflows rather than exposing secrets in shared dashboards.

### Terminals and diagnostic commands

The following commands can expose secrets when run inside recorded terminal sessions:

- `printenv`, `env`, `set`, or commands listing all environment variables.
- Shell tracing like `set -x` printing expanded values into transcripts.
- Commands passing credentials directly as CLI arguments, landing in shell history, process lists, or audit logs.
- `curl -v` or HTTP debug tools printing authentication headers.
- `kubectl describe`, manifest rendering, or config dump commands displaying secrets.
- Commands printing full `.env`, kubeconfig, credential, or resolved config files.

During diagnostics, query only necessary fields and avoid printing values. Use secret references, presence statuses, versions, key IDs, or authentication test outcomes instead of secret contents. Pass credentials via tool-supported secret stores or secure file descriptors; never put literal secrets into recorded commands.

### Screenshots and screen sharing

Before capturing or sharing screens:

1. Close unrelated tabs, windows, and terminals.
2. Check URLs, query strings, headers, cookies, consoles, notifications, and autocomplete suggestions.
3. Redact sensitive information directly on a copy prepared for sharing; do not rely on sloppy cropping if the original image remains attached.
4. Confirm recipients, storage channels, and access permissions.
5. Keep only the screen region needed to explain the issue.
6. Never post screenshots containing secrets in public tickets, broad group chats, or training docs.

Blurring or drawing rectangles in an editor may fail to scrub underlying data if layers or metadata remain. Export a flattened copy, re-inspect the final image, and delete unneeded drafts per retention policy. If a secret appeared in a shared capture, treat it as a leak incident and rotate it.

## 7. Crash dumps, heap dumps, and support bundles

Crash dumps and heap dumps can capture part or all of a process's memory state. Because credentials are often loaded into memory for use, dumps can contain tokens, passwords, private keys, request payloads, and session data. Thread dumps contain less data, yet stacks, thread names, local contexts, or attached logs can still leak information.

Support bundles may collect:

- Application and operating system logs.
- Configuration files, environment variables, or rendered manifests.
- Heap/core dumps, thread dumps, and process metadata.
- Kubernetes describes, events, secret references, or ConfigMaps.
- Network traces, packet captures, browser HAR files, and HTTP transcripts.
- Package lists, artifact manifests, caches, and temporary files.

Before generating a bundle, specify the exact files and fields collected. Prefer bundles built from allowlists and tested filters. Never collect heap/core dumps by default; generate them only when needed, with approval and protected storage.

### Creating and sharing support bundles

1. Record purpose, requester, system, and investigation timeframe.
2. Select the minimal dataset; strip credential files and unrelated payloads.
3. Run scrubbing/redaction on a copy, preserving originals and audit logs separately per policy.
4. Scan for secrets with appropriate tooling and manually inspect high-risk fields.
5. Verify the archive contains no hidden files, temp files, metadata, or unscrubbed duplicates.
6. Encrypt the bundle, restrict recipients, use approved file transfer channels, and set access expiration.
7. Log recipients, purpose, share timestamp, and deletion date.

Never send bundles over email or public file-sharing services merely because files are large. When sharing with a vendor, verify official support channels, data processing terms, and access permissions beforehand.

## 8. Preventing secrets from entering container images and release packages

A secret added to an image and deleted in a subsequent layer remains recoverable from the earlier layer. Likewise, files removed from the final working directory may survive in build caches, artifact archives, or intermediate packages.

### Leak vectors during builds

| Source | Example | Risk |
|---|---|---|
| Dockerfile `ARG` / `ENV` | Passing tokens or passwords via build args or image env | Can surface in image metadata, history, or configuration |
| Build layers | `COPY .env` followed by `RUN rm .env` in a later layer | Earlier layer still holds file contents |
| Build context | `.env`, `.git`, kubeconfig, private keys sitting in build folder | Files may ship to builders or get copied into images |
| Package archives | Credentials, production configs, dumps, or temp files bundled | Anyone downloading the package can read the data |
| Rendered manifests | Literal secrets rendered into YAML or Helm outputs | CI artifacts and logs may retain values |
| Build caches | Secrets or temp files used during build steps | Caches may be shared across jobs or runners |
| CI artifacts | Test reports, debug archives, `.env`, verbose logs | Artifact retention broadens who can read them |
| Source maps / debug symbols | Internal source, URLs, or build vars carrying sensitive info | Release bundles expose unnecessary information |

### Docker builds and secret mounts

Never pass credentials via Dockerfile `ARG` or `ENV`. With BuildKit, use secret mounts for build steps needing secrets; mounts are not persisted in image layers when used properly. Still verify build commands do not copy or print secret contents to files, stdout, or caches.

Illustrative example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=package_token \
    fetch-private-dependency --token-file /run/secrets/package_token
~~~

The `fetch-private-dependency` command here illustrates a tool capable of reading a token from a mounted file. If a tool only accepts tokens via arguments or logs tokens, pick another authentication method or configure the tool to suppress values. Never print mounted secret files to test them.

### Build context and `.dockerignore`

Include only necessary files in the build context. A `.dockerignore` can exclude commonly unneeded files:

~~~text
.git
.env
.env.*
*.pem
*.key
*.p12
*.pfx
kubeconfig*
secrets/
tmp/
support-bundle/
~~~

Tailor the list to each repository; avoid broad negation rules that accidentally pull protected files back into the context. `.dockerignore` lowers the chance of shipping files to builders, yet does not replace reviewing Dockerfiles, build scripts, and final artifacts.

### Inspecting images and packages post-build

Before release:

- Scan container image filesystems and layers with secret detection tools.
- Inspect image history, config metadata, and environment variables.
- List package/archive contents and check for config files, keys, dumps, logs, or `.env`.
- Check whether build caches and CI artifacts are accessible to other jobs.
- Confirm images contain no runtime credentials; fetch secrets at runtime via workload identity or a secret manager.
- Verify registry access, retention, tag immutability, and procedures to purge exposed artifacts.

Never scan only the final container filesystem. Secrets can linger in prior layers, metadata, history, caches, or build logs. Once an image is pushed, pushing a newer image does not erase the older tag from registries, mirrors, or machines that pulled it; handle existing copies per incident procedures.

## 9. Proper redaction and masking

Redaction removes or replaces sensitive data prior to storage or sharing. Masking reveals a partial segment or placeholder symbols. For authentication secrets, prefer storing nothing at all; partial masking is appropriate only when exposed portions cannot help recover or use the secret.

### Redact at the source and verify across layers

Enforce controls across:

1. **Application:** avoid logging sensitive fields, normalize exceptions, and apply schema allowlists.
2. **Middleware/proxy:** strip unnecessary headers, cookies, query parameters, and body captures.
3. **Telemetry agent/collector:** scrub attributes, spans, events, and exceptions before export.
4. **Log/trace backend:** enforce access controls, retention, detection, and sharing policies.
5. **Export/bundle:** scan and perform a final review before downloading or sending.

Backend redaction cannot delete copies already exported upstream. Whenever possible, filter data before it leaves the process or trust boundary. Downstream layers act as defense-in-depth if applications or agents miss something.

### Do not rely on naive regexes

Secrets can appear URL-encoded, Base64-encoded, JSON-escaped, mixed-case, split across lines, or embedded in exception messages. A filter matching only `password=` misses header tokens, connection strings, or private keys.

Combine:

- Classified field names and data sources.
- Pattern detection for common tokens/credentials.
- Secret scanning with suitable entropy or fingerprinting checks.
- Allowlists for safe fields.
- Manual review for high-sensitivity datasets.
- Synthetic canary secrets proving filters detect and strip them properly.

Do not hand-roll complex regexes and treat them as the sole control. Use maintained libraries or tools, test against realistic encodings, and track false negatives.

If a scrubber or redaction pipeline breaks, never fall back to storing raw payloads. Drop or quarantine records inside tightly restricted storage, trigger alerts, and preserve non-sensitive metadata for investigation; fix the filter before re-enabling collection.

### Testing redaction

In a test environment, generate synthetic canary values mimicking credential formats without holding real privileges. Route them through logs, traces, exceptions, diagnostic endpoints, support bundles, and build pipelines. Then verify:

- Does the canary value appear in raw output or final storage?
- Are copies left in stdout, stderr, CI transcripts, or caches?
- Do filters handle required encoding/escaping variants?
- Does a redaction failure cause sensitive data to be saved intact?
- Who receives alerts when secret scanners flag a match?

Tests must avoid printing canaries to consoles or out-of-scope test logs; when testing scanners, keep fixtures inside isolated, access-controlled environments.

## 10. Access permissions, retention, and sharing

Even logs stripped of secrets can still contain business data or internal details. Protect storage locations and sharing paths.

### Least-privilege access

- Authorize by role and job need; never grant all staff default read access to production logs.
- Separate permissions for viewing logs, downloading dumps, building support bundles, and external sharing.
- Enforce SSO/MFA, access auditing, and periodic permission reviews.
- Restrict vendor permissions and time-bound support access.
- Encrypt data in transit and at rest.
- Protect download links with authentication, expiration, and recipient limits.

### Retention and deletion

Set retention per operational need, compliance obligations, and data classification. Never retain debug logs, dumps, or support bundles indefinitely. Account for copies in backups, caches, exports, and downstream systems. When deletion is required by request or incident, follow organizational archival and legal procedures rather than merely deleting files from a working directory.

### Sharing with vendors

Before sending logs or bundles:

- Verify the vendor and official support channel.
- Define purpose, data scope, and required duration.
- Strip secrets and unrelated data.
- Confirm data processing agreements and storage regions where applicable.
- Encrypt files, grant temporary access, and log recipients.
- Revoke access and delete shared copies per policy once needs end.

Never paste production credentials into tickets merely to help a vendor reproduce an issue. If reproduction is needed, spin up an isolated test environment and test data using minimal-privilege temporary credentials.

## 11. Detecting exposed secrets and responding

If a secret appears in logs, screenshots, terminal transcripts, dumps, or packages, treat it as a potential security incident. Deleting the visible copy reduces further exposure yet does not make the secret safe again.

### Incident response workflow

1. **Log detection:** identify secret type, system, timestamp, channel, and storage locations.
2. **Restrict access:** lock down read permissions on logs/artifacts/bundles, disable share links, or isolate storage as needed.
3. **Assess blast radius:** determine whether the secret remains valid, what permissions it holds, who could access copies, and whether signs of misuse exist.
4. **Revoke or rotate:** revoke tokens, rotate passwords/keys/certificates, and update dependent workloads per procedure.
5. **Invalidate sessions:** revoke session/refresh tokens or temporary credentials if hijacking is possible.
6. **Hunt copies:** check log sinks, trace backends, CI artifacts, registries, caches, tickets, chats, emails, backups, and support portals within authorized bounds.
7. **Fix the source:** repair the logging, diagnostic endpoint, build step, or scrubber that leaked it.
8. **Verify:** confirm old secrets no longer work, workloads use new secrets, no connectivity errors arise, and no open share links remain.
9. **Archive evidence and improve:** record timeline, scope, decisions, required notifications, and preventive actions.

Never paste exposed secrets into incident reports as proof. Reference secret type, key ID, safe fingerprint, or detection location. When forensic preservation is required, store copies via controlled evidence-preservation workflows with tight access restrictions.

### Determining blast radius

Answer:

- Which environment does the secret belong to and which resources can it access?
- Is it reused across environments or services?
- Can the value be used directly or does it require additional factors?
- Where are logs, artifacts, or bundles stored, how long are they retained, and who can read them?
- Do copies sit in registry mirrors, CI caches, emails, or tickets?
- Was any anomalous activity recorded using the secret during exposure?

If you cannot establish everyone who viewed or downloaded copies, assume broader exposure than initial discovery and coordinate with security/incident owners.

## 12. Example: token leaked via build logs and container image

An image build pipeline needs to download a private package. The team passes a token via a build argument and enables verbose logging to troubleshoot a download error. The token prints in build output; meanwhile, the Dockerfile copies a `.env` file into an early layer and deletes it in the next layer. The final image hides `.env` from the filesystem, yet the earlier layer still holds it.

**Leak vectors:**

- CI logs retain the token because verbose commands print requests or arguments.
- Image history or layers retain the `.env` file.
- Build caches and artifacts may be shared across runners.
- Registries retain pushed image tags and mirrors.

**Response:** restrict access to pipeline logs and images; revoke the token and issue a new least-privilege credential; identify affected jobs, artifacts, caches, and registries; purge or quarantine copies per procedure; audit token usage during the exposure window.

**Remediation:** switch to proper secret mounts or workload identity; exclude `.env` and credential files from the build context; remove verbose header output; scan image layers and metadata; test the pipeline using a synthetic canary secret. Re-release the image only after verifying builds no longer place secrets in layers or logs.

**ORR evidence:** archive image and artifact secret scan results, reviewed build configurations, canary test outcomes, registry/log access controls, rotation records, and confirmation the old token is disabled. Never store the old token inside reports.

## 13. Sample safe logging and diagnostics policy config

The example policy structure below is for discussion and adaptation to real systems:

~~~yaml
diagnostic_data_policy:
  logging:
    mode: "structured_allowlist"
    allowed_fields:
      - "timestamp"
      - "service"
      - "operation"
      - "request_id"
      - "status_code"
      - "duration_ms"
      - "error_code"
    excluded_fields:
      - "authorization"
      - "cookie"
      - "set-cookie"
      - "password"
      - "access_token"
      - "refresh_token"
      - "private_key"
      - "request_body"
  tracing:
    capture_headers: false
    capture_request_body: false
    allowed_attributes:
      - "http.route"
      - "http.request.method"
      - "http.response.status_code"
      - "service.name"
  diagnostics:
    expose_resolved_secrets: false
    require_authentication: true
    require_audit: true
    production_debug_default: "disabled"
  support_bundle:
    include_heap_dump_by_default: false
    require_secret_scan: true
    require_manual_review: true
    encrypt_before_export: true
  artifacts:
    scan_images_and_layers: true
    scan_archives: true
    exclude_local_secret_files_from_build_context: true
~~~

This illustrates control concepts, not a drop-in schema for every platform. `excluded_fields` does not replace allowlists; if log schemas allow arbitrary fields, new sensitive fields can still slip through. Reviewers must inspect actual behavior across applications, agents, and pipelines.

## 14. Evidence required in Operational Readiness Review

ORR must confirm secrets are kept out of diagnostic channels and artifacts, and that if an incident occurs, teams can revoke, rotate, and contain copies.

| Topic | Evidence to review | Assessment question |
|---|---|---|
| Data classification | Secret/sensitive data catalog and owners | Does the team know what data must not be logged or shared? |
| Application logs | Schemas, allowlists, logger configs, test outputs | Do logs exclude credentials, payloads, and connection strings? |
| Proxy/access logs | URL/header/query capture configurations | Can tokens leak via URLs or access logs? |
| Traces/APM | Agent configs, collector pipelines, span/baggage attributes | Does auto-instrumentation capture sensitive headers or bodies? |
| Metrics | Metric schemas and label reviews | Do labels contain tokens, emails, or unique IDs? |
| Diagnostic UI | Endpoint inventory, RBAC, audits, response samples | Can users view resolved secrets or environment dumps? |
| Terminals/sessions | Runbooks, command policies, session recordings | Can diagnostic commands print credentials into transcripts? |
| Screenshots/sharing | Support guides, storage channels, access permissions | Are images checked prior to sharing? |
| Dumps/support bundles | Bundle manifests, scrubbers, access policies | Do bundles collect excess heaps/configs or secrets? |
| Containers/packages | Layer secret scans, archive inventories, build context, history | Do secrets persist in layers, caches, or artifacts? |
| CI/CD | Masking configs, log retention, artifact permissions | Is masking tested and access restricted? |
| Rotation/incident | Revoke/rotate runbooks, owners, and drills | Can secrets be invalidated and old values confirmed dead? |
| Retention/export | Retention rules, encryption, vendor sharing workflows | Is data stored and shared under proper limits and durations? |

### Minimum readiness criteria

Before handover, demonstrate:

- A catalog of secrets and sensitive data with owners exists.
- Logs use schemas/allowlists and never log auth headers, cookies, passwords, or private keys.
- Proxies, APMs, traces, and metrics do not auto-capture sensitive fields.
- Diagnostic endpoints are access-restricted and never display resolved secrets.
- Terminal and screenshot workflows mitigate transcript or ticket leaks.
- Crash dumps and support bundles are generated only as needed, scrubbed, scanned, and protected.
- Build contexts, Docker layers, images, packages, caches, and CI artifacts are inspected.
- Redaction is tested using synthetic canary secrets across relevant channels.
- Logs, traces, bundles, and artifacts enforce proper permissions, retention, encryption, and audits.
- Runbooks cover revocation/rotation, hunting copies, and verification after secret leaks.

If evidence is missing for any channel capable of capturing secrets, record it as a gap to remediate. Never mark passing solely because the team believes "logs don't contain passwords" without inspecting proxies, APMs, diagnostic UIs, and pipeline outputs.

## 15. Common mistakes

**Relying solely on CI masking.** Masking usually catches only registered values in specific formats. Encoded, substringed, prefixed, or dumped values may bypass masking. Avoid printing secrets and test masking with canaries.

**Logging full requests/responses for easier debugging.** Payloads may carry passwords, tokens, personal data, or payment details. Use field allowlists and request IDs for tracing.

**Assuming APM captures no sensitive data.** Auto-instrumentation can record headers, bodies, SQL, or exceptions. Inspect live running agents and collectors, not just repository configs.

**Showing secrets on diagnostic pages gated by login.** Personnel viewing operational status do not necessarily need credentials. Display statuses, sources, and key IDs; let the secret manager govern value access.

**Using `set -x` or dumping environments in production.** Transcripts may be saved or shared. Query only required fields and disable tracing before touching credentials.

**Deleting a secret in the final layer and assuming the image is clean.** Earlier layers, history, caches, and registries can still retain contents. Keep secrets out of build contexts/layers upfront and scan entire images.

**Sending heap dumps or support bundles as-is.** Dumps can contain tokens and in-memory data. Bound contents, scrub, scan, encrypt, and obtain approval before sharing.

**Only deleting logs after discovery.** Secrets may already be downloaded, backed up, or forwarded. Revoke/rotate, locate copies, and follow incident workflows.

**Using blurred screenshots while keeping original files.** Original files, edit layers, or metadata may retain data. Export flattened copies, verify them, and govern originals per policy.

## 16. Assessment closure checklist

Before ORR signs off on configuration and secrets readiness, verify:

- Secrets and sensitive data are classified with owners and management sources.
- Application logs and access logs do not log tokens, cookies, passwords, private keys, or credential-bearing URLs.
- Exceptions, SQL, traces, baggage, APMs, and metric labels have been reviewed.
- Diagnostic UIs/APIs display only essential data with authentication, authorization, and auditing.
- Terminals, shell history, command arguments, and session transcripts contain no secrets.
- Screenshots and shared displays are checked before saving or sending.
- Heap/core dumps, thread dumps, and support bundles are bounded, scrubbed, scanned, and encrypted.
- Build contexts exclude sensitive files; Dockerfiles never store secrets in `ARG`/`ENV` or layers.
- Images, archives, packages, build caches, registries, and CI artifacts are scanned.
- Redaction/masking is tested using synthetic canary secrets across live channels.
- Logs, traces, artifacts, and bundles enforce appropriate access controls, retention, encryption, and audits.
- Procedures exist to revoke/rotate and locate copies when secrets leak.
- Open gaps have owners, deadlines, and properly authorized risk-acceptance decisions.

Good diagnostics deliver enough signal to pinpoint root causes without scattering credentials everywhere. When teams control logs, traces, screens, terminals, dumps, support bundles, and artifacts, they protect secrets while preserving the investigative and incident-response capabilities production operations require.
