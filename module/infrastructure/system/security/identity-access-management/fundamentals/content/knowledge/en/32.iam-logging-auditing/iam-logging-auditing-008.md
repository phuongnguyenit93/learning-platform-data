# Privilege elevation

## 1. Privilege elevation and audit goals

**Privilege elevation** is when a subject gains the ability to perform more privileged actions than in their previous state, within a defined scope and duration or via a persistent permission change. This can be legitimate, such as an engineer activating operational permissions to handle an incident, or unauthorized due to authorization bugs and abuse.

In the IAM logging and auditing chapter, it is necessary to answer not only "who became admin?" but also:

- Through which path did the privilege appear, and who had authority to allow it?
- To which resources, tenants, and actions do the actual permissions apply?
- What did the subject do using those privileges?
- Upon expiration or revocation, to what extent did access capability cease?

An `ADMIN_LOGIN_SUCCESS` event is insufficient to answer these questions. Logging in with an admin account, being approved to activate permissions, and executing a privileged operation are distinct events.

For example, Lan normally has log read access, and only activates service restart permissions for project `project-41` during an incident response window. Audits must prove restart permission was granted in the right scope, used for the right purpose, and ended per policy—not infer that Lan administers the entire tenant.

## 2. Distinguishing eligibility, activation, and permission usage

| Concept | Meaning | What is not yet proven |
|---|---|---|
| Eligibility | Subject is eligible to request a role per policy | Does not mean the role is currently active |
| Request | An activation request was created | Does not mean it was approved |
| Approval | Request passed required approval step | Does not mean permissions are established at all resources |
| Activation | Permission is activated per system model | Does not mean a privileged operation has occurred |
| Privileged operation | An action using privilege at a resource | Need to know authorization decision and execution outcome |
| Deactivation or expiration | End of active state | Does not by itself prove all derived tokens, caches, and grants expired |

Step-up authentication also differs from privilege elevation. Completing MFA may be a prerequisite before activation, yet does not by itself grant an unauthorized role. Conversely, assigning a role in the control plane does not replace session and identity checks when executing operations.

Microsoft Entra PIM is an example of managing time-bound and approval-conditioned role activation. The product model helps illustrate separating eligible permissions from active permissions; terminology and execution of other systems must be defined separately. [Microsoft Learn: What is Privileged Identity Management?](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/pim-configure).

Not every system has PIM or the same lifecycle type. A direct permission-granting model still requires auditing the granting, editing, usage, and revocation of privileges, even without an event named `activation`.

## 3. Paths that can increase effective permissions

Monitoring only `assign Admin role` will miss many ways permissions form:

| Change path | Example | Evidence to link |
|---|---|---|
| Temporary role activation | Enable on-call operational rights | Eligibility, request, approval, activation, and duration |
| Direct role assignment | Add admin permission to a principal | Actor, subject, role, scope, and change basis |
| Group membership change | Add someone to a group holding strong permissions | Membership change and group assignments |
| Edit role definition | Add sensitive permission to an active role | Role version, permission diff, and affected assignments |
| Change policy or attributes | Edit ABAC condition giving subject higher rights | Policy or attribute diff, management source, and access decisions |
| Application delegation | Grant app permissions, consent, or on-behalf-of rights | Client, actor, permission set, tenant, and delegation mechanism |
| Create credential for strong identity | Add key for privileged service principal | Credential metadata and target identity's privileges |
| Impersonation or assume-role | Subject acts in another permission context | Original subject, executing actor, role, and delegation chain |

A new credential does not always alter the principal's permissions. However, it can create another path to control a privileged identity. Audits must look at both permission changes and changes in the ability to use permissions.

Role name alone is insufficient to gauge risk. A role named `Support` can still create credentials or alter admin recovery if permissions are defined too broadly. Classify by actual capabilities, not just the word `Admin` in the name.

## 4. Event lifecycle for an activation

An illustrative lifecycle can be modeled as follows:

```mermaid
flowchart LR
    A[Eligible] --> B[Request activation]
    B --> C[Evaluate conditions and approval]
    C -->|Not met| D[Denied or canceled]
    C -->|Met| E[Establish activation]
    E --> F[Use permission in scope]
    F --> G[Expire or proactively revoke]
    G --> H[Reconcile remaining effective permissions]
```

The event names below are suggested application schema names:

| Milestone | Illustrative event | Semantics to preserve |
|---|---|---|
| Request created | `iam.elevation.requested` | Request saved; permission not yet granted |
| Approved | `iam.elevation.approved` | An authorized party approved a specific scope |
| Denied | `iam.elevation.denied` | Activation disallowed per evaluated conditions |
| Permission established | `iam.elevation.activated` | Activation successfully recorded at management component |
| Execution | `iam.privileged_operation.completed` | Privileged operation yielded outcome at resource |
| Termination | `iam.elevation.expired` or `iam.elevation.deactivated` | Active state ended per corresponding mechanism |
| Failure | `iam.elevation.activation_failed` | Request existed but establishing permission failed |

Do not log `activated` upon merely receiving a request or starting a background job. For asynchronous processing, define which milestones are accepted, scheduled, and completed.

Extensions, scope changes, or role changes after approval can make request content diverge from approved content. Changes expanding permissions must be evaluated per policy, potentially requiring new approval; audits must preserve versions of each decision.

## 5. Clearly recording who requested, who received, and who approved

An elevation workflow has multiple subjects:

- **Requester:** person or workload requesting the change.
- **Subject:** identity receiving the privilege.
- **Approver:** subject approving per policy.
- **Executor:** component actually creating the assignment or activation.
- **Producer:** component emitting the observed event.

These roles can overlap in an approved model, yet should not be collapsed into a single ambiguous `user` field. In particular, an automated service creating an assignment is not always the party that decided to grant permission.

If policy requires separation of duties, audits must show the approver actually meets that condition. Do not treat a client-sent `approvedBy` string as proof of approval. Approval source, status, scope, and authorized approver must be verified.

Do not conclude that two different accounts always represent two independent humans. Governance models must identify relevant ownership and delegation relationships. If self-activation is permitted for certain roles without a human approver, accurately record that policy allows self-activation rather than fabricating a fake approval.

Tickets and reasons are supporting data. A well-formed ticket ID does not by itself prove a request was approved or the ticket remains valid. Justification fields can also contain sensitive data or untrusted content and must be bounded and sanitized before storage.

## 6. Activation event schema

An activation audit event might contain:

```json
{
  "eventId": "event-914",
  "schemaVersion": "1",
  "eventType": "iam.elevation.activated",
  "eventTime": "2027-01-10T09:00:00Z",
  "producer": "privileged-access-service",
  "tenantId": "minh-an",
  "requesterId": "engineer-17",
  "subjectId": "engineer-17",
  "executorId": "privilege-controller",
  "elevationRequestId": "elevation-request-72",
  "activationId": "activation-208",
  "approvalRef": "approval-618",
  "roleAssignmentId": "assignment-482",
  "roleId": "service-operator-6",
  "roleDefinitionVersion": "role-v4",
  "scope": {
    "tenantId": "minh-an",
    "type": "PROJECT",
    "id": "project-41"
  },
  "validFrom": "2027-01-10T09:00:00Z",
  "validUntil": "2027-01-10T09:30:00Z",
  "operationOutcome": "COMMITTED",
  "policyVersion": "elevation-policy-19",
  "ticketRef": "incident-713",
  "requestId": "request-614"
}
```

This is an illustrative schema and duration, not a universal format or maximum lifetime. `activationId` is an audit reference, not an access token or session cookie.

A `COMMITTED` event only asserts state at the emitting component was saved per contract. Whether permissions reached every API, device, or cache must be verified per target system mechanisms. A valid permission in the control plane also does not guarantee a specific operation will pass all resource conditions.

Role definitions can change while an activation remains active. Know whether the system uses a role snapshot or evaluates current role state, and log the relevant version for investigation. Do not rely solely on current role names when explaining historical permissions.

