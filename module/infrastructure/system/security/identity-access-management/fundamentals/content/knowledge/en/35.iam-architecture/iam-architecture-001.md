# Centralized IAM

## 1. What is centralized IAM?

**Centralized IAM** is an architecture in which a set of identity and access management capabilities is organized around shared authoritative components: an identity store, authentication services, authorization policies, lifecycle workflows, or administrative tooling. Applications consume these capabilities instead of each application independently maintaining its own full set of accounts, passwords, MFA, and entitlement workflows.

For example, an organization has a learning portal, a documentation system, and a support tool. With fragmented IAM, each place has different accounts and recovery mechanisms; offboarding an employee must be handled in multiple places. With centralized IAM, applications can share an identity source and sign-in service, while provisioning, revocation, and auditing are coordinated through a unified process.

Centralization here refers to **authority, policy, and governance responsibility**, not necessarily a single server or a single database. An IAM platform can have multiple instances, multiple deployment regions, local verification points, and failover mechanisms while still being centrally governed.

Nor should centralized IAM be understood as "every request must call a central server" or "the IdP decides every permission on every resource." Two architectural decisions need to be kept separate:

- Who governs and issues identity information, policies, and entitlements?
- Where and when do access control decisions and enforcement take place?

## 2. Which capabilities can be centralized?

| Capability | Part that can be centralized | Responsibility still needed in consuming systems |
| --- | --- | --- |
| Identity store | Stable identifiers, attributes, source linking | Correct mapping of accounts, namespaces, and tenants |
| Authentication | Sign-in, MFA, recovery, assurance levels | Verifying results and protecting application sessions |
| SSO/federation | Trust, client registration, claim issuance policies | Checking issuer, audience, and appropriate transaction bindings |
| Account provisioning | Downstream create, update, and disable workflows | Applying changes and providing verification results |
| Entitlement management | Roles, entitlements, approvals, access reviews | Object-level permissions and business conditions of resources |
| Policy | Shared rules, versioning, publishing, and change control | Complete enforcement along protected access paths |
| Audit | Event aggregation and entitlement change investigation | Emitting semantically accurate events and protecting sensitive data |
| Workload identity | Issuing and managing lifecycle of machine/service identities | Verifying caller, audience, and downstream access permissions |

Not all capabilities are required to live inside a single product. An HR system can be the authoritative source for employment status, an IdP can manage authentication, and a governance system can coordinate entitlement approvals. The architecture can still be centralized if data ownership, synchronization flows, and boundaries are clearly defined.

### 2.1. Distinguishing models that are often conflated

| Model | What is centralized | What cannot yet be inferred |
| --- | --- | --- |
| Shared directory | Part of account data | That MFA, sessions, and application permissions are unified |
| Centralized authentication/SSO | Sign-in and trust with the IdP | That object-level permissions are checked correctly |
| Centralized entitlement governance | Granting, approving, and reviewing entitlements | That every runtime decision must call a remote PDP |
| Centralized authorization decisions | A shared policy decision service | That enforcement points in applications can be skipped |
| Centralized lifecycle | Joiner, mover, leaver orchestration | That all existing sessions and tokens are revoked immediately |

A system with SSO where administrative privileges are assigned manually and not revoked in the application still lacks a fully managed access lifecycle.

## 3. Components in a reference architecture

### 3.1. Identity sources and identity store

Authoritative sources provide information within their scope: the HR system for employment relationships, partners for a set of federated identities, and operations platforms for workloads. The identity store normalizes identifiers and links sources according to designed rules.

Do not merge two accounts simply because they share the same email or name. Mapping requires evidence, namespaces, and conflict-handling rules. A linking error in a central store can propagate across many applications.

### 3.2. Identity Provider and authentication services

The IdP performs or orchestrates authentication, applies MFA/step-up according to policy, and delivers results to applications. Credential enrollment, recovery, and authentication method administration are also critical parts of this security domain.

