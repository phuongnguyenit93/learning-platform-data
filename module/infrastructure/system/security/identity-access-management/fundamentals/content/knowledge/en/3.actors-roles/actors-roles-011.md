# Policy administrator

## Lesson objectives

In the **Actors and roles** chapter, this lesson places the Policy administrator in the Identity and Access Management (IAM) chain. After studying this lesson, you will be able to:

- Explain the technical role of the Policy Administrator in a zero trust architecture.
- Distinguish the PA from the Policy Engine, Policy Enforcement Point, and Policy Administration Point.
- Describe how an allow or revocation decision becomes an actual access state.
- Identify boundaries between controlling access paths, authenticating identities, and business authorization.
- Analyze protecting the PA, managing policy changes, handling failures, and auditing.

## 1. What is a Policy administrator?

In NIST’s zero trust architecture, the **Policy Administrator (PA)** is the component that executes the Policy Engine’s decision by commanding Policy Enforcement Points to establish or terminate the communication path between a subject and a resource. **The Policy Engine decides; the PA orchestrates executing that decision.** [NIST SP 800-207 — Zero Trust Architecture, Section 3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-207.pdf)

For example, an employee is permitted to connect to the invoice application within a specific scope. The allow decision does not open an access path on its own. A component is needed to translate the decision into configurations or commands for the enforcement point. When permissions are revoked, that change must be translated into corresponding blocking or access-termination behavior.

That is the gap the PA helps bridge:

```text
Policies and input data
    -> access decision
    -> appropriate control commands
    -> enforced state at the resource-protection point
```

### Distinguishing from human policy administrators

In general usage, “policy administrator” can also refer to a human administering policies. This person may author, edit, or approve IAM rules within their authority.

This lesson focuses on the **technical PA in zero trust architecture**. When referring to humans, the lesson uses the phrase **policy administrator (human)** or **human policy administrator**. The two are related yet are not the same role: human administrators alter policies; the technical PA orchestrates applying decisions in the access flow.

## 2. Distinguishing PA, PE, PDP, PEP, PAP, and PIP

Similar names easily cause confusion. First, you must identify which architectural model is being used.

### 2.1. Component group in the zero trust model

