# Pre-Release Checklist

## 1. Why Do We Need a Pre-Release Privacy Checklist?

A new feature is about to ship. Product finished the UI, engineering passed functional tests, and security reviewed vulnerabilities. However, the new release begins sending usage events to an analytics vendor, storing extra search history, and letting support staff view certain customer profile fields.

Testing solely whether the app works leaves critical questions unanswered: is the new data genuinely necessary, were purposes defined and disclosed, were recipients approved, were permissions over-expanded, do clear retention limits exist, and can users exercise their choices and rights?

A **pre-release privacy checklist** is a structured review tool for determining whether a product, feature, architectural change, or personal data processing activity is ready for production. It turns privacy principles into concrete questions, required evidence, accountable owners, and release-gating criteria.

In the `SECURITY_DATA_PROTECTION_PRIVACY` module, this checklist spans the entire personal data lifecycle: purpose specification, collection minimization, transparent notice, Privacy by Design, sharing management, retention, data deletion, subject rights, and privacy impact assessments.

**Marking an item complete requires appropriate evidence.** Having a policy document, ticking a ticket checkbox, or saying "checked" does not prove the system behaves properly in the release environment.

### Learning Objectives

After this lesson, learners will be able to:
1. Identify the scope of changes and impacted data processing activities before release.
2. Review purposes, processing bases, data categories, subject groups, recipients, and retention periods.
3. Verify transparency design, choices, access permissions, and subject rights mechanisms.
4. Verify technical controls, permission tests, retention, deletion, logging, vendors, and incident readiness.
5. Classify open findings, release-blocking conditions, exceptions, and residual risks.
6. Formulate go/no-go decisions with approvers, evidence, and post-release monitoring plans.

## 2. Scope of Application and Timing

The checklist applies to:
- Launching new products or features that process personal data.
- Adding data fields, analytics events, SDKs, cookies, or trackers.
- Changing purposes, processing bases, notices, or user choices.
- Exposing new APIs, GraphQL fields, webhooks, exports, or access permissions.
- Adding vendors, subprocessors, storage regions, or AI integrations.
- Modifying retention periods, backups, deletion, or rights workflows.
- Changing authorization models, tenancy, search, logging, or data architectures.
- Releasing models, profiling, scoring, or automated decision-making.
- Migrating data, merging systems, or sunsetting services.

Not every minor UI tweak requires running the entire checklist like a major project. However, change management must include a screening step to determine whether a change affects data, purposes, subjects, recipients, rights, or risk. A tiny code change can create major impact if it exposes an extra response field or turns on a new SDK.

| Timing | Objective | Output |
|---|---|---|
| Before locking design | Catch changes and prevent issues early | Screening, data flows, review decisions |
| Before production release | Prove controls and conditions are ready | Checklist, evidence, test results, sign-off |
| Post-release | Verify real behavior and manage changes | Monitoring, issues, trigger-based reviews |

The checklist does not replace a PIA/DPIA, legal review, security assessment, functional testing, or change management. It ties outputs from those activities into the release decision.

## 3. Usage and Check Statuses

For each question, record status, evidence, owner, and notes/conditions.

| Status | Meaning | Handling |
|---|---|---|
| PASS | Met with evidence matching scope | Proceed to remaining gates |
| FAIL | Unmet or tests show control fails | Remediate and re-test |
| BLOCKED | Cannot assess due to missing data, access, evidence, or confirmer | Never auto-mark PASS; assign resolver |
| N/A | Inapplicable to exact scope | Record basis and approver |
| CONDITIONAL | Met only once condition completes or guardrail is enforced | Record condition, owner, deadline, and verification method |
| NOT STARTED | Not yet executed | Schedule task and assess release-schedule impact |

Separate implementation states:
- **Planned:** only a plan or ticket exists.
- **Implemented:** built/deployed.
- **Verified:** tested against the target configuration/environment.
- **Monitored:** operational monitoring active.

Code containing a config not yet enabled in production is not a verified control. An open ticket is not evidence a bug was fixed.

### Sample Checklist Row

| Check ID | Question | Status | Evidence | Owner | Notes |
|---|---|---|---|---|---|
| PRIV-01 | Are purposes and data scope approved? | PASS | Processing record v3, decision PR-18 | Product owner | Release scope |
| PRIV-02 | Do new events send only approved fields? | BLOCKED | Missing network capture | Analytics owner | Tracking not yet enabled |
| PRIV-03 | Does TTL run properly in test env? | FAIL | Expiry test still reads record | Data platform | Blocks affected flow |

Rows are illustrative examples only, not real system audit results.

## 4. Step 0 — Define Changes and Release Scope

Before detailed review, know exactly what is entering production.

### Scope Checklist

- [ ] Release name, version/build, target date, and target environment recorded.
- [ ] Functional and technical changes described.
- [ ] Affected services, APIs, databases, SDKs, queues, storage, and vendors identified.
- [ ] Subject groups listed: customers, employees, app users, representatives, or third parties.
- [ ] New, modified, or retired processing activities identified.
- [ ] Before-and-after data flows compared.
- [ ] Service delivery, storage, and support-access countries/regions identified where relevant.
- [ ] Out-of-scope items and rationale explicitly noted.
- [ ] Accountable owner assigned to answer open questions.
- [ ] Checked whether changes affect existing PIA/DPIA, contracts, notices, or subject rights.

