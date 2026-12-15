# Default Deny

## Lesson Objectives

In the **Least privilege** chapter, default deny is the principle of executing an access request only when a valid authorization basis exists; all remaining access is denied. This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_PRIVILEGED_ACCESS_MANAGEMENT` module and applies to administrative accounts, service accounts, and sensitive infrastructure.

After this lesson, you can:

- Explain default deny and its relationship with least privilege.
- Distinguish default deny, explicit deny, and fail-closed handling.
- Design allow conditions based on identity, action, resource, and context.
- Identify control bypass paths, missing-data errors, and active session/token issues.
- Define audit evidence and verification cases in a PAM workflow.

## 1. What Does Default Deny Mean?

**Default deny** means access is not performed unless a valid allow decision exists for that exact request. Finding no reason to deny is not treated as a reason to allow.

For example, an engineer is allowed to restart service A on a production host group. That permission does not automatically extend to service B, other environments, or modifying policies. When a new resource appears whose scope is not yet defined in policy, it should not automatically become manageable simply because it just appeared.

Compare two mindsets:

| Approach | Decision question | Consequence when a new operation appears |
|---|---|---|
| Allow by default, block exceptions | Is there any rule forbidding this operation? | May be executed if a forbid rule has not been added yet |
| Deny by default, allow conditionally | Is there a valid decision allowing this exact operation? | Not executed if not yet within allowed scope |

Default deny does not mean all work is blocked or every access requires manual human approval. Tasks already permitted by policy can be processed automatically, provided grant conditions are checked accurately.

## 2. Relationship with Least Privilege

Least privilege defines **which permissions should be granted to complete a task**. Default deny defines **how to handle access not covered by a valid allow decision**.

The two principles complement each other:

- If a single role is narrowed while an allow-by-default path remains, excessive privileges can exist outside that role.
- If default deny is active while an overly broad permission is granted, the subject can still perform many unnecessary actions.

For instance, a policy with a single rule allowing administration of all resources does not become low-privilege simply because the system calls the remainder default deny. The breadth of the allow rules themselves must be evaluated.

The desired model is defining permissions by task, allowing only when conditions match, and denying all remaining requests.

## 3. Distinguishing Three Key Concepts

| Concept | Meaning | Example |
|---|---|---|
| Default deny | Without a valid allow decision, no access occurs | Lacking permission to restart service B, the request is not executed |
| Explicit deny | A rule actively forbidding a scope | Policy forbids a group from accessing a data type under specified conditions |
| Fail-closed | When unable to decide safely due to error or missing required conditions, system does not open permissions beyond design | Authorization service errors out so no new admin session is auto-granted |

Default deny concerns handling unauthorized requests. Fail-closed concerns behavior when the control mechanism encounters errors or cannot establish required conditions. A system may properly deny unauthorized requests yet open permissions when the backend errors; in that case it fails to handle errors fail-closed.

### Do Not Assume Rule Precedence Automatically

How allow and deny combine depends on technology. Some systems give deny rules precedence, some evaluate in order, or use other combining algorithms.

Do not add a "deny all" rule assuming specific allow rules will still work. If explicit deny takes precedence over allow in that system, the configuration could lock out legitimate access too.

Clearly determine policy semantics: when a final allow decision occurs, when a deny occurs, and how non-applicable or indeterminate cases are handled. Default deny is an outcome of the authorization model, not necessarily an identical config line across every product.

## 4. Defining Requests That Must Be Checked

An administrative request should be described with enough data to decide:

| Component | Question to answer | Example |
|---|---|---|
| Subject | Which identity acts? | Personal engineer or specific workload |
| Action | What does it want to do? | Read status, fetch secret, restart service |
| Resource | Which object is targeted? | Identified service, host, or secret |
| Data scope | What data can be seen or altered? | Limited logs or appropriate secret version |
| Context | Are current conditions valid? | Access source, authentication, work request |
| Time | Is the permission currently active? | Granted JIT window |
| Authority source | Where does permission come from? | Role, policy, approval decision |

Information must come from trustworthy sources. One cannot immediately trust a client-sent `isAdmin=true` parameter, group name, or a resource label the requester can arbitrarily modify.

Authentication and authorization are also two distinct steps. A successful login proves something about identity per the authentication mechanism; it does not prove every subsequent action is permitted.

## 5. Decision Model: Execute Only with Valid Allow

The pseudocode below illustrates result handling, not syntax of a specific product:

```text
handle(request):
    context = gather_and_verify_required_data(request)

    if cannot_verify_mandatory_data:
        log policy evaluation error
        do not execute protected operation
        return appropriate error result

    decision = evaluate_policy_with_defined_algorithm(context)

    if decision is not VALID_ALLOW:
        log denial or indeterminate reason
        do not execute protected operation
        return appropriate result

    check decision scope, expiration, and constraints
    execute operation strictly within allowed scope
    record result
