# Logging setting: inventorying and protecting logging configuration

**Logging settings** are the collection of configurations determining which events an application records, at what level of detail, in what format, where they are sent, how long they are retained, and who can view or alter those records. Typical settings include log levels, logger namespaces, appenders/sinks, formatters, field selection, redaction, sampling, retention, rotation, buffering, transport, access policies, and dynamic reloading.

In attack surface management, the **logging configuration surface** encompasses static and runtime config sources, admin APIs/consoles, logger hierarchies, logging libraries, agents/sidecars, files or stdout, collectors, message brokers, SIEMs, storage, dashboards, and log access permissions. A change to logging can leak tokens/PII, route logs to external destinations, silence security trails, increase load, or destroy evidence. Authority to modify logging settings can therefore directly impact detection, investigation, and event attribution.

Logging serves multiple distinct purposes: operational diagnostics, application monitoring, security detection, auditing, and compliance. Never collapse all of them into a single stream sharing identical permissions, retention, and content. Debug logs can hold detailed payloads; audit logs require integrity and change controls; security events require alerting capability and proper retention. A configuration convenient for developers may be unsafe in production.

## 1. Logging settings in the configuration attack surface

Logging records events across the application and infrastructure lifecycle. Logging configuration decides which signals are emitted, their granularity, storage locations, and retention lifetimes. Misconfiguration can omit critical actions or record excessive sensitive data.

Common settings:

- Log levels by application, module, package, or class.
- Logger hierarchies, inheritance, filters, and categories.
- Output destinations: stdout/stderr, files, syslog, collectors, brokers, or cloud logging services.
- Formatters: plain text, JSON, key-value, or standardized schemas.
- Field inclusion/exclusion, masking, redaction, and tokenization.
- Sampling, rate limits, deduplication, and event aggregation.
- Rotation, retention, compression, archival, and deletion.
- Buffer sizes, flush intervals, retries, backpressure, and disk quotas.
- Transport, TLS, certificates, authentication, and endpoints.
- Access controls for log viewers, exports, queries, and administration.
- Dynamic reloads, remote configuration, emergency debug, and temporary overrides.

An attacker authorized to modify logging settings can lower log levels, disable security loggers, redirect collector endpoints, shorten retention, enable payload logging, or alter redaction rules. Conversely, overly broad debug settings can record passwords, session cookies, authorization headers, personal data, or request contents where many users have read access.

### 1.1. Logging is more than log levels

Checking merely `INFO` vs. `DEBUG` is insufficient. Log levels govern event verbosity, whereas destinations, fields, formatters, redaction, retention, and access policies dictate which data is stored and who can access it. An application at `INFO` can still expose secrets if loggers serialize full objects; an application at `DEBUG` can be safer in staging when data is synthetic and redaction is complete.

### 1.2. Distinguishing operational logs, security events, and audit logs

| Log type | Purpose | Primary requirements |
|---|---|---|
| Operational/application log | Diagnose errors, latency, processing states | Usefulness, context, sampling, and redaction |
| Security event | Detect abnormal logins, policy denials, privilege changes | Normalized fields, alerts, integrity, near-real-time delivery |
| Audit log | Prove who performed which action and outcome | Actor attribution, before/after, retention, tamper resistance |
| Access log | Record request/response metadata | Correlation, minimization, and payload restriction |
| Traces/telemetry | Track flows across services | Trace context, sampling, and attribute protection |

These streams can share collection infrastructure yet require separate policies. Never allow application log-level changes to disable mandatory audit trails. Logging administration audits should be recorded on control planes or systems independent of the sink being modified.

## 2. Logging architecture and trust boundaries

A logging pipeline typically starts from logger libraries inside processes, flows through formatters/filters, writes to stdout or files, gets collected by agents/sidecars, and ships to collectors, brokers, or centralized logging services. From there, data is parsed, enriched, indexed, stored, alerted on, and displayed to authorized users.

```mermaid
flowchart LR
    A[Application / service] --> B[Logger and level policy]
    B --> C[Formatter / redaction / filter]
    C --> D[stdout, file or local buffer]
    D --> E[Agent / sidecar]
    E --> F[Authenticated transport]
    F --> G[Collector / broker]
    G --> H[Parsing and enrichment]
    H --> I[SIEM / log storage]
    I --> J[Search, alert and investigation]
    K[Admin / config control plane] --> B
    K --> L[Independent config audit]
```

Trust boundaries to identify:

- From application code and user-controlled input to loggers.
- From loggers to formatters/filters and local outputs.
- From hosts/containers to agents/sidecars.
- From agents to collectors over networks.
- From collectors to storage, SIEMs, and dashboards.
- From operators/config services to active logging settings.
- From log viewers to sensitive data and export functions.
- From audit systems to principals authorized to alter logging configuration.

Every boundary needs defined identity, permissions, encryption, integrity, failure behavior, and auditing. Never assume logs are protected simply because the collector sits on an internal network; workloads, agents, network paths, or dashboards can still be compromised.

## 3. Inventorying the logging configuration surface

Inventories must capture settings of both applications and collection/storage systems. A single service can use multiple logger frameworks, sinks, and override sources. A single collector can ingest logs from multiple tenants or environments.

| Group | Fields to record | Questions to answer |
|---|---|---|
| Service | Application, component, environment, owner | Which workload owns these logs? |
| Logger | Framework, version, namespace, hierarchy | Which logger emits events? |
| Level | Default, per-package levels, dynamic levels | Who can raise/lower verbosity? |
| Filter | Include/exclude, sampling, rate limits | Which events are dropped? |
| Formatter | Text/JSON/schema, timestamps, encoding | How are logs serialized? |
| Fields | Request ID, user ID, tenant, IP, payload | Which fields are recorded? |
| Redaction | Secret/PII rules, patterns, coverage | Which data is masked? |
| Sink | stdout, file, syslog, collector, cloud service | Where are logs sent? |
| Transport | TLS, identity, certificates, retries | How is the delivery channel protected? |
| Buffer | Queues, disk, memory, flush intervals | When collectors fail, how are logs retained? |
| Storage | Indexes, buckets, regions, encryption, backups | Where are logs stored? |
| Retention | TTL, rotation, archival, legal holds | How long do logs persist? |
| Access | Viewer, query, export, admin roles | Who reads or alters logs? |
| Dynamic config | APIs, remote config, file reloads, feature flags | When and how does config change? |
| Audit | Actor, before/after, revision, approval | Are changes traceable? |
| Lifecycle | Reviews, expirations, deprecation, owners | Are settings still required? |

### 3.1. Discovery sources

Combine code/config searches, logger framework configurations, environment manifests, container entrypoints, deployment charts, ConfigMaps, sidecar/agent policies, cloud logging settings, SIEM pipelines, storage lifecycles, IAM, dashboard roles, and audit logs. Inspect defaults in code, local files, environment variables, command-line options, and remote overrides.

Do not search only for `log4j`, `logback`, `logging.yaml`, or `serilog` files. Loggers may be configured in code, framework settings, environments, platform agents, service meshes, cloud consoles, or runtime management APIs. Observe the effective logging configuration actually used by processes.

## 4. Log levels and logger hierarchies

Log levels classify event severity or detail. Names and semantics vary by framework, typically spanning `TRACE`, `DEBUG`, `INFO`, `WARN`, `ERROR`, and `FATAL`. Many loggers organize hierarchies by namespace/package; child loggers can inherit parent levels or specify overrides.

Risks:

- Lowering levels too far causes security events to go unrecorded or filtered out.
- Raising `DEBUG`/`TRACE` system-wide exposes payloads, tokens, or personal data.
- Child logger overrides inadvertently enable verbosity on libraries handling requests/credentials.
- Dedicated loggers for authentication/auditing get disabled while application logs remain active.
- Differing log levels across replicas create inconsistent investigative coverage.

### 4.1. Baselines by environment

Dev/test can use richer logs with synthetic data; staging should mirror production while restricting real data; production requires owner-approved levels, no default sensitive payload logging, and preservation of mandatory security events. Never copy staging debug settings to production unreviewed.

### 4.2. Dynamic log levels

Dynamic levels temporarily boost verbosity for a component. Allow only authorized operators to modify specific namespaces; constrain scope, duration, and maximum allowed level; require a reason/ticket; alert on enablement; auto-revert; and audit before/after. Never expose unauthenticated endpoints to change levels. Never let user request headers or query parameters enable process-wide debug.

### 4.3. Security events must not depend on arbitrary log levels

Events such as privilege changes, authentication failures, policy denials, secret accesses, and admin actions may require an independent audit/security channel. Never let an application logger level change silence mandatory events. If log pipelines are unavailable, define buffering, fallbacks, or alerts; never silently discard all audits.

## 5. Logger namespaces, modules, and categories

Logger hierarchies tune granularity per module. However, wildcard configurations such as `com.company.*=DEBUG` can broaden scope unexpectedly, especially when third-party libraries share prefixes or packages are renamed.

Controls:

- Maintain explicit namespace allowlists for dynamic overrides.
- Cap maximum allowed levels by environment and classification.
- Verify inheritance and precedence orders between root and child loggers.
- Record disabled loggers or altered additivity settings.
- Never let client-generated config keys determine arbitrary logger names.
- Review namespace changes when upgrading frameworks or dependencies.
- Ensure security/audit loggers have dedicated sinks and policies.

When loggers use additivity, an event can flow to both child and root sinks, causing duplicates or leaking data to unintended destinations. Verify actual delivery paths, not merely single appenders in config files.

## 6. Formatters, structured logging, and schemas

Structured logging records events as typed fields, typically JSON or key-value pairs. This improves search, alerting, and correlation, yet demands stable schemas and field controls. Plain text is human-readable yet hard to parse, prone to log injection, and risks blurring metadata with user-controlled text.

An event may include:

- UTC timestamps and clock sources.
- Severity, event name, logger/category, and service version.
- Environment, region, and host/container/workload identity.
- Request ID, trace ID, span ID, and correlation ID.
- Data-minimized actor/principal ID.
- Policy-compliant tenant/project reference.
- Action, resource reference, outcome, and reason code.
- Error class/code, latency, and outcome.

### 6.1. Schema versioning

Define schemas/versions for critical events. Avoid renaming fields or altering types without checking parsers, alerts, and dashboards. Use field allowlists instead of serializing entire requests, responses, or objects. Handle unknown fields per policy to prevent unexpected data from entering logs.

### 6.2. Timestamps and correlation

Use standardized timestamps, synchronized clocks, and distinguish event time from ingestion time when pipelines buffer. Correlation IDs link events across services yet must not embed tokens or guessable/forgeable identifiers. Client-supplied trace contexts must be validated and bounded; never treat trace IDs as identity or authorization evidence.

### 6.3. Encoding and multiline handling

Define explicit encodings, usually UTF-8. For plain text, sanitize CR/LF and control characters in user-controlled data to prevent log forging. For JSON, use standard serializers instead of manual string concatenation; ensure proper escaping and field size bounds.

## 7. Secrets, PII, and redaction

Logs are a common leakage vector because they flow to many systems and broad reader groups. Never log passwords, API keys, bearer tokens, session cookies, private keys, connection strings, or secret values. Personal and sensitive business data must be minimized by purpose.

Measures:

- Use field/event allowlists instead of logging whole objects.
- Redact authorization headers, cookies, tokens, passwords, and secret fields prior to serialization.
- Mask or pseudonymize identifiers when direct identities are unnecessary.
- Never log request/response bodies by default; enable strictly in controlled tests with synthetic data.
- Apply redaction at the application layer before logs leave the process.
- Maintain secondary checks at collectors to detect secret/PII patterns.
- Inspect exceptions, stack traces, SQL parameters, URL queries, and diagnostic dumps.
- Restrict log read and export permissions by classification.
- Test redaction against encoding variants, nested JSON, multiline text, and custom fields.

### 7.1. Redaction is not merely replacing common strings

Simple regexes can miss tokens in new fields, mixed-case headers, nested objects, or encoded values. Use schema-aware redaction and secret classification; test for false negatives and false positives. Redaction must execute before logs write to local files/stdout to keep secrets off local disks or container logs.

### 7.2. Hashing and pseudonymization

Hashing identifiers aids correlation, yet hashing alone does not anonymize data, especially for low-entropy or guessable values. Where tenant-consistent correlation is needed, use keyed HMAC or tokenization with protected keys; limit who can reverse or link values. Never rely on unsalted hashes of emails, phone numbers, or account IDs as strong anonymization.

### 7.3. Exceptions and stack traces

Exceptions can contain SQL, URLs, file paths, request data, or credentials. Return safe error codes to clients; log stack traces to sinks with proper permissions and redaction. Never expose unscreened exception messages in responses or public alerts.

## 8. User-controlled input and log injection

Logs frequently contain usernames, URLs, headers, filenames, search terms, or user-submitted content. Written raw into plain text, CR/LF or control characters can inject forged lines, break parsers, or obscure events.

Controls:

- Use structured loggers and standard serializers.
- Escape or encode control characters per format.
- Bound field lengths and total event sizes.
- Never use user input as logger names, file paths, or routing keys.
- Separate user-controlled fields from trusted metadata.
- Never parse message text with fragile regexes to infer actors or severities.
- Verify downstream parsers handle multiline values, Unicode, and malformed JSON safely.
- Block log events containing deeply nested objects or oversized payloads.

Log injection can spoof authentication success/failure entries, embed terminal control sequences, or confuse field parsers. Structured logging mitigates risk but does not replace field limits and downstream testing.

