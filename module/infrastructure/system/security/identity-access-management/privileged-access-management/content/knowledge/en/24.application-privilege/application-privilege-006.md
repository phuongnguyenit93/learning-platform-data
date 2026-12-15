# Impersonation permission

## 1. What is impersonation permission?

**Impersonation permission** is permission allowing an authenticated identity to execute requests within the context of another identity, using a mechanism supported by the system. In applications, this feature often appears under names such as "log in as user," "support under customer context," or "execute as service account."

Within privileged access management, this is a sensitive capability: someone granted this permission can access data or operations that their personal account is not permitted to perform directly. Therefore, impersonation permissions must be inventoried and managed as a path leading to the target identity's permissions.

For example, a support agent needs to reproduce an invoice display bug for a customer. The application might allow the agent to open a support session attached to that user. If the design simply swaps the entire current identity for the customer user, the agent might inadvertently receive permission to change payment information, export data, or manage members.

An appropriate design must answer these questions separately:

- Who actually initiated the session or request?
- Which identity's context is being used?
- Which resources may be viewed and which actions may be performed?
- During what time window and under what conditions is this permission valid?
- What evidence shows what the initiator did?
- When termination is needed, which credentials, sessions, and tasks may still continue?

The goal is not to hide the operator behind the target identity. The goal is to allow a specific piece of work with a clear scope while maintaining accountability.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish actor, subject, impersonation permission, and resource-level permissions.
2. Identify privilege escalation paths through target identities and delegation chains.
3. Design support permissions or on-behalf-of execution permissions according to least privilege, JIT, and JEA.
4. Preserve the evidence chain from approval to actions at the target system.
5. Evaluate limits of session expiration, permission revocation, and already-issued tokens.

## 2. Identities and scopes to distinguish

### 2.1. Actor and subject

In this lesson, the following terms are used:

| Term | Meaning | Example |
|---|---|---|
| Actor | The identity actually initiating the request | Support agent Lan |
| Subject | The identity whose context or permissions are used during impersonation | Customer user Minh |
| Broker | Component checking and issuing impersonation capability | Support session issuance service |
| Resource server | Component protecting resources and deciding operations | Billing backend |
| Grant | Scoped and time-bounded permission assignment | Permitted to view a specific invoice in a support session |
| Approver | Principal with authority to approve | Shift lead or data owner |

Names and actual models depend on the platform. A product might not use the words actor or grant, yet governance systems still need to distinguish these roles.

An actor can also be a workload. For example, a deployment pipeline allowed to receive short-lived credentials for a deployment service account. In that case, preserve both the initiating workload identity and the target service account identity, rather than logging only a single shared account name.

### 2.2. Execution permission does not equate to impersonation permission

Someone with permission to administer a support screen is not necessarily allowed to open a session on behalf of customers. Someone allowed to impersonate account A is also not necessarily allowed to impersonate account B.

Conversely, an actor may be permitted to impersonate a subject holding resource permissions that the actor lacks directly. That can be a legitimate purpose of the mechanism. Therefore, it cannot be assumed by default that every operation must simultaneously belong to the actor's normal direct permission set.

What must be controlled is:

1. Whether the actor is permitted to create the exact type of impersonation context for the exact subject.
2. Whether the subject has permission to perform the operation on the resource.
3. Whether the session's grant and policy permit that operation in the current context.

### 2.3. Easily confused terms

| Mechanism | Distinguishing point | What needs verification |
|---|---|---|
| Direct access | Authenticated identity executes the operation itself | Permissions of that identity itself |
| Impersonation | Request is processed under another identity's context | Context-switching permission, target permissions, and original actor |
| Delegation | One party is entrusted to act on behalf of another | Actual scope and delegation chain |
| Password or key sharing | Multiple parties use the same secret to authenticate | Individual distinguishability is typically degraded |
| Dedicated support session | Application provides bounded support capabilities | Whether the backend enforces limits independently |

Impersonation and delegation are not always mutually exclusive terms. Some platforms use impersonation to implement a form of delegation. When designing, read the exact semantics of the mechanism in use rather than inferring from its name.

Storing actor in a log field also does not by itself turn password sharing into controlled impersonation. That field must originate from a trusted authentication source and bind to the actual action.

## 3. Two authorization gates

### 3.1. First gate: allowed to open an impersonation context

Before creating a session or credential, the system needs to evaluate conditions fitting the work type:

