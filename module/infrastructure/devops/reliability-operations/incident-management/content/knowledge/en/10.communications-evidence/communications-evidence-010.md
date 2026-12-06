# Controlling Access Permissions and Retention for Incident Records

A major payment incident can generate a flood of artifacts: war-room chat, live incident docs, timelines, decision logs, dashboards, log/trace extracts, screenshots, customer ticket lists, status updates, and postmortems. During active response, wider visibility helps teams coordinate faster. Yet granting overly broad access or leaving share links alive too long turns recovery artifacts into leaks of customer data, infrastructure topology, or business secrets. Conversely, overly tight permissions block incoming shifts from opening evidence, and purging records too early leaves postmortem teams unable to evaluate decisions and improve operations.

This lesson belongs to the **Communications and Evidence** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact classification, and Incident Command organization to investigation, mitigation, and recovery verification—paired with emergency communications, blameless postmortems, runbook upgrades, and response drills. Accordingly, access control and retention governance are not just Security/Compliance chores at the end of an outage: they are a **coordination capability across the entire incident lifecycle**.

> **Principle:** Every record must have **a purpose, owner, classification, authorized viewers, canonical storage location, retention start trigger, and end-of-life rule**. Grant responders just enough access quickly; trim/revoke privileges when duties end; preserve evidence under valid holds; never assign one arbitrary retention period to every data type.

## 1. Learning Objectives

Upon finishing this lesson, you will be able to:

1. Identify each type of incident record and its sensitivity, from customer status updates to raw logs, traces, credentials, and personal data.
2. Design access matrices by role, purpose, environment, and phase, applying **least privilege** and *need-to-know*.
3. Provision fast access for the Incident Commander, On-call SRE, Technical Lead, Scribe, Communications Lead, and support teams without unbounded sprawl.
4. Use **RBAC/ABAC**, SSO/MFA, permission groups, time-bound **just-in-time** grants, and **break-glass** emergency access per policy.
5. Select storage locations, protect file/link sharing, govern bots, service accounts, guests/partners, and inspect audit trails.
6. Separate retention periods for **incident documents**, logs/traces, snapshots, chats, tickets, postmortems, exports, and backups.
7. Define **retention triggers**, expiration points, special preservation holds (*holds*), archive/deletion workflows, approval duties, and verification.
8. Hand off a post-recovery record package that stays queryable for blameless postmortems without retaining sensitive data longer than justified.
9. Drill granting, revoking, preserving, and handling mis-shared access during incidents.

## 2. What Data Types Make Up an Incident Record?

**An incident record** is not a single Markdown file. It is a collection of artifacts linked to an Incident ID, produced across multiple systems and people. Each artifact differs in **format, data subjects, read privileges, retention, exportability, and security level**.

| Artifact | Purpose | Potential sensitivity | Storage / access rules to watch |
| --- | --- | --- | --- |
| **Live incident document** | Single place tracking impact, roles, timeline, decisions, status | Internal data, endpoints, owners, investigation links | Responder-scoped ACL; safe summary for broader groups |
| **War-room chat/call** | Real-time coordination and task handoffs | Chat links, names, bot alerts, recordings/transcripts | Membership, recording, transcript, bot, and separate retention |
| **Decision/action log** | Choice rationale, approver, executor, outcomes | Technical details and operational risks | Preserve integrity and point-in-time decision context |
| **Dashboard/metric queries** | Measure SLIs, scope, before/after | Labels may hold customer IDs; links may hold tokens | Control datasource and sharing ACL; query/absolute time range |
| **Raw app/edge logs** | Trace errors, requests, dependencies | PII, cookies, auth headers, IPs, account IDs | Strict access controls, appropriate hot/tiered retention |
| **Distributed traces** | Link spans and failing request mechanisms | Baggage, request headers/bodies, user attributes | Restricted query links and exports; sampling, TTL |
| **Snapshots/diagnostics** | Preserve volatile state prior to restarts | Heap/core dumps, stacks, environments, payloads | Specialist permissions, controlled storage, never broadcast widely |
| **Deployment/config/IaC evidence** | Trace commits, artifacts, flags, and infra edits | Secrets, topology, security configurations | Version/audit links; never store raw secrets in incident docs |
| **Ticket/support data** | Confirm user and business symptoms | Identities, request text, transaction details | Customer-record ACLs; never copy PII into war rooms |
| **Customer/public updates** | Communicate impact and progress | Usually lower sensitivity once approved | Publication channel, correction history, authorized disclosure |
| **Postmortem and action items** | Learn and upgrade SLOs/runbooks/guardrails | Control reviews, exploitable bug details | Sanitized internal copy; raw evidence remains restricted |
| **Security/privacy investigations** | Investigate access, leaks, or special mandates | Highly sensitive data, audits/custody | Dedicated channels and owners; valid holds |
| **Backups/indexes/exports** | Recovery or search | Can retain raw data under different ACLs | Separate retention, access, and deletion semantics requiring review |

**Sensitivity depends on content and audience**, not artifact names alone. A screenshot appearing to show only a chart might expose customer IDs in tooltips and require raw-level protection. A public postmortem is safer when separated from restricted storage links, yet service names or topology may still be sensitive depending on the organization.

### 2.1. "Source of Record" vs. "Reference Index"

Every Incident ID should have a **canonical document** capturing owners, status, timeline, decisions/actions, and Evidence IDs. Yet that document need not hold raw data.

- **Source of record:** logs in the log backend, traces in tracing, deploy history in CD, tickets in helpdesk, approved postmortems in managed knowledge bases.
- **Reference entry:** E01/E02 with link, query, UTC time range, owner, limitations, and classification. Authorized users open the primary source directly.
- **Controlled snapshot/export:** used when sources have short retention or postmortem needs; requires explicit decisions on necessity, contents, ACLs, and its own retention limit.
- **Sanitized summary:** enough for IC, support, or leadership to track status without reading raw payloads.

**A link is not access control.** Unauthorized people should never be able to open raw evidence just by receiving a URL; authorized people can still view PII through that link. Pair reference IDs with real enforcement policies.

## 3. Classifying Records Before Designing Permissions

Classification must reflect organizational policy; below are **illustrative examples**, not mandatory security tier names.

| Illustrative tier | Typical data | Handling |
| --- | --- | --- |
| **PUBLIC_APPROVED** | Publicly approved incident status, user guidance | Published by authorized role; retain published update history |
| **INTERNAL_OPERATIONAL** | Sanitized incident timeline, impact scope, aggregate technical status | Accessible to operations / internal stakeholders with business need |
| **RESTRICTED_EVIDENCE** | Raw logs/traces, architecture details, customer info, PII-linkable request IDs | Authorized investigators only; verify ACLs and exports |
| **HIGHLY_RESTRICTED** | Secrets, core/heap dumps, specialized security/legal/privacy records | Dedicated storage and workflows; never distribute in war rooms |

A document can **change classification** as content evolves. A living doc may start with status notes only, then someone pastes raw PII logs—making the entire doc's permissions immediately inadequate. Conversely, after sanitizing and moving raw evidence to restricted storage, a summary can be shared more broadly **once all linked sections and version histories are reviewed**.

### 3.1. Commonly Overlooked Data Inventory

- Credentials inside signed URLs, connection strings, deploy logs, container environments, or attachments.
- Emails, phone numbers, IPs, account IDs, device IDs, addresses, or payment data inside logs/traces.
- Customer names inside dashboard legends, screenshots, notification previews, or war-room transcripts.
- Secrets hidden inside attachments that do not render in previews.
- Reporter identities and sensitive internal commentary.
- Partner lists, firewall rules, topology, cloud accounts, security policies.
- Copies of incident data inside ticket bots, wiki exports, forwarded emails, search indexes, and automation clipboards.

