# Software Assets

## 1. Lesson Objectives

In the **Asset Classification** chapter, software assets are targets that must be identified before specifying security requirements. An application does not consist solely of source code: it also depends on libraries, build tools, deployment configurations, release artifacts, and running components. Missing one link can leave protection requirements covering only the runtime application while leaving paths to introduce code into the system unprotected.

This lesson explains how to:

- Define boundaries of a software asset and build an inventory with accountable owners.
- Classify by confidentiality, integrity, availability needs, and blast radius.
- Link assets to threat models, architectural decisions, and security requirements.
- Write test criteria and acceptance evidence for each requirement.
- Maintain classification results as software evolves across the development lifecycle.

Classification levels, lifetimes, and quantitative thresholds in this lesson are **illustrative conventions for a hypothetical system**. When applying them, teams must choose values based on risk assessment and operational needs of the specific system.

## 2. What Is a Software Asset?

**Software assets** are code, components, or software products of value to an organization that must be managed and protected throughout their lifecycle. Value can stem from business functionality, intellectual property in source code, execution permissions, ability to control infrastructure, or serving as a foundation for other software.

Examples:

| Category | Example Assets | Why Protect? |
|---|---|---|
| Organization-developed code | Payment service source code, mobile apps, admin scripts | Contains business logic; unauthorized edits can introduce backdoors or corrupt transactions |
| Reusable components | Authentication libraries, direct and transitive dependency packages | A tampered or vulnerable component can affect many applications |
| Build artifacts | JAR files, installer packages, container images | Actual inputs to deployment and execution activities |
| Development-supporting software | Build plugins, compilers, code generators | Can tamper with releases even when application source code is unchanged |
| Deployment-control code | Pipelines-as-code, manifests, charts, infrastructure-as-code | Determines which software runs where and with what permissions |
| Running software | Running service versions, monitoring agents, cluster controllers | Where execution privileges and attack surfaces become real |
| External products | Commercial software, vendor-operated components | Depends on vendor maintenance, patching, recovery, and commitments |

An outsourced service does not necessarily provide source code or build artifacts to customers. In that case, the inventory still must record the product used, owner of the vendor relationship, integration scope, and collectable assurance evidence. Organizations are not required to directly control layers that contracts and delivery models disallow.

### 2.1. Distinguishing Software from Related Assets

Software frequently links to many other asset types:

- A service's source code is a software asset; customer profiles processed by the service are data assets.
- Deployment config files may fall under software management scope; passwords inside them remain secrets requiring separate identification and protection.
- A pipeline is a software or control-configuration asset; the identity the pipeline uses to release is an identity and access-permission asset.
- A container image holds software; the host or platform running the image is an infrastructure asset.

These perspectives can intersect. The goal of classification is ensuring complete protection requirements, not forcing every object into a single box and ignoring its relationships.

For example, identifying a pipeline as software is insufficient. The team must also know which secrets the pipeline can access, which artifact repositories it writes to, and which environments it deploys to.

### 2.2. Choosing Granularity Sufficient for Decision-Making

There is no need to create an independent asset for every function or file. Separate into distinct assets when objects differ significantly in at least one of:

- Owner or party accountable for operations.
- Trust boundaries and access permissions.
- Release cycle or patchability.
- Protection needs, compromise impact, or recovery approach.
- Reuse scope and number of affected systems.

For example, an authentication library shared across ten services should have its own record even if its code lives in the same repository as the services. Conversely, several internal utility classes sharing an owner and release lifecycle can be managed under one service asset.

## 3. Viewing Assets Along the Entire Path to Runtime

A common mistake is inventorying only source code repositories or lists of running applications. Trace the entire process turning code into executing software:

```mermaid
flowchart LR
    S["Source code and configuration"] --> B["Build process"]
    D["Libraries and tools"] --> B
    B --> A["Artifacts in release repository"]
    A --> G["Pre-deployment controls"]
    G --> R["Running software"]
    R --> O["Monitoring and recovery"]
    O --> S
```

