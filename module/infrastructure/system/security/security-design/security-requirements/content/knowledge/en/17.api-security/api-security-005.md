# Function-level authorization

## 1. Permission to call an API function

Function-level authorization is the process of deciding whether a principal is allowed to perform a specific API function. A function here is a meaningful business or technical action, such as publishing a course, issuing a refund, inviting an administrator, viewing audit logs, or launching a data export job.

An authenticated request only tells the system which user or service is calling. It does not prove the principal is allowed to call the requested function. If an API only checks for a valid token and then lets any account invoke administrative functions, the system still has an authorization flaw.

In security requirements design, the goal does not stop at labeling a group of endpoints "admin." You need to specify each operation, required permissions, effective scope, authoritative source of permission data, enforcement points, and evidence proving all call paths obey the same policy.

After this lesson, learners can:

- Distinguish authentication, function-level authorization, object-level authorization, and property-level authorization.
- Build an API operation catalog and map it to business permissions.
- Specify deny-by-default policies, tenant scopes, and permissions for both users and service accounts.
- Identify enforcement points across controllers, services, gateways, and asynchronous flows.
- Write acceptance criteria for allowed, denied, and permission-changed scenarios.

## 2. Distinguish control layers

### 2.1. Authentication answers a different question

Authentication answers: "By what mechanism was identity proved?". Function-level authorization answers: "Is this identity allowed to perform this operation within the current scope?".

A valid token might belong to a learner, an instructor, an auditor, or a sync service. Those identities must not implicitly share the same set of functions. Having a valid signature and unexpired token is insufficient to allow exporting an entire tenant's data or changing user roles.

### 2.2. Function, object, and property layers complement each other

| Control layer | Question | Example on a learning platform |
| --- | --- | --- |
| Authentication | Who is calling and is the identity evidence valid? | Request carries a valid token for an instructor |
| Function-level authorization | Is the principal allowed to perform this action? | Does the instructor hold `course.publish` permission in the selected tenant? |
| Object-level authorization | Is the principal allowed to perform the action on this object? | Is the instructor allowed to publish the specific course they manage? |
| Property-level authorization | Which fields may the principal read or modify? | May the instructor change review status or only edit content? |

These layers do not replace each other. Having permission to call the publish function does not mean being allowed to publish every course. Conversely, owning a draft does not create final approval permission if that function belongs exclusively to another role.

Function-level authorization flaws often allow a lower-privileged user to invoke operations intended for a higher role or a different role. However, do not restrict the model to just two labels, "user" and "admin"; service accounts, partners, and support staff also have distinct function sets.

### 2.3. Function permission is not a business state rule

An administrator authorized to call `course.publish` may still be denied if the course does not yet meet publication criteria. Conversely, a course with complete content does not permit a learner to invoke the publish function.

This can be modeled as:

```text
Allow execution
    = valid identity
    AND valid function permission in verified scope
    AND valid object-level permission
    AND business conditions and additional constraints satisfied
```

Separating these layers places controls in the right spots and avoids relying on an accidental business validation error as a security barrier. For example, "the course is not ready so the publish command failed" does not prove the calling account had its permissions checked.

## 3. Threat: calling paths the UI does not show

Suppose the learner UI has no publish button. Yet the API exposes:

```http
POST /api/courses/course-27/publish
Authorization: Bearer <token>
```

If the backend only checks whether the user is logged in, a learner can call that operation directly. Hiding a button only controls UI experience, not a security boundary.

Similar situations include:

- Delete functionality protected only in the admin UI while the API accepts any token.
- `GET` permission-checked while `POST`, `PATCH`, or `DELETE` on the same resource is missed.
- New path has controls while an old version path or alias still invokes the same service without checks.
- A batch operation skips conditions enforced by the single-item operation.
- GraphQL resolvers or RPC methods invoke privileged services without applying the corresponding policy.
- "Internal" endpoints rely solely on network location or path naming to allow administrative actions.

