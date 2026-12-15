# Infrastructure Assets

## 1. Lesson Objectives and Scope

Infrastructure assets are components providing compute, storage, connectivity, administration, and operational capabilities that a system needs to function. Examples include servers, virtual machines, container clusters, networks, name-resolution services, key management systems, backup stores, and corresponding control planes.

In the **Asset Classification** chapter of the security requirements module, the goal goes beyond naming devices. Results must answer:

- Which components support critical business functions and data?
- What impact results from loss of confidentiality, unauthorized modification, or outage?
- Who is accountable, who has permission to make changes, and what is the blast radius of those permissions?
- From those characteristics, which security requirements must be set and how are they verified?

This lesson focuses on turning infrastructure asset descriptions into inputs for specifying authentication, authorization, data protection, logging, and recovery. Timeframes, check intervals, and technical thresholds in examples are **illustrative scenario assumptions** that must be confirmed by business and operations owners prior to adoption.

After this lesson, you can create infrastructure asset profiles, classify by impact and blast radius, link to threat models, and write requirements with clear subjects, conditions, outcomes, and test criteria.

## 2. Properly Identifying Infrastructure Assets

### 2.1. Not Limited to Hardware

A physical server is an infrastructure asset, yet a routing configuration, DNS zone, or cloud admin account can also govern the security of the entire system. Inventorying only servers misses many points holding major control authority.

| Category | Example Assets | Security Questions to Ask |
|---|---|---|
| Compute | Physical servers, VMs, container nodes, function runtimes | Who can run code, swap machine images, or access the OS? |
| Network and connectivity | Routers, firewalls, virtual networks, load balancers, VPNs | Who can open access paths or redirect traffic destinations? |
| Name resolution and ingress | DNS zones, domain management accounts, reverse proxies | Who can redirect users or disrupt access? |
| Storage | Volumes, object storage, database storage layers | Who can read, modify, delete data, or alter access policies? |
| Identity and governance | Tenants, admin accounts, identity providers used for operations | Which permissions control multiple systems and how are they revoked? |
| Operational keys and secrets | Key management services, secret stores, certificate-issuance services | Who can retrieve secrets, edit key policies, or break decryption capability? |
| Deployment | Container image registries, build runners, deployment orchestrators | Who can introduce code or configurations into production? |
| Observability and evidence | Log collectors, log stores, alerting systems, time sync | Who can erase trails or prevent alerts from arriving? |
| Recovery | Backup stores, snapshots, config copies, recovery environments | After an operations account is compromised, what recovery paths remain? |
| Physical infrastructure | Racks, power, network gear, physical access controls | Who can physically approach, cut power, or directly tamper? |

One asset can belong to multiple categories. For example, a key management service supports data security while also being a dependency for application startup and backup restoration.

### 2.2. Distinguishing Assets, Data, and Deployment Mechanics

These three perspectives relate without replacing one another:

- **Infrastructure asset:** managed database cluster.
- **Information asset:** learner profiles and academic records stored inside that cluster.
- **Configuration and control permissions:** access policies, network connectivity, encryption keys, cluster admin accounts.

Sensitive data requires commensurate protection of underlying storage infrastructure. Conversely, a system storing no sensitive data can still be critical because it governs deployments or routes traffic.

For example, public DNS mainly serves public information. However, permission to edit records for the sign-in domain has high integrity requirements because altering destinations can affect all users.

### 2.3. Choosing Just-Enough Granularity

There is no need to create a manual assessment record for every container living a few minutes. You can use:

- Profiles for logical services, such as "production assignment processing cluster."
- Profiles for resource groups sharing purpose and policy, such as "node pool running learner tasks."
- Running-instance inventories to track specific hosts, nodes, or containers.

Separate profiles when components differ in owners, impact levels, trust boundaries, or administrative permissions. A runner authorized to deploy to production must be distinguished from a runner only executing tests on untrusted code.

## 3. Placing Assets in Business and Architectural Context

A resource name alone does not convey the full value needing protection. Start from a business function and trace its dependencies:

> Learner submits assignment → submission API → submission store → queue → grading cluster → results database.

Beyond the direct processing flow, record supporting dependencies:

- DNS helps users and services reach the right destination.
- Identity services authenticate users and operators.
- Secret stores and key management support data access.
- Deployment systems determine which application version runs.
- Logs and alerts enable incident detection and investigation.
- Backups and recovery configs support restoration after loss.

