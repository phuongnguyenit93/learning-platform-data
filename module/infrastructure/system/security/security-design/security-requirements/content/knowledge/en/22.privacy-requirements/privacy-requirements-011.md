# Third-party processor

## 1. Vendors Expand the Data Processing Boundary

In this lesson, "third-party processor" refers to an external provider processing data on an organization's behalf within a defined scope. Examples include services managing support tickets, storing records, or executing a business workflow on instruction.

Privacy requirements go beyond asking "is the vendor secure?" Organizations must govern which data is sent, for what purpose, who gets access, who processes onward, and what happens when the service ends.

An integration can work functionally while failing data-protection objectives:

- SDKs send extra identifiers and content beyond the approved purpose.
- Primary storage sits in the chosen region while logs, backups, or support access fall outside assessed scope.
- An employee's internal account is revoked while their vendor session persists.
- Deleting a profile in the app leaves data intact in vendor queues or backups.
- Agreements restrict purposes while product settings enable a data-reuse feature.

Security requirements engineering must connect privacy objectives to processing relationships, integration architectures, configurations, and operational evidence.

### Terminology Note

"Third party" in everyday technical parlance does not always align with statutory definitions. For instance, GDPR defines "third party" by excluding the controller, processor, and certain authorized persons. Thus, the lesson title itself does not determine legal roles. [GDPR, Article 4 on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679).

Authorized teams must determine obligations based on actual activities and applicable laws. Language, office location, or product names do not determine statutory applicability.

## 2. Assigning Roles by Activity, Not Commercial Labels

### 2.1. Controller, Processor, and Sub-Processor

In a common model:

- The controller determines the purposes and means of processing belonging to its decision role.
- The processor processes data on the controller's behalf within authorized instructions.
- A sub-processor is engaged by a processor to perform part of the processing chain.

One organization may hold different roles across different activities. Operational technical decisions do not automatically turn a processor into a controller; using data for its own independent purposes requires separate role evaluation. [ICO, Determining controller or processor](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/controllers-and-processors/controllers-and-processors/how-do-you-determine-whether-you-are-a-controller-or-processor/).

Never assume every data recipient is a processor. A service exercising independent control over its operations must be analyzed accordingly.

### 2.2. Ticketing Platform Example

Suppose an organization hires a service to manage customer support tickets.

| Activity | Question to Clarify | Design Consequence |
| --- | --- | --- |
| Storing tickets per org config | Who decides purpose and data needed? | Specify instructions, fields, retention, and ACLs |
| Renting infrastructure for processing steps | Who else processes along the chain? | Inventory sub-processors and task scopes |
| Vendor support staff opening tickets | When do they access, with what rights? | Govern support sessions and auditing |
| Using ticket content for vendor's own product | Is there an independent purpose beyond tasked work? | Re-evaluate role and permitted scope |
| Managing service billing details | Does this share the same purpose as ticket handling? | Separate flows and appropriate policies |

A contract line reading "processor" does not make every vendor behavior belong to that role. Match contract terms against actual runtime behavior.

### 2.3. Shared Responsibility Must Reach Individual Controls

Technical responsibility models clarify who manages identity, backups, logs, keys, or tenant settings. They do not replace privacy role allocation.

Conversely, clear legal roles still do not tell engineers who disables API keys, adjusts retention, or audits configs. Those tasks need concrete owners.

Never let a control fall through the cracks because both sides assumed the other handled it.

## 3. From Threat Model to Target Outcomes

### 3.1. Assets Follow the Data

In-scope assets include:

- Business content, personal data, and attachments.
- Identifiers, metadata, logs, telemetry, and diagnostics.
- Search indices, extracts, reports, and derived products.
- API keys, webhook secrets, admin accounts, and support sessions.
- Backups, recovery environments, and temporary staging data.
- Processing instructions, configurations, and decision evidence.

Replacing names with tokens does not automatically remove identifiability or linkability. Assess remaining fields and re-linking permissions rather than inspecting payload formatting alone.

### 3.2. Illustrative Risk Table

