# Asset Owners and Custodians

## 1. Why Must Every Asset Have an Accountable Person?

An information asset can be a customer dataset, application, server, service account, encryption key, or backup. Asset classification tells us how strongly an asset needs protection. Designating an owner and a custodian establishes who decides that protection level, who implements it, and who must provide evidence that protections are operating.

Suppose a customer database is labeled "Restricted," yet nobody has authority to approve data exports. The classification label alone cannot prevent an employee from receiving all data when they only need to view one customer segment. Conversely, even a skilled operations team struggles to configure access permissions accurately without business decisions on who may view which information.

In security requirements design, connect the chain:

**Asset → impact if compromised → decision authority → protection requirements → implementer → verification evidence.**

This lesson helps you:

- Distinguish asset owners from asset custodians and operators.
- Define decision authority and responsibility boundaries across roles.
- Record ownership in asset classification profiles.
- Translate accountability into requirements for authentication, authorization, data, logging, and recovery.
- Verify that accountability persists when systems or staff change.

In this lesson, "owner" is an organizational governance role. The concept does not assert legal ownership of data, nor is it synonymous with the data subject described by the records.

## 2. Asset Owner and Asset Custodian

### 2.1. Asset Owner: Deciding and Being Accountable for Protection Outcomes

The **asset owner** is the role granted organizational authority to decide how an asset is used and what protection level is required within a defined scope.

Owners must understand business value and the impact if the asset is disclosed, corrupted, or unavailable. They need not operate systems directly, yet must ensure protection decisions have implementers, resources, and tracking mechanisms.

Typical responsibilities include:

- Confirming intended purpose, scope, and criticality of the asset.
- Approving initial classification and classification changes.
- Defining authorized user groups, usage purposes, and sharing limits.
- Defining needs for confidentiality, integrity, availability, retention, and recovery.
- Approving access requests or automated provisioning rules within delegated authority.
- Reviewing access-review findings, test results, and unresolved discrepancies.
- Escalating risks exceeding their authority to authorized approvers.
- Ensuring continuity of accountability during handovers or asset retirement.

For example, the head of customer operations may own the customer profile dataset. That person confirms which fields support staff may view and which must be masked, even though the database team implements the access policies.

Do not assign ownership merely because someone created a cloud resource, holds the billing account, or holds highest admin privileges. Those technical markers do not prove business decision authority.

### 2.2. Asset Custodian: Implementing and Maintaining Protection Measures

The **asset custodian** in this lesson corresponds to the role safeguarding, operating, or technically administering the asset per approved requirements.

Depending on the organization, this role may be held by platform operations, DBAs, application teams, data teams, or service vendors. "Person" here can be a team, provided the team has a clear point of contact and assignment mechanism.

Typical responsibilities include:

- Applying authentication, authorization, encryption, and connectivity configurations.
- Granting, altering, and revoking permissions based on valid decisions.
- Performing backups, testing recoverability, and monitoring errors.
- Collecting, protecting, and supplying logs for verification.
- Updating configurations, patching, and remediating drift within assigned scope.
- Notifying owners when requirements cannot be met or new risks emerge.
- Providing evidence for reviews, handovers, and decommissioning.

Custodians must not unilaterally downgrade classification, expand sharing scope, or accept residual risk. If partial decision authority is delegated, scope, conditions, and delegation duration must be documented.

To remember simply:

> The owner confirms how an asset must be protected and who may use it; the custodian implements, maintains, and proves that protection.

### 2.3. Key Practical Differences

| Aspect | Asset Owner | Asset Custodian |
|---|---|---|
| Primary perspective | Business value, purpose, and impact | Implementation mechanics and operational state |
| Classification | Approves levels within assigned scope | Applies labels, configs, and corresponding controls |
| Access rights | Approves policies and usage needs | Enforces grants, edits, and revocations |
| Data | Decides purpose, sharing scope, and retention rules per policy | Configures storage, masking, backups, and deletion per decisions |
| Recovery | Confirms acceptable outage and data loss | Designs, operates, and tests recovery plans |
| Drift / discrepancies | Decides treatment or escalates to authority | Detects, reports, remediates, and stores evidence |
| Handover | Ensures someone assumes accountability | Hands over systems, permissions, configs, and runbooks |

This boundary is a delegation model. Job titles may differ, yet every decision still needs an authority and every measure still needs an implementer.

## 3. Distinguishing Commonly Confused Roles

### 3.1. Data Owner vs. System Owner

One system can process data belonging to multiple units. Therefore, do not assume the system owner automatically decides every data-usage purpose inside the system.

