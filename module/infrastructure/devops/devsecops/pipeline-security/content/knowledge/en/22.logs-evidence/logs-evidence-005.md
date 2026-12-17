# Filtering and Redacting Sensitive Data Before Storage or Forwarding

CI/CD pipelines generate large volumes of data across source checkout, build scripts, dependency registry access, secret retrieval, scanning, artifact signing, and deployment. Logs, traces, reports, events, cache metadata, and notifications can accidentally capture access tokens, private keys, passwords, URLs with credentials, source snippets, customer data, or internal infrastructure details. Once data reaches a log collector, queue, SIEM, chat channel, or artifact store, revoking it is far harder than preventing it from appearing in the first place.

In `DEVSECOPS_PIPELINE_SECURITY`, filtering and redacting sensitive data is part of pipeline design rather than an after-the-fact cleanup step. Minimize data generated, classify at the producer, filter before writing or forwarding, keep raw evidence in a restricted zone when legitimately justified, and control all copies/derivatives. Each sink should receive only the level of data it needs: developers may need redacted finding notices; incident responders may need raw evidence in a vault; metrics systems need only aggregate counts.

Redacting data does not replace revoking exposed credentials. If a token appeared in a log or artifact, evaluate its usability, revoke/rotate it per procedure, and investigate accesses. Redaction only reduces further exposure and restricts viewers from seeing sensitive values.

## 1. Identifying Data That Needs Filtering

The scope of sensitive data is broader than what secret scanners typically detect. A value may not be a credential yet still reveal topology, assets, source code, or personal information.

| Category | Examples | Typical handling |
|---|---|---|
| Credentials | Bearer tokens, PATs, API keys, passwords, cookies, session IDs | Do not log; redact entire value; revoke if exposed |
| Cryptographic material | Private keys, seeds, certificate bundles containing private keys | Exclude from logs; keep in secret/key manager; handle as incident if exposed |
| Connection data | URLs with username/password, connection strings, DSNs | Parse and strip userinfo/secret parameters; keep hostname if allowed |
| Cloud/workload identity | Temporary credentials, OIDC tokens, signed requests | Do not log tokens; store only required issuer/audience/subject/session reference |
| Source content | Code snippets, diffs, configs, IaC fragments | Reduce context, check permissions, and classify before storing/sharing |
| File paths | Workspace paths, home directories, secret mounts, absolute paths | Normalize to repository-relative paths when sufficient |
| Internal infrastructure | Private IPs, hostnames, clusters, namespaces, account IDs | Alias or restrict by audience/data label |
| Personal/customer data | Emails, phone numbers, user IDs, request payloads, tenant records | Minimize, pseudonymize, or redact per purpose and policy |
| Vulnerability details | Exploit paths, vulnerable endpoints, unpatched components | Scope to project/incident; summaries do not need to expose full details |
| Operational metadata | Command lines, environments, process args, debug traces | Allowlist fields; exclude variables and parameters that may hold secrets |

Classify by context. A repository name may be routine in internal logs but inappropriate in public notifications. A private IP may be needed for incident response but unnecessary on an aggregate dashboard. A secret name can reveal function or environment even when its value is masked.

## 2. Applying Data Minimization Before Turning to Redaction

The best measure is not collecting unnecessary data at all. Redaction can miss new formats, alternate encodings, or split secrets. Constrain data at the producer:

- Never dump entire environments, request headers, process tables, or command lines when only a few fields are needed.
- Disable shell tracing/debugging in credential-handling sections.
- Do not print full response bodies from secret managers, cloud APIs, or registries.
- Configure scanners to attach only the source context needed for remediation.
- Do not store raw webhook payloads if event metadata suffices; if storage is required, classify and restrict access.
- Never pass credentials in command arguments, URLs, build arguments, image labels, or artifact metadata.
- Use IDs/references instead of secret values.
- Set short retention for temporary data and avoid replicating across multiple sinks.

Define for every event: purpose, consumer, required fields, optional fields, classification, and retention. If no legitimate consumer exists for a field, do not emit it.

## 3. Designing Filtering Layers Across the Data Lifecycle

A pipeline may write logs on runners and forward them through agents, queues, collectors, SIEMs, and dashboards. A single filter layer is insufficient because data can be duplicated or take alternative paths.

Control layers should include:

1. **Producer:** avoid generating secret-bearing output and use schema-driven structured logging.
2. **Runner/agent:** block or redact sensitive data before writing local logs or streaming.
3. **Collector/ingest gateway:** authenticate producers, classify, validate schemas, and apply policy-based redaction.
4. **Queue/event bus:** transport only controlled payloads; restrict read permissions and retention.
5. **Storage:** separate sanitized records from restricted raw evidence, encrypt, and audit.
6. **Consumer/API:** enforce permissions, filter fields per audience, and withhold out-of-scope raw data.
7. **Export/notification:** apply final redaction tailored to recipient and destination.

