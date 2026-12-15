# Decentralized IAM

## 1. What is decentralized IAM?

**Decentralized IAM** is a way of organizing identity and access management in which multiple domains or units hold responsibility and autonomy over well-defined parts of IAM. Each domain can manage its own identity sources, access policies, account lifecycles, or enforcement points, while still requiring shared rules and trust contracts when connecting with other domains.

A domain can be a business unit, partner organization, product system, tenant, or operational region with an appropriate governance boundary. One should not assume every microservice must become an independent IAM domain.

For example, the HR domain manages employee status, the learning domain manages course permissions, and the finance domain manages document permissions. The learning domain can trust authentication evidence from the employee source while still deciding for itself which courses that person may view or grade.

The key point is **delineating decision authority and responsibility**, not merely placing multiple servers or multiple database replicas in different locations.

In this article, decentralized IAM is used in the sense of domain-decentralized IAM architecture and governance. It does not inherently mean using blockchains, decentralized identifiers, or user identity wallets.

## 2. Concepts that are easily confused

| Concept | Focus | Relationship to decentralized IAM |
|---|---|---|
| Centralized IAM | One primary governance hub controls identities or policies | A choice about management authority; can still deploy multiple instances |
| Distributed deployment | Software components and data span multiple nodes or regions | Does not automatically create domain autonomy |
| Domain-decentralized IAM | Multiple domains own responsibility for specific IAM parts | Primary scope of this lesson |
| Federation | Accepting identity evidence across an established trust relationship | A way to connect domains; does not automatically distribute all governance |
| Hybrid model | Combining shared governance with domain-level decisions or enforcement | Often useful when both consistency and autonomy are needed |
| Subject-controlled identity and related technologies | A specific model for creating, holding, or presenting identity evidence | May participate in the architecture but is not synonymous with decentralized IAM |

SSO does not dictate the entire architecture either. An organization can have centralized SSO with per-domain authorization. Conversely, multiple IdPs without trust contracts or shared governance may simply create fragmented account silos.

One cannot conclude an architecture is secure or highly available solely from the label "decentralized." It is necessary to examine which authorities are split, which sources are trusted, and which dependencies remain shared.

## 3. Clearly choosing which parts are decentralized

IAM comprises multiple functions that can be partitioned in different ways:

| Function | One possible partitioning | Question to answer |
|---|---|---|
| Identity source | Each organization maintains subjects under its responsibility | Who confirms status and which identifier is authoritative? |
| Authentication and MFA | Each domain's authentication source executes per shared requirements | Does the receiving domain accept that assurance level for this operation? |
| Authorization | The resource domain decides permissions on its own resources | Who may edit policies and who approves privileges? |
| Provisioning and lifecycle | The subject source emits events; target domains enforce local state | How is revocation propagated, confirmed, and reconciled? |
| Workload identity | Each environment manages workload identities within scope | Which workloads does the target service trust and which actions are allowed? |
| Audit | Domains record evidence at decision and enforcement points | How to investigate across domains while still minimizing data? |
| Platform governance | May retain shared standards, inventories, and processes | Which standards are mandatory and who has authority over exceptions? |

An illustrative model is governing the employee source and common protection requirements centrally, while delegating resource-level permissions to business domain owners.

This enables teams who understand the business to manage fine-grained permissions, while avoiding each domain inventing a completely different authentication standard. The right degree of decentralization depends on organizational structure, risk level, operational capacity, and practical constraints.

## 4. Logical architecture and responsibility boundaries

The diagram below illustrates shared governance while keeping authorization decisions in each resource domain:

```mermaid
flowchart TD
    G[Shared governance and protection requirements] --> W[Employee identity source]
    G --> P[Partner identity source]
    G --> L[Learning domain]
    G --> F[Finance domain]
    W -->|Identity evidence per contract| L
    P -->|Accepted identity evidence| L
    W -->|Identity evidence per contract| F
    L --> LP[Course permission decisions and enforcement]
    F --> FP[Document permission decisions and enforcement]
```

The arrows represent logical responsibility or trust relationships, not necessarily all network calls on every request. The fact that the learning domain accepts a partner source does not mean the finance domain automatically accepts that source as well.

Within a domain, there may be:

- An intake and verification point for identity evidence.
- Storage for domain-owned attributes or entitlements.
- A policy evaluation component.
- Enforcement points near APIs, services, or resources.
- Channels for state updates, revocation, and audit.

