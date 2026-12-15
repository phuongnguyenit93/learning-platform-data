# Admin endpoint

An application may tightly protect its user interface while still leaving an administrative endpoint overly permissive. For example, the "Restart worker" button appears only for the operations team, while the backend API accepts requests from any logged-in user. Someone without the button can still send requests directly to the API.

Another case: an endpoint is exposed only on an internal network and uses a shared API key. When the key leaks from one workload, the system cannot distinguish who called it, which resources may be affected, or whether an approval is still valid.

In Privileged Access Management (PAM), an admin endpoint is a point of privileged execution. It must be managed as an access path to sensitive resources, with identity, task-based permissions, time limits, and complete evidence.

This lesson presents how to design and operate admin endpoints within the scope of application privilege. The focus is controlling the actual actions an endpoint can perform, not just protecting its path name.

## 1. Learning objectives

After this lesson, you will be able to:

- Identify admin endpoints based on impact and execution permissions.
- Distinguish authentication, authorization, and approval for administrative operations.
- Design permissions by action, resource, environment, and expiration.
- Build endpoints with narrow functionality rather than opening arbitrary command execution paths.
- Control request chains, queues, and workers to avoid abusing intermediate components' permissions.
- Test denied access and retain evidence for audits or incident response.

## 2. What is an admin endpoint?

An admin endpoint is an interface through which a principal can observe sensitive information or change the operational, security, or administrative state of a system.

It may be an HTTP API, RPC, management port, or other control interface. In this lesson, examples use HTTP for ease of description, though authorization principles apply outside HTTP as well.

Examples of administrative functions:

| Function | Permission or impact to consider |
| --- | --- |
| Modify runtime configuration | May alter application behavior or connection endpoints |
| Restart, stop, or pause workers | May affect availability and job processing |
| Replay jobs | May create duplicate effects or process data out of scope |
| Revoke sessions or lock principals | May affect access of users and workloads |
| Change permissions, assign roles | Changes system access boundaries |
| Trigger credential rotation | Impacts secret lifecycle and dependent connections |
| Export diagnostic records | May send sensitive data or internal information externally |
| Read security configuration | May expose permission structures or sensitive metadata |
| Run data-repair tasks | May change business state with high privilege |

Not every endpoint containing the word `admin` carries the same risk level. Conversely, a path named `/support/fix` is still an admin endpoint if it can modify production data.

Classify by behavior and affected resources, not by directory or UI names.

## 3. Distinguishing endpoint groups

Classification enables precise permission grants rather than bundling every function into one all-powerful administrative role.

### 3.1. Regular business endpoints

Serve user actions within granted business scope. For example, a customer viewing their own invoice.

They still require object-level and data authorization. However, these permissions should not be mixed with infrastructure operations or system-wide state modification permissions.

### 3.2. Business administrative endpoints

For example, someone assigned to approve a transaction or handle a support request within the exact organizational unit.

Scope is typically tied to tenant, organization, workflow, and data type. The title "admin of tenant A" does not implicitly allow affecting tenant B or the shared platform.

### 3.3. Operational and security endpoints

For example, stopping workers, changing configurations, managing credentials, reading diagnostic data, or changing permissions.

These endpoints typically need to be separated from regular user access paths and have appropriate privileged controls applied.

### 3.4. Health and observability endpoints

A minimal liveness check may need to be called by the platform without human administrative permissions. That does not mean exposing full configuration, environment variables, stack traces, or memory dumps.

Separate minimal information for orchestration from detailed diagnostic information. Read permissions also need to be classified according to the data they expose.

## 4. Permission model: who, does what, on what, when?

An administrative decision needs at least these components:

```text
Authenticated identity
    + Requested action
    + Specific resource
    + Environment / tenant
    + Conditions and expiration
    + Approval constraints if any
    -> Allow or deny
```

For example, "allowed to restart" is not clear enough. You need to know which service to restart, in which environment, with what justification and limits.