- Actor is authenticated and active.
- Actor belongs to the exact group permitted to request this permission type.
- Subject falls within approved scope.
- Target tenant, environment, and application match the request.
- Verifiable justification and support or change request.
- Valid approval if required by the work type.
- Enhanced authentication is sufficiently recent if policy requires it.
- Does not violate separation-of-duties rules or prohibited subject lists.

For workloads, authentication conditions must rely on workload identity and appropriate platform evidence. Do not mechanically apply human MFA workflows to an automated task.

### 3.2. Second gate: allowed to execute each operation

An opened session does not mean every subsequent request is permitted.

For an application design with backend-enforced session limits, the allow condition can be expressed as:

```text
ALLOW_OPERATION =
    VALID_EXECUTION_CONTEXT
    AND SUBJECT_CAN_ACCESS_RESOURCE
    AND OPERATION_IS_WITHIN_GRANT
    AND RESOURCE_IS_WITHIN_GRANT
    AND TENANT_AND_ENVIRONMENT_MATCH
    AND SESSION_CONDITIONS_HOLD
    AND NO_APPLICABLE_DENY
```

This is an illustrative design model, not a claim that every impersonation product automatically checks all of these conditions.

For example, the subject may have permission to edit invoices, yet the support grant only allows viewing one invoice. The backend must deny edit requests in that session. Hiding the edit button in the UI does not enforce this limit.

### 3.3. Limits must exist where decisions are made

A label such as `read_only: true` in a database has no effect if the resource server only checks the subject's token and ignores the grant.

If the underlying mechanism grants all of the subject's permissions, it may be necessary to:

- Use a dedicated target identity with narrower permissions.
- Provide support endpoints that perform only a defined set of operations.
- Place a policy enforcement layer capable of intercepting all related access paths.
- Use credential-bounding mechanisms if the platform genuinely supports them for the resources being accessed.

If a full token is handed to the actor's browser or tool and can call the target system directly, checks at a separate gateway alone do not guarantee limits. Access paths bypassing the gateway must also be considered.

## 4. Why does impersonation create paths to privilege?

### 4.1. The subject's permissions determine risk level

A small-sounding permission such as "allowed to generate tokens for the deployment account" can lead to the ability to alter production if that account holds deployment permissions.

Do not inventory only the actor's roles. Map which identities the actor can use, and what those identities can do.

```mermaid
flowchart LR
    A["Employee or workload A"] -->|"Allowed to impersonate"| B["Identity B"]
    B -->|"Resource permissions"| R["Sensitive resource"]
    B -->|"If further delegation permitted"| C["Identity C"]
    C -->|"Admin permissions"| P["Privileged system"]
```

The edge from B to C exists only when the platform and policy allow it. Do not assume every impersonation mechanism supports chaining, nor overlook chaining when the mechanism supports it.

### 4.2. Permissions can change after a grant is issued

Suppose today the subject only has report-viewing permission. Tomorrow the subject is added data-administration permissions. A long-lived impersonation relationship can become more dangerous even if the actor's permissions were not edited.

Therefore, reviews must examine:

- Direct and inherited permission changes of the subject.
- Group or role changes that the subject participates in.
- Further delegation policy changes.
- Abilities to create new credentials or alter access policies.
- New systems the subject can access.

JIT shortens the time an actor can open sessions, but does not automatically restrict the subject's permissions during that window. JEA requires explicitly defining which work may be executed.

### 4.3. Indirect paths must also be counted

An actor might lack direct impersonation permission yet hold permission to edit broker configuration, deploy code running under the target identity, or grant themselves credential-creation permissions.

Those capabilities must be inventoried as access paths to privileged identities. Reviewing only permissions named impersonate will miss other paths.

For example, someone managing a pipeline can change the code the pipeline runs under a privileged service account. Pipeline edit permission is then part of the administrative surface needing control, even if it does not appear on the impersonation grant screen.

## 5. Choosing the right use case

### 5.1. User support

Legitimate work may be reproducing a UI bug, checking an order's status, or verifying an erroneous notification.

Determine whether support truly needs user context or merely needs a dedicated support screen. If only checking an invoice is needed, a support endpoint reading that exact invoice can be easier to bound than receiving all of the user's permissions.

When using an impersonation session, the UI should clearly display that the actor is in support mode and which subject is selected. Ending the session must return the application to the authenticated personal context without mixing the two contexts.

### 5.2. Testing access policies

