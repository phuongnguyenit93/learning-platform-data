# Deny by default: denying access by default in IAM

## 1. Allowing access only when there is an explicit authorization basis

**Deny by default** is the principle of denying an access request by default if the system has not established a valid allow decision for that request.

This principle places the burden of proof on the authorization side: there must be a basis to allow a subject to perform an action on a resource within the corresponding scope. Failing to find a deny rule is not sufficient to grant access.

For example, Lan has signed in to An Binh's contract management application. Lan is granted read permission for contracts in project 27, but has not been granted permission to export data. If the data export API does not find a matching policy, the result must be deny; not "the user is signed in, so let it run".

The foundational rule can be described as:

```text
If there is a valid allow decision
    AND mandatory constraints are satisfied
    AND the full restrictions of the decision can be enforced:
        allow within the defined scope
Otherwise:
        deny
```

"Valid allow" includes properly evaluating the subject, action, resource, scope, conditions, and validity. A permission existing in another tenant or an expired grant is not a basis to allow the current request.

## 2. Distinguishing from related principles

| Concept | Core question | Relationship to deny by default |
| --- | --- | --- |
| Authentication | Who is the subject? | A valid identity is not enough to grant authorization |
| Authorization | Is the subject allowed to do this? | The decision must produce an explicit allow result |
| Least privilege | How broad should granted permissions be? | Limits permissions that are explicitly granted |
| Explicit deny | Is there a specific prohibition rule? | A type of rule, distinct from denying by default when no allow exists |
| Fail closed | What happens when a mandatory condition cannot be verified? | An error must not automatically become access permission |
| Public access control | Which access does not require a personal identity? | Still an explicit policy choice for a resource and action |

Deny by default does not mean blocking everyone permanently. The system still needs to allow legitimate tasks. The difference is that access is opened by an intentional policy, rather than existing implicitly until someone adds a deny rule.

A policy that blocks every request may be safe in the sense that nobody can read data, but it fails to meet operational objectives. Therefore, testing must demonstrate both that legitimate access succeeds and that unauthorized access is denied.

## 3. Why does allow by default easily create vulnerabilities?

Consider a denylist-based implementation:

```text
if action == "contract:delete" and user is not administrator:
    deny()

allow()
```

This snippet only blocks one known case. When actions such as `contract:export`, `contract:share`, or `contract:grant-access` are added, those actions can fall through to the allow branch even though they have never been evaluated.

A more appropriate organization is:

```text
decision = evaluateKnownPolicy(subject, action, resource, context)

if decision is an applicable and valid ALLOW:
    enforceDecisionAndExecute()
else:
    deny()
```

The difference becomes clear when the system changes:

- Adding a new endpoint without attaching a policy yet.
- Adding a resource type that the authorization engine does not recognize yet.
- Adding a role without defining permissions yet.
- Receiving an unsupported action value.
- Encountering missing membership or policy data.

With deny by default, those gaps do not automatically open access. They must be addressed before the new feature can serve protected access.

## 4. Fully defining an access request requiring authorization

To decide whether to allow access, the system must accurately understand the request:

```text
AccessRequest
  subject
  action
  resource
  tenantOrOrganization
  environment
  relevantContext
```

For example:

```text
subject = user-lan
action = contract:read
resource = contract-417
tenant = tenant-an-binh
environment = production
```

If Lan has `contract:read` in the Minh Hai tenant, that permission does not satisfy the request above. If Lan only has read permission for a different project in An Binh, the result does not automatically become allow either.

The components used to make decisions must come from trusted sources:

- Identity is obtained from a verified authentication process.
- The tenant is established together with a valid access relationship.
- Resource ownership is retrieved from authoritative data.
- Roles and relationships come from the permission management source.
- Additional context is verified according to policy.

Clients should not be allowed to self-declare `isAdmin=true`, `resourceOwnerId`, or `policyPassed=true` and have those values used directly to make decisions.