```

Internally, a system may distinguish states such as allow, deny, not applicable, and indeterminate. These states are useful for operations and investigation. At the enforcement point, only a valid allow decision opens the path to the protected operation.

Unauthorized errors and authorization-service errors do not necessarily return identical messages. Keep the distinction for proper troubleshooting while avoiding leaking sensitive resource details to unauthorized users.

### Decisions Must Bind to the Exact Request

An allow decision to restart service A must not be used to edit service B. When reusing decisions or checking caches, bind exact subject, action, resource, conditions, and expiration.

If critical attributes change between check and execution, the result may no longer hold. Design suitable mechanisms to narrow that gap, such as re-checking at target, version binding, or transactional execution when technology permits.

## 6. Enforcing Across All Paths to the Resource

A UI not displaying an admin button does not prove that operation is forbidden. Users can access via APIs, CLI tools, other protocols, or known credentials.

```mermaid
flowchart TD
    A[Human or workload identity] --> B[Access gateway or API]
    B --> C[Authenticate and verify context]
    C --> D[Evaluate policy]
    D --> E{Valid allow?}
    E -- No --> F[Deny or return appropriate error]
    E -- Yes --> G[Enforcement point checks constraints]
    G --> H[Protected resource]
    A --> I[Direct access path or other tool]
    I --> J[Corresponding control on this path]
    J --> H
```

Inventory at least human interactive paths, APIs, background tasks, direct access, and emergency paths. If administration is required to go through PAM only, address paths where credentials could bypass PAM.

Default deny at a network layer does not replace application authorization. Allowing connections to a database port does not mean reading every table is allowed. Conversely, proper application authorization does not eliminate the need to protect underlying infrastructure admin paths.

Intermediaries and target systems need clear responsibilities. Every layer need not duplicate identical policies, yet no real path may become an unintended default-allow path.

## 7. Example: Engineer Operating a Production Service

### Context

Engineer Mai is assigned to handle an incident on `payment-api`. The task requires only viewing status, reading limited diagnostic logs, and restarting that exact service on approved hosts.

### Allowed Scope

```text
Subject: Mai's personal admin identity
Task: valid incident handling request
Resource: payment-api on identified hosts
Actions:
  - view status
  - read logs within allowed scope
  - restart service
Conditions:
  - appropriate authentication and access source
  - approval per policy
  - JIT permission active
