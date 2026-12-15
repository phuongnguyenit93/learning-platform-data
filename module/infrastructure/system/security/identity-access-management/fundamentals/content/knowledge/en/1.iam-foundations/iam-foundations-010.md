# When to Centralize IAM

## 1. The problem to solve

When an organization only has one application, managing accounts directly inside the application is straightforward: the application stores users, checks logins, and decides access permissions. Once an HR portal, financial system, operations tools, APIs, and automated services are added, each system may develop its own way of managing identities.

The consequence is not merely users having to remember many passwords. An employee switches departments yet retains old permissions; an account locked in HR still works in another application; a service runs using a departed employee's key; operations cannot tell where administrative rights are being granted. These issues show the organization lacks consistent identity and access management.

**Centralizing IAM** means bringing shared identity and access management responsibilities into unified services, policies, and processes. The goal is better control over who or which workload can access, by what means, which resources, and until when.

Centralization does not mean all data, every permission decision, and every token validation must traverse a single server. A design can govern identities centrally while enforcing permissions inside individual applications, running across multiple deployment clusters, and federating with external identity domains.

After this lesson, you will be able to recognize centralization needs, select which responsibilities to centralize, assess operational risks, and build a verifiable transition roadmap.

## 2. What should be centralized?

IAM encompasses multiple distinct responsibilities. Before deciding to build a shared platform, identify clearly which areas are causing friction.

| Responsibility | How can it be centralized? | What still belongs to applications or business domains |
|---|---|---|
| Identity management | Use authoritative identity sources, stable identifiers, and creation, update, and decommissioning workflows | Domain-specific profiles and business attributes |
| Authentication | Use a shared identity provider, unified login policies, and consistent MFA | Establishing application sessions, handling authentication levels required per operation |
| Account provisioning | Sync accounts and status via lifecycle management processes | Verifying application at target systems and handling exceptions |
| Authorization | Manage groups, baseline roles, approvals, and access reviews | Per-resource permissions, tenant relationships, transaction states |
| Workload identity | Manage owners, credential issuance mechanisms, and trust relationships | Permissions per duty, runtime environment, and workload resources |
| Auditing | Collect and correlate events across multiple systems | Recording specific business actions and execution outcomes |
| Privileged administration | Manage sensitive grants, expirations, and approvals | Controlling privileged operations on individual platforms |

### 2.1. Distinguishing SSO, identity federation, and lifecycle management

**Single Sign-On (SSO)** lets users access multiple applications based on an authentication session or trust relationship with an identity provider. SSO reduces repeated logins, yet does not automatically solve all accounts, permissions, and sessions across applications.

**Identity federation** allows one trust domain to accept identity evidence from another domain. An organization can centrally govern accepting partner identities without owning individual partner employees' source accounts.

**Identity lifecycle management** handles creating, updating, disabling, and deleting accounts as needed. An application supporting SSO may still require local accounts to store profiles, permissions, or data. If lifecycle processes are not integrated, those accounts and permissions may persist after the user can no longer sign in at the identity provider.

OIDC and SAML are commonly used in federated login integrations; OAuth 2.0 serves access delegation flows. SCIM can be used to provision and update accounts and groups where systems support it. These protocols handle different parts of the work; enabling one protocol does not mean the entire IAM lifecycle is covered.

### 2.2. Centralized governance and distributed enforcement

A sound architecture typically separates two layers:

- **Governance and control layer:** manages identities, trust policies, groups, approvals, token issuance configs, and revocation processes.
- **Access enforcement layer:** inspects requests and applies permissions at APIs, applications, access gateways, or target resources.

For example, the IAM platform confirms someone belongs to the accounting department. The invoice API still must check whether that person may view invoices for the requested branch. If IAM emits a generic role and the API skips resource checks, centralization has not guaranteed accurate permissions.

## 3. Signs indicating a need to centralize

### 3.1. Inability to revoke access completely and promptly

This is one of the clearest signals. When a person leaves or a workload is retired, the organization does not know where to lock access, or must ask individual teams to handle it manually.

Questions to ask include:

- Is there a complete inventory of systems accepting this identity?
- When the authoritative source records termination, which systems receive the change?
- How long do already-issued sessions and tokens continue to be accepted?
- Do local accounts, API keys, or fallback login paths continue allowing access?
- Who verifies that revocation actually took effect in target systems?

If the organization can only answer "locked in the central system" without knowing whether target applications still accept access, a gap remains to be closed.

### 3.2. Divergent authentication policies across applications

One application requires MFA, another uses only passwords. One enforces strict account recovery, another allows resets via weaker procedures. Users can traverse the least-protected authentication path to reach the same data.