If a mandatory field required to determine scope is missing, the system should not drop that condition from the check. For example, a missing tenant must not mean falling back to querying all tenants.

## 5. Policy non-match, explicit denial, and evaluation errors are different situations

Internally, the authorization engine should distinguish decision reasons for operations and investigation. A conceptual model might include:

| Situation | Meaning | Behavior toward the protected resource |
| --- | --- | --- |
| Applicable allow | Matching policy exists and conditions are met | Execute within the allowed scope |
| Explicit deny | An applicable prohibition rule exists | Deny according to the policy combining mechanism |
| No matching policy | No authorization basis has been found | Deny |
| Missing required attribute | Condition cannot be verified | Deny or prompt for additional input through a defined flow |
| Evaluation error | Cannot read data, malformed policy, or dependency failure | Do not automatically allow |
| Unmet pending condition | For example, step-up authentication required | Do not execute the action yet |

This is a taxonomy for design purposes, not a mandatory set of states for every IAM product.

Deny by default does not by itself define the entire precedence order across multiple policies. A system with explicit deny rules must define how they combine with allow rules, conditions, and organizational guardrails.

For example, if an organizational policy prohibits data export while a tenant is suspended, a role granting `contract:export` must not silently override that prohibition. The combining mechanism must accurately reflect this semantics.

It is also important to avoid inferring that an unsatisfied condition on one grant always equals a global prohibition. It may simply mean that grant does not confer permission; permissions from other sources must still be evaluated according to the defined model.

## 6. Establishing enforcement points covering all access paths

### 6.1. Server-side protection

Hiding an export button in the UI does not protect the export API. Clients can call the API directly.

The enforcement point must sit before where data is returned or business side effects are created. It must check the actual action, not merely the presence of a login session.

Read, write, file download, report export, bulk operation, and background job execution paths may all require corresponding checks.

### 6.2. New endpoints must have policies

A system can apply a mechanism that blocks all protected endpoints by default, then declares which endpoints are allowed and under what conditions.

Illustrative catalog example:

```text
GET  /contracts/{id}        -> action contract:read
POST /contracts/{id}/close -> action contract:close
POST /contract-exports     -> action contract:export
```

If `POST /contracts/{id}/share` is introduced without a mapping or policy yet, the request must not automatically bypass checks.

HTTP methods, API versions, and alternative paths must all be accounted for. Protecting a `GET` path does not automatically protect every `POST` path or internal API exposing the same data.

### 6.3. No bypass paths

If a gateway checks permissions but the backend can be called through an unprotected path, control coverage is incomplete.

Layers can share responsibility, but it must be clear which layer authenticates identity, which layer evaluates resource permissions, and which layer prevents direct calls from bypassing checks.

CORS, network location, or a header named "internal" does not replace an authorization decision for the caller.

## 7. Public resources must also be explicitly declared

Deny by default does not exclude public content. It requires that making something public be an intentional choice.

For example, a product landing page may allow unauthenticated users to perform a read action. This does not mean every resource in the same application becomes public.

Conceptual declaration:

```text
subjectClass = anonymous
action = public-page:read
resourceScope = published-public-pages
effect = ALLOW
```

Boundaries remain important:

- Only content explicitly marked as public.
- Only necessary actions, such as read.
- Do not return internal fields or tenant-private data.
- Do not allow updates or administration through the same exception.
- Do not use broad wildcards that accidentally expose new endpoints.

Health check endpoints must also be evaluated for what content they return and who is permitted to view them. An endpoint used for operations should not implicitly expose configuration, connections, or sensitive information.

## 8. Enforcing by resource and tenant

### 8.1. Do not check only the permission name

If Lan has `contract:read`, the system still needs to know which contracts that read permission applies to.

Pseudocode:

```text
function readContract(request, credential):
    actor = authenticateAndValidate(credential)
    context = establishVerifiedTenantContext(actor, request.tenantId)

    contract = repository.findByTenantAndId(
        context.tenantId,
        request.contractId
    )

    if contract is absent:
        return unavailableResourceResponse()

    decision = authorize(
        actor = actor,
        action = "contract:read",
        resource = contract,
        context = context
    )

    if decision.type != "ALLOW":
        recordDeniedAttempt(actor, context, decision)
        denyWithoutReturningContract()

    requireAllObligationsAreEnforceable(decision)
    return applyAuthorizedView(contract, decision)
```

An unpredictable resource ID does not substitute for a check. A syntactically valid request does not prove ownership either.

### 8.2. Resource creation must have a valid scope

For creation, the resource does not yet exist to check an owner. The system must establish the tenant or container in which the subject is allowed to create it, then assign ownership from the accepted context.

Do not allow the payload to arbitrarily select a target tenant or owner to create objects outside the caller's scope.

### 8.3. Bulk operations

For a list of resources, scope must be evaluated for every element.

If the API contract is all-or-nothing, all permission conditions must be verified before allowing partial unauthorized effects to occur.

If the API allows partial results, the response format must be explicitly designed, processing only authorized objects and disclosing no out-of-scope data. Do not assume that the first element being valid means the entire list is valid.

## 9. Fail closed when mandatory conditions cannot be verified

### 9.1. An error is not an allow decision

A dangerous error handler:

```text
try:
    return policyService.isAllowed(request)
catch:
    return true
```

When the policy service fails, the entire protection layer can be disabled.

An approach that preserves deny by default:

```text
try:
    decision = policyService.evaluate(request)
catch:
    recordAuthorizationDependencyFailure()
    return DENY

if decision is missing or malformed:
    return DENY

return decision only if it is valid for the current request
```

Do not treat a `null` permission list as "unlimited", a membership read error as "default member", or an unrecognized action as a "normal action".

### 9.2. Bounded use of caching

A cache can provide a decision or permission data that is still valid under a defined policy. That is not a reason to use any stale allow result whenever a dependency fails.

It is necessary to define:

- Which subject, action, resource, and scope compose the cache key.
- How long a result may be reused.
- What conditions invalidate a result.
- Whether revocation events or policy versions must be checked.
- Whether sensitive actions require fresher data.

If mandatory evidence has expired and cannot be refreshed, its validity should not be extended indefinitely just to keep requests running.

### 9.3. Availability and emergency mechanisms

To reduce disruption, a system can use redundancy, pre-deployment configuration validation, and authorization data sources with appropriate availability.

If emergency access is needed, there must be a dedicated policy covering who may use it, scope, duration, conditions, and auditing. A protected emergency mechanism is still an intentional authorization grant; it differs from bypassing all checks whenever an error occurs.

## 10. Applying to workloads and internal services

An authenticated service identity does not automatically have permission to call every internal API.

For example, the `report-reader` workload needs to read contracts within the reporting scope. If it calls an API to modify user roles, the default outcome must be deny unless there is a valid permission for that action.

Policies must recognize both environment and scope:

```text
subject = report-reader-prod
action = contract:read-for-report
resourceScope = granted reports
tenantScope = accepted tenant for the task
```

Do not use a test environment identity in production or a single all-powerful API key for every workload just because the services reside in the same cluster.

When a service acts on behalf of a user, a valid delegation mechanism is required. The service's technical permissions must not automatically turn into broader business permissions for a user's request.

For background jobs, if tenant context or required delegation information is missing, do not switch into "process everything" mode. The job must fail in an observable and controllably recoverable way.

## 11. Policies and permissions also have a lifecycle

### 11.1. Secure default initialization

A new account or role should not automatically have administrative privileges simply because no permission configuration exists yet.

If an application needs a baseline set of permissions for new members, that must be an explicitly defined grant with an appropriate scope. "Default baseline permissions by policy" differs from "configuration not found, so allow everything".