```mermaid
flowchart TD
    A[Build, scan, deploy producers] --> B[Minimize fields and structured logging]
    B --> C[Runner or local log filter]
    C --> D[Authenticated ingest gateway]
    D --> E{Schema and classification valid?}
    E -- No --> F[Quarantine or reject with safe audit]
    E -- Yes --> G[Redact and create sanitized record]
    G --> H[Policy-controlled storage and queue]
    H --> I[Authorized SIEM, dashboard, ticket or notification]
    G --> J[Optional restricted raw evidence vault]
```

A raw evidence vault should exist only when there is a valid purpose such as forensics, auditing, or investigation. Do not keep raw copies of all logs by default. If retention is required, establish scope, owner, approval, retention, encryption, and independent auditing.

## 4. Distinguishing Redaction, Masking, Pseudonymization, and Tokenization

These techniques serve different objectives:

| Technique | How it works | When appropriate | Limitations |
|---|---|---|---|
| Redaction | Replaces or removes sensitive values | Logs, notifications, broadly shared reports | Original value cannot be recovered from the redacted copy |
| Masking | Shows only part of a value, e.g., trailing characters | Identifying known accounts/tokens | Remaining portion may still be sensitive; unsuitable for low-entropy secrets |
| Pseudonymization | Replaces identities with linkable pseudonyms | Trend analysis without direct identities | Mappings or auxiliary data can re-identify subjects |
| Tokenization | Replaces values with tokens; mapping lives in a separate store | Stable references needed with controlled detokenization | The token vault becomes a high-value sensitive asset |
| Aggregation | Converts detailed records into summary counts | Metrics/dashboards | Small groups or combined filters can leak individual data |

Do not mask just the trailing characters of bearer tokens or private keys. Partial tokens can suffice for identification or assist guessing; for credentials, strip the entire value and store a credential ID/reference if traceability is needed.

## 5. Standardizing Log Schemas for Accurate Filtering

Structured logging distinguishes strongly typed fields from free-form strings. For example, `authorization` is a credential-bearing field, `repository_id` is metadata, and `message` is unstructured text. Policies can apply different rules per field.

Schemas should define:

- Event type and schema version.
- Producer identity, run/job/attempt ID, and correlation ID.
- Required/optional fields, data types, and length limits.
- Data classification/sensitivity label.
- Fields that may contain credentials or personal data.
- Redaction rule ID/version and processing status.
- Allowed destinations/audiences.
- Retention class and raw-evidence requirements if applicable.

Do not cram entire JSON objects, headers, commands, and response bodies into a single `message` field. If free-form text must be stored, apply additional filters and tag it with lower trust.

Example normalized event:

```json
{
  "schema_version": "1.0",
  "event_type": "pipeline.job.completed",
  "run_id": "run-4821",
  "job_id": "job-test",
  "producer": "runner-agent",
  "repository_id": "repo-91",
  "source_commit": "<commit-sha>",
  "status": "succeeded",
  "duration_ms": 18342,
  "credential_reference": "secret-ref:ci-registry-read",
  "redaction": {
    "status": "applied",
    "policy_version": "log-redaction-v4"
  }
}
```

This example illustrates schema only. `credential_reference` must be an ID that discloses neither the secret value nor sensitive vault paths; IDs and commits must come from authoritative sources.

## 6. Preferring Field Allowlists for Critical Events

For sensitive events, select permitted fields to emit rather than collecting everything and trying to catch every secret. An allowlist might include event type, run ID, job ID, actor reference, repository ID, commit SHA, status, duration, and artifact digest.

Fields commonly excluded or restricted:

- `Authorization`, `Cookie`, `Set-Cookie`, and credential-bearing headers.
- Environment dumps, command arguments, and shell traces.
- Secret manager responses, unnecessary token claims, and private key material.
- Full request/response bodies.
- Source snippets, raw diffs, or file contents.
- URL query strings containing access tokens or signatures.
- Customer payloads, emails, phone numbers, and unnecessary personal data.

If a producer sends out-of-schema fields, the collector should reject or quarantine per policy rather than automatically storing them. Operational events may permit extension fields, provided names, types, sizes, and classifications are bounded.

## 7. Redacting Credentials in HTTP Headers

HTTP headers frequently contain bearer tokens, cookies, API keys, or proxy authentication details. Never log raw header maps.

Rules:

- Exclude `Authorization`, `Proxy-Authorization`, `Cookie`, and `Set-Cookie` from standard logs.
- Never log custom headers carrying API keys or signed request secrets.
- Use an allowlist of safe headers such as content type, request ID, or evaluated user agent.
- Never log raw headers in exceptions or HTTP client debug modes.
- If auth traceability is required, store principal ID, auth method, token/session reference, and authorization outcome.
- Inspect reverse proxies, service meshes, and tracing agents because they can capture headers independently of the application.

