# Onboarding a Cloud Account

**Onboarding a cloud account into Privileged Access Management (PAM)** means bringing a cloud scope together with its associated identities and privileged access paths into a management mechanism with ownership, policies, and evidence. The desired outcome is controlling which user or workload can perform which actions, on which resources, for how long, and how those privileges are revoked.

This lesson belongs to the **Onboarding** chapter, within the scope of protecting administrative accounts, service accounts, and sensitive infrastructure. The workflow combines privilege inventory, least privilege, just-in-time (JIT) access, action restriction (JEA via appropriate mechanisms), vaulting, credential lifecycle management, session monitoring, and auditing for investigation and compliance.

A cloud account record in the PAM interface does not prove that all management paths are controlled. Onboarding must include technical connectivity, privilege design, access path migration, revocation verification, and operational handover.

After this lesson, you can:

- Distinguish cloud resource scopes from the identities used to administer those scopes.
- Prepare PAM–cloud connectivity with clear trust boundaries and minimum privileges.
- Design access flows for administrators and workloads, along with JIT and revocation mechanisms.
- Identify evidence to collect and checks that must pass before transitioning to operations.

## 1. Which Scope Is a "Cloud Account"?

The term "account" can refer to several different objects:

| Object | Meaning in Onboarding |
|---|---|
| Resource management scope | An account, subscription, project, or equivalent cloud platform unit |
| Identity tenant or organization | Where identities, federation relationships, or higher-level policies are managed |
| Administrative user | Personal identity accessing the console, CLI, or API |
| Workload identity | Identity used by an application, pipeline, or automated task to access resources |
| Roles and privilege bindings | Definitions of actions and how identities are granted privileges on a resource scope |
| Credential | Password, access key, secret, certificate, or token used in authentication |

Onboarding a resource scope is not synonymous with putting an administrative password into the vault. In cloud environments, many access flows rely on federation, roles, and time-bound tokens; static credentials may not need to appear in normal human user flows.

Two layers must be separated:

1. **Registering the cloud scope:** PAM knows which resources to manage, under which policies, and via which connectors.
2. **Bringing identities and privileges under management:** identifying users, workloads, roles, credentials, and associated authorization paths.

A registered scope that still has uninventoried administrative access keys is a scope where privileged access control is incomplete.

## 2. Defining Desired Outcomes Before Connecting

An onboarding profile must answer at least the following questions:

- What is the exact cloud scope and which organization does it belong to?
- Who holds business ownership, who operates it technically, who approves access, and who handles incidents?
- Which actions require special privileges, and who truly needs to perform them?
- Do administrators use the console, CLI, API, or sessions into virtual machines?
- Which workloads are using credentials or privileges that could be affected during transition?
- Which privileges, tokens, or sessions must be time-bound, and how is revocation verified?
- Where does audit data reside, who can read it, and who can alter logging configurations?
- If PAM or the IdP is down, which recovery path remains usable?

### Example of a Clear Scope

```text
Scope: one cloud resource unit for the production payment system
Identifier: cloud-platform-assigned ID, directly verified
Owner: Payment Platform team
Users: production operations team, accessing per maintenance shift
Workloads: deployment pipeline and backup service
Sensitive actions: modifying IAM, changing networking, reading secrets, managing keys
Goal: reduce standing privileges, grant time-bound access, retain sufficient audit
```

A display name like `payment-prod` only helps humans recognize it. It does not replace technical identifiers; the same name can appear in different tenants or organizations.

## 3. Inventorying Before Changing Privileges

### 3.1 Inventorying the Resource Scope

Collect the scope identifier, relationship to parent organization or tenant, environment, sensitive resource groups, and relevant deployment regions. Distinguish resources belonging to the current scope from resources accessed via cross-scope relationships.

The inventory must consider both regional and global resources according to the platform's model. Listing resources in only one default region may miss objects needing protection.

### 3.2 Inventorying Identities and Effective Privileges

Find personal identities, shared accounts, service identities, roles, groups, federation relationships, long-lived credentials, and cross-scope privilege delegation paths.