For example:

- **Customer data owner** decides who may use customer info and which fields must be masked.
- **Customer-care application owner** is accountable for app operational goals, budget, and change roadmap.
- **Platform team** manages infrastructure running the application.
- **Database team** enforces permissions, backups, and data recovery per assignment.

When multiple data owners share one platform, define each person's scope and who decides shared matters. A change exposing data between two units cannot be approved solely by platform operations.

### 3.2. Risk Owner

A **risk owner** is the role accountable for treating a specific risk and authorized to decide or escalate approval for risk treatment.

Asset owner and risk owner may be the same person, though not necessarily. Risks spanning multiple systems or units may require broader authority.

For instance, a data owner proposes deferring a control to meet a business deadline. Decisions to accept risk must be made by the right authority level with explicit scope, expiration, and conditions. Internal risk acceptance does not nullify mandatory obligations the organization must comply with.

### 3.3. Information Security, Users, and Vendors

Information security supports threat analysis, protection criteria design, and verification. Consulting this team does not replace the asset owner's accountability.

Users must use assets for intended purposes and report issues. They do not become owners merely by being granted access.

Vendors may perform part of technical custody. Organizations using services still need internal owners to confirm usage purpose, protection requirements, contractual duties, and evidence required from the vendor.

## 4. Defining Assets and Scope Before Assigning People

An overly broad name like "company data" is insufficient to assign accountability. An overly granular list down to every temp file is also hard to sustain. Scope should be clear enough for decision-making and verification.

Start with these questions:

1. Is the asset data, an application, infrastructure, an identity, or secret material?
2. Which business workflow does the asset serve?
3. Across which environments and copies does the asset exist?
4. Who is impacted if the asset is disclosed, corrupted, or unavailable?
5. Who holds authority to decide usage purpose?
6. Which team can enforce and supply protection evidence?
7. Do dependent assets need separate owners and management scopes?

For example, a customer dataset may include a primary database, read replicas, business exports, and backups. An encryption key used for that dataset may be registered as a separate asset because it has a distinct management mechanism, lifecycle, and access scope.

Not every copy requires a different owner. What is mandatory is knowing whose management scope covers the copy and which controls apply. Copying data does not reduce sensitivity; changing classification requires assessing real data and a valid decision.

### 4.1. Minimum Accountability Record

| Field | Meaning |
|---|---|
| Asset ID and name | Stable identifier linking to requirements, configs, and evidence |
| Type and scope | What is included, excluded, environments, and related copies |
| Usage purpose | Basis for evaluating access permissions and sharing |
| Classification and impact | Level, rationale, and impacts on confidentiality, integrity, availability |
| Owner | Authoritative role and current incumbent |
| Alternate | Designated person or mechanism when the owner is unavailable |
| Custodian | Operations team, contact, and technical scope |
| Decision authority | Who approves access, classification, sharing, exceptions, and retirement |
| Requirements and dependencies | Links to security requirements, related systems, and vendors |
| Review mechanism | Cadence, triggers, and last review date |
| Evidence location | Links to protected decisions, reports, and test results |

Record both the stable role and the current incumbent. Recording only personal names creates gaps when someone leaves. Recording only department names leaves approval authority ambiguous.

Asset profiles also need access controls: system locations, admin account lists, or recovery details can be sensitive. Never place passwords, secret keys, or recovery codes directly into this profile.

### 4.2. Example Profile for a Dataset

The example below is a hypothetical scenario in an online service enterprise. Labels and lifetimes in this lesson are choices illustrating requirement specification and must be evaluated by the organization prior to practical application.

| Attribute | Illustrative Value |
|---|---|
| Asset ID | ASSET-CUST-001 |
| Name | Customer profile dataset |
| Scope | Production data, read replicas, approved exports, and backups |
| Exclusions | Synthetic test data not derived from real customer profiles |
| Purpose | Service delivery and customer support per approved business flow |
| Classification | Restricted, because it contains contact info and interaction history |
| Owner | Head of customer operations; HR directory identifies current incumbent |
| Alternate | Deputy head designated under delegation mechanism |
| Custodian | Data platform team; has on-call operations contact |
| Dependencies | Identity service, support app, log store, key management service, backup store |
| Review | Quarterly and upon changes to purpose, integrations, classification, or accountable people |

"Restricted" here does not automatically imply specific technical configurations. Continue translating classification and impact into verifiable requirements.

## 5. Using RACI to Clarify Who Decides and Who Acts

RACI is a way to represent accountability:

- **R — Responsible:** person executing the work.
- **A — Accountable:** person ultimately accountable for the decision or outcome in that row's scope.
- **C — Consulted:** person who must be consulted.
- **I — Informed:** person who must be informed.

Each row should describe a sufficiently narrow decision or deliverable with one clear A role. One role can simultaneously be R and A if designated so by the organization.

Example for ASSET-CUST-001:

| Activity or Decision | Asset Owner | Custodian | InfoSec Team | Risk Owner |
|---|---|---|---|---|
| Approve classification and usage purpose | A/R | C | C | I |
| Approve routine access policy | A/R | C | C | I |
| Execute approved permission changes | A | R | C | I |
| Configure and monitor backups per requirements | A | R | C | I |
| Confirm recovery results meet business needs | A | R | C | I |
| Approve residual risk acceptance within authority | R | C | C | A |
| Approve dataset retirement | A/R | C | C | I |

The table above assigns responsibility only. It does not specify approval evidence, SLAs, enforcing systems, or test criteria. Those parts belong in security requirements specification.

If the same person acts as both owner and custodian, identify conflicts on sensitive actions. For instance, an operator should not self-approve expanding their own admin privileges. Organizations may require another manager's approval, full logging, and independent review within a set window.

## 6. From Accountability to Verifiable Security Requirements

"The owner is accountable for data security" is too broad to test. A useful requirement must specify observable behavior and evidence sufficient to conclude pass or fail.

Use the frame:

> For [asset/scope], when [condition or event], [system or role] must [mandatory behavior] within [quantitative limit if needed]. [Approving role] confirms the decision. Evidence includes [outputs]. Verify via [method and pass criteria].

Distinguish three layers:

- **Governance requirement:** asset profile must have a valid owner.
- **System requirement:** provisioning service must verify approval before applying.
- **Operational requirement:** responsible team must process revocation signals within a defined deadline.

An API test can verify permission-granting conditions yet does not prove the approver holds business authority. Combine configuration inspection, decision records, and real behavioral tests.

### 6.1. Illustrative Requirements

The requirements below continue using ASSET-CUST-001. Targets of 4 hours, 24 hours, 15 minutes, 8 hours, and quarterly cadences are hypothetical scenario targets, not default values for every asset.

| ID | Requirement Specification | Responsibility and Evidence | Verification Method |
|---|---|---|---|
| SR-OWN-01 | Prior to production launch, ASSET-CUST-001 must have a profile identifying current owner, alternate, custodian team, and asset scope. Release workflows must verify this profile. | Owner confirms scope; custodian provides system links; store approval and release-check results. | Attempt releasing with profile missing each required field; workflow must reject. Check owner field points to an authorized incumbent. |
| SR-AUTH-01 | All interactive administrative access to the asset must use personal identities via organization-approved MFA; emergency access paths must obey SR-EXC-01. | Custodian configures access paths; owner confirms admin-eligible scope; store configs and auth logs. | Test across all inventoried admin paths, including DB tools and dashboards; access missing required factors must fail. |
| SR-ACC-01 | Grant permissions only when requests specify asset, recipient, permission set, purpose, duration, and valid approval from the owner or delegate. Requesters must not self-approve. | Owner approves policy; custodian enforces; store requests, approver identity, and grant outcomes. | Test missing, expired, self-approved requests, or out-of-scope approvers; all must fail. Valid requests receive only approved permissions. |
| SR-ACC-02 | Within at most 4 hours of the access management system receiving a valid revocation notice, corresponding permissions must be disabled across in-scope access paths, including active sessions and tokens. | Custodian processes and logs timestamps; owner confirms revocable scope. | Use test account with active session prior to revocation; past SLA, access via app, API, and registered direct paths must fail. |
| SR-DATA-01 | Ordinary support roles may read only approved field sets and must not bulk-export. Bulk exports require separate approval specifying fields, recipients, purpose, and expiration. | Owner approves permission matrix; custodian enforces across app, API, and DB; store configs and export approvals. | Attempt reading unlisted fields, modifying API requests for extra fields, and querying directly with same permission scope; over-privileged actions blocked. |
| SR-LOG-01 | Every permission grant, edit, revocation, classification change, and data export must emit a record with asset ID, actor identity, timestamp, action, target, outcome, and request/approval ID if any. Logs exclude passwords, tokens, or full customer profiles. | Custodian collects and restricts log edit/delete rights; InfoSec assists verification; store sample events and protection configs. | Trigger each event type, check field completeness; attempt editing logs with an asset-ops account lacking log-store admin rights and confirm rejected. |
| SR-REC-01 | Recovery plan must achieve at most 15-minute RPO and 4-hour RTO in an owner-approved test scenario; run tests quarterly and after major recovery-impacting changes. | Custodian executes; owner confirms business criteria; store timestamps, test data, configs, and result reports. | Run recovery in isolated environment, measure data lag and restore time, inspect integrity and ability to perform defined business actions. |
| SR-HAND-01 | Changes in owner incumbents must have a successor or designated alternate before handover takes effect; profiles and approval workflows must update at that moment. | Owner or authorized manager confirms; custodian updates approval flows; store handover records and change history. | Simulate role transfer; after effective time, old person can no longer approve, new person approves within scope, and pending requests transfer with audit trail. |