### Example: Swapping an Analytics SDK

Prior to release, the app sent events only to internal systems. The new version adds a third-party SDK sending stable device IDs, screen names, and event timestamps.

Scope must cover SDK code and client config, app-emitted events, SDK auto-collected metadata, gateways/backends if server-side forwarding exists, vendors/subprocessors/locations/logs, purpose-based choice mechanisms where applicable, and access/deletion request flows.

Inspecting only the SDK config file without capturing live requests misses auto-collected metadata or alternate transmission paths.

### Required Evidence

Release notes, change tickets, architecture/data flows, service/API/schema lists, vendor lists, processing activity records, subject group lists, and screening decisions. Documents must match the exact version slated for release.

## 5. Step 1 — Purposes, Processing Bases, and Usage Limits

Every processing activity needs a concrete purpose. "Improve experience" or "for analytics" can be too vague unless explaining what data is used and what outcome is sought.

### Purpose Checklist

- [ ] Every processing activity has a clear, specific purpose confirmed by an owner.
- [ ] New purposes distinguished from existing purposes.
- [ ] Data categories and subject groups defined per purpose.
- [ ] Roles of organization, vendors, and recipients determined per activity.
- [ ] Processing bases determined under applicable law and actual context.
- [ ] Where relying on consent, mechanism is valid, informed, demonstrable, and withdrawable per obligations.
- [ ] Distinct purposes are not bundled under a single choice.
- [ ] Secondary purposes, profiling, AI training, or advertising assessed separately where present.
- [ ] Necessity and less intrusive alternatives considered.
- [ ] Purpose limits enforced in policies, APIs, events, vendors, and access permissions.
- [ ] Detection mechanisms exist if code or recipients use data beyond approved purposes.

### Questions to Answer

1. What outcome does this feature need data to achieve?
2. If this field is removed, can the feature still meet its goal?
3. Will data be reused for new purposes after collection?
4. Do any systems or recipients use data for independent purposes?
5. Do user choices actually stop the corresponding processing flow?
6. Are there retention exceptions or legal obligations to consider?

### Evidence

Processing activity records (ROPA) or equivalents, purpose registries, legal/privacy reviews, data owner decisions, feature specs, policy configs, and tests proving purpose enforcement.

**Gate:** Do not release a processing activity if its purpose or mandatory basis is undefined, or if the design executes unapproved purposes.

## 6. Step 2 — Data, Sources, and Minimization

Checklists must examine actual data, not merely field names in design docs.

### Data Inventory Checklist

- [ ] List exists of collected, generated, inferred, externally received, and outbound fields.
- [ ] Data classified as personal, sensitive, identifying, pseudonymous, or aggregate.
- [ ] Data sources and collection methods identified.
- [ ] Free text, URLs, headers, metadata, attachments, images, crash reports, and logs inspected.
- [ ] Unnecessary fields identified and removed from schemas/payloads.
- [ ] Aggregation, precision reduction, tokenization, or pseudonymization evaluated.
- [ ] Linkage/re-identification potential assessed when combined with other sources.
- [ ] Test data avoids real personal copies lacking basis and proper controls.
- [ ] Datasets/events/schemas have versions and owners.
- [ ] Sensitive data does not automatically flow into analytics, logs, support, or AI services.
- [ ] Field modifications reviewed prior to release.

### Example: Customer Profile API

A screen only needs name and order status. The backend currently returns the entire profile including address, phone number, payment history, and internal notes.

Controls require a dedicated DTO, field allowlists, object/field permission checks, live response tests, and log/cache/export reviews. Hiding fields in the frontend is not data minimization if data remains in network responses.

### Channel-Specific Minimization Checklist

| Channel | Items to Verify |
|---|---|
| Web/mobile | Collect only when needed; never run SDKs/permissions outside conditions |
| API responses | No excess fields; inspect nested objects |
| Databases | Avoid redundant copies without purpose |
| Events/analytics | Narrow schemas; omit unneeded identifiers or content |
| Logging/tracing | Source redaction; never log tokens/sensitive request bodies |
| Exports/reports | Fields and scope bound to requester; expiring links |
| AI prompts/RAG | Send only needed context; govern logs, outputs, and recipients |
| Vendors | Share strictly approved data per contracts and purposes |

### Evidence

Data inventories, schema diffs, data flows, sanitized sample payloads, response/event tests, scoped PII scan results, and data owner approvals.

**Gate:** Halt release flows if sensitive fields or other people's data leak out of scope, or if sources/permissions for needed data are unclear.

## 7. Step 3 — Transparency, Notices, and Choices

A feature might have a processing basis yet fail transparency requirements. Notices must mirror actual operations, and choices must be enforced wherever data is processed.

### Notice Checklist

