# What Is Threat Modeling?

## 1. Concept and Objectives

**Threat modeling** is a structured activity to understand a system, identify what can go wrong from an information security perspective, analyze the consequences, and choose how to address them. This activity uses a model of assets, actors, data flows, privileges, and trust boundaries to produce concrete scenarios.

For example, a customer support portal allows users to sign in, create tickets, and download attachments. Security questions do not stop at "is login required?", but also include:

- Can a user from organization A read tickets or files belonging to B by changing a reference?
- Can a file-processing service be tricked into operating on an object outside its assigned scope?
- Can a file or a sequence of requests exhaust resources needed by other customers?
- When permissions are revoked or the system recovers from a backup, are access decisions still correct?
- When an incident occurs, does the system have sufficient evidence to determine who did what without exposing additional data?

The goal of threat modeling is to support **design decisions and verifiable requirements**. A nice diagram or a list of attack-type names is not enough if it does not specify the affected assets, enabling conditions, mitigation approach, and required evidence.

In the security requirements module, a key output is the traceability chain:

```text
Security objective → assets and processing flows → threat scenarios
→ risk assessment → security requirements → architecture decisions
→ test criteria and operational evidence
```

Threat modeling is performed early to uncover design issues and is continuously updated as the system evolves. It can also be applied to already-operating systems to validate assumptions and examine execution paths that were previously overlooked.

## 2. Distinguishing Threats, Weaknesses, Risks, and Controls

| Concept | Meaning | Example in the Support Portal |
|---|---|---|
| Asset | Something of value that needs protection, including data, privileges, functions, and evidence | Ticket content, attachments, support staff privileges, logs |
| Security objective | Property that must be maintained for the system to fulfill its purpose | Only an authorized principal can read tickets and files |
| Threat actor | Principal capable of performing actions contrary to the objective | External actor, legitimate user abusing privileges, compromised account |
| Threat or threat scenario | Event or sequence of actions that can harm an asset | Swapping a file ID to retrieve another tenant's file |
| Weakness | Condition that enables a scenario to materialize | The download path checks only file existence, not ownership relationship |
| Risk | Likelihood and impact of a scenario against an objective, along with assessment uncertainty | Customer documents across multiple tenants could be disclosed via the download path |
| Control | Measure that reduces likelihood, impact, or supports handling | Object-level authorization, service scope limits, logging, and revocation |
| Evidence | Information confirming the scope within which a control is effective | Cross-tenant testing, storage repository configuration, access events |

A threat can be identified before it is known for certain whether a weakness exists in code. The team can anticipate from the design that a download path might omit authorization checks and establish requirements to prevent it from the outset.

One weakness can also participate in multiple scenarios. An overly privileged service account may lead to data disclosure, modification, or deletion depending on how it is abused. Therefore, a list of vulnerabilities should not completely replace analyzing objectives and consequences.

Operational mistakes and unintended events can also violate security properties, such as restoring an outdated permission state or accidentally deleting a key needed for decryption. When modeling these, clearly state the event source instead of describing every failure as deliberate attacker behavior.

## 3. Guiding Questions for the Activity

### 3.1. What Is the System Doing and What Needs Protection?

Define the purpose, assets, principals, functions, and scope boundaries. A model for a file-download flow needs to identify which ticket a file belongs to, which tenant it belongs to, who is permitted to read it, where the data resides, and which paths deliver the content to recipients.

Objectives should be specific enough to recognize violations. "The system is secure" is too broad; "user A cannot read B's content without authorization" provides a much better basis for analysis and testing.

### 3.2. What Can Go Wrong?

Consider behaviors by external parties, authenticated but under-privileged users, administrators, services, and dependencies. Test changing the order, values, state, identity, and timing of valid flows.

For instance, do not only ask who can download a file right after creation, but also ask whether permissions can change while a processing job runs, whether the file remains accessible via an old link, and whether a cache could return content to another principal.

### 3.3. How Will the Scenarios Be Handled?