Risk does not require a guessable URL name. Callers can learn operations from documentation, client code, legitimate traffic, or operational info. Path secrecy cannot replace authorization decisions.

### 3.1. Assets and consequences

A privileged function can affect integrity, confidentiality, or system availability:

| Function | Affected asset | Consequence of missing authorization |
| --- | --- | --- |
| Publish course | Official content and platform credibility | Unapproved content becomes public |
| Export learner list | Personal data | Unauthorized users obtain bulk data |
| Grant admin role | Permission model | Privilege escalation and persistent access |
| Trigger full sync | Resources and operational data | Cost spikes, heavy load, or bulk changes |
| Read audit log | Sensitive operational information | Exposure of system behavior and control structure |

The threat model needs to state which principals can send requests, which functions exceed their duties, and which side effects must be prevented before occurring.

## 4. Catalog functions instead of merely listing URLs

### 4.1. One function can have multiple call paths

`course.publish` is a business permission. `POST /api/courses/{id}/publish` is one call path that can map to that permission. Another API version, administrative task, or RPC method might execute the same action.

The catalog should link:

```text
Business operation
    → required permission
    → effective scope
    → call paths
    → policy enforcement point
    → owner and acceptance evidence
```

Do not infer permissions solely because a path carries an `/admin` prefix. Administrative operations can live outside that prefix, and not every operation inside an admin area needs the same permissions.

### 4.2. Illustrative mapping

| Operation | Permission | Illustrative call path | Additional conditions |
| --- | --- | --- | --- |
| Read authorized content | `course.read` | `GET /api/courses/{id}` | Visibility policy and course access rights |
| Edit draft | `course.edit` | `PATCH /api/courses/{id}` | Tenant scope, assignment relationship, allowed fields |
| Publish | `course.publish` | `POST /api/courses/{id}/publish` | Object permission and valid state |
| Export learner list | `learner.export` | `POST /api/learner-exports` | Data scope and output file access policy |
| Invite tenant admin | `tenant.admin.invite` | `POST /api/admin-invitations` | Valid tenant, grantable role types |
| Read audit log | `audit.read` | `GET /api/audit-events` | Tenant scope, filters, readable properties |

Paths in the table are design examples. The actual system must inventory real routes, including HTTP methods, versions, aliases, and other invocation channels.

### 4.3. Deny by default for unmapped operations

A strong requirement is that every published operation has an explicit decision: public per defined policy, or requiring specific permissions. A newly added unmapped operation must not automatically inherit "logged-in means allowed."

If the system has public endpoints, public access must also be an explicitly specified choice. Do not use "no rule found" to infer public access.

Deny-by-default must be verified in actual configuration. Simply writing "deny by default" in documentation does not prove new routes, new resolvers, or new service methods are blocked when policy is missing.

## 5. Designing permission policies and scopes

### 5.1. RBAC organizes permissions, not the entire decision

Role-based access control can map roles to permissions. For example, instructor holds `course.edit`; publisher holds `course.publish`; auditor holds `audit.read`.

Effective permissions may also depend on tenant, relationship to the object, identity type, delegation expiry, and additional authentication conditions. Those attributes must have trusted sources and be evaluated per defined policy.

You do not need to pick exclusively RBAC or ABAC for every system. What matters is that the final decision answers who, does what, in what scope, and under which conditions.

### 5.2. Illustrative permission matrix

Suppose the platform selects these roles within a tenant:

| Role | Read permitted courses | Edit assigned courses | Publish | Export learners | Read audit |
| --- | --- | --- | --- | --- | --- |
| Learner | Yes, per access policy | No | No | No | No |
| Instructor | Yes | Yes, if assigned | No | No | No |
| Publisher | Yes | Per separately granted rights | Yes, within assigned scope | No | No |
| Tenant admin | Yes, per tenant policy | Yes, per tenant policy | Yes | Yes | Per granted permission |
| Auditor | Per assigned duty | No | No | No | Yes |
| Content sync service | Per integration contract | Only delegated operations | Not by default | No | No |