A permission can be expressed as:

> Operators may restart invoice-worker in staging during an assigned on-call shift; production restarts require temporary permission tied to an approved change.

This is an illustrative policy description. Actual rules depend on the organization's operating model and impact level.

### 4.1. Authentication does not replace authorization

Authentication answers who the principal is. It does not automatically answer whether the principal may stop a service or view diagnostic data.

A valid token issued for another application, wrong environment, or lacking administrative permissions must still be denied at the right boundary.

### 4.2. Broad roles do not replace action-based permissions

A general `ADMIN` role easily becomes a large, hard-to-justify collection of permissions.

It can be split into task-based permissions such as:

- View operational status.
- Request restart of an assigned service.
- Change a defined group of configurations.
- Trigger credential rotation workflows.
- Approve data-repair tasks.
- Manage access policies.

Do not assume someone with status-read permission may also read secrets or change configuration.

### 4.3. Approval does not replace access permission

The existence of a ticket ID does not mean anyone holding that ID may execute the operation.

Check the requester, approval status, action scope, resource, expiration, and related constraints. A ticket is part of evidence or policy, not a shared password.

## 5. Position of admin endpoints in architecture

A reference architecture may consist of:

```text
Operator using individual identity
                  |
                  v
      Controlled administrative access path
                  |
                  v
          Admin API / orchestrator
     authenticates and authorizes per operation
                  |
                  v
       Narrowly scoped admin task
                  |
                  v
       Target resource or system

Evidence is linked from request to execution outcome.
```

The Admin API's identity when calling target resources is usually a separate workload identity. That creates two distinct questions:

1. Does the caller have permission to request this action?
2. Does the executor have the right permissions to perform the allowed action?

If the Admin API holds an all-privileged credential and executes arbitrary caller-sent content, it can become a tool for exercising privilege on behalf of unauthorized users.

Administrative paths may be deployed over private networks, proxies, PAM portals, or appropriate access mechanisms. Private networks help limit reachability, but do not replace application authentication and authorization.

Separating hosts, ports, or paths also does not create a permission boundary by itself if another access path reaches the same function without applying equivalent controls.

## 6. Authentication and trust boundaries

### 6.1. Identify the right principal type

Humans should use individual identities for accountability. Automated tasks should use separate workload identities with permissions serving exact jobs.

Do not share one administrative API key across a whole team and all pipelines. During an incident, distinguishing the request source and revoking by scope will be harder.

For sensitive actions, enhanced authentication or privileged sessions may be required by policy. This must bind to the exact principal and operation, rather than merely checking that the person logged in strongly at some distant earlier time.

### 6.2. Tokens must be verified in the endpoint's context

When using tokens, the system must verify them using supported and properly configured mechanisms: trusted issuer, appropriate audience, expiration, and required attributes.

Do not merely decode the payload and trust `role` or `scope` fields. Data read from an unverified token is not proof of permission.

Also do not take client-sent `userId`, `tenantId`, or `isAdmin` to make authorization decisions without reconciling against authenticated context and server policy.

### 6.3. Proxy-added headers require a trust boundary

If an application trusts an identity header added by a proxy, ensure:

- The proxy authenticates callers as designed.
- Spoofed headers from clients are stripped or replaced at the appropriate boundary.
- The backend accepts only architecturally authenticated sources or channels.
- Direct access paths do not allow bypassing the proxy and self-asserting identity.
- Integrity of identity information is maintained across components.

A header named `X-Admin-User` is not an authentication mechanism merely because its name implies administration.

### 6.4. Channel authentication does not automatically grant action permissions

An authenticated connection between two services can prove the caller's identity. It does not implicitly permit the caller to perform every administrative operation.

Principals must still be mapped to permitted actions and resources. Similarly, source address restrictions are an additional layer, not the identity of the person operating.

## 7. Authorization where the action is executed