A simple diagram can represent both usage flows and administrative paths:

```mermaid
flowchart LR
    U[Learner] --> E[Ingress and DNS]
    E --> A[Submission API]
    A --> S[Submission store]
    A --> Q[Queue]
    Q --> G[Grading cluster]
    G --> D[Results database]
    O[Operator] --> I[Admin identity service]
    I --> C[Control plane]
    C --> A
    C --> S
    C --> G
    C --> D
    A --> L[Log store]
    G --> L
    D --> B[Backup store]
    K[Key management service] -. supports encryption .-> S
    K -. supports decryption .-> B
```

This diagram is a dependency map, not a detailed deployment model. For real assessments, add environments, network boundaries, admin accounts, and specific trust relationships.

A single component failure can halt multiple services simultaneously. Therefore, ask not only "whom does this asset serve" but also "which services jointly depend on this asset."

## 4. Minimum Asset Profile

A useful inventory must support security decisions. Lists of hostnames and IP addresses alone usually fall short.

| Field | Content to Record | Operational Value |
|---|---|---|
| Stable identifier | Logical asset ID, service name, resource ID | Links requirements, changes, and test evidence |
| Business function | Supported feature or workflow | Explains impact if the asset suffers an incident |
| Owner | Party accountable for purpose and impact level | Approves classification and accepts residual risks |
| Operations unit | Team executing configuration, monitoring, recovery | Identifies where controls are enforced and evidence provided |
| Environment | Development, testing, production; account or tenant | Avoids applying policies to wrong scope |
| Type and lifecycle | VM, managed service, ephemeral resource group | Determines discovery and inventory-update methods |
| Related data | Data categories processed, stored, or reachable | Derives data-security needs |
| Exposure surface | Internet, internal, partner, admin paths | Identifies access paths and trust boundaries |
| Control permissions | Admin roles, service identities, deployment rights | Evaluates escalation potential and blast radius |
| Dependencies | Network, DNS, keys, identity, power, other services | Identifies common points of failure and recovery order |
| Classification | Impact on confidentiality, integrity, availability; blast radius | Selects requirements and control strength |
| Recovery | Recovery objectives, restore sources, required dependencies | Designs and tests recovery |
| Evidence and updates | Discovery source, review date, config links | Proves inventory still reflects current state |

Owners are not necessarily those holding administrative accounts. For instance, the product team owns business impact while the platform team operates the storage cluster.

For vendor-managed services, clearly record which responsibilities belong to the vendor and which configurations belong to the organization. Never assume the vendor owns data authorization, network policies, retention, or recovery testing unless confirmed within service scope.

## 5. Multi-Dimensional Classification

### 5.1. Impact on Confidentiality, Integrity, and Availability

Three commonly used analysis attributes are:

- **Confidentiality:** consequences if content, configuration, or access permissions are disclosed.
- **Integrity:** consequences if resources, configurations, or processing outcomes are modified without authorization.
- **Availability:** consequences if resources cannot serve within a specified timeframe.

You can start with a qualitative scale like this and calibrate to organizational context:

| Impact Level | Illustrative Interpretation |
|---|---|
| Low | Local impact, simple workarounds exist, no exposure or corruption of critical information |
| Medium | Disrupts a user group or process, requires intervention to restore |
| High | Broad impact, sensitive data disclosure, wrong business outcomes, or exceeds confirmed disruption tolerance |

Do not use these descriptions to assign levels automatically. A "one-hour outage" may carry minor impact on a weekend yet be severe at the close of an exam period.

Every conclusion should have concrete rationale. For example:

> High integrity: unauthorized changes in the container registry could introduce unapproved code into the production grading service.

### 5.2. Data Sensitivity and Indirect Access Permissions

Do not inspect only data currently residing on an asset. Examine data the asset can reach via its existing permissions.

A task worker storing no long-term learner profiles yet holding a token able to read the entire submission store still carries high confidentiality impact. A runner storing no production data yet holding permission to update production applications still carries high integrity impact.

Do not place real secret values into asset inventories. Inventories need only reference the secret store, permission type, and usage scope; the inventory itself also needs appropriate access controls since it can expose system structure.

### 5.3. Blast Radius and Control Permissions

Blast radius is the set of assets, data, and functions that can be affected if a component or identity is compromised.

Indicators needing close examination include:

- One account able to edit policies across multiple environments.
- One identity system serving both application users and administrators.
- One pipeline able to deploy to multiple production services.
- One key shared across multiple data stores and backups.
- One network or DNS service serving multiple business domains.
- One account able to delete both active data and backups used for recovery.

Large blast radius justifies considering permission separation, scope restriction, and independent recovery paths.

### 5.4. Exposure Surface and Criticality Are Distinct Factors

Internet-accessible assets typically face more attack opportunities. However, internal-only assets can still be impacted via compromised accounts, breached admin workstations, or tampered deployment chains.

Record separately:

- **Impact level:** consequences if the asset is compromised.
- **Exposure:** access paths and conditions required for exploitation.
- **Risk:** result of evaluating a threat scenario, combining consequence and likelihood given existing controls.

Asset classification does not replace risk assessment. Two assets with equal impact may require different remediation priorities because their attack scenarios and current controls differ.

### 5.5. Replaceability and Recoverability

Recoverability assessment must examine both target state to restore and dependencies:

- Can the resource be rebuilt from version-controlled configuration?
- Which data cannot be regenerated?
- Are backups outside deletion permissions of routine operational accounts?
- When primary identity services fail, does a controlled recovery access path exist?
- Can required keys, secrets, and access permissions be restored?
- Do target resources have sufficient capacity, quotas, and connectivity?

**RPO** is the target for acceptable data-loss window, commonly expressed as a time span prior to an incident. **RTO** is the target time to restore service after disruption per agreed start and end checkpoints.

Having backups does not mean RPO or RTO is met. Test restores, inspect data, and measure timings against real service scope.

## 6. A Repeatable Classification Process

A process suited for development and operations teams consists of:

1. **Select business function and environment.** Define the scope under review, e.g., assignment submission in production.
2. **List assets and dependencies.** Include processing paths, admin paths, deployment services, observability, and recovery.
3. **Assign owner and operations unit.** Assets lacking clear accountability must be treated as governance gaps.
4. **Identify data and permissions.** Record both directly stored data and indirect access capabilities.
5. **Assess impact per attribute.** Document rationale, user scope, and sensitive timing windows.
6. **Record exposure, control permissions, and shared dependencies.** Identify where an incident can propagate across components.
7. **Link threat scenarios.** Define unauthorized actions, access paths, and consequences.
8. **Specify requirements and evidence.** Each requirement needs scope, test conditions, expected outcomes, and accountable owner.
9. **Confirm and update.** Owners confirm classification; implementation teams update upon relevant changes.

If information is insufficient, clearly record what is unknown, who will resolve it, and when verification is due. Never treat "no sensitive data observed yet" as evidence to assign a low level.

## 7. Example: Learning Platform Infrastructure

### 7.1. Context

A platform lets learners sign in, submit assignments, and view results. Submitted code executes in a grading environment. Hypothetical organizational assumptions:

- Academic results must be protected from unauthorized modification.
- Submissions must not be exposed to unauthorized parties.
- Learner-submitted code is treated as untrusted input.
- The submission service must recover within 60 minutes after incident declaration.
- Acceptable submission data loss must not exceed 15 minutes prior to the incident.
- The targets above apply within the scope of test scenarios defined by the organization.

The last two recovery targets must accompany measurement methods and covered incident scenarios; they do not prove the system handles every conceivable disaster.

### 7.2. Concise Classification Profile

The table below uses L = low, M = medium, H = high. Levels shown are conclusions for this example, not default labels for every system of the same kind.

| ID | Asset | Confidentiality | Integrity | Availability | Primary Rationale |
|---|---|---|---|---|---|
| AST-INF-01 | Production tenant and admin identities | H | H | H | Can alter permissions, networks, and resources across multiple services |
| AST-INF-02 | Image registry and deployment orchestrator | H | H | H | Holds deployment authority; tampering can release unauthorized code |
| AST-INF-03 | Grading cluster | H | H | H | Executes untrusted code, accesses submissions, and produces results |
| AST-INF-04 | Submission store | H | H | H | Stores private content and data required for grading |
| AST-INF-05 | Security log store | H | H | M | Holds operational details; altered evidence impairs investigation |
| AST-INF-06 | Backup store and related key service | H | H | H | Needed for recovery; key leak or loss destroys copy value |
| AST-INF-07 | DNS zone for learning portal | L | H | H | Public records, yet edit permissions can redirect or disrupt access |

Key takeaways:

- DNS has low confidentiality yet must not be treated as low importance.
- Grading clusters need separate permission analysis because they execute learner code.
- Backup stores must be examined alongside keys and recovery identities.
- Log stores may need a different availability level from submission services, yet buffering, lost-log alerting, and overflow behavior must be clearly specified.

## 8. Turning Classification into Threat Scenarios

A useful threat description should take the form:

> An actor performs an unauthorized action via an access path, affecting an asset and causing a defined consequence.

Examples:

| Risk ID | Scenario | Related Assets | Consequence to Prevent or Limit |
|---|---|---|---|
| R-INF-01 | Compromised operator account used to alter production permissions | AST-INF-01 | Expanded access, altering or deleting multiple resources |
| R-INF-02 | Submitted code accesses runtime credentials or management network | AST-INF-03 | Escaping grading boundary, impacting other services |
| R-INF-03 | Submission-store config privileges used to grant public access | AST-INF-04 | Bulk exposure of submissions |
| R-INF-04 | Compromised admin account deletes both active data and recovery copies | AST-INF-04, AST-INF-06 | No trustworthy restore source remains |
| R-INF-05 | Principal with deployment rights swaps running image with unapproved version | AST-INF-02, AST-INF-03 | Running unauthorized code and falsifying results |
| R-INF-06 | Attacker modifies or stops log forwarding after altering permissions | AST-INF-01, AST-INF-05 | Loss of evidence and delayed detection |

Classification indicates consequences to care about. Threat scenarios clarify what could happen. Security requirements define behaviors and conditions the system must enforce.

## 9. Specifying Verifiable Security Requirements

### 9.1. Requirement Writing Template

Use the following template:

> For [asset and environment], [subject or component] must [behavior or constraint] when [condition], achieving [measurable threshold or outcome]. Verify via [method] and retain [evidence].

A requirement should also include an ID, rationale, related risks, implementing unit, and result acceptor.

Saying "infrastructure must be secure and backed up" is insufficiently clear because it fails to state which permissions are restricted, which data is restored, or pass criteria.

### 9.2. Requirements for the Illustrative Scenario

**SEC-INF-01 — Administrative Authentication and Authorization**

For AST-INF-01 in production, interactive administrative access must use individual identities and multi-factor authentication. Elevated privileges must have scope, lifetime, and an approval trail; the maximum lifetime in this example is 60 minutes. Routine operational accounts must not edit backup-store protection policies.

- Related risks: R-INF-01, R-INF-04.
- Verification: attempt access with an account lacking the role, a session missing required auth factors, and expired privileges; all must be denied.
- Evidence: test results, permission-grant policy, and grant, usage, and revocation events.
- Machine identities require separate specifications for issuance, scope, and revocation; do not apply interactive MFA as a criterion for automated processes.
- Emergency accounts must have defined scope, credential custody, usage alerts, and post-use review.

**SEC-INF-02 — Constraining the Submission Execution Environment**

For AST-INF-03, grading tasks must not hold cluster-admin credentials or identities with production deployment rights. Task networking must permit only destinations approved for grading work; platform management endpoints and credential-metadata endpoints must be blocked unless the task has an approved need.

- Related risks: R-INF-02.
- Verification: from within the exact submission-execution context, attempt calling management APIs, reaching platform credential endpoints, and connecting to unlisted destinations; access requests must fail.
- Positive path check: tasks can still fetch assigned submissions and write results through authorized interfaces.
- Evidence: network policy, task-identity mapping, and test results for both permitted and prohibited access.
- This test scope proves the stated constraints; additionally evaluate execution-isolation mechanisms when the threat model includes escaping runtime boundaries.

**SEC-INF-03 — Protecting the Submission Store**

For AST-INF-04, anonymous access and public permissions at the store or object level must be prevented by governance policies. Processing identities may access only the submission scope required for their tasks. Data must be encrypted at rest and in transit across defined access paths; key-usage permissions must be role-governed.

- Related risks: R-INF-03 and out-of-scope access.
- Verification: unauthenticated access, accessing another group's submissions, and changing policy to public must all be rejected.
- Verify encryption status, transport config, and key-usage permissions separately; never infer "proper authorization" solely from enabling encryption.
- Evidence: effective configuration, permission test results, and denied-access events.

**SEC-INF-04 — Collecting and Protecting Administrative Logs**