An administrator may need to test why a user is denied a function. If the goal is only permission evaluation, simulation or policy evaluation tools may be more appropriate than actually executing operations under that person's identity.

If a real API must be called, distinguish status-reading operations from operations with business impact. An HTTP GET endpoint can still create tasks or expose sensitive data if the application is designed that way.

### 5.3. Workloads executing under a service account

Pipelines or services can obtain short-lived credentials for a service account instead of storing long-lived keys.

Design must restrict which workloads may request, which service accounts may be selected, and which environments are permitted. Target identity permissions must still fit the job, instead of using one shared administrative service account for all pipelines.

### 5.4. Emergency situations

An incident may require higher permissions than a routine support session. In that case, have a separately defined break-glass flow with appropriate authority, expiration, alerts, and post-review.

Do not turn everyday support permissions into default emergency permissions. Each flow must reflect the exact purpose and scope the approver accepted.

## 6. Designing a clearly scoped grant

A good grant binds actor, subject, and work into an enforceable contract.

The example below is illustrative data for a hypothetical application. It is not a configuration directly applicable to any PAM or IAM product.

```yaml
grant_reference: GRANT-DEMO-042

actor:
  principal_reference: support-agent-lan
  organization_reference: operations

subject:
  principal_reference: customer-user-minh
  tenant_reference: tenant-demo-a

target:
  application_reference: billing-portal
  environment: production

scope:
  allowed_operations:
    - invoice.view
  resource_references:
    - invoice-demo-105
  excluded_capabilities:
    - payment.change
    - credential.manage
    - identity.delegate

justification:
  request_reference: SUPPORT-DEMO-208
  purpose: investigate-invoice-display-issue

approval:
  decision_reference: APPROVAL-DEMO-089
  approved_by_reference: support-supervisor

validity:
  not_before: "2030-01-15T08:00:00Z"
  expires_at: "2030-01-15T08:15:00Z"

controls:
  further_delegation_allowed: false
  live_grant_check_required: true
  audit_required: true
```

Timestamps and durations only illustrate structure. Actual durations must depend on the job, revocation enforcement capability, and sensitivity level.

### 6.1. An action allowlist is the primary component

Exclusion lists help express intent, but should not be the sole way to restrict permissions. If a new feature is added to the application without appearing on the deny list, support sessions should not automatically inherit that feature.

In the example, only `invoice.view` on the exact resource is permitted. Other operations are denied by default.

"View" scope also needs clarification: which data fields may be viewed, whether attachments may be downloaded, and whether bulk export is allowed. Reading data can still create major security impact.

### 6.2. Approvals must bind to the exact request

An approval to view an invoice in tenant A must not be reused to alter payment details in tenant B.

When the actor changes the subject, resource, action type, or duration beyond the approved scope, the system must re-evaluate and may require new approval.

A ticket ID is only a reference to a workflow. A string resembling a ticket ID does not prove the ticket exists, the actor was assigned, or the content was approved.

### 6.3. Distinguish expiration clocks

Grants, tokens, browser sessions, and background tasks can have different lifecycles.

For example, a grant expires at 08:15 while a credential is still accepted by the target system until 09:00. If the target does not check the grant and the token is not invalidated via supported mechanisms, usable permissions can extend beyond the approved window.

Design must choose and verify expiration enforcement mechanisms, rather than merely showing a countdown timer in the UI.

## 7. Recommended processing flow for applications

```mermaid
sequenceDiagram
    participant A as Actor
    participant B as Support broker
    participant P as Policy and approval source
    participant R as Resource backend
    participant L as Audit system
    A->>B: Request specific subject and task
    B->>P: Verify permission, scope, and approval
    P-->>B: Decision with granted scope
    B->>L: Record grant issuance event
    B-->>A: Bounded execution context
    A->>R: Request operation in that context
    R->>P: Check grant and active conditions
    P-->>R: Policy result
    R->>R: Check subject and resource permissions
    R->>L: Record decision and request reference
    R-->>A: Allowed or denied result
```

This is a reference model. Systems may use embedded policy engines, caches, or different token-issuing components. If using caching, cache duration and invalidation mechanisms must be compatible with permission termination requirements.

### 7.1. Create sessions using verified identity

The actor must come from trusted server authentication context. Do not take the actor from a client-supplied parameter like `requestedBy`.

The client-requested subject is only an input needing verification. The server must confirm the subject exists, the tenant matches, and the actor is permitted to request that exact subject.