For each scenario requiring handling, choose an appropriate option: change the design to eliminate a dangerous path, add controls, reduce scope, or make a decision on residual risk with proper authority. Explicitly state which part of the scenario the measure addresses.

Adding logging helps investigation but does not by itself prevent a file from being returned without authorization. Transport encryption protects data in transit but does not by itself verify that the recipient is allowed to read the content. The relationship between threat and control must be articulated specifically.

### 3.4. Is There Enough Basis to Believe the Approach Meets the Objectives?

Identify required evidence: design reviews, positive and negative tests, configuration checks, dependency failure tests, or recovery drills. State gaps and limitations of the conclusions.

Finding no defects in a single test run does not prove that no threats exist. Conclusions must be tied to scope, version, assumptions, and depth of verification.

## 4. What Components Must the Model Describe?

### 4.1. Assets and Data Classification

Do not merely list database tables. Identify valuable content, privileges, and relationships, for example:

- Ticket content and attachments may contain non-public information.
- Account–tenant–role relationships determine who can read or modify data.
- User and service credentials can grant indirect access.
- File-processing status determines which content can be served.
- Logs and recovery backups support investigation or operational restoration.

Data classification indicates confidentiality requirements and handling conditions. Integrity and availability must be evaluated separately: a non-confidential configuration field can still cause major impact if modified.

### 4.2. Actors, Processes, Data Stores, and Flows

A data flow model typically uses the following components:

| Component | What It Represents |
|---|---|
| External entity or system | Browser, partner, identity provider, or operator |
| Process | API, business service, background worker, and administrative service |
| Data store | Database, file store, queue, cache, logs, and backups |
| Data flow | Request, response, message, file, event, and recovery data |
| Trust boundary | Point where trust basis, control authority, identity, or ownership domain changes |

Each flow should specify direction, data type, and protective conditions to examine. An arrow saying "API calls internal service" does not show which identity is used, which data the caller controls, or which permissions are enforced.

### 4.3. Trust Boundaries Are Not Only Network Perimeters

A boundary can exist between a browser and an API, between two service accounts, between tenants A and B inside the same database, or between user-supplied data and a file parser.

At each boundary, ask:

1. Which identity is being trusted and how is it verified?
2. Which fields are controlled by the less-trusted party?
3. Where and on which object is authorization checked?
4. What is the behavior if data is invalid, replayed, delayed, or missing?
5. If a component is compromised, how far does the impact reach?

A component residing on an internal network is not sufficient reason to trust all data it sends. Internal messages may originate from unverified input or be sent by an overly privileged identity.

## 5. Example Model for a Multi-Tenant Support Portal

### 5.1. Scope and Valid Flow

The illustrative scope covers ticket creation, file upload, file processing, and download. Users may access only resources permitted within their tenant; support staff have separately granted scope. Billing details and unrelated features are outside this example.

```mermaid
flowchart LR
    U[User browser] -->|Session, requests, and file| A[Support portal API]
    I[Identity provider] -->|Identity verification data| A
    A -->|Tickets, permissions, and file links| D[(Business store)]
    A -->|Untrusted file content| S[(Private file store)]
    A -->|Scoped processing job| Q[(Queue)]
    Q --> W[File-processing worker]
    W -->|Read file within scope| S
    W -->|Processing result and status| D
    A -->|Read file after permission and status check| S
    A -->|Authorized content| U
    A --> L[(Audit log)]
    W --> L
```

The diagram is a functional model; it does not by itself prove that controls exist. For instance, the arrow "after permission check" represents a condition that must be implemented and verified.

Key boundaries include browser–API, identity provider–application, API–worker, file store–downloader, and the logical boundary between tenants. File input remains untrusted even when it comes from a signed-in user.

### 5.2. Explicitly Recording Assumptions That Must Be Verified