Remainder: no allow from this task
```

Expected outcomes:

| Request | Expected design outcome |
|---|---|
| View status of payment-api on approved host | Allowed if all conditions are valid |
| Restart another service | Denied |
| Use same role in out-of-scope environment | Denied |
| Read secrets or export customer data | Not permitted from this operational permission |
| Edit policy to self-add permissions | Denied without separate authority |
| Execute after grant window ends | No longer permitted under expired decision |

Check permissions received from other sources too. If Mai still holds a full admin role, narrow rules for this task do not erase that broad permission. In systems combining multiple policy sources, evaluate the final result per actual semantics.

## 8. Applying to Vaults and Credentials

Vaults are where default deny is especially crucial. An identity may be permitted to use one secret for a task without reading all secrets in the same store.

Scope to examine includes:

- Which identities may retrieve or use credentials.
- Which secrets, versions, or functions fall under allow rules.
- Whether listing names, reading metadata, rotating values, or changing access rights is allowed.
- Conditions and issuance duration.
- Potential to use credentials outside controlled workflows.

Permissions to list or read metadata can also expose sensitive info. Vault policy administration rights can create a path to secrets even if the user currently lacks direct read permissions.

### Do Not Allow Uncontrolled Shared-Secret Fallbacks

If the vault fails, an application should not fall back to an admin password hardcoded in code or config as a general error handler. That turns a control failure into a privilege-opening path.

Operational continuity must be deliberately designed: valid credentials retained per policy, controlled fallback mechanisms, or appropriate recovery procedures. Unplanned exceptions must not arise from error-handling branches.

### Rotation Must Accompany Permission Scope

Credential rotation reduces risks from old values but does not narrow the target account's permissions. Dependents must be updated, functionality verified, and old values invalidated per applicable technology.

If a new credential still allows administering all systems, default deny at the vault only controls who retrieves that credential. It does not create least privilege for actions after the credential is used.

## 9. Applying to Workloads and Background Tasks

Workloads need policies based on identity and task, rather than being trusted merely for running inside an internal network.

For instance, a pipeline deploying `payment-api` to staging can be allowed to update that exact app and read deployment status. Requests to deploy to production, edit roles, or fetch another app's secrets must be evaluated separately.

A control chain may include:

1. Verify workload identity and run trust conditions.
2. Identify app, environment, action, and version to deploy.
3. Grant only permissions or credentials matching that scope.
4. Target system enforces authorization for each protected operation.
5. Terminate permissions per lifecycle, store run ID and results.

If workload origin or mandatory conditions cannot be verified, do not automatically issue a broader shared identity.

For queues or multi-step workflows, an allow decision to submit a request does not prove every subsequent action is valid. Define how authorization data is passed forward, who can edit task content, and when re-evaluation is required before impact occurs.

Workload identities, pipeline editors, and task-running identities all belong in the privilege inventory. Someone lacking direct deploy permission might still control the deployment workload by editing its config.

## 10. When Authorization Services or Context Data Fail

Scenarios prone to erroneous permission opening include timeouts, failure to load policies, missing resource labels, inability to verify device state, or role-read errors.

| Situation | Behavior to avoid | Design direction |
|---|---|---|
| Cannot load policy | Allow because deny list is empty | Grant no new access without valid allow basis |
| Missing resource attributes | Treat resource as public or in all scopes | Handle missing data per policy; do not auto-expand |
| Timeout checking permissions | Fall back to default admin rights | Return error or use clearly designed, bounded mechanism |
| Cannot read roles | Trust client-supplied roles | Fetch from trusted source or withhold operation |
| Logs temporarily unwriteable | Silently drop mandatory audit conditions | Apply defined log-failure handling rules |

### Cached Decisions

Caching can reduce latency and support availability. A cached decision should only be used within design-permitted scope, expiration, and conditions. Define policy versions, validity duration, and handling of permission changes or revocations.

Using a still-valid decision per design differs from allowing all requests when the backend fails. However, decisions cached too long or not bound to exact resources can become a source of excess privilege.

### Observability Failures

If evidence is required before granting a session, inability to log evidence is a condition requiring handling. Durable queues or buffers can be used per design; if mandatory conditions still cannot be met, the system must follow defined policy.

No single log-failure handling pattern fits every service. What matters is that audit requirements, buffer limits, and behavior upon exhausting buffers are explicitly decided, rather than becoming an unmanaged permission-opening branch.

## 11. Existing Sessions, Tokens, and Previously Granted Permissions

Default deny at new grant time does not automatically end existing access capabilities. Users may hold active tokens, shells, or connections.

Distinguish:

- Disallowing new permission or session creation.
- Revoking roles or eligibility conditions.
- Handling already-issued sessions/tokens.
- Invalidating or rotating exposed credentials.
- Checking other access paths that may have been created.

For example, JIT expiration may block the next grant while open target sessions need separate handling. Mechanisms depend on platform; do not treat a role-removal event as proof all operational capability has ceased.

In incident response, assess revocation latency and the scope within which old decisions remain valid. Short-lived credentials narrow the risk window but do not remove the need for control before expiration.

## 12. Exceptions and Break-Glass

Default deny requires a usable granting flow so legitimate work is not pushed to uncontrolled channels. New requests should have clear owner, scope, reason, and decision.

If an exception is necessary, record:

- Task and why current policy does not satisfy it.
- Allowed actions, resources, data, and subjects.
- Activation conditions, duration, and decision authority.
- Monitoring, revocation, and post-use review methods.

Break-glass is an emergency path prepared for appropriate scenarios, not an "allow on error" branch. Identities, auth factors, permissions, and connection paths must avoid circular dependencies on the component needing recovery.

If the emergency path needs broad permissions, acknowledge that risk, safeguard credentials, alert on use, and follow up post-event. Upon returning to normal operations, temporary exceptions and changes must be cleanly resolved.

## 13. Deploying Default Deny on Live Systems

Migrating a broadly permissive system to default deny can expose unknown dependencies. Plan the rollout rather than adding a block-all rule and reacting to outages.

A practical sequence:

1. Inventory subjects, resources, protocols, and access paths.
2. Confirm legitimate tasks with owners and map needed permissions.
3. Gather representative activity data, including background tasks and rare recoveries.
4. Design allow decisions and policy combination matching the technology.
5. Verify in suitable environments and apply in controllable scopes.
6. Monitor both legitimate-work errors and blocked out-of-scope requests.
7. Remove legacy broad permissions and bypass paths after confirming new flows work.
8. Review exceptions, residual permissions, and audit data.

Audit-only mode helps surface requests that would be blocked, yet without enforcing denials it does not create a default-deny boundary for that scope. Clearly distinguish simulation data from active control results.

Post-change rollback plans must have scope and expiration. Do not keep an all-powerful account or broad allow rule indefinitely as an unowned fallback.

## 14. Verifying Allowed and Denied Cases

An illustrative matrix:

| Case | Outcome to verify |
|---|---|
| Valid identity, in-scope action/resource, complete conditions | Legitimate operation executes |
| Authenticated identity without permission | Operation does not execute |
| Right role but wrong resource or environment | Denied by scope |
| Missing mandatory attribute or untrusted data source | Does not auto-open permissions |
| New action without allow rule | Not permitted by default |
| New resource outside approved scope | Does not auto-inherit broad rights |
| Calling API or direct path to bypass UI | Controlled per design |
| Authorization backend fails | Generates no permissions beyond defined fallback |
| Using expired or mismatched cached decision | Not accepted |
| Continuing operations after revocation | Handled per session/token requirements and target mechanics |

Tests must stay within authorized scope. Prefer safe operations or appropriate test resources; do not cause destructive impacts merely to prove an action is blocked.

Observe the enforcement point and resource state, not just UI messages. A UI error message while backend side effects occurred is not evidence of a successful denial.

## 15. Audit Evidence and Monitoring

A decision event should suffice to explain who wanted to do what, which policy applied, and the enforcement outcome.

```text
Request or work ID
    -> identity and trusted context source
    -> action and target resource
    -> policy/version and evaluation result
    -> reason for allow, deny, or error
    -> session ID or run ID if applicable
    -> actual outcome at resource
    -> post-use revocation and permission handling