An admin endpoint must be protected on the server side. Hiding UI buttons is insufficient; gateway checks should also not be the only layer when internal call paths exist.

### 7.1. Check action and object

Suppose an endpoint receives:

```text
POST /admin/v1/services/{serviceId}/restarts
```

The server needs to determine:

- Does `serviceId` exist and to which resource does it map?
- Which environment or tenant does the resource belong to per trusted data?
- Is the caller permitted to restart that resource?
- Does current state allow restarting?
- Are permissions or approvals still valid?

Do not accept an `environment: staging` field in the body and use it for authorization when `serviceId` actually points to production.

### 7.2. Re-check at critical execution boundaries

If the same function is called via HTTP, queues, and an internal tool, ensure all paths go through appropriate controls.

Permissions should usually be enforced at the application or business service layer with sufficient context, alongside entry interface controls. Avoid a high-privilege helper that can be called directly to bypass authorization steps.

### 7.3. Do not trust authorization attributes from the client

Fields like the following must be determined or verified by the server against trusted sources:

```text
requester_identity
approved
approval_owner
effective_role
target_environment
allowed_target_set
executor_principal
```

The client may send an approval reference, but the server must fetch and verify the approval record itself. Do not use `approved: true` as evidence.

### 7.4. Do not automatically broaden permissions when policy components fail

If identity, permissions, or required approvals cannot be verified, the endpoint should not switch to allowing everyone to maintain availability.

Clear failure behavior must be designed: deny, await re-verification, or use a governed emergency workflow. Emergency workflows must be separate privileged paths with scope and evidence, not silent check-bypass branches.

## 8. Design narrow functions instead of all-purpose endpoints

An endpoint that accepts arbitrary `command`, `script`, `sql`, or target addresses and runs them with administrative privileges has a very hard-to-control scope.

Prefer defined actions:

| Overly broad design | Narrower design |
| --- | --- |
| Run any command on host | Restart exact registered service |
| Execute arbitrary SQL | Run specific data-repair workflow with validated parameters |
| Read file by client-supplied path | Fetch permitted log type of assigned workload |
| Call any URL with internal credentials | Invoke defined task on registered target system |
| Accept full configuration object and overwrite | Modify only permitted fields, with version checks |
| Export all credentials for diagnostics | Return non-secret metadata needed for verification |

Narrow design does not mean checking only the operation name. Parameters and resources inside the operation must be checked.

For example, "restart service" is still too broad if the caller can specify an arbitrary executable or host. "View logs" can become arbitrary file reading if paths are not safely mapped and restricted.

Target values should be resolved from a trusted resource catalog. If addresses or paths must be accepted, fully address out-of-scope resource access risks; simple string prefix checks are usually insufficient.

## 9. Example: worker restart endpoint

Suppose the operations team needs to restart `invoice-worker` when it stops making progress. Instead of granting host shell access, the system provides a clearly scoped operation.

### 9.1. Request contract

The HTTP example below only illustrates structure:

```http
POST /admin/v1/services/invoice-worker-prod/restarts
Content-Type: application/json
Idempotency-Key: restart-request-example-17

{
  "reason": "Worker not progressing per operational criteria",
  "approvalReference": "change-example-204",
  "expectedVersion": "service-state-example-8"
}
```

Callers may not choose the executor's credential, alter approval status, or pass OS commands.

The server resolves `invoice-worker-prod` to a managed resource and obtains its environment from a trusted catalog. Authorization decisions are based on the authenticated principal and the resolved resource.

### 9.2. Processing flow

The pseudocode below describes responsibilities, not the API of a specific library or framework:

```text
handle_restart(request, authenticated_context):
    actor = require_verified_identity(authenticated_context)
    input = validate_restart_request(request)

    target = resolve_registered_service(request.service_id)
    require_supported_restart_target(target)

    approval = load_approval_from_trusted_source(input.approval_reference)

    decision = authorize(
        actor = actor,
        action = "service.restart",
        target = target,
        approval = approval,
        now = trusted_current_time()
    )

    require_allowed(decision)
    require_target_version(target, input.expected_version)

    operation = reserve_operation_for_authorized_request(
        actor = actor,
        action = "service.restart",
        target = target,
        validated_input = input,
        idempotency_key = request.idempotency_key
    )

    record_request_and_decision(operation, decision)
    dispatch_bounded_restart_operation(operation)

    return accepted_operation_reference(operation)
```

Version checking and operation reservation must be implemented with appropriate concurrency mechanisms. Separate read-then-write checks do not by themselves prevent all racing changes.

If the target resource resides in another system, do not assume atomic transactions across all systems. Orchestration, pre-impact checks, and unknown-outcome handling must be designed according to actual capabilities.

### 9.3. Executor permissions

The executor only needs permission to perform the assigned task on the corresponding resource. It should not implicitly hold administrative permission over the entire cluster or cloud account.

Separating caller and executor permissions limits scope, but also requires protecting orchestration messages. Unauthorized users must not be able to inject a forged job into the queue to leverage the executor's permissions.

## 10. Approvals, JIT, and JEA

PAM often combines temporary permissions with narrow action scopes.

- **JIT — Just-in-Time:** permissions are granted when needed and have a time limit.
- **JEA — Just Enough Administration:** provides only enough administrative capability for the specific task, per platform-supported mechanisms.

A "30-minute admin" session is still too broad if it allows modifying all resources. A single-function endpoint can still cause major impact if executed across all of production.

### 10.1. Bind approvals to the exact request

Approval records should bind meaningful attributes:

- Person or group permitted to execute.
- Specific action.
- Approved resource or resource set.
- Environment and tenant.
- Necessary parameters or impact limits.
- Validity time window.
- Usage count or reuse conditions.
- Approver and separation-of-duties policy.

Do not use a staging restart approval to perform a production restart. Do not reuse a diagnostic-read approval to export all data.

### 10.2. Request changes after approval

If the caller changes the target, sensitive parameters, or object set after approval, re-evaluation or re-approval per policy is required.

An immutable request copy and integrity checksum can be stored in the approval system. A hash by itself does not prove approval; it only assists content matching when inside a trusted workflow.

For bulk operations, explicitly define whether approval applies to a specific list of objects or a constrained selection rule. A dynamic query might select additional objects after approval time if uncontrolled.

### 10.3. Separating requester and approver

High-impact tasks may require an independent approver. Rules must be enforced using actual identities and permissions.

Two different accounts controlled by the same person do not create meaningful separation of duties if policy requires two independent individuals.

## 11. Asynchronous tasks and execution-time permissions

An Admin API may only accept the request while a worker runs several minutes later. This is an easily overlooked boundary.

Explicitly document the time-based permission policy:

- Must permissions be active at acceptance or also at execution start?
- What if the requester's permissions are revoked while the job is pending?
- Can an approval that expires before the worker starts still be used?
- How is an already-started job handled if permissions are revoked mid-flight?
- Are there safe stopping points before irreversible steps?

There is no single universal answer for all tasks. However, the answer must be clearly designed and tested.

### 11.1. Task dispatch content must be protected

A task envelope may include:

```json
{
  "operationId": "admin-operation-example-31",
  "requesterId": "operator-example",
  "action": "service.restart",
  "targetId": "invoice-worker-prod",
  "approvalReference": "change-example-204",
  "policyVersion": "policy-example-12",
  "requestedAt": "recorded-request-time",
  "notAfter": "approved-execution-deadline",
  "requestReference": "immutable-request-example-31"
}
```

This is an illustrative schema. Time strings must be represented and verified per actual system format.

The envelope must be created by an authoritative component, transmitted over a protected channel, and verified at the worker. Do not trust these fields merely because they appear in a queue message.

