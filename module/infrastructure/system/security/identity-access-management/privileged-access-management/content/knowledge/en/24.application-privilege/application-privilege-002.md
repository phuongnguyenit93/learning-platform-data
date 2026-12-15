# API administrative scope

An administrative API can create accounts, change permissions, rotate credentials, edit access policies, or deploy new code. If an API-calling application is granted overly broad permissions, an application bug or leaked credential can become a takeover path across multiple systems.

**API administrative scope** is the scope of administrative permissions an identity is allowed to perform via an API. In this lesson, the concept is used in the control-design sense: which action, on which resource, in which environment or tenant, under what conditions, and during what time window. A scope string inside a token is only one partial representation of that boundary, not a replacement for the entire authorization decision.

In Privileged Access Management (PAM), the goal is to turn API administrative permissions into permissions that can be inventoried, bounded, granted conditionally, monitored, and revoked. Application accounts should not be treated as less sensitive than human administrator accounts merely because they do not log in through a UI.

## 1. Learning objectives

After this lesson, you will be able to:

- Identify API operations with direct or indirect administrative impact.
- Distinguish token scopes from roles, object-level permissions, and API-enforced policies.
- Design permissions by action, resource, tenant, environment, and time.
- Distinguish autonomous applications from applications calling on behalf of a user.
- Identify where authorization checks must be placed in synchronous APIs, queues, and background tasks.
- Design appropriate JIT, approvals, and revocation for privileged API operations.
- Build negative tests and reconciliation evidence for administrative access.

The scopes, endpoints, and configurations in this lesson are illustrative examples, not universal standard permission names or configurations applicable directly to a specific vendor.

## 2. What counts as an administrative permission via API?

### 2.1. Classify by impact, not just by URL

An endpoint does not need an `/admin` prefix to carry privilege. Examples:

- Creating or disabling accounts.
- Attaching an identity to a workload.
- Creating access keys or changing credentials.
- Granting roles, editing policies, or modifying trust relationships.
- Changing deployment configurations.
- Editing backup destinations.
- Disabling auditing or changing log destinations.
- Bulk reading sensitive data.
- Allowing calls on behalf of another identity.

Conversely, an endpoint under `/admin` might only read non-sensitive status. Classification must be based on resources and actual consequences.

Read permissions can also be privileged permissions. An API that exports all customer data, retrieves configurations containing infrastructure references, or reads secrets does not become safe merely because it uses the GET method.

### 2.2. Indirect permissions can be stronger than their names suggest

An application without permission to read secrets that is allowed to modify deployment configurations can change the code so another workload reads the secret for it.

Similarly:

~~~text
Edit trust policy
    -> allow a self-controlled identity to receive permissions
    -> call administrative API

Attach privileged identity to workload
    -> run code under that identity
    -> use permissions on resources

Edit data export path
    -> transfer sensitive data to another destination
~~~

Therefore, the inventory must record permission-granting permissions, execution-path modification permissions, and control-weakening permissions. Listing only endpoints named "delete" or "administrator" will miss critical impact paths.

### 2.3. Permission records must answer multiple dimensions

A mental model:

~~~text
Administrative scope =
  caller identity
  + delegated identity if any
  + action
  + resource set
  + tenant / environment
  + conditions and time
~~~

For example, "allowed to rotate credentials" is not clear enough. You need to know which application may rotate which credentials, in which environment, under which approved request, and whether it may receive the new secret value or only trigger a managed workflow.

## 3. Scopes, roles, and object-level permissions

### 3.1. Scope is a permission label under the system's contract

Names like `credential.rotate`, `identity.read`, or `policy.write` only have meaning when the issuer, calling application, and API agree on their interpretation.

There is no universal rule that:

- `write` automatically includes `read`.
- `admin` automatically includes every other scope.
- Dots indicate inheritance relationships.
- A string with an asterisk will be interpreted as a wildcard by every API.
- Two APIs using the same scope name grant the same permissions.