In the NIST model, the **Policy Engine (PE)** and **Policy Administrator (PA)** together make up the responsibilities of the **Policy Decision Point (PDP)**. The **Policy Enforcement Point (PEP)** enforces access control where the path to the resource is protected. [NIST — Glossary: Implementing a Zero Trust Architecture](https://pages.nist.gov/zero-trust-architecture/glossary.html)

| Component | Core question | Example in the invoice system |
| --- | --- | --- |
| PE — Policy Engine | Based on policy and context, should access be permitted, denied, or revoked? | Evaluates account, company scope, and access conditions |
| PA — Policy Administrator | How should enforcement points be commanded so the decision takes effect? | Instructs the gateway to establish or terminate the defined access path |
| PEP — Policy Enforcement Point | Does it actually pass traffic through, monitor, or block the access path? | Gateway or resource-protection component enforcing commands within assigned scope |
| PDP — Policy Decision Point | Where do decision-making and decision orchestration responsibilities reside in the model? | Logical boundary encompassing PE and PA in this architecture |

Logical roles may reside within one product or be distributed across multiple components. It is not mandatory to deploy a separate microservice for every acronym.

### 2.2. PAP is not another name for PA

In XACML, the **Policy Administration Point (PAP)** creates policies or policy sets; the PDP evaluates policies; the PEP enforces decisions; the **Policy Information Point (PIP)** supplies attributes. [OASIS XACML 3.0 Plus Errata 01 — Terminology](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-en.html)

Therefore, PAP should not be renamed PA merely because both share the word “administration”. PAP sits in the responsibility of authoring or managing policy representations; PA in the zero trust model refers to controlling access paths per decisions.

Models can be combined in one system, yet diagrams must specify the meaning of each block. If one team uses PDP for the policy evaluator while another uses PDP for PE plus PA, the two teams must align on boundaries before splitting implementation work.

## 3. Where does the PA sit in the architecture?

An illustrative architectural representation:

```mermaid
flowchart TB
    Admin["Human policy administrator"] --> PAP["Policy authoring and management tool"]
    PAP --> Policies["Versioned policies"]
    IdP["Identity and authentication results"] --> PE
    Signals["Trusted attributes, status, and signals"] --> PE
    Policies --> PE
    subgraph Decision["PDP in zero trust model"]
        PE["PE: access decision"] --> PA["PA: orchestrate enforcement"]
    end
    PA -->|"Control commands"| PEP["PEP: protect access path"]
    PEP -->|"Enforcement status"| PA
    Subject["User or workload"] -->|"Requests and application traffic"| PEP
    PEP --> Resource["Protected resource"]
```

This is a responsibility diagram for the lesson, not a complete diagram of a protocol or product. Identity and status data may be supplied through multiple trusted intermediary components.

### Control plane and data plane

In this example:

- The **control plane** carries decisions, setup commands, revocation commands, and status feedback between control components.
- The **data plane** carries application traffic between the subject and the resource through the PEP.

The PA does not necessarily sit in-line on the path of every byte of business data. The PEP is what must ensure traffic does not bypass applied decisions.

For example, a proxy may enforce an access path established by the control component. The backend invoice application may still check permissions on individual invoices. This separation does not mean connection control replaces data authorization.

## 4. What does the PA need to do with an access decision?

An abstract decision like `ALLOW` is not enough to control safely. The PA needs to know whom that decision applies to, which resource, which scope, and under what conditions.

### 4.1. Receiving decisions from an authoritative source

In the illustrative design, the PA accepts decisions only from the PE or a configured trusted control source. A client-sent `decision=ALLOW` field is not a system decision.

The PA must preserve the link between the decision and the corresponding request. If a decision intended for Lan is applied to Minh’s access path, or a decision for service A is applied to service B, enforcement can fail even though the PE evaluated accurately.

### 4.2. Translating decisions into scoped commands

Suppose the PE permits Lan to access company A’s invoice service. The PA must command the right PEP and the right access path, without creating a broader configuration such as opening the entire finance service to all users.

Depending on architecture, this work may involve session configurations, paths, or session-bound security artifacts. You should not infer that every product’s PA must issue the same token type or use the same control protocol.

### 4.3. Tracking enforcement

A design may distinguish:

```text
PE permitted
    -> PA requested setup
    -> PEP received request
    -> PEP applied and access path ready
```

These are illustrative operational states, not NIST-mandated state names. The distinction helps avoid reporting “access granted” before configuration actually takes effect.

For revocation, it is also necessary to distinguish issuing the command from blocking successfully. If the PEP does not respond, completion should not be recorded merely because the PA sent a message.

### 4.4. Executing changes or terminating access

A prior decision can change due to an account being disabled, a device no longer meeting conditions, a temporary permission expiring, or a security event being detected. The PA must translate the new decision into behavior at the enforcement point per design.

Re-commanding must target the right affected session or scope. Revoking company A access does not necessarily mean terminating all valid work by the same user at company B.

## 5. Example: establishing and then revoking an access path

Lan is an accountant for company A. Policy allows Lan to connect to the invoice service when her account and membership are active and organizational access conditions are met.

```mermaid
sequenceDiagram
    actor Lan as Lan
    participant PEP as Enforcement point
    participant PA as Policy Administrator
    participant PE as Policy Engine
    participant Source as Trusted attribute source
    participant API as Invoice API
    Lan->>PEP: Request service access
    PEP->>PA: Request setup with verified context
    PA->>PE: Request decision
    PE->>Source: Fetch required attributes and status
    Source-->>PE: Identity, scope, and conditions
    PE-->>PA: Permit within defined scope
    PA->>PEP: Establish corresponding access path
    PEP-->>PA: Confirm applied status
    Lan->>PEP: Send invoice read request
    PEP->>API: Forward permitted request
    API->>API: Check permission on specific invoice
    Source->>PE: Authoritative change info
    PE->>PA: Revoke affected access
    PA->>PEP: Terminate corresponding access path
    PEP-->>PA: Confirm blocked
```

The diagram is an illustrative flow. In another implementation, the PE may receive updates via lookup, events, or a dedicated mechanism; the setup flow may also have additional protocol steps. Not every change info should be treated as a revocation command before verifying its source and authority.

### Why does the API still check permissions?

An access path to a service does not fully express permissions on every object in the service. Lan may be connected to the invoice API yet only allowed to read company A’s data, not approve invoices or view company B’s data.

If a PEP is designed to control at specific API granularity, the exact level of detail it actually evaluates must be determined. Conditions depending on business data must still be enforced where sufficient information and authority exist.

## 6. Decision scope and control data

A conceptual structure for the example might be:

```text
AccessDecision
    decisionId: decision-482
    requestId: request-104
    subjectId: user-781
    organizationScope: company-a
    resource: invoice-service
    permittedActions: [connect]
    effect: ALLOW
    policyVersion: invoice-entry-v12
    validity: lifetime determined by policy

AppliedAccess
    decisionId: decision-482
    enforcementPoint: gateway-a
    accessHandle: access-91
    desiredState: ACTIVE
    observedState: ACTIVE
```

This is a data model designed for this lesson, not a NIST, XACML, or OAuth format. The names `connect` and `ACTIVE` only help represent scope, not universal business permissions.

### Constraints to maintain in the example

- `subjectId` comes from a verified identity context, not taken as the actor merely because the client declared it.
- `resource` and organizational scope map to real resources, avoiding confusing names or environments.
- `validity` bounds applying the decision; an old command must not resurrect access beyond its validity.
- `decisionId` and `requestId` link decisions to operations, yet having IDs alone does not prove messages came from a trusted source.
- Desired state and observed state are stored separately to know where enforcement has not yet succeeded.

If the architecture uses session-bound security artifacts, issuance, transfer, usage, and expiration of those artifacts must be protected. Do not log secrets or full bearer tokens merely for convenient correlation.

## 7. Policy, decision, and assigned permissions are distinct objects

Consider three pieces of information:

```text
Policy:
    Accountants may access the invoice service of their assigned company,
    when account and membership are active.

Permission assignment data:
    Lan has the accountant role in company A.

Decision for the current request:
    Allow Lan to establish the defined access path to the invoice service,
    within the evaluated scope and duration.
```

A human policy administrator can modify rules. Someone authorized to manage members can modify Lan’s role. The PE evaluates inputs for the current request. The PA orchestrates applying the result at the PEP.

In a small system, one team or product may do several of the above. They still must be distinguished to avoid self-granting permissions through another administrative path. For example, someone not permitted to edit policy yet able to edit an attribute determining roles can still alter effective permissions.

### Where do RBAC and ABAC fit?

RBAC organizes permissions by roles; ABAC evaluates attributes of subject, resource, action, and context. They influence how policies are expressed and evaluated, without turning the PA into a place that arbitrarily adds business conditions outside the approved decision.

In the example, the accountant role is one input; the company owning the data and account status are other conditions. The PA must preserve the limits from the decision, rather than turning a narrow permission into a broader access configuration.

## 8. Managing state and control commands

The PA often coordinates with other components across process or network boundaries. Therefore, you cannot assume every command arrives exactly once, in order, and takes effect immediately.

### 8.1. An illustrative state model

```mermaid
stateDiagram-v2
    [*] --> Requested: Receive request
    Requested --> Rejected: Not permitted
    Requested --> Applying: Valid decision exists
    Applying --> Active: PEP confirms applied
    Applying --> Unconfirmed: Application result unknown
    Active --> Revoking: Revocation decision exists
    Unconfirmed --> Revoking: Must terminate possibly created access
    Revoking --> Closed: PEP confirms terminated
    Revoking --> Unconfirmed: Unable to confirm status
```

This is a design approach to explain behavior, not a mandatory state machine. `Unconfirmed` represents not knowing the actual state for sure. The system should not turn a lack of response into an assertion that access is open or closed.

Implementation models need to add expiration handling, request cancellation, and state reconciliation. What matters is keeping evidence for every security-significant transition.

### 8.2. Duplicate commands and delayed commands

Suppose the PA sends a setup request, the PEP applies it successfully, yet the response is lost. The PA retries. If the PEP creates an independent access path on every receipt, revoking one path can miss the remaining one.

A design may use stable operation identifiers and idempotent handling so retries still bind to the same target. That must be implemented at participating parties, not merely by logging an ID.

Another scenario: an old allow command arrives after a new revocation command. If the recipient does not check validity or state ordering, the access path could be reopened. State versions, session generations, or equivalent mechanisms can be used to prevent old commands from reversing newer decisions per agreed design.

### 8.3. Pseudocode for orchestration responsibilities

```text
function applyVerifiedDecision(decision):
    requireTrustedDecisionSource(decision)
    requireDecisionBoundToExpectedRequest(decision)
    requireDecisionCurrentlyApplicable(decision)

    target = resolveAuthorizedEnforcementTarget(decision)
    operation = recordDesiredAccessState(decision, target)

    result = enforcementClient.apply(
        target,
        operation.stableOperationId,
        operation.expectedStateVersion,
        operation.desiredState
    )

    if result confirms expected state:
        recordObservedState(operation, result)
    else:
        recordUnconfirmedState(operation)
        scheduleReconciliation(operation)
```

The pseudocode is a self-constructed example of responsibilities, not a product API or NIST algorithm. Saving state, sending commands, and reconciling must be designed for partial failures; do not infer they form an atomic transaction simply from line ordering.

The PA needs a mechanism to handle unconfirmed states, such as reconciling with the PEP and alerting operations. Retries must also be bounded and must not extend the lifetime of an expired decision.

## 9. Access revocation and identity lifecycle

A change in IAM protects resources only when it affects the places making or enforcing access decisions.

### 9.1. From business event to enforcement behavior

When Lan transfers jobs or leaves, the processing chain may include:

1. An authoritative source updates account, membership, or permission status.
2. Updated data reaches policy evaluation points through a designed mechanism.
3. The PE evaluates impact on current access or new requests.
4. The PA commands changes at relevant PEPs.
5. The system tracks outcomes and handles points where changes have not yet applied.

Not every event has the same scope. Lan transferring departments may only drop certain permissions; an account suspected of compromise may demand broader access blocking; a workload finishing its duty may need terminating that workload’s own access paths.

### 9.2. Places that can hold stale state

| Information holder | Risk in example | What to clarify |
|---|---|---|
| Attribute source or replica | PE has not yet received membership change | Update mechanism, latency, and drift handling |
| Decision cache | Old allow decision continues being used | Cache key scope, lifetime, and invalidation mechanism |
| PA state | PA does not yet know which access paths exist | Session identifiers, desired state, and reconciliation |
| PEP | Has not received or executed revocation command | Confirmation method, local lifetime, and disconnect behavior |
| Application session or token | Application still accepts access via another mechanism | Coordinate revocation and permission checks at application |

A PA having terminated access path A does not prove the user’s token can no longer call path B. The architecture must identify all valid paths and corresponding enforcement points, avoiding direct paths to resources bypassing the PEP.

### 9.3. Revocation effectiveness needs concrete criteria

Instead of merely requiring “revoke immediately”, determine access scope, allowed timeframe per need, and completion evidence. That could mean blocking new requests, closing active connections, or ending a specific session type.

Not every technology has the same ability to cancel an in-flight operation. If protecting a critical business transaction is needed, the application must have appropriate constraints at execution time, not rely solely on a connection having been permitted earlier.

## 10. Protecting the PA as a privileged component

The PA can alter reachability to resources. If an unauthorized party controls the PA, they can seek to open access paths or block revocation commands.

### 10.1. Protecting channels and command sources

In the illustrative design, determine:

- By which mechanism PE and PEP prove identity to the PA.
- To which PEPs, resources, and organizations the PA may send commands.
- How messages are protected for origin, integrity, confidentiality when needed, and replay resistance.
- How a decision is bound to the exact subject, request, and lifetime.
- Where administrative paths and the control plane can be accessed from.

A connection from the internal network does not prove the sender has authority to issue commands. A self-declared header `policyAdmin=true` also has no value without corresponding verification and permission restrictions.

### 10.2. Workload identity of the PA

When the PA is deployed as a service, that service itself needs a managed workload identity and access artifacts. Technical permissions should be limited to the enforcement points it is responsible for, rather than sharing an infrastructure-wide admin key across multiple services.

An owner, artifact rotation or revocation method, and response plan if PA compromise is suspected are required. Rotating a secret does not automatically undo access configurations the PA created while compromised.

### 10.3. PA administration rights and policy editing rights

The person operating the PA process, the person editing policies, and the person managing identities may be different roles. However, someone with permission to deploy code or change the PA’s trusted source config can also heavily impact actual access.

Separation of duties must examine actual capabilities, not just role names. For example, forbidding policy edits in the UI while allowing replacing the trusted PE with an arbitrary endpoint fails to preserve the original control objective.

## 11. When the PA or related components fail

### 11.1. New requests have no basis to allow

If a valid decision cannot be obtained or mandatory conditions cannot be applied, the system should not open new permissions as an ad-hoc fallback. A dependency failure must be handled as an appropriate operational error, not automatically converted into `ALLOW`.

This also does not mean describing every technical error as “user lacks sufficient permissions”. A person may hold sufficient permissions yet the system is temporarily unable to establish access. Responses and operational observability need to distinguish causes to handle properly.

### 11.2. Existing access when the control plane is disrupted

For active access, behavior must be predefined: acceptable local lifetime, which data must refresh, which operation types must stop, and when the PEP closes the path itself.

Continuing based on an unexpired local decision or state differs from bypassing controls. If choosing to continue under disruption, that limit must have explicit scope, duration, and logging.

### 11.3. Unconfirmed revocations

If the PA cannot reach a PEP after a revocation decision, actual state may be unknown. The system must reflect uncertainty, reconcile again, and trigger response options matching the impact level.

A queued request does not mean the resource is already protected. Similarly, when the PA recovers, it must reconcile outstanding commands and sessions, not merely resume accepting new requests.

## 12. Human policy administrators and the change lifecycle

Alongside the technical PA, the organization needs people and processes to govern policy content. In this section, a **human policy administrator** is a delegated organizational role, not a synonym for the NIST PA component.

### 12.1. Administrative scope must be bounded

Company A’s administrator may be allowed to edit certain rules for A without changing platform policies or company B. Operations to separate include authoring, reviewing, approving, publishing, revoking, and managing who has edit permissions.

Permission to edit policy can equate to the ability to escalate permissions for others or oneself. A role that cannot directly read invoices yet can edit rules to grant itself read access still impacts that data.

For sensitive changes, separation of duties, temporary permissions, additional authentication, and privileged access management appropriate to the organization may be applied. Not every policy operation should be treated as low-impact configuration.

### 12.2. An illustrative change workflow

1. **State request:** define the problem, subject, action, resource, conditions, and business owner.
2. **Draft change:** bound scope, attribute sources, duration, and exception cases.
3. **Evaluate:** review cases that must be permitted, must be blocked, and related impacts.
4. **Approve:** authorized person confirms the specific version and release scope.
5. **Distribute:** deliver approved version to evaluation points; determine effective timing and application status.
6. **Observe:** monitor actual decisions and impacts; address un-updated points.
7. **Close or supersede:** review exceptions, expire temporary policies, and retain history.

The workflow above is an operational design example. It does not require every application to have the same tool or a fixed number of approval steps.

### 12.3. Rolling back to an old version is also a permission change

An old version may contain permissions that were deliberately revoked. Therefore, rolling back to an old version is not merely a technical operation to clear an error; it is necessary to examine which permissions will take effect again.

In deployments with multiple evaluation or enforcement points, you must also know which component is using which version. Changing an “active version” label in the repository does not prove every point is using the same content.

## 13. Relationships with other IAM components

| Topic | Relationship to PA and limits to maintain |
| --- | --- |
| Authentication and MFA | Provides basis for identity and authentication process; PA does not turn strong authentication into permissions on all resources |
| IdP, SSO, and federation | May provide trusted login results; successful identification does not replace deciding and applying permissions |
| OAuth/OIDC | Have their own protocol artifacts and purposes; do not call every PA-related token an access token or ID token |
| Sessions | Decisions may bind to a session or access path scope; must be distinguished from IdP and application sessions |
| RBAC and ABAC | Organize and evaluate permission conditions; PA must preserve limits of the applied result |
| Joiner, Mover, Leaver | Generates identity and access-need changes; must reflect to decision and enforcement points |
| Workload identity | Protects both accessing service identities and PA, PE, PEP identities when they communicate |
| PAM and least privilege | Restricts policy administration, trust configuration, and commanding enforcement points |

PA is a responsibility in access control architecture, not a generic name for all of IAM. An application may also enforce permissions without an independent block named PA; even then, it must clearly explain where decisions turn into resource-protecting behavior.

## 14. Auditing from policy to actual behavior

A useful investigation chain needs to connect three layers:

```text
Policy version and relevant data
    -> access decision
    -> control request and enforcement status
```

Example events self-defined by the illustrative system:

```text
Event 1
    type: ACCESS_DECIDED
    decisionId: decision-482
    subject: user-781
    resource: invoice-service
    effect: ALLOW
    policyVersion: invoice-entry-v12

Event 2
    type: ACCESS_APPLY_REQUESTED
    decisionId: decision-482
    enforcementPoint: gateway-a
    accessHandle: access-91
    desiredState: ACTIVE

Event 3
    type: ACCESS_STATE_CONFIRMED
    decisionId: decision-482
    enforcementPoint: gateway-a
    accessHandle: access-91
    observedState: ACTIVE
```

Event names are purely explanatory. In actual operations, timestamps, correlation IDs, outcomes, and info needed for investigation must be added per system data policy.

For policy changes, you need to know who authored, who approved, which version was released, and which scope was affected. For PA commands, distinguish the decision issuer, commanding service, and target enforcement point.

Do not log private keys, control secrets, or full tokens. Logs must have restricted read access and integrity protection; a party able to both open permissions and erase all traces undermines accountability.

## 15. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| PA is a human sitting and approving every access request | In the zero trust model used in this lesson, PA is the technical component executing decisions |
| PA, PAP, and PE are the same block | They describe distinct responsibilities; actual models and boundaries must be examined |
| Having an `ALLOW` decision means access has been granted | Must be applied properly at the enforcement point and actual status known |
| Sending a revocation command means access is definitely closed | Must confirm or reconcile; unknown state must be represented accurately |
| Passing through the PEP permits doing everything in the application | Action, object, and data-level permissions still must be checked within protection scope |
| PA operates on the internal network so it needs no dedicated identity | Control plane and control permissions still need authentication, authorization, and scope limits |
| A delayed old allow command can be applied normally | Validity must be checked and old decisions prevented from reversing newer states |
| When IAM components fail, temporarily open everything to keep service running | Disruption behavior must follow authorized policy with explicit limits |
| Someone editing policy lacks data permissions so risk is low | Ability to edit policy can indirectly open permissions on data |

## 16. Comprehensive example: revoking temporary permissions

Minh is permitted to access an internal reporting service to handle time-limited work. An authorized person approves the scope; the versioned policy is distributed to the evaluation point.

When Minh starts work, the PE evaluates identity, temporary permissions, and relevant conditions. The PA commands the PEP to establish the right access path. The reporting application still checks the dataset Minh may use.

When the temporary permission expires, the change is reflected to the PE via the designed mechanism. The PA instructs the PEP to terminate affected access and tracks confirmation. If a PEP does not respond, the system keeps an unconfirmed state and handles it per operational policy, without reporting complete revocation for that point.

If an old setup command is resent later, validity and state-ordering mechanisms must prevent it from reopening the terminated access path. Logs need to link approval, decision, control command, and final state.

This example shows least privilege includes both **the right scope** and **the right time**, and must manifest in actual access state.

## 17. Questions when defining Policy administrator responsibilities

When examining a system, look for concrete answers:

- Does the term PA refer to a technical component or a human role; under which model are PAP, PE, PDP, and PEP defined?
- Which party has decision authority and how does the PA verify the decision’s source, context, and validity?
- To which subject, resource, organization, and access path are control commands bound?
- Can we know whether the PEP actually applied it or merely received the request?
- How are duplicate commands, delayed commands, lost responses, and unconfirmed states handled?
- Within what scope and timeframe do identity, permission, or condition changes take effect at enforcement points?
- Who can edit policies or control configs, and can they self-open permissions via an indirect path?
- Do logs connect policy version, decision, control command, and actual behavior without exposing secrets?

These answers place the PA in its right responsibility: turning permitted decisions into scoped, lifecycle-managed, and traceable access control.