These components can live inside one application or be deployed as separate services. There is no need to split every function into an independent system just because the architecture has multiple domains.

## 5. Trust contracts between domains

Trust must answer concrete questions, not merely have a `"trust=true"` setting.

| Contract element | What must be specified |
|---|---|
| Issuing source | Which issuer or source is accepted, and who manages it |
| Audience / recipient | Which clients, services, and resources the token, message, or data is intended for |
| Identifier | How subjects are distinguished in source, tenant, and domain context |
| Evidence | Message type, how integrity, lifetime, and context are verified |
| Attributes | Which claims have a trusted source, their meaning, and freshness |
| Authentication level | Which authentication requirements suffice for each action type |
| Delegated authority | What the external source may assert versus what the receiving domain decides itself |
| Lifecycle | How status changes, revocation, error handling, and reconciliation are communicated |
| Changes and incidents | How keys are rotated, trust is revoked, metadata is updated, and investigations are coordinated |

A party authorized to confirm "this is an employee of organization A" does not inherently have authority to grant administrative roles in organization B.

Identifiers must also have context. Two sources may both use the subject value `123` for two different subjects. The receiving domain needs an appropriate linking key, typically combining the issuer with the identifier and relevant tenant boundary.

Matching emails alone is not sufficient evidence to link two accounts. Account linking requires its own verification and conflict-handling process, especially when emails can change or be reused.

### Trust is not implicitly transitive

If domain A accepts identities from B and B accepts C, A does not automatically have to accept all subjects or all claims from C. If a broker or federation chain is used, the contract must specify the origin, attributes, and scope that the broker is permitted to forward or assert.

Do not let a weakly protected domain become a bypass path to obtain permissions in a sensitive domain simply because both connect to the same broker.

## 6. Cross-domain access flow

Suppose a partner instructor accesses the grading API of the learning domain:

1. The application uses the authentication or token issuance flow configured for the integration.
2. The identity source authenticates per its contract and generates appropriate evidence.
3. The receiving domain verifies the issuer, audience, lifetime, and conditions of that evidence type.
4. The receiving domain maps the subject using a contextual identifier, not solely by display name or email.
5. Attributes from the external source are mapped under a bounded contract.
6. The learning domain retrieves entitlements and resource relationships under its responsibility.
7. The decision point evaluates the specific action on the specific course.
8. The enforcement point permits or denies and records required evidence.

Valid authentication evidence does not bypass authorization steps. Belonging to the partner instructor group also does not grant default permission to grade every course.

If the original token is not intended for the learning API, do not forward and accept it simply because it carries a valid signature. Use a supported and approved issuance or evidence-exchange flow to obtain a credential with the right purpose, audience, and scope.

The steps above are an illustrative logical flow. Not every request needs to call the IdP directly; local verification or status-service checks depend on the credential type and system requirements.

## 7. Authorization in the resource domain

One benefit of decentralization is that domain owners can manage policies close to the business logic. However, the domain must take responsibility for both deny decisions and missing-data cases.

Illustrative logic for a grading action:

```text
Permit grade_course when simultaneously:
    identity evidence is valid for the learning API
    identity source is accepted for the partner instructor group
    subject is permitted to operate in the checked context
    learning domain has assigned the subject to the specific course
    action is within the granted credential scope
    additional policy conditions are satisfied

If required evidence is missing or no valid relationship exists:
    do not grant permission for this action
```

This is illustrative logic, not the syntax of a specific policy engine.

External roles or groups must be mapped with scope. Receiving an `admin` claim from a partner IdP is no reason to create platform administrator privileges in the receiving domain. If administrative delegation is allowed, it must specify which party may administer which resources and within what limits.

For APIs, permission checks must bind to the resource object and action, not merely whether the caller is signed in. A gateway may perform partial checks but does not inherently know all business relationships inside the service.

Permissions to edit policies, assign roles, and approve privileges are also sensitive permissions. Decentralizing to a domain does not mean every domain operator gets unlimited self-escalation.

## 8. Identity lifecycle and permission revocation

Federation does not automatically solve provisioning or deprovisioning. An application might create a local account on first sign-in and then retain sessions and entitlements longer than the state at the identity source.

It is necessary to determine which source is authoritative for each state:

- The employee source manages employment relationships and statuses within its scope.
- The learning domain manages course assignments.
- The finance domain manages document approvals.
- The workload platform manages service lifecycles and related credentials.