## 9. Sinks, destinations, and data routing

Logging sinks determine where logs go. A single service may emit simultaneously to stdout, files, syslog, collectors, cloud logging APIs, and vendor telemetry. Altering sinks can exfiltrate data or blind monitoring systems.

Destination inventories must include:

- Service name, owner, account/project, and region.
- Data classifications and event types transmitted.
- Endpoints/domains, ports, protocols, and network paths.
- Workload identities, API credentials, or certificates.
- Encryption in transit/at rest and key ownership.
- Retention, backups, replication, and deletion policies.
- Access roles, query/export permissions, and vendors/subprocessors.
- Failover destinations and behavior when sinks fail.

### 9.1. Destination allowlists

Never allow runtime settings to point collectors to arbitrary URLs. Enforce endpoint allowlists, TLS hostname verification, egress firewalls, and per-environment policies. Changing vendors/regions requires approvals, privacy/security reviews, and data residency checks. Never place credentials inside URLs or query strings.

### 9.2. Multi-sink and duplicate routing

Inspect logger additivity, fan-out, sidecar routing, and collector pipelines. Events may reach multiple sinks, including debug sinks or vendor analytics. Every path must be declared and approved; never assume removing one appender stops all copies.

### 9.3. Tenant routing

In multi-tenant systems, logs may be partitioned per tenant or stored in shared indexes with access filters. Tenant contexts must come from verified sources; never trust client-supplied tenant IDs inside log messages. Verify query isolation, export permissions, and caches so one tenant cannot read another tenant's logs.

## 10. Transport and authenticating log collectors

Logs travel over networks, message brokers, or agents. Securing transport prevents eavesdropping and tampering in transit, yet requires mutual authentication of agents and collectors.

Principles:

- Use TLS with certificate validation and hostname verification.
- Use workload identities, mTLS, or short-lived scoped tokens.
- Separate credentials per application/environment; avoid org-wide shared keys where possible.
- Restrict egress to registered collectors/brokers.
- Verify broker topic/queue ACLs and tenant bindings.
- Rotate certificates/tokens and revoke identities when agents are compromised.
- Prevent replay or duplicates where pipelines require it; use appropriate event IDs/sequences.
- Never fall back to plaintext on TLS errors.
- Monitor certificate expirations, authentication failures, and destination drift.

## 11. Buffering, retries, and failure behavior

Collectors can become temporarily unavailable. Agents/loggers must decide whether to buffer in memory or on disk, retry strategies, queue bounds, and full-queue behavior. Without policy, logs may be lost, applications stalled, or disks filled.

Design choices:

- Buffer sizes, disk quotas, flush intervals, and max event sizes.
- Retry/backoff/jitter and connection timeouts.
- Queue overflow behavior: drop, block, sample, or spool to disk.
- Priority between audit/security events and debug/operational logs.
- Behavior when local disks near capacity or permissions fail.
- Dead-letter queues and event replay procedures.
- Duplicate handling and collector idempotency.
- Alerts when drop counts, buffer age, or delivery lag exceed thresholds.

Never let debug logs fill buffers and drop security events. Use dedicated queues/channels or reserved capacity for audits/security. Do not block request paths indefinitely on slow logging sinks, yet never silently drop mandatory audits. Choose failure modes by event class and service requirements.

## 12. Sampling, rate limits, and event filtering

Sampling lowers cost and volume yet can discard critical events. Misconfigured filters can strip out all authentication failures, permission denials, or admin changes.

Principles:

- Never arbitrarily sample mandatory audit/security events.
- Sample traces/diagnostics per policy, optionally prioritizing errors and high latency.
- Rate-limit repetitive logs to curb flooding while preserving counters/summaries.
- Enforce quotas per service/tenant and per severity.
- Record metadata indicating events were sampled or dropped.
- Review filter rules and test with event fixtures.
- Alert on abrupt volume swings or disappearing categories.
- Protect filter configs with RBAC/approvals commensurate with log levels.

Attackers can deliberately trigger log floods to fill buffers or bury events. Rate limits must deter abuse without letting a single principal drop all security events; use aggregation, counters, and high-priority channels.

## 13. Retention, rotation, archival, and deletion

Retention balances investigative needs, cost, privacy, and compliance mandates. Too-short retention destroys evidence; excessive retention widens exposure and risks policy violations.

Define for every log type:

- Retention periods and approval bases.
- Hot/warm/cold storage and archive tiers.
- Time- or size-based rotation.
- Compression and encryption.
- Backup/replication regions and accounts.
- Legal holds or investigation holds.
- Deletion workflows and deletion evidence.
- Permissions to extend retention and change audits.