| Threat or Error | Impact | Outcome to Specify |
| --- | --- | --- |
| Sending full profiles instead of needed fields | Expands exposed data | Minimal schema and pre-egress filtering |
| Out-of-purpose data usage | Loss of control over usage | Clear instructions, matching configs, change governance |
| Tenant or integration account mix-up | Cross-organization data leak | Bind tenant, identity, and target on trusted side |
| Broad, standing support privileges | Reading or exporting beyond need | Task-scoped, time-bound access and session audits |
| Unassessed sub-processor changes | Processing chain escapes control | Inventory, notifications, and decisions per mechanism |
| Checking only primary storage location | Misses logs, backups, or support access | Location scope per activity and copy type |
| Reporting incidents only after full investigation | Organization responds too late | Clear initial notification triggers and deadlines |
| Closing account while data persists | Service ends while processing continues | Halt flows, revoke access, return or delete data |
| Certifications do not cover used service | Relying on mismatched evidence | Verify product, period, and remaining customer duties |

Each risk connects to a requirement, enforcement point, owner, and evidence. "Vendor is security-compliant" cannot serve as an acceptance criterion.

## 4. Documenting Activities and Data Flows

### 4.1. The Unit of Governance Is a Specific Activity

Integration records require at minimum:

- Service, environment, and account or tenant.
- Purpose, data categories, and affected subject groups.
- Data sources, dispatch points, and outputs.
- Roles of each party per activity.
- Storage, processing, backup, and support access locations.
- Sub-processors, optional features, and dependencies.
- Retention, rights-request support, and offboarding plans.
- Business, technical, security, and privacy owners.

Never rely on one blanket "Vendor A approved" stamp for all products, regions, and features of A.

### 4.2. Inventorying Paths Bypassing the Backend

Data may travel via browser SDKs, mobile apps, agents, support tools, or export jobs.

Controls placed solely on backend API servers miss SDKs calling out directly. Track who can enable integrations and alter environment configs.

~~~mermaid
flowchart LR
    A["App and data sources"] --> B["Verify purpose, tenant, and payload"]
    B --> C["Processor within approved scope"]
    C --> D["Stores, logs, and backups"]
    C --> E["Identified sub-processors"]
    F["Controlled support access"] --> C
    C --> G["Outcomes and lifecycle requests"]
    G --> H["Verify source, permissions, and status"]
~~~

Every flow binds to identities, data scope, and verification methods. Diagrams alone do not prove controls run properly.

## 5. Turning Processing Agreements into Enforceable Requirements

### 5.1. Contracts and Configurations Must Agree

Data processing agreements are commonly called DPAs. Not all DPAs share identical content or satisfy every regulatory source automatically.

As an example of one statutory source: when GDPR applies, Article 28 governs processing relationships, instructions, sub-processor conditions, and audit information. Verify contract terms against real operations rather than simply checking that a DPA PDF exists. [GDPR, Article 28 on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679).

In design, map as follows:

| Agreed Term | Technical or Operational Requirement | Evidence |
| --- | --- | --- |
| Process solely for support purpose | Scope payloads and features strictly | Schemas, configs, flow checks |
| Authorized personnel access only | Roles and controlled support sessions | ACLs, sessions, audits |
| Defined retention limits | Retention for content and related copies | Configs, outcomes, exceptions |
| Support correction or deletion | Authenticated, trackable APIs or workflows | Request IDs and per-target confirmations |
| Incident notification | Triggers, contacts, deadlines, channels | Drills and notification history |
| Sub-processor governance | Inventory and change management | Lists, notices, decisions |
| Return or delete at termination | Exports, verification, halted flows, copy disposal | Scoped completion results |

"No out-of-purpose use" must be checked against optional analytics, cross-product linking, model training, and manual support handling.

Where technical enforcement on the organization's side is infeasible, document vendor-side controls and obtainable evidence. Never present contractual promises as verified technical barriers.

### 5.2. Instructions Need Authorized Principals and Versioning

Know who is allowed to add sent fields, enable features, alter retention, or trigger exports.

Staff must not freely paste full customer profiles into vendor tickets outside approved scope. Dashboard and API configuration changes also need authorization and audits.

Tie changes to authorized decisions, effective times, and scope. Never reuse stale configurations without verifying ongoing suitability.