Changes at one source must be propagated and applied to the affected places. Depending on requirements, this can combine event notifications, scheduled synchronization, and state reconciliation.

### 8.1. Handling distributed systems

Events can be delivered repeatedly, late, or out of order. Receivers must process idempotently and have rules to determine valid versions or ordering within the source and object scope.

Do not arbitrarily compare a version number from source A with a version number from source B as if they belonged to the same sequence. Owners of each state type and merge rules must be clear.

An older "account active" event arriving after a disable event must not automatically restore the account simply because it arrived later on the queue.

### 8.2. Revocation lag

Revocation at the source does not necessarily take effect immediately at every enforcement point. Latency can involve application sessions, issued tokens, policy caches, replication, and sync schedules.

The architecture needs a clear target for the time from revocation decision until each layer stops accepting the associated permissions, along with measurement methods and handling for incomplete cases.

Monitor pending event counts, event age, failed targets, and reconciliation results. The queue accepting an event is just one milestone; it does not prove the target service has enforced loss of access.

## 9. Tokens, sessions, and trust configuration

### 9.1. Verifying credentials per contract

For signature-verifiable credentials, the receiving point must use managed trust configuration and check issuer, audience, lifetime, and constraints for that credential type. A valid signature from an arbitrary source is not enough.

Do not let unverified data inside a token self-select a new trusted key source or issuer. Algorithm, key, and metadata configuration must be controlled according to the protocol and deployment in use.

For opaque tokens or credentials requiring state lookups, the verification service is also a dependency that must be protected and monitored. Self-contained tokens and lookup tokens have different operational characteristics; do not choose based solely on the number of network calls.

### 9.2. Caching and key rotation

Caching public keys or configurations can reduce dependencies on the request path, but requires staleness limits, refresh procedures, and handling for unknown keys.

Key rotation must coordinate issuance timing, verification key distribution, and still-valid credentials per design. A stale cache can cause mass rejections or retain revoked trust configuration longer than intended.

Do not turn key or policy update failures into conditions for skipping verification. Degraded modes must be designed in advance with clear scope and duration.

### 9.3. Sessions do not terminate simultaneously on their own

A user can have a session at the IdP and multiple separate application sessions. Ending one session does not automatically prove all sessions and tokens in other domains have become invalid.

Integration contracts must describe logout, revocation, timeout, and remaining limits. For severe security events, dedicated coordination mechanisms may be needed rather than simply performing logout in a single application.

## 10. Availability and behavior when dependencies fail

Decentralization can reduce governance dependence on one hub, but also creates more state sources and synchronization channels to operate. A shared broker, shared key store, or shared employee source can still be a critical dependency for multiple domains.

Distinguish the request-serving path from the administrative and configuration-update path. If an enforcement point has valid local trust configuration, credentials, and policies, some functions can continue by design even if the administrative path is temporarily disrupted. Functions requiring the latest state might not be able to continue.

| Condition | Behavior to define in advance |
|---|---|
| Source IdP unavailable | How are new logins, refreshes, and existing sessions affected? |
| Authorization decision service unresponsive | Which actions must deny, and which cache may be used if any? |
| Revocation events delayed | How remaining valid access is bounded and impacts are communicated |
| Key configuration not updated | How unverifiable credentials are handled |
| Audit store congested | Behavior per evidence-logging requirements of each operation |
| A domain is network-isolated | Which scope can still operate without exceeding the contract? |

Do not apply a system-wide "if IAM service fails, allow through" rule. A caching fallback, if accepted, must preserve exact subject, resource, action, version, expiration, and relevant conditions. Caching an old decision is not perpetual access permission.

Sensitive administrative operations may require fresher conditions and higher assurance than low-sensitivity reads. The architecture must document these differences instead of applying one degraded behavior to every request.

## 11. Workload identity and cross-domain data protection

Workloads also need domain-scoped identifiers and permissions, such as a learning service calling a storage service or a reporting job calling a finance API.

Workload identity, operational owner, environment, target resources, and credential lifecycle should be explicitly defined. Do not share one organization-wide admin secret across all services just to avoid configuring multiple trust relationships.

Authenticating a channel or proving a workload holds a valid credential does not yet decide every business action. The target service must still check permissions for the resource and intended purpose. If the workload acts on behalf of a user, preserve the distinction between service identity and the associated delegation.

Domain decentralization also helps limit shared identity data. The learning domain may only need contracted identifiers and relevant entitlements; it does not need to copy the entire HR profile or all of the subject's groups.