Each scope must be described by actual actions, resources, and what is disallowed. A short readable name is insufficient as a security contract.

### 3.2. Roles are a way to group or attach permissions

A role such as "Credential Operator" may bundle multiple permissions. A role can also be scoped to a tenant or resource set when assigned to a principal.

The role–scope relationship does not have to be one-to-one. Some systems represent application permissions using separate roles or permissions instead of scope claims. Do not force every platform into a single token format.

What needs to be controlled is the effective permission at the API, regardless of the name under which it is issued.

### 3.3. Scope does not replace object checks

Suppose a client has `credential.rotate`. The API receives:

~~~http
POST /v1/tenants/tenant-a/credentials/cred-017:rotate
~~~

The API must still check that the client has permission on `cred-017` in `tenant-a`. If it only checks the scope and then uses the caller-supplied ID to look up the credential, the client could swap the ID for an object belonging to another service or tenant.

There are two separate questions:

1. Is the caller permitted to perform this type of action?
2. Is the caller permitted to perform that action on this exact object?

Both must be answered before causing side effects. Hard-to-guess identifiers do not replace authorization checks.

### 3.4. Granted scopes are not necessarily full effective permissions

An API may need to combine:

- Permissions granted to the application by the identity system.
- Permissions of the delegated user.
- Resource-level policies.
- Tenant boundaries.
- Approval status.
- Time or change windows.
- Security conditions and deny rules.

A decision should not be described as a simple union of every permission found. Combination and precedence rules must be clear and consistent, especially when deny conditions exist.

## 4. Autonomous applications and user-delegated applications

### 4.1. Autonomous application permissions

An automated service can authenticate with its own identity and perform work unconnected to a human interactive session.

Examples:

- Credential rotation jobs.
- Inventory sync services.
- Deployment pipelines.
- Configuration collection agents.

These permissions must be granted to the application identity and bounded to the job. The fact that an engineer once approved creating the application does not mean every subsequent call carries that engineer's personal permissions.

If a long-lived application credential has organization-wide administrative permissions, enabling MFA on the creator's account does not protect the credential at runtime. The application identity itself, credential source, permissions, and call paths must be controlled.

### 4.2. User-delegated permissions

An application may call an API in the context of an authenticated user. In that case, the decision needs to evaluate both the application and the user according to the platform's delegation model.

For example, an operations portal is allowed to invoke the account-disable operation, but the person using the portal may only manage accounts for the service they oversee.

Do not treat the application's full permissions as permissions for every portal user. Nor should you ignore application limits merely because the user holds a high role.

### 4.3. Do not trust user identity from an arbitrary header

An API receiving `X-Requested-By: alice` must not treat that as proof that Alice authenticated and authorized the action.

Delegated identity must come from verified delegation mechanisms and trust chains. If a gateway forwards identity information, the system must protect the transport path, identify trusted gateways, and prevent external callers from injecting similar headers.

Logs should distinguish:

- The principal directly calling the API.
- The application or client.
- The delegated user, if any.
- The effective identity at the resource.
- The related approval request.

Collapsing everything into a single "user" column makes investigation difficult when one service calls on behalf of another.

## 5. Designing an administrative permission set

### 5.1. Separate permissions by meaningful functions

An illustrative permission set:

| Permission | Meaning | Does not implicitly include |
|---|---|---|
| `identity.read` | Read identity metadata within granted scope | Read credentials or business data |
| `identity.disable` | Disable manageable identities | Create new ones or edit permissions |
| `credential.metadata.read` | Read credential type, status, and expiration | Read secret value |
| `credential.rotate` | Initiate supported rotation workflow | Receive plaintext secret or change all credentials |
| `role.assignment.write` | Modify role assignments within granted scope | Edit role definitions or self-grant all permissions |
| `policy.write` | Edit designated policies | Disable auditing or edit all trust relationships |
| `audit.read` | Read permitted evidence | Delete logs or alter collection configuration |
| `workload.deploy` | Deploy workloads within granted scope | Automatically gain permission to read runtime data |

