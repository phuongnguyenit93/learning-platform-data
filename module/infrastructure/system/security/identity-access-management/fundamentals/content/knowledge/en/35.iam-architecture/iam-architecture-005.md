# Application plane: the application layer enforcing access in IAM architecture

## 1. Where does the application plane sit?

In this article, the application plane is the architectural layer comprising applications and services that consume identity information to serve business logic while enforcing access restrictions on their own resources.

It can include web interfaces, mobile apps, backends, APIs, background processing services, and business data access points. Not every component carries the same security responsibility: the UI can adapt the user experience, whereas the resource-controlling side must enforce permissions.

Naming and plane divisions can differ across architectures. Here, a plane is a logical division of responsibility, not a requirement to deploy as a separate cluster or standalone product.

For example, An Binh company uses an identity provider for SSO sign-in. Users then call a contract management API. The identity provider can verify who the caller is, yet the API must still decide which contracts that person may read, edit, or approve.

The application plane is where access decisions meet the actual resource and business logic. One successful sign-in cannot replace all of those checks.

## 2. Distinguishing groups of responsibilities

IAM architecture can be viewed through the following responsibility groups:

| Responsibility group | Example tasks |
|---|---|
| Identity and policy administration | Managing accounts, roles, entitlement approvals, client configurations, and rules |
| Identity capability provisioning | Authentication, authenticator management, issuing or verifying identity evidence |
| Application plane | Receiving identity context, evaluating or requesting permission evaluations, enforcing on business logic |
| Data storage and provisioning | Holding resources, attributes, ownership relationships, and data needed for decisions |
| Observability and audit | Recording events, decisions, and outcomes for operations and investigation |

This is a design-time division, not mandatory separate deployment tiers. One service may fulfill multiple roles, but must still specify its responsibility at each point.

The IAM team managing roles does not mean the IAM team inherently knows every business condition. For example, someone holding an approver role may still be disallowed from approving a contract they created themselves or a closed contract.

Conversely, application teams should not invent a different identity trust mechanism in each API just for convenience. Shared integration contracts preserve consistency in identity sources, evidence types, and attribute semantics.

## 3. Access flow from identity to resource

An illustrative flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Contract API
    participant V as Identity verification component
    participant P as Authorization decision component
    participant D as Business data
    C->>A: Request to read contract
    A->>V: Verify evidence per integration contract
    V-->>A: Trusted identity context
    A->>D: Fetch minimal required resource context
    A->>P: Subject, action, resource, context
    P-->>A: Decision and limits to enforce
    A->>D: Access data within permitted scope
    A-->>C: Result with limits applied
~~~

The diagram does not require each step to be a network call. Evidence verification or permission evaluation may reside in a library, middleware, or separate service.

The crucial point is that the application does not jump directly from "able to read a claim" to "allowed to return the resource." It must verify the origin and meaning of the information, then evaluate permissions for the specific request.

Fetching data to evaluate permissions must also be bounded. An API may need the contract's tenant, owner, and status before deciding, but should not load and distribute all sensitive content prior to the check.

When denied, the application does not return the content expecting the client to hide it. Restrictions must be enforced before data leaves the corresponding control point.

## 4. Accepting identity through a clear contract

Each application type must define which evidence is accepted, who issues it, and what that evidence is used for.

Models can include server-side sessions, API tokens, or workload identities. Do not mix them merely because they contain the same user identifier.

An integration contract must clarify:

- Trusted issuing sources.
- Accepted evidence types and usage flows.
- Intended recipients.
- Validity lifetimes and time handling.
- How integrity or status is verified.
- Semantics of subject identifier, tenant, and attributes.
- How missing, malformed, or unverifiable evidence is handled.

For tokens, successfully decoding content does not prove the token is valid. Checks appropriate to the token type and chosen trust contract must be executed.

A token intended for a different client or target does not automatically become valid evidence for calling the current API. For example, do not assume an ID token received during sign-in is an access token for every API.

Client-supplied identity fields, such as `userId`, `tenantId`, or `role` in the body or headers, should not be treated as truth just because the field name looks internal. If an intermediary provides context, ensure only trusted sources can create or modify that context.