Centralizing authentication keeps applications from having to receive user passwords to verify them directly, but creates a high-sensitivity zone. If the recovery flow at the IdP is weak, MFA on the primary sign-in flow can be bypassed via another path.

### 3.3. Entitlement and policy management

Entitlements describe granted access capabilities; RBAC and ABAC are ways of representing or evaluating permissions. A central platform can manage shared roles, membership relationships, approval workflows, and policies for resource domains.

Roles must be scoped by application, tenant, and domain. The string `admin` should not mean administering every system merely because it was issued by a shared IdP. A trusted issuer does not replace checking the meaning and scope of a permission.

### 3.4. Decision points and enforcement points

The **Policy Decision Point — PDP** makes a decision based on subject, action, resource, context, and policy. The **Policy Enforcement Point — PEP** enforces the decision at the appropriate gateway, service, method, or data access layer.

The PDP can reside in a central service or be deployed locally with centrally published policies. The PEP must be present on the actual access path to the resource; a correct decision that is not enforced still fails to protect the system.

### 3.5. Provisioning, governance, and audit

Provisioning creates and synchronizes accounts/memberships with target systems. Governance defines who can request, who approves, and when access reviews are needed. Audit records changes and decisions to explain access.

The three functions are related but do not substitute for one another. A "disable request sent" event in the audit log does not prove that the connector actually disabled the account in the target application.

## 4. Separating the administrative path from the access-serving path

A useful lens is separating two groups of activities:

| Activity group | Examples | Key design requirements |
| --- | --- | --- |
| Administration and state distribution | Creating accounts, approving roles, publishing policies, changing trust, rotating keys | Strict authority, change control, audit, and consistency |
| Serving access transactions | Sign-in, token issuance, token verification, authorization decisions, enforcement | Latency, availability, load limits, freshness, and failure handling |

Systems may use different control plane/data plane terminology for each component. What matters is identifying which operations depend synchronously on what, and which administrative operations can alter effective access.

For example, an application verifying tokens using an already-trusted key set may continue handling some requests when the IAM administrative UI is down. However, new sign-ins, token refreshes, or permission updates may still depend on central services.

Separating deployment and administrative privileges for these paths helps reduce the risk of an administrative UI outage halting the entire runtime, while also limiting the ability of a business application to modify central IAM configuration.

## 5. Sign-in and API access flows

### 5.1. Centralized sign-in flow

For example, an application using OIDC with an appropriate flow:

```text
User → application → IdP
                      │
                      ├─ authentication and MFA per policy
                      └─ return result per protocol

Application verifies result → binds to the right account → creates local session
```

The application must use proper libraries/protocols and verify the issuer, audience, expiration, and corresponding transaction bindings. Do not merely decode a JWT and trust fields in the payload.

OIDC provides an identity layer on top of OAuth 2.0; OAuth 2.0 itself is not an identity sign-in protocol. SAML can serve federated sign-in under a different model. Choosing a protocol does not automatically solve account provisioning or object-level permissions inside the application.

### 5.2. API call flow

At a conceptual level:

```text
Caller presents API credential
  → API/gateway verifies credential and context
  → service determines actual resource, action, and tenant
  → applies authorization decision
  → performs only permitted operations
  → emits required observability events
```

APIs require credentials appropriate for the recipient; do not use an application's ID token as a universal access token for all APIs. If one service calls another service, distinguish the calling workload's identity from the user it represents, if any.

Forwarding the raw token across multiple services is not a default delegation design. Audience, delegation scope, and permissions at each hop must be defined. Nor does a valid workload automatically have permission to read every resource on the internal network.

### 5.3. Gateways do not replace object-level permissions

A gateway can verify tokens and block unauthorized routes, but usually does not fully know who owns a record or which tenant a record belongs to. The service must check permissions on the actual resource, even when the request came through a gateway.

Do not trust a header like `X-User-Id` just because its name looks internal. If the architecture uses identity headers from a proxy, it must strip forged external data, authenticate the transport/caller, restrict bypass paths, and protect the header's semantics. Internal endpoints, batch jobs, and consumers also need appropriate enforcement boundaries.