### 11.2. Do not substitute executor permissions for requester permissions

A worker may hold permission to restart many services to perform its job. That does not allow everyone to submit jobs restarting all of those services.

The worker must verify job origin, integrity, target scope, and execution conditions. Depending on design, it checks whether the decision remains valid or verifies a bounded execution authorization issued by a trusted component.

Execution authorizations must also have clear scope, expiration, and revocation rules; they must not become an indefinite administrative bearer credential.

### 11.3. Running jobs and permission revocation

Stopping a job mid-flight can leave incomplete state. Thus, revocation does not always mean immediately aborting every step.

Identify re-check points, cancellable points, compensating actions, or safe completion options. Before sensitive or irreversible steps, apply controls commensurate with impact level.

Evidence must show that continuing or stopping the job followed defined policy, rather than workers ignoring revocation arbitrarily.

## 12. Controlling retries, concurrency, and blast radius

### 12.1. Idempotency does not replace authorization

Clients may resend requests due to timeouts. Idempotency helps the system avoid duplicating effects as designed.

Idempotency keys must bind to appropriate context: principal, action, resource, and canonicalized request content. Do not allow others to guess the key to view administrative results or retrieve sensitive data.

When receiving a duplicate request, still authenticate and authorize access to the operation record. If the same key has different content, handle the conflict explicitly.

### 12.2. Concurrency limits

Two restart requests may not alter data yet still create disruption. Two configuration edit requests may overwrite each other.

Version checks, per-resource coordination mechanisms, concurrent-task limits, or maintenance windows may be needed. Choose mechanisms based on the target system and verify racing behavior.

### 12.3. Impact and rate limits

Someone permitted to perform an operation is not necessarily permitted to repeat that operation without limit.

Consider limits by user, workload, resource, environment, and action type. For bulk tasks, limit object counts or require additional approval above thresholds.

Rate limiting only restricts frequency; it does not replace permission checks or per-request resource limits.

### 12.4. Unknown outcomes

If the target system executed the operation but the response was lost, the endpoint should not always declare failure and blindly rerun.

Provide operation IDs, statuses, and outcome reconciliation methods. For irreversible actions, retry procedures must be especially clear to avoid duplicate impacts.

## 13. Admin endpoints called from a browser

If an endpoint uses session cookies or credentials automatically sent by browsers, consider that another origin might cause the browser to send unintended requests.

Points to design include:

- CSRF controls appropriate for the authentication mechanism.
- Cookie policies and origin checks per architecture.
- Do not use GET for state-changing operations.
- Server-side permission verification for each action.
- Avoid putting administrative credentials in URLs.
- Limit and validate input content.

Using POST does not by itself prevent CSRF. CORS is also not an API authorization mechanism; non-browser clients are not bound by those same browser controls.

If using bearer tokens actively attached by the application, still examine token storage, client-side malicious code risks, and the entire authentication mechanism. Do not infer "no cookies used" means the endpoint is safe against all unauthorized requests.

A UI confirmation dialog helps reduce accidental clicks, but is not reliable proof of approval if the server does not enforce corresponding constraints.

## 14. Reading administrative data is also privileged

Read-only endpoints can provide:

- Logs containing customer data.
- System configurations.
- Principal and permission lists.
- Infrastructure metadata.
- Stack traces, connection details, or internal state.
- Memory dumps or diagnostic data containing secrets.

Therefore, do not lump all read permissions into `admin.read` if the data carries different sensitivity levels.

A minimal health endpoint only needs to return status for orchestration. Detailed diagnostic endpoints may require separate permissions, data filtering, payload limits, and privileged access paths.

For large exports, consider where results are stored, download permissions, retention duration, and the possibility of others reusing links. Permission to generate an export and permission to read the export are two related decisions, not completely identical.

Do not return full passwords, private keys, or tokens merely so operators can check "whether the app received the right secret." Non-secret metadata and bounded test checks can be used instead.