Do not assume a framework redacts `Authorization` automatically. Verify logger, HTTP instrumentation, APM agent, and gateway configurations at every layer.

## 8. Redacting Tokens and API Keys in Free-Form Text

Secrets can appear in exceptions, shell outputs, URLs, JSON strings, or dependency-generated logs. Text filters should recognize common patterns, yet regex must never be the sole defense.

Procedure:

1. Detect contexts such as `token=`, `api_key:`, `password=`, `Authorization: Bearer`, or `client_secret`.
2. Parse known structures first if data is JSON, URL, or headers.
3. Replace values with non-recoverable markers, such as `[REDACTED:credential]`.
4. Never log the original value in filter error messages or diagnostics.
5. Log rule ID and match count, never the matched value.
6. Check for false positives so non-sensitive IDs are not erased.

Before/after example:

```text
Before: request failed: Authorization: Bearer eyJ...secret-value...
After:  request failed: Authorization: [REDACTED:bearer-token]

Before: registry login failed for https://user:password@registry.internal/v2
After:  registry login failed for https://[REDACTED]@registry.internal/v2
```

These strings are illustrative and not real credentials. When handling URLs, use a URL parser to strip userinfo and sensitive query parameters; do not rely solely on regex because URLs vary in encoding and format.

## 9. Handling Private Keys, Certificates, and Multi-Line Secrets

Private keys typically span multiple lines with clear boundary markers. Single-line redaction can miss the body or mask only the markers.

Controls:

- Never put private key/certificate bundle contents into logs.
- Detect multi-line blocks and replace the entire block in sanitized output.
- Do not mask only the header/footer lines while leaving the base64 body exposed.
- Never write secrets into debug artifacts or broadly readable crash dumps.
- Store key ID, certificate serial/fingerprint, or KMS key reference if traceability is needed.
- If a private key appears in an unauthorized sink, assess compromise and rotate/revoke the certificate.

Public certificates are not necessarily secrets, yet they can contain subjects, SANs, internal DNS names, or sensitive metadata. Classify their contents and sharing purpose before publishing.

## 10. Filtering URLs, Query Strings, and Connection Strings

Credentials can reside in URL userinfo or query parameters such as `token`, `sig`, `key`, `password`, `credential`, `X-Amz-Signature`, or similar parameters. Connection strings can contain usernames/passwords and database names.

Practices:

- Parse URLs into scheme, host, path, query, and fragment.
- Strip userinfo and credential parameters using a managed parameter list.
- Never log full signed URLs; store object references and expiry metadata.
- Retain hostnames/paths only when permitted by classification.
- Parse connection strings using driver/protocol parsers rather than manual string slicing.
- Never log full DSNs or connection options in exceptions.
- Avoid logging redirect URLs containing tokens into proxy logs.

Do not blindly strip entire query strings if request IDs or pagination parameters must be kept; allowlist safe parameters and redact the rest.

## 11. Redacting Data in Environment Variables and Command Lines

CI jobs commonly receive secrets via environment variables, file mounts, or credential helpers. `env`, `printenv`, `set`, shell `-x`, debug traces, and process inspection can expose values.

Measures:

- Never dump entire environments.
- Pass secrets only to steps that need them.
- Use secret files/mounts with tight permissions if supported by the platform.
- Avoid placing secrets in command arguments because process lists and diagnostics may record them.
- Disable shell tracing in credential-handling sections.
- Never print commands after secret interpolation.
- Use tools supporting stdin or credential helpers so secrets never appear in `argv`.
- Delete temporary files per lifecycle and exclude them from workspaces/caches/artifacts.

Example shell snippet that is safer from a logging standpoint:

```sh
set +x
# Credentials are injected into the process scope by the CI secret manager.
# Do not echo variables, dump the environment, or enable tracing in this section.
registry-client login --credential-stdin
```

Option names are illustrative; use your client's real stdin/credential helper mechanism. Turning off `set -x` does not stop other processes or privileged agents from reading memory/environments; runner isolation and credential scoping remain necessary.

## 12. Controlling Shell Tracing and Debug Modes

Shell tracing typically prints commands after expansion, exposing secrets even if the script never explicitly runs `echo`. Debug modes in SDKs, HTTP clients, package managers, or cloud CLIs can also log request headers and responses.

Operational rules:

- Never enable `set -x`, verbose HTTP, or SDK debug logging in steps handling secrets.
- If debugging is needed, use dummy data or disabled canary credentials.
- Bound debug duration and scope; record owner and justification.
- Enable debugging only for a single needed step/job, never pipeline-wide.
- Route diagnostics to a restricted sink with access controls.
- After debugging, verify no secrets entered logs/artifacts and revert the configuration.