Effective privileges do not come solely from a direct role. They can be influenced by groups, inherited permissions, resource policies, conditions, higher-level boundaries, or deny rules. Therefore, reading a role name containing "read" is insufficient to conclude all capabilities are read-only.

Specifically inspect indirect privilege-escalation capabilities:

- Modifying policies, trust, or membership to grant oneself additional privileges.
- Assigning a privileged role to a workload controlled by the user.
- Creating new credentials or changing the authentication method of another identity.
- Modifying the running code of a service that holds high privileges.
- Disabling auditing, changing log destinations, or managing keys that protect evidence.

### 3.3 Inventorying Credential Dependencies

For each long-lived secret or access key, record the owner, consumers, storage locations, last verification date, update mechanism, and revocation plan. Do not copy secret values into inventory spreadsheets, tickets, or onboarding records.

A credential that appears unused may still reside in an infrequently run scheduled job. Coordinate with service owners and usage evidence before disabling it.

## 4. Connection Architecture and Trust Boundaries

```mermaid
flowchart LR
    U[Administrator] --> I[IdP and MFA]
    I --> P[PAM Policies and Approvals]
    P --> B[Provisioning Engine or Broker]
    B --> C[Scoped Cloud Identity or Role]
    C --> T[Cloud APIs and Resources]
    W[Workload] --> F[Federation or Credential Issuance Mechanism]
    F --> C
    V[Vault if Secrets Needed] --> B
    P --> A[PAM Audit]
    T --> L[Cloud Audit]
    A --> E[Monitoring and Evidence Retention]
    L --> E
```

The diagram is a logical model. A solution may implement these roles using connectors, brokers, agents, or other integrations. Not every PAM product supports every cloud identity type.

There are three trust questions that must be answered independently:

1. **Which connecting identity does the cloud trust?** Identify the issuer, principal, and authentication conditions corresponding to the mechanism used.
2. **What is that identity allowed to do?** Specify actions, resources, conditions, and inheritance boundaries.
3. **Whom does PAM allow to use that capability?** Map users or workloads to the exact approved role and scope.

A successfully authenticated connection does not prove all three layers above are right. The connector might connect successfully yet enter the wrong tenant, or be granted broader privileges than the onboarding goal.

## 5. Creating PAM Integration Identities with Least Privilege

### 5.1 Separating Integration Duties

Depending on the platform and solution capabilities, permission groups can be separated:

| Duty | Required Capabilities | Boundaries to Maintain |
|---|---|---|
| Discovery | Read identities, roles, metadata, and resources within selected scope | Must not automatically create privileges or read all secrets |
| JIT provisioning | Create or adjust permitted bindings, leases, or temporary privileges | Only use roles, recipients, and resources listed in policy |
| Connection or broker | Assume session identity or use target role | Must not modify trust itself to expand privileges |
| Credential management | Create, update, revoke credentials within managed set | Must not hold org-wide identity management rights if unneeded |
| Audit | Read events required for reconciliation and investigation | Separated from ability to delete or disable logs where possible |

Not every cloud allows expressing every restriction fully at the IAM level. If an operation cannot be restricted as desired, document the gap and design appropriate compensating controls rather than declaring the connector has minimum privileges.

### 5.2 Preferring Time-Bound Mechanisms and Identity Binding

When the platform and solution support it, federation or workload identities with time-bound tokens can reduce the need to keep long-lived credentials. Trust must bind the exact issuer, audience, subject, and usage scope according to the actual mechanism.

Do not trust every identity from a source merely because that source is valid. A test pipeline and a production deployment pipeline may use the same token-issuing system yet require different privileges.

For integrations from multi-customer or multi-tenant managed services, bind the exact organization scope to reduce the risk of the service being used on behalf of an unintended party. Conditions supporting confused-deputy prevention must accompany trust and authorization checks; a single reference ID alone does not replace these layers.

### 5.3 When Long-Lived Secrets Must Be Used