## 6. Choosing where authorization decisions are made

### 6.1. IdP issues claims, application decides

The IdP or token service issues a bounded set of claims. The application verifies the token and applies local policies based on claims and resource data.

The advantage is that requests do not necessarily call central IAM every time, latency is easier to control, and the application can use readily available business data. The trade-off is that permissions in tokens can become stale and logic across multiple applications must be kept consistent. Do not emit all groups or full profiles just so every service can infer permissions on its own.

### 6.2. PEP calls a central PDP

The application sends a decision request to the PDP with the required verified data. The PDP uses appropriate policies and attribute sources and returns a decision, enforcement obligations, and necessary metadata.

The advantage is more centralized policy management and decision observability, with the ability to use fresh state. The trade-off is that each request depends on the latency, availability, and capacity of the PDP and attribute sources. A central PDP still does not know the true resource if the PEP sends incomplete or untrusted data.

### 6.3. Centrally governed policy, local evaluation

The center publishes versioned policies/attributes to a local engine, library, or sidecar component near the application. Decisions happen close to the resource, while change processes and governance remain centralized.

The advantage is fewer network dependencies on the request path. The trade-off is needing to control policy bundle origin, versioning, freshness, integrity, and distribution status. An instance receiving policies late can produce different results from an already-updated instance.

| Option | Central dependency per request | Key challenges |
| --- | --- | --- |
| Claims and application policy | Can be low | Stale claims, distributed authorization logic |
| Remote PDP | Higher | Latency, load, dependency failures, input completeness |
| Local engine with distributed policy | Can be low | Version synchronization, attribute data, and invalidation |

An organization can combine options based on risk. For example, low-sensitivity reads use time-bounded verified state, while privileged changes require decisions with fresher data. Specific conditions must be clearly designed; do not fall back to a broader-permission path when the primary path fails.

## 7. Access lifecycle under centralized management

### 7.1. Joiner: granting access for newcomers

The authoritative source records a new identity; IAM links the right subject, creates accounts or memberships, and grants entitlements per workflow. Applications receive needed data rather than copying the entire source profile by default.

Initial roles must be based on policy and appropriate approvals. Successfully creating an account does not mean having sufficient permissions; nor should broad roles be granted just to avoid provisioning errors during onboarding.

### 7.2. Mover: changing roles or organizational units

When someone transfers teams, the system must consider both new permissions to grant and old permissions to revoke. Adding new roles without removing old ones creates privilege creep even when identities are centrally managed.

Direct permissions in applications, resource ownership, and exceptions must be included in review processes. If IAM only manages roles provisioned through one connector, it must know which other permission-granting paths remain outside its visibility.

### 7.3. Leaver: terminating access

Termination workflows must handle accounts, sessions, grants, personal credentials, memberships, and downstream permissions within managed scope. A "disabled" status in a directory does not automatically invalidate self-contained tokens or existing application sessions immediately.

Revocation latency targets and evidence at each target system are needed. Event emitted, queue accepted, and connector called API are different milestones from "application denied access." Jobs must surface pending or failed targets.

## 8. Consistency, caching, and permission revocation

### 8.1. Multiple effective clocks exist

A permission change can pass through the identity source, governance, IAM store, token issuance, PDP cache, and application cache/session. The freshness observed at the enforcement point depends on the entire path actually used.

Illustrative example:

```text
09:00:00  Permission revoked in the management system
09:00:10  Connector updates membership in the application
09:01:00  A decision cache expires
09:05:00  Old access token expires if no other revocation check exists
```

These timestamps are examples, not recommended durations. If the API relies solely on the old token, the connector update at 09:00:10 does not make the API aware of the change at that moment.

### 8.2. Caches need a contract

Decision caches must bind to the data that alters the meaning of the decision: subject, action, resource, tenant, relevant context, and policy/attribute version per design. A cache key containing only user ID can reuse `allow` for the wrong resource.