| Design Assumption | Required Evidence or Open Question |
|---|---|
| Identity is properly verified before business processing | Check verification mechanism, lifetime, usage context, and behavior when proof is missing |
| Files cannot be downloaded directly outside authorized flows | Check storage permissions, URLs, legacy APIs, and distribution paths |
| Worker processes only assigned resources | Check service identity, job origin, references, and storage permissions |
| Tenant permissions may change during ticket lifecycle | Define re-check timing and effect on pending jobs |
| Processing status cannot be altered by the uploader | Check update permissions, result source, and state transitions |
| Logs and backups do not create extra data-read paths | Check field sets, permissions, and retention of secondary stores |

An assumption with significant impact that has not yet been verified must be recorded as a gap, not counted as an active control. If this scope is still insufficiently clear, the relevant flow can be modeled in greater detail rather than expanding the entire system at once.

## 6. Structured Threat Identification

### 6.1. Following Flows and State Transitions

At each step, walk through questions such as:

- What if the sender is unauthenticated, uses another identity, or holds only low privileges?
- What if an object ID, tenant, path, or reference is altered?
- What if a request is replayed, processed twice, or arrives out of order?
- What if permissions change between creation, processing, and download?
- What if input is oversized, malformed, or causes the parser to consume excessive resources?
- What if a dependency stops responding, data is missing, or evidence logging fails?
- What if an operator or an overly privileged service is compromised?

These questions help uncover threats at component boundaries, where people often assume "the previous step already checked it." They also help examine rare flows such as account recovery, customer support, job cancellation, and backup restoration.

### 6.2. Using STRIDE as a Supporting Question Set

STRIDE is a categorization approach for prompting threat discovery. The categories below support structured review; they are not a checklist guaranteeing coverage of every issue.

| Category | Guiding Question | Example in the Model |
|---|---|---|
| **Spoofing** | Can an actor make the system believe they are another user or service? | Using identity proof in the wrong context or forging a worker result |
| **Tampering** | Can data, messages, or state be altered without authorization? | Modifying tenant ID in a job or altering file status |
| **Repudiation** | Is there reliable evidence to attribute an action and outcome to a principal? | Changing permissions without an event, or the actor can alter logs |
| **Information disclosure** | Can data reach unauthorized persons or places? | Downloading another tenant's file or logging ticket content into monitoring tools |
| **Denial of service** | Can resources be exhausted or legitimate users blocked from functionality? | Small file with expensive processing, flood of jobs, or shared dependency disruption |
| **Elevation of privilege** | Can a principal perform actions exceeding initial privileges? | Regular user assigning themselves a support role, or worker having permissions to edit all records |

One scenario can span multiple categories. Impersonating a service and then altering file status can involve both spoofing and tampering. The goal is to understand the harm path, not force every scenario into a single box.

Regarding repudiation, logs are only valuable within the limits of source trustworthiness, identity, time, and evidence protection. Having logs does not by itself prove absolute accountability for every action.

STRIDE also does not replace reviewing data-processing purposes, behavioral linkability, or business-process abuse. A feature that collects excessive data can cause impact even if every technical request follows valid flows.

### 6.3. Decomposing Actor Objectives

For a large scenario, the team can decompose the ways to reach the same objective. For example, to read an unauthorized file, an actor might find an unchecked download path, obtain credentials, or abuse an overly privileged service.

When using attack trees, distinguish **OR** branches—requiring only one successful path—from **AND** branches—requiring all conditions together. Drawing a tree does not assign probabilities to branches; do not arbitrarily add or multiply estimates without evaluating dependencies.

Small models do not require multiple techniques. Choose an approach that helps the team understand and make decisions, then add detail for scenarios with high impact or high uncertainty.

## 7. Documenting Concrete Threat Scenarios

### 7.1. Elements of a Threat Record

A record should include an ID, asset, principal, initial conditions, processing path, behavior contrary to objective, impact, current controls, and unknowns. Once handling is decided, add requirements, owner, and acceptance evidence.

Illustrative example:

```yaml
threat_id: TM-01
title: cross_tenant_attachment_download
asset: ticket_attachment_content
actor: authenticated_user_from_another_tenant
precondition:
  - actor_can_call_attachment_download_api
  - actor_has_an_attachment_reference
scenario: server_returns_file_without_checking_ticket_and_tenant_authorization
impact:
  - disclosure_of_customer_documents
  - loss_of_confidence_in_tenant_isolation
current_control_status: requires_validation
required_behavior:
  - verify_current_access_to_parent_ticket
  - verify_attachment_belongs_to_authorized_ticket
  - prevent_uncontrolled_direct_storage_download
requirements:
  - TMR-02
  - TMR-03
acceptance_evidence:
  - cross_tenant_negative_tests
  - parent_ticket_and_attachment_mismatch_tests
  - storage_access_configuration_review
owner_role: ticket_platform_owner
```

This is a sample record, not evidence that a real system has or lacks a defect. Keeping control status as requiring validation separates threat hypotheses from verified findings.

Unpredictable references can reduce some enumeration methods, but must not be used to skip authorization checks when the requirement is that only authorized users may download. Assume references can appear in history, shared links, or operational paths relevant to the model under examination.

### 7.2. Initial Threat List for the Example

| ID | Scenario | Primary Consequence | Handling Direction |
|---|---|---|---|
| TM-01 | User swaps reference to download file from another tenant or another ticket | Content disclosure | Object- and relationship-based authorization, storage and download path controls |
| TM-02 | API accepts identity proof with wrong context or invalid status | Spoofing and unauthorized access | Verify identity per contract and deny when basis is missing |
| TM-03 | Job or worker result is spoofed or has references altered | Reading wrong file, altering status incorrectly, or opening distribution path | Verify service identity, job origin, scope, and state transitions |
| TM-04 | File or flood of requests exhausts processing resources | Service disruption and impact on other tenants | Limits by actual bytes, processing budget, concurrency, and failure behavior |
| TM-05 | Permission changes or file processing lack evidence, or evidence is altered | Unable to investigate or incorrect conclusions | Events with provenance, correlation, and integrity-protected store |
| TM-06 | Support staff or compromised account expands scope | Privilege escalation and multi-customer access | Restrict privileged actions, require appropriate verification, and enforce scope checks |
| TM-07 | Restoring an old backup revives revoked permissions or files | Re-granting access, serving data under invalid conditions | Restore state consistently and re-apply effective decisions |

This list is a starting point for the example scope. For a real design, add scenarios arising from content types, third parties, sharing mechanisms, data presentation, and actual administrative operations.

## 8. Assessing Risk and Selecting Treatment

Not all threats share the same priority. Consider:

1. **Impact:** data type, number of tenants, opened privileges, and recoverability.
2. **Likelihood:** who can reach it, required privileges, exploitation conditions, and existing controls.
3. **Uncertainty:** which assumptions remain unverified, which paths lack models or evidence.
4. **Decision bounds:** mandatory conditions, risk appetite, and acceptance authority.

For example, TM-01 may require only a regular account yet affect another tenant's data; that matters more than the download path sitting behind a login screen. TM-04 can have wide blast radius if multiple tenants share a queue without fair-use limits.

Qualitative scales or quantitative models may be used when suitable data exists. Preserve the meaning of the scale and do not turn ordinal scores into probabilities or real loss figures. A case with impact exceeding tolerance should not be masked by an average score across multiple attributes.

Treatment options include redesigning to eliminate the risk path, reducing likelihood or impact with controls, narrowing exposure scope, or accepting residual risk with proper authority. Outsourcing to another provider may shift work allocation and part of the impact, but dependency risk to the system still requires assessment.

Separate current risk from target risk expected after an incomplete plan. Do not close a threat merely because a code-fix ticket was assigned or a tool was chosen.

## 9. Translating Threats into Security Requirements

A verifiable requirement must state the actor, asset, mandatory behavior, conditions, limits, and failure outcome. The thresholds below belong to a **hypothetical project** to illustrate measurability, not universal values.