If the integration requires a client secret or access key:

- Store it in a protected repository, assign an owner, and restrict consumers.
- Pass it into the connector only via an appropriate secret ingestion mechanism; do not place it in manifests or logs.
- Define lifetime, rotation, consumer updates, and how to detect authentication failures after rotation.
- Test revoking old credentials and handling work currently using them.
- Protect identities permitted to regenerate credentials as well, because that is also a path to maintain access.

Do not use the highest-privilege identity of the cloud scope as a routine integration credential just to avoid designing permissions. Emergency identities or supreme administrative privileges require a separate workflow.

## 6. Reference Onboarding Profile

The following example only describes required data, not a product configuration or directly deployable cloud policy:

```yaml
cloud_onboarding:
  asset_reference: cloud-production-payments
  provider: example-cloud
  scope:
    organization_reference: example-organization
    identity_tenant_reference: example-tenant
    immutable_scope_id: scope-0007
    environment: production
  ownership:
    service_owner: payment-platform
    access_approver: production-duty-approver
    incident_contact: security-operations
  integration:
    identity_mode: federation
    discovery_role_reference: pam-discovery-payments
    access_broker_role_reference: pam-broker-payments
    jit_controller_reference: pam-jit-payments
  human_access:
    identity_group_reference: production-operators
    mfa_required: true
    justification_required: true
    approval_required: true
    maximum_access_minutes: 30
  evidence:
    pam_events_required: true
    cloud_audit_required: true
    correlation_required: true
  recovery:
    break_glass_procedure_reference: emergency-cloud-payments
```

There are no secrets in the example. Role and procedure references must point to objects that have been created, controlled, and verified. Role names do not prove privilege content; inspect definitions and effective privileges.

An environment without a separate tenant or with a different organizational model will require adjusting the profile to match reality. Do not force every cloud into an identical IAM structure.

## 7. Phased Onboarding Workflow

### Step 1: Finalize Scope, Accountability, and Transition Plan

The resource owner confirms the managed scope, sensitivity level, related identities, change window, and failure handlers. Immediately define completion criteria and stop or rollback conditions.

Do not expand from a pilot scope to the entire organization merely because the connector can discover other scopes.

### Step 2: Prepare Platform Prerequisites

Check network connectivity and permitted endpoints, name resolution, certificate verification, authentication capability, time configuration, and audit destinations. For a federation integration, check corresponding trust details and lifetimes.

Organization-level restrictions or deny policies can prevent an operation even if a child-scope role has permission. Identify the true cause before increasing connector privileges.

### Step 3: Connect with the Minimum Defined Privilege Scope

Create or use the designed integration identity, configure it in PAM, and verify the cloud scope ID the connection actually sees. If starting in discovery mode, maintain read boundaries until transitioning under controlled phases.

Retain evidence of the integration identity, assigned privileges, trust, and configuration timestamp. Evidence must contain no credential values.

### Step 4: Discovery and Inventory Reconciliation

Reconcile connector results against the prepared resource, identity, and privilege profile. Unreadable objects, unscanned regions, or ownerless accounts must be clearly documented.

Discovery without technical errors can still be incomplete if the connector lacks permission to see a resource type. Know the scope that results can actually represent.

### Step 5: Design Access Roles and Provisioning Mechanisms

Map real tasks into scoped roles: such as operating a service, managing a host group, or investigating a log set. Consider actions that could indirectly elevate privileges, not just surface-level business operations.

For JIT, specify how privileges are granted, start time, end time, who revokes, and who verifies revocation. A predefined role may persist long-term while user bindings are time-bound; not every deployment is required to create a new role per request.

### Step 6: Connect Auditing and Verify Identity Correlation

Ensure the requester in PAM can be linked to the identity or role recorded by the cloud. Verify configuration of trust changes, privilege grants, and access to monitored resources.

If the solution cannot pass correlation IDs directly into the cloud session context, another sufficiently reliable mapping mechanism is needed. Approximating by timestamp alone may fail to distinguish concurrent sessions of a shared account.