### 13.1. Safe rotation

File rotation must handle atomic renames, file permissions, ownership, and logger reopening. Never give rotated files broader permissions than active files; prevent symlinks or path overrides from redirecting logs to unauthorized locations. Verify logrotate/agent coordination to avoid event loss or duplication.

### 13.2. Retention differs by log class

Debug logs typically need short retention; audit/security events may require longer retention per policy. Never apply a single TTL across every type. Under legal holds, prevent deletion strictly within scope while keeping access restricted.

### 13.3. Deletion and copies

Deleting an index does not automatically purge archives, backups, replicas, local spools, or exports. Inventory all copies and define deletion propagation. When immediate deletion is blocked by immutable retention/legal hold, document reasons, expirations, and access controls during the hold.

## 14. Access control for log data

Logs can contain sensitive data and internal operational traces. Viewing permissions must be restricted by role, service, tenant, classification, and purpose. Administering logging settings differs from reading logs; never grant both by default.

Reference roles:

- **Log viewer:** reads logs for assigned services/environments.
- **Security analyst:** queries security events within incident scopes.
- **Auditor:** reads audit records per mandate without altering contents.
- **Log operator:** manages pipelines, indexes, and retention within scope.
- **Logging config editor:** modifies assigned levels/filters/sinks.
- **Platform administrator:** manages identities/policies; tightly restricted.

Controls:

- Enforce SSO/MFA on consoles and dashboards.
- Separate search, view, export, delete, retention change, and config edit permissions.
- Restrict queries by tenant/service/region and data classification.
- Mask sensitive fields in UIs and APIs; require separate permissions to unmask.
- Control log exports and archive downloads.
- Audit sensitive searches, exports, shares, and permission changes.
- Review service accounts, vendor access, and temporary access.
- Revoke permissions upon user/service offboarding.

### 14.1. Search and query authorization

Do not guard only dashboard UI access. Query APIs, saved searches, alert rules, export endpoints, and direct index accesses must all enforce authorization. Prevent users from editing query DSLs or index names to bypass tenant filters. Saved queries need clear owners, visibility, and scopes.

### 14.2. Log access is a sensitive action

Reading logs can reveal who logged in, which systems are failing, or accidentally logged tokens. For sensitive investigations, require reasons/tickets, time-bound elevation, and query audits. Never let someone authorized to delete logs delete audit trails of their own actions.

## 15. Integrity, tamper resistance, and auditing

Critical logs need capabilities to detect unauthorized alteration or deletion. Options include append-only storage, immutable retention, write-once policies, hash chaining, signed batches, or separating writer and administrator permissions. Exact mechanisms depend on platforms and threat models.

Principles:

- Separate workload log-writing rights from delete/retention admin rights.
- Ship security/audit logs to independent accounts or systems where appropriate.
- Enforce immutable/WORM retention for evidentiary logs.
- Protect signing keys/hash anchors in KMS/HSM or isolated services.
- Synchronize clocks and record sequence/event IDs to detect gaps.
- Audit changes to log levels, filters, sinks, retention, access roles, and pipelines.
- Alert when audit sources are disabled, volumes drop abnormally, or log gaps appear.
- Test restoration/verification to ensure evidence remains usable.

Hashes or signatures cannot prove log accuracy if an application was compromised prior to emitting events. Integrity protects data downstream of collection; combine with endpoint security, trusted timestamps, source identities, and monitoring.

## 16. Dynamic logging configuration and runtime overrides

Logging settings can update via file reloads, remote configs, admin APIs, feature flags, or orchestrators. Every write path requires identity, scope, validation, approval, expiration, and auditing.

Controls:

- Designate a source of truth for each setting.
- Separate read, edit, approve, and publish permissions.
- Restrict dynamic levels by logger namespace and maximum allowed verbosity.
- Block disabling security/audit channels via routine configuration.
- Validate sink endpoints, filter expressions, retention, and formatter schemas.
- Use revisions/ETags and atomic applies to avoid lost updates.
- Enforce TTLs on debug overrides with automatic reversion.
- Monitor effective configs across every instance.
- Record independent before/after audits on changes.
- Re-verify after restarts, scale-outs, and redeployments.

### 16.1. Emergency debug

Emergency debug requires an incident/ticket, owner, component scope, max log level, expiration, and approver. Before enabling, verify redaction and sink protections; restrict payloads; alert on enablement; auto-revert; then inspect and purge surplus debug data per policy. Never enable `TRACE` across all of production merely to diagnose a specific bug.