- [ ] Privacy notice accurately describes data categories and purposes.
- [ ] Recipient/vendor categories and sharing activities updated as needed.
- [ ] Retention periods or criteria appropriately disclosed.
- [ ] Contact channels and rights-exercise instructions up to date.
- [ ] Notices match context, language, and collection timing.
- [ ] Avoid vague or misleading phrasing regarding data, tracking, or AI.
- [ ] Notices have versions, effective dates, and reviewers.
- [ ] Material changes communicated at times and via methods matching obligations.

### Choice/Consent Checklist (Where Applicable)

- [ ] Each purpose needing choice has a separate, clear option.
- [ ] No pre-selection or improper pressure.
- [ ] Declining unnecessary purposes does not break core functionality where improper.
- [ ] Choices can be changed or withdrawn through accessible channels.
- [ ] Choice states recorded with version, purpose, and timestamp where needed.
- [ ] Backend, SDKs, jobs, and vendors enforce choices.
- [ ] Server-side verified not to keep sending after choices change.
- [ ] Workflow exists to handle previously collected data per applicable bases and duties.

Not every processing activity relies on consent. Never use an "Agree to all" button to replace determining appropriate bases.

### Evidence

Privacy notice versions, sanitized screenshots, copy reviews, preference schemas, before/after choice-change tests, and protected network traces.

**Gate:** Never ship collection or tracking flows needing notice/choice without them, or when choices fail to enforce on live systems.

## 8. Step 4 — Access Rights and Data Protection

Successful login does not entitle users to view every record or field.

### Authorization Checklist

- [ ] Approved subject–action–resource–context matrix exists.
- [ ] Access controls run on trusted server/service/data layers.
- [ ] Ownership, tenancy, and business relationships checked before returning data.
- [ ] Field-level controls exist for sensitive data.
- [ ] Admin, support, export, and unmasking privileges segregated.
- [ ] Service accounts carry least-privilege duty scopes.
- [ ] Tokens, secrets, and encryption keys managed securely.
- [ ] Expired/revoked permissions lose effect within approved bounds.
- [ ] Caches, search, storage, GraphQL, queues, exports, and mobile offline stores open no bypasses.
- [ ] Employee and vendor access reviewed appropriately.
- [ ] Audit logs record needed metadata without creating new data leaks.
- [ ] Read, edit, delete, search, and export permissions tested.

### Technical Safeguards Checklist

- [ ] Encryption in transit and at rest proportionate to risk.
- [ ] Keys managed, permissioned, and rotated per policy.
- [ ] Test/staging environments do not widen production data access.
- [ ] Logs/traces exclude tokens, passwords, or unnecessary PII.
- [ ] Storage buckets are not unintentionally public.
- [ ] Unnecessary personal data excluded from URLs/headers.
- [ ] Integration points enforce auth, authorization, and rate controls.
- [ ] Exports, temp files, and offline data protected.

### Minimum Test Suite

| Test Case | Expected |
|---|---|
| User A reads record A | Allow exact permitted fields |
| User A reads record B | Deny without leaking sensitive metadata |
| Tenant A accesses tenant B record | Deny |
| Support reads field outside ticket | Deny or mask per policy |
| User calls admin/export endpoint | Deny without separate privilege |
| Access revoked | New requests denied per objective |
| Expired URL/file | Cannot download beyond bounds |
| Shared cache | Never returns another user/tenant's response |

### Evidence

IAM/policy configs, access reviews, API contracts, integration/e2e tests, schema diffs, storage policies, signed URL tests, audit logs, and remediation results.

**Gate:** Cross-user/tenant access bugs, unauthorized sensitive field reads, out-of-scope exports, or leaked secrets must block release of affected data paths.

## 9. Step 5 — Data Sharing, Vendors, and Subprocessors

New recipients introduce new processing flows. Checklists must include primary vendors, subprocessors, and support systems capable of touching data.

### Vendor Checklist

- [ ] Vendor exists in inventory with business/technical owners.
- [ ] Exact service/feature identified.
- [ ] Party roles evaluated per processing activity.
- [ ] Data types, purposes, scale, and retention clarified.
- [ ] Subprocessors, onward recipients, storage locations, and support access verified.
- [ ] Risk-proportionate privacy/security/legal due diligence completed.
- [ ] DPA/processing terms and obligations reviewed where needed.
- [ ] No unapproved secondary data usage rights.
- [ ] Notification mechanisms for subprocessor/purpose/location changes clear.
- [ ] Vendor supports subject rights and deletion requests within scope of duties.
- [ ] Incident notification and cooperation duties defined.
- [ ] Access revocation and offboarding plan exists.

### Technical Integration Checklist

- [ ] API keys/service accounts hold minimal scopes.
- [ ] Only allowlisted fields transmitted.
- [ ] Live payloads inspected, including SDK auto-collected metadata.
- [ ] No PII sent to unapproved endpoints or purposes.
- [ ] No debug/test endpoints leaking real data externally.
- [ ] Logs/retries/dead-letter queues do not spawn uncontrolled copies.
- [ ] Outbound flows can be halted or revoked if vendor suffers an incident or contract ends.
- [ ] Storage/transfer region evidence matches actual operations.

### Evidence

Vendor reviews, DPA/contract references, subprocessor lists, data flows, sanitized network captures, token scopes, API tests, deletion tests, and approval decisions.

