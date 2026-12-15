# Policy Repository in PBAC: Versioned Governance, Verification, and Safe Deployment of Authorization Policies

A **policy repository** is where an organization manages the **definitions, versions, metadata, and change lifecycle** of access control policies in a **Policy-Based Access Control (PBAC)** system. Rather than letting each application write hard-to-audit permission conditions across scattered codebases, critical rules are placed into **governed policies** with accountable owners, approval workflows, testing, releases, and auditing.

A **policy repository is not automatically a decision engine**. It stores or distributes *rules*; components like the **Policy Decision Point (PDP)** evaluate rules against specific **subject, action, resource, and context** inputs, while the **Policy Enforcement Point (PEP)** enforces decisions. Likewise, **a repository does not replace an Identity Provider (IdP), SSO, SCIM, RBAC/ABAC, or HR systems**: those components supply identities, account status, attributes, granted entitlements, and authentication results so policies evaluate accurately.

This lesson belongs to the **PBAC** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. Its content aligns closely with **Joiner–Mover–Leaver (JML)** identity lifecycle management, from verification, account creation, and provisioning to role updates, review, and revocation. **Key point:** *Storing a policy accurately* does not guarantee *permissions are enforced accurately*. You must prove **which policy version is active, which data was used during evaluation, and that effective permissions in applications have converged** to avoid residual access.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the role of a **policy repository** in PBAC and distinguish it from **PAP, PDP, PEP, PIP, IAM/IGA, and directory/IdP**.
2. Design a policy structure with **identifier, owner, version, scope, status, effective window, rules, and approval evidence**.
3. Distinguish **source repository**, **published policy artifact**, **runtime policy store/cache**, and **policy decision log**.
4. Describe the pipeline **authoring → review → testing → approval → publishing → distribution → readback**.
5. Evaluate **GitOps/Policy-as-Code** versus centrally managed policy repositories.
6. Build tests for **PERMIT/DENY**, tenant isolation, SoD, exceptions, missing attributes, and stale data before release.
7. Handle **policy drift, eventual consistency, caching, rollback, and degraded mode** without inadvertently widening permissions.
8. Connect the policy repository to **Joiner–Mover–Leaver, IdP/SSO/SCIM, RBAC/ABAC, workloads, and service accounts**, along with residual access auditing.

## 2. PBAC and the policy repository: the problem to solve

In PBAC, access rights are decided by **policies** describing the conditions under which a subject can perform an action on a resource. Policies can leverage **roles (RBAC)**, **attributes (ABAC)**, resource relationships, authentication assurance, separation of duties, and additional controls.

Business example:

> Only Finance employees **with an active engagement**, assigned to the invoice's project, holding the `invoice_reader` role, and belonging to the right tenant may read invoices; export requests require separate permission and appropriate authentication assurance.

If this rule is manually copied across 12 services, those services can diverge in conditions, role names, contract expiries, or tenant checks. Policy changes become difficult to verify and easily miss an API.

A **policy repository** addresses these needs:

- **Centralized definition management:** each policy has a clear ID, scope, owner, and version.
- **Controlled reuse:** identical rules and concepts are deployed consistently across appropriate PEPs/PDPs.
- **Change control:** track who proposed, who approved, when it takes effect, and why.
- **Pre-deployment testing:** evaluate allow and deny scenarios ahead of time.
- **Distribution and reconciliation:** verify PDPs have received the exact policy.
- **Auditing:** trace an access decision back to the **actual policy version applied**.
- **Recovery:** revert to a justified safe version when a release introduces defects.

**Do not confuse:** dumping every policy into one giant file does not automatically create consistency. Proper **ownership boundaries, data types, combining rules, testing, and release processes** are essential.

## 3. Distinguishing components of a PBAC architecture

| Component | Responsibilities | Examples |
|---|---|---|
| **Policy repository** | Stores policy source, metadata, versions, and change history | App/domain policy repository |
| **PAP – Policy Administration Point** | Governs authoring, approval, publishing, and policy lifecycle | Review and release workflow |
| **PDP – Policy Decision Point** | Evaluates policies against request/attribute data | Engine returning PERMIT or DENY |
| **PEP – Policy Enforcement Point** | Intercepts actions and enforces PDP decisions | API middleware, gateway |
| **PIP – Policy Information Point** | Supplies attributes/relationships needed for decisions | IAM, HR/VMS, resource metadata |
| **Identity source / IdP** | Identifies subjects, statuses, and authentication outcomes | HR, directory, IdP/SSO |
| **Provisioning / SCIM** | Creates/updates/disables accounts/groups in target systems | SCIM connector, API |
| **Audit / monitoring** | Records decisions and deployment state; alerts on drift | Policy deployment log, decision log |

### 3.1. Flow from policy definition to access decision

~~~mermaid
flowchart TD
    A["Business & Security Owner<br/>define requirements"] --> PAP["PAP / Change workflow<br/>Review and approval"]
    PAP --> REPO["Policy repository<br/>Source + metadata + version"]
    REPO --> CI["Validation / Tests<br/>Build + sign artifact if applicable"]
    CI --> PUB["Published policy artifact<br/>Approved"]
    PUB --> PDP["PDP / Runtime policy store<br/>Executing version"]
    HR["HR/VMS, IAM/IGA, IdP/SSO<br/>Subject status"] --> PIP["PIP / Trusted attributes"]
    RES["Resource data<br/>Owner, tenant, classification"] --> PIP
    APP["Request to API"] --> PEP["PEP: verify token<br/>and intercept operation"]
    PEP --> PDP
    PIP --> PDP
    PDP -->|"PERMIT/DENY + obligations"| PEP
    PEP --> TARGET["Application resource"]
    PDP --> AUD["Decision audit<br/>Policy version + data freshness"]
    PUB --> AUD
    TARGET --> AUD
~~~

**This diagram illustrates logical responsibilities**, not a claim that every platform must deploy eight separate services. In smaller apps, the PDP may be an in-process library; in larger environments, it may be a centralized service or sidecar engine. Regardless of topology, responsibilities for **policy source**, **decisions**, and **enforcement** must remain distinct.

### 3.2. Repository vs. PDP

A policy merged into Git or saved in the PAP **has not necessarily been loaded by every PDP**. When a worker leaves the organization, the repository itself may stay unchanged because the **policy requiring “engagement must be active” hasn't changed**, while the engagement data at the PIP has. Therefore, check both **policy version** and **subject state at decision time**.

## 4. Four data layers often lumped together as “policy store”

To prevent confusion, separate:

| Layer | What it stores | Authoritative truth to verify |
|---|---|---|
| **Source repository** | Policy source, metadata, tests, change history | Commit/version and approval |
| **Build/published artifact** | Tested policy package, e.g., bundle or ruleset | Artifact ID, digest/signature when applicable |
| **Runtime policy store/cache** | The policy the PDP actually has loaded | Runtime version, activation time, health |
| **Decision/audit store** | Evaluation outcomes, subject/action/resource refs, policy version | Integrity-protected logs, timestamp, correlation ID |

**Incident example:** Commit `v12` was approved; package `v12` was published; a PDP at site B remained on `v11` due to a connectivity loss. A report saying “policy updated in Git” is true yet **does not prove every API is enforcing the new policy**.

### 4.1. A repository is not a credential store

Never store user passwords, private signing keys, client secrets, refresh tokens, or plaintext API keys in a policy repository shared across PEPs/PDPs. Policies may **reference secret names or service identities** when genuinely needed, while credentials must live in a dedicated vault/secret manager with separate access control and rotation.

## 5. What components does a policy contain?

There is no single universal schema across PBAC products. From a governance standpoint, however, a policy typically needs:

| Component | Meaning | Control questions |
|---|---|---|
| **Policy ID** | Stable identifier for the rule | Can it collide or be arbitrarily renamed? |
| **Name/description** | The business process protected | Do approvers understand the policy? |
| **Owner** | Accountable business person/unit | When the owner becomes a Leaver, who takes over? |
| **Domain/scope** | API, tenant, environment, resource type | Does it reach beyond intended scope? |
| **Subject conditions** | Account type, status, role/attributes | Which source supplies the attributes? |
| **Action** | Operation to protect | Does it distinguish read/export/approve/admin? |
| **Resource conditions** | Tenant, project, owner, classification | Does it prevent cross-object access? |
| **Context conditions** | MFA, time, device, risk | How is missing data handled? |
| **Effect** | PERMIT/DENY or engine-specific outcome | Are combining rules clear? |
| **Priority/combining** | Resolving multiple applicable policies | In what scope does Deny override Permit? |
| **Version** | Specific logic revision | Which decision used which revision? |
| **Effective window** | Activation/expiration timestamps | Are any old policies still active? |
| **Change approval** | Approver, ticket, rationale | Is SoD enforced in the change process? |
| **Test/evidence** | Confirmed allow/deny cases | Are tenant, JML, and edge cases tested? |

### 5.1. Three types of “version” to track

1. **Source version:** commit or source record in the repository.
2. **Released artifact version:** built, tested, approved, and published package.
3. **Runtime version:** version currently executed by the PDP at request time.

A proper audit decision record must report the **runtime version**, because that is what actually shaped the outcome.

## 6. Example policy document with metadata

This is an **illustrative YAML template for governance structure**, not the standard schema of any specific engine:

~~~yaml
policyId: finance.invoice.read.v1
domain: finance
title: Read invoice within authorized project
owner: finance-data-owner
technicalOwner: identity-platform-team
version: 1.3.0
status: APPROVED
environment: production
target:
  resourceType: invoice
  action: invoice.read
  tenantScope: tenant-isolated
effectiveFrom: "2026-12-01T00:00:00Z"
decision:
  defaultEffect: DENY
  combiningAlgorithm: DENY_OVERRIDES
  permitWhen:
    - subject.kind == HUMAN
    - subject.accountStatus == ACTIVE
    - subject.engagementStatus == ACTIVE
    - role(subject, finance_invoice_reader)
    - subject.tenantId == resource.tenantId
    - resource.projectId in subject.authorizedProjectIds
    - context.authenticationAssuranceOk == true
security:
  attributeSources:
    accountStatus: iam-authoritative
    engagementStatus: hr-vms-authoritative
    projectMembership: project-access-service
    tenantId: verified-identity-and-resource
  onMissingRequiredAttribute: DENY
  maxAttributeAge: configured-by-policy
approval:
  changeId: IAM-POL-2026-121
  businessReviewed: true
  securityReviewed: true
  testsPassed: true
~~~

**Note:** Condition strings under `permitWhen` are descriptive notation, not an expression language validated by a parser. A real implementation must use the exact **language, type system, schema, and validation** of the engine (e.g., policy DSL / Policy-as-Code), with explicit data source boundaries.

### 6.1. Which elements belong outside the policy?

Ordinarily, do not embed:

- Lists of millions of active users: that state belongs in **identity/HR/IAM/PIP sources**, updated continuously.
- All issued sessions or tokens: belong in the **session/token service**.
- Client secrets or signing keys: belong in **vault/HSM/secret manager**.
- Raw business data outside decision scope: belongs in a controlled **resource service**.
- Per-person ad-hoc grants without expiry or source: belong in a **grant/assignment lifecycle** requiring audit.

Policies should express **rules**, while PIP and identity sources manage **the data those rules evaluate**. Small static tables inside policies may be appropriate when justified, provided updaters and effective dates are clear.

## 7. Policy combining rules: DENY, PERMIT, and conflicts

An application may be subject to multiple policies:

- Baseline policy: Only subjects with valid engagements.
- Tenant policy: No access to another tenant's data.
- Role policy: Finance Reader can read invoices.
- Data policy: Do not export classified data without approval.
- Emergency policy: Temporarily block accounts showing compromise signals.

If one policy returns **PERMIT** and another requires **DENY**, the system needs defined **combining semantics**. Common models include **deny-overrides**, **permit-overrides**, priority ordering, or engine-specific logic. No single configuration fits every scenario.

### 7.1. Deny-by-default principle

For sensitive APIs, it is generally best to **deny when no valid allow rule applies**. This reduces the risk of a new endpoint accidentally exposing all data.

~~~text
Input:
  subject, action, resource, context

If authentication/token validation invalid:
  -> DENY / UNAUTHENTICATED

If subject/engagement not eligible:
  -> DENY

If resource tenant outside validated membership:
  -> DENY

If explicit security deny applies:
  -> DENY

If required attributes unavailable:
  -> DENY or pre-approved safe mode

If one complete and authorized permit rule matches:
  -> PERMIT, subject to obligations

Otherwise:
  -> DENY
~~~

This illustrates the **no automatic grant** principle, not a mandatory algorithm for every engine. Outcomes like **NOT_APPLICABLE** or **INDETERMINATE** must be handled according to the designed policy combining rules; **never turn PDP errors into a default PERMIT**.

### 7.2. High-risk permissions require separate policies

For instance, `invoice.export` is typically higher risk than `invoice.read`. Do not create a rule “if you can read, you can export” purely for configuration convenience. Export permissions may need separate **approvals, data classifications, tenant bounds, authentication assurance, and expiration**.

## 8. Policy-as-Code and repository organization patterns

**Policy-as-Code** expresses policies as data/code that can be **version-controlled, reviewed, tested, built, and deployed** automatically under governance controls. It is an engineering practice, not a requirement that every organization adopt one single tool.