Authentication requirements for human admins do not automatically apply verbatim to service accounts. Machine identities need separate specifications for credential provisioning, permission scope, lifetime, rotation, and revocation. Owners must confirm what services may do; custodians must implement corresponding mechanisms.

### 6.2. Clarifying Measurement Points and Test Scope

"Revoke within 4 hours" is meaningful only when start time, end time, and access paths to test are defined. SR-ACC-02 starts the clock when the access management system receives a valid notice. Detection and notification workflows also need separate targets if controlling total time from someone's departure until access ceases.

Likewise, align on recovery measurement:

- **RPO — Recovery Point Objective:** maximum acceptable data loss, expressed as a data-rollback time window.
- **RTO — Recovery Time Objective:** target time to restore service delivery within defined scope.

In the illustrative scenario, RTO measurement starts when a simulated incident renders the service unresponsive; it ends when selected business operations resume and pass integrity checks. RPO compares the latest transaction before the incident against the latest contiguous recoverable transaction. Inspect transaction gaps too, not merely the single newest timestamped record.

Successfully restoring one backup does not prove service recovery requirements are met. Services may still lack decryption keys, configs, machine identities, connectivity, or access to dependencies.

### 6.3. Emergency Cases and Exceptions

Emergency access needs a pre-approved procedure. Waiting for direct owner confirmation on every action during a severe outage can delay recovery. Writing merely "bypass in emergencies" creates an unbounded control bypass.

Example specification for SR-EXC-01:

> Emergency mechanisms may be activated only by designated on-call incident roles under procedures pre-approved by the owner and authorized leadership. Each activation requires an incident ID, user identity, rationale, permission scope, and expiration time; permissions last at most 8 hours and expire automatically. The system must log and notify immediately upon activation. An authorized party independent of the permission user must complete review within 24 hours of activation.

Tests must verify scoped granting, auto-expiration, audit trails, notifications, and whether old sessions lose access after expiration. If reviews run overdue, remediations with assigned owners must trigger.

Temporary exceptions to other requirements must also record affected assets, rationale, risk, compensating controls, approver, expiration, and remediation plan. Expiration must never automatically mean renewal.

## 7. Linking Owners to Threat Models and Architecture

Role assignment should appear when analyzing data flows and trust boundaries, not sit in an isolated inventory table.

Consider a simple flow:

**Support staff → identity service → support app → profile API → customer database.**

Beyond that flow lie admin paths, backup jobs, and data exports. Each path may use different identities and authorization mechanisms.

| Threat or Drift | Owner Decision | Custodian Execution | Related Requirements |
|---|---|---|---|
| Staff views data beyond job need | Define field sets, customer sets, and allowed purposes | Enforce policy at access points and test denial cases | SR-ACC-01, SR-DATA-01 |
| Departed account retains active sessions | Confirm revocation event and impact scope | Disable permissions, sessions, and tokens in scope | SR-ACC-02 |
| Operator self-escalates privileges | Require independent approval and emergency rules | Block self-approval, restrict rights, and log | SR-AUTH-01, SR-ACC-01, SR-EXC-01 |
| Data exported outside app flow | Define who may export, recipients, and valid purpose | Block unauthorized bulk exports, protect direct paths | SR-DATA-01, SR-LOG-01 |
| Recovery fails business needs | Define priorities, RPO, RTO, and acceptance criteria | Design, test data, keys, configs, and dependencies | SR-REC-01 |

Linking tables help uncover gaps. For instance, if masking lives only in the UI while support accounts can read the database directly, the requirement is not enforced across the full scope.

When architecture changes, revisit responsibilities. Adding analytics stores, partner integrations, or new support tools can introduce extra copies, extra custodians, and sharing decisions requiring owner approval.

## 8. Maintaining Accountability Through the Asset Lifecycle