**Gate:** Never enable live data flows to unapproved vendors or when mandatory contract, basis, transfer, or data protection conditions are missing.

## 10. Step 6 — Retention, Deletion, and Backups

Personal data requires clear purposes and retention periods/criteria. Never apply one blanket duration to all data types.

### Retention Checklist

- [ ] Each data category has an owner, purpose, and retention period/criteria.
- [ ] Periods have rationale aligned with needs/obligations.
- [ ] TTL/lifecycles/jobs configured across relevant stores.
- [ ] Logs, exports, caches, object storage, and vector indexes reviewed separately.
- [ ] Backups have explicit schedules, access controls, and restore mechanisms.
- [ ] Rules exist for legal holds or valid retention exceptions.
- [ ] Expired data stops being used for ended purposes.
- [ ] Alerts fire if deletion jobs fail or stale data accumulates.

### Deletion Checklist

- [ ] Data map locates data in source systems and recipients.
- [ ] Deletion requests verified and checked for scope/exceptions.
- [ ] Deletion/restriction propagates to managed replicas.
- [ ] Indexes/search/caches/exports/queues handled per design.
- [ ] Vendors and subprocessors sent requests per terms.
- [ ] Backups and restores do not resurrect deleted data against policy.
- [ ] Confirmation evidence recorded or limits/exceptions clearly stated.
- [ ] Never claim comprehensive deletion beyond what was verified.

### Evidence

Retention schedules, TTL configs, deletion job reports, expiry tests, rights handling cases, vendor confirmations, and scoped restore test results.

**Gate:** Do not release if new data lacks retention rules, deletion creates unmitigated critical risks, or mandatory obligations go unmet.

## 11. Step 7 — Data Subject Rights

Specific rights, conditions, deadlines, and exceptions depend on applicable law. Checklists must verify system support for relevant rights rather than promising instant erasure of all data.

### Rights Checklist

- [ ] Intake channel and accountable owner exist.
- [ ] Proportionate identity verification method avoids excessive collection.
- [ ] Data discoverable via designed identifiers/relations.
- [ ] Can supply data within permitted scope without exposing others' data.
- [ ] Rectification workflow fixes inaccurate data and syncs to downstream systems.
- [ ] Erasure/restriction/objection workflows operate where rights apply.
- [ ] Consent withdrawal workflow exists where consent is the basis and right applies.
- [ ] Recipients identifiable for request coordination when needed.
- [ ] Mechanisms log valid retention exceptions and restrict access.
- [ ] Evidence records receipt date, actions, decisions, outcomes, and responses.
- [ ] Support staff trained not to disclose profiles while handling requests.

### Evidence

Rights request workflows, data maps/search, API/export tests, edit/delete propagation tests, vendor acknowledgments, and staff guidelines.

**Gate:** If a new product generates data the organization cannot locate, govern, or fulfill applicable rights obligations for, assess and remediate before scaling processing.

## 12. Step 8 — PIA/DPIA and Risk Assessment

Screening must determine whether the activity warrants detailed assessment under law and policy. Sensitive data, large scale, systematic monitoring, profiling, or new tech/purposes can elevate assessment needs.

### Screening and Assessment Checklist

- [ ] Screening performed for the change/release.
- [ ] Rationale for needing or not needing a detailed PIA/DPIA recorded.
- [ ] Vulnerable subject groups and sensitive data evaluated.
- [ ] Scale, granularity, linkability, and duration assessed.
- [ ] Risks from systems working as designed—not just hackers—evaluated.
- [ ] Risks framed as scenarios and consequences to individuals.
- [ ] Lower-data/less-intrusive alternatives weighed.
- [ ] Mitigations assigned owners and verification methods.
- [ ] Residual risk grounded in implemented/verified controls.
- [ ] Decision, conditions, and authorized approver recorded.
- [ ] Consultation obligations/next legal steps handled where applicable.
- [ ] Triggers set to update assessments on changes or new findings.

### Risk Scenario Example

Do not write: "High privacy risk."

Write instead: "The new SDK captures precise location while running in the background, even outside active delivery tasks. If stored long-term and linked to employee accounts, managers could deduce home addresses and personal routines. Risk drops when collecting strictly during active delivery shifts, coarsening precision, halting capture on task completion, and restricting viewers."

### Evidence

Screening records, PIA/DPIAs, risk registers, selected alternatives, control tests, approvals, and pre-release conditions.

**Gate:** Do not release activities requiring mandatory assessment/consultation before completing those steps; never use internal risk acceptance to bypass mandatory legal obligations.

## 13. Step 9 — Technical Testing and Configuration Verification

Accurate design docs do not prove accurate implementation. Verify against matching environments and configurations prior to production.

### Test Checklist