Do not use email or display name as an immutable subject key if their lifecycles do not satisfy identification requirements. Applications need a stable mapping with a clear scope and handling for changes or account linking.

## 5. User interface, gateway, and backend have different roles

Hiding an "Approve" button in the UI can help users understand available features. It does not prevent another client from sending requests directly to the API.

Similarly, a gateway can verify tokens, rate-limit traffic, or apply general checks. Yet if the gateway lacks ownership context and contract state, it cannot replace every business decision.

| Component | Role it can take | What should not be assumed |
|---|---|---|
| Web or mobile UI | Tailor experience and invoke proper flows | That the client can protect data on the server's behalf |
| Gateway | Entry-point general checks, verify evidence per design | That every request passing the gateway has per-object permissions |
| Business backend | Check permissions by action and resource | That successful sign-in is sufficient |
| Data service | Apply query or data restrictions per responsibility | That all internal clients are trustworthy |
| Background worker | Execute tasks under granted identity and scope | That running without a user means no permission checks needed |

If the backend is only secure when every request passes through the gateway, the architecture must ensure direct access paths cannot bypass controls. An identity header attached by the gateway must be protected against external spoofing.

A backend-for-frontend (BFF) model can help manage sessions or keep certain sensitive details server-side. However, that backend must still check permissions on the actions it performs.

## 6. Decision point and enforcement point

Two roles can be distinguished:

- Policy Decision Point, abbreviated PDP: evaluates policy and issues a decision.
- Policy Enforcement Point, abbreviated PEP: controls the operation so that decision actually takes effect.

In the application plane, APIs, middleware, or the data access layer can act as the PEP. The PDP can be in-app logic or a component called by the application.

Different placements carry different trade-offs:

| Placement | Advantage | What must be managed |
|---|---|---|
| Decision inside the application | Close to business context, fewer network dependencies for decisions | Duplicated logic, version drift, and differing interpretations |
| Shared decision service | Centralizes part of policy and observability | Latency, availability, and input data freshness |
| Hybrid | Combines general checks with local conditions | Responsibility boundaries and check ordering |

No option automatically guarantees permissions are enforced properly. A PDP returning "deny" while the application proceeds with the operation is an enforcement-point failure.

Decisions can also carry constraints such as returning only specific fields or showing only masked data. If the application cannot enforce a mandatory constraint, it should not treat the decision as an unconditional permit.

Rules for handling indeterminate results, evaluation errors, or policy mismatches must be clearly designed. Do not turn a connection failure to the decision component into broader access permissions.

## 7. Combining permissions with resources and business state

An input model might include:

~~~text
Subject:
    verified identifier
    subject type
    attributes and entitlements from appropriate sources

Action:
    contract.read
    contract.edit
    contract.approve
    contract.export

Resource:
    specific contract
    owning tenant
    relationship to subject
    business status

Context:
    access method
    required authentication context
    time and relevant policy conditions
~~~

This is an illustrative model, not a product schema.

For example, approving a contract might require simultaneously:

~~~text
Valid identity
AND subject belongs to permitted tenant
AND has approval permission in corresponding scope
AND contract is pending approval
AND does not violate separation of duties
AND meets authentication requirements for the operation
~~~

A role named "approver" does not automatically supply all of these conditions. A scope allowing API calls can also be only a coarse check, not proving permission on a specific contract.

Tenant, ownership, and state information must come from appropriate sources. Merely comparing `tenantId` in the body against a `tenantId` declared by the same client does not establish a trustworthy security boundary.

Permission checks must also be per action. Reading a contract, viewing sensitive fields, and bulk exporting can have different scopes. Do not assume read access includes every way of copying or distributing data.

## 8. Tenant isolation and limiting returned data

In a multi-tenant system, a valid resource identifier does not prove the caller may access that resource.

APIs must check the relationship between the subject, the request's tenant, and the resource's tenant. If cross-tenant access is permitted, that permission must be described separately with its corresponding scope.

Paths to examine include:

- Reading, editing, or deleting objects by ID.
- Listing, searching, and pagination.
- Accessing attached files.
- Exporting reports or running background jobs.
- Support and administrative endpoints.
- Data caches or authorization decision caches.