### Step 7: Pilot with a Small Group

Pick a clearly scoped task and a representative group of users or workloads. Test both allowed and prohibited operations, access duration, revocation, reconnection, and dependency failure scenarios.

Do not use "able to log in to console" as the entire pass criterion. Users may get in while having overly broad privileges, lacking audits, or retaining tokens usable longer than designed.

### Step 8: Cutover, Reduce Legacy Privileges, and Handover

Once new access paths and recovery options are proven, reduce or remove old standing privileges, redundant credentials, and unneeded access paths per plan. Document remaining exceptions, owners, and resolution deadlines.

Hand over to operations with privilege profiles, incident runbooks, monitoring, review schedules, and responsibility for handling failed revocation jobs. Technical "connected" status should be distinguished from completing the entire transition.

## 8. User Flows: Console, CLI, API, and Virtual Machines

### 8.1 Console and CLI/API

Users start with their personal identity via IdP and policy-mandated MFA. After request approval, the broker or JIT mechanism provides the ability to use a role within permitted scope and duration.

Clearly determine:

- Do console and CLI use the same privilege-granting mechanism?
- Can users self-create access keys, other tokens, or new trust relationships?
- Can tokens be used outside expected clients or locations, and which conditions are actually enforced by the platform?
- Upon reconnection, how are privileges and durations checked?
- Does audit data distinguish which user is behind a role or shared account?

A tool issuing time-bound credentials may still leave credentials in client memory or environment. Do not describe every broker mechanism as always keeping credentials hidden from the user.

### 8.2 Virtual Machine Access Is a Separate Flow

Privileges to manage VMs via cloud APIs and privileges to log in via SSH/RDP into the OS are two separate layers. Managing a cloud scope does not automatically bring all local accounts, SSH keys, or admin passwords inside VMs into PAM.

If a session proxy is needed, onboard the corresponding resources, target accounts, and network paths. Recording SSH/RDP sessions also does not automatically record all cloud console or API operations.

### 8.3 Action Restrictions and JEA

For cloud APIs, action restrictions are typically implemented via IAM/RBAC, conditions, resource policies, and higher-level guardrails. Goal equivalence means allowing only necessary tasks.

JEA also has a specific meaning in ecosystems with constrained administrative endpoints. Do not call a cloud role named "operator" a JEA implementation without identifying which remaining actions and privilege-escalation paths are permitted.

## 9. Workload and Service Account Flows

Workloads should not be forced to use interactive administrator sessions. The appropriate workflow usually maps a workload to a dedicated identity and grants privileges to the exact application, pipeline, or task.

Points to determine include:

- Where does workload identification evidence come from and who can spoof or alter that evidence?
- Are privileges granted for test environments and production separated?
- Could a pipeline run untrusted code yet still receive production privileges?
- Where are tokens or secrets kept, who can read them, and how do they appear in logs?
- How does revoking or replacing an identity affect connections, running jobs, and retry mechanisms?

If a workload can use federation or an appropriate platform-managed identity, the need for long-lived access keys can be reduced. If secrets must still be used, vaulting and rotation must accompany consumer updates and application health checks.

Do not automatically rotate all credentials after import without knowing dependencies. An onboarding that disrupts service because credentials were incompletely updated fails operational goals.

## 10. JIT and Revocation: Three States to Distinguish

In cloud environments, track at least three layers:

1. **Requested and approved entitlement:** PAM allows access for a duration.
2. **Cloud-side privilege or binding:** the identity can be issued tokens or perform actions under current policies.
3. **Existing tokens, sessions, and tasks:** they have their own lifecycle and revocation mechanisms.

Deleting an approval in PAM does not automatically delete a cloud binding. Deleting a binding or changing trust may prevent new issuances yet not necessarily invalidate all already-issued tokens. Credential expiration also does not automatically revert already-launched tasks or executed changes.

### Duration Example

A request is approved for 30 minutes. If at minute 29 a user can still obtain a token with a lifetime exceeding the approved window, actual privilege usability may exceed 30 minutes depending on platform mechanics.