- [ ] Positive tests cover permitted behavior.
- [ ] Negative tests cover prohibited behavior.
- [ ] Owner, tenant, field, role, purpose, and session states tested where relevant.
- [ ] REST, GraphQL, RPC, storage, exports, and service-to-service paths tested.
- [ ] Consent/preferences tested pre- and post-change where applicable.
- [ ] TTL, deletion, backup/restore, and expired data tested.
- [ ] Logs/traces, crash reports, and outbound vendor payloads tested.
- [ ] Vendor/service account permissions and credential revocation tested.
- [ ] Mobile offline/cache and account-switching tested if applicable.
- [ ] Error handling, retries, timeouts, and queues tested.
- [ ] Rejected requests verified to produce no unauthorized side effects.
- [ ] Tests use synthetic data or appropriate test accounts.
- [ ] Expected results anchored in approved policies, independent of code under test.
- [ ] Critical findings remediated and regression tests pass.

### Configuration Checklist

- [ ] Production configs match reviewed configs.
- [ ] Feature flags/tracking flags set to approved states.
- [ ] Secrets and tokens absent from code, logs, or public artifacts.
- [ ] IAM, buckets, database roles, and network rules properly scoped.
- [ ] SDK/API endpoints match approved vendors, regions, and purposes.
- [ ] Retention, logging, and deletion jobs enabled.
- [ ] Rollbacks cannot inadvertently re-enable disabled collection or resurrect purged data.
- [ ] Canary/blue-green setups do not duplicate unintended data transmissions.

### Evidence

Test plans/results, CI reports, security scans, config diffs, sanitized network captures, test evidence, and open bug lists.

**Gate:** Critical bugs in authorization, data leaks, out-of-scope sharing, or broken mandatory controls must block release of impacted components.

## 14. Step 10 — Logging, Monitoring, Incident Response, and Recovery

Post-release, organizations must detect when data is accessed, sent, stored, or used contrary to design.

### Logging/Monitoring Checklist

- [ ] Sensitive access events adequately audited.
- [ ] Logs exclude tokens, passwords, or unneeded PII payloads.
- [ ] Log viewing and exporting permissions restricted.
- [ ] Log retention has defined purposes and durations.
- [ ] Alerts exist for anomalous access, bulk exports, new sharing, or deletion failures.
- [ ] Changes to schemas, SDKs, vendors, permissions, and regions monitored.
- [ ] Alert owners and handling playbooks assigned.
- [ ] Dashboards/metrics prevent disclosing individuals via tiny cells or arbitrary filters where appropriate.

### Incident Response Checklist

- [ ] Incident contacts and escalation workflows exist.
- [ ] Vendors have contractual notification and cooperation channels.
- [ ] Capability exists to identify impacted data, subjects, systems, and recipients.
- [ ] Ability to revoke tokens, cut flows, or restrict access.
- [ ] Appropriate evidence preservation procedures exist.
- [ ] Designated owner evaluates notification obligations under applicable law.
- [ ] Data recovery and integrity verification plans exist.
- [ ] Post-incident lessons feed back into control updates.

Never apply a fixed universal notification deadline across all scenarios. Duties and clocks depend on specific laws, roles, and circumstances.

### Evidence

Incident playbooks, contact lists, tabletop exercises, alert routing, log access tests, backup/restore evidence, and drill reports.

## 15. Step 11 — Sign-Off and Go/No-Go Decision

Checklists help only when outcomes drive clear decisions. Never count green checkmarks and ship automatically.

| Role | What to Confirm |
|---|---|
| Product owner | Purpose, functionality, and product scope |
| Data/process owner | Data, sources, flows, retention, and necessity |
| Privacy/DPO or privacy lead | Transparency, rights, impact, and obligations |
| Legal/compliance | Bases, contracts, transfers, and legal mandates where needed |
| Security | Authorization, security, monitoring, and response |
| Engineering/architecture | Implementation, configuration, testing, and rollback |
| Vendor owner/procurement | DPA, subprocessors, and vendor terms |
| Risk approver | Residual risks and decisions within authority |

Not every organization uses identical titles. Follow real accountability models and ensure approvers hold proper authority.

### GO Criteria

Consider GO when:
- Scope and purposes are clear.
- Bases and mandatory obligations addressed.
- Zero unresolved critical findings.
- Critical controls verified.
- Vendor, sharing, retention, deletion, and subject rights mechanisms actionable.
- Required PIA/DPIA or consultations completed where applicable.
- Evidence and owners recorded.
- Residual risks fall within authorized acceptance without violating mandatory duties.
- Monitoring, incident, and rollback plans ready.

### NO-GO Cases

Issue NO-GO or bound the release if:
- Purposes/mandatory processing bases remain unclear.
- Data goes to unapproved recipients.
- Critical authorization bugs or cross-tenant leaks exist.
- Required choice mechanisms fail to function.
- New data lacks appropriate retention or deletion flows.
- Required PIA/DPIA or consultations remain incomplete.
- Unresolved critical findings lack valid compensating controls.
- Data scope and affected individuals cannot be determined during incidents.

### Conditional Approval

Partial release is viable when:
- High-risk features stay disabled behind verified feature flags.
- Incomplete vendor streams are completely blocked.
- Real data remains off; only synthetic data runs during pilot phases.
- Conditions are technically enforced with owners and expirations.
- Zero mandatory legal duties are bypassed.

"We will fix it after release" is not a valid condition. If conditions depend on human steps, enforce gates blocking activation until completed.