Centralizing authentication unifies baseline requirements and reduces how many places must implement and operate login mechanisms. However, legacy local login paths or old admin interfaces must be inventoried and controlled; if left open, central policies can be bypassed.

### 3.3. Permissions accumulating across role changes

When permissions are granted mainly via ad-hoc requests, organizations easily add new permissions without removing old ones. After several department transfers, a user may retain many permissions no longer needed.

Centralized permission governance helps when you need to know who approved a grant, why it was granted, how long it lasts, and when it was last reviewed. Moving every business rule into one system is not required; what may need centralizing first are approval workflows and the permission catalog.

### 3.4. Lack of visibility into workload identities

Development teams independently create service accounts, API keys, and pipeline secrets. Over time, the organization does not know which identities remain active, who owns them, or which systems use those credentials.

Centralization needs here may include a workload identity inventory, owner-assignment rules, environment separation, short-lived credential issuance, and trust relationship management. Centralizing IAM only for humans misses a critical portion of automated access.

### 3.5. Repeated integration and operational costs

Every team builds its own login, MFA, account recovery, session management, and permission UI. When requirements change, multiple teams modify the same type of functionality inconsistently.

That indicates an opportunity to provide shared IAM capabilities. Value comes not only from reducing duplicate coding effort, but from having an accountable team for configuring, operating, upgrading, and handling incidents for those capabilities.

### 3.6. Inability to answer cross-system audit questions

For example: "Who can deploy to production, through direct rights or by controlling a pipeline?" The answer may span source code systems, CI/CD tools, cloud accounts, and secret management platforms.

When data must be stitched together manually every time, centralizing the permission catalog, identity relationships, and audit events may be needed. Gathering login logs alone is insufficient; data on current permissions and permission changes is also required.

## 4. Deciding based on risk and practical needs

### 4.1. Application count is not the only threshold

There is no universal number like "once you hit five apps, you must centralize". An organization with few applications yet many administrators, sensitive data, and frequent personnel changes may need shared identity governance early. A temporary learning environment with mock data and few users has different needs.

Consider resource sensitivity, identity churn rate, interconnectedness, and consequences of flawed revocation or authorization.

### 4.2. Decision question matrix

| Question | Sign of high need | Potential priority action |
|---|---|---|
| Are departures or workload retirements handled cross-system? | Unknown where permissions remain; revocation time unmeasured | Authoritative identity source and lifecycle workflows |
| Are login policies consistent? | Paths bypassing MFA or weak account recovery exist | Federated authentication, auth method and exception management |
| Are privileges controlled? | Shared admin accounts, unbounded permission lifetimes | Personal identities, approvals, and privileged access management |
| Are automated identity owners known? | Unowned keys, shared service accounts | Workload identity and credential management |
| Are many integrations being rebuilt? | Each app implements identical IAM functions | Shared services and integration patterns |
| Is cross-app activity tracing required? | Cannot correlate identities, sessions, and actions | Unified identifiers, correlation IDs, and auditing |
| Is there capacity to run a shared platform? | No owning team, redundancy, or recovery procedures | Build operational capability before expanding dependencies |

This table is an analytical tool, not a scoring rule. A severe privilege risk may require immediate attention even while other aspects remain simple.

### 4.3. When can deployment scope stay narrow?

A standalone application with few users, no integration with other systems, and controlled account lifecycles may not yet require an organization-wide centralization program. Still, it needs proper authentication, least privilege, account revocation, and risk-appropriate auditing.

If the application is expected to join a larger ecosystem soon, prepare integration readiness: separate authentication logic from business logic, use stable identifiers, and avoid relying on email as the sole key for every relationship. This lowers future migration costs.

In many cases, partial centralization is a sensible choice: use a shared identity provider for authentication without immediately building a shared authorization engine for all business logic.

## 5. Choosing centralization boundaries

### 5.1. Define authoritative sources for each type of information

"Having a central system" does not mean every attribute is authored there. An authoritative source is the system responsible for establishing a given piece of information.

Examples:

- HR establishes employment relationships and employee status.
- Partner management processes establish contract durations and sponsors.
- Service owning teams establish workload purpose and environment.
- Permission grant workflows establish who receives sensitive roles.
- Business applications establish permissions on specific records or transactions.

Sync direction and conflict resolution must be specified. If two systems can both modify account status without precedence rules, a stale update could accidentally reactivate previously revoked access.

### 5.2. Centralize authentication, keep business permissions close to resources

Applications can trust authentication results from an identity provider while remaining responsible for checking permissions per request.