## 15. Credentials and permissions of the Admin API itself

The Admin API is a privileged workload and thus must also be governed like a sensitive service account.

Identify:

- Principal running the API and principal of the executor.
- Which resources each principal is allowed to affect.
- How credentials are obtained and conditions of use.
- Permission owners and approvers.
- How to rotate credentials, revoke, and handle incidents.
- Which logs record actions at the target system.

If one API handles status viewing, restarts, data repair, and identity management, it may be necessary to separate executors or principals along impact boundaries.

Not every system needs a separate service per endpoint. What matters is preventing a bug in a low-privilege function from easily using credentials of a higher-privilege function.

Short-lived credentials or workload identities can reduce long-term secret storage, but do not by themselves fix an overly permissive policy.

## 16. Auditing: linking from requester to outcome

A useful administrative record typically has:

| Data group | Illustrative content |
| --- | --- |
| Requester | Authenticated principal, principal type, necessary session context |
| Action | Standardized operation name, not just URL |
| Resource | Stable identifier, appropriate environment, tenant |
| Permission and approval | Decision outcome, reference ID, policy version |
| Execution | Operation ID, executor principal, start and end timestamps |
| Outcome | Success, denied, failed, canceled, or unknown |
| Evidence linkage | Correlation ID with target system and change record |

Clearly distinguish "accepted," "authorized," "started," and "completed." An HTTP response accepting a request does not prove the resource changed successfully.

Request logs and execution logs should share a correlation ID, but do not use correlation IDs as credentials. Someone knowing the operation ID still needs permission to view results.

Do not log raw request bodies if they contain sensitive data. Controlled request copies can be stored in an appropriate store, recording references or filtered info in audit logs.

For privileged operations, evidence from the target system should be included when available. Self-reported logs from the Admin API are not always sufficient if the API itself is compromised.

### When the audit system fails

Pre-define behavior:

- Which tasks require a durable record before execution.
- Whether controlled buffering or audit recovery mechanisms exist.
- When tasks must be denied or delayed.
- Which emergency workflows are permitted, if any.

Do not silently continue all administrative operations while losing all evidence-recording capability.

## 17. Authorization test suite

Tests must send requests directly to the API or application boundary, not just check UI buttons.

| Scenario | Expected result |
| --- | --- |
| No valid identity | Operation cannot be performed |
| Regular user calls admin endpoint | Denied |
| Principal with staging permission selects production resource | Denied |
| Tenant A admin uses tenant B ID | Denied by tenant boundary |
| Has status-view permission but requests restart | Denied |
| Has restart permission but requests config edit | Denied |
| Token for another app or wrong context | Not accepted as valid admin permission |
| Client self-sends admin role header or field | Not used for self-escalation |
| Access backend to bypass admin portal | Blocked or still subject to equivalent controls |
| Expired approval or wrong resource | Operation not performed |
| Modify content after approval | Request denied or requires re-approval |
| Unauthorized user writes forged job to queue | Does not cause executor to run |
| Permission revoked while job is pending | Handled per policy at execution time |
| Resend same valid request | Does not duplicate effects outside design |
| Use another principal's idempotency key | Does not leak or hijack operation |
| Policy component fails to verify permission | Does not automatically allow more broadly |
| Mandatory audit cannot be written | Handled per defined failure policy |
| View operation status of another person | Check read permission before returning data |

Perform additional positive tests to prove users with proper permissions can still complete tasks. A system that denies all requests is not an acceptable operational outcome.

For tasks with real impact, choose test environments, simulated resources, or approved verification approaches. Do not use security testing to arbitrarily restart production or alter real data.

## 18. Deployment and operations

### 18.1. Inventory before tightening permissions

List endpoints, methods, functions, callers, execution principals, and affected resources.

Include legacy API versions, diagnostic paths, support tools, framework-exposed endpoints, and internal call paths. An old version absent from the UI may still be callable directly.