Do not rely solely on regex scanning for classification. Data can become sensitive via **linkability** (customer ID + timestamp + region) even without explicit names. Organizations need clear owners to review classification for ambiguous datasets.

## 4. Balancing Three Goals Together: Confidentiality, Integrity, Availability

Records governance must not turn into `"lock everything down."` During an outage, responders must access needed evidence; simultaneously, sensitive data cannot leak out of bounds, and decision trails must survive intact for post-incident review.

| Goal | Risk if missing | Example controls |
| --- | --- | --- |
| **Confidentiality** | Raw logs/PII/secrets reach unauthorized viewers | RBAC/ABAC, least privilege, link limits, redaction, encryption |
| **Integrity** | Timelines/decision logs silently altered, losing provenance | Version history, audit trails, source refs, restricted edit permissions |
| **Availability** | Responders and incoming shifts cannot open runbooks/evidence | Pre-provisioned on-call groups, controlled break-glass, fallbacks |
| **Accountability** | Unknown who granted access, exported, deleted, or decided | Owners, approvals, audit events, reasons, timestamps, reviews |

For example, raw logs saved inside one person's `"secure"` local folder stay confidential, yet **fail availability when that person rotates off shift or loses access**. Conversely, an `"anyone with link"` folder opens fast yet creates unquantifiable exposure. Designs must satisfy all four goals proportionally to risk.

## 5. Access Models: Least Privilege, RBAC, and ABAC

### 5.1. Least Privilege and Need-to-Know

**Least privilege** means granting the exact permission needed for the task (read, comment, edit, approve, export, share, delete), only for the duration and scope required. **Need-to-know** means not every participant in an incident needs raw evidence.

An incident document might grant Scribe edit rights on timeline, IC decision sign-off, On-call SRE read/append for evidence, Communications Lead read on sanitized copies; Support needs only impact stats and update schedules. Support staff should not automatically hold permissions to export all raw logs or alter retention.

### 5.2. How RBAC and ABAC Differ

- **RBAC (Role-Based Access Control):** permissions attach to roles such as `INCIDENT_COMMANDER`, `SCRIBE`, `SRE_ONCALL`, `SECURITY_REVIEWER`. Straightforward and aligns with identity groups.
- **ABAC (Attribute-Based Access Control):** decisions evaluate user, resource, and context attributes: team, environment, Incident ID, classification, region, incident state, grant window, or auth session assurance.
- They combine well: RBAC grants baseline capabilities; ABAC scopes to specific incidents and artifacts; JIT adds time-bound elevations when needed.

**Illustrative policy logic (conceptual, not a specific IAM vendor language):**

~~~text
Allow READ incident summary IF:
  principal has role INCIDENT_RESPONDER
  AND belongs to group assigned to Incident ID
  AND login session meets authentication policy.

Allow READ restricted raw evidence IF:
  principal has role APPROVED_INVESTIGATOR
  AND evidence belongs to assigned Incident ID
  AND access grant is currently active
  AND data/jurisdiction/contract attributes permit.

Allow MODIFY retention policy:
  only data owner / records owner via dedicated approval workflow.
~~~

No role should receive **global system-wide privileges** simply because an incident is high severity. When elevated access is needed in emergencies, use controlled mechanisms instead of opening all logs/clusters to the entire war room.

### 5.3. Role-Based Access Matrix

This matrix is a **design template** to adapt per organization. States: `R` = read, `E` = edit assigned sections, `A` = approve/publish per authority, `—` = not granted by default.

| Role | Internal incident doc | Restricted raw logs/traces | Decision/action log | Customer updates | Retention/hold governance |
| --- | --- | --- | --- | --- | --- |
| **Incident Commander** | R/E status, assignments | R when justified and authorized | A decisions, R all | A per workflow | Propose/delegate per process, cannot bypass all policies |
| **Scribe** | E timeline/evidence refs | Conditional R, not raw by default | E entries, cannot self-approve decisions | R approved copy | None |
| **On-call SRE** | R/E technical observations | R for scoped investigation | E assigned evidence/actions | R status | None |
| **Technical Lead / SME** | R/E sourced findings | R within needed investigation scope | E proposals, R decisions | R summary | None |
| **Communications Lead** | R suitable copy | — | R approved portions | E/A per workflow | None |
| **Support / Business** | R appropriate summary | — | R action summary | R/contribute per duty | None |
| **Security/Privacy Investigator** | R per purpose | R within approved scope | R relevant evidence | Consulted on leaks | Manage holds/retention within delegated authority |
| **Records / Data Owner** | R when needed | Conditional | R linked sources | — | A policies/retention per workflow |
| **Partners / guests** | Targeted excerpt only | — unless covered by separate agreement/approval | — or controlled shared parts | Approved info | None |

A `"read"` cell **does not mean automatic provisioning**. For raw evidence carrying PII or customer data, check contracts, service scope, classification, and individual clearances. Values marked `A` represent workflow roles, not bypassing system approval gates.

### 5.4. Riskier Actions Beyond Reading

Many platforms separate permissions into view, comment, edit, version, export/download, create share link, reshare, add bots, manage ACLs, and delete. Never treat `Editor` as harmless for everyone, because editors can often:

- Paste raw logs/PII onto a shared page.
- Invite outsiders, generate public links, or export the entire doc.
- Edit/erase decision logs and approval trails.
- Alter retention or other controls if the app bundles permissions.

Where platforms lack granular separation, compensate with explicit owners, reviews, audits, separate folders, or alternative tools—**never claim your system enforces controls it lacks**.

## 6. Identity, Group, and Emergency Access Management

### 6.1. SSO/MFA, Groups, and Individual Accounts

A practical operating model:

1. Use individual identities/SSO with policy-compliant MFA rather than sharing an `"incident-admin"` account.
2. Maintain standard groups for on-call, IC, and Scribe; bind access to **current assignment** on the incident.
3. Separate access to canonical folders/docs from raw evidence in backend stores.
4. Record owners and backups so documents never get locked inside one personal account.
5. Perform offboarding / end-of-shift cleanup: revoke temporary grants so departing members retain no sensitive access.
6. Govern automation/bot accounts with least privilege and dedicated credentials.

Never assume `"anyone in the chat channel should access all raw logs"`; chat membership and log-backend access are **two separate authorization systems**.

### 6.2. Just-in-Time (JIT) Access

**JIT access** lets an SME obtain time-limited read access to needed logs, tied to a ticket/Incident ID and justification, expiring automatically. It should record:

- Requester, justification, resource/scope, privilege level, and expiration time.
- Policy-driven approval or pre-approved rules for specific scenarios.
- MFA/session assurance checks matching data tier.
- Logging of who approved, who accessed, and what was exported where supported.
- Manual early revocation when the task finishes.
- Escalation path if self-service fails, so recovery is never blocked.

**JIT duration is not record retention.** Read access expiring after one hour does not mean logs delete after one hour. Equally, a long-retention file does not entitle its creator to read it forever.

### 6.3. Break-Glass: Emergency Access Is Not a Permanent Backdoor

When IAM/SSO fails or urgent intervention is needed, organizations can maintain pre-engineered **break-glass access**. Controls must enforce:

- Activation only when explicit trigger conditions are met.
- Secure credential custody and narrowest feasible privilege scope.
- Logging Incident ID, justification, activator, timestamp, and accessed resources.
- Independent alerting/monitoring and post-use review.
- Revoking or rotating break-glass credentials/privileges once normal auth recovers.
- Prohibiting break-glass usage to bypass routine authorization for non-emergencies.

Without an approved mechanism, **never spin up ad-hoc shared accounts** mid-incident. The IC must weigh alternate collection paths or escalate to authorized roles.

### 6.4. Bringing External Partners or New Teams Into the War Room

A payment partner may need traces concerning their dependency without seeing customer lists or internal topology. Instead of adding the partner to the entire incident doc:

- Create a **sanitized summary/trace excerpt** matching confidentiality agreements.
- Share over authorized channels after verifying identities and validity windows.
- Log sender, recipients, purpose, and published link.
- Assign an owner to revoke access once resolved.
- Check contracts, data residency, and transfer rules when customer content is involved.

When a partner's task ends, revoke their access explicitly; closing a chat channel does not invalidate previously issued links.

## 7. Controlling Channels, Links, and Record Copies

### 7.1. Commonly Overlooked Sharing Surfaces

An incident touches tickets, chat, video calls, Git issues, dashboard permalinks, object storage, email, wikis, and postmortem tools. Each inherits permissions and retention differently.

| Surface | Risk | Required check |
| --- | --- | --- |
| **Chat channel** | Newly added members see full history; bots copy messages; threads/previews forward | Member list, guests/partners, bots, exports, recordings, and retention |
| **Incident document** | `"Anyone with link"` sharing, inherited folder ACLs, comments/changelogs leaking raw data | ACLs, editors/sharers, version history, attachments |
| **Dashboard/log link** | URL carries tokens, grants broader scope, or uses rolling time windows | Datasource ACLs, query variables, absolute time range, signed-link expiry |
| **Object storage** | Exports left public, broad default ACLs, missing owners | Bucket/object permissions, encryption, audits, lifecycle rules |
| **Ticket/helpdesk** | Syncs to vendor or customer portals; private fields exposed | Field-level visibility, external participants, attachment ACLs |
| **Video call / recording** | Screen share exposes secrets; transcripts kept long-term and processed by AI/bots | Recording policy/consent, transcript permissions and retention |
| **Email / notifications** | Auto-forwarding and unrevocable distributed copies | Recipient list, sanitized body/attachments |
| **Search / index / backups** | Old data persists after deleting primary copy | Indexing policies, backup retention, and expiration pipelines |

An unguessable random string in a URL **is not authorization**. If a URL itself grants credentials, treat it as a secret; if it is merely a locator, viewers must still pass real ACL checks.

### 7.2. Source Permissions vs. Snapshot Permissions

An engineer authorized in the log backend can export a CSV. That CSV **does not automatically inherit** the backend's ACLs. Post-export, it might sit in a shared folder, a laptop, or a ticket attachment visible to other audiences. Hence every **copy** needs its own owner, classification, ACL, and disposal deadline.

Pre-export check:

- Do the purpose and audience genuinely require a copy, or does a source link suffice?
- Does it contain credentials/PII? Can fields be filtered or aggregated?
- Is the destination store approved and permissioned equivalently to the data tier?
- Are metadata/queries/time windows preserved for re-verification?
- Who governs permissions, retention, and deletion of the export?
- Will the copy propagate into postmortems, tickets, or backups?

Never export raw evidence merely because `"log backend TTL is about to expire"` without documented justification and approved storage. For postmortem preservation, go through records/security/data-owner workflows.

### 7.3. Protecting Decision Log Integrity

Decision logs must tell postmortems **what the IC knew and decided at that time**. Safeguards include:

1. Restricting who can record decisions or change approved statuses.
2. Assigning immutable IDs, `decided_at` UTC, decision text, rationale, approver, and action owner.
3. Using revision history/audits where supported; never silently rewriting old entries.
4. Adding timestamped corrections linked to prior versions when fixing mistakes.
5. Avoiding verbatim sensitive data inside rationales; cite restricted evidence refs instead.
6. Maintaining backup/recovery matching criticality.

**Integrity does not mean anyone can keep raw payloads forever.** A record can preserve full audit history while still honoring retention and access controls.

## 8. Retention: How Long, Starting When, and Why?

**Retention** defines how long a record must be kept, under what conditions, from which start trigger, in which storage tier, and what happens upon expiry. One single number cannot govern all `"incident data,"` since each artifact has distinct purposes and obligations.

### 8.1. Essential Questions When Setting Retention

| Question | Meaning |
| --- | --- |
| **What** — which record? | Incident summary, raw logs, traces, support tickets, dumps, recordings, postmortems, backups |
| **Why** — purpose for keeping? | Active investigation, recovery verification, postmortem, audit, security, contracts |
| **Who** — who decides? | Records/Data Owner, Security/Privacy, Legal, or authorized role |
| **Start/trigger** — counting from when? | Creation, event time, ingestion, incident closure, approval, or ticket resolution |
| **Duration** — how long? | Per approved retention schedule for that category/jurisdiction/system |
| **Where** — which storage tier? | Hot log backend, restricted archive, object store, backups, and search indexes |
| **Exceptions** — any holds? | Security investigation, legal preservation, open cases, or approved exceptions |
| **End action** — what happens at expiry? | Delete, strip access, archive, destroy keys, tier shift; verified within system capabilities |
| **Proof** — how is it verified? | Lifecycle job audit, exception reports, copy and link checks |
| **Dependencies** — used elsewhere? | Postmortem refs, client tickets, dashboard snapshots, backups/replicas |

Never guess day counts from gut feel. Retention periods for privacy, auditing, security, contracts, or law vary by jurisdiction and company; conflicts must be resolved by policy owners through approved channels. This lesson teaches **methodology**, never claiming any specific retention duration as a universal legal rule.

### 8.2. Retention Differs from Access Duration

Three independent dimensions often get conflated:

- **Retention:** how long the data exists.
- **Access entitlement:** who may view/edit/export it, and until when.
- **Availability tier:** online/hot, archived, cold, or backup; may require restoration to read.

For example, raw traces might remain in a restricted archive while an external SME's read grant expired right after the incident. Or an internal runbook remains readable long after supporting raw logs expired per policy. `"Archived"` does not mean `"inaccessible,"` and `"access revoked"` does not mean `"data deleted."`

### 8.3. Record Lifecycle Across Incident Phases

~~~mermaid
flowchart TD
    A["Incident opened: create record, classify, assign owner/ACL"] --> B["Active response: update, purpose-bound access"]
    B --> C["Mitigate and verify recovery"]
    C --> D["Close incident: review permissions and inventory evidence"]
    D --> E["Postmortem & follow-up: retain required sources"]
    E --> F{"Valid hold/exception active?"}
    F -- "Yes" --> G["Restricted preservation store; hold owner reviews periodically"]
    G --> F
    F -- "No" --> H{"Retention period expired?"}
    H -- "No" --> I["Archive or hold per approved tier/ACL"]
    I --> H
    H -- "Yes" --> J["Delete/dispose or process per policy"]
    J --> K["Log outcome, inspect copies and exceptions"]
~~~

This diagram illustrates **lifecycle logic**, not an auto-purge script for everything. Some records count from event time, others from closure or export creation; legal/security holds pause deletion. Nor does a hold authorize holders to distribute records more broadly.

### 8.4. Retention Schedule by Artifact Type (Without Universal Numbers)

| Record type | Common trigger to define clearly | Questions when setting retention |
| --- | --- | --- |
| Raw logs | Event/ingest time or object creation | Hot TTL? Archived? Contains PII? Which queries needed for postmortem? |
| Traces | Event time, sampling/backend ingestion | Detail TTL is short; what exports are needed, and to which store? |
| Granular metrics | Sample/bucket creation | Downsampling applied? How are key spike snapshots kept? |
| Incident document | Creation/closure per policy | How long to keep summary and decisions; is raw separated? |
| War-room chat/recordings | Message/call creation time | Are recordings/transcripts more sensitive than chat? Do bots copy? |
| Evidence exports | Export creation or incident trigger | What drives expiry? Does it have a dedicated owner? |
| Support tickets | Ticket resolution or system rule | Separate customer-service retention obligations? |
| Postmortems | Approval/publication per policy | Can sanitized copies outlive raw? Do links point to expired TTL sources? |
| Security/privacy evidence | Event/case milestone, dedicated hold | Hold owner, scope, reviews, and release |
| Backups/snapshots | Backup creation/schedule | How long do deleted live records linger in backups; how are restores handled? |