A reference structure:

~~~text
policy-repository/
  README.md                  # Shared repository conventions
  schemas/
    authorization-input.json
    policy-metadata.json
  policies/
    finance/
      invoice-read.rego
      invoice-export.rego
      metadata.yaml
    crm/
      lead-access.rego
      metadata.yaml
    platform/
      baseline-deny.rego
  tests/
    finance/
      invoice-read-tests.rego
      invoice-scenarios.json
  environments/
    staging/
      release-manifest.yaml
    production/
      release-manifest.yaml
  governance/
    owners.yaml
    sod-rules.yaml
~~~

This is a **conceptual layout**, not an instruction to create these files in an exercise. Regardless of directory layout, separate **reviewed source, approved artifacts, and deployed manifests**.

### 8.1. Mono-repository vs. domain-split repositories

| Model | Strengths | Risks to control |
|---|---|---|
| **Policy monorepo** | Unified conventions, reviews, dependency checks, and audits | Overly broad write permissions; one change affects multiple domains |
| **Per-domain repositories** | Independent team ownership, flexible releases | Harder to enforce uniform schemas and baseline denies |
| **Centralized managed policy store** | Central governance via UI/API | Requires equivalent version history, tests, and evidence exports |
| **Hybrid** | Shared baseline policies + per-app policies | Requires compatible combining, ownership, and release workflows |

**Do not pick a model solely based on Git or UI preference.** The choice depends on application count, risk tier, CI/CD maturity, operational needs, and real division of responsibilities.

### 8.2. Policy-as-Code does not mean auto-approve

A merged pull request should only be published when:

1. An authorized person changed the domain.
2. Schema/format validation succeeded.
3. Policy and regression tests passed.
4. Security/business reviews passed per risk tier.
5. The artifact is tagged with version/digest and published through controlled channels.
6. Runtimes have loaded it and returned matching readback.

## 9. Verifiable policy example in Rego

**Open Policy Agent (OPA)** is one Policy-as-Code option; **Rego** expresses rules over input data. The following example uses **Rego v1** syntax to illustrate authorization logic for an API.

~~~rego
package iam.invoice

import rego.v1

default allow := false

allow if {
    input.subject.kind == "HUMAN"
    input.subject.accountStatus == "ACTIVE"
    input.subject.engagementStatus == "ACTIVE"
    input.action == "invoice.read"

    input.subject.tenantId == input.resource.tenantId
    input.resource.projectId in input.subject.authorizedProjectIds
    "finance_invoice_reader" in input.subject.roles

    input.context.authenticationAssuranceOk == true
}
~~~

This example deliberately **avoids treating client-supplied inputs as trusted data**. A complete PEP must:

- Validate the access token/session before constructing `input.subject`.
- Read tenant/resource from the backend or a trusted data source.
- Read account/engagement and project membership from a sufficiently fresh PIP.
- Select the API's exact policy package/version.
- Execute the operation only when the outcome is PERMIT and all obligations are met.

**Do not treat illustrative code as complete production middleware.** Verify tenant design, null/missing data structures, performance, logging, token lifecycle, and PEP–PDP transport security.

### 9.1. Test input set

~~~json
{
  "subject": {
    "kind": "HUMAN",
    "canonicalId": "P-2048",
    "accountStatus": "ACTIVE",
    "engagementStatus": "ACTIVE",
    "tenantId": "tenant-a",
    "roles": ["finance_invoice_reader"],
    "authorizedProjectIds": ["project-17"]
  },
  "action": "invoice.read",
  "resource": {
    "id": "INV-501",
    "tenantId": "tenant-a",
    "projectId": "project-17"
  },
  "context": {
    "authenticationAssuranceOk": true
  }
}
~~~

Expected result is **PERMIT** under the sample logic. Changing `resource.tenantId` to `tenant-b`, or `engagementStatus` to `ENDED`, should yield **DENY**. If `subject.authorizedProjectIds` is missing, the sample policy should not permit access because membership is unproven.

### 9.2. Never restrict policy tests to success cases

Useful tests typically include:

- Right role, tenant, project, engagement → PERMIT.
- Same subject requesting a different tenant's resource → DENY.
- Leaver subject with still-valid old token/session → DENY when policy/architecture checks current state.
- User lacking role, holding only strong MFA → DENY.
- Workload using client credentials hitting a HUMAN-only policy → DENY.
- Missing project membership or account status → DENY per policy.
- User with read role attempting export → DENY.
- Project owner changed, old grant no longer justified → DENY.

Test coverage must evaluate **all security-relevant branches**, not just line coverage.

## 10. Managing owners, approval duties, and SoD

A policy cannot remain safe long-term if nobody is accountable when business needs shift or an approver leaves the company.

| Governance role | Core responsibilities |
|---|---|
| **Business/data owner** | Confirms business need for access and valid resource scope |
| **Security/IAM governance** | Reviews least privilege, SoD, exceptions, and risk |
| **Policy engineer** | Expresses rules, tests, and checks compatibility |
| **PAP/release operator** | Manages release pipelines and change permissions |
| **Application/API owner** | Confirms PEPs enforce policies across every access path |
| **Identity/attribute owner** | Ensures PIP data sources are authoritative and fresh |
| **Audit/compliance** | Tracks change evidence, approvals, and effectiveness |

### 10.1. Separation of Duties for policy changes

For sensitive policies, the rule author should not hold unchecked power to **edit, approve, and push to production alone**. Workflows may require independent business owners and security reviewers based on risk.

Especially for policies governing `payment.release`, `user.create`, `role.admin`, or `audit.log.modify`, a single mistake can open massive privileges. Control:

- Repository write permissions.
- Approval/release permissions.
- Secrets and signing key management.
- Pipeline modification permissions.
- Runtime config changes or PEP bypass settings.

**Protecting the repository alone is insufficient** if operators can alter policies directly on the PDP without leaving a trail. Detect **out-of-band changes**.

## 11. Policy versioning, lifecycle, and change history

A policy can transition through these states:

~~~mermaid
flowchart LR
    A["DRAFT<br/>Authoring"] --> B["IN_REVIEW<br/>Business + Security"]
    B -->|"Needs edits"| A
    B --> C["APPROVED<br/>Cleared for release"]
    C --> D["STAGED<br/>Loaded in test env"]
    D --> E["ACTIVE<br/>Currently enforcing"]
    E --> F["DEPRECATED<br/>Replacement available"]
    F --> G["RETIRED<br/>No longer deployed"]
    E -->|"Incident / error"| R["ROLLBACK REVIEW<br/>Recovery decision"]
    R --> E
~~~

States are a **reference model**, not a fixed schema for any single tool. When rolling back, specify the **target version** and verify it does not reintroduce a vulnerability or revoked permissions.