This is an example policy, not a mandatory role hierarchy. The name "admin" should not automatically create platform-wide privileges. A role may be granted in tenant A without having effect in tenant B.

### 5.3. Tenant is part of the decision

Tenant values from URL, headers, or body are inputs requiring verification. They can help select the request context, but do not by themselves prove the principal is a member or holds permissions in that tenant.

A decision can be modeled as:

```text
allow(subject, operation, tenant)
    when subject identity is valid
    and tenant is verified per policy
    and subject is granted permission for operation in tenant
    and additional conditions are satisfied
```

Object-level checks must still ensure the object genuinely belongs to the tenant under evaluation. Do not use caller-sent tenant as the sole proof of course ownership.

### 5.4. Token scopes and business permissions

Scopes can limit which functions a token may be used to request. However, the system must define the relationship between scopes, the principal's permissions, and current policy.

A design often needs both appropriate business permissions and appropriate token limits. For instance, someone with data export permissions using a read-only token must not automatically export learners. Conversely, a token carrying an export scope is insufficient if the principal or tenant scope lacks the corresponding permission under the chosen model.

There is no single scope-mapping rule applicable verbatim to every system. The contract must specify the authorization granter, token issuer, token audience, and enforcing service.

### 5.5. Services calling on behalf of users

When one service calls another, distinguish the service identity from the user it represents. Service permissions must not accidentally convert every user-initiated request into full service privileges.

For example, just because a reporting service has permission to read data to build reports does not mean every user calling the reporting service may generate every report type. The receiving point must verify the initiator's permissions, job scope, and how delegation context is forwarded per the chosen mechanism.

Headers like `X-Role`, `X-User`, or `X-Tenant` are not trustworthy simply for having familiar names. If a gateway creates them, the architecture must authenticate the source, prevent client spoofing, and ensure the backend cannot be reached via paths bypassing that boundary.

## 6. Place enforcement before side effects

### 6.1. Processing flow must make authorization explicit

```mermaid
flowchart TD
    A[API Request] --> B[Authenticate identity]
    B --> C[Determine operation and verified scope]
    C --> D{Allowed to call function?}
    D -->|No| E[Deny and record per policy]
    D -->|Yes| F[Check object and property permissions]
    F --> G[Check business conditions]
    G --> H[Execute mutation or create job]
    H --> I[Respond and audit appropriately]
```

This flow is a responsibility model, not a requirement that every implementation have the exact same number of layers or technical ordering for every read. Some minimal metadata may need lookup to determine scope. That lookup must not leak data to the caller or trigger privileged side effects prior to the allow decision.

### 6.2. Controllers and services

The controller or routing framework knows which operation a request maps to. The service typically owns the business action and can be invoked from multiple channels. Choose an enforcement point capable of covering every legitimate call path to the action.

A design may include coarse checks at the API layer and authoritative checks at the service layer. However, layers must share the same permission contract to prevent each layer from inventing different policies. More layers are not automatically better if they create gaps or policy drift.

The Java-style pseudocode below illustrates responsibilities, not a specific framework's API:

```java
PublishResult publishCourse(PublishCommand command) {
    VerifiedPrincipal principal = authentication.currentPrincipal();
    AuthorizedTenant tenant = tenantContext.currentAuthorizedTenant();

    authorization.requireAllowed(
        principal,
        Operation.COURSE_PUBLISH,
        tenant
    );

    Course course = repository.loadInTenant(command.courseId(), tenant.id());
    courseAccess.requireMayPublish(principal, course);
    publicationRules.requireReady(course);

    return publicationService.publish(course, principal);
}
```

`currentAuthorizedTenant()` in the example represents a context verified per policy, not a wrapper around an arbitrary header. `loadInTenant` restricts the object by scope; `requireMayPublish` checks object permissions; `requireReady` checks business conditions. These names clarify required obligations, not proof that internal implementations are correct.