For web-based support session creation operations, apply appropriate protections for state-changing endpoints, including anti-CSRF protection matching the authentication mechanism in use.

### 7.2. Do not pass the broker's full administrative permissions through

The broker may have broad technical capabilities to serve many requests, yet each session must receive only the approved scope.

If the broker uses its own permissions to execute a request without checking which subjects and resources the actor may affect, the broker can become a confused deputy: a privileged component tricked into acting beyond the requester's authority.

Each request must bind actor, subject, tenant, task, and resource. The actor's permission to call the broker is insufficient to permit every operation the broker can do.

### 7.3. Every request needs a trusted context

Execution context can be held server-side or transmitted via an integrity-protected mechanism. Implementation must validate issuer, audience, and required constraints.

A signed token only proves content was signed by the issuer and unmodified per verification mechanisms. It does not by itself prove the grant was not revoked or that the bearer holding the token is the original actor.

If the design requires binding tokens to a specific client or session, corresponding proof and verification mechanisms must exist. An `actor_id` field inside a bearer token does not by itself prevent another party from using a stolen token.

## 8. Backend verification pseudocode

The snippet below describes application design, not the API of a specific library. Functions named as checks only represent controls that must be implemented and verified.

```text
function executeSupportOperation(request, authenticatedContext):
    execution = verifyExecutionContext(authenticatedContext)

    grant = loadGrantFromTrustedStore(execution.grantReference)

    require grant.status == ACTIVE
    require trustedNow() >= grant.notBefore
    require trustedNow() < grant.expiresAt

    require execution.actorReference == grant.actorReference
    require execution.subjectReference == grant.subjectReference
    require execution.tenantReference == grant.tenantReference
    require execution.audience == grant.applicationReference

    resource = loadResourceUsingTenantBoundary(
        grant.tenantReference,
        request.resourceReference
    )

    require resource.tenantReference == grant.tenantReference
    require grant.allows(request.operation, resource.reference)

    subject = loadCurrentSubject(grant.subjectReference)
    require subject.isEnabled
    require subjectPolicy.allows(subject, request.operation, resource)

    require sessionPolicy.allows(execution, grant, request)
    require noApplicableDeny(execution, grant, request, resource)

    recordDecisionDurably(
        actor = grant.actorReference,
        subject = grant.subjectReference,
        grant = grant.reference,
        operation = request.operation,
        resource = resource.reference,
        decision = ALLOW
    )

    result = executeBusinessOperation(request.operation, resource)

    recordOutcome(
        grant = grant.reference,
        request = request.correlationReference,
        outcome = result.outcome
    )

    return filterResponseForSupportScope(result, grant)
```

### 8.1. What the pseudocode aims to clarify

First, resources are looked up within the established tenant boundary. Checking only a global resource ID without checking the tenant can create cross-customer access vulnerabilities.

Second, current subject permissions and grant scope are evaluated separately. A grant allowing viewing does not give the subject permission to view a resource the subject was never allowed to access.

Third, returned results remain subject to data controls. Allowing an endpoint call does not necessarily permit returning all fields, download links, or embedded data.

Fourth, denial branches also need appropriate auditing, though omitted from the pseudocode for readability.

### 8.2. Audit and business operations are not automatically atomic

Recording a decision before an operation does not prove the operation succeeded. Recording an outcome after an operation can fail after business execution completed.

Design must distinguish "allowed," "started," "completed," "failed," and "outcome unknown." Durable recording, an outbox, or reconciliation mechanisms may be required depending on architecture.

For permission types requiring mandatory auditing, policy must define how to handle cases where the audit write path fails to meet requirements. Do not default to allowing continuation and recording success despite failing to persist evidence.

### 8.3. Decisions must not be reused indefinitely

A successful check at session start does not replace all subsequent checks. The subject may be disabled, resources may change state, or the grant may be revoked.

For high-impact operations, consider evaluation timing close to execution and appropriate transactional mechanisms to reduce the time-of-check to time-of-use gap. Concurrent changes cannot all be solved with a single check at login.

## 9. Preserving identity boundaries across application tiers

### 9.1. Do not trust client headers merely because header names look reasonable

A client can send headers such as `X-Actor`, `X-User`, or `X-Tenant`. Those values do not become trusted identities merely because a gateway or backend reads them.

If the architecture uses a trusted proxy to forward identity:

- The proxy must authenticate clients per defined mechanisms.
- Sensitive headers from untrusted sources must be stripped or handled per explicit policy.
- The backend must authenticate the exact proxy allowed to supply that context.
- Direct call paths to the backend must be accounted for.
- Actor and subject contexts must have verifiable origin and integrity.

The above requirements are design principles. Specific configurations depend on the platform and deployment.

### 9.2. Do not leak context across requests

Multi-user applications may reuse threads, connections, or pooled objects. If impersonation context is held in global variables or improperly cleaned up, a later request may erroneously run under the previous subject.

Pass context per request scope or framework context mechanisms, and manage lifecycles properly for asynchronous processing as well.

For database connections supporting session-context switching, verify restoration before returning connections to the pool. Do not infer that clearing a variable in the application automatically restores all state on the target system.

### 9.3. Asynchronous tasks need a separate contract

A request inside a support session may create a job that continues running after the user closes the browser.

Decide in advance:

- Whether the grant allows creating that job.
- Under which identity the job executes.
- Whether the job must re-check the grant when starting or mid-run.
- Whether session expiration cancels the job, blocks new actions, or does not affect already-accepted jobs.
- Whether evidence preserves the original actor and subject when passing through queues.

Do not implicitly convert a short-lived data-view grant into permission to run a long-lived data-export job.

## 10. Auditing: tracing both actor and subject

An event stating only "Minh viewed invoice" is incomplete if the actual operator was Lan in a support session.

At minimum, determine fields appropriate for the system:

| Group | Information to retain |
|---|---|
| Identity | Actor, subject, identity type, domain or tenant |
| Permission | Grant, approval decision, policy version if any |
| Action | Operation type, resource, environment |
| Time | Event timestamp, intake timestamp |
| Outcome | Allow or deny, business outcome, reason |
| Linkage | Session, request, job, and related log sources |
| Quality | Missing fields and attribution confidence |

Hypothetical event example:

```yaml
event_type: support-operation
event_reference: EVENT-DEMO-608
event_time: "2030-01-15T08:06:20Z"

actor_reference: support-agent-lan
subject_reference: customer-user-minh
tenant_reference: tenant-demo-a
grant_reference: GRANT-DEMO-042

application_reference: billing-portal
environment: production
operation: invoice.view
resource_reference: invoice-demo-105

authorization_decision: ALLOW
business_outcome: SUCCESS
request_reference: REQUEST-DEMO-773
approval_reference: APPROVAL-DEMO-089
```

Do not put access tokens, passwords, session cookies, or full invoice contents into this event.

### 10.1. Linking approval, grant issuance, and usage

It must be possible to trace from usage events back to grants and approvals, and from grants to find executed operations.

A "token issued" record does not prove the token was used. An operation record at the target also does not always self-contain the full original actor. Understand which fields each source provides and how to join them.

If a platform cannot record the actor at the target, do not fill in the actor by guessing and treat it as fact. Keep linkage references, state confidence limits, and supplement evidence from the broker.

### 10.2. Protecting the audit system

Users exercising impersonation permissions should not simultaneously be able to delete evidence of their own activities.

Manage read permissions, configuration-change permissions, retention periods, and integrity protection capabilities per organizational requirements. Logs can contain sensitive data, so read permissions must also be restricted.

Session recording can supplement context for some interactive sessions, but does not replace auditing at the API or target resource. A background action or direct API call may not appear in screen recordings.

## 11. Expiration and revocation: verify actual effectiveness

### 11.1. Revoking new issuance vs. blocking active permissions

When removing an actor's impersonation permission, the system may only stop the actor from requesting new credentials. Already-issued credentials or opened sessions may remain valid depending on mechanisms.

Distinguish:

1. Permission to request new grants.
2. Existing grants.
3. Issued tokens or credentials.
4. Sessions at the application or target system.
5. Created background tasks.
6. Other permissions or credentials created while privileged.

Do not claim a single logout, role deletion, or secret rotation automatically handles all six layers.

### 11.2. Controlled session termination

A termination workflow may need to:

- Block creation of new grants or tokens.
- Mark grants inactive.
- Make resource servers aware of changes per supported mechanisms.
- Invalidate revocable sessions or credentials.
- Handle background tasks per defined contracts.
- Verify subsequent access attempts are denied in the right places.
- Record termination events and execution outcomes.

If a bearer token type expires only by time with no additional state checks, design must account for that window. Short lifetimes reduce the usage window, but do not mean the token was revoked immediately.

### 11.3. Reviewing changes created by the session