Each arrow must answer three questions:

1. **Who or which component is allowed to advance to the next step?**
2. **What evidence confirms the right inputs and right release artifact?**
3. **If divergence is detected, how does the system block, alert, and recover?**

A protected code repository does not guarantee a valid build. If build tools, dependency sources, or release repositories are tampered with, malicious code can still appear in the final product.

Likewise, a verified build does not guarantee the running environment executes that exact build. Running versions must link back to release identifiers and corresponding provenance evidence.

## 4. Building an Asset Inventory Usable for Writing Requirements

An asset inventory must help teams answer questions about risk and accountability. Having only application names and contacts is usually insufficient.

| Field | Content to Record | Example |
|---|---|---|
| Stable identifier | Unique ID to link risks, requirements, and tests | SW-PAY-001 |
| Name and type | Function and asset form | Payment processing service; backend service |
| Owner | Role accountable for decisions and maintenance | Payment team |
| Scope and environment | What belongs to the asset; dev, test, or production | Payment processing API and workers in production |
| Technical references | Code repo, release repo, deployment identifier | Repository, package path, workload |
| Version and identification | Commit, package version, digest, or release ID | Approved commit bound to image digest |
| Provenance | In-house developed, third-party, open source | In-house; includes third-party libraries |
| Permissions and reachability | Execution rights, network access, identities used | Permitted to send requests to payment gateway |
| Dependencies | Required components or affected components | Payment SDK, authentication library |
| Relationship to data | Data categories processed and links to classification records | Transaction IDs, restricted customer info |
| Protection needs | Confidentiality, integrity, availability levels with rationale | C medium, I high, A high |
| Support lifecycle | Update capability, end-of-support date, replacement plan | Actively maintained; event-driven review |
| Requirements and evidence | Requirement IDs, tests, active exceptions | SR-SW-01, TC-SW-01 |
| Verification milestone | When and by whom the record was confirmed | Owner confirmed at review cycle |

### 4.1. Distinguishing Asset Inventory, Component Lists, and Operational State

Three information sources play distinct roles:

- **Asset inventory** answers what purpose the software serves, who owns it, and how strongly it needs protection.
- **Software bill of materials (SBOM)** describes the components inside a product or release.
- **Operational information** answers which version runs in which environment, with what configs and permissions.

An SBOM does not replace an asset inventory. It also does not prove software is secure, covers every component, or contains no malware. An SBOM's value depends on collection scope, accuracy, binding to releases, and freshness.

Component lists must cover direct dependencies, transitive dependencies, and conditional components. For tools existing only at build time, maintain separate profiles or appropriate SBOM scopes to avoid mistakenly assuming a product's component list covers the entire build environment.

### 4.2. Do Not Rely Solely on Version Names as Evidence

A tag like `latest` or name `payment-service-2.4` may not suffice to identify actual contents. When integrity verification is required, bind releases to concrete content identifiers, such as digests, along with corresponding provenance data.

A digest detects content differing from a known value. It does not prove that content is safe or released by an authorized person. If an attacker can alter both the build and the reference digest, plain comparison loses protective value.

## 5. Classifying Protection Needs Across Three Dimensions

Start with three dimensions:

- **Confidentiality (C):** impact if code, configs, or software contents are disclosed to unauthorized parties.
- **Integrity (I):** impact if software is altered without authorization, substituted, or executes wrong logic.
- **Availability (A):** impact if software cannot be built, released, used, or recovered when needed.

The table below shows an illustrative internal convention:

| Dimension | Low | Medium | High |
|---|---|---|---|
| C | Content approved for public release | Internal code or implementation details with restricted viewers | Disclosure causes major loss of proprietary IP or system defense capability |
| I | Divergence causes local impact, easily detected and restored | Divergence affects one process or user group | Divergence can lead to fraud, privilege escalation, or spread across multiple systems |
| A | Can tolerate disruption within business-acceptable window | Disruption significantly impacts a process with workarounds | Disruption halts critical functions and requires rapid recovery |