## 16. Classifying Findings and Conditions

| Classification | Example | Release Handling |
|---|---|---|
| Critical | Cross-tenant sensitive data access; wrong recipient delivery; missing mandatory basis | No-Go for affected scope; investigate and fix |
| High | Critical control broken; retention/deletion poses major risk; mandatory duty unmet | Typically No-Go for related features/flows |
| Medium | Incomplete evidence/monitoring while risk is bounded and assessed | Fix prior or grant time-bound conditional approval if appropriate |
| Low | Documentation/minor tuning with minimal impact and intact controls | Assign owner and SLA; track if approved |
| Evidence gap | Insufficient proof to conclude | Never convert to PASS; demand evidence or narrow scope |

Severity must weigh consequences to individuals, data volume and type, exploitability, exposure window, detectability/remediability, and applicable duties—not merely revenue impact or CVSS scores.

## 17. Case Study: Launching In-App Behavior Analytics

### Context

Version 5.2 of a shopping app adds an analytics SDK. The SDK can send stable device IDs, screen names, click events, URLs/referrers, timestamps, IP addresses, and SDK-generated session attributes. Product wants to measure checkout completion rates. The vendor provides dashboards and uses several subprocessors.

### Scenario-Based Checklist

| Check | Question | Required Evidence |
|---|---|---|
| Scope | Which fields does the SDK send and where? | Data flow, network capture |
| Purpose | Which purpose does each event serve? | Purpose registry, product decision |
| Basis | What basis applies to analytics? | Privacy/legal review |
| Minimize | Are stable IDs and full URLs needed? | Field mapping, schema allowlist |
| Transparency | Do notices/choices reflect tracking? | Notice version, UI tests |
| Vendor | What are roles, subprocessors, and regions? | Vendor review, contract/DPA |
| Access | Who views raw events and exports? | IAM config, role tests |
| Retention | How long are raw events, logs, backups held? | Retention config, TTL tests |
| Rights | Can subject requests and choice changes work? | Request workflow, propagation tests |
| Security | Are payloads, tokens, logs protected? | Security tests, access logs |
| DPIA | Does it trigger detailed assessment? | Screening and assessment |
| Monitoring | Are schema/recipient change alerts set? | Dashboards, alert routing |
| Rollback | Can SDK/streams turn off safely? | Feature flag tests, rollback runbook |

### Staging Finding

Network capture reveals the SDK transmits URLs containing query parameters with test email addresses. Dashboards display only event names, hiding the bug. The checklist must mark `FAIL` on data minimization and vendor payloads. Engineering must strip query parameters at the source, re-test client and server-side events, audit log/vendor retention, and verify event schemas.

If payload hygiene cannot be guaranteed, disable the SDK flow or defer integration until controlled. Never substitute dashboard screenshots for live request captures.

### Decision

The organization may ship app components independent of the SDK while keeping the analytics feature flag off, provided the off-state is verified and no alternate send paths exist. Enable only once purpose, choice, payload, vendor, and retention criteria pass.

## 18. Case Study: Expanding Support Agent Access

A release adds a "view customer history" button for support agents. The new API returns order lists and shipping addresses.

### Release Questions

- Does the agent need full history or only ticket-relevant data?
- Are permissions granted by broad role or specific assignment/ticket?
- Should addresses stay visible after orders complete?
- Should fields be masked or revealed only with justification?
- Do exports/prints introduce extra risk?
- Do audit logs record who viewed sensitive data and under which ticket?
- How is access revoked upon team transfer or ticket closure?

### Test Cases

| Test | Expected |
|---|---|
| Agent assigned ticket reads related data | Allow needed fields |
| Unassigned agent reads same customer | Deny |
| Agent in tenant A accesses tenant B customer | Deny |
| Agent appends `include=all` query | No extra fields exposed |
| Ticket closed/reassigned | Access changes per policy |
| Bulk export | Requires separate privilege, scope, and audit |
| Access logs | Exclude unneeded raw data |

If tests uncover cross-tenant access, never grant a release exception arguing "trusted internal staff." Fix server-side authorization and re-test all data paths.

## 19. Case Study: Adding AI Ticket Summarization

An organization wants to send ticket contents to an AI API to generate summaries for agents. Tickets may contain names, emails, order numbers, addresses, and customer-entered text.

### Supplemental AI Checklist

- [ ] Model/provider, endpoints, processing regions, and subprocessors identified.
- [ ] Inputs minimized; avoid sending full histories unnecessarily.
- [ ] Data usage, logging, training, and human review terms verified.
- [ ] Limits set on prompts, outputs, retention, and abuse monitoring.
- [ ] Ticket access permissions checked before constructing prompts.
- [ ] Model outputs prevented from leaking other tickets or fabricating harmful claims.
- [ ] Mechanism exists for agents to verify summaries before making decisions.
- [ ] Deletion/restriction requests and vendor termination workflows exist.
- [ ] PIA/DPIA screening reviews scale, sensitivity, and impacts.
- [ ] Synthetic tests inspect prompts/logs/vendor payloads.