### 16.2. Security invariants

Never let routine runtime logging settings disable mandatory audits, delete centralized logs, redirect collectors to unapproved destinations, or bypass secret redaction. If valid exceptions exist, require dedicated policies, dual approval, short durations, and compensating controls; certain invariants should permit no overrides.

## 17. Logging agents, sidecars, and host configuration

Agents/sidecars read log files, container stdout, journald, or event streams and forward them to collectors. They often hold read access across many workloads and network egress; if compromised, attackers can read logs or exfiltrate data.

Controls:

- Run agents with minimal identities and filesystem permissions.
- Mount log paths read-only whenever possible; never mount host roots or unneeded secret directories.
- Restrict namespaces/tenants an agent may read.
- Pin and patch agent images/versions; verify signatures/provenance.
- Protect agent config files, endpoints, and credentials.
- Enforce TLS/mTLS and egress allowlists.
- Bound CPU/memory/disk and buffer sizes.
- Never grant agents permissions to alter application configs or workload specs unnecessarily.
- Audit agent upgrades, config edits, and credential rotations.

For Kubernetes, inspect DaemonSet/sidecar service accounts, `hostPath`, privileged modes, `hostPID`/`hostNetwork`, RBAC, and Secret mounts. For VMs, inspect systemd units, file permissions, local sockets, and log directory ownership.

## 18. Performance, cost, and log flooding

Logging impacts latency, CPU, memory, disk, and networking. Debug levels, stack traces, large payloads, or synchronous sinks can slow request paths. Attackers can also trigger bursts of error requests to cause log floods or inflate ingestion costs.

Measures:

- Prefer asynchronous logging with bounded queues and backpressure.
- Bound event sizes, stack trace lengths, and payload fields.
- Apply policy-driven sampling/aggregation to reduce duplicate events.
- Enforce rate limits per source/tenant and alert when exceeding baselines.
- Cap disk spools and monitor disk pressure.
- Never block requests indefinitely on slow sinks.
- Ensure security events receive priority and are not dropped by debug floods.
- Monitor ingestion costs, dropped events, and delivery lag.
- Load-test error bursts and collector outages.

## 19. Logging in multi-tenant and multi-region environments

Logs can span multiple tenants, regions, and workloads. Decide storage locations, access permissions, partitioning, and cross-region transfer rules.

Principles:

- Verify tenant context from workloads/principals, never trusting message fields.
- Partition indexes/namespaces by tenant or enforce mandatory authorization filters.
- Control queries, dashboards, and exports to prevent cross-tenant searches.
- Select regions per data residency and contracts.
- Never replicate logs to unapproved regions/vendors.
- Separate encryption keys/access policies by data domain when needed.
- Consider metadata leakage through index names, filenames, and alert titles.
- Review vendors/subprocessors and retention across all replicas.

## 20. Scoped logging setting testing

Testing must define in-scope applications, environments, loggers, config sources, collectors, storage, dashboards, and principals. Use synthetic data and test sinks; never enable debug in production or inject real secrets into logs to test redaction.

Appropriate verification steps:

1. Reconcile inventories against effective logger levels, namespaces, sinks, and agent configs.
2. Test permissions to modify log levels/filters/sinks/retention using test principals.
3. Verify security/audit events continue recording when application log levels change.
4. Use fake canary tokens to test redaction in applications, agents, and collectors.
5. Test CR/LF, Unicode, control characters, and oversized payloads for log injection/encoding.
6. Verify structured schemas, timestamps, correlation IDs, and parser compatibility.
7. Verify TLS, certificate validation, workload identities, and egress allowlists.
8. Test tenant partitioning/query authorization and dashboard/export permissions.
9. Simulate collector outages, full buffers, retries, and disk pressure.
10. Confirm sampling/filters do not drop mandatory security events.
11. Test rotation, retention, archival, legal holds, and deletion behavior.
12. Test dynamic debug overrides with TTLs, approvals, alerts, and auto-reversion in staging.
13. Verify audit logs of logging configuration changes are stored independently.
14. Verify integrity/immutability and detection of log gaps or tampering.
15. Reconcile emitted events, collector-received events, and stored events to detect data loss.

Never put real credentials into logs, redirect production sinks to external endpoints, or delete audits to prove permissions. Use canary data, test tenants, isolated collectors, and authorized test principals.

## 21. Common attack paths