When sanitized records outlive raw evidence, state honestly: **`"raw source expired per retention; conclusions rely on snapshot E04 captured at X"`**—never claim readers can still re-run every original query.

## 9. From Retention Policy to Verifiable Execution

A policy saying `"keep records N days"` is unenforceable without specifying **which objects**, **start date**, **timezone**, **exceptions**, and **copy status**. Otherwise, an object vanishes mid-postmortem while a chat export survives indefinitely.

### 9.1. Minimum Retention Manifest

An inventory table by Incident ID should include:

| Field | Meaning |
| --- | --- |
| `incident_id`, `record_id` | Record identifier, version, and origin |
| `record_type` | INCIDENT_DOC, RAW_LOG, TRACE, EXPORT, TICKET, POSTMORTEM… |
| `classification` | Reviewed classification tier, not inferred from file extension alone |
| `purpose` | Valid reason for keeping (postmortem, monitoring, compliance) |
| `owner` / `policy_owner` | Record custodian vs. who holds authority to change policy |
| `source_of_record` | Primary storage and linked references/exports |
| `created_at_utc` / `event_at_utc` | Actual timestamp basis for that type |
| `retention_trigger` | Event starting the clock per policy |
| `trigger_at_utc` / `expire_at_utc` | Start timestamp and expiry timestamp where determinable |
| `access_policy_ref` | Authorized groups, privilege level, and review method |
| `hold_status` | Whether held, owner, scope, and release status |
| `tier_and_location` | Hot, archive, object store, backup, approved path |
| `disposal_action` | Delete/anonymize/archive/cryptographic erase per policy |
| `disposal_evidence` | Job outcome, audit event, remaining caveats |
| `linked_ids` | Related evidence/decisions/tickets/postmortems |

**Note:** never copy customer details, tokens, or secrets into the manifest just to `"describe"` a record. Record IDs and policy attributes suffice for workflow; raw details remain in restricted storage.

### 9.2. Hypothetical Example Policy with Concrete Durations

For learning how calculations work, assume **a fictional organization** approved the internal policy below. These numbers are **not recommendations or legal mandates**:

| Record class in exercise | Hypothetical rule | Purpose |
| --- | --- | --- |
| Raw application logs | 14 days from log ingestion | Near-incident investigation |
| Raw distributed traces | 7 days from trace ingestion | Short-term request path analysis |
| Restricted evidence exports | 30 days from export creation unless excepted | Targeted postmortem support |
| Sanitized incident documents | 180 days from IC incident closure | Decision analysis and runbook improvement |
| Approved postmortems | Per organization's knowledge retention schedule | Learning and action-item tracking |
| Security/Legal holds | Pauses deletion **within exact scope** until hold owner releases | Evidence preservation per dedicated workflow |

Suppose logs were ingested at `2026-10-14T10:00:00Z`; under that exact hypothetical rule, expiry is `2026-10-28T10:00:00Z`. If the incident closed at `2026-10-15T16:00:00Z`, the **incident document's** 180-day expiry calculates from closure—never add 180 days to the first log timestamp. If a hold covers specific logs, explicitly record **which log objects** are held, why, and who can release.

Real systems apply different policies, shorter or longer. Policy selection requires organizational governance balancing business need, sensitivity, applicable law/contracts, and technical limits.

### 9.3. YAML Example of a Retention Inventory Entry

~~~yaml
incident_id: INC-20261014-082
record_id: E12-EXPORT-1
record_type: RESTRICTED_LOG_EXPORT
classification: RESTRICTED_EVIDENCE
purpose: "Cross-check failed checkout requests in postmortem"
source:
  evidence_id: E12
  system: "Central log backend"
  query_ref: "Q12, absolute UTC range; query text in restricted store"
  storage_ref: "INTERNAL_RESTRICTED_OBJECT_REFERENCE"
created_at_utc: "2026-10-14T11:40:00Z"
retention:
  policy_ref: "EXAMPLE-POLICY-EXPORT-30D"
  trigger: EXPORT_CREATED_AT
  trigger_at_utc: "2026-10-14T11:40:00Z"
  duration: "P30D"
  expiration_at_utc: "2026-11-13T11:40:00Z"
  timezone: UTC
access:
  groups: ["INCIDENT_INVESTIGATORS"]
  export_allowed: "ONLY_WITH_APPROVAL"
  owner_role: "On-call SRE"
hold:
  status: NONE
  owner_role: "Records/Security owner when applicable"
lifecycle:
  tier: RESTRICTED_ONLINE
  end_action: "DELETE_AS_APPROVED_POLICY"
  verify_by: "Storage lifecycle audit and inventory review"
related:
  decision_ids: [D03]
  postmortem_id: PM-082
status: ACTIVE
~~~

This is an **illustrative manifest**: `P30D` is ISO 8601 duration syntax for 30 days, not directly executable syntax on every storage engine. `expiration_at_utc` must follow organizational rules accounting for triggers and storage semantics. Role titles like `owner_role` or `policy_ref` are placeholders, not substitutes for confirmed people or policies.

### 9.4. Expiration Date Does Not Equal Immediate Deletion

Platforms run lifecycle jobs on schedules, so objects can persist past their nominal expiry timestamp. Systems involve:

- Index, bucket, log-group TTLs, or retention policies;
- Object storage lifecycle rules and versioned delete markers;
- Archives with restore latencies;
- Backups on separate schedules and lifecycles;
- Preservation workflows where valid holds pause disposal.

Therefore, separate **policy expiration** from **disposal completed**. Never report `"deleted"` to an audit simply because the manifest date passed. Verify against storage job/audit results and check managed copies.

### 9.5. Never Copy Raw Data to Evade TTL

When traces near retention expiry, an engineer might suggest downloading the entire trace database onto a personal drive `"just in case."` That increases risk and exceeds approved scope. Instead:

1. State the postmortem question to verify and the exact samples/attributes truly needed.
2. Check which policy covers the original and whether preservation rules apply.
3. Ask the authorized owner to approve the export/snapshot, classification, and target repository.
4. Strip unneeded fields, eliminate secrets/PII, retain provenance and sampling caveats.
5. Set a **dedicated retention** on the exported copy and track its expiry.
6. Note clearly that the snapshot does not replace the expired primary source.

A dashboard screenshot is also a **managed copy**, not just CSVs or log files.

## 10. Retention Exceptions: Security Holds, Legal Holds, and Open Investigations

Sometimes scheduled deletion would destroy evidence needed by an authorized investigation. Yet **tagging `"major incident"` does not grant permission to keep all data indefinitely**.

### 10.1. How Holds Work

An approved hold mechanism should record:

| Field | Required detail |
| --- | --- |
| Hold ID | Unique ID linked to Incident ID/case |
| Owner / authority | Authorized role or unit per policy |
| Justification | Valid business/security/legal basis and scope |
| Affected records | Specific IDs, object prefixes, log streams, or confirmed datasets |
| Effective at | Start timestamp; assessment of whether any data already expired |
| Access restrictions | Who may view held evidence; often narrower than coordination docs |
| Review cadence | Periodic review milestone; never infinite by default |
| Release authority | Who can lift the hold, workflow, and decision evidence |
| Disposal after release | How expiry is recalculated or evaluated under current policy |

Holds aim to **prevent deletion/mutation of required records**, not allow broader downloading or sharing. Access during a hold may be tighter than during availability troubleshooting.

### 10.2. Workflow for Reviewing Extended Retention Requests