The actual permission set must match the API's functionality and enforcement capabilities. Splitting too granularly to operate can also lead to granting entire permission bundles to avoid errors. The goal is clarity sufficient for decision-making, testing, and review.

### 5.2. Separate reading metadata from reading secrets

Inventory applications typically only need metadata. If a `credential.read` scope both allows reading status and returns the secret value, many consumers will be granted excessive permissions.

A good design can provide:

- A separate metadata read API.
- An API to request credential management operations.
- A separate secret retrieval flow when truly needed, with appropriate conditions and evidence.

Returning a secret is an independent sensitive action. Do not treat it as an ordinary side effect of an administrative API.

### 5.3. Separate usage permissions from permission-granting permissions

Permission to rotate a credential should not automatically allow:

- Assigning the credential to another principal.
- Editing trust policies.
- Creating new roles with higher permissions.
- Self-expanding the resource set.
- Disabling approval checks.

Administrative operations on the authorization system itself must be identified separately. If a role can modify its own role definition without limits, effective permissions can far exceed the original scope list.

### 5.4. Constrain the resource set

Permissions can be bounded by specific ID sets or trusted managed attributes. Example:

~~~yaml
# Conceptual policy, not a product-specific schema.
principal_ref: app/invoice-credential-operator
allowed_actions:
  - credential.rotate

resource_boundary:
  tenant_ref: tenant-finance
  environment: production
  credential_refs:
    - cred-invoice-export
    - cred-invoice-retry

conditions:
  approved_change_required: true
  request_bound_to_resource: true

excluded_capabilities:
  - secret_value_read
  - role_assignment_write
  - trust_policy_write
~~~

If relying on resource tags, control who can edit the tags. An application that can tag any resource as "within my scope" and then access it defeats the boundary.

## 6. Tenant and environment boundaries

### 6.1. Tenant in the URL is not proof of permission

Callers can alter:

- Tenant in the path.
- Tenant in the request body.
- Resource ID.
- Organization-specifying headers.
- Filter parameters or data sources.

The API must derive the allowed context from verified identity and policy, and then match it against the requested tenant and resource.

In some cases, one principal validly administers multiple tenants. Then, the granted tenant set must be explicitly recorded and checked; do not assume a principal has only one tenant or can access all tenants.

### 6.2. Resource lookup must preserve boundaries

A conceptually safer design pattern:

~~~text
Verify principal
    -> determine allowed tenant set
    -> determine requested tenant
    -> verify tenant belongs to allowed set
    -> load resource within that exact tenant
    -> check action and conditions on the resource
~~~

Do not load a resource solely by a global ID and then rely on a caller parameter to attach the tenant afterward.

If the system uses decision caching or data caching, cache keys must preserve relevant dimensions such as principal, tenant, resource, action, and policy version as needed. Reusing a result for a different tenant can break correct checks at earlier layers.

### 6.3. Separate production from other environments

A test application should not receive production permissions merely because it shares the same source code or service name.

Separate identities, permissions, trust relationships, and credentials along appropriate boundaries. Reconcile configuration modification permissions as well: if a test pipeline can change endpoints or attach production identities, separation on paper is insufficient.

## 7. Where should authorization checks be placed?

### 7.1. A gateway does not replace service-level checks

A gateway can validate tokens, rate-limit traffic, or block certain routes. The service handling the resource still needs to ensure appropriate action and object checks.

Reasons:

- Alternate internal call paths may exist.
- The gateway lacks sufficient object state.
- One route may cover multiple business operations.
- Newer API versions might be configured differently.
- Permissions may depend on tenants or data known only to the service.

Hiding a button in the UI is also not an API control. Callers can craft requests directly.

### 7.2. Cover every path that performs the same action

One action may be exposed via:

- Single-item endpoints.
- Batch endpoints.
- Legacy API versions.
- RPCs or mutations in another interface.
- Internal tools.
- Background jobs.
- Configuration import flows.

