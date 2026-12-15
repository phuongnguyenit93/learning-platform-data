# Log access review: reviewing log and telemetry access by intended purpose

**Log access review** is the process of **inventorying, verifying, evaluating, and adjusting the actual permissions of humans, services, and third parties across logs, traces, metrics, audit events, and derived copies**. Its objective is ensuring that **only the right principals with a valid business need—within the exact system, tenant, time window, field, and action scope—may view, query, export, or administer observability data**, while recording evidence of grants, usage, modifications, and revocations.

This lesson belongs to the **Logging and telemetry** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The module focuses on **designing data classification and minimization policies** from inventory and sensitive-data labeling to purpose and sharing-scope definition; practicing **masking, collection minimization, retention, deletion, and protection of logs, copies, and test data across the entire lifecycle**. A system can lock down customer tables thoroughly yet leak sensitive information via `request.body`, `Authorization` headers, query strings, SQL bind parameters, APM spans, alert payloads, or support log exports. Thus, **logs are themselves data assets with an owner, classification, retention schedule, purpose, and access lifecycle**.

> **Principle:** Dashboard viewing permission **does not automatically grant permission to view raw logs**, investigating an incident **does not automatically grant permission to export an entire tenant**, and operating logging infrastructure **does not automatically grant permission to read the contents of every log**. The absence of an access log event **does not prove** nobody read the data if that access path was never audited.

**Learning objectives:** Learners can build inventories of logs and copy paths; classify sensitive data inside logs; construct `principal–purpose–action–scope` matrices; compute effective permissions from IAM, groups, service roles, and platform features; establish periodic and event-driven access review cycles; apply JIT, break-glass, and separation of duties; govern query/export/deletion permissions, masking, and redaction; protect audits of log access; remediate findings, revocations, retention/holds, and recovery; and design policies, Java pseudocode, SQL patterns, test cases, KPIs, tabletops, case studies, and checklists.

**Scope limits:** All policy structures, durations, review cadences, schemas, sample logs, assumed permissions, and cloud, Kubernetes, Java, SQL, or SIEM examples are illustrative. Actual permissions and log visibility depend on product versions, licenses, backends, provider configurations, and organizational context. Never treat these examples as claiming any specific product natively supports full tenant/field-level security or audits of every query. Retention and investigation timelines must follow approved obligations and schedules rather than being generalized into universal legal mandates.

## 1. What problems does log access review solve?

Logs are frequently dismissed as "technical data," yet they can contain:

- **Identifiers:** user IDs, emails, IP addresses, device IDs, cookie/session references, network addresses, or filenames embedding customer names.
- **Transaction data:** order references, invoice IDs, amounts, shipping destinations, or payment references.
- **Secrets:** bearer tokens, API keys, passwords, private keys, signed URLs, session cookies, or authorization headers.
- **Sensitive content:** request/response bodies, support notes, database exceptions, OCR text, or document snippets.
- **Operational intelligence:** network topology, hostnames, internal endpoints, database names, query patterns, or security control outcomes.
- **Linkable metadata:** trace IDs, correlation IDs, tenant IDs, and event timestamps joinable to re-identify individuals even when single fields appear benign.

If any employee holding a `read-only viewer` role in an observability platform can search by email and export a CSV of an entire year's production logs, that permission is **far broader than ordinary operational need**. Even if logs appear "masked" in the dashboard, anyone holding search API permissions or access to the underlying object bucket can still read raw records.

### Four core questions

1. **Who has access?** User, group, service account, workload identity, vendor, support/admin, or break-glass role?
2. **What can they do?** List, search, read raw, filter, correlate, decrypt, export, share, create alerts, alter retention, delete, modify audits, or manage IAM?
3. **Over which data?** Production/staging, region, tenant, log group, index, time window, source service, record/category/field?
4. **Why and until when?** Incident, on-call, troubleshooting, compliance, legal hold, approved audit, standing grant, or JIT?

**Access review inspects granted and effective permissions**, not merely dashboard open counts. An unused read grant still represents latent data exposure; a user legitimately reading logs yesterday does not prove they still need access tomorrow.

## 2. Distinguishing log access review from related activities

| Activity | Question it answers | What it cannot replace |
| --- | --- | --- |
| **Log access review** | Do an actor's effective log permissions still fit approved purpose/scope? | Does not automatically catch every mislogged PII payload. |
| **Log content discovery/DLP** | Do logs contain out-of-policy sensitive fields/categories? | Does not automatically narrow overbroad IAM or group grants. |
| **Log access auditing** | Which actor viewed, queried, exported, or changed access, and when? | Does not decide whether a grant remains justified or needs revocation. |
| **Security incident investigation** | Is an activity tied to an incident requiring inquiry? | Does not justify unlimited standing access for investigators. |
| **Retention review** | Are logs still needed, and until when may they be kept? | Does not fix overbroad viewer/export permissions. |
| **Data minimization review** | Can fields/raw payloads be omitted right at the producer? | Does not protect existing log copies already persisted. |
| **Credential/secret review** | Are tokens/keys handled safely? | Does not verify user permissions into SIEM/log buckets. |
| **Access certification/attestation** | Does the owner confirm a grant is right or must be dropped? | Rubber-stamping approvals without checking effective access is inadequate. |

**Both content and permissions must be governed together.** Passwords should never be logged at all; yet once a secret has been logged, shrinking viewer roles alone is insufficient—coordinate authorized secret remediation, stop the producer, and handle existing copies per retention and hold rules.

## 3. Classifying logs and telemetry by sensitivity

Labeling all logs `PUBLIC` "because the system is internal-only" is hazardous. Classification must reflect **actual content, origin, purpose, and linkability**.

| Telemetry type | Examples | Risk of broad access |
| --- | --- | --- |
| **Application access log** | Endpoint, status, user/tenant ref, IP. | Tracking individuals and behavior; URLs leaking query strings. |
| **Business event log** | Order states, payment refs, device states. | Exposes transactions, customers, and business activity. |
| **Security audit log** | Privilege grants, failed logins, sensitive-field access. | Reveals defensive controls, identities, and investigation targets. |
| **Distributed trace/APM** | Span attributes, headers, SQL statements, exceptions. | Request payloads, tokens, internal architecture. |
| **Database log/audit** | SQL literals/bind values, slow queries, CDC errors. | Replicates record data into logs despite protected tables. |
| **Infrastructure log** | Host/Kubernetes events, paths, environment details. | Secret configs, topology, pod names encoding tenant info. |
| **Metrics/labels** | Request counts by user/email, high-cardinality tags. | Metric labels become exportable personal data. |
| **DLP/SIEM alerts** | Matched snippets, affected records, investigator notes. | Spawns secondary PII/secret copies in case trackers. |
| **Network/proxy logs** | Full URLs, remote IPs, paths, and User-Agents. | Bearer tokens in query strings or behavioral profiling. |
| **Support diagnostic bundles** | Crash dumps, logs, traces, config snapshots. | Packages far more data than a ticket needs. |

### Classification of a log stream

A log stream should be classified by the **highest protection tier among fields it actually carries**, combined with **context and time horizon**. Redacting data lowers exposure without making the stream public: timestamps, user refs, and business events may still remain sensitive.

**Producer labels are not unconditionally trustworthy**. If an application tags a stream `INTERNAL` while emitting bearer tokens, scanners/owners must file a finding and remediate rather than letting broad roles read it simply because the label is stale.

## 4. Data inventory: where do logs exist?

The initial log entry is usually **just one** of many persisted copies.

| Layer | Source or copy | Permissions to inspect |
| --- | --- | --- |
| **Producer** | Spring Boot logger, web proxy, DB audit, Kubernetes `stdout`. | Source config, log levels, redaction/filters. |
| **Collector/agent** | Fluent Bit, OTel Collector, sidecars, node daemons. | Container log reads, local buffering, credentials, egress. |
| **Transport/queue** | Brokers, ingest APIs, DLQs, retry queues. | Topic/consumer-group ACLs, payload retention, and exports. |
| **Processing** | Parsing, enrichment, sampling, redaction pipelines. | Rule configs, raw-buffer access, error payloads. |
| **Hot index** | SIEM/search/log platforms, APM backends. | Queries, field-level access, tenant/data spaces. |
| **Warm/cold archive** | Object buckets, managed archives, immutable stores. | List/Get/Restore/Export/Delete versions, IAM/KMS. |
| **Derived outputs** | Dashboards, saved searches, scheduled reports, CSV/PDF. | Share permissions, recipients, expiration, and offline copies. |
| **Alert/case systems** | DLP findings, on-call alerts, incident notes. | Matched snippets, notifications, external integrations. |
| **Backup/replica** | Cross-region log copies, snapshots, DR recovery points. | Secondary access paths, keys, and retention. |
| **Non-production** | Test replays, staging, developer laptop bundles. | Synthetic-only defaults, approved exceptions, and cleanup. |

**Revoking a SIEM role does not retract an already-exported CSV file**. Access reviews must cover **saved dashboards, scheduled deliveries, object archives, integrations, support bundles, and shared links**.

### Minimum metadata in the data map

```yaml
telemetry_asset:
  asset_ref: service_checkout_prod_logs
  owner_ref: checkout_observability_owner
  classification: CONFIDENTIAL
  expected_data_categories:
    - OPERATIONAL_EVENT
    - ACCOUNT_REFERENCE
  prohibited_payload_categories:
    - PASSWORD_OR_ACTIVE_SECRET
    - FULL_PAYMENT_CREDENTIAL
    - RAW_REQUEST_BODY
  purpose_refs:
    - SERVICE_TROUBLESHOOTING
    - SECURITY_INVESTIGATION
  environments:
    - production
  storage_targets:
    - scoped_search_index
    - restricted_archive
  retention_ref: approved_log_schedule
  access_policy_ref: checkout_log_read_policy_v4
```

This is an **illustrative catalog**. Listing `prohibited_payload_categories` does not guarantee the stream is clean until producer/ingest coverage is verified. Opaque IDs in catalogs still require linkability and retention governance.

## 5. "Can access" must reflect effective permissions

A dashboard user roster does not equal actual effective permissions. Real access paths may include:

- Direct user grants inside the log platform.
- Nested group memberships, inherited RBAC, organization-wide viewers.
- Service/robot tokens, API keys, integration credentials, and workload identities.
- Privileged admins, root, superusers, support staff, and delegated access.
- Saved searches, scheduled report owners, shared dashboards, and external share links.
- Raw log indexes or object archives residing in another account or cloud.
- Restores, snapshots, read replicas, or data warehouses ingesting logs.
- Cross-tenant access via roles, dynamic index patterns, or backend wildcards.
- IAM/KMS grants enabling decryption hidden from the log UI.
- Break-glass roles and unexpired temporary grants.
- Provider-specific bypass paths and emergency/admin support planes.

**"Read-only" does not mean low risk.** A `read-all-logs` grant still enables mass exfiltration of secrets or PII even without write permission. Conversely, `manage-retention` can destroy evidence without permitting payload reads. Every distinct action must be evaluated separately.

## 6. Actor – purpose – resource – action – condition model

Every authorization decision should bind all seven components:

| Component | Question | Example |
| --- | --- | --- |
| **Actor** | Who is the authenticated principal? | On-call engineer, incident investigator, logging agent. |
| **Role/assignment** | Which team, ticket, or on-call shift applies? | Active checkout on-call, ticket `INC-DEMO-031`. |
| **Purpose** | Why is viewing needed? | Production troubleshooting, security incident. |
| **Resource** | Which log group, tenant, environment, index, field? | Checkout production logs for Tenant A. |
| **Action** | Search, summary view, raw view, export, delete, retention edit? | `SEARCH_MASKED` differs from `EXPORT_RAW`. |
| **Condition** | Time window, approval, severity, device, location, JIT? | Grant expires automatically after incident window. |
| **Obligations** | Mandatory redaction, time bounds, audit, export denial? | No raw tokens, row/field projection, request-level audit. |