Bootstrapping the first administrator requires an authoritative initialization process with bounded purpose and scope. Do not solve this with a public endpoint that lets anyone claim administrative rights when the system does not yet have an admin.

### 11.2. Modification and revocation

When permissions are revoked, direct roles, inherited groups, resource-level permissions, and temporary grants must all be considered.

If another grant source remains valid, the subject may still retain permission under the combining model. Therefore, an allow result should be explainable in terms of where the permission came from, rather than merely reporting "no prohibition found".

Sessions, tokens, and caches can hold stale information. The actual time it takes for a revocation to take effect must be understood and verified at the relevant enforcement points.

### 11.3. Rolling out new features

A protected feature needs action mappings, policies, enforcement points, and authorization tests before being opened for use.

When a policy has a syntax error or references the wrong action, the system must detect it during validation and deployment. Do not fix errors by opening a broad application-wide exception.

## 12. Auditing and denial responses

Auditing helps distinguish unauthorized access from operational errors.

An illustrative record:

```json
{
  "subjectId": "user-lan",
  "tenantId": "tenant-an-binh",
  "action": "contract:export",
  "resourceId": "project-27",
  "decision": "DENY",
  "reasonCode": "NO_APPLICABLE_ALLOW",
  "policyVersion": "policy-24",
  "correlationId": "corr-92"
}
```

Reason codes can distinguish missing permission, missing attributes, scope mismatch, expired permission, or dependency failure. Do not log raw tokens, passwords, or secrets.

Messages returned to clients should align with the API contract and information disclosure policy. There is no need to expose full internal reasons, policy names, or the existence of resources the user is not permitted to know about.

More importantly, returning an error must occur before sensitive data or unauthorized side effects are produced. A denial response does not undo an export file already sent to an unauthorized destination.

## 13. Deny-by-default test matrix

| Scenario | Expected result |
| --- | --- |
| Valid identity with permission for the right action and resource | Executed within scope |
| Signed in but no matching grant | Denied |
| New endpoint without policy mapping | Must not automatically bypass checks |
| Unrecognized action | Does not fall through to an allow branch |
| Client self-declares role or resource tenant | Not used as a basis for authorization |
| User with permissions in tenant A calls tenant B resource | Blocked by scope |
| Permission list missing or fails to load | Must not be interpreted as unlimited permission |
| PDP returns invalid result or fails to respond | Does not automatically allow protected access |
| Cached decision has expired | Not reused outside policy |
| One element in a bulk operation lacks permission | Handled per defined contract without unauthorized side effects |
| Direct call to backend bypassing gateway | Still subject to required checks |
| Public resource called for read | Allowed per public declaration |
| Public exception used to modify or administer | Not expanded beyond the granted action |
| Valid workload calls API outside its duty | Denied |
| Missing tenant in a job that requires a tenant | Does not process system-wide data |

Side effects should also be verified: whether data was modified, files were created, notifications were sent, and audit logs were recorded accurately. Checking only the response status code is insufficient.

In a live system, a new policy can be evaluated on a small scope or observed in shadow mode before broad enforcement. Transitions must have clear criteria so that a check-bypassing mode does not unintentionally become a permanent configuration.

## 14. Applying to Lan's scenario

When Lan reads a contract belonging to an assigned project, the system can locate the appropriate read permission, confirm the tenant, and restrict the returned data.

When Lan calls the data export API without `contract:export`, the system denies the request because no allow basis exists. It does not need to wait for an administrator to write a dedicated prohibition rule for Lan.

If the authorization service fails at the exact moment Lan calls the export API, the request must not automatically run under the excuse of maintaining availability. An allow result may only be used if it remains valid under the mechanism designed for that specific action and scope.

Deny by default is upheld when every protected access path must pass through a substantiated allow decision, mandatory conditions are enforced, and policy gaps do not turn into permissions.