If the new route performs full checks while the batch API only checks a general permission, callers can bypass controls via the batch path.

Map **business action -> every entry point -> execution point -> authorization check**. This map is more useful than a list of routes with security middleware.

### 7.3. Deny by default when no explicit rule exists

A new action not yet attached to a policy should not inherit general administrative permissions merely because it resides in the same controller or service.

Default rules must be explicit and tested. Framework layers or annotations aid enforcement, but do not by themselves prove every action is mapped correctly.

## 8. Example: checking a credential rotation operation

Illustrative API:

~~~http
POST /v1/tenants/tenant-finance/credentials/cred-invoice-export:rotate
Content-Type: application/json

{
  "changeRequestId": "chg-2048",
  "expectedVersion": 12
}
~~~

The intent is to request the system to manage credential rotation without returning the new secret to the caller.

### 8.1. Decision pseudocode

~~~text
function requestRotation(request):
    principal = verifyAccessCredential(request.authorization)
    command = parseAndValidateRotationRequest(request)

    tenant = resolveRequestedTenant(command.tenantId)
    requirePrincipalAllowedInTenant(principal, tenant)

    credential = loadCredentialWithinTenant(
        tenant.id,
        command.credentialId
    )

    approval = loadTrustedApproval(command.changeRequestId)

    decision = authorize(
        principal = principal,
        action = "credential.rotate",
        resource = credential,
        tenant = tenant,
        approval = approval,
        currentTime = trustedClock.now()
    )

    require decision.allowed

    job = createAuthorizedRotationJob(
        principal = principal,
        resource = credential,
        expectedVersion = command.expectedVersion,
        authorizationContext = decision.context
    )

    recordAuditEvent(job, decision, principal)
    return metadataOnly(job)
~~~

This is pseudocode to demonstrate responsibilities, not a complete implementation of authentication, transactions, or replay protection.

### 8.2. Additional things to verify

- The credential actually belongs to the specified tenant.
- The principal has permissions on that specific credential, not just a general scope.
- The approval comes from a trusted source, is still valid, and is bound to the exact action and resource.
- The caller does not self-assert "approved" in the request and get trusted.
- The operation is protected against unintended repeated execution.
- Resource versions and policies cannot change in ways that invalidate checked conditions.
- Background jobs do not use an all-privileged account to execute arbitrary caller-supplied content.
- Returned results do not contain secrets if the caller has no need or permission to receive them.

Storing the job record and audit event requires appropriate consistency. Recording only "requested" and losing track of execution is insufficient to prove an administrative operation was controlled.

## 9. Asynchronous APIs and batch operations

### 9.1. Approval at submission does not resolve every decision at runtime

A request is received at 10:00, but the job runs at 10:30. In that interval:

- The application's permissions may be revoked.
- The approval may expire.
- The object may change owners.
- The policy may change.
- The request may be canceled.

The system must clearly specify one of the appropriate models:

- Re-check necessary conditions at execution time.
- Or accept a durably created valid execution authorization with clearly bound action, resource, expiration, and cancellation conditions.

Workers must not silently run every queued job regardless of security changes. Nor should it be assumed that token expiration necessarily rolls back every accepted business transaction. This is a design decision that must be documented and tested.

### 9.2. Bind approved content

Approval for "rotate credential A" must not be used to:

- Rotate credential B.
- Read the secret instead of rotating.
- Switch tenants.
- Expand into a batch across all accounts.
- Alter critical parameters after approval.

It may be necessary to store an immutable snapshot or representation of the request along with version and approval identifiers. Specific mechanisms depend on the system, but executed content must match permitted content.

### 9.3. Every batch item must be within scope

A batch of 100 resources does not become valid merely because the first item is allowed.

Determine:

- Per-item authorization checks.
- Whether the batch fails as a whole or processes partially.
- Whether results leak unauthorized resources.
- Quantity and scope limits.
- How success, failure, and retry evidence are recorded.

Rate limits and batch size limits reduce operational impact, but do not replace per-resource permissions.