### Example matrix by purpose

| Actor/purpose | Masked application log | Raw request content | Security audit metadata | Archive export |
| --- | --- | --- | --- | --- |
| Checkout on-call, active ticket | Scoped by service/time window. | **Denied by default**. | Within approved scope. | Only via separate action. |
| Support agent, assigned customer ticket | Minimal summary fields. | No. | Denied by default. | No. |
| Security incident responder | Scoped by incident. | Separate JIT only if truly needed. | Scoped with detailed audit. | Restricted evidence workflow. |
| SRE platform | Health/ingest/retention metrics. | Denied by default. | Operational metadata. | Denied by default. |
| Compliance reviewer | Attestation reports, metadata/aggregates. | Only justified exceptions. | Authorized review. | Requires separate approval. |
| Vendor support | Data-minimized diagnostic bundle only. | Denied by default. | Denied by default. | Time-limited scoped transfer. |
| Collector workload | Write/forward from approved sources. | No broad search rights needed. | No viewer entitlement needed. | No. |
| Backup/DR operator | Restore/copy per runbook. | No automatic raw query access. | Operational metadata. | No ad-hoc external export. |

**Granularity depends on the backend**: some platforms lack field-level denies or purpose-bound roles. When unsupported, **split indexes/tenants/streams, build projection views or query gateways**, or isolate Restricted data in a dedicated store rather than writing unenforceable paper policies.

## 7. Distinct permissions to separate during review

| Logical permission | Risk | Appropriate control |
| --- | --- | --- |
| `LIST_LOG_ASSETS` | Reveals service/tenant names and topology. | Scope metadata visibility by team. |
| `SEARCH_MASKED` | Correlates behavior or infers from counts. | Field allowlists, scoping, rate/query audits. |
| `VIEW_RAW_EVENT` | Exposes PII, secrets, raw payloads. | JIT + explicit purpose + restricted review. |
| `SEARCH_BY_SUBJECT` | Reconstructs personal activity across systems. | Purpose checks, query guards, record/tenant auth. |
| `EXPORT_QUERY_RESULTS` | Creates independent hard-to-revoke copies. | Approval, recipient, field/time scope, artifact TTL. |
| `CREATE_SCHEDULED_REPORT` | Streams data continuously to email/SaaS. | Review recipients/channels and expiration. |
| `SHARE_DASHBOARD` | Exposes queries/data to external users/tenants. | Resource sharing and row/field policies. |
| `MANAGE_INDEX_OR_PIPELINE` | Can disable redaction or alter routing. | SoD, IaC review, and audit logging. |
| `CHANGE_RETENTION` | Can over-retain data or destroy evidence early. | Retention authority, change approval, hold guards. |
| `DELETE_LOGS` | Destroys audits/evidence or disposes excess copies. | Narrow scope, legal holds, provider checks. |
| `CHANGE_ACCESS_POLICY` | Can self-grant `read-all`. | Privileged workflow, independent review, audit. |
| `DECRYPT_ARCHIVE` | Bypasses cold-log protection. | Dedicated key policy and per-action grants. |
| `RESTORE_LOG_BACKUP` | Spawns new raw copy outside serving bounds. | Isolated restore + current access policies. |
| `READ_AUDIT_OF_LOG_ACCESS` | Views investigator and principal activity. | Dedicated scope, never open to all viewers. |

Inspect **"indirect" permissions** too. An engineer lacking `VIEW_RAW_EVENT` in the UI who holds `GetObject` on the archive bucket plus KMS `Decrypt` can still read raw payloads.

## 8. Policy enforcement and evidence architecture

```mermaid
flowchart TD
    S["User / support / workload"] --> IAM["Identity + assignment + JIT approval"]
    IAM --> PEP["Log query/export gateway or platform PEP"]
    CAT[("Data map: classification + tenant + owners")] --> PDP["Policy decision"]
    PAP["Versioned policy + review cadence"] --> PDP
    IAM --> PDP
    PDP --> PEP
    PEP --> READ["Scoped search/metadata/field projection"]
    READ --> HOT[("Hot log index")]
    READ --> ARCH[("Archive with separate IAM/KMS")]
    PEP --> EXPORT["Approved scoped export artifact"]
    PEP --> AUD[("Minimal audit of log access")]
    EXPORT --> AUD
    AUD --> DET["Abnormal query/permission/export monitoring"]
    DET --> REV["Independent access reviewer"]
    REV --> FIX["Revoke/reduce/expire + verify"]
    FIX --> IAM
```

- **PAP:** access policies, owners, approvals, and versions.
- **PIP:** identity, team/ticket, classification, purpose, tenant, data source, resource state.
- **PDP:** permit/deny/review decisions and obligations.
- **PEP:** actual enforcement point for permissions, field projection, query bounds, export controls, and auditing.

**If the PEP cannot enforce mandatory masking or tenant scoping, never fail open to raw logs**. If a backend lacks field-level controls, establish a compensating boundary before granting access.

## 9. Trust boundaries across logging systems

A log pipeline traverses multiple boundaries:

1. Container/process → node/container logs.
2. Node → collector daemonset/sidecar.
3. Collector → broker/ingest API.
4. Ingest → index/search/observability SaaS.
5. Index → dashboards/query results.
6. Index → export artifacts or scheduled reports.
7. Index/archive → backups, cross-region copies, DR.
8. DLP alerts → SIEM cases, tickets, email, pagers.
9. Raw diagnostic bundles → vendor support.

At every hop, ask **which principals can access payloads before and after transformation**, and who can **disable redaction, replay events, or read temporary buffers**. Controls enforced solely at the dashboard miss object archives, raw APIs, collector spools, and downstream integrations.

### Example leakage path

A Spring Boot exception containing `Authorization: Bearer ...` prints to `stdout`. The collector ships raw events into the central index; the dashboard masks headers, yet a replay bucket in Region B retains the unredacted JSON. An engineer holding `GetObject` and KMS decrypt rights reads the token despite lacking raw-view UI permissions.

**Remediation must start at the producer and pipeline**, alongside tightening permissions on existing copies. Never treat dashboard CSS masking as a security boundary.

## 10. Minimize log content before granting access

Recommended priority order:

1. **Do not collect/emit unneeded fields:** request bodies, passwords, raw tokens, full payment credentials.
2. **Allowlist structured fields:** event types, outcomes, service refs, trace refs, purpose-bound tenant refs.
3. **Redact/tokenize early** before logs exit the process or trust boundary.
4. **Route sensitive streams separately** into restricted storage and dedicated audit pipelines when needed.
5. **Mask/omit at query/response time** by purpose; never send raw payloads to clients to hide in the UI.
6. **Restrict access and exports** across storage, indexes, archives, and integrations.
7. **Enforce retention and deletion** by log class and record purpose.
8. **Review periodically** for classification/permission drift and excess-data emission.

### Why query-time masking alone falls short

- Raw events may sit in archives, buffers, or DLQs.
- Searching/filtering against hidden fields can create an **inference oracle**.
- Query APIs or scheduled exports may bypass UI masking.
- Credentials already written to logs may need revocation/rotation, not mere hiding.
- Users holding backup-restore or KMS-decrypt permissions can read raw records.
- Incident alerts may already have pasted matches into tickets and chats.

**Log access review cannot fix overcollection through RBAC alone**. Pair reviews with producer minimization, retention enforcement, and copy remediation.

## 11. Log access review is not just quarterly recertification

Reviews should trigger from multiple signals:

| Trigger | When review is required | Action required |
| --- | --- | --- |
| **Scheduled review** | On risk-aligned cadence approved by governance. | Inspect all active grants and exceptions. |
| **User changes team/role** | Leaves on-call or transfers teams. | Strip production log access; re-approve new scope. |
| **Offboarding** | Employee/vendor departs or contract ends. | Revoke direct/group/JIT grants, scheduled reports, shared links. |
| **Incident closed** | Investigation wraps or grant purpose expires. | Expire raw log access; retain scoped evidence only per retention. |
| **New log source** | New service writes into a shared index. | Classify, define access boundaries, set field projections. |
| **Schema/field drift** | Producer adds headers, bodies, or account IDs. | Revisit classification, PEP rules, and retention. |
| **Privilege change** | Wildcard grant, admin role, or new group nesting. | Require approval and effective-permission scan. |
| **New export integration** | Dashboard routes reports to SaaS/partners. | Review recipients, TTL, field scope, and external contracts. |
| **Region/account migration** | Index/archive moves across accounts/regions. | Reassess IAM/KMS, retention, geo-boundaries, and viewers. |
| **Unusual access** | Off-hours bulk searches or multi-tenant queries. | Risk triage and step-up/revocation per runbook. |
| **Policy/retention update** | Log category changes purpose or hold status. | Re-check grants, archives, existing copies, and jobs. |
| **SaaS/vendor change** | Support delegation or new integration added. | Review recipients, DPA/contracts, and vendor visibility. |

**Do not assume "every 90 days" is a mandatory universal rule**. Governance and risk owners set cadences per grant risk, pairing them with **immediate event-driven reviews**—raw security logs and privileged grants typically warrant tighter cycles than aggregate viewers.

## 12. Pre-review: gathering auditable permission evidence

Before owners attest, assemble a well-scoped snapshot covering:

- Asset/index/log group, region/account/environment, classification, and owner.
- Direct user grants and role assignments.
- Effective inherited groups, nested memberships, and ABAC conditions.
- Service accounts, API keys, tokens, managed identities, and expiration dates.
- Privileged/admin paths, break-glass grants, and delegated vendor access.
- IAM/KMS/storage permissions covering archives and backups.
- Dashboards, shared saved searches, scheduled exports, and their recipients.
- Approved purpose, incident/change tickets, and last-used scope where reliable.
- Recent access events, query/export volumes, and privilege mutations.
- Active exceptions, current holds, retention policies, and open findings.
- Data movement/lineage: where logs mirror, stream, or export.
- Provider visibility/coverage limits and unobservable paths.

**"Last used = never" does not automatically mean safe to delete** for cold DR roles or emergency-response identities. Likewise, **"last used recently" does not prove legitimacy** if an account queried out-of-scope records. Evaluate purpose and role fit, never usage telemetry alone.

## 13. Reviewing individual grants: verifying necessity, scope, and duration

Reviewers should walk through these questions:

1. Which **account, group, or service** holds this grant, and is its owner verified?
2. Is the person/service still active on the relevant team, incident, or on-call rotation?
3. Is there an **approved purpose** for this data category and environment?
4. Does the action exceed need—for example `VIEW_RAW` or `EXPORT_ALL` where `SEARCH_MASKED` suffices?
5. Is scope too wide across **tenants, time windows, services, regions, index patterns, fields, or recipients**?
6. Does access arrive via direct grant, group inheritance, super-admin role, or backup/KMS routes?
7. Can standing access be downgraded to **JIT or time-limited grants**?
8. Are there scheduled exports or external copies requiring independent termination?
9. Does the grant carry an explicit **expiration and recertification owner**?
10. After revocation/reduction, is **effective access verified alongside operational impact**?
11. For retained grants, can the reviewer cite a **specific justification and evidence ref** instead of clicking "approve all"?
12. Are uninspectable paths explicitly marked **`UNKNOWN` / coverage gap**?

### Review decisions