For lists, do not merely check permissions on the endpoint and return all records. Query datasets must be restricted by policy, ensuring subsequent pages enforce the same scope.

If field masking or field restriction applies, enforce it on the data-return path, not solely on the screen. Responses should not contain fields the client is not allowed to receive even if the UI hides them.

Caches must preserve distinguishing factors that affect outcomes, such as subject, tenant, action, resource, and relevant policy state. A cache keyed solely by resource ID can return another subject's data or decision.

Do not stuff all identity data into caches to solve this. Choose keys, values, and lifecycles aligned with the cache's purpose, while protecting references that can link back to users.

## 9. Service-to-service calls and background jobs

When API A calls API B, B must know what it is trusting:

| Context | Question |
|---|---|
| Calling workload identity | Which service is connecting and what is it allowed to do? |
| User context if present | On whose behalf is the service acting and within what scope? |
| Call authorization | Does this action lie within the delegated scope? |
| Target recipient | Is the evidence or delegation information intended for this service? |

Do not treat calls from the internal network as sufficient. Service identity and call permissions must be established architecturally.

Nor should the same user token be forwarded automatically to every service. Audience, scope, and delegation mechanism must suit each call path.

If on-behalf-of user context must be preserved, transmit it via trusted mechanisms. An arbitrary header carrying `userId` is insufficient to prove delegation authority.

For background jobs, decide under whose permissions the work runs, and how permissions are checked at job creation versus execution. Permissions may have changed while waiting.

For example, a user is permitted to request a report export at 10:00 but has permissions revoked before the job executes. The architecture needs clear rules for continuing, re-evaluating, or canceling, rather than leaving behavior to random cache effects.

Service accounts also need least privilege and owners. Do not use a single omnipotent credential for every job simply because the jobs belong to the same application.

## 10. Sessions, tokens, caches, and permission revocation timing

The application plane often retains copies of identity or permission state:

- Application sessions.
- Claims in tokens.
- Loaded memberships.
- Access decision caches.
- Permissions attached to a job.
- Context of long-lived connections.

When a user leaves or has privileges reduced, changes at the source do not automatically invalidate all those copies immediately.

Milestones must be defined:

| Milestone | Question to answer |
|---|---|
| Stop issuing new evidence | Can the account still create sessions or receive new tokens? |
| Terminate current sessions | Does the application receive and apply termination signals? |
| Permission data updated | When are stale caches or memberships handled? |
| In-flight requests | How far are already-started operations allowed to proceed? |
| Queued jobs | Are permissions re-evaluated prior to execution? |

Token lifetimes or cache TTLs are part of the design, not independent proof that all permissions are revoked within the same timeframe.

For high-impact operations, checking fresher state at an appropriate point may be needed. Business state changes between check and data write must also be considered.

Putting permission checks and business updates inside an appropriate processing scope can prevent certain discrepancies, yet does not create global atomicity across all identity stores and applications. The architecture must still state latency, effective milestones, and remaining gaps.

## 11. Handling dependency failures while upholding policy

Identity provider failures, attribute store failures, and decision service failures have different impacts.

An application able to verify the right token type using local trusted data can continue certain operations per design when a dependency is unreachable. That does not mean every token type or every operation needs no online dependency.

Conversely, if a flow requires online status checks and the verification component is down, the application should not automatically switch to accepting a different evidence type just to avoid errors.

Rules to clarify include:

- Timeouts and retry limits.
- When cached data remains acceptable.
- Which operations require fresh information.
- How unknown keys or trust configurations are handled.
- Scope of designed degraded behavior.
- How evaluation errors and deny decisions are recorded.

Not recognizing an issuer or failing to verify evidence is not a reason to skip verification. Likewise, missing required attributes should not be interpreted as "no restrictions."

Technical errors can be separated from policy denials in internal observability so operations know whether to inspect infrastructure or rules. External responses must still avoid disclosing unnecessary details about accounts or resources.

## 12. Observing decisions and enforcement outcomes

The application plane needs to help reconcile both the decision and what actually happened.

An illustrative record:

~~~json
{
  "event_type": "application_access_decision",
  "subject_reference": "subject-example-7",
  "workload_reference": "contracts-api",
  "tenant_reference": "tenant-example-3",
  "action": "contract.approve",
  "resource_reference": "contract-example-25",
  "decision": "deny",
  "reason_code": "separation_of_duties",
  "policy_version": "contracts-policy-v4",
  "correlation_reference": "request-example-81"
}
~~~