| ID | Requirement | Linked Threat and Acceptance Evidence |
|---|---|---|
| TMR-01 | Before business access, the API must verify identity proof against approved issuer, lifetime, and usage context; invalid or unverifiable proof must not grant access. | TM-02: test missing proof, wrong context, expired proof, and verification dependency failure; no unauthorized data returned. |
| TMR-02 | Each download must check current permission on the ticket, tenant, and file–ticket relationship; caller-supplied reference fields do not establish authorization by themselves. | TM-01: swap user, tenant, ticket, and file; no unauthorized content returned, no unauthorized state modification. |
| TMR-03 | Storage and file delivery paths must prevent downloads outside policy; direct URLs, legacy APIs, or auxiliary attachments must not bypass chosen conditions. | TM-01: inspect storage permissions, download paths, and linking mechanisms; knowing a reference is insufficient to read content. |
| TMR-04 | Workers must accept jobs only from authorized principals and validate resource scope; altering references must not grant read or write access outside the assigned job. | TM-03: test jobs from wrong source, wrong tenant, and wrong object; no out-of-scope resource processed or updated. |
| TMR-05 | Only authorized processing services may update corresponding results; results must bind to the exact file and version, disallowing invalid state transitions. | TM-03: forge results, replay stale results, swap versions, and send concurrently; serving state not opened outside conditions. |
| TMR-06 | The illustrative flow limits files to 20 MiB by actual received bytes; each processing job is capped at 30 seconds and 256 MiB memory via designed enforcement mechanisms; exceeding limits must terminate cleanly. | TM-04: test over-limit payloads, falsified sizes, and expensive inputs; files not served before conditions are met, other workers not halted beyond expected scope. |
| TMR-07 | Permission changes, privileged support actions, and file status changes must generate audit events recording actor, scope, action, outcome, timestamp, and correlation ID; reaching the audit store within 5 minutes. | TM-05, TM-06: reconcile operations against events, measure latency, test collection failures, and verify edit/delete permissions on evidence. |
| TMR-08 | Logs, traces, and error messages must not contain credentials, keys, or plaintext ticket and file contents; operational store read access must be purpose-bound. | TM-05 and secondary disclosure risks: use canary test data across success, denial, and dependency-failure paths. |
| TMR-09 | Privileged support actions must check role, tenant scope, and approved verification level; users must not elevate roles through standard update fields. | TM-06: attempt modifying role field, calling APIs directly, and using valid role on wrong tenant; no out-of-scope privilege granted. |
| TMR-10 | Under an approved active-store loss scenario, functionality must recover within 60 minutes with a maximum data-loss window of 15 minutes; revocations occurring after the backup must be re-applied before serving affected resources. | TM-07: run recovery drills checking data, permissions, keys, and revoked files; do not measure only when the database starts. |
| TMR-11 | Storage quotas, concurrent job limits, and load-shedding policies must be defined per tenant and system-wide; hitting limits must not auto-grant access or skip required processing steps. | TM-04: generate load within approved test scope, verify limits and ability to serve other tenants against chosen targets. |

MiB equals 1,048,576 bytes. Processing limits in TMR-06 are meaningful only if measurement points, enforcement mechanisms, handling of terminated jobs, and cluster-wide limits are specified. Many small jobs can still cause overload, so per-file limits must accompany TMR-11.

The 60-minute target in TMR-10 is the **RTO**, recovery time objective for the scenario. The 15-minute maximum data-loss window is the **RPO**, recovery point objective. A backup schedule alone does not prove compliance if data and required dependencies cannot be restored.

A file that passes format checks or one parser is still not unconditionally safe. The model must account for where content is opened, parsed, or rendered, along with corresponding controls. Processing status is meaningful only under the specified conditions.

## 10. Verifying from Scenario to Evidence

### 10.1. Building Positive and Negative Cases