Copies of attributes create additional responsibility for freshness, correction, retention, and privacy. Identity connectivity diagrams should show what data crosses boundaries, not just arrows indicating where tokens are sent.

## 12. Shared governance and investigability

A decentralized architecture still needs minimum standards and clear owners. Areas that can be standardized include credential protection requirements, claim definitions, authentication levels, role mapping principles, tenant management, trust change workflows, and incident coordination.

Shared standards do not necessarily require every domain to use the same product. What matters is verifiable behavior and evidence at connection boundaries.

An illustrative division of responsibilities:

| Governance party | Primary responsibilities |
|---|---|
| IAM platform team | Supported integration protocols, tooling, configuration templates, and trust inventory |
| Identity source owner | Accuracy of statuses, identifiers, attributes, and events belonging to the source |
| Resource domain owner | Business policies, entitlements, enforcement, and permission checks |
| Security and governance team | Common requirements, exception approvals, and incident coordination |
| Integration operators | Sync monitoring, key rotation, alerting, and reconciliation |

To investigate across domains, it must be possible to correlate authentication results, authorization decisions, policy versions, and actual operations within permitted scope. A controlled correlation ID can help, but tokens, secrets, or full profiles should not be logged just to join data.

Monitor authentication errors, authorization denials, technical errors, decision latency, policy staleness, and revocation latency separately. A spike in denial rates may be due to a bad mapping or faulty data source, and does not by itself prove a domain is under attack.

## 13. Three-domain design example

A platform has an employee domain, a learning domain, and a finance domain. In addition, the learning domain needs to onboard instructors from a partner organization.

An illustrative design could choose:

1. The employee source asserts identities and statuses under the organization's responsibility.
2. The partner source is trusted only for the subject group and attributes agreed with the learning domain.
3. The learning domain holds per-course instructor assignments and decides grading permissions.
4. The finance domain holds document permissions and does not automatically accept the partner source merely because the learning domain accepted it.
5. Workloads use dedicated credentials tailored to their target APIs, with permissions scoped to their function.
6. Disable statuses and permission changes are propagated, reconciled, and tracked for enforcement time.

If the partner adds someone to the `instructor` group, the learning domain can use that information per the approved mapping. That person still needs a local assignment relationship to grade a specific course.

If the partner group is renamed to `admin`, the system does not automatically map it to platform administration. Mapping contracts rely on defined source, semantics, and scope, not just role string literals.

If an instructor is disabled at the source while an application session still exists, the revocation workflow must handle remaining active sessions and permissions per design. Incomplete offboarding status must not be hidden under a "federation connected successfully" message.

## 14. Rollout approach and verification scenarios

When bringing a new domain into the architecture, you can start with a small resource scope, a minimal claim contract, and low-sensitivity permissions, then expand once trust, mapping, lifecycle, and operations are verified.

Both allowed permissions and denied boundaries must be tested. Comparing old and new decisions can support migration, but running parallel observation must never grant extra permissions to live requests.

| Scenario | What to verify |
|---|---|
| Two issuers emit the same subject value | Two subjects are not erroneously linked |
| Same email in two sources | Accounts are not auto-linked without sufficient evidence |
| Valid token for the wrong target API | Receiving point does not accept solely based on signature |
| Privileged role claim from partner | Does not exceed approved mapping and authority |
| Partner source trusted by domain A but not domain B | Trust does not expand transitively |
| User has role but no relationship to resource | Object-level authorization is still enforced |
| Disable event arrives before older active event | State is not wrongly restored due to arrival order |
| A sync or revocation target is failing | Incomplete state, reconciliation, and owner handling exist |
| Key rotation while old credentials remain valid | Verification and refresh behave per design |
| IdP or authorization decision service disrupted | Protection conditions are not bypassed outside approved fallback |
| Stale policy or claim cache | Staleness limits and revocation targets are upheld |
| Logout in one application | Does not claim all cross-domain sessions ended without verification |
| Workload calls API in another environment or tenant | Audience and permission boundaries are still enforced |
| Investigating a cross-domain action | Relevant evidence can be found without exposing credentials |

Decentralized IAM is valuable when domain autonomy is paired with verifiable trust contracts and responsibilities. Identity sources assert what falls under their authority, resource domains retain their authorization decisions, and shared governance and operations ensure boundaries hold as states, keys, and organizations change.