### 6.3. Gateways do not automatically cover all business actions

A gateway can authenticate, restrict routes, and enforce part of the policy. Yet if the backend has multiple entry points, can be called directly, or has internal actions that cannot be modeled from paths alone, appropriate backend enforcement points are required.

If the architecture chooses the gateway as the security boundary for a specific decision, requirements must include conditions ensuring all call paths traverse that boundary, identity provenance is protected, and the backend distrusts spoofed data. "Internal" must be proven by mechanism, not environment names.

### 6.4. Deny before creating jobs

For asynchronous operations, the job-acceptance response is not an authorization-free zone. Unauthorized users must not create data export jobs and rely on a downstream worker to reject late, if job creation already consumes resources or generates sensitive info.

Requirements need to state which side effects are forbidden before allowance: writing business data, emitting action events, enqueuing work, or creating accessible files. Denial audit events are separate operational activities designed intentionally.

## 7. Covering special call paths

### 7.1. HTTP methods, versions, and aliases

Permissions must bind to the operation the router actually executes. Two requests with the same path but different methods can carry different privilege levels. An older version or alias can also trigger the same side effects as the current version.

If the system supports method overrides or path rewrites at a proxy, gateway, or framework, components must agree on the final operation. Do not check permissions under one interpretation of the request and execute under another.

The acceptance catalog needs to cover all actually supported paths. Unsupported methods or paths must be handled per routing contract and must not fall through into an unexpected privileged handler.

### 7.2. Batch and aggregate operations

A `publishMany` function is not merely repeating data writes multiple times. It requires permission to call the batch function if policy distinguishes it, plus appropriate permission on each individual object inside.

The contract must state behavior when one element is unauthorized:

- Reject the entire batch without altering any object.
- Or allow partial processing per published policy, with results disclosing no out-of-scope info.

Do not let behavior vary arbitrarily with iteration order. If the API promises atomicity, evidence must show a denied element leaves no prior changes behind.

Similarly, a data export function must verify query scope. Having permission to call `learner.export` does not mean an empty filter implies the entire platform if the permission only applies within one tenant.

### 7.3. GraphQL, RPC, and non-REST interfaces

In GraphQL, the same transport endpoint can serve multiple queries, mutations, and data fields. Checking permissions once on the shared URL is insufficient when operations carry different privilege levels.

In RPC, each method may require its own permission. For messages or events, sender identity, event source, and permission to execute the action also need clear contracts.

The goal is mapping every supported operation to business policy, rather than applying checks solely to visible REST routes.

### 7.4. Asynchronous and scheduled tasks

Permissions can change between request creation and task execution. Specifications must decide based on risk and delegation model rather than letting workers choose ad hoc.

For user-initiated sensitive data exports, an illustrative policy is:

1. Check permissions when receiving the job creation request.
2. Bind the job to initiator principal, tenant, operation type, and approved scope.
3. Re-verify required permissions before executing the work or publishing results per defined policy.
4. Check permissions separately when viewing status and downloading result files.

If the system uses a durable time-bounded delegation instead of current user permissions, define who may issue the delegation, its scope, lifetime, and revocation method. A permission snapshot lacking expiry or clear provenance can retain privileges after the user loses their role.

Scheduled service tasks also need dedicated identities and permissions. Do not use an all-powerful account just because the job runs without an interactive user.

### 7.5. Support and operational endpoints

Functions that alter configuration, replay jobs, impersonate users, or read diagnostic info can carry huge impact. They must enter the function catalog and have appropriate authorization mechanisms.

An endpoint omitted from public documentation can still exist in the deployed system. Removing it from documentation is not access control. OpenAPI or similar documentation expresses contracts, yet describing permissions in docs does not enforce them at runtime.

## 8. Permissions changing over time

### 8.1. Specify revocation latency

When an administrator revokes `learner.export`, the system must define how soon new requests are no longer allowed. If permissions reside in tokens or caches, effective latency may depend on lifetimes and refresh mechanisms.