### 11.1. SemVer and policy versions

Some teams use `MAJOR.MINOR.PATCH` to indicate change scope. However, **a tiny policy change can create a massive permission impact**. For instance, changing `==` to `!=` is one character yet drastically alters the allowed subject set.

Versions therefore aid traceability, while **risk classification** must be based on **policy behavioral diffs**, not just version numbers.

### 11.2. Never assume “newer” equals “safer”

If a new rule removes a tenant check—increasing pass counts while weakening security—the pipeline must block it or require special approval. Store **policy diffs, PERMIT/DENY diffs across test corpora, and rationale**.

### 11.3. Policies with effective dates

A policy may need to take effect at a scheduled time, e.g., once a project formally concludes. Distinguish:

- **Policy effectiveAt:** when the new rule is eligible to apply.
- **Identity/engagement effectiveAt:** when subject state changes.
- **Entitlement expiry:** when a grant/role expires.
- **Deployment activatedAt:** when the PDP actually loads the policy.

These timestamps do not synchronize automatically. If a rule must block access at 18:00 yet site B still runs the old version until 18:30, assess and handle the **effective-access lag**.

## 12. Policy change-control pipeline

~~~mermaid
flowchart TD
    A["Policy change request<br/>Reason + owner + risk"] --> B["Draft / Pull Request<br/>source + metadata"]
    B --> C["Validate syntax/schema/types"]
    C --> D["Static checks + security lint<br/>deny-default, tenant, token"]
    D --> E["Unit + regression + SoD tests<br/>PERMIT/DENY scenarios"]
    E --> F{"Business / Security approval<br/>and SoD satisfied?"}
    F -->|No| B
    F -->|Yes| G["Build immutable artifact<br/>version + digest/signature if applicable"]
    G --> H["Staging / shadow evaluation<br/>compare decisions"]
    H --> I{"Meets criteria and<br/>no overgrant?"}
    I -->|No| B
    I -->|Yes| J["Canary / phased rollout<br/>by domain/tenant as appropriate"]
    J --> K["Runtime readback<br/>PDP version + allow/deny"]
    K --> L{"All targets compliant?"}
    L -->|Yes| M["Active + audit<br/>drift monitoring"]
    L -->|No| N["Halt rollout, remediate / safe rollback"]
~~~

### 12.1. Four essential test layers

1. **Structural tests:** accurate schemas, data types, packages, IDs, references, and dependencies.
2. **Policy unit tests:** small inputs with expected PERMIT/DENY/INDETERMINATE outcomes.
3. **Regression tests:** compare behavior on business-owner-verified corpora; flag unjustified new PERMITs.
4. **Integration tests:** PEPs truly block endpoints, PIPs return proper attributes, PDPs return expected versions, and no bypass API paths exist.

### 12.2. Checking decision diffs

A new release can produce:

~~~text
Policy v1:
  invoice.read tenant-a/project-17 -> PERMIT
  invoice.read tenant-b/project-17 -> DENY
  invoice.export without approval  -> DENY

Policy v2 candidate:
  invoice.read tenant-a/project-17 -> PERMIT
  invoice.read tenant-b/project-17 -> PERMIT   <-- must block
  invoice.export without approval  -> DENY

Even with a high test "pass" count:
  An unauthorized new cross-tenant PERMIT is a critical bug.
~~~

A good report classifies **new permits, removed permits, new denies, removed denies, and indeterminate cases**, rather than merely reporting total passing tests.

## 13. Distributing policies to PDPs and runtime consistency

**Policy distribution** can use push, pull, bundles, APIs, sidecars, or managed services. Regardless of mechanism, define:

- Which artifact sources are **trusted**.
- How artifact downloads/pushes are authenticated and integrity-verified.
- Full reloads vs. delta updates.
- How nodes handle version mismatches, missing dependencies, or parse failures.
- Cache lifetimes and emergency push triggers.
- Whether multiple PDPs can **run mixed versions during rollout**.
- How to know accurately which node runs which version.

### 13.1. Distribution model

~~~mermaid
sequenceDiagram
    autonumber
    participant G as Source repository + PAP
    participant B as Build / Artifact registry
    participant A as PDP site A
    participant C as PDP site B
    participant P as API / PEP
    participant O as Monitoring / Audit

    G->>B: Approved policy + tests
    B-->>G: Artifact v24 + digest
    B->>A: Distribute or serve v24
    B->>C: Distribute or serve v24
    A->>A: Verify source, digest, schema then activate
    C->>C: Verify source, digest, schema then activate
    A-->>O: Runtime version v24
    C-->>O: Runtime version v24
    P->>A: Request subject/action/resource
    A-->>P: Decision + policy version
    O->>O: Monitor version drift and decisions
~~~

**Remember:** if site B has not confirmed the new version, you cannot report **deployment complete across all sites**. For high-risk access-blocking changes, define **actions when part of the PDP fleet lacks the new policy**, such as temporary blocks at the PEP or halting rollout, per approved architecture and policy.

### 13.2. When PEP/PDP cannot communicate

Separate three cases:

1. **PDP unavailable:** PEP cannot obtain fresh decisions.
2. **PDP running stale policy:** decision returned, but below required version.
3. **PDP has right policy, but PIP lacks fresh data:** right rules, stale/wrong inputs.

Each case requires distinct **health, freshness, and fail-safe** handling. Never rely indefinitely on “last known allow” for sensitive resources.

## 14. Caching and freshness: policy version vs. attribute freshness

In JML, policies are usually more stable than **subject state**. For example, the rule “contractors may only access while their contract is active” does not change every time a contractor departs. **PIP/identity state** is what changes.

| Cache layer | Data | Risk when stale |
|---|---|---|
| **Policy cache** | Running rules/version | New access-blocking rule not yet active |
| **Attribute cache** | Groups, roles, department, status, project | Mover/Leaver evaluated with old rights |
| **Decision cache** | PERMIT results for similar requests | Old decision reused after data changed |
| **Token/session** | Issued claims and login state | Old roles/engagements accepted |
| **Entitlement cache** | Direct/group permissions in app | Role removed in IAM yet retained in app |

### 14.1. Cache keys must capture full context

If PERMIT decisions are cached only by `userId` and `action` while omitting **resource/tenant**, permission to read one report can be wrongly reused for another.

Cache key design should account for:

~~~text
subject (ID + tenant + relevant assignment version)
action
resource ID/type/tenant + classification
context/policy-relevant attributes
policy version
required attribute freshness / expiry
~~~

You do not necessarily have to pack every attribute into the key string if the architecture has an equivalent invalidation mechanism, but **every input affecting the decision must be accounted for**.

### 14.2. Readback must check both policy and data

Proper verification may require confirming:

- Artifact `v24` is loaded by the PDP.
- The active policy matches the expected version/digest.
- The PIP observes `engagementStatus=ENDED` for the contractor.
- API requests from the contractor are denied, even if an old session remains when policy demands revocation.
- Audit records explicitly log version and reconciliation timestamps.

Checking policy version without checking **effective access** misses JML risks.

## 15. Fail-closed, degraded mode, and repository availability

The repository may temporarily go offline while PDPs continue serving decisions from **verified artifacts**. That can be a valid availability design, provided boundaries are explicit:

- **Repository unavailable:** cannot build/publish new policies; runtimes may continue using approved versions per policy.
- **PDP unavailable:** PEP receives no fresh decisions; must apply appropriate safe mode.
- **PIP unavailable:** no fresh status attributes; must not default to accepting all requests.
- **Runtime stale beyond limit:** has an old policy that misses urgent update/revocation requirements; must restrict functions or block.

| Situation | Recommended behavior | What to avoid |
|---|---|---|
| Repository down for minutes | Keep verified active artifact; flag publish delay | Loading policies from untrusted sources |
| PDP error on financial API | Deny sensitive actions or use approved safe fallback | Default PERMIT |
| PIP cannot determine Leaver status | Deny access requiring explicit active status | Treating null as ACTIVE |
| One site missed access-blocking policy | Alert, block risky access paths, fix rollout | Claiming revocation is complete |
| Low-sensitivity app showing cached UI data | May use degraded mode with bounded TTL and scope | Expanding to exports/admin |
| Break-glass during incident | Follow dedicated pre-designed emergency workflow | Disabling all audit/SoD |

**Fail-closed does not mean shutting down every system with a single blunt rule.** Classify resources and actions, define permitted degraded states, maximum cache ages, approvers, and audit logging. Never **turn infrastructure outages into an authorization bypass**.

## 16. Policy repository in the Joiner lifecycle

**Joiner** does not require creating **a new policy per employee**. Typically, organizations reuse approved policies while IAM updates **identities, accounts, groups/roles, and attributes** once the newcomer qualifies.

Example: employee An joins Finance:

~~~text
Active policy:
  finance.invoice.read v1.3
  PERMIT only if:
    subject role finance_invoice_reader
    AND engagement active
    AND matching tenant/project
    AND meets authentication assurance

Joiner:
  HR/VMS -> verifies relationship and effective date
  IAM -> creates identity/account, assigns justified roles
  IdP/SCIM -> syncs to applications
  PIP -> trusted status + membership
  PDP -> evaluates against policy v1.3
  PEP -> allows only when all conditions hold
~~~

### 16.1. Critical checks

1. Newcomer's identity has undergone sufficient proofing and proper account linking.
2. Until `effectiveAt` arrives, business access is not opened prematurely contrary to policy.
3. Roles/entitlements follow **role catalogs and valid approvals**, never copying a predecessor's rights.
4. PIP holds accurate status and scope; if unsynced, do not assume access.
5. PEPs enforce policies on **each protected API/resource**.
6. Read back accounts, assignments, and PERMIT/DENY outcomes using test identities or equivalent mechanisms.

**Repository's role:** store rules and control releases. **IAM/SCIM/PIP's role:** update each subject's state. Never confuse the two lifecycles.

## 17. Policy repository in the Mover lifecycle

An employee moving from Sales → Finance may retain the same canonical identity and authenticated session, yet **effective access permissions must be recomputed**.

### 17.1. When policies don't need edits

If policies already state:

~~~text
Permit invoice.read if:
  engagement ACTIVE
  role finance_invoice_reader
  valid project membership
  tenant matches

Permit lead.update if:
  engagement ACTIVE
  role sales_representative
  lead within valid scope
~~~

then Mover mainly changes **roles, project memberships, and entitlements** in IAM/PIP/apps. The repository remains unchanged.

### 17.2. When policies do need edits

If the enterprise changes the authorization model itself (e.g., from broad roles to per-project approvals), create a new policy version, migration plan, and test scenarios:

- Mover with Sales removed: can no longer update leads.
- Mover newly in Finance: reads invoices only for assigned projects.
- Old token with Sales claim: no longer retains rights past policy boundaries.
- Employee with two valid engagements: do not strip rights belonging to the still-active engagement.
- Cross-tenant access: always blocked unless an approved special grant exists.

### 17.3. Detecting residual permissions

If the policy version has been upgraded yet the API still permits access to old-project leads, investigate layer by layer:

1. Which version is the PDP running?
2. Are `subject.roles`/`projectIds` cached with stale values?
3. Did a PEP omit checks on a secondary endpoint?
4. Does a token/session hold old entitlements?
5. Are there **direct grants** in the application outside the role catalog?
6. Does another valid engagement justify that action?

Do not blame the repository when the fault lies in the **PIP or local ACLs**; however, the repository should make tracing active policies unambiguous.

## 18. Policy repository in the Leaver lifecycle

**Leaver** is usually the most sensitive event: the account or engagement is no longer eligible for access, yet sessions/tokens may still be alive.

A helpful baseline policy:

> **DENY** business actions unless the subject and relevant engagement are verified valid at the required evaluation time/rule.

This policy must be **deployed and enforced**, not merely committed to the repository.

~~~mermaid
sequenceDiagram
    autonumber
    participant H as HR / VMS
    participant I as IAM / IGA
    participant S as IdP / SCIM / App
    participant PIP as PIP / Identity state
    participant PDP as PDP (policy v24)
    participant PEP as API / PEP
    participant A as Audit / Verification

    H->>I: Leaver event + effectiveAt
    I->>S: Disable / revoke entitlements
    I->>PIP: Update engagement/subject status
    S-->>I: Operation result
    PEP->>PDP: Request from subject with old token
    PDP->>PIP: Fetch sufficiently fresh status
    PIP-->>PDP: engagement ENDED
    PDP-->>PEP: DENY per policy v24
    PEP-->>A: Decision + policy version
    I->>A: Readback account, roles, sessions/tokens
    A-->>I: Verified or pending exception
~~~

The diagram shows an architecture with **decision-time status checks**; real systems may use short-lived tokens, introspection, or other mechanisms. If a PDP relies solely on stale JWT claims without a fresh status source, **a status-checking policy will not automatically block Leavers immediately**.

### 18.1. Separating three definitions of “done”

| Condition | Who proves it? | Why insufficient alone? |
|---|---|---|
| **Right policy** | Repository/PAP + runtime version | Right rules can evaluate stale data |
| **Identity/account/entitlements revoked** | IAM/IdP/SCIM/target app | Old tokens or sessions may still be valid |
| **Effective access eliminated** | PEP/RS and readback/verification | Must cover all access paths in scope |