### 5.3. Conflicts Require Explicit Resolution Paths

If a vendor product lacks per-record deletion, never write "will support" and mark the requirement satisfied.

Determine viable options, limitations, impacts, and authorized decision-makers. Minimizing sent data, restricting features, or changing architecture may be required.

Never use blanket contractual exceptions to wish away a technical limitation directly undermining privacy goals.

## 6. Evaluating Assurance Strictly Within Usage Scope

### 6.1. Certifications Do Not Substitute for Scope Checks

An audit report may cover only one legal entity, product, region, timeframe, or control group.

Verify:

- Are the exact services and features in use covered?
- Through what date does evidence apply?
- Are there relevant findings or carve-outs?
- Which controls remain customer-configured?
- How are support operations and sub-processors covered?
- How are changes after the audit period detected?

Certification badges on marketing pages prove nothing about a specific integration.

### 6.2. Combining Three Evidence Layers

1. **Commitments and descriptions:** agreements, instructions, and service scope.
2. **Vendor or assessor assurance:** scoped reports, results, and documented exceptions.
3. **Verification of customer-controlled parts:** payloads, ACLs, tenant settings, callbacks, lifecycle workflows.

Testing client-side API calls does not prove internal vendor backups vanished. Vendor reports also do not prove the organization configured its own permissions properly.

Indicate which criteria were tested directly, which rely on external assurance, and which remain unverified.

### 6.3. Bounded Assessment Activities

Verification stays within authorized scope and never accesses other tenants' data.

If a control cannot be directly observed, seek alternative evidence or document the limit. Never treat untestability as passing.

Assurance evidence can reveal sensitive system internals. Restrict readership and retention accordingly to avoid turning assessments into leak channels.

## 7. Data Minimization at the Integration Boundary

### 7.1. Transmit Strictly Under Approved Schemas

A ticket may need only a reference ID, issue text, and minimal contact info.

Never serialize whole customer objects simply because an ORM or JSON library makes it easy. Use allowlisted payloads; new internal columns must never auto-propagate outward.

Requirements may cover:

- Stripping credentials, secrets, and non-purpose fields.
- Capping file sizes, types, and transmitted content.
- Filtering or masking data prior to crossing boundaries.
- Isolating data and credentials across environments.
- Auditing telemetry and SDK-generated payloads.

Filtering after transmission or logging fails the objective of keeping data inside boundaries.

### 7.2. Free Text and Attachments

Users enter unexpected details into descriptions and files. Protecting columns tagged `sensitive` is insufficient.

Define input guidance, handling of disallowed content, and mis-submission remediation. Automated detectors miss edge cases; never promise 100% detection without proof.

Issuing read URLs into internal storage also opens an external path. URL expiration stops future downloads only—it does not delete copies the vendor already fetched.

### 7.3. Binding Exact Destination and Tenant

Destinations, accounts, and tenants must resolve from authoritative configurations or verified mechanisms.

Account for redirects, misconfigured webhooks, and retries. A request starting toward the right host can leak data if redirected elsewhere.

Egress controls cover only traffic passing through them. Browser SDKs, manual exports, and admin portals require separate review.

### 7.4. Encryption Does Not Replace Purpose Limits

Verify recipient identity in transit; never disable certificate validation to debug connectivity.

Evaluate encryption at rest too. Yet when a processor needs plaintext to perform its work, storage encryption does not block out-of-purpose use.

Customer-managed keys do not prove the vendor cannot read data while the service runs. Analyze actual capabilities, admin planes, and operational access.

"Encrypted" never replaces rules on purpose, permissions, retention, and evidence.

## 8. Identity, Isolation, and Support Access

### 8.1. Separating Permissions by Operation

Distinguish create, read, search, export, delete, and admin rights where supported.

A ticket-creation workload must not inherit tenant-wide export rights. Manage API keys per environment, scope, and lifecycle; never embed broad-privilege secrets in public apps.

If the vendor product lacks needed granularity, document the gap and compensating controls. Never call permissions least-privilege if the credential reads everything.

### 8.2. Staff Access and Support Sessions

Requirements must clarify:

- Traceable individual or workload identities.
- Task-aligned roles and data scope.
- Risk-appropriate authentication strength.
- Preconditions and time limits for support sessions.
- Audits of reads, exports, and config changes.
- Revocation of active permissions, sessions, and credentials.

Revoking an internal account does not prove vendor-side sessions stopped. Verify federated links and remaining local vendor accounts.

### 8.3. Verifying Callbacks Independently

Webhooks are ingress paths capable of mutating system state.

Verify origin, prevent replays per design, check tenants, and bind events to objects. A valid signature alone does not prove the event targets an authorized record or permitted state change.

Retries and out-of-order events must never overwrite newer state with stale data. Keep raw sensitive payloads out of general logs.

## 9. Sub-Processors, Locations, and Processing Changes

### 9.1. Tracking the Execution Chain

A processor may use sub-processors for hosting, storage, or support.

Inventories must capture who processes which data, for which step, where, and under which legal mechanism. Commercial brand names often obscure underlying legal entities and services.

Change workflows need:

- Notification channels and list versioning.
- Impact reviewers covering data, purpose, and access.
- Applicable approval or objection mechanisms.
- Actions when preconditions fail.
- Effective cutoffs and affected flow statuses.

Never assume every change uses one approval pattern. Follow the agreed mechanism and authoritative decision sources.

### 9.2. Locations Span Multiple Layers

| Layer | Question to Answer |
| --- | --- |
| Primary store | Where is business content stored? |
| Replicas and backups | Does replication cross into other regions? |
| Logs and telemetry | Do they carry related data and where do they go? |
| Content processing | Where do compute steps actually run? |
| Support | Who opens data from where? |
| Keys and control planes | Which actions influence accessibility? |
| Recovery | How do failovers or restores shift boundaries? |

Picking a region for primary storage leaves most of this table unanswered. Endpoint locations visible from the organization also fail to prove backend processing paths.

Location or transfer rules must bind to concrete activities and applicable legal reviews. Never draw legal conclusions solely from technical labels like "region" or "global support."

### 9.3. New Features Can Introduce New Processing

Enabling content analytics, AI search, or model features can create derived data and add processors.

Re-evaluation triggers should cover feature toggles, purposes, data types, regions, sub-processors, support access, and material terms.

Pending decisions, define what continues sending. Never let new features silently inherit old configuration approvals.

## 10. Correction, Deletion, and Data-Subject Requests

### 10.1. Workflows Must Reach Full Committed Scope

Understand how the vendor supports search, export, correction, restriction, or deletion.

Workflows must define:

- Authorized actors and command channels.
- Tenant, subject, and dataset scope.
- Statuses, tracking IDs, and timelines.
- Stores, indices, files, and sub-processors involved.
- Errors, exceptions, and unverified portions.
- Evidence enabling accurate responses to subjects.

Knowing a ticket ID grants neither export nor deletion rights. Check requester and operation permissions.

### 10.2. Identity Mapping Must Be Accurate

Internal IDs often differ from vendor IDs.

Maintain protected mappings rather than relying solely on mutable or recycled attributes. A shared email does not authorize deleting every profile holding that email.

Test multi-tenant, multi-account, and changed-identity fixtures. Wrong-subject bugs expose data on export or destroy data on deletion.

### 10.3. Retention Covers Secondary Copies

Look beyond live ticket deadlines: inspect attachments, drafts, content logs, search indices, exports, diagnostics, and queues.

Backups lacking selective deletion need approved residual limits, access controls, and pre-restore state reapplication.

Disabling API keys does not erase sent data. Deleting via vendor UI does not automatically prove sub-processors cleared downstream copies.

Corrections must also account for late events and stale imports. Consumers must never make superseded values current again.

### 10.4. Exceptions Must Not Hide Under Success Statuses

Where data persists under an established basis, record which portion, permitted purpose, owner, and end condition.

Never use a generic "compliance" tag to keep everything indefinitely.

Separate cleared live stores, bounded backups, and unverified areas. Vendor confirmations must explicitly declare covered scope.

## 11. Incidents, Outages, and Coordination

### 11.1. Clear Notification Triggers