If the provider fails to clarify prompt retention or secondary data use, do not send tickets containing real personal data until terms are verified. Synthetic testing is acceptable if it creates no similar risk.

## 20. Sample Release Decision Record

The template below captures outcomes rather than merely storing ticked checkboxes. Adapt to your organization's release process.

~~~yaml
privacy_release_review:
  release_id: "APP-5.2"
  feature: "Behavior analytics"
  review_date: "2026-11-30"
  environment: "production"
  owner: "Product owner"
  scope:
    processing_activities:
      - "Collect app usage events"
      - "Share filtered events with analytics provider"
    data_categories:
      - "Event metadata"
      - "Pseudonymous device/session identifier"
    data_subject_groups:
      - "App users"
    recipients:
      - "Approved analytics provider"
  assessments:
    purpose_and_basis: "reviewed"
    minimization: "verified"
    transparency_and_choices: "verified"
    access_control: "verified"
    vendor_review: "conditional"
    retention_and_deletion: "verified"
    data_subject_rights: "reviewed"
    security_testing: "passed"
    pia_dpia_screening: "completed"
  findings:
    - id: "PRIV-REL-01"
      severity: "medium"
      status: "open"
      description: "Vendor deletion evidence pending"
      owner: "Vendor manager"
      due_date: "before_analytics_enablement"
  decision:
    result: "conditional_no_vendor_data_until_evidence"
    conditions:
      - "Confirm vendor deletion process"
      - "Keep analytics feature flag disabled"
    approver: null
    approved_at: null
  monitoring:
    owner: "Analytics platform"
    alerts:
      - "Unapproved event fields"
      - "Vendor destination change"
    review_triggers:
      - "New data field or purpose"
      - "New subprocessor"
      - "Incident or rights request issue"
  rollback:
    action: "Disable analytics collection and revoke integration credential"
    owner: "On-call engineering"
~~~

This is an illustrative template. Decision conditions must become verifiable technical states, not mere YAML comments. Dates, release names, vendors, and results here do not describe a real system.

## 21. Rollback Checklist and Impact Mitigation Plan

Releases can fail once traffic goes live. Rollback plans must address **already collected and shared data**, not merely reverting code versions.

- [ ] Identify feature flags or mechanisms to halt collection/transmission flows.
- [ ] Identify endpoints, SDKs, credentials, queues, and webhooks requiring deactivation.
- [ ] Authority exists to revoke tokens/API keys and verify old tokens fail.
- [ ] Background jobs/retries stop sending post-rollback.
- [ ] Evidence preservation plan ready if rolling back due to an incident.
- [ ] Know what data was collected and which recipients received it during exposure.
- [ ] Process exists to instruct vendors to halt processing/delete or restrict data per duties.
- [ ] Owner designated to decide notifications/escalation.
- [ ] Rollback does not resurrect deleted data or reopen improper permissions.
- [ ] Rollback tested pre-release within appropriate scope.

Rolling back application code does not automatically delete data already sent to vendors, exported files, logs, or backups. If a privacy issue occurred, also trigger appropriate incident/rights/deletion workflows.

## 22. Post-Release Monitoring

A `PASS` release reflects evidence at review time only. Under real data and production load, assumptions can shift.

### Post-Release Checklist

- [ ] Verify production configs match approved versions.
- [ ] Inspect live events/payloads within permitted scope using masking.
- [ ] Monitor schema drift and new fields.
- [ ] Monitor changes to recipients, regions, subprocessors, and endpoints.
- [ ] Monitor anomalous access, exports, admin rights, and authorization errors.
- [ ] Monitor deletion/retention jobs and error queues.
- [ ] Track subject requests and related complaints.
- [ ] Confirm user choices remain enforced across subsequent version updates.
- [ ] Test feature flags, kill switches, and rollback readiness.
- [ ] Track issues/exceptions until closure evidence is obtained.
- [ ] Review PIA/DPIA, data maps, and privacy notices upon triggers.
- [ ] Store post-release review outcomes per evidence policy.

### Re-Assessment Triggers

- Adding fields or data categories.
- Adding purposes or changing processing bases.
- Changing SDKs, vendors, subprocessors, models, or regions.
- Changing APIs, databases, event schemas, or access permissions.
- Increasing scale or retention periods.
- Incidents, complaints, or unfulfillable subject requests.
- Tests revealing broken controls.
- Changes in relevant laws, standards, contracts, or guidance.

## 23. Common Mistakes When Using Checklists

| Mistake | Consequence | Improvement |
|---|---|---|
| Ticking PASS because a policy exists | Does not prove system enforcement | Demand matching configs/tests |
| Testing only the UI | APIs, logs, caches, and vendors may still leak | Test end-to-end |
| Using identical checklists without screening | Wastes effort where unneeded, misses high-risk areas | Tailor by scope/risk |
| Leaving items without owners | Nobody accountable when checks fail | Record owners and approvers |
| Treating BLOCKED as temporary PASS | Evidence gaps get hidden | Keep blocked, narrow scope, or defer |
| Marking N/A without rationale | Masks coverage gaps | Record basis, scope, and approver |
| Assessing only direct vendors | Misses subprocessors and support access | Map the end-to-end processing chain |
| Assuming consent banners suffice | Backend/SDKs still transmit data | Test network and server-side flows |
| Skipping deletion and backup tests | Data outlives deadlines or resurrects | Run expiry, deletion, and restore tests |
| Using risk acceptance to bypass law | Unlawful/non-compliant operations continue | Legal review and modify/defer |
| Ignoring post-share rollback | Exfiltrated data lingers externally | Engage incident, vendor, and deletion workflows |
| Not updating post-release | Live behavior drifts from design | Monitoring and trigger-based reviews |