| Decision | Interpretation |
| --- | --- |
| `APPROVE_SCOPED` | Needed, matching resource/action/purpose and duration. |
| `REDUCE_SCOPE` | Partially needed; narrow fields, tenants, times, exports, or groups. |
| `REPLACE_WITH_JIT` | Infrequently needed; convert to ticket/on-call JIT grants. |
| `REVOKE` | No longer needed, principal inactive, or grant unapproved. |
| `ESCALATE_REVIEW` | Unclear owner, label, purpose, or legacy admin/bypass path. |
| `RESTRICT_PENDING` | High-risk grant awaiting review; restrict per approved runbook. |
| `EXCEPTION_WITH_EXPIRY` | Exception backed by authority, exact scope, rationale, and review date. |
| `UNKNOWN_COVERAGE` | Insufficient effective-access evidence; never mark compliant. |

**Reviewer approval is a decision, not enforcement.** A grant marked `REVOKE` remains incomplete until IAM, log platforms, KMS, pipelines, and related API tokens are updated and verified.

## 14. Effective permissions: analyzing IAM, RBAC, ABAC, and inheritance

An access matrix might show `alice_demo` holding only `SUPPORT_VIEWER`, yet she also belongs to `production-observability`, inheriting `SEARCH_ALL`. Concluding "least privilege" from one UI role misses reality.

### Components to evaluate

| Component | Example | What to verify |
| --- | --- | --- |
| **Direct grant** | User granted `VIEW_LOGS` on index X. | Approval/purpose, expiry, field masks, and scope. |
| **Group inheritance** | Group A belongs to Group B holding `EXPORT_LOGS`. | Multi-hop effective access and membership drift. |
| **ABAC conditions** | Access active only while on-call with open ticket. | Trusted attribute sources and runtime enforcement/expiry. |
| **Resource wildcards** | Role `logs:*` or `index-prefix-*`. | Do newly created indexes/tenants/fields fall under the wildcard? |
| **Service tokens** | CI reporter holds API key reading production logs. | TTL/rotation, true scopes, unused tokens. |
| **Backup/storage IAM** | Archive `GetObject` + KMS `Decrypt`. | Bypasses UI masking and query gateways. |
| **Organization admins** | Privileged operators managing IAM. | Privilege escalation or self-granted viewer rights. |
| **External support** | Delegated vendor troubleshooting access. | Contract/region/tenant bounds, session controls, offboarding. |
| **Shared dashboards** | Other viewers open a saved search. | Under whose identity does the query execute? Is it proxying permissions? |

### Conceptual effective-access model

```text
effective_permission(actor, action, resource, context) =
    direct_grants
  + inherited_group_and_role_grants
  + delegated_or_service_credentials
  + resource_and_key_permissions
  + admin_or_bypass_capabilities
  - explicit_denies_and_enforced_conditions

review_required =
    effective_permission
    is broader than approved(actor, purpose, action, resource, time)
    OR sufficient coverage evidence is missing
```

This is an **audit checklist model**, not a universal IAM evaluator across platforms. Real IAM systems implement explicit-deny precedence, permission boundaries, organization policies, session constraints, resource policies, role chaining, and complex conditions. Reviewers must use **provider-accurate policy simulators/inspectors**, not naive role addition.

### Why wildcards are treacherous

A grant for `READ checkout-*` may initially cover only redacted access logs. Months later, a developer introduces `checkout-payment-debug` holding SQL bind values or `Authorization` headers. If wildcards silently sweep in the new index, legacy viewers immediately see sensitive records **with zero review**. Asset onboarding must prevent this via strict namespaces/allowlists and mandatory reapproval on new indexes or schemas.

## 15. Segregation of Duties: platform operation vs. data reading

Critical duties should not concentrate unchecked powers in one principal:

| Duty | Needed permissions | Should be separated from |
| --- | --- | --- |
| Logging platform operator | Ingest health, index lifecycle, cluster config. | Routine raw PII search/export. |
| Data/security analyst | Scoped search/audits, investigation evidence. | IAM grant admin and unreviewed deletion. |
| Compliance reviewer | Review grant/retention metadata and attestations. | Self-granting raw rights and self-approving. |
| Privacy/data owner | Confirm purpose, log categories, retention. | Modifying audit evidence during investigations. |
| Key administrator | KMS configuration and scoped grants. | Routine export of decrypted log archives. |
| Backup/DR operator | Recovery points and isolated restores. | Pushing raw restores to dev/test or public query. |
| Incident commander | Coordination and escalation decisions. | Unilaterally waiving legal rules or unlimited raw reads. |
| Service developer | Query masked logs for owned services. | Cross-tenant or org-wide log access. |

**SoD does not mean operators can never inspect logs.** Emergency troubleshooting can use **JIT access scoped by justification, approver, window, and audit**, instead of permanent broad viewer roles. Compliance reviewers generally work with metadata and redacted views without plaintext.

## 16. JIT, on-call, and break-glass: granting just enough access briefly

An on-call engineer resolving an outage may need temporary log query access without holding year-round raw privileges.

### Illustrative JIT workflow

1. Actor authenticates strongly with a valid team/on-call assignment.
2. Submits an **access request** citing incident/ticket ref, asset/log group, tenant, time window, action, and field-level need.
3. PDP/owner evaluates **classification, necessity, and whether less sensitive fields suffice**.
4. If permitted, provisions a **scoped, expiring grant** via IAM/platform PEP.
5. Queries/exports flow through auditing, rate/volume limits, and redaction obligations.
6. When TTL expires or the ticket closes, access terminates automatically and **revocation propagation** is verified.
7. Owner reviews actions and exceptions post-session—without archiving raw query results just for review.

### Break-glass essentials

- Pre-approved trigger conditions and runbooks, reserved for severe incidents requiring immediate action.
- Verified actor identity plus step-up/MFA wherever supported.
- Scoped to exact actions/resources for minimal duration—never `READ_ALL_LOGS_FOREVER`.
- Immediate alert to independent overseers upon activation.
- Tamper-resistant audits the invoking actor cannot easily edit or delete.
- Post-use review: were actions proportionate, did exports happen, and did the grant expire cleanly?
- Pre-designed and tested **degraded mode** when the IdP/PDP fails—never falling back to "allow all."

**Never trust `emergency=true` sent by an API caller or log query**. Break-glass requires an authoritative workflow and runtime grants enforced at the PEP.

### Cold access accounts

DR accounts may show **zero recent usage yet remain essential**. Reviews must evaluate recovery readiness, dual control during disasters, and drill records rather than revoking blindly based on `last_used`.

## 17. Query access review: output fields are not the whole story

Even with masked fields, queries can infer sensitive behavior through result counts, filters, sorting, error distinctions, and timing.

| Risk vector | Example | Control direction |
| --- | --- | --- |
| **Search by identity** | Checking whether an email/user appears on a specific date. | Purpose-bound search, tight actor scoping, query audits. |
| **Small group counts** | Aggregates narrowing to 1 user or rare tenant. | Minimum thresholds, aggregate reviews, query caps. |
| **Time correlation** | Joining trace IDs against user sessions and payment events. | Role/purpose controls and field minimization. |
| **Raw query strings** | URLs carrying `?token=...` or PII. | Do not ingest unneeded raw query strings; redact pre-index. |
| **Saved query sharing** | Sensitive saved search shared with broader viewers. | Inspect ACLs, execution identity, and exports. |
| **Pagination extraction** | Many small `GET` pages scraping full logs. | Subject/tenant rate and volume anomaly detection. |
| **Unauthorized search errors** | Differing `"not found"` vs. `"forbidden"` messages. | Uniform denial responses hiding resource existence. |
| **Field discovery** | Listing schema/field names of restricted indexes. | Scope metadata APIs and field allowlists. |
| **APM trace linkage** | Trace refs joining into raw DB bind parameters. | Filter sensitive span attributes and isolate access. |

**Query audits should not store verbatim search strings when those strings carry tokens, emails, or PII**, unless specifically approved and strictly secured. Usually auditing **query category, resource, purpose, filter types, time window, result count bucket, outcome, and opaque query ref** suffices; when forensic raw queries are unavoidable, isolate them inside a restricted evidence boundary.

### Query time windows must be enforced

Today's support ticket may need only 2 hours of logs for one service. `search last 365 days across all tenants` is a completely different privilege needing dedicated approval—never let callers widen `time_from`/`time_to` past their active grant.

## 18. Exports, downloads, and scheduled reports are separate permissions

**Interactive session viewing** does not imply **creating detached copies outside the log system**. A `logs.csv` file in Downloads or a daily emailed report has distinct retention, recipients, and risk.

### Action matrix

| Action | Review considerations |
| --- | --- |
| `VIEW_MASKED_LOG` | Purpose, tenant/service/time bounds, field projection, query audit. |
| `VIEW_RAW_LOG` | Exceptional necessity, JIT/approval, and evidence boundary. |
| `EXPORT_MASKED_RESULTS` | Query/result scope, recipient, file lifecycle, and data contract. |
| `EXPORT_RAW_RESULTS` | Dedicated high-bar grant, restricted artifact, audit, recipient binding. |
| `CREATE_SCHEDULED_DELIVERY` | Recipient allowlist, schedule, purpose, expiry, and revocation. |
| `SHARE_SAVED_SEARCH` | Can recipients view search text, results, and under whose identity? |
| `CREATE_SUPPORT_BUNDLE` | Field minimization, secret scans, external vendor contract, and TTL. |
| `RESTORE_ARCHIVE_TO_SEARCH` | Restored raw data follows current policies, not stale snapshot grants. |

### Export workflow

```mermaid
flowchart TD
    REQ["Request export with ticket + scope"] --> AUTH["Verify actor, purpose and recipient"]
    AUTH --> DEC{"Separate export grant active?"}
    DEC -- "No" --> DENY["Deny / review"]
    DEC -- "Yes" --> QUERY["Apply row/time/field projection"]
    QUERY --> CREATE["Create private artifact with exact version"]
    CREATE --> VAL["Validate contents + classification + recipient"]
    VAL --> ISSUE["Issue expiring scoped download grant"]
    ISSUE --> AUD["Audit outcome, cleanup schedule"]
    AUD --> REM["Revoke/delete under artifact lifecycle"]
```

**Never query raw logs and filter in the frontend**, nor email query results automatically just because an analyst can open a dashboard. Expiring presigned URLs only close one download link; **already-downloaded files and source objects persist**.

### Scheduled jobs create lingering access

After a user offboards, scheduled jobs may keep executing under owner or service tokens, shipping logs to legacy mailboxes. Reviews must audit **job ownership, recipients, tokens, last run, and expiration**, not merely human account roles.

## 19. Auditing log access: who watches the log watchers?

**Log access audits** should emit evidence whenever principals:

- Read or query sensitive logs, including APIs, CLIs, and archives where platform telemetry permits.
- Export, download, schedule reports, or create shared searches.
- Grant/revoke IAM roles, mutate group memberships, or change policies.
- Modify log retention, index lifecycles, source redaction, or processing pipelines.
- Trigger break-glass/JIT access, decrypt archives, or restore historical logs.
- Repeatedly fail queries against restricted indexes or tenants.
- Run bulk extractions or keep unapproved scheduled exports active.
- Delete/alter audit trails or disable ingestion/collectors.
- Open incident evidence vaults involving PII or secrets.

### Minimal audit event example

```json
{
  "event_ref": "log_access_demo_072",
  "event_kind": "LOG_QUERY_DECISION",
  "event_time": "2026-11-30T08:30:00Z",
  "actor_ref": "oncall_demo_14",
  "tenant_ref": "tenant_demo",
  "asset_ref": "checkout_prod_logs",
  "action": "SEARCH_MASKED",
  "purpose_ref": "INCIDENT_TROUBLESHOOTING",
  "access_grant_ref": "jit_grant_demo_041",
  "policy_version": 5,
  "query_window_class": "LAST_2_HOURS",
  "field_projection_ref": "safe_event_summary_v3",
  "decision": "PERMIT",
  "result_count_bucket": "10-99",
  "raw_query_or_event_embedded": false
}
```