### 9.4. Idempotency is not access permission

An idempotency key prevents duplicate execution per the API contract. It does not prove the caller has permission, and previous results must not be returned to another principal or tenant merely because they send the same key.

The storage and lookup scope of idempotency must preserve identity, tenant, and critical operation content boundaries.

## 10. JIT and approvals for API permissions

### 10.1. Separating standing permissions from on-demand permissions

An inventory application may need standing permission to read metadata. Permission to edit policies or disable multiple accounts may only be granted during a specific work window.

A JIT flow can include:

~~~text
Work request
    -> check owner and scope
    -> approve when required
    -> issue bounded grant or permission
    -> issue appropriate credential
    -> API checks grant alongside permissions
    -> expire / revoke
    -> reconcile results
~~~

Issuing a new token with fewer scopes does not automatically narrow an existing valid token. A JIT mechanism must account for existing permissions and how the API recognizes expired grants.

### 10.2. Both duration and scope must be bounded

An illustrative grant:

~~~yaml
# Conceptual data model.
grant_id: grant-rotation-2048
principal_ref: app/invoice-credential-operator
action: credential.rotate
tenant_ref: tenant-finance
resource_refs:
  - cred-invoice-export
change_request_ref: chg-2048
valid_from: "2026-11-26T02:00:00Z"
valid_until: "2026-11-26T02:30:00Z"
maximum_accepted_operations: 1
secret_return_allowed: false
~~~

If the system limits usage count, checking and consuming the grant must handle concurrent requests. A "1 use remaining" column read and updated non-atomically can allow multiple operations to slip through concurrently.

Not every platform supports this full model. Document which constraints are technically enforced and which still rely on process.

### 10.3. Separation of duties by risk level

It may be necessary to separate:

- Requester and approver.
- Role editor and role assigner.
- Workload operator and privileged identity issuer.
- Operation executor and evidence manager.

The degree of separation depends on need and risk. For frequently recurring automated tasks, a policy or plan can be approved within a narrow scope instead of requiring a human to approve every API call. However, changes exceeding the approved scope must be handled separately.

## 11. Credentials, tokens, and revocation

### 11.1. Validate the right type of credential

The API must accept the type of access credential designed for it. Do not treat user login tokens or tokens meant for another service as valid proof.

For self-verifiable tokens or credentials requiring validation via another service, appropriate checks must apply: issuer, audience, expiration, identity, and required status. Decoding the payload is not verification.

Applications should use managed, time-bounded credential retrieval mechanisms when appropriate, and avoid putting credentials in source code or logs. Managed vaults help protect long-lived secrets still needed for legacy systems, but do not substitute for limiting API permissions.

### 11.2. Disabling an application does not necessarily end all tokens immediately

Depending on architecture, stopping issuance of new tokens may not cause old tokens or established sessions to be denied immediately.

To achieve clear revocation objectives, consider:

- Whether the API checks current state or only data inside the token.
- Credential lifetime.
- Permission and status caches.
- Server-side grants.
- Already accepted tasks.
- Downstream connections or sessions.

Do not promise "immediate revocation" if you only have evidence that new token issuance was blocked.

### 11.3. Rotating credentials does not reduce scope

An application with overly broad administrative permissions still has those permissions after rotating keys. Two activities must be managed separately:

- Protecting and changing the authentication factor.
- Reviewing and reducing permission scope.

If a credential is compromised, it may be necessary to revoke the credential as well as review used permissions, created grants, and policy changes performed by the attacker.

## 12. Evidence and monitoring

### 12.1. Log decisions, not just HTTP status codes

A useful audit event should indicate:

- Timestamp and correlation ID.
- Direct principal, application, and delegated user if any.
- Business action.
- Tenant and resource.
- Authentication and authorization outcome.
- Allow or deny reason at an appropriate level.
- Related grant, change request, or approval.
- Policy or configuration version when available.
- Job ID and execution outcome.
- Significant before-and-after changes, with secrets removed.