Design must coordinate approval durations, token issuance conditions, token lifetimes, bindings, and actual blocking or revocation capabilities. If an issued token cannot be immediately invalidated, state the remaining validity window and supported response measures. Do not promise instant revocation without verifying.

### Revocation Jobs Must Have Observable Outcomes

The system must persistently store expiration times, execute revocation, and verify via appropriate data or tests. If the API rejects, times out, or has policy-propagation latency, the job must be tracked to an outcome rather than considered complete merely because a request was sent.

Permission propagation latency also affects grant time. Operators must distinguish "request accepted" from "privileges active" to avoid granting broader rights just because a check ran too early.

## 11. Evidence, Monitoring, and Observability Limitations

### 11.1 Correlation Chain to Preserve

```text
Individual or workload identity
  → PAM request and policy decision
  → Cloud-granted privilege or role
  → Token or session context where suitable data exists
  → Actions on resources
  → Revocation outcome and reconciliation
```

Information to consider includes request ID, identity, immutable cloud scope, role, approver, justification, grant/expiration/revocation timestamps, related API events, and audit status. Do not collect secret or token values merely to improve correlation.

### 11.2 Distinguishing Cloud Audit from Screen Recording

Platform audits can provide API or administrative events within configured services and event types. Not every data operation is collected by default. Verify critical actions actually appear and contain sufficient fields for investigation.

API auditing is not console screen recording. Conversely, having video of an administrative session does not prove every API call or background workload activity was captured on video. Each evidence type must have a clearly described scope.

### 11.3 Protecting the Evidence Path

Logs should be shipped to a location with access controls, retention periods, and appropriate integrity protection. Treat log deletion, disabling logging sources, and changing encryption keys as separate sensitive privileges.

Useful alerts include creating new credentials, modifying trust, expanding connector privileges, using supreme privileges, disabling auditing, accessing via out-of-design paths, and overdue revocation jobs. Also monitor log source health to detect evidence gaps.

## 12. Example: Onboarding a Cloud Scope for a Payment Service

An operations team needs to restart application host groups and read production logs. The deployment pipeline needs to update application versions. Modifying IAM, changing network configurations, and managing keys are reserved for a separate group under approved requests.

### 12.1 Privilege Partitioning

| Consumer | Business Privilege | Capabilities to Evaluate to Prevent Scope Expansion |
|---|---|---|
| Operations team | View status, read permitted logs, restart specific resource groups | Modifying IAM, creating new credentials, swapping workload to a high-privilege identity |
| Deployment pipeline | Update versions within deployment resource set | Modifying trust, self-assigning broad roles, deploying into other scopes |
| Sensitive admin group | IAM, network, or key operations within approved requests | Unneeded standing privileges, self-approving requests, breaking audits |
| PAM connector | Discovery, brokering, or provisioning within managed set | Organization-wide administration, disabling audits, self-expanding trust out of scope |

Effective privileges must be expressed via platform mechanisms and checked including inherited permissions. The table above describes intent, not yet technical policy.

### 12.2 Pilot and Transition

Start with a small group of operators and a task with observable outcomes. Verify login, privilege scope, audit events, expiration, and recoverability. Next, onboard the pipeline with a dedicated identity and verify unauthorized run sources cannot obtain production privileges.

Once flows meet criteria, reduce old standing privileges and revoke redundant credentials per plan. If an old account remains able to administer the entire scope via a direct path, document an exception with an owner and resolution deadline; do not consider that path controlled merely because the pilot group uses PAM.

### 12.3 An Onboarding Error to Detect

The connector obtains a token and reads resources, but the actual principal belongs to a test scope sharing a similar name to production. Checks based solely on display names will miss this error.

Detection requires cross-checking scope identifiers, organization/tenant relationships, and API-confirmed identities against the onboarding profile. When mismatched, halt modifying operations and fix trust or scope configuration before continuing.

## 13. Verification Before Handover