Levels must include **concrete rationale**. Writing "I high because altering permission-check logic could allow reading other users' transactions" is far more useful than "I high because this is an important service."

### 5.1. Do Not Infer Entire Protection Levels from Code Secrecy

An open-source library may have low C because its code is public, yet high I because many services trust its authentication outcomes.

An internal report-conversion tool may have medium C while having low A if processing may be delayed.

A release pipeline not directly serving end users can still have high I because it holds permissions to push code to production. A pipeline's A must be assessed against release and recovery windows rather than automatically copying the application's A.

### 5.2. Protection Needs Differ from Current Risk

Classification expresses **consequences to avoid and needed protection**. Risk also depends on threats, likelihood, exposure, vulnerabilities, and control effectiveness.

For example:

- A high-I service retains that protection need even after strong controls are in place; residual risk may drop.
- An internal-network-only component does not automatically carry low risk if it holds permissions to alter software system-wide.
- Do not downgrade classification merely because incident-detection tooling is not yet available.

Do not add C, I, and A levels into a single score and discard the original dimensions. Two assets with the same total score may require vastly different control sets.

## 6. Adding Context to Prioritize Requirements

C, I, and A must combine with architectural relationships and threat models:

| Factor | Questions to Answer | Implications for Requirements |
|---|---|---|
| Exposure | Does it accept inputs from the Internet or less-trusted parties? | Defines authentication, input validation, and usage-limit requirements |
| Execution permissions | Can it read secrets, sign releases, or edit infrastructure? | Restrict permissions, separate identities, and control changes |
| Blast radius | How many products depend on or deploy from this asset? | Prioritize protecting shared components and revocation capability |
| Trust boundaries | Which organization, vendor, or environment does code/build cross from? | Source verification, approvals, and ingestion conditions |
| Recoverability | Do known-good builds, dependency sources, and recovery guides exist? | Set recovery targets and real testing |
| Maintainability | Are patches and upgrade owners available? | Set support requirements, remediation SLAs, and replacement plans |
| Observability | Can running versions and changes be identified? | Add deployment trails and operational reconciliation |

Priority does not depend solely on user counts. A rarely seen build plugin holding permissions to read release credentials may create a more notable attack path than a widely used utility app.

## 7. Classification Example in a Payment System

Consider a hypothetical system containing a payment service, a shared authentication library, and a deployment pipeline.

| Asset | C | I | A | Primary Basis |
|---|---|---|---|---|
| Payment service source code | Medium | High | Medium | Internal code; logic changes can corrupt transactions; repo outage impacts maintenance and releases |
| Shared authentication library | Low if validly public | High | Medium | Code secrecy unnecessary yet must prevent tampering with identity and permission checks |
| Production release pipeline | Medium | High | High within defined recovery window | Holds release rights; must remain usable for emergency fixes |
| Payment artifact in release repo | Medium | High | High | Must preserve accurate content and retrieve known-good builds for recovery |
| Running payment service | Medium | High | High | Divergence impacts transaction accuracy; outage blocks business |

A software asset's C level does not replace classification of data processed by the service. If software can access sensitive data, that relationship must generate added requirements for access permissions and data protection even when source code is public.

Records in the table must link together: from running versions tracing back to builds, source code, and component sets. Without these links, when an issue arises in a library, teams struggle to determine which production versions require remediation.

## 8. Translating Classification into Security Requirements

A verifiable requirement should follow the structure:

> **Target + applicability condition + mandatory behavior + threshold or expected outcome + evidence collection method.**

For example, "protect critical source code" is insufficient. Clarify which asset, who may edit, conditions for accepting changes, and how enforcement is proven.

### 8.1. Traceability Chain from Asset to Tests

For asset `SW-PAY-001`:

1. **Goal:** run only approved payment software.
2. **Classification:** high I because unauthorized changes can corrupt transactions.
3. **Threat:** an account with write access to the release repo swaps the artifact after checks.
4. **Risk:** production executes code not belonging to an approved version.
5. **Architectural decision:** deploy by content identifier; reconcile against protected release records; separate build-creation and approval rights.
6. **Requirement:** block deployment when content digest or approval evidence mismatches.
7. **Test:** attempt deploying a modified artifact and confirm rejection.
8. **Evidence:** test results, denial events, and approved version record.

Recording only "high I" without subsequent steps fails to turn classification into actionable engineering inputs.

### 8.2. Illustrative Requirement Set

Values below are assumptions clarifying specification style and must be confirmed by owners prior to adoption.

| ID | Security Requirement | Acceptance Criteria and Evidence |
|---|---|---|
| SR-SW-01 | Every in-scope production service must have an asset ID, owner, running version, and release reference | Reconcile running service list from runtime platform against inventory; zero services missing required fields |
| SR-SW-02 | Users authorized to edit branch-protection policies or approve releases must use MFA; automated identities managed separately | Attempt action with user account failing criteria and confirm blocked; inspect config and auth events |
| SR-SW-03 | Changes to release branches of high-I assets must be approved by at least one authorized person distinct from the change author | Attempt self-approval, direct pushes, and unauthorized automated identities; all out-of-process paths blocked |
| SR-SW-04 | Production accepts only artifacts whose content digest matches an approved release record with valid provenance evidence per policy | Valid artifacts accepted; modified artifacts, missing evidence, wrong issuer, or unapproved versions rejected |
| SR-SW-05 | Every release must have a component record bound to the build digest, covering direct and transitive dependencies defined in product scope | Reconcile a deliberate sample of components against records; releases lacking mandatory records are blocked |
| SR-SW-06 | Upon receiving vulnerability disclosures affecting used components, owning teams must scope impact within 24 hours; issues triaged urgent must be mitigated or fixed within 72 hours of triage | Records show receipt timestamp, affected assets, triage rationale, remediation decision, and verification evidence |
| SR-SW-07 | The payment service runtime identity may access only resources listed in its permission policy; zero write access to code or release repos | Permitted business operations succeed; write attempts to those repos fail with proper audit trails |
| SR-SW-08 | Every change to release permissions, deployments, and control exceptions must emit audit events to a store the deployment identity cannot edit or delete | Events include actor, timestamp, action, asset, version, outcome, and correlation ID; edit/delete attempts by deployment identity rejected |
| SR-SW-09 | The payment service must restore to a known-good release within 30 minutes of an authorized party declaring recovery start | Drill in representative environment measured until minimum functional and security checks pass; record timestamps and outcomes |
| SR-SW-10 | Signing keys or release credentials suspected compromised must be invalidated per incident procedures and affected releases re-evaluated | Drill identifies keys, build scope, invalidation actions, and new trust conditions; artifacts using revoked evidence rejected per policy |

In SR-SW-03, emergency access paths—if present—must be specified separately: who may use them, activation conditions, privilege lifetime, mandatory evidence, and post-event review. Writing merely "except administrators" invites bypassing the requirement in the exact scenarios needing protection most.

In SR-SW-04, signatures have value only when verifying the right trusted principal, exact content, and key trust state. A valid signature does not prove code lacks vulnerabilities or that the build process was uncompromised.

### 8.3. Data Protection and Logging Requirements Must Accompany Software

Beyond requirements on code and builds themselves, software classification drives requirements on how it handles data:

- If a service reads access-restricted data, check permissions on actions and data objects—not merely whether the user is signed in.
- If a service handles secrets, specify provisioning and rotation; never embed secrets in source code, builds, or logs.
- If logs support investigation, define fields to record, retention, readers, and tamper detection.
- If log data must be masked or scrubbed, rules must apply across success paths, error paths, and diagnostic outputs.