For denied activation requests, log structured reason codes and appropriate grounds. Do not generate an `activationId` implying active permission if no actual activation occurred.

## 7. Linking activation with activity at resources

Audits of permission lifecycles and audits of permission usage often reside in different places. The IAM component knows which assignment was turned on; the resource API knows which action was executed and its outcome.

| Source | Primary evidence | Limitations |
|---|---|---|
| Privilege management system | Eligibility, approval, activation, duration | Does not implicitly know every operation at resources |
| IdP or session system | Authentication, re-authentication, related sessions | Login does not prove permission was used |
| Resource API or control plane | Action, target object, authorization decision, outcome | May not know original approval workflow |
| Operating system or database | Operations at execution layer | Principal may be a workload or technical account |

If the backend knows which assignment or activation formed the basis for `Permit`, log a stable reference to that basis per system schema. Do not ask clients to self-declare `usedActivationId` and treat it as proof of permission usage.

When no direct link exists, candidates can be searched by principal, tenant, scope, and time window, while maintaining appropriate confidence levels. One person can simultaneously hold standing permissions, group permissions, and multiple activations. Same person, same hour is insufficient to prove an operation used the exact activation under investigation.

Microsoft Entra PIM for Azure resource roles allows viewing resource activity during a selected activation. This is an example of connecting privilege lifecycles with actual actions rather than stopping at activation history. [Microsoft Learn: View activity and audit history for Azure resource roles](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/azure-pim-resource-rbac).

## 8. Preserving workflow identifiers across asynchronous processing

One activation may span multiple requests: creating the request, approver accepting, scheduler activating, and worker revoking upon expiration. Correlation IDs of individual requests can differ.

Distinguish:

```text
elevationRequestId  -> stable elevation request
activationId       -> a single permission activation instance
requestId          -> a single request at a specific component
eventId            -> a single event, kept constant on delivery retries
```

Do not lump all activations of a person into the same workflow solely because of the same subject. A denied request followed by a recreated one is a separate history that must remain clear.