**Close Leaver** only once mandatory criteria are verified, with open exceptions assigned owners and deadlines; never treat `WRITTEN` or `APPROVED` policy labels as proof that deprovisioning finished.

### 18.2. One person with multiple engagements

A contractor ends contract A while retaining B. Policies and PIP data must distinguish **A's entitlements/projects** from **B's approved permissions**. If a policy only checks `accountActive=true`, it may keep excess permissions from A. Evaluate **engagement/resource relationships**, not just global status.

## 19. Service accounts, workloads, and the policy repository

In machine-to-machine systems, subjects are not necessarily employees. **OAuth Client Credentials**, workload identities, or service principals may receive tokens to call APIs.

A solid policy distinguishes:

| Characteristic | Human user | Workload/service account |
|---|---|---|
| **Identifier** | Canonical person + IdP subject | Workload ID/client ID/managed identity |
| **Eligibility source** | HR/VMS/engagement | Service catalog, deployment/workload registry |
| **Authenticator/credential** | MFA/passkey/session per design | Certificate, private key, managed identity, secret |
| **Purpose** | Job duties | Approved system task |
| **Scope** | Role, tenant, project, data | Audience/API, environment, workload function |
| **Lifecycle** | Human Joiner–Mover–Leaver | Workload and owner provision–rotate–retire |
| **Owner** | Person/manager/sponsor per role | Service owner and operations team |

### 19.1. Workload policies should not blindly reuse human policies

For instance, `finance_invoice_reader` requires `subject.kind=HUMAN`. A service account with `client_id=svc-invoice-sync` must not masquerade as a Finance employee to pass the rule. Maintain dedicated policies:

~~~text
PERMIT invoice.sync if:
  subject.kind == WORKLOAD
  AND workloadId == "svc-invoice-sync"
  AND client/audience verified
  AND environment == "production"
  AND workload status == ACTIVE
  AND scope limited to required sync function
  AND resource within valid tenant/service boundary
~~~

**When a technical owner leaves the organization**, the workload does not automatically turn into that person's personal account. Transfer ownership, handle secret management permissions, and rotate/revoke credentials when needed while protecting production dependencies. The repository can hold policies; workload state and owners must come from **proper governance data sources**.

## 20. Privileged accounts, SoD, and break-glass policies

### 20.1. Policies for privileges

Permissions like `production.admin` or `iam.policy.publish` require attention to:

- Only authorized subjects with valid status.
- MFA/step-up and/or PAM/JIT sessions by risk level.
- Time and environment limits.
- Segregation among requester, approver, and reviewer.
- Detailed auditing and rapid blocking capability.
- Avoiding bundling into everyday user roles purely for convenience.

### 20.2. SoD in policy logic and repository governance

SoD has two layers:

1. **Business:** an invoice creator does not self-approve their own invoice when policy forbids it.
2. **Policy governance:** someone editing an admin-granting policy does not self-approve deployment and hide logs when workflow mandates independent review.

A policy can express both RBAC and ABAC, yet **create/approve conditions on the same transaction** generally require relationship/resource data, not merely role names.

### 20.3. Break-glass does not mean abandoning policy

Emergency accounts may need access when the IdP/PIP is down; therefore **break-glass workflows must be pre-defined**, with bounded actions, authorized personnel, protected credentials, monitoring, and post-event review.

Never write a rule `if emergency: permit all` without verifying the emergency state. If a fallback policy is used, specify **activation triggers, evidence, scope, and duration**.

## 21. Threat model for a policy repository

| Threat | Scenario | Control |
|---|---|---|
| **Unauthorized policy modification** | Attacker changes rule from DENY to PERMIT | Access control, review, protected branches, signed artifacts if applicable |
| **Insider privilege escalation** | Admin grants themselves permissions via policy | SoD, independent approval, auditing |
| **Supply-chain compromise** | Pipeline or dependencies tampered with | Build isolation, artifact integrity, secret protection |
| **Runtime drift** | PDP modified directly outside repository | Readback digest/version, reconciliation, alerts |
| **Stale policy** | One site keeps running old version | Activation monitoring, TTL, rollout gates |
| **Stale attribute** | Leaver ended yet PIP returns ACTIVE | Data freshness, status checks, revocation strategy |
| **Policy injection** | Rules run over unverified inputs or unsafe expressions | Schema/type validation, trusted PIP, sandboxed engine |
| **Fail-open** | PDP errors, PEP defaults to PERMIT | Fail-safe behavior and integration tests |
| **Tenant isolation failure** | Policy lacks tenant comparison | Negative tests and resource-level enforcement |
| **Secret leakage** | Private key/token accidentally committed to repo | Secret scanning, vault, revoke upon exposure |
| **Unbounded policy complexity** | Evaluator overloaded by rules/large datasets | Benchmarks, input caps, profiling |
| **Rollback vulnerability** | Reverting to an older version containing a security flaw | Risk review and protected baseline |
| **Audit tampering** | Deleting policy/decision edit history | Independent logs, integrity protection, access control |
| **Unowned policy** | Owner leaves, policy expires unreviewed | Ownership lifecycle, certification, expiry alerts |

### 21.1. Clean syntax alone is not enough

A **syntactically valid** policy can still be semantically broken in business terms. For example, a tenant check might be omitted from a rule, or `finance_admin` might be mapped from a partner IdP group sharing the same name. Verify **trust boundaries**, sources of truth, domain tests, and approval workflows.

### 21.2. “Bug-free policy” vs. “no bypass”

An API may call PEP/PDP accurately, while a batch endpoint, download link, WebSocket, or service-to-service call takes another path. When deploying centralized policies, inventory **all access paths to resources** and ensure enforcement cannot be bypassed via side paths.

## 22. Policy rollback: restoring service without restoring old permissions

Rollbacks demand caution because **an older version may contain the very vulnerability that was patched**.

Example:

~~~text
v19: Permits invoice.export for role finance_user
v20: Only finance_exporter + approval + project scope
v21: Parsing bug causes valid requests to receive DENY

Direct rollback v21 -> v19:
  Could reopen export for all finance_user (security flaw).

Safer approach:
  Prioritize a quick fix from v21 to v22,
  or roll back to verified v20,
  testing mandatory security DENYs.
~~~

### 22.1. A controlled rollback workflow

1. Determine whether the fault is **policy syntax, PIP data, PEP integration, or rollout drift**.
2. Choose an **approved** target version that does not restore intentionally revoked access.
3. Run regression tests on sensitive cases: tenant, privileged, SoD, Leaver.
4. Deploy as a tracked change with an owner and pause criteria.
5. Read back PDP versions/digests across sites.
6. Verify ALLOW/DENY behavior on real endpoints or safe test probes.
7. Document the incident, rollback decision, blast radius, and remediation plan.