For TM-01, testing only that a user can download their own file is insufficient. Unauthorized combinations and changing states must also be tested.

| Case | Expectation |
|---|---|
| User has permission to read ticket and file belongs to that ticket | Receives exact content under permitted status conditions |
| User A submits a file ID belonging to tenant B | Does not receive B's content; response reveals nothing beyond error contract |
| User may read ticket P but attaches file reference of unauthorized ticket Q | Does not receive Q's content even though each reference individually has valid format |
| Permission is revoked before next download | Enforces current permission policy per defined deadline and update mechanism |
| File version is replaced after processing result exists | Does not use old version's result to authorize serving the new version |
| User calls storage or legacy API directly | No download path outside chosen policy |
| Authorization service fails or ticket–file link is missing | Denies or waits per specified behavior, never defaults to allow |

If policy permits time-limited download links, model the capability of the link: what anyone holding the link can do, whether it can be shared, and what happens when underlying permissions are revoked. Never assume a link both acts as a bearer capability and always reflects current permissions unless the design includes a mechanism to enforce that.

Tests must inspect content and side effects, not just response codes. A request that returns an error after already writing an invalid state or creating an out-of-scope file still violates the objective.

### 10.2. Evidence Does Not Reside Solely in Application Code

A model may show the API checks permissions properly while public read access on the file store still leaves a disclosure path. Therefore, evidence may need to include:

- Test results for access paths and state transitions.
- Permission reviews for users, workers, operational accounts, and recovery identities.
- Configuration of storage, queues, caches, and delivery channels.
- Dependency failure tests, concurrency tests, and scenario-based recovery drills.
- Reconciliation of business events against audit evidence and missing-event detection.

Each piece of evidence must state scope, version, configuration, and limitations. If the model describes a target architecture while the actual implementation lacks the corresponding check, explicitly document that gap.

### 10.3. Determining When a Threat Is Addressed

A useful tracking status scheme distinguishes:

1. **Identified:** scenario recorded, insufficient assessment or evidence.
2. **Planned:** requirements, owner, and plan defined; control may not yet be implemented.
3. **Implemented:** mechanism exists within defined scope; needs or is undergoing verification.
4. **Verified:** evidence confirms conditions are met within stated scope.
5. **Residual risk decided:** authorized party confirms treatment or acceptance, with conditions and expiration if needed.

Status names can vary by project process. What matters is not equating "a ticket exists" with "effective control exists," or "tests passed" with "zero remaining risk."

If residual risk is accepted, the record must state rationale, scope, decision maker, compensating controls if any, and review triggers. Model authors or developers do not implicitly hold authority to accept every organizational impact.

## 11. How Threat Modeling Differs from Other Security Activities

| Activity | Primary Question | Relationship to Threat Modeling |
|---|---|---|
| Asset and data classification | What has value and which properties need protection? | Provides inputs to understand impact and prioritize |
| Risk assessment | What are likelihood, impact, and tolerance of scenarios? | Helps prioritize and decide treatment for identified threats |
| Code review | Does implementation have wrong conditions or missing checks? | Verifies specific mechanisms and feeds new code-level threats back |
| Automated scanning | Are known bug patterns or misconfigurations detected by tools? | Provides evidence and findings, without full business-logic understanding |
| Security and penetration testing | Can behavior contrary to objectives be triggered in test scope? | Validates hypotheses, finds unmodeled paths, and updates assessments |
| Monitoring and response | What is occurring, and how can it be detected and contained? | Supplies real-world data on control effectiveness and model assumptions |

Threat modeling does not require waiting for all code to exist before starting. It is possible to spot from the design that a worker is overly privileged or a download path lacks a permission boundary.

Conversely, a design model does not replace implementation verification. A condition drawn on a diagram can still be omitted in the API, misconfigured, or bypassed during error states.

These activities complement each other through the traceability chain. Testing findings can reveal new threats; updating the model then expands test coverage and requirements.

## 12. Execution Across the Development Lifecycle