For example, someone holds the `finance-reader` role. That role does not answer whether the person may view tenant A's invoices or restricted invoices. The API must check resource relationships and relevant business conditions.

RBAC organizes permissions by role. ABAC can evaluate additional attributes such as tenant, environment, or sensitivity level. Attributes used for authorization must come from trusted sources with clear update workflows.

When multiple applications truly share one policy model, that decision logic can move into a shared service. Where domains have distinct semantics, forcing everything into a single `admin` role or overly generic permission set erases boundaries that need protection.

### 5.3. Separate identity domains with different lifecycles

Employees, customers, partners, and workloads do not necessarily share the same identity store or login policies. These groups differ in data sources, registration flows, recovery mechanisms, admin rights, and operational scale.

An organization can maintain multiple identity domains while centrally governing principles, integration standards, and auditing. What matters is defining which domain is accepted at which resource, along with conditions for mapping to permissions.

A validly authenticated customer identity must not be treated as an employee identity merely because both accounts share an email address. Likewise, development workload evidence must not automatically receive production permissions.

### 5.4. Identifiers and account linking must be explicit

Display names and emails can change; emails can also be reused per organizational policy. Relying solely on them to link accounts risks binding the wrong person to existing permissions.

Use stable identifiers designed by the identity source and store mappings across systems. In OIDC, the issuer and `sub` pair is critical for identifying the subject within token context. Do not assume `sub` is always identical across every app; some configurations issue different identifiers per client or client group.

During account migrations, verify ownership via trustworthy workflows. Do not automatically merge accounts with matching emails without evaluating the source and assurance level of that data.

## 6. Illustrative architecture

```mermaid
flowchart TD
    HR["HR and partner sources"] --> LIFE["Identity lifecycle processes"]
    LIFE --> IDP["Identity and authentication service"]
    LIFE --> PROV["Account provisioning and revocation"]
    USER["User"] --> IDP
    IDP --> APP["Application and app session"]
    PROV --> APP
    APP --> API["API checking resource permissions"]
    OWNER["Workload owning team"] --> TRUST["Identity and trust management"]
    WORK["Workload in runtime environment"] --> TRUST
    TRUST --> CRED["Issue scoped credentials"]
    CRED --> WORK
    WORK --> API
    POLICY["Role and policy administration"] --> APP
    POLICY --> API
    IDP --> AUDIT["Auditing system"]
    LIFE --> AUDIT
    TRUST --> AUDIT
    APP --> AUDIT
    API --> AUDIT
```

The diagram depicts conceptual responsibilities and relationships without requiring each box to be deployed as a separate product. Nor does it require APIs to call a central service on every access; credential verification and policy retrieval approaches should match security, latency, and availability needs.

Centralized login can support SSO and MFA for users. Workloads typically receive credentials via platform mechanisms or identity federation suited to the runtime environment. Both groups may share governance standards, yet automated tasks should not be forced to use employees' personal sessions or accounts.

## 7. Risks to address before scaling

### 7.1. Centralized points carry wide blast radius

A misconfiguration in trust policies or platform admin accounts can affect many applications. An identity provider outage can block users from logging in or stop workloads from obtaining new credentials.

Therefore, availability, redundancy, configuration backups, and recovery must match dependency levels. Having multiple servers does not guarantee recovery if all rely on one bad config, one compromised signing key, or one compromised admin domain.

IAM platform admin privileges must be restricted and audited. Sensitive changes—such as adding trusted issuers, changing recovery methods, or allowing a workload to assume a powerful role—should carry controls proportional to their impact.

### 7.2. Behavior when central services are unavailable

Do not merely state generally that "IAM has redundancy". Define what happens for each operation:

| Operation | Questions to clarify during an outage |
|---|---|
| New logins | Does another cluster or region serve them? If not, what error do users receive? |
| Active sessions | Do apps continue accepting sessions, and until when? |
| APIs receiving tokens | Can they verify locally using cached trust data or must they call an online service? |
| Workload credential issuance | How long do workloads retain valid credentials? Does auto-renewal depend on the failing component? |
| Emergency permission revocation | Is there a blocking path at target resources if the central sync channel is disrupted? |
| Operations needing stronger auth | If the additional auth step cannot run, does the system deny or defer the operation? |

An API validating JWTs locally may continue processing still-valid tokens while the issuing service is temporarily down, provided it already holds needed keys and trust configs. This depends on implementation, token lifetimes, and key refresh mechanisms. It also means account status changes may not immediately reflect in already-issued tokens.

Conversely, online token checks can reflect central state faster by design, yet introduce network, latency, and availability dependencies. No single choice fits every resource type.