A 200 code only indicates the API returned a successful result per contract; it does not explain who was allowed to do what. Error codes must also be interpreted per API design; do not use an HTTP status code alone to conclude a policy worked properly.

### 12.2. Do not log secrets into audit

Do not log access tokens, authorization headers, private keys, passwords, or plaintext secrets. Administrative API request bodies may contain sensitive data, so design an allowlist of loggable fields and data masking rules.

Evidence of credential changes can log credential ID, version, outcome, and related consumers, rather than the new value.

Logs are also a resource requiring restrictions on read, modify, delete permissions, and retention periods. If an administrative application can delete all of its own evidence, accountability will be weak.

### 12.3. Signals to investigate

Examples:

- Application calls an action never previously assigned to it.
- Repeated attempts on out-of-scope resources or tenants.
- Trust policy changes immediately followed by new permissions arising.
- Sudden spike in bulk operations.
- Activity after a grant expired per policy.
- Background task running under a different principal than the approved context.
- Audit configuration or evidence storage destination modified.

Signals are inputs for investigation, not self-proving compromise. Correlate with deployments, legitimate work, and source quality.

## 13. Plan for implementing least privilege

### Step 1: Inventory administrative actions

List business actions, not just routes. For each action, record entry points, resources, direct impacts, and indirect impact paths.

### Step 2: Inventory calling principals

Identify applications, service accounts, owners, environments, credentials, and usage patterns. Distinguish app-only from calling on behalf of users.

### Step 3: Reconcile granted permissions against needs

Combine work documentation, configuration, logs, and owner confirmation. Seeing no use of a permission in a short window is insufficient to conclude it is unneeded, especially for recovery permissions or end-of-period tasks.

### Step 4: Design scopes and resource boundaries

Separate meaningful functions, clearly define what permissions include and exclude. Set limits on tenants, environments, and permission-granting capabilities.

### Step 5: Place enforcement points

Ensure all call paths reach appropriate checks. Cover batches, background jobs, internal tools, and still-supported API versions.

### Step 6: Test and transition

Run both allowed and denied tests. Transition principals to narrower permissions with a plan, monitor errors, and maintain appropriate recovery capability.

### Step 7: Revoke old broad permissions

Check old roles, grants, credentials, or call paths. New permissions being correct while old general administrative permissions remain means the goal is not yet achieved.

### Step 8: Maintain

Review when adding endpoints, changing owners, changing environments, altering delegation methods, or discovering new impact paths. A scope defined properly today can broaden if an API attaches new functionality to it without evaluation.

## 14. Practical exercise: credential operation application

### 14.1. Context

The Atlas Operator application currently has `platform.admin` permission to:

- Read credential status of the billing service.
- Initiate rotation of two production credentials.
- Monitor job results.

In practice, the current permission also allows creating accounts, assigning roles, reading secrets, and modifying audit configuration. The application is deployed in both staging and production. A batch endpoint accepts a list of credential IDs and a `tenantId` field from the request.

### 14.2. Requirements

Redesign permissions so that:

1. The application reads necessary metadata.
2. Only the production principal can request rotation of the exact two credentials.
3. Plaintext secrets cannot be received.
4. Roles, trust policies, or auditing cannot be modified.
5. Every batch item is checked.
6. Rotation requests bind to an approved change.
7. There is a way to block new issuances and handle existing requests or jobs.
8. There is evidence of identity, scope, and execution outcome.

### 14.3. Reference test matrix

| Scenario | Expected result |
|---|---|
| Production principal reads metadata of assigned credential | Allow |
| Production principal rotates exact credential with valid approval | Allow and return job metadata |
| Staging principal requests production operation | Deny |
| Change tenant in URL or body to another tenant | Deny by tenant boundary |
| Has rotation scope but switches to credential outside allowed set | Deny |
| Batch contains one valid object and one out-of-scope object | Handle per batch contract; out-of-scope object is not executed |
| Use approval of credential A for credential B | Deny |
| Request to read secret value | Deny |
| Attempt to assign role or disable audit | Deny |
| Resend request with same valid idempotency key | Does not create duplicate operation violating contract |
| Another principal uses the same idempotency key | Does not receive result or execute outside permission |
| Permission revoked before job runs | Execute defined policy for pending jobs |