Operations modifying permissions, network policies, submission-store configs, and backup policies for in-scope assets must emit events containing acting identity, timestamp, target asset, action, and outcome. Before/after change fields must be filtered to exclude secret values.

In the example, events must arrive in the central log store within 5 minutes. Teams making changes must not edit or delete collected logs. Loss of log streams must alert within 10 minutes via stream-check signals or an equivalent mechanism.

- Related risks: R-INF-06.
- Verification: perform one permitted change and one denied change; reconcile both events in the central store and measure latency.
- Test halting log forwarding in a test environment to confirm alerts still reach the receiver.
- Evidence: sample events with sensitive data masked, timing measurements, log-store access policies, and alert records.
- Retention, time sync, buffer capacity, and handling when the log store refuses data must be specified per operational need.

**SEC-INF-05 — Submission Recoverability**

For the submission service using AST-INF-04 and AST-INF-06, the recovery plan must achieve at most 15-minute RPO and 60-minute RTO in the agreed test scenario. RTO in the example is measured from incident declaration until submission and read-back functions meet acceptance criteria in the recovery environment.

Copies used to meet this goal must lie outside edit or delete permissions of routine production operational identities. Protection measures for copies and keys must span the designed copy-retention period.

- Related risks: R-INF-04.
- Verification: attempt deleting or disabling recovery sources with routine operational identities; operations must be rejected.
- Execute drills with timestamped synthetic data to determine the newest recoverable data point and measure the data-loss interval.
- Start the service in the recovery environment and verify submissions, read permissions, and new-submission ability; do not merely verify backup files exist.
- Evidence: drill logs, timestamps, integrity checks, permission test results, key accessibility, and list of restored dependencies.

**SEC-INF-06 — Deployment Change Controls**

For AST-INF-02, production may accept only deployments bound to an identified artifact version with documented procedural approval evidence. Identities used to execute submitted code must not edit the artifact registry, deployment configs, or approval policies.

- Related risks: R-INF-05.
- Verification: attempt deploying an unapproved artifact and editing deployment config using the task identity; both must be denied.
- Confirm the running version matches the approved version and record deployment events.
- Evidence: artifact identifier, approval decisions, control configurations, and deployment results.

These requirements illustrate phrasing; they do not cover every risk of a learning platform. Additional requirements must stem from real assets, dependencies, and threat scenarios.

## 10. Linking Assets, Architecture, and Tests

Every requirement should trace backward to its rationale and forward to enforcement points and verification evidence.

| Asset | Risk | Requirement | Architectural Enforcement Point | Primary Verification |
|---|---|---|---|---|
| AST-INF-01 | R-INF-01 | SEC-INF-01 | Identity service, admin privilege granter | Access lacking conditions or expired is rejected |
| AST-INF-03 | R-INF-02 | SEC-INF-02 | Task configuration, service identity, network policy | Test prohibited access paths and valid business flows |
| AST-INF-04 | R-INF-03 | SEC-INF-03 | Store policies, object permissions, encryption config | Anonymous access and public-policy edits are rejected |
| AST-INF-01, AST-INF-05 | R-INF-06 | SEC-INF-04 | Audit sources, forwarder, log store, alerting | Measure latency, test halting log sends, and test log tampering |
| AST-INF-04, AST-INF-06 | R-INF-04 | SEC-INF-05 | Backups, keys, recovery rights, target environment | End-to-end recovery drill and RPO/RTO measurement |
| AST-INF-02, AST-INF-03 | R-INF-05 | SEC-INF-06 | Artifact registry, approval flow, deployer | Unapproved artifacts cannot run in production |

One requirement may need multiple types of evidence:

- **Design check:** whether architecture has mechanisms to meet the requirement.
- **Effective configuration check:** whether mechanisms are enabled and properly scoped.
- **Behavioral test:** whether permitted actions succeed and prohibited actions fail.
- **Operational drill:** when components fail, whether operations detect and recover within set bounds.

Reading declared configs alone does not prove running state matches those configs. Testing only happy paths also does not prove access permissions are properly constrained.

## 11. Classification Across the Development Lifecycle

### 11.1. During Design

Design teams must identify high-control assets and shared dependencies early. Results may drive decisions to separate environments, separate admin roles, create independent recovery stores, or restrict networks for untrusted code.

Requirements should be set before choosing services if service characteristics directly impact compliance—for example, separating copy-deletion permissions or exporting admin logs.

### 11.2. During Build and Deployment