Masking provided by CI platforms is a supplementary layer. It can miss values that are encoded, split, transformed, base64-encoded, or formatted differently. Never rely on masking to justify printing secrets.

## 13. Filtering Data in Exceptions and Stack Traces

Exceptions can carry request URLs, headers, object paths, SQL parameters, filesystem paths, environments, or source fragments. Stack traces are useful yet should not be sent verbatim to every consumer.

Separate into:

- Client-facing errors: error code, request ID, and message stripped of sensitive data.
- Operational diagnostics: stack trace and required context in access-controlled internal logs.
- Forensic evidence: raw exceptions only for investigative purposes, stored in a restricted store.

Before logging exceptions, scrub credential fields, URL queries, request bodies, and paths. Do not serialize entire request/response objects because libraries may automatically serialize headers or tokens.

## 14. Filtering Data from Scanners and Security Reports

SAST, DAST, SCA, secret scanners, IaC scanners, and container scanners can generate reports containing source snippets, absolute paths, internal endpoints, private package coordinates, and exploit details.

Report design:

- Generate separate summaries for dashboards and pull request checks.
- Use repository-relative paths instead of absolute runner paths.
- Limit source context per finding and source permissions.
- Never include secret values in findings; keep safe fingerprints/references.
- Classify raw reports and store them in isolated storage.
- Redact internal hostnames/IPs when consumers do not need them.
- Tie reports to source commits/artifact digests and policy versions.
- Retain immutable raw reports only when needed for audit/forensics; set explicit retention.

Do not strip finding details needed for remediation. Keep rule IDs, relative locations, severities, components, and sufficient remediation guidance; restrict only parts that could disclose data unnecessarily.

## 15. Filtering Logs from Package Managers and Dependency Resolvers

Package managers can print registry URLs, private package namespaces, auth config paths, environments, and dependency sources. Some tools print request details when verbose mode is enabled.

Measures:

- Never log contents of `.npmrc`, `.pypirc`, Maven settings, NuGet configs, or auth files.
- Never embed registry tokens in URLs or command arguments.
- Redact userinfo/query parameters in registry endpoints.
- Keep package coordinates needed for SBOMs while classifying private namespaces per policy.
- Never upload caches/configs containing credentials as debug artifacts.
- Use lockfiles and digests to trace dependencies rather than logging credential fetches.
- Restrict verbose network logs; use request IDs to inspect registry audits.

If a report must identify private packages, enforce appropriate repository/project permissions. Do not turn every package name into public metadata simply because it appears in an SBOM.

## 16. Filtering Logs from Cloud CLIs, IaC, and Deployment Tools

Cloud CLIs and deployment tools can log account IDs, resource ARNs, cluster names, namespaces, request bodies, policy paths, and token refresh details. IaC plans can expose sensitive values if schemas or providers fail to mark them properly.

Practices:

- Never log credential chains, token responses, or environment dumps.
- Use output modes showing only necessary resources/actions.
- Configure IaC sensitive attributes and inspect plan JSON before storing.
- Redact account/tenant identifiers by audience.
- Never upload state files containing secrets as standard artifacts.
- Separate authoritative deployment audits from shell transcripts.
- Keep resource IDs required for auditing in restricted logs when needed.
- Never post raw cloud API responses to chat/notifications.

Do not assume every IaC tool always hides `sensitive` fields; verify provider schemas, output transformations, and actual state files. State/plan files can contain sensitive values even when terminal summaries mask them.

## 17. Filtering Webhooks, Event Payloads, and Queue Messages

Webhook payloads can contain actor metadata, source diffs, comments, branch names, request bodies, and URLs. Queue messages may pass through multiple consumers and persist longer than the initial request.

Rules:

- Verify signatures and origins before processing.
- Validate schemas and cap payload sizes.
- Retain only fields genuinely needed downstream.
- Strip headers, cookies, tokens, and raw request credentials.
- Redact comments/bodies that may contain sensitive data if unneeded.
- Never route raw webhook bodies into broadly readable dead-letter queues.
- Restrict producer/consumer permissions and queue retention.
- Keep event IDs, delivery IDs, and source references for traceability.

If raw payloads are required for investigation, store them separately by event ID in a restricted vault rather than replaying raw payloads across all consumers.

## 18. Structured Redaction First, Regex Second

When data has structure, structural parsing is more accurate than regex:

- JSON: parse fields and redact sensitive keys per schema.
- HTTP: drop credential headers and parse URLs.
- YAML: identify secret/config keys per schema; avoid parsing untrusted files with loaders allowing tag execution.
- XML: parse safely, disable external entities, and redact sensitive nodes.
- SQL/DSN: use parsers or driver-specific sanitizers.
- Log lines: apply text rules to remaining unstructured segments.