The scenarios below are intended for authorized test environments. They are practical suggestions, not test results of a specific product.

| Scenario | Outcome to Observe |
|---|---|
| Connector authentication | Right principal, right tenant or organization, and right scope identifier |
| Performing granted task | Succeeds within role scope, with audit tied to request |
| Accessing out-of-scope resources | Denied per policy, receiving no unexpected extra privileges |
| Creating credentials or self-elevating when ungranted | Denied; no indirect path to create equivalent privileges |
| Ineligible JIT request | No privileges granted; reason and related events recorded |
| Access expiration | Bindings and token usability handled per designed mechanism |
| Failed or delayed revocation | Tracked state, alerts, and outcome verification steps |
| Changing integration credentials if applicable | Connector continues operating; old credential handled per plan |
| Loss of PAM, IdP, or audit source | Behavior matches policy without silently dropping mandatory controls |
| Using emergency path | Performs necessary recovery work and retains appropriate evidence |
| Tracing an administrative operation | Correlates human/workload, request, role, scope, and cloud action |

Denial tests must be designed with minimal impact and within approved scope; destructive actions are not needed to prove a dangerous privilege has been removed.

## 14. Troubleshooting, Rollback, and Offboarding

### 14.1 Common Failures

| Symptom | Investigation Direction |
|---|---|
| Authenticates yet cannot read resources | Wrong scope, missing discovery permissions, higher-level policies, or uncovered data sources |
| PAM allows yet cloud denies | Binding not yet effective, higher-level guardrails, trust conditions, or mismatched role scope |
| User holds privileges beyond need | Inherited permissions, other groups, overly broad trust, or indirect privilege escalation |
| Expired in PAM yet still able to operate | Tokens or sessions remain valid, binding not yet revoked, or another access path exists |
| Application fails after rotation | New credential not updated across all consumers, connection pools, or retries still using old copy |
| Missing activity evidence | Audit source lacks required event types, log forwarding failure, or missing identity correlation |

Do not solve every failure by granting a full-privilege admin role to the connector. Doing so masks the cause and creates another identity capable of altering the entire cloud scope.

### 14.2 Bounded Rollback

Before changes, save privilege definitions, trust, mappings, and references needed for restoration via appropriate mechanisms. If the pilot causes failures, halt new grants, identify changes made, and restore necessary parts per plan.

Rollback should not mean automatically restoring every old credential or broad privilege removed, especially if there are signs of compromise. Even after rollback, clean up tokens, temporary bindings, and accounts created during testing.

### 14.3 Offboarding Is More Than Deleting the PAM Record

When a scope leaves management, establish a workflow to transfer ownership, stop new requests, handle running tasks, revoke integration trust and credentials, clean up created bindings, and confirm no unplanned privileges remain.

Retain evidence per applicable policy and clearly designate where access control responsibility transitions. Deleting a PAM record before revoking cloud connections can leave behind an unmonitored privileged identity.

## 15. Completion Criteria and Ongoing Operations

An onboarding effort can be considered complete when evidence exists for agreed conditions:

- Cloud scope, related tenant/organization, and owner are verified.
- Integration identities along with privileges and trust are documented and appropriately constrained.
- Individual and workload identities are accurately mapped to required tasks.
- Access flows, durations, revocation, and exceptions are verified.
- Remaining long-lived credentials have owners, dependencies, and managed lifecycles.
- Audits and evidence are collected, correlated, protected, and retrievable.
- Emergency paths, troubleshooting, rollback, and offboarding have accountable owners.
- Legacy privileges or uncontrolled access paths are remediated or tracked as time-bound exceptions.

After handover, detect drift: expanded connector privileges, modified trust, new high-privilege identities, credentials appearing outside the vault, or disabled auditing. Periodic reviews must assess effective privileges and actual revocation capability, along with changes in workloads and resources.

The value of onboarding is demonstrated in the ability to grant the right privileges for the job, terminate privileges by design, and trace actions on the cloud. Those capabilities must continue to be maintained as the organization, infrastructure, and operations evolve.