For example, tests can send a rejected request containing a tagged synthetic secret and inspect in-scope log outputs to confirm the value is absent. Evidence must state the scope of logs inspected; a single test does not prove all execution paths are safe.

### 8.4. Software Recovery Does Not Equal Full System Recovery

Restoring a known-good build is only part of recovery. Services also depend on configurations, secrets, data, and compatible schema versions.

- Recovery time objectives must state clearly when measurement starts and ends.
- Acceptable data-loss targets must be specified alongside related data assets.
- Rollback procedures must address incompatible data or schema changes.
- Source code backups alone are insufficient if tools, dependencies, or permissions needed to rebuild and deploy runtime artifacts are missing.

Drills should include scenarios where the primary release repository is unavailable if that belongs to the threat model. Do not assume rapid rebuilding merely because source code survives.

## 9. Representing Classification Records and Requirement Links

Below is an **illustrative data example**, not a mandatory format for all organizations:

```yaml
assetId: SW-PAY-001
name: payment-service
assetType: application-service
ownerRole: payment-service-owner
environment: production

classification:
  confidentiality: medium
  integrity: high
  availability: high
  rationale:
    confidentiality: "Internal code and deployment configs require restricted access."
    integrity: "Unauthorized changes can corrupt transactions or bypass permissions."
    availability: "Outages block payment functionality."

relationships:
  sourceReference: "repository/payment-service"
  releaseReference: "release-record/PAY-2026-042"
  runtimeReference: "production/payment-service"
  dataAssetReferences:
    - DATA-TRANSACTION-001
  softwareDependencyReferences:
    - SW-AUTH-LIB-001

riskReferences:
  - RISK-UNAPPROVED-RELEASE
requirementReferences:
  - SR-SW-03
  - SR-SW-04
  - SR-SW-07
  - SR-SW-09
verificationReferences:
  - TC-CHANGE-APPROVAL
  - TC-RELEASE-INTEGRITY
  - TC-RUNTIME-PRIVILEGE
  - TC-RECOVERY
```

This record still requires release records storing specific commits, build digests, component lists, and approval evidence. The asset inventory keeps a stable ID; release records change per version. Linking this way avoids overwriting history when new versions ship.

Never store passwords, signing keys, or tokens in the inventory. Record only needed references to secret management systems and restrict who may view sensitive references.

## 10. Verifying Classification Coverage

To know whether an inventory is sufficient, reconcile against existing in-scope sources:

- Code repositories holding products under development.
- Package or image registries used for releases.
- Lists of applications and versions on runtime platforms.
- Pipeline configs, build tools, and deployment code.
- Procurement or external software integration records.

Reconciliation must check both directions:

1. Software running without an asset record.
2. Assets remaining in the inventory that were retired or lack an accountable party.

An illustrative metric:

> Owner coverage ratio = in-scope production services with verified owners / total production services discovered in the same scope and point in time.

The denominator must come from appropriate discovery sources rather than taking only items already in the inventory. If discovery scope is incomplete, record that limitation. A 100% metric from a list missing many services creates false assurance.

Additional metrics to track:

| Metric | Meaning | Interpretation Caveats |
|---|---|---|
| Unclassified asset count | Items lacking protection-need decisions | Track age of unhandled records |
| Traceable release ratio | Ability to link runtime, build, and source | State exact release set inspected |
| Unknown-provenance component count | Blind spots in the supply chain | Do not lump with known components carrying risks |
| Overdue exception count | Controls delayed past approved deadlines | Exceptions must have accountable owners and scope |
| Time to identify affected assets | Responsiveness when a component issue arises | Measure via real incidents or scripted drills |

## 11. Maintaining Classification Across the Development Lifecycle

Classification does not end after building an inventory once. Define update triggers and approvers.