Both parties must agree on reportable events, initial info levels, and when clocks start.

"Once investigation finishes" often notifies too late. Define "becoming aware of an incident potentially impacting in-scope data" and log supporting evidence.

Initial alerts, updates, and final investigation reports are distinct deliverables.

Bilateral contract commitments never override statutory deadlines. Authorized teams must track all applicable clocks and coordination steps.

### 11.2. Actionable Notification Content

Initial notifications may include incident ID, service, potentially affected scope, awareness timestamp, data categories, confidence level, containment measures, and contacts.

Do not wait for exact counts if the trigger threshold is met. Never present estimates as confirmed facts.

Evidence and sensitive samples need secure channels and ACLs. Never blast affected profiles across broad email threads.

### 11.3. Ability to Halt Flows and Revoke Access

Organizations need ways to stop new dispatches, revoke credentials, or disable features.

Halting egress at source does not stop vendor processing of already received data. Track actions at processors and sub-processors separately.

Do not immediately purge all logs mid-investigation if doing so destroys needed evidence. Follow authorized response plans balancing preservation and retention.

### 11.4. Outages Must Not Open Unassessed Paths

During vendor outages, reject, pause, or buffer within protected bounded storage.

Never fail over to an unassessed vendor merely because the primary endpoint went down. Fallbacks require defined roles, data, locations, and lifecycles too.

Buffers need capacity caps, retry bounds, ACLs, TTLs, and alerts. They must never become unbounded sensitive data dumps.

## 12. Designing Service Offboarding Upfront

### 12.1. Separating Objectives

Offboarding plans must separate:

1. Halting creation of new data at the processor.
2. Retrieving data needed per authorized purpose.
3. Verifying completeness, format, and usability.
4. Revoking accounts, credentials, webhooks, and support access.
5. Disposing of remaining data at processors and sub-processors.
6. Reconciling copies, exceptions, and evidence.

Sequence matters. Revoking all access before retrieving needed data can lock out migration.

### 12.2. Exports Must Be Verified

Know which files, relations, metadata, and history exports include, plus quotas or preparation lead times.

A download button alone does not prove an organization can exit within required timelines.

Retrieved exports are sensitive copies needing storage, ACLs, integrity checks, and retention. Never keep exports forever merely as proof of contract closure.

### 12.3. Reporting Outcomes Piece by Piece

Track halted flows, revoked credentials, verified returns, cleared live stores, and remaining policy-governed backups.

Never report "zero data remains" solely upon closing the account. If sub-processors or exceptions remain unconfirmed, state those bounds clearly.

Offboarding drills with synthetic data uncover gaps while designs are still changeable.

## 13. Illustrative Requirements and Acceptance Criteria

### 13.1. Scope and Assumptions

Suppose an organization integrates a ticket-management service. Direct scope covers server adapters, vendor tenant accounts, webhooks, staff permissions, and selected configurations.

Optional SDKs are barred from sending real data. Attachments transmit solely for support purposes. Other categories require assessment prior to expansion.

Milestones below are lesson assumptions, not universal legal deadlines:

- Access revocation takes effect within 15 minutes of durably recording a valid command.
- In-scope live stores delete within 24 hours of processor acknowledgment of a valid command.
- Backups carry a max age of 14 days, including time until copies become unrecoverable.
- Initial incident notice arrives within 4 hours of mutually defined awareness.

Track elapsed time from subject request receipt separately. Processor acknowledgment does not replace end-to-end fulfillment clocks.

### 13.2. Requirements Matrix