Do not mark an endpoint "unused" merely because a short log window shows no requests. Reconcile periodic tasks and recovery workflows.

### 18.2. Move permissions from broad to narrow

Identify truly needed actions, divide roles or permissions by task, and provide operational tools to replace shells or shared credentials.

If transition involves exception periods, record scope, owner, expiration, and closure plan. Do not maintain two access paths with differing controls indefinitely.

### 18.3. Monitor anomalous signals

Signals to investigate may include:

- First-time use of a sensitive endpoint by a principal.
- Requests outside assigned resources or environments.
- Repeated attempts with different resource IDs.
- Unusual reuse of approvals.
- Sudden spikes in operation volume.
- Job executed without a corresponding request or decision.
- Executor principal performing actions outside permitted endpoint catalog.
- Changes to policies, configurations, or credentials of the administrative path.

Do not monitor only failed requests. A successful request with unusual scope can be more important than many denials.

### 18.4. When misuse is suspected

Identify caller, operation, resource, timestamp, executor principal, and pending jobs. Preserve evidence and restrict affected usage paths per incident response procedures.

Evaluate caller tokens, API credentials, executor credentials, and target system sessions separately. Revoking one type does not implicitly revoke all remaining types.

Already accepted jobs must be evaluated per policy: cancel, hold, re-check, or complete safely. Do not ignore queues after closing the intake endpoint.

## 19. Case study exercise

An application provides three endpoints:

```text
GET  /internal/status
POST /internal/restart
POST /internal/run-maintenance
```

All are protected by a shared API key. The key appears in the configurations of multiple services. The maintenance endpoint accepts a hostname, a command, and an `approved: true` field. All tasks are queued; workers run under an infrastructure admin principal.

### Analysis requirements

- Classify the impact and data of each endpoint.
- Identify missing authentication and authorization boundaries.
- Propose how to replace the shared API key with attributable identities.
- Redesign maintenance to serve only necessary tasks.
- Determine how to bind approvals and protect jobs.
- List tests required before deployment.

### Explanation guide

The status endpoint must be checked for content: minimal status can differ completely from detailed configurations or diagnostic data.

Restart needs to accept a registered resource instead of allowing arbitrary hosts to be affected. Permissions must check action, environment, and resource.

Maintenance should not trust commands and approval flags from clients. Replace with a task catalog having narrow inputs, fetching approval records from a trusted source and binding them to the exact request.

Humans use individual identities; automated services use separate workload identities. Each caller only has permission to invoke needed tasks, not inheriting all worker permissions.

Queues need to restrict job submitters, protect content, and have checks at the executor. The infrastructure admin principal needs to be narrowed or split according to platform-supported execution boundaries.

Testing must include direct unauthorized requests, out-of-scope IDs, spoofed headers, mismatched approvals, forged jobs, permissions expiring while jobs wait, and retries. It must also prove valid tasks still run and audit links the entire chain.

## 20. Completion criteria

An admin endpoint is properly governed when it can be proven that:

- Affected actions and resources have been inventoried and classified.
- Identities of humans or workloads calling the endpoint are authenticated in the proper context.
- Authorization is enforced server-side for the exact action, resource, environment, and tenant.
- Functions have narrow scope; inputs do not self-expand into arbitrary privilege.
- Approvals and temporary permissions are bound, checked for validity, and handled upon revocation.
- Workers do not use their permissions to execute unauthorized requests.
- Retries, concurrency, and bulk tasks do not exceed designed impact scope.
- Diagnostic data and credentials are not leaked via responses or logs.
- Evidence links from request to outcome at the target resource.
- Testing covers both valid cases and control-bypass paths.

An admin endpoint is where an application turns a request into a privileged action. Good design clarifies who may request, what may be done, what scope is accepted, and what evidence proves the outcome. That is how least privilege, JIT/JEA, and accountability are built directly into the application's administrative path.