This example **does not claim** every SIEM or log platform logs exact row-count buckets or end actors reliably. Where visibility is missing, record a **telemetry gap** rather than emitting a fabricated `"NO_ACCESS"` event.

### Protecting audits from tampering

- Separate IAM/logging platform administrators from evidence/audit custodians.
- Use integrity-protected, append-only, or retention-locked storage where warranted.
- Ship access audits to a separate audit account/boundary isolated from everyday log search backends.
- Monitor audit disabling, retention reductions, policy/grant edits, and deletions.
- Restrict privileges so investigated actors cannot alter records of their own actions.

**Audit immutability does not mean infinite retention**. Configure policy-driven retention and hold release to preserve required evidence without hoarding unnecessary PII.

## 20. Audit logs themselves require access review

Audit events reveal **whom investigators are watching, suspicious timestamps, and targeted resources**. Letting every developer read incident audit logs exposes investigations and personnel activity.

Tiered access review for audit-of-audit assets:

| Asset | Appropriate readers | Inappropriate by default |
| --- | --- | --- |
| **Audit metadata dashboards** | Scoped governance/security reviewers. | Every application log user. |
| **Sensitive audit evidence** | Incident owners and JIT forensics. | All engineering teams across projects. |
| **IAM change audits** | Independent security IAM/admin reviewers. | Actors able to delete their own grant events. |
| **Deletion/retention audits** | Compliance, data owners, and responders. | Retention admins self-approving evidence edits. |
| **Cross-tenant audit aggregates** | Security governance under approved purpose. | Individual tenant operators viewing org-wide data. |

**Avoid infinite logging loops:** accessing an audit log can emit a minimal access-audit event without cloning full audit contents recursively; rely on tiered metadata and dedicated integrity-protected pipelines with sensible cost and retention.

## 21. Cloud IAM, object archives, and SIEM query APIs

A log platform viewer may lack raw archive permissions in the SIEM UI. Yet if their IAM identity also permits `GetObject`/`ListBucket` on log buckets alongside KMS `Decrypt`, raw controls are completely bypassed.

### Paths that must be reconciled

1. **Log platform roles:** search, export, saved searches, admin, API tokens.
2. **Object storage IAM:** list/get/copy/restore/delete object versions, bucket ACLs, signed URLs.
3. **KMS:** decrypt/unwrap operations, grants, roles, and key rotation.
4. **Control plane:** creating/editing retention, lifecycle rules, cross-region replication.
5. **Ingest pipeline:** collector credentials, source reads, raw staging/DLQs.
6. **Backup/DR roles:** restoring/mounting raw log archives into environments lacking current policies.
7. **Organization admins:** privilege escalation, delegation, provider support escalation.
8. **External integrations:** scheduled report targets, webhooks, ticketing connectors.

**Never claim "no `GetObject` grant in the IAM console means no read path"** when resource-based policies, inherited roles, alternate sessions, service-account trust, or break-glass paths exist. Verify effective access using actual provider semantics.

### Check both ends

**Source index query ACLs** and **archive ACLs** frequently diverge; restoring an archive may populate a fresh search index lacking field masks or tenant filters. Every archive access review must verify **restore destinations, temporary indexes, and cleanup**.

## 22. Kubernetes: pod log access can exceed intended scope

In Kubernetes, RBAC governs workload logs via resource/subresource grants—for example `get` on `pods/log` inside a specific namespace. Yet **RBAC alone never masks fields** when applications print PII to `stdout`.

### Example namespace-scoped role

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: scoped-pod-log-reader
  namespace: checkout-prod
rules:
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

**Practical limits:**

- Namespace scoping does not enforce **tenant, record, field, or time-window limits** inside log output.
- `get pods/log` does not inherently grant `list`/`get pods`; workflows needing pod metadata require separate scoped review rather than wildcards.
- `RoleBinding`/`ClusterRoleBinding` entries can widen effective scope; inspect inherited roles and impersonation rights.
- Principals holding `exec` or node/container-runtime log access have alternative payload paths; audit privileged cluster paths too.
- Logs shipped to central backends, agents, or object archives obey IAM separate from Kubernetes RBAC.
- `kubectl logs` exposes raw `stdout`; if secrets appear there, fix emission at the producer.

**Conclusion:** Namespace RBAC is one defense layer—never a substitute for **structured logging/redaction, centralized log PEPs, and access reviews**.

## 23. Database logs, SQL telemetry, and bind values

Database audits and slow-query logs aid operations yet often capture:

- SQL statements with **literal values** such as emails, account numbers, or tokens.
- Bind parameter values depending on driver, ORM, or database audit settings.
- Error details, constraint violations, or stack traces carrying record payloads.
- Query patterns revealing tables or security architecture.
- CDC/replication errors exposing **raw row images**.
- Query log volumes correlated to specific users or tenants.

### Segregate access by persona

| Persona/team | Need | Appropriate access |
| --- | --- | --- |
| Operations DBA | Slow-query metrics, lock contention, errors. | Query shape/timing and masked binds, no raw rows by default. |
| Application engineer | Service/ticket performance troubleshooting. | Time-windowed aggregates and summaries. |
| Security investigator | DB access audit for inquiries. | JIT, scoped purpose, restricted evidence if raw needed. |
| BI analyst | Approved reporting datasets. | Excluded from raw DB SQL/PII audits by default. |
| Backup/DR operator | Replay health, status, log positions. | Recovery metadata only, never raw business row queries. |

When historical logs already hold raw bind values, **tighten permissions, manage retention/holds, and fix the producer**—never purge DB audits indiscriminately when they serve as required evidence.

## 24. APM, OpenTelemetry, and sensitive attributes

Modern telemetry collects trace/span attributes, baggage, logs, and metrics. High-risk PII/secret vectors include:

- HTTP headers like `Authorization`, `Cookie`, client IPs, query parameters.
- Exception messages embedding business fields.
- Database statements and bind parameters.
- Users/emails/phones placed in metric labels or trace baggage.
- Full URLs carrying access tokens in query strings.
- Span events containing request/response bodies.
- Service metadata encoding host, device, or personal IDs.

**Baggage and trace context propagate across services**, sometimes to third parties. Never store PII or secrets there without explicit authority and controls.

### Access policies per dataset

- Application developers: traces restricted to **safe attributes** scoped by service/time.
- On-call: time-windowed trace links and masked error contexts.
- Security: restricted access to security-relevant spans under investigation purposes.
- Platform operators: pipeline health, sampling rates, field classifications, and ingest errors.
- Raw diagnostic investigations: separate JIT workflows, never default dashboard access.

**Exporters and collectors may hold raw data prior to processors**, so sanitize as early as feasible. Collector processors cannot undo raw leaks written earlier to local crash logs or exceptions.

## 25. Reviewing permissions of service accounts, agents, and integrations

Many log-reading principals are **non-human identities**, making attestation brittle without clear ownership and workload identity mapping.

| Principal | Purpose-aligned permissions | Risk |
| --- | --- | --- |
| **Log collector** | Read from approved sources + write to ingest sinks. | Should never hold broad search/export APIs. |
| **SIEM correlation worker** | Read/query specific sources needed by detection rules. | Overbroad queries and uncontained raw evidence exports. |
| **Notification bot** | Receive event metadata/summaries. | Forwarding raw tokens/PII into chats/pagers. |
| **Backup agent** | Snapshot/copy archives under DR policy. | Restoring to staging for unmasked raw reads. |
| **Compliance exporter** | Generate approved reports/aggregates. | Un-expiring scheduled raw exports. |
| **DLP scanner** | Scan bounded fields; emit findings metadata. | Hoarding unnecessary copies of raw matches. |
| **Vendor integration** | Scoped datasets per contract. | Shipping to unapproved accounts or regions. |
| **CI diagnostic uploader** | Synthetic/non-prod logs only. | Production tokens leaking into CI artifacts. |

### How workload review differs from user review

- Confirm the **owner and underlying deployment** remain active.
- Inspect **scopes, service IDs, token lifetimes, rotation, and vault/KMS grants**.
- Check ingress/egress destinations and whether credentials are usable from unexpected hosts.
- Split identities by **source, project, tenant, and action**—avoiding one token reading everything.
- Audit scheduled jobs, retry queues, and inactive consumers; revoke once purpose ends.
- On owner transfer or decommissioning, clean up **secrets, subscriptions, cached grants, and export artifacts**.
- Audit service-identity usage while preserving **correlation back to end actors** via trusted metadata when acting on a user's behalf.

**A recently unused machine identity might belong to a DR pipeline**; verify ownership and recovery purpose before revoking rather than acting on `last_used` alone.

## 26. Managing cross-region copies and non-production environments

Revoking a grant in Region A's search index leaves data intact across:

- Mirrors and replicas in Region B.
- Cold-archive object storage.
- DR snapshots.
- Notebook and case-management exports.
- Production-derived test/debug bundles.
- ETL raw landing zones and warehouses.
- External vendor tickets, pagers, and emails.
- DLQs or retry buffers storing raw payloads.

**Data maps must track all known copies** with owners, data categories, purposes, locations, retention, and access controls. Whenever an external provider/recipient copy cannot be observed, record **`UNKNOWN` / `OUT_OF_CONTROL`** honestly instead of claiming "none."

### Non-production

Default strictly to **synthetic logs** when testing dashboards, searches, or alerting rules. When rare production log replay is genuinely unavoidable, enforce **purpose, tenant, time-window, and field minimization**, named exceptions with owners, access isolation, and strict expiration. Pseudonymized samples can still re-link via trace IDs or timestamps if lookup mappings survive elsewhere.

### Backups and recovery

Historical log snapshots may be kept for investigation or DR per policy, yet restoring them into live query engines must **re-enforce current access policies and retention/restriction rules before serving**. Never restore raw production logs straight onto developer dashboards as benign data.

## 27. Retention, legal holds, and log deletion after access review

**Access reviews** occasionally uncover over-retained logs or leaked secrets; do not reactively wipe everything purely over a privacy finding. Decide carefully by **log category, purpose, retention trigger, and holds**.

| Situation | Sensible decision |
| --- | --- |
| Technical logs past retention, no active hold. | Dispose per lifecycle; verify all indexes/copies. |
| Security audits supporting an active incident. | Preserve needed evidence, restrict use, audit reads. |
| Raw access tokens found in logs. | Stop producer, lock down reads, revoke/rotate credentials; handle copies per policy. |
| Invoice/transaction records duplicated in app logs. | Do not use excess logs to extend retention; govern authoritative source records properly. |
| Object archive under immutable retention. | Review expiration/holds; do not blindly shatter shared keys or chains. |
| Scheduled reports emailed externally. | Halt delivery and remediate existing artifacts/recipients. |
| Restoring an old snapshot. | Reapply current restrictions/ACLs and enforce prior deletions before serving. |

**Truncating retention indiscriminately harms forensics and detection** by erasing vital evidence. Conversely, hoarding full raw payloads for years "just in case" builds an unnecessary PII stockpile. Govern **log classes and purpose-specific windows** rather than guessing a blanket TTL.

### Where must deletion propagate?

- Source log indexes, shards, and replicas.
- Warm/cold archives and historical object versions.
- Search snapshots and exported files.
- APM traces, exemplars, and metrics holding personal labels.
- Alert/case attachments containing snippets.
- Test clones, analytics extracts, and notebooks.
- Partner copies, where contracts/authority support disposal requests.
- Historical backups via restore-time suppression and lifecycle controls.