| Event | What to Re-Examine |
|---|---|
| Creating a service or buying new software | Purpose, owner, scope, provenance, and initial classification |
| Adding Internet access paths | Exposure, authentication, authorization, and monitoring needs |
| Granting new pipeline or runtime rights | Blast radius, privilege separation, audit logging |
| Adding shared components | Dependent parties, update rules, and widespread incident handling |
| Changing vendors or package sources | Trust boundaries, provenance, and ingestion evidence |
| Changing features or processed data types | C, I, A impacts and related data protection requirements |
| Component reaches end-of-support | Maintenance risk, mitigations, replacement, or retirement |
| Vulnerability or incident discovered | Blast radius, inventory completeness, and missing requirements |
| Retirement | Revoking permissions, halting deploys, handling builds, retaining evidence |

Periodic reviews can combine with event-driven updates. Review cadence depends on criticality and rate of change; never use periodic reviews as an excuse to delay updates after a major change.

When requirements cannot yet be met, exceptions need affected asset and version, risk, compensating controls, approver, expiration, and closure criteria. Never lower classification levels to make an asset appear compliant.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Inventorying only internally written apps | Misses libraries, build tools, and third-party software | Inventory along the path from source to runtime |
| Public code means low across all dimensions | Ignores risk of tampering with shared component logic | Assess C, I, and A independently |
| Having an SBOM suffices to understand the asset | Lacks owners, purpose, and deployment state | Link SBOMs to asset inventories and ops records |
| Writing "high security" without rationale | Cannot derive requirements or tests | Tie classification levels to consequences and threat scenarios |
| Checking versions by package name only | Fails to detect substituted content under the same name | Use content digests and protected reference sources |
| Trusting every signed build | Accepts builds signed by wrong principals or untrusted keys | Verify issuer identity, trust policy, and key status |
| Testing only happy paths | Fails to prove ability to block unauthorized changes | Add tests for wrong permissions, tampered content, missing evidence, and revocation |
| Treating software rollback as full recovery | Service fails due to incompatible data or configs | Drill restoring required dependencies |
| Retaining retired assets with active permissions | Leaves unmonitored access paths behind | Tie retirement to permission revocation and inventory updates |

## 13. Applied Exercise

A build plugin is used by eight services. The plugin processes no customer data yet can read build job environment variables and alter image contents. Plugin code is public. All services currently store only the plugin version number without binding component lists to build digests.

Perform the following:

1. Determine whether the plugin should be managed as a dedicated asset and state why.
2. Propose C, I, and A levels with rationale; point out missing information.
3. State two threat scenarios involving the plugin.
4. Write two security requirements with acceptance criteria.
5. Identify evidence needed to locate affected releases.

### Self-Check Hints

- The plugin should have its own record because it is reused across multiple services and can tamper with the build process.
- Code C may be low if public release is authorized. I needs high priority because the plugin can corrupt artifacts across many services. A requires knowing whether trusted copies, fallback build options, and acceptable outage durations exist; facts are insufficient to conclude automatically.
- One threat is an attacker replacing the downloaded plugin package content. Another is an accepted plugin reading and exfiltrating build-environment secrets.
- The first requirement can mandate build jobs use only plugins whose content digest matches an approved record. Tests altering content under the same version number must cause the job to fail.
- The second requirement can restrict identities and secrets accessible to jobs using the plugin. Tests attempting to read an out-of-scope secret must fail; also inspect permissions of the job execution environment itself.
- Evidence must link plugin version and content to build runs, artifact digests, release records, and deployment environments. Searching version numbers in source code alone is insufficient to confirm impact scope.

## 14. Expected Deliverables After Learning

For a concrete piece of software, learners should produce:

1. An asset record with scope, owner, provenance, and dependencies.
2. C, I, and A classification with rationale and noted information gaps.
3. At least one traceability chain from asset to threat, risk, requirement, and test.
4. Observable acceptance criteria for change protection, operations, and recovery.
5. Rules for updating classification when permissions, features, dependencies, or support lifecycles change.

A valuable inventory helps answer: **which software needs protection, why, who is accountable, which requirements apply, and what evidence demonstrates those requirements are met**.