**Rolling back code does not mean rolling back IAM state.** Never reactivate a Leaver account or restore old grants simply because you reverted to an earlier artifact.

## 23. Auditing the repository and access decisions

A policy repository system needs **two distinct groups of evidence**:

- **Change audit:** which policy was edited, who proposed/approved, version, artifact, and deployment timestamps.
- **Decision audit:** which policy version, subject/action/resource a request used, and why it yielded PERMIT/DENY.

### 23.1. Sample decision record

~~~json
{
  "decisionId": "PBAC-2026-411",
  "time": "2026-12-01T09:15:00+07:00",
  "pep": "invoice-api",
  "pdp": "authz-site-a",
  "policyId": "finance.invoice.read.v1",
  "policyVersion": "1.3.0",
  "policyArtifactDigest": "example-digest-reference",
  "subjectRef": "P-2048",
  "subjectKind": "HUMAN",
  "action": "invoice.read",
  "resourceRef": "INV-501",
  "tenantRef": "tenant-a",
  "decision": "DENY",
  "reasonCode": "ENGAGEMENT_NOT_ACTIVE",
  "attributeFreshness": "WITHIN_POLICY_LIMIT",
  "correlationId": "REQ-9218"
}
~~~

This is an **illustrative example**, not a mandatory log standard. Never log access tokens, passwords, secrets, invoice contents, or personal data beyond necessity. Protect and control audit retention.

### 23.2. Tracing real-world questions

When a Mover user can still read old project data, operations needs to answer:

1. **Which PEP** permitted the request?
2. **Which PDP** returned PERMIT and using which **policy version**?
3. Which **attribute source/version** said the user was still in project A?
4. Has IAM applied the HR/VMS Mover change yet?
5. Does the application hold direct grants, stale token claims, or a private cache?
6. Why didn't regression tests catch it?
7. Is another API failing to use PEP/PDP properly?

The repository's version history helps investigate the **policy**, while IAM/PEP/RS data proves **effective permissions**.

## 24. Monitoring policy repository quality

| Metric | Target | Considerations |
|---|---|---|
| **Policy ownership coverage** | Ratio of policies with an authoritative owner | Does the named owner exist, or did they become a Leaver? |
| **Approval traceability** | Ratio of changes with approval and rationale | Do not check only commit author |
| **Policy test coverage** | Ratio of rules/paths with meaningful tests | Many tests do not guarantee negative tests |
| **Unauthorized change findings** | Out-of-pipeline edits or source mismatches | Requires runtime drift detection |
| **Runtime version convergence** | PDPs have loaded desired artifact | A green repository dashboard is not enough |
| **Policy activation latency** | Approved release to active on targets | Distinguish from data freshness |
| **Policy evaluation error rate** | Schema errors, missing attributes, timeouts | Never default to allow on errors |
| **Authorization decision latency** | PEP/PDP/PIP impact on APIs | Cache optimizations must not corrupt permissions |
| **New permit risk** | New PERMITs vs. approved baseline | Broad grants need special review |
| **Cross-tenant deny tests** | Check tenant/resource boundaries | Do not skip secondary API paths |
| **Policy exception aging** | How long exceptions remain open | Needs owner, TTL, and evidence |
| **JML access convergence** | Time from event to actual permissions | Measure via readback, not sent commands |
| **Residual access after Leaver** | Sessions/grants violating policy | Do not blame everything on the repository |
| **Rollback safety** | Rollbacks causing unintended grants | Baseline tests and rollback reviews |

There is no universal SLA for every application. SLO targets for **policy deployment, decision latency, attribute freshness, and Leaver revocation** must align with resource risk, system capabilities, and organizational requirements.

## 25. Practical scenario A: policy edited, yet one site still grants old access

**Context:** The organization updates the reporting API policy from “any Finance employee may export” to “only approved Finance Exporters”. Release `v20` was merged and published. Site A runs `v20`, while site B stays on `v19` due to an artifact download error. A user switches to site B and keeps exporting.

**Analysis:** The source repository is right, but **runtime policy has not converged**. This is a distribution/activation and monitoring failure—never close the ticket merely because the PR merged.

**Remediation:**

1. Verify approved release `v20` and its artifact digest.
2. Inspect each site's PDP and download/activation logs.
3. If export access must not continue at site B, apply appropriate blocks at the PEP/API while fixing distribution.
4. Sync site B over a trusted channel; do not disable artifact integrity checks.
5. Re-run **PERMIT** requests for properly scoped Finance Exporters and **DENY** requests for unauthorized users at both sites.
6. Read back versions and behavior across all required targets.
7. Record the drift cause, owner, and activation monitoring improvements.

**Lesson:** **Version in repository ≠ version executing at runtime.**

## 26. Practical scenario B: Leaver still gets PERMIT though policy didn't change

**Context:** Policy `v24` has rule `engagementStatus == ACTIVE`. Contractor Bình's contract ends at 18:00. HR/VMS emitted the Leaver event, yet one service's PIP still caches `ACTIVE`. The PDP evaluates `v24` and returns PERMIT for a request at 18:07.

**Analysis:** Policy source and runtime version can be completely identical, yet **input attributes are stale**. An accurate repository cannot protect access if the engine receives wrong data.

**Remediation:**

1. Trace the Leaver event, effective time, and sync status in IAM/PIP.
2. Assess cache lag and engagement status freshness bounds.
3. If status cannot be verified, apply **deny/degraded mode** per risk and policy.
4. Revoke sessions/tokens and accounts/roles in IdP/SCIM/apps as required.
5. Re-verify that requests from the contractor are denied at the API.
6. Add tests and monitoring for **Leaver event → PIP state → PDP decision → PEP enforcement**.

**Lesson:** **Identity data freshness is just as critical as policy version.**

## 27. Practical scenario C: policy update drops tenant blocking

**Context:** A developer optimizes a rule and drops `subject.tenantId == resource.tenantId`, assuming middleware already checks tenants. Unit tests only test same-tenant users and all PASS. After deployment, the API returns other tenants' data via a batch endpoint.

**Risk:** **Broken Object Level Authorization (BOLA)** or cross-tenant access. Tests lacked DENY branches, and PEPs/batch paths were not comprehensively tested.

**Measures:**

- Restore the tenant check/rule at the designed control point.
- Add negative tests across differing subject and resource tenants.
- Audit all endpoints, including batch/export/background paths.
- Enforce a schema contract ensuring tenant data comes from trusted backend sources.
- Add regression gates for **new permits** and review sensitive policy changes.
- Re-check legitimate business access to avoid accidental lockouts.

**Lesson:** A one-line edit can cause **broad privilege expansion**; code review and testing must examine **behavior**, not just syntax.

## 28. Practical scenario D: break-glass when PDP is unavailable