Failure behavior must be decided according to risk. Do not bypass authentication or authorization just to keep systems running. For sensitive operations, denying or deferring when evidence is insufficient is a choice that must be explicitly designed.

### 7.3. Emergency access must be a controlled process

Some environments require break-glass access paths to recover the platform when normal admin channels fail. Such paths require narrow scope, accountable owners, credential protection, usage alerts, and periodic testing.

Do not turn high-privilege local accounts into daily login routes. After using emergency access, review actions and rotate or handle credentials per established procedures. Also verify that recovery steps do not depend entirely on the exact component needing recovery.

### 7.4. Synchronization is not always instantaneous

Account status, groups, roles, policy caches, and sessions may update at different times. A sync command succeeding on the sender side does not prove the target system has already blocked access.

Monitor errors, implement controlled retries, and reconcile states. Define how delayed or out-of-order events are handled, especially when they could reactivate an account or restore removed permissions.

### 7.5. Data centralization also requires limits

Identity catalogs and access logs contain potentially sensitive information. Restrict who can view them, what data is collected, and retention periods to actual operational need. Do not push all user attributes to every application merely because the central platform holds them.

For environments with specific data storage or sharing requirements, the architecture must account for applicable constraints before consolidating data in one place. Centralizing governance does not require all data to reside in one deployment region.

## 8. Phased transition roadmap

### Phase 1: Inventory current state and prioritize issues

Catalog applications, APIs, privileged accounts, and workloads in scope. For each system, document identity source, login methods, local access paths, how permissions are granted, owners, and revocation mechanisms.

Do not just count accounts. Understand actual access paths: does the app accept standalone API keys, do pipelines store secrets, do a group's permissions indirectly allow controlling a more powerful workload?

From the inventory, pick concrete problems such as overly long revocation windows, missing MFA on sensitive apps, or unknown service account owners. Priority problems determine which IAM capabilities to centralize first.

### Phase 2: Establish identity model and responsibilities

Define authoritative sources for each identity and attribute type. Specify identifiers, account mappings, owners, and permission approvers.

Divide responsibilities between the IAM platform team and application teams. The platform team may own authentication services; application teams remain responsible for checking resource permissions and terminating sessions per design. Do not let revocation responsibility fall into a gap between teams.

### Phase 3: Pilot with a meaningful scope

Select a representative group of applications to test login, accounts, permissions, and revocation. Do not measure success solely by a user completing one SSO login.

Scenarios to verify include:

- New users receive accurate initial permissions.
- Users changing duties have unnecessary old permissions removed.
- Disabled accounts are blocked within defined targets.
- Existing sessions and tokens behave as designed.
- Accounts are not mislinked when profile details change.
- Applications reject identities from unaccepted domains or tenants.
- Outages in shared components produce expected behavior.

For workloads, additionally verify that identities are issued to the right environment and task, credentials have appropriate scope, and pipelines do not receive permissions exceeding need.

### Phase 4: Expand and close legacy access paths

Onboard systems in waves, prioritizing by risk and feasibility. Each wave requires clear completion criteria covering accounts, permissions, sessions, logs, and incident operations.

After migration, remove or restrict legacy login paths and credentials per plan. If exceptions must persist, require an owner, justification, compensating controls, and review date. An unmanaged legacy access path can invalidate new policies.

Rollback plans must also account for permission changes. Restoring an old connection must not accidentally restore permissions of people revoked during the transition.

### Phase 5: Operate and continuously improve

Post-integration, monitor failed provisioning, permission drift, unowned accounts, revocation latency, and authentication incidents. Periodically test recovery capability and behavior during shared platform disruptions.

Centralization is a long-term operational capability. Without an owning team, change processes, and app support mechanisms, teams will continue creating custom access paths to solve immediate work.

## 9. Measuring results by actual access behavior

An IAM project can integrate many applications without reducing critical risk. Results must be measured where permissions are enforced.

| Metric | Useful interpretation | Pitfall to avoid |
|---|---|---|
| Effective revocation time | Duration from confirmed access termination event until covered access paths are actually blocked | Measuring only when the lock command was sent |
| Authentication policy coverage | In-scope login paths meeting policy, including admin and fallback routes | Counting only apps displaying an SSO button |
| Identities with owners | Active identities with a clearly accountable person or team | Treating whoever created the account years ago as default owner |
| Active exceptions | Exceptions with justification, expiration, and review status | Excluding exceptions from reports to make metrics look better |
| Permission drift | Discrepancies between approved permissions and actual permissions on target systems | Reading only central catalog data |
| Recoverability | Recovery time and functional level proven through drills | Checking only that a backup exists |

One way to express effective revocation time is:

```text
Effective revocation time
= Time in-scope access paths are blocked
  - Time revocation event is confirmed
```

Publish measurement scope: which apps, credential types, sessions, and verification methods. If an access path remains unblocked, record the result as incomplete rather than excluding it from metrics. Distributions and worst-case tails can be tracked to identify which system introduces delay.

Specific targets must be chosen by the organization based on risk and architecture. Do not set a revocation deadline and assume every self-contained token or independent session meets it without matching enforcement mechanisms.

## 10. Example: from fragmented accounts to unified governance

Suppose a company has an HR portal, an invoicing app, operations tools, and deployment pipelines. Employees must request separate accounts in each place. Offboarding happens via emails to teams, while pipelines use long-lived keys created by an engineer.

The organization spots three issues: inability to prove all permissions are revoked when employees depart, inconsistent MFA policies, and pipeline keys lacking clear operational ownership.

### 10.1. Initial centralization scope

The company may choose to:

1. Use employment relationship data as the input for employee account lifecycles.
2. Migrate in-scope apps to federated authentication and shared MFA policies.
3. Build status synchronization workflows and revocation verification at each app.
4. Keep invoice permission checks inside the business API.
5. Issue dedicated workload identities for pipelines, scoped by service and deployment environment.
6. Correlate logs across triggering user, pipeline session, and deployment actions.

The company does not immediately need to build a shared authorization engine describing every invoice state. What needs solving first are identities, login paths, access lifecycles, and deployment permissions.

### 10.2. Completion criteria for an integration wave

For the invoicing app, successful login is only part of the work. The integration must prove users do not mislink accounts, cannot access out-of-scope tenants, do not retain old permissions after duty changes, and cannot bypass via uncontrolled login paths.

For pipelines, verify identity evidence is accepted only from authorized jobs and environments. Pipeline configuration edit permissions must also be evaluated, because anyone controlling the pipeline can exercise its permissions.

### 10.3. Handling an offboarding scenario

When an employee leaves the organization, an event from the authoritative source triggers account and permission revocation. Target systems return outcomes for reconciliation. Valid sessions or tokens are handled per each system's mechanisms within defined limits.

Pipelines continue running under dedicated workload identities if the tasks remain needed. The departed employee's pipeline management permissions are removed; ownership continues with the operations team. Thus, personal lifecycles and automated task lifecycles are governed cleanly.

## 11. Common mistakes

| Mistake | Consequence | Better approach |
|---|---|---|
| Equating centralization with one single server | Single outage impacts many systems | Unified governance alongside redundancy and recovery design |
| Treating SSO as all of IAM | Old accounts, permissions, and sessions can persist | Integrate authentication with lifecycle and reconciliation processes |
| Putting all users into one trust domain | Mixes customers, employees, and partners | Define boundaries, issuers, and acceptance conditions |
| Moving all business permissions into one global role | Permissions too broad or detached from real resources | Separate shared permissions from app-level business checks |
| Focusing only on human identity | Service accounts and pipeline keys remain unmanaged | Cover workload identities and workload control paths |
| Using email to auto-merge all accounts | Risk of linking wrong person to existing permissions | Use verified identifiers and mappings |
| Leaving local logins open indefinitely unmanaged | Central auth policies get bypassed | Close old paths or govern time-bound exceptions |
| Skipping permission checks during IAM outages | Access left unprotected during incidents | Define failure behavior by risk and drill it |
| Treating a sent revoke command as complete | Target systems may still accept sessions or tokens | Verify at actual access paths |
| Failing to assign a platform operating team | Slow integrations, stale configs, growing exceptions | Assign clear ownership, support, and change management |

## 12. Conclusion for decision making

Consider centralizing IAM when fragmented management leaves the organization unable to reliably control access lifecycles, authentication policies, privileges, or auditability. The need may arise early in sensitive systems even when application counts are small.

Start with an identifiable, measurable problem: slow revocation, inconsistent login paths, unapproved permissions, or unowned workload credentials. Select appropriate shared capabilities to solve that problem alongside clear responsibilities for integrated applications.

A well-grounded centralization plan should answer five questions:

1. Which source has authority to establish identities and their status?
2. Which parts of authentication, provisioning, and permission governance will be shared?
3. What resource permissions must applications continue checking and enforcing?
4. When a central component fails or an identity is compromised, how is access controlled?
5. What evidence demonstrates permissions were granted accurately, revoked properly, and remain traceable?

Centralization delivers value when the organization controls access more consistently across normal operations, lifecycle changes, and incidents. The number of apps connected to a shared platform is an implementation metric; actual access control is the outcome to manage.