Regex remains useful for spotting token/credential patterns in free-form text, but requires timeouts, input limits, and testing against catastrophic backtracking. Never run complex regexes over unbounded payloads in critical ingest threads.

## 19. Versioned and Owned Redaction Rules

A redaction policy should have versions, owners, and defined scopes. Scattering ad-hoc regex edits across multiple services makes it impossible to know which rule processed which event.

Each rule should declare:

- Rule ID, version, and owner.
- Target data type/pattern or field.
- Source/producer and destination/sink.
- Action: drop, redact, mask, tokenize, quarantine, or allow.
- Replacement marker and structure-preservation rules.
- False-positive/false-negative test fixtures.
- Effective date, review date, and rollback procedure.
- Permitted logging metadata to audit the rule without leaking matched values.

Never place literal secrets inside production policy files or test fixtures. Use clearly fake, non-validatable tokens.

## 20. Choosing Actions When Sensitive Data Is Detected

Not every sensitive field should be handled identically. Policies must distinguish data types, sinks, and risk levels:

| Action | When appropriate | Example |
|---|---|---|
| `DROP` | Unnecessary field with no audit value | Cookie header in routine logs |
| `REDACT` | Context is needed without the value | `password=[REDACTED]` |
| `MASK` | Only identifying a known object is required | Showing trailing suffix of an account ID per policy |
| `TOKENIZE` | Record linkage needed without exposing raw value | Pseudonymous actor key |
| `QUARANTINE` | Payload has unexpected data or needs review | Raw report containing a private key |
| `REJECT` | Cannot process safely or schema violates policy | Event containing a prohibited secret field |
| `ALLOW` | Field is classified and the sink is authorized | Run ID, status, duration |

If the filter cannot determine whether a payload is safe, do not forward it verbatim to broadly accessible sinks. Route to quarantine or reject per policy while emitting a minimal redacted audit event.

## 21. Handling Filter Failures and Fail-Safe Behavior

Redaction services can fail, time out, or encounter unfamiliar schemas. The system must define behavior when filters fail.

For sinks capable of receiving secrets or restricted data, the safe default is fail closed: hold, quarantine, or drop events per policy rather than forwarding raw payloads. Because losing audit events also carries risk, emit a minimal status event without sensitive payloads reporting the filter failure.

Fallback procedure:

- Record filter error code, producer ID, event ID, and timestamp.
- Never log the input payload or matched value into error diagnostics.
- Buffer inside a restricted zone with managed capacity and retention.
- Retry within limits; avoid unbounded queues holding raw data.
- Alert owners when new schemas/patterns cause quarantine spikes.
- Maintain a review/reprocess workflow after policies are updated.
- Never auto-release quarantined items simply because the service recovered; apply the new policy version and verify first.

For non-sensitive telemetry events, policy-governed degradation may be permitted. Each event type requires an explicit decision rather than ad-hoc fallback behavior per service.

## 22. Managing Raw Evidence and Sanitized Derivatives

Incident responders sometimes require raw output for exact analysis. In those cases, maintain two separate objects:

- Raw evidence: original data, kept only with justification and approval; isolated storage, restricted permissions, appropriate immutability/retention.
- Sanitized derivative: redacted copy for dashboards, notifications, tickets, and operational queries.

Each derivative should record a `derived_from` reference to the raw object ID/digest when raw evidence is legitimately retained, along with the redaction policy version and timestamp. Never put raw content or secret values inside mapping metadata.

If there is no reason to retain raw evidence, store only sanitized records. Do not create raw copies "just in case" and leave them indefinitely. When legal/incident holds are needed, assign an owner, scope, retention, and access audits.

## 23. Protecting Local Logs and Buffers on Runners

Before logs reach collectors, they may reside in workspaces, disk spools, container filesystems, or agent buffers. If a runner is compromised, attackers can read unredacted logs.

Controls:

- Redact at the producer/agent before writing to buffers when feasible.
- Restrict permissions on log files and spool directories.
- Never allow untrusted jobs to read other jobs' logs.
- Encrypt spools at rest if supported by the platform.
- Set TTLs and size caps; never keep local logs indefinitely.
- Never cache raw logs in shared workspaces.
- Delete buffers per lifecycle after delivery confirmation or expiration.
- Audit exports or accesses to local logs during incidents.

If raw logs on a runner must be preserved for investigation, quarantine the runner and transfer data via forensic procedures; never return a runner with lingering raw buffers to the pool.

## 24. Protecting Queues, Event Buses, and Dead-Letter Queues