| ID | Requirement | Acceptance Criteria |
| --- | --- | --- |
| PP-01 | Every activity has defined purpose, roles, data, owner, and config prior to real data | No inventory flow lacks details; out-of-scope features cannot auto-enable |
| PP-02 | Adapters send only permitted fields and enforce content rules prior to egress | Forbidden structured fields never leave; new columns never auto-emit; attachment paths/errors obey rules |
| PP-03 | Destination, tenant, and object bind via authoritative configs and trusted context | Tampering with URL, tenant, or object ID causes zero out-of-privilege sends or edits |
| PP-04 | Ticket-creation workloads lack tenant-wide read or export rights | Out-of-scope operations denied; test credentials fail against live envs |
| PP-05 | Access revocation blocks sessions and credentials within 15 minutes of cutoff | Active sessions, local accounts, and API routes fail past limit |
| PP-06 | Feature, location, or sub-processor changes pass applicable change governance | Notices, assessments, decisions, and effective dates exist; old scope never auto-covers changes |
| PP-07 | Valid deletion commands execute on live stores within 24 hours; backups obey separate bounds | Confirmations cover text, attachments, and related stores; unexpired backups never masked as "deleted everywhere" |
| PP-08 | Data requests bind exact tenant, subject, and processor IDs | Duplicate emails, stale IDs, and other tenants never cross-export or mis-delete; pending items tracked |
| PP-09 | Trigger-meeting incidents receive initial notice within 4 hours of awareness | Drills verify channels, contacts, and clocks; never wait for final investigation report |
| PP-10 | Service faults never fail over to out-of-scope targets or forbidden plaintext dumps | Timeout, retry, full-buffer, and filter-fault tests never downgrade protections |
| PP-11 | Offboarding verifies exports, halts flows, revokes access, and handles residual data | Test data returns matching manifest; every item tracks status, owner, evidence beyond account-closed flags |
| PP-12 | Evidence concludes strictly within observed/confirmed scope without keeping unneeded raw copies | Separates accepted, executed, excepted, and unverified; general logs omit credentials and full profiles |

PP-02 does not claim filters catch every sensitive string in free text. Pair schema checks with content-handling procedures and documented residual limits.

PP-05 must match actual service capabilities. Disabling an IdP user while leaving a local API key active fails the requirement.

### 13.3. Traceable Specification Example

~~~yaml
requirement_id: PP-07
risk_id: TH-PROCESSOR-06
risk: Data retained or republished after valid deletion order processed
data_scope:
  - Ticket contents within requested tenant
  - Attachments and policy-covered live copies
trigger: Processor confirms receipt of valid command over authenticated channel
maximum_live_deletion_delay_hours: 24
required_behavior:
  - Process exact target and scope
  - Track outcomes per component
  - Retries never hit wrong objects or newer data generations
  - Never report complete while errors or unverified stores remain
backup_policy:
  maximum_snapshot_age_days: 14
  restore_condition: Reapply lifecycle states before opening data
failure_behavior:
  - Record partial processing status
  - Alert and escalate to owner per workflow
  - Never convert errors into indefinite retention exceptions
verification:
  - Wrong-tenant command affects zero records
  - Valid command handles synthetic in-scope data
  - Confirmations cover inventoried live stores
  - Backup evidence specifies clear cutoffs and limits
evidence:
  - Command ID and intake timestamp
  - Confirmations per store category
  - Exceptions and unverified scope
owner: Data team, integration team, and processor contact
~~~

This is an illustrative spec, not a deployment config. Real dossiers replace conceptual bounds with concrete inventories, mechanisms, and evidence sources.

### 13.4. Do Not Mix Clocks

For deletion commands, separate:

~~~text
T_user_received: organization receives request
T_authorized: request verified and authorized for execution
T_processor_accepted: processor confirms receipt of valid command
T_live_done: completed across live stores

In example:
T_live_done - T_processor_accepted <= 24 hours
~~~

If a command sat queued three days prior to dispatch, measuring 24 hours at the processor alone hides total user wait time.

Backup age counts from snapshot creation, not internal record age. New backups must stop capturing records marked for removal at source unless an explicit permitted basis exists.

Never compute a system-wide deletion bound by naively adding hours and days without knowing last snapshot timing, all backup sources, and real purge semantics.

## 14. Designing Verification and Gathering Evidence

### 14.1. Testing Payloads and Egress Paths

Use synthetic data, test tenants, and appropriately scoped credentials.

Inspect serialized payloads actually leaving adapters rather than in-memory objects beforehand. Include new fields, free text, attachments, errors, retries, and telemetry.

Test forbidden structured fields and disallowed file types. Confirm data never crosses boundaries rather than merely hiding in UIs.

If direct SDK calls exist, observe those paths independently. Backend tests never cover browser traffic bypassing the backend.