### 12.1. Starting with Scope Sufficient for Decisions

A working session can focus on a single feature or well-bounded change. Before the discussion, prepare objectives, a sufficiently detailed diagram, assets, principals, and open questions.

During the session, the team walks through the valid flow, identifies boundaries and assumptions, looks for behaviors contrary to objectives, and records decisions or questions needing verification. Outcomes must assign owners and completion criteria for each significant issue.

You do not need to model every line of code on one diagram. You can maintain a context diagram for major relationships and detailed models for high-impact paths such as administration, data downloads, or recovery.

### 12.2. Role Coordination

| Role | Key Contribution |
|---|---|
| Product or business owner | Objectives, consequences, thresholds, and risk-decision authority |
| Architects and developers | Actual flows, permission mechanisms, state, dependencies, and design options |
| Testers | Negative cases, boundary conditions, evidence, and verifiable gaps |
| Operations | Configuration, service accounts, logs, secondary stores, incidents, and recoverability |
| Security practitioners | Threat questions, analysis methods, control effectiveness, and assessment depth |

No single role knows every way a system is used and operated. Cross-functional participation helps surface support paths or background jobs that initial design diagrams might miss.

### 12.3. Updating on Change Triggers

Review the model when:

- Adding APIs, integrators, direct download flows, or background jobs.
- Changing data types, volume, retention, or linkability.
- Changing authentication, authorization, sharing, or multi-tenancy models.
- Changing service permissions, key storage, file stores, caches, or recovery methods.
- An incident, test finding, or evidence contradicts an assumption.
- Expanding service scope significantly increases the impact of the same defect.

A minor UI tweak may barely affect the model. A seemingly small change like adding a direct download URL can introduce a new authorization boundary. Update effort should match model impact, not just lines of code changed.

## 13. Common Mistakes

| Mistake | Consequence | How to Clarify |
|---|---|---|
| Drawing only component diagrams | Unclear what can go wrong or how to handle it | Attach assets, flows, boundaries, scenarios, and decisions |
| Listing only attack-type names | Does not identify affected resources, conditions, or consequences | Write concrete principal behaviors against a flow or state |
| Considering only unauthenticated outsiders | Misses legitimate-account abuse, insiders, and compromised services | Include authenticated but under-privileged principals |
| Trusting everything on the internal network | Unverified inputs or broad privileges cross multiple steps unchecked | Identify trust basis and validate at each relevant boundary |
| Claiming "authentication is present" solves all threats | Valid users can still read wrong objects or escalate privileges | Separate authentication, authorization, state, and resource limits |
| Using logging instead of preventive controls | Investigation happens only after data is exposed | Specify exact roles of prevention, detection, response, and recovery |
| Modeling only the desired architecture | Current risk is underestimated | Separate controls backed by evidence from target plans |
| Closing threats once fix tickets are created | Unknown whether control works or what risk remains | Track through evidence and authorized decisions |
| Failing to update after changes | New assumptions and access paths go unexamined | Tie review triggers to change and release workflows |

## 14. Minimum Deliverable Outputs

After a well-scoped threat modeling activity, the team should have:

1. **Scope and objectives:** features, assets, properties to protect, and out-of-scope items.
2. **System model:** actors, processes, stores, data flows, and trust boundaries.
3. **Assumptions and gaps:** verified items, unknowns, and owners responsible for clarification.
4. **Scenario list:** actor, preconditions, harm path, consequences, and risk assessment.
5. **Treatment decisions:** controls, design changes, scope reductions, or residual risk decisions.
6. **Requirements and evidence:** acceptance criteria, test scope, configurations to verify, and operational telemetry to observe.
7. **Maintenance mechanism:** owner, version, handling status, and triggers requiring re-review.

Threat modeling turns general information-security concerns into concrete scenarios with assets, conditions, and consequences. When each scenario is linked to requirements, architecture, and evidence, the development team can verify design and implementation against clear objectives throughout the system lifecycle.