Expiration, invalidation, maximum staleness, and handling when unable to refresh must be defined. Do not retain an allow decision indefinitely because the PDP is failing. If using a last-known-safe policy, define the trusted source, scope of operations, and allowed duration of use.

### 8.3. Revocation is more than token expiry

Short-lived tokens can reduce the stale-information window, but do not automatically handle all sessions, refresh tokens, API keys, and caches. Revocation mechanisms may include state lookups, introspection when appropriate for the token type, session/permission versions, or other system-supported mechanisms.

The time when a change takes effect at the enforcement point must be measurable. Do not claim instant revocation simply because a central admin API returned success.

## 9. Availability and blast radius

### 9.1. Centralizing authority increases platform criticality

If many applications depend on the same IdP, an IdP outage can cause widespread failures for new sign-ins. A misconfigured policy or a compromised central admin account can also impact many resources.

Not only IAM processes must be examined, but also databases, caches, DNS, time synchronization, keys/certificates, networking, and attribute sources. Multiple instances of an IAM application sharing a single dependency can still have a common point of failure.

### 9.2. Defining behavior when individual components fail

| Failure | Behavior to define in advance |
| --- | --- |
| IdP unresponsive | Which sign-in/refresh flows fail; under what conditions existing sessions continue |
| Remote PDP timeout | Deny or use valid policy/cache within designed scope |
| Unable to fetch new keys | Use existing trusted key set per defined lifecycle; handle unknown keys safely |
| Provisioning out of sync | Monitor backlog, limit impact, and track incomplete revocation status |
| Attribute store unavailable | Handle undetermined required attributes; do not treat as satisfied |
| Audit pipeline failure | Buffering, alerting, and behavior for operations requiring mandatory evidence |

There is no single fallback choice for every action. However, a dependency failure must never turn into proof of authorization. If a degraded mode exists, it must be bounded by action type, freshness, and accepted risk.

### 9.3. Recovery and emergency access

The architecture must test failover, data recovery, key recovery, and verify that revoked permissions are not resurrected from old snapshots. Recovered policies and identities must reach a sufficiently fresh state before reopening related access paths.

Break-glass mechanisms, if needed, must be separately protected, limited in scope and duration, with usage controls and audit. Do not create an unmonitored shared admin account just to have a backup path when the IdP is down.

## 10. Protecting the administrative domain and trust boundaries

Permissions to modify trust, grant roles, reset MFA, or issue credentials can change who gets into many systems. They must be managed as privileged access, with strong authentication, least privilege, separation of duties, and appropriate change control.

An application that needs to verify tokens does not thereby need permission to read password hashes, modify users, or fetch signing keys. A connector should only have permissions on the objects and operations it manages. Admin APIs must be separated from business access paths and have evidence of who acted.

Trust between applications and IAM must be explicitly configured and verified. Do not blindly trust an arbitrary issuer supplied by a request; do not accept any public key merely because it can be fetched over the network. Key, secret, and metadata rotation need procedures that prevent verification gaps or continued trust in revoked material.

In multi-tenant systems, scope checks must exist in both administration and runtime. An administrator of one tenant must not be able to escalate privileges into another tenant by sending a different tenant ID in the request.

For workloads, use dedicated identities for services or tasks rather than developers' personal accounts. Define issuer, lifetime, permissions, and owner; do not use a single omnipotent secret shared across all services just to reduce the number of identities to manage.

## 11. Privacy and observability in a centralized platform

### 11.1. Centralization does not mean sharing all data

Central IAM can observe identity relationships and activity across many applications. Claim issuance must be restricted per recipient, identifiers scoped appropriately, and tokens must not become replicas of user profiles.

Centralized logs should retain necessary evidence for authentication events, permission changes, and access decisions, avoiding raw tokens, cookies, secrets, or full personal attributes. Pseudonymous identifiers in audit logs still require protection because they can correlate behavior over time.

### 11.2. Observing outcomes, not just processes