```

Do not place actual secrets in events. Denial reasons may need detail for operators, while data returned to requesters must match their permissions.

Denial logs can spike rapidly during misconfigurations or anomalous requests. Manage capacity, appropriate limits, and protect logging systems while avoiding losing critical investigation data.

Useful metrics include coverage of controlled access paths, legitimate work success rate, overdue exceptions, failure-opens-access cases, and revocation evidence quality. High denial counts alone do not prove good control; they may reflect a policy hindering legitimate work.

## 16. Scenario Exercise

### Prompt

A PAM gateway only allows the ops group to restart `payment-api`. However:

- When the authorization service times out, the gateway allows access to avoid disruption.
- Engineers can retrieve the target account password from the vault and connect directly.
- When JIT expires, the role is removed while the server session stays open.
- A new API lacks permission config and therefore defaults to letting logged-in users use it.

Identify:

1. Which points violate or weaken default deny?
2. How should permission-decision errors be separated from access denials?
3. Which paths beyond the PAM gateway need additional control?
4. What evidence is needed to confirm permissions have terminated?

### Analysis Hints

The timeout branch opens permissions without a valid decision. The new API treats successful authentication as sufficient for access. Both need explicit decision and error-handling mechanisms where protected operations execute only with an appropriate allow basis.

Vault and direct access form another path needing control. Identify who can fetch credentials, what permissions the target account holds, and which network/protocol paths bypass gateway constraints.

Removing the JIT role does not address existing sessions. Inspect target permission context, session/token termination mechanisms, and post-revocation behavior. Evidence must connect grant decision, activity, revocation time, and actual handling outcome.

Infrastructure errors and lack of permission should be distinguished in operational data to fix root causes. Neither creates a reason to automatically allow an operation whose authorization is unestablished.

## 17. Key Takeaways

Default deny requires a valid allow decision before executing protected access. This principle must apply across real access paths with trustworthy identities and context, rather than appearing only in a UI or single intermediary layer.

Least privilege narrows what is allowed; JIT/JEA, vault, credential rotation, and monitoring support lifecycle control. Pay close attention to error handling, permissions from other sources, cached decisions, and pre-existing sessions/tokens. Emergency exceptions must be designed, tracked, and concluded with evidence.