~~~mermaid
flowchart TD
    A["Request to retain evidence past normal TTL"] --> B["Identify record ID, purpose, classification, owner"]
    B --> C{"Valid authority and justification?"}
    C -- "No" --> D["Apply normal policy; save sanitized summary if valid"]
    C -- "Yes" --> E["Approver/owner defines scope, review date, and store"]
    E --> F["Apply hold/retention exception to exact records"]
    F --> G["Audit, enforce ACL, check versions/backups"]
    G --> H["Periodic review: still needed?"]
    H -- "Yes" --> G
    H -- "No" --> I["Logged hold release"]
    I --> J["Check policy and execute disposal when eligible"]
~~~

If a record falls under **multiple** retention rules/holds, precedence must be decided by policy and authorized roles. `"Take the longest date"` can fail under specialized regulatory mandates or prohibited-storage rules; follow approved processes rather than ad-hoc scripts.

### 10.3. When Records Were Already Purged Before a Hold Applied

Never claim recoverability without proof. Record:

> "SEC-HOLD-04 approved after log backend reported TTL elapsed for certain streams. Checked central sources and remaining valid copies, yet data covering X–Y could not be confirmed recoverable. Evidence gap E31; owner continues evaluating per procedure."

Never attempt `"recovery"` by accessing unauthorized personal copies or unapproved backups. An **honestly documented data gap** is valuable input for a blameless postmortem.

### 10.4. Do Not Guess Legal Requirements

Records with PII, customer info, or suspected security breaches face vastly different preservation and notification rules by contract, industry, and jurisdiction. Runbooks should cite **escalation paths** to Legal/Privacy/Security and policy IDs—never invent statutory deadlines without verified applicability. This lesson does not substitute for legal advice or official retention schedules.

## 11. Storage Tiers, Archiving, Deletion, and Copy Checks

### 11.1. Tier Transitions Do Not Mean Deletion

- **Hot/active:** fast lookup during active response.
- **Warm/cold/archive:** differing cost/restore speed; access often restricted and requires restore approval.
- **Backup/replica:** supports system recovery; not necessarily indexed/queryable like live sources.
- **Deleted/disposed:** completed per policy within technically verifiable scope.

When archiving, manifests must record **location, owner, permissions, format, restore procedure, and retention**. If an incoming responder needs a cold-tier trace, procedures must explain how to request it so the team doesn't assume `"the file vanished."`

### 11.2. "Deleting" a Record Has Multiple Meanings

| Action | Meaning | Limitation |
| --- | --- | --- |
| Revoke ACL | Blocks one or more viewers | Data and copies still exist |
| Remove link from incident doc | Removes one visible pointer | Underlying object may remain reachable via old URL |
| Delete marker / versioned delete | Hides current visible version | Older versions may persist |
| Lifecycle deletion | Platform purges on schedule | Has latency and platform-specific scope |
| Backup expiration | Backup copies reach end of life | Earlier restores can recreate copies |
| Redaction / anonymization | Transforms content | May still allow re-identification if algorithm/linkage weak |
| Cryptographic erasure | When properly engineered, renders data unreadable by destroying keys | Depends on key management, key backups, and crypto design |
| Secure disposal | Executed via approved storage mechanism and policy | Needs execution proof; never assert absolute erasure across all systems blindly |

**Never equate `"removed from UI"` with `"erased from every system."`** Search indexes, attachments, audits, backups, or exports can retain copies. Keep verification scope transparent; out-of-control copies may need flagging as unconfirmed residual risk.

### 11.3. Backups and Restores

Suppose raw logs expire in live storage while older backups still contain them. Days later, the team restores a backup to recover a system. Without controls, expired data can **reappear**. Retention designs should clarify:

- How long backups live and whether different rules govern them vs. live data.
- How default ACLs and expired data are handled upon restore.
- Whether records under active holds are properly preserved in scope.
- Whether restore audit logs adequately track who accessed restored data.
- Technical limits preventing selective backup deletion; who approved and accepted the risk.

Some systems provide WORM/object-lock immutability to block premature edits/deletes; useful where mandated, yet **misconfigured locks can force sensitive data to outlive policy limits**. Never turn on long locks across all raw logs without approval and impact review.

### 11.4. Verifying Disposal with Proportional Evidence

An audit check entry can look like:

~~~yaml
incident_id: INC-20261014-082
record_id: E12-EXPORT-1
lifecycle_event: DISPOSAL_REVIEW
expected_expiry_at_utc: "2026-11-13T11:40:00Z"
hold_status: NONE
storage_job_ref: "LIFECYCLE-JOB-EXAMPLE"
observed_result: "Primary object no longer retrievable under normal access"
checked_at_utc: "2026-11-14T09:00:00Z"
checked_by_role: "Records Operator"
scope_verified:
  - "Primary object in restricted export store"
not_verified:
  - "Separate backups and independently downloaded copies"
next_action: "Evaluate backup lifecycle per approved policy"
status: PARTIALLY_VERIFIED
~~~

This intentionally marks **PARTIALLY_VERIFIED**: failing to fetch an object from the primary bucket does not prove every copy vanished. Use `DISPOSAL_COMPLETE` only when workflows verify all required scopes.

## 12. Governance Roles and Handoffs in Incident Command

### 12.1. Clarifying Who Decides What

| Role | Responsibilities regarding permissions and retention |
| --- | --- |
| **Incident Commander** | Ensures responders have needed access, escalates promptly; approves sharing/actions within authority; does not unilaterally override retention policies |
| **Scribe** | Records needed ACL/record refs, owners, audit timeline, summary recipients, and evidence gaps |
| **On-call SRE / Observability Owner** | Supports scoped log/trace access, explains hot TTLs, classifies exports, prevents ad-hoc raw copying |
| **Technical Lead / SME** | Identifies sources needed to test hypotheses, minimum sufficient detail, and data-loss risks |
| **Communications Lead** | Releases only audience-appropriate approved updates, logs sent history, avoids leaking links or raw details |
| **Records / Data Owner** | Owns retention schedules, record inventory, archive/disposal approvals, and exception rules |
| **Security / Privacy / Legal** | Assesses sensitive data, special privileges, leaks, holds, and applicable obligations within mandate |
| **IAM / Platform Administrator** | Implements permission groups/JIT/break-glass, audits grants/revokes, assists fixing mis-scoped access |
| **Incident Reviewer / Postmortem Owner** | Uses sanitized sources, requests justified preservation prior to TTL, tracks action items |

Technical capability does **not equal** retention authority. For instance, an SRE might have console permissions to change a log group's TTL, while changing policy requires Records/Security approval. Separate technical execution privileges from policy decision authority.

### 12.2. Phased Permission Workflow

| Phase | Grant / keep permissions | Mandatory checks |
| --- | --- | --- |
| **Detection & classification** | On-call and IC per policy; Scribe opens coordination doc | No public links; incident properly scoped |
| **Investigation / mitigation** | JIT for SMEs by business need; raw evidence to investigators only | Membership, MFA if required, export audits, and ACLs |
| **Shift handoff** | Ensure incoming owner can open sources; no shared personal accounts | Test opening main E sources; transfer valid entitlements |
| **Recovery / closure** | Revoke temporary/guest grants; keep assigned postmortem reviewers | Check bots, tokens, shared links, folder ACLs, and exports |
| **Postmortem** | Sanitized copies for reviewers; raw restricted or validly preserved | Provenance, retention, and TTL-expired sources noted |
| **Archive** | Minimum read access per record function; periodic reviews | Purge redundant exports; verify ownership |
| **Retention expiry** | Delete per policy if no hold; log outcome | Verify objects/copies and exceptions |

Closing an incident does not mean wiping all data immediately or revoking approved summary reads. Instead, closure should trigger **a review of temporary grants and copies**, since guests and bots no longer have active duties.

### 12.3. Handing Off Access Without Losing Investigative Capability

A helpful handoff note:

> "INC-20261014-082, 14:30 UTC — Incoming on-call assigned to incident group. Canonical doc and E01/E03 metrics accessible; E12-RAW is restricted raw log requiring JIT grant in checkout/sg scope—no public links. Sanitized E12-SANITIZED for war room reviewed. Tracing backend has short TTL; export E13 awaits Records Owner decision on retention extension. Partner Payment-P temporary summary access expires post-session; IAM Owner tracking revocation."

This tells incoming responders **how to keep working**, without pasting raw sensitive info into the handoff.

### 12.4. Audits Are Not Individual Blame Hunts

Audit trails verify permissions, integrity, and record handling: who granted access, who exported, when, and in what scope. In blameless postmortems, use audits to inspect **system conditions**: why manual grants were needed mid-incident, why incoming shifts lacked runbook access, or why exports went unrestricted.

Never treat audit logs by default as proof `"the last person to open the file caused the incident."` Cross-check context, purpose, change logs, and observation limits before drawing conclusions.

## 13. End-to-End Scenario: Checkout Incident with Multi-Tier Record Package

This is a **hypothetical scenario for learning**, not a real system or policy. Checkout API in Singapore sees elevated HTTP 503. Incident ID `INC-20261014-082`. War room includes IC, Scribe, SRE, Payments SME, Support, and later a payment partner representative.

### 13.1. Incident Timeline and Generated Artifacts

| UTC 2026-10-14 | Event | Record | Permission note |
| --- | --- | --- | --- |
| 10:04 | Checkout 5xx metric rises | E01 metric query + dashboard | Safe aggregate; query contains no customer IDs |
| 10:07 | Alert fires, on-call acks | E02 alert rule/timestamps | Response team |
| 10:09 | IC declares provisional SEV-2 | Incident doc + D01 | Editor access scoped by role |
| 10:12 | Technical Lead opens raw trace with headers and customer attributes | E03-RAW | RESTRICTED_EVIDENCE |
| 10:14 | Scribe records reviewed trace summary | E03-SANITIZED | War room per need-to-know |
| 10:18 | Payments SME asks partner to help check timeouts | E04 external handoff summary | Approved data only; no full doc access |
| 10:23 | JIT grant for internal dependency specialist | IAM-A01 | Scoped to relevant logs, with expiry/reason |
| 10:31 | IC approves runbook mitigation | D02 + A01 | Log evidence, owner, verification |
| 10:42 | Metrics and synthetics meet hypothetical criteria in window | E05 recovery verification | Link source with query/UTC |
| 11:10 | IC transitions to monitoring | Status update | Approved summary |
| 11:45 | SRE exports log subset needed for postmortem | E12-EXPORT-1 | Records Owner approved, restricted store, separate retention |

Because E03-RAW remains in the tracing backend, **the team need not attach it to the incident document**. E03-SANITIZED records the timeout span, latency, region, and restricted source ref—enough for IC and Payments SME to align. The partner receives an approved summary, needing zero access to customer tickets or Authorization-bearing logs.

### 13.2. How the Permission Matrix Is Decided

| Group | Document / dataset | Permissions considered | Rationale and conditions |
| --- | --- | --- | --- |
| IC / Scribe | Incident doc + timeline | Role-based R/E | Coordinate and record facts |
| SRE / Technical Lead | E01, E03-RAW | R scoped to checkout/sg | Investigate timeouts; requires auth/authorization |
| Payments SME | E03-RAW or E03-SANITIZED | By clearance and specific need | If raw contains customer attributes, enforce explicit restriction |
| Support | Impact summary | R | Assist customers; no raw traces needed |
| Communications Lead | Reviewed status | R/E/A per workflow | Draft notices; no raw logs needed |
| External partner | E04 external summary | Time-bound R | Contractually appropriate subset only; no full doc |
| Records Owner | Retention manifest | R/E/A per policy | Govern exports and disposal |
| Security / Privacy | E03-RAW if needed, audits | Conditional | Assess sensitivity and exceptions |

**Never assume external partners may export summaries.** If the platform cannot block downloads, weigh acceptance risk or pick another channel. Expiring a link never recalls copies already downloaded.

### 13.3. Provisioning Emergency Privileges

Suppose at 10:23 an external-to-on-call dependency specialist is needed. IAM Owner creates a JIT entitlement:

~~~yaml
incident_id: INC-20261014-082
access_grant_id: IAM-A01
subject_role: "Approved Dependency SME"
purpose: "Investigate checkout payment timeout"
resource_scope:
  service: checkout-api
  environment: prod
  region: sg
  data_class: RESTRICTED_EVIDENCE
  permission: READ_ONLY
request_at_utc: "2026-10-14T10:20:00Z"
granted_at_utc: "2026-10-14T10:23:00Z"
expires_at_utc: "2026-10-14T11:23:00Z"
approval_ref: "INCIDENT_ACCESS_APPROVAL_REFERENCE"
authentication: "SSO_MFA_AS_REQUIRED_BY_POLICY"
audit: "GRANT_AND_USAGE_LOG_ENABLED_WHERE_SUPPORTED"
owner_role: IAM_OWNER
status: ACTIVE_AT_GRANT_TIME
~~~

**One hour is an illustrative value in the exercise**, not an optimal standard for JIT. Real systems set durations and privileges per policy and task. This YAML records grant creation—it does not prove access was actually revoked at 11:23; check/audit afterwards.

### 13.4. Post-Mitigation: One Incident, Multiple Lifecycles

Suppose IC closes the incident at `2026-10-15T16:00:00Z`. Artifacts do not therefore share one expiration date:

| Record | Hypothetical policy from 9.2 | Governance |
| --- | --- | --- |
| Raw logs ingested Oct 14 10:00 UTC | 14 days from ingest | Cross-check when postmortem starts; do not arbitrarily alter TTL |
| Raw traces ingested Oct 14 10:10 UTC | 7 days from ingest | May expire before postmortem; request preserving needed subset via workflow |
| E12 export created Oct 14 11:40 UTC | 30 days from export creation | Restricted ACL, owner tracks expiry; not extended just because doc lives longer |
| Incident doc closed Oct 15 16:00 UTC | 180 days from closure | Holds summary, timeline, decisions, sanitized refs |
| Approved postmortem | Dedicated policy | Uses sanitized evidence and action items; no copied raw |
| Customer tickets | Separate service/customer record rules | Do not extend to match incident doc without basis |

**Common conflict:** postmortem is scheduled in 10 days while raw traces keep only 7 days. The solution is not extending global trace TTL to 180 days. SRE/Technical Lead should promptly identify specific needed traces, strip sensitive fields, request authorized approval for a scoped export with its own retention **before raw traces expire**, or document the gap if retention isn't justified.

### 13.5. A New Preservation Request Arrives

Suppose post-recovery a questionable privilege grant surfaces, so Security opens a case and requests a hold on **audit logs and related exports**—not the whole checkout system:

1. Security/Records Owner defines Hold ID, exact target objects, and purpose.
2. IAM/Storage Owner confirms whether storage supports preservation and auditing.
3. Access to held records is reviewed, potentially narrowed beyond incident-time access.
4. Normal expiration dates remain **recorded for reference**, while disposal pauses strictly within valid hold scope.
5. Holds are reviewed per policy; once released, records are re-evaluated for expiry/deletion.
6. The availability postmortem uses summaries excluding unapproved security-case details.

Thus, one Incident ID can span **two independent tracks**: availability recovery and security evidence preservation. Never let sensitive security-case records leak to the entire group merely because they share an Incident ID.

### 13.6. Post-Incident Handoff

A complete handoff reads:

> "Incident INC-20261014-082 closed Oct 15 16:00 UTC. Sanitized incident doc handed from Scribe Owner to Postmortem Owner; guest/partner grants queued for revocation, IAM Owner verifying audit. E03-RAW in tracing has short TTL; E03-SANITIZED and E12 export managed separately. Records Owner holds manifest of expirations and exceptions; Security Hold (if active) covers only case-specific audits/exports, not all logs. Action items for access review, link expiry, and evidence retention have owners and deadlines."