Useful signals include sign-in completion rate, federation errors by connection, token issuance latency, authorization evaluation errors, policy freshness, provisioning latency, and time from revocation request to denial at the application.

Separate authentication failures, policy-compliant denies, and dependency errors. An increasing deny rate is not automatically an incident; nor does a decreasing deny rate automatically prove better policy, because an overly broad grant change can lower the number of denials.

Correlate events across change sources, IAM, connectors, and applications using appropriate internal references. Metrics need bounded labels such as service, environment, and outcome; user ID, email, or tokens are unsuitable as aggregation labels.

## 12. Architecture scenario: three internal applications

An organization deploys a learning portal, a document repository, and a support tool. All three share an IdP for authentication and enforce MFA policies. The HR system updates employment status in the lifecycle system; governance coordinates application entitlements and connectors synchronize memberships.

The learning portal checks course permissions locally using tenant data and bounded entitlements. The document repository uses a local evaluation engine with centrally published policies. The support tool calls a PDP for privileged change operations requiring fresher data. This remains an IAM architecture with centralized governance even though runtime evaluation methods differ.

An employee transfers departments. The workflow determines new roles and revokes old roles, publishes changes, monitors connectors, and checks enforcement points. Exceptional directly assigned permissions are reviewed separately to avoid privilege creep.

Later, the support tool's PDP fails. Operations requiring fresh decisions must not be automatically permitted; the interface can report an appropriate error. Other flows continue only if they still meet designed verification and freshness conditions. One application's ability to continue must not be extrapolated to mean all access types are safe.

When the IdP is disrupted, the system tracks new sign-ins, refreshes, and existing sessions separately. This scenario is tested so the operations team knows which applications can still serve which functions, rather than assuming everywhere stops or continues together.

## 13. Introducing a centralized architecture into existing systems

A migration can follow these steps:

1. Inventory applications, account sources, credentials, permissions, and owners.
2. Design namespaces and identity mapping; handle duplicates and link accounts with evidence.
3. Integrate sign-in for a pilot scope, testing sessions and protocol bindings.
4. Identify permissions remaining in applications, centrally governed permissions, and corresponding enforcement paths.
5. Synchronize lifecycle, including revocation and connector error handling, not just account creation.
6. Test freshness, caching, failover, recovery, and emergency administrative access.
7. Cut over in batches, monitoring effective permissions and handling legacy accounts/sign-in paths per plan.

Do not bulk-import accounts and match by email without examining conflicts and namespaces. Do not keep legacy weak-password sign-in paths active indefinitely alongside new MFA; if a compatibility path remains, define its scope, lifetime, and protection level.

Integrations may use protocols like OIDC/SAML for federation or provisioning mechanisms like SCIM when supported. Each mechanism solves part of the problem; integrating a protocol does not prove the entire IAM lifecycle is complete.

## 14. Questions to answer during design review

| Question | Why it must be answered |
| --- | --- |
| What is the authoritative source for each attribute? | Avoid conflicting data and granting access from untrusted sources |
| What is centralized, and what remains owned by application domains? | Avoid responsibility gaps or concentrating too much power in one place |
| Which access paths have PEPs? | Avoid internal APIs, batches, or data paths bypassing controls |
| How stale can tokens/claims/policies be at most? | Assess revocation windows and cache risks |
| When IdP/PDP/attribute source fails, what happens to each operation? | Ensure clearly conditioned degraded modes |
| Who can modify trust or grant privileges? | Control blast radius of admin accounts |
| What is the evidence of revocation at the application? | Distinguish sent changes from invalidated permissions |
| Does recovery resurrect old accounts or permissions? | Verify state correctness after incidents |
| Which attributes does each application truly need to receive? | Limit sprawling identity data |

Centralized IAM provides consistent identity governance and access lifecycle management when responsibilities and boundaries are clearly designed. The architecture's effectiveness lies in each application trusting the right sources, enforcing the right permissions, and reflecting lifecycle changes accurately, while the central platform is protected and operated commensurately with its blast radius.