In Microsoft Entra PIM, documentation notes that `CorrelationId` can vary across steps of the same activation/deactivation cycle and uses `roleAssignmentRequestId` to correlate related events. These are product field names; when normalizing, maintain mapping rather than assuming a single correlation ID spans the entire cycle. [Microsoft Learn: Correlating events related to the same activation cycle](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/pim-how-to-use-audit-log#correlating-events-related-to-the-same-activation-cycle).

Pipelines can deliver duplicates or arrive late. Deduplicate by source namespace and verified event ID, keep event time alongside ingestion time, and monitor latency. If approval has not yet appeared in the log store, that could be a telemetry gap; check authoritative workflow state before concluding an unauthorized activation.

For application-managed state changes, durable writing mechanisms such as an outbox alongside the transaction reduce the risk of granting permissions while losing events. Denied or failed events also need proper logging paths rather than rolling back with failed transactions and vanishing completely.

## 9. Auditing when privileges expire or are revoked

An activation having `validUntil` does not guarantee everywhere stops accepting permissions on time if the system still uses caches, permission-carrying tokens, or long-lived connections.

Example needing reconciliation:

```text
09:00  Activation established for project-41.
09:10  A restart operation executes under valid permission.
09:30  Activation reaches expiration time.
09:31  A new request continues asking for the privileged operation.
       -> check execution outcome at the resource, not just portal state.
```

Timestamps are illustrative. Systems must define how validity is evaluated, how in-flight requests are handled, and practical propagation limits. Do not take event ingest timestamps in place of operation execution time.

When seeing operations after an activation window, first check whether another valid permission basis exists. If no basis remains yet the API still returns `Permit` due to stale caches or missing checks, that is an issue to address. Do not assume every action after an activation is automatically unauthorized if the subject still holds another assignment.

Track revocation outcomes in layers: assignment ended, cache invalidated, affected sessions acted upon, and new operations denied in scope. Do not log "fully revoked" when a component only sent a revocation request.

Permissions spawned during privilege windows also require review. Someone might create an API key, add a credential, or grant permissions to another principal. That person's activation ending does not automatically delete created objects unless the system has a corresponding policy.

## 10. Detecting elevation patterns needing investigation

| Observed pattern | What to cross-reference |
|---|---|
| Activation without required approval basis | Policy at that time, late-arriving data, and authoritative workflow state |
| Actual scope or duration broader than approved content | Versions of request, approval, and committed activation |
| Policy altered then strong permissions immediately activated | Actor, change reason, approval, and post-activation activity |
| Existing role edited to add strong permissions | Permission diff and benefiting principals, not just role name |
| Member added to privileged group out-of-band | Who altered membership, group assignments, and change basis |
| Privilege used to create credentials or grant standing access | Created objects and remaining access capability post-activation |
| Actions outside scope or after no permission basis remains | Resource authorization decision, tokens/caches, and other roles if any |
| Emergency account used | Emergency situation, responsible person, scope, and post-use reconciliation |

An illustrative rule can be described in pseudocode:

```text
When receiving a committed activation event:
  identify policyVersion and corresponding approval requirements
  cross-reference request, subject, tenant, role, scope, and validity window
  if data is missing:
      create reconciliation task and monitor log latency/sources
  if evidence conflicts with policy or approval:
      alert per impact level and response workflow
```

This is not an as-is production rule. Handle permissions granted via other mechanisms, time-bound policy changes, retries, and approved exceptions.

Do not automatically lock out all administrators merely because activation counts rise during an incident response shift. Conversely, a valid ticket is no reason to overlook exceeding scope, disabling logs, or creating unplanned credentials.

## 11. Protecting audits from privileged subjects themselves

Elevation history contains sensitive data regarding governance structure, identity permissions, and resource scopes. Someone permitted to activate a role does not implicitly need permission to delete audits or read full history across all tenants.

Separate event emission, investigative reading, and storage administration permissions where the model allows. If one account can elevate privileges, disable log sources, and delete audit copies, multiple controls depend on a single point of failure.

Separately monitor changes to audit configuration, retention, detection rules, and pipeline credentials. Know which changes can stop data from appearing so silence is not misinterpreted as absence of privileged activity.

Do not log access tokens, privileged credentials, MFA codes, cookies, or secrets used for emergency accounts. Metadata and investigative references can be saved; sensitive ticket or justification content must be bounded and handled safely.

Session recording, if used, does not replace structured auditing. It may not cover all APIs, background processes, or connection paths. Audits must clearly state actual observation coverage while protecting sensitive data that may appear in session recordings.

Incomplete or missing logs do not prove behavior was legitimate. When evidence for a critical change is missing, reconcile state, emitters, and related trails instead of fabricating historical events to fill gaps.

## 12. Verification and full-cycle reconciliation

| Verification scenario | Expected outcome |
|---|---|
| Subject only eligible, not yet active | Not reported as having used privileges |
| Request approved but activation fails | Distinguishes approval from permission establishment result |
| Workflow spans multiple asynchronous requests | Linked via stable identifiers, not just one correlation ID |
| Client sends self-declared approver or activation ID | Not treated as verified evidence |
| Scope expanded after approval | Re-evaluated against policy and preserves full change history |
| Principal holds multiple assignments simultaneously | Action's permission basis not misattributed |
| Role definition edited during activation window | Can explain permissions by version and system evaluation model |
| Expired while stale tokens or caches remain | Resource acceptance or denial measured per design |
| New credentials or grants created during privilege | Independently reconciled when activation ends |
| Event arrives late or delivered in duplicate | Does not create fake activations or premature missing-approval conclusions |
| High-privilege user affects log pipeline | Appropriate controls and trails exist |

Useful metrics include percentage of activations with full basis, standing vs. temporary privilege levels, observed setup/revocation latency at resources, out-of-band changes, and rate of unlinkable events. Do not merely count how many people currently hold an admin role.

Complete privilege elevation auditing maintains the chain from request to grant basis, from activation to actual action, and from end time to remaining permissions. That chain distinguishes legitimate operations from abuse while verifying least-privilege principles across both time and resource scope.