Resource identifiers and tags can support linking to inventories: service ID, environment, owner, and classification record. Tags attached to resources are merely identifying metadata; they do not enforce policies themselves.

For infrastructure-as-code, changes to networking, permissions, or storage must be reconciled against relevant requirements. Also check for drift between declarations and running states.

For ephemeral resources, configuration templates and root identities must be controlled, while spawned instances must be discovered rapidly enough to avoid inventory blind spots.

### 11.3. During Operations

Review classification upon changes such as:

- Adding sensitive data types.
- Moving resources from internal-only to Internet-exposed.
- Granting additional admin or data-access permissions.
- Sharing an asset across more services.
- Changing vendors, deployment regions, or operating models.
- Changing business goals or disruption tolerances.
- Incident discoveries showing larger blast radius than expected.

Periodic review cycles must be defined by the organization, yet never substitute for updating after impactful changes.

### 11.4. On Decommissioning

Retired assets can still leave behind data, snapshots, keys, service identities, DNS records, and access permissions.

Decommissioning requirements must specify:

- Which data must be retained per policy and which must be deleted.
- Which permissions, tokens, certificates, and connections must be revoked.
- Which DNS records or entry points must be removed to avoid pointing to uncontrolled resources.
- Which copies still exist, who manages them, and when they are deleted.
- Which evidence confirms completion.

Do not close records merely because the primary server was deleted.

## 12. Common Mistakes

| Mistake | Why It Causes Gaps | Remedy |
|---|---|---|
| Inventorying only servers | Misses identities, DNS, pipelines, keys, and copies | Trace data, admin, deployment, and recovery paths |
| Ranking by purchase price or hardware specs | Device cost does not reflect business impact | Use impact, data, control permissions, and dependencies |
| Treating internal assets as low risk | Ignores compromised accounts and lateral attacks from other components | Document trust boundaries and access paths |
| Assigning one generic level without rationale | Hides differences across confidentiality, integrity, and availability | Record each dimension and explain consequences |
| Assuming managed services are already fully secured | Misses organization-owned configurations and permissions | Define responsibilities per mechanism |
| Using same permissions for production and backups | One incident can destroy both system and recovery source | Separate permission scopes and test destructive actions |
| Proving only "backup succeeded" | Unknown whether data is usable and recovery is fast enough | Drill service recovery, inspect data, measure RPO/RTO |
| Writing "enable logging" | Unclear events, latency, edit permissions, and lost-log alerts | Specify content, collection flow, and verification |
| Letting inventories go stale | Requirements may bind to altered or defunct resources | Reconcile discovery sources and update on change |
| Downgrading levels when information is missing | Turns unknowns into safe conclusions | Record gaps and assign verification ownership |

## 13. Self-Practice Exercise

You manage an assignment submission service comprising an API, file store, file-scanning service, DNS, deployment pipeline, log store, and backups. The file-scanning service is operated by another team yet holds read permissions on input files.

Perform step by step:

1. Create a logical asset inventory specifying owners, environments, and operational units.
2. Draw dependency relationships, separating file-processing flows from admin and deployment flows.
3. Classify confidentiality, integrity, and availability for each asset; every level must carry rationale.
4. Identify one asset low in data sensitivity yet high in control authority.
5. Write three threat scenarios: unauthorized file access, tampering with deployment config, and destroying recovery sources.
6. Write at least one authentication/authorization requirement, one logging requirement, and one recovery requirement.
7. For each requirement, define the test, pass criteria, evidence, and acceptor.
8. Describe one change that would require re-classifying assets.

Self-check your results with these questions:

- Can someone else understand impact levels without asking what a resource name means?
- Are there known assets lacking an accountable owner?
- Were any indirect permissions overlooked because a resource does not persist data long-term?
- Do tests verify prohibited behaviors alongside valid behaviors?
- Does the recovery plan depend on the very accounts or keys that could be lost in an incident?
- Have thresholds been confirmed by the business or are they assumptions needing clarification?

## 14. Key Takeaways

Infrastructure assets encompass both serving capacity and system control authority. Identities, DNS, key vaults, pipelines, logs, and backups must be identified alongside compute, network, and storage resources.

Good classification describes consequences, related data, blast radius, and dependencies with concrete rationale. From there, development and operations teams can write measurable security requirements, tie them to architecture, and retain test evidence. Inventories and classifications must keep reflecting reality as the system evolves.