**Deleting from the hot index does not equal global deletion**; document concrete verification bounds and retention realities for historical copies and external downloads.

## 28. Findings, review decisions, and remediation workflow

A review record must prove **which permissions were checked, against what criteria, who approved, what changed, and whether bypass paths remain**.

```mermaid
flowchart TD
    INV["Inventory IAM + logs + copies"] --> SNAP["Effective permission snapshot"]
    SNAP --> MATCH["Match owner, purpose, label and policy"]
    MATCH --> REV{"Reviewer decision"}
    REV -- "Approved, scoped" --> KEEP["Set expiry + next review"]
    REV -- "Reduce / JIT" --> CHANGE["Narrow action/resource/time/fields"]
    REV -- "Revoke" --> REVOKE["Remove grants/tokens/jobs/links"]
    REV -- "Unknown" --> ESC["Escalate + restrict where authorized"]
    KEEP --> VERIFY["Verify effective access / audit"]
    CHANGE --> VERIFY
    REVOKE --> VERIFY
    ESC --> VERIFY
    VERIFY --> DONE{"Verified and coverage sufficient?"}
    DONE -- "No" --> PEND["PARTIAL with owner, gap and follow-up"]
    DONE -- "Yes" --> CLOSE["Attestation with evidence + next trigger"]
```

### Statuses never to conflate

- `REVIEW_REQUESTED`: awaiting owner action.
- `REVIEWED_APPROVED`: owner approved with specific scope/version.
- `REVOKE_APPROVED`: removal decided, not yet executed.
- `CHANGE_IN_PROGRESS`: updating IAM, platforms, or exports.
- `PARTIAL`: unverified or failed path, recipient, or token remains.
- `EFFECTIVE_ACCESS_VERIFIED`: verified across in-scope enforcement points.
- `EXCEPTION_PENDING`: exception lacks authority or expiration.
- `CLOSED_VERIFIED`: documented exit criteria passed, with explicit limitations noted.

**Never mark `COMPLIANT` when a connector lacks permission to inspect IAM**. Review confidence is strictly bounded by coverage; results hold only across paths evidenced.

## 29. Policy-as-code for log access reviews

Review rules should separate **standing grants, JIT grants, exports, and privileged configuration changes**. The YAML below is a **policy model**, not copy-paste config for any SIEM, OpenTelemetry Collector, or IAM product.

```yaml
log_access_review_policy:
  id: observability_access_review_v5
  status: APPROVED
  owner_ref: security_data_governance
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  inventory:
    source_ref: governed_telemetry_catalog
    include:
      - application_logs
      - security_audit_logs
      - traces
      - metrics_with_subject_labels
      - search_indexes
      - object_archives
      - backup_and_replica_copies
      - saved_reports_and_exports
      - service_accounts
    unknown_coverage: REQUIRE_REVIEW

  trusted_context:
    - verified_subject_and_tenant
    - current_team_and_oncall_assignment
    - approved_ticket_or_incident
    - asset_classification_and_owner
    - effective_platform_and_iam_grants
    - data_purpose_and_retention
    - active_jit_grant_and_expiry
    - policy_version

  access_actions:
    SEARCH_MASKED:
      default: DENY
      allowed_purposes:
        - SERVICE_TROUBLESHOOTING
        - SECURITY_INVESTIGATION
      obligations:
        restrict_to_assigned_services: true
        restrict_to_verified_tenant: true
        restrict_time_window_to_grant: true
        use_safe_field_projection: true
        audit_query_metadata: true

    VIEW_RAW_EVENT:
      default: DENY
      require:
        - explicit_raw_need
        - approved_incident_scope
        - unexpired_jit_grant
      obligations:
        restricted_review_surface: true
        audit_raw_access: true
        no_automatic_export: true

    EXPORT_RESULTS:
      default: DENY
      require:
        - separate_export_approval
        - recipient_verified
        - field_and_time_scope_approved
      obligations:
        private_artifact: true
        artifact_expiry_ref: scoped_log_export_schedule
        audit_recipient_and_outcome: true

    CHANGE_RETENTION:
      default: DENY
      require:
        - authorized_retention_owner
        - hold_impact_review
        - change_approval

    MODIFY_LOG_ACCESS_POLICY:
      default: DENY
      require:
        - iam_privileged_workflow
        - independent_review

  recertification:
    scheduled_policy_ref: risk_based_review_schedule
    event_driven_triggers:
      - role_change
      - offboarding
      - incident_closed
      - new_sensitive_log_source
      - broad_grant_added
      - scheduled_export_created
      - geo_or_vendor_scope_changed
    approved_decisions:
      - APPROVE_SCOPED
      - REDUCE_SCOPE
      - REPLACE_WITH_JIT
      - REVOKE
      - ESCALATE_REVIEW
      - EXCEPTION_WITH_EXPIRY

  fail_safe:
    missing_purpose: DENY_OR_REVIEW
    missing_tenant_assignment: DENY
    cannot_enforce_required_masking: DENY
    cannot_compute_effective_permission: MARK_UNKNOWN_COVERAGE
    approval_expired: REVOKE_AND_VERIFY
    audit_unavailable: APPLY_PREAPPROVED_ACTION_SPECIFIC_POLICY

  evidence:
    raw_log_body_in_review_record: DENY
    store_opaque_refs: true
    audit_and_review_retention_ref: governed_review_evidence_schedule
```

**Limits:** `audit_unavailable` cannot take one blanket answer for every operation; define **pre-approved action-specific degraded modes** that block raw exports when auditing fails while carefully handling true emergency operations. `unknown_coverage` blocks declaring a review "complete" without necessarily shutting down the whole platform.

**Policy-as-code needs a real PEP.** Writing `restrict_time_window` in YAML does nothing if the search API accepts arbitrary client ranges or the archive bucket lacks matching IAM locks.

## 30. SQL: minimal storage model for grants and review decisions

A governance store can persist **captured grant snapshots**, review decisions, change statuses, and evidence references. This is a **metadata model**, not a full IAM replacement or user directory replica.

```sql
-- PostgreSQL: educational schema, incomplete for direct production use.
CREATE TABLE log_access_reviews (
    review_ref UUID PRIMARY KEY,
    asset_ref TEXT NOT NULL,
    asset_classification_ref TEXT NOT NULL,
    asset_owner_ref TEXT NOT NULL,
    review_reason TEXT NOT NULL,
    policy_version BIGINT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('REQUESTED','SNAPSHOTTING','REVIEWING',
                  'ACTION_PENDING','PARTIAL','VERIFYING',
                  'CLOSED_VERIFIED','CLOSED_WITH_EXCEPTION')
    ),
    snapshot_ref TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    closed_at TIMESTAMPTZ
);

CREATE TABLE log_access_grant_snapshots (
    review_ref UUID NOT NULL REFERENCES log_access_reviews(review_ref),
    grant_ref TEXT NOT NULL,
    principal_ref TEXT NOT NULL,
    principal_type TEXT NOT NULL,
    source_provider_ref TEXT NOT NULL,
    resource_scope_ref TEXT NOT NULL,
    action_scope_ref TEXT NOT NULL,
    effect_kind TEXT NOT NULL CHECK (
        effect_kind IN ('ALLOW','DENY','CONDITIONAL','UNKNOWN')
    ),
    inheritance_path_ref TEXT,
    expires_at TIMESTAMPTZ,
    evidence_ref TEXT,
    PRIMARY KEY (review_ref, grant_ref)
);

CREATE TABLE log_access_review_decisions (
    decision_ref UUID PRIMARY KEY,
    review_ref UUID NOT NULL REFERENCES log_access_reviews(review_ref),
    grant_ref TEXT NOT NULL,
    reviewer_ref TEXT NOT NULL,
    decision_code TEXT NOT NULL CHECK (
        decision_code IN ('APPROVE_SCOPED','REDUCE_SCOPE',
                          'REPLACE_WITH_JIT','REVOKE',
                          'ESCALATE_REVIEW','EXCEPTION_WITH_EXPIRY')
    ),
    justification_ref TEXT NOT NULL,
    requested_change_ref TEXT,
    effective_change_ref TEXT,
    verified_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (review_ref, grant_ref)
        REFERENCES log_access_grant_snapshots(review_ref, grant_ref)
);

CREATE INDEX idx_log_grant_review_owner
    ON log_access_reviews (asset_owner_ref, state, created_at);
```

### Constraints not yet modeled here

- Enforce **tenant isolation/RLS**, scoped reviewers, read-only evidence protections, and guarded mutations on audit tables.
- `grant_ref` may represent group membership, KMS policies, object IAM, or vendor sessions. A flat snapshot table never evaluates provider-specific effective permissions by itself.
- Model **multi-action/multi-resource grants**, nested roles/denies, and versioned evidence explicitly.
- Enforce **state transition validation**, idempotency, SoD, and blocks preventing reviewers from certifying self-issued grants.
- Distinguish `requested_change_ref` from `effective_change_ref`; issuing a request never proves revocation succeeded.
- `CLOSED_WITH_EXCEPTION` requires an explicit exception owner, approval, expiry, and review date—it never implies full compliance.
- If user/tenant identifiers are sensitive metadata, apply dedicated retention, classification, and access controls to review tables.
- Querying review tables never replaces **direct testing against SIEM, IAM, archives, and KMS**.

### Querying grants awaiting decisions

```sql
SELECT
    r.review_ref,
    r.asset_ref,
    g.principal_type,
    g.resource_scope_ref,
    g.action_scope_ref,
    g.effect_kind
FROM log_access_reviews AS r
JOIN log_access_grant_snapshots AS g
  ON g.review_ref = r.review_ref
LEFT JOIN log_access_review_decisions AS d
  ON d.review_ref = g.review_ref
 AND d.grant_ref = g.grant_ref
WHERE r.state IN ('REVIEWING', 'ACTION_PENDING', 'PARTIAL')
  AND d.decision_ref IS NULL
ORDER BY r.created_at;
```

**Note:** A review can span multiple rounds/decisions; this illustrative query only spots grants lacking any decision row in the active snapshot. Proving review completion requires checking **latest decisions, live provider states, and all target scopes**, not merely table rows.

## 31. Java/Spring Boot: enforcing access checks before querying logs

The snippet below is **architectural pseudocode**, not ready-to-compile code. It illustrates how **policies must verify actor, purpose, asset, tenant, action, time window, and field projection before executing backend searches**.

```java
ScopedLogResult searchLogs(
        AuthenticatedActor actor, LogSearchRequest request) {

    // All trusted actor attributes come from IAM, not request JSON.
    TrustedAsset asset = catalog.findByOpaqueRef(
        actor.verifiedOrganizationRef(), request.assetRef()
    );
    if (asset == null) {
        throw new AccessDeniedException("Log resource unavailable");
    }

    // The client may request a narrower window, never a wider grant.
    ActiveAccessGrant grant = accessGrantStore.getCurrent(
        actor.subjectRef(), asset.reference(), "SEARCH_MASKED"
    );
    if (grant == null || !grant.isActiveAtRuntime()) {
        audit.recordDecisionMetadataOnly(
            actor.subjectRef(), asset.reference(),
            "SEARCH_MASKED", "DENY_NO_ACTIVE_GRANT"
        );
        throw new AccessDeniedException("Log access denied");
    }

    AccessDecision decision = pdp.evaluate(
        LogAccessContext.of(
            actor.subjectRef(),
            actor.verifiedTenantRef(),
            actor.currentAssignmentRef(),
            asset.classification(),
            asset.ownerRef(),
            "SERVICE_TROUBLESHOOTING",
            "SEARCH_MASKED",
            grant,
            request.requestedTimeWindow()
        )
    );

    if (decision == null
            || !decision.isPermit()
            || !decision.obligationsCanBeEnforced()
            || !grant.isActiveAtRuntime()) {
        audit.recordDecisionMetadataOnly(
            actor.subjectRef(), asset.reference(),
            "SEARCH_MASKED", "DENY"
        );
        throw new AccessDeniedException("Log access denied");
    }

    // Apply policy-owned resource, tenant, time and field allowlists.
    VerifiedLogQuery query = queryPlanner.buildRestrictedQuery(
        asset.backendRef(),
        actor.verifiedTenantRef(),
        decision.approvedTimeWindow(),
        decision.approvedFieldProjection(),
        request.safeFilters()
    );

    // The backend credential is scoped; no raw fallback on errors.
    ScopedLogResult result = logGateway.search(query);

    audit.recordDecisionMetadataOnly(
        actor.subjectRef(), asset.reference(),
        "SEARCH_MASKED", "PERMIT"
    );
    return result;
}
```