Pre-queue redaction reduces sensitive copies. Queues and dead-letter queues still require access controls, encryption, and retention because payloads may retain source or infrastructure metadata.

Requirements:

- Producers publish only to authorized topics/queues.
- Consumers read only required queues.
- Messages carry schema version, producer identity, and event ID.
- Never put credentials into message attributes, headers, or tracing baggage.
- Dead-letter queues have narrow permissions and shorter or policy-governed retention.
- Never forward raw payloads to broadly accessible diagnostic queues.
- Record redacted retry counts and failure reasons.
- Validate payloads before replaying or reprocessing.

Message replays must re-run redaction under current policies and re-check authorization. Never assume that passing a filter once grants all future consumers read rights.

## 25. Protecting Tracing, Metrics, and APM

Tracing agents often auto-capture URLs, request/response headers, SQL statements, span attributes, exceptions, and baggage. Metric labels can leak hostnames or cause excessive cardinality.

Practices:

- Never put tokens, session IDs, customer payloads, or source snippets into span attributes.
- Disable default header/body capture unless needed.
- Allowlist safe headers/attributes.
- Redact URL queries and database connection strings.
- Avoid using emails, user IDs, or secret references as metric labels whenever possible.
- Bound cardinality and avoid free-text labels.
- Apply separate access policies/retention to traces with sensitive content.
- Inspect auto-instrumentation because it can bypass application loggers.

A service might redact application logs while an APM agent still ships raw requests to a vendor. Inventory all telemetry exporters and verify policies at egress points.

## 26. Filtering Data Before Sending Notifications or Tickets

Notifications typically reach far more recipients than raw reports. Content should be brief and direct authorized users back to the source system.

Send:

- Project/repository alias appropriate for the audience.
- Run/report ID and summary status.
- Finding counts/severities if allowed by policy.
- Owner/team or remediation reference.
- A link requiring login and re-authorization.

Never send source snippets, absolute paths, raw command output, internal URLs, tokens, private keys, long-lived signed URLs, or customer payloads. Before sending, verify recipient lists against current memberships and destination classifications.

Ticket/chat integrations must use narrowly scoped service identities. Do not grant a bot read access to all raw reports just to file summary tickets.

## 27. Pseudonymization and Event Correlation Without Exposing Identities

Some analytics require knowing whether two events share the same actor without exposing the direct identity. A trusted service can generate a pseudonymous identifier.

Conceptual example:

```text
actor_key = HMAC(analytics_key, tenant_id || stable_actor_id)
```

Keys must be managed separately, never inside repositories or runners. Include tenant scope to hinder cross-organization correlation; version keys and plan rotations. Never use unkeyed hashes of emails or user IDs if dictionary reversal is possible.

Pseudonymization does not make data anonymous. Mappings, keys, or auxiliary attributes can re-identify subjects; continue applying proper access controls and retention.

## 28. Audience- and Destination-Specific Redaction

One record may serve multiple destinations. You do not need to produce a single copy for every consumer.

Example:

| Destination | Permitted content | Content to strip/restrict |
|---|---|---|
| CI job console | Status, error code, necessary repository-relative paths | Tokens, raw headers, full environments |
| Project dashboard | Finding summary, owner, commit/run reference | Raw source snippets if user lacks access |
| Security evidence vault | Raw reports with valid purpose/approval | Broad access, public links |
| SIEM | Actor reference, event type, decision, permitted resource IDs | Secret values, full payloads |
| Chat/email | Summary and authenticated link | Raw reports, internal paths, bearer signed URLs |
| Metrics platform | Counts, durations, coarse labels | User PII, free text, secret-bearing labels |
| External support bundle | Sanitized diagnostics and approved metadata | Private source, topology, credentials, unrelated customer data |

Generate audience-specific derivatives from a canonical sanitized record or a controlled raw evidence vault. Do not let consumers arbitrarily select fields and bypass policy.

## 29. Preventing Sensitive Data in Artifacts and Caches

Secrets can be baked into container layers, build outputs, debug bundles, package metadata, or caches. Log redaction does not fix copies inside artifacts.

Controls:

- Exclude secret files and credential mounts from build contexts.
- Never pass secrets via Docker build arguments or image environment variables.
- Never cache home/config directories containing credentials.
- Scan artifacts, image layers, archives, and cache metadata prior to publication.
- If a secret is detected, quarantine the artifact/cache and revoke the credential.
- Rebuild from clean source and inputs; do not merely delete the file in a later layer.
- Retain digests and evidence of quarantined artifacts for investigation.

A secret deleted in a newer layer may still persist in earlier layers. Inspect full image histories/layers or archive members as supported by tooling.

## 30. Handling Data Exposed Prior to Redaction

If sensitive values were already logged or forwarded, redacting future logs does not erase old copies.

Procedure:

1. Identify the data type, credential owner, and all destinations that received it.
2. Revoke/rotate credentials if potentially still valid.
3. Locate affected log streams, object versions, queues, dead-letters, traces, caches, artifacts, and notifications.
4. Restrict access and quarantine raw copies per incident policy.
5. Assess who read, downloaded, or forwarded the data.
6. Delete or redact copies per retention/legal requirements; preserve needed evidence in a vault.
7. Update producer/filter rules and retest.
8. Record the incident ID, affected object IDs/digests, actions, and outcomes.

Do not delete logs before evaluating evidence/incident hold obligations. At the same time, never leave active credentials live just to preserve raw records; revoke/rotate and store evidence per procedure.

## 31. Testing Redaction with Synthetic Data

Test fixtures must cover the formats and data paths likely to occur:

- Fake bearer tokens, API keys, PATs, and cookies.
- Fake URL userinfo, query parameters, and signed URLs.
- Fake multi-line private key blocks.
- Sensitive JSON/YAML/XML fields.
- Fake connection strings and SQL diagnostics.
- Shell traces with interpolated variables.
- Unicode, newlines, escape sequences, and encodings.
- Secrets split across multiple log chunks.
- URL/base64-encoded secrets in test fixtures.
- Fake source snippets, absolute paths, and internal hostnames.
- Exceptions and APM span attributes.
- Export archives, notifications, queues, and dead-letter paths.

Verify both sanitized outputs and storage locations, caches, and downstream consumers. Tests must confirm secrets do not remain in broadly accessible raw sinks, not merely that the UI displays `[REDACTED]`.

## 32. Controlling False Positives and False Negatives

Overly broad redaction can erase run IDs, commit SHAs, or finding locations needed for investigation. Overly narrow redaction misses new secrets or alternate formats.

Quality management:

- Use parsers/schemas before regex.
- Attach rule IDs and versions to each match.
- Maintain positive/negative fixtures with synthetic data.
- Evaluate false positives on non-sensitive IDs and false negatives on credential formats.
- Bound regex inputs, execution times, and pattern complexity.
- Monitor redaction/quarantine counts by producer and event type.
- Review rules when providers or credential formats change.
- Maintain version rollbacks and reprocessing procedures for affected objects.

Never log matched values to debug false positives. Use synthetic fixtures and metadata on rules, fields, producers, and event IDs.

## 33. Monitoring Redaction Pipeline Health

The redaction service must be monitored like any security control. If it is bypassed or fails silently, sensitive data can flow straight to sinks.

Useful metrics:

- Total events processed by producer/event type.
- Fields redacted by rule ID, without logging values.
- Events quarantined/rejected and reason codes.
- Filter latency, timeouts, and error rates.
- Schema validation failures and unknown field rates.
- Percentage of sinks receiving sanitized records with a policy version.
- Count of retained raw objects and remaining retention time.
- Count of secret findings leading to credential rotation.
- Discrepancies between producer-side and collector-side redaction.

Alert if the filter stops running, quarantine rates spike unexpectedly, a new producer sends unknown schemas, or sanitized records lack a policy version. Dashboards must avoid displaying raw fields or matched values.

## 34. Protecting Redaction Configuration and Admin Permissions

Anyone able to edit redaction policies can expose data at scale. Policies must be governed as security-sensitive configuration.

Controls:

- Store policies in protected repositories/control planes with independent review.
- Separate policy editing rights from routine job execution rights.
- Require approval for changes that relax redaction or open raw sinks.
- Version, sign, or record digests of policy releases.
- Audit actor, diff, reason, approval, and deployment timestamp.
- Test policies against fixtures before rollout.
- Canary-roll out by producer/sink with clear rollback.
- Track which policy version runs on each collector.

Never let untrusted pull requests alter rules filtering that same job's logs and emit unredacted output. Policies protecting data must sit outside the trust boundary of untrusted sources.

## 35. Workflow for Events Containing Secrets or Anomalous Schemas

When a collector detects credentials or non-compliant schemas:

1. Attach event ID, producer ID, and run/job reference from authenticated metadata.
2. Never log the matched value in diagnostics.
3. Apply the classification action: redact, quarantine, or reject.
4. Emit a sanitized audit event describing the rule/reason and outcome.
5. If credentials may be active, raise an incident/security signal to owners.
6. Keep raw payloads only with valid purpose/approval in an appropriate vault.
7. Notify producer owners to fix log generation.
8. Check downstream sinks that received copies prior to detection.

Do not forward payloads automatically just because the redaction parser does not recognize a schema. Do not silently drop events without creating an audit gap; retain minimal metadata showing an event was blocked.

## 36. Example Redaction Policy

This YAML example illustrates rules per field and destination:

```yaml
apiVersion: logging.example.internal/v1
kind: RedactionPolicy
metadata:
  name: ci-pipeline-log-policy
spec:
  version: "4"
  defaults:
    unknownFieldAction: quarantine
    rawPayloadForwarding: false
  fields:
    authorization:
      action: drop
    cookie:
      action: drop
    source_snippet:
      action: restricted_reference_only
    absolute_path:
      action: normalize_repository_relative
    connection_string:
      action: redact_credentials
    credential_value:
      action: redact
  destinations:
    dashboard:
      maxClassification: INTERNAL
    siem:
      maxClassification: CONFIDENTIAL
    notification:
      maxClassification: INTERNAL
    evidence_vault:
      requireCaseReference: true
      requireApproval: true
      retentionClass: incident_evidence
```

Schema and action names are illustrative only. Real policies must define field matching, nested objects, multi-line values, unknown schemas, destination scopes, and rule precedence. Never store literal secrets in policies.

## 37. Example Pseudocode for Filtering Events Before Sink Delivery

```text
function process_event(event, producer, destination):
    verify_producer_identity(producer)
    validate_event_schema(event)

    policy = load_policy_for(event.type, destination)
    classification = classify_fields(event, policy)

    if classification.has_unknown_restricted_data:
        quarantine(event.id, producer.id, reason="UNKNOWN_SENSITIVE_FIELD")
        emit_safe_audit_event(event.id, "QUARANTINED")
        return

    sanitized = apply_field_rules(event, policy)
    validate_no_prohibited_values(sanitized)
    attach_redaction_metadata(sanitized, policy.version)
    authorize_destination(sanitized, destination)
    write_sanitized_record(sanitized, destination)
```

This is pseudocode. `validate_no_prohibited_values` cannot mathematically prove a payload is secret-free; it serves as an extra check after schema/field policies. Every step needs input limits, timeouts, auditing, and safe error handling. Never pass the original object into exceptions or debug logs when a step fails.

## 38. Checklist Before Logging or Forwarding

Before emitting events to collectors, queues, SIEMs, dashboards, or notifications, verify:

- [ ] Purpose and consumers for each field are defined.
- [ ] Producers do not dump unnecessary environments, headers, commands, or response bodies.
- [ ] Events use versioned schemas and structured fields.
- [ ] Credentials, private keys, cookies, and connection secrets are never logged.
- [ ] URL userinfo/queries and HTTP headers are parsed/redacted.
- [ ] Source snippets, absolute paths, and internal metadata carry appropriate classifications.
- [ ] Shell tracing, SDK debugging, and APM capture are controlled.
- [ ] Unknown fields/payloads have explicit quarantine/reject behavior.
- [ ] Redaction policies are versioned and metadata is attached.
- [ ] Sanitized outputs are verified before delivery to sinks.
- [ ] Raw evidence, if retained, resides in a separate vault with purpose/approval/retention.
- [ ] Notifications/exports receive only audience-appropriate derivatives.

## 39. Redaction Testing and Operations Checklist

Periodically verify:

- [ ] Fixtures cover tokens, keys, URLs, JSON, multi-line blocks, encoded values, and source/paths.
- [ ] Tests span runners, collectors, queues, SIEMs, traces, caches, exports, and notifications.
- [ ] No secrets appear in error paths, filter diagnostics, or broadly accessible dead-letter sinks.
- [ ] False positives/negatives are reviewed using synthetic data.
- [ ] Filter failures emit safe audit events and never forward raw payloads.
- [ ] Policy changes have reviews, approvals, versions, and rollbacks.
- [ ] Metrics/alerts detect filter outages, schema drift, and quarantine spikes.
- [ ] Exposed credentials have revoke/rotate and incident follow-up procedures.
- [ ] Raw evidence has an owner, access audits, legal/incident holds, and expiry.
- [ ] Old copies, caches, artifacts, and backups are assessed upon exposure.
- [ ] Consumer and destination permissions are periodically reviewed.

## 40. Operating Principles

Minimize data at the producer, using structured logging and field allowlists for critical events. Parse JSON, URLs, headers, and connection strings structurally before applying pattern filters to free-form text. Strip entire credential values from routine logs; use safe IDs/references for traceability. Normalize paths, classify source snippets and infrastructure metadata, and restrict raw reports by audience.

Apply redaction across producers/runners, ingest gateways, storage, consumers, and exports; version policies; test with synthetic fixtures; monitor filter failures and schema drift. When payload safety cannot be confirmed, quarantine or reject per policy rather than forwarding raw data. If raw evidence is needed for incidents, store it in a dedicated vault with explicit owner, approval, access audits, and retention. When credentials are exposed, revoke/rotate them and investigate all copies. Forward only sanitized derivatives matching the destination's and recipient's permissions.