| Starting point | Weak condition | Potential impact path |
|---|---|---|
| Compromised operator token | Permitted to alter levels/filters/sinks | Disables security events or redirects logs elsewhere |
| Debug enabled across production | Lacks TTL/redaction | Secrets/PII written to logs readable by many |
| Client-supplied sink endpoint | Lacks allowlist/TLS validation | Logs sent to attacker-controlled collector |
| Agent with broad host rights | Can read many files/secrets | Agent compromise leads to out-of-scope data harvesting |
| Overly broad filter rule | Security events untested | Authentication failures or audits dropped |
| Overly broad log access role | Lacks tenant/field authorization | Users read logs or PII of other systems |
| Plain text user input | Unescaped CR/LF/control chars | Log forging and concealing events |
| Buffer full from flood | Lacks priority/backpressure | Security events lost or application slowed |
| Unauthorized retention reduction | Lacks audit/approval | Evidence purged before investigation |
| Audit modified on same sink | Operator can delete admin logs | No evidence remains of logging config changes |
| Secrets inside exceptions | Redaction covers only regular messages | Tokens/passwords leak via stack traces |
| Shared multi-tenant index | Query filter unenforced | Cross-tenant log disclosure |

## 22. Finding prioritization and remediation guidance

| Finding | Potential impact | Initial remediation |
|---|---|---|
| Security/audit logger can be disabled | Loss of detection and evidence | Separate channels, enforce invariants, and audit independently |
| Dynamic `DEBUG`/`TRACE` lacks expiry | Long-term secret/PII logging | Narrow scope, TTL, redaction, alerts, and auto-revert |
| Log destination not allowlisted | Data exfiltration | Destination registry, TLS verification, and egress controls |
| Redaction relies on simple regexes | Secrets leak via nested fields/exceptions | Schema-aware redaction and canary tests |
| Formatter concatenates strings manually | Log injection/parser confusion | Structured serializers and control-character handling |
| Agent holds broad host read access | Compromise leaks logs/secrets across workloads | Least privilege, read-only mounts, and dedicated identities |
| Sampling drops sensitive events | Security events miss SIEM | Protected event classes and filter rule tests |
| Retention too short or unaudited | Evidence lost prior to investigation | Policies per log class, approvals, and immutable archives |
| Log viewers hold broad export/delete rights | Data leaks or evidence destruction | Separate search/view/export/delete and audit |
| Tenant filter only in UI | Cross-tenant log access | Enforce query authorization at API/storage |
| Unalerted buffer overflows | Silent log loss | Bounded queues, drop metrics, priority, and alerts |
| Missing audits for logging config | Unable to identify actor | Independent audits with before/after/revision |

Prioritize controls enabling silencing security/audits, redirecting sinks, cutting retention, removing redaction, or broadly reading/exporting sensitive logs. Debug settings also rank high when applications handle payloads, tokens, or personal data.

## 23. Example logging policy

The following YAML illustrates a baseline for a production API. Fields illustrate policy structure; real frameworks and collectors have their own schemas.

```yaml
logging_policy:
  application: orders-api
  environment: production
  owner_team: orders-platform
  logger:
    root_level: INFO
    allowed_dynamic_levels:
      - INFO
      - WARN
      - ERROR
    protected_categories:
      - security.audit
      - authentication.events
    protected_categories_disable: prohibited
  format:
    type: structured-json
    schema_version: 2
    timestamp: utc
    encoding: utf-8
  fields:
    allowlist:
      - event_name
      - severity
      - service
      - request_id
      - trace_id
      - outcome
      - error_code
    raw_request_body: prohibited
    authorization_header: prohibited
  redaction:
    secret_fields: required
    personal_data: policy-based
    exception_messages: sanitized
  destination:
    collector: approved-central-collector
    transport: tls
    certificate_validation: required
    egress_allowlist: required
  buffering:
    async: true
    queue_limit: policy-defined
    security_event_priority: high
  retention:
    application_log: policy-defined
    security_event: policy-defined
    audit_log: immutable-policy-defined
  access:
    viewer_scope: service-and-environment
    export_requires_approval: true
    delete_requires_separate_role: true
  dynamic_override:
    require_reason: true
    max_level: DEBUG
    max_duration_minutes: 30
    auto_revert: required
    audit_channel: independent
```

Declared metadata does not prove enforcement. Verify actual logger frameworks, runtime override APIs, collectors, egress, storage retention, and IAM. `max_level: DEBUG` represents a time-bounded exception; never permit `TRACE` or payload logging without policy approval.

## 24. Example structured event and redaction

The following JSON illustrates a failed login event containing only required metadata:

```json
{
  "timestamp": "2026-11-28T10:15:30Z",
  "schema_version": 2,
  "severity": "WARN",
  "event_name": "authentication.failed",
  "service": "orders-api",
  "environment": "production",
  "request_id": "req-example-7f2a",
  "trace_id": "trace-example-91bd",
  "actor_ref": "pseudonymous-subject-42",
  "tenant_ref": "tenant-reference-18",
  "source_ip": "192.0.2.10",
  "reason_code": "invalid_credentials",
  "credential_value": "[REDACTED]"
}
```

This is illustrative data. Never log passwords, tokens, or raw credentials; IP addresses and pseudonymous identifiers can still qualify as personal data depending on context. Retain only fields needed for detection/investigation and apply matching retention/access policies.

## 25. Lifecycle and change management

Logging settings evolve when adding services, logger namespaces, collectors, fields, dashboards, vendors, or investigative needs. A minor formatter change can break parsers; a retention change can affect audits; a redaction change can expose data system-wide.

Reference lifecycle:

1. **Register:** identify service, log classes, owners, and purposes.
2. **Classify:** identify data that may appear and sensitivity levels.
3. **Design schemas:** select field allowlists, formatters, timestamps, and correlation.
4. **Design sinks:** register destinations, identities, transport, and regions.
5. **Design protections:** redaction, access, retention, integrity, and backups.
6. **Establish baselines:** log levels per environment and mandatory security events.
7. **Approve:** review changes to levels, filters, sinks, retention, or permissions by impact.
8. **Deploy:** publish revisions and verify across instances/agents.
9. **Monitor:** track volumes, drops, latency, parser failures, and data leakage signals.
10. **Review:** periodically inspect permissions, fields, retention, vendors, and dynamic overrides.
11. **Retire:** revoke credentials, remove sinks/agents, and handle archives per retention.

Changes triggering reviews include swapping logger frameworks, upgrading versions, adding fields, enabling debug, adding destinations, altering redaction, shifting retention, adding dashboard/export roles, updating agent images, or changing regions/vendors. Exceptions require owners, reasons, scopes, compensating controls, and expirations.

## 26. Logging setting inventory checklist

- [ ] Enumerated loggers, frameworks, namespaces, versions, and owners per service.
- [ ] Identified effective log levels and hierarchies by environment.
- [ ] Security event and audit channels protected independently of arbitrary log levels.
- [ ] Dynamic level changes enforce RBAC, scopes, reasons, TTLs, alerts, and auto-reversion.
- [ ] Formatters/schemas are versioned; structured logging uses safe serializers.
- [ ] Fields are allowlisted; raw requests/responses or full objects are not logged by default.
- [ ] Secrets, tokens, cookies, passwords, and PII are redacted prior to writing local sinks.
- [ ] Exceptions, stack traces, SQL parameters, and URL queries are checked for leakage.
- [ ] User-controlled inputs are escaped/encoded; CR/LF and control characters are tested.
- [ ] Sinks/destinations have owners, allowlists, TLS validation, identities, and egress policies.
- [ ] Agents/sidecars run with least privilege, pinned images, and restricted mounts.
- [ ] Buffers, retries, backpressure, disk quotas, and failure behavior are defined.
- [ ] Sampling/filters never discard mandatory security/audit events.
- [ ] Retention/rotation/archival/legal holds/deletion are defined per log class.
- [ ] Log storage is encrypted and enforces access policies per service/tenant/classification.
- [ ] Search, view, export, delete, and config edit permissions are separated.
- [ ] Audit logs for logging configs are stored independently with before/after/revisions.
- [ ] Integrity/immutability and detection of log gaps/tampering are verified.
- [ ] Multi-tenant query/index isolation is enforced on the backend.
- [ ] Alerts exist for debug enablement, sink changes, shortened retention, anomalous volumes, and dropped events.
- [ ] Tests use canary data, test sinks, test principals, and approved environments.
- [ ] Logging configs, agents, credentials, and destinations are reviewed when services retire.

## Conclusion

Logging settings determine which security and operational signals are generated, what data is recorded, where it is shipped, how long it persists, and who can read or alter it. Their attack surface spans logger hierarchies, dynamic levels, formatters, fields, redaction, sinks, agents, transport, buffers, sampling, retention, storage, dashboards, and admin permissions. Separate operational logs from security/audit events; enforce field allowlists and structured logging; redact prior to writing; restrict destinations; secure agents and transport; define buffer/failure behavior; and control access/retention/integrity. Dynamic debug requires scopes, approvals, TTLs, and auto-reversion; logging changes require independent auditing. When effective configs, event flows, and access controls are inventoried end-to-end, organizations preserve observability without turning logging into a data leak or an investigative blind spot.