**Context:** An infrastructure outage makes the central PDP unresponsive. Operations needs to recover production. Someone proposes letting any request carrying header `X-Emergency: true` pass through.

**Why is this dangerous?** A client-supplied header does not prove an emergency. Granting broad PERMIT creates an authorization bypass precisely when monitoring may be degraded.

**Appropriate design:**

- Use a pre-approved **break-glass workflow** bounded by subject, action, and duration.
- Use separate protected emergency authenticators/credentials and controls.
- Permit only tasks genuinely required to restore service.
- Write independent logs or safe buffers if primary auditing is impaired.
- Post-incident, review all operations, revoke emergency privileges/sessions, and reconcile.
- Never let emergency policies persist indefinitely.

**Lesson:** Availability of the repository/PDP must be engineered with **safe degraded modes**, not arbitrary policy bypass switches.

## 29. Self-check questions

**Question 1.** A policy commit merged into the repository. Can we assert that APIs are using the new policy?

**Hint:** Not yet. Verify published artifacts, PDP runtime versions, and PEP/API behavior.

**Question 2.** Must we edit policy source every time an individual employee enters Leaver status?

**Hint:** Usually no. Policies state eligibility rules; HR/VMS/IAM/PIP update subject states. However, freshness and session/token revocation must still be ensured.

**Question 3.** Someone has the Finance Reader role and strong MFA. Why must the API still verify tenant, project, and action?

**Hint:** Authentication/roles do not prove access across all resources; PBAC can combine RBAC with ABAC/resource relationships.

**Question 4.** The PDP cannot reach the PIP and lacks `engagementStatus`. Should the system default to ACTIVE to preserve success rates?

**Hint:** No. Missing required data must follow approved fail-safe/degraded policy, never defaulting to PERMIT.

**Question 5.** Rolling back from `v21` to `v19` might reopen export access blocked in `v20`. What should you do?

**Hint:** Conduct risk and regression reviews before rollback, prefer a verified safe version or hotfix, and verify actual access behavior post-deploy.

**Question 6.** Policy source is at `v24`, while site B's PDP runs `v23`. What type of discrepancy is this?

**Hint:** Runtime policy drift or deployment convergence failure.

**Question 7.** Admin access is granted via Client Credentials to a workload. Should we reuse an employee-only rule checking `employeeStatus`?

**Hint:** No. Workloads have distinct kind, owner, scope/audience, service status, and credential lifecycles.

**Question 8.** Is storing full access tokens in the policy repository for debugging appropriate?

**Hint:** No. Log minimized metadata and token/decision references; protect secrets in dedicated systems.

**Question 9.** A simple policy lets Finance read all invoices; the app only checks routes, not specific invoices. What is the risk?

**Hint:** BOLA/IDOR or cross-tenant access. PEPs must pass real resource attributes and enforce per-object.

**Question 10.** Is an independent approver needed when a policy grants `production.admin`?

**Hint:** Evaluate SoD and security review requirements by risk level; authors should not self-approve/self-deploy when organizational policy mandates separation of duties.

## 30. Policy repository design and operations checklist

- [ ] **Scope:** Which rule sets does the policy repository manage, and which data does it exclude?
- [ ] **Boundaries:** Are repository, PAP, PDP, PEP, PIP, IAM/IGA, and app owners clearly distinguished?
- [ ] **Identifiers:** Does every policy have a stable ID, domain, tenant/application scope, and clear name?
- [ ] **Metadata:** Are owner, version, rationale, status, effective timestamps, and approval source recorded?
- [ ] **Language/schema:** Are policies checked for syntax, data types, external references, and engine compatibility?
- [ ] **Repository permissions:** Are edit/approve/release duties properly segregated, with out-of-band edits detected?
- [ ] **Combining rules:** Are default deny and DENY/PERMIT/INDETERMINATE handling consistent?
- [ ] **Least privilege:** Do rules avoid widening scope, data, or privileges beyond intent?
- [ ] **RBAC/ABAC:** Do roles and attributes come from trusted sources; are resource/tenant checked on the backend?
- [ ] **SoD:** Are business tests and reviews enforced for privileged, policy-governance, and break-glass changes?
- [ ] **Tests:** Are positive/negative tests, regression, and PERMIT behavior diffs checked?
- [ ] **Build/release:** Do artifacts have version/digest, controlled origin, integrity protection, and approval workflows?
- [ ] **Runtime convergence:** Do all mandatory PDPs/PEPs run the expected active version without drift?
- [ ] **Cache/freshness:** Are age limits enforced for policies, attributes, decisions, and tokens/sessions by risk?
- [ ] **Fail-safe:** Do repository/PDP/PIP outages avoid creating bypasses or granting sensitive access?
- [ ] **Rollback:** Is there a tested recovery plan that avoids reopening security-blocked permissions?
- [ ] **Joiner:** Are accounts, roles, engagement conditions, and effective windows verified before PERMIT?
- [ ] **Mover:** Are new permissions granted, old ones revoked, and sessions/caches/multiple engagements addressed?
- [ ] **Leaver:** Are there mechanisms to block unjustified rights, revoke sessions/tokens, and read back targets?
- [ ] **Service accounts:** Are workload policies separated from humans, with distinct owners, secret/key lifecycles, and scopes?
- [ ] **API coverage:** Do all paths to resources have proper PEPs, avoiding bypasses via batch/local APIs?
- [ ] **Decision audit:** Are policy runtime version, subject/actor, action/resource, attribute sources, and outcomes logged?
- [ ] **Governance:** Are certification, ownership reassignment, policy retirement, and exception reviews active?
- [ ] **Data security:** Are passwords, private keys, refresh tokens, and unnecessary personal data kept out of the repository?
- [ ] **Reconciliation:** Rather than just “policy deployed”, is there evidence that **effective permissions** match JML?

## 31. Summary

**A policy repository is the lifecycle governance foundation for *policies* in PBAC**, not a tool that automatically authenticates all users, syncs all accounts, or makes isolated decisions for every request. Its value lies in **clear policy definitions, versioning, ownership, peer review, testing, publishing, distribution, and auditing**.

For policies to become effective access controls, you must connect **source repository → approved artifact → PDP runtime → PEP/API**, while ensuring **subject/resource/engagement** data from **IdP/SSO, IAM/IGA, SCIM, RBAC/ABAC, and PIP** is trustworthy and sufficiently fresh. On **Joiner**, initial access is evaluated per policy; on **Mover**, new access is granted and old access removed; on **Leaver**, accounts, entitlements, sessions/tokens, and residual paths are verifiably handled. For **service accounts**, policies must cover distinct subject types, owners, and credentials. **Only when policies, data, and enforcement outcomes are reconciled together does a repository truly help an organization grant the right access and curb residual permissions.**