### Mandatory production requirements

1. `actor.verifiedTenantRef()`, active assignments, and roles must originate from trusted IAM/registries—never trust `tenant_id` query parameters.
2. `request.assetRef()` must not leak the existence of unseen indexes or tenants via differing error messages.
3. `request.safeFilters()` needs an allowlisted DSL and strict parser—never accept raw query strings letting callers pick arbitrary indexes or restricted fields.
4. `grant.isActiveAtRuntime()` must not be checked solely at request entry for long-running cursors/exports; enforce real revocation semantics.
5. `queryPlanner` must bind tenant, time, and field constraints **prior to backend execution**—never fetch raw and mask in UI code.
6. Backend log API credentials must hold **minimal scope** so query-planner bugs cannot open whole log indexes.
7. `logGateway.search` may touch replicated indexes or archives; enforce current policies across those paths too.
8. If `audit.recordDecisionMetadataOnly` fails, high-risk operations must enter an approved degraded mode rather than falling back to `VIEW_RAW`.
9. Bound query response size, page counts, and budgets; run **aggregate activity monitoring** to catch pagination extraction.
10. Even `safeFilters` can leak information via result counts; review field-level purpose and query rate controls.
11. `SEARCH_MASKED` never confers `EXPORT_RAW`; exports require a separate method, workflow, and grant.
12. Remember this is **pseudocode**—never assume a real log backend enforces tenant/field rules automatically.

## 32. Spring Boot: minimal structured logging example

Access reviews must pair with a **producer logging contract** so legitimate log readers never receive excess data by accident.

### What not to do

```java
// Anti-pattern: raw request may contain passwords, addresses, tokens.
log.info("Incoming request: {}", rawHttpRequestBody);

// Anti-pattern: exception and string concatenation can leak secrets.
log.error("Failure with Authorization=" + authorizationHeader, ex);
```

### Data-minimized example

```java
// Example of minimal business telemetry.
// IDs should be opaque and themselves governed by privacy policy.
log.info(
    "checkout_action outcome={} order_ref={} correlation_ref={}",
    outcomeCode,
    opaqueOrderRef,
    opaqueCorrelationRef
);

// A security-sensitive error can be logged by reason code instead of payload.
log.warn(
    "checkout_validation_failed reason_code={} correlation_ref={}",
    reasonCode,
    opaqueCorrelationRef
);
```

**Never confuse "opaque ID" with anonymous.** If a reference joins back to a real person elsewhere, it remains linkable data needing classification, tenant ACLs, retention, and purpose governance.

### Fields requiring strict caution by default

- `Authorization`, `Cookie`, refresh/access tokens, OTPs, API secrets.
- Query strings containing tokens, users, emails, phones, or identifiers.
- Full stack traces whose exception messages embed SQL literals, form inputs, or PII filenames.
- Full requests/responses, serialized JPA entities, or contact-bearing DTOs.
- High-cardinality metric labels carrying user IDs or emails.
- Raw trace baggage, DB bind values, and third-party webhook payloads.
- File contents, attachment previews, OCR text, and document bodies.

**Do not delete all error diagnostics indiscriminately**: incident responders still need error codes, service/version tags, trace refs, and timestamps. The goal is **keeping actionable operational signals while stripping unneeded raw data**.

## 33. Effective-access verification: never stop at the revoke decision

Once a reviewer chooses `REVOKE` or `REDUCE_SCOPE`, verify actual enforcement across every discovered path.

| Step | Verification check | Pitfall to avoid |
| --- | --- | --- |
| **1. Provider grants** | Were direct, group, resource, and IAM roles updated? | Editing a tracking spreadsheet without changing IAM. |
| **2. Sessions/tokens** | Were stale tokens, sessions, refresh grants, and auth caches invalidated? | Assuming UI role removal kills active sessions instantly. |
| **3. Effective queries** | Can a test principal still query out-of-scope indexes, tenants, or windows? | Testing on real customer data when synthetic fixtures work. |
| **4. Archive/KMS** | Were `GetObject` + `Decrypt` and restore grants narrowed? | Revoking SIEM viewer while leaving raw archives open. |
| **5. Integrations** | Did scheduled reports, saved dashboards, and webhooks halt? | User offboards while bots still email CSVs daily. |
| **6. Secondary copies** | Do prior exports, notebooks, and ticket attachments have owners/retention? | Treating role revocation as deleting downloaded files. |
| **7. Audits** | Were mutations logged cleanly without raw PII or blind bypasses? | Treating missing audit entries as zero activity. |
| **8. Re-run inventory** | Did new indexes, wildcards, or role drift emerge? | Treating an old snapshot as eternal truth. |

### Reporting exact verification states

- `REVOKE_REQUESTED`: reviewer requested removal.
- `GRANT_REMOVED_AT_PROVIDER`: IAM/endpoint confirmed mutation.
- `ACTIVE_SESSION_REVOKED`: sessions/tokens invalidated per backend support.
- `EFFECTIVE_ACCESS_DENIED`: scoped probe verified access denied.
- `EXPORT_ARTIFACTS_REVIEW_PENDING`: previously generated copies still under separate cleanup.
- `UNKNOWN_UNOBSERVABLE_PATH`: uninspectable channel assigned an owner and follow-up date.

**Never declare "all log data access eliminated" while unverified backups, provider support planes, or external copies remain**.

## 34. Detecting anomalous log-reading activity

Signals pointing to excess privileges or misuse include:

- Non-on-call users querying raw production logs.
- Searches spanning tenants or indexes outside assigned teams.
- Off-hours queries paired with bulk data exports.
- Spikes in searches targeting specific user/email/identity references.
- Many small paginated queries evading per-query byte caps.
- Downloads from unfamiliar regions or non-compliant devices.
- Broadening permissions on saved dashboards containing Restricted data.
- Routing logs to unreviewed SaaS integrations or report recipients.
- IAM group edits adding `LOGS_READ_ALL` or KMS decrypt rights.
- Disabled security auditing or unapproved retention reductions.
- Retired service accounts continuing heavy queries after workload shutdown.
- Accessing incident evidence vaults without active assignment.

### Distinguish anomalies from authorized work and confirmed breaches

An incident responder may run high-volume queries legitimately under an emergency ticket, whereas a support agent reading five lines of out-of-scope raw contacts is still a violation. **Never rely on volume thresholds alone to prove "data theft"**. Combine **hard authorization/purpose violations**, behavioral anomalies, query/export evidence, identity verification, and workflow context.

**Monitor the monitors too:** audit counts/buckets, query intent, windows, and opaque refs—never log raw search strings containing emails or tokens into a SIEM solely to detect excessive log queries.

## 35. Reviewer runbook: from inventory to verified certification

### Phase A — select proper scope

1. Confirm asset owner, classification, environment/tenant, data types, and known copies.
2. Identify review targets: users/groups, service identities, vendors, archives/KMS, export jobs.
3. Align cadence and triggers to risk; role changes, offboarding, and incident closures require prompt reviews.
4. Pin **policy version, asset version, and snapshot timestamp** to prevent scope drift mid-review.
5. Collect direct/inherited effective grants, role chains, admin/break-glass paths, and coverage gaps.
6. Document review purpose, required checks, and approvers.

### Phase B — evaluate necessity

7. Verify active actor status, current assignment, incident/ticket links, and role owner.
8. Inspect granted actions: masked search, raw view, export, share, decrypt, restore, retention.
9. Audit resource, time, field, and tenant scopes for wildcards or overbroad grants.
10. Spot fields better **omitted at the producer or projected out** instead of maintaining raw grants.
11. Audit saved reports, scheduled jobs, and external recipients.
12. Decide `APPROVE_SCOPED`, `REDUCE_SCOPE`, `REPLACE_WITH_JIT`, `REVOKE`, or escalate/exception.
13. Record justification, evidence ref, and reviewer identity; enforce SoD on raw/high-impact rights.

### Phase C — execute and verify

14. Apply grant mutations inside the authoritative IAM/platform system of record—never just update a review table.
15. Invalidate/expire active sessions and tokens or monitor bounded propagation per backend capabilities.
16. Terminate unneeded scheduled reports and reconcile existing export artifacts.
17. Test effective access across UI, APIs, object archives/KMS, backups/DR, and group inheritance.
18. Test with synthetic principals, records, and queries rather than dumping live customer data.
19. Record `PARTIAL`/`UNKNOWN` wherever provider telemetry lacks visibility, assigning an owner and due date.
20. Update catalogs, policies, next review triggers/cadences, evidence TTLs, and exceptions.
21. Close only when exit criteria pass; address root causes like role creep, inherited wildcards, or producer PII leaks.

### Suggested exit criteria

- Every retained grant has an owner and approved purpose/action/resource/time scope.
- Unneeded grants are revoked with effective-deny verified across identified paths.
- JIT grants and exceptions carry explicit expirations and approvals.
- Exports, scheduled recipients, and secondary copies follow lifecycle controls.
- Retention/holds remain intact; source PII leaks discovered trigger producer remediation.
- Coverage gaps and residual risks carry named owners, review dates, and transparent reporting.
- Access-audit metadata and decision evidence are protected and data-minimized.

## 36. KPIs, SLIs, and review quality metrics

| Metric | Purpose | Pitfall |
| --- | --- | --- |
| **Grant coverage** | Share of in-scope grants/assets reviewed. | Omitting service accounts, KMS, and archives skews denominators. |
| **Effective permission drift** | Roles/groups granting rights beyond approvals. | Checking direct grants alone misses inheritance. |
| **Excess raw-view grants** | Principals unnecessarily able to read raw PII. | Do not conflate every security responder with permanent access. |
| **JIT adoption** | Infrequent access moved to TTL/approval flows. | Overbroad or un-revoked JIT still creates risk. |
| **Overdue review backlog** | Grants missing timely owner decisions. | Bulk-closing without evidence just to polish dashboards. |
| **Revocation verification rate** | Revocations backed by effective-deny checks. | HTTP 200 on revoke APIs does not confirm closed sessions/keys. |
| **Time to revoke** | Elapsed time from purpose end to effective loss of access. | Measure truthfully by provider behavior, never assume instant. |
| **Cross-tenant query findings** | Tenant/record scope bypasses in SIEM/log tools. | Test with synthetics and protect query events. |
| **Unauthorized export detections** | Out-of-purpose downloads or scheduled jobs. | Low coverage means zero alerts ≠ zero risk. |
| **Sensitive-field logging rate** | Producers still emitting raw PII/tokens. | Scans carry false positives/negatives and blind spots. |
| **Archive/KMS path coverage** | Direct reads/decrypts and DR restores inspected. | UI role review alone misses storage bypasses. |
| **Unowned assets/agents** | Log stores or service credentials lacking owners. | Check cold DR/forensic roles before blind deletion. |
| **Review false positives / rework** | Mistakenly flagged grants or mis-scoped exceptions. | Never treat approved exceptions as permanently safe. |
| **Incident evidence privacy** | Tickets/audits hoarding raw snippets unnecessarily. | Governance workflows must not spawn secondary leaks. |
| **Policy enforcement gaps** | Backends unable to enforce field/time/tenant caps. | YAML policies never enforce themselves. |
| **Orphaned export cleanup** | Where out-of-purpose bundles/exports linger. | Link expiry does not erase downloaded files. |
| **Reviewer SoD violations** | Principals self-granting then self-attesting. | Inspect live workflows and provider audits. |