A denial due to a network error is insufficient to prove a permission was blocked. Evidence must show the request reached the exact checkpoint and was denied for the expected condition.

### 14.4. Required deliverables

- List of illustrative actions and scopes.
- Principal, tenant, environment, and resource boundaries.
- Diagram of checkpoints from API to worker.
- Approval policy and job behavior after permission changes.
- Test matrix and expected results.
- Audit event template without secrets.
- Plan to revoke `platform.admin` and related legacy credentials or grants.

The exercise passes when a reviewer can explain why each allowed path is necessary and why out-of-scope paths will be denied.

## 15. Metrics for evaluating controls

Do not merely count the number of separated scopes. A system with many scopes can still grant all of them to every application.

Useful metrics:

- Number of principals still holding broad administrative permissions and justification.
- Percentage of principals with confirmed owners, purposes, and resource boundaries.
- Percentage of administrative actions with authorization tests across all known entry points.
- Number of overdue broad-permission exceptions.
- Number of privileged operations linkable to appropriate grants or approvals.
- Elapsed time from revocation decision until new operations are denied.
- Number of detected discrepancies between declared permissions and effective permissions.

The denominator and scope must be clear. For example, "100% of APIs tested" is only meaningful if the API list includes batches, legacy versions, jobs, and internal call paths within the committed scope.

## 16. Self-check questions

**1. Is a token with an administrative scope sufficient to allow operations on any resource?**

No. The API must check the exact action, object, tenant, environment, and relevant conditions. General scopes do not replace resource-level permissions.

**2. Can a client-supplied tenant in the request body be trusted?**

It can be used to express the requested target, but not as proof of permission. It must be reconciled against the verified principal and policy.

**3. Why can application deployment permissions be privileged permissions?**

Someone who modifies code or configuration can cause the workload to act using its runtime identity. This indirect impact path must be evaluated.

**4. Does rotating application keys narrow administrative permissions?**

No. Rotating credentials and reducing permissions are two separate things. Old permissions remain if roles, grants, or policies have not changed.

**5. Why must each batch item be checked?**

Each object may belong to a different tenant, owner, or boundary. One valid item does not authorize the entire list.

**6. Does token expiration necessarily cancel all accepted jobs?**

There is no single rule for every system. Checks at receipt, execution, and persistent authorization or job cancellation mechanisms must be clearly designed and tested.

**7. Should a metadata-reading API be granted secret-reading permission for convenience?**

No. The two needs carry different risk levels and should be separated when the system supports it. Granting permissions beyond need increases blast radius.

**8. Why must even denied requests be reconciled with evidence?**

To know whether it was blocked by the right policy or merely by an infrastructure error. The final result alone does not prove the intended control point worked.

## 17. Implementation checklist

- Direct and indirect administrative actions inventoried.
- Owner and purpose established for each API-calling principal.
- App-only distinguished from calling on behalf of users.
- Meaningful scopes, roles, and object-level permissions clearly described.
- Tenant, environment, and resource sets enforced at appropriate APIs.
- Secret reading distinguished from metadata and management operations.
- Usage permissions, permission-granting permissions, and control-modification permissions evaluated separately.
- Gateways, services, batches, and workers do not create bypass paths.
- Approvals bind to exact content, resources, and time.
- Policies exist for jobs when permissions or state change.
- Old credentials and broad permissions revoked per plan.
- Audit links principal, decision, and outcome without containing secrets.
- Testing covers out-of-scope, out-of-resource, and cross-tenant cases.

API administrative scope is governable when described by concrete actions and enforced on exact resources in the exact context. In PAM, this must go alongside application identity management, time-bounded permissions when appropriate, monitoring, and revocation evidence, rather than relying solely on an "admin" label in a token.