### 14.2. Testing Identity and Isolation

Test ticket-creation workloads attempting read, export, and admin actions. Check local accounts, active sessions, and credentials outside primary SSO.

For multi-tenancy, test mis-mapped references using synthetic data within authorized test scope. Never touch real customer data to prove isolation.

Webhooks need invalid signatures, replays, valid-source wrong-tenant, unauthorized objects, and out-of-order events. Each case isolates a distinct invariant.

### 14.3. Testing Data Requests and Retention

Seed synthetic linked records: tickets, files, and related objects. Run valid requests and reconcile every in-scope location.

Permission denials do not prove records were deleted. Distinguish causes and evidence for every outcome.

For unobservable vendor backups or internals, rely on assurance agreed in assessments. State observation limits rather than extrapolating from API codes.

Verify restores or restore-procedure evidence prevents disposed data from returning active. Never equate generic assurances with coverage across all copy types.

### 14.4. Incident and Offboarding Drills

Incident drills test triggers, clocks, channels, after-hours contacts, and updates under incomplete facts.

Offboarding drills check export manifests, file/relation completeness, halted sends, credential revocation, and residual disposal confirmations.

No real user data or live external alerts are required for drills. The goal is proving workflows and coordination readiness.

### 14.5. Reconciling Dossiers Against Live Configurations

Pick contract terms carrying technical impact and inspect active settings: optional features, retention, support access, regions, callbacks, and exports.

When evidence is stale or mismatched to the product, reflect insufficient assurance. Never tick "certified" and mark all requirements passed.

Assessment is not a one-time pre-launch gate. Repeat upon material changes or on risk-aligned schedules.

## 15. Operations, Reporting, and Common Mistakes

### 15.1. Observe Outcomes Instead of API Call Counts Alone

Useful metrics include:

- Flows or features lacking complete processing records.
- Blocked payloads and newly emerging fields.
- Broad permissions, ownerless accounts, and overdue credentials.
- Revocation propagation latency per access path.
- Overdue data requests, partial failures, and max pending age.
- Unassessed sub-processor, location, or terms changes.
- Late incident alerts and unreachable contacts.
- Incomplete offboarding items.
- Unverified controls or expired assurance periods.

For hard upper bounds, averages or p95 fail to prove every case passed. Track breaches and unobservable segments.

Never substitute successful API calls for accurately processed objects. Nor treat vendor silence as proof zero changes or incidents occurred.

### 15.2. Residual Risks Need Explicit Decisions

Some controls depend on vendor commitments and systems. Record unverified items, impact, compensating controls, and authorized decision-makers.

If residual risk violates goals, minimize data further, drop features, swap models, or pick alternatives. Never mark a limitation passed merely because the integration is built.

### 15.3. Requirement Statements Needing Revision

| Inadequate Statement | Issue | Clarification Needed |
| --- | --- | --- |
| Vendor must be secure | No objects or verification criteria | Name data, controls, owners, and evidence |
| Signed DPA so send anything | Ignores purpose and configs | Bind activities, schemas, and features to scope |
| Every vendor is a processor | Role confusion | Analyze per actual activity |
| Picked region so data stays put | Misses compute, logs, support, backups | Inventory every layer and location proof |
| Encrypted so vendor cannot read | Service may need plaintext | Analyze actual access timing and privileges |
| Has certification so integration passes | Scope may mismatch | Verify product, period, and configurations |
| Revoked SSO ends all access | Sessions or API keys may linger | Check all credential and account paths |
| API success equals deleted | May only mean accepted | Track execution across stores and exceptions |
| Closing account ends processing | Residual data and access may persist | Plan return, deletion, revocation, reconciliation |
| Service failed so fail over elsewhere | Opens unassessed chain | Pre-scoped fallback options |
| Wait until investigation finishes to alert | Loses response window | Separate initial alert and final report |
| Processor is liable so no tracking needed | Loses proof of control | Assign owners and monitor end-to-end effectiveness |

A verifiable processor specification links roles, purposes, data flows, processing chains, access controls, and lifecycles. With clear links, organizations can judge how well outsourcing meets requirements and which assumptions still depend on external assurance.