This ensures incoming teams **can locate evidence**, without assuming 30-minute emergency privileges should persist for months.

## 14. When Access or Retention Is Misconfigured

Record governance itself can spark an incident. Distinguish these failure modes:

| Situation | Impact | Response |
| --- | --- | --- |
| **Over-broad or mis-assigned access** | Data viewed or downloaded beyond need | Restrict access, determine exposure scope, audit, escalate Security/Privacy, assess copies |
| **Too-narrow access mid-incident** | Responders miss evidence, raising MTTR | Use approved standard/JIT/break-glass access, log grant, review and revoke |
| **Deleted or TTL expired before postmortem** | Evidence lost, weaker causal explanation | Log gap, inspect valid surviving copies, never restore illicitly, log improvement |
| **Kept too long without basis** | Cost, PII/secret risk, policy violation | Review inventory, narrow scope, process per retention schedule and exceptions |
| **Hold never released** | Records survive forever after purpose ends | Assign owner and review schedule, escalate to release authority |
| **Public link holding raw logs** | Exposes PII/tokens or topology | Revoke link if possible, assess credentials, notify Security, check downstream copies |

### 14.1. Scenario: Raw Evidence Link Opened Too Broadly

If a raw trace carrying session tokens was shared via a broad link:

1. Halt link spread and restrict permissions via approved controls.
2. Log **data category**, link/reference, and exposed window in a restricted record; never re-paste tokens into general channels.
3. Notify Security/Privacy and Incident Commander; identify users/bots/downloads potentially exposed.
4. If credentials remain live, owner evaluates revoke/rotate/session invalidation alongside availability impact.
5. Retain audits of share/read/export activity per investigation policy; never wipe all logs while preservation applies.
6. Produce a new sanitized copy for the war room; replace the old link in shared docs.
7. Check version history/attachments, search indexes, and possible copies; note anything unverified.
8. Fix guardrails (disable public links in restricted folders, review exports, TTLs, and access audits) and drill them.

`"Removing the link"` **does not prove nobody downloaded it**; `"rotating credentials"` does not resolve personal data exposure either. Assess both impacts separately alongside service recovery.

### 14.2. When Needed Evidence Was Prematurely Purged

A team discovers logs were purged early due to a misconfigured new policy. Do not silently grab random backups:

- Inspect deletion cause and scope via audit/lifecycle job logs.
- Identify permissible restoration sources and request proper approvals.
- If restored, preserve provenance, classification, and retention on the restored copy.
- Flag timeline/postmortem conclusions missing evidence.
- Review policy-change approvals, TTL alerts, and ownership prior to major incidents.

Never promise backup restoration before verifying backups exist, are usable, valid, and accessible.

## 15. Common Pitfalls

| Symptom | Consequence | Fix |
| --- | --- | --- |
| `"Everyone in the war room gets raw log read"` | Unnecessary PII/secret sprawl | Grant by need-to-know; share sanitized summaries |
| Sending `"anyone with link"` in a rush | Uncontrolled viewers/forwards | Group SSO/ACL, JIT, or controlled exports |
| Shared admin account for viewing evidence | Unauditable who accessed what | Individual identities, MFA, audits, managed break-glass |
| Guest leaves incident yet stays in folder | Continues reading future updates | Event-driven offboarding, membership/ACL reviews |
| Bot holds workspace-wide privileges | Bot copies sensitive data to other channels | Least-privilege service accounts, audits, functional scoping |
| Blocking view yet forgetting export/download | Data copied elsewhere | Check platform controls and policy; owners review exports |
| Assuming screenshots/CSVs inherit log ACLs | Broadly readable copies | Classify and ACL exports separately |
| Keeping raw logs in incident doc for months | PII/credentials outlive need | Restricted sources, sanitized evidence in docs |
| Same TTL for logs, incident docs, postmortems | Purges needed records early or over-retains sensitive data | Retention by record type and trigger |
| Undefined retention trigger | Wrong expiry from event vs. ingest vs. closure | Manifest states explicit trigger and UTC timestamp |
| Thinking link expiry deletes underlying data | Raw object persists | Separate entitlement, link expiry, retention, and disposal |
| Thinking UI delete wipes all copies | Backups/versions/indexes/exports remain | Track per-system lifecycles; log verification limits |
| Changing TTL for postmortem without owner | Breaks policy, raises risk | Request scoped export/hold approval |
| Hold outlives purpose without release | Infinite data hoarding | Hold ID, owner, review date, and release workflow |
| Archive omits custodian/restore instructions | Postmortem cannot reopen | Inventory tier/ACL/owner and retrieval steps |
| Skipping permission reviews at incident closure | Emergency grants linger | Event-driven revocation, audit verification |
| Recording `"deleted at"` with no proof | Unknown whether disposal actually completed | Log job, scope, versions, backup limits |
| Using raw audits to blame individuals | Biased postmortem, chilled reporting | Cross-check context/process and system conditions |

## 16. Hands-On Exercise: Designing Permissions and Retention for an Incident

### 16.1. Prompt

You are the Scribe during an `auth-service` outage on 2026-10-14. Incident `INC-EXERCISE-AUTH-12` begins at 09:05 UTC; IC declares provisional SEV-2. Sources below are all **hypothetical**:

~~~text
09:05 UTC | Metric /login 5xx increased; E01 dashboard holds no user IDs.
09:08 UTC | SRE opens raw log E02: contains IP, user_id, session cookie.
09:11 UTC | IC requests Payments SME (outside auth team) to assist.
09:14 UTC | Support asks which customers failed so they can reply to tickets.
09:17 UTC | Engineer shares raw E02 link in war room containing partner reps.
09:19 UTC | Security confirms link carries broader permissions than intended.
09:30 UTC | IC approves conditional rollback; SRE monitors recovery.
11:10 UTC | Synthetic /login and 5xx meet runbook criteria.
2026-10-15 15:00 UTC | IC closes incident.
~~~

Assume the exercise's **fictional** internal policy sets:

- Raw logs: 14 days from ingestion.
- Raw traces: 7 days from ingestion.
- Evidence exports: 30 days from creation.
- Sanitized incident documents: 180 days from closure.
- Valid security holds apply by specific record ID with owner/review, pausing disposal within scope.
- External guests receive approved sanitized summaries only; no default raw log access.
- Deletion capability inside backups is unconfirmed by the prompt.

### 16.2. Task A — Access Permissions

Create an access matrix for IC, Scribe, Auth On-call SRE, cross-team SME, Support, partner rep, Security/Privacy, and Records Owner. For each group record:

1. Which artifacts do they need to read/edit?
2. Which documents should provide sanitized copies only?
3. Who may request JIT and which role approves?
4. When must temporary/guest access be revoked?
5. Which other tools may hold copies (chat, links, CSVs, tickets, notifications)?

Do not assume the IC can override data access or records hold policies unilaterally.

### 16.3. Task B — Calculating Expiry and Spotting Conflicts

Suppose:

- Log E02 ingested at `2026-10-14T09:10:00Z`.
- A failing trace ingested at `2026-10-14T09:12:00Z`.
- An export created at `2026-10-14T10:00:00Z`.
- Incident closed `2026-10-15T15:00:00Z`.

Compute expiration dates per the fictional policy without mixing triggers. If the postmortem is planned for 2026-10-25 while traces expire earlier, propose a **properly authorized, scoped solution** rather than modifying TTL unilaterally.

### 16.4. Task C — Handling Mis-Shared Access

Link E02-RAW was sent into a channel containing external guests. List steps to curb exposure, retain audits, assess live session cookies, produce a sanitized copy, and hand off to Support. Why is deleting the message **insufficient**? If a hold applies to the exposure case, who manages scope and release?