## 24. Go/No-Go Meeting Summary Table

The table below condenses items for release meetings. Detailed sections above supply exact criteria and evidence.

| Group | Decision Question | Outcome | Owner |
|---|---|---|---|
| Scope | Processing activities and changes identified? |  |  |
| Purpose/basis | Purposes and appropriate bases verified? |  |  |
| Data minimization | Only necessary data collected, stored, returned, and shared? |  |  |
| Transparency | Notices and choices reflect actual behavior? |  |  |
| Access | Zero unauthorized access across objects/fields/tenants? |  |  |
| Vendor | Recipients, subprocessors, contracts, and regions approved? |  |  |
| Retention/deletion | Retention periods and copy deletion verifiable? |  |  |
| Rights | Applicable subject rights executable? |  |  |
| PIA/DPIA | Mandatory screening/assessments/consultations finished? |  |  |
| Security/testing | Critical tests and configs pass? |  |  |
| Incident/monitoring | Alerts, owners, playbooks, and evidence ready? |  |  |
| Rollback | Can halt flows and handle already shared data? |  |  |
| Approval | Authorized approver reviewed gaps and residual risks? |  |  |

### Go/No-Go Minutes

- **Release ID/version:**
- **Reviewed scope:**
- **Data/subject categories:**
- **Remaining FAIL/BLOCKED items:**
- **Conditions or exceptions:**
- **Residual risks and rationale:**
- **Decision:** GO / NO-GO / CONDITIONAL
- **Approver and timestamp:**
- **Post-release monitoring owner:**
- **Next review date/trigger:**

Never leave the approver field blank while treating the record as final. Without authorized sign-off, status must reflect the release is unsigned.

## 25. Practical Exercises

### Scenario 1: Adding Precise Location Fields

A delivery app adds 10-second location updates. Coordinates are kept 180 days, and management dashboards show every employee's route.

Use the checklist to determine scope, purpose, necessity, subject groups, permissions, retention, transparency, risks, and release conditions.

Hints:
- Is capture needed outside active delivery shifts?
- Can frequency or precision be reduced?
- Do managers need individual routes or aggregate metrics?
- Who views data, for how long, and is it audited?
- How is expired data deleted across databases, map caches, exports, and backups?
- Is a PIA/DPIA warranted under applicable criteria?

### Scenario 2: Using Ticket Data to Improve AI

A team wants to send customer tickets to an AI service for summarization and later use conversations to fine-tune an internal model.

Separate inference from training purposes; check vendors/subprocessors, data provenance, bases, choices, logging/retention, subject rights, outputs, and impact assessment. Never assume support privileges automatically permit model training.

### Scenario 3: Exporting Data to a Marketing Partner

A release adds a webhook sending hashed emails and device IDs to a partner. Product argues hashed data avoids updating the privacy notice.

Evaluate linkability, marketing purposes, bases, choice rights, recipients, contracts, processing regions, and transmitted data. Define tests proving opt-outs block both client and server-side events.

### Scenario 4: Profile Deletion Feature

The UI confirms "account deleted," yet data remains in search indexes, analytics, and backups.

Draw the data map, distinguish deletion requests from per-system outcomes, identify valid retention exceptions, test restores, and produce response evidence. Never mark `PASS` solely from UI messages.

### Self-Assessment Questions

1. Why can a release with no new user-facing features still affect privacy?
2. What distinguishes PASS, BLOCKED, FAIL, and N/A?
3. Why must live payloads be inspected instead of relying only on schemas or privacy notices?
4. When must a finding block a release?
5. If a vendor lacks deletion evidence, can you ship features that send no data to that vendor? Which conditions must be tested?
6. Why doesn't deleting a row in the primary database prove data was deleted everywhere?
7. What must be verified when a user changes their choices?
8. Why doesn't rolling back code automatically recall data sent to partners?
9. Who can accept residual risk, and what limits bind that decision?
10. Which post-release events should trigger re-assessment?

## 26. Conclusion

A **pre-release checklist** turns privacy protection requirements into evidence-backed release decisions. It starts with scope and processing purposes, then inspects data, bases, minimization, transparency, choices, access, sharing, retention, deletion, subject rights, PIA/DPIA, security, and incident readiness.

A `GO` decision is justified only when critical controls are implemented and verified, mandatory duties are met, residual risks are reviewed by authorized decision-makers, and monitoring/rollback plans are ready. When evidence is missing or critical bugs remain, hold status as `BLOCKED`/`FAIL`, narrow scope, or defer release. Post-release, continue monitoring and re-assess whenever purposes, data, vendors, architectures, or risks change.