A measurable requirement could be:

> For administrative functions within the listed scope, permission revocation changes must take effect for new requests within the maximum duration specified by operational policy. The design must state how unexpired tokens, decision caches, and already-created jobs are handled.

Implementation documents must replace the duration with a selected, evidenced value. Do not insert an arbitrary number into every system and treat it as a default property of tokens.

### 8.2. Authorization decision caching

If results are cached, keys and validity conditions must include factors affecting the decision, such as identity, operation, tenant scope, and permission or policy version per design.

A cache keyed solely on `userId` can reuse results across a different operation or tenant. An allow cache lacking appropriate expiration or invalidation can retain revoked permissions.

Not every system needs to cache decisions. If used, specifications must state reuse conditions, invalidation mechanisms, and behavior when permission data can no longer be verified.

### 8.3. Policy service unavailability

For privileged functions, do not default to allow just because the authorization service fails or times out. Failure behavior must be defined: deny execution, return an appropriate temporary error, or use a valid decision under an approved mechanism.

Distinguish "policy decided deny" from "system unable to reach a decision." Both may prevent function execution, yet carry different implications for operational observability, error responses, and alerts.

### 8.4. Gap between check and execution

In some high-risk operations, conditions may change after checking but before writing data. Design needs to determine required consistency, when decisions take effect, and coordination with transactions or concurrency controls.

Not every request needs to lock permissions for its entire duration. However, if committing to instant revocation or irreversible actions, the architecture must prove that guarantee rather than just calling a check function at the start of the request.

## 9. Turning risks into security requirements

### 9.1. Write exact principal, action, and scope

Weak requirement:

> Admin APIs must be secure and only usable by admins.

This requirement fails to state which functions are administrative, admin of which tenant, what integrated services can do, and how missing permission info behaves.

Clearer requirement:

> The course publication operation requires valid `course.publish` permission within the verified tenant. All call paths for the operation, including current APIs, supported aliases, and administrative tasks, must enforce the policy before making mutations or creating publication jobs. Following the function decision, the system further checks course-level permissions and publication criteria.

This sentence links directly to the route catalog, permission model, and acceptance criteria.

### 9.2. Illustrative requirement set

The codes below are specification examples, not ready-made standard codes for every product.

| ID | Requirement | Expected evidence |
| --- | --- | --- |
| FLA-01 | Every published operation maps to a specific permission or is intentionally marked public | Operation catalog and corresponding configuration checks |
| FLA-02 | Operations lacking policy must not default to allow just because the caller is logged in | Test cases for new paths or missing permission configs |
| FLA-03 | Decisions must rely on identity and permission data from verified sources | Identity source diagram, trust config, and input spoofing cases |
| FLA-04 | Permissions must be evaluated within defined tenant or business scope | Per-tenant permission matrix and cross-scope cases |
| FLA-05 | Function checks must occur before privileged side effects | Inspect data, queues, events, and output files on denial |
| FLA-06 | All paths invoking the same operation enforce the same policy, including batch, versions, and supported channels | Call-path catalog and per-path evidence |
| FLA-07 | Function permission must not replace object-level or property-level checks | Cases with function permission lacking resource or field rights |
| FLA-08 | Permission revocation and caches must have published effective limits for in-scope functions | Tests before, during, and after the chosen effective window |
| FLA-09 | Permission-source failures must not cause privileged functions to default to allow | Failure and timeout cases for the policy mechanism |
| FLA-10 | Sensitive decisions and operations must have proper audits without logging authentication secrets | Event schemas and traceability evidence |
| FLA-11 | Asynchronous jobs must have delegation context, re-check policy, and result-read permissions | Tests for creation, execution, revocation, and result download |

For "every operation" to be verifiable, the catalog needs finite scope, owners, and a way to detect new operations. Coverage metrics are meaningful only when the denominator of deployed operations is known.

### 9.3. Traceability from asset to evidence