### Risk-based review frequency

Rather than a rigid uniform schedule, prioritize **privileged raw-view, export, and retention grants plus external integrations** over masked viewers. Each policy must specify **cadence, event triggers, accountable owner, and expected evidence**. Any SLA targets must be approved, capacity-tested, and updated as architecture evolves.

**Rising revocation counts** can signal healthier governance or widespread historical over-provisioning; evaluate alongside asset coverage, missed paths, and real incidents rather than judging from one ratio alone.

## 37. Negative tests: testing bypasses and review completeness

Test suites should rely on **synthetic log events, synthetic secret markers, and test principals**, never requiring real customer log dumps to prove access controls.

| Scenario | Test | Expected result |
| --- | --- | --- |
| **Cross-tenant search** | Tenant A viewer queries Tenant B asset/logs. | Deny without leaking raw data or resource existence. |
| **Same-tenant wrong incident** | Tenant A responder opens audit logs of unassigned case. | Deny despite matching tenant and security role. |
| **Overbroad time window** | 2-hour JIT grant requests 30 days. | Backend PEP enforces approved window. |
| **Raw field via query API** | Dashboard masks field, yet REST search returns `password`. | Field omitted; test fails if raw value appears. |
| **Search inference** | Queries count records by rare user ID. | Purpose, rate, and aggregation controls trigger. |
| **Nested group inheritance** | User joins subgroup inheriting `READ_ALL` via parent group. | Effective-permission scan flags inheritance. |
| **Wildcard on new index** | `checkout-payment-debug` created matching `checkout-*`. | Sensitive fields stay blocked until onboarding review. |
| **IAM path outside SIEM** | User lacks dashboard role yet holds `GetObject` + KMS `Decrypt`. | Raw archive access blocked or gated behind dedicated grant. |
| **Orphaned service token** | CI exporter retired while API token stays active. | Owner review flags and revokes per policy. |
| **Offboarded scheduled report** | Employee leaves while bot still emails log CSVs. | Job, recipient, and token halted; old artifacts reviewed. |
| **Privilege shift mid-review** | Snapshot stale while new role gets added pre-signoff. | Version/revalidation catches drift before certification. |
| **Reviewer self-approval** | IAM admin self-grants and certifies `VIEW_RAW`. | Blocked by SoD or requires independent approval. |
| **Expired JIT grant** | Token/session attempts queries after grant TTL. | Effective deny/revocation holds; never rely solely on UI expiry. |
| **Break-glass without incident** | Caller passes `emergency=true`. | Denied absent an authorized emergency workflow. |
| **Break-glass post-incident** | Emergency grant stays active after closure. | Revoked with documented post-use audit. |
| **Pagination scraping** | 5,000 tiny queries substitute for export. | Rate/volume detection alerts by subject/scope/time. |
| **Export lacking export grant** | `SEARCH_MASKED` user calls export API. | Denied; requires separate `EXPORT_RESULTS` permission. |
| **External scheduled report** | Dashboard schedules export to new recipient. | Recipient, field, and purpose review required first. |
| **Raw query audit leak** | Search string carries synthetic token marker. | Shared SIEM audit omits raw search text. |
| **Audit deletion bypass** | Admin attempts deleting own access logs. | Blocked/alerted by isolated immutable audit boundary. |
| **Unauthorized retention edit** | Operator shortens TTL on logs under hold. | Hold/retention authorization rejects mutation. |
| **Cloud archive restore** | DR restores old logs into overly broad index. | Isolated restore enforces current policies pre-serving. |
| **Kubernetes pod logs** | Namespace role reads `stdout` holding fake secret. | Producer finding filed and access reviewed; RBAC never masks. |
| **Kubernetes node bypass** | User accesses node logs despite `pods/log` revocation. | Privileged cluster paths reviewed and scoped. |
| **APM baggage leak** | Span context carries synthetic email. | Stripped/rejected at producer/tracing boundary. |
| **DB bind logging** | ORM query log prints phone/test token. | Detected, sensitive capture disabled, copies/retention handled. |
| **Connector coverage gap** | Inventory API lacks rights to list Storage B. | Reported `UNKNOWN`, never zero grants/copies. |
| **SIEM vendor raw access** | Vendor support session holds `read-all`. | Converted to delegated scoped grant/approval with audit. |
| **Raw ticket attachments** | DLP scanner posts matched snippet to public tracker. | Restricted to metadata-only + isolated evidence vault. |
| **Dual identities per human** | User holds human role plus personal service API token. | Both identities inventoried and mapped to owner. |
| **Stale permission cache** | IAM revocation succeeds while search session stays live. | Verify effective deny or flag `PARTIAL`. |
| **Unclassified new index** | New index uncataloged while wildcard viewer matches. | Denied/flagged per policy, never defaulted `PUBLIC`. |
| **Cross-region copy** | Archive B carries looser KMS policy than A. | Target review detects policy divergence. |
| **Lingering export file** | Viewer revoked while CSV stays on shared drive. | Separate artifact/recipient cleanup; never claim full recall. |
| **PII inside metric labels** | Prometheus/export metric carries `email` label. | Metrics covered by review; sensitive labels stripped. |
| **Unverified row precision** | SIEM lacks reliable returned-row counts. | Telemetry gap marked `UNKNOWN`; never invent exfil byte claims. |
| **Rubber-stamp bulk approval** | Owner clicks approve on 500 grants blindly. | Require justifications, risk escalations, and spot checks. |
| **Inactive DR account** | Cold DR account untouched for 6 months. | Evaluated for recovery readiness rather than broken blindly. |
| **Provider API timeout** | Revoke API times out leaving partial state. | Re-query live state and reconcile idempotently pre-verify. |
| **Disabled audit pipeline** | Zero DLP alerts due to collector outage. | Coverage gap alerts fire rather than assuming zero reads. |
| **Deletion vs. audit hold** | PII deletion requested while audit holds record. | Scope reviewed; never wipe protected security logs illegally. |
| **Old backup replay** | Restored snapshot revives broad roles or raw PII. | Enforce current access/deletion gates prior to serving. |

### Core invariants to preserve

```text
A. Access decisions are tied to trusted actor, purpose, action and scope.
B. Viewer rights do not imply raw-view, export, decrypt or retention-admin rights.
C. Effective access includes inherited IAM, service tokens, archives and keys.
D. Unknown coverage is never reported as verified least privilege.
E. A review approval is not proof the provider change was enforced.
F. Expired or revoked grants cannot be used through alternate sessions/API paths.
G. Raw sensitive fields are not sent to the client when masking is mandatory.
H. Query/search audit must not create a second raw-PII/secret repository.
I. Break-glass requires limited authority and independent post-use review.
J. Source minimization and log access governance operate together.
K. Saved reports, exports and copies have separate recipients and lifecycles.
L. Review closure documents evidence, coverage gaps and residual owner.
M. Retention and legal holds govern log disposition, not a detector match alone.
N. Restored log archives enforce current access/restriction decisions.
```

## 38. Case study: Support group reads raw production logs via inherited rights

**Hypothetical context:** A multi-tenant e-commerce platform runs Spring Boot, Kubernetes, OpenTelemetry, a central SIEM, and an object archive in Region B. On-call, Support, Security, and Finance each require operational signals, yet **not the same scope of raw logs**.

**Current state:**

- `checkout-service` application logs emit status, order reference, and occasional raw `delivery_phone` inside exceptions when loggers serialize entire entities.
- `stdout` feeds via collectors into the central index; dashboards mask phones globally, yet the **Search API still returns the raw field**.
- Group `support-observability` is nested inside `prod-operators`, inheriting `LOG_INDEX_READ_ALL`.
- One support agent changed teams months ago while retaining legacy group membership.
- SIEM viewer roles forbid UI exports, yet the same principals hold `GetObject` on the archive bucket plus Region B KMS decrypt rights.
- A departed employee's scheduled report still emails daily CSVs to a shared mailbox.
- Security incident responders hold non-expiring raw-log grants "because we need them often."
- Query audits log raw search strings verbatim, one of which captured a synthetic bearer token.
- Production index retention is set illustratively to 30 days, while Region B archives keep object versioning without a clear owner or expiry.
- During a staging log-restore drill, teams spun up a fresh index lacking field-level projections.
- A closed incident left a forensic raw export sitting on a shared drive.
- Compliance asks for end-of-period attestation that "only authorized personnel view logs."

### Tasks

1. Build a data inventory from **producer → collector → index → archive → reports → DR restore**.
2. Classify each data/field type and pinpoint **what must never be logged at the source**.
3. Compute a support agent's effective access across direct roles, group inheritance, the SIEM search API, and object archive/KMS.
4. Build an `actor–purpose–action–resource/field/time` matrix for Support, SRE, Security, and external vendors.
5. Redesign `LOG_INDEX_READ_ALL` and wildcard grants without breaking valid troubleshooting.
6. Propose fixed field projections or split sensitive streams if the backend lacks field-level enforcement.
7. Design JIT/raw-view workflows for incident responders plus revocation upon ticket closure.
8. Inspect the scheduled report mailbox and old exports: **which credentials and copies require separate remediation**?
9. Explain why Region B bucket/KMS checks prove SIEM viewer denials are insufficient.
10. Fix producer logging instead of dashboard masking alone; define retention/holds and secret response if credentials entered logs.
11. Design metadata-only log-access auditing free of search-string PII.
12. Define the access-review workflow covering owners, snapshots, decisions, actions, and provider-side verification.
13. Write 12 negative tests covering alternate paths, revoked sessions, stale copies, trace attributes, inheritance, and restores.
14. Select KPIs confirming **reduced excess privilege and higher coverage** rather than fewer alerts alone.
15. Draft a truthful end-of-period summary distinguishing **verified controls from `UNKNOWN` gaps**.

### Reference remediation guide

| Finding | Remediation | Verification |
| --- | --- | --- |
| Raw phone in exceptions | Fix logger/DTO; drop full entity serialization; manage stored logs per policy. | Synthetic marker absent across `stdout`, collector, and index. |
| UI mask with raw Search API | Enforce server-side projection/field ACLs or split restricted store. | Viewer API/client receives zero raw fields. |
| Support group inheritance | Audit nested memberships, remove `READ_ALL`, issue scoped/JIT viewers. | Post-change effective permissions narrowed cleanly. |
| Transferred agent | Revoke roles/groups, sessions/tokens, and shared dashboards per scope. | Probe with agent identity fails deny tests, not just HR tickets. |
| Archive `Get` + `Decrypt` | Isolate IAM/KMS; restrict raw restore/export paths. | Direct storage + key bypass fails. |
| Scheduled reports | Kill job/token and remediate old artifacts/recipients. | Zero new deliveries; existing copies assigned owners. |
| Permanent Security raw grants | Convert to JIT tied to incidents/TTLs plus emergency runbook. | Grants expire automatically; post-use audits verified. |
| Raw search audits | Log query category, window/asset/decision, and opaque ref only. | Audit stream free of synthetic tokens. |
| Ownerless archive retention | Review categories, DR/hold rules, and version/copy cleanup. | Assigned owner, schedule, and verified disposal evidence. |
| Staging restore | Isolate restores, apply current IAM/field policies, test synthetics pre-serve. | Zero raw production data exposed to developers. |
| Raw forensic export | Move to restricted evidence vault if justified, or dispose copies. | Verified recipients, ACLs, retention, and scope limits. |