### 8.1. On Creation or Onboarding

Before using an asset, establish ID, scope, owner, custodian, and initial classification. If decision authority is unclear, assign an interim contact per organizational mechanism and restrict usage until assignment completes.

Onboarding should require evidence of:

- Approved usage decision and purpose.
- Key dependencies and access paths.
- Protection requirements, implementers, and verification methods.
- Conditions permitting production promotion.

### 8.2. During Operations

Owners must receive information sufficient for decisions, such as current permission lists, open discrepancies, recovery results, and expiring exceptions. A report stating only "security configured" fails to show which requirements pass and which fail.

Custodians must report changes potentially impacting classification or requirements: new data collected, user growth, new deployment regions, new access paths, or new vendors.

For the lesson's example, quarterly reviews should cover:

1. Confirming owner and custodian remain accurate.
2. Reconciling permission lists against current needs.
3. Checking new copies, exports, and dependencies.
4. Reviewing recovery results and discrepancies.
5. Recording decisions, handlers, and due dates for each issue.

Review cadence must align with risk. Outside regular cycles, major changes must trigger dedicated reviews without waiting for the next cycle.

### 8.3. On Handover

Accountability handover must transfer records and decision authority, not merely swap a name in an asset list.

Handover records should capture:

- Outgoing party, incoming party, and effective timestamp.
- Asset scope, classification level, and active requirements.
- Open exceptions, risks, and action items.
- Location of evidence, test results, and incident procedures.
- Approval workflows and permissions needing updates or revocation.

If an owner departs abruptly, alternate or authorized-manager mechanisms must activate so assets never lack a decision-maker. Technical custodians do not automatically become owners merely because they keep operating the system.

### 8.4. On Decommissioning

The owner confirms the asset is no longer needed for its approved purpose while checking active retention or legal hold obligations. The custodian revokes permissions, halts integration flows, handles data, and records evidence per that decision.

Handling scope must cover backups, exports, caches, and data at vendors. If a backup must stay until its approved retention ends, specify storage location, access limits, expiration date, and how deleted data is handled if restored.

Marking "retired" in an inventory does not prove data was handled properly. Collect evidence matching the chosen method, such as permission revocation results, halted resource lists, and copy-handling confirmation from service providers.

## 9. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Listing owner as "IT" | Unclear who decides purpose or approves sharing | Designate authoritative role, incumbent, and alternate |
| Assigning ownership to resource creator | Technical rights confused with business decision authority | Confirm ownership from usage workflow and delegated authority |
| Every department co-owns the same decision | Easy to overlook or stall approvals | Split scope and name one accountable lead per decision |
| Allowing custodians to downgrade classification for convenience | Protections lowered without assessing impact | Require approved classification decisions and change history |
| Inventorying only primary data | Copies and exports go unmanaged | Expand scope to copies and distribution flows |
| Storing only personal names | Departures leave assets ownerless | Store role, incumbent, and alternate mechanism |
| Delegating all accountability to vendors | No internal decision-maker or compliance verifier | Assign internal owner; define vendor duties and evidence |
| Using "must be secure" as a requirement | Lacks pass or fail criteria | Specify behavior, scope, metrics, and verification |
| Having RACI while systems allow self-approval | Paper accountability goes unenforced | Bind RACI to identities, approval flows, and negative tests |
| Finishing reviews without fixing discrepancies | Recurring issues without remediation deadlines | Every discrepancy gets a handler, deadline, and risk decision |

## 10. Self-Practice Exercise

Choose a familiar asset, such as a source code repository, order data, or an app release-signing key. Perform these steps:

1. Write the asset scope and at least two related dependencies or copies.
2. Describe impacts if the asset is disclosed, corrupted, and unavailable.
3. Designate owner, alternate, custodian, and risk-treatment authority.
4. List who decides classification, permission grants, sharing, recovery, and retirement.
5. Write three verifiable requirements: one access requirement, one logging requirement, and one recovery or revocation requirement.
6. For each requirement, record approver, implementer, evidence, and pass criteria.
7. Simulate the owner departing or a custodian needing emergency access; check for accountability gaps.

Self-check results:

- Does the person called owner hold real authority or merely admin rights?
- Are there decisions with unknown approvers?
- Are there access paths or copies outside management scope?
- Can a requirement be proven met through concrete behavior and records?
- When staff change, are approval rights transferred and old rights revoked?

Designating the right roles is the starting point. The value of assignment emerges when business decisions translate into concrete requirements, enforced at the right architectural points with evidence verifiable across the entire asset lifecycle.