### 16.5. Suggested Answer Key: Permissions

| Group | Appropriate permissions |
| --- | --- |
| IC | Coordinate/synthesize; decision authority within mandate; no default raw PII export |
| Scribe | Editor of incident doc and evidence manifest; restricted raw refs only |
| Auth On-call SRE | Scoped raw logs/traces with SSO/MFA and justification; dashboards/incident doc |
| Cross-team SME | Time-bound JIT read-only for genuinely needed log/trace subset; audit grant/revoke |
| Support | Impact summary, aggregate numbers, and authorized tickets; no raw session cookies |
| Partner | Approved summary, dedicated permissioned/expiring link; no full incident doc |
| Security/Privacy | Investigate exposure scope, audits, and credential/data handling per authority |
| Records Owner | Govern retention schedules, export inventory, exceptions, and disposal per policy |

### 16.6. Suggested Answer Key: Retention Calculations

| Record | Trigger | Expiry per **hypothetical** policy |
| --- | --- | --- |
| Raw log E02 | Ingest `2026-10-14T09:10:00Z` | **2026-10-28T09:10:00Z** |
| Raw trace | Ingest `2026-10-14T09:12:00Z` | **2026-10-21T09:12:00Z** |
| Evidence export | Create `2026-10-14T10:00:00Z` | **2026-11-13T10:00:00Z** |
| Incident document | Close `2026-10-15T15:00:00Z` | **2027-04-13T15:00:00Z** |

Timestamps follow day counts **explicitly stated in the prompt**—never treat them as statutory mandates or guaranteed deletion completion times. Notice the **Oct 25** postmortem sits after the **Oct 21** trace expiry: if specific traces are needed, Technical Lead must define purpose, strip unneeded sensitive fields, and obtain authorized approval for a scoped export/exception with its own retention **before raw traces expire**, or document the gap if unretained.

### 16.7. Suggested Answer Key: Handling Exposed Link

1. Restrict/disable the link per capability and authority; never re-post the raw URL in general channels.
2. Notify Security/Privacy, IC, and Auth Owner of the **data category** and discovery timestamp.
3. Determine actual audience, bots, downloads, previews/notifications, and potential copies.
4. Potentially live session cookies must be assessed by Auth/Security for revocation/invalidation and user-impact risk.
5. Keep share/access/permission-change logs per workflow; if a hold applies, the exact record falls under authorized Security/Records/Legal custody.
6. Build E02-SANITIZED retaining error type, UTC, route, region, sample count, and restricted source ref.
7. Provide Support an authorized summary/point of contact for tickets; omit cookies or full raw user lists.
8. Log the secondary incident and action items to improve default ACLs, public-link controls, bots, and training.
9. Revoke JIT/guest grants when tasks finish, verify audits; never confuse access revocation with recalling downloaded copies.

Never claim `"completely deleted"` while backups and downloads remain unverified.

### 16.8. Completion Criteria

A response meets requirements when it:

- Includes **artifact identity, classification, owner, and purpose-scoped access**.
- Separates raw/sanitized/public tiers and keeps session cookies out of war rooms and Support.
- Plans timely JIT/guest revocation, audits, and shift-handoff access.
- Computes **exact retention triggers**, avoiding giving every artifact the same expiry from closure.
- Distinguishes expiration from disposal completed, noting backups/exports.
- Handles holds with proper authority, exact targets, and review schedules—never infinite retention.
- Recognizes mis-sharing risks and responds properly, not just deleting a message.
- Preserves postmortem capability without breaking personal-data rules.
- Explicitly states **unknowns** rather than claiming unverified deletion or controls.

## 17. Sample Runbook and Incident Record Governance Checklist

### 17.1. "Incident Records Governance" Runbook Template

~~~markdown
## Incident record governance — <INCIDENT_ID>

### A. Inventory and classification
- Incident state / severity / owner:
- Canonical document and owner:
- Raw evidence: <E IDs, sources, sensitivity>
- Sanitized evidence / public updates:
- Chat/recording/ticket/export/backup references:
- Record inventory and permissioned location:

### B. Access during response
- Roles needing access: IC, Scribe, SRE, SME, Communications, ...
- Who gets R/E/A/export/delete per tier:
- SSO/MFA/group/ABAC policy refs:
- JIT grants: <subject, scope, owner, reason, expiration, audit>
- Break-glass if used: <approval, reason, review>
- External guests and bot/service accounts:
- Storage locations for raw vs. sanitized:
- Access procedure for incoming shift responders:

### C. Per-record retention
| Record ID | Class | Owner | Trigger | Expiry | Hold? | End action |
| --- | --- | --- | --- | --- | --- | --- |
| E01 | ... | ... | ... | ... | ... | ... |

- Data/Records/Security policy refs:
- Raw/exports/archive/backup stores and separate countdowns:
- Data nearing TTL before postmortem:
- Exceptions/hold requests needing approval:
- Review dates for active holds:

### D. Closure and handoff
- Final doc / decision log / postmortem owner:
- Membership, guest, JIT, links, bot permissions review:
- Scoped access granted to on-call/postmortem reviewers:
- Archive location, restore procedure, and custodian:
- Evidence gaps and expired-retention sources:

### E. Disposal and verification
- Records past expiry without hold:
- Lifecycle job results and audit refs:
- Copies (attachments, versions, indexes, backups) to assess:
- Verification level: COMPLETE / PARTIAL / NOT_VERIFIED
- Exceptions and handler:
- Follow-up action items and owners:
~~~

This template **does not itself grant access, place holds, or purge data**. It is a decision checklist filled with live policies and evidence. Never put secrets or personal data into a runbook to prove access.

### 17.2. Quick Checklist by Lifecycle Stage

**Upon opening incident**

- Incident ID, owner, canonical doc, and initial classification present?
- IC/Scribe/on-call groups pre-provisioned by role without shared accounts?
- Raw evidence links and folders have proper ACLs; public/`anyone-with-link` disabled?
- JIT/break-glass workflows tested if primary auth systems fail?
- Checked war room for guests, bots, or recordings/transcripts?

**During response**

- Every Evidence ID has source, owner, time range, classification, and required ACL?
- Sanitized copies used for broad groups while raw stays in restricted storage?
- Every temporary grant logs incident, reason, grant/expiry timestamps, and accountable owner?
- TTL-driven exports have documented purpose, approval, storage, and separate retention?
- Decision log has version history and restricted edit/approve rights?
- Partners receive contract-appropriate subsets only, never the entire incident workspace?

**At recovery and closure**

- Incoming shift / postmortem reviewers have access to needed evidence?
- Guest, bot, JIT, and public-link privileges reviewed and revoked once duties end?
- Retention inventory tracks separate triggers for logs, traces, exports, docs, tickets, and recordings?
- Sensitive records have valid holds/exceptions if needed, with named owners and review dates?
- Postmortem doc holds sanitized copies, source refs, and expired-data caveats?
- Archive/restore procedures documented without promising indefinite access?

**At retention expiry**

- Verified no active holds and proper owner approved disposal?
- Reached policy expiration only, or did lifecycle job actually complete with audit proof?
- Old versions, exports, attachments, search indexes, and backups handled per policy?
- If only partially verified, marked `PARTIALLY_VERIFIED` with follow-up owner?
- Action items logged to improve access/retention/runbooks from this incident?

**Remember:** controlling access and retention for incident records is part of **incident management capability**, not an isolated paperwork chore after the system turns green. Good records are **accessible enough for the right people when needed, intact enough to re-verify, restricted enough to prevent leaks, and retained only as long as justified**. Clarifying owners, classification, ACLs, retention triggers, holds, and per-artifact lifecycles helps Incident Command move faster, keeps handoffs intact, grounds blameless postmortems, and makes runbooks and drills steadily safer.