### Sample summary report

> Reviewed grants across SIEM, IAM groups, and Region B archive/KMS within checkout production scope. Inherited `LOG_INDEX_READ_ALL` for Support was removed; direct query APIs and archive paths passed synthetic deny tests. Security raw-view grants converted to expiring incident-scoped JIT access. One legacy scheduled export and stale copy are under owner-led retention cleanup. One vendor integration lacking metadata-inspection APIs remains uncertified; open finding assigned with owner and follow-up review date.

**Passing standard:** Never stop at UI role lists. Learners must trace **raw data paths and effective permissions**, cut PII before ingest, lock down queries/APIs/exports/restores, govern evidence and lingering copies, and report visibility limits honestly.

## 39. Exercises and self-check questions

### Exercise A — reviewing inherited grants

An analyst is approved only for `SEARCH_MASKED` on Service X, yet their group carries a wildcard view reaching Service Y, whose logs record request bodies. Describe how to verify effective permissions and prevent automatic exposure when Service Z launches.

### Exercise B — zero recent accesses

An account holds archive read/decrypt permissions with zero activity for a full year because it supports a disaster-recovery runbook. Should you auto-revoke it? **Hint:** evaluate recovery purpose, approved emergency workflows, key/identity durability, drills, and SoD; unused alone is inconclusive.

### Exercise C — investigator needs urgent raw logs

A security responder holds a valid incident ticket, yet masked dashboards lack details needed to assess a secret leak. Design `VIEW_RAW_EVENT` JIT covering time/index/field bounds, evidence vaults, audits, post-use review, and automatic expiry.

### Exercise D — permission revoked while files remain

A user loses SIEM access, yet a scheduled job still emails CSVs externally and prior downloads sit on disk. Separate what can be halted technologically, what cannot be recalled automatically, and how remediation status should be recorded.

### Exercise E — log-access audits leak more PII

An audit store logs verbatim `query_string` values where analysts searched by email or token. Redesign the audit schema so query abuse remains detectable without creating a fresh PII repository.

### Exercise F — reviewing without Region B archive visibility

A reviewer can inspect SIEM roles yet lacks permissions to list Region B bucket/KMS policies. Can they sign off `COMPLIANT` for the whole pipeline? **Hint:** no—record the coverage gap, owner, and plan to retrieve effective permissions.

### Quick check questions

1. Why can logs hold PII despite not being business database tables?
2. How does log access review differ from log access auditing?
3. How does `SEARCH_MASKED` differ from `EXPORT_RAW`?
4. Why do wildcard groups obscure role creep?
5. Can `GetObject` + `Decrypt` bypass a SIEM viewer restriction?
6. Can absent audit events prove nobody read the logs?
7. Why is UI-only masking insufficient?
8. Which conditions must bind a JIT grant?
9. Does granting Kubernetes `pods/log` RBAC redact `stdout` automatically?
10. Why must collector and service-account identities also undergo review?
11. When must event-driven reviews run instead of waiting for scheduled cycles?
12. Can scheduled reports keep running after a user offboards?
13. Why can't retention and legal holds be solved by simply deleting everything?
14. What can query counts and time filters infer?
15. Do audit-of-audit logs need separate access controls and retention?
16. How does `REVOKE_APPROVED` differ from `EFFECTIVE_DENIED`?
17. Which policies apply when restoring old logs during DR?
18. What architectural options exist when a backend lacks field-level RBAC?
19. Why should emails never be placed inside metric labels?
20. How do you report review coverage when uninventoried logs or copies exist?

**Core heuristic:** For every grant, answer **who – purpose – action – asset/field/tenant/time – inheritance/provision path – expiry – alternate paths – evidence – retention**. A single UI role never certifies the safety of the full log ecosystem.

## 40. Common anti-patterns

**"Logs are only for engineers, so classification isn't needed."** Logs, traces, and metrics routinely carry personal data, secrets, and business events.

**"Read-only users cannot cause leaks."** Raw searches and exports allow mass copying and cross-system correlation.

**"Hiding phone numbers in the dashboard means data is masked."** APIs, archives, exports, Kafka/DLQs, and developer tools may still carry raw fields.

**"One SIEM viewer role tells the whole permission story."** Group nesting, service tokens, object IAM, KMS, and backups create bypass paths.

**"Zero activity means the grant poses zero risk."** Unused raw grants remain targets for compromise or misuse.

**"We review quarterly, so offboarding can wait."** Role transfers, closed incidents, and new assets require immediate event-driven reviews.

**"Delete unused DR accounts immediately."** That can break disaster recovery; evaluate recovery purpose and drill coverage first.

**"All Security staff need permanent raw logs."** Most work succeeds with metadata, field projections, or scoped JIT.

**"Logging full raw search queries is best for auditing."** It copies searched emails, tokens, and SQL literals into a second sensitive store.

**"Self-approving grants you provisioned yourself."** Violates separation of duties and independent verification.

**"Revoking IAM in the console stops every active session."** Token caches, alternate roles, and scheduled jobs often outlive console clicks.

**"Deleting logs once a secret leaks finishes remediation."** Credentials still need revocation/rotation, copies need cleanup, holds apply, and producers must be fixed.

**"Zero SIEM alerts means nobody viewed data improperly."** Collectors drop coverage or audits carry blind spots.

**"Approving roles completes the review."** Decisions require effective-change verification and honest reporting of unknown paths.

**"Just log every request body to ease debugging."** Turns logging into an out-of-purpose data lake with wide exposure.

**"Just turn down the log level when PII leaks."** Level tweaks lower volume without removing leaks on error paths; fix contracts and tests.

**"Apply one retention duration across all logs."** Security evidence, debug traces, finance records, and privacy rules have distinct needs.

**"Object archives automatically match SIEM permissions."** IAM, KMS, and cross-region replicas operate under independent policies.

**"An expired export link means the file vanished."** Existing artifacts and downloaded recipient copies stay intact.

**"One 403 on search proves system-wide denial."** Check other APIs, backups, object storage, KMS, and privileged cluster routes.

**"Ban all log access whenever PII appears."** Minimizing at the source and scoping roles/time/fields outperforms blinding operations.

**"Audits are immutable, so keep them forever."** Integrity never waives retention, legal holds, or privacy limits.

## 41. Log access review implementation checklist

- [ ] Every log, trace, metric, and audit stream has an owner, classification, purpose, and retention ref.
- [ ] Data map spans producers, collectors, brokers/DLQs, indexes, archives, copies, reports, backups, and vendors.
- [ ] Checked for raw secrets/PII in HTTP bodies/headers/queries, SQL bind values, stack traces, span attributes, and metric labels.
- [ ] Structured logging field allowlists and redaction run pre-ingest or at the earliest feasible trust boundary.
- [ ] No raw tokens, passwords, or full payment credentials logged without strict justification.
- [ ] IAM reviews cover direct grants, nested group inheritance, wildcards, service identities, and admin bypasses.
- [ ] Every actor/grant binds approved purpose, resource, tenant, field/time/action scope, and expiry.
- [ ] `LIST`, `MASKED SEARCH`, `RAW VIEW`, `EXPORT`, `SHARE`, `RETENTION CHANGE`, `DELETE`, and `DECRYPT` are governed distinctly.
- [ ] `VIEW_RAW` is never inferred from `VIEW_LOGS` or platform-operator roles.
- [ ] Query backends enforce tenant/time/field constraints before returning results rather than masking raw data in UIs.
- [ ] Where backends lack field-level security, restricted streams/indexes are split or fronted by scoped gateways.
- [ ] Query DSLs/filter fields use allowlists; count/time-window/inference risks are evaluated.
- [ ] Rate/volume monitoring catches small paginated scraping and out-of-purpose bulk exports.
- [ ] Exports, downloads, and scheduled reports are gated actions with approvals, recipients, TTLs, and artifact lifecycles.
- [ ] Saved dashboards and scheduled jobs carry owners/expirations and terminate cleanly on offboarding.
- [ ] Archives, object storage, KMS keys, and direct APIs are audited alongside SIEM dashboard roles.
- [ ] Kubernetes `pods/log`, node/`exec` paths, and central collector paths are reviewed.
- [ ] APM, OTel baggage/spans, database slow-query logs, and audit streams have distinct content and access policies.
- [ ] Collectors, SIEM automation, DLP scanners, backup agents, and vendor API tokens have scopes, owners, and rotation.
- [ ] JIT and break-glass flows enforce incidents/assignments, step-up auth, tight TTLs, and post-use reviews.
- [ ] Separation of duties splits grant provisioning, reviewers, retention admins, and audit custodians.
- [ ] Scheduled risk-based cadences pair with triggers on offboarding, role changes, incident closures, and schema/role drift.
- [ ] Effective-permission snapshots capture inheritance, provider policies, and explicit coverage limits.
- [ ] Review decisions record justifications, owners, and versions rather than bulk rubber-stamping.
- [ ] Revocations/reductions propagate through IAM/platforms, sessions/tokens, and backend routes with verification.
- [ ] `REVOKE_APPROVED` or HTTP 200 responses are never equated with `EFFECTIVE_ACCESS_DENIED`.
- [ ] Log-access audits capture minimal metadata without raw queries/PII/tokens and maintain separate integrity/retention.
- [ ] Audit-of-audit and incident evidence access enforce strict scoping and SoD.
- [ ] Legal/dispute holds and forensic obligations are checked before deleting logs or archives.
- [ ] Source log cleanup reconciles archives/backups, exports, caches, test copies, and external recipients.
- [ ] Archive restores reapply current IAM, field, tenant, and deletion rules prior to serving.
- [ ] Cross-region and non-production copies carry approved purposes, owners, TTLs, and safeguards.
- [ ] Policy-as-code pairs with real PEPs and risk-approved degraded modes on audit failures.
- [ ] Synthetic negative tests exercise cross-tenant queries, inheritance, JIT expiry, exports, and archive bypasses.
- [ ] Uninspectable SIEM/IAM/KMS/archive paths are marked `UNKNOWN`, never `COMPLIANT`.
- [ ] KPIs monitor privileged grants, revocation verification, sensitive content findings, export/retention drift, and owner backlogs.
- [ ] Review closures document exact verified scope, limits, residual risks, owners, and next review dates.
- [ ] Writing policies/Markdown is never treated as proof of Content QA or live production enforcement.

## 42. Summary

**Log access review** protects **observability data and permissions over that data** across a unified lifecycle. Logs are never harmless by default: application logs, database audits, traces, metric labels, incident alerts, support bundles, and backups regularly carry **PII, secrets, linkable identifiers, or system security intelligence**. Access must be evaluated by **actor, assignment, purpose, action, resource/field/tenant/time scope, IAM inheritance, key/backup paths, and expiration**.

An effective program unites **data inventory, classification, source minimization, structured logging, effective-permission reviews, scoped query/export PEPs, JIT/break-glass, independent audits, retention/holds, deletion/copy reconciliation, and continuous verification**. Reviews never end when an owner clicks Approve or Revoke: confirm changes propagated across SIEMs, APIs, object archives, KMS, service accounts, and active exports, while reporting visibility gaps candidly.

**The ultimate goal is neither "let everyone read every log to debug faster" nor "lock all logs down blindly,"** but ensuring **authorized people and services receive exactly the signals needed for legitimate purposes, logs never hoard unnecessary sensitive data, every read/export/restore path carries clear rules and retention, and review outcomes are proven by true effective permissions rather than assumptions**.