Ending a session does not undo data or permissions altered earlier.

If the session could add credentials, create memberships, or edit policies, investigate those changes during incident response. An overly broad subject can create access paths outliving the initial impersonation session.

## 12. End-to-end scenario: invoice support

The Billing Portal application has two tenants, A and B. User Minh belongs to tenant A and has permission to view invoices and change payment methods. Agent Lan needs to handle a ticket about an error displaying Minh's invoice 105.

### 12.1. Initial design

A "Login as user" button creates a session holding all of Minh's permissions. The support UI hides the payment-change button, but the backend sees only Minh's identity.

Consequences:

- Lan can call the payment-change API directly if knowing the endpoint.
- Business logs record only Minh, making it hard to trace Lan.
- If the client changes the user ID, the system might select the wrong subject.
- Closing the support window does not necessarily terminate issued credentials.

The problem lies in how permissions are enforced, not just button placement on screen.

### 12.2. Enforced bounded design

The system issues a grant binding Lan, Minh, tenant A, the specific ticket, and the operation to view invoice 105.

The backend checks the grant on each support call, checks Minh's current permissions, and returns data within support scope. Operations to change payment or view resources belonging to tenant B are denied.

Logs retain actor Lan and subject Minh, alongside grant and request links for lookup.

If the current platform cannot enforce limits when issuing Minh's token, the team must choose a dedicated support path or a target identity with appropriate permissions. Do not issue a full token and then describe that session as read-only.

### 12.3. Expected outcomes

| Request | Result | Reason |
|---|---|---|
| Lan views invoice 105 in tenant A while grant is valid | Allow if subject permission is also valid | Exact subject, resource, and action |
| Lan changes Minh's payment | Deny | Outside grant scope |
| Lan views invoice 106 though Minh can view it | Deny in current grant | Resource not granted |
| Lan swaps subject for a tenant B user | Deny | Wrong subject and tenant |
| Another person uses context failing auth or session binding | Deny | Execution context cannot be verified |
| Lan continues calling after grant revocation | Deny per this design's grant-check mechanism | Grant no longer active |
| Subject Minh loses permission to view invoice | Deny | Grant does not re-grant permission to subject |

The example assumes the backend checks grant status directly. If deployment uses caching, measure and publish actual revocation latency rather than promising immediate effect.

## 13. Monitoring impersonation permissions in operations

### 13.1. Inventory relationships rather than just counting roles

An administrative catalog should answer:

- Which actors or groups may request impersonation.
- Which subjects may be selected.
- How far the subject's effective permissions reach.
- Whether the relationship has environment, tenant, or resource limits.
- Whether delegation chains or policy-change paths are involved.
- Who the business and technical owners are.
- Expiration date or most recent review cycle.
- Which mechanism enforces scope and permission termination.

A wildcard relationship to many subjects usually requires closer evaluation than a relationship to a single identity with clear duties.

### 13.2. Signals to investigate

Detections can be built for:

- Opening sessions against privileged subjects outside normal work scope.
- One actor selecting many subjects or tenants in a short period.
- Usage with no matching grant or approval found.
- Repeated denied operations outside grant scope.
- Creating credentials, changing permissions, or enabling further delegation inside a session.
- Post-revocation activity by actual event timestamps.
- Audit or broker configuration changes by parties using the permission.
- New delegation chains appearing outside the approved model.

These are signals needing contextual correlation. A major incident support surge may explain increased session counts, but does not by itself explain creating new administrative credentials.

### 13.3. Useful metrics

Track the percentage of relationships with owners, percentage of sessions linking actor and subject, percentage of sessions with properly scoped approvals, and revocation latency measured at the target.

Metrics on lost logs, missing actors, or sessions without closure outcomes are also important. Few alerts do not prove permissions are controlled if data sources are missing.

## 14. Verifying design before production use

The following verifications use permitted test identities and data. The goal is to confirm the backend enforces the exact contract, not merely check the UI.