```text
Asset: published state of courses
    ↓
Threat: learner account calls the publish function
    ↓
Requirements: FLA-03, FLA-04, FLA-05, and course.publish permission
    ↓
Design: enforce policy at the action execution point
    ↓
Evidence: direct request is denied; state unchanged,
no publish job created; audit event recorded per policy
```

A good requirement states both allowed and forbidden behaviors. Proving only that a publisher succeeds does not prove learners or unrelated services are blocked.

## 10. API responses and audits

### 10.1. Distinguish identity errors from permission errors

Typically, APIs return an authentication-required response when identity evidence is missing or invalid, and a forbidden response when identity is established but lacks permission. Choosing specific codes must follow the system's authentication mechanisms and HTTP contract.

For certain functions, systems choose a not-found response to limit disclosing resource existence. If chosen, enforce it consistently while still checking actual permissions server-side. Changing response codes does not replace access control.

Client messages should not expose full permission configs, tokens, or unnecessary internal details. Stable error codes and correlation IDs may be provided to assist investigation.

### 10.2. Audits must sufficiently explain decisions

For sensitive operations, events may include:

```text
actorId
actorType
operation
verifiedScope
resourceReference, if applicable
outcome: ALLOWED / DENIED / DECISION_ERROR
policyVersion or appropriate policy trace
correlationId
jobId, if applicable
timestamp
```

This is a conceptual schema. Data storage must follow the system's access policies, retention periods, and data limits. Do not log raw access tokens, session secrets, or confidential data.

Also distinguish an allow decision from a business outcome. An allowed request may still fail due to a state conflict. An audit logging only `ALLOWED` does not prove the course was successfully published.

### 10.3. Monitoring denials

Repeated calls to unauthorized functions can signal probing or faulty integration. However, not every denial is an attack. Alerts need context, log volume limits, and proper investigation mechanisms.

Viewing audits is itself a function requiring authorization. Operational dashboards must not become an out-of-scope data read path simply because they serve security.

## 11. Acceptance criteria

This section describes evidence to require during implementation, not claims of tests already executed on a specific system.

### 11.1. Test API paths directly

For `course.publish`, acceptance cases must invoke actual API paths or channels reachable by users. Do not merely check whether the UI button is hidden.

A procedure may include:

1. Prepare identities and permissions per the defined matrix.
2. Prepare a course in a business-ready state so state errors do not mask permission errors.
3. Send the same operation using each identity within appropriate scopes.
4. Verify responses and actual side effects.
5. Verify audits and alternate call paths for the same operation.
6. Repeat for permission changes, policy mechanism errors, and jobs if applicable.

Under-privileged accounts should be tested on objects where all other conditions are controlled. If the object does not exist or is invalid, failure does not prove the function policy works.

### 11.2. Illustrative case matrix

| Case | Condition | Expected outcome |
| --- | --- | --- |
| No valid identity | Call protected operation | Function not executed; response per auth mechanism |
| Valid identity, missing permission | Learner calls publish | Denied before mutations and before job creation |
| Permission in tenant A | Call operation in tenant B | A's permission cannot grant access in B |
| Function permission, missing object permission | Publisher not assigned to that course | Blocked at object-level check layer |
| Valid permission and object | Course meets publication criteria | Processed per business contract |
| Forged permission data | Body or header self-declares higher role | Does not alter identity or effective permissions |
| Switch supported call path | Use version, alias, or batch for same operation | Corresponding policy still enforced |
| Service account outside duty | Sync service calls export learners | Does not inherit privileges absent from contract |
| Permission revocation | Unexpired tokens or caches still exist | Complies with specified revocation time and mechanism |
| Policy mechanism failure | Timeout or permission lookup error | Does not execute function under default-allow |
| Job created, permission changed | Revoked before execution or result download | Complies with chosen delegation and re-check policy |
| Unmapped operation | Handler added without rule | Does not become unintentionally public |

### 11.3. Checking for zero side effects

A denial response is insufficient if the action already occurred beforehand. Verify side effects within the requirement's scope, such as:

- Course state and business records unchanged.
- No unauthorized publish or export jobs in the queue.
- No action events emitted causing another consumer to perform work.
- No output files created that can be downloaded via another path.
- No sensitive content leaked via responses or detailed errors.

Not every event recorded upon denial is a violation; denial audits are intentional behavior. Specifications need to distinguish operational events from events requesting execution of a business action.

### 11.4. Insufficient evidence

- An authorized caller succeeding does not prove unauthorized callers are blocked.
- A valid token does not prove valid business permissions.
- An `/admin`-prefixed endpoint does not prove authorization checks exist.
- Unit tests of a policy function do not prove every call path passes through that function.
- A denied HTTP response does not prove zero side effects.
- An API scanner does not replace the business matrix of roles, scopes, and actions.

Evidence should record application version, policy, test identities, permissions and scopes, call path, outcome, and limitations. That way, when changing the permission model or adding APIs, the development team knows what needs re-verification.

## 12. Common design mistakes

### 12.1. "Logged in means allowed to call"

This confuses authentication with authorization. Functions with different impacts require different policies even when sharing one token mechanism.

### 12.2. Checking only on the frontend

Hiding buttons and limiting menus helps users navigate, yet requests can be crafted with other clients. Authoritative decisions must be enforced server-side or at an architecturally equivalent guaranteed boundary.

### 12.3. Giving roles overly broad hierarchies

A condition like "role level X or above" can accidentally grant export rights or privileges to roles without those duties. Permissions should reflect specific operations; role inheritance must be intentional.

### 12.4. Trusting internal headers without verifying provenance

If the backend trusts any `X-Role` value received, callers can self-declare roles. Real trust boundaries are required: authenticating identity, protecting channels, handling client-sent data, and controlling entry paths per the chosen architecture.

### 12.5. Checking permissions after mutating data

A correct check that happens too late can still leave side effects behind. Contracts must specify check timing and mechanisms ensuring mutations do not occur before the proper decision.

### 12.6. Using an all-powerful service account

A service receiving requests from multiple users can become a confused deputy executing actions exceeding their privileges. Separate the service's operational permissions, the initiator's permissions, and the delegation scope per task.

### 12.7. Protecting only the newest endpoint

Aliases, old versions, batch endpoints, resolvers, and support tools can trigger the same action. Manage catalogs and enforcement points by operation, and retire unsupported paths via change control.

## 13. Sample specification for the publish function

```text
ID: SEC-API-COURSE-PUBLISH

Asset:
Published state and official content of courses.

Allowed principals:
Authenticated identity granted course.publish permission within a tenant
verified under the platform's permission model.

Scope:
All supported call paths for the publish operation: API, aliases,
batch, and administrative tools sharing the same business action.

Conditions:
Valid function permission; course must be in permitted scope;
object permissions, field permissions, and business rules must hold.

Enforcement timing:
Before mutating state, emitting publish requests, or creating jobs.
Minimal lookup to determine scope must not leak data to callers
or trigger privileged side effects.

Permission provenance:
Identity and permissions come from verified mechanisms; distrust roles
or tenants solely because they appear in client bodies or headers.

Denial or decision-error behavior:
Do not publish, do not create unauthorized publish jobs.
Respond per API contract and audit per policy.
Do not default to allow when policy sources are unavailable.

Revocation and async:
Specify revocation latency bound for new requests; define handling
of caches, unexpired tokens, and already-created jobs.

Acceptance evidence:
Allow and deny cases across roles, tenants, and object permissions;
verify all call paths; confirm responses, state, queues, and audits.

Owners:
Permission team defines policy; API and service teams enforce;
operations team monitors decision errors, revocations, and sensitive events.
```

Function-level authorization establishes the boundary between a principal's ability to send a request and their permission to execute the requested action. Security requirements provide value when that boundary is bound to specific operations, verified scopes, enforcement prior to side effects, and evidence covering all actually existing call paths.