Values are dummy data. These references must not be credentials or capable of granting access.

A decision record does not necessarily prove the operation succeeded or failed on business data. If permitted yet the write transaction fails, execution outcomes must be distinguished from authorization outcomes.

Operational signals can include decision counts by outcome, evaluation errors, latency, policy freshness, and lag to apply permission changes. Do not use a single "permit rate" chart as the sole security metric.

Logs should not contain passwords, tokens, MFA codes, or full identity profiles. Use just enough data for correlation, with appropriate read access and lifecycle.

Reason codes also need control. They may be useful in internal logs yet inappropriate to return verbatim to a client who should not learn whether a resource exists.

## 13. Dividing responsibilities between IAM and application teams

| Topic | Responsibility to establish |
|---|---|
| Identity source and token or session contracts | IAM team together with application integration team |
| Business permissions on resources | Business and application owning teams |
| Mapping attributes, scopes, and roles | Parties align on semantics and scope |
| Enforcement points | Teams owning the corresponding API, service, or data tier |
| Account lifecycle and revocation signals | Authoritative source, IAM team, and consuming applications |
| Observability and investigation | Operations, security, and application teams per permissions |
| Policy changes | Policy owner with deployment and verification process |

A good contract clearly states what happens when roles are added, attributes renamed, issuers changed, tenants switched, or permissions revoked.

Applications also need to know which policy or configuration version they are running. When updating, there must be a way to verify instances and regions serving traffic have applied it properly.

Do not resolve every change by granting broader permissions to the application. Administrative permissions to edit policies, manage clients, or export data must be protected separately from normal usage flows.

Support and operational paths belong to the same architectural problem. An internal endpoint bypassing resource checks can become an alternate access path even when the main API was carefully designed.

## 14. Example at An Binh

An Binh initially only checked whether users had a valid token and the "approver" role. The approval API accepted `tenantId` and `contractId` from the request and performed the update.

This design lacked crucial answers: which tenant does the contract belong to, does the subject hold permission in that tenant, who created the contract, and does the current status allow approval?

The application team re-established the processing path:

1. Verify evidence per the API's contract.
2. Determine subject and tenant context from trusted sources.
3. Fetch metadata needed for contract checks.
4. Evaluate the approval action against permission scope and business state.
5. Apply the decision along with mandatory constraints.
6. Execute the update under appropriate state conditions.
7. Record decision and execution outcome separately.

The gateway continues general checks. The UI continues hiding or showing buttons to assist UX. The API retains responsibility for checking objects and actions.

When an approver's privileges are reduced, the team does not only update the role at the source. They also define how sessions, tokens, caches, and pending approval jobs reflect the change.

For report export jobs, the workload has its own identity and can read only the required data scope. It does not use a shared admin credential to bypass user policies.

## 15. Scenarios to verify in the application plane

| Scenario | What to ensure |
|---|---|
| Client modifies `userId` or role in request | Does not alter trusted identity and permissions |
| Token not intended for the API | Is not accepted as valid evidence |
| User has right role but wrong tenant | Cannot access out-of-scope resources |
| User guesses a resource ID | Still passes through object-level checks |
| UI hides button but client calls API directly | Backend continues enforcing permissions |
| Request takes an alternate path bypassing gateway | Does not skip established control boundaries |
| Policy requires field masking | Actual returned data has limits applied |
| Cache holds decision for another person | Does not misuse subject or tenant context |
| Permissions revoked while job is queued | Handled per defined lifecycle rules |
| Service A calls B on behalf of user | Appropriate evidence exists for workload and delegation context |
| PDP or attribute source fails | Does not auto-expand permissions |
| Business state changes after check | Write operation still upholds required conditions |
| Decision permits but transaction fails | Distinguishes authorization from business outcome |
| Inspecting logs and telemetry | Contains no credentials or excessive identity data |

The application plane gives IAM architecture effect over real resources. Its value lies in binding trusted identity to actions, objects, and business state, then enforcing those boundaries on every access path that needs protection.