| Verification group | Test | Expected evidence |
|---|---|---|
| Session opening permission | Actor lacking permission requests impersonation | No usable grant or credential created |
| Subject scope | Swap subject outside permitted list | Denied before switching context |
| Tenant boundary | Switch tenant or resource to another tenant | Backend denies and logs exact actor |
| Action scope | Call write API directly under view-only grant | Denied even though UI hid the function |
| Data scope | Request fields, files, or resources outside grant | Does not return out-of-scope data |
| Expiration | Call before, at, and after expiration per policy | Outcomes match defined time boundaries |
| Revocation | Revoke while token or session still exists | Measured time when access is actually blocked |
| Permission change | Remove subject permissions while grant is valid | New permissions reflected per design |
| Auditing | Execute both allowed and denied requests | Links actor, subject, grant, and outcome |
| Background tasks | Create job then close session or revoke grant | Job obeys published lifecycle contract |
| Context isolation | Interleave requests from multiple actors and subjects | No context leakage across threads or connection pools |
| Control disruption | Simulate grant source or audit failure | Error behavior matches policy, does not silently skip checks |

Pay special attention to testing call paths that bypass the UI and intended gateway. One safe support path does not compensate for a direct endpoint still accepting broadly privileged credentials.

Do not record only "revocation PASS." Retain revocation timestamp, retry timestamp, target results, and which token or session types were tested.

## 15. Cross-referencing mechanisms on real platforms

The following examples illustrate differences in enforcement; they are not configurations substituting for application design.

### 15.1. Kubernetes

In Kubernetes impersonation flows, the API server authenticates the caller, checks impersonation permissions, and then evaluates the request using the impersonated identity information. This shows that context-switching permission and request authorization decisions are distinct steps. Modes and bounding capabilities must be cross-checked against the cluster version and configuration in use. [Kubernetes User Impersonation Documentation](https://kubernetes.io/docs/reference/access-authn-authz/user-impersonation/).

### 15.2. Google Cloud service account impersonation

Google Cloud describes flows where an authenticated principal obtains short-lived credentials for a service account and uses them to access resources. Thus, review both permission to create credentials for the service account and the service account's permissions on target resources. Do not treat replacing long-lived keys with short-lived tokens as having solved all permission-scope issues. [Google Cloud Service Account Impersonation Documentation](https://docs.cloud.google.com/iam/docs/service-account-impersonation).

### 15.3. Traceability depends on the service

Google Cloud also notes that recording both credential-issuing identity and service account in audit logs is not uniform across all services. During implementation, inspect actual logs of the API type in use rather than assuming every event contains the full original actor. [Google Cloud Audit Logging Examples for Service Accounts](https://docs.cloud.google.com/iam/docs/audit-logging/examples-service-accounts).

The general lesson is to verify mechanisms where execution happens. Similarly named permissions across two products do not guarantee identical scope, expiration behavior, or audit evidence.

## 16. Analytical exercise

A company grants its support team permission to impersonate any user in production. The support session displays a "view only" label and expires in the UI after 10 minutes, yet the backend only verifies the subject's token. Audit logs record the subject and ticket name; they do not record the actor.

During a session, an agent opens a customer-list export function. The file is generated by a background job and the download link remains valid after the UI ends the session.

Answer:

1. Can we conclude the session is truly view-only from the UI label?
2. Which scopes are missing limits?
3. Why are subject and ticket information insufficient for accountability?
4. Does UI expiration resolve the background job and download link?
5. What must change so support work executes with appropriate permissions?

### Analysis guide

UI labels do not prove backend controls. Data export must be a separately granted business action; exported data and quantities must also fall within approved scope.

Permission to impersonate all users expands both subject count and reachable privilege levels. Restrict actor-to-subject relationships, tenants, environments, actions, and resources according to work needs.

Tickets can describe justification, but do not replace authenticated actor identity. Audits must bind original actor, subject, grant, action, and outcome, while protecting the integrity of the linkage chain.

Background jobs and download links have separate lifecycles. Design must decide who may create jobs, conditions for jobs to continue running, who may download results, and how to expire or revoke download permissions. Closing the UI session does not by itself prove those capabilities were blocked.

If the current impersonation mechanism does not support necessary limits, build a dedicated support path or use an identity with a narrower permission set. Deploy to production only after verifying direct paths, background tasks, expiration, revocation, and auditing.

## 17. Key points to remember

Impersonation permission is an access path to another identity's permissions and must be governed as a special privilege.

Effective design keeps actor and subject separate, checks both context-opening permission and per-operation permissions, and enforces scope at an authoritative backend or target system.

JIT limits how long permissions may be used; JEA limits what work may be performed. Both must tie to real enforcement mechanisms, not just UI labels or unchecked configuration data.

Traceability must connect approvals, grants, credentials or sessions, and actual actions. When ending permissions, verify tokens, sessions, background tasks, and any changes created during usage.
